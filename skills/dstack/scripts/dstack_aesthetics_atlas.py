#!/usr/bin/env python3
"""Interactive 2D Visual Taste-Space Atlas generator for AestheticsDB.

Projects all ``text_vec`` and ``image_vec`` embeddings in LanceDB into a smooth 2D
PCA + anti-overlap layout and emits a single self-contained, zero-CDN HTML5 Canvas
interactive moodboard featuring:
- Dual projection toggle: Text Taste Space (``text_vec``) vs Visual Pixel Space (``image_vec``)
- Smooth 60fps pan/zoom with embedded WebP thumbnails & CIE Lab palette swatch nodes
- Live search + Family / Collection / Kind / Luminance / Visual-only / Verified-Transfer filters
- Click-to-inspect specimen drawer (scores, Elo, transfer fidelity, license, prompt, Text-SREF)
- Live Blueprint + Weighted Orthogonal SREF Chord Compiler with 1-click CLI & Prompt copy
- Instant "Fly to Wildcard" farthest-neighbor jump from any selected style
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import math
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from PIL import Image

try:
    import numpy as np
except ImportError:  # pragma: no cover
    np = None  # type: ignore[assignment]

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import dstack_aesthetics_db as ddb  # noqa: E402

FAMILY_COLORS: dict[str, str] = {
    "spatial_optical_type": "#C84B31",
    "editorial_grid": "#0E44B8",
    "architectural_technical": "#2A6F68",
    "material_craft_3d": "#A86A28",
    "photographic_darkroom": "#3D405B",
    "printmaking_archival": "#8C3B5E",
    "packaging_industrial": "#2F7D4E",
    "scientific_cartographic": "#1E6B8A",
    "cinematic_lighting": "#B5461B",
    "motion_illustration": "#6B4E9B",
    "other": "#6E6A63",
}


def _project_2d(vectors: list[list[float]], *, spread_iters: int = 10) -> list[tuple[float, float]]:
    """Deterministic 2D PCA projection normalized to [-1, 1] with mild anti-overlap repulsion."""
    n = len(vectors)
    if n == 0:
        return []
    if n == 1:
        return [(0.0, 0.0)]

    if np is not None:
        mat = np.asarray(vectors, dtype=np.float32)
        mean = mat.mean(axis=0, keepdims=True)
        centered = mat - mean
        # Fast Gram / SVD projection (handles both N < D and N >= D cleanly)
        try:
            u, s, _vt = np.linalg.svd(centered, full_matrices=False)
            k = min(2, u.shape[1])
            coords = u[:, :k] * s[:k]
            if k < 2:
                coords = np.hstack([coords, np.zeros((n, 2 - k), dtype=np.float32)])
        except Exception:
            coords = np.zeros((n, 2), dtype=np.float32)
            for i in range(n):
                ang = (2.0 * math.pi * i) / max(1, n)
                coords[i, 0] = math.cos(ang)
                coords[i, 1] = math.sin(ang)

        # Normalize to [-0.92, 0.92] preserving aspect
        for ax in (0, 1):
            span = float(np.max(np.abs(coords[:, ax]))) or 1.0
            coords[:, ax] = (coords[:, ax] / span) * 0.90

        # Light vectorized collision softening so nearby thumbnails remain readable
        if spread_iters > 0 and n <= 2500:
            min_d = max(0.032, min(0.11, 1.35 / math.sqrt(max(4, n))))
            for _ in range(spread_iters):
                dx = coords[:, 0:1] - coords[:, 0:1].T
                dy = coords[:, 1:2] - coords[:, 1:2].T
                dist2 = dx * dx + dy * dy + 1e-6
                dist = np.sqrt(dist2)
                mask = (dist < min_d) & (dist > 1e-4)
                if not np.any(mask):
                    break
                push = np.where(mask, (min_d - dist) / (dist * 3.8), 0.0)
                coords[:, 0] += np.sum(dx * push, axis=1)
                coords[:, 1] += np.sum(dy * push, axis=1)
                for ax in (0, 1):
                    span = float(np.max(np.abs(coords[:, ax]))) or 1.0
                    if span > 0.96:
                        coords[:, ax] = (coords[:, ax] / span) * 0.94

        return [(round(float(coords[i, 0]), 4), round(float(coords[i, 1]), 4)) for i in range(n)]

    # Pure Python fallback if numpy is absent
    pts: list[tuple[float, float]] = []
    for i, v in enumerate(vectors):
        x = sum(v[j] for j in range(0, len(v), 2))
        y = sum(v[j] for j in range(1, len(v), 2))
        pts.append((x, y))
    mx = max(abs(p[0]) for p in pts) or 1.0
    my = max(abs(p[1]) for p in pts) or 1.0
    return [(round(0.9 * p[0] / mx, 4), round(0.9 * p[1] / my, 4)) for p in pts]


def _shrink_thumb_b64(raw_webp: bytes, *, max_dim: int = 128, quality: int = 72) -> str:
    if not raw_webp:
        return ""
    try:
        with Image.open(io.BytesIO(raw_webp)) as im:
            rgb = im.convert("RGB")
            rgb.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            rgb.save(buf, format="WEBP", quality=quality)
            return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:
        return ""


def build_taste_atlas(
    *,
    db_path: str | Path | None = None,
    out_html: str | Path,
    title: str = "dstack AestheticsDB — 2D Visual Taste-Space Atlas",
    max_items: int = 2000,
    thumb_dim: int = 128,
) -> dict[str, Any]:
    """Read LanceDB styles, compute 2D text & visual projections, and write a self-contained HTML5 Atlas."""
    db = ddb.AestheticsDB(db_path)
    tbl = db.open_table()
    n_total = tbl.count_rows()
    cols = db._select_meta_columns(include_thumb=True, include_image_vec=True)
    rows = tbl.search().select(cols).limit(min(max_items, max(1, n_total))).to_list()
    if not rows:
        raise ValueError(f"AestheticsDB at {db.db_path} has 0 styles to project.")

    # Compute 2D coordinates in Text Taste Space (all styles)
    text_coords = _project_2d([r["text_vec"] for r in rows], spread_iters=10)

    # Compute 2D coordinates in Visual Pixel Space (only visual styles, mapped back to full array)
    vis_indices = [i for i, r in enumerate(rows) if r.get("has_image_vec")]
    vis_coords_map: dict[int, tuple[float, float]] = {}
    if len(vis_indices) >= 2:
        vis_proj = _project_2d([rows[i]["image_vec"] for i in vis_indices], spread_iters=10)
        for idx, pt in zip(vis_indices, vis_proj):
            vis_coords_map[idx] = pt
    elif len(vis_indices) == 1:
        vis_coords_map[vis_indices[0]] = (0.0, 0.0)

    nodes: list[dict[str, Any]] = []
    fam_counts: Counter[str] = Counter()
    col_counts: Counter[str] = Counter()
    kind_counts: Counter[str] = Counter()

    for i, r in enumerate(rows):
        fam = r.get("predicted_family") or r.get("family") or "other"
        col = r.get("collection") or "public-cc0"
        kind = r.get("kind") or "sref"
        fam_counts[fam] += 1
        col_counts[col] += 1
        kind_counts[kind] += 1

        tx, ty = text_coords[i]
        vx, vy = vis_coords_map.get(i, (tx, ty))
        thumb_uri = _shrink_thumb_b64(r.get("thumb_webp") or b"", max_dim=thumb_dim)
        palette = json.loads(r.get("palette_hexes_json") or "[]")[:5]
        text_sref = json.loads(r.get("text_sref_json") or "{}")
        slots = list(json.loads(r.get("slots_json") or "{}").keys())
        medium = json.loads(r.get("medium_json") or "[]")[:4]
        lineage = json.loads(r.get("lineage_json") or "[]")[:4]
        invariants = json.loads(r.get("invariants_json") or "[]")[:3]
        anti_slop = json.loads(r.get("anti_slop_json") or "[]")[:3]

        nodes.append({
            "id": r["id"],
            "title": r["title"],
            "kind": kind,
            "family": fam,
            "color": FAMILY_COLORS.get(fam, FAMILY_COLORS["other"]),
            "collection": col,
            "source": r.get("source") or "",
            "license": r.get("license") or "",
            "key": r.get("key_luminance") or "mid",
            "summary": (r.get("summary") or "")[:200],
            "prompt": (r.get("prompt_text") or "")[:520],
            "slots": slots,
            "medium": medium,
            "lineage": lineage,
            "invariants": invariants,
            "anti_slop": anti_slop,
            "text_sref": text_sref if isinstance(text_sref, dict) else {},
            "palette": palette,
            "primary_hex": r.get("primary_hex") or (palette[0] if palette else "#8E8A82"),
            "quality": round(float(r.get("quality_score", 0.0)), 3),
            "craft": round(float(r.get("craft_score", 0.0)), 2),
            "p_slop": round(float(r.get("p_slop", 0.0)), 3),
            "elo": round(float(r.get("elo_rating", 1500.0)), 1),
            "elo_wins": int(r.get("elo_wins", 0)),
            "elo_losses": int(r.get("elo_losses", 0)),
            "transfer_fidelity": round(float(r.get("transfer_fidelity", -1.0)), 3),
            "has_visual": bool(r.get("has_image_vec")),
            "tx": tx,
            "ty": ty,
            "vx": vx,
            "vy": vy,
            "thumb": thumb_uri,
        })

    payload = {
        "title": title,
        "db_path": str(db.db_path),
        "total": len(nodes),
        "visual_count": len(vis_indices),
        "verified_count": sum(1 for nd in nodes if nd["transfer_fidelity"] >= 0.0),
        "families": [{"id": f, "count": c, "color": FAMILY_COLORS.get(f, "#6E6A63")} for f, c in fam_counts.most_common()],
        "collections": dict(col_counts.most_common()),
        "kinds": dict(kind_counts.most_common()),
        "nodes": nodes,
    }
    safe_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")

    html = _ATLAS_HTML_TEMPLATE.replace("__ATLAS_TITLE__", title).replace("__ATLAS_DATA_JSON__", safe_json)
    out = Path(out_html)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")

    return {
        "ok": True,
        "out_html": str(out),
        "bytes": out.stat().st_size,
        "mb": round(out.stat().st_size / (1024 * 1024), 2),
        "total_nodes": len(nodes),
        "visual_nodes": len(vis_indices),
        "verified_transfer_nodes": payload["verified_count"],
        "families": len(fam_counts),
    }


_ATLAS_HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />
<title>__ATLAS_TITLE__</title>
<style>
:root {
  --bg: #F4F0E8;
  --panel: #FAF7F1;
  --card: #FFFFFF;
  --ink: #161513;
  --ink-muted: #57534C;
  --rule: #DDD6C9;
  --accent: #C84B31;
  --cobalt: #0E44B8;
  --forest: #246846;
  --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  --sans: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  --serif: Georgia, "Iowan Old Style", "Palatino Linotype", serif;
  --target-size: 28px;
}
@media (pointer: coarse) {
  :root { --target-size: 44px; }
}
* { box-sizing: border-box; }
html, body {
  margin: 0;
  padding: 0;
  width: 100%;
  height: 100%;
  background: var(--bg);
  color: var(--ink);
  font-family: var(--sans);
  overflow-wrap: break-word;
  -webkit-text-size-adjust: 100%;
}
h1, h2, h3 { text-wrap: balance; }
p, li { text-wrap: pretty; }
:where(button, input, select, textarea, a, [tabindex]):focus-visible {
  outline: 2px solid var(--cobalt);
  outline-offset: 2px;
}
.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
  border: 0;
}

.app {
  display: grid;
  grid-template-rows: minmax(58px, auto) minmax(0, 1fr);
  grid-template-columns: 268px minmax(0, 1fr) 340px;
  height: 100dvh;
  width: 100%;
  overflow: hidden;
}
header {
  grid-column: 1 / -1;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  min-block-size: 58px;
  padding: max(6px, env(safe-area-inset-top, 0px)) max(18px, env(safe-area-inset-right, 0px)) 6px max(18px, env(safe-area-inset-left, 0px));
  background: var(--panel);
  border-bottom: 1px solid var(--rule);
  z-index: 10;
}
.brand { display: flex; align-items: center; gap: 10px; min-width: 0; flex: 1 1 auto; }
.brand h1 {
  margin: 0;
  font-family: var(--serif);
  font-size: clamp(0.95rem, 0.85rem + 0.5vw, 1.125rem);
  font-weight: 600;
  letter-spacing: -0.01em;
  line-height: 1.2;
}
.lbl-short { display: none; }
.brand .badge {
  font-family: var(--mono);
  font-size: 11px;
  color: var(--ink-muted);
  background: #EAE3D5;
  padding: 3px 8px;
  border-radius: 999px;
  white-space: nowrap;
  flex-shrink: 0;
}
.head-controls { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; flex-shrink: 0; }
.seg {
  display: inline-flex;
  background: #E9E2D4;
  border-radius: 8px;
  padding: 2px;
  border: 1px solid var(--rule);
}
.seg button {
  border: 0;
  background: transparent;
  color: var(--ink-muted);
  font-size: 12px;
  font-weight: 600;
  min-block-size: max(30px, var(--target-size));
  padding: 4px 10px;
  border-radius: 6px;
  cursor: pointer;
  white-space: nowrap;
}
.seg button.active {
  background: var(--card);
  color: var(--ink);
  box-shadow: 0 1px 2px rgba(0,0,0,0.08);
}
.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  border: 1px solid var(--rule);
  background: var(--card);
  color: var(--ink);
  font-size: 12px;
  font-weight: 600;
  min-block-size: max(32px, var(--target-size));
  min-inline-size: var(--target-size);
  padding: 6px 10px;
  border-radius: 7px;
  cursor: pointer;
  white-space: nowrap;
  text-decoration: none;
}
.btn:hover { border-color: var(--ink); }
.btn.primary { background: var(--cobalt); color: #fff; border-color: var(--cobalt); }
.btn.primary:hover { background: #0A3490; }
.btn.accent { background: var(--accent); color: #fff; border-color: var(--accent); }
.btn.accent:hover { background: #A93A23; }
.btn.ghost { background: transparent; }

aside.left, aside.right {
  background: var(--panel);
  overflow-y: auto;
  overflow-x: hidden;
  min-height: 0;
  min-width: 0;
  padding: 14px;
  overscroll-behavior: contain;
  -webkit-overflow-scrolling: touch;
}
aside.left { border-right: 1px solid var(--rule); }
aside.right { border-left: 1px solid var(--rule); display: flex; flex-direction: column; gap: 14px; }

.section-lbl {
  font-family: var(--mono);
  font-size: 10.5px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--ink-muted);
  margin: 12px 0 6px;
  font-weight: 700;
}
.section-lbl:first-child { margin-top: 0; }
input[type="search"], select {
  width: 100%;
  min-block-size: max(36px, var(--target-size));
  padding: 8px 10px;
  border-radius: 7px;
  border: 1px solid var(--rule);
  background: var(--card);
  color: var(--ink);
  font-size: 13px;
  outline: none;
}
input[type="search"]:focus, select:focus { border-color: var(--cobalt); }

.check-row {
  display: flex;
  align-items: center;
  gap: 8px;
  min-block-size: max(28px, var(--target-size));
  font-size: 12.5px;
  margin: 2px 0;
  cursor: pointer;
}
.check-row input[type="checkbox"] {
  width: 16px;
  height: 16px;
  accent-color: var(--cobalt);
  flex-shrink: 0;
  cursor: pointer;
}
.fam-list { display: flex; flex-direction: column; gap: 4px; }
.fam-chip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  min-block-size: max(30px, var(--target-size));
  padding: 5px 8px;
  border-radius: 7px;
  border: 1px solid transparent;
  background: transparent;
  cursor: pointer;
  font-size: 12px;
  text-align: left;
  color: var(--ink);
  width: 100%;
}
.fam-chip:hover { background: #ECE5D8; }
.fam-chip.active { background: var(--card); border-color: var(--ink); font-weight: 600; }
.fam-chip .dot { width: 9px; height: 9px; border-radius: 50%; flex-shrink: 0; }
.fam-chip .name { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.fam-chip .cnt { font-family: var(--mono); font-size: 11px; color: var(--ink-muted); }

main.stage {
  position: relative;
  overflow: hidden;
  min-height: 0;
  min-width: 0;
  background: #EFEAE0;
  background-image: radial-gradient(#D5CEC0 1px, transparent 1px);
  background-size: 24px 24px;
}
canvas#atlas {
  width: 100%;
  height: 100%;
  display: block;
  cursor: grab;
  touch-action: none;
  user-select: none;
  -webkit-user-select: none;
}
canvas#atlas.dragging { cursor: grabbing; }

.canvas-rail {
  position: absolute;
  top: 12px;
  right: 12px;
  z-index: 15;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.rail-btn {
  width: max(36px, var(--target-size));
  height: max(36px, var(--target-size));
  padding: 0;
  border-radius: 10px;
  border: 1px solid var(--rule);
  background: rgba(250, 247, 241, 0.94);
  color: var(--ink);
  font-size: 15px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  box-shadow: 0 2px 10px rgba(22, 21, 19, 0.10);
  backdrop-filter: blur(6px);
}
.rail-btn:hover { border-color: var(--ink); background: var(--card); }
.rail-btn.accent {
  background: var(--accent);
  color: #fff;
  border-color: var(--accent);
}
.rail-btn.accent:hover { background: #A93A23; border-color: #A93A23; }
.rail-btn .rail-txt { font-family: var(--mono); font-size: 11px; font-weight: 700; letter-spacing: 0.02em; }

.hud-bottom {
  position: absolute;
  left: 14px;
  bottom: 14px;
  z-index: 12;
  display: flex;
  align-items: center;
  gap: 8px;
  max-width: calc(100% - 28px);
  background: rgba(250, 247, 241, 0.94);
  border: 1px solid var(--rule);
  border-radius: 8px;
  padding: 6px 10px;
  font-family: var(--mono);
  font-size: 11px;
  color: var(--ink-muted);
  backdrop-filter: blur(4px);
  pointer-events: none;
}
.hover-tip {
  position: absolute;
  pointer-events: none;
  display: none;
  z-index: 20;
  max-width: 260px;
  background: rgba(22, 21, 19, 0.94);
  color: #FAF7F1;
  border-radius: 8px;
  padding: 8px 10px;
  font-size: 12px;
  box-shadow: 0 8px 24px rgba(0,0,0,0.22);
}
.hover-tip strong { display: block; font-size: 12.5px; margin-bottom: 2px; }
.hover-tip .meta { font-family: var(--mono); font-size: 10.5px; color: #CFC8BC; }

.card {
  background: var(--card);
  border: 1px solid var(--rule);
  border-radius: 10px;
  padding: 12px;
}
.preview-box {
  width: 100%;
  aspect-ratio: 16 / 10;
  max-height: 180px;
  border-radius: 7px;
  overflow: hidden;
  background: #E9E2D4;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 10px;
  position: relative;
}
.preview-box img { width: 100%; height: 100%; object-fit: cover; display: block; }
.swatch-strip { display: flex; gap: 4px; margin: 8px 0; }
.swatch {
  flex: 1;
  min-height: max(24px, calc(var(--target-size) * 0.85));
  border-radius: 5px;
  border: 1px solid rgba(0,0,0,0.14);
  cursor: pointer;
  padding: 0;
  position: relative;
}
.stat-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 6px;
  margin: 8px 0;
}
.stat-cell {
  background: var(--panel);
  border: 1px solid var(--rule);
  border-radius: 6px;
  padding: 6px;
  text-align: center;
}
.stat-cell span { display: block; font-family: var(--mono); font-size: 9.5px; color: var(--ink-muted); text-transform: uppercase; }
.stat-cell strong { font-family: var(--mono); font-size: 12.5px; color: var(--ink); }
.prompt-box {
  font-family: var(--mono);
  font-size: 11px;
  line-height: 1.45;
  background: #1A1917;
  color: #EDE8DF;
  border-radius: 7px;
  padding: 10px;
  max-height: 160px;
  overflow-y: auto;
  white-space: pre-wrap;
  word-break: break-word;
  overflow-wrap: anywhere;
}
.chord-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 0;
  border-bottom: 1px solid var(--rule);
  font-size: 12px;
}
.chord-row:last-child { border-bottom: 0; }
.chord-row input[type="range"] { width: 82px; accent-color: var(--cobalt); }
.btn-row { display: flex; gap: 6px; flex-wrap: wrap; margin-top: 8px; }
.pill {
  display: inline-block;
  font-family: var(--mono);
  font-size: 10px;
  padding: 2px 6px;
  border-radius: 4px;
  background: #ECE5D8;
  color: var(--ink);
  margin: 0 4px 4px 0;
}
.pill.good { background: #D9F0E3; color: #165234; }

.mobile-only { display: none; }
.mobile-backdrop { display: none; }
.mobile-peek { display: none; }
.mobile-dock { display: none; }

/* Toast notification banner */
.toast-region {
  position: fixed;
  top: max(66px, calc(env(safe-area-inset-top, 0px) + 60px));
  left: 50%;
  transform: translateX(-50%);
  z-index: 80;
  pointer-events: none;
  max-width: min(92%, 420px);
}
.toast {
  background: #161513;
  color: #FAF7F1;
  border: 1px solid rgba(255,255,255,0.14);
  border-radius: 999px;
  padding: 9px 16px;
  font-family: var(--mono);
  font-size: 12px;
  font-weight: 600;
  box-shadow: 0 10px 28px rgba(0,0,0,0.26);
  opacity: 0;
  transform: translateY(-8px);
  transition: opacity 0.18s ease, transform 0.18s ease;
  text-align: center;
}
.toast.show {
  opacity: 1;
  transform: translateY(0);
}
.toast.error {
  background: #8B2616;
}
@media (prefers-reduced-motion: reduce) {
  .toast { transition: none; }
}

@media (max-width: 1080px) and (min-width: 901px) {
  .app { grid-template-columns: 220px minmax(0, 1fr) 290px; }
}

@media (max-width: 900px) {
  .desktop-only { display: none !important; }
  .mobile-only { display: flex; }
  .lbl-full {
    position: absolute;
    width: 1px;
    height: 1px;
    padding: 0;
    margin: -1px;
    overflow: hidden;
    clip-path: inset(50%);
    white-space: nowrap;
    border: 0;
  }
  .lbl-short { display: inline; }

  .app {
    grid-template-columns: minmax(0, 1fr);
    grid-template-rows: auto minmax(0, 1fr) auto auto;
  }

  header {
    grid-column: 1;
    grid-row: 1;
    min-block-size: 52px;
    gap: 8px;
    padding: max(6px, env(safe-area-inset-top, 0px)) max(10px, env(safe-area-inset-right, 0px)) 6px max(10px, env(safe-area-inset-left, 0px));
  }
  .brand { gap: 6px; }
  .brand h1 { font-size: clamp(0.875rem, 3.8vw, 1.05rem); white-space: nowrap; }
  .brand .badge { font-size: 11px; padding: 2px 7px; }
  .seg button { min-block-size: 44px; min-inline-size: 44px; padding: 0 11px; font-size: 12px; }

  main.stage {
    grid-column: 1;
    grid-row: 2;
  }

  .canvas-rail {
    top: 10px;
    right: max(10px, env(safe-area-inset-right, 0px));
    gap: 8px;
  }
  .rail-btn {
    width: 44px;
    height: 44px;
    font-size: 18px;
  }

  .hud-bottom {
    top: 10px;
    left: max(10px, env(safe-area-inset-left, 0px));
    bottom: auto;
    max-width: calc(100% - 72px);
    padding: 5px 9px;
    font-size: 10.5px;
    line-height: 1.3;
  }
  .hud-sep, .hud-hint { display: none; }

  /* Mobile Selected-Plate Peek Strip */
  .mobile-peek {
    grid-column: 1;
    grid-row: 3;
    display: flex;
    align-items: center;
    gap: 10px;
    min-block-size: 54px;
    padding: 5px max(10px, env(safe-area-inset-right, 0px)) 5px max(10px, env(safe-area-inset-left, 0px));
    background: var(--panel);
    border-top: 1px solid var(--rule);
    cursor: pointer;
  }
  .mobile-peek[hidden] { display: none !important; }
  .peek-thumb {
    width: 36px;
    height: 36px;
    border-radius: 6px;
    overflow: hidden;
    flex-shrink: 0;
    border: 1px solid var(--rule);
    background: #E9E2D4;
    display: flex;
  }
  .peek-thumb img { width: 100%; height: 100%; object-fit: cover; display: block; }
  .peek-meta { flex: 1; min-width: 0; }
  .peek-title {
    font-size: 13px;
    font-weight: 700;
    line-height: 1.2;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .peek-sub {
    font-family: var(--mono);
    font-size: 10.5px;
    color: var(--ink-muted);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    margin-top: 2px;
  }
  #peek-inspect {
    min-block-size: 44px;
    padding: 0 14px;
    flex-shrink: 0;
  }

  /* Mobile Bottom Navigation Dock */
  .mobile-dock {
    grid-column: 1;
    grid-row: 4;
    display: flex;
    align-items: stretch;
    gap: 8px;
    padding: 6px max(10px, env(safe-area-inset-right, 0px)) max(8px, env(safe-area-inset-bottom, 0px)) max(10px, env(safe-area-inset-left, 0px));
    background: var(--panel);
    border-top: 1px solid var(--rule);
    z-index: 15;
  }
  .dock-btn {
    flex: 1 1 0;
    min-width: 0;
    min-block-size: 44px;
    padding: 6px 8px;
    border-radius: 9px;
    border: 1px solid var(--rule);
    background: var(--card);
    color: var(--ink);
    font-size: 12.5px;
    font-weight: 600;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    cursor: pointer;
  }
  .dock-btn[aria-expanded="true"] {
    background: var(--ink);
    color: var(--card);
    border-color: var(--ink);
  }
  .dock-badge {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-width: 18px;
    height: 18px;
    padding: 0 5px;
    border-radius: 999px;
    background: var(--accent);
    color: #fff;
    font-family: var(--mono);
    font-size: 10px;
    font-weight: 700;
  }
  .dock-badge[hidden] { display: none; }
  .dock-btn[aria-expanded="true"] .dock-badge {
    background: #FAF7F1;
    color: var(--ink);
  }

  /* Shared Backdrop */
  .mobile-backdrop {
    display: block;
    position: fixed;
    inset: 0;
    z-index: 40;
    background: rgba(22, 21, 19, 0.48);
    opacity: 0;
    pointer-events: none;
    transition: opacity 0.22s ease;
  }
  .mobile-backdrop.open {
    opacity: 1;
    pointer-events: auto;
  }

  /* Transform aside.left into a full-height slide-in drawer */
  aside.left {
    position: fixed;
    top: 0;
    bottom: 0;
    left: 0;
    z-index: 50;
    width: min(350px, 88%);
    height: 100svh;
    border-right: 1px solid var(--rule);
    box-shadow: 10px 0 34px rgba(0,0,0,0.24);
    padding: 0 max(14px, env(safe-area-inset-right, 0px)) max(24px, env(safe-area-inset-bottom, 0px)) max(14px, env(safe-area-inset-left, 0px));
    transform: translateX(-104%);
    visibility: hidden;
    transition: transform 0.24s cubic-bezier(0.22, 1, 0.36, 1), visibility 0s linear 0.24s;
  }
  aside.left.is-open {
    transform: translateX(0);
    visibility: visible;
    transition: transform 0.24s cubic-bezier(0.22, 1, 0.36, 1), visibility 0s linear 0s;
  }

  /* Transform aside.right into a mobile bottom sheet */
  aside.right {
    position: fixed;
    left: 0;
    right: 0;
    bottom: 0;
    z-index: 50;
    max-block-size: 84dvh;
    border-left: 0;
    border-top: 1px solid var(--rule);
    border-radius: 16px 16px 0 0;
    box-shadow: 0 -10px 36px rgba(0,0,0,0.24);
    padding: 0 max(14px, env(safe-area-inset-right, 0px)) max(20px, env(safe-area-inset-bottom, 0px)) max(14px, env(safe-area-inset-left, 0px));
    transform: translateY(104%);
    visibility: hidden;
    transition: transform 0.24s cubic-bezier(0.22, 1, 0.36, 1), visibility 0s linear 0.24s;
  }
  aside.right.is-open {
    transform: translateY(0);
    visibility: visible;
    transition: transform 0.24s cubic-bezier(0.22, 1, 0.36, 1), visibility 0s linear 0s;
  }
  aside.right[data-mobile-tab="inspector"] #chord-card { display: none; }
  aside.right[data-mobile-tab="chord"] #inspector { display: none; }

  .sheet-header {
    position: sticky;
    top: 0;
    z-index: 5;
    background: var(--panel);
    border-bottom: 1px solid var(--rule);
    margin: 0 -14px 10px;
    padding: 10px 14px;
    padding-top: max(10px, env(safe-area-inset-top, 0px));
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  aside.right .sheet-header {
    padding-top: 8px;
  }
  .sheet-grabber {
    width: 38px;
    height: 4px;
    border-radius: 999px;
    background: #C9C0B1;
    margin: 0 auto 2px;
  }
  .sheet-top-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }
  .sheet-title {
    margin: 0;
    font-family: var(--serif);
    font-size: 16px;
    font-weight: 600;
  }
  .sheet-actions { display: flex; align-items: center; gap: 6px; }
  .sheet-close {
    min-width: 44px;
    min-height: 44px;
    padding: 0;
    border-radius: 10px;
    border: 1px solid var(--rule);
    background: var(--card);
    color: var(--ink);
    font-size: 18px;
    line-height: 1;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
  }
  .sheet-tabs {
    display: flex;
    gap: 6px;
    background: #E9E2D4;
    padding: 3px;
    border-radius: 9px;
    border: 1px solid var(--rule);
  }
  .sheet-tab {
    flex: 1;
    min-block-size: 44px;
    border: 0;
    border-radius: 7px;
    background: transparent;
    color: var(--ink-muted);
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
  }
  .sheet-tab.active {
    background: var(--card);
    color: var(--ink);
    box-shadow: 0 1px 2px rgba(0,0,0,0.08);
  }

  /* Prevent iOS Safari auto-zoom on form fields & enforce 44px touch targets */
  input[type="search"], select {
    font-size: 16px;
    min-block-size: 44px;
  }
  .check-row {
    min-block-size: 44px;
    font-size: 14px;
  }
  .check-row input[type="checkbox"] {
    width: 20px;
    height: 20px;
  }
  .fam-chip {
    min-block-size: 44px;
    padding: 8px 10px;
    font-size: 13.5px;
  }
  .btn, .swatch {
    min-block-size: 44px;
  }
  .btn { padding: 8px 14px; font-size: 13px; }
  .chord-row { min-block-size: 48px; }
  .chord-row input[type="range"] { flex: 1; min-width: 90px; height: 36px; }
  .chord-remove { min-width: 44px; min-height: 44px; }

  @media (prefers-reduced-motion: reduce) {
    .mobile-backdrop, aside.left, aside.right { transition: none; }
  }
}

@media (max-width: 360px) {
  .brand h1 { font-size: 13.5px; }
  .seg button { padding: 0 8px; font-size: 11.5px; }
  .dock-btn { font-size: 12px; padding: 6px 4px; gap: 4px; }
}
</style>
</head>
<body>
<div class="app" id="app-root">
  <header id="app-header">
    <div class="brand">
      <h1><span class="lbl-full">AestheticsDB Taste-Space Atlas</span><span class="lbl-short" aria-hidden="true">Taste-Space Atlas</span></h1>
      <span class="badge" id="hdr-counts">Loading...</span>
    </div>
    <div class="head-controls">
      <div class="seg" role="group" aria-label="Projection space">
        <button type="button" id="mode-text" class="active">Text Space (text_vec)</button>
        <button type="button" id="mode-visual">Visual Space (image_vec)</button>
      </div>
      <button type="button" class="btn desktop-only" id="btn-fit">Fit View</button>
      <button type="button" class="btn accent desktop-only" id="btn-wildcard" title="Jump to farthest high-craft Wildcard from selected style">Fly to Wildcard</button>
    </div>
  </header>

  <aside class="left" id="aside-left" aria-label="Filters">
    <div class="sheet-header mobile-only">
      <div class="sheet-top-row">
        <h2 class="sheet-title">Filters</h2>
        <div class="sheet-actions">
          <button type="button" class="btn" id="btn-clear-filters">Clear Filters</button>
          <button type="button" class="sheet-close" id="btn-close-filters" aria-label="Close filters">×</button>
        </div>
      </div>
    </div>

    <div class="section-lbl">Search Universe</div>
    <input type="search" id="search-input" placeholder="Search styles, craft, optics... (/)" aria-label="Search styles" />

    <div class="section-lbl">Visibility</div>
    <label class="check-row"><input type="checkbox" id="chk-visual" /> Visual plates only (with thumbs)</label>
    <label class="check-row"><input type="checkbox" id="chk-verified" /> Verified transfer fidelity only</label>
    <label class="check-row"><input type="checkbox" id="chk-thumbs" checked /> Render thumbnail tiles on map</label>

    <div class="section-lbl">Kind &amp; Luminance</div>
    <select id="sel-kind" aria-label="Atom kind filter" style="margin-bottom:8px;"><option value="">All atom kinds</option></select>
    <select id="sel-key" aria-label="Luminance key filter" style="margin-bottom:8px;">
      <option value="">All luminance keys</option>
      <option value="low-key">low-key</option>
      <option value="mid">mid</option>
      <option value="high-key">high-key</option>
    </select>
    <select id="sel-collection" aria-label="Collection filter"><option value="">All collections</option></select>

    <div class="section-lbl">Style Families</div>
    <div class="fam-list" id="fam-list"></div>
  </aside>

  <main class="stage" id="app-stage">
    <canvas id="atlas" aria-label="2D Visual Taste-Space Atlas canvas"></canvas>
    <div class="canvas-rail" aria-label="Canvas navigation controls">
      <button type="button" class="rail-btn" id="btn-zoom-in" aria-label="Zoom in" title="Zoom in">+</button>
      <button type="button" class="rail-btn" id="btn-zoom-out" aria-label="Zoom out" title="Zoom out">−</button>
      <button type="button" class="rail-btn mobile-only" id="btn-fit-mobile" aria-label="Fit view" title="Fit view"><span class="rail-txt">Fit</span></button>
      <button type="button" class="rail-btn accent mobile-only" id="btn-wildcard-mobile" aria-label="Fly to Wildcard" title="Fly to Wildcard"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3l1.9 5.2L19 10l-5.1 1.8L12 17l-1.9-5.2L5 10l5.1-1.8L12 3z"/><path d="M19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8L19 16z"/></svg></button>
    </div>
    <div class="hover-tip" id="hover-tip"></div>
    <div class="hud-bottom">
      <span id="hud-visible">0 visible</span>
      <span class="hud-sep">·</span>
      <span class="hud-hint">Scroll to zoom · Drag to pan · Click node to inspect</span>
    </div>
  </main>

  <div class="mobile-peek" id="mobile-peek" hidden>
    <div class="peek-thumb" id="peek-thumb"></div>
    <div class="peek-meta">
      <div class="peek-title" id="peek-title"></div>
      <div class="peek-sub" id="peek-sub"></div>
    </div>
    <button type="button" class="btn primary" id="peek-inspect">Inspect</button>
  </div>

  <nav class="mobile-dock" id="mobile-dock" aria-label="Atlas panels">
    <button type="button" class="dock-btn" id="dock-filters" aria-expanded="false" aria-controls="aside-left">
      <span>Filters</span>
      <span class="dock-badge" id="badge-filters" hidden>0</span>
    </button>
    <button type="button" class="dock-btn" id="dock-inspector" aria-expanded="false" aria-controls="aside-right">
      <span>Inspector</span>
    </button>
    <button type="button" class="dock-btn" id="dock-chord" aria-expanded="false" aria-controls="aside-right">
      <span>Chord</span>
      <span class="dock-badge" id="badge-chord" hidden>0</span>
    </button>
  </nav>

  <div class="mobile-backdrop" id="mobile-backdrop" aria-hidden="true"></div>

  <aside class="right" id="aside-right" data-mobile-tab="inspector" aria-label="Specimen Inspector and Chord Compiler">
    <div class="sheet-header mobile-only">
      <div class="sheet-grabber" aria-hidden="true"></div>
      <div class="sheet-top-row">
        <div class="sheet-tabs" role="tablist" aria-label="Panel view">
          <button type="button" class="sheet-tab active" id="tab-inspector" role="tab" aria-selected="true">Inspector</button>
          <button type="button" class="sheet-tab" id="tab-chord" role="tab" aria-selected="false">Chord</button>
        </div>
        <button type="button" class="sheet-close" id="btn-close-right" aria-label="Close panel">×</button>
      </div>
    </div>

    <div class="card" id="inspector">
      <div class="section-lbl" style="margin-top:0;">Specimen Inspector</div>
      <p style="font-size:12.5px;color:var(--ink-muted);margin:6px 0 0;">
        Tap or click any plate or swatch on the 2D Taste-Space map to inspect its Helium-distilled blueprint, Decision-2 craft metrics, Elo rating, and palette chord.
      </p>
    </div>

    <div class="card" id="chord-card">
      <div class="section-lbl" style="margin-top:0;">Live SREF Chord &amp; NB3 Compiler</div>
      <div id="chord-blueprint" style="font-size:12px;margin-bottom:6px;color:var(--ink-muted);">Blueprint: <em>none selected</em></div>
      <div id="chord-srefs"></div>
      <div class="btn-row" style="margin-bottom:8px;">
        <button type="button" class="btn primary" id="btn-copy-cli">Copy dstack CLI</button>
        <button type="button" class="btn" id="btn-copy-prompt">Copy Prompt</button>
        <button type="button" class="btn" id="btn-clear-chord">Clear</button>
      </div>
      <div class="prompt-box" id="compiled-preview">Select a Blueprint + up to 3 SREFs to compile a live Nano Banana 3 prompt and CLI command.</div>
    </div>
  </aside>
</div>

<div class="toast-region" role="region" aria-label="Notifications">
  <div class="toast" id="toast" role="status" aria-live="polite"></div>
</div>

<script>
const ATLAS = __ATLAS_DATA_JSON__;
(function () {
  "use strict";
  const nodes = ATLAS.nodes;
  const imgCache = new Map();
  let mode = "text"; // "text" | "visual"
  let activeFamily = "";
  let selected = null;
  let hovered = null;
  let chordBlueprint = null;
  let chordSrefs = []; // [{node, weight}]

  // Smooth camera & node animation state
  let camX = 0, camY = 0, zoom = 1.0;
  nodes.forEach(n => { n.x = n.tx; n.y = n.ty; n.sx = n.tx; n.sy = n.ty; });

  const canvas = document.getElementById("atlas");
  const ctx = canvas.getContext("2d");
  const tip = document.getElementById("hover-tip");
  const hdrCounts = document.getElementById("hdr-counts");
  const hudVisible = document.getElementById("hud-visible");
  const modeTextBtn = document.getElementById("mode-text");
  const modeVisualBtn = document.getElementById("mode-visual");

  const appHeader = document.getElementById("app-header");
  const appStage = document.getElementById("app-stage");
  const asideLeft = document.getElementById("aside-left");
  const asideRight = document.getElementById("aside-right");
  const mobileBackdrop = document.getElementById("mobile-backdrop");
  const mobilePeek = document.getElementById("mobile-peek");
  const mobileDock = document.getElementById("mobile-dock");
  const dockFiltersBtn = document.getElementById("dock-filters");
  const dockInspectorBtn = document.getElementById("dock-inspector");
  const dockChordBtn = document.getElementById("dock-chord");
  const badgeFilters = document.getElementById("badge-filters");
  const badgeChord = document.getElementById("badge-chord");
  const tabInspectorBtn = document.getElementById("tab-inspector");
  const tabChordBtn = document.getElementById("tab-chord");
  const toastEl = document.getElementById("toast");

  const mqMobile = window.matchMedia("(max-width: 900px)");
  const mqReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  let activeSheet = null; // null | "filters" | "inspector" | "chord"
  let lastTriggerEl = null;

  function syncHeaderLabels() {
    const mobile = mqMobile.matches;
    if (mobile) {
      hdrCounts.textContent = `${ATLAS.total}`;
      modeTextBtn.textContent = "Text";
      modeVisualBtn.textContent = "Visual";
    } else {
      hdrCounts.textContent = `${ATLAS.total} styles · ${ATLAS.visual_count} visual plates · ${ATLAS.verified_count} transfer-verified`;
      modeTextBtn.textContent = "Text Space (text_vec)";
      modeVisualBtn.textContent = "Visual Space (image_vec)";
    }
  }

  // Populate filters
  const selKind = document.getElementById("sel-kind");
  Object.entries(ATLAS.kinds).forEach(([k, c]) => {
    const o = document.createElement("option"); o.value = k; o.textContent = `${k} (${c})`; selKind.appendChild(o);
  });
  const selCol = document.getElementById("sel-collection");
  Object.entries(ATLAS.collections).forEach(([k, c]) => {
    const o = document.createElement("option"); o.value = k; o.textContent = `${k} (${c})`; selCol.appendChild(o);
  });

  const famList = document.getElementById("fam-list");
  function renderFamilyList() {
    famList.innerHTML = "";
    const allBtn = document.createElement("button");
    allBtn.type = "button";
    allBtn.className = "fam-chip" + (activeFamily === "" ? " active" : "");
    allBtn.innerHTML = `<span class="dot" style="background:#161513"></span><span class="name">All families</span><span class="cnt">${ATLAS.total}</span>`;
    allBtn.onclick = () => { activeFamily = ""; renderFamilyList(); updateFilterBadge(); draw(); };
    famList.appendChild(allBtn);
    ATLAS.families.forEach(f => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "fam-chip" + (activeFamily === f.id ? " active" : "");
      b.innerHTML = `<span class="dot" style="background:${f.color}"></span><span class="name">${escapeHtml(f.id)}</span><span class="cnt">${f.count}</span>`;
      b.onclick = () => { activeFamily = activeFamily === f.id ? "" : f.id; renderFamilyList(); updateFilterBadge(); draw(); };
      famList.appendChild(b);
    });
  }
  renderFamilyList();

  function updateFilterBadge() {
    let cnt = 0;
    if ((document.getElementById("search-input").value || "").trim()) cnt++;
    if (document.getElementById("chk-visual").checked) cnt++;
    if (document.getElementById("chk-verified").checked) cnt++;
    if (!document.getElementById("chk-thumbs").checked) cnt++;
    if (selKind.value) cnt++;
    if (document.getElementById("sel-key").value) cnt++;
    if (selCol.value) cnt++;
    if (activeFamily) cnt++;
    badgeFilters.textContent = String(cnt);
    badgeFilters.hidden = cnt === 0;
  }

  function updateChordBadge() {
    const hasBp = !!chordBlueprint;
    const sCount = chordSrefs.length;
    if (!hasBp && sCount === 0) {
      badgeChord.hidden = true;
      badgeChord.textContent = "0";
    } else if (hasBp && sCount > 0) {
      badgeChord.hidden = false;
      badgeChord.textContent = `1+${sCount}`;
    } else {
      badgeChord.hidden = false;
      badgeChord.textContent = String(hasBp ? 1 : sCount);
    }
  }

  function updateMobilePeek() {
    if (!selected) {
      mobilePeek.hidden = true;
      return;
    }
    mobilePeek.hidden = false;
    const thumbBox = document.getElementById("peek-thumb");
    if (selected.thumb) {
      thumbBox.innerHTML = `<img src="${selected.thumb}" alt="" />`;
    } else {
      const cols = selected.palette && selected.palette.length ? selected.palette.slice(0, 3) : [selected.primary_hex];
      thumbBox.innerHTML = cols.map(c => `<span style="flex:1;background:${c}"></span>`).join("");
    }
    document.getElementById("peek-title").textContent = selected.title;
    document.getElementById("peek-sub").textContent = `${selected.family} · craft ${selected.craft}/4 · Elo ${selected.elo}`;
  }

  function syncModality() {
    const mobile = mqMobile.matches;
    if (!mobile) {
      activeSheet = null;
      asideLeft.classList.remove("is-open");
      asideRight.classList.remove("is-open");
      mobileBackdrop.classList.remove("open");
      mobileBackdrop.setAttribute("aria-hidden", "true");
      [appHeader, appStage, mobilePeek, mobileDock, asideLeft, asideRight].forEach(el => {
        el.inert = false;
      });
      asideLeft.removeAttribute("role");
      asideLeft.removeAttribute("aria-modal");
      asideLeft.removeAttribute("aria-hidden");
      asideRight.removeAttribute("role");
      asideRight.removeAttribute("aria-modal");
      asideRight.removeAttribute("aria-hidden");
      dockFiltersBtn.setAttribute("aria-expanded", "false");
      dockInspectorBtn.setAttribute("aria-expanded", "false");
      dockChordBtn.setAttribute("aria-expanded", "false");
      return;
    }

    const filtersOpen = activeSheet === "filters";
    const rightOpen = activeSheet === "inspector" || activeSheet === "chord";
    const anyOpen = filtersOpen || rightOpen;

    asideLeft.setAttribute("role", "dialog");
    asideLeft.setAttribute("aria-modal", filtersOpen ? "true" : "false");
    asideLeft.setAttribute("aria-hidden", filtersOpen ? "false" : "true");
    asideLeft.inert = !filtersOpen;
    asideLeft.classList.toggle("is-open", filtersOpen);

    asideRight.setAttribute("role", "dialog");
    asideRight.setAttribute("aria-modal", rightOpen ? "true" : "false");
    asideRight.setAttribute("aria-hidden", rightOpen ? "false" : "true");
    asideRight.inert = !rightOpen;
    asideRight.classList.toggle("is-open", rightOpen);

    if (activeSheet === "inspector" || activeSheet === "chord") {
      asideRight.setAttribute("data-mobile-tab", activeSheet);
      tabInspectorBtn.classList.toggle("active", activeSheet === "inspector");
      tabInspectorBtn.setAttribute("aria-selected", activeSheet === "inspector" ? "true" : "false");
      tabChordBtn.classList.toggle("active", activeSheet === "chord");
      tabChordBtn.setAttribute("aria-selected", activeSheet === "chord" ? "true" : "false");
    }

    mobileBackdrop.classList.toggle("open", anyOpen);
    mobileBackdrop.setAttribute("aria-hidden", anyOpen ? "false" : "true");

    appHeader.inert = anyOpen;
    appStage.inert = anyOpen;
    mobilePeek.inert = anyOpen;
    mobileDock.inert = anyOpen;

    dockFiltersBtn.setAttribute("aria-expanded", filtersOpen ? "true" : "false");
    dockInspectorBtn.setAttribute("aria-expanded", activeSheet === "inspector" ? "true" : "false");
    dockChordBtn.setAttribute("aria-expanded", activeSheet === "chord" ? "true" : "false");
  }

  function openSheet(name, triggerEl) {
    if (!mqMobile.matches) return;
    if (activeSheet === name) {
      closeSheet();
      return;
    }
    lastTriggerEl = triggerEl || document.activeElement;
    activeSheet = name;
    syncModality();
    if (name === "filters") {
      asideLeft.scrollTop = 0;
      document.getElementById("btn-close-filters").focus({ preventScroll: true });
    } else {
      asideRight.scrollTop = 0;
      document.getElementById("btn-close-right").focus({ preventScroll: true });
    }
  }

  function closeSheet(opts) {
    const restoreFocus = !opts || opts.restoreFocus !== false;
    if (activeSheet === null) return;
    activeSheet = null;
    syncModality();
    if (restoreFocus && lastTriggerEl && typeof lastTriggerEl.focus === "function" && mqMobile.matches) {
      lastTriggerEl.focus({ preventScroll: true });
    }
    lastTriggerEl = null;
  }

  dockFiltersBtn.onclick = () => openSheet("filters", dockFiltersBtn);
  dockInspectorBtn.onclick = () => openSheet("inspector", dockInspectorBtn);
  dockChordBtn.onclick = () => openSheet("chord", dockChordBtn);
  tabInspectorBtn.onclick = () => { activeSheet = "inspector"; syncModality(); asideRight.scrollTop = 0; };
  tabChordBtn.onclick = () => { activeSheet = "chord"; syncModality(); asideRight.scrollTop = 0; };
  document.getElementById("btn-close-filters").onclick = () => closeSheet();
  document.getElementById("btn-close-right").onclick = () => closeSheet();
  mobileBackdrop.onclick = () => closeSheet();

  mobilePeek.addEventListener("click", () => {
    openSheet("inspector", document.getElementById("peek-inspect"));
  });

  document.getElementById("btn-clear-filters").onclick = () => {
    document.getElementById("search-input").value = "";
    document.getElementById("chk-visual").checked = false;
    document.getElementById("chk-verified").checked = false;
    document.getElementById("chk-thumbs").checked = true;
    selKind.value = "";
    document.getElementById("sel-key").value = "";
    selCol.value = "";
    activeFamily = "";
    renderFamilyList();
    updateFilterBadge();
    draw();
    showToast("Filters cleared");
  };

  // Toast & clipboard helper with fallback
  let toastTimer = null;
  let lastToastMsg = "";
  function showToast(msg, isError) {
    clearTimeout(toastTimer);
    let displayMsg = msg;
    if (displayMsg === lastToastMsg) displayMsg += "\u00A0";
    lastToastMsg = displayMsg;
    toastEl.textContent = displayMsg;
    toastEl.classList.toggle("error", !!isError);
    toastEl.classList.add("show");
    toastTimer = setTimeout(() => {
      toastEl.classList.remove("show");
    }, 2200);
  }

  function legacyCopy(text) {
    const prevFocus = document.activeElement;
    const field = document.createElement("textarea");
    field.value = text;
    field.setAttribute("readonly", "");
    field.style.cssText = "position:fixed;top:0;left:0;width:1px;height:1px;opacity:0;";
    document.body.appendChild(field);
    field.select();
    field.setSelectionRange(0, text.length);
    let ok = false;
    try { ok = document.execCommand("copy"); } catch (_) { ok = false; }
    field.remove();
    if (prevFocus && typeof prevFocus.focus === "function") {
      try { prevFocus.focus({ preventScroll: true }); } catch (_) {}
    }
    return ok;
  }

  async function copyTextWithToast(text, okLabel, emptyLabel) {
    if (!text) {
      showToast(emptyLabel || "Nothing to copy yet", true);
      return;
    }
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(text);
        showToast(okLabel || "Copied!");
        return;
      }
    } catch (_) {
      // Fallback below
    }
    if (legacyCopy(text)) {
      showToast(okLabel || "Copied!");
    } else {
      showToast("Copy unavailable in this browser context", true);
    }
  }

  // Lazy load embedded WebP thumbnails into Image objects
  nodes.forEach(n => {
    if (n.thumb) {
      const im = new Image();
      im.onload = () => { imgCache.set(n.id, im); requestDraw(); };
      im.src = n.thumb;
    }
  });

  let rafPending = false;
  function requestDraw() {
    if (rafPending) return;
    rafPending = true;
    requestAnimationFrame(() => { rafPending = false; draw(); });
  }

  function filteredNodes() {
    const q = (document.getElementById("search-input").value || "").trim().toLowerCase();
    const onlyVis = document.getElementById("chk-visual").checked || mode === "visual";
    const onlyVer = document.getElementById("chk-verified").checked;
    const kVal = selKind.value;
    const lVal = document.getElementById("sel-key").value;
    const cVal = selCol.value;
    return nodes.filter(n => {
      if (onlyVis && !n.has_visual) return false;
      if (onlyVer && n.transfer_fidelity < 0) return false;
      if (activeFamily && n.family !== activeFamily) return false;
      if (kVal && n.kind !== kVal) return false;
      if (lVal && n.key !== lVal) return false;
      if (cVal && n.collection !== cVal) return false;
      if (q) {
        const hay = `${n.id} ${n.title} ${n.family} ${n.summary} ${n.medium.join(" ")} ${n.lineage.join(" ")}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }

  function resize() {
    const dpr = window.devicePixelRatio || 1;
    const r = canvas.parentElement.getBoundingClientRect();
    canvas.width = Math.max(1, Math.floor(r.width * dpr));
    canvas.height = Math.max(1, Math.floor(r.height * dpr));
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    syncHeaderLabels();
    syncModality();
    draw();
  }
  window.addEventListener("resize", resize);
  if (typeof mqMobile.addEventListener === "function") {
    mqMobile.addEventListener("change", resize);
  }

  function worldToScreen(wx, wy) {
    const r = canvas.parentElement.getBoundingClientRect();
    const scale = Math.min(r.width, r.height) * 0.43 * zoom;
    return [r.width * 0.5 + (wx - camX) * scale, r.height * 0.5 + (wy - camY) * scale];
  }
  function screenToWorld(sx, sy) {
    const r = canvas.parentElement.getBoundingClientRect();
    const scale = Math.min(r.width, r.height) * 0.43 * zoom;
    return [(sx - r.width * 0.5) / scale + camX, (sy - r.height * 0.5) / scale + camY];
  }

  function draw() {
    const r = canvas.parentElement.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) return;
    ctx.clearRect(0, 0, r.width, r.height);
    const vis = filteredNodes();
    if (mqMobile.matches) {
      hudVisible.textContent = `${vis.length} / ${ATLAS.total} · Pinch · Tap`;
    } else {
      hudVisible.textContent = `${vis.length} / ${ATLAS.total} styles visible (${mode} space)`;
    }

    const showThumbs = document.getElementById("chk-thumbs").checked;
    const tileSz = Math.max(16, Math.min(64, 24 * Math.pow(zoom, 0.55)));
    const dotRad = Math.max(4.5, Math.min(11, 5.5 * Math.pow(zoom, 0.38)));

    // Draw subtle connection lines for active chord members
    if (chordBlueprint && chordSrefs.length) {
      const [bx, by] = worldToScreen(chordBlueprint.x, chordBlueprint.y);
      ctx.save();
      ctx.strokeStyle = "rgba(14, 68, 184, 0.55)";
      ctx.lineWidth = 2;
      ctx.setLineDash([5, 4]);
      chordSrefs.forEach(s => {
        const [sx, sy] = worldToScreen(s.node.x, s.node.y);
        ctx.beginPath(); ctx.moveTo(bx, by); ctx.lineTo(sx, sy); ctx.stroke();
      });
      ctx.restore();
    }

    for (let i = 0; i < vis.length; i++) {
      const n = vis[i];
      const [sx, sy] = worldToScreen(n.x, n.y);
      if (sx < -80 || sy < -80 || sx > r.width + 80 || sy > r.height + 80) continue;
      const isSel = selected && selected.id === n.id;
      const isHov = hovered && hovered.id === n.id;
      const inChord = (chordBlueprint && chordBlueprint.id === n.id) || chordSrefs.some(s => s.node.id === n.id);
      const im = showThumbs ? imgCache.get(n.id) : null;

      if (im) {
        const w = tileSz * (isSel || isHov ? 1.35 : 1.0);
        ctx.save();
        ctx.drawImage(im, sx - w / 2, sy - w / 2, w, w);
        ctx.lineWidth = isSel ? 3 : (inChord ? 2.5 : (isHov ? 2 : 1.2));
        ctx.strokeStyle = isSel ? "#161513" : (inChord ? "#0E44B8" : n.color);
        ctx.strokeRect(sx - w / 2, sy - w / 2, w, w);
        if (n.transfer_fidelity >= 0) {
          ctx.fillStyle = "#246846";
          ctx.beginPath(); ctx.arc(sx + w / 2 - 3, sy - w / 2 + 3, 3.5, 0, Math.PI * 2); ctx.fill();
        }
        ctx.restore();
      } else {
        const rad = dotRad * (isSel || isHov ? 1.45 : 1.0);
        ctx.beginPath();
        ctx.arc(sx, sy, rad, 0, Math.PI * 2);
        ctx.fillStyle = n.primary_hex || n.color;
        ctx.fill();
        ctx.lineWidth = isSel ? 2.8 : (inChord ? 2.2 : 1.5);
        ctx.strokeStyle = isSel ? "#161513" : (inChord ? "#0E44B8" : n.color);
        ctx.stroke();
      }
    }
  }

  function animateToMode(nextMode) {
    mode = nextMode;
    modeTextBtn.classList.toggle("active", mode === "text");
    modeVisualBtn.classList.toggle("active", mode === "visual");
    nodes.forEach(n => { n.sx = n.x; n.sy = n.y; });
    const dur = mqReducedMotion.matches ? 0 : 360;
    if (dur === 0) {
      nodes.forEach(n => {
        n.x = mode === "visual" ? n.vx : n.tx;
        n.y = mode === "visual" ? n.vy : n.ty;
      });
      draw();
      return;
    }
    const t0 = performance.now();
    function step(now) {
      const p = Math.min(1, (now - t0) / dur);
      const ease = 1 - Math.pow(1 - p, 3);
      nodes.forEach(n => {
        const gx = mode === "visual" ? n.vx : n.tx;
        const gy = mode === "visual" ? n.vy : n.ty;
        n.x = n.sx + (gx - n.sx) * ease;
        n.y = n.sy + (gy - n.sy) * ease;
      });
      draw();
      if (p < 1) requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  }

  let zoomAnimId = 0;
  function zoomAroundPoint(factor, clientX, clientY) {
    const r = canvas.getBoundingClientRect();
    const mx = typeof clientX === "number" ? clientX - r.left : r.width * 0.5;
    const my = typeof clientY === "number" ? clientY - r.top : r.height * 0.5;
    const startZoom = zoom;
    const targetZoom = Math.max(0.45, Math.min(18.0, startZoom * factor));
    const [wx0, wy0] = screenToWorld(mx, my);
    const dur = mqReducedMotion.matches ? 0 : 160;
    if (zoomAnimId) cancelAnimationFrame(zoomAnimId);
    if (dur === 0) {
      zoom = targetZoom;
      const [wx1, wy1] = screenToWorld(mx, my);
      camX += (wx0 - wx1); camY += (wy0 - wy1);
      draw();
      return;
    }
    const t0 = performance.now();
    function step(now) {
      const p = Math.min(1, (now - t0) / dur);
      const ease = 1 - Math.pow(1 - p, 3);
      zoom = startZoom + (targetZoom - startZoom) * ease;
      const [wx1, wy1] = screenToWorld(mx, my);
      camX += (wx0 - wx1); camY += (wy0 - wy1);
      draw();
      if (p < 1) zoomAnimId = requestAnimationFrame(step);
      else zoomAnimId = 0;
    }
    zoomAnimId = requestAnimationFrame(step);
  }

  function fitView() {
    if (zoomAnimId) cancelAnimationFrame(zoomAnimId);
    camX = 0; camY = 0; zoom = 1.0;
    draw();
  }

  function flyToWildcard() {
    const vis = filteredNodes();
    if (!vis.length) return;
    const anchor = selected || vis[0];
    let best = null, bestScore = -1;
    vis.forEach(n => {
      if (n.id === anchor.id) return;
      const d = Math.hypot(n.x - anchor.x, n.y - anchor.y);
      const famBonus = n.family !== anchor.family ? 0.35 : 0.0;
      const sc = d + famBonus + 0.25 * n.quality;
      if (sc > bestScore) { bestScore = sc; best = n; }
    });
    if (best) {
      selected = best;
      camX = best.x; camY = best.y; zoom = Math.max(zoom, 2.4);
      renderInspector(best);
      updateMobilePeek();
      draw();
      if (mqMobile.matches) showToast(`Wildcard: ${best.title}`);
    }
  }

  modeTextBtn.onclick = () => animateToMode("text");
  modeVisualBtn.onclick = () => animateToMode("visual");
  document.getElementById("btn-fit").onclick = fitView;
  document.getElementById("btn-fit-mobile").onclick = fitView;
  document.getElementById("btn-wildcard").onclick = flyToWildcard;
  document.getElementById("btn-wildcard-mobile").onclick = flyToWildcard;
  document.getElementById("btn-zoom-in").onclick = () => zoomAroundPoint(1.38);
  document.getElementById("btn-zoom-out").onclick = () => zoomAroundPoint(0.72);

  ["search-input", "chk-visual", "chk-verified", "chk-thumbs", "sel-kind", "sel-key", "sel-collection"].forEach(id => {
    const el = document.getElementById(id);
    el.addEventListener("input", () => { updateFilterBadge(); draw(); });
    el.addEventListener("change", () => { updateFilterBadge(); draw(); });
  });

  function hitTest(clientX, clientY, minRadius = 10) {
    const r = canvas.getBoundingClientRect();
    const mx = clientX - r.left, my = clientY - r.top;
    const vis = filteredNodes();
    const showThumbs = document.getElementById("chk-thumbs").checked;
    const halfTile = Math.max(16, Math.min(64, 24 * Math.pow(zoom, 0.55))) * 0.55;
    let best = null, bestD = 1e9;
    for (let i = vis.length - 1; i >= 0; i--) {
      const n = vis[i];
      const [sx, sy] = worldToScreen(n.x, n.y);
      const rad = Math.max(minRadius, (showThumbs && imgCache.has(n.id)) ? halfTile : minRadius);
      const d = Math.hypot(mx - sx, my - sy);
      if (d <= rad && d < bestD) { bestD = d; best = n; }
    }
    return best;
  }

  // Unified Cross-Browser Pointer Events Engine (1-finger/mouse pan, 2-finger pinch-zoom, tap inspect, double-tap zoom)
  const activePointers = new Map();
  let gestureMode = "none"; // "none" | "pan" | "pinch"
  let dragMoved = false;
  let pinchOccurred = false;
  let prevMid = null;
  let prevPinchDist = 0;
  let lastTapTime = 0, lastTapX = 0, lastTapY = 0;

  canvas.addEventListener("pointerdown", e => {
    if (e.pointerType === "mouse" && e.button !== 0) return;
    if (zoomAnimId) { cancelAnimationFrame(zoomAnimId); zoomAnimId = 0; }
    try { canvas.setPointerCapture(e.pointerId); } catch (_) {}
    activePointers.set(e.pointerId, {
      x: e.clientX,
      y: e.clientY,
      startX: e.clientX,
      startY: e.clientY,
      type: e.pointerType || "mouse",
    });

    if (activePointers.size === 1) {
      gestureMode = "pan";
      dragMoved = false;
      pinchOccurred = false;
      canvas.classList.add("dragging");
      if (e.pointerType !== "mouse") tip.style.display = "none";
    } else if (activePointers.size >= 2) {
      gestureMode = "pinch";
      dragMoved = true;
      pinchOccurred = true;
      tip.style.display = "none";
      const pts = Array.from(activePointers.values());
      prevMid = { x: (pts[0].x + pts[1].x) * 0.5, y: (pts[0].y + pts[1].y) * 0.5 };
      prevPinchDist = Math.hypot(pts[1].x - pts[0].x, pts[1].y - pts[0].y);
    }
  });

  canvas.addEventListener("pointermove", e => {
    if (!activePointers.has(e.pointerId)) {
      if (e.pointerType === "mouse" && activePointers.size === 0) {
        const h = hitTest(e.clientX, e.clientY, 10);
        if (h !== hovered) { hovered = h; requestDraw(); }
        if (h) {
          const r = canvas.parentElement.getBoundingClientRect();
          tip.style.display = "block";
          tip.style.left = Math.max(8, Math.min(r.width - 270, e.clientX - r.left + 14)) + "px";
          tip.style.top = Math.max(10, e.clientY - r.top - 12) + "px";
          const tfStr = h.transfer_fidelity >= 0 ? ` · TF=${h.transfer_fidelity}` : "";
          tip.innerHTML = `<strong>${escapeHtml(h.title)}</strong><div class="meta">${escapeHtml(h.kind)} · ${escapeHtml(h.family)} · craft ${h.craft}/4 · Elo ${h.elo}${tfStr}</div>`;
        } else {
          tip.style.display = "none";
        }
      }
      return;
    }

    const pt = activePointers.get(e.pointerId);
    const prevX = pt.x, prevY = pt.y;
    pt.x = e.clientX;
    pt.y = e.clientY;

    if (activePointers.size >= 2) {
      const pts = Array.from(activePointers.values());
      const mid = { x: (pts[0].x + pts[1].x) * 0.5, y: (pts[0].y + pts[1].y) * 0.5 };
      const dist = Math.hypot(pts[1].x - pts[0].x, pts[1].y - pts[0].y);
      if (prevMid && prevPinchDist > 4 && dist > 4) {
        const r = canvas.getBoundingClientRect();
        const [wx0, wy0] = screenToWorld(prevMid.x - r.left, prevMid.y - r.top);
        zoom = Math.max(0.45, Math.min(18.0, zoom * (dist / prevPinchDist)));
        const [wx1, wy1] = screenToWorld(mid.x - r.left, mid.y - r.top);
        camX += (wx0 - wx1);
        camY += (wy0 - wy1);
        requestDraw();
      }
      prevMid = mid;
      prevPinchDist = dist;
      return;
    }

    if (gestureMode === "pan") {
      const thresh = pt.type === "touch" ? 6 : 3;
      if (Math.hypot(pt.x - pt.startX, pt.y - pt.startY) > thresh) {
        dragMoved = true;
        tip.style.display = "none";
      }
      const dx = pt.x - prevX, dy = pt.y - prevY;
      if (dragMoved && (dx !== 0 || dy !== 0)) {
        const r = canvas.parentElement.getBoundingClientRect();
        const scale = Math.min(r.width, r.height) * 0.43 * zoom;
        camX -= dx / scale;
        camY -= dy / scale;
        requestDraw();
      }
    }
  });

  function handlePointerEnd(e) {
    const pt = activePointers.get(e.pointerId);
    activePointers.delete(e.pointerId);
    try {
      if (canvas.hasPointerCapture(e.pointerId)) canvas.releasePointerCapture(e.pointerId);
    } catch (_) {}

    if (activePointers.size === 1) {
      gestureMode = "pan";
      prevMid = null;
      prevPinchDist = 0;
      return;
    }
    if (activePointers.size === 0) {
      canvas.classList.remove("dragging");
      gestureMode = "none";
      prevMid = null;
      prevPinchDist = 0;
      if (e.type === "pointerup" && !dragMoved && !pinchOccurred && pt) {
        const isTouchLike = pt.type === "touch" || pt.type === "pen";
        const hit = hitTest(e.clientX, e.clientY, isTouchLike ? 26 : 10);
        if (hit) {
          selected = hit;
          renderInspector(hit);
          updateMobilePeek();
          draw();
          lastTapTime = 0;
        } else if (isTouchLike) {
          const now = performance.now();
          if (now - lastTapTime < 320 && Math.hypot(e.clientX - lastTapX, e.clientY - lastTapY) < 36) {
            lastTapTime = 0;
            zoomAroundPoint(1.7, e.clientX, e.clientY);
          } else {
            lastTapTime = now;
            lastTapX = e.clientX;
            lastTapY = e.clientY;
          }
        }
      }
    }
  }
  canvas.addEventListener("pointerup", handlePointerEnd);
  canvas.addEventListener("pointercancel", handlePointerEnd);
  canvas.addEventListener("pointerleave", e => {
    if (e.pointerType === "mouse" && activePointers.size === 0) {
      if (hovered) { hovered = null; requestDraw(); }
      tip.style.display = "none";
    }
  });

  canvas.addEventListener("wheel", e => {
    e.preventDefault();
    const r = canvas.getBoundingClientRect();
    const mx = e.clientX - r.left, my = e.clientY - r.top;
    const [wx0, wy0] = screenToWorld(mx, my);
    zoom = Math.max(0.45, Math.min(18.0, zoom * (e.deltaY < 0 ? 1.18 : 0.85)));
    const [wx1, wy1] = screenToWorld(mx, my);
    camX += (wx0 - wx1); camY += (wy0 - wy1);
    requestDraw();
  }, { passive: false });

  function escapeHtml(s) {
    return String(s || "").replace(/[&<>"']/g, m => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m]));
  }

  function renderInspector(n) {
    const box = document.getElementById("inspector");
    const swatches = (n.palette || []).map(hx =>
      `<button type="button" class="swatch" style="background:${escapeHtml(hx)}" title="Copy ${escapeHtml(hx)}" aria-label="Copy color ${escapeHtml(hx)}" data-hex="${escapeHtml(hx)}"></button>`
    ).join("");
    const prevHtml = n.thumb
      ? `<img src="${n.thumb}" alt="${escapeHtml(n.title)}" />`
      : `<div style="display:flex;width:100%;height:100%;">${(n.palette.length ? n.palette : [n.primary_hex]).map(h => `<div style="flex:1;background:${escapeHtml(h)}"></div>`).join("")}</div>`;
    const tfBadge = n.transfer_fidelity >= 0
      ? `<span class="pill good">Transfer ${n.transfer_fidelity}</span>`
      : `<span class="pill">Unverified transfer</span>`;
    box.innerHTML = `
      <div class="section-lbl" style="margin-top:0;">Specimen Inspector</div>
      <div class="preview-box">${prevHtml}</div>
      <div style="font-weight:700;font-size:14.5px;line-height:1.25;">${escapeHtml(n.title)}</div>
      <div style="font-family:var(--mono);font-size:11px;color:var(--ink-muted);margin:3px 0 6px;overflow-wrap:anywhere;">${escapeHtml(n.id)}</div>
      <div style="margin-bottom:6px;">
        <span class="pill" style="border-left:3px solid ${n.color};">${escapeHtml(n.family)}</span>
        <span class="pill">${escapeHtml(n.kind)}</span>
        <span class="pill">${escapeHtml(n.collection)}</span>
        ${tfBadge}
      </div>
      <div class="swatch-strip">${swatches}</div>
      <div class="stat-grid">
        <div class="stat-cell"><span>Craft</span><strong>${n.craft}/4</strong></div>
        <div class="stat-cell"><span>Slop</span><strong>${n.p_slop}</strong></div>
        <div class="stat-cell"><span>Elo</span><strong>${n.elo}</strong></div>
      </div>
      <p style="font-size:12.5px;line-height:1.45;margin:6px 0;color:var(--ink);">${escapeHtml(n.summary)}</p>
      <div style="font-family:var(--mono);font-size:10.5px;color:var(--ink-muted);margin-bottom:8px;overflow-wrap:anywhere;">
        Source: ${escapeHtml(n.source)} · ${escapeHtml(n.license)}
      </div>
      <div class="btn-row">
        <button type="button" class="btn primary" id="ins-set-bp">Set as Blueprint</button>
        <button type="button" class="btn" id="ins-add-sref">+ Add SREF</button>
      </div>
    `;
    box.querySelectorAll(".swatch").forEach(sw => {
      sw.onclick = () => copyTextWithToast(sw.dataset.hex, `Copied ${sw.dataset.hex}`);
    });
    document.getElementById("ins-set-bp").onclick = () => {
      chordBlueprint = n;
      renderChord();
      draw();
      showToast(`Blueprint set: ${n.title}`);
    };
    document.getElementById("ins-add-sref").onclick = () => {
      if (chordSrefs.some(s => s.node.id === n.id)) {
        showToast("Already in SREF chord");
        return;
      }
      if (chordSrefs.length >= 3) chordSrefs.shift();
      chordSrefs.push({ node: n, weight: chordSrefs.length === 0 ? 0.65 : 0.35 });
      renderChord();
      draw();
      showToast(`Added SREF: ${n.title}`);
    };
  }

  function buildChordArtifacts() {
    if (!chordBlueprint && !chordSrefs.length) return { cli: "", prompt: "" };
    const bp = chordBlueprint || chordSrefs[0].node;
    const srefs = chordBlueprint ? chordSrefs : chordSrefs.slice(1);
    const srefFlags = srefs.map(s => `--sref "${s.node.id}::${s.weight.toFixed(2)}"`).join(" ");
    const cli = `python3 skills/dstack/scripts/dstack_cli.py aesthetics-compile "${bp.id}" ${srefFlags} --attach-refs --emit-nb3-payload nb3_payload.json`.replace(/\s+/g, " ").trim();

    const lines = [`[BLUEPRINT :: ${bp.id}]`, bp.prompt || bp.summary];
    if (bp.invariants && bp.invariants.length) lines.push("INVARIANTS: " + bp.invariants.join(" "));
    if (srefs.length) {
      const roles = [["SURFACE & TEXTURE", "surface_physics"], ["LIGHTING & OPTICS", "lighting_geometry"], ["CHROMA ACCENT", "chroma_budget"]];
      const tot = srefs.reduce((a, b) => a + b.weight, 0) || 1;
      lines.push("[ORTHOGONAL SREF CHORD]");
      srefs.forEach((s, idx) => {
        const [rl, sk] = roles[Math.min(idx, roles.length - 1)];
        const pct = Math.round((100 * s.weight) / tot);
        const cue = (s.node.text_sref && s.node.text_sref[sk]) || s.node.summary;
        lines.push(`- ${pct}% ${rl} (${s.node.id}): ${cue}`);
      });
    }
    if (bp.anti_slop && bp.anti_slop.length) lines.push("AVOID: " + bp.anti_slop.join("; ") + ".");
    return { cli, prompt: lines.join("\n") };
  }

  function renderChord() {
    const bpEl = document.getElementById("chord-blueprint");
    const srEl = document.getElementById("chord-srefs");
    const prEl = document.getElementById("compiled-preview");
    bpEl.innerHTML = chordBlueprint
      ? `Blueprint: <strong>${escapeHtml(chordBlueprint.title)}</strong> <span class="pill">${escapeHtml(chordBlueprint.id)}</span>`
      : `Blueprint: <em>none selected</em>`;
    srEl.innerHTML = "";
    chordSrefs.forEach((s, i) => {
      const row = document.createElement("div");
      row.className = "chord-row";
      row.innerHTML = `
        <span style="flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;" title="${escapeHtml(s.node.id)}">${escapeHtml(s.node.title)}</span>
        <input type="range" min="0.1" max="1.0" step="0.05" value="${s.weight}" aria-label="Weight for ${escapeHtml(s.node.title)}" />
        <span style="font-family:var(--mono);font-size:11px;width:34px;text-align:right;flex-shrink:0;">${s.weight.toFixed(2)}</span>
        <button type="button" class="btn chord-remove" aria-label="Remove ${escapeHtml(s.node.title)}" style="padding:2px 8px;">×</button>
      `;
      row.querySelector("input").oninput = ev => { s.weight = parseFloat(ev.target.value); renderChord(); };
      row.querySelector("button").onclick = () => { chordSrefs.splice(i, 1); renderChord(); draw(); };
      srEl.appendChild(row);
    });
    const built = buildChordArtifacts();
    prEl.textContent = built.prompt || "Select a Blueprint + up to 3 SREFs to compile a live Nano Banana 3 prompt and CLI command.";
    updateChordBadge();
  }

  document.getElementById("btn-copy-cli").onclick = () => {
    const { cli } = buildChordArtifacts();
    copyTextWithToast(cli, "Copied dstack CLI!", "Select a Blueprint or SREF first");
  };
  document.getElementById("btn-copy-prompt").onclick = () => {
    const { prompt } = buildChordArtifacts();
    copyTextWithToast(prompt, "Copied NB3 prompt!", "Select a Blueprint or SREF first");
  };
  document.getElementById("btn-clear-chord").onclick = () => {
    chordBlueprint = null; chordSrefs = []; renderChord(); draw();
    showToast("Chord cleared");
  };

  window.addEventListener("keydown", e => {
    if (e.key === "/" && !["INPUT", "SELECT", "TEXTAREA"].includes(document.activeElement.tagName)) {
      e.preventDefault();
      if (mqMobile.matches && activeSheet !== "filters") {
        openSheet("filters", dockFiltersBtn);
      }
      document.getElementById("search-input").focus();
    } else if (e.key === "Escape") {
      if (mqMobile.matches && activeSheet !== null) {
        e.preventDefault();
        closeSheet();
      } else {
        selected = null;
        updateMobilePeek();
        draw();
      }
    }
  });

  resize();
  updateFilterBadge();
  if (nodes.length) {
    const firstBp = nodes.find(n => n.kind === "blueprint" && n.has_visual) || nodes[0];
    selected = firstBp;
    chordBlueprint = firstBp;
    renderInspector(firstBp);
    renderChord();
    updateMobilePeek();
    draw();
  }
})();
</script>
</body>
</html>
"""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="dstack_aesthetics_atlas.py",
        description="Export a self-contained interactive 2D Visual Taste-Space Atlas HTML from AestheticsDB.",
    )
    ap.add_argument("--db", default=None, help="Path to LanceDB directory (default: $DSTACK_AESTHETICS_DB or ~/.dstack/aesthetics.lance).")
    ap.add_argument("--out", required=True, help="Output self-contained HTML path.")
    ap.add_argument("--title", default="dstack AestheticsDB — 2D Visual Taste-Space Atlas")
    ap.add_argument("--max-items", type=int, default=2000)
    ap.add_argument("--thumb-dim", type=int, default=128)
    args = ap.parse_args(argv)
    res = build_taste_atlas(
        db_path=args.db,
        out_html=args.out,
        title=args.title,
        max_items=args.max_items,
        thumb_dim=args.thumb_dim,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
