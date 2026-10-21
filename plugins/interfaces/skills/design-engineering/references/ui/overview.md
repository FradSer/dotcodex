# UI polish

This domain holds the visual polish for surfaces, icons and radii, with the exact value each detail takes. It applies once the underlying interaction is sound, and a polish finding never outranks a broken interaction.

Motion, easing, durations and scroll behaviour belong to [motion](../motion/overview.md). Text wrapping, font rendering, tabular numbers and text spacing belong to [typography](../typography/overview.md). Hit areas, keyboard support, ARIA and the reduced-motion requirement belong to [accessibility](../accessibility/overview.md). Grouping, section spacing, breakpoints and spatial RTL belong to [layout](../layout/overview.md), except directional icon mirroring.

## Exact values, optional polish

The values below are exact, not ranges to approximate. `0.96` is not `0.95`. The optical nudges and the concentric padding cutoff are the exceptions: they are starting points, judged by eye.

Keep the project's component library, tokens and density. A deliberate and consistent project convention, such as a style with no shadows, is a preference and not a finding. The same detail done two ways within the project is a finding.

## Outer radius equals inner radius plus padding

Where nested surfaces share a visible, even inset, the outer radius is the inner radius plus the padding plus any border width. Past `24px` of padding, or where the padding is deliberately asymmetric, treat the layers as separate surfaces and keep each one's radius token. Recipes are in [surfaces.md](surfaces.md).

## Align optically where geometry looks off

Where geometric centering looks off, nudge by eye. Give a button `2px` less padding on its icon side, shift a play triangle toward its point and fix asymmetric glyphs in the SVG itself. Recipes are in [surfaces.md](surfaces.md#optical-alignment).

## Shadows for elevation, borders for structure

Where a border exists only to create depth, replace it with layered transparent `box-shadow` values. Keep borders on dividers, separators, table cells and selected states. Keep them on form inputs too, whose boundary needs 3:1 non-text contrast under [accessibility](../accessibility/overview.md). Focus rings belong to [accessibility](../accessibility/overview.md) as well.

Forced-colors mode removes every `box-shadow`. Keep `border: 1px solid transparent` under a shadow ring so that mode still draws an edge. Recipes are in [surfaces.md](surfaces.md#shadow-recipes).

A page built from a brief applies the house rules in [page build](../page-build/overview.md), which put no shadow on a surface at rest. A product interface keeps this section's guidance; the rule that applies is the one the active mode owns.

## Outline images in pure black or white

Give content images a `1px` outline inset by `1px`. Use `oklch(0 0 0 / 0.1)` in light mode and `oklch(1 0 0 / 0.1)` in dark. Never use a palette near-black, a tinted neutral or the accent color, because the tint shows as a colored fringe on the image edge. Skip transparent artwork such as logos and illustrations. The recipe is in [surfaces.md](surfaces.md#image-outlines).

## Contain scroll inside overlays

Give scrollable dialogs, drawers, menus and side panels `overscroll-behavior: contain`, so scrolling past their end never scrolls the page behind.

## Match icon stroke to text weight

An icon's rendered stroke tracks the weight of the text beside it, from `1.5px` at 400 to `2.5px` at 700. Use one icon library per surface. The table, sizing and grid rules are in [icons.md](icons.md).

## One SVG, recolored per state

Icons use `currentColor` and take hover, selected and disabled states from CSS color and opacity, never from separate assets. Outline is the default variant, and fill marks the active state. Under `dir="rtl"`, mirror only icons whose meaning follows reading direction. See [icons.md](icons.md#icons-in-rtl).

## Craft principles and library choices

| Read | When |
| --- | --- |
| `references/ui/craft-principles.md` | Choosing a coherent direction for a product's personality, its component principles and its cohesion before changing type, spacing, surfaces or motion. |
| `references/ui/library-selection.md` | Choosing or replacing a UI dependency: toasts, charts, drag and drop and the rest of the curated list. |
| `references/ui/sonner.md` | The project uses or requests Sonner. Its [API](sonner-api.md) is beside the guidance. |

## Before you finish

| Detection | Fix |
| --- | --- |
| Padded parent and child with the same `rounded-*` or `border-radius` | Add the padding to the outer radius |
| `box-shadow: 0 0 0 1px` ring with no `border` beside it | `border: 1px solid transparent` |
| `outline-slate-*`, `outline-zinc-*` or a hex outline color on `img` | `outline-black/10` and `dark:outline-white/10` |
| `fill="#..."` or `stroke="#..."` inside an icon SVG | `currentColor` |
| `overflow: auto` or `overflow-y-auto` on a dialog, drawer or menu with no `overscroll-behavior` | `overscroll-behavior: contain` |
| Two icon libraries, or two stroke weights, on one surface | One library and the weight the neighbouring text uses |

Motion detections, such as `transition: all`, an ungated transform or a `will-change` without a target, belong to [motion](../motion/overview.md).

## Reporting

**Severity.** `HIGH` breaks an interaction or hides content. Two escalation triggers land here: a keyboard-reachable control with no visible focus indicator, and content or a control unreachable at `320px` width or `200%` zoom. `MEDIUM` is a visible inconsistency in surfaces or icons. `LOW` is isolated polish.

**Verification.** Without a browser, read every state the component defines from the code. With one, walk each state and inspect the rendered surface at both appearances. Report every check you could not run as `Not verified`.

**Format.** Group findings under the principle each violates, ordered by severity, one row per root cause listing every location it appears in:

| Severity | Location | Before | After | Why |
| --- | --- | --- | --- | --- |

`Location` is `path/to/file:line`. `Why` names the principle and the user impact.

End with `Block` when any `HIGH` remains, `Approve` otherwise, leaving the rest in the table as work to do. Never `Approve` coverage you did not inspect. With nothing to report, state "No actionable UI-polish findings" and report verification.
