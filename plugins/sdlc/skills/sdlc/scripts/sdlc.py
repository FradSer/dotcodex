#!/usr/bin/env python3
"""SDLC artifact, evidence and adapter runner. Python 3.11+, Git; no dependencies."""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import math
import os
import re
import signal
import stat
import statistics
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

STAGES = ["intent", "design", "plan", "build", "test", "review", "deploy", "maintain"]
EVIDENCE = ("check", "eval", "review", "deploy")
BOUND = {
    "intent": ("INTENT.md",),
    "design": ("INTENT.md", "SPEC.md"),
    "plan": ("INTENT.md", "SPEC.md", "PLAN.md", "config", "evalSuite"),
}
DOCS = ["INTENT.md", "SPEC.md", "PLAN.md", "HANDOFF.md", "REVIEW.md"]
TASK_DOCS = ["INTENT.md", "SPEC.md", "PLAN.md", "HANDOFF.md"]
SECTIONS = {
    "INTENT.md": ["Problem", "Proposed outcome", "Affected users and systems", "Constraints", "Open questions"],
    "SPEC.md": [
        "Requirements",
        "Design",
        "Constraint mapping",
        "Open questions",
        "Areas of concern",
        "Policy versions",
    ],
    "PLAN.md": ["Changes", "Sequence", "Verification", "Risks and alternatives", "Policy versions"],
    "HANDOFF.md": ["Current state", "Decisions", "Verification", "Blockers", "Next steps"],
}
ASSETS = Path(__file__).resolve().parents[1] / "assets"
_PROJECT: Path | None = None
_RECORD: Path | None = None
_ABORTED: dict[str, Any] | None = None
INTENT_SOURCE = "<!-- intent:event:"


def require(condition: Any, message: str) -> None:
    if not condition:
        raise ValueError(message)


def stamp() -> str:
    return datetime.now(UTC).isoformat()


def digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def open_regular(path: Path, flags: int) -> int:
    fd = os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        info = os.fstat(fd)
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, f"Unsafe document: {path}")
        return fd
    except BaseException:
        os.close(fd)
        raise


def read(path: Path) -> str:
    with os.fdopen(open_regular(path, os.O_RDONLY), "r", encoding="utf-8") as stream:
        return stream.read()


def write(path: Path, value: Any) -> None:
    text = value if isinstance(value, str) else json.dumps(value, indent=2, ensure_ascii=False) + "\n"
    if path.exists() or path.is_symlink():
        read(path)
    fd, temporary = tempfile.mkstemp(prefix=".sdlc-", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as stream:
            stream.write(text)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def run(argv: list[str], cwd: Path, data: Any = None, timeout: int = 120) -> dict[str, Any]:
    require(
        isinstance(argv, list) and bool(argv) and all(isinstance(v, str) and v for v in argv),
        "Commands must be nonempty argv arrays",
    )
    require(isinstance(timeout, int) and 1 <= timeout <= 900, "Command timeout must be 1..900 seconds")
    # A temporary file bounds memory even when an adapter produces large output.
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        process = subprocess.Popen(argv, cwd=cwd, stdin=subprocess.PIPE, stdout=out, stderr=err, start_new_session=True)
        try:
            process.communicate(json.dumps(data).encode() if data is not None else b"", timeout=timeout)
        except BaseException:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
            raise
        out.seek(0)
        err.seek(0)
        return {
            "code": process.returncode,
            "stdout": out.read(1_000_000).decode(errors="replace"),
            "stderr": err.read(32_000).decode(errors="replace"),
        }


def git(cwd: Path, *args: str) -> str:
    result = run(["git", *args], cwd)
    require(result["code"] == 0, "Git command failed: " + result["stderr"])
    return result["stdout"].strip()


def workspace_root(cwd: Path) -> Path:
    """Use the current Git worktree, retaining directory-scoped non-Git hooks."""
    cwd = cwd.resolve(strict=True)
    require(cwd.is_dir(), "cwd must be an existing directory")
    result = run(["git", "rev-parse", "--show-toplevel"], cwd, timeout=5)
    if result["code"] == 0:
        root = Path(result["stdout"].removesuffix("\n")).resolve(strict=True)
        require(cwd.is_relative_to(root), "Git root does not contain cwd")
        return root
    # Do not silently create a second task when existing Git metadata is broken.
    require(
        not any((parent / ".git").exists() or (parent / ".git").is_symlink() for parent in (cwd, *cwd.parents)),
        "Cannot resolve the Git worktree: " + result["stderr"],
    )
    return cwd


def confined(base: Path, name: str) -> Path:
    relative = Path(name)
    require(not relative.is_absolute() and ".." not in relative.parts, "Path escapes the workspace")
    current = base
    for part in relative.parts:
        current = current / part
        require(not current.is_symlink(), "Symbolic link in managed path: " + str(current))
    require(current.resolve().is_relative_to(base.resolve()), "Path escapes the workspace")
    return current


def project_dir(cwd: Path, *, create: bool = True) -> Path:
    root = confined(global_home(create=create), "projects/" + project_id(cwd))
    if create:
        root.mkdir(parents=True, exist_ok=True, mode=0o700)
    return root


def registry_data() -> dict[str, Any]:
    registry = confined(_PROJECT, "registry.json")
    try:
        data = json.loads(read(registry))
    except FileNotFoundError:
        return {"version": 1, "worktrees": {}, "aborted": {}}
    require(
        isinstance(data, dict)
        and data.get("version") == 1
        and isinstance(data.get("worktrees"), dict)
        and isinstance(data.setdefault("aborted", {}), dict),
        "Invalid SDLC registry",
    )
    return data


def select_record(cwd: Path, args: dict[str, Any]) -> None:
    global _RECORD, _ABORTED
    data = registry_data()
    key = str(cwd)
    record_id = data["worktrees"].get(key)
    if key in data["worktrees"]:
        require(
            isinstance(record_id, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,239}", record_id),
            "Invalid record id in SDLC registry",
        )
    # A selector can confirm the binding, never redirect an operation to another worktree.
    if "recordId" in args:
        require(args["recordId"] == record_id, "Record does not match the active task in this worktree")
    _RECORD = confined(_PROJECT, "tasks/" + record_id) if record_id else None
    _ABORTED = data["aborted"].get(key)


def resolve_context(cwd: Path, args: dict[str, Any], *, create: bool = False) -> None:
    global _PROJECT
    _PROJECT = project_dir(cwd, create=create)
    select_record(cwd, args)


def set_active(cwd: Path, record: Path, *, finish: bool = False, aborted: dict[str, Any] | None = None) -> None:
    """Publish only completed lifecycle transitions. Ordinary events never register a task."""
    with locked_global(_PROJECT):
        data = registry_data()
        key = str(cwd)
        worktrees = data["worktrees"]
        if finish:
            require(worktrees.get(key) == record.name, "Active task changed in this worktree")
            del worktrees[key]
            if aborted is not None:
                data["aborted"][key] = {"recordId": record.name, **aborted}
        else:
            require(key not in worktrees, "An active task exists in this worktree")
            worktrees[key] = record.name
            data["aborted"].pop(key, None)
        write(_PROJECT / "registry.json", {**data, "project": _PROJECT.name, "updated": stamp()})


def ensure_record(cwd: Path, task: str) -> Path:
    global _RECORD
    require(_RECORD is None, "An active task exists; archive or abort it before starting another")
    created = stamp()
    suffix = digest({"workspace": str(cwd), "created": created})[:8]
    # Pi accepts record IDs up to 80 characters. Keep the complete task in state.
    tail = f"-{re.sub(r'[^0-9]', '', created)[:14]}-{suffix}"
    _RECORD = confined(_PROJECT, "tasks/" + task[: 80 - len(tail)] + tail)
    _RECORD.mkdir(parents=True, exist_ok=False, mode=0o700)
    return _RECORD


def load_state(root: Path) -> dict[str, Any]:
    state = json.loads(read(root / "state.json"))
    require(
        isinstance(state, dict)
        and state.get("version") == 1
        and state.get("stage") in STAGES
        and state.get("recordId") == root.name,
        "Invalid workflow state in state.json",
    )
    return state


def regular(path: Path) -> bool:
    return path.is_file() and not path.is_symlink()


def document_path(cwd: Path, name: str) -> Path:
    if name == "REVIEW.md":
        return _PROJECT / name
    return _RECORD / name if _RECORD is not None else cwd / name


def seed(target: Path, legacy: Path, template: Path) -> None:
    if not target.exists():
        write(target, read(legacy) if regular(legacy) else read(template))


def doc(cwd: Path, name: str) -> str:
    source = document_path(cwd, name)
    if name == "REVIEW.md" and not regular(source):
        source = ASSETS / "REVIEW.md"
    text = read(source)
    # Hook quotations are preserved on disk but excluded from the approved summary.
    return text.split(INTENT_SOURCE, 1)[0].rstrip() if name == "INTENT.md" else text


def write_doc(name: str, text: str) -> None:
    require(_RECORD is not None and name in TASK_DOCS, "Unsupported SDLC document")
    write(confined(_RECORD, name), text)


def checkpoint_text(text: str, lifecycle: str, reference: str, at: str) -> str:
    start, end = "<!-- sdlc:lifecycle:start -->", "<!-- sdlc:lifecycle:end -->"
    status = {
        "started": "started; refresh the current state before task work",
        "ended": "turn ended; not proof of task completion",
        "interrupted": "interrupted; work may remain",
        "error": "error; task outcome is unverified",
    }[lifecycle]
    block = f"{start}\n## Latest lifecycle checkpoint\nTurn: {reference}\nUpdated: {at}\nStatus: {status}.\n{end}\n"
    starts = [match for match in re.finditer(r"(?m)^" + re.escape(start) + r"\r?$", text)]
    ends = [match for match in re.finditer(r"(?m)^" + re.escape(end) + r"\r?$", text)]
    if not starts and not ends:
        return text.rstrip("\n") + "\n\n" + block
    require(
        text.count(start) == 1
        and text.count(end) == 1
        and len(starts) == 1
        and len(ends) == 1
        and starts[0].start() < ends[0].start(),
        "HANDOFF.md has malformed lifecycle markers; preserve and repair them",
    )
    head = text[: starts[0].start()]
    tail = text[ends[0].end() :].lstrip("\n")
    return head + block + (("\n" + tail) if tail else "")


def append_intent_source(text: str, prompt: str, marker: str, reference: str, at: str) -> str:
    if marker in text.split("\n"):
        return text
    escaped = json.dumps(prompt, ensure_ascii=False) if "\r" in prompt else prompt.replace("\n", "\n> ")
    prefix = "> Source as a JSON string (preserves carriage returns):\n> " if "\r" in prompt else "> "
    source = f"\n{marker}\n<details>\n<summary>User request {reference} — {at}</summary>\n\n{prefix}{escaped}\n\n</details>\n"
    return text.rstrip("\n") + "\n" + source


def global_home(*, create: bool = True) -> Path:
    raw = os.environ.get("SDLC_HOME", "").strip()
    require(raw != "~", "SDLC_HOME must name a dedicated directory")
    target = Path(raw).expanduser() if raw else Path.home() / ".sdlc"
    require(target.is_absolute(), "SDLC_HOME must be an absolute path")
    require(not target.is_symlink(), "SDLC_HOME must not be a symbolic link")
    parent = target.parent.resolve()
    root = parent / target.name
    require(not root.is_symlink(), "SDLC_HOME must not be a symbolic link")
    if create:
        root.mkdir(parents=True, exist_ok=True, mode=0o700)
    return root


def project_id(cwd: Path) -> str:
    result = run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd, timeout=5)
    common = Path(result["stdout"].removesuffix("\n")).resolve(strict=True) if result["code"] == 0 else cwd
    return digest({"common": str(common)})[:16]


def method_provenance() -> dict[str, str]:
    root = Path(__file__).resolve().parents[1]
    manifest = root / "package.json"
    name, version = "sdlc", "unknown"
    if manifest.is_file():
        data = json.loads(read(manifest))
        name = str(data.get("name") or name)
        version = str(data.get("version") or version)
    else:
        plugin = root.parents[1] / ".codex-plugin/plugin.json"
        if plugin.is_file():
            data = json.loads(read(plugin))
            name = "codex:" + str(data.get("name") or "sdlc")
            version = str(data.get("version") or version)
    files = {}
    for folder in ("references", ASSETS.name, "scripts"):
        directory = root / folder
        if directory.is_dir():
            for path in sorted(directory.iterdir()):
                if path.is_file():
                    files[f"{folder}/{path.name}"] = digest(read(path))
    if (root / "SKILL.md").is_file():
        files["SKILL.md"] = digest(read(root / "SKILL.md"))
    return {"name": name, "version": version, "source": str(root), "digest": digest(files)}


def review_policy_ref(cwd: Path, *, default_template: bool = False) -> dict[str, str] | None:
    project_policy = (_PROJECT / "REVIEW.md") if _PROJECT is not None else None
    if project_policy is not None and project_policy.is_file() and not project_policy.is_symlink():
        return {"source": "REVIEW.md", "digest": digest(read(project_policy))}
    if default_template and (ASSETS / "REVIEW.md").is_file():
        return {"source": f"{ASSETS.name}/REVIEW.md", "digest": digest(read(ASSETS / "REVIEW.md"))}
    return None


def artifact_digests(cwd: Path) -> dict[str, str]:
    result = {}
    for name in DOCS:
        path = document_path(cwd, name)
        if regular(path):
            result[name] = digest(doc(cwd, name))
        elif name in TASK_DOCS:
            result[name] = "missing"
    return result


def bounded_token(value: Any, *, limit: int = 240) -> str:
    if not isinstance(value, str):
        return ""
    text = value.strip()
    return text if 0 < len(text) <= limit and "\n" not in text and "\r" not in text else ""


def actor_metadata(args: dict[str, Any]) -> dict[str, str]:
    provided = args.get("actor") if isinstance(args.get("actor"), dict) else {}
    raw_agent = (
        provided["agent"]
        if "agent" in provided
        else os.environ.get("SDLC_AGENT") or ("pi" if os.environ.get("PI_SESSION_ID") else "cli")
    )
    raw_session = (
        provided["session"]
        if "session" in provided
        else os.environ.get("SDLC_SESSION_ID") or os.environ.get("PI_SESSION_ID")
    )
    raw_source = (
        provided["source"]
        if "source" in provided
        else os.environ.get("SDLC_SESSION_FILE") or os.environ.get("PI_SESSION_FILE")
    )
    agent = bounded_token(raw_agent, limit=64)
    session = bounded_token(raw_session, limit=160)
    source = bounded_token(raw_source, limit=512)
    result = {"agent": agent or "cli"}
    if session:
        result["session"] = session
    if source:
        result["source"] = source
    return result


def append_jsonl(path: Path, item: dict[str, Any]) -> None:
    fd = open_regular(path, os.O_CREAT | os.O_WRONLY | os.O_APPEND)
    with os.fdopen(fd, "a", encoding="utf-8") as stream:
        stream.write(json.dumps(item, ensure_ascii=False) + "\n")


@contextmanager
def locked_global(path: Path) -> Iterator[None]:
    fd = open_regular(path / "lock", os.O_CREAT | os.O_RDWR)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def external_references(state: dict[str, Any]) -> dict[str, Any]:
    approvals = {}
    raw_approvals = state.get("approvals")
    for stage, item in raw_approvals.items() if isinstance(raw_approvals, dict) else []:
        if isinstance(item, dict) and bounded_token(item.get("reference")):
            approvals[stage] = {
                "role": bounded_token(item.get("role"), limit=64),
                "approver": bounded_token(item.get("approver"), limit=120),
                "reference": bounded_token(item.get("reference")),
                "digest": item.get("digest"),
                "at": item.get("at"),
            }
    refs: dict[str, Any] = {"approvals": approvals}
    raw_receipts = state.get("receipts")
    review = raw_receipts.get("review") if isinstance(raw_receipts, dict) else None
    if isinstance(review, dict):
        entry = {"digest": review.get("digest"), "passed": review.get("passed"), "at": review.get("at")}
        if isinstance(review.get("policy"), dict):
            entry["policy"] = review["policy"]
        reference = bounded_token(review.get("reference"))
        if reference:
            entry["reference"] = reference
        if isinstance(review.get("fixes"), list):
            entry["fixes"] = [bounded_token(v) for v in review["fixes"] if bounded_token(v)]
        refs["review"] = entry
    return refs


def record_global_task(
    cwd: Path,
    state: dict[str, Any],
    *,
    action: str,
    event_at: str | None = None,
    previous_stage: str | None = None,
    actor: dict[str, str] | None = None,
    passed: bool | None = None,
    extra: dict[str, Any] | None = None,
) -> Path:
    if not isinstance(state.get("method"), dict):
        state["method"] = method_provenance()
    require(_PROJECT is not None and _RECORD is not None, "No active SDLC record")
    project, target = _PROJECT, _RECORD
    record_id = str(state.get("recordId") or target.name)
    state["recordId"] = record_id
    policy_ref = review_policy_ref(cwd, default_template=True)
    if policy_ref is not None:
        state["reviewPolicy"] = policy_ref
    references = external_references(state)
    reviewed_policy = references.get("review", {}).get("policy") if isinstance(references.get("review"), dict) else None
    artifacts = artifact_digests(cwd)
    if action == "init" and not (project / "project.json").exists():
        write(
            project / "project.json", {"version": 1, "project": project.name, "workspace": str(cwd), "updated": stamp()}
        )
    write(
        target / "task.json",
        {
            "version": 1,
            "project": project.name,
            "task": state["task"],
            "recordId": record_id,
            "workspace": str(cwd),
            "stage": state["stage"],
            "created": state["created"],
            "updated": state.get("updated", state["created"]),
            "method": state["method"],
            "reviewPolicy": state.get("reviewPolicy"),
            "reviewedPolicy": reviewed_policy,
            "artifacts": artifacts,
            "references": references,
            **({"aborted": state["aborted"]} if action == "abort" else {}),
        },
    )
    normalized_actor = actor_metadata({"actor": actor}) if isinstance(actor, dict) else {"agent": "cli"}
    event: dict[str, Any] = {
        "version": 1,
        "at": event_at or state.get("updated", state["created"]),
        "project": project.name,
        "task": state["task"],
        "recordId": record_id,
        "action": action,
        "stage": state["stage"],
        "method": {
            "name": state["method"]["name"],
            "version": state["method"]["version"],
            "digest": state["method"]["digest"],
        },
        "actor": normalized_actor,
        "artifacts": artifacts,
        "references": references,
    }
    if previous_stage and previous_stage != state["stage"]:
        event["fromStage"] = previous_stage
    if state.get("reviewPolicy") is not None:
        event["reviewPolicy"] = state["reviewPolicy"]
    if reviewed_policy is not None:
        event["reviewedPolicy"] = reviewed_policy
    if passed is not None:
        event["passed"] = passed
    if extra:
        event.update(extra)
    append_jsonl(target / "events.jsonl", event)
    if action not in ("turn", "abort"):
        snapshot = confined(target, "snapshots/" + str(len((target / "events.jsonl").read_text().splitlines())))
        snapshot.mkdir(parents=True, exist_ok=True, mode=0o700)
        for name in TASK_DOCS:
            source = target / name
            if regular(source):
                write(snapshot / name, read(source))
    return target


def lock_directory(root: Path) -> int:
    """Open the same record inode across an abort move or a competing recovery."""
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    try:
        return os.open(root, flags)
    except FileNotFoundError:
        if root.parent.name != "tasks":
            raise
    try:
        return os.open(confined(root.parent.parent, "aborted/" + root.name), flags)
    except FileNotFoundError:
        # Another writer restored the record between our two open calls.
        return os.open(root, flags)


@contextmanager
def locked(root: Path, wait: float | None = None) -> Iterator[None]:
    """Serialize Python writers while keeping Pi's exclusive-create protocol."""
    deadline = None if wait is None else time.monotonic() + wait
    busy = "Another SDLC writer holds the task lock"
    directory = lock_directory(root)
    try:
        flags = os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK
        try:
            fd = os.open("engine.flock", flags | os.O_CREAT, 0o600, dir_fd=directory)
        except FileNotFoundError:
            # Concurrent creation on macOS can report ENOENT to a second opener.
            # Join the existing writer's inode only if its lock file now exists.
            fd = os.open("engine.flock", flags, dir_fd=directory)
        try:
            require(stat.S_ISREG(os.fstat(fd).st_mode), "Unsafe SDLC lock")
            while True:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    require(deadline is None or time.monotonic() < deadline, busy)
                    time.sleep(0.05)

            # A temporary second name for the locked inode excludes Pi's wx
            # writers. Only this inode can prove a marker is ours after SIGKILL.
            while True:
                try:
                    os.link(
                        "engine.flock", "engine.lock", src_dir_fd=directory, dst_dir_fd=directory, follow_symlinks=False
                    )
                    break
                except FileExistsError:
                    try:
                        marker = os.stat("engine.lock", dir_fd=directory, follow_symlinks=False)
                    except FileNotFoundError:
                        continue
                    if os.path.samestat(marker, os.fstat(fd)):
                        break
                    require(deadline is not None and time.monotonic() < deadline, busy)
                    time.sleep(0.05)
            try:
                require(os.fstat(fd).st_nlink == 2, "Unsafe SDLC lock")
                yield
            finally:
                # The containing task may now be under aborted/.
                os.unlink("engine.lock", dir_fd=directory)
        finally:
            os.close(fd)
    finally:
        os.close(directory)


def outside_workspace(cwd: Path, path: Path, message: str) -> Path:
    resolved = path.resolve()
    require(not resolved.is_relative_to(cwd), message)
    return resolved


def config(cwd: Path, *, allow_legacy: bool = True) -> dict[str, Any]:
    external = os.environ.get("SDLC_CONFIG_FILE", "").strip()
    if external:
        declared = Path(external)
        message = "SDLC_CONFIG_FILE must be an absolute path outside the agent workspace"
        require(declared.is_absolute() and not declared.is_relative_to(cwd), message)
        path = outside_workspace(cwd, declared, message)
    else:
        global_config = _PROJECT / "config.json" if _PROJECT is not None else None
        if global_config is not None and global_config.is_file():
            path = global_config
            if not allow_legacy:
                path = outside_workspace(cwd, path, "Managed SDLC configuration must be outside the agent workspace")
        else:
            require(allow_legacy, "No managed SDLC configuration: set SDLC_CONFIG_FILE")
            path = cwd / ".sdlc/config.json"
    require(path.is_file(), "No SDLC configuration: run init or set SDLC_CONFIG_FILE")
    value = json.loads(read(path))
    require(isinstance(value, dict) and value.get("version") == 1, "Unsupported SDLC configuration")
    return value


def policy(cwd: Path) -> dict[str, Any]:
    name = os.environ.get("SDLC_POLICY_FILE", "")
    require(
        bool(name) and Path(name).is_absolute(),
        "Configure an external SDLC_POLICY_FILE for approvals and service adapters",
    )
    path = outside_workspace(cwd, Path(name), "Approval policy must be outside the agent workspace")
    value = json.loads(read(path))
    require(value.get("version") == 1, "Unsupported managed policy")
    return value


def valid_doc(cwd: Path, name: str) -> None:
    text = doc(cwd, name)
    sections = re.findall(r"^## (.+)$", text, re.M)
    require(all(s in sections for s in SECTIONS[name]), f"{name}: missing required sections")
    require(not re.search(r"Pending summary|\bTODO\b|\bTBD\b|\[REQUIRED\]", text, re.I), f"{name}: unfinished content")
    for section in SECTIONS[name]:
        body = re.split(r"^## " + re.escape(section) + r"\s*$", text, flags=re.M)[1].split("\n## ", 1)[0].strip()
        require(bool(body), f"{name}: empty {section}")
    if name == "INTENT.md":
        require(sections == SECTIONS[name], "INTENT.md: use the exact five course sections")
        require(
            re.match(r"# Intent: .+\nAuthor: .+\. Status: .+\.", text), "INTENT.md: missing title, author or status"
        )
    if name in ("SPEC.md", "PLAN.md", "HANDOFF.md"):
        require("[INTENT.md](INTENT.md)" in text, f"{name}: missing relative intent link")
    if name == "PLAN.md":
        require("[SPEC.md](SPEC.md)" in text, "PLAN.md: missing specification link")
    if name == "HANDOFF.md":
        require(len(text.splitlines()) < 200, "HANDOFF.md: must stay below 200 lines")
        require(
            "No task progress has been recorded" not in text and "Not assessed." not in text,
            "HANDOFF.md: refresh current evidence and blockers",
        )


def path_digest(path: Path, fallback: str) -> str:
    # Hash link targets as text, never follow them into private files.
    if path.is_symlink():
        return digest({"link": os.readlink(path)})
    if path.is_file():
        with path.open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest()
    return fallback


def snapshot(cwd: Path, *, cfg: dict[str, Any] | None = None) -> dict[str, str]:
    files = git(cwd, "ls-files", "-co", "--exclude-standard", "-z").split("\0")
    tree = {}
    for name in sorted(set(files)):
        if not name or name.split("/")[0] in (".sdlc", ".git") or name in DOCS:
            continue
        tree[name] = path_digest(cwd / name, "deleted")
    if cfg is None:
        cfg = config(cwd)
    result = {"code": digest(tree), "config": digest(cfg)}
    suite = cfg.get("evalSuite")
    result["evalSuite"] = digest(read(Path(suite))) if isinstance(suite, str) and Path(suite).is_file() else "missing"
    managed = os.environ.get("SDLC_POLICY_FILE")
    result["policy"] = digest(read(Path(managed))) if managed and Path(managed).is_file() else "missing"
    head = run(["git", "rev-parse", "HEAD"], cwd)
    result["head"] = head["stdout"].strip() if head["code"] == 0 else "unborn"
    for name in ("INTENT.md", "SPEC.md", "PLAN.md", "REVIEW.md"):
        path = document_path(cwd, name)
        result[name] = digest(doc(cwd, name)) if regular(path) else "missing"
    return result


def stage_digest(current: dict[str, str], stage: str) -> str:
    keys = BOUND.get(stage)
    return digest({k: current.get(k) for k in keys}) if keys else digest(current)


def binding(cwd: Path, stage: str) -> str:
    return stage_digest(snapshot(cwd), stage)


def approve(cwd: Path, state: dict[str, Any], stage: str, role: str) -> dict[str, Any]:
    request = {"task": state["task"], "stage": stage, "role": role, "digest": binding(cwd, stage)}
    result = run(policy(cwd).get("approve", []), cwd, request)
    require(result["code"] == 0, "Approval verifier failed")
    answer = json.loads(result["stdout"])
    require(
        answer.get("approved") is True and all(answer.get(k) == v for k, v in request.items()),
        "Missing approval for this task, role and digest",
    )
    require(
        bool(answer.get("approver")) and bool(answer.get("reference")), "Approval must name its approver and reference"
    )
    require(
        binding(cwd, stage) == request["digest"],
        "The workspace changed while approval was checked; retry from current evidence",
    )
    return {**answer, "at": stamp()}


def disclosed_unchecked_work(results: Any) -> bool:
    unchecked = results.get("notChecked") if isinstance(results, dict) else None
    return isinstance(unchecked, list) and all(isinstance(item, str) and item.strip() for item in unchecked)


def current_receipts(cwd: Path, state: dict[str, Any], names: tuple[str, ...]) -> str:
    current = binding(cwd, "test")
    for name in names:
        receipt = state.get("receipts", {}).get(name, {})
        require(
            receipt.get("passed") is True and receipt.get("digest") == current,
            f"{name}: missing, failed or stale evidence; run it again",
        )
        if name == "review":
            recovery = (
                "rewind to review and rerun check, eval and review" if state["stage"] == "deploy" else "rerun review"
            )
            require(
                disclosed_unchecked_work(receipt.get("results")),
                f"review: missing unchecked work disclosure; {recovery}",
            )
    return current


def release_evidence(cwd: Path, state: dict[str, Any], names: tuple[str, ...]) -> None:
    current = current_receipts(cwd, state, names)
    require(state.get("approvals", {}).get("review", {}).get("digest") == current, "Code owner approval is stale")


def check_approvals(cwd: Path, state: dict[str, Any]) -> None:
    current = snapshot(cwd)
    index = STAGES.index(state["stage"])
    for stage in BOUND:
        if index > STAGES.index(stage):
            require(
                state.get("approvals", {}).get(stage, {}).get("digest") == stage_digest(current, stage),
                f"{stage}: approval is stale; rewind and review the changed artifact",
            )


def file_tree(root: Path) -> dict[str, str]:
    """Record final edit boundaries, including ignored files, without following links."""
    entries = {}
    for directory, folders, files in os.walk(root, followlinks=False):
        folders[:] = [name for name in folders if name != ".git"]
        for name in files + [name for name in folders if (Path(directory) / name).is_symlink()]:
            path = Path(directory) / name
            if path.name == ".git":
                continue
            relative = str(path.relative_to(root))
            entries[relative] = path_digest(path, "special-file")
    return entries


def evaluate(cwd: Path, cfg: dict[str, Any]) -> list[dict[str, Any]]:
    """Each case runs from its historical ref; the grader stays outside the checkout."""
    suite_message = "evalSuite must be an independent file outside the workspace"
    suite = cfg.get("evalSuite")
    require(isinstance(suite, str) and bool(suite), suite_message)
    suite_path = outside_workspace(cwd, Path(suite), suite_message)
    require(suite_path.is_file(), suite_message)
    suite = json.loads(read(suite_path))
    require(isinstance(suite, list) and bool(suite), "Evaluation suite is empty")
    results = []
    for case in suite:
        require(
            all(k in case for k in ("name", "from", "prompt", "mayChange", "runner", "checks")),
            "Invalid evaluation case",
        )
        require(
            bool(case["checks"]) and isinstance(case["mayChange"], list),
            "Evaluation checks and allowed paths are required",
        )
        self_test_exit = None
        if "selfTest" in case:
            try:
                probe = run(case["selfTest"], suite_path.parent, {"case": case["name"]}, case.get("timeout", 120))
                self_test_exit = probe["code"]
                error = probe["stderr"]
            except (OSError, ValueError, TypeError, subprocess.SubprocessError) as failure:
                self_test_exit = -1
                error = (type(failure).__name__ + ": " + str(failure))[:32_000]
            if self_test_exit != 0:
                results.append(
                    {
                        "name": case["name"],
                        "passed": False,
                        "selfTestExit": self_test_exit,
                        "error": error,
                        "stray": [],
                        "runnerExit": None,
                        "checkExits": [],
                    }
                )
                continue
        with tempfile.TemporaryDirectory(prefix="sdlc-eval-") as folder:
            checkout = Path(folder) / "work"
            git(cwd, "worktree", "add", "--detach", str(checkout), case["from"])
            try:
                # Copy current agent setup onto the historical source before recording baseline.
                for name in cfg.get("agentFiles", []):
                    require(not Path(name).is_absolute() and ".." not in Path(name).parts, "Invalid agent setup path")
                    source = confined(cwd, name)
                    if source.exists():
                        target = confined(checkout, name)
                        target.parent.mkdir(parents=True, exist_ok=True)
                        write(target, read(source))
                git(checkout, "add", "-A")
                git(
                    checkout,
                    "-c",
                    "user.name=SDLC eval",
                    "-c",
                    "user.email=eval@localhost",
                    "commit",
                    "--allow-empty",
                    "-qm",
                    "Agent setup under test",
                )
                baseline = git(checkout, "rev-parse", "HEAD")
                initial_files = file_tree(checkout)
                output = run(
                    case["runner"], checkout, {"prompt": case["prompt"], "cwd": str(checkout)}, case.get("timeout", 120)
                )
                changed = (
                    git(checkout, "diff", "--name-only", "-z", baseline)
                    + "\0"
                    + git(checkout, "ls-files", "-o", "--exclude-standard", "-z")
                ).split("\0")
                final_files = file_tree(checkout)
                changed = set(changed) | {
                    p for p in initial_files.keys() | final_files.keys() if initial_files.get(p) != final_files.get(p)
                }
                stray = sorted(
                    p
                    for p in changed
                    if p and not any(p == a or p.startswith(a.rstrip("/") + "/") for a in case["mayChange"])
                )
                checks = [
                    run(command, checkout, {"baseline": baseline, "case": case["name"]}) for command in case["checks"]
                ]
                results.append(
                    {
                        "name": case["name"],
                        "passed": output["code"] == 0 and not stray and all(c["code"] == 0 for c in checks),
                        "selfTestExit": self_test_exit,
                        "stray": stray,
                        "runnerExit": output["code"],
                        "checkExits": [c["code"] for c in checks],
                    }
                )
            finally:
                git(cwd, "worktree", "remove", "--force", str(checkout))
    return results


def metric_tier(values: list[float]) -> dict[str, Any]:
    require(
        isinstance(values, list)
        and len(values) >= 25
        and all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in values),
        "Need at least 25 finite hourly readings",
    )
    baseline = values[-721:-1]
    mean = statistics.mean(baseline)
    sigma = max(statistics.stdev(baseline), 0.01)
    tier = (
        3
        if values[-1] > mean + 3 * sigma
        else 2
        if (
            values[-1] > mean + 2 * sigma
            or sum(v > mean + sigma for v in values[-5:]) >= 4
            or all(v > mean for v in values[-8:])
        )
        else 1
        if values[-1] > mean + sigma
        else 0
    )
    return {"tier": tier, "mean": mean, "sigma": sigma, "latest": values[-1]}


def detect_metric(cwd: Path, args: dict[str, Any]) -> dict[str, Any]:
    root = _PROJECT
    detection = metric_tier(args.get("readings"))
    if detection["tier"] >= 2:
        # The diagnostic adapter is read-only by deployment policy. It returns a proto-spec.
        destination = confined(root, "inbox")
        destination.mkdir(exist_ok=True)
        event = args.get("event")
        require(
            isinstance(event, str) and re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", event),
            "A stable event id is required for metric deduplication",
        )
        target = destination / (event + ".json")
        if target.exists():
            return json.loads(read(target))
        response = run(
            policy(cwd).get("diagnose", []),
            cwd,
            {**detection, "event": event, "route": "read-only-diagnosis", "evidence": args.get("evidence")},
        )
        require(response["code"] == 0, "Metric diagnosis failed")
        finding = json.loads(response["stdout"])
        require(
            isinstance(finding.get("intent"), str) and finding["intent"].startswith("# Intent:"),
            "Diagnostic adapter must return an intent proto-spec",
        )
        record = {
            **detection,
            "event": event,
            "intent": finding["intent"],
            "at": stamp(),
            "route": "product-owner-triage",
            "actionsExecuted": False,
        }
        write(target, record)
        write(destination / (event + ".md"), finding["intent"])
        return record
    return {**detection, "actionsExecuted": False}


def guard(cwd: Path, tool_cwd: Path | None, args: dict[str, Any]) -> dict[str, Any]:
    if _RECORD is None:
        return {"passed": True, "active": False}
    stage = load_state(_RECORD)["stage"]
    tool = args.get("tool", "")
    data = args.get("input", {})
    require(isinstance(data, dict), "Invalid tool input")
    if re.search(r"(?:^|__)release$", tool):
        raise ValueError("Use the gated deploy action for release tools")
    paths = []
    if tool in ("write", "edit", "Write", "Edit"):
        paths = [data.get("path", data.get("file_path"))]
    elif tool == "apply_patch":
        patch = data.get("command", data.get("patch"))
        require(isinstance(patch, str), "apply_patch requires a patch string")
        headers = re.findall(
            r"^\*\*\* ((?:Add|Update|Delete) File|Move to):(?: ([^\r\n]*))?\r?$",
            patch,
            re.M,
        )
        require(any(kind != "Move to" for kind, _ in headers), "apply_patch requires a file header")
        paths = [name for _, name in headers]
    for name in paths:
        require(isinstance(name, str) and name.strip(), "Native edits require a nonempty file path")
        target = ((tool_cwd or cwd) / name).resolve()
        require(target.is_relative_to(cwd), "Write outside the active worktree is not allowed by the SDLC guard")
        parent = target.parent
        while not parent.exists():
            parent = parent.parent
        require(workspace_root(parent) == cwd, "Write into another Git worktree is not allowed by the SDLC guard")
        if stage in ("intent", "design", "plan"):
            raise ValueError(
                "Approve the implementation plan before editing worktree files; use the sdlc document action for SDLC documents, or abort the task"
            )
    return {"passed": True, "active": True}


def record_turn(cwd: Path, state: dict[str, Any], args: dict[str, Any], actor: dict[str, str]) -> dict[str, Any]:
    at = stamp()
    reference = bounded_token(args.get("reference"), limit=80) or digest({"actor": actor, "at": at})[:16]
    lifecycle = args.get("lifecycle")
    require(lifecycle in ("started", "ended", "interrupted", "error"), "Invalid lifecycle")
    prompt = args.get("prompt")
    session = actor.get("session")
    key = digest([actor["agent"], session, reference, lifecycle, prompt])
    first = lifecycle == "started"
    matching_start = False
    for line in read(_RECORD / "events.jsonl").split("\n"):
        if not line:
            continue
        event = json.loads(line)
        if event.get("eventId") == key:
            return {**state, "recorded": True, "active": True, "sessionFirstTurn": False}
        if event["action"] == "turn" and event.get("lifecycle") == "started" and session:
            previous = event.get("actor", {})
            if previous.get("session") == session and previous.get("agent") == actor["agent"]:
                first = False
                matching_start = matching_start or event.get("turn") == reference

    # A Codex terminal hook can arrive after its task has been replaced.
    if actor["agent"] == "codex" and lifecycle != "started" and not matching_start:
        return {"recorded": False, "active": True, "sessionFirstTurn": False}

    # Validate the checkpoint before appending a request. Only approval digests use
    # the shortened intent summary; new requests must retain every source block.
    handoff = checkpoint_text(doc(cwd, "HANDOFF.md"), lifecycle, reference, at)
    if isinstance(prompt, str) and prompt.strip():
        current = read(_RECORD / "INTENT.md")
        marker = INTENT_SOURCE + digest({"identity": reference, "prompt": prompt}) + " -->"
        write_doc("INTENT.md", append_intent_source(current, prompt, marker, reference, at))
    write_doc("HANDOFF.md", handoff)
    record_global_task(
        cwd,
        state,
        action="turn",
        actor=actor,
        passed=lifecycle == "ended",
        event_at=at,
        extra={"lifecycle": lifecycle, "turn": reference, "eventId": key},
    )
    return {**state, "recorded": True, "active": True, "sessionFirstTurn": first}


def restore_abort(root: Path, destination: Path) -> None:
    """Roll back a move whose worktree registration was never released."""
    journal = destination / ".abort-pending.json"
    before = json.loads(read(journal))
    require(before["recordId"] == root.name, "Mismatched abort journal")
    for name in ("state.json", "task.json"):
        if read(destination / name) != before[name]:
            write(destination / name, before[name])
    with os.fdopen(open_regular(destination / "events.jsonl", os.O_RDWR), "r+b") as stream:
        require(0 <= before["offset"] <= os.fstat(stream.fileno()).st_size, "Invalid abort log offset")
        stream.truncate(before["offset"])
    os.rename(destination, root)
    (root / journal.name).unlink()


def abort_task(cwd: Path, state: dict[str, Any], args: dict[str, Any], actor: dict[str, str]) -> dict[str, Any]:
    global _RECORD
    require(state["stage"] != "maintain", "Archive a task that reached maintain instead of aborting it")
    reason = bounded_token(args.get("reason"))
    require(bool(reason), "Abort requires a one-line reason of at most 240 characters")
    root = _RECORD
    destination = confined(_PROJECT, "aborted/" + root.name)
    require(not destination.exists(), "This task record already has an aborted copy")
    destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    # Publish the registry last. A journal travels with the directory so the next
    # locked command can also roll back a process killed between rename and commit.
    journal = root / ".abort-pending.json"
    before = {name: read(root / name) for name in ("state.json", "task.json")}
    with os.fdopen(open_regular(root / "events.jsonl", os.O_RDWR), "r+b") as stream:
        write(journal, {**before, "recordId": root.name, "offset": os.fstat(stream.fileno()).st_size})
    state["updated"] = stamp()
    state["aborted"] = {"reason": reason, "at": state["updated"]}
    state["globalRecord"] = str(destination)
    try:
        os.rename(root, destination)
        _RECORD = destination
        record_global_task(cwd, state, action="abort", actor=actor, passed=True, extra={"reason": reason})
        write(destination / "state.json", state)
        set_active(cwd, root, finish=True, aborted=state["aborted"])
    except BaseException:
        # A signal can interrupt set_active after its atomic registry replacement.
        # Only the persisted binding can tell us whether the move is committed.
        if root.exists():
            journal.unlink()
        elif registry_data()["worktrees"].get(str(cwd)) == root.name:
            restore_abort(root, destination)
            _RECORD = root
        else:
            (destination / journal.name).unlink()
        raise
    (destination / journal.name).unlink()
    return {
        "aborted": str(destination),
        "recordId": root.name,
        "reason": reason,
        "next": "Run init only when the user requests a new task.",
    }


def execute(cwd: Path, action: str, args: dict[str, Any], *, tool_cwd: Path | None = None) -> dict[str, Any]:
    if action == "init":
        git(cwd, "rev-parse", "--show-toplevel")
        task = args.get("task", datetime.now(UTC).strftime("%Y%m%dT%H%M%S"))
        require(isinstance(task, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}", task), "Invalid task id")
        root = ensure_record(cwd, task)
        state_path = root / "state.json"
        state = {
            "version": 1,
            "task": task,
            "stage": "intent",
            "created": stamp(),
            "method": method_provenance(),
            "approvals": {},
            "receipts": {},
        }
        preserved = [name for name in TASK_DOCS if regular(cwd / name)]
        for name in TASK_DOCS:
            seed(confined(root, name), cwd / name, ASSETS / name)
        seed(confined(_PROJECT, "REVIEW.md"), cwd / "REVIEW.md", ASSETS / "REVIEW.md")
        config_path = confined(_PROJECT, "config.json")
        if not config_path.exists():
            legacy_config = cwd / ".sdlc/config.json"
            write(
                config_path,
                json.loads(read(legacy_config))
                if legacy_config.is_file()
                else {"version": 1, "checks": [], "agentFiles": [], "evalSuite": None},
            )
        record = record_global_task(cwd, state, action="init", actor=actor_metadata(args), passed=True)
        state["globalRecord"] = str(record)
        state["project"] = _PROJECT.name
        write(state_path, state)
        set_active(cwd, root)
        return {
            **state,
            "workspace": str(cwd),
            "preservedArtifacts": preserved,
            "next": "Refresh preserved artifact summaries for this task before requesting approval."
            if preserved
            else "Capture the current intent before requesting approval.",
        }
    if action == "metric":
        return detect_metric(cwd, args)
    if action == "guard":
        return guard(cwd, tool_cwd, args)
    if action == "turn" and _RECORD is None:
        return {"recorded": False, "active": False, "aborted": _ABORTED}
    require(_RECORD is not None, "No active SDLC task in this worktree; run init")
    root = _RECORD
    state_path = root / "state.json"
    state = load_state(root)
    state["globalRecord"] = str(root)
    previous_stage = state["stage"]
    actor = actor_metadata(args)
    if action == "abort":
        return abort_task(cwd, state, args, actor)
    if action == "turn":
        return record_turn(cwd, state, args, actor)
    if action == "document":
        name = args.get("name")
        text = args.get("text")
        require(name in TASK_DOCS and isinstance(text, str), "document requires a name and text")
        if name == "INTENT.md" and regular(root / name):
            # A hook may have appended prompts after the caller read the summary.
            _, marker, sources = read(root / name).partition(INTENT_SOURCE)
            if marker:
                summary, _, supplied = text.partition(INTENT_SOURCE)
                if sources.startswith(supplied.rstrip()):
                    text = summary.rstrip() + "\n\n" + marker + sources
                else:
                    require(supplied.startswith(sources.rstrip()), "Reload INTENT.md and preserve its source records")
        write_doc(name, text)
        state["updated"] = stamp()
        state["globalRecord"] = str(
            record_global_task(
                cwd,
                state,
                action="document",
                previous_stage=previous_stage,
                actor=actor,
                passed=True,
                extra={"document": name},
            )
        )
        write(state_path, state)
        return state
    if action == "handoff":
        valid_doc(cwd, "HANDOFF.md")
        packet = (
            f"# SDLC handoff\nTask: {state['task']}\nStage: {state['stage']}\nRecord: {state['globalRecord']}\n\n"
            + doc(cwd, "HANDOFF.md")
        )
        return {"passed": True, "digest": digest(doc(cwd, "HANDOFF.md")), "packet": packet}
    if action == "status":
        return {**state, "workspace": str(cwd), "currentDigest": binding(cwd, state["stage"])}
    if action == "rewind":
        stage = args.get("stage")
        require(
            stage in STAGES and STAGES.index(stage) < STAGES.index(state["stage"]), "Rewind must name an earlier stage"
        )
        state["stage"] = stage
        state["approvals"] = {k: v for k, v in state["approvals"].items() if STAGES.index(k) < STAGES.index(stage)}
        state["receipts"] = {}
    elif action == "archive":
        require(state["stage"] == "maintain", "Only a task that reached maintain can be archived")
        valid_doc(cwd, "HANDOFF.md")
        require(
            isinstance(state.get("task"), str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}", state["task"]),
            "Invalid saved task id",
        )
        target = confined(_PROJECT, "archive/" + state["task"])
        if target.exists():
            # A completed snapshot is published atomically before unbinding.
            # A retry can finish the same record, never replace another one.
            saved = json.loads(read(target / "state.json"))
            require(saved.get("recordId") == root.name, "This task id already has an archive")
            state = saved
        else:
            target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            with tempfile.TemporaryDirectory(dir=target.parent) as temporary:
                pending = Path(temporary)
                for name in TASK_DOCS:
                    if (root / name).exists():
                        write(pending / name, read(root / name))
                state["updated"] = stamp()
                record_global_task(
                    cwd,
                    state,
                    action="archive",
                    previous_stage=previous_stage,
                    actor=actor,
                    passed=True,
                    extra={"archived": str(target)},
                )
                write(pending / "state.json", state)
                os.rename(pending, target)
        set_active(cwd, root, finish=True)
        return {
            "archived": str(target),
            "globalRecord": state["globalRecord"],
            "reviewPolicy": state.get("reviewPolicy"),
            "next": "Use a new worktree or explicitly replace the active artifact summaries before init.",
        }
    elif action in EVIDENCE[:3]:
        require(
            state["stage"] in ("build", "test", "review", "deploy"), "Evidence requires an approved implementation plan"
        )
        check_approvals(cwd, state)
        before = binding(cwd, "test")
        for downstream in {"check": ["review", "deploy"], "eval": ["review", "deploy"], "review": ["deploy"]}[action]:
            state["receipts"].pop(downstream, None)
        state["approvals"].pop("review", None)
        state["approvals"].pop("deploy", None)
        state["receipts"][action] = {
            "passed": False,
            "digest": before,
            "at": stamp(),
            "reason": "Run started; result pending",
        }
        write(state_path, state)
        if action == "check":
            commands = config(cwd).get("checks")
            require(
                isinstance(commands, list) and bool(commands),
                "Configure at least one verification command before plan approval",
            )
            results = []
            for command in commands:
                result = run(command["argv"], cwd, timeout=command.get("timeout", 120))
                results.append(
                    {
                        "name": command["name"],
                        "exit": result["code"],
                        "output": result["stdout"],
                        "error": result["stderr"],
                    }
                )
            passed = all(r["exit"] == 0 for r in results)
        elif action == "eval":
            results = evaluate(cwd, config(cwd))
            passed = all(r["passed"] for r in results)
        else:
            current_receipts(cwd, state, EVIDENCE[:2])
            policy_ref = review_policy_ref(cwd, default_template=True)
            require(policy_ref is not None, "Review policy is unavailable")
            state["reviewPolicy"] = policy_ref
            request = {
                "task": state["task"],
                "digest": before,
                "passes": ["bugs", "security", "compliance"],
                "artifacts": ["INTENT.md", "SPEC.md", "PLAN.md", "REVIEW.md"],
                "reviewPolicy": policy_ref,
            }
            answer = run(policy(cwd).get("review", []), cwd, request)
            results = json.loads(answer["stdout"]) if answer["code"] == 0 else {}
            passed = (
                answer["code"] == 0
                and isinstance(results, dict)
                and results.get("digest") == before
                and results.get("passes") == request["passes"]
                and type(results.get("important")) is int
                and results.get("important") == 0
                and isinstance(results.get("findings"), list)
                and disclosed_unchecked_work(results)
            )
        receipt = {
            "digest": before,
            "passed": passed and before == binding(cwd, "test"),
            "at": stamp(),
            "results": results,
        }
        if action == "review":
            receipt["policy"] = state.get("reviewPolicy")
            if answer["code"] == 0 and not disclosed_unchecked_work(results):
                receipt["reason"] = "Reviewer must disclose unchecked work in notChecked"
            reference = bounded_token(results.get("reference") if isinstance(results, dict) else None) or bounded_token(
                args.get("reference")
            )
            if reference:
                receipt["reference"] = reference
            fixes = (
                results.get("fixes")
                if isinstance(results, dict) and isinstance(results.get("fixes"), list)
                else args.get("fixes")
            )
            if isinstance(fixes, list):
                receipt["fixes"] = [bounded_token(v) for v in fixes if bounded_token(v)]
        state["receipts"][action] = receipt
    elif action == "advance":
        stage = state["stage"]
        check_approvals(cwd, state)
        valid_doc(cwd, "HANDOFF.md")
        if stage in ("intent", "design", "plan"):
            name = {"intent": "INTENT.md", "design": "SPEC.md", "plan": "PLAN.md"}[stage]
            valid_doc(cwd, name)
            if stage == "plan":
                cfg = config(cwd)
                require(
                    bool(cfg.get("checks")) and bool(cfg.get("evalSuite")),
                    "Configure checks and independent evalSuite before approving the plan",
                )
            state["approvals"][stage] = approve(cwd, state, stage, "engineer" if stage == "plan" else "product-owner")
        elif stage == "test":
            current_receipts(cwd, state, EVIDENCE[:2])
        elif stage == "review":
            current_receipts(cwd, state, EVIDENCE[:3])
            state["approvals"]["review"] = approve(cwd, state, stage, "code-owner")
        elif stage == "deploy":
            release_evidence(cwd, state, EVIDENCE)
        require(stage != "maintain", "Maintain waits for metrics or archive, not another stage")
        state["stage"] = STAGES[STAGES.index(stage) + 1]
    elif action == "deploy":
        require(state["stage"] == "deploy", "Deployment requires the deploy stage")
        state["receipts"]["deploy"] = {"passed": False, "at": stamp(), "reason": "Deployment requested; result pending"}
        write(state_path, state)
        check_approvals(cwd, state)
        release_evidence(cwd, state, EVIDENCE[:3])
        state["approvals"]["review"] = approve(cwd, state, "review", "code-owner")
        environment = args.get("environment", "dev")
        require(environment in ("dev", "staging", "production"), "Invalid deployment environment")
        adapters = policy(cwd).get("environments", {}).get(environment, {})
        require(
            all(adapters.get(k) for k in ("release", "status", "rollback")),
            "Configure release, status and rollback adapters",
        )
        if environment != "dev":
            approval = approve(cwd, state, "deploy", "release-manager" if environment == "production" else "engineer")
            state["approvals"]["deploy"] = approval
        pinned = snapshot(cwd)
        before = digest(pinned)
        for name in EVIDENCE[:3]:
            require(state["receipts"][name]["digest"] == before, "Evidence changed during release approval")
        require(state["approvals"]["review"]["digest"] == before, "Code owner approval changed during release approval")
        if environment != "dev":
            require(
                state["approvals"]["deploy"]["digest"] == before, "Release approval does not match the pinned version"
            )
        request = {"task": state["task"], "environment": environment, "digest": before, "version": pinned["head"]}
        require(
            request["version"] != "unborn" and not git(cwd, "status", "--porcelain", "--untracked-files=normal"),
            "Deploy only a clean committed revision; commit the source first",
        )
        require(binding(cwd, "test") == before, "Workspace changed before release; rerun verification")
        release, status, rollback = {"code": -1}, {"code": -1}, None
        healthy = False
        failure = None
        try:
            release = run(adapters["release"], cwd, request, adapters.get("timeout", 120))
            if release["code"] == 0:
                status = run(adapters["status"], cwd, request, adapters.get("timeout", 120))
                healthy = status["code"] == 0 and json.loads(status.get("stdout", "{}")).get("healthy") is True
        except (Exception, KeyboardInterrupt) as error:
            failure = type(error).__name__ + ": " + str(error)
        finally:
            if not healthy:
                try:
                    rollback = run(adapters["rollback"], cwd, request, adapters.get("timeout", 120))
                except (Exception, KeyboardInterrupt) as error:
                    rollback = {"code": -1}
                    failure = (failure or "") + "; rollback: " + type(error).__name__ + ": " + str(error)
            state["receipts"]["deploy"] = {
                "passed": healthy and before == binding(cwd, "test"),
                "digest": before,
                "at": stamp(),
                "environment": environment,
                "releaseExit": release["code"],
                "statusExit": status["code"],
                "rollbackExit": rollback["code"] if rollback else None,
                "failure": failure,
            }
            write(state_path, state)
    else:
        raise ValueError("Unknown action: " + action)
    state["updated"] = stamp()
    passed = state.get("receipts", {}).get(action, {}).get("passed") if action in EVIDENCE else True
    state["globalRecord"] = str(
        record_global_task(cwd, state, action=action, previous_stage=previous_stage, actor=actor, passed=passed)
    )
    write(state_path, state)
    return state


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action",
        choices=[
            "init",
            "status",
            "guard",
            "handoff",
            "document",
            "turn",
            "advance",
            "rewind",
            "archive",
            "abort",
            "check",
            "eval",
            "review",
            "deploy",
            "metric",
        ],
    )
    parser.add_argument("--cwd", type=Path, default=Path.cwd())
    parser.add_argument("--args", default="{}", help="JSON action arguments; adapter input is sent through stdin")
    parser.add_argument("--lock-wait", type=float, help="Maximum seconds to wait for the task lock")
    options = parser.parse_args()

    def interrupted(_signal: int, _frame: Any) -> None:
        raise KeyboardInterrupt("SDLC command interrupted")

    signal.signal(signal.SIGTERM, interrupted)
    try:
        tool_cwd = options.cwd.resolve(strict=True)
        cwd = workspace_root(tool_cwd)
        args = json.loads(options.args)
        require(isinstance(args, dict), "Action arguments must be an object")
        wait = options.lock_wait
        require(wait is None or math.isfinite(wait) and wait >= 0, "Lock wait must be finite and nonnegative")
        action = options.action
        project_action = action in ("init", "metric")
        resolve_context(cwd, args, create=project_action)
        # The guard always follows the worktree. A stale inherited selector may
        # neither keep a task alive nor redirect a command to its successor.
        inherited = os.environ.get("SDLC_RECORD_ID", "").strip()
        if inherited and "recordId" not in args and _RECORD is not None and action != "guard":
            require(inherited == _RECORD.name, "Record does not match the active task in this worktree")
        if action == "guard" or (_RECORD is None and not project_action):
            result = execute(cwd, action, args, tool_cwd=tool_cwd)
        else:
            selected = _RECORD
            with locked(_PROJECT if project_action else selected, wait):
                # A queued command may have been overtaken by init, archive or abort.
                select_record(cwd, args)
                if not project_action and _RECORD != selected:
                    require(action == "turn" and _RECORD is None, "Active task changed while waiting for the lock")
                elif not project_action and not selected.exists():
                    restore_abort(selected, confined(_PROJECT, "aborted/" + selected.name))
                result = execute(cwd, action, args, tool_cwd=tool_cwd)
        print(json.dumps(result, ensure_ascii=False))
        if options.action in EVIDENCE and result.get("receipts", {}).get(options.action, {}).get("passed") is not True:
            return 1
        return 0
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        print(json.dumps({"error": str(error), "action": options.action}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
