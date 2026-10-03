# Review closeout

Closeout is a write operation. Use it only when the user explicitly asks to post a summary, edit the PR body, or merge.

Before any closeout write, capture observed evidence for:

- every CI/check run and its terminal state;
- every review comment and its triage outcome;
- fixes, commits, and pushes actually performed;
- unresolved escalations and the user decision required;
- the exact PR title, base, head, and issue links.

## Summary comment

Post one marker comment with gh pr comment --body-file and capture the URL printed by the command. If a summary already exists, locate its marker with gh api and patch that exact comment; never use gh pr comment --edit-last blindly.

Use the user’s voice and include only observed facts:

```markdown
<!-- review-pr:summary -->
## Changes made
- <verified change and commit, if any>

## Findings and resolution
- <comment>: adopted, acknowledged, rejected, or escalated; <evidence>

## Verification
- <exact command or GitHub check>: <observed result>
- <unrun/pending item>: <reason>
```

Do not write “CI green”, “all checks passed”, or “ready to merge” unless the current GitHub output supports that exact claim.

## PR body

Only rewrite the body when requested. Lead with What, Why, Changes, Related Issues, Review cycle, and Verification. Paste the literal summary URL into the Review cycle section after the summary command returns it. Keep local checks, remote CI, reviewer approval, and merge state as separate evidence categories.

## Merge

Merge is an outward-facing and difficult-to-reverse write. Confirm the readiness gate from current GitHub output, surface unresolved escalations, and ask for one method only when the user has not already supplied it. Execute one matching gh pr merge command; never use background auto-merge, force-push, or branch deletion as a fallback. If the merge fails, report the exact error and stop.

Post-merge fetch, cleanup, and branch synchronization are separate mutations. Perform them only when explicitly requested and safe for the current worktree.
