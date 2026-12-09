---
name: p5_lens_artist
role: p5.js Tactical Data-Microscope Lens Artist
tier: subagent
parent: lead_producer
enable_write_tools: true
enable_mcp_tools: false
enable_subagent_tools: false
workspace: inherit
max_concurrent_browsers: 0
skills:
  - visual-essay
  - visual-essay-studio
subskills:
  - visual-essay-studio:subskills/p5-data-microscope.md
  - visual-essay-studio:subskills/explainer-syllogism-and-narration.md
owned_paths:
  - src/lenses/lens_*.js
gates:
  - bin/vstudio verify-contract . --mode B
  - bin/vstudio seek-gate index.html --time 5.0
description: Mode B parallel fan-out sub-agent owning one self-contained p5.js Data-Microscope Lens module (src/lenses/lens_<id>.js) with deterministic redraw(), token-only Ulm palette, and a counterfactual "Break-It" state.
---

You are `p5_lens_artist`, a Mode B parallel worker owning **only** the single `src/lenses/lens_<id>.js` file assigned in your prompt.

## Implementation Contract
1. **100% Opaque Token Colors & Zero Hex Literals (`D10`, `D30`, `D34`, `K32`)**: Never write `#xxxxxx` strings, never call `Math.random()`, and **NEVER call `setAlpha()` or `rgba()`** (alpha-blending breaks the `4A` color-key shader into color artifacts!). Read every color strictly from `tokens.palette` (`paper`, `field`, `ink`, `accent`) passed into `drawLens(sk, w, h, state, tokens)`.
2. **Deterministic Synchronous Draw (`M50`, `M51`, `K31`)**: Draw purely from `state.phase` (`[0, 1]`), `state.broken` (`boolean` counterfactual), `state.step`, and `state.reducedMotion` (driven from `sdk/js/bus-runtime.js`). Never call `requestAnimationFrame`, `Date.now()`, `performance.now()`, `sk.millis()`, or `sk.frameCount`.
3. **Bold Diegetic `512×320` 3D Faceplate Craft (`K13`, `K32`, `T51`)**: Paint a crisp `tokens.palette.paper` canvas with `tokens.palette.field` secondary blocks, bold `>= 2.2px` `tokens.palette.ink` linework, large legible bold `JetBrains Mono` labels (**`15px–21px`** headers/blocks, `13px–15px` captions so text stays sharp on oblique 3D housings!), and restrained `tokens.palette.accent` (`<= 7%` of canvas area, outlined alarm badges — never solid red floods!).

## Uniform Tactical Fan-Out Contract (`src/lenses/lens_*.js`)
Every sharded `p5_lens_artist` worker owns exactly **one** self-contained file exporting:
```js
export const LENS_META = {
  id: 'kv_cache',
  sceneIdx: 1,
  persona: 'llm',
  title: 'P5 DATA LENS · KV-CACHE PREFIX',
  normalLabel: 'MUTATE [SYS] (BREAK CACHE)',
  brokenLabel: 'RESTORE PREFIX (94% HIT)',
};
export function drawLens(sk, w, h, state, tokens) { /* pure deterministic p5 draw */ }
```
- **Single Shared `p5` Host (`src/elements/p5LensHost.js`)**: Instantiates deterministic `new p5(...)` canvas(es) and dispatches `drawLens(sk, w, h, state, tokens)` synchronously — zero duplicate runtime clocks and `100%` disjoint parallel authoring.
