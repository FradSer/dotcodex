---
name: create-pr
description: Prepare or create a GitHub pull request after evidence-based branch and quality validation.
---

# Create a GitHub Pull Request

Use this skill when the user asks to prepare or create a pull request. Resolve the mode from the request:

- **Preparation / review mode** is read-only. Inspect the branch, diff, checks, templates, and issue links; draft the PR title/body and report blockers. Do not commit, push, create, edit, comment, label, monitor, or merge.
- **Explicit execution mode** may create the requested PR after validation and push the reviewed committed branch to its confirmed remote when needed for that PR. Reuse authorization already supplied; honor a preparation-only or no-push constraint. Do not add unrelated changes, optional labels, review responses or auto-merge.

Do not claim a PR, check, label, or remote write succeeded unless the command returned its real result.

## Preparation / review mode

Run the relevant read-only probes:

```bash
git status --short --branch
git branch --show-current
git diff --stat
git diff --name-status
git diff --cached --name-status
git remote -v
gh auth status
gh pr create --help
gh pr checks --help
```

Read applicable repository instructions, contribution guidance, PR templates and code-owner rules. Resolve the base and head from repository context or explicit user values, and confirm the refs exist with `git for-each-ref` before resolving them; never guess a remote-tracking ref. Inspect the complete committed PR contents with `git diff <base>...<head>` and `git log --oneline <base>..<head>`, replacing placeholders with those observed refs. A clean working tree can still contain a substantial PR. Report staged and unstaged changes separately; they are excluded from the committed PR until explicitly committed. If the base is unavailable, report the missing comparison instead of drafting from an empty working-tree diff. Preserve template headings and distinguish issue references that close an issue from Refs #N.

Inspect existing check results in read-only preparation. Run safe local checks only when validation is included in the request and their effects fit its constraints; record each command and its real exit status/output. If a test, lint, build, security scan, or CI check is unavailable, unconfigured, skipped, or pending, say so. Do not turn a green local check into a CI claim.

## Explicit execution mode

1. Resolve the base branch, head branch, issue references and title/body from the request and observed repository state. Apply draft, reviewer, assignee, label or monitoring preferences only when requested. Ask only about unresolved values that affect the requested PR.
2. Verify authentication, remote, branch state, and the actual gh pr create --help output. If the remote head is missing, the request to create this PR covers pushing its reviewed committed branch to the confirmed remote. Inspect the commits first and perform the scoped push explicitly. If the destination or included commits are ambiguous, report that specific decision; never force-push or let gh choose a different destination.
3. Run the declared quality checks and record evidence. Never fill a checklist with a pass mark for an unrun command. Never claim that GitHub CI passed until gh pr checks or the GitHub result is observed.
4. Use a body file and explicit arguments:

   ```text
   gh pr create --head "<branch>" --base "<base>" --title "<title>" --body-file "<file>" [requested metadata]
   ```

   gh pr create --dry-run is not a read-only preview in the installed CLI; its help warns that it may still push Git changes. Do not use it as a safety substitute.
5. Attach the created PR to the current Codex task with `attach_artifact` when that capability is available, using the actual URL. Report the PR URL, base/head, issue links, metadata, validation commands/results, and all unrun or pending checks. Do not start review monitoring or post comments unless requested.

The create-pr workflow is the only workflow in this plugin that creates a PR. Resolving an issue prepares and hands off evidence; it does not create a second PR path.

Supporting guidance:

- [requirements](references/requirements.md)
- [quality-validation](../../references/quality-validation.md)
- [repository-templates](../../references/repository-templates.md)
- [pr-structure](references/pr-structure.md)
- [pr-creation-handoff](../../references/pr-creation-handoff.md)
- [failure-resolution](references/failure-resolution.md)
- [auto-closing-keywords](../../references/auto-closing-keywords.md)
- [examples](../../references/examples.md)
