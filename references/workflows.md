# dstack v5.0.0 — Three.js ↔ Nano Banana 3 Optical Bridge & Native Antigravity Workflows

Production architecture connecting **Nano Banana 3 (`gemini-nano-banana-3`)**, **Three.js / WebGL / SVG**, and **Antigravity's native orchestration primitives** (`/swarm`, `define_subagent` / `invoke_subagent`, `ask_question`, `<agent-embed>`, Playwright + `view_file`) across the entire creative stack: presentations, taste evolution, visual essays, interactive motion websites, concept explainers, and reframing.

---

## 1. The Three.js ↔ Nano Banana 3 Optical Bridge (5 Interplay Modes)

Never treat 3D and generative raster as a one-way export (which produces either flat billboard cheats or sterile plastic WebGL). Split authority cleanly: **Three.js owns Spatial Truth, Camera Physics, Dynamic Shadows & Single-Clock Interaction (`window.renderAt(t)`)**; **Nano Banana 3 owns Photographic Materiality, De-Occlusion, Translucent Alpha Layers & Final Light Transport**.

| Bridge | Exact Pipeline | Angle / Medium Boundary | Why It Beats Naive Hybrids |
|---|---|---|---|
| **1. `2.75D` Volumetric Decomposed Stage** | `dstack decompose` (`L0..LN`) → `dstack relief` (`normal`, `depth`, `roughness` per layer) → Three.js frustum-matched Z-planes with `displacementMap` (`64×64` mesh) + `THREE.ShadowMaterial` floor catcher | Best for `±18°` cinema parallax, scroll essays, keynote reveals, lightweight motion heroes (`< 1.2 MB`) | At `yaw = 0°`, pixel-identical to photo; cursor/scroll light grazes real Sobel normals and live 3D objects cast shadows *onto* `L0`. |
| **2. Photo-to-IBL + `L3` Screen-Space Refraction** | Convert de-occluded `L0` into a soft spherical `PMREMGenerator` environment map (`scene.environment`) + render live Three.js mesh between `L0` and `L3` + apply custom GLSL screen-space refraction pass sampled by `L3_normal.png` | Any interactive 3D hero embedded *inside* a decomposed photograph or archival plate | The live 3D object reflects `L0`'s exact room/sky lighting and physically bends/scatters behind photographed silk, glass, or foreground architecture. |
| **3. Three.js Spatial Truth → NB 3 Materialization & Projective Baking** | Sculpt exact geometry in Three.js → export deterministic **Clay + Depth + Material-ID** beats (`?p=0.0..1.0`) → feed clay + `style_bible.png` into NB 3 (`131K` context) → either extract seamless PBR swatches (`bin/vstudio materials`) OR project NB 3 keyframes back onto mesh UVs (`projMatrix * viewMatrix * worldPos`, normal-weighted) | Mandatory for `360°` / `+32°/+16°` full-orbit dioramas and complex precision mechanisms | Eliminates AI geometric hallucination (wrong gear teeth, warped perspective) while eliminating sterile CG plastic shaders. |
| **4. `svg-layer` Vector Skeletons → Three.js Stage Geometry** | `dstack svg-layer` (`generation_config.image_config.task="svg_layering"`) → named `<g id>` paths & `<mask>` → Three.js `SVGLoader` `ExtrudeGeometry` / `InstancedMesh` reliefs OR camera-projected `Z2`/`Z4` DOM anchors (`vec.project(camera)`) | Architectural cutaways, typographic sculptures, callout-pinned explainers | Infinite-DPI vector typography and exact socket tracking with zero baked raster text blur (`M50 <= 0.6`). |
| **5. Shared Optical Post-Pass & Final Cinema `rebake` → `Veo 3.1`** | Real-time: match `ACESFilmicToneMapping`, lifted black point (`#111214`, zero `#000000`), and one unified `Z5` analog film grain across WebGL + photo planes. Final stills/MP4 beats: run one `dstack rebake` (`thinking_level="high"`, `locked_pixel_pct > 85%`) on locked keyframes → optionally bridge `t0 → t1` via `Veo 3.1` | Final hero stills, chapter cover slides, Director's Cut MP4 transitions (**never** `dense-instrument` ELK schematics or early loops) | Eliminates digital/photo frequency mismatch in real time and upgrades keyframe caustics/reflections to cinema global illumination. |

### Shared Color-Space & Frequency Rules (Non-Negotiable)
- **Color Spaces:** `SRGBColorSpace` on albedo / `L0..LN` color plates and renderer output ONLY; **`THREE.NoColorSpace`** on every `dstack relief` / `bin/vstudio materials` Sobel normal map, depth map, and roughness map.
- **Black-Point & Grain Marriage:** Never let a Three.js mesh drop to `#000000` shadows over a lifted `#181A1E` photographic plate. Sample `L0`'s 5th-percentile shadow floor (`pixel-audit`) and apply ONE unifying top-level grain/LUT across all planes.

---

## 2. The 100× Upgrade Across the Entire Creative Stack

| Creative Domain | 1× Generic Pattern (Avoid) | 100× `dstack` + NB 3 + Three.js Stack | Deterministic Proof Gate |
|---|---|---|---|
| **Reframing & Ideation** | Vague adjectives ("sleek modern"), recycled house preset | `reframe + sharpen` + `subject-epistemology` + 3 cross-field borrows (with break points) + `taste antipode` + `genome evolve` (`B=3.0`) | `lint-critique --unslop`, `genome validate`, `diversity-check` |
| **Taste & Aesthetic Memory** | Bloated "don't do X" prompt prose that drifts per chat | Persistent workspace `taste_manifold.json` (`gemini-embedding-2` 3072d) updated from every blind pin-up ($T^+$ / $T^-$ / $H$) + 0-token `gemini-decision-1` confidence router | `taste score`, `jury`, `blind-lint`, `grade-ab` |
| **Presentations & Keynote Decks** | 16:9 bullet boxes, stock icons, abrupt hard cuts | Single genome + spatial continuity (`match-cut` / `2.75D` camera moves across slides) + `decompose` + `sandwich --optical-pass` hero covers + `ELK` system slides + `rebake` on top 3 chapter beats only | `dom-audit` (`rbush` 0-overlaps), `[G]` Notan contact sheet, `diversity-check`, `contrast` |
| **Visual Essays** | Sticky PNGs + scrolling walls of text | 4-Axis Composable Grammar + 10 PD archives (`bin/vstudio archives`) + `bus-runtime.js` (`window.renderAt(t)`) + `2.75D`/`360°` Three.js + `p5.js` `4A` diegetic lenses + `K52` Break-It counterfactuals + `Lyria` / MP4 | `qa --orbit 32,16`, `seek-gate` (`M50 <= 0.6`), `overlay audit`, `motion-gate`, `audio-gate` |
| **Interactive Motion Websites** | 50 MB GLB blobs, purple glassmorphism, scroll jank | `< 1.2 MB` NB 3 decomposed WebP + `dstack relief` `2.75D` normal/refraction hero at locked `60fps` + `modern-web-guidance` scroll-driven transitions + responsive mobile reflow | `gate-render` (`1440×900` & `390×844`) + `web-perf-optimizer` (`LCP`, `CLS`, `INP`, scroll FPS) |
| **Concept Explainers (`md2vis`)** | Tangled Mermaid boxes or hallucinated AI diagram text | Dual-track truth: `md-ast` (`remark`) → `precompute` (`ELK` orthogonal DAG + `APCA` 3-role palette + `polylabel` pockets) + ONE coupled interactive physical miniature (`K52`); `rebake` strictly banned | `dom-audit` (`0` overlaps, `0` overflow), `pixel-audit --preset dense-instrument` |

---

## 3. Seven Native Antigravity Creative Workflows

Every workflow uses Antigravity's native features — **`/swarm`** (when invoked by the user, with `workspace: "share"` for parallel editing authors and `inherit` for readers/verifiers, respecting the 20-worker live cap), **`define_subagent` / `invoke_subagent`**, **`ask_question`**, **`<agent-embed>`** standalone artifacts, and **`view_file`** sensory sign-off.

### Workflow 1 · `/swarm` Creative Studio Wave (Poster, Hero Microsite, or Campaign Sprint)
Use when the user triggers `/swarm` for a multi-fork creative deliverable:
1. **Wave 0 — Frame & Evolve (Coordinator + `epistemologist` on `inherit`):**
   - Run `reframe + sharpen`, `subject-epistemology`, `md-ast` (if spec-backed), `taste antipode`, and `genome evolve --budget 3.0` producing 3 orthogonal forks (`fork_a_exploit`, `fork_b_crossbreed`, `fork_c_transgression`) + `precompute` bundles.
2. **Wave 1 — Parallel Authors (`workspace: "share"`, disjoint ownership):**
   - `darkroom-artist`: Shoots NB 3 `collide` / native `RGBA` / `decompose` + `relief` normal/depth/roughness maps and posts manifest paths to the shared board.
   - `fork-a`, `fork-b`, `fork-c`: Build self-contained offline HTML/SVG/Three.js artifacts consuming `precomputed_libs.json` + darkroom layers, running `dstack_cli.py gate-render` up to 3 rounds fixing ONLY mechanical gate failures.
3. **Wave 2 — Independent Verifiers (`inherit`, read-only):**
   - `pixel-court`: Runs `dom-audit`, `pixel-audit`, `diversity-check`, `taste score`, and `jury` across all 3 renders; posts pass/fail metrics to the board.
   - `blind-sealer`: Packs renders into `comp-sheet --blind` + `blind-lint --mode judge` (zero leaks).
4. **Wave 3 — Human Pin-Up & Final Polish (Coordinator):**
   - Embed sealed `<agent-embed>` (`CANDIDATE X / Y / Z`) + `ask_question` -> unseal via `grade-ab` -> update `taste_manifold.json` ($T^+$ / $T^-$ / $H$).
   - If the winning photographic piece needs optical marriage (`ROUND_TRIP_RELIGHT`), run ONE final `dstack_cli.py rebake` -> verify via `view_file` -> land winning branch and `kill` finished workers.

### Workflow 2 · `Three.js ↔ NB 3` Hybrid Stage Production (`2.75D` & `360°`)
1. **Contract Lock (`Wave 0`):** Freeze `sdk/js/bus-runtime.js` (`window.renderAt(t)`), stage offsets, and Medium Split (`2.75D` POM parallax vs `360°` sculpted PBR).
2. **Parallel Fan-Out (`invoke_subagent` or `/swarm` `workspace: "share"`):**
   - `darkroom-artist`: `decompose` (`L0..LN`) + `relief` (`*_normal.png`, `*_depth.png`, `*_roughness.png`) + `L0` `PMREM` probe + `bin/vstudio materials` PBR swatches.
   - `stage-1..N`: Disjoint `src/stages/stage*.js` modules with `ShadowMaterial` catchers, `NoColorSpace` normal/roughness maps, and optional GLSL `L3` refraction shader.
   - `type-lens-worker`: `Z2`/`Z4` vector DOM/SVG + `p5.js` `4A` diegetic faceplates synced to `window.renderAt(t)`.
3. **Sensory & Orbit Sign-Off:** Run `bin/vstudio qa --orbit 32,16` (for 360°) + `seek-gate` (`M50 <= 0.6`), inspect Playwright stills via `view_file`, and optionally run `dstack rebake` → `Veo 3.1` on locked hero cinema beats.

### Workflow 3 · 100× Optical-Cinema Keynote Deck Pipeline
1. **Narrative & Rhythm Architecture (`doc-analyst` via `md-ast`):** Break the brief into a strict beat arc (`<= 1` thesis per slide) alternating 4 slide archetypes so the deck breathes:
   - *Hero Optical Plate* (`decompose` + `sandwich --optical-pass`, type tucked behind translucent foreground)
   - *Precision System Slide* (`precompute` `ELK` DAG + `rbush` 0-overlaps, `dense-instrument`)
   - *Interactive Proof / Counterfactual Slide* (live slider or `d3-contour` / `polylabel` data field)
   - *Archival Match-Cut Beat* (`bin/vstudio match-cut` `<= 2px` geometric anchor lock across visual evidence)
2. **Parallel Slide Shards (`/swarm` `workspace: "share"`):** `hero-slides`, `system-slides`, and `data-slides` build disjoint slide modules against one locked `genome.json` + `APCA` token sheet.
3. **Deck Assembly & Audit:** Assemble self-contained offline `deck.html` (`16:9`, `[Arrow]`/`[Space]` navigation, `[G]` Notan mode, presenter notes), capture all slides via Playwright into one wall contact sheet, run `dom-audit` + `diversity-check` + `view_file`, and reserve `dstack rebake` strictly for the 2–3 hero chapter cover slides.

### Workflow 4 · Adversarial Reframe & Antipode Escape (Slop / Rut Breaker)
Trigger automatically when `ledger diagnose` emits `premise_warning` (`>= 2` reverts) or `jury` emits `ANTIPODE_JUMP`:
1. **3-Way Parallel Read-Only Reframe (`invoke_subagent` `research` / `self`):**
   - `archival-historian`: Queries `bin/vstudio archives` for real pre-digital practitioner artifacts and native material culture.
   - `cross-domain-thief`: Proposes 3 orthogonal discipline borrows with explicit *break points*.
   - `premise-breaker`: Challenges ground polarity, medium split, and layout skeleton directly.
2. **Polar Collision Proof:** Run `dstack_cli.py collide` (9 polar opposites, ledger-aware) → shoot 1-shot 3×3 proof → `crop-cell --split-all` → `diversity-check` → sealed `comp-sheet --blind` + `ask_question` before touching full-res code or plates.

### Workflow 5 · Continuous Taste Calibration Loop (Compounding Studio Memory)
Run at the close of every creative sprint:
1. Unseal blind verdicts (`dstack_cli.py grade-ab`) and inspect `decisions.tsv` / `visual-ledger.jsonl`.
2. Update persistent workspace `taste_manifold.json`:
   - Winning human pick → `taste ... add --pole positive` ($T^+$)
   - Rejected / plastic / cluttered fork → `taste ... add --pole negative` ($T^-$)
   - Shipped final → `taste ... add --pole history` ($H$, fuels future `taste antipode` novelty)
3. Run `ledger diagnose` -> escalate any `>= 2`-hit mistake class into an L1/L2 CLI check (`correct`) and prune superseded prompt prose (`no-prose`).

### Workflow 6 · Performance-Locked Interactive Motion Website (`dstack` × `web-perf-optimizer`)
1. **Asset Budget Lock:** Cap hero `2.75D` decomposed WebP + Sobel normal/depth maps under `1.2 MB` total (replacing heavy 3D meshes when `±18°` parallax suffices); wire CSS scroll-driven transitions (`modern-web-guidance`) + `prefers-reduced-motion` fallback.
2. **Parallel Dual-Gate Audit (`invoke_subagent` or `/swarm` `inherit`):**
   - `visual-court`: `dstack gate-render` at `1440×900` AND `390×844` mobile (`rbush` `0` overlaps, `0px` overflow, `T0` contrast, `pixel-audit`) + `view_file`.
   - `perf-court`: `web-perf-optimizer` multi-run Playwright+CDP audit (`LCP`, `CLS`, `INP`, `LoAF`, scroll FPS) verifying `60fps` interaction with zero main-thread jank.

### Workflow 7 · Precision Concept Explainer (`md2vis` Dual-Track Truth)
1. **Track 1 — Structural Truth (`dense-instrument`):** `doc-analyst` runs `dstack_cli.py md-ast` -> `genome evolve --mode md-visual` -> `precompute` (`ELK` orthogonal circuit layout + `APCA` 3-role semantic tokens + `polylabel` calm pockets). Strictly forbid `rebake` on schematics.
2. **Track 2 — Coupled Physical Intuition (`K52`):** Pair the schematic with ONE interactive physical miniature (Three.js cutaway, `p5.js` simulation, or NB 3 decomposed plate) driven by the exact primary physical variable from the spec, so dragging one control updates both the physical model and the live schematic simultaneously.
3. **Verify & Pin Up:** `gate-render` (up to 3 mechanical repair rounds) → sealed `comp-sheet --blind` (`X / Y / Z`) → `ask_question`.
