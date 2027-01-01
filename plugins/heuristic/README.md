# Heuristic

Use Codex to turn feedback into better choices or into a small program you can run without the model. The decision engine and the code experiments share one local SQLite ledger. Python 3.11+ with SQLite is required on Linux or macOS.

## Install from dotcodex

From the repository root, register the marketplace once, then install the plugin.

```bash
codex plugin marketplace add "$PWD"
codex plugin add heuristic@frad-dotcodex
```

Start a fresh local Codex session. Open `/hooks` in the CLI or **Settings → Hooks** on desktop. Review and trust the five [hook events](hooks/hooks.json) to enable Observe, automatic continuation and reuse hints. Version 1.3.39 checks repeated, grouped and redirected tests, supports input validation before search and limits false promotions when small independent batches have unequal variability. Previously created labs retain their original rule. Updates to those commands or scripts can require another review. The skills and automatic runner work without hooks. Local plugins, hooks and data do not automatically sync to cloud tasks.

## Observe ordinary development

Ask for a feature or fix as usual. No metric, baseline or explicit skill invocation is needed. An explicit request to edit code without running tests can still produce an `uncertain` observation. Choose Decide for a comparison. Use Evolve for experiments with a reliable measure and a repeatable check.

> 给阅读库实现文章收藏和取消收藏，重启后保留，并补上测试。

1. Outside plan mode, `UserPromptSubmit` recognizes common Chinese and English development requests. “Tell me which tests fail and fix them” requests a repair. “Tell me whether to run the tests and update the index” only asks for advice. It checks the ten most recent observations for the same resolved working directory. Every referenced file must still match its SHA-256. Up to three records enter the model context, prioritizing file names mentioned in the request, then recency. Inspect the references and rerun relevant tests. Matching hashes say nothing about changed dependencies.
2. Work continues normally. `PostToolUse` looks for test summaries in Bash results, including unittest and pytest. It groups checks by working directory, runner and test arguments. A passing subset cannot clear a failing suite. The hook ignores tests directed outside the project or into a nested Git checkout. Application logs such as `ERROR:root:` do not by themselves mark a suite as failed. Failure categories and selected failing test names survive a successful rerun. If a suite failed to load, the next matching request includes guidance to keep regression tests runnable. Observe never executes project code or asks a model to grade the work.
3. `Stop` records changed source and test references once in the ledger. Each reference includes up to 12 symbol names. The hook compares up to 2,000 initial symbol fingerprints to prioritize new names. It reports `verified` only when the recorded suites passed on the final snapshot. Parallel hook updates and Stop share a lock so that independent results survive. A current failure yields `failed`. Missing, ambiguous or stale evidence yields `uncertain`. Rerun the same checks after edits. These labels describe observed results only. Dynamic scripts, different test selectors, truncated output and uncovered code limit what can be inferred. Interrupts and unchanged turns add no observations. An immediate reply such as “确认有效” or “确认有回归” in the same session can qualify that result.

Finish editing before starting a separate command for each suite. Observe ignores quoted commands and simple here-documents. It tracks literal `cd` commands and skips tests after grouped or conditional directory changes, including scratch copies in subshells. Multiple unittest summaries in one output cannot verify a suite.

If a check spans an edit, a loop or a filtered unittest summary, the hook can suggest a separate rerun once per turn. If a clean discovery run still cannot confirm an earlier subset, the hook can give one specific coverage reminder, even after the generic retry. Repeating discovery does not renew either reminder. Rerun that subset with the same selectors. Complete verbose discovery can only cover it if the earlier run identified the tests or a module that failed to load. A test count alone cannot establish coverage. The hook does not run tests itself. A simple `tee` before `tail` or a filter preserves failure evidence. The log path stays out of memory.

Codex can reject a command after `PreToolUse` without sending `PostToolUse`. An earlier unmatched check normally leaves the turn uncertain. Only a later, paired pass of the same suite on the same revision can resolve it, and only with a matching native process rejection. For this case the hook checks up to 256 KiB appended to the local session file after the earlier call started. It matches the host call ID by hash. It never copies transcript text into the marker, ledger or prompt. Missing receipts, other sessions, printed messages and more than eight outstanding checks cannot establish verification.

Every recognized test command, including one followed by diagnostics, needs matching `PreToolUse`, `PostToolUse` and `Stop` fingerprints. The fingerprint covers source files and common configuration inputs (`.json`, `.jsonc`, `.yaml`, `.yml`, `.toml`, `.ini`, `.cfg`, `.conf`, `.properties` and `.lock`). Configuration paths and contents stay out of observation records. The comparison cannot detect changes reverted between snapshots or changes to unobserved inputs.

Observe matches shell “command not found” diagnostics to local invocations. It skips ambiguous names used both inside and outside the project. A final exit 127 attributable to a later missing command leaves an earlier, complete unittest result intact. A missing runner leaves its suite unverified.

If the shell cannot find `apply_patch`, `PostToolUse` suggests the host editing tool once during that turn. A later matching request can recall that caution. With a current or recalled warning, the hook catches a local patch here-document missing its closing delimiter before the shell runs. It leaves complete patches and tool probes alone. Only a subsequent verified edit of the same file can carry it across revisions, while the failure remains among the ten latest project observations. Restoring an earlier revision cannot import a later warning. Observe stores fixed failure categories and leaves the test outcome unchanged by editor advice.

Run one suite per tool call and keep the summary. A failure visible through `grep`, `rg` or `head` is useful evidence. A selected excerpt alone cannot verify success, and an empty result cannot clear a failure. Commands that might edit the project before testing and ambiguous directory changes can leave a result unverified.

If a command runs the same local unittest selector more than once and the summaries are incomplete, a separate pass of that selector on the final source can resolve the uncertainty. This applies only when the batch showed no failure. A single discovery command that emits extra summaries also needs a separate retry. A clean batch preserves earlier independent checks. A failed batch stays separate so that rerunning just its last selector cannot erase a failure. Observe discards diagnostics that it cannot attribute to one project and runner.

If a shell command edits tests and runs a module, class or method, the tested revision can be uncertain. You can rerun that exact selector alongside others in the same directory. Use a separate `python3 -m unittest -v` command with explicit selectors and complete output. Observe checks that the selected tests actually ran. A discovery count, a filtered result or a single method from the class cannot establish that coverage.

An explicit request for a feature can also ask to preserve existing behavior or include a shell command such as `echo "exit=$?"`. Before retrieving project history, Observe looks for a requested edit, including one linked to a separate restriction or reporting instruction. For example, “Fix article search and report the test results in your answer” requests an edit. “Only tell me whether to add an endpoint” does not. A Chinese purpose clause such as “为了验证关闭后记录能否保留” can accompany an explicit edit. A possible change mentioned only in that clause does not start observation. A direct question or an instruction to leave the code untouched still suppresses observation. An exit-status command does not grant permission to start an experiment.

For a single local unittest invocation, Observe recognizes a literal output path even outside the project. Overwrite the log, immediately print the test process exit status and read back the same path in one command. For example, `python3 -m unittest discover -v > check.log 2>&1; echo "exit=$?"; cat check.log`. A summary filter must preserve the anchored `Ran`, `OK` and `FAILED` lines together. Filtered output cannot prove coverage of individual test names. The hook uses the tool result and never opens the log. If the command is ambiguous, run the suite directly.

A verbose rerun can cover a previous passing subset if both runs list every test and the new list includes all the earlier names. The hook compares temporary hashes of up to 256 names per suite and 512 per turn. A module that failed to load needs a successful retry or a complete verbose discovery run that lists tests from that module. A loader traceback can reveal a discovery failure even when the header was clipped. A plain import error only prompts a dependency check.

Stop handles persistence. During Observe, `PreToolUse` denies the Heuristic MCP tools `start`, `record` and `finish`. Explicit Heuristic Decide requests bypass Observe. This guard applies to matching host tool calls. It cannot block a separate process from modifying the ledger.

If a previous test module failed to load, the first passing root `unittest discover` run on the unchanged project can remind Codex to keep new imports inside individual tests until the implementation exists. This once-per-turn reminder neither runs checks nor blocks edits.

When a verified edit updates a matching test file, its record can retain a discovery warning linked to the original failure fingerprint. A passing root `unittest discover` run can also carry the warning from an unchanged `test_*.py` file to a changed `test_*.py` file in the same directory. This preserves a precaution across sessions without reporting a new failure. If the referenced files subsequently change outside that history, the record no longer matches. Positive feedback cannot override a failed or uncertain result.

Observe makes no additional model requests and never starts a training loop. Its separate SQLite table stores a directory hash, timestamp, fingerprint, relative paths, source hashes, selected symbol names, check summaries, failure labels and optional feedback. It omits prompt text, source bodies, raw commands and logs. Names may still be sensitive. Temporary session markers contain fingerprints and check metadata. Discussion, cancellation and development detection use text patterns and can miss unusual phrasing.

The hook skips hidden files, nested Git checkouts, common build and dependency directories, symlinks, sensitive-looking paths and files larger than 512 KB. It bounds scans at 10,000 entries, 2,000 recognized files and 24 MB, and skips recording more than 24 changed sources or deletions alone. To disable Observe, create `.heuristic/observe.off` in the working directory or set `HEURISTIC_OBSERVE=0` in the hook environment. To inspect or delete only a project's observations, use the same working directory as the original request.

```bash
observer=plugins/heuristic/skills/decide/scripts/observations.py
python3 -B "$observer" --project /path/to/project list
python3 -B "$observer" --project /path/to/project forget --confirm PROJECT_KEY_FROM_LIST
```

## Turn a recurring task into code

Describe the goal in ordinary language. Include any limits you care about. Codex handles the files, commands and individual trials. Small local experiments default to three attempts. You can also start with `$heuristic:evolve` to select the workflow explicitly.

> 把重复的结账操作固化成 Playwright 测试。使用本地测试环境，保留所有断言，最多试四轮。

> Automatically optimize the intercept predictor. Maximize exact hits, keep predictions within bounds and leave the original file in place.

Codex checks for an existing solution and prepares a baseline, a judge, distinct training and reserved cases, and a task-specific proposal script. The `auto` runner sends that script the best source, training measurements, failures and remaining budget. It filters duplicate or blocked edits, ranks the options using comparable local history and tests the leader. Each round feeds the next one. A candidate must beat the best by the minimum gain and pass every guard. When a task needs fresh reasoning at every step, Codex can instead propose and measure edits directly in the same turn.

At the target, trial limit or exhaustion of ideas the runner closes training. It compares the original program with a staged `winner.<extension>` on reserved cases. Only a second improvement with passing checks publishes the tested file. The original remains intact. The runner drops reserved-case traces and retains aggregate measurements and checks. The exported code can run independently of Codex.

A failed baseline leaves the assigned lab path available. Fix the prerequisite and retry the original setup command. Each new lab has its own identity. Another lab cannot claim its training results by repeating a run ID.

Compute every regression check on both splits. Select the input batch by split, then use the same comprehension to check every case. You can choose between existing collections or replace the training batch on holdout with a generator call such as `cases = reserved_cases(int(os.environ["HEURISTIC_HOLDOUT_SEED"]))`. Pass only the reserved seed to the generator. Compute scores and collect failures after selecting the batch. A training trace can reuse local iteration names. Mutations of an enclosing error collection still count as writes. Limit only the diagnostic trace to training. The [judge check](skills/evolve/scripts/judge_guard.py) rejects common Python guards that depend on a flag, counter or error collection updated in only one arm of a literal split comparison. This check runs before measurement and before reusing old experiments. It cannot prove that arbitrary code, helpers or datasets implement the intended metric. Verify exported programs independently.

If independent tests disprove the original result, withdraw the affected trial with `finish` and `invalidate: true`. A matching withdrawal in the original ledger blocks `recheck` before measurement. The historical experiment and artifact remain available for audit. An incompatible new request alone does not invalidate the original evidence.

Keep the runner in the foreground until it exits. Allow time for all training and validation measurements. In Codex, continue waiting on the same tool session if it yields. Ending the shell can kill a detached job during the only holdout. The Evolve hook checks common background commands before launch. Wrappers can hide the actual command.

Both `auto` and `trial` save the selected edit and its measurement before recording the result in SQLite. If a ledger write fails after that checkpoint, resume an automatic step with `auto` and no file arguments. For a manual step, repeat `trial` with the same option and source. A process lost before the checkpoint can require another measurement. Once the holdout starts, an interruption leaves the lab sealed. Never tune on that split or rerun it.

Before a new `auto` lab starts, the runner checks the proposal script for syntax errors and common uses of `sys.stdin` without a binding for `sys`. Fix setup errors and retry in place. This check does not execute the script and cannot detect arbitrary runtime errors.

If the proposal script fails before selecting an edit, the error reports the remaining budget. Check `status` and retry a transient interruption with `auto` once. For a persistent failure in an active lab with no pending step, Codex can continue with `trial OPTION SOURCE` in that lab. The generator stays frozen. The existing ledger, guards, trial limit and single reserved comparison still apply.

For randomized judges, fix the generator in advance and read `HEURISTIC_HOLDOUT_SEED` only on the reserved split. After sealing, the runner draws a fresh seed for each pair of original and export measurements. Training and recheck receive no reserved seed. The judge is responsible for keeping the splits disjoint.

Keep scored inputs disjoint across training and validation, including boundary cases. Use shared regression fixtures only as pass/fail checks. Different seeds alone cannot ensure separation. Check for unintended duplicates and vary input structure. A constant offset or a renamed identifier can leave the entire decision path unchanged. During setup the runner catches a common source of overlap in Python judges when a builder copies fixed input rows, adds cases and returns the combined list for averaging. Static checks cannot establish independence for arbitrary code. Verify the input partitions separately.

### Check input validity before measurement

New judges can define a top-level `def heuristic_validate_inputs():` that checks the finished inputs without running any program. Check the task's preconditions on each training, fixed holdout and regression case after all transformations. For example, concatenating valid batches can break a constraint at the join. Check that complete scored inputs are disjoint. Validate newly seeded inputs when the generator creates them.

Keep scoring under `if __name__ == "__main__":`. On initial setup, the runner loads a copy of the judge alone in a temporary directory with no source argument, repeat index or reserved seed. The function must return the boolean `True` without output within the judge timeout. A failure stops setup before any measurement or history write. Correct the data and retry in the same lab. Success records `inputs_validated` in the lab state. This check costs one Python process, consumes no trials and does not run again on resume or recheck. Existing judges without the function use the original protocol. The runner cannot infer arbitrary input constraints or prove that a judge checks them correctly.

### Measure a noisy metric

For exact counts on fixed inputs, keep one measurement and omit `min_gain` unless the user specifies a minimum. A reduction of 0.075 reads per lookup is a strict improvement.

For variable measurements such as elapsed time, set an odd `repeats` in the spec. The default is 1. With `"repeats": 3` and `"max_trials": 7`, the runner can try two candidates. Each reserves three training executions and one slot stays unused. Baseline setup uses three separate calls. A single sealed comparison, if needed, uses three more calls per program. A later `recheck` uses training data only, with the same count per program. Respect any total execution limit when planning these costs.

Choose the sampling design **before** measuring anything. Check all guards on every reading. The difference between medians must improve strictly and meet the user's `min_gain` on both splits. Training compares to the incumbent. Holdout and recheck compare the finalist to the original, including their original training readings. Only the holdout can authorize an export.

- Omit `sampling` or set `"sampling": "paired"` for matching cases, such as a different input size at each index. Use this default if unsure.
- Set `"sampling": "independent"` for independent repetitions of the same workload, such as timings of equivalent batches after warm-up. The two splits must use distinct inputs from comparable workloads on the same scale. Use paired measurements if the index determines difficulty. Do not infer independence from the readings or switch rules after seeing a score.

With repeats enabled, the judge receives a zero-based `HEURISTIC_REPEAT_INDEX`. Use the same case schedule for each program. The shared seed controls inputs even in independent mode. Independence refers to measurement errors such as timing jitter. For timing, warm up each program outside the measured region. The baseline runs first in training. The finalist runs first in validation and recheck to expose first-batch effects. This reversal costs no extra measurements. It cannot rule out drift or contention.

#### Matched cases

New paired labs use `median-paired-v3`. Every matching pair must improve. After two or more attempts, the smallest paired gain in each split must also reach half of that split's difference between medians. This additional check applies to validation and recheck only.

For example, times of 9.9, 10.0 and 10.1 ms falling to 9.86, 9.95 and 10.055 ms save 0.04, 0.05 and 0.045 ms. The spread of those savings is 0.01 ms. When that spread is at most a quarter of the smallest saving, the noise threshold can fall to four times the spread. Validation checks this condition across **all** training and fresh pairs together. A repeatably small saving can then pass despite large differences between cases.

For more variable gains the runner applies these checks.

- For each batch subtract half the smaller of the two ranges from the reference range. Training also requires at least half the original baseline range. Validation keeps the larger batch threshold. An unusually large win cannot raise the threshold above the original full range.
- Both median gains must cover their own range of paired gains, or one must cover the wider baseline range. Add the smaller range from each batch. If that sum is less than 75% of the sum of the two baseline ranges, require the original full training range on training and the wider baseline range on validation.

The top-level `effective_min_gain` in paired mode is the larger of the requested minimum and the initial baseline range. Read each decision's `effective_min_gain` for the actual median threshold. A failed consistency check can still block a gain above it.

#### Independent readings

New independent labs use `median-independent-v6` for three readings and `median-independent-v5` for five or more. The positions of the readings carry no information. Each comparison estimates the standard error of the mean difference as `E = sqrt((variance_before + variance_after) / n)` with sample variances and `n` readings per program.

- The median gain must reach `E / 2`. The mean gain must be positive and reach `E`. Both must also meet the requested minimum. On fresh data the mean gain must additionally cover three standard errors of the reference mean and `E + min_gain / 2`. A mean exactly at a positive minimum can pass when the estimated error is at most half that minimum and the other checks pass.
- Two individually quiet batches can hide a shift between them. As an extra veto only, combine the two batches for each program. Let `R` and `C` be the resulting reference and candidate ranges. A strong training score cannot offset a failed fresh comparison.
- For three readings per batch, start with the largest of `R - C / 3`, `R / 2 + 0.375 * min(R, C) - 1.25 * max(0, C - R)` and `0.6 * (C - R / 4)`. The first and last terms discount some variation in the other program. The middle term gives extra weight to comparable ranges.
- In v6, reduce only the discount from the narrower range when the wider range exceeds 1.5 times the narrower one. Let `S` be the narrower range, `L` the wider range and `D` the absolute difference between the two batch means for the narrower program. Reduce `S` by `min(S, max(0, 2L - 3S), (3D + max(0, L - 2S)) / 2)` where it appears in `C / 3` or `R / 4`. This limits the effect of a shift between batches and of extreme range differences. Take the maximum again. Both versions raise the resulting threshold by 20% after multiple attempts.
- For this small batch veto, compare the reference mean with a candidate estimate that weights its mean three parts and each endpoint one part. This gives each extreme more influence when readings cluster at one end. For example, several fast readings can hide one slow response. The same adjustment can favor a candidate with one unusually good response. The unadjusted means, medians and checks must still pass separately on both splits. The report keeps the actual combined mean gain and expresses the adjustment in `combined_floor`.
- Five or more readings give a better estimate of the mean, but individual workloads can still vary widely. For these larger batches, require both `sqrt(3 / n) * max(0.75 * R, 0.55 * C)` and `max(2.5 * A, 1.5 * sqrt(A² + B²))`. Here `A` and `B` are the observed population standard deviations of all baseline and candidate readings, respectively. Raise the larger of these thresholds by 10% after multiple attempts. The fresh mean gain must independently cover 1.5 times the population standard deviation of the fresh candidate readings. This protects against a jump in variability after training. Also require the worst candidate reading to beat or match the worst reference reading by at least `C / 8` in the requested direction. Only the verdict appears in `support.tail_passed`.
- The top-level `effective_min_gain` is the requested minimum. Each trial and validation reports its own median threshold and `support` with the mean gain and threshold. Validation also reports the combined comparison. `uncertain_gain` means the median passed but the supporting checks failed.

These margins are empirical heuristics. They do not establish statistical significance. They put more weight on fresh reference noise and penalize candidate variability. Three readings can miss small gains and accept lucky results, especially when the candidate is noisier. Given the same measurements, v6 can reject a v5 winner but cannot turn a v5 rejection into a promotion. Some real improvements will be lost. Budget repeats in advance. More repeats reduce the number of distinct candidates under the same cap. The dispersion check can reject a precise but small effect relative to ordinary variation. It does not guarantee higher retention with more repeats.

#### Costs and compatibility

Unmarked labs retain the original full-range policy. Existing `median-paired-v2` labs retain the original paired policy without the extra selection check. Existing `median-independent-v1` experiments retain the original scaled range check at every repeat count. Existing `median-independent-v2` experiments retain the additional dispersion check for five or more readings. Both keep the original fresh mean floor without the extra half-minimum term. Three-reading `median-independent-v3` labs retain `max(R - 0.275 * C, 0.56 * C)` with a 10% increase after multiple attempts and no endpoint adjustment. Longer `median-independent-v3` batches retain the 1.6 joint multiplier without a worst-reading check. Three-reading `median-independent-v4` labs keep the endpoint adjustment and their original `max(R - C / 3, 0.8 * R - 0.75 * max(0, C - R), 0.52 * C)` threshold. Three-reading `median-independent-v5` labs keep the full range discounts on resume and recheck. Each rule has separate ranking history.

Inspect `budget.charged` for reserved training slots and `measurements` for attempts per batch. Each batch yields one decision. An incomplete batch is inconclusive and its slots stay spent. Retry through Evolve. A scalar Decide `record` cannot complete a lab trial. New repeated runs match the saved batch to the ledger by digest before replaying a committed decision. Interrupted labs from the initial paired preview retain the exact ledger plan for that step. If a committed batch predates digests, the runner checks its saved readings and recomputes the decision before resuming. The earlier ranking cohort stays separate. If interrupted during measurement, the runner counts the pending attempt and discards the partial score. Training samples stay in the lab. The runner retains only aggregate validation results and excludes incompatible repeat policies from ranking. Equivalent numeric minimums such as `0` and `0.0` share history.

### How automatic continuation works

- `UserPromptSubmit` recognizes common Chinese and English requests like the ones above, or a leading `$heuristic:evolve`, outside plan mode. It supplies the installed skill and a fresh path under `.heuristic/runs/<id>`. The hook uses conservative text patterns. Other phrasings can still invoke the skill implicitly.
- Use `--assigned` from a current Codex shell call in the original project directory. The runner checks the thread, directory and `CODEX_TOOL_CALL_ID` against the last 32 shell call hashes recorded by `PreToolUse` for that turn. Delayed calls from earlier turns cannot resolve a replacement assignment. If the host omits the call ID, or for a subdirectory, queued command or earlier export, use `--lab PATH` with the original absolute path. Avoid queuing a command that resolves a live assignment.
- Set `"run": "assigned"` in the new specification. Both `--assigned` and an explicit path matching the current assignment freeze the actual run ID without changing the input file. Without a hook assignment, choose a unique run ID yourself.
- One request gets one new lab. After the target, trial limit or exhaustion, unused trials expire. With a shared writable home and `CODEX_THREAD_ID`, the runner checks an opaque per-thread marker under `~/.heuristic/active/` before initializing a lab. It refuses a different path even after early completion. Status, recheck and resume remain available. Without this marker, including a read-only home with plugin-only hook state, Codex must enforce this limit across labs.
- For direct optimization requests such as `Automatically improve src/parser.py function parse`, the hook records the source digest and extension at submission. With the shared active marker, new setup and `recheck` require those same bytes and extension. Keep demonstrations outside the source. A changed baseline needs a new evaluation. This check covers one recognized file and symbol at the start of the request. It skips indirect references, sensitive paths, symlinks, nested checkouts and files over 512 KB. It cannot detect later edits within a turn, verify dependencies or protect an unassigned run.
- Use the requested metric. Count repeated events unless the user requested distinct events. All candidate checks, including correctness probes, belong in the runner's trial budget. During setup, inspect syntax and test the baseline on training cases only.
- `PreToolUse` catches common attempts to execute proposal sources in inline Python or invoke `judge.py` directly on a candidate or the reserved split. Before promotion it also checks for top-level comparisons of two locally defined functions on the same inputs, including a here-document written with `cat` and run in one shell call. It only inspects text supplied in that call. It cannot police arbitrary scripts, separate file writes and executions, or the meaning of a generated judge. Review the commands and verify the metric independently.
- `Stop` can request one setup retry and then one continuation per progress point in an active run. A blocker reported as `Heuristic paused`, a stalled pass, a replacement prompt or a closed experiment ends the reminders.
- A successful export is indexed by a hash of the working directory and trimmed request. The hook recognizes equivalent openings such as “请帮我自动优化” and “自动改进”, or “Please automatically optimize” and “Automatically improve”. For explicit reuse requests that name one file and symbol, a second opaque index can suggest an export even if the rest of the wording changed. Check the current constraints before reuse. The fallback recognizes a few named-target formats and performs no semantic search. Older entries remain discoverable with the original wording.
- Codex still uses the model to review the task and run `recheck` against the current baseline and training cases before reuse. This check leaves the original holdout and history untouched. Evolve hooks store opaque IDs, progress and, for a recognized target, a digest and extension. They neither save prompt text nor read transcripts. Observe separately checks for rejected test launches as described above.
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

For code evolution, a training `keep` advances the current experiment. Only the exact program that passes the holdout contributes a positive example to `rank`, `recall` and `review`. Measured discards still inform comparable experiments. Use `resume` or CLI `export` to audit all trials. The separate decision workflow has no holdout and keeps its existing scoring rules.

Use the evolution runner's `status` for a whole experiment. Each trial has its own ledger entry. Pass the exact `space` and `run` from that trial to the decision tool `resume`. For example, the first trial of `search` uses `search.1`.

When upgrading from 1.2.0, repeat `finalize` in a trusted, completed lab with its original ledger to reconcile its training records without remeasuring. Automatic labs can also use `auto` without arguments. Older records cannot be reconciled from SQLite alone. If a new run published the winner but stopped before updating memory, the same retry completes that update.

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
