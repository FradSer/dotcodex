# Interfaces Skills Sync

**Upstream**: [jakubkrehel/skills](https://github.com/jakubkrehel/skills) `skills/` (main branch)
**Upstream branch**: `main`
**Upstream path**: `skills/`
**Last sync**: 2026-10-03
**Synced commit**: 267330e

## Sync Strategy

Uses `git sparse-checkout` to clone the upstream `skills/` directory, then
mirrors it into this directory. The upstream `agents/` dirs (OpenAI agent
configs; the local Codex sidecar is preserved) are excluded, and upstream `better-interface/`
is skipped entirely — the local `skills/better-interface/SKILL.md` is the
authoritative router and is never overwritten. The local router sidecar
`skills/better-interface/agents/openai.yaml` and `.codex-plugin/plugin.json`
are also local files and are preserved by the sync script.

`interfaces/` does not use the `<dirname>.md` denest of the Lark mirror. It uses the **ref-pack** transform: only
the router skill is registered, and every other domain is a reference pack.

### Ref-pack demotion (required)

Upstream ships every domain as a standalone `<name>/SKILL.md`. Codex
auto-discovers any directory containing a file named `SKILL.md`, so leaving
those nested files would register 10 extra skills alongside the router.

After each sync, `scripts/sync-interfaces.sh` invokes
`tools/skill-sync/denest.py` with `--ref-pack better-interface
--strip-prefix better-`:

1. Moves each `better-*` dir into `better-interface/references/<domain>/`
   (e.g. `better-accessibility/` → `references/accessibility/`).
2. Renames each pack's `SKILL.md` → `overview.md`, stripping the skill
   frontmatter and the standalone **Review Output Format** section (refs are
   never invoked standalone; the router owns the output format).
3. Rewrites backtick name references (`` `better-accessibility` `` →
   `` `references/accessibility/overview.md` ``) and drops the article before
   rewritten paths.

`better-interface/references/` is derived content: each sync rebuilds it from
scratch, so domains removed upstream disappear locally. The router
`better-interface/SKILL.md` is local-authored and preserved. The transform is
idempotent — `denest.py --check` on a synced tree reports no drift.

## Backup retention

Backups are stored in the repository-level `.backup/interfaces/` directory outside the installable plugin. Each snapshot has a unique name. The sync script preserves all existing snapshots; cleanup requires a separate explicit request. Legacy backups are left in their original location.
