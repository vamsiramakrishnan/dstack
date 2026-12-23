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
import os
import random
import re
import statistics
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import dstack_darkroom
from PIL import Image, ImageDraw, ImageFilter, ImageStat

from dstack_commands import __version__

_VALID_SIZE = ("1K", "2K", "4K", "8K")
_VALID_THINKING = ("minimal", "medium", "high")
_VALID_BACKGROUND = ("auto", "transparent", "opaque")
_VALID_SREF_MODE = ("text", "hybrid")

_RAW_DISCIPLINE_BLOCK = (
    "[RAW MODE :: --raw]\n"
    "Candid, unretouched photographic realism: honest skin texture, natural lens falloff, real shadow depth, "
    "unvarnished fabric and surface grain. No commercial studio polish or artificial HDR."
)

_OPTICAL_PRESETS: dict[str, dict[str, str]] = {
    "leica-500t-noir": {
        "camera": "Leica M6 TTL 35mm rangefinder",
        "lens": "Leica Summilux-M 50mm f/1.4 ASPH shot wide open at f/1.4 (1/60s, razor-thin focus plane, organic spherical edge falloff)",
        "film_stock": "Kodak Vision3 500T (5219) pushed +1 stop to EI 1000, ECN-2 chemical development",
        "post": "Wet-gate optical print on Kodak 2383 curve; lifted matte shadow floor (+4% toe), cool slate-cyan shadows with preserved natural warm skin midtones, delicate red-amber halation on highlights >90 IRE, fine silver-halide grain, zero digital sharpening.",
    },
    "hasselblad-portra-daylight": {
        "camera": "Hasselblad 500C/M 6x6 medium-format film camera",
        "lens": "Carl Zeiss Planar 80mm f/2.8 T* at f/2.8 (medium-format micro-contrast, creamy background compression, zero distortion)",
        "film_stock": "Kodak Portra 400 rated at EI 200 (+1 stop overexposed for luminous pastel highlight rolloff)",
        "post": "Optical darkroom C-print on Fujiflex matte rag; gentle highlight shoulder rolloff, subtle warm ochre midtone separation, hand-dodged eyes and hands, burned frame corners (-0.4 EV vignette), organic fine grain.",
    },
    "arri-cooke-anamorphic": {
        "camera": "ARRI Alexa 35 digital cinema camera (LogC4 4.6K Open Gate)",
        "lens": "Cooke Anamorphic/i 65mm T2.3 2x squeeze (oval bokeh, gentle barrel breathing, warm Cooke Look skin rendering)",
        "film_stock": "35mm Kodak 2383 Print Film Emulation with subtle 15% bleach-bypass density",
        "post": "DI film-print grade: compressed specular rolloff, subtle warm amber highlight bloom and cool umber shadow toe, 1/8 Black Pro-Mist optical halation, 35mm scanned grain overlay, unsharpened optical micro-contrast.",
    },
    "pentax67-velvia-dusk": {
        "camera": "Pentax 67II 6x7 medium-format SLR",
        "lens": "SMC Pentax 67 105mm f/2.4 wide open at f/2.4 (signature medium-format 3D subject pop and creamy cat-eye falloff)",
        "film_stock": "Fujifilm Velvia 50 / Provia 100F cross-balanced twilight slide film",
        "post": "Drum-scanned transparency grade: deep velvety shadow D-max, rich restrained Prussian blue and burnt-umber chromatic density, subtle split-toning without neon clipping, crisp optical acutance.",
    },
    "deadpan-surreal-35mm": {
        "camera": "Arriflex 535B 35mm motion picture camera",
        "lens": "Panavision Primo 40mm T1.9 (wide-cinematic stage, deep silhouetted foreground framing, honest optical falloff)",
        "film_stock": "Kodak Vision3 500T (5219) pushed +1 stop in ECN-2",
        "post": "Photochemical Kodak 2383 theatrical print: single motivated elemental light source, deep velvety shadow floor, organic highlight halation, fine pushed 35mm silver-halide grain, zero fantasy CGI gloss.",
    },
}


def compile_camera_post_block(
    *,
    camera: str | None = None,
    lens: str | None = None,
    film_stock: str | None = None,
    post_process: Sequence[str] | str | None = None,
    optical_preset: str | None = None,
) -> tuple[str | None, dict[str, Any] | None]:
    """Compile an explicit [OPTICAL RIG & DARKROOM POST-PROCESSING] block from preset + overrides."""
    base: dict[str, str] = {}
    if optical_preset:
        key = optical_preset.strip().lower()
        if key not in _OPTICAL_PRESETS:
            raise ValueError(f"Unknown optical_preset '{optical_preset}'; choose from {sorted(_OPTICAL_PRESETS)}.")
        base = dict(_OPTICAL_PRESETS[key])

    cam_val = (camera or base.get("camera") or "").strip()
    lens_val = (lens or base.get("lens") or "").strip()
    stock_val = (film_stock or base.get("film_stock") or "").strip()

    post_items: list[str] = []
    if base.get("post"):
        post_items.append(base["post"].strip())
    if isinstance(post_process, str):
        if post_process.strip():
            post_items.append(post_process.strip())
    elif post_process:
        for item in post_process:
            s = str(item).strip()
            if s:
                post_items.append(s)

    if not any((cam_val, lens_val, stock_val, post_items)):
        return None, None

    lines = ["[OPTICAL RIG & DARKROOM POST-PROCESSING]"]
    if cam_val:
        lines.append(f"CAMERA BODY: {cam_val}")
    if lens_val:
        lines.append(f"LENS & APERTURE: {lens_val}")
    if stock_val:
        lines.append(f"FILM STOCK / SENSOR: {stock_val}")
    if post_items:
        lines.append("POST-PROCESSING & GRADE: " + " ".join(p.rstrip(".") + "." for p in post_items))

    meta = {
        "optical_preset": optical_preset.strip().lower() if optical_preset else None,
        "camera": cam_val or None,
        "lens": lens_val or None,
        "film_stock": stock_val or None,
        "post_process": post_items,
    }
    return "\n".join(lines), meta


def _resolve_sref_dir(sref_dir: str | Path | None = None) -> Path:
    if sref_dir is not None:
        return Path(sref_dir).expanduser()
    env_dir = os.environ.get("DSTACK_SREF_DIR", "").strip()
    if env_dir:
        return Path(env_dir).expanduser()
    return Path.home() / ".dstack" / "srefs"


def _slugify_sref(handle: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9._-]+", "-", (handle or "").strip().lower()).strip("-")
    if not slug:
        raise ValueError("SREF handle must contain at least one letter or digit.")
    return slug


def parse_sref_spec(spec: str) -> tuple[str, float]:
    """Parse 'handle::weight' or bare 'handle' (default weight 1.0)."""
    raw = str(spec or "").strip()
    if not raw:
        raise ValueError("SREF spec must be non-empty.")
    if "::" in raw:
        handle, w_raw = raw.rsplit("::", 1)
        handle = handle.strip()
        try:
            weight = float(w_raw.strip())
        except ValueError as exc:
            raise ValueError(f"Invalid SREF weight in '{raw}'; expected positive number after '::'.") from exc
    else:
        handle, weight = raw, 1.0
    if not handle:
        raise ValueError(f"Missing SREF handle/path in '{raw}'.")
    if not math.isfinite(weight) or weight <= 0.0:
        raise ValueError(f"SREF weight must be > 0, got {weight} in '{raw}'.")
    return handle, weight


def load_sref_entry(handle_or_path: str | Path, *, sref_dir: str | Path | None = None) -> tuple[str, dict[str, Any]]:
    """Load a DNA/Text-SREF JSON either by direct path or by handle from the SREF library."""
    p = Path(handle_or_path).expanduser()
    if p.is_file():
        return p.stem, json.loads(p.read_text(encoding="utf-8"))
    slug = _slugify_sref(str(handle_or_path))
    lib_p = _resolve_sref_dir(sref_dir) / f"{slug}.json"
    if lib_p.is_file():
        return slug, json.loads(lib_p.read_text(encoding="utf-8"))
    raise FileNotFoundError(f"SREF '{handle_or_path}' not found as file or in {_resolve_sref_dir(sref_dir)}.")


def list_srefs(*, sref_dir: str | Path | None = None) -> dict[str, Any]:
    """List all saved Text-SREF handles in the local SREF library."""
    root = _resolve_sref_dir(sref_dir)
    entries: list[dict[str, Any]] = []
    if root.is_dir():
        for fp in sorted(root.glob("*.json")):
            try:
                doc = json.loads(fp.read_text(encoding="utf-8"))
            except Exception:
                continue
            entries.append({
                "handle": fp.stem,
                "name": doc.get("name") or fp.stem,
                "path": str(fp),
                "palette": doc.get("dominant_hex_chord") or [],
                "has_text_sref": bool(doc.get("text_sref")),
                "anchor_count": len(doc.get("anchor_images") or []),
            })
    return {"ok": True, "command": "dna-srefs", "sref_dir": str(root), "count": len(entries), "srefs": entries}


def build_text_sref(
    *,
    name: str,
    palette_chord: Sequence[dict[str, Any]],
    median_calm: float,
    median_grain: float,
    min_fg_de: float,
    lighting_directive: str,
    camera_optics: str,
    grain_directive: str,
    focus_motion: str,
    anti_slop_block: str,
    composition: Sequence[str],
) -> dict[str, str]:
    """Build a portable, subject-free 6-slot Text-SREF block from measured audit + optional vision cues."""
    chroma_parts = [item["hex"] for item in palette_chord[:4]]
    chroma_budget = (
        f"Restrained palette anchored on {', '.join(chroma_parts)} with generous quiet negative space and clear tonal separation."
        if chroma_parts
        else "Restrained palette with generous quiet negative space and clear tonal separation."
    )
    medium_optics = camera_optics.strip() or (
        "Editorial photographic/print discipline with crisp framing. " + " ".join(composition[:2])
    ).strip()
    surface_physics = grain_directive.strip() or f"Tactile surface micro-grain around bg_grain_std ~ {median_grain:.2f}."
    lighting_geo = lighting_directive.strip() or "Disciplined directional light with deliberate shadow separation."
    focus_slot = focus_motion.strip() or "Intentional focus hierarchy guiding the eye without synthetic blur."
    anti_slop = anti_slop_block.strip() or "Avoid glossy CGI sheen, stock teal-and-orange LUTs, HDR bloom, and text."

    rendered = "\n".join([
        f"[STYLE REFERENCE :: {name}]",
        f"MEDIUM & OPTICS: {medium_optics}",
        f"FOCUS & MOTION: {focus_slot}",
        f"LIGHTING GEOMETRY: {lighting_geo}",
        f"CHROMA & VALUE BUDGET: {chroma_budget}",
        f"SURFACE PHYSICS: {surface_physics}",
        f"ANTI-SLOP LOCKS: {anti_slop}",
    ])
    return {
        "medium_optics": medium_optics,
        "focus_motion": focus_slot,
        "lighting_geometry": lighting_geo,
        "chroma_budget": chroma_budget,
        "surface_physics": surface_physics,
        "anti_slop": anti_slop,
        "rendered": rendered,
    }


def compile_sref_chord(
    sref_specs: Sequence[str],
    *,
    sref_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Normalize weighted --sref specs and map them to orthogonal style slots (Spine / Surface / Optics / Anomaly)."""
    loaded: list[tuple[str, float, dict[str, Any]]] = []
    for spec in sref_specs:
        handle_raw, weight = parse_sref_spec(spec)
        handle, doc = load_sref_entry(handle_raw, sref_dir=sref_dir)
        loaded.append((handle, weight, doc))
    if not loaded:
        return {"chord_text": "", "normalized": [], "palette_hexes": [], "anchor_images": []}

    total_w = sum(w for _, w, _ in loaded)
    loaded.sort(key=lambda item: -item[1])

    normalized: list[dict[str, Any]] = []
    chord_lines: list[str] = []
    palette_hexes: list[str] = []
    anchor_images: list[tuple[str, Path]] = []

    slot_roles = [
        ("SPINE", "medium_optics", "chroma_budget"),
        ("SURFACE & SILHOUETTE", "surface_physics", "chroma_budget"),
        ("LIGHTING & OPTICS", "lighting_geometry", "focus_motion"),
        ("MICRO-ANOMALY", "anti_slop", "chroma_budget"),
    ]
    ratios_str = " : ".join(f"{w:g}" for _, w, _ in loaded)
    chord_lines.append(f"[WEIGHTED TEXT-SREF CHORD :: NORMALIZED {ratios_str}]")

    for rank, (handle, raw_w, doc) in enumerate(loaded):
        share = raw_w / total_w
        pct = round(share * 100)
        ts = doc.get("text_sref") or {}
        directives = doc.get("prompt_directives") or {}
        role_label, primary_k, secondary_k = slot_roles[min(rank, len(slot_roles) - 1)]

        if rank == 0:
            desc = " ".join(
                x for x in (
                    ts.get("medium_optics") or directives.get("camera_optics") or "",
                    ts.get("chroma_budget") or "",
                )
                if x
            ).strip()
        elif rank == 1:
            desc = " ".join(
                x for x in (
                    ts.get("surface_physics") or directives.get("grain_directive") or "",
                    ts.get("anti_slop") or directives.get("anti_slop_block") or "",
                )
                if x
            ).strip()
        elif rank == 2:
            desc = " ".join(
                x for x in (
                    ts.get("lighting_geometry") or directives.get("lighting_directive") or "",
                    ts.get("focus_motion") or "",
                )
                if x
            ).strip()
        else:
            acc_hex = (doc.get("dominant_hex_chord") or [""])[-1]
            desc = (
                f"Inject a subtle <= {max(3, pct)}% controlled accent/motif from '{handle}'"
                + (f" ({acc_hex})" if acc_hex else "")
                + " without overriding the primary spine."
            )

        if not desc:
            desc = f"Apply {pct}% stylistic influence from '{doc.get('name') or handle}'."

        chord_lines.append(f"- {pct}% {role_label} ({handle} :: {raw_w:g}): {desc}")
        normalized.append({
            "handle": handle,
            "raw_weight": raw_w,
            "share": round(share, 4),
            "role": role_label,
        })

        take_hex = 3 if rank == 0 else (2 if rank == 1 else 1)
        for hx in (doc.get("dominant_hex_chord") or [])[:take_hex]:
            if hx and hx not in palette_hexes and len(palette_hexes) < 6:
                palette_hexes.append(str(hx))

        if rank < 2:
            for anc in (doc.get("anchor_images") or [])[:1]:
                ap = Path(anc)
                if ap.is_file():
                    anchor_images.append(("medium" if rank == 0 else "material", ap))

    return {
        "chord_text": "\n".join(chord_lines),
        "normalized": normalized,
        "palette_hexes": palette_hexes,
        "anchor_images": anchor_images,
    }


def compile_personal_taste_block(
    *,
    manifold_path: str | Path | None = None,
    taste_md: str | Path | None = None,
) -> str:
    """Compile a concise, inspectable [--p :: PERSONAL TASTE PROFILE] from taste.md and/or T+/T- manifold."""
    cues: list[str] = []
    if taste_md is not None:
        tp = Path(taste_md)
        if tp.is_file():
            for line in tp.read_text(encoding="utf-8").splitlines():
                s = line.strip().lstrip("-* ").strip()
                if s and not s.startswith("#") and len(s) >= 12:
                    cues.append(s.rstrip(".") + ".")
                if len(cues) >= 4:
                    break
    if manifold_path is not None:
        mp = Path(manifold_path)
        if mp.is_file():
            mf = dstack_darkroom._load_manifold(mp)
            pos_n = len(mf.get("positive") or [])
            neg_n = len(mf.get("negative") or [])
            if pos_n or neg_n:
                cues.append(f"Align with personal Taste Manifold ({pos_n} T+ canon anchors, {neg_n} T- anti-slop bans).")
    if not cues:
        cues = [
            "Favor calm breathable negative space (>=50% ground), deliberate scale tension, tactile film/paper grain, "
            "lifted matte blacks, restrained chromatic budgets, and zero generic AI stock polish."
        ]
    return "[PERSONAL TASTE PROFILE :: --p]\n" + " ".join(cues)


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
    save_sref: str | None = None,
    sref_dir: str | Path | None = None,
    backend: str = "local",
    model: str = "gemini-4-hydrogen",
) -> dict[str, Any]:
    """Measure palette, grain and edge distribution, with optional reference analysis and portable 6-slot Text-SREF."""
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
    lighting_directive = grain_directive = camera_optics = focus_motion_directive = anti_slop_block = ""
    composition = []
    edge = per_image[0]["quiet_edge"]
    if edge and all(a["quiet_edge"] == edge for a in per_image):
        composition.append(f"Keep the {edge} third quieter than the opposite third.")
    art_direction_analysis: dict[str, Any] = {
        "source": "deterministic-pixel-audit",
        "world_premise": name or f"Reference set ({len(resolved_paths)} images)",
        "lighting_geometry": "",
        "camera_lens_and_dof": "",
        "focus_and_motion": "",
        "medium_and_surface": "",
        "material_pairings": [],
        "compositional_operators": composition,
        "world_invariants": [],
        "negative_anti_slop": [],
    }

    used_provider = "local-deterministic"
    used_model = "dstack-pixel-audit-v7.7"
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
                "focus_and_motion",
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
                "focus_and_motion": {"type": "string"},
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
                    "focus falloff, foreground occlusion blur, shutter freeze vs. motion drag, halation, "
                    "and the way highlights change across a material boundary. "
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
        focus_motion_directive = str(parsed_analysis.get("focus_and_motion") or focus_motion_directive)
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

    prompt_directives = {
        "palette_hex_lock": ", ".join(dominant_chord),
        "lighting_directive": lighting_directive,
        "grain_directive": grain_directive,
        "camera_optics": camera_optics,
        "focus_motion": focus_motion_directive,
        "anti_slop_block": anti_slop_block,
    }
    text_sref = build_text_sref(
        name=name or (art_direction_analysis.get("world_premise") or "Atelier World DNA"),
        palette_chord=palette_chord,
        median_calm=median_calm,
        median_grain=median_grain,
        min_fg_de=min_fg_de,
        lighting_directive=lighting_directive,
        camera_optics=camera_optics,
        grain_directive=grain_directive,
        focus_motion=focus_motion_directive,
        anti_slop_block=anti_slop_block,
        composition=composition,
    )

    dna_doc: dict[str, Any] = {
        "ok": True,
        "command": "dna-extract",
        "version": __version__,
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
        "prompt_directives": prompt_directives,
        "text_sref": text_sref,
        "art_direction_analysis": art_direction_analysis,
        "per_image_measurements": per_image,
        "seeded_manifold": seeded_info,
    }

    if save_sref:
        handle = _slugify_sref(save_sref)
        lib_dir = _resolve_sref_dir(sref_dir)
        lib_dir.mkdir(parents=True, exist_ok=True)
        sref_path = lib_dir / f"{handle}.json"
        dna_doc["sref_handle"] = handle
        dna_doc["sref_path"] = str(sref_path)
        sref_path.write_text(json.dumps(dna_doc, indent=2) + "\n", encoding="utf-8")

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
    sref_chord_text: str | None = None,
    raw: bool = False,
    taste_block: str | None = None,
    lock_notes: Sequence[str] | None = None,
    camera_post_block: str | None = None,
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
    elif not raw and not camera_post_block:
        lines.append(
            f"Compose for {ratio}. Use placement, focus or light to draw the eye to the defining detail. "
            "Keep any requested copy area clear. Include only requested lettering."
        )
    if transparent:
        lines.append("Keep the background transparent. Preserve openings and fine edges in the silhouette.")

    cleaned_locks = [str(item).strip().rstrip(".") for item in (lock_notes or ()) if str(item).strip()]
    if cleaned_locks:
        lines.append("Locked invariants (preserve exactly across edits) — " + "; ".join(cleaned_locks) + ".")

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
                ("Focus and motion", "focus_motion", {"composition", "camera"}),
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

    if camera_post_block:
        lines.append(camera_post_block)
    if sref_chord_text:
        lines.append(sref_chord_text)
    if raw:
        lines.append(_RAW_DISCIPLINE_BLOCK)
    if taste_block:
        lines.append(taste_block)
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


def _infer_aspect_ratio(image_path: Path) -> str:
    """Pick the closest NB3-supported aspect ratio for an existing image."""
    with Image.open(image_path) as im:
        w, h = im.size
    target = float(w) / max(1.0, float(h))
    return min(
        dstack_darkroom._NB3_SUPPORTED_RATIOS.keys(),
        key=lambda k: abs(dstack_darkroom._NB3_SUPPORTED_RATIOS[k] - target),
    )


def _summarize_pixel_diff(before_path: Path, after_path: Path) -> dict[str, Any]:
    """Compute a compact perceptual diff summary between two stages without raising on size mismatch."""
    import dstack_cli

    diff = dstack_cli.pixel_diff(before_path, after_path)
    if diff.get("size_mismatch"):
        return {
            "before": str(before_path),
            "after": str(after_path),
            "size_mismatch": True,
            "before_size": diff.get("before_size"),
            "after_size": diff.get("after_size"),
        }
    return {
        "before": str(before_path),
        "after": str(after_path),
        "size_mismatch": False,
        "mean_delta_e": diff.get("mean_delta_e"),
        "max_delta_e": diff.get("max_delta_e"),
        "changed_pct": diff.get("changed_pct"),
    }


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
    srefs: Sequence[str] | None = None,
    sref_mode: str = "text",
    sref_dir: str | Path | None = None,
    raw: bool = False,
    personalize: bool = False,
    taste_md: str | Path | None = None,
    from_turn: int | None = None,
    lock_notes: Sequence[str] | None = None,
    camera: str | None = None,
    lens: str | None = None,
    film_stock: str | None = None,
    post_process: Sequence[str] | str | None = None,
    optical_preset: str | None = None,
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
    if sref_mode not in _VALID_SREF_MODE:
        raise ValueError(f"Unsupported sref_mode '{sref_mode}'; choose from {_VALID_SREF_MODE}.")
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

    # Load optional multi-turn series session (with --from-turn branching support)
    session_data: dict[str, Any] = {"turns": []}
    prev_interaction_id: str | None = None
    parent_turn: int | None = None
    parent_image: Path | None = next((rp for role, rp in parsed_refs if role == "base"), None)

    if session_path is not None:
        sp = Path(session_path)
        if sp.is_file():
            session_data = json.loads(sp.read_text(encoding="utf-8"))
            turns_existing = list(session_data.get("turns") or [])
            target_turn: dict[str, Any] | None = None
            if from_turn is not None:
                target_turn = next((t for t in turns_existing if t.get("turn") == from_turn), None)
                if target_turn is None:
                    raise ValueError(f"Turn {from_turn} not found in session {sp}.")
                parent_turn = from_turn
                cand_prev = target_turn.get("interaction_id")
                t_out = target_turn.get("out_path")
                if t_out and Path(t_out).is_file():
                    t_img = Path(t_out)
                    if parent_image is None:
                        parent_image = t_img
                    if not any(r == "base" for r, _ in parsed_refs) and t_img.resolve() not in seen_paths and len(parsed_refs) < 14:
                        parsed_refs.insert(0, ("base", t_img))
                        seen_paths.add(t_img.resolve())
            else:
                if turns_existing:
                    target_turn = turns_existing[-1]
                    parent_turn = target_turn.get("turn")
                    t_out = target_turn.get("out_path")
                    if parent_image is None and t_out and Path(t_out).is_file():
                        parent_image = Path(t_out)
                cand_prev = session_data.get("last_interaction_id") or (target_turn.get("interaction_id") if target_turn else None)
            if backend == "gemini" and cand_prev and not str(cand_prev).startswith("local-"):
                prev_interaction_id = str(cand_prev)
        elif from_turn is not None:
            raise FileNotFoundError(f"Session file not found for --from-turn {from_turn}: {sp}")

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

    # Compile optional weighted multi-SREF chord
    sref_chord: dict[str, Any] | None = None
    if srefs:
        sref_chord = compile_sref_chord(srefs, sref_dir=sref_dir)
        if sref_mode == "hybrid":
            for role, ap in sref_chord.get("anchor_images", []):
                if len(parsed_refs) >= 14:
                    break
                if ap.is_file() and ap.resolve() not in seen_paths:
                    parsed_refs.append((role, ap))
                    seen_paths.add(ap.resolve())

    if len(parsed_refs) > 14:
        raise ValueError(f"Nano Banana 3 accepts at most 14 reference images, got {len(parsed_refs)}.")

    if mask_path is not None:
        mp = Path(mask_path)
        if not mp.is_file():
            raise FileNotFoundError(f"Mask PNG not found: {mp}")
        if not parsed_refs:
            raise ValueError("mask_path requires a base image passed as the first --ref or via --from-turn.")
        parsed_refs[0] = ("base", parsed_refs[0][1])
        parent_image = parsed_refs[0][1]

    # Resolve palette hex lock
    palette_hexes: list[str] = []
    if palette is not None:
        if isinstance(palette, str):
            palette_hexes = [h.strip() for h in palette.split(",") if h.strip()]
        else:
            palette_hexes = [str(h).strip() for h in palette if str(h).strip()]
    elif dna_obj:
        palette_hexes = [str(h) for h in dna_obj.get("dominant_hex_chord", []) if h]
    elif sref_chord and sref_chord.get("palette_hexes"):
        palette_hexes = [str(h) for h in sref_chord["palette_hexes"] if h]

    taste_block: str | None = None
    if personalize or taste_md is not None:
        taste_block = compile_personal_taste_block(manifold_path=manifold_path, taste_md=taste_md)

    camera_post_block, optical_rig_meta = compile_camera_post_block(
        camera=camera,
        lens=lens,
        film_stock=film_stock,
        post_process=post_process,
        optical_preset=optical_preset,
    )

    compiled_prompt = _shoot_prompt(
        clean_prompt,
        parsed_refs,
        dna_obj,
        palette_hexes,
        explicit_palette=palette is not None,
        ratio=aspect_ratio,
        transparent=background == "transparent",
        masked=mask_path is not None,
        continuing=bool(prev_interaction_id),
        sref_chord_text=sref_chord["chord_text"] if sref_chord else None,
        raw=raw,
        taste_block=taste_block,
        lock_notes=lock_notes,
        camera_post_block=camera_post_block,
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

    stage_diff: dict[str, Any] | None = None
    if parent_image is not None and parent_image.is_file():
        stage_diff = _summarize_pixel_diff(parent_image, out_p)

    turn_number: int | None = None
    if session_path is not None:
        sp = Path(session_path)
        sp.parent.mkdir(parents=True, exist_ok=True)
        turns = list(session_data.get("turns") or [])
        turn_number = (max((int(t.get("turn", 0)) for t in turns), default=0) + 1) if turns else 1
        turns.append({
            "turn": turn_number,
            "parent_turn": parent_turn,
            "interaction_id": interaction_id,
            "previous_interaction_id": prev_interaction_id,
            "out_path": str(out_p),
            "backend": backend,
            "model": used_model,
            "prompt": clean_prompt,
            "compiled_prompt": compiled_prompt,
            "srefs": list(srefs or ()),
            "raw": bool(raw),
            "personalize": bool(personalize or taste_md is not None),
            "stage_diff": stage_diff,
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
        and backend != "local"
    )

    return {
        "ok": bool(audit["tier0_pass"]),
        "gate_passed": gate_passed,
        "command": "shoot",
        "backend": backend,
        **(dstack_media.PLACEHOLDER if backend == "local" else {}),
        "provider": used_provider,
        "model": used_model,
        "turn": turn_number,
        "parent_turn": parent_turn,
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
        "sref_chord": (
            {
                "mode": sref_mode,
                "normalized": sref_chord["normalized"],
                "palette_hexes": sref_chord["palette_hexes"],
            }
            if sref_chord
            else None
        ),
        "raw": bool(raw),
        "personalize": bool(personalize or taste_md is not None),
        "optical_rig": optical_rig_meta,
        "stage_diff": stage_diff,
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
            "route": "PLACEHOLDER" if backend == "local" else jury_res["route"],
            "mean_confidence": jury_res["mean_confidence"],
            "backend": jury_res["backend"],
        },
    }


def _render_loop_sheet(frames: Sequence[dict[str, Any]], out_path: Path) -> str:
    """Render a horizontal progression strip (Stage 0 -> Stage 1 -> ...) with ΔE and route badges."""
    valid = [f for f in frames if f.get("path") and Path(f["path"]).is_file()]
    if not valid:
        return ""
    tile_h = 560
    header_h = 58
    gutter = 14
    pad = 16
    tiles: list[tuple[Image.Image, dict[str, Any]]] = []
    for entry in valid:
        with Image.open(entry["path"]) as im:
            rgb = im.convert("RGB")
            scale = tile_h / max(1, rgb.height)
            tw = max(120, round(rgb.width * scale))
            resized = rgb.resize((tw, tile_h), Image.Resampling.LANCZOS)
            tiles.append((resized, entry))

    total_w = pad * 2 + sum(im.width for im, _ in tiles) + gutter * max(0, len(tiles) - 1)
    total_h = pad * 2 + header_h + tile_h
    canvas = Image.new("RGB", (total_w, total_h), (18, 20, 24))
    draw = ImageDraw.Draw(canvas)

    x = pad
    for im, entry in tiles:
        tw = im.width
        rolled = bool(entry.get("rolled_back"))
        band_col = (72, 28, 28) if rolled else (30, 34, 42)
        draw.rectangle((x, pad, x + tw, pad + header_h - 4), fill=band_col)
        title = str(entry.get("label") or "Stage")
        subtitle = str(entry.get("subtitle") or "")
        draw.text((x + 10, pad + 8), title[:38], fill=(240, 242, 246))
        if subtitle:
            draw.text((x + 10, pad + 30), subtitle[:42], fill=(176, 184, 198))
        canvas.paste(im, (x, pad + header_h))
        x += tw + gutter

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="JPEG", quality=92)
    return str(out_path)


def refine_stage_loop(
    edits: Sequence[str],
    out_dir: str | Path,
    *,
    stage1_path: str | Path | None = None,
    session_path: str | Path | None = None,
    from_turn: int | None = None,
    lock_notes: Sequence[str] | None = None,
    mask_path: str | Path | None = None,
    srefs: Sequence[str] | None = None,
    sref_mode: str = "text",
    sref_dir: str | Path | None = None,
    raw: bool = False,
    personalize: bool = False,
    taste_md: str | Path | None = None,
    camera: str | None = None,
    lens: str | None = None,
    film_stock: str | None = None,
    post_process: Sequence[str] | str | None = None,
    optical_preset: str | None = None,
    palette: str | Sequence[str] | None = None,
    aspect_ratio: str | None = None,
    image_size: str = "2K",
    thinking_level: str = "high",
    preset: str = "atelier-world",
    manifold_path: str | Path | None = None,
    rollback_on_fail: bool = False,
    backend: str = "local",
    model: str = "gemini-nano-banana-3",
) -> dict[str, Any]:
    """Iteratively edit the output of Stage 1 in a stateful loop (Stage 0 -> Stage 1 -> Stage 2 ...)."""
    import dstack_media

    clean_edits = [str(e).strip() for e in (edits or ()) if str(e).strip()]
    if not clean_edits:
        raise ValueError("refine requires at least one non-empty --edit delta.")

    out_d = Path(out_dir)
    out_d.mkdir(parents=True, exist_ok=True)
    sess_p = Path(session_path) if session_path is not None else (out_d / "refine_session.json")

    session_data: dict[str, Any]
    stage1_img: Path
    active_head: Path
    active_turn: int

    if sess_p.is_file():
        session_data = json.loads(sess_p.read_text(encoding="utf-8"))
        turns = list(session_data.get("turns") or [])
        if not turns:
            raise ValueError(f"Existing session {sess_p} contains no turns.")
        if stage1_path is not None:
            stage1_img = Path(stage1_path).resolve()
        else:
            stage1_img = Path(turns[0]["out_path"]).resolve()
        if not stage1_img.is_file():
            raise FileNotFoundError(f"Stage 1 image not found: {stage1_img}")

        if from_turn is not None:
            target = next((t for t in turns if t.get("turn") == from_turn), None)
            if target is None:
                raise ValueError(f"Turn {from_turn} not found in session {sess_p}.")
        else:
            non_rb = [t for t in turns if not t.get("rolled_back")]
            target = non_rb[-1] if non_rb else turns[-1]
        active_turn = int(target["turn"])
        active_head = Path(target["out_path"]).resolve()
        if not active_head.is_file():
            raise FileNotFoundError(f"Active head image for turn {active_turn} not found: {active_head}")
    else:
        if stage1_path is None:
            raise ValueError("refine requires --stage1 <image> when starting a new session.")
        stage1_img = Path(stage1_path).resolve()
        if not stage1_img.is_file():
            raise FileNotFoundError(f"Stage 1 image not found: {stage1_img}")
        active_head = stage1_img
        active_turn = 0
        session_data = {
            "last_interaction_id": None,
            "stage1_path": str(stage1_img),
            "turns": [
                {
                    "turn": 0,
                    "parent_turn": None,
                    "interaction_id": None,
                    "previous_interaction_id": None,
                    "out_path": str(stage1_img),
                    "backend": "seed",
                    "model": "stage1-seed",
                    "prompt": "Stage 1 seed plate",
                    "compiled_prompt": "",
                    "rolled_back": False,
                }
            ],
        }
        sess_p.parent.mkdir(parents=True, exist_ok=True)
        sess_p.write_text(json.dumps(session_data, indent=2) + "\n", encoding="utf-8")

    resolved_ratio = aspect_ratio or _infer_aspect_ratio(active_head)
    ext = stage1_img.suffix.lower() if stage1_img.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp") else ".png"

    sheet_frames: list[dict[str, Any]] = [
        {
            "label": f"T{active_turn} · SEED" if active_turn == 0 else f"T{active_turn} · BASE",
            "subtitle": active_head.name,
            "path": str(active_head),
            "rolled_back": False,
        }
    ]
    stage_results: list[dict[str, Any]] = []
    rolled_back_count = 0

    for idx, delta in enumerate(clean_edits, start=1):
        sess_snapshot = json.loads(sess_p.read_text(encoding="utf-8"))
        next_turn_num = max((int(t.get("turn", 0)) for t in sess_snapshot.get("turns", [])), default=0) + 1
        step_out = out_d / f"stage_{next_turn_num:02d}{ext}"

        res = shoot_plate(
            delta,
            step_out,
            refs=[("base", active_head)],
            srefs=srefs,
            sref_mode=sref_mode,
            sref_dir=sref_dir,
            raw=raw,
            personalize=personalize,
            taste_md=taste_md,
            from_turn=active_turn,
            lock_notes=lock_notes,
            camera=camera,
            lens=lens,
            film_stock=film_stock,
            post_process=post_process,
            optical_preset=optical_preset,
            palette=palette,
            aspect_ratio=resolved_ratio,
            image_size=image_size,
            thinking_level=thinking_level,
            mask_path=mask_path,
            session_path=sess_p,
            preset=preset,
            manifold_path=manifold_path,
            backend=backend,
            model=model,
        )
        drift_stage1 = _summarize_pixel_diff(stage1_img, step_out)
        route = res["jury"]["route"]
        should_rollback = bool(rollback_on_fail and (not res["ok"] or route == "REJECT_REGENERATE"))

        if should_rollback:
            rolled_back_count += 1
            sess_now = json.loads(sess_p.read_text(encoding="utf-8"))
            for t in sess_now.get("turns", []):
                if t.get("turn") == res["turn"]:
                    t["rolled_back"] = True
                    t["drift_from_stage1"] = drift_stage1
            # Restore last_interaction_id to the active head's interaction_id
            active_entry = next((t for t in sess_now.get("turns", []) if t.get("turn") == active_turn), None)
            sess_now["last_interaction_id"] = active_entry.get("interaction_id") if active_entry else None
            sess_p.write_text(json.dumps(sess_now, indent=2) + "\n", encoding="utf-8")
        else:
            sess_now = json.loads(sess_p.read_text(encoding="utf-8"))
            for t in sess_now.get("turns", []):
                if t.get("turn") == res["turn"]:
                    t["rolled_back"] = False
                    t["drift_from_stage1"] = drift_stage1
            sess_p.write_text(json.dumps(sess_now, indent=2) + "\n", encoding="utf-8")
            active_head = step_out.resolve()
            active_turn = int(res["turn"])

        de_prev = (res.get("stage_diff") or {}).get("mean_delta_e")
        de_s1 = drift_stage1.get("mean_delta_e")
        sub_parts = []
        if de_prev is not None:
            sub_parts.append(f"dE-prev={de_prev}")
        if de_s1 is not None:
            sub_parts.append(f"dE-s1={de_s1}")
        sub_parts.append("ROLLBACK" if should_rollback else route.replace("_", " "))

        sheet_frames.append({
            "label": f"T{res['turn']} · EDIT {idx}",
            "subtitle": " | ".join(sub_parts),
            "path": str(step_out),
            "rolled_back": should_rollback,
        })
        stage_results.append({
            "step": idx,
            "turn": res["turn"],
            "parent_turn": res["parent_turn"],
            "edit": delta,
            "out_path": str(step_out),
            "ok": res["ok"],
            "gate_passed": res["gate_passed"],
            "rolled_back": should_rollback,
            "interaction_id": res["interaction_id"],
            "stage_diff": res["stage_diff"],
            "drift_from_stage1": drift_stage1,
            "pixel_audit": res["pixel_audit"],
            "jury": res["jury"],
        })

    loop_sheet_path = _render_loop_sheet(sheet_frames, out_d / "loop_sheet.jpg")
    return {
        "ok": all(s["ok"] or s["rolled_back"] for s in stage_results),
        "command": "refine",
        "backend": backend,
        **(dstack_media.PLACEHOLDER if backend == "local" else {}),
        "model": model,
        "out_dir": str(out_d),
        "session_path": str(sess_p),
        "stage1_path": str(stage1_img),
        "aspect_ratio": resolved_ratio,
        "active_turn": active_turn,
        "active_head": str(active_head),
        "loop_sheet": loop_sheet_path,
        "stages_run": len(stage_results),
        "rolled_back_count": rolled_back_count,
        "stages": stage_results,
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


# ---------------------------------------------------------------------------
# 4. film-finish — Deterministic Photochemical Darkroom Print Finish
# ---------------------------------------------------------------------------

_FILM_FINISH_PROFILES: dict[str, dict[str, Any]] = {
    "2383-noir": {
        "softness_px": 0.55,
        "softness_blend": 0.28,
        "halation_thresh": 202,
        "halation_radius": 14.0,
        "halation_tint": (1.0, 0.30, 0.08),
        "halation_strength": 0.38,
        "black_floor": 9,
        "white_ceil": 244,
        "contrast": 1.12,
        "shadow_tint": (-4, 1, 5),
        "highlight_tint": (5, 2, -4),
        "saturation": 0.96,
        "vignette": 0.34,
        "grain": 10.5,
        "monochrome": False,
    },
    "portra-cprint": {
        "softness_px": 0.45,
        "softness_blend": 0.22,
        "halation_thresh": 216,
        "halation_radius": 12.0,
        "halation_tint": (1.0, 0.72, 0.45),
        "halation_strength": 0.20,
        "black_floor": 11,
        "white_ceil": 246,
        "contrast": 1.06,
        "shadow_tint": (1, 1, -1),
        "highlight_tint": (4, 2, -3),
        "saturation": 0.95,
        "vignette": 0.24,
        "grain": 6.5,
        "monochrome": False,
    },
    "kodachrome-dye": {
        "softness_px": 0.50,
        "softness_blend": 0.25,
        "halation_thresh": 206,
        "halation_radius": 15.0,
        "halation_tint": (1.0, 0.28, 0.06),
        "halation_strength": 0.34,
        "black_floor": 6,
        "white_ceil": 242,
        "contrast": 1.16,
        "shadow_tint": (-2, -1, 3),
        "highlight_tint": (6, 2, -5),
        "saturation": 1.05,
        "vignette": 0.38,
        "grain": 9.5,
        "monochrome": False,
    },
    "trix-selenium": {
        "softness_px": 0.50,
        "softness_blend": 0.25,
        "halation_thresh": 212,
        "halation_radius": 14.0,
        "halation_tint": (0.95, 0.92, 0.88),
        "halation_strength": 0.22,
        "black_floor": 7,
        "white_ceil": 244,
        "contrast": 1.18,
        "shadow_tint": (2, -1, 3),
        "highlight_tint": (5, 3, -2),
        "saturation": 1.0,
        "vignette": 0.32,
        "grain": 12.5,
        "monochrome": True,
    },
}


def _film_s_curve_lut(
    black_floor: int,
    white_ceil: int,
    contrast: float,
    shadow_shift: int,
    highlight_shift: int,
) -> list[int]:
    """Build a 256-entry photochemical S-curve LUT with lifted toe and rolled shoulder."""
    lut: list[int] = []
    span = max(1.0, float(white_ceil - black_floor))
    for i in range(256):
        x = i / 255.0
        # Smooth logistic-like S-curve centered at 0.48
        centered = (x - 0.48) * contrast
        curved = 0.5 + 0.5 * math.tanh(centered * 2.15) / math.tanh(0.52 * contrast * 2.15)
        curved = max(0.0, min(1.0, curved))
        # Blend split tone: shadows near 0, highlights near 1
        shift = shadow_shift * ((1.0 - curved) ** 1.6) + highlight_shift * (curved ** 1.6)
        val = black_floor + curved * span + shift
        lut.append(max(0, min(255, round(val))))
    return lut


def _build_vignette_mask(w: int, h: int, strength: float) -> Image.Image:
    """Fast radial cosine-4th optical corner falloff mask rendered at 1/8 scale and smoothly upsampled."""
    mw, mh = max(32, w // 8), max(32, h // 8)
    mask = Image.new("L", (mw, mh), 255)
    px = mask.load()
    cx, cy = (mw - 1) * 0.5, (mh - 1) * 0.5
    max_r = math.hypot(cx, cy) or 1.0
    for y in range(mh):
        dy = (y - cy) / max_r
        for x in range(mw):
            dx = (x - cx) / max_r
            r = math.hypot(dx, dy)
            # Gentle clear center, optical falloff toward corners
            fall = max(0.0, (r - 0.35) / 0.65)
            att = 1.0 - strength * (fall ** 2.1)
            px[x, y] = max(0, min(255, round(255.0 * att)))
    return mask.resize((w, h), Image.Resampling.BILINEAR)


def _apply_organic_grain(im: Image.Image, strength: float, seed: int) -> Image.Image:
    """Apply luminance-weighted 35mm silver-halide grain (stronger in midtones/shadows, quiet in highlights)."""
    if strength <= 0.0:
        return im
    from PIL import ImageChops

    w, h = im.size
    # Generate a 256x256 organic micro-clumped grain tile and tile it across the frame
    tile_sz = 256
    rng = random.Random(seed)
    g_tile = Image.new("L", (tile_sz, tile_sz))
    g_px = [max(0, min(255, round(128.0 + rng.gauss(0.0, strength * 1.45)))) for _ in range(tile_sz * tile_sz)]
    g_tile.putdata(g_px)
    # Slight optical clump blur so grain reads as silver halide, not single-pixel CMOS noise
    g_tile = g_tile.filter(ImageFilter.GaussianBlur(0.55))

    grain_full = Image.new("L", (w, h))
    for ty in range(0, h, tile_sz):
        for tx in range(0, w, tile_sz):
            grain_full.paste(g_tile, (tx, ty))

    # Weight grain by midtone/shadow envelope so bright highlights stay creamy
    luma = im.convert("L")
    weight_lut = [
        max(25, min(255, round(255.0 * (0.85 * math.sin(math.pi * (i / 255.0)) + 0.30 * (1.0 - i / 255.0)))))
        for i in range(256)
    ]
    env = luma.point(weight_lut)
    # Modulate grain around neutral 128 using env
    neutral = Image.new("L", (w, h), 128)
    weighted_grain = Image.composite(grain_full, neutral, env).convert("RGB")
    return ImageChops.soft_light(im, weighted_grain)


def apply_film_finish(
    image_path: str | Path,
    out_path: str | Path,
    *,
    profile: str = "2383-noir",
    halation: float | None = None,
    grain: float | None = None,
    vignette: float | None = None,
    softness: float | None = None,
    seed: int = 42,
) -> dict[str, Any]:
    """Apply deterministic photochemical 35mm/medium-format print finishing (optical softness, halation, S-curve, vignette, halide grain)."""
    from PIL import ImageChops, ImageEnhance

    if profile not in _FILM_FINISH_PROFILES:
        raise ValueError(f"Unknown film-finish profile '{profile}'; choose from {sorted(_FILM_FINISH_PROFILES)}.")
    src = Path(image_path)
    if not src.is_file():
        raise FileNotFoundError(f"Source image not found: {src}")

    cfg = dict(_FILM_FINISH_PROFILES[profile])
    hal_str = float(cfg["halation_strength"] if halation is None else halation)
    grain_str = float(cfg["grain"] if grain is None else grain)
    vig_str = float(cfg["vignette"] if vignette is None else vignette)
    soft_blend = float(cfg["softness_blend"] if softness is None else softness)

    with Image.open(src) as raw:
        im = raw.convert("RGB")
        w, h = im.size

        if cfg["monochrome"]:
            im = im.convert("L").convert("RGB")

        # 1. Optical lens acutance softening (removes clinical digital oversharpening)
        if soft_blend > 0.0:
            blurred = im.filter(ImageFilter.GaussianBlur(float(cfg["softness_px"])))
            im = Image.blend(im, blurred, min(0.6, max(0.0, soft_blend)))

        # 2. True remjet-free highlight halation (warm red-amber scatter around highlights)
        if hal_str > 0.0:
            thresh = int(cfg["halation_thresh"])
            hi_lut = [max(0, min(255, round(((i - thresh) / max(1, 255 - thresh)) * 255.0))) if i > thresh else 0 for i in range(256)]
            hi_mask = im.convert("L").point(hi_lut)
            hi_blur = hi_mask.filter(ImageFilter.GaussianBlur(float(cfg["halation_radius"])))
            tr, tg, tb = cfg["halation_tint"]
            hal_r = hi_blur.point([max(0, min(255, round(i * tr * hal_str))) for i in range(256)])
            hal_g = hi_blur.point([max(0, min(255, round(i * tg * hal_str))) for i in range(256)])
            hal_b = hi_blur.point([max(0, min(255, round(i * tb * hal_str))) for i in range(256)])
            hal_rgb = Image.merge("RGB", (hal_r, hal_g, hal_b))
            im = ImageChops.screen(im, hal_rgb)

        # 3. Photochemical S-curve + split-tone print curve
        sr, sg, sb = cfg["shadow_tint"]
        hr, hg, hb = cfg["highlight_tint"]
        r_lut = _film_s_curve_lut(cfg["black_floor"], cfg["white_ceil"], cfg["contrast"], sr, hr)
        g_lut = _film_s_curve_lut(cfg["black_floor"], cfg["white_ceil"], cfg["contrast"], sg, hg)
        b_lut = _film_s_curve_lut(cfg["black_floor"], cfg["white_ceil"], cfg["contrast"], sb, hb)
        r_ch, g_ch, b_ch = im.split()
        im = Image.merge("RGB", (r_ch.point(r_lut), g_ch.point(g_lut), b_ch.point(b_lut)))

        if not cfg["monochrome"] and abs(float(cfg["saturation"]) - 1.0) > 0.005:
            im = ImageEnhance.Color(im).enhance(float(cfg["saturation"]))

        # 4. Optical lens corner falloff
        if vig_str > 0.0:
            v_mask = _build_vignette_mask(w, h, vig_str)
            im = ImageChops.multiply(im, v_mask.convert("RGB"))

        # 5. Luminance-weighted 35mm silver-halide grain
        if grain_str > 0.0:
            im = _apply_organic_grain(im, grain_str, seed)

        out_p = Path(out_path)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        ext = out_p.suffix.lower()
        fmt = "JPEG" if ext in (".jpg", ".jpeg") else ("WEBP" if ext == ".webp" else "PNG")
        save_kw: dict[str, Any] = {"quality": 93} if fmt == "JPEG" else {}
        im.save(out_p, format=fmt, **save_kw)

    return {
        "ok": True,
        "command": "film-finish",
        "profile": profile,
        "in_path": str(src),
        "out_path": str(out_p),
        "size": [w, h],
        "params": {
            "halation": hal_str,
            "grain": grain_str,
            "vignette": vig_str,
            "softness": soft_blend,
        },
    }


# ---------------------------------------------------------------------------
# 5. finish-audit — Adversarial Optical Finish & Surreal-Integration Critic
# ---------------------------------------------------------------------------


def finish_audit(
    image_path: str | Path,
    *,
    brief: str = "",
    min_score: int = 4,
    backend: str = "local",
    model: str = "gemini-4-hydrogen",
) -> dict[str, Any]:
    """Audit a rendered plate for optical finish, lighting motivation, surreal/prop integration, and composition tension."""
    import dstack_cli

    src = Path(image_path).resolve()
    if not src.is_file():
        raise FileNotFoundError(f"Image not found for finish-audit: {src}")
    if backend not in ("local", "gemini"):
        raise ValueError(f"Unsupported backend '{backend}'; choose 'local' or 'gemini'.")

    audit = dstack_cli.pixel_audit(src, preset="atelier-world")

    if backend == "local":
        # Deterministic offline structural fallback
        calm = float(audit["calm_ground_ratio"])
        fg_de = float(audit["figure_ground_delta_e"])
        grain = float(audit["bg_grain_std"])
        scores = {
            "lighting_motivation": 4 if fg_de >= 42.0 else 3,
            "surreal_integration": 4,
            "optical_finish": 4 if 1.2 <= grain <= 18.0 else 3,
            "composition_tension": 4 if calm >= 0.45 else 3,
        }
        defects: list[str] = []
        if fg_de < 42.0:
            defects.append("Flat tonal separation (figure_ground_delta_e < 42); deepen shadow toe and isolate motivated key light.")
        if grain < 1.2:
            defects.append("Overly clean digital CMOS surface (bg_grain_std < 1.2); apply film-finish photochemical grain and halation.")
        if calm < 0.45:
            defects.append("Cluttered frame (calm_ground_ratio < 0.45); increase negative space or darken periphery.")
        route = "PASS" if all(v >= min_score for v in scores.values()) else "REFINE_PATCH"
        return {
            "ok": route == "PASS",
            "command": "finish-audit",
            "backend": "local",
            "model": "dstack-finish-audit-local",
            "image": str(src),
            "route": route,
            "needs_reshoot": False,
            "scores": scores,
            "defects": defects,
            "next_edit_patch": defects[0] if defects else "",
            "reshoot_prompt_fix": "",
            "usage": {},
        }

    api_key = dstack_darkroom._resolve_gemini_api_key()
    if not api_key:
        raise ValueError("finish-audit --backend gemini requires GEMINI_API_KEY, GOOGLE_API_KEY, or GEMINI_ACCESS_TOKEN.")

    schema = {
        "type": "object",
        "required": [
            "lighting_motivation",
            "surreal_integration",
            "optical_finish",
            "composition_tension",
            "needs_reshoot",
            "defects",
            "next_edit_patch",
            "reshoot_prompt_fix",
        ],
        "properties": {
            "lighting_motivation": {"type": "integer"},
            "surreal_integration": {"type": "integer"},
            "optical_finish": {"type": "integer"},
            "composition_tension": {"type": "integer"},
            "needs_reshoot": {"type": "boolean"},
            "defects": {"type": "array", "items": {"type": "string"}},
            "next_edit_patch": {"type": "string"},
            "reshoot_prompt_fix": {"type": "string"},
        },
    }
    b64, mime = _encode_resized_jpeg_b64(src, max_dim=1024)
    brief_ctx = f"Intended brief: {brief.strip()}\n" if brief.strip() else ""
    critic_prompt = (
        "You are a ruthless museum print curator and cinematographer auditing a single photograph for subtle AI slop.\n"
        f"{brief_ctx}"
        "Score 1 to 5 (5 = museum-grade 35mm print, 1 = obvious AI slop) on four strict axes:\n"
        "1. lighting_motivation: Does the motivated light source actually drive the exposure, or does flat sky/studio fill wash out the shadows?\n"
        "2. surreal_integration: Do impossible/surreal elements obey real optics, reflections, atmospheric scatter, and logical source geometry "
        "(e.g. a private raincloud must NOT accidentally pour out of a roof overhang like a broken gutter; fog/clouds must not look pasted on)?\n"
        "3. optical_finish: Does it look like an authentic photochemical film print (real shadow toe, lens softness, halation, organic grain) "
        "rather than clinical oversharpened digital CMOS or CGI?\n"
        "4. composition_tension: Is the framing deliberate and cinema-grade rather than polite centered stock?\n"
        "Set needs_reshoot=true ONLY if a structural geometry or prop-source flaw cannot be fixed by a tonal/local edit.\n"
        "List concrete pixel-visible defects (no vague adjectives). Provide one surgical next_edit_patch for in-place refinement, "
        "and if needs_reshoot=true, provide a concrete reshoot_prompt_fix explaining exactly what staging/geometry to change. Return JSON."
    )
    payload = {
        "model": model,
        "input": [
            {"type": "text", "text": critic_prompt},
            {"type": "image", "mime_type": mime, "data": b64},
        ],
        "response_format": {"type": "text", "mime_type": "application/json", "schema": schema},
        "store": False,
    }
    data, _ = dstack_darkroom._nb3_interactions_post(payload, api_key=api_key, timeout=120)
    raw_txt = _extract_interaction_text(data)
    if not raw_txt:
        raise ValueError(f"finish-audit returned empty response from {model}.")
    parsed = json.loads(raw_txt)
    scores = {
        "lighting_motivation": int(parsed.get("lighting_motivation", 0)),
        "surreal_integration": int(parsed.get("surreal_integration", 0)),
        "optical_finish": int(parsed.get("optical_finish", 0)),
        "composition_tension": int(parsed.get("composition_tension", 0)),
    }
    needs_reshoot = bool(parsed.get("needs_reshoot", False))
    if needs_reshoot:
        route = "RESHOOT_REQUIRED"
    elif all(v >= min_score for v in scores.values()):
        route = "PASS"
    else:
        route = "REFINE_PATCH"

    return {
        "ok": route == "PASS",
        "command": "finish-audit",
        "backend": "gemini",
        "model": model,
        "image": str(src),
        "route": route,
        "needs_reshoot": needs_reshoot,
        "scores": scores,
        "defects": [str(x).strip() for x in (parsed.get("defects") or []) if str(x).strip()],
        "next_edit_patch": str(parsed.get("next_edit_patch") or "").strip(),
        "reshoot_prompt_fix": str(parsed.get("reshoot_prompt_fix") or "").strip(),
        "usage": data.get("usage") or {},
    }


