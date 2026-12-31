"""Container entrypoint: retain all results and exit nonzero if a check fails."""

from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path


def main() -> int:
    evidence = Path("/evidence")
    # Package tools register packages by writing package.json, so the pi checks
    # run from a writable copy while the image stays on the read-only root.
    pi = Path("/tmp/pi")
    shutil.copytree("/work/pi", pi, symlinks=True)
    commands = [
        (
            "codex-regressions",
            ["python3", "-m", "unittest", "discover", "-s", "tests", "-p", "test_sdlc*.py"],
            "/work/dotcodex",
        ),
        (
            "pi-mirror-lock",
            [
                "env",
                f"SDLC_PI_RECORDS={pi / 'packages/sdlc/src/records.ts'}",
                "python3",
                "tests/test_sdlc_mirror.py",
                "PiMirrorTests.test_pi_recorder_and_mirrored_engine_share_the_task_lock",
            ],
            "/work/dotcodex",
        ),
        (
            "pi-regressions",
            [
                "python3",
                "-m",
                "pytest",
                "packages/sdlc/tests",
                "-q",
                "-p",
                "no:cacheprovider",
                "--junitxml=/evidence/pi-tests.xml",
            ],
            str(pi),
        ),
        ("pi-typecheck", ["bun", "run", "typecheck"], str(pi)),
        ("pi-pack", ["bun", "pm", "pack", "--dry-run"], str(pi / "packages/sdlc")),
        ("codex-native", ["python3", "tools/sdlc-e2e.py", "--output", "/evidence/codex-native"], "/work/dotcodex"),
        ("pi-native", ["python3", "packages/sdlc/tests/live_sdlc.py", "--output", "/evidence/pi-native"], str(pi)),
    ]

    def version(argv: list[str]) -> str:
        return subprocess.check_output(argv, text=True, stderr=subprocess.STDOUT).strip()

    runtime = {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "python": sys.version,
        "node": version(["node", "--version"]),
        "bun": version(["bun", "--version"]),
        "codex": version(["codex", "--version"]),
        "pi": version(["node", "/work/pi/node_modules/@earendil-works/pi-coding-agent/dist/cli.js", "--version"]),
        "network": "none; loopback only",
        "uid": os.getuid(),
        "root_filesystem": "read-only",
    }
    (evidence / "runtime.json").write_text(json.dumps(runtime, indent=2) + "\n")
    results = []
    for name, argv, cwd in commands:
        print(f"[{name}] running", flush=True)
        started = time.monotonic()
        with (evidence / (name + ".log")).open("w") as stream:
            try:
                process = subprocess.run(argv, cwd=cwd, stdout=stream, stderr=subprocess.STDOUT, timeout=600)
                code = process.returncode
            except subprocess.TimeoutExpired:
                stream.write("\nContainer check exceeded 600 seconds.\n")
                code = 124
        results.append({"name": name, "exit": code, "seconds": round(time.monotonic() - started, 2)})
        report = {
            "status": "passed" if all(result["exit"] == 0 for result in results) else "failed",
            "complete": len(results) == len(commands),
            "runtime": runtime,
            "checks": results,
            "limits": "Real Linux Codex/Pi processes and tools with local deterministic model and service adapters; no real-model judgment, GitHub service or production deployment acceptance.",
        }
        (evidence / "report.json").write_text(json.dumps(report, indent=2) + "\n")
        print(f"[{name}] exit={code}", flush=True)
    return 0 if all(result["exit"] == 0 for result in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
