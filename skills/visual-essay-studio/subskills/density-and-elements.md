# Sub-Skill: Law of Density × Sparsity, `surface_finish` Shaders & Modular Elements

Achieve museum-plate restraint by isolating one dense 3D specimen over tranquil matte ground via `src/contracts/element-bus.js` (`sdk/js/bus-runtime.js`), cleanly separating **Layer 1 pixel-budget invariants**, **Layer 2 Mode B `surface_finish` shaders**, and **Layer 3 named preset skins**.

## 1. Layer 1 · Universal Pre-Code Pixel-Budget Equation & Rigid Invariants
Solve `field.share` (`58%–74%`, satisfying `calm_ground_ratio >= 0.55`) and `accent.share` (`<= 2.0%`) arithmetically **before** spawning a browser:
$$\text{field.share} \approx \text{horizonRatio} - \text{silhouetteShare} - \text{domInkShare}$$
- Example (`horizonRatio = 0.81` → `19%` `ground` datum): sizing the 3D apparatus to **`16%–20%` viewport silhouette** (verifiable in `< 0.4 s` via pure-Node Three.js `Raycaster` with `0` browsers) lands `field.share` at **`62%–68%`** on the first build.
- Keep DOM containers transparent over `var(--field)` — opaque `var(--paper)` stage cards steal `field.share` and fail `T51`.
- Maintain contrast `>= 4.5:1`, `0px` horizontal overflow (`1440×900` & `390×844`), `0` text overlaps, `THREE.NoColorSpace` on linear FBOs/masks, and deterministic `window.renderAt(t)` (`M50 <= 0.6`, `M51 = 0`).

## 2. Layer 2 · Mode B `surface_finish` Shader Contract (Default `architectural-matte`)
Select **one** `surface_finish` for Mode B — never force `8×8` Bayer stipple onto essays whose physical subject needs crisp architectural shading or a procedural field grid:
- **`architectural-matte` *(Default)***: Sunlit Lambert/matte `[0.62..0.96]` surfaces + `1px` crisp `var(--ink)` silhouette/crease outlines + opaque `4A` `p5.js` `CanvasTexture` faceplates (`THREE.NoColorSpace`, `toneMapped: false`).
- **`bayer-halftone`** (*e.g., **Braun / Ulm Bayer 8×8** / Scrolltide `Heliotrope` preset*): Out-of-Band Material-ID & Diegetic Screen FBO Contract eliminating muddy anti-aliased transition greys, Bayer-dithered text, and sRGB darkening:
  1. **Offscreen FBO (`sculptor_3d`)**: Render into an `RGBAFormat`, `NearestFilter`, `THREE.NoColorSpace` `WebGLRenderTarget` (`clearAlpha = 0`).
     - **Sunlit machined parts**: `MeshLambertMaterial` with `THREE.NoColorSpace` bright grayscale (`r === g === b` in **`[0.62..0.96]`**: `matFront 0.96`, `matPipe 0.86`, `matBevel 0.74`, `matSlot 0.62` — never soot-dark `< 0.60`).
     - **Single active locus mesh (`<= 1%` area)**: Unlit `MeshBasicMaterial` at raw `(1.0, 0.0, 1.0, THREE.NoColorSpace)`, `toneMapped: false`.
     - **Diegetic `4A` `p5.js` `THREE.CanvasTexture` faceplates**: Unlit `MeshBasicMaterial({ map: tex, toneMapped: false })` (`NoColorSpace`, `LinearFilter`, `generateMipmaps = false`) painted strictly with opaque `TOKENS.fboScreen` keys (`paper=#0000ff`, `ink=#00ff4d`, `field=#ff9900`, `accent=#ff00ff`).
  2. **Bayer + `1px` Drafting + Diegetic Color-Key Shader (`shader_printmaker`)**: Pass `uInk`, `uPaper`, `uField`, `uAccent` as `THREE.NoColorSpace` uniforms (`toneMapped: false`):
     - **Outside silhouette (`center.a < 0.08 && maxNeighborAlpha < 0.25`)**: `vec4(0.0)` when frozen (`?p=`).
     - **`1px` Drafting Outline & Screen Bezels**: `4`-neighbor `±1 px` kernel (`(center.a < 0.55 && maxNeighborAlpha >= 0.55) || touchesChroma || maxCreaseJump > 0.26`) → exact `vec4(uInk, 1.0)`.
     - **Chroma Channel (`isChromaTexel`: `max(rgb) - min(rgb) > 0.10`)**: Bypasses Bayer stipple completely! Classifies nearest Euclidean token among `{accent(1,0,1), ink(0,1,0.30)*0.42, field(1,0.60,0), paper(0,0,1)}` with `if (c.g > 0.34 && c.r < 0.36 && dInk < dAcc) -> uInk` so oblique 3D monospace typography renders razor-sharp.
     - **Grayscale 3D Interior (`8×8` Ordered Bayer)**: `center.g > bayer8x8 * 0.78 + 0.10` → exact `vec4(uPaper, 1.0)` else `vec4(uInk, 1.0)`.
     Every opaque pixel is mathematically guaranteed to be `uPaper`, `uInk`, `uField`, or `uAccent` (`T50`/`T51` zero-grey lock).
- **`field-grid`** (*e.g., **GridPlayground Field-Grid** preset*): Procedural dot/contour/hatch grid (`field-grid` recipe) whose node density, contour spacing, or vector angle couples deterministically to `window.renderAt(t)` and the primary physical variable.
- **`vector-cutaway`**: Flat-shaded orthographic/perspective CAD cross-section with `1px` structural outlines and opaque `4A` diegetic telemetry planes.

## 3. ElementBus & Single-Clock Contract (`sdk/js/bus-runtime.js`)

Import `createStudioBus` and `createElementBus` directly from `sdk/js/bus-runtime.js` (never copy-paste duplicate bus code into element modules):
- **`createStudioBus({ durationSec, onRender, onOrbit })`**: Exposes unified `window.renderAt(t)`, `window.__essay`, `window.__ESSAY__`, `?p=` / `?t=` / `?orbit=yaw,pitch` query hooks, and `window.__ready = true`.
- **`createElementBus(studioBus)`**: Provides `clock`, `tracking`, `lever`, `setAnchor(id, worldPos, worldNormal, meta)`, `projectAnchors(camera, w, h)`, and `getAllAnchors()`.
