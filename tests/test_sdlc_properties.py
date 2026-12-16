"""Randomized invariants of the SDLC engine: metric tiers, lifecycle checkpoints and the stage machine."""

from __future__ import annotations

import importlib.util
import random
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(name: str, path: Path) -> object:
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


engine = load("sdlc_engine", ROOT / "plugins/sdlc/skills/sdlc/scripts/sdlc.py")
playbook = load("sdlc_playbook_fixture", ROOT / "tests/test_sdlc_playbook.py")

START = "<!-- sdlc:lifecycle:start -->"
END = "<!-- sdlc:lifecycle:end -->"
LIFECYCLES = ("started", "ended", "interrupted", "error")
WORDS = ("Intent", "handoff", "verified", "blocked", "next", "step", "PLAN.md", "receipt", "stale", "owner")


def readings(rng: random.Random, count: int) -> list[float]:
    return [rng.gauss(100, 6) for _ in range(count)]


class MetricTierProperties(unittest.TestCase):
    def test_tier_never_decreases_as_the_latest_reading_rises(self) -> None:
        rng = random.Random(20261216)
        for _ in range(300):
            baseline = readings(rng, rng.randint(24, 60))
            latest = rng.uniform(70, 140)
            tiers = [engine.metric_tier(baseline + [latest + rise])["tier"] for rise in (0, 0.5, 4, 40)]
            self.assertEqual(sorted(tiers), tiers)

    def test_only_the_latest_reading_decides_the_point_estimate(self) -> None:
        rng = random.Random(20261217)
        for count in (24, 25, 100, 719, 720, 721, 900):
            baseline = readings(rng, count)
            low = engine.metric_tier(baseline + [1.0])
            high = engine.metric_tier(baseline + [10_000.0])
            self.assertEqual((low["mean"], low["sigma"]), (high["mean"], high["sigma"]))
            self.assertEqual((1.0, 10_000.0), (low["latest"], high["latest"]))

    def test_readings_older_than_thirty_days_cannot_change_the_classification(self) -> None:
        rng = random.Random(20261218)
        for _ in range(100):
            recent = readings(rng, 720) + [rng.uniform(90, 130)]
            ancient = readings(rng, rng.randint(1, 500)) + recent
            self.assertEqual(engine.metric_tier(recent), engine.metric_tier(ancient))

    def test_sigma_tiers_bound_the_latest_reading(self) -> None:
        rng = random.Random(20261219)
        for _ in range(400):
            values = readings(rng, rng.randint(24, 80)) + [rng.uniform(60, 160)]
            result = engine.metric_tier(values)
            margin = result["latest"] - result["mean"]
            self.assertIn(result["tier"], (0, 1, 2, 3))
            self.assertEqual(result["tier"] == 3, margin > 3 * result["sigma"])
            if result["tier"] == 1:
                self.assertGreater(margin, result["sigma"])

    def test_a_flat_series_is_never_an_incident(self) -> None:
        for count in (25, 200, 721):
            self.assertEqual(0, engine.metric_tier([7.5] * count)["tier"])


class LifecycleCheckpointProperties(unittest.TestCase):
    def body(self, rng: random.Random) -> str:
        lines = [" ".join(rng.choice(WORDS) for _ in range(rng.randint(1, 6))) for _ in range(rng.randint(0, 12))]
        return "\n".join(lines)

    def lifecycle_of(self, text: str) -> str:
        status = text.split("Status: ", 1)[1]
        return next(name for name in LIFECYCLES if name in status)

    def test_a_checkpoint_keeps_one_block_and_the_surrounding_text(self) -> None:
        rng = random.Random(20261220)
        for _ in range(300):
            head, tail = self.body(rng), self.body(rng)
            text = head if rng.random() < 0.5 else f"{head}\n{START}\nold status\n{END}\n{tail}"
            first = engine.checkpoint_text(text, rng.choice(LIFECYCLES), "turn-1", "2026-12-16T00:00:00Z")
            second = engine.checkpoint_text(first, rng.choice(LIFECYCLES), "turn-2", "2026-12-16T01:00:00Z")
            for result, turn in ((first, "turn-1"), (second, "turn-2")):
                self.assertEqual((1, 1), (result.count(START), result.count(END)))
                self.assertLess(result.index(START), result.index(END))
                self.assertIn(f"Turn: {turn}", result)
            repeated = engine.checkpoint_text(second, self.lifecycle_of(second), "turn-2", "2026-12-16T01:00:00Z")
            self.assertEqual(second, repeated)
            self.assertTrue(second.startswith(head if START in text else head.rstrip("\n") + "\n\n"))
            expected_tail = tail if START in text else ""
            self.assertEqual(expected_tail.lstrip("\n"), second.split(END, 1)[1].lstrip("\n"))

    def test_malformed_markers_are_rejected_instead_of_repaired(self) -> None:
        for text in (
            f"{START}\n{START}\n{END}\n",
            f"{END}\n{START}\n",
            f"{START}\n",
            f"{END}\n",
            f"a {START} b\n{END}\n",
        ):
            with self.subTest(text=text), self.assertRaises(ValueError):
                engine.checkpoint_text(text, "started", "turn", "2026-12-16T00:00:00Z")


class StageMachineModel(unittest.TestCase):
    """A random walk over engine commands must follow the documented stage rules."""

    def test_random_command_sequences_follow_the_documented_rules(self) -> None:
        fixture = playbook.PlaybookTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        fixture.prepare()
        rng = random.Random(20261221)
        stages = engine.STAGES
        stage, fresh, dirty, history = 0, set(), False, []
        visited, refused = {stages[0]}, 0

        def progress() -> tuple[str, dict | None]:
            if stage <= 3:
                return "advance", None
            if stage == 4 and not {"check", "eval"} <= fresh:
                return ("check" if "check" not in fresh else "eval"), None
            if stage == 5 and "review" not in fresh:
                return "review", None
            if stage == 6 and "deploy" not in fresh:
                return "deploy", {"environment": "dev"}
            if stage == 7:
                return "rewind", {"stage": stages[rng.randrange(0, 7)]}
            return "advance", None

        for step in range(120):
            # Fourteen progress-only steps out of every forty carry a complete
            # intent-to-maintain chain; the rest explore failures and rewinds.
            burst = step % 40 < 14
            if step % 40 == 0 and dirty:
                action, args = "commit", None
            elif burst or rng.random() < 0.55:
                action, args = progress()
            else:
                action = rng.choice(
                    ("advance", "advance", "check", "eval", "review", "deploy", "mutate", "commit", "rewind")
                )
                if action == "deploy":
                    args = {"environment": "dev"}
                elif action == "rewind":
                    args = {"stage": stages[rng.randrange(0, 7)]}
                else:
                    args = None
            if action == "advance":
                expected = (
                    stage <= 3
                    or (stage == 4 and {"check", "eval"} <= fresh)
                    or (stage == 5 and {"check", "eval", "review"} <= fresh)
                    or (stage == 6 and "deploy" in fresh)
                )
                if expected:
                    stage += 1
            elif action == "rewind":
                expected = stages.index(args["stage"]) < stage
                if expected:
                    stage, fresh = stages.index(args["stage"]), set()
            elif action in ("check", "eval"):
                expected = stage in (3, 4, 5, 6)
                if expected:
                    fresh = fresh - {"review", "deploy"} | {action}
            elif action == "review":
                expected = stage in (3, 4, 5, 6) and {"check", "eval"} <= fresh
                if expected:
                    fresh = fresh - {"deploy"} | {"review"}
            elif action == "deploy":
                expected = stage == 6 and not dirty and {"check", "eval", "review"} <= fresh
                if expected:
                    fresh = fresh | {"deploy"}
            elif action == "mutate":
                expected = True
                (fixture.cwd / "code.txt").write_text(f"before\nstep {step}\n")
                dirty, fresh = True, set()
            else:
                expected = True
                fixture.commit()
                dirty, fresh = False, set()
            history.append(f"{step}:{action}")
            if action in ("mutate", "commit"):
                continue
            try:
                result = fixture.cli(action, args, passed=expected)
            except AssertionError as error:
                self.fail(f"step {step} {action} {args or ''} expected passed={expected} after {history[-6:]}: {error}")
            if expected:
                visited.add(stages[stage])
                self.assertEqual(stages[stage], result["stage"], history[-6:])
            else:
                refused += 1
        # A walk that never leaves the first stages or never meets a refusal proves nothing.
        self.assertEqual(set(stages), visited, history)
        self.assertGreater(refused, 10, history)


if __name__ == "__main__":
    unittest.main()
