# Codex plugin validation — 2026-10-03–04

This audit covers this repository's four plugins and nine discoverable skills. The baseline is Codex CLI **0.160.0**, verified against the [official changelog](https://learn.chatgpt.com/docs/changelog) and exercised on macOS.

| Plugin | Version | Discoverable skills |
| --- | --- | --- |
| Git | 0.6.0 | commit, commit-and-push, setup |
| GitHub | 0.8.0 | create-issues, create-pr, resolve-issues, review-pr |
| Interfaces | 1.1.0 | better-interface |
| Lark | 1.1.0 | lark |

## Changes

- Added current Codex interface metadata and namespaced default prompts for all nine skills. Commit, Interfaces and Lark support implicit matching; the remaining workflows require explicit invocation. Service authentication is checked on use.
- Scoped Git/GitHub execution to the requested paths and actions, retained read-only preparation, reused supplied authorization, checked real CLI flags, and removed invented model identities and unobserved CI claims.
- Replaced 18 symbolic reference links with direct package-relative links after reproducing their omission from real Codex plugin caches.
- Refreshed the Lark mirror from `larksuite/cli@7beffb0` and Interfaces from `jakubkrehel/skills@267330e`. The local routers and sidecars are preserved. Recursive entry conversion, relative links, Markdown fences and backup retention have regression coverage. See [Lark sync provenance](../plugins/lark/SYNC.md) and [Interfaces sync provenance](../plugins/interfaces/SYNC.md).
- Bounded PR polling and each GitHub subprocess, retained failed API windows, returned deadline exit 124 with observed CI state, and carried check links through rerun deduplication.
- Added locked uv dependencies, CI setup, package validation and a real independent Codex harness. Its environment excludes host credentials; its private receipts and auth-copy cleanup have regression coverage.

## Local verification

| Check | Result |
| --- | --- |
| `bash tools/check.sh` | 61 tests and all repository gates passed |
| Official skill-creator `quick_validate.py` | All nine skills passed |
| ShellCheck 0.11.0 | All four repository shell scripts passed |
| Lark Slides helper tests | 232 upstream tests passed |
| Lark and Interfaces network `--check` | Both mirrors matched their current upstream snapshot |
| Independent source review | All seven reported findings were repaired and rechecked; no new confirmed blockers |

The external plugin-validator script was unavailable. The built-in validator and real Codex installation/discovery provide the recorded package checks. The independent reviewer inspected source/diffs, ran focused regressions and inspected the prior completed live report; it did not initiate an additional model run or rerun network checks.

## Independent Codex verification

The [E2E guide](codex-e2e.md) defines all 13 cases, including the nine explicit workflows, three implicit invocations and read-only commit preparation. Each case uses a fresh ephemeral session and a separate fixture. Parent checks verify actual artifacts, distinct thread IDs and every installed package file before and after execution.

All 13 scenarios are verified on the final plugin snapshot. The last complete run recorded 12 passes and one blocked implicit-interface case: its read-only `rg --files` query found no build configuration and returned the documented no-match status 1, which the evaluator misclassified. A RED/GREEN regression narrowed that allowance to known read-only command syntax, including negative cases for substituted executables, mutations and actual errors. A fresh independent Codex rerun of the affected case passed. The final 13 accepted cases have distinct observed thread IDs; the full run and rerun account for 14 observed sessions. Both installed caches match all 641 current plugin files, and their temporary auth copies were removed.

The original full report remains `blocked` and is retained unchanged. This acceptance combines its 12 passing cases with the new affected-case pass; it is not a claim that the final full invocation passed uninterrupted. The private receipts are:

- Original full run: `dotcodex-e2e-6k6px6ko/report.json`.
- Fresh affected rerun: `dotcodex-e2e-_m_4zvbn/report.json`.
- Final parent verification, log/report hashes and source snapshot: `dotcodex-e2e-_m_4zvbn/acceptance-summary.json`.

The final evaluator replay and parent artifact checks passed for all 13 accepted cases. The independent reviewer also confirmed the no-match guard and the combined acceptance.

Git commits, local bare-remote pushes, Codex processes, plugin installation and discovery are real. GitHub responses, unavailable Feishu authentication and the git-agent provider are declared local adapters. This verification does not establish authenticated cloud-service writes, all 28 Lark business workflows, browser rendering or Windows native E2E.
