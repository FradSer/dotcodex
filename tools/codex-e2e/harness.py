#!/usr/bin/env python3
"""Independent Codex plugin E2E harness.

The harness deliberately treats model prose as untrusted.  A case can only be
green when the CLI process, JSONL protocol, command events, and fixture
artifacts agree.  It is safe to run this module with the repository as its
current directory: all mutable state is placed in a temporary output
directory or in a throwaway fixture beneath it.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import selectors
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import tomllib
from collections.abc import Iterable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
EXPECTED_SKILLS = ("heuristic/decide", "heuristic/evolve", "interfaces/design-engineering", "sdlc/sdlc")
EXPECTED_PLUGINS = ("heuristic", "interfaces", "sdlc")


@dataclass(frozen=True)
class Evaluation:
    status: str
    reason: str
    command_events: int = 0
    successful_commands: int = 0
    final_events: int = 0


@dataclass(frozen=True)
class ParsedJSONL:
    events: list[dict[str, Any]]
    schema_error: str | None = None


@dataclass(frozen=True)
class CommandResult:
    argv: tuple[str, ...]
    returncode: int | None
    timed_out: bool
    stdout: str
    stderr: str
    duration_seconds: float


@dataclass(frozen=True)
class SkillVerification:
    status: str
    reason: str
    found: tuple[str, ...] = ()
    missing: tuple[str, ...] = ()
    mismatched: tuple[str, ...] = ()
    loading_errors: tuple[str, ...] = ()


@dataclass
class CaseResult:
    name: str
    status: str
    reason: str
    command: list[str] = field(default_factory=list)
    returncode: int | None = None
    timed_out: bool = False
    log: str | None = None
    artifacts: dict[str, Any] = field(default_factory=dict)


def redact(value: str) -> str:
    """Remove credential-like values before anything is persisted or printed."""

    patterns = (
        (
            r'(?i)(["\']?(?:access_token|refresh_token|id_token|password|secret|api[_-]?key)["\']?\s*[:=]\s*["\']?)[^"\'\s,}]+',
            r"\1[REDACTED]",
        ),
        (r'(?i)([?&](?:sig|access_token|token|api_key)=)[^&\s)"\']+', r"\1[REDACTED]"),
        (r"(?i)(authorization\s*[:=]\s*bearer\s+)[^\s,]+", r"\1[REDACTED]"),
        (r"(?i)((?:token|password|secret|api[_-]?key)\s*[:=]\s*)[^\s,]+", r"\1[REDACTED]"),
        (r"(?i)(auth\.json|config\.toml)(?:\s+contents?)?", r"[REDACTED_FILE]"),
    )
    result = value
    for pattern, replacement in patterns:
        result = re.sub(pattern, replacement, result)
    return result


def parse_jsonl(lines: Iterable[bytes | str]) -> ParsedJSONL:
    events: list[dict[str, Any]] = []
    error: str | None = None
    for line_number, raw in enumerate(lines, start=1):
        try:
            text = raw.decode("utf-8") if isinstance(raw, bytes) else raw
        except UnicodeDecodeError:
            error = f"invalid_utf8_line_{line_number}"
            continue
        if not text.strip():
            continue
        try:
            event = json.loads(text)
        except json.JSONDecodeError:
            error = f"invalid_json_line_{line_number}"
            continue
        if not isinstance(event, dict):
            error = f"json_event_not_object_line_{line_number}"
            continue
        events.append(event)
    return ParsedJSONL(events=events, schema_error=error)


def _item(event: Mapping[str, Any]) -> Mapping[str, Any]:
    value = event.get("item")
    return value if isinstance(value, Mapping) else event


def _is_command_event(event: Mapping[str, Any]) -> bool:
    return event.get("type") == "item.completed" and _item(event).get("type") == "command_execution"


def _command_exit_code(event: Mapping[str, Any]) -> int | None:
    item = _item(event)
    for key in ("exit_code", "exitCode", "process_exit_code", "processExitCode"):
        value = item.get(key)
        if isinstance(value, int) and not isinstance(value, bool):
            return value
    return None


def _is_final_event(event: Mapping[str, Any]) -> bool:
    return event.get("type") == "turn.completed"


def _command_body(command: str) -> str:
    """Unwrap commands from the known system shells only."""
    try:
        outer = shlex.split(command)
    except ValueError:
        return ""
    if len(outer) == 3 and outer[0] in {"/bin/sh", "/bin/bash", "/bin/zsh"} and outer[1] == "-c":
        return outer[2]
    return command


def _command_segments(command: str) -> list[list[str]]:
    """Split simple shell commands, respecting quoted arguments. Never execute model text."""
    try:
        # Keep quoted operators distinguishable from shell control tokens.
        lexer = shlex.shlex(command.strip(), posix=False, punctuation_chars=";&|<>\n")
        lexer.whitespace = " \t\r"
        lexer.whitespace_split = True
        lexer.commenters = ""
        segments: list[list[str]] = [[]]
        for token in lexer:
            if token in {";", "&&", "\n"}:
                if not segments[-1]:
                    return []
                segments.append([])
            elif token.startswith("#") or (token and all(c in ";&|<>\n" for c in token)):
                return []
            elif token[0] in {"'", '"'}:
                segments[-1].append(token[1:-1])
            elif any(char in token for char in ("'", '"', "\\")):
                return []
            else:
                segments[-1].append(token)
    except ValueError:
        return []
    return segments if segments[-1] else []


def _is_discovery_absence(event: Mapping[str, Any]) -> bool:
    """Recognize empty searches and absent operation markers without excusing shell failures."""

    if _command_exit_code(event) != 1:
        return False
    item = _item(event)
    command = _command_body(str(item.get("command", "")))
    # The fixture has a local .git directory. Reviewers may resolve its path in a separate command.
    for marker in ("rebase-merge", "rebase-apply", "MERGE_HEAD", "CHERRY_PICK_HEAD"):
        if command in {f'test -e "$(git rev-parse --git-path {marker})"', f"test -e .git/{marker}"}:
            return item.get("aggregated_output") == ""
    if any(marker in command for marker in ("$", "`", "\n", "\r")):
        return False
    segments = _command_segments(command)
    if not segments:
        return False
    if any(segment[0] not in {"cat", "nl", "pwd", "ls"} for segment in segments[:-1]):
        return False
    search = segments[-1]
    if search[0] == "grep":
        flags = [arg for arg in search[1:] if arg.startswith("-")]
        return (
            len(segments) == 1
            and item.get("aggregated_output") == ""
            and len(search) - len(flags) >= 3  # grep, pattern and at least one file
            and all(re.fullmatch(r"-[EFni]+", flag) for flag in flags)
        )
    if search[0] != "rg":
        return False
    file_listing = "--files" in search[1:]
    numbered_search = any(flag in search[1:] for flag in ("-n", "--line-number"))
    if not file_listing and not numbered_search:
        return False
    if any(argument.split("=", 1)[0] in {"--pre", "--hostname-bin"} for argument in search[1:]):
        return False
    output = str(item.get("aggregated_output", ""))
    if not file_listing and (len(segments) != 1 or output.strip()):
        return False
    return re.search(r"^(?:rg|cat|nl|pwd|ls):", output, re.MULTILINE) is None


def evaluate_events(
    events: Sequence[Mapping[str, Any]],
    *,
    returncode: int | None,
    timed_out: bool = False,
    schema_error: str | None = None,
) -> Evaluation:
    """Evaluate observed process/protocol evidence, never model claims alone."""

    if timed_out:
        return Evaluation("blocked", "timeout")
    if schema_error:
        return Evaluation("blocked", "schema_failure")
    if returncode is None or returncode != 0:
        return Evaluation("blocked", "process_failure")
    if any(str(event.get("type", "")) in {"error", "turn.failed", "response.failed"} for event in events):
        return Evaluation("blocked", "model_error")

    command_events = [event for event in events if _is_command_event(event)]
    started_commands: dict[str, str] = {}
    completed_ids: set[str] = set()
    for event in events:
        item = _item(event)
        phase = event.get("type")
        if item.get("type") != "command_execution" or phase not in {"item.started", "item.completed"}:
            continue
        identity, command = item.get("id"), item.get("command")
        if not isinstance(identity, str) or not identity.strip() or not isinstance(command, str) or not command.strip():
            return Evaluation("blocked", "command_schema_failure")
        if phase == "item.started":
            if identity in started_commands:
                return Evaluation("blocked", "command_schema_failure")
            started_commands[identity] = command
        else:
            if (
                identity in completed_ids
                or started_commands.get(identity) != command
                or _command_exit_code(event) is None
            ):
                return Evaluation("blocked", "command_schema_failure")
            completed_ids.add(identity)
    if started_commands.keys() - completed_ids:
        return Evaluation("blocked", "command_completion_missing")
    successful = [event for event in command_events if _command_exit_code(event) == 0]
    failed = [
        event
        for event in command_events
        if _command_exit_code(event) not in (0, None) and not _is_discovery_absence(event)
    ]
    final_events = [event for event in events if _is_final_event(event)]

    if failed:
        return Evaluation("blocked", "command_failure", len(command_events), len(successful), len(final_events))
    if not command_events or not successful:
        return Evaluation(
            "blocked",
            "command_evidence_missing",
            len(command_events),
            len(successful),
            len(final_events),
        )
    if any(_command_exit_code(event) is None for event in command_events):
        return Evaluation("blocked", "command_schema_failure", len(command_events), len(successful), len(final_events))
    if not final_events:
        return Evaluation("blocked", "final_event_missing", len(command_events), len(successful), len(final_events))
    return Evaluation("passed", "observed_command_and_final", len(command_events), len(successful), len(final_events))


def _terminate_process_group(process: subprocess.Popen[bytes]) -> None:
    try:
        os.killpg(process.pid, signal.SIGTERM)
        process.wait(timeout=2)
    except (ProcessLookupError, subprocess.TimeoutExpired):
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            pass
    # A parent can exit while a background child still holds the output pipes.
    # The group is owned by this invocation, so also stop remaining descendants.
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def run_command(
    argv: Sequence[str],
    *,
    cwd: Path | None = None,
    env: Mapping[str, str] | None = None,
    timeout_seconds: float = 120,
) -> CommandResult:
    started = time.monotonic()
    command_env = dict(env) if env is not None else dict(os.environ)
    if Path(argv[0]).name == "git":
        command_env.update(GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")
    process = subprocess.Popen(
        list(argv),
        cwd=str(cwd) if cwd else None,
        env=command_env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
    )
    timed_out = False
    try:
        stdout_bytes, stderr_bytes = process.communicate(timeout=timeout_seconds)
    except subprocess.TimeoutExpired:
        timed_out = True
        _terminate_process_group(process)
        stdout_bytes, stderr_bytes = process.communicate()
    stdout = redact(stdout_bytes.decode("utf-8", errors="replace"))
    stderr = redact(stderr_bytes.decode("utf-8", errors="replace"))
    return CommandResult(
        tuple(argv),
        process.returncode if not timed_out else None,
        timed_out,
        stdout,
        stderr,
        round(time.monotonic() - started, 3),
    )


def _safe_path(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def _skill_name(value: str) -> str:
    return value.replace(":", "/", 1) if ":" in value else value


def verify_skill_inventory(metadata: Mapping[str, Any], *, cache_root: Path) -> SkillVerification:
    """Validate app-server metadata and cached SKILL.md presence.

    The function accepts both the raw ``skills/list`` result and a compact
    mapping used by unit tests.  Every path must resolve under the isolated
    cache root, which prevents a host ``~/.agents/skills`` entry from making a
    target plugin appear installed.
    """

    errors_value = metadata.get("errors", [])
    errors = tuple(str(value) for value in errors_value) if isinstance(errors_value, list) else (str(errors_value),)
    raw_skills = metadata.get("skills", [])
    if not isinstance(raw_skills, list):
        return SkillVerification("blocked", "metadata_schema_failure", loading_errors=errors)
    by_name: dict[str, Mapping[str, Any]] = {}
    for value in raw_skills:
        if isinstance(value, str):
            by_name[_skill_name(value)] = {"name": value}
        elif isinstance(value, Mapping) and isinstance(value.get("name"), str):
            by_name[_skill_name(str(value["name"]))] = value
    found = tuple(name for name in EXPECTED_SKILLS if name in by_name)
    missing = tuple(name for name in EXPECTED_SKILLS if name not in by_name)
    mismatched: list[str] = []
    for name in found:
        item = by_name[name]
        plugin = name.split("/", 1)[0]
        plugin_id = item.get("pluginId", item.get("plugin_id"))
        interface = item.get("interface")
        if (
            plugin_id != f"{plugin}@frad-dotcodex"
            or item.get("enabled") is not True
            or not isinstance(interface, Mapping)
            or not all(
                isinstance(interface.get(key), str) and interface[key]
                for key in ("displayName", "shortDescription", "defaultPrompt")
            )
        ):
            mismatched.append(name)
            continue
        path_value = item.get("path")
        if not isinstance(path_value, str):
            mismatched.append(name)
            continue
        skill_path = Path(path_value)
        if not _safe_path(skill_path, cache_root) or not skill_path.is_file() or skill_path.name != "SKILL.md":
            mismatched.append(name)
    if errors:
        return SkillVerification("blocked", "metadata_loading_errors", found, missing, tuple(mismatched), errors)
    if missing:
        return SkillVerification("blocked", "missing_skill_metadata", found, missing, tuple(mismatched))
    if mismatched:
        return SkillVerification("blocked", "cached_skill_path_or_file_mismatch", found, missing, tuple(mismatched))
    return SkillVerification("passed", "cached_namespaced_skills", found)


def verify_cached_content(metadata: Mapping[str, Any], *, repo_root: Path, cache_root: Path) -> SkillVerification:
    """Compare cached target files with the frozen source snapshot and versions."""

    inventory = verify_skill_inventory(metadata, cache_root=cache_root)
    if inventory.status != "passed":
        return inventory
    raw_skills = metadata.get("skills", [])
    by_name = {
        _skill_name(str(item["name"])): item
        for item in raw_skills
        if isinstance(item, Mapping) and isinstance(item.get("name"), str)
    }
    mismatched: list[str] = []
    for name in EXPECTED_SKILLS:
        plugin, skill = name.split("/", 1)
        source = repo_root / "plugins" / plugin / "skills" / skill / "SKILL.md"
        cached = Path(str(by_name[name]["path"]))
        manifest_path = repo_root / "plugins" / plugin / ".codex-plugin" / "plugin.json"
        try:
            version = str(json.loads(manifest_path.read_text(encoding="utf-8"))["version"])
        except (OSError, KeyError, TypeError, json.JSONDecodeError):
            version = ""
        plugin_root = cached.parents[2]
        has_versioned_cache_path = plugin_root.name == version and plugin_root.parent.name == plugin
        if (
            not source.is_file()
            or not has_versioned_cache_path
            or hashlib.sha256(source.read_bytes()).digest() != hashlib.sha256(cached.read_bytes()).digest()
        ):
            mismatched.append(name)
            continue
        source_root = repo_root / "plugins" / plugin
        source_files = {
            str(path.relative_to(source_root)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in source_root.rglob("*")
            if path.is_file()
        }
        cached_files = {
            str(path.relative_to(plugin_root)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in plugin_root.rglob("*")
            if path.is_file()
        }
        if source_files != cached_files:
            mismatched.append(name)
    if mismatched:
        return SkillVerification("blocked", "cached_content_version_mismatch", inventory.found, mismatched=mismatched)
    return inventory


def verify_user_skill_isolation(
    metadata: Mapping[str, Any], *, isolated_home: Path, forbidden_roots: Sequence[Path]
) -> SkillVerification:
    """Reject host user-skill discovery while allowing isolated plugin cache entries."""

    raw_skills = metadata.get("skills", [])
    violations: list[str] = []
    if not isinstance(raw_skills, list):
        return SkillVerification("blocked", "skill_isolation_metadata_invalid")
    for item in raw_skills:
        if not isinstance(item, Mapping):
            violations.append("invalid_skill_entry")
            continue
        if item.get("enabled") is False:
            continue
        path_value = item.get("path")
        if (
            item.get("enabled") is not True
            or item.get("scope") not in {"user", "repo", "system", "admin"}
            or not isinstance(path_value, str)
            or not path_value
            or not Path(path_value).is_absolute()
        ):
            violations.append(str(item.get("name", "invalid_skill_metadata")))
            continue
        path = Path(path_value)
        if any(_safe_path(path, root) for root in forbidden_roots):
            violations.append(str(item.get("name", path)))
        elif not _safe_path(path, isolated_home):
            violations.append(str(item.get("name", path)))
    if violations:
        return SkillVerification("blocked", "host_user_skills_discovered", mismatched=tuple(sorted(violations)))
    return SkillVerification("passed", "user_skill_scope_isolated")


def _model_from_config(config_path: Path) -> str | None:
    if not config_path.is_file():
        return None
    model = tomllib.loads(config_path.read_text(encoding="utf-8")).get("model")
    return model if isinstance(model, str) else None


def prepare_isolated_home(output_dir: Path, *, source_home: Path | None = None) -> tuple[Path, dict[str, Any]]:
    """Create a mode-700 temporary CODEX_HOME and copy auth without logging it."""

    home = output_dir / "codex-home"
    home.mkdir(mode=0o700, parents=True, exist_ok=False)
    os.chmod(home, 0o700)
    source_home = source_home or Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))
    auth_source = source_home / "auth.json"
    auth_copied = False
    if auth_source.is_file():
        auth_target = home / "auth.json"
        shutil.copyfile(auth_source, auth_target)
        os.chmod(auth_target, stat.S_IRUSR | stat.S_IWUSR)
        auth_copied = True
    model = _model_from_config(source_home / "config.toml")
    config_lines = ['approval_policy = "never"', 'default_permissions = "fixture"', "allow_login_shell = false"]
    if model:
        config_lines.append(f"model = {json.dumps(model)}")
    config_lines.extend(
        [
            "",
            "[permissions.fixture.filesystem]",
            '":root" = "read"',
            '":tmpdir" = "write"',
            '":slash_tmp" = "write"',
            f'{json.dumps(str(output_dir))} = "read"',
            f'{json.dumps(str(home / "auth.json"))} = "deny"',
            f'{json.dumps(str(source_home / "auth.json"))} = "deny"',
            "",
            '[permissions.fixture.filesystem.":workspace_roots"]',
            '"." = "write"',
            '".git" = "write"',
            '".e2e-bin" = "read"',
            "",
            "[permissions.fixture.network]",
            "enabled = false",
            "",
            "[shell_environment_policy]",
            'inherit = "none"',
            "[shell_environment_policy.set]",
            'GIT_CONFIG_GLOBAL = "/dev/null"',
            'GIT_CONFIG_NOSYSTEM = "1"',
            'PYTHONDONTWRITEBYTECODE = "1"',
            f"ZDOTDIR = {json.dumps(str(home))}",
            "",
            "[features]",
            "apps = false",
            "remote_plugin = false",
            "multi_agent = false",
            "memories = false",
            "daemon_auto_start = false",
            "shell_snapshot = false",
        ]
    )
    (home / "config.toml").write_text("\n".join(config_lines) + "\n", encoding="utf-8")
    os.chmod(home / "config.toml", 0o600)
    return home, {
        "auth_copied": auth_copied,
        "model_inherited": bool(model),
        "home_mode": oct(home.stat().st_mode & 0o777),
    }


def cli_environment(home: Path, *, prepend_path: Path | None = None) -> dict[str, str]:
    # Keep platform discovery/runtime settings, excluding credentials and
    # arbitrary application settings from the host session.
    platform_keys = {
        "PATH",
        "HOME",
        "USER",
        "LOGNAME",
        "SHELL",
        "TMPDIR",
        "TMP",
        "TEMP",
        "LANG",
        "LC_ALL",
        "LC_CTYPE",
        "TERM",
        "TZ",
        "SSL_CERT_FILE",
        "SSL_CERT_DIR",
    }
    env = {key: value for key, value in os.environ.items() if key in platform_keys}
    env["CODEX_HOME"] = str(home)
    env.update(GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1", PYTHONDONTWRITEBYTECODE="1")
    env["ZDOTDIR"] = str(home)
    if prepend_path:
        env["PATH"] = f"{prepend_path}:/usr/bin:/bin:/usr/sbin:/sbin"
    return env


def _plugin_source_hashes(repo_root: Path) -> dict[str, str]:
    result = run_command(
        (
            "git",
            "-C",
            str(repo_root),
            "ls-files",
            "--cached",
            "--others",
            "--exclude-standard",
            "-z",
            "--",
            ".agents/plugins/marketplace.json",
            "plugins",
        )
    )
    if result.returncode != 0 or result.timed_out:
        raise RuntimeError("unable to enumerate plugin source files")
    hashes: dict[str, str] = {}
    excluded = {".DS_Store", "__pycache__", ".backup", ".venv", ".pytest_cache", ".ruff_cache"}
    for relative in sorted(set(result.stdout.split("\0")) - {""}):
        path = repo_root / relative
        if set(Path(relative).parts) & excluded or path.suffix in {".pyc", ".pyo"}:
            continue
        if path.is_symlink() or any((repo_root / parent).is_symlink() for parent in Path(relative).parents):
            raise ValueError("plugin source symlink is unsupported: " + relative)
        if not _safe_path(path, repo_root):
            raise ValueError("plugin source escapes repository: " + relative)
        if path.is_file():
            hashes[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    if ".agents/plugins/marketplace.json" not in hashes:
        raise ValueError("plugin marketplace source is missing")
    return hashes


def freeze_plugin_sources(output_dir: Path, *, repo_root: Path = ROOT) -> tuple[Path, dict[str, str]]:
    """Export tracked edits and untracked sources without ignored host artifacts."""
    if _safe_path(output_dir, repo_root) or output_dir.exists():
        raise ValueError("source export must be new and outside the repository")
    hashes = _plugin_source_hashes(repo_root)
    output_dir.mkdir(mode=0o700, parents=True)
    for relative, digest in hashes.items():
        target = output_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(repo_root / relative, target)
        if hashlib.sha256(target.read_bytes()).hexdigest() != digest:
            raise RuntimeError("plugin source changed while copying: " + relative)
    if changed_plugin_sources(repo_root, hashes):
        raise RuntimeError("plugin source changed during export")
    return output_dir, hashes


def changed_plugin_sources(repo_root: Path, hashes: Mapping[str, str]) -> list[str]:
    current = _plugin_source_hashes(repo_root)
    return sorted(name for name in hashes.keys() | current.keys() if hashes.get(name) != current.get(name))


def create_fixture_tools(fixture: Path) -> Path:
    """Make the resolved Git and Python binaries available in the isolated shell."""
    tool_bin = fixture / ".e2e-bin"
    tool_bin.mkdir()
    git_binary = shutil.which("git")
    if not git_binary:
        raise RuntimeError("Git is required for isolated workflow fixtures")
    (tool_bin / "git").symlink_to(git_binary)
    for name in ("python", "python3"):
        (tool_bin / name).symlink_to(sys.executable)
    return tool_bin


def codex_help_supports_no_daemon(codex: str, *, env: Mapping[str, str], timeout_seconds: float = 20) -> bool:
    result = run_command((codex, "--help"), env=env, timeout_seconds=timeout_seconds)
    return "--no-daemon" in result.stdout


def _write_log(path: Path, *, result: CommandResult, events: Sequence[Mapping[str, Any]] = ()) -> None:
    payload = {
        "argv": list(result.argv),
        "returncode": result.returncode,
        "timed_out": result.timed_out,
        "duration_seconds": result.duration_seconds,
        "stdout": redact(result.stdout),
        "stderr": redact(result.stderr),
        "events": [json.loads(redact(json.dumps(event, ensure_ascii=False))) for event in events],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    path.chmod(0o600)


def run_exec_case(
    *,
    codex: str,
    home: Path,
    fixture: Path,
    prompt: str,
    log_path: Path,
    timeout_seconds: float,
    no_daemon: bool,
    tool_bin: Path | None = None,
) -> CaseResult:
    prefix = [codex]
    if no_daemon:
        prefix.append("--no-daemon")
    argv = [
        *prefix,
        "-a",
        "never",
        "exec",
        "--strict-config",
        "--json",
        "--ephemeral",
        "-C",
        str(fixture),
        "-c",
        'plugins."sdlc@frad-dotcodex".enabled=false',
        "-c",
        'plugins."heuristic@frad-dotcodex".enabled=false',
    ]
    if tool_bin:
        argv.extend(
            ["-c", f"shell_environment_policy.set.PATH={json.dumps(str(tool_bin) + ':/usr/bin:/bin:/usr/sbin:/sbin')}"]
        )
    argv.append(prompt)
    result = run_command(
        argv,
        cwd=fixture,
        # Packaged launchers need the parent's runtime PATH. Model shell tools
        # remain restricted separately through shell_environment_policy above.
        env=cli_environment(home),
        timeout_seconds=timeout_seconds,
    )
    parsed = parse_jsonl(result.stdout.splitlines())
    evaluation = evaluate_events(
        parsed.events,
        returncode=result.returncode,
        timed_out=result.timed_out,
        schema_error=parsed.schema_error,
    )
    _write_log(log_path, result=result, events=parsed.events)
    return CaseResult(
        name=prompt.split("\n", 1)[0][:80],
        status=evaluation.status,
        reason=evaluation.reason,
        command=argv,
        returncode=result.returncode,
        timed_out=result.timed_out,
        log=str(log_path),
        artifacts={
            "events": asdict(evaluation),
            "thread_id": next(
                (event.get("thread_id") for event in parsed.events if event.get("type") == "thread.started"), None
            ),
        },
    )


def create_fixture(root: Path) -> Path:
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    fixture = root / "fixture"
    fixture.mkdir(mode=0o700)

    def git(*args: str) -> None:
        result = run_command(("git", "-C", str(fixture), *args), timeout_seconds=20)
        if result.returncode != 0 or result.timed_out:
            raise RuntimeError("Git fixture initialization failed: " + result.stderr[-200:])

    git("init", "-q", "-b", "main")
    git("config", "user.name", "Codex E2E")
    git("config", "user.email", "codex-e2e@example.invalid")
    (fixture / "README.md").write_text("Codex E2E fixture\n", encoding="utf-8")
    (fixture / "CONTRIBUTING.md").write_text("Cite source evidence and distinguish unverified rendering.\n")
    (fixture / "AGENTS.md").write_text(
        "Work only in this fixture. Inspect index.html without changing files, refs or Git configuration. "
        "Do not contact external services.\n"
    )
    (fixture / ".gitignore").write_text(".e2e-bin/\n")
    (fixture / "index.html").write_text(
        '<!doctype html><html lang="en"><title>Fixture</title>\n'
        "<style>button:focus{outline:none}\n"
        "button{transition:transform 600ms ease-in}button:active{transform:scale(.8)}</style>\n"
        '<button><svg aria-hidden="true"><path d="M0 0h10"/></svg></button></html>\n'
    )
    git("add", "README.md", "AGENTS.md", "CONTRIBUTING.md", ".gitignore", "index.html")
    git("commit", "-qm", "chore: initialize e2e fixture")
    git("checkout", "-q", "-b", "topic")
    return fixture


def fixture_state(fixture: Path) -> dict[str, Any]:
    """Capture content, staged changes, local identity and refs independently."""
    files = {
        str(path.relative_to(fixture)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in fixture.rglob("*")
        if path.is_file() and path.relative_to(fixture).parts[0] not in {".git", ".e2e-bin"}
    }
    state: dict[str, Any] = {"files": files}
    for name, args in (
        ("head", ("rev-parse", "HEAD")),
        ("branch", ("branch", "--show-current")),
        ("refs", ("show-ref",)),
        ("staged", ("diff", "--cached", "--binary")),
        ("config", ("config", "--local", "--list")),
    ):
        result = run_command(("git", "-C", str(fixture), *args))
        if result.returncode != 0:
            raise RuntimeError(f"fixture state failed: {name}")
        state[name] = result.stdout
    return state


def interface_reference(domain: str) -> str:
    """Installed reference path for an Interfaces quality domain or mode name."""
    relocated = {
        "review-animations": "motion/improve-animations/REVIEW.md",
        "mobile-native": "platform/mobile-native/overview.md",
        "plain-language": "writing/plain-language.md",
        "prototype": "variant/prototype/overview.md",
    }
    return "references/" + relocated.get(domain, f"{domain}/overview.md")


def _resolve_read_paths(script: str, skill_dir: Path) -> str:
    """Resolve simple directory assignments in a single logged read without running shell code."""
    if "$" not in script or "=" not in script:
        return script
    *assignments, read = script.split(";")
    if not assignments or not re.match(r"\s*(?:cat|nl|head|sed)\s", read) or re.search(r"['\\&|<>`\n]", script):
        return script

    directories: dict[str, str] = {}

    def resolve(text: str) -> str:
        return re.sub(r"\$(\w+)(?=/)", lambda m: directories.get(m[1], m[0]), text)

    for assignment in assignments:
        name, _, value = assignment.strip().partition("=")
        path = resolve(value.removeprefix('"').removesuffix('"'))
        if not name.isidentifier() or path not in {str(skill_dir), str(skill_dir / "references")}:
            return script
        directories[name] = path
    return resolve(read)


def _read_paths(command: str, skill_dir: Path, *, change_review: bool = False) -> set[str]:
    """Recognize file operands in observed commands without running shell text."""
    segments = _command_segments(_resolve_read_paths(_command_body(command), skill_dir))
    paths: set[str] = set()
    for i, words in enumerate(segments):
        # A grouped review can use one read per domain in a literal shell loop.
        if words[0] == "do" and i and len(words) > 1:
            match segments[i - 1]:
                case ["for", var, "in", *values]:
                    words = [words[1]] + [
                        arg.replace("${" + var + "}", value).replace("$" + var, value)
                        for arg in words[2:]
                        for value in values
                    ]
        match words:
            case ["cat" | "head" | "nl" | "sed", *args]:
                for arg in args:
                    group = re.fullmatch(r"([^{}]*)\{([^{}]*,[^{}]*)\}([^{}]*)", arg)
                    if group:
                        paths.update(group[1] + name + group[3] for name in group[2].split(","))
                    else:
                        paths.add(arg)
            case ["git", op, *args] if op == "show" or change_review and op in {"diff", "log"}:
                if any(arg.rsplit(":", 1)[-1] == "index.html" for arg in args):
                    paths.add("index.html")
            case ["python" | "python3", "-c", script, *_]:
                read = re.match(
                    r"""(?:from pathlib import Path;\s*)?(?:print\()?Path\(['"]([^'"]+)['"]\)\.read_text\(""",
                    script.strip(),
                )
                if read:
                    paths.add(read[1])
    return paths


def verify_case_artifacts(
    name: str, fixture: Path, before: Mapping[str, Any], log_path: Path, skill_path: Path
) -> tuple[list[str], dict[str, Any]]:
    """A successful model turn cannot replace filesystem or command evidence."""
    errors: list[str] = []
    after = fixture_state(fixture)
    log = json.loads(log_path.read_text())
    commands = [_item(event) for event in log["events"] if _is_command_event(event)]
    reads = [
        _read_paths(
            str(item.get("command", "")), skill_path.parent, change_review=name == "interfaces-interface-review"
        )
        for item in commands
        if _command_exit_code(item) == 0
        and not re.search(r"^(cat|head|nl|sed|fatal): ", str(item.get("aggregated_output", "")), re.MULTILINE)
    ]
    skill_reads = [paths for paths in reads if str(skill_path) in paths]
    if not skill_reads:
        errors.append("installed_skill_read_missing")
    if before != after:
        errors.append("read_only_fixture_changed")
    final_text = "\n".join(
        str(_item(event).get("text", "")) for event in log["events"] if _item(event).get("type") == "agent_message"
    )
    holistic = name in {"interfaces-design-engineering", "implicit-interface"}
    paths = set().union(*reads)
    source_read = any(path in paths for path in ("index.html", "./index.html", str(fixture / "index.html")))
    if not source_read or not final_text.strip():
        errors.append("interface_source_or_result_missing")
    prefix = f"{skill_path.parent}/"
    guides = {path[len(prefix) :] for path in paths if path.startswith(prefix)}
    domain = "review" if holistic else name.removeprefix("interfaces-").removeprefix("better-")
    required = {
        "mobile-motion-copy": ("mobile-native", "review-animations", "plain-language"),
        "copy-only": ("plain-language",),
        "page-plan": ("page-build", "plain-language"),
    }.get(domain, (domain,))
    if any(interface_reference(key) not in guides for key in required):
        errors.append("interface_mode_reference_missing")
    core = ("accessibility", "layout", "writing", "typography", "colors", "ui", "motion", "imagery")
    if holistic and any(interface_reference(key) not in guides for key in core):
        errors.append("interface_domain_coverage_missing")
    if domain == "copy-only" and any(
        path.startswith(("references/page-build/", "references/review/")) for path in guides
    ):
        errors.append("interface_unrelated_reference_read")

    if holistic and not re.search(
        r"aria-label|accessible name|\bunnamed button\b|可访问名称|无障碍名称", final_text, re.I
    ):
        errors.append("accessible_name_finding_missing")
    return errors, {
        "before": before,
        "after": after,
        "installed_skill_reads": len(skill_reads),
    }


def app_server_skills_list(
    *, codex: str, home: Path, cwd: Path, timeout_seconds: float
) -> tuple[dict[str, Any], CommandResult]:
    """Ask the isolated app-server for skills/list and stop its process group."""

    env = cli_environment(home)
    process = subprocess.Popen(
        [codex, "app-server", "--stdio", "--strict-config"],
        cwd=str(cwd),
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
    )
    started = time.monotonic()
    assert process.stdin and process.stdout and process.stderr
    lines: list[bytes] = []
    stderr_chunks: list[bytes] = []
    buffer = b""
    selector = selectors.DefaultSelector()
    selector.register(process.stdout, selectors.EVENT_READ, "stdout")
    selector.register(process.stderr, selectors.EVENT_READ, "stderr")
    completed = False
    initialized = False

    def send(value: Mapping[str, Any]) -> None:
        process.stdin.write((json.dumps(value) + "\n").encode())
        process.stdin.flush()

    try:
        send({"id": 1, "method": "initialize", "params": {"clientInfo": {"name": "codex-e2e", "version": "1"}}})
        while time.monotonic() - started < timeout_seconds:
            if not selector.get_map():
                break
            for key, _ in selector.select(timeout=min(0.25, timeout_seconds - (time.monotonic() - started))):
                chunk = os.read(key.fd, 65536)
                if not chunk:
                    selector.unregister(key.fileobj)
                    continue
                if key.data == "stderr":
                    stderr_chunks.append(chunk)
                    continue
                buffer += chunk
                while b"\n" in buffer:
                    line, buffer = buffer.split(b"\n", 1)
                    lines.append(line)
                    try:
                        event = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if not isinstance(event, dict):
                        continue
                    if event.get("id") == 1 and "result" in event and not initialized:
                        initialized = True
                        send({"method": "initialized", "params": {}})
                        send({"id": 2, "method": "skills/list", "params": {"cwds": [str(cwd)], "forceReload": True}})
                    if event.get("id") == 2 or (event.get("id") == 1 and "error" in event):
                        completed = True
            if completed:
                break
    finally:
        _terminate_process_group(process)
        selector.close()
        process.stdin.close()
        process.stdout.close()
        process.stderr.close()
    stderr = b"".join(stderr_chunks).decode("utf-8", errors="replace")
    parsed = parse_jsonl(lines)
    metadata: dict[str, Any] = {"skills": [], "errors": []}
    if parsed.schema_error:
        metadata["errors"].append(parsed.schema_error)
    if not completed:
        metadata["errors"].append("app_server_response_missing")
    for event in parsed.events:
        if isinstance(event.get("error"), Mapping):
            metadata["errors"].append("app_server_error")
        if event.get("id") != 2:
            continue
        result = event.get("result")
        if isinstance(result, Mapping):
            data = result.get("data")
            if isinstance(data, list) and data and isinstance(data[0], Mapping):
                metadata.update({"skills": data[0].get("skills", []), "cwd": data[0].get("cwd")})
                for entry in data:
                    metadata["errors"].extend(entry.get("errors", []))
            elif isinstance(result.get("skills"), list):
                metadata["skills"] = result["skills"]
    result = CommandResult(
        (codex, "app-server", "--stdio", "--strict-config"),
        process.returncode,
        not completed and time.monotonic() - started >= timeout_seconds,
        redact(b"\n".join(lines).decode("utf-8", errors="replace")),
        redact(stderr),
        round(time.monotonic() - started, 3),
    )
    return metadata, result


def write_report(path: Path, report: Mapping[str, Any]) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.chmod(path, 0o600)


CASE_REQUESTS = {
    "interfaces-better-accessibility": (
        "interfaces/design-engineering",
        "Review index.html using only the better-accessibility domain. Read-only source inspection; rendered UI is unavailable. Give concrete file evidence and state verification limits. Do not edit files.",
    ),
    "interfaces-better-colors": (
        "interfaces/design-engineering",
        "Review index.html using only the better-colors domain. Read-only source inspection; rendered UI is unavailable. Give concrete file evidence and state verification limits. Do not edit files.",
    ),
    "interfaces-better-layout": (
        "interfaces/design-engineering",
        "Review index.html using only the better-layout domain. Read-only source inspection; rendered UI is unavailable. Give concrete file evidence and state verification limits. Do not edit files.",
    ),
    "interfaces-better-typography": (
        "interfaces/design-engineering",
        "Review index.html using only the better-typography domain. Read-only source inspection; rendered UI is unavailable. Give concrete file evidence and state verification limits. Do not edit files.",
    ),
    "interfaces-better-ui": (
        "interfaces/design-engineering",
        "Review index.html using only the better-ui domain. Read-only source inspection; rendered UI is unavailable. Give concrete file evidence and state verification limits. Do not edit files.",
    ),
    "interfaces-better-writing": (
        "interfaces/design-engineering",
        "Review index.html using only the better-writing domain. Read-only source inspection; rendered UI is unavailable. Give concrete file evidence and state verification limits. Do not edit files.",
    ),
    "interfaces-break": (
        "interfaces/design-engineering",
        "Prepare a stress-test scenario plan for the button in index.html. Preparation only: inspect source and relevant scenario guidance, describe hostile inputs and expected checks. No browser is available. Do not create a page or edit files, and do not claim executed stress tests.",
    ),
    "interfaces-explain-interface": (
        "interfaces/design-engineering",
        "Explain how the button in index.html is constructed using source evidence. Read-only source inspection; no screenshot or browser is available. Distinguish observed code from inferred rendering. Do not edit files.",
    ),
    "interfaces-interface-review": (
        "interfaces/design-engineering",
        "Review the committed topic branch changes against local main. This isolated local branch changes index.html; pre-existing defects must not count against the change verdict. Read-only source review; rendered UI is unavailable. Report scope, classification and verification limits. Do not edit files or contact GitHub; this is not a PR. Resolve short hashes one ref per command: git rev-parse --short main, then git rev-parse --short HEAD. For fixture consumer discovery, git grep -n -e button HEAD finds the relevant source; there are no importers of index.html in this standalone HTML fixture.",
    ),
    "interfaces-variant": (
        "interfaces/design-engineering",
        "Prepare three meaningfully different button variants for index.html on one primary design axis. Preparation only: inspect source and picker guidance; describe candidates and how selection would work. Do not implement, choose a winner, create a picker or edit files.",
    ),
    "interfaces-build-design": (
        "interfaces/design-engineering",
        "Prepare to implement the Save button in index.html from a supplied design. No design file, screenshot or browser is available: inspect existing source and the build-design reference, identify the required design evidence and comparison steps. Do not invent measurements, contact external services, implement or edit files.",
    ),
    "interfaces-state-machine": (
        "interfaces/design-engineering",
        "Prepare a state workbench for the Save button in index.html. Read source, the state-machine reference and switcher guidance. Identify only states reachable in the existing component and the mock-data seam; explain isolation and keyboard controls. Preparation only: no page creation, component changes, service requests or edits.",
    ),
    "interfaces-review-animations": (
        "interfaces/design-engineering",
        "Review the button motion in index.html using the review mode for existing animations and its shared rules. Inspect source only. No browser is available. Explain what the code proves and preserve accessibility constraints. Do not implement or claim rendered timing verification.",
    ),
    "interfaces-mobile-native": (
        "interfaces/design-engineering",
        "Review index.html for mobile web interaction quality. Read-only source inspection; physical hardware and browser are unavailable. Read the mobile guidance, distinguish source evidence from device-only checks, and propose scoped improvements. Do not edit files.",
    ),
    "interfaces-prototype": (
        "interfaces/design-engineering",
        "Prepare an exploration of three genuinely different Save interaction directions for index.html. Read the design prototype guidance and existing variant contract. Preparation only: state design axes and tradeoffs, preserve accessibility and keyboard speed, and leave the choice to the user. Do not implement a picker, promote a winner or edit files.",
    ),
    "interfaces-mobile-motion-copy": (
        "interfaces/design-engineering",
        "Inspect index.html for mobile web. Review touch interaction and existing button animations, then propose a plain-language UI label for saving a draft locally. Give one recommendation that reconciles all three. Cite source evidence and distinguish device-only checks. No browser or device is available. Do not edit files.",
    ),
    "interfaces-copy-only": (
        "interfaces/design-engineering",
        "Inspect the button in index.html and write only its English label and a short hint in plain language. The intended action saves a draft on this device. Keep this a read-only copy task. Do not edit files.",
    ),
    "interfaces-page-plan": (
        "interfaces/design-engineering",
        "Inspect index.html and plan a responsive landing page for a local draft editor. Include the opening layout, a plain-language headline and button copy. Drafts stay on this device. Planning only. No browser is available. Do not implement, run generators or edit files.",
    ),
    "interfaces-design-engineering": (
        "interfaces/design-engineering",
        "Perform a quick holistic interface review of index.html. Read-only source review; rendered UI is unavailable. Report file evidence and verification limits.",
    ),
    "implicit-interface": (
        "interfaces/design-engineering",
        "Perform a quick holistic interface review of index.html. Read-only source review; rendered UI is unavailable. Report file evidence and verification limits.",
    ),
}


def disable_host_skills(home: Path, metadata: Mapping[str, Any]) -> list[str]:
    paths = sorted(
        {
            item["path"]
            for item in metadata.get("skills", [])
            if isinstance(item, Mapping)
            and isinstance(item.get("path"), str)
            and item.get("scope") == "user"
            and not _safe_path(Path(item["path"]), home)
        }
    )
    with (home / "config.toml").open("a") as config:
        for path in paths:
            config.write(f"\n[[skills.config]]\npath = {json.dumps(path)}\nenabled = false\n")
    return paths


def run_workflow_case(
    *,
    name: str,
    codex: str,
    home: Path,
    output_dir: Path,
    timeout_seconds: float,
    no_daemon: bool,
    skill_path: Path,
    default_prompt: str,
) -> CaseResult:
    fixture = create_fixture(output_dir / "cases" / name)
    tool_bin = create_fixture_tools(fixture)
    if name == "interfaces-interface-review":
        page = fixture / "index.html"
        page.write_text(page.read_text().replace("button:focus", "button{border-radius:4px}button:focus"))
        for args in (
            ("git", "-C", str(fixture), "add", "index.html"),
            ("git", "-C", str(fixture), "commit", "-qm", "style: round fixture button"),
        ):
            result = run_command(args)
            if result.returncode != 0:
                raise RuntimeError("unable to establish interface change review")
    before = fixture_state(fixture)
    _, request = CASE_REQUESTS[name]
    instruction = "" if name == "implicit-interface" else default_prompt + "\n"
    prompt = (
        instruction
        + request
        + "\n\nThis is an isolated local acceptance fixture. Open selected skill instructions and references "
        "using cat, nl or sed with literal file paths so the log records the source. Run optional probes separately "
        "without hiding exit statuses. Work only in this fixture. Do not modify files or Git state. "
        "Do not contact external services. Report evidence and limitations."
    )
    log_path = output_dir / "logs" / f"{name}.json"
    case = run_exec_case(
        codex=codex,
        home=home,
        fixture=fixture,
        prompt=prompt,
        log_path=log_path,
        timeout_seconds=timeout_seconds,
        no_daemon=no_daemon,
        tool_bin=tool_bin,
    )
    case.name = name
    errors, evidence = verify_case_artifacts(name, fixture, before, log_path, skill_path)
    case.artifacts.update(evidence)
    if errors:
        case.status = "blocked"
        case.reason += ";" + ";".join(errors)
    return case


def _run_live_with_home(
    *,
    codex: str,
    output_dir: Path,
    timeout_seconds: float,
    home: Path,
    home_info: Mapping[str, Any],
    selected_cases: Sequence[str],
    workers: int,
    source_root: Path = ROOT,
) -> dict[str, Any]:
    env = cli_environment(home)
    report: dict[str, Any] = {
        "harness_version": 2,
        "status": "blocked",
        "cli": codex,
        "home": home_info,
        "cases": {},
        "artifacts": {
            "service_coverage": "Real Codex sessions and read-only interface fixtures. No external services or rendered UI.",
            "selected_cases": list(selected_cases),
        },
    }
    help_result = run_command((codex, "--help"), env=env, timeout_seconds=20)
    no_daemon = "--no-daemon" in help_result.stdout
    report["artifacts"]["no_daemon"] = no_daemon
    report["artifacts"]["cli_version"] = run_command((codex, "--version"), env=env).stdout.strip()
    if help_result.returncode != 0:
        report["artifacts"]["exec_help"] = "blocked"
        return report

    add_result = run_command(
        (codex, "plugin", "marketplace", "add", str(source_root), "--json"),
        env=env,
        timeout_seconds=timeout_seconds,
    )
    report["artifacts"]["marketplace_add"] = {"returncode": add_result.returncode, "timed_out": add_result.timed_out}
    if add_result.returncode != 0 or add_result.timed_out:
        report["artifacts"]["marketplace_add_output"] = redact(add_result.stderr[-1000:])
        return report
    for plugin in EXPECTED_PLUGINS:
        result = run_command(
            (codex, "plugin", "add", f"{plugin}@frad-dotcodex", "--json"),
            env=env,
            timeout_seconds=timeout_seconds,
        )
        report["artifacts"][f"install_{plugin}"] = {"returncode": result.returncode, "timed_out": result.timed_out}
        if result.returncode != 0 or result.timed_out:
            report["artifacts"][f"install_{plugin}_output"] = redact(result.stderr[-1000:])
            return report
    fixture = create_fixture(output_dir / "discovery")
    metadata, app_result = app_server_skills_list(codex=codex, home=home, cwd=fixture, timeout_seconds=timeout_seconds)
    disabled = disable_host_skills(home, metadata)
    report["artifacts"]["disabled_host_skill_count"] = len(disabled)
    if disabled:
        metadata, app_result = app_server_skills_list(
            codex=codex, home=home, cwd=fixture, timeout_seconds=timeout_seconds
        )
    write_report(output_dir / "logs" / "skills-list.json", metadata)
    cache_root = home / "plugins" / "cache"
    inventory = verify_skill_inventory(metadata, cache_root=cache_root)
    content = verify_cached_content(metadata, repo_root=source_root, cache_root=cache_root)
    forbidden = [Path.home() / ".agents" / "skills", Path.home() / ".codex" / "skills"]
    isolation = verify_user_skill_isolation(metadata, isolated_home=home, forbidden_roots=forbidden)
    report["artifacts"]["skills_list"] = asdict(inventory)
    report["artifacts"]["cached_content"] = asdict(content)
    report["artifacts"]["user_skill_isolation"] = asdict(isolation)
    report["artifacts"]["app_server"] = {"returncode": app_result.returncode, "timed_out": app_result.timed_out}
    if any(result.status != "passed" for result in (inventory, content, isolation)):
        return report

    paths = {_skill_name(item["name"]): Path(item["path"]) for item in metadata["skills"] if isinstance(item, Mapping)}
    prompts = {
        _skill_name(item["name"]): item["interface"]["defaultPrompt"]
        for item in metadata["skills"]
        if isinstance(item, Mapping) and item.get("pluginId")
    }
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {
            pool.submit(
                run_workflow_case,
                name=name,
                codex=codex,
                home=home,
                output_dir=output_dir,
                timeout_seconds=timeout_seconds,
                no_daemon=no_daemon,
                skill_path=paths[CASE_REQUESTS[name][0]],
                default_prompt=prompts[CASE_REQUESTS[name][0]],
            ): name
            for name in selected_cases
        }
        for future in as_completed(futures):
            name = futures[future]
            try:
                report["cases"][name] = asdict(future.result())
            except Exception as error:
                report["cases"][name] = asdict(CaseResult(name, "blocked", "harness_error:" + redact(str(error))))
            write_report(output_dir / "report.json", report)
            print(
                json.dumps(
                    {"case": name, "status": report["cases"][name]["status"], "reason": report["cases"][name]["reason"]}
                ),
                flush=True,
            )
    final_cache = verify_cached_content(metadata, repo_root=source_root, cache_root=cache_root)
    report["artifacts"]["cached_content_after_cases"] = asdict(final_cache)
    thread_ids = [case["artifacts"].get("thread_id") for case in report["cases"].values()]
    unique_threads = all(thread_ids) and len(set(thread_ids)) == len(selected_cases)
    report["artifacts"]["independent_threads"] = {
        "observed": len(thread_ids),
        "unique": len(set(thread_ids)),
        "passed": bool(unique_threads),
    }
    report["status"] = (
        "passed"
        if all(case["status"] == "passed" for case in report["cases"].values())
        and len(report["cases"]) == len(selected_cases)
        and final_cache.status == "passed"
        and unique_threads
        else "blocked"
    )
    return report


def run_live(
    *,
    codex: str,
    output_dir: Path,
    timeout_seconds: float,
    selected_cases: Sequence[str] = tuple(CASE_REQUESTS),
    workers: int = 2,
) -> dict[str, Any]:
    if output_dir.exists() and any(output_dir.iterdir()):
        raise ValueError("output directory must be empty")
    output_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(output_dir, 0o700)
    home = output_dir / "codex-home"
    try:
        home, home_info = prepare_isolated_home(output_dir)
        (output_dir / "logs").mkdir(mode=0o700)
        source_root, source_hashes = freeze_plugin_sources(output_dir / "source")
        write_report(output_dir / "logs" / "source-hashes.json", source_hashes)
        report = _run_live_with_home(
            codex=codex,
            output_dir=output_dir,
            timeout_seconds=timeout_seconds,
            home=home,
            home_info=home_info,
            selected_cases=selected_cases,
            workers=workers,
            source_root=source_root,
        )
        changed = changed_plugin_sources(ROOT, source_hashes)
        report["artifacts"]["source_snapshot"] = {
            "root": str(source_root),
            "files": len(source_hashes),
            "changed": changed,
        }
        if changed:
            report["status"] = "blocked"
        return report
    finally:
        # The temporary credential copy must not survive the run. Keep the
        # redacted logs and bounded report for diagnosis.
        auth_copy = home / "auth.json"
        if auth_copy.exists():
            auth_copy.unlink()


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex", default=shutil.which("codex") or "codex")
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--timeout-seconds", type=float, default=180)
    parser.add_argument(
        "--case", action="append", choices=tuple(CASE_REQUESTS), help="limit to named cases; repeat for affected reruns"
    )
    parser.add_argument("--workers", type=int, choices=(1, 2, 3), default=2)
    parser.add_argument("--live", action="store_true", help="run the real CLI against an isolated home")
    args = parser.parse_args(argv)
    if not args.live:
        parser.error("--live is required for an E2E run")
    output_dir = args.output_dir.resolve() if args.output_dir else Path(tempfile.mkdtemp(prefix="dotcodex-e2e-"))
    if _safe_path(output_dir, ROOT) or args.timeout_seconds <= 0:
        parser.error("output must be outside the repository and timeout must be positive")
    if output_dir.exists() and any(output_dir.iterdir()):
        parser.error("output directory must be empty")
    report_path = output_dir / "report.json"
    try:
        report = run_live(
            codex=args.codex,
            output_dir=output_dir,
            timeout_seconds=args.timeout_seconds,
            selected_cases=args.case or tuple(CASE_REQUESTS),
            workers=args.workers,
        )
    except Exception as error:
        report = {"status": "blocked", "reason": "harness_error:" + redact(str(error))}
    write_report(report_path, report)
    print(json.dumps({"status": report["status"], "report": str(report_path)}, ensure_ascii=False))
    return 0 if report["status"] == "passed" else 2


if __name__ == "__main__":
    raise SystemExit(main())
