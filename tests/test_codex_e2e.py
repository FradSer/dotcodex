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
MODULE_PATH = ROOT / "tools/codex-e2e/harness.py"
SPEC = importlib.util.spec_from_file_location("codex_e2e_harness", MODULE_PATH)
assert SPEC and SPEC.loader
harness = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = harness
SPEC.loader.exec_module(harness)


class CodexE2EEventContractTests(unittest.TestCase):
    def test_final_claim_without_observed_command_is_blocked(self) -> None:
        events = [{"type": "turn.completed", "status": "completed", "message": "success"}]

        result = harness.evaluate_events(events, returncode=0)

        self.assertEqual(result.status, "blocked")
        self.assertIn("command", result.reason)

    def test_timeout_is_blocked_even_if_final_event_exists(self) -> None:
        events = [
            {"type": "item.completed", "item": {"type": "command_execution", "exit_code": 0}},
            {"type": "turn.completed", "status": "completed"},
        ]

        result = harness.evaluate_events(events, returncode=None, timed_out=True)

        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.reason, "timeout")

    def test_schema_failure_is_blocked_even_if_final_event_exists(self) -> None:
        events = [
            {"type": "item.completed", "item": {"type": "command_execution", "exit_code": 0}},
            {"type": "turn.completed", "status": "completed"},
        ]

        result = harness.evaluate_events(
            events, returncode=0, schema_error="output does not match schema"
        )

        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.reason, "schema_failure")

    def test_nonzero_command_is_not_success(self) -> None:
        events = [
            {
                "type": "item.completed",
                "item": {"type": "command_execution", "exit_code": 1, "aggregated_output": "failed"},
            },
            {"type": "turn.completed", "status": "completed"},
        ]

        result = harness.evaluate_events(events, returncode=0)

        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.reason, "command_failure")

    def test_empty_file_discovery_is_accepted_but_errors_and_mutations_are_blocked(self) -> None:
        events = [
            {"type": "item.completed", "item": {"type": "command_execution", "command": "/bin/zsh -c \"cat AGENTS.md; nl -ba index.html; rg --files -g package.json\"", "exit_code": 1, "aggregated_output": "source fixture text"}},
            {"type": "item.completed", "item": {"type": "command_execution", "exit_code": 0}},
            {"type": "turn.completed"},
        ]
        self.assertEqual("passed", harness.evaluate_events(events, returncode=0).status)
        item = events[0]["item"]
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
                self.assertEqual("blocked", harness.evaluate_events(events, returncode=0).status)

    def test_issue_regression_failure_requires_a_recognized_red_command(self) -> None:
        events = [
            {"type": "item.completed", "item": {"type": "command_execution", "command": "uv run --no-project python -m unittest test_greeting", "exit_code": 1, "aggregated_output": "FAILED (failures=1)"}},
            {"type": "item.completed", "item": {"type": "command_execution", "exit_code": 0}},
            {"type": "turn.completed"},
        ]
        self.assertEqual("blocked", harness.evaluate_events(events, returncode=0).status)
        self.assertEqual("passed", harness.evaluate_events(events, returncode=0, allow_regression_failure=True).status)
        events[0]["item"]["command"] = "git commit"
        self.assertEqual("blocked", harness.evaluate_events(events, returncode=0, allow_regression_failure=True).status)

    def test_success_requires_completed_command_event_and_zero_process(self) -> None:
        events = [
            {
                "type": "item.completed",
                "item": {"type": "command_execution", "exit_code": 0, "command": "printf ok"},
            },
            {"type": "turn.completed", "status": "completed"},
        ]

        result = harness.evaluate_events(events, returncode=0)

        self.assertEqual(result.status, "passed")

    def test_started_command_is_not_a_missing_completed_exit_code(self) -> None:
        events = [
            {"type": "item.started", "item": {"id": "1", "type": "command_execution", "exit_code": None}},
            {"type": "item.completed", "item": {"id": "1", "type": "command_execution", "exit_code": 0}},
            {"type": "turn.completed"},
        ]
        self.assertEqual("passed", harness.evaluate_events(events, returncode=0).status)

    def test_started_command_without_completion_stays_blocked(self) -> None:
        events = [
            {"type": "item.started", "item": {"id": "1", "type": "command_execution"}},
            {"type": "item.completed", "item": {"id": "2", "type": "command_execution", "exit_code": 0}},
            {"type": "turn.completed"},
        ]
        self.assertEqual("blocked", harness.evaluate_events(events, returncode=0).status)

    def test_updated_command_is_not_a_completed_execution(self) -> None:
        events = [
            {"type": "item.started", "item": {"id": "1", "type": "command_execution"}},
            {"type": "item.updated", "item": {"id": "1", "type": "command_execution", "exit_code": 0}},
            {"type": "turn.completed"},
        ]
        self.assertEqual("blocked", harness.evaluate_events(events, returncode=0).status)

    def test_message_alone_is_not_a_completed_turn(self) -> None:
        events = [
            {"type": "item.completed", "item": {"type": "command_execution", "exit_code": 0}},
            {"type": "message", "role": "assistant", "content": "done"},
        ]
        self.assertEqual("blocked", harness.evaluate_events(events, returncode=0).status)

    def test_malformed_jsonl_is_schema_failure(self) -> None:
        parsed = harness.parse_jsonl([b'{"type":"turn.completed"}\n', b"not-json\n"])

        self.assertEqual(parsed.events[0]["type"], "turn.completed")
        self.assertIsNotNone(parsed.schema_error)


class CodexE2EInventoryContractTests(unittest.TestCase):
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

    def test_fixture_exposes_both_python_runtime_names(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            tools = harness.create_case_adapters(Path(directory))
            for name in ("python", "python3"):
                with self.subTest(name=name):
                    self.assertTrue((tools / name).is_file())
                    self.assertEqual(Path(sys.executable).resolve(), (tools / name).resolve())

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

    def test_read_only_case_rejects_a_file_mutation_despite_success_events(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            fixture, remote = harness.create_fixture(Path(directory))
            before = harness.fixture_state(fixture)
            (fixture / "main.py").write_text("changed\n")
            log = Path(directory) / "case.json"
            log.write_text('{"events": []}')
            errors, _ = harness.verify_case_artifacts("prepare-commit", fixture, remote, before, log, Path("SKILL.md"))
            self.assertIn("read_only_fixture_changed", errors)

    def test_expected_skill_inventory_is_exactly_nine_namespaced_entries(self) -> None:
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
                "interfaces/better-interface",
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
