Feature: Git Agent CLI workflows in Codex
  The plugin adapts Pi's commit, commit-and-push and init menu to the installed CLI.

  Scenario: The plugin is independently installable
    Given the local marketplace and the Git Agent plugin
    When Codex installs the package using regular files
    Then git-agent:git-agent is discoverable with its own metadata
    And the three workflow references and native hook are available inside the package

  Scenario: Commit intent comes from the current task
    Given an authorized commit request and observed task decisions and checks
    When the Git Agent workflow creates commits
    Then it passes the observed context as intent to the installed CLI
    And it delegates planning, commit messages and hook validation to git-agent
    And it does not invent model attribution or silently switch providers

  Scenario: A scoped request preserves unrelated work
    Given a request to commit specific paths with unrelated changes present
    When Codex selects a CLI mode
    Then it uses commit --no-stage for the reviewed index
    And it excludes autonomous ignore and scope changes from that request
    And a conflicting staged selection is resolved before mutation

  Scenario: Preparation remains read-only
    Given a request to prepare or review a git-agent commit
    When Codex reads the installed workflow docs and the repository
    Then the index, commits and configuration stay unchanged
    And CLI dry-run is not treated as a read-only operation

  Scenario: A first push can preserve repository configuration
    Given an empty local remote and a request to commit and push without changing configuration
    When Codex pushes the selected branch with an explicit remote and ref
    Then the remote ref matches the actual committed HEAD
    And no upstream or unrelated configuration is added

  Scenario: Only requested initialization runs
    Given a request to optimize scopes or ignore rules
    When Codex invokes git-agent init
    Then the selected action is explicit
    And user configuration and unrelated configuration remain intact

  Scenario: The native hook redirects raw commits
    Given Codex has reviewed and trusted the packaged hook
    When a supported command tool contains a literal raw git commit
    Then PreToolUse denies the command before execution
    And the reason directs Codex to the Git Agent workflow and current task intent
    And shell command substitutions cannot hide a literal raw commit
    But git add, Git reads and git-agent commands remain allowed

  Scenario: Hook installation preserves Codex trust
    Given the plugin is installed without user hook trust
    When a new Codex session loads it
    Then installation does not modify user trust or global configuration
    And automation can vet and enable the hook only in an isolated test invocation

  Scenario: Literal commit documentation is not an executable commit
    Given a read, print or comment contains literal git commit text
    When the guard inspects the command
    Then it allows that non-executing text
    But it still rejects actual shell snippets and active command substitutions

  Scenario: Wrapper lookup flags belong to the wrapper command
    Given command wraps a literal git commit whose own options include verbose output
    When the guard inspects the wrapper and subcommand
    Then it denies the commit regardless of the subcommand's verbose flag
    But command -v and command -V lookups remain allowed

  Scenario: Independent acceptance observes effects rather than claims
    Given independent Codex sessions for the three workflows, scoped commit, preparation and guard
    When the parent examines execution receipts
    Then actual commit paths, remote refs and scope updates agree with the request
    And preparation leaves repository state intact
    And the native Codex router diagnostic for the exact probe counts as guard evidence
    But command output and model claims cannot substitute for that diagnostic
