#!/usr/bin/env python3
"""dstack Deterministic Tooling, Library Precomputation & DOM/Render Gate.

Pure offline tooling bridge combining remark Markdown AST extraction, ELK.js
orthogonal layered layout, Culori + apca-w3 perceptual color verification,
opentype.js SVG glyph paths, d3-contour + polylabel geometry, Playwright
capture, and rbush 2D spatial overlap detection.

Zero LLM API calls live inside this module; exploratory analysis and code
generation are orchestrated externally by Antigravity native subagents while
all perceptual taste decisions remain in pixel-audit, gemini-embedding-2,
gemini-decision-1, and blind human pin-ups.
"""

from __future__ import annotations

import http.server
import json
import math
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote

SCRIPT_DIR = Path(__file__).resolve().parent
DSTACK_ROOT = SCRIPT_DIR.parent
SKILL_RUNTIME_DIR = DSTACK_ROOT / "runtime"
RUNTIME_CACHE_DIR = Path.home() / ".cache" / "dstack-runtime"


# ---------------------------------------------------------------------------
# 1. Offline Node ESM Runtime Resolver & Bridge Caller
# ---------------------------------------------------------------------------


def get_runtime_dir() -> Path:
    """Resolve runtime directory containing node_modules & lib_bridge.mjs."""
    if (SKILL_RUNTIME_DIR / "node_modules").is_dir():
        return SKILL_RUNTIME_DIR

    RUNTIME_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    for fname in ("package.json", "package-lock.json", "lib_bridge.mjs"):
        src = SKILL_RUNTIME_DIR / fname
        dst = RUNTIME_CACHE_DIR / fname
        if src.is_file():
            needs_copy = (
                not dst.is_file()
                or src.stat().st_size != dst.stat().st_size
                or int(src.stat().st_mtime) > int(dst.stat().st_mtime)
            )
            if needs_copy:
                shutil.copy2(src, dst)

    if not (RUNTIME_CACHE_DIR / "node_modules").is_dir():
        subprocess.run(
            ["npm", "ci", "--no-audit", "--no-fund"],
            cwd=str(RUNTIME_CACHE_DIR),
            check=True,
        )
    return RUNTIME_CACHE_DIR


def call_lib_bridge(*args: str, check: bool = True) -> dict[str, Any]:
    """Invoke lib_bridge.mjs inside the resolved Node runtime directory."""
    rt = get_runtime_dir()
    bridge = rt / "lib_bridge.mjs"
    proc = subprocess.run(
        ["node", str(bridge), *args],
        cwd=str(rt),
        capture_output=True,
        text=True,
    )
    if check and proc.returncode not in (0, 1):
        raise RuntimeError(
            f"lib_bridge {' '.join(args)} failed ({proc.returncode}): {proc.stderr or proc.stdout}"
        )
    if not proc.stdout.strip():
        raise RuntimeError(f"lib_bridge {' '.join(args)} produced empty output: {proc.stderr}")
    return json.loads(proc.stdout)


# ---------------------------------------------------------------------------
# 2. Deterministic Markdown AST Extraction & Baseline IR Builder
# ---------------------------------------------------------------------------


def _local_ir_from_ast(ast_bundle: dict[str, Any]) -> dict[str, Any]:
    docs = ast_bundle.get("documents", [])
    all_rules: list[str] = []
    all_headings: list[str] = []
    table_rows: list[list[str]] = []
    for d in docs:
        all_rules.extend(d.get("rule_ids", []))
        for h in d.get("headings", []):
            all_headings.append(h.get("text", ""))
        for tb in d.get("tables", []):
            table_rows.extend(tb.get("rows", []))

    seen_rules = sorted(set(all_rules))[:16]
    groups = [
        {"id": "g_semantic", "label": "Z0 · Reframe & AST Plane", "plane": "Z0"},
        {"id": "g_code", "label": "Z1/Z2 · Deterministic Libraries & Code", "plane": "Z2"},
        {"id": "g_darkroom", "label": "Z3 · Optics, Relief & Matte", "plane": "Z3"},
        {"id": "g_evals", "label": "Z4 · Pixel Court & Taste Jury", "plane": "Z4"},
    ]
    nodes = [
        {"id": "n_ast", "label": "Markdown AST + Reframe", "role": "source", "group": "g_semantic", "metric": f"{len(all_headings)} sections"},
        {"id": "n_genome", "label": "6-Gene Genome & Budget", "role": "constraint", "group": "g_semantic", "metric": "B <= 3.0"},
        {"id": "n_lib", "label": "ELK · APCA · OpenType · RBush", "role": "geometry", "group": "g_code", "metric": "0 overlaps"},
        {"id": "n_optics", "label": "Image / Omni / Matte Z3", "role": "optics", "group": "g_darkroom", "metric": "ΔE >= 12"},
        {"id": "n_audit", "label": "Pixel Audit & Safe-Zone", "role": "gate", "group": "g_evals", "metric": "T0 Lock"},
        {"id": "n_taste", "label": "3072d Manifold + Decision-1", "role": "router", "group": "g_evals", "metric": "0 out tok"},
        {"id": "n_hatch", "label": "Antipode Jump / Pin-Up", "role": "escape", "group": "g_evals", "metric": "conf < 0.60"},
    ]
    edges = [
        {"id": "e1", "from": "n_ast", "to": "n_genome", "label": "derive", "kind": "data"},
        {"id": "e2", "from": "n_genome", "to": "n_lib", "label": "layout + tokens", "kind": "data"},
        {"id": "e3", "from": "n_genome", "to": "n_optics", "label": "relight / peel", "kind": "data"},
        {"id": "e4", "from": "n_lib", "to": "n_audit", "label": "compose Z0-Z4", "kind": "data"},
        {"id": "e5", "from": "n_optics", "to": "n_audit", "label": "matte Z3", "kind": "data"},
        {"id": "e6", "from": "n_audit", "to": "n_taste", "label": "T0/T1 pass", "kind": "gate"},
        {"id": "e7", "from": "n_taste", "to": "n_hatch", "label": "conf<0.60 / T-", "kind": "escape"},
    ]
    return {
        "ok": True,
        "backend": "local-remark-ast",
        "title": all_headings[0] if all_headings else "dstack System Architecture",
        "subtitle": "Structured IR extracted offline from Markdown AST",
        "governing_tension": "Deterministic T0 Physics Constraints vs. Guided Creative Divergence (T1 Overrides)",
        "groups": groups,
        "nodes": nodes,
        "edges": edges,
        "invariants": seen_rules or ["T0-wcag-body >= 4.5:1", "T0-figure-ground >= 12", "T1-calm-ground >= 0.50"],
        "failure_hatches": [
            "reverts >= 2 -> Premise Break & Medium Promotion",
            "in_slop_basin -> Taste Antipode Jump",
            "conf < 0.60 -> Sealed Blind Human Pin-Up",
        ],
        "manifold_points": [
            {"label": "T+ Canon Ridge", "x": 0.28, "y": 0.34, "amp": 1.0, "role": "canon"},
            {"label": "T- Slop Basin", "x": 0.72, "y": 0.68, "amp": -0.95, "role": "slop"},
            {"label": "H History Drift", "x": 0.56, "y": 0.38, "amp": -0.35, "role": "history"},
            {"label": "Antipode Jump", "x": 0.24, "y": 0.72, "amp": 0.65, "role": "antipode"},
        ],
        "source_files": [d.get("basename", "") for d in docs],
        "ast_stats": {
            "doc_count": len(docs),
            "heading_count": len(all_headings),
            "table_row_count": len(table_rows),
            "rule_id_count": len(seen_rules),
        },
    }


def extract_md_ast(
    md_paths: list[str | Path],
    out_path: str | Path | None = None,
    ir_out_path: str | Path | None = None,
) -> dict[str, Any]:
    """Parse Markdown spec files via unified/remark AST and emit deterministic stats + baseline IR."""
    resolved = [str(Path(p).resolve()) for p in md_paths]
    ast_bundle = call_lib_bridge("md-ast", *resolved)
    baseline_ir = _local_ir_from_ast(ast_bundle)

    if out_path is not None:
        out_p = Path(out_path)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(ast_bundle, indent=2), encoding="utf-8")

    if ir_out_path is not None:
        ir_p = Path(ir_out_path)
        ir_p.parent.mkdir(parents=True, exist_ok=True)
        ir_p.write_text(json.dumps(baseline_ir, indent=2), encoding="utf-8")

    return {
        "ok": True,
        "command": "md-ast",
        "documents": ast_bundle.get("documents", []),
        "ast_stats": baseline_ir["ast_stats"],
        "baseline_ir": baseline_ir,
        "out_file": str(out_path) if out_path else None,
        "ir_out_file": str(ir_out_path) if ir_out_path else None,
    }


# ---------------------------------------------------------------------------
# 3. Deterministic Offline Library Precomputation (ELK/APCA/OpenType/d3/Polylabel)
# ---------------------------------------------------------------------------


def _load_json_or_dict(val: dict[str, Any] | str | Path) -> dict[str, Any]:
    if isinstance(val, dict):
        return val
    p = Path(val)
    if not p.is_file():
        raise FileNotFoundError(f"JSON file not found: {p}")
    return json.loads(p.read_text(encoding="utf-8"))


def precompute_library_data(
    genome_or_path: dict[str, Any] | str | Path,
    ir_or_path: dict[str, Any] | str | Path,
    out_dir: str | Path,
    *,
    hero_asset_path: str | Path | None = None,
) -> dict[str, Any]:
    """Compute ELK layout, OKLCH/APCA tokens, OpenType glyph paths, and d3-contour/polylabel data."""
    genome = _load_json_or_dict(genome_or_path)
    doc_ir = _load_json_or_dict(ir_or_path)
    out_p = Path(out_dir)
    out_p.mkdir(parents=True, exist_ok=True)

    hero_rel: str | None = None
    if hero_asset_path is not None:
        src_hero = Path(hero_asset_path)
        if not src_hero.is_file():
            raise FileNotFoundError(f"Hero asset not found: {src_hero}")
        dst_hero = out_p / f"hero_asset{src_hero.suffix.lower()}"
        if src_hero.resolve() != dst_hero.resolve():
            shutil.copy2(src_hero, dst_hero)
        hero_rel = dst_hero.name

    genes = genome.get("genes") or {}
    preset = str(genome.get("preset") or "editorial")

    # A. Build ELK compound layered DAG from doc_ir groups/nodes/edges
    groups_map: dict[str, dict[str, Any]] = {}
    for g in doc_ir.get("groups", []):
        gid = g["id"]
        groups_map[gid] = {
            "id": gid,
            "label": g.get("label", gid),
            "layoutOptions": {
                "elk.padding": "[top=48,left=26,bottom=26,right=26]",
                "elk.spacing.nodeNode": "34",
            },
            "children": [],
        }

    orphan_nodes = []
    for n in doc_ir.get("nodes", []):
        n_obj = {
            "id": n["id"],
            "label": n.get("label", n["id"]),
            "role": n.get("role", "node"),
            "metric": n.get("metric", ""),
            "width": 236,
            "height": 74,
        }
        gid = n.get("group")
        if gid and gid in groups_map:
            groups_map[gid]["children"].append(n_obj)
        else:
            orphan_nodes.append(n_obj)

    elk_in = {
        "id": "root",
        "layoutOptions": {
            "elk.algorithm": "layered",
            "elk.direction": "DOWN",
            "elk.edgeRouting": "ORTHOGONAL",
            "elk.spacing.nodeNode": "38",
            "elk.layered.spacing.nodeNodeBetweenLayers": "58",
            "elk.hierarchyHandling": "INCLUDE_CHILDREN",
        },
        "children": [g for g in groups_map.values() if g["children"]] + orphan_nodes,
        "edges": [
            {
                "id": e.get("id", f"e_{idx}"),
                "sources": [e["from"]],
                "targets": [e["to"]],
                "label": e.get("label", ""),
                "kind": e.get("kind", "data"),
            }
            for idx, e in enumerate(doc_ir.get("edges", []))
        ],
    }
    elk_in_path = out_p / "_elk_in.json"
    elk_in_path.write_text(json.dumps(elk_in), encoding="utf-8")
    try:
        elk_layout = call_lib_bridge("elk-layout", str(elk_in_path))
    finally:
        elk_in_path.unlink(missing_ok=True)

    # B. Verified Palette & APCA Contrast Tokens via Culori + apca-w3
    if preset == "chromatic-poster":
        bg_hex = "#30229E"
        panel_hex = "#1C1366"
        fg_hex = "#F4F2F8"
        muted_hex = "#D6D1F0"
        accent_raw = call_lib_bridge("oklch-palette", "#EB62FB", "4", "--mode", "analog")
        accent_hex = "#EB62FB"
    elif preset == "dense-instrument":
        bg_hex = "#F4F2EC"
        panel_hex = "#FFFFFF"
        fg_hex = "#141519"
        muted_hex = "#4B4E58"
        accent_raw = call_lib_bridge("oklch-palette", "#C84B31", "3", "--mode", "dyad")
        accent_hex = "#C84B31"
    elif preset == "atelier-world":
        bg_hex = "#5A7694"
        panel_hex = "#EAE4D8"
        fg_hex = "#161922"
        muted_hex = "#3E4A59"
        accent_raw = call_lib_bridge("oklch-palette", "#B84A2C", "3", "--mode", "dyad")
        accent_hex = "#B84A2C"
    else:
        bg_hex = "#F4EFE6"
        panel_hex = "#EAE3D5"
        fg_hex = "#181614"
        muted_hex = "#4F4941"
        accent_raw = call_lib_bridge("oklch-palette", "#8F222D", "4", "--mode", "analog")
        accent_hex = "#8F222D"

    apca_body = call_lib_bridge("apca-check", fg_hex, bg_hex, check=False)
    apca_muted = call_lib_bridge("apca-check", muted_hex, bg_hex, check=False)
    apca_panel = call_lib_bridge("apca-check", fg_hex, panel_hex, check=False)
    palette_tokens = {
        "bg_hex": bg_hex,
        "panel_hex": panel_hex,
        "fg_hex": fg_hex,
        "muted_hex": muted_hex,
        "accent_hex": accent_hex,
        "swatches": accent_raw.get("swatches", []),
        "apca_verified": {
            "fg_on_bg_lc": apca_body.get("apca_lc"),
            "muted_on_bg_lc": apca_muted.get("apca_lc"),
            "fg_on_panel_lc": apca_panel.get("apca_lc"),
        },
    }

    # C. Real Font SVG Path Outline via opentype.js
    title_text = (doc_ir.get("title") or "DSTACK").strip()
    display_word = title_text.split()[0].upper() if title_text else "DSTACK"
    if len(display_word) > 14:
        display_word = display_word[:14]
    font_alias = (
        "serif_bold"
        if genes.get("T") == "didone-14-1"
        else ("mono_bold" if genes.get("T") == "tabular-mono" else "sans_bold")
    )
    headline_outline = call_lib_bridge("opentype-outline", font_alias, display_word, "168")

    # D. d3-contour Phase-Space Terrain + Polylabel Calm Pocket
    peaks = []
    for mp in doc_ir.get("manifold_points", []):
        peaks.append({
            "x": mp.get("x", 0.5),
            "y": mp.get("y", 0.5),
            "amp": mp.get("amp", 1.0),
            "sigma": 0.16,
            "role": mp.get("role", "canon"),
        })
    c_spec = {"grid_w": 72, "grid_h": 72, "width": 1000, "height": 900, "levels": 14, "peaks": peaks}
    cp_path = out_p / "_contour_in.json"
    cp_path.write_text(json.dumps(c_spec), encoding="utf-8")
    try:
        contour_terrain = call_lib_bridge("contour-terrain", str(cp_path))
    finally:
        cp_path.unlink(missing_ok=True)

    pp_poly = [
        [[40, 40], [960, 40], [960, 860], [40, 860], [40, 40]],
        [[180, 160], [460, 160], [460, 460], [180, 460], [180, 160]],
        [[520, 440], [880, 440], [880, 780], [520, 780], [520, 440]],
    ]
    pp_path = out_p / "_poly_in.json"
    pp_path.write_text(json.dumps(pp_poly), encoding="utf-8")
    try:
        calm_pocket = call_lib_bridge("polylabel-pocket", str(pp_path))
    finally:
        pp_path.unlink(missing_ok=True)

    fonts_info = call_lib_bridge("fonts")

    bundle = {
        "elk_layout": elk_layout,
        "palette_tokens": palette_tokens,
        "headline_outline": headline_outline,
        "contour_terrain": contour_terrain,
        "calm_pocket": calm_pocket,
        "fonts": fonts_info.get("fonts", {}),
        "hero_rel": hero_rel,
    }
    out_file = out_p / "precomputed_libs.json"
    out_file.write_text(json.dumps(bundle, indent=2), encoding="utf-8")
    return {
        "ok": True,
        "command": "precompute",
        "out_file": str(out_file),
        "preset": preset,
        "hero_rel": hero_rel,
        "elk_node_count": elk_layout.get("node_count", 0),
        "contour_count": len(contour_terrain.get("contours", [])),
        "apca_verified": palette_tokens["apca_verified"],
        "calm_pocket": calm_pocket,
    }


# ---------------------------------------------------------------------------
# 4. Deterministic DOM & Spatial Audit (Playwright + RBush Zero-Overlap)
# ---------------------------------------------------------------------------


def _make_runtime_handler(root_dir: Path, runtime_dir: Path):
    class DualRootHandler(http.server.SimpleHTTPRequestHandler):
        def translate_path(self, req_path: str) -> str:
            clean = unquote(req_path.split("?", 1)[0].split("#", 1)[0])
            if clean.startswith("/runtime/"):
                base, rel = runtime_dir, clean[len("/runtime/"):]
            else:
                base, rel = root_dir, clean
            target = (base / rel.lstrip("/")).resolve()
            return str(target) if target.is_relative_to(base.resolve()) else ""

        def log_message(self, format: str, *args: Any) -> None:
            return

    return DualRootHandler


RESPONSIVE_VIEWPORTS: tuple[tuple[int, int], ...] = (
    (1440, 900),
    (768, 1024),
    (390, 844),
)

_DOM_EVAL_JS = """([vw, vh, checkA11y, allowVerticalScroll]) => {
    const docEl = document.documentElement;
    const scrollW = Math.max(docEl.scrollWidth, document.body ? document.body.scrollWidth : 0);
    const scrollH = Math.max(docEl.scrollHeight, document.body ? document.body.scrollHeight : 0);

    const leafBoxes = [];
    const allEls = Array.from(document.querySelectorAll("body *"));
    let idx = 0;
    for (const el of allEls) {
        const tag = el.tagName.toLowerCase();
        if (["script", "style", "meta", "link"].includes(tag)) continue;
        if (el.closest("svg")) continue;
        const st = window.getComputedStyle(el);
        if (st.display === "none" || st.visibility === "hidden" || parseFloat(st.opacity) === 0) continue;
        const hasChildEl = Array.from(el.children).some(ch => ch.tagName.toLowerCase() !== "br");
        if (hasChildEl && el.getAttribute("data-audit-text") !== "leaf") continue;
        const txt = (el.innerText || el.textContent || "").trim();
        if (!txt) continue;
        const r = el.getBoundingClientRect();
        if (r.width < 2 || r.height < 2) continue;
        leafBoxes.push({
            id: `html_${idx++}:${txt.slice(0, 24)}`,
            minX: Number(r.left.toFixed(1)),
            minY: Number(r.top.toFixed(1)),
            maxX: Number(r.right.toFixed(1)),
            maxY: Number(r.bottom.toFixed(1)),
        });
    }

    const svgTexts = Array.from(document.querySelectorAll("svg text"));
    for (const el of svgTexts) {
        if (el.getAttribute("data-decorative") === "true") continue;
        const st = window.getComputedStyle(el);
        if (st.display === "none" || st.visibility === "hidden" || parseFloat(st.opacity) === 0) continue;
        const txt = (el.textContent || "").trim();
        if (!txt) continue;
        const r = el.getBoundingClientRect();
        if (r.width < 2 || r.height < 2) continue;
        leafBoxes.push({
            id: `svg_${idx++}:${txt.slice(0, 24)}`,
            minX: Number(r.left.toFixed(1)),
            minY: Number(r.top.toFixed(1)),
            maxX: Number(r.right.toFixed(1)),
            maxY: Number(r.bottom.toFixed(1)),
        });
    }

    const outOfBounds = leafBoxes.filter(b =>
        allowVerticalScroll
            ? (b.minX < -4 || b.maxX > vw + 4)
            : (b.minX < -4 || b.minY < -4 || b.maxX > vw + 4 || b.maxY > vh + 4)
    );
    const hasCanvasOrSvg = document.querySelectorAll("svg, canvas, img").length > 0;

    let a11y = null;
    if (checkA11y) {
        const violations = [];
        const isVisible = (el) => {
            const st = window.getComputedStyle(el);
            if (st.display === "none" || st.visibility === "hidden" || parseFloat(st.opacity) === 0) return false;
            const r = el.getBoundingClientRect();
            return r.width > 0 && r.height > 0;
        };

        // 1. Missing alt attribute on visible <img>
        const imgs = Array.from(document.querySelectorAll("img"));
        const missingAlt = [];
        for (const img of imgs) {
            if (!isVisible(img)) continue;
            if (img.getAttribute("aria-hidden") === "true" || img.getAttribute("role") === "presentation") continue;
            if (!img.hasAttribute("alt")) {
                missingAlt.push((img.getAttribute("src") || "img").slice(0, 48));
            }
        }
        if (missingAlt.length > 0) {
            violations.push({
                rule: "a11y-img-alt",
                count: missingAlt.length,
                samples: missingAlt.slice(0, 5),
                message: `${missingAlt.length} visible <img> element(s) missing alt attribute.`,
            });
        }

        // 2. Unlabeled interactive controls
        const controls = Array.from(document.querySelectorAll("button, a[href], input, select, textarea, [role='button']"));
        const unlabeled = [];
        const minTap = vw <= 480 ? 44 : 24;
        const smallTargets = [];

        for (const el of controls) {
            const tag = el.tagName.toLowerCase();
            if (tag === "input" && (el.getAttribute("type") || "").toLowerCase() === "hidden") continue;
            if (!isVisible(el)) continue;

            const ariaLabel = (el.getAttribute("aria-label") || "").trim();
            const ariaLabelledBy = (el.getAttribute("aria-labelledby") || "").trim();
            const title = (el.getAttribute("title") || "").trim();
            const text = (el.innerText || el.textContent || "").trim();
            const id = el.getAttribute("id");
            const hasForLabel = id ? Boolean(document.querySelector(`label[for="${CSS.escape(id)}"]`)) : false;
            const hasWrapLabel = Boolean(el.closest("label"));
            const placeholder = (el.getAttribute("placeholder") || "").trim();
            const hasName = Boolean(ariaLabel || ariaLabelledBy || title || text || hasForLabel || hasWrapLabel || (tag === "input" && placeholder));

            if (!hasName) {
                unlabeled.push(`${tag}${id ? '#' + id : ''}`);
            }

            // 3. Tap target sizing (skip inline prose links inside <p> or <li>)
            const isInlineProseLink = tag === "a" && Boolean(el.closest("p, li"));
            if (!isInlineProseLink) {
                const r = el.getBoundingClientRect();
                if (r.width < minTap - 0.5 || r.height < minTap - 0.5) {
                    smallTargets.push({
                        tag,
                        label: (text || ariaLabel || id || tag).slice(0, 24),
                        width: Number(r.width.toFixed(1)),
                        height: Number(r.height.toFixed(1)),
                        min_required: minTap,
                    });
                }
            }
        }
        if (unlabeled.length > 0) {
            violations.push({
                rule: "a11y-control-label",
                count: unlabeled.length,
                samples: unlabeled.slice(0, 5),
                message: `${unlabeled.length} interactive control(s) lack an accessible name.`,
            });
        }
        if (smallTargets.length > 0) {
            violations.push({
                rule: "a11y-tap-target",
                count: smallTargets.length,
                samples: smallTargets.slice(0, 5),
                message: `${smallTargets.length} control(s) below ${minTap}x${minTap}px tap target minimum at ${vw}px width.`,
            });
        }

        // 4. Tiny body text floor (< 12px on p/li/td)
        const tinyText = [];
        for (const el of Array.from(document.querySelectorAll("p, li, td"))) {
            if (!isVisible(el)) continue;
            const txt = (el.innerText || "").trim();
            if (!txt) continue;
            const fs = parseFloat(window.getComputedStyle(el).fontSize || "16");
            if (fs < 11.9) {
                tinyText.push({ tag: el.tagName.toLowerCase(), font_size_px: Number(fs.toFixed(1)), sample: txt.slice(0, 24) });
            }
        }
        if (tinyText.length > 0) {
            violations.push({
                rule: "a11y-body-font-floor",
                count: tinyText.length,
                samples: tinyText.slice(0, 5),
                message: `${tinyText.length} body text block(s) below 12px legibility floor.`,
            });
        }

        // 5. Reduced motion & landmark telemetry
        let hasReducedMotionCss = false;
        for (const sheet of Array.from(document.styleSheets)) {
            try {
                for (const rule of Array.from(sheet.cssRules || [])) {
                    if (rule.cssText && rule.cssText.includes("prefers-reduced-motion")) {
                        hasReducedMotionCss = true;
                        break;
                    }
                }
            } catch (_) {}
            if (hasReducedMotionCss) break;
        }
        const hasMainLandmark = Boolean(document.querySelector("main, [role='main']"));
        const hasH1 = Boolean(document.querySelector("h1"));

        a11y = {
            ok: violations.length === 0,
            viewport_width: vw,
            min_tap_target_px: minTap,
            has_main_landmark: hasMainLandmark,
            has_h1: hasH1,
            has_reduced_motion_css: hasReducedMotionCss,
            violation_count: violations.length,
            violations,
        };
    }

    return {
        scrollW,
        scrollH,
        overflow_x_px: Math.max(0, scrollW - vw),
        overflow_y_px: Math.max(0, scrollH - vh),
        leaf_text_count: leafBoxes.length,
        out_of_bounds_count: outOfBounds.length,
        out_of_bounds: outOfBounds.slice(0, 8),
        has_visual_surface: hasCanvasOrSvg,
        boxes: leafBoxes,
        a11y,
    };
}"""


def _check_rbush_overlaps(boxes: list[dict[str, Any]]) -> dict[str, Any]:
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as tf:
        json.dump(boxes, tf)
        boxes_tmp = Path(tf.name)
    try:
        return call_lib_bridge("rbush-overlap", str(boxes_tmp), check=False)
    finally:
        boxes_tmp.unlink(missing_ok=True)


_READY_TIMEOUT_MS = 15_000


def _wait_for_render(page) -> None:
    """Wait for an opted-in renderer, otherwise settle fonts and layout after load."""
    # Some bundles only assign the flag after an asynchronous first draw.
    uses_signal = page.evaluate("""() => '__DSTACK_READY__' in window ||
        Array.from(document.scripts).some(s => !s.src && s.textContent.includes('__DSTACK_READY__'))""")
    if uses_signal:
        page.wait_for_function("window.__DSTACK_READY__ === true", timeout=_READY_TIMEOUT_MS)
    page.wait_for_function("document.fonts.status === 'loaded'", timeout=_READY_TIMEOUT_MS)
    page.evaluate("() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => done())))")


def run_dom_audit(
    html_path: str | Path,
    *,
    out_png: str | Path | None = None,
    viewport: tuple[int, int] = (1200, 1600),
    serve_root: str | Path | None = None,
    responsive: bool = False,
    check_a11y: bool = False,
) -> dict[str, Any]:
    """Render HTML via Playwright, collect leaf text boxes, check rbush 0-overlaps, overflow, optional 3-width responsive sweep, and a11y."""
    from playwright.sync_api import TimeoutError as PlaywrightTimeout
    from playwright.sync_api import sync_playwright

    hp = Path(html_path).resolve()
    if not hp.is_file():
        raise FileNotFoundError(f"HTML file not found: {hp}")

    root = Path(serve_root).resolve() if serve_root else hp.parent
    rel_url = quote(hp.relative_to(root).as_posix())

    vw, vh = int(viewport[0]), int(viewport[1])
    png_path = Path(out_png) if out_png else hp.with_suffix(".png")
    png_path.parent.mkdir(parents=True, exist_ok=True)

    rt_dir = get_runtime_dir()
    handler = _make_runtime_handler(root, rt_dir)
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    srv = threading.Thread(target=httpd.serve_forever, daemon=True)
    srv.start()

    target_viewports: list[tuple[int, int]] = (
        list(RESPONSIVE_VIEWPORTS) if responsive else [(vw, vh)]
    )
    allow_vertical_scroll = bool(responsive)
    sweep_reports: list[dict[str, Any]] = []

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                args=[
                    "--use-gl=angle",
                    "--use-angle=swiftshader",
                    "--enable-unsafe-swiftshader",
                    "--ignore-gpu-blocklist",
                    "--no-sandbox",
                ]
            )
            for idx_vp, (cur_w, cur_h) in enumerate(target_viewports):
                c_errors: list[str] = []
                p_errors: list[str] = []
                page = browser.new_page(viewport={"width": cur_w, "height": cur_h}, device_scale_factor=1)
                page.on("pageerror", lambda err, buf=p_errors: buf.append(str(err)))
                page.on(
                    "console",
                    lambda msg, buf=c_errors: buf.append(msg.text) if msg.type == "error" else None,
                )

                page.goto(f"http://127.0.0.1:{port}/{rel_url}", wait_until="load", timeout=45000)
                try:
                    _wait_for_render(page)
                except PlaywrightTimeout:
                    p_errors.append("Render timed out waiting for window.__DSTACK_READY__ or document fonts.")

                stats = page.evaluate(_DOM_EVAL_JS, [cur_w, cur_h, bool(check_a11y), allow_vertical_scroll])

                if responsive:
                    shot_path = (
                        png_path
                        if idx_vp == 0
                        else png_path.with_name(f"{png_path.stem}_{cur_w}{png_path.suffix}")
                    )
                else:
                    shot_path = png_path
                page.screenshot(path=str(shot_path), full_page=False)
                page.close()

                rb = _check_rbush_overlaps(stats.get("boxes", []))
                overlap_count = int(rb.get("overlap_count", 0))
                if responsive:
                    overflow_ok = stats.get("overflow_x_px", 0) <= 2
                else:
                    overflow_ok = (stats.get("overflow_x_px", 0) <= 2) and (stats.get("overflow_y_px", 0) <= 2)
                oob_ok = int(stats.get("out_of_bounds_count", 0)) == 0
                errors_ok = (len(c_errors) == 0) and (len(p_errors) == 0)
                surface_ok = (
                    bool(stats.get("has_visual_surface")) or (int(stats.get("leaf_text_count", 0)) > 0)
                    if (responsive or check_a11y)
                    else bool(stats.get("has_visual_surface"))
                )
                a11y_data = stats.get("a11y")
                a11y_ok = True if not check_a11y else bool(a11y_data and a11y_data.get("ok"))

                vp_ok = errors_ok and overflow_ok and oob_ok and (overlap_count == 0) and surface_ok and a11y_ok
                sweep_reports.append({
                    "ok": vp_ok,
                    "viewport": [cur_w, cur_h],
                    "out_png": str(shot_path),
                    "console_errors": c_errors,
                    "page_errors": p_errors,
                    "overflow_x_px": stats.get("overflow_x_px", 0),
                    "overflow_y_px": stats.get("overflow_y_px", 0),
                    "overflow_ok": overflow_ok,
                    "out_of_bounds_count": stats.get("out_of_bounds_count", 0),
                    "out_of_bounds": stats.get("out_of_bounds", []),
                    "leaf_text_count": stats.get("leaf_text_count", 0),
                    "overlap_count": overlap_count,
                    "overlaps": rb.get("overlaps", []),
                    "has_visual_surface": bool(stats.get("has_visual_surface")),
                    "a11y": a11y_data,
                })
            browser.close()
    finally:
        httpd.shutdown()
        httpd.server_close()
        srv.join()

    primary = sweep_reports[0]
    overall_ok = all(r["ok"] for r in sweep_reports)

    out: dict[str, Any] = {
        "ok": overall_ok,
        "command": "dom-audit",
        "html": str(hp),
        "out_png": primary["out_png"],
        "viewport": primary["viewport"],
        "console_errors": primary["console_errors"],
        "page_errors": primary["page_errors"],
        "overflow_x_px": primary["overflow_x_px"],
        "overflow_y_px": primary["overflow_y_px"],
        "overflow_ok": all(r["overflow_ok"] for r in sweep_reports),
        "out_of_bounds_count": sum(r["out_of_bounds_count"] for r in sweep_reports),
        "out_of_bounds": primary["out_of_bounds"],
        "leaf_text_count": primary["leaf_text_count"],
        "overlap_count": sum(r["overlap_count"] for r in sweep_reports),
        "overlaps": primary["overlaps"],
    }
    if responsive:
        out["responsive"] = True
        out["responsive_viewports"] = sweep_reports
    if check_a11y:
        all_a11y_violations: list[dict[str, Any]] = []
        for r in sweep_reports:
            if r["a11y"] and r["a11y"].get("violations"):
                for v in r["a11y"]["violations"]:
                    all_a11y_violations.append({"viewport": r["viewport"], **v})
        out["a11y"] = {
            "ok": len(all_a11y_violations) == 0,
            "violation_count": len(all_a11y_violations),
            "violations": all_a11y_violations,
            "primary": primary["a11y"],
        }
    return out


# ---------------------------------------------------------------------------
# 5. Unified Render Gate (DOM + RBush + Safe-Zone + Pixel-Audit + Taste + Jury)
# ---------------------------------------------------------------------------


def gate_render(
    html_path: str | Path,
    out_png: str | Path,
    genome_path: str | Path,
    *,
    manifold_path: str | Path | None = None,
    viewport: tuple[int, int] = (1200, 1600),
    backend: str = "local",
    responsive: bool = False,
    check_a11y: bool = False,
) -> dict[str, Any]:
    """Gate the render on browser and pixel checks. Report quality advice for the primary capture."""
    import dstack_cli
    import dstack_darkroom

    man_p = Path(manifold_path) if manifold_path is not None else None
    if man_p is not None and not man_p.is_file():
        raise FileNotFoundError(f"Taste manifold file not found: {man_p}")

    genome = _load_json_or_dict(genome_path)
    vw, vh = int(viewport[0]), int(viewport[1])
    if responsive:
        vw, vh = RESPONSIVE_VIEWPORTS[0]
    g = math.gcd(vw, vh)
    ratio_str = f"{vw // g}:{vh // g}"

    out_p = Path(out_png)
    dom = run_dom_audit(
        html_path,
        out_png=out_p,
        viewport=(vw, vh),
        responsive=responsive,
        check_a11y=check_a11y,
    )
    sz = dstack_cli.safe_zone(out_p, ratio=ratio_str)

    preset = str(genome.get("preset") or "editorial")
    overrides: list[str] = []
    trans = genome.get("transgression")
    if isinstance(trans, dict) and trans.get("override_flag"):
        overrides.append(str(trans["override_flag"]))

    pa = dstack_cli.pixel_audit(out_p, overrides=overrides, preset=preset)

    jury = dstack_darkroom.calibrate_jury(
        out_p,
        manifold_path=man_p,
        preset=preset,
        genome=genome,
        backend=backend,
    )

    taste_res = jury["taste"]

    # run_dom_audit aggregates every requested viewport, including page errors,
    # missing visual surfaces and accessibility violations seen only on mobile.
    mechanical_ok = dom["ok"] and sz["ok"] and pa["tier0_pass"]
    render_ok = mechanical_ok and pa["ok"]
    if not render_ok:
        disposition = "repair_render"
    elif jury["route"] != "SHIP_APPROVED" or (taste_res and taste_res["in_slop_basin"]):
        disposition = "review_quality"
    else:
        disposition = "render_passed"

    dom_summary: dict[str, Any] = {
        "ok": dom["ok"],
        "console_errors": dom["console_errors"],
        "page_errors": dom["page_errors"],
        "overflow_ok": dom["overflow_ok"],
        "overflow_x_px": dom["overflow_x_px"],
        "overflow_y_px": dom["overflow_y_px"],
        "out_of_bounds": dom["out_of_bounds"],
        "overlap_count": dom["overlap_count"],
        "overlaps": dom["overlaps"],
        "leaf_text_count": dom["leaf_text_count"],
    }
    if responsive:
        dom_summary["responsive_viewports"] = [
            {
                "viewport": r["viewport"],
                "ok": r["ok"],
                "console_errors": r["console_errors"],
                "page_errors": r["page_errors"],
                "has_visual_surface": r["has_visual_surface"],
                "leaf_text_count": r["leaf_text_count"],
                "out_of_bounds_count": r["out_of_bounds_count"],
                "overflow_x_px": r["overflow_x_px"],
                "overlap_count": r["overlap_count"],
                "out_png": r["out_png"],
            }
            for r in dom.get("responsive_viewports", [])
        ]
    if check_a11y:
        dom_summary["a11y"] = dom.get("a11y")

    return {
        "ok": render_ok,
        "render_ok": render_ok,
        "disposition": disposition,
        "command": "gate-render",
        "mechanical_ok": mechanical_ok,
        "genome_id": genome.get("id"),
        "preset": preset,
        "out_png": str(out_p),
        "dom": dom_summary,
        "safe_zone_ok": sz["ok"],
        "pixel_audit": {
            "ok": pa["ok"],
            "preset": pa["preset"],
            "tier0_pass": pa["tier0_pass"],
            "tier1_pass": pa["tier1_pass"],
            "calm_ground_ratio": pa["calm_ground_ratio"],
            "accent_share": pa["accent_share"],
            "hue_clusters": pa["chromatic_hue_clusters"],
            "figure_ground_delta_e": pa["figure_ground_delta_e"],
            "bg_grain_std": pa["bg_grain_std"],
            "violations": pa["violations"],
        },
        "taste": {
            "taste_pull": taste_res["taste_pull"],
            "in_slop_basin": taste_res["in_slop_basin"],
            "backend": taste_res["backend"],
        } if taste_res else None,
        "jury": {
            "advisory": True,
            "viewport": [vw, vh],
            "route": jury["route"],
            "mean_confidence": jury["mean_confidence"],
            "backend": jury["backend"],
            "reason": jury["reason"],
            "answers": jury["answers"],
        },
    }

