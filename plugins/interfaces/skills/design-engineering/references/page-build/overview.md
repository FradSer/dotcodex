# Page build

This mode builds or redesigns a public-facing page: a landing page, a marketing or product site, a portfolio, an event or restaurant page, a one-pager. It owns the run, the house rules, the laws of the craft and the self-critique. It is the only mode whose house rules apply to a whole page; a review, an explanation, a variant or a component change keeps its own mode's contract.

`<skill>` below is the installed `design-engineering` folder. Run every command from the project root, so the working files land in `.design-engineering/` there. The scripts need Node 22+ and an installed Chrome, Edge or Chromium, and they install nothing.

## Page or app screen

Decide first which of two kinds of work this is.

- **A page** is read and scrolled. It follows the run below.
- **An app screen** is worked in: a dashboard, an admin or analytics view, settings, billing, an inbox or a queue. It follows [app screens](../app-screens/overview.md) instead, which has its own run, its own draw (`draw.mjs --app`), its own house rules and `inspect.mjs --app`. Read that file whole before starting one; the run below does not apply.

A product site that shows its app is a page. The interface fragments on it follow the app-screen rules for their insides: deal the product's app style once with `--app --keep palette,type`, then build each fragment as a real piece of that app with real data that adds up. A fragment that looks like a working product is the strongest picture a software page has.

## The run

Do these in order. Steps 1 to 5 take a few minutes and decide whether the page is any good.

### 1. Read the brief and the project

Find out what is real: the subject, the audience, the one thing the page must get someone to do, the stack, any existing brand, and above all **what imagery truly exists**. Do not plan around pictures you do not have. If the request is vague, decide and state your reading in one line instead of asking. Ask only when a missing fact blocks the work.

Then **inventory the subject**: eight to twelve things that belong to this client and to no competitor. Its name and what it means, its address and what that street looks like, the numbers in the brief, the constraint it lives with, its materials, its rituals, the printed things of its world. This list is where the idea comes from in step 4, and it is the picture search in step 6.

### 2. Write the argument

List the page as claims with their proof, one line per section, as [page copy](../writing/page-copy.md) §1 shows. The claims decide which sections exist and in what order. Delete any section that has no claim. This is how the stock sequence of hero, logos, three features, testimonial, pricing and call to action is avoided.

### 3. Draw the direction

```bash
node <skill>/scripts/draw.mjs --sector <sector> --brief "<one line about the subject>" \
  --sections <roles in the order of your argument> [--tone <tone>] [--have <assets>] [--keep palette,type] \
  --options 3
```

This deals three directions and prints a short summary of each. Hold each against the inventory: which way of composing can carry something only this client has? Choose that one and write one line on why. Then deal the full sheet:

```bash
node <skill>/scripts/draw.mjs <the same arguments, without --options> --direction <chosen id>
```

- `--sector`: from `--list sectors`. `--sections`: roles from `--list roles`. The hero is implied.
- `--tone`: only when the brief clearly asks for one.
- `--have`: assets that really exist, such as `photography`, `product-photo`, `product-ui`, `illustration`, `video`. Leave it out when there are none; the draw then avoids compositions that depend on them.
- `--keep palette,type`: when the brand already fixes colours or typefaces.

**Adopt the dealt direction.** Do not blend it with the layout you would have made anyway. Redraw one slot (`--redraw hero | type | palette | photos | scenes | section:<role> | direction`) only for a reason you can state, and record every redraw. When a dealt section cannot hold the real content, take its alternative with `--alternatives <role>` and `--redraw section:<role>=<id>` rather than bending the content. Check the palette against the subject: keep the dealt proportions, take the colours from the subject when it has unmistakable colours of its own, and say so. Reprint any time with `--show`.

### 4. Find the idea

The direction is a way of composing. The idea is what makes the page belong to this subject and no other. Fill both blanks from the subject before building:

> On this page, **[something that belongs to the subject]** becomes **[the device the direction calls for]**.

Look at its output, its object or shape, its name, its place, its ritual, its artefact, or its opposite. **The competitor test:** put the nearest real competitor in the sentence. If it still works, the idea belongs to the category and not this client. "Clean and modern" is not an idea.

**Give the page one live thing**: something the visitor can do, or something different for each visit, made from the idea. It uses the subject's real content, works on a phone with a thumb, has a plain fallback without script, never blocks reading, and is one thing rather than a playground.

### 5. Write the words

Write the whole page as a copy deck in plain text before markup, following [page copy](../writing/page-copy.md). Every headline fits in two lines or fewer at every width; about 32 characters is safe at a confident size. The first screen answers the visitor's first question in large type, its supporting sentence sits directly under the headline, and one primary action is named for what it does. Every section the brief asks for delivers its information completely. Sample details are expected where the brief leaves gaps; proof is never invented. List the samples in the report for the client to confirm.

### 6. Build it, still

Build with motion switched off in your head. A page that needs animation to look finished is not finished.

1. **Tokens.** Colour and type roles from the sheet as CSS custom properties. Everything downstream references tokens only. `assets/base.css` is a neutral foundation with no look of its own.
2. **The hero**, exactly as its blueprint describes it, at desktop and at phone width. Get the big thing big and the small things small before anything else exists.
3. **Each section from its blueprint**, with this project's content. Keep the geometry, change the subject, and give neighbouring sections different compositions. Carry the idea into every section, pricing, FAQ and footer included.
4. **Imagery**, in this order of preference: the project's own; generated, if an image tool is available; real pictures of the subject's world from the open collections, found with `node <skill>/scripts/assets.mjs "<query>"`; drawn in code from the subject; the photographs dealt on the sheet; type and colour alone. [Imagery](../imagery/overview.md) covers searching, licences, credits, crops, treatments and video.
5. **The live thing** from step 4, built into the section where it proves the claim.
6. **The scroll scenes**, when the sheet deals them, each with the section it carries. [Scenes](../motion/scenes.md) says how to put one on a page, fill it, fit it and check it.
7. **Fullness.** Look at each desktop screen as a poster: one dominant thing and the content it carries. A screen that is mostly empty ground is an underbuilt section, not a rest.
8. **The frame.** One pair of equal outer margins at every width, every section using the width the page has set up. [Page composition](../layout/page-composition.md) holds the frame, section and phone rules.
9. **States and semantics.** Real links and buttons, visible focus, alt text and a phone layout that is its own composition.

### 7. Gate

```bash
node <skill>/scripts/lint.mjs <source files or folder>
node <skill>/scripts/inspect.mjs <url or path/to/index.html>
node <skill>/scripts/scenes.mjs <url or path/to/index.html>     # when the page has scroll scenes
```

`lint.mjs` scans source for banned patterns and stock phrases. `inspect.mjs` opens the page in a real browser at 1440, 768 and 390 pixels, measures it and saves screenshots to `.design-engineering/inspect/`. Fix every `FAIL`. Treat each `WARN` as wrong unless you can defend it to a designer in one sentence. Re-run until there are no `FAIL`s, and do not hide anything from the meter.

### 8. Look

Passing the gate means nothing banned was measured. It does not mean the page is good. Open the screenshots the inspector lists and critique them with [Critique](critique.md): its passes, its score and its caps. Write the critique in its format, fix the top three problems, run the inspector again and look again. Three rounds at most. Judge only the pictures.

### 9. Move

The motion layer is required and it is more than one fade. [Motion](../motion/overview.md) owns the principles; [page motion](../motion/page-motion.md) has the tokens and tested recipes. Build the signature moment named on the sheet, an entrance for the parts of every section, feedback on every control, and one moving picture, then run the inspector once more and check every screenshot for content that failed to appear.

### 10. Report

Do not report until all of these hold:

- `inspect.mjs` shows **0 FAIL** at 1440, 768 and 390 on the final version.
- You opened every screenshot it listed after the last change, not only the first screen.
- With scroll scenes, `scenes.mjs` ran on the final page with no problems and you read every sheet.
- A stranger reading the first screen for five seconds can say what this is and what to do.
- Every section has a heading, the margins match on both sides, and no stretch of the page is empty.
- The critique of your last round is written down in the shape [Critique](critique.md) §4 gives.

Tell the user, briefly: the direction dealt and any redraws with reasons; the idea sentence and the live thing; the final scores and what still falls short; every found picture and clip with its title, creator, licence and source, and where its credit sits on the page; which drawings stand in for photography; and any sample content that must be swapped before launch. Do not claim a check you did not run.

## House rules

These **house rules** hold on every page built in this mode, whatever the direction, and `inspect.mjs` measures them. They do not govern a product interface, a component change or a review; those keep the guidance of the domain that owns the surface.

| Rule | Instead |
| --- | --- |
| **Headlines: two lines or fewer, at every width.** Every `h1`–`h6`, and the main line of the first screen whatever its tag. | Cut words. Then widen the measure. Size last. |
| **A clear title on the first screen**, in the page's one `h1`, and a heading on every section. | Say what this is: the name with what it does, the product with what it is for, the event with its date and place. |
| **Equal outer margins; no section huddled on one side** with the other half of the screen empty. | Close every void with something on its far side: the section's picture, a second column, a list, a figure. |
| **No blank stretches** taller than about half a screen. | The normal section gap. A deliberate rest is a placed picture or a field of colour, once per page. |
| **Statements are paragraphs.** An intro sentence or a quotation set large is marked up as `<p>` or `<blockquote>`, stays at statement size and runs to about 25 words. | Larger than that it is a headline, and the two-line rule applies. |
| **No eyebrows.** No small label above a heading, no pill badge above the headline, no "New ·" chip. | Put the information in the heading or the first sentence, or drop it. |
| **No monospace** outside real code blocks. | The text face. Tabular figures where numbers align. |
| **No index numbering.** No 01 / 02 / 03, no (001), no "Step 2". | Order shown by position, size or words. A real `<ol>` if order matters. |
| **No thin rules.** No hairline dividers, no 1px outlined boxes, no grid lines, crosshairs or crop marks. | Space. A step in background tone. A change of scale. A filled shape. |
| **No gradients.** Not as backgrounds, not on buttons, not in text. | Flat colour, or a real photograph. A neutral scrim under text on a photo is the one exception. |
| **No shadows on things at rest.** No glows. | A tone step between surfaces. Shadows only on what truly floats: a menu, a dialog. |
| **No assistant palette.** No yellow-cream ground with terracotta or rust; no violet or indigo. | The dealt palette. |
| **No tiny uppercase letter-spaced labels.** | Sentence case at a readable size. |
| **No icon-topped feature cards, no rows of identical cards.** | The dealt section blueprint. |
| **No glass.** No backdrop blur panels, no floating pill navigation. | A plain bar: wordmark, a few links, one action. |
| **No emoji, no gradient blobs, no decorative shapes, no fake dashboards of grey bars.** | A real picture, a real interface fragment, or nothing. |
| **No styled accent word** in a headline (italic, serif, coloured, underlined). | One face, one colour. The words carry the emphasis. |
| **Two typefaces at most,** usually one. | The dealt type system. |

Three places keep their own conventions and are left alone by the inspector: real code in `<pre>`/`<code>`, real tables and form fields, and a real interface fragment whose root carries the attribute `data-ui`.

Why these, honestly. Some are what the study measured: among the studied sites, those the panel scored 7.5 or higher used icon feature cards 1% of the time against 28% for sites under 6.5, pill badges 14% against 34%, gradients 22% against 52%. Others are the owner's taste and go against current gallery fashion: monospace labels, index numbers and hairline grids are actually more common on award sites than on weak ones, which is exactly why generators imitate them and why they now read as costume. They are banned here without exception. [The registry of tells](tells.md) keeps the dated record.

Removing ornament leaves space. Never fill it with another ornament. Fill it with scale, with the full content, with a picture made for this subject, or with a field of flat colour. Leave it empty on purpose once per page at most.

## Laws of the craft

Short form. Numbers are from [the study](../evidence/study.md) unless marked as house style.

**Type**
- Two or three sizes do the visible work: one very large, one small, nothing in between. The median headline-to-body ratio on the studied sites is 4.3, and the largest type on the top sites is 8.4vw against 5.0vw on the weak ones.
- Display type: tracking `-0.02` to `-0.05em`, leading `0.85–1.05`. Text: `16–20px`, leading `1.45–1.6`, 45–75 characters per line.
- Five sizes on a page is the ceiling. One family is normal; two is the limit.
- Left-aligned by default. Centre at most one moment.

**Space**
- One grid, one pair of tight margins (`16–32px`), used everywhere; large things run to the edges. Text blocks share two or three left edges on the whole page.
- Asymmetry inside the grid, never in the frame: the two outer margins are equal, and an off-centre heading is answered by something at the far side.
- The gap between sections is clearly larger than any gap inside one: `120–240px` on desktop.

**Colour**
- One ground, one ink, one accent. The accent appears on the action and perhaps one other thing.
- Running text in the full ink; surfaces separated by a small step in tone, never by a line or a shadow.
- A section may change the whole field colour. Nothing fades into anything.

**Imagery**
- One dominant image beats six small ones. At least four real pictures on the page, usually six to twelve, and one moving picture wherever an honest clip exists.
- Same crop ratios, same treatment, square corners unless the direction says otherwise.
- No image is better than a placeholder, an icon, an abstract shape or a fake dashboard of grey bars. A picture drawn for this subject is better than either; a real picture of its world, found and credited, is better still.
- Every found picture is downloaded into the project, credited on the page and listed in the report, and none is presented as the client's own.
- Nothing lies on top of a headline or a statement.

**Components**
- Buttons: flat, one fill colour, either square-cornered or fully round, decided once. Most strong heroes have no button at all, or one.
- Navigation: wordmark, three to five plain links, one action, no bar chrome.
- The footer is a designed close, not a sitemap.

## Special cases

**An existing brand or design system.** Pass `--keep palette,type`, map the brand's colours and faces onto the roles, and take only composition from the draw. The house rules still apply; if the brand itself requires a banned device, keep the brand asset, say so in the report, and pass `--allow <rule>` to the inspector for that rule only.

**Redesign, restyle or review of an existing page.**

1. **Record the before.** Run the project and inspect it into its own folder (`inspect.mjs <url> --out .design-engineering/before`, with `--app` for an app screen) and lint its source. Read the code: the framework, the styling method, the components, and what must survive.
2. **A review stops here.** Critique the before screenshots with [Critique](critique.md), list the findings with the inspector's measurements, and name the three changes that would move the page most.
3. **Keep the stack, the content and what works.** No framework or styling-library migration. A restyle keeps the layout and takes type, colour and components from a dealt direction; a redesign deals a full direction and rebuilds the sections inside the existing components.
4. **Order of work, biggest effect for least risk:** type, colour, the frame, states, then the stock components replaced by the dealt blueprints.
5. **Prove it.** Inspect again into `.design-engineering/after`, compare before and after at every width, click through every link, form and menu that worked before, and report the measurements side by side.

**A component or a single section.** Skip the draw unless there is no direction to follow. Match the surrounding design, apply the house rules and the laws where they fit the page, and still inspect the result.

**No checkout or form backend.** The primary button goes to the real destination the brief names. Otherwise it opens an email with a written subject and body, or points at `#checkout` with a note that it must be wired before launch. Never fake a payment form.

**No Chrome or Node 22.** Run `lint.mjs`, take screenshots with whatever browser tool is available, and critique those. Say in the report that the inspector could not run.

**No network.** If `assets.mjs` reaches no source, draw the pictures and say in the report that the open collections could not be searched.

## Files

| File | Read it when |
| --- | --- |
| [Critique](critique.md) | Step 8: how to look, how to score, what to fix first. |
| [The registry of tells](tells.md) | The dated record of generated-page tells and what replaces each. |
| [Page motion](../motion/page-motion.md) | Step 9. |
| [Scenes](../motion/scenes.md) | Step 6, when the sheet deals scroll scenes. |
| [Imagery](../imagery/overview.md) | Step 6: choosing, finding, crediting, cropping and treating pictures. |
| [Page copy](../writing/page-copy.md) | Steps 2 and 5, including the two-line arithmetic. |
| [Page composition](../layout/page-composition.md) | Grid, margins, rhythm, section variety, navigation, footer, the phone composition. |
| [App screens](../app-screens/overview.md) | Any dashboard, admin, settings or other app screen. |
| [The study](../evidence/study.md) | The method, the numbers, and what the best and worst sites do. Cite it, do not guess. |
| `scripts/draw.mjs` | Deals and reprints the direction; `--app` deals an app style instead. |
| `scripts/assets.mjs` | Searching open collections for real pictures of the subject's world; `--get` downloads with the credit, `--credits` prints them. |
| `scripts/lint.mjs` · `scripts/inspect.mjs` | The gate. |
| `scripts/scenes.mjs` | The gate for scroll scenes. |
| `assets/base.css` · `assets/base.js` | An optional neutral foundation to build on. |
| `assets/scenes/` | The scroll scene stage and the scene files. |
| `assets/app.css` · `assets/charts.js` | For app screens: a neutral shell, panels, tables, controls and small SVG charts. |
| `library/` | The data the draw reads. Do not read it whole; use the script. |
| `evals/evals.json` | The upstream evaluation cases kept with the tooling. |
