"""Exercise structured development observations against the local SQLite ledger."""

import hashlib
import json
import sqlite3
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "plugins/heuristic/skills/decide/scripts"

with patch.object(sys, "path", [str(SCRIPTS), *sys.path]), patch.dict(sys.modules):
    import memory
    from observations import (
        forget_observations,
        observation_key,
        project_key,
        recent_observations,
        record_observation,
        set_feedback,
    )


PROJECT = "a" * 64
OTHER = "b" * 64
VERIFIED = {
    "outcome": "verified",
    "changes": [
        {"path": "src/component.py", "sha256": "c" * 64},
        {"path": "src/helper.py", "sha256": "d" * 64},
    ],
    "checks": ["unit-component", "unit-helper"],
}
FAILED = {
    "outcome": "failed",
    "changes": [{"path": "src/component.py", "sha256": "e" * 64}],
    "checks": ["unit-component"],
    "failures": ["assertion-error", "component.render"],
}


class HeuristicObservations(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "heuristic" / "memory.sqlite3"

    def test_empty_read_and_forget_do_not_create_a_database(self):
        self.assertEqual(recent_observations(self.path, PROJECT), [])
        self.assertEqual(forget_observations(self.path, PROJECT), 0)
        self.assertFalse(self.path.parent.exists())

    def test_canonical_equivalence_keeps_one_entry_and_the_original_payload(self):
        self.assertTrue(record_observation(self.path, PROJECT, VERIFIED))
        equivalent = {
            "checks": ["unit-helper", "unit-component", "unit-component"],
            "changes": [
                {"sha256": "d" * 64, "path": "src/helper.py"},
                {"sha256": "c" * 64, "path": "src/component.py"},
            ],
            "failures": [],
            "outcome": "verified",
        }
        self.assertFalse(record_observation(self.path, PROJECT, equivalent))
        self.assertTrue(record_observation(self.path, PROJECT, FAILED))
        self.assertFalse(record_observation(self.path, PROJECT, VERIFIED))
        self.assertEqual(recent_observations(self.path, PROJECT), [FAILED, VERIFIED])
        self.assertEqual(recent_observations(self.path, PROJECT, limit=1), [FAILED])

    def test_writes_are_idempotent_across_threads(self):
        with ThreadPoolExecutor(max_workers=8) as workers:
            results = list(workers.map(lambda _: record_observation(self.path, PROJECT, VERIFIED), range(16)))
        self.assertEqual(results.count(True), 1)
        self.assertEqual(recent_observations(self.path, PROJECT), [VERIFIED])
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")

    def test_observations_and_forget_are_scoped_to_project(self):
        self.assertTrue(record_observation(self.path, PROJECT, VERIFIED))
        self.assertEqual(recent_observations(self.path, OTHER), [])
        self.assertTrue(record_observation(self.path, OTHER, VERIFIED))
        self.assertTrue(record_observation(self.path, PROJECT, FAILED))
        self.assertEqual(forget_observations(self.path, PROJECT), 2)
        self.assertEqual(forget_observations(self.path, PROJECT), 0)
        self.assertEqual(recent_observations(self.path, PROJECT), [])
        self.assertEqual(recent_observations(self.path, OTHER), [VERIFIED])

    def test_feedback_updates_only_a_matching_observation_and_keeps_its_fingerprint(self):
        fingerprint = observation_key(VERIFIED)
        self.assertFalse(set_feedback(self.path, PROJECT, fingerprint, "confirmed"))
        self.assertFalse(self.path.parent.exists())
        self.assertTrue(record_observation(self.path, PROJECT, VERIFIED))
        self.assertTrue(record_observation(self.path, OTHER, VERIFIED))
        self.assertFalse(set_feedback(self.path, PROJECT, observation_key(FAILED), "confirmed"))
        with self.assertRaises(ValueError):
            set_feedback(self.path, PROJECT, fingerprint, "Great work")
        self.assertTrue(set_feedback(self.path, PROJECT, fingerprint, "confirmed"))
        self.assertFalse(set_feedback(self.path, PROJECT, fingerprint, "confirmed"))
        self.assertTrue(set_feedback(self.path, PROJECT, fingerprint, "regressed"))
        self.assertFalse(record_observation(self.path, PROJECT, VERIFIED))
        observed = recent_observations(self.path, PROJECT)
        self.assertEqual(observed, [{**VERIFIED, "feedback": "regressed"}])
        self.assertEqual(observation_key(observed[0]), fingerprint)
        self.assertEqual(recent_observations(self.path, OTHER), [VERIFIED])

    def test_cli_lists_resolved_project_and_requires_matching_key_to_forget(self):
        root = self.path.parent.parent
        expected = hashlib.sha256(str(root.resolve()).encode()).hexdigest()
        self.assertEqual(project_key(root), expected)
        self.assertTrue(record_observation(self.path, expected, VERIFIED))
        self.assertTrue(record_observation(self.path, OTHER, FAILED))
        cli = [sys.executable, "-B", str(SCRIPTS / "observations.py"), "--db", str(self.path)]

        def read(*args):
            return json.loads(subprocess.check_output([*cli, *args], cwd=root, text=True, timeout=10))

        self.assertEqual(read("list"), {"project": expected, "recent": [VERIFIED]})
        refused = subprocess.run(
            [*cli, "forget", "--confirm", OTHER], cwd=root, capture_output=True, text=True, timeout=10
        )
        self.assertNotEqual(refused.returncode, 0)
        self.assertEqual(read("list")["recent"], [VERIFIED])
        self.assertEqual(
            read("--project", str(root), "forget", "--confirm", expected),
            {"project": expected, "removed_observations": 1},
        )
        self.assertEqual(read("list")["recent"], [])
        self.assertEqual(recent_observations(self.path, OTHER), [FAILED])

    def test_v1_ledger_reads_remain_read_only_and_experiments_stay_separate(self):
        identity = {"space": "shop", "run": "existing"}
        existing = memory.execute(
            "start",
            {
                **identity,
                "topic": "checkout",
                "goal": "Lower latency",
                "metric": "ms",
                "direction": "min",
                "protocol": "v1",
                "baseline": 100,
                "baseline_evidence": "measured baseline",
                "max_trials": 1,
                "options": [
                    {
                        "id": "index",
                        "plan": "Add an index",
                        "scores": {"success": 80, "fit": 80, "maintainability": 80, "efficiency": 80, "safety": 80},
                    }
                ],
            },
            self.path,
        )["state"]
        original = self.path.read_bytes()
        self.assertEqual(recent_observations(self.path, PROJECT), [])
        self.assertEqual(forget_observations(self.path, PROJECT), 0)
        self.assertEqual(self.path.read_bytes(), original)

        self.assertTrue(record_observation(self.path, PROJECT, VERIFIED))
        self.assertEqual(recent_observations(self.path, PROJECT), [VERIFIED])
        self.assertEqual(forget_observations(self.path, PROJECT), 1)
        self.assertEqual(memory.execute("resume", identity, self.path)["state"], existing)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM runs").fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM trials").fetchone()[0], 0)
