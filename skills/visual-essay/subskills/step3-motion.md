# Sub-Skill: Step 3 — Authoring `motion.md` (Time & Scroll Only)

`motion.md` owns **only time**: `scroll`, `ease`, `dur`, `stagger`, `overlap`, `hold`, `idle`, `sprite`, `cam`, `capture`. It may read `design.md` ONLY (`R10`), never `aesthetics.md` or `taste.md`.

1. Author `motion.md` so scroll progress `p ∈ [0, 1]` drives one paused master timeline, `?p=0.35` freezes idle motion and sets `document.documentElement.dataset.essayReady = '1'`, and `?freeze=1` runs live with idle frozen.
2. Follow `resources/FORMAT.md` (`M10..M39` Do, `M40..M69` Don't, `M70..M99` Constraints). Remove every `>` line before approval.
3. Validate via `node scripts/essay.mjs validate .` (or `vstudio essay validate .`), then **STOP and wait for approval**.

```markdown
---
spec: motion
title: <essay title>
status: draft
---

# motion.md

> Owns time: scroll, ease, dur, stagger, overlap, hold, idle, sprite, cam, capture. Reads design.md only.
> Remove every line starting with ">" before approval.

## Observations

- O1 [human-md.ai] Scroll smooths over 1.7 s with exponential ease-out and never snaps.
- O2 [human-md.ai] Noise shifts across 6 stepped positions per 0.9 s and freezes on `?p=`.
- O3 [human-md.ai] Camera moves translate and zoom with 0 deg roll over at most 1.0 timeline s.

## Parameters

| token | value | range | src | note |
|---|---|---|---|---|
| scroll.smooth | 1.7s | 1.2s..2.0s | O1 | exponential ease-out |
| dur.base | 0.5 | 0.25..0.9 | O1 | standard timeline tween duration |
| dur.camera.max | 1.0 | fixed | O3 | maximum camera transition |
| stagger.step | 0.05 | 0.03..0.06 | O1 | group stagger step |
| overlap.max | 20% | fixed | agent | max overlap of shorter tween |
| hold.text | 15% | 10%..25% | agent | scene share where copy holds still |
| idle.grain.steps | 6 | 4..8 | O2 | stepped grain frames per cycle |
| idle.max | 2 | <=2 | agent | concurrent wall-clock idle motions |
| sprite.frames | 4 | 3..5 | O2 | held stepped animation frames |
| cam.roll | 0deg | fixed | O3 | zero Dutch tilt |
| capture.stills | [0, 0.25, 0.5, 0.75, 1] | fixed | me | progress slices per scene |
| capture.frame.ms.desktop | 16.7 | <=16.7 | agent | p95 desktop frame budget |

| ease | curve | src | use |
|---|---|---|---|
| camera | 0.62, 0, 0.22, 1 | O3 | camera and whole-set moves |
| reveal | 0.18, 0.82, 0.24, 1 | O1 | elements entering |
| exit | 0.3, -0.16, 0.62, 0 | O1 | elements leaving |
| ui | 0.16, 1, 0.3, 1 | O1 | header and controls |
| scrub | linear | O1 | values tied directly to p |

## Do

- M10 Drive every scene tween from one paused master timeline set by smoothed scroll. `code` `O1`
  - assert: require-call timeline
- M11 Freeze idle motion on `?p=` and set `dataset.essayReady = '1'` after rendering. `code` `O2`
  - assert: mentions("essayReady") >= 1
- M12 Support `prefers-reduced-motion` by disabling timeline animation and idle motion. `code` `me`
  - assert: mentions("prefers-reduced-motion") >= 1
- M13 Move one group at a time within `overlap.max` along each layer plane. `eye` `O1`
- M14 Hold every text block still and visible across `hold.text` of its scene. `eye` `agent`

## Don't

- M40 Don't hardcode easing or duration literals in scene code. Import from `src/tokens.js`. `code` `me`
  - assert: no-literal ease, duration
- M41 Don't attach OrbitControls or continuous camera roll. Use `cam.roll` and `ease.camera`. `code` `O3`
  - assert: no-ident OrbitControls
- M42 Don't fade 3D objects in. Enter objects by axial translation using `ease.reveal`. `eye` `O1`
- M43 Don't start scene transitions on `setInterval`. Tie scene content strictly to scroll `p`. `code` `me`
  - assert: no-ident setInterval

## Constraints

- M70 Two cold captures at the same `?p=` value produce identical pixels. `measure` `me`
  - assert: deterministic == 1
- M71 Scrolling backward reproduces forward frames cleanly without drift. `measure` `me`
  - assert: reversible == 1
- M72 Desktop 95th-percentile frame time stays within `capture.frame.ms.desktop`. `measure` `agent`
  - assert: frame_ms_p95 <= capture.frame.ms.desktop

## Open questions

- none yet
```
