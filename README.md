# dstack

Build and review visual work in Google Antigravity. Give dstack a product task, an editorial brief, a presentation or a visual essay. It helps you choose a direction from rendered alternatives, preserve the decisions you care about, and revise the source. Google image and decision models are available for the steps that need them.

[![CI](https://github.com/vamsiramakrishnan/dstack/actions/workflows/ci.yml/badge.svg)](https://github.com/vamsiramakrishnan/dstack/actions/workflows/ci.yml)

## Start in Antigravity

```sh
git clone https://github.com/vamsiramakrishnan/dstack.git
cd dstack
./install.sh --only dstack
```

Open a conversation in Antigravity and invoke `/dstack`. For example:

> A buyer needs to resolve an invoice price discrepancy. Use the existing fields. Show two ways to present the mismatch and the action that releases the invoice. Keep the supplier, amounts, and invoice number identical.

The first review should show the same task in two small working treatments. Select the one where the user can find the discrepancy and choose the next action. Zoom in on spacing, type, imagery or motion when one affects that choice. If you already have a direction, ask for a first render in it.

| What you are making | First thing to inspect | Proof before delivery |
|---|---|---|
| Operational UI | A real decision and its recovery state | Complete the task on desktop and mobile |
| Documentation or editorial | One passage, its figure and their reading order | Read the claim and recover its evidence at phone width |
| Keynote or landing page | The opening claim and the evidence that follows | Someone seeing it cold can explain why the claim holds |
| Visual essay | One playable cause and effect | Change the input, seek back and inspect the consequence |

## Run the first comparison locally

The core CLI requires Python 3.12 or later and Pillow. These commands prepare an assignment and direction board without calling a model. Open the outputs to see the evidence each study should cover. An agent or designer renders the actual alternatives.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install Pillow
cli=skills/dstack/scripts/dstack_cli.py
brief='A buyer must resolve an invoice price discrepancy before release.'
python "$cli" pitch-worlds "$brief" --mode operate --count 2 > directions.json
python "$cli" genome evolve --subject "$brief" --directions directions.json --out forks.json
```

Pass `--directions FILE` to validate alternatives written by your team or by the current Antigravity agent. Pass `--reference TEXT` to ground a direction in an existing design. An explicit `--gemini-model MODEL` on `pitch-worlds` requests a live Gemini-authored board. The command reports which path it used.

## Install and update

| Task | Command |
|---|---|
| Install all five skills for Antigravity App and CLI | `./install.sh` |
| Update core direction and review only | `./install.sh --only dstack` |
| Install a skill with its required local siblings | `./install.sh --only essay-gemini-art-director` |
| Install skills in a project | From the project directory, run `/path/to/dstack/install.sh --target workspace --only dstack` |
| Install to another agent or a chosen directory | `./install.sh --target codex`, `--target claude`, `--target cursor`, or `--target /path/to/skills` |
| Install the locked Node packages for local layout and 3D | `./install.sh --only dstack --with-runtime` |

The default destination is `~/.gemini/config/skills`, shared by the Antigravity App and CLI. Project installs use `.agents/skills`. When updating a suite previously installed in `~/.gemini/skills`, the installer links those selected suite copies to the shared location. A custom same-name skill is preserved and reported. Check the active source with `/skills` and refresh the CLI list with `/skills reload`. To deliberately install in another directory, pass its path via `--target`. Re-run the installer from the revision you want to use. It replaces the selected skill directories, including required siblings, so keep your project assets outside installed skills. [Antigravity discovery paths](https://antigravity.google/docs/customization-discovery/)

Examples in the sibling skills can use `DSTACK_SKILLS_DIR` to locate a project or custom install. Set it to the directory containing the installed skill folders.

Core direction and pixel tools run locally. Browser captures need Playwright and Chromium (`python -m pip install playwright` and `python -m playwright install chromium`). Use Node 22 for the full suite. `--with-runtime` installs npm dependencies under `~/.cache/dstack-runtime`. Some existing layout commands bootstrap that cache on first use. Use FFmpeg for MP4 export.

## Choose the next tool

| Need | Entry point |
|---|---|
| Direct, compare, and revise | [dstack](skills/dstack/SKILL.md) |
| Produce an interactive essay and check playback | [Visual Essay Studio](skills/visual-essay-studio/SKILL.md) |
| Compile a scroll essay from specifications | [Visual Essay](skills/visual-essay/SKILL.md) |
| Direct Google-generated raster, motion and audio assets | [Gemini Art Director](skills/essay-gemini-art-director/SKILL.md) |
| Adapt a visual reference, recipe or archive technique | [Tactic Composer](skills/essay-tactic-composer/SKILL.md) |

For editable HTML directions, `comp-sheet --manifest project.json --blind --out pinup.html --key-out private/key.json` captures their source renders for a blind vote. Share the HTML and retain the private key for interpreting the verdict. In Antigravity, save a screenshot as an image artifact to collect region comments. Carry the comment, revision, viewport and affected element into the next local proof. Inspect the candidate before promoting it. Try the bundled example to carry one masthead choice across two issues of a series, then accept or undo the revision. Use protected regions for a photographic `rebake`. [Runnable scoped revision](skills/dstack/references/scoped-revisions.md) · [Antigravity and Google model workflows](skills/dstack/references/workflows.md)

For cohesive photography, craft-object series, or fine-art plates (`--preset atelier-world`), distill reference boards into structured pigment/lighting/grain invariants via `dna extract`, explore wordless compositions via `collide --mode world`, shoot role-separated multi-reference series (`shoot --dna ... --ref material:... --session ... --backend gemini`), and extract lossless 3D surface normals, metric depth, or `regions.json` masks via `perceive`. [Living Darkroom](skills/dstack/references/living-darkroom.md)

For an offline evaluation, pass `--backend local` to `taste` and `jury`. Their legacy `auto` setting can use a live backend when credentials are available. A Google subscription in the host and a Developer API request have separate credentials and billing. Start from the account's available capabilities and record the actual backend and usage for every live comparison.

For a technical narrative, author each case as an input change and an observable consequence. The cinema example lets the viewer switch cases and inspect the resulting observation. Use the same data in the scene and its explanation. [Interactive cinema example](docs/agents-cinema.html)

## Studio examples

The gallery contains captured runs for layered illustration, interactive 3D, editorial covers and a blind pin-up. Reported scores belong to those individual studies. [Interactive examples](showcases/interactive/) · [Design outcome benchmark](benchmarks/design-outcomes/)

<details>
<summary>Open the studio gallery</summary>

### 0. *The Evolution of Agentic Systems* — 15-World Playable 3D Atlas (`world-media` + `cinema-bundle` + `cinema-qa`)
Live interactive 15-world 3D presentation (**[Open Live Playable 3D Atlas](https://vamsiramakrishnan.github.io/dstack/agents-cinema.html)**) enacting all 14 causal layers (`Autoregressive LLMs` → `Tool Calling` → `LLMs + Tool Calling` → `MCP Discovery` → `Closed Agentic Loop` → `Frameworks: LangGraph · ADK · CrewAI` → `MCP as Files & SKILL.md` → `Native SDKs` → `Code as Plan & Act` → `Sandboxed MicroVMs` → `Harnesses: Claude Code · Antigravity` → `Fleets of Harnesses` → `Self-Iterating Over Trajectories` → `Memories & Dreaming`). Features conflict-free 360° drag-orbit, `0.4×..2.35×` macro-to-wide dolly zoom into Nano Banana 3 Sobel PBR grain & 360° cycloramas, Gemini Omni 1.2 Flash live optical/dream portals, looping `-20 LUFS` Lyria soundscapes, and dynamic `45°` SVG leader-pin pop-up typography with playable counterfactual toggles.

### 0b. *Saturday Morning Run* — Image-First Web Transmutation (`dream-web` + `transmute-web` + `dom-audit`)
Live interactive non-box web app (**[Open Live Watercolor Field Atlas](https://vamsiramakrishnan.github.io/dstack/watercolor-run-atlas.html)** · [Interactive archive](showcases/interactive/image_first_watercolor_run.html)) built by **dreaming three full-page non-box studies first** in `gemini-nano-banana-3` (*Watercolor Lakeside*, *Botanical Ink Ridge Monograph*, *Drafting Vellum*), extracting WCAG 2.1 AA `<style id="dstack-tokens">` (`15.42:1` ink / `5.59:1` muted / `4.61:1` accent) and `objectBoundingBox` organic SVG masks + Adjacent Element SVG Masking (`#dstack-card-notch`), and binding clean text-free NB3 substrates onto live HTML/SVG route scrubbing, elevation/HR/pace ridge plots, counterfactual *Even-Split Baseline* intervention toggles, and responsive 3-width DOM gates (`1440×900`, `768×1024`, `390×844`).

![Image-First Web Transmutation Dream to Live DOM Proof](showcases/images/17_image_first_web_transmutation.jpg)

### 1. Three.js ↔ Nano Banana 3 Optical Bridge & Optical-Cinema Keynote (`three-stage`, `clay-bake`, `deck`)
Real-time `2.75D` volumetric parallax with `L0` → `PMREMGenerator` IBL + `ShadowMaterial` catcher + `L3` GLSL screen-space silk refraction, live Nano Banana 3 `clay-bake` (`10.75s`) projected back onto a free-orbiting Three.js 3D prism, and a 5-slide Optical-Cinema Keynote (hero image, dependency graph, contours and an authored comparison of the moved and rebaked composites).

![Three.js and Nano Banana 3 Optical Bridge Live Proof](showcases/images/01_threejs_nb3_bridges.jpg)

> **Interactive zero-CDN HTML demos included in [`showcases/interactive/`](showcases/interactive/):**
> - [`three_stage_275d_demo.html`](showcases/interactive/three_stage_275d_demo.html) — Drag to orbit `±18°`, toggle `[O]` GLSL Silk Refraction, `[G]` Notan, `[Space]` Drift
> - [`clay_bake_projected_3d_demo.html`](showcases/interactive/clay_bake_projected_3d_demo.html) — Orbit the fluted cobalt prism & patina bronze plinth wrapped in live NB 3 camera-projected UVs
> - [`cinema_keynote_deck_demo.html`](showcases/interactive/cinema_keynote_deck_demo.html) — Press `[W]` Slide Wall, `[G]` Notan, `[O]` Optical Pass, `[P]` Presenter Notes, and choose a case to inspect its observation

---

### 2. Obsessive Artist 3-Stage Optical-Pass & Round-Trip Physics Re-Bake (`decompose` → `sandwich --optical-pass` → `rebake`)
This study moves a chrome sphere across a travertine surface and recomputes its contact shadow, mirror reflection and amber bounce light. Compare the rendered images at the object boundary. Current `rebake --regions` can check protected content against the source before writing the result.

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

### 7. Atelier Worlds, World DNA Distillation & Promptable 3D Perception (`dna extract` → `shoot` → `perceive`)
Live `2K` (`1530 × 2720`, `9:16`) Nano Banana 3 plates generated from distilled World DNA (`gemini-4-hydrogen` + `gemini-embedding-2` taste manifolds, `--preset atelier-world`), paired with pixel-aligned 3D camera-space surface normals and referring segmentation (`regions.json` protected box `[239, 1071, 1299, 1914]`).

| Material-Culture Graft (`SHIP_APPROVED`, `ΔE=52.6`) | Provençal Plein-Air Oil Anachronism (`ΔE=72.5`) |
|---|---|
| ![Atelier Beaded Rangefinder](showcases/images/13_atelier_beaded_rangefinder.jpg) | ![Provencal Oil Anachronism](showcases/images/14_provencal_oil_anachronism.jpg) |

| Promptable 3D Surface Normals (`perceive --mode normals`) | Referring Segmentation Mask (`perceive --mode segment`) |
|---|---|
| ![NB3 3D Surface Normals](showcases/images/15_nb3_perceive_3d_normals.jpg) | ![NB3 Segmentation Mask](showcases/images/16_nb3_perceive_segment_mask.png) |

</details>

## Validate a checkout

```sh
python3 -B -m unittest discover -s tests -v
python3 -B -m unittest discover -s skills/dstack/tests -v
python3 -B -m unittest discover -s skills/visual-essay-studio/tests -v
```

The CI workflow installs Python, Chromium and Node dependencies before the suites. The unit tests check behavior. The design benchmark compares judged outcomes under a fixed brief and budget. [CI workflow](.github/workflows/ci.yml) · [MIT license](LICENSE)
