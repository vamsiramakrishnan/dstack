#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "pillow>=10",
# ]
# ///
"""Visual Essay Studio — Backward-compatible CLI wrapper around visual_essay_sdk."""

from __future__ import annotations

import argparse
import json
import os
import sys

_SKILL_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SDK_PYTHON = os.path.join(_SKILL_ROOT, "sdk", "python")
if _SDK_PYTHON not in sys.path:
    sys.path.insert(0, _SDK_PYTHON)

from visual_essay_sdk import StudioError, cinema, contracts  # noqa: E402


def _emit(payload: dict) -> int:
    print(json.dumps(payload, indent=2))
    return 0 if payload.get("ok", True) else 1


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="essay_cli.py",
        description="Visual Essay Studio — Deterministic Lifecycle Toolkit (thin wrapper over visual_essay_sdk).",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("doctor", help="Probe local toolchain (Node, Python, Playwright, FFmpeg, Pillow, CPUs/RAM/GPU)")
    sub.add_parser("kits", help="List all 4 bundled composable HTML exemplar kits")
    sub.add_parser("tactics", help="List atomic tactics from assets/tactics/index.json")

    p_sc = sub.add_parser("scaffold", help="Bootstrap a Visual Essay Studio workspace")
    p_sc.add_argument("out_dir", help="Target directory")
    p_sc.add_argument("--kit", default=None, choices=sorted(contracts.EXEMPLAR_KITS.keys()))
    p_sc.add_argument("--layout", default="split-stage", choices=sorted(contracts.LAYOUT_CSS.keys()))
    p_sc.add_argument("--stack", default="gsap,lenis,three,d3", help="Comma-separated stack")
    p_sc.add_argument("--palette", default="swiss-paper", choices=sorted(contracts.PALETTES.keys()))
    p_sc.add_argument("--title", default="Untitled Visual Essay")
    p_sc.add_argument("--mode", default="A", choices=["A", "B", "C"])
    p_sc.add_argument("--dry-run", action="store_true")

    p_rb = sub.add_parser("render-board", help="Compile studio-dag.json into a Markdown Production Board")
    p_rb.add_argument("dag_json", help="Path to studio-dag.json")
    p_rb.add_argument("out_md", help="Output markdown path")
    p_rb.add_argument("--title", default="Visual Essay Production Board")
    p_rb.add_argument("--dry-run", action="store_true")

    p_vc = sub.add_parser("verify-contract", help="Static architectural & Silent-Failure Pitfalls verifier")
    p_vc.add_argument("target", help="Directory or HTML/JS file")
    p_vc.add_argument("--mode", default="auto", choices=["auto", "A", "B", "C"])

    p_edl = sub.add_parser("validate-edl", help="Validate Director's Cut Edit Decision List JSON")
    p_edl.add_argument("edl_json", help="Path to edl.json")

    p_mg = sub.add_parser("motion-gate", help="Anti-PPT Motion Gate (freezedetect + frame deltas + loop check)")
    p_mg.add_argument("target", help="MP4 video or frames directory")
    p_mg.add_argument("--sample-fps", type=float, default=2.0)
    p_mg.add_argument("--loop", action="store_true")

    p_ag = sub.add_parser("audio-gate", help="Verify audio presence, post-AAC true peak, LUFS, and A/V sync")
    p_ag.add_argument("target", help="Audio or MP4 media file")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        if args.cmd == "doctor":
            return _emit(contracts.doctor())
        if args.cmd == "kits":
            return _emit(contracts.list_kits())
        if args.cmd == "tactics":
            return _emit(contracts.list_tactics())
        if args.cmd == "scaffold":
            return _emit(
                contracts.scaffold_project(
                    args.out_dir,
                    mode=args.mode,
                    layout=args.layout,
                    stack_csv=args.stack,
                    palette=args.palette,
                    title=args.title,
                    kit=args.kit,
                    dry_run=args.dry_run,
                )
            )
        if args.cmd == "render-board":
            return _emit(
                contracts.render_board(
                    args.dag_json,
                    args.out_md,
                    title=args.title,
                    dry_run=args.dry_run,
                )
            )
        if args.cmd == "verify-contract":
            return _emit(contracts.verify_project(args.target, mode=args.mode))
        if args.cmd == "validate-edl":
            return _emit(contracts.validate_edl(args.edl_json))
        if args.cmd == "motion-gate":
            return _emit(cinema.motion_gate(args.target, sample_fps=args.sample_fps, check_loop=args.loop))
        if args.cmd == "audio-gate":
            return _emit(cinema.audio_gate(args.target))
    except StudioError as exc:
        print(json.dumps(exc.to_dict(), indent=2))
        return 2
    return 2


if __name__ == "__main__":
    sys.exit(main())
