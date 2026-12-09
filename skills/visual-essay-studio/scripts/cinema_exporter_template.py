#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "pillow>=10",
#   "playwright>=1.45",
# ]
# ///
"""Visual Essay Studio — Multi-Format Broadcast Director's Cut Exporter (thin wrapper over visual_essay_sdk.cinema)."""

from __future__ import annotations

import argparse
import json
import os
import sys

_SKILL_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SDK_PYTHON = os.path.join(_SKILL_ROOT, "sdk", "python")
if _SDK_PYTHON not in sys.path:
    sys.path.insert(0, _SDK_PYTHON)

from visual_essay_sdk import StudioError, cinema  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Render frames via window.renderAt(t) / window.__ESSAY__ and encode H.264/AAC MP4.",
        epilog=(
            "Examples:\n"
            "  python3 cinema_exporter_template.py --html essay.html --preview --size reel\n"
            "  python3 cinema_exporter_template.py --html essay.html --out out.mp4 --wav soundtrack.wav --encode"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--html", default="index.html", help="Path to essay HTML (default: index.html)")
    parser.add_argument("--wav", default=None, help="Optional 48kHz stereo WAV soundtrack path")
    parser.add_argument("--out", default="output_directors_cut.mp4", help="Output MP4 path")
    parser.add_argument("--frame-dir", default="/tmp/essay_video_frames", help="Frame directory")
    parser.add_argument("--preview-dir", default="/tmp/essay_cut_previews", help="Preview frame directory")
    parser.add_argument("--size", default="landscape", choices=sorted(cinema.SIZE_PRESETS.keys()))
    parser.add_argument("--fps", type=int, default=24)
    parser.add_argument("--sec", type=float, default=50.0)
    parser.add_argument("--preview", action="store_true", help="Render preview frames only")
    parser.add_argument("--encode", action="store_true", help="Encode rendered frames to MP4")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    parser.add_argument("--dry-run", action="store_true", help="Validate inputs without rendering or encoding")
    # Preserve optional legacy positional args [start_f end_f] without breaking --help
    parser.add_argument("legacy_range", nargs="*", help=argparse.SUPPRESS)

    args = parser.parse_args(argv)
    try:
        if args.preview:
            res = cinema.render_frames(
                args.html,
                args.preview_dir,
                size=args.size,
                fps=args.fps,
                sec=args.sec,
                preview_only=True,
                dry_run=args.dry_run,
            )
            print(json.dumps(res, indent=2))
            return 0 if res.get("ok", True) else 1

        render_res = cinema.render_frames(
            args.html,
            args.frame_dir,
            size=args.size,
            fps=args.fps,
            sec=args.sec,
            preview_only=False,
            dry_run=args.dry_run,
        )
        out: dict = {"ok": bool(render_res.get("ok", True)), "render": render_res}
        if args.encode or args.out != "output_directors_cut.mp4":
            encode_res = cinema.encode_mp4(
                args.frame_dir,
                args.out,
                wav_path=args.wav,
                fps=args.fps,
                total_dur=args.sec,
                dry_run=args.dry_run,
            )
            out["encode"] = encode_res
            out["ok"] = bool(out["ok"] and encode_res.get("ok", True))
        print(json.dumps(out, indent=2))
        return 0 if out["ok"] else 1
    except StudioError as exc:
        print(json.dumps(exc.to_dict(), indent=2))
        return 2


if __name__ == "__main__":
    sys.exit(main())
