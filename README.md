# Frad's Codex plugins

A local Codex marketplace containing focused Git, Git Agent, GitHub, SDLC, interface-design, and Lark/Feishu workflow skills.

## Plugins

| Plugin | Purpose | Skills |
| --- | --- | --- |
| `git` | Conventional commits, push workflows, and repository setup | `commit`, `commit-and-push`, `setup` |
| `git-agent` | Git Agent atomic commit, push and init workflows with a native commit guard | `git-agent` |
| `github` | Issue and pull-request workflows with validation gates | `create-issues`, `resolve-issues`, `create-pr`, `review-pr` |
| `sdlc` | Intent-to-maintain SDLC with artifact and approval gates | `sdlc` |
| `interfaces` | Interface quality, motion, imagery and design engineering taste | `design-engineering` (Jakub, Emil and design taste reference workflows) |
| `lark` | Router for Lark/Feishu CLI workflows | `lark` |

The marketplace definition is [`.agents/plugins/marketplace.json`](.agents/plugins/marketplace.json). Each plugin owns its manifest under `plugins/<name>/.codex-plugin/plugin.json`.

The validated compatibility baseline is **Codex CLI 0.162.0** (released 2026-10-08, validated 2026-10-09), checked against the [official changelog](https://learn.chatgpt.com/docs/changelog), [plugin documentation](https://developers.openai.com/plugins/build/plugins) and [skill metadata reference](https://learn.chatgpt.com/docs/build-skills). The SDLC intent checks below ran on the newer Codex CLI 0.163.0 (2026-10-15). Each of the eleven skills includes `agents/openai.yaml` with its display metadata, prompt and invocation policy. Commit, Git Agent, SDLC, Lark routing and interface guidance may match requests implicitly; specialized interface modes run only when requested; other repository workflows require explicit invocation. Preparing or reviewing a workflow preserves its state until the user requests execution.

## Install locally

From a clone of this repository:

```bash
codex plugin marketplace add "$PWD"
codex plugin add git@frad-dotcodex
codex plugin add git-agent@frad-dotcodex
codex plugin add github@frad-dotcodex
codex plugin add sdlc@frad-dotcodex
codex plugin add interfaces@frad-dotcodex
codex plugin add lark@frad-dotcodex
```

The Lark plugin requires an authenticated `lark-cli` for operations against Lark or Feishu. GitHub workflows require GitHub CLI authentication when they interact with GitHub.

Installation uses `ON_USE` authentication policy: CLI authentication is checked when a service operation is requested. Git workflows use `git-agent` when available and standard Git as a scoped fallback only when applicable hooks permit it. PR polling additionally requires `jq` and `uv`.

Start a new Codex task after installing or updating a plugin so the task loads the current skills.

The Git Agent plugin adapts the sibling `pi-git-agent` menu for `git-agent-cli` and requires `git-agent` on PATH. Use `$git-agent:git-agent` for commit, commit-and-push, preparation or initialization; [the router](plugins/git-agent/skills/git-agent/SKILL.md) reads version-matched documentation from the CLI. Its Python 3 commit guard becomes active only after Codex hook trust review. Installation does not change trust records, and the hook does not provide Pi's native menu or session-context tool.

### SDLC, intent and handoff

The `sdlc` plugin uses `UserPromptSubmit`, `PreToolUse`, `Stop`, and `Interrupt` from the [Codex hooks API](https://learn.chatgpt.com/docs/hooks).
After installation, review and trust its hooks in Codex, then start a new task.
It needs Python 3.11+ and Git on macOS or Linux. Local capture needs no service.
Full stage progression uses the organization's approval, evaluation, review and
deployment adapters; missing integration blocks the relevant stage.

The [full playbook](plugins/sdlc/skills/sdlc/references/playbook.md) covers all six
course stages. The [engine contract](plugins/sdlc/skills/sdlc/references/commands.md)
describes initialization, stage transitions, immutable digest-bound approvals,
checks, historical-task evaluations, independent review, gated release and rollback,
and deterministic metric-to-intent feedback. Start with the existing artifacts:

```bash
python3 plugins/sdlc/skills/sdlc/scripts/sdlc.py init --cwd /path/to/worktree
python3 plugins/sdlc/skills/sdlc/scripts/sdlc.py status --cwd /path/to/worktree
```

The engine does not create approvals. Set a protected external `SDLC_POLICY_FILE`
and configure actual project checks and an independent evaluation suite before
advancing. Use a separate worktree per task. Source changes invalidate prior
verification; archive a completed task before starting the next one in the same
worktree. The native edit guard checks planning-stage writes and release-tool
routing. Shell and alternate write routes still need CI, managed permissions and
service-side approval enforcement. These local checks are not a process sandbox.

Task documents and engine state live in the global SDLC home under `~/.sdlc`
(`SDLC_HOME` overrides it), as described in
[the control-plane note](docs/sdlc-global-markdown-control-plane.md); the worktree
holds product code only. For each prompt, the hook appends the user's original text
to `INTENT.md` in the task's global record and refreshes the lifecycle checkpoint in
`HANDOFF.md` there. Subdirectory sessions resolve the same Git worktree root and
therefore the same task record. Outside Git, hooks keep their directory-scoped
behavior. Parallel sessions in separate worktrees have independent records, locks,
approvals and receipts. `init` reports legacy worktree documents in
`preservedArtifacts`, imports them into the new record without modifying them, and
requires their summaries to be refreshed for the new task.
Native edit guards retain the tool's relative paths and reject writes into other
worktrees at every stage; shell commands still require host-side controls. Text with
carriage returns uses a JSON string to preserve its original characters safely.
The hook injects the [intent workflow](plugins/sdlc/skills/sdlc/SKILL.md) so the
model updates the intent before implementation and maintains one current handoff. The summary follows the
[Capture as intent.md lesson](https://academy.claude.com/courses/ai-native-sdlc-playbook/capture-intent):
problem, requested outcome, affected users and systems, constraints, and open questions.
The [required template](plugins/sdlc/skills/sdlc/assets/INTENT.md) fixes the format:
`# Intent: <title>`, an `Author: <author>. Status: draft.` line, then exactly those
five English section headings. The title and section bodies use the user's language.
Unknown authors use `Not provided`. Source requests remain in collapsed details
blocks after the five sections. Older bullet summaries are converted in place.
The draft remains subject to the user's corrections. Follow-ups retain prior sources.
Isolated task checks on Codex CLI 0.163.0 verified both a new draft with an unknown
author and an older bullet summary with a supplied author. Both retained the source
requests and used the five required headings. The E2E scenarios disable this plugin,
so they do not establish intent hook or summary behavior.

The handoff contract is mandatory: the model must read `HANDOFF.md` and `INTENT.md`
before task work, refresh the current state at task start, and update it before the
final response, a planned pause, or a transfer to another agent. It must checkpoint
meaningful progress during the task. [HANDOFF.md](plugins/sdlc/skills/sdlc/assets/HANDOFF.md)
links to `INTENT.md` instead of repeating requirements. It contains only the latest
state, execution decisions, verification results, blockers and concrete next steps,
within 200 lines. The model replaces stale entries rather than appending a journal.

The hooks replace one lifecycle block at task start, stop, or interruption. They
preserve the model's progress summary and do not copy final responses into the
handoff. Interrupt marks unfinished work without resuming the task. An unexpected
interruption cannot run model work in advance; the last progress checkpoint remains.
A stopped turn does not establish task completion. Hook behavior follows the
[Codex interruption contract](https://learn.chatgpt.com/docs/hooks#interrupt).

Hook file updates are locked; source requests are deduplicated by session, turn,
event and content. Existing content is retained; symbolic links, hard links, and
special files are rejected. These locks do not cover model edits; re-read before
editing when another session can write the files, and use separate worktrees for
parallel tasks. Hooks make no model or transcript calls.

For existing workspaces, the model must read any legacy `CONTEXT.md` with relevant
progress and transfer only current decisions, evidence, blockers and next steps.
The plugin stops writing that file and preserves it unless removal is authorized.

Prompt source text stays local in `INTENT.md`; review it before sharing. Installing
the plugin does not enable hook trust, modify `AGENTS.md`, or commit files. Automatic
recording depends on the host emitting and trusting the configured events. A crash
can prevent the final checkpoint. Hooks do not verify the quality of model summaries.
Without hooks, explicitly invoke `$sdlc:sdlc` to maintain the files through the model.

## Validate

Run the complete local quality gate:

```bash
bash tools/check.sh
```

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and Python 3.11 or later first. The check command uses the committed `uv.lock` to install its validation dependencies. It validates marketplace consistency, installable resource paths, plugin manifests, skill metadata, Python lint and format (ruff), shell syntax, mirrored-tree transformations, and generated-file hygiene. The same command runs in CI. Shared files use direct package-relative references because Codex 0.160.0 omits symbolic links from plugin caches.

Run independent real Codex sessions after local checks:

```bash
uv run --locked python tools/codex-e2e/harness.py --live --timeout-seconds 300
```

The harness freezes current plugin sources without local caches, installs all six plugins into a private temporary Codex home, verifies cached resources and app-server discovery, and runs the selected workflows in fresh sessions. It retains the report and logs outside the repository. Git commits and local pushes are real; GitHub responses, Lark authentication and git-agent provider behavior are local adapters. The [E2E guide](docs/codex-e2e.md) defines the exact coverage and evidence rules.

The [2026-10-09 validation record](docs/codex-validation-2026-10-09.md) records the validated CLI, upstream refresh and independent rerun for the five plugins and ten skills that existed at that date.
The [2026-10-03–04 validation record](docs/codex-validation-2026-10-03.md) records the changes, checks and coverage limits.
The [Git Agent addition record](docs/git-agent-validation-2026-10-04.md) records its separate source review and independent acceptance.
The [all-plugin reflection record](docs/plugin-reflection-2026-10-04.md) records the preceding cross-plugin repairs and their acceptance snapshot.
The [complete Interfaces record](docs/interfaces-validation-2026-10-04.md) records the historical 11-skill inclusion and its separate verification.
The [single-router and rendered-test record](docs/interfaces-router-validation-2026-10-04.md) records the single-router architecture before the design engineering merge.
The [combined design engineering record](docs/interfaces-design-engineering-validation-2026-10-04.md) covers the design engineering merge.
The SDLC plugin has CLI stage-engine and hook-protocol regression coverage.
`tests/test_sdlc_properties.py` adds randomized invariants for the metric
classifier, the lifecycle checkpoint and the stage machine.
Run its isolated native acceptance with `uv run --locked python tools/sdlc-e2e.py
--output /tmp/sdlc-native-evidence` (one command on one line). This uses Codex
0.163.0 with a loopback scripted Responses provider, real hooks and real commands;
it does not prove real-model judgment or production integrations. Pull requests
that change `plugins/sdlc/` run the same command in CI and upload its evidence.
After changing
hook definitions, review their new trust hashes in Codex. Portable engine, template
and reference updates are copied to Pi with
`python3 plugins/sdlc/tools/sync-pi.py /path/to/pi-packages/packages/sdlc`;
append `--check` to verify alignment without writing.

Run the source-only Linux Docker checks for both hosts with:

```bash
python3 tools/sdlc-docker/verify.py --pi-repo /path/to/pi-packages --output /tmp/sdlc-docker-evidence
```

The runner installs fresh Linux dependencies and fixed CLI versions, including the
pi repository's bun toolchain. It mounts
only the evidence folder, runs as a non-root user with no external network and a
read-only root filesystem, and uses an executable temporary work area for native
CLI and adapter scripts. It does not copy host credentials or dependency trees.
The report includes source hashes, image identity, runtime versions and each
check's exit code. Scripted providers prove execution paths, not model judgment.
 Its hook behavior is covered by [tests/features/sdlc.feature](tests/features/sdlc.feature) and [tests/test_sdlc_plugin.py](tests/test_sdlc_plugin.py).

## Upstream mirrors

The Lark and Interfaces plugins contain transformed mirrors of upstream skill repositories. Their source revisions and update procedures are documented in [`plugins/lark/SYNC.md`](plugins/lark/SYNC.md) and [`plugins/interfaces/SYNC.md`](plugins/interfaces/SYNC.md). Do not edit derived reference trees without updating the corresponding synchronization workflow.

## Development

- Keep plugin folder names, manifest names, and marketplace names identical.
- Add behavior specifications under `tests/features/` before changing behavior.
- Add regression checks to `tests/test_repository_quality.py` for repository-wide invariants.
- Run `bash tools/check.sh` and inspect `git diff --check` before delivery.
- Format Python with `uv run --locked ruff format .`; mirrored Lark and Interfaces trees are excluded because their sync scripts own their format.

This repository is licensed under the [MIT License](LICENSE). Mirrored upstream material remains subject to its upstream license and attribution.

Interfaces combines [Jakub Krehel’s interface quality workflows](https://github.com/jakubkrehel/skills)
with [Emil Kowalski’s design engineering](https://github.com/emilkowalski/skills)
through one `design-engineering` skill. Taste guides design decisions; accessibility,
content resilience and interaction correctness constrain them. Both upstreams are
maintained as reference packs by the same sync script.
