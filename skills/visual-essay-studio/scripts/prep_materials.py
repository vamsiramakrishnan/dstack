#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "pillow>=10",
# ]
# ///
"""Build seamless PBR albedo, Sobel normal, and roughness maps from craft swatches."""

from __future__ import annotations

import argparse
import json
import os
import sys

_SKILL_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SDK_PYTHON = os.path.join(_SKILL_ROOT, "sdk", "python")
if _SDK_PYTHON not in sys.path:
    sys.path.insert(0, _SDK_PYTHON)

from visual_essay_sdk import StudioError, materials  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build seamless PBR albedo + Sobel tangent-space normal + matte roughness maps."
    )
    parser.add_argument("swatches", nargs="+", help="Input swatch image path(s)")
    parser.add_argument("--out", required=True, help="Output directory for PBR texture maps")
    parser.add_argument("--name", default=None, help="Override base material name (single swatch)")
    parser.add_argument("--size", type=int, default=512, help="Square tile size in pixels (default: 512)")
    parser.add_argument("--strength", type=float, default=2.6, help="Sobel normal map strength (default: 2.6)")
    parser.add_argument("--rough-min", type=float, default=0.84, help="Minimum matte roughness (default: 0.84)")
    parser.add_argument("--rough-max", type=float, default=0.98, help="Maximum matte roughness (default: 0.98)")
    parser.add_argument("--format", default="webp", choices=["webp", "png", "jpg"], help="Output format")
    parser.add_argument("--dry-run", action="store_true", help="Plan outputs without writing files")

    args = parser.parse_args(argv)
    try:
        kwargs = {
            "size": args.size,
            "normal_strength": args.strength,
            "roughness_range": (args.rough_min, args.rough_max),
            "fmt": args.format,
            "dry_run": args.dry_run,
        }
        if args.name and len(args.swatches) == 1:
            kwargs["name"] = args.name
        res = materials.batch_build_pbr(args.swatches, args.out, **kwargs)
        print(json.dumps(res, indent=2))
        return 0 if res.get("ok", True) else 1
    except StudioError as exc:
        print(json.dumps(exc.to_dict(), indent=2))
        return 2


if __name__ == "__main__":
    sys.exit(main())
