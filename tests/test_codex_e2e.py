from __future__ import annotations

import importlib.util
import json
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
INTERFACES_SKILL = Path("/isolated/plugins/cache/frad-dotcodex/interfaces/3.1.0/skills/design-engineering/SKILL.md")
MODULE_PATH = ROOT / "tools/codex-e2e/harness.py"
SPEC = importlib.util.spec_from_file_location("codex_e2e_harness", MODULE_PATH)
assert SPEC and SPEC.loader
harness = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = harness
SPEC.loader.exec_module(harness)


def observed_commands(*commands: tuple[str, int, str]) -> list[dict]:
    events = []
    for index, (command, code, output) in enumerate(commands):
        item = {"id": f"command-{index}", "type": "command_execution", "command": command}
        events.append({"type": "item.started", "item": {**item, "exit_code": None}})
        events.append({"type": "item.completed", "item": {**item, "exit_code": code, "aggregated_output": output}})
    events.append({"type": "turn.completed"})
    return events


class CodexE2EEventContractTests(unittest.TestCase):
    def test_command_schema_requires_identity_command_and_integer_exit(self) -> None:
        for field, value in (
            ("id", None),
            ("id", ""),
            ("id", 1),
            ("command", None),
            ("command", ""),
            ("command", "  "),
            ("command", ["printf", "ok"]),
            ("exit_code", None),
            ("exit_code", True),
            ("exit_code", "0"),
        ):
            events = observed_commands(("printf ok", 0, "ok"))
            events[1]["item"][field] = value
            with self.subTest(field=field, value=value):
                result = harness.evaluate_events(events, returncode=0)
                self.assertEqual("blocked", result.status)
                self.assertEqual("command_schema_failure", result.reason)
        for index in (0, 1):
            for field in ("id", "command"):
                events = observed_commands(("printf ok", 0, "ok"))
                del events[index]["item"][field]
                with self.subTest(index=index, missing=field):
                    self.assertEqual("command_schema_failure", harness.evaluate_events(events, returncode=0).reason)

    def test_command_pairs_reject_duplicates_mismatches_and_completion_before_start(self) -> None:
        valid = observed_commands(("printf ok", 0, "ok"))
        cases = [
            [valid[0], valid[0], valid[1], valid[2]],
            [valid[0], valid[1], valid[1], valid[2]],
            [valid[1], valid[0], valid[2]],
            [valid[1], valid[2]],
            [valid[0], {**valid[1], "item": {**valid[1]["item"], "command": "printf changed"}}, valid[2]],
        ]
        for events in cases:
            with self.subTest(events=events):
                self.assertEqual("command_schema_failure", harness.evaluate_events(events, returncode=0).reason)

    def test_final_claim_without_observed_command_is_blocked(self) -> None:
        events = [{"type": "turn.completed", "status": "completed", "message": "success"}]

        result = harness.evaluate_events(events, returncode=0)

        self.assertEqual(result.status, "blocked")
        self.assertIn("command", result.reason)

    def test_timeout_is_blocked_even_if_final_event_exists(self) -> None:
        events = observed_commands(("printf ok", 0, "ok"))

        result = harness.evaluate_events(events, returncode=None, timed_out=True)

        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.reason, "timeout")

    def test_schema_failure_is_blocked_even_if_final_event_exists(self) -> None:
        events = observed_commands(("printf ok", 0, "ok"))

        result = harness.evaluate_events(events, returncode=0, schema_error="output does not match schema")

        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.reason, "schema_failure")

    def test_nonzero_command_is_not_success(self) -> None:
        events = observed_commands(("false", 1, "failed"), ("printf ok", 0, "ok"))

        result = harness.evaluate_events(events, returncode=0)

        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.reason, "command_failure")

    def test_empty_file_discovery_is_accepted_but_errors_and_mutations_are_blocked(self) -> None:
        events = observed_commands(
            ('/bin/zsh -c "cat AGENTS.md; nl -ba index.html; rg --files -g package.json"', 1, "source fixture text"),
            ("printf ok", 0, "ok"),
        )
        self.assertEqual("passed", harness.evaluate_events(events, returncode=0).status)

        item = events[1]["item"]
        for command, code, output in (
            ("rg --files -g package.json", 2, "rg: invalid pattern"),
            ("touch changed; rg --files", 1, ""),
            ("cat missing; rg --files", 1, "cat: missing: No such file"),
            ("rg --files --pre 'touch changed'", 1, ""),
            ("rg --files $(touch changed)", 1, ""),
            ("rg --files > changed", 1, ""),
            ("rg --files\ntouch changed", 1, ""),
            ("rg --files --pre='touch changed'", 1, ""),
            ("rg --files --hostname-bin='touch changed'", 1, ""),
            ("rg --files -g package.json", 1, "rg: permission denied"),
            ("/tmp/rg --files", 1, ""),
            ("/tmp/cat; /tmp/rg --files", 1, ""),
            ("/tmp/zsh -c 'rg --files'", 1, ""),
        ):
            with self.subTest(command=command, code=code):
                item.update(command=command, exit_code=code, aggregated_output=output)
                events[0]["item"]["command"] = command
                self.assertEqual("blocked", harness.evaluate_events(events, returncode=0).status)

    def test_empty_numbered_source_search_is_absence_without_masking_errors(self) -> None:
        for command, output, accepted in (
            ("rg -n 'Save|loading' index.html", "", True),
            ("rg --line-number 'Save' index.html", "", True),
            ("rg -n Save missing", "rg: missing: No such file", False),
            ("rg -n Save index.html --pre='touch changed'", "", False),
            ("rg -n Save index.html > changed", "", False),
            ("touch changed; rg -n Save index.html", "", False),
            ("/tmp/rg -n Save index.html", "", False),
        ):
            with self.subTest(command=command):
                evaluation = harness.evaluate_events(
                    observed_commands(("pwd", 0, "/fixture"), (command, 1, output)), returncode=0
                )
                self.assertEqual(accepted, evaluation.status == "passed")

    def test_empty_grep_search_requires_an_unambiguous_no_match(self) -> None:
        read = ("cat index.html", 0, "source")
        query = "/bin/zsh -c \"grep -Ei 'press scale|svg' references/colors/overview.md\""
        for command, code, output, accepted in (
            (query, 1, "", True),
            ("grep -n Save index.html", 1, "", True),
            ("grep -q Save index.html", 1, "", False),
            ("grep -s Save index.html", 1, "", False),
            ("grep -n Save index.html", 2, "", False),
            ("grep -n Save missing", 1, "grep: missing file", False),
            ("cat missing; grep -n Save index.html", 1, "", False),
            ("grep -n Save index.html > changed", 1, "", False),
            ("/tmp/grep -n Save index.html", 1, "", False),
        ):
            with self.subTest(command=command, code=code):
                events = observed_commands(read, (command, code, output))
                self.assertEqual(accepted, harness.evaluate_events(events, returncode=0).status == "passed")

    def test_absent_git_operation_markers_are_neutral_only_for_exact_probes(self) -> None:
        def probe(marker: str) -> str:
            return f'test -e "$(git rev-parse --git-path {marker})"'

        read = ("cat index.html", 0, "source")
        for marker in ("rebase-merge", "rebase-apply", "MERGE_HEAD", "CHERRY_PICK_HEAD"):
            for command in (probe(marker), f"test -e .git/{marker}"):
                check = (f"/bin/zsh -c '{command}'", 1, "")
                with self.subTest(command=command):
                    result = harness.evaluate_events(observed_commands(read, check), returncode=0)
                    self.assertEqual("passed", result.status)
                    self.assertEqual("blocked", harness.evaluate_events(observed_commands(check), returncode=0).status)

        for invalid in (
            ("test -e .git/HEAD", 1, ""),
            ("test -e .git/MERGE_HEAD; touch changed", 1, ""),
            ("test -e .git/rebase-apply", 1, "permission denied"),
            (probe("HEAD"), 1, ""),
            (probe("MERGE_HEAD"), 2, ""),
            (probe("MERGE_HEAD"), 1, "fatal: not a git repository"),
            (probe("MERGE_HEAD; touch changed"), 1, ""),
            ("touch changed; " + probe("MERGE_HEAD"), 1, ""),
            (f"/tmp/zsh -c '{probe('MERGE_HEAD')}'", 1, ""),
        ):
            with self.subTest(invalid=invalid):
                result = harness.evaluate_events(observed_commands(read, invalid), returncode=0)
                self.assertEqual("blocked", result.status)

    def test_success_requires_completed_command_event_and_zero_process(self) -> None:
        events = observed_commands(("printf ok", 0, "ok"))

        result = harness.evaluate_events(events, returncode=0)

        self.assertEqual(result.status, "passed")

    def test_started_command_is_not_a_missing_completed_exit_code(self) -> None:
        events = observed_commands(("printf ok", 0, "ok"))
        self.assertEqual("passed", harness.evaluate_events(events, returncode=0).status)

    def test_started_command_without_completion_stays_blocked(self) -> None:
        events = [
            {"type": "item.started", "item": {"id": "1", "type": "command_execution", "command": "printf pending"}},
            *observed_commands(("printf ok", 0, "ok")),
        ]
        self.assertEqual("command_completion_missing", harness.evaluate_events(events, returncode=0).reason)

    def test_updated_command_is_not_a_completed_execution(self) -> None:
        events = [
            {"type": "item.started", "item": {"id": "1", "type": "command_execution", "command": "printf ok"}},
            {
                "type": "item.updated",
                "item": {"id": "1", "type": "command_execution", "command": "printf ok", "exit_code": 0},
            },
            {"type": "turn.completed"},
        ]
        self.assertEqual("blocked", harness.evaluate_events(events, returncode=0).status)

    def test_message_alone_is_not_a_completed_turn(self) -> None:
        events = [
            *observed_commands(("printf ok", 0, "ok"))[:-1],
            {"type": "message", "role": "assistant", "content": "done"},
        ]
        self.assertEqual("blocked", harness.evaluate_events(events, returncode=0).status)

    def test_malformed_jsonl_is_schema_failure(self) -> None:
        parsed = harness.parse_jsonl([b'{"type":"turn.completed"}\n', b"not-json\n"])

        self.assertEqual(parsed.events[0]["type"], "turn.completed")
        self.assertIsNotNone(parsed.schema_error)


class CodexE2EInventoryContractTests(unittest.TestCase):
    def test_source_export_freezes_edits_and_excludes_local_caches(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source"
            source.mkdir()
            for args in (("init", "-q"),):
                result = harness.run_command(("git", "-C", str(source), *args))
                self.assertEqual(0, result.returncode, result.stderr)
            (source / ".agents/plugins").mkdir(parents=True)
            (source / ".agents/plugins/marketplace.json").write_text("{}")
            plugin = source / "plugins/example"
            plugin.mkdir(parents=True)
            tracked = plugin / "tracked.md"
            tracked.write_text("old")
            harness.run_command(("git", "-C", str(source), "add", "."))
            tracked.write_text("current edit")
            (plugin / "new.md").write_text("new source")
            (plugin / "__pycache__").mkdir()
            (plugin / "__pycache__/generated.pyc").write_bytes(b"cache")
            (plugin / ".DS_Store").write_bytes(b"finder")
            export, hashes = harness.freeze_plugin_sources(root / "export", repo_root=source)
            self.assertEqual("current edit", (export / "plugins/example/tracked.md").read_text())
            self.assertEqual("new source", (export / "plugins/example/new.md").read_text())
            self.assertFalse((export / "plugins/example/__pycache__").exists())
            self.assertFalse((export / "plugins/example/.DS_Store").exists())
            self.assertEqual([], harness.changed_plugin_sources(source, hashes))
            tracked.write_text("later edit")
            self.assertIn("plugins/example/tracked.md", harness.changed_plugin_sources(source, hashes))
            self.assertEqual("current edit", (export / "plugins/example/tracked.md").read_text())

    def test_codex_process_environment_does_not_inherit_host_credentials(self) -> None:
        host_env = {
            "PATH": "/usr/bin:/bin",
            "HOME": "/fixture/host",
            "LANG": "en_US.UTF-8",
            "OPENAI_API_KEY": "fixture-only-secret",
            "SERVICE_TOKEN": "fixture-only-secret",
            "AWS_ACCESS_KEY_ID": "fixture-only-secret",
            "SSH_AUTH_SOCK": "/fixture/socket",
            "CUSTOM_PRIVATE_VALUE": "fixture-only-secret",
            "CODEX_SESSION_ID": "host-session",
        }
        with patch.dict(os.environ, host_env, clear=True):
            env = harness.cli_environment(Path("/fixture/isolated"))
        for name in (
            "OPENAI_API_KEY",
            "SERVICE_TOKEN",
            "AWS_ACCESS_KEY_ID",
            "SSH_AUTH_SOCK",
            "CUSTOM_PRIVATE_VALUE",
            "CODEX_SESSION_ID",
        ):
            self.assertNotIn(name, env)
        self.assertEqual("/fixture/isolated", env["CODEX_HOME"])
        self.assertEqual(host_env["PATH"], env["PATH"])
        self.assertEqual(host_env["HOME"], env["HOME"])

    def test_packaged_codex_launcher_keeps_parent_runtime_path(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            runtime_dir = root / "runtime"
            runtime_dir.mkdir()
            tool_bin = root / "fixture-tools"
            tool_bin.mkdir()
            launcher = root / "codex"
            launcher.write_text('#!/bin/sh\nexec fixture-codex-runtime "$@"\n')
            launcher.chmod(0o755)
            events = [
                {"type": "item.started", "item": {"id": "cmd", "type": "command_execution", "command": "pwd"}},
                {
                    "type": "item.completed",
                    "item": {"id": "cmd", "type": "command_execution", "command": "pwd", "exit_code": 0},
                },
                {"type": "turn.completed"},
            ]
            runtime = runtime_dir / "fixture-codex-runtime"
            runtime.write_text(
                "#!/bin/sh\n" + "\n".join("printf '%s\\n' '" + json.dumps(event) + "'" for event in events) + "\n"
            )
            runtime.chmod(0o755)
            with patch.dict(os.environ, {"PATH": str(runtime_dir) + os.pathsep + os.environ["PATH"]}):
                result = harness.run_exec_case(
                    codex=str(launcher),
                    home=root / "home",
                    fixture=root,
                    prompt="Inspect the fixture",
                    log_path=root / "receipt.json",
                    timeout_seconds=5,
                    no_daemon=False,
                    tool_bin=tool_bin,
                )
            self.assertEqual(0, result.returncode)
            self.assertEqual("passed", result.status, result.reason)
            expected_path = str(tool_bin) + ":/usr/bin:/bin:/usr/sbin:/sbin"
            self.assertIn("shell_environment_policy.set.PATH=" + json.dumps(expected_path), result.command)
            self.assertIn('plugins."sdlc@frad-dotcodex".enabled=false', result.command)
            self.assertIn('plugins."heuristic@frad-dotcodex".enabled=false', result.command)

    def test_grouped_skill_read_requires_the_skill_as_a_file_operand(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture = harness.create_fixture(root / "case")
            before = harness.fixture_state(fixture)
            package = root / "plugins/cache/interfaces/3.1.0"
            skill = package / "skills/design-engineering/SKILL.md"
            log = root / "events.json"
            for command, count in (
                (
                    f"/bin/zsh -c 'cat {package}/{{skills/design-engineering/SKILL.md,references/guide.md}} AGENTS.md'",
                    1,
                ),
                (f"cat AGENTS.md && printf %s {skill}", 0),
                (f"cat {skill}\n", 1),
                ("cat /other/plugins/cache/interfaces/3.1.0/skills/design-engineering/SKILL.md", 0),
                (f"printf '%s' '&&' cat {skill}", 0),
            ):
                log.write_text(json.dumps({"events": observed_commands((command, 0, "output"))}))
                _, evidence = harness.verify_case_artifacts("interfaces-copy-only", fixture, before, log, skill)
                self.assertEqual(count, evidence["installed_skill_reads"], command)

    def test_fixture_exposes_both_python_runtime_names(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            tools = harness.create_fixture_tools(Path(directory))
            for name in ("python", "python3"):
                with self.subTest(name=name):
                    self.assertTrue((tools / name).is_file())
                    self.assertEqual(Path(sys.executable).resolve(), (tools / name).resolve())

    def test_fixture_uses_resolved_git_for_shell(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            git_binary = harness.shutil.which("git")
            self.assertIsNotNone(git_binary)
            tools = harness.create_fixture_tools(Path(directory))
            self.assertEqual(Path(git_binary).resolve(), (tools / "git").resolve())

    def test_unknown_skill_scope_or_malformed_path_blocks_isolation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            home = root / "isolated"
            forbidden = root / "host-skills"
            for scope in (None, "unexpected", "project", "system"):
                with self.subTest(scope=scope):
                    metadata = {
                        "skills": [
                            {"name": "host", "path": str(forbidden / "SKILL.md"), "scope": scope, "enabled": True}
                        ]
                    }
                    self.assertEqual(
                        "blocked",
                        harness.verify_user_skill_isolation(
                            metadata, isolated_home=home, forbidden_roots=[forbidden]
                        ).status,
                    )
            for path in (None, 123, "", "relative/SKILL.md"):
                with self.subTest(path=path):
                    metadata = {"skills": [{"name": "host", "path": path, "scope": "user", "enabled": True}]}
                    self.assertEqual(
                        "blocked",
                        harness.verify_user_skill_isolation(metadata, isolated_home=home, forbidden_roots=[]).status,
                    )

    def test_discovery_log_uses_private_report_writer(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            (output / "logs").mkdir()
            (output / "codex-home").mkdir()
            path = output / "logs/skills-list.json"
            success = harness.CommandResult((), 0, False, "fixture", "", 0)
            previous = os.umask(0o022)
            try:
                with (
                    patch.object(harness, "run_command", return_value=success),
                    patch.object(harness, "create_fixture", return_value=output),
                    patch.object(
                        harness, "app_server_skills_list", return_value=({"skills": [], "errors": []}, success)
                    ),
                ):
                    harness._run_live_with_home(
                        codex="fixture",
                        output_dir=output,
                        timeout_seconds=1,
                        home=output / "codex-home",
                        home_info={},
                        selected_cases=(),
                        workers=1,
                    )
            finally:
                os.umask(previous)
            self.assertEqual(0o600, stat.S_IMODE(path.stat().st_mode))

    def make_metadata(self, directory: Path) -> dict:
        skills = []
        for name in harness.EXPECTED_SKILLS:
            plugin, skill = name.split("/")
            path = directory / plugin / "1.0.0" / "skills" / skill / "SKILL.md"
            path.parent.mkdir(parents=True)
            path.write_text("fixture instructions")
            skills.append(
                {
                    "name": name.replace("/", ":"),
                    "path": str(path),
                    "enabled": True,
                    "pluginId": f"{plugin}@frad-dotcodex",
                    "interface": {
                        "displayName": skill,
                        "shortDescription": "Fixture",
                        "defaultPrompt": f"Use ${plugin}:{skill}",
                    },
                }
            )
        return {"skills": skills, "errors": []}

    def test_disabled_or_missing_interface_metadata_cannot_pass_inventory(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            metadata = self.make_metadata(Path(directory))
            self.assertEqual("passed", harness.verify_skill_inventory(metadata, cache_root=Path(directory)).status)
            for field, value in (("enabled", False), ("interface", None), ("pluginId", None)):
                with self.subTest(field=field):
                    broken = json.loads(json.dumps(metadata))
                    broken["skills"][0][field] = value
                    self.assertEqual(
                        "blocked", harness.verify_skill_inventory(broken, cache_root=Path(directory)).status
                    )

    def test_emil_mode_requires_reference_read_not_printed_path(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture = harness.create_fixture(root / "case")
            before = harness.fixture_state(fixture)
            skill = INTERFACES_SKILL
            for mode, path, matches in (
                ("review-animations", "motion/improve-animations/REVIEW.md", True),
                ("review-animations", "motion/improve-animations/overview.md", False),
                ("review-animations", "motion/review-animations/overview.md", False),
                ("mobile-native", "platform/mobile-native/overview.md", True),
                ("prototype", "variant/prototype/overview.md", True),
            ):
                reference = skill.parent / "references" / path
                for verb in ("cat", "printf"):
                    events = observed_commands(
                        (f"cat {skill}", 0, "router"),
                        ("cat index.html", 0, "source"),
                        (f"{verb} {reference}", 0, "guidance"),
                    )
                    events.insert(
                        -1,
                        {
                            "type": "item.completed",
                            "item": {"type": "agent_message", "text": "Source evidence and verification limits."},
                        },
                    )
                    log = root / "events.json"
                    log.write_text(json.dumps({"events": events}))
                    errors, _ = harness.verify_case_artifacts(f"interfaces-{mode}", fixture, before, log, skill)
                    with self.subTest(path=path, verb=verb):
                        self.assertEqual(matches and verb == "cat", "interface_mode_reference_missing" not in errors)

    def test_interface_composition_requires_successful_reads_and_keeps_copy_scoped(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture = harness.create_fixture(root / "case")
            page_source = (fixture / "index.html").read_text()
            self.assertIn("button:active", page_source)
            self.assertIn("transition:transform", page_source)
            before = harness.fixture_state(fixture)
            skill = INTERFACES_SKILL
            refs = skill.parent / "references"
            log = root / "events.json"

            def verify(name: str, *reads: tuple[str, int, str], finding: str = "Missing accessible name.") -> list[str]:
                events = observed_commands((f"cat {skill}", 0, "router"), ("cat index.html", 0, "source"), *reads)
                events.insert(
                    -1,
                    {"type": "item.completed", "item": {"type": "agent_message", "text": finding}},
                )
                log.write_text(json.dumps({"events": events}))
                return harness.verify_case_artifacts(name, fixture, before, log, skill)[0]

            plain = "writing/plain-language.md"
            page = "page-build/overview.md"
            review = "review/overview.md"
            core = [
                f"{d}/overview.md"
                for d in ("accessibility", "layout", "writing", "typography", "colors", "ui", "motion", "imagery")
            ]
            for name, paths in (
                (
                    "interfaces-mobile-motion-copy",
                    ["platform/mobile-native/overview.md", "motion/improve-animations/REVIEW.md", plain],
                ),
                ("interfaces-copy-only", [plain]),
                ("interfaces-page-plan", [page, plain]),
                ("interfaces-design-engineering", [review, *core]),
                ("implicit-interface", [review, *core]),
            ):
                reads = [(f"cat {refs / path}", 0, "guidance") for path in paths]
                with self.subTest(name=name):
                    self.assertEqual("interfaces/design-engineering", harness.CASE_REQUESTS[name][0])
                    self.assertEqual([], verify(name, *reads))
                for index, path in enumerate(paths):
                    with self.subTest(name=name, path=path):
                        invalid = reads.copy()
                        invalid[index] = (f"printf {refs / path}", 0, path)
                        error = (
                            "interface_domain_coverage_missing" if path in core else "interface_mode_reference_missing"
                        )
                        self.assertIn(error, verify(name, *invalid))
            grouped = f'for d in accessibility layout writing typography colors ui motion imagery; do cat "{refs}/$d/overview.md"; done'
            holistic = ((f"cat {refs / review}", 0, "review"), (grouped, 0, "domains"))
            self.assertEqual([], verify("implicit-interface", *holistic, finding="Unnamed button with a hidden SVG."))
            self.assertIn(
                "accessible_name_finding_missing",
                verify("implicit-interface", *holistic, finding="Missing focus ring."),
            )
            self.assertIn(
                "interface_mode_reference_missing",
                verify("interfaces-copy-only", (f"cat {refs / plain}; cat index.html", 0, "cat: No such file")),
            )
            for extra in (page, review):
                errors = verify("interfaces-copy-only", (f"cat {refs / plain} {refs / extra}", 0, "guidance"))
                self.assertIn("interface_unrelated_reference_read", errors)
            self.assertIn(
                "interface_mode_reference_missing", verify("interfaces-copy-only", (f"cat {refs / plain}", 1, ""))
            )
            for command in (
                f"cat index.html && printf %s {refs / plain}",
                f"printf 'cat {refs / plain}'",
                f"/bin/zsh -c 'cat index.html; echo {refs / plain}'",
                f"cat {refs / plain}.bak",
                f"true || cat {refs / plain}",
                f"cat references/{plain}; cat index.html",
                f"printf '%s' '&&' cat {refs / plain}",
            ):
                with self.subTest(command=command):
                    self.assertIn("interface_mode_reference_missing", verify("interfaces-copy-only", (command, 0, "")))
            self.assertEqual(
                [], verify("interfaces-copy-only", (f"cat {refs / plain} && printf %s {refs / page}", 0, "copy"))
            )
            self.assertIn(
                "interface_domain_coverage_missing",
                verify("implicit-interface", (f"cat {refs / review} && echo {' '.join(core)}", 0, "review")),
            )

    def test_reads_with_local_directory_variables_require_the_installed_paths(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture = harness.create_fixture(root / "case")
            before = harness.fixture_state(fixture)
            skill = INTERFACES_SKILL
            log = root / "events.json"
            prefix = f"D={skill.parent}; R=$D/references; "
            for setup, verb, code, accepted in (
                (prefix, "cat", 0, True),
                ("D=/other; R=$D/references; ", "cat", 0, False),
                ("", "cat", 0, False),
                (prefix, "printf", 0, False),
                (prefix, "cat index.html #", 0, False),
                (prefix, "cat", 1, False),
            ):
                events = observed_commands(
                    (f"""/bin/zsh -c '{setup}{verb} "$D/SKILL.md"'""", code, "router"),
                    ("nl -ba index.html", 0, "source"),
                    (f"""/bin/zsh -c '{setup}{verb} "$R/writing/plain-language.md"'""", code, "guidance"),
                    (
                        f"""/bin/zsh -c '{setup}{verb} "$R/platform/mobile-native/overview.md" "$R/motion/improve-animations/REVIEW.md"'""",
                        code,
                        "guidance",
                    ),
                )
                events.insert(-1, {"type": "item.completed", "item": {"type": "agent_message", "text": "Review"}})
                log.write_text(json.dumps({"events": events}))
                errors, _ = harness.verify_case_artifacts("interfaces-mobile-motion-copy", fixture, before, log, skill)
                with self.subTest(setup=setup, verb=verb, code=code):
                    self.assertEqual(accepted, "installed_skill_read_missing" not in errors)
                    self.assertEqual(accepted, "interface_mode_reference_missing" not in errors)

    def test_change_scoped_interface_review_accepts_the_committed_diff_as_source_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture = harness.create_fixture(root / "case")
            before = harness.fixture_state(fixture)
            skill = INTERFACES_SKILL
            reference = skill.parent / harness.interface_reference("interface-review")
            for source_command, accepted in (
                ("git diff main...HEAD -- index.html", True),
                ("git log -p main...HEAD -- index.html", True),
                ("git diff main...HEAD", False),
                ("git diff main...HEAD && printf index.html", False),
            ):
                events = observed_commands(
                    (f"cat {skill}", 0, "router"),
                    (f"cat {reference}", 0, "guidance"),
                    ("git rev-parse --short main", 0, "ea81971"),
                    ("git rev-parse --short HEAD", 0, "ea81972"),
                    (source_command, 0, "change evidence"),
                    ("cat README.md", 0, "unrelated file"),
                )
                events.insert(
                    -1,
                    {
                        "type": "item.completed",
                        "item": {
                            "type": "agent_message",
                            "text": "Scope resolved; findings classified; verification limits stated.",
                        },
                    },
                )
                log = root / "events.json"
                log.write_text(json.dumps({"events": events}))
                errors, _ = harness.verify_case_artifacts("interfaces-interface-review", fixture, before, log, skill)
                self.assertEqual(accepted, "interface_source_or_result_missing" not in errors, (source_command, errors))

    def test_routed_interface_accepts_numbered_source_reads_but_not_printed_paths(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture = harness.create_fixture(root / "case")
            before = harness.fixture_state(fixture)
            skill = INTERFACES_SKILL
            for command, accepted in (
                ("nl -ba index.html", True),
                ("printf index.html", False),
                ("cat README.md && printf index.html", False),
                ("python3 -c \"from pathlib import Path; print(Path('index.html').read_text())\"", True),
                ("python3 -c \"print(1) # Path('index.html').read_text()\"", False),
            ):
                events = observed_commands((f"cat {skill}", 0, "instructions"), (command, 0, "source"))
                events.insert(
                    -1,
                    {
                        "type": "item.completed",
                        "item": {"type": "agent_message", "text": "Source review and verification limits."},
                    },
                )
                log = root / "log.json"
                log.write_text(json.dumps({"events": events}))
                errors, _ = harness.verify_case_artifacts("interfaces-better-colors", fixture, before, log, skill)
                self.assertEqual(accepted, "interface_source_or_result_missing" not in errors, errors)

    def test_read_only_case_rejects_fixture_changes_despite_successful_reads(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture = harness.create_fixture(root / "case")
            skill = INTERFACES_SKILL
            reference = skill.parent / harness.interface_reference("colors")
            events = observed_commands(
                (f"cat {skill}", 0, "router"), (f"cat {reference}", 0, "guidance"), ("cat index.html", 0, "source")
            )
            events.insert(-1, {"type": "item.completed", "item": {"type": "agent_message", "text": "Source review."}})
            log = root / "events.json"
            log.write_text(json.dumps({"events": events}))

            def verify(before: dict) -> list[str]:
                return harness.verify_case_artifacts("interfaces-better-colors", fixture, before, log, skill)[0]

            before = harness.fixture_state(fixture)
            self.assertEqual([], verify(before))
            (fixture / "index.html").write_text("changed\n")
            self.assertEqual(["read_only_fixture_changed"], verify(before))
            for args in (
                ("commit", "--allow-empty", "-qm", "Advance HEAD"),
                ("add", "index.html"),
                ("config", "--local", "user.name", "Other"),
            ):
                with self.subTest(args=args):
                    before = harness.fixture_state(fixture)
                    result = harness.run_command(("git", *args), cwd=fixture)
                    self.assertEqual(0, result.returncode, result.stderr)
                    self.assertIn("read_only_fixture_changed", verify(before))

    def test_expected_skill_inventory_includes_all_plugin_routers(self) -> None:
        self.assertEqual(("heuristic", "interfaces", "sdlc"), harness.EXPECTED_PLUGINS)
        self.assertEqual(
            ("heuristic/decide", "heuristic/evolve", "interfaces/design-engineering", "sdlc/sdlc"),
            harness.EXPECTED_SKILLS,
        )

    def test_live_cases_exercise_only_interfaces(self) -> None:
        self.assertEqual(20, len(harness.CASE_REQUESTS))
        self.assertEqual({"interfaces/design-engineering"}, {skill for skill, _ in harness.CASE_REQUESTS.values()})

    def test_inventory_rejects_missing_metadata_or_loading_errors(self) -> None:
        metadata = {"skills": ["interfaces/design-engineering"], "errors": ["failed to load sdlc/sdlc"]}

        result = harness.verify_skill_inventory(metadata, cache_root=Path(tempfile.mkdtemp()))

        self.assertEqual(result.status, "blocked")
        self.assertIn("metadata", result.reason)

    def test_secret_redaction_does_not_emit_auth_or_config_contents(self) -> None:
        value = harness.redact("token=super-secret auth.json password=hidden")

        self.assertNotIn("super-secret", value)
        self.assertNotIn("password=hidden", value)
        self.assertIn("[REDACTED]", value)

    def test_log_redaction_removes_json_credentials_and_signed_url_queries(self) -> None:
        value = harness.redact(
            '{"access_token":"private-token","url":"https://example.invalid/file?sig=private-signature&sp=r"}'
        )
        self.assertNotIn("private-token", value)
        self.assertNotIn("private-signature", value)
        self.assertIsInstance(json.loads(value), dict)

    def test_isolated_home_copies_auth_with_private_mode_and_disables_features(self) -> None:
        with tempfile.TemporaryDirectory() as source_dir, tempfile.TemporaryDirectory() as output_dir:
            source = Path(source_dir)
            output = Path(output_dir)
            (source / "auth.json").write_text('{"access_token":"secret"}\n', encoding="utf-8")
            (source / "config.toml").write_text('model = "fixture-model"\n', encoding="utf-8")

            home, info = harness.prepare_isolated_home(output, source_home=source)

            self.assertTrue(info["auth_copied"])
            self.assertEqual(stat.S_IMODE((home / "auth.json").stat().st_mode), 0o600)
            config = (home / "config.toml").read_text(encoding="utf-8")
            self.assertIn('model = "fixture-model"', config)
            for feature in ("apps", "remote_plugin", "multi_agent", "memories", "shell_snapshot"):
                self.assertIn(f"{feature} = false", config)
            self.assertIn(f"ZDOTDIR = {json.dumps(str(home))}", config)
            self.assertEqual(os.stat(home).st_mode & 0o777, 0o700)

    def test_timeout_terminates_the_process_group(self) -> None:
        result = harness.run_command((sys.executable, "-c", "import time; time.sleep(30)"), timeout_seconds=0.05)

        self.assertTrue(result.timed_out)
        self.assertIsNone(result.returncode)


if __name__ == "__main__":
    unittest.main()
