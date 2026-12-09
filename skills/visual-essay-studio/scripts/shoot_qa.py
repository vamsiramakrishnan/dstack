#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "pillow>=10",
#   "playwright>=1.45",
# ]
# ///
"""Visual Essay Studio — Automated Multi-Viewport Playwright QA & Contact-Sheet Runner."""

from __future__ import annotations

import argparse
import json
import os
import sys

_SKILL_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SDK_PYTHON = os.path.join(_SKILL_ROOT, "sdk", "python")
if _SDK_PYTHON not in sys.path:
    sys.path.insert(0, _SDK_PYTHON)

from visual_essay_sdk import StudioError, qa  # noqa: E402


def _parse_orbits(values: list[str] | None) -> list[tuple[float, float]] | None:
    if not values:
        return None
    out: list[tuple[float, float]] = []
    for raw in values:
        parts = [p.strip() for p in raw.split(",") if p.strip()]
        if len(parts) != 2:
            raise StudioError("invalid_input", f"Invalid --orbit '{raw}'; expected yaw,pitch (e.g. 32,16).")
        out.append((float(parts[0]), float(parts[1])))
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Automated multi-viewport Playwright QA, orbit-proof capture, and Before/After A/B sheet builder.",
        epilog=(
            "Examples:\n"
            "  python3 shoot_qa.py /path/to/essay.html qa_shots/ --scroll 0,0.35,0.7,1.0\n"
            "  python3 shoot_qa.py --ab before_shots/ after_shots/ ab_compare.jpg"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("target", nargs="?", help="HTML file or URL (or before_dir when --ab is set)")
    parser.add_argument("out_dir", nargs="?", help="Output directory (or after_dir when --ab is set)")
    parser.add_argument("ab_out", nargs="?", help="Output JPEG path when --ab is set")
    parser.add_argument("--ab", action="store_true", help="Build a Before/After A/B contact sheet: --ab <before_dir> <after_dir> <out.jpg>")
    parser.add_argument("--scroll", default="0,0.5", help="Comma-separated scroll fractions (default: 0,0.5)")
    parser.add_argument("--orbit", action="append", default=None, help="Orbit angle yaw,pitch (e.g. --orbit 32,16)")
    parser.add_argument("--no-gestures", action="store_true", help="Skip synthetic pointer gesture probe")
    parser.add_argument("--json", action="store_true", help="Emit full JSON report to stdout")
    parser.add_argument("--dry-run", action="store_true", help="Plan capture without launching Chromium or writing files")

    args = parser.parse_args(argv)
    try:
        if args.ab:
            if not (args.target and args.out_dir and args.ab_out):
                parser.error("--ab requires <before_dir> <after_dir> <out.jpg>")
            res = qa.build_ab_sheet(args.target, args.out_dir, args.ab_out, dry_run=args.dry_run)
            if args.json:
                print(json.dumps(res, indent=2))
            else:
                print(f"Wrote Before/After A/B sheet: {res['out_path']} ({res['pairs']} pairs)")
            return 0

        if not (args.target and args.out_dir):
            parser.error("Provide <file_or_url> <out_dir> (or --ab <before_dir> <after_dir> <out.jpg>)")

        stops = [float(x.strip()) for x in args.scroll.split(",") if x.strip()]
        orbits = _parse_orbits(args.orbit)
        report = qa.capture_and_audit(
            args.target,
            args.out_dir,
            scroll_stops=stops,
            orbit_angles=orbits,
            check_gestures=not args.no_gestures,
            dry_run=args.dry_run,
        )
        if args.json or args.dry_run:
            print(json.dumps(report, indent=2))
        else:
            s = report.get("summary", {})
            gp = report.get("gesture_probe") or {}
            ds = report.get("density_sparsity_summary") or {}
            slop_flags = s.get("slop_flags") or []
            print(
                f"QA DONE -> {args.out_dir} (ok={report['ok']})\n"
                f"  captures={s.get('captures', 0)} | console_err={s.get('console_errors', 0)} | "
                f"page_err={s.get('page_errors', 0)} | http>=400={s.get('failed_requests', 0)}\n"
                f"  max_overflow={s.get('max_overflow_px', 0)}px | text_overlaps={s.get('text_overlaps', 0)} | blank_frames={s.get('blank_frames', 0)}\n"
                f"  calm_sparsity={ds.get('avg_calm_ground_ratio')} | focal_contrast={ds.get('avg_focal_contrast_ratio')}x | "
                f"gesture_responsive={gp.get('gesture_responsive')} (delta={gp.get('gesture_luma_delta')})\n"
                f"  slop_flags={slop_flags or 'NONE (CLEAN)'}\n"
                f"  contact_sheet={s.get('contact_sheet')}\n  report={report.get('report_path')}"
            )
        return 0 if report.get("ok") else 1
    except StudioError as exc:
        print(json.dumps(exc.to_dict(), indent=2))
        return 2


if __name__ == "__main__":
    sys.exit(main())
