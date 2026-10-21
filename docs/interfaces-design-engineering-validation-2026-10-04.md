# Interfaces 1.4.0 — integrated design engineering

> Superseded by the 2.0.0 mirror: upstream workflows are no longer kept in a
> `references/emil/` pack. Each one now lives in the domain that owns its
> subject, and animation topics moved from `ui` to `motion`. See
> [plugins/interfaces/SYNC.md](../../plugins/interfaces/SYNC.md). This record is
> kept as the state that version 1.4.0 shipped.

The sole discoverable skill remains `interfaces:better-interface`. It combines
Jakub Krehel's eleven quality/review workflows with Emil Kowalski's fourteen
design engineering workflows, rather than exposing another skill or adding a
second independent audit. The router establishes personality and interaction
frequency, applies relevant craft guidance, then constrains decisions with the
existing accessibility, layout, writing, typography, color and UI domains.

Emil's complete bodies and resources reside in `references/emil/`; prototype and
hostile-data guidance enrich the existing variant and break modes. Motion, native,
mobile, library and platform references load only for relevant requests. The
router resolves standalone greeting, report, picker, mutation and stress-evidence
conflicts explicitly. User intent, accessibility and the chosen workflow's output
contract take precedence over stylistic absolutes. Exploration waits for selection
before promotion; planning may create requested plan documents while application source stays untouched;
reviews and no-write preparation remain read-only.

The documented sync builds both upstream candidates before replacement, preserves
the locally owned entry and sidecar, and includes both MIT notices. Jakub source
is `267330e1adfc66a718fb65fa6918c1f06d0a689e`; Emil source is
`e8a175de22ae1e49370fc144c1f3bb9aeedf988d`. A RED test reproduced acceptance of
missing/malformed upstream router metadata; validation now rejects it. Another
RED test proved the initial second-upstream import was absent. Performance
reference normalization is covered by a regression assertion.

`bash tools/check.sh` passed 100 tests, manifest/resource validation, syntax,
mirrored-tree shape and whitespace checks. The external plugin validator was
unavailable; built-in manifest validation ran. The network-dependent two-upstream `--check` found no drift. Fresh independent
review regenerated all 71 derived files with exact equality, confirmed both license
notices and the single discovery entry, and verified the repaired contract conflicts.
Final CLI routing receipts are recorded below.

## Independent actual generation and browser checks

A fresh agent received a realistic request for an account settings form with Save
and a profile preview, using only the updated router and raw project brief. It
read the craft, animation and quality references, then created a working vanilla
page under `/tmp/interfaces-forward.ZPSd2j/`, without changing repository source.
Its local syntax, isolated persistence/validation/error handling checks and
calculated declared-color contrast checks passed; those alone were not treated
as rendered verification.

The parent exercised the page in the Codex browser: Save reports local success,
reload retains typed values, empty-name submission sets `aria-invalid` and focuses
the name field, and correction recovers. Native preview opens and Escape closes
it. Computed motion is 125ms opacity for pointer invocation and 0s for keyboard
invocation. At a real 320px iframe context, viewport and document scroll widths
both measure 320px, with visible primary actions 44px high. Browser warning/error
logs were empty. Desktop and narrow screenshots were inspected.

Session-local artifacts: [page](http://127.0.0.1:8766/index.html),
`/tmp/interfaces-forward.ZPSd2j/browser-desktop.png`, `browser-320.png` and
`browser-evidence.json`. These are temporary session receipts. Physical touch,
screen-reader use, reduced-motion media emulation and subjective motion feel on
all platforms remain unverified. Native Expo/Swift and every imported workflow
were not independently rendered. The browser run demonstrates integrated web
behavior, not universal certification.

The initial repository upgrade did not modify the user cache. Following the user’s explicit installation request, `codex plugin add interfaces@frad-dotcodex --json` refreshed the global 1.4.0 cache. All 76 files now byte-match the repository; plugin listing confirms 1.4.0 enabled and the cache contains exactly one discoverable `better-interface/SKILL.md`. Before refresh the existing 1.4.0 cache was stale: it lacked the Jakub notice and differed in the router and performance reference.

## CLI acceptance cohorts

The first 15-case cohort at
`/var/folders/vn/whfnt01d4b19zg44txbtznbc0000gn/T/dotcodex-e2e-kjsnct3e/report.json`
recorded 15 passing workflows, but its overall status is correctly `blocked`
because source changed during the run (router, Jakub notice and performance
reference normalization). It is diagnostic evidence only. The accepted corrected-source cohort is
`/var/folders/vn/whfnt01d4b19zg44txbtznbc0000gn/T/dotcodex-e2e-bh5fhq5_/report.json`.
It passed **15/15 cases in 15 distinct Codex CLI 0.160.0 threads**. All 675
frozen plugin files remained unchanged, installed-cache equality passed, and
actual inventory exposes only `interfaces/better-interface` for this plugin.
Coverage includes six domain reviews, explicit/implicit holistic review,
explanation, branch review, variants/stress preparation, motion review, mobile
review and prototype preparation. These CLI cases are source/preparation evidence;
the browser generation evidence above is separate. Parent replay with the final
stricter verifier passed all 15 cases; `parent-replay.json` is beside the report.
The isolated credential copy was removed by the harness.

The verifier also has a RED/GREEN regression ensuring that printing a reference
path cannot masquerade as reading its instructions. Final parent replay uses the
stricter verifier against the real command events.

## Public entry rename — Interfaces 1.5.0

Following the user's chosen name, the sole local entry is now `design-engineering`,
with display name **Design Engineering** and invocation
`$interfaces:design-engineering`. The `better-interface` name remains only as
Jakub upstream identity and historical receipt data. The router explicitly maps
upstream change-review handoffs to the current local entry; no second discoverable
alias was introduced.

The helper distinguishes the unchanged upstream name from the new output folder.
Sync preserves the renamed local entry and sidecar. Fresh review rebuilt all 71
derived files with exact equality and found no remaining rename regressions.
`bash tools/check.sh` passed 101 tests and all repository checks. The network sync
check found no upstream drift.

Global installation was refreshed to 1.5.0 and enabled. All 76 installed files
byte-match the repository; the only installed entry is
`skills/design-engineering/SKILL.md`. Five corrected-source independent cases passed across the main cohort and a
targeted retry: explicit/implicit selection, motion review, prototype preparation
and change review. The main receipt is
`/var/folders/vn/whfnt01d4b19zg44txbtznbc0000gn/T/dotcodex-e2e-f6fsk9jr/report.json`.
Its raw status remains blocked: the prototype process guessed a nonexistent
`variant-picker.md`, causing a failed bundled read. Four cases passed there; the
unchanged-source retry at `dotcodex-e2e-kce7l90v/report.json` passed the prototype
case. Both 675-file source manifests are identical and unchanged; parent replay
confirmed accepted command/file evidence in five distinct threads. The derived
`rename-acceptance-summary.json` is beside the main receipt and preserves the
original failure rather than changing its status. The previous 1.4.0 receipts above remain historical verification of
the integrated workflows, not proof of the renamed entry.
