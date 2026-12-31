"""Continue an explicitly requested evolution turn. Never run a project command."""

import hashlib
import json
import os
import re
import sys
from pathlib import Path


def key(*parts):
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()[:24]


def safe_data(path):
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 262144:
        return {}
    data = json.loads(path.read_bytes())
    return data if isinstance(data, dict) else {}


def handle(payload):
    event = payload.get("hook_event_name")
    session, turn, cwd = (payload.get(k) for k in ("session_id", "turn_id", "cwd"))
    data = os.environ.get("PLUGIN_DATA")
    if not all(isinstance(v, str) and v for v in (session, turn, cwd, data)):
        return {}
    root = Path(cwd).resolve()
    marker = Path(data) / "runs" / (key(session, str(root)) + ".json")
    token = key(session, turn, str(root))
    relative = f".heuristic/runs/{token}"
    if event == "UserPromptSubmit":
        marker.unlink(missing_ok=True)
        if payload.get("permission_mode") == "plan" or not re.match(
            r"^\s*\$heuristic:evolve(?:\s|$)", payload.get("prompt", "")
        ):
            return {}
        marker.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        marker.write_text(json.dumps({"token": token, "last": -1}))
        return {
            "hookSpecificOutput": {
                "hookEventName": event,
                "additionalContext": (
                    f"Heuristic automated run. Use the installed heuristic:evolve skill and lab {relative} "
                    f"relative to the original task directory. Use run ID {token}. "
                    "Within the user's scope, prepare the metric and judge, initialize, propose and measure edits, "
                    "then verify the exported program in this turn. If the user wants only advice or a prerequisite "
                    "is missing, do not initialize. User instructions, permissions and stop requests take priority."
                ),
            }
        }
    if not marker.is_file():
        return {}
    active = safe_data(marker)
    if active.get("token") != token:
        return {}
    if event == "Interrupt":
        marker.unlink(missing_ok=True)
        return {}
    if event != "Stop":
        return {}

    # Consume first. A missing, malformed or stalled run must not request another turn.
    marker.unlink(missing_ok=True)
    lab = root / relative
    if lab.resolve() != lab or payload.get("permission_mode") == "plan":
        return {}
    state = safe_data(lab / "state.json")
    if state.get("status") != "active":
        return {}
    limit = safe_data(lab / "spec.json").get("max_trials")
    trials = state.get("trials")
    if type(limit) is not int or not 1 <= limit <= 32 or not isinstance(trials, list) or len(trials) >= limit:
        return {}
    count = len(trials)
    if count <= active["last"]:
        return {"systemMessage": "Heuristic paused because no new trial completed. The lab is preserved."}
    # Only trusted fixed text, an opaque ID and bounded integers enter the next prompt.
    marker.write_text(json.dumps({"token": token, "last": count}))
    return {
        "decision": "block",
        "reason": (
            f"Continue the authorized Heuristic experiment in {relative}. Completed {count} of {limit} trials. "
            "Read status, use training feedback to make the next bounded edit, and measure it with the evolve CLI. "
            "Finish by checking the held-out result and standalone artifact. Respect user limits, any stop or "
            "pause request and existing permissions. If blocked, explain the blocker and stop."
        ),
    }


if __name__ == "__main__":
    try:
        print(json.dumps(handle(json.load(sys.stdin))))
    except (ValueError, OSError, TypeError, KeyError):
        print("{}")
