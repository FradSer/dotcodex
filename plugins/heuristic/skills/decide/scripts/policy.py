"""Pure policy for comparable evidence, scoring and outcome gates."""

from decimal import Decimal
from math import fsum
from typing import NamedTuple

from contract import WEIGHTS

PRIOR_MASS = 4.0
HALF_LIFE_DAYS = 90
HISTORY_WINDOW = 256


def numeric_key(value):
    # Treat 1 and 1.0 as the same budget without conflating a missing limit with zero.
    if value is None:
        return None
    return format(Decimal(str(value)).normalize(), "f") if value else "0"


def cohort(plan):
    return [
        plan["metric"],
        plan["direction"],
        plan["protocol"],
        numeric_key(plan.get("min_gain", 0)),
        numeric_key(plan.get("limit")),
        sorted(plan.get("guards", [])),
    ]


def calibrate(prior, tags, history, now):
    """Update one probability from decayed, context-weighted binary observations."""
    current = set(tags)
    wins = mass = count = 0
    sources = []
    for row in history:
        previous = set(row["tags"])
        union = current | previous
        similarity = len(current & previous) / len(union) if union else 1.0
        days = max(0, now - row["stamp"]) / 86400
        weight = similarity * 2 ** (-days / HALF_LIFE_DAYS)
        if weight <= 0:
            continue
        count += 1
        mass += weight
        if row["status"] == "keep":
            wins += weight
        sources.append((weight, row))
    probability = (prior / 100 * PRIOR_MASS + wins) / (PRIOR_MASS + mass)
    top = sorted(sources, key=lambda pair: -pair[0])[:2]
    return probability * 100, {
        "trials": count,
        "effective_trials": round(mass, 4),
        "weighted_keeps": round(wins, 4),
        "references": [
            {"run": row["run"], "step": row["step"], "status": row["status"], "weight": round(weight, 4)}
            for weight, row in top
        ],
    }


def rank(plan, lookup, now, tried=()):
    weights = plan.get("weights", WEIGHTS)
    total = sum(weights.values())
    factors = {k: weights[k] / total for k in WEIGHTS}
    blocked, rows = [], []
    for option in plan["options"]:
        key = option["id"]
        if key in tried:
            continue
        reason = option.get("blocked")
        if not reason and "limit" in plan and option["cost"] > plan["limit"]:
            reason = "estimated_cost_exceeds_limit"
        if reason:
            blocked.append({"id": key, "reason": reason})
            continue
        scores = option["scores"]
        success, memory = calibrate(scores["success"], plan.get("tags", []), lookup(key), now)
        base = fsum(scores[k] * factors[k] for k in WEIGHTS)
        delta = (success - scores["success"]) * factors["success"]
        rows.append(
            {
                "id": key,
                "prior_score": round(base, 6),
                "score": round(base + delta, 6),
                "memory_delta": round(delta, 6),
                "success_before": scores["success"],
                "success_after": round(success, 6),
                "memory": memory,
            }
        )

    # For ties, prefer the more maintainable option, then preserve input order.
    maintainability = {item["id"]: item["scores"]["maintainability"] for item in plan["options"]}
    rows.sort(key=lambda r: (-r["score"], -maintainability[r["id"]]))
    return {"recommended": rows[0]["id"] if rows else None, "ranking": rows, "blocked": blocked}


def reached(plan, value):
    if "target" not in plan:
        return False
    return value <= plan["target"] if plan["direction"] == "min" else value >= plan["target"]


class RepeatGate(NamedTuple):
    """Additional requirements from the local runner. Never supplied by an MCP caller."""

    minimum: Decimal
    consistent: bool
    support: dict[str, float | bool] | None = None


def evaluate(plan, best, request, *, repeats: RepeatGate | None = None):
    """Compute status internally. An agent cannot directly declare a keep."""
    kind = request["outcome"]
    if kind != "measured":
        if any(k in request for k in ("value", "checks", "cost")):
            raise ValueError("Do not report metrics or checks for a crash or inconclusive trial")
        return kind, [kind], None
    if "value" not in request:
        raise ValueError("A measured result needs a value")
    checks = request.get("checks", {})
    if set(checks) != set(plan.get("guards", [])):
        raise ValueError("Provide exactly the frozen guard results")
    if ("limit" in plan) != ("cost" in request):
        raise ValueError("Give actual cost if and only if a per-trial limit was set")
    gain = Decimal(str(request["value"])) - Decimal(str(best))
    if plan["direction"] == "min":
        gain = -gain
    reasons = [f"failed:{g}" for g, passed in checks.items() if not passed]
    if "limit" in plan and request["cost"] > plan["limit"]:
        reasons.append("actual_cost_exceeds_limit")
    minimum = Decimal(str(plan.get("min_gain", 0)))
    if repeats is not None:
        minimum = max(minimum, repeats.minimum)
    if gain <= 0:
        reasons.append("no_improvement")
    elif gain < minimum:
        reasons.append("below_min_gain")
    elif repeats is not None and not repeats.consistent:
        reasons.append("uncertain_gain" if repeats.support is not None else "inconsistent_pairs")
    return ("discard" if reasons else "keep"), reasons, float(gain)
