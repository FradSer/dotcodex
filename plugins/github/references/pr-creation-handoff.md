# Pull-request creation handoff

The `create-pr` skill is the only GitHub plugin workflow that creates a pull request. Other skills prepare and validate the branch, then hand off the issue references and any explicit monitoring or auto-merge preference.

The handoff is an evidence packet, not permission for another external write. It must include:

- the intended base branch, resolved from repository context rather than guessed;
- issue references and whether each should close or merely be mentioned;
- verification commands already run and their results;
- known risks, skipped checks, and any user decision still required;
- explicit monitoring, response, or merge intent only when the user requested it.

After creation, `review-pr` can monitor or act only when that follow-up was requested. A created PR does not imply permission to post comments, apply fixes, merge, or clean up branches. Never create a second pull request to work around a failure in that loop.
