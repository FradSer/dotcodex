#!/usr/bin/env bash

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." >/dev/null 2>&1 && pwd)"
PLUGIN_VALIDATOR="${CODEX_PLUGIN_VALIDATOR:-$HOME/.codex/skills/.system/plugin-creator/scripts/validate_plugin.py}"

cd "$REPO_ROOT"

echo "== Repository invariants =="
python3 -m unittest discover -s tests -p 'test_*.py'

echo "== Plugin manifests =="
if [[ -f "$PLUGIN_VALIDATOR" ]]; then
    for plugin in plugins/*; do
        [[ -d "$plugin/.codex-plugin" ]] || continue
        python3 "$PLUGIN_VALIDATOR" "$plugin"
    done
else
    echo "External Codex plugin validator not found; built-in manifest tests were used."
fi

echo "== Python syntax =="
python3 -m py_compile tools/skill-sync/*.py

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
python3 tools/skill-sync/denest.py --tree plugins/lark/skills/lark --check
python3 tools/skill-sync/denest.py \
    --tree plugins/interfaces/skills \
    --ref-pack better-interface \
    --strip-prefix better- \
    --check

echo "== Whitespace =="
git diff --check

echo "All repository checks passed."
