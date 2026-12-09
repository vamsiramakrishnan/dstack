# dstack v5.0.0 — The Bidirectional Living Darkroom (Nano Banana 3 Optical Stack)

Cold rules prevent ugly; they do not synthesize magic. The **Living Darkroom** bridges deterministic art-direction hygiene with obsessive physical light transport across **Nano Banana 3** (`gemini-nano-banana-3`, `v1beta/interactions`, `Api-Revision: 2026-05-20`, `131K` input context), HTML/SVG/WebGL optical compositing, geometric Taste Manifolds, and calibrated confidence routing.

**The Obsessive Artist 3-Stage Loop:** Real artists never drop opaque cutouts on top of a flat backdrop ("sticker collage"). Every physical layer must **affect the layers beneath and around it**:
1. **Stage 1 — Semantic Separation (`decompose` / Native `RGBA` / `svg-layer`):** Split flat plates into de-occluded `L0` substrates + real `RGBA` foregrounds (`L1..LN`), generate native transparent props (`background="transparent"`), or draft editable layered SVGs (`task="svg_layering"`).
2. **Stage 2 — Optical-Pass Coupling (`relief` + `sandwich --bg-plate --optical-pass`):** Drink `Z2` ink into `Z0` paper (`mix-blend-mode: multiply` + `0.45px` press bleed), refract & scatter `Z2` through translucent `Z3` alpha masks using Sobel normal-map `<feDisplacementMap>`, and unify `Z0`–`Z4` under one `Z5` analog film grain (`soft-light`).
3. **Stage 3 — Final-Stage Light & Reflection Re-Bake (`rebake`):** Only *after* geometry, layout (`rbush`), and `[G]` notan lock, run a single geometry-locked NB 3 light/reflection-only pass (`thinking_level="high"`) gated by `pixel-diff` (`locked_pixel_pct`) and `jury` (`optical_cohesion` delta).

---

## 1. Nano Banana 3 Semantic Separation (`decompose`, Native `RGBA`, `svg-layer`, Soft-Mask)

You do not need a synthetic `#000000` studio backdrop to build an optically coupled Z-sandwich from photography:

1. **Single-Call Layer Decomposition (`dstack_cli.py decompose`):**
   ```bash
   scripts/dstack_cli.py decompose hero_plate.jpg --out-dir layers/ --prefix hero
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

- **`*_normal.png` (Tangent-Space Sobel Normals):** Drives real-time Canvas2D/WebGL Blinn-Phong point lights **and** SVG `<feDisplacementMap>` refraction of `Z2` display type behind translucent `Z3` alpha masks.
- **`*_depth.png` & `*_roughness.png`:** Drive smooth 2.5D parallax, opposing contact-shadow offsets, and material-aware specular rolloff.
- **`sandwich --optical-pass` (`[O]` live toggle):** Couples `Z2` into `Z0` (`mix-blend-mode: multiply` + `0.45px` press bleed on light grounds), bends/scatters `Z2` through `Z3`'s alpha mask via `#dstack-optical-refract`, and unifies `Z0`–`Z4` under one `Z5` analog film grain (`soft-light`).

---

## 3. Final-Stage Round-Trip Physics Re-Bake (`dstack_cli.py rebake`)

When moving or compositing photographic `Z3` props leaves mismatched contact shadows, stale mirror reflections, or missing cross-object bounce light:

```bash
scripts/dstack_cli.py rebake composite_moved.jpg --out composite_rebaked.jpg \
  --instruction "Ground directional shadow under moved sphere; update mirror reflection and amber bounce light." \
  --manifold manifold.json --preset editorial --heatmap rebake_diff_heatmap.png
```

- Sends the assembled composite to `gemini-nano-banana-3` (`thinking_level="high"` default) with a **strict geometry-lock, light-and-reflection-only** prompt.
- Automatically gates the output with `pixel-diff` (`locked_pixel_pct` vs `changed_pixel_pct`, plus optional `--heatmap`) and before/after `jury` (`optical_cohesion_delta`).
- **Cost & Scope Guardrails:** `rebake` with `thinking_level="high"` takes **~60–90s** (`~12K–16K` thought tokens). Run it **only once as a final optical-marriage polish** after composition, typography, and `rbush` overlap gates are locked — never inside early exploration loops and **never** on `dense-instrument` ELK/SVG schematics.

---

## 4. Personal Taste Manifold ($T^+$ Canon vs. $T^-$ Slop Basin)

Prose lists of banned styles ("don't make purple neon slop") bloat prompts and still leave blind spots. Replace dogma with geometry (`gemini-embedding-2` in shared image+text space, or deterministic `local-perceptual-64d` offline):

$$\text{TastePull}(x) = \max_{t \in T^+} \cos(e(x), e(t)) - \lambda \max_{s \in T^-} \cos(e(x), e(s)) - \alpha \overline{\cos}(e(x), H)$$

- **$T^+$ (Canon):** Winning posters, monographs, stills, and every human-picked winner from blind pin-ups.
- **$T^-$ (Slop Basin):** Rejected plastic/neon bokeh renders, over-cluttered templates, and past reverts.
- **Tension Ridge:** Beauty lives where craft execution pulls strongly toward $T^+$ while novelty stays far from your recent portfolio centroid $H$.
- **Antipode Jump:** If `taste score` flags `in_slop_basin: true` (or history saturation climbs), run `taste antipode` to compute an orthogonal vector away from $T^-$ and $H$, then launch a fresh 3×3 `collide` sweep.

```bash
scripts/dstack_cli.py taste manifold.json add winner.jpg --pole positive --label "MOTION"
scripts/dstack_cli.py taste manifold.json add generic.jpg --pole negative --label "AI_SLOP"
scripts/dstack_cli.py taste manifold.json score candidate.jpg
scripts/dstack_cli.py taste manifold.json antipode
```

---

## 5. Calibrated Confidence-Gated Routing (`jury`)

Run closed-ended evaluation (`gemini-decision-1` over `v1beta` with **0 output tokens**, or `local-calibrated-v5` offline) to decide **who acts next**:

```bash
scripts/dstack_cli.py jury candidate.png --manifold manifold.json --preset chromatic-poster
```

| Condition | Route Emitted | Studio Action |
|---|---|---|
| `in_slop_basin` or severe neon/clutter (`conf >= 0.60`) | **`ANTIPODE_JUMP`** | Abandon current branch; re-collide from `taste antipode` |
| Tier 0 contrast / legibility breach | **`AUTO_FIX_HTML`** | Auto-heal ink tokens, crop pocket, or polarity in HTML/SVG silently |
| Margin halo / lighting detach (`conf >= 0.60`) | **`ROUND_TRIP_RELIGHT`** | Re-light `Z3` against HTML field in Nano Banana and re-key |
| Tight A/B margin (`< 0.14`) or `mean_confidence < 0.60` | **`HUMAN_TASTE_PINUP`** | Yield ambiguous irreducible taste fork to blind pin-up (`comp-sheet`) |
| All gates pass cleanly | **`SHIP_APPROVED`** | Lock render and log `verdict=kept` into `visual-ledger` |

---

## 6. 2D → True 3D & Living Cinemagraph Worlds (Live SDK Escalation)

When static 2.5D isn't enough, upgrade `Z3` or the full stage using `google-genai >= 3.5.0`:
- **Living Cinemagraph `Z3` (`gemini-omni-1.2-flash`):** Generate a `3s`–`10s` seamless looping silk/water/flame video plate via first-and-last-frame locking and mount `<video muted loop playsinline>` in `Z3` behind `Z4` crisp typography.
- **Walkable Poster World (`models/genie-4`):** Stream real-time `24 fps` `16:9` + `48 kHz` audio worlds over `interactions.connect()` (`v1beta`, Paid tier) seeded from the winning cover plate (`world_setup`) via [`genie-4-live-world`](../../genie-4-live-world/SKILL.md).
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
