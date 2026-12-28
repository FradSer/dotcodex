Feature: Current Codex plugin compatibility
  Plugins must load predictably and retain their contracts when installed from a clone.

  Scenario: Only supported plugins ship
    Given the local marketplace and plugin directory
    When their contents are compared
    Then both contain only sdlc, git, lark and interfaces

  Scenario: Skill invocation is deliberate
    Given every discoverable skill in the marketplace
    When its Codex metadata is validated
    Then its display name, description and invocation prompt are present
    And commit, Lark, sdlc and interface guidance support implicit invocation
    And publishing and repository setup workflows require explicit invocation

  Scenario: Independently packaged plugins contain their resources
    Given a registered plugin and its manifest
    When the plugin is validated
    Then manifest paths start with ./ and stay inside that plugin
    And skill references resolve inside that plugin after a regular-file installation
    And shared resources are referenced directly without omitted symbolic links
    And duplicate metadata keys and malformed versions are rejected

  Scenario: Marketplace paths cannot silently skip a plugin
    Given a marketplace entry whose name matches a manifest
    When its source path names another directory or escapes the repository
    Then validation fails before installation

  Scenario: CLI authentication is separate from installing skills
    Given plugins that contain skills and no registered service connections
    When the marketplace is installed
    Then authentication is deferred until the relevant CLI is used
    And local Git and interface guidance can load without a service account
