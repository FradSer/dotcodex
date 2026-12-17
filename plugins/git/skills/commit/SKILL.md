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

1. Resolve the requested file scope from the user's words and the preflight output. If unrelated paths are already staged, resolve the index conflict before committing; do not silently unstage another task's work or include it in the commit. If the scope cannot be isolated safely, stop with the exact paths and the decision needed. Capture the initial HEAD before mutation; for an unborn branch, record that no initial commit exists.
2. Inspect the staged diff for the requested scope and the hooks that will run. Keep configured hooks enabled; never add `--no-verify`. If a hook rejects the commit, report its output instead of bypassing it.
3. Derive the intent from the user's request and write one Conventional Commit message: a type (`feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci`, or `chore`), an optional scope, and a subject that states what changed. Do not infer or invent a model identity, co-author address, test result, or repository policy. Add a `Co-Authored-By:` trailer only when the user or repository policy supplied the exact value; otherwise omit it.
4. Stage only the requested paths when they are not staged yet and nothing else is staged:

   ```bash
   git add -- <path...>
   git commit -m "<type>: <subject>"
   ```

   When unrelated paths are already staged, commit only the requested scope with a pathspec, which records the listed paths and leaves every other staged path untouched:

   ```bash
   git commit -m "<type>: <subject>" -- <path...>
   ```

5. Verify the full result with `git status --short --branch`, `git log --oneline <initial-head>..HEAD`, `git diff --name-status <initial-head> HEAD` and the per-commit paths. Replace placeholders with observed refs. On an unborn branch, inspect all newly created commits including the root with `git log --oneline` and `git show --root --stat <hash>`. Report every created hash, exact committed paths, and checks actually run. If the commit fails, inspect and report any partial commits or index changes before deciding whether a retry is safe. Do not imply that tests or CI passed unless their output was observed.

This workflow never pushes. Use `commit-and-push` only when the user explicitly requests both actions.
