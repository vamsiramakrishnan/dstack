"""Mode C Open-Web Photo -> Gemini Omni -> Nano Banana Creative Overlay SDK."""

from __future__ import annotations

import json
import math
import os
import statistics
from typing import Any

from PIL import Image

from . import StudioError

SUBSTRATE_PRESETS: dict[str, dict[str, str]] = {
    "warm-ivory": {
        "paper_hex": "#F1E0CC",
        "ink_hex": "#5C493A",
        "background_color": "warm cream, ivory, pale beige",
        "background_texture": "subtle fine-grain handmade cotton paper texture, delicate fibers, soft vintage print imperfections",
        "ink_name": "muted dark brown",
    },
    "cool-vellum": {
        "paper_hex": "#ECECE6",
        "ink_hex": "#2B3238",
        "background_color": "cool archival vellum, alabaster, pale limestone gray",
        "background_texture": "fine-grain archival cotton rag paper, subtle mineral speck, matte museum print finish",
        "ink_name": "muted charcoal slate",
    },
    "botanical-cream": {
        "paper_hex": "#F4F1E6",
        "ink_hex": "#243028",
        "background_color": "warm botanical cream, aged herbarium paper, soft linen",
        "background_texture": "uncoated 1970s art-book stock, fine analog grain, gentle halftone tooth",
        "ink_name": "deep forest charcoal",
    },
    "obsidian-mount": {
        "paper_hex": "#12151B",
        "ink_hex": "#EDE8DE",
        "background_color": "matte obsidian archival board, deep charcoal slate",
        "background_texture": "fine matte museum cotton board with subtle mineral fiber grain",
        "ink_name": "warm archival ivory",
    },
}

VALID_ARCHETYPES = (
    "diptych-distillation",
    "z-depth-sandwich",
    "tactile-field-annotation",
    "optical-cutout-plate",
    "reality-to-model-peel",
    "field-grid-distillation",
    "archival-match-cut",
)


def rgb_to_hex(rgb: tuple[float, float, float] | list[float]) -> str:
    return "#{:02X}{:02X}{:02X}".format(
        max(0, min(255, int(round(rgb[0])))),
        max(0, min(255, int(round(rgb[1])))),
        max(0, min(255, int(round(rgb[2])))),
    )


def rgb_luma(rgb: tuple[float, float, float] | list[float]) -> float:
    return 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]


def rgb_saturation(rgb: tuple[float, float, float] | list[float]) -> float:
    r, g, b = rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0
    mx, mn = max(r, g, b), min(r, g, b)
    if mx <= 1e-6:
        return 0.0
    return (mx - mn) / mx


def color_dist(
    a: tuple[float, float, float] | list[float],
    b: tuple[float, float, float] | list[float],
) -> float:
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2)


def name_color_rough(rgb: tuple[float, float, float] | list[float]) -> str:
    r, g, b = rgb
    lum = rgb_luma(rgb)
    sat = rgb_saturation(rgb)
    if lum > 225 and sat < 0.18:
        return "warm ivory" if r >= b + 4 else "pale alabaster"
    if lum < 45:
        return "deep charcoal"
    if sat < 0.14:
        return "soft warm gray" if r >= b + 3 else "soft slate gray"
    if r >= g and r >= b:
        if g > 140 and b < 110:
            return "warm ochre" if lum < 190 else "soft honey yellow"
        if g > 95 and b > 70 and lum > 155:
            return "sand beige"
        return "muted terracotta" if sat < 0.58 else "burnt sienna"
    if g >= r and g >= b:
        return "faded olive" if r > b else "muted sage green"
    return "dusty blue" if lum > 95 else "deep slate blue"


def extract_palette(
    img: Image.Image, k: int = 6, quant_colors: int = 16, min_dist: float = 34.0
) -> list[dict[str, Any]]:
    pal_img = img.convert("RGB").resize((160, 160), Image.Resampling.BILINEAR).quantize(
        colors=quant_colors, method=Image.Quantize.MEDIANCUT
    )
    palette = pal_img.getpalette() or []
    counts = sorted(pal_img.getcolors(maxcolors=256) or [], reverse=True)
    total = sum(c for c, _ in counts) or 1
    chosen: list[dict[str, Any]] = []
    for count, idx in counts:
        rgb = (palette[idx * 3], palette[idx * 3 + 1], palette[idx * 3 + 2])
        if all(color_dist(rgb, item["rgb"]) >= min_dist for item in chosen):
            chosen.append(
                {
                    "hex": rgb_to_hex(rgb),
                    "rgb": list(rgb),
                    "share": round(count / total, 4),
                    "name": name_color_rough(rgb),
                    "luma": round(rgb_luma(rgb), 1),
                    "sat": round(rgb_saturation(rgb), 3),
                }
            )
        if len(chosen) >= k:
            break
    return chosen


def find_safe_negative_zones(
    img: Image.Image, grid_rows: int = 4, grid_cols: int = 4, top_n: int = 3
) -> list[dict[str, Any]]:
    small = img.convert("RGB").resize((160, 160), Image.Resampling.BILINEAR)
    px = small.load()
    cw = 160 // grid_cols
    ch = 160 // grid_rows
    cells: list[dict[str, Any]] = []
    for r in range(grid_rows):
        for c in range(grid_cols):
            rs, gs, bs, lumas = [], [], [], []
            for y in range(r * ch, (r + 1) * ch):
                for x in range(c * cw, (c + 1) * cw):
                    R, G, B = px[x, y]
                    rs.append(R)
                    gs.append(G)
                    bs.append(B)
                    lumas.append(0.299 * R + 0.587 * G + 0.114 * B)
            std = statistics.pstdev(lumas) if len(lumas) > 1 else 0.0
            mean_rgb = (statistics.mean(rs), statistics.mean(gs), statistics.mean(bs))
            mean_lum = rgb_luma(mean_rgb)
            edge_bonus = 0.0 if (r in (0, grid_rows - 1) or c in (0, grid_cols - 1)) else 6.0
            cells.append(
                {
                    "id": f"zone_r{r}_c{c}",
                    "box_2d": [
                        int(round(r * 1000 / grid_rows)),
                        int(round(c * 1000 / grid_cols)),
                        int(round((r + 1) * 1000 / grid_rows)),
                        int(round((c + 1) * 1000 / grid_cols)),
                    ],
                    "luma_std": round(std, 2),
                    "mean_hex": rgb_to_hex(mean_rgb),
                    "ink_polarity": "dark" if mean_lum >= 135 else "light",
                    "_score": std + edge_bonus,
                }
            )
    cells.sort(key=lambda item: item["_score"])
    out: list[dict[str, Any]] = []
    for cell in cells[:top_n]:
        clean = dict(cell)
        clean.pop("_score", None)
        out.append(clean)
    return out


def _open_rgb(image_path: str) -> tuple[str, Image.Image]:
    path = os.path.abspath(image_path)
    if not os.path.isfile(path):
        raise StudioError(
            "not_found",
            f"Image file not found: {path}",
            hint="Check that the photograph path exists and is readable.",
        )
    try:
        img = Image.open(path).convert("RGB")
    except Exception as exc:
        raise StudioError(
            "invalid_input",
            f"Failed to decode image '{path}': {exc}",
            hint="Provide a valid PNG, JPEG, or WebP image.",
        ) from exc
    return path, img


def inspect_photo(image_path: str) -> dict[str, Any]:
    """Measure photograph dimensions, temperature, dominant hex chord, substrate, and safe zones."""
    path, img = _open_rgb(image_path)
    w, h = img.size
    long_edge = max(w, h)
    aspect = round(w / h, 3)

    palette = extract_palette(img, k=6)
    thumb = img.resize((80, 80), Image.Resampling.BILINEAR)
    tpx = thumb.load()
    w_sum = 0.0
    l_sum = 0.0
    n_px = 80 * 80
    for y in range(80):
        for x in range(80):
            r, g, b = tpx[x, y]
            w_sum += r - b
            l_sum += 0.299 * r + 0.587 * g + 0.114 * b
    warmth = round(w_sum / n_px, 2)
    mean_luma = round(l_sum / n_px, 1)

    if mean_luma < 62:
        substrate = "obsidian-mount"
    elif warmth >= 4.0:
        substrate = "warm-ivory"
    elif warmth <= -18.0:
        substrate = "cool-vellum"
    else:
        substrate = "warm-ivory"

    accent_pool = extract_palette(img, k=12, quant_colors=24, min_dist=22.0)
    accent_candidates = sorted(
        [p for p in accent_pool if 45 < p["luma"] < 225],
        key=lambda p: p["sat"],
        reverse=True,
    )
    lifted_accent = accent_candidates[0]["hex"] if accent_candidates else palette[0]["hex"]

    safe_zones = find_safe_negative_zones(img)
    res_status = "pass" if long_edge >= 1200 else ("warn" if long_edge >= 800 else "fail")

    preset = SUBSTRATE_PRESETS[substrate]
    return {
        "ok": res_status != "fail",
        "source_image": path,
        "dims": {"width": w, "height": h, "aspect_ratio": aspect, "long_edge": long_edge},
        "resolution_gate": res_status,
        "temperature": {
            "warmth_rb_delta": warmth,
            "mean_luma": mean_luma,
            "classification": (
                "nocturnal"
                if mean_luma < 62
                else ("warm" if warmth >= 4 else ("cool" if warmth <= -18 else "warm-neutral"))
            ),
        },
        "dominant_palette": palette,
        "recommended_substrate": {
            "preset": substrate,
            "paper_hex": preset["paper_hex"],
            "ink_hex": preset["ink_hex"],
            "lifted_accent_hex": lifted_accent,
        },
        "candidate_safe_negative_zones": safe_zones,
        "next_step": "Inspect with Gemini Omni (view_file) to verify landmarks, populate preserve_anchors[] + subtract_noise[] + poetic_caption, then run compile-prompt.",
    }


def batch_inspect(image_paths: list[str], *, min_long_edge: int = 1200) -> dict[str, Any]:
    """Inspect multiple candidate photos in memory and rank passing candidates."""
    if not isinstance(image_paths, list):
        raise StudioError("invalid_input", "image_paths must be a list of file paths.")
    results: list[dict[str, Any]] = []
    passed: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []

    for raw_path in image_paths:
        try:
            res = inspect_photo(raw_path)
            long_edge = res["dims"]["long_edge"]
            gate_ok = bool(res["ok"]) and long_edge >= min_long_edge
            res["min_long_edge_ok"] = gate_ok
            results.append(res)
            if gate_ok:
                passed.append(res)
            else:
                rejected.append(res)
        except StudioError as exc:
            err_entry = exc.to_dict()
            err_entry["source_image"] = os.path.abspath(raw_path)
            results.append(err_entry)
            rejected.append(err_entry)

    passed.sort(
        key=lambda r: (
            r["resolution_gate"] != "pass",
            -len(r["candidate_safe_negative_zones"]),
            r["temperature"]["mean_luma"],
        )
    )
    return {
        "ok": True,
        "count": len(results),
        "min_long_edge": min_long_edge,
        "passed": passed,
        "rejected": rejected,
        "results": results,
    }


def compile_prompt(
    reading: dict[str, Any] | str,
    *,
    archetype: str | None = None,
    aspect: str | None = None,
    live_dom_text: bool = False,
) -> dict[str, Any]:
    """Compile an Omni photo_reading dict/JSON path into a clean Nano Banana prompt spec.

    Returns the exact Nano Banana prompt spec schema directly (without polluting it with `"ok"`).
    """
    if isinstance(reading, str):
        rpath = os.path.abspath(reading)
        if not os.path.isfile(rpath):
            raise StudioError(
                "not_found",
                f"Reading JSON not found: {rpath}",
                hint="Pass a valid photo_reading.json path or reading dict.",
            )
        try:
            with open(rpath, "r", encoding="utf-8") as fh:
                reading_data = json.load(fh)
        except Exception as exc:
            raise StudioError(
                "invalid_input",
                f"Invalid JSON in reading file '{rpath}': {exc}",
            ) from exc
    elif isinstance(reading, dict):
        reading_data = reading
    else:
        raise StudioError(
            "invalid_input",
            "reading must be a dict or a path to a photo_reading.json file.",
        )

    if not isinstance(reading_data, dict):
        raise StudioError("invalid_input", "Decoded reading must be a JSON object.")

    chosen_archetype = archetype or reading_data.get("recommended_archetype", "diptych-distillation")
    if chosen_archetype not in VALID_ARCHETYPES:
        raise StudioError(
            "invalid_input",
            f"Unsupported overlay archetype: {chosen_archetype}",
            hint=f"Choose one of: {', '.join(VALID_ARCHETYPES)}",
        )

    chosen_aspect = aspect or (
        "1:1"
        if chosen_archetype == "archival-match-cut"
        else (
            "3:4"
            if chosen_archetype
            in (
                "diptych-distillation",
                "optical-cutout-plate",
                "z-depth-sandwich",
                "field-grid-distillation",
            )
            else "16:9"
        )
    )

    chord = reading_data.get("color_chord", {})
    preset_key = chord.get("substrate_preset", "warm-ivory")
    preset = SUBSTRATE_PRESETS.get(preset_key, SUBSTRATE_PRESETS["warm-ivory"])

    preserve_anchors = reading_data.get("preserve_anchors") or ["main recognizable subject and silhouette"]
    subtract_noise = reading_data.get("subtract_noise") or [
        "background visual clutter",
        "commercial signage",
        "distracting peripheral edges",
    ]
    palette_names = chord.get("primary_palette") or [
        "warm ivory",
        "sand beige",
        "muted terracotta",
        "dusty blue",
        "soft gray",
        "faded olive",
    ]
    lighting_mood = reading_data.get(
        "lighting_mood", "warm late-afternoon natural sunlight with soft directional shadows"
    )
    subject_type = reading_data.get("subject_type", "architectural or editorial scene")
    caption = reading_data.get("poetic_caption", "QUIET STUDY.")

    live_dom = bool(live_dom_text)
    if live_dom:
        typography_block = {
            "text": "NONE",
            "additional_text": "none",
            "instruction": "Render ZERO text, ZERO captions, ZERO letters, and ZERO watermarks anywhere on the image; reserve clean bottom negative space for live vector DOM typography.",
        }
    else:
        typography_block = {
            "text": caption,
            "placement": "centered beneath the distilled artwork near the lower margin (y ~ 93% of canvas)",
            "font_style": "elegant classic serif typography",
            "letter_spacing": "wide tracking (0.24em)",
            "font_size": "small and understated",
            "color": preset["ink_name"],
            "alignment": "center",
            "additional_text": "none",
        }

    base_constraints = [
        "Do not invent, replace, or distort recognizable landmarks, architecture, or subject identity",
        f"Preserve strictly: {'; '.join(preserve_anchors)}",
        "No borders or framing lines",
        "No watermark",
        "No logos",
        "Avoid modern graphic design clutter, plastic CGI gloss, and oversaturated HDR",
    ]
    if live_dom:
        base_constraints.append(
            "ZERO text or letters anywhere in the generated image (DOM layer owns typography)"
        )
    else:
        base_constraints.append(
            f'Render ONLY the exact quoted text "{caption}" with zero extra text or spelling errors'
        )

    if chosen_archetype == "diptych-distillation":
        spec = {
            "archetype": "diptych-distillation",
            "aspect_ratio": chosen_aspect,
            "style": f"minimalist {subject_type} editorial diptych poster, 35mm film photography paired with fine-art gouache print design",
            "reference_instructions": {
                "use_uploaded_image": True,
                "preserve_subject": True,
                "preserve_recognizable_landmarks": True,
                "preserve_original_composition": False,
                "preserve_anchors": preserve_anchors,
                "subtract_in_echo": subtract_noise,
                "instruction": (
                    "Use the uploaded photograph as the primary documentary reference. "
                    "Accurately preserve the recognizable subject, structures, iconic cast shadows, and visual identity "
                    "while restaging them into a quiet two-register minimalist art poster."
                ),
            },
            "composition": {
                "layout": "vertical editorial diptych poster",
                "structure": "two-part visual composition with clean paper-edge split",
                "top_section": {
                    "size": "approximately 50 to 54 percent of canvas height",
                    "content": "realistic photographic view preserving the uploaded reference",
                    "treatment": f"{lighting_mood}, subtle 35mm film grain, muted cinematic tonal harmony",
                    "photographic_style": "35mm analog film photography, realistic tactile textures, natural shadows",
                },
                "transition": {
                    "divider": "clean straight paper-edge transition with zero visible hard border or shadow line",
                    "spacing": "generous uninterrupted paper cushion above the miniature",
                },
                "bottom_section": {
                    "size": "approximately 46 to 50 percent of canvas height",
                    "content": "tiny centered artistic miniature echo of the exact same subject from the top photograph",
                    "placement": "centered horizontally (x ~ 50%), optically grounded at y ~ 77-79% of total canvas",
                    "scale": "small miniature vignette (20 to 42 percent of canvas width, under 9 percent of lower-half area) surrounded by 90+ percent empty textured paper",
                    "style": "soft watercolor and matte gouache architectural/editorial illustration, slightly faded museum print",
                    "semantic_subtraction": (
                        f"Retain exact silhouettes and relative proportions of [{'; '.join(preserve_anchors)}] "
                        f"while cleanly omitting [{'; '.join(subtract_noise)}] so the subject floats organically on bare handmade paper."
                    ),
                },
            },
            "background": {
                "color": preset["background_color"],
                "paper_hex_target": preset["paper_hex"],
                "texture": preset["background_texture"],
                "appearance": "matte, tactile, museum-grade, minimal",
            },
            "color_palette": {
                "primary": palette_names,
                "saturation": "low to moderate",
                "grading": "unified warm-analog film-to-gouache print harmony",
            },
            "typography": typography_block,
            "rendering": {
                "photorealism": "high in upper photograph",
                "illustration": "painterly, restrained, subtly imperfect gouache in lower miniature",
                "texture": "subtle fine-grain paper tooth unifying the entire print",
            },
            "constraints": base_constraints
            + [
                "The lower miniature must depict the exact same subject as the upper photograph",
                "Keep the lower miniature small so at least 88 percent of the lower paper register remains open negative space",
            ],
        }
    elif chosen_archetype == "reality-to-model-peel":
        spec = {
            "archetype": "reality-to-model-peel",
            "aspect_ratio": chosen_aspect,
            "style": "pixel-registered fine-art gouache & architectural study twin for live WebGL depth-peel transition",
            "reference_instructions": {
                "use_uploaded_image": True,
                "preserve_subject": True,
                "preserve_recognizable_landmarks": True,
                "preserve_original_composition": True,
                "preserve_anchors": preserve_anchors,
                "subtract_in_echo": subtract_noise,
                "instruction": (
                    "Keep 1:1 pixel-aligned camera framing, horizon line, and landmark silhouettes identical to the uploaded photo "
                    "so a shader wipe can peel seamlessly between the original photo and this painted distillation."
                ),
            },
            "transformation": {
                "medium": "matte watercolor, gouache, and fine architectural pencil over warm handmade cotton paper",
                "background_treatment": f"dissolve [{'; '.join(subtract_noise)}] into open {preset['background_color']} handmade paper",
                "foreground_preservation": f"paint [{'; '.join(preserve_anchors)}] at exact source coordinates",
            },
            "background": {
                "color": preset["background_color"],
                "texture": preset["background_texture"],
            },
            "color_palette": {"primary": palette_names, "saturation": "low to moderate"},
            "typography": {"text": "NONE", "additional_text": "none"},
            "constraints": base_constraints
            + [
                "STRICT 1:1 geometric alignment with uploaded photo — zero zoom, zero crop shift, zero perspective warp",
                "ZERO text anywhere in the painted twin",
            ],
        }
    elif chosen_archetype == "z-depth-sandwich":
        spec = {
            "archetype": "z-depth-sandwich",
            "aspect_ratio": chosen_aspect,
            "style": "editorial print poster with oversized depth-occluded Didone serif typography behind real photographic subject",
            "reference_instructions": {
                "use_uploaded_image": True,
                "preserve_subject": True,
                "preserve_recognizable_landmarks": True,
                "preserve_original_composition": True,
                "preserve_anchors": preserve_anchors,
            },
            "composition": {
                "layering": "background paper/sky -> oversized high-contrast Didone display word -> real foreground subject partially occluding letters",
                "negative_space": "maintain calm architectural breathing room around top and edges",
                "safe_zones": reading_data.get("safe_negative_zones", []),
            },
            "color_palette": {
                "primary": palette_names,
                "accent_hex": chord.get("lifted_accent_hex", "#C84B31"),
            },
            "typography": typography_block,
            "rendering": {
                "texture": "subtle 35mm analog film grain and vintage editorial halftone tooth"
            },
            "constraints": base_constraints
            + ["Foreground subject must realistically occlude the giant background headline letters"],
        }
    elif chosen_archetype == "optical-cutout-plate":
        spec = {
            "archetype": "optical-cutout-plate",
            "aspect_ratio": chosen_aspect,
            "style": "1970s archival botanical/editorial museum plate with analog grain and halftone print finish",
            "reference_instructions": {
                "use_uploaded_image": True,
                "preserve_subject": True,
                "preserve_recognizable_landmarks": True,
                "preserve_original_composition": False,
                "preserve_anchors": preserve_anchors,
            },
            "composition": {
                "layout": "3:4 vertical museum plate with generous upper cream negative space",
                "subject_placement": "highly realistic photographic subject anchored in lower two-thirds, overlapping a giant high-contrast serif headline behind it",
                "inset_proof": "tiny crisp rectangular inset thumbnail of the original photograph in upper-right margin with a 1px border",
            },
            "background": {
                "color": preset["background_color"],
                "texture": preset["background_texture"],
            },
            "color_palette": {"primary": palette_names, "saturation": "muted vintage editorial"},
            "typography": typography_block,
            "constraints": base_constraints + ["Maintain generous empty paper space in upper half"],
        }
    elif chosen_archetype == "field-grid-distillation":
        accent_hex = chord.get("lifted_accent_hex", preset["ink_hex"])
        spec = {
            "archetype": "field-grid-distillation",
            "aspect_ratio": chosen_aspect,
            "style": (
                f"procedural field-grid {subject_type} distillation print on matte "
                f"{preset['background_color']} archival paper, combining dot-density luminance lattices, "
                "fine vertical hatch shading, and clean merged outer contour rings"
            ),
            "reference_instructions": {
                "use_uploaded_image": True,
                "preserve_subject": True,
                "preserve_recognizable_landmarks": True,
                "preserve_original_composition": True,
                "preserve_anchors": preserve_anchors,
                "subtract_in_echo": subtract_noise,
                "instruction": (
                    "Distill the uploaded photograph into a multi-layer procedural field-grid print. "
                    f"Translate [{'; '.join(preserve_anchors)}] into crisp dot, vertical-hatch, and merged outer-contour glyph density "
                    f"while stripping [{'; '.join(subtract_noise)}] cleanly into open bare archival paper negative space."
                ),
            },
            "composition": {
                "layout": "archival field-grid distillation plate with >= 70% breathable paper ground",
                "density_mapping": (
                    f"Concentrate dot and vertical-hatch ink density strictly across [{'; '.join(preserve_anchors)}]; "
                    f"dissolve [{'; '.join(subtract_noise)}] to zero occupancy."
                ),
                "contour_treatment": "merge overlapping active cells into unified outer silhouette rings with zero internal Venn-diagram seams",
                "safe_zones": reading_data.get("safe_negative_zones", []),
            },
            "procedural_field_grid": {
                "preset": "imageDistill",
                "ground_hex": preset["paper_hex"],
                "ink_hex": preset["ink_hex"],
                "accent_hex": accent_hex,
                "layers": [
                    {
                        "mode": "image",
                        "zone": "full",
                        "shape": "dot",
                        "size": 13,
                        "gap": 4,
                        "aspect": 1.0,
                        "density": 0.68,
                        "fill_hex": preset["ink_hex"],
                        "union": False,
                        "outlineOnly": False,
                    },
                    {
                        "mode": "image",
                        "zone": "full",
                        "shape": "rect",
                        "size": 22,
                        "gap": -1,
                        "aspect": 1.0,
                        "rounding": 0.55,
                        "density": 0.42,
                        "stroke_hex": accent_hex,
                        "weight": 1.8,
                        "union": True,
                        "outlineOnly": True,
                    },
                    {
                        "mode": "image",
                        "zone": "lowerIsland",
                        "shape": "rect",
                        "size": 18,
                        "gap": 3,
                        "aspect": 0.21,
                        "density": 0.50,
                        "fill_hex": preset["ink_hex"],
                        "union": False,
                        "outlineOnly": False,
                    },
                ],
            },
            "background": {
                "color": preset["background_color"],
                "paper_hex_target": preset["paper_hex"],
                "texture": preset["background_texture"],
                "appearance": "matte, tactile archival cotton paper with calm negative space",
            },
            "color_palette": {
                "primary": palette_names,
                "ink_hex": preset["ink_hex"],
                "accent_hex": accent_hex,
                "saturation": "restrained archival print chord",
            },
            "typography": typography_block,
            "constraints": base_constraints
            + [
                f"Preserve [{'; '.join(preserve_anchors)}] as multi-layer dot, vertical hatch, and merged outer-contour glyph density",
                f"Strip [{'; '.join(subtract_noise)}] completely into open bare archival paper negative space",
                "Merge overlapping contour shapes cleanly along outer edges with zero internal Venn-diagram seams",
            ],
        }
    elif chosen_archetype == "archival-match-cut":
        accent_hex = chord.get("lifted_accent_hex", preset["ink_hex"])
        match_anchor = reading_data.get("match_cut_anchor") or {
            "mode": "circle",
            "cx": 0.5,
            "cy": 0.5,
            "r": 0.28,
        }
        spec = {
            "archetype": "archival-match-cut",
            "aspect_ratio": chosen_aspect,
            "style": (
                f"museum-grade archival {subject_type} specimen plate harmonized for geometric match-cut cinema, "
                f"centered on matte {preset['background_color']} cotton-rag ground with authentic engraving or film patina"
            ),
            "reference_instructions": {
                "use_uploaded_image": True,
                "preserve_subject": True,
                "preserve_recognizable_landmarks": True,
                "preserve_original_composition": True,
                "preserve_anchors": preserve_anchors,
                "subtract_in_echo": subtract_noise,
                "instruction": (
                    "Use the uploaded archival plate as strict documentary reference. "
                    f"Preserve exact silhouette, center alignment, and scale of [{'; '.join(preserve_anchors)}] "
                    "at the locked geometric registration anchor while cleanly harmonizing peripheral clutter "
                    f"[{'; '.join(subtract_noise)}] into calm matte archival paper surround."
                ),
            },
            "composition": {
                "layout": "centered geometric match-cut archival plate with calm uniform outer matte margin",
                "registration_anchor": match_anchor,
                "framing": "keep primary circular, horizon, or axial motif locked rigidly to the target reticle coordinates with zero drift or crop shift",
                "safe_zones": reading_data.get("safe_negative_zones", []),
            },
            "background": {
                "color": preset["background_color"],
                "paper_hex_target": preset["paper_hex"],
                "texture": preset["background_texture"],
                "appearance": "calm matte archival museum paper extending cleanly to all four edges",
            },
            "color_palette": {
                "primary": palette_names,
                "ink_hex": preset["ink_hex"],
                "accent_hex": accent_hex,
                "saturation": "low to moderate archival print harmony",
            },
            "typography": {"text": "NONE", "additional_text": "none"} if live_dom else typography_block,
            "constraints": base_constraints
            + [
                "STRICT geometric anchor lock — preserve exact center, radius/horizon/axis orientation, and scale of the focal motif",
                "Maintain clean matte archival paper surround with zero hard rectangular scan borders or black corners",
            ],
        }
    else:  # tactile-field-annotation
        spec = {
            "archetype": "tactile-field-annotation",
            "aspect_ratio": chosen_aspect,
            "style": "quiet 35mm matte-graded documentary plate prepared for live 1px SVG / Rough.js field marginalia",
            "reference_instructions": {
                "use_uploaded_image": True,
                "preserve_subject": True,
                "preserve_recognizable_landmarks": True,
                "preserve_original_composition": True,
                "preserve_anchors": preserve_anchors,
            },
            "treatment": {
                "grading": f"{lighting_mood}, gentle analog film grain, lowered harsh contrast in safe negative zones",
                "safe_negative_zones": reading_data.get("safe_negative_zones", []),
            },
            "typography": {"text": "NONE", "additional_text": "none"},
            "constraints": base_constraints
            + [
                "Preserve exact 1:1 photo geometry; render ZERO baked text or callouts (DOM/SVG owns annotations)"
            ],
        }

    return spec


def audit_overlay(
    source_path: str, overlay_path: str, *, archetype: str = "diptych-distillation"
) -> dict[str, Any]:
    """Run quantitative O3/O4/O6 parity checks on a generated overlay against its source photo."""
    if archetype not in VALID_ARCHETYPES:
        raise StudioError(
            "invalid_input",
            f"Unsupported overlay archetype: {archetype}",
            hint=f"Choose one of: {', '.join(VALID_ARCHETYPES)}",
        )
    src_abs, src = _open_rgb(source_path)
    ov_abs, ov = _open_rgb(overlay_path)
    w, h = ov.size

    sw = 240
    sh = max(1, int(round(h * sw / w)))
    small = ov.resize((sw, sh), Image.Resampling.BILINEAR)
    px = small.load()

    checks: list[dict[str, Any]] = []
    report: dict[str, Any] = {
        "source": src_abs,
        "overlay": ov_abs,
        "archetype": archetype,
        "dims": {"width": w, "height": h, "aspect": round(w / h, 3)},
    }

    if archetype == "diptych-distillation":
        r0, r1 = int(sh * 0.35), int(sh * 0.70)
        best_y, best_diff = r0, -1.0
        for y in range(r0, r1):
            d = 0.0
            for x in range(sw):
                rA, gA, bA = px[x, y]
                rB, gB, bB = px[x, y + 1]
                d += abs(rA - rB) + abs(gA - gB) + abs(bA - bB)
            d /= sw * 3.0
            if d > best_diff:
                best_diff = d
                best_y = y
        split_ratio = round(best_y / sh, 3)

        y_start = min(sh - 1, best_y + 4)
        mw = max(1, int(sw * 0.15))
        mr, mg, mb = [], [], []
        for y in range(y_start, sh):
            for x in list(range(0, mw)) + list(range(sw - mw, sw)):
                r, g, b = px[x, y]
                mr.append(r)
                mg.append(g)
                mb.append(b)
        paper_rgb = (statistics.median(mr), statistics.median(mg), statistics.median(mb))
        paper_hex = rgb_to_hex(paper_rgb)

        fpx = ov.load()
        fy0 = min(h - 1, int(h * (split_ratio + 0.05)))
        fy1 = min(h, fy0 + 120)
        fx1 = min(w, 120)
        lumas = []
        for y in range(fy0, fy1, 2):
            for x in range(10, fx1, 2):
                lumas.append(rgb_luma(fpx[x, y]))
        grain_std = round(statistics.pstdev(lumas), 2) if len(lumas) > 1 else 0.0

        lh = max(1, sh - y_start)
        cut_text = int(lh * 0.80)
        non_paper = 0
        mini_xs, mini_ys, mini_rgbs = [], [], []
        for dy in range(lh):
            y = y_start + dy
            for x in range(sw):
                rgb = px[x, y]
                if color_dist(rgb, paper_rgb) > 20.0:
                    non_paper += 1
                    if dy < cut_text:
                        mini_xs.append(x)
                        mini_ys.append(y)
                        mini_rgbs.append(rgb)

        neg_space_pct = round((1.0 - non_paper / (lh * sw)) * 100.0, 1)
        if mini_xs:
            mini_w_pct = round((max(mini_xs) - min(mini_xs)) / sw * 100.0, 1)
            mini_h_pct = round((max(mini_ys) - min(mini_ys)) / sh * 100.0, 1)
            mini_cx = round(((min(mini_xs) + max(mini_xs)) / 2.0) / sw, 3)
            mini_cy = round(((min(mini_ys) + max(mini_ys)) / 2.0) / sh, 3)
            mini_area_pct = round(len(mini_xs) / (lh * sw) * 100.0, 1)
        else:
            mini_w_pct = mini_h_pct = mini_cx = mini_cy = mini_area_pct = 0.0

        src_pal = extract_palette(src, k=20, quant_colors=24, min_dist=14.0)
        if mini_rgbs:
            step = max(1, len(mini_rgbs) // 300)
            dists = [min(color_dist(rgb, p["rgb"]) for p in src_pal) for rgb in mini_rgbs[::step]]
            harmony_delta = round(statistics.mean(dists), 1)
        else:
            harmony_delta = 999.0

        report["metrics"] = {
            "split_ratio_photo": split_ratio,
            "paper_hex": paper_hex,
            "paper_grain_luma_std": grain_std,
            "lower_negative_space_pct": neg_space_pct,
            "miniature_width_pct": mini_w_pct,
            "miniature_height_pct": mini_h_pct,
            "miniature_area_of_lower_pct": mini_area_pct,
            "miniature_center": [mini_cx, mini_cy],
            "palette_harmony_rgb_delta": harmony_delta,
        }

        checks = [
            {
                "id": "O3.1_split_balance",
                "pass": 0.44 <= split_ratio <= 0.64,
                "value": split_ratio,
                "target": "0.44..0.64",
            },
            {
                "id": "O3.2_lower_negative_space",
                "pass": neg_space_pct >= 82.0,
                "value": neg_space_pct,
                "target": ">= 82.0%",
            },
            {
                "id": "O3.3_miniature_restraint",
                "pass": 8.0 <= mini_w_pct <= 55.0 and mini_area_pct <= 16.0,
                "value": f"w={mini_w_pct}%, area={mini_area_pct}%",
                "target": "w 8..55%, area <= 16%",
            },
            {
                "id": "O3.4_miniature_centering",
                "pass": 0.42 <= mini_cx <= 0.58,
                "value": mini_cx,
                "target": "0.42..0.58",
            },
            {
                "id": "O4.1_paper_tactile_grain",
                "pass": 1.5 <= grain_std <= 8.5,
                "value": grain_std,
                "target": "1.5..8.5",
            },
            {
                "id": "O4.2_chromatic_harmony",
                "pass": harmony_delta <= 58.0,
                "value": harmony_delta,
                "target": "<= 58.0 RGB delta",
            },
        ]
    elif archetype == "archival-match-cut":
        from . import match_cut as _match_cut

        src_pal = extract_palette(src, k=6)
        ov_pal = extract_palette(ov, k=6)
        dists = [min(color_dist(p["rgb"], q["rgb"]) for q in src_pal) for p in ov_pal]
        harmony_delta = round(statistics.mean(dists), 1)
        ov_anchor = _match_cut.detect_anchor(ov_abs, mode="circle")
        anchor_cx = float(ov_anchor["cx"])
        anchor_cy = float(ov_anchor["cy"])
        report["metrics"] = {
            "source_dims": list(src.size),
            "overlay_dims": [w, h],
            "palette_harmony_rgb_delta": harmony_delta,
            "detected_anchor": {
                "cx": anchor_cx,
                "cy": anchor_cy,
                "r": ov_anchor.get("r"),
                "confidence": ov_anchor.get("confidence"),
            },
        }
        checks = [
            {
                "id": "O4.2_chromatic_harmony",
                "pass": harmony_delta <= 68.0,
                "value": harmony_delta,
                "target": "<= 68.0 RGB delta",
            },
            {
                "id": "O6.1_resolution_floor",
                "pass": max(w, h) >= 800,
                "value": max(w, h),
                "target": ">= 800px",
            },
            {
                "id": "O7.1_anchor_lock_centering",
                "pass": 0.25 <= anchor_cx <= 0.75 and 0.25 <= anchor_cy <= 0.75,
                "value": [round(anchor_cx, 3), round(anchor_cy, 3)],
                "target": "cx,cy in 0.25..0.75",
            },
        ]
    else:
        src_pal = extract_palette(src, k=6)
        ov_pal = extract_palette(ov, k=6)
        dists = [min(color_dist(p["rgb"], q["rgb"]) for q in src_pal) for p in ov_pal]
        harmony_delta = round(statistics.mean(dists), 1)
        report["metrics"] = {
            "source_dims": list(src.size),
            "overlay_dims": [w, h],
            "palette_harmony_rgb_delta": harmony_delta,
        }
        checks = [
            {
                "id": "O4.2_chromatic_harmony",
                "pass": harmony_delta <= 68.0,
                "value": harmony_delta,
                "target": "<= 68.0 RGB delta",
            },
            {
                "id": "O6.1_resolution_floor",
                "pass": max(w, h) >= 800,
                "value": max(w, h),
                "target": ">= 800px",
            },
        ]

    passed = all(c["pass"] for c in checks)
    report["checks"] = checks
    report["pass"] = passed
    report["ok"] = passed
    return report
