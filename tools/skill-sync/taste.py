"""Build the design taste upstream as subject-owned references.

The design kit, its nested guides and the standalone copy skill become domain
references named after their subject, and its runtime tooling moves to the
skill root. Every upstream file is claimed as derived, copied, consumed or
dropped, so an unmapped upstream file fails the build instead of disappearing.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
from pathlib import Path

import yaml
from denest import normalize_markdown, strip_frontmatter

SYNC_PATH = Path(__file__).with_name("interfaces-sync.json")
FRAGMENT_DIR = Path(__file__).with_name("interfaces-fragments")
TEXT_SUFFIXES = {".md", ".mjs", ".js", ".css", ".html", ".json"}


def load_sync() -> dict:
    return json.loads(SYNC_PATH.read_text(encoding="utf-8"))


def write_sync(sync: dict) -> None:
    SYNC_PATH.write_text(json.dumps(sync, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def resolve_upstream(upstream: Path, relative: str) -> Path | None:
    """Resolve an upstream file, allowing a repo-root file beside ``skills/``."""
    for candidate in (upstream / relative, upstream.parent / relative):
        if candidate.is_file():
            return candidate
    return None


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Mapping:
    """Declared ownership of every upstream file."""

    def __init__(self, sync: dict):
        self.data = sync["taste"]
        self.license = self.data["license"]
        self.rewrites = [
            (re.compile(rule["pattern"]), rule["replacement"], rule["pattern"]) for rule in sync["rewrites"]
        ]
        # The installation map also drives references in text and runtime paths.
        self.paths = {item["source"]: item["target"] for item in self.data["derived"]}
        self.guides = {
            f"subskills/{name}": f"references/{domain}/{name}"
            for domain, names in self.data["guides"].items()
            for name in names
        }
        self.paths.update({f"{src}/SKILL.md": f"{dst}/overview.md" for src, dst in self.guides.items()})
        self.paths.update(self.guides)
        self.paths["subskills/<name>/SKILL.md"] = "references/imagery/<name>/overview.md"
        self.paths["SKILL.md"] = self.paths["references/kit.md"]
        # Bare filenames are shorthand in kit prose. Preserve project copy.md,
        # quoted JS filenames, and relative links to a guide's own drawing.md.
        self.paths.update(
            {
                Path(item["source"]).name: item["target"]
                for item in self.data["derived"]
                if Path(item["source"]).name != "copy.md"
            }
        )
        paths = "|".join(re.escape(name) for name in self.paths if "/" in name)
        bare = "|".join(re.escape(name) for name in self.paths if "/" not in name)
        self.mentions = re.compile(rf"""(?<![\w.-])(?:{paths}|(?<![/'"])(?<!\]\()(?:{bare}))(?![\w-])""")
        self.explicit_paths = re.compile(rf"(?<![\w.-])(?:{paths})(?![\w-])")
        self.required = {rule["pattern"] for rule in sync["rewrites"] if rule.get("required")}
        self.matched = {pattern: 0 for pattern in self.required}
        self.brand = [(re.compile(rule["pattern"]), rule["replacement"]) for rule in self.data["brand"]]
        self.note = sync["taste_notes"]["skill_folder"]
        self.router = sync["router"]
        self.derived = list(self.data["derived"])
        self.copied = list(self.data["copied"])
        self.copied.extend({"source": src, "target": dst} for src, dst in self.guides.items())
        self.consumed = list(self.data["consumed"])
        self.dropped = list(self.data["dropped"])
        self.claimed: set[str] = set(self.consumed) | {entry["source"] for entry in self.derived}
        trees: set[str] = set()
        for entry in self.copied:
            self.claimed.add(entry["source"])
            trees.add(f"{entry['source']}/")
        for source in self.dropped:
            self.claimed.add(source)
            trees.add(f"{source}/")
        self.claimed_trees = trees
        self.claimed |= trees

    @property
    def targets(self) -> list[str]:
        """Installed paths this mapping generates."""
        generated = [entry["target"] for entry in self.derived]
        generated += [entry["target"] for entry in self.copied]
        return generated

    def claims(self, relative: str) -> bool:
        """True when a copied or dropped tree, or a declared file, covers this path."""
        if relative in self.claimed:
            return True
        return any(relative.startswith(tree) for tree in self.claimed_trees)

    def claim(self, upstream: Path) -> None:
        """Fail when an upstream file belongs to no declared ownership kind."""
        unclaimed = []
        for path in sorted(upstream.rglob("*")):
            if not path.is_file():
                continue
            relative = path.relative_to(upstream).as_posix()
            if not self.claims(relative):
                unclaimed.append(relative)
        if unclaimed:
            raise ValueError("unclaimed design taste upstream files: " + ", ".join(unclaimed))

    def validate_targets(self, owned: list[str]) -> None:
        for target in self.targets:
            absolute = f"{self.router}/{target}"
            for path in owned:
                if absolute == path or absolute.startswith(f"{path}/"):
                    raise ValueError(f"design taste transform would overwrite an owned path: {target}")

    def apply_rewrites(self, text: str, original: str, *, literal: bool = False) -> str:
        for pattern, replacement in self.brand:
            text = pattern.sub(replacement, text)
        pattern = self.explicit_paths if literal else self.mentions
        text = pattern.sub(lambda m: self.paths[m[0]], text)
        for pattern, replacement, source in self.rewrites:
            text = pattern.sub(replacement, text)
            if source in self.matched:
                self.matched[source] += len(pattern.findall(original))
        return text

    def render(self, text: str) -> str:
        """Strip frontmatter, rewrite subject references, define the skill folder."""
        body = strip_frontmatter(text)
        original = body
        body = self.apply_rewrites(body, original)
        if "<skill>" in body:
            heading = re.search(r"(?m)^# .*\n", body)
            if heading is None:
                raise ValueError("design taste reference uses <skill> without a title")
            body = body[: heading.end()] + f"\n{self.note}\n" + body[heading.end() :]
        return normalize_markdown(body)

    def verify_required(self) -> None:
        """A declared-required rewrite must have matched, or upstream moved the text."""
        unmatched = sorted(pattern for pattern, count in self.matched.items() if count == 0)
        if unmatched:
            raise ValueError("required rewrite no longer matches upstream text: " + " | ".join(unmatched))

    def relocate(self, body: str, source: str, target: str) -> str:
        """Preserve relative resources and the paths assembled by the Node tools."""
        if source.startswith(("references/", "subskills/")):
            depth = len(Path(source).parent.parts)
            prefix = "../" * len(Path(target).parent.parts)
            for folder in ("assets/", "scripts/", "tools/"):
                body = body.replace("../" * depth + folder, prefix + folder)
        if source.startswith("references/"):
            # Copy notes and voice cards are edited in the project. Other
            # backticked mentions in kit prose refer to the writing guide.
            body = re.sub(
                r"(?<=copy notes \()`copy\.md`|(?<=voice card \()`copy\.md`|`copy\.md`(?= or the waivers)",
                "`.design-engineering/copy.md`",
                body,
            )
            body = body.replace("`copy.md`", "`references/copy.md`")
            if "](layouts.md)" in body:
                layouts = self.paths["references/layouts.md"]
                link = os.path.relpath(layouts, Path(target).parent)
                body = body.replace("](layouts.md)", f"]({link})")
        if source == "references/kit.md":
            body = body.replace("[SKILL.md](../SKILL.md)", "[page build](overview.md)")
            body = body.replace("`<skill>` is the folder containing SKILL.md, one level above this guide. ", "")
        if source == "scripts/lib/style-catalogue.mjs":
            body = body.replace(
                "'subskills/' + r.family + '/SKILL.md'", "'references/page-build/styles/' + r.family + '/overview.md'"
            )
        if source == "scripts/start.mjs":
            body = body.replace("'/subskills/' + name + '/SKILL.md'", "'/references/imagery/' + name + '/overview.md'")
        if source == "scripts/studied-import.mjs":
            body = body.replace(
                "readdirSync(path.join(SKILL, 'references'))",
                "readdirSync(path.join(SKILL, 'references'), {recursive: true})",
            )
        if source == "scripts/blocks-index.mjs":
            # Keep expanded domain paths out of recipe keywords and truncated descriptions.
            body = body.replace(
                "const body = m[2];",
                r"const body = m[2].replace(/references\/[\w-]+\/(?:page-)?([\w-]+\.md)/g, '$1');",
            )
        if source in {"scripts/section-index.mjs", "scripts/blocks-index.mjs"}:
            # The gallery parsers read Markdown links in the relocated layouts guide.
            body = body.replace(r"\.\.\/assets\/own", r"\.\.\/\.\.\/assets\/own")
        if source in {"scripts/section-index.mjs", "scripts/inspect.mjs"}:
            body = re.sub(r"'references',\s*'([\w.-]+)'", r"'references/\1'", body)
        return body

    def install(self, path: Path, upstream: Path, destination: Path, target: Path) -> None:
        source = path.relative_to(upstream).as_posix()
        relative = destination.relative_to(target).as_posix()
        destination.parent.mkdir(parents=True, exist_ok=True)
        if path.suffix not in TEXT_SUFFIXES:
            shutil.copyfile(path, destination)
            return
        body = self.relocate(path.read_text(encoding="utf-8"), source, relative)
        if path.suffix == ".md" and source.startswith(("references/", "subskills/")):
            body = self.render(body)
        else:
            body = self.apply_rewrites(body, body, literal=path.suffix == ".json")
            if path.suffix == ".html":
                body = re.sub(r"[ \t]+$", "", body, flags=re.MULTILINE)
            body = body.removesuffix("\n") if body.endswith("\n\n") else body
        destination.write_text(body, encoding="utf-8")


def load_mapping(sync: dict | None = None) -> Mapping:
    """The declared ownership contract, loaded once for inspection."""
    return Mapping(sync if sync is not None else load_sync())


def skill_body(entry: Path, expected: str) -> str:
    if not entry.is_file():
        raise ValueError(f"missing upstream skill: {expected}")
    text = entry.read_text(encoding="utf-8")
    body = strip_frontmatter(text)
    if body == text:
        raise ValueError(f"missing frontmatter: {expected}")
    metadata = yaml.safe_load(text.split("\n---\n", 1)[0])
    if not isinstance(metadata, dict) or metadata.get("name") != expected:
        raise ValueError(f"invalid skill identity: {expected}")
    return body.strip()


def build(upstream: Path, target: Path, sync: dict) -> None:
    """Derive every design taste reference and runtime resource into target."""
    mapping = load_mapping(sync)
    skill_body(upstream / "SKILL.md", "design-taste-frontend")
    # Upstream publishes its writing guide twice. A future divergence needs
    # an explicit destination instead of silently losing one of the bodies.
    copy = upstream.parent / "taste-copywriting"
    writing = skill_body(copy / "SKILL.md", "taste-copywriting")
    if writing != (upstream / "references/writing.md").read_text(encoding="utf-8").strip():
        raise ValueError("taste-copywriting differs from references/writing.md")
    extra = [
        str(p.relative_to(upstream.parent))
        for p in upstream.parent.rglob("*")
        if p.is_file() and upstream not in p.parents and p != copy / "SKILL.md"
    ]
    if extra:
        raise ValueError("unclaimed design taste skills: " + ", ".join(extra))
    mapping.claim(upstream)
    mapping.validate_targets(sync["owned"])

    for item in mapping.derived:
        source = upstream / item["source"]
        if not source.is_file():
            continue
        destination = target / item["target"]
        mapping.install(source, upstream, destination, target)

    for item in mapping.copied:
        source = upstream / item["source"]
        if not source.is_dir():
            continue
        if item["source"] in mapping.guides:
            prefix = "taste-style-" if item["target"].startswith("references/page-build/") else "taste-"
            skill_body(source / "SKILL.md", prefix + source.name)
        for path in sorted(source.rglob("*")):
            if not path.is_file():
                continue
            destination = target / item["target"] / path.relative_to(source)
            if path.name == "SKILL.md":
                if path != source / "SKILL.md" or item["source"] not in mapping.guides:
                    raise ValueError(f"unexpected nested skill: {path}")
                destination = destination.with_name("overview.md")
            mapping.install(path, upstream, destination, target)

    # A release can carry stale scene rows. Match scenes-index.mjs using the
    # installed source metadata and keep the upstream timestamp reproducible.
    index = target / "assets/scenes/index.json"
    if index.is_file():
        catalogue = json.loads(index.read_text(encoding="utf-8"))
        scenes = [json.loads(path.read_text(encoding="utf-8")) for path in sorted(index.parent.glob("*/meta.json"))]
        if catalogue["scenes"] != scenes:
            catalogue["scenes"] = scenes
            index.write_text(json.dumps(catalogue, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    mapping.verify_required()

    license_file = resolve_upstream(upstream, "../LICENSE")
    if license_file is not None:
        shutil.copyfile(license_file, target / mapping.license)


def curated_drift(sync: dict, upstreams: dict[str, Path | None]) -> list[str]:
    """Report every curated file whose recorded upstream input is not current."""
    problems: list[str] = []
    for installed, sources in sync["curated"].items():
        for source in sources:
            upstream = upstreams.get(source["repo"])
            if upstream is None:
                problems.append(f"curated {installed}: no upstream given for {source['repo']}")
                continue
            path = resolve_upstream(upstream, source["path"])
            if path is None:
                problems.append(f"curated {installed}: upstream input is missing: {source['repo']}/{source['path']}")
                continue
            current = digest(path)
            if not source["sha256"]:
                problems.append(f"curated {installed}: no recorded digest for {source['repo']}/{source['path']}")
            elif source["sha256"] != current:
                problems.append(
                    f"curated {installed}: upstream changed: {source['repo']}/{source['path']} needs a hand merge"
                )
    return problems


def record_digests(sync: dict, upstreams: dict[str, Path | None]) -> bool:
    """Record the current upstream digests. Returns whether anything changed.

    Writing the contract stays with the caller, so a check can record in memory
    without touching the repository.
    """
    changed = False
    for sources in sync["curated"].values():
        for source in sources:
            upstream = upstreams.get(source["repo"])
            if upstream is None:
                continue
            path = resolve_upstream(upstream, source["path"])
            if path is None:
                continue
            current = digest(path)
            if source["sha256"] != current:
                source["sha256"] = current
                changed = True
    return changed
