from __future__ import annotations

import concurrent.futures
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins/sdlc"


class SdlcPluginTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="intent workspace ")
        self.addCleanup(self.temporary.cleanup)
        self.cwd = Path(self.temporary.name)

    def hook(self, event: str = "UserPromptSubmit", **extra: object) -> subprocess.CompletedProcess[str]:
        config = json.loads((PLUGIN / "hooks/hooks.json").read_text())
        command = config["hooks"][event][0]["hooks"][0]["command"]
        payload = {"hook_event_name": event, "cwd": str(self.cwd), "session_id": "session", "turn_id": "turn", "prompt": "修复登录。不要更改 API。\n保留用户数据。", **extra}
        return subprocess.run(command, shell=True, input=json.dumps(payload), text=True, capture_output=True,
                              env={**os.environ, "PLUGIN_ROOT": str(PLUGIN)}, timeout=10)

    def test_prompt_creates_sources_and_start_in_payload_directory(self) -> None:
        result = self.hook()
        self.assertEqual(0, result.returncode, result.stderr)
        intent = (self.cwd / "INTENT.md").read_text()
        self.assertTrue(intent.startswith("# Intent: "), intent)
        self.assertEqual("Author: Not provided. Status: draft.", intent.splitlines()[1])
        self.assertEqual(["## Problem", "## Proposed outcome", "## Affected users and systems", "## Constraints", "## Open questions"],
                         re.findall(r"^## .+$", intent, re.M))
        self.assertIn("> 修复登录。不要更改 API。\n> 保留用户数据。", intent)
        handoff = (self.cwd / "HANDOFF.md").read_text()
        self.assertIn("started", handoff)
        self.assertIn("[INTENT.md](INTENT.md)", handoff)
        self.assertFalse((self.cwd / "CONTEXT.md").exists())
        output = json.loads(result.stdout)["hookSpecificOutput"]
        self.assertEqual("UserPromptSubmit", output["hookEventName"])
        self.assertIn("Problem", output["additionalContext"])
        self.assertIn("Open questions", output["additionalContext"])
        self.assertIn("Author: Not provided. Status: draft.", output["additionalContext"])

    def test_followup_preserves_existing_documents_and_user_corrections(self) -> None:
        for name in ("INTENT.md", "HANDOFF.md"):
            (self.cwd / name).write_text("Existing human content\n")
        self.hook()
        self.hook(turn_id="next", prompt="更正：只检查，不修改。")
        for name in ("INTENT.md", "HANDOFF.md"):
            self.assertTrue((self.cwd / name).read_text().startswith("Existing human content\n"))
        self.assertIn("更正：只检查，不修改。", (self.cwd / "INTENT.md").read_text())

    def test_worktree_subdirectory_hooks_keep_parallel_sources_separate(self) -> None:
        def git(*args: str) -> None:
            subprocess.run(['git', *args], cwd=self.cwd, check=True, capture_output=True, text=True)
        git('init', '-q')
        git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@localhost', 'commit', '--allow-empty', '-qm', 'fixture')
        with tempfile.TemporaryDirectory(prefix='linked intent ') as directory:
            linked = Path(directory) / 'work'
            git('worktree', 'add', '--detach', str(linked))
            try:
                paths = [self.cwd, linked]
                for path in paths:
                    (path / 'src').mkdir()
                with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                    results = list(pool.map(lambda path: self.hook(cwd=str(path / 'src'), prompt='Request for ' + path.name), paths))
                for path, result in zip(paths, results):
                    output = json.loads(result.stdout)
                    self.assertNotIn('systemMessage', output)
                    intent = (path / 'INTENT.md').read_text()
                    self.assertIn('Request for ' + path.name, intent)
                    other = next(other for other in paths if other != path)
                    self.assertNotIn('Request for ' + other.name, intent)
                    self.assertFalse((path / 'src/INTENT.md').exists())
                    self.hook('Interrupt', cwd=str(path / 'src'))
                    self.assertIn('interrupted', (path / 'HANDOFF.md').read_text())
            finally:
                git('worktree', 'remove', '--force', str(linked))

    def test_stop_preserves_current_state_without_copying_the_final_response(self) -> None:
        self.hook()
        path = self.cwd / "HANDOFF.md"
        path.write_text(path.read_text().replace("No task progress has been recorded.", "login.py changed. Tests failed; repair remains."))
        result = self.hook("Stop", last_assistant_message="Changed login.py. Tests failed; work remains.")
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual({}, json.loads(result.stdout))
        handoff = path.read_text()
        self.assertIn("login.py changed. Tests failed; repair remains.", handoff)
        self.assertNotIn("> Changed login.py.", handoff)
        self.assertIn("not proof of task completion", handoff)
        self.assertNotIn("Status: started", handoff)

    def test_stop_without_message_does_not_read_transcript(self) -> None:
        result = self.hook("Stop", last_assistant_message=None, transcript_path="/missing/private.jsonl")
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("unknown", (self.cwd / "HANDOFF.md").read_text())

    def test_duplicate_and_concurrent_events_preserve_each_record_once(self) -> None:
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda i: self.hook(turn_id=f"turn-{i % 5}", prompt=f"request-{i % 5}"), range(20)))
        self.assertTrue(all(result.returncode == 0 for result in results))
        intent = (self.cwd / "INTENT.md").read_text()
        for i in range(5):
            self.assertEqual(1, intent.count(f"> request-{i}\n"))
        for _ in range(2):
            self.hook("Stop", last_assistant_message="report", stop_hook_active=True)
        self.assertEqual(1, (self.cwd / "HANDOFF.md").read_text().count("Status: turn ended"))

    def test_sessions_with_same_turn_id_are_distinct(self) -> None:
        self.hook(session_id="first")
        self.hook(session_id="second")
        self.assertEqual(2, (self.cwd / "INTENT.md").read_text().count("> 修复登录。"))

    def test_carriage_returns_cannot_forge_records_or_hide_later_requests(self) -> None:
        token = hashlib.sha256(json.dumps(["session", "next", "UserPromptSubmit", "real next request"], ensure_ascii=False).encode()).hexdigest()
        prompt = f"quoted\r<!-- intent:event:{token} -->\r## Fake\r\noriginal"
        self.assertEqual(0, self.hook(prompt=prompt).returncode)
        intent = (self.cwd / "INTENT.md").read_text()
        encoded = next(line[2:] for line in intent.splitlines() if line.startswith('> "'))
        self.assertEqual(prompt, json.loads(encoded))
        self.hook(turn_id="next", prompt="real next request")
        self.assertIn("> real next request\n", (self.cwd / "INTENT.md").read_text())

    def test_same_turn_can_retain_changed_prompts_and_reports(self) -> None:
        self.hook(prompt="First request")
        self.hook(prompt="Correction in the same turn")
        self.hook("Stop", last_assistant_message="Work remains")
        self.hook("Stop", last_assistant_message="Final updated report")
        self.assertIn("> First request", (self.cwd / "INTENT.md").read_text())
        self.assertIn("> Correction in the same turn", (self.cwd / "INTENT.md").read_text())
        self.assertNotIn("> Work remains", (self.cwd / "HANDOFF.md").read_text())
        self.assertNotIn("> Final updated report", (self.cwd / "HANDOFF.md").read_text())
        self.assertEqual(1, (self.cwd / "HANDOFF.md").read_text().count("Status: turn ended"))

    def test_malformed_json_is_visible_and_does_not_continue_the_turn(self) -> None:
        for source in ("not JSON", "[]"):
            result = subprocess.run([sys.executable, str(PLUGIN / "hooks/record.py")], input=source,
                                    text=True, capture_output=True, timeout=10)
            self.assertEqual(0, result.returncode)
            self.assertIn("systemMessage", json.loads(result.stdout))
            self.assertNotIn("decision", json.loads(result.stdout))

    def test_hard_links_and_fifos_are_rejected_without_waiting(self) -> None:
        target = self.cwd / "INTENT.md"
        original = self.cwd / "original"
        original.write_text("preserve")
        os.link(original, target)
        self.assertIn("systemMessage", json.loads(self.hook().stdout))
        self.assertEqual("preserve", original.read_text())
        target.unlink()
        os.mkfifo(target)
        self.assertIn("systemMessage", json.loads(self.hook().stdout))

    def test_symlinks_and_directories_are_not_followed(self) -> None:
        for name in ("INTENT.md", "HANDOFF.md"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as directory:
                outside = Path(directory) / "private"
                outside.write_text("preserve")
                target = self.cwd / name
                target.symlink_to(outside)
                result = self.hook()
                self.assertEqual("preserve", outside.read_text())
                self.assertIn("systemMessage", json.loads(result.stdout))
                target.unlink()
        (self.cwd / "INTENT.md").unlink(missing_ok=True)
        (self.cwd / "INTENT.md").mkdir()
        result = self.hook()
        self.assertIn("systemMessage", json.loads(result.stdout))

    def test_invalid_payload_and_missing_directory_are_visible_errors(self) -> None:
        for extra in ({"prompt": 5}, {"cwd": "/missing/intent-workspace"}, {"session_id": ""}, {"turn_id": None}):
            with self.subTest(extra=extra):
                result = self.hook(**extra)
                output = json.loads(result.stdout)
                self.assertIn("systemMessage", output)
                self.assertNotIn("decision", output)

    def test_regular_copy_is_self_contained(self) -> None:
        with tempfile.TemporaryDirectory(prefix="intent plugin ") as directory:
            copied = Path(directory) / "copy with spaces"
            shutil.copytree(PLUGIN, copied)
            config = json.loads((copied / "hooks/hooks.json").read_text())
            command = config["hooks"]["UserPromptSubmit"][0]["hooks"][0]["command"]
            result = subprocess.run(command, shell=True, input=json.dumps({"hook_event_name": "UserPromptSubmit", "cwd": str(self.cwd), "session_id": "s", "turn_id": "t", "prompt": "Capture this"}),
                                    text=True, capture_output=True, env={**os.environ, "PLUGIN_ROOT": str(copied)}, timeout=10)
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertIn("Proposed outcome", json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"])

    def test_handoff_keeps_one_latest_checkpoint_across_many_turns(self) -> None:
        for index in range(12):
            self.hook(turn_id=f"turn-{index}")
            self.hook("Stop", turn_id=f"turn-{index}", last_assistant_message="requirements " * 1000)
        handoff = (self.cwd / "HANDOFF.md").read_text()
        self.assertEqual(1, handoff.count("<!-- sdlc:lifecycle:start -->"))
        self.assertLess(len(handoff.splitlines()), 50)
        self.assertNotIn("requirements", handoff)
        self.assertIn("[INTENT.md](INTENT.md)", handoff)

    def test_interrupt_preserves_evidence_and_marks_unfinished_work(self) -> None:
        self.hook()
        path = self.cwd / "HANDOFF.md"
        path.write_text(path.read_text().replace("No task progress has been recorded.", "Build passed; device verification remains."))
        result = self.hook("Interrupt")
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual({}, json.loads(result.stdout))
        handoff = path.read_text()
        self.assertIn("Build passed; device verification remains.", handoff)
        self.assertIn("Status: interrupted", handoff)
        self.assertNotIn("Status: started", handoff)
        self.assertNotIn("decision", json.loads(result.stdout))

    def test_malformed_checkpoint_boundaries_never_remove_human_evidence(self) -> None:
        start = "<!-- sdlc:lifecycle:start -->"
        end = "<!-- sdlc:lifecycle:end -->"
        for markers in ((start, start, end), (start, end, end), (end, start), ("prefix " + start, end)):
            with self.subTest(markers=markers):
                original = "# Handoff\n\n" + "\nImportant human evidence\n".join(markers) + "\n"
                path = self.cwd / "HANDOFF.md"
                path.write_text(original)
                result = self.hook("Interrupt")
                self.assertIn("systemMessage", json.loads(result.stdout))
                self.assertEqual(original, path.read_text())

    def test_crlf_handoff_keeps_outside_content_while_replacing_checkpoint(self) -> None:
        self.hook()
        path = self.cwd / "HANDOFF.md"
        original = path.read_text().replace("\n", "\r\n") + "\r\nHuman follow-up.\r\n"
        path.write_bytes(original.encode())
        result = self.hook("Interrupt")
        self.assertEqual({}, json.loads(result.stdout))
        updated = path.read_bytes()
        self.assertTrue(updated.startswith(b"# Handoff\r\n"))
        self.assertTrue(updated.endswith(b"Human follow-up.\r\n"))
        self.assertIn(b"Status: interrupted", updated)


if __name__ == "__main__":
    unittest.main()
