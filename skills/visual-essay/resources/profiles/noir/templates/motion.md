---
spec: motion
title: <essay title>
status: draft
---

# motion.md

> Profile: noir. Camera moves and object animation are authored in Blender and scrubbed by scroll progress.
> This file owns time: scroll, ease, dur, stagger, overlap, hold, idle, sprite, cam, capture. It may read design.md and nothing else.
> The model: scroll progress `p` (0 to 1) is the only clock for scene content. One master timeline holds every tween, and smoothed scroll sets its progress. Durations are timeline seconds.
> Remove every line that starts with ">" before approval.

## Observations

> Paste measured facts about motion here: how long moves last, what moves together, how scroll is smoothed.
- none yet

## Parameters

| token | value | range | src | note |
|---|---|---|---|---|
| scroll.smooth | 1.7s | 1.2s..2.0s | agent | exponential ease-out |
| scroll.units | 4 | 3..6 | agent | timeline seconds per scene |
| scroll.scene | 200vh | 150vh..300vh | agent | scroll length per scene |
| ease.camera | 0.62, 0, 0.22, 1 | fixed | agent | whole-set moves made in code |
| ease.reveal | 0.18, 0.82, 0.24, 1 | fixed | agent | elements entering |
| ease.exit | 0.3, -0.16, 0.62, 0 | fixed | agent | elements leaving |
| ease.scrub | linear | fixed | agent | Blender clips follow progress directly |
| dur.short | 0.25 | 0.25..0.9 | agent | |
| dur.base | 0.5 | 0.25..0.9 | agent | |
| dur.long | 0.9 | 0.25..0.9 | agent | |
| dur.camera | 1.0 | 0.5..1.0 | agent | |
| overlap.max | 0.2 | 0..0.3 | agent | share of the shorter tween |
| hold.text | 0.15 | 0.10..0.25 | agent | share of a scene in which text stays still |
| idle.grain.steps | 6 | 4..8 | agent | grain positions per period |
| idle.grain.period | 0.9s | 0.5s..1.5s | agent | |
| idle.max | 1 | 0..3 | agent | idle motions per scene |
| cam.moves | [blender-clip] | fixed | agent | the camera moves only as its clip says |
| cam.roll | 0deg | fixed | agent | |
| capture.stills | [0, 0.25, 0.5, 0.75, 1] | fixed | me | progress within each scene |
| capture.transition | 6 | 2..8 | me | frames across each scene boundary |

## Do

- M10 Take every easing from the `ease` table. `code` `agent`
  - assert: no-literal ease
- M11 Move one group at a time: camera, objects or text. Overlap within `overlap.max`. `eye` `agent`
- M12 Use `ease.reveal` for entries and `ease.exit` for exits. `eye` `agent`
- M13 Set every Blender clip from progress with `seek`. `code` `agent`
  - assert: calls(seek) >= 1
- M14 Hold each text block still and fully visible for `hold.text` of its scene. `eye` `agent`

## Don't

- M40 Don't write a duration, delay or stagger as a number. Use `dur` and `stagger` tokens. `code` `me`
  - assert: no-literal duration
- M41 Don't start scene content on a timer. Only idle motion runs on wall-clock time. `code` `me`
  - assert: no-ident setInterval
- M42 Don't orbit, roll or auto-rotate the camera. Its Blender clip moves it, within `cam.moves`. `code` `agent`
  - assert: no-ident OrbitControls, TrackballControls, FlyControls, autoRotate
- M43 Don't snap the reader's scroll. Smooth it over `scroll.smooth` only. `code` `agent`
  - assert: mentions("scroll-snap") == 0
- M44 Don't add pointer parallax. The scene responds to scroll alone. `code` `me`
  - assert: mentions("pointermove") == 0; mentions("mousemove") == 0
- M45 Don't advance a clip by a clock. Set its time from progress. `code` `agent`
  - assert: no-ident getDelta, getElapsedTime
- M46 Don't read scroll position in a layer. Draw from `frame.p`, which the runtime passes. `code` `me`
  - assert: no-ident scrollY, pageYOffset, scrollTop
- M47 Don't run a second frame loop. The runtime calls `render` once per frame. `code` `me`
  - assert: no-ident requestAnimationFrame, setAnimationLoop
- M48 Don't call `Math.random`. Use a hash of the index, so a still repeats. `code` `me`
  - assert: no-ident random

## Constraints

- M70 Two captures at one progress value are identical. `measure` `me`
  - assert: deterministic == 1
- M71 Scrolling back reproduces the forward frames. `measure` `me`
  - assert: reversible == 1
- M72 95% of frames render within 16.7 ms at the desktop viewport. `measure` `me`
  - assert: frame_ms_p95 <= 16.7
- M73 With reduced motion set, scrolling does not change the canvas. `measure` `me`
  - assert: reduced_static == 1
- M74 The longest tween fits inside one scene. `spec` `agent`
  - assert: dur.camera <= scroll.units

## Open questions

- none yet
