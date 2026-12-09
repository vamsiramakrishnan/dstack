---
recipe: mono-grade
layer: three
does: Grades the frame to monochrome: luminance, a contrast curve around a pivot, stepped grain.
cost: 1 full-frame pass (1 draw call, 2 triangles)
needs: post
---

## When to use

Use it for a black-and-white look. It is a first pass: place it first in the post chain. Give it `ink` and `paper` when it is also the last pass.

## Use

```js
import { monoGrade } from './recipes/mono-grade.js';

const grade = monoGrade({ contrast: T.surface.grade.contrast, pivot: T.surface.grade.pivot, grain: T.surface.grain.opacity });
post.add(grade.material);
// in render: grain shifts in steps on wall-clock time, and holds still for a still
grade.setSeed(now === null ? 0 : Math.floor(now / ((T.idle.grain.period * 1000) / T.idle.grain.steps)));
```

## Tokens to add

aesthetics.md:

| token | value | range | src | note |
|---|---|---|---|---|
| surface.grade.contrast | 1.3 | 1..2 | agent | slope of the tone curve |
| surface.grade.pivot | 0.4 | 0.3..0.6 | agent | lightness that the curve turns about |
| surface.grain.opacity | 0.06 | 0.02..0.12 | agent | strength of the grain |

## Rules to add

Replace `A__` with the next free ID in that part of aesthetics.md.

- A__ Send every frame through the monochrome grade. `code` `agent`
  - assert: calls(monoGrade) >= 1
- A__ Every still stays monochrome. `measure` `agent`
  - assert: chroma_p95 <= 6

## Limits

- Grain must not move in a still. Pass seed 0 when `frame.now` is null, or `deterministic` fails.
