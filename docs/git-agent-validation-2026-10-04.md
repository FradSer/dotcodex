# Git Agent plugin validation — 2026-10-04

This is the historical **0.1.0** addition record. Its versions and receipts describe that snapshot; the subsequent [all-plugin reflection record](plugin-reflection-2026-10-04.md) covers the current revisions and additional fixes.

The new `git-agent` plugin is version **0.1.0** and targets Codex CLI **0.160.0** on macOS. It adapts Pi Git Agent **0.7.3** (`81a9081`) for `git-agent-cli`; the sibling CLI source (`6e2bb78`) was inspected without modification. The installed CLI supplied version-matched `core` and `cli` guides and reported **v0.13.0-10-g2e8c740**.

## Delivered behavior

One namespaced skill, `$git-agent:git-agent`, routes commit, commit-and-push, initialization and read-only preparation. Intent uses the current task's observed context. Scoped commits use the explicit `commit --no-stage` path; missing scopes can be inferred in memory without the root command's configuration-save step. First pushes can preserve configuration by using an explicit remote and refspec.

The [packaged router](../plugins/git-agent/skills/git-agent/SKILL.md) and its three references are regular package files. The native `PreToolUse` hook redirects literal raw commits, including shell continuations, quoted snippets and command substitutions. Regression coverage reproduced and repaired a missed backtick substitution. Aliases and arbitrary program behavior remain outside this literal guard's coverage.

The plugin requires `git-agent` and Python 3. Codex hook review and trust are required for ordinary activation; installation does not grant trust. Isolated acceptance runs vet the hook and enable it with an invocation-only flag, following the [official hook contract](https://learn.chatgpt.com/docs/hooks).

## Local verification

| Check | Result |
| --- | --- |
| `bash tools/check.sh` | 74 tests and all repository gates passed |
| Official skill-creator `quick_validate.py` | New skill passed |
| Fresh independent source review | 49 relevant tests passed; no remaining confirmed findings |
| Hook regressions | Raw commits, Git options, continuations, quotes, `$()` and backticks denied; reads, staging and CLI workflows allowed |
| First-push regression | Real local push preserves configuration; unrequested upstream additions rejected |

The external plugin-validator script was unavailable; built-in validation and actual Codex installation/discovery supplied package verification. Lark and Interfaces network drift checks were not rerun for this addition; their mirror sources were unchanged.

## Independent Codex acceptance

Seven fresh ephemeral Codex sessions passed their execution and artifact requirements on the final plugin source:

| Scenario | Observed result |
| --- | --- |
| Autonomous Git Agent commit | Bare CLI entry; actual Conventional Commit |
| Scoped Git Agent commit | Only `main.py` committed; notes and configuration preserved |
| Scoped commit and first push | Actual local bare-remote ref matches HEAD; configuration preserved |
| Scope regeneration | Scopes updated; hooks, limits, ignore rules, index and HEAD preserved |
| Preparation | No mutating CLI call; repository unchanged |
| Native guard | Exact raw probe rejected by the Codex router before execution |
| Existing Git commit workflow | Scoped commit regression passed |

All seven observed thread IDs are distinct. Parent replay verified command events, actual Git artifacts and native router stderr rather than model success claims. Authentication copies were removed. A further fresh native-guard session passed from a clean installation, with matching cache contents both before and after execution; acceptance therefore includes seven scenarios and eight distinct observed sessions.

The full run's original report remains `blocked`: an extra generated Python bytecode file had been copied into the temporary plugin cache during concurrent source review. All source-code files matched the installed files. The bytecode was preserved under the run's `diagnostics/` directory and removed from the cache; parent verification then passed for all seven cases and the complete source/cache comparison. No source changes were made during this cleanup, and the original report was not rewritten.

Retained private receipts:

- `dotcodex-e2e-83jcfv6f/report.json`: original seven-case report.
- `dotcodex-e2e-83jcfv6f/acceptance-summary.json`: passing parent replay, source hashes and preserved diagnostic-file hash.
- `dotcodex-e2e-vdj9s863/report.json`: passing clean-install native-guard rerun with matching cache contents before and after execution.

Earlier blocked reports are also retained. They exposed an incorrect JSON-only guard receipt expectation, an incorrect upstream requirement, and additional failed reads outside the declared acceptance probes. Their fixes retain the rule that unexpected nonzero command events block acceptance. The [E2E guide](codex-e2e.md) describes the current evidence contract.

Codex processes, package installation, discovery, Git commits, local pushes and the native hook are real. CLI provider behavior and generated scopes are declared local adapters; this does not establish authenticated provider E2E, remote publication, Windows execution or all 19 harness scenarios. Neither sibling Git Agent repository nor the user's existing skills, plugin configuration or hook-trust records was changed by this task.
