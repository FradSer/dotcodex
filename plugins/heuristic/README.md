# Heuristic

Use Codex to turn feedback into better choices or into a small program you can run without the model. The decision engine and the code experiments share one local SQLite ledger. Python 3.11+ with SQLite is required on Linux or macOS.

## Install from dotcodex

From the repository root, register the marketplace once, then install the plugin.

```bash
codex plugin marketplace add "$PWD"
codex plugin add heuristic@frad-dotcodex
```

Start a fresh local Codex session. Open `/hooks` in the CLI or **Settings → Hooks** on desktop. Review and trust the three [commands](hooks/hooks.json) to enable automatic continuation. Updates to those commands or scripts can require another review. The skills also work without hooks, but the host cannot automatically resume a premature stop in that mode. Local plugins, hooks and data do not automatically sync to cloud tasks.

## Turn a recurring task into code

Start your prompt with `$heuristic:evolve`. Make the permitted scope and desired result explicit.

> $heuristic:evolve Turn our repeated checkout walkthrough into a Playwright test using the local fixture. Try up to four changes. Minimize flaky failures with a fixed seed set, preserve every assertion and verify the result on fresh cases. Leave the original file in place.

Codex prepares the baseline, a trusted judge and separate training and reserved cases. It reads training failures, proposes edits, ranks them against similar attempts and runs one candidate at a time. The CLI snapshots each source and checks that the judge, evaluation spec and retained code haven't changed. A candidate must improve the primary metric and pass every regression check. The best version advances only after meeting the minimum gain.

At the target or trial limit the CLI closes training before evaluating the original and best code on the reserved cases. A second improvement with passing checks exports `winner.<extension>`. No file is exported for a failed check or a baseline that already meets the target. The original source remains untouched. The training ledger records training outcomes separately from this final acceptance.

### How automatic continuation works

- `UserPromptSubmit` recognizes an explicit leading `$heuristic:evolve` outside plan mode. It assigns an experiment directory such as `.heuristic/runs/<id>` under the working directory. It keeps an opaque marker and progress counter in the plugin data directory. It does not store prompts or read transcripts.
- `Stop` requests another pass only for that active turn with budget remaining. The first early stop gets a reminder. Subsequent reminders require more completed trials. A missing or closed experiment, a stalled pass or a replacement prompt ends continuation.
- `Interrupt` clears the marker and leaves the lab for inspection. Ask to resume that directory explicitly to continue. Host approvals and explicit user constraints still apply.

The hooks only inspect local state. The [evolution runner](skills/evolve/scripts/evolve.py) executes a reviewed judge through the host's ordinary permissions. The judge can run candidate code. Use an isolated test environment with disposable data and no production credentials. The runner enforces a timeout for the judge process. It does not sandbox arbitrary code, protect hidden datasets from a hostile program or supervise external services. Keep privileged integrations outside the lab.

### Try the CPU example

The [intercept fixture](examples/intercept/spec.json) asks a function to predict a horizontal landing coordinate after repeated reflections. The judge simulates individual ticks. The [exported predictor](examples/intercept/predict.py) uses a periodic projection and makes no model calls. Run these commands from the repository root.

```bash
fixture=plugins/heuristic/examples/intercept
python3 -I -S -B "$fixture/judge.py" "$fixture/baseline.py" train
python3 -I -S -B "$fixture/judge.py" "$fixture/predict.py" holdout
```

In a measured run, aiming at the current position scored 2% on 400 training cases. Projecting velocity raised accuracy to 24.75%, reflecting the first overshoot to 75.25% and accounting for repeated reflections to 100%. On 1,000 distinct reserved cases the original scored 1.7% and the 127-byte predictor scored 100%. These results describe this discrete one-dimensional simulation. The public example includes its solution and seeds for reproduction. Use a fresh split for new experiments.

The [evolution workflow](skills/evolve/SKILL.md) documents the runner, [option format](examples/intercept/option.json) and [judge contract](examples/intercept/judge.py). Use a new lab and run ID for each experiment. The lab contains source snapshots, hashes, progress, short traces and final validation. Keep it private. The local `.gitignore` inside the lab excludes its contents from normal Git adds.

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
