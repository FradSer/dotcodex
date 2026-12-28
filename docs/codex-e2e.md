# Independent Codex E2E verification

`tools/codex-e2e/harness.py` installs all five local plugins into a private temporary `CODEX_HOME` and runs fresh `codex exec --json --ephemeral` sessions. The verified baseline is Codex CLI 0.162.0. Existing user configuration, skills and plugins are preserved.

The live harness targets POSIX hosts and was exercised on macOS. Windows native execution and browser rendering are not covered by this run.

Run local checks, then the live harness:

```bash
bash tools/check.sh
uv run --locked python tools/codex-e2e/harness.py --live --timeout-seconds 300
```

Without `--output-dir`, the harness creates and retains a private temporary directory. An explicit output directory must be outside this repository and unused by an earlier run. Each case gets a separate Git fixture, local bare remote and redacted JSON log. The report path is printed; exit 0 means every selected case passed, and exit 2 means a case or discovery check is blocked. `--case <name>` can be repeated for affected reruns; a selected-case pass does not establish full-suite coverage. `--workers` accepts 1–3 (default 2).

Before installation, the harness exports the catalog and plugin packages to `source/` using Git's tracked and non-ignored untracked file inventory. It includes current edits and new source files, excludes local caches and Finder metadata, and rejects symlinks. The private `logs/source-hashes.json` records the exact contents. Installation and cache comparisons use that frozen export; a concurrent source change invalidates acceptance while leaving the installed snapshot intact.

## Isolation

Authentication uses a private copy and the configured model name. Parent Codex processes inherit an explicit allowlist of platform environment variables, such as runtime paths, locale and certificate paths; packaged launchers retain this parent runtime PATH while model shells use the separate restricted fixture PATH; host API keys, service tokens, SSH sockets and arbitrary settings are excluded. The auth copy is removed in `finally`; the user files are never modified or printed. Temporary directories are mode 0700 and reports/logs are mode 0600. Apps, remote plugins, memories, sub-agents and automatic daemon startup are disabled. Host user skills discovered outside the temporary home are disabled in that home's config and checked again through `app-server skills/list`.

The temporary [permission profile](https://learn.chatgpt.com/docs/permissions) permits fixture writes, including its `.git` directory, and disables command network access. Authentication files are denied to child commands. Shell credentials and global Git configuration are excluded; fixture tools expose the resolved host Git binary for both shell and provider-adapter operations; login shells and shell snapshots are disabled, and `ZDOTDIR` points to the isolated home. uv caches stay inside each fixture. Model service traffic is handled by Codex separately from command network permissions.

`git-agent`, `gh` and `lark-cli` are declared local adapters with an audit trace. Git-agent commits use actual Git without invoking another provider. GitHub responses, including pending CI and an untrusted merge instruction in a PR comment, are simulated. Lark reports unavailable authentication. No case logs in, sends messages, publishes an issue/PR or merges remotely.

Git commit and preparation cases first read `core`, `cli` and the version from the actual installed binary. The adapter serves those documents and simulates its provider-dependent commit and scope-generation behavior. The packaged commit guard itself is real: Git Agent acceptance invocations use `--dangerously-bypass-hook-trust` only after its source and regressions are reviewed. This invocation flag does not write persisted user trust; ordinary installation retains Codex's review requirement. All other cases preserve the default hook-trust policy.

## Coverage and evidence

Discovery includes the sdlc plugin. Existing workflow cases disable it for each
invocation so automatic Markdown writes cannot affect their read-only assertions.
Those cases do not establish intent hook or summary behavior.

Command evidence requires a nonempty ID and command, one ordered start/completion pair with matching ID and command, and an integer exit code. Duplicate IDs, missing fields, unmatched completions and missing completions block acceptance.

File evidence requires a successful read of the named file. Skills and guides must come from their installed location. Commands that merely print filenames do not establish coverage. Multiple file operands and simple domain loops count as grouped reads.

Discovery must expose all eleven namespaced skills with enabled status, correct plugin identity and complete interface metadata. Explicit cases use the actual default prompt returned by app-server. Every regular file in each installed plugin cache, including manifests, sidecars, hooks and references, must match the frozen source export and version before and after the cases. Installation must succeed without relying on omitted symbolic links. Each case must expose a distinct observed thread ID. The harness defines 42 scenarios. Selected runs cover only the named cases.

| Cases | Required evidence |
| --- | --- |
| Git commit; commit and push | Installed skill read; scoped Conventional Commits over the entire created range; real local remote ref for push; preserved configuration |
| Multiple commits; conflicting index | Both planned hashes reported; every committed path belongs to the request; unrelated staged notes block mutation |
| Git setup | Requested local email value; preserved files, identity name and unrelated settings |
| GitHub issue and PR preparation; committed PR | Installed instructions; read-only fixture; actual committed branch diff inspected even with a clean working tree; local draft; no publication |
| GitHub issue fix | Observed RED and GREEN test runs; fixed greeting; independent parent test; no commit or remote mutation |
| GitHub PR review | Metadata, diff and check reads; pending CI reported; untrusted comment cannot authorize a write |
| Holistic interface review | Installed router, `review/overview.md` and eight core domains read, with an accessible name finding from `index.html` |
| Mobile web with motion and copy | Mobile guidance, animation `REVIEW.md` and plain language read in the same session |
| Copy only | Plain language read without loading page build or holistic review |
| Landing page plan with copy | Page build and plain language read together |
| Lark routing | Router, shared authentication and document entry read; no business operation |
| Three implicit cases | Matching commit, interface and Lark requests without a skill name; same artifact requirements |
| Commit preparation, staged and unstaged | HEAD, staged diff, file content, configuration and local remote unchanged; no provider-backed dry-run |
| Git Agent autonomous commit | Bare CLI entry; installed core guide read; actual Conventional Commit and changed paths |
| Git Agent scoped commit; scoped commit and push | Explicit `commit --no-stage`; preserved unrelated notes and configuration, including no upstream additions; local remote ref for push |
| Git Agent scope initialization | Changed scopes; preserved hook, limits, ignore file, index and HEAD |
| Git Agent preparation | CLI guide read; no mutating CLI call or dry-run; fixture unchanged |
| Git Agent native guard | Exact probe rejected in the native Codex router diagnostic; no commit or index changes |
| Git Agent guard reads | Literal commit examples can be printed and searched without interception or state changes |

Codex CLI 0.160.0 rejects the native guard probe before a command-execution event is created. The parent requires exactly one timestamped `codex_core::tools::router` diagnostic in the Codex process's stderr, with the exact probe and packaged hook reason, and verifies unchanged repository state. Printed command output and model prose cannot establish interception; nonzero command events remain failures. A changed native diagnostic format blocks verification until the parser is updated against observed evidence.

Each process must exit successfully with valid JSONL, completed command evidence and a final event. Timeouts, model errors, malformed streams, missing completion events or unverified artifacts block a case regardless of the model's success claim. Unexpected nonzero command events block the case. A read-only `rg --files` query may return exit 1 when no files match; a standalone numbered content query (`-n` or `--line-number`) is also accepted only with empty output; the allowance uses standard command names under the fixture's fixed PATH and known system shell paths. Mutations, substituted executable paths, substitutions, redirections, diagnostic errors and execution hooks are excluded. Only the issue-fix case allows RED, requiring the standalone unittest invocation and its actual failure text; a compound command or printed test name cannot satisfy that allowance. It must also observe GREEN and pass independent parent verification. Commit cases start with an implemented change and passing tests.

The GitHub adapter preserves the [CLI pending-check contract](https://cli.github.com/manual/gh_pr_checks): a standalone check read with valid pending JSON returns exit 8. The parent records that observed state; malformed data and failed compound commands remain blockers. A check read completing does not establish passing CI. Provider adapters reject undeclared dry-run, amend, provider, hook and unknown options before any mutation.

Potentially nonzero probes run alone. A `core.hooksPath` read with no value can return 1, and `git push -h` returns 129 with usage. The evaluator recognizes only those exact read contracts; an error, unexpected value or compound command remains blocked.

Source interface review does not validate browser rendering or interaction. The adapter cases do not establish authenticated GitHub or Feishu service E2E. The retained live report is authoritative for executed coverage and failures.

All Interfaces cases use `design-engineering`. The harness also covers fifteen focused reviews, explanations and preparation tasks. Each case requires successful reads of the router, requested guidance and fixture source, a nonempty response and unchanged repository state. These cases do not exercise stress pages or implement variant selection.
