"""Bounded, single-file program search. Only the explicit CLI runs a trusted judge."""

import argparse
import fcntl
import hashlib
import json
import sqlite3
import subprocess
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "decide/scripts"))
import policy
from contract import OPTION, PLAN, RUN, TOOLS, number, obj, validate
from memory import DEFAULT_DB, encode, execute

START = TOOLS["start"][1]["properties"]
SPEC = obj(
    {
        **{k: v for k, v in PLAN.items() if k not in ("options", "limit", "weights")},
        **RUN,
        "target": START["target"],
        "max_trials": START["max_trials"],
        "timeout": {"type": "integer", "minimum": 1, "maximum": 3600},
    },
    *RUN,
    "topic",
    "goal",
    "metric",
    "direction",
    "protocol",
    "max_trials",
    "timeout",
)
RESULT = obj(
    {
        "value": number("Observed metric"),
        "checks": {"type": "object", "additionalProperties": {"type": "boolean"}},
        "trace": {"type": "string", "minLength": 1, "maxLength": 600},
    },
    "value",
    "checks",
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(lab, state):
    with NamedTemporaryFile(mode="w", dir=lab, encoding="utf-8", delete=False) as handle:
        handle.write(encode(state))
    Path(handle.name).replace(lab / "state.json")


def verify(lab, state):
    if digest(lab / "judge.py") != state["judge"] or digest(lab / "spec.json") != state["spec"]:
        raise ValueError("Evaluation protocol changed. Start a new run.")
    for item in [state["baseline"], state["best"]]:
        if digest(lab / item["file"]) != item["sha256"]:
            raise ValueError("Retained source changed. Restore it before proceeding.")


def measure(lab, spec, source, split):
    """A broken judge or missing result cannot be attributed to the proposed edit."""
    fingerprint = digest(source)
    try:
        reply = subprocess.run(
            [sys.executable, "-I", "-B", str(lab / "judge.py"), str(source), split],
            timeout=spec["timeout"],
            capture_output=True,
            check=True,
        )
        result = json.loads(reply.stdout)
        validate(RESULT, result)
        if set(result["checks"]) != set(spec.get("guards", [])):
            raise ValueError("Expected the frozen checks")
    except (subprocess.SubprocessError, ValueError, RecursionError) as exc:
        result = {"error": type(exc).__name__}
    if digest(source) != fingerprint:
        raise ValueError("The evaluated source changed during measurement.")
    return {"file": source.name, "sha256": fingerprint, **result}


def initialize(args):
    lab = args.lab
    raw = args.spec.read_bytes()
    spec = json.loads(raw)
    validate(SPEC, spec)
    if len(spec["run"]) > 76:
        raise ValueError("Leave room for a step suffix in the run ID")
    for key in ("guards", "tags"):
        if len(set(spec.get(key, []))) != len(spec.get(key, [])):
            raise ValueError(f"Duplicate {key}")
    lab.mkdir(mode=0o700, parents=True, exist_ok=False)
    (lab / ".gitignore").write_text("*\n")
    (lab / "spec.json").write_bytes(raw)
    (lab / "judge.py").write_bytes(args.judge.read_bytes())
    baseline = lab / ("baseline" + args.source.suffix)
    baseline.write_bytes(args.source.read_bytes())
    state = {
        "spec": digest(lab / "spec.json"),
        "judge": digest(lab / "judge.py"),
        "db": str(args.db),
        "status": "active",
        "trials": [],
    }
    result = measure(lab, spec, baseline, "train")
    if "error" in result or not all(result["checks"].values()):
        raise ValueError("No valid passing baseline. Check the judge in a fresh lab.")
    state.update(baseline=result, best=result)
    verify(lab, state)
    if policy.reached(spec, result["value"]):
        state["status"] = "baseline_met"
    save(lab, state)
    return state


def training_plan(spec, state, options):
    # A change of evaluator or time limit starts a separate training cohort.
    protocol = hashlib.sha256(encode([spec["protocol"], state["judge"], spec["timeout"]]).encode()).hexdigest()
    return {**{k: v for k, v in spec.items() if k in PLAN}, "protocol": protocol, "options": options}


def trial(args, spec, state):
    if state["status"] != "active":
        raise ValueError("Training closed. Finalize or start a new run.")
    option = json.loads(args.option.read_bytes())
    validate(OPTION, option)
    if "blocked" in option:
        raise ValueError("Cannot execute a blocked option")
    lab = args.lab
    step = len(state["trials"]) + 1
    best = state["best"]
    extension = Path(best["file"]).suffix
    if args.source.suffix != extension:
        raise ValueError("Keep the source file extension fixed")
    code = args.source.read_bytes()
    fingerprint = hashlib.sha256(code).hexdigest()
    if any(r["sha256"] == fingerprint for r in [state["baseline"], *state["trials"]]):
        raise ValueError("This source has already been evaluated")
    source = lab / f"trial-{step}{extension}"
    interrupted = source.exists()
    if interrupted and digest(source) != fingerprint:
        raise ValueError("An interrupted step exists. Retry that candidate.")
    if not interrupted:
        source.write_bytes(code)

    # Each new hypothesis gets a pre-outcome prediction in the shared decision ledger.
    identity = {"space": spec["space"], "run": f"{spec['run']}.{step}"}
    plan = {
        **training_plan(spec, state, [option]),
        **identity,
        "max_trials": 1,
        "baseline": best["value"],
        "baseline_evidence": f"parent={best['sha256']} candidate={fingerprint}",
    }
    opened = execute("start", plan, args.db)
    if opened["replayed"] and opened["state"]["status"] != "active":
        # SQLite may have committed just before the process stopped. Recover only
        # a matching snapshot and plan, without running the judge a second time.
        if not interrupted or opened["state"]["status"] != "budget_spent":
            raise ValueError("Run ID already used. Inspect the run with resume.")
        event = execute("resume", identity, args.db)["trials"][0]
        result = {"file": source.name, "sha256": fingerprint}
        result.update({k: v for k, v in event["input"].items() if k in ("value", "checks")})
    else:
        result = measure(lab, spec, source, "train")
        verify(lab, state)
        request = {
            **identity,
            "step": 1,
            "strategy": option["id"],
            "source": "measurement",
            "evidence": f"train sha256={fingerprint}",
        }
        if "error" in result:
            request.update(outcome="inconclusive", lesson=result["error"])
        else:
            request.update(
                outcome="measured",
                value=result["value"],
                checks=result["checks"],
                lesson=f"Training {best['value']} -> {result['value']}. {option['plan']}"[:240],
            )
        event = execute("record", request, args.db)["trial"]
    state["trials"].append(
        {
            **result,
            **identity,
            "strategy": option["id"],
            "parent": best["sha256"],
            "status": event["status"],
            "reasons": event["reasons"],
        }
    )
    if event["status"] == "keep":
        state["best"] = result
    if policy.reached(spec, state["best"]["value"]):
        state["status"] = "target_reached"
    elif step >= spec["max_trials"]:
        state["status"] = "budget_spent"
    save(lab, state)
    if state["status"] != "active":
        finalize(lab, spec, state)


def finalize(lab, spec, state):
    if state["status"] in ("promoted", "rejected", "sealed", "baseline_met"):
        return
    # Seal before disclosing any holdout feedback, even when evaluation fails.
    state["status"] = "sealed"
    save(lab, state)
    original = lab / state["baseline"]["file"]
    best = lab / state["best"]["file"]
    accepted = False
    if best != original:
        before = measure(lab, spec, original, "holdout")
        after = measure(lab, spec, best, "holdout")
        verify(lab, state)
        state["holdout"] = {"baseline": before, "candidate": after}
        if "error" not in before and "error" not in after and all(before["checks"].values()):
            status, reasons, _ = policy.evaluate(spec, before["value"], {**after, "outcome": "measured"})
            state["holdout"]["reasons"] = reasons
            accepted = status == "keep"
    if accepted:
        winner = lab / ("winner" + best.suffix)
        with winner.open("xb") as f:
            f.write(best.read_bytes())
        state["winner"] = winner.name
    state["status"] = "promoted" if accepted else "rejected"
    save(lab, state)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lab", type=Path, required=True)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    commands = parser.add_subparsers(dest="action", required=True)
    init = commands.add_parser("init")
    for field in ("spec", "source", "judge"):
        init.add_argument(field, type=Path)
    commands.add_parser("rank").add_argument("options", type=Path)
    step = commands.add_parser("trial")
    step.add_argument("option", type=Path)
    step.add_argument("source", type=Path)
    commands.add_parser("status")
    commands.add_parser("finalize")
    args = parser.parse_args()
    args.lab = args.lab.resolve()
    args.db = args.db.expanduser().resolve()
    if args.action == "init":
        return initialize(args)
    with (args.lab / "state.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state = json.loads((args.lab / "state.json").read_bytes())
        verify(args.lab, state)
        if str(args.db) != state["db"]:
            raise ValueError("Resume with the original --db path")
        spec = json.loads((args.lab / "spec.json").read_bytes())
        if args.action == "rank":
            options = json.loads(args.options.read_bytes())
            return execute("rank", training_plan(spec, state, options), args.db)
        if args.action == "trial":
            trial(args, spec, state)
        if args.action == "finalize":
            finalize(args.lab, spec, state)
        return state


if __name__ == "__main__":
    try:
        print(encode(main()))
    except (ValueError, OSError, sqlite3.Error) as exc:
        sys.exit(str(exc))
