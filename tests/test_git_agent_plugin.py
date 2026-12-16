from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.validate_plugins import load_yaml

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins/git-agent"
GUARD = PLUGIN / "hooks/guard_commit.py"


class GitAgentPluginTests(unittest.TestCase):
    def guard(self, command: str, **extra: object) -> subprocess.CompletedProcess[str]:
        payload = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command}, **extra}
        return subprocess.run(
            [sys.executable, str(GUARD)], input=json.dumps(payload), capture_output=True, text=True, check=False
        )

    def test_marketplace_registers_a_self_contained_cli_plugin(self) -> None:
        catalog = json.loads((ROOT / ".agents/plugins/marketplace.json").read_text())
        entry = next((entry for entry in catalog["plugins"] if entry["name"] == "git-agent"), None)
        self.assertIsNotNone(entry)
        self.assertEqual("./plugins/git-agent", entry["source"]["path"])
        manifest = json.loads((PLUGIN / ".codex-plugin/plugin.json").read_text())
        self.assertEqual("git-agent", manifest["name"])
        metadata = load_yaml((PLUGIN / "skills/git-agent/agents/openai.yaml").read_text())
        self.assertTrue(metadata["policy"]["allow_implicit_invocation"])
        self.assertTrue(metadata["interface"]["default_prompt"].startswith("$git-agent:git-agent "))

    def test_packaged_workflows_and_hook_survive_a_regular_file_copy(self) -> None:
        self.assertTrue(PLUGIN.is_dir())
        with tempfile.TemporaryDirectory(prefix="git-agent plugin ") as directory:
            copied = Path(directory) / "plugin with spaces"
            shutil.copytree(
                PLUGIN,
                copied,
                ignore=lambda parent, names: [name for name in names if (Path(parent) / name).is_symlink()],
            )
            for name in ("commit", "commit-and-push", "init"):
                self.assertTrue((copied / f"skills/git-agent/references/{name}.md").is_file())
            hooks = json.loads((copied / "hooks/hooks.json").read_text())
            handler = hooks["hooks"]["PreToolUse"][0]["hooks"][0]
            self.assertEqual("command", handler["type"])
            result = subprocess.run(
                handler["command"],
                shell=True,
                input=json.dumps(
                    {
                        "hook_event_name": "PreToolUse",
                        "tool_name": "Bash",
                        "tool_input": {"command": "git commit -m fixture"},
                    }
                ),
                env={**os.environ, "PLUGIN_ROOT": str(copied)},
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertEqual("deny", json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"])

    def test_guard_denies_literal_commits_and_shell_variants(self) -> None:
        for command in (
            "git commit -m fixture",
            "git -C 'path with spaces' commit -m fixture",
            "/usr/bin/git --no-pager -c user.name=Fixture commit",
            "env GIT_CONFIG_GLOBAL=/dev/null git commit",
            "git status && git commit -m fixture",
            "git${IFS}commit -m fixture",
            "'git' 'commit' -m fixture",
            "g\\it com\\mit -m fixture",
            "git " + chr(92) + chr(10) + "commit -m fixture",
            "sh -c 'git commit -m fixture'",
            "echo $(git commit -m fixture)",
            "echo `git commit -m fixture`",
            "printf '%s' \"$(git commit -m fixture)\"",
        ):
            with self.subTest(command=command):
                result = self.guard(command)
                self.assertEqual(0, result.returncode, result.stderr)
                decision = json.loads(result.stdout)["hookSpecificOutput"]
                self.assertEqual("PreToolUse", decision["hookEventName"])
                self.assertEqual("deny", decision["permissionDecision"])
                self.assertIn("$git-agent:git-agent", decision["permissionDecisionReason"])

    def test_guard_allows_reads_staging_and_cli_workflows(self) -> None:
        for command in (
            "git status --short",
            "git diff --cached",
            "git log -1",
            "git add -- main.py",
            "git push origin topic",
            "git-agent --intent fixture",
            "git-agent commit --no-stage --intent fixture",
            "git-agent init --scope --force",
            "git-agent skills get core",
        ):
            with self.subTest(command=command):
                result = self.guard(command)
                self.assertEqual(0, result.returncode, result.stderr)
                self.assertEqual("", result.stdout)

    def test_guard_allows_literal_commit_text_without_shell_execution(self) -> None:
        for command in (
            "printf '%s\\n' 'git commit -m example'",
            'echo "git commit"',
            "echo git commit",
            "git log --grep='git commit'",
            "echo '$(git commit -m example)'",
            "echo '`git commit -m example`'",
            "git status # git commit -m example",
            "printf '%s' ';' git commit",
            "command -v git commit",
        ):
            with self.subTest(command=command):
                result = self.guard(command)
                self.assertEqual(0, result.returncode, result.stderr)
                self.assertEqual("", result.stdout)

    def test_guard_checks_command_positions_and_nested_substitution(self) -> None:
        for command in (
            "git status\ngit commit -m fixture",
            "if true; then git commit -m fixture; fi",
            'printf "%s" "$(echo $(git commit -m fixture))"',
            "bash -lc 'git commit -m fixture'",
            "env -S 'git commit -m fixture'",
            "eval 'git commit -m fixture'",
        ):
            with self.subTest(command=command):
                result = self.guard(command)
                self.assertEqual(0, result.returncode, result.stderr)
                self.assertEqual("deny", json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"])

    def test_guard_distinguishes_wrapper_lookup_from_commit_options(self) -> None:
        for command, denied in (
            ("command git commit -v -m fixture", True),
            ("command -p git commit -v -m fixture", True),
            ("command -- git commit -v -m fixture", True),
            ("command git commit -m '-V'", True),
            ("command -v git commit", False),
            ("command -V git commit", False),
            ("command -p -v git commit", False),
            ("command -pv git commit", False),
        ):
            with self.subTest(command=command):
                result = self.guard(command)
                self.assertEqual(0, result.returncode, result.stderr)
                if denied:
                    self.assertTrue(result.stdout, command)
                    self.assertEqual("deny", json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"])
                else:
                    self.assertEqual("", result.stdout)

    def test_guard_does_not_interpret_file_edits_or_other_events_as_shell(self) -> None:
        for extra in ({"tool_name": "apply_patch"}, {"hook_event_name": "PostToolUse"}):
            result = self.guard("git commit", **extra)
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertEqual("", result.stdout)

    def test_guard_uses_observed_model_without_reading_transcript(self) -> None:
        result = self.guard("git commit", model="observed-model", transcript_path="/missing/private-transcript.jsonl")
        self.assertEqual(0, result.returncode, result.stderr)
        reason = json.loads(result.stdout)["hookSpecificOutput"]["permissionDecisionReason"]
        self.assertIn("observed-model", reason)
        self.assertNotIn("private-transcript", reason)

    def test_malformed_hook_input_blocks_instead_of_running_unchecked(self) -> None:
        result = subprocess.run(
            [sys.executable, str(GUARD)], input="not JSON", capture_output=True, text=True, check=False
        )
        self.assertEqual(2, result.returncode)
        self.assertIn("invalid hook input", result.stderr)


if __name__ == "__main__":
    unittest.main()
