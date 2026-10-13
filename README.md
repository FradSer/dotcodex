# Frad's Codex plugins

A local Codex marketplace containing focused Git, Git Agent, GitHub, interface-design, and Lark/Feishu workflow skills.

## Plugins

| Plugin | Purpose | Skills |
| --- | --- | --- |
| `git` | Conventional commits, push workflows, and repository setup | `commit`, `commit-and-push`, `setup` |
| `git-agent` | Git Agent atomic commit, push and init workflows with a native commit guard | `git-agent` |
| `github` | Issue and pull-request workflows with validation gates | `create-issues`, `resolve-issues`, `create-pr`, `review-pr` |
| `interfaces` | Interface quality and design engineering taste | `design-engineering` (Jakub and Emil reference workflows) |
| `lark` | Router for Lark/Feishu CLI workflows | `lark` |

The marketplace definition is [`.agents/plugins/marketplace.json`](.agents/plugins/marketplace.json). Each plugin owns its manifest under `plugins/<name>/.codex-plugin/plugin.json`.

The current compatibility baseline is **Codex CLI 0.162.0** (2026-10-09), checked against the [official changelog](https://learn.chatgpt.com/docs/changelog), [plugin documentation](https://developers.openai.com/plugins/build/plugins) and [skill metadata reference](https://learn.chatgpt.com/docs/build-skills). Each of the ten skills includes `agents/openai.yaml` with its display metadata, prompt and invocation policy. Commit, Git Agent, Lark routing and interface guidance may match requests implicitly; specialized interface modes run only when requested; other repository workflows require explicit invocation. Preparing or reviewing a workflow preserves its state until the user requests execution.

## Install locally

From a clone of this repository:

```bash
codex plugin marketplace add "$PWD"
codex plugin add git@frad-dotcodex
codex plugin add git-agent@frad-dotcodex
codex plugin add github@frad-dotcodex
codex plugin add interfaces@frad-dotcodex
codex plugin add lark@frad-dotcodex
```

The Lark plugin requires an authenticated `lark-cli` for operations against Lark or Feishu. GitHub workflows require GitHub CLI authentication when they interact with GitHub.

Installation uses `ON_USE` authentication policy: CLI authentication is checked when a service operation is requested. Git workflows use `git-agent` when available and standard Git as a scoped fallback only when applicable hooks permit it. PR polling additionally requires `jq` and `uv`.

Start a new Codex task after installing or updating a plugin so the task loads the current skills.

The Git Agent plugin adapts the sibling `pi-git-agent` menu for `git-agent-cli` and requires `git-agent` on PATH. Use `$git-agent:git-agent` for commit, commit-and-push, preparation or initialization; [the router](plugins/git-agent/skills/git-agent/SKILL.md) reads version-matched documentation from the CLI. Its Python 3 commit guard becomes active only after Codex hook trust review. Installation does not change trust records, and the hook does not provide Pi's native menu or session-context tool.

## Validate

Run the complete local quality gate:

```bash
bash tools/check.sh
```

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and Python 3.11 or later first. The check command uses the committed `uv.lock` to install its validation dependencies. It validates marketplace consistency, installable resource paths, plugin manifests, skill metadata, Python and shell syntax, mirrored-tree transformations, and generated-file hygiene. The same command runs in CI. Shared files use direct package-relative references because Codex 0.160.0 omits symbolic links from plugin caches.

Run independent real Codex sessions after local checks:

```bash
uv run --locked python tools/codex-e2e/harness.py --live --timeout-seconds 300
```

The harness freezes current plugin sources without local caches, installs all five plugins into a private temporary Codex home, verifies cached resources and app-server discovery, and runs the selected workflows in fresh sessions. It retains the report and logs outside the repository. Git commits and local pushes are real; GitHub responses, Lark authentication and git-agent provider behavior are local adapters. The [E2E guide](docs/codex-e2e.md) defines the exact coverage and evidence rules.

The [2026-10-09 validation record](docs/codex-validation-2026-10-09.md) records the latest CLI, upstream refresh and independent rerun.
The [2026-10-03–04 validation record](docs/codex-validation-2026-10-03.md) records the changes, checks and coverage limits.
The [Git Agent addition record](docs/git-agent-validation-2026-10-04.md) records its separate source review and independent acceptance.
The [all-plugin reflection record](docs/plugin-reflection-2026-10-04.md) records the preceding cross-plugin repairs and their acceptance snapshot.
The [complete Interfaces record](docs/interfaces-validation-2026-10-04.md) records the historical 11-skill inclusion and its separate verification.
The [single-router and rendered-test record](docs/interfaces-router-validation-2026-10-04.md) records the single-router architecture before the design engineering merge.
The [combined design engineering record](docs/interfaces-design-engineering-validation-2026-10-04.md) covers the current upgrade.

## Upstream mirrors

The Lark and Interfaces plugins contain transformed mirrors of upstream skill repositories. Their source revisions and update procedures are documented in [`plugins/lark/SYNC.md`](plugins/lark/SYNC.md) and [`plugins/interfaces/SYNC.md`](plugins/interfaces/SYNC.md). Do not edit derived reference trees without updating the corresponding synchronization workflow.

## Development

- Keep plugin folder names, manifest names, and marketplace names identical.
- Add behavior specifications under `tests/features/` before changing behavior.
- Add regression checks to `tests/test_repository_quality.py` for repository-wide invariants.
- Run `bash tools/check.sh` and inspect `git diff --check` before delivery.

This repository is licensed under the [MIT License](LICENSE). Mirrored upstream material remains subject to its upstream license and attribution.

Interfaces combines [Jakub Krehel’s interface quality workflows](https://github.com/jakubkrehel/skills)
with [Emil Kowalski’s design engineering](https://github.com/emilkowalski/skills)
through one `design-engineering` skill. Taste guides design decisions; accessibility,
content resilience and interaction correctness constrain them. Both upstreams are
maintained as reference packs by the same sync script.
