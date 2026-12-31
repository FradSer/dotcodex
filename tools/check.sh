#!/usr/bin/env bash

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." >/dev/null 2>&1 && pwd)"
PLUGIN_VALIDATOR="${CODEX_PLUGIN_VALIDATOR:-$HOME/.codex/skills/.system/plugin-creator/scripts/validate_plugin.py}"

cd "$REPO_ROOT"

if ! command -v uv >/dev/null 2>&1; then
    echo "uv is required; see README.md for the validation setup." >&2
    exit 1
fi

echo "== Repository invariants =="
uv run --locked python - <<'PY'
import os
import unittest

ci = os.environ.get("CI") == "true"
suite = unittest.defaultTestLoader.discover("tests", pattern="test_*.py")
result = unittest.TextTestRunner(verbosity=2 if ci else 1).run(suite)
if ci and result.skipped:
    raise SystemExit(f"CI requires every test to run. Skipped {len(result.skipped)}.")
if not result.testsRun or not result.wasSuccessful():
    raise SystemExit(1)
PY

echo "== Plugin manifests =="
uv run --locked python tools/validate_plugins.py
if [[ -f "$PLUGIN_VALIDATOR" ]]; then
    for plugin in plugins/*; do
        [[ -d "$plugin/.codex-plugin" ]] || continue
        uv run --locked python "$PLUGIN_VALIDATOR" "$plugin"
    done
else
    echo "External Codex plugin validator not found; built-in manifest tests were used."
fi

echo "== Python lint and format =="
uv run --locked ruff check .
uv run --locked ruff format --check .

echo "== Shell syntax =="
while IFS= read -r -d '' script; do
    bash -n "$script"
done < <(find plugins tools -type f -name '*.sh' -print0)

if command -v shellcheck >/dev/null 2>&1; then
    echo "== ShellCheck =="
    while IFS= read -r -d '' script; do
        shellcheck "$script"
    done < <(find plugins tools -type f -name '*.sh' -print0)
fi

echo "== Interfaces mirror =="
uv run --locked python tools/skill-sync/denest.py --tree plugins/interfaces/skills --ref-pack design-engineering --strip-prefix better- --check

echo "== Whitespace =="
git diff --check

echo "All repository checks passed."
