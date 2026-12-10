# `dstack` — Perceptual Art-Direction, Living Darkroom & 5-Skill Creative Suite

> **Perceptual counterpart to `pstack`.** A complete **5-skill creative engineering monorepo** fusing deterministic studio hygiene (WCAG 2.1 / APCA contrast, CIE76 Lab ΔE, `rbush` zero-overlap geometry, 3-width responsive + automated accessibility gates, matte decontamination, tight hue budgets) with a **Bidirectional Living Darkroom**: Nano Banana 3 (`gemini-nano-banana-3`) native `RGBA` + single-call Layer Decomposition (`decompose`), editable layered SVG (`svg-layer`), Sobel tangent-space 2.5D relief (`relief`), optical-pass Z-sandwich compositing (`sandwich`), Three.js `2.75D` volumetric & projective UV bridges (`three-stage`, `clay-bake`), Optical-Cinema Keynote decks (`deck`), final-stage geometry-locked physics re-bake (`rebake`), Product Surface Modes & Steering Verbs (`steer`, `design-md`), geometric Taste Manifolds ($T^+$ canon vs $T^-$ slop), and calibrated confidence-gated routing (`jury`).

[![CI](https://github.com/vamsiramakrishnan/dstack/actions/workflows/ci.yml/badge.svg)](https://github.com/vamsiramakrishnan/dstack/actions/workflows/ci.yml)
[![Tests](https://img.shields.io/badge/tests-62%20passing-2ea043)]()
[![Skills](https://img.shields.io/badge/creative%20suite-5%20skills-6f42c1)]()
[![Python](https://img.shields.io/badge/python-%3E%3D3.12-3776ab)]()
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

---

## The 5-Skill Creative Suite (`skills/`)

Every skill in [`skills/`](skills/) works standalone or composes natively with its siblings (standard multi-skill layout compatible with `./install.sh` and `npx skills add`):

| Skill | Version | What It Owns | Entry Point |
|---|---|---|---|
| **`dstack`** | `v7.0.0` | Perceptual art-direction, **Playable 3D Worlds (`cinema-scaffold` · `cinema-bundle` · `cinema-qa` `+32°/+16°` Orbit Proof)**, **1P Generative World Media (`world-media`: Nano Banana 3 PBR + 360° cycloramas, Gemini Omni 1.2 Flash `VideoTexture` loops, looping `-20 LUFS` Lyria soundscapes)**, Living Darkroom (`decompose`, `svg-layer`, `relief`, `sandwich`, `rebake`), Causal Spine (`ladder-check`), Taste Manifolds ($T^+$/$T^-$), calibrated `jury`, sealed blind pin-ups | [`skills/dstack/SKILL.md`](skills/dstack/SKILL.md) |
| **`visual-essay-studio`** | `v8.3.0` | End-to-end 3D/2D visual essay studio: 4-Axis Composable Operator Grammar, Mode A/B/C fast paths, **10 public-domain archives**, geometric match-cut registration, unified `bus-runtime.js`, `visual_essay_sdk` PBR materials, deterministic Director's Cut MP4 | [`skills/visual-essay-studio/SKILL.md`](skills/visual-essay-studio/SKILL.md) |
| **`visual-essay`** | `v1.0.0` | Spec-driven Three.js / p5.js scroll-essay compiler from 4 non-overlapping specs (`aesthetics.md`, `design.md`, `motion.md`, `taste.md`), `resources/FORMAT.md`, 11 cost-tagged recipes (including `match-cut`), CIE Lab pixel measures | [`skills/visual-essay/SKILL.md`](skills/visual-essay/SKILL.md) |
| **`essay-gemini-art-director`** | `v6.2.0` | 1P Google generative media art direction (`gemini-nano-banana-3`, `gemini-omni-1.2-flash`, Veo 3.1, Lyria 3.5), subject-derived style bibles, native `RGBA` cutouts, seamless macro PBR maps, `dstack` Optical Darkroom hooks | [`skills/essay-gemini-art-director/SKILL.md`](skills/essay-gemini-art-director/SKILL.md) |
| **`essay-tactic-composer`** | `v1.0.0` | Query & graft 12 verified interactive HTML tactics, 11 cost-tagged JS recipes, 10 public-domain archives, and 9 Aesthetic World Packs onto one single-clock runtime | [`skills/essay-tactic-composer/SKILL.md`](skills/essay-tactic-composer/SKILL.md) |

---

## Visual Showcases (From Live Studio Runs)

### 0. *The Evolution of Agentic Systems* — 15-World Playable 3D Atlas (`world-media` + `cinema-bundle` + `cinema-qa`)
Live interactive 15-world 3D presentation (**[Open Live Playable 3D Atlas](https://vamsiramakrishnan.github.io/dstack/agents-cinema.html)**) enacting all 14 causal layers (`Autoregressive LLMs` → `Tool Calling` → `LLMs + Tool Calling` → `MCP Discovery` → `Closed Agentic Loop` → `Frameworks: LangGraph · ADK · CrewAI` → `MCP as Files & SKILL.md` → `Native SDKs` → `Code as Plan & Act` → `Sandboxed MicroVMs` → `Harnesses: Claude Code · Antigravity` → `Fleets of Harnesses` → `Self-Iterating Over Trajectories` → `Memories & Dreaming`). Features conflict-free 360° drag-orbit, `0.4×..2.35×` macro-to-wide dolly zoom into Nano Banana 3 Sobel PBR grain & 360° cycloramas, Gemini Omni 1.2 Flash live optical/dream portals, looping `-20 LUFS` Lyria soundscapes, and dynamic `45°` SVG leader-pin pop-up typography with playable counterfactual toggles.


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

## Product Surface Modes, Steering & Existing-App Redesigns

`dstack` scales seamlessly from high-craft visual essays to everyday SaaS dashboards, documentation, and existing repositories via **4 Surface Modes**, **8 Steering Verbs + 3 Macro Dials (`1..10`)**, **portable `DESIGN.md` extraction**, and **3-width responsive + accessibility Playwright gating**:

- **4 Surface Modes:** `operate` (dashboards/forms/apps, `>= 44×44px` mobile targets, `tabular-nums`, explicit empty/loading/error states) · `read` (docs/longform, 60–75ch measure) · `persuade` (landing/keynotes) · `experience` (posters/visual essays/3D dioramas).
- **8 Steering Verbs (`steer`):** `bolder` · `quieter` · `distill` · `opticalize` · `reframe` · `harden` · `adapt` · `polish` + `--variance`, `--density`, `--motion` (`1..10`).
- **Existing-App Redesign (`design-md`):** Scans HTML/CSS/SCSS/TSX/JSX/Tailwind or an existing `DESIGN.md`, extracts `--*` custom properties, clusters hex/RGB palettes with **WCAG 2.1 contrast audits**, infers Surface Mode, and writes a portable `DESIGN.md`.
- **3-Width Responsive + Automated A11y (`dom-audit --responsive --a11y`):** Sweeps `1440×900`, `768×1024`, and `390×844` in one Playwright session checking `0px` horizontal overflow, `0` `rbush` text overlaps, `img[alt]`, accessible control names, tap target floors (`44px` mobile / `24px` desktop), body font floor (`>= 12px`), and `prefers-reduced-motion`.

Deep references inside [`skills/dstack/references/`](skills/dstack/references/):
- [`product-modes-and-steering.md`](skills/dstack/references/product-modes-and-steering.md) — Surface Modes, 8 Steering Verbs, 3 Macro Dials, Existing-App `DESIGN.md` Protocol, Responsive & A11y Gates
- [`workflows.md`](skills/dstack/references/workflows.md) — Three.js ↔ Nano Banana 3 Optical Bridge (5 modes), 100× domain stack & 7 native Antigravity `/swarm` workflows
- [`living-darkroom.md`](skills/dstack/references/living-darkroom.md) — Obsessive Artist 3-Stage Loop, verified NB 3 API contracts, Taste Manifold math & calibrated `jury` routing
- [`genome-and-harness.md`](skills/dstack/references/genome-and-harness.md) — 6-Gene Visual Genome (`B = 3.0`), 4 gate regimes, offline JS bridge & strict taste/code separation
- [`playbooks.md`](skills/dstack/references/playbooks.md) — Field playbooks for `collide`, `comp-sheet`, `plane-swarm`, `matte`/`decompose` + `sandwich`, `pixel-court`, and `look-dev-loop`
- [`rubrics.md`](skills/dstack/references/rubrics.md) — Tier 0 vs Tier 1 governance, Alpha Keying & Z-Sandwich contracts, Zero-Adjective Critique Translation & Enforcement Ladder
- [`mechanisms.md`](skills/dstack/references/mechanisms.md) — `reframe + sharpen`, `attack-the-premise`, `correct`, `reflect`, and `no-prose`

---

## Install the Complete 5-Skill Creative Suite

```bash
# Option A: Clone and run the unified cross-agent installer (installs all 5 skills)
git clone https://github.com/vamsiramakrishnan/dstack.git
cd dstack
./install.sh --with-runtime              # Antigravity (~/.gemini/skills) + offline JS runtime
# ./install.sh --target claude           # Claude Code (~/.claude/skills)
# ./install.sh --target cursor           # Cursor (~/.cursor/skills)
# ./install.sh --target codex            # Codex (~/.codex/skills)

# Option B: Standard skills CLI (discovers all 5 skills under skills/)
npx skills add vamsiramakrishnan/dstack

# Verify all 62 unit tests pass (51 dstack + 11 visual-essay-studio & 5-skill hygiene)
python3 -B -m unittest discover -s skills/dstack/tests -v
python3 -B -m unittest discover -s skills/visual-essay-studio/tests -v
```

**Requirements:** Python `>= 3.12` + `Pillow` (`pip install pillow`). Optional: `playwright` (for `dom-audit`, `gate-render`, `deck --export-stills`, `clay-bake`), Node.js `>= 20` (for `md-ast`, `precompute`, `three-stage`), and `GEMINI_API_KEY` (for live Nano Banana 3 / Embedding 2 / Decision 1 backends; every core gate also runs deterministically offline with `--backend local`).

---

## CLI Quickstart (`skills/dstack/scripts/dstack_cli.py`)

```bash
CLI=skills/dstack/scripts/dstack_cli.py

# 1. Existing-App Design System Extraction -> Portable DESIGN.md + WCAG 2.1 Audit
python3 -B "$CLI" design-md ./src --out DESIGN.md --json-out design_tokens.json

# 2. Human-Friendly Art-Direction Steering (8 verbs x 4 Surface Modes x 3 macro dials)
python3 -B "$CLI" steer harden --mode operate --variance 2 --density 8 --motion 2

# 3. 3-Width Responsive (1440 / 768 / 390) + Automated A11y + RBush Overlap Gate
python3 -B "$CLI" dom-audit app.html --responsive --a11y --out-png audit.png

# 4. Single-Call Nano Banana 3 Layer Decomposition (L0 de-occluded + L1..LN RGBA + bbox manifest)
python3 -B "$CLI" decompose hero.jpg --out-dir layers/

# 5. Editable Layered SVG (CDN @imports stripped automatically for zero-CDN compliance)
python3 -B "$CLI" svg-layer --prompt "Swiss poster PRISM 03 over #F4EFE6..." --out-dir svg_out/

# 6. Optically Coupled 5-Plane Hybrid Z-Sandwich (multiply ink + normal-map refraction + Z5 grain)
python3 -B "$CLI" sandwich --plate layers/hero_L03.png --bg-plate layers/hero_L00.png \
  --optical-pass --title "QUIET" --substrate cotton --out quiet_sandwich.html

# 7. Three.js 2.75D Volumetric Stage (L0 PMREM IBL + ShadowMaterial + L3 GLSL Refraction)
python3 -B "$CLI" three-stage --manifest layers/layers_manifest.json \
  --hero-mesh sphere --title "QUIET // 2.75D" --out stage.html

# 8. Bridge 3: Three.js Clay/Depth -> NB 3 Materialization -> Camera-Projected 3D UV Viewer
python3 -B "$CLI" clay-bake --out-dir clay_prism/ --geometry prism --angle-deg 22 \
  --style-prompt "Oxidized patina bronze plinth supporting a fluted frosted cobalt optical glass prism"

# 9. 100x Optical-Cinema Keynote Deck (Markdown -> hero-optical + ELK + d3-contour + K52 slides)
python3 -B "$CLI" deck outline.md --hero-plate layers/hero_L03.png --hero-bg layers/hero_L00.png \
  --out keynote.html --export-stills stills/

# 10. Final-Stage Geometry-Locked Physics Re-Bake (gated by pixel-diff + calibrated jury)
python3 -B "$CLI" rebake moved_composite.jpg --out rebaked.jpg --heatmap diff_heatmap.png
```

---

## Repository Layout

```text
dstack/
├── README.md                                 # Suite guide, quickstart & visual showcases
├── LICENSE                                   # MIT
├── install.sh                                # Cross-agent installer (Antigravity/Claude/Cursor/Codex)
├── .github/workflows/ci.yml                  # Automated 62-test CI + installer check
├── skills/
│   ├── dstack/                               # Core art-direction, Living Darkroom, 3D bridges, product modes (51 tests)
│   │   ├── SKILL.md
│   │   ├── scripts/                          # dstack_cli.py (31 cmds), darkroom, bridges, genome, tooling, product
│   │   ├── references/                       # 7 playbooks & architecture guides
│   │   ├── runtime/                          # Offline JS bridge (ELK, Culori, APCA, OpenType, rbush, Three.js)
│   │   ├── evals/evals.json                  # 30 balanced trigger queries & 7 rubric evals
│   │   └── tests/test_dstack.py              # 51-test unittest suite
│   ├── visual-essay-studio/                  # 4-Axis 3D/2D Visual Essay Studio, 10 PD archives, match-cut, MP4 (11 tests)
│   ├── visual-essay/                         # 4-spec compiler, FORMAT.md, 11 cost-tagged recipes
│   ├── essay-gemini-art-director/            # 1P Google generative media art director (NB 3 / Omni / Veo / Lyria)
│   └── essay-tactic-composer/                # Composable tactic, recipe, archive & World Pack lens composer
└── showcases/
    ├── images/                               # 12 curated studio showcase sheets
    └── interactive/                          # 5 self-contained zero-CDN HTML interactive proofs
```

## License

[MIT](LICENSE)
