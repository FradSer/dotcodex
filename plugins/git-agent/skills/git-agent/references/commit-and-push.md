# Commit and push with Git Agent

Use this workflow when the user requested both commit and push. Preparation remains read-only and follows [Commit](commit.md).

Read and follow [Commit](commit.md), including scope, index and provider boundaries. Before creating commits, determine the current branch and intended remote. Inspect `git remote -v` and check existing upstream without treating a first push as an error:

```bash
git branch --show-current
git for-each-ref --format='%(upstream:short)' "refs/heads/$(git branch --show-current)"
```

An empty upstream is an expected first-push state. If the remote or branch cannot be resolved from the request and repository, resolve that decision before mutation. Do not invent `origin` when several destinations are plausible.

After the CLI succeeds, inspect the actual commit range and working-tree state, then inspect all commits that would be published, including pre-existing unpushed commits. Resolve unexpected scope before pushing the reviewed branch. Use `git push` for an established intended upstream. For a first push, use `git push <remote> <branch>:refs/heads/<branch>` when configuration must remain unchanged. Use `git push --set-upstream <remote> <branch>` only when creating upstream configuration is also authorized. Never force-push or add a pull request, merge, publication or monitoring task to this workflow.

Verify the remote ref against the local committed HEAD. If the push fails, preserve and report the local commits and the observed remote error; do not repeat a commit or claim the remote was updated.
