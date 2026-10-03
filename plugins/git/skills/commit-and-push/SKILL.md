---
name: commit-and-push
description: Create one scoped conventional Git commit and push it when the user explicitly requests both actions.
---

# Commit and Push

Use this skill only when the user explicitly requests both commit and push. A request to prepare, draft, inspect, or review is read-only. Do not ask again for authorization already supplied in the request or earlier in the same task.

## Preparation / review mode

Inspect the repository before any mutation:

```bash
git status --short --branch
git diff --stat
git diff --cached --stat
git diff --name-only
git diff --cached --name-only
git branch --show-current
git remote -v
```

Report the exact staged, unstaged, branch, and remote state. Do not auto-stage, commit, push, amend, force-push, or alter remotes in this mode. Do not infer scope from a summary alone. A draft may use `git-agent commit --dry-run --no-stage` only for an already staged scope after checking `git-agent commit --help`.

## Explicit commit-and-push mode

1. Read applicable repository instructions and resolve the exact requested file scope. If unrelated or ambiguous paths are mixed, stop and ask the user to choose the scope.
2. Check the real installed interfaces before relying on flags:

   ```bash
   git-agent --help
   git-agent commit --help
   git --help
   git push --help
   ```

3. Stage only the requested paths when needed. Run `git-agent commit --no-stage --intent "<intent>"`; pass `--co-author` only when an exact value came from the user or repository policy. Never derive or invent an identity from an opaque runtime model name. If `git-agent` is unavailable, create a scoped Conventional Commit with standard Git after inspecting the staged diff. Preserve hooks; do not use `--no-verify` or switch providers after an authentication failure.
4. Verify the commit exists and inspect its real paths:

   ```bash
   git status --short --branch
   git show --stat --oneline HEAD
   git branch --show-current
   git remote -v
   git for-each-ref --format='%(upstream:short)' "refs/heads/$(git branch --show-current)"
   ```

   Do not claim tests, CI, review, or remote state that was not observed.
5. Push only after the commit succeeds and the user’s request covers the push. An empty upstream value from `for-each-ref` is the expected first-push state. Use `git push -u origin HEAD` when the current branch has no upstream; otherwise use `git push`. Never force-push or change the remote URL. If authentication, protection, rejection, or divergence blocks the push, stop and report the exact error and a safe next command; do not retry with a different remote or force flag.
6. Report the commit hash, branch, remote, push exit result, and checks actually run. A successful local commit is not evidence that the push or CI succeeded.

CLI reference: [CLI reference](../../references/cli.md)
