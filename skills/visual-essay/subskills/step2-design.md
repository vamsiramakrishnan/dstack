# Sub-Skill: Step 2 — Authoring `design.md` (Structure Only)

`design.md` owns **only structure**: `essay`, `viewport`, `layout`, `scene`, `object`, `build`. It may read `aesthetics.md` tokens (`color.*`, `type.*`, `space.*`, `material.*`) and **never** re-declares any look namespace (`P02`).

1. Ensure `aesthetics.md` is drafted or approved first (or reuse an existing `aesthetics.md`).
2. Author `design.md` using the strict `resources/FORMAT.md` grammar below (`D10..D39` Do, `D40..D69` Don't, `D70..D99` Constraints). Remove every `>` line before approval.
3. Validate via `node scripts/essay.mjs validate .` (or `vstudio essay validate .`), then **STOP and wait for approval**.

```markdown
---
spec: design
title: <essay title>
status: draft
---

# design.md

> Owns structure: essay, viewport, layout, scene, object, build. Reads aesthetics.md only.
> Remove every line starting with ">" before approval.

## Observations

- O1 [human-md.ai] The wall meets the floor at 0.77 of frame height.
- O2 [human-md.ai] The figure stands at 0.65 of frame width and faces the empty left side.
- O3 [human-md.ai] Objects sit as layered cut-out planes ordered back to front beneath DOM type.

## Parameters

| token | value | range | src | note |
|---|---|---|---|---|
| essay.thesis | <one-sentence thesis> | fixed | me | |
| essay.reader | <reader and takeaway> | fixed | me | |
| viewport.desktop | 1440x900 | fixed | me | primary desktop viewport |
| viewport.phone | 390x844 | fixed | me | primary mobile viewport |
| viewport.dpr.max | 2 | 1..2 | agent | cap renderer pixel ratio |
| layout.horizon | 0.77 | 0.70..0.82 | O1 | wall-floor join as fraction of height |
| layout.subject.x | 0.65 | 0.55..0.72 | O2 | off-centre focal placement |
| build.load.max | 3072 | <=3072 | agent | max compressed bundle KB |
| build.deps.max | 4 | <=4 | me | pinned runtime dependencies |

| scene | direction | text | objects | accent | span | src |
|---|---|---|---|---|---|---|
| S1 | Wall stands over floor; scrolling reveals opening heading and single apparatus. | title, three label lines | apparatus, datum | locus | 0..1 | O1 |

## Do

- D10 Import every generated token from `src/tokens.js` without hardcoding values. `code` `me`
  - assert: imports("tokens.js") >= 1
- D11 Cap renderer pixel ratio with `setPixelRatio` at `viewport.dpr.max`. `code` `agent`
  - assert: require-call setPixelRatio
- D12 Keep full verbatim `essay.md` prose in semantic HTML beneath the stage. `code` `me`
  - assert: mentions("data-essay-text") >= 1
- D13 Place the primary subject at `layout.subject.x` facing open field space. `eye` `O2`
- D14 Order scene planes back to front with explicit renderOrder values. `code` `O3`
  - assert: require-assign renderOrder = 1

## Don't

- D40 Don't add unapproved runtime dependencies. Ask the user and pin exact semver first. `code` `me`
  - assert: deps() <= build.deps.max
- D41 Don't render essay copy inside WebGL. Keep DOM typography in `aesthetics.md` roles. `code` `me`
  - assert: no-ident CanvasText, CSS3DRenderer
- D42 Don't introduce an object missing from the `scene.*` table. Amend `design.md` first. `eye` `me`

## Constraints

- D70 First production load weighs `build.load.max` KB or less. `measure` `agent`
  - assert: load_kb <= build.load.max
- D71 `package.json` pins `three` to an exact semver string. `code` `me`
  - assert: pinned(three) == 1
- D72 Rendered semantic HTML contains full verbatim essay word count. `measure` `me`
  - assert: text_words >= 80
- D73 Desktop viewport maintains at least 1.5 aspect ratio over phone width. `spec` `me`
  - assert: ratio(viewport.desktop, viewport.phone) >= 1.5

## Open questions

- none yet
```
