# Sub-Skill: Sharded Agent DAG, Parallel Native Subagent 3D World Fan-Out & `decisions.tsv`

Never funnel `5–9` complex 3D worlds or mechanical parts through one monolithic `2,500`-line agent, never cheat 3D exploration with flat static-image billboards, and **never let a single worker starve Wave 1**.

## 1. Breaking the Monolith: Parallel Native Subagent 3D Shards (`5×–6×` Faster, Richer Craft!)
Whether building **Mode A (Explorable Tactile 3D Story Worlds)** or **Mode B (Mechanical Explainers)**, shard 3D authoring across parallel agents that do not share files. Each file in `agents/` is the brief for one role (in Antigravity, `bin/vstudio agents compile <role>` turns one into the fields of a `define_subagent` call):

### Mode A · Explorable 3D Diorama Set-Builder Shards (`src/stages/stage*.js`)
- **Wave 0 (`worldData.js` + `materials.js` + `Nano Banana 3` Blueprints & PBR Swatches)**: `lead_producer` freezes world stage offsets (`cx`), shared 3D Catmull-Rom hero path, shared `Nano Banana 3` PBR craft material factory (`woolKnit`, `feltSage`, `feltOchre`, `terracottaClay`, `balsaWood`, `frostedIce`, `papierMache`, `pleatedOcean`, `brushedBrass`, `flutedGlass`), and uniform stage contract:
  `export function createStage(ctx) -> { group, interactables: [{ id, mesh, title, fact, focusPos, focusLookAt }], update(state) }`
- **Wave 1 (`N`-Way Parallel Native Set-Builders, `0` Browsers)**: Fan out `diorama_set_builder` workers (`src/stages/stage1_*.js` .. `src/stages/stageN_*.js`, `~220–320` lines each) **at the same time**! Each worker opens its assigned `Nano Banana 3` concept picture and sculpts **100% real, multi-sided, shadow-casting, orbit-proof 3D miniature architecture & animated elements** using the shared PBR craft library—never flat background posters!

### Mode B · Mechanical Part Shards (`src/parts/p*.js`)
- **Wave 0 (`mechanisms.md` + `src/contracts/part-contract.js`)**: `lead_producer` freezes each part's `matesTo` port, `local_bbox`, and uniform factory signature:
  `export function createPart(ctx) -> { group, ports, setCutaway(u), update(state, bus), drawLens2D(ctx2d, state) }`
- **Wave 1 (`N`-Way Parallel Native Part Builders, `0` Browsers)**: Fan out `part_sculptor` shards (`src/parts/p1_*.js` .. `src/parts/pN_*.js`), `p5_lens_artist`, `shader_printmaker`, `editorial_typographer`, and `sound_foley` at the same time.

## 2. Model Tiering & Parallel Latency Routing (`bin/vstudio agents ctx-route`)
When planning via `bin/vstudio agents ctx-route --mode A|B|C` (`ctx_tier` is `economy`, `standard` or `frontier`: pick the matching model of your agent):
| Pipeline Stage / Role | `ctx_tier` / Model Role | Why |
|---|---|---|
| **Wave 0 Architect, Style Bible & PBR Swatch Lock** (`worldData.js`, `materials.js`) | `frontier` (`lead_producer`, `model_hint: "inherit"`) | Locks visual craft, exact sampled pigments, shared `Nano Banana 3` PBR maps, and zero-collision stage spatial boundaries once up front. |
| **Wave 0.5 Visual Option Lab** (`visual_option_lab.html` + `ask_question`) | `standard` (+ `Nano Banana 2 Lite` / NB 3 `svg-layer` plates) | Generates `3` live interactive visual candidates per bottleneck delivered via `generative_ui` `<agent-embed>` or standalone `.html`. |
| **Wave 1 Parallel 3D Set-Builders / Part Shards** (`src/stages/stage*.js` or `src/parts/p*.js`) | `standard` (`N`-way fan-out, `model_hint: "inherit"`) | Fast, high-detail parallel Three.js miniature sculpting from blueprints without serial bottlenecking, synced to `sdk/js/bus-runtime.js`. |
| **Wave 1 Audio Synthesis, Asset Prep & Contract Verification** (`bin/vstudio soundtrack`, `bin/vstudio materials`, `bin/vstudio verify-contract .`) | `economy` (`model_hint: "inherit"`) | Lowest latency on Sobel normal synthesis, DSP audio, and static contract checks. |
| **Wave 2 Orbit-Proof & Vision QA Sensor** (`bin/vstudio qa ... --orbit 32,16`) | A model that can see pictures (`adversarial_qa`) | Verifies true 3D volume from angled orbits, catches flat-poster cheating, seam gaps, and overlap regressions. |
| **Wave 2 Blind Aesthetic Judge** (`A` vs `B` against `style_bible` & `taste.md`) | `frontier` (`blind_eye_reviewer`, read-only) | High-judgment look-dev parity grading strictly isolated from source code. |

## 3. Disjoint File Ownership & Isolated Chromium Rule
- **Zero Merge Collisions**: Every concurrent native subagent owns strictly disjoint paths (`src/stages/stage1_*.js`, `src/stages/stage2_*.js`, ..., `soundtrack.mjs`, `index.template.html`).
- **SwiftShader Memory Isolation**: Launch a fresh headless Chromium browser per viewport pass (`desktop`, `orbit_proof`, `phone`, `M50/M51`) and cap per-stage geometry cleanly (`bevelSegments <= 2`, instanced rocks/leaves/stitches) so software WebGL renders crisp shadows smoothly.
- **Audit Trail**: Append every architectural fork, orbit-proof check, & gate metric to `<artifactDir>/decisions.tsv`.
