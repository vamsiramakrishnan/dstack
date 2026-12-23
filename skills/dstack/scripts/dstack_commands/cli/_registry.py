"""A subcommand: its names, its arguments, how to run it, an example that works and the optional tools it needs."""

from __future__ import annotations

import argparse
from collections.abc import Callable
from typing import Any, NamedTuple


class Command(NamedTuple):
    """One entry of the CLI. ``--help``, SKILL.md, the README and the website are all generated from these.

    The ``help`` string that ``add`` gives ``add_parser`` is the one-line summary: a plain phrase of at most 80
    characters. ``example`` holds arguments that run as written; the tests run each one that needs no live model.
    ``needs`` lists what the example cannot run without, as keys of ``requirements.NEEDS``.
    """

    names: tuple[str, ...]
    add: Callable[[Any], None]
    run: Callable[[argparse.Namespace], int | None]
    example: str
    needs: tuple[str, ...] = ()


def add_backend(parser: argparse.ArgumentParser, option: str = "--backend") -> None:
    """Use a live model only when the caller requests one."""
    parser.add_argument(
        option,
        choices=("local", "gemini", "auto"),
        default="local",
        help="Local by default. Gemini uses a live model. Auto can call Gemini when credentials are present.",
    )
