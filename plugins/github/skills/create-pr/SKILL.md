---
name: create-pr
description: Create a GitHub pull request after validating the branch, tests, security checks, conventional commits, and issue links.
---

# Create GitHub Pull Request

Use this workflow when the user asks to create or submit a pull request. Treat any user-provided issue reference, description, draft preference, or monitoring preference as input.

## Context

Before writing to GitHub, inspect `git status`, `git branch --show-current`, recent commits, `git diff --stat`, and `gh auth status`.

## Requirements Summary

Ensure repository readiness with clean state and authentication. Complete all quality checks (lint, test, build, security) before PR creation. Link related issues with auto-closing keywords and apply accurate labels. See `references/requirements.md` for complete checklist.

## Phase 1: Validation and Analysis

**Goal**: Validate repository state, analyze changes, detect templates, and identify blockers.

**Actions**:
1. Verify GitHub authentication from context
2. Check branch status and unpushed commits
3. Analyze commit history for conventional commit compliance
4. Identify changed files and determine PR scope
5. Check for contributing guidelines (`CONTRIBUTING.md`) and follow its requirements
6. Detect PR templates (`.github/PULL_REQUEST_TEMPLATE.md` or root/docs locations)
7. Detect potential blockers (merge conflicts, missing tests, etc.)

See `references/repository-templates.md` for template detection and compliance details.

## Phase 2: Quality and Security Checks

**Goal**: Execute comprehensive quality validation and security scanning.

**Actions**:
1. Run project-specific quality checks (see `references/quality-validation.md` for commands)
2. Execute security scanning for sensitive files and hardcoded secrets
3. Validate commit message format against standards
4. If checks fail: follow failure resolution process in `references/failure-resolution.md`
5. Re-run all checks until passing

## Phase 3: PR Assembly and Creation

**Goal**: Create pull request with proper structure, metadata, and links.

**Actions**:
1. **Consume the user's request before deriving anything.** It may carry, in any combination:
   - An **issue reference** (`Closes #456`, `Fixes #12`, or a bare `#456`) — use it verbatim as the auto-closing keyword in the PR body; do not re-derive or second-guess it.
   - A **free-text description** — use it as the basis for the PR title and the What/Why section.
   - `--draft` — pass through to `gh pr create` in step 6.
   - A request not to monitor — a Phase 4 opt-out only; never treat it as description text.
   - An explicit auto-merge request — pass it to the review workflow; never infer it.
   Strip the flags before using the remainder as description/issue text.
2. Identify and link any further related issues using GitHub CLI.
3. Generate PR title (≤70 chars, imperative, no emojis)
4. Assemble PR body following template in `references/pr-structure.md`
5. Apply automated labels based on file changes
6. **CRITICAL: auto-closing keywords only fire when the PR merges into the repository's default branch.** If targeting a non-default branch (e.g. `develop`), explicitly warn the user that linked issues will NOT close automatically on merge and must be closed manually — see `references/auto-closing-keywords.md` for the full rule and keyword table.
7. Create PR using `gh pr create` with all metadata
   - Use `--draft` if the user requested it, or if the PR requires early feedback or is not fully complete
   - Set reviewers with `--reviewer` and assignees with `--assignee` when requested
   - Fill title/body automatically using `--fill` for simple changes
8. Report the final PR URL and status. Do not run a foreground `gh pr checks --watch`; it blocks the active task.
9. Offer to start the `review-pr` workflow unless the user explicitly opted out.

## Phase 4: Post-PR Handoff (default on)

**Trigger**: Default behavior — continue unless the user explicitly opts out.

**Goal**: Delegate CI monitoring and reviewer-comment triage to the dedicated skill.

**Action**: Start the `review-pr` workflow for the new PR. It owns the baseline review, CI and reviewer-comment monitoring, triage, follow-up fixes, and post-merge hygiene. See `references/pr-creation-handoff.md` for the contract.

**Auto-merge**: Apply it only when the user explicitly opted in and CI is green with every non-escalated comment triaged. Otherwise ask the user to choose a merge method.

**This is the plugin's only PR-creating path.** Other workflows must delegate here rather than calling `gh pr create` directly, so every PR passes the quality gate.

## References

- **Requirements**: `references/requirements.md` - Pre-creation checklist and commit standards
- **Repository Templates**: `references/repository-templates.md` - Contributing guidelines and PR templates
- **Quality Validation**: `references/quality-validation.md` - Node.js/Python validation commands
- **PR Structure**: `references/pr-structure.md` - Title guidelines, body template, labels
- **Auto-Closing Keywords**: `references/auto-closing-keywords.md` - Default-branch limitation and keyword table
- **PR Creation Handoff**: `references/pr-creation-handoff.md` - Only PR-creating path contract
- **Failure Resolution**: `references/failure-resolution.md` - Agent collaboration for fixing failures
- **Examples**: `references/examples.md` - Commit message examples
