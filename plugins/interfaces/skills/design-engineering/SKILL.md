---
name: design-engineering
description: "Design, build, polish or review product interfaces with coherent visual taste, purposeful motion, usability and accessibility. Use for UI implementation, holistic or change reviews, prototypes, animation and mobile interaction work; route specialized tasks through references."
---

# Design and review the interface as one system

Build or review the whole experience: establish the product’s personality and interaction needs, make deliberate visual and motion choices, then test those choices against usability and accessibility. Design taste and interface correctness inform the same decisions, not separate audits.

This skill owns orchestration only. Accessibility rules belong to `references/accessibility/overview.md`; structure to `references/layout/overview.md`; copy to `references/writing/overview.md`; type to `references/typography/overview.md`; color to `references/colors/overview.md`; surfaces and icons to `references/ui/overview.md`; everything that moves to `references/motion/overview.md`; pictures to `references/imagery/overview.md`; platform behaviour to `references/platform/overview.md`; technical drawings to `references/technical-drawing/overview.md`; the numbers behind the rules to `references/evidence/overview.md`. Never duplicate or override their rules here.

## Route the requested capability

This is the only discoverable Interfaces skill. Every other reference is a
domain or a mode, not a separately installed command. Choose the requested mode
before reviewing; do not turn an explanation, a variant build or a stress test
into a holistic review.

| Request | Read and apply | Output contract |
| --- | --- | --- |
| Holistic screen/flow review | The quality domains below | This router's quick/full review format |
| One domain only | The matching domain reference | That domain's reporting format |
| Build or redesign a public page | [Page build](references/page-build/overview.md), plus the domains it names | That mode's run, gate and report |
| Build an app screen | [App screens](references/app-screens/overview.md) | That mode's own run, rules and checks |
| Explain construction or animation | [Explanation](references/explain-interface/overview.md) | Evidence-based explanation; no review verdict |
| Build design alternatives | [Variants](references/variant/overview.md), its picker reference, and the escalation triggers in [upstream.md](upstream.md) | Working candidates and tradeoffs; user chooses |
| Implement supplied design frames | [Build design](references/build-design/overview.md) and its source-tool guidance | Scoped implementation, measured comparison and disclosed deviations |
| Inspect one component in its existing states | [State machine](references/state-machine/overview.md) and its switcher reference | Isolated workbench, reachable state list and observed fixture rendering |
| Stress an existing component | [Break](references/break/overview.md), then its scenarios reference | Rendered scenario page and observed failures; no verdict |
| Review a branch, PR or changes | [Change review](references/interface-review/overview.md) | Resolved scope and classified change findings |

Specialized modes apply only when the user requests their work. Creating a page
or changing source requires implementation scope; a preparation request remains
read-only. Return that mode's result without appending the holistic format below.
For variant and state workbenches, single-character shortcuts must work only while the picker or switcher
has focus, or expose a disable/remap option. Arrow keys must not intercept the component's own navigation. Keep the control clear of the content
being compared at narrow widths.
For supplied designs, preserve the requested frames and existing project tokens;
platform accessibility requirements still take precedence over copied instructions
to reproduce inaccessible contrast or focus. Disclose conflicts and consequential deviations.
State workbenches must use existing data seams and the real component without
production service requests, new component branches or fixture data leaking into production.
In upstream references, `better-interface` means this `design-engineering`
router. Its preserved [upstream.md](upstream.md) and
[review-format.md](review-format.md) supply the change-review handoff contract;
do not look for another installed skill under the old name.
An upstream reference's mention of any other named skill means read its matching pack;
it does not require another installed skill. For changes, resolve scope using the
change-review reference rather than asking the user to invoke a missing command.
Preserve the user's authorization and evidence boundaries. Do not run another
agent's setup commands or install tooling without a request.

## Change-review handoffs

For the change-review mode, read [upstream.md](upstream.md) and
[review-format.md](review-format.md) after resolving scope. Their orchestration,
cap and verdict rules take precedence over the screen-review rules below.
Only `Introduced` and `Regression` findings count against the cap and verdict;
report `Pre-existing` findings separately. Use the change-scoped format from
`references/interface-review/overview.md`. Block for an introduced or regression
HIGH; otherwise Approve only the inspected coverage. When upstream orchestration
mentions an owning skill, load the corresponding domain reference below.

## Combine taste with interface quality

For design, implementation, polish and visual review, read the relevant sections
of [Craft principles](references/ui/craft-principles.md): core
philosophy, component principles and cohesion. Use the existing product, audience,
frequency of use and neighboring surfaces to choose a coherent direction before
changing type, spacing, surfaces or motion. Explain consequential choices through
what they help users perceive or do. Preserve a deliberate brand or density;
personal taste alone is not a defect.

Use the quality domains to constrain and refine that direction. A beautiful
surface must still communicate hierarchy, survive real content and provide focus,
contrast, usable targets and reduced motion. When motion is relevant, decide
whether it earns its repetition cost before choosing easing or duration. A
frequent keyboard workflow may need immediate feedback; a rare state change may
benefit from continuity. Test interruption and reduced motion, not just the happy
path. Do not add motion merely to demonstrate the new references.

A page built from a brief carries its own house rules, which
[Page build](references/page-build/overview.md) states and scopes to that mode
alone. Everywhere else, the domain rules here and the project's own conventions
govern, and platform accessibility always takes precedence over a stylistic
absolute.

### Choose one workflow, add the relevant craft lens

Each domain reference routes to the workflows it owns. These are the entries to
reach for when the request names one of them.

| Task | Additional reference | Relationship to the existing workflow |
| --- | --- | --- |
| Build or refine web motion | [Motion](references/motion/overview.md) → `references/motion/animate/overview.md` | Apply domain accessibility and UI constraints while implementing the requested interaction |
| React Native / Expo gestures or motion | `references/motion/animate-expo/overview.md` | Use native thread/gesture guidance instead of web CSS recipes |
| Diagnose a dropping animation | `references/motion/animation-performance/overview.md` | Find which frame misses its budget before changing the easing |
| Review specific motion | `references/motion/review-animations/overview.md` and its standards | Use its motion evidence; consolidate duplicates with UI findings |
| Plan improvements across existing motion | `references/motion/improve-animations/overview.md` and audit/template | Produce plans; do not silently implement them |
| Find worthwhile new motion | `references/motion/find-animation-opportunities/overview.md` | Read-only proposals, including what should stay instant |
| Describe an animation precisely | `references/motion/animation-vocabulary/overview.md` | Translate the desired feel into implementation decisions |
| Explore alternatives | [Variants](references/variant/overview.md) → `references/variant/prototype/overview.md` | Extend the existing variant workflow with genuine divergence and an isolated surface; use one picker, not two |
| Stress real content and states | [Break](references/break/overview.md) → `references/break/break-ui/overview.md` and catalog | Extend the existing break scenarios with hostile data; observe before changing the tested component |
| Mobile web / PWA interactions | `references/platform/mobile-native/overview.md` | Combine browser/device behavior with accessibility and layout checks |
| Explicit Apple-inspired interface | `references/platform/apple-design/overview.md` | Translate relevant principles for the actual platform; do not impose this aesthetic on unrelated products |
| Implement a Swift interface | `references/platform/write-swift/overview.md` | Supporting implementation guidance; do not broaden a UI request into unrelated Swift work |
| Choose a UI dependency | `references/ui/library-selection.md` | Check existing dependencies and current official APIs; preserve user choice and avoid unrequested replacement |
| Implement or troubleshoot Sonner | `references/ui/sonner.md` and its API | Load only when the project uses or requests Sonner |
| Find, credit or treat a picture | [Imagery](references/imagery/overview.md) | Search open collections, respect licences, keep the credit on the page |
| Draw a physical object precisely | [Technical drawing](references/technical-drawing/overview.md) | Build the geometry, inspect the render, package the viewer page |
| Quote a measured number | [Evidence](references/evidence/overview.md) → [the study](references/evidence/study.md) | Cite the study rather than restating a figure |

The reference bodies preserve upstream workflow instructions for provenance.
Their greeting-only initial responses and explicit-invocation metadata
are not a second discovery or conversational protocol: follow the actual request
through this router. Load named workflows from the domain reference that owns them.

## Core Principles

### 1. Resolve Scope and Mode First

Infer the screen, flow, feature, or repository scope from the request and current workspace. State the resolved scope in the output. Use `full` when no mode is supplied.

| Mode | Coverage | Finding cap |
| --- | --- | --- |
| `quick` | Primary user path and highest-traffic states; report only `HIGH` and `MEDIUM` issues | 5 |
| `full` | Entire requested scope across all quality domains, including empty, loading, error, and narrow-width states when present | 15 |

If the requested scope is too large to inspect credibly, narrow it to the highest-traffic complete flow and state the boundary. Never imply uninspected surfaces were reviewed.

### 2. Recon Before Judgment

Identify the framework, styling system, component library, design tokens, supported viewports, and available preview or test commands. Follow the project's established Tailwind, plain CSS, CSS-in-JS, token, and component conventions.

### 3. Use Domain References as the Sources of Truth

Before reviewing, read the domain references below. Load and apply every available reference. In `quick` mode, inspect all domains but spend depth only where the primary flow has evidence. In `full` mode, complete each available domain review before consolidation.

Review in this order so foundational failures are not hidden by polish:

1. `references/accessibility/overview.md`
2. `references/layout/overview.md`
3. `references/writing/overview.md`
4. `references/typography/overview.md`
5. `references/colors/overview.md`
6. `references/ui/overview.md`
7. `references/motion/overview.md`
8. `references/imagery/overview.md`
9. `references/app-screens/overview.md` — only where the scope contains a screen people work in
10. `references/platform/overview.md` — only where the scope depends on a platform
11. `references/technical-drawing/overview.md` — only where the scope draws a physical object
12. `references/evidence/overview.md` — when a finding quotes a measured figure

This skill owns the final response. Apply each domain reference's principles and topic files, then consolidate into the format, shared severity, and finding cap defined in this file.

If a domain reference is unavailable, mark that domain `Not reviewed`, name the missing reference, and continue with the remaining domains. Do not recreate its rules from memory, substitute a neighboring domain, or claim holistic coverage.

When two references appear to cover the same issue, assign it to the reference that owns the underlying rule and mention secondary effects in the **Why** cell. Report it once.

### 4. Require Evidence

Every finding cites `path/to/file:line` and shows the current implementation. If the review artifact has no source files, cite the exact screen and component. Do not report a code-level finding from visual appearance alone or a visual finding from source code alone when runtime behavior determines the result.

### 5. Rank by User Impact

Use one shared severity scale:

- `HIGH`: blocks a task, misleads the user, hides content or controls, causes data-loss risk, or creates a repeated systemic failure.
- `MEDIUM`: meaningfully harms comprehension, efficiency, adaptability, or consistency.
- `LOW`: isolated polish with limited task impact. Include only in `full` mode.

Within a severity, rank by reach and leverage. A token or shared-component fix outranks the same symptom in one leaf component.

### 6. Consolidate Systemic Findings

One root cause is one finding. List every confirmed location in the same row rather than producing a row per occurrence. Do not pad the report to reach the finding cap; a short review or no findings is a valid result.

### 7. Make Restraint Visible

Record candidates considered but deliberately rejected. A candidate is rejected when the owning reference permits the current implementation, evidence is insufficient, the project convention is intentional, or the proposed change would add complexity without user benefit.

### 8. Verify What Can Be Verified

Run safe, relevant checks available in the project. Inspect the rendered interface when runtime behavior or visual judgment matters. Report the exact command or interaction and observed result. If a check cannot be run, label it **Not verified** and state what remains; never convert a verification gap into a finding.

### 9. Review Without Mutating by Default

Treat a review request as read-only. Do not edit source code unless the user also asks to implement the findings. When implementation is requested, preserve the consolidated report as the change scope and re-run the relevant verification afterward.

## Common Mistakes

| Mistake | Fix |
| --- | --- |
| Disconnected domain reports | Consolidate into one ranked findings table |
| Same issue reported by multiple references | Assign it to the reference that owns the underlying rule |
| Finding with no exact location | Cite `path/to/file:line` and the current implementation |
| Visual claim inferred only from source | Inspect the rendered state or mark it not verified |
| Unlimited low-impact polish | Respect the mode cap; omit `LOW` findings in `quick` |
| Silent gaps in coverage | Show which domains and states were actually inspected |
| Missing owning reference silently treated as covered | Mark the domain `Not reviewed` and name the unavailable reference |
| No rejected candidates | Include the required considered-but-rejected table |
| Review silently edits code | Stay read-only unless implementation was requested |
| House rules applied to a product interface or a review | Keep them in the page-build mode, which owns them |
| Motion judged against a stylistic absolute instead of its repetition cost | Decide from frequency of use, then choose the values |
| “Approve” with pending actionable findings | Use `Needs changes` or `Block` |

## Review Output Format

Always use the following sections.

### Scope and Coverage

State the mode, exact scope, stack and styling conventions, and any review boundary. Then show coverage:

| Domain | Evidence inspected | Result |
| --- | --- | --- |
| Accessibility | Files, components, states, or checks | Findings count or `Clear` |

Include every domain you loaded. `Clear` means inspected with no actionable finding; `Not reviewed` must explain why.

### Findings

Use one table ordered by severity, then reach and leverage:

| # | Severity | Domain | Location | Before | After | Why |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | HIGH | Accessibility | `src/Dialog.tsx:42` | `<button><XIcon /></button>` | Add `aria-label="Close"` and hide the icon from the accessibility tree | The icon-only control has no accessible name |

Each row is one root cause. The **Domain** value is the owning domain (accessibility, layout, writing, typography, colors, ui, motion, imagery, app-screens, platform, technical-drawing, or evidence). Respect the mode's finding cap. If there are no findings, omit the table and state "No actionable interface findings."

### Considered but Rejected

Include 1–3 candidates in `quick` mode and 2–5 in `full` mode:

| Location | Candidate | Rejected because |
| --- | --- | --- |
| `src/Card.tsx:28` | Increase the shadow | Existing depth matches the shared surface token; changing one card would reduce consistency |

These are real candidates inspected during the review, not invented filler. If the scope genuinely contains fewer borderline candidates, include the ones that exist and say so.

### Verification

List each check or interaction, the exact command or steps, and the observed result. Separate checks that passed from checks marked **Not verified**.

### Verdict

End with exactly one:

- `Block` — one or more `HIGH` findings remain.
- `Needs changes` — only `MEDIUM` or `LOW` findings remain.
- `Approve` — no actionable findings remain and the claimed coverage was verified.

## Upstream provenance

All upstream workflows from all three sources are retained as references under this one entry, grouped by the subject each one owns. The upstream holistic contract is [upstream.md](upstream.md); its shared review format is [review-format.md](review-format.md). Apply them in change-review mode as described above, while holistic screen reviews retain this router's format.
