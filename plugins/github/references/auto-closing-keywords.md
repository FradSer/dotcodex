# Auto-closing GitHub issues

Use `Closes #123`, `Fixes #123`, or `Resolves #123` in a pull-request body when merging the pull request should close the issue. The keywords are case-insensitive and their singular and plural forms are supported.

GitHub only applies these keywords when the pull request is merged into the repository's default branch. For a pull request targeting any other branch, state that the issue must be closed separately. Do not promise automatic closure until the base branch has been checked.

Keep closure references in the pull-request body so reviewers can see the intended relationship. Use a plain `Refs #123` reference when the work is related but does not fully resolve the issue.
