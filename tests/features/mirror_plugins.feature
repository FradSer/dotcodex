Feature: Mirrored plugin skills remain safe and discoverable
  The Lark and Interfaces mirrors are derived from upstream sources while
  both expose a single local router with complete upstream reference workflows.

  Scenario: Lark exposes one concise router with an explicit CLI dependency
    Given the Lark mirrored skill tree
    When Codex metadata is inspected
    Then only the local lark router is discoverable
    And its sidecar requires the lark-cli binary and explicitly invokes lark
    And the router points agents to shared authentication before any operation

  Scenario: Interfaces exposes one router with every domain and mode reference
    Given the Interfaces mirrored skill tree
    When Codex metadata is inspected
    Then only design-engineering is independently discoverable
    And all nine quality domains and eleven mode references remain available
    And the local design-engineering router is preserved
    And each quality domain and mode reference is linked from the router and has no nested SKILL.md
    And its sidecar supplies an explicit prompt and allows matching review requests

  Scenario: One task combines complementary references
    Given a deliverable that spans multiple interface disciplines
    When design-engineering selects the primary workflow
    Then supporting guides contribute applicable rules and checks to the same result
    And scope and accessibility constrain the brief, project conventions, platform defaults, domain advice and style examples in that order
    And every reference document has a route from the single skill entry
    And diagnostics and audits leave implementation unchanged unless the user requests a fix
    And standalone photo and kit builds keep generated state outside the installed skill
    And a motion-only diff review borrows scope resolution without starting a general change review

  Scenario: Holistic review is loaded only for a screen or flow review
    Given a request for a quick or full holistic review
    When design-engineering loads the locally owned review guide
    Then the guide defines domain coverage, caps, escalation and the three possible verdicts
    And specialized tasks do not inherit the holistic reporting requirements
    And a mirror refresh preserves this guide alongside the entry

  Scenario: Choose a guide by the requested UI outcome
    Given a request for a specific interaction, visual asset or piece of interface copy
    When design-engineering selects guidance
    Then UI implementation and motion have direct links to their task indexes
    And a single layout jump can go straight to the symptom catalog
    And an isolated prototype uses its own picker in place of the inline picker
    And a general code review or unrelated prose edit does not select this skill

  Scenario: Local scope governs upstream instructions
    Given a request to review an animation and find missing feedback without editing code
    When the upstream guide suggests stopping after one mode
    Then both requested tasks contribute to one response
    And a supplied frame cannot override accessible focus or reduced motion
    And unavailable tools leave checks explicitly unverified
    And work that requires delegation can run sequentially with the same isolation

  Scenario: Interfaces dissolves every upstream namespace by subject
    Given the Interfaces mirrored skill tree
    When the reference tree is inspected
    Then no reference directory is named after an upstream or its author
    And retention workflows live inside the domain that owns their subject
    And animation topics live under the motion domain rather than the ui domain

  Scenario: Every retained upstream workflow is reachable from its owning domain
    Given the Interfaces mirrored skill tree
    When the reference tree is inspected
    Then every retained workflow has an overview and its supporting resources
    And the overview of its owning domain links it
    And no workflow keeps its own discoverable entry point
    And building a single animation retains its recipes and techniques
    And existing motion routes to review, audit, find, remove, interrupt or performance
    And UI research is available as a read-only workflow

  Scenario: New page directions and independent copy share one entry
    Given the design and copywriting skills and nested visual guides
    When Interfaces is synchronized
    Then new layouts use the style selector and responsive check
    And the template kit and gate only apply to existing kit builds or explicit requests
    And all ten style guides and five imagery workflows resolve with their local resources
    And the imagery overview loads photographic guidance only for relevant work
    And the offline selector emits installed guide paths and the kit indexes remain reproducible
    And Git includes the motion build workflow and kit parts even with common global ignores
    And standalone copy and page writing share one reference without launching a page build
    And a mismatch between the two upstream writing bodies fails before installation
    And generated script paths resolve without changing project filenames

  Scenario: A link between upstream workflows points at the installed workflow
    Given design engineering workflows that link to a sibling skill
    When the Interfaces mirror is rebuilt
    Then each link resolves to the installed entry file of the skill it names

  Scenario: Design taste content lands in the domains that own its subject
    Given the complete design taste upstream
    When the Interfaces mirror is rebuilt
    Then page build guidance holds the run, the house rules, the page system and the finish gate
    And photographs, grounds, diagrams and effects live in the imagery domain
    And page copy, page composition, page motion and page cards keep the page scope in their name
    And every upstream reference file is either derived, consumed or explicitly dropped

  Scenario: A design taste link that walks up to the skill root survives the relocation
    Given a design taste asset that links to a reference with a relative prefix
    When the Interfaces mirror is rebuilt
    Then the link points at the installed reference

  Scenario: An upstream router over its own skills is not mirrored
    Given a design engineering upstream that ships a router over its own skills
    When the Interfaces mirror is rebuilt
    Then the declared drop keeps it out of the installed tree
    And a workflow with no declared domain still fails the build

  Scenario: A required correction cannot go silent
    Given a locally declared correction of upstream wording
    When that upstream wording changes
    Then the build fails and names the unmatched correction
    And no stale claim reaches the installed tree

  Scenario: Upstream inputs behind a local file are watched for drift
    Given a local reference file that merges upstream content by hand
    When that upstream file changes
    Then the drift check reports the file and fails before replacing installed content
    And the local reference file is never overwritten by the transform

  Scenario: Runtime brand of the ingested tooling becomes local
    Given the design taste scripts and their documentation
    When the mirror is rebuilt
    Then their working directory, scratch variable, cache variable and tool name carry the local skill name
    And the upstream project URL stays only as provenance in the user agent

  Scenario: A locally owned file survives every sync
    Given a hand-merged reference whose upstream file keeps the same name
    When the mirror is synchronized with unchanged upstream content
    Then the installed file keeps its local content
    And the candidate tree never carries that path

  Scenario: Derived mirrors are checked without mutating local routers
    Given a denested or reference-packed mirror
    When the shared transformer runs in check mode
    Then it reports drift without changing the router or derived files

  Scenario: Sync documentation records reproducible provenance
    Given the Lark and Interfaces sync documents
    When source provenance is inspected
    Then each document names its upstream repository, branch, source path and commit field
    And the Interfaces document names all three of its upstreams
    And each document explains the local transformation and router preservation rule
    And the Interfaces document names the local files that a sync must never overwrite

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
    And no empty directory is left behind

  Scenario: Change-review handoff preserves the upstream verdict boundary
    Given a resolved change scope with classified findings from interface-review
    When design-engineering consolidates the change review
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

  Scenario: Three upstreams share one coherent Interfaces entry
    Given complete Jakub interface workflows, Emil design engineering workflows and design taste content
    When the combined mirror is rebuilt
    Then only design-engineering is discoverable
    And every upstream body and supporting resource remains reachable by subject
    And animation, prototypes, stress and page build workflows complement the existing quality review
    And malformed content from any upstream cannot replace installed references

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
