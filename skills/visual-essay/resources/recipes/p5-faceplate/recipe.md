---
recipe: p5-faceplate
layer: three
does: Mounts an opaque 512x320 deterministic 2D/p5.js diagram directly onto a 3D housing face as a THREE.CanvasTexture without bezel Z-fighting.
cost: 1 draw call (2 triangles) per faceplate; 1 CanvasTexture upload only when primary state changes
needs:
---

## When to use

Use it whenever a 3D machine or architectural module needs live internal data readouts (autoregressive token ribbons, KV-cache prefix locks, syscall ring buffers, git worktree lanes) mounted diegetically on the 3D object instead of floating in a corner overlay.

## Use

```js
import { p5Faceplate } from './recipes/p5-faceplate.js';

const plate = p5Faceplate({
  width: T.surface.faceplate.width,
  height: T.surface.faceplate.height,
  bgColor: T.color.paper,
  zOffset: T.surface.faceplate.offset,
  colorSpace: 'srgb', // pass 'none' for Mode B (1,0,1) Bayer FBOs to preserve linear values
  draw(ctx, w, h, state) {
    // Deterministic draw from state only; never call Math.random()
  },
});
plate.mount(screenMesh);
// Inside layer.render(frame):
plate.update(sceneState, isPrimarySlot);
```

## Tokens to add

aesthetics.md:

| token | value | range | src | note |
|---|---|---|---|---|
| surface.faceplate.width | 512 | 256..1024 | agent | backing canvas pixel width (always opaque) |
| surface.faceplate.height | 320 | 160..640 | agent | backing canvas pixel height |
| surface.faceplate.offset | 0.018 | 0.01..0.05 | agent | +Z lift above housing bezel to stop Z-fighting |

## Rules to add

Replace `A__` with the next free ID in `aesthetics.md`.

- A__ Mount diegetic data lenses via `p5Faceplate` with explicit Z-offset above bezels. `code` `agent`
  - assert: calls(p5Faceplate) >= 1

## Limits

- Always fill the backing canvas opaquely (`alpha: false`); transparent faceplates bleed dark interior shadows onto bright palettes.
- Pass `colorSpace: 'none'` (`THREE.NoColorSpace`) whenever mounting a Mode B `(1,0,1)` Bayer FBO or data lookup texture so sRGB gamma conversion does not corrupt encoded thresholds.
- Under SwiftShader software WebGL, pass `isPrimary = true` only for the active cutaway faceplate so texture uploads never exhaust memory during MP4 mastering.
