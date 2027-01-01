"""Bounded, single-file program search. Only the explicit CLI runs a trusted judge."""

import argparse
import ast
import fcntl
import hashlib
import json
import os
import re
import secrets
import sqlite3
import subprocess
import symtable
import sys
from decimal import Decimal
from pathlib import Path
from statistics import median
from tempfile import NamedTemporaryFile, TemporaryDirectory
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "decide/scripts"))
import policy
from contract import OPTION, PLAN, RUN, TOOLS, array, choice, number, obj, string, validate
from judge_guard import check_judge
from memory import (
    DEFAULT_DB,
    active_experiment,
    encode,
    execute,
    set_training_visibility,
    training_evidence,
    training_invalidated,
    training_protocol,
)

START = TOOLS["start"][1]["properties"]
PREVIOUS_PAIRED_RULE = "median-paired-v2"
PAIRED_RULE = "median-paired-v3"
INDEPENDENT_RULE = "median-independent-v1"
DISPERSION_RULE = "median-independent-v2"
CONFIRMATION_RULE = "median-independent-v3"
BALANCED_RULE = "median-independent-v4"
TAIL_RULE = "median-independent-v5"
RANGE_CREDIT_RULE = "median-independent-v6"
INDEPENDENT_RULES = (INDEPENDENT_RULE, DISPERSION_RULE, CONFIRMATION_RULE, BALANCED_RULE, TAIL_RULE, RANGE_CREDIT_RULE)
SPEC = obj(
    {
        **{k: v for k, v in PLAN.items() if k not in ("options", "limit", "weights")},
        **RUN,
        "target": START["target"],
        "max_trials": START["max_trials"],
        "repeats": {"type": "integer", "minimum": 1, "maximum": 31},
        "sampling": choice("paired", "independent"),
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
PROPOSALS = array(
    obj({"option": OPTION, "source": string(1_000_000, "Complete UTF-8 candidate")}, "option", "source"), 0, 32
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_snapshot(path, value):
    with NamedTemporaryFile(dir=path.parent, delete=False) as snapshot:
        temporary = Path(snapshot.name)
        try:
            snapshot.write(value)
            snapshot.flush()
            os.fsync(snapshot.fileno())
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def save(lab, state):
    write_snapshot(lab / "state.json", encode(state).encode())


def path_hash(lab):
    return hashlib.sha256(str(lab).encode()).hexdigest()


def verify(lab, state):
    if "measurement_rule" in state and state["measurement_rule"] not in (
        PREVIOUS_PAIRED_RULE,
        PAIRED_RULE,
        *INDEPENDENT_RULES,
    ):
        raise ValueError("Unknown repeated measurement rule. Use the original runner.")
    if "lab" in state and state["lab"] != path_hash(lab):
        raise ValueError("Use the original lab directory for this experiment.")
    if digest(lab / "judge.py") != state["judge"] or digest(lab / "spec.json") != state["spec"]:
        raise ValueError("Evaluation protocol changed. Start a new run.")
    for item in [state["baseline"], state["best"]]:
        if digest(lab / item["file"]) != item["sha256"]:
            raise ValueError("Retained source changed. Restore it before proceeding.")
    if "proposer" in state and digest(lab / "propose.py") != state["proposer"]:
        raise ValueError("Proposal script changed. Restore it before proceeding.")
    if "winner" in state and digest(lab / state["winner"]) != state["best"]["sha256"]:
        raise ValueError("Exported winner changed. Do not reuse it.")


def judge_environment() -> dict[str, str]:
    env = os.environ.copy()
    env.pop("HEURISTIC_HOLDOUT_SEED", None)
    env.pop("HEURISTIC_REPEAT_INDEX", None)
    return env


def validate_inputs(judge: bytes, timeout: int) -> None:
    """Check the final input data before staging any program. Keep judge diagnostics private."""
    code = """
import runpy, sys
try:
    valid = runpy.run_path("judge.py")["heuristic_validate_inputs"]()
except SystemExit:
    sys.exit(1)
sys.stdout.write("checked" if valid is True else "invalid")
"""
    with TemporaryDirectory(prefix="heuristic-inputs-") as directory:
        write_snapshot(Path(directory) / "judge.py", judge)
        try:
            reply = subprocess.run(
                [sys.executable, "-I", "-B", "-c", code],
                cwd=directory,
                env=judge_environment(),
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            raise ValueError("judge.py: heuristic_validate_inputs timed out before measurement.") from None
    if reply.returncode or reply.stdout != b"checked" or reply.stderr:
        raise ValueError(
            "judge.py: heuristic_validate_inputs must return True without output. "
            "Check the final inputs against the task preconditions and retry setup in the same lab."
        )


def reading(lab: Path, spec: dict, source: Path, split: str, index: int, seed: str | None) -> dict:
    """A broken judge or missing result cannot be attributed to the proposed edit."""
    env = judge_environment()
    if seed is not None:
        env["HEURISTIC_HOLDOUT_SEED"] = seed
    if spec.get("repeats", 1) > 1:
        env["HEURISTIC_REPEAT_INDEX"] = str(index)
    try:
        reply = subprocess.run(
            [sys.executable, "-I", "-B", str(lab / "judge.py"), str(source), split],
            env=env,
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
    return result


def measure(
    lab: Path, spec: dict, source: Path, split: str, seeds: list[str] | None = None, *, training: dict | None = None
) -> dict:
    """One decision per batch. A partial batch never supplies a score."""
    identity = {"file": source.name, "sha256": digest(source)}
    repeats = spec.get("repeats", 1)
    judge = lab / "judge.py"
    frozen = digest(judge) if repeats > 1 else None
    readings = []
    for index in range(repeats):
        if training is not None and repeats > 1:
            # Reserve the attempt before launch. An interruption must not buy another batch.
            training["pending"]["feedback"] = {"error": "InterruptedMeasurement", "measurements": index + 1}
            save(lab, training)
        result = reading(lab, spec, source, split, index, seeds[index] if seeds else None)
        if digest(source) != identity["sha256"]:
            raise ValueError("The evaluated source changed during measurement.")
        if repeats == 1:
            return {**identity, **result}
        if digest(judge) != frozen:
            raise ValueError("Evaluation protocol changed. Start a new run.")
        if "error" in result:
            return {**identity, **result, "measurements": index + 1}
        readings.append(result)

    samples = [r["value"] for r in readings]
    value = median(samples)
    checks = {key: all(r["checks"][key] for r in readings) for key in spec.get("guards", [])}
    result = {**identity, "value": value, "checks": checks, "measurements": repeats, "samples": samples}
    if split == "train":
        representative = next((r for r in readings if not all(r["checks"].values())), readings[samples.index(value)])
        if "trace" in representative:
            result["trace"] = representative["trace"]
    return result


def noise_floor(minimum: float, baseline: dict) -> float:
    """Use the observed baseline range in metric units, including decimal boundaries."""
    values = baseline["samples"]
    spread = Decimal(str(max(values))) - Decimal(str(min(values)))
    return max(minimum, float(spread))


class PairedBatch(NamedTuple):
    reference: Decimal
    shared: Decimal
    changes: list[Decimal]

    @property
    def floor(self) -> Decimal:
        # Variation beyond the reference range earns no additional credit.
        return self.reference - self.shared / 2

    @property
    def variation(self) -> Decimal:
        return max(self.changes) - min(self.changes)


def paired_batch(before: dict, after: dict, sign: int) -> PairedBatch:
    a = [Decimal(str(v)) for v in before["samples"]]
    b = [Decimal(str(v)) for v in after["samples"]]
    changes = [sign * (y - x) for x, y in zip(a, b, strict=True)]
    reference = max(a) - min(a)
    return PairedBatch(reference, min(reference, max(b) - min(b)), changes)


def independent_values(batch: dict) -> list[Decimal]:
    """Use a canonical order for exchangeable readings."""
    return sorted(Decimal(str(v)) for v in batch["samples"])


def mean_variance(values: list[Decimal]) -> Decimal:
    """Estimate the variance of a sample mean."""
    n = len(values)
    center = sum(values) / n
    return sum((v - center) ** 2 for v in values) / (n * (n - 1))


def independent_range_floor(rule: str, a: list[Decimal], b: list[Decimal], selected: bool) -> Decimal:
    """Preserve the dispersion check for longer batches and the earlier comparison rules."""
    n = len(a) // 2
    reference_span, candidate_span = max(a) - min(a), max(b) - min(b)
    if rule == CONFIRMATION_RULE and n == 3:
        # When the candidate is unusually quiet, retain more of the
        # reference range. A wide candidate must cover its own noise.
        width = max(reference_span - Decimal("0.275") * candidate_span, Decimal("0.56") * candidate_span)
    else:
        width = max(Decimal("0.75") * reference_span, Decimal("0.55") * candidate_span)
    cutoff = width * (Decimal(3) / n).sqrt()
    if rule != INDEPENDENT_RULE and n >= 5:
        # Extra repetitions improve the precision of a mean. They do not
        # reduce the dispersion of an individual workload. For m readings,
        # (m - 1) * mean_variance is their population variance.
        ref = (len(a) - 1) * mean_variance(a)
        trial = (len(b) - 1) * mean_variance(b)
        # New labs check the adverse end of the candidate directly. Earlier
        # labs used a larger joint multiplier without that separate veto.
        weight = Decimal("1.5" if rule == TAIL_RULE else "1.6")
        cutoff = max(cutoff, Decimal("2.5") * ref.sqrt(), weight * (ref + trial).sqrt())
    if selected:
        cutoff *= Decimal("1.1")
    return cutoff


def range_credit(values: list[Decimal], span: Decimal, other: Decimal) -> Decimal:
    """Limit the discount from the narrower program in two batches of three."""
    # Keep the full discount for comparable ranges. Phase it out continuously
    # between ratios of 3:2 and 2:1, only as far as the measured risk warrants.
    limit = max(Decimal(0), 2 * other - 3 * span)
    # A change in level across splits can inflate the pooled range even when
    # each batch is quiet. Use the totals to avoid rounding recurring means.
    drift = abs(sum(values[:3]) - sum(values[3:]))
    risk = (drift + max(Decimal(0), other - 2 * span)) / 2
    return span - min(span, limit, risk)


def small_batch_floor(rule: str, a: list[Decimal], b: list[Decimal], sign: int, selected: bool) -> Decimal:
    """A veto for the six readings per program in a three-repeat comparison."""
    low, high = min(b), max(b)
    reference, candidate = max(a) - min(a), high - low
    # A quieter candidate still needs to clear most of the reference range.
    # As its range grows, shift the guard toward its own dispersion.
    excess = max(Decimal(0), candidate - reference)
    # Work in thirds so a recurring range discount cannot tip an exact tie.
    candidate_credit = candidate
    if rule in (TAIL_RULE, RANGE_CREDIT_RULE):
        # Comparable ranges need more evidence than a consistently quieter
        # candidate. Limit credit for baseline variability as the candidate
        # grows noisier, including when the baseline is perfectly stable.
        shared = min(reference, candidate)
        middle = reference / 2 + Decimal("0.375") * shared - Decimal("1.25") * excess
        reference_credit = reference
        if rule == RANGE_CREDIT_RULE:
            candidate_credit = range_credit(b, candidate, reference)
            reference_credit = range_credit(a, reference, candidate)
        wide = Decimal("0.6") * (candidate - reference_credit / 4)
    else:
        middle = Decimal("0.8") * reference - Decimal("0.75") * excess
        wide = Decimal("0.52") * candidate
    scaled_width = max(3 * reference - candidate_credit, 3 * middle, 3 * wide)
    if selected:
        scaled_width *= Decimal("1.2")
    # Weight the candidate mean three parts and each endpoint one part.
    # Express this as a correction to the floor so the reported gain stays
    # the actual mean difference. Divide once to preserve exact boundaries.
    n = len(b)
    correction = sign * (2 * sum(b) - n * (low + high))
    return (5 * n * scaled_width + 3 * correction) / (15 * n)


def independent_gate(
    state: dict, before: dict, after: dict, sign: int, requested: Decimal, validation: bool
) -> policy.RepeatGate:
    """Independent repetitions have no meaningful per-index differences."""
    reference, candidate = independent_values(before), independent_values(after)
    # Subtract equal-size totals before rounding a potentially recurring mean.
    n = len(reference)
    gain = sign * (sum(candidate) - sum(reference)) / n
    left = mean_variance(reference)
    right = mean_variance(candidate)
    error = (left + right).sqrt()
    minimum = max(requested, error / 2)
    # The median guards against a lucky tail. Require the average to agree,
    # with stronger evidence from the fresh reference after selection.
    floor = max(requested, error)
    rule = state["measurement_rule"]
    if validation:
        floor = max(floor, 3 * left.sqrt())
        if rule in (CONFIRMATION_RULE, BALANCED_RULE, TAIL_RULE, RANGE_CREDIT_RULE):
            # A gain exactly at the user's minimum can pass when the error
            # is small relative to it. Avoid counting it as a noise margin too.
            floor = max(floor, error + requested / 2)
        if rule == TAIL_RULE and n >= 5:
            # A quiet training batch must not dilute new candidate noise.
            floor = max(floor, Decimal("1.5") * ((n - 1) * right).sqrt())
    confirmed = gain > 0 and gain >= floor
    support: dict[str, float | bool] = {"mean_gain": float(gain), "mean_floor": float(floor)}
    if validation:
        original, selected = state["baseline"], state["best"]
        training = independent_gate(state, original, selected, sign, requested, False)
        trained = sign * (Decimal(str(selected["value"])) - Decimal(str(original["value"])))
        confirmed = confirmed and training.consistent and trained > 0 and trained >= training.minimum

        # Only use the combined readings to veto. Two individually quiet
        # batches can still conceal a shift or a highly variable candidate.
        a = independent_values(original) + reference
        b = independent_values(selected) + candidate
        combined = sign * (sum(b) - sum(a)) / (2 * n)
        multiple = len(state["trials"]) > 1
        if n == 3 and rule in (BALANCED_RULE, TAIL_RULE, RANGE_CREDIT_RULE):
            cutoff = small_batch_floor(rule, a, b, sign, multiple)
        else:
            cutoff = independent_range_floor(rule, a, b, multiple)
            if rule == TAIL_RULE:
                # Compare the two worst readings without pairing their positions.
                # Record the verdict only, never an individual reserved reading.
                worst = min if sign == 1 else max
                tail_passed = sign * (worst(b) - worst(a)) >= (max(b) - min(b)) / 8
                support["tail_passed"] = tail_passed
                confirmed = confirmed and tail_passed
        support.update(combined_gain=float(combined), combined_floor=float(cutoff))
        confirmed = confirmed and combined >= cutoff
    return policy.RepeatGate(minimum, confirmed, support)


def repeat_gate(spec: dict, state: dict, before: dict, after: dict, *, validation: bool = False) -> policy.RepeatGate:
    """Apply the rule frozen at setup before removing the reserved samples."""
    sign = 1 if spec["direction"] == "max" else -1
    requested = Decimal(str(spec.get("min_gain", 0)))
    if state["measurement_rule"] in INDEPENDENT_RULES:
        return independent_gate(state, before, after, sign, requested, validation)
    batch = paired_batch(before, after, sign)
    changes = batch.changes
    confirmed = True
    full = Decimal(str(state["effective_min_gain"]))
    floor = max(batch.floor, full / 2)
    if validation:
        # The finalist may be several edits away from the original program.
        original, selected = state["baseline"], state["best"]
        training = paired_batch(original, selected, sign)
        changes = training.changes + changes
        floor = max(floor, training.floor)
        full = max(training.reference, batch.reference)
        gain = sign * (Decimal(str(selected["value"])) - Decimal(str(original["value"])))
        # Extra variation in one split cannot make up for missing variation in
        # the other. Discount the full ranges only with enough shared spread.
        quieter = 4 * (training.shared + batch.shared) < 3 * (training.reference + batch.reference)
        confirmed = gain >= training.floor and (not quieter or gain >= training.reference)
        # Both gains must cover their own paired variation or one must cover
        # the widest baseline range.
        if quieter or (gain < full and gain < training.variation):
            floor = max(floor, full)
        elif gain < full:
            floor = max(floor, min(full, batch.variation))
    # Stable paired changes cancel case variation. Check the entire set of
    # gains again at validation, including the training pairs.
    weakest = min(changes)
    margin = 4 * (max(changes) - weakest)
    if weakest <= 0:
        return policy.RepeatGate(max(requested, full), False)
    if weakest >= margin:
        floor = min(floor, margin)
        confirmed = True
    if validation and state["measurement_rule"] == PAIRED_RULE and len(state["trials"]) > 1:
        # Selecting among several candidates makes a marginal win less convincing.
        fresh = sign * (Decimal(str(after["value"])) - Decimal(str(before["value"])))
        confirmed = confirmed and 2 * min(training.changes) >= gain and 2 * min(batch.changes) >= fresh
    return policy.RepeatGate(max(requested, floor), confirmed)


def assignment() -> dict | None:
    session = os.environ.get("CODEX_THREAD_ID")
    if session and (marker := active_experiment(session)).is_file():
        with marker.open("rb") as handle:
            fcntl.flock(handle, fcntl.LOCK_SH)
            record = json.load(handle)
        if not isinstance(record, dict) or not record.get("lab"):
            raise ValueError("Invalid experiment assignment.")
        return record
    return None


def assigned_lab() -> Path:
    """Resolve the current turn's assignment only from one of its shell calls."""
    record = assignment()
    if record is None:
        raise ValueError("No active assignment. Use --lab for an existing experiment.")
    call = os.environ.get("CODEX_TOOL_CALL_ID")
    if not call or hashlib.sha256(call.encode()).hexdigest() not in record.get("calls", []):
        raise ValueError("No matching shell call for this turn. Use --lab with the original assigned path.")
    token = record.get("token")
    if not isinstance(token, str) or not re.fullmatch(r"[a-f0-9]{24}", token):
        raise ValueError("Invalid assigned run ID.")
    lab = Path.cwd() / ".heuristic/runs" / token
    if lab.resolve() != lab or record.get("lab") != path_hash(lab):
        raise ValueError("Run --assigned from the original project directory.")
    return lab


def measurement_rule(spec: dict) -> str:
    """Fix the comparison design before evaluating either program."""
    if spec.get("sampling") != "independent":
        return PAIRED_RULE
    return RANGE_CREDIT_RULE if spec["repeats"] == 3 else TAIL_RULE


def reads_stdin(expr: ast.expr) -> bool:
    """Check eager call arguments only, skipping nested scopes and conditional expressions."""
    if isinstance(expr, ast.Attribute):
        return (expr.attr == "stdin" and isinstance(expr.value, ast.Name) and expr.value.id == "sys") or reads_stdin(
            expr.value
        )
    if isinstance(expr, ast.Call):
        return (
            reads_stdin(expr.func)
            or any(reads_stdin(arg) for arg in expr.args)
            or any(reads_stdin(k.value) for k in expr.keywords)
        )
    return False


def check_proposer(source: bytes) -> None:
    """Catch an invalid entry point before freezing the lab, without executing the generator."""
    try:
        compile(source, "propose.py", "exec")
        table = symtable.symtable(source, "propose.py", "exec")
        if "sys" not in table.get_identifiers():
            return
        symbol = table.lookup("sys")
        if symbol.is_imported() or symbol.is_assigned() or not symbol.is_referenced():
            return
        tree = ast.parse(source, filename="propose.py")
        # Dynamic bindings are inconclusive. Leave those to normal execution.
        if any(isinstance(node, ast.alias) and node.name == "*" for node in ast.walk(tree)):
            return
        if {"globals", "exec", "locals", "vars"}.intersection(table.get_identifiers()):
            return
        for node in tree.body:
            statements = [node]
            if isinstance(node, ast.If) and ast.unparse(node.test) == "__name__ == '__main__'":
                statements = node.body
            for item in statements:
                if isinstance(item, (ast.Expr, ast.Assign)) and reads_stdin(item.value):
                    raise ValueError("Unbound sys.stdin in propose.py. Add import sys and retry setup in the same lab.")
    except (SyntaxError, RecursionError) as exc:
        raise ValueError("Check propose.py syntax and retry setup in the same lab.") from exc


def check_requested_source(record: dict | None, path: Path, fingerprint: str) -> None:
    """Keep a named target usable for strict recheck in subsequent sessions."""
    if record and record.get("source") and record["source"] != [path.suffix, fingerprint]:
        raise ValueError(
            "Different baseline. Use the original project file with its exact bytes and extension. "
            "Keep demonstrations separate. Never substitute an archived copy after the source changes."
        )


def initialize(args):
    lab = args.lab
    record = assignment()
    if args.assigned and record is None:
        raise ValueError("No active assignment.")
    if record and record.get("lab") != path_hash(lab):
        raise ValueError(
            "Use only the assigned lab for this request. Run --assigned from the original project directory."
        )
    if lab.exists():
        raise ValueError("Lab directory already exists. Preserve its contents.")
    raw = args.spec.read_bytes()
    spec = json.loads(raw)
    validate(SPEC, spec)
    repeats = spec.get("repeats", 1)
    if "sampling" in spec and repeats == 1:
        raise ValueError("sampling requires at least three repeats")
    if repeats % 2 == 0 or repeats > spec["max_trials"]:
        raise ValueError("repeats must be odd and fit within max_trials")
    if len(spec["run"]) > 76:
        raise ValueError("Leave room for a step suffix in the run ID")
    for key in ("guards", "tags"):
        if len(set(spec.get(key, []))) != len(spec.get(key, [])):
            raise ValueError(f"Duplicate {key}")
    submitted = raw
    if record and spec["run"] == "assigned" and record.get("token") == lab.name:
        spec["run"] = lab.name
        raw = encode(spec).encode()
    contents = {
        ".gitignore": b"*\n",
        "spec.json": raw,
        "judge.py": args.judge.read_bytes(),
        "baseline" + args.source.suffix: args.source.read_bytes(),
    }
    has_input_check = check_judge(contents["judge.py"])
    if args.action == "auto":
        contents["propose.py"] = args.proposer.read_bytes()
        check_proposer(contents["propose.py"])
    fingerprints = {name: hashlib.sha256(data).hexdigest() for name, data in contents.items()}
    check_requested_source(record, args.source, fingerprints["baseline" + args.source.suffix])
    state = {"spec": fingerprints["spec.json"], "judge": fingerprints["judge.py"], "db": str(args.db), "trials": []}
    if has_input_check:
        validate_inputs(contents["judge.py"], spec["timeout"])
        state["inputs_validated"] = True
    if submitted != raw:
        state["submitted_spec"] = hashlib.sha256(submitted).hexdigest()
    if "propose.py" in fingerprints:
        state["proposer"] = fingerprints["propose.py"]
    lab.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    # Stage beside the lab so the judge and baseline are siblings with the same project parent.
    with TemporaryDirectory(prefix=".heuristic-setup-", dir=lab.parent) as directory:
        stage = Path(directory)
        for name, data in contents.items():
            write_snapshot(stage / name, data)
        result = measure(stage, spec, stage / ("baseline" + args.source.suffix), "train")
        if "error" in result or not all(result["checks"].values()):
            raise ValueError("No valid passing baseline. Check setup and retry in the assigned lab.")
        state.update(baseline=result, best=result)
        if repeats > 1:
            state["budget"] = {"limit": spec["max_trials"], "repeats": repeats, "charged": 0}
            rule = measurement_rule(spec)
            minimum = spec.get("min_gain", 0)
            state["measurement_rule"] = rule
            state["effective_min_gain"] = minimum if rule in INDEPENDENT_RULES else noise_floor(minimum, result)
            validate(PLAN["min_gain"], state["effective_min_gain"], "baseline noise floor")
        verify(stage, state)
        state.update(
            lab=path_hash(lab),
            lab_id=secrets.token_hex(16),
            status="baseline_met" if policy.reached(spec, result["value"]) else "active",
        )
        save(stage, state)
        if lab.exists():
            raise ValueError("Lab directory already exists. Preserve its contents.")
        stage.rename(lab)
    return state


def training_plan(spec, state, options, *, numeric_floor=False):
    # Preserve existing single-measurement cohorts exactly.
    protocol = [spec["protocol"], state["judge"], spec["timeout"]]
    plan = {k: v for k, v in spec.items() if k in PLAN}
    if spec.get("repeats", 1) > 1:
        if "measurement_rule" in state:
            floor = state["effective_min_gain"]
            protocol.extend(
                [state["measurement_rule"], spec["repeats"], floor if numeric_floor else policy.numeric_key(floor)]
            )
        else:
            protocol.extend(["median-range-v1", spec["repeats"]])
            plan["min_gain"] = state["effective_min_gain"]
    return {**plan, "protocol": hashlib.sha256(encode(protocol).encode()).hexdigest(), "options": options}


def trial_evidence(state: dict, fingerprint: str) -> str:
    evidence = f"train sha256={fingerprint}"
    if "measurement_rule" in state:
        # A scalar median alone cannot identify the original ordering or paired decision.
        feedback = state["pending"].get("feedback", {})
        evidence += " batch=" + hashlib.sha256(encode(feedback).encode()).hexdigest()
    return evidence


def training_gate(spec: dict, state: dict, result: dict) -> policy.RepeatGate | None:
    if "measurement_rule" in state and "error" not in result and all(result["checks"].values()):
        return repeat_gate(spec, state, state["best"], result)
    return None


def matches_early_batch(spec: dict, state: dict, event: dict, feedback: dict, fingerprint: str) -> bool:
    """The first paired format had no digest. Recompute its decision from local readings."""
    if event["evidence"] != f"train sha256={fingerprint}":
        return False
    request = event["input"]
    if "error" in feedback:
        return event["status"] == "inconclusive" and request.get("lesson") == feedback["error"]
    samples = feedback.get("samples", [])
    if not isinstance(samples, list) or len(samples) != spec["repeats"] or feedback.get("measurements") != len(samples):
        return False
    if median(samples) != feedback.get("value") or any(feedback.get(k) != request.get(k) for k in ("value", "checks")):
        return False
    gate = training_gate(spec, state, feedback)
    status, reasons, _ = policy.evaluate(spec, state["best"]["value"], request, repeats=gate)
    threshold = float(gate.minimum) if gate else None
    return (
        status == event["status"]
        and set(reasons) == set(event["reasons"])
        and threshold == event.get("effective_min_gain")
    )


def remaining(spec: dict, state: dict) -> int:
    """Count unspent training evaluations, including any batch waiting to resume."""
    return spec["max_trials"] - len(state["trials"]) * spec.get("repeats", 1)


def trial(args, spec, state, option, code):
    if state["status"] != "active":
        raise ValueError("Training closed. Finalize or start a new run.")
    validate(OPTION, option)
    if "blocked" in option:
        raise ValueError("Cannot execute a blocked option")
    lab = args.lab
    step = len(state["trials"]) + 1
    repeats = spec.get("repeats", 1)
    if remaining(spec, state) < repeats:
        raise ValueError("Insufficient training budget for another batch.")
    best = state["best"]
    extension = Path(best["file"]).suffix
    fingerprint = hashlib.sha256(code).hexdigest()
    if any(r["sha256"] == fingerprint for r in [state["baseline"], *state["trials"]]):
        raise ValueError("This source has already been evaluated")
    source = lab / f"trial-{step}{extension}"
    pending = state.get("pending")
    proposal = {"option": option, "sha256": fingerprint, "file": source.name}
    if pending is not None and any(pending.get(key) != value for key, value in proposal.items()):
        raise ValueError("An interrupted step exists. Retry the same option and candidate.")
    interrupted = source.exists()
    if interrupted and digest(source) != fingerprint:
        raise ValueError("An interrupted step exists. Retry that candidate.")
    if not interrupted:
        write_snapshot(source, code)
    if "lab_id" not in state:
        state.update(lab=path_hash(lab), lab_id=secrets.token_hex(16))
    if pending is None:
        # Pin the choice before committing a prediction or running the judge.
        # Re-ranking after a partially committed step can pick a different edit.
        state["pending"] = proposal
    if repeats > 1:
        state["budget"]["charged"] = step * repeats
    save(lab, state)

    # Each new hypothesis gets a pre-outcome prediction in the shared decision ledger.
    identity = {"space": spec["space"], "run": f"{spec['run']}.{step}"}
    evidence = training_evidence(best["sha256"], fingerprint, state["lab_id"])
    plan = {
        **training_plan(spec, state, [option]),
        **identity,
        "max_trials": 1,
        "baseline": best["value"],
        "baseline_evidence": evidence,
    }
    early_batch = False
    if pending is not None and state.get("measurement_rule") == PREVIOUS_PAIRED_RULE:
        # Only retry a numeric-floor plan if this exact ledger row already used it.
        old_protocol = training_plan(spec, state, [option], numeric_floor=True)["protocol"]
        if training_protocol(args.db, identity) == old_protocol:
            plan["protocol"] = old_protocol
            early_batch = True
    opened = execute("start", plan, args.db, defer_keep=True)
    feedback = state.get("pending", {}).get("feedback", {})
    if opened["replayed"] and opened["state"]["status"] != "active":
        # SQLite may have committed just before the process stopped. Recover only
        # a matching snapshot and plan, without running the judge a second time.
        if opened["state"]["status"] != "budget_spent":
            raise ValueError("Run ID already used. Inspect the run with resume.")
        event = execute("resume", identity, args.db, expected_baseline_evidence=evidence)["trials"][0]
        if "measurement_rule" in state:
            matches = bool(feedback) and event["evidence"] == trial_evidence(state, fingerprint)
            if not matches and not (early_batch and matches_early_batch(spec, state, event, feedback, fingerprint)):
                raise ValueError("Restore the matching training checkpoint before resuming this lab.")
        result = {"file": source.name, "sha256": fingerprint}
        result.update({k: v for k, v in event["input"].items() if k in ("value", "checks")})
        result.update({k: v for k, v in feedback.items() if k in ("trace", "error", "measurements", "samples")})
    else:
        if feedback:
            result = {**feedback, "file": source.name, "sha256": fingerprint}
        else:
            result = measure(lab, spec, source, "train", training=state)
            verify(lab, state)
            # Checkpoint the measurement before SQLite commits. Traces stay local.
            state["pending"]["feedback"] = {k: v for k, v in result.items() if k not in ("file", "sha256")}
            save(lab, state)
        request = {
            **identity,
            "step": 1,
            "strategy": option["id"],
            "source": "measurement",
            "evidence": trial_evidence(state, fingerprint),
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
        gate = training_gate(spec, state, result)
        recorded = execute(
            "record", request, args.db, defer_keep=True, expected_baseline_evidence=evidence, repeats=gate
        )
        event = recorded["trial"]
    for field in ("effective_min_gain", "support"):
        if field in event:
            result[field] = event[field]
    state.pop("pending", None)
    state["trials"].append(
        {
            **result,
            **identity,
            "strategy": option["id"],
            "parent": best["sha256"],
            "lab_id": state["lab_id"],
            "status": event["status"],
            "reasons": event["reasons"],
        }
    )
    if event["status"] == "keep":
        state["best"] = result
    if policy.reached(spec, state["best"]["value"]):
        state["status"] = "target_reached"
    elif remaining(spec, state) < repeats:
        state["status"] = "budget_spent"
    save(lab, state)
    if state["status"] != "active":
        finalize(lab, spec, state)


def proposal_error(exc: Exception) -> str:
    """Identify a failed generator without relaying its stderr or command arguments."""
    if not isinstance(exc, subprocess.CalledProcessError):
        return type(exc).__name__
    status = f"signal {-exc.returncode}" if exc.returncode < 0 else f"exit {exc.returncode}"
    name = (exc.stderr or b"").rstrip().rsplit(b"\n", 1)[-1].partition(b":")[0]
    if name in {b"KeyError", b"IndexError", b"NameError", b"SyntaxError", b"TypeError", b"ValueError"}:
        return f"{status}, {name.decode()}"
    return status


def propose(args, spec, state):
    """Give the reviewed local generator only the current training context."""
    lab = args.lab
    best = state["best"]
    repeats = spec.get("repeats", 1)
    context = {
        "source": (lab / best["file"]).read_text(encoding="utf-8"),
        "best": best,
        "trials": state["trials"],
        "remaining": remaining(spec, state),
    }
    if repeats > 1:
        context.update(repeats=repeats, effective_min_gain=state["effective_min_gain"])
        if "measurement_rule" in state:
            context.update(measurement_rule=state["measurement_rule"], min_gain=spec.get("min_gain", 0))
    try:
        reply = subprocess.run(
            [sys.executable, "-I", "-B", str(lab / "propose.py")],
            input=encode(context).encode(),
            timeout=spec["timeout"],
            capture_output=True,
            check=True,
        )
        candidates = json.loads(reply.stdout)
        validate(PROPOSALS, candidates)
    except (subprocess.SubprocessError, ValueError, RecursionError) as exc:
        verify(lab, state)
        left = context["remaining"]
        units = f"trial{'s' if left != 1 else ''}" if repeats == 1 else f"training evaluations in batches of {repeats}"
        raise ValueError(
            f"Proposal failed ({proposal_error(exc)}). No candidate selected. "
            f"{left} {units} remaining. Check status. "
            "For a transient failure resume with auto once. If the generator remains broken and work is authorized, "
            "use trial OPTION SOURCE in this active lab for the remaining attempts. Prepare inputs outside the lab. "
            "Keep the generator and evaluation files unchanged."
        ) from exc
    verify(lab, state)
    seen = {item["sha256"] for item in (state["baseline"], *state["trials"])}
    fresh = [c for c in candidates if hashlib.sha256(c["source"].encode()).hexdigest() not in seen]
    if not fresh:
        return None
    plan = training_plan(spec, state, [c["option"] for c in fresh])
    choice = execute("rank", plan, args.db)["recommended"]
    return next((c for c in fresh if c["option"]["id"] == choice), None)


def automate(args, spec, state):
    if "proposer" not in state:
        raise ValueError("This lab has no frozen proposal script.")
    validate(SPEC, spec)
    while state["status"] == "active" and remaining(spec, state) >= spec.get("repeats", 1):
        pending = state.get("pending")
        if pending:
            code = (args.lab / pending["file"]).read_bytes()
            if hashlib.sha256(code).hexdigest() != pending["sha256"]:
                raise ValueError("Pending source changed. Restore it before resuming.")
            trial(args, spec, state, pending["option"], code)
        else:
            candidate = propose(args, spec, state)
            if not candidate:
                break
            trial(args, spec, state, candidate["option"], candidate["source"].encode())
    finalize(args.lab, spec, state)


def compare(lab, spec, state, winner, split):
    # Draw only after sealing. Both programs face the same fresh randomized cases.
    repeats = spec.get("repeats", 1)
    seeds = [str(secrets.randbits(64)) for _ in range(repeats)] if split == "holdout" else None
    baseline = lab / state["baseline"]["file"]
    if "measurement_rule" in state:
        # Reverse the training order so a first-batch penalty cannot favor the same program twice.
        after = measure(lab, spec, winner, split, seeds)
        before = measure(lab, spec, baseline, split, seeds)
    else:
        before = measure(lab, spec, baseline, split, seeds)
        after = measure(lab, spec, winner, split, seeds)
    result = {"baseline": before, "candidate": after}
    gate = None
    if "measurement_rule" in state:
        if all("error" not in item and all(item["checks"].values()) for item in (before, after)):
            gate = repeat_gate(spec, state, before, after, validation=True)
            result["effective_min_gain"] = float(gate.minimum)
            if gate.support is not None:
                result["support"] = gate.support
    elif repeats > 1 and "error" not in before:
        floor = noise_floor(state["effective_min_gain"], before)
        spec = {**spec, "min_gain": floor}
        result["effective_min_gain"] = floor
    if split == "holdout":
        for measurement in (before, after):
            measurement.pop("trace", None)
            measurement.pop("samples", None)
    verify(lab, state)
    if after["sha256"] != state["best"]["sha256"]:
        raise ValueError("Winner changed during validation.")
    if "error" in before or "error" in after or not all(before["checks"].values()):
        return False, result
    status, reasons, _ = policy.evaluate(spec, before["value"], {**after, "outcome": "measured"}, repeats=gate)
    return status == "keep", {**result, "reasons": reasons}


def check_baseline(path, state):
    baseline = state["baseline"]
    if path.suffix != Path(baseline["file"]).suffix or digest(path) != baseline["sha256"]:
        raise ValueError("Different baseline. Start a new run.")


def finalize(lab, spec, state):
    if state["status"] == "promoted":
        # A retry can finish publishing memory after the verified export was saved.
        set_training_visibility(state["db"], state["trials"], accepted_sha256=state["best"]["sha256"])
        return
    if state["status"] == "baseline_met":
        return
    if state.get("pending"):
        raise ValueError("Resume the interrupted trial before finalizing.")
    # Reconcile training decisions from older labs when they are finalized again.
    set_training_visibility(state["db"], state["trials"])
    if state["status"] in ("rejected", "sealed"):
        return
    # Seal before disclosing any holdout feedback, even when evaluation fails.
    state["status"] = "sealed"
    save(lab, state)
    original = lab / state["baseline"]["file"]
    best = lab / state["best"]["file"]
    if best != original:
        # Validate the exact deliverable, under its exported name and apart from
        # the trial files. Publish those bytes atomically without overwriting.
        with TemporaryDirectory(dir=lab) as stage:
            winner = Path(stage) / ("winner" + best.suffix)
            winner.write_bytes(best.read_bytes())
            accepted, state["holdout"] = compare(lab, spec, state, winner, "holdout")
            if accepted:
                (lab / winner.name).hardlink_to(winner)
                state["winner"] = winner.name
    state["status"] = "promoted" if "winner" in state else "rejected"
    save(lab, state)
    if state["status"] == "promoted":
        set_training_visibility(state["db"], state["trials"], accepted_sha256=state["best"]["sha256"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    location = parser.add_mutually_exclusive_group(required=True)
    location.add_argument("--lab", type=Path)
    location.add_argument("--assigned", action="store_true", help="Use this turn's lab from the original project.")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    commands = parser.add_subparsers(dest="action", required=True)
    init = commands.add_parser("init")
    for field in ("spec", "source", "judge"):
        init.add_argument(field, type=Path)
    auto = commands.add_parser("auto", help="Run a reviewed experiment to completion. Omit all files to resume.")
    for field in ("spec", "source", "judge", "proposer"):
        auto.add_argument(field, type=Path, nargs="?")
    commands.add_parser("rank").add_argument("options", type=Path)
    commands.add_parser("recheck", help="Test an existing export on training cases.").add_argument("source", type=Path)
    step = commands.add_parser("trial")
    step.add_argument("option", type=Path)
    step.add_argument("source", type=Path)
    commands.add_parser("status")
    commands.add_parser("finalize")
    args = parser.parse_args()
    args.lab = assigned_lab() if args.assigned else args.lab.resolve()
    args.db = args.db.expanduser().resolve()
    if args.action == "init":
        return initialize(args)
    if args.action == "auto" and args.spec is not None:
        if args.proposer is None:
            parser.error("auto requires spec, source, judge and proposer together")
        if not args.lab.exists():
            initialize(args)
    state_file = args.lab / "state.json"
    if not state_file.is_file():
        raise ValueError("No experiment state in this lab. Choose a fresh lab for setup.")
    with (args.lab / "state.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state = json.loads(state_file.read_bytes())
        verify(args.lab, state)
        if args.action != "status":
            check_judge((args.lab / "judge.py").read_bytes())
        if str(args.db) != state["db"]:
            raise ValueError("Resume with the original --db path")
        spec = json.loads((args.lab / "spec.json").read_bytes())
        rule = state.get("measurement_rule")
        # Unmarked specs predate independent sampling and may still use v1 or v2.
        if "sampling" in spec or rule in INDEPENDENT_RULES:
            previous = spec.get("sampling") == "independent" and (
                rule in (INDEPENDENT_RULE, CONFIRMATION_RULE)
                or (rule == DISPERSION_RULE and spec["repeats"] >= 5)
                or (rule in (BALANCED_RULE, TAIL_RULE) and spec["repeats"] == 3)
            )
            if not previous and rule != measurement_rule(spec):
                raise ValueError("Checkpoint does not match the frozen sampling method.")
        if args.action == "auto":
            if args.spec is not None:
                for path, field in ((args.spec, "spec"), (args.judge, "judge"), (args.proposer, "proposer")):
                    checksum = digest(path)
                    if checksum != state.get(field) and not (
                        field == "spec" and checksum == state.get("submitted_spec")
                    ):
                        raise ValueError(f"Different {field}. Start a new run.")
                check_baseline(args.source, state)
            automate(args, spec, state)
        if args.action == "recheck":
            if state["status"] != "promoted":
                raise ValueError("No verified export to recheck.")
            check_baseline(args.source, state)
            check_requested_source(assignment(), args.source, state["baseline"]["sha256"])
            if any(
                step["file"] == state["best"]["file"] and training_invalidated(args.db, step)
                for step in state["trials"]
            ):
                raise ValueError("The winning trial was invalidated. Do not reuse this export.")
            accepted, comparison = compare(args.lab, spec, state, args.lab / state["winner"], "train")
            return {"reusable": accepted, **comparison}
        if args.action == "rank":
            options = json.loads(args.options.read_bytes())
            return execute("rank", training_plan(spec, state, options), args.db)
        if args.action == "trial":
            if args.source.suffix != Path(state["best"]["file"]).suffix:
                raise ValueError("Keep the source file extension fixed")
            trial(args, spec, state, json.loads(args.option.read_bytes()), args.source.read_bytes())
        if args.action == "finalize":
            finalize(args.lab, spec, state)
        return state


if __name__ == "__main__":
    try:
        print(encode(main()))
    except (ValueError, OSError, sqlite3.Error) as exc:
        sys.exit(str(exc))
