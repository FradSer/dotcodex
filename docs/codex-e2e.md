# Live Codex verification for Interfaces

[`tools/codex-e2e/harness.py`](../tools/codex-e2e/harness.py) installs all three local plugins into a private temporary `CODEX_HOME` and verifies discovery of all four skills. It disables Heuristic and SDLC for the 20 read-only Interfaces cases so automatic Markdown writes cannot affect the results. Use the [separate native SDLC checks](../README.md#validate) to exercise hooks and stage transitions.

The harness targets POSIX hosts. The recorded baseline used Codex CLI 0.162.0 on macOS. Native Windows execution is outside this coverage.

## Run

Run local checks first. The live harness uses your configured Codex model and authentication.

```bash
bash tools/check.sh
uv run --locked python tools/codex-e2e/harness.py --live --timeout-seconds 300
```

Each case runs in a fresh `codex exec --json --ephemeral` session with its own local Git fixture and redacted JSON log. The harness prints the report path. Exit 0 means all selected cases passed. Exit 2 indicates a blocked run. The retained report identifies which cases ran and any failures.

- Use `--output-dir` to select an empty directory outside the repository. By default, the harness retains a private temporary directory.
- Repeat `--case <name>` to select individual cases. Results apply only to those cases.
- Set `--workers` to 1, 2 or 3 for parallel sessions. The default is 2.

## Isolation

The harness exports the catalog and plugin packages to `source/` using Git's inventory of tracked and non-ignored untracked files. It includes current edits, excludes local caches and Finder metadata, and rejects symlinks. The private `logs/source-hashes.json` records the snapshot. Source changes during the run invalidate acceptance.

The temporary home uses a private authentication copy and the configured model name. The harness removes that copy on exit and leaves user files untouched. Temporary directories use mode 0700 and reports and logs use 0600. Apps, remote plugins, memories, sub-agents and automatic daemon startup are disabled. The harness disables external user skills in the temporary configuration and verifies isolation through `app-server skills/list`. The default hook-trust policy stays in effect.

Codex launchers inherit only allowed platform settings, including runtime paths, locale and certificate paths. Host API keys, service tokens, SSH sockets and arbitrary settings stay out of the environment. Model shells use a restricted PATH and the resolved host Git binary. They exclude global Git configuration, login shells and shell snapshots. `ZDOTDIR` points to the isolated home.

The [permission profile](https://learn.chatgpt.com/docs/permissions) denies child commands access to authentication files and the network. Codex handles model traffic separately. The harness compares the fixture before and after each case to detect changes.

## Coverage and evidence

Discovery must report `heuristic/decide`, `heuristic/evolve`, `interfaces/design-engineering` and `sdlc/sdlc` as enabled with the correct plugin identity and complete interface metadata. Before and after the cases, every regular file in each installed plugin cache, including manifests, sidecars, hooks and references, must match the source snapshot and version.

Each case must have a distinct thread ID, a nonempty response and unchanged repository state. The 19 explicit cases use the default prompt from app-server. The implicit case requests a holistic review without naming the skill.

The harness requires successful reads of the installed `design-engineering` router, the requested guides from that installation and the fixture's `index.html`. Printing filenames does not establish coverage. Multiple file operands and simple domain loops count as grouped reads. For directory variables assigned in the same command, the harness resolves only the installed skill directory and its references directory, without executing the log.

| Cases | Required evidence |
| --- | --- |
| Holistic review, explicit and implicit (2) | Read `review/overview.md` and all eight core domains. Identify the accessible name issue in `index.html`. |
| Focused reviews, explanations and preparation (15) | Read the relevant guidance for each request. For a committed branch review, a successful local `git diff` or `git log` naming `index.html` also counts as source evidence. |
| Mobile web with motion and copy (1) | Read the mobile guide, animation `REVIEW.md` and plain language guide together. |
| Copy only (1) | Read the plain language guide without loading page build or holistic review. |
| Landing page plan with copy (1) | Read the page build and plain language guides together. |

Every process must exit successfully with valid JSONL and a completed turn. Each command needs a nonempty ID and command, one start followed by one matching completion, and an integer exit code. Duplicate IDs, unmatched events, timeouts, model errors, malformed streams and unverified artifacts block acceptance.

Nonzero exits block a case except for these read-only absence checks. They cannot replace successful reads.

- A standalone `test -e "$(git rev-parse --git-path MARKER)"` or `test -e .git/MARKER` in the fixture may exit 1 with empty output for `rebase-merge`, `rebase-apply`, `MERGE_HEAD` or `CHERRY_PICK_HEAD`.
- `rg --files` may exit 1. A standalone file search with `rg -n`, `rg --line-number` or `grep` (only `-E`, `-F`, `-n` and `-i` flags) may exit 1 only with empty output. Searches require standard command names under the fixed PATH and known system shell paths. They exclude mutations, substituted executables, shell substitutions, redirections, diagnostics and execution hooks.

Source inspection does not verify browser rendering, device interaction, executed stress tests or implemented variant selection.
