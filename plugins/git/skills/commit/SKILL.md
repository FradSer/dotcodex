---
name: commit
description: Create a conventional Git commit when the user asks to commit changes or create a Git commit.
---

# Create a Git Commit

1. Inspect `git status` and the staged and unstaged diff. Do not stage or commit unrelated user changes.
2. Derive a one-sentence intent from the user's request and the diff. If the scope or intended files are ambiguous, ask before staging.
3. Stage only the intended files, then create a conventional commit with the repository's configured Git workflow.
4. Do not bypass Git hooks or repository checks. If a hook blocks the commit, report the failure and address it only when the user requested a fix.
5. Report the commit hash and summary. Do not push in this workflow.
