"""Validate the local marketplace and independently installable Codex skills."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

import yaml


class UniqueKeyLoader(yaml.SafeLoader):
    """Reject ambiguous configuration instead of silently keeping the last value."""


def _unique_mapping(loader: UniqueKeyLoader, node: yaml.MappingNode) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node)
        if not isinstance(key, str) or key in result:
            raise ValueError(f"duplicate or non-string YAML key: {key!r}")
        result[key] = loader.construct_object(value_node)
    return result


UniqueKeyLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _unique_mapping)


def load_yaml(text: str) -> dict[str, Any]:
    """Load skill YAML with duplicate-key checks and a mapping at the root."""
    try:
        value = yaml.load(text, Loader=UniqueKeyLoader)
    except yaml.YAMLError as error:
        raise ValueError(f"invalid YAML: {error}") from error
    if not isinstance(value, dict):
        raise ValueError("YAML must contain a mapping")
    return value


def load_json(text: str) -> dict[str, Any]:
    """Load a manifest without allowing duplicate identity or policy fields."""

    def mapping(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate JSON key: {key}")
            result[key] = value
        return result

    value = json.loads(text, object_pairs_hook=mapping)
    if not isinstance(value, dict):
        raise ValueError("JSON must contain an object")
    return value


def resolve_resource(root: Path, value: str) -> Path:
    """Resolve a manifest resource using Codex's plugin-relative path contract."""
    if not isinstance(value, str) or not value.startswith("./"):
        raise ValueError(f"resource path must start with ./: {value!r}")
    relative = Path(value)
    if ".." in relative.parts:
        raise ValueError(f"resource path contains ..: {value!r}")
    target = root / relative
    if not target.exists() or not target.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"missing or escaping resource: {value!r}")
    return target


def _required_text(mapping: dict[str, Any], key: str) -> str:
    value = mapping.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{key} must be nonempty text")
    return value


def _check_links(path: Path, plugin: Path, *, documents_only: bool = False) -> None:
    # Examples inside fenced code are illustrative, not package dependencies.
    text = re.sub(r"^(```|~~~).*?^\1[^\n]*$", "", path.read_text(), flags=re.M | re.S)
    for target in re.findall(r"\]\(([^)\s]+)(?:\s+[^)]*)?\)", text):
        parsed = urlsplit(target.strip("<>"))
        if parsed.scheme or not parsed.path:
            continue
        if documents_only and not parsed.path.endswith(".md"):
            continue
        resource = path.parent / unquote(parsed.path)
        if not resource.exists() or not resource.resolve().is_relative_to(plugin.resolve()):
            raise ValueError(f"broken or escaping skill reference: {target}")


def _check_skill(skill: Path, plugin: Path) -> None:
    content = skill.read_text(encoding="utf-8")
    frontmatter = re.match(r"\A---\n(.*?)\n---(?:\n|$)", content, re.S)
    if not frontmatter:
        raise ValueError("SKILL.md requires YAML frontmatter")
    data = load_yaml(frontmatter.group(1))
    if not data.keys() <= {"name", "description", "license", "metadata", "allowed-tools"}:
        raise ValueError("unsupported SKILL.md frontmatter fields")
    name = _required_text(data, "name")
    if name != skill.parent.name or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
        raise ValueError("skill name must match its directory in kebab-case")
    if len(_required_text(data, "description")) > 1024:
        raise ValueError("skill description exceeds 1024 characters")
    sidecar = load_yaml((skill.parent / "agents/openai.yaml").read_text(encoding="utf-8"))
    interface = sidecar.get("interface")
    if not isinstance(interface, dict):
        raise ValueError("Codex metadata requires an interface")
    _required_text(interface, "display_name")
    if len(_required_text(interface, "short_description")) > 64:
        raise ValueError("short_description exceeds 64 characters")
    prompt = _required_text(interface, "default_prompt")
    if not prompt.startswith(f"${plugin.name}:{name} "):
        raise ValueError("default_prompt must invoke the installed namespaced skill")
    policy = sidecar.get("policy")
    implicit = policy.get("allow_implicit_invocation") if isinstance(policy, dict) else None
    if type(implicit) is not bool:
        raise ValueError("allow_implicit_invocation must be an explicit boolean")
    if implicit != (name in {"design-engineering", "sdlc"} or (plugin.name, name) == ("heuristic", "evolve")):
        raise ValueError("unexpected implicit invocation policy for this workflow")
    _check_links(skill, plugin)


def validate_repository(root: Path) -> list[str]:
    """Return all packaging failures, with plugin or skill locations for repair."""
    errors: list[str] = []
    try:
        marketplace = load_json((root / ".agents/plugins/marketplace.json").read_text())
    except (ValueError, OSError) as error:
        return [f"marketplace: {error}"]
    entries = marketplace.get("plugins", [])
    if not isinstance(entries, list) or not all(
        isinstance(entry, dict) and isinstance(entry.get("name"), str) for entry in entries
    ):
        return ["marketplace plugins must be an array of named objects"]
    names = [entry["name"] for entry in entries]
    plugins = {path.name: path for path in (root / "plugins").iterdir() if path.is_dir()}
    if len(names) != len(set(names)) or set(names) != set(plugins):
        errors.append("marketplace must list every plugin exactly once")
    prerelease = r"(?:0|[1-9]\d*|\d*[A-Za-z-][0-9A-Za-z-]*)"
    semver = rf"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)(?:-{prerelease}(?:\.{prerelease})*)?(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
    for entry in entries:
        name = entry["name"]
        plugin = plugins.get(name)
        if plugin is None:
            continue
        try:
            source = entry.get("source", {})
            if not isinstance(source, dict) or source.get("source") != "local":
                raise ValueError("source must be a local plugin path")
            try:
                source_path = resolve_resource(root, source.get("path"))
            except ValueError as error:
                raise ValueError(f"source path: {error}") from error
            if source_path.resolve() != plugin.resolve():
                raise ValueError("source path must match the plugin directory")
            manifest = load_json((plugin / ".codex-plugin/plugin.json").read_text())
            policy = entry.get("policy", {})
            if not isinstance(policy, dict):
                raise ValueError("marketplace policy must be an object")
            if policy.get("installation") not in {"AVAILABLE", "INSTALLED_BY_DEFAULT", "NOT_AVAILABLE"}:
                raise ValueError("invalid marketplace installation policy")
            if policy.get("authentication") not in {"ON_USE", "ON_INSTALL"}:
                raise ValueError("invalid marketplace authentication policy")
            if manifest.get("name") != name or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
                raise ValueError("plugin name must match its directory in kebab-case")
            if not re.fullmatch(semver, _required_text(manifest, "version")):
                raise ValueError("plugin version must use semantic versioning")
            _required_text(manifest, "description")
            _required_text(manifest["author"], "name")
            interface = manifest["interface"]
            for key in ("displayName", "shortDescription", "longDescription", "developerName", "category"):
                _required_text(interface, key)
            if interface["category"] != entry.get("category"):
                raise ValueError("marketplace category must match the manifest")
            prompts = interface.get("defaultPrompt")
            if (
                not isinstance(prompts, list)
                or not 1 <= len(prompts) <= 3
                or any(not isinstance(p, str) or not p.strip() for p in prompts)
            ):
                raise ValueError("defaultPrompt requires one to three nonempty prompts")
            skills = resolve_resource(plugin, manifest["skills"])
            if not skills.is_dir() or not list(skills.rglob("SKILL.md")):
                raise ValueError("skills must point to a nonempty skill directory")
            for key in ("apps", "mcpServers", "hooks"):
                if isinstance(manifest.get(key), str):
                    resolve_resource(plugin, manifest[key])
            for path in plugin.rglob("*"):
                if path.is_symlink():
                    raise ValueError(f"Codex omits symbolic links from installed packages: {path.relative_to(plugin)}")
            for skill in skills.rglob("SKILL.md"):
                try:
                    _check_skill(skill, plugin)
                except (ValueError, OSError, KeyError, TypeError) as error:
                    errors.append(f"{skill.relative_to(root)}: {error}")
            for document in plugin.rglob("*.md"):
                try:
                    _check_links(document, plugin, documents_only=True)
                except (ValueError, OSError) as error:
                    errors.append(f"{document.relative_to(root)}: {error}")
        except (ValueError, OSError, KeyError, TypeError) as error:
            errors.append(f"plugins/{name}: {error}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    errors = validate_repository(args.root)
    for error in errors:
        print(error)
    if not errors:
        print("All plugin manifests, skill metadata and package references are valid.")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
