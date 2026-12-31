"""Exercise code evolution through its local CLI, including blind validation."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

PLUGIN = Path(__file__).resolve().parents[1] / "plugins/heuristic"
CLI = PLUGIN / "skills/evolve/scripts/evolve.py"
DECIDE = PLUGIN / "skills/decide/scripts/heuristic.py"
JUDGE = """
import json, sys, runpy
value = runpy.run_path(sys.argv[1])["score"](sys.argv[2])
print(json.dumps({"value":value, "checks":{"bounds":value <= 10}, "trace":"check bounds"}))
"""
PROPOSER = """
import json, sys
data = json.load(sys.stdin)
assert "holdout" not in data and "db" not in data
assert data["best"]["trace"] == "check bounds"
score = data["best"]["value"]
assert data["source"].endswith("return " + str(score))
assert data["remaining"] + len(data["trials"]) == 3
def edit(name, value, success, **options):
    scores = dict(success=success, fit=80, efficiency=70, maintainability=80, safety=90)
    return dict(option=dict(id=name, plan="Try " + name, scores=scores, **options),
                source="def score(split): return " + str(value))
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

    def auto(self, body, success=True):
        self.write("spec.json", self.spec)
        self.write("propose.py", PROPOSER + body)
        return self.command("auto", "spec.json", "baseline.py", "judge.py", "propose.py", success=success)

    def test_automatic_search_reacts_to_feedback_and_checks_the_export(self):
        self.spec["target"] = 6
        result = self.auto("""
last = data["trials"][-1] if data["trials"] else None
delta = 3 if last and last["status"] == "keep" else 2
print(json.dumps([edit("too-risky", 10, 100, blocked="risk"), edit("repeat", score, 99),
                  edit("slow", score + 1, 15), edit("adjust", score + delta, 80)]))
""")
        self.assertEqual([t["value"] for t in result["trials"]], [3, 6])
        self.assertEqual(result["status"], "promoted")
        self.assertEqual(result["holdout"]["candidate"]["file"], "winner.py")
        self.assertEqual(result, self.command("auto"))
        self.assertEqual((self.lab / "winner.py").read_text(), "def score(split): return 6")
        self.write("run/winner.py", "raise RuntimeError()")
        self.assertIn("changed", self.command("auto", success=False))

    def test_automatic_search_uses_past_outcomes_and_stops_on_exhaustion(self):
        self.init()
        self.trial("risky", "def score(split): return 0")
        self.command("finalize")
        self.spec["run"] = "second"
        self.lab = self.root / "another"
        result = self.auto("""
options = [edit("risky", 2, 68), edit("steady", 4, 65)] if not data["trials"] else [edit("same", score, 80)]
print(json.dumps(options))
""")
        self.assertEqual(result["status"], "promoted")
        self.assertEqual([t["strategy"] for t in result["trials"]], ["steady"])

    def test_automatic_runner_resumes_after_proposal_failure_under_original_budget(self):
        body = """
from pathlib import Path
if data["trials"] and not Path("ready").exists():
    print("not valid JSON")
else:
    print(json.dumps([edit("increment", score + 1, 80)]))
"""
        self.assertIn("propos", self.auto(body, success=False).lower())
        self.assertEqual(len(self.command("status")["trials"]), 1)
        self.write("ready", "ok")
        self.write("run/propose.py", "raise RuntimeError()")
        self.assertIn("changed", self.command("auto", success=False))
        self.write("run/propose.py", PROPOSER + body)
        state = self.command("auto")
        self.assertEqual([t["value"] for t in state["trials"]], [2, 3, 4])
        self.assertEqual(state["status"], "promoted")

    def test_automatic_runner_rejects_failure_under_the_exported_name(self):
        self.write(
            "judge.py", JUDGE.replace("print(json", 'if sys.argv[1].endswith("winner.py"): value = 0\nprint(json')
        )
        result = self.auto('print(json.dumps([edit("good", 6, 80)]))')
        self.assertEqual(result["status"], "rejected")
        self.assertFalse((self.lab / "winner.py").exists())
        self.assertEqual(result, self.command("auto"))

    def test_automatic_recovery_keeps_the_trace_after_database_commit(self):
        self.spec["target"] = 3
        self.write("spec.json", self.spec)
        self.write("propose.py", PROPOSER + 'print(json.dumps([edit("advance", score + 1, 80)]))')
        files = [str(self.root / name) for name in ("spec.json", "baseline.py", "judge.py", "propose.py")]
        argv = [str(CLI), "--lab", str(self.lab), "--db", str(self.db), "auto", *files]
        with patch.object(sys, "path", list(sys.path)), patch.dict(sys.modules), patch.object(sys, "argv", argv):
            from plugins.heuristic.skills.evolve.scripts import evolve

            save = evolve.save

            def interrupt(lab, state):
                if state["trials"]:
                    raise InterruptedError
                save(lab, state)

            with patch.object(evolve, "save", interrupt), self.assertRaises(InterruptedError):
                evolve.main()
        state = self.command("auto")
        self.assertEqual([t["value"] for t in state["trials"]], [2, 3])
        self.assertEqual(state["trials"][0]["trace"], "check bounds")
        self.assertEqual(state["status"], "promoted")

    def test_automatic_example_runs_from_baseline_to_standalone_winner(self):
        fixture = PLUGIN / "examples/intercept"
        files = ("spec.json", "baseline.py", "judge.py", "propose.py")
        result = self.command("auto", *(str(fixture / f) for f in files))
        self.assertEqual([t["value"] for t in result["trials"]], [24.75, 75.25, 100])
        self.assertEqual(result["holdout"]["baseline"]["value"], 1.7)
        self.assertEqual(result["holdout"]["candidate"]["value"], 100)
        self.assertEqual((self.lab / "winner.py").read_bytes(), (fixture / "predict.py").read_bytes())

    def test_recheck_requires_matching_baseline_and_respects_current_regressions(self):
        self.write(
            "judge.py",
            JUDGE.replace(
                "print(json",
                """from pathlib import Path
if Path("changed").exists():
    assert sys.argv[2] == "train"
    value = 12
print(json""",
            ),
        )
        self.spec["target"] = 4
        initial = self.auto('print(json.dumps([edit("faster", 4, 80)]))')
        ledger = self.db.read_bytes()
        self.assertTrue(self.command("recheck", "baseline.py")["reusable"])
        self.write("changed", "new environment")
        result = self.command("recheck", "baseline.py")
        self.assertFalse(result["reusable"])
        self.assertEqual(result["candidate"]["value"], 12)
        self.assertEqual(self.command("status"), initial)
        self.assertEqual(self.db.read_bytes(), ledger)
        self.write("baseline.py", "def score(split): return 3")
        self.assertIn("baseline", self.command("recheck", "baseline.py", success=False))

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
