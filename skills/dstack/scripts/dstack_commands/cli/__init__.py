"""Argument parsing and dispatch for ``dstack_cli.py``.

Each group module declares its subcommands as ``Command`` entries: a parser builder and a
handler. ``build_parser`` registers them in group order, which is also the order ``--help``
lists them in. Add a command by adding a ``Command`` to the group it belongs to.
"""

from __future__ import annotations

import argparse
import json
import sys

from . import checks, darkroom, direction, review, stage
from ._registry import Command

GROUPS = (direction, review, checks, darkroom, stage)

EXIT_CODES = """exit codes:
  0  pass, or the operation succeeded
  1  a check failed (lint, blinding, contrast, pixel, diff, safe-zone, diversity, taste, jury, A/B revert,
     review state)
  2  usage, I/O or validation error"""


def iter_commands() -> list[Command]:
    return [command for group in GROUPS for command in group.COMMANDS]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dstack_cli.py",
        description="Art-direct a brief, compare proofs, apply scoped revisions and verify the rendered result.",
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
    except (FileNotFoundError, ValueError, json.JSONDecodeError, OSError) as exc:
        return _fail(str(exc))
    if code is None:  # a nested subcommand the handler does not know
        return _fail(f"Unknown command: {args.command}")
    return code
