"""Exercise code evolution through its local CLI, including blind validation."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1] / "plugins/heuristic"
CLI = PLUGIN / "skills/evolve/scripts/evolve.py"
DECIDE = PLUGIN / "skills/decide/scripts/heuristic.py"
JUDGE = """
import json, sys, runpy
value = runpy.run_path(sys.argv[1])["score"](sys.argv[2])
print(json.dumps({"value":value, "checks":{"bounds":value <= 10}, "trace":"check bounds"}))
"""


class EvolutionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.lab = self.root / "run"
        self.db = self.root / "memory.sqlite3"
        self.spec = {
            "space": "store",
            "topic": "ranking",
            "goal": "Increase the score",
            "metric": "points",
            "protocol": "fixture-v1",
            "direction": "max",
            "guards": ["bounds"],
            "run": "experiment",
            "max_trials": 3,
            "timeout": 3,
        }
        self.write("judge.py", JUDGE)
        self.write("baseline.py", "def score(split): return 1")

    def write(self, name, content):
        (self.root / name).write_text(content if isinstance(content, str) else json.dumps(content))

    def command(self, *args, success=True):
        result = subprocess.run(
            [sys.executable, "-B", str(CLI), "--lab", str(self.lab), "--db", str(self.db), *args],
            cwd=self.root,
            capture_output=True,
            text=True,
            timeout=10,
        )
        if not success:
            self.assertNotEqual(result.returncode, 0)
            return result.stderr
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def init(self):
        self.write("spec.json", self.spec)
        return self.command("init", "spec.json", "baseline.py", "judge.py")

    def trial(self, name, code, success=True):
        self.write("candidate.py", code)
        self.write(
            "option.json",
            {
                "id": name,
                "plan": "Try " + name,
                "scores": {"success": 65, "fit": 80, "efficiency": 70, "maintainability": 80, "safety": 90},
            },
        )
        return self.command("trial", "option.json", "candidate.py", success=success)

    def test_program_survives_restart_and_runs_without_plugin(self):
        initial = self.init()
        self.assertEqual(initial["best"]["value"], 1)
        self.assertEqual(initial["best"]["trace"], "check bounds")
        self.trial("improve", "def score(split): return 5")
        self.trial("regress", "def score(split): return 4")
        state = self.trial("break-check", "def score(split): return 12")
        self.assertEqual(state["best"]["value"], 5)
        self.assertEqual(state["status"], "promoted")
        self.assertEqual([r["status"] for r in state["trials"]], ["keep", "discard", "discard"])
        self.assertIn("closed", self.trial("extra", "def score(split): return 8", False))
        result = self.command("finalize")
        self.assertEqual(result["status"], "promoted")
        winner = self.lab / result["winner"]
        self.assertEqual(winner.read_text(), "def score(split): return 5")
        self.assertEqual((self.root / "baseline.py").read_text(), "def score(split): return 1")
        self.assertEqual(result, self.command("finalize"))
        self.assertIn("closed", self.trial("reuse", "def score(split): return 9", False))
        memory = json.loads(
            subprocess.check_output([sys.executable, "-B", str(DECIDE), "--db", str(self.db), "export", "store"])
        )
        self.assertEqual(len(memory["runs"]), 3)

    def test_holdout_failure_never_exports_or_reopens_training(self):
        self.init()
        self.trial("overfit", 'def score(split): return 9 if split == "train" else 0')
        self.assertEqual(self.command("finalize")["status"], "rejected")
        self.assertFalse((self.lab / "winner.py").exists())
        self.assertIn("closed", self.trial("leak", "def score(split): return 8", False))

    def test_judge_and_best_are_frozen(self):
        self.init()
        self.write("run/judge.py", "raise Exception()")
        self.assertIn("changed", self.trial("change", "def score(split): return 5", False))
        self.write("run/judge.py", JUDGE)
        self.write("run/baseline.py", "def score(split): return 0")
        self.assertIn("changed", self.command("finalize", success=False))

    def test_crash_and_bad_measurement_do_not_promote(self):
        self.init()
        state = self.trial("missing", "raise ValueError('invalid')")
        self.assertEqual(state["trials"][-1]["status"], "inconclusive")
        self.assertEqual(self.command("finalize")["status"], "rejected")
        self.assertFalse((self.lab / "winner.py").exists())

    def test_evolution_ranks_proposals_with_same_protocol_history(self):
        self.init()
        self.trial("method-a", "def score(split): return 0")
        option = json.loads((self.root / "option.json").read_text())
        self.write("options.json", [option, dict(option, id="method-b")])
        ranking = self.command("rank", "options.json")
        self.assertEqual(ranking["recommended"], "method-b")
        self.assertEqual(ranking["ranking"][1]["memory"]["trials"], 1)
        self.assertEqual(len(self.command("status")["trials"]), 1)

    def test_standalone_intercept_program_matches_frozen_holdout(self):
        fixture = PLUGIN / "examples/intercept"
        reply = subprocess.check_output(
            [sys.executable, "-I", "-S", "-B", str(fixture / "judge.py"), str(fixture / "predict.py"), "holdout"]
        )
        result = json.loads(reply)
        self.assertEqual(result["value"], 100)
        self.assertTrue(result["checks"]["inside-corridor"])

    def test_target_automatically_checks_holdout_and_closes(self):
        self.spec["target"] = 5
        self.init()
        result = self.trial("fast", "def score(split): return 5")
        self.assertEqual(result["status"], "promoted")
        self.assertEqual(result["holdout"]["candidate"]["value"], 5)
        self.assertTrue((self.lab / "winner.py").is_file())

    def test_passing_baseline_requires_no_new_code(self):
        self.spec["target"] = 1
        self.assertEqual(self.init()["status"], "baseline_met")
        self.assertFalse(self.db.exists())

    def test_stale_trial_can_be_recovered_after_ledger_commit(self):
        self.init()
        statefile = self.lab / "state.json"
        previous = statefile.read_bytes()
        self.trial("fast", "def score(split): return 5")
        statefile.write_bytes(previous)
        replay = self.trial("fast", "def score(split): return 5")
        self.assertEqual(len(replay["trials"]), 1)
        self.assertEqual(replay["best"]["value"], 5)
