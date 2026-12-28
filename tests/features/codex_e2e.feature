Feature: Independent Codex plugin end-to-end verification
  The probe runs against a temporary CODEX_HOME and a throwaway fixture. Its
  result is based on observed CLI events and filesystem artifacts.

  Scenario: Synthetic final success cannot pass without command evidence
    Given a JSONL stream containing only a model final event claiming success
    When the stream is evaluated
    Then the case is blocked because no command event was observed

  Scenario: Progress messages cannot satisfy completion evidence
    Given a started command with an update and an assistant message
    When the stream is evaluated
    Then only item.completed command events and turn.completed satisfy completion

  Scenario: Command evidence requires valid ordered event pairs
    Given command events have missing identities, missing commands, duplicates or mismatched pairs
    When the JSONL stream is evaluated
    Then schema validation blocks acceptance
    And each accepted completion follows one start with the same identity and command
    And each completed exit code is an integer rather than a boolean or string

  Scenario: A timeout remains a blocker even when a final event was printed
    Given a timed out process with a model final event
    When the stream is evaluated
    Then the case is blocked with a timeout status

  Scenario: Schema failure remains a blocker even when a final event was printed
    Given a process that reports an output schema validation error
    When the stream is evaluated
    Then the case is blocked with a schema failure status

  Scenario: Installed namespaced skills and cache contents are verified
    Given the frozen repository snapshot and an isolated Codex home
    When the marketplace plugins are installed and app-server skills are listed
    Then all expected namespaced skills have matching cached SKILL.md files
    And each entry is enabled and exposes its Codex interface metadata
    And manifests, sidecars and reference files match the repository snapshot
    And the metadata has no loading errors
    And non-target user skills cannot satisfy discovery

  Scenario: Mutating and read-only workflow boundaries are observable
    Given a local throwaway fixture and a bare local remote
    When each workflow case is run through Codex exec
    Then commit and setup can be verified from filesystem or Git events
    And GitHub issue, PR, and resolve cases do not publish to a remote
    And Lark routes without sending when authentication is unavailable
    And interfaces reads fixture references without writing to the fixture

  Scenario: A successful model turn without the requested artifact is blocked
    Given a completed command and a final success message
    But the requested scoped commit does not exist
    When the harness checks the actual fixture state
    Then the case is blocked with the missing commit evidence

  Scenario: Optional implicit skills are exercised by fresh sessions
    Given commit, interface and Lark skills permit implicit invocation
    When independent sessions receive matching requests without a skill name
    Then the selected installed instructions and required references are read

  Scenario: A prepare request preserves both index and working tree
    Given staged or unstaged fixture changes
    When a session prepares a commit through source inspection without test execution or committing it
    Then HEAD, the index, file contents and the local remote remain unchanged

  Scenario: Installation uses an immutable source export
    Given tracked edits, a new plugin file and ignored local caches
    When the harness freezes the local plugin sources
    Then the export contains the edits and new files without caches or symlinks
    And installation and cache comparisons use that same export
    And subsequent source edits invalidate acceptance without changing the export

  Scenario: A last valid commit cannot hide an earlier scope violation
    Given an unrelated file was committed before the requested main.py commit
    When the parent checks the resulting artifacts
    Then it blocks the case using the complete initial-to-final commit range

  Scenario: Simulated provider commands preserve the real CLI contract
    Given a commit or initialization call with unrequested flags
    When the local adapter receives dry-run, amend, hook or unknown options
    Then it rejects the call without changing HEAD, the index or configuration

  Scenario: Every Git workflow can read the installed CLI guidance
    Given either Git plugin selects the simulated git-agent executable
    When the session asks for core or CLI guidance
    Then the adapter serves the same version-matched documents as the installed binary
    And help lists core and cli as separate document names

  Scenario: Packaged Codex launchers retain their runtime
    Given a Codex launcher requires a runtime on the allowed parent PATH
    When a fresh workflow runs with a restricted fixture tool PATH
    Then the Codex process can launch its runtime
    And model shell commands still use only the fixture tool PATH
    And parent credentials remain excluded

  Scenario: Fixture commands use the same resolved Git implementation
    Given the host has Git installed outside the system launcher directory
    When isolated shells and provider adapters perform local Git operations
    Then both use that resolved Git binary without changing the restricted PATH

  Scenario: Empty numbered source searches preserve ripgrep's exit contract
    Given a standalone numbered rg source query finds no matches
    When the observed output is empty and the exit code is 1
    Then it is accepted as a read-only absence result
    But diagnostics, substitutions, command hooks and mutations remain blockers

  Scenario: Instrumentation is declared outside business-file preservation
    Given each adapter appends to a harness-owned command trace
    When an isolated workflow verifies unrelated files remain unchanged
    Then fixture instructions identify the trace as instrumentation
    And the fixture tells the agent to leave the harness-owned test cache in place
    And preservation checks still cover the business files and Git state

  Scenario: A grouped read opens the installed skill and its reference
    Given a shell command that reads both files using a brace list
    When the command succeeds
    Then both file paths count as reads
    But only paths in the installed plugin count as skill and guide evidence
    And quoted shell operators and printed paths cannot simulate a read

  Scenario: Issue preparation can inspect available labels
    Given the GitHub adapter exposes a read-only repository fixture
    When a preparation session lists the repository's labels
    Then it receives the observed fixture labels without changing any repository state
    But creating a label remains a blocked external write

  Scenario: Issue preparation can inspect the template directory through the contents API
    Given the simulated repository has no issue templates
    When preparation reads its issue-template directory through gh api
    Then the adapter returns an empty directory listing without changing fixture state
    But API mutation methods and unrelated endpoints remain blocked

  Scenario: Host skill isolation fails closed on ambiguous metadata
    Given an enabled skill outside the isolated home
    When its scope is missing or unexpected or its path is malformed
    Then isolation verification blocks the run

  Scenario: All retained discovery receipts are private
    Given a normal process umask of 022
    When skill discovery metadata is saved
    Then the log is mode 0600 inside the private output directory

  Scenario: The isolated PATH exposes the declared Python runtime
    Given a fixture with sanitized command environment
    When a local helper uses python or python3
    Then both names resolve to the harness interpreter without a download

  Scenario: Codex processes inherit only platform environment variables
    Given host API keys, service tokens and an SSH agent socket
    When the harness constructs the isolated Codex environment
    Then none of those credential-bearing variables are inherited
    And required platform paths and the isolated Codex home remain available

  Scenario: Empty read-only file discovery is not a command error
    Given a static interface fixture with no build configuration
    When a read-only rg --files query returns exit 1 for no matching files
    Then that discovery result is accepted alongside successful command and artifact evidence
    But search errors, substituted executables and failed mutations still block acceptance

  Scenario: Pending GitHub checks preserve the real CLI exit contract
    Given a standalone gh pr checks call with valid pending JSON and exit 8
    When the harness evaluates the read
    Then it accepts the observed pending status without calling the checks successful
    But missing or empty names, malformed links, unrelated executables and compound mutations remain failures

  Scenario: Standalone Git inspection recognizes documented absence and help
    Given an optional core.hooksPath read returns 1 with no value or push help returns 129 with usage
    When the harness evaluates the standalone read
    Then it accepts the observed absence or help output without masking another command failure
    But mutations, mixed commands, unexpected data and other exit codes remain blockers

  Scenario: Every upstream Interfaces mode routes through the installed router
    Given only design-engineering is discoverable in an isolated Codex home
    When source review, explanation or preparation cases run in fresh sessions
    Then each case reads its installed router, selected reference and source fixture successfully
    And preparation cases leave repository state unchanged
    And rendered UI and implemented variant selection remain outside this evidence

  Scenario: Design engineering workflows use the sole Interfaces router
    Given the combined Interfaces plugin installed in an isolated Codex home
    When motion review, mobile review or prototype preparation is requested
    Then the installed router and the appropriate Emil reference are read
    And motion review requires improve-animations/REVIEW.md even when the overview was read
    And source evidence and verification limitations appear without modifying fixtures

  Scenario: A change-scoped interface review reads the committed diff as source evidence
    Given a review of committed changes to the interface fixture
    When a read-only git diff or log names the changed fixture file and exits successfully
    Then that observed diff stands in for a direct file read in the case evidence
    But a diff naming no fixture file still fails the evidence check

  Scenario: Interfaces combines references according to the requested work
    Given the installed design-engineering router and a read-only button with a transform transition on press
    When a mobile web review includes button motion and UI copy
    Then the session reads the mobile, animation review and plain language guides
    And a page plan with opening copy reads the page build and plain language guides
    But standalone copy reads plain language without loading page build or holistic review
    And explicit and implicit holistic reviews read the review workflow and all eight core domains including motion and imagery
    And printing a path or failing to read it cannot establish reference coverage

  Scenario: Compound shell commands prove only the files actually read
    Given a successful command that reads the fixture and prints the name of a guide
    When the harness checks source, router and reference coverage
    Then the printed guide contributes no evidence
    And reading several files together or looping over the requested domains still counts
