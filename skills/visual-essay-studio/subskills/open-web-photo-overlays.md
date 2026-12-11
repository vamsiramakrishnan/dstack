# Sub-Skill: Open-Web & Public-Domain Archival Photography → `Gemini Omni` Reader → `Nano Banana` Overlays & Geometric Match-Cuts (Mode C)

Real open-web and public-domain archival photography carries documentary truth, light, and historical craft that pure synthesis rarely matches — yet slapping CSS text cards over raw photos produces blog slop, while unconstrained image-to-image restyling hallucinates faces and landmarks.

Within the **4-Axis Composable Operator Grammar**, Mode C is the fast-path pipeline pairing **`archival-pd`** (`bin/vstudio archives`) or **`open-photo`** source matter with **composable SDK lenses** (`two-register-duality`, `geometric-anchor-match-cut` via `bin/vstudio match-cut`, `scalar-field-quantize`, `ordered-dither-print`, or `custom(...)`), **`Gemini Omni Flash`** (perceptual reader, semantic subtractor, anchor grounder, and QA auditor), **`Nano Banana 3` (`gemini-nano-banana-3`) / Pro / 2 Lite** (typed JSON printmaker, native `RGBA` / `decompose` / `svg-layer`, and creative overlay renderer), and **subject-derived substrates** — using **1P Google generative media ONLY**.

---

## 1. Tier 0 Physics vs. Tier 1 Editorial Craft Defaults (Zero Slop, Intentional Overrides Allowed)

Never prompt creative overlays with vague adjectives (*"clean, minimalist, aesthetic"*). Separate **Tier 0 unbreakable physics** from **Tier 1 editorial defaults**:

### 1.1 Tier 0 · Unbreakable Physics (Never Override)
- **Zero Technical Failures**: `0` console/page errors, `0` broken image/asset loads, `0px` horizontal overflow (`1440×900` & `390×844`), `0` accidental text overlaps.
- **Legible Contrast**: `>= 4.5:1` contrast for all readable text against its active substrate/zone, verified by `dstack_cli.py contrast`.
- **Deterministic Clock & Registration**: `100%` deterministic `window.renderAt(t)` (`M50 <= 0.6`, `M51 = 0`), `<= 2px` registration on peel, grid, and `archival-match-cut` transitions.
- **Verified Licenses & Provenance**: Every external or archival plate logged in `<project>/assets/manifest.json` (`source_url`, `archive`, `creator`, `license`, `dims`, `retrieved_at`); zero bypass of logins, paywalls, CAPTCHAs, or `401`/`403`/`429` blocks.

### 1.2 Tier 1 · Editorial Craft Defaults (Overridable With Declared `taste.md` Contract)
These measured ranges are the default Mode C museum-print baseline. An agent may deliberately break any Tier 1 default (e.g., high-chroma Riso poster, dense contact-sheet grid, edge-to-edge cyanotype diptych) **only** by declaring an explicit falsifiable replacement invariant in `taste.md` (e.g. `override: accent_cap -> duotone_balance [35%..45%]`, `override: negative_space -> contact_sheet_grid [12..16 frames, 6px gutter]`) and passing `dstack_cli.py pixel-audit --override ...` + `pixel-court`:

| Measured Property (Tier 1 Default) | Default Empirical Target Range | Why It Works by Default |
|---|---|---|
| **Aspect Ratio (Editorial Plate)** | `3:4` (`0.750`) portrait print or `16:9` essay hero stage | Vertical `3:4` balances tall architectural/portrait anchors against breathing substrate; `16:9` pairs left/right, grid, peel, or match-cut registers. |
| **Photo / Substrate Split (`diptych-distillation`)** | **`49%–53%` real photo / `47%–51%` textured substrate** (`0px` border divider) | A dense photographic upper half balances an ultra-sparse lower half near a clean `50/50` substrate cut. |
| **Distilled Negative Space** | **`90%–95%` unobstructed substrate** (`>= 82%` default floor) | Extreme negative space turns a tiny miniature or field-grid echo into a museum object instead of a crowded collage. |
| **Miniature Echo Footprint** | **`4.5%–8.5%` of lower-register area** (`20%–47%` width, `17%–24%` height), centered at `(cx ≈ 0.49, cy ≈ 0.77–0.79)` | Optical center sits slightly below the lower-half midpoint so a tranquil substrate band cushions the photograph's bottom edge. |
| **Tactile Substrate Micro-Grain** | Subject-derived substrate (or adaptive preset), **micro-grain `luma_std = 3.0–4.5`** (`[1.8, 7.5]` pass band) | Kills sterile flat `#FFFFFF` / `#000000` digital flatness (`std = 0`) without muddy grunge (`std > 12`). |
| **Typographic Restraint** | **`2–4` words + trailing period** (e.g., `"HELD IN BLOOM."`, `"NOCTURNE IN BRASS."`), wide-tracked uppercase serif (`0.22–0.32em`), `y ≈ 93%–94%`, width `17%–32%` | Whisper-quiet literary voice; zero subtitles, zero watermarks, zero pill badges, zero modern graphic clutter. |
| **Semantic Subtraction Law** | Strip **`>= 60%` of background clutter** (sky, railings, signage, wires) in distilled echoes while keeping **100% of iconic silhouettes + poetic cast shadows** | *Abstraction with fidelity*: documentary reality in Register 1, distilled essence in Register 2. |
| **Calm Ground & Accent Cap** | `calm_ground_ratio >= 0.55`, `accent <= 2%` | Prevents neon visual noise unless intentionally replaced by a declared `taste.md` `override:`. |

---

## 2. Public-Domain Sourcing (`bin/vstudio archives`) & Subject-Derived Substrates

### 2.1 The 10 Public-Domain Archives (`bin/vstudio archives`)
Query real historical plates, scientific photography, blueprints, astronomical surveys, and museum specimens programmatically via **`bin/vstudio archives`** (never scrape gated stock sites):

| Tier | Archive ID | Collection Scope | Auth / Env Key |
|---|---|---|---|
| **Keyless (6)** | **`wikimedia`** | Wikimedia Commons (*Featured Pictures*, *Quality Images*, historical diagrams & CC0/PD scans) | None *(keyless)* |
| **Keyless (6)** | **`met`** | The Metropolitan Museum of Art Open Access (CC0 fine art, metalwork, textiles, prints) | None *(keyless)* |
| **Keyless (6)** | **`loc`** | Library of Congress Digital Collections (historic architecture, maps, FSA/OWI photography, patents) | None *(keyless)* |
| **Keyless (6)** | **`nasa`** | NASA Image & Video Library (planetary, Webb/Hubble, orbital, engineering test plates) | None *(keyless)* |
| **Keyless (6)** | **`internet-archive`** | Internet Archive (public-domain scientific plates, woodcuts, rare periodicals, botanical folios) | None *(keyless)* |
| **Keyless (6)** | **`nga`** | National Gallery of Art Open Access (CC0 paintings, engravings, photographic works) | None *(keyless)* |
| **Optional Env-Key (4)** | **`smithsonian`** | Smithsonian Open Access (natural history, aerospace, cultural artifacts, microscopy) | `SMITHSONIAN_API_KEY` |
| **Optional Env-Key (4)** | **`rijksmuseum`** | Rijksmuseum Collection (Dutch masters, maritime cartography, decorative arts, printmaking) | `RIJKSMUSEUM_API_KEY` |
| **Optional Env-Key (4)** | **`europeana`** | Europeana Cultural Heritage (pan-European manuscripts, architectural drawings, early photography) | `EUROPEANA_API_KEY` |
| **Optional Env-Key (4)** | **`nypl`** | New York Public Library Digital Collections (stereographs, city atlases, botanical & type specimens) | `NYPL_API_TOKEN` |

```bash
VSTUDIO="${DSTACK_SKILLS_DIR:-$HOME/.gemini/config/skills}/visual-essay-studio/bin/vstudio"
python3 -B "$VSTUDIO" archives sources                                       # inspect all 10 providers & key status
python3 -B "$VSTUDIO" archives search "solar eclipse" --sources nasa,loc,wikimedia --limit 12 > /tmp/items.json
python3 -B "$VSTUDIO" archives fetch /tmp/items.json assets/archives/        # downloads plates + writes manifest.json provenance
```

- **Hard Quality & Compliance Floor (Tier 0)**: Reject watermarked previews, UI-chrome screenshots, heavy JPEG artifacts, or images `< 800 px` on the long edge (warn `< 1200 px`). Always run `bin/vstudio overlay inspect <source_img>` and record provenance (`source_url`, `archive`, `creator`, `license`, `dims`, `retrieved_at`) in `<project>/assets/manifest.json`.

### 2.2 Subject-Derived Substrates & Adaptive Substrate Polarity Law
Derive substrate physics first from the **Wave 0 Subject Epistemology Probe** (e.g., *Prussian-blue cyanotype rag*, *darkroom silver-gelatin contact sheet*, *sumi ink mulberry paper*, *oscilloscope phosphor*, *etched brass*, *nocturnal obsidian*). When falling back to adaptive photo-mounted presets via `bin/vstudio overlay inspect`, derive `color_chord.substrate_preset` programmatically from measured luminance and warmth (`R - B`) — **never** force `#F1E0CC` warm cream onto dark or icy scenes:

| `substrate_preset` | Paper / Mount Hex | Ink Hex | Selection Rule (Measured from Source Photo) |
|---|---|---|---|
| **`warm-ivory`** *(Default for warm daylight)* | `#F1E0CC` | `#5C493A` | Warm daylight / golden-hour / sunlit terracotta (`mean_luma >= 95`, `R > B`). |
| **`cool-vellum`** | `#ECECE6` | `#2B3238` | Overcast, snow, coastal mist, slate, architectural stone (`mean_luma >= 95`, cool/neutral). |
| **`botanical-cream`** | `#F4F1E6` | `#243028` | Organic specimens, foliage, herbarium, natural-history plates (`mean_luma >= 95`, botanical chord). |
| **`obsidian-mount`** | `#12151B` | `#EDE8DE` | **Nocturnal, deep-space, dark jazz club, stage-lit, low-key interiors** (`mean_luma < 95`, `>= 4.5:1` contrast). |
| **`custom(...)`** | *Subject-derived* | *`>= 4.5:1` contrast* | Cyanotype, darkroom contact sheet, sumi rag, etched brass, etc. verified via `dstack_cli.py contrast`. |

---

## 3. Stage 1 · `Gemini Omni` Perceptual Reader (`photo_reading.json`)

Never fire a static hardcoded prompt at arbitrary photos. **`Gemini Omni`** inspects the real image via `view_file` (paired with `bin/vstudio overlay inspect` measurements) and emits a structured **`photo_reading.json`** BEFORE calling `Nano Banana` or `bin/vstudio match-cut`:

### 3.1 Candidate Suitability Triage (Score `1–5` each; reject `< 18/25` or any `<= 2`)
1. `lighting_clarity` — Clear directional light (golden hour, crisp shadow projection, stage key, studio key) vs. flat muddy exposure.
2. `figure_ground_sep` — Unmistakable iconic silhouette (person, landmark, tree, instrument, vessel, shadow pair, geometric disk/axis) separable from background clutter.
3. `chromatic_cohesion` — Natural 2–4 hue harmony without garish oversaturated HDR clipping.
4. `negative_space_pocket` — Clean sky, wall, water, or deep shadow zones where typography or graphic leaders can breathe (`>= 4.5:1` contrast).
5. `cleanliness` — Zero watermarks, zero baked text watermarks, crisp optical focus.

### 3.2 `photo_reading.json` Schema (Contract Between `Omni`, `Nano Banana` & `match-cut`)
```json
{
  "source_image": "assets/source_kaohsiung.jpg",
  "subject_type": "architecture",
  "triage_score": 23,
  "hero_subject_box": [110, 120, 880, 910],
  "match_cut_anchor": { "type": "axis", "x": 0.48, "y": 0.50, "radius_or_span": 0.36, "angle_deg": 0.0 },
  "preserve_anchors": [
    "85 Sky Tower terraced terracotta-brown spire on left-center",
    "Sunlit reflective white rectangular tower at center-right",
    "Muted blue-teal glass tower on right",
    "Focus 13 geometric white truss pavilion roof with red trapezoidal caps"
  ],
  "subtract_noise": [
    "Foreground chrome metal waterfront railing",
    "Commercial signage panels ('FOCUS 13', shop logos)",
    "Peripheral mid-rise beige apartment blocks at far left and right edges",
    "Blue gradient sky"
  ],
  "safe_negative_zones": [
    { "id": "sky_upper_left", "box_2d": [40, 40, 240, 340], "mean_hex": "#5E7B96", "ink_polarity": "light" },
    { "id": "sky_upper_right", "box_2d": [40, 680, 210, 960], "mean_hex": "#5A7894", "ink_polarity": "light" }
  ],
  "horizon_y": 0.50,
  "light_vector_deg": 215,
  "lighting_mood": "warm late-afternoon golden-hour sunlight with soft architectural shadows",
  "color_chord": {
    "substrate_preset": "warm-ivory",
    "paper_hex": "#F1E0CC",
    "ink_hex": "#5C493A",
    "primary_palette": ["warm ivory", "sand beige", "muted terracotta", "dusty blue", "soft gray", "faded olive"],
    "lifted_accent_hex": "#C84B31"
  },
  "poetic_caption": "CITY IN SOFT LIGHT.",
  "recommended_archetype": "diptych-distillation"
}
```
> **Crucial `Omni` Detail**: When cast shadows are narratively iconic (e.g., long street shadows or a stage beam), keep them inside `preserve_anchors[]` while putting bland clutter inside `subtract_noise[]`.

---

## 4. Stage 2 · The 7 Composable Creative Overlay Archetypes & `bin/vstudio match-cut`

Route each open-web or archival plate to the archetype (or cross-operator hybrid) that honors its subject, polarity, and narrative role:

| Archetype ID | Visual Grammar | `preserve_original_composition` | Best For |
|---|---|---|---|
| **`diptych-distillation`** | **Two-register `50/50` vertical print**: graded 35mm real photo on top; vast adaptive substrate (`>= 82%` empty, target `90–95%`) + tiny centered gouache/ink echo stripping `subtract_noise[]` + wide-tracked `2–4` word serif caption below. | `false` *(restage into 2-register poster)* | Architecture, portraits, street moments, nocturnal clubs (`obsidian-mount`), chapter openers. |
| **`z-depth-sandwich`** | **Depth-occluded display typography**: oversized Didone/grotesque headline positioned *behind* the foreground subject silhouette + quiet micro-copy inside `safe_negative_zones[]`. | `true` *(or controlled crop)* | Hero cover plates, fashion/botanical essays, iconic single-subject statues or peaks. |
| **`tactile-field-annotation`** | **Naturalist / architectural marginalia overlay**: real photo graded to quiet matte film + surgical `1px` `45°` SVG callouts, `8 fps` `Rough.js` hand-inked force/shadow diagrams, and specimen labels strictly in `safe_negative_zones[]`. | `true` *(1:1 pixel lock)* | Science/engineering photo essays, historical anatomy, urbanism explainers. |
| **`optical-cutout-plate`** | **Archival museum specimen plate**: real subject enlarged in lower 2/3 over subject-derived substrate, giant occluded serif word behind it, two understated poetic lines, and a crisp tiny bordered `"ORIGINAL"` photo thumbnail in upper right. | `false` *(re-mount onto museum plate)* | Botanical, artifact, culinary, craft, and zoological visual essays. |
| **`reality-to-model-peel`** | **Pixel-registered `1:1` twin + depth peel**: `Nano Banana` generates an exact composition-locked gouache OR architectural schematic twin + grayscale depth map so live WebGL (`holographic-depth-transition`) peels real photography into art/model on scroll or drag. | **`true` (STRICT 1:1)** | Interactive scroll essays bridging Documentary Reality → Abstract Model / Diagram. |
| **`field-grid-distillation`** | **Procedural `mode: 'image'` dot / contour / hatch grid distillation**: samples luminance, edge gradients, or depth from the source plate into an ordered procedural field-grid over the substrate (`procedural-field-grid` tactic / `field-grid` recipe) on `window.renderAt(t)`. | `true` *(or 50/50 restaged)* | Acoustic/optical photography, topography, astronomical/microscopy plates, nocturnal studies. |
| **`archival-match-cut`** *(7th Archetype)* | **Geometric-anchor-registered archival sequence (`bin/vstudio match-cut`)**: aligns `4–24` public-domain plates across centuries/scales onto one shared geometric invariant (`circle`, `horizon`, `axis`, or `bbox`) and cuts rhythmically on `window.renderAt(t)` (`archival-match-cut.html` tactic / `match-cut` recipe) with optional `field-grid` or hairline telemetry bridge. | **`true` (GEOMETRIC LOCK)** | Cross-century visual history, astronomical/anatomical morphology, architectural proportion evolution, rhythmic cinema essays. |

### 4.1 Geometric Anchor Registration (`bin/vstudio match-cut`)
For **`archival-match-cut`** (and cross-operator hybrids like `archival-pd` + `geometric-anchor-match-cut` + `scalar-field-quantize`), never eye-ball manual CSS offsets! Register every plate deterministically via **`bin/vstudio match-cut`** across four geometric anchor modes:
- **`circle`** — Concentric lock `(cx, cy, r)` for eclipses, domes, astrolabes, lenses, pupils, diatoms, compasses, and petri dishes.
- **`horizon`** — Level datum lock `(horizon_y, tilt_deg)` for seascapes, geological strata, bridges, skylines, and atmospheric layers.
- **`axis`** — Principal symmetry lock `(axis_x, axis_y, angle_deg, span)` for spires, cathedral naves, botanical stems, rockets, and skeletal columns.
- **`bbox`** — Normalized specimen envelope `(x0, y0, x1, y1)` for comparative plates, typographic punches, tools, and manuscript folios.

```bash
VSTUDIO="${DSTACK_SKILLS_DIR:-$HOME/.gemini/config/skills}/visual-essay-studio/bin/vstudio"
python3 -B "$VSTUDIO" match-cut detect assets/archives/plate_00.jpg --mode circle
python3 -B "$VSTUDIO" match-cut register assets/archives/*.jpg --mode circle --curve accelerate --duration 5.0 --out assets/match_cut/
```
Every registered plate exports normalized `(scale, tx, ty, rot_deg)` transforms so `archival-match-cut.html` / the `match-cut` recipe executes sub-`2px` cuts synced to `timing.json` beats and `window.renderAt(t)`.

---

## 5. Layer 3 · Optional Named Preset Skins (`e.g.` — Never Mandatory)
- **e.g., *@maercihh Cotton Diptych***: `diptych-distillation` + `warm-ivory` cotton paper (`#F1E0CC`, `luma_std = 3.0–4.5`) + gouache miniature echo (`4.5%–8.5%` footprint) + muted umber wide-tracked serif caption.
- **e.g., *GridPlayground Field-Grid***: `field-grid-distillation` (`mode: 'image'`) mapping photo luminance/contours to dot radius, hatch angle, or iso-contour spacing on `window.renderAt(t)`.
- **e.g., *Observatory Contact Match-Cut***: `archival-match-cut` (`circle` anchor) across `nasa` + `loc` + `wikimedia` plates over `obsidian-mount` with hairline degree ticks synced to `window.renderAt(t)`.

---

## 6. Stage 3 · Shaping `Nano Banana 3`: Typed JSON Compiler, `decompose` & Optical-Pass Coupling

Prose prompts leak clutter, invent buildings, and blow up miniatures to 70% of the canvas. Always compile `photo_reading.json` into a **typed JSON prompt spec** via `bin/vstudio overlay compile-prompt` before invoking **`Nano Banana 3`** (`gemini-nano-banana-3`, `131K` input context) or `Nano Banana Pro` with `ImagePaths: [source_image]`:

### 6.1 Five Non-Negotiable `Nano Banana 3` Shaping & Layering Rules
1. **Decouple Identity Lock from Composition Lock**: Pass `use_uploaded_image: true`, `preserve_subject: true`, `preserve_recognizable_landmarks: true`, paired with `preserve_original_composition: false` (restaged diptych/plate) OR `true` (pixel-aligned peel/annotation/field-grid/match-cut), plus explicit `preserve_anchors[]` and `subtract_in_echo[]`.
2. **Enforce Explicit Proportional & Negative-Space Budgets**: State exact percentage splits (Tier 1 defaults or your declared `taste.md` `override:` contract) and zero hard border line unless explicitly required.
3. **Use `dstack decompose` + Optical-Pass Coupling for `z-depth-sandwich` & `reality-to-model-peel`**: Pull de-occluded `L0` substrates and real `RGBA` foregrounds (`L1..LN`) in one call via `dstack_cli.py decompose` (check `alpha_bbox_norm` in `layers_manifest.json` for drift; use `dstack_cli.py matte` for strict 1:1 studio cutouts), couple `Z2` ink (`multiply`) + normal-map `<feDisplacementMap>` refraction + `Z5` unifying grain via `dstack_cli.py sandwich --bg-plate --optical-pass`, and reserve `dstack_cli.py rebake` (`thinking_level="high"`, ~60–90s) strictly as a final-stage light/reflection pass after layout locks (never on `dense-instrument` schematics).
4. **Unify Both Registers Under One Physical Press**: Lift `color_palette.primary` directly from the photo's PIL/Omni reading, select the subject-derived or adaptive `substrate_preset`, match lighting across registers, and declare `rendering.texture` matched to the substrate.
5. **Static Print Bake vs. Live Interactive DOM / `svg-layer` Split (CRITICAL!)**:
   - **Static Print Export**: Use **`Nano Banana 3`** (or `Nano Banana Pro`), quote exact caption text, set `additional_text: "none"`, and OCR-verify every glyph via `Gemini Omni`.
   - **Interactive Web Visual Essay (Default)**: Compile with **`--live-dom-text`** (`typography.text = "NONE"` + zero baked letters constraint) or draft editable vector layers with `dstack_cli.py svg-layer` (`generation_config.image_config.task="svg_layering"`) so vector DOM/SVG owns responsive serif typography, contrast (`>= 4.5:1`), and interactive anchor choreography.

### 6.2 Model Routing (1P Google Generative Media ONLY)
| Step | 1P Google Model | Why |
|---|---|---|
| Perceptual reading, triage, `box_2d`, geometric anchors, semantic subtraction & QA audit | **`Gemini Omni Flash`** | Fast multimodal spatial grounding + structured JSON + OCR verification. |
| Primary essay plates, native `RGBA` cutouts (`background="transparent"`), single-call `decompose`, `svg-layer`, soft-mask doodle edits & final-stage `rebake` | **`Nano Banana 3`** (`gemini-nano-banana-3`) | `131K` input context, native 4-channel `RGBA`, single-call layer peeling, editable SVG layering, and Thinking-mode optical physics re-bake. |
| Alternate static print poster with baked display serif (`diptych-distillation`, `optical-cutout-plate`) | **`Nano Banana Pro`** | Alternate Thinking-mode typography and layout option when A/B testing static print plates. |
| Rapid `3`-option Divergence Quota art-direction fork (`W0.5_VISUAL_FORK`: A / B / Wildcard C) | **`Nano Banana 2 Lite`** | Fast multi-variant visual exploration before locking the final plate grammar. |

---

## 7. Stage 4 · Closed-Loop `Gemini Omni` Parity Gate (`G_OVERLAY_PARITY`) & Living Essay Escalation

Every generated overlay or registered archival sequence MUST pass deterministic (`bin/vstudio overlay audit` / `bin/vstudio match-cut register` `max_jitter_px <= 2.0` + `dstack_cli.py contrast` / `pixel-audit`) and multimodal (`Gemini Omni` side-by-side `view_file`) checks before entering `dist/` or MP4 export:

| Gate | Tier | Check | Pass Criterion |
|---|---|---|---|
| **O1 · Identity & Landmark Lock** | Tier 0 | Compare source plate vs. upper photo & lower echo | Zero invented landmarks, zero face distortion, every item in `preserve_anchors[]` recognizable. |
| **O2 · Semantic Subtraction** | Tier 1 *(overridable)* | Inspect distilled echo against `subtract_noise[]` | Background clutter stripped cleanly (`>= 60%`) — NOT a lazy shrunken thumbnail (or matches declared `override:`). |
| **O3 · Negative Space & Scale** | Tier 1 *(overridable)* | `bin/vstudio overlay audit` / `dstack_cli.py pixel-audit` | Default: split `44%–62%`, negative space `>= 82%` (target `90–95%`), miniature width `<= 52%`, `cx ∈ [0.43, 0.57]`; or passes declared `taste.md` `--override`. |
| **O4 · Cross-Register Tactile Unity** | Tier 1 *(overridable)* | Substrate `luma_std` + visual inspection | Substrate micro-grain `luma_std ∈ [1.8, 7.5]`, polarity/material matched to subject without harsh CGI clash. |
| **O5 · Typographic Integrity & Contrast** | Tier 0 | `Gemini Omni` OCR + `dstack_cli.py contrast` | Exact verbatim spelling (or zero baked text when `--live-dom-text`), zero extra logos/gibberish, **`>= 4.5:1` contrast**. |
| **O6 · Registration, Provenance & Clock** | Tier 0 | `bin/vstudio qa` + `match-cut register` + `seek-gate` | `max_jitter_px <= 2.0` on peel/grid/`archival-match-cut`, `0px` overflow, `0` console/asset errors, `M50 <= 0.6`, verified `<project>/assets/manifest.json` licenses. |

### Escalating Static Plates into Living Visual Essays (`diptych-photo-distillation.html` / `procedural-field-grid.html` / `archival-match-cut.html`)
Never stop at a frozen PNG gallery! Wire Mode C overlays and archival match-cuts into `sdk/js/bus-runtime.js` (`window.renderAt(t)` + `createElementBus`):
1. **Cross-Register Anchor Linking**: Hovering or scrubbing an anchor (`box_2d` from `photo_reading.json`) highlights its distilled silhouette or field-grid cluster via a hairline `1px` `var(--ink)` bracket + quiet field note (`0` opaque modal boxes).
2. **Scroll-Driven Peel, Grid Sweep, or Rhythmic Match-Cut**: Scrub `p ∈ [0..1]` to peel photography into model (`holographic-depth-transition.html`), quantize into iso-contours (`procedural-field-grid.html`), or fire beat-locked geometric match-cuts (`archival-match-cut.html`).
3. **Deterministic Director's Cut MP4 Export**: Drive optical focus pulls, match-cut beats, and quiet `Lyria` ambient stems (`-20 LUFS`) through `window.renderAt(sec)` (`bin/vstudio render-mp4`) and watch end-to-end via `view_file`.
