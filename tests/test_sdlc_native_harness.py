"""The native acceptance harness must drive the engine through the global control plane."""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def load(name: str, path: Path) -> object:
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class NativeHarnessTests(unittest.TestCase):
    def test_native_environment_runs_the_pipeline_against_the_fixture_task(self) -> None:
        playbook = load("sdlc_playbook_fixture", ROOT / "tests/test_sdlc_playbook.py")
        harness = load("sdlc_native_harness", ROOT / "tools/sdlc-e2e.py")
        fixture = playbook.PlaybookTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        fixture.prepare()
        with tempfile.TemporaryDirectory(prefix="sdlc-native-home-") as disposable:
            # Without SDLC_HOME the engine resolves the real user home; keep the
            # failure mode hermetic when the harness forgets to export it.
            overrides = {
                "SDLC_CONFIG_FILE": "/missing/config",
                "SDLC_RECORD_ID": "unrelated",
                "FIXTURE_SECRET": "dummy",
            }
            with patch.dict(os.environ, {"PATH": os.environ["PATH"], **overrides}, clear=True):
                env = harness.native_environment(fixture, Path(disposable) / "codex-home")
            self.assertFalse(overrides.keys() & env.keys())
            env["HOME"] = disposable
            driver = fixture.base / "pipeline.py"
            driver.write_text(harness.PIPELINE)
            result = subprocess.run(
                [sys.executable, str(driver), str(fixture.cwd), str(playbook.SCRIPT)],
                env=env,
                text=True,
                capture_output=True,
                timeout=120,
            )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("NATIVE_CODEX_PIPELINE_PASSED", result.stdout)
        self.assertFalse((fixture.cwd / ".sdlc").exists())
        self.assertTrue((fixture.project / "archive" / "fixture" / "INTENT.md").is_file())
        self.assertTrue((fixture.project / "inbox" / "codex-incident.md").is_file())


if __name__ == "__main__":
    unittest.main()
