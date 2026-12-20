"""Argument parsing and dispatch for ``dstack_cli.py`` (v9.0.0 computational studio primitive surface).

Five focused command groups:
- ``darkroom``: Nano Banana 3 photography, optical finishing, perception, layer decomposition, and SVG layers.
- ``stage``: Gemini Omni 1.2 Flash video, Three.js 0.187.0 bundler, PortalGL, 3D cinema, spatial solver, DAG runner & Director's Workbench.
- ``checks``: Deterministic color contrast, pixel telemetry, CIE76 diff heatmaps, safe zones, font/DOM/video/edit audits.
- ``review``: Blind contact-sheet arenas, 1:1 lossless review sheets, finding ledgers, offline media rooms & sound-on editing study.
- ``aesthetics``: LanceDB multimodal style universe, executable code-craft routes, Elo feedback, transfer proofs & 2D Taste-Space Atlas.
"""

from __future__ import annotations

import argparse
import json
import sys

from . import aesthetics, checks, darkroom, review, stage
from ._registry import Command

GROUPS = (darkroom, stage, checks, review, aesthetics)

EXIT_CODES = """exit codes:
  0  pass, or the operation succeeded
  1  a check failed (contrast, pixel-audit, pixel-diff, dom-audit, font-audit, video-qa, edit-audit, lint-critique, diversity-check, finish-audit, review-ledger)
  2  usage, I/O or validation error"""


def iter_commands() -> list[Command]:
    return [command for group in GROUPS for command in group.COMMANDS]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dstack_cli.py",
        description="Lean deterministic primitives for Nano Banana 3, Gemini Omni 1.2 Flash, Three.js 0.187.0, AestheticsDB, and visual QA.",
        epilog=EXIT_CODES,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="<command>")
    for command in iter_commands():
        command.add(sub)
        for name in command.names:
            sub.choices[name].set_defaults(handler=command.run)
    return parser


def _fail(message: str) -> int:
    print(json.dumps({"ok": False, "error": message}), file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        code = args.handler(args)
    except (ValueError, KeyError, OSError, RuntimeError) as exc:
        return _fail(str(exc))
    if code is None:
        return _fail(f"Unknown command: {args.command}")
    return code
