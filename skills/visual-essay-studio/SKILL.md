---
name: visual-essay-studio
description: Design, build, measure, and export interactive 3D/2D visual essays via an open 4-Axis Composable Operator Grammar (Source Matter, Transform/Craft Lenses, Subject-Derived Substrate & Light, Temporal Grammar) with fast-path Mode A/B/C shortcuts, 10 public-domain archives, geometric match-cuts, and deterministic Director's Cut MP4s via 1P Google generative media. Use when creating scroll-driven or orbit-explorable visual essays, 3D diorama worlds, mechanical explainers, or archival/photo-to-distillation essays. Do not use for pure 4-spec Three.js scaffolding (defer to visual-essay), standalone brand/marketing web apps (defer to web-app-development), or single static images without essay framing (defer to essay-gemini-art-director).
metadata:
    author: visual-essay-studio
    version: 8.3.0
license: MIT
compatibility: "Requires Node.js >=22, Python >=3.12 with Pillow and Playwright/Chromium. Optional: ffmpeg/ffprobe for MP4 encoding and motion/audio gates."
---
# Visual Essay Studio (`v8.3.0`)

Curiosity-driven, open visual essay studio using **1P Google generative media ONLY** (`Nano Banana 3` [`gemini-nano-banana-3`] primary + `Pro / 2 Lite`, `Gemini Omni Flash`, `Veo 3.1`, `Lyria`) paired with sibling `dstack` Optical Darkroom (`decompose`, `svg-layer`, `sandwich --optical-pass`, final-stage `rebake`). Treat **Mode A / B / C** as fast-path shortcuts—never walls—atop a **4-Axis Composable Operator Grammar** where `custom(...)` and cross-operator hybrids are first-class:
1. **Source Matter**: `sculpted-3d` · `simulation` · `archival-pd` (`bin/vstudio archives`) · `open-photo` · `typographic-silence` · `custom(...)`
2. **Transform / Craft Operator (SDK Lenses)**: `tactile-pbr-relief` · `in-situ-cutaway` (`4A`) · `two-register-duality` (`@maercihh`) · `scalar-field-quantize` (`field-grid`) · `geometric-anchor-match-cut` (`bin/vstudio match-cut`) · `ordered-dither-print` (`Bayer`) · `custom(...)`
3. **Substrate & Light Physics**: Derived from the subject's own material culture (cyanotype, sumi ink, darkroom contact sheet, oscilloscope phosphor, etched brass, rag paper, nocturnal obsidian) — never forced from 6 fixed hex palettes.
4. **Temporal Grammar**: `scroll-choreography` · `orbit-explore` · `rhythmic-match-cut` · `playable-counterfactual` · `ambient-loop`.
- **Fast-Path Shortcuts & Hybrids**: **Mode A** (`sculpted-3d` + `tactile-pbr-relief` + `+32°/+16°` orbit proof), **Mode B** (4-spec DAG + `mechanisms.md` + `in-situ-cutaway` `p5.js` + `K52`), **Mode C** (10 PD archives / open photos + `Gemini Omni` + NB 3 `decompose` / native `RGBA` + 7 archetypes incl. `archival-match-cut` + `O1–O6`). Actively compose hybrids (e.g., `archival-pd` + `geometric-anchor-match-cut` + `scalar-field-quantize`).

## Tier 0 Physics vs. Tier 1 Craft Defaults (Zero Slop, Zero Preset Prison)
- **Tier 0 · Unbreakable Physics (Never Override)**: `0` console/page errors, `0` broken assets, `0px` horizontal overflow (`1440×900` & `390×844`), `>= 4.5:1` readable text contrast (`dstack_cli.py contrast`), `0` accidental text overlaps, `100%` deterministic clock (`window.renderAt(t)`, `M50 <= 0.6`), verified licenses/provenance.
- **Tier 1 · Editorial Craft Defaults (Overridable With Declared Contract)**: `calm_ground_ratio >= 0.55`, `accent <= 2%`, `50/50` split, matte roughness, quiet `2–4` word serif caps. Break any Tier 1 default (e.g., high-chroma Riso zine, Constructivist poster, dense cockpit telemetry) **only** by declaring a falsifiable replacement invariant in `taste.md` (`override: accent_cap -> duotone_balance [35%..45%]`) verified via `dstack_cli.py pixel-audit --override ...` & `pixel-court`.
- **Optional Preset Skins (`e.g.`)**: *wool-felt diorama*, *Braun/Ulm Bayer 8×8*, *@maercihh Cotton Diptych*, *Field-Grid* — composable lenses, never mandatory skins.

## Golden Path (Wave 0 -> Wave 3) & Sibling `dstack`
1. **Wave 0 · Doctor & Mandatory Subject Epistemology Probe**: Run `bin/vstudio doctor`, then answer before picking any aesthetic: *(1) How did practitioners historically see, record, or measure this subject? (2) What is its native surface, light source, and failure mode? (3) What real public-domain artifacts exist for it (`bin/vstudio archives`)? (4) Which 1–2 SDK craft lenses amplify that native visual culture rather than overwriting it?* Lock 4-axis operators, PBR maps, 4-spec DAG (`essay validate/compile`), or `photo_reading.json`.
2. **Wave 0.5 · Divergence Quota Fork (`W0.5_VISUAL_FORK`)**: Every 3-candidate `visual_option_lab.html` (`<agent-embed>`) / `dstack_cli.py comp-sheet` MUST span **A · Native Proven**, **B · Cross-Operator Hybrid**, and **C · Uncharted Wildcard** (banned from named presets), competing on objective pixels via `blind-pack` + `pixel-court` (`lint-critique`, `pixel-audit`, `contrast`, `diversity-check`) + `ask_question`.
3. **Wave 1 · Contract & Parallel Fan-Out (`0` Browsers)**: Compile `agents/*.md` (`bin/vstudio agents compile`) -> `define_subagent`, wire `sdk/js/bus-runtime.js` (`window.renderAt(t)` + `window.__essay`), and launch disjoint workers in one `invoke_subagent` batch.
4. **Wave 2 & 3 · QA, Director's Cut MP4 & Watch**: Pass `verify-contract`, `qa` (`--orbit 32,16` for 3D), `seek-gate`, `essay gate/measure` / `overlay audit` / `match-cut` + `blind_eye_reviewer`, then `beat-grid` + `soundtrack` + `render-mp4` + `motion-gate` + `audio-gate` and watch the `.mp4` via `view_file`.

## Native Code Execution SDK & Unified CLI
- **Unified CLI**: `bin/vstudio {doctor|archives|match-cut|aesthetics|engines|kits|tactics|scaffold|materials|overlay|essay|verify-contract|qa|seek-gate|beat-grid|soundtrack|render-mp4|motion-gate|audio-gate|agents}`
- **1-Turn Batch Python SDK (`ctx py`)**: `PYTHONPATH=$SKILL/sdk/python python3 -B -c "from visual_essay_sdk import overlays, materials, qa, cinema, audio, contracts, agents; print(contracts.doctor()['ok'])"`
- **Sibling `dstack` 3D Cinema Interop**: `dstack_cli.py cinema-bundle` natively implements `window.renderAt(t)` + `window.__essay` + `data-essay-ready="1"`, so `bin/vstudio verify-contract`, `seek-gate`, `qa --orbit 32,16`, and `render-mp4` work directly on `dstack` Zero-Chrome 3D Cinema presentations.

## Gotchas
1. **Single Master Clock**: Wire every 3D, `p5.js`, archival match-cut, GSAP, and DOM layer to `sdk/js/bus-runtime.js` (`window.renderAt(t)` + `window.__essay`) so `?p=` seeks and MP4 renders are `100%` deterministic.
2. **Probe Before Presets**: Never slap wool-felt, Ulm Bayer, or warm-ivory cotton onto a subject before running the Subject Epistemology Probe; always keep Tier 0 unbreakable and verify Tier 1 overrides with `dstack_cli.py pixel-audit --override`.
3. **Compiled Subagents & Remote-Safe Previews**: Run `bin/vstudio agents compile` before `define_subagent`; deliver labs/essays via `generative_ui` `<agent-embed src="file://...">` or `.html` artifacts (never remote `localhost`).
4. **Check `ffmpeg` & `THREE.NoColorSpace`**: Run `bin/vstudio doctor` in Wave 0; set `THREE.NoColorSpace` on Sobel normal/roughness maps and `(1,0,1)` offscreen FBOs (`SRGBColorSpace` on albedos/renderers only).

## Progressive Disclosure Sub-Skills (`get_skill_resources`)
| Sub-Skill (`subskills/...`) | When to Load | Real `bin/vstudio` Command |
|---|---|---|
| `subskills/metaphor-and-worlds.md` | Wave 0 Subject Epistemology Probe, 4-Axis operators, substrates & overrides | `bin/vstudio aesthetics` · `bin/vstudio archives` |
| `subskills/visual-option-interrogation.md` | `W0.5_VISUAL_FORK` Divergence Quota (A/B/Wildcard C) & `dstack comp-sheet` | `dstack_cli.py comp-sheet` · `diversity-check` |
| `subskills/open-web-photo-overlays.md` | 10 PD archives, 7 Mode C archetypes (`archival-match-cut`), `Gemini Omni` & `O1–O6` | `bin/vstudio archives` · `match-cut` · `overlay` |
| `subskills/cinema-framing-and-multiplane.md` | Mode A 3D dioramas, `medium` axis, PBR swatches & orbit-proof framing | `bin/vstudio materials` · `bin/vstudio qa --orbit 32,16` |
| `subskills/explainer-syllogism-and-narration.md` | Mode B `mechanisms.md`, `surface_finish` & `K52` Break-It counterfactuals | `bin/vstudio essay [validate\|compile\|gate]` |
| `subskills/p5-data-microscope.md` | Mode B `p5.js` `src/lenses/lens_*.js` faceplates | `bin/vstudio engines --pillar graphics` |
| `subskills/density-and-elements.md` | Mode B `surface_finish` FBO/grid shaders & `bus-runtime.js` wiring | `bin/vstudio scaffold` · `bin/vstudio verify-contract` |
| `subskills/agent-team-dag.md` | Wave 0–3 parallel fan-out & `ctx_tier` routing | `bin/vstudio agents [list\|compile\|ctx-route]` |
| `subskills/six-pillar-engines.md` | Selecting 3D, spring, math, video, 2D, or timeline engines | `bin/vstudio engines` |
| `subskills/numbers-and-springs.md` | Translating adjectives to $\zeta$ springs & `localP <= 0.38` timing | `bin/vstudio beat-grid` · `bin/vstudio soundtrack` |
| `subskills/spatial-type-and-gestures.md` | Computed Z-split clearance, pin gutters & zero-hex CSS tokens | `bin/vstudio verify-contract .` |
| `subskills/video-mastering-and-qa.md` | Final QA stills, `render-mp4` and motion/audio gates | `bin/vstudio render-mp4` · `motion-gate` · `audio-gate` |