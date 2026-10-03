# Issue decision logic

## Mode

- Preparation, audit, draft, or review requests are read-only. Inspect and report; do not create labels, issues, comments, assignments, projects, or links.
- An explicit issue-creation request authorizes the issue write already described by the user. Reuse that authorization for its normal body and requested metadata; do not ask for a second confirmation.
- A request for an issue on a PR branch does not by itself authorize a PR comment. If the user says the item must block the PR, prepare the comment or ask whether they want it posted.

## Branch context

- Resolve the current branch with git branch --show-current.
- Resolve the repository default branch from gh repo view --json defaultBranchRef, or from explicit user input. Never infer it from a name such as main or develop.
- An issue linked with Closes, Fixes, or Resolves is automatically closed only when the eventual PR merges into the observed default branch. Use Refs when that condition is not true.

## Issue type

Classify the requested work as a bug, feature, epic, or review follow-up. Do not invent priority, labels, ownership, milestones, projects, or acceptance criteria. State assumptions that remain unresolved.

## Labels

Inspect existing labels before suggesting or applying them:

```bash
gh label list --limit 100
```

Only run gh label create when the user explicitly requested creation or repository policy requires it. A failed label write is a surfaced failure; never hide it with || true.
