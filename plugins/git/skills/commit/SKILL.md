---
name: commit
description: Create one scoped conventional Git commit when the user explicitly asks to commit changes.
---

# Create a Git Commit

Use this skill only for a commit request. A request to prepare, draft, inspect, or review a commit is read-only; it must not change the index or create a commit. Do not ask again for authorization that the user already gave in the request or earlier in the same task.

## Preparation / review mode

First read the repository instructions that apply to the changed files, then inspect the scope with:

```bash
git status --short --branch
git diff --stat
git diff --cached --stat
git diff --name-only
git diff --cached --name-only
git branch --show-current
```

Report staged and unstaged paths separately. Do not auto-stage, amend, commit, push, or change configuration in this mode. Do not push from this workflow. If the user wants a generated message and the intended files are already staged, `git-agent commit --dry-run --no-stage --intent "<intent>"` may be used after checking the installed help; otherwise draft from the inspected diff. State which evidence was and was not available.

## Explicit commit mode

1. Resolve the requested file scope from the user’s words and the preflight output. If the scope mixes unrelated changes or cannot be determined safely, stop with the exact paths and ask which set to commit.
2. Check the installed CLI before using optional flags:

   ```bash
   git-agent --help
   git-agent commit --help
   ```

   Use `--no-stage` so the command cannot silently include unrelated working-tree changes. If the request includes unstaged files, stage only those exact paths with `git add -- <path...>` before running the commit.
3. Derive the intent from the user’s request. Do not infer or invent a model identity, co-author address, test result, or repository policy. Pass `--co-author` only when the user or repository policy supplied the exact value; otherwise omit it.
4. Run:

   ```bash
   git-agent commit --no-stage --intent "<intent>"
   ```

   Do not switch providers or retry with `--free` automatically after an authentication error. Report the error and the command the user can choose to run.
5. If `git-agent` is unavailable, use a manual Conventional Commit only because the user explicitly authorized the commit, and only after checking the staged diff. Do not bypass hooks or use `--no-verify`.
6. Verify the real result with `git status --short --branch` and `git show --stat --oneline HEAD`. Report the commit hash, exact committed paths, and checks actually run. Do not imply that tests or CI passed unless their output was observed.

This workflow never pushes. Use `commit-and-push` only when the user explicitly requests both actions.

CLI reference: [CLI reference](../../references/cli.md)
