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

Report staged and unstaged paths separately. Do not auto-stage, amend, commit, push, or change configuration in this mode. Do not push from this workflow. Draft the intent and message from the inspected diff, including already staged changes. Preparation does not authorize a commit. State which evidence was and was not available.

## Explicit commit mode

1. Resolve the requested files and hunks from the user's words and the preflight output. Capture the initial HEAD before mutation, or record an unborn branch.
2. Read and follow the [scoped commit procedure](../../references/scoped-commit.md) before staging or committing. Preserve unrelated staged changes and unrequested edits within each file. Do not infer an author, model identity, test result or repository policy.
3. Verify the full result with `git status --short --branch`, `git log --oneline <initial-head>..HEAD`, `git diff --name-status <initial-head> HEAD` and the per-commit paths. Replace placeholders with observed refs. On an unborn branch, inspect all newly created commits including the root with `git log --oneline` and `git show --root --stat <hash>`. Report every created hash, exact committed paths, and checks actually run. If the commit fails, inspect and report any partial commits or index changes before deciding whether a retry is safe. Do not imply that tests or CI passed unless their output was observed.

This workflow never pushes. Use `commit-and-push` only when the user explicitly requests both actions.
