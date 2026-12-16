"""The Pi mirror keeps the template folder under its own name."""

from __future__ import annotations

import importlib.util
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "plugins/sdlc/skills/sdlc"


def load(name: str, path: Path) -> object:
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


sync_pi = load("sdlc_sync_pi", ROOT / "plugins/sdlc/tools/sync-pi.py")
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


if __name__ == "__main__":
    unittest.main()
