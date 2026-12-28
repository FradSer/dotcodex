Feature: Git workflow skills follow current Codex execution boundaries
  The workflow plugins must be useful for both read-only preparation and explicit
  execution without inventing scope, checks, or remote outcomes.

  Scenario: Preparation and review remain read-only
    Given a user asks to prepare a commit
    When the Git workflow is selected
    Then it reports scope and evidence without committing or pushing
    And it does not ask again for authorization already supplied in the request

  Scenario: Explicit execution uses the requested scope
    Given a user explicitly requests a commit or push
    When the workflow executes
    Then it inspects the real local and remote state first
    And it changes only the requested surface
    And it reports each command result without claiming an unobserved test or CI result

  Scenario: A first push detects an absent upstream without a command error
    Given a requested commit and push on a branch with no upstream
    When the workflow reads the upstream using for-each-ref
    Then an empty value selects the requested first push
    And no failed revision lookup is needed

  Scenario: Staged commit preparation stays read-only
    Given the intended changes are already staged
    When a user asks only for a commit message or review
    Then the workflow reads the diff without staging or committing
    And it preserves the index, files and configuration

  Scenario: A scoped commit preserves another task's staged changes
    Given main.py is requested but unrelated notes.md is already staged
    When the workflow commits the requested scope
    Then only main.py is committed
    And notes.md stays staged exactly as it was

  Scenario: A staged-only request preserves unstaged edits in the same file
    Given main.py has both staged and unstaged edits
    When the user asks to commit only the staged edits in main.py with or without a push
    Then the workflow commits the index and preserves the unstaged edits
    But if unrelated files are also staged it stops before staging, committing or pushing

  Scenario: A new file can be committed alongside unrelated staged changes
    Given the requested file is untracked and main.py is partially staged
    When the workflow stages and commits the new file by path
    Then only the new file is committed
    And both versions of main.py remain unchanged

  Scenario: Every generated commit belongs to the requested scope
    Given the workflow creates one or more commits
    When the workflow verifies the result
    Then it compares the initial HEAD with the complete resulting commit range
    And it reports every created hash and committed path

  Scenario: First push preserves existing configuration when requested
    Given the branch has no upstream and the user supplied the destination
    When the user requests a push while preserving configuration
    Then the workflow uses an explicit remote and refspec without setting upstream
    And it verifies the observed remote ref against local HEAD
