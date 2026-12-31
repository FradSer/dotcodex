from __future__ import annotations

import json
import re
import subprocess
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
MARKETPLACE = ROOT / ".agents/plugins/marketplace.json"


class RepositoryQualityTests(unittest.TestCase):
    def test_marketplace_matches_plugin_manifests(self) -> None:
        marketplace = json.loads(MARKETPLACE.read_text(encoding="utf-8"))
        entries = {entry["name"]: entry for entry in marketplace["plugins"]}
        manifests = {
            path.parents[1].name: json.loads(path.read_text(encoding="utf-8"))
            for path in (ROOT / "plugins").glob("*/.codex-plugin/plugin.json")
        }

        self.assertEqual(set(entries), set(manifests))
        self.assertEqual(len(entries), len(marketplace["plugins"]))
        for name, manifest in manifests.items():
            self.assertEqual(name, manifest["name"])
            self.assertEqual(entries[name]["category"], manifest["interface"]["category"])

    def test_plugin_manifests_have_required_metadata(self) -> None:
        semver = re.compile(
            r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
            r"(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$"
        )
        required_interface = {
            "displayName",
            "shortDescription",
            "longDescription",
            "developerName",
            "category",
            "capabilities",
            "defaultPrompt",
        }
        for path in (ROOT / "plugins").glob("*/.codex-plugin/plugin.json"):
            manifest = json.loads(path.read_text(encoding="utf-8"))
            with self.subTest(plugin=manifest.get("name")):
                self.assertRegex(manifest["version"], semver)
                self.assertTrue(manifest["description"])
                self.assertTrue(manifest["author"]["name"])
                self.assertTrue(required_interface <= manifest["interface"].keys())
                self.assertLessEqual(len(manifest["interface"]["defaultPrompt"]), 3)
                skills = path.parents[1] / manifest["skills"]
                self.assertTrue(skills.is_dir())
                self.assertTrue(any(skills.rglob("SKILL.md")))

    def test_all_symbolic_links_resolve_within_the_repository(self) -> None:
        # Validate source files, including new edits, without scanning ignored
        # environments whose Python executables intentionally point outside Git.
        source_files = subprocess.run(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.split("\0")
        for relative in source_files:
            path = ROOT / relative
            if not path.is_symlink():
                continue
            with self.subTest(path=path.relative_to(ROOT)):
                self.assertTrue(path.exists(), f"broken symbolic link: {path.relative_to(ROOT)}")
                self.assertTrue(path.resolve().is_relative_to(ROOT))

    def test_no_repository_junk_is_tracked(self) -> None:
        tracked = subprocess.run(
            ["git", "ls-files"],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.splitlines()
        forbidden = {".DS_Store", ".pyc"}
        offenders = [
            path
            for path in tracked
            if Path(path).name in forbidden
            or "__pycache__" in Path(path).parts
            or ".backup" in Path(path).parts
            or ".venv" in Path(path).parts
        ]
        self.assertEqual([], offenders)

    def test_workflows_reject_action_versions_targeting_node20(self) -> None:
        # The two actions switched to Node.js 24 in different major releases.
        minimum = {"actions/checkout": 5, "actions/upload-artifact": 6}
        folders = (ROOT / ".github/workflows", ROOT / "plugins/sdlc/skills/sdlc/assets")
        for path in (file for folder in folders for file in folder.glob("*.y*ml")):
            workflow = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
            for job in workflow.get("jobs", {}).values():
                for step in job.get("steps", []):
                    action, _, ref = step.get("uses", "").partition("@")
                    major = re.match(r"v(\d+)\b", ref)
                    if action in minimum and major:
                        with self.subTest(workflow=path.relative_to(ROOT), action=action):
                            self.assertGreaterEqual(int(major[1]), minimum[action])

    def test_sdlc_native_runs_on_every_push_to_main(self) -> None:
        path = ROOT / ".github/workflows/sdlc-native.yml"
        triggers = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)["on"]
        self.assertEqual({"branches": ["main"]}, triggers.get("push"))
        self.assertIn("plugins/sdlc/**", triggers["pull_request"]["paths"])
        self.assertIn("workflow_dispatch", triggers)

    def test_legacy_workspace_sdlc_paths_are_not_presented_as_current(self) -> None:
        # Task documents moved to the global control plane under ~/.sdlc. Only
        # the engine and its adapters may still name the workspace layout, as
        # the migration bridge for older repositories.
        tracked = subprocess.run(
            ["git", "ls-files", "-z"],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.split("\0")
        legacy = re.compile(r"\.sdlc/(?:tasks|inbox|config\.json|state\.json)")
        offenders = []
        for relative in tracked:
            path = Path(relative)
            if path.suffix not in {".md", ".py", ".yml", ".yaml", ".json", ".sh"}:
                continue
            if path.parts[:2] == ("plugins", "interfaces"):
                continue
            if "scripts" in path.parts or "hooks" in path.parts:
                continue
            if legacy.search((ROOT / path).read_text(encoding="utf-8")):
                offenders.append(relative)
        self.assertEqual([], offenders)

    def test_every_feature_file_has_a_test_module(self) -> None:
        features = sorted(path.stem for path in (ROOT / "tests/features").glob("*.feature"))
        modules = [path.name for path in (ROOT / "tests").glob("test_*.py")]
        self.assertTrue(features)
        self.assertEqual([], [name for name in features if not any(m.startswith(f"test_{name}") for m in modules)])


if __name__ == "__main__":
    unittest.main()
