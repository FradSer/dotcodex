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

Start a new Codex task after installing or updating a plugin so the task loads the current skills.

## Validate

Run the complete local quality gate:

```bash
bash tools/check.sh
```

It validates marketplace consistency, symbolic links, plugin manifests, Python and shell syntax, mirrored-tree transformations, and generated-file hygiene. The same command runs in CI.

## Upstream mirrors

The Lark and Interfaces plugins contain transformed mirrors of upstream skill repositories. Their source revisions and update procedures are documented in [`plugins/lark/SYNC.md`](plugins/lark/SYNC.md) and [`plugins/interfaces/SYNC.md`](plugins/interfaces/SYNC.md). Do not edit derived reference trees without updating the corresponding synchronization workflow.

## Development

- Keep plugin folder names, manifest names, and marketplace names identical.
- Add behavior specifications under `tests/features/` before changing behavior.
- Add regression checks to `tests/test_repository_quality.py` for repository-wide invariants.
- Run `bash tools/check.sh` and inspect `git diff --check` before delivery.

This repository is licensed under the [MIT License](LICENSE). Mirrored upstream material remains subject to its upstream license and attribution.
