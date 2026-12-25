"""Argument parsing and dispatch for ``dstack_cli.py``.

Each group module lists its subcommands as ``Command`` entries. ``build_parser`` registers them in order, and
``describe`` hands the same facts to ``--help``, ``doctor`` and ``scripts/sync_docs.py``, so a command is
described in one place.
"""

from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import sys
import traceback
from pathlib import Path
from typing import Any, NoReturn

from .. import __version__
from ..common import results_only
from ..requirements import NEEDS, explain
from . import aesthetics, checks, darkroom, review, stage
from ._registry import Command

PROG = "dstack_cli.py"
GROUPS = (darkroom, stage, checks, review, aesthetics)
_EXAMPLES = Path(__file__).resolve().parents[3] / "examples"


class UsageError(Exception):
    def __init__(self, message: str, parser: argparse.ArgumentParser) -> None:
        super().__init__(message)
        self.parser = parser


class _Parser(argparse.ArgumentParser):
    """Raise usage errors, so ``main`` can report them as JSON like every other failure."""

    def error(self, message: str) -> NoReturn:
        raise UsageError(message, self)


class _TopParser(_Parser):
    """List the commands by group. argparse would print one flat list of them, twice."""

    def format_help(self) -> str:
        groups = describe()
        width = max(len(command["name"]) for group in groups for command in group["commands"])
        lines = [
            f"usage: {PROG} <command> [options]",
            "",
            f"dstack {__version__}. Make, check and compare visual work. Every command prints JSON.",
            f"'{PROG} <command> --help' lists the options and an example that runs.",
            "",
        ]
        for group in groups:
            lines.append(f"{group['name']}: {group['summary']}")
            for command in group["commands"]:
                needs = f" [{', '.join(command['needs'])}]" if command["needs"] else ""
                lines.append(f"  {command['name']:<{width}}  {command['summary']}{needs}")
            lines.append("")
        lines += [
            "[ ] marks an optional tool that the command needs. 'doctor' says which ones are installed.",
            "exit codes: 0 done or passed, 1 a check failed, 2 bad input or a missing tool",
        ]
        return "\n".join(lines) + "\n"


class _Subcommands:
    """Record each summary as its parser is added, and show it with the example in ``<command> --help``."""

    def __init__(self, action: Any) -> None:
        self._action = action
        self.command: Command | None = None
        self.summaries: dict[str, str] = {}

    def add_parser(self, name: str, *, help: str, **kwargs: Any) -> argparse.ArgumentParser:
        self.summaries[name] = help
        notes = [f"example:\n  {_example(self.command)}"] if self.command else []
        for key in self.command.needs if self.command else ():
            notes.append(f"needs {NEEDS[key].what}:\n  {NEEDS[key].install}")
        if self.command and self.command.stand_in:
            notes.append("draws a stand-in. For a real one, set GEMINI_API_KEY and add --backend gemini.")
        kwargs.setdefault("description", f"{help}.")
        kwargs.setdefault("epilog", "\n\n".join(notes))
        kwargs.setdefault("formatter_class", argparse.RawDescriptionHelpFormatter)
        return self._action.add_parser(name, help=help, **kwargs)


def _example(command: Command) -> str:
    """The example with the full path of its input files, so that it runs from any folder."""
    return f"{PROG} {re.sub(r'(?<![^ ])examples/', f'{_EXAMPLES}/', command.example)}"


def iter_commands() -> list[Command]:
    return [command for group in GROUPS for command in group.COMMANDS]


def _build() -> tuple[argparse.ArgumentParser, dict[str, str]]:
    parser = _TopParser(prog=PROG)
    parser.add_argument("--version", action="version", version=f"dstack {__version__}")
    action = parser.add_subparsers(dest="command", required=True, metavar="<command>", parser_class=_Parser)
    sub = _Subcommands(action)
    for command in iter_commands():
        sub.command = command
        command.add(sub)
        for name in command.names:
            action.choices[name].set_defaults(handler=command.run)
    return parser, sub.summaries


def build_parser() -> argparse.ArgumentParser:
    return _build()[0]


def _offers_gemini(parser: argparse.ArgumentParser) -> bool:
    nested = [a.choices.values() for a in parser._actions if isinstance(a, argparse._SubParsersAction)]
    return any("gemini" in (a.choices or ()) for a in parser._actions) or any(
        _offers_gemini(child) for children in nested for child in children
    )


def describe() -> list[dict[str, Any]]:
    """Every group with its commands: name, summary, example and the optional tools the example needs.

    ``gemini`` says how a command uses Gemini: ``needed``, ``stand-in`` when it only draws a stand-in without it,
    ``optional`` when it has its own way to do the work, or None.
    """
    parser, summaries = _build()
    parsers = next(a.choices for a in parser._actions if isinstance(a, argparse._SubParsersAction))

    def gemini(name: str, command: Command) -> str | None:
        if "gemini" in command.needs:
            return "needed"
        return "stand-in" if command.stand_in else "optional" if _offers_gemini(parsers[name]) else None

    return [
        {
            "name": group.__name__.rsplit(".", 1)[-1],
            "summary": group.SUMMARY,
            "commands": [
                {
                    "name": name,
                    "summary": summaries[name],
                    "example": command.example,
                    "needs": list(command.needs),
                    "gemini": gemini(name, command),
                }
                for command in group.COMMANDS
                for name in command.names
            ],
        }
        for group in GROUPS
    ]


def _suggest(name: str) -> str:
    names = [name for command in iter_commands() for name in command.names]
    close = [other for other in names if name in other.split("-")]
    close += [other for other in difflib.get_close_matches(name, names, n=3, cutoff=0.6) if other not in close]
    hint = f"Did you mean {' or '.join(close[:3])}?" if close else f"'{PROG} --help' lists all {len(names)}."
    return f"There is no command {name!r}. {hint}"


def _fail(message: str, **details: str) -> int:
    print(json.dumps({"ok": False, "error": message, **details}, ensure_ascii=False), file=sys.stderr)
    return 2


def _usage_failure(exc: UsageError, parser: argparse.ArgumentParser, argv: list[str]) -> int:
    unknown = re.match(r"argument <command>: invalid choice: '(.*?)' \(choose from", str(exc), re.S)
    if unknown:
        return _fail(_suggest(unknown.group(1)))
    # argparse reports an unknown option from the top parser, whose usage would not help.
    source = _subparser(parser, argv) if exc.parser is parser else exc.parser
    usage = " ".join(source.format_usage().removeprefix("usage: ").split())
    example = re.search(r"example:\n  (.+)", source.epilog or "")
    return _fail(str(exc), usage=usage, **({"example": example[1]} if example else {}))


def _subparser(parser: argparse.ArgumentParser, argv: list[str]) -> argparse.ArgumentParser:
    """The parser of the innermost subcommand named in ``argv``."""
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            name = next((word for word in argv if word in action.choices), None)
            if name:
                return _subparser(action.choices[name], argv[argv.index(name) + 1 :])
    return parser


def _start_folder_is_gone() -> bool:
    try:
        os.getcwd()
    except FileNotFoundError:
        return True
    return False


def _sandbox_note(message: str) -> dict[str, str]:
    """Antigravity runs commands in a sandbox whose refusals look like a broken network or disk. Say what they are."""
    if not os.environ.get("ANTIGRAVITY_AGENT"):
        return {}
    if re.search(r"name resolution|nodename nor servname|getaddrinfo|Name or service not known", message):
        rule = "read_url(generativelanguage.googleapis.com)"
        return {
            "note": f"Antigravity's sandbox has no network. Ask to run this outside it, or have the user allow {rule}."
        }
    if "Read-only file system" in message:
        rule = f"write_file({os.getcwd()})"
        return {
            "note": f"Antigravity's sandbox may not write here. Ask to run this outside it, or have the user allow {rule}."
        }
    return {}


def _failure(exc: Exception) -> int:
    """Report any failure as exit 2. Exit 1 means that a check ran and failed, so a crash must never use it."""
    missing = explain(exc)
    if missing:
        return _fail(missing.pop("error"), **missing)
    if isinstance(exc, FileNotFoundError) and _start_folder_is_gone():
        return _fail("The folder that you started this in no longer exists. Change to another folder and try again.")
    if isinstance(exc, KeyError) and exc.args and re.fullmatch(r"[\w.-]+", str(exc.args[0])):
        return _fail(f"The input has no field {str(exc.args[0])!r}.")
    if isinstance(exc, KeyError) and exc.args:
        return _fail(str(exc.args[0]))
    if isinstance(exc, (ValueError, OSError, RuntimeError)):
        return _fail(str(exc), **_sandbox_note(str(exc)))
    frame = traceback.extract_tb(exc.__traceback__)[-1]
    return _fail(
        f"{type(exc).__name__}: {exc}",
        where=f"{Path(frame.filename).name}:{frame.lineno}",
        note="This may be a bug in dstack. Set DSTACK_DEBUG=1 to see the whole traceback.",
    )


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    parser = build_parser()
    if not argv:
        print(parser.format_help(), end="")
        return 2
    try:
        args = parser.parse_args(argv)
        with results_only():
            code = args.handler(args)
    except UsageError as exc:
        return _usage_failure(exc, parser, argv)
    except Exception as exc:
        if os.environ.get("DSTACK_DEBUG"):
            raise
        return _failure(exc)
    if code is None:
        return _fail(f"{args.command} ended without a result.")
    return code
