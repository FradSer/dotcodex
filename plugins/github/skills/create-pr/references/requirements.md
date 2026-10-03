# Pull-request requirements

- Resolve repository, base branch, head branch, and remote from observed Git/GitHub state.
- Inspect the complete in-scope diff and the repository’s applicable instructions before writing.
- Run only checks declared by the repository and justified by the change. Record command, exit status, and output summary.
- Report tests, lint, build, security, CI, review, and deployment evidence separately. Never infer a remote CI result from a local command.
- Publish the reviewed committed head to its confirmed remote when necessary for the requested PR, unless the user limited the task to preparation or prohibited pushing. Inspect the commits and push explicitly before calling gh pr create.
- Use an explicit body file and preserve required template fields.
- Link issues with closing keywords only when the target is the observed default branch; otherwise use Refs.
- Do not add unrelated commits or optional labels, comments, reviews, merges or monitoring unless requested.
- A drafted PR body is not a created PR. Report the URL printed by gh after a successful create.
