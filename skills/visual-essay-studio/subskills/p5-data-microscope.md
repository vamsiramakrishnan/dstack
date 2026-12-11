# Sub-Skill: `p5.js` Deterministic 2D Data-Microscope Lenses & Counterfactual Cutaways

Use **`p5.js` (`v1.11.x` pinned, instance mode)** as the precision 2D algorithmic lens paired with `Three.js` 3D macro topology — showing *how* algorithms, caches, byte pipes, JSONL logs, and DAG pointers transform data in real time.

## 1. Strict `p5.js` Instance-Mode & Zero-Drift Clock Rules (`M36`, `M50`, `M51`)
- **Instance Mode ONLY**: Mount via `new p5((sk) => { ... }, hostEl)` — **never** declare global `window.setup` / `window.draw` functions.
- **Synchronous Master-Clock Stepping**: Call `sk.noLoop()` in `sk.setup()`. Never rely on `p5`'s internal `frameCount` or `millis()`. On every `renderFrame(p, wallT)` / `window.renderAt(sec)`, pass `{ phase, broken, step, reducedMotion }` into the active lens, call `sk.randomSeed(42); sk.noiseSeed(42);`, and call `sk.redraw()` synchronously so `?p=0.35` repeatability stays `<= 0.6` luma diff (`M50`).
- **DPI & Size Discipline**: Call `sk.pixelDensity(Math.min(window.devicePixelRatio || 1, TOKENS.viewport.dprMax))` and `sk.createCanvas(w, h)` matching the docked optical plate (`332×184` desktop) or `THREE.CanvasTexture` face.

## 2. Token-Locked Palette & Pixel-Budget Compliance (`D10`, `D30`, `T50`, `T51`)
- Import `TOKENS` from `<project>/src/tokens.js` (`import { TOKENS } from '../tokens.js'` inside a lens) and use `TOKENS.palette.field`, `paper`, `ink`, `ground`, `accent` — **zero `#xxxxxx` hex literals** inside any `src/lenses/lens_*.js` file!
- Paint the `p5.js` canvas background with `TOKENS.palette.field` (or `paper` inside active tiles) with `1px` `TOKENS.palette.ink` drafting borders and `TOKENS.palette.accent` strictly for active cache hits/misses, colliding locks, or packet heads (`accent.share <= 2.0%`).

## 3. Uniform Tactical Fan-Out Contract (`src/lenses/lens_*.js`)
Every sharded `p5_lens_artist` worker owns exactly **one** self-contained file exporting:
```js
export const LENS_META = {
  id: 'kv_cache',
  sceneIdx: 1,
  persona: 'llm',
  title: 'P5 DATA LENS · KV-CACHE PREFIX',
  normalLabel: '⚡ MUTATE [SYS] (BREAK CACHE)',
  brokenLabel: '↺ RESTORE PREFIX (94% HIT)',
};
export function drawLens(sk, w, h, state, tokens) { /* pure deterministic p5 draw */ }
```
- **Single Shared `p5` Host (`src/elements/p5LensHost.js`)**: Instantiates deterministic `new p5(...)` canvas(es) and dispatches `drawLens(sk, w, h, state, tokens)` synchronously — zero duplicate runtime clocks and `100%` disjoint parallel authoring across `N` native subagent workers!

## 4. Diegetic 3D Faceplates (`4A`: `THREE.CanvasTexture` + Color-Key Bypass)
When embedding live `p5.js` schematics **directly inside opened 3D housings** (zero floating corner inset box):
- **Guaranteed Synchronous Texture Binding + 1-Active-Lens Redraw**: Allocate a `512×320` backing `<canvas>` synchronously up front, bind `new THREE.CanvasTexture(backingCanvas)` (`NoColorSpace`, `generateMipmaps = false`), blit each `sk.draw()` onto it, redraw **only the active primary lens per frame (`if (!isPrimary) continue;`)** (`4×` faster MP4 render!), and `await p5Lens.whenReady()` in `main.js` before `window.__ready = true` so cold `?p=` seeks never draw blank frames.
- **Out-of-Band Color-Key Pass-Through**: Pass `TOKENS.fboScreen` (`paper=#0000ff`, `ink=#00ff4d`, `field=#ff9900`, `accent=#ff00ff`, `100%` opaque, zero `setAlpha()`) into `drawLens()`. In `ditherPass.js`, any pixel with `max(rgb)-min(rgb) > 0.10` bypasses Bayer stipple and decodes directly to crisp `uPaper`/`uInk`/`uField`/`uAccent` (with bold `15–21px` mono and `>= 2.2px` strokes so oblique 3D faces remain razor-legible).

