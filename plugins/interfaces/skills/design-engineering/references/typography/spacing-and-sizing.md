# Spacing and sizing

Units, a starting type scale, the direction's display settings, the heading mapping, line-height for wrapping text and text trimming.

## Units

| Unit | Behavior |
| --- | --- |
| `px` | Fixed |
| `em` | Scales with the current font size |
| `rem` | Scales with the root font size |
| `%` on `font-size` | Relative to the parent's font size, behaves like `em` |

## Type scale

Pick an existing scale or define one. Tailwind's `text-xs` through `text-9xl`, each pairing a size with a line height, is a solid ready-made choice.

A starting point for a product interface, named by role:

```css
:root {
  --text-caption: 0.8125rem;
  --text-body: 1rem;
  --text-heading: 1.125rem;
  --text-title: 1.5rem;
  --text-display: 2.25rem;
}
```

| Role | Size | Line-height | Weight |
| --- | --- | --- | --- |
| Display | `2.25rem` (36px) | `1.1` | `600` |
| Title | `1.5rem` (24px) | `1.2` | `600` |
| Heading | `1.125rem` (18px) | `1.3` | `600` |
| Body | `1rem` (16px) | `1.5` | `400` |
| Caption | `0.8125rem` (13px) | `1.4` | `400` |

Emphasis within a role is one weight step up (`400` → `500`), not a size change.

### Few sizes, far apart

A public page carries two or three sizes with nothing between them, and the best pages pull the size contrast harder than the average. Five sizes is the ceiling. The common failure is nine sizes that all sit near each other (16, 18, 20, 24, 28, 32), which reads as mush.

Where a direction supplies display sizes, take them from the direction. Otherwise the steps below are a workable page scale:

```css
:root {
  --step-small: clamp(0.8125rem, 0.79rem + 0.1vw, 0.875rem);   /* 13–14px  captions, legal */
  --step-body:  clamp(1.0625rem, 1rem + 0.25vw, 1.1875rem);    /* 17–19px  paragraphs */
  --step-lead:  clamp(1.25rem, 1.1rem + 0.7vw, 1.625rem);      /* 20–26px  supporting line, large body */
  --step-head:  clamp(2rem, 1.3rem + 3.2vw, 4rem);             /* 32–64px  section headings */
  --step-display: clamp(3rem, 1rem + 9vw, 9rem);               /* set by the hero's composition */
}
```

- Size the display step from the composition, as a `clamp()` so it scales with the viewport and stays bounded on phones and very wide screens.
- Keep the gap: the display step is at least four times the body step on desktop. Nothing sits between the lead and the heading steps unless the design truly needs a sixth size.
- Resist a "subheading" size for every card and label. If two sizes look almost the same, make them the same.
- Weight is not the lever size is: about half of the studied heroes are set in a regular weight. Bold is one option among several.
- The study's medians for these steps are in [the study](../evidence/study.md).

## Display type

Large type exposes spacing that is invisible at text size. Apply all of these from `40px` up:

```css
.display {
  font-size: var(--step-display);
  line-height: 0.95;              /* 0.85–1.05; tighter for capitals and condensed faces */
  letter-spacing: -0.035em;       /* -0.02 to -0.05em; use the value on the direction sheet */
  font-kerning: normal;
  text-wrap: balance;
  max-width: 14ch;                /* choose the measure so lines break where you want */
  margin: 0;
}
```

- Tracking scales with size. The larger the type, the tighter it needs to be; a value right for `120px` chokes `32px`. Set tracking per step, not once for all headings.
- Leading below `1.0` needs checking. Look for collisions between descenders and the ascenders or accents of the next line. Two-line headlines make this easy to verify by eye.
- All capitals want slightly open tracking (`0` to `+0.03em`) even at display size, and leading around `0.9`.
- Optical alignment: big letters with round or diagonal left edges (O, C, A, T, W) look indented. Pull the headline left by about `0.04–0.06em` (`margin-left: -0.05em`) so it aligns optically with the text beneath it.
- Viewport-wide type: size it in `vw` and verify at `390` and `1440`. Set `white-space: nowrap` and let the container clip rather than wrap.
- Never add a text shadow, an outline stroke or a gradient fill to display type.
- A headline that passes the two-line rule can still break badly: one orphan word on the second line, or a break that splits a phrase ("Stools for small / kitchens"). Author the break.

## Text settings

```css
body { font-size: var(--step-body); line-height: 1.5; font-kerning: normal; text-rendering: optimizeLegibility; }
p { max-width: 62ch; text-wrap: pretty; margin: 0; }
p + p { margin-top: 0.9em; }
.lead { font-size: var(--step-lead); line-height: 1.35; max-width: 40ch; }
small, .caption { font-size: var(--step-small); line-height: 1.45; }
```

- Measure: 45–75 characters. Wider than that and the eye loses the next line.
- Leading: `1.45–1.6` for body, tighter (`1.3–1.4`) for the larger lead size, looser for long reading.
- Secondary text is the same face in a softer ink, not a lighter weight and not smaller than `13px`.
- Do not centre paragraphs longer than three lines. Do not justify.
- Light text on a dark ground looks heavier: drop one weight step or add `0.01em` tracking, and raise leading slightly.
- Body text set in a face drawn for large sizes only reads as unfinished at paragraph length.

## Heading hierarchy

```css
h1 { font-size: var(--text-display); }
h2 { font-size: var(--text-title); }
h3 { font-size: var(--text-heading); }
```

In Tailwind, centralize the per-level classes in a component or `@layer base` rather than repeating them inline.

## One family or two

About a third of the studied sites use a single family for everything, and it is the safest way to look coherent. When the design has two faces:

- Give each a job and never swap them: one sets headlines, the other sets everything else.
- Do not introduce a third face for labels, numbers or quotes.
- Do not mix two faces inside one headline.
- Italic is for titles of works and real emphasis inside paragraphs, never as decoration.

## Loading the faces

Where a design supplies a font link, use it exactly rather than substituting a face you prefer. Request only the weights the design uses, and always give a fallback stack of the same broad kind (sans for sans, serif for serif). Categories, formats and fallback stacks are in [choosing-fonts.md](choosing-fonts.md).

When a rendered check is available, confirm the families that actually rendered. A face that did not load shows a fallback in every screenshot, and nothing judged from those screenshots is real.

## Line-height for wrapping text

```css
/* Bad: card description at heading leading */
.card-description { line-height: 1.1; }

/* Good: it wraps to 3 lines, so it reads as body text */
.card-description { line-height: 1.4; }
```

## Type details that read as set

- Curly quotes and apostrophes, real dashes, a real ellipsis. The substitutions are in [wrapping-and-punctuation.md](wrapping-and-punctuation.md#smart-punctuation).
- `font-variant-numeric: tabular-nums` for prices, tables and dates in columns. `oldstyle-nums` suits serif body text.
- `text-underline-offset: 0.18em` and `text-decoration-thickness: 0.07em` on links, so underlines clear the descenders.
- `hyphens: none` on headings. `overflow-wrap: anywhere` only on long URLs or emails.
- A heading belongs to the text after it: space above a heading is at least twice the space below.
- Where the design owns selection and focus colour, set `::selection` and a visible `:focus-visible` outline in the accent, so even the browser's own states belong to the design. The focus requirement is [accessibility](../accessibility/overview.md)'s.
- Do not change weight on hover; the line reflows.

## Mistakes a render cannot catch

- A confident hero followed by section headings almost as large. Keep one size dominant per screen.
- Display type so tight that letters touch, or so loose that it falls apart.
- Everything bold. If every line is emphasised, none is.
- A page of near-identical sizes, or of sizes that almost match, that no measurement will flag as wrong.

## Text trimming with text-box

`text-box` takes which edges to trim (`trim-both`, `trim-start`, `trim-end`) and where:

| Keyword | Trims at |
| --- | --- |
| `cap` | The cap height (top) |
| `alphabetic` | The baseline (bottom) |
| `text` | The font's own text edge, keeping room for descenders |

```css
/* trim top and bottom */
.badge {
  text-box: trim-both cap alphabetic;
}

/* trim only the top */
.heading {
  text-box: trim-start cap;
}

/* trim only the bottom */
.label {
  text-box: trim-end alphabetic;
}
```

Supported in Chromium 133+ and Safari 18.2+, not yet Firefox. Unsupported browsers keep the default leading.
