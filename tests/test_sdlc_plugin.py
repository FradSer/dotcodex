from __future__ import annotations

import concurrent.futures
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
        self.env.pop("SDLC_RECORD_ID", None)
        self.env.pop("SDLC_CONFIG_FILE", None)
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

    def test_saving_an_intent_summary_preserves_prompts_since_the_last_read(self) -> None:
        intent = self.record / "INTENT.md"
        self.hook(prompt="First request")
        original = intent.read_text()
        self.hook(turn_id="next", prompt="Correction")
        for update in (original.replace("# Intent:", "# Intent: Revised"), "# Intent: New summary"):
            self.engine("document", {"name": "INTENT.md", "text": update})
            saved = intent.read_text()
            self.assertIn(update.splitlines()[0], saved)
            self.assertEqual(1, saved.count("> First request"))
            self.assertEqual(1, saved.count("> Correction"))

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

    def test_terminal_hooks_only_record_turns_started_on_the_active_task(self) -> None:
        self.hook(turn_id="old")
        self.engine("abort", {"reason": "replace task"})
        successor = Path(self.engine("init", {"task": "successor"})["globalRecord"])
        self.hook(turn_id="new")
        paths = [successor / name for name in ("HANDOFF.md", "task.json", "events.jsonl")]
        before = [path.read_bytes() for path in paths]

        for event in ("Stop", "Interrupt"):
            with self.subTest(event=event):
                self.assertEqual({}, self.hook(event, turn_id="old"))
                self.assertEqual({}, self.hook(event, session_id="unrelated", turn_id="new"))
                self.assertEqual(before, [path.read_bytes() for path in paths])

        self.assertEqual({}, self.hook("Interrupt", turn_id="new"))
        self.assertIn("Status: interrupted", paths[0].read_text())
        events = [json.loads(line) for line in paths[-1].read_text().splitlines()]
        self.assertEqual(
            ["started", "interrupted"], [event["lifecycle"] for event in events if event["action"] == "turn"]
        )

    def test_cli_and_pi_can_record_terminal_events_without_a_codex_start(self) -> None:
        for agent in ("cli", "pi"):
            result = self.engine(
                "turn",
                {"lifecycle": "ended", "reference": agent, "actor": {"agent": agent, "session": "session"}},
            )
            self.assertTrue(result["recorded"])
        events = [json.loads(line) for line in (self.record / "events.jsonl").read_text().splitlines()]
        self.assertEqual(["cli", "pi"], [event["actor"]["agent"] for event in events if event["action"] == "turn"])

    def test_first_recorded_prompt_in_each_session_includes_full_workflow(self) -> None:
        first = self.hook()["hookSpecificOutput"]["additionalContext"]
        retry = self.hook()["hookSpecificOutput"]["additionalContext"]
        next_turn = self.hook(turn_id="second", prompt="Follow-up")["hookSpecificOutput"]["additionalContext"]
        new_session = self.hook(session_id="another")["hookSpecificOutput"]["additionalContext"]
        for context in (first, retry, next_turn, new_session):
            self.assertIn(str(self.record), context)
            self.assertIn(str(PLUGIN / "skills/sdlc"), context)
        self.assertIn("Required INTENT.md template", first)
        self.assertNotIn("Required INTENT.md template", retry)
        self.assertNotIn("Required INTENT.md template", next_turn)
        self.assertIn("HANDOFF.md", next_turn)
        self.assertIn("INTENT.md", next_turn)
        self.assertIn("Required INTENT.md template", new_session)

    def test_parallel_prompts_retain_each_request_without_snapshots_or_state_writes(self) -> None:
        paths = (self.record / "state.json", self.project / "registry.json")
        original = [(p.read_text(), p.stat().st_ino) for p in paths]
        snapshots = set((self.record / "snapshots").iterdir())
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            outputs = list(pool.map(lambda i: self.hook(turn_id=f"turn-{i}", prompt=f"request-{i}"), range(4)))
        self.assertEqual([], [output["systemMessage"] for output in outputs if "systemMessage" in output])
        self.assertFalse((self.record / "engine.lock").exists())
        contexts = [output["hookSpecificOutput"]["additionalContext"] for output in outputs]
        self.assertEqual(1, sum("Required INTENT.md template" in context for context in contexts))
        intent = (self.record / "INTENT.md").read_text()
        for index in range(4):
            self.assertEqual(1, intent.count(f"request-{index}"))
        self.assertEqual(snapshots, set((self.record / "snapshots").iterdir()))
        self.assertEqual(original, [(p.read_text(), p.stat().st_ino) for p in paths])
        events = [json.loads(line) for line in (self.record / "events.jsonl").read_text().splitlines()]
        self.assertEqual(4, len([event for event in events if event["action"] == "turn"]))

    def test_events_are_metadata_only_and_deduped(self) -> None:
        self.hook(prompt="source request")
        self.hook(prompt="updated source request")
        self.hook("Stop", last_assistant_message="PRIVATE_FINAL_RESPONSE_777")
        handoff = (self.record / "HANDOFF.md").read_text()
        self.hook(prompt="source request")
        self.hook(prompt="updated source request")
        self.hook("Stop", last_assistant_message="PRIVATE_FINAL_RESPONSE_777")
        intent = (self.record / "INTENT.md").read_text()
        self.assertEqual(1, intent.count("> source request"))
        self.assertEqual(1, intent.count("> updated source request"))
        self.assertIn("Status: turn ended", handoff)
        self.assertEqual(handoff, (self.record / "HANDOFF.md").read_text())
        events = [json.loads(line) for line in (self.record / "events.jsonl").read_text().splitlines()]
        self.assertEqual(
            ["started", "started", "ended"], [event["lifecycle"] for event in events if event["action"] == "turn"]
        )
        raw_events = json.dumps(events)
        self.assertNotIn("source request", raw_events)
        self.assertNotIn("PRIVATE_FINAL_RESPONSE_777", raw_events)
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
        self.hook()
        state = json.loads((self.record / "state.json").read_text())
        state["globalRecord"] = str(outside)
        (self.record / "state.json").write_text(json.dumps(state))
        output = self.hook("Stop", last_assistant_message="done")
        self.assertEqual({}, output)
        self.assertEqual([], list(outside.iterdir()))
        self.assertIn("Status: turn ended", (self.record / "HANDOFF.md").read_text())

    def test_malformed_global_handoff_is_visible_and_preserved(self) -> None:
        self.hook()
        start, end = "<!-- sdlc:lifecycle:start -->", "<!-- sdlc:lifecycle:end -->"
        path = self.record / "HANDOFF.md"
        original = "# Handoff\n\n" + "\nImportant human evidence\n".join((start, start, end)) + "\n"
        path.write_text(original)
        result = self.hook("Stop")
        self.assertIn("systemMessage", result)
        self.assertEqual(original, path.read_text())

    def test_prompt_recording_failure_is_visible_to_the_user_and_model(self) -> None:
        intent = self.record / "INTENT.md"
        original = intent.read_text()
        (self.record / "HANDOFF.md").write_text("# Handoff\n\n<!-- sdlc:lifecycle:start -->\n")
        output = self.hook()
        self.assertIn("malformed lifecycle markers", output["systemMessage"])
        context = output["hookSpecificOutput"]["additionalContext"]
        self.assertIn("malformed lifecycle markers", context)
        self.assertIn("Inspect the task record", context)
        self.assertNotIn("The user's request was not archived", context)
        self.assertNotIn("The SDLC plugin recorded this turn", context)
        self.assertEqual(original, intent.read_text())

    def test_aborted_task_notice_prevents_automatic_reinitialization(self) -> None:
        self.engine("abort", {"reason": "awaiting policy"})
        output = self.hook(prompt="Read the source")
        self.assertNotIn("systemMessage", output)
        context = output["hookSpecificOutput"]["additionalContext"]
        self.assertIn("awaiting policy", context)
        self.assertIn("Do not initialize a new task unless the user asks", context)
        self.assertNotIn("The SDLC plugin recorded this turn", context)

    def test_global_record_lock_is_shared_with_engine(self) -> None:
        lock = self.record / "engine.lock"
        lock.write_text("held")
        output = self.hook()
        self.assertIn("systemMessage", output)
        self.assertTrue(lock.exists())

    def test_no_active_task_allows_edits_and_release_tools(self) -> None:
        uninitialized = self.base / "uninitialized"
        uninitialized.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=uninitialized, check=True)
        absent_home = self.base / "absent-sdlc-home"
        for home in (self.home, absent_home):
            with self.subTest(home=home):
                self.env["SDLC_HOME"] = str(home)
                self.assertEqual(
                    {},
                    self.hook(
                        "PreToolUse", cwd=str(uninitialized), tool_name="Write", tool_input={"file_path": "a.txt"}
                    ),
                )
                self.assertEqual(
                    {}, self.hook("PreToolUse", cwd=str(uninitialized), tool_name="mcp__prod__release", tool_input={})
                )
                output = self.hook(cwd=str(uninitialized))
                self.assertNotIn("systemMessage", output)
                self.assertIn("no active SDLC task", output["hookSpecificOutput"]["additionalContext"])
        self.assertFalse(absent_home.exists())

    def test_guard_denies_when_an_active_task_state_cannot_be_read(self) -> None:
        (self.record / "state.json").unlink()
        for tool, arguments in (("Write", {"file_path": "a.txt"}), ("mcp__prod__release", {})):
            with self.subTest(tool=tool):
                result = self.hook("PreToolUse", tool_name=tool, tool_input=arguments)["hookSpecificOutput"]
                self.assertEqual("deny", result["permissionDecision"])
                self.assertIn("state.json", result["permissionDecisionReason"])

    def test_guard_denies_release_tools_during_an_active_task(self) -> None:
        result = self.hook("PreToolUse", tool_name="mcp__prod__release", tool_input={})
        decision = result["hookSpecificOutput"]
        self.assertEqual("deny", decision["permissionDecision"])
        self.assertIn("gated deploy action", decision["permissionDecisionReason"])

    def test_guard_requires_native_edit_paths_in_an_active_task(self) -> None:
        state_path = self.record / "state.json"
        state = json.loads(state_path.read_text())
        state["stage"] = "build"
        state_path.write_text(json.dumps(state))
        cases = (
            ("Write", {}, "file path"),
            ("Edit", {"file_path": " "}, "file path"),
            ("apply_patch", {"command": "*** Begin Patch\n*** End Patch"}, "file header"),
            ("apply_patch", {"command": "*** Update File: "}, "file path"),
        )
        for tool, arguments, reason in cases:
            with self.subTest(tool=tool, arguments=arguments):
                output = self.hook("PreToolUse", tool_name=tool, tool_input=arguments)
                self.assertIn("hookSpecificOutput", output)
                decision = output["hookSpecificOutput"]
                self.assertEqual("deny", decision["permissionDecision"])
                self.assertIn(reason, decision["permissionDecisionReason"])
        self.assertEqual({}, self.hook("PreToolUse", tool_name="Edit", tool_input={"file_path": "a.txt"}))

    def test_guard_denies_cross_worktree_move_after_plan_approval(self) -> None:
        subprocess.run(
            ["git", "worktree", "add", "--detach", str(self.cwd / "nested")],
            cwd=self.cwd,
            check=True,
            capture_output=True,
        )
        state_path = self.record / "state.json"
        state = json.loads(state_path.read_text())
        state["stage"] = "build"
        state_path.write_text(json.dumps(state))
        result = self.hook(
            "PreToolUse",
            tool_name="apply_patch",
            tool_input={"command": "*** Update File: a.txt\n*** Move to: nested/a.txt\n"},
        )
        decision = result["hookSpecificOutput"]
        self.assertEqual("deny", decision["permissionDecision"])
        self.assertIn("another Git worktree", decision["permissionDecisionReason"])
        self.assertEqual({}, self.hook("PreToolUse", tool_name="Write", tool_input={"file_path": "a.txt"}))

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
