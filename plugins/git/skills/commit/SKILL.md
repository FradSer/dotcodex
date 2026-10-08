---
name: commit
description: Create scoped conventional Git commits when the user explicitly asks to commit changes.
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

Report staged and unstaged paths separately. Do not auto-stage, amend, commit, push, or change configuration in this mode. Do not push from this workflow. Draft the intent and message from the inspected diff, including already staged changes. Do not use CLI `--dry-run`: planning can restage groups, generate scopes and run hooks without creating a commit. Preparation does not authorize a provider call. State which evidence was and was not available.

## Explicit commit mode

1. Resolve the requested file scope from the user’s words and the preflight output. If unrelated paths are already staged, resolve the index conflict before running; do not silently unstage another task's work or include it in the commit. If the scope cannot be isolated safely, stop with the exact paths and the decision needed. Capture the initial HEAD before mutation; for an unborn branch, record that no initial commit exists.
2. Check the installed CLI before using optional flags:

   ```bash
   git-agent --help
   git-agent commit --help
   ```

   Use `--no-stage` to restrict the input to the index; planning may still restage individual groups. If the request includes unstaged files, stage only those exact paths with `git add -- <path...>` before running the commit. Inspect configured hooks for additional effects and keep them enabled.
3. Derive the intent from the user’s request. Do not infer or invent a model identity, co-author address, test result, or repository policy. Pass `--co-author` only when the user or repository policy supplied the exact value; otherwise omit it.
4. Run:

   ```bash
   git-agent commit --no-stage --intent "<intent>"
   ```

   Do not switch providers or retry with `--free` automatically after an authentication error. Report the error and the command the user can choose to run.
5. If `git-agent` is unavailable, use a manual Conventional Commit only because the user explicitly authorized the commit, and only after checking the staged diff and applicable hooks. If an active hook requires Git Agent, report that dependency; do not bypass it or use `--no-verify`.
6. The CLI may produce several commits. Verify the full result with `git status --short --branch`, `git log --oneline <initial-head>..HEAD`, `git diff --name-status <initial-head> HEAD` and the per-commit paths. Replace placeholders with observed refs. On an unborn branch, inspect all newly created commits including the root with `git log --oneline` and `git show --root --stat <hash>`. Report every created hash, exact committed paths, and checks actually run. If the CLI fails, inspect and report any partial commits or index changes before deciding whether a retry is safe. Do not imply that tests or CI passed unless their output was observed.

This workflow never pushes. Use `commit-and-push` only when the user explicitly requests both actions.

CLI reference: [CLI reference](../../references/cli.md)
