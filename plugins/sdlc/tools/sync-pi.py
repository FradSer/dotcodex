#!/usr/bin/env python3
"""Copy SDLC-owned portable assets into a specified Pi package checkout."""

from __future__ import annotations

import argparse
from pathlib import Path


def transform(text: str) -> str:
    """Rename the template folder for the Pi package, in either quote style."""
    for old, new in (("/ 'assets'", "/ 'templates'"), ('/ "assets"', '/ "templates"'), ("../assets/", "../templates/")):
        text = text.replace(old, new)
    return text


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    source = Path(__file__).resolve().parents[1] / "skills/sdlc"
    target = args.package.resolve(strict=True)
    mapping = {}
    for folder, destination in [("scripts", "scripts"), ("assets", "templates"), ("references", "references")]:
        for path in (source / folder).iterdir():
            if path.is_file():
                text = transform(path.read_text())
                mapping[target / destination / path.name] = text
    for path, text in mapping.items():
        if args.check:
            if not path.exists() or path.read_text() != text:
                raise SystemExit("SDLC mirror differs: " + str(path))
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
    print("SDLC portable assets match." if args.check else "SDLC portable assets updated.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
