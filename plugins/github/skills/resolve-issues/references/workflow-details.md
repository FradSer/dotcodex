# Issue-resolution workflow

## Selection

Require the issue number or URL from the request. Inspect its state, acceptance criteria, dependencies, labels, and linked work before editing. Do not silently choose a different “highest-priority” issue.

## Worktree

Read-only preparation uses git worktree list only. For explicit implementation, prefer the current Codex worktree capability; otherwise create a named path and branch with git worktree add. Verify the new path, branch, base, and clean starting state before editing. Never remove a worktree until its branch is merged and it has no uncommitted changes; report cleanup as a separate action.

## TDD

Define the acceptance behavior in Given/When/Then terms. Add a test that fails against the pre-fix behavior, run it to capture RED, implement the smallest GREEN change, then refactor and rerun the affected checks. If the repository has no test convention, use tests/, __tests__/, or spec/ according to the language.

## Handoff

When implementation and local validation are complete, report:

- issue and repository;
- worktree and branch;
- changed files and complete diff status;
- exact checks and observed results;
- unrun or pending checks;
- base branch, issue references, and remaining external actions.

Invoke create-pr only when PR creation is explicitly requested. Do not push or comment as an implicit handoff.
