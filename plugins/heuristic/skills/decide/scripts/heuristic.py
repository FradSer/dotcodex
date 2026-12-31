"""CLI and local MCP over stdio. No network access or command execution."""

import argparse
import json
import sqlite3
import sys
from pathlib import Path

from contract import READ_ONLY, TOOLS
from memory import DEFAULT_DB, execute, export_space, forget

VERSION = "1.3.12"
PROTOCOLS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
DATA_ERRORS = (ValueError, OSError, sqlite3.Error, RecursionError)


def render(value, indent=None):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, indent=indent)


def tool_definitions():
    return [
        {
            "name": name,
            "description": description,
            "inputSchema": schema,
            "annotations": {"readOnlyHint": name in READ_ONLY, "destructiveHint": False, "openWorldHint": False},
        }
        for name, (description, schema) in TOOLS.items()
    ]


def handle(message, db):
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0" or not isinstance(message.get("method"), str):
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid request"}}
    if "id" not in message:
        return None
    result = {"jsonrpc": "2.0", "id": message["id"]}
    method = message["method"]
    params = message.get("params", {})
    if not isinstance(params, dict):
        result["error"] = {"code": -32602, "message": "Object params required"}
    elif method == "initialize":
        requested = params.get("protocolVersion")
        result["result"] = {
            "protocolVersion": requested if requested in PROTOCOLS else PROTOCOLS[0],
            "serverInfo": {"name": "heuristic", "version": VERSION},
            "capabilities": {"tools": {"listChanged": False}},
        }
    elif method == "ping":
        result["result"] = {}
    elif method == "tools/list":
        result["result"] = {"tools": tool_definitions()}
    elif method == "tools/call":
        name = params.get("name")
        if not isinstance(name, str) or name not in TOOLS:
            result["error"] = {"code": -32602, "message": "Unknown tool"}
        else:
            try:
                payload = execute(name, params.get("arguments", {}), db)
                result["result"] = {
                    "content": [{"type": "text", "text": render(payload)}],
                    "structuredContent": payload,
                    "isError": False,
                }
            except DATA_ERRORS as exc:
                result["result"] = {"isError": True, "content": [{"type": "text", "text": str(exc)}]}
    else:
        result["error"] = {"code": -32601, "message": "Method not found"}
    return result


def serve(db):
    for line in sys.stdin.buffer:
        try:
            reply = handle(json.loads(line), db)
        except (ValueError, RecursionError):
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
        if reply is not None:
            print(json.dumps(reply, allow_nan=False), flush=True)


def main():
    parser = argparse.ArgumentParser(description="Heuristic | Local decision memory")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="local SQLite file")
    parser.add_argument("--version", action="version", version=VERSION)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, (description, _) in TOOLS.items():
        commands.add_parser(name, help=description + " JSON on stdin.")
    commands.add_parser("serve", help="Start the stdio MCP server.")
    commands.add_parser("schema", help="Show accepted JSON inputs.")
    commands.add_parser("export", help="Export one space, including invalidated runs.").add_argument("space")
    erase = commands.add_parser("forget", help="Delete one space from local memory.")
    erase.add_argument("space")
    erase.add_argument("--confirm", required=True)
    args = parser.parse_args()
    try:
        if args.command == "serve":
            return serve(args.db)
        if args.command == "schema":
            result = tool_definitions()
        elif args.command == "export":
            result = export_space(args.space, args.db)
        elif args.command == "forget":
            result = forget(args.space, args.confirm, args.db)
        else:
            result = execute(args.command, json.load(sys.stdin), args.db)
        print(render(result, 2))
    except DATA_ERRORS as exc:
        print(render({"error": str(exc)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
