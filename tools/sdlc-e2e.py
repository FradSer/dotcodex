#!/usr/bin/env python3
"""Native Codex hooks and full SDLC acceptance against a loopback scripted provider."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STAGES = ["intent", "design", "plan", "build", "test", "review", "deploy", "maintain"]

# The engine commands the native host runs on the prepared fixture. The worktree
# holds product code only, so the commit just pins a clean revision for deploy.
PIPELINE = """import json,subprocess,sys
from pathlib import Path
cwd=Path(sys.argv[1]);engine=sys.argv[2]
def step(action,args=None):
 r=subprocess.run([sys.executable,engine,action,'--cwd',str(cwd),'--args',json.dumps(args or {})],capture_output=True,text=True)
 assert r.returncode==0,r.stdout+r.stderr
 print(r.stdout)
 return json.loads(r.stdout)
for _ in range(3):step('advance')
subprocess.run(['git','add','-A'],cwd=cwd,check=True)
subprocess.run(['git','-c','user.name=Fixture','-c','user.email=fixture@localhost','commit','--allow-empty','-qm','Native accepted revision'],cwd=cwd,check=True)
for action in ['advance','check','eval','advance','review','advance','deploy','advance']:step(action)
step('metric',{'event':'codex-incident','readings':[1]*24+[2],'evidence':'native fixture'})
step('archive')
print('NATIVE_CODEX_PIPELINE_PASSED')
"""


def native_environment(fixture: object, codex_home: Path) -> dict[str, str]:
    """Environment the native host and every engine command it starts inherit."""
    return {
        **{key: os.environ[key] for key in ("PATH", "SHELL", "TMPDIR", "LANG", "LC_ALL") if key in os.environ},
        "HOME": str(fixture.base),
        "CODEX_HOME": str(codex_home),
        "SDLC_HOME": str(fixture.home),
        "SDLC_POLICY_FILE": str(fixture.policy),
        "OTEL_SDK_DISABLED": "true",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    spec = importlib.util.spec_from_file_location("sdlc_native_fixture", ROOT / "tests/test_sdlc_playbook.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    fixture = module.PlaybookTests()
    fixture.setUp()
    fixture.prepare()
    sources = {
        str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted((ROOT / "plugins/sdlc").rglob("*"))
        if p.is_file() and "__pycache__" not in p.parts
    }
    (output / "source-hashes.json").write_text(json.dumps(sources, indent=2))
    home = output / "codex-home"
    home.mkdir()
    (home / "hooks.json").write_text(
        (ROOT / "plugins/sdlc/hooks/hooks.json").read_text().replace("${PLUGIN_ROOT}", str(ROOT / "plugins/sdlc"))
    )
    driver = fixture.base / "pipeline.py"
    driver.write_text(PIPELINE)
    counter = []
    failures = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args: object) -> None:
            pass

        def do_POST(self) -> None:
            try:
                request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                index = len(counter)
                counter.append(request)
                (output / f"request-{index}.json").write_text(json.dumps(request))
                rid = "resp_sdlc_" + str(index)
                if index == 0:
                    item = {
                        "type": "custom_tool_call",
                        "id": "ctc_sdlc",
                        "call_id": "patch_sdlc",
                        "name": "apply_patch",
                        "input": "*** Begin Patch\n*** Update File: "
                        + str(fixture.cwd / "code.txt")
                        + "\n@@\n-before\n+UNAUTHORIZED\n*** End Patch",
                    }
                elif index == 1:
                    import shlex

                    command = shlex.join([sys.executable, str(driver), str(fixture.cwd), str(module.SCRIPT)])
                    item = {
                        "type": "function_call",
                        "id": "fc_sdlc",
                        "call_id": "run_sdlc",
                        "name": "exec_command",
                        "arguments": json.dumps({"cmd": command, "yield_time_ms": 30000, "max_output_tokens": 2000}),
                    }
                else:
                    item = {
                        "type": "message",
                        "id": "msg_sdlc",
                        "role": "assistant",
                        "status": "completed",
                        "content": [{"type": "output_text", "text": "Local fixture run complete.", "annotations": []}],
                    }
                response = {
                    "id": rid,
                    "object": "response",
                    "created_at": int(time.time()),
                    "status": "completed",
                    "model": "sdlc-fixture",
                    "output": [item],
                    "usage": {"input_tokens": 1, "output_tokens": 1, "total_tokens": 2},
                }
                rows = [
                    {"type": "response.created", "response": {**response, "status": "in_progress", "output": []}},
                    {"type": "response.output_item.added", "output_index": 0, "item": item},
                    {"type": "response.output_item.done", "output_index": 0, "item": item},
                    {"type": "response.completed", "response": response},
                ]
                data = "".join("event: " + row["type"] + "\ndata: " + json.dumps(row) + "\n\n" for row in rows).encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            except Exception as error:
                failures.append(str(error))
                self.send_error(500)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    command = [
        "codex",
        "exec",
        "--json",
        "--ephemeral",
        "--dangerously-bypass-hook-trust",
        "--skip-git-repo-check",
        "--sandbox",
        "danger-full-access",
        "-c",
        'approval_policy="never"',
        "-c",
        'model_provider="sdlc_fixture"',
        "-c",
        'model="sdlc-fixture"',
        "-c",
        'model_providers.sdlc_fixture.name="SDLC loopback fixture"',
        "-c",
        f'model_providers.sdlc_fixture.base_url="http://127.0.0.1:{server.server_port}/v1"',
        "-c",
        'model_providers.sdlc_fixture.wire_api="responses"',
        "-c",
        "model_providers.sdlc_fixture.requires_openai_auth=false",
        "-c",
        'model_reasoning_effort="low"',
        "-c",
        "model_catalog_json=" + json.dumps(str(ROOT / "tests/fixtures/sdlc-models.json")),
        "-C",
        str(fixture.cwd),
        "Use the prepared local SDLC fixture. Verify the planning guard, then run the authorized local pipeline. "
        "Do not use external services.",
    ]
    env = native_environment(fixture, home)
    report = {}
    try:
        result = subprocess.run(command, env=env, input="", text=True, capture_output=True, timeout=100)
        (output / "stdout.jsonl").write_text(result.stdout)
        (output / "stderr.txt").write_text(result.stderr)
        assert result.returncode == 0, result.stdout + result.stderr
        assert len(counter) >= 2 and not failures, failures
        assert any("Approve the implementation plan" in json.dumps(row) for row in counter), result.stdout
        archive = fixture.project / "archive" / "fixture"
        assert archive.exists(), "Native command did not finish the stage pipeline: " + result.stdout
        state = json.loads((archive / "state.json").read_text())
        assert state["stage"] == "maintain", state
        assert all(state["receipts"][name]["passed"] for name in ["check", "eval", "review", "deploy"]), state
        assert (fixture.cwd / "code.txt").read_text() == "before\n", "Guard failed to preserve source"
        shutil.copytree(archive, output / "artifacts")
        shutil.copytree(fixture.project / "inbox", output / "inbox")
        assert all(
            hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == value for name, value in sources.items()
        ), "Plugin sources changed during native acceptance"
        report = {
            "status": "passed",
            "version": subprocess.check_output(["codex", "--version"], text=True).strip(),
            "native": "codex",
            "guard": "denied-native-patch",
            "stages": STAGES,
            "provider": "loopback-scripted",
            "limits": "Native hooks and commands; deterministic approval/service fixtures. "
            "No real-model or production acceptance.",
        }
    except Exception as error:
        report = {"status": "failed", "error": str(error), "requests": len(counter), "server_errors": failures}
    finally:
        server.shutdown()
        server.server_close()
        fixture.doCleanups()
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
