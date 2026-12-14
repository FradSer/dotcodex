## What else moves

| Read | When |
| --- | --- |
| [Page motion](page-motion.md) | The motion layer of a page built from a brief: the hero entrance, hover and press, the loops, the scroll rules and the reduced-motion fallback. |
| [Page moments](page-moments.md) | The one or two dealt moments a page carries, and how each is mounted. |
| [Scenes](scenes.md) | The one big scroll scene a tech page may carry: what it needs, how to mount it and how to check it. |
| [Performance cheatsheet](performance-cheatsheet.md) | The short frame-cost table. |
| `references/motion/animate/overview.md` | Implementing or refining web motion, with its [recipes](animate/RECIPES.md). |
| `references/motion/animate-expo/overview.md` | React Native and Expo motion on the native thread, with its [recipes](animate-expo/RECIPES.md). |
| `references/motion/animation-performance/overview.md` | Diagnosing a janky or dropping animation, and choosing a cheaper property. |
| `references/motion/animation-vocabulary/overview.md` | Describing an animation precisely before implementing it. |
| `references/motion/choreograph/overview.md` | Several elements move together: what moves, in what order, how much they overlap and what stays still. |
| `references/motion/gestures/overview.md` | Drag, swipe, fling, hold and sheet interactions that track the finger 1:1 and stay interruptible. |
| `references/motion/interrupt-ui/overview.md` | Interrupting every animation halfway to find the ones that jump, restart, ignore clicks or block the page, and fixing the cause. |
| `references/motion/review-animations/overview.md` | Reviewing specific motion, with its [standards](review-animations/STANDARDS.md). |
| `references/motion/improve-animations/overview.md` | Planning improvements across existing motion, with its [audit](improve-animations/AUDIT.md) and [plan template](improve-animations/PLAN-TEMPLATE.md). Plans stay read-only. |
| `references/motion/find-animation-opportunities/overview.md` | Finding worthwhile new motion, including what should stay instant. Read-only proposals. |
| `references/motion/remove-animations/overview.md` | Removing the animations an interface does not need. It edits code, and only to subtract. |

The requirement that motion respects `prefers-reduced-motion` is [accessibility](../accessibility/overview.md)'s. Where a build mode supplies its own motion values, that mode governs its own work: a page built from a brief follows [page build](../page-build/overview.md), and a product interface follows this file.
