---
name: dstack
description: 'Use when directing a visual essay, editorial poster, interactive 3D stage, product UI, launch video edit, or generative media piece in Antigravity. Combines visual-first exemplars, atomic code blocks, sound-on editing craft distillation, Nano Banana 3, Gemini Omni 1.2 Flash, Three.js 0.187.0 add-ons, and a harness-native evolutionary loop. Do not use for pure backend implementation or bug fixes without a visual deliverable (use pstack).'
metadata:
    author: visual-essay-studio
    version: 8.2.0
license: MIT
compatibility: "Python >=3.12 and Pillow. WebGL capture and DOM audits use Playwright + Chromium. Offline Three.js 0.187.0 + add-ons bundling uses Node >=20 (install via ./install.sh --with-runtime). Live 1P Google model calls (--backend gemini) require GEMINI_API_KEY."
---

# dstack v8.2 — Code-First, Visual-First Evolutionary Studio

Never start from prose checklists or blank boilerplate. Calibrate your eye visually on Turn 1, anchor product/editorial craft in the [24-Lineage Design Sensibilities Canon](references/design-sensibilities.md) and time-based cuts in [Editing Craft & Cut-Seam Study](references/editing-craft.md), borrow orthogonal code blocks, dispatch parallel mutations via native subagents, and keep only what wins blind visual inspection and deterministic gates.

## 1. Visual-First Calibration & Craft Routing (Turn 1)

Open [the Exemplar Shelf](exemplars/INDEX.jpg) with `view_file` before writing code or prompts. State your **Craft Tuple** (`Archetype × Dial/Chord × Motion Craft` from [Craft Grammar](references/craft-grammar.md) and [Design Sensibilities](references/design-sensibilities.md)) in one line, then borrow **2 to 3 orthogonal blocks** from `exemplars/blocks/`:

| Exemplar / Craft Block | Lineage / Visual proof | Borrowable atomic block |
|---|---|---|
| 01 Reeded Glass Monolith | [01_reeded_monolith.jpg](exemplars/01_reeded_monolith.jpg) | [reeded-glass-pom.glsl.js](exemplars/blocks/reeded-glass-pom.glsl.js) |
| 02 Omni Loop + Rain Relight | [02_nocturne_rain.jpg](exemplars/02_nocturne_rain.jpg) | [omni-video-relief.js](exemplars/blocks/omni-video-relief.js) |
| 03 Normal-Wrapped Caustics | [03_submerged_caustics.jpg](exemplars/03_submerged_caustics.jpg) | [caustics-and-fresnel.glsl.js](exemplars/blocks/caustics-and-fresnel.glsl.js) |
| 04 Kintsugi Metallic Fresnel | [04_kintsugi_fresnel.jpg](exemplars/04_kintsugi_fresnel.jpg) | [studio-rect-lights-and-lines.js](exemplars/blocks/studio-rect-lights-and-lines.js) |
| 05 SVG-Layer 3D Extrude | [05_svg_extrude_studio.jpg](exemplars/05_svg_extrude_studio.jpg) | [svg-extrude-3d.js](exemplars/blocks/svg-extrude-3d.js) |
| 06 35mm Optical Rig | [06_deadpan_35mm.jpg](exemplars/06_deadpan_35mm.jpg) | [optical-rig-shoot.sh](exemplars/blocks/optical-rig-shoot.sh) |
| 07 Tactile Investigative Atlas | [07_tactile_atlas.jpg](exemplars/07_tactile_atlas.jpg) | [tactile-atlas-stage.js](exemplars/blocks/tactile-atlas-stage.js) |
| 08 Archival 35mm Cinema | [08_archival_cinema.jpg](exemplars/08_archival_cinema.jpg) | [motion-craft-timing.js](exemplars/blocks/motion-craft-timing.js) |
| 09 Swiss Grid & Relational Chords | Müller-Brockmann · Bringhurst · Albers · Wada · Rams · SBB · Hara | [swiss-typographic-tokens.css](exemplars/blocks/swiss-typographic-tokens.css) |
| 10 Fluid UI Physics & Motion | WWDC 2018 Fluid Interfaces · Emil Kowalski AI for UI | [fluid-ui-motion.js](exemplars/blocks/fluid-ui-motion.js) |
| 11 Keyboard & Live Direct Surface | Linear · Apple HIG · Norman · Krug · Bret Victor · TE | [keyboard-command-surface.js](exemplars/blocks/keyboard-command-surface.js) |
| 12 Tufte Data & Schematic Micro | Edward Tufte · Vignelli Subway · Bloomberg · Susan Kare | [tufte-data-micro.js](exemplars/blocks/tufte-data-micro.js) |

## 2. The Atomic Repetitive Evolutionary Loop

Use Antigravity's native harness (`view_file`, `invoke_subagent` / `/swarm`, direct code edits, `git` keep/revert) instead of bespoke Python orchestration wrappers. See [Evolution Loop](references/evolution-loop.md), [Craft Grammar](references/craft-grammar.md), and [Design Sensibilities](references/design-sensibilities.md).

1. **Borrow & Route:** Inspect [INDEX.jpg](exemplars/INDEX.jpg), commit to one Craft Tuple (`tactile-atlas`, `geometric-proof`, `cut-paper-cinema`, `ink-on-rag`, `kinetic-miniature`, `optical-cinema`, `swiss-editorial`, `braun-instrument`, `tufte-analytical`, `bloomberg-dense`, `linear-command`, `stripe-progressive`), and read 2–3 blocks in `exemplars/blocks/`.
2. **Dispatch (Parallel Mutation + Mandatory Wildcard):** Launch 2–3 structurally distinct variants in parallel (`invoke_subagent` or parallel shoots). At least one variant MUST be a **Wildcard** rejecting dark-void rounded-card defaults (e.g., high-key Wada/Hara paper, Rams/SBB instrument, or geometric proof).
3. **Capture & Blind Anti-Slop Select:** Render every variant at delivery size (desktop + mobile + `+32°/+16°` 3D orbit) in headless Chromium. Pass anonymized renders (`dstack_cli.py blind-pack`) to a fresh-context `research` subagent inspecting ONLY the images with `view_file`. Enforce the **Tier-1 Anti-Slop Auto-Veto** (reject dark SaaS card soup, nested border clutter, sterile vectors, `scale(0)`/linear/`ease-in` motion, uncalibrated prose width/non-tabular digits, chartjunk legends, missing signifiers, and two-world film/HTML seams), articulate *why* one slot wins (`lint-critique --unslop`), and name one trait to graft.
4. **Crossover & Keep/Revert:** Graft the winning trait in code (or `dstack_cli.py refine` / `omni --previous-interaction-id`). Verify Tier-0 + craft gates (`contrast`, `dom-audit --responsive --a11y --craft`, `pixel-audit`, `pixel-diff`), inspect visually, keep via `git` only on a real visible or ergonomic gain, and repeat.

## 3. Four-Engine Interplay & Editing Craft Matrix

Keep typography, grids, controls, motion curves, camera, and shaders **editable in code**. Call generative models strictly for physical surfaces, optical photography, layered vectors, sound-on reference study, and coherent motion:

- **Nano Banana 3 (`darkroom`):** `shoot` (`<180`-word optical prompts + `--sref` chords), `refine`, `perceive` (`depth`/`normals`/`segment`), `decompose`, `svg-layer --extrude-ready`, `film-finish`, `finish-audit`. See [Darkroom & Omni](references/darkroom-and-omni.md).
- **Gemini Omni 1.2 Flash (`stage`):** `omni` (`720p`/`1080p`/`4k`, `16:9`/`9:16`, `3..15s`, `--first-frame` + `--seamless-loop`, R2V `--image`/`--video-reference`, `--extend` to `30s`, `--previous-interaction-id`).
- **Three.js `0.187.0` Offline Add-Ons (`dstack_cli.py bundle`):** Zero-CDN `SVGLoader` + `ExtrudeGeometry`, `Line2`, `RectAreaLightUniformsLib`, `RoomEnvironment`, `Reflector`, `Water2`, `LUTPass`, `EffectComposer`. See [Three.js Interplay](references/threejs-interplay.md).
- **Deterministic Physics, Craft & Temporal Checks (`checks`):** `contrast`, `pixel-audit`, `pixel-diff`, `dom-audit --responsive --a11y --craft`, `safe-zone`, `crop-cell`, `video-qa` (Rec.709 VUI, tempo, flash/cadence, audio sync), and `edit-audit` (zero-pause turns, flat cadence, cut-seam pulls). See [Checks & Stage](references/checks-and-stage.md).
- **Review Rooms, Sound-On Editing Study & Audio-Flex (`review`/`stage`):** `script-rehearse`, `motion-pair`, `listen-room`, `edit-study` (watch reference links/clips with sound on, flag unopened links, compare both sides of each cut, and compile a reusable editing skill via `--emit-skill` + `--out-room`; see [Editing Craft](references/editing-craft.md)), and `audio-flex` ([audio-flex-driver.js](exemplars/blocks/audio-flex-driver.js), [depth-front-and-spill.glsl.js](exemplars/blocks/depth-front-and-spill.glsl.js), [kinetic-type-continuity.js](exemplars/blocks/kinetic-type-continuity.js)).
- **Multimodal AestheticsDB (`aesthetics`):** LanceDB style universe (`text_vec` + `image_vec` RRF, anti-slop MMR, Lab harmony, repulsion, Elo `aesthetics-vote`, `aesthetics-verify`, `aesthetics-inbox`/`aesthetics-harvest`, `aesthetics-atlas`, `aesthetics-sync`).

## 4. Lean CLI Surface (46 Deterministic Primitives)

Run `python3 scripts/dstack_cli.py --help` from the installed skill. Every command prints JSON and exits `0` on pass, `1` on check fail, `2` on input/usage error.

| Group | Commands |
|---|---|
| Darkroom (12) | `shoot`, `refine`, `dna`, `perceive`, `decompose`, `svg-layer`, `rebake`, `film-finish`, `finish-audit`, `matte`, `relief`, `sandwich` |
| Stage (8) | `omni`, `bundle`, `world-media`, `portal-bundle`, `cinema-scaffold`, `cinema-bundle`, `cinema-qa`, `audio-flex` |
| Checks (8) | `contrast`, `pixel-audit`, `pixel-diff`, `safe-zone`, `crop-cell`, `dom-audit`, `video-qa`, `edit-audit` |
| Review (9) | `comp-sheet`, `blind-pack`, `grade-ab`, `lint-critique`, `diversity-check`, `script-rehearse`, `motion-pair`, `listen-room`, `edit-study` |
| Aesthetics (9) | `aesthetics-search`, `aesthetics-compile`, `aesthetics-vote`, `aesthetics-verify`, `aesthetics-inbox`, `aesthetics-harvest`, `aesthetics-atlas`, `aesthetics-sources`, `aesthetics-sync` |

## 5. Sibling Skills & Gotchas

- **3D Essay / Film Exports:** `visual-essay` (project specs) and `visual-essay-studio` (`window.renderAt(t)` / `window.__essay` playback clock).
- **WebGL & Motion Ergonomics:** Pause `requestAnimationFrame` when settled; never animate high-frequency/keyboard actions (`>100x/day`); keep UI transitions `<300ms` with custom `ease-out`, never `scale(0)`, and respect `prefers-reduced-motion`.
- **Spend & Transparency:** `--backend` defaults to `local`. Passing `--backend gemini` (or `svg-layer` / `rebake`) calls live 1P Google endpoints; record model + usage receipts.
- **Tier 0 Is Non-Negotiable:** Never ship console/WebGL errors, horizontal overflow (`1440px`/`390px`), overlapping text (`dom-audit`), stripped `:focus-visible` outlines, or contrast `< 4.5:1` (`contrast`).
