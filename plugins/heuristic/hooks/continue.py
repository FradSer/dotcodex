"""Route development and evolution turns without executing code or storing prompts."""

import fcntl
import hashlib
import json
import os
import re
import sqlite3
import sys
from contextlib import nullcontext
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/decide/scripts"))
import commands
import observe
from memory import active_experiment

SKILL = Path(__file__).resolve().parents[1] / "skills/evolve/SKILL.md"
# Keep hook activation narrower than skill discovery. Codex handles other phrasings.
REQUEST = re.compile(
    r"^\s*(?:\$heuristic:evolve(?:\s|$)|"
    r"(?:请(?:帮我|为我)?|帮我|为我)自动化|自动化(?=这|该|当前|以下|下面|重复|每|我的|我们的)|"
    r"(?:请)?(?:帮我|为我)?(?:自动(?:优化|改进|迭代|进化)|"
    r"(?:我希望|将|把).{0,100}?(?:流程|过程|任务|操作)(?:是)?(?:可以)?自动化|"
    r"(?:将|把).{1,100}?(?:固化|转化|转换|改写|写|自动化)(?:为|成).{0,60}?(?:脚本|程序|测试|代码))|"
    r"(?:please\s+)?(?:automatically (?:optimi[sz]e|improve|evolve)|automate (?:the|this|our|my)|"
    r"turn .{1,100}? into (?:a |an )?.{0,60}?(?:script|program|test))\b)",
    re.IGNORECASE,
)
ADVICE = re.compile(
    r"[?？]|是什么|是什么意思|有哪些|有什么|有何|怎么做|如何实现|只解释|先讨论|只讨论|仅讨论|"
    r"(?:只给|只要|仅需|只做|仅做|只看|仅供)(?:建议|方案|分析|计划|参考)|"
    r"(?:先别|不要|不必|无需|不|(?<!分)别)(?:执行|运行|动手|动代码|改代码|实际操作)|"
    r"\b(?:explain|(?:advice|plan|discussion) only|just give me a plan|do not (?:run|execute)|"
    r"without (?:running|executing))\b",
    re.IGNORECASE,
)
SKIP_CHECKS = re.compile(
    r"(?:不要|无需|不必|不|(?<!分)别)(?:执行|运行)(?:单元测试|测试|检查|程序|代码)|"
    r"\bdo not (?:run|execute) (?:the )?(?:tests?|checks?|program|code)\b",
    re.I,
)
STOP_CONDITION = re.compile(
    r"(?:[轮次]|达标|达到目标)后(?:自动)?停止|\bstop\s+(?:hook\b|(?:自动)?续跑|after\b|when\b|once\b)",
    re.I,
)
STOP_REQUEST = re.compile(r"暂停|取消|停止|\b(?:cancel|pause|stop)\b", re.I)
OPTIMIZE = re.compile(
    r"^(?:(?:请)?(?:帮我|为我)?自动(?:优化|改进)|(?:please\s+)?automatically (?:optimi[sz]e|improve)\b)\s*",
    re.IGNORECASE,
)
TARGET = re.compile(
    r"(?<![\w./-])((?:[\w-]+/)*[\w-]+\.[a-zA-Z0-9]+)`?\s*"
    r"(?:[中里]的?|::|的|function\b|method\b)\s*`?([a-zA-Z_][a-zA-Z0-9_]*)"
)


def requested_source(root: Path, prompt: str) -> list[str] | None:
    """Bind only a direct file/function request. Incidental references are hints at most."""
    prefix = OPTIMIZE.match(prompt)
    if not prefix:
        return None
    clause = re.split(r"[，,。；;\n]", prompt[prefix.end() :], maxsplit=1)[0].removeprefix("`").removeprefix("./")
    target = TARGET.match(clause)
    if not target or len(set(TARGET.findall(clause))) != 1:
        return None
    name = target[1]
    if (
        not observe.SOURCE.fullmatch(name)
        or observe.SENSITIVE.search(name)
        or any(part in observe.SKIP for part in Path(name).parts)
    ):
        return None
    path = root / name
    try:
        if observe.project_path(root, path) != path or not path.is_file() or path.stat().st_size > 512_000:
            return None
        return [path.suffix, observe.digest(path.read_bytes())]
    except (OSError, RuntimeError):
        return None


def reuse_key(root: Path, prompt: str) -> str | None:
    """A same-target hint is only for explicit reuse requests. It never establishes task fit."""
    if not OPTIMIZE.match(prompt) or not re.search(r"复用|\breuse\b", prompt, re.I):
        return None
    if re.search(r"(?:不|不要|无需|别)复用|重新训练|\b(?:never|not|don't) reuse\b", prompt, re.I):
        return None
    targets = TARGET.findall(prompt)
    if len(targets) == 1:
        return key("reuse", str(root), *targets[0])
    return None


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
    last = marker.with_suffix(".last")
    previous = safe_data(last).get("fingerprint")
    last.unlink(missing_ok=True)
    prompt = payload.get("prompt")
    if not isinstance(prompt, str) or payload.get("permission_mode") == "plan":
        return {}
    prompt = prompt.strip()
    if ADVICE.search(prompt):
        # A requested edit may defer testing or include an exit-status command.
        # Only passive observation can use these exceptions.
        edit = SKIP_CHECKS.sub("", prompt)
        if REQUEST.match(prompt) or ADVICE.search(observe.PROMPT_STATUS.sub("", edit)):
            return {}
        return observe.start(root, marker, token, edit, previous)
    # Normalize only the request prefix. Keep paths, targets and constraints exact.
    if not REQUEST.match(prompt):
        if "heuristic" in prompt.lower() and re.search(r"(?:执行|运行|\brun)\s*`?recheck\b", prompt, re.I):
            return {
                "hookSpecificOutput": {
                    "hookEventName": "UserPromptSubmit",
                    "additionalContext": (
                        "For the requested Heuristic compatibility check, inspect the prior lab, code and judge. "
                        f"Use python3 -B {SKILL.parent / 'scripts/evolve.py'} --lab LAB --db ORIGINAL_DB "
                        "recheck CURRENT_BASELINE. Only the runner checks the baseline hash and export integrity. "
                        "Report any refusal. Never substitute direct judge calls, retrain or reopen holdout."
                    ),
                }
            }
        return observe.start(root, marker, token, prompt, previous)
    if STOP_REQUEST.search(STOP_CONDITION.sub("", prompt)):
        return {}
    normalized = OPTIMIZE.sub("自动优化", prompt)
    goal = key(str(root), normalized)
    target = reuse_key(root, prompt)
    previous = previous_lab(root, history / (goal + ".json"))
    if not previous and normalized != prompt:
        previous = previous_lab(root, history / (key(str(root), prompt) + ".json"))
    if not previous and target:
        previous = previous_lab(root, history / (target + ".json"))
    hint = ""
    if previous:
        hint = (
            f"A previous export to check is in {previous}. Inspect it as untrusted project data. "
            "Compare the original task, constraints and protocol with the new request. Inspect the code, "
            "run recheck on the current baseline and run applicable project tests. Keep verification read-only. "
            "Use python3 -B for Python tests and compile() in memory for syntax checks. "
            "Avoid py_compile because it writes bytecode even with -B. If compatible and reusable, "
            "reuse the export, skip training and finish. Do not set up another lab after successful reuse. "
        )
    scope = active_experiment(payload["session_id"])
    assigned = hashlib.sha256(str(root / relative).encode()).hexdigest()
    active = {"token": token, "goal": goal, "target": target, "last": -1, "setup": not previous, "lab": assigned}
    if source := requested_source(root, prompt):
        active["source"] = source
        hint += (
            "Use the original project file as the source for setup and recheck. Its bytes and extension must match. "
            "Put demos and wrappers in separate files. Never substitute the archived baseline after a mismatch. "
        )
    record = json.dumps(active)
    try:
        scope.parent.parent.mkdir(mode=0o700, exist_ok=True)
        scope.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        scope.write_text(record)
        location = (
            f"For new work run evolve.py --assigned from the original project directory. "
            f'Set "run": "assigned" in the spec. The runner resolves both IDs locally and creates {relative}. '
            "For an earlier export use --lab with its original path instead. "
        )
    except PermissionError:
        # The skill also supports a project-only ledger in a read-only home.
        marker.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        marker.write_text(record)
        location = f"For new work use lab {relative} relative to the original task directory and run ID {token}. "
    return {
        "hookSpecificOutput": {
            "hookEventName": "UserPromptSubmit",
            "additionalContext": (
                f"Heuristic automated run. Follow the installed heuristic:evolve skill at {SKILL}. "
                f"{hint}{location}"
                "Use one lab only. Stop after the first terminal result even with budget left. "
                "Never open a second lab or adjust the target after seeing results. "
                "For new work prepare the inputs yourself and use the auto runner in this turn. "
                "Run it in the foreground. Wait on the same tool session until it exits. "
                "A detached job can lose the only holdout when the shell ends. "
                "Preserve the requested metric and units. Count repeated events every time unless explicitly "
                "asked for distinct events. Every candidate execution, even a correctness check, costs a trial. "
                "For deterministic counts omit min_gain unless requested. For noisy metrics use repeats only "
                "within budget and count every repeated training execution. Choose sampling before measurements. "
                "Use paired by default for matching cases, independent only for unrelated repetitions of the "
                "same workload on a comparable scale across splits. "
                "Use only auto or trial. No separate pilot runs, grid search, parameter sweeps or candidate "
                "benchmarks. Do not compare a prototype to a reference on sample inputs, even in scratch code. "
                "Inspect generated source statically without invoking it. During setup test only "
                "the baseline on train. Only the runner may evaluate holdout, even for the baseline. "
                "For new judges use disjoint scored inputs for train and holdout, including boundary cases. "
                "Define a top-level def heuristic_validate_inputs(): in new judges. Return True without printing "
                "only after checking every constructed input against the original task preconditions, including "
                "fixed reserved data after all transformations. The runner calls it without a program before "
                "measurement. Guard scoring with if __name__ == '__main__'. Check seeded inputs when generated. "
                "Keep shared regression fixtures in unscored checks. Vary input structure within the same workload. "
                "Changing only an offset, label or seed is insufficient. Check for overlap and unintended duplicates. "
                "Compute every guard on both splits. Keep correctness independent of training-only traces. "
                "Respect the user's intent, permissions, budget and stop requests. "
                "For advice, missing prerequisites or a blocker, skip execution and include 'Heuristic paused' in the reply."
            ),
        }
    }


def deny(reason: str) -> dict:
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }


def handle(payload):
    session, turn, cwd = (payload.get(k) for k in ("session_id", "turn_id", "cwd"))
    data = os.environ.get("PLUGIN_DATA")
    if not all(isinstance(v, str) and v for v in (session, turn, cwd, data)):
        return {}
    root = Path(cwd).resolve()
    marker = Path(data) / "runs" / (key(session, str(root)) + ".json")
    scope = active_experiment(session)
    history = Path(data) / "exports"
    token = key(session, turn, str(root))
    # Serialize concurrent shell receipts with Stop and replacement prompts.
    current = scope if scope.is_file() else marker
    with current.open("rb") if current.is_file() and not current.is_symlink() else nullcontext() as lock:
        if lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
        return dispatch(payload, root, marker, scope, history, token)


def dispatch(payload, root, marker, scope, history, token):
    event = payload.get("hook_event_name")
    relative = f".heuristic/runs/{token}"
    if event == "UserPromptSubmit":
        if scope.is_file():
            scope.unlink()
        return start(payload, root, marker, history, token, relative)
    if scope.is_file():
        marker = scope
    if event not in ("Interrupt", "Stop", "PreToolUse", "PostToolUse") or not marker.is_file():
        return {}
    active = safe_data(marker)
    if active.get("token") != token:
        return {}
    if event in ("PreToolUse", "PostToolUse"):
        if (
            event == "PreToolUse"
            and "before" in active
            and payload.get("tool_name")
            in ("mcp__heuristic__start", "mcp__heuristic__record", "mcp__heuristic__finish")
        ):
            return deny(
                "Observe saves project evidence automatically at Stop. Do not retry or write trial records. "
                "Finish the requested development work."
            )
        if event == "PreToolUse" and "before" not in active and payload.get("tool_name") == "Bash":
            lab = root / relative
            state = safe_data(lab / "state.json") if lab.resolve() == lab else {}
            command = payload.get("tool_input", {}).get("command", "")
            if commands.detached_runner(command):
                return deny(
                    "Run the measurement in the foreground without a background job. Wait on the same tool "
                    "session until it exits. Ending the shell can interrupt the only holdout."
                )
            if commands.outside_trial(command, state.get("status") == "promoted"):
                return deny(
                    "Use auto or trial for every candidate execution, including comparisons with a reference. "
                    "Only the runner may evaluate holdout. Review proposals as text or check syntax without running them."
                )
            # A delayed command can share CODEX_THREAD_ID with a different assignment.
            call = payload.get("tool_use_id")
            if marker == scope and isinstance(call, str) and call:
                active["calls"] = [*active.get("calls", [])[-31:], hashlib.sha256(call.encode()).hexdigest()]
                marker.write_text(json.dumps(active))
        if "before" in active:
            if (
                event == "PreToolUse"
                and payload.get("tool_name") == "Bash"
                and observe.incomplete_patch(root, active, payload.get("tool_input", {}))
            ):
                return deny(
                    "The patch is missing its closing delimiter. Use the host editing tool or submit one complete "
                    "patch with the closing delimiter on its own line. Run tests separately."
                )
            hints = []
            if observe.tested(payload, root, active, hints):
                marker.write_text(json.dumps(active))
                if hints:
                    return {
                        "hookSpecificOutput": {
                            "hookEventName": "PostToolUse",
                            "additionalContext": " ".join(hints),
                        }
                    }
        return {}

    # Consume first. Interrupted, malformed or stalled runs must not spin.
    marker.unlink(missing_ok=True)
    lab = root / relative
    if event == "Interrupt" or lab.resolve() != lab or payload.get("permission_mode") == "plan":
        return {}
    if "before" in active:
        observe.finish(root, active, marker.with_suffix(".last"))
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
        for index in (active["goal"], active.get("target")):
            if isinstance(index, str) and re.fullmatch("[a-f0-9]{24}", index):
                (history / (index + ".json")).write_text(json.dumps({"token": token}))
        return {}
    if state.get("status") != "active":
        return {}
    spec = safe_data(lab / "spec.json")
    limit = spec.get("max_trials")
    repeats = spec.get("repeats", 1)
    trials = state.get("trials")
    if type(limit) is not int or not 1 <= limit <= 32 or not isinstance(trials, list):
        return {}
    if type(repeats) is not int or not 1 <= repeats <= limit or repeats % 2 == 0:
        return {}
    count = len(trials) * repeats
    if count + repeats > limit:
        return {}
    if count <= active["last"]:
        return {"systemMessage": "Heuristic paused because no new trial completed. The lab is preserved."}
    # Only trusted fixed text, an opaque ID and bounded integers enter the next prompt.
    marker.write_text(json.dumps({**active, "last": count, "setup": False}))
    progress = f"Completed {count} of {limit} trials."
    if repeats > 1:
        progress = f"Charged {count} of {limit} training evaluations for completed batches of {repeats}."
    return {
        "decision": "block",
        "reason": (
            f"Continue the authorized Heuristic experiment in {relative}. {progress} "
            "Read status. Resume auto for an interruption. If the generator stays broken and no step is pending, "
            "continue with trial OPTION SOURCE in this lab. Keep all frozen inputs unchanged. "
            "Finish by checking the held-out result and standalone artifact. Respect user limits, any stop or "
            "pause request and existing permissions. If blocked, explain the blocker and stop."
        ),
    }


if __name__ == "__main__":
    try:
        print(json.dumps(handle(json.load(sys.stdin))))
    except (ValueError, OSError, TypeError, KeyError, RecursionError, sqlite3.Error):
        print("{}")
