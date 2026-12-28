# Holistic screen and flow review

Use this guide for a whole screen, flow or product. It owns the combined report. Use each domain for its rules and evidence only. A review of what changed follows [change review](../interface-review/overview.md) instead.

## Establish coverage

Resolve the target from the request and workspace. If necessary, narrow to the highest-priority complete flow and state exclusions. Identify the stack, tokens, components, supported viewports, preview commands and documented conventions. Respect deliberate design choices. Report a faulty shared rule or token at its source.

| Mode | Coverage | Findings | Rejected candidates |
| --- | --- | --- | --- |
| `quick` | Primary path and most-used states | Up to 5 HIGH or MEDIUM | 1–3 |
| `full` (default) | All requested surfaces, including empty, loading, error and narrow states where present | Up to 15 across all severities | 2–5 |

Read these domain overviews in order for both modes. Follow detailed topics only for evidence in scope.

1. `references/accessibility/overview.md`
2. `references/layout/overview.md`
3. `references/writing/overview.md`
4. `references/typography/overview.md`
5. `references/colors/overview.md`
6. `references/ui/overview.md`
7. `references/motion/overview.md`
8. `references/imagery/overview.md`
9. `references/platform/overview.md` when behavior depends on the platform

## Consolidate evidence

Use only [Rank by user impact](../../upstream.md#rank-by-user-impact) from the upstream contract for severity and escalation triggers. The owning domain must confirm the failure. List every confirmed trigger first as HIGH, outside the cap. Use the limits and verdicts on this page.

Cite `path:line` with the current implementation or the exact screen and component for a visual artifact. Source can prove a fixed width exceeds a viewport. Inspect the rendered state for runtime claims. A missing check is a verification gap. When a reference is unavailable, name it and leave that domain unreviewed.

Group all affected locations under the cause. Rank by severity, then reach and leverage. Prefer deleting unnecessary behavior, using the native control, reusing a project primitive or correcting a value before adding code.

## Return one review

1. **Scope and coverage** — Name the mode, boundaries, stack and project guidance found. Give a row per applicable domain with the inspected evidence and total count, `Clear` for inspected work without findings or `Not reviewed` with a reason.
2. **Findings** — Use one table with #, Severity, Domain, Location, Before, After and Why. Include secondary effects and user impact in Why. Count omitted findings below the table. If empty, write “No actionable interface findings.”
3. **Considered but rejected** — Give the location, candidate and reason for each real borderline decision. Say when fewer exist. Never pad either table.
4. **Verification** — Record commands or interactions and observed results. Mark unavailable checks `Not verified`. When fixes are requested, use the findings as scope and repeat the affected checks.
5. **Verdict** — Use `Block` for any HIGH or `Needs changes` for remaining MEDIUM or LOW findings. Use `Approve` only for verified coverage with no actionable findings. Name unreviewed domains alongside the verdict. If nothing was verifiable, report the blocker and withhold approval.
