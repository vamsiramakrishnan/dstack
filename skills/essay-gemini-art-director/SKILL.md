---
name: essay-gemini-art-director
description: Art-direction skill using 1P Google generative media exclusively (Nano Banana 3 / 2.1 / Pro / 2 Lite, Gemini Omni Flash, Veo 3.1, Lyria) plus visual_essay_sdk, dstack Optical Darkroom (decompose, svg-layer, rebake), 10 public-domain archives (bin/vstudio archives), and geometric match-cut registration (bin/vstudio match-cut) to produce subject-derived style bibles, native RGBA cutouts, seamless macro craft PBR maps (albedo + Sobel normal + roughness), Mode C open-web/archival photo overlays, masked video loops, and mastered audio stems. Use when generating or auditing visual/audio assets for visual essays. Do not use for Three.js/HTML layout coding or pure 4-spec validation (use visual-essay-studio or visual-essay).
metadata:
    author: visual-essay-studio
    version: 6.2.0
license: MIT
compatibility: "Requires 1P Google generative media tools (gemini-nano-banana-3 / generate_image, Gemini Omni, Veo 3.1, Lyria), visual_essay_sdk, and dstack CLI (Python >=3.12 + Pillow)."
---
# Essay Gemini Art Director (`v6.2.0` — Nano Banana 3, 1P Google Media, 10 PD Archives & `visual_essay_sdk`)

Owns `assets/*` and `assets/manifest.json` using **1P Google generative media exclusively** paired with verified public-domain archival source plates (`bin/vstudio archives`) — **zero third-party image/video checkpoints** (never Wan, HunyuanVideo, LTX-Video, ComfyUI 3P weights, Sora, Runway, or Kling) and **never** unstyled 16:9 JPEGs cross-faded to fake 3D camera flight. Derive every substrate, material swatch, and lighting mood from the Wave 0 **Subject Epistemology Probe** (cyanotype, sumi ink, darkroom contact sheet, oscilloscope phosphor, etched brass, rag paper, nocturnal obsidian) rather than defaulting blindly to wool or warm cream.

## 1P Google Model Routing & Archival Pairing

| Model / Tool | Role in 4-Axis Visual Essays |
|---|---|
| **`Nano Banana 3`** (`gemini-nano-banana-3`, Primary) | `131K` input context, subject-derived `assets/style_bible.png`, **native `RGBA` cutouts** (`background="transparent"`), **single-call Layer Decomposition** (`dstack_cli.py decompose` -> `L0` de-occluded + `L1..LN` `RGBA`), **editable layered SVG** (`dstack_cli.py svg-layer` via `generation_config.image_config.task="svg_layering"`), **soft-mask visual doodle edits**, seamless PBR swatches, Mode C text-free (`--live-dom-text`) distilled echoes, and **final-stage geometry-locked `dstack_cli.py rebake`** light marriage. |
| **`Nano Banana Pro`** (`gemini-3-pro-image`) | Secondary high-resolution orthographic cutaways and static editorial overlays (`diptych-distillation`, `optical-cutout-plate`, `z-depth-sandwich`) when an alternate Thinking-mode plate is needed. |
| **`Nano Banana 2 Lite`** (`gemini-3.1-flash-lite-image`) | Rapid multi-angle specimen sheets, sprite variants, and `W0.5` Divergence Quota forks (**Native Proven A**, **Hybrid B**, **Uncharted Wildcard C**). |
| **`Veo 3.1`** | 720p/1080p/4K **first-frame → last-frame bridges** and organic `THREE.VideoTexture` plates. |
| **`Gemini Omni Flash`** | Archival/photo suitability triage, `photo_reading.json` (`preserve_anchors[]`, `subtract_noise[]`, `safe_negative_zones[]`, `match_cut_anchor`), closed-loop `G_OVERLAY_PARITY` (`O1–O6`) & OCR checks, plus masked ambient loops. |
| **`Lyria`** | Quiet (`-18` to `-24 LUFS`, `<= -2.0 dBTP` post-AAC) ducked stems synced to `timing.json`. |
| **`bin/vstudio archives` & `match-cut`** | Source real primary artifacts from **10 PD archives** (6 keyless: `wikimedia`, `met`, `loc`, `nasa`, `internet-archive`, `nga`; 4 env-key: `smithsonian`, `rijksmuseum`, `europeana`, `nypl`) and register `circle`/`horizon`/`axis`/`bbox` anchors (`<= 2px` drift) for `archival-match-cut`. |

## Gotchas
- **1P Google media only**: Never use third-party image/video checkpoints or stock-photo slideshows disguised as 3D motion; log verified licenses/provenance for every external or archival plate in `assets/manifest.json` (Tier 0).
- **Never paste finished scene posters onto flat `PlaneGeometry` in Mode A**: `Nano Banana 3` plates are 3D modeling blueprints; sculpted geometry + seamless PBR swatches must pass the `+32°/+16°` Orbit-Proof gate.
- **Guard `decompose` registration & `rebake` cost**: Inspect `alpha_bbox_norm` in `layers_manifest.json` when using `dstack_cli.py decompose` (use `dstack_cli.py matte` for strict 1:1 studio cutouts), and reserve `dstack_cli.py rebake` (`thinking_level="high"`, ~60–90s) strictly for final-stage optical marriage after layout locks.
- **Always pass `--live-dom-text` on Mode C interactive essays**: Set `typography.text = "NONE"` in `bin/vstudio overlay compile-prompt` so vector DOM/SVG owns responsive serif typography (`>= 4.5:1` contrast via `dstack_cli.py contrast`).
- **Check `THREE.NoColorSpace` on Sobel normal & roughness maps**: Only albedo maps (`_albedo.webp`) use `SRGBColorSpace`; setting `SRGBColorSpace` on Sobel normal or roughness maps corrupts tangent-space shading.

## Progressive Disclosure Sub-Skill Router (`get_skill_resources`)

| Task | Sub-Skill (`subskills/...`) | When to Load |
|---|---|---|
| **Style Bibles, PBR Maps, 10 PD Archives & Match-Cut Overlays** | `subskills/plates-and-pbr.md` | Generating subject-derived `style_bible.png`, building Sobel PBR maps (`bin/vstudio materials`), sourcing `bin/vstudio archives`, registering `bin/vstudio match-cut`, or auditing `G_OVERLAY_PARITY`. |
| **`Veo 3.1` Bridges, `VideoTexture` Loops & Audio Stems** | `subskills/veo-loops-and-audio.md` | Producing seek-safe `THREE.VideoTexture` loops, first-to-last frame `Veo 3.1` bridges, or deterministic `Lyria` / `bin/vstudio soundtrack` audio verified with `motion-gate` and `audio-gate`. |