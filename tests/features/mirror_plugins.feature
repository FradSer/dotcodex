Feature: Mirrored plugin skills remain safe and discoverable
  The Lark and Interfaces mirrors are derived from upstream sources while
  both expose a single local router with complete upstream reference workflows.

  Scenario: Lark exposes one concise router with an explicit CLI dependency
    Given the Lark mirrored skill tree
    When Codex metadata is inspected
    Then only the local lark router is discoverable
    And its sidecar requires the lark-cli binary and explicitly invokes lark
    And the router points agents to shared authentication before any operation

  Scenario: Interfaces exposes one router with all upstream reference packs
    Given the Interfaces mirrored skill tree
    When Codex metadata is inspected
    Then only design-engineering is independently discoverable
    And all thirteen upstream workflows and their resources remain available as references
    And the local design-engineering router is preserved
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

  Scenario: Complete Interfaces sync retains reference behavior and removes upstream deletions
    Given upstream skills with manual invocation metadata and standalone output formats
    When Interfaces is synced and checked again
    Then each upstream workflow and resource remains available in reference packs
    And the upstream holistic contract is retained beside the local router
    And the check is read-only and a repeated sync has no drift
    When an upstream skill is removed and sync runs again
    Then its reference pack is removed

  Scenario: Change-review handoff preserves the upstream verdict boundary
    Given a resolved change scope with classified findings from interface-review
    When the local holistic router consolidates the review
    Then it uses the upstream change contract and output format
    And pre-existing findings cannot block the change verdict

  Scenario: Single-router specialized modes keep their own behavior
    Given only design-engineering is discoverable with complete reference workflows
    When the user requests explanation, variants, stress testing or change review
    Then the router loads the selected reference and returns that mode's output
    And it does not require a separate installed skill or force a holistic verdict
    And single-character picker shortcuts require focus or a disable/remap option

  Scenario: Reference conversion preserves literal program identifiers
    Given a variant URL parameter and an explicit variant skill reference
    When the workflow becomes a reference pack
    Then the URL parameter remains variant and the skill reference becomes a local path
    And variant generation loads the full upstream escalation triggers

  Scenario: Two upstreams share one coherent Interfaces entry
    Given complete Jakub interface workflows and Emil design engineering workflows
    When the combined mirror is rebuilt
    Then only design-engineering is discoverable
    And every Emil body and supporting resource remains in a namespaced reference pack
    And animation, prototypes and stress workflows complement the existing quality review
    And malformed second-upstream content cannot replace installed references

  Scenario: Incomplete upstream router cannot replace the combined mirror
    Given missing or malformed better-interface discovery metadata upstream
    When a combined candidate is generated
    Then generation fails before installed content is replaced

  Scenario: Interfaces exposes the Design Engineering entry
    Given complete interface quality and design taste references
    When Interfaces is installed or synchronized
    Then only design-engineering is discoverable
    And its invocation is interfaces:design-engineering
    And upstream better-interface remains source provenance rather than a second entry
