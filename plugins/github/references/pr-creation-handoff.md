# Pull-request creation handoff

The `create-pr` skill is the only GitHub plugin workflow that creates a pull request. Other skills prepare and validate the branch, then hand off the issue references and any explicit monitoring or auto-merge preference.

The handoff must include:

- the intended base branch, resolved from repository context rather than guessed;
- issue references and whether each should close or merely be mentioned;
- verification commands already run and their results;
- known risks, skipped checks, and any user decision still required;
- explicit `--no-monitor` or `--auto-merge` intent only when the user requested it.

After creation, `review-pr` owns CI monitoring, review-comment triage, follow-up fixes, and post-merge cleanup. Never create a second pull request to work around a failure in that loop.
