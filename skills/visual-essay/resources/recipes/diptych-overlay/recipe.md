---
recipe: diptych-overlay
layer: dom
does: Renders a Mode C 50/50 photo-to-distillation diptych with deterministic cotton paper grain, >= 90% lower negative space, and cross-register anchor links driven by frame.progress.
cost: 1 DOM 50/50 grid + 1 procedural 96x96 cotton-paper canvas pattern + 1 SVG overlay (0 WebGL draw calls)
needs:
---

## When to use

Use it in Mode C open-web photo-overlay essays to pair a real source plate (`photoUrl`) side-by-side with its distilled analytical echo (`echoUrl`), linked across the gutter by deterministic scroll-driven anchors while preserving `>= 90%` lower negative space.

## Use

```js
import { diptychOverlay } from './recipes/diptych-overlay.js';

const diptych = diptychOverlay({
  photoUrl: './plates/bridge-photo.jpg',
  echoUrl: './plates/bridge-echo.png',
  caption: 'Fig. 1 — Compression arch to force vectors',
  anchors: [
    { id: 'keystone', label: 'Keystone', photo: [0.52, 0.28], echo: [0.52, 0.28], at: [0.1, 0.6] },
  ],
});
// Plug directly into createEssay({ tokens, scenes, variants, layers: [diptych] })
```

## Tokens to add

aesthetics.md:

| token | value | range | src | note |
|---|---|---|---|---|
| surface.diptych.grain | 0.11 | 0.04..0.18 | agent | fine-fiber cotton paper grain intensity |

design.md:

| token | value | range | src | note |
|---|---|---|---|---|
| layout.diptych.negative | 0.90 | 0.90..0.95 | agent | minimum lower negative-space share |

## Rules to add

Replace `D__` with the next free ID in `design.md`.

- D__ Pair source plate and echo in a 50/50 `diptychOverlay` preserving `>= 90%` lower negative space. `code` `agent`
  - assert: calls(diptychOverlay) >= 1

## Limits

- Cotton paper grain is synthesized from a deterministic integer hash; never introduce `Math.random()` inside the grain generator (`M48`).
- `render(frame)` accepts both `frame.progress` and `frame.p` from the `createEssay` clock; never read `window.scrollY` directly (`M46`).
