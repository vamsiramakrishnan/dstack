#!/usr/bin/env python3
"""LanceDB-backed Multimodal Aesthetics Database & Agent Query CLI.

Stores orthogonal aesthetic atoms (blueprint, sref, optical_rig, palette, world) in an
Apache Arrow / Lance columnar table with:
- Strictly separated 768-d float32 vector columns (``text_vec`` and ``image_vec``) to
  eliminate cross-modal cosine baseline bias.
- Native LanceDB BM25 Full-Text Search index (``fts_text``) fused with vector ANN via RRF.
- Lazy-loaded inline WebP thumbnails (``thumb_webp``) for instant visual contact sheets.
- Precomputed CIE Lab primary colors for perceptual Delta-E brand matching.
- Calibrated ``gemini-decision-2`` anti-slop, subject-leakage, craft, and family scores.
- Quality-weighted ``anti_slop_mmr`` diversity reranking + gray-zone Decision-2 dedup
  arbiter + mandatory Wildcard slot + deterministic Nano Banana prompt compiler.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import math
import os
import re
import shlex
import statistics
import sys
from collections import Counter
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

os.environ.setdefault("LANCEDB_LOG", "error")  # it is read on import, and else warns about every new library
import lancedb  # noqa: E402
import pyarrow as pa  # noqa: E402
from PIL import Image, ImageDraw, ImageStat  # noqa: E402

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import dstack_aesthetics as da  # noqa: E402
from dstack_media import PLACEHOLDER  # noqa: E402

TABLE_NAME = "styles"
DEFAULT_DB_PATH = Path.home() / ".dstack" / "aesthetics.lance"
DEFAULT_DISTILL_MODEL = "gemini-4-helium"
DEFAULT_DISTILL_THINKING_LEVEL = "LOW"
DEFAULT_PROOF_MODEL = "gemini-3.1-flash-lite-image"


def resolve_db_path(db_path: str | Path | None = None) -> Path:
    if db_path is not None:
        return Path(db_path).expanduser()
    env = os.environ.get("DSTACK_AESTHETICS_DB", "").strip()
    if env:
        return Path(env).expanduser()
    return DEFAULT_DB_PATH


# ---------------------------------------------------------------------------
# Color / CIE Lab & Image Telemetry Helpers (Pure Python + Pillow)
# ---------------------------------------------------------------------------


def _srgb_to_linear(c: float) -> float:
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def rgb_to_lab(r: int, g: int, b: int) -> tuple[float, float, float]:
    rl, gl, bl = _srgb_to_linear(r), _srgb_to_linear(g), _srgb_to_linear(b)
    x = (rl * 0.4124564 + gl * 0.3575761 + bl * 0.1804375) / 0.95047
    y = (rl * 0.2126729 + gl * 0.7151522 + bl * 0.0721750) / 1.00000
    z = (rl * 0.0193339 + gl * 0.1191920 + bl * 0.9503041) / 1.08883

    def _f(t: float) -> float:
        return t ** (1.0 / 3.0) if t > 0.008856 else (7.787 * t) + (16.0 / 116.0)

    fx, fy, fz = _f(x), _f(y), _f(z)
    return (116.0 * fy - 16.0, 500.0 * (fx - fy), 200.0 * (fy - fz))


def hex_to_lab(hx: str) -> tuple[float, float, float]:
    clean = hx.strip().lstrip("#")
    if len(clean) == 3:
        clean = "".join(c * 2 for c in clean)
    if len(clean) != 6:
        raise ValueError(f"Invalid hex color: {hx}")
    return rgb_to_lab(int(clean[0:2], 16), int(clean[2:4], 16), int(clean[4:6], 16))


def delta_e76(lab_a: tuple[float, float, float], lab_b: tuple[float, float, float]) -> float:
    return math.sqrt((lab_a[0] - lab_b[0]) ** 2 + (lab_a[1] - lab_b[1]) ** 2 + (lab_a[2] - lab_b[2]) ** 2)


def _rotate_lab_hue(lab: tuple[float, float, float], deg: float) -> tuple[float, float, float]:
    rad = math.radians(deg)
    ca, sa = math.cos(rad), math.sin(rad)
    l_val, a_val, b_val = lab
    return (l_val, a_val * ca - b_val * sa, a_val * sa + b_val * ca)


def lab_harmony_targets(hx: str, harmony: str = "none") -> list[tuple[float, float, float]]:
    """Return one or more target CIE Lab coordinates for direct, complementary, split-complementary, or analogous matching."""
    base = hex_to_lab(hx)
    mode = (harmony or "none").strip().lower()
    if mode in ("", "none", "direct"):
        return [base]
    if mode == "complementary":
        # Include both strict iso-luminance opponent and balanced complementary lightness so deep hues match in-gamut palettes
        bal_l = max(42.0, min(78.0, 100.0 - base[0]))
        return [(base[0], -base[1], -base[2]), (bal_l, -base[1] * 0.85, -base[2] * 0.85)]
    if mode == "split-complementary":
        return [_rotate_lab_hue(base, 150.0), _rotate_lab_hue(base, 210.0)]
    if mode == "analogous":
        return [_rotate_lab_hue(base, -30.0), _rotate_lab_hue(base, 30.0)]
    raise ValueError(f"Unknown harmony mode '{harmony}'; expected none, complementary, split-complementary, or analogous")


def measure_image_plate(img_bytes: bytes, *, thumb_max_dim: int = 320, min_dim: int = 220) -> dict[str, Any]:
    """Decode an image, enforce minimum resolution, extract Lab chord & WebP thumbnail bytes."""
    with Image.open(io.BytesIO(img_bytes)) as raw_im:
        im = raw_im.convert("RGB")
        w, h = im.size
        if min(w, h) < min_dim:
            raise ValueError(f"Image below min_dim={min_dim}: got {w}x{h}")
        small = im.resize((128, 128), Image.Resampling.LANCZOS)
        pal = small.quantize(colors=5, method=Image.Quantize.MEDIANCUT).convert("RGB")
        colors = pal.getcolors(maxcolors=256) or []
        colors.sort(key=lambda x: -x[0])
        total = sum(c for c, _ in colors) or 1
        chord = []
        for cnt, (r, g, b) in colors[:5]:
            l_val, a_val, b_val = rgb_to_lab(r, g, b)
            chord.append({
                "hex": f"#{r:02X}{g:02X}{b:02X}",
                "weight": round(cnt / total, 3),
                "lab": [round(l_val, 2), round(a_val, 2), round(b_val, 2)],
            })
        gray = small.convert("L")
        mean_luma = round(ImageStat.Stat(gray).mean[0] / 255.0, 4)
        contrast_std = round(ImageStat.Stat(gray).stddev[0] / 255.0, 4)
        key_luma = "low-key" if mean_luma < 0.36 else ("high-key" if mean_luma > 0.66 else "mid")

        thumb = im.copy()
        thumb.thumbnail((thumb_max_dim, thumb_max_dim), Image.Resampling.LANCZOS)
        tbuf = io.BytesIO()
        thumb.save(tbuf, format="WEBP", quality=78)
        thumb_bytes = tbuf.getvalue()

        aspect = w / max(1, h)
        if aspect <= 0.65:
            ar_label = "9:16"
        elif aspect <= 0.85:
            ar_label = "3:4"
        elif aspect <= 1.15:
            ar_label = "1:1"
        elif aspect <= 1.5:
            ar_label = "4:3"
        else:
            ar_label = "16:9"

        primary = chord[0] if chord else {"hex": "#808080", "lab": [53.5, 0.0, 0.0]}
        return {
            "width": w,
            "height": h,
            "aspect_ratio": ar_label,
            "mean_luma": mean_luma,
            "contrast_std": contrast_std,
            "key_luminance": key_luma,
            "palette_chord": chord,
            "palette_hexes": [c["hex"] for c in chord],
            "primary_hex": primary["hex"],
            "primary_lab": primary["lab"],
            "thumb_webp": thumb_bytes,
        }


# ---------------------------------------------------------------------------
# Arrow Schema & Row Normalization
# ---------------------------------------------------------------------------


def build_arrow_schema(dim: int = da.DEFAULT_EMBED_DIM) -> pa.Schema:
    return pa.schema([
        pa.field("id", pa.string()),
        pa.field("kind", pa.string()),
        pa.field("title", pa.string()),
        pa.field("summary", pa.string()),
        pa.field("family", pa.string()),
        pa.field("predicted_family", pa.string()),
        pa.field("medium_json", pa.string()),
        pa.field("aspect_ratios_json", pa.string()),
        pa.field("typography_role", pa.string()),
        pa.field("substrate_json", pa.string()),
        pa.field("lineage_json", pa.string()),
        pa.field("source", pa.string()),
        pa.field("source_url", pa.string()),
        pa.field("license", pa.string()),
        pa.field("prompt_text", pa.string()),
        pa.field("slots_json", pa.string()),
        pa.field("branch_rules_json", pa.string()),
        pa.field("text_sref_json", pa.string()),
        pa.field("invariants_json", pa.string()),
        pa.field("anti_slop_json", pa.string()),
        pa.field("palette_hexes_json", pa.string()),
        pa.field("primary_hex", pa.string()),
        pa.field("lab_l", pa.float32()),
        pa.field("lab_a", pa.float32()),
        pa.field("lab_b", pa.float32()),
        pa.field("mean_luma", pa.float32()),
        pa.field("contrast_std", pa.float32()),
        pa.field("key_luminance", pa.string()),
        pa.field("p_slop", pa.float32()),
        pa.field("p_mechanism", pa.float32()),
        pa.field("p_subject_leakage", pa.float32()),
        pa.field("craft_score", pa.float32()),
        pa.field("quality_score", pa.float32()),
        pa.field("p_visual_slop", pa.float32()),
        pa.field("visual_craft_score", pa.float32()),
        pa.field("elo_rating", pa.float32()),
        pa.field("elo_wins", pa.int32()),
        pa.field("elo_losses", pa.int32()),
        pa.field("transfer_fidelity", pa.float32()),
        pa.field("collection", pa.string()),
        pa.field("has_image_vec", pa.bool_()),
        pa.field("text_vec", pa.list_(pa.float32(), dim)),
        pa.field("image_vec", pa.list_(pa.float32(), dim)),
        pa.field("thumb_webp", pa.binary()),
        pa.field("fts_text", pa.string()),
    ])


def _pad_vec(vec: Sequence[float] | None, dim: int) -> list[float]:
    if not vec:
        return [0.0] * dim
    v = [float(x) for x in vec[:dim]]
    if len(v) < dim:
        v.extend([0.0] * (dim - len(v)))
    return v


VOTES = ("elo_rating", "elo_wins", "elo_losses")


def keep_votes(tbl: Any, rows: list[dict[str, Any]]) -> None:
    """Give the rows that replace stored styles the votes of those styles."""
    voted = tbl.search().where("elo_wins + elo_losses > 0").select(["id", *VOTES]).limit(tbl.count_rows() or 1)
    votes = {row["id"]: {name: row[name] for name in VOTES} for row in voted.to_list()}
    for row in rows:
        if not row["elo_wins"] and not row["elo_losses"]:
            row.update(votes.get(row["id"], {}))


def are_full(vectors: pa.ChunkedArray) -> Any:
    """Which vectors SigLIP or Gemini made, as far as one can see. A local one leaves the places after 128 empty."""
    vectors = vectors.drop_null()
    rows = vectors.combine_chunks().flatten().to_numpy().reshape(len(vectors), vectors.type.list_size)
    return rows[rows.any(axis=1), da.LOCAL_EMBED_DIM :].any(axis=1)


def _infer_hexes_from_text(text: str) -> list[str]:
    found = re.findall(r"#[0-9A-Fa-f]{6}\b", text or "")
    out: list[str] = []
    for hx in found:
        up = hx.upper()
        if up not in out:
            out.append(up)
    return out[:6]


def normalize_record(doc: dict[str, Any], *, dim: int = da.DEFAULT_EMBED_DIM) -> dict[str, Any]:
    """Convert a flexible style dict into a strict LanceDB Arrow-compatible row."""
    scores = doc.get("scores") or {}
    img_scores = doc.get("image_scores") or {}
    medium = doc.get("medium") or []
    if isinstance(medium, str):
        medium = [medium]
    aspects = doc.get("aspect_ratios") or ["3:4", "9:16", "16:9"]
    if isinstance(aspects, str):
        aspects = [aspects]
    substrate = doc.get("substrate") or []
    if isinstance(substrate, str):
        substrate = [substrate]
    lineage = doc.get("lineage") or []
    if isinstance(lineage, str):
        lineage = [lineage]

    prompt_text = str(doc.get("prompt_text") or "").strip()
    summary = str(doc.get("summary") or (prompt_text[:180].rstrip() + ("..." if len(prompt_text) > 180 else ""))).strip()
    title = str(doc.get("title") or doc["id"]).strip()

    hexes = list(doc.get("palette_hexes") or [])
    if not hexes:
        hexes = _infer_hexes_from_text(prompt_text)
    primary_hex = str(doc.get("primary_hex") or (hexes[0] if hexes else "")).strip()
    if doc.get("primary_lab") and len(doc["primary_lab"]) == 3:
        lab_l, lab_a, lab_b = [float(x) for x in doc["primary_lab"]]
    elif primary_hex:
        try:
            lab_l, lab_a, lab_b = hex_to_lab(primary_hex)
        except ValueError:
            lab_l, lab_a, lab_b = 50.0, 0.0, 0.0
    else:
        lab_l, lab_a, lab_b = 50.0, 0.0, 0.0

    mean_luma = float(doc.get("mean_luma", lab_l / 100.0))
    key_luma = str(doc.get("key_luminance") or ("low-key" if mean_luma < 0.36 else ("high-key" if mean_luma > 0.66 else "mid")))

    pred_fam = str(scores.get("predicted_family") or doc.get("predicted_family") or doc.get("family") or "other")
    fam = str(doc.get("family") or pred_fam)
    src = str(doc.get("source") or "curated")
    default_col = "personal" if src.startswith(("inbox", "personal")) else "public-cc0"
    collection = str(doc.get("collection") or default_col).strip() or "public-cc0"

    text_sref = doc.get("text_sref") or {}
    slots = doc.get("slots") or {}
    branch_rules = doc.get("branch_rules") or {}
    invariants = doc.get("invariants") or []
    anti_slop = doc.get("anti_slop") or []

    fts_parts = [
        doc["id"],
        title,
        summary,
        str(doc.get("kind", "blueprint")),
        fam,
        pred_fam,
        collection,
        " ".join(str(x) for x in medium),
        " ".join(str(x) for x in substrate),
        " ".join(str(x) for x in lineage),
        str(doc.get("typography_role") or ""),
        prompt_text,
        " ".join(f"{k} {v}" for k, v in text_sref.items()) if isinstance(text_sref, dict) else "",
    ]
    fts_text = " ".join(p for p in fts_parts if p).strip()

    raw_img_vec = doc.get("image_vec")
    has_img_vec = bool(raw_img_vec and any(abs(float(x)) > 1e-8 for x in raw_img_vec))
    thumb_webp = doc.get("thumb_webp")
    if isinstance(thumb_webp, str):
        thumb_webp = base64.b64decode(thumb_webp)
    elif thumb_webp is None:
        thumb_webp = b""

    return {
        "id": str(doc["id"]),
        "kind": str(doc.get("kind") or "blueprint"),
        "title": title,
        "summary": summary,
        "family": fam,
        "predicted_family": pred_fam,
        "medium_json": json.dumps(medium, ensure_ascii=False),
        "aspect_ratios_json": json.dumps(aspects, ensure_ascii=False),
        "typography_role": str(doc.get("typography_role") or "none"),
        "substrate_json": json.dumps(substrate, ensure_ascii=False),
        "lineage_json": json.dumps(lineage, ensure_ascii=False),
        "source": src,
        "source_url": str(doc.get("source_url") or ""),
        "license": str(doc.get("license") or "CC0 / Original"),
        "prompt_text": prompt_text,
        "slots_json": json.dumps(slots, ensure_ascii=False),
        "branch_rules_json": json.dumps(branch_rules, ensure_ascii=False),
        "text_sref_json": json.dumps(text_sref, ensure_ascii=False),
        "invariants_json": json.dumps(invariants, ensure_ascii=False),
        "anti_slop_json": json.dumps(anti_slop, ensure_ascii=False),
        "palette_hexes_json": json.dumps(hexes, ensure_ascii=False),
        "primary_hex": primary_hex,
        "lab_l": float(lab_l),
        "lab_a": float(lab_a),
        "lab_b": float(lab_b),
        "mean_luma": float(mean_luma),
        "contrast_std": float(doc.get("contrast_std", 0.0)),
        "key_luminance": key_luma,
        "p_slop": float(scores.get("p_slop", doc.get("p_slop", 0.05))),
        "p_mechanism": float(scores.get("p_mechanism", doc.get("p_mechanism", 0.90))),
        "p_subject_leakage": float(scores.get("p_subject_leakage", doc.get("p_subject_leakage", 0.05))),
        "craft_score": float(scores.get("craft_score", doc.get("craft_score", 3.2))),
        "quality_score": float(scores.get("quality_score", doc.get("quality_score", 0.85))),
        "p_visual_slop": float(img_scores.get("p_visual_slop", doc.get("p_visual_slop", -1.0))),
        "visual_craft_score": float(img_scores.get("visual_craft_score", doc.get("visual_craft_score", -1.0))),
        "elo_rating": float(doc.get("elo_rating", 1500.0)),
        "elo_wins": int(doc.get("elo_wins", 0)),
        "elo_losses": int(doc.get("elo_losses", 0)),
        "transfer_fidelity": float(doc.get("transfer_fidelity", -1.0)),
        "collection": collection,
        "has_image_vec": has_img_vec,
        "text_vec": _pad_vec(doc.get("text_vec"), dim),
        "image_vec": _pad_vec(raw_img_vec, dim) if has_img_vec else [0.0] * dim,
        "thumb_webp": bytes(thumb_webp),
        "fts_text": fts_text,
    }


def _row_to_public_handle(row: dict[str, Any], *, score: float | None = None) -> dict[str, Any]:
    """Token-lean (~50 token) handle returned by search/wildcard for progressive agent disclosure."""
    out: dict[str, Any] = {
        "id": row["id"],
        "kind": row["kind"],
        "title": row["title"],
        "family": row["predicted_family"] or row["family"],
        "collection": row.get("collection") or "public-cc0",
        "summary": row["summary"][:150],
        "slots": list(json.loads(row.get("slots_json") or "{}").keys()),
        "palette": json.loads(row.get("palette_hexes_json") or "[]")[:4],
        "key_luminance": row.get("key_luminance"),
        "quality": round(float(row.get("quality_score", 0.0)), 3),
        "p_slop": round(float(row.get("p_slop", 0.0)), 3),
        "craft": round(float(row.get("craft_score", 0.0)), 2),
        "elo": round(float(row.get("elo_rating", 1500.0)), 1),
        "has_thumb": bool(row.get("has_image_vec")),
        "source": row.get("source"),
    }
    tf = float(row.get("transfer_fidelity", -1.0))
    if tf >= 0.0:
        out["transfer_fidelity"] = round(tf, 3)
    if score is not None:
        out["match_score"] = round(float(score), 4)
    if row.get("_color_de") is not None:
        out["color_de"] = row["_color_de"]
    if row.get("_repel_dist") is not None:
        out["repel_dist"] = row["_repel_dist"]
    if row.get("is_wildcard"):
        out["is_wildcard"] = True
    return out


def _row_to_full_record(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "kind": row["kind"],
        "title": row["title"],
        "summary": row["summary"],
        "family": row["family"],
        "predicted_family": row["predicted_family"],
        "collection": row.get("collection") or "public-cc0",
        "medium": json.loads(row.get("medium_json") or "[]"),
        "aspect_ratios": json.loads(row.get("aspect_ratios_json") or "[]"),
        "typography_role": row.get("typography_role"),
        "substrate": json.loads(row.get("substrate_json") or "[]"),
        "lineage": json.loads(row.get("lineage_json") or "[]"),
        "source": row.get("source"),
        "source_url": row.get("source_url"),
        "license": row.get("license"),
        "prompt_text": row.get("prompt_text"),
        "slots": json.loads(row.get("slots_json") or "{}"),
        "branch_rules": json.loads(row.get("branch_rules_json") or "{}"),
        "text_sref": json.loads(row.get("text_sref_json") or "{}"),
        "invariants": json.loads(row.get("invariants_json") or "[]"),
        "anti_slop": json.loads(row.get("anti_slop_json") or "[]"),
        "palette_hexes": json.loads(row.get("palette_hexes_json") or "[]"),
        "primary_hex": row.get("primary_hex"),
        "lab": [round(float(row["lab_l"]), 2), round(float(row["lab_a"]), 2), round(float(row["lab_b"]), 2)],
        "key_luminance": row.get("key_luminance"),
        "scores": {
            "p_slop": round(float(row["p_slop"]), 4),
            "p_mechanism": round(float(row["p_mechanism"]), 4),
            "p_subject_leakage": round(float(row["p_subject_leakage"]), 4),
            "craft_score": round(float(row["craft_score"]), 4),
            "quality_score": round(float(row["quality_score"]), 4),
            "p_visual_slop": round(float(row["p_visual_slop"]), 4),
            "visual_craft_score": round(float(row["visual_craft_score"]), 4),
            "elo_rating": round(float(row["elo_rating"]), 1),
            "elo_wins": int(row.get("elo_wins", 0)),
            "elo_losses": int(row.get("elo_losses", 0)),
            "transfer_fidelity": round(float(row.get("transfer_fidelity", -1.0)), 4),
        },
        "has_image_vec": bool(row.get("has_image_vec")),
    }


# ---------------------------------------------------------------------------
# Gemini Structured Prompt/Image Distillation Helpers
# ---------------------------------------------------------------------------


def _extract_json_text(resp: dict[str, Any]) -> str:
    """Safely extract the final non-thought text payload from a Gemini generateContent response."""
    parts = ((resp.get("candidates") or [{}])[0].get("content") or {}).get("parts") or []
    for part in reversed(parts):
        if isinstance(part, dict) and not part.get("thought") and isinstance(part.get("text"), str) and part["text"].strip():
            return part["text"]
    for part in parts:
        if isinstance(part, dict) and isinstance(part.get("text"), str) and part["text"].strip():
            return part["text"]
    raise ValueError("No JSON text part returned in generateContent response.")


def _build_gen_config(
    *,
    temperature: float = 0.2,
    thinking_level: str | None = DEFAULT_DISTILL_THINKING_LEVEL,
) -> dict[str, Any]:
    cfg: dict[str, Any] = {
        "responseMimeType": "application/json",
        "temperature": temperature,
    }
    if thinking_level and str(thinking_level).upper() != "NONE":
        cfg["thinkingConfig"] = {"thinkingLevel": str(thinking_level).upper()}
    return cfg


def _extract_usage(resp: dict[str, Any], model: str) -> dict[str, Any]:
    um = resp.get("usageMetadata") or {}
    return {
        "model": model,
        "input_tokens": int(um.get("promptTokenCount", 0)),
        "thoughts_tokens": int(um.get("thoughtsTokenCount", 0)),
        "output_tokens": int(um.get("candidatesTokenCount", 0)),
    }


def distill_raw_prompt(
    raw_prompt: str,
    *,
    backend: str = "local",
    model: str = DEFAULT_DISTILL_MODEL,
    thinking_level: str | None = DEFAULT_DISTILL_THINKING_LEVEL,
    api_key: str | None = None,
) -> dict[str, Any]:
    """Parse any raw Nano Banana prompt into a typed Blueprint with slots, branch_rules, and 6-slot Text-SREF."""
    if backend == "local":
        slug = re.sub(r"[^a-z0-9]+", "-", raw_prompt.lower()[:42]).strip("-") or "custom-style"
        digest = hashlib.sha256(raw_prompt.strip().encode()).hexdigest()[:8]  # prompts from one template start alike
        return {
            "id": f"blueprint/{slug}-{digest}",
            "kind": "blueprint",
            "title": slug.replace("-", " ").title(),
            "summary": raw_prompt.strip()[:160],
            "medium": ["poster", "editorial"],
            "aspect_ratios": ["9:16", "3:4"],
            "typography_role": "hero-structural",
            "substrate": ["architectural-stone"],
            "lineage": ["contemporary-graphic-design"],
            "prompt_text": raw_prompt.strip(),
            "slots": {"TITLE": {"type": "string", "examples": ["OPEN", "PHASE"]}},
            "branch_rules": {},
            "text_sref": {},
            "invariants": ["Keep geometry and lighting physically believable."],
            "anti_slop": ["no flat digital text overlay"],
        }
    key = da._require_api_key(api_key)
    sys_prompt = (
        "Parse the following Nano Banana / image-generation prompt into a clean, reusable, subject-portable "
        "Aesthetics DB Blueprint JSON object. Preserve all parameterized slots, extract any conditional 'For X, ...' "
        "mechanisms into branch_rules so only the active branch is emitted at compile time, and synthesize a "
        "6-slot Text-SREF. Return strict JSON with keys:\n"
        "- id (slug like 'blueprint/<kebab>')\n"
        "- title (concise style name)\n"
        "- summary (1 sentence)\n"
        "- medium (array of 2-3 strings)\n"
        "- aspect_ratios (array e.g. ['9:16', '3:4'])\n"
        "- typography_role ('hero-structural' | 'overlay-editorial' | 'marginalia' | 'none')\n"
        "- substrate (array of 2-3 physical materials)\n"
        "- lineage (array of 2-4 art/design movements or references)\n"
        "- prompt_text (lean <140-word core blueprint prompt with {{SLOT}} placeholders where appropriate)\n"
        "- slots (object mapping slot_name -> {type, values/examples, default})\n"
        "- branch_rules (object mapping slot_name -> {choice_value: concrete_instruction})\n"
        "- text_sref ({medium_optics, focus_motion, lighting_geometry, chroma_budget, surface_physics, anti_slop})\n"
        "- invariants (array of 3-4 physical/compositional constraints)\n"
        "- anti_slop (array of 3-4 forbidden clichés)\n\n"
        f"RAW PROMPT:\n{raw_prompt.strip()}"
    )
    payload = {
        "contents": [{"parts": [{"text": sys_prompt}]}],
        "generationConfig": _build_gen_config(temperature=0.15, thinking_level=thinking_level),
    }
    resp = da._post_json(f"{da._API_BASE}/models/{model}:generateContent", payload, api_key=key, timeout=60)
    parsed = json.loads(_extract_json_text(resp))
    if isinstance(parsed, list) and parsed:
        parsed = parsed[0]
    parsed.setdefault("kind", "blueprint")
    parsed["_distill_usage"] = _extract_usage(resp, model)
    return parsed


def distill_image_to_blueprint(
    img_bytes: bytes,
    plate_stats: dict[str, Any],
    *,
    source_hint: str = "",
    backend: str = "local",
    model: str = DEFAULT_DISTILL_MODEL,
    thinking_level: str | None = DEFAULT_DISTILL_THINKING_LEVEL,
    api_key: str | None = None,
) -> dict[str, Any]:
    """Reverse-engineer ANY real image into a subject-stripped Blueprint + 6-slot Text-SREF using Gemini 4 Helium."""
    if backend == "local":
        h = hashlib.blake2b(img_bytes[:2048], digest_size=4).hexdigest()
        return {
            "id": f"sref/plate-{h}",
            "kind": "sref",
            "title": f"Measured Surface Plate {h}",
            "summary": f"Offline measured surface plate ({plate_stats['key_luminance']}, {plate_stats['aspect_ratio']}).",
            "medium": ["archival-plate"],
            "aspect_ratios": [plate_stats["aspect_ratio"]],
            "typography_role": "none",
            "substrate": ["paper-grain"],
            "lineage": ["archival"],
            "prompt_text": f"Measured archival plate with physical shadow occlusion, raking directional lighting, optical lens perspective, and matte paper substrate anchored on {', '.join(plate_stats['palette_hexes'][:3])} with {plate_stats['key_luminance']} exposure.",
            "slots": {"SUBJECT_FOCUS": {"type": "string", "examples": ["object", "architecture"]}},
            "branch_rules": {},
            "text_sref": {
                "medium_optics": "honest optical print framing",
                "focus_motion": "static disciplined focus",
                "lighting_geometry": "directional natural falloff",
                "chroma_budget": f"palette {', '.join(plate_stats['palette_hexes'][:4])}",
                "surface_physics": "tactile physical grain",
                "anti_slop": "no glossy CGI sheen",
            },
            "invariants": ["Preserve natural physical substrate texture and restrained tonal balance."],
            "anti_slop": ["no glossy CGI", "no neon bloom"],
            "_distill_usage": {"model": "local", "input_tokens": 0, "thoughts_tokens": 0, "output_tokens": 0},
        }
    key = da._require_api_key(api_key)
    b64 = da._prepare_jpeg_b64(img_bytes, max_dim=512, quality=82)
    prompt = (
        "Reverse-engineer this visual specimen into a reusable, STRICTLY SUBJECT-INDEPENDENT Aesthetics DB Blueprint "
        "plus 6-slot Text-SREF for Nano Banana generation. CRITICAL: strip out every literal depicted person, landmark, "
        "brand name, event title, or specific narrative object so this style grammar can be reused on completely unrelated "
        "briefs without subject leakage. Return strict JSON with keys:\n"
        "- id (unique descriptive slug like 'blueprint/<kebab>' or 'sref/<kebab>')\n"
        "- kind ('blueprint' if strong graphic/compositional/typographic layout mechanism, else 'sref')\n"
        "- title (concise evocative craft style name, no literal subject names)\n"
        "- summary (1 concrete sentence about physical medium, optics, and layout)\n"
        "- medium (array of 2-3 physical medium tags)\n"
        "- typography_role ('hero-structural' | 'overlay-editorial' | 'marginalia' | 'none')\n"
        "- substrate (array of 2-3 physical material substrates)\n"
        "- lineage (array of 2-4 art/design traditions)\n"
        "- prompt_text (lean 75-120 word subject-free style blueprint grounded in physical optics, substrate, lighting, and layout)\n"
        "- slots (object of 3-4 typed parameter slots with enum examples)\n"
        "- branch_rules (object mapping 1 key slot to 2 concrete conditional Nano Banana geometry/layout clauses)\n"
        "- text_sref ({medium_optics, focus_motion, lighting_geometry, chroma_budget, surface_physics, anti_slop})\n"
        "- invariants (array of 3 concrete physical rules)\n"
        "- anti_slop (array of 3 forbidden clichés)\n"
        f"Measured image stats: palette={json.dumps(plate_stats['palette_hexes'])}, "
        f"key={plate_stats['key_luminance']}, aspect={plate_stats['aspect_ratio']}. "
        + (f"Archival provenance context (DO NOT copy literal subject names): {source_hint[:120]}" if source_hint else "")
    )
    payload = {
        "contents": [{
            "parts": [
                {"text": prompt},
                {"inline_data": {"mime_type": "image/jpeg", "data": b64}},
            ]
        }],
        "generationConfig": _build_gen_config(temperature=0.2, thinking_level=thinking_level),
    }
    resp = da._post_json(f"{da._API_BASE}/models/{model}:generateContent", payload, api_key=key, timeout=60)
    parsed = json.loads(_extract_json_text(resp))
    if isinstance(parsed, list) and parsed:
        parsed = parsed[0]
    parsed.setdefault("aspect_ratios", [plate_stats["aspect_ratio"]])
    parsed["_distill_usage"] = _extract_usage(resp, model)
    return parsed


# ---------------------------------------------------------------------------
# Visual Contact Sheet Renderer (Lazy-read WebP thumbnails from LanceDB)
# ---------------------------------------------------------------------------


def render_search_contact_sheet(
    rows: Sequence[dict[str, Any]],
    out_path: str | Path,
    *,
    header: str = "Aesthetics DB Search Results",
) -> str:
    cols = min(3, max(1, len(rows)))
    nrows = math.ceil(len(rows) / cols)
    tw, th = 280, 260
    pad = 14
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * pad, nrows * th + (nrows + 1) * pad + 40), (244, 241, 234))
    draw = ImageDraw.Draw(sheet)
    draw.text((pad, 12), header[:118], fill=(22, 21, 19))

    for idx, row in enumerate(rows):
        r, c = divmod(idx, cols)
        x = pad + c * (tw + pad)
        y = 40 + pad + r * (th + pad)
        is_wc = bool(row.get("is_wildcard"))
        border = (196, 75, 49) if is_wc else (44, 118, 78)
        draw.rectangle((x, y, x + tw, y + th), fill=(255, 254, 250), outline=border, width=2)

        thumb_bytes = row.get("thumb_webp") or b""
        if thumb_bytes:
            with Image.open(io.BytesIO(thumb_bytes)) as tim:
                im = tim.convert("RGB")
                im.thumbnail((tw - 12, th - 74), Image.Resampling.LANCZOS)
                ox = x + (tw - im.width) // 2
                oy = y + 6 + ((th - 74) - im.height) // 2
                sheet.paste(im, (ox, oy))
        else:
            # Render clean typographic swatch card for text-only blueprints
            hexes = json.loads(row.get("palette_hexes_json") or "[]") or ["#EDE7DB", "#161513", "#C84B31"]
            sw_w = (tw - 20) // max(1, min(4, len(hexes)))
            for si, hx in enumerate(hexes[:4]):
                try:
                    rgb = tuple(int(hx.lstrip("#")[j : j + 2], 16) for j in (0, 2, 4))
                except Exception:
                    rgb = (180, 174, 162)
                draw.rectangle((x + 10 + si * sw_w, y + 14, x + 10 + (si + 1) * sw_w - 4, y + 112), fill=rgb)
            # Wrap short summary snippet inside card
            snip = (row.get("summary") or "")[:96]
            draw.text((x + 10, y + 122), snip[:42], fill=(40, 42, 48))
            if len(snip) > 42:
                draw.text((x + 10, y + 138), snip[42:84], fill=(40, 42, 48))

        tag = " [WC]" if is_wc else ""
        max_title = 26 if is_wc else 31
        title_line = f"#{idx + 1} {row['title'][:max_title]}{tag}"
        fam_line = f"{row['kind']} | {(row.get('predicted_family') or row.get('family') or '')[:24]}"
        stat_line = f"Q={float(row.get('quality_score', 0)):.2f}  slop={float(row.get('p_slop', 0)):.2f}  craft={float(row.get('craft_score', 0)):.1f}/4"
        draw.text((x + 8, y + th - 60), title_line[:38], fill=(20, 20, 22))
        draw.text((x + 8, y + th - 42), fam_line[:38], fill=(82, 84, 90))
        draw.text((x + 8, y + th - 24), stat_line[:38], fill=border)

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, format="JPEG", quality=88)
    return str(out)


# ---------------------------------------------------------------------------
# Fast 1K Proof Synthesis (Nano Banana 2 Lite) & Transfer Proof Sheet
# ---------------------------------------------------------------------------

DEFAULT_TRANSFER_PROBES: tuple[str, str] = (
    "a precision cast-aluminum espresso machine resting on a honed travertine plinth",
    "a cantilevered timber-and-glass mountain observatory perched on an alpine granite ridge",
)


def _synthesize_local_proof_jpeg(seed_text: str, *, size: int = 512) -> bytes:
    """Deterministic offline procedural craft plate for --backend local testing (no API calls)."""
    digest = hashlib.blake2b(seed_text.encode("utf-8"), digest_size=16).digest()
    hexes = _infer_hexes_from_text(seed_text)
    if len(hexes) >= 2:
        c0 = tuple(int(hexes[0].lstrip("#")[i : i + 2], 16) for i in (0, 2, 4))
        c1 = tuple(int(hexes[1].lstrip("#")[i : i + 2], 16) for i in (0, 2, 4))
    else:
        c0 = (18 + (digest[0] % 56), 20 + (digest[1] % 56), 24 + (digest[2] % 56))
        c1 = (196 + (digest[3] % 52), 192 + (digest[4] % 52), 184 + (digest[5] % 52))
    accent = (
        max(18, min(235, 255 - c0[0])),
        max(18, min(235, (c1[1] + digest[6]) % 220 + 20)),
        max(18, min(235, (c0[2] + digest[7]) % 220 + 20)),
    )
    im = Image.new("RGB", (size, size), c0)
    draw = ImageDraw.Draw(im)
    # Architectural light gradient bands & structural bars so contrast_std > 0.12
    step = max(8, size // 24)
    for idx, y in enumerate(range(0, size, step)):
        t = idx / max(1, (size // step))
        col = tuple(int(c0[k] * (1.0 - 0.55 * t) + c1[k] * (0.55 * t)) for k in range(3))
        draw.rectangle((0, y, size, y + step), fill=col)
    m = size // 7
    draw.rectangle((m, m, size - m, size - m), outline=c1, width=6)
    draw.polygon([(m + 18, size - m - 18), (size // 2, m + 24), (size - m - 18, size - m - 18)], fill=accent)
    draw.ellipse((size // 3, size // 3, (2 * size) // 3, (2 * size) // 3), outline=c0, width=5)
    px = im.load()
    for y in range(size):
        for x in range(size):
            r, g, b = px[x, y]
            n = ((x * 17 + y * 31 + digest[0]) % 25) - 12
            px[x, y] = (max(0, min(255, r + n)), max(0, min(255, g + n)), max(0, min(255, b + n)))
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=88)
    return buf.getvalue()


def render_proof_image(
    prompt: str,
    *,
    backend: str = "gemini",
    model: str = DEFAULT_PROOF_MODEL,
    aspect_ratio: str = "1:1",
    image_size: str = "1K",
    api_key: str | None = None,
    timeout: int = 90,
) -> tuple[bytes, float]:
    """Render a fast 1K visual proof plate via Nano Banana 2 Lite (or deterministic Pillow plate offline)."""
    if backend == "local":
        return _synthesize_local_proof_jpeg(prompt), 0.01
    import dstack_darkroom as ddr

    key = da._require_api_key(api_key)
    payload: dict[str, Any] = {
        "model": model,
        "input": prompt,
        "response_modalities": ["image"],
        "response_format": {
            "type": "image",
            "aspect_ratio": aspect_ratio,
            "image_size": image_size,
        },
    }
    import random
    import time

    last_err: Exception | None = None
    for attempt in range(5):
        try:
            data, latency_s = ddr._nb3_interactions_post(payload, api_key=key, timeout=timeout)
            media = [m for m in ddr._extract_interaction_media(data) if "svg" not in m["mime_type"].lower()]
            if not media:
                raise RuntimeError(f"Proof model '{model}' returned no raster image media.")
            return media[0]["raw"], latency_s
        except Exception as exc:
            last_err = exc
            if attempt < 4:
                msg = str(exc)
                delay = (2.8 * (2**attempt) + random.uniform(0.3, 1.5)) if ("429" in msg or "RESOURCE_EXHAUSTED" in msg) else (1.2 * (attempt + 1))
                time.sleep(min(25.0, delay))
                continue
    raise last_err or RuntimeError(f"Proof render failed for model={model}")


def render_transfer_proof_sheet(
    style_title: str,
    style_id: str,
    panels: Sequence[tuple[str, bytes, str]],
    out_path: str | Path,
    *,
    summary_line: str = "",
) -> str:
    """Render a clean side-by-side JPEG proof sheet comparing Original (if any) vs Transfer Probes."""
    n = max(1, len(panels))
    pw, ph = 340, 380
    pad = 16
    hdr_h = 56
    sheet = Image.new("RGB", (n * pw + (n + 1) * pad, ph + hdr_h + pad), (244, 241, 234))
    draw = ImageDraw.Draw(sheet)
    safe_title = f"Transfer Proof: {style_title[:48]} ({style_id[:40]})".encode("ascii", "replace").decode("ascii")
    draw.text((pad, 10), safe_title, fill=(20, 20, 22))
    if summary_line:
        safe_sum = summary_line[:112].encode("ascii", "replace").decode("ascii")
        draw.text((pad, 30), safe_sum, fill=(44, 118, 78))

    for idx, (label, img_bytes, stats_line) in enumerate(panels):
        x = pad + idx * (pw + pad)
        y = hdr_h
        draw.rectangle((x, y, x + pw, y + ph), fill=(255, 254, 250), outline=(44, 118, 78), width=2)
        if img_bytes:
            with Image.open(io.BytesIO(img_bytes)) as tim:
                im = tim.convert("RGB")
                im.thumbnail((pw - 12, ph - 58), Image.Resampling.LANCZOS)
                ox = x + (pw - im.width) // 2
                oy = y + 6 + ((ph - 58) - im.height) // 2
                sheet.paste(im, (ox, oy))
        safe_lbl = label[:44].encode("ascii", "replace").decode("ascii")
        safe_st = stats_line[:44].encode("ascii", "replace").decode("ascii")
        draw.text((x + 8, y + ph - 44), safe_lbl, fill=(20, 20, 22))
        draw.text((x + 8, y + ph - 24), safe_st, fill=(82, 84, 90))

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, format="JPEG", quality=90)
    return str(out)


def _clean_social_bookmark_text(raw: str) -> str:
    """Strip X/Twitter @handles, t.co links, hashtags, and RT fluff from exported bookmark text."""
    txt = str(raw or "")
    txt = re.sub(r"^RT\s+@\w+:\s*", "", txt.strip())
    txt = re.sub(r"https?://\S+", "", txt)
    txt = re.sub(r"(?<!\w)@\w+", "", txt)
    txt = re.sub(r"(?<!\w)#[A-Za-z0-9_]+", "", txt)
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt


# ---------------------------------------------------------------------------
# AestheticsDB — LanceDB Engine
# ---------------------------------------------------------------------------

_MIGRATION_COLUMNS: dict[str, str] = {
    "elo_wins": "CAST(0 AS INT)",
    "elo_losses": "CAST(0 AS INT)",
    "transfer_fidelity": "CAST(-1.0 AS FLOAT)",
    "collection": "CAST('public-cc0' AS STRING)",
}


class AestheticsDB:
    """LanceDB-backed multimodal aesthetics store with RRF hybrid search and anti-slop MMR."""

    def __init__(self, db_path: str | Path | None = None, *, dim: int | None = None) -> None:
        self.db_path = resolve_db_path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.db = lancedb.connect(str(self.db_path))
        if dim is not None:
            self.dim = int(dim)
        else:
            detected = da.DEFAULT_EMBED_DIM
            if self.has_table():
                try:
                    tbl = self.db.open_table(TABLE_NAME)
                    field = tbl.schema.field("text_vec")
                    if hasattr(field.type, "list_size") and field.type.list_size > 0:
                        detected = int(field.type.list_size)
                except Exception:
                    pass
            self.dim = detected

    def has_table(self) -> bool:
        return TABLE_NAME in self.db.list_tables().tables

    @staticmethod
    def _migrate_schema(tbl: Any) -> list[str]:
        """Non-destructively add new columns to legacy LanceDB tables in-place."""
        existing = set(tbl.schema.names)
        missing = {col: expr for col, expr in _MIGRATION_COLUMNS.items() if col not in existing}
        if missing:
            tbl.add_columns(missing)
        return sorted(missing.keys())

    def open_table(self) -> Any:
        if not self.has_table():
            raise FileNotFoundError(
                f"There is no style library at {self.db_path} yet. "
                f"Start one with aesthetics-harvest --mode stream --db {shlex.quote(str(self.db_path))} and the --backend "
                "that you want to use, or download one with aesthetics-sync pull."
            )
        tbl = self.db.open_table(TABLE_NAME)
        self._migrate_schema(tbl)
        return tbl

    def comparable(self, backend: str, column: str = "text_vec") -> bool:
        """Whether this backend embedded every stored style. The distance between vectors of two backends means nothing."""
        if not self.has_table() or self.dim <= da.LOCAL_EMBED_DIM:
            return True
        tbl = self.open_table()
        full = are_full(tbl.search().select([column]).limit(tbl.count_rows() or 1).to_arrow()[column])
        return not full.any() if backend == "local" else bool(full.all())

    def mismatch(self, backend: str, column: str = "text_vec") -> str:
        """Why the vectors of this backend mean nothing in this library, and what to do. An empty text if they fit."""
        if self.comparable(backend, column):
            return ""
        library = shlex.quote(str(self.db_path))
        fix = {
            "local": "Use the backend that did: --backend siglip, as for a library from aesthetics-sync, or --backend gemini.",
            "siglip": f"Convert the library once with: aesthetics-harvest --mode reembed-siglip --db {library}",
            "gemini": "Leave out --backend, or start another library with: "
            "aesthetics-harvest --mode stream --backend gemini --db NEW_PATH",
        }[backend]
        return (
            f"Not all styles in {library} were embedded with --backend {backend}, "
            f"and vectors of two backends cannot be compared. {fix}"
        )

    def require_comparable(self, backend: str, column: str = "text_vec") -> None:
        if reason := self.mismatch(backend, column):
            raise ValueError(reason)

    def create_or_overwrite(self, records: Sequence[dict[str, Any]]) -> dict[str, Any]:
        rows = [normalize_record(r, dim=self.dim) for r in records]
        schema = build_arrow_schema(self.dim)
        tbl = self.db.create_table(TABLE_NAME, data=rows, schema=schema, mode="overwrite")
        self._build_fts_index(tbl)
        return {"ok": True, "db_path": str(self.db_path), "rows": tbl.count_rows(), "version": tbl.version}

    def upsert(self, records: Sequence[dict[str, Any]]) -> dict[str, Any]:
        rows = [normalize_record(r, dim=self.dim) for r in records]
        if not rows:
            return {"ok": True, "upserted": 0}
        if not self.has_table():
            return self.create_or_overwrite(records)
        tbl = self.open_table()
        keep_votes(tbl, rows)
        # Native atomic merge_insert avoids SQL IN(...) size limits at 10k-50k+ rows
        (
            tbl.merge_insert("id")
            .when_matched_update_all()
            .when_not_matched_insert_all()
            .execute(rows)
        )
        self._build_fts_index(tbl)
        return {"ok": True, "db_path": str(self.db_path), "upserted": len(rows), "total_rows": tbl.count_rows(), "version": tbl.version}

    @staticmethod
    def _build_fts_index(tbl: Any) -> None:
        if tbl.count_rows() <= 0:
            return
        try:
            from lancedb.index import FTS

            tbl.create_index("fts_text", config=FTS(), replace=True)
        except Exception:
            tbl.create_fts_index("fts_text", use_tantivy=False, replace=True)

    def ensure_indexes(
        self,
        *,
        min_rows_for_ann: int = 256,
        compact: bool = True,
        prune_old_versions: bool = False,
    ) -> dict[str, Any]:
        """Build FTS, scalar BTree/Bitmap, and IVF_HNSW_SQ vector ANN indexes for fast 50k+ queries."""
        tbl = self.open_table()
        n = tbl.count_rows()
        built: list[str] = []
        skipped: list[str] = []
        if n <= 0:
            return {"ok": True, "rows": 0, "built": built, "skipped": ["empty_table"]}

        self._build_fts_index(tbl)
        built.append("fts:fts_text")

        try:
            from lancedb.index import Bitmap, BTree

            for col in ("id", "kind", "predicted_family", "source", "collection", "p_slop", "craft_score"):
                try:
                    tbl.create_index(col, config=BTree(), replace=True)
                    built.append(f"btree:{col}")
                except Exception:
                    skipped.append(f"btree:{col}")
            for col in ("has_image_vec", "key_luminance"):
                try:
                    tbl.create_index(col, config=Bitmap(), replace=True)
                    built.append(f"bitmap:{col}")
                except Exception:
                    skipped.append(f"bitmap:{col}")
        except Exception:
            skipped.append("scalar_indexes")

        if n >= min_rows_for_ann:
            from lancedb.index import IvfHnswSq

            num_part = max(4, min(64, int(math.sqrt(n))))
            try:
                tbl.create_index(
                    "text_vec",
                    config=IvfHnswSq(
                        distance_type="cosine",
                        num_partitions=num_part,
                        m=20,
                        ef_construction=200,
                    ),
                    replace=True,
                )
                built.append(f"ivf_hnsw_sq:text_vec(p={num_part})")
            except Exception as exc:
                skipped.append(f"ivf_hnsw_sq:text_vec({exc})")

            # Build image_vec ANN index once enough visual rows exist
            try:
                vis_n = tbl.count_rows("has_image_vec = true")
            except Exception:
                vis_n = 0
            if vis_n >= min_rows_for_ann:
                vis_part = max(4, min(64, int(math.sqrt(vis_n))))
                try:
                    tbl.create_index(
                        "image_vec",
                        config=IvfHnswSq(
                            distance_type="cosine",
                            num_partitions=vis_part,
                            m=20,
                            ef_construction=200,
                        ),
                        replace=True,
                    )
                    built.append(f"ivf_hnsw_sq:image_vec(p={vis_part})")
                except Exception as exc:
                    skipped.append(f"ivf_hnsw_sq:image_vec({exc})")
            else:
                skipped.append(f"ivf_hnsw_sq:image_vec(vis_rows={vis_n}<{min_rows_for_ann})")
        else:
            skipped.append(f"ann(rows={n}<{min_rows_for_ann})")

        optimized = False
        if compact:
            try:
                from datetime import timedelta

                tbl.optimize(cleanup_older_than=timedelta(seconds=0 if prune_old_versions else 300))
                optimized = True
            except Exception:
                try:
                    tbl.optimize()
                    optimized = True
                except Exception:
                    optimized = False

        return {"ok": True, "rows": n, "built": built, "skipped": skipped, "optimized": optimized, "version": tbl.version}

    def _select_meta_columns(self, *, include_thumb: bool = False, include_image_vec: bool = False) -> list[str]:
        cols = [
            "id", "kind", "title", "summary", "family", "predicted_family", "collection",
            "medium_json", "aspect_ratios_json", "typography_role", "substrate_json", "lineage_json",
            "source", "source_url", "license", "prompt_text", "slots_json", "branch_rules_json",
            "text_sref_json", "invariants_json", "anti_slop_json", "palette_hexes_json", "primary_hex",
            "lab_l", "lab_a", "lab_b", "mean_luma", "contrast_std", "key_luminance",
            "p_slop", "p_mechanism", "p_subject_leakage", "craft_score", "quality_score",
            "p_visual_slop", "visual_craft_score", "elo_rating", "elo_wins", "elo_losses",
            "transfer_fidelity", "has_image_vec", "text_vec",
        ]
        if include_image_vec:
            cols.append("image_vec")
        if include_thumb:
            cols.append("thumb_webp")
        return cols

    def _attach_thumbs(self, tbl: Any, rows: list[dict[str, Any]]) -> None:
        """Lazy columnar fetch of thumb_webp ONLY for the final top-K rows."""
        if not rows:
            return
        ids_sql = ", ".join("'" + r["id"].replace("'", "''") + "'" for r in rows)
        thumb_rows = tbl.search().where(f"id IN ({ids_sql})").select(["id", "thumb_webp"]).limit(len(rows)).to_list()
        tmap = {tr["id"]: tr.get("thumb_webp") or b"" for tr in thumb_rows}
        for r in rows:
            r["thumb_webp"] = tmap.get(r["id"], b"")

    def get(self, style_id: str) -> dict[str, Any]:
        tbl = self.open_table()
        esc = style_id.replace("'", "''")
        hits = tbl.search().where(f"id = '{esc}'").select(self._select_meta_columns()).limit(1).to_list()
        if not hits:
            raise KeyError(f"Style '{style_id}' not found in {self.db_path}")
        return _row_to_full_record(hits[0])

    def record_vote(
        self,
        winner_id: str,
        loser_ids: Sequence[str],
        *,
        k_factor: float = 32.0,
    ) -> dict[str, Any]:
        """Record a blind A/B or multi-way taste verdict and update persistent Elo ratings in LanceDB."""
        clean_losers = [lid.strip() for lid in loser_ids if lid and lid.strip() and lid.strip() != winner_id.strip()]
        if not clean_losers:
            raise ValueError("record_vote requires at least one loser_id distinct from winner_id.")
        tbl = self.open_table()
        all_ids = [winner_id.strip(), *clean_losers]
        ids_sql = ", ".join("'" + sid.replace("'", "''") + "'" for sid in all_ids)
        rows = (
            tbl.search()
            .where(f"id IN ({ids_sql})")
            .select(["id", "title", "elo_rating", "elo_wins", "elo_losses"])
            .limit(len(all_ids))
            .to_list()
        )
        by_id = {r["id"]: r for r in rows}
        if winner_id.strip() not in by_id:
            raise KeyError(f"Winner style '{winner_id}' not found in {self.db_path}")
        missing_losers = [lid for lid in clean_losers if lid not in by_id]
        if missing_losers:
            raise KeyError(f"Loser style(s) not found in {self.db_path}: {missing_losers}")

        w_row = by_id[winner_id.strip()]
        r_w = float(w_row.get("elo_rating", 1500.0))
        w_before = r_w
        w_wins = int(w_row.get("elo_wins", 0))
        w_losses = int(w_row.get("elo_losses", 0))

        loser_updates: list[dict[str, Any]] = []
        for lid in clean_losers:
            l_row = by_id[lid]
            r_l = float(l_row.get("elo_rating", 1500.0))
            exp_w = 1.0 / (1.0 + 10.0 ** ((r_l - r_w) / 400.0))
            delta = float(k_factor) * (1.0 - exp_w)
            r_w += delta
            r_l_new = r_l - delta
            w_wins += 1
            l_losses = int(l_row.get("elo_losses", 0)) + 1
            esc_l = lid.replace("'", "''")
            tbl.update(
                where=f"id = '{esc_l}'",
                values={"elo_rating": float(round(r_l_new, 2)), "elo_losses": l_losses},
            )
            loser_updates.append({
                "id": lid,
                "elo_before": round(r_l, 1),
                "elo_after": round(r_l_new, 1),
                "delta": round(-delta, 2),
                "elo_losses": l_losses,
            })

        esc_w = winner_id.strip().replace("'", "''")
        tbl.update(
            where=f"id = '{esc_w}'",
            values={"elo_rating": float(round(r_w, 2)), "elo_wins": w_wins, "elo_losses": w_losses},
        )
        return {
            "ok": True,
            "winner": {
                "id": winner_id.strip(),
                "elo_before": round(w_before, 1),
                "elo_after": round(r_w, 1),
                "delta": round(r_w - w_before, 2),
                "elo_wins": w_wins,
            },
            "losers": loser_updates,
            "k_factor": k_factor,
        }

    def _build_where(
        self,
        *,
        kind: str | None = None,
        family: str | None = None,
        collection: str | None = None,
        key_luminance: str | None = None,
        anti_slop: bool = True,
        max_slop_prob: float = 0.35,
        max_leakage_prob: float = 0.55,
        min_craft_score: float = 2.0,
        require_image_vec: bool = False,
    ) -> str | None:
        clauses: list[str] = []
        if kind:
            clauses.append(f"kind = '{kind.replace(chr(39), chr(39)*2)}'")
        if family:
            fam_esc = family.replace("'", "''")
            clauses.append(f"(family = '{fam_esc}' OR predicted_family = '{fam_esc}')")
        if collection:
            col_esc = collection.replace("'", "''")
            clauses.append(f"collection = '{col_esc}'")
        if key_luminance:
            clauses.append(f"key_luminance = '{key_luminance.replace(chr(39), chr(39)*2)}'")
        if anti_slop:
            clauses.append(f"p_slop <= {max_slop_prob}")
            clauses.append(f"p_subject_leakage <= {max_leakage_prob}")
            clauses.append(f"craft_score >= {min_craft_score}")
        if require_image_vec:
            clauses.append("has_image_vec = true")
        return " AND ".join(clauses) if clauses else None

    def search(
        self,
        query: str | None = None,
        *,
        image_path: str | Path | None = None,
        kind: str | None = None,
        family: str | None = None,
        collection: str | None = None,
        key_luminance: str | None = None,
        near_hex: str | None = None,
        harmony: str = "none",
        max_de: float = 24.0,
        avoid_hex: str | Sequence[str] | None = None,
        min_avoid_de: float = 22.0,
        away_from_image: str | Path | None = None,
        repel_ceiling: float = 0.78,
        require_visual: bool = False,
        k: int = 6,
        anti_slop: bool = True,
        mmr_lambda: float = 0.45,
        family_novelty_bonus: float = 0.08,
        dup_cos_ceiling: float = 0.88,
        wildcard_slot: bool = True,
        backend: str = "gemini",
        sheet_out: str | Path | None = None,
    ) -> dict[str, Any]:
        """Hybrid RRF search (BM25 + vector ANN) with Lab harmony, competitive repulsion, Elo weighting, and anti-slop MMR.

        If the library was embedded with another backend, a query is only compared by its words, and a note says so.
        """
        tbl = self.open_table()
        image_mode = image_path is not None
        need_img_vec = image_mode or (away_from_image is not None)
        if need_img_vec:
            self.require_comparable(backend, "image_vec")
        words_only = "" if image_mode or not (query and query.strip()) else self.mismatch(backend)
        note = {"note": f"Ranked by words only. {words_only}"} if words_only else {}
        where_sql = self._build_where(
            kind=kind,
            family=family,
            collection=collection,
            key_luminance=key_luminance,
            anti_slop=anti_slop,
            require_image_vec=(image_mode or require_visual),
        )
        pool_limit = max(60, k * 10)
        cols = self._select_meta_columns(include_image_vec=need_img_vec)
        vec_col = "image_vec" if image_mode else "text_vec"

        rrf_scores: dict[str, float] = {}
        rows_by_id: dict[str, dict[str, Any]] = {}

        if image_mode:
            img_bytes = Path(image_path).read_bytes()
            q_vec = _pad_vec(da.embed_style_image(img_bytes, backend=backend, dim=self.dim), self.dim)
            q_builder = tbl.search(q_vec, vector_column_name="image_vec").metric("cosine").select(cols + ["_distance"]).limit(pool_limit)
            if where_sql:
                q_builder = q_builder.where(where_sql, prefilter=True)
            img_hits = q_builder.to_list()
            for rank, r in enumerate(img_hits, 1):
                rows_by_id[r["id"]] = r
                sim = 1.0 - float(r.get("_distance", 0.5))
                rrf_scores[r["id"]] = rrf_scores.get(r["id"], 0.0) + (1.0 / (40.0 + rank)) + 0.02 * sim
        elif query and query.strip():
            # 1. Dense text_vec ANN search
            if not words_only:
                q_vec = _pad_vec(da.embed_style_text(query.strip(), backend=backend, dim=self.dim, task_type="RETRIEVAL_QUERY"), self.dim)
                v_builder = tbl.search(q_vec, vector_column_name="text_vec").metric("cosine").select(cols + ["_distance"]).limit(pool_limit)
                if where_sql:
                    v_builder = v_builder.where(where_sql, prefilter=True)
                vec_hits = v_builder.to_list()
                for rank, r in enumerate(vec_hits, 1):
                    rows_by_id[r["id"]] = r
                    rrf_scores[r["id"]] = rrf_scores.get(r["id"], 0.0) + (1.0 / (40.0 + rank))

            # 2. Native LanceDB BM25 Full-Text Search
            try:
                f_builder = tbl.search(query.strip(), query_type="fts").select(cols + ["_score"]).limit(pool_limit)
                if where_sql:
                    f_builder = f_builder.where(where_sql, prefilter=True)
                fts_hits = f_builder.to_list()
                for rank, r in enumerate(fts_hits, 1):
                    rows_by_id[r["id"]] = r
                    rrf_scores[r["id"]] = rrf_scores.get(r["id"], 0.0) + (0.85 / (40.0 + rank))
            except Exception:  # such as a library without an index of its words
                if words_only:
                    raise ValueError(words_only) from None
        else:
            # Facet/color browse without text/image query
            b_builder = tbl.search().select(cols).limit(max(240, pool_limit))
            if where_sql:
                b_builder = b_builder.where(where_sql)
            for r in b_builder.to_list():
                rows_by_id[r["id"]] = r
                rrf_scores[r["id"]] = float(r.get("quality_score", 0.5))

        candidates = list(rows_by_id.values())

        # Optional CIE Lab Delta-E color filter (direct or complementary/split-complementary/analogous harmony)
        if near_hex:
            target_labs = lab_harmony_targets(near_hex, harmony=harmony)
            filtered = []
            for r in candidates:
                hexes = json.loads(r.get("palette_hexes_json") or "[]")
                row_labs = [(float(r["lab_l"]), float(r["lab_a"]), float(r["lab_b"]))]
                for hx in hexes:
                    try:
                        row_labs.append(hex_to_lab(hx))
                    except ValueError:
                        continue
                best_de = min(delta_e76(rl, tl) for rl in row_labs for tl in target_labs)
                if best_de <= max_de:
                    r["_color_de"] = round(best_de, 2)
                    filtered.append(r)
            candidates = filtered

        # Optional competitive palette repulsion (--avoid-hex)
        avoid_list: list[str] = []
        if isinstance(avoid_hex, str) and avoid_hex.strip():
            avoid_list = [h.strip() for h in avoid_hex.split(",") if h.strip()]
        elif isinstance(avoid_hex, Sequence) and not isinstance(avoid_hex, str):
            avoid_list = [str(h).strip() for h in avoid_hex if str(h).strip()]
        if avoid_list:
            avoid_labs = [hex_to_lab(hx) for hx in avoid_list]
            kept = []
            for r in candidates:
                hexes = json.loads(r.get("palette_hexes_json") or "[]")
                row_labs = [(float(r["lab_l"]), float(r["lab_a"]), float(r["lab_b"]))]
                for hx in hexes:
                    try:
                        row_labs.append(hex_to_lab(hx))
                    except ValueError:
                        continue
                min_de = min(delta_e76(rl, al) for rl in row_labs for al in avoid_labs)
                if min_de >= min_avoid_de:
                    kept.append(r)
            candidates = kept

        # Optional competitive visual repulsion (--away-from-image)
        repel_dropped = 0
        if away_from_image is not None:
            repel_bytes = Path(away_from_image).read_bytes()
            repel_vec = _pad_vec(da.embed_style_image(repel_bytes, backend=backend, dim=self.dim), self.dim)
            kept = []
            for r in candidates:
                if r.get("has_image_vec"):
                    sim = da.cosine_sim(r["image_vec"], repel_vec)
                    if sim >= repel_ceiling:
                        repel_dropped += 1
                        continue
                    r["_repel_dist"] = round(1.0 - sim, 4)
                kept.append(r)
            candidates = kept

        if not candidates:
            return {
                "ok": True,
                "query": query,
                "collection": collection,
                "harmony": harmony if near_hex else None,
                "repel_dropped": repel_dropped,
                "count": 0,
                "vendi_score": 0.0,
                "unique_families": 0,
                **note,
                "hits": [],
            }

        def _effective_quality(row: dict[str, Any]) -> float:
            base_q = float(row.get("quality_score", 0.5))
            elo = float(row.get("elo_rating", 1500.0))
            elo_norm = 1.0 / (1.0 + math.exp(-(elo - 1500.0) / 160.0))
            tf = float(row.get("transfer_fidelity", -1.0))
            tf_bonus = 0.05 * (tf - 0.5) if tf >= 0.0 else 0.0
            repel_bonus = 0.06 * float(row.get("_repel_dist", 0.0)) if away_from_image is not None else 0.0
            return 0.80 * base_q + 0.20 * elo_norm + tf_bonus + repel_bonus

        # Normalize relevance scores into [0, 1] and apply diversity-regularized anti-slop MMR
        max_rrf = max(rrf_scores.get(c["id"], 0.0) for c in candidates) or 1.0
        candidates.sort(
            key=lambda r: (0.72 * (rrf_scores.get(r["id"], 0.0) / max_rrf) + 0.28 * _effective_quality(r)),
            reverse=True,
        )

        selected: list[dict[str, Any]] = [candidates[0]]
        remaining = candidates[1:]
        target_main = k - 1 if (wildcard_slot and k >= 3 and len(candidates) >= k) else k

        while len(selected) < target_main and remaining:
            seen_fams = {s.get("predicted_family") or s.get("family") for s in selected}
            best_i: int | None = None
            best_obj = -1e9
            for idx, cand in enumerate(remaining):
                max_sim = max(da.cosine_sim(cand[vec_col], s[vec_col]) for s in selected)
                if max_sim >= dup_cos_ceiling:
                    continue
                rel = rrf_scores.get(cand["id"], 0.0) / max_rrf
                qual = _effective_quality(cand)
                min_dist = 1.0 - max_sim
                fam = cand.get("predicted_family") or cand.get("family")
                fam_b = family_novelty_bonus if (fam and fam not in seen_fams) else 0.0
                obj = mmr_lambda * (0.65 * rel + 0.35 * qual) + (1.0 - mmr_lambda) * min_dist + fam_b
                if obj > best_obj:
                    best_obj = obj
                    best_i = idx
            if best_i is None:
                break
            selected.append(remaining.pop(best_i))

        # Mandatory Wildcard slot: farthest relevant high-craft survivor in candidate pool
        if wildcard_slot and len(selected) < k and remaining:
            seen_fams = {s.get("predicted_family") or s.get("family") for s in selected}
            best_i = None
            best_score = -1.0
            for idx, cand in enumerate(remaining):
                max_sim = max(da.cosine_sim(cand[vec_col], s[vec_col]) for s in selected)
                if max_sim >= dup_cos_ceiling:
                    continue
                fam = cand.get("predicted_family") or cand.get("family")
                score = (1.0 - max_sim) + (0.08 if (fam and fam not in seen_fams) else 0.0)
                if score > best_score:
                    best_score = score
                    best_i = idx
            if best_i is not None:
                wc = dict(remaining.pop(best_i))
                wc["is_wildcard"] = True
                selected.append(wc)

        sheet_saved = None
        if sheet_out:
            self._attach_thumbs(tbl, selected)
            hdr = f"Search: {query or str(image_path)} (k={len(selected)}, Vendi={da.compute_vendi_score([r[vec_col] for r in selected]):.2f})"
            sheet_saved = render_search_contact_sheet(selected, sheet_out, header=hdr)

        vendi = da.compute_vendi_score([r[vec_col] for r in selected])
        return {
            "ok": True,
            "query": query,
            "image_query": str(image_path) if image_path else None,
            "away_from_image": str(away_from_image) if away_from_image else None,
            "repel_dropped": repel_dropped,
            "collection": collection,
            "harmony": harmony if near_hex else None,
            "avoid_hex": avoid_list or None,
            "modality": "image_vec" if image_mode else "bm25" if words_only else "text_vec+bm25_rrf",
            "candidate_pool": len(candidates),
            "count": len(selected),
            "vendi_score": vendi,
            "unique_families": len({r.get("predicted_family") or r.get("family") for r in selected}),
            "sheet": sheet_saved,
            **note,
            "hits": [_row_to_public_handle(r, score=rrf_scores.get(r["id"], 0.0) / max_rrf) for r in selected],
        }

    def wildcard(
        self,
        away_from_ids: Sequence[str],
        *,
        k: int = 3,
        kind: str | None = None,
        family: str | None = None,
        sheet_out: str | Path | None = None,
    ) -> dict[str, Any]:
        """Return K highest-craft anti-slop styles at maximum embedding distance from anchor IDs."""
        tbl = self.open_table()
        ids_sql = ", ".join("'" + sid.replace("'", "''") + "'" for sid in away_from_ids)
        anchors = tbl.search().where(f"id IN ({ids_sql})").select(self._select_meta_columns()).limit(len(away_from_ids)).to_list()
        if not anchors:
            raise KeyError(f"None of away_from_ids found in DB: {list(away_from_ids)}")

        where_sql = self._build_where(kind=kind, family=family, anti_slop=True)
        q_all = tbl.search().select(self._select_meta_columns()).limit(max(1, tbl.count_rows()))
        if where_sql:
            q_all = q_all.where(where_sql)
        pool = [r for r in q_all.to_list() if r["id"] not in set(away_from_ids)]
        if not pool:
            return {"ok": True, "count": 0, "wildcards": []}

        selected: list[dict[str, Any]] = []
        anchor_fams = {a.get("predicted_family") or a.get("family") for a in anchors}
        ref_vecs = [a["text_vec"] for a in anchors]
        remaining = list(pool)

        while len(selected) < k and remaining:
            seen_fams = anchor_fams | {s.get("predicted_family") or s.get("family") for s in selected}
            best_i = max(
                range(len(remaining)),
                key=lambda i: (
                    min(da.cosine_dist(remaining[i]["text_vec"], rv) for rv in ref_vecs)
                    + 0.15 * float(remaining[i]["quality_score"])
                    + (0.10 if (remaining[i].get("predicted_family") not in seen_fams) else 0.0)
                ),
            )
            chosen = dict(remaining.pop(best_i))
            chosen["is_wildcard"] = True
            selected.append(chosen)
            ref_vecs.append(chosen["text_vec"])

        sheet_saved = None
        if sheet_out:
            self._attach_thumbs(tbl, selected)
            sheet_saved = render_search_contact_sheet(
                selected, sheet_out, header=f"Wildcards away from {', '.join(away_from_ids)[:48]}"
            )

        return {
            "ok": True,
            "away_from": list(away_from_ids),
            "count": len(selected),
            "vendi_score": da.compute_vendi_score([r["text_vec"] for r in selected]),
            "sheet": sheet_saved,
            "wildcards": [
                {
                    **_row_to_public_handle(r),
                    "min_dist_from_anchors": round(min(da.cosine_dist(r["text_vec"], a["text_vec"]) for a in anchors), 4),
                }
                for r in selected
            ],
        }

    def compile_blueprint(
        self,
        style_id: str,
        *,
        slot_values: dict[str, str] | None = None,
        sref_specs: Sequence[str] | None = None,
        optical_id: str | None = None,
        attach_refs: bool = False,
        nb3_aspect_ratio: str = "3:4",
        nb3_image_size: str = "2K",
        nb3_thinking_level: str = "HIGH",
        nb3_model: str = "gemini-nano-banana-3",
        emit_nb3_payload: str | Path | None = None,
    ) -> dict[str, Any]:
        """Compile a blueprint + chosen slots + orthogonal SREF chord + optical rig (+ optional multimodal NB3 payload)."""
        bp = self.get(style_id)
        slots_schema = bp.get("slots") or {}
        branch_rules = bp.get("branch_rules") or {}
        provided = dict(slot_values or {})
        resolved_slots: dict[str, str] = {}

        for sname, meta in slots_schema.items():
            if sname in provided:
                val = provided[sname]
            elif isinstance(meta, dict) and meta.get("default") is not None:
                val = str(meta["default"])
            elif isinstance(meta, dict) and (meta.get("values") or meta.get("examples")):
                opts = meta.get("values") or meta.get("examples")
                val = str(opts[0])
            elif isinstance(meta, list) and meta:
                val = str(meta[0])
            else:
                continue
            # Validate enum if strict values list exists
            if isinstance(meta, dict) and isinstance(meta.get("values"), list) and meta["values"]:
                allowed = [str(v) for v in meta["values"]]
                if val not in allowed:
                    raise ValueError(f"Slot '{sname}' got '{val}'; expected one of {allowed}")
            resolved_slots[sname] = val
        # Also keep extra user-supplied slots
        for k, v in provided.items():
            resolved_slots.setdefault(k, v)

        def _subst(text: str) -> str:
            out_s = text
            for sk, sv in resolved_slots.items():
                out_s = out_s.replace("{{" + sk + "}}", str(sv))
            return out_s

        # Render template body substituting {{SLOT}} and emitting ONLY the active branch clauses!
        body = _subst(bp["prompt_text"])

        active_branches: list[str] = []
        for slot_k, branches in branch_rules.items():
            if not isinstance(branches, dict):
                continue
            chosen_v = resolved_slots.get(slot_k)
            if chosen_v and chosen_v in branches:
                active_branches.append(_subst(str(branches[chosen_v]).strip()))

        lines = [f"[BLUEPRINT :: {bp['id']}]"]
        if resolved_slots:
            lines.append("PARAMETERS: " + " | ".join(f"{k}={v}" for k, v in resolved_slots.items()))
        lines.append(body)
        for br in active_branches:
            lines.append(br)
        invariants = [_subst(str(x)) for x in (bp.get("invariants") or [])]
        if invariants:
            lines.append("INVARIANTS: " + " ".join(x.rstrip(".") + "." for x in invariants[:3]))

        # Compose optional orthogonal SREF chord directly from LanceDB entries
        sref_chord_meta: list[dict[str, Any]] = []
        palette_hexes = list(bp.get("palette_hexes") or [])
        if sref_specs:
            parsed_specs: list[tuple[str, float, dict[str, Any]]] = []
            for spec in sref_specs:
                if "::" in spec:
                    sid, w_raw = spec.rsplit("::", 1)
                    w = float(w_raw)
                else:
                    sid, w = spec, 1.0
                sdoc = self.get(sid.strip())
                parsed_specs.append((sid.strip(), w, sdoc))
            parsed_specs.sort(key=lambda x: -x[1])
            tot_w = sum(w for _, w, _ in parsed_specs) or 1.0
            roles = [
                ("SURFACE & TEXTURE", "surface_physics"),
                ("LIGHTING & OPTICS", "lighting_geometry"),
                ("CHROMA ACCENT", "chroma_budget"),
            ]
            chord_lines = ["[ORTHOGONAL SREF CHORD]"]
            for idx, (sid, w, sdoc) in enumerate(parsed_specs):
                pct = round(100.0 * w / tot_w)
                rlabel, slot_key = roles[min(idx, len(roles) - 1)]
                ts = sdoc.get("text_sref") or {}
                cue = ts.get(slot_key) or sdoc.get("summary") or ""
                chord_lines.append(f"- {pct}% {rlabel} ({sid}): {cue}")
                sref_chord_meta.append({"id": sid, "weight": w, "share": round(w / tot_w, 3), "role": rlabel})
                for hx in (sdoc.get("palette_hexes") or [])[:2]:
                    if hx not in palette_hexes and len(palette_hexes) < 6:
                        palette_hexes.append(hx)
            lines.append("\n".join(chord_lines))

        # Attach optional optical rig from LanceDB
        optical_meta = None
        if optical_id:
            rig = self.get(optical_id)
            lines.append(f"[OPTICAL RIG :: {rig['id']}] {rig['prompt_text']}")
            optical_meta = {"id": rig["id"], "title": rig["title"]}

        anti_slop = bp.get("anti_slop") or []
        if anti_slop:
            lines.append("AVOID: " + "; ".join(str(x) for x in anti_slop[:4]) + ".")

        compiled_prompt = "\n".join(lines)

        # Optional multimodal Nano Banana 3 Interactions payload with role-scoped reference plates
        attached_refs: list[dict[str, Any]] = []
        nb3_payload: dict[str, Any] | None = None
        nb3_payload_path: str | None = None
        if attach_refs or emit_nb3_payload:
            tbl = self.open_table()
            ref_targets: list[tuple[str, str]] = [
                (m["id"], m["role"]) for m in sref_chord_meta
            ]
            if not ref_targets and bp.get("has_image_vec"):
                ref_targets = [(bp["id"], "MATERIAL & ATMOSPHERE")]

            ref_blocks: list[dict[str, Any]] = []
            ref_directives: list[str] = []
            if ref_targets:
                ids_sql = ", ".join("'" + sid.replace("'", "''") + "'" for sid, _ in ref_targets)
                trows = (
                    tbl.search()
                    .where(f"id IN ({ids_sql})")
                    .select(["id", "thumb_webp"])
                    .limit(len(ref_targets))
                    .to_list()
                )
                tmap = {tr["id"]: tr.get("thumb_webp") or b"" for tr in trows}
                for sid, role in ref_targets:
                    raw_webp = tmap.get(sid, b"")
                    if not raw_webp:
                        continue
                    with Image.open(io.BytesIO(raw_webp)) as tim:
                        rgb = tim.convert("RGB")
                        w, h = rgb.size
                        jbuf = io.BytesIO()
                        rgb.save(jbuf, format="JPEG", quality=90)
                        jbytes = jbuf.getvalue()
                    ref_idx = len(ref_blocks) + 1
                    ref_directives.append(
                        f"Reference plate #{ref_idx} ({sid}) supplies {role} ONLY; ignore its literal depicted subject."
                    )
                    ref_blocks.append({
                        "type": "image",
                        "data": base64.b64encode(jbytes).decode("ascii"),
                        "mime_type": "image/jpeg",
                    })
                    attached_refs.append({
                        "ref_index": ref_idx,
                        "id": sid,
                        "role": role,
                        "mime_type": "image/jpeg",
                        "width": w,
                        "height": h,
                        "bytes": len(jbytes),
                    })

            multimodal_prompt = compiled_prompt
            if ref_directives:
                multimodal_prompt = (
                    "[MULTIMODAL STYLE TRANSFER PROTOCOL]\n"
                    + "\n".join(ref_directives)
                    + "\n\n"
                    + compiled_prompt
                )
            nb3_input: Any = (
                [{"type": "text", "text": multimodal_prompt}, *ref_blocks]
                if ref_blocks
                else multimodal_prompt
            )
            nb3_payload = {
                "model": nb3_model,
                "input": nb3_input,
                "response_modalities": ["image"],
                "generation_config": {"thinking_level": nb3_thinking_level},
                "response_format": {
                    "type": "image",
                    "aspect_ratio": nb3_aspect_ratio,
                    "image_size": nb3_image_size,
                },
            }
            if emit_nb3_payload:
                ep = Path(emit_nb3_payload)
                ep.parent.mkdir(parents=True, exist_ok=True)
                ep.write_text(json.dumps(nb3_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                nb3_payload_path = str(ep)

        out: dict[str, Any] = {
            "ok": True,
            "blueprint_id": bp["id"],
            "resolved_slots": resolved_slots,
            "active_branches_emitted": len(active_branches),
            "unused_branches_pruned": sum(len(b) for b in branch_rules.values() if isinstance(b, dict)) - len(active_branches),
            "sref_chord": sref_chord_meta,
            "optical_rig": optical_meta,
            "palette_hexes": palette_hexes,
            "word_count": len(compiled_prompt.split()),
            "compiled_prompt": compiled_prompt,
        }
        if nb3_payload is not None:
            out["attached_refs"] = attached_refs
            out["nb3_payload_path"] = nb3_payload_path
            out["nb3_payload"] = nb3_payload
        return out

    def verify_transfer(
        self,
        style_id: str,
        *,
        probes: Sequence[str] | None = None,
        backend: str = "gemini",
        model: str = DEFAULT_PROOF_MODEL,
        proof_sheet: str | Path | None = None,
    ) -> dict[str, Any]:
        """Render 2 unrelated probe subjects via Nano Banana 2 Lite to empirically measure style transfer_fidelity."""
        tbl = self.open_table()
        esc = style_id.replace("'", "''")
        hits = (
            tbl.search()
            .where(f"id = '{esc}'")
            .select(self._select_meta_columns(include_thumb=True, include_image_vec=True))
            .limit(1)
            .to_list()
        )
        if not hits:
            raise KeyError(f"Style '{style_id}' not found in {self.db_path}")
        row = hits[0]
        rec = _row_to_full_record(row)
        probe_list = list(probes) if probes and len(probes) >= 2 else list(DEFAULT_TRANSFER_PROBES)
        probe_list = probe_list[:2]

        base_compiled = self.compile_blueprint(style_id)["compiled_prompt"]
        ts = rec.get("text_sref") or {}
        sref_cue = "; ".join(f"{k}: {v}" for k, v in ts.items() if v)

        def _make_probe_prompt(subject: str) -> str:
            parts = [
                f"Render a museum-grade visual plate depicting this exact new subject: {subject}.",
                "Apply ONLY the physical medium, lighting geometry, optics, color palette, and compositional discipline below; ignore any unrelated historical subject matter.",
                base_compiled,
            ]
            if sref_cue and "[ORTHOGONAL SREF CHORD]" not in base_compiled:
                parts.append(f"STYLE GRAMMAR: {sref_cue}")
            return "\n\n".join(parts)

        probe_prompts = [_make_probe_prompt(subj) for subj in probe_list]

        def _run_probe(idx_subj_prompt: tuple[int, str, str]) -> dict[str, Any]:
            idx, subj, pr = idx_subj_prompt
            raw_bytes, lat = render_proof_image(pr, backend=backend, model=model, aspect_ratio="1:1", image_size="1K")
            vec = _pad_vec(da.embed_style_image(raw_bytes, backend=backend, dim=self.dim), self.dim)
            if backend == "local":
                dec = da._local_decide_image(raw_bytes)
            else:
                b64 = da._prepare_jpeg_b64(raw_bytes, max_dim=768, quality=85)
                dec = da.call_decision_model(
                    [
                        {"type": "text", "text": "Evaluate this generated transfer proof plate for tactile craft and absence of AI slop."},
                        {"type": "image", "data": b64, "mime_type": "image/jpeg", "resolution": "medium"},
                    ],
                    da.STYLE_IMAGE_QUESTIONS,
                )
            isc = da.compute_image_quality_score(dec["answers"])
            return {
                "probe_index": idx,
                "subject": subj,
                "latency_s": lat,
                "img_bytes": raw_bytes,
                "image_vec": vec,
                "image_scores": isc,
            }

        with ThreadPoolExecutor(max_workers=2) as ex:
            results = list(ex.map(_run_probe, [(i + 1, probe_list[i], probe_prompts[i]) for i in range(2)]))

        v0, v1 = results[0]["image_vec"], results[1]["image_vec"]
        cross_sim = da.cosine_sim(v0, v1)
        anchor_sim: float | None = None
        if row.get("has_image_vec") and self.comparable(backend):
            anchor_sim = 0.5 * (da.cosine_sim(v0, row["image_vec"]) + da.cosine_sim(v1, row["image_vec"]))

        consistency_raw = (0.5 * cross_sim + 0.5 * anchor_sim) if anchor_sim is not None else cross_sim
        # Map cosine [0.25, 0.88] -> [0.0, 1.0]; penalize near-identical collapse (>0.93 = subject leakage!)
        consistency_score = max(0.0, min(1.0, (consistency_raw - 0.25) / 0.63))
        leakage_penalty = max(0.0, (cross_sim - 0.93) * 4.0)
        mean_vq = 0.5 * (results[0]["image_scores"]["visual_quality_score"] + results[1]["image_scores"]["visual_quality_score"])
        mean_craft = 0.5 * (results[0]["image_scores"]["visual_craft_score"] + results[1]["image_scores"]["visual_craft_score"])
        mean_slop = 0.5 * (results[0]["image_scores"]["p_visual_slop"] + results[1]["image_scores"]["p_visual_slop"])

        transfer_fidelity = round(
            max(0.0, min(1.0, 0.45 * consistency_score + 0.35 * mean_vq + 0.20 * (1.0 - mean_slop) - leakage_penalty)),
            4,
        )

        # Offline probes are stand-ins, so their score says nothing about the style and must not rank it.
        if backend != "local":
            tbl.update(where=f"id = '{esc}'", values={"transfer_fidelity": float(transfer_fidelity)})

        sheet_path = None
        if proof_sheet:
            panels: list[tuple[str, bytes, str]] = []
            orig_thumb = row.get("thumb_webp") or b""
            if orig_thumb:
                panels.append(("Original Plate", orig_thumb, f"family={rec['predicted_family']}"))
            for r in results:
                isc = r["image_scores"]
                panels.append((
                    f"Probe {r['probe_index']}: {r['subject'][:26]}",
                    r["img_bytes"],
                    f"craft={isc['visual_craft_score']:.2f}/4 slop={isc['p_visual_slop']:.3f} ({r['latency_s']}s)",
                ))
            summary_line = (
                f"transfer_fidelity={transfer_fidelity:.3f} | cross_sim={cross_sim:.3f}"
                + (f" | anchor_sim={anchor_sim:.3f}" if anchor_sim is not None else "")
                + f" | mean_craft={mean_craft:.2f}/4 | mean_slop={mean_slop:.3f}"
            )
            sheet_path = render_transfer_proof_sheet(
                rec["title"], rec["id"], panels, proof_sheet, summary_line=summary_line
            )

        return {
            "ok": True,
            "style_id": rec["id"],
            "title": rec["title"],
            "model": model if backend != "local" else None,
            "backend": backend,
            **(PLACEHOLDER if backend == "local" else {}),
            "transfer_fidelity": transfer_fidelity,
            "cross_probe_sim": round(cross_sim, 4),
            "anchor_sim": round(anchor_sim, 4) if anchor_sim is not None else None,
            "leakage_penalty": round(leakage_penalty, 4),
            "mean_visual_craft": round(mean_craft, 4),
            "mean_visual_slop": round(mean_slop, 4),
            "proof_sheet": sheet_path,
            "probes": [
                {
                    "probe_index": r["probe_index"],
                    "subject": r["subject"],
                    "latency_s": r["latency_s"],
                    "visual_craft_score": r["image_scores"]["visual_craft_score"],
                    "p_visual_slop": r["image_scores"]["p_visual_slop"],
                    "visual_quality_score": r["image_scores"]["visual_quality_score"],
                }
                for r in results
            ],
        }

    def check_duplicate(
        self,
        candidate: dict[str, Any],
        *,
        vec_col: str = "text_vec",
        dup_cos_ceiling: float = 0.88,
        gray_zone_low: float = 0.81,
        pair_dup_threshold: float = 0.55,
        backend: str = "gemini",
    ) -> dict[str, Any]:
        """Two-stage dedup against LanceDB: fast ANN ceiling + Gemini Decision 2 gray-zone pairwise arbiter."""
        if not self.has_table():
            return {"is_duplicate": False, "reason": "empty_db"}
        tbl = self.open_table()
        if tbl.count_rows() == 0:
            return {"is_duplicate": False, "reason": "empty_db"}
        q_vec = _pad_vec(candidate.get(vec_col), self.dim)
        if not any(abs(x) > 1e-8 for x in q_vec):
            return {"is_duplicate": False, "reason": "no_vec"}

        cols = ["id", "title", "medium_json", "prompt_text", "slots_json", "has_image_vec"]
        qb = tbl.search(q_vec, vector_column_name=vec_col).metric("cosine").select(cols).limit(3)
        if vec_col == "image_vec":
            qb = qb.where("has_image_vec = true", prefilter=True)
        hits = qb.to_list()
        if not hits:
            return {"is_duplicate": False, "reason": "no_neighbors"}

        top = hits[0]
        if top["id"] == candidate.get("id"):
            if len(hits) < 2:
                return {"is_duplicate": False, "reason": "self_only"}
            top = hits[1]

        sim = 1.0 - float(top.get("_distance", 1.0))
        if sim >= dup_cos_ceiling:
            return {"is_duplicate": True, "stage": "embedding_ceiling", "closest_id": top["id"], "cosine": round(sim, 4)}
        if vec_col == "text_vec" and sim >= gray_zone_low:
            neighbor_doc = {
                "id": top["id"],
                "title": top["title"],
                "medium": json.loads(top.get("medium_json") or "[]"),
                "prompt_text": top.get("prompt_text") or "",
                "slots": json.loads(top.get("slots_json") or "{}"),
            }
            arb = da.evaluate_pair_redundancy(candidate, neighbor_doc, backend=backend)
            if arb["p_duplicate"] >= pair_dup_threshold:
                return {
                    "is_duplicate": True,
                    "stage": "decision2_gray_zone_arbiter",
                    "closest_id": top["id"],
                    "cosine": round(sim, 4),
                    "p_duplicate": arb["p_duplicate"],
                }
            return {
                "is_duplicate": False,
                "stage": "decision2_cleared_gray_zone",
                "closest_id": top["id"],
                "cosine": round(sim, 4),
                "p_duplicate": arb["p_duplicate"],
            }
        return {"is_duplicate": False, "closest_id": top["id"], "cosine": round(sim, 4)}

    def _holds(self, style: dict[str, Any]) -> bool:
        if not self.has_table():
            return False
        where = f"id = '{style['id'].replace(chr(39), chr(39) * 2)}'"
        stored = self.open_table().search().where(where).select(["prompt_text", "collection"]).limit(1).to_list()
        return any(row["prompt_text"] == style["prompt_text"] and row["collection"] == style["collection"] for row in stored)

    def ingest_prompt(
        self,
        raw_prompt: str,
        *,
        backend: str = "gemini",
        distill_model: str = DEFAULT_DISTILL_MODEL,
        thinking_level: str | None = DEFAULT_DISTILL_THINKING_LEVEL,
        source: str = "user-prompt",
        collection: str = "personal",
        max_slop_prob: float = 0.35,
        max_leakage_prob: float = 0.55,
        min_craft_score: float = 2.0,
        dup_cos_ceiling: float = 0.88,
        gray_zone_low: float = 0.81,
    ) -> dict[str, Any]:
        """Distill (via Gemini 4 Helium by default), anti-slop gate, deduplicate, and commit a raw prompt into LanceDB."""
        self.require_comparable(backend)
        # SigLIP only compares. Without a key for the model that describes a prompt, it is taken as it is.
        parser = "local" if backend == "siglip" and not os.environ.get("GEMINI_API_KEY") else backend
        bp = distill_raw_prompt(raw_prompt, backend=parser, model=distill_model, thinking_level=thinking_level)
        bp["source"] = source
        bp["collection"] = collection
        if self._holds(bp):  # writing it again would drop its votes and its picture
            return {"ok": True, "accepted": True, "id": bp["id"], "collection": collection, "stage": "unchanged"}
        ev = da.evaluate_style_text(bp, backend=backend, embed_dim=self.dim)
        bp["scores"] = ev["scores"]
        bp["text_vec"] = ev["text_vec"]

        if not da.passes_anti_slop_gate(
            ev["scores"],
            max_slop_prob=max_slop_prob,
            max_leakage_prob=max_leakage_prob,
            min_craft_score=min_craft_score,
        ):
            return {"ok": False, "accepted": False, "stage": "decision2_anti_slop_gate", "id": bp["id"], "scores": ev["scores"]}

        dup = self.check_duplicate(bp, vec_col="text_vec", dup_cos_ceiling=dup_cos_ceiling, gray_zone_low=gray_zone_low, backend=backend)
        if dup["is_duplicate"]:
            return {"ok": False, "accepted": False, "stage": dup["stage"], "id": bp["id"], "duplicate": dup}

        res = self.upsert([bp])
        return {"ok": True, "accepted": True, "id": bp["id"], "collection": collection, "scores": ev["scores"], "dedup": dup, "db": res}

    def ingest_inbox(
        self,
        inbox_dir: str | Path,
        *,
        collection: str = "personal",
        backend: str = "gemini",
        distill_model: str = DEFAULT_DISTILL_MODEL,
        thinking_level: str | None = DEFAULT_DISTILL_THINKING_LEVEL,
        dup_cos_ceiling: float = 0.88,
    ) -> dict[str, Any]:
        """Walk a personal drop-in folder (.txt/.md prompts, .json X bookmarks, .jpg/.png/.webp plates) and ingest via Helium + Decision-2."""
        root = Path(inbox_dir).expanduser()
        if not root.is_dir():
            raise FileNotFoundError(f"Inbox directory not found: {root}")
        self.require_comparable(backend)

        items: list[dict[str, Any]] = []
        accepted = 0
        rejected = 0

        files = sorted(p for p in root.rglob("*") if p.is_file() and not p.name.startswith("."))
        for fp in files:
            ext = fp.suffix.lower()
            rel = str(fp.relative_to(root))

            if ext in (".txt", ".md"):
                raw = fp.read_text(encoding="utf-8", errors="ignore").strip()
                if len(raw) < 25:
                    rejected += 1
                    items.append({"file": rel, "type": "prompt", "accepted": False, "reason": "too_short"})
                    continue
                res = self.ingest_prompt(
                    raw,
                    backend=backend,
                    distill_model=distill_model,
                    thinking_level=thinking_level,
                    source=f"inbox:{rel}",
                    collection=collection,
                    dup_cos_ceiling=dup_cos_ceiling,
                )
                ok = bool(res.get("accepted"))
                accepted += 1 if ok else 0
                rejected += 0 if ok else 1
                items.append({"file": rel, "type": "prompt", "accepted": ok, "id": res.get("id"), "stage": res.get("stage", "committed")})

            elif ext == ".json":
                try:
                    data = json.loads(fp.read_text(encoding="utf-8", errors="ignore"))
                except Exception as exc:
                    rejected += 1
                    items.append({"file": rel, "type": "bookmark_json", "accepted": False, "reason": f"invalid_json: {exc}"})
                    continue
                entries = data if isinstance(data, list) else (data.get("bookmarks") or data.get("items") or [data])
                for e_idx, entry in enumerate(entries):
                    if isinstance(entry, str):
                        raw_txt = entry
                    elif isinstance(entry, dict):
                        tw = entry.get("tweet") if isinstance(entry.get("tweet"), dict) else {}
                        raw_txt = (
                            entry.get("prompt")
                            or entry.get("full_text")
                            or entry.get("text")
                            or entry.get("content")
                            or tw.get("full_text")
                            or tw.get("text")
                            or ""
                        )
                    else:
                        continue
                    cleaned = _clean_social_bookmark_text(str(raw_txt))
                    if len(cleaned) < 35:
                        rejected += 1
                        items.append({"file": f"{rel}#{e_idx}", "type": "bookmark", "accepted": False, "reason": "too_short_after_clean"})
                        continue
                    res = self.ingest_prompt(
                        cleaned,
                        backend=backend,
                        distill_model=distill_model,
                        thinking_level=thinking_level,
                        source=f"inbox-bookmark:{rel}#{e_idx}",
                        collection=collection,
                        dup_cos_ceiling=dup_cos_ceiling,
                    )
                    ok = bool(res.get("accepted"))
                    accepted += 1 if ok else 0
                    rejected += 0 if ok else 1
                    items.append({
                        "file": f"{rel}#{e_idx}",
                        "type": "bookmark",
                        "accepted": ok,
                        "id": res.get("id"),
                        "stage": res.get("stage", "committed"),
                    })

            elif ext in (".jpg", ".jpeg", ".png", ".webp"):
                try:
                    raw_img = fp.read_bytes()
                    pstats = measure_image_plate(raw_img, thumb_max_dim=320, min_dim=220)
                except Exception as exc:
                    rejected += 1
                    items.append({"file": rel, "type": "image", "accepted": False, "reason": str(exc)})
                    continue

                img_vec = _pad_vec(da.embed_style_image(raw_img, backend=backend, dim=self.dim), self.dim)
                img_dup = self.check_duplicate({"id": f"inbox/{fp.stem}", "image_vec": img_vec}, vec_col="image_vec", dup_cos_ceiling=dup_cos_ceiling, backend=backend)
                if img_dup["is_duplicate"]:
                    rejected += 1
                    items.append({"file": rel, "type": "image", "accepted": False, "stage": img_dup["stage"], "closest_id": img_dup.get("closest_id")})
                    continue

                if backend == "local":
                    dec = da._local_decide_image(raw_img)
                else:
                    b64 = da._prepare_jpeg_b64(raw_img, max_dim=768, quality=85)
                    dec = da.call_decision_model(
                        [
                            {"type": "text", "text": "Evaluate this reference image strictly as an aesthetic style plate."},
                            {"type": "image", "data": b64, "mime_type": "image/jpeg", "resolution": "medium"},
                        ],
                        da.STYLE_IMAGE_QUESTIONS,
                    )
                isc = da.compute_image_quality_score(dec["answers"])
                if isc["p_visual_slop"] > 0.40 or isc["visual_craft_score"] < 2.0:
                    rejected += 1
                    items.append({"file": rel, "type": "image", "accepted": False, "stage": "pixel_anti_slop_gate", "image_scores": isc})
                    continue

                bp = distill_image_to_blueprint(
                    raw_img,
                    pstats,
                    source_hint=fp.stem.replace("_", " ").replace("-", " "),
                    backend=backend,
                    model=distill_model,
                    thinking_level=thinking_level,
                )
                bp.update({
                    "source": f"inbox-image:{rel}",
                    "collection": collection,
                    "license": "Personal Reference (User Inbox)",
                    "palette_hexes": pstats["palette_hexes"],
                    "primary_hex": pstats["primary_hex"],
                    "primary_lab": pstats["primary_lab"],
                    "mean_luma": pstats["mean_luma"],
                    "contrast_std": pstats["contrast_std"],
                    "key_luminance": pstats["key_luminance"],
                    "thumb_webp": pstats["thumb_webp"],
                    "image_vec": img_vec,
                    "image_scores": isc,
                })
                ev = da.evaluate_style_text(bp, backend=backend, embed_dim=self.dim)
                bp["scores"] = ev["scores"]
                bp["text_vec"] = ev["text_vec"]

                if not da.passes_anti_slop_gate(ev["scores"]):
                    rejected += 1
                    items.append({"file": rel, "type": "image", "accepted": False, "stage": "text_anti_slop_gate", "id": bp["id"], "scores": ev["scores"]})
                    continue

                txt_dup = self.check_duplicate(bp, vec_col="text_vec", dup_cos_ceiling=dup_cos_ceiling, backend=backend)
                if txt_dup["is_duplicate"]:
                    rejected += 1
                    items.append({"file": rel, "type": "image", "accepted": False, "stage": txt_dup["stage"], "id": bp["id"], "closest_id": txt_dup.get("closest_id")})
                    continue

                self.upsert([bp])
                accepted += 1
                items.append({"file": rel, "type": "image", "accepted": True, "id": bp["id"], "scores": ev["scores"]})

        return {
            "ok": True,
            "inbox_dir": str(root),
            "collection": collection,
            "scanned_files": len(files),
            "accepted": accepted,
            "rejected": rejected,
            "items": items,
        }

    def stats(self) -> dict[str, Any]:
        tbl = self.open_table()
        n = tbl.count_rows()
        rows = tbl.search().select([
            "id", "kind", "family", "predicted_family", "collection", "source", "license", "key_luminance",
            "p_slop", "p_subject_leakage", "craft_score", "quality_score",
            "elo_rating", "elo_wins", "elo_losses", "transfer_fidelity",
            "has_image_vec", "text_vec",
        ]).limit(max(1, n)).to_list()
        by_kind = Counter(r["kind"] for r in rows)
        by_source = Counter(r["source"] for r in rows)
        by_license = Counter(r.get("license") or "Unknown" for r in rows)
        by_collection = Counter(r.get("collection") or "public-cc0" for r in rows)
        by_family = Counter(r["predicted_family"] or r["family"] for r in rows)
        visual_by_family = Counter((r["predicted_family"] or r["family"]) for r in rows if r.get("has_image_vec"))
        by_key = Counter(r["key_luminance"] for r in rows)

        # Shannon entropy across families
        fam_entropy = 0.0
        for cnt in by_family.values():
            p = cnt / max(1, n)
            fam_entropy -= p * math.log2(p)

        # Deterministic 60-item stratified sample Vendi score (exact Jacobi in <50ms)
        sample_step = max(1, len(rows) // 60)
        sample_vecs = [r["text_vec"] for r in rows[::sample_step][:60]]
        vendi_sample = da.compute_vendi_score(sample_vecs) if len(sample_vecs) >= 2 else 1.0

        verified_tf = [float(r["transfer_fidelity"]) for r in rows if float(r.get("transfer_fidelity", -1.0)) >= 0.0]
        elo_voted = [r for r in rows if int(r.get("elo_wins", 0)) + int(r.get("elo_losses", 0)) > 0]

        try:
            idx_names = [getattr(ix, "name", str(ix)) for ix in tbl.list_indices()]
        except Exception:
            idx_names = []

        disk_bytes = sum(f.stat().st_size for f in self.db_path.rglob("*") if f.is_file())
        return {
            "ok": True,
            "db_path": str(self.db_path),
            "table": TABLE_NAME,
            "version": tbl.version,
            "total_styles": n,
            "with_image_vec_and_thumb": sum(1 for r in rows if r["has_image_vec"]),
            "verified_transfer_count": len(verified_tf),
            "mean_transfer_fidelity": round(statistics.fmean(verified_tf), 4) if verified_tf else None,
            "elo_rated_count": len(elo_voted),
            "disk_mb": round(disk_bytes / (1024 * 1024), 2),
            "indices": idx_names,
            "by_kind": dict(by_kind.most_common()),
            "by_collection": dict(by_collection.most_common()),
            "by_source": dict(by_source.most_common()),
            "by_license": dict(by_license.most_common()),
            "by_family": dict(by_family.most_common()),
            "visual_by_family": dict(visual_by_family.most_common()),
            "by_key_luminance": dict(by_key.most_common()),
            "family_entropy_bits": round(fam_entropy, 3),
            "sample60_vendi_score": vendi_sample,
            "mean_quality_score": round(statistics.fmean(float(r["quality_score"]) for r in rows), 4) if rows else 0.0,
            "mean_p_slop": round(statistics.fmean(float(r["p_slop"]) for r in rows), 4) if rows else 0.0,
            "mean_craft_score": round(statistics.fmean(float(r["craft_score"]) for r in rows), 4) if rows else 0.0,
        }


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------


def _parse_kv(items: Sequence[str] | None) -> dict[str, str]:
    out: dict[str, str] = {}
    for raw in items or ():
        if "=" not in raw:
            raise ValueError(f"Expected KEY=VALUE for --set, got '{raw}'")
        k, v = raw.split("=", 1)
        out[k.strip()] = v.strip()
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="dstack_aesthetics_db.py",
        description="LanceDB multimodal Aesthetics DB — hybrid RRF search, Elo, repulsion, transfer-verify, compilation & inbox.",
    )
    ap.add_argument("--db", default=None, help="Path to LanceDB directory (default: $DSTACK_AESTHETICS_DB or ~/.dstack/aesthetics.lance).")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_search = sub.add_parser("search", help="Hybrid RRF search with Lab harmony, competitive repulsion, Elo, anti-slop MMR, and contact sheet.")
    p_search.add_argument("query", nargs="?", default=None, help="Natural language style/mechanic query.")
    p_search.add_argument("--image", default=None, help="Optional reference image path for pure image_vec visual search.")
    p_search.add_argument("--kind", default=None)
    p_search.add_argument("--family", default=None)
    p_search.add_argument("--collection", default=None, help="Filter by collection namespace (e.g. public-cc0, personal).")
    p_search.add_argument("--key", dest="key_luminance", choices=("low-key", "mid", "high-key"), default=None)
    p_search.add_argument("--near-hex", default=None, help="Filter by CIE Lab proximity to brand hex (e.g. #C84B31).")
    p_search.add_argument("--harmony", choices=("none", "complementary", "split-complementary", "analogous"), default="none")
    p_search.add_argument("--max-de", type=float, default=24.0)
    p_search.add_argument("--avoid-hex", default=None, help="Comma-separated competitor hex colors to repel (e.g. #1DA1F2,#FF00FF).")
    p_search.add_argument("--min-avoid-de", type=float, default=22.0)
    p_search.add_argument("--away-from-image", default=None, help="Competitor image path to visually repel via image_vec.")
    p_search.add_argument("--repel-ceiling", type=float, default=0.78)
    p_search.add_argument("--visual-only", action="store_true", help="Restrict results to styles with visual thumbnails & image_vec.")
    p_search.add_argument("--k", type=int, default=6)
    p_search.add_argument("--no-anti-slop", action="store_true")
    p_search.add_argument("--no-wildcard", action="store_true")
    p_search.add_argument("--sheet", default=None, help="Output JPEG path for lazy-loaded visual contact sheet.")
    p_search.add_argument("--backend", choices=("local", "siglip", "gemini"), default="gemini")

    p_get = sub.add_parser("get", help="Fetch full structured schema for one style ID.")
    p_get.add_argument("style_id")

    p_wc = sub.add_parser("wildcard", help="Find K anti-slop styles at maximum distance from anchor IDs.")
    p_wc.add_argument("--away-from", required=True, help="Comma-separated style IDs to diverge from.")
    p_wc.add_argument("--k", type=int, default=3)
    p_wc.add_argument("--kind", default=None)
    p_wc.add_argument("--family", default=None)
    p_wc.add_argument("--sheet", default=None)

    p_vote = sub.add_parser("vote", help="Record a blind A/B or multi-way taste verdict to update persistent Elo ratings.")
    p_vote.add_argument("--winner", required=True, help="Winning style ID.")
    p_vote.add_argument("--losers", required=True, help="Comma-separated losing style IDs.")
    p_vote.add_argument("--k-factor", type=float, default=32.0)

    p_comp = sub.add_parser("compile", help="Compile a blueprint + slots + SREF chord + optical rig (+ optional multimodal NB3 payload).")
    p_comp.add_argument("style_id")
    p_comp.add_argument("--set", dest="sets", action="append", help="Slot assignment KEY=VALUE (repeatable).")
    p_comp.add_argument("--sref", dest="srefs", action="append", help="Orthogonal SREF ID or ID::weight (repeatable).")
    p_comp.add_argument("--optical", default=None, help="Optional optical_rig style ID.")
    p_comp.add_argument("--attach-refs", action="store_true", help="Attach base64 JPEG reference plates from LanceDB into an NB3 payload.")
    p_comp.add_argument("--emit-nb3-payload", default=None, help="Write ready-to-POST Nano Banana 3 Interactions JSON payload to path.")
    p_comp.add_argument("--aspect", default="3:4", help="NB3 aspect ratio (default: 3:4).")
    p_comp.add_argument("--size", default="2K", help="NB3 image size (default: 2K).")
    p_comp.add_argument("--thinking", default="HIGH", choices=("MINIMAL", "LOW", "MEDIUM", "HIGH"))
    p_comp.add_argument("--out", default=None, help="Optional path to save compiled JSON.")

    p_vt = sub.add_parser("verify-transfer", help="Render 2 unrelated 1K probes via NB2-Lite and persist empirical transfer_fidelity.")
    p_vt.add_argument("style_id")
    p_vt.add_argument("--probe", action="append", default=None, help="Custom probe subject (specify twice to override defaults).")
    p_vt.add_argument("--model", default=DEFAULT_PROOF_MODEL)
    p_vt.add_argument("--proof-sheet", default=None, help="Optional JPEG path for Original vs Probe 1 vs Probe 2 sheet.")
    p_vt.add_argument("--backend", choices=("local", "siglip", "gemini"), default="gemini")

    p_ing = sub.add_parser("ingest-prompt", help="Distill (via Gemini 4 Helium), gate, deduplicate, and ingest a raw Nano Banana prompt.")
    p_ing.add_argument("prompt_file", help="Path to prompt text file (or '-' for stdin).")
    p_ing.add_argument("--source", default="user-prompt")
    p_ing.add_argument("--collection", default="personal")
    p_ing.add_argument("--distill-model", default=DEFAULT_DISTILL_MODEL)
    p_ing.add_argument("--thinking-level", default=DEFAULT_DISTILL_THINKING_LEVEL, choices=("MINIMAL", "LOW", "MEDIUM", "HIGH", "NONE"))
    p_ing.add_argument("--backend", choices=("local", "siglip", "gemini"), default="gemini")

    p_inb = sub.add_parser("ingest-inbox", help="Ingest a personal drop-in folder (.txt/.md, X bookmark .json, .jpg/.png/.webp plates).")
    p_inb.add_argument("inbox_dir")
    p_inb.add_argument("--collection", default="personal")
    p_inb.add_argument("--distill-model", default=DEFAULT_DISTILL_MODEL)
    p_inb.add_argument("--thinking-level", default=DEFAULT_DISTILL_THINKING_LEVEL, choices=("MINIMAL", "LOW", "MEDIUM", "HIGH", "NONE"))
    p_inb.add_argument("--backend", choices=("local", "siglip", "gemini"), default="gemini")

    p_opt = sub.add_parser("optimize", help="Build FTS, scalar BTree/Bitmap, and IVF_HNSW_SQ vector ANN indexes and compact fragments.")
    p_opt.add_argument("--min-rows-ann", type=int, default=256)
    p_opt.add_argument("--no-compact", action="store_true")

    sub.add_parser("stats", help="Print DB telemetry, license provenance, collection/family counts, Elo/transfer metrics, and disk footprint.")

    args = ap.parse_args(argv)
    db = AestheticsDB(args.db)

    if args.cmd == "search":
        res = db.search(
            args.query,
            image_path=args.image,
            kind=args.kind,
            family=args.family,
            collection=args.collection,
            key_luminance=args.key_luminance,
            near_hex=args.near_hex,
            harmony=args.harmony,
            max_de=args.max_de,
            avoid_hex=args.avoid_hex,
            min_avoid_de=args.min_avoid_de,
            away_from_image=args.away_from_image,
            repel_ceiling=args.repel_ceiling,
            require_visual=args.visual_only,
            k=args.k,
            anti_slop=not args.no_anti_slop,
            wildcard_slot=not args.no_wildcard,
            backend=args.backend,
            sheet_out=args.sheet,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "get":
        print(json.dumps({"ok": True, "record": db.get(args.style_id)}, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "wildcard":
        anchors = [x.strip() for x in args.away_from.split(",") if x.strip()]
        res = db.wildcard(anchors, k=args.k, kind=args.kind, family=args.family, sheet_out=args.sheet)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "vote":
        losers = [x.strip() for x in args.losers.split(",") if x.strip()]
        res = db.record_vote(args.winner, losers, k_factor=args.k_factor)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "compile":
        res = db.compile_blueprint(
            args.style_id,
            slot_values=_parse_kv(args.sets),
            sref_specs=args.srefs,
            optical_id=args.optical,
            attach_refs=args.attach_refs,
            nb3_aspect_ratio=args.aspect,
            nb3_image_size=args.size,
            nb3_thinking_level=args.thinking,
            emit_nb3_payload=args.emit_nb3_payload,
        )
        if args.out:
            Path(args.out).write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        # Keep stdout concise by omitting huge inline base64 payload when written to file
        stdout_res = dict(res)
        if "nb3_payload" in stdout_res:
            stdout_res["nb3_payload_ready"] = True
            stdout_res.pop("nb3_payload", None)
        print(json.dumps(stdout_res, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "verify-transfer":
        res = db.verify_transfer(
            args.style_id,
            probes=args.probe,
            backend=args.backend,
            model=args.model,
            proof_sheet=args.proof_sheet,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "ingest-prompt":
        raw = sys.stdin.read() if args.prompt_file == "-" else Path(args.prompt_file).read_text(encoding="utf-8")
        res = db.ingest_prompt(
            raw,
            backend=args.backend,
            distill_model=args.distill_model,
            thinking_level=None if args.thinking_level == "NONE" else args.thinking_level,
            source=args.source,
            collection=args.collection,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res.get("accepted") else 1

    if args.cmd == "ingest-inbox":
        res = db.ingest_inbox(
            args.inbox_dir,
            collection=args.collection,
            backend=args.backend,
            distill_model=args.distill_model,
            thinking_level=None if args.thinking_level == "NONE" else args.thinking_level,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "optimize":
        res = db.ensure_indexes(min_rows_for_ann=args.min_rows_ann, compact=not args.no_compact)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "stats":
        print(json.dumps(db.stats(), indent=2, ensure_ascii=False))
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
