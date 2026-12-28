## Motion workflows

| Read | When |
| --- | --- |
| `references/motion/build/overview.md` | Build or polish one web interaction. Decide whether it needs motion, then use the [recipes](build/RECIPES.md) or [techniques](build/TECHNIQUES.md). |
| `references/motion/animate-expo/overview.md` | React Native and Expo motion on the native thread, with its [recipes](animate-expo/RECIPES.md). |
| `references/motion/animation-vocabulary/overview.md` | Describe an animation precisely before implementing it. |
| `references/motion/choreograph/overview.md` | Coordinate order, timing, overlap and stillness across several elements. |
| `references/motion/gestures/overview.md` | Build drag, swipe, fling, hold and sheet interactions that track the finger and stay interruptible. |
| `references/motion/improve-animations/overview.md` | Assess or change existing motion. Choose one mode below. |
| [Performance cheatsheet](performance-cheatsheet.md) | Check frame costs at a glance. |

For existing motion, use [review](improve-animations/REVIEW.md) for a verdict or [find](improve-animations/FIND.md) for proposals. Both are read-only. An [audit](improve-animations/AUDIT.md) can write [plans](improve-animations/PLAN-TEMPLATE.md) without editing source. [Remove](improve-animations/REMOVE.md) only subtracts motion. [Interrupt](improve-animations/INTERRUPT.md) tests rapid reversals and [performance](improve-animations/PERFORMANCE.md) traces dropped frames. Fix defects only within the requested scope. Consult the [shared rules](improve-animations/RULES.md) when the selected mode calls for them.

Follow [accessibility](../accessibility/overview.md) for reduced motion. Only existing or explicitly requested [legacy kit](../page-build/kit.md) builds use [page motion](page-motion.md), [page moments](page-moments.md) and [scenes](scenes.md).
