from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins/sdlc"
ENGINE = PLUGIN / "skills/sdlc/scripts/sdlc.py"
HOOK = PLUGIN / "hooks/record.py"


class SdlcPluginTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="sdlc-global-hook ")
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name).resolve()
        self.cwd = self.base / "repo"
        self.cwd.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=self.cwd, check=True, capture_output=True)
        subprocess.run(
            [
                "git",
                "-c",
                "user.name=Fixture",
                "-c",
                "user.email=fixture@localhost",
                "commit",
                "--allow-empty",
                "-qm",
                "fixture",
            ],
            cwd=self.cwd,
            check=True,
            capture_output=True,
        )
        self.home = self.base / "sdlc-home"
        self.env = {**os.environ, "PLUGIN_ROOT": str(PLUGIN), "SDLC_HOME": str(self.home)}
        state = self.engine("init", {"task": "hook-task"})
        self.project = self.home / "projects" / state["project"]
        self.record = Path(state["globalRecord"])

    def engine(self, action: str, args: dict[str, object] | None = None) -> dict[str, object]:
        result = subprocess.run(
            [sys.executable, str(ENGINE), action, "--cwd", str(self.cwd), "--args", json.dumps(args or {})],
            env=self.env,
            text=True,
            capture_output=True,
            timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def hook(self, event: str = "UserPromptSubmit", **extra: object) -> dict[str, object]:
        config = json.loads((PLUGIN / "hooks/hooks.json").read_text())
        command = config["hooks"][event][0]["hooks"][0]["command"]
        payload = {
            "hook_event_name": event,
            "cwd": str(self.cwd),
            "session_id": "session",
            "turn_id": "turn",
            "prompt": "修复登录。不要更改 API。\n保留用户数据。",
            **extra,
        }
        result = subprocess.run(
            command, shell=True, input=json.dumps(payload), text=True, capture_output=True, env=self.env, timeout=15
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_prompt_records_source_and_checkpoint_in_global_markdown(self) -> None:
        output = self.hook()
        self.assertIn("hookSpecificOutput", output)
        self.assertIn("修复登录", (self.record / "INTENT.md").read_text())
        self.assertIn("Status: started", (self.record / "HANDOFF.md").read_text())
        self.assertFalse((self.cwd / "INTENT.md").exists())
        self.assertFalse((self.cwd / "HANDOFF.md").exists())
        self.assertFalse((self.cwd / ".sdlc").exists())

    def test_stop_does_not_copy_final_response(self) -> None:
        self.hook()
        (self.record / "HANDOFF.md").write_text(
            "# Handoff\nIntent: [INTENT.md](INTENT.md)\n\n## Current state\nBuild passed; device verification remains.\n"
        )
        output = self.hook("Stop", last_assistant_message="PRIVATE_FINAL_RESPONSE_777")
        self.assertEqual({}, output)
        handoff = (self.record / "HANDOFF.md").read_text()
        self.assertIn("Build passed; device verification remains.", handoff)
        self.assertNotIn("PRIVATE_FINAL_RESPONSE_777", handoff)
        self.assertIn("Status: turn ended", handoff)

    def test_events_are_metadata_only_and_deduped(self) -> None:
        outputs = [self.hook(turn_id=f"turn-{i % 2}", prompt=f"request-{i % 2}") for i in range(8)]
        self.assertTrue(all("hookSpecificOutput" in output for output in outputs), outputs)
        intent = (self.record / "INTENT.md").read_text()
        self.assertLessEqual(intent.count("request-0"), 1)
        self.assertLessEqual(intent.count("request-1"), 1)
        self.assertGreaterEqual(intent.count("request-0") + intent.count("request-1"), 1)
        events = [json.loads(line) for line in (self.record / "events.jsonl").read_text().splitlines()]
        raw_events = json.dumps(events)
        self.assertNotIn("PRIVATE_FINAL_RESPONSE_777", raw_events)
        self.assertTrue(any(event.get("action") == "turn" for event in events))
        self.assertTrue(all(set(event["artifacts"]) >= {"INTENT.md", "HANDOFF.md"} for event in events))

    def test_actor_tokens_are_bounded_and_transcript_source_is_bounded(self) -> None:
        self.engine(
            "turn",
            {
                "lifecycle": "started",
                "reference": "bounded",
                "actor": {"agent": "codex", "session": "s" * 500, "source": "/tmp/" + "p" * 1000},
            },
        )
        events = [json.loads(line) for line in (self.record / "events.jsonl").read_text().splitlines()]
        self.assertLessEqual(len(json.dumps(events[-1]["actor"])), 700)

    def test_outside_record_is_ignored_without_writing(self) -> None:
        outside = self.base / "outside-record"
        outside.mkdir()
        state = json.loads((self.record / "state.json").read_text())
        state["globalRecord"] = str(outside)
        (self.record / "state.json").write_text(json.dumps(state))
        output = self.hook("Stop", last_assistant_message="done")
        self.assertEqual({}, output)
        self.assertEqual([], list(outside.iterdir()))

    def test_malformed_global_handoff_is_visible_and_preserved(self) -> None:
        start, end = "<!-- sdlc:lifecycle:start -->", "<!-- sdlc:lifecycle:end -->"
        path = self.record / "HANDOFF.md"
        original = "# Handoff\n\n" + "\nImportant human evidence\n".join((start, start, end)) + "\n"
        path.write_text(original)
        result = self.hook("Stop")
        self.assertIn("systemMessage", result)
        self.assertEqual(original, path.read_text())

    def test_global_record_lock_is_shared_with_engine(self) -> None:
        lock = self.record / "engine.lock"
        lock.write_text("held")
        output = self.hook()
        self.assertIn("systemMessage", output)
        self.assertTrue(lock.exists())

    def test_guard_allows_uninitialized_repo(self) -> None:
        uninitialized = self.base / "uninitialized"
        uninitialized.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=uninitialized, check=True)
        payload = {
            "hook_event_name": "PreToolUse",
            "cwd": str(uninitialized),
            "tool_name": "Write",
            "tool_input": {"file_path": str(uninitialized / "a.txt")},
        }
        result = subprocess.run(
            [sys.executable, str(HOOK)],
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            env=self.env,
            timeout=15,
        )
        self.assertEqual({}, json.loads(result.stdout))

    def test_guard_denies_cross_worktree_move(self) -> None:
        payload = {
            "hook_event_name": "PreToolUse",
            "cwd": str(self.cwd),
            "tool_name": "apply_patch",
            "tool_input": {"command": "*** Update File: HANDOFF.md\n*** Move to: code.txt\n"},
        }
        result = subprocess.run(
            [sys.executable, str(HOOK)],
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            env=self.env,
            timeout=15,
        )
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual("deny", json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"])

    def test_invalid_payload_is_visible(self) -> None:
        for payload in ("not JSON", "[]"):
            result = subprocess.run(
                [sys.executable, str(HOOK)], input=payload, text=True, capture_output=True, env=self.env, timeout=15
            )
            self.assertEqual(0, result.returncode)
            self.assertIn("systemMessage", json.loads(result.stdout))

    def test_plugin_copy_is_self_contained(self) -> None:
        with tempfile.TemporaryDirectory(prefix="sdlc plugin copy ") as directory:
            copied = Path(directory) / "plugin"
            shutil.copytree(PLUGIN, copied)
            config = json.loads((copied / "hooks/hooks.json").read_text())
            command = config["hooks"]["UserPromptSubmit"][0]["hooks"][0]["command"]
            payload = {
                "hook_event_name": "UserPromptSubmit",
                "cwd": str(self.cwd),
                "session_id": "s",
                "turn_id": "t",
                "prompt": "Capture this",
            }
            result = subprocess.run(
                command,
                shell=True,
                input=json.dumps(payload),
                text=True,
                capture_output=True,
                env={**self.env, "PLUGIN_ROOT": str(copied)},
                timeout=15,
            )
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertIn("Proposed outcome", json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"])


if __name__ == "__main__":
    unittest.main()
