# Interfaces Skills Sync

**Upstream**: [jakubkrehel/skills](https://github.com/jakubkrehel/skills) `skills/` (main branch)
**Upstream branch**: `main`
**Upstream path**: `skills/`
**Last sync**: 2026-10-20
**Synced commit**: 4c66b1fa86e9ab70187b43d7da9b6fdb29f2ef63
**Design engineering upstream**: [emilkowalski/skills](https://github.com/emilkowalski/skills) `skills/` (main)
**Emil synced commit**: 2d228630ba1446365f614a108cb8252f1feda202
**Design taste upstream**: [Leonxlnx/taste-skill](https://github.com/Leonxlnx/taste-skill) `skills/taste-skill/` (main)
**Taste synced commit**: 63aba5f43b5056758b15bbe7d683da8c86a7a7ad

## Sync strategy

Run `bash plugins/interfaces/scripts/sync-interfaces.sh --force` to update;
use `--check` for a read-only network drift check. The script uses the locked
repository Python environment, `@tools/skill-sync/interfaces.py` and
`@tools/skill-sync/taste.py` to retain every upstream workflow while exposing
only `design-engineering` to Codex.

`@tools/skill-sync/interfaces-sync.json` is the machine-readable contract. It
declares which installed paths are locally owned, which upstream inputs each
hand-merged file consumed, the upstream-to-domain maps, the local fragments the
build appends, and the reference rewrites.

The local router `skills/design-engineering/SKILL.md` and its sidecar are
owned and preserved, as is the local plugin manifest. `upstream.md`,
`review-format.md` and the three license files are derived from the upstream
router and rebuilt on every sync. A sync never writes or deletes an owned path,
and the generated candidate never carries one, so a hand merge survives an
unchanged sync as well as a blocked one. Generated trees are rebuilt on every
sync, so a reference removed upstream disappears locally.

Three rules keep the merge honest:

1. **Every upstream file is claimed.** A design-taste file that is neither
   derived, copied, consumed nor dropped fails the build. An emil workflow with
   no declared domain fails the build.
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
   fails instead of shipping a stale claim. The three scene-library corrections
   (which files ship today, the absent demo pages, and the catalogue framing) are
   tied to the upstream state at the recorded commit: when upstream publishes
   `library/scenes.json` with its per-scene files and demos, re-check them rather
   than assuming the corrected wording still holds.

Upstream workflows keep their own file names inside their domain, so an upstream
body and its supporting resources stay traceable to the file they came from.
Only discovery frontmatter and upstream agents metadata are removed.

## Where each upstream lands

| Upstream content | Installed reference |
| --- | --- |
| Jakub `better-*` skills | `references/<domain>/overview.md`, `better-` prefix removed |
| Jakub `better-ui` animation topics | `references/motion/` (motion owns animation, `ui` owns surfaces and icons) |
| Emil animation and diagnostic workflows | `references/motion/<workflow>/overview.md` |
| Emil platform workflows | `references/platform/<workflow>/overview.md` |
| Emil prototype and stress workflows | `references/variant/prototype/`, `references/break/break-ui/` |
| Emil craft, library and Sonner guidance | `references/ui/craft-principles.md`, `library-selection.md`, `sonner.md`, `sonner-api.md` |
| Emil performance cheatsheet | `references/motion/performance-cheatsheet.md` |
| Design taste references | The domain that owns the subject: `page-build/`, `motion/page-motion.md`, `motion/scenes.md`, `imagery/`, `app-screens/`, `evidence/study.md`, `layout/page-composition.md`, `writing/page-copy.md` |
| Design taste run and house rules | `references/page-build/overview.md`, written by hand from `SKILL.md` |
| Design taste tooling | `scripts/`, `library/`, `assets/`, `evals/` at the skill root |
| Design taste type and colour rules | Hand-merged into `references/typography/spacing-and-sizing.md` and `references/colors/color-usage.md` |

Two files are hand-merged rather than derived: an upstream reference whose
subject already has a topic file is written into that file's own register, and
the rules it states keep the values the study measured. The rest of the design
taste references are derived into subject-named files, so upstream edits arrive
without a merge.

The design taste scripts write their working files to `.design-engineering/` in
the user's project, read `DESIGN_ENGINEERING_HISTORY` and use
`DESIGN_ENGINEERING_TMP`. The lint and inspect escape hatch is
`design-engineering-ignore`. The transform rewrites every one of those names,
plus the eval cases' skill name, from the upstream brand. The upstream project
URL stays in the tool's user agent as provenance.

The mirror ingests `skills/taste-skill/` only. Repository-level files of the
upstream project, such as `install.sh`, `.github/`, `CHANGELOG.md` and its own
plugin manifests, are outside that scope. Inside the skill folder, `README.md`
and `tests/` are dropped on purpose: they describe the upstream repository's own
installation, which does not apply inside this plugin. Every other upstream file
is retained.

## Design engineering integration

The same sync builds all three upstreams before touching local content. Only a
malformed candidate aborts the run, and it aborts before installed files change.

The local router combines product personality and motion purpose with the quality
domains. Existing variants and break modes gain prototype/craft and hostile-data
guidance without duplicate pickers or verdicts. Upstream greeting-only initial
responses and explicit-invocation metadata do not override the router protocol.
Plans stay read-only, promotion waits for the user's choice, and accessibility
overrides stylistic examples. Inspect the full generated diff after every update.

The local entry is `design-engineering`; upstream `better-interface` retains its
original identity for provenance and maps to this router in change-review handoffs.

## Backup retention

Backups preserve the complete previous skill tree in repository-level
`.backup/interfaces/`, outside the installable plugin. Each snapshot is unique;
existing snapshots are preserved and cleanup needs a separate request.

## Licensing

All three upstreams are MIT. Their notices ship inside the skill:
`jakub-LICENSE.txt`, `emil-LICENSE.txt` and `taste-LICENSE.txt` at the skill root.
