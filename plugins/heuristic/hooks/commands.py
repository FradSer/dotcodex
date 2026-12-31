"""Inspect common shell commands without executing them or saving their contents."""

import re
import shlex
from collections.abc import Iterator
from pathlib import Path

TOKEN = re.compile(r"""(?<!<)<<(-?)[ \t]*(['"]?)(\w+)\2(?=\s|$)|\\.|['"]|&&|;|(?<!\S)#""")
PYTHON = re.compile(r"\s*(?:uv run (?:--locked )?)?(?:\S*/)?python(?:3(?:\.\d+)?)?\s+")


def statements(command: str) -> Iterator[tuple[str, str]]:
    """Split simple shell lists, keeping quoted text and here-documents with their command."""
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
                yield "\n".join(chunks), ""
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
        yield "\n".join(chunks), "\n".join(body)
        chunks, documents = [], []


def outside_trial(command: str, closed: bool) -> bool:
    """Catch common direct probes. The runner owns all reserved evaluations."""
    for line, body in statements(command):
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
            continue
        if re.search(r"\bexec\s*\(", body) and re.search(r"""\[\s*['"]source['"]\s*\]""", body):
            return True
    return False
