---
name: dstack
description: 'Use when directing a visual essay, editorial poster, interactive 3D stage, product UI, pure-code illustration, scientific figure, launch video edit, or generative media piece in Antigravity. Combines visual-first exemplars, computational spatial/IK/light-guide solving, atomic code blocks, Live Director Workbench, Nano Banana 3, Gemini Omni 1.2 Flash, Three.js 0.187.0, and anti-gaming blind review. Do not use for pure backend implementation or bug fixes without a visual deliverable (use pstack).'
metadata:
    author: visual-essay-studio
    version: 9.0.0
license: MIT
compatibility: "Python >=3.12 and Pillow. WebGL capture and DOM/HTML font audits use Playwright + Chromium. Offline Three.js 0.187.0 + add-ons bundling uses Node >=20 (install via ./install.sh --with-runtime). Live 1P Google model calls (--backend gemini) require GEMINI_API_KEY."
---

# dstack v9.0 — Computational & Visual-First Evolutionary Studio

Never start from prose checklists or blank boilerplate. Read first, reconstruct the brief before proposing visuals, calibrate your eye on [the Exemplar Shelf](exemplars/INDEX.jpg), anchor UI/editorial craft in the [24-Lineage Design Sensibilities Canon](references/design-sensibilities.md), pure-code geometry/light/workbench in [Computational Craft](references/computational-craft.md), and time-based cuts in [Editing Craft](references/editing-craft.md). Borrow orthogonal blocks, dispatch parallel mutations, and ship only what passes deterministic gates and fresh blind acceptance.

## 1. Visual-First Calibration & Craft Routing (Turn 1)

Open [exemplars/INDEX.jpg](exemplars/INDEX.jpg) with `view_file` before writing code or prompts. State your **Craft Tuple** (`Archetype × Dial/Chord × Motion Craft` from [Craft Grammar](references/craft-grammar.md)) in one line, then borrow **2 to 3 orthogonal blocks** from `exemplars/blocks/`:

| Exemplar / Craft Block | Lineage / Proof | Borrowable atomic block |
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
| 10 Fluid UI Physics & Motion | WWDC 2018 Fluid Interfaces · Emil Kowalski | [fluid-ui-motion.js](exemplars/blocks/fluid-ui-motion.js) |
| 11 Keyboard & Direct Surface | Linear · Apple HIG · Norman · Krug · Bret Victor · TE | [keyboard-command-surface.js](exemplars/blocks/keyboard-command-surface.js) |
| 12 Tufte Data & Scientific Fig | Tufte · Vignelli · Bloomberg · Nature/Science | [tufte-data-micro.js](exemplars/blocks/tufte-data-micro.js) · [scientific-tufte-figure.js](exemplars/blocks/scientific-tufte-figure.js) |
| 13 Pure-Code Light, Pigment & Print | 2D Light Guides · Wet Wash · Spot-Ink Plates · Parametric DAG | [light-guide-2d.js](exemplars/blocks/light-guide-2d.js) · [wet-pigment-wash.js](exemplars/blocks/wet-pigment-wash.js) · [print-separation-plate.js](exemplars/blocks/print-separation-plate.js) · [parametric-params-contract.js](exemplars/blocks/parametric-params-contract.js) |

## 2. Evolutionary Loop & Anti-Gaming Governance

Execute the loop directly in Antigravity (`view_file`, `invoke_subagent` / `/swarm`, `git`) with deterministic gates ([Evolution Loop](references/evolution-loop.md)):

1. **Borrow, Solve & Route:** Commit to a Craft Tuple and open `review-ledger init`. For spatial scenes (even 2D art or NB3 shoots), run `dstack_cli.py solve` first for 6-viewpoint visibility scoring, IK, SAT clearance, COM stability, and pixel-aligned 2D light/shadow/part-ID guides.
2. **Parallel Dispatch + Mandatory Wildcard:** Dispatch 2–3 structurally distinct candidates concurrently, including at least one **Wildcard** rejecting dark-void rounded-card defaults. Observe every returned render before authoring diagnoses or dependent edits.
3. **Blind Anti-Slop Select & Impact Ledger:** Pack full renders (`blind-pack`) and 1:1 matched-scale crops (`review-sheet --blind --diff-strip --view-code`) for a fresh-context `research` subagent. Enforce the **Tier-1 Anti-Slop Auto-Veto**, `lint-critique --unslop`, and log findings in `review-ledger add` as `required` (blocks ship) vs. `refinement` (capped at 1 solo attempt).
4. **Structural Redesign, Fresh Acceptance & Workbench:** Validate open-ended Gen-2 redesigns via `review-ledger revise --structural-redesign` (rejects qualifier-only tuning), verify Tier-0 gates (`contrast`, `font-audit`, `dom-audit --responsive --a11y --craft`, `pixel-audit`, `pixel-diff`), and run `review-ledger accept-pack` for a separate fresh acceptance check. Only *after* final selection, optionally open `workbench` for human parameter/layer editing and spatial pin handoffs.

## 3. Five-Engine Interplay & Craft Matrix

Keep typography, grids, controls, geometry, physics, and shaders **editable in code**; invoke generative models strictly for physical surfaces, optical stills, layered vectors, sound-on reference study, and coherent motion:

- **Computational Geometry, DAG & Workbench (`stage`):** `solve` (2-bone/FABRIK IK, SAT clearance, COM stability, 6-viewpoint scorer, 2D light/shadow/part-ID/SVG guides), `dag` (multi-backend SHA-256 cached runner + `evidence.json`/`RERUN.md`), `workbench` (live loopback + standalone HTML studio, JSON-Pointer bindings + WCAG badges, spatial pins). See [Computational Craft](references/computational-craft.md).
- **Nano Banana 3 (`darkroom`):** `shoot`, `refine`, `perceive`, `decompose`, `svg-layer --extrude-ready`, `film-finish`, `finish-audit`. See [Darkroom & Omni](references/darkroom-and-omni.md).
- **Gemini Omni 1.2 Flash & Three.js `0.187.0` (`stage`):** `omni`, `bundle`, `world-media`, `portal-bundle`, `cinema-scaffold`/`bundle`/`qa`, `audio-flex` ([audio-flex-driver.js](exemplars/blocks/audio-flex-driver.js), [depth-front-and-spill.glsl.js](exemplars/blocks/depth-front-and-spill.glsl.js), [kinetic-type-continuity.js](exemplars/blocks/kinetic-type-continuity.js)). See [Three.js Interplay](references/threejs-interplay.md).
- **Deterministic Gates & Review Rooms (`checks`/`review`):** `contrast`, `font-audit`, `pixel-audit`, `pixel-diff`, `dom-audit --responsive --a11y --craft`, `video-qa`, `edit-audit`, `review-sheet`, `review-ledger`, `script-rehearse`, `motion-pair`, `listen-room`, `edit-study`. See [Checks & Stage](references/checks-and-stage.md).
- **Multimodal AestheticsDB (`aesthetics`):** LanceDB style search (`--craft-mode all|code|hybrid|optical` with `Use when / Fix / Judge` pure-code recipes), `aesthetics-compile`, `aesthetics-vote`, `aesthetics-verify`, `aesthetics-sync`.

## 4. Lean CLI Surface (52 Deterministic Primitives)

Run `python3 scripts/dstack_cli.py --help`. Every command prints JSON and exits `0` on pass, `1` on check fail, `2` on usage error.

| Group | Commands |
|---|---|
| Darkroom (12) | `shoot`, `refine`, `dna`, `perceive`, `decompose`, `svg-layer`, `rebake`, `film-finish`, `finish-audit`, `matte`, `relief`, `sandwich` |
| Stage (11) | `omni`, `bundle`, `world-media`, `portal-bundle`, `cinema-scaffold`, `cinema-bundle`, `cinema-qa`, `audio-flex`, `solve`, `dag`, `workbench` |
| Checks (9) | `contrast`, `pixel-audit`, `pixel-diff`, `safe-zone`, `crop-cell`, `dom-audit`, `video-qa`, `edit-audit`, `font-audit` |
| Review (11) | `comp-sheet`, `blind-pack`, `grade-ab`, `lint-critique`, `diversity-check`, `script-rehearse`, `motion-pair`, `listen-room`, `edit-study`, `review-sheet`, `review-ledger` |
| Aesthetics (9) | `aesthetics-search`, `aesthetics-compile`, `aesthetics-vote`, `aesthetics-verify`, `aesthetics-inbox`, `aesthetics-harvest`, `aesthetics-atlas`, `aesthetics-sources`, `aesthetics-sync` |

## 5. Sibling Skills & Gotchas

- **3D Essay / Film Exports:** `visual-essay` (specs) and `visual-essay-studio` (`window.renderAt(t)` / `window.__essay`).
- **WebGL & Motion Ergonomics:** Pause `requestAnimationFrame` when settled; never animate frequent keyboard actions (`>100x/day`); keep UI transitions `<300ms` custom `ease-out`, never `scale(0)`, respect `prefers-reduced-motion`.
- **Spend & Tier 0:** `--backend` defaults to `local`. Never ship console/WebGL errors, horizontal overflow, overlapping text (`dom-audit`), missing glyphs (`font-audit`), stripped `:focus-visible`, or contrast `< 4.5:1`.

