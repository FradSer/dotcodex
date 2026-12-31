"""Lifecycle races and recovery with real engine processes and a disposable SDLC home."""

from __future__ import annotations

import errno
import json
import os
import select
import subprocess
import sys
import unittest
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from plugins.sdlc.skills.sdlc.scripts import sdlc
from tests import test_sdlc_playbook as playbook

# Stop one invocation at a precise boundary without depending on process start times.
PAUSED_CLI = """
import sys, sdlc
point = sys.argv.pop(1)
after = point.startswith("after:")
point = point.removeprefix("after:")
original = getattr(sdlc, point)
def pause(*args, **kwargs):
    if after:
        result = original(*args, **kwargs)
    print("ready", flush=True)
    input()
    return result if after else original(*args, **kwargs)
setattr(sdlc, point, pause)
sys.exit(sdlc.main())
"""
WRITE = {"tool": "Write", "input": {"file_path": "code.txt"}}
TURN = {"lifecycle": "started", "reference": "queued", "prompt": "Queued request"}


class LifecycleTests(unittest.TestCase):
    def setUp(self) -> None:
        self.task = playbook.PlaybookTests()
        self.task.setUp()
        self.addCleanup(self.task.doCleanups)
        self.cli = self.task.cli

    @contextmanager
    def paused(self, point: str, action: str, args: dict | None = None) -> Iterator[subprocess.Popen[str]]:
        command = [
            sys.executable,
            "-c",
            PAUSED_CLI,
            point,
            action,
            "--cwd",
            str(self.task.cwd),
            "--args",
            json.dumps(args or {}),
        ]
        with subprocess.Popen(
            command,
            cwd=playbook.SCRIPT.parent,
            env=self.task.env,
            text=True,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        ) as child:
            try:
                self.assertTrue(select.select([child.stdout], [], [], 10)[0], "Engine never reached the barrier")
                self.assertEqual("ready", child.stdout.readline().strip())
                yield child
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait()

    def test_only_one_competing_init_can_register_a_task(self) -> None:
        with self.paused("locked", "init", {"task": "late"}) as child:
            first = self.cli("init", {"task": "first"})
            _, error = child.communicate("\n", timeout=10)
            self.assertNotEqual(0, child.returncode)
            self.assertIn("active task", error)
        record = Path(first["globalRecord"])
        self.assertEqual([record], list(record.parent.iterdir()))
        self.assertEqual(first["recordId"], self.cli("status")["recordId"])

    def maintenance_record(self) -> None:
        self.task.prepare()
        state_file = self.task.record / "state.json"
        state = json.loads(state_file.read_text())
        state_file.write_text(json.dumps({**state, "stage": "maintain"}))

    def test_queued_turn_cannot_reactivate_an_archive_or_touch_its_successor(self) -> None:
        self.maintenance_record()
        self.assertIn("archive", self.cli("abort", {"reason": "done"}, passed=False)["error"].lower())
        with self.paused("locked", "turn", TURN) as first, self.paused("locked", "turn", TURN) as second:
            self.cli("archive")
            output, error = first.communicate("\n", timeout=10)
            self.assertEqual(0, first.returncode, error)
            self.assertFalse(json.loads(output)["recorded"])
            replacement = self.cli("init", {"task": "next"})
            second.communicate("\n", timeout=10)
            self.assertNotEqual(0, second.returncode)
        self.assertEqual(replacement["recordId"], self.cli("status")["recordId"])
        for record in (self.task.record, Path(replacement["globalRecord"])):
            self.assertNotIn("Queued request", (record / "INTENT.md").read_text())

    def test_retry_finishes_only_the_same_interrupted_archive(self) -> None:
        self.maintenance_record()
        with self.paused("set_active", "archive") as child:
            child.kill()
            child.wait()
        target = self.task.project / "archive/fixture"
        original = (target / "state.json").read_bytes()
        self.assertEqual(str(target), self.cli("archive")["archived"])
        events = (self.task.record / "events.jsonl").read_text().splitlines()
        self.assertEqual(1, sum(json.loads(entry)["action"] == "archive" for entry in events))
        self.maintenance_record()
        self.cli("archive", passed=False)
        self.assertEqual(original, (target / "state.json").read_bytes())
        self.assertEqual(self.task.record.name, self.cli("status")["recordId"])

    @contextmanager
    def missed_lock_creation(self) -> Iterator[None]:
        """Reproduce the macOS open race on any runner, leaving flock and link operations real."""
        real_open = os.open
        missed = False

        def racing_open(path: str | Path, flags: int, *args: int, **kwargs: int) -> int:
            nonlocal missed
            if path == "engine.flock" and flags & os.O_CREAT and not missed:
                missed = True
                raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), path)
            return real_open(path, flags, *args, **kwargs)

        with patch.object(os, "open", racing_open):
            yield
        self.assertTrue(missed)

    def test_lock_creation_race_reuses_the_existing_inode(self) -> None:
        root = self.task.base
        lock = root / "engine.flock"
        marker = root / "engine.lock"
        lock.touch()
        original = lock.stat()
        with self.missed_lock_creation(), sdlc.locked(root, wait=0):
            self.assertTrue(os.path.samestat(original, marker.stat()))
        self.assertTrue(os.path.samestat(original, lock.stat()))
        self.assertFalse(marker.exists())

    def test_lock_creation_race_respects_a_live_writer(self) -> None:
        record = Path(self.cli("init")["globalRecord"])
        with self.paused("execute", "turn", TURN):
            with self.missed_lock_creation(), self.assertRaisesRegex(ValueError, "holds the task lock"):
                with sdlc.locked(record, wait=0):
                    self.fail("Entered the active writer's critical section")
            self.assertTrue((record / "engine.lock").samefile(record / "engine.flock"))

    def test_lock_creation_retry_cannot_replace_a_missing_file_or_follow_a_symlink(self) -> None:
        root = self.task.base
        lock = root / "engine.flock"
        with self.missed_lock_creation(), self.assertRaises(FileNotFoundError), sdlc.locked(root, wait=0):
            self.fail("Created a replacement lock")
        self.assertFalse(lock.exists())
        lock.symlink_to(self.task.policy)
        with self.missed_lock_creation(), self.assertRaises(OSError) as error, sdlc.locked(root, wait=0):
            self.fail("Followed a symbolic link")
        self.assertEqual(errno.ELOOP, error.exception.errno)
        self.assertTrue(lock.is_symlink())
        self.assertFalse((root / "engine.lock").exists())

    def test_killed_writer_is_recoverable_without_removing_a_live_pi_lock(self) -> None:
        record = Path(self.cli("init")["globalRecord"])
        marker = record / "engine.lock"
        with self.paused("execute", "turn", TURN) as child:
            self.assertTrue(marker.exists())
            denied = subprocess.run(
                [sys.executable, str(playbook.SCRIPT), "status", "--lock-wait", "0"],
                cwd=self.task.cwd,
                env=self.task.env,
                text=True,
                capture_output=True,
                timeout=10,
            )
            self.assertNotEqual(0, denied.returncode)
            self.assertIn("lock", denied.stderr)
            child.kill()
            child.wait()
        self.assertTrue(self.cli("turn", TURN)["recorded"])
        self.assertFalse(marker.exists())
        # Pi's recorder uses exclusive create, followed by unlink when it exits.
        with marker.open("x") as stream:
            stream.write(json.dumps({"pid": os.getpid(), "owner": "pi"}))
        self.assertIn("lock", self.cli("turn", TURN, passed=False)["error"])
        self.assertEqual("pi", json.loads(marker.read_text())["owner"])
        marker.unlink()
        self.cli("status")
        self.assertFalse(marker.exists())

    def test_abort_preserves_the_record_and_recovers_from_unusable_config(self) -> None:
        state = self.cli("init", {"task": "stuck"})
        record = Path(state["globalRecord"])
        self.task.env["SDLC_RECORD_ID"] = state["recordId"]
        self.task.env["SDLC_CONFIG_FILE"] = str(self.task.base / "missing.json")
        (record.parents[1] / "config.json").write_text("{")
        for value in ("", "two\nlines", "x" * 241):
            self.assertIn("reason", self.cli("abort", {"reason": value}, passed=False)["error"])
        self.assertTrue(self.cli("turn", TURN)["recorded"])
        reason = "Missing configuration"
        result = self.cli("abort", {"reason": reason})
        target = Path(result["aborted"])
        self.assertEqual(record.parents[1] / "aborted" / record.name, target)
        self.assertFalse(record.exists())
        self.assertFalse((target / "engine.lock").exists())
        self.assertIn("Queued request", (target / "INTENT.md").read_text())
        saved = json.loads((target / "state.json").read_text())
        self.assertEqual(str(target), saved["globalRecord"])
        self.assertEqual(reason, saved["aborted"]["reason"])
        events = [json.loads(line) for line in (target / "events.jsonl").read_text().splitlines()]
        self.assertEqual(["init", "turn", "abort"], [row["action"] for row in events])
        self.assertEqual(("intent", reason), (events[-1]["stage"], events[-1]["reason"]))
        self.assertEqual({"passed": True, "active": False}, self.cli("guard", WRITE))
        self.assertEqual(reason, self.cli("turn", TURN)["aborted"]["reason"])
        self.assertNotEqual(record, Path(self.cli("init", {"task": "fresh"})["globalRecord"]))
        self.assertIn("Approve", self.cli("guard", WRITE, passed=False)["error"])

    def test_stale_selector_cannot_abort_the_replacement_task(self) -> None:
        first = self.cli("init")
        self.cli("abort", {"reason": "complete"})
        second = self.cli("init")
        self.task.env["SDLC_RECORD_ID"] = first["recordId"]
        self.assertIn("worktree", self.cli("abort", {"reason": "old request"}, passed=False)["error"])
        self.task.env.pop("SDLC_RECORD_ID")
        self.assertEqual(second["recordId"], self.cli("status")["recordId"])

    def test_abort_rejects_another_worktrees_record(self) -> None:
        here = self.cli("init")
        other = self.task.linked_worktree("other")
        there = self.cli("init", cwd=other)
        for field in ("recordId", "SDLC_RECORD_ID"):
            with self.subTest(field=field):
                args = {"reason": "wrong worktree"}
                if field == "recordId":
                    args[field] = there["recordId"]
                else:
                    self.task.env[field] = there["recordId"]
                self.assertIn("worktree", self.cli("abort", args, passed=False)["error"])
                self.task.env.pop("SDLC_RECORD_ID", None)
                self.assertEqual(here["recordId"], self.cli("status")["recordId"])
                self.assertEqual(there["recordId"], self.cli("status", cwd=other)["recordId"])

    def test_failed_abort_keeps_registration_and_can_be_retried(self) -> None:
        record = Path(self.cli("init")["globalRecord"])
        project = record.parents[1]
        registry = project / "registry.json"
        original = registry.read_bytes()
        destination = project / "aborted" / record.name
        destination.mkdir(parents=True)
        events = record / "events.jsonl"
        state = (record / "state.json").read_bytes()
        for failure in ("collision", "events"):
            with self.subTest(failure=failure):
                if failure == "events":
                    events.rename(record / "saved")
                    events.mkdir()
                self.cli("abort", {"reason": "blocked"}, passed=False)
                self.assertEqual(original, registry.read_bytes())
                self.assertEqual(state, (record / "state.json").read_bytes())
                self.assertIn("Approve", self.cli("guard", WRITE, passed=False)["error"])
                if failure == "collision":
                    destination.rmdir()
                else:
                    events.rmdir()
                    (record / "saved").rename(events)
        self.cli("abort", {"reason": "retry"})
        self.assertEqual(2, len((destination / "events.jsonl").read_text().splitlines()))

    def test_abort_rolls_back_if_the_registry_cannot_be_updated(self) -> None:
        record = Path(self.cli("init")["globalRecord"])
        project = record.parents[1]
        files = [project / "registry.json", record / "task.json", record / "state.json", record / "events.jsonl"]
        originals = [path.read_bytes() for path in files]
        with self.paused("set_active", "abort", {"reason": "retry"}) as child:
            self.assertFalse(record.exists())
            self.assertTrue((project / "aborted" / record.name).is_dir())
            self.cli("guard", WRITE, passed=False)
            lock = project / "lock"
            lock.unlink()
            lock.mkdir()
            child.communicate("\n", timeout=10)
            self.assertNotEqual(0, child.returncode)
            lock.rmdir()
        self.assertEqual(originals, [path.read_bytes() for path in files])
        self.assertIn("Approve", self.cli("guard", WRITE, passed=False)["error"])
        self.cli("abort", {"reason": "retry"})

    def test_termination_after_abort_commit_preserves_the_aborted_record(self) -> None:
        record = Path(self.cli("init")["globalRecord"])
        with self.paused("after:set_active", "abort", {"reason": "committed"}) as child:
            child.terminate()
            child.wait(timeout=10)
        self.assertFalse(record.exists())
        target = record.parents[1] / "aborted" / record.name
        self.assertEqual("committed", json.loads((target / "state.json").read_text())["aborted"]["reason"])
        self.assertEqual("committed", self.cli("turn", TURN)["aborted"]["reason"])
        self.assertEqual({"passed": True, "active": False}, self.cli("guard", WRITE))

    def test_queued_prompt_survives_another_process_recovering_the_task(self) -> None:
        record = Path(self.cli("init")["globalRecord"])
        with self.paused("set_active", "abort", {"reason": "interrupted"}) as child:
            child.kill()
            child.wait()
        with self.paused("locked", "turn", TURN) as prompt:
            self.assertEqual(record.name, self.cli("status")["recordId"])
            output, error = prompt.communicate("\n", timeout=10)
            self.assertEqual(0, prompt.returncode, error)
            self.assertTrue(json.loads(output)["recorded"])
        self.assertEqual(1, (record / "INTENT.md").read_text().count("Queued request"))

    def test_interrupted_abort_is_recoverable_without_unprotecting_the_worktree(self) -> None:
        record = Path(self.cli("init")["globalRecord"])
        with self.paused("set_active", "abort", {"reason": "interrupted"}) as child:
            child.kill()
            child.wait()
        self.cli("guard", WRITE, passed=False)
        self.assertEqual(record.name, self.cli("status")["recordId"])
        self.assertIn("Approve", self.cli("guard", WRITE, passed=False)["error"])
        self.assertNotIn("aborted", json.loads((record / "state.json").read_text()))
        result = self.cli("abort", {"reason": "final"})
        events = [json.loads(line) for line in (Path(result["aborted"]) / "events.jsonl").read_text().splitlines()]
        self.assertEqual(["final"], [event["reason"] for event in events if event["action"] == "abort"])

    def test_unreadable_home_cannot_be_treated_as_an_inactive_task(self) -> None:
        invalid = self.task.base / "not-a-directory"
        invalid.write_text("blocked")
        self.task.env["SDLC_HOME"] = str(invalid)
        self.cli("guard", WRITE, passed=False)

    def test_invalid_registry_cannot_be_treated_as_an_inactive_task(self) -> None:
        record = Path(self.cli("init")["globalRecord"])
        registry = record.parents[1] / "registry.json"
        for bad in ([], {}, {"version": 1, "worktrees": {str(self.task.cwd): ""}}):
            registry.write_text(json.dumps(bad))
            self.assertIn("registry", self.cli("guard", WRITE, passed=False)["error"].lower())
