from __future__ import annotations

import importlib.util
import re
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
DENEST_PATH = ROOT / "tools/skill-sync/denest.py"
SPEC = importlib.util.spec_from_file_location("skill_sync_denest", DENEST_PATH)
assert SPEC and SPEC.loader
denest = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(denest)


class MirrorPluginTests(unittest.TestCase):
    def test_denest_recurses_and_resolves_inner_and_outer_entry_links(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            tree = Path(directory)
            (tree / "SKILL.md").write_text("owned router")
            inner = tree / "outer/inner"
            inner.mkdir(parents=True)
            (tree / "outer/SKILL.md").write_text("[inner](inner/SKILL.md)\n")
            (inner / "SKILL.md").write_text("[outer](../SKILL.md)\n")
            (inner / "notes.md").write_text("[inner](./SKILL.md#detail)\n")
            transformer = denest.Denester(tree)
            self.assertEqual(2, len(transformer.nested_skill_mds()))
            transformer.rename_nested()
            transformer.rewrite_links()
            self.assertEqual([tree / "SKILL.md"], list(tree.rglob("SKILL.md")))
            self.assertIn("(inner/inner.md)", (tree / "outer/outer.md").read_text())
            self.assertIn("(../outer.md)", (inner / "inner.md").read_text())
            self.assertIn("(inner.md#detail)", (inner / "notes.md").read_text())
            before = (inner / "notes.md").read_bytes()
            transformer.rewrite_links()
            self.assertEqual(before, (inner / "notes.md").read_bytes())

    def test_markdown_normalization_preserves_nested_fence_examples(self) -> None:
        source = "````markdown\n```python\nexample  \n```\n````\nparagraph  \nnext\n"
        expected = "````markdown\n```python\nexample\n```\n````\nparagraph\\\nnext\n"
        self.assertEqual(expected, denest.normalize_markdown(source))
        self.assertEqual(expected, denest.normalize_markdown(expected))

    def test_denest_resolves_cross_skill_links_from_nested_references(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            tree = Path(directory)
            source = tree / "lark-doc/references/nested/topic.md"
            source.parent.mkdir(parents=True)
            target = tree / "lark-shared/lark-shared.md"
            target.parent.mkdir()
            target.write_text("shared")
            source.write_text("[auth](../lark-shared/SKILL.md#identity)\n[auth](../../lark-shared/lark-shared.md)\n")
            transformer = denest.Denester(tree)
            transformer.rewrite_links()
            expected = "../../../lark-shared/lark-shared.md"
            self.assertIn(f"({expected}#identity)", source.read_text())
            self.assertIn(f"({expected})", source.read_text())
            first = source.read_bytes()
            transformer.rewrite_links()
            self.assertEqual(first, source.read_bytes())

    def test_ref_pack_rewrites_local_and_cross_pack_markdown_links(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            tree = Path(directory)
            (tree / "router").mkdir()
            (tree / "router/SKILL.md").write_text("owned router")
            for name in ("better-layout", "better-ui"):
                (tree / name).mkdir()
                (tree / name / "SKILL.md").write_text("---\nname: fixture\n---\n[ui](../better-ui/SKILL.md#motion)\n")
            (tree / "better-layout/nested").mkdir()
            (tree / "better-layout/nested/topic.md").write_text("[entry](../SKILL.md)\n")
            (tree / "better-ui/topic.md").write_text("[entry](SKILL.md)\n")
            packer = denest.RefPacker(tree, "router", "better-")
            packer.apply()
            self.assertIn("(../ui/overview.md#motion)", (tree / "router/references/layout/overview.md").read_text())
            self.assertIn("(../overview.md)", (tree / "router/references/layout/nested/topic.md").read_text())
            self.assertIn("(overview.md)", (tree / "router/references/ui/topic.md").read_text())
            self.assertTrue(packer.check())

    def test_lark_has_single_discoverable_router_and_safe_sidecar(self) -> None:
        tree = ROOT / "plugins/lark/skills/lark"
        discoverable = sorted(tree.rglob("SKILL.md"))
        self.assertEqual([tree / "SKILL.md"], discoverable)
        metadata = yaml.safe_load((tree / "agents/openai.yaml").read_text(encoding="utf-8"))
        self.assertTrue(metadata["interface"]["default_prompt"].startswith("$lark:lark "))
        self.assertTrue(metadata["policy"]["allow_implicit_invocation"])

        frontmatter = _frontmatter(tree / "SKILL.md")
        self.assertLessEqual(len(frontmatter["description"]), 1024)
        self.assertEqual(["lark-cli"], frontmatter["metadata"]["requires"]["bins"])
        self.assertIn("lark-shared/lark-shared.md", (tree / "SKILL.md").read_text(encoding="utf-8"))

    def test_interfaces_has_single_router_and_explicit_sidecar(self) -> None:
        tree = ROOT / "plugins/interfaces/skills"
        discoverable = sorted(tree.rglob("SKILL.md"))
        self.assertEqual([tree / "better-interface/SKILL.md"], discoverable)
        metadata = yaml.safe_load(
            (tree / "better-interface/agents/openai.yaml").read_text(encoding="utf-8")
        )
        self.assertTrue(metadata["interface"]["default_prompt"].startswith("$interfaces:better-interface "))
        self.assertTrue(metadata["policy"]["allow_implicit_invocation"])
        router = (tree / "better-interface/SKILL.md").read_text(encoding="utf-8")
        for domain in ("accessibility", "layout", "writing", "typography", "colors", "ui"):
            self.assertIn(f"references/{domain}/overview.md", router)
        self.assertFalse(list((tree / "better-interface/references").rglob("SKILL.md")))

    def test_denest_check_is_read_only_and_detects_nested_skill(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            tree = Path(directory) / "skills"
            (tree / "router").mkdir(parents=True)
            (tree / "router/SKILL.md").write_text("---\nname: router\ndescription: x\n---\n", encoding="utf-8")
            nested = tree / "child/SKILL.md"
            nested.parent.mkdir()
            nested.write_text("---\nname: child\ndescription: x\n---\n", encoding="utf-8")
            result = subprocess.run(
                ["python3", str(DENEST_PATH), "--tree", str(tree), "--check"],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(0, result.returncode)
            self.assertIn("nested SKILL.md", result.stdout)
            self.assertTrue(nested.exists())

    def test_sync_docs_describe_provenance_and_transform(self) -> None:
        for name, repository in (
            ("lark", "larksuite/cli"),
            ("interfaces", "jakubkrehel/skills"),
        ):
            document = (ROOT / "plugins" / name / "SYNC.md").read_text(encoding="utf-8")
            with self.subTest(plugin=name):
                self.assertIn(repository, document)
                self.assertRegex(document, r"(?im)\*\*upstream branch\*\*:.*main")
                self.assertRegex(document, r"(?im)\*\*synced commit\*\*:")
                self.assertRegex(document, r"(?i)(router|local).*(preserv|保留|自有)")

    def test_sync_preserves_owned_router_and_sidecar(self) -> None:
        for plugin, router, upstream_skill in (
            ("interfaces", "better-interface", "better-accessibility"),
            ("lark", "lark", "lark-shared"),
        ):
            with self.subTest(plugin=plugin), tempfile.TemporaryDirectory() as directory:
                fixture = Path(directory)
                target = fixture / "plugins" / plugin
                target.mkdir(parents=True)
                shutil.copytree(ROOT / "plugins" / plugin / "scripts", target / "scripts")
                shutil.copyfile(ROOT / "plugins" / plugin / "SYNC.md", target / "SYNC.md")
                tree = target / "skills" / router
                tree.mkdir(parents=True)
                shutil.copyfile(ROOT / "plugins" / plugin / "skills" / router / "SKILL.md", tree / "SKILL.md")
                shutil.copytree(ROOT / "plugins" / plugin / "skills" / router / "agents", tree / "agents")
                shutil.copytree(ROOT / "tools/skill-sync", fixture / "tools/skill-sync")
                for filename in ("pyproject.toml", "uv.lock"):
                    shutil.copyfile(ROOT / filename, fixture / filename)
                sidecar = tree / "agents/openai.yaml"
                original_sidecar = sidecar.read_bytes()
                original_router_header = (tree / "SKILL.md").read_text().split("## Sub-skill Index")[0]
                upstream = fixture / "upstream/skills"
                (upstream / upstream_skill).mkdir(parents=True)
                (upstream / upstream_skill / "SKILL.md").write_text(
                    f"---\nname: {upstream_skill}\ndescription: Fixture workflow\n---\n\n# Fixture\n"
                )
                # An upstream entrypoint must never replace the owned router.
                (upstream / "SKILL.md").write_text("UPSTREAM ENTRYPOINT\n")
                tools = fixture / "bin"
                tools.mkdir()
                if plugin == "lark":
                    (tools / "uv").write_text(f"#!{shutil.which('python3')}\n" +
                        "import os, subprocess, sys\n"
                        "if any(arg.endswith('gen-index.py') for arg in sys.argv) and '--locked' not in sys.argv:\n"
                        "    print('unlocked index runtime rejected by fixture', file=sys.stderr)\n"
                        "    sys.exit(77)\n" +
                        f"sys.exit(subprocess.call([{shutil.which('uv')!r}, *sys.argv[1:]], env={{k:v for k,v in os.environ.items() if k != 'VIRTUAL_ENV'}}))\n")
                    (tools / "uv").chmod(0o755)
                (tools / "lark-cli").write_text("#!/bin/sh\nprintf '%s\\n' 'lark-cli 1.0.0 (offline fixture)'\n")
                (tools / "lark-cli").chmod(0o755)
                git = tools / "git"
                git.write_text(
                    "#!/usr/bin/env bash\n"
                    "if [ \"$1\" = clone ]; then\n"
                    "  dest=\"${!#}\"\n"
                    "  mkdir -p \"$dest\"\n"
                    "  cp -R \"$FIXTURE_UPSTREAM/skills\" \"$dest/skills\"\n"
                    "elif [ \"$1\" = -C ]; then printf '%s\\n' fixture123; fi\n"
                )
                git.chmod(0o755)
                result = subprocess.run(
                    ["bash", str(target / "scripts" / f"sync-{plugin}.sh"), "--force", "--no-backup"],
                    cwd=fixture, capture_output=True, text=True, timeout=30,
                    env={**os.environ, "PATH": f"{tools}:{os.environ['PATH']}", "FIXTURE_UPSTREAM": str(fixture / "upstream")},
                )
                self.assertEqual(0, result.returncode, result.stdout + result.stderr)
                self.assertTrue(sidecar.exists(), result.stdout)
                self.assertEqual(original_sidecar, sidecar.read_bytes())
                header = (tree / "SKILL.md").read_text().split("## Sub-skill Index")[0]
                self.assertEqual(original_router_header, header)
                if plugin == "lark":
                    self.assertIn("Fixture workflow", (tree / "SKILL.md").read_text(), result.stdout + result.stderr)
                self.assertEqual([tree / "SKILL.md"], list((target / "skills").rglob("SKILL.md")))
                derived = tree / ("references/accessibility/overview.md" if plugin == "interfaces" else "lark-shared/lark-shared.md")
                previous = derived.read_bytes()
                backups = fixture / ".backup" / plugin
                for index in range(3):
                    old = backups / f"2000010{index}"
                    old.mkdir(parents=True)
                    (old / "preserve.txt").write_text("existing snapshot")
                upstream_entry = upstream / upstream_skill / "SKILL.md"
                upstream_entry.write_text(upstream_entry.read_text() + "\nChanged upstream content\n")
                updated = subprocess.run(
                    ["bash", str(target / "scripts" / f"sync-{plugin}.sh"), "--force"],
                    cwd=fixture, capture_output=True, text=True, timeout=30,
                    env={**os.environ, "PATH": f"{tools}:{os.environ['PATH']}", "FIXTURE_UPSTREAM": str(fixture / "upstream")},
                )
                self.assertEqual(0, updated.returncode, updated.stdout + updated.stderr)
                self.assertEqual(3, len(list(backups.glob("*/preserve.txt"))))
                snapshots = [path for path in backups.rglob("*.md") if path.read_bytes() == previous]
                self.assertTrue(snapshots, "sync must back up derived content outside the installed plugin")


def _frontmatter(path: Path) -> dict[str, object]:
    text = path.read_text(encoding="utf-8")
    match = re.match(r"\A---\n(.*?)\n---(?:\n|$)", text, re.S)
    assert match
    return yaml.safe_load(match.group(1))


if __name__ == "__main__":
    unittest.main()
