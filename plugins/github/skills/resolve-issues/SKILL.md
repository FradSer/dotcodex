---
name: resolve-issues
description: Resolve a GitHub issue in an isolated worktree using test-driven development, then route pull-request creation through the quality-gated create-pr workflow.
---

# Resolve GitHub Issues

Use this workflow when the user asks to resolve a GitHub issue or fix a specific ticket.

## Context

Before changing the repository, inspect Git status, branch, existing worktrees, open issues, and GitHub CLI authentication.

## Requirements Summary

Use isolated worktrees to avoid disrupting main development. Follow TDD cycle (red → green → refactor) with agent support. Reference issues in commits using auto-closing keywords. See `references/requirements.md` for protected PR workflow and commit standards.

## Phase 1: Issue Selection and Worktree Setup

**Goal**: Select target issue and prepare isolated development environment.

**Actions**:
1. Review open issues and select the requested or highest-priority actionable issue.
2. Check existing worktrees to determine if reuse is possible
3. Create an isolated worktree with a descriptive name (for example, `fix-456-auth-redirect`).
4. Rename the auto-generated branch to match conventions: run `git branch -m <type>/<issue>-<description>` (see `references/workflow-details.md` for naming)
5. Verify issue acceptance criteria and dependencies

## Phase 2: TDD Implementation

**Goal**: Implement fix using test-driven development with agent collaboration.

**Actions**:
1. Plan implementation approach and assess architectural impact
2. Write failing tests that verify issue is resolved (RED phase)
3. Implement minimal code to make tests pass (GREEN phase)
4. Refactor while keeping tests green (REFACTOR phase)
5. Run quality validation commands to keep the TDD cycle honest (see `references/workflow-details.md` for project-specific checks). The `create-pr` workflow re-runs the full gate in Phase 3 and is the authoritative pre-PR check.

## Phase 3: PR Creation and Cleanup

**Goal**: Hand PR creation to `create-pr` so the quality gate and the review loop run. Cleanup happens only after the merge, which may be many turns later.

**Actions**:
1. Push branch to remote with `git push -u origin <branch-name>`
2. **Do not call `gh pr create` here.** Continue with the `create-pr` workflow and pass the issue reference, for example `Closes #456`. It owns quality/security validation, auto-closing-keyword linkage, and review handoff.
   - Append `--draft` to the arguments if the fix requires further feedback before review
   - Append `--no-monitor` only when the user explicitly opts out of the review loop
3. The `create-pr` and `review-pr` workflows own the PR after handoff. Do not wait inline, re-report the URL, or run Phase 4 speculatively.

## Phase 4: Post-Merge Cleanup (later turn)

**Trigger**: The PR from Phase 3 has actually merged. Verify with `gh pr view <PR#> --json state -q .state` returning `MERGED`; never assume.

**Actions**:
1. Confirm the worktree is still on the issue branch before removal. If it drifted to `main` or `develop`, stop because removal could delete a long-lived branch.
2. Remove the merged issue worktree and branch with `git worktree remove`; if there are uncommitted changes, obtain explicit confirmation before discarding anything.
3. Document resolution and any follow-up tasks

## References

- **Requirements**: `references/requirements.md` - Worktree setup, TDD, and commit standards
- **PR Creation Handoff**: `references/pr-creation-handoff.md` - Why PRs delegate to /github:create-pr
- **Workflow Details**: `references/workflow-details.md` - Issue selection, TDD cycle, agent collaboration
- **Quality Validation**: `references/quality-validation.md` - Node.js/Python validation commands (shared)
- **Examples**: `references/examples.md` - Commit message examples
