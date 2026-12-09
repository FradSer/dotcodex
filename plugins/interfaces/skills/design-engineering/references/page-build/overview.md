# Page build

This mode builds or redesigns a public page from a brief: a company, product, shop, place, SaaS, portfolio, event page or one-pager. It owns the run, the nine house rules, the checks and the finish gate. Its house rules govern only this mode: a product interface, a component change or a review keeps the guidance of the domain that owns the surface. `<skill>` in the commands below is the installed `design-engineering` folder; the conventions, the special cases and the files are at the end.

## House rules

These nine **house rules** win over everything else in this mode.

1. **No caption or description under any image, render or visual.** Licence credits go in one footer line.
2. **Every visual renders, never an empty ground,** at 1440, 1024, 768 and 390.
3. **One section per screen:** the hero alone on the first screen, every section exactly one or two screens tall at 1440x900, no second section heading peeking in. The one exception is a live `photo-chapters` section, three or four screens, set by the moment.
4. **Equal left and right content edges.**
5. **Hover micro-animations:** a linked card lifts 2px, a photo zooms 1.02-1.03 inside its frame, buttons step on hover and press on click, underlines draw, card loops cycle in 2.5-4 s, repeat and restart on hover. The motion layer does it; never strip or override it. No tilt, carousels or timed tabs. Every hero enters once on load (`data-enter`), and every page carries one dealt moment, two on a long page (the gate holds both).
6. **More and better real photographs where they fit;** nicer backgrounds; better heroes, layouts and fonts.
7. **Real full-colour icons** (a known product's real icon, never a drawn one); small diagram visuals in cards (a hub with branches; one input, a main processor, three parallel lanes; pulses running along the lines).
8. **The big award-site scenes and creative moments are part of the skill:** every page deals its moments (photo- and type-led off tech), but shader effects and scenes only where the trade has a technical subject (tech, AI, developer tools, gaming, fintech, hardware), never on a local cafe, bakery, guesthouse or shop: those get photographs.
9. **Addresses:** street and district only (no street given: the district), no house number, postcode or coordinates; no register or VAT numbers; no phone in a real format; contacts on `.example`.

## 1. The kind of business decides everything

Write the kind on the plan's first line and declare it on the page: the page type on `<html data-type>` and `<meta name="page-type">` (the same value), and `<meta name="site-kind">`; a place adds `<meta name="page-kind" content="place">`. The dealers take the last column (`start.mjs --page`, `moments.mjs --page`), the hero dealer the page type; `consistency.mjs` reads the metas.

| Brief | page type | site-kind | kind |
|---|---|---|---|
| App, SaaS, AI, developer tool, fintech or banking app, a studio selling its own software | software | software | software |
| A game, a studio launching its game | software | gaming | gaming |
| Hardware or a tech device (a drone, a robot arm, a keyboard) | product | tech | tech |
| Any other physical product or brand (a chair, a bike, coffee beans sold online) | product | other | product |
| People are hired: clinic, law firm, agency, creative studio, trade | service | other | service |
| People come to it: cafe, bar, bakery, restaurant, guesthouse, small hotel, shop, florist, bike shop, gym, local studio | place | other | place |

A maker that also opens its door or teaches (a ceramics studio, a bakery with a web shop) is a **place**; its web shop becomes the goods section. It is a product only when nothing happens at the door.

"Tech" below means site-kind software, gaming or tech; "other" is everything else. Effects, scenes, loops, counts, CSS grounds, dark pages and dark heroes are tech only. An other page is photographs, flat colour, type, real icons, the hero's entrance, its dealt moment (photo- or type-led, [page moments](../motion/page-moments.md)) and the hover layer.

## 2. The page plan by kind

The full plans, deal lists and section order are in [sections](sections.md), and the recipe of every section id in [sections library](sections-library.md). In short:

- **Place** (a cafe, bakery, guesthouse, shop). Photographs lead: 12 to 20 on the full page, 8 to 12 compact, under 8 frames the short page. The hero is a photograph whenever a frame fits, the visit block sits on screen two, then the offer, the place, orders or booking. Variety comes without effects: the offer and the place deal different compositions, one type moment, one main action a screen, flat grounds, square photographs, one button style.
- **Product and service** (site-kind other). Photographs lead: the product, the people, the rooms, the work, two or more a screen on a product page. Real icons for the tools a studio uses, one still diagram at most, flat grounds and one brand band. A physical product with no photographs is shown in photographs: stand-ins of the same kind of thing, each listed in the report; a render only when the brief asks for 3D.
- **Every product page.** The product big where it stands whole, never mid-size in a grey rounded panel on a grey ground; a different picture each section, never one view twice; every headline promise pictured; the swatch changes the picture; no fact twice.
- **Tech** (software, gaming, hardware). The client's own subject leads at true size. Software shows its own UI as live HTML in one `app-frame`, never a generic dashboard or only fragments on panels. Hardware uses its photographs, else stand-ins of its kind. A game puts its name in the h1, a launch line, and its world as full-bleed key art. By deal: one effect and one or two moments in their own sections, four live WebGL contexts at most, no card that moves with the scroll, 60 to 80 words a screen outside UI mocks.
- **One object never carries the page.** The product or hero object whole leads the hero and two more sections at most; another kind of visual the brief supports carries the rest.
- **The client's own assets get slots.** A trailer, key art, screenshots, CAD renders or a motion video the brief names each get a frame that reads finished now, named in a comment for the client's file, never empty.

## 3. What serves which page

Open the reference of every asset family the page uses first. A dash means never.

| Need | Asset | Software, gaming | Hardware | Product, service | Place | Reference |
|---|---|---|---|---|---|---|
| Heights, edges, heroes, type | `system.css`, `assets/layout` | dealt hero | dealt hero | dealt hero | place hero | [page composition](../layout/page-composition.md) |
| Sections and recipes | `starter.html` | its plan | product plan | its plan | place plan | [sections](sections.md), [sections library](sections-library.md) |
| Tokens, grid, buttons, nav, footer, colour | `system.css`, `system.js` | yes | yes | yes | place tokens | [system](system.md) |
| Forms, keyboard, head and share tags | `starter.html`, `system.css`, `system.js` | yes | yes | yes | yes | [system](system.md) |
| Copy, contacts, credits | `scripts/copy-lint.mjs` | yes | yes | yes | yes | [page copy](../writing/page-copy.md), [page copy voice](../writing/page-copy-voice.md) |
| Hero entrance, hover, press, focus, nav, tabs | `assets/motion` | yes | yes | yes | yes | [page motion](../motion/page-motion.md) |
| Card loops, a count | `assets/motion`, `assets/ui` | yes | yes | - | - | [page motion](../motion/page-motion.md), [page cards](../ui/page-cards.md) |
| Photographs | `scripts/photos.mjs` | people, customers; a game's art, else stand-ins of its setting | lead | lead | lead, 12-20 | [imagery](../imagery/overview.md) |
| Real tool, app and file icons | `scripts/icons.mjs` | yes | yes | tools really used | - | [page icons](../ui/page-icons.md) |
| Feature cards, UI fragments | `assets/ui` | lead (gaming: none) | its app | an app the client runs | - | [page cards](../ui/page-cards.md) |
| Diagram cards (hub, lanes, pulses) | `assets/diagrams` | 0-2, pulsing | 0-2, pulsing | 0-1, still | - | [diagrams](../imagery/diagrams.md) |
| CSS grounds | `assets/backgrounds` | 0-2 dealt | 0-2 dealt | flat tokens | flat tokens | [backgrounds](../imagery/backgrounds.md) |
| Shader grounds | `assets/effects` | the one effect | the one effect | - | - | [effects usage](../imagery/effects-usage.md) |
| Creative parts (`fx-*`) | `assets/components` | yes | yes | `fx-photo` plain, `fx-map` still | `fx-map` still | [effects creative](../imagery/effects-creative.md) |
| Objects and prints | `assets/objects` | one, as the effect; a render when the brief asks for 3D | its render when the brief asks for 3D | its render when the brief asks for 3D | - | [effects objects](../imagery/effects-objects.md) |
| Award-site moments | `assets/moments` | 1-2 | 1-2 | 1-2 (photo, type) | 1-2 (photo, type) | [page moments](../motion/page-moments.md) |
| Big scenes | `assets/scenes` | 0-1 | 0-1 | - | - | [scenes](../motion/scenes.md) |
| Speed and weight | `scripts/perf.mjs` | yes | yes | yes | yes | [perf](perf.md) |

Read [page copy](../writing/page-copy.md), [page copy voice](../writing/page-copy-voice.md), [system](system.md), [page composition](../layout/page-composition.md) and [sections](sections.md) in full before the first page.

## 4. The run

0. **The stack.** An empty folder builds a static page: copy `<skill>/assets` into `assets` and start from `assets/starter.html`. An existing project builds in its own stack, its components taking the starter's markup and classes, with the kit copied into its public folder (`public/assets`) and loaded from there as plain files. A brief that asks for Next.js builds a static export (`output: 'export'`), checked on its built page (`--root out`).

1. **Read the brief.** Write down the kind (section 1), what is sold, who buys it, the one main action (the transaction: Book a room, Order a cake, Start a free trial; a place with neither: Get directions) and the real material: logo, screens, photographs, prices, address, hours. Then arm the finish gate, before any page exists:

   ```bash
   node <skill>/scripts/gate.mjs --start index.html --kind <kind> --category "<what is sold>" --primary "<main action>"
   ```

   A framework build names its dev server's URL (`--start http://localhost:5173/`) or its built page (`--start dist/index.html --root dist`; a Next.js export: `out`) in place of `index.html`, and rebuilds before every gate run.

2. **Write all the copy first,** with the copy layer ([page copy voice](../writing/page-copy-voice.md): the fact sheet, the voice card on the plan, the page's shape, the device budget; a register from [page copy registers](../writing/page-copy-registers.md), the moves of [page copy moves](../writing/page-copy-moves.md)) within the rules of [page copy](../writing/page-copy.md): the h1 names the category and the buyer or the place (a game: its name and genre), one hard fact on the first screen, a noun in every heading, buttons as a verb and an object. Nothing is invented but a coined brand name (searched first, the result kept in `names.json` beside the page) and, on a place, plausible hours and prices, each marked `data-assumed`. A draft kept in a `.md` file lints the same way as the page (the voice card and part labels are skipped).

3. **Plan the page as screens.** Line 1: the kind. Line 2: the deal (step 4), with one sentence on why the palette fits the trade. Then one line per section: its id, its one idea, its picture and its kind (object, use, parts, world, slot, diagram, type; three object lines at most), its screens (1 or 2, from its content height, [page composition](../layout/page-composition.md) section 2), which section holds a moment and why it moves (on tech also the effect or the scene). Pick the photographs now ([imagery](../imagery/overview.md)); their count, stand-ins included, sets a place's length (section 2). Then read [page cards](../ui/page-cards.md) and the recipe of every id you use in [sections library](sections-library.md).

4. **Deal, never choose by taste.** Each command keeps a history, so pages differ:

   ```bash
   node <skill>/assets/layout/deal.mjs --type <page type> --has <photo,ui,film,object,setting> --history .design-engineering/layout-history.json   # the hero; a game adds --kind gaming, hardware --kind tech
   node <skill>/scripts/start.mjs deal --page <kind> --trade <trade> --history .design-engineering/history.json    # three palettes made for the trade, three pairings: take the first; add --axis after a word or editorial hero
   node <skill>/scripts/start.mjs css --page <kind> --palette <id> --type <id> --radius soft --history .design-engineering/history.json
   node <skill>/scripts/start.mjs brand --page place --bg "#.." --ink "#.." --accent "#.." [--surface "#.."] [--muted "#.."] --type <id> --radius soft   # the client's own colours (a logo, a painted shopfront), in place of css
   node <skill>/scripts/moments.mjs pick --page <kind> --count 1|2 --fits section,statement --photo --history .design-engineering/history.json   # every kind
   node -e "for(const l of process.argv.slice(1)){const o=l.split('|');console.log(o[Math.floor(Math.random()*o.length)])}" <the kind's lists, below>
   ```

   Run every command from the project folder (the deal arms the gate in the folder it runs in, or joins the build already open one or two folders up). The lists, in order nav, footer, close, rhythm, buttons, mark ([sections](sections.md) sections 2 and 3):

   - software: `"nav-mega|nav-cards|nav-centre" "footer-dark|footer-statement|footer-columns" "close-type|close-word" "dark-band|surface-pairs|space" "solid|pill|tonal|arrow" "wordmark|initial|arc|ring|stack|dots"`
   - gaming: `"nav-mega|nav-centre|nav-cards" "footer-dark|footer-statement" "close-word|close-type" "dark-band|media-band|space" "solid|pill|block" "wordmark|initial|arc|ring|stack|dots"`
   - product and hardware: `"nav-cards|nav-split|nav-mega" "footer-columns|footer-dark" "close-photo|close-type|close-word" "dark-band|brand-band" "arrow|solid|block|pill" "wordmark|initial|arc|ring|stack|dots"`
   - service: `"nav-mega|nav-split|nav-centre" "footer-visit|footer-dark|footer-columns" "close-type|close-photo" "surface-pairs|dark-band|space" "solid|tonal|block|arrow" "wordmark|initial|arc|ring|stack|dots"`
   - place: the whole line in [sections](sections.md) section 4, Place (The deal), read in its order.

   A product or hardware with no photographs deals with `--has photo` for its stand-ins; `--has object` only for a cut-out or a render the brief asks for (always the `product` hero, its widest view across the wrap, no box); a game without art files passes `--has setting` (the `photo` hero, its name over a stand-in of its setting; a game always passes `--has`). A product page is dealt only the product, photo and film heroes. A place's hero is printed, never dealt (`--type place`). A dealt part that needs a photograph the page lacks is dealt again ([sections](sections.md) section 2). Take the first palette and the first pairing printed (the next only when the first clashes with the client's own logo or photographs, or the pairing fails `hero-lines`, said on plan line 2); the client's own colours go through `start.mjs brand` instead ([sections](sections.md) section 4, Look); never violet: deal again. Keep the `:root` block as printed. Radius: `sharp` for fintech and developer tools, `soft` by default, `round` for consumer apps, square on a place. On tech only: the lit ground (`<html data-ground>`: `sand|sky|sage` through the one-liner), the CSS grounds ([backgrounds](../imagery/backgrounds.md)) and the one effect ([effects usage](../imagery/effects-usage.md)). Write every result on plan line 2 and in the comment at the top of `<body>`, and build exactly that (a short page drops what it has no section for: [sections](sections.md) section 4).

5. **Build.** In `starter.html`: set `<html lang data-type data-radius data-buttons data-motion>` (lang: the brief's language), the three metas, the head block (title, description, og, icon, theme-color: [system](system.md), Head) and the nav class; keep the skip link and the `m-enter` head line; copy only the `<section class="hero …" data-enter>` of `assets/layout/hero-<id>.html` (never its nav, other sections, footer or credit line; every word and picture becomes the client's); move the dealt close and footer out of their `<template>`s and delete the rest. Every section is `main > section` with one `.wrap`, its h2 first, `--h: 1` or `2`. Build each to its recipe with the system's classes and tokens; write page CSS only where a reference says page CSS (inside a visual, `--p-h`, `.wall`, `.rail`, `.device`). Paste UI from `assets/ui/<name>/fragment.html` and rewrite every name, number and logo to the client's (kit icons become `data-icon`, [page cards](../ui/page-cards.md)); a diagram card is `data-diagram="<preset>"` with the client's labels; run `node <skill>/scripts/icons.mjs scan index.html --out assets/icons --colour` last, so every icon the page names is a local file. Mount an effect, object, moment or scene exactly as its reference says, never from your own script. A moment's section is copied from `assets/moments/_demo/in-page.html` (place: photo-chapters, word-highlight) or `in-page-service.html` (pinned-chapters, picture-develops film); a moment's own `demo.html` shows it alone and is not a page model. A form is the starter's `booking-form` ([system](system.md), Forms). Credits: the one footer line from `photos.mjs credits`, once the markup uses the photographs (it reads the page). Copy the hero's tile from `shoot.mjs` beside the page as `share.jpg`.

6. **Check and look.** Only the skill's scripts, each running one headless Chrome with WebGL on the CPU, closed by its own PID, one at a time in the foreground with a 10-minute timeout; never in the background, a windowed browser or a browser tool. Each serves the page file itself over http on 127.0.0.1 (never `file://`), so no server is needed; for a built page whose links start at the site root (`/_astro/page.css`), pass `--root` with the build folder (`dist`). `--profile <dir>` is the Chrome profile: a folder of its own in the OS temp folder or in the project's `.design-engineering` folder (`.design-engineering/chrome-check`), never outside the project (no `../`); a relative one that leads out of it is replaced by `.design-engineering/chrome-<script>`. Then:

   ```bash
   node <skill>/scripts/copy-lint.mjs index.html --kind <kind>
   node <skill>/scripts/consistency.mjs index.html --widths 1440,1024,820,768,390 --rhythm-widths 1440,820,768,390 --profile <dir> --page <kind> --category "<what is sold>" --primary "<main action>"
   node <skill>/assets/layout/check.mjs --url index.html --profile <dir> --sizes 1440x900,1024x768,820x1180,768x1024,390x844 --shots shots/layout
   node <skill>/scripts/shoot.mjs --url index.html --w 1440 --out shots/1440.png --profile <dir>
   node <skill>/scripts/perf.mjs index.html --profile <dir>
   ```

   Shoot 1024, 820x1180, 768x1024 and 390 as well. Every `check.mjs` finding fails the page (no `--no-stress`). copy-lint opens no browser and takes under a second. Fix every FAIL (a copy-lint WARN too, or say why it stays) and read the copy aloud ([page copy voice](../writing/page-copy-voice.md) section 6); shoot again and read every screenshot against the checklist (section 5). In the fix rounds run `consistency.mjs --quick --widths 1440,390`. Then the gate, which runs the checker at 1440 and 390 every time, walks the page at 320 for overflow, collide and tap-size, and runs copy-lint, whose FAILs block like the checker's:

   ```bash
   node <skill>/scripts/gate.mjs index.html
   ```

   Fix what it lists and run it again until its last line is `GATE: PASS` or `GATE: OPEN`, three rounds at most (a run whose page and waivers are unchanged is not a round; a `--quick` run never is). Its last line is exactly one of:

   ```
   GATE: PASS
   GATE: FAIL <n> (round <k> of <max>)
   GATE: OPEN <n> (rounds used up)
   GATE: QUICK <n> (not a round; run without --quick to finish)
   GATE: SETUP (...)
   GATE: ERROR (...)
   GATE: OFF (no build active)
   GATE: DONE (<the user's words>)      after --done
   ```

   - `GATE: PASS`: finish.
   - `GATE: FAIL`: fix what it lists and run it again.
   - `GATE: OPEN`: stop fixing; the open FAILs and the waivers go in the report.
   - `GATE: QUICK`: a look between rounds, never the last line of a build.
   - `GATE: SETUP` (no page yet, a framework's source shell, a page that is not local): arm what a browser can open (step 1) and run it again.
   - `GATE: ERROR` (the checks themselves could not run) or `GATE: OFF` (no build armed here): put the line in the report and finish; do not rerun.
   - `GATE: DONE`: after `--done`; put the line, the user's words and the open FAILs in the report.

   Never edit the kit's files or hide anything from the checker. A FAIL you judge false is waived in `.design-engineering/waivers.json` with its reason, never fixed by gaming the check ([gate](gate.md)):

   ```json
   [{ "check": "one-section", "target": "section#visit", "reason": "the hours list is one screen at 390; the check counts the phone bar" }]
   ```

   One waiver covers one finding, and more than 5 is itself a FAIL. A word from the client's own copy that copy-lint FAILs is waived hit by hit, the brief as the reason (a word inside the client's name, as the logo or the title writes it, is not counted: one WARN).

7. **Report:** the `GATE:` line first, then every waiver with its reason and every open FAIL; the kind, the deal (palette and why it fits, pairing, hero, grounds, effect, moments, scene); the voice card in one line and every copy-lint WARN kept, with why; the checker, layout and perf results; what you could not check; every assumed fact (the checker's `assumed` list) and the coined name's search; the form's `.example` stand-in and the canonical domain still to come; the photographs and art the client must supply, every stand-in frame among them (library and live search); every client slot, its file and its stand-in.

## 5. Checklist

Upstream's checklist names each line's checks: `consistency.mjs` ids in brackets, `check.mjs` findings in braces, `perf.mjs` rows. Read every screenshot against the lines below in step 6.

- **First screen:** says what is sold, for whom or where, with one hard fact; the hero fills it alone at every width, its main button inside it.
- **One section per screen:** every section one or two screens, its h2 first and top-aligned, no neighbour's heading or picture in its tile, nothing sparse, no section half empty.
- **Equal edges:** every block on the `.wrap` lines or the grid's columns, nothing out to one side, no sideways scroll.
- **Every visual draws** at 1440, 1024, 768 and 390; a refused effect shows its still fallback.
- **No caption** explains, apologises for or labels a picture; credits in one footer line; no placeholder, sample note or printed `.example` address.
- **The right things for the kind:** outside tech no effect ground, print or scene, only the dealt photo- or type-led moments; the subject itself shows, a new picture each section; each asset the brief names in its slot; real photographs where they fit, none twice; real icons in their own colours; flat grounds on other; a place deals two different compositions and one type moment.
- **Motion:** every button, link, linked card and linked photograph visibly answers the pointer, nothing tilts; the hero enters once on load; one or two dealt moments; card loops cycle in 2.5-4 s; nothing moves because the page scrolled except a dealt moment inside its own section or the big scene (tech); anything moving past 5 s has a pause button; under reduced motion everything rests and nothing stays hidden; at most four live contexts.
- **Contacts** as house rule 9; Get directions only with a street, "See the area" with a district, no map link with a town only.
- **Keyboard and head:** every control named, alt on pictures, labels you can see, headings one level at a time, no tabindex above 0; Tab reaches the skip link first, its ring shows at once and never under the header; the menu button says its state; lang, title, description and share tags.
- **One system:** one button pair, one card style, one radius scale, one link look; two boxes deep at most; one heading scale, its faces loaded; text contrast.
- **Copy and links:** headings name things, buttons a verb and an object, at most two hero actions; one action twice a screen at most; a heading's grey half is its own sentence; one fact, one wording; assumed facts marked; every link lands, forms send, a confirmation only after a real send, each error under its own field; no slop word, stock line, leftover or device used as a tic.
- **Fast:** no FAIL row in `perf.mjs` (image weight, contexts, layout shift).
- **820, 768, 390 and 320:** sections on their screens; on a phone a section is at least its screens and grows with what it holds, so nothing lies on anything else or under a fixed bar; every link and control outside running text 44px tall (a FAIL when another target is under 8px away); nothing past the screen at 320; the first screen ending whole or on a clear bleed; splits stack text first, no row half empty; one column at 390, buttons full width, a full-screen menu; the place action bar.
- **Your eyes:** beside the figma.com and x.ai frames it reads as a professional company site; nothing tilted, staggered, cut or overlapping; the hero is the work, not a mood.

The rules behind the lines live in [page composition](../layout/page-composition.md), [system](system.md), [page copy](../writing/page-copy.md), [page motion](../motion/page-motion.md), [page icons](../ui/page-icons.md) and [accessibility](../accessibility/overview.md).

## 6. Never

- A card, row or tile that fades in on scroll; a fade-in on every section; parallax on text; scroll-jacking; random blinking.
- Stock photographs passed off as the client's product, people or place (a stand-in is listed in the report as one, never shown with another maker's name or logo); a product page that never shows the product.
- A drawn look-alike of a real logo; invented reviews, quotes, customers or figures.
- Violet or lavender in the page's own design: accent, ground, gradient, effect colour or tint (a real third-party logo keeps its own colours, [page icons](../ui/page-icons.md)).
- Copying a reference site's code, copy, pictures or signature effect.
- Deleting or editing the kit's own files (`assets/`, `scripts/`) to clear a check: a check that flags a kit file is reported, and the page is checked again after any change.

## Conventions

`<skill>` is the installed `design-engineering` folder. Run every command from the project root, so the working files land in `.design-engineering/` there. The scripts need Node 22+ and an installed Chrome, Edge or Chromium (`CHROME_PATH` when it is not in a standard place); ffmpeg is optional. Nothing is installed and no API key is needed.

The upstream skill declares a Stop hook for Claude Code. This mirror does not install it: the finish gate is run by hand, and no hook or setup command is installed without the user's request.

## Special cases

**An existing project or framework.** Build in its own stack: its components take the starter's markup and classes, the kit is copied into its public folder (`public/assets`) and loaded from there as plain files. Name what a browser can open when you arm the gate (step 1), rebuild before every gate run, and check the built page (`--root dist`; a Next.js export: `out`).

**No Chrome or no Node 22.** The browser checks and the gate cannot run. Run what needs no browser (`copy-lint.mjs`, when Node 22 is there), take screenshots with whatever browser tool is available, and say in the report which checks could not run. Do not claim a check you did not run.

**The user says stop, or ship it as it is.** Run `node <skill>/scripts/gate.mjs --done "<what they said>"`, put the `GATE: DONE` line, their words and the open FAILs in the report, and finish. Never for your own call that the page is good enough: that is what the rounds are for.

**Photographs from the bundled library.** They are stand-ins: every frame is listed in the report as one, credited in the one footer line, and never presented as the client's own product, people or place. The client's own photographs replace them; until then a live search finds real pictures of the subject's world.

## Files

| File | Read it when, or what it does |
| --- | --- |
| [Sections](sections.md) | The page plans by kind, the deal lists, the section order, the place plan and the short page. Read in full before the first page. |
| [Sections library](sections-library.md) | The recipe of every section id you use, and the client slots. |
| [System](system.md) | Tokens, grid, buttons, nav, footer, forms, keyboard, head and share tags. Read in full before the first page. |
| [Gate](gate.md) | Arming, rounds, waivers and the outcome lines. |
| [Perf](perf.md) | The budget `perf.mjs` reports against. |
| [Page composition](../layout/page-composition.md) | Heights, edges, heroes, type and the phone composition. Read in full before the first page. |
| [Page copy](../writing/page-copy.md) | The copy rules: the h1, the first-screen fact, headings, buttons, what may be assumed. Read in full before the first page. |
| [Page copy voice](../writing/page-copy-voice.md) | The fact sheet, the voice card, the page's shape, the device budget; section 6 is the read-aloud pass. Read in full before the first page. |
| [Page copy registers](../writing/page-copy-registers.md) | The registers a page may take. |
| [Page copy moves](../writing/page-copy-moves.md) | The moves the copy may make. |
| [Page copy tells](../writing/page-copy-tells.md) | The tells `copy-lint.mjs` counts. |
| [Page motion](../motion/page-motion.md) | Hero entrance, hover, press, focus, nav, tabs, card loops, a count. |
| [Page moments](../motion/page-moments.md) | The dealt moments and where each fits. |
| [Scenes](../motion/scenes.md) | The big scenes, tech only. |
| [Imagery](../imagery/overview.md) | Choosing, finding, fetching and crediting photographs. |
| [Backgrounds](../imagery/backgrounds.md) | The CSS grounds, tech only. |
| [Diagrams](../imagery/diagrams.md) | Diagram cards: a hub with branches, lanes, pulses. |
| [Effects usage](../imagery/effects-usage.md) | The one shader effect a tech page may carry, and how it is mounted. |
| [Effects creative](../imagery/effects-creative.md) | The creative parts (`fx-*`). |
| [Effects objects](../imagery/effects-objects.md) | Objects and prints, and the product render a brief may ask for. |
| [Page cards](../ui/page-cards.md) | Feature cards, UI fragments, `data-icon`. |
| [Page icons](../ui/page-icons.md) | Real brand, file-type and interface icons. |
| [Accessibility](../accessibility/overview.md) · [Colors](../colors/overview.md) · [Typography](../typography/overview.md) · [Motion](../motion/overview.md) · [UI](../ui/overview.md) | The other domains of this skill, when the page's work reaches them. |
| `scripts/gate.mjs` | The finish gate: arms a build, runs the checks, counts rounds, closes a build on the user's words. |
| `scripts/start.mjs` | Deals palettes and type pairings for a kind, and prints the stylesheet links and the `:root` block. |
| `scripts/moments.mjs` | Deals the page's moments, audits a built page, shoots and sheets them. |
| `scripts/photos.mjs` | The vetted photograph library, a live search, the fetch, and the one footer credit line. |
| `scripts/icons.mjs` | Resolves real brand, file-type and interface icons as local SVG files. |
| `scripts/copy-lint.mjs` | Counts the tells of model-written copy; no browser, under a second. |
| `scripts/consistency.mjs` | The faults a reviewer marks by eye, found in a real browser at every width. |
| `scripts/shoot.mjs` | A full-page screenshot and one tile per section. |
| `scripts/perf.mjs` | Bytes, requests, images, WebGL contexts, long tasks, FCP, LCP and layout shift against the budget. |
| `scripts/effects.mjs` | The effects kit command line: index, list, pick, gallery, shot, perf. |
| `assets/layout/deal.mjs` | Deals the hero for a page type. |
| `assets/layout/check.mjs` | The layout check: screens, edges and the hero's longest headline, with section shots. |
| `assets/starter.html` | The page to start from: head, metas, skip link, sections, form, footer templates. |
| `assets/system.css` · `assets/system.js` | Tokens, grid, buttons, nav, footer, forms. |
| `assets/layout/` | The heroes (`hero-<id>.html`), `layout.css`, `layout.js`. |
| `assets/motion/` | Hero entrance, hover, press, focus, nav, tabs. |
| `assets/ui/` | UI fragments (`<name>/fragment.html`) and card loops. |
| `assets/moments/` · `assets/scenes/` · `assets/effects/` · `assets/objects/` · `assets/backgrounds/` · `assets/components/` · `assets/diagrams/` | The dealt moments, the big scenes, the shader effects, the objects and prints, the CSS grounds, the creative parts and the diagram cards. |
| `assets/photos/` | The vetted photograph library the place dealer reads. |
| `library/` | The palettes and type pairings the dealers deal from. |
