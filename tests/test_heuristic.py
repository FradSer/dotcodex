"""Behavior of the Heuristic ranking policy, local ledger and installed tools."""

import json
import math
import sqlite3
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from plugins.heuristic.examples import benchmark

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins/heuristic"
SKILL = PLUGIN / "skills/decide"

# Exercise the same sibling imports as the CLI without modifying other plugins' import paths.
with patch.object(sys, "path", [str(SKILL / "scripts"), *sys.path]), patch.dict(sys.modules):
    import memory
    from policy import calibrate


def option(key, prior, **kwargs):
    return {
        "id": key,
        "plan": f"Try {key}",
        "scores": {
            "success": prior,
            "fit": 80,
            "maintainability": 80,
            "efficiency": 80,
            "safety": 80,
        },
        **kwargs,
    }


def plan(**extra):
    return {
        "space": "shop",
        "topic": "checkout",
        "goal": "Reduce latency",
        "metric": "p95-ms",
        "protocol": "orders-v1",
        "direction": "min",
        "options": [option("batch", 80), option("cache", 75)],
        **extra,
    }


def run(**extra):
    return {
        **plan(),
        "run": "r1",
        "baseline": 100,
        "max_trials": 2,
        "baseline_evidence": "before: benchmark 100 ms",
        **extra,
    }


ID = {"space": "shop", "run": "r1"}
SPACE = {"space": "shop"}


def record(**extra):
    return {
        **ID,
        "step": 1,
        "strategy": "batch",
        "outcome": "measured",
        "value": 120,
        "source": "measurement",
        "evidence": "test run",
        **extra,
    }


class HeuristicDecisions(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "memory.sqlite3"
        self.time = 1800000000

    def call(self, tool, data):
        return memory.execute(tool, data, self.path, clock=lambda: self.time)

    def test_read_only_cold_start(self):
        self.assertEqual(self.call("recall", SPACE)["recent"], [])
        rank = self.call("rank", plan())
        self.assertEqual(rank["recommended"], "batch")
        self.assertEqual(rank["ranking"][1]["score"], 78.25)
        self.assertFalse(self.path.exists())

    def test_tie_breaks_on_maintainability(self):
        a, b = option("old", 80), option("new", 80)
        b["scores"]["maintainability"] = 82
        b["scores"]["efficiency"] = 76
        self.assertEqual(self.call("rank", plan(options=[a, b]))["recommended"], "new")

    def test_custom_weights_and_learning_respect_user_preferences(self):
        weights = dict(success=0, fit=0, maintainability=1, efficiency=0, safety=0)
        self.call("start", run())
        self.call("record", record())
        result = self.call("rank", plan(weights=weights))
        self.assertEqual(result["recommended"], "batch")
        self.assertEqual(result["ranking"][0]["memory_delta"], 0)

    def test_eligibility_precedes_ranking(self):
        options = [option("x", 100, blocked="incompatible"), option("y", 99, cost=3), option("z", 20, cost=1)]
        initial = self.call("start", run(limit=2, options=options))["state"]
        self.assertEqual(initial["recommended"], "z")
        self.assertEqual(len(initial["blocked"]), 2)
        with self.assertRaises(ValueError):
            self.call("record", record(strategy="x", override="test", cost=1))
        result = self.call("record", record(strategy="z", value=10, cost=3))
        self.assertIn("actual_cost_exceeds_limit", result["trial"]["reasons"])
        self.assertEqual(result["state"]["status"], "exhausted")
        self.assertEqual(result["state"]["best"], 100)

    def test_all_blocked(self):
        state = self.call("start", run(options=[option("x", 98, blocked="no")]))["state"]
        self.assertEqual(state["status"], "exhausted")
        self.assertIsNone(state["recommended"])

    def test_false_guard_vetoes_gain(self):
        self.call("start", run(guards=["tests"]))
        for checks in ({}, {"other": True}, {"tests": 1}):
            with self.assertRaises(ValueError):
                self.call("record", record(checks=checks))
        result = self.call("record", record(value=1, checks={"tests": False}))
        self.assertEqual(result["trial"]["status"], "discard")
        self.assertEqual(result["state"]["best"], 100)

    def test_paired_evidence_copied_into_a_decision_does_not_grant_runner_ownership(self):
        evidence = f"parent={'a' * 64} candidate={'b' * 64} lab={'c' * 32}"
        self.call("start", run(baseline_evidence=evidence))
        self.assertEqual(self.call("record", record(value=95))["trial"]["status"], "keep")

    def test_threshold_at_decimal_boundary(self):
        self.call("start", run(baseline=0.3, min_gain=0.1))
        self.assertEqual(self.call("record", record(value=0.2))["trial"]["status"], "keep")

    def test_small_gain_and_tie_do_not_advance(self):
        self.call("start", run(min_gain=2))
        self.assertEqual(self.call("record", record(value=99))["trial"]["reasons"], ["below_min_gain"])
        event = self.call("record", record(step=2, strategy="cache", value=100))
        self.assertEqual(event["trial"]["status"], "discard")
        self.assertEqual(event["state"]["best"], 100)

    def test_maximize_compares_to_best_not_original(self):
        self.call("start", run(direction="max"))
        event = self.call("record", record(value=130))
        self.assertEqual(event["trial"]["status"], "keep")
        second = self.call("record", record(step=2, strategy="cache", value=118))
        self.assertEqual(second["trial"]["gain"], -12)
        self.assertEqual(second["state"]["best"], 130)
        self.assertEqual(second["state"]["best_strategy"], "batch")

    def test_target_on_baseline_or_after_trial(self):
        state = self.call("start", run(target=100))["state"]
        self.assertEqual(state["status"], "target_reached")
        self.call("start", run(run="r2", target=10))
        state = self.call("record", record(run="r2", value=10))["state"]
        self.assertEqual(state["status"], "target_reached")
        self.assertIsNone(state["recommended"])

    def test_limited_run_cannot_overrun(self):
        self.call("start", run(max_trials=1))
        self.assertEqual(self.call("record", record())["state"]["status"], "budget_spent")
        with self.assertRaises(ValueError):
            self.call("record", record(step=2, strategy="cache"))

    def test_learning_changes_rank_in_new_connection(self):
        self.call("start", run())
        self.call("record", record(lesson="more overhead"))
        rank = self.call("rank", plan())
        self.assertEqual(rank["recommended"], "cache")
        learned = rank["ranking"][1]
        self.assertEqual(learned["success_after"], 64)
        self.assertAlmostEqual(learned["memory_delta"], -5.6)
        self.assertEqual(learned["memory"]["references"][0]["run"], "r1")
        self.assertEqual(self.call("recall", SPACE)["recent"][0]["lessons"][0]["note"], "more overhead")

    def test_history_isolation(self):
        self.call("start", run())
        self.call("record", record())
        for other in (
            plan(space="other"),
            plan(topic="other"),
            plan(direction="max"),
            plan(metric="mean-ms"),
            plan(protocol="v2"),
            plan(min_gain=2),
            plan(guards=["check"]),
            plan(tags=["uncorrelated"]),
            plan(limit=2, options=[option("batch", 80, cost=1)]),
        ):
            with self.subTest(plan=other):
                self.assertEqual(self.call("rank", other)["ranking"][0]["memory"]["trials"], 0)
        self.assertFalse(self.call("recall", {"space": "other"})["recent"])
        with self.assertRaises(ValueError):
            self.call("resume", dict(ID, space="other"))

    def test_matching_cohort_even_if_guard_order_changes(self):
        options = [option("batch", 80, cost=2)]
        self.call("start", run(guards=["a", "b"], limit=2, options=options))
        self.call("record", record(cost=2, checks={"a": True, "b": True}))
        rank = self.call("rank", plan(guards=["b", "a"], limit=2.0, options=options))
        self.assertEqual(rank["ranking"][0]["memory"]["trials"], 1)

    def test_time_decay_and_partial_match(self):
        self.call("start", run(tags=["a", "b"]))
        self.call("record", record())
        self.time += 90 * 86400
        rank = self.call("rank", plan(tags=["b"]))
        self.assertEqual(rank["ranking"][0]["memory"]["effective_trials"], 0.25)
        self.time += 90 * 86400 * 12
        self.assertEqual(self.call("rank", plan(tags=["a", "b"]))["recommended"], "batch")

    def test_newer_positive_evidence_recovers(self):
        rows = [
            dict(tags=[], stamp=0, status="discard", run="r1", step=1),
            dict(tags=[], stamp=90 * 86400, status="keep", run="r2", step=1),
        ]
        probability, evidence = calibrate(50, [], rows, 90 * 86400)
        self.assertGreater(probability, 50)
        self.assertEqual(evidence["references"][0]["run"], "r2")

    def test_crash_versus_environment_failure(self):
        self.call("start", run())
        crash = record(outcome="crash")
        with self.assertRaises(ValueError):
            self.call("record", crash)
        del crash["value"]
        self.call("record", crash)
        self.call("record", dict(crash, step=2, strategy="cache", outcome="inconclusive"))
        rank = self.call("rank", plan())
        self.assertEqual([r["memory"]["trials"] for r in rank["ranking"]], [0, 1])
        self.assertEqual(self.call("review", SPACE)["counts"]["inconclusive"], 1)

    def test_repeat_and_conflict(self):
        first = self.call("start", run())
        self.assertEqual(first["state"], self.call("start", run())["state"])
        with self.assertRaises(ValueError):
            self.call("start", run(baseline=90))
        self.call("record", record())
        self.assertTrue(self.call("record", record())["replayed"])
        for conflicting in (record(value=98), record(step=3), record(step=2)):
            with self.assertRaises(ValueError):
                self.call("record", conflicting)
        self.assertEqual(len(self.call("resume", ID)["trials"]), 1)

    def test_override_needed_and_retained(self):
        self.call("start", run())
        with self.assertRaises(ValueError):
            self.call("record", record(strategy="cache"))
        self.call("record", record(strategy="cache", override="operator preference", source="human"))
        event = self.call("resume", ID)["trials"][0]
        self.assertEqual(event["recommendation"], "batch")
        self.assertEqual(event["input"]["override"], "operator preference")

    def test_stopping_and_invalidating(self):
        self.call("start", run())
        self.call("record", record())
        self.call("finish", dict(ID, step=2, reason="deadline"))
        self.assertEqual(self.call("rank", plan())["recommended"], "cache")
        self.call("finish", dict(ID, step=2, reason="bad benchmark", invalidate=True))
        self.assertEqual(self.call("rank", plan())["recommended"], "batch")
        self.assertEqual(self.call("recall", SPACE)["recent"], [])
        self.assertEqual(len(self.call("resume", ID)["trials"]), 1)
        self.assertEqual(self.call("review", SPACE)["counts"]["discard"], 0)

    def test_prediction_audit_uses_frozen_scores(self):
        self.call("start", run())
        self.call("record", record())
        self.assertIsNone(self.call("review", SPACE)["brier_prior"])
        self.call("start", run(run="r2"))
        self.call("record", record(run="r2", override="retest"))
        audit = self.call("review", SPACE)
        self.assertEqual(audit["evaluated_with_history"], 1)
        self.assertAlmostEqual(audit["brier_prior"], 0.64)
        self.assertAlmostEqual(audit["brier_calibrated"], 0.4096)

    def test_export_and_scoped_forget(self):
        self.call("start", run())
        self.call("record", record())
        self.call("start", run(space="other"))
        blob = memory.export_space("shop", self.path)
        self.assertEqual(len(json.loads(json.dumps(blob))["runs"][0]["trials"]), 1)
        with self.assertRaises(ValueError):
            memory.forget("shop", "other", self.path)
        self.assertEqual(memory.forget("shop", "shop", self.path)["removed_runs"], 1)
        self.assertFalse(self.call("recall", SPACE)["recent"])
        self.assertTrue(self.call("recall", {"space": "other"})["recent"])
        self.call("start", run())
        self.assertEqual(self.call("resume", ID)["trials"], [])

    def test_bad_input_rejected_without_writes(self):
        for bad in (
            run(space="../oops"),
            run(options=[]),
            run(options=[option("bad", math.nan)]),
            run(direction="minimize"),
            run(tags=["x", "x"]),
            run(max_trials=True),
            run(options=[option("a", 1), option("a", 1)]),
            run(baseline=math.inf),
            run(baseline_evidence=" "),
            run(limit=4),
            run(new_score=81),
            run(weights={k: 0 for k in option("a", 1)["scores"]}),
        ):
            with self.subTest(plan=bad), self.assertRaises(ValueError):
                self.call("start", bad)
        self.assertFalse(self.path.exists())


class HeuristicTools(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "中文 project"
        self.folder.mkdir()
        self.path = self.folder / "memory.sqlite3"
        self.cmd = [sys.executable, "-B", str(benchmark.CLI), "--db", str(self.path)]

    def cli(self, name, payload):
        return json.loads(subprocess.check_output(self.cmd + [name], input=json.dumps(payload).encode()))

    def rpc(self, *messages):
        raw = "\n".join(m if isinstance(m, str) else json.dumps({"jsonrpc": "2.0", **m}) for m in messages)
        result = subprocess.check_output(self.cmd + ["serve"], input=(raw + "\n").encode(), timeout=10)
        return [json.loads(line) for line in result.splitlines()]

    def test_real_benchmark(self):
        with redirect_stdout(StringIO()):
            before, after, rounds, review = benchmark.experiment(self.folder)
        self.assertEqual(before["recommended"], "amount-index")
        self.assertEqual(after["recommended"], "customer-index")
        self.assertEqual([trial["status"] for trial in rounds[0]["trials"]], ["discard", "keep"])
        self.assertEqual(len(rounds[1]["trials"]), 1)
        self.assertLess(review["brier_calibrated"], review["brier_prior"])

    def test_human_feedback_on_editorial_decision(self):
        article = json.loads((PLUGIN / "examples/editorial.json").read_text(encoding="utf-8"))
        rank = self.cli("rank", article)
        self.assertEqual(rank["blocked"][0]["id"], "interactive-guide")
        self.assertEqual(rank["recommended"], "checklist")
        self.assertFalse(self.path.exists())
        self.cli("start", dict(article, run="readers", baseline=3, baseline_evidence="3 of 5", max_trials=2, target=5))
        result = self.cli(
            "record",
            dict(
                space=article["space"],
                run="readers",
                step=1,
                strategy="checklist",
                source="human",
                evidence="5 of 5",
                value=5,
                outcome="measured",
                cost=20,
                checks={"all-conditions-preserved": True},
            ),
        )
        self.assertEqual(result["state"]["status"], "target_reached")
        self.assertGreater(self.cli("rank", article)["ranking"][0]["memory_delta"], 0)

    def test_cross_process_history_and_admin(self):
        self.cli("start", run())
        self.cli("record", record())
        self.assertEqual(self.cli("rank", plan())["recommended"], "cache")
        self.assertTrue(self.path.is_file())
        exported = json.loads(subprocess.check_output(self.cmd + ["export", "shop"]))
        self.assertEqual(len(exported["runs"]), 1)
        self.assertNotEqual(
            subprocess.run(self.cmd + ["forget", "shop", "--confirm", "different"], capture_output=True).returncode, 0
        )
        subprocess.check_output(self.cmd + ["forget", "shop", "--confirm", "shop"])
        self.assertEqual(self.cli("rank", plan())["recommended"], "batch")

    def test_concurrent_retries(self):
        self.cli("start", run())
        with ThreadPoolExecutor(max_workers=5) as executor:
            replies = list(executor.map(lambda _: self.cli("record", record()), range(5)))
        self.assertEqual(sum(not reply["replayed"] for reply in replies), 1)
        self.assertEqual(len(self.cli("resume", ID)["trials"]), 1)
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        db.close()

    def test_stdio_mcp(self):
        replies = self.rpc(
            {"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
            {"method": "notifications/initialized"},
            {"id": 2, "method": "tools/list"},
            {"id": 3, "method": "tools/call", "params": {"name": "start", "arguments": run()}},
            {"id": 4, "method": "tools/call", "params": {"name": "record", "arguments": record()}},
            {"id": 5, "method": "tools/call", "params": {"name": "rank", "arguments": plan()}},
        )
        self.assertEqual([r["id"] for r in replies], [1, 2, 3, 4, 5])
        self.assertEqual(replies[0]["result"]["protocolVersion"], "2025-06-18")
        names = {tool["name"] for tool in replies[1]["result"]["tools"]}
        self.assertEqual(names, {"recall", "rank", "start", "record", "resume", "finish", "review"})
        self.assertEqual(replies[-1]["result"]["structuredContent"]["recommended"], "cache")
        self.assertEqual(len(self.cli("resume", ID)["trials"]), 1)

    def test_mcp_rejects_invalid_operations_and_recovers(self):
        replies = self.rpc(
            "not JSON",
            {"id": 1, "method": "tools/call", "params": {"name": "forget", "arguments": SPACE}},
            {"id": 2, "method": "tools/call", "params": {"name": "rank", "arguments": SPACE}},
            {"id": 3, "method": "tools/call", "params": {"name": "recall", "arguments": SPACE}},
            {"id": 4, "method": "ping"},
        )
        self.assertEqual(replies[0]["error"]["code"], -32700)
        self.assertEqual(replies[1]["error"]["code"], -32602)
        self.assertTrue(replies[2]["result"]["isError"])
        self.assertFalse(replies[3]["result"]["isError"])
        self.assertEqual(replies[4]["result"], {})
        self.assertFalse(self.path.exists())

    def test_plugin_wiring(self):
        manifest = json.loads((PLUGIN / ".codex-plugin/plugin.json").read_text())
        self.assertEqual(manifest["interface"]["displayName"], "Heuristic")
        self.assertEqual(manifest["version"], subprocess.check_output(self.cmd + ["--version"]).decode().strip())
        self.assertTrue((PLUGIN / manifest["interface"]["logo"]).is_file())

        # A relative cwd anchors the server at the installed package, independent of the user's project.
        mcp = json.loads((PLUGIN / manifest["mcpServers"]).read_text())["mcpServers"]["heuristic"]
        self.assertEqual(mcp["command"], "python3")
        self.assertEqual(mcp["cwd"], "./")
        self.assertEqual(PLUGIN / mcp["args"][-2], benchmark.CLI)
        request = {"jsonrpc": "2.0", "method": "tools/list", "id": 1}
        reply = subprocess.check_output(
            [mcp["command"], *mcp["args"]], input=json.dumps(request).encode(), timeout=10, cwd=PLUGIN / mcp["cwd"]
        )
        self.assertEqual(len(json.loads(reply)["result"]["tools"]), 7)
