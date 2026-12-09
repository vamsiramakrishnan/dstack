#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "pillow>=10",
# ]
# ///
"""Visual Essay Studio — Mode C Open-Web Photo -> Gemini Omni -> Nano Banana Creative Overlay Kit."""

from __future__ import annotations

import argparse
import json
import os
import sys

_SKILL_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SDK_PYTHON = os.path.join(_SKILL_ROOT, "sdk", "python")
if _SDK_PYTHON not in sys.path:
    sys.path.insert(0, _SDK_PYTHON)

from visual_essay_sdk import StudioError, overlays  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Visual Essay Studio — Mode C Photo Overlay Kit")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_ins = sub.add_parser("inspect", help="Measure open-web source image metrics & candidate safe negative zones")
    p_ins.add_argument("image", help="Path to source photograph")

    p_bat = sub.add_parser("batch-inspect", help="Inspect and rank multiple open-web candidate photographs")
    p_bat.add_argument("images", nargs="+", help="Paths to candidate photographs")
    p_bat.add_argument("--min-long-edge", type=int, default=1200, help="Minimum passing long edge in px")

    p_cmp = sub.add_parser("compile-prompt", help="Compile Omni photo_reading.json into a Nano Banana JSON prompt")
    p_cmp.add_argument("reading", help="Path to photo_reading.json")
    p_cmp.add_argument(
        "--archetype",
        choices=list(overlays.VALID_ARCHETYPES),
        default=None,
        help="Mode C archetype (including field-grid-distillation and archival-match-cut)",
    )
    p_cmp.add_argument("--aspect", default=None, help="Override aspect ratio (e.g. 3:4, 16:9, 1:1)")
    p_cmp.add_argument(
        "--live-dom-text",
        action="store_true",
        help="Strip all baked typography from Nano Banana prompt so interactive web DOM owns captions",
    )

    p_aud = sub.add_parser("audit-overlay", help="Quantitative pre-check of generated overlay vs source photo")
    p_aud.add_argument("source", help="Path to source photograph")
    p_aud.add_argument("overlay", help="Path to generated creative overlay")
    p_aud.add_argument(
        "--archetype",
        default="diptych-distillation",
        choices=list(overlays.VALID_ARCHETYPES),
        help="Mode C archetype (including field-grid-distillation and archival-match-cut)",
    )

    args = parser.parse_args(argv)
    try:
        if args.cmd == "inspect":
            res = overlays.inspect_photo(args.image)
            print(json.dumps(res, indent=2))
            return 0 if res.get("resolution_gate") != "fail" else 1
        if args.cmd == "batch-inspect":
            res = overlays.batch_inspect(args.images, min_long_edge=args.min_long_edge)
            print(json.dumps(res, indent=2))
            return 0 if res.get("ok", True) else 1
        if args.cmd == "compile-prompt":
            spec = overlays.compile_prompt(
                args.reading,
                archetype=args.archetype,
                aspect=args.aspect,
                live_dom_text=args.live_dom_text,
            )
            print(json.dumps(spec, indent=2))
            return 0
        if args.cmd == "audit-overlay":
            res = overlays.audit_overlay(args.source, args.overlay, archetype=args.archetype)
            print(json.dumps(res, indent=2))
            return 0 if res.get("pass") else 1
    except StudioError as exc:
        print(json.dumps(exc.to_dict(), indent=2))
        return 2
    return 2


if __name__ == "__main__":
    sys.exit(main())
