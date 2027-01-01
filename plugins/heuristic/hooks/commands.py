"""Inspect common shell commands without executing them or saving their contents."""

import ast
import re
import shlex
from collections.abc import Iterator
from pathlib import Path

TOKEN = re.compile(r"""(?<!<)<<(-?)[ \t]*(['"]?)(\w+)\2(?=\s|$)|\\.|['"]|&&|;|(?<!\S)#""")
PYTHON = re.compile(r"\s*(?:uv run (?:--locked )?)?(?:\S*/)?python(?:3(?:\.\d+)?)?\s+")


def statements(command: str) -> Iterator[tuple[str, str]]:
    """Split simple shell lists, keeping quoted text and here-documents with their command."""
    for line, body, _ in statement_parts(command):
        yield line, body


def statement_parts(command: str) -> Iterator[tuple[str, str, str]]:
    """Also retain the separator that controls whether the next statement runs."""
    remaining = iter(command.splitlines())
    quote = ""
    chunks, documents = [], []
    for line in remaining:
        start = 0
        for match in TOKEN.finditer(line):
            token = match[0]
            if quote:
                if token == quote or (quote == "'" and token == "\\'"):
                    quote = ""
            elif token in ("'", '"'):
                quote = token
            elif token == "#":
                line = line[: match.start()]
                break
            elif match[3]:
                documents.append(match)
            elif token in ("&&", ";"):
                chunks.append(line[start : match.start()])
                yield "\n".join(chunks), "", token
                start = match.end()
                chunks = []
        chunks.append(line[start:])
        if quote:
            continue
        body = []
        for match in documents:
            for data in remaining:
                if (data.lstrip("\t") if match[1] else data) == match[3]:
                    break
                body.append(data)
        yield "\n".join(chunks), "\n".join(body), "\n"
        chunks, documents = [], []


def _differential_check(source: str) -> bool:
    """Detect two local implementations checked against one another on identical arguments."""
    if source.count("def ") < 2:
        return False
    try:
        tree = ast.parse(source)
        functions = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
        assigned = {}

        def invocation(expr: ast.expr) -> tuple[str, tuple[str, ...]] | None:
            if isinstance(expr, ast.Name):
                return assigned.get(expr.id)
            if isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name) and expr.func.id in functions:
                return expr.func.id, tuple(ast.dump(arg) for arg in (*expr.args, *expr.keywords))
            return None

        pending = list(reversed(tree.body))
        while pending:
            node = pending.pop()
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
                continue
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        assigned[target.id] = invocation(node.value)
            if isinstance(node, ast.Compare) and isinstance(node.ops[0], (ast.Eq, ast.NotEq)):
                left, right = invocation(node.left), invocation(node.comparators[0])
                if left and right and left[0] != right[0] and left[1] and left[1] == right[1]:
                    return True
            pending.extend(reversed(list(ast.iter_child_nodes(node))))
    except (SyntaxError, ValueError, RecursionError):
        pass
    return False


def detached_runner(command: str) -> bool:
    """Catch common background launches whose host shell could exit during validation."""
    if "&" not in command:
        return False
    for line, _ in statements(command):
        if "&" not in line:
            continue
        try:
            # Keep quoted ampersands distinct from background operators and from 2>&1.
            lexer = shlex.shlex(line, posix=False, punctuation_chars="<>&")
            lexer.whitespace_split = True
            words = list(lexer)
            args = shlex.split(" ".join(words[: words.index("&")]))
            if args and Path(args[0]).name == "nohup":
                args.pop(0)
            if len(args) >= 3 and Path(args[0]).name in {"sh", "bash", "zsh"} and args[1] == "-c":
                args = shlex.split(args[2])
        except ValueError:
            continue
        if not set(args).intersection({"init", "auto", "trial", "finalize", "recheck"}):
            continue
        if python := PYTHON.match(" ".join(args)):
            args = args[len(python[0].split()) :]
            while args and re.fullmatch(r"-[BISu]+", args[0]):
                args.pop(0)
        if args and Path(args[0]).name == "evolve.py":
            return True
        # The shell may supply both the runner path and its location flags via variables.
        if (
            len(args) >= 3
            and args[0].startswith("$")
            and (args[1] in ("--assigned", "--lab") or (args[1].startswith("$") and args[2] == "auto"))
        ):
            return True
    return False


def outside_trial(command: str, closed: bool) -> bool:
    """Catch common direct probes. The runner owns all reserved evaluations."""
    written = {}
    for line, body in statements(command):
        # Match only source already present in this shell call. Never open a supplied path.
        if body and not closed and line.lstrip().startswith("cat "):
            try:
                lexer = shlex.shlex(line, posix=True, punctuation_chars="<>")
                lexer.whitespace_split = True
                tokens = list(lexer)
                written[Path(tokens[tokens.index(">") + 1])] = body
            except (ValueError, IndexError):
                pass
        match = PYTHON.match(line)
        if not match:
            continue
        try:
            args = shlex.split(line[match.end() :])
        except ValueError:
            continue
        while args and re.fullmatch(r"-[BISu]+", args[0]):
            args.pop(0)
        if not args:
            continue
        if Path(args[0]).name == "judge.py" and len(args) >= 3:
            if args[2] == "holdout" or re.match(r"(?:trial-\d+|candidate).*\.py$", Path(args[1]).name):
                return True
        if closed:
            continue
        if args[0] == "-c" and len(args) > 1:
            body = args[1]
        elif args[0] != "-" and not args[0].startswith("<<"):
            body = written.get(Path(args[0]), "")
        if re.search(r"\bexec\s*\(", body) and re.search(r"""\[\s*['"]source['"]\s*\]""", body):
            return True
        if _differential_check(body):
            return True
    return False
