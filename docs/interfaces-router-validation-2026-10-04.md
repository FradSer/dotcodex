# Interfaces single-router verification — 2026-10-04

Interfaces 1.3.0 implements the requested architecture: only `better-interface` is discoverable; all eleven upstream workflows remain available through complete reference content. The ten sibling skills become reference packs; the upstream holistic entry and shared format stay beside the local router. This supersedes the [1.2.0 multi-entry snapshot](interfaces-validation-2026-10-04.md).

Explanation, variant, stress, change and individual-domain requests choose their reference mode before the holistic review contract. Specialized workflows retain their complete output formats and do not require separately installed skills. Single-character picker shortcuts require focus or a disable/remap option, based on an actual rendered fixture review.

`bash tools/check.sh` passed all 96 tests, manifest/reference validation, syntax, mirrored-tree and whitespace checks. A RED regression reproduced accidental rewriting of the literal `variant` URL parameter; the contextual reference conversion now preserves it. Fresh read-only review confirmed both that fix and the explicit variant escalation-trigger dependency. Independent regeneration matched all 46 derived upstream files. `sync-interfaces.sh --check` confirmed no drift against upstream commit `267330e1adfc66a718fb65fa6918c1f06d0a689e`.

## Actual generated pages

A fresh Codex agent used only the router and selected references to create two runnable fixtures. The parent then exercised them in the Codex browser, rather than treating syntax or DOM-stub checks as rendered acceptance:

- [Variants](http://127.0.0.1:8765/router-variant/index.html): Compact, Comfortable and Spacious render at 36, 48 and 60px action height. Save works in every candidate. Picker arrows and numeric keys update `?variant=`, history restores selection, and the name field survives changes. Numeric keys in the input or on Save do not switch variants.
- [320px comparison](http://127.0.0.1:8765/router-variant/mobile-check.html): all three iframe contexts have 320px viewport and scroll width. The picker stays inside each viewport and below the content. This is narrow browser rendering, not physical mobile verification.
- [Stress page](http://127.0.0.1:8765/router-break/stress.html): 15 scenarios import the unchanged original component and styles. Actual rendering exposes an empty accessible button name plus overflow for long text, an unbreakable label and a flex-squeezed action. Disabled/loading states are disabled and loading reports `aria-busy=true`. Activating the ordinary action returns “Changes saved”. These deliberately exposed fixture defects are not plugin packaging failures.

Variant and stress browser warning/error logs were empty. Screenshot and measured receipts are saved under `/tmp/dotcodex-interfaces-rendered.GQOmJU/` as `router-mobile.png` and `router-browser-evidence.json`; these temporary files and localhost pages are session evidence, not permanent hosted artifacts. Screen-reader use, zoom, physical touch and the entire upstream workflow set under rendered browser conditions remain unverified. Only variants and stress received actual browser interaction in this current single-router run.

## Isolated CLI routing

The final corrected-source cohort passed **12/12 cases in 12 distinct Codex CLI threads**, using Codex CLI 0.160.0. The isolated installed inventory contains only `interfaces/better-interface` for this plugin. All 650 frozen plugin source files remained unchanged, installed-cache equality passed, and parent replay of all artifact verifiers returned no errors. Receipt: `/var/folders/vn/whfnt01d4b19zg44txbtznbc0000gn/T/dotcodex-e2e-po24weds/report.json`; replay: `parent-replay.json` in the same directory.

Coverage includes holistic explicit and implicit invocation, six domain reviews, explanation, stress preparation, variants preparation and local branch review. These CLI cases inspect source or prepare workflows; the rendered interaction results above are separate evidence. Earlier single-router cohort `/var/folders/vn/whfnt01d4b19zg44txbtznbc0000gn/T/dotcodex-e2e-ek7r9m5k/report.json` passed all 12 cases before the final reference-conversion fixes; it is retained as historical evidence, not the final corrected-source receipt.

The repository now has only one Interfaces discoverable entry. The user-wide plugin cache was not upgraded by these isolated tests.
