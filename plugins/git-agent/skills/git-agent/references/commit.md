# Commit with Git Agent

## Preparation / review mode

Read the repository instructions, then inspect `git status --short --branch`, `git diff --stat` and `git diff --cached --stat`; read the relevant diff to prepare intent or a message. Report staged and unstaged scope separately. Do not stage, commit, amend, initialize, push or change configuration.

Do not use CLI `--dry-run` as a read-only shortcut: commit planning can restage groups, generate scopes and run hooks even though it creates no commit. Preparation does not authorize an LLM-backed CLI call.

## Authorized commit

Inspect actual refs before resolving remote-tracking revisions. A new repository may have no upstream or remote branches; `git for-each-ref` lists that state without assuming `origin/main` exists.

Choose the mode from the user's requested scope:

- **All changes and autonomous setup requested:** use `git-agent --intent "<task intent>"`. The bare command can add mandatory ignore rules and infer or save scopes before committing. Check that these repository updates belong to the request before choosing it.
- **Specific files, staged selection, or setup must stay unchanged:** inspect the index and requested paths first. Stage only the selected paths with `git add -- <paths...>` when authorized, then use `git-agent commit --no-stage --intent "<task intent>"`. The explicit subcommand avoids the root's autonomous ignore setup. If unrelated paths are already staged, resolve the intended index selection before running; do not silently unstage another task's work.

`--no-stage` restricts the commit input to the index; planning can still restage individual groups. The explicit commit subcommand may infer or refresh missing scopes in memory, without the root command's scope-save step. Review configured hooks for additional effects, keep them enabled and let the CLI perform its own bounded retries.

Use `-o json` when available to inspect all returned commits, files, hashes and hook outcomes. A planner may produce several commits, so capture the initial HEAD before mutation. Verify with `git status --short --branch`, `git log --oneline <initial-head>..HEAD`, `git diff --name-status <initial-head> HEAD` and each created commit's paths. Replace placeholders with observed refs and compare every committed path with the requested set. For an unborn branch, record that no initial commit exists and inspect all new commits including the root with `git log --oneline` and `git show --root --stat <hash>`.

Do not run raw `git commit`, Git plumbing, `--no-verify`, an automatic amend, or a fallback provider. On authentication or hook failure, report the observed error and any partial commits or index changes. Do not silently retry with `--free`, alter global timeouts or change credentials. Use `--free` only when that routing was requested or already authorized.

Report created hashes, their paths, and checks actually run. This workflow does not push.
