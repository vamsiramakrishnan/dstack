---
recipe: field-grid
layer: canvas2d
does: Renders deterministic multi-layer procedural field grids (dots, hatches, ASCII, connected blobs, unioned contours, and Mode C image distillation) on a single 2D canvas.
cost: 1 2D canvas pass (+1 offscreen union mask when union=true); <3ms/frame under SwiftShader
needs:
---

## When to use

Use it when a visual essay needs tactile procedural field-grid textures—botanical island silhouettes, cartographic route hatch overlays, topographic contour bands, ASCII density fields, or Mode C photograph-to-glyph distillation—driven deterministically by scroll progress without WebGL shader overhead.

## Use

```js
import { fieldGridLayer, FIELD_GRID_PRESETS } from './recipes/field-grid.js';

const grid = fieldGridLayer({
  preset: 'botanical',
  seed: 104729,
  mouseStrength: 0.45,
});

// Plug directly into createEssay({ tokens, scenes, variants, layers: [grid] })
// Or update manually: grid.render(tSec) / grid.setPreset('routeMap') / grid.setImageSource(img)
```

## Tokens to add

design.md:

| token | value | range | src | note |
|---|---|---|---|---|
| object.grid.size | 26 | 10..64 | agent | base lattice cell pitch in CSS pixels |
| object.grid.density | 0.52 | 0.15..0.90 | agent | scalar field occupancy threshold |

motion.md:

| token | value | range | src | note |
|---|---|---|---|---|
| dur.grid.mouseStrength | 0.45 | 0..1 | agent | pointer displacement influence radius factor |

## Rules to add

Replace `D__` with the next free ID in `design.md`.

- D__ Drive procedural lattice layers through `fieldGridLayer` with deterministic `mulberry32` seeding. `code` `agent`
  - assert: calls(fieldGridLayer) >= 1

## Limits

- Never call `Math.random()` inside custom luminance callbacks or layer configs (`M48`); all jitter and flow paths must remain reproducible from `seed` and `frame.p` (`window.renderAt(t)`).
- `render(frameOrSec)` reads `frame.p` / `frame.now` from `createEssay` (or numeric `tSec`); never read `window.scrollY` or start a separate `requestAnimationFrame` loop inside a layer (`M46`, `M47`).
- When `union: true`, offscreen mask and contour canvases are allocated once and reused across frames so SwiftShader rendering stays under 3 ms/frame.
