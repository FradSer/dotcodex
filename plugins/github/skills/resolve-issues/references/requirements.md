# Issue-resolution requirements

- Preparation, audit, and review are read-only; do not create a worktree or mutate the repository.
- Explicit implementation must identify one issue, one repository, and one base branch from observed state.
- Isolate changes in a worktree when the user’s current worktree contains unrelated work.
- Define Given/When/Then acceptance scenarios and add a regression that fails before the fix when behavior changes.
- Run the red → green → refactor cycle and record every check’s real result.
- Inspect the complete diff and git diff --check. Do not weaken tests, bypass hooks, or include unrelated changes.
- Commit, push, PR creation, comments, and merge are separate externally visible actions; perform them only when explicitly requested.
- Hand PR creation to create-pr with issue references, base/head, evidence, skipped checks, and remaining risks. Never call gh pr create from this workflow.
