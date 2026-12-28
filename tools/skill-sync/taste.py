"""Build the design taste upstream as subject-owned references.

The upstream ships one skill folder. Its reference workflows become domain
references named after their subject, and its runtime tooling moves to the
skill root. Every upstream file is claimed as derived, copied, consumed or
dropped, so an unmapped upstream file fails the build instead of disappearing.
"""

from __future__ import annotations

import hashlib
import json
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
        # One table drives both the path form and the bare name, so a relocated
        # reference is rewritten wherever it appears: prose, scripts or assets.
        # The path form also matches behind a relative prefix ("../../references/x.md"),
        # which keeps a link that walks up to the skill root pointing at the installed file.
        names = [
            (re.compile(rf"(?<![\w.-]){re.escape(source)}"), target)
            for source, target in sync["reference_rewrites"].items()
            if "/" in source
        ]
        bare = [
            (re.compile(rf"(?<![\w/.-]){re.escape(source.rsplit('/', 1)[-1])}"), target)
            for source, target in sync["reference_rewrites"].items()
        ]
        self.reference_rewrites = names + [rule for rule in bare if rule not in names]
        self.required = {rule["pattern"] for rule in sync["rewrites"] if rule.get("required")}
        self.matched = {pattern: 0 for pattern in self.required}
        self.brand = [(re.compile(rule["pattern"]), rule["replacement"]) for rule in self.data["brand"]]
        self.note = sync["taste_notes"]["skill_folder"]
        self.router = sync["router"]
        self.derived = list(self.data["derived"])
        self.copied = list(self.data["copied"])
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

    def apply_rewrites(self, text: str, original: str) -> str:
        for pattern, replacement in self.brand:
            text = pattern.sub(replacement, text)
        for pattern, replacement in self.reference_rewrites:
            text = pattern.sub(replacement, text)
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

    def copy_asset(self, source: Path, destination: Path) -> None:
        if source.suffix in TEXT_SUFFIXES:
            body = source.read_text(encoding="utf-8")
            destination.write_text(self.apply_rewrites(body, body), encoding="utf-8")
        else:
            shutil.copyfile(source, destination)


def load_mapping(sync: dict | None = None) -> Mapping:
    """The declared ownership contract, loaded once for inspection."""
    return Mapping(sync if sync is not None else load_sync())


def build(upstream: Path, target: Path, sync: dict) -> None:
    """Derive every design taste reference and runtime resource into target."""
    mapping = load_mapping(sync)
    entry = upstream / "SKILL.md"
    if not entry.is_file():
        raise ValueError("missing upstream design taste skill")
    text = entry.read_text(encoding="utf-8")
    if not text.startswith("---\n") or len(text.split("---", 2)) != 3:
        raise ValueError("missing design taste frontmatter")
    metadata = yaml.safe_load(text.split("---", 2)[1])
    if not isinstance(metadata, dict) or metadata.get("name") != "design-taste-frontend":
        raise ValueError("invalid design taste skill identity")
    mapping.claim(upstream)
    mapping.validate_targets(sync["owned"])

    for item in mapping.derived:
        source = upstream / item["source"]
        if not source.is_file():
            continue
        destination = target / item["target"]
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(mapping.render(source.read_text(encoding="utf-8")), encoding="utf-8")

    for item in mapping.copied:
        source = upstream / item["source"]
        if not source.is_dir():
            continue
        for path in sorted(source.rglob("*")):
            if not path.is_file():
                continue
            destination = target / item["target"] / path.relative_to(source)
            destination.parent.mkdir(parents=True, exist_ok=True)
            mapping.copy_asset(path, destination)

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
