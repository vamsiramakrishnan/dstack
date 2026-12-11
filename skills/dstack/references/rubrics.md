# dstack v4.0.0 Perceptual Rubrics, Medium Split & Z-Sandwich Contracts

Cross-domain perceptual targets, Tier 0 vs Tier 1 governance, Native Medium Split routing, Alpha Keying & 5-Plane Z-Sandwich contracts, chromatic hue-cluster presets, polar-opposite collision axes, zero-adjective critique translations, and structural enforcement rules.

---

## Tier 0 vs Tier 1 Governance

Every `grammar-lock` contract splits invariants into unbreakable optical physics (**Tier 0**) and overridable craft defaults (**Tier 1**):

| Tier | Rule ID | Metric / CLI Check | Default Threshold | Overridable? | Failure Meaning |
|---|---|---|---|---|---|
| **T0** | `T0-wcag-body` | `contrast <fg> <bg>` (`aa_normal`) | `>= 4.5:1` | **NEVER** | Body copy illegible |
| **T0** | `T0-wcag-display` | `contrast <fg> <bg>` (`aa_large`) | `>= 3.0:1` | **NEVER** | Display type or iconography illegible |
| **T0** | `T0-figure-ground` | `pixel-audit` (`figure_ground_delta_e`) | `>= 12.0` | **NEVER** | Subject collapses into ground |
| **T0** | `T0-non-flat` | `pixel-audit` (`luma_std` / `ΔE`) | `luma_std >= 2.0` or `ΔE >= 12` | **NEVER** | Blank, washed-out, or dead frame |
| **T0** | `T0-valid-dimensions` | `pixel-audit` (`width`, `height`) | `>= 32x32 px` | **NEVER** | Truncated or degenerate plate |
| **T0** | `T0-seek-parity` | `M50` deterministic `renderAt(t)` | `<= 0.6` | **NEVER** | Timeline scrubbing / replay diverges |
| **T1** | `T1-calm-ground` | `pixel-audit --min-calm` | `>= 0.55` | Yes (`override:`) | Cluttered field without breathing room |
| **T1** | `T1-accent-share` | `pixel-audit --max-accent` | `<= 0.02` (`C* > 38`) | Yes (`override:`) | High-chroma accents drown hierarchy |
| **T1** | `T1-bg-grain` | `pixel-audit --min-grain` | `>= 0.0` (2.0–5.0 tactile) | Yes (`override:`) | Plastic flat ground where tactile stock belongs |
| **T1** | `T1-portfolio-de` | `diversity-check --min-palette-de` | `>= 14.0` | Yes (`override:`) | Series collapsed into one repetitive palette |
| **T1** | `T1-polarity-spread` | `diversity-check --min-polarity-spread` | `>= 0.0` (`>= 0.5` mixed) | Yes (`override:`) | Entire portfolio locked to one value key |

### Declared Tier 1 Override Contract Template

Never relax a Tier 1 threshold silently. Declare the contract in the critique, CLI invocation, and `visual-ledger`:

```text
override:T1-calm-ground=0.28 | subject-epistemology: dense 18th-century copperplate bathymetric map requires engraved contour line-work across 72% of plate | T0-safeguard: title cartouche boxed in #F6F3EB pocket with 11.4:1 contrast and ΔE=68 figure-ground separation
```

Matching CLI invocation:

```bash
scripts/dstack_cli.py pixel-audit bathymetry.png \
  --override "min_calm=0.28:copperplate-bathymetric-map" \
  --override "max_accent=0.06:depth-contour-scale"
```

---

## Native Medium Split Matrix

Route every brief to the medium whose native physics match its hardest constraint before producing the first full plate:

| Medium Route | When to Choose | Native Strengths | Hard Avoids / Escalation Trigger | Mandatory Verification Gates |
|---|---|---|---|---|
| **Pure Raster** (Nano Banana / generative plate) | Full-bleed cinema stills, painterly or photographic plates, organic atmospheric light, zero text or one loose quoted display word | Continuous tonal falloff, volumetric optics, physical macro texture in a single pass | Never prompt `< 10px` billing/colophons, strict multi-line grids, or tight Z-occlusion after 2 failed passes -> **Promote to Hybrid Z-Sandwich** | `view_file` PNG inspection, `pixel-audit --preset`, `safe-zone` |
| **5-Plane Hybrid Z-Sandwich** (`matte` + `sandwich`) | Editorial covers, exhibition posters, archival specimen plates needing live display type *behind* a macro subject (`Z2` under `Z3`), exact slot-count parity, or razor-sharp `< 10px` colophons (`Z4`) | Photographic macro realism on `Z3` + deterministic CSS/SVG typography, exact kerning, physical Z-depth occlusion, zero text garbling | Never shoot the raster plate with baked-in text, noisy backgrounds, or mismatched key-light direction | `view_file` on `matte` WebP + Playwright PNG, 3D exploded Z-stack check, `[G]` notan, `pixel-audit`, `safe-zone` |
| **Pure Code / Interactive** (HTML/CSS/SVG/Canvas/Three.js) | Product UI, dashboards, data visualizations, typographic systems, scrollytelling essays, deterministic shaders & motion | Responsive reflow, crisp vector geometry, live data binding, deterministic `renderAt(t)` (`M50 <= 0.6`), WCAG-locked tokens | Never fake photographic macro craft with clumsy CSS gradients or slap dark scrims over busy containers | `contrast`, Playwright multi-viewport PNG + `view_file`, `pixel-audit`, `pixel-diff`, `M50` seek parity |

---

## Alpha Keying, Nano Banana 3 Decompose & Optical-Pass Z-Sandwich Contract

Exact compositing rules for [`matte` / `decompose` + `sandwich --optical-pass`](playbooks.md#24-matte--decompose--sandwich---optical-pass--5-plane-hybrid-z-sandwich-compositing):

### Foreground Alpha Acquisition Modes (`matte` vs `decompose` vs Native `RGBA`)

| Acquisition Mode | Ideal Plate & Studio Ground | Mechanics | Paired Optical Coupling & Pitfall Guard |
|---|---|---|---|
| **NB 3 Native `RGBA`** (`background="transparent"`) | Fresh text-free studio props, glass, ceramics, botanicals generated on demand | 4-channel `RGBA` emitted directly from `gemini-nano-banana-3` (`~0.3%` AA edge, zero backdrop spill) | Drops straight onto `Z3`; pair with `sandwich --optical-pass` for contact shadow/grain coupling |
| **`decompose`** (`gemini-nano-banana-3`) | Existing photographs, editorial covers, or multi-prop scenes needing de-occluded `Z0` + translucent `Z3` | Single-call `"Decompose the layers in this image."` returning `L00` RGB background + `L01..LNN` `RGBA` planes + `layers_manifest.json` | Always inspect `alpha_bbox_norm` for subtle prop re-centering; use `matte` when strict 1:1 studio registration is required |
| **`matte --mode optical`** | Translucent glass, bioluminescence, neon/gel bloom, smoke, dark-rim reflections shot text-free on pure **`#000000`** | Continuous luminance-derived optical alpha preserving soft refraction, volumetric glow, and semi-transparent falloff | Pair on `Z3` with `mix-blend-mode: screen` / `lighten` (dark grounds) or `multiply` (light rag); never hard-threshold |
| **`matte --mode solid`** | Opaque stone, brass, porcelain, botanicals shot text-free on pure **`#000000`** or **`#FFFFFF`** | Exterior BFS flood-key + interior **hole-fill** + edge feather + color decontamination | Strict 1:1 pixel registration; inspect at 2× zoom for zero halo or punched-out specular highlights |

### 5-Plane Depth Stack (`Z0`–`Z4` + `Z5` Optical Unifier) & Verification

| Plane | Role | Studio Responsibility & Optical-Pass Constraint |
|---|---|---|
| **`Z0` Substrate** | Ground / de-occluded plate | De-occluded `L0` photo (`--bg-plate`) or procedural CSS/SVG cotton rag / obsidian sweep; sets polarity and `calm_ground_ratio` |
| **`Z1` Graphic Field** | Structural shape | Crisp SVG flat disc, Suprematist block, margin frame, or calibrated rule grid |
| **`Z2` Display Type (Behind)** | Optically coupled masthead | Live HTML/SVG display type with `mix-blend-mode: multiply` + `0.45px` press bleed on light grounds and normal-map `<feDisplacementMap>` refraction behind translucent `Z3` masks (`--optical-pass`), keeping `>= 50%` of each glyph unobstructed |
| **`Z3` Keyed / Decomposed Subject** | Tactile hero plate | `RGBA` plate from NB 3 `decompose`, native `RGBA`, or `matte` breaking physically across `Z2` with zero matte halo |
| **`Z4` Front Rule & Colophon** | Precision foreground | Hairline SVG rules, registration ticks, catalog indices, and `< 10px` billing/colophon copy at native DPI (`>= 4.5:1`) |
| **`Z5` Film Unifier** | Frequency marriage | Top-level subtle analog film grain (`soft-light`, active in `--optical-pass`) uniting vector planes and photographic pixels |

**Mandatory Sign-Off:** Always inspect the `Z3` alpha plate and Playwright composite PNG via `view_file`, verify 3D Explode + `[O]` Optical Pass + `[G]` two-value notan, and gate with `pixel-audit` + `safe-zone`. Run final-stage `dstack_cli.py rebake` only on photographic composites flagged `ROUND_TRIP_RELIGHT` (never on `dense-instrument` schematics) and verify `locked_pixel_pct` + `optical_cohesion_delta`.

---

## Cross-Domain Perceptual Rubrics

Start from the matching domain row, then refine from **subject epistemology** before locking `grammar-lock`:

| Domain | Polarity & Ground | `calm_ground_ratio` | `accent_share` (`C* > 38`) | `figure_ground_delta_e` | `bg_grain_std` | Primary Failure Mode to Guard |
|---|---|---|---|---|---|---|
| **Visual Essays** (dioramas, diagrams, editorial plates) | Subject-derived (archival rag `#F4F1EA` or deep studio `#13161B`) | `0.55 – 0.82` | `<= 0.02 – 0.05` | `>= 28` | `2.0 – 5.5` (tactile) / `0.0` (instrument) | House-style bleed across unrelated topics; dark scrims over photographs |
| **Product UI / Dashboards** | High-legibility neutral (`#F8F9FA` or `#0F1419`) | `0.45 – 0.72` (often `override:min_calm=0.40` for dense tables) | `<= 0.03` (status/CTA only) | `>= 35` (text/surface) | `0.0` (clean vector) | Card-inside-card border clutter; badge inflation; `< 4.5:1` muted labels |
| **Editorial Posters** | High-drama intentional polarity (single strong value key) | `0.40 – 0.75` | `0.02 – 0.18` (`override:max_accent` or `--preset chromatic-poster`) | `>= 40` (reads at thumbnail size) | `1.5 – 6.0` (litho/print) | Collapsed grayscale notan (fails `[G]`); timid type scale; raster micro-copy mush |
| **Data Visualizations** | Neutral clinical ground (`#FFFFFF`, `#F7F6F2`, or `#11151C`) | `0.50 – 0.78` (`override:min_calm=0.30` for dense maps) | `<= 0.08` (encoded variables only) | `>= 24` (marks vs grid) | `0.0` (zero noise over data) | Rainbow palette soup; decorative chrome outshouting data marks; weak grid contrast |
| **Motion / Shaders** | Depth-keyed studio dark or luminous field | `0.45 – 0.80` (keyframe average) | `<= 0.06` (energy focal) | `>= 22` across every keyframe | Controlled temporal noise (`M50 <= 0.6`) | Temporal flicker; non-deterministic scrubbing; unreadable mid-transition frames |
| **Atelier Worlds & Fine Art** (crafted objects, architecture, painting) | Earned mineral plaster, natural sky, burlwood, or pigment wash | `0.32 – 0.78` (rich surface tooth + calm frame) | `<= 0.35` (`--preset atelier-world`, `<= 2` hues) | `>= 32` (crisp hard daylight or pigment split) | `1.5 – 6.5` (limewash, impasto, 35mm grain) | Generic softbox neon bokeh; plastic CGI sheen; decorative text clutter |

---

## `pixel-audit` Chromatic Presets (`--preset`)

High-voltage posters can carry 30–45% chroma without dissolving into rainbow clutter when they cap distinct high-chroma Lab hue peaks at `<= 2` against a high-separation neutral anchor (`ΔE >= 40`):

| Preset | `min_calm` | `max_accent` | `max_hue_clusters` | `min_fg_de` | When to Use |
|---|---:|---:|---:|---:|---|
| `minimal` *(default)* | `0.55` | `0.02` | exempt | `12.0` | Swiss/Japanese whisper minimalism, UI dashboards, quiet archival plates |
| `editorial` | `0.50` | `0.12` | `2` | `24.0` | Magazine spreads, book jackets, cyanotype/terracotta/collage covers |
| `chromatic-poster` | `0.45` | `0.45` | `2` | `40.0` | High-impact 2-hue dyad posters, dual-gel studio covers, flat-disc pop graphics |
| `dense-instrument` | `0.28` | `0.08` | `3` | `24.0` | Architecture schematics, `design.md` cutaways, ELK DAGs, technical cartography |
| `atelier-world` | `0.32` | `0.35` | `2` | `32.0` | Tactile craft objects, sunlit architectural photography, plein-air oil/gouache, wordless world plates |

---

## 4-Axis Compositional Skeleton Matrix (`1 Primary + <= 1 Auxiliary`)

Never stack two rival focal skeletons. Commit to **1 Primary** structural backbone and at most **1 Auxiliary** operator:

| Axis | Skeleton Archetypes | Best For |
|---|---|---|
| **A. Subject-Led** | Extreme close-up portrait, side-profile + calm pocket, vertical slice triptych, overhead geometric figure | Character/fashion covers, portraiture, wildlife & specimen macro |
| **B. Type-Led** | Colossal edge-bleed masthead, vertical rotated axis, stacked column on left/right edge, type-as-window | Short 1-word display titles, brutalist & festival posters |
| **C. Space / Scale-Led** | 80% calm mist void + tiny scale figure, narrow horizontal letterbox slot, diagonal razor slice, chiaroscuro beam | Landscapes, architecture, atmospheric & cinema key art |
| **D. Conceptual / Graphic-Led** | Flat geometric disc behind macro subject, Suprematist counter-block, torn-paper reveal, isolated museum specimen | Editorial essays, concept posters, product & object covers |

---

## 6 Polar-Opposite Collision Axes (`collide`)

Every recipe emitted by `dstack_cli.py collide` creates deliberate tension across these 6 orthogonal axes:

1. **Surface / Material**: `100% Flat Screenprint Ink` × `Hyper-Tactile Macro Detail`
2. **Z-Depth Layering**: `Locked 2D Swiss Grid` × `3-Plane Subject-Breaks-Type Z-Sandwich`
3. **Scale & Density**: `80% Calm Negative Void` × `15:1 Edge-Bleed Monumental vs Micro-Anchor`
4. **Chromatic Energy**: `Near-Achromatic Silence (<= 2%)` × `High-Voltage 2-Hue Dyad + Diegetic Light-to-Type Coupling`
5. **Typography Temperament**: `Classical Hairline Didone Serif` × `Brutalist Condensed Grotesque / Vertical Stack`
6. **Discipline Era**: `19th-c Archival Plate (Cyanotype / Copperplate / Rag)` × `Contemporary Studio Flash / Acid Graphic Ink`

---

## Zero-Adjective Critique Translation Cheatsheet

Every line rejected by `dstack_cli.py lint-critique --unslop` rewrites cleanly into a falsifiable pixel-court note:

| Rejected Vague Prose (Exits `1`) | Anchored Pixel-Court Replacement (Exits `0`) |
|---|---|
| `The layout looks clean and modern.` | `The layout holds 74% calm ground (#F4F1EA) with a 10% outer trim margin (T1, O3).` |
| `The dark mode feels sleek and premium.` | `Obsidian ground #111419 with #ECE9E2 ink hits 15.8:1 contrast and ΔE=84 separation (T0).` |
| `Card borders feel polished and cohesive.` | `1px #DDDAD0 borders cut under semantic-subtraction; spacing opened 12px -> 20px (O4).` |
| `The headline looks bold and crisp.` | `Headline at 48px bold #1B1A17 over #F4F1EA hits 15.2:1 contrast at cy=0.14 (T0).` |
| `The red accent is too vibrant.` | `High-chroma #FF3B30 accent_share=11.4% exceeds 2% ceiling; trim to 1.6% (T1-accent-share).` |
| `Nice balance of negative space.` | `Negative-space pocket box_2d=[80,60,420,540] maintains 68% calm_ground_ratio (O2).` |
| `The lighting feels flat and not stunning.` | `Key-light elevation +18deg lifts figure_ground_delta_e from ΔE=11 to ΔE=34 (T0).` |
| `Minimalist typography looks classy.` | `Two type sizes (36px / 14px, 2.57:1 scale ratio) replace 4 redundant pill badges (O5).` |
| `The dense map looks messy, not aesthetic.` | `override:T1-calm-ground=0.28 keeps dense contour map legible via 8.2:1 label halo (T0).` |
| `Transition timing feels nice and smooth.` | `Ease-out spring settles in 320ms at 60fps with M50=0.12 seek parity (T0).` |
| `The background texture feels gorgeous.` | `Cotton-rag micro-grain measures bg_grain_std=3.4 on #F4F1EA with warmth_rb=+10 (T1).` |
| `All six posters feel too cohesive.` | `Portfolio mean_pairwise_de=6.2 (< 14.0) with 6/6 light polarity triggers collapse warning (T1).` |

---

## Design Enforcement Ladder & Rule Table

Pair every recurring mistake class (`>= 2` hits in `ledger diagnose` or wall crits) with the highest structural tier that prevents it. Delete prose the moment L1–L3 locks the failure out:

| Rule / Failure Class | Enforcement Tier | Structural Enforcer (`dstack_cli.py` or Schema) | Fail Condition |
|---|---|---|---|
| Low ink/ground contrast (`< 4.5:1`) | **L1 / L2** | Verified AA fg/bg token pairs + `contrast <fg> <bg>` | Exit `1` (`aa_normal == false`) |
| Flat or merged figure/ground | **L2** | `pixel-audit` (`T0-figure-ground`, `T0-non-flat`) | Exit `1` (`ΔE < 12.0`) |
| Aspect drift or trim bleed | **L2** | `safe-zone --ratio W:H --margin-pct` | Exit `1` (ratio outside tolerance) |
| Raster Z-order flip / `< 10px` micro-copy failure | **L1 / L2** | Medium Promotion to `matte` + `sandwich` (`Z0`–`Z4`) + `view_file` | `premise_warning == true` (`>= 2` reverts) |
| Unanchored adjectives or AI review slop | **L2** | `lint-critique --unslop` | Exit `1` (any violation) |
| No-op edit or unintended visual drift | **L3** | `pixel-diff --expect-change` / `--max-mean-de 0` + `view_file` | Exit `1` (`did_work_happen == false` or drift) |
| Blinding or contamination leak | **L2** | `blind-lint --mode candidate\|judge` | Exit `1` (`leak_count > 0`) |
| Judge position bias in pairwise A/B | **L2** | `grade-ab` dual-pass `prefer_swapped` | Flips coerced to `tie`; `position_bias_warning` if `> 34%` |
| Stuck look-dev premise (`>= 2` reverts) | **L2** | `ledger stats` / `ledger diagnose` (`premise_warning`) | Exit `1` (`action_required == true`) |
| Portfolio palette or operator collapse | **L2** | `diversity-check --min-palette-de 14.0` | Exit `1` (`collapse_warning == true`) |
| Irreducible composition / taste call | **L4** | `reframe`, `sharpen`, and sealed `comp-sheet` | Blind preference + verified citations |

---

## Blinding & Order-Swap Hygiene Rubric

| Surface | Gate Command | Forbidden Leaks | Hygiene Standard |
|---|---|---|---|
| Candidate prompt & dir | `blind-lint <dir> --mode candidate` | `eval`, `test`, `judge`, `experiment`, `rubric`, `score`, `compare`, `benchmark`, `candidate`, `arena`, chain-eliciting cues | Reads like an organic studio brief; sanitized directory slugs |
| Sealed judge packet | `blind-lint <file> --mode judge` | Model/vendor names (`claude`, `gemini`, `gpt-5`, `opus`), variant labels (`baseline`, `generalized`, `proven`, `wildcard`), source filenames | Only `CANDIDATE X..U` + objective rubric; EXIF and base64 metadata stripped |
| Pairwise verdict | `grade-ab --verdict v.json --key k.json` | Single-pass unswapped winners on close calls | Record `prefer` and `prefer_swapped`; order flips collapse to `tie`; investigate if `order_flip_rate > 0.34` |
