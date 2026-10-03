# Pull-request structure

## Title

- Keep it under 70 characters when the repository convention permits.
- Use the repository’s actual convention and an imperative summary.
- Do not invent a scope or issue number.

## Body

Use the repository template when one exists. Otherwise include:

```markdown
## What
<what changed, grounded in the diff>

## Why
<the user or issue motivation>

## Changes
- <logical change>

## Related Issues
<Closes/Fixes/Resolves or Refs only when justified by the observed base branch>

## Verification
- <exact command>: <observed result>
- <unrun, pending, or unavailable check, with reason>
```

Never pre-check a box for an unrun test, CI job, security scan, or manual check. Never write “all checks pass” from a local subset.

## Metadata

Resolve the base from observed repository state and the request. Apply reviewers, assignees, labels, milestone, project and draft preference only when requested or required by repository policy. Report metadata that GitHub accepted; do not claim it from a constructed command.
