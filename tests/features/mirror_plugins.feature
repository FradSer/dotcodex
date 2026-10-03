Feature: Mirrored plugin skills remain safe and discoverable
  The Lark and Interfaces mirrors are derived from upstream sources while
  their local routers remain the only discoverable entry points.

  Scenario: Lark exposes one concise router with an explicit CLI dependency
    Given the Lark mirrored skill tree
    When Codex metadata is inspected
    Then only the local lark router is discoverable
    And its sidecar requires the lark-cli binary and explicitly invokes lark
    And the router points agents to shared authentication before any operation

  Scenario: Interfaces exposes one router and progressive reference packs
    Given the Interfaces mirrored skill tree
    When Codex metadata is inspected
    Then only better-interface is discoverable
    And each reference pack is linked from the router and has no nested SKILL.md
    And its sidecar supplies an explicit prompt and allows matching review requests

  Scenario: Derived mirrors are checked without mutating local routers
    Given a denested or reference-packed mirror
    When the shared transformer runs in check mode
    Then it reports drift without changing the router or derived files

  Scenario: Sync documentation records reproducible provenance
    Given the Lark and Interfaces sync documents
    When source provenance is inspected
    Then each document names its upstream repository, branch, source path and commit field
    And each document explains the local transformation and router preservation rule

  Scenario: Cross-skill links remain valid at every nesting depth
    Given a mirrored reference nested inside a sub-skill
    When the shared transformer renames and rewrites entry files
    Then links resolve to the actual target entry with anchors preserved
    And a repeated transformation makes no further change

  Scenario: Backups preserve prior snapshots outside installed skills
    Given existing backup snapshots and a changed derived reference
    When a sync creates a new backup
    Then the original reference is preserved outside the plugin package
    And no existing snapshot is pruned or overwritten

  Scenario: Deep nested skills cannot remain discoverable
    Given an upstream tree with outer and inner skill entry files
    When the mirror transformer checks and renames nested skills
    Then every non-router SKILL.md is reported and demoted
    And links to both entry files resolve after the transformation

  Scenario: Markdown normalization respects fence lengths
    Given a four-backtick code block containing a three-backtick example
    When derived Markdown whitespace is normalized
    Then code content is not converted into a Markdown hard break
    And normalization remains idempotent
