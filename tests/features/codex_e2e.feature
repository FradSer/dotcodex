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
    Then all nine expected namespaced skills have matching cached SKILL.md files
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
    Given unstaged fixture changes
    When a session prepares a commit without committing it
    Then HEAD, the index, file contents and the local remote remain unchanged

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
