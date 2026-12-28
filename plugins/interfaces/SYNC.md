# Interfaces Skills Sync

**Upstream**: [jakubkrehel/skills](https://github.com/jakubkrehel/skills) `skills/` (main branch)
**Upstream branch**: `main`
**Upstream path**: `skills/`
**Last sync**: 2026-12-28
**Synced commit**: 0c1a632
**Design engineering upstream**: [emilkowalski/skills](https://github.com/emilkowalski/skills) `skills/` (main)
**Emil synced commit**: 3ee2f065beba5b627beba0217d79d17b9c2a8423
**Design taste upstream**: [Leonxlnx/taste-skill](https://github.com/Leonxlnx/taste-skill) `skills/taste-skill/` and `skills/taste-copywriting/` (main)
**Taste synced commit**: 033b4aa63209158a6a8dd90c8a20bc2e782efbca

## Sync strategy

Run `bash plugins/interfaces/scripts/sync-interfaces.sh --check` for a read-only
comparison against all three main branches. Exit 1 reports changes, 2 a failed
candidate build and 3 a changed input behind a hand merge. Git errors are
reported separately. Use `--force` to install after reviewing upstream changes.
It cannot bypass a hand merge.

The script builds a complete candidate with the locked Python environment,
[interfaces.py](../../tools/skill-sync/interfaces.py) and
[taste.py](../../tools/skill-sync/taste.py). Only
[`design-engineering`](skills/design-engineering/SKILL.md) is discoverable.
Every other entry becomes a subject reference without discovery frontmatter.
The [sync contract](../../tools/skill-sync/interfaces-sync.json) declares
ownership, source mappings, drops, fragments and watched inputs.

### Local ownership

The sync preserves `SKILL.md`, `agents/` and the overviews under
`references/review/`, `references/imagery/`, `references/platform/` and `references/page-build/`.
The [screen review](skills/design-engineering/references/review/overview.md)
owns quick and full coverage, limits and verdicts. It shares the upstream severity scale and escalation triggers.
The imagery overview selects a visual workflow. The platform and page-build
overviews incorporate upstream rules by hand. When drift is reported, review
each changed source at the fetched revision, merge it into the named local
file and update only that input's SHA-256 in `curated`. Run the sync again.
The candidate excludes owned paths and replaces all generated files, including
deletions. Local additions to generated overviews live in
[interfaces-fragments](../../tools/skill-sync/interfaces-fragments/).

Snapshots go in unique directories under `.backup/interfaces/` outside the
plugin. No existing backup is overwritten or pruned.

## Where the workflows land

Paths below are relative to `skills/design-engineering/`. The requested result
selects the workflow. Supporting guides contribute rules and checks to that
result. The [entry](skills/design-engineering/SKILL.md#resolve-design-conflicts-in-this-order)
sets design priorities. Upstream greetings, discovery metadata and Stop hooks
do not change the local invocation protocol.

| Upstream content | Installed reference |
| --- | --- |
| Jakub `better-interface` | `upstream.md` and `review-format.md` preserve the change-review contract alongside `references/interface-review/`. |
| Jakub quality domains and specialized modes | `references/<subject>/overview.md` with the `better-` prefix removed, plus topic files and mode resources |
| Emil `emil-design-eng` including the former `animate` | `references/motion/build/` with recipes and techniques for one component |
| Emil `improve-animations` | `references/motion/improve-animations/` with review, audit, find, remove, interrupt and performance modes, shared rules and a plan template |
| Emil interaction and platform workflows | `references/motion/` and `references/platform/` |
| Emil research, craft tools and libraries | `references/ui/` including `ui-research/`, `learn-taste/`, Sonner and the UI cheatsheet |
| Emil prototype, stress and layout work | `references/variant/prototype/`, `references/break/break-ui/` and `references/layout/fix-layout-shift/` |
| Taste 2.6 websites and dashboards | `references/page-build/overview.md` selects one of ten guides in `styles/`. Use `scripts/style.mjs` and `scripts/look.mjs` with Node 22+ and a local browser for responsive checks. |
| Taste standalone copywriting and the page writing guide | `references/writing/plain-language.md`. The two bodies must match. A copy-only request skips the page workflow. |
| Taste photography and visual workflows | `references/imagery/photos.md` and five directories for image direction, illustration, data pictures, brand marks and mascots, each with examples and a checker |
| Taste template kit | `references/page-build/kit.md` and the relevant domain files. Use only on explicit request or for an existing 2.5 build with an armed gate. Run the gate manually. |
| Taste runtime | `scripts/`, `tools/`, `library/` and `assets/` at the skill root |

An unknown workflow or file outside a mapped tree fails the Emil or Taste
build. Emil's duplicate router `ask-emil` and scratch note
`fix-layout-shift/Untitled` are excluded. Taste repository installation
instructions and repository-level tests stay upstream.

The transform adjusts relative imports, Markdown links, generated guide paths,
gallery parsers and the local working directory `.design-engineering/`.
It distinguishes the project's `copy.md` from the kit writing reference.
Expanded paths do not contribute extra keywords to the block index. Scene
records come from each bundled `meta.json` while the index retains its
upstream timestamp. Runtime settings use the `DESIGN_ENGINEERING_` prefix.
The original project URL remains in network user agents for provenance.

## Verification

Run `bash tools/check.sh` and repeat the upstream comparison. With Node 22+
the mirror tests run both index checks, all five visual examples and an
offline page selection with type, opening and story output. Inspect the full
diff, including new resources, before committing.

## Licensing

The three MIT notices ship as `jakub-LICENSE.txt`, `emil-LICENSE.txt` and
`taste-LICENSE.txt`. Preserve the separate asset notices, including the font
licenses in `assets/fonts/` and `assets/lettering/`. Photo provenance is
recorded in `assets/photos/photos.json`. Use the photography guide and
`photos.mjs credits` for page credits.
