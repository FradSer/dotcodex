from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.validate_plugins import load_json, load_yaml, resolve_resource, validate_repository

ROOT = Path(__file__).resolve().parents[1]


class PluginValidationTests(unittest.TestCase):
    def test_plugin_resources_survive_an_installer_that_copies_regular_files(self) -> None:
        for plugin in (ROOT / "plugins").iterdir():
            with self.subTest(plugin=plugin.name):
                self.assertEqual(
                    [],
                    [str(path.relative_to(plugin)) for path in plugin.rglob("*") if path.is_symlink()],
                    "Codex 0.160.0 omits symlinks from plugin caches; use direct package-relative references",
                )

    def test_markdown_reference_paths_resolve_after_copying_without_symlinks(self) -> None:
        import shutil

        with tempfile.TemporaryDirectory() as directory:
            copied = Path(directory)
            shutil.copytree(
                ROOT / "plugins",
                copied / "plugins",
                ignore=lambda parent, names: [name for name in names if (Path(parent) / name).is_symlink()],
            )
            for skill in (copied / "plugins").rglob("SKILL.md"):
                import re

                for target in re.findall(r"\]\(([^)\s]+)\)", skill.read_text()):
                    if "://" not in target and not target.startswith("#"):
                        with self.subTest(skill=skill, target=target):
                            self.assertTrue((skill.parent / target.split("#")[0]).exists())

    def test_marketplace_contains_only_supported_plugins(self) -> None:
        catalog = load_json((ROOT / ".agents/plugins/marketplace.json").read_text())
        expected = ["sdlc", "interfaces", "heuristic"]
        self.assertEqual(expected, [entry["name"] for entry in catalog["plugins"]])
        self.assertEqual(set(expected), {path.name for path in (ROOT / "plugins").iterdir() if path.is_dir()})

    def test_current_plugins_are_valid(self) -> None:
        self.assertEqual([], validate_repository(ROOT))

    def test_heuristic_can_evolve_from_a_natural_language_goal(self) -> None:
        for skill in ("evolve", "decide"):
            metadata = ROOT / "plugins/heuristic/skills" / skill / "agents/openai.yaml"
            self.assertIs(load_yaml(metadata.read_text())["policy"]["allow_implicit_invocation"], skill == "evolve")

    def test_default_prompts_invoke_the_namespaced_installed_skill(self) -> None:
        for plugin in (ROOT / "plugins").iterdir():
            for skill in plugin.glob("skills/*/SKILL.md"):
                metadata = load_yaml((skill.parent / "agents/openai.yaml").read_text())
                with self.subTest(skill=skill.relative_to(ROOT)):
                    self.assertTrue(
                        metadata["interface"]["default_prompt"].startswith(f"${plugin.name}:{skill.parent.name} ")
                    )

    def test_skill_frontmatter_uses_supported_codex_fields(self) -> None:
        allowed = {"name", "description", "license", "metadata", "allowed-tools"}
        for path in (ROOT / "plugins").rglob("SKILL.md"):
            data = load_yaml(path.read_text().split("---", 2)[1])
            with self.subTest(skill=path.relative_to(ROOT)):
                self.assertLessEqual(data.keys(), allowed)

    def test_paths_cannot_escape_a_package(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "skills").mkdir()
            for unsafe in ("skills", "../skills", "./../skills", "/skills", "./missing"):
                with self.subTest(path=unsafe), self.assertRaises(ValueError):
                    resolve_resource(root, unsafe)
            self.assertEqual(root / "skills", resolve_resource(root, "./skills/"))

    def test_symlinked_manifest_resource_cannot_escape(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "plugin"
            root.mkdir()
            (root / "skills").symlink_to(root.parent, target_is_directory=True)
            with self.assertRaises(ValueError):
                resolve_resource(root, "./skills/")

    def test_duplicate_yaml_keys_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            load_yaml("policy:\n  allow_implicit_invocation: true\n  allow_implicit_invocation: false\n")

    def test_duplicate_manifest_keys_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            load_json('{"version": "1.0.0", "version": "2.0.0"}')

    def test_cli_authentication_is_deferred_until_use(self) -> None:
        marketplace = json.loads((ROOT / ".agents/plugins/marketplace.json").read_text())
        for entry in marketplace["plugins"]:
            with self.subTest(plugin=entry["name"]):
                self.assertEqual("ON_USE", entry["policy"]["authentication"])

    def test_marketplace_path_mismatch_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".agents/plugins").mkdir(parents=True)
            plugin = root / "plugins/example/.codex-plugin"
            plugin.mkdir(parents=True)
            (plugin / "plugin.json").write_text(json.dumps({"name": "example"}))
            (root / ".agents/plugins/marketplace.json").write_text(
                json.dumps(
                    {
                        "name": "fixture",
                        "plugins": [{"name": "example", "source": {"source": "local", "path": "./plugins/other"}}],
                    }
                )
            )
            errors = validate_repository(root)
            self.assertTrue(any("source" in error for error in errors), errors)


if __name__ == "__main__":
    unittest.main()
