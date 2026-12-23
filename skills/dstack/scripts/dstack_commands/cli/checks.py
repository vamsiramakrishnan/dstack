"""The ``checks`` commands."""

from __future__ import annotations

import argparse
import re
from typing import Any

import dstack_tooling

from ..audit import AUDIT_PRESETS, contrast_check, pixel_audit
from ..common import emit
from ..compare import pixel_diff
from ..edit_study import edit_audit
from ..fonts import inspect_font_file, inspect_html_fonts, suggest_open_fonts
from ..framing import crop_cell, safe_zone
from ..requirements import report
from ..temporal import video_qa
from ._registry import Command

SUMMARY = "Measure the result"


def _add_contrast(sub: Any) -> None:
    p_contrast = sub.add_parser(
        "contrast",
        help="Check the contrast of two colors and suggest one that passes",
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
        help="Measure the brightness, palette, empty space and accent of an image",
    )
    p_audit.add_argument("image", help="Path to PNG/JPG/WebP image to audit.")
    p_audit.add_argument(
        "--preset",
        choices=sorted(AUDIT_PRESETS.keys()),
        default="minimal",
        help="Domain Tier 1 preset: minimal (default), editorial, swiss-grid, product-ui, dense-instrument, chromatic-poster, expressive-narrative, or atelier-world.",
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
        help="Show what changed between two images, and by how much",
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
        help="Check the shape of an image and draw its safe margins",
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
        help="Cut one cell, or all of them, out of a contact sheet",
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
        help="Open a page at three widths and report what breaks",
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
    p_dom.add_argument(
        "--craft",
        action="store_true",
        help="Run deterministic Design Sensibilities checks (Bringhurst measure/leading/tabular-nums, Kowalski motion hygiene, Refactoring UI border depth, Norman/Linear focus & semantics, Albers/WCAG computed contrast).",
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
        check_craft=args.craft,
    )
    return emit(result)


def _add_video_qa(sub: Any) -> None:
    p_vqa = sub.add_parser(
        "video-qa",
        help="Check the color tags, pacing, flashes and sound sync of a video",
    )
    p_vqa.add_argument("video", help="Path to exported MP4/video file.")
    p_vqa.add_argument(
        "--tail",
        type=float,
        default=1.2,
        help="Final logo/hold seconds excluded from tempo weak-window scan (default: 1.2).",
    )
    p_vqa.add_argument(
        "--window",
        type=float,
        default=1.4,
        help="Review window length in seconds for quietest/strongest comparisons (default: 1.4).",
    )
    p_vqa.add_argument(
        "--threshold",
        type=int,
        default=16,
        help="Per-channel 8-bit RGB delta threshold to ignore film grain (default: 16).",
    )
    p_vqa.add_argument(
        "--cues",
        default=None,
        help="Optional contact.json, edit.json, or .srt path to verify decoded audio transient alignment.",
    )
    p_vqa.add_argument(
        "--plan",
        default=None,
        help="Optional edit.json or .srt path to include reading-rate and carry-coverage summary.",
    )
    p_vqa.add_argument("--fps", type=float, default=None, help="Optional frame rate override for frame-indexed cues.")
    p_vqa.add_argument(
        "--require-bt709",
        action="store_true",
        help="Fail exit code if container or coded H.264 VUI is not tagged Rec.709.",
    )
    p_vqa.add_argument(
        "--color-only",
        action="store_true",
        help="Fast pre-render check verifying only container vs first coded H.264 VUI color tags.",
    )


def _run_video_qa(args: argparse.Namespace) -> int | None:
    result = video_qa(
        args.video,
        tail=args.tail,
        window=args.window,
        threshold=args.threshold,
        cues_path=args.cues,
        plan_path=args.plan,
        fps=args.fps,
        require_bt709=args.require_bt709,
        color_only=args.color_only,
    )
    return emit(result)


def _add_edit_audit(sub: Any) -> None:
    p = sub.add_parser(
        "edit-audit",
        help="Check a script or a cut for rushed pauses and weak cuts",
    )
    p.add_argument("target", help="Path to .srt subtitle script, edit.json beat map, or video clip (.mp4/.webm/.mov).")
    p.add_argument(
        "--playbook",
        default=None,
        help="Optional dstack.edit-study/v1 playbook JSON (defaults to built-in pacing-and-story canon).",
    )
    p.add_argument(
        "--fps", type=float, default=60.0, help="Frame rate for frame-indexed edit.json plans (default: 60)."
    )
    p.add_argument(
        "--strict",
        action="store_true",
        help="Exit 1 on editorial warnings (zero-pause turns, flat cadence, missing cut pulls) in addition to errors.",
    )


def _run_edit_audit(args: argparse.Namespace) -> int | None:
    result = edit_audit(
        args.target,
        playbook_path=args.playbook,
        fps=args.fps,
        strict=args.strict,
    )
    return emit(result)


def _add_font_audit(sub: Any) -> None:
    p = sub.add_parser(
        "font-audit",
        help="Check that a page loads its fonts, or that a font covers a text",
    )
    p.add_argument(
        "target", nargs="?", default=None, help="Path to font file (.ttf/.otf/.ttc) or live .html/.svg file."
    )
    p.add_argument("--text", default="", help="Exact text string whose codepoints must be covered by the font.")
    p.add_argument("--text-file", default=None, help="Optional UTF-8 file containing text to check coverage against.")
    p.add_argument("--lang", default=None, help="Optional language tag (e.g. en, zh, ja, ko, ar, ru, fr, es).")
    p.add_argument("--face-index", type=int, default=0, help="Face index for .ttc font collections (default: 0).")
    p.add_argument(
        "--license", dest="license_path", default=None, help="Optional accompanying font LICENSE file to SHA-256 hash."
    )
    p.add_argument(
        "--suggest-lang",
        default=None,
        help="Return curated OFL/open typeface pairings for a language without auditing a file.",
    )


def _run_font_audit(args: argparse.Namespace) -> int | None:
    if args.suggest_lang:
        return emit(suggest_open_fonts(args.suggest_lang), gate=False)
    if not args.target:
        raise ValueError("Provide a font/HTML file path or --suggest-lang <code>")
    from pathlib import Path

    target_p = Path(args.target)
    if target_p.suffix.lower() in (".html", ".htm", ".svg"):
        return emit(inspect_html_fonts(target_p))
    check_text = args.text
    if args.text_file:
        check_text += Path(args.text_file).read_text(encoding="utf-8")
    return emit(
        inspect_font_file(
            target_p,
            text=check_text,
            lang=args.lang,
            face_index=args.face_index,
            license_path=args.license_path,
        )
    )


def _add_doctor(sub: Any) -> None:
    sub.add_parser("doctor", help="Say which optional tools are installed and what each one unlocks")


def _run_doctor(args: argparse.Namespace) -> int | None:
    from . import describe

    return emit(report([command for group in describe() for command in group["commands"]]), gate=False)


COMMANDS: tuple[Command, ...] = (
    Command(("contrast",), _add_contrast, _run_contrast, 'contrast "#0E44B8" "#F4F0E8"'),
    Command(("pixel-audit",), _add_pixel_audit, _run_pixel_audit, "pixel-audit poster.png --preset editorial"),
    Command(
        ("pixel-diff",), _add_pixel_diff, _run_pixel_diff, "pixel-diff before.png after.png --out-heatmap changes.png"
    ),
    Command(
        ("safe-zone",), _add_safe_zone, _run_safe_zone, "safe-zone poster.png --ratio 3:4 --out-overlay margins.png"
    ),
    Command(("crop-cell",), _add_crop_cell, _run_crop_cell, "crop-cell contact-sheet.png --cell 5 --out pick.png"),
    Command(
        ("dom-audit",), _add_dom_audit, _run_dom_audit, "dom-audit page.html --responsive --a11y --craft", ("browser",)
    ),
    Command(("video-qa",), _add_video_qa, _run_video_qa, "video-qa cut.mp4", ("ffmpeg",)),
    Command(("edit-audit",), _add_edit_audit, _run_edit_audit, "edit-audit script.srt"),
    Command(("font-audit",), _add_font_audit, _run_font_audit, "font-audit page.html", ("browser",)),
    Command(("doctor",), _add_doctor, _run_doctor, "doctor"),
)
