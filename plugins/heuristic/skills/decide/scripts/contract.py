"""MCP tool schemas, also used to validate input on the CLI and in process."""

import math
import re

WEIGHTS = {"success": 35, "fit": 25, "maintainability": 20, "efficiency": 10, "safety": 10}


def obj(properties, *required):
    return {"type": "object", "properties": properties, "required": list(required), "additionalProperties": False}


def string(limit, hint):
    return {"type": "string", "minLength": 1, "maxLength": limit, "description": hint}


def key(hint):
    return {**string(80, hint), "pattern": r"^[a-z0-9\u3400-\u9fff][a-z0-9._\u3400-\u9fff-]*$"}


def number(hint, minimum=-1e15, maximum=1e15):
    return {"type": "number", "minimum": minimum, "maximum": maximum, "description": hint}


def array(item, low, high):
    return {"type": "array", "items": item, "minItems": low, "maxItems": high}


def choice(*options):
    return {"type": "string", "enum": list(options)}


def vector(hint):
    return obj({k: number(hint, 0, 100) for k in WEIGHTS}, *WEIGHTS)


SPACE = {"space": key("Stable local project namespace. Do not include a path or secrets.")}
RUN = {**SPACE, "run": key("Unique, retry-stable run ID within this space.")}
TOPIC = key("Reusable task family, e.g. database-lookup.")
STEP = {"type": "integer", "minimum": 1, "maximum": 33, "description": "Copy next_step from the latest state."}
OPTION = obj(
    {
        "id": key("Stable strategy key. Reuse it for the same approach across runs."),
        "plan": string(300, "One proposed change and its expected mechanism."),
        "scores": vector("Model estimate 0–100. Higher is always better."),
        "blocked": string(160, "If infeasible, specify the unmet hard constraint."),
        "cost": number("Estimated trial cost in the units of limit. Required when limited.", 0),
    },
    "id",
    "plan",
    "scores",
)
PLAN = {
    **SPACE,
    "topic": TOPIC,
    "goal": string(300, "Short, sanitized goal in the user's language."),
    "protocol": key("Versioned evaluation setup covering workload, environment and units."),
    "metric": key("Primary metric including unit, e.g. p95-ms."),
    "direction": choice("min", "max"),
    "min_gain": number("Minimum absolute improvement for keep. Ties never advance.", 0),
    "limit": number("Per-trial cost ceiling. Use consistent units in the protocol.", 0),
    "guards": array(key("Mandatory pass/fail check."), 0, 12),
    "tags": array(key("Optional context tag, e.g. large-table."), 0, 12),
    "weights": vector("Relative weight. Default 35/25/20/10/10. Must sum to a positive value."),
    "options": array(OPTION, 1, 32),
}
NEEDED = ("space", "topic", "goal", "protocol", "metric", "direction", "options")
EVIDENCE = string(320, "Sanitized measurement reference or explicit human feedback. No raw logs.")
TOOLS = {
    "review": (
        "Audit prior versus calibrated success forecasts on previously observed trials. Read only.",
        obj({**SPACE, "topic": TOPIC}, "space"),
    ),
    "recall": (
        "Find recent runs and lessons in a project before generating options. Read only.",
        obj({**SPACE, "topic": TOPIC, "count": {"type": "integer", "minimum": 1, "maximum": 30}}, "space"),
    ),
    "rank": ("Score proposed strategies using constraints and comparable history. No writes.", obj(PLAN, *NEEDED)),
    "start": (
        "Freeze a measured baseline, evaluation policy, candidates and trial budget for an explicit experiment. "
        "Never use for passive Observe work.",
        obj(
            {
                **PLAN,
                **RUN,
                "baseline": number("Actual baseline before any changes."),
                "baseline_evidence": EVIDENCE,
                "target": number("Optional absolute target."),
                "max_trials": {"type": "integer", "minimum": 1, "maximum": 32},
            },
            *NEEDED,
            "run",
            "baseline",
            "baseline_evidence",
            "max_trials",
        ),
    ),
    "resume": ("Read a run, pending recommendation, frozen plan and all observations.", obj(RUN, *RUN)),
    "record": (
        "Record a real trial from an existing start plan. Never log ordinary development or Observe results here. "
        "Only measured outcomes or attributable crashes teach the engine.",
        obj(
            {
                **RUN,
                "step": STEP,
                "strategy": key("Feasible, untried option ID."),
                "outcome": choice("measured", "crash", "inconclusive"),
                "source": choice("measurement", "human"),
                "evidence": EVIDENCE,
                "value": number("Required primary result for measured trials."),
                "cost": number("Actual cost for measured trials when limit was set.", 0),
                "checks": {
                    "type": "object",
                    "additionalProperties": {"type": "boolean"},
                    "description": "For measured trials, exactly the frozen guard names.",
                },
                "lesson": string(240, "Short observation for later recall. Exclude sensitive data."),
                "override": string(180, "Reason required for testing a non-top-ranked option."),
            },
            *RUN,
            "step",
            "strategy",
            "outcome",
            "source",
            "evidence",
        ),
    ),
    "finish": (
        "Stop an existing experimental run early or invalidate its data. Retains the audit. Never use for Observe.",
        obj(
            {
                **RUN,
                "step": STEP,
                "reason": string(240, "Why stop or invalidate this run?"),
                "invalidate": {"type": "boolean", "description": "Only for unreliable data."},
            },
            *RUN,
            "step",
            "reason",
        ),
    ),
}
READ_ONLY = {"recall", "rank", "resume", "review"}


def validate(schema, data, path="input"):
    """Validate exactly the schema vocabulary above, without runtime dependencies."""
    kind = schema["type"]
    if kind == "object":
        if not isinstance(data, dict):
            raise ValueError(f"{path} must be an object")
        missing = set(schema.get("required", ())) - data.keys()
        if missing:
            raise ValueError(f"{path} missing {', '.join(sorted(missing))}")
        for name, value in data.items():
            child = schema.get("properties", {}).get(name, schema["additionalProperties"])
            if not child:
                raise ValueError(f"unknown field {path}.{name}")
            validate(child, value, f"{path}.{name}")
    elif kind == "array":
        if not isinstance(data, list) or not schema["minItems"] <= len(data) <= schema["maxItems"]:
            raise ValueError(f"{path} needs {schema['minItems']}..{schema['maxItems']} items")
        for i, value in enumerate(data):
            validate(schema["items"], value, f"{path}[{i}]")
    elif kind == "string":
        limit = schema.get("maxLength", 100)
        if not isinstance(data, str) or not data.strip() or len(data) > limit:
            raise ValueError(f"{path} must be a nonblank string of at most {limit} characters")
        if "enum" in schema and data not in schema["enum"]:
            raise ValueError(f"{path} must be one of {schema['enum']}")
        if "pattern" in schema and not re.fullmatch(schema["pattern"], data):
            raise ValueError(f"{path} must be a stable lowercase key (a-z, 0-9, Chinese, dot, underscore, dash)")
    elif kind == "boolean":
        if not isinstance(data, bool):
            raise ValueError(f"{path} must be boolean")
    elif kind in ("integer", "number"):
        allowed = (int,) if kind == "integer" else (int, float)
        if type(data) not in allowed or not schema["minimum"] <= data <= schema["maximum"] or not math.isfinite(data):
            raise ValueError(f"{path} must be a finite {kind} in [{schema['minimum']}, {schema['maximum']}]")
    else:
        raise RuntimeError(kind)


def check_request(name, data):
    if name not in TOOLS:
        raise ValueError("unknown tool")
    validate(TOOLS[name][1], data)
    if name in ("rank", "start"):
        if sum(data.get("weights", WEIGHTS).values()) <= 0:
            raise ValueError("At least one weight must be positive")
        for field in ("tags", "guards", "options"):
            keys = [item["id"] if field == "options" else item for item in data.get(field, [])]
            if len(set(keys)) != len(keys):
                raise ValueError(f"Duplicate {field} key")
        for item in data["options"]:
            if "limit" in data and "cost" not in item and "blocked" not in item:
                raise ValueError("Every unblocked option needs a cost when limit is set")
