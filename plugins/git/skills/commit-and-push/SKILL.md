---
name: commit-and-push
description: Create scoped conventional Git commits and push them when the user explicitly requests both actions.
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

Report the exact staged, unstaged, branch, and remote state. Do not auto-stage, commit, push, amend, force-push, or alter remotes in this mode. Do not infer scope from a summary alone. Draft from the inspected diff, including staged changes. Preparation does not authorize a commit or a push.

## Explicit commit-and-push mode

1. Read applicable repository instructions and resolve the exact requested file scope. If unrelated paths are already staged, resolve the index conflict before committing; do not silently unstage another task's work or include it in the commit. If the scope cannot be isolated safely, report the exact paths and decision needed. Capture the initial HEAD, or record an unborn branch. Resolve the branch and intended remote before creating commits; do not assume `origin` when the destination is ambiguous.
2. Check the real installed interfaces before relying on flags:

   ```bash
   git commit --help
   git push --help
   ```

3. Stage only the requested paths when they are not staged yet and nothing else is staged:

   ```bash
   git add -- <path...>
   git commit -m "<type>: <subject>"
   ```

   When unrelated paths are already staged, commit only the requested scope with a pathspec, which records the listed paths and leaves every other staged path untouched:

   ```bash
   git commit -m "<type>: <subject>" -- <path...>
   ```

   Write one Conventional Commit message: a type (`feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci`, or `chore`), an optional scope, and a subject that states what changed. Never derive or invent an identity from an opaque runtime model name; add a `Co-Authored-By:` trailer only when an exact value came from the user or repository policy. Preserve configured hooks and inspect their effects; do not use `--no-verify`. If a hook or the commit fails, report it; do not amend or retry with different flags automatically.
4. Verify the complete created range and each commit's real paths, replacing placeholders with observed refs:

   ```bash
   git status --short --branch
   git log --oneline <initial-head>..HEAD
   git diff --name-status <initial-head> HEAD
   git branch --show-current
   git remote -v
   git for-each-ref --format='%(upstream:short)' "refs/heads/$(git branch --show-current)"
   ```

   On an unborn branch, inspect all newly created commits including the root with `git log --oneline` and `git show --root --stat <hash>`. If the commit fails, report partial commits and index changes before a retry; do not push. Do not claim tests, CI, review, or remote state that was not observed.
5. Push only after the commit succeeds and the user's request covers the push. An empty upstream value from `for-each-ref` is the expected first-push state. Use `git push <remote> <branch>:refs/heads/<branch>` for a first push that preserves configuration. Use `--set-upstream` only when setting upstream is also authorized. Use `git push` only for an established intended upstream. Inspect all commits being published, including any pre-existing unpushed commits; resolve unexpected scope before pushing. Never force-push or change the remote URL. If authentication, protection, rejection, or divergence blocks the push, stop and report the exact error and a safe next command; do not retry with a different remote or force flag.
6. Verify the destination ref with `git ls-remote <remote> refs/heads/<branch>` and compare its observed hash with local HEAD. Report every created commit hash, branch, remote, push result, and checks actually run. A successful local commit is not evidence that the push or CI succeeded.
