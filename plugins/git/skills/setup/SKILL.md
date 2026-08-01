---
name: setup
description: Configure repository Git identity and ignore rules when the user asks to set up Git or a repository Git ignore file.
---

# Set Up Git

1. Verify `git config user.name` and `git config user.email`. Ask the user for missing values before changing configuration.
2. Determine the requested mode: repository identity, Git ignore rules, or both. Ask if the user did not specify.
3. Before changing `.gitignore`, read it and preserve all existing custom rules.
4. For repository identity, use local Git configuration only after the user confirms the requested name and email.
5. For Git ignore rules, add the smallest appropriate entries without overwriting existing custom rules.
6. Show `git diff -- .gitignore` when that file changed.
