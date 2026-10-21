# Evidence

This domain owns the study behind the numeric rules in this skill: the method, its limits and every figure the other domains cite. It is the single place those numbers are stated.

Read [the study](study.md) — `references/evidence/study.md` — before repeating a figure, and cite it rather than restating it. The numbers come from that study and nowhere else. Do not round them up, invent a neighbouring figure, or present a house preference as a measurement.

## What each kind of claim rests on

| Claim | Where it comes from |
| --- | --- |
| A proportion of studied sites, or a measured median | [The study](study.md), with its sample and its limits |
| A value a domain states as exact, such as a `0.96` press scale or a `150ms` duration | That domain's reference |
| A house rule for a page built from a brief | [Page build](../page-build/overview.md), which also owns the inspector that measures it |
| A platform convention | [Platform](../platform/overview.md) |

## Limits to state when citing

The study is one capture per site on one day, judged by model reviewers from still frames rather than human jurors. Heroes caught mid-animation, cookie notices and WebGL-heavy pages are under-described by text measurement. Its section on method records the rest.

## Reporting

**Severity.** `HIGH` is a numeric claim in a finding that contradicts the study while presented as its result, or a measured value reported as measured when it was estimated. `MEDIUM` is a figure quoted without its limit where the limit changes the decision. `LOW` is a citation that is hard to trace.

**Verification.** Compare each quoted figure with [the study](study.md) and name the section it comes from. A figure that cannot be found there is reported as unsupported rather than silently kept.

**Format.** Group findings under the claim they correct, one row per root cause, with the file and line of the claim:

| Severity | Location | Claimed | Comes from the study | Why |
| --- | --- | --- | --- | --- |
