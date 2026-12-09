---
spec: design
title: <essay title>
status: draft
---

# design.md

> Profile: noir. The set, its camera and its clips come from one glTF file exported from Blender.
> This file owns structure: essay, viewport, layout, scene, object, build. It may read aesthetics.md and nothing else.
> Every row and rule below is a proposal, tagged `agent`, unless it restates the skill's own page interface.
> Remove every line that starts with ">" before approval.

## Observations

> Paste measured facts about structure here: where the subject sits, where the light falls, how the frame divides.
- none yet

## Parameters

| token | value | range | src | note |
|---|---|---|---|---|
| essay.thesis | <the thesis in one sentence> | fixed | me | |
| essay.reader | <who reads it, and what they should think or do afterwards> | fixed | me | |
| essay.text | essay.md | fixed | me | the page shows this text; do not rewrite it |
| viewport.desktop | 1440x900 | fixed | me | lengths in rules are evaluated at this size |
| viewport.phone | 390x844 | fixed | me | |
| layout.order | [scene, grade, glyphs, type] | fixed | agent | back to front |
| object.scene.url | assets/scene.gltf | fixed | agent | the Blender export; it lives in public/assets |
| object.slab.height | 3 | 1..6 | agent | height of the slab in scene units |
| object.rain.columns | 40 | 10..80 | agent | |
| object.rain.rows | 14 | 4..30 | agent | columns times rows streaks, in one draw call |
| object.rain.width | 0.012 | 0.005..0.03 | agent | |
| object.rain.length | 0.5 | 0.2..1.0 | agent | |
| object.rain.spread | 14 | 6..24 | agent | width of the rain field |
| object.rain.depth | 8 | 2..16 | agent | |
| object.rain.top | 7 | 4..12 | agent | height the rain falls from |
| object.rain.falls | 3 | 1..8 | agent | times a streak falls during the essay |
| build.camera | perspective | one-of: orthographic, perspective | agent | the camera comes from the glTF file |
| build.dpr.max | 2 | 1..2 | agent | |
| build.load.kb | 3000 | 500..5000 | agent | size of the first load |
| build.budget.calls | 20 | 1..50 | agent | draw calls per frame, summed across layers and passes |
| build.budget.triangles | 20000 | 100..200000 | agent | triangles per frame |

> One row per scene. The stage direction is one sentence. `span` is optional: the scene's share of progress, such as 0..0.4.

| scene | direction | text | objects | focus |
|---|---|---|---|---|
| S1 | A slab rises through a dark floor under one hard light while rain falls. | title, one label line | floor, slab, rain | slab |
| S2 | The camera moves in and a ball rolls toward the slab. | first heading | floor, slab, ball, rain | ball |

## Do

- D10 Keep the essay text in the page as an article beneath the scene. `measure` `me`
  - assert: text_words >= 50
- D11 Cap the pixel ratio at `build.dpr.max`. `code` `agent`
  - assert: require-call setPixelRatio
- D12 Load the set from one glTF file and take its camera and clips from that file. `code` `agent`
  - assert: calls(gltfScrub) == 1
- D13 Show in each still what the scene's stage direction says, and nothing else. `eye` `me`

## Don't

- D40 Don't add a runtime dependency beyond three.js and one tween library. Ask the user first. `code` `me`
  - assert: deps() <= 2
- D41 Don't model objects in code. Author them in Blender and load them from the glTF file. `code` `agent`
  - assert: no-ident BoxGeometry, SphereGeometry, CylinderGeometry, TorusGeometry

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
