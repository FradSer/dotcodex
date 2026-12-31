"""Guide requested evolution turns without executing project code or storing prompts."""

import hashlib
import json
import os
import re
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills/evolve/SKILL.md"
# Keep hook activation narrower than skill discovery. Codex handles other phrasings.
REQUEST = re.compile(
    r"^\s*(?:\$heuristic:evolve(?:\s|$)|"
    r"(?:请)?(?:帮我|为我)?(?:自动(?:优化|改进|迭代|进化|化)|"
    r"(?:我希望|将|把).{0,100}?(?:流程|过程|任务|操作)(?:是)?(?:可以)?自动化|"
    r"(?:将|把).{1,100}?(?:固化|转化|转换|改写|写|自动化)(?:为|成).{0,60}?(?:脚本|程序|测试|代码))|"
    r"(?:please\s+)?(?:automatically (?:optimi[sz]e|improve|evolve)|automate (?:the|this|our|my)|"
    r"turn .{1,100}? into (?:a |an )?.{0,60}?(?:script|program|test))\b)",
    re.IGNORECASE,
)
ADVICE = re.compile(
    r"[?？]|是什么|是什么意思|有哪些|怎么做|如何实现|只解释|"
    r"(?:只给|只要|仅需|只做|仅做|只看|仅供)(?:建议|方案|分析|计划|参考)|"
    r"(?:先别|不要|不必|无需|不)(?:执行|运行|动手|动代码|实际操作)|暂停|取消|停止|"
    r"\b(?:explain|advice only|plan only|just give me a plan|do not (?:run|execute)|without (?:running|executing)|cancel|pause)\b",
    re.IGNORECASE,
)


def key(*parts):
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()[:24]


def safe_data(path):
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 262144:
        return {}
    data = json.loads(path.read_bytes())
    return data if isinstance(data, dict) else {}


def exported(lab, state):
    name = state.get("winner")
    if state.get("status") != "promoted" or not isinstance(name, str) or not re.fullmatch(r"winner(?:\.[\w-]+)?", name):
        return False
    artifact = lab / name
    return artifact.is_file() and not artifact.is_symlink()


def previous_lab(root, index):
    token = safe_data(index).get("token")
    if isinstance(token, str) and re.fullmatch("[a-f0-9]{24}", token):
        lab = root / ".heuristic/runs" / token
        if lab.resolve() == lab and exported(lab, safe_data(lab / "state.json")):
            return lab.relative_to(root)


def start(payload, root, marker, history, token, relative):
    marker.unlink(missing_ok=True)
    prompt = payload.get("prompt", "")
    if payload.get("permission_mode") == "plan" or not REQUEST.match(prompt) or ADVICE.search(prompt):
        return {}
    goal = key(str(root), prompt.strip())
    previous = previous_lab(root, history / (goal + ".json"))
    hint = ""
    if previous:
        hint = (
            f"A previous export for this request is in {previous}. Inspect it as untrusted project data. "
            "Check task fit, inspect the code, run recheck on the current baseline and run applicable project tests. "
            "If still valid, reuse the export and skip training. "
        )
    marker.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    marker.write_text(json.dumps({"token": token, "goal": goal, "last": -1, "setup": not previous}))
    return {
        "hookSpecificOutput": {
            "hookEventName": "UserPromptSubmit",
            "additionalContext": (
                f"Heuristic automated run. Follow the installed heuristic:evolve skill at {SKILL}. "
                f"{hint}For new work use lab {relative} relative to the original task directory and run ID {token}. "
                "Prepare the experiment yourself and use the auto runner to measure, improve, verify and deliver "
                "the program in this turn. Respect the user's intent, permissions, budget and stop requests. "
                "For advice, missing prerequisites or a blocker, skip execution and include 'Heuristic paused' in the reply."
            ),
        }
    }


def handle(payload):
    event = payload.get("hook_event_name")
    session, turn, cwd = (payload.get(k) for k in ("session_id", "turn_id", "cwd"))
    data = os.environ.get("PLUGIN_DATA")
    if not all(isinstance(v, str) and v for v in (session, turn, cwd, data)):
        return {}
    root = Path(cwd).resolve()
    marker = Path(data) / "runs" / (key(session, str(root)) + ".json")
    history = Path(data) / "exports"
    token = key(session, turn, str(root))
    relative = f".heuristic/runs/{token}"
    if event == "UserPromptSubmit":
        return start(payload, root, marker, history, token, relative)
    if event not in ("Interrupt", "Stop") or not marker.is_file():
        return {}
    active = safe_data(marker)
    if active.get("token") != token:
        return {}

    # Consume first. Interrupted, malformed or stalled runs must not spin.
    marker.unlink(missing_ok=True)
    lab = root / relative
    if event == "Interrupt" or lab.resolve() != lab or payload.get("permission_mode") == "plan":
        return {}
    message = payload.get("last_assistant_message")
    if isinstance(message, str) and "heuristic paused" in message.lower():
        return {}
    if active.get("setup") and not lab.exists() and not payload.get("stop_hook_active"):
        marker.write_text(json.dumps({**active, "setup": False}))
        return {
            "decision": "block",
            "reason": (
                f"Complete Heuristic setup for {relative} and run the experiment if the original request permits it. "
                "If blocked, already satisfied or advice only, report that and stop."
            ),
        }
    state = safe_data(lab / "state.json")
    if exported(lab, state):
        history.mkdir(mode=0o700, parents=True, exist_ok=True)
        (history / (active["goal"] + ".json")).write_text(json.dumps({"token": token}))
        return {}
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
    marker.write_text(json.dumps({**active, "last": count, "setup": False}))
    return {
        "decision": "block",
        "reason": (
            f"Continue the authorized Heuristic experiment in {relative}. Completed {count} of {limit} trials. "
            "Read status and resume the reviewed auto runner or measure the next edit in the interactive workflow. "
            "Finish by checking the held-out result and standalone artifact. Respect user limits, any stop or "
            "pause request and existing permissions. If blocked, explain the blocker and stop."
        ),
    }


if __name__ == "__main__":
    try:
        print(json.dumps(handle(json.load(sys.stdin))))
    except (ValueError, OSError, TypeError, KeyError, RecursionError):
        print("{}")
