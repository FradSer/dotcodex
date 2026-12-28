from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
PROVENANCE_URL = "https://github.com/Leonxlnx/taste-skill"
DENEST_PATH = ROOT / "tools/skill-sync/denest.py"
SPEC = importlib.util.spec_from_file_location("skill_sync_denest", DENEST_PATH)
assert SPEC and SPEC.loader
denest = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(denest)


def _skill_sync_module(name: str):
    """Import a transform module from tools/skill-sync for a contract test."""
    sys.path.insert(0, str(ROOT / "tools/skill-sync"))
    try:
        spec = importlib.util.spec_from_file_location(f"skill_sync_{name}", ROOT / f"tools/skill-sync/{name}.py")
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(ROOT / "tools/skill-sync"))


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
            (emil / "emil-design-eng/agents").mkdir(parents=True)
            (emil / "emil-design-eng/SKILL.md").write_text(
                "---\nname: emil-design-eng\n---\n[recipes](RECIPES.md)\n[review](../improve-animations/SKILL.md)\nMotion purpose\n"
            )
            (emil / "emil-design-eng/RECIPES.md").write_text("Interruptible example\n")
            (emil / "emil-design-eng/agents/openai.yaml").write_text("unused")
            (emil / "improve-animations").mkdir()
            (emil / "improve-animations/SKILL.md").write_text("---\nname: improve-animations\n---\nReview contract\n")
            (emil / "apple-design").mkdir()
            (emil / "apple-design/SKILL.md").write_text(
                "---\nname: apple-design\n---\nSee `../emil-design-eng/SKILL.md`\n"
            )
            (emil / "pick-ui-library").mkdir()
            (emil / "pick-ui-library/SKILL.md").write_text(
                "---\nname: pick-ui-library\n---\nFollow `../emil-design-eng/SKILL.md`\n"
            )
            (root / "performance-cheatsheet.md").write_text("Speed  \nmatters\n")
            target = root / "target"
            result = subprocess.run(
                [
                    "uv",
                    "run",
                    "--locked",
                    "python",
                    str(ROOT / "tools/skill-sync/interfaces.py"),
                    str(jakub),
                    str(target),
                    "--emil",
                    str(emil),
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )
            self.assertEqual(0, result.returncode, result.stderr)
            pack = target / "design-engineering/references/motion"
            self.assertIn("Motion purpose", (pack / "build/overview.md").read_text())
            self.assertIn("../improve-animations/overview.md", (pack / "build/overview.md").read_text())
            self.assertEqual("Interruptible example\n", (pack / "build/RECIPES.md").read_text())
            self.assertFalse(list(target.rglob("SKILL.md")))
            self.assertFalse(list(pack.rglob("agents")))
            self.assertEqual(
                denest.normalize_markdown("Speed  \nmatters\n"), (pack / "performance-cheatsheet.md").read_text()
            )
            # A sibling skill can land in another domain, so its link is repointed.
            self.assertIn(
                "../../motion/build/overview.md", (pack.parent / "platform/apple-design/overview.md").read_text()
            )
            self.assertIn("../motion/build/overview.md", (pack.parent / "ui/library-selection.md").read_text())

    def test_every_relative_reference_link_resolves(self) -> None:
        references = ROOT / "plugins/interfaces/skills/design-engineering/references"
        dangling: dict[str, set[str]] = {}
        for path in sorted(references.rglob("*.md")):
            for target in re.findall(r"\]\(([^:# )]+\.(?:md|mjs|js|css|html))(?:#[^)]*)?\)", path.read_text()):
                if not (path.parent / target).resolve().is_file():
                    dangling.setdefault(str(path.relative_to(references)), set()).add(target)
            for mention in re.findall(r"\.\./[A-Za-z0-9_./-]+\.md", path.read_text(encoding="utf-8")):
                if not (path.parent / mention).resolve().is_file():
                    dangling.setdefault(str(path.relative_to(references)), set()).add(mention)
        self.assertEqual({}, dangling, "a shipped reference links to a file that does not exist")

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

    def test_interfaces_has_one_router_and_every_domain_and_mode_reference(self) -> None:
        tree = ROOT / "plugins/interfaces/skills"
        quality_domains = {
            "accessibility",
            "colors",
            "imagery",
            "layout",
            "motion",
            "platform",
            "typography",
            "ui",
            "writing",
        }
        mode_references = {
            "afk",
            "break",
            "build-design",
            "explain-interface",
            "interface-review",
            "page-build",
            "review",
            "state-machine",
            "upskill",
            "variant",
            "viewport-audit",
        }
        self.assertEqual([tree / "design-engineering/SKILL.md"], sorted(tree.rglob("SKILL.md")))
        references = tree / "design-engineering/references"
        expected = quality_domains | mode_references
        self.assertEqual(expected, {path.parent.name for path in references.glob("*/overview.md")})
        self.assertEqual(expected, {path.name for path in references.iterdir() if path.is_dir()})
        metadata = yaml.safe_load((tree / "design-engineering/agents/openai.yaml").read_text(encoding="utf-8"))
        self.assertTrue(metadata["interface"]["default_prompt"].startswith("$interfaces:design-engineering "))
        self.assertTrue(metadata["policy"]["allow_implicit_invocation"])
        router = (tree / "design-engineering/SKILL.md").read_text(encoding="utf-8")
        for reference in expected:
            self.assertIn(f"references/{reference}/overview.md", router)
        self.assertFalse(list(references.rglob("SKILL.md")))

    def test_interfaces_dissolves_every_upstream_namespace(self) -> None:
        references = ROOT / "plugins/interfaces/skills/design-engineering/references"
        forbidden = {"emil", "taste", "taste-skill", "design-taste-frontend", "jakub", "jakubkrehel", "leonxlnx"}
        for path in references.rglob("*"):
            self.assertFalse(forbidden & set(path.relative_to(references).parts), path)
        for moved in ("enter-exit.md", "icon-transitions.md", "performance.md"):
            self.assertFalse((references / "ui" / moved).exists(), moved)
            self.assertTrue((references / "motion" / moved).is_file(), moved)
        expected_ui = {
            "ui-research",
            "icons.md",
            "learn-taste",
            "library-selection.md",
            "overview.md",
            "page-cards.md",
            "page-icons.md",
            "reporting.md",
            "sonner-api.md",
            "sonner.md",
            "surfaces.md",
            "ui-cheatsheet.md",
        }
        self.assertEqual(expected_ui, {path.name for path in (references / "ui").iterdir()})

    def test_every_retained_workflow_is_reachable_from_its_owning_domain(self) -> None:
        references = ROOT / "plugins/interfaces/skills/design-engineering/references"
        retained = {
            "motion": (
                "build",
                "animate-expo",
                "animation-vocabulary",
                "choreograph",
                "gestures",
                "improve-animations",
            ),
            "layout": ("fix-layout-shift",),
            "platform": ("apple-design", "mobile-native", "write-swift"),
            "ui": ("learn-taste", "ui-research"),
            "variant": ("prototype",),
            "break": ("break-ui",),
        }
        for domain, names in retained.items():
            overview = (references / domain / "overview.md").read_text(encoding="utf-8")
            for name in names:
                self.assertTrue((references / domain / name / "overview.md").is_file(), f"{domain}/{name}")
                self.assertIn(f"references/{domain}/{name}/overview.md", overview)
        for workflow, resources in (
            ("build", ("RECIPES", "TECHNIQUES")),
            ("improve-animations", ("REVIEW", "AUDIT", "FIND", "REMOVE", "INTERRUPT", "PERFORMANCE", "RULES")),
        ):
            folder = references / "motion" / workflow
            body = (folder / "overview.md").read_text()
            for file in resources:
                self.assertIn(f"({file}.md)", body)
                self.assertTrue((folder / f"{file}.md").is_file())
        for retired in (
            "animate",
            "animation-performance",
            "find-animation-opportunities",
            "interrupt-ui",
            "remove-animations",
            "review-animations",
        ):
            self.assertFalse((references / "motion" / retired).exists())
        for singleton, target in (
            ("emil-design-eng/overview.md", "motion/build/overview.md"),
            ("pick-ui-library/overview.md", "ui/library-selection.md"),
            ("ask-sonner/overview.md", "ui/sonner.md"),
            ("ask-sonner/API.md", "ui/sonner-api.md"),
            ("performance-cheatsheet.md", "motion/performance-cheatsheet.md"),
            ("ui-cheatsheet.md", "ui/ui-cheatsheet.md"),
        ):
            self.assertTrue((references / target).is_file(), singleton)
        self.assertFalse(
            (references / "ui/ask-emil").exists(), "an upstream router over its own skills is not mirrored"
        )
        ui_overview = (references / "ui/overview.md").read_text(encoding="utf-8")
        for target in (
            "references/ui/ui-research/overview.md",
            "references/ui/library-selection.md",
            "references/ui/sonner.md",
        ):
            self.assertIn(target, ui_overview)

    def test_design_taste_content_lands_in_the_domains_that_own_it(self) -> None:
        router = ROOT / "plugins/interfaces/skills/design-engineering"
        required = (
            "references/page-build/overview.md",
            "references/page-build/sections.md",
            "references/page-build/sections-library.md",
            "references/page-build/system.md",
            "references/page-build/gate.md",
            "references/page-build/perf.md",
            "references/layout/page-composition.md",
            "references/writing/page-copy.md",
            "references/writing/page-copy-voice.md",
            "references/writing/page-copy-registers.md",
            "references/writing/page-copy-moves.md",
            "references/writing/page-copy-tells.md",
            "references/motion/page-motion.md",
            "references/motion/page-moments.md",
            "references/motion/scenes.md",
            "references/imagery/overview.md",
            "references/imagery/backgrounds.md",
            "references/imagery/diagrams.md",
            "references/imagery/effects-usage.md",
            "references/imagery/effects-creative.md",
            "references/imagery/effects-objects.md",
            "references/ui/page-cards.md",
            "references/ui/page-icons.md",
            "scripts/gate.mjs",
            "scripts/start.mjs",
            "scripts/consistency.mjs",
            "library/palettes.json",
            "library/type.json",
            "assets/starter.html",
            "assets/system.css",
            "taste-LICENSE.txt",
            "emil-LICENSE.txt",
        )
        for relative in required:
            self.assertTrue((router / relative).is_file(), relative)
        self.assertFalse((router / "README.md").exists())
        self.assertFalse((router / "tests").exists())
        self.assertFalse((router / "evals").exists())
        self.assertIn("Copyright (c) 2026 Leonxlnx", (router / "taste-LICENSE.txt").read_text(encoding="utf-8"))
        self.assertIn("Copyright (c) 2026 Emil Kowalski", (router / "emil-LICENSE.txt").read_text(encoding="utf-8"))
        self.assertIn("Copyright (c) 2026 Jakub Krehel", (router / "jakub-LICENSE.txt").read_text(encoding="utf-8"))
        budget = (router / "references/page-build/overview.md").read_text(encoding="utf-8")
        self.assertIn("house rules", budget)
        self.assertIn("sections.md", budget)
        self.assertIn("gate.md", budget)
        self.assertNotIn("layout-v4.md", budget)

    def test_page_directions_and_imagery_are_reachable_without_new_skills(self) -> None:
        router = ROOT / "plugins/interfaces/skills/design-engineering"
        page = router / "references/page-build"
        imagery = router / "references/imagery"
        overview = (page / "overview.md").read_text()
        for target in ("style.mjs", "look.mjs", "kit.md", "plain-language.md"):
            self.assertIn(target, overview)
        styles = {
            "character",
            "index",
            "objects",
            "operations",
            "photographic",
            "print",
            "signal",
            "space",
            "type",
            "workspace",
        }
        self.assertEqual(styles, {row["family"] for row in json.loads((router / "library/styles.json").read_text())})
        for style in styles:
            self.assertIn(f"styles/{style}/overview.md", overview)
            self.assertTrue((page / "styles" / style / "overview.md").is_file())
        self.assertIn("(photos.md)", (imagery / "overview.md").read_text())
        self.assertIn("DESIGN_ENGINEERING_RECENT", (imagery / "overview.md").read_text())
        self.assertTrue((imagery / "photos.md").is_file())
        for name in ("brand-mark", "data-picture", "illustrate", "image-direction", "mascot"):
            self.assertIn(f"{name}/overview.md", (imagery / "overview.md").read_text())
            for file in ("overview.md", "check.mjs", "example/index.html"):
                self.assertTrue((imagery / name / file).is_file(), f"{name}/{file}")
        for entry in (router / "SKILL.md", router / "references/writing/overview.md"):
            self.assertIn("plain-language.md", entry.read_text())
        self.assertTrue((router / "references/writing/plain-language.md").is_file())

    def test_independent_copy_cannot_silently_diverge_from_page_writing(self) -> None:
        taste = _skill_sync_module("taste")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            design = root / "skills/taste-skill"
            copy = root / "skills/taste-copywriting"
            (design / "references").mkdir(parents=True)
            copy.mkdir()
            (design / "SKILL.md").write_text("---\nname: design-taste-frontend\n---\n# Design\n")
            (design / "references/writing.md").write_text("# Writing\n")
            (copy / "SKILL.md").write_text("---\nname: taste-copywriting\n---\n# Other\n")
            with self.assertRaisesRegex(ValueError, "taste-copywriting"):
                taste.build(design, root / "out", taste.load_sync())

    def test_runtime_brand_of_the_ingested_tooling_is_local(self) -> None:
        taste = _skill_sync_module("taste")
        router = ROOT / "plugins/interfaces/skills/design-engineering"
        offenders = []
        for path in router.rglob("*"):
            if not path.is_file() or path.suffix not in taste.TEXT_SUFFIXES:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            text = text.replace(PROVENANCE_URL, "").lower()
            if any(token in text for token in ("taste-skill", "tasteskill", "taste_skill", "design-taste-frontend")):
                offenders.append(f"{path.relative_to(router)}: brand token")
        self.assertEqual([], offenders)
        photos = (router / "scripts/photos.mjs").read_text(encoding="utf-8")
        self.assertIn(PROVENANCE_URL, photos, "the upstream project URL stays as provenance")
        self.assertIn("design-engineering-photos/1.0", photos)
        self.assertIn("'.design-engineering'", (router / "scripts/gate.mjs").read_text(encoding="utf-8"))
        self.assertIn("DESIGN_ENGINEERING_TMP", (router / "scripts/shoot.mjs").read_text(encoding="utf-8"))
        self.assertIn("DESIGN_ENGINEERING_RECENT", (router / "scripts/start.mjs").read_text(encoding="utf-8"))
        self.assertIn("DESIGN_ENGINEERING_ICON_CACHE", (router / "scripts/icons.mjs").read_text(encoding="utf-8"))
        self.assertIn("design engineering gate:", (router / "scripts/gate.mjs").read_text(encoding="utf-8"))

    def test_migrated_references_do_not_mention_the_upstream_entry_file(self) -> None:
        references = ROOT / "plugins/interfaces/skills/design-engineering/references"
        migrated = [references / "motion", references / "platform", references / "ui"]
        migrated += [references / "variant/prototype", references / "break/break-ui"]
        for directory in migrated:
            for path in sorted(directory.rglob("*.md")):
                self.assertNotIn("SKILL.md", path.read_text(encoding="utf-8"), path)

    def test_every_declared_fragment_is_installed(self) -> None:
        sync = json.loads((ROOT / "tools/skill-sync/interfaces-sync.json").read_text(encoding="utf-8"))
        router = ROOT / "plugins/interfaces/skills/design-engineering"
        fragments = ROOT / "tools/skill-sync/interfaces-fragments"
        for target, fragment in sync["appends"].items():
            marker = next(
                line for line in (fragments / fragment).read_text(encoding="utf-8").splitlines() if line.strip()
            )
            self.assertIn(marker, (router / target).read_text(encoding="utf-8"), f"{fragment} did not land in {target}")

    def test_design_taste_transform_claims_every_upstream_file(self) -> None:
        taste = _skill_sync_module("taste")
        with tempfile.TemporaryDirectory() as directory:
            upstream = Path(directory) / "taste-skill"
            (upstream / "references").mkdir(parents=True)
            (upstream / "SKILL.md").write_text("---\nname: design-taste-frontend\n---\n", encoding="utf-8")
            mapping = taste.load_mapping()
            declared = [entry["source"] for entry in mapping.derived]
            declared += [entry["source"] for entry in mapping.copied]
            declared += list(mapping.consumed) + list(mapping.dropped)
            for relative in declared:
                (upstream / relative).parent.mkdir(parents=True, exist_ok=True)
                (upstream / relative).write_text(f"# {relative}\n", encoding="utf-8")
            mapping.claim(upstream)
            (upstream / "references/unmapped.md").write_text("# Unmapped\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                mapping.claim(upstream)

    def test_design_taste_mapping_never_targets_a_locally_owned_file(self) -> None:
        sync = json.loads((ROOT / "tools/skill-sync/interfaces-sync.json").read_text(encoding="utf-8"))
        owned = set(sync["owned"])
        generated = {entry["target"] for entry in sync["taste"]["derived"]}
        generated |= {entry["target"] for entry in sync["taste"]["copied"]}
        self.assertEqual(set(), {path for path in owned & generated})
        for path, sources in sync["curated"].items():
            self.assertIn(path, owned, f"curated file must be owned: {path}")
            self.assertTrue(sources, f"curated file must name its upstream inputs: {path}")
            for source in sources:
                self.assertRegex(source["sha256"], r"^[0-9a-f]{64}$")
        for path in sync["curated"]:
            self.assertTrue((ROOT / "plugins/interfaces/skills" / path).is_file(), path)

    def test_every_shipped_reference_path_resolves(self) -> None:
        taste = _skill_sync_module("taste")
        root = ROOT / "plugins/interfaces/skills/design-engineering"
        dangling: dict[str, set[str]] = {}
        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.suffix not in taste.TEXT_SUFFIXES:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for mention in re.findall(r"references/[A-Za-z0-9_./-]+\.md", text):
                if not (root / mention).is_file():
                    dangling.setdefault(str(path.relative_to(root)), set()).add(mention)
        self.assertEqual({}, dangling, "a shipped file names a reference path that does not exist")

    def test_interfaces_resources_survive_common_global_git_ignores(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            excludes = Path(directory) / "ignore"
            excludes.write_text("build/\nparts/\n")
            result = subprocess.run(
                ["git", "-c", f"core.excludesFile={excludes}", "check-ignore", "--no-index", "--stdin"],
                input="".join(
                    f"plugins/interfaces/skills/design-engineering/{path}\n"
                    for path in (
                        "references/motion/build/overview.md",
                        "assets/parts/nav.js",
                        "assets/motion/parts/index.html",
                    )
                ),
                cwd=ROOT,
                capture_output=True,
                text=True,
            )
            self.assertEqual(1, result.returncode, result.stdout + result.stderr)

    def test_runtime_paths_distinguish_project_notes_from_installed_guides(self) -> None:
        root = ROOT / "plugins/interfaces/skills/design-engineering"
        plan = (root / "scripts/start.mjs").read_text()
        self.assertIn("path.join(dir, 'copy.md')", plan)
        self.assertIn("references/writing/page-copy.md", plan)
        for guide, context in (
            ("page-build/story.md", "the copy notes (`.design-engineering/copy.md`)"),
            ("page-build/gate.md", "`.design-engineering/copy.md` or the waivers"),
            ("writing/page-copy-moves.md", "the voice card (`.design-engineering/copy.md`)"),
        ):
            self.assertIn(context, (root / "references" / guide).read_text())
        self.assertIn("references/imagery/' + name + '/overview.md", plan)
        self.assertIn(
            "references/page-build/styles/' + r.family + '/overview.md",
            (root / "scripts/lib/style-catalogue.mjs").read_text(),
        )
        for file in (root / "references/imagery").rglob("*.mjs"):
            for link in re.findall(r"""['"](\.\./[^'"]+\.mjs)['"]""", file.read_text()):
                self.assertTrue((file.parent / link).is_file(), (file, link))

    @unittest.skipUnless(shutil.which("node"), "Node is needed for the offline page tools")
    def test_offline_page_tools_use_installed_resources(self) -> None:
        root = ROOT / "plugins/interfaces/skills/design-engineering"
        if int(subprocess.check_output(["node", "-p", "process.versions.node.split('.')[0]"])) < 22:
            self.skipTest("The page tools require Node 22+")
        with tempfile.TemporaryDirectory() as directory:

            def run(*args: str) -> str:
                return subprocess.check_output(
                    ["node", str(root / args[0]), *args[1:]], cwd=directory, text=True, timeout=20
                )

            run("scripts/blocks-index.mjs", "--check")
            run("scripts/scenes-index.mjs", "--check")
            for check in (root / "references/imagery").glob("*/check.mjs"):
                run(str(check))
            result = run(
                "scripts/style.mjs",
                "portfolio",
                "Alpine essays",
                "--media",
                "photo",
                "--from",
                "salon,horizon,portrait",
                "--fresh",
                "--seed",
                "13",
                "--start",
                "--type",
                "--story",
                "--json",
            )
            pick = json.loads(result)["picks"][0]
            self.assertEqual(f"references/page-build/styles/{pick['family']}/overview.md", pick["guide"])
            self.assertTrue((root / pick["guide"]).is_file())
            for kind, file in (("start", "opening.html"), ("story", "body.html")):
                folder = Path(pick[kind]["folder"])
                self.assertEqual((".design-engineering", kind), folder.parts[:2])
                self.assertTrue((Path(directory) / folder / file).is_file())

    def test_design_taste_rewrites_a_relative_reference_link(self) -> None:
        taste = _skill_sync_module("taste")
        mapping = taste.load_mapping()
        link = '<a href="../../references/effects-objects.md">When to use one</a>'
        self.assertIn('href="../../references/imagery/effects-objects.md"', mapping.apply_rewrites(link, link))
        installed = (ROOT / "plugins/interfaces/skills/design-engineering/assets/objects/index.html").read_text(
            encoding="utf-8"
        )
        self.assertIn('href="../../references/imagery/effects-objects.md"', installed)

    def test_emil_declared_drops_stay_out_and_unmapped_workflows_fail(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            jakub = root / "jakub"
            (jakub / "better-interface").mkdir(parents=True)
            (jakub / "better-interface/SKILL.md").write_text("---\nname: better-interface\n---\nQuality floor\n")
            emil = root / "emil"
            (emil / "gestures").mkdir(parents=True)
            (emil / "gestures/SKILL.md").write_text("---\nname: gestures\n---\nMotion purpose\n")
            (emil / "ask-emil").mkdir()
            (emil / "ask-emil/SKILL.md").write_text("---\nname: ask-emil\n---\nA router over the skills in this repo\n")
            (emil / "fix-layout-shift").mkdir()
            (emil / "fix-layout-shift/SKILL.md").write_text("---\nname: fix-layout-shift\n---\nLayout shift\n")
            (emil / "fix-layout-shift/Untitled").write_text("You get a before and after video of every fix.")
            (emil / "unmapped").mkdir()
            (emil / "unmapped/SKILL.md").write_text("---\nname: unmapped\n---\nNo declared domain\n")
            target = root / "target"
            command = [
                "uv",
                "run",
                "--locked",
                "python",
                str(ROOT / "tools/skill-sync/interfaces.py"),
                str(jakub),
                str(target),
                "--emil",
                str(emil),
            ]
            failed = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
            self.assertNotEqual(0, failed.returncode)
            self.assertIn("unmapped design engineering workflow: unmapped", failed.stderr)
            shutil.rmtree(emil / "unmapped")
            built = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(0, built.returncode, built.stderr)
            references = target / "design-engineering/references"
            self.assertTrue((references / "motion/gestures/overview.md").is_file())
            self.assertTrue((references / "layout/fix-layout-shift/overview.md").is_file())
            self.assertFalse(list(target.rglob("ask-emil")))
            self.assertFalse(list(target.rglob("Untitled")))

    def test_required_rewrite_fails_when_upstream_text_moves(self) -> None:
        taste = _skill_sync_module("taste")
        contract = taste.load_sync()
        contract["rewrites"].insert(0, {"pattern": "text upstream never wrote", "replacement": "x", "required": True})
        mapping = taste.Mapping(contract)
        mapping.render("# Title\n\nbody\n")
        with self.assertRaises(ValueError) as caught:
            mapping.verify_required()
        self.assertIn("required rewrite no longer matches", str(caught.exception))

    def test_shell_router_name_matches_the_contract(self) -> None:
        sync = json.loads((ROOT / "tools/skill-sync/interfaces-sync.json").read_text(encoding="utf-8"))
        script = (ROOT / "plugins/interfaces/scripts/sync-interfaces.sh").read_text(encoding="utf-8")
        self.assertIn(f'ROUTER="{sync["router"]}"', script)

    def test_candidate_never_contains_a_locally_owned_path(self) -> None:
        taste = _skill_sync_module("taste")
        sync = taste.load_sync()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            jakub = root / "jakub"
            (jakub / "better-interface").mkdir(parents=True)
            (jakub / "better-interface/SKILL.md").write_text("---\nname: better-interface\n---\nQuality floor\n")
            colors = jakub / "better-colors"
            (colors / "agents").mkdir(parents=True)
            (colors / "SKILL.md").write_text("---\nname: better-colors\n---\nUpstream color domain\n")
            (colors / "color-usage.md").write_text("UPSTREAM DERIVED COLOR USAGE\n")
            target = root / "candidate"
            result = subprocess.run(
                [
                    "uv",
                    "run",
                    "--locked",
                    "python",
                    str(ROOT / "tools/skill-sync/interfaces.py"),
                    str(jakub),
                    str(target),
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )
            self.assertEqual(0, result.returncode, result.stderr)
            for entry in sync["owned"]:
                self.assertFalse((target / entry).exists(), f"candidate must not carry an owned path: {entry}")
            self.assertTrue((target / "design-engineering/references/colors/overview.md").is_file())
            self.assertIn(
                "Upstream color domain", (target / "design-engineering/references/colors/overview.md").read_text()
            )

    def test_curated_digest_change_is_reported(self) -> None:
        taste = _skill_sync_module("taste")
        with tempfile.TemporaryDirectory() as directory:
            upstream = Path(directory) / "taste-skill"
            (upstream / "references").mkdir(parents=True)
            rule = upstream / "references/type.md"
            rule.write_text("# Type\n\nOriginal rule\n", encoding="utf-8")
            contract = {
                "curated": {
                    "design-engineering/references/typography/spacing-and-sizing.md": [
                        {"repo": "Leonxlnx/taste-skill", "path": "references/type.md", "sha256": ""}
                    ]
                }
            }
            upstreams = {"Leonxlnx/taste-skill": upstream}
            self.assertRegex(taste.curated_drift(contract, upstreams)[0], "no recorded digest")
            self.assertTrue(taste.record_digests(contract, upstreams))
            self.assertEqual([], taste.curated_drift(contract, upstreams))
            rule.write_text("# Type\n\nChanged upstream rule\n", encoding="utf-8")
            problems = taste.curated_drift(contract, upstreams)
            self.assertEqual(1, len(problems))
            self.assertIn("needs a hand merge", problems[0])
            self.assertTrue(taste.record_digests(contract, upstreams))
            self.assertEqual([], taste.curated_drift(contract, upstreams))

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
                    result = subprocess.run(
                        [
                            "uv",
                            "run",
                            "--locked",
                            "python",
                            str(ROOT / "tools/skill-sync/interfaces.py"),
                            str(upstream),
                            str(root / "candidate"),
                        ],
                        cwd=ROOT,
                        capture_output=True,
                        text=True,
                    )
                    self.assertNotEqual(0, result.returncode, "missing or malformed upstream router was accepted")

    def test_interfaces_reference_graph_has_no_orphaned_guides(self) -> None:
        root = ROOT / "plugins/interfaces/skills/design-engineering"
        guides = set((root / "references").rglob("*.md"))
        pending = [root / "SKILL.md"]
        visited = set()
        while pending:
            path = pending.pop()
            if path in visited:
                continue
            visited.add(path)
            body = path.read_text()
            # Markdown links are relative to their document. Inline reference paths start at the skill.
            for link in re.findall(r"\]\(([^:# )]+\.md)(?:#[^)]*)?\)", body):
                target = (path.parent / link).resolve()
                if target in guides:
                    pending.append(target)
            pending.extend(root / link for link in re.findall(r"`(references/[\w./-]+\.md)`", body))
        self.assertEqual([], sorted(str(path.relative_to(root)) for path in guides - visited))

    def test_interfaces_holistic_protocol_is_local_to_review(self) -> None:
        root = ROOT / "plugins/interfaces/skills/design-engineering"
        entry = (root / "SKILL.md").read_text()
        path = "references/review/overview.md"
        sync = json.loads((ROOT / "tools/skill-sync/interfaces-sync.json").read_text())
        self.assertIn(f"design-engineering/{path}", sync["owned"])
        self.assertIn(f"({path})", entry)
        review = (root / path).read_text()
        for marker in ("`quick`", "`full`", "Considered but rejected", "`Needs changes`"):
            self.assertIn(marker, review)
            self.assertNotIn(marker, entry)
        self.assertRegex(review, r"`quick`.*\b5\b")
        self.assertRegex(review, r"`full`.*\b15\b")
        for verdict in ("Block", "Approve"):
            self.assertIn(f"`{verdict}`", review)
        self.assertIn("../../upstream.md#rank-by-user-impact", review)
        self.assertIn("## Rank by user impact", (root / "upstream.md").read_text())
        for domain in (
            "accessibility",
            "layout",
            "writing",
            "typography",
            "colors",
            "ui",
            "motion",
            "imagery",
            "platform",
        ):
            self.assertIn(f"references/{domain}/overview.md", review)

    def test_interfaces_shortcuts_reach_the_selected_task(self) -> None:
        root = ROOT / "plugins/interfaces/skills/design-engineering"
        router = (root / "SKILL.md").read_text()
        for domain, heading in (("ui", "UI research and implementation"), ("motion", "Motion workflows")):
            guide = f"references/{domain}/overview.md"
            anchor = heading.lower().replace(" ", "-")
            self.assertIn(f"({guide}#{anchor})", router)
            self.assertIn(f"## {heading}\n", (root / guide).read_text())
        for topic in ("layout/fix-layout-shift/CATALOG.md", "variant/prototype/PICKER.md"):
            self.assertIn(f"(references/{topic})", router)
            self.assertTrue((root / "references" / topic).is_file())

    def test_interfaces_design_priority_and_specialized_routes(self) -> None:
        router = (ROOT / "plugins/interfaces/skills/design-engineering/SKILL.md").read_text()
        self.assertEqual(
            ["Constraints", "Brief", "Project", "Platform", "Domain", "Style"],
            re.findall(r"^\d+\. \*\*([A-Za-z]+)\b", router, re.MULTILINE),
        )
        self.assertNotIn("$interfaces:interface-review", router)
        self.assertRegex(router, r"(?i)diagnos\w+.*audits.*read-only")
        self.assertIn("`better-interface`", router)
        change = next(line for line in router.splitlines() if "references/interface-review/overview.md" in line)
        for marker in ("(upstream.md)", "(review-format.md)", "Introduced", "Regression", "Pre-existing"):
            self.assertIn(marker, change)
        self.assertNotIn("references/review/", change)
        motion = next(line for line in router.splitlines() if "references/interface-review/scope-resolution.md" in line)
        self.assertIn("references/motion/improve-animations/", motion)
        self.assertNotIn("review-format.md", motion)
        variant = next(line for line in router.splitlines() if "references/variant/overview.md" in line)
        self.assertIn("references/variant/picker.md", variant)
        self.assertIn("upstream.md#rank-by-user-impact", variant)
        self.assertRegex(router, "single-character.*focus.*disable/remap")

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
        interfaces = (ROOT / "plugins/interfaces/SYNC.md").read_text(encoding="utf-8")
        for repository in ("emilkowalski/skills", "Leonxlnx/taste-skill"):
            self.assertIn(repository, interfaces)
        self.assertIn("interfaces-sync.json", interfaces)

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
                emil_root = fixture / "emil"
                taste_root = fixture / "taste"
                if plugin == "interfaces":
                    upstream_router = upstream / "better-interface"
                    upstream_router.mkdir()
                    (upstream_router / "SKILL.md").write_text(
                        "---\nname: better-interface\ndescription: upstream router\n---\n\n[format](review-format.md)\n"
                    )
                    (upstream_router / "review-format.md").write_text("Upstream format")
                    colors = upstream / "better-colors"
                    (colors / "agents").mkdir(parents=True)
                    (colors / "SKILL.md").write_text(
                        "---\nname: better-colors\ndescription: colors\n---\n\nColor domain\n"
                    )
                    (colors / "color-usage.md").write_text("UPSTREAM DERIVED COLOR USAGE\n")
                    manual = upstream / "variant"
                    (manual / "agents").mkdir(parents=True)
                    (manual / "SKILL.md").write_text(
                        "---\nname: variant\ndescription: variants\ndisable-model-invocation: true\n---\n\n## Review Output Format\nKeep this standalone output\n"
                    )
                    (manual / "agents/openai.yaml").write_text(
                        'interface:\n  display_name: "Variants"\n  short_description: "Build interface variants"\npolicy:\n  allow_implicit_invocation: false\n'
                    )
                    (emil_root / "skills/prototype").mkdir(parents=True)
                    (emil_root / "skills/prototype/SKILL.md").write_text(
                        "---\nname: prototype\ndescription: prototypes\n---\n\nPrototype contract\n"
                    )
                    (emil_root / "performance-cheatsheet.md").write_text("Frame cost  \ntable\n")
                    (taste_root / "skills/taste-skill/references").mkdir(parents=True)
                    (taste_root / "skills/taste-skill/SKILL.md").write_text(
                        "---\nname: design-taste-frontend\ndescription: fixture taste\n---\n\n# Fixture taste\n"
                    )
                    (taste_root / "skills/taste-skill/references/photos.md").write_text(
                        "# Photographs\n\nFixture photographs\n"
                    )
                    (taste_root / "skills/taste-copywriting").mkdir()
                    (taste_root / "skills/taste-copywriting/SKILL.md").write_text(
                        "---\nname: taste-copywriting\n---\n# Writing\n"
                    )
                    (taste_root / "skills/taste-skill/references/writing.md").write_text("# Writing\n")
                    (taste_root / "LICENSE").write_text("MIT License\n\nCopyright (c) 2026 Fixture\n")
                    # A removed skill with a nested directory must leave no empty directory behind.
                    (upstream / upstream_skill / "nested").mkdir()
                    (upstream / upstream_skill / "nested/topic.md").write_text("Nested topic\n")
                # An upstream entrypoint must never replace the owned router.
                (upstream / "SKILL.md").write_text("UPSTREAM ENTRYPOINT\n")
                tools = fixture / "bin"
                tools.mkdir()
                if plugin == "lark":
                    (tools / "uv").write_text(
                        f"#!{shutil.which('python3')}\n" + "import os, subprocess, sys\n"
                        "if any(arg.endswith('gen-index.py') for arg in sys.argv) and '--locked' not in sys.argv:\n"
                        "    print('unlocked index runtime rejected by fixture', file=sys.stderr)\n"
                        "    sys.exit(77)\n"
                        + f"sys.exit(subprocess.call([{shutil.which('uv')!r}, *sys.argv[1:]], env={{k:v for k,v in os.environ.items() if k != 'VIRTUAL_ENV'}}))\n"
                    )
                    (tools / "uv").chmod(0o755)
                (tools / "lark-cli").write_text("#!/bin/sh\nprintf '%s\\n' 'lark-cli 1.0.0 (offline fixture)'\n")
                (tools / "lark-cli").chmod(0o755)
                git = tools / "git"
                git.write_text(
                    "#!/usr/bin/env bash\n"
                    'if [ "$1" = clone ]; then\n'
                    '  dest="${!#}"; url=""\n'
                    '  for arg in "$@"; do case "$arg" in http*) url="$arg" ;; esac; done\n'
                    '  mkdir -p "$dest"\n'
                    '  case "$url" in\n'
                    '    *taste-skill*) cp -R "$FIXTURE_TASTE/." "$dest/" ;;\n'
                    '    *emilkowalski*) cp -R "$FIXTURE_EMIL/." "$dest/" ;;\n'
                    '    *) cp -R "$FIXTURE_UPSTREAM/skills" "$dest/skills" ;;\n'
                    "  esac\n"
                    "elif [ \"$1\" = -C ]; then printf '%s\\n' fixture123; fi\n"
                )
                git.chmod(0o755)
                sync_env = {
                    **os.environ,
                    "PATH": f"{tools}:{os.environ['PATH']}",
                    "FIXTURE_UPSTREAM": str(fixture / "upstream"),
                    "FIXTURE_EMIL": str(emil_root),
                    "FIXTURE_TASTE": str(taste_root),
                }
                if plugin == "interfaces":
                    sync_json = fixture / "tools/skill-sync/interfaces-sync.json"
                    contract = json.loads(sync_json.read_text(encoding="utf-8"))
                    digest = hashlib.sha256((taste_root / "skills/taste-skill/SKILL.md").read_bytes()).hexdigest()
                    contract["curated"] = {
                        "design-engineering/references/page-build/overview.md": [
                            {"repo": "Leonxlnx/taste-skill", "path": "SKILL.md", "sha256": digest}
                        ]
                    }
                    sync_json.write_text(json.dumps(contract, indent=2) + "\n", encoding="utf-8")
                result = subprocess.run(
                    ["bash", str(target / "scripts" / f"sync-{plugin}.sh"), "--force", "--no-backup"],
                    cwd=fixture,
                    capture_output=True,
                    text=True,
                    timeout=30,
                    env=sync_env,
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
                    # A locally owned file survives every sync, and a generated file is rebuilt.
                    review = tree / "references/review/overview.md"
                    review.parent.mkdir(parents=True, exist_ok=True)
                    review.write_text("LOCAL REVIEW")
                    merged = tree / "references/page-build/overview.md"
                    merged.parent.mkdir(parents=True, exist_ok=True)
                    merged.write_text("HAND MERGED PAGE BUILD\n", encoding="utf-8")
                    generated = tree / "references/colors/color-usage.md"
                    generated.write_text("HAND EDIT OF GENERATED CONTENT\n", encoding="utf-8")
                    repeated = subprocess.run(
                        ["bash", str(target / "scripts/sync-interfaces.sh"), "--force", "--no-backup"],
                        cwd=fixture,
                        capture_output=True,
                        text=True,
                        timeout=30,
                        env=sync_env,
                    )
                    self.assertEqual(0, repeated.returncode, repeated.stdout + repeated.stderr)
                    self.assertEqual("LOCAL REVIEW", review.read_text())
                    self.assertEqual("HAND MERGED PAGE BUILD\n", merged.read_text(encoding="utf-8"))
                    self.assertEqual("UPSTREAM DERIVED COLOR USAGE\n", generated.read_text(encoding="utf-8"))
                    self.assertIn(
                        "Fixture photographs", (tree / "references/imagery/photos.md").read_text(encoding="utf-8")
                    )
                self.assertEqual(expected, set((target / "skills").rglob("SKILL.md")))
                derived = tree / (
                    "references/accessibility/overview.md" if plugin == "interfaces" else "lark-shared/lark-shared.md"
                )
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
                    cwd=fixture,
                    capture_output=True,
                    text=True,
                    timeout=30,
                    env=sync_env,
                )
                self.assertEqual(0, updated.returncode, updated.stdout + updated.stderr)
                self.assertEqual(3, len(list(backups.glob("*/preserve.txt"))))
                snapshots = [path for path in backups.rglob("*.md") if path.read_bytes() == previous]
                self.assertTrue(snapshots, "sync must back up derived content outside the installed plugin")
                if plugin == "interfaces":
                    environment = sync_env
                    check = subprocess.run(
                        ["bash", str(target / "scripts/sync-interfaces.sh"), "--check"],
                        cwd=fixture,
                        env=environment,
                        capture_output=True,
                        text=True,
                        timeout=30,
                    )
                    self.assertEqual(0, check.returncode, check.stdout + check.stderr)
                    # A hand-merged file watches its upstream input: a changed input stops the sync.
                    taste_entry = taste_root / "skills/taste-skill/SKILL.md"
                    taste_entry.write_text(taste_entry.read_text() + "\nChanged upstream rule\n", encoding="utf-8")
                    blocked = subprocess.run(
                        ["bash", str(target / "scripts/sync-interfaces.sh"), "--force"],
                        cwd=fixture,
                        env=environment,
                        capture_output=True,
                        text=True,
                        timeout=30,
                    )
                    self.assertEqual(3, blocked.returncode, blocked.stdout + blocked.stderr)
                    self.assertIn("需人工再并入", blocked.stdout + blocked.stderr)
                    self.assertTrue((tree / "references/variant/overview.md").exists())
                    taste_entry.write_text(
                        "---\nname: design-taste-frontend\ndescription: fixture taste\n---\n\n# Fixture taste\n",
                        encoding="utf-8",
                    )
                    shutil.rmtree(upstream / "variant")
                    check = subprocess.run(
                        ["bash", str(target / "scripts/sync-interfaces.sh"), "--check"],
                        cwd=fixture,
                        env=environment,
                        capture_output=True,
                        text=True,
                        timeout=30,
                    )
                    self.assertNotEqual(0, check.returncode)
                    self.assertTrue((tree / "references/variant/overview.md").exists())
                    sync = subprocess.run(
                        ["bash", str(target / "scripts/sync-interfaces.sh"), "--force", "--no-backup"],
                        cwd=fixture,
                        env=environment,
                        capture_output=True,
                        text=True,
                        timeout=30,
                    )
                    self.assertEqual(0, sync.returncode, sync.stdout + sync.stderr)
                    self.assertFalse((target / "skills/variant").exists())
                    self.assertFalse((tree / "references/variant/overview.md").exists())
                    self.assertTrue((tree / "references/variant/prototype/overview.md").exists())
                    shutil.rmtree(upstream / upstream_skill)
                    sync = subprocess.run(
                        ["bash", str(target / "scripts/sync-interfaces.sh"), "--force", "--no-backup"],
                        cwd=fixture,
                        env=environment,
                        capture_output=True,
                        text=True,
                        timeout=30,
                    )
                    self.assertEqual(0, sync.returncode, sync.stdout + sync.stderr)
                    self.assertFalse(
                        (tree / "references/accessibility").exists(), "a removed skill leaves no empty directory"
                    )
                    installed = {
                        str(path.relative_to(target / "skills")): path.read_bytes()
                        for path in (target / "skills").rglob("*")
                        if path.is_file()
                    }
                    (upstream / "better-colors/SKILL.md").write_text("Malformed upstream without frontmatter")
                    failed = subprocess.run(
                        ["bash", str(target / "scripts/sync-interfaces.sh"), "--force", "--no-backup"],
                        cwd=fixture,
                        env=environment,
                        capture_output=True,
                        text=True,
                        timeout=30,
                    )
                    self.assertEqual(2, failed.returncode)
                    after_failure = {
                        str(path.relative_to(target / "skills")): path.read_bytes()
                        for path in (target / "skills").rglob("*")
                        if path.is_file()
                    }
                    self.assertEqual(installed, after_failure)


def _frontmatter(path: Path) -> dict[str, object]:
    text = path.read_text(encoding="utf-8")
    match = re.match(r"\A---\n(.*?)\n---(?:\n|$)", text, re.S)
    assert match
    return yaml.safe_load(match.group(1))


if __name__ == "__main__":
    unittest.main()
