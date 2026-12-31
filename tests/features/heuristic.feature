Feature: Heuristic decision support
  Heuristic compares options and learns from measured trials within a project.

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

  Scenario: Evolve a program using feedback without changing its judge
    Given a trusted evaluator, baseline source, regression checks and fixed trial budget
    When Codex proposes a new source file using the previous training trace
    Then only a strict improvement with passing checks replaces the current best
    And the run preserves the baseline, candidate snapshots and measured outcomes
    And edits to the judge or current best block further trials

  Scenario: Promote a reusable program only after fresh evaluation
    Given the training phase has produced a better program
    When the user finalizes the run
    Then the original and best program are evaluated on the reserved split
    And only a verified improvement produces a standalone file
    And no further training can use this run's reserved feedback
    And the MCP service cannot execute candidate code

  Scenario: Codex keeps a requested experiment moving
    Given the user explicitly starts $heuristic:evolve and has trusted the bundled hooks
    When Codex tries to finish with a valid active run and a remaining trial budget
    Then Stop requests continuation only for that session, working directory and turn
    And the CLI automatically performs the holdout check at the target or trial limit
    And lack of progress, a new request, completion or interruption ends the continuation
    And ordinary prompts and advice-only decisions never start a loop
