#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "pillow>=10",
#   "playwright>=1.45",
# ]
# ///
"""Isolated multi-viewport & 3D orbit-proof Playwright QA capture wrapper."""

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
        description="Run multi-viewport Playwright QA capture, orbit-proof checks, and contact sheet generation."
    )
    parser.add_argument("target", help="HTML file path or URL")
    parser.add_argument("out_dir", help="Output directory for screenshots, contact_sheet.jpg, and qa_report.json")
    parser.add_argument("--scroll", default="0,0.5", help="Comma-separated scroll/progress fractions (default: 0,0.5)")
    parser.add_argument("--orbit", action="append", default=None, help="Mode A orbit angle yaw,pitch (e.g. --orbit 32,16)")
    parser.add_argument("--no-gestures", action="store_true", help="Skip synthetic pointer gesture probe")
    parser.add_argument("--seek-check", type=float, default=None, help="Also run M50 seek_gate at timestamp (sec)")
    parser.add_argument("--dry-run", action="store_true", help="Validate args and plan capture without launching Chromium")

    args = parser.parse_args(argv)
    try:
        stops = [float(x.strip()) for x in args.scroll.split(",") if x.strip()]
        orbits = _parse_orbits(args.orbit)
        res = qa.capture_and_audit(
            args.target,
            args.out_dir,
            scroll_stops=stops,
            orbit_angles=orbits,
            check_gestures=not args.no_gestures,
            dry_run=args.dry_run,
        )
        if args.seek_check is not None and not args.dry_run:
            sg = qa.seek_gate(args.target, time_sec=args.seek_check, out_dir=args.out_dir)
            res["seek_gate"] = sg
            res["ok"] = bool(res.get("ok") and sg.get("ok"))
        print(json.dumps(res, indent=2))
        return 0 if res.get("ok", True) else 1
    except StudioError as exc:
        print(json.dumps(exc.to_dict(), indent=2))
        return 2


if __name__ == "__main__":
    sys.exit(main())
