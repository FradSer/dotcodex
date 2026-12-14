# Interfaces Skills Sync

**Upstream**: [jakubkrehel/skills](https://github.com/jakubkrehel/skills) `skills/` (main branch)
**Upstream branch**: `main`
**Upstream path**: `skills/`
**Last sync**: 2026-12-14
**Synced commit**: f8457b0
**Design engineering upstream**: [emilkowalski/skills](https://github.com/emilkowalski/skills) `skills/` (main)
**Emil synced commit**: 8660acef2380863cd8a6f40febd208e4f396d0d2
**Design taste upstream**: [Leonxlnx/taste-skill](https://github.com/Leonxlnx/taste-skill) `skills/taste-skill/` (main)
**Taste synced commit**: 952435f63acece7d2fcb4b4d3c1786c1c43603e0

## Sync strategy

Run `bash plugins/interfaces/scripts/sync-interfaces.sh --force` to update;
use `--check` for a read-only network drift check. The script uses the locked
repository Python environment, `@tools/skill-sync/interfaces.py` and
`@tools/skill-sync/taste.py` to retain every upstream workflow while exposing
only `design-engineering` to Codex.

`@tools/skill-sync/interfaces-sync.json` is the machine-readable contract. It
declares which installed paths are locally owned, which upstream inputs each
hand-merged file consumed, the upstream-to-domain maps, the local fragments the
build appends, the upstream content a sync drops, and the reference rewrites.

The local router `skills/design-engineering/SKILL.md` and its sidecar are
owned and preserved, as are `references/platform/overview.md` and
`references/page-build/overview.md`. `upstream.md`, `review-format.md` and the
three license files are derived from the upstream router and rebuilt on every
sync. A sync never writes or deletes an owned path, and the generated candidate
never carries one, so a hand merge survives an unchanged sync as well as a
blocked one. Generated trees are rebuilt on every sync, so a reference removed
upstream disappears locally.

Four rules keep the merge honest:

1. **Every upstream file is claimed.** A design-taste file that is neither
   derived, copied, consumed nor dropped fails the build. An emil workflow with
   no declared domain fails the build, and so does an emil file that is neither
   mapped nor dropped.
2. **No vendor directory.** Nothing under `references/` is named after an
   upstream or its author. Content lands in the domain that owns its subject.
3. **Hand-merged files are watched.** `--drift` compares the recorded digest of
   each consumed upstream input with the current one. When an input changed, the
   sync stops with exit code 3 before touching installed content and names the
   file that needs a new hand merge. A successful sync records the new digests.
   A declared fragment is appended to a derived file only while that file exists
   upstream; a removed upstream reference drops its fragment with it, and the
   installed tree is what proves every declared fragment landed.
4. **A correction cannot go silent.** A rewrite marked `required` in the contract
   must match the upstream text it corrects. When upstream rewords it, the build
   fails instead of shipping a stale claim. The contract declares no correction
   at the recorded commits: every file the design taste references name was
   checked against the files the mirror ships. Re-check that when a reference
   names a kit file the mirror does not carry, and add the correction to
   `rewrites` rather than editing the derived file.

Upstream workflows keep their own file names inside their domain, so an upstream
body and its supporting resources stay traceable to the file they came from.
Only discovery frontmatter and upstream agents metadata are removed.

## Where each upstream lands

| Upstream content | Installed reference |
| --- | --- |
| Jakub `better-*` skills | `references/<domain>/overview.md`, `better-` prefix removed |
| Jakub `better-motion` topics | `references/motion/` (motion owns animation, `ui` owns surfaces and icons) |
| Jakub modes (`break`, `build-design`, `explain-interface`, `interface-review`, `state-machine`, `variant`, `afk`, `upskill`, `viewport-audit`) | `references/<mode>/overview.md` |
| Emil animation and diagnostic workflows | `references/motion/<workflow>/overview.md` |
| Emil platform workflows | `references/platform/<workflow>/overview.md` |
| Emil prototype and stress workflows | `references/variant/prototype/`, `references/break/break-ui/` |
| Emil layout shift and taste learning workflows | `references/layout/fix-layout-shift/`, `references/ui/learn-taste/` |
| Emil craft, library, Sonner and cheatsheet guidance | `references/ui/craft-principles.md`, `library-selection.md`, `sonner.md`, `sonner-api.md`, `ui-cheatsheet.md` |
| Emil performance cheatsheet | `references/motion/performance-cheatsheet.md` |
| Design taste page build references | `references/page-build/`: `sections.md`, `sections-library.md`, `system.md`, `gate.md`, `perf.md` |
| Design taste page-scoped references | The domain that owns the subject, named for the page scope: `layout/page-composition.md`, `writing/page-copy*.md`, `motion/page-motion.md`, `motion/page-moments.md`, `motion/scenes.md`, `ui/page-cards.md`, `ui/page-icons.md` |
| Design taste visuals | `references/imagery/`: photographs as `overview.md`, then `backgrounds.md`, `diagrams.md`, `effects-usage.md`, `effects-creative.md`, `effects-objects.md` |
| Design taste run and house rules | `references/page-build/overview.md`, written by hand from `SKILL.md` |
| Design taste tooling | `scripts/`, `library/`, `assets/` at the skill root |

Two files are written by hand rather than derived. `references/platform/overview.md`
routes the three platform workflows and states what the domain does not own;
`references/page-build/overview.md` carries the run, the house rules and the gate
from the design taste `SKILL.md`. The other domain overviews are derived from
upstream and carry a local fragment from `tools/skill-sync/interfaces-fragments/`
that links the workflows the domain owns and scopes the page-build rules.

The design taste scripts write their working files to `.design-engineering/` in
the user's project, read `DESIGN_ENGINEERING_TMP`, `DESIGN_ENGINEERING_RECENT`
and `DESIGN_ENGINEERING_ICON_CACHE`, and name the local skill in their messages.
The transform rewrites every one of those names, plus the install folders the
gate hook looks in, from the upstream brand. The upstream project URL stays in
the photograph tool's user agent as provenance.

The mirror ingests `skills/taste-skill/` only. Repository-level files of the
upstream project, such as `install.sh`, `.github/`, `CHANGELOG.md` and its own
plugin manifests, are outside that scope. Inside the skill folder, `README.md`
and `tests/` are dropped on purpose: they describe the upstream repository's own
installation, which does not apply inside this plugin. Every other upstream file
is retained.

Two upstream items are dropped by declaration in `emil.dropped`. `ask-emil` is a
router over the upstream repository's own skills; the local router owns that job,
so a second router would contradict the single-entry rule. `fix-layout-shift/Untitled`
is a stray scratch note upstream, not a workflow resource.

## Design engineering integration

The same sync builds all three upstreams before touching local content. Only a
malformed candidate aborts the run, and it aborts before installed files change.

The local router combines product personality and motion purpose with the quality
domains. Existing variants and break modes gain prototype/craft and hostile-data
guidance without duplicate pickers or verdicts. Upstream greeting-only initial
responses and explicit-invocation metadata do not override the router protocol.
Plans stay read-only, promotion waits for the user's choice, and accessibility
overrides stylistic examples. The upstream Stop hook is not installed: the
finish gate runs when the page-build run invokes it. Inspect the full generated
diff after every update.

The local entry is `design-engineering`; upstream `better-interface` retains its
original identity for provenance and maps to this router in change-review handoffs.

## Backup retention

Backups preserve the complete previous skill tree in repository-level
`.backup/interfaces/`, outside the installable plugin. Each snapshot is unique;
existing snapshots are preserved and cleanup needs a separate request.

## Licensing

All three upstreams are MIT. Their notices ship inside the skill:
`jakub-LICENSE.txt`, `emil-LICENSE.txt` and `taste-LICENSE.txt` at the skill root.
The design taste `assets/photos/` and `assets/scenes/_demo/` photographs are
Wikimedia Commons and Unsplash frames under their own licences; the credits ship
with them in `assets/photos/photos.json` and `photos.mjs credits` prints the
footer line a page must carry.
