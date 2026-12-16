"""Build all upstream Interfaces workflows as subject-owned references."""

from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
from pathlib import Path

import taste
import yaml
from denest import RefPacker, normalize_markdown, strip_frontmatter


def upstream_repos(sync: dict, paths: dict[str, Path | None]) -> dict[str, Path | None]:
    """Map upstream repository names to the directories given on the command line."""
    return {
        sync["upstreams"]["jakub"]: paths.get("jakub"),
        sync["upstreams"]["emil"]: paths.get("emil"),
        sync["upstreams"]["taste"]: paths.get("taste"),
    }


def build_jakub(upstream: Path, target: Path, sync: dict) -> None:
    """Preserve complete workflow bodies/resources without extra entrypoints."""
    if not (upstream / "better-interface/SKILL.md").is_file():
        raise ValueError("missing upstream better-interface router")
    target.mkdir(parents=True, exist_ok=True)
    router = target / sync["router"]
    router.mkdir(exist_ok=True)
    for source in sorted(upstream.iterdir()):
        if not source.is_dir() or not (source / "SKILL.md").is_file():
            continue
        entry = (source / "SKILL.md").read_text()
        if not entry.startswith("---\n") or len(entry.split("---", 2)) != 3:
            raise ValueError(f"missing skill frontmatter: {source.name}")
        metadata = yaml.safe_load(entry.split("---", 2)[1])
        if not isinstance(metadata, dict) or metadata.get("name") != source.name:
            raise ValueError(f"invalid skill identity: {source.name}")
        if source.name == "better-interface":
            for resource in source.iterdir():
                if resource.name not in {"SKILL.md", "agents"}:
                    if resource.is_dir():
                        shutil.copytree(resource, router / resource.name)
                    else:
                        shutil.copyfile(resource, router / resource.name)
            (router / "upstream.md").write_text(
                normalize_markdown(strip_frontmatter((source / "SKILL.md").read_text()))
            )
            continue
        shutil.copytree(source, target / source.name, ignore=shutil.ignore_patterns("agents"))
    RefPacker(target, sync["router"], "better-").apply()
    relocate_jakub(target, sync)
    append_fragments(target, sync)
    license_file = upstream.parent / "LICENSE"
    if license_file.is_file():
        shutil.copyfile(license_file, router / "jakub-LICENSE.txt")


def relocate_jakub(target: Path, sync: dict) -> None:
    """Move a topic out of its upstream domain when another domain owns it."""
    router = target / sync["router"]
    relocate = sync["jakub"]["relocate"]
    moved: list[tuple[Path, Path]] = []
    for source, destination in sorted(relocate.items()):
        current = router / "references" / relocated_source(source)
        wanted = router / destination
        if current.is_file():
            wanted.parent.mkdir(parents=True, exist_ok=True)
            current.rename(wanted)
            moved.append((current, wanted))
    for path in sorted(router.rglob("*.md")):
        text = path.read_text(encoding="utf-8")
        updated = text
        for source, destination in sorted(relocate.items()):
            updated = updated.replace(f"references/{relocated_source(source)}", destination)
        for current, wanted in moved:
            link = os.path.relpath(current, path.parent).replace(os.sep, "/")
            if link in updated:
                updated = updated.replace(f"]({link}", f"]({os.path.relpath(wanted, path.parent).replace(os.sep, '/')}")
        if updated != text:
            path.write_text(updated, encoding="utf-8")
    repair_moved_links(moved)


def relocated_source(source: str) -> str:
    """Where an upstream pack file lands once the ``better-`` prefix is gone."""
    pack, name = source.split("/", 1)
    return f"{pack.removeprefix('better-')}/{Path(name).name}"


def repair_moved_links(moved: list[tuple[Path, Path]]) -> None:
    """Repoint a moved file's own links to the siblings it left behind."""
    for previous, current in moved:
        if not current.is_file():
            continue
        text = current.read_text(encoding="utf-8")

        def repoint(match: re.Match[str], current: Path = current, previous: Path = previous) -> str:
            target, _, fragment = match.group(1).partition("#")
            if not target or target.startswith(("http", "/", "#", "mailto:")):
                return match.group(0)
            if (current.parent / target).exists():
                return match.group(0)
            left_behind = previous.parent / target
            if not left_behind.exists():
                return match.group(0)
            relative = os.path.relpath(left_behind, current.parent).replace(os.sep, "/")
            return f"]({relative}{'#' + fragment if fragment else ''}"

        updated = re.sub(r"\]\(([^)\s]+)\)", repoint, text)
        if updated != text:
            current.write_text(updated, encoding="utf-8")


def append_fragments(target: Path, sync: dict) -> None:
    """Append locally authored principles to a derived reference.

    A fragment whose target no longer exists upstream is reported and skipped:
    the derived file is gone, so the addition has no home. The installed tree is
    the place that proves every declared fragment landed.
    """
    router = target / sync["router"]
    for relative, fragment in sync["appends"].items():
        source = taste.FRAGMENT_DIR / fragment
        if not source.is_file():
            raise ValueError(f"missing local fragment: {fragment}")
        destination = router / relative
        if not destination.is_file():
            print(f"warning: no upstream file for the {fragment} fragment ({relative})", file=sys.stderr)
            continue
        body = (
            destination.read_text(encoding="utf-8").rstrip()
            + "\n\n"
            + source.read_text(encoding="utf-8").strip()
            + "\n"
        )
        destination.write_text(normalize_markdown(body), encoding="utf-8")


def is_dropped(relative: str, dropped: list[str]) -> bool:
    """True when a declared drop covers this upstream path, file or tree."""
    return any(relative == entry or relative.startswith(f"{entry}/") for entry in dropped)


def emil_entry_files(target: Path, mapping: dict, router: str) -> dict[str, Path]:
    """Where each upstream skill folder's entry file lands in the candidate."""
    entries = {
        name: target / router / "references" / domain / name / "overview.md"
        for name, domain in mapping["workflows"].items()
    }
    for source, destination in mapping["singletons"].items():
        if source.endswith("/SKILL.md"):
            entries[source.removesuffix("/SKILL.md")] = target / router / destination
    return entries


def repoint_emil_links(body: str, current: Path, entries: dict[str, Path]) -> str:
    """Point a sibling link (``../<skill>/SKILL.md``) at the installed entry file.

    A workflow and the skill it links to can land in different domains, so the
    upstream relative path no longer resolves once both are installed.
    """

    def repoint(match: re.Match[str]) -> str:
        installed = entries.get(match.group(1))
        if installed is None:
            return match.group(0)
        return os.path.relpath(installed, current.parent).replace(os.sep, "/")

    return re.sub(r"\.\./([A-Za-z0-9_-]+)/SKILL\.md", repoint, body)


def distribute_emil(upstream: Path, target: Path, sync: dict) -> None:
    """Place every retained design engineering workflow in the domain that owns it."""
    mapping = sync["emil"]
    dropped = mapping.get("dropped", [])
    entry_files = emil_entry_files(target, mapping, sync["router"])
    entries = sorted(source for source in upstream.iterdir() if source.is_dir() and (source / "SKILL.md").is_file())
    for source in entries:
        if source.name in mapping["workflows"] or is_dropped(source.name, dropped):
            continue
        if not any(relative.startswith(f"{source.name}/") for relative in mapping["singletons"]):
            raise ValueError(f"unmapped design engineering workflow: {source.name}")
    for path in sorted(upstream.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(upstream).as_posix()
        if relative in mapping["singletons"] or Path(relative).parts[0] in mapping["workflows"]:
            continue
        if is_dropped(relative, dropped):
            continue
        raise ValueError(f"unmapped design engineering file: {relative}")
    for name, domain in sorted(mapping["workflows"].items()):
        source = upstream / name
        if not source.is_dir():
            continue
        if not (source / "SKILL.md").is_file():
            raise ValueError(f"missing design engineering workflow entry: {name}")
        destination = target / sync["router"] / "references" / domain / name
        shutil.copytree(source, destination, ignore=shutil.ignore_patterns("agents"))
        for entry in dropped:
            if entry.startswith(f"{name}/"):
                discarded = destination / entry.removeprefix(f"{name}/")
                if discarded.is_dir():
                    shutil.rmtree(discarded)
                elif discarded.exists():
                    discarded.unlink()
        (destination / "SKILL.md").rename(destination / "overview.md")
        for file in destination.rglob("*.md"):
            body = strip_frontmatter(file.read_text()) if file.name == "overview.md" else file.read_text()
            body = repoint_emil_links(body, file, entry_files)
            # The moved workflow's entry file is now overview.md, so prose and
            # links about the entry file name it that way; a test bounds this.
            body = body.replace("SKILL.md", "overview.md")
            file.write_text(normalize_markdown(body))
    renames = {
        Path(source).name: Path(destination).name
        for source, destination in mapping["singletons"].items()
        if Path(source).name != Path(destination).name
    }
    for source_relative, destination_relative in sorted(mapping["singletons"].items()):
        path = taste.resolve_upstream(upstream, source_relative)
        if path is None:
            continue
        destination = target / sync["router"] / destination_relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        body = strip_frontmatter(path.read_text()) if path.suffix == ".md" else path.read_text()
        if path.suffix == ".md":
            body = repoint_emil_links(body, destination, entry_files)
            for previous, current in sorted(renames.items()):
                body = body.replace(f"]({previous}", f"]({current}")
        destination.write_text(normalize_markdown(body), encoding="utf-8")
    license_file = upstream.parent / "LICENSE"
    if license_file.is_file():
        shutil.copyfile(license_file, target / sync["router"] / mapping["license"])


def build(upstream: Path, target: Path, *, emil: Path | None = None, design_taste: Path | None = None) -> None:
    """Build one complete candidate tree from every upstream."""
    sync = taste.load_sync()
    build_jakub(upstream, target, sync)
    if emil is not None:
        distribute_emil(emil, target, sync)
    if design_taste is not None:
        taste.build(design_taste, target / sync["router"], sync)
    drop_owned(target, sync)


def drop_owned(target: Path, sync: dict) -> None:
    """Keep locally owned files out of the candidate so a sync cannot replace them.

    An owned path also exists upstream: a hand-merged topic file keeps its
    upstream file name, and the router keeps its own entry. The candidate must
    not carry either, or the install step would overwrite the local version.
    """
    for entry in sync["owned"]:
        path = target / entry
        if path.is_dir():
            shutil.rmtree(path)
        elif path.exists():
            path.unlink()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("upstream", nargs="?", type=Path, help="jakubkrehel/skills checkout (skills/)")
    parser.add_argument("target", nargs="?", type=Path, help="candidate skills tree")
    parser.add_argument("--emil", type=Path, help="emilkowalski/skills checkout (skills/)")
    parser.add_argument("--taste", dest="design_taste", type=Path, help="design taste skill folder")
    parser.add_argument("--jakub", type=Path, help="jakubkrehel/skills checkout for a drift check")
    parser.add_argument("--owned", action="store_true", help="print the paths a sync must never overwrite")
    parser.add_argument("--drift", action="store_true", help="report upstream drift behind locally merged files")
    parser.add_argument("--record", action="store_true", help="record current upstream digests (sync only)")
    arguments = parser.parse_args()

    sync = taste.load_sync()
    if arguments.owned:
        for path in sync["owned"]:
            print(path)
        return 0
    if arguments.drift:
        upstreams = upstream_repos(
            sync, {"jakub": arguments.jakub, "emil": arguments.emil, "taste": arguments.design_taste}
        )
        problems = taste.curated_drift(sync, upstreams)
        for problem in problems:
            print(problem)
        if problems:
            print(f"FAILED: {len(problems)} curated upstream inputs need review", file=sys.stderr)
            return 1
        if arguments.record and taste.record_digests(sync, upstreams):
            taste.write_sync(sync)
            print("recorded upstream digests for the curated files")
        print("OK: no curated upstream drift")
        return 0
    if arguments.upstream is None or arguments.target is None:
        parser.error("upstream and target are required to build")
    build(arguments.upstream, arguments.target, emil=arguments.emil, design_taste=arguments.design_taste)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
