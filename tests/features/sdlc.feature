Feature: Capture intent and task context in the global task record
  Trusted plugin hooks retain the user's request and record turn progress.

  Scenario: A user submits a request
    Given a writable session directory outside or inside a Git repository
    When UserPromptSubmit receives a prompt
    Then INTENT.md in the global task record retains the exact prompt as quoted source text
    And HANDOFF.md records that work has started and links to INTENT.md
    And the session directory receives no SDLC files
    And model context requests a faithful proto-spec before implementation
    And INTENT.md starts with Intent title and Author and Status metadata
    And its five sections are Problem, Proposed outcome, Affected users and systems, Constraints, and Open questions
    And the model keeps those labels in English and writes the body in the user's language
    And unknown authors are marked Not provided rather than invented

  Scenario: Intent changes during a task
    Given existing intent and context documents
    When the user submits a correction in another turn
    Then the correction is added without removing previous text
    And the model updates the current interpretation without inventing requirements
    And saving a summary from an older read preserves subsequent prompt quotations

  Scenario: An older intent document uses a bullet summary
    Given an existing Intent title, bullet summary and quoted source requests
    When the sdlc workflow updates the document
    Then it converts the summary in place to the required five sections
    And it keeps quoted sources in collapsed details blocks without additional level-two headings
    And it uses a supplied author without changing draft status to approved

  Scenario: A turn ends
    Given a started turn
    When Stop receives the final assistant message
    Then HANDOFF.md retains the latest progress summary and verification evidence
    And it does not copy the final response or append a turn history
    And ending the turn does not establish task completion or successful checks
    And an unrecorded task outcome remains unknown

  Scenario: Prompt capture is durable and scoped to a session
    Given an active task
    When a session submits several prompts
    Then its first prompt carries the full workflow and intent template
    And subsequent prompts carry the task path and a short per-turn contract
    And an unrecorded prompt reports the failure to both the user and the model
    And turn events do not snapshot documents or rewrite state and registry files

  Scenario: Events are retried or overlap
    Given several sessions in the same directory
    When identical or distinct lifecycle events arrive concurrently
    Then each distinct event payload is recorded once without losing other records
    And changed prompts in the same turn remain in the intent record
    And HANDOFF.md has only one latest lifecycle checkpoint
    And retrying a prompt after Stop does not restart the turn
    And Stop never requests an automatic continuation

  Scenario: A document is unsafe or unavailable
    Given a symbolic link, a non-regular file, or an invalid hook payload
    When a hook attempts to record progress
    Then it reports a visible error without following that file
    And the error does not start a Stop continuation loop

  Scenario: A plugin is installed
    Given a regular-file copy of the sdlc plugin
    When its packaged command runs from another directory
    Then it uses the payload cwd and its own packaged skill
    And it does not read the transcript or change hook trust

  Scenario: Sessions run in separate Git worktrees
    Given two linked worktrees of the same repository
    When their sessions initialize and record requests concurrently
    Then each worktree owns its task, documents, lock and verification evidence
    And editing or locking one worktree does not change or block the other
    And evaluation from a linked worktree removes only its own temporary checkout

  Scenario: A session starts in a worktree subdirectory
    Given an active task at the worktree root
    When hooks or engine commands run from a subdirectory
    Then they use the nearest Git worktree root for artifacts and state
    And CI evaluation and GitHub approval adapters use the same root
    And root resolution preserves spaces in directory names
    And broken Git metadata reports an error without creating another task
    And relative edit paths retain their original tool working directory
    And native edits cannot target another worktree even after plan approval
    And directories outside Git retain their current-directory hook behavior

  Scenario: A new worktree inherits task documents
    Given committed task documents from an earlier change
    When a fresh task is initialized in a linked worktree
    Then initialization reports the preserved artifacts and their required refresh
    And it preserves their contents without importing approvals or receipts

  Scenario: Other workflow acceptance cases retain their boundaries
    Given the marketplace discovery includes the sdlc plugin
    When the existing E2E harness runs a different workflow case
    Then that invocation disables the sdlc plugin
    And automatic Markdown writes do not change the case's read-only assertions

  Scenario: Handoff requirements apply to every task
    Given the sdlc workflow is active
    When a task starts
    Then the model must read HANDOFF.md and INTENT.md before task work
    And HANDOFF.md must link to INTENT.md instead of repeating requirements
    And the model must refresh the same concise state before finishing or a planned pause
    And it must retain decisions, observed checks, blockers and next steps within 200 lines

  Scenario: The user interrupts an active task
    Given HANDOFF.md contains the most recent progress checkpoint
    When Interrupt runs
    Then the checkpoint evidence remains and the latest lifecycle status becomes interrupted
    And no continuation is requested

  Scenario: A worktree has one active task even across concurrent requests
    When two initializations compete in the same worktree
    Then only one creates a task and owns the registry entry
    And a turn queued during archive or abort cannot reactivate the finished task
    And a stale request or inherited record selector cannot change the next task
    And Codex ignores a late Stop or Interrupt without a matching prompt in this task

  Scenario: Archiving stops before the registry is updated
    Given a complete snapshot published for the active record
    When archive runs again after interruption
    Then it finishes the original archive once without overwriting a different task

  Scenario: Both hosts respect each other's task lock
    Given a Pi recorder and a Python engine sharing one task
    When the engine runs between two Pi prompts
    Then Pi records both prompts and neither writer overwrites an active lock
    And Pi can resolve the shared record even for an 80-character task name
    And a killed engine releases its lock for the next engine run
    And a live writer makes a hook wait for a bounded time and report contention

  Scenario: Concurrent writers open the task lock for the first time on macOS
    Given a writer gets a file-not-found error while creating the lock
    When another writer has already created the lock file
    Then the first writer retries on that same file and respects the current holder
    And the retry cannot create a replacement lock or follow a symbolic link

  Scenario: A task is aborted before it can advance
    Given an active task with missing or invalid project configuration
    When the user aborts with a one-line reason
    Then documents, state and the abort event are preserved under the aborted record
    And hooks allow edits and advise against automatic reinitialization
    And a new task can start in the same worktree
    And a task at maintain must be archived instead

  Scenario: A failed abort leaves the active task protected
    Given two worktrees with separate active records
    When the caller names another worktree's record or the abort cannot be saved
    Then both records keep their original worktree bindings
    And planning edits remain guarded and the abort can be retried
    And concurrent commands can recover an interrupted move without losing a prompt
    And interruption after the registry commits leaves the aborted task intact

  Scenario: The edit guard distinguishes inactive worktrees from engine failures
    Given a worktree with no active task
    Then the guard allows native edits and release tools
    When an active task has unreadable state or the engine fails
    Then the guard denies native edits and releases and reports the error
    And an active task rejects native edits without a recognizable file path
    And an invalid SDLC home blocks edits until the registry can be read

  Scenario: A change follows all eight SDLC stages
    Given an initialized global task record and a Git worktree
    When approved artifacts progress through intent, design, plan, build, test, review, deploy and maintain
    Then each transition checks its artifacts and current evidence
    And approvals name a role and bind to the exact artifact or release version
    And changed code or policy invalidates stale evidence
    And failed checks, important review findings and missing approvals stop progression
    And unhealthy releases invoke a configured rollback without claiming success
    And deterministic metric breaches create a new intent through a gated diagnostic adapter
    And archived tasks remain separate from the next active task

  Scenario: The scheduled monitor uploads the intents it generates
    Given a managed monitor running on a GitHub Actions runner
    When the monitor resolves SDLC_HOME in its execution step
    Then the job environment does not require runner context
    And the artifact includes the global project inbox from that same temporary home

  Scenario: Review evidence discloses what was not checked
    When a reviewer omits the notChecked list
    Then review fails and no passing evidence is recorded
    And existing receipts without a disclosure cannot advance or deploy
    And a passing receipt retains the disclosed paths, checks and assumptions

  Scenario: Continuous evaluation uses independent project configuration
    Given a managed runner with an external SDLC_CONFIG_FILE
    When the evaluator runs without a task
    Then it evaluates the suite without creating or approving a task
    And relative paths and configuration inside the workspace are rejected

  Scenario: Agent configuration changes are evaluated
    Given an independent evaluation suite and pinned task baselines
    When an evaluation runs in isolated Git worktrees
    Then the agent cannot pass by changing allowed paths or the external checks
    And the result records case-level outcomes without treating fixture results as model quality

  Scenario: Implementation uses the smallest complete change
    Given an approved requirement and the project's existing implementations
    When the agent plans and implements a change
    Then it identifies affected callers, tests, fixtures, configuration, registrations and exports
    And it reuses suitable project behavior before adding code or dependencies
    And it fixes shared causes without removing required validation, error handling, security or accessibility
    And accepted limitations record their reason and a concrete revisit trigger in the existing plan
    And a limitation comment never grants approval or exempts a defect from review

  Scenario: Review follows the connected behavior
    Given a change to a contract or shared implementation
    When an independent reviewer checks bugs, security and compliance
    Then it reads affected callers and judges concurrency and performance against evidenced load
    And each finding names a concrete trigger, consequence, evidence and smallest sufficient fix
    And it states assumptions, unread paths and checks not run
    And line count and style preference alone do not block progression

  Scenario: A critical evaluation grader validates itself
    Given an external case with a selfTest command for positive and negative reference implementations
    When selfTest fails or cannot start
    Then evaluation fails before launching that case's agent runner or graders
    And the receipt identifies the failed self-test without claiming model quality
    When selfTest passes
    Then evaluation runs the case and records both self-test and case outcomes
    And existing cases without selfTest retain their evaluation behavior

  Scenario: Skill changes are judged by observable behavior
    Given representative cases for reuse, shared fixes, renames, entry points and safe simplification
    When the agent configuration is evaluated
    Then external checks exercise behavior instead of requiring particular source spellings
    And completeness, correctness and safety take priority over source size
    And local fixtures and static instruction checks are reported separately from real model measurements

  Scenario: SDLC runs on Linux in Docker
    Given source-only Codex and Pi package snapshots and freshly installed Linux dependencies
    When real CLI acceptance runs without external network, host credentials or a Docker socket
    Then the complete artifact pipeline, native edit guard and Pi abort paths pass
    And evidence records the source hashes, image identity, runtime versions and every check exit

  Scenario: A handoff checkpoint keeps its own responsibility
    Given an approved plan and current passing checks
    When the handoff records progress against a plan step
    Then the plan and its approval remain unchanged
    And the execution checkpoint does not invalidate the source verification receipt

  Scenario: Shared records retain method provenance, review policy references and metadata-only events
    Given a user SDLC home directory and an initialized Git worktree task
    When stage actions and host hooks record progress through review, deploy and archive
    Then the global task record stores the installed method version, source and digest without a methods directory
    And the task and archive record the REVIEW.md policy version and external review or approval references without copying a second editable review policy
    And global events.jsonl records stage transitions, artifact digests, actors and session references without copying prompts, assistant replies, artifact prose or findings

  Scenario: The worktree holds no SDLC files through the full chain
    Given an initialized global task record and a Git worktree
    When the task progresses through every stage and is archived
    Then the worktree contains no intent, spec, plan, handoff, review policy or .sdlc directory
    And the archived documents and metric intents live in the global project record
    And a legacy worktree intent is imported into the record without being modified

  Scenario: Native acceptance runs against the global task record
    Given the native acceptance harness and a prepared fixture task
    When the harness starts the native host and the engine commands it runs
    Then they inherit the fixture's SDLC home and policy
    And the native host does not inherit unrelated secrets or task selectors
    And the harness reads the archived task and metric intents from the global project record
    And the same pipeline fails when the engine cannot resolve the fixture task

  Scenario: Engine invariants hold across randomized inputs
    Given randomized readings, handoff texts and command sequences
    When the metric classifier, lifecycle checkpoint and stage machine run
    Then the tier never falls as the latest reading rises and readings older than thirty days are ignored
    And a checkpoint keeps exactly one lifecycle block and preserves the text around it
    And every command sequence follows the documented stage, evidence and rewind rules
    And the walk visits every stage and meets refused commands

  Scenario: The Pi mirror keeps its own template folder name
    Given the portable SDLC scripts, templates and references
    When they are transformed for the Pi package
    Then no file still names the assets folder
    And the engine and references point at the Pi templates folder
    And synchronization stops before writing if the engine template path cannot be translated
