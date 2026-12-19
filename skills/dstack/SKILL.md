---
name: dstack
description: 'Use when directing a visual essay, editorial poster, interactive 3D stage, product UI, or generative media piece in Antigravity. Combines visual-first exemplars, atomic code blocks, Nano Banana 3, Gemini Omni 1.2 Flash, Three.js 0.187.0 add-ons, and a harness-native evolutionary coding loop. Do not use for pure backend implementation or bug fixes without a visual deliverable (use pstack).'
metadata:
    author: visual-essay-studio
    version: 8.0.0
license: MIT
compatibility: "Python >=3.12 and Pillow. WebGL capture and DOM audits use Playwright + Chromium. Offline Three.js 0.187.0 + add-ons bundling uses Node >=20 (install via ./install.sh --with-runtime). Live 1P Google model calls (--backend gemini) require GEMINI_API_KEY."
---

# dstack v8.0 — Code-First, Visual-First Evolutionary Studio

Never start from prose checklists or blank boilerplate. Calibrate your eye visually on Turn 1, borrow orthogonal code blocks, dispatch parallel mutations using Antigravity's native subagents, and keep only what wins blind visual inspection.

## 1. Visual-First Calibration & Craft Routing (Turn 1)

Open [the Exemplar Shelf](exemplars/INDEX.jpg) with `view_file` before writing code or prompts. State your **Craft Tuple** (`Archetype × Cinematography Dial × Animation Craft` from [Craft Grammar](references/craft-grammar.md)) in one line, then borrow **2 to 3 orthogonal blocks** from `exemplars/blocks/`:

| Exemplar | Visual proof | Borrowable atomic block |
|---|---|---|
| 01 Reeded Glass Monolith | [01_reeded_monolith.jpg](exemplars/01_reeded_monolith.jpg) | [reeded-glass-pom.glsl.js](exemplars/blocks/reeded-glass-pom.glsl.js) |
| 02 Omni Loop + Rain Relight | [02_nocturne_rain.jpg](exemplars/02_nocturne_rain.jpg) | [omni-video-relief.js](exemplars/blocks/omni-video-relief.js) |
| 03 Normal-Wrapped Caustics | [03_submerged_caustics.jpg](exemplars/03_submerged_caustics.jpg) | [caustics-and-fresnel.glsl.js](exemplars/blocks/caustics-and-fresnel.glsl.js) |
| 04 Kintsugi Metallic Fresnel | [04_kintsugi_fresnel.jpg](exemplars/04_kintsugi_fresnel.jpg) | [studio-rect-lights-and-lines.js](exemplars/blocks/studio-rect-lights-and-lines.js) |
| 05 SVG-Layer 3D Extrude | [05_svg_extrude_studio.jpg](exemplars/05_svg_extrude_studio.jpg) | [svg-extrude-3d.js](exemplars/blocks/svg-extrude-3d.js) |
| 06 35mm Optical Rig | [06_deadpan_35mm.jpg](exemplars/06_deadpan_35mm.jpg) | [optical-rig-shoot.sh](exemplars/blocks/optical-rig-shoot.sh) |
| 07 Tactile Investigative Atlas | [07_tactile_atlas.jpg](exemplars/07_tactile_atlas.jpg) | [tactile-atlas-stage.js](exemplars/blocks/tactile-atlas-stage.js) |
| 08 Archival 35mm Cinema | [08_archival_cinema.jpg](exemplars/08_archival_cinema.jpg) | [motion-craft-timing.js](exemplars/blocks/motion-craft-timing.js) |

## 2. The Atomic Repetitive Evolutionary Loop

Use Antigravity's native harness (`view_file`, `invoke_subagent` / `/swarm`, direct code edits, `git` keep/revert) instead of bespoke Python orchestration wrappers. See [Evolution Loop](references/evolution-loop.md) and [Craft Grammar](references/craft-grammar.md).

1. **Borrow & Route:** Inspect [INDEX.jpg](exemplars/INDEX.jpg), commit to one Craft Tuple (`tactile-atlas`, `geometric-proof`, `cut-paper-cinema`, `ink-on-rag`, `kinetic-miniature`, or `optical-cinema` + cinematography dial + animation cadence), and read 2–3 blocks in `exemplars/blocks/`.
2. **Dispatch (Parallel Mutation + Mandatory Wildcard):** Launch 2–3 independent variants in parallel (`invoke_subagent` or parallel shoots), each mutating structure in **code + shader + NB3/Omni media**. At least one variant MUST be a **Wildcard** rejecting the default dark-void card grid (e.g., high-key tactile paper, cut-out, or continuous geometric proof).
3. **Capture & Blind Anti-Slop Select:** Render every variant at delivery size (desktop + mobile + `+32°/+16°` 3D orbit) in headless Chromium. Pass anonymized renders (`dstack_cli.py blind-pack`) to a fresh-context `research` subagent inspecting ONLY the images with `view_file`. Enforce the **Tier-1 Anti-Slop Auto-Veto** (reject rounded dark SaaS KPI cards, flat untextured vectors, linear PowerPoint motion, two-world film/HTML seams, and explanatory HUD clutter), pick one winner, and name one concrete trait to graft from a runner-up.
4. **Crossover & Keep/Revert:** Edit source directly (or run `dstack_cli.py refine` / `dstack_cli.py omni --previous-interaction-id`) to graft the winning trait. Re-capture, check Tier-0 gates (`contrast`, `dom-audit`, `pixel-diff`), inspect visually, keep via `git` only on a real visible gain, and repeat.

## 3. Four-Engine Interplay Matrix

Keep typography, controls, camera, layout, and shaders **editable in code**. Call generative models strictly for physical surfaces, optical photography, layered vectors, and coherent motion:

- **Nano Banana 3 (`darkroom`):** `shoot` (optical rig `<180`-word prompts + `--sref` chords), `refine` (stateful edit loop), `perceive` (pixel-aligned `depth`, `normals`, `segment`), `decompose` (`L0` de-occluded + `L1..LN` RGBA), `svg-layer --extrude-ready` (named `<g>` contours for Three.js `SVGLoader`), `film-finish` (deterministic 35mm halation/grain), `finish-audit`. See [Darkroom & Omni](references/darkroom-and-omni.md).
- **Gemini Omni 1.2 Flash (`stage`):** `omni` (`720p`/`1080p`/`4k`, `16:9` & `9:16`, `3..15s`, `--first-frame` + `--seamless-loop` for zero-ghosting native loops mapped onto Three.js `VideoTexture`, `--image` R2V up to 6 refs, `--video-reference`, `--extend` up to `30s`, `--previous-interaction-id` turn-by-turn edits, native audio preserved by default).
- **Three.js `0.187.0` Offline Add-Ons (`dstack_cli.py bundle`):** Zero-CDN offline bundling of `SVGLoader` + `ExtrudeGeometry`, `Line2`/`LineGeometry`/`LineMaterial`, `RectAreaLightUniformsLib`, `RoomEnvironment`, `LightProbeGenerator`, `GroundedSkybox`, `Reflector`, `Water2`, `LUTCubeLoader`/`LUTPass`, `EffectComposer`/`UnrealBloomPass`/`HalftonePass`, and `MeshPhysicalMaterial` (`transmission`, `ior`, `thickness`, `dispersion`). See [Three.js Interplay](references/threejs-interplay.md).
- **Deterministic Physics & Temporal Checks (`checks`):** `contrast`, `pixel-audit`, `pixel-diff`, `dom-audit --responsive --a11y`, `safe-zone`, `crop-cell`, `video-qa` (H.264 BT.709 VUI vs container, grain-immune tempo, flash/cadence, audio cue sync). See [Checks & Stage](references/checks-and-stage.md).
- **Offline Review Rooms (`review`) & Audio-Flex (`stage`):** `script-rehearse` (`.srt`/`edit.json` pre-render rehearsal), `motion-pair` (frame-aligned ROI diff + `--blind`), `listen-room` (LUFS-matched A/B + mono + SFX solo), and `audio-flex` (causal 400Hz spring curves for [audio-flex-driver.js](exemplars/blocks/audio-flex-driver.js), [depth-front-and-spill.glsl.js](exemplars/blocks/depth-front-and-spill.glsl.js), and [kinetic-type-continuity.js](exemplars/blocks/kinetic-type-continuity.js)).
- **Multimodal AestheticsDB (`aesthetics`):** LanceDB style universe (`text_vec` + `image_vec` RRF, anti-slop MMR, CIE Lab harmony, `--away-from-image`/`--avoid-hex` competitive repulsion, closed-loop Elo `aesthetics-vote`, NB2-Lite `aesthetics-verify` transfer fidelity, multimodal `--attach-refs` NB3 payloads, Helium `aesthetics-inbox`/`aesthetics-harvest`, 2D `aesthetics-atlas`, and open Parquet/Lance `aesthetics-sync` pull/publish).

## 4. Lean CLI Surface (44 Deterministic Primitives)

Run `python3 scripts/dstack_cli.py --help` from the installed skill. Every command prints JSON and exits `0` on pass, `1` on check fail, `2` on input/usage error.

| Group | Commands |
|---|---|
| Darkroom (12) | `shoot`, `refine`, `dna`, `perceive`, `decompose`, `svg-layer`, `rebake`, `film-finish`, `finish-audit`, `matte`, `relief`, `sandwich` |
| Stage (8) | `omni`, `bundle`, `world-media`, `portal-bundle`, `cinema-scaffold`, `cinema-bundle`, `cinema-qa`, `audio-flex` |
| Checks (7) | `contrast`, `pixel-audit`, `pixel-diff`, `safe-zone`, `crop-cell`, `dom-audit`, `video-qa` |
| Review (8) | `comp-sheet`, `blind-pack`, `grade-ab`, `lint-critique`, `diversity-check`, `script-rehearse`, `motion-pair`, `listen-room` |
| Aesthetics (9) | `aesthetics-search`, `aesthetics-compile`, `aesthetics-vote`, `aesthetics-verify`, `aesthetics-inbox`, `aesthetics-harvest`, `aesthetics-atlas`, `aesthetics-sources`, `aesthetics-sync` |

## 5. Sibling Skills & Gotchas

- **3D Essay / Film Exports:** `visual-essay` (project specs) and `visual-essay-studio` (`window.renderAt(t)` / `window.__essay` playback clock).
- **WebGL Performance:** Pause `requestAnimationFrame` when settled/paused and respect `prefers-reduced-motion` so interactive canvases stay snappy on headless SwiftShader and mobile.
- **Spend & Transparency:** `--backend` defaults to `local` (offline). Passing `--backend gemini` (or `svg-layer` / `rebake`) calls live 1P Google endpoints; record model + usage receipts.
- **Tier 0 Is Non-Negotiable:** Never ship console/WebGL errors, horizontal overflow (`1440px` / `390px`), overlapping text (`dom-audit`), or contrast `< 4.5:1` (`contrast`).
