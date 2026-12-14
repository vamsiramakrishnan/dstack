# dstack v5.0.0 — The Bidirectional Living Darkroom (Nano Banana 3 Optical Stack)

Use the darkroom when a photograph needs a new background, lighting or a regional edit. `decompose` creates a two-layer estimate locally by default. The Gemini example below sends the source image to a live model. `svg-layer` and `rebake` also require live generation. Confirm the budget before running them.

1. **Separate the layers.** Use `decompose`, `matte` or `svg-layer` to extract editable parts. Inspect registration before placing them.
2. **Composite the frame.** Use `relief` and `sandwich --optical-pass` to align material, alpha and light. Keep type and factual marks editable in source.
3. **Revise the lighting.** Use `rebake` on the approved geometry. Supply protected boxes for labels and logos, and identify where the requested change and its shadow may appear. Review the diff and the before/after optical-cohesion estimate.

---

## 1. Nano Banana 3 Semantic Separation (`decompose`, Native `RGBA`, `svg-layer`, Soft-Mask)

You do not need a synthetic `#000000` studio backdrop to build an optically coupled Z-sandwich from photography:

1. **Single-Call Layer Decomposition (`dstack_cli.py decompose`):**
   ```bash
   python3 scripts/dstack_cli.py decompose hero_plate.jpg --out-dir layers/ --prefix hero --backend gemini
   ```
   - Calls `gemini-nano-banana-3` with `"Decompose the layers in this image."` (`response_format={"type": "image", "mime_type": "image/png"}`), returning `L00` (de-occluded hole-free RGB background) + `L01..LNN` (real 4-channel `RGBA` foreground planes, including translucent silk/glass alpha) and `layers_manifest.json` recording `mode`, `size`, `transparent_pct`, and `alpha_bbox_norm`.
   - **Registration Drift Guardrail:** NB 3 decomposition can subtly re-center isolated props on the canvas. Always check `alpha_bbox_norm` in `layers_manifest.json`; when strict 1:1 studio pixel registration is required, shoot text-free on `#000000`/`#FFFFFF` and key via `dstack_cli.py matte`.
2. **Native Transparent `RGBA` Cutouts (`background="transparent"`):**
   - Pass `"background": "transparent"` inside `response_format` (`{"type": "image", "mime_type": "image/png", "aspect_ratio": "1:1", "image_size": "1K", "background": "transparent"}`) to emit clean 4-channel `RGBA` plates directly for `Z3` (`54–70%` clean transparent field, `~0.3%` anti-aliased edge) with zero green-screen spill.
3. **Editable Layered SVG (`dstack_cli.py svg-layer`):**
   ```bash
   scripts/dstack_cli.py svg-layer --prompt "Swiss poster titled PRISM 03 over #F4EFE6..." --out-dir svg_out/
   ```
   - **Verified API Contract:** `"task": "svg_layering"` **MUST** be placed inside `generation_config.image_config` (putting `task` inside `response_format` returns `HTTP 400`). Emits live `<text>`, named `<g id="...">` layers, `<mask>`, `mix-blend-mode`, and `<feDisplacementMap>` filters plus a preview PNG. Strips external `@import url(https://...)` by default for zero-CDN offline compliance (override with `--keep-cdn`).
4. **Soft-Mask Visual Doodle Editing:**
   - Draw a rough semi-transparent colored outline + short visual label directly over a photo copy (e.g., `"replace with cobalt iridescent chrome sphere"`), send the annotated image to `gemini-nano-banana-3` instructing complete erasure of the drawn lines/label, and receive physically consistent 2nd-order reflections (including reflections inside adjacent mirrors/glass).

---

## 2. 2.5D Physical Relief & Optical-Pass Sandwich (`relief` + `sandwich --optical-pass`)

Flat cutouts look pasted onto vector layers because light, grain, and refraction stop at layer boundaries. Couple optics deterministically in code before any final AI pass:

```bash
scripts/dstack_cli.py relief layers/hero_L03.png --out-dir relief/ --prefix veil --strength 2.8 --max-dim 320
scripts/dstack_cli.py sandwich \
  --plate layers/hero_L03.png --bg-plate layers/hero_L00.png \
  --normal-map relief/veil_normal.png --optical-pass \
  --title "QUIET" --substrate cotton --out hero_sandwich.html
```

- **`*_normal.png` (Tangent-Space Normals):** Drives real-time Canvas2D/WebGL Blinn-Phong point lights **and** SVG `<feDisplacementMap>` refraction of `Z2` display type behind translucent `Z3` alpha masks. Pass `--backend gemini` on `relief` (defaulting to `image_size="2K"` and `thinking_level="high"`, or call `perceive --mode normals`) to obtain Nano Banana 3 dense 3D surface normals instead of 2D luminance Sobel estimates.
- **`*_depth.png`, `*_roughness.png` & `*_ao.png`:** Drive smooth 2.5D parallax, opposing contact-shadow offsets, depth-concavity crevice ambient occlusion (`*_ao.png`), and material-aware specular rolloff (`perceive --mode depth --transparent-surface first-surface|through-glass`).
- **`sandwich --optical-pass` (`[O]` live toggle):** Couples `Z2` into `Z0` (`mix-blend-mode: multiply` + `0.45px` press bleed on light grounds), bends/scatters `Z2` through `Z3`'s alpha mask via `#dstack-optical-refract`, and unifies `Z0`–`Z4` under one `Z5` analog film grain (`soft-light`).

---

## 2B. Direct a photograph, then change one thing

Give Nano Banana a visible event, a point of view and a reason for the empty space. Assign one job to each reference. A material sample can supply a finish without also deciding the subject, crop or lighting.

**Before**

> A premium ceramic cup, tactile and cinematic, beautiful light.

**After**

> Photograph a blue enamel cup from just above the rim. A chip exposes a crescent of steel where the lip meets the handle. Let a thin red reflection cross the steel and stop at the enamel. Keep the cup on the right. Leave the left third clear for a headline set later in HTML. No lettering in the photograph.

First inspect the request offline. Replace the image paths with your own.

```sh
python3 scripts/dstack_cli.py dna extract refs/series/*.png --out series.json
python3 scripts/dstack_cli.py shoot \
  --prompt "Photograph a blue enamel cup from just above the rim. A chip exposes a crescent of steel where the lip meets the handle. Let a thin red reflection cross the steel and stop at the enamel. Keep the cup on the right. Leave the left third clear for a headline set later in HTML. No lettering in the photograph." \
  --ref subject:refs/cup.png --ref material:refs/enamel.png \
  --ref composition:refs/crop.png --dna series.json \
  --aspect-ratio 16:9 --out preview.png --backend local
```

Read `compiled_prompt` and `refs_used`. The local image is a procedural test fixture. Judge the actual photograph after generation. Local DNA records color coverage and which outer third, if any, has consistently less edge detail. A histogram cannot establish a lens, aperture or light source. Use `lighting:` for a specific light reference. Use `--no-dna-refs` to keep the measurements without sending the series images.

With a generation budget, repeat the shot using `--backend gemini --session shoot.json --out cup.png`. This sends the selected references and stores the interaction for follow-up. For a revision, name what must change and what must survive. The first reference is the base. Paint white over the reflection in a matching mask and black elsewhere.

```sh
python3 scripts/dstack_cli.py shoot --backend gemini --session shoot.json \
  --ref base:cup.png --mask reflection.png --aspect-ratio 16:9 \
  --prompt "Change the red reflection to amber. Keep the width of the streak and the chipped edge." \
  --out cup-amber.png
```

Compare both frames at delivery size. Check the chip silhouette, alignment of the rim and space for the headline. A matching session ID or a passing pixel audit cannot prove the edit stayed inside its mask. Reject drift before continuing the series.

For an image-first page, pass a saved `pitch-worlds` board to `dream-web --directions` with the same brief. Each study keeps the board's mode, evidence and staging. Supply the same `--data` and `--aspect-ratio` across treatments. Inspect the prompt in each study receipt. Verify the actual text and numbers in the final DOM.

To estimate a depth map or mark an object for a later lighting edit, run `perceive` on the selected frame. Verify estimated boundaries before using them as protected regions.

```sh
python3 scripts/dstack_cli.py perceive cup.png --out-dir maps/ --mode depth
python3 scripts/dstack_cli.py perceive cup.png --out-dir maps/ --mode segment \
  --target "the blue enamel cup" --role protected --regions-out regions.json --backend gemini
```

---

## 2C. Portable Text-SREFs, Weighted Chords (`--sref`, `--raw`, `--p`) & Iterative Stage-Edit Loop (`refine`)

Midjourney-style aesthetic transfer and iterative darkroom refinement work natively in `dstack` without opaque numeric seeds:

1. **6-Slot Portable Text-SREF Library (`dna extract --save-sref`, `dna srefs`):**
   - `dna extract` emits a `text_sref` block covering 6 orthogonal physical slots: `medium_optics`, `focus_motion` (foreground occlusion blur, shutter freeze vs. ICM drag, halation), `lighting_geometry`, `chroma_budget`, `surface_physics`, and `anti_slop`.
   - Pass `--save-sref <handle>` to store it in `~/.dstack/srefs/<handle>.json` (override with `$DSTACK_SREF_DIR` or `--sref-dir`), and list saved handles with `dstack_cli.py dna srefs`.
2. **Weighted Multi-SREF Chords + `--raw` + `--p` (`shoot`):**
   - Pass repeatable `--sref handle::weight` (or `path/to/dna.json::weight`). Weights are normalized (`w_i / sum(w)`) and compiled by **Orthogonal Slot Mapping** so references never fight over the same visual channel:
     - **Rank 1 (Spine):** medium, optics, focus/motion, and palette weight.
     - **Rank 2 (Surface & Silhouette):** material grain, edge finish, and silhouette cadence.
     - **Rank 3 (Lighting & Optics):** light geometry, falloff, and shadow temperature.
     - **Rank 4+ (Micro-Anomaly):** subtle accent detail or atmospheric patina.
   - `--sref-mode text` (default) keeps the chord pure text for maximum transferability; `--sref-mode hybrid` also attaches role-tagged anchor images.
   - `--raw` appends an optical-honesty lock (no plastic skin, no stock HDR gloss, un-retouched texture).
   - `--p` / `--personalize` injects your personal taste profile from `TASTE.md` or `~/.dstack/TASTE.md` (or `--taste-md <path>`).
   - **Explicit Optical Rig & Darkroom Post-Processing:** Lock the physical imaging chain with `--camera`, `--lens`, `--stock` (`--film-stock`), repeatable `--post` (e.g., Kodak 2383 optical print curve, split-grade dodge/burn, 1/8 Black Pro-Mist halation, lifted shadow toe), or a calibrated `--optical-preset` (`leica-500t-noir`, `hasselblad-portra-daylight`, `arri-cooke-anamorphic`, `pentax67-velvia-dusk`, `deadpan-surreal-35mm`).
   - **Anti-Slop Prompt Discipline:** Keep photographic prompts lean (`< 200` words), extract each SREF from **one cohesive lighting/mood world** (never mix daylight and tungsten into one handle), prefer `--sref-mode hybrid` or a single targeted `lighting:`/`medium:` ref for micro-contrast, and commit to bold lighting geometry (chiaroscuro shadow slices, physical foreground obstruction, or a single motivated elemental light source) rather than even mid-shot visibility.
3. **Iterative Stage-Edit Loop (`refine`):**
   - Edit the output of Stage 1 in a stateful loop (`stage_00 -> stage_01 -> stage_02 ...`) while locking invariants (`--lock`), measuring per-stage `pixel-diff` vs. previous turn **and** cumulative drift vs. Stage 1, gating each turn with `pixel-audit` + `jury`, optionally rolling back failed turns (`--rollback-on-fail`), branching from any prior turn (`--from-turn N`), and rendering a horizontal progression strip (`loop_sheet.jpg`).

```sh
# 1. Extract & save a reusable Text-SREF handle
python3 scripts/dstack_cli.py dna extract refs/kodak/*.png --out kodak.json --save-sref kodak-35mm --backend gemini

# 2. Shoot Stage 1 with a weighted multi-SREF chord + --raw + --p
python3 scripts/dstack_cli.py shoot \
  --prompt "Rain-slicked Kyoto conservatory at blue hour, brass transit telescope on wet slate." \
  --sref kodak-35mm::8.7 --sref gilded-sumi::4.7 --sref velvia-night::3.1 --sref linen-rag::0.8 \
  --raw --p --aspect-ratio 3:4 --out stage1.png --backend gemini

# 3. Iteratively refine Stage 1 in a stateful loop with locked invariants & rollback protection
python3 scripts/dstack_cli.py refine \
  --stage1 stage1.png --out-dir refine_run/ \
  --lock "Keep the telescope silhouette, wet slate reflections, and 3:4 framing fixed" \
  --edit "Deepen the conservatory glass condensation and add faint sodium-vapor halation on the upper panes." \
  --edit "Introduce a subtle foreground cedar-bough occlusion blur at the lower-left edge." \
  --raw --p --rollback-on-fail --backend gemini
```

---

## 3. Revise a photographic frame

For a 1200 × 900 composite, this `regions.json` protects a label and allows a lighting change on a sphere and the adjacent paper. Coordinates use source pixels and half-open bounds `[left, top, right, bottom]`.

```json
{
  "protected": [{"name": "Caption", "box": [40, 80, 380, 130]}],
  "editable": [{"name": "Sphere", "box": [525, 390, 720, 585]}],
  "shadow": [{"name": "Contact shadow", "box": [500, 575, 790, 645]}]
}
```

```bash
scripts/dstack_cli.py rebake composite.png --out relit.png \
  --instruction "Ground the sphere on the paper. Cast its shadow to the right." \
  --regions regions.json --heatmap diff.png --jury-backend local
```

The image edit uses the configured Google image endpoint. `--jury-backend local` computes its review scores locally. PNG is a useful output for protecting small marks. JPEG compression alone can exceed strict regional tolerances.

| Check | Promotion criterion |
|---|---|
| Dimensions and edit | The candidate has the source dimensions and `pixel-diff` detects a change. |
| Whole frame | At most 15% of the sampled image exceeds CIE76 ΔE 2.3. `locked_pixel_pct` is the complement of this measured percentage. The diff samples a maximum dimension of 256 px. |
| Opacity | When either image has transparency, at most 15% of native pixels may change opacity by more than 8 channel levels. |
| Protected regions | Every native pixel stays within 2 levels per RGBA channel. Protection takes priority over an overlapping edit or shadow box. |
| Outside allowed regions | Supplying an `editable` or `shadow` list restricts changes to their union. Each native pixel outside the union stays within 8 levels per RGBA channel. Supplying only `protected` leaves the rest subject to the whole-frame cap. |
| Candidate hygiene | The candidate passes the deterministic Tier 0 pixel audit. |

The command stages output before promotion. `ok` and `promoted` report success. A rejected revision preserves the existing destination, including in-place edits. Inspect `violations`, `region_checks` and the requested heatmap. A size mismatch yields null change percentages. The optional before/after jury and `optical_cohesion_delta` provide review evidence after geometry passes. Inspect the actual shadows, labels and edges before accepting the visual result.

---

## 4. Personal Taste Manifold ($T^+$ Canon vs. $T^-$ Slop Basin)

Record project-specific positive and negative references. Scoring compares the candidate with the nearest anchors and its similarity to the shipped history. Use one embedding backend throughout a manifold.

$$\text{TastePull}(x) = \max_{t \in T^+} \cos(e(x), e(t)) - \lambda \max_{s \in T^-} \cos(e(x), e(s)) - \alpha \overline{\cos}(e(x), H)$$

- **$T^+$ (Canon):** Winning posters, monographs, stills, and every human-picked winner from blind pin-ups.
- **$T^-$ (Slop Basin):** Rejected plastic/neon bokeh renders, over-cluttered templates, and past reverts.
- **Palette evidence.** The color heuristic reports `color_warning` for high magenta/cyan coverage or high neon coverage with broad hue entropy. A positive reference authorizes that palette when its embedding cosine is at least 0.95, exceeds the nearest negative similarity, and all three color measures differ by at most 0.08. The report names it in `palette_reference`. Similarity to a negative reference, low overall taste alignment, clutter and deterministic legibility checks retain their own effect.
- **Antipode Jump:** If `taste score` flags `in_slop_basin: true` (or history saturation climbs), run `taste antipode` to compute an orthogonal vector away from $T^-$ and $H$, then launch a fresh 3×3 `collide` sweep.

```bash
scripts/dstack_cli.py taste manifold.json add winner.jpg --pole positive --label "MOTION"
scripts/dstack_cli.py taste manifold.json add generic.jpg --pole negative --label "AI_SLOP"
scripts/dstack_cli.py taste manifold.json score candidate.jpg
scripts/dstack_cli.py taste manifold.json antipode
```

---

## 5. Calibrated Confidence-Gated Routing (`jury`)

The live jury sends five closed-ended perceptual questions. The local jury derives scores from image measurements. Each reports its actual backend.

```bash
scripts/dstack_cli.py jury candidate.png --manifold manifold.json --preset chromatic-poster --backend local
```

| Live jury outcome in priority order | Route |
|---|---|
| Deterministic Tier 0 failure | `AUTO_FIX_HTML` |
| Any confidence below the lower threshold (default 0.60), or a requested comparison | `HUMAN_TASTE_PINUP` |
| Evidence of clutter or a negative taste match | `ANTIPODE_JUMP` |
| Weak legibility | `AUTO_FIX_HTML` |
| Weak optical cohesion | `ROUND_TRIP_RELIGHT` |
| Mean confidence below the upper threshold (default 0.85), a Tier 1 failure, or another unresolved quality answer | `HUMAN_TASTE_PINUP` |
| Gates clear, sufficient confidence and positive perceptual answers | `SHIP_APPROVED` |

The local scorer also measures figure-ground separation, hue coverage, clutter and margin statistics. It routes close pairwise scores to a human pin-up. Keep the rendered evidence with the route and record the reviewer's choice separately.

The local scorer's probabilities are fixed thresholds that favour a restrained palette; they have not been fitted to human verdicts. When the project has a spec, pass `--spec <project>`. The spec then decides the route:

1. Tier 0 first.
2. `REVISE_TO_SPEC` when a measured rule fails.
3. A pin-up while a spec file is unapproved.
4. The spec's eye rules: answered by the live jury, or listed in `pinup_checklist` for a person.

The heuristic route stays in the result as `heuristic_route`. See [Project spec](project-spec.md).

---

## 6. 2D → True 3D & Living Cinemagraph Worlds (Live SDK Escalation)

When static 2.5D isn't enough, upgrade `Z3` or the full stage using `google-genai >= 3.5.0`:
- **Living Cinemagraph `Z3` (`gemini-omni-1.2-flash`):** Generate a `3s`–`10s` seamless looping silk/water/flame video plate via first-and-last-frame locking and mount `<video muted loop playsinline>` in `Z3` behind `Z4` crisp typography.
- **Walkable Poster World (`models/genie-4`):** Stream real-time `24 fps` `16:9` + `48 kHz` audio worlds over `interactions.connect()` (`v1beta`, Paid tier) seeded from the winning cover plate (`world_setup`) via the separate `genie-4-live-world` skill (not part of this repository; install it alongside if you have it).
- **Zero-Token Jury Call (`v1beta`):**
```python
from google import genai
client = genai.Client(http_options={"api_version": "v1beta"})
res = client.decisions.create(
    model="gemini-decision-1",
    input=[image_part],
    questions={
        "t0_legibility": {"type": "noul", "instructions": "Clear figure-ground separation (ΔE >= 12)?"},
        "chromatic_discipline": {"type": "noul", "instructions": "<= 2 intentional hue families?"}
    },
)
```
