#!/usr/bin/env python3
"""Redirect literal raw Git commits through the Git Agent workflow."""

from __future__ import annotations

import json
import re
import shlex
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

VALUE_FLAGS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env"}
COMMAND_TOOLS = {"Bash", "exec_command", "functions.exec_command", "shell_command"}


def active_substitutions(command: str) -> Iterator[str]:
    """Read substitutions outside single quotes without treating data as code."""
    cursor = 0
    quote = ""
    while cursor < len(command):
        character = command[cursor]
        if character == "\\" and quote != "'":
            cursor += 2
            continue
        if character == "'" and quote != '"':
            quote = "" if quote == "'" else "'"
        elif character == '"' and quote != "'":
            quote = "" if quote == '"' else '"'
        elif quote != "'" and (command.startswith("$(", cursor) or character == "`"):
            backtick = character == "`"
            start = cursor + (1 if backtick else 2)
            end = start
            nesting = 1
            inner_quote = ""
            while end < len(command):
                current = command[end]
                if current == "\\" and inner_quote != "'":
                    end += 2
                    continue
                if backtick and current == "`":
                    break
                if current in {"'", '"'} and (not inner_quote or inner_quote == current):
                    inner_quote = "" if inner_quote else current
                elif not backtick and not inner_quote:
                    nesting += (current == "(") - (current == ")")
                    if nesting == 0:
                        break
                end += 1
            yield command[start:end]
            cursor = end
        elif character == "#" and not quote and (cursor == 0 or command[cursor - 1].isspace()):
            newline = command.find("\n", cursor)
            cursor = len(command) if newline == -1 else newline
            continue
        cursor += 1


def command_is_commit(tokens: list[str], depth: int) -> bool:
    """Inspect a simple command and known shell wrappers at command position."""
    decoded: list[str] = []
    for token in tokens:
        try:
            words = shlex.split(token)
            decoded.append(words[0] if len(words) == 1 else token)
        except ValueError:
            decoded.append(token)
    tokens = decoded
    cursor = 0
    while cursor < len(tokens):
        token = tokens[cursor]
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", token):
            cursor += 1
            continue
        name = Path(token).name
        if name == "eval" and depth < 8:
            return raw_git_commit(" ".join(tokens[cursor + 1 :]), depth + 1)
        if name in {"env", "command", "exec", "sudo", "time", "if", "then", "elif", "while", "until", "do", "!"}:
            cursor += 1
            while cursor < len(tokens) and tokens[cursor].startswith("-"):
                flag = tokens[cursor]
                if name == "command" and re.fullmatch(r"-[pvV]+", flag) and ("v" in flag or "V" in flag):
                    return False
                if name == "env" and depth < 8:
                    if flag in {"-S", "--split-string"} and cursor + 1 < len(tokens):
                        return raw_git_commit(tokens[cursor + 1], depth + 1)
                    if flag.startswith("--split-string="):
                        return raw_git_commit(flag.split("=", 1)[1], depth + 1)
                cursor += 2 if flag in {"-u", "--unset", "-C", "--chdir", "-g"} else 1
            continue
        if name == "git":
            cursor += 1
            while cursor < len(tokens) and tokens[cursor].startswith("-"):
                flag = tokens[cursor]
                cursor += 2 if flag in VALUE_FLAGS else 1
            return cursor < len(tokens) and tokens[cursor] == "commit"
        if name in {"sh", "bash", "zsh", "dash", "ksh"} and depth < 8:
            for index in range(cursor + 1, len(tokens) - 1):
                if re.fullmatch(r"-[A-Za-z]*c[A-Za-z]*", tokens[index]):
                    return raw_git_commit(tokens[index + 1], depth + 1)
        return False
    return False


def raw_git_commit(command: str, depth: int = 0) -> bool:
    """Inspect literal commands, shell snippets and active substitutions."""

    normalized = re.sub(r"\\\r?\n", " ", command)
    normalized = re.sub(r"\$\{?IFS\}?", " ", normalized)
    if depth < 8 and any(raw_git_commit(snippet, depth + 1) for snippet in active_substitutions(normalized)):
        return True
    try:
        # Preserve quote delimiters so a quoted ';' argument is not a separator.
        lexer = shlex.shlex(normalized, posix=False, punctuation_chars=";&|()\n")
        lexer.whitespace = lexer.whitespace.replace("\n", "")
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError:
        return re.search(r"\bgit\s+commit\b", normalized) is not None
    segment: list[str] = []
    for token in [*tokens, ";"]:
        if token and all(character in ";&|()\n" for character in token):
            if command_is_commit(segment, depth):
                return True
            segment = []
        else:
            segment.append(token)
    return False


def main() -> int:
    try:
        payload: Any = json.load(sys.stdin)
        if not isinstance(payload, dict):
            raise ValueError("expected object")
        if payload.get("hook_event_name") != "PreToolUse" or payload.get("tool_name") not in COMMAND_TOOLS:
            return 0
        tool_input = payload.get("tool_input")
        if not isinstance(tool_input, dict):
            raise ValueError("expected command input")
        command = tool_input.get("command", tool_input.get("cmd"))
        if not isinstance(command, str):
            raise ValueError("expected command text")
    except (ValueError, TypeError):
        print("Git Agent: invalid hook input; command was not checked.", file=sys.stderr)
        return 2
    if not raw_git_commit(command):
        return 0
    reason = (
        "Raw git commit is blocked by the Git Agent hook. Use $git-agent:git-agent "
        "and build intent from current task requests, decisions and observed checks. "
        "Choose the documented autonomous or scoped CLI mode; do not bypass this hook."
    )
    model = payload.get("model")
    if isinstance(model, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,95}", model):
        reason += f" Observed active model: {model}."
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": reason,
                }
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
