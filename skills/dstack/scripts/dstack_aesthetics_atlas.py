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
<meta name="viewport" content="width=device-width, initial-scale=1" />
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
}
* { box-sizing: border-box; }
html, body {
  margin: 0; padding: 0; width: 100%; height: 100%; overflow: hidden;
  background: var(--bg); color: var(--ink); font-family: var(--sans);
}
.app {
  display: grid;
  grid-template-rows: 58px 1fr;
  grid-template-columns: 268px 1fr 340px;
  height: 100vh; width: 100vw;
}
header {
  grid-column: 1 / -1;
  display: flex; align-items: center; justify-content: space-between; gap: 14px;
  padding: 0 18px;
  background: var(--panel); border-bottom: 1px solid var(--rule);
}
.brand { display: flex; align-items: baseline; gap: 10px; min-width: 0; }
.brand h1 {
  margin: 0; font-family: var(--serif); font-size: 18px; font-weight: 600; letter-spacing: -0.01em;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.brand .badge {
  font-family: var(--mono); font-size: 11px; color: var(--ink-muted);
  background: #EAE3D5; padding: 3px 8px; border-radius: 999px; white-space: nowrap;
}
.head-controls { display: flex; align-items: center; gap: 8px; flex-wrap: nowrap; }
.seg {
  display: inline-flex; background: #E9E2D4; border-radius: 7px; padding: 2px; border: 1px solid var(--rule);
}
.seg button {
  border: 0; background: transparent; color: var(--ink-muted); font-size: 12px; font-weight: 600;
  padding: 5px 10px; border-radius: 5px; cursor: pointer; white-space: nowrap;
}
.seg button.active { background: var(--card); color: var(--ink); box-shadow: 0 1px 2px rgba(0,0,0,0.08); }
.btn {
  border: 1px solid var(--rule); background: var(--card); color: var(--ink);
  font-size: 12px; font-weight: 600; padding: 6px 10px; border-radius: 6px; cursor: pointer;
}
.btn:hover { border-color: var(--ink); }
.btn.primary { background: var(--cobalt); color: #fff; border-color: var(--cobalt); }
.btn.primary:hover { background: #0A3490; }
.btn.accent { background: var(--accent); color: #fff; border-color: var(--accent); }

aside.left, aside.right {
  background: var(--panel); overflow-y: auto; padding: 14px;
}
aside.left { border-right: 1px solid var(--rule); }
aside.right { border-left: 1px solid var(--rule); display: flex; flex-direction: column; gap: 14px; }

.section-lbl {
  font-family: var(--mono); font-size: 10.5px; text-transform: uppercase; letter-spacing: 0.08em;
  color: var(--ink-muted); margin: 12px 0 6px; font-weight: 700;
}
.section-lbl:first-child { margin-top: 0; }
input[type="search"], select {
  width: 100%; padding: 8px 10px; border-radius: 6px; border: 1px solid var(--rule);
  background: var(--card); color: var(--ink); font-size: 13px; outline: none;
}
input[type="search"]:focus, select:focus { border-color: var(--cobalt); }

.check-row {
  display: flex; align-items: center; gap: 8px; font-size: 12.5px; margin: 6px 0; cursor: pointer;
}
.fam-list { display: flex; flex-direction: column; gap: 4px; }
.fam-chip {
  display: flex; align-items: center; justify-content: space-between; gap: 8px;
  padding: 5px 8px; border-radius: 6px; border: 1px solid transparent; background: transparent;
  cursor: pointer; font-size: 12px; text-align: left; color: var(--ink);
}
.fam-chip:hover { background: #ECE5D8; }
.fam-chip.active { background: var(--card); border-color: var(--ink); font-weight: 600; }
.fam-chip .dot { width: 9px; height: 9px; border-radius: 50%; flex-shrink: 0; }
.fam-chip .name { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.fam-chip .cnt { font-family: var(--mono); font-size: 11px; color: var(--ink-muted); }

main.stage {
  position: relative; overflow: hidden; background: #EFEAE0;
  background-image: radial-gradient(#D5CEC0 1px, transparent 1px);
  background-size: 24px 24px;
}
canvas#atlas { width: 100%; height: 100%; display: block; cursor: grab; }
canvas#atlas.dragging { cursor: grabbing; }
.hud-bottom {
  position: absolute; left: 14px; bottom: 14px; display: flex; align-items: center; gap: 8px;
  background: rgba(250, 247, 241, 0.94); border: 1px solid var(--rule); border-radius: 8px;
  padding: 6px 10px; font-family: var(--mono); font-size: 11px; color: var(--ink-muted);
  backdrop-filter: blur(4px);
}
.hover-tip {
  position: absolute; pointer-events: none; display: none; z-index: 20;
  max-width: 260px; background: rgba(22, 21, 19, 0.94); color: #FAF7F1;
  border-radius: 8px; padding: 8px 10px; font-size: 12px; box-shadow: 0 8px 24px rgba(0,0,0,0.22);
}
.hover-tip strong { display: block; font-size: 12.5px; margin-bottom: 2px; }
.hover-tip .meta { font-family: var(--mono); font-size: 10.5px; color: #CFC8BC; }

.card {
  background: var(--card); border: 1px solid var(--rule); border-radius: 10px; padding: 12px;
}
.preview-box {
  width: 100%; height: 168px; border-radius: 7px; overflow: hidden; background: #E9E2D4;
  display: flex; align-items: center; justify-content: center; margin-bottom: 10px; position: relative;
}
.preview-box img { width: 100%; height: 100%; object-fit: cover; }
.swatch-strip { display: flex; gap: 4px; margin: 8px 0; }
.swatch {
  flex: 1; height: 22px; border-radius: 4px; border: 1px solid rgba(0,0,0,0.12);
  cursor: pointer; position: relative;
}
.stat-grid {
  display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; margin: 8px 0;
}
.stat-cell {
  background: var(--panel); border: 1px solid var(--rule); border-radius: 6px; padding: 6px; text-align: center;
}
.stat-cell span { display: block; font-family: var(--mono); font-size: 9.5px; color: var(--ink-muted); text-transform: uppercase; }
.stat-cell strong { font-family: var(--mono); font-size: 12.5px; color: var(--ink); }
.prompt-box {
  font-family: var(--mono); font-size: 11px; line-height: 1.45; background: #1A1917; color: #EDE8DF;
  border-radius: 7px; padding: 10px; max-height: 160px; overflow-y: auto; white-space: pre-wrap; word-break: break-word;
}
.chord-row {
  display: flex; align-items: center; gap: 6px; padding: 6px 0; border-bottom: 1px solid var(--rule); font-size: 12px;
}
.chord-row:last-child { border-bottom: 0; }
.chord-row input[type="range"] { width: 76px; }
.btn-row { display: flex; gap: 6px; flex-wrap: wrap; margin-top: 8px; }
.pill {
  display: inline-block; font-family: var(--mono); font-size: 10px; padding: 2px 6px; border-radius: 4px;
  background: #ECE5D8; color: var(--ink); margin-right: 4px;
}
.pill.good { background: #D9F0E3; color: #165234; }
@media (max-width: 1080px) {
  .app { grid-template-columns: 220px 1fr 290px; }
}
@media (max-width: 820px) {
  .app { grid-template-columns: 1fr; grid-template-rows: 56px 52vh 1fr; }
  aside.left { display: none; }
  aside.right { border-left: 0; border-top: 1px solid var(--rule); }
}
</style>
</head>
<body>
<div class="app">
  <header>
    <div class="brand">
      <h1>AestheticsDB Taste-Space Atlas</h1>
      <span class="badge" id="hdr-counts">Loading...</span>
    </div>
    <div class="head-controls">
      <div class="seg" role="group" aria-label="Projection space">
        <button type="button" id="mode-text" class="active">Text Space (text_vec)</button>
        <button type="button" id="mode-visual">Visual Space (image_vec)</button>
      </div>
      <button type="button" class="btn" id="btn-fit">Fit View</button>
      <button type="button" class="btn accent" id="btn-wildcard" title="Jump to farthest high-craft Wildcard from selected style">Fly to Wildcard</button>
    </div>
  </header>

  <aside class="left">
    <div class="section-lbl">Search Universe</div>
    <input type="search" id="search-input" placeholder="Search styles, craft, optics... (/)" />

    <div class="section-lbl">Visibility</div>
    <label class="check-row"><input type="checkbox" id="chk-visual" /> Visual plates only (with thumbs)</label>
    <label class="check-row"><input type="checkbox" id="chk-verified" /> Verified transfer fidelity only</label>
    <label class="check-row"><input type="checkbox" id="chk-thumbs" checked /> Render thumbnail tiles on map</label>

    <div class="section-lbl">Kind &amp; Luminance</div>
    <select id="sel-kind" style="margin-bottom:6px;"><option value="">All atom kinds</option></select>
    <select id="sel-key" style="margin-bottom:6px;">
      <option value="">All luminance keys</option>
      <option value="low-key">low-key</option>
      <option value="mid">mid</option>
      <option value="high-key">high-key</option>
    </select>
    <select id="sel-collection"><option value="">All collections</option></select>

    <div class="section-lbl">Style Families</div>
    <div class="fam-list" id="fam-list"></div>
  </aside>

  <main class="stage">
    <canvas id="atlas"></canvas>
    <div class="hover-tip" id="hover-tip"></div>
    <div class="hud-bottom">
      <span id="hud-visible">0 visible</span>
      <span>·</span>
      <span>Scroll to zoom · Drag to pan · Click node to inspect</span>
    </div>
  </main>

  <aside class="right">
    <div class="card" id="inspector">
      <div class="section-lbl" style="margin-top:0;">Specimen Inspector</div>
      <p style="font-size:12.5px;color:var(--ink-muted);margin:6px 0 0;">
        Click any plate or swatch on the 2D Taste-Space map to inspect its Helium-distilled blueprint, Decision-2 craft metrics, Elo rating, and palette chord.
      </p>
    </div>

    <div class="card">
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
  let animT = 1.0;
  nodes.forEach(n => { n.x = n.tx; n.y = n.ty; n.sx = n.tx; n.sy = n.ty; });

  const canvas = document.getElementById("atlas");
  const ctx = canvas.getContext("2d");
  const tip = document.getElementById("hover-tip");
  const hdrCounts = document.getElementById("hdr-counts");
  const hudVisible = document.getElementById("hud-visible");

  hdrCounts.textContent = `${ATLAS.total} styles · ${ATLAS.visual_count} visual plates · ${ATLAS.verified_count} transfer-verified`;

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
    allBtn.className = "fam-chip" + (activeFamily === "" ? " active" : "");
    allBtn.innerHTML = `<span class="dot" style="background:#161513"></span><span class="name">All families</span><span class="cnt">${ATLAS.total}</span>`;
    allBtn.onclick = () => { activeFamily = ""; renderFamilyList(); draw(); };
    famList.appendChild(allBtn);
    ATLAS.families.forEach(f => {
      const b = document.createElement("button");
      b.className = "fam-chip" + (activeFamily === f.id ? " active" : "");
      b.innerHTML = `<span class="dot" style="background:${f.color}"></span><span class="name">${f.id}</span><span class="cnt">${f.count}</span>`;
      b.onclick = () => { activeFamily = activeFamily === f.id ? "" : f.id; renderFamilyList(); draw(); };
      famList.appendChild(b);
    });
  }
  renderFamilyList();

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
    draw();
  }
  window.addEventListener("resize", resize);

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
    ctx.clearRect(0, 0, r.width, r.height);
    const vis = filteredNodes();
    hudVisible.textContent = `${vis.length} / ${ATLAS.total} styles visible (${mode} space)`;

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
    document.getElementById("mode-text").classList.toggle("active", mode === "text");
    document.getElementById("mode-visual").classList.toggle("active", mode === "visual");
    nodes.forEach(n => { n.sx = n.x; n.sy = n.y; });
    const t0 = performance.now();
    const dur = 360;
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

  document.getElementById("mode-text").onclick = () => animateToMode("text");
  document.getElementById("mode-visual").onclick = () => animateToMode("visual");
  document.getElementById("btn-fit").onclick = () => { camX = 0; camY = 0; zoom = 1.0; draw(); };

  ["search-input", "chk-visual", "chk-verified", "chk-thumbs", "sel-kind", "sel-key", "sel-collection"].forEach(id => {
    document.getElementById(id).addEventListener("input", draw);
    document.getElementById(id).addEventListener("change", draw);
  });

  function hitTest(clientX, clientY) {
    const r = canvas.getBoundingClientRect();
    const mx = clientX - r.left, my = clientY - r.top;
    const vis = filteredNodes();
    const showThumbs = document.getElementById("chk-thumbs").checked;
    const halfTile = Math.max(16, Math.min(64, 24 * Math.pow(zoom, 0.55))) * 0.55;
    let best = null, bestD = 1e9;
    for (let i = vis.length - 1; i >= 0; i--) {
      const n = vis[i];
      const [sx, sy] = worldToScreen(n.x, n.y);
      const rad = (showThumbs && imgCache.has(n.id)) ? halfTile : 10;
      const d = Math.hypot(mx - sx, my - sy);
      if (d <= rad && d < bestD) { bestD = d; best = n; }
    }
    return best;
  }

  // Pan & Zoom
  let dragging = false, dragMoved = false, lastX = 0, lastY = 0;
  canvas.addEventListener("mousedown", e => {
    dragging = true; dragMoved = false; lastX = e.clientX; lastY = e.clientY;
    canvas.classList.add("dragging");
  });
  window.addEventListener("mousemove", e => {
    if (dragging) {
      const dx = e.clientX - lastX, dy = e.clientY - lastY;
      if (Math.abs(dx) + Math.abs(dy) > 3) dragMoved = true;
      lastX = e.clientX; lastY = e.clientY;
      const r = canvas.parentElement.getBoundingClientRect();
      const scale = Math.min(r.width, r.height) * 0.43 * zoom;
      camX -= dx / scale; camY -= dy / scale;
      draw();
      return;
    }
    const h = hitTest(e.clientX, e.clientY);
    if (h !== hovered) { hovered = h; draw(); }
    if (h) {
      const r = canvas.parentElement.getBoundingClientRect();
      tip.style.display = "block";
      tip.style.left = Math.min(r.width - 270, e.clientX - r.left + 14) + "px";
      tip.style.top = Math.max(10, e.clientY - r.top - 12) + "px";
      const tfStr = h.transfer_fidelity >= 0 ? ` · TF=${h.transfer_fidelity}` : "";
      tip.innerHTML = `<strong>${escapeHtml(h.title)}</strong><div class="meta">${h.kind} · ${h.family} · craft ${h.craft}/4 · Elo ${h.elo}${tfStr}</div>`;
    } else {
      tip.style.display = "none";
    }
  });
  window.addEventListener("mouseup", e => {
    if (!dragging) return;
    dragging = false; canvas.classList.remove("dragging");
    if (!dragMoved) {
      const hit = hitTest(e.clientX, e.clientY);
      if (hit) { selected = hit; renderInspector(hit); draw(); }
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
    draw();
  }, { passive: false });

  function escapeHtml(s) {
    return String(s || "").replace(/[&<>"']/g, m => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m]));
  }

  function renderInspector(n) {
    const box = document.getElementById("inspector");
    const swatches = (n.palette || []).map(hx =>
      `<div class="swatch" style="background:${hx}" title="Copy ${hx}" data-hex="${hx}"></div>`
    ).join("");
    const prevHtml = n.thumb
      ? `<img src="${n.thumb}" alt="${escapeHtml(n.title)}" />`
      : `<div style="display:flex;width:100%;height:100%;">${(n.palette.length ? n.palette : [n.primary_hex]).map(h => `<div style="flex:1;background:${h}"></div>`).join("")}</div>`;
    const tfBadge = n.transfer_fidelity >= 0
      ? `<span class="pill good">Transfer ${n.transfer_fidelity}</span>`
      : `<span class="pill">Unverified transfer</span>`;
    box.innerHTML = `
      <div class="section-lbl" style="margin-top:0;">Specimen Inspector</div>
      <div class="preview-box">${prevHtml}</div>
      <div style="font-weight:700;font-size:14.5px;line-height:1.25;">${escapeHtml(n.title)}</div>
      <div style="font-family:var(--mono);font-size:11px;color:var(--ink-muted);margin:3px 0 6px;">${escapeHtml(n.id)}</div>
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
      <p style="font-size:12px;line-height:1.45;margin:6px 0;color:var(--ink);">${escapeHtml(n.summary)}</p>
      <div style="font-family:var(--mono);font-size:10.5px;color:var(--ink-muted);margin-bottom:8px;">
        Source: ${escapeHtml(n.source)} · ${escapeHtml(n.license)}
      </div>
      <div class="btn-row">
        <button type="button" class="btn primary" id="ins-set-bp">Set as Blueprint</button>
        <button type="button" class="btn" id="ins-add-sref">+ Add SREF</button>
      </div>
    `;
    box.querySelectorAll(".swatch").forEach(sw => {
      sw.onclick = () => navigator.clipboard && navigator.clipboard.writeText(sw.dataset.hex);
    });
    document.getElementById("ins-set-bp").onclick = () => { chordBlueprint = n; renderChord(); draw(); };
    document.getElementById("ins-add-sref").onclick = () => {
      if (chordSrefs.some(s => s.node.id === n.id)) return;
      if (chordSrefs.length >= 3) chordSrefs.shift();
      chordSrefs.push({ node: n, weight: chordSrefs.length === 0 ? 0.65 : 0.35 });
      renderChord(); draw();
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
        <span style="flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;" title="${escapeHtml(s.node.id)}">${escapeHtml(s.node.title)}</span>
        <input type="range" min="0.1" max="1.0" step="0.05" value="${s.weight}" />
        <span style="font-family:var(--mono);font-size:11px;width:30px;text-align:right;">${s.weight.toFixed(2)}</span>
        <button type="button" class="btn" style="padding:2px 6px;">×</button>
      `;
      row.querySelector("input").oninput = ev => { s.weight = parseFloat(ev.target.value); renderChord(); };
      row.querySelector("button").onclick = () => { chordSrefs.splice(i, 1); renderChord(); draw(); };
      srEl.appendChild(row);
    });
    const built = buildChordArtifacts();
    prEl.textContent = built.prompt || "Select a Blueprint + up to 3 SREFs to compile a live Nano Banana 3 prompt and CLI command.";
  }

  document.getElementById("btn-copy-cli").onclick = () => {
    const { cli } = buildChordArtifacts();
    if (cli && navigator.clipboard) navigator.clipboard.writeText(cli);
  };
  document.getElementById("btn-copy-prompt").onclick = () => {
    const { prompt } = buildChordArtifacts();
    if (prompt && navigator.clipboard) navigator.clipboard.writeText(prompt);
  };
  document.getElementById("btn-clear-chord").onclick = () => {
    chordBlueprint = null; chordSrefs = []; renderChord(); draw();
  };

  // Fly to farthest high-craft Wildcard from selected node
  document.getElementById("btn-wildcard").onclick = () => {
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
      draw();
    }
  };

  window.addEventListener("keydown", e => {
    if (e.key === "/" && document.activeElement.tagName !== "INPUT") {
      e.preventDefault(); document.getElementById("search-input").focus();
    } else if (e.key === "Escape") {
      selected = null; draw();
    }
  });

  resize();
  if (nodes.length) {
    const firstBp = nodes.find(n => n.kind === "blueprint" && n.has_visual) || nodes[0];
    selected = firstBp;
    chordBlueprint = firstBp;
    renderInspector(firstBp);
    renderChord();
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
