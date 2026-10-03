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
uv run --locked python -m unittest discover -s tests -p 'test_*.py'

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

echo "== Python syntax =="
uv run --locked python - <<'PY'
import ast
from pathlib import Path

for directory in ("plugins", "tools", "tests"):
    for path in Path(directory).rglob("*.py"):
        ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
PY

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

echo "== Mirrored skill shape =="
uv run --locked python tools/skill-sync/denest.py --tree plugins/lark/skills/lark --check
uv run --locked python tools/skill-sync/denest.py \
    --tree plugins/interfaces/skills \
    --ref-pack better-interface \
    --strip-prefix better- \
    --check

echo "== Whitespace =="
git diff --check

echo "All repository checks passed."
