Feature: Git and GitHub workflow skills follow current Codex execution boundaries
  The workflow plugins must be useful for both read-only preparation and explicit
  execution without inventing scope, checks, or remote outcomes.

  Scenario: Preparation and review remain read-only
    Given a user asks to prepare a commit, issue, pull request, or PR review
    When the matching workflow is selected
    Then it reports scope and evidence without committing, pushing, commenting, or merging
    And it does not ask again for authorization already supplied in the request

  Scenario: Explicit execution uses the requested scope
    Given a user explicitly requests a commit, issue, pull request, or review response
    When the workflow executes
    Then it inspects the real local and remote state first
    And it changes only the requested surface
    And it reports each command result without claiming an unobserved test or CI result

  Scenario: CLI guidance follows installed help
    Given a workflow uses git-agent or gh
    When the workflow needs a command or flag
    Then it checks the installed command help before relying on optional behavior
    And it does not document a command flag that the current CLI does not expose

  Scenario: A first push detects an absent upstream without a command error
    Given a requested commit and push on a branch with no upstream
    When the workflow reads the upstream using for-each-ref
    Then an empty value selects the requested first push
    And no failed revision lookup is needed

  Scenario: The review poller is bounded and shell-safe
    Given review polling is requested
    When the bundled Bash script starts
    Then malformed arguments fail clearly
    And the polling interval is bounded to at least one minute
    And the loop stops at its configured maximum duration
    And a hung GitHub command cannot exceed that duration
    And failed API reads are reported without skipping their comment window
    And a fail to pending to fail transition emits the recurring failure
    And deadline expiry returns 124 with the last observed pending or unverified state
    And terminal check events carry the observed run link
    And a new run link is reported even if the check bucket is unchanged
