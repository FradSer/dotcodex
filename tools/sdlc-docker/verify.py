#!/usr/bin/env python3
"""Build and run an isolated, offline Docker acceptance image for both SDLC hosts."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def copy_tree(source: Path, target: Path, provenance: dict[str, str]) -> None:
    """Copy regular source files only, never host modules, caches or credentials."""
    for directory, folders, files in os.walk(source, followlinks=False):
        folders[:] = [
            name
            for name in folders
            if name not in {"node_modules", ".git", "__pycache__", ".pytest_cache", ".venv"}
            and not (Path(directory) / name).is_symlink()
        ]
        for name in files:
            path = Path(directory) / name
            if path.is_symlink() or name.endswith(".pyc"):
                continue
            relative = path.relative_to(source)
            destination = target / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, destination)
            provenance[str(destination.relative_to(target.parents[0]))] = hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pi-repo", type=Path, default=ROOT.parent / "pi-packages")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    pi = args.pi_repo.resolve(strict=True)
    required = (
        "packages/sdlc",
        "packages/kit",
        "tests/e2e/support",
        "package.json",
        "bun.lock",
        "bunfig.toml",
        "tsconfig.extensions.json",
        "LICENSE",
        "tests/native-run-start-no-network.cjs",
    )
    missing = [name for name in required if not (pi / name).exists()]
    if missing:
        raise SystemExit("pi repository is missing required paths: " + ", ".join(missing))
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    revisions = {}
    for label, repo, paths in [
        ("codex", ROOT, ["plugins/sdlc", "tools/sdlc-e2e.py", "tests/test_sdlc_playbook.py"]),
        ("pi", pi, ["packages/sdlc", "packages/kit", "bun.lock"]),
    ]:
        revisions[label] = {
            "head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip(),
            "status": subprocess.check_output(["git", "status", "--short", "--", *paths], cwd=repo, text=True),
        }
    (output / "source-state.json").write_text(json.dumps(revisions, indent=2) + "\n")
    with tempfile.TemporaryDirectory(prefix="sdlc-docker-build-") as folder:
        context = Path(folder)
        provenance = {}
        for name in ("Dockerfile", "run.py"):
            shutil.copyfile(Path(__file__).with_name(name), context / name)
        dot = context / "dotcodex"
        for name in ("plugins/sdlc", "tests"):
            # Only this plugin's tests and fixture are needed below.
            if name == "tests":
                continue
            copy_tree(ROOT / name, dot / name, provenance)
        for name in (
            "tests/test_sdlc_plugin.py",
            "tests/test_sdlc_lifecycle.py",
            "tests/test_sdlc_playbook.py",
            "tests/test_sdlc_native_harness.py",
            "tests/test_sdlc_properties.py",
            "tests/test_sdlc_mirror.py",
            "tests/fixtures/sdlc-models.json",
            "tools/sdlc-e2e.py",
        ):
            target = dot / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)
        workspace = context / "pi"
        for name in ("packages/sdlc", "packages/kit", "tests/e2e/support"):
            copy_tree(pi / name, workspace / name, provenance)
        for name in (
            "package.json",
            "bun.lock",
            "bunfig.toml",
            "tsconfig.extensions.json",
            "LICENSE",
            "tests/native-run-start-no-network.cjs",
        ):
            target = workspace / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(pi / name, target)
        sources = {
            str(path.relative_to(context)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(context.rglob("*"))
            if path.is_file()
        }
        (output / "source-hashes.json").write_text(json.dumps(sources, indent=2) + "\n")
        shutil.copyfile(context / "Dockerfile", output / "Dockerfile")
        tag = "sdlc-validation:" + hashlib.sha256(json.dumps(sources, sort_keys=True).encode()).hexdigest()[:12]
        print("Building " + tag, flush=True)
        with (output / "build.log").open("w") as log:
            build = subprocess.run(["docker", "build", "-t", tag, str(context)], stdout=log, stderr=subprocess.STDOUT)
        if build.returncode:
            print("Docker build failed; see " + str(output / "build.log"))
            return build.returncode
        image = json.loads(subprocess.check_output(["docker", "image", "inspect", tag], text=True))[0]
        (output / "image.json").write_text(
            json.dumps(
                {key: image.get(key) for key in ("Id", "RepoTags", "RepoDigests", "Architecture", "Os", "Created")},
                indent=2,
            )
            + "\n"
        )
        command = [
            "docker",
            "run",
            "--rm",
            "--network",
            "none",
            "--read-only",
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges",
            "--pids-limit",
            "512",
            "--memory",
            "4g",
            "--cpus",
            "4",
            "--user",
            f"{os.getuid()}:{os.getgid()}",
            "--tmpfs",
            "/tmp:rw,exec,size=1g,mode=1777",
            "--mount",
            f"type=bind,source={output},target=/evidence",
            tag,
        ]
        (output / "docker-command.json").write_text(json.dumps(command, indent=2) + "\n")
        result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        (output / "container.log").write_text(result.stdout)
        print(result.stdout, end="")
        print("Evidence: " + str(output))
        return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
