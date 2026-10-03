---
name: setup
description: Inspect or configure repository Git identity and ignore rules when the user asks for Git setup.
---

# Set Up Git

Preparation, audit, or review requests are read-only. Inspect first and report the current values; do not write configuration or `.gitignore` until the user explicitly requests the change. Do not ask again for values or authorization already supplied in the request.

Run the relevant read-only checks:

```bash
git config --local --get user.name || true
git config --local --get user.email || true
git config --show-origin --get-regexp '^user\.(name|email)$' || true
git status --short --branch
```

Determine the requested mode from the user’s words: repository identity, ignore rules, or both. If a requested identity value is missing, ask for that value before changing local configuration. Use local Git configuration only; never write global identity unless explicitly requested.

Before changing `.gitignore`, read the complete file, preserve existing custom rules, and add only the smallest requested entries. Do not use `git-agent init --force` as a shortcut because it may overwrite files or generate unrelated rules. After a requested change, show `git diff -- .gitignore` and the exact `git config --local --list --show-origin` entries changed.

Report what was inspected, what changed, and what remains unconfigured. Do not claim a repository is ready merely because a value exists.
