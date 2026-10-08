# Plugin reflection and repairs — 2026-10-04

This review covers the marketplace's five plugins and ten discoverable skills against the installed **Codex CLI 0.160.0**. It includes manifests, invocation metadata, routers, locally owned workflow references, the native Git Agent hook, mirror consistency and the independent acceptance harness. The mirror domain references were checked through their source transformations and relevant tests; this is not a line-by-line semantic review of every upstream reference.

The compatibility check used the [official Codex changelog](https://learn.chatgpt.com/docs/changelog), [plugin packaging documentation](https://developers.openai.com/plugins/build/plugins) and [hook contract](https://learn.chatgpt.com/docs/hooks). Existing `.codex-plugin/plugin.json` manifests and invocation preferences were preserved.

## Reviewed packages

| Plugin | Current version | Result |
| --- | --- | --- |
| Git | 0.6.1 | Repaired preparation, scope, commit-range and push verification |
| GitHub | 0.8.1 | Repaired issue/PR inspection, review polling and merge readiness |
| Git Agent | 0.1.1 | Repaired literal-command classification and complete commit verification |
| Interfaces | 1.1.0 | Router, metadata and mirror checked; no confirmed repair needed |
| Lark | 1.1.0 | Router, authentication boundaries, metadata and mirror checked; no confirmed repair needed |

The Git Agent addition was already present as uncommitted work. Its [0.1.0 validation record](git-agent-validation-2026-10-04.md) remains a historical snapshot; this record describes the subsequent revisions. Sibling Git Agent repositories were inspected without modification.

## Confirmed problems and fixes

- **Read-only commit preparation:** `git-agent commit --dry-run --no-stage` can restage planned groups, generate scopes, run hooks and call a provider. Git preparation now drafts from the inspected diff and preserves staged state.
- **Commit scope and partial results:** unrelated staged paths must be resolved before execution. Verification covers every commit from the initial HEAD, including partial commits after a CLI failure, rather than inspecting only the final commit. First pushes use an explicit destination and preserve configuration when requested; every published commit is inspected.
- **GitHub source and head evidence:** issue templates come from the target repository's files or contents API; issue lists are bounded duplicate candidates. PR preparation inspects the committed base-to-head range even with a clean working tree. Review evidence records the PR head and attaches the actual PR when supported. Merging refreshes readiness and uses `--match-head-commit`; queue behavior requires appropriate authorization and observed queued/merged results. See the [GitHub merge contract](https://cli.github.com/manual/gh_pr_merge).
- **Review polling:** quoting the internal response marker cannot suppress reviewer feedback. Deduplication uses comment identities. Check arrays must contain valid names, bucket values and link types; malformed items remain unverified. Pending and failed check reads preserve the [GitHub CLI exit contract](https://cli.github.com/manual/gh_pr_checks).
- **Native guard:** printed examples, search arguments and quoted substitution text remain readable, while actual command positions, known shell wrappers and active substitutions are checked. Wrapper lookup flags are evaluated before the Git subcommand, so `command git commit -v` remains blocked and `command -pv git` remains a lookup. This is a literal workflow guard; aliases and arbitrary program behavior are outside its coverage.
- **Acceptance evidence:** installation uses an immutable export of current tracked and non-ignored untracked plugin sources, excluding local caches and symlinks. Hash receipts and before/after cache checks identify source drift. Command events require unique IDs, matching ordered start/completion pairs, command text and integer exit codes. Declared standalone absence, help and pending-check results are distinguished from failures; compound commands and malformed events remain blockers. The CI classifier also rejects empty names and malformed links; all 24 accepted sessions passed replay under that final stricter schema.
- **Fixture fidelity:** every Git commit workflow can read the actual installed CLI's version-matched `core` and `cli` documents. Adapter help names those documents separately. Adapters reject undeclared mutation flags. Only the issue-fix case intentionally runs a failing regression; preparation and existing-change cases declare source inspection or current passing tests.

Each behavior repair has Given/When/Then scenarios and regression coverage. Regressions reproduced the original problems before the fixes, including invalid CI items, malformed event pairs, guard option placement and missing adapter guidance.

## Verification

| Check | Result |
| --- | --- |
| `bash tools/check.sh` | 92 tests, manifests, metadata, package references, Python/shell syntax, mirror transformations and whitespace passed |
| Lark Slides upstream tests | 232 passed |
| Official skill-creator `quick_validate.py` | All ten discoverable skills passed |
| Lark and Interfaces network drift checks | Both passed with no upstream drift |
| Independent source review | Three reported findings repaired; additional wrapper and adapter fixes rechecked; final 68 affected tests and targeted guard reproductions passed; no remaining confirmed findings |
| Documentation references | Local links resolved |
| Final independent Codex E2E | All 24 scenarios accepted through the full run plus two fresh targeted reruns on identical plugin sources |

The external Codex plugin-validator script and ShellCheck were unavailable in this environment. Built-in manifest validation, Bash syntax checks and real installation/discovery were used; this record does not claim those optional tools ran.

The final acceptance uses **26 distinct fresh Codex sessions**, with **24 distinct accepted sessions** and **426 observed command start/completion pairs**. Parent replay re-evaluated their JSONL and actual fixture artifacts. All three installations exposed the ten skills, every cached plugin file matched its frozen source before and after execution, and the **648-file** source hashes matched across the runs and the current repository. Private receipt permissions were checked and every temporary authentication copy was removed.

Retained private receipts are under `/var/folders/vn/whfnt01d4b19zg44txbtznbc0000gn/T/`:

| Receipt | Exact result |
| --- | --- |
| `dotcodex-e2e-efaexiqx/report.json` | Original full run: 22 passed, two blocked; source unchanged and cache checks passed |
| `dotcodex-e2e-jn57hdqx/report.json` | Issue preparation passed after adding the missing read-only label adapter |
| `dotcodex-e2e-1x2aulj_/report.json` | Staged preparation passed with an explicit source-only request excluding test execution |
| `dotcodex-e2e-efaexiqx/acceptance-summary.json` | Parent replay: all 24 scenarios accepted; source, cache, protocol, artifact and session checks passed |

The full run's original `blocked` status was not rewritten. Its two failures remain visible: a supported label read was missing from the fixture, and staged preparation ran an undeclared failing baseline. The corresponding fresh reruns close those scenarios; this is combined acceptance, not a claim that the original full run was entirely green.

Earlier blocked reports are retained without rewriting their status. `dotcodex-e2e-7mv66c6k/report.json` recorded 18 passing cases and six blocked command classifications. The next run, `dotcodex-e2e-p4jtc7c1/report.json`, recorded 19 passing cases and five blocked cases, exposing missing adapter guidance and undeclared failing baseline probes. Its source-change gate also correctly detected the concurrent guard correction. Both runs observed 24 distinct threads, matching installed caches, and removed their authentication copies. These reports are diagnostic evidence, not final acceptance.

The live sessions use real Codex installation, discovery, commands, native hooks, Git commits and local bare-remote pushes. GitHub service responses, unavailable Lark authentication and Git Agent provider behavior are declared local adapters. They do not establish authenticated GitHub/Feishu/provider E2E, browser rendering, remote publication or Windows execution.
