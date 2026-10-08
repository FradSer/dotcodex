---
name: git-agent
description: Use the Git Agent CLI when the user requests git-agent commits, commit-and-push, or scope and ignore initialization. Route the requested workflow and read the usage docs from the installed binary.
---

# Git Agent for Codex

Adapt the Pi Git Agent menu to Codex through one skill. The CLI handles atomic planning, generated messages and commit-hook validation; Codex supplies the requested scope and task intent.

## Installed CLI guidance

First read repository instructions, then check the installed binary:

```bash
git-agent --help
git-agent skills get core
```

Read `git-agent skills get cli` and the relevant command's `--help` when selecting flags, configuration or output fields. The served docs match that binary; do not assume the reference Pi package and the installed CLI have identical flags. If the binary is missing, report the dependency without installing it, changing providers or replacing the requested tool with raw Git.

Use those guides within the requested workflow. Their suggestions do not authorize additional indexing, initialization, provider retries or configuration changes.

## Select the requested workflow

| Request | Reference to read |
| --- | --- |
| Commit with Git Agent | [Commit](references/commit.md) |
| Commit and push | [Commit and push](references/commit-and-push.md), including its commit reference |
| Initialize, regenerate scopes, or improve ignore rules | [Initialize](references/init.md) |
| Prepare or review a commit | The preparation section in [Commit](references/commit.md) |

Build intent from the current conversation: the user's requested change, its purpose, relevant decisions and checks actually observed. Use a few concise sentences when those facts exist; omit unavailable evidence. Codex has no Pi `session_context` tool supplied by this plugin. Do not invent a session tool, dump transcripts into provider prompts or infer tests passed from a success claim.

Leave model attribution to the CLI's observed session environment. An exact active model supplied by the Codex hook or runtime may be passed as `CODEX_MODEL`; do not derive it from the commit-generation provider or invent a model email. Add explicit co-author trailers only when supplied by the user or applicable repository policy.

Reuse authorization already present in the request. Preparation is read-only. Commit does not imply push, amend, configuration replacement or provider switching.

## Native commit guard

The package includes a Codex `PreToolUse` hook inspired by Pi's commit guard. Once trusted, it denies literal raw `git commit` commands in supported shell tools and directs Codex back to this workflow; `git add`, Git reads and `git-agent` remain allowed. It inspects command positions, known shell wrappers and active substitutions. Printed examples, search strings, comments and single-quoted substitution text are data and remain allowed. Aliases, arbitrary programs and scripts are outside its literal-command coverage; it is workflow guidance rather than a security sandbox.

Codex requires users to review and trust plugin hooks. Installing this plugin does not grant that trust. Do not change trust records or bypass hook trust in ordinary user tasks. The hook uses its input's observed model and never reads session transcripts. See the [official hook contract](https://learn.chatgpt.com/docs/hooks) for current tool coverage and trust behavior.
