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
<html lang="en" data-theme="darkroom">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />
<title>__ATLAS_TITLE__</title>
<style>
:root {
  color-scheme: dark;
  --bg: #0C0E13;
  --bg-radial: radial-gradient(ellipse 88% 78% at 50% 44%, #171C28 0%, #0C0E13 64%, #06070A 100%);
  --grid-dot: rgba(244, 240, 232, 0.085);
  --grid-cross: rgba(244, 240, 232, 0.042);

  --glass: rgba(17, 20, 27, 0.78);
  --glass-strong: rgba(15, 18, 25, 0.88);
  --glass-sheet: rgba(12, 15, 22, 0.96);
  --glass-border: rgba(255, 255, 255, 0.11);
  --glass-border-strong: rgba(255, 255, 255, 0.22);
  --glass-highlight: inset 0 1px 0 rgba(255, 255, 255, 0.08);
  --backdrop-scrim: rgba(4, 6, 10, 0.62);

  --surface: rgba(255, 255, 255, 0.048);
  --surface-hover: rgba(255, 255, 255, 0.092);
  --surface-active: rgba(255, 255, 255, 0.14);
  --input-bg: rgba(8, 10, 15, 0.72);
  --card-bg: rgba(255, 255, 255, 0.036);
  --seg-bg: rgba(7, 9, 14, 0.64);
  --seg-thumb: rgba(255, 255, 255, 0.15);
  --seg-thumb-border: rgba(255, 255, 255, 0.18);

  --ink: #F4F0E8;
  --ink-muted: #9FA4B0;
  --ink-dim: #7E8492;
  --rule: rgba(255, 255, 255, 0.10);

  --accent: #D95538;
  --accent-btn: #C84528;
  --accent-btn-hover: #DD5638;
  --cobalt: #5E9BFF;
  --cobalt-btn: #2563EB;
  --cobalt-btn-hover: #3B7BFF;
  --forest: #34D399;
  --good-bg: rgba(52, 211, 153, 0.15);
  --good-ink: #6EE7B7;

  --code-bg: rgba(7, 9, 13, 0.86);
  --code-ink: #EAE5DC;
  --tip-bg: rgba(12, 15, 22, 0.93);
  --tip-ink: #F4F0E8;
  --tip-meta: #A6ACB9;
  --toast-bg: rgba(16, 20, 28, 0.94);
  --toast-ink: #F4F0E8;

  --shadow-island: 0 16px 48px rgba(0, 0, 0, 0.44), 0 2px 8px rgba(0, 0, 0, 0.24);
  --shadow-soft: 0 8px 26px rgba(0, 0, 0, 0.36);

  --mono: ui-monospace, "SF Mono", SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  --sans: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  --serif: "Charter", "Bitstream Charter", "Iowan Old Style", Georgia, "Palatino Linotype", serif;

  --radius-island: 14px;
  --radius-panel: 16px;
  --radius-card: 12px;
  --radius-pill: 999px;

  --left-w: 268px;
  --right-w: 332px;
  --header-bottom: 66px;
  --target-size: 32px;

  --ease-out: cubic-bezier(0.22, 1, 0.36, 1);
  --spring-sheet: linear(0, 0.009, 0.035 2.1%, 0.141 4.4%, 0.723 12.9%, 0.938 16.7%, 1.017 18.8%, 1.041 20.5%, 1.042 22.3%, 1.011 28.4%, 0.997 33.7%, 0.999 42.3%, 1);
  --spring-snappy: linear(0, 0.012, 0.048 2.2%, 0.188 4.6%, 0.764 13.2%, 0.962 17.4%, 1.028 20.3%, 1.031 22.8%, 1.004 31.2%, 0.998 39.6%, 1);
}

:root[data-theme="paper"] {
  color-scheme: light;
  --bg: #F4F0E8;
  --bg-radial: radial-gradient(ellipse 88% 78% at 50% 44%, #FCF9F3 0%, #F4F0E8 64%, #E8E1D3 100%);
  --grid-dot: rgba(20, 23, 28, 0.11);
  --grid-cross: rgba(20, 23, 28, 0.055);

  --glass: rgba(250, 247, 241, 0.80);
  --glass-strong: rgba(252, 250, 246, 0.90);
  --glass-sheet: rgba(250, 247, 241, 0.97);
  --glass-border: rgba(20, 23, 28, 0.12);
  --glass-border-strong: rgba(20, 23, 28, 0.25);
  --glass-highlight: inset 0 1px 0 rgba(255, 255, 255, 0.76);
  --backdrop-scrim: rgba(20, 23, 28, 0.40);

  --surface: rgba(20, 23, 28, 0.045);
  --surface-hover: rgba(20, 23, 28, 0.085);
  --surface-active: rgba(255, 255, 255, 0.86);
  --input-bg: rgba(255, 255, 255, 0.82);
  --card-bg: rgba(255, 255, 255, 0.66);
  --seg-bg: rgba(20, 23, 28, 0.07);
  --seg-thumb: #FFFFFF;
  --seg-thumb-border: rgba(20, 23, 28, 0.12);

  --ink: #14171C;
  --ink-muted: #4E535C;
  --ink-dim: #60656F;
  --rule: rgba(20, 23, 28, 0.11);

  --accent: #C84528;
  --accent-btn: #C44024;
  --accent-btn-hover: #AC351B;
  --cobalt: #0E44B8;
  --cobalt-btn: #0E44B8;
  --cobalt-btn-hover: #0B3593;
  --forest: #1B6B46;
  --good-bg: rgba(27, 107, 70, 0.13);
  --good-ink: #135235;

  --code-bg: #151820;
  --code-ink: #ECE8DF;
  --tip-bg: rgba(20, 23, 28, 0.93);
  --tip-ink: #FAF7F1;
  --tip-meta: #C7C2B8;
  --toast-bg: rgba(20, 23, 28, 0.94);
  --toast-ink: #FAF7F1;

  --shadow-island: 0 14px 42px rgba(20, 23, 28, 0.12), 0 2px 6px rgba(20, 23, 28, 0.06);
  --shadow-soft: 0 8px 22px rgba(20, 23, 28, 0.10);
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
  overflow: hidden;
  overflow-wrap: break-word;
  -webkit-text-size-adjust: 100%;
  -webkit-font-smoothing: antialiased;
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

/* Smooth View Transition for Darkroom <-> Paper substrate switch */
::view-transition-old(root),
::view-transition-new(root) {
  animation-duration: 0.34s;
  animation-timing-function: cubic-bezier(0.22, 1, 0.36, 1);
}

/* App Shell — Full-bleed viewport container */
.app {
  position: relative;
  width: 100%;
  height: 100dvh;
  overflow: hidden;
  --left-space: calc(var(--left-w) + 14px);
  --right-space: calc(var(--right-w) + 14px);
}
.app.left-collapsed { --left-space: 0px; }
.app.right-collapsed { --right-space: 0px; }

/* Full-Bleed Edge-to-Edge Optical Light-Table Stage */
main.stage {
  position: fixed;
  inset: 0;
  z-index: 1;
  overflow: hidden;
  background-color: var(--bg);
  background-image:
    radial-gradient(circle, var(--grid-dot) 1px, transparent 1.1px),
    linear-gradient(to right, var(--grid-cross) 1px, transparent 1px),
    linear-gradient(to bottom, var(--grid-cross) 1px, transparent 1px),
    var(--bg-radial);
  background-size: 26px 26px, 130px 130px, 130px 130px, 100% 100%;
  background-position: center center;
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

/* Floating Glass Surface Mixin */
.glass-surface {
  background: var(--glass);
  backdrop-filter: blur(22px) saturate(1.35);
  -webkit-backdrop-filter: blur(22px) saturate(1.35);
  border: 1px solid var(--glass-border);
  box-shadow: var(--shadow-island), var(--glass-highlight);
}

/* Top Floating Island Header */
header#app-header {
  position: fixed;
  top: max(12px, env(safe-area-inset-top, 0px));
  left: max(14px, env(safe-area-inset-left, 0px));
  right: max(14px, env(safe-area-inset-right, 0px));
  z-index: 30;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  min-block-size: 52px;
  padding: 6px 12px;
  border-radius: var(--radius-island);
  background: var(--glass);
  backdrop-filter: blur(22px) saturate(1.35);
  -webkit-backdrop-filter: blur(22px) saturate(1.35);
  border: 1px solid var(--glass-border);
  box-shadow: var(--shadow-island), var(--glass-highlight);
}

.brand {
  display: flex;
  align-items: center;
  gap: 9px;
  min-width: 0;
  flex: 1 1 auto;
}
.brand-mark {
  width: 20px;
  height: 20px;
  flex-shrink: 0;
  color: var(--ink);
}
.brand-mark .reticle-core {
  fill: var(--accent);
  stroke: none;
}
.brand h1 {
  margin: 0;
  font-family: var(--serif);
  font-size: clamp(0.92rem, 0.84rem + 0.45vw, 1.06rem);
  font-weight: 600;
  letter-spacing: -0.012em;
  line-height: 1.2;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.lbl-short { display: none; }
.brand .badge {
  font-family: var(--mono);
  font-size: 11px;
  font-variant-numeric: tabular-nums;
  color: var(--ink-muted);
  background: var(--surface);
  border: 1px solid var(--glass-border);
  padding: 3px 9px;
  border-radius: var(--radius-pill);
  white-space: nowrap;
  flex-shrink: 0;
}

.head-controls {
  display: flex;
  align-items: center;
  gap: 7px;
  flex-shrink: 0;
}
.head-sep {
  width: 1px;
  height: 20px;
  background: var(--glass-border);
  margin: 0 2px;
}

/* Sliding Segmented Control (Space Mode & Mobile Sheet Tabs) */
.seg {
  position: relative;
  display: inline-grid;
  grid-template-columns: 1fr 1fr;
  align-items: stretch;
  background: var(--seg-bg);
  border: 1px solid var(--glass-border);
  border-radius: var(--radius-pill);
  padding: 3px;
  isolation: isolate;
}
.seg-thumb {
  position: absolute;
  top: 3px;
  bottom: 3px;
  left: 3px;
  width: calc(50% - 3px);
  border-radius: var(--radius-pill);
  background: var(--seg-thumb);
  border: 1px solid var(--seg-thumb-border);
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.18);
  z-index: 0;
  pointer-events: none;
  transform: translateX(0%);
  transition: transform 0.34s var(--ease-out);
}
@supports (transition-timing-function: linear(0, 1)) {
  .seg-thumb { transition-timing-function: var(--spring-snappy); }
}
.seg[data-active="1"] .seg-thumb {
  transform: translateX(100%);
}
.seg button {
  position: relative;
  z-index: 1;
  border: 0;
  background: transparent;
  color: var(--ink-muted);
  font-family: var(--sans);
  font-size: 12px;
  font-weight: 600;
  min-block-size: max(30px, var(--target-size));
  padding: 4px 13px;
  border-radius: var(--radius-pill);
  cursor: pointer;
  white-space: nowrap;
  transition: color 0.18s ease, scale 0.14s ease;
}
.seg button:hover { color: var(--ink); }
.seg button.active { color: var(--ink); }
.seg button:active { scale: 0.96; }

/* Studio Buttons & Pill Chrome */
.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  border: 1px solid var(--glass-border);
  background: var(--surface);
  color: var(--ink);
  font-family: var(--sans);
  font-size: 12px;
  font-weight: 600;
  min-block-size: max(32px, var(--target-size));
  min-inline-size: var(--target-size);
  padding: 6px 12px;
  border-radius: var(--radius-pill);
  cursor: pointer;
  white-space: nowrap;
  text-decoration: none;
  transition: background-color 0.16s ease, border-color 0.16s ease, color 0.16s ease, scale 0.14s var(--ease-out);
}
.btn:hover {
  background: var(--surface-hover);
  border-color: var(--glass-border-strong);
}
.btn:active { scale: 0.96; }

.btn.primary {
  background: var(--cobalt-btn);
  color: #FFFFFF;
  border-color: transparent;
  box-shadow: 0 2px 12px rgba(37, 99, 235, 0.30);
}
.btn.primary:hover { background: var(--cobalt-btn-hover); }

.btn.accent {
  background: var(--accent-btn);
  color: #FFFFFF;
  border-color: transparent;
  box-shadow: 0 2px 12px rgba(217, 85, 56, 0.34);
}
.btn.accent:hover { background: var(--accent-btn-hover); }

.btn.panel-toggle {
  padding: 5px 11px;
  color: var(--ink-muted);
}
.btn.panel-toggle .ind-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--ink-dim);
  transition: background-color 0.18s ease, box-shadow 0.18s ease;
}
.btn.panel-toggle[aria-pressed="true"] {
  color: var(--ink);
  background: var(--surface-active);
  border-color: var(--glass-border-strong);
}
.btn.panel-toggle[aria-pressed="true"] .ind-dot {
  background: var(--cobalt);
  box-shadow: 0 0 8px var(--cobalt);
}

.btn.icon-pill {
  padding: 0;
  width: max(34px, var(--target-size));
  height: max(34px, var(--target-size));
  border-radius: var(--radius-pill);
}
.theme-icon-sun, .theme-icon-moon {
  width: 16px;
  height: 16px;
  display: block;
}
:root[data-theme="darkroom"] .theme-icon-moon { display: none; }
:root[data-theme="paper"] .theme-icon-sun { display: none; }

/* Floating Left & Right Glass Panels (Desktop > 900px) */
aside.left, aside.right {
  position: fixed;
  top: calc(var(--header-bottom, 66px) + 12px);
  bottom: 14px;
  z-index: 25;
  border-radius: var(--radius-panel);
  background: var(--glass);
  backdrop-filter: blur(22px) saturate(1.35);
  -webkit-backdrop-filter: blur(22px) saturate(1.35);
  border: 1px solid var(--glass-border);
  box-shadow: var(--shadow-island), var(--glass-highlight);
  overflow-y: auto;
  overflow-x: hidden;
  padding: 14px;
  overscroll-behavior: contain;
  -webkit-overflow-scrolling: touch;
  scrollbar-width: thin;
  transition:
    transform 0.42s var(--ease-out),
    opacity 0.24s ease;
}
@supports (transition-timing-function: linear(0, 1)) {
  aside.left, aside.right {
    transition-timing-function: var(--spring-sheet), ease;
  }
}

aside.left {
  left: 14px;
  width: var(--left-w);
}
aside.right {
  right: 14px;
  width: var(--right-w);
  display: flex;
  flex-direction: column;
  gap: 12px;
}

@media (min-width: 901px) {
  .app.left-collapsed aside.left {
    transform: translateX(calc(-100% - 24px));
    opacity: 0;
    pointer-events: none;
  }
  .app.right-collapsed aside.right {
    transform: translateX(calc(100% + 24px));
    opacity: 0;
    pointer-events: none;
  }
}

.panel-head-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 10px;
}
.section-lbl {
  font-family: var(--mono);
  font-size: 10px;
  text-transform: uppercase;
  letter-spacing: 0.09em;
  color: var(--ink-muted);
  margin: 14px 0 7px;
  font-weight: 700;
}
.section-lbl:first-child { margin-top: 0; }
.link-clear {
  border: 0;
  background: transparent;
  color: var(--accent);
  font-family: var(--mono);
  font-size: 10.5px;
  font-weight: 700;
  padding: 2px 6px;
  border-radius: 6px;
  cursor: pointer;
}
.link-clear:hover { background: var(--surface-hover); }
.link-clear[hidden] { display: none; }

.search-wrap {
  position: relative;
  display: flex;
  align-items: center;
}
.search-icon {
  position: absolute;
  left: 10px;
  width: 14px;
  height: 14px;
  color: var(--ink-muted);
  pointer-events: none;
}
.kbd-hint {
  position: absolute;
  right: 9px;
  font-family: var(--mono);
  font-size: 10px;
  color: var(--ink-muted);
  background: var(--surface);
  border: 1px solid var(--glass-border);
  border-radius: 5px;
  padding: 1px 5px;
  pointer-events: none;
}

input[type="search"], select {
  width: 100%;
  min-block-size: max(36px, var(--target-size));
  padding: 8px 11px;
  border-radius: 10px;
  border: 1px solid var(--glass-border);
  background: var(--input-bg);
  color: var(--ink);
  font-family: var(--sans);
  font-size: 13px;
  transition: border-color 0.16s ease, box-shadow 0.16s ease;
}
input[type="search"] {
  padding-left: 31px;
  padding-right: 28px;
}
input[type="search"]::placeholder { color: var(--ink-dim); }
input[type="search"]:focus, select:focus {
  border-color: var(--cobalt);
  box-shadow: 0 0 0 2px color-mix(in oklab, var(--cobalt) 25%, transparent);
  outline: none;
}

.check-row {
  display: flex;
  align-items: center;
  gap: 9px;
  min-block-size: max(30px, var(--target-size));
  padding: 2px 4px;
  border-radius: 8px;
  font-size: 12.5px;
  color: var(--ink);
  cursor: pointer;
  transition: background-color 0.14s ease;
}
.check-row:hover { background: var(--surface); }
.check-row input[type="checkbox"] {
  width: 16px;
  height: 16px;
  accent-color: var(--cobalt);
  flex-shrink: 0;
  cursor: pointer;
}

.fam-list { display: flex; flex-direction: column; gap: 3px; }
.fam-chip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  min-block-size: max(30px, var(--target-size));
  padding: 5px 9px;
  border-radius: 9px;
  border: 1px solid transparent;
  background: transparent;
  cursor: pointer;
  font-family: var(--sans);
  font-size: 12px;
  text-align: left;
  color: var(--ink);
  width: 100%;
  transition: background-color 0.14s ease, border-color 0.14s ease, scale 0.12s ease;
}
.fam-chip:hover { background: var(--surface-hover); }
.fam-chip:active { scale: 0.98; }
.fam-chip.active {
  background: var(--surface-active);
  border-color: var(--glass-border-strong);
  font-weight: 600;
}
.fam-chip .dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  flex-shrink: 0;
  box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.18);
  forced-color-adjust: none;
}
.fam-chip .name {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.fam-chip .cnt {
  font-family: var(--mono);
  font-variant-numeric: tabular-nums;
  font-size: 11px;
  color: var(--ink-muted);
}

/* Floating Glass Canvas Control Rail */
.canvas-rail {
  position: fixed;
  top: calc(var(--header-bottom, 66px) + 12px);
  right: 14px;
  z-index: 26;
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 5px;
  border-radius: 15px;
  background: var(--glass);
  backdrop-filter: blur(22px) saturate(1.35);
  -webkit-backdrop-filter: blur(22px) saturate(1.35);
  border: 1px solid var(--glass-border);
  box-shadow: var(--shadow-soft), var(--glass-highlight);
  transform: translateX(calc(-1 * var(--right-space)));
  transition: transform 0.42s var(--ease-out);
}
@supports (transition-timing-function: linear(0, 1)) {
  .canvas-rail { transition-timing-function: var(--spring-sheet); }
}

.rail-btn {
  width: 40px;
  height: 40px;
  padding: 0;
  border-radius: 10px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--ink);
  font-size: 16px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: background-color 0.15s ease, border-color 0.15s ease, scale 0.14s var(--ease-out);
}
@media (pointer: coarse) {
  .rail-btn { width: 44px; height: 44px; }
}
.rail-btn:hover {
  background: var(--surface-hover);
  border-color: var(--glass-border);
}
.rail-btn:active { scale: 0.94; }
.rail-btn.accent {
  background: var(--accent-btn);
  color: #FFFFFF;
  border-color: transparent;
  box-shadow: 0 2px 10px rgba(217, 85, 56, 0.36);
}
.rail-btn.accent:hover { background: var(--accent-btn-hover); }
.rail-btn .rail-txt {
  font-family: var(--mono);
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.02em;
}

/* Whisper-Quiet Floating HUD Pill */
.hud-bottom {
  position: fixed;
  left: 50%;
  bottom: 16px;
  z-index: 20;
  transform: translateX(calc(-50% + (var(--left-space) - var(--right-space)) * 0.5));
  display: flex;
  align-items: center;
  gap: 8px;
  max-width: calc(100% - 28px);
  background: var(--glass);
  backdrop-filter: blur(18px) saturate(1.3);
  -webkit-backdrop-filter: blur(18px) saturate(1.3);
  border: 1px solid var(--glass-border);
  box-shadow: var(--shadow-soft), var(--glass-highlight);
  border-radius: var(--radius-pill);
  padding: 6px 14px;
  font-family: var(--mono);
  font-variant-numeric: tabular-nums;
  font-size: 11px;
  color: var(--ink-muted);
  pointer-events: none;
  white-space: nowrap;
  transition: transform 0.42s var(--ease-out);
}
@supports (transition-timing-function: linear(0, 1)) {
  .hud-bottom { transition-timing-function: var(--spring-sheet); }
}

/* Hover Specimen Tooltip */
.hover-tip {
  position: fixed;
  pointer-events: none;
  z-index: 38;
  max-width: 280px;
  background: var(--tip-bg);
  color: var(--tip-ink);
  backdrop-filter: blur(16px) saturate(1.3);
  -webkit-backdrop-filter: blur(16px) saturate(1.3);
  border: 1px solid var(--glass-border-strong);
  border-radius: 11px;
  padding: 9px 12px;
  font-size: 12px;
  box-shadow: 0 14px 36px rgba(0, 0, 0, 0.36);
  opacity: 0;
  visibility: hidden;
  transform: translateY(5px) scale(0.97);
  transition: opacity 0.14s ease, transform 0.16s var(--ease-out), visibility 0s linear 0.14s;
}
.hover-tip.visible {
  opacity: 1;
  visibility: visible;
  transform: translateY(0) scale(1);
  transition: opacity 0.14s ease, transform 0.18s var(--ease-out), visibility 0s linear 0s;
}
.hover-tip-head {
  display: flex;
  align-items: center;
  gap: 7px;
  margin-bottom: 3px;
}
.hover-tip-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
  forced-color-adjust: none;
}
.hover-tip strong {
  display: block;
  font-size: 12.5px;
  line-height: 1.25;
}
.hover-tip .meta {
  font-family: var(--mono);
  font-size: 10.5px;
  color: var(--tip-meta);
}

/* Specimen Inspector & Chord Cards */
.card {
  background: var(--card-bg);
  border: 1px solid var(--glass-border);
  border-radius: var(--radius-card);
  padding: 12px;
}
:root[data-theme="darkroom"] #inspector {
  background:
    radial-gradient(ellipse 95% 48% at 50% 0%, color-mix(in oklab, var(--specimen-glow, #5E9BFF) 20%, transparent), transparent 72%),
    var(--card-bg);
}
.preview-box {
  width: 100%;
  aspect-ratio: 16 / 10;
  max-height: 162px;
  border-radius: 9px;
  overflow: hidden;
  background: var(--input-bg);
  border: 1px solid var(--glass-border);
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 10px;
  position: relative;
  box-shadow: 0 12px 32px -10px var(--specimen-glow, rgba(94, 155, 255, 0.30));
}
.preview-box img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.spec-title {
  font-family: var(--serif);
  font-weight: 600;
  font-size: 15.5px;
  line-height: 1.24;
  letter-spacing: -0.01em;
}
.spec-id {
  font-family: var(--mono);
  font-size: 10.5px;
  color: var(--ink-muted);
  margin: 4px 0 8px;
  overflow-wrap: anywhere;
}
.swatch-strip { display: flex; gap: 5px; margin: 9px 0; }
.swatch {
  flex: 1;
  min-height: max(28px, calc(var(--target-size) * 0.85));
  border-radius: 7px;
  border: 1px solid rgba(255, 255, 255, 0.18);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.16);
  cursor: pointer;
  padding: 0;
  position: relative;
  forced-color-adjust: none;
  transition: transform 0.16s var(--ease-out), border-color 0.14s ease;
}
:root[data-theme="paper"] .swatch { border-color: rgba(20, 23, 28, 0.18); }
.swatch:hover { transform: translateY(-2px) scale(1.04); z-index: 2; }
.swatch:active { transform: scale(0.95); }
.swatch::after {
  content: attr(data-hex);
  position: absolute;
  left: 50%;
  bottom: calc(100% + 5px);
  transform: translateX(-50%) translateY(3px);
  background: var(--tip-bg);
  color: var(--tip-ink);
  border: 1px solid var(--glass-border-strong);
  font-family: var(--mono);
  font-size: 10px;
  padding: 2px 6px;
  border-radius: 5px;
  white-space: nowrap;
  opacity: 0;
  pointer-events: none;
  transition: opacity 0.14s ease, transform 0.14s ease;
}
.swatch:hover::after, .swatch:focus-visible::after {
  opacity: 1;
  transform: translateX(-50%) translateY(0);
}

.stat-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 6px;
  margin: 9px 0;
}
.stat-cell {
  background: var(--surface);
  border: 1px solid var(--glass-border);
  border-radius: 9px;
  padding: 7px 6px;
  text-align: center;
}
.stat-cell span {
  display: block;
  font-family: var(--mono);
  font-size: 9.5px;
  letter-spacing: 0.06em;
  color: var(--ink-muted);
  text-transform: uppercase;
  margin-bottom: 2px;
}
.stat-cell strong {
  font-family: var(--mono);
  font-variant-numeric: tabular-nums;
  font-size: 13px;
  color: var(--ink);
}

.prompt-box {
  font-family: var(--mono);
  font-size: 11px;
  line-height: 1.48;
  background: var(--code-bg);
  color: var(--code-ink);
  border: 1px solid var(--glass-border);
  border-radius: 9px;
  padding: 10px 11px;
  max-height: 165px;
  overflow-y: auto;
  white-space: pre-wrap;
  word-break: break-word;
  overflow-wrap: anywhere;
}

.chord-row {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 7px 0;
  border-bottom: 1px solid var(--rule);
  font-size: 12px;
}
.chord-row:last-child { border-bottom: 0; }
.chord-row input[type="range"] {
  width: 78px;
  accent-color: var(--cobalt);
}
.btn-row { display: flex; gap: 6px; flex-wrap: wrap; margin-top: 9px; }
.btn-row.chord-actions { gap: 4px; }
.btn-row.chord-actions .btn {
  padding: 5px 7.5px;
  font-size: 10.75px;
  min-inline-size: 0;
}
.pill {
  display: inline-flex;
  align-items: center;
  font-family: var(--mono);
  font-size: 10px;
  padding: 2px 7px;
  border-radius: 6px;
  background: var(--surface);
  border: 1px solid var(--glass-border);
  color: var(--ink);
  margin: 0 4px 4px 0;
}
.pill.good {
  background: var(--good-bg);
  border-color: color-mix(in oklab, var(--forest) 35%, transparent);
  color: var(--good-ink);
}

.mobile-only { display: none; }
.mobile-backdrop { display: none; }
.mobile-peek { display: none; }
.mobile-dock { display: none; }

/* Floating Glass Toast */
.toast-region {
  position: fixed;
  top: calc(var(--header-bottom, 66px) + 12px);
  left: 50%;
  transform: translateX(-50%);
  z-index: 90;
  pointer-events: none;
  max-width: min(92vw, 420px);
}
.toast {
  background: var(--toast-bg);
  color: var(--toast-ink);
  backdrop-filter: blur(18px) saturate(1.3);
  -webkit-backdrop-filter: blur(18px) saturate(1.3);
  border: 1px solid var(--glass-border-strong);
  border-radius: var(--radius-pill);
  padding: 9px 17px;
  font-family: var(--mono);
  font-size: 12px;
  font-weight: 600;
  box-shadow: 0 14px 36px rgba(0, 0, 0, 0.36);
  opacity: 0;
  transform: translateY(-10px) scale(0.95);
  transition: opacity 0.18s ease, transform 0.32s var(--ease-out);
  text-align: center;
}
@supports (transition-timing-function: linear(0, 1)) {
  .toast { transition-timing-function: ease, var(--spring-snappy); }
}
.toast.show {
  opacity: 1;
  transform: translateY(0) scale(1);
}
.toast.error {
  background: #8B2616;
  color: #FFF7F5;
  border-color: rgba(255, 255, 255, 0.22);
}

@media (max-width: 1180px) and (min-width: 901px) {
  :root {
    --left-w: 236px;
    --right-w: 294px;
  }
}

/* Mobile & Tablet Responsive Glass Chrome (<= 900px) */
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

  header#app-header {
    top: max(8px, env(safe-area-inset-top, 0px));
    left: max(8px, env(safe-area-inset-left, 0px));
    right: max(8px, env(safe-area-inset-right, 0px));
    min-block-size: 52px;
    padding: 4px 8px;
    gap: 6px;
    border-radius: 14px;
  }
  .brand { gap: 6px; }
  .brand-mark { width: 17px; height: 17px; }
  .brand h1 { font-size: clamp(0.8rem, 3.6vw, 0.98rem); }
  .brand .badge { font-size: 10.5px; padding: 2px 7px; }
  .head-controls { gap: 5px; }
  .seg { padding: 2px; }
  .seg-thumb { top: 2px; bottom: 2px; left: 2px; width: calc(50% - 2px); }
  .seg button {
    min-block-size: 44px;
    min-inline-size: 44px;
    padding: 0 9px;
    font-size: 11.5px;
  }
  .btn.icon-pill {
    width: 44px;
    height: 44px;
    min-block-size: 44px;
    min-inline-size: 44px;
  }

  .canvas-rail {
    top: calc(var(--header-bottom, 64px) + 10px);
    right: max(8px, env(safe-area-inset-right, 0px));
    transform: none !important;
    padding: 4px;
    gap: 5px;
    border-radius: 14px;
  }
  .rail-btn {
    width: 44px;
    height: 44px;
    font-size: 18px;
    border-radius: 10px;
  }

  .hud-bottom {
    top: calc(var(--header-bottom, 64px) + 10px);
    left: max(8px, env(safe-area-inset-left, 0px));
    bottom: auto;
    transform: none !important;
    max-width: calc(100% - 76px);
    padding: 6px 11px;
    font-size: 10.5px;
    line-height: 1.25;
  }
  .hud-sep, .hud-hint { display: none; }

  /* Floating Selected-Plate Peek Card */
  .mobile-peek {
    position: fixed;
    left: max(10px, env(safe-area-inset-left, 0px));
    right: max(10px, env(safe-area-inset-right, 0px));
    bottom: calc(max(10px, env(safe-area-inset-bottom, 0px)) + 64px);
    z-index: 28;
    display: flex;
    align-items: center;
    gap: 10px;
    min-block-size: 56px;
    padding: 6px 8px 6px 10px;
    border-radius: 15px;
    background: var(--glass-strong);
    backdrop-filter: blur(22px) saturate(1.35);
    -webkit-backdrop-filter: blur(22px) saturate(1.35);
    border: 1px solid var(--glass-border-strong);
    box-shadow: var(--shadow-island), var(--glass-highlight);
    cursor: pointer;
    opacity: 1;
    translate: 0 0;
    transition:
      display 0.28s,
      opacity 0.22s ease-out,
      translate 0.36s var(--ease-out);
    transition-behavior: allow-discrete;
  }
  @supports (transition-timing-function: linear(0, 1)) {
    .mobile-peek { transition-timing-function: linear, ease-out, var(--spring-snappy); }
  }
  @starting-style {
    .mobile-peek {
      opacity: 0;
      translate: 0 18px;
    }
  }
  .mobile-peek[hidden] {
    display: none;
    opacity: 0;
    translate: 0 18px;
  }
  .peek-thumb {
    width: 40px;
    height: 40px;
    border-radius: 8px;
    overflow: hidden;
    flex-shrink: 0;
    border: 1px solid var(--glass-border-strong);
    background: var(--input-bg);
    display: flex;
  }
  .peek-thumb img { width: 100%; height: 100%; object-fit: cover; display: block; }
  .peek-meta { flex: 1; min-width: 0; }
  .peek-title {
    font-family: var(--serif);
    font-size: 13.5px;
    font-weight: 600;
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

  /* Floating Frosted-Glass Bottom Navigation Dock */
  .mobile-dock {
    position: fixed;
    left: max(10px, env(safe-area-inset-left, 0px));
    right: max(10px, env(safe-area-inset-right, 0px));
    bottom: max(10px, env(safe-area-inset-bottom, 0px));
    z-index: 30;
    display: flex;
    align-items: stretch;
    gap: 6px;
    padding: 5px;
    border-radius: 18px;
    background: var(--glass-strong);
    backdrop-filter: blur(22px) saturate(1.35);
    -webkit-backdrop-filter: blur(22px) saturate(1.35);
    border: 1px solid var(--glass-border);
    box-shadow: var(--shadow-island), var(--glass-highlight);
  }
  .dock-btn {
    flex: 1 1 0;
    min-width: 0;
    min-block-size: 46px;
    padding: 6px 8px;
    border-radius: 13px;
    border: 1px solid transparent;
    background: transparent;
    color: var(--ink);
    font-family: var(--sans);
    font-size: 12.5px;
    font-weight: 600;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    cursor: pointer;
    transition: background-color 0.16s ease, border-color 0.16s ease, scale 0.14s var(--ease-out);
  }
  .dock-btn:active { scale: 0.96; }
  .dock-btn[aria-expanded="true"] {
    background: var(--surface-active);
    border-color: var(--glass-border-strong);
  }
  .dock-badge {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-width: 18px;
    height: 18px;
    padding: 0 5px;
    border-radius: var(--radius-pill);
    background: var(--accent-btn);
    color: #FFFFFF;
    font-family: var(--mono);
    font-size: 10px;
    font-weight: 700;
  }
  .dock-badge[hidden] { display: none; }

  /* Frosted Backdrop Scrim */
  .mobile-backdrop {
    display: block;
    position: fixed;
    inset: 0;
    z-index: 40;
    background: var(--backdrop-scrim);
    backdrop-filter: blur(5px);
    -webkit-backdrop-filter: blur(5px);
    opacity: 0;
    pointer-events: none;
    transition: opacity 0.24s ease;
  }
  .mobile-backdrop.open {
    opacity: 1;
    pointer-events: auto;
  }

  /* Spring-Animated Glass Filters Drawer */
  aside.left {
    position: fixed;
    top: 0;
    bottom: 0;
    left: 0;
    z-index: 50;
    width: min(86vw, 330px);
    height: 100svh;
    border-radius: 0 20px 20px 0;
    background: var(--glass-sheet);
    border-left: 0;
    padding: 0 max(14px, env(safe-area-inset-right, 0px)) max(26px, env(safe-area-inset-bottom, 0px)) max(14px, env(safe-area-inset-left, 0px));
    transform: translateX(-105%);
    opacity: 1;
    visibility: hidden;
    transition: transform 0.42s var(--ease-out), visibility 0s linear 0.42s;
  }
  @supports (transition-timing-function: linear(0, 1)) {
    aside.left { transition-timing-function: var(--spring-sheet), linear; }
  }
  aside.left.is-open {
    transform: translateX(0);
    visibility: visible;
    transition: transform 0.44s var(--ease-out), visibility 0s linear 0s;
  }
  @supports (transition-timing-function: linear(0, 1)) {
    aside.left.is-open { transition-timing-function: var(--spring-sheet), linear; }
  }

  /* Spring-Animated Glass Bottom Sheet */
  aside.right {
    position: fixed;
    top: auto;
    left: 0;
    right: 0;
    bottom: 0;
    width: 100%;
    z-index: 50;
    max-block-size: 84dvh;
    border-left: 0;
    border-right: 0;
    border-bottom: 0;
    border-radius: 22px 22px 0 0;
    background: var(--glass-sheet);
    padding: 0 max(14px, env(safe-area-inset-right, 0px)) max(22px, env(safe-area-inset-bottom, 0px)) max(14px, env(safe-area-inset-left, 0px));
    transform: translateY(105%);
    opacity: 1;
    visibility: hidden;
    transition: transform 0.42s var(--ease-out), visibility 0s linear 0.42s;
  }
  @supports (transition-timing-function: linear(0, 1)) {
    aside.right { transition-timing-function: var(--spring-sheet), linear; }
  }
  aside.right.is-open {
    transform: translateY(0);
    visibility: visible;
    transition: transform 0.44s var(--ease-out), visibility 0s linear 0s;
  }
  @supports (transition-timing-function: linear(0, 1)) {
    aside.right.is-open { transition-timing-function: var(--spring-sheet), linear; }
  }
  aside.right[data-mobile-tab="inspector"] #chord-card { display: none; }
  aside.right[data-mobile-tab="chord"] #inspector { display: none; }

  .sheet-header {
    position: sticky;
    top: 0;
    z-index: 6;
    background: var(--glass-sheet);
    backdrop-filter: blur(18px);
    -webkit-backdrop-filter: blur(18px);
    border-bottom: 1px solid var(--glass-border);
    margin: 0 -14px 12px;
    padding: 10px 14px;
    padding-top: max(12px, env(safe-area-inset-top, 0px));
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  aside.right .sheet-header { padding-top: 9px; }
  .sheet-grabber {
    width: 40px;
    height: 4px;
    border-radius: var(--radius-pill);
    background: var(--glass-border-strong);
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
    font-size: 16.5px;
    font-weight: 600;
  }
  .sheet-actions { display: flex; align-items: center; gap: 6px; }
  .sheet-close {
    min-width: 44px;
    min-height: 44px;
    padding: 0;
    border-radius: var(--radius-pill);
    border: 1px solid var(--glass-border);
    background: var(--surface);
    color: var(--ink);
    font-size: 20px;
    line-height: 1;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
    transition: background-color 0.14s ease, scale 0.14s ease;
  }
  .sheet-close:active { scale: 0.94; }
  .sheet-tabs {
    flex: 1;
    display: grid;
    grid-template-columns: 1fr 1fr;
    position: relative;
    background: var(--seg-bg);
    padding: 3px;
    border-radius: var(--radius-pill);
    border: 1px solid var(--glass-border);
    isolation: isolate;
  }
  .sheet-tabs .seg-thumb {
    top: 3px;
    bottom: 3px;
    left: 3px;
    width: calc(50% - 3px);
  }
  .sheet-tabs[data-active="1"] .seg-thumb {
    transform: translateX(100%);
  }
  .sheet-tab {
    position: relative;
    z-index: 1;
    min-block-size: 44px;
    border: 0;
    border-radius: var(--radius-pill);
    background: transparent;
    color: var(--ink-muted);
    font-family: var(--sans);
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
  }
  .sheet-tab.active { color: var(--ink); }

  /* Prevent iOS Safari zoom & enforce >= 44px touch targets */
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
  .btn, .swatch { min-block-size: 44px; }
  .btn { padding: 8px 14px; font-size: 13px; }
  .btn-row.chord-actions .btn { padding: 8px 11px; font-size: 12px; min-inline-size: 44px; }
  .chord-row { min-block-size: 48px; }
  .chord-row input[type="range"] { flex: 1; min-width: 90px; height: 36px; }
  .chord-remove { min-width: 44px; min-height: 44px; padding: 0 !important; }
}

@media (max-width: 360px) {
  header#app-header {
    left: max(6px, env(safe-area-inset-left, 0px));
    right: max(6px, env(safe-area-inset-right, 0px));
    padding: 4px 6px;
    gap: 4px;
  }
  .brand-mark { display: none; }
  .brand { gap: 4px; }
  .brand h1 { font-size: 12px; }
  .brand .badge { font-size: 10px; padding: 2px 5px; }
  .head-controls { gap: 4px; }
  .seg button { padding: 0 7px; font-size: 11px; min-inline-size: 44px; }
  .dock-btn { font-size: 12px; padding: 6px 4px; gap: 4px; }
}

@media (prefers-reduced-motion: reduce) {
  ::view-transition-group(*),
  ::view-transition-old(*),
  ::view-transition-new(*) {
    animation: none !important;
  }
  .seg-thumb,
  aside.left,
  aside.right,
  .canvas-rail,
  .hud-bottom,
  .mobile-backdrop,
  .mobile-peek,
  .hover-tip,
  .toast,
  .btn,
  .rail-btn,
  .dock-btn,
  .swatch {
    transition: none !important;
  }
}

@media (forced-colors: active) {
  header#app-header, aside.left, aside.right, .canvas-rail, .hud-bottom, .mobile-dock, .mobile-peek, .card {
    border: 1px solid CanvasText;
  }
  .seg-thumb { border: 2px solid Highlight; }
}
</style>
</head>
<body>
<div class="app" id="app-root">
  <header id="app-header">
    <div class="brand">
      <svg class="brand-mark" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
        <rect x="2.5" y="2.5" width="19" height="19" rx="3"/>
        <circle cx="12" cy="12" r="5"/>
        <circle class="reticle-core" cx="12" cy="12" r="1.8"/>
        <line x1="12" y1="2.5" x2="12" y2="7"/>
        <line x1="12" y1="17" x2="12" y2="21.5"/>
      </svg>
      <h1><span class="lbl-full">AestheticsDB Taste-Space Atlas</span><span class="lbl-short" aria-hidden="true">Taste-Space Atlas</span></h1>
      <span class="badge" id="hdr-counts">Loading...</span>
    </div>
    <div class="head-controls">
      <div class="seg" id="seg-space" data-active="0" role="group" aria-label="Projection space">
        <span class="seg-thumb" aria-hidden="true"></span>
        <button type="button" id="mode-text" class="active" title="Text Space (text_vec)">Text Space</button>
        <button type="button" id="mode-visual" title="Visual Space (image_vec)">Visual Space</button>
      </div>
      <button type="button" class="btn desktop-only" id="btn-fit" title="Reset camera to fit constellation">Fit</button>
      <button type="button" class="btn accent desktop-only" id="btn-wildcard" title="Fly to farthest high-craft Wildcard from selected style">
        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3l1.9 5.2L19 10l-5.1 1.8L12 17l-1.9-5.2L5 10l5.1-1.8L12 3z"/><path d="M19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8L19 16z"/></svg>
        <span>Wildcard</span>
      </button>
      <span class="head-sep desktop-only" aria-hidden="true"></span>
      <button type="button" class="btn panel-toggle desktop-only" id="btn-toggle-filters" aria-pressed="true" aria-controls="aside-left" title="Toggle Filters panel">
        <span class="ind-dot" aria-hidden="true"></span><span>Filters</span>
      </button>
      <button type="button" class="btn panel-toggle desktop-only" id="btn-toggle-inspector" aria-pressed="true" aria-controls="aside-right" title="Toggle Specimen Inspector panel">
        <span class="ind-dot" aria-hidden="true"></span><span>Inspector</span>
      </button>
      <button type="button" class="btn icon-pill" id="btn-theme" aria-label="Toggle Light-Table Paper / Darkroom mode" aria-pressed="false" title="Switch between Optical Darkroom and Archival Paper">
        <svg class="theme-icon-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <circle cx="12" cy="12" r="4"/>
          <path d="M12 2v2.5M12 19.5V22M4.93 4.93l1.77 1.77M17.3 17.3l1.77 1.77M2 12h2.5M19.5 12H22M4.93 19.07l1.77-1.77M17.3 6.7l1.77-1.77"/>
        </svg>
        <svg class="theme-icon-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>
        </svg>
      </button>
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

    <div class="panel-head-row desktop-only">
      <div class="section-lbl" style="margin:0;">Search Universe</div>
      <button type="button" class="link-clear" id="btn-clear-filters-desktop" hidden>Clear all</button>
    </div>
    <div class="section-lbl mobile-only" style="margin-top:0;">Search Universe</div>
    <div class="search-wrap">
      <svg class="search-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
      <input type="search" id="search-input" placeholder="Styles, craft, optics..." aria-label="Search styles" />
      <span class="kbd-hint desktop-only" aria-hidden="true">/</span>
    </div>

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
      <button type="button" class="rail-btn" id="btn-zoom-in" aria-label="Zoom in" title="Zoom in">
        <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
      </button>
      <button type="button" class="rail-btn" id="btn-zoom-out" aria-label="Zoom out" title="Zoom out">
        <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><line x1="5" y1="12" x2="19" y2="12"/></svg>
      </button>
      <button type="button" class="rail-btn" id="btn-fit-mobile" aria-label="Fit view" title="Fit constellation"><span class="rail-txt">Fit</span></button>
      <button type="button" class="rail-btn accent" id="btn-wildcard-mobile" aria-label="Fly to Wildcard" title="Fly to Wildcard">
        <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3l1.9 5.2L19 10l-5.1 1.8L12 17l-1.9-5.2L5 10l5.1-1.8L12 3z"/><path d="M19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8L19 16z"/></svg>
      </button>
    </div>
    <div class="hover-tip" id="hover-tip"></div>
    <div class="hud-bottom">
      <span id="hud-visible">0 visible</span>
      <span class="hud-sep">·</span>
      <span class="hud-hint">Scroll to zoom · Drag to pan · Click to inspect</span>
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
        <div class="sheet-tabs" id="sheet-tabs" data-active="0" role="tablist" aria-label="Panel view">
          <span class="seg-thumb" aria-hidden="true"></span>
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
      <div class="btn-row chord-actions" style="margin-bottom:8px;">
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
  let theme = "darkroom"; // "darkroom" | "paper"
  let activeFamily = "";
  let selected = null;
  let hovered = null;
  let chordBlueprint = null;
  let chordSrefs = []; // [{node, weight}]

  // Desktop floating panel collapse state
  let leftCollapsed = false;
  let rightCollapsed = false;

  // Brighter luminous family colors for darkroom legibility
  const DARKROOM_FAM_COLORS = {
    spatial_optical_type: "#E86648",
    editorial_grid: "#5E9BFF",
    architectural_technical: "#44B5A7",
    material_craft_3d: "#E09A48",
    photographic_darkroom: "#8B93C9",
    printmaking_archival: "#D46A97",
    packaging_industrial: "#4DC47D",
    scientific_cartographic: "#43AED4",
    cinematic_lighting: "#E6723E",
    motion_illustration: "#A98AE3",
    other: "#9FA4B0",
  };

  function famColor(famId, fallbackHex) {
    if (theme === "darkroom") return DARKROOM_FAM_COLORS[famId] || fallbackHex || "#9FA4B0";
    return fallbackHex || "#6E6A63";
  }

  // Initialize node positions & per-node spring scale state
  nodes.forEach(n => {
    n.x = n.tx;
    n.y = n.ty;
    n.sx = n.tx;
    n.sy = n.ty;
    n.visScale = 1.0;
    n.morphDelay = 0;
  });

  const rootEl = document.documentElement;
  const appRoot = document.getElementById("app-root");
  const canvas = document.getElementById("atlas");
  const ctx = canvas.getContext("2d");
  const tip = document.getElementById("hover-tip");
  const hdrCounts = document.getElementById("hdr-counts");
  const hudVisible = document.getElementById("hud-visible");
  const segSpace = document.getElementById("seg-space");
  const modeTextBtn = document.getElementById("mode-text");
  const modeVisualBtn = document.getElementById("mode-visual");
  const btnTheme = document.getElementById("btn-theme");
  const btnToggleFilters = document.getElementById("btn-toggle-filters");
  const btnToggleInspector = document.getElementById("btn-toggle-inspector");
  const btnClearDesktop = document.getElementById("btn-clear-filters-desktop");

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
  const sheetTabs = document.getElementById("sheet-tabs");
  const tabInspectorBtn = document.getElementById("tab-inspector");
  const tabChordBtn = document.getElementById("tab-chord");
  const toastEl = document.getElementById("toast");

  const mqMobile = window.matchMedia("(max-width: 900px)");
  const mqReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  let activeSheet = null; // null | "filters" | "inspector" | "chord"
  let lastTriggerEl = null;

  // 60fps Inertial Spring Camera & Physics State
  let camX = 0, camY = 0, zoom = mqReducedMotion.matches ? 1.0 : 0.88;
  let targetCamX = 0, targetCamY = 0, targetZoom = 1.0;
  let velX = 0, velY = 0; // world units per 16.67ms frame
  let flight = null; // { t0, dur, sx, sy, sz, ex, ey, ez, dipZoom }
  let morph = null;  // { t0, baseDur, maxDelay, toMode }
  let pulseStart = 0;
  let pulseNodeId = null;
  let dashPhase = 0;
  let loopId = 0;
  let lastFrameTime = 0;
  let cachedStageW = 1, cachedStageH = 1;

  function escapeHtml(s) {
    return String(s || "").replace(/[&<>"']/g, m => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m]));
  }

  // Theme Toggle (Darkroom <-> Archival Paper) with View Transitions API
  function applyTheme(nextTheme) {
    theme = nextTheme;
    rootEl.setAttribute("data-theme", theme);
    btnTheme.setAttribute("aria-pressed", theme === "paper" ? "true" : "false");
    renderFamilyList();
    requestFrame();
  }

  btnTheme.onclick = () => {
    const next = theme === "darkroom" ? "paper" : "darkroom";
    const run = () => applyTheme(next);
    if (document.startViewTransition && !mqReducedMotion.matches) {
      try {
        document.startViewTransition(run);
      } catch (_) {
        run();
      }
    } else {
      run();
    }
    showToast(next === "paper" ? "Archival Paper Light-Table" : "Optical Darkroom Light-Table");
  };

  // Desktop Floating Panel Toggles
  function syncDesktopPanels() {
    appRoot.classList.toggle("left-collapsed", leftCollapsed);
    appRoot.classList.toggle("right-collapsed", rightCollapsed);
    btnToggleFilters.setAttribute("aria-pressed", leftCollapsed ? "false" : "true");
    btnToggleInspector.setAttribute("aria-pressed", rightCollapsed ? "false" : "true");
    if (!mqMobile.matches) {
      asideLeft.inert = leftCollapsed;
      asideRight.inert = rightCollapsed;
    }
  }

  btnToggleFilters.onclick = () => {
    leftCollapsed = !leftCollapsed;
    syncDesktopPanels();
  };
  btnToggleInspector.onclick = () => {
    rightCollapsed = !rightCollapsed;
    syncDesktopPanels();
  };

  function syncHeaderLabels() {
    const mobile = mqMobile.matches;
    if (mobile) {
      hdrCounts.textContent = `${ATLAS.total}`;
      modeTextBtn.textContent = "Text";
      modeVisualBtn.textContent = "Visual";
    } else {
      hdrCounts.textContent = `${ATLAS.total} styles · ${ATLAS.visual_count} plates · ${ATLAS.verified_count} verified`;
      modeTextBtn.textContent = "Text Space";
      modeVisualBtn.textContent = "Visual Space";
    }
    const hRect = appHeader.getBoundingClientRect();
    if (hRect.bottom > 0) {
      rootEl.style.setProperty("--header-bottom", Math.ceil(hRect.bottom) + "px");
    }
  }

  // Populate filter selects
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
    const allDot = theme === "darkroom" ? "#F4F0E8" : "#14171C";
    allBtn.innerHTML = `<span class="dot" style="background:${allDot}"></span><span class="name">All families</span><span class="cnt">${ATLAS.total}</span>`;
    allBtn.onclick = () => { activeFamily = ""; renderFamilyList(); updateFilterBadge(); requestFrame(); };
    famList.appendChild(allBtn);
    ATLAS.families.forEach(f => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "fam-chip" + (activeFamily === f.id ? " active" : "");
      const col = famColor(f.id, f.color);
      b.innerHTML = `<span class="dot" style="background:${col}"></span><span class="name">${escapeHtml(f.id)}</span><span class="cnt">${f.count}</span>`;
      b.onclick = () => { activeFamily = activeFamily === f.id ? "" : f.id; renderFamilyList(); updateFilterBadge(); requestFrame(); };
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
    if (btnClearDesktop) btnClearDesktop.hidden = cnt === 0;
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
    mobilePeek.style.borderColor = theme === "darkroom"
      ? `color-mix(in oklab, ${selected.primary_hex || "#5E9BFF"} 45%, rgba(255,255,255,0.18))`
      : "";
    const thumbBox = document.getElementById("peek-thumb");
    if (selected.thumb) {
      thumbBox.innerHTML = `<img src="${selected.thumb}" alt="" />`;
    } else {
      const cols = selected.palette && selected.palette.length ? selected.palette.slice(0, 3) : [selected.primary_hex];
      thumbBox.innerHTML = cols.map(c => `<span style="flex:1;background:${escapeHtml(c)}"></span>`).join("");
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
      [appHeader, appStage, mobilePeek, mobileDock].forEach(el => {
        el.inert = false;
      });
      asideLeft.inert = leftCollapsed;
      asideRight.inert = rightCollapsed;
      asideLeft.removeAttribute("role");
      asideLeft.removeAttribute("aria-modal");
      asideLeft.removeAttribute("aria-hidden");
      asideRight.removeAttribute("role");
      asideRight.removeAttribute("aria-modal");
      asideRight.removeAttribute("aria-hidden");
      dockFiltersBtn.setAttribute("aria-expanded", "false");
      dockInspectorBtn.setAttribute("aria-expanded", "false");
      dockChordBtn.setAttribute("aria-expanded", "false");
      syncDesktopPanels();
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
      sheetTabs.setAttribute("data-active", activeSheet === "chord" ? "1" : "0");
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

  function clearAllFilters() {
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
    requestFrame();
    showToast("Filters cleared");
  }
  document.getElementById("btn-clear-filters").onclick = clearAllFilters;
  if (btnClearDesktop) btnClearDesktop.onclick = clearAllFilters;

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
      im.onload = () => { imgCache.set(n.id, im); requestFrame(); };
      im.src = n.thumb;
    }
  });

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

  function baseScaleForViewport() {
    return Math.min(cachedStageW, cachedStageH) * 0.43;
  }

  // Compute unobstructed visual center offset in screen pixels (accounting for open floating HUDs)
  function getVisualCenterPx() {
    if (mqMobile.matches) {
      const topPad = parseFloat(getComputedStyle(rootEl).getPropertyValue("--header-bottom")) || 64;
      const botPad = selected ? 130 : 76;
      return [cachedStageW * 0.5, topPad + (cachedStageH - topPad - botPad) * 0.5];
    }
    const leftOcc = leftCollapsed ? 0 : (asideLeft.offsetWidth + 14);
    const rightOcc = rightCollapsed ? 0 : (asideRight.offsetWidth + 14);
    const topOcc = (parseFloat(getComputedStyle(rootEl).getPropertyValue("--header-bottom")) || 66) + 8;
    const cx = leftOcc + (cachedStageW - leftOcc - rightOcc) * 0.5;
    const cy = topOcc + (cachedStageH - topOcc - 24) * 0.5;
    return [cx, cy];
  }

  function worldToScreen(wx, wy, useZoom, useCamX, useCamY) {
    const z = useZoom !== undefined ? useZoom : zoom;
    const cx = useCamX !== undefined ? useCamX : camX;
    const cy = useCamY !== undefined ? useCamY : camY;
    const scale = baseScaleForViewport() * z;
    return [cachedStageW * 0.5 + (wx - cx) * scale, cachedStageH * 0.5 + (wy - cy) * scale];
  }
  function screenToWorld(sx, sy, useZoom, useCamX, useCamY) {
    const z = useZoom !== undefined ? useZoom : zoom;
    const cx = useCamX !== undefined ? useCamX : camX;
    const cy = useCamY !== undefined ? useCamY : camY;
    const scale = baseScaleForViewport() * z;
    return [(sx - cachedStageW * 0.5) / scale + cx, (sy - cachedStageH * 0.5) / scale + cy];
  }

  function targetCamForWorldPoint(wx, wy, z) {
    const [vcx, vcy] = getVisualCenterPx();
    const scale = baseScaleForViewport() * z;
    return [
      wx - (vcx - cachedStageW * 0.5) / scale,
      wy - (vcy - cachedStageH * 0.5) / scale,
    ];
  }

  function resize() {
    const dpr = window.devicePixelRatio || 1;
    const r = canvas.parentElement.getBoundingClientRect();
    cachedStageW = Math.max(1, r.width);
    cachedStageH = Math.max(1, r.height);
    canvas.width = Math.max(1, Math.floor(cachedStageW * dpr));
    canvas.height = Math.max(1, Math.floor(cachedStageH * dpr));
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    syncHeaderLabels();
    syncModality();
    requestFrame();
  }
  window.addEventListener("resize", resize);
  if (typeof mqMobile.addEventListener === "function") {
    mqMobile.addEventListener("change", resize);
  }

  // Trigger pulse ring around a node
  function triggerPulse(node) {
    if (!node || mqReducedMotion.matches) {
      pulseNodeId = null;
      pulseStart = 0;
      return;
    }
    pulseNodeId = node.id;
    pulseStart = performance.now();
    requestFrame();
  }

  // On-demand 60fps physics & render scheduler (0% idle CPU when settled)
  function requestFrame() {
    if (loopId) return;
    lastFrameTime = performance.now();
    loopId = requestAnimationFrame(tick);
  }

  function tick(now) {
    loopId = 0;
    const dt = Math.min(0.05, Math.max(0.001, (now - lastFrameTime) / 1000));
    lastFrameTime = now;
    const dt60 = dt * 60;
    const reduced = mqReducedMotion.matches;
    let keepRunning = false;

    // 1. Staggered Radial Mode Morph
    if (morph) {
      const elapsed = now - morph.t0;
      const totalDur = morph.baseDur + morph.maxDelay;
      let anyMoving = false;
      for (let i = 0; i < nodes.length; i++) {
        const n = nodes[i];
        const gx = morph.toMode === "visual" ? n.vx : n.tx;
        const gy = morph.toMode === "visual" ? n.vy : n.ty;
        const localT = (elapsed - n.morphDelay) / morph.baseDur;
        if (localT <= 0) {
          n.x = n.sx;
          n.y = n.sy;
          anyMoving = true;
        } else if (localT < 1) {
          const inv = 1 - localT;
          const ease = 1 - inv * inv * inv * inv; // crisp quartic ease-out
          n.x = n.sx + (gx - n.sx) * ease;
          n.y = n.sy + (gy - n.sy) * ease;
          anyMoving = true;
        } else {
          n.x = gx;
          n.y = gy;
        }
      }
      if (anyMoving && elapsed < totalDur + 16) {
        keepRunning = true;
      } else {
        morph = null;
      }
    }

    // 2. Cinematic Flight Arc (Wildcard jump)
    if (flight) {
      const p = Math.min(1, (now - flight.t0) / flight.dur);
      // Smooth cubic ease-in-out for position
      const posEase = p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2;
      camX = flight.sx + (flight.ex - flight.sx) * posEase;
      camY = flight.sy + (flight.ey - flight.sy) * posEase;
      // Log-zoom interpolation with optional graceful midpoint arc dip
      const logS = Math.log(flight.sz);
      const logE = Math.log(flight.ez);
      const dip = Math.sin(Math.PI * p) * Math.log(flight.dipFactor);
      zoom = Math.exp(logS + (logE - logS) * posEase + dip);
      targetCamX = camX;
      targetCamY = camY;
      targetZoom = zoom;
      if (p < 1) {
        keepRunning = true;
      } else {
        camX = targetCamX = flight.ex;
        camY = targetCamY = flight.ey;
        zoom = targetZoom = flight.ez;
        flight = null;
      }
    } else if (activePointers.size === 0) {
      // 3. Inertial Flick Momentum
      const speed = Math.hypot(velX, velY);
      if (speed > 0.00018 && !reduced) {
        camX += velX * dt60;
        camY += velY * dt60;
        const damp = Math.pow(0.90, dt60);
        velX *= damp;
        velY *= damp;
        // Soft elastic bounds so constellation stays reachable
        const bound = 1.65;
        if (camX > bound) { camX = bound + (camX - bound) * 0.5; velX *= 0.4; }
        if (camX < -bound) { camX = -bound + (camX + bound) * 0.5; velX *= 0.4; }
        if (camY > bound) { camY = bound + (camY - bound) * 0.5; velY *= 0.4; }
        if (camY < -bound) { camY = -bound + (camY + bound) * 0.5; velY *= 0.4; }
        targetCamX = camX;
        targetCamY = camY;
        keepRunning = true;
      } else {
        velX = 0;
        velY = 0;
        // 4. Anchor-exact Spring Camera Interpolation (interpolating 1/zoom & camX,Y simultaneously)
        const invZ = 1 / zoom;
        const targetInvZ = 1 / targetZoom;
        const dx = targetCamX - camX;
        const dy = targetCamY - camY;
        const dz = targetInvZ - invZ;
        if (reduced || (Math.abs(dx) < 0.00035 && Math.abs(dy) < 0.00035 && Math.abs(dz) < 0.00035)) {
          camX = targetCamX;
          camY = targetCamY;
          zoom = targetZoom;
        } else {
          const k = 1 - Math.exp(-11.5 * dt);
          camX += dx * k;
          camY += dy * k;
          zoom = 1 / (invZ + dz * k);
          keepRunning = true;
        }
      }
    }

    // 5. Per-node smooth hover/selection scale bloom
    const scaleK = reduced ? 1 : (1 - Math.exp(-16 * dt));
    const selId = selected ? selected.id : null;
    const hovId = hovered ? hovered.id : null;
    const bpId = chordBlueprint ? chordBlueprint.id : null;
    let srefIds = null;
    if (chordSrefs.length) {
      srefIds = new Set(chordSrefs.map(s => s.node.id));
    }
    for (let i = 0; i < nodes.length; i++) {
      const n = nodes[i];
      const tgt = n.id === selId ? 1.38
        : (n.id === hovId ? 1.32
        : ((n.id === bpId || (srefIds && srefIds.has(n.id))) ? 1.15 : 1.0));
      const d = tgt - n.visScale;
      if (Math.abs(d) > 0.003) {
        n.visScale += d * scaleK;
        keepRunning = true;
      } else {
        n.visScale = tgt;
      }
    }

    // 6. Expanding Selection Pulse Ring (finite 1.35s duration -> 0% idle CPU after!)
    let pulseProgress = -1;
    if (pulseNodeId && !reduced) {
      const pElapsed = now - pulseStart;
      if (pElapsed < 1350) {
        pulseProgress = pElapsed / 1350;
        keepRunning = true;
      } else {
        pulseNodeId = null;
      }
    }

    // 7. Gentle Marching-Dash Chord Arcs (only while active chord arcs exist & page visible)
    const hasChordArcs = !!(chordBlueprint && chordSrefs.length);
    if (hasChordArcs && !reduced && !document.hidden) {
      dashPhase = (dashPhase + dt * 26) % 260;
      keepRunning = true;
    }

    draw(pulseProgress);

    if (keepRunning) {
      loopId = requestAnimationFrame(tick);
    }
  }

  document.addEventListener("visibilitychange", () => {
    if (!document.hidden && chordBlueprint && chordSrefs.length && !mqReducedMotion.matches) {
      requestFrame();
    }
  });

  function drawOpticalReticle(isDark) {
    const [ox, oy] = worldToScreen(0, 0);
    const scale = baseScaleForViewport() * zoom;
    ctx.save();
    ctx.strokeStyle = isDark ? "rgba(244, 240, 232, 0.055)" : "rgba(20, 23, 28, 0.065)";
    ctx.lineWidth = 1;

    // Subtle concentric optical calibration rings
    const radii = [0.46, 0.92];
    ctx.setLineDash([3, 7]);
    for (let i = 0; i < radii.length; i++) {
      const rPx = radii[i] * scale;
      if (rPx > 28 && rPx < Math.max(cachedStageW, cachedStageH) * 2.2) {
        ctx.beginPath();
        ctx.arc(ox, oy, rPx, 0, Math.PI * 2);
        ctx.stroke();
      }
    }
    ctx.setLineDash([]);

    // Delicate center origin axes
    const arm = Math.min(cachedStageW, cachedStageH) * 0.42;
    ctx.strokeStyle = isDark ? "rgba(244, 240, 232, 0.045)" : "rgba(20, 23, 28, 0.055)";
    ctx.beginPath();
    ctx.moveTo(ox - arm, oy); ctx.lineTo(ox + arm, oy);
    ctx.moveTo(ox, oy - arm); ctx.lineTo(ox, oy + arm);
    ctx.stroke();

    // Fine center fiducial crosshair
    ctx.strokeStyle = isDark ? "rgba(244, 240, 232, 0.16)" : "rgba(20, 23, 28, 0.18)";
    ctx.beginPath();
    ctx.moveTo(ox - 8, oy); ctx.lineTo(ox + 8, oy);
    ctx.moveTo(ox, oy - 8); ctx.lineTo(ox, oy + 8);
    ctx.stroke();
    ctx.restore();
  }

  function drawChordArcs(isDark) {
    if (!chordBlueprint || !chordSrefs.length) return;
    const [bx, by] = worldToScreen(chordBlueprint.x, chordBlueprint.y);
    const cobalt = isDark ? "#5E9BFF" : "#0E44B8";
    const glowColor = isDark ? "rgba(94, 155, 255, 0.24)" : "rgba(14, 68, 184, 0.15)";
    const pillBg = isDark ? "rgba(12, 15, 22, 0.90)" : "rgba(250, 247, 241, 0.94)";
    const pillText = isDark ? "#F4F0E8" : "#14171C";

    ctx.save();
    chordSrefs.forEach((s, idx) => {
      const [sx, sy] = worldToScreen(s.node.x, s.node.y);
      const dx = sx - bx, dy = sy - by;
      const dist = Math.hypot(dx, dy);
      if (dist < 4) return;
      const nx = -dy / dist, ny = dx / dist;
      const sign = idx % 2 === 0 ? 1 : -1;
      const bend = Math.min(86, dist * 0.22) * sign;
      const cpx = (bx + sx) * 0.5 + nx * bend;
      const cpy = (by + sy) * 0.5 + ny * bend;

      // Soft ambient glow under-stroke
      ctx.beginPath();
      ctx.moveTo(bx, by);
      ctx.quadraticCurveTo(cpx, cpy, sx, sy);
      ctx.strokeStyle = glowColor;
      ctx.lineWidth = 6;
      ctx.setLineDash([]);
      ctx.stroke();

      // Crisp marching-dash spline
      ctx.beginPath();
      ctx.moveTo(bx, by);
      ctx.quadraticCurveTo(cpx, cpy, sx, sy);
      ctx.strokeStyle = cobalt;
      ctx.lineWidth = 2;
      ctx.setLineDash([7, 6]);
      ctx.lineDashOffset = -dashPhase;
      ctx.stroke();

      // Weight badge at exact quadratic Bezier midpoint (t = 0.5)
      if (dist > 64) {
        const mx = 0.25 * bx + 0.5 * cpx + 0.25 * sx;
        const my = 0.25 * by + 0.5 * cpy + 0.25 * sy;
        const lbl = `S${idx + 1} · ${s.weight.toFixed(2)}`;
        ctx.save();
        ctx.setLineDash([]);
        ctx.font = "600 10px ui-monospace, SFMono-Regular, Menlo, monospace";
        const tw = ctx.measureText(lbl).width + 12;
        const th = 18;
        const rx = mx - tw * 0.5, ry = my - th * 0.5;
        ctx.fillStyle = pillBg;
        ctx.strokeStyle = cobalt;
        ctx.lineWidth = 1;
        ctx.beginPath();
        if (ctx.roundRect) ctx.roundRect(rx, ry, tw, th, 9);
        else ctx.rect(rx, ry, tw, th);
        ctx.fill();
        ctx.stroke();
        ctx.fillStyle = pillText;
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(lbl, mx, my + 0.5);
        ctx.restore();
      }
    });
    ctx.restore();
  }

  function drawNode(n, sx, sy, tileSz, dotRad, showThumbs, isDark, elevated, isSel, isHov, isBp, srefIdx, pulseProgress) {
    const im = showThumbs ? imgCache.get(n.id) : null;
    const inChord = isBp || srefIdx >= 0;
    const fCol = famColor(n.family, n.color);
    const cobalt = isDark ? "#5E9BFF" : "#0E44B8";
    const vermilion = isDark ? "#D95538" : "#C84528";
    const selBorder = isDark ? "#F4F0E8" : "#14171C";
    const verifiedCol = isDark ? "#34D399" : "#1B6B46";

    // Expanding selection pulse halo
    if (isSel && pulseProgress >= 0 && pulseProgress < 1) {
      const baseR = im ? (tileSz * n.visScale * 0.62) : (dotRad * n.visScale + 5);
      for (let ring = 0; ring < 2; ring++) {
        const rp = Math.max(0, Math.min(1, pulseProgress * 1.18 - ring * 0.22));
        if (rp > 0 && rp < 1) {
          const easeR = 1 - Math.pow(1 - rp, 3);
          const alpha = (1 - rp) * (ring === 0 ? 0.65 : 0.38);
          ctx.save();
          ctx.beginPath();
          ctx.arc(sx, sy, baseR + easeR * 36, 0, Math.PI * 2);
          ctx.strokeStyle = isDark
            ? `rgba(217, 85, 56, ${alpha.toFixed(3)})`
            : `rgba(200, 69, 40, ${alpha.toFixed(3)})`;
          ctx.lineWidth = ring === 0 ? 2.2 : 1.4;
          ctx.stroke();
          ctx.restore();
        }
      }
    }

    if (im) {
      const w = tileSz * n.visScale;
      const hw = w * 0.5;
      ctx.save();
      if (elevated) {
        ctx.shadowBlur = isSel ? 26 : 18;
        ctx.shadowColor = isDark ? "rgba(0, 0, 0, 0.72)" : "rgba(20, 23, 28, 0.30)";
        ctx.shadowOffsetY = 6;
      }
      ctx.drawImage(im, sx - hw, sy - hw, w, w);
      if (elevated) {
        ctx.shadowBlur = 0;
        ctx.shadowColor = "transparent";
        ctx.shadowOffsetY = 0;
      }

      // Luminous outer rim for selected / chord / hovered plates
      if (isSel) {
        ctx.strokeStyle = vermilion;
        ctx.lineWidth = 4.5;
        ctx.strokeRect(sx - hw - 1.5, sy - hw - 1.5, w + 3, w + 3);
      }
      ctx.lineWidth = isSel ? 2.2 : (inChord ? 2.4 : (isHov ? 2 : 1.15));
      ctx.strokeStyle = isSel ? selBorder : (inChord ? cobalt : (isHov ? selBorder : fCol));
      ctx.strokeRect(sx - hw, sy - hw, w, w);

      if (n.transfer_fidelity >= 0) {
        ctx.fillStyle = verifiedCol;
        ctx.beginPath();
        ctx.arc(sx + hw - 3.5, sy - hw + 3.5, 3.2, 0, Math.PI * 2);
        ctx.fill();
      }

      if (isBp || srefIdx >= 0) {
        const tag = isBp ? "BP" : `S${srefIdx + 1}`;
        ctx.font = "700 9px ui-monospace, SFMono-Regular, Menlo, monospace";
        const tw = ctx.measureText(tag).width + 8;
        const bx = sx - hw;
        const by = sy - hw - 15;
        ctx.fillStyle = isBp ? cobalt : vermilion;
        ctx.beginPath();
        if (ctx.roundRect) ctx.roundRect(bx, by, tw, 13, 4);
        else ctx.rect(bx, by, tw, 13);
        ctx.fill();
        ctx.fillStyle = "#FFFFFF";
        ctx.textAlign = "left";
        ctx.textBaseline = "middle";
        ctx.fillText(tag, bx + 4, by + 6.8);
      }
      ctx.restore();
    } else {
      const rad = dotRad * n.visScale;
      ctx.save();
      if (elevated) {
        ctx.shadowBlur = 16;
        ctx.shadowColor = isDark ? "rgba(0, 0, 0, 0.65)" : "rgba(20, 23, 28, 0.25)";
        ctx.shadowOffsetY = 3;
      }
      ctx.beginPath();
      ctx.arc(sx, sy, rad, 0, Math.PI * 2);
      ctx.fillStyle = n.primary_hex || fCol;
      ctx.fill();
      if (elevated) {
        ctx.shadowBlur = 0;
        ctx.shadowColor = "transparent";
        ctx.shadowOffsetY = 0;
      }
      if (isSel) {
        ctx.beginPath();
        ctx.arc(sx, sy, rad + 3, 0, Math.PI * 2);
        ctx.strokeStyle = vermilion;
        ctx.lineWidth = 2;
        ctx.stroke();
      }
      ctx.beginPath();
      ctx.arc(sx, sy, rad, 0, Math.PI * 2);
      ctx.lineWidth = isSel ? 2.4 : (inChord ? 2.2 : 1.4);
      ctx.strokeStyle = isSel ? selBorder : (inChord ? cobalt : fCol);
      ctx.stroke();
      ctx.restore();
    }
  }

  function draw(pulseProgress = -1) {
    if (cachedStageW <= 0 || cachedStageH <= 0) return;
    const isDark = theme === "darkroom";
    ctx.clearRect(0, 0, cachedStageW, cachedStageH);

    drawOpticalReticle(isDark);

    const vis = filteredNodes();
    if (mqMobile.matches) {
      hudVisible.textContent = `${vis.length} / ${ATLAS.total} · Pinch · Tap`;
    } else {
      hudVisible.textContent = `${vis.length} / ${ATLAS.total} styles (${mode} space)`;
    }

    const showThumbs = document.getElementById("chk-thumbs").checked;
    const tileSz = Math.max(16, Math.min(68, 25 * Math.pow(zoom, 0.55)));
    const dotRad = Math.max(4.5, Math.min(11.5, 5.5 * Math.pow(zoom, 0.38)));
    const selId = selected ? selected.id : null;
    const hovId = hovered ? hovered.id : null;
    const bpId = chordBlueprint ? chordBlueprint.id : null;
    const srefMap = new Map();
    chordSrefs.forEach((s, idx) => srefMap.set(s.node.id, idx));

    const elevatedList = [];

    // Pass 1: Non-elevated nodes (zero shadowBlur -> blazing 60fps!)
    for (let i = 0; i < vis.length; i++) {
      const n = vis[i];
      const [sx, sy] = worldToScreen(n.x, n.y);
      if (sx < -85 || sy < -85 || sx > cachedStageW + 85 || sy > cachedStageH + 85) continue;
      const isSel = n.id === selId;
      const isHov = n.id === hovId;
      const isBp = n.id === bpId;
      const srefIdx = srefMap.has(n.id) ? srefMap.get(n.id) : -1;
      if (isSel || isHov || isBp || srefIdx >= 0) {
        elevatedList.push({ n, sx, sy, isSel, isHov, isBp, srefIdx });
        continue;
      }
      drawNode(n, sx, sy, tileSz, dotRad, showThumbs, isDark, false, false, false, false, -1, -1);
    }

    // Pass 1.5: Curved Bezier Chord Arcs
    drawChordArcs(isDark);

    // Pass 2: Elevated nodes (Chord -> Hovered -> Selected always on top with shadow & glow!)
    elevatedList.sort((a, b) => {
      const pa = (a.isSel ? 4 : 0) + (a.isHov ? 2 : 0) + (a.isBp ? 1 : 0);
      const pb = (b.isSel ? 4 : 0) + (b.isHov ? 2 : 0) + (b.isBp ? 1 : 0);
      return pa - pb;
    });
    for (let i = 0; i < elevatedList.length; i++) {
      const item = elevatedList[i];
      const pProg = item.n.id === pulseNodeId ? pulseProgress : -1;
      drawNode(item.n, item.sx, item.sy, tileSz, dotRad, showThumbs, isDark, true, item.isSel, item.isHov, item.isBp, item.srefIdx, pProg);
    }
  }

  function animateToMode(nextMode) {
    mode = nextMode;
    modeTextBtn.classList.toggle("active", mode === "text");
    modeVisualBtn.classList.toggle("active", mode === "visual");
    segSpace.setAttribute("data-active", mode === "visual" ? "1" : "0");

    if (mqReducedMotion.matches) {
      morph = null;
      nodes.forEach(n => {
        n.x = mode === "visual" ? n.vx : n.tx;
        n.y = mode === "visual" ? n.vy : n.ty;
      });
      requestFrame();
      return;
    }

    nodes.forEach(n => {
      n.sx = n.x;
      n.sy = n.y;
      const dist = Math.min(1, Math.hypot(n.sx, n.sy) / 1.18);
      n.morphDelay = dist * 110; // Organic radial stagger (0..110ms)
    });
    morph = { t0: performance.now(), baseDur: 530, maxDelay: 110, toMode: mode };
    requestFrame();
  }

  // Anchor-exact spring zoom around cursor or visual center
  function zoomAroundPoint(factor, clientX, clientY) {
    flight = null;
    velX = 0;
    velY = 0;
    const r = canvas.getBoundingClientRect();
    let mx, my;
    if (typeof clientX === "number" && typeof clientY === "number") {
      mx = clientX - r.left;
      my = clientY - r.top;
    } else {
      [mx, my] = getVisualCenterPx();
    }
    const [wx, wy] = screenToWorld(mx, my, targetZoom, targetCamX, targetCamY);
    targetZoom = Math.max(0.45, Math.min(18.0, targetZoom * factor));
    const scale = baseScaleForViewport() * targetZoom;
    targetCamX = wx - (mx - cachedStageW * 0.5) / scale;
    targetCamY = wy - (my - cachedStageH * 0.5) / scale;

    if (mqReducedMotion.matches) {
      zoom = targetZoom;
      camX = targetCamX;
      camY = targetCamY;
    }
    requestFrame();
  }

  function fitView() {
    flight = null;
    velX = 0;
    velY = 0;
    targetZoom = 1.0;
    const [cx, cy] = targetCamForWorldPoint(0, 0, 1.0);
    targetCamX = cx;
    targetCamY = cy;
    if (mqReducedMotion.matches) {
      zoom = targetZoom;
      camX = targetCamX;
      camY = targetCamY;
    }
    requestFrame();
  }

  function gentlyFrameNode(n) {
    if (!n) return;
    const [sx, sy] = worldToScreen(n.x, n.y, targetZoom, targetCamX, targetCamY);
    const [vcx, vcy] = getVisualCenterPx();
    // Smoothly frame if node is off-center or partially tucked behind floating HUDs
    const leftSafe = mqMobile.matches ? 28 : (leftCollapsed ? 32 : asideLeft.offsetWidth + 46);
    const rightSafe = mqMobile.matches ? 64 : (rightCollapsed ? 68 : asideRight.offsetWidth + 78);
    const topSafe = (parseFloat(getComputedStyle(rootEl).getPropertyValue("--header-bottom")) || 66) + 34;
    const botSafe = mqMobile.matches ? 148 : 54;

    const outsideSafe = sx < leftSafe || sx > cachedStageW - rightSafe || sy < topSafe || sy > cachedStageH - botSafe;
    const [goalX, goalY] = targetCamForWorldPoint(n.x, n.y, targetZoom);
    if (outsideSafe) {
      targetCamX = goalX;
      targetCamY = goalY;
    } else {
      // Subtle 22% gentle focus glide toward unobstructed center
      targetCamX = targetCamX + (goalX - targetCamX) * 0.22;
      targetCamY = targetCamY + (goalY - targetCamY) * 0.22;
    }
    if (mqReducedMotion.matches) {
      camX = targetCamX;
      camY = targetCamY;
    }
    requestFrame();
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
    if (!best) return;

    velX = 0;
    velY = 0;
    selected = best;
    renderInspector(best);
    updateMobilePeek();

    const destZoom = Math.max(2.45, Math.min(4.0, zoom < 2.45 ? 2.6 : zoom));
    const [destX, destY] = targetCamForWorldPoint(best.x, best.y, destZoom);

    if (mqReducedMotion.matches) {
      flight = null;
      camX = targetCamX = destX;
      camY = targetCamY = destY;
      zoom = targetZoom = destZoom;
      requestFrame();
    } else {
      const dist = Math.hypot(destX - camX, destY - camY);
      const dipFactor = dist > 0.35 ? Math.max(0.56, 1 - dist * 0.26) : 0.92;
      flight = {
        t0: performance.now(),
        dur: Math.min(860, Math.max(540, 520 + dist * 210)),
        sx: camX,
        sy: camY,
        sz: zoom,
        ex: destX,
        ey: destY,
        ez: destZoom,
        dipFactor,
      };
      triggerPulse(best);
      requestFrame();
    }
    showToast(`Wildcard: ${best.title}`);
  }

  modeTextBtn.onclick = () => animateToMode("text");
  modeVisualBtn.onclick = () => animateToMode("visual");
  document.getElementById("btn-fit").onclick = fitView;
  document.getElementById("btn-fit-mobile").onclick = fitView;
  document.getElementById("btn-wildcard").onclick = flyToWildcard;
  document.getElementById("btn-wildcard-mobile").onclick = flyToWildcard;
  document.getElementById("btn-zoom-in").onclick = () => zoomAroundPoint(1.42);
  document.getElementById("btn-zoom-out").onclick = () => zoomAroundPoint(0.70);

  ["search-input", "chk-visual", "chk-verified", "chk-thumbs", "sel-kind", "sel-key", "sel-collection"].forEach(id => {
    const el = document.getElementById(id);
    el.addEventListener("input", () => { updateFilterBadge(); requestFrame(); });
    el.addEventListener("change", () => { updateFilterBadge(); requestFrame(); });
  });

  function hitTest(clientX, clientY, minRadius = 11) {
    const r = canvas.getBoundingClientRect();
    const mx = clientX - r.left, my = clientY - r.top;
    const vis = filteredNodes();
    const showThumbs = document.getElementById("chk-thumbs").checked;
    const halfTile = Math.max(16, Math.min(68, 25 * Math.pow(zoom, 0.55))) * 0.55;
    let best = null, bestD = 1e9;
    for (let i = vis.length - 1; i >= 0; i--) {
      const n = vis[i];
      const [sx, sy] = worldToScreen(n.x, n.y);
      const rad = Math.max(minRadius, (showThumbs && imgCache.has(n.id)) ? halfTile * n.visScale : minRadius);
      const d = Math.hypot(mx - sx, my - sy);
      if (d <= rad && d < bestD) { bestD = d; best = n; }
    }
    return best;
  }

  function hideTip() {
    tip.classList.remove("visible");
  }

  // Unified Cross-Browser Pointer Events Engine (1-finger/mouse pan + flick momentum, 2-finger pinch-zoom, tap inspect, double-tap zoom)
  const activePointers = new Map();
  let gestureMode = "none"; // "none" | "pan" | "pinch"
  let dragMoved = false;
  let pinchOccurred = false;
  let prevMid = null;
  let prevPinchDist = 0;
  let lastTapTime = 0, lastTapX = 0, lastTapY = 0;
  let lastDragTime = 0;
  let dragVelX = 0, dragVelY = 0;

  canvas.addEventListener("pointerdown", e => {
    if (e.pointerType === "mouse" && e.button !== 0) return;
    flight = null;
    velX = 0;
    velY = 0;
    targetCamX = camX;
    targetCamY = camY;
    targetZoom = zoom;
    dragVelX = 0;
    dragVelY = 0;
    lastDragTime = performance.now();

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
      if (e.pointerType !== "mouse") hideTip();
    } else if (activePointers.size >= 2) {
      gestureMode = "pinch";
      dragMoved = true;
      pinchOccurred = true;
      hideTip();
      const pts = Array.from(activePointers.values());
      prevMid = { x: (pts[0].x + pts[1].x) * 0.5, y: (pts[0].y + pts[1].y) * 0.5 };
      prevPinchDist = Math.hypot(pts[1].x - pts[0].x, pts[1].y - pts[0].y);
    }
  });

  canvas.addEventListener("pointermove", e => {
    if (!activePointers.has(e.pointerId)) {
      if (e.pointerType === "mouse" && activePointers.size === 0) {
        const h = hitTest(e.clientX, e.clientY, 11);
        if (h !== hovered) { hovered = h; requestFrame(); }
        if (h) {
          const tipW = 276;
          const leftPos = Math.max(10, Math.min(window.innerWidth - tipW - 10, e.clientX + 16));
          const topMin = (parseFloat(getComputedStyle(rootEl).getPropertyValue("--header-bottom")) || 66) + 10;
          const topPos = Math.max(topMin, Math.min(window.innerHeight - 86, e.clientY - 14));
          tip.style.left = leftPos + "px";
          tip.style.top = topPos + "px";
          const tfStr = h.transfer_fidelity >= 0 ? ` · TF=${h.transfer_fidelity}` : "";
          const dotCol = famColor(h.family, h.color);
          tip.innerHTML = `<div class="hover-tip-head"><span class="hover-tip-dot" style="background:${dotCol}"></span><strong>${escapeHtml(h.title)}</strong></div><div class="meta">${escapeHtml(h.kind)} · ${escapeHtml(h.family)} · craft ${h.craft}/4 · Elo ${h.elo}${tfStr}</div>`;
          tip.classList.add("visible");
        } else {
          hideTip();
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
        targetCamX = camX;
        targetCamY = camY;
        targetZoom = zoom;
        requestFrame();
      }
      prevMid = mid;
      prevPinchDist = dist;
      return;
    }

    if (gestureMode === "pan") {
      const thresh = pt.type === "touch" ? 6 : 3;
      if (Math.hypot(pt.x - pt.startX, pt.y - pt.startY) > thresh) {
        dragMoved = true;
        hideTip();
      }
      const dx = pt.x - prevX, dy = pt.y - prevY;
      if (dragMoved && (dx !== 0 || dy !== 0)) {
        const now = performance.now();
        const scale = baseScaleForViewport() * zoom;
        const dWorldX = -dx / scale;
        const dWorldY = -dy / scale;
        camX += dWorldX;
        camY += dWorldY;
        targetCamX = camX;
        targetCamY = camY;

        const dtMs = Math.max(4, Math.min(48, now - lastDragTime));
        const instVX = (dWorldX / dtMs) * 16.667;
        const instVY = (dWorldY / dtMs) * 16.667;
        dragVelX = dragVelX * 0.55 + instVX * 0.45;
        dragVelY = dragVelY * 0.55 + instVY * 0.45;
        lastDragTime = now;
        requestFrame();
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
      dragVelX = 0;
      dragVelY = 0;
      return;
    }
    if (activePointers.size === 0) {
      canvas.classList.remove("dragging");
      gestureMode = "none";
      prevMid = null;
      prevPinchDist = 0;

      if (e.type === "pointerup" && dragMoved && !pinchOccurred && !mqReducedMotion.matches) {
        // Impart inertial flick momentum if released quickly after drag
        if (performance.now() - lastDragTime < 85) {
          const maxV = 0.14 / Math.max(0.5, Math.sqrt(zoom));
          velX = Math.max(-maxV, Math.min(maxV, dragVelX));
          velY = Math.max(-maxV, Math.min(maxV, dragVelY));
          if (Math.hypot(velX, velY) > 0.0006) requestFrame();
        }
      } else if (e.type === "pointerup" && !dragMoved && !pinchOccurred && pt) {
        const isTouchLike = pt.type === "touch" || pt.type === "pen";
        const hit = hitTest(e.clientX, e.clientY, isTouchLike ? 26 : 11);
        if (hit) {
          selected = hit;
          renderInspector(hit);
          updateMobilePeek();
          gentlyFrameNode(hit);
          triggerPulse(hit);
          lastTapTime = 0;
        } else if (isTouchLike) {
          const now = performance.now();
          if (now - lastTapTime < 320 && Math.hypot(e.clientX - lastTapX, e.clientY - lastTapY) < 36) {
            lastTapTime = 0;
            zoomAroundPoint(1.75, e.clientX, e.clientY);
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
      if (hovered) { hovered = null; requestFrame(); }
      hideTip();
    }
  });

  canvas.addEventListener("wheel", e => {
    e.preventDefault();
    const factor = e.deltaY < 0 ? 1.22 : 0.82;
    zoomAroundPoint(factor, e.clientX, e.clientY);
  }, { passive: false });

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
    const glowHex = escapeHtml(n.primary_hex || "#5E9BFF");
    const fCol = famColor(n.family, n.color);
    box.style.setProperty("--specimen-glow", n.primary_hex || "#5E9BFF");

    box.innerHTML = `
      <div class="section-lbl" style="margin-top:0;">Specimen Inspector</div>
      <div class="preview-box" style="--specimen-glow:${glowHex};">${prevHtml}</div>
      <div class="spec-title">${escapeHtml(n.title)}</div>
      <div class="spec-id">${escapeHtml(n.id)}</div>
      <div style="margin-bottom:6px;">
        <span class="pill" style="border-left:3px solid ${fCol};">${escapeHtml(n.family)}</span>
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
      <p style="font-size:12.5px;line-height:1.48;margin:7px 0;color:var(--ink);">${escapeHtml(n.summary)}</p>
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
      requestFrame();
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
      requestFrame();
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
      ? `Blueprint: <strong style="color:var(--ink);">${escapeHtml(chordBlueprint.title)}</strong> <span class="pill">${escapeHtml(chordBlueprint.id)}</span>`
      : `Blueprint: <em>none selected</em>`;
    srEl.innerHTML = "";
    chordSrefs.forEach((s, i) => {
      const row = document.createElement("div");
      row.className = "chord-row";
      row.innerHTML = `
        <span style="flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;" title="${escapeHtml(s.node.id)}">${escapeHtml(s.node.title)}</span>
        <input type="range" min="0.1" max="1.0" step="0.05" value="${s.weight}" aria-label="Weight for ${escapeHtml(s.node.title)}" />
        <span style="font-family:var(--mono);font-variant-numeric:tabular-nums;font-size:11px;width:34px;text-align:right;flex-shrink:0;">${s.weight.toFixed(2)}</span>
        <button type="button" class="btn chord-remove" aria-label="Remove ${escapeHtml(s.node.title)}" style="padding:2px 8px;">×</button>
      `;
      row.querySelector("input").oninput = ev => { s.weight = parseFloat(ev.target.value); renderChord(); requestFrame(); };
      row.querySelector("button").onclick = () => { chordSrefs.splice(i, 1); renderChord(); requestFrame(); };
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
    chordBlueprint = null; chordSrefs = []; renderChord(); requestFrame();
    showToast("Chord cleared");
  };

  window.addEventListener("keydown", e => {
    if (e.key === "/" && !["INPUT", "SELECT", "TEXTAREA"].includes(document.activeElement.tagName)) {
      e.preventDefault();
      if (mqMobile.matches && activeSheet !== "filters") {
        openSheet("filters", dockFiltersBtn);
      } else if (!mqMobile.matches && leftCollapsed) {
        leftCollapsed = false;
        syncDesktopPanels();
      }
      document.getElementById("search-input").focus();
    } else if (e.key === "Escape") {
      if (mqMobile.matches && activeSheet !== null) {
        e.preventDefault();
        closeSheet();
      } else {
        selected = null;
        pulseNodeId = null;
        updateMobilePeek();
        requestFrame();
      }
    }
  });

  // Boot & initial entrance bloom (0.88 -> 1.0 over ~550ms unless reduced motion)
  resize();
  updateFilterBadge();
  const [initCx, initCy] = targetCamForWorldPoint(0, 0, 1.0);
  camX = targetCamX = initCx;
  camY = targetCamY = initCy;
  targetZoom = 1.0;
  if (nodes.length) {
    const firstBp = nodes.find(n => n.kind === "blueprint" && n.has_visual) || nodes[0];
    selected = firstBp;
    chordBlueprint = firstBp;
    renderInspector(firstBp);
    renderChord();
    updateMobilePeek();
    triggerPulse(firstBp);
  }
  requestFrame();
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
