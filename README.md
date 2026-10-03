# Frad's Codex plugins

A local Codex marketplace containing focused Git, GitHub, interface-design, and Lark/Feishu workflow skills.

## Plugins

| Plugin | Purpose | Skills |
| --- | --- | --- |
| `git` | Conventional commits, push workflows, and repository setup | `commit`, `commit-and-push`, `setup` |
| `github` | Issue and pull-request workflows with validation gates | `create-issues`, `resolve-issues`, `create-pr`, `review-pr` |
| `interfaces` | Interface quality guidance | `better-interface` |
| `lark` | Router for Lark/Feishu CLI workflows | `lark` |

The marketplace definition is [`.agents/plugins/marketplace.json`](.agents/plugins/marketplace.json). Each plugin owns its manifest under `plugins/<name>/.codex-plugin/plugin.json`.

The current compatibility baseline is **Codex CLI 0.160.0** (2026-10-04), checked against the [official changelog](https://learn.chatgpt.com/docs/changelog), [plugin documentation](https://developers.openai.com/plugins/build/plugins) and [skill metadata reference](https://learn.chatgpt.com/docs/build-skills). Each of the nine skills includes `agents/openai.yaml` with its display metadata, prompt and invocation policy. Commit, Lark routing and interface guidance may match requests implicitly; other workflows require explicit invocation. Preparing or reviewing a workflow preserves its state until the user requests execution.

## Install locally

From a clone of this repository:

```bash
codex plugin marketplace add "$PWD"
codex plugin add git@frad-dotcodex
codex plugin add github@frad-dotcodex
codex plugin add interfaces@frad-dotcodex
codex plugin add lark@frad-dotcodex
```

The Lark plugin requires an authenticated `lark-cli` for operations against Lark or Feishu. GitHub workflows require GitHub CLI authentication when they interact with GitHub.

Installation uses `ON_USE` authentication policy: CLI authentication is checked when a service operation is requested. Git workflows use `git-agent` when available and standard Git as a scoped fallback. PR polling additionally requires `jq` and `uv`.

Start a new Codex task after installing or updating a plugin so the task loads the current skills.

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

The harness installs all four plugins into a private temporary Codex home, verifies cached resources and app-server discovery, and runs each skill in a fresh session. It retains the report and logs outside the repository. Git commits and local pushes are real; GitHub responses and Lark authentication are local service adapters. The [E2E guide](docs/codex-e2e.md) defines the exact coverage and evidence rules.

The [2026-10-03–04 validation record](docs/codex-validation-2026-10-03.md) records the changes, checks and coverage limits.

## Upstream mirrors

The Lark and Interfaces plugins contain transformed mirrors of upstream skill repositories. Their source revisions and update procedures are documented in [`plugins/lark/SYNC.md`](plugins/lark/SYNC.md) and [`plugins/interfaces/SYNC.md`](plugins/interfaces/SYNC.md). Do not edit derived reference trees without updating the corresponding synchronization workflow.

## Development

- Keep plugin folder names, manifest names, and marketplace names identical.
- Add behavior specifications under `tests/features/` before changing behavior.
- Add regression checks to `tests/test_repository_quality.py` for repository-wide invariants.
- Run `bash tools/check.sh` and inspect `git diff --check` before delivery.

This repository is licensed under the [MIT License](LICENSE). Mirrored upstream material remains subject to its upstream license and attribution.
