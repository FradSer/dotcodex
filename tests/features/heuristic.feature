Feature: Heuristic decision support
  Heuristic compares options and learns from measured trials within a project.

  Scenario: Observe ordinary development without asking for a metric
    Given a user requests a feature in a local project
    And a feature can include cancel or pause actions without canceling development
    And asking to run checks separately in Chinese does not mean "do not run"
    And a Chinese development request remains actionable regardless of whether an optional step can run
    But a feasibility question or an explicit request for discussion still remains read-only
    And a request to implement a change without running tests remains passive and unverified
    But a ban on execution still prevents training, rechecks and advice-only observations
    And the initial context recommends separate checks and exact retries when testing is allowed
    When the developer changes code and tests and the host reports test results
    Then Stop records changed file references, checks and failure categories once
    And a later feature request gets applicable evidence before the first edit
    And new symbols in a large test file take priority over unrelated existing names
    But changed references, other projects, discussions and canceled work cannot authorize reuse
    And tests missing or preceding the last change leave the outcome uncertain
    And a test command at the end of a shell script can report a failing then passing suite through tail
    And a failure visible through grep or head survives the next successful full run
    But a filtered success alone cannot verify a suite or erase its earlier failure
    But writing commands as quoted data or a here-document cannot supply a test result or shadow a real test
    And a trailing command cannot conceal a failed suite or verify edits after a passing suite
    And every suite needs matching source and configuration fingerprints before and after the same tool call and at Stop
    And a fingerprint cannot be reused for a different command or turn
    And printing the exit code, showing Git status or checking Python syntax preserves the test summary
    And a verbose passing suite can renew an earlier passing subset when it lists all of its tests
    And when the earlier subset lacks test names the hint asks only for the original selectors
    And if a truncated discovery pass leaves a prior check stale the hook asks once for matching evidence
    And after a generic retry, a clean discovery run can request the missing subset evidence once
    But repeated discovery cannot renew that request or clear an unidentified subset
    But neither a test count nor the reminder can renew the earlier subset
    But a passing summary from an earlier suite cannot verify an empty final test run
    And several passing summaries together can preserve an independent pass but cannot verify changes on their own
    And a failed full run in a batch cannot be cleared by retrying only its passing subset
    And when one local discovery shares output with an unidentified second suite it stays uncertain
    But a new standalone discovery in the same directory can verify the final version without importing the other diagnostics
    But a failure before an intervening edit or restore cannot grade the final revision
    And mixing tests from another directory cannot attribute its failure to a local suite
    And a test summary containing errors cannot prove success
    And a suite that could not load during development supplies a discovery warning on reuse
    And the first passing discovery run on unchanged sources reminds the agent how to keep earlier tests runnable
    But later passes, changed sources and unrelated observations produce no such reminder
    And a truncated unittest loader traceback still identifies a discovery failure
    But an import error inside a running test only suggests checking the import
    And a failed module import can be resolved by a complete discovery rerun listing that module
    But dropping or omitting the failed module cannot verify the fix
    And after a clean rerun updates that test file the next request still gets the warning
    And a new verified sibling test can preserve the warning from its unchanged neighbor
    But unrelated test directories and unverified edits cannot inherit it
    And a missing shell editor remains a precaution after a successful fallback and test run
    And the first failed shell edit gives an immediate, private hint without another model request
    And after a matching editor failure an unterminated patch here-document is caught before shell execution
    But complete patches, editor probes and commands outside the project remain available
    And a verified revision of the same file can recall a recent editor problem without inheriting old results
    But unrelated files and failures outside the ten most recent observations cannot supply that hint
    And a missing command alone cannot verify or fail the feature
    But private command names, printed diagnostics and failures outside the project are not learned
    And a mixed-directory shell result cannot attribute a same-name command failure to the project
    And a failed directory change cannot establish that a command ran inside the project
    And a missing command after a local suite cannot turn its passing summary into a failed check
    But the new observation does not report that error as its own or reuse obsolete file references
    And Python diagnostic runs count but a separate working copy cannot verify or fail the project
    And test results from a subshell in a scratch copy cannot replace project results or contribute failures
    And an explicit test path outside the project cannot supply a passing check
    And a passing subset cannot clear a failing suite even if both use the same runner
    And a failure before a later untested edit remains a warning without grading the final code
    And explicit feedback can qualify the previous observation in that session
    But positive feedback cannot overwrite a failing or unverified check
    And the host rejects manual Heuristic trial writes during a passive development turn
    But an explicit Decide request, a read-only tool or another plugin is unaffected
    And no prompt, source body, raw test output or guessed score is stored

  Scenario: Keep test results tied to the code that ran
    Given two suites run in parallel on the same revision
    When one passes and the other fails
    Then both results survive and Stop reports the failure once
    And a late result cannot reopen a stopped or replaced turn
    But a pass from an unpaired hook or a test that loaded old code cannot verify the new code
    And a host rejection can retire an earlier pending check only after a paired pass of the same suite and revision
    But another session, printed messages, missing receipts, a pending rerun or a passing subset cannot retire it
    And an ambiguous passing summary prompts one separate retry without granting verification
    And a failure through tee and a filter survives a clean rerun without storing the log path
    And editing a test input such as settings.json invalidates the pass without recording the configuration
    And a nested Git working copy cannot grade the enclosing project through a command, working directory or test path
    And a passing unittest summary with handled error logs remains a pass

  Scenario: Compare options without starting an experiment
    Given an explicit request for $heuristic:decide with a set of proposed strategies
    When the user only wants a recommendation
    Then the engine excludes blocked or over-budget strategies before scoring
    And it can return a ranking without creating a database

  Scenario: Reuse comparable observations after a restart
    Given a frozen evaluation protocol, baseline, checks and trial budget
    When one strategy regresses and a second improves the metric and passes every check
    Then only the second strategy advances the baseline
    And a new process can rank the same options using both measured outcomes
    And a different project or protocol cannot contribute evidence to that ranking

  Scenario: Protect the quality of feedback
    Given a previously submitted observation
    When the same step is submitted again
    Then an identical retry is counted once and conflicting evidence is rejected
    And inconclusive observations and invalidated runs are excluded from learning
    And review compares the stored forecasts against the observed outcomes

  Scenario: Install the local decision tools
    Given Heuristic is installed from frad-dotcodex
    When Codex launches the packaged stdio server
    Then recall, rank, start, record, resume, finish and review are available
    And the CLI can resume the same run
    But permanent deletion is only available on the CLI with explicit project confirmation

  Scenario: Keep a tooling warning in chronological order across revisions
    Given an earlier verified file and a later untested revision where the shell editor was missing
    When the project restores the earlier file before the next request
    Then the earlier verification carries no warning from the later revision

  Scenario: Reject out-of-domain inputs before the first measurement
    Given a new judge declares a data-only input check
    When a transformation breaks an input precondition in the reserved cases
    Then setup stops before measuring a program, creating a lab or writing history
    And the diagnostic contains no case data or judge output
    And correcting the judge allows a fresh setup with the entire budget
    But an existing judge without an input check keeps its original invocation protocol

  Scenario: Evolve a program using feedback without changing its judge
    Given a trusted evaluator, baseline source, regression checks and fixed trial budget
    When Codex proposes a new source file using the previous training trace
    Then only a strict improvement with passing checks replaces the current best
    And the run preserves the baseline, candidate snapshots and measured outcomes
    And edits to the judge or current best block further trials

  Scenario: Recover when an automatic proposal script remains broken
    Given an authorized experiment has remaining trials and its generator crashes before selecting a candidate
    When the same frozen generator still fails after a restart
    Then the CLI reports the remaining budget and a same-lab trial command without copying the generator log
    And the Stop continuation describes the same recovery path without an open-ended retry loop
    And the agent can submit a fresh proposal through trial without replacing the frozen generator
    And the original measurements, guards, budget and single reserved comparison still apply
    But changed evaluation inputs cannot be bypassed by switching to trial

  Scenario: Resolve the assigned lab and run without copying opaque identifiers through the model
    Given an automatic request has a local assignment for its thread and working directory
    When the runner uses --assigned and a spec with the reserved run name "assigned"
    Then it freezes the assigned ID in exactly one lab without changing the input spec
    And replaying setup with the original inputs cannot spend the budget again
    But changed inputs, another directory, another thread and a consumed assignment cannot use that shortcut

  Scenario: Pin the run to the request even when the runner starts in another directory or starts late
    Given two automatic requests in one thread use the reserved run name "assigned"
    When each starts from a subdirectory with its explicit assigned lab path
    Then their trials use distinct run IDs and replay never scores either trial twice
    And a delayed shell call from a superseded request cannot claim the current lab through --assigned
    And only the current turn's approved calls can resolve the shortcut after replacement

  Scenario: Keep a long measurement attached to its host shell
    Given a turn has an active optimization assignment
    When a shell command would detach the runner before the sealed comparison finishes
    Then the hook requests a foreground run before the command can reserve a trial
    And normal foreground redirects, unrelated commands and passive observation still work
    And recovery never restarts an interrupted holdout

  Scenario: Keep a named source reusable across sessions
    Given an optimization request directly names one project file and function
    When the agent adds a demo or rewrites the baseline before setup
    Then the assignment refuses the changed source before opening the lab or measuring
    And the same assignment accepts the original bytes and extension
    And a later session can recheck against the unchanged project file
    But an archived copy cannot stand in for a different named source
    And incidental references and unnamed experiments can use synthetic controls

  Scenario: Keep a broken proposal entry point out of a new lab
    Given a Python proposal script has a syntax error or reads sys.stdin without binding sys
    When automatic setup would freeze the script
    Then the runner requests a correction before running either program or writing an experiment
    And the corrected script can start normally at the same path with its full budget
    But failures while proposing edits still recover in the original lab

  Scenario: Resume only the original experiment and charge each measured candidate once
    Given a request has one assigned lab and a fixed trial budget
    When baseline setup fails and the missing prerequisite is restored
    Then setup can retry in the assigned lab without overwriting an existing experiment
    And a second lab cannot reuse the first lab's active or completed trial by retrying its run ID
    And both manual and automatic trials recover a saved measurement after a ledger write failure
    And retrying the same step does not run the judge again or exceed the budget

  Scenario: Promote a reusable program only after fresh evaluation
    Given the training phase has produced a better program
    When the user finalizes the run
    Then the original and best program are evaluated on the reserved split
    And only a verified improvement produces a standalone file
    And no further training can use this run's reserved feedback
    And the MCP service cannot execute candidate code

  Scenario: Distinguish a repeatable gain from variation in a noisy metric
    Given a frozen odd repeat count and a budget of candidate training executions
    When Evolve measures the baseline and each proposed program
    Then it compares medians and requires every guard on every measurement
    And every matched reading must improve and the median must meet the requested minimum
    And each proposal reserves a full batch against the budget but creates one ledger entry
    And a missing measurement is inconclusive and a retry cannot spend that batch twice
    And only compatible measurement protocols contribute to strategy ranking
    But single measurements still accept any strict gain unless a minimum was specified

  Scenario: Preserve a small repeatable change across varied cases
    Given every case becomes cheaper by the same amount below the original range
    When the same gain repeats on fresh paired cases
    Then the gain can pass without more measurements or a lower user minimum
    But a tie or reversal at any index blocks the change even if the median improves
    And labs created with the original range rule keep that rule and separate history

  Scenario: Compare independent repetitions without treating their positions as paired cases
    Given an exchangeable workload and independent sampling declared before measurement
    When the order of its repeated readings changes
    Then both the training decision and independent confirmation are unchanged
    And candidate variance as well as baseline variance can block a lucky improvement
    And both splits must clear the requested median gain and all guards
    And an exact low-noise gain at the minimum qualifies even if both means are recurring decimals
    And matched cases still require every pair to improve
    And the sampling rule separates memory without increasing the number of evaluations
    And a conflicting checkpoint cannot switch the sampling method
    And two quiet batches on incompatible scales cannot confirm an independent gain

  Scenario: Check a marginal independent gain against a volatile reference
    Given fresh readings can make an unusually quiet candidate appear to win
    When the reference still varies substantially across both batches
    Then a narrower candidate alone cannot justify lowering the reference guard
    And the runner compares an exact range boundary without rounding away a gain
    And a modest reduction in the spread of the candidate still requires a clear gain against that reference
    And a run of favorable readings cannot conceal a large downside in one tail
    And gains with comparable spread can still pass even if one independent reading is worse
    And a noisy confirmation that only just meets the requested gain can block promotion
    But a reproducible gain at the minimum with little variation is sufficient
    And earlier independent labs retain their original rules on resume and recheck

  Scenario: Compare an independent candidate across a change in variability
    Given training and validation each supply three readings per program
    When the two programs have nearly equal ranges a borderline gain can still be noise
    Then a stable smaller range can support a gain without waiving the reference check
    And a much wider candidate must cover its own variation
    And for longer batches a modest gain must also improve the unfavorable tail
    And strong training cannot hide an unstable candidate on the fresh batch
    And the same rule applies to recheck without changing previous results

  Scenario: Limit the credit from a much smaller independent range
    Given three independent measurements per program on each split
    When either program varies much more than the other
    Then an apparent gain that relies on the smaller range can fail confirmation in either direction
    And a clear improvement can still be exported without another measurement
    And recheck uses the same rule without changing the ledger
    But existing experiments keep their original decisions, rechecks and ranking history

  Scenario: More readings must corroborate an independent gain
    Given an independent batch has a wide persistent spread in both programs
    When more repetitions improve precision but the distributions still overlap heavily
    Then the estimated uncertainty of the mean alone is insufficient for export
    And a clear shift on both splits can pass without another evaluation
    And all measurements still count toward the frozen budget

  Scenario: Account for selecting the best of several noisy edits
    Given a repeated experiment has tried several candidates
    When the finalist obtains some barely positive paired gains
    Then the single sealed comparison requires stronger evidence before promotion
    And recheck applies the same selection rule
    But existing experiments keep the rule and history with which they were started

  Scenario: Validate repeated measurements without tuning on the reserved split
    Given paired training produced a provisional winner
    When training closes with less than one batch remaining or reaches its target
    Then one sealed comparison pairs the original and export on matching fresh seeds
    And variable gains must clear the noise threshold and cover paired variation on both splits or the widest baseline range on one
    And a large drop in candidate variation preserves both original range thresholds
    But one unusually large win cannot veto an otherwise unanimous gain that clears the original thresholds
    And reserved samples and traces stay out of the search and the decision ledger
    And recheck applies the same rule on training data only

  Scenario: Recommend structurally independent scored inputs
    Given a new optimization request needs a generated evaluator
    When the prompt hook explains how to prepare the scored splits
    Then it calls for variation in input structure beyond offsets and relabeling
    And it asks for unintended duplicates to be checked before search

  Scenario: Reserve randomized cases until the search is sealed
    Given a generated judge needs fresh random cases for acceptance
    When an experiment measures training or the user rechecks an export
    Then the judge receives no reserved seed
    And only after sealing do the original and the staged export receive the same fresh seed
    And fixed project judges still work without using that seed

  Scenario: Keep repeated regression fixtures out of measured averages
    Given a judge copies the same fixed cases before appending split-specific inputs
    When that mixed batch supplies the denominator of the reported average
    Then setup fails before execution and explains how to separate the scored inputs
    But independent unscored regression checks on both splits remain valid
    And validation reports the actual length limit for an oversized protocol ID

  Scenario: Apply correctness checks on both splits even when traces are private
    Given a Python judge builds a guard from failures collected only on training data
    When Codex tries to initialize or reuse that protocol
    Then the runner refuses it before measuring or recording a score
    And setup can retry in the same directory with a corrected evaluator
    And training-only diagnostics are allowed when guard updates are independent of the split
    And a failure on the reserved cases prevents export and positive learning

  Scenario: Select cases by split before computing shared correctness checks
    Given a judge defaults to the reserved cases and selects other inputs for training
    When an unconditional comprehension checks the selected inputs
    Then the runner can initialize, promote and recheck a correct program
    And a program that only satisfies the training inputs still fails the reserved checks
    And a comprehension over evidence collected only during training cannot authorize reuse
    And a training trace can reuse local names from the correctness comprehension
    But updates from inside a trace to an enclosing guard still count as writes

  Scenario: Generate reserved inputs before scoring and checking the same batch
    Given a judge replaces its training batch with generated cases only for holdout
    When both the metric and correctness check iterate over the selected batch
    Then the runner can promote a correct program and recheck it without rewriting memory
    And failure on a generated case prevents export
    But a helper that collects guard evidence on only one split still blocks setup

  Scenario: Respect withdrawn evidence before reusing a winner
    Given independent tests disproved an exported winner and its ledger evidence has been invalidated
    When a later request rechecks that same experiment
    Then the runner refuses reuse without executing the judge or changing history
    And the original state and trial evidence remain available for audit

  Scenario: Codex keeps a requested experiment moving
    Given the user explicitly starts $heuristic:evolve and has trusted the bundled hooks
    When Codex tries to finish with a valid active run and a remaining trial budget
    Then Stop requests continuation only for that session, working directory and turn
    And the CLI automatically performs the holdout check at the target or trial limit
    And lack of progress, a new request, completion or interruption ends the continuation
    And ordinary prompts and advice-only decisions never start a loop

  Scenario: Automate from a single goal
    Given the user asks in ordinary Chinese or English to automate a repeated task or optimize a measurable program
    When the trusted prompt hook recognizes the request outside plan mode
    Then Codex receives the installed evolution workflow and a private lab identifier
    And one premature stop before setup can prompt Codex to complete setup
    And the runner refuses a second lab for that request even if the first one stopped early
    And the prompt preserves the requested metric and counts correctness probes against the budget
    And before acceptance the host blocks inline Python execution of generated proposals outside the runner
    And comparing two local Python implementations on the same inputs outside the runner is a trial
    And this includes an inline check or a here-document written and run in one shell call
    And a direct Python judge invocation on reserved data stays blocked after the run closes
    But writing the judge, checking syntax, running the baseline or reviewing an accepted export remains possible
    And a new request or an interrupt releases the restriction for that thread
    But a discussion, a blocker, no progress or cancellation cannot cause repeated reminders
    And hooks never run project code or persist the prompt

  Scenario: Distinguish a trial limit from a request to stop
    Given a request to optimize a program and stop after a fixed number of trials
    When the prompt hook selects the workflow
    Then the stated stopping condition or a reference to the Stop hook permits the requested experiment
    But a question without punctuation, casual conversation or an immediate stop does not

  Scenario: Run the complete feedback loop in one local command
    Given Codex has prepared a trusted baseline, judge, specification and proposal script
    When the automatic runner measures the baseline
    Then the proposer receives the best source and training feedback without reserved results
    And the engine ranks fresh feasible edits using comparable history and measures the leader
    And it repeats until the target, budget or exhaustion of feasible edits
    And only a passing standalone artifact tested under its export name is published
    And a failed proposer can resume with the same frozen inputs and remaining budget
    And a restart before or after the ledger commits reuses a saved training result without measuring the edit twice
    And replaying a completed run checks integrity without rerunning training or the holdout

  Scenario: Reuse a solution on a repeated goal
    Given a successful local experiment in the same working directory
    When a new session receives the same goal with optional polite or equivalent introductory wording
    Then the prompt hook points Codex to the previous solution for inspection and verification
    And a changed goal, missing lab or failed validation does not suggest that solution
    And a local recheck compares the verified export with the matching baseline on training cases
    And it cannot reopen the reserved evaluation or change decision history
    And a direct request to run Heuristic recheck gives the read-only runner command without enabling training

  Scenario: Discover a possible export when a reuse request is rephrased
    Given an earlier successful optimization requested reuse for a specific file and symbol
    When the user again requests reuse for that target with different wording
    Then Codex must check current constraints and recheck the candidate before deciding
    And the reuse hint explains how to check Python code without writing bytecode in the project
    And a compatible result ends the request without starting a new experiment
    But another target or a request without reuse does not receive this fallback

  Scenario: Recover only comparable repeated measurements
    Given Evolve has opened a trial and reserved its batch
    Then unfinished measurements stay outside recall
    And a scalar Decide record cannot complete that trial
    But quoting its evidence in a separate Decide plan does not transfer ownership
    And replay requires a saved batch consistent with the committed decision
    And pending batches from the first paired format resume without a second measurement
    And equivalent numeric minimums share ranking history
    When paired validation compares the finalist to the original
    Then the finalist runs first so a first-batch penalty alone cannot earn a promotion

  Scenario: Learn from approved improvements and retain training failures
    Given a code experiment with a frozen evaluation protocol and measured training trials
    When an edit improves training but the reserved evaluation fails or is interrupted
    Then its provisional improvement cannot influence ranking or recall
    And separately measured training failures still inform comparable future trials
    And the SQLite audit preserves all training observations
    And the reserved evaluation reports aggregate measurements and checks without diagnostic traces
    And only the training improvement corresponding to the passing export becomes available

  Scenario: Keep local development observations for each project
    Given a project has a structured outcome from ordinary development work
    When equivalent observations are submitted again
    Then the memory stores the first observation once and retrieves it ahead of older entries
    And other projects cannot retrieve or delete that observation
    And reading returns an empty history without creating a database on first use
    And observations do not contribute to experiment trials or their rankings

  Scenario: Attach structured feedback to an existing observation
    Given a structured development observation is already stored for a project
    When the user confirms the result or identifies a regression
    Then the matching observation gains a feedback label without a new entry
    And a missing observation or another project's record cannot receive that feedback

  Scenario: Resolve an incomplete batch with an independent retry
    Given a command repeats the same local unittest selector with incomplete summaries
    And the batch exposes no test failure
    When that selector passes in a separate tool invocation on the final source
    Then Observe resolves the batch uncertainty
    But a different selector or evidence of failure needs its own resolution

  Scenario: Attribute a redirected unittest suite to the tested checkout
    Given one local unittest suite overwrites a literal log path
    When the command immediately reports the suite status and prints evidence from that same log
    Then Observe checks the suite against the source revision
    But output from a different log, an untrusted command, or a different checkout cannot verify the project

  Scenario: An independent unittest rerun includes an earlier uncertain selector
    Given one command edits the tests and runs a class before the revision can be verified
    When a later command explicitly runs that same class alongside another on the final revision
    Then a complete verbose pass with matching test names can resolve the uncertain class
    But discovery alone, partial output, filters, other directories and missing selectors cannot

  Scenario: Observe an explicit edit that preserves existing behavior and prints the test status
    Given a feature request asks to preserve existing behavior
    When its verification command prints the shell exit status
    Then Observe starts before the edit and can retain the verified result
    But a question, an instruction not to edit, or a status command alone does not start observation
    And a negated edit or a request to change only the answer cannot recall stored project details
    And a linked reporting request or dependency restriction does not hide a separate requested edit
    And an edit to a response handler or parser is a development request
    And the status exception cannot authorize automated optimization

  Scenario: A verification purpose is distinct from the requested change
    Given a developer asks for regression tests
    When another clause explains that the tests will verify whether the result can be attributed
    Then Observe starts for the explicit edit
    But a possible edit mentioned only inside the purpose, a question, or a refusal to edit cannot start Observe

  Scenario: Report a diagnosis and make a separate repair
    Given a project has verified development history
    When a developer asks which checks fail and requests a fix in the same sentence
    Then Observe retrieves matching history before the edit
    But a request only to describe a list of possible actions does not retrieve history
