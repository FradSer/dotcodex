---
name: resolve-issues
description: Resolve a requested GitHub issue with scoped TDD work and evidence, then hand off PR creation only when requested.
---

# Resolve GitHub Issues

Use this skill when the user asks to resolve a specific issue. Resolve the mode first:

- **Preparation / review mode** is read-only. Inspect the issue, repository, worktrees, and proposed plan; do not edit files, create worktrees, commit, push, create a PR, or comment.
- **Explicit execution mode** may implement the requested issue locally. Do not ask again for authorization already supplied. Pushing, PR creation, comments, labels, and merge remain separate actions unless the user explicitly included them.

Do not claim the issue, a test, a commit, or a remote action is complete without the observed result.

## Preparation / review mode

Inspect:

```bash
git status --short --branch
git worktree list
git remote -v
gh auth status
gh issue view <number> --comments
```

Confirm the issue’s acceptance criteria, dependencies, repository instructions, and existing worktrees. Report whether the issue is actionable, already addressed, blocked, or ambiguous. Do not select a “highest priority” issue when the user did not identify one.

## Explicit implementation mode

1. Resolve the issue number and repository from the request and observed remote. If either is ambiguous, ask one focused question.
2. Use an isolated worktree when the change can affect the user’s current work. Prefer the current Codex worktree capability when available; otherwise use git worktree add <explicit-path> -b <type>/<issue>-<description> <base>. Verify the path and branch before editing. Do not remove a worktree containing changes.
3. Follow the repository’s test convention and the red → green → refactor cycle:
   - write a failing regression for the acceptance behavior;
   - implement the smallest fix;
   - refactor while keeping the regression green;
   - run applicable repository-declared checks and record their actual results.
4. Inspect the complete diff and git diff --check. Keep unrelated user changes out of the worktree and do not weaken or bypass tests.
5. Stop after local implementation and verification unless the user also requested commit, push, PR creation, comments, or merge. If a PR is requested, hand off to create-pr with the exact issue reference, base, branch, checks, and remaining limitations; do not call gh pr create here.
6. Report changed files, acceptance evidence, commands/results, unrun checks, and every external step still awaiting explicit authorization. Never claim the issue is resolved on GitHub until the linked PR is actually merged or the issue state is observed.

Supporting guidance:

- [requirements](references/requirements.md)
- [workflow-details](references/workflow-details.md)
- [pr-creation-handoff](../../references/pr-creation-handoff.md)
- [quality-validation](../../references/quality-validation.md)
- [examples](../../references/examples.md)
