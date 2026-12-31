# Heuristic

Use Codex to turn feedback into better choices or into a small program you can run without the model. The decision engine and the code experiments share one local SQLite ledger. Python 3.11+ with SQLite is required on Linux or macOS.

## Install from dotcodex

From the repository root, register the marketplace once, then install the plugin.

```bash
codex plugin marketplace add "$PWD"
codex plugin add heuristic@frad-dotcodex
```

Start a fresh local Codex session. Open `/hooks` in the CLI or **Settings → Hooks** on desktop. Review and trust the three [commands](hooks/hooks.json) to enable automatic continuation and reuse hints. Updates to those commands or scripts can require another review. The skills and automatic runner work without hooks. Local plugins, hooks and data do not automatically sync to cloud tasks.

## Turn a recurring task into code

Describe the goal in ordinary language. Include any limits you care about. Codex handles the files, commands and individual trials. Small local experiments default to three attempts. You can also start with `$heuristic:evolve` to select the workflow explicitly.

> 把重复的结账操作固化成 Playwright 测试。使用本地测试环境，保留所有断言，最多试四轮。

> Automatically optimize the intercept predictor. Maximize exact hits, keep predictions within bounds and leave the original file in place.

Codex checks for an existing solution and prepares a baseline, a judge, distinct training and reserved cases, and a task-specific proposal script. The `auto` runner sends that script the best source, training measurements, failures and remaining budget. It filters duplicate or blocked edits, ranks the options using comparable local history and tests the leader. Each round feeds the next one. A candidate must beat the best by the minimum gain and pass every guard. When a task needs fresh reasoning at every step, Codex can instead propose and measure edits directly in the same turn.

At the target, trial limit or exhaustion of ideas the runner closes training. It compares the original program with a staged `winner.<extension>` on reserved cases. Only a second improvement with passing checks publishes the tested file. The original remains intact. The training ledger records training outcomes separately from this final acceptance. The exported code can run independently of Codex.

### How automatic continuation works

- `UserPromptSubmit` recognizes common Chinese and English requests like the ones above, or a leading `$heuristic:evolve`, outside plan mode. It supplies the installed skill and a fresh path under `.heuristic/runs/<id>`. The hook uses conservative text patterns. Other phrasings can still invoke the skill implicitly.
- `Stop` can request one setup retry and then one continuation per progress point in an active run. A blocker reported as `Heuristic paused`, a stalled pass, a replacement prompt or a closed experiment ends the reminders.
- A successful export is indexed by a hash of the working directory and exact trimmed request. A later matching request gets the previous lab location. Codex reviews the files and runs `recheck` against the current baseline and training cases before reuse. This check leaves the original holdout and history untouched. The hooks store opaque IDs and progress in plugin data. They never save prompt text or read transcripts.
- `Interrupt` clears the marker and leaves the lab for inspection. Ask to resume that directory explicitly to continue. Host approvals and explicit user constraints still apply.

Only the [evolution runner](skills/evolve/scripts/evolve.py) launches reviewed proposal and judge scripts. The judge can run candidate code. Use an isolated test environment with disposable data and no production credentials. The timeout applies to each direct subprocess. The runner does not sandbox arbitrary code, protect hidden datasets from a hostile program or supervise external services. Keep privileged integrations outside the lab.

### Try the CPU example

The [intercept fixture](examples/intercept/spec.json) tests predicted landing coordinates after repeated reflections. The judge simulates individual ticks. The [proposal script](examples/intercept/propose.py) uses training misses to choose a motion rule and infer a period. It never reads the included [solution](examples/intercept/predict.py). Reproduce the complete search from the repository root with no model calls.

```bash
fixture=plugins/heuristic/examples/intercept
runner=plugins/heuristic/skills/evolve/scripts/evolve.py
work=$(mktemp -d)
python3 -B "$runner" --lab "$work/run" --db "$work/history.sqlite3" auto \
  "$fixture/spec.json" "$fixture/baseline.py" "$fixture/judge.py" "$fixture/propose.py"
cat "$work/run/winner.py"
```

In a measured run, aiming at the current position scored 2% on 400 training cases. Projecting velocity raised accuracy to 24.75%, reflecting the first overshoot to 75.25% and accounting for repeated reflections to 100%. On 1,000 distinct reserved cases the original scored 1.7% and the 127-byte predictor scored 100%. These results describe this discrete one-dimensional simulation. The public example includes its solution and seeds for reproduction. Use a fresh split for new experiments.

The [evolution workflow](skills/evolve/SKILL.md) documents the runner, [option format](examples/intercept/option.json) and [judge contract](examples/intercept/judge.py). Use a fresh lab and run ID for new experiments. To resume one, use the same `--lab` and `--db` followed by `auto` without file arguments. A completed run returns its verified record. Use `recheck path/to/baseline.py` to retest for reuse. The lab contains source snapshots, hashes, progress, short traces and final validation. Keep it private. The lab's `.gitignore` excludes its contents from normal Git adds.

## Compare decisions

> $heuristic:decide Compare three ways to speed up this query. Use project history, require the same totals and give advice only.

The seven stdio MCP tools are also CLI subcommands. `recall`, `rank`, `resume` and `review` read existing memory. `start` freezes a plan, `record` submits one observation and `finish` stops or invalidates a run. Only real measurements and explicit human feedback should be submitted. The server cannot verify the origin of supplied evidence. It never executes candidate programs.

Initial weights are 35% expected success, 25% fit, 20% maintainability, 10% cost efficiency and 10% safety. Only success is calibrated. The engine uses up to 256 comparable outcomes per strategy, a prior worth four observations, tag overlap and a 90-day half-life. Failed and successful attempts both matter. Inconclusive trials and invalidated runs do not affect new predictions. `review` compares original and adjusted forecasts using Brier scores on tried strategies. Smaller is better. The sample is selected, so past improvements offer no guarantee.

Run [the SQLite benchmark](examples/benchmark.py) in a temporary database or compare [editorial options](examples/editorial.json) without writing history.

```bash
python3 -B plugins/heuristic/examples/benchmark.py
cli=plugins/heuristic/skills/decide/scripts/heuristic.py
python3 -B "$cli" rank < plugins/heuristic/examples/editorial.json
python3 -B "$cli" schema
```

See the [decision workflow](skills/decide/SKILL.md) and [中文操作手册](skills/decide/references/guide.md) for scoring, history and recovery.

### Memory and privacy

The default file is `~/.heuristic/memory.sqlite3`. Local data is plaintext. A space groups project records. It does not restrict who can access them. Keep labels unique, sanitize evidence and never store credentials. Content returned to Codex enters the model context. The plugin does not fine-tune a model or run a background service. Use the same `--db PATH` on each CLI command if you choose a separate ledger.

Use `python3 -B "$cli" export shop` to inspect one space. Only the CLI accepts `forget shop --confirm shop` to permanently remove the selected space. This leaves separate lab directories alone. Uninstalling the plugin preserves the ledger.

## Design references

[Karpathy's autoresearch on DeepWiki](https://deepwiki.com/karpathy/autoresearch) and its [experiment protocol](https://github.com/karpathy/autoresearch/blob/228791fb/program.md) informed the fixed evaluator, baseline, single-change trials and explicit keep/discard decisions. Heuristic adds bounded continuation, persistent evidence weighting and a separate final holdout. The [Codex hook reference](https://learn.chatgpt.com/docs/hooks) describes the lifecycle events.
