---
name: create-issues
description: Draft or create a scoped GitHub issue for a bug, requirement, epic, or follow-up when requested.
---

# Create GitHub Issues

Use this skill when the user asks to draft or create an issue. Resolve the mode from the request:

- **Preparation / review mode** is read-only. Inspect context, draft the title/body/labels, and report the exact evidence. Do not create an issue, label, comment, assignment, project link, or commit.
- **Explicit execution mode** may write the requested issue and requested metadata. Do not ask again for authorization already supplied. Do not broaden the issue into unrelated repository work.

Do not claim an issue, label, or related write succeeded unless the command returned its real URL or result.

## Preparation / review mode

Inspect the real repository and CLI state:

```bash
git status --short --branch
git branch --show-current
git remote -v
gh auth status
gh issue create --help
```

Resolve the target repository from the user's explicit value or observed remotes. An issue request may target a repository outside the current checkout; do not require an `origin` remote or silently read a different repository. Read applicable instructions, contribution guidance, issue forms and templates from that repository's filesystem or read-only GitHub contents API. `gh issue list --repo <owner/repo> --state open --limit 10` discovers candidate duplicates, not templates; a bounded list is not an exhaustive duplicate check. Record duplicates and related issues without assuming that a similar title is a duplicate. Draft acceptance criteria from the user’s request and label suggestions separately from labels actually present.

## Explicit execution mode

1. Confirm the repository, target issue type, title, body, and exact metadata from the request. If required input is missing or ambiguous, ask one focused question; do not invent acceptance criteria, priority, assignee, milestone, project, or issue links.
2. Verify gh auth status and the remote before writing. Re-check gh issue create --help when using optional flags. Use --body-file for multiline content and preserve required template headings.
3. Create labels only when the user explicitly requested label creation or repository policy requires it. Label creation is a separate GitHub write; report its real result. Do not hide errors with || true.
4. Create the issue only after the requested body is complete:

   ```text
   gh issue create --title "<title>" --body-file "<file>" [requested metadata]
   ```

   Use --repo <owner>/<repo> when the target is not unambiguously the current remote. Never use browser mode or an implicit fork.
5. Report the URL and number printed by gh, the exact metadata accepted, and any failed or skipped writes. A drafted body is not a created issue.

Issue references in later pull requests must use Closes, Fixes, or Resolves only when the PR is intended to resolve the issue and targets the repository default branch; otherwise use Refs and report the manual-close requirement.

Supporting guidance:

- [requirements](references/requirements.md)
- [decision-logic](references/decision-logic.md)
- [issue-structure](references/issue-structure.md)
- [repository-templates](../../references/repository-templates.md)
- [auto-closing-keywords](../../references/auto-closing-keywords.md)
- [examples](../../references/examples.md)
