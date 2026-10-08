# Interfaces Skills Sync

**Upstream**: [jakubkrehel/skills](https://github.com/jakubkrehel/skills) `skills/` (main branch)
**Upstream branch**: `main`
**Upstream path**: `skills/`
**Last sync**: 2026-10-04
**Synced commit**: 267330e
**Design engineering upstream**: [emilkowalski/skills](https://github.com/emilkowalski/skills) `skills/` (main)
**Emil synced commit**: e8a175de22ae1e49370fc144c1f3bb9aeedf988d

## Sync strategy

Run `bash plugins/interfaces/scripts/sync-interfaces.sh --force` to update;
use `--check` for a read-only network drift check. The script uses the locked
repository Python environment and @tools/skill-sync/interfaces.py to retain
all upstream workflows while exposing only `design-engineering` to Codex.

The local router `skills/design-engineering/SKILL.md` and sidecar are preserved,
as is the local plugin manifest. Its upstream entry is retained as `upstream.md`,
with `review-format.md` beside it. Each of the ten other upstream skills becomes
`design-engineering/references/<domain>/overview.md`; the `better-` prefix is
removed from domain names. Supporting resources stay beside the overview.
Only discovery frontmatter and upstream agents metadata are removed. Complete
workflow bodies, including specialized output formats, remain intact. The
router selects explanation, variant, stress, change-review or domain modes from
the user's request and applies their reference contract instead of forcing a
holistic report. Upstream standalone command names are reference routing hints.

@tools/skill-sync/denest.py rewrites cross-pack paths and names. Generated trees
are rebuilt so removed upstream references disappear. A malformed candidate
aborts before replacing local files. Do not edit derived files directly.

## Backup retention

Backups preserve the complete previous skill tree in repository-level
`.backup/interfaces/`, outside the installable plugin. Each snapshot is unique;
existing snapshots are preserved and cleanup needs a separate request.

## Design engineering integration

The same sync builds both upstreams before touching local content. Emil workflows
are retained under `references/emil/<name>/overview.md` with supporting resources,
MIT license and the performance cheatsheet. Only discovery frontmatter and agents
metadata are removed; local SKILL.md links become overview.md links.

The local router combines product personality and motion purpose with the six
quality domains. Existing variants and break modes gain prototype/craft and
hostile-data guidance without duplicate pickers or verdicts. Standalone greetings
and upstream skill invocation names do not override the router protocol. Plans
stay read-only, promotion waits for the user's choice, and accessibility overrides
stylistic examples. Inspect full generated diffs after every two-upstream update.

The local entry is `design-engineering`; upstream `better-interface` retains its
original identity for provenance and maps to this router in change-review handoffs.
