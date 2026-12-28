# Repository guidance

## Layout

- `.agents/plugins/marketplace.json` is the ordered local marketplace catalog.
- `plugins/<name>/.codex-plugin/plugin.json` is the authoritative manifest for each plugin.
- `plugins/<name>/skills/` contains discoverable skills and their references.
- `tools/skill-sync/` contains shared transformations for mirrored upstream skills.
- `tests/features/` describes repository behavior; `tests/` enforces repository invariants.
- `tests/test_sdlc_playbook.py` is the CLI-level behavior suite for the SDLC engine, and `tests/test_sdlc_properties.py` holds its randomized invariants.
- `tools/sdlc-e2e.py` is the native Codex acceptance for the SDLC plugin; `tools/sdlc-docker/` runs both SDLC hosts in an offline container.

## Commands

- Run all local checks with `bash tools/check.sh`.
- Run the SDLC native acceptance with `uv run --locked python tools/sdlc-e2e.py --output <dir>`; it needs the `codex` CLI and uses no model credentials or network.
- Run the offline container acceptance for both SDLC hosts with `python3 tools/sdlc-docker/verify.py --pi-repo ../pi-packages --output <dir>`; it needs Docker and a sibling `pi-packages` checkout.
- Check upstream drift with `bash plugins/lark/scripts/sync-lark.sh --check` or `bash plugins/interfaces/scripts/sync-interfaces.sh --check`; these commands require network access.
- Update a mirror only through its documented script and review the full generated diff.
- `uv run --locked python tools/codex-e2e/harness.py --live` runs real Codex sessions with the configured model; run it only when its coverage is needed.

## Invariants

- Plugin folder, manifest name, and marketplace entry name must match.
- Shared references must resolve inside the repository; do not commit broken or external symbolic links.
- Only router skills remain discoverable in transformed mirrored trees.
- Treat Lark and Interfaces mirror output as derived content and preserve their locally owned router files.

## Definition of done

Define behavior changes in `tests/features/`, add a failing regression test, make the smallest coherent change, and run `bash tools/check.sh`. For changes under `plugins/sdlc/` or `tools/sdlc-e2e.py`, also run the native acceptance; CI runs it on pull requests. Review the complete diff and disclose network-dependent upstream checks that were not run.
