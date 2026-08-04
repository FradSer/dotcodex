# Lark CLI Skills Sync

**Upstream**: [larksuite/cli](https://github.com/larksuite/cli) `skills/` (main branch)
**Last sync**: 2026-07-23
**lark-cli version**: 1.0.72
**Synced commit**: 67015ee

## Sync Strategy

Uses `git sparse-checkout` to clone only the `skills/` directory from upstream `main`, then mirrors all contents into `skills/lark/` (excluding `SKILL.md` at the root level, which is a local addition; `SYNC.md` lives at the plugin root, outside the synced tree). Directories removed upstream (e.g. `lark-whiteboard-cli`, merged into `lark-whiteboard`) are deleted locally to match.

### Nested SKILL.md denest (required)

Upstream ships every sub-skill as `lark-*/SKILL.md`. Codex auto-discovers any directory that contains a file named `SKILL.md`, so leaving those nested files would register ~27 extra skills alongside the router.

After each sync, `tools/skill-sync/denest.py` (invoked by `plugins/lark/scripts/sync-lark.sh`):

1. Renames `lark-*/SKILL.md` → `lark-*/<dirname>.md` (e.g. `lark-doc/lark-doc.md`)
2. Rewrites relative links (`…/lark-foo/SKILL.md` → `…/lark-foo/lark-foo.md`, `../SKILL.md` → `../<dirname>.md`)

Only the root `SKILL.md` remains discoverable. `--check` denests a temp copy of upstream before diffing so local transforms do not look like drift.

## Version Tracking

`**lark-cli version**` records the locally installed `lark-cli` at sync time; `**Synced commit**` records the upstream `main` commit the skills were pulled from. Re-sync whenever `lark-cli` updates so the bundled skills stay aligned with the CLI you actually run. The sync script refreshes all three header fields automatically on each run.

## Local Additions

The following files are maintained locally and are NOT overwritten by sync:

- `skills/lark/SKILL.md` — Router skill (local orchestration layer). Its Sub-skill Index table is regenerated from sub-skill frontmatter by `tools/skill-sync/gen-index.py` (see below) — do not hand-edit the table rows; edit the description in each `lark-*/<dirname>.md` and rerun the script.
- `SYNC.md` — This file (plugin root, outside the synced tree)

## Running Sync

```bash
# Check for updates (dry-run)
bash plugins/lark/scripts/sync-lark.sh --check

# Sync with backup
bash plugins/lark/scripts/sync-lark.sh

# Force sync, skip confirmation
bash plugins/lark/scripts/sync-lark.sh --force
```

## Regenerating the SKILL.md Index Table

After every sync (or whenever a sub-skill's `description` frontmatter
changes), regenerate the Sub-skill Index table in `skills/lark/SKILL.md` so
it matches the real sub-directories:

```bash
# Rewrite the index table from sub-skill frontmatter
python3 tools/skill-sync/gen-index.py \
    --skills plugins/lark/skills/lark \
    --router plugins/lark/skills/lark/SKILL.md \
    --hoist lark-shared \
    --display "lark-shared=Shared Config & Auth" \
    --display "lark-doc=Documents" \
    --display "lark-markdown=Markdown" \
    --display "lark-sheets=Spreadsheets" \
    --display "lark-base=Multidimensional Tables" \
    --display "lark-calendar=Calendar" \
    --display "lark-im=Instant Messaging" \
    --display "lark-mail=Email" \
    --display "lark-task=Tasks" \
    --display "lark-okr=OKR" \
    --display "lark-drive=Drive" \
    --display "lark-wiki=Wiki" \
    --display "lark-slides=Slides" \
    --display "lark-apps=Web Apps (Miaoda)" \
    --display "lark-whiteboard=Whiteboard" \
    --display "lark-approval=Approval" \
    --display "lark-attendance=Attendance" \
    --display "lark-contact=Contact" \
    --display "lark-vc=Video Conference" \
    --display "lark-vc-agent=VC Agent (live)" \
    --display "lark-minutes=Minutes" \
    --display "lark-note=Note" \
    --display "lark-event=Event Subscription" \
    --display "lark-openapi-explorer=OpenAPI Explorer" \
    --display "lark-skill-maker=Skill Maker" \
    --display "lark-workflow-meeting-summary=Workflow: Meeting Summary" \
    --display "lark-workflow-standup-report=Workflow: Standup Report"

# Dry-run: exit 1 if the table is stale, 0 if in sync
# (add --check to the same command)
```

The script reads `name` / `version` / `description` from each
`lark-*/<dirname>.md` and replaces only the region between the
`## Sub-skill Index` and `## Routing Rules` markers; everything else in
`SKILL.md` is preserved. The **Entry** column is a markdown link to
`lark-foo/lark-foo.md` so the router can load the denested sub-skill.
