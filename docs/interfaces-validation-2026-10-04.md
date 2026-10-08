# Complete Interfaces skills — 2026-10-04 (historical 1.2.0 snapshot)

Superseded by the requested single-router architecture in [the 1.3.0 record](interfaces-router-validation-2026-10-04.md). This record preserves evidence for the earlier packaging.

Interfaces 1.2.0 includes every skill from [jakubkrehel/skills](https://github.com/jakubkrehel/skills) at `267330e1adfc66a718fb65fa6918c1f06d0a689e` (live main checked on 2026-10-04).

The 11 independently discoverable skills are `better-interface`, `better-ui`, `better-typography`, `better-colors`, `better-accessibility`, `better-layout`, `better-writing`, `interface-review`, `explain-interface`, `break`, and `variant`.

## Change and ownership

Previously only the locally owned holistic router was discoverable. All ten remaining entries now keep their standalone bodies, output formats and supporting resources. The four manual upstream tools retain explicit invocation; the six domain guides allow implicit matching. Claude-specific invocation frontmatter is translated to Codex metadata, with namespaced default prompts and preserved upstream display metadata.

The local router and sidecar remain owned locally. Its upstream orchestration text is retained in `upstream.md`, beside `review-format.md`. Change-scoped handoffs explicitly use the upstream contract: only introduced/regression findings count against the change verdict. Existing reference-pack paths remain compatible. Complete generated candidates are prepared before local replacement; failed preparation preserves installed contents, removals are propagated and backups preserve the complete previous skill tree outside the installable package.

See [sync procedure](../plugins/interfaces/SYNC.md) for updating the generated content.

## Local and independent checks

- RED reproduced missing standalone discovery and loss of standalone entrypoints during sync, then GREEN passed.
- RED reproduced the missing change-handoff precedence contract, then GREEN passed.
- RED reproduced a harness false rejection of successful numbered source reads, then GREEN passed while printed filenames remain rejected.
- `bash tools/check.sh`: 94 tests passed, manifests/resource links valid, Python and shell syntax passed, whitespace clean.
- All 11 Interfaces skills passed the official skill quick validator.
- Live `sync-interfaces.sh --check`: no upstream drift.
- Fresh read-only reviewer compared all 11 names and 100 generated files against a rebuilt upstream snapshot: zero mismatches. It found the change-verdict contract conflict; its fresh recheck confirmed the fix and no remaining confirmed findings. Isolated failure/removal/backup checks passed, including malformed upstream exit 2 without installed-content changes.

The external plugin validator and ShellCheck were unavailable. The built-in manifest validator and Bash syntax checks ran.

## Independent Codex coverage

The isolated CLI acceptance report is recorded after completion below. Selected cases cover source reviews, source explanation, and preparation for stress tests and variants. Actual browser rendering, stress-page execution and implemented variant selection are outside this evidence. These cases do not rerun all Git/GitHub/Git Agent/Lark workflows from the preceding audit.

CLI: `codex-cli 0.160.0`. The complete final-source run discovered all 20 marketplace skills, including all 11 Interfaces skills enabled at version 1.2.0. Both cache comparisons passed across 704 frozen source files, and the source snapshot reported no changes. Ten selected cases passed in distinct sessions; `interface-review` was blocked because the model issued invalid `git rev-parse --short main HEAD` and a no-match search. Its output nevertheless classified the existing HIGH findings separately and returned Approve for the inspected source change. This diagnostic report remains **blocked**, not relabeled passed:

- Report: `/var/folders/vn/whfnt01d4b19zg44txbtznbc0000gn/T/dotcodex-e2e-m7dodohf/report.json`
- SHA-256: `acbfba654d609f6463045dd7e2a9697e009dc11c1ae420b31427b83053eb53e1`

The isolated fixture request was corrected to query one short revision per call and use a matching source search. A separate fresh change-review rerun is recorded below. No nonzero command evidence was hidden or waived. The preceding diagnostic run `dotcodex-e2e-q5u3w4vb` also remains blocked; its failed numbered-read checks led to the regression fix above, and its exported source predates the final router repair.

The targeted rerun **passed**:

- Report: `/var/folders/vn/whfnt01d4b19zg44txbtznbc0000gn/T/dotcodex-e2e-k5dtwbw9/report.json`
- SHA-256: `84c85170c69d680e199720e727aee33d2718f70d6b55fb21f20cb1669050e0e2`
- App-server discovery, both cache comparisons and unchanged source checks passed. Its 704-file source manifest is byte-identical to the final-source full run. The new session returned Approve, with two pre-existing HIGH findings kept outside the change verdict; all observed commands returned zero and the fixture remained unchanged.

Combined acceptance is **11/11 selected Interfaces cases**, using ten first-run passes plus the fresh targeted rerun. They have 11 distinct accepted thread IDs across 12 observed final-source sessions. The parent replayed all eleven logs with the final protocol and artifact validator and found no failures. Each accepted case records report/log SHA-256 receipts; the summary also records the shared source manifest hash and current harness hash:

- Summary: `/var/folders/vn/whfnt01d4b19zg44txbtznbc0000gn/T/dotcodex-e2e-m7dodohf/interfaces-acceptance-summary.json`
- SHA-256: `8de9376bfac7d787d6786f41f957a966d084f20c2f95bc84cb79097f42a6fdd8`

The final affected harness suite passed **42 tests** after the fixture-request correction; the full repository gate passed **94 tests** before that request-only edit. Documentation reference and whitespace checks passed after this record was added. Validation used isolated homes, did not install into the user's normal Codex home and removed temporary auth copies.
