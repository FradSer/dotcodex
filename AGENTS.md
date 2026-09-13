# Repository guidance

## Layout

- `.agents/plugins/marketplace.json` is the ordered local marketplace catalog.
- `plugins/<name>/.codex-plugin/plugin.json` is the authoritative manifest for each plugin.
- `plugins/<name>/skills/` contains discoverable skills and their references.
- `tools/skill-sync/` contains shared transformations for mirrored upstream skills.
- `tests/features/` describes repository behavior; `tests/` enforces repository invariants.

## Commands

- Run all local checks with `bash tools/check.sh`.
- Check upstream drift with `bash plugins/lark/scripts/sync-lark.sh --check` or `bash plugins/interfaces/scripts/sync-interfaces.sh --check`; these commands require network access.
- Update a mirror only through its documented script and review the full generated diff.

## Invariants

- Plugin folder, manifest name, and marketplace entry name must match.
- Shared references must resolve inside the repository; do not commit broken or external symbolic links.
- Only router skills remain discoverable in transformed mirrored trees.
- Treat Lark and Interfaces mirror output as derived content and preserve their locally owned router files.

## Definition of done

Define behavior changes in `tests/features/`, add a failing regression test, make the smallest coherent change, and run `bash tools/check.sh`. Review the complete diff and disclose network-dependent upstream checks that were not run.
