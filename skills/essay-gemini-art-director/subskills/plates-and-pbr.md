# Sub-Skill: `Nano Banana 3` Blueprints, Native RGBA / Decompose, Subject-Derived PBR Maps & `match-cut` Overlays

Pure procedural `BoxGeometry` / `ExtrudeGeometry` with flat colors looks like blocky plastic toys. Conversely, pasting finished `Nano Banana 3` renders onto flat `PlaneGeometry` posters kills 3D explorability—and forcing stock wool or warm cream onto every subject flattens visual curiosity. Combine **Wave 0 Subject Epistemology** (native material culture), **1P Google generative media ONLY** (`Nano Banana 3` [`gemini-nano-banana-3`] primary + `Pro / 2 Lite`, `Gemini Omni Flash`), **`dstack` Optical Darkroom** (`decompose`, `svg-layer`, `relief`, `sandwich --optical-pass`, `rebake`), **10 public-domain archives (`bin/vstudio archives`)**, and **composable SDK lenses** (`bin/vstudio materials`, `overlay`, `match-cut`).

## 1. Wave 0 · Subject-Derived `style_bible.png` & Blueprints

1. Derive surface, light source, and failure mode from the **Subject Epistemology Probe** first (*cyanotype rag, sumi ink, darkroom contact sheet, oscilloscope phosphor, etched brass, honed limestone, knitted wool, nocturnal obsidian*). Generate `<project>/assets/style_bible.png` with **`Nano Banana 3`** (`gemini-nano-banana-3`, `131K` input context) locking that native craft DNA—and for `W0.5_VISUAL_FORK`, use **`Nano Banana 2 Lite`** to draft divergent style plates (**Native Proven A**, **Cross-Operator Hybrid B**, **Uncharted Wildcard C** banned from named presets).
2. Sample exact hex pigments programmatically via `visual_essay_sdk.overlays.inspect_photo("assets/style_bible.png")` into `src/tokens.js` / `src/worldData.js`, and verify readable text polarity (`>= 4.5:1`) with `dstack_cli.py contrast`.
3. For complex mechanisms (Mode B), use **`Nano Banana 3`** (or **`Nano Banana Pro`**) passing `<project>/assets/style_bible.png` in `ImagePaths` for orthographic exploded cutaway blueprints. For explorable 3D worlds (Mode A), generate style-locked concept set blueprints (`stage_01..0N`) strictly as **3D modeling blueprints—NEVER pasted as flat static background posters!**

## 2. Wave 1 · Seamless `Nano Banana 3` Macro Craft PBR Swatch Atlas (`tactile-pbr-relief` Lens)

1. **Generate Clean Orthogonal Macro Material Swatches (`ImagePaths: [style_bible.png]`)**:
   Prompt **flat, shadow-free, straight-down orthographic macro photography** of the subject's authentic materials (e.g., etched patina brass, basalt lava crust, frosted glass, archival cotton rag, ceramic stoneware, brushed anodized aluminum, carved cedar, wool felt).
2. **Synthesize Seamless Albedo + Sobel Normal + Roughness Maps (`bin/vstudio materials`)**:
   ```bash
   # <skills> is the folder that holds this skill and visual-essay-studio
   VSTUDIO="<skills>/visual-essay-studio/bin/vstudio"
   python3 -B "$VSTUDIO" materials assets/swatches/*.png --out assets/pbr/ --size 512 --strength 2.6 --format webp
   ```
   Or batch-build from Python using `visual_essay_sdk`:
   ```python
   from visual_essay_sdk import materials, overlays

   swatch_paths = ["assets/swatches/brass.png", "assets/swatches/stone.png"]
   pbr_manifest = materials.batch_build_pbr(
       swatch_paths, "assets/pbr/", size=512, normal_strength=2.6, fmt="webp"
   )
   ```
   - `make_seamless_tile` writes mirrored/cosine-blended `512×512` WebP **Albedo Maps** (`THREE.SRGBColorSpace`).
   - `derive_sobel_normal` writes **Sobel Tangent-Space Normal Maps** (`THREE.NoColorSpace`, neutral `RGB(128,128,255)`).
   - `derive_roughness_map` writes **Roughness Maps** (`THREE.NoColorSpace`; default matte clamp `[0.84..0.98]`, or custom specular/metallic range when declared in `aesthetics.md` / `taste.md` for native glass/metal/obsidian).
   - Emits `<project>/assets/pbr/materials_manifest.json` with extracted palette chords and Three.js texture hints.
3. **Apply Physical Craft Shaders in Three.js (`craft-pbr` recipe)**:
   - Fiber / wool / velvet meshes: `MeshPhysicalMaterial({ map, normalMap, roughnessMap, roughness: 0.94, metalness: 0.0, sheen: 0.88, sheenRoughness: 0.76, sheenColor })`.
   - Clay, stone, rag paper, timber: `MeshStandardMaterial({ map, normalMap, roughnessMap, roughness: 0.90–0.96, metalness: 0.0 })`.
   - Etched brass, brushed steel, optical glass: subject-appropriate `metalness` / `transmission` / `roughness` derived from the Wave 0 Epistemology Probe.

## 3. Mode B / C · Native `RGBA`, Layer Decomposition (`decompose`), `svg-layer` & Final-Stage `rebake`

- **Native Transparent `RGBA` Cutouts (`background="transparent"`):** Generate clean 4-channel `RGBA` mechanical housings or specimen props directly from `gemini-nano-banana-3` (`response_format={"type": "image", "mime_type": "image/png", "background": "transparent"}`) for `2.5D` component cards (`±20°` parallax at `< 500` triangles) and `Gemini Omni Flash` `box_2d` port registration (`p5-faceplate` lenses & `z:5` pins).
- **Single-Call Photo Layer Decomposition (`dstack_cli.py decompose`):** For Mode B/C multi-plane cards, `z-depth-sandwich`, or `reality-to-model-peel`, run `dstack_cli.py decompose hero.jpg --out-dir layers/` to pull `L00` (de-occluded background) + `L01..LNN` (real `RGBA` foreground planes) + `layers_manifest.json` (`alpha_bbox_norm` drift guard; fall back to `dstack_cli.py matte` when strict 1:1 studio pixel lock is required).
- **Editable Layered SVG (`dstack_cli.py svg-layer`):** Draft editable vector diagrams/posters with live `<text>`, `<mask>`, and `<feDisplacementMap>` via `generation_config.image_config.task="svg_layering"` (external CDN `@import` rules stripped automatically).
- **Soft-Mask Doodle Edits & Final-Stage `dstack_cli.py rebake`:** Use rough colored outline + text labels over a photo copy for localized physical prop swaps with 2nd-order reflections, and reserve `dstack_cli.py rebake` (`thinking_level="high"`, ~60–90s) strictly as a final-stage light/shadow marriage pass on photographic composites after layout locks.

## 4. Public-Domain Archives (`bin/vstudio archives`), `match-cut` & Mode C Overlays

### 4.1 10 Public-Domain Archives & Geometric Match-Cut Registration
Source authentic primary-source artifacts across **10 public-domain archives** via `bin/vstudio archives` (**6 keyless**: `wikimedia`, `met`, `loc`, `nasa`, `internet-archive`, `nga`; **4 optional env-key**: `smithsonian` [`SMITHSONIAN_API_KEY`], `rijksmuseum` [`RIJKSMUSEUM_API_KEY`], `europeana` [`EUROPEANA_API_KEY`], `nypl` [`NYPL_API_TOKEN`]) and register sequences for the 7th Mode C archetype **`archival-match-cut`** via `bin/vstudio match-cut` (`circle`, `horizon`, `axis`, or `bbox` anchor):

```bash
# <skills> is the folder that holds this skill and visual-essay-studio
VSTUDIO="<skills>/visual-essay-studio/bin/vstudio"

# 1. Discover & fetch verified public-domain plates (auto-logs provenance in assets/manifest.json)
python3 -B "$VSTUDIO" archives sources
python3 -B "$VSTUDIO" archives search "astrolabe diagram" --sources met,loc,wikimedia --limit 10 > /tmp/items.json
python3 -B "$VSTUDIO" archives fetch /tmp/items.json assets/archives/

# 2. Geometric anchor detection & registration for archival-match-cut (circle | horizon | axis | bbox)
python3 -B "$VSTUDIO" match-cut detect assets/archives/plate_00.jpg --mode circle
python3 -B "$VSTUDIO" match-cut register assets/archives/*.jpg --mode circle --curve accelerate --duration 5.0 --out assets/match_cut/
```

### 4.2 Open-Web / Archival Photos → `Gemini Omni` → `Nano Banana` Overlays
```bash
# 1. Inspect candidate plate(s) (>= 1200px recommended, fail < 800px; palette, warmth, safe_negative_zones)
python3 -B "$VSTUDIO" overlay inspect assets/photos/hero.jpg
python3 -B "$VSTUDIO" overlay batch-inspect assets/photos/*.jpg --min-long-edge 1200

# 2. Compile Omni photo_reading.json into a typed Nano Banana JSON prompt
#    Pass --live-dom-text for interactive web essays so vector DOM owns typography!
python3 -B "$VSTUDIO" overlay compile-prompt assets/photos/photo_reading.json \
  --archetype diptych-distillation --live-dom-text

# 3. Audit generated overlay against source photo (O3/O4/O6 split, negative space, grain, contrast)
python3 -B "$VSTUDIO" overlay audit assets/photos/hero.jpg assets/overlays/hero_diptych.png \
  --archetype diptych-distillation
```

Python SDK equivalent (`visual_essay_sdk.overlays`):

```python
from visual_essay_sdk import overlays

reading_metrics = overlays.inspect_photo("assets/photos/hero.jpg")
prompt_spec = overlays.compile_prompt(
    "assets/photos/photo_reading.json",
    archetype="diptych-distillation",
    live_dom_text=True,
)
parity = overlays.audit_overlay(
    "assets/photos/hero.jpg",
    "assets/overlays/hero_diptych.png",
    archetype="diptych-distillation",
)
```

1. **Decouple identity from composition**: Keep `preserve_subject: true` and `preserve_recognizable_landmarks: true`; set `preserve_original_composition: false` for restaged `diptych-distillation` / `optical-cutout-plate`, or `true` for 1:1 `reality-to-model-peel` / `z-depth-sandwich` / `archival-match-cut` layers.
2. **Closed-loop `G_OVERLAY_PARITY` (`O1–O6`) & Tier 0/1 Governance**: Verify Tier 0 physics (`>= 4.5:1` contrast via `dstack_cli.py contrast`, `<= 2px` registration, verified `<project>/assets/manifest.json` provenance) and Tier 1 defaults (or declared `taste.md` `override:` via `dstack_cli.py pixel-audit --override ...`) and look at the pictures side by side.

## 5. Anti-Pattern Guard (Hard Refusal)

- **1P Google Media Only**: Reject any third-party generative weights or unverified scraped images without license provenance.
- **Mode A / 3D Dioramas**: **NEVER** pass flat 2D `PlaneGeometry` hero cards; pass the **Mandatory `+32°` Yaw / `+16°` Pitch Orbit-Proof Gate** (`bin/vstudio qa ... --orbit 32,16`).
- **Mode C / Archival Overlays**: **NEVER** paste raw ungraded photos behind opaque CSS cards, **NEVER** hallucinate fake landmarks or shrink an unedited photo into a diptych's lower half without semantic subtraction, and **NEVER** ship baked AI text without a `Gemini Omni` OCR check.
