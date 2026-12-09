#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "pillow>=10",
#   "playwright>=1.45",
# ]
# ///
"""Render deterministic frames via window.renderAt(t) and encode an H.264/AAC MP4 master."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile

_SKILL_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SDK_PYTHON = os.path.join(_SKILL_ROOT, "sdk", "python")
if _SDK_PYTHON not in sys.path:
    sys.path.insert(0, _SDK_PYTHON)

from visual_essay_sdk import StudioError, cinema  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Render deterministic frames from an HTML essay via window.renderAt(t) and encode MP4."
    )
    parser.add_argument("html_path", help="Path to essay HTML")
    parser.add_argument("out_mp4", help="Output MP4 file path")
    parser.add_argument("--size", default="landscape", choices=sorted(cinema.SIZE_PRESETS.keys()))
    parser.add_argument("--fps", type=int, default=24)
    parser.add_argument("--sec", type=float, default=12.0, help="Total duration in seconds")
    parser.add_argument("--wav", default=None, help="Optional 48kHz stereo soundtrack WAV")
    parser.add_argument("--frame-dir", default=None, help="Directory for JPEG frames (default: temp dir)")
    parser.add_argument("--preview", action="store_true", help="Render 5 preview frames only (no MP4 encode)")
    parser.add_argument("--dry-run", action="store_true", help="Validate inputs and print render/encode plan")

    args = parser.parse_args(argv)
    tmp_dir: str | None = None
    frame_dir = args.frame_dir
    if not frame_dir:
        if args.dry_run:
            frame_dir = os.path.join(tempfile.gettempdir(), "render_mp4_dryrun")
        else:
            tmp_dir = tempfile.mkdtemp(prefix="essay_render_mp4_")
            frame_dir = tmp_dir

    try:
        render_res = cinema.render_frames(
            args.html_path,
            frame_dir,
            size=args.size,
            fps=args.fps,
            sec=args.sec,
            preview_only=args.preview,
            dry_run=args.dry_run,
        )
        if args.preview:
            print(json.dumps(render_res, indent=2))
            return 0 if render_res.get("ok", True) else 1

        encode_res = cinema.encode_mp4(
            frame_dir,
            args.out_mp4,
            wav_path=args.wav,
            fps=args.fps,
            total_dur=args.sec,
            dry_run=args.dry_run,
        )
        payload = {"ok": bool(encode_res.get("ok", True)), "render": render_res, "encode": encode_res}
        print(json.dumps(payload, indent=2))
        return 0 if payload["ok"] else 1
    except StudioError as exc:
        print(json.dumps(exc.to_dict(), indent=2))
        return 2
    finally:
        if tmp_dir:
            shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
