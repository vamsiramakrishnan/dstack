"""Checks: measurable gates on rendered pixels and layouts."""

from __future__ import annotations

import argparse
import re
from typing import Any

import dstack_tooling

from ..audit import AUDIT_PRESETS, contrast_check, pixel_audit
from ..common import emit
from ..compare import pixel_diff
from ..framing import crop_cell, safe_zone
from ._registry import Command


def _add_contrast(sub: Any) -> None:
    p_contrast = sub.add_parser(
        "contrast",
        help="Compute WCAG 2.1 contrast ratio, CIE76 Lab ΔE, pass flags, and suggested fg hex.",
    )
    p_contrast.add_argument("fg_hex", help="Foreground color hex (e.g. #1B1A17).")
    p_contrast.add_argument("bg_hex", help="Background color hex (e.g. #F4F1EA).")
    p_contrast.add_argument(
        "--json",
        action="store_true",
        help="Emit structured JSON output (default output format).",
    )


def _run_contrast(args: argparse.Namespace) -> int | None:
    result = contrast_check(args.fg_hex, args.bg_hex)
    return emit(result)


def _add_pixel_audit(sub: Any) -> None:
    p_audit = sub.add_parser(
        "pixel-audit",
        help="Measure perceptual image stats (luma, grain, palette, calm ground, accent, hue clusters, ΔE, entropy).",
    )
    p_audit.add_argument("image", help="Path to PNG/JPG/WebP image to audit.")
    p_audit.add_argument(
        "--preset",
        choices=sorted(AUDIT_PRESETS.keys()),
        default="minimal",
        help="Domain Tier 1 preset: minimal (default), editorial, chromatic-poster, dense-instrument, expressive-narrative, or atelier-world.",
    )
    p_audit.add_argument(
        "--min-calm",
        type=float,
        default=None,
        help="Tier 1 minimum calm_ground_ratio (defaults from --preset; 0.55 for minimal).",
    )
    p_audit.add_argument(
        "--max-accent",
        type=float,
        default=None,
        help="Tier 1 maximum high-chroma accent_share (defaults from --preset; 0.02 for minimal).",
    )
    p_audit.add_argument(
        "--min-grain",
        type=float,
        default=None,
        help="Tier 1 minimum background micro-grain std (defaults from --preset; 0.0 for minimal).",
    )
    p_audit.add_argument(
        "--max-hue-clusters",
        type=int,
        default=None,
        help="Tier 1 maximum distinct high-chroma Lab hue peaks (e.g. 2 for disciplined chromatic dyads).",
    )
    p_audit.add_argument(
        "--override",
        action="append",
        default=[],
        help="Declared Tier 1 override contract key=val[:reason] (repeatable).",
    )


def _run_pixel_audit(args: argparse.Namespace) -> int | None:
    result = pixel_audit(
        args.image,
        min_calm=args.min_calm,
        max_accent=args.max_accent,
        min_grain=args.min_grain,
        overrides=args.override,
        preset=args.preset,
        max_hue_clusters=args.max_hue_clusters,
    )
    return emit(result)


def _add_pixel_diff(sub: Any) -> None:
    p_diff = sub.add_parser(
        "pixel-diff",
        help="Compute CIE76 Lab perceptual diff, changed_box_2d, parity gates, and optional heatmap PNG.",
    )
    p_diff.add_argument("before", help="Path to baseline/before image.")
    p_diff.add_argument("after", help="Path to candidate/after image.")
    p_diff.add_argument(
        "--de-threshold",
        type=float,
        default=2.3,
        help="CIE76 ΔE JND threshold counting a pixel as changed (default: 2.3).",
    )
    p_diff.add_argument(
        "--max-mean-de",
        type=float,
        help="Optional maximum allowed mean ΔE (e.g. 0.0 for strict visual parity).",
    )
    p_diff.add_argument(
        "--max-changed-pct",
        type=float,
        help="Optional maximum allowed percentage of pixels above ΔE threshold (0..100).",
    )
    p_diff.add_argument(
        "--expect-change",
        action="store_true",
        help="Fail if zero pixels changed (catches no-op look-dev edits).",
    )
    p_diff.add_argument(
        "--out-heatmap",
        help="Optional output path for a perceptual ΔE diff heatmap PNG.",
    )


def _run_pixel_diff(args: argparse.Namespace) -> int | None:
    result = pixel_diff(
        args.before,
        args.after,
        de_threshold=args.de_threshold,
        max_mean_de=args.max_mean_de,
        max_changed_pct=args.max_changed_pct,
        expect_change=args.expect_change,
        out_heatmap=args.out_heatmap,
    )
    return emit(result)


def _add_safe_zone(sub: Any) -> None:
    p_safe = sub.add_parser(
        "safe-zone",
        help="Verify exact aspect ratio and optionally render deterministic safe-zone overlay PNG.",
    )
    p_safe.add_argument("image", help="Path to rendered image.")
    p_safe.add_argument(
        "--ratio",
        default="3:4",
        help="Target aspect ratio W:H or float (default: 3:4).",
    )
    p_safe.add_argument(
        "--tolerance",
        type=float,
        default=0.03,
        help="Allowed fractional aspect ratio tolerance (default: 0.03 = 3%%).",
    )
    p_safe.add_argument(
        "--margin-pct",
        type=float,
        default=6.0,
        help="Safe inner margin percentage on all edges (default: 6.0).",
    )
    p_safe.add_argument(
        "--top-band-pct",
        type=float,
        default=0.0,
        help="Reserved top UI/masthead band height percentage (default: 0.0).",
    )
    p_safe.add_argument(
        "--bottom-band-pct",
        type=float,
        default=0.0,
        help="Reserved bottom UI/billing-block band height percentage (default: 0.0).",
    )
    p_safe.add_argument(
        "--out-overlay",
        help="Optional path to save deterministic safe-zone overlay PNG.",
    )


def _run_safe_zone(args: argparse.Namespace) -> int | None:
    result = safe_zone(
        args.image,
        ratio=args.ratio,
        tolerance=args.tolerance,
        margin_pct=args.margin_pct,
        top_band_pct=args.top_band_pct,
        bottom_band_pct=args.bottom_band_pct,
        out_overlay=args.out_overlay,
    )
    return emit(result)


def _add_crop_cell(sub: Any) -> None:
    p_crop = sub.add_parser(
        "crop-cell",
        help="Extract a single clean visual-truth cell or split all cells from a contact sheet.",
    )
    p_crop.add_argument("sheet", help="Path to MxN contact sheet image.")
    p_crop.add_argument("--rows", type=int, default=3, help="Grid rows (default: 3).")
    p_crop.add_argument("--cols", type=int, default=3, help="Grid columns (default: 3).")
    p_crop.add_argument("--cell", type=int, help="1-based cell index to extract (reading order).")
    p_crop.add_argument(
        "--split-all",
        action="store_true",
        help="Split all cells into cell_01.png .. cell_NN.png inside --out-dir.",
    )
    p_crop.add_argument("--out", help="Output PNG path when using --cell.")
    p_crop.add_argument("--out-dir", help="Output directory when using --split-all.")
    p_crop.add_argument(
        "--trim-margin",
        type=float,
        default=0.04,
        help="Fractional gutter trim on left/right/top of each cell (default: 0.04).",
    )
    p_crop.add_argument(
        "--trim-bottom",
        type=float,
        default=0.12,
        help="Fractional bottom trim to strip cell index numbers (default: 0.12).",
    )
    p_crop.add_argument(
        "--no-auto-trim",
        action="store_true",
        help="Disable automatic trimming of pure-white outer borders.",
    )
    p_crop.add_argument(
        "--grayscale",
        action="store_true",
        help="Convert cropped cell(s) to grayscale luminance skeletons.",
    )


def _run_crop_cell(args: argparse.Namespace) -> int | None:
    result = crop_cell(
        args.sheet,
        rows=args.rows,
        cols=args.cols,
        cell=args.cell,
        split_all=args.split_all,
        out_path=args.out,
        out_dir=args.out_dir,
        trim_margin=args.trim_margin,
        trim_bottom=args.trim_bottom,
        auto_trim=not args.no_auto_trim,
        grayscale=args.grayscale,
    )
    return emit(result, gate=False)


def _add_dom_audit(sub: Any) -> None:
    p_dom = sub.add_parser(
        "dom-audit",
        help="Audit HTML/SVG render in Playwright for console errors, overflow, rbush text overlaps, responsive widths, and a11y.",
    )
    p_dom.add_argument("html", help="Path to HTML file.")
    p_dom.add_argument("--viewport", default="1200x1600", help="Viewport WxH (default: 1200x1600).")
    p_dom.add_argument("--out-png", default=None, help="Optional screenshot PNG output path.")
    p_dom.add_argument(
        "--responsive",
        action="store_true",
        help="Sweep 3 standard widths (1440x900, 768x1024, 390x844) verifying 0 horizontal overflow & 0 text overlaps.",
    )
    p_dom.add_argument(
        "--a11y",
        action="store_true",
        help="Run automated DOM accessibility checks (img alt, control labels, tap target size, body font floor, reduced motion).",
    )


def _run_dom_audit(args: argparse.Namespace) -> int | None:
    m = re.match(r"^\s*(\d+)\s*[xX]\s*(\d+)\s*$", args.viewport)
    if not m:
        raise ValueError(f"Invalid viewport '{args.viewport}'; expected WxH like 1200x1600.")
    vw, vh = int(m.group(1)), int(m.group(2))
    result = dstack_tooling.run_dom_audit(
        args.html,
        out_png=args.out_png,
        viewport=(vw, vh),
        responsive=args.responsive,
        check_a11y=args.a11y,
    )
    return emit(result)


def _add_gate_render(sub: Any) -> None:
    p_gate = sub.add_parser(
        "gate-render",
        help="Run unified deterministic DOM/rbush (+ optional responsive/a11y) + safe-zone + pixel-audit + optional taste/jury gate on HTML.",
    )
    p_gate.add_argument("html", help="Path to HTML file.")
    p_gate.add_argument("--genome", required=True, help="Path to validated genome JSON.")
    p_gate.add_argument("--out-png", required=True, help="Screenshot PNG output path.")
    p_gate.add_argument("--manifold", default=None, help="Optional taste manifold JSON.")
    p_gate.add_argument("--viewport", default="1200x1600", help="Viewport WxH (default: 1200x1600).")
    p_gate.add_argument(
        "--backend", choices=["auto", "local", "gemini"], default="auto", help="Darkroom scoring backend."
    )
    p_gate.add_argument("--responsive", action="store_true", help="Enable 3-width responsive sweep (1440/768/390).")
    p_gate.add_argument("--a11y", action="store_true", help="Enable automated DOM accessibility gating.")


def _run_gate_render(args: argparse.Namespace) -> int | None:
    m = re.match(r"^\s*(\d+)\s*[xX]\s*(\d+)\s*$", args.viewport)
    if not m:
        raise ValueError(f"Invalid viewport '{args.viewport}'; expected WxH like 1200x1600.")
    vw, vh = int(m.group(1)), int(m.group(2))
    result = dstack_tooling.gate_render(
        args.html,
        args.out_png,
        args.genome,
        manifold_path=args.manifold,
        viewport=(vw, vh),
        backend=args.backend,
        responsive=args.responsive,
        check_a11y=args.a11y,
    )
    return emit(result)


def _add_md_ast(sub: Any) -> None:
    p_mast = sub.add_parser(
        "md-ast",
        help="Parse Markdown spec files via unified/remark AST into deterministic AST stats and baseline IR.",
    )
    p_mast.add_argument("files", nargs="+", help="Markdown file path(s) to parse.")
    p_mast.add_argument("--out", default=None, help="Optional JSON output path for full parsed AST bundle.")
    p_mast.add_argument("--ir-out", default=None, help="Optional JSON output path for deterministic baseline IR.")


def _run_md_ast(args: argparse.Namespace) -> int | None:
    result = dstack_tooling.extract_md_ast(
        args.files,
        out_path=args.out,
        ir_out_path=args.ir_out,
    )
    return emit(result)


def _add_precompute(sub: Any) -> None:
    p_pre = sub.add_parser(
        "precompute",
        help="Pre-compute offline ELK layout, OKLCH/APCA tokens, OpenType paths, and d3-contour/polylabel data.",
    )
    p_pre.add_argument("--genome", required=True, help="Path to validated genome JSON.")
    p_pre.add_argument("--ir", required=True, help="Path to architectural doc_ir.json.")
    p_pre.add_argument("--out-dir", required=True, help="Output directory for precomputed_libs.json.")
    p_pre.add_argument("--hero-asset", default=None, help="Optional keyed RGBA cutout/plate copied as hero_asset.")


def _run_precompute(args: argparse.Namespace) -> int | None:
    result = dstack_tooling.precompute_library_data(
        args.genome,
        args.ir,
        args.out_dir,
        hero_asset_path=args.hero_asset,
    )
    return emit(result)


COMMANDS: tuple[Command, ...] = (
    Command(("contrast",), _add_contrast, _run_contrast),
    Command(("pixel-audit",), _add_pixel_audit, _run_pixel_audit),
    Command(("pixel-diff",), _add_pixel_diff, _run_pixel_diff),
    Command(("safe-zone",), _add_safe_zone, _run_safe_zone),
    Command(("crop-cell",), _add_crop_cell, _run_crop_cell),
    Command(("dom-audit",), _add_dom_audit, _run_dom_audit),
    Command(("gate-render",), _add_gate_render, _run_gate_render),
    Command(("md-ast",), _add_md_ast, _run_md_ast),
    Command(("precompute",), _add_precompute, _run_precompute),
)
