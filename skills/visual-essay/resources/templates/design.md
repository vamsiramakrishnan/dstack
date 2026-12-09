---
spec: design
title: <essay title>
status: draft
---

# design.md

> This file owns structure: essay, viewport, layout, scene, object, build.
> It may read aesthetics.md and nothing else.
> Every row and rule below is an example. Replace each with what this essay needs.
> Remove every line that starts with ">" before approval.

## Observations

> Write 5 to 8 facts per reference that you can measure or point to. Use no adjectives.
- O1 [human-md.ai] The wall meets the floor at 0.77 of frame height.
- O2 [human-md.ai] The subject stands at 0.65 of frame width.
- O3 [human-md.ai] The plain text of the essay sits in the page as an article beneath the scene.
- O4 [human-md.ai] The stage is drawn back to front: wall, wall shadows, floor, floor shadows, objects, figure, type, grain.
- O5 [human-md.ai] The source describes each scene in one sentence of stage direction.

## Parameters

| token | value | range | src | note |
|---|---|---|---|---|
| essay.thesis | <the thesis in one sentence> | fixed | me | |
| essay.reader | <who reads it, and what they should think or do afterwards> | fixed | me | |
| essay.text | essay.md | fixed | me | the page shows this text; do not rewrite it |
| viewport.desktop | 1440x900 | fixed | me | lengths in rules are evaluated at this size |
| viewport.phone | 390x844 | fixed | me | |
| layout.horizon | 0.77 | 0.70..0.80 | O1 | wall-to-floor line, as a share of frame height from the top |
| layout.subject.x | 0.65 | 0.60..0.70 | O2 | centre of the subject, as a share of frame width |
| layout.order | [wall, wall-shadow, floor, floor-shadow, objects, figure, type, grain] | fixed | O4 | back to front |
| object.block.width | 0.05 | 0.03..0.10 | agent | share of frame width |
| object.block.height | 0.22 | 0.10..0.40 | agent | share of frame height |
| build.camera | orthographic | one-of: orthographic, perspective | agent | |
| build.dpr.max | 2 | 1..2 | agent | |
| build.load.kb | 3000 | 500..5000 | agent | size of the first load |
| build.budget.calls | 12 | 1..50 | agent | draw calls per frame, summed across layers |
| build.budget.triangles | 5000 | 100..200000 | agent | triangles per frame |

> One row per scene. The stage direction is one sentence. `span` is optional: the scene's share of progress, such as 0..0.4.

| scene | direction | text | objects | accent |
|---|---|---|---|---|
| S1 | A flat wall stands over a pale floor, and one block slides in along the floor line as the reader scrolls. | title, one label line | wall, floor, block | block |
| S2 | The wall lifts away upward and the first heading takes its place. | first heading | floor, block | block |

## Do

- D10 Keep the essay text in the page as an article beneath the scene. `measure` `O3`
  - assert: text_words >= 50
- D11 Cap the pixel ratio at `build.dpr.max`. `code` `agent`
  - assert: require-call setPixelRatio
- D12 Give every plane an explicit `renderOrder`, following `layout.order`. `code` `O4`
  - assert: uses(renderOrder) >= 1
- D13 Show in each still what the scene's stage direction says, and nothing else. `eye` `O5`

## Don't

- D40 Don't add a runtime dependency beyond three.js and one tween library. Ask the user first. `code` `me`
  - assert: deps() <= 2

## Constraints

- D70 The first load stays within `build.load.kb`. `measure` `agent`
  - assert: load_kb <= build.load.kb
- D71 `package.json` pins three.js to one exact version. `code` `agent`
  - assert: pinned(three) == 1
- D72 The essay has between 1 and 12 scenes. `spec` `agent`
  - assert: count(scene.*.direction) in [1, 12]
- D73 Each frame stays within `build.budget.calls` draw calls and `build.budget.triangles` triangles. `measure` `agent`
  - assert: draw_calls <= build.budget.calls; triangles <= build.budget.triangles
- D74 The page keeps the page interface: a ready flag, `seek` and `stats`. `measure` `me`
  - assert: interface == 1

## Open questions

- none yet
