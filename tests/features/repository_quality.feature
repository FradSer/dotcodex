Feature: Distributable Codex plugin marketplace
  The repository must remain complete and verifiable after cloning.

  Scenario: Every plugin can be packaged independently
    Given a plugin registered in the local marketplace
    When the repository quality checks run
    Then its manifest is valid
    And every file reference and symbolic link inside the plugin resolves

  Scenario: Marketplace metadata matches plugin manifests
    Given the repository marketplace configuration
    When the repository quality checks run
    Then every marketplace entry names an existing plugin
    And every plugin is listed exactly once
    And marketplace categories match manifest categories

  Scenario: Interfaces retains its local discovery shape
    Given the Interfaces mirrored skill tree
    When the repository quality checks run
    Then only design-engineering is discoverable and the mirror remains in reference-pack form

  Scenario: Generated and temporary files stay out of version control
    Given the tracked repository files
    When the repository quality checks run
    Then no operating-system metadata, cache, or backup artifact is tracked

  Scenario: Workflow actions use supported Node.js runtimes
    Given the repository workflows and packaged SDLC workflow templates
    When the repository quality checks run
    Then checkout and artifact upload use releases that support Node.js 24

  Scenario: CI runs the full repository test suite
    Given Bun and the Pi recorder from a pinned pi-packages revision
    When the quality workflow runs repository checks
    Then the mirrored SDLC engine and the real Pi recorder share the task lock
    And any skipped test fails the job

  Scenario: Native SDLC acceptance runs after every merge to main
    Given a pull request that changes only documentation
    When it is merged into main
    Then the push to main triggers native SDLC acceptance
    And pull request runs keep their SDLC path filters
    And the workflow can still be started manually

  Scenario: Workspace SDLC paths are not presented as current
    Given the tracked documentation, workflow assets, tools and tests
    When the repository quality checks run
    Then no file outside the engine and its adapters names the legacy workspace .sdlc task, inbox or config path

  Scenario: Every behavior specification has a test module
    Given the behavior specifications under tests/features
    When the repository quality checks run
    Then each specification name matches at least one test module
