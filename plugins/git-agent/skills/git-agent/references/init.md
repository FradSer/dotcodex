# Initialize or optimize Git Agent

Read `git-agent init --help` and the installed CLI reference. Inspect existing `.git-agent/config.yml`, `.git-agent/config.local.yml` and `.gitignore` when relevant to the requested action; keep credentials out of project files and reports.

Select only the requested action:

| Request | Command |
| --- | --- |
| Full scope and ignore initialization | `git-agent init --scope --gitignore` |
| Regenerate existing scopes | `git-agent init --scope --force` |
| Generate scopes when no config exists | `git-agent init --scope` |
| Refresh ignore rules and retain custom rules | `git-agent init --gitignore` |

An init or optimize request authorizes its corresponding repository changes. Preparation, inspection and troubleshooting alone do not authorize running init. Do not open the no-flags setup wizard in unattended execution. Do not add `--force` to ignore generation or use `--user` to write global settings unless requested. Repository-local `--local` is appropriate only when local override configuration is requested and supported by installed help.

The CLI's scope refresh uses `--force` to pass its existing-config guard. Preserve unrelated configuration keys; inspect the actual diff after execution. Ignore refresh retains the CLI's custom-rule section. Keep any unusual local rules that the user supplied, and do not stage or commit init output unless that action was also requested.

Report changed configuration paths and observed failures. The CLI may call its configured provider; do not switch to a gateway or rewrite provider settings after an error.
