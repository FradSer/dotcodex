# Motion

This domain owns every moving thing: the decision to animate, the easing and duration, the scroll behaviour, the scenes, and the performance of the frame. Visual polish that is not motion, such as surfaces, icons and radii, belongs to [ui](../ui/overview.md).

The requirement that motion respects `prefers-reduced-motion` is [accessibility](../accessibility/overview.md)'s. Where a build mode supplies its own motion values, that mode governs its own work: a page built from a brief follows [page build](../page-build/overview.md), and a product interface follows this file.

## Decide before you animate

Four questions, in this order:

1. **How often will someone see it?** Once per visit, such as a hero load or a section reveal, may take its time. Many times per visit, such as a hover, menu or accordion, is fast and small. Hundreds of times, such as typing or a keyboard action, gets no animation.
2. **What is it for?** It shows where something came from, confirms an action, keeps a change from being jarring, explains how the product works, or is the signature moment. "It looks nice" holds only for the signature moment.
3. **Which easing?** Entering or leaving, `ease-out`; moving between two places, `ease-in-out`; colour and opacity on hover, `ease`; constant travel such as a marquee or progress bar, `linear`. Never `ease-in`, which makes the first frames barely move and reads as slow.
4. **How long?** Press feedback `100–160ms`; hover `150–200ms`; menus and popovers `150–250ms`; dialogs and drawers `250–450ms`; section and hero reveals `500–900ms`. Leaving takes about 70% of the matching entrance.

A move that changes the colour or the layout of whole screens, such as colour by chapter or a pinned story, is part of the composition rather than a layer added at the end.

## The budget of a page built from a brief

A page that does not move reads as a mock-up. The inspector counts the elements that really move while the page loads and is scrolled, and fails a page under eight. The layer has five parts:

1. **Two or three scroll scenes**, the big scroll-driven moments, dealt from the direction when the library has them. [Scenes](scenes.md) says how to fill and fit one.
2. **One signature moment**, the thing a visitor would describe an hour later. It is the only move allowed to be loud.
3. **Section entrances choreographed per section**: the parts arrive in reading order, staggered and once. The manner follows the content rather than one preset stamped everywhere.
4. **Feedback under the hand**: press, hover and focus on every control.
5. **One moving picture**: a clip as a muted loop with a poster frame, a slow drift on a photograph, or a scroll-linked move on the hero picture.

Uniform motion says nobody decided anything. Choreographed motion with one protected moment says somebody did. The same fade-and-slide-up on every block is the most cited motion tell of generated pages.

## Interactive state changes are transitions

Drive interactive state changes with CSS transitions or a motion library's springs, which retarget when the user reverses mid-flight. Keyframes run a fixed timeline and cannot reverse, so reserve them for sequences that run once.

A pressed button scales to `0.96` over `150ms` with `ease-out`, and a disabled one never scales. Give the button an opt-out where the motion would distract, through the component's existing variant API or a `static` prop. See [recipes for CSS, Tailwind and Motion](animations.md#scale-on-press).

## High-frequency interactions get no animation

Keystrokes, row hovers and tab switches get instant feedback, or a transition of `150ms` or less on `opacity` or `background-color`. Reserve expressive motion for infrequent moments such as a view's first load, a success state or an empty state.

Every animated state change also leaves a static cue in the form of a colour, icon or label. Motion is never the only feedback channel.

## Stagger infrequent entrances

Where sequence communicates hierarchy in a staged entrance, split the content into semantic chunks such as title, description and actions. Stagger them `100ms` apart, each entering with opacity, `4px` of blur and `12px` of `translateY` over `300ms` with `ease-out`. Never stagger routine interactions. See [enter-exit.md](enter-exit.md).

## Exits are shorter and smaller than enters

Exit with opacity, `4px` of blur and a fixed `-12px` `translateY` over `150ms` with `ease-out`, never the full container height. Slide fully out only where the destination carries meaning, such as a drawer closing. Remove the element instantly where motion adds no information. See [enter-exit.md](enter-exit.md#exit-animations).

## Do not animate the first render

Set `initial={false}` on an `AnimatePresence` that wraps a state swap, so the default state does not animate in on mount. Never set it around an intentional entrance such as a staggered hero. See [animations.md](animations.md#skip-animation-on-page-load).

## Cross-fade contextual icons with exact values

Where an icon swaps on an infrequent state change, such as play to pause or copy to copied, cross-fade it. Scale runs `0.25` to `1`, opacity `0` to `1` and blur `4px` to `0px`. With a motion library, use `{ type: "spring", duration: 0.3, bounce: 0 }`, and bounce is always `0`. Without one, keep both icons in the DOM and cross-fade over `300ms` with `cubic-bezier(0.2, 0, 0, 1)`.

A tab's icon swap and the actions a row reveals on hover fall under **High-frequency interactions get no animation**. Both recipes are in [icon-transitions.md](icon-transitions.md).

## Suppress transitions on theme switch

Disable every transition for the theme swap, force a style flush and restore transitions after the next frame. Otherwise every colour transition fires at once and the switch smears. See the [recipe](animations.md#suppress-transitions-on-theme-switch).

## Name the properties you animate

Use exact properties, as in `transition-property: scale, opacity`, and never `all`. Animate `transform`, `opacity` and `clip-path`. Animating `width`, `height`, `top`, `left`, `margin` or `padding` forces layout on every frame; `grid-template-rows` for an accordion is the accepted exception because it is short and rare. See [performance.md](performance.md).

Add `will-change` only after you see first-frame stutter, name the property you animate, and remove it afterwards. Limit it to transform properties, `opacity` and `filter`, and never use `all`. See [performance.md](performance.md#use-will-change-sparingly).

Do not drive many children from one changing CSS variable on a parent; set the transform on the element that moves.

## Hover effects only on hover-capable pointers

Put hover-only styling behind `@media (hover: hover)`. On touch, `:hover` latches after a tap and reads as a stuck selected state. Tailwind 4's `hover:` variant already compiles under that query, and Tailwind 3's does not. Where a control draws its own pressed state, set `-webkit-tap-highlight-color: transparent` so the default grey flash does not double it.

## Reduced motion

`prefers-reduced-motion: reduce` means fewer and gentler moves, not none: keep opacity and colour changes and drop travel, scale, parallax and autoplay. Every hidden state lives inside a `no-preference` block, so the reduced page is the finished page. Loops pause when off screen and stop under reduced motion.

A reveal that never fires leaves a blank band in the page. Run the render check after the motion pass and look at every screenshot for content that failed to appear.

## What gives generated motion away

- The same fade-up on every block.
- A dozen staggered entrances in the hero.
- Hover lift or zoom on every card and image.
- Bounce or elastic easing on interface elements.
- Endless loops that mean nothing: pulsing dots, floating shapes, shimmering text, rotating badges.
- Preloaders, entry gates and custom cursors, which cost usability. Scroll stays native.

## References

| Read | When |
| --- | --- |
| [Page motion](page-motion.md) | The full motion system for a page built from a brief: tokens, scroll behaviours, recipes, signature moves and the motion rules. |
| [Scenes](scenes.md) | A scroll scene: what it is, how to put one on a page, fill, fit, check and list it. |
| [Animations](animations.md) | Recipes for CSS, Tailwind and Motion, including press, enter and reduced-motion fallbacks. |
| [Enter and exit](enter-exit.md) | Entrances and exits, including what to remove instantly. |
| [Icon transitions](icon-transitions.md) | Cross-fading an icon between two states. |
| [Performance](performance.md) | Property choice, `will-change` and frame cost. |
| [Performance cheatsheet](performance-cheatsheet.md) | The short frame-cost table. |
| `references/motion/animate/overview.md` | Implementing or refining web motion, with its [recipes](animate/RECIPES.md). |
| `references/motion/animate-expo/overview.md` | React Native and Expo gestures or motion, on the native thread, with its [recipes](animate-expo/RECIPES.md). |
| `references/motion/animation-performance/overview.md` | Diagnosing a janky or dropping animation, and choosing a cheaper property. |
| `references/motion/review-animations/overview.md` | Reviewing specific motion, with its [standards](review-animations/STANDARDS.md). |
| `references/motion/improve-animations/overview.md` | Planning improvements across existing motion, with its [audit](improve-animations/AUDIT.md) and [plan template](improve-animations/PLAN-TEMPLATE.md). Plans stay read-only. |
| `references/motion/find-animation-opportunities/overview.md` | Finding worthwhile new motion, including what should stay instant. Read-only proposals. |
| `references/motion/animation-vocabulary/overview.md` | Describing an animation precisely before implementing it. |

## Reporting

**Severity.** `HIGH` breaks an interaction, as a keyframe toggle that cannot reverse or a hover state stuck on touch does. Two escalation triggers land here and are `HIGH` on sight: motion that ignores `prefers-reduced-motion`, and a state change carried by motion alone. `MEDIUM` is a visible inconsistency in timing, easing or choreography. `LOW` is isolated polish.

**Verification.** Without a browser, read every state the component defines from the code, with its durations and easings. With one, walk each state and replay motion at 10% speed in the browser's Animations panel, and check the reduced-motion rendering. Report every check you could not run as `Not verified`.

**Format.** Group findings under the principle each violates, ordered by severity, one row per root cause listing every location it appears in:

| Severity | Location | Before | After | Why |
| --- | --- | --- | --- | --- |

`Location` is `path/to/file:line`. `Why` names the principle and the user impact. End with `Block` when any `HIGH` remains, `Approve` otherwise. Never `Approve` coverage you did not inspect.
