#!/usr/bin/env python3
"""dstack v7.1.0 Atelier World Studio: DNA Extraction, Multi-Reference Shoot & Promptable Perception.

Provides three offline-default / live-capable modules imported by dstack_cli.py:
  1. extract_world_dna (dna extract) — Distills dominant Lab/HEX chords, lighting/grain profile,
     and optional Gemini 4 art-direction grammar from reference plates; optionally seeds T+ manifold.
  2. shoot_plate (shoot) — Role-separated multi-reference Nano Banana 3 studio (up to 14 refs,
     HEX palette lock, DNA injection, transparent RGBA, hard masks, and multi-turn series sessions)
     plus automatic pixel-audit / taste / jury gating.
  3. perceive_visual_map (perceive) — Promptable visual perception via Nano Banana 3 lossless PNG
     contracts (3D surface normals, steerable metric depth, and referring segmentation -> regions.json).
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import math
import random
import statistics
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import dstack_darkroom
from PIL import Image, ImageDraw, ImageFilter, ImageStat

_VALID_SIZE = ("1K", "2K", "4K", "8K")
_VALID_THINKING = ("minimal", "medium", "high")
_VALID_BACKGROUND = ("auto", "transparent", "opaque")


def _extract_interaction_text(data: dict[str, Any]) -> str:
    """Extract concatenated text from v1beta/interactions response."""
    chunks: list[str] = []
    for step in data.get("steps", []) or []:
        if step.get("type") != "model_output":
            continue
        for blk in step.get("content", []) or []:
            if blk.get("type") == "text" and blk.get("text"):
                chunks.append(str(blk["text"]))
    if chunks:
        return "\n".join(chunks).strip()
    for item in data.get("outputs", []) or []:
        if isinstance(item, dict) and item.get("text"):
            chunks.append(str(item["text"]))
    if chunks:
        return "\n".join(chunks).strip()
    out_txt = data.get("output_text")
    return str(out_txt).strip() if out_txt else ""


def _parse_hex_rgb(hex_str: str) -> tuple[int, int, int]:
    cleaned = hex_str.strip().lstrip("#")
    if len(cleaned) != 6:
        raise ValueError(f"Expected 6-digit hex color, got '{hex_str}'.")
    return int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16)


def _encode_resized_jpeg_b64(src: Path, max_dim: int = 512) -> tuple[str, str]:
    with Image.open(src) as im:
        rgb = im.convert("RGB")
        if max(rgb.width, rgb.height) > max_dim:
            scale = max_dim / float(max(rgb.width, rgb.height))
            rgb = rgb.resize(
                (max(16, round(rgb.width * scale)), max(16, round(rgb.height * scale))),
                Image.Resampling.LANCZOS,
            )
        buf = io.BytesIO()
        rgb.save(buf, format="JPEG", quality=86)
    return base64.b64encode(buf.getvalue()).decode("ascii"), "image/jpeg"


# ---------------------------------------------------------------------------
# 1. dna extract — Structured World-DNA Distillation
# ---------------------------------------------------------------------------


def _quiet_edge(path: Path) -> str | None:
    """Describe a clear difference in edge detail, never a guessed subject or light source."""
    with Image.open(path) as source:
        gray = source.convert("L")
        gray.thumbnail((256, 256))
    if min(gray.size) < 12:
        return None
    edges = gray.filter(ImageFilter.FIND_EDGES).crop((1, 1, gray.width - 1, gray.height - 1))
    w, h = edges.size
    sides = {
        "left": (0, 0, w // 3, h),
        "right": (w - w // 3, 0, w, h),
        "top": (0, 0, w, h // 3),
        "bottom": (0, h - h // 3, w, h),
    }
    energy = {key: ImageStat.Stat(edges.crop(box)).mean[0] for key, box in sides.items()}
    # Compare opposite thirds. Ignore tiny or ambiguous differences.
    a, b = max((("left", "right"), ("top", "bottom")), key=lambda pair: abs(energy[pair[0]] - energy[pair[1]]))
    quiet, busy = sorted((a, b), key=energy.get)
    if energy[busy] - energy[quiet] >= 4 and energy[busy] >= 2 * energy[quiet]:
        return quiet
    return None


def extract_world_dna(
    image_paths: Sequence[str | Path],
    out_json: str | Path,
    *,
    name: str | None = None,
    seed_manifold: str | Path | None = None,
    backend: str = "local",
    model: str = "gemini-4-hydrogen",
) -> dict[str, Any]:
    """Measure palette, grain and edge distribution, with optional reference analysis."""
    import dstack_cli

    if not image_paths:
        raise ValueError("Supply at least one reference image path.")
    if backend not in ("local", "gemini"):
        raise ValueError(f"Unsupported backend '{backend}'; choose 'local' or 'gemini'.")

    resolved_paths: list[Path] = []
    for raw_p in image_paths:
        p = Path(raw_p).resolve()
        if not p.is_file():
            raise FileNotFoundError(f"Reference image not found: {p}")
        resolved_paths.append(p)

    per_image: list[dict[str, Any]] = []
    merged_clusters: list[dict[str, Any]] = []

    for p in resolved_paths:
        audit = dstack_cli.pixel_audit(p, preset="atelier-world")
        _, craft = dstack_darkroom._local_perceptual_64d(p)
        per_image.append({
            "path": str(p),
            "filename": p.name,
            "size": [audit["width"], audit["height"]],
            "aspect_ratio": audit["aspect_ratio"],
            "polarity": audit["recommended_polarity"],
            "mean_luma": audit["mean_luma"],
            "warmth_rb": audit["warmth_rb"],
            "bg_grain_std": audit["bg_grain_std"],
            "calm_ground_ratio": audit["calm_ground_ratio"],
            "accent_share": audit["accent_share"],
            "chromatic_hue_clusters": audit["chromatic_hue_clusters"],
            "figure_ground_delta_e": audit["figure_ground_delta_e"],
            "edge_entropy": audit["edge_entropy"],
            "corner_calm": craft["corner_calm"],
            "quiet_edge": _quiet_edge(p),
            "clutter_frac": craft["clutter_frac"],
            "dominant_palette": audit["dominant_palette"],
        })
        for cl in audit["dominant_palette"]:
            rgb = _parse_hex_rgb(cl["hex"])
            lab = dstack_cli._rgb_to_lab(rgb)
            merged_clusters.append({
                "hex": cl["hex"],
                "rgb": rgb,
                "lab": lab,
                "weight": float(cl["share"]) / len(resolved_paths),
                "chroma": float(cl.get("chroma", 0.0)),
            })

    merged_clusters.sort(key=lambda c: -c["weight"])
    chord_entries: list[dict[str, Any]] = []
    for cand in merged_clusters:
        matched = None
        for existing in chord_entries:
            if dstack_cli._delta_e76(existing["lab"], cand["lab"]) < 14.0:
                matched = existing
                break
        if matched is not None:
            matched["weight"] += cand["weight"]
        else:
            chord_entries.append(dict(cand))

    chord_entries.sort(key=lambda c: -c["weight"])
    dominant_chord = [c["hex"] for c in chord_entries[:5]]
    palette_chord = [
        {"hex": c["hex"], "weight": round(c["weight"], 4), "chroma": round(c["chroma"], 1)}
        for c in chord_entries[:6]
    ]

    min_fg_de = round(min(a["figure_ground_delta_e"] for a in per_image), 2)
    max_hues = max(a["chromatic_hue_clusters"] for a in per_image)
    median_calm = round(statistics.median(a["calm_ground_ratio"] for a in per_image), 4)
    median_grain = round(statistics.median(a["bg_grain_std"] for a in per_image), 2)
    light_cnt = sum(1 for a in per_image if a["polarity"] == "light")
    dark_cnt = len(per_image) - light_cnt

    # A histogram cannot identify a lens, a light source or a surface material.
    # Keep these fields for existing DNA readers and leave unknowns unset.
    lighting_profile = "unmeasured"
    lighting_directive = grain_directive = camera_optics = anti_slop_block = ""
    composition = []
    edge = per_image[0]["quiet_edge"]
    if edge and all(a["quiet_edge"] == edge for a in per_image):
        composition.append(f"Keep the {edge} third quieter than the opposite third.")
    art_direction_analysis: dict[str, Any] = {
        "source": "deterministic-pixel-audit",
        "world_premise": name or f"Reference set ({len(resolved_paths)} images)",
        "lighting_geometry": "",
        "camera_lens_and_dof": "",
        "medium_and_surface": "",
        "material_pairings": [],
        "compositional_operators": composition,
        "world_invariants": [],
        "negative_anti_slop": [],
    }

    used_provider = "local-deterministic"
    used_model = "dstack-pixel-audit-v7.1"
    usage_out: dict[str, Any] = {}

    if backend == "gemini":
        api_key = dstack_darkroom._resolve_gemini_api_key()
        if not api_key:
            raise ValueError("dna extract --backend gemini requires GEMINI_API_KEY, GOOGLE_API_KEY, or GEMINI_ACCESS_TOKEN.")
        schema = {
            "type": "object",
            "required": [
                "world_premise",
                "material_pairings",
                "lighting_geometry",
                "camera_lens_and_dof",
                "medium_and_surface",
                "compositional_operators",
                "world_invariants",
                "negative_anti_slop",
            ],
            "properties": {
                "world_premise": {"type": "string"},
                "material_pairings": {"type": "array", "items": {"type": "string"}},
                "lighting_geometry": {"type": "string"},
                "camera_lens_and_dof": {"type": "string"},
                "medium_and_surface": {"type": "string"},
                "compositional_operators": {"type": "array", "items": {"type": "string"}},
                "world_invariants": {"type": "array", "items": {"type": "string"}},
                "negative_anti_slop": {"type": "array", "items": {"type": "string"}},
            },
        }
        inputs: list[dict[str, Any]] = [
            {
                "type": "text",
                "text": (
                    "Find the visible decisions another photographer or illustrator could repeat. "
                    "Describe shared cues in terms that work with new subjects and a new image order. "
                    "Where does the eye land first? What stays quiet? Describe crop, scale, shadow edges, "
                    "focus falloff and the way highlights change across a material boundary. "
                    "Separate recurring relationships from one-off props. Leave uncertain fields empty. "
                    "Do not guess focal lengths, aperture, equipment, materials or intent. "
                    "Reserve exclusions for visible inconsistencies between these references. "
                    f"Measured colors by coverage — {', '.join(dominant_chord)}. Return JSON matching the schema."
                ),
            }
        ]
        for p in resolved_paths[:6]:
            b64, mime = _encode_resized_jpeg_b64(p, max_dim=512)
            inputs.append({"type": "image", "mime_type": mime, "data": b64})

        payload = {
            "model": model,
            "input": inputs,
            "response_format": {"type": "text", "mime_type": "application/json", "schema": schema},
            "store": False,
        }
        data, _ = dstack_darkroom._nb3_interactions_post(payload, api_key=api_key, timeout=180)
        raw_txt = _extract_interaction_text(data)
        if not raw_txt:
            raise ValueError(f"Gemini DNA extraction returned empty response from {model}.")
        parsed_analysis = json.loads(raw_txt)
        parsed_analysis["source"] = model
        art_direction_analysis = parsed_analysis
        lighting_directive = str(parsed_analysis.get("lighting_geometry") or lighting_directive)
        if lighting_directive:
            lighting_profile = "reference-analysis"
        camera_optics = str(parsed_analysis.get("camera_lens_and_dof") or camera_optics)
        grain_directive = str(parsed_analysis.get("medium_and_surface") or grain_directive)
        neg_list = [str(x).strip() for x in parsed_analysis.get("negative_anti_slop", []) if str(x).strip()]
        if neg_list:
            anti_slop_block = "Avoid " + ", ".join(neg_list[:3]) + "."
        used_provider = "gemini-developer-api"
        used_model = model
        usage_out = data.get("usage") or {}

    seeded_info: dict[str, Any] | None = None
    if seed_manifold is not None:
        mpath = Path(seed_manifold)
        taste_backend = "local" if backend == "local" else "auto"
        last_taste: dict[str, Any] = {}
        for idx, p in enumerate(resolved_paths, start=1):
            last_taste = dstack_darkroom.taste_add(
                mpath,
                p,
                pole="positive",
                label=f"dna_{idx:02d}_{p.stem}",
                notes="World DNA positive canon anchor",
                backend=taste_backend,
            )
        seeded_info = {
            "manifold_path": str(mpath),
            "anchors_added": len(resolved_paths),
            "backend": last_taste.get("backend"),
            "counts": last_taste.get("counts"),
        }

    dna_doc: dict[str, Any] = {
        "ok": True,
        "command": "dna-extract",
        "version": "7.1.0",
        "name": name or (art_direction_analysis.get("world_premise") or "Atelier World DNA"),
        "backend": backend,
        "provider": used_provider,
        "model": used_model,
        "usage": usage_out,
        "created_at": datetime.now(UTC).isoformat(),
        "anchor_count": len(resolved_paths),
        "anchor_images": [str(p) for p in resolved_paths],
        "dominant_hex_chord": dominant_chord,
        "palette_chord": palette_chord,
        "palette_discipline": {
            "max_hue_clusters": max_hues,
            "min_fg_delta_e": min_fg_de,
            "median_calm_ground": median_calm,
            "median_bg_grain_std": median_grain,
            "polarity_split": {"light": light_cnt, "dark": dark_cnt},
        },
        "lighting_profile": lighting_profile,
        "prompt_directives": {
            "palette_hex_lock": ", ".join(dominant_chord),
            "lighting_directive": lighting_directive,
            "grain_directive": grain_directive,
            "camera_optics": camera_optics,
            "anti_slop_block": anti_slop_block,
        },
        "art_direction_analysis": art_direction_analysis,
        "per_image_measurements": per_image,
        "seeded_manifold": seeded_info,
    }

    out_p = Path(out_json)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(dna_doc, indent=2) + "\n", encoding="utf-8")
    dna_doc["out_json"] = str(out_p)
    return dna_doc


# ---------------------------------------------------------------------------
# 2. shoot — Multi-Reference & Multi-Turn Nano Banana 3 Studio
# ---------------------------------------------------------------------------


_ROLE_GUIDES = {
    "base": "edit this frame in place, retaining the crop and all unchanged details",
    "subject": "preserve this subject's identity, proportions and distinguishing marks",
    "material": "use only the finish, grain scale, edge wear and how the surface catches light",
    "lighting": "follow only the direction of light, shadow softness, falloff and color cast",
    "form": "carry over the silhouette, relative dimensions and joins",
    "composition": "match crop, viewpoint, subject scale and placement of negative space",
    "medium": "follow the way this image makes marks, edges and transitions",
    "palette": "use the distribution of dominant colors and accents",
    "dna_canon": "use recurring color and surface relationships across this series",
    "reference": "use only the details relevant to the brief",
}


def _shoot_prompt(
    brief: str,
    refs: list[tuple[str, Path]],
    dna: dict[str, Any] | None,
    colors: list[str],
    *,
    explicit_palette: bool,
    ratio: str,
    transparent: bool,
    masked: bool,
    continuing: bool,
) -> str:
    """Keep the actual request first. Resolve conflicts before sending the numbered image list."""
    roles = {role for role, _ in refs}
    base = next((i for i, (role, _) in enumerate(refs, 1) if role == "base"), None)
    lines = [brief]
    if masked:
        lines.append(
            f"Edit Image 1 in place. Image {len(refs) + 1} is the mask. Change only white areas. "
            "Preserve black areas, framing and registration."
        )
    elif base or continuing:
        source = f"Image {base}" if base else "the previous frame"
        lines.append(
            f"Continue from {source}. Unless this request changes them, keep subject identity, "
            "camera position, crop, light direction and material finishes fixed."
        )
    else:
        lines.append(
            f"Compose for {ratio}. Use placement, focus or light to draw the eye to the defining detail. "
            "Keep any requested copy area clear. Include only requested lettering."
        )
    if transparent:
        lines.append("Keep the background transparent. Preserve openings and fine edges in the silhouette.")

    if refs:
        lines.append("Use each image for its named role only. The brief takes precedence.")
        for i, (role, path) in enumerate(refs, 1):
            guide = _ROLE_GUIDES.get(role, f"take only the requested {role} cue")
            if role == "composition" and (edge := _quiet_edge(path)):
                guide += f". Keep its {edge} third relatively quiet"
            if role == "palette" and explicit_palette:
                guide = "match the balance of colors using the supplied palette"
            lines.append(f"Image {i} [role={role}] — {guide}.")

    if colors and explicit_palette:
        lines.append(f"Use these exact color targets for the indicated surfaces and accents — {', '.join(colors)}.")
    elif colors and "palette" not in roles:
        weights = {item["hex"]: item["weight"] for item in (dna or {}).get("palette_chord", [])}
        coverage = [f"{color} (about {weights[color]:.0%})" if color in weights else color for color in colors]
        lines.append(f"Match the balance of the reference colors — {', '.join(coverage)}.")

    if dna:
        analysis = dna.get("art_direction_analysis") or {}
        directives = dna.get("prompt_directives") or {}
        # Older local DNA inferred daylight and f-stops from luminance.
        # Their original reference pixels and measured palette are still useful.
        measured = analysis.get("source") == "deterministic-pixel-audit"
        if not measured:
            for label, cue, overridden in (
                ("Light", "lighting_directive", {"lighting"}),
                ("Surface", "grain_directive", {"material", "medium"}),
                ("Viewpoint and focus", "camera_optics", {"composition", "camera"}),
            ):
                if directives.get(cue) and not roles.intersection(overridden):
                    lines.append(f"{label} — {directives[cue]}")
        for label, key, overridden in (
            ("Framing", "compositional_operators", {"composition"}),
            ("Material relationships", "material_pairings", {"material", "medium"}),
            ("Across the series", "world_invariants", set()),
            ("Avoid", "negative_anti_slop", set()),
        ):
            if roles.intersection(overridden) or (measured and key != "compositional_operators"):
                continue
            values = analysis.get(key) or []
            if values:
                lines.append(f"{label} — " + ". ".join(str(item).strip().rstrip(".") for item in values[:3]) + ".")
    return "\n".join(lines)


def _parse_ref_spec(item: str | tuple[str, str | Path]) -> tuple[str, Path]:
    if isinstance(item, tuple):
        role, p_raw = item
        role_clean = (role or "reference").strip().lower() or "reference"
        return role_clean, Path(p_raw)
    raw = str(item).strip()
    role, sep, rhs = raw.partition(":")
    if sep and role and "/" not in role and "\\" not in role and len(role) > 1:
        return role.strip().lower(), Path(rhs.strip())
    return "reference", Path(raw)


def _aspect_dims(aspect_ratio: str, long_edge: int = 640) -> tuple[int, int]:
    ratio_val = dstack_darkroom._NB3_SUPPORTED_RATIOS[aspect_ratio]
    if ratio_val >= 1.0:
        w = long_edge
        h = max(64, round(long_edge / ratio_val))
    else:
        h = long_edge
        w = max(64, round(long_edge * ratio_val))
    return w, h


def _synthesize_local_shoot_plate(
    prompt: str,
    out_path: Path,
    *,
    aspect_ratio: str,
    palette_hexes: Sequence[str],
    background: str,
    fmt: str,
) -> dict[str, Any]:
    """Deterministic offline studio plate respecting palette, ΔE >= 45, calm ground, and transparency."""
    w, h = _aspect_dims(aspect_ratio, long_edge=512)
    colors = [_parse_hex_rgb(hx) for hx in palette_hexes if hx] if palette_hexes else []
    ground_rgb = colors[0] if len(colors) >= 1 else (132, 156, 182)
    fg_rgb = colors[1] if len(colors) >= 2 else (26, 36, 62)
    accent_rgb = colors[2] if len(colors) >= 3 else (202, 74, 42)
    # Guarantee strong figure-ground contrast on local synthetic proof
    if sum(abs(a - b) for a, b in zip(ground_rgb, fg_rgb)) < 140:
        fg_rgb = (24, 28, 38) if sum(ground_rgb) > 360 else (238, 234, 224)

    rng = random.Random(int.from_bytes(hashlib.sha256(f"{prompt}:{aspect_ratio}".encode()).digest()[:8], "big"))

    if background == "transparent":
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(im)
        cx, cy = w // 2, h // 2
        rw, rh = int(w * 0.28), int(h * 0.24)
        draw.rounded_rectangle((cx - rw, cy - rh, cx + rw, cy + rh), radius=max(10, rw // 6), fill=(*fg_rgb, 255))
        draw.ellipse((cx - rw // 3, cy - rh // 3, cx + rw // 3, cy + rh // 3), fill=(*accent_rgb, 255))
        im.save(out_path, format=fmt)
        return {
            "provider": "local-deterministic",
            "model": "pillow-atelier-v7.1",
            "has_alpha": True,
            "usage": {},
        }

    im = Image.new("RGB", (w, h), ground_rgb)
    px = im.load()
    for y in range(h):
        for x in range(0, w, 2):
            j = rng.randint(-6, 6)
            col = tuple(max(0, min(255, ground_rgb[c] + j)) for c in range(3))
            px[x, y] = col
            if x + 1 < w:
                px[x + 1, y] = col

    draw = ImageDraw.Draw(im)
    # Plinth + hard cast shadow + sculpted object silhouette
    plinth_y = int(h * 0.72)
    plinth_col = tuple(min(255, max(0, int(ground_rgb[c] * 0.78 + 38))) for c in range(3))
    shadow_col = tuple(max(0, int(ground_rgb[c] * 0.42)) for c in range(3))
    draw.rectangle((0, plinth_y, w, h), fill=plinth_col)
    cx, cy = w // 2, int(h * 0.50)
    rw, rh = int(w * 0.22), int(h * 0.22)
    draw.polygon([(cx - rw, plinth_y), (cx + rw + w // 10, plinth_y), (cx + rw + w // 6, plinth_y + h // 16), (cx - rw // 2, plinth_y + h // 16)], fill=shadow_col)
    draw.rounded_rectangle((cx - rw, cy - rh, cx + rw, plinth_y), radius=max(8, rw // 6), fill=fg_rgb)
    draw.ellipse((cx - rw // 3, cy - rh // 4, cx + rw // 3, cy + rh // 4), fill=accent_rgb)
    im = im.filter(ImageFilter.GaussianBlur(0.4))
    save_kw: dict[str, Any] = {"quality": 90} if fmt == "JPEG" else {}
    im.save(out_path, format=fmt, **save_kw)
    return {
        "provider": "local-deterministic",
        "model": "pillow-atelier-v7.1",
        "has_alpha": False,
        "usage": {},
    }


def shoot_plate(
    prompt: str,
    out_path: str | Path,
    *,
    refs: Sequence[str | tuple[str, str | Path]] | None = None,
    dna_path: str | Path | None = None,
    palette: str | Sequence[str] | None = None,
    aspect_ratio: str = "3:4",
    image_size: str = "2K",
    thinking_level: str = "high",
    background: str = "auto",
    mask_path: str | Path | None = None,
    session_path: str | Path | None = None,
    preset: str = "atelier-world",
    manifold_path: str | Path | None = None,
    include_dna_refs: bool = True,
    backend: str = "local",
    model: str = "gemini-nano-banana-3",
) -> dict[str, Any]:
    """Generate a single or series-consistent plate via Nano Banana 3 (or local) and gate with pixel-audit + jury."""
    import dstack_cli
    import dstack_media

    clean_prompt = (prompt or "").strip()
    if not clean_prompt:
        raise ValueError("shoot prompt must be non-empty.")
    if aspect_ratio not in dstack_darkroom._NB3_SUPPORTED_RATIOS:
        raise ValueError(f"Unsupported aspect_ratio '{aspect_ratio}'; choose from {sorted(dstack_darkroom._NB3_SUPPORTED_RATIOS)}.")
    if image_size not in _VALID_SIZE:
        raise ValueError(f"Unsupported image_size '{image_size}'; choose from {_VALID_SIZE}.")
    if thinking_level not in _VALID_THINKING:
        raise ValueError(f"Unsupported thinking_level '{thinking_level}'; choose from {_VALID_THINKING}.")
    if background not in _VALID_BACKGROUND:
        raise ValueError(f"Unsupported background '{background}'; choose from {_VALID_BACKGROUND}.")
    if backend not in ("local", "gemini"):
        raise ValueError(f"Unsupported backend '{backend}'; choose 'local' or 'gemini'.")
    if preset not in dstack_cli.AUDIT_PRESETS:
        raise ValueError(f"Unknown preset '{preset}'; choose from {sorted(dstack_cli.AUDIT_PRESETS)}.")

    out_p = Path(out_path)
    ext = out_p.suffix.lower()
    fmt = "JPEG" if ext in (".jpg", ".jpeg") else ("WEBP" if ext == ".webp" else "PNG")
    if background == "transparent" and fmt == "JPEG":
        raise ValueError("background='transparent' requires a .png or .webp output path, not JPEG.")

    parsed_refs: list[tuple[str, Path]] = []
    seen_paths: set[Path] = set()
    for item in refs or ():
        role, rp = _parse_ref_spec(item)
        if not rp.is_file():
            raise FileNotFoundError(f"Reference image not found: {rp}")
        r_abs = rp.resolve()
        parsed_refs.append((role, rp))
        seen_paths.add(r_abs)

    dna_obj: dict[str, Any] | None = None
    if dna_path is not None:
        dp = Path(dna_path)
        if not dp.is_file():
            raise FileNotFoundError(f"World DNA JSON not found: {dp}")
        dna_obj = json.loads(dp.read_text(encoding="utf-8"))
        if include_dna_refs:
            for anchor in dna_obj.get("anchor_images", []):
                if len(parsed_refs) >= 14:
                    break
                ap = Path(anchor)
                if ap.is_file() and ap.resolve() not in seen_paths and len([r for r in parsed_refs if r[0] == "dna_canon"]) < 3:
                    parsed_refs.append(("dna_canon", ap))
                    seen_paths.add(ap.resolve())

    if len(parsed_refs) > 14:
        raise ValueError(f"Nano Banana 3 accepts at most 14 reference images, got {len(parsed_refs)}.")

    if mask_path is not None:
        mp = Path(mask_path)
        if not mp.is_file():
            raise FileNotFoundError(f"Mask PNG not found: {mp}")
        if not refs:
            raise ValueError("mask_path requires a base image passed as the first --ref.")
        parsed_refs[0] = ("base", parsed_refs[0][1])

    # Resolve palette hex lock
    palette_hexes: list[str] = []
    if palette is not None:
        if isinstance(palette, str):
            palette_hexes = [h.strip() for h in palette.split(",") if h.strip()]
        else:
            palette_hexes = [str(h).strip() for h in palette if str(h).strip()]
    elif dna_obj:
        palette_hexes = [str(h) for h in dna_obj.get("dominant_hex_chord", []) if h]

    # Load optional multi-turn series session
    session_data: dict[str, Any] = {"turns": []}
    prev_interaction_id: str | None = None
    if session_path is not None:
        sp = Path(session_path)
        if sp.is_file():
            session_data = json.loads(sp.read_text(encoding="utf-8"))
            cand_prev = session_data.get("last_interaction_id")
            if backend == "gemini" and cand_prev and not str(cand_prev).startswith("local-"):
                prev_interaction_id = str(cand_prev)

    compiled_prompt = _shoot_prompt(
        clean_prompt, parsed_refs, dna_obj, palette_hexes,
        explicit_palette=palette is not None, ratio=aspect_ratio,
        transparent=background == "transparent", masked=mask_path is not None,
        continuing=bool(prev_interaction_id),
    )
    out_p.parent.mkdir(parents=True, exist_ok=True)
    if backend == "local":
        gen_meta = _synthesize_local_shoot_plate(
            compiled_prompt,
            out_p,
            aspect_ratio=aspect_ratio,
            palette_hexes=palette_hexes,
            background=background,
            fmt=fmt,
        )
        interaction_id = f"local-{hashlib.sha256(compiled_prompt.encode('utf-8')).hexdigest()[:12]}"
        usage_out: dict[str, Any] = {}
        used_provider = gen_meta["provider"]
        used_model = gen_meta["model"]
        has_alpha = gen_meta["has_alpha"]
    else:
        nb3_res = dstack_media.generate_nb3_image(
            compiled_prompt,
            out_p,
            aspect_ratio=aspect_ratio,
            ref_images=parsed_refs if parsed_refs else None,
            model=model,
            fmt=fmt,
            image_size=image_size,
            background=background,
            thinking_level=thinking_level,
            previous_interaction_id=prev_interaction_id,
            store=bool(session_path),
            mask_path=mask_path,
        )
        interaction_id = str(nb3_res.get("interaction_id") or "")
        usage_out = nb3_res.get("usage") or {}
        used_provider = str(nb3_res.get("provider") or "gemini-developer-api")
        used_model = str(nb3_res.get("model") or model)
        has_alpha = bool(nb3_res.get("has_alpha"))

    if session_path is not None:
        sp = Path(session_path)
        sp.parent.mkdir(parents=True, exist_ok=True)
        turns = list(session_data.get("turns") or [])
        turns.append({
            "turn": len(turns) + 1,
            "interaction_id": interaction_id,
            "previous_interaction_id": prev_interaction_id,
            "out_path": str(out_p),
            "backend": backend,
            "model": used_model,
            "prompt": clean_prompt,
            "compiled_prompt": compiled_prompt,
        })
        session_data["last_interaction_id"] = interaction_id
        session_data["turns"] = turns
        sp.write_text(json.dumps(session_data, indent=2) + "\n", encoding="utf-8")

    # Deterministic perceptual gating on produced pixels
    audit = dstack_cli.pixel_audit(out_p, preset=preset)
    taste_res = None
    if manifold_path is not None:
        mp_file = Path(manifold_path)
        if not mp_file.is_file():
            raise FileNotFoundError(f"Taste manifold not found: {mp_file}")
        m_backend = dstack_darkroom._load_manifold(mp_file).get("backend")
        taste_backend = "local" if (backend == "local" or m_backend == "local-perceptual-64d") else "auto"
        taste_res = dstack_darkroom.taste_score(mp_file, out_p, backend=taste_backend)
    jury_res = dstack_darkroom.calibrate_jury(
        out_p,
        preset=preset,
        taste_result=taste_res,
        backend="local",
    )

    gate_passed = bool(
        audit["tier0_pass"]
        and audit["tier1_pass"]
        and not (taste_res and taste_res["in_slop_basin"])
        and jury_res["route"] in ("SHIP_APPROVED", "HUMAN_TASTE_PINUP")
    )

    return {
        "ok": bool(audit["tier0_pass"]),
        "gate_passed": gate_passed,
        "command": "shoot",
        "backend": backend,
        "provider": used_provider,
        "model": used_model,
        "interaction_id": interaction_id,
        "previous_interaction_id": prev_interaction_id,
        "out_path": str(out_p),
        "bytes": out_p.stat().st_size,
        "sha256": hashlib.sha256(out_p.read_bytes()).hexdigest(),
        "aspect_ratio": aspect_ratio,
        "image_size": image_size,
        "background": background,
        "has_alpha": has_alpha,
        "refs_used": [{"role": r, "path": str(p)} for r, p in parsed_refs],
        "palette_lock": palette_hexes,
        "compiled_prompt": compiled_prompt,
        "usage": usage_out,
        "pixel_audit": {
            "preset": preset,
            "tier0_pass": audit["tier0_pass"],
            "tier1_pass": audit["tier1_pass"],
            "calm_ground_ratio": audit["calm_ground_ratio"],
            "accent_share": audit["accent_share"],
            "chromatic_hue_clusters": audit["chromatic_hue_clusters"],
            "figure_ground_delta_e": audit["figure_ground_delta_e"],
            "bg_grain_std": audit["bg_grain_std"],
            "violations": audit["violations"],
        },
        "taste": (
            {k: taste_res[k] for k in ("taste_pull", "tension_ridge", "in_slop_basin", "backend")}
            if taste_res
            else None
        ),
        "jury": {
            "route": jury_res["route"],
            "mean_confidence": jury_res["mean_confidence"],
            "backend": jury_res["backend"],
        },
    }


# ---------------------------------------------------------------------------
# 3. perceive — Promptable Visual Perception (Normals / Depth / Segmentation)
# ---------------------------------------------------------------------------


def _normalize_normal_rgb(rgb_img: Image.Image) -> tuple[Image.Image, float, float]:
    """Ensure RGB normal vectors are normalized unit normals with +Z hemisphere."""
    w, h = rgb_img.size
    px = dstack_darkroom._pil_pixels(rgb_img)
    out: list[tuple[int, int, int]] = []
    nz_sum = 0.0
    curv_sum = 0.0
    for r, g, b in px:
        nx = (r / 127.5) - 1.0
        ny = (g / 127.5) - 1.0
        nz = max(0.05, (b / 127.5) - 1.0)
        length = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
        nx /= length
        ny /= length
        nz /= length
        nz_sum += nz
        curv_sum += math.hypot(nx, ny)
        out.append((
            max(0, min(255, round((nx * 0.5 + 0.5) * 255.0))),
            max(0, min(255, round((ny * 0.5 + 0.5) * 255.0))),
            max(128, min(255, round((nz * 0.5 + 0.5) * 255.0))),
        ))
    norm = Image.new("RGB", (w, h))
    norm.putdata(out)
    n_tot = max(1, w * h)
    return norm, round(nz_sum / n_tot, 4), round(curv_sum / n_tot, 4)


def perceive_visual_map(
    image_path: str | Path,
    out_dir: str | Path,
    *,
    mode: str = "normals",
    target: str | None = None,
    role: str = "protected",
    regions_out: str | Path | None = None,
    transparent_surface: str = "first-surface",
    aspect_ratio: str | None = None,
    image_size: str = "2K",
    thinking_level: str = "high",
    prefix: str | None = None,
    backend: str = "local",
    model: str = "gemini-nano-banana-3",
) -> dict[str, Any]:
    """Predict dense pixel-aligned 3D normals, metric depth, or referring segmentation masks."""
    src = Path(image_path)
    if not src.is_file():
        raise FileNotFoundError(f"Input image not found: {src}")
    if mode not in ("normals", "depth", "segment"):
        raise ValueError(f"Unsupported perceive mode '{mode}'; choose 'normals', 'depth', or 'segment'.")
    if role not in ("protected", "editable", "shadow"):
        raise ValueError(f"Unsupported region role '{role}'; choose 'protected', 'editable', or 'shadow'.")
    if transparent_surface not in ("first-surface", "through-glass"):
        raise ValueError(f"Unsupported transparent_surface '{transparent_surface}'.")
    if image_size not in _VALID_SIZE:
        raise ValueError(f"Unsupported image_size '{image_size}'; choose from {_VALID_SIZE}.")
    if thinking_level not in _VALID_THINKING:
        raise ValueError(f"Unsupported thinking_level '{thinking_level}'; choose from {_VALID_THINKING}.")
    if backend not in ("local", "gemini"):
        raise ValueError(f"Unsupported backend '{backend}'; choose 'local' or 'gemini'.")
    if mode == "segment" and (not target or not target.strip()):
        raise ValueError("perceive --mode segment requires a non-empty --target description.")

    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    stem = prefix or src.stem

    with Image.open(src) as im:
        w, h = im.size
        src_rgb = im.convert("RGB")
    ratio = aspect_ratio or dstack_darkroom._infer_aspect_ratio(w, h)

    used_provider = "local-deterministic"
    used_model = "dstack-sobel-v7.1"
    usage_out: dict[str, Any] = {}
    latency_s = 0.0

    suffix_map = {"normals": "normal", "depth": "depth", "segment": "mask"}
    map_path = out_root / f"{stem}_{suffix_map[mode]}.png"

    if backend == "local":
        if mode in ("normals", "depth"):
            rel = dstack_darkroom.extract_relief_maps(src, out_root, prefix=stem, strength=2.6, backend="local")
            chosen = Path(rel["normal_path"] if mode == "normals" else rel["depth_path"])
            with Image.open(chosen) as map_im:
                if mode == "normals":
                    norm_im, mean_nz, curv_energy = _normalize_normal_rgb(map_im.convert("RGB"))
                    norm_im.save(map_path, format="PNG", optimize=True)
                    stats: dict[str, Any] = {"mean_nz": mean_nz, "curvature_energy": curv_energy}
                else:
                    d_im = map_im.convert("L")
                    d_im.save(map_path, format="PNG", optimize=True)
                    dpx = dstack_darkroom._pil_pixels(d_im)
                    stats = {
                        "min_depth": min(dpx) if dpx else 0,
                        "max_depth": max(dpx) if dpx else 0,
                        "mean_depth": round(sum(dpx) / max(1, len(dpx)), 2),
                    }
        else:
            # Deterministic local contrast segmentation from image border ground estimate
            px = dstack_darkroom._pil_pixels(src_rgb)
            border_cols = []
            for x in range(w):
                border_cols.append(px[x])
                border_cols.append(px[(h - 1) * w + x])
            for y in range(h):
                border_cols.append(px[y * w])
                border_cols.append(px[y * w + (w - 1)])
            bg_r = statistics.median(c[0] for c in border_cols)
            bg_g = statistics.median(c[1] for c in border_cols)
            bg_b = statistics.median(c[2] for c in border_cols)
            mask_vals = [
                255 if (abs(r - bg_r) + abs(g - bg_g) + abs(b - bg_b)) > 48 else 0
                for r, g, b in px
            ]
            mask_im = Image.new("L", (w, h))
            mask_im.putdata(mask_vals)
            mask_im.save(map_path, format="PNG", optimize=True)
            stats = _finalize_segment_stats(mask_im, w, h, target.strip(), role, regions_out)
    else:
        api_key = dstack_darkroom._resolve_gemini_api_key()
        if not api_key:
            raise ValueError("perceive --backend gemini requires GEMINI_API_KEY, GOOGLE_API_KEY, or GEMINI_ACCESS_TOKEN.")
        raw, mime = dstack_darkroom._image_bytes_and_mime(src)
        b64 = base64.b64encode(raw).decode("ascii")

        if mode == "normals":
            prompt_text = (
                "Predict a dense pixel-aligned 3D surface normal map for this exact image. "
                "Keep 100% of the camera angle, framing, and object geometry identical with ZERO cropping or re-centering. "
                "Encode camera-space normal (X, Y, Z) deterministically into RGB: "
                "R = round((X*0.5 + 0.5)*255), G = round((Y*0.5 + 0.5)*255), B = round((Z*0.5 + 0.5)*255), "
                "so flat surfaces facing the camera are RGB(128,128,255). Output ONLY the clean lossless RGB normal map."
            )
        elif mode == "depth":
            glass_rule = (
                "For transparent surfaces like glass, treat the glass as opaque and predict the depth of the glass surface itself, ignoring what is behind it."
                if transparent_surface == "first-surface"
                else "For transparent surfaces like glass, ignore them and predict the depth of the scene behind them."
            )
            prompt_text = (
                "Predict a dense pixel-aligned monocular metric depth map for this exact image. "
                "Keep 100% of the camera framing and geometry identical with ZERO cropping or re-centering. "
                "Encode distance monotonically in grayscale RGB where nearest foreground surfaces are pure white RGB(255,255,255) "
                "and farthest sky/background is pure black RGB(0,0,0). "
                f"{glass_rule} Output ONLY the clean depth map."
            )
        else:
            prompt_text = (
                f"Predict a pixel-aligned binary referring segmentation mask for ONLY: {target.strip()}. "
                "Keep 100% of the camera framing and geometry identical with ZERO cropping or re-centering. "
                "Render every pixel belonging to the target strictly as solid pure white RGB(255,255,255), "
                "and all other foreground/background pixels strictly as solid pure black RGB(0,0,0). "
                "Output ONLY the clean binary mask with zero text or outlines."
            )

        payload = {
            "model": model,
            "input": [
                {"type": "text", "text": prompt_text},
                {"type": "image", "mime_type": mime, "data": b64},
            ],
            "response_format": {
                "type": "image",
                "mime_type": "image/png",
                "aspect_ratio": ratio,
                "image_size": image_size,
            },
            "generation_config": {"thinking_level": thinking_level},
            "store": False,
        }
        data, latency_s = dstack_darkroom._nb3_interactions_post(payload, api_key=api_key, timeout=260)
        media = [m for m in dstack_darkroom._extract_interaction_media(data) if "svg" not in m["mime_type"].lower()]
        if not media:
            raise ValueError(f"Nano Banana 3 perceive ({mode}) returned 0 images (status={data.get('status')}).")

        used_provider = "gemini-developer-api"
        used_model = model
        usage_out = data.get("usage") or {}

        with Image.open(io.BytesIO(media[0]["raw"])) as raw_out:
            if mode == "normals":
                resized = raw_out.convert("RGB").resize((w, h), Image.Resampling.LANCZOS)
                norm_im, mean_nz, curv_energy = _normalize_normal_rgb(resized)
                norm_im.save(map_path, format="PNG", optimize=True)
                stats = {"mean_nz": mean_nz, "curvature_energy": curv_energy}
            elif mode == "depth":
                d_im = raw_out.convert("L").resize((w, h), Image.Resampling.LANCZOS)
                d_im.save(map_path, format="PNG", optimize=True)
                dpx = dstack_darkroom._pil_pixels(d_im)
                stats = {
                    "min_depth": min(dpx) if dpx else 0,
                    "max_depth": max(dpx) if dpx else 0,
                    "mean_depth": round(sum(dpx) / max(1, len(dpx)), 2),
                }
            else:
                gray = raw_out.convert("L").resize((w, h), Image.Resampling.BILINEAR)
                mask_im = gray.point(lambda v: 255 if v > 127 else 0)
                mask_im.save(map_path, format="PNG", optimize=True)
                stats = _finalize_segment_stats(mask_im, w, h, target.strip(), role, regions_out)

    ok = bool(map_path.is_file())
    if mode == "segment" and stats.get("bbox") is None:
        ok = False

    return {
        "ok": ok,
        "command": "perceive",
        "mode": mode,
        "backend": used_model if backend == "gemini" else "local",
        "provider": used_provider,
        "model": used_model,
        "latency_s": latency_s,
        "source": str(src),
        "size": [w, h],
        "map_path": str(map_path),
        "bytes": map_path.stat().st_size,
        "sha256": hashlib.sha256(map_path.read_bytes()).hexdigest(),
        "usage": usage_out,
        **stats,
    }


def _finalize_segment_stats(
    mask_im: Image.Image,
    w: int,
    h: int,
    target_name: str,
    role: str,
    regions_out: str | Path | None,
) -> dict[str, Any]:
    raw_bbox = mask_im.getbbox()
    bbox = [int(v) for v in raw_bbox] if raw_bbox else None
    white_px = sum(1 for v in dstack_darkroom._pil_pixels(mask_im) if v > 127)
    coverage_pct = round(100.0 * white_px / max(1, w * h), 2)
    region_written = False
    regions_file: str | None = None

    if regions_out is not None and bbox is not None:
        rp = Path(regions_out)
        if rp.is_file():
            regions_data = dstack_darkroom._read_revision_regions(rp, (w, h))
        else:
            regions_data = {}
        entries = [item for item in regions_data.get(role, []) if item.get("name") != target_name]
        entries.append({"name": target_name, "box": bbox})
        regions_data[role] = entries
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text(json.dumps(regions_data, indent=2) + "\n", encoding="utf-8")
        dstack_darkroom._read_revision_regions(rp, (w, h))
        region_written = True
        regions_file = str(rp)

    return {
        "target": target_name,
        "role": role,
        "bbox": bbox,
        "coverage_pct": coverage_pct,
        "region_written": region_written,
        "regions_path": regions_file,
    }
