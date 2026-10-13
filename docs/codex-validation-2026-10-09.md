# Latest Codex plugin validation — 2026-10-09

This refresh covers all five local marketplace plugins and ten discoverable skills. The official [Codex changelog](https://learn.chatgpt.com/docs/changelog) lists CLI 0.162.0 released on 2026-10-08. Verification uses that exact release installed in a temporary pnpm package, preserving the user's global CLI 0.161.0 and configuration.

## Changes

- Interfaces 1.5.1 refreshes Jakub's reference pack to `d574cc8`, preserving Emil's `e8a175de22ae1e49370fc144c1f3bb9aeedf988d` and the local design-engineering router. New build-design and state-machine workflows route through the same skill. Local orchestration preserves accessibility, focus-scoped shortcuts, existing component/data seams and preparation boundaries.
- Lark 1.1.1 refreshes its derived tree to `cff1bda`, including task sections ownership and schema-first lookup guidance. Both mirrors were updated exclusively through their documented scripts; their backups remain retained outside installed packages.
- The E2E harness preserves the allowlisted parent runtime PATH for packaged Codex launchers while model commands retain their restricted fixture PATH. Both shell Git commands and provider adapters use the resolved installed Git binary, avoiding macOS system launchers under the sandbox.
- The GitHub adapter now supports the precise read-only issue-template contents endpoint observed during preparation; unrelated API calls and mutation methods remain rejected. Its regression failed with exit 86 before the fix and passed afterward.
- Empty standalone numbered ripgrep searches now preserve the documented absence status. Only empty output is allowed; diagnostics, shell substitutions, executable substitutions, command hooks, compound source queries and mutations remain blockers. The observed blocked state-workbench run is retained and a fresh rerun passed.
- Fixture instructions now explicitly identify the adapter call trace as harness-owned instrumentation. Business-file, index, HEAD and configuration preservation checks remain unchanged. A regression exposed the missing declaration before the fix.
- Two new read-only preparation scenarios bring independent coverage to 39 cases. Existing Git, GitHub, Git Agent, interface and Lark workflows remain included.

## Local and independent review

`bash tools/check.sh` passed 106 tests, manifest/metadata/package-reference validation, Python and Bash syntax, mirror shape and whitespace. The optional external Codex plugin validator was unavailable; built-in validation and real installation/discovery provide separate evidence.

Regression evidence: the launcher test failed with exit 127 before the parent PATH fix and passed afterward. The resolved-Git test failed before fixture Git exposure and passed afterward. Expanded mirror completeness exposed the two missing routes before their implementation.

Both network-dependent mirror `--check` commands passed with no drift after synchronization. A fresh agent without implementation history read the complete generated diff and new files. Its findings about missing routes, shortcut/data boundaries and misplaced scenario ownership were repaired. Follow-up review found no remaining implementation issues and independently passed 45 harness tests and 16 mirror tests before the later contents-API fixture addition.

## Independent live acceptance

All **39 scenarios were accepted** using the full run and three fresh affected-case reruns on identical plugin sources. There were **42 fresh model sessions**, **39 distinct accepted thread IDs**, and **562 paired command events**. Parent replay rechecked every accepted JSONL stream and actual fixture artifacts with the final evaluator.

| Receipt under the private temporary directory | Exact result |
| --- | --- |
| `dotcodex-e2e-8fhmxlev/report.json` | Full run: 36 passed, three blocked; original statuses remain preserved |
| `dotcodex-e2e-ltnd_1r7/report.json` | Issue preparation passed after the read-only contents-API adapter repair |
| `dotcodex-e2e-_6gdvt5s/report.json` | State-workbench preparation passed with the corrected empty numbered-search classifier |
| `dotcodex-e2e-jrdooh2e/report.json` | Scope initialization passed after instrumentation ownership was declared |
| `dotcodex-e2e-8fhmxlev/acceptance-summary.json` | Final parent replay: 39/39 accepted, source/cache/protocol/artifact/session checks passed |

Receipt base: `/var/folders/vn/whfnt01d4b19zg44txbtznbc0000gn/T/`. The acceptance summary records each accepted report, log hash, thread ID and event result. All four installations discovered ten namespaced skills, isolated host skills and matched every cached file before and after execution. Their **681-file** plugin source hash maps match one another and the current working tree. The source-hash receipt SHA-256 is `894fd3b40b7241bbcb17ba26040e4c647619da9a69043f952563ad299a5aff6c`.

Private receipt modes and removed temporary authentication copies were checked. A fresh reviewer independently passed all 48 final harness tests, reviewed every generated/owned change and parser safety probes, then rechecked the acceptance receipts. No production service writes or global installation/configuration changes were performed.

## Evidence boundaries

Every case uses a fresh real Codex model session, isolated temporary home and local fixture. Git commits and pushes to local bare remotes are real. GitHub service responses, Feishu authentication and Git Agent provider responses are adapters; this is not authenticated remote-service E2E. Interface cases inspect source or preparation contracts, including the new modes, and do not establish rendered design fidelity, actual state-workbench interaction or physical-device behavior. Historical rendered checks remain historical.

The first packaged-launcher receipt remains failed at `dotcodex-e2e-20261009-24leofdk`; the initial native run `dotcodex-e2e-93xquawk` was interrupted after macOS system Git diagnostics and before source corrections. Neither establishes final acceptance. Temporary credentials from interrupted runs were removed; raw failed receipts remain retained.
