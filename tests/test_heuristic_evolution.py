"""Exercise code evolution through its local CLI, including blind validation."""

import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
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
SHARED_FIXTURES_JUDGE = """
import json, runpy, sys
from pathlib import Path

REGRESSIONS = ((1, 2), (2, 5))

def build(phase):
    rows = list(REGRESSIONS)
    if phase == "train":
        seed = 7
    else:
        seed = 11
    for n in range(2):
        rows.append((seed, n))
    return rows

def measure(score, phase):
    batch = build(phase)
    total = 0
    for row in batch:
        total += score(phase)
    mean = total / float(len(batch))
    return {"value": round(mean, 6), "checks": {"bounds": all(x < y for x, y in REGRESSIONS)}}

Path("ran").touch()
print(json.dumps(measure(runpy.run_path(sys.argv[1])["score"], sys.argv[2])))
"""
REPEATED_JUDGE = """
import json, os, runpy, sys
from pathlib import Path
path, split = Path(sys.argv[1]), sys.argv[2]
index = int(os.environ.get("HEURISTIC_REPEAT_INDEX", "0"))
seed = os.environ.get("HEURISTIC_HOLDOUT_SEED")
if split == "holdout":
    assert json.loads(Path(__file__).with_name("state.json").read_text())["status"] == "sealed"
else:
    assert seed is None
with open("calls", "a") as log:
    print(path.name, split, index, seed, file=log)
value = runpy.run_path(path)["score"](split)[index]
print(json.dumps({"value": value, "checks": {"bounds": value <= 10}, "trace": f"{split}-{index}"}))
"""
COUNTING_JUDGE = JUDGE.replace(
    "value = runpy",
    """from pathlib import Path
if sys.argv[2] == "holdout":
    count = Path(__file__).resolve().parents[1] / "holdout-count"
    count.write_text(count.read_text() + "." if count.exists() else ".")
value = runpy""",
)
SPLIT_JUDGE = """
import json, runpy, sys

def evaluate(score, phase):
    value = score(phase)
    violations = []
    if phase == "train" and len(violations) < 4 and value > 10:
        violations.append(value)
    checks = {"bounds": not violations}
    result = {"value": value, "checks": checks}
    if phase == "train":
        result["trace"] = str(violations)
    return result

print(json.dumps(evaluate(runpy.run_path(sys.argv[1])["score"], sys.argv[2])))
"""
SELECT_CASES_JUDGE = """
import json, runpy, sys

def evaluate(score, split):
    train_cases, holdout_cases = [2, 4], [1, 3]
    cases = holdout_cases
    if split == "train":
        cases = train_cases
    failures = [case for case in cases if score(case) > 10]
    return {"value": min(score(case) for case in cases), "checks": {"bounds": not failures}}

print(json.dumps(evaluate(runpy.run_path(sys.argv[1])["score"], sys.argv[2])))
"""
GENERATED_CASES_JUDGE = """
import json, os, random, runpy, sys

TRAIN = (2, 4)

def reserved_cases(seed):
    return random.Random(seed).sample(range(100, 200), 2)

def evaluate(score, phase):
    cases = TRAIN
    if phase == "holdout":
        cases = reserved_cases(int(os.environ["HEURISTIC_HOLDOUT_SEED"]))
    violations = [case for case in cases if score(case) > 10]
    mean = sum(score(case) for case in cases) / len(cases)
    return {"value": mean, "checks": {"bounds": not violations}}

print(json.dumps(evaluate(runpy.run_path(sys.argv[1])["score"], sys.argv[2])))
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

    def command(self, *args, success=True, env=None):
        result = subprocess.run(
            [sys.executable, "-B", str(CLI), "--lab", str(self.lab), "--db", str(self.db), *args],
            cwd=self.root,
            capture_output=True,
            text=True,
            timeout=10,
            env=env,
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

    def test_auto_rejects_an_invalid_proposal_entry_point_before_freezing(self):
        self.write("spec.json", self.spec)
        self.write("judge.py", "open('cost', 'a').close()\n" + JUDGE)
        args = ("auto", "spec.json", "baseline.py", "judge.py", "propose.py")
        for index, (fragment, expected) in enumerate(
            (
                ("def PrivateSyntax(:\n    pass", "syntax"),
                ("if __name__ == '__main__':\n    print(json.dumps(options(json.load(sys.stdin))))", "import sys"),
                ("request = json.loads(sys.stdin.read())", "import sys"),
            )
        ):
            with self.subTest(index=index):
                self.lab = self.root / f"entry-{index}"
                self.write(
                    "propose.py",
                    "import json\ndef options(data): return []\nopen('PrivateMarker', 'a').close()\n" + fragment,
                )
                message = self.command(*args, success=False)
                self.assertIn(expected, message)
                self.assertNotIn("Private", message)
                for target in (self.lab, self.db, self.root / "cost", self.root / "PrivateMarker"):
                    self.assertFalse(target.exists(), target)
        self.write("propose.py", "import sys, json\njson.load(sys.stdin)\nprint('[]')")
        self.assertEqual(self.command(*args)["trials"], [])
        self.assertTrue((self.root / "cost").is_file())

    def test_auto_respects_bound_or_unused_stdin_in_a_proposer(self):
        for index, code in enumerate(
            (
                "import sys as io\nio.stdin.read()",
                "import sys\nsys.stdin.read()",
                "def parse(sys): return sys.stdin.read()",
                "from sys import stdin\nstdin.read()",
                "sys = __import__('sys')\nsys.stdin.read()",
                "try:\n    sys.stdin.read()\nexcept NameError:\n    pass",
                "if False:\n    sys.stdin.read()",
                "template = 'json.load(sys.stdin)'",
            )
        ):
            with self.subTest(index=index):
                self.spec["run"] = f"bound-{index}"
                self.lab = self.root / self.spec["run"]
                self.write("spec.json", self.spec)
                self.write("propose.py", code + "\nprint('[]')")
                result = self.command("auto", "spec.json", "baseline.py", "judge.py", "propose.py")
                self.assertEqual(result["trials"], [])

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

    def test_persistent_proposal_error_keeps_the_same_lab_available_to_trial(self):
        self.write("judge.py", COUNTING_JUDGE)
        generator = """
if data["trials"]:
    print("PrivateGeneratorLog", file=sys.stderr)
    raise KeyError("PrivateSource")
print(json.dumps([edit("first", 2, 75)]))
"""
        first = self.auto(generator, success=False)
        state = self.command("status")
        ledger = self.db.read_bytes()
        self.assertEqual(state["status"], "active")
        self.assertNotIn("pending", state)
        self.assertEqual([t["value"] for t in state["trials"]], [2])
        for failure in (first, self.command("auto", success=False)):
            self.assertIn("KeyError", failure)
            self.assertIn("2 trials remaining", failure)
            self.assertIn("trial OPTION SOURCE", failure)
            self.assertNotIn("Private", failure)
        self.assertEqual(self.command("status"), state)
        self.assertEqual(self.db.read_bytes(), ledger)
        self.assertFalse((self.root / "holdout-count").exists())
        self.write("run/propose.py", "raise RuntimeError()")
        self.assertIn("changed", self.trial("bypass", "def score(split): return 5", success=False))
        self.write("run/propose.py", PROPOSER + generator)
        self.trial("regress", "def score(split): return 12")
        final = self.trial("recover", "def score(split): return 4")
        self.assertEqual([t["status"] for t in final["trials"]], ["keep", "discard", "keep"])
        self.assertEqual(final["trials"][0], state["trials"][0])
        self.assertEqual(final["status"], "promoted")
        self.assertEqual(final, self.command("auto"))
        self.assertEqual((self.root / "holdout-count").read_text(), "..")
        self.assertEqual((self.lab / "propose.py").read_text(), PROPOSER + generator)

    def test_automatic_recovery_reuses_saved_result_when_record_fails(self):
        self.write(
            "judge.py",
            JUDGE.replace(
                "value = runpy",
                """from pathlib import Path
if Path(sys.argv[1]).name == "trial-2.py":
    with open("measurements", "a") as handle:
        handle.write(".")
value = runpy""",
            ),
        )
        self.auto(
            """
from pathlib import Path
if data["trials"] and not Path("ready").exists():
    sys.exit(1)
print(json.dumps([edit("advance", score + 1, 80)]))
""",
            success=False,
        )
        self.write("ready", "ok")
        with sqlite3.connect(self.db) as db:
            db.execute("CREATE TRIGGER fail_insert BEFORE INSERT ON trials BEGIN SELECT RAISE(ABORT, 'offline'); END")
        self.assertIn("offline", self.command("auto", success=False))
        self.assertEqual((self.root / "measurements").read_text(), ".")
        with db:
            db.execute("DROP TRIGGER fail_insert")
        db.close()
        state = self.command("auto")
        self.assertEqual([trial["value"] for trial in state["trials"]], [2, 3, 4])
        self.assertEqual((self.root / "measurements").read_text(), ".")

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

    def test_input_preflight_rejects_a_transformed_reserved_case_before_measurement(self):
        self.write("spec.json", self.spec)
        judge = """
import json, os, sys
from pathlib import Path
train = [(1, 2, 2)]
holdout = [(0, 0, 1, 2, 2, 3) * 3]

def heuristic_validate_inputs():
    assert "HEURISTIC_HOLDOUT_SEED" not in os.environ
    assert "HEURISTIC_REPEAT_INDEX" not in os.environ
    assert len(sys.argv) == 1
    assert not Path("baseline.py").exists()
    with open(AUDIT, "a") as audit:
        audit.write("inputs\\n")
    return all(tuple(sorted(row)) == row for row in train + holdout)

if __name__ == "__main__":
    with open(AUDIT, "a") as audit:
        audit.write(sys.argv[2] + "\\n")
    print(json.dumps({"value": 1, "checks": {"bounds": True}}))
"""
        log = self.root / "calls"
        judge = judge.replace("AUDIT", repr(str(log)))
        self.write("judge.py", judge)
        self.write("propose.py", PROPOSER + 'print(json.dumps([edit("improve", 3, 80)]))')
        env = {**os.environ, "HEURISTIC_HOLDOUT_SEED": "hidden", "HEURISTIC_REPEAT_INDEX": "3"}
        error = self.command("auto", "spec.json", "baseline.py", "judge.py", "propose.py", success=False, env=env)
        self.assertIn("heuristic_validate_inputs", error)
        self.assertEqual(log.read_text(), "inputs\n")
        self.assertFalse(self.lab.exists())
        self.assertFalse(self.db.exists())
        self.write("judge.py", judge.replace("(0, 0, 1, 2, 2, 3) * 3", "(0, 0, 1, 2, 2, 3)"))
        state = self.init()
        self.assertIs(state["inputs_validated"], True)
        self.assertEqual(state["trials"], [])
        self.assertEqual(self.command("status"), state)
        self.assertEqual(log.read_text(), "inputs\ninputs\ntrain\n")

    def test_input_preflight_requires_explicit_success_without_disclosing_diagnostics(self):
        self.write("spec.json", self.spec)
        for body in (
            "return 1",
            "return None",
            "raise ValueError('reserved_case_detail')",
            "raise SystemExit(0)",
            "print(True); raise SystemExit(0)",
            "print(); return True",
            "print('reserved_case_detail'); return True",
        ):
            with self.subTest(body=body):
                self.write(
                    "judge.py", f"def heuristic_validate_inputs(): {body}\nif __name__ == '__main__':\n    print(1)\n"
                )
                error = self.command("init", "spec.json", "baseline.py", "judge.py", success=False)
                self.assertIn("heuristic_validate_inputs", error)
                self.assertNotIn("reserved_case_detail", error)
                self.assertFalse(self.lab.exists())
        self.write("judge.py", JUDGE)
        self.assertNotIn("inputs_validated", self.init())

    def test_failed_baseline_can_be_retried_in_the_assigned_lab(self):
        self.write("spec.json", self.spec)
        self.write("propose.py", PROPOSER + 'print(json.dumps([edit("improve", 3, 80)]))')
        self.write("judge.py", 'from pathlib import Path\nassert Path("ready").exists()\n' + JUDGE)
        session = "test-setup-retry"
        test_home = self.root / "user"
        active = test_home / ".heuristic/active"
        active.mkdir(parents=True)
        marker = active / (hashlib.sha256(session.encode()).hexdigest() + ".json")
        assigned = self.lab
        marker.write_text(json.dumps({"lab": hashlib.sha256(str(assigned.resolve()).encode()).hexdigest()}))
        env = {**os.environ, "HOME": str(test_home), "CODEX_THREAD_ID": session}
        files = ("spec.json", "baseline.py", "judge.py", "propose.py")

        self.assertIn("baseline", self.command("auto", *files, success=False, env=env))
        self.assertFalse(assigned.exists())
        self.write("ready", "")
        self.lab = self.root / "elsewhere"
        self.assertIn("assigned lab", self.command("auto", *files, success=False, env=env))
        self.assertFalse(self.lab.exists())
        self.lab = assigned
        self.assertEqual(self.command("auto", *files, env=env)["status"], "promoted")
        self.assertEqual(self.command("status", env=env)["trials"][0]["value"], 3)

    def test_interactive_setup_can_retry_after_missing_project_fixture(self):
        self.write(
            "judge.py",
            "from pathlib import Path\nimport sys\n"
            "assert Path(sys.argv[1]).parent == Path(__file__).parent\n"
            'assert (Path(__file__).resolve().parent.parent / "fixture").is_file()\n' + JUDGE,
        )
        args = ("init", "spec.json", "baseline.py", "judge.py")
        self.write("spec.json", self.spec)
        self.assertIn("baseline", self.command(*args, success=False))
        self.assertFalse(self.lab.exists())
        self.assertEqual(list(self.root.glob(".heuristic-setup-*")), [])
        self.write("fixture", "available")
        self.assertEqual(self.command(*args)["baseline"]["value"], 1)
        self.assertEqual((self.lab / ".gitignore").read_text(), "*\n")

    def test_initialization_preserves_an_existing_directory(self):
        self.lab.mkdir()
        self.write("run/notes.txt", "unrelated")
        self.write("run/judge.py", "user file")
        self.write("spec.json", self.spec)
        for command in ("init", "auto"):
            with self.subTest(command=command):
                args = ("spec.json", "baseline.py", "judge.py")
                if command == "auto":
                    self.write("propose.py", 'print("[]")')
                    args += ("propose.py",)
                self.command(command, *args, success=False)
                self.assertEqual(sorted(p.name for p in self.lab.iterdir()), ["judge.py", "notes.txt"])
                self.assertEqual((self.lab / "judge.py").read_text(), "user file")

    def test_separate_lab_cannot_replay_another_labs_completed_trial(self):
        self.spec["target"] = 5
        proposal = 'print(json.dumps([edit("improve", 5, 80)]))'
        original = self.auto(proposal)
        ledger = self.db.read_bytes()
        self.lab = self.root / "second"
        self.assertIn("Run ID already used", self.auto(proposal, success=False))
        self.assertIn("Run ID already used", self.command("auto", success=False))
        self.assertEqual(self.command("status")["trials"], [])
        self.assertFalse((self.lab / "winner.py").exists())
        self.assertEqual(ledger, self.db.read_bytes())
        self.lab = self.root / "run"
        self.assertEqual(original, self.command("auto"))

    def test_separate_lab_cannot_take_over_an_active_ledger_trial(self):
        self.write(
            "judge.py",
            JUDGE.replace(
                "value = runpy",
                """from pathlib import Path
if Path(sys.argv[1]).name == "trial-1.py":
    with open("measurements", "a") as handle:
        handle.write(".")
value = runpy""",
            ),
        )
        self.spec["run"] = "seed"
        self.init()
        self.trial("seed", "def score(split): return 2")
        (self.root / "measurements").unlink()
        original = self.lab = self.root / "original"
        self.spec["run"] = "experiment"
        self.init()
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("CREATE TRIGGER fail_insert BEFORE INSERT ON trials BEGIN SELECT RAISE(ABORT, 'offline'); END")
            self.assertIn("offline", self.trial("first", "def score(split): return 2", success=False))
            db.execute("DROP TRIGGER fail_insert")
        ledger = self.db.read_bytes()

        self.lab = self.root / "second"
        self.init()
        for _ in range(2):
            self.assertIn("Run ID already used", self.trial("first", "def score(split): return 2", success=False))
        self.assertEqual(self.command("status")["trials"], [])
        self.assertEqual(self.db.read_bytes(), ledger)
        active = self.memory("resume", {"space": "store", "run": "experiment.1"})
        self.assertEqual(active["state"]["status"], "active")
        self.lab = original
        self.assertEqual(self.trial("first", "def score(split): return 2")["best"]["value"], 2)
        self.assertEqual((self.root / "measurements").read_text(), ".")

    def test_manual_retry_after_record_failure_reuses_the_saved_measurement(self):
        self.spec["max_trials"] = 2
        self.write(
            "judge.py",
            JUDGE.replace(
                "value = runpy",
                """from pathlib import Path
if sys.argv[2] == "train" and Path(sys.argv[1]).name.startswith("trial-"):
    with open("measurements", "a") as handle:
        print(Path(sys.argv[1]).name, file=handle)
value = runpy""",
            ),
        )
        self.init()
        self.trial("first", "def score(split): return 2")
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("CREATE TRIGGER fail_insert BEFORE INSERT ON trials BEGIN SELECT RAISE(ABORT, 'offline'); END")
            self.assertIn("offline", self.trial("second", "def score(split): return 3", success=False))
            self.assertIn("same option and candidate", self.trial("other", "def score(split): return 3", success=False))
            db.execute("DROP TRIGGER fail_insert")
        state = self.trial("second", "def score(split): return 3")
        self.assertEqual([t["value"] for t in state["trials"]], [2, 3])
        self.assertEqual((self.root / "measurements").read_text().splitlines(), ["trial-1.py", "trial-2.py"])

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

    def repeated_setup(self, **settings):
        self.spec.update(repeats=3, max_trials=7)
        self.spec.update(settings)
        self.write("judge.py", REPEATED_JUDGE)
        self.write("baseline.py", "def score(split): return [1.1, 0.9, 1]")

    def test_independent_noise_does_not_pair_unrelated_reading_positions(self):
        # Only the order of the same three independent timings changes.
        for label, train in (("early", [1.09, 1.35, 1.38]), ("late", [1.38, 1.09, 1.35])):
            with self.subTest(order=label):
                self.repeated_setup(sampling="independent", max_trials=3, run=label, min_gain=0.15)
                self.lab = self.root / label
                self.init()
                result = self.trial(
                    "fast", f"def score(split): return {train} if split == 'train' else [1.27, 1.23, 1.36]"
                )
                self.assertEqual(result["status"], "promoted")
                self.assertEqual(result["budget"]["charged"], 3)
                self.assertEqual(result["best"]["value"], 1.35)
                self.assertNotIn("samples", json.dumps(result["holdout"]))
                self.assertNotIn("trace", json.dumps(result["holdout"]))
                saved = self.db.read_bytes()
                self.assertTrue(self.command("recheck", "baseline.py")["reusable"])
                self.assertEqual(self.db.read_bytes(), saved)
                self.assertEqual(self.command("status"), result)
        self.assertEqual(len((self.root / "calls").read_text().splitlines()), 36)

    def test_independent_noise_rejects_lucky_tail_and_noisy_reserved_candidate(self):
        self.repeated_setup(sampling="independent", max_trials=6)
        self.write("baseline.py", "def score(split): return [1, 1, 1]")
        self.init()
        first = self.trial("lucky", "def score(split): return [1.001, 1.002, 4]")
        self.assertEqual(first["trials"][0]["status"], "discard")
        final = self.trial(
            "weak", "def score(split): return [1.3, 1.4, 1.35] if split == 'train' else [1.001, 1.002, 4]"
        )
        self.assertEqual(final["trials"][-1]["status"], "keep")
        self.assertEqual(final["status"], "rejected")
        self.assertFalse((self.lab / "winner.py").exists())
        self.assertEqual(len((self.root / "calls").read_text().splitlines()), 15)

    def test_independent_noise_respects_user_floor_and_every_check_in_both_directions(self):
        for direction, sign in (("max", 1), ("min", -1)):
            with self.subTest(direction=direction):
                self.repeated_setup(
                    sampling="independent", direction=direction, min_gain=0.25, max_trials=9, run=direction
                )
                self.lab = self.root / direction
                self.write("baseline.py", "def score(split): return [1, 1, 1]")
                self.init()
                below = self.trial("too-small", f"def score(split): return [1+{sign}*0.249]*3")
                self.assertEqual(below["trials"][0]["reasons"], ["below_min_gain"])
                failed = self.trial("bad", f"def score(split): return [1+{sign}, 11, 1+{sign}]")
                self.assertIn("failed:bounds", failed["trials"][-1]["reasons"])
                final = self.trial("exact", f"def score(split): return [1+{sign}*0.25]*3")
                self.assertEqual(final["status"], "promoted")
                self.assertEqual(final["holdout"]["effective_min_gain"], 0.25)

    def test_independent_noise_cannot_borrow_training_strength_on_reversal_or_recheck(self):
        self.repeated_setup(sampling="independent", max_trials=3, min_gain=0.2)
        self.write("baseline.py", "def score(split): return [1, 1, 1]")
        self.init()
        body = "from pathlib import Path\ndef score(split): return [1.19]*3 if Path('slow').exists() else [2]*3"
        first = self.trial("fast", body)
        self.assertEqual(first["status"], "promoted")
        before = self.db.read_bytes()
        self.write("slow", "")
        self.assertFalse(self.command("recheck", "baseline.py")["reusable"])
        self.assertEqual(before, self.db.read_bytes())
        self.assertEqual(first, self.command("status"))
        self.spec["run"] = "shift"
        self.lab = self.root / "shift"
        self.init()
        rejected = self.trial("shift", "def score(split): return [1.19]*3 if split == 'holdout' else [2]*3")
        self.assertEqual(rejected["status"], "rejected")
        self.assertIn("below_min_gain", rejected["holdout"]["reasons"])

    def test_sampling_choice_must_match_the_checkpoint_on_resume(self):
        for label, replacement in (("paired", "median-independent-v1"), ("independent", "median-paired-v3")):
            with self.subTest(sampling=label):
                self.repeated_setup(sampling=label, run=label)
                self.lab = self.root / label
                state = self.init()
                for rule in (replacement, None):
                    if rule:
                        state["measurement_rule"] = rule
                    else:
                        del state["measurement_rule"]
                    self.write(f"{label}/state.json", state)
                    self.assertIn("sampling", self.command("finalize", success=False))
        self.assertEqual(len((self.root / "calls").read_text().splitlines()), 6)

    def test_independent_noise_keeps_a_reproducible_subrange_gain_with_an_unmatched_reversal(self):
        self.repeated_setup(sampling="independent", max_trials=3)
        self.init()
        state = self.trial("faster", "def score(split): return [1.08, 1.16, 1.30]")
        self.assertEqual(state["status"], "promoted")
        row = state["trials"][0]
        self.assertLess(row["value"] - state["baseline"]["value"], 0.2)
        self.assertLess(row["samples"][0], state["baseline"]["samples"][0])
        self.assertEqual(row["support"]["mean_gain"], 0.18)
        self.assertEqual(state["holdout"]["support"]["combined_gain"], 0.18)
        with closing(sqlite3.connect(self.db)) as db:
            event = json.loads(db.execute("SELECT observation FROM trials").fetchone()[0])
        self.assertEqual(event["support"], row["support"])
        self.assertNotIn("combined_gain", json.dumps(event))
        self.assertNotIn("samples", json.dumps(event))

    def test_independent_noise_does_not_reward_a_quiet_candidate_against_a_shifting_reference(self):
        self.repeated_setup(sampling="independent", max_trials=3)
        self.write("baseline.py", "def score(split): return [0.8, 1.1, 1.1] if split == 'train' else [0.9, 1, 1.1]")
        self.init()
        state = self.trial("quiet", "def score(split): return [1.2, 1.25, 1.3]")
        self.assertEqual(state["trials"][0]["status"], "keep")
        self.assertEqual(state["status"], "rejected")
        self.assertEqual(state["holdout"]["reasons"], ["uncertain_gain"])
        self.assertGreater(state["holdout"]["support"]["combined_floor"], 0.25)
        self.assertFalse((self.lab / "winner.py").exists())

    def test_independent_noise_requires_a_margin_even_when_the_candidate_is_only_slightly_quieter(self):
        self.repeated_setup(sampling="independent", max_trials=3)
        self.write("baseline.py", "def score(split): return [0.85, 1, 1.15] if split == 'train' else [0.98, 1, 1.02]")
        self.init()
        state = self.trial("near", "def score(split): return [1.11, 1.235, 1.36]")
        self.assertEqual(state["trials"][0]["status"], "keep")
        self.assertEqual(state["status"], "rejected")
        self.assertEqual(state["holdout"]["reasons"], ["uncertain_gain"])
        self.assertGreater(state["holdout"]["support"]["combined_floor"], 0.235)
        self.assertFalse((self.lab / "winner.py").exists())

    def test_independent_noise_checks_both_ends_of_a_lopsided_candidate(self):
        for direction, readings in (("max", [0.95, 1.45, 1.45]), ("min", [1.05, 0.55, 0.55])):
            with self.subTest(direction=direction):
                self.repeated_setup(sampling="independent", max_trials=3, run=direction, direction=direction)
                self.write("baseline.py", "def score(split): return [1]*3")
                self.lab = self.root / direction
                self.init()
                state = self.trial("tilted", f"def score(split): return {readings}")
                self.assertEqual(state["trials"][0]["status"], "keep")
                self.assertEqual(state["status"], "rejected")
                self.assertEqual(state["holdout"]["reasons"], ["uncertain_gain"])
                support = state["holdout"]["support"]
                self.assertGreater(support["combined_floor"], support["combined_gain"])
                self.assertFalse((self.lab / "winner.py").exists())

    def test_independent_noise_keeps_a_balanced_shift_below_the_previous_range_cutoff(self):
        self.repeated_setup(sampling="independent", max_trials=3)
        self.write("baseline.py", "def score(split): return [1.09, 1, 0.91] if split == 'train' else [0.95, 1, 1.05]")
        self.init()
        state = self.trial("balanced", "def score(split): return [1.01, 1.18, 1.35]")
        self.assertLess(state["trials"][0]["samples"][0], state["baseline"]["samples"][0])
        self.assertEqual(state["status"], "promoted")
        self.assertTrue(self.command("recheck", "baseline.py")["reusable"])

    def test_independent_noise_recheck_applies_the_frozen_reference_guard(self):
        body = "def score(split): return [1.25, 1.27, 1.29]"
        reference = (
            "from pathlib import Path\ndef score(split): return [0.85, 1, 1.15] if Path('changed').exists() else [1]*3"
        )
        for label in ("previous", "fresh"):
            with self.subTest(policy=label):
                self.repeated_setup(sampling="independent", max_trials=3, run=label)
                self.lab = self.root / label
                self.write("baseline.py", reference)
                state = self.init()
                if label == "previous":
                    state["measurement_rule"] = "median-independent-v1"
                    self.write("previous/state.json", state)
                result = self.trial("tight", body)
                self.assertEqual(result["status"], "promoted")
                before = self.db.read_bytes()
                self.write("changed", "")
                self.assertEqual(self.command("recheck", "baseline.py")["reusable"], label == "previous")
                self.assertEqual(self.db.read_bytes(), before)
                self.assertEqual(self.command("status"), result)
                (self.root / "changed").unlink()

    def test_independent_noise_exact_confirmation_at_a_recurring_range_boundary(self):
        self.repeated_setup(sampling="independent", max_trials=3)
        self.write("baseline.py", "def score(split): return [0, 0, 1.4] if split == 'train' else [0.6]*3")
        self.init()
        # The mean gain and the endpoint-adjusted threshold are both 17/15.
        state = self.trial("exact", "def score(split): return [1.4, 1.5, 2.1]")
        self.assertEqual(state["status"], "promoted")
        support = state["holdout"]["support"]
        self.assertEqual(support["combined_gain"], 17 / 15)
        self.assertEqual(support["combined_floor"], 17 / 15)

    def test_independent_noise_near_the_requested_gain_needs_precise_confirmation(self):
        for direction, sign in (("max", 1), ("min", -1)):
            with self.subTest(direction=direction):
                self.repeated_setup(
                    sampling="independent", max_trials=3, min_gain=0.5, run=direction, direction=direction
                )
                self.write("baseline.py", "def score(split): return [1]*3")
                self.lab = self.root / direction
                self.init()
                values = [1.06, 1.50, 1.94] if sign == 1 else [0.94, 0.50, 0.06]
                code = f"def score(split): return {values}"
                state = self.trial("noisy", code)
                self.assertEqual(state["trials"][0]["status"], "keep")
                self.assertEqual(state["status"], "rejected")
                self.assertEqual(state["holdout"]["reasons"], ["uncertain_gain"])
                self.assertGreater(state["holdout"]["support"]["mean_floor"], 0.5)
                self.assertEqual(state["budget"]["charged"], 3)
                self.assertFalse((self.lab / "winner.py").exists())

    def test_independent_confirmation_balances_quiet_and_unequal_spreads(self):
        # All cases clear both individual mean and median checks.
        for run, values, expected in (
            ("quiet", [1.165, 1.315, 1.465], "promoted"),
            ("shifted", [1.165, 1.315, 1.465], "promoted"),
            ("similar", [1.14, 1.33, 1.52], "rejected"),
            ("wide", [1.06, 1.71, 2.36], "rejected"),
        ):
            with self.subTest(run=run):
                self.repeated_setup(sampling="independent", max_trials=3, run=run)
                self.lab = self.root / run
                self.write("baseline.py", "def score(split): return [0.8,1,1.2] if split == 'train' else [0.9,1,1.1]")
                if run == "shifted":
                    self.write(
                        "baseline.py",
                        "def score(split): return [0.8,1.05,1.05] if split == 'train' else [0.95,0.95,1.2]",
                    )
                self.init()
                state = self.trial("shift", f"def score(split): return {values}")
                self.assertEqual(state["trials"][0]["status"], "keep")
                self.assertEqual(state["status"], expected)
                self.assertEqual(state["budget"]["charged"], 3)
                if expected == "promoted":
                    # Recheck uses training data. The original training batch has
                    # too much reference noise for the fresh three-error check.
                    replay = self.command("recheck", "baseline.py")
                    self.assertEqual(replay["reusable"], run == "shifted")
                    if run == "quiet":
                        self.assertGreater(replay["support"]["mean_floor"], replay["support"]["mean_gain"])
                else:
                    self.assertEqual(state["holdout"]["reasons"], ["uncertain_gain"])
                    self.assertFalse((self.lab / "winner.py").exists())

    def test_independent_confirmation_limits_credit_from_a_much_smaller_range(self):
        # The old combined floors were 0.366... and 0.33 respectively.
        for name, baseline, readings in (
            ("quiet", [0.8, 1, 1.2], [1.32, 1.37, 1.42]),
            ("wide", [0.9, 1, 1.1], [1.635, 1.035, 1.335]),
        ):
            for direction in ("max", "min"):
                with self.subTest(name=name, direction=direction):
                    label = f"{name}-{direction}"
                    self.lab = self.root / label
                    self.repeated_setup(sampling="independent", run=label, max_trials=3, direction=direction)
                    self.write("baseline.py", f"def score(split): return {baseline}")
                    self.init()
                    samples = readings if direction == "max" else [round(2 - x, 3) for x in reversed(readings)]
                    state = self.trial("borderline", f"def score(split): return {samples}")
                    self.assertEqual(state["trials"][0]["status"], "keep")
                    self.assertEqual(state["budget"]["charged"], 3)
                    self.assertEqual(state["status"], "rejected")
                    self.assertEqual(state["holdout"]["reasons"], ["uncertain_gain"])
                    support = state["holdout"]["support"]
                    self.assertGreater(support["combined_floor"], support["combined_gain"])
                    self.assertNotIn("samples", json.dumps(state["holdout"]))
                    self.assertFalse((self.lab / "winner.py").exists())
                    self.assertEqual(self.command("finalize"), state)
        self.assertEqual(len((self.root / "calls").read_text().splitlines()), 4 * 12)

    def test_independent_confirmation_distinguishes_drift_from_repeatable_spread(self):
        # Same pooled endpoints and mean. A shift between batches is not repeatable variation.
        for label, train, fresh, expected in (
            ("stable", [1.45, 1.33, 1.21], [1.21, 1.45, 1.33], "promoted"),
            ("shift", [1.21, 1.27, 1.33], [1.33, 1.39, 1.45], "rejected"),
        ):
            with self.subTest(label=label):
                self.lab = self.root / label
                self.repeated_setup(sampling="independent", max_trials=3, run=label)
                self.write(
                    "baseline.py", "def score(split): return [0.8, 1, 1.2] if split == 'train' else [0.9, 1, 1.1]"
                )
                self.init()
                state = self.trial("shift", f"def score(split): return {train} if split == 'train' else {fresh}")
                self.assertEqual(state["trials"][0]["status"], "keep")
                self.assertEqual(state["holdout"]["support"]["combined_gain"], 0.33)
                self.assertEqual(state["status"], expected)

    def test_independent_clear_gain_and_recheck_use_the_frozen_range_credit(self):
        # A changed fresh batch can remove support for the same provisional winner.
        code = (
            "from pathlib import Path\ndef score(split):\n"
            "    if split == 'holdout' or Path('replay').exists():\n"
            "        return [1.50, 1.55, 1.60]\n"
            "    return [1.32, 1.37, 1.42]\n"
        )
        self.repeated_setup(sampling="independent", max_trials=3)
        self.write("baseline.py", "def score(split): return [0.8, 1, 1.2]")
        self.init()
        state = self.trial("quick", code)
        self.assertEqual(state["status"], "promoted")
        saved = self.db.read_bytes()
        self.write("replay", "")
        self.assertTrue(self.command("recheck", "baseline.py")["reusable"])
        (self.root / "replay").unlink()
        self.assertFalse(self.command("recheck", "baseline.py")["reusable"])
        self.assertEqual(self.command("status"), state)
        self.assertEqual(self.db.read_bytes(), saved)
        self.assertEqual((self.root / "calls").read_text().count(" holdout "), 6)

    def test_independent_three_reading_history_and_recheck_keep_the_prior_rule(self):
        self.repeated_setup(sampling="independent", max_trials=3)
        self.write("baseline.py", "def score(split): return [0.9, 1, 1.1]")
        old = self.init()
        old["measurement_rule"] = "median-independent-v5"
        self.write("run/state.json", old)
        state = self.trial("wide", "def score(split): return [1.035, 1.335, 1.635]")
        self.assertEqual(state["status"], "promoted")
        self.assertEqual(state["holdout"]["support"]["combined_floor"], 0.33)
        saved = self.db.read_bytes()
        self.assertTrue(self.command("recheck", "baseline.py")["reusable"])
        self.assertEqual(self.db.read_bytes(), saved)
        self.write("options.json", [json.loads((self.root / "option.json").read_text())])
        self.lab = self.root / "fresh"
        self.spec.update(run="fresh")
        fresh = self.init()
        self.assertNotEqual(fresh["measurement_rule"], old["measurement_rule"])
        self.assertEqual(self.command("rank", "options.json")["ranking"][0]["memory"]["trials"], 0)

    def test_longer_independent_measurements_check_the_unfavorable_tail(self):
        for direction in ("min", "max"):
            for case, before, after, expected in (
                ("modest", [0.9, 0.95, 1, 1.05, 1.1], [1.44, 1.34, 1.24, 1.14, 1.04], "promoted"),
                ("outlier", [1] * 5, [0.96, 1.4, 1.4, 1.4, 1.4], "rejected"),
                ("boundary", [1] * 5, [1.04, 1.36, 1.36, 1.36, 1.36], "promoted"),
            ):
                with self.subTest(direction=direction, case=case):
                    run = direction + case
                    self.repeated_setup(sampling="independent", repeats=5, max_trials=5, run=run, direction=direction)
                    self.lab = self.root / run
                    if direction == "min":
                        before, after = ([round(2 - v, 4) for v in group] for group in (before, after))
                    self.write("baseline.py", f"def score(split): return {before}")
                    self.init()
                    state = self.trial("shift", f"def score(split): return {after}")
                    self.assertEqual(state["trials"][0]["status"], "keep")
                    self.assertEqual(state["status"], expected)
                    self.assertEqual(state["budget"]["charged"], 5)
                    passed = expected == "promoted"
                    self.assertIs(state["holdout"]["support"]["tail_passed"], passed)
                    self.assertNotIn("samples", json.dumps(state["holdout"]))
                    if passed:
                        self.assertTrue(self.command("recheck", "baseline.py")["reusable"])
                    else:
                        self.assertEqual(state["holdout"]["reasons"], ["uncertain_gain"])

    def test_fresh_candidate_spread_cannot_hide_behind_a_quiet_training_batch(self):
        for direction in ("max", "min"):
            with self.subTest(direction=direction):
                self.repeated_setup(sampling="independent", repeats=5, max_trials=5, direction=direction, run=direction)
                self.lab = self.root / direction
                self.write("baseline.py", "def score(split): return [0.8, 0.9, 1.0, 1.1, 1.2]")
                self.init()
                train = [1.25, 1.35, 1.45, 1.55, 1.65]
                fresh = [0.99, 1.17, 1.35, 1.53, 1.71]
                if direction == "min":
                    train, fresh = ([round(2 - v, 3) for v in data] for data in (train, fresh))
                code = f"def score(split): return {train} if split == 'train' else {fresh}"
                state = self.trial("unstable", code)
                self.assertEqual(state["trials"][0]["status"], "keep")
                self.assertEqual(state["status"], "rejected")
                support = state["holdout"]["support"]
                self.assertGreater(support["mean_floor"], support["mean_gain"])
                self.assertTrue(support["tail_passed"])
                self.assertFalse((self.lab / "winner.py").exists())

    def test_preceding_independent_rules_remain_frozen_on_recheck(self):
        for n, version, readings in (
            (3, "median-independent-v4", [1.04, 1.22, 1.4]),
            (5, "median-independent-v3", [0.96, 1.4, 1.4, 1.4, 1.4]),
        ):
            with self.subTest(version=version):
                self.repeated_setup(sampling="independent", repeats=n, max_trials=n, run=version)
                self.lab = self.root / version
                self.write("baseline.py", f"def score(split): return {[1] * n}")
                state = self.init()
                self.assertNotEqual(state["measurement_rule"], version)
                state["measurement_rule"] = version
                self.write(f"{version}/state.json", state)
                verified = self.trial("fast", f"def score(split): return {readings}")
                self.assertEqual(verified["status"], "promoted")
                before = self.db.read_bytes()
                self.assertTrue(self.command("recheck", "baseline.py")["reusable"])
                self.assertEqual(self.db.read_bytes(), before)

    def test_independent_noise_larger_batches_still_need_a_clear_shift(self):
        for count in (5, 7, 11):
            with self.subTest(repeats=count):
                self.repeated_setup(sampling="independent", repeats=count, max_trials=count)
                # Distinct symmetric readings on a common scale. The shifted
                # medians improve but the two distributions overlap heavily.
                values = [round(0.8 + 0.4 * i / (count - 1), 5) for i in range(count)]
                self.write("baseline.py", f"def score(split): return {values}")
                for gain, status in ((0.25, "rejected"), (0.5, "promoted")):
                    self.spec["run"] = f"batch-{count}-{status}"
                    self.lab = self.root / self.spec["run"]
                    self.init()
                    candidate = [round(x + gain, 5) for x in reversed(values)]
                    state = self.trial("shift", f"def score(split): return {candidate}")
                    self.assertEqual(state["budget"]["charged"], count)
                    self.assertEqual(state["trials"][0]["status"], "keep")
                    self.assertEqual(state["status"], status)
                    self.assertEqual((self.lab / "winner.py").exists(), status == "promoted")
                    if status == "rejected":
                        self.assertEqual(state["holdout"]["reasons"], ["uncertain_gain"])
                    else:
                        self.assertTrue(self.command("recheck", "baseline.py")["reusable"])
        self.assertEqual(len((self.root / "calls").read_text().splitlines()), 10 * (5 + 7 + 11))

    def test_independent_noise_previous_batch_rechecks_with_its_original_rule_and_history(self):
        self.repeated_setup(sampling="independent", repeats=5, max_trials=5)
        self.write("baseline.py", "def score(split): return [0.8, 0.9, 1.0, 1.1, 1.2]")
        old = self.init()
        old["measurement_rule"] = "median-independent-v1"
        self.write("run/state.json", old)
        code = "def score(split): return [1.45, 1.35, 1.25, 1.15, 1.05]"
        first = self.trial("shift", code)
        self.assertEqual(first["status"], "promoted")
        self.assertTrue(self.command("recheck", "baseline.py")["reusable"])
        self.assertEqual(first, self.command("status"))
        self.write("options.json", [json.loads((self.root / "option.json").read_text())])
        self.spec["run"] = "another"
        self.lab = self.root / "another"
        self.init()
        self.assertEqual(self.command("rank", "options.json")["ranking"][0]["memory"]["trials"], 0)
        now = self.trial("shift", code)
        self.assertEqual(now["status"], "rejected")
        self.assertGreater(now["holdout"]["support"]["combined_floor"], 0.25)

    def test_independent_noise_recheck_does_not_publish_or_reopen_a_larger_batch(self):
        self.repeated_setup(sampling="independent", repeats=5, max_trials=5)
        self.write("baseline.py", "def score(split): return [0.8, 0.9, 1.0, 1.1, 1.2]")
        self.init()
        code = (
            "from pathlib import Path\ndef score(split): "
            "return [1.25, 1.35, 1.45, 1.55, 1.65] if not Path('wide').exists() "
            "else [0.99, 1.17, 1.35, 1.53, 1.71]"
        )
        initial = self.trial("sensitive", code)
        self.assertEqual(initial["status"], "promoted")
        self.assertTrue(self.command("recheck", "baseline.py")["reusable"])
        saved = self.db.read_bytes()
        self.write("wide", "")
        self.assertFalse(self.command("recheck", "baseline.py")["reusable"])
        self.assertEqual(initial, self.command("status"))
        self.assertEqual(self.db.read_bytes(), saved)
        self.assertEqual((self.root / "calls").read_text().count(" holdout "), 10)

    def test_independent_noise_exact_minimum_with_nonterminating_means(self):
        # Subtracting independently rounded means can lose the last digit across 10.
        self.repeated_setup(sampling="independent", max_trials=3, min_gain=0.4)
        self.write("judge.py", REPEATED_JUDGE.replace("value <= 10", "value <= 11"))
        self.write("baseline.py", "def score(split): return [9.65, 9.72, 9.74]")
        self.init()
        state = self.trial("exact", "def score(split): return [10.05, 10.12, 10.14]")
        self.assertEqual(state["status"], "promoted")
        self.assertEqual(state["holdout"]["support"]["combined_gain"], 0.4)
        self.assertTrue(self.command("recheck", "baseline.py")["reusable"])

    def test_independent_noise_drift_cannot_be_masked_by_two_quiet_batches(self):
        self.repeated_setup(sampling="independent", max_trials=3)
        self.write("baseline.py", "def score(split): return [1 if split == 'train' else 6]*3")
        self.init()
        result = self.trial("shift", "def score(split): return [1.1 if split == 'train' else 6.1]*3")
        self.assertEqual(result["trials"][0]["status"], "keep")
        self.assertEqual(result["status"], "rejected")
        self.assertEqual(result["holdout"]["reasons"], ["uncertain_gain"])
        support = result["holdout"]["support"]
        self.assertGreater(support["combined_floor"], support["combined_gain"])

    def test_independent_noise_requires_more_evidence_after_selection_and_on_recheck(self):
        for label, budget in (("single", 3), ("selected", 6)):
            with self.subTest(phase=label):
                self.repeated_setup(sampling="independent", max_trials=budget, run=label)
                self.lab = self.root / label
                self.init()
                if budget == 6:
                    self.trial("slower", "def score(split): return [0]*3")
                # The gain clears the single-attempt guard but not the selection adjustment.
                state = self.trial("narrow", "def score(split): return [1.035, 1.215, 1.425]")
                self.assertEqual(state["trials"][-1]["status"], "keep")
                self.assertEqual(state["status"], "promoted" if budget == 3 else "rejected")
                if budget == 3:
                    self.assertTrue(self.command("recheck", "baseline.py")["reusable"])

    def test_paired_selection_will_not_reuse_an_export_with_a_new_marginal_pair(self):
        self.repeated_setup(max_trials=6)
        self.init()
        self.trial("slow", "def score(split): return [0]*3")
        body = (
            "from pathlib import Path\ndef score(split): "
            "return [1.101, 1.21, 1.22] if Path('changed').exists() else [1.35, 1.15, 1.25]"
        )
        self.assertEqual(self.trial("fast", body)["status"], "promoted")
        self.assertTrue(self.command("recheck", "baseline.py")["reusable"])
        before = self.db.read_bytes()
        self.write("changed", "")
        self.assertFalse(self.command("recheck", "baseline.py")["reusable"])
        self.assertEqual(self.db.read_bytes(), before)

    def test_sampling_choice_is_frozen_before_setup(self):
        for sampling, repeats in (("unknown", 3), ("independent", 1), ("paired", 1)):
            with self.subTest(sampling=sampling, repeats=repeats):
                self.write("spec.json", dict(self.spec, sampling=sampling, repeats=repeats))
                error = self.command("init", "spec.json", "baseline.py", "judge.py", success=False)
                self.assertIn("sampling", error)
                self.assertFalse(self.lab.exists())

    def test_paired_selection_checks_the_weakest_gain_after_multiple_attempts(self):
        # A large apparent winner with one marginal pair after a search.
        # The old rule accepts the possibly selected noise in both splits.
        for label in ("current", "previous"):
            with self.subTest(rule=label):
                self.repeated_setup(max_trials=12, run=label)
                self.lab = self.root / label
                state = self.init()
                if label == "previous":
                    state["measurement_rule"] = "median-paired-v2"
                    self.write("previous/state.json", state)
                for i in range(3):
                    self.trial(f"slow-{i}", f"def score(split): return [{i / 8}]*3")
                result = self.trial("weak", "def score(split): return [1.101, 1.21, 1.22]")
                self.assertEqual(result["trials"][-1]["status"], "keep")
                self.assertEqual(result["status"], "promoted" if label == "previous" else "rejected")
                self.assertEqual(result["budget"]["charged"], 12)
                self.assertEqual(self.command("finalize"), result)
        self.assertEqual(len((self.root / "calls").read_text().splitlines()), 42)

    def test_independent_noise_has_separate_history_from_paired_and_prior_rules(self):
        self.repeated_setup(sampling="independent", max_trials=3, min_gain=0)
        self.write("baseline.py", "def score(split): return [1]*3")
        original = self.init()
        self.assertEqual(self.trial("fast", "def score(split): return [1.1]*3")["status"], "promoted")
        self.write("options.json", [json.loads((self.root / "option.json").read_text())])
        for label, sampling, expected in (("paired", "paired", 0), ("same", "independent", 1)):
            self.lab = self.root / label
            self.spec.update(run=label, sampling=sampling, min_gain=0.0)
            state = self.init()
            self.assertEqual(state["measurement_rule"] == original["measurement_rule"], bool(expected))
            self.assertEqual(self.command("rank", "options.json")["ranking"][0]["memory"]["trials"], expected)

    def test_paired_rank_normalizes_equivalent_minimums(self):
        self.repeated_setup(max_trials=3, min_gain=0)
        self.write("baseline.py", "def score(split): return [1]*3")
        self.init()
        self.assertEqual(self.trial("fast", "def score(split): return [1.1]*3")["status"], "promoted")
        self.write("options.json", [json.loads((self.root / "option.json").read_text())])
        for label, floor, expected in (("same", 0.0, 1), ("stricter", 0.1, 0)):
            self.lab = self.root / label
            self.spec.update(run=label, min_gain=floor)
            self.init()
            ranking = self.command("rank", "options.json")["ranking"]
            self.assertEqual(ranking[0]["memory"]["trials"], expected)

    def test_paired_only_the_runner_can_record_training(self):
        self.repeated_setup(max_trials=6)
        self.init()
        self.trial("slower", "def score(split): return [0.5]*3")
        code = "def score(split): return [1.05, 1.2, 1.3]"
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("CREATE TRIGGER offline BEFORE INSERT ON trials BEGIN SELECT RAISE(ABORT, 'offline'); END")
            self.assertIn("offline", self.trial("mixed", code, success=False))
            db.execute("DROP TRIGGER offline")
        pending = self.command("status")["pending"]["feedback"]
        identity = dict(space="store", run="experiment.2")
        self.assertNotIn(identity["run"], [r["run"] for r in self.memory("recall", {"space": "store"})["recent"]])
        request = dict(
            **identity,
            step=1,
            strategy="mixed",
            outcome="measured",
            source="measurement",
            value=pending["value"],
            checks=pending["checks"],
            evidence="Retry the measured median",
        )
        result = subprocess.run(
            [sys.executable, "-B", str(DECIDE), "--db", str(self.db), "record"],
            input=json.dumps(request),
            text=True,
            capture_output=True,
            timeout=10,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Evolve", result.stderr)
        self.assertEqual(self.memory("resume", identity)["trials"], [])
        state = self.trial("mixed", code)
        self.assertEqual(state["trials"][1]["reasons"], ["inconsistent_pairs"])
        self.assertEqual(len((self.root / "calls").read_text().splitlines()), 9)
        self.assertNotIn("holdout", state)

    def test_paired_replay_needs_matching_readings_before_sealing(self):
        self.repeated_setup(max_trials=6)
        previous = self.init()
        code = "def score(split): return [1.3, 1.1, 1.2]"
        first = self.trial("fast", code)
        row = first["trials"][0]
        option = json.loads((self.root / "option.json").read_text())
        previous["pending"] = dict(option=option, file=row["file"], sha256=row["sha256"])
        saved = {k: row[k] for k in ("value", "checks", "samples", "trace", "measurements")}
        for bad in (
            {},
            {"error": "InterruptedMeasurement", "measurements": 1},
            dict(saved, samples=[1.1, 1.2, 1.3]),
            dict(saved, value=1.3),
        ):
            previous["pending"]["feedback"] = bad
            self.write("run/state.json", previous)
            self.assertIn("checkpoint", self.trial("fast", code, success=False))
            self.assertEqual(self.command("status")["status"], "active")
        previous["pending"]["feedback"] = saved
        self.write("run/state.json", previous)
        self.assertEqual(self.trial("fast", code), first)
        self.assertEqual(len((self.root / "calls").read_text().splitlines()), 6)
        self.assertEqual(self.memory("recall", {"space": "store"})["recent"], [])

    def test_paired_preview_resume_preserves_committed_and_pending_batches(self):
        for phase in ("before", "after", "inconsistent"):
            with self.subTest(phase=phase):
                self.repeated_setup(max_trials=6, run=phase)
                self.lab = self.root / phase
                snapshot = self.init()
                snapshot["measurement_rule"] = "median-paired-v2"
                self.write(f"{phase}/state.json", snapshot)
                code = "def score(split): return [1.3, 1.1, 1.2]"
                row = self.trial("fast", code)["trials"][0]
                option = json.loads((self.root / "option.json").read_text())
                feedback = {k: row[k] for k in ("value", "checks", "samples", "trace", "measurements")}
                snapshot["pending"] = dict(option=option, file=row["file"], sha256=row["sha256"], feedback=feedback)

                # Restore the initial paired format with a numeric protocol floor and no batch digest.
                bits = [
                    self.spec["protocol"],
                    snapshot["judge"],
                    3,
                    "median-paired-v2",
                    3,
                    snapshot["effective_min_gain"],
                ]
                previous = hashlib.sha256(json.dumps(bits, separators=(",", ":")).encode()).hexdigest()
                with closing(sqlite3.connect(self.db)) as db, db:
                    plan = json.loads(db.execute("SELECT plan FROM runs WHERE run=?", (row["run"],)).fetchone()[0])
                    plan["protocol"] = previous
                    db.execute("UPDATE runs SET plan=? WHERE run=?", (json.dumps(plan), row["run"]))
                    if phase == "before":
                        db.execute("DELETE FROM trials WHERE run=?", (row["run"],))
                        db.execute("UPDATE runs SET state=initial,excluded=0 WHERE run=?", (row["run"],))
                        snapshot["pending"]["feedback"] = {"error": "InterruptedMeasurement", "measurements": 1}
                    else:
                        record = db.execute("SELECT observation FROM trials WHERE run=?", (row["run"],)).fetchone()[0]
                        event = json.loads(record)
                        event["input"]["evidence"] = event["evidence"] = "train sha256=" + row["sha256"]
                        db.execute("UPDATE trials SET observation=? WHERE run=?", (json.dumps(event), row["run"]))
                        if phase == "inconsistent":
                            feedback["samples"] = [1.1, 1.2, 1.3]
                (self.lab / "state.json").write_text(json.dumps(snapshot))
                calls = (self.root / "calls").read_bytes()
                if phase == "inconsistent":
                    self.assertIn("checkpoint", self.trial("fast", code, success=False))
                    self.assertIn("pending", self.command("status"))
                else:
                    recovered = self.trial("fast", code)
                    self.assertEqual(len(recovered["trials"]), 1)
                    self.assertEqual(recovered["trials"][0]["status"], "inconclusive" if phase == "before" else "keep")
                    self.assertEqual(recovered["budget"]["charged"], 3)
                    self.assertNotIn("holdout", recovered)
                self.assertEqual((self.root / "calls").read_bytes(), calls)

    def test_paired_validation_reverses_first_batch_bias(self):
        self.repeated_setup(max_trials=3, direction="min")
        # Both implementations have the same underlying cost. Only the first batch is cold.
        self.write(
            "judge.py",
            REPEATED_JUDGE.replace(
                "print(json.dumps",
                """if Path("calls").read_text().count(" " + split + " ") <= 3:
    value += 0.05
print(json.dumps""",
            ),
        )
        self.init()
        final = self.trial("unchanged", "def score(split): return [1.1, 0.9, 1]  # same work")
        self.assertEqual(final["trials"][0]["status"], "keep")
        self.assertEqual(final["status"], "rejected")
        self.assertEqual(final["holdout"]["reasons"], ["no_improvement"])
        self.assertEqual(len((self.root / "calls").read_text().splitlines()), 12)
        self.assertEqual(self.memory("recall", {"space": "store"})["recent"], [])
        self.assertFalse((self.lab / "winner.py").exists())

    def test_repeat_count_is_validated_before_setup(self):
        for count in (True, 0, 2, 4, 5, 3.0):
            with self.subTest(count=count):
                self.write("spec.json", dict(self.spec, repeats=count))
                error = self.command("init", "spec.json", "baseline.py", "judge.py", success=False)
                self.assertIn("repeats", error)
                self.assertFalse(self.lab.exists())

    def test_single_deterministic_measurement_keeps_small_count_improvements(self):
        self.spec.update(direction="min", max_trials=1)
        self.init()
        final = self.trial("fewer", "def score(split): return 0.925")
        self.assertEqual(final["status"], "promoted")
        self.assertEqual(final["best"]["value"], 0.925)

    def test_repeated_small_paired_change_survives_both_splits_and_recheck(self):
        self.repeated_setup(direction="min", max_trials=3, min_gain=0.025)
        self.write("baseline.py", "def score(split): return [5, 7, 4] if split == 'holdout' else [1.1, 0.9, 1]")
        self.init()
        final = self.trial(
            "small", "def score(split): return [4.975, 6.975, 3.975] if split == 'holdout' else [1.075, 0.875, 0.975]"
        )
        self.assertEqual(final["status"], "promoted")
        self.assertEqual(final["budget"]["charged"], 3)
        self.assertEqual(final["trials"][0]["effective_min_gain"], 0.025)
        self.assertEqual(final["holdout"]["effective_min_gain"], 0.025)
        self.assertNotIn("samples", json.dumps(final["holdout"]))
        self.assertEqual(len((self.root / "calls").read_text().splitlines()), 12)
        self.assertTrue(self.command("recheck", "baseline.py")["reusable"])
        self.assertEqual(self.command("status"), final)

    def test_repeated_gain_cannot_hide_a_tie_or_regression_in_one_pair(self):
        self.repeated_setup()
        self.init()
        state = self.trial("tie", "def score(split): return [1.1, 1.4, 1.5]")
        self.assertEqual(state["trials"][0]["reasons"], ["inconsistent_pairs"])
        final = self.trial("regression", "def score(split): return [1.3, 1.4, 0.99]")
        self.assertEqual(final["status"], "rejected")
        self.assertNotIn("holdout", final)
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(db.execute("SELECT status FROM trials").fetchall(), [("discard",)] * 2)

    def test_repeated_holdout_must_independently_confirm_the_change(self):
        self.repeated_setup(max_trials=3)
        self.init()
        state = self.trial("overfit", "def score(split): return [1.4, 0.8, 1.5] if split == 'holdout' else [2]*3")
        self.assertEqual(state["status"], "rejected")
        self.assertEqual(state["holdout"]["reasons"], ["inconsistent_pairs"])
        self.assertNotIn("samples", json.dumps(state["holdout"]))
        self.assertFalse((self.lab / "winner.py").exists())

    def test_repeated_small_change_is_compared_to_the_current_incumbent(self):
        self.repeated_setup()
        self.init()
        state = self.trial("first", "def score(split): return [1.15, 0.95, 1.05]")
        self.assertEqual(state["trials"][0]["status"], "keep")
        final = self.trial("second", "def score(split): return [1.4, 0.94, 1.5]")
        self.assertEqual(final["trials"][1]["status"], "discard")
        self.assertEqual(final["best"]["value"], 1.05)
        self.assertEqual(final["status"], "promoted")

    def test_repeated_near_constant_gain_respects_user_minimum_and_paired_spread(self):
        self.repeated_setup(min_gain=0.04)
        self.init()
        small = self.trial("too-small", "def score(split): return [1.139, 0.939, 1.039]")
        self.assertEqual(small["trials"][0]["reasons"], ["below_min_gain"])
        # Gains .04, .05, .045 span exactly one quarter of the weakest gain.
        final = self.trial("consistent", "def score(split): return [1.14, 0.95, 1.045]")
        self.assertEqual(final["status"], "promoted")
        self.assertEqual(final["holdout"]["effective_min_gain"], 0.04)
        with closing(sqlite3.connect(self.db)) as db:
            event = json.loads(db.execute("SELECT observation FROM trials WHERE status='keep'").fetchone()[0])
        self.assertEqual(event["effective_min_gain"], 0.04)
        self.assertNotIn("samples", json.dumps(event))

    def test_repeated_gain_cannot_change_scale_between_splits_to_claim_stability(self):
        self.repeated_setup(max_trials=3)
        self.init()
        final = self.trial(
            "changes", "def score(split): return [1.16, 0.96, 1.06] if split == 'holdout' else [1.14, 0.94, 1.04]"
        )
        self.assertEqual(final["trials"][0]["status"], "keep")
        self.assertEqual(final["status"], "rejected")
        self.assertEqual(final["holdout"]["effective_min_gain"], 0.1)
        self.assertEqual(final["holdout"]["reasons"], ["below_min_gain"])

    def test_repeated_large_win_does_not_punish_a_consistent_direction(self):
        self.repeated_setup(max_trials=3)
        self.init()
        # Every case improves and the median already clears the original
        # full range. A single stronger gain cannot veto this result.
        final = self.trial("strong", "def score(split): return [1.31, 1.1, 1.9]")
        self.assertEqual(final["status"], "promoted")
        self.assertEqual(final["best"]["value"], 1.31)

    def test_repeated_variable_gain_needs_corroboration_on_both_splits(self):
        self.repeated_setup(max_trials=3)
        self.init()
        # The .13 median improvement exceeds the paired range of .06,
        # even though it is below the .20 range of the original baseline.
        final = self.trial("variable", "def score(split): return [1.24, 0.98, 1.13]")
        self.assertEqual(final["status"], "promoted")
        self.assertEqual(final["holdout"]["effective_min_gain"], 0.1)

    def test_repeated_quieter_candidate_cannot_discount_baseline_noise(self):
        self.repeated_setup(max_trials=3)
        self.init()
        final = self.trial("quiet", "def score(split): return [1.23, 1.11, 1.16]")
        self.assertEqual(final["trials"][0]["status"], "keep")
        self.assertEqual(final["holdout"]["effective_min_gain"], 0.2)
        self.assertEqual(final["status"], "rejected")

    def test_repeated_large_spread_cannot_replace_missing_variation_on_another_split(self):
        # The .52 training range contributes at most .2. The holdout must
        # supply the remaining .1 to reach 75% of the combined .4 reference.
        for high, expected in ((1.29, "rejected"), (1.30, "promoted")):
            with self.subTest(high=high):
                self.repeated_setup(max_trials=3, run=f"uneven-{high}")
                self.lab = self.root / self.spec["run"]
                self.init()
                final = self.trial(
                    "uneven",
                    f"def score(split): return [{high}, 1.2, 1.25] if split == 'holdout' else [1.54, 1.02, 1.12]",
                )
                self.assertEqual(final["trials"][0]["status"], "keep")
                self.assertEqual(final["status"], expected)
                if expected == "rejected":
                    self.assertEqual(final["holdout"]["reasons"], ["inconsistent_pairs"])

    def test_repeated_last_pair_in_a_long_batch_cannot_be_ignored(self):
        self.repeated_setup(max_trials=5, repeats=5)
        self.write("baseline.py", "def score(split): return [1, 2, 1, 2, 1]")
        self.init()
        final = self.trial("late", "def score(split): return [3, 4, 3, 4, 1]")
        self.assertEqual(final["budget"]["charged"], 5)
        self.assertEqual(final["trials"][0]["reasons"], ["inconsistent_pairs"])
        self.assertNotIn("holdout", final)

    def test_repeated_old_lab_keeps_its_frozen_rule_and_separate_ranking(self):
        self.repeated_setup()
        state = self.init()
        self.assertEqual(state.pop("measurement_rule"), "median-paired-v3")
        # A pre-upgrade snapshot did not have a rule identifier.
        (self.lab / "state.json").write_text(json.dumps(state))
        first = self.trial("method", "def score(split): return [1.15, 0.95, 1.05]")
        self.assertEqual(first["trials"][0]["reasons"], ["below_min_gain"])
        self.write("options.json", [json.loads((self.root / "option.json").read_text())])
        self.assertEqual(self.command("rank", "options.json")["ranking"][0]["memory"]["trials"], 1)
        self.assertEqual(self.trial("large", "def score(split): return [1.3, 1.1, 1.2]")["status"], "promoted")
        self.assertTrue(self.command("recheck", "baseline.py")["reusable"])
        self.lab = self.root / "new"
        self.spec["run"] = "new"
        self.init()
        self.assertEqual(self.command("rank", "options.json")["ranking"][0]["memory"]["trials"], 0)

    def test_repeated_training_freezes_noise_floor_and_charges_execs(self):
        self.repeated_setup(min_gain=0.05)
        self.write("spec.json", self.spec)
        self.write(
            "propose.py",
            """
import json, sys
context = json.load(sys.stdin)
n = len(context["trials"])
assert context["remaining"] == 7 - 3*n and context["repeats"] == 3
assert context["effective_min_gain"] == 0.2
assert "holdout" not in str(context)
scores = dict(success=60,fit=70,efficiency=60,maintainability=60,safety=70)
option = dict(id=f"test-{n}",plan="try an edit",scores=scores)
values = [[1.1, 9, 1.1], [1.2, 1.2, 1.25]][n]
print(json.dumps([dict(option=option,source=f"def score(split): return {values}")]))
""",
        )
        state = self.command("auto", "spec.json", "baseline.py", "judge.py", "propose.py")
        self.assertEqual(state["budget"], {"limit": 7, "repeats": 3, "charged": 6})
        self.assertEqual(state["effective_min_gain"], 0.2)
        self.assertEqual(state["baseline"]["value"], 1)
        self.assertEqual([t["status"] for t in state["trials"]], ["discard", "keep"])
        self.assertEqual(state["trials"][0]["reasons"], ["below_min_gain"])
        self.assertEqual(state["best"]["samples"], [1.2, 1.2, 1.25])
        self.assertEqual(state["status"], "promoted")
        self.assertNotIn("trace", json.dumps(state["holdout"]))
        self.assertNotIn("samples", json.dumps(state["holdout"]))
        self.assertEqual(state, self.command("auto"))
        calls = (self.root / "calls").read_text().splitlines()
        self.assertEqual(len(calls), 3 + 6 + 6)
        seeds = [line.split()[-1] for line in calls if " holdout " in line]
        self.assertEqual(seeds[:3], seeds[3:])
        self.assertEqual(len(set(seeds)), 3)
        self.assertNotIn("None", seeds)
        with sqlite3.connect(self.db) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM trials").fetchone()[0], 2)
        db.close()
        before = self.db.read_bytes()
        self.assertTrue(self.command("recheck", "baseline.py")["reusable"])
        self.assertEqual(self.db.read_bytes(), before)
        self.assertEqual(state, self.command("status"))
        self.assertEqual((self.root / "calls").read_text().count(" holdout "), 6)

    def test_repeated_minimization_honors_stricter_user_floor_and_every_guard(self):
        self.repeated_setup(min_gain=0.3, direction="min")
        self.assertEqual(self.init()["effective_min_gain"], 0.3)
        first = self.trial("small", "def score(split): return [0.71, 0.71, 0.72]")
        self.assertEqual(first["trials"][0]["reasons"], ["below_min_gain"])
        final = self.trial("unsafe", "def score(split): return [0.5, 11, 0.5]")
        self.assertEqual(final["trials"][1]["reasons"], ["failed:bounds"])
        self.assertEqual(final["status"], "rejected")
        self.assertNotIn("holdout", final)

    def test_repeated_validation_cannot_relax_the_original_floor_or_ignore_fresh_noise(self):
        for baseline, gain, threshold in (([1] * 3, 0.15, 0.2), ([0.8, 1, 1.2], 0.3, 0.4)):
            self.repeated_setup(max_trials=3, run=f"run-{threshold}")
            self.lab = self.root / self.spec["run"]
            self.write("baseline.py", f"def score(split): return {baseline} if split == 'holdout' else [1.1, 0.9, 1]")
            self.init()
            state = self.trial("fit", f"def score(split): return [1+{gain}] * 3 if split == 'holdout' else [2]*3")
            self.assertEqual(state["holdout"]["effective_min_gain"], threshold)
            self.assertEqual(state["holdout"]["reasons"], ["below_min_gain"])
            self.assertEqual(state["status"], "rejected")
            self.assertFalse((self.lab / "winner.py").exists())

    def test_repeated_recheck_raises_the_floor_on_new_noise_without_writing_history(self):
        self.repeated_setup(max_trials=3)
        self.write(
            "baseline.py",
            "from pathlib import Path\ndef score(split): return [0.5, 1, 1.5] if Path('drift').exists() else [1, 1, 1]",
        )
        self.init()
        original = self.trial("faster", "def score(split): return [1.2]*3")
        self.assertEqual(original["status"], "promoted")
        self.write("drift", "")
        before = self.db.read_bytes()
        check = self.command("recheck", "baseline.py")
        self.assertFalse(check["reusable"])
        self.assertEqual(check["effective_min_gain"], 1)
        self.assertEqual(self.db.read_bytes(), before)
        self.assertEqual(original, self.command("status"))

    def test_repeat_interrupted_in_flight_cannot_restart_the_batch(self):
        self.repeated_setup(max_trials=3)
        self.init()
        self.write("candidate.py", "def score(split): return [2]*3")
        scores = dict(success=70, fit=70, efficiency=70, maintainability=70, safety=70)
        self.write("option.json", dict(id="interrupted", plan="Try an edit", scores=scores))
        args = ("trial", str(self.root / "option.json"), str(self.root / "candidate.py"))
        argv = [str(CLI), "--lab", str(self.lab), "--db", str(self.db), *args]
        with patch.object(sys, "path", list(sys.path)), patch.dict(sys.modules), patch.object(sys, "argv", argv):
            from plugins.heuristic.skills.evolve.scripts import evolve

            with patch.object(evolve, "reading", side_effect=InterruptedError), self.assertRaises(InterruptedError):
                evolve.main()
        self.assertEqual(self.command("status")["budget"]["charged"], 3)
        state = self.command(*args)
        self.assertEqual(state["status"], "rejected")
        self.assertEqual(state["trials"][0]["status"], "inconclusive")
        self.assertNotIn("trial-1.py", (self.root / "calls").read_text())

    def test_repeated_judge_change_stops_before_the_next_reading(self):
        self.repeated_setup()
        self.write(
            "judge.py",
            REPEATED_JUDGE + '\nif path.name.startswith("trial-"): Path(__file__).open("a").write("# changed\\n")\n',
        )
        self.init()
        error = self.trial("change", "def score(split): return [2]*3", success=False)
        self.assertIn("protocol changed", error)
        self.assertEqual((self.root / "calls").read_text().count("trial-1.py train"), 1)

    def test_repeated_failure_charges_a_batch_and_ledger_retry_never_repeats_it(self):
        self.repeated_setup()
        self.init()
        first = self.trial("short", "def score(split): return [2]")
        self.assertEqual(first["trials"][0]["status"], "inconclusive")
        self.assertEqual(first["trials"][0]["measurements"], 2)
        self.assertEqual(first["budget"]["charged"], 3)
        with sqlite3.connect(self.db) as db:
            db.execute("CREATE TRIGGER fail_insert BEFORE INSERT ON trials BEGIN SELECT RAISE(ABORT, 'offline'); END")
            code = "def score(split): return [1.5, 1.6, 1.7]"
            self.assertIn("offline", self.trial("retry", code, success=False))
            self.assertEqual(self.command("status")["budget"]["charged"], 6)
            db.execute("DROP TRIGGER fail_insert")
        db.close()
        final = self.trial("retry", code)
        self.assertEqual(final["budget"]["charged"], 6)
        self.assertEqual(final["status"], "promoted")
        self.assertEqual((self.root / "calls").read_text().count("trial-2.py train"), 3)

    def test_repeated_ranking_separates_single_samples_even_with_the_same_floor(self):
        self.repeated_setup()
        self.write("baseline.py", "def score(split): return [1]*3")
        self.init()
        self.trial("method", "def score(split): return [0]*3")
        self.write("options.json", [json.loads((self.root / "option.json").read_text())])
        self.assertEqual(self.command("rank", "options.json")["ranking"][0]["memory"]["trials"], 1)
        self.lab = self.root / "other"
        self.spec.pop("repeats")
        self.spec["run"] = "single"
        self.init()
        self.assertEqual(self.command("rank", "options.json")["ranking"][0]["memory"]["trials"], 0)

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

    def test_only_sealed_comparison_supplies_the_same_fresh_seed_to_both_programs(self):
        self.write(
            "judge.py",
            JUDGE.replace(
                "value = runpy",
                """import os
from pathlib import Path
if sys.argv[2] == "holdout":
    assert json.loads(Path(__file__).with_name("state.json").read_text())["status"] == "sealed"
    with open("seeds", "a") as handle:
        print(int(os.environ["HEURISTIC_HOLDOUT_SEED"]), file=handle)
else:
    assert "HEURISTIC_HOLDOUT_SEED" not in os.environ
value = runpy""",
            ),
        )
        self.init()
        self.trial("improve", "def score(split): return 4")
        seeds = self.root / "seeds"
        self.assertFalse(seeds.exists())
        self.assertEqual(self.command("finalize")["status"], "promoted")
        self.assertTrue(self.command("recheck", "baseline.py")["reusable"])
        self.command("finalize")
        left, right = seeds.read_text().splitlines()
        self.assertEqual(left, right)

    def test_holdout_failure_never_exports_or_reopens_training(self):
        self.init()
        self.trial("overfit", 'def score(split): return 9 if split == "train" else 0')
        self.assertEqual(self.command("finalize")["status"], "rejected")
        self.assertFalse((self.lab / "winner.py").exists())
        self.assertIn("closed", self.trial("leak", "def score(split): return 8", False))

    def memory(self, command, request):
        return json.loads(
            subprocess.check_output(
                [sys.executable, "-B", str(DECIDE), "--db", str(self.db), command],
                input=json.dumps(request).encode(),
            )
        )

    def test_holdout_failure_preserves_training_audit_without_teaching_a_false_win(self):
        self.init()
        self.trial("regress", "def score(split): return 0")
        regress = json.loads((self.root / "option.json").read_text())
        self.trial("overfit", 'def score(split): return 9 if split == "train" else 0')
        overfit = json.loads((self.root / "option.json").read_text())
        self.write("options.json", [overfit, regress])
        state = self.command("finalize")
        self.assertEqual(state["status"], "rejected")
        self.assertNotIn("trace", state["holdout"]["baseline"])
        self.assertNotIn("trace", state["holdout"]["candidate"])
        ranked = {row["id"]: row for row in self.command("rank", "options.json")["ranking"]}
        self.assertEqual(ranked["overfit"]["memory"]["trials"], 0)
        self.assertEqual(ranked["regress"]["memory"]["trials"], 1)
        self.assertLess(ranked["regress"]["memory_delta"], 0)
        recent = self.memory("recall", {"space": "store", "topic": "ranking"})["recent"]
        self.assertEqual([lesson["strategy"] for run in recent for lesson in run["lessons"]], ["regress"])
        self.assertEqual(self.memory("review", {"space": "store"})["counts"]["keep"], 0)
        audit = self.memory("resume", {"space": "store", "run": "experiment.2"})["trials"]
        self.assertEqual([trial["status"] for trial in audit], ["keep"])
        self.assertNotIn("holdout", json.dumps(audit))
        # A lab whose state predates deferred training must also reconcile on finalize.
        with sqlite3.connect(self.db) as ledger:
            ledger.execute("UPDATE runs SET excluded=0 WHERE run='experiment.2'")
        ledger.close()
        self.assertEqual(self.command("finalize")["status"], "rejected")
        self.assertEqual(self.command("rank", "options.json")["ranking"][0]["memory"]["trials"], 0)

    def test_training_gain_is_provisional_until_promotion(self):
        self.init()
        self.trial("fast", "def score(split): return 5")
        fast = json.loads((self.root / "option.json").read_text())
        self.trial("faster", "def score(split): return 6")
        faster = json.loads((self.root / "option.json").read_text())
        self.write("options.json", [fast, faster])

        def observed_keeps():
            return {
                row["id"]: row["memory"]["weighted_keeps"] for row in self.command("rank", "options.json")["ranking"]
            }

        self.assertEqual(observed_keeps(), {"fast": 0, "faster": 0})
        state = self.command("finalize")
        self.assertEqual(state["status"], "promoted")
        self.assertEqual(observed_keeps(), {"fast": 0, "faster": 1})
        ledger = self.db.read_bytes()
        self.assertEqual(self.command("finalize"), state)
        self.assertEqual(self.db.read_bytes(), ledger)
        recent = self.memory("recall", {"space": "store"})["recent"]
        self.assertEqual([lesson["strategy"] for run in recent for lesson in run["lessons"]], ["faster"])

        self.memory(
            "finish", {"space": "store", "run": "experiment.2", "step": 2, "reason": "Invalid", "invalidate": True}
        )
        self.assertEqual(self.command("finalize"), state)
        self.assertEqual(observed_keeps(), {"fast": 0, "faster": 0})
        subprocess.check_output(
            [sys.executable, "-B", str(DECIDE), "--db", str(self.db), "forget", "store", "--confirm", "store"],
        )
        empty_ledger = self.db.read_bytes()
        self.assertEqual(self.command("finalize"), state)
        self.assertEqual(self.db.read_bytes(), empty_ledger)
        self.assertFalse(self.memory("recall", {"space": "store"})["recent"])

    def test_interrupted_holdout_keeps_training_gains_out_of_memory(self):
        self.write("judge.py", COUNTING_JUDGE)
        self.init()
        self.trial("fast", "def score(split): return 5")
        self.write("options.json", [json.loads((self.root / "option.json").read_text())])
        argv = [str(CLI), "--lab", str(self.lab), "--db", str(self.db), "finalize"]
        with patch.object(sys, "path", list(sys.path)), patch.dict(sys.modules), patch.object(sys, "argv", argv):
            from plugins.heuristic.skills.evolve.scripts import evolve

            compare = evolve.compare

            def interrupt(*args):
                compare(*args)
                raise InterruptedError

            with patch.object(evolve, "compare", interrupt), self.assertRaises(InterruptedError):
                evolve.main()
        self.assertEqual(self.command("finalize")["status"], "sealed")
        self.assertEqual((self.root / "holdout-count").read_text(), "..")
        self.assertFalse((self.lab / "winner.py").exists())
        self.assertEqual(self.command("rank", "options.json")["ranking"][0]["memory"]["trials"], 0)

    def test_promoted_lab_resumes_publishing_without_rerunning_holdout(self):
        self.write("judge.py", COUNTING_JUDGE)
        self.init()
        self.trial("fast", "def score(split): return 5")
        argv = [str(CLI), "--lab", str(self.lab), "--db", str(self.db), "finalize"]
        with patch.object(sys, "path", list(sys.path)), patch.dict(sys.modules), patch.object(sys, "argv", argv):
            from plugins.heuristic.skills.evolve.scripts import evolve

            set_visibility = evolve.set_training_visibility

            def interrupt(*args, **kwargs):
                if kwargs.get("accepted_sha256"):
                    raise InterruptedError
                set_visibility(*args, **kwargs)

            with patch.object(evolve, "set_training_visibility", interrupt), self.assertRaises(InterruptedError):
                evolve.main()
        self.assertEqual(self.command("status")["status"], "promoted")
        self.assertEqual(self.memory("recall", {"space": "store"})["recent"], [])
        self.assertEqual(self.command("finalize")["status"], "promoted")
        self.assertEqual((self.root / "holdout-count").read_text(), "..")
        self.assertEqual(len(self.memory("recall", {"space": "store"})["recent"]), 1)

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

    def test_split_only_guard_evidence_is_refused_before_setup_and_safe_to_retry(self):
        self.spec["target"] = 5
        self.write("spec.json", self.spec)
        self.write("judge.py", "from pathlib import Path\nPath('measured').touch()\n" + SPLIT_JUDGE)
        args = ("spec.json", "baseline.py", "judge.py")
        for action in (("init", *args), ("auto", *args, "unread.py")):
            self.assertIn("both train and holdout", self.command(*action, success=False))
            self.assertFalse(self.lab.exists())
            self.assertFalse(self.db.exists())
            self.assertFalse((self.root / "measured").exists())

        fixed = SPLIT_JUDGE.replace('phase == "train" and ', "")
        self.write("judge.py", fixed)
        self.init()
        state = self.trial("overfit", "def score(split): return 5 if split == 'train' else 12")
        self.assertEqual(state["trials"][0]["status"], "keep")
        self.assertEqual(state["status"], "rejected")
        self.assertFalse(state["holdout"]["candidate"]["checks"]["bounds"])
        self.assertNotIn("trace", state["holdout"]["candidate"])
        self.assertFalse((self.lab / "winner.py").exists())
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(db.execute("SELECT excluded FROM runs").fetchall(), [(2,)])

    def test_split_selection_before_shared_guard_allows_promotion_and_recheck(self):
        self.spec["target"] = 5
        self.write("judge.py", SELECT_CASES_JUDGE)
        self.init()
        state = self.trial("correct", "def score(case): return 5")
        self.assertEqual(state["status"], "promoted")
        before = self.db.read_bytes()
        self.assertTrue(self.command("recheck", "baseline.py")["reusable"])
        self.assertEqual(self.db.read_bytes(), before)

    def test_generated_holdout_batch_can_be_scored_checked_and_rechecked(self):
        self.spec["target"] = 5
        self.write("judge.py", GENERATED_CASES_JUDGE)
        self.init()
        self.assertEqual(self.trial("correct", "def score(case): return 5")["status"], "promoted")
        before = self.db.read_bytes()
        self.assertTrue(self.command("recheck", "baseline.py")["reusable"])
        self.assertEqual(self.db.read_bytes(), before)

    def test_generated_holdout_batch_still_enforces_the_shared_guard(self):
        self.spec["target"] = 5
        judge = GENERATED_CASES_JUDGE.replace(
            'int(os.environ["HEURISTIC_HOLDOUT_SEED"])', 'seed=os.environ["HEURISTIC_HOLDOUT_SEED"]'
        )
        self.write("judge.py", judge)
        self.init()
        state = self.trial("overfit", "def score(case): return 5 if case < 100 else 12")
        self.assertEqual(state["status"], "rejected")
        self.assertFalse(state["holdout"]["candidate"]["checks"]["bounds"])
        self.assertFalse((self.lab / "winner.py").exists())

    def test_scored_failures_collected_by_a_helper_still_need_both_splits(self):
        self.write("spec.json", self.spec)
        for phase, args in (("train", "value"), ("holdout", 'value, os.environ["HEURISTIC_HOLDOUT_SEED"]')):
            with self.subTest(phase=phase):
                self.write(
                    "judge.py",
                    f"""import json, os, runpy, sys

def errors(value, seed=None):
    return (value,) if value > 10 else ()

value = runpy.run_path(sys.argv[1])["score"](sys.argv[2])
empty = ()
violations = empty
if sys.argv[2] == "{phase}":
    violations = errors({args})
penalty = sum(abs(v) for v in violations)
bounds = not any(v > 10 for v in violations)
print(json.dumps(dict(value=value - penalty, checks=dict(bounds=bounds))))
""",
                )
                self.assertIn(
                    "both train and holdout",
                    self.command("init", "spec.json", "baseline.py", "judge.py", success=False),
                )
                self.assertFalse(self.lab.exists())

    def test_a_seeded_guard_only_helper_is_not_a_scored_batch(self):
        self.write("spec.json", self.spec)
        self.write(
            "judge.py",
            """import json, os, runpy, sys
score = runpy.run_path(sys.argv[1])["score"]
def errors(seed):
    return [score(int(seed) % 100)]
empty = ()
violations = empty
if sys.argv[2] == "holdout":
    violations = errors(os.environ["HEURISTIC_HOLDOUT_SEED"])
print(json.dumps(dict(value=score(0), checks=dict(bounds=all(v <= 10 for v in violations)))))
""",
        )
        self.assertIn(
            "both train and holdout", self.command("init", "spec.json", "baseline.py", "judge.py", success=False)
        )
        self.assertFalse(self.lab.exists())

    def test_selected_holdout_inputs_still_enforce_the_guard(self):
        self.spec["target"] = 5
        self.write(
            "judge.py",
            SELECT_CASES_JUDGE.replace("case for case in cases", "i for i, case in enumerate(cases)"),
        )
        self.init()
        state = self.trial("overfit", "def score(case): return 12 if case == 3 else 5")
        self.assertEqual(state["trials"][0]["status"], "keep")
        self.assertEqual(state["status"], "rejected")
        self.assertFalse(state["holdout"]["candidate"]["checks"]["bounds"])
        self.assertFalse((self.lab / "winner.py").exists())

    def test_training_trace_can_reuse_the_guard_comprehension_variable(self):
        self.spec["target"] = 5
        judge = SELECT_CASES_JUDGE.replace("return {", "result = {").replace(
            "\n\nprint(",
            '\n    if split == "train":\n        result["trace"] = str([case for case in cases])\n'
            "    return result\n\nprint(",
        )
        self.write("judge.py", judge)
        self.init()
        state = self.trial("correct", "def score(case): return 5")
        self.assertEqual(state["status"], "promoted")
        self.assertTrue(self.command("recheck", "baseline.py")["reusable"])

    def test_guard_comprehension_shadows_outer_names_only_after_its_input(self):
        judge = SELECT_CASES_JUDGE.replace("cases = train_cases", "cases = train_cases\n        case = 3")
        self.write("judge.py", judge)
        self.init()

    def test_score_shared_fixtures_cannot_enter_both_averages(self):
        self.write("spec.json", self.spec)
        self.write("judge.py", SHARED_FIXTURES_JUDGE)
        error = self.command("init", "spec.json", "baseline.py", "judge.py", success=False)
        self.assertIn("shared", error)
        self.assertIn("unscored", error)
        self.assertFalse(self.lab.exists())
        self.assertFalse((self.root / "ran").exists())

    def test_score_shared_guards_and_filtered_inputs_remain_valid(self):
        for index, source in enumerate(
            (
                SHARED_FIXTURES_JUDGE.replace("return rows", "return rows[len(REGRESSIONS):]"),
                SHARED_FIXTURES_JUDGE.replace("rows = list(REGRESSIONS)", "rows = []"),
                SHARED_FIXTURES_JUDGE.replace("return rows", "del rows[:len(REGRESSIONS)]\n    return rows"),
                SHARED_FIXTURES_JUDGE.replace("total / float(len(batch))", "score(phase)"),
                SHARED_FIXTURES_JUDGE.replace("batch = build(phase)", "batch = build(phase)[len(REGRESSIONS):]"),
                SHARED_FIXTURES_JUDGE.replace("seed = 11", "return [(9, 12)]"),
                SHARED_FIXTURES_JUDGE.replace(
                    "total += score(phase)",
                    "if row in REGRESSIONS:\n            continue\n        total += score(phase)",
                ).replace("float(len(batch))", "(len(batch) - len(REGRESSIONS))"),
                SHARED_FIXTURES_JUDGE.replace(
                    "batch = build(phase)", "build = lambda split: [(split, 7)]\n    batch = build(phase)"
                ),
                SHARED_FIXTURES_JUDGE.replace(
                    "def build(phase):",
                    'if sys.argv[2] == "holdout":\n    REGRESSIONS = ((3, 8),)\n\ndef build(phase):',
                ),
            )
        ):
            with self.subTest(index=index):
                self.lab = self.root / f"valid-{index}"
                self.write("judge.py", source)
                self.assertEqual(self.init()["status"], "active")

    def test_score_protocol_diagnostic_states_the_limit_before_setup(self):
        self.write("spec.json", dict(self.spec, protocol="x" * 81))
        error = self.command("init", "spec.json", "baseline.py", "judge.py", success=False)
        self.assertIn("protocol", error)
        self.assertIn("80 characters", error)
        self.assertFalse(self.lab.exists())

    def test_nested_trace_targets_cannot_overwrite_guard_names(self):
        judge = SELECT_CASES_JUDGE.replace(
            "    return {",
            """    if split == "train":
        trace = {i: {v for v in case} for i, case in enumerate([cases])}
        debug = list(failures.append(case) for case in cases for failures in [[]])
    return {""",
        )
        self.write("judge.py", judge)
        self.init()

    def test_trace_comprehension_cannot_hide_writes_to_enclosing_guard(self):
        self.write("spec.json", self.spec)
        for action in (
            "[violations.append(x) for x in [value]]",
            "[(violations := [x]) for x in [value]]",
            "[v for v in [value] if violations.append(v)]",
            "[None for violations[:] in [[value]]]",
        ):
            with self.subTest(action=action):
                judge = SPLIT_JUDGE.replace("violations.append(value)", action)
                self.write(
                    "judge.py", judge.replace("not violations", "not any(violations for violations in violations)")
                )
                self.assertIn(
                    "both train and holdout",
                    self.command("init", "spec.json", "baseline.py", "judge.py", success=False),
                )
                self.assertFalse(self.lab.exists())

    def test_comprehension_does_not_hide_an_accumulator_updated_on_one_split(self):
        self.write("spec.json", self.spec)
        for update in (
            "violations.append(value)",
            "violations += [value]",
            "violations = [value]",
            "violations = errors\n        if value > 20:\n            violations = critical",
        ):
            with self.subTest(update=update):
                judge = SPLIT_JUDGE.replace("not violations", "not any(v > 10 for v in violations)")
                judge = judge.replace("violations = []", "errors, critical = [value], [2 * value]\n    violations = []")
                self.write("judge.py", judge.replace("violations.append(value)", update))
                self.assertIn(
                    "both train and holdout",
                    self.command("init", "spec.json", "baseline.py", "judge.py", success=False),
                )
                self.assertFalse(self.lab.exists())

    def test_guard_aliases_do_not_hide_a_train_only_flag_or_counter(self):
        self.write("spec.json", self.spec)
        for initial, update, bound in (("True", "ok = False", "ok"), ("0", "ok += 1", "ok == 0")):
            judge = f"""import json, runpy, sys
value = runpy.run_path(sys.argv[1])['score'](sys.argv[2])
ok = {initial}
if sys.argv[2] != 'holdout':
    if value > 10:
        {update}
passed = {bound}
print(json.dumps(dict(value=value, checks=dict(bounds=passed))))
"""
            with self.subTest(initial=initial):
                self.lab = self.root / f"bad-{initial}"
                self.write("judge.py", judge)
                self.assertIn(
                    "both train and holdout",
                    self.command("init", "spec.json", "baseline.py", "judge.py", success=False),
                )
                self.assertFalse(self.lab.exists())

    def test_guard_in_else_arm_cannot_skip_holdout(self):
        self.write("spec.json", self.spec)
        self.write(
            "judge.py",
            SPLIT_JUDGE.replace(
                'if phase == "train" and len(violations)',
                'if phase == "holdout":\n        pass\n    else:\n        if len(violations)',
            ).replace("        violations.append", "            violations.append"),
        )
        self.assertIn(
            "both train and holdout", self.command("init", "spec.json", "baseline.py", "judge.py", success=False)
        )

    def test_recheck_respects_invalidated_winner_before_running_the_judge(self):
        self.write("judge.py", "from pathlib import Path\nPath('measured').touch()\n" + JUDGE)
        self.init()
        self.trial("improve", "def score(split): return 3")
        self.trial("best", "def score(split): return 6")
        audit = self.command("finalize")
        for step in (1, 2):
            self.memory(
                "finish",
                {
                    "space": "store",
                    "run": f"experiment.{step}",
                    "step": 2,
                    "reason": "External test",
                    "invalidate": True,
                },
            )
            if step == 1:
                self.assertTrue(self.command("recheck", "baseline.py")["reusable"])
        (self.root / "measured").unlink()
        prior = self.db.read_bytes()
        self.assertIn("invalidated", self.command("recheck", "baseline.py", success=False))
        self.assertFalse((self.root / "measured").exists())
        self.assertEqual(self.command("status"), audit)
        self.assertEqual(self.db.read_bytes(), prior)

    def test_unsafe_legacy_guard_keeps_its_audit_but_cannot_authorize_reuse(self):
        self.spec["target"] = 5
        self.init()
        state = self.trial("fast", "def score(split): return 5")
        self.assertEqual(state["status"], "promoted")
        # Recreate a sealed older lab with a self-consistent, unsafe judge fingerprint.
        self.write("run/judge.py", SPLIT_JUDGE)
        state["judge"] = hashlib.sha256(SPLIT_JUDGE.encode()).hexdigest()
        self.write("run/state.json", state)
        before = self.db.read_bytes()
        self.assertEqual(self.command("status"), state)
        for args in (("recheck", "baseline.py"), ("auto",), ("finalize",)):
            self.assertIn("both train and holdout", self.command(*args, success=False))
        self.assertEqual(self.db.read_bytes(), before)
        self.assertEqual(self.command("status"), state)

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

    def test_legacy_completed_lab_can_still_publish_and_recheck(self):
        self.init()
        self.trial("improve", "def score(split): return 5")
        state = self.command("finalize")
        del state["lab"], state["lab_id"]
        trial = state["trials"][0]
        del trial["lab_id"]
        self.write("run/state.json", state)
        with closing(sqlite3.connect(self.db)) as db, db:
            plan = json.loads(db.execute("SELECT plan FROM runs").fetchone()[0])
            plan["baseline_evidence"] = f"parent={trial['parent']} candidate={trial['sha256']}"
            db.execute("UPDATE runs SET plan=?, excluded=2", (json.dumps(plan),))
        self.assertEqual(self.command("status"), state)
        self.assertEqual(self.command("finalize"), state)
        self.assertTrue(self.command("recheck", "baseline.py")["reusable"])
        self.assertEqual(self.memory("recall", {"space": "store"})["recent"][0]["best"], 5)
