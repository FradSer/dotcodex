# Scoped commit

Inspect `git diff --cached`, `git diff`, requested untracked files and configured hooks. Identify the exact paths and hunks the user authorized. Quote literal file paths in place of `<path...>`.

For partially staged files, preserve unstaged edits unless the user explicitly includes them. A pathspec commit takes the working tree content of each named file. If unrelated paths are already staged and a requested file must retain unstaged edits, stop before mutation and report the conflicting paths. Do the same if the requested hunks cannot be isolated safely.

Stage only authorized whole files that need staging, including new untracked files even when other paths are staged. Skip this step for staged-only requests.

```bash
git add -- <path...>
```

Review the staged patch against the request. Use one Conventional Commit subject with a type (`feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci` or `chore`), optional scope and concise summary. Include a `Co-Authored-By:` trailer only when the user or repository policy supplies its exact value.

When the entire index is in scope, commit the index directly. This preserves unstaged edits.

```bash
git commit -m "<type>: <subject>"
```

When unrelated changes are staged, commit only the requested paths after checking each still matches its staged content.

```bash
git diff --quiet -- <path...> && git commit -m "<type>: <subject>" -- <path...>
```

Keep hooks enabled. If the check, hook or commit fails, stop and report the failure and any index changes. Never use `--no-verify`, amend or retry automatically. Verify the committed patch and the remaining staged and unstaged edits against the original scope before any push.
