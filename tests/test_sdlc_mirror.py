"""Verify the portable SDLC mirror and its compatibility with the Pi recorder."""

from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "plugins/sdlc/skills/sdlc"


def load(name: str, path: Path) -> object:
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


SYNC_PI = ROOT / "plugins/sdlc/tools/sync-pi.py"
sync_pi = load("sdlc_sync_pi", SYNC_PI)
STALE = re.compile(r"""(?:/ ['"]assets['"]|\.\./assets/)""")


class PiMirrorTests(unittest.TestCase):
    def test_no_mirrored_file_keeps_the_assets_folder_name(self) -> None:
        checked = 0
        for folder in ("scripts", "assets", "references"):
            for path in sorted((SKILL / folder).iterdir()):
                if path.is_file():
                    checked += 1
                    with self.subTest(path=path.name):
                        self.assertIsNone(STALE.search(sync_pi.transform(path.read_text(encoding="utf-8"))))
        self.assertGreater(checked, 10)

    def test_the_engine_and_references_point_at_the_pi_templates(self) -> None:
        engine = sync_pi.transform((SKILL / "scripts/sdlc.py").read_text(encoding="utf-8"))
        commands = sync_pi.transform((SKILL / "references/commands.md").read_text(encoding="utf-8"))
        self.assertIn('parents[1] / "templates"', engine)
        self.assertIn("../templates/agent-evals.yml", commands)
        self.assertIn("../templates/metric-monitor.yml", commands)

    def test_mirror_stops_before_writing_when_the_engine_template_path_changes(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "skills/sdlc"
            for folder in ("scripts", "assets", "references"):
                (source / folder).mkdir(parents=True)
            script = root / "tools/sync-pi.py"
            script.parent.mkdir()
            script.write_bytes(SYNC_PI.read_bytes())
            (source / "scripts/sdlc.py").write_text('ASSETS = Path("assets")')
            package = root / "pi"
            package.mkdir()
            result = subprocess.run([sys.executable, str(script), str(package)], text=True, capture_output=True)
            self.assertNotEqual(0, result.returncode)
            self.assertIn("sdlc.py", result.stderr)
            self.assertEqual([], list(package.iterdir()))

    def test_pi_recorder_and_mirrored_engine_share_the_task_lock(self) -> None:
        recorder = os.environ.get("SDLC_PI_RECORDS")
        if not recorder:
            self.skipTest("Set SDLC_PI_RECORDS to packages/sdlc/src/records.ts in a Pi checkout and install Bun")
        source = Path(recorder).resolve(strict=True)
        with tempfile.TemporaryDirectory(prefix="sdlc-pi-mirror-") as directory:
            fixture = Path(directory).resolve()
            workspace = fixture / "repo"
            workspace.mkdir()
            package = fixture / "pi-sdlc"
            package.mkdir()
            env = {name: value for name, value in os.environ.items() if not name.startswith("SDLC_")}
            env["SDLC_HOME"] = str(fixture / "sdlc-home")

            def run(*command: str) -> str:
                result = subprocess.run(command, cwd=workspace, env=env, capture_output=True, text=True, timeout=15)
                self.assertEqual(0, result.returncode, result.stdout + result.stderr)
                return result.stdout

            run("git", "init", "-q")
            run(sys.executable, str(SYNC_PI), str(package))
            engine = str(package / "scripts/sdlc.py")
            task = "t" * 80
            init = json.loads(run(sys.executable, engine, "init", "--args", json.dumps({"task": task})))
            self.assertEqual(task, init["task"])
            record = Path(init["globalRecord"])

            driver = fixture / "record.ts"
            driver.write_text(
                """import { readFileSync } from "node:fs";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
const [, , recorder, templates, turn, prompt] = process.argv;
const { recordLifecycle } = await import(pathToFileURL(recorder).href);
recordLifecycle(process.cwd(), turn, "started", {
  intent: readFileSync(join(templates, "INTENT.md"), "utf8"),
  handoff: readFileSync(join(templates, "HANDOFF.md"), "utf8"),
}, prompt, { agent: "pi", session: "fixture" });
""",
                encoding="utf-8",
            )

            def prompt(turn: str, request: str) -> None:
                run("bun", str(driver), str(source), str(package / "templates"), turn, request)

            prompt("first", "First Pi request")
            # Status takes the task lock without otherwise changing the active record.
            self.assertEqual(init["recordId"], json.loads(run(sys.executable, engine, "status"))["recordId"])
            prompt("second", "Second Pi request")
            run(
                sys.executable,
                engine,
                "turn",
                "--args",
                '{"lifecycle":"started","reference":"codex","prompt":"Codex request","actor":{"agent":"codex"}}',
            )
            prompt("third", "Third Pi request")

            intent = (record / "INTENT.md").read_text(encoding="utf-8")
            for request in ("First Pi request", "Second Pi request", "Codex request", "Third Pi request"):
                self.assertEqual(1, intent.count(f"> {request}"))
            events = [json.loads(line) for line in (record / "events.jsonl").read_text(encoding="utf-8").splitlines()]
            turns = [event for event in events if event["action"] == "turn"]
            self.assertEqual(["pi", "pi", "codex", "pi"], [event["actor"]["agent"] for event in turns])


if __name__ == "__main__":
    unittest.main()
