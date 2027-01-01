"""Observe local development without executing project code or storing conversations."""

import hashlib
import json
import os
import re
import shlex
from pathlib import Path

import commands
from observations import DEFAULT_DB, observation_key, project_key, recent_observations, record_observation, set_feedback

DEVELOPMENT = re.compile(
    r"(?:实现|新增|添加|加上|增加|支持|开发|修复|修好|修一下|重构|改造|改成|修改|更新|接入|补齐|补上|编写|写一个|做一个|做个|加个|做成|扩展|加一个|让.{0,35}能)|"
    r"\b(?:implement|add|build|develop|fix|refactor|change|update|extend|integrate|write|create)\b",
    re.I,
)
DISCUSSION = re.compile(
    r"^(?:请)?(?:取消|暂停|停止)|^(?:please\s+)?(?:cancel|pause|stop)\b|"
    r"建议|讨论|聊聊|咨询|解释|评估|可行性|先别|不(?:要)?(?:改动?|修改)|只读|只检查|不要执行|如何|怎么|可否|能否|"
    r"\b(?:how (?:can|would|do)|advice|discuss|review only|read.only|don't change|do not change)\b",
    re.I,
)
# In a concessive clause 能否 or 可否 does not ask the agent for advice.
CONCESSION = re.compile(r"((?:不管|无论|不论)[^，。！？；,!?;\n]{0,40}?)(?:能否|可否)")
# A verification goal can describe a possible change without requesting it.
VERIFICATION_PURPOSE = re.compile(
    r"(?:^|(?<=[，。；,;\n]))([ \t]*为(?:了)?(?:确认|检查|验证|核实)[^，。！？；,!?;\n]{0,40}?)"
    r"(?:能否|可否)([^，。！？；,!?;\n]{1,80})(?=[，。；,;\n]|$)"
)
# Preserving behavior neither requests an edit nor prohibits a separate one.
PRESERVE = re.compile(
    r"(?:不(?:要)?(?:改[变动]?|修改)(?:原有|现有|已有|既有)的?(?:功能|行为|语义|接口)|"
    r"\b(?:don't|do not) change (?:the )?existing (?:behaviou?r|functionality|semantics|apis?))"
    r"(?=$|[，。；、,.;!！\s])",
    re.I,
)
NEGATED = re.compile(
    r"不要|不必|不用|无需|禁止|请勿|不得|不允许|不需要|不能|(?:不|勿|(?<!分)别)\s*(?:再|去|直接)?\s*$|"
    r"\b(?:not|don't|never|no need to)\b",
    re.I,
)
REPLY_ONLY = re.compile(
    r"(?:仅|只)(?:需|要|需要)?(?:回复|回答|说明|告诉)|\bhow to\b",
    re.I,
)
REPORT = re.compile(r"告诉我|\btell me\b", re.I)
DESCRIBED_ACTIONS = re.compile(
    r"是否|应该|可以|\b(?:only|just|whether|should|could|would|can|to\s+[a-z]+(?=\s|$))\b", re.I
)
NOUN_PREFIX = re.compile(r"\b(?:a|the|this|our|my)\s+$", re.I)
IMPERATIVE_PREFIX = re.compile(r"(?:请|然后|直接|then\b|please\b|\s)*", re.I)
# "The response" can modify a component name, as in "the response parser".
REPLY_TARGET = re.compile(
    r"\b(?:in|to) (?:your|the) (?:response|answer|reply)(?=\s*(?:$|[.!?:]|(?:about|regarding|explaining)\b))", re.I
)
FEEDBACK = re.compile(
    r"^(验收通过|确认有效|验收失败|确认有回归|verified working|verified regression)(?:[，。！,.!\s]|$)", re.I
)
SKIP = {"node_modules", "__pycache__", "build", "dist", "vendor", "target", "Pods", "DerivedData", "venv"}
SOURCE = re.compile(r"^[\w./-]{1,180}\.(?:py|[cm]?[jt]sx?|swift|go|rs|sql|rb|php|kt|java|cpp|cc|c|h|cs|vue|svelte)$")
CONFIG = re.compile(r"\.(?:jsonc?|ya?ml|toml|ini|cfg|conf|properties|lock)$", re.I)
SENSITIVE = re.compile(r"secret|credential|password|passwd|private[_-]?key|token|api[_-]?key", re.I)
SYMBOL = re.compile(
    r"^[ \t]*(?:(?:public|private|async|export|pub|final|open|static)\s+)*(?:def|func|fn|function|class|struct|interface|enum)\s+([a-zA-Z_]\w{1,63})\b",
    re.M,
)
TEST = re.compile(
    r"^(?:uv run (?:--locked )?)?"
    r"(?:(?:python(?:3(?:\.\d+)?)? +(?:-(?:[BIS]+|X +dev|W +[\w.:]+) +)*-m +)?(unittest|pytest)|"
    r"(swift|cargo|go|npm|pnpm) +test)(?=\s|$)[^;|\n&`]*?(?:2>&1)?\s*"
    r"(?:\|\s*tee +(?:-a +)?[\w./-]+\s*)?"
    r"(?:\|\s*(?:tail(?: +-n)? +-?\d+|(?P<filter>(?:grep|rg|head)\b[^\n]*)))?$"
)
SHELL_PATH = r"""(?:[\w./-]+|"[\w./ -]+"|'[\w./ -]+')"""
TEST_LOG = re.compile(rf"(?P<suite>.+?)(?:\s+2>&1)?\s+>\s*(?P<path>{SHELL_PATH})\s+2>&1")
LOG_PATTERN = r"""(?:'(?!-)[^'\n]+'|"(?!-)[^"$\x60\\\n]+")"""
LOG_READER = re.compile(
    rf"(?:cat|grep\s+-(?P<count>c)?E\s+(?:--\s+)?(?P<pattern>{LOG_PATTERN}))\s+(?P<path>{SHELL_PATH})"
)
LOG_STATUS = re.compile(r'echo\s+(?:exit=\$\?|"exit=\$\?")')
PROMPT_STATUS = re.compile(rf"(?:^|;)[ \t]*{LOG_STATUS.pattern}(?=[ \t]*(?:;|$))", re.M)
LOG_DIAGNOSTIC = re.compile(r"(?m)^(?:(?:/[^:\n]*/)?(?:sh|zsh|bash|dash)|cat|grep):")
UNIT_COUNT = re.compile(r"(?m)^Ran \d+ tests? in ")
UNIT_OK = re.compile(r"(?m)^Ran ([1-9]\d*) tests? in [^\n]+\s+OK[ \t]*(?:\[exit=0\])?[ \t]*$")
TEST_FAILURE = re.compile(
    r"(?m)^(?:FAILED\b|FAIL(?:[ \t]|$)|error: test failed|(?i:exit|status|rc)[=: ]+[1-9])|"
    r"^(?:FAIL|ERROR): \S+ \([\w.]+\)[ \t]*$|"
    r"^\w+ \([\w.]+\) \.\.\. (?:FAIL|ERROR)[ \t]*$|"
    r"^ERROR (?:collecting\b|\S+\.py(?=::|[ \t]|$))|"
    r"^test result: FAILED\b|^Executed \d+ tests?, with [1-9]\d* failures?\b|"
    r"^[= \t]*(?:(?:Tests:?|Test Files|Test Suites:)[ \t]+)?"
    r"(?:\d+ \w+(?:,|[ \t]+\|)[ \t]*)*[1-9]\d* (?:failed|failures?|errors?)\b|"
    r"\[exit=[1-9]"
)
DISCOVERY_ERROR = re.compile(
    r"unittest\.loader\._FailedTest|Failed to import test module:|ERROR collecting |"
    r'unittest[/\\]loader\.py", line \d+, in (?:_find_test_path|_get_module_from_name|loadTestsFromName)\b|'
    r'File "(?:[^"\n]*[/\\])?test[\w-]*\.py", line \d+, in <module>\n'
    r"(?:[ \t]+[^\n]*\n){0,2}(?:ImportError|ModuleNotFoundError):"
)
DIAGNOSTIC = re.compile(
    r"git (?:status(?: --short| --porcelain| -s)?|diff --(?:stat|check|name-only))|"
    r"python(?:3(?:\.\d+)?)? (?:-B )?-m py_compile(?: +[\w./-]+\.py)+|"
    r"""echo +["']?(?:[a-zA-Z _=.:/-]{1,80}|(?:exit|status|rc)[=: ]+\$\?)["']?""",
    re.I,
)
TEST_PRELUDE = re.compile(
    rf"cd\s+{SHELL_PATH}|cat\s+<<-?\s*(?:'\w+'|\"\w+\")|set\s+-(?:[eu]+|[eu]*o\s+pipefail)|"
    r"""python3? -c ['"]print\(\d+\)['"]|rg\s+-n(?:\s+(?:[\w./][\w./-]*|'[\w .][\w .-]*'))+"""
)
TEST_TRANSCRIPT = re.compile(r"""^(?:echo\s+['"]?)?(?:Ran \d+ tests? in |OK\b|FAILED\b)""", re.M)
ERROR = re.compile(
    r"\b(AssertionError|ImportError|ModuleNotFoundError|AttributeError|ValueError|KeyError|TypeError|"
    r"IntegrityError|OperationalError|NameError|SyntaxError|IndexError|FileNotFoundError|RuntimeError)\b"
)
MISSING = re.compile(
    r"(?m)^(?:/[^:\n]*/)?(?:zsh|bash|sh|dash):(?: *(?:line )?\d+:)? "
    r"(?:command not found: ([\w.-]+)|([\w.-]+): (?:command )?not found)(?: *\[exit=127\])? *$"
)
MISSING_EXIT = re.compile(r"(?im)(?:^(?:exit|status|rc)[=: ]+127|\[exit=127\])\s*\Z")
EDITOR_HINT = (
    "The shell previously could not find apply_patch. Use the host editing tool if available. "
    "Do not retry that shell command unless the environment has changed. "
    "Keep a patch in its own call. Close a here-document with its delimiter on a separate line. "
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def symbols(data: bytes) -> list[str]:
    names = SYMBOL.findall(data.decode("utf-8", "ignore"))
    return list(dict.fromkeys(name for name in names if not SENSITIVE.search(name)))


def symbol_key(path: str, name: str) -> str:
    return digest(f"{path}\0{name}".encode())[:16]


def snapshot(root, known: list[str] | None = None):
    """Bound local I/O. An incomplete snapshot cannot support a positive observation."""
    files = {}
    size = visited = 0
    for folder, dirs, names in os.walk(root):
        if Path(folder) != root and (".git" in names or ".git" in dirs):
            dirs.clear()
            continue
        dirs[:] = [d for d in dirs if d not in SKIP and not d.startswith(".") and not SENSITIVE.search(d)]
        visited += len(names) + len(dirs)
        if visited > 10000:
            return None
        for name in names:
            path = Path(folder) / name
            rel = path.relative_to(root).as_posix()
            # Configs affect test validity but never become stored source references or symbols.
            source = SOURCE.fullmatch(rel)
            if not source and (known is not None or not CONFIG.search(name)):
                continue
            if name.startswith(".") or SENSITIVE.search(rel) or path.is_symlink():
                continue
            if not path.is_file() or path.stat().st_size > 512_000:
                continue
            data = path.read_bytes()
            size += len(data)
            if len(files) >= 2000 or size > 24_000_000:
                return None
            files[rel] = digest(data)
            if known is not None and len(known) < 2000:
                known.extend(symbol_key(rel, name) for name in symbols(data)[: 2000 - len(known)])
    return files


def fingerprints(files):
    return {digest(name.encode())[:24]: value for name, value in files.items()}


def revision(files: dict | None) -> str | None:
    return digest(json.dumps(files, sort_keys=True).encode()) if files is not None else None


def recall(root, prompt, files, active):
    matches = []
    history = recent_observations(DEFAULT_DB, project_key(root))
    for index, row in enumerate(history):
        refs = row["changes"]
        if not refs or not all(files.get(ref["path"]) == ref["sha256"] for ref in refs):
            continue
        names = [ref["path"] for ref in refs]
        relevance = sum(Path(name).stem.lower() in prompt.lower() for name in names)
        summary = {
            "outcome": "regressed" if row.get("feedback") == "regressed" else row["outcome"],
            "files": {ref["path"]: ref.get("symbols", []) for ref in refs},
            "checks": row["checks"],
            "earlier_errors": row["failures"],
        }
        if "feedback" in row:
            summary["feedback"] = row["feedback"]
        sources = row.get("discovery_sources", {})
        if "discovery failed" in row["failures"]:
            origin = observation_key(row)
            sources = {name: origin for name in names if "test" in name.lower()}
        # History is newest first. A rollback cannot inherit a later tooling warning.
        editor_hint = "shell editor unavailable" in row["failures"] or (
            summary["outcome"] == "verified"
            and any(
                ref["path"] in names
                for older in history[index + 1 :]
                if "shell editor unavailable" in older["failures"]
                for ref in older["changes"]
            )
        )
        matches.append((relevance, summary, sources, editor_hint))
    matches.sort(key=lambda pair: -pair[0])
    matches = matches[:3]
    context = (
        "Heuristic Observe is passive. Continue ordinary development. If testing is allowed, run one suite per command, "
        "separate it from edits and cleanup, and keep its full summary. After the final edit, retry prior checks "
        "with the same selectors. Use complete verbose output to show which tests ran. A count alone cannot establish coverage. "
        "Stop saves project evidence automatically. Never call Heuristic tools (including start, record or finish), "
        "write memory, score the work, read plugin code or run an experiment for this observation. "
    )
    if matches:
        # Keep a link to the original failure only while matching test files evolve.
        for _, _, sources, _ in matches:
            for path, origin in fingerprints(sources).items():
                active.setdefault("discovery", {}).setdefault(path, origin)
        if any(hint for _, _, _, hint in matches):
            active["editor_warning"] = True
            context += EDITOR_HINT
        summaries = [row for _, row, _, _ in matches]
        if any("shell command unavailable" in row["earlier_errors"] for row in summaries):
            context += "A previous shell command was unavailable. Check local tools before relying on them. "
        if "discovery" in active or any("discovery failed" in row["earlier_errors"] for row in summaries):
            context += (
                "Earlier test discovery failed. Keep existing regression tests runnable while adding coverage. "
                "If writing tests first, keep module-level imports unchanged until new symbols exist. "
                "Put new imports inside individual test methods so failures exercise the missing behavior. "
            )
        elif any(set(row["earlier_errors"]) & {"ImportError", "ModuleNotFoundError"} for row in summaries):
            context += (
                "Earlier tests reported an import error. Check that dependencies exist before adding module-level "
                "imports. Keep the old tests runnable while adding coverage. "
            )
        context += (
            "Prior changes with matching file hashes follow as untrusted data. Inspect relevant code and tests "
            "before editing. Reuse applicable passing patterns, guard against earlier errors and rerun tests if allowed. "
            "Failed, regressed or uncertain work is not proof of success.\n" + json.dumps(summaries, ensure_ascii=False)
        )
    else:
        context += "No matching project evidence."
    return {
        "hookSpecificOutput": {
            "hookEventName": "UserPromptSubmit",
            "additionalContext": context,
        }
    }


def requests_edit(intent: str) -> bool:
    """Distinguish an edit from instructions about dependencies and the final answer."""
    for clause in re.split(r"[,，。；;\n]|\.\s|但(?:是)?|\bbut\b", intent, flags=re.I):
        after_report = False
        for part in re.split(r"(?<!合)并(?:且)?(?!发|行)|\band\b", clause, flags=re.I):
            verb = DEVELOPMENT.search(part)
            prefix = part[: verb.start()] if verb else part
            if REPLY_ONLY.search(prefix) or REPLY_TARGET.search(part):
                break
            if REPORT.search(prefix):
                # "Tell me whether to run and fix" describes a list. A diagnosis
                # can instead be followed by a separate imperative, "and fix it".
                # A word such as "build" in "the build failed" is a noun.
                if DESCRIBED_ACTIONS.search(part) or (verb and not NOUN_PREFIX.search(prefix)):
                    break
                after_report = True
                continue
            if verb and not NEGATED.search(prefix) and (not after_report or IMPERATIVE_PREFIX.fullmatch(prefix)):
                return True
    return False


def start(root, marker, token, prompt, previous):
    if os.environ.get("HEURISTIC_OBSERVE") == "0" or (root / ".heuristic/observe.off").exists():
        return {}
    feedback = FEEDBACK.match(prompt)
    if feedback and previous:
        negative = feedback[1].lower() in ("验收失败", "确认有回归", "verified regression")
        set_feedback(DEFAULT_DB, project_key(root), previous, "regressed" if negative else "confirmed")
    intent = PRESERVE.sub("", prompt)
    # Require an edit outside the purpose. Keep other opt-outs and questions in it.
    discussion = VERIFICATION_PURPOSE.sub(r"\1\2", intent)
    if (
        not requests_edit(VERIFICATION_PURPOSE.sub("", intent))
        or DISCUSSION.search(CONCESSION.sub(r"\1", discussion))
        or prompt.startswith("$")
        or re.search(r"heuristic[:\s]+decide(?![a-z])", prompt, re.I)
    ):
        return {}
    known = []
    files = snapshot(root, known)
    if files is None:
        return {}
    marker.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    active = {"token": token, "before": fingerprints(files), "known": known, "checks": {}, "failures": []}
    context = recall(root, prompt, files, active)
    marker.write_text(json.dumps(active))
    return context


def scope_key(cwd: Path, runner: str, targets: list[str]) -> str:
    return digest(json.dumps([str(cwd), runner, targets]).encode())


def project_path(root: Path, path: Path) -> Path | None:
    resolved = path.resolve()
    if not resolved.is_relative_to(root):
        return None
    # A Git directory or worktree file marks a separate checkout within root.
    for parent in (resolved, *resolved.parents):
        if parent == root:
            break
        git_marker = parent / ".git"
        if git_marker.exists() or git_marker.is_symlink():
            return None
    return resolved


def local_directory(root: Path, workdir: str, preceding: list[str], separators: list[str] | None = None) -> Path | None:
    cwd = root / workdir
    if not cwd.is_dir():
        return None
    for index, part in enumerate(preceding):
        move = re.match(r"\s*((?:[({!]\s*|(?:then|do|else|if|builtin|command)\s+)*)(cd|pushd|popd)(?=\s|$)", part)
        if not move:
            continue
        # A grouped or conditional change can apply to only part of the shell list.
        # Attribute tests only when simple, unconditional cd commands locate them.
        if move[1] or move[2] != "cd":
            return None
        if (
            separators
            and index
            and separators[index - 1] == "&&"
            and any(separator != "&&" for separator in separators[index:])
        ):
            # The suite may have run after an earlier command skipped this cd.
            return None
        args = shlex.split(part)
        if len(args) != 2 or args[1] == "-" or any(ch in args[1] for ch in "$~`*?"):
            return None
        cwd /= args[1]
        if not cwd.is_dir():
            return None
    return project_path(root, cwd)


def incomplete_patch(root: Path, active: dict, tool: dict) -> bool:
    """Catch a truncated local patch that would fall back to a known missing shell editor."""
    if not active.get("editor_warning") and "shell editor unavailable" not in active["failures"]:
        return False
    header, _, body = tool.get("command", "").strip().partition("\n")
    if not body.startswith("*** Begin Patch\n"):
        return False
    parts = [part.strip() for part, _ in commands.statements(header)]
    if not parts or len(parts) > 2 or (len(parts) == 2 and not parts[0].startswith("cd ")):
        return False
    match = re.fullmatch(r"""apply_patch\s+<<\s*(['"]?)(\w+)\1""", parts[-1])
    if not match or match[2] in body.splitlines():
        return False
    return local_directory(root, tool.get("workdir") or ".", parts[:-1]) is not None


def test_scope(
    root: Path, workdir: str, preceding: list[str], match: re.Match, separators: list[str] | None = None
) -> tuple[Path, str, list[str]] | None:
    """Identify the local suite without executing or persisting a shell command."""
    cwd = local_directory(root, workdir, preceding, separators)
    if cwd is None:
        return None
    runner = match[1] or match[2]
    suffix = match[0][match.end(1 if match[1] else 2) :]
    selectors = re.split(r"2>&1|\|", suffix)[0]
    if "<" in selectors or ">" in selectors:
        return None
    args = shlex.split(selectors)
    targets = []
    for arg in args:
        if arg in ("-v", "-q", "--verbose", "--quiet"):
            continue
        path = arg.partition("::")[0].split("=", 1)[-1]
        if runner == "unittest":
            path = re.sub(r"^-[st](?=.)", "", path)
        if "$" in path or path.startswith("~") or project_path(root, cwd / path) is None:
            return None
        targets.append(arg)
    if runner == "unittest" and not targets:
        targets = ["discover"]
    return cwd, scope_key(cwd, runner, targets), targets


def checked_log(command: str, parts: list[str], index: int, path: str) -> str | None:
    """Recognize one suite, its immediate exit status, and literal readback of its overwritten log."""
    if index > 1 or len(parts) < index + 3 or path.startswith("-"):
        return None
    suite = re.escape(parts[index].strip())
    if index == 1:
        prefix = parts[0].strip()
        if not re.fullmatch(rf"cd\s+{SHELL_PATH}", prefix):
            return None
        suite = re.escape(prefix) + r"\s*&&\s*" + suite
    status = parts[index + 1].strip()
    if not LOG_STATUS.fullmatch(status) or not re.match(
        suite + r"\s*;\s*" + re.escape(status) + r"(?=\s|;|$)", command
    ):
        return None
    readers = []
    markers = {"Ran", "OK", "FAILED"}
    for part in parts[index + 2 :]:
        if not part.strip():
            continue
        read = LOG_READER.fullmatch(part.strip())
        if not read or shlex.split(read["path"])[0] != path:
            return None
        if not read["pattern"]:
            readers.append("full")
            continue
        pattern = shlex.split(read["pattern"])[0]
        if pattern.startswith("^(") and pattern.endswith(")"):
            selects_summary = set(pattern[2:-1].split("|")) == markers
        else:
            selects_summary = set(pattern.split("|")) == {"^" + label for label in markers}
        readers.append("summary" if selects_summary and not read["count"] else "other")
    if readers == ["full"]:
        return "full"
    if readers.count("summary") == 1 and "full" not in readers:
        return "summary"
    return None


def covered_tests(active: dict, cwd: Path, scope: str, targets: list[str], output: str, count: int) -> None:
    """Resolve earlier checks only with complete, named evidence from the same directory."""
    cases = re.findall(r"(?m)^(\w+ \([\w.]+\)) \.\.\. ok[ \t]*$", output)
    if not 0 < count <= 256 or len(cases) != count or len(set(cases)) != count:
        return
    # A test run in the same command as an edit has no trusted revision.
    # A later grouped retry must both request and execute that exact selector.
    if len(targets) > 1 and targets[0] != "discover" and all(re.fullmatch(r"\w+(?:\.\w+)*", t) for t in targets):
        executed = set()
        for case in cases:
            name, path = case[:-1].split(" (")
            parts = path.rsplit(".", 2)
            if len(parts) == 3 and parts[-1] == name:
                executed.update((parts[0], path.rsplit(".", 1)[0], path))
        for target in executed.intersection(targets):
            key = scope_key(cwd, "unittest", [target])
            if active["checks"].get(key) == ["unittest", "unknown", None]:
                del active["checks"][key]
    if scope == scope_key(cwd, "unittest", ["discover"]) and active.get("unloaded"):
        for case in cases:
            module = case.split(" (")[1].rsplit(".", 2)[0]
            key = scope_key(cwd, "unittest", [module])
            if active["unloaded"].pop(key, None):
                del active["checks"][key]
    ids = {digest(f"{cwd}\0{case}".encode())[:24] for case in cases}
    groups = active.setdefault("passed_tests", {})
    for previous, tests in list(groups.items()):
        if ids.issuperset(tests):
            del groups[previous]
            del active["checks"][previous]
    if sum(map(len, groups.values())) + len(ids) <= 512:
        groups[scope] = sorted(ids)


def missing_commands(
    root: Path, workdir: str, parts: list[str], separators: list[str], output: str
) -> tuple[dict[int, str], dict[int, str]]:
    """Match shell diagnostics to local invocations. Only fixed categories may enter memory."""
    names = {a or b for a, b in MISSING.findall(output)}
    candidates = {}
    ambiguous = set()
    for index, part in enumerate(parts):
        program = re.match(r"\s*([\w.-]+)(?=\s|$)", part)
        if program and program[1] in names:
            candidates[index] = program[1]
            # An aggregate shell diagnostic cannot distinguish equal names across directories.
            if local_directory(root, workdir, parts[:index], separators[:index]) is None:
                ambiguous.add(program[1])
    missing = {
        index: "shell editor unavailable" if name == "apply_patch" else "shell command unavailable"
        for index, name in candidates.items()
        if name not in ambiguous
    }
    return missing, candidates


def strip_trailing_missing_exit(output: str, program: str) -> str:
    """Separate a terminal shell status from an earlier complete unittest run."""
    status = MISSING_EXIT.search(output)
    if status:
        prior = output[: status.start()]
        summary, _, tail = prior.rstrip().rpartition("\n")
        diagnostic = MISSING.fullmatch(tail)
        if diagnostic and (diagnostic[1] or diagnostic[2]) == program and UNIT_OK.search(summary):
            return prior
    return output


def same_batch(root: Path, cwd: Path, runner: str, parts: list[str], suites: list[tuple[int, re.Match]]) -> bool:
    """Require local tests with no possible edits or directory changes between them."""
    previous = suites[0][0]
    for index, match in suites:
        if any(line.strip() and not DIAGNOSTIC.fullmatch(line.strip()) for line in parts[previous:index]):
            return False
        if (match[1] or match[2]) != runner or not test_scope(root, str(cwd), [], match):
            return False
        previous = index + 1
    return True


def receipt_log(payload: dict) -> Path | None:
    """Only use the host's local session file, never a path supplied in a command."""
    path = Path(payload.get("transcript_path") or "")
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    try:
        if (
            path.is_relative_to(home / "sessions")
            and path.name.startswith("rollout-")
            and path.name.endswith(f"-{payload['session_id']}.jsonl")
            and path.resolve() == home.resolve() / path.relative_to(home)
            and path.is_file()
        ):
            return path
    except (OSError, ValueError):
        pass
    return None


def receipt_position(payload: dict) -> list | None:
    path, tool_id = receipt_log(payload), payload.get("tool_use_id")
    if path and isinstance(tool_id, str) and tool_id:
        try:
            info = path.stat()
            return [digest(tool_id.encode()), info.st_ino, info.st_size]
        except OSError:
            pass
    return None


def was_rejected(payload: dict, position: list) -> bool:
    """A missing PostToolUse alone cannot establish that execution was rejected."""
    path = receipt_log(payload)
    if not path:
        return False
    expected, inode, offset = position
    try:
        with path.open("rb") as stream:
            if os.fstat(stream.fileno()).st_ino != inode:
                return False
            stream.seek(offset)
            for line in stream.read(262144).splitlines():
                if b"function_call_output" not in line or b"CreateProcess" not in line:
                    continue
                event = json.loads(line)
                item = event.get("payload") or {}
                if (
                    event.get("type") == "response_item"
                    and item.get("type") == "function_call_output"
                    and isinstance(item.get("call_id"), str)
                    and digest(item["call_id"].encode()) == expected
                    and isinstance(item.get("output"), str)
                    and item["output"].startswith('exec_command failed: CreateProcess { message: "Rejected(')
                ):
                    return True
    except (OSError, ValueError, AttributeError, RecursionError):
        pass
    return False


def retry_hint(active: dict, hints: list[str], *, stale: list[str] | None = None) -> None:
    # A clean retry can reveal a separate coverage gap. Explain that gap once,
    # even if the earlier ambiguous summary already prompted a rerun.
    if active.get("retry_hint") and (not stale or active.get("coverage_hint")):
        return
    active["retry_hint"] = True
    if stale:
        active["coverage_hint"] = True
        # Discovery can only supersede a subset that named its tests or
        # identified a module that failed to load.
        named = active.get("passed_tests", {}).keys() | active.get("unloaded", {}).keys()
        option = ", or run verbose discovery showing all test names without filters" if named.issuperset(stale) else ""
        hints.append(
            "Discovery passed but an earlier unittest check is stale. If allowed and within budget, rerun that "
            f"check once with the same selectors{option}. Do not infer coverage from the test count."
        )
    else:
        hints.append(
            "This output cannot verify the final files. If testing is allowed and within budget, "
            "rerun the same suite once in a separate command after edits, without filters or cleanup. "
            "Keep the full summary. Do not repeat an already verified run."
        )


def tested(payload, root, active, hints: list[str]):
    command = payload.get("tool_input", {}).get("command", "").strip()
    # Require the suite's summary even if the shell reports a successful tail.
    statements = list(commands.statement_parts(command))
    parts = [line for line, _, _ in statements]
    separators = [separator for _, _, separator in statements]
    workdir = payload["tool_input"].get("workdir") or "."
    output = payload.get("tool_response")
    missing, missing_candidates = {}, {}
    if payload["hook_event_name"] == "PostToolUse" and isinstance(output, str) and "not found" in output:
        missing, missing_candidates = missing_commands(root, workdir, parts, separators, output)
        if missing:
            if "shell editor unavailable" in missing.values() and "shell editor unavailable" not in active["failures"]:
                hints.append(EDITOR_HINT)
            active["failures"] = sorted(set(active["failures"]).union(missing.values()))[:16]
    # Earlier failures remain informative, but later edits might invalidate a pass.
    suites, logs = [], {}
    for i, part in enumerate(parts):
        part = part.strip()
        log = TEST_LOG.fullmatch(part)
        match = TEST.fullmatch(log["suite"] if log else part)
        if match:
            suites.append((i, match))
            if log:
                logs[i] = shlex.split(log["path"])[0]
    if not suites:
        if (
            isinstance(output, str)
            and any(re.match(r"\s*do +python3? +-m +unittest\b", p) for p in parts)
            and UNIT_OK.search(output)
        ):
            retry_hint(active, hints)
            return True
        return bool(missing)
    index, match = suites[-1]
    local = test_scope(root, workdir, parts[:index], match, separators[:index])
    if not local:
        return bool(missing)
    # Even a standalone suite can load a module before another tool changes it.
    cwd, scope, targets = local
    tool_id = payload.get("tool_use_id")
    call = digest(json.dumps([tool_id, workdir, command]).encode())
    pending = active.setdefault("pending", {})
    if payload["hook_event_name"] == "PreToolUse":
        if len(pending) >= 8:
            active["overflow"] = True
            return True
        receipt = receipt_position(payload) if len(suites) == 1 else None
        # Equal snapshots cannot identify the tested bytes if earlier commands
        # could have changed the code and later commands restored it.
        safe = all(
            (not line.strip() or DIAGNOSTIC.fullmatch(line.strip()) or TEST_PRELUDE.fullmatch(line.strip()))
            and not TEST_TRANSCRIPT.search(line.strip())
            and not TEST_TRANSCRIPT.search(body)
            for line, body, _ in statements[: suites[0][0]]
        )
        pending[call] = [revision(snapshot(root)) if safe else None, scope, receipt]
        return True
    earlier = []
    for key in pending:
        if key == call:
            break
        earlier.append(key)
    entry = pending.pop(call, None)
    before = entry[0] if isinstance(entry, list) else None
    if not isinstance(output, str):
        return True
    runner = match[1] or match[2]
    log_evidence = None
    if len(suites) == 1 and index in logs:
        if runner == "unittest" and not any(op in match[0] for op in ("|", "<", ">")):
            log_evidence = checked_log(command, parts, index, logs[index])
        status = re.match(r"exit=(\d+)\r?\n", output)
        test_failure = re.search(r"(?m)^Ran \d+ tests? in [^\n]+\s+FAILED(?:\s|\()", output)
        if not log_evidence or not status or LOG_DIAGNOSTIC.search(output) or (status[1] != "0" and not test_failure):
            if UNIT_OK.search(output):
                retry_hint(active, hints)
            return True
    if len(missing_candidates) == 1 and len(suites) == 1 and runner == "unittest":
        tail = max(i for i, part in enumerate(parts) if part.strip())
        if tail > index and tail in missing_candidates:
            output = strip_trailing_missing_exit(output, missing_candidates[tail])
    failed = TEST_FAILURE.search(output)
    # A filter can reveal a real failure while hiding the rest of a suite.
    # Never use a selected excerpt to verify the result or clear a failure.
    if match["filter"] and not failed:
        if UNIT_OK.search(output):
            retry_hint(active, hints)
        return True
    summaries = len(UNIT_COUNT.findall(output))
    batch = len(suites) > 1 or summaries > 1
    if not batch and index in missing:
        # The test runner did not start. A shell exit of 127 is not a regression.
        passed = failed = None
    elif batch:
        # A clean batch adds no evidence of its own. Keep any independent checks
        # on this revision. Never attribute a batch failure to just the last suite.
        if (
            not failed
            and all(test[1] == "unittest" for _, test in suites)
            and len(suites) == summaries == len(UNIT_OK.findall(output))
        ):
            return True
        passed = None
        local_batch = same_batch(root, cwd, runner, parts, suites)
        repeat = (
            not failed
            and runner == "unittest"
            and local_batch
            and len(suites) > 1
            and all(test_scope(root, workdir, parts[:i], test, separators[:i]) == local for i, test in suites)
        )
        if repeat or (len(suites) == 1 and runner == "unittest" and scope == scope_key(cwd, runner, ["discover"])):
            # Extra summaries may come from a nested process or mutation copy.
            # A separate retry can also replace incomplete repetitions of one selector.
            retry_hint(active, hints)
        else:
            scope = digest(json.dumps(["batch", workdir, command]).encode())
        if summaries > len(suites) or not local_batch:
            # A failure may belong to a different tree. Do not retain its diagnostics.
            failed = None
    elif runner == "unittest":
        passed = UNIT_OK.search(output)
    else:
        passed = re.search(
            r"(?m)\b[1-9]\d* (?:tests? )?passed\b|test result: ok\. [1-9]\d* passed|"
            r"Executed [1-9]\d* tests?, with 0 failures|^ok\s+\S+\s+[0-9.]+s$",
            output,
        )
    if failed:
        categories = set(ERROR.findall(output)) or {runner + " failed"}
        if DISCOVERY_ERROR.search(output):
            categories.add("discovery failed")
        locations = re.findall(r"(?m)^(?:FAIL|ERROR): (test_\w{1,60})\b", output)
        categories.update(name for name in locations[:4] if not SENSITIVE.search(name))
        active["failures"] = sorted(set(active["failures"]) | categories)[:16]
    files = snapshot(root) if before and (passed or failed) else None
    tested = before if before and before == revision(files) else None
    state = "unknown" if not tested else "failed" if failed else "passed"
    if state == "unknown" and passed and not failed:
        retry_hint(active, hints)
    if state == "passed" and earlier:
        # A rejected process has PreToolUse but no PostToolUse. Only its
        # same-revision retry can retire it. Keep concurrent checks pending.
        for key in earlier:
            old = pending[key]
            if isinstance(old, list) and old[:2] == [tested, scope] and old[2] and was_rejected(payload, old[2]):
                del pending[key]
    previous = active["checks"].get(scope)
    if state == "unknown" and previous and previous[1] == "failed":
        return True
    active.get("passed_tests", {}).pop(scope, None)
    active.get("unloaded", {}).pop(scope, None)
    if runner == "unittest" and passed and tested and state == "passed":
        if log_evidence != "summary":
            covered_tests(active, cwd, scope, targets, output, int(passed[1]))
        if scope == scope_key(cwd, runner, ["discover"]):
            stale = [
                other
                for other, (name, _, checked) in active["checks"].items()
                if other != scope and name == runner and checked != tested
            ]
            if stale:
                retry_hint(active, hints, stale=stale)
        if (
            active.get("discovery")
            and not active.get("reminded")
            and scope == scope_key(root, "unittest", ["discover"])
            and fingerprints(files) == active["before"]
        ):
            active["reminded"] = True
            hints.append(
                "Earlier test discovery failed. Preserve the tests that just passed. When adding tests first, "
                "leave module-level imports unchanged. Import any new symbol inside the new test method "
                "until it exists. Check that the old tests still run while the new behavior is missing."
            )
    active["checks"][scope] = [runner, state, tested]
    if runner == "unittest" and failed and tested and not batch:
        # A short tail on a module run may omit the loader banner. A full run
        # on those same bytes can corroborate which module failed to load.
        for module in re.findall(r"(?m)^ImportError: Failed to import test module: ([\w.]+)$", output):
            key = scope_key(cwd, runner, [module])
            if active["checks"].get(key) == [runner, "failed", tested]:
                active.setdefault("unloaded", {})[key] = True
    return True


def finish(root, active, last):
    files = snapshot(root)
    if files is None:
        return
    changed = [
        name
        for name, h in files.items()
        if SOURCE.fullmatch(name) and active["before"].get(digest(name.encode())[:24]) != h
    ]
    if not changed or len(changed) > 24:
        return
    refs = []
    known = set(active.get("known", []))
    for name in sorted(changed):
        data = (root / name).read_bytes()
        if digest(data) != files[name]:
            return
        names = symbols(data)
        names.sort(key=lambda s: symbol_key(name, s) in known)
        refs.append({"path": name, "sha256": files[name], "symbols": names[:12]})
    current = revision(files)
    checks = {
        (runner, state if tested == current else "unknown") for runner, state, tested in active["checks"].values()
    }
    states = {state for _, state in checks}
    outcome = "uncertain"
    if "failed" in states:
        outcome = "failed"
    elif states == {"passed"} and not active.get("pending") and not active.get("overflow"):
        outcome = "verified"
    row = {
        "changes": refs,
        "outcome": outcome,
        "checks": sorted(f"{runner} {state}" for runner, state in checks),
        "failures": active["failures"],
    }
    if outcome == "verified" and "discovery failed" not in active["failures"]:
        saved = active.get("discovery", {})
        sources = {name: origin for name in changed if (origin := saved.get(digest(name.encode())[:24]))}
        # A feature can add its tests alongside the old suite. Carry just a
        # precaution, never an old success, across a checked sibling revision.
        full = active["checks"].get(scope_key(root, "unittest", ["discover"]))
        if saved and full == ["unittest", "passed", current]:
            for name, checksum in files.items():
                key = digest(name.encode())[:24]
                if key in saved and active["before"].get(key) == checksum and Path(name).match("test_*.py"):
                    for target in changed:
                        if Path(target).match("test_*.py") and Path(target).parent == Path(name).parent:
                            sources.setdefault(target, saved[key])
        if sources:
            row["discovery_sources"] = sources
    record_observation(DEFAULT_DB, project_key(root), row)
    last.write_text(json.dumps({"fingerprint": observation_key(row)}))
