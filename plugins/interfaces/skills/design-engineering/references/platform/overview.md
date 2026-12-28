# Platform

This domain owns the guidance that only applies on one platform or in one runtime: Apple-inspired interface principles, Swift implementation, and mobile web with its device behaviour. General layout, type, colour and motion rules still belong to their own domains; this domain adds what changes on the target platform.

A platform's own conventions win where they conflict with a stylistic preference from another domain. State the tradeoff and verify it on the available platform rather than applying a web habit to a native surface, or the reverse.

| Read | When |
| --- | --- |
| `references/platform/apple-design/overview.md` | The request is explicitly an Apple-inspired interface. Translate the principles for the actual platform; do not impose this aesthetic on unrelated products. |
| `references/platform/write-swift/overview.md` | Implementing a Swift or SwiftUI interface. Supporting implementation guidance; do not broaden a UI request into unrelated Swift work. |
| `references/platform/mobile-native/overview.md` | Mobile web, a PWA, or an interaction that depends on device behaviour such as a safe area, a gesture or a virtual keyboard. |

For Apple-style materials, check increased contrast and reduced transparency together in each supported theme. Keep the fallback surface and text legible as a pair. On mobile web, scope tap feedback and scroll changes to the requested control. Replace a tap highlight only where pressed feedback exists, and apply each safe-area inset once.

## What this domain does not own

- Accessibility requirements, including touch target size and reduced motion, are [accessibility](../accessibility/overview.md)'s, on every platform.
- Scroll and gesture animation timing is [motion](../motion/overview.md)'s. Use [component motion](../motion/build/overview.md) for new web interactions, [existing motion](../motion/improve-animations/overview.md) for review and diagnosis, and [Expo](../motion/animate-expo/overview.md) for React Native.
- Layout breakpoints and safe-area insets are [layout](../layout/overview.md)'s.

## Reporting

**Severity.** `HIGH` breaks the interface on that platform, or hides content from a user of it. `MEDIUM` is a platform convention violated in a way users notice. `LOW` is isolated polish.

**Verification.** State which platform the claim holds on and how it was checked. A behaviour that only reproduces on hardware, or only in one runtime, is `Not verified` unless it was observed there. Report every check you could not run as `Not verified`.

**Format.** Group findings under the principle each violates, ordered by severity, one row per root cause listing every location it appears in:

| Severity | Location | Before | After | Why |
| --- | --- | --- | --- | --- |

`Location` is `path/to/file:line`. End with `Block` when any `HIGH` remains, `Approve` otherwise.
