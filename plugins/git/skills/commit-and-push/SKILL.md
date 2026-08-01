---
name: commit-and-push
description: Create a conventional Git commit and push it when the user asks to commit and push changes.
---

# Commit and Push

1. Follow the `commit` workflow: inspect the change scope, derive intent, stage only the intended files, and create the commit with the repository's configured Git workflow.
2. Do not bypass Git hooks or repository checks. If a hook blocks the commit, report the failure and address it only when the user requested a fix.
3. Verify the active branch and upstream. Push with `git push`; use `git push -u origin <branch>` only when the branch has no upstream.
4. Report the commit hash, branch, and push result. Stop and report actionable errors for authentication, protected branches, rejected pushes, or conflicts.
