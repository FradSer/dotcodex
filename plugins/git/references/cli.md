# git-agent CLI reference

This file is guidance, not a substitute for the installed binary. Before using a flag, run the help for the version in the current repository:

```bash
git-agent --help
git-agent commit --help
git-agent init --help
git-agent config --help
git-agent config set --help
git-agent config get --help
```

The command shape and flags below were observed from `git-agent commit --help`, `git-agent init --help`, and the related help output in the local environment on 2026-10-03. Re-run those probes when the binary changes.

## Safety-critical commit flags

```text
git-agent commit [flags]
  --intent string
  --dry-run
  --no-stage
  --amend
  --co-author stringArray
  --trailer stringArray
  --max-diff-bytes int
  --max-diff-lines int
  --max-plan-files int
  --output auto|json|text
  --verbose
```

`--no-stage` limits the command to the already staged scope. Use it for this plugin’s explicit commit workflow so unrelated working-tree changes are not silently included. `--dry-run` prints a proposed message; combine it with `--no-stage` for read-only preparation. `--amend` changes the previous commit and requires a separate, explicit amend request. Never add `--no-verify`.

Global provider flags include `--api-key`, `--base-url`, `--model`, and `--free`. The installed help describes `--free` as routing through the free shared gateway and overriding provider settings; this workflow does not switch to it automatically after an authentication failure.

## Setup and configuration

The installed `init --help` exposes `--scope`, `--gitignore`, `--hook`, `--force`, `--max-commits`, `--local`, and `--user`. Because `init` can write or overwrite repository files, use it only after the user explicitly requests that setup operation and never use `--force` as an incidental repair.

The installed `config` commands are:

```bash
git-agent config show
git-agent config set <key> <value> [--user|--project|--local]
git-agent config get <key>
```

Run `git-agent config set --help` in the current environment before relying on a key or scope. Do not put credentials in a checked-in project file; prefer the user scope for provider secrets and inspect the resulting scope after changes.

## Result reporting

Exit status `0` is success for the invoked command. Any non-zero result is an observed failure, not permission to retry with another provider or to claim a commit exists. After a successful commit, verify with:

```bash
git status --short --branch
git show --stat --oneline HEAD
```

The reference intentionally omits undocumented defaults, provider model names, co-author allowlists, and generated hook payloads. Treat those as versioned implementation details and obtain them from the installed help or the command’s own output.
