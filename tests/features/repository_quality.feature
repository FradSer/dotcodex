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

  Scenario: Mirrored skills retain their local discovery shape
    Given the Lark and Interfaces mirrored skill trees
    When the repository quality checks run
    Then Lark contains no nested discoverable sub-skills
    And Interfaces remains in reference-pack form

  Scenario: Generated and temporary files stay out of version control
    Given the tracked repository files
    When the repository quality checks run
    Then no operating-system metadata, cache, or backup artifact is tracked

  Scenario: Workspace SDLC paths are not presented as current
    Given the tracked documentation, workflow assets, tools and tests
    When the repository quality checks run
    Then no file outside the engine and its adapters names the legacy workspace .sdlc task, inbox or config path

  Scenario: Every behavior specification has a test module
    Given the behavior specifications under tests/features
    When the repository quality checks run
    Then each specification name matches at least one test module
