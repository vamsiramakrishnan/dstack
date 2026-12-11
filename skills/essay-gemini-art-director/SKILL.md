---
name: essay-gemini-art-director
description: 'Use when a visual essay needs a first-party Google media asset, a local image study, a reference-guided edit or an audit of material and lighting. Do not use for building page layouts or validating scroll-essay specifications.'
metadata:
    author: visual-essay-studio
    version: 6.2.0
license: MIT
compatibility: "Local inspection uses the dstack CLI and visual_essay_sdk with Python >=3.12 and Pillow. Live generation needs an enabled first-party Google endpoint for the selected modality."
---
# Direct an image, motion or sound asset

Start from an approved beat, the reference to preserve, the required dimensions and the named scene or layer that consumes the asset. Inspect a local crop or keyed still at final scale first. Choose a first-party Google surface only when its capability advances that review. For live work, use the configured endpoint, confirm the call budget and record the actual model, inputs, usage and output dimensions in `assets/manifest.json`. Verify the license of each archival item.

## 1P Google Model Routing & Archival Pairing

| Model / Tool | Role in 4-Axis Visual Essays |
|---|---|
| **`Nano Banana 3`** (`gemini-nano-banana-3`, Primary) | `131K` input context, subject-derived `assets/style_bible.png`, **`dstack_cli.py dna extract`** world distillation, **role-separated multi-reference & session `dstack_cli.py shoot`** (up to 14 refs, HEX lock, `1K`–`8K`), **promptable perception** (`dstack_cli.py perceive --mode normals\|depth\|segment`), **native `RGBA` cutouts** (`background="transparent"`), **single-call Layer Decomposition** (`dstack_cli.py decompose` -> `L0` de-occluded + `L1..LN` `RGBA`), **editable layered SVG** (`dstack_cli.py svg-layer` via `generation_config.image_config.task="svg_layering"`), **soft-mask visual doodle edits**, seamless PBR swatches, Mode C text-free (`--live-dom-text`) distilled echoes, and **final-stage `dstack_cli.py rebake --regions FILE`** for a scoped lighting revision. |
| **`Nano Banana Pro`** (`gemini-3-pro-image`) | Secondary high-resolution orthographic cutaways and static editorial overlays (`diptych-distillation`, `optical-cutout-plate`, `z-depth-sandwich`) when an alternate Thinking-mode plate is needed. |
| **`Nano Banana 2 Lite`** (`gemini-3.1-flash-lite-image`) | Rapid multi-angle specimen sheets, sprite variants, and `W0.5` Divergence Quota forks (**Native Proven A**, **Hybrid B**, **Uncharted Wildcard C**). |
| **`Veo 3.1`** | 720p/1080p/4K **first-frame → last-frame bridges** and organic `THREE.VideoTexture` plates. |
| **`Gemini Omni Flash`** | Archival/photo suitability triage, `photo_reading.json` (`preserve_anchors[]`, `subtract_noise[]`, `safe_negative_zones[]`, `match_cut_anchor`), closed-loop `G_OVERLAY_PARITY` (`O1–O6`) & OCR checks, plus masked ambient loops. |
| **`Lyria`** | Quiet (`-18` to `-24 LUFS`, `<= -2.0 dBTP` post-AAC) ducked stems synced to `timing.json`. |
| **`bin/vstudio archives` & `match-cut`** | Source real primary artifacts from **10 PD archives** (6 keyless: `wikimedia`, `met`, `loc`, `nasa`, `internet-archive`, `nga`; 4 env-key: `smithsonian`, `rijksmuseum`, `europeana`, `nypl`) and register `circle`/`horizon`/`axis`/`bbox` anchors (`<= 2px` drift) for `archival-match-cut`. |

## Gotchas
- **1P Google media only**: Never use third-party image/video checkpoints or stock-photo slideshows disguised as 3D motion; log verified licenses/provenance for every external or archival plate in `assets/manifest.json` (Tier 0).
- **Never paste finished scene posters onto flat `PlaneGeometry` in Mode A**: `Nano Banana 3` plates are 3D modeling blueprints; sculpted geometry + seamless PBR swatches must pass the `+32°/+16°` Orbit-Proof gate.
- **Guard `decompose` registration & `rebake` cost**: Inspect `alpha_bbox_norm` in `layers_manifest.json` when using `dstack_cli.py decompose` (use `dstack_cli.py matte` for strict 1:1 studio cutouts), and define protected labels, editable subject regions and their shadow allowance before a final `dstack_cli.py rebake --regions FILE`. Review the candidate and its region checks.
- **Always pass `--live-dom-text` on Mode C interactive essays**: Set `typography.text = "NONE"` in `bin/vstudio overlay compile-prompt` so vector DOM/SVG owns responsive serif typography (`>= 4.5:1` contrast via `dstack_cli.py contrast`).
- **Check `THREE.NoColorSpace` on Sobel normal & roughness maps**: Only albedo maps (`_albedo.webp`) use `SRGBColorSpace`; setting `SRGBColorSpace` on Sobel normal or roughness maps corrupts tangent-space shading.

## Progressive Disclosure Sub-Skill Router (`get_skill_resources`)

| Task | Sub-Skill (`subskills/...`) | When to Load |
|---|---|---|
| **Style Bibles, PBR Maps, 10 PD Archives & Match-Cut Overlays** | `subskills/plates-and-pbr.md` | Generating subject-derived `style_bible.png`, building Sobel PBR maps (`bin/vstudio materials`), sourcing `bin/vstudio archives`, registering `bin/vstudio match-cut`, or auditing `G_OVERLAY_PARITY`. |
| **`Veo 3.1` Bridges, `VideoTexture` Loops & Audio Stems** | `subskills/veo-loops-and-audio.md` | Producing seek-safe `THREE.VideoTexture` loops, first-to-last frame `Veo 3.1` bridges, or deterministic `Lyria` / `bin/vstudio soundtrack` audio verified with `motion-gate` and `audio-gate`. |
