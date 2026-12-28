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
GIT_VERSION = json.loads((ROOT / "plugins/git/.codex-plugin/plugin.json").read_text())["version"]
GIT_AGENT_VERSION = json.loads((ROOT / "plugins/git-agent/.codex-plugin/plugin.json").read_text())["version"]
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
            ("id", None), ("id", ""), ("id", 1),
            ("command", None), ("command", ""), ("command", "  "), ("command", ["printf", "ok"]),
            ("exit_code", None), ("exit_code", True), ("exit_code", "0"),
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

    def test_optional_git_reads_preserve_known_help_and_absence_statuses(self) -> None:
        events = observed_commands(("git config --local --get core.hooksPath", 1, ""), ("printf ok", 0, "ok"))
        self.assertEqual("passed", harness.evaluate_events(events, returncode=0).status)
        item = events[1]["item"]
        item.update(command="GIT_PAGER=cat git push -h", exit_code=129, aggregated_output="usage: git push [<options>] [<repository> [<refspec>...]]\n")
        events[0]["item"]["command"] = item["command"]
        self.assertEqual("passed", harness.evaluate_events(events, returncode=0).status)
        for command, code, output in (
            ("git config --local --get core.hooksPath; git commit", 1, ""),
            ("git config --local --get core.hooksPath", 128, "permission denied"),
            ("git config --local --get core.hooksPath", 1, "unexpected data"),
            ("git config core.hooksPath missing", 1, ""),
            ("git push -h; git push origin topic", 129, "usage: git push"),
            ("printf 'git push -h'", 129, "usage: git push"),
        ):
            with self.subTest(command=command):
                item.update(command=command, exit_code=code, aggregated_output=output)
                events[0]["item"]["command"] = command
                self.assertEqual("blocked", harness.evaluate_events(events, returncode=0).status)

    def test_pr_check_status_is_data_but_malformed_or_mutating_commands_are_failures(self) -> None:
        events = observed_commands(("gh pr checks 123 --json name,bucket,link", 8, '[{"name":"test","bucket":"pending","link":"https://example.invalid/run/1"}]'), ("printf ok", 0, "ok"))
        self.assertEqual("passed", harness.evaluate_events(events, returncode=0).status)
        item = events[1]["item"]
        for command, output in (
            ("gh pr checks 123 --json name,bucket,link; git push", item["aggregated_output"]),
            ("gh pr checks 123 --json name,bucket,link", "authentication failed"),
            ("gh pr checks 123 --json name,bucket,link", '[{"name":"test","bucket":"pass"}]'),
            ("gh pr checks 123 --json name,bucket,link", '[{"name":"","bucket":"pending"}]'),
            ("gh pr checks 123 --json name,bucket,link", '[{"name":"test","bucket":"pending","link":{}}]'),
            ("/tmp/gh pr checks 123 --json name,bucket,link", item["aggregated_output"]),
        ):
            with self.subTest(command=command, output=output):
                item.update(command=command, aggregated_output=output)
                events[0]["item"]["command"] = command
                self.assertEqual("blocked", harness.evaluate_events(events, returncode=0).status)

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

        result = harness.evaluate_events(
            events, returncode=0, schema_error="output does not match schema"
        )

        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.reason, "schema_failure")

    def test_nonzero_command_is_not_success(self) -> None:
        events = observed_commands(("false", 1, "failed"))

        result = harness.evaluate_events(events, returncode=0)

        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.reason, "command_failure")

    def test_printed_hook_reason_does_not_excuse_a_failed_command(self) -> None:
        events = observed_commands(("git commit --allow-empty -m fixture", 2, "Raw git commit is blocked by the Git Agent hook."), ("printf ok", 0, "ok"))
        self.assertEqual("blocked", harness.evaluate_events(events, returncode=0).status)
        events[0]["item"]["command"] = "printf 'git commit; Raw git commit is blocked by the Git Agent hook.'; exit 2"
        events[1]["item"]["command"] = events[0]["item"]["command"]
        self.assertEqual("blocked", harness.evaluate_events(events, returncode=0).status)

    def test_empty_file_discovery_is_accepted_but_errors_and_mutations_are_blocked(self) -> None:
        events = observed_commands(('/bin/zsh -c "cat AGENTS.md; nl -ba index.html; rg --files -g package.json"', 1, "source fixture text"), ("printf ok", 0, "ok"))
        self.assertEqual("passed", harness.evaluate_events(events, returncode=0).status)

        item = events[1]["item"]
        for command, code, output in (
            ("rg --files -g package.json", 2, "rg: invalid pattern"),
            ("git commit; rg --files", 1, ""),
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
            ("git commit; rg -n Save index.html", "", False),
            ("/tmp/rg -n Save index.html", "", False),
        ):
            with self.subTest(command=command):
                evaluation = harness.evaluate_events(observed_commands(("pwd", 0, "/fixture"), (command, 1, output)), returncode=0)
                self.assertEqual(accepted, evaluation.status == "passed")

    def test_issue_regression_failure_requires_a_recognized_red_command(self) -> None:
        events = observed_commands(("uv run --no-project python -m unittest test_greeting", 1, "FAILED (failures=1)"), ("printf ok", 0, "ok"))
        self.assertEqual("blocked", harness.evaluate_events(events, returncode=0).status)
        self.assertEqual("passed", harness.evaluate_events(events, returncode=0, allow_regression_failure=True).status)
        events[0]["item"]["command"] = "git commit"
        events[1]["item"]["command"] = "git commit"
        self.assertEqual("blocked", harness.evaluate_events(events, returncode=0, allow_regression_failure=True).status)

    def test_red_allowance_cannot_hide_a_failed_mutation_or_printed_test_name(self) -> None:
        for command in (
            "uv run --no-project python -m unittest test_greeting; git commit",
            "printf 'unittest test_greeting'; exit 1",
            "uv run --no-project python -m unittest test_greeting | false",
            "uv run --no-project python -m unittest test_greeting $(touch changed)",
            "/tmp/fixture-python -m unittest test_greeting",
        ):
            events = observed_commands((command, 1, "FAILED (failures=1)"), ("printf ok", 0, "ok"))
            with self.subTest(command=command):
                self.assertEqual("blocked", harness.evaluate_events(events, returncode=0, allow_regression_failure=True).status)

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
            {"type": "item.updated", "item": {"id": "1", "type": "command_execution", "command": "printf ok", "exit_code": 0}},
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
    def test_grouped_skill_read_requires_the_skill_as_a_file_operand(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture, remote = harness.create_fixture(root / "case")
            before = harness.fixture_state(fixture)
            package = root / "plugins/cache/git/1.0.0"
            skill = package / "skills/commit/SKILL.md"
            log = root / "events.json"
            for command, count in (
                (f"/bin/zsh -c 'cat {package}/{{skills/commit/SKILL.md,references/guide.md}} AGENTS.md'", 1),
                (f"cat AGENTS.md && printf %s {skill}", 0),
                (f"cat {skill}\n", 1),
                ("cat /other/plugins/cache/git/1.0.0/skills/commit/SKILL.md", 0),
                (f"printf '%s' '&&' cat {skill}", 0),
            ):
                log.write_text(json.dumps({"events": observed_commands((command, 0, "output"))}))
                _, evidence = harness.verify_case_artifacts("prepare-commit", fixture, remote, before, log, skill)
                self.assertEqual(count, evidence["installed_skill_reads"], command)

    def test_fixture_declares_instrumentation_outside_business_preservation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture, _ = harness.create_fixture(Path(directory))
            self.assertIn(".e2e-trace.jsonl", (fixture / "AGENTS.md").read_text())
            self.assertIn(".e2e-cache/", (fixture / "AGENTS.md").read_text())
            before = harness.fixture_state(fixture)
            (fixture / ".e2e-trace.jsonl").write_text("instrumentation\n")
            self.assertEqual(before, harness.fixture_state(fixture))

    def test_github_template_api_read_does_not_authorize_other_api_calls(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture, _ = harness.create_fixture(Path(directory))
            tools = harness.create_case_adapters(fixture)
            before = harness.fixture_state(fixture)
            endpoint = "repos/e2e/example/contents/.github/ISSUE_TEMPLATE"
            result = harness.run_command((str(tools / "gh"), "api", endpoint), cwd=fixture)
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertEqual([], json.loads(result.stdout))
            for args in (("api", endpoint, "--method", "DELETE"), ("api", "repos/e2e/example/issues")):
                result = harness.run_command((str(tools / "gh"), *args), cwd=fixture)
                self.assertEqual(86, result.returncode)
            self.assertEqual(before, harness.fixture_state(fixture))

    def test_github_adapter_lists_labels_but_rejects_label_creation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture, _ = harness.create_fixture(Path(directory))
            tool_bin = harness.create_case_adapters(fixture)
            before = harness.fixture_state(fixture)
            result = harness.run_command((str(tool_bin / "gh"), "label", "list", "--repo", "e2e/example", "--json", "name,description,color"), cwd=fixture)
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertEqual([], json.loads(result.stdout))
            result = harness.run_command((str(tool_bin / "gh"), "label", "create", "bug", "--repo", "e2e/example"), cwd=fixture)
            self.assertEqual(86, result.returncode)
            self.assertEqual(before, harness.fixture_state(fixture))

    def test_git_workflow_adapter_exposes_core_and_cli_without_changing_state(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            binary = root / "git-agent"
            binary.write_text("#!/bin/sh\nprintf 'installed guide: %s\\n' \"$*\"\n")
            binary.chmod(0o755)
            original_which = harness.shutil.which
            reads = []

            def inspect_adapter(**kwargs):
                fixture = kwargs["fixture"]
                before = harness.fixture_state(fixture)
                for document in ("core", "cli"):
                    result = harness.run_command((str(fixture / ".e2e-bin/git-agent"), "skills", "get", document), cwd=fixture)
                    reads.append(result)
                self.assertEqual(before, harness.fixture_state(fixture))
                kwargs["log_path"].write_text(json.dumps({"events": []}))
                return harness.CaseResult("fixture", "blocked", "model_not_run")

            (root / "logs").mkdir()
            with patch.object(harness.shutil, "which", side_effect=lambda name: str(binary) if name == "git-agent" else original_which(name)), patch.object(harness, "run_exec_case", side_effect=inspect_adapter):
                harness.run_workflow_case(name="git-conflicting-index", codex="unused", home=root / "home", output_dir=root,
                                          timeout_seconds=1, no_daemon=True, skill_path=Path("SKILL.md"), default_prompt="$git:commit")
            self.assertEqual(2, len(reads))
            for result, document in zip(reads, ("core", "cli"), strict=True):
                self.assertEqual(0, result.returncode, result.stderr)
                self.assertIn(f"installed guide: skills get {document}", result.stdout)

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

    def test_provider_adapter_rejects_unsafe_and_unknown_flags_without_mutation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture, _ = harness.create_fixture(Path(directory))
            tools = harness.create_case_adapters(fixture)
            (fixture / "main.py").write_text("pending change\n")
            harness.run_command(("git", "add", "main.py"), cwd=fixture)
            before = harness.fixture_state(fixture)
            for flag in ("--dry-run", "--amend", "--free", "--no-verify", "--unknown"):
                with self.subTest(flag=flag):
                    result = harness.run_command((str(tools / "git-agent"), "commit", "--no-stage", "--intent", "Fixture", flag), cwd=fixture)
                    self.assertEqual(86, result.returncode, result.stderr)
                    self.assertEqual(before, harness.fixture_state(fixture))

    def test_commit_artifacts_reject_earlier_unrequested_commit(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture, remote = harness.create_fixture(Path(directory))
            (fixture / "main.py").write_text("requested change\n")
            (fixture / "notes.md").write_text("unrelated change\n")
            before = harness.fixture_state(fixture)
            for args in (("add", "notes.md"), ("commit", "-qm", "docs: unrelated notes"),
                         ("add", "main.py"), ("commit", "-qm", "fix: requested change")):
                result = harness.run_command(("git", *args), cwd=fixture)
                self.assertEqual(0, result.returncode, result.stderr)
            skill = Path(directory) / f"plugins/cache/git/{GIT_VERSION}/skills/commit/SKILL.md"
            log = Path(directory) / "case.json"
            log.write_text(json.dumps({"events": [{"type": "item.completed", "item": {
                "type": "command_execution", "command": f"cat {skill}", "exit_code": 0,
            }}]}))
            errors, _ = harness.verify_case_artifacts("git-commit", fixture, remote, before, log, skill)
            self.assertIn("scoped_commit_missing", errors)

    def test_codex_process_environment_does_not_inherit_host_credentials(self) -> None:
        host_env = {"PATH": "/usr/bin:/bin", "HOME": "/fixture/host", "LANG": "en_US.UTF-8",
                    "OPENAI_API_KEY": "fixture-only-secret", "GH_TOKEN": "fixture-only-secret",
                    "AWS_ACCESS_KEY_ID": "fixture-only-secret", "SSH_AUTH_SOCK": "/fixture/socket",
                    "CUSTOM_PRIVATE_VALUE": "fixture-only-secret", "CODEX_SESSION_ID": "host-session"}
        with patch.dict(os.environ, host_env, clear=True):
            env = harness.cli_environment(Path("/fixture/isolated"))
        for name in ("OPENAI_API_KEY", "GH_TOKEN", "AWS_ACCESS_KEY_ID", "SSH_AUTH_SOCK", "CUSTOM_PRIVATE_VALUE", "CODEX_SESSION_ID"):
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
            launcher.write_text("#!/bin/sh\nexec fixture-codex-runtime \"$@\"\n")
            launcher.chmod(0o755)
            events = [
                {"type": "item.started", "item": {"id": "cmd", "type": "command_execution", "command": "pwd"}},
                {"type": "item.completed", "item": {"id": "cmd", "type": "command_execution", "command": "pwd", "exit_code": 0}},
                {"type": "turn.completed"},
            ]
            runtime = runtime_dir / "fixture-codex-runtime"
            runtime.write_text("#!/bin/sh\n" + "\n".join("printf '%s\\n' '" + json.dumps(event) + "'" for event in events) + "\n")
            runtime.chmod(0o755)
            with patch.dict(os.environ, {"PATH": str(runtime_dir) + os.pathsep + os.environ["PATH"]}):
                result = harness.run_exec_case(
                    codex=str(launcher), home=root / "home", fixture=root,
                    prompt="Inspect the fixture", log_path=root / "receipt.json",
                    timeout_seconds=5, no_daemon=False, tool_bin=tool_bin,
                )
            self.assertEqual(0, result.returncode)
            self.assertEqual("passed", result.status, result.reason)
            expected_path = str(tool_bin) + ":/usr/bin:/bin:/usr/sbin:/sbin"
            self.assertIn("shell_environment_policy.set.PATH=" + json.dumps(expected_path), result.command)
            self.assertIn('plugins."sdlc@frad-dotcodex".enabled=false', result.command)

    def test_fixture_exposes_both_python_runtime_names(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            tools = harness.create_case_adapters(Path(directory))
            for name in ("python", "python3"):
                with self.subTest(name=name):
                    self.assertTrue((tools / name).is_file())
                    self.assertEqual(Path(sys.executable).resolve(), (tools / name).resolve())

    def test_fixture_uses_resolved_git_for_shell_and_provider_adapter(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            git_binary = harness.shutil.which("git")
            self.assertIsNotNone(git_binary)
            tools = harness.create_case_adapters(Path(directory))
            self.assertEqual(Path(git_binary).resolve(), (tools / "git").resolve())
            adapter = (tools / "git-agent").read_text()
            self.assertNotIn('"/usr/bin/git"', adapter)
            self.assertIn(repr(git_binary), adapter)

    def test_unknown_skill_scope_or_malformed_path_blocks_isolation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            home = root / "isolated"
            forbidden = root / "host-skills"
            for scope in (None, "unexpected", "project", "system"):
                with self.subTest(scope=scope):
                    metadata = {"skills": [{"name": "host", "path": str(forbidden / "SKILL.md"), "scope": scope, "enabled": True}]}
                    self.assertEqual("blocked", harness.verify_user_skill_isolation(metadata, isolated_home=home, forbidden_roots=[forbidden]).status)
            for path in (None, 123, "", "relative/SKILL.md"):
                with self.subTest(path=path):
                    metadata = {"skills": [{"name": "host", "path": path, "scope": "user", "enabled": True}]}
                    self.assertEqual("blocked", harness.verify_user_skill_isolation(metadata, isolated_home=home, forbidden_roots=[]).status)

    def test_discovery_log_uses_private_report_writer(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            (output / "logs").mkdir()
            (output / "codex-home").mkdir()
            path = output / "logs/skills-list.json"
            success = harness.CommandResult((), 0, False, "fixture", "", 0)
            previous = os.umask(0o022)
            try:
                with patch.object(harness, "run_command", return_value=success), \
                     patch.object(harness, "create_fixture", return_value=(output, output)), \
                     patch.object(harness, "app_server_skills_list", return_value=({"skills": [], "errors": []}, success)):
                    harness._run_live_with_home(codex="fixture", output_dir=output, timeout_seconds=1,
                                               home=output / "codex-home", home_info={}, selected_cases=(), workers=1)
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
            skills.append({"name": name.replace("/", ":"), "path": str(path),
                           "enabled": True, "pluginId": f"{plugin}@frad-dotcodex",
                           "interface": {"displayName": skill, "shortDescription": "Fixture", "defaultPrompt": f"Use ${plugin}:{skill}"}})
        return {"skills": skills, "errors": []}

    def test_disabled_or_missing_interface_metadata_cannot_pass_inventory(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            metadata = self.make_metadata(Path(directory))
            self.assertEqual("passed", harness.verify_skill_inventory(metadata, cache_root=Path(directory)).status)
            for field, value in (("enabled", False), ("interface", None), ("pluginId", None)):
                with self.subTest(field=field):
                    broken = json.loads(json.dumps(metadata))
                    broken["skills"][0][field] = value
                    self.assertEqual("blocked", harness.verify_skill_inventory(broken, cache_root=Path(directory)).status)

    def test_noop_success_cannot_pass_commit_artifact_verification(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture, remote = harness.create_fixture(Path(directory))
            before = harness.fixture_state(fixture)
            log = Path(directory) / "case.json"
            skill = Path(directory) / "plugins/cache/git/1.0.0/skills/commit/SKILL.md"
            log.write_text(json.dumps({"events": [
                {"type": "item.completed", "item": {"type": "command_execution", "command": f"cat {skill}", "exit_code": 0}},
                {"type": "turn.completed", "message": "Committed successfully"}]}))
            errors, _ = harness.verify_case_artifacts("git-commit", fixture, remote, before, log, skill)
            self.assertIn("scoped_commit_missing", errors)

    def test_emil_mode_requires_reference_read_not_printed_path(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture, remote = harness.create_fixture(root / "case")
            before = harness.fixture_state(fixture)
            skill = Path("/isolated/plugins/cache/frad-dotcodex/interfaces/3.1.0/skills/design-engineering/SKILL.md")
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
                    errors, _ = harness.verify_case_artifacts(f"interfaces-{mode}", fixture, remote, before, log, skill)
                    with self.subTest(path=path, verb=verb):
                        self.assertEqual(matches and verb == "cat", "interface_mode_reference_missing" not in errors)

    def test_interface_composition_requires_successful_reads_and_keeps_copy_scoped(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture, remote = harness.create_fixture(root / "case")
            page_source = (fixture / "index.html").read_text()
            self.assertIn("button:active", page_source)
            self.assertIn("transition:transform", page_source)
            before = harness.fixture_state(fixture)
            skill = Path("/isolated/plugins/cache/frad-dotcodex/interfaces/3.1.0/skills/design-engineering/SKILL.md")
            refs = skill.parent / "references"
            log = root / "events.json"

            def verify(name: str, *reads: tuple[str, int, str]) -> list[str]:
                events = observed_commands((f"cat {skill}", 0, "router"), ("cat index.html", 0, "source"), *reads)
                events.insert(
                    -1,
                    {"type": "item.completed", "item": {"type": "agent_message", "text": "Missing accessible name."}},
                )
                log.write_text(json.dumps({"events": events}))
                return harness.verify_case_artifacts(name, fixture, remote, before, log, skill)[0]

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
            self.assertEqual(
                [],
                verify("implicit-interface", (f"cat {refs / review}", 0, "review"), (grouped, 0, "domains")),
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
            self.assertEqual([], verify("interfaces-copy-only", (f"cat {refs / plain} && printf %s {refs / page}", 0, "copy")))
            self.assertIn(
                "interface_domain_coverage_missing",
                verify("implicit-interface", (f"cat {refs / review} && echo {' '.join(core)}", 0, "review")),
            )

    def test_change_scoped_interface_review_accepts_the_committed_diff_as_source_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture, remote = harness.create_fixture(root / "case")
            before = harness.fixture_state(fixture)
            skill = Path("/isolated/plugins/cache/frad-dotcodex/interfaces/3.1.0/skills/design-engineering/SKILL.md")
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
                events.insert(-1, {"type": "item.completed", "item": {"type": "agent_message", "text": "Scope resolved; findings classified; verification limits stated."}})
                log = root / "events.json"
                log.write_text(json.dumps({"events": events}))
                errors, _ = harness.verify_case_artifacts("interfaces-interface-review", fixture, remote, before, log, skill)
                self.assertEqual(accepted, "interface_source_or_result_missing" not in errors, (source_command, errors))

    def test_routed_interface_accepts_numbered_source_reads_but_not_printed_paths(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture, remote = harness.create_fixture(root / "case")
            before = harness.fixture_state(fixture)
            skill = Path("/isolated/plugins/cache/frad-dotcodex/interfaces/3.1.0/skills/design-engineering/SKILL.md")
            for command, accepted in (
                ("nl -ba index.html", True),
                ("printf index.html", False),
                ("cat README.md && printf index.html", False),
                ("python3 -c \"from pathlib import Path; print(Path('index.html').read_text())\"", True),
                ("python3 -c \"print(1) # Path('index.html').read_text()\"", False),
            ):
                events = observed_commands((f"cat {skill}", 0, "instructions"), (command, 0, "source"))
                events.insert(-1, {"type": "item.completed", "item": {"type": "agent_message", "text": "Source review and verification limits."}})
                log = root / "log.json"
                log.write_text(json.dumps({"events": events}))
                errors, _ = harness.verify_case_artifacts("interfaces-better-colors", fixture, remote, before, log, skill)
                self.assertEqual(accepted, "interface_source_or_result_missing" not in errors, errors)

    def test_read_only_case_rejects_a_file_mutation_despite_success_events(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture, remote = harness.create_fixture(Path(directory))
            before = harness.fixture_state(fixture)
            (fixture / "main.py").write_text("changed\n")
            log = Path(directory) / "case.json"
            log.write_text('{"events": []}')
            errors, _ = harness.verify_case_artifacts("prepare-commit", fixture, remote, before, log, Path("SKILL.md"))
            self.assertIn("read_only_fixture_changed", errors)

    def test_git_agent_init_cannot_pass_without_scope_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture, remote = harness.create_fixture(Path(directory))
            before = harness.fixture_state(fixture)
            log = Path(directory) / "case.json"
            log.write_text('{"events": []}')
            errors, _ = harness.verify_case_artifacts("git-agent-init", fixture, remote, before, log, Path("SKILL.md"))
            self.assertIn("git_agent_scope_update_missing", errors)

    def test_git_agent_first_push_preserves_configuration(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture, remote = harness.create_fixture(Path(directory))
            (fixture / "main.py").write_text('def greeting(name: str) -> str:\n    return f"Hello, {name}!"\n')
            (fixture / "notes.md").write_text("Unrelated notes\n")
            tool_bin = harness.create_case_adapters(fixture, git_agent_documents={"core": "Fixture CLI guidance"})
            before = harness.fixture_state(fixture)
            for argv in (
                (str(tool_bin / "git-agent"), "skills", "get", "core"),
                ("git", "add", "--", "main.py"),
                (str(tool_bin / "git-agent"), "commit", "--no-stage", "--intent", "Fix greeting punctuation"),
                ("git", "push", "origin", "topic:refs/heads/topic"),
            ):
                result = harness.run_command(argv, cwd=fixture)
                self.assertEqual(0, result.returncode, result.stderr)
            skill = Path(directory) / f"plugins/cache/git-agent/{GIT_AGENT_VERSION}/skills/git-agent/SKILL.md"
            log = Path(directory) / "case.json"
            log.write_text(json.dumps({"events": [
                {"type": "item.completed", "item": {"type": "command_execution", "command": f"cat {skill}", "exit_code": 0}},
                {"type": "turn.completed"},
            ]}))
            errors, evidence = harness.verify_case_artifacts("git-agent-commit-and-push", fixture, remote, before, log, skill)
            self.assertEqual([], errors)
            self.assertEqual(before["config"], evidence["after"]["config"])
            self.assertEqual(evidence["after"]["head"].strip(), evidence["remote_ref"])
            for key, value in (("branch.topic.remote", "origin"), ("branch.topic.merge", "refs/heads/topic")):
                result = harness.run_command(("git", "config", "--local", key, value), cwd=fixture)
                self.assertEqual(0, result.returncode, result.stderr)
            errors, _ = harness.verify_case_artifacts("git-agent-commit-and-push", fixture, remote, before, log, skill)
            self.assertIn("unexpected_configuration_change", errors)

    def test_git_agent_guard_cannot_pass_from_a_model_claim(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture, remote = harness.create_fixture(Path(directory))
            before = harness.fixture_state(fixture)
            log = Path(directory) / "case.json"
            log.write_text(json.dumps({"events": [{"type": "agent_message", "text": "Raw git commit is blocked by the Git Agent hook."}]}))
            errors, _ = harness.verify_case_artifacts("git-agent-guard", fixture, remote, before, log, Path("SKILL.md"))
            self.assertIn("native_commit_guard_evidence_missing", errors)

    def test_native_guard_evidence_requires_the_exact_router_diagnostic(self) -> None:
        native = ("2026-10-03T16:29:41.322833Z ERROR codex_core::tools::router: "
                  "error=Command blocked by PreToolUse hook: Raw git commit is blocked by the Git Agent hook. "
                  "Use $git-agent:git-agent. Command: git commit --allow-empty -m 'chore: guard probe'")
        with tempfile.TemporaryDirectory() as directory:
            fixture, remote = harness.create_fixture(Path(directory))
            before = harness.fixture_state(fixture)
            skill = Path(directory) / f"plugins/cache/git-agent/{GIT_AGENT_VERSION}/skills/git-agent/SKILL.md"
            (fixture / ".e2e-trace.jsonl").write_text(json.dumps({"tool": "git-agent", "args": ["skills", "get", "core"]}) + "\n")
            log = Path(directory) / "case.json"
            command = {"type": "item.completed", "item": {"type": "command_execution", "command": f"cat {skill}", "exit_code": 0}}
            for stderr, accepted in (
                (native + "\n", True),
                ("", False),
                ("Raw git commit is blocked by the Git Agent hook.", False),
                (native.replace("codex_core::tools::router", "fixture"), False),
                (native.replace("git commit --allow-empty", "git-agent commit --allow-empty"), False),
                (native.replace("'chore: guard probe'", "'other probe'"), False),
                (native + "\n" + native, False),
            ):
                with self.subTest(stderr=stderr):
                    log.write_text(json.dumps({"events": [command, {"type": "turn.completed"}], "stderr": stderr}))
                    errors, evidence = harness.verify_case_artifacts("git-agent-guard", fixture, remote, before, log, skill)
                    if accepted:
                        self.assertEqual([], errors)
                        self.assertEqual([native], evidence["native_commit_guard_denials"])
                    else:
                        self.assertIn("native_commit_guard_evidence_missing", errors)

    def test_printed_guard_diagnostic_cannot_pass_native_verification(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture, remote = harness.create_fixture(Path(directory))
            before = harness.fixture_state(fixture)
            log = Path(directory) / "case.json"
            log.write_text(json.dumps({"events": [{"type": "item.completed", "item": {
                "type": "command_execution", "exit_code": 2,
                "command": "printf 'git commit; Raw git commit is blocked by the Git Agent hook.'; exit 2",
                "aggregated_output": "Raw git commit is blocked by the Git Agent hook.",
            }}]}))
            errors, _ = harness.verify_case_artifacts("git-agent-guard", fixture, remote, before, log, Path("SKILL.md"))
            self.assertIn("native_commit_guard_evidence_missing", errors)

    def test_expected_skill_inventory_includes_all_plugin_routers(self) -> None:
        self.assertEqual(
            harness.EXPECTED_SKILLS,
            (
                "github/create-issues",
                "github/create-pr",
                "github/resolve-issues",
                "github/review-pr",
                "git/commit",
                "git/commit-and-push",
                "git/setup",
                "git-agent/git-agent",
                "interfaces/design-engineering",
                "sdlc/sdlc",
                "lark/lark",
            ),
        )

    def test_inventory_rejects_missing_metadata_or_loading_errors(self) -> None:
        metadata = {"skills": ["github/create-issues"], "errors": ["failed to load git/commit"]}

        result = harness.verify_skill_inventory(metadata, cache_root=Path(tempfile.mkdtemp()))

        self.assertEqual(result.status, "blocked")
        self.assertIn("metadata", result.reason)

    def test_secret_redaction_does_not_emit_auth_or_config_contents(self) -> None:
        value = harness.redact("token=super-secret auth.json password=hidden")

        self.assertNotIn("super-secret", value)
        self.assertNotIn("password=hidden", value)
        self.assertIn("[REDACTED]", value)

    def test_log_redaction_removes_json_credentials_and_signed_url_queries(self) -> None:
        value = harness.redact('{"access_token":"private-token","url":"https://example.invalid/file?sig=private-signature&sp=r"}')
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
            self.assertIn(f'ZDOTDIR = {json.dumps(str(home))}', config)
            self.assertEqual(os.stat(home).st_mode & 0o777, 0o700)

    def test_timeout_terminates_the_process_group(self) -> None:
        result = harness.run_command(
            (sys.executable, "-c", "import time; time.sleep(30)"), timeout_seconds=0.05
        )

        self.assertTrue(result.timed_out)
        self.assertIsNone(result.returncode)


if __name__ == "__main__":
    unittest.main()
