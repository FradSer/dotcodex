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

    def test_ref_pack_preserves_program_identifiers_and_complete_mode_formats(self) -> None:
        source = "It sets a `variant` search param. Read the `variant` skill.\n"
        rewritten = denest.RefPacker.rewrite_refs(source, {"variant": "references/variant/overview.md"})
        self.assertIn("`variant` search param", rewritten)
        self.assertIn("Read `references/variant/overview.md`", rewritten)
        body = "---\nname: fixture\n---\n\n## Review Output Format\nKeep complete change classifications.\n"
        self.assertIn("Keep complete change classifications.", denest.RefPacker.pack_skill_text(body))

    def test_emil_mirror_retains_resources_without_extra_discovery(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            jakub = root / "jakub"
            (jakub / "better-interface").mkdir(parents=True)
            (jakub / "better-interface/SKILL.md").write_text("---\nname: better-interface\n---\nQuality floor\n")
            emil = root / "emil"
            (emil / "animate/agents").mkdir(parents=True)
            (emil / "animate/SKILL.md").write_text("---\nname: animate\n---\n[recipes](RECIPES.md)\n[review](../review-animations/SKILL.md)\nMotion purpose\n")
            (emil / "animate/RECIPES.md").write_text("Interruptible example\n")
            (emil / "animate/agents/openai.yaml").write_text("unused")
            (emil / "review-animations").mkdir()
            (emil / "review-animations/SKILL.md").write_text("---\nname: review-animations\n---\nReview contract\n")
            (root / "performance-cheatsheet.md").write_text("Speed  \nmatters\n")
            target = root / "target"
            result = subprocess.run(["uv", "run", "--locked", "python", str(ROOT / "tools/skill-sync/interfaces.py"), str(jakub), str(target), "--emil", str(emil)], cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(0, result.returncode, result.stderr)
            pack = target / "design-engineering/references/emil"
            self.assertIn("Motion purpose", (pack / "animate/overview.md").read_text())
            self.assertIn("../review-animations/overview.md", (pack / "animate/overview.md").read_text())
            self.assertEqual("Interruptible example\n", (pack / "animate/RECIPES.md").read_text())
            self.assertFalse(list(target.rglob("SKILL.md")))
            self.assertFalse(list(pack.rglob("agents")))
            self.assertEqual(denest.normalize_markdown("Speed  \nmatters\n"), (pack / "performance-cheatsheet.md").read_text())

    def test_interfaces_public_entry_is_design_engineering(self) -> None:
        tree = ROOT / "plugins/interfaces/skills"
        entries = list(tree.rglob("SKILL.md"))
        self.assertEqual([tree / "design-engineering/SKILL.md"], entries)
        metadata = yaml.safe_load(entries[0].read_text().split("---", 2)[1])
        self.assertEqual("design-engineering", metadata["name"])
        sidecar = yaml.safe_load((entries[0].parent / "agents/openai.yaml").read_text())
        self.assertEqual("Design Engineering", sidecar["interface"]["display_name"])
        self.assertTrue(sidecar["interface"]["default_prompt"].startswith("$interfaces:design-engineering "))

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

    def test_interfaces_has_one_router_and_all_upstream_reference_packs(self) -> None:
        tree = ROOT / "plugins/interfaces/skills"
        discoverable = sorted(tree.rglob("SKILL.md"))
        names = {"better-interface", "better-accessibility", "better-colors", "better-layout", "better-typography", "better-ui", "better-writing", "break", "explain-interface", "interface-review", "variant"}
        self.assertEqual([tree / "design-engineering/SKILL.md"], discoverable)
        expected_domains = {name.removeprefix("better-") for name in names if name != "better-interface"}
        self.assertEqual(expected_domains, {path.parent.name for path in (tree / "design-engineering/references").glob("*/overview.md")})
        metadata = yaml.safe_load(
            (tree / "design-engineering/agents/openai.yaml").read_text(encoding="utf-8")
        )
        self.assertTrue(metadata["interface"]["default_prompt"].startswith("$interfaces:design-engineering "))
        self.assertTrue(metadata["policy"]["allow_implicit_invocation"])
        router = (tree / "design-engineering/SKILL.md").read_text(encoding="utf-8")
        for domain in ("accessibility", "layout", "writing", "typography", "colors", "ui"):
            self.assertIn(f"references/{domain}/overview.md", router)
        self.assertFalse(list((tree / "design-engineering/references").rglob("SKILL.md")))

    def test_interfaces_requires_valid_upstream_router(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            upstream = root / "source"
            upstream.mkdir()
            for body in (None, "malformed router", "---\nname: wrong-router\n---\n"):
                with self.subTest(body=body):
                    router = upstream / "better-interface"
                    if body is not None:
                        router.mkdir(exist_ok=True)
                        (router / "SKILL.md").write_text(body)
                    result = subprocess.run(["uv", "run", "--locked", "python", str(ROOT / "tools/skill-sync/interfaces.py"), str(upstream), str(root / "candidate")], cwd=ROOT, capture_output=True, text=True)
                    self.assertNotEqual(0, result.returncode, "missing or malformed upstream router was accepted")

    def test_complete_emil_resources_are_reachable_behind_one_router(self) -> None:
        router = ROOT / "plugins/interfaces/skills/design-engineering"
        names = {"emil-design-eng", "animate", "animate-expo", "review-animations", "improve-animations", "find-animation-opportunities", "animation-vocabulary", "apple-design", "write-swift", "pick-ui-library", "prototype", "mobile-native", "break-ui", "ask-sonner"}
        pack = router / "references/emil"
        self.assertEqual(names, {p.parent.name for p in pack.glob("*/overview.md")})
        self.assertTrue((pack / "LICENSE.txt").is_file())
        self.assertIn("Copyright (c) 2026 Jakub Krehel", (router / "jakub-LICENSE.txt").read_text())
        self.assertIn("Copyright (c) 2026 Emil Kowalski", (pack / "LICENSE.txt").read_text())
        for name in names:
            self.assertIn(f"references/emil/{name}/overview.md", (router / "SKILL.md").read_text())
        self.assertEqual([router / "SKILL.md"], list(router.rglob("SKILL.md")))

    def test_change_review_handoff_uses_upstream_contract_before_screen_rules(self) -> None:
        router = (ROOT / "plugins/interfaces/skills/design-engineering/SKILL.md").read_text()
        routing = router.split("## Core Principles", 1)[0]
        self.assertIn("[upstream.md](upstream.md)", routing)
        self.assertIn("[review-format.md](review-format.md)", routing)
        self.assertIn("Introduced", routing)
        self.assertIn("Regression", routing)
        self.assertIn("Pre-existing", routing)
        self.assertIn("take precedence", routing)
        self.assertIn("`better-interface` means this `design-engineering`", routing)
        self.assertIn("do not look for another installed skill under the old name", routing)

    def test_specialized_modes_route_before_holistic_output(self) -> None:
        router = (ROOT / "plugins/interfaces/skills/design-engineering/SKILL.md").read_text()
        routing = router.split("## Core Principles", 1)[0]
        for name in ("explain-interface", "variant", "break", "interface-review"):
            self.assertIn(f"references/{name}/overview.md", routing)
        self.assertIn("Return that mode's result", routing)
        self.assertIn("without appending the holistic format", routing)
        self.assertNotIn("$interfaces:interface-review", router)
        variant_route = next(line for line in routing.splitlines() if "Build design alternatives" in line)
        self.assertIn("escalation triggers in [upstream.md](upstream.md)", variant_route)
        self.assertIn("only while the picker", routing)
        self.assertIn("has focus, or expose a disable/remap option", routing)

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
                self.assertRegex(document, r"(?is)(router|local).*(preserv|保留|自有)")

    def test_sync_preserves_owned_router_and_sidecar(self) -> None:
        for plugin, router, upstream_skill in (
            ("interfaces", "design-engineering", "better-accessibility"),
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
                if plugin == "interfaces":
                    upstream_router = upstream / "better-interface"
                    upstream_router.mkdir()
                    (upstream_router / "SKILL.md").write_text("---\nname: better-interface\ndescription: upstream router\n---\n\n[format](review-format.md)\n")
                    (upstream_router / "review-format.md").write_text("Upstream format")
                    manual = upstream / "variant"
                    (manual / "agents").mkdir(parents=True)
                    (manual / "SKILL.md").write_text("---\nname: variant\ndescription: variants\ndisable-model-invocation: true\n---\n\n## Review Output Format\nKeep this standalone output\n")
                    (manual / "agents/openai.yaml").write_text('interface:\n  display_name: "Variants"\n  short_description: "Build interface variants"\npolicy:\n  allow_implicit_invocation: false\n')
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
                expected = {tree / "SKILL.md"}
                if plugin == "interfaces":
                    self.assertIn("Keep this standalone output", (tree / "references/variant/overview.md").read_text())
                    self.assertFalse(list((tree / "references").rglob("agents")))
                    self.assertIn("[format](review-format.md)", (tree / "upstream.md").read_text())
                    self.assertEqual("Upstream format", (tree / "review-format.md").read_text().strip())
                self.assertEqual(expected, set((target / "skills").rglob("SKILL.md")))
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
                if plugin == "interfaces":
                    environment = {**os.environ, "PATH": f"{tools}:{os.environ['PATH']}", "FIXTURE_UPSTREAM": str(fixture / "upstream")}
                    check = subprocess.run(["bash", str(target / "scripts/sync-interfaces.sh"), "--check"], cwd=fixture, env=environment, capture_output=True, text=True, timeout=30)
                    self.assertEqual(0, check.returncode, check.stdout + check.stderr)
                    shutil.rmtree(upstream / "variant")
                    check = subprocess.run(["bash", str(target / "scripts/sync-interfaces.sh"), "--check"], cwd=fixture, env=environment, capture_output=True, text=True, timeout=30)
                    self.assertNotEqual(0, check.returncode)
                    self.assertTrue((tree / "references/variant/overview.md").exists())
                    sync = subprocess.run(["bash", str(target / "scripts/sync-interfaces.sh"), "--force", "--no-backup"], cwd=fixture, env=environment, capture_output=True, text=True, timeout=30)
                    self.assertEqual(0, sync.returncode, sync.stdout + sync.stderr)
                    self.assertFalse((target / "skills/variant").exists())
                    self.assertFalse((tree / "references/variant").exists())
                    installed = {str(path.relative_to(target / "skills")): path.read_bytes() for path in (target / "skills").rglob("*") if path.is_file()}
                    upstream_entry.write_text("Malformed upstream without frontmatter")
                    failed = subprocess.run(["bash", str(target / "scripts/sync-interfaces.sh"), "--force", "--no-backup"], cwd=fixture, env=environment, capture_output=True, text=True, timeout=30)
                    self.assertEqual(2, failed.returncode)
                    after_failure = {str(path.relative_to(target / "skills")): path.read_bytes() for path in (target / "skills").rglob("*") if path.is_file()}
                    self.assertEqual(installed, after_failure)




def _frontmatter(path: Path) -> dict[str, object]:
    text = path.read_text(encoding="utf-8")
    match = re.match(r"\A---\n(.*?)\n---(?:\n|$)", text, re.S)
    assert match
    return yaml.safe_load(match.group(1))


if __name__ == "__main__":
    unittest.main()
