---
spec: motion
title: <essay title>
status: draft
---

# motion.md

> This file owns time: scroll, ease, dur, stagger, overlap, hold, idle, sprite, cam, capture.
> It may read design.md and nothing else.
> The model: scroll progress `p` (0 to 1) is the only clock for scene content. One paused master timeline holds every tween, and smoothed scroll sets its progress. Durations are timeline seconds.
> `?p=0.35` must render a still at that progress with idle motion frozen, then set `document.documentElement.dataset.essayReady = '1'`. Review uses this URL.
> Every row and rule below is an example. Remove every line that starts with ">" before approval.

## Observations

- O1 [human-md.ai] Scroll is smoothed over 1.7 s with an exponential ease-out.
- O2 [human-md.ai] Easings are named by role: camera (0.62, 0, 0.22, 1), reveal (0.18, 0.82, 0.24, 1), exit (0.3, -0.16, 0.62, 0).
- O3 [human-md.ai] Tween durations run from 0.25 to 0.9 timeline seconds, and camera moves reach 1.0.
- O4 [human-md.ai] Staggers between items run from 0.03 to 0.06.
- O5 [human-md.ai] Scrolling lifts the wall upward and drops the floor downward.
- O6 [human-md.ai] Characters move in 3 to 5 held frames with stepped easing.
- O7 [human-md.ai] Idle motion is a 3.5% scale breathe, a 14 px drift, and grain that shifts 6 times per 0.9 s.

## Parameters

| token | value | range | src | note |
|---|---|---|---|---|
| scroll.smooth | 1.7s | 1.2s..2.0s | O1 | exponential ease-out |
| scroll.units | 4 | 3..6 | agent | timeline seconds per scene |
| scroll.scene | 200vh | 150vh..300vh | agent | scroll length per scene |
| ease.camera | 0.62, 0, 0.22, 1 | fixed | O2 | camera and whole-set moves |
| ease.reveal | 0.18, 0.82, 0.24, 1 | fixed | O2 | elements entering |
| ease.exit | 0.3, -0.16, 0.62, 0 | fixed | O2 | elements leaving; each moves back about 5% first |
| ease.scrub | linear | fixed | agent | values tied directly to progress |
| dur.short | 0.25 | 0.25..0.9 | O3 | |
| dur.base | 0.5 | 0.25..0.9 | O3 | |
| dur.long | 0.9 | 0.25..0.9 | O3 | |
| dur.camera | 1.0 | 0.5..1.0 | O3 | |
| stagger.item | 0.05 | 0.03..0.06 | O4 | |
| overlap.max | 0.2 | 0..0.3 | agent | share of the shorter tween |
| hold.text | 0.15 | 0.10..0.25 | agent | share of a scene in which text stays still |
| idle.breathe.scale | 1.035 | 1..1.05 | O7 | |
| idle.drift.x | 14px | 0px..20px | O7 | |
| idle.drift.y | -4px | -10px..0px | O7 | |
| idle.grain.steps | 6 | 4..8 | O7 | positions per period |
| idle.grain.period | 0.9s | 0.5s..1.5s | O7 | |
| idle.max | 2 | 0..3 | agent | idle motions per scene |
| sprite.frames | 5 | 3..5 | O6 | held frames per action |
| cam.moves | [translate, zoom] | fixed | agent | |
| cam.roll | 0deg | fixed | agent | |
| capture.stills | [0, 0.25, 0.5, 0.75, 1] | fixed | me | progress within each scene |
| capture.transition | 6 | 2..8 | me | frames across each scene boundary |

## Do

- M10 Take every easing from the `ease` table. `code` `O2`
  - assert: no-literal ease
- M11 Move one group at a time: camera, objects or text. Overlap within `overlap.max`. `eye` `agent`
- M12 Use `ease.reveal` for entries and `ease.exit` for exits. `eye` `O2`
- M13 Move each layer along its own plane: walls leave upward, floors leave downward. `eye` `O5`
- M14 Hold each text block still and fully visible for `hold.text` of its scene. `eye` `agent`
- M15 Animate characters as `sprite.frames` held frames with stepped easing. `eye` `O6`

## Don't

- M40 Don't write a duration, delay or stagger as a number. Use `dur` and `stagger` tokens. `code` `me`
  - assert: no-literal duration
- M41 Don't start scene content on a timer. Only idle motion runs on wall-clock time. `code` `me`
  - assert: no-ident setInterval
- M42 Don't orbit, roll or auto-rotate the camera. Scroll moves it, within `cam.moves`. `code` `agent`
  - assert: no-ident OrbitControls, TrackballControls, FlyControls, autoRotate
- M43 Don't snap the reader's scroll. Smooth it over `scroll.smooth` only. `code` `agent`
  - assert: mentions("scroll-snap") == 0
- M44 Don't add pointer parallax. The scene responds to scroll alone. `code` `me`
  - assert: mentions("pointermove") == 0; mentions("mousemove") == 0
- M45 Don't fade objects in. Objects enter by moving; opacity tweens are for text. `eye` `agent`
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
