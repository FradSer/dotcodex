# Imagery

Start with the subject and what it needs to explain. Preserve the client's identity and use supplied or licensed material. Keep essential information available in text. Check cropping, legibility, alternative text, contrast and attribution at the intended sizes.

Read only the guide that fits the task. A request for a visual asset alone does not start a page build.

| Task | Guide |
| --- | --- |
| Find, license, credit or crop a photograph | [Photographs](photos.md) |
| Generate a static surface or texture | [Material tools](tools.md) |
| Plan a photographic series | [Image direction](image-direction/overview.md) |
| Draw an original subject | [Illustration](illustrate/overview.md) |
| Explain a comparison or trend | [Data picture](data-picture/overview.md) |
| Develop a new identity | [Brand mark](brand-mark/overview.md) |
| Design a character and its poses | [Mascot](mascot/overview.md) |

Each of the five visual workflows includes an example and a local check. Run its `check.mjs` from the guide directory with the file or folder it requests. Report what the check covered and what still needs visual inspection.

For new layouts, use the direction selected by [page build](../page-build/overview.md). Apply photographic quotas, template dimensions and house rules only to [kit builds](../page-build/kit.md).

## Shared history

For photo and kit scripts, keep recent selections outside the installed skill. Preserve an existing `DESIGN_ENGINEERING_RECENT` setting or set it to a writable file such as `"${XDG_STATE_HOME:-$HOME/.local/state}/design-engineering/recent.json"`. Use `off` for isolated tests.
