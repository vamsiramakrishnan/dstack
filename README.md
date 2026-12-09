# `dstack` — Perceptual Art-Direction, Living Darkroom & Three.js ↔ Nano Banana 3 Compositing Stack

> **Perceptual counterpart to `pstack`.** Fuses deterministic studio hygiene (WCAG 2.1 / APCA contrast, CIE76 Lab ΔE, `rbush` zero-overlap geometry, matte decontamination, tight hue budgets) with a **Bidirectional Living Darkroom**: Nano Banana 3 (`gemini-nano-banana-3`) native `RGBA` + single-call Layer Decomposition (`decompose`), editable layered SVG (`svg-layer`), Sobel tangent-space 2.5D relief (`relief`), optical-pass Z-sandwich compositing (`sandwich`), Three.js `2.75D` volumetric & projective UV bridges (`three-stage`, `clay-bake`), Optical-Cinema Keynote decks (`deck`), final-stage geometry-locked physics re-bake (`rebake`), geometric Taste Manifolds ($T^+$ canon vs $T^-$ slop), and calibrated confidence-gated routing (`jury`).

[![Tests](https://img.shields.io/badge/tests-47%20passing-2ea043)]()
[![Python](https://img.shields.io/badge/python-%3E%3D3.12-3776ab)]()
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

---

## Visual Showcases (From Live Studio Runs)

### 1. Three.js ↔ Nano Banana 3 Optical Bridge & Optical-Cinema Keynote (`three-stage`, `clay-bake`, `deck`)
Real-time `2.75D` volumetric parallax with `L0` → `PMREMGenerator` IBL + `ShadowMaterial` catcher + `L3` GLSL screen-space silk refraction, live Nano Banana 3 `clay-bake` (`10.75s`) projected back onto a free-orbiting Three.js 3D prism, and a 5-slide Optical-Cinema Keynote (`hero-optical`, `ELK.js` orthogonal DAG, `d3-contour`, and interactive `K52` counterfactual).

![Three.js and Nano Banana 3 Optical Bridge Live Proof](showcases/images/01_threejs_nb3_bridges.jpg)

> **Interactive zero-CDN HTML demos included in [`showcases/interactive/`](showcases/interactive/):**
> - [`three_stage_275d_demo.html`](showcases/interactive/three_stage_275d_demo.html) — Drag to orbit `±18°`, toggle `[O]` GLSL Silk Refraction, `[G]` Notan, `[Space]` Drift
> - [`clay_bake_projected_3d_demo.html`](showcases/interactive/clay_bake_projected_3d_demo.html) — Orbit the fluted cobalt prism & patina bronze plinth wrapped in live NB 3 camera-projected UVs
> - [`cinema_keynote_deck_demo.html`](showcases/interactive/cinema_keynote_deck_demo.html) — Press `[W]` Slide Wall, `[G]` Notan, `[O]` Optical Pass, `[P]` Presenter Notes, and drag the K52 slider

---

### 2. Obsessive Artist 3-Stage Optical-Pass & Round-Trip Physics Re-Bake (`decompose` → `sandwich --optical-pass` → `rebake`)
Real artists never paste flat cutouts over a backdrop ("sticker collage"). Stage 1 couples `Z2` display ink via `mix-blend-mode: multiply` + `0.45px` press bleed + Sobel normal-map `<feDisplacementMap>` refraction behind translucent `Z3` silk + unifying `Z5` grain. Stage 3 moves a decomposed chrome sphere `+155px` right and runs one geometry-locked `dstack rebake` pass — keeping **86.5% of pixels locked** while adding directional travertine contact shadow, updated mirror reflection, and amber-glass bounce light, lifting live `gemini-decision-1` `optical_cohesion` from **`0.441` → `0.607`**.

![Obsessive Artist Optical-Pass and Round-Trip Physics Re-Bake Proof](showcases/images/02_obsessive_optical_pass_rebake.jpg)

> **Interactive Studio:** [`showcases/interactive/nb3_limit_breaker_studio.html`](showcases/interactive/nb3_limit_breaker_studio.html)

---

### 3. Nano Banana 3 Limit-Breakers: Single-Call Layer Decomposition, Editable Layered SVG & Soft-Mask Doodle Edits
Proved live on `gemini-nano-banana-3` (`v1beta/interactions`, `Api-Revision: 2026-05-20`, `131K` input context):
- **Single-call `decompose`**: Splits flat editorial covers into de-occluded `L0` substrates + real 4-channel `RGBA` foreground planes (including translucent silk alpha).
- **Editable `svg-layer`**: Uses `generation_config.image_config.task = "svg_layering"` to emit live `<text>`, named `<g id>` layers, `<mask>`, and embedded normal-map `<feDisplacementMap>` filters (with external CDN `@import` stripped automatically for offline compliance).
- **Soft-Mask Visual Doodle Edit**: Rough colored outline + handwritten instruction replaces a stone sphere with iridescent cobalt chrome, updates 2nd-order mirror reflections, and erases 100% of doodle marks.

![Nano Banana 3 Decompose, Editable SVG, and Soft-Mask Showcase](showcases/images/03_nb3_decompose_svg_softmask.jpg)

---

### 4. Head-to-Head Benchmark: Nano Banana 3 vs Nano Banana 2.1 & Native `RGBA` Cutouts
Six controlled A/B tests comparing `gemini-nano-banana-3` against `gemini-nano-banana-2.1` across interleaved Z-type typography, specular caustics, orthographic cutaways, editorial multi-plane discipline, and native `background="transparent"` 4-channel `RGBA` alpha extraction (`~0.3%` clean anti-aliased edge, zero backdrop spill).

| NB 3 vs NB 2.1 Head-to-Head (6 Tests) | Native `RGBA` & Feature Proofs |
|---|---|
| ![NB3 vs NB2.1 Benchmark](showcases/images/04_nb3_vs_nb21_benchmark.jpg) | ![NB3 Native RGBA Features](showcases/images/05_nb3_native_rgba_features.jpg) |

---

### 5. Visual Genome (`B = 3.0`), `dense-instrument` Schematics & Sealed Blind Pin-Up (`CANDIDATE X / Y / Z`)
Three orthogonal forks evolved under the **Balanced Attention Budget (`B = 3.0`)** — Exploit × Crossbreed × Compensated Tier-1 Transgression — precomputed with offline `ELK.js`, `Culori`/`apca-w3`, `opentype.js`, `d3-contour`, and `polylabel`, gated by Playwright + `rbush` (`0` text overlaps), and sealed leak-free via `blind-lint` + `comp-sheet --blind`.

![Visual Genome Sealed Blind Pin-Up Sheet](showcases/images/06_visual_genome_blind_pinup.jpg)

> **Interactive Blind Pin-Up Arena:** [`showcases/interactive/blind_pinup_arena_demo.html`](showcases/interactive/blind_pinup_arena_demo.html)

---

### 6. Editorial Series, Polar-Opposite `collide` Forge & Master Cover Studies

#### Eight-Plate *MUSE* Editorial Series & 3D Exhibition Keyframes
Interleaved typography, translucent organza/silk optical coupling, and portfolio diversity across dark and light value polarities.

![Muse 8-Plate Editorial Series](showcases/images/07_muse_8plate_editorial_series.jpg)

![Muse 3D Exhibition Keyframes](showcases/images/08_muse_3d_exhibition_keyframes.jpg)

#### Polar-Opposite `dstack collide` 3×3 Proof Sheet & Living Darkroom 6-Plate Series
`collide` forces structural tension across 6 orthogonal axes (*Flat Vector × Hyper-Tactile Macro*, *Swiss Grid × Z-Sandwich*, *Achromatic Silence × 2-Hue Dyad*) before promoting a single clean cell via `crop-cell`.

| `dstack collide` 3×3 Contact Sheet | Living Darkroom 6-Plate Series |
|---|---|
| ![Collide 3x3 Contact Sheet](showcases/images/09_collide_3x3_polar_contact_sheet.jpg) | ![Living Darkroom 6-Plate Series](showcases/images/12_living_darkroom_6plate_series.jpg) |

#### Pure-Raster Master Cover Proofs (*JUICE* & *CRUSH*)
Disciplined 2-hue chromatic dyads (`pixel-audit --preset chromatic-poster`), figure-ground `ΔE >= 40`, and live specular caustics.

| *JUICE* (Cobalt × Blood Orange) | *CRUSH* (Editorial Cover Study) |
|---|---|
| ![Master Cover JUICE](showcases/images/10_master_cover_juice.jpg) | ![Master Cover CRUSH](showcases/images/11_master_cover_crush.jpg) |

---

## Architecture & Native Medium Split

Every engine operates strictly inside its native craft lane:

| Surface / Engine | Native Superpower | Never Ask It To Do |
|---|---|---|
| **Nano Banana 3 + Omni** (`gemini-nano-banana-3`, `gemini-omni-1.2-flash`) | Native `RGBA` cutouts, single-call `decompose`, editable `svg-layer`, soft-mask doodle edits, PBR craft swatches, final-stage `rebake`, `3×3 collide` sheets | Set `< 10px` colophons, replace `ELK.js` schematics (`dense-instrument`), or burn `rebake` in early loops |
| **Three.js / WebGL / HTML / SVG** (`three-stage`, `sandwich --optical-pass`, `deck`, `clay-bake`) | Exact 3D spatial truth, `L0` `PMREM` IBL, `ShadowMaterial` catchers, `L3` GLSL refraction, camera-projected UV baking, `window.renderAt(t)` (`M50 <= 0.6`), `ELK` + `rbush` | Fake photographic macro texture in flat CSS or paste unlit 2D posters onto flat 3D billboards |
| **Perceptual Gates & Embeddings** (`dstack_cli.py`, `gemini-embedding-2`, `gemini-decision-1`) | Tier 0/1 `pixel-audit`, CIE76 `pixel-diff`, `contrast`, `safe-zone`, `taste` ($T^+$ / $T^-$ / $H$), 0-token confidence-gated `jury`, sealed `blind-pack` / `blind-lint` / `grade-ab` | Rule unilaterally on tight ambiguous taste calls without human pin-up |

Deep references inside [`references/`](references/):
- [`references/workflows.md`](references/workflows.md) — **Three.js ↔ Nano Banana 3 Optical Bridge (5 modes)**, 100× domain upgrade matrix, and **7 Native Antigravity `/swarm` Creative Workflows**
- [`references/living-darkroom.md`](references/living-darkroom.md) — Obsessive Artist 3-Stage Loop, verified NB 3 API contracts, Taste Manifold math, and calibrated `jury` routing
- [`references/genome-and-harness.md`](references/genome-and-harness.md) — 6-Gene Visual Genome (`B = 3.0`), 4 gate regimes (`minimal`, `editorial`, `chromatic-poster`, `dense-instrument`), offline JS bridge, and strict taste/code separation
- [`references/playbooks.md`](references/playbooks.md) — Field playbooks for `collide`, `comp-sheet`, `plane-swarm`, `matte`/`decompose` + `sandwich`, `pixel-court`, and `look-dev-loop`
- [`references/rubrics.md`](references/rubrics.md) — Tier 0 vs Tier 1 governance, Alpha Keying & Z-Sandwich contracts, Zero-Adjective Critique Translation, and Enforcement Ladder
- [`references/mechanisms.md`](references/mechanisms.md) — `reframe + sharpen`, `attack-the-premise`, `correct`, `reflect`, and `no-prose`

---

## Install as an Antigravity Skill

```bash
# 1. Clone into your Antigravity skills directory
git clone https://github.com/vamsiramakrishnan/dstack.git ~/.gemini/skills/dstack

# 2. Optional: install offline JS runtime libraries (ELK.js, Culori, APCA, OpenType, rbush, d3-contour, Three.js)
#    Cached cleanly outside the skill directory at ~/.cache/dstack-runtime/
mkdir -p ~/.cache/dstack-runtime
cp ~/.gemini/skills/dstack/runtime/package*.json ~/.cache/dstack-runtime/
npm --prefix ~/.cache/dstack-runtime ci

# 3. Verify all 47 unit tests pass
python3 -B -m unittest discover -s ~/.gemini/skills/dstack/tests -v
```

**Requirements:** Python `>= 3.12` + `Pillow` (`pip install pillow`). Optional: `playwright` (for `dom-audit`, `gate-render`, `deck --export-stills`, `clay-bake`), Node.js `>= 20` (for `md-ast`, `precompute`, `three-stage`), and `GEMINI_API_KEY` (for live Nano Banana 3 / Embedding 2 / Decision 1 backends; every core gate also runs deterministically offline with `--backend local`).

---

## CLI Quickstart (`scripts/dstack_cli.py`)

```bash
CLI=scripts/dstack_cli.py

# 1. Single-call Nano Banana 3 Layer Decomposition (L0 de-occluded + L1..LN RGBA + bbox manifest)
python3 -B "$CLI" decompose hero.jpg --out-dir layers/

# 2. Editable Layered SVG (CDN @imports stripped automatically for zero-CDN compliance)
python3 -B "$CLI" svg-layer --prompt "Swiss poster PRISM 03 over #F4EFE6..." --out-dir svg_out/

# 3. Optically Coupled 5-Plane Hybrid Z-Sandwich (multiply ink + normal-map refraction + Z5 grain)
python3 -B "$CLI" sandwich --plate layers/hero_L03.png --bg-plate layers/hero_L00.png \
  --optical-pass --title "QUIET" --substrate cotton --out quiet_sandwich.html

# 4. Three.js 2.75D Volumetric Stage (L0 PMREM IBL + ShadowMaterial + L3 GLSL Refraction)
python3 -B "$CLI" three-stage --manifest layers/layers_manifest.json \
  --hero-mesh sphere --title "QUIET // 2.75D" --out stage.html

# 5. Bridge 3: Three.js Clay/Depth -> NB 3 Materialization -> Camera-Projected 3D UV Viewer
python3 -B "$CLI" clay-bake --out-dir clay_prism/ --geometry prism --angle-deg 22 \
  --style-prompt "Oxidized patina bronze plinth supporting a fluted frosted cobalt optical glass prism"

# 6. 100x Optical-Cinema Keynote Deck (Markdown -> hero-optical + ELK + d3-contour + K52 slides)
python3 -B "$CLI" deck outline.md --hero-plate layers/hero_L03.png --hero-bg layers/hero_L00.png \
  --out keynote.html --export-stills stills/

# 7. Final-Stage Geometry-Locked Physics Re-Bake (gated by pixel-diff + calibrated jury)
python3 -B "$CLI" rebake moved_composite.jpg --out rebaked.jpg --heatmap diff_heatmap.png

# 8. Visual Genome Evolution, Taste Manifold, Blind Pin-Up & Pixel Gates
python3 -B "$CLI" genome evolve --subject "System Architecture" --mode md-visual --budget 3.0
python3 -B "$CLI" pixel-audit render.png --preset chromatic-poster
python3 -B "$CLI" taste manifold.json score candidate.png
python3 -B "$CLI" jury candidate.png --manifold manifold.json --preset editorial
python3 -B "$CLI" comp-sheet fork_a.png fork_b.png fork_c.png --blind --out blind_pinup.html
```

---

## Repository Layout

```text
dstack/
├── SKILL.md                  # Antigravity skill entrypoint (65 lines)
├── README.md                 # Documentation & visual showcases
├── LICENSE                   # MIT
├── scripts/
│   ├── dstack_cli.py         # 29-command unified CLI toolkit
│   ├── dstack_darkroom.py    # relief, taste, jury, decompose, svg-layer, rebake
│   ├── dstack_bridges.py     # three-stage, deck, clay-bake
│   ├── dstack_genome.py      # 6-gene Visual Genome & Attention Budget (B=3.0)
│   └── dstack_tooling.py     # md-ast, precompute, dom-audit (rbush), gate-render
├── references/               # Workflows, Living Darkroom, Playbooks, Rubrics, Mechanisms
├── runtime/                  # Offline JS bridge (ELK, Culori, APCA, OpenType, rbush, Three.js)
├── evals/evals.json          # 30 balanced trigger queries & 7 rubric evals
├── tests/test_dstack.py      # 47-test unittest suite
└── showcases/
    ├── images/               # 12 curated studio showcase sheets
    └── interactive/          # 5 self-contained zero-CDN HTML interactive proofs
```

## License

[MIT](LICENSE)
