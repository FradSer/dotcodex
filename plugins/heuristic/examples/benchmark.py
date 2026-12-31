"""Run real SQLite measurements in isolated databases and replay across processes."""

import json
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills/decide"
CLI = SKILL / "scripts/heuristic.py"
QUERY = "SELECT SUM(amount) FROM orders WHERE customer = 23 AND amount >= 200"
ROWS = [(i % 128, (37 * i) % 1000) for i in range(8192)]
EXPECTED = sum(amount for customer, amount in ROWS if customer == 23 and amount >= 200)
INDEX = {
    "baseline": None,
    "amount-index": "CREATE INDEX idx ON orders(amount)",
    "customer-index": "CREATE INDEX idx ON orders(customer)",
}


def measure(strategy):
    # Fresh copies avoid leaking one candidate's index into the next evaluation.
    db = sqlite3.connect(":memory:")
    steps = 0

    def tick():
        nonlocal steps
        steps += 1
        return 0

    try:
        db.execute("CREATE TABLE orders (customer INTEGER NOT NULL, amount INTEGER NOT NULL)")
        db.executemany("INSERT INTO orders VALUES (?,?)", ROWS)
        if INDEX[strategy]:
            db.execute(INDEX[strategy])
        db.set_progress_handler(tick, 1)
        result = db.execute(QUERY).fetchone()[0]
        return steps, result
    finally:
        db.close()


def experiment(directory):
    path = str(Path(directory) / "benchmark.sqlite3")
    plan = json.loads((SKILL / "references/plan.json").read_text(encoding="utf-8"))
    plan["protocol"] += "-" + sqlite3.sqlite_version

    def call(tool, **data):
        # Each process starts without a conversation or an in-memory cache.
        cmd = [sys.executable, "-B", str(CLI), "--db", path, tool]
        return json.loads(subprocess.check_output(cmd, input=json.dumps(data).encode()))

    def summary(ranking):
        return {item["id"]: item["score"] for item in ranking["ranking"]}

    before = call("rank", **plan)
    print("首次排序", summary(before))
    rounds = []
    for number in (1, 2):
        baseline, result = measure("baseline")
        if result != EXPECTED:
            raise RuntimeError("Baseline returned an incorrect sum")
        print(f"第 {number} 轮基线 {baseline} 条指令，正确合计 {result}")
        run = {"space": plan["space"], "run": f"sqlite-{number}"}
        state = call(
            "start",
            **plan,
            run=run["run"],
            baseline=baseline,
            target=1000,
            baseline_evidence=f"SQLite {sqlite3.sqlite_version}, total={result}",
            max_trials=2,
        )["state"]
        while state["status"] == "active":
            strategy = state["recommended"]
            steps, result = measure(strategy)
            response = call(
                "record",
                **run,
                step=state["next_step"],
                strategy=strategy,
                outcome="measured",
                value=steps,
                source="measurement",
                checks={"correct-total": result == EXPECTED},
                evidence=f"SQLite progress handler, {steps} VM steps, sum={result}",
            )
            print(f"  {strategy}  {steps} 条指令  {response['trial']['status']}")
            state = response["state"]
        rounds.append(call("resume", **run))
        if number == 1:
            after = call("rank", **plan)
            print("新进程使用同一份输入重新排序", summary(after))
    report = call("review", space=plan["space"], topic=plan["topic"])
    print("有历史的验证次数", report["evaluated_with_history"])
    print("Brier 误差（越小越好）", report["brier_prior"], "→", report["brier_calibrated"])
    return before, after, rounds, report


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="heuristic-") as folder:
        experiment(folder)
