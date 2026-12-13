"""A subcommand: the names it answers to, how to declare its arguments, and how to run it."""

from __future__ import annotations

import argparse
from collections.abc import Callable
from typing import Any, NamedTuple


class Command(NamedTuple):
    names: tuple[str, ...]
    add: Callable[[Any], None]
    run: Callable[[argparse.Namespace], int | None]


def add_backend(parser: argparse.ArgumentParser, option: str = "--backend") -> None:
    """Use a live model only when the caller requests one."""
    parser.add_argument(
        option,
        choices=("local", "gemini", "auto"),
        default="local",
        help="Local by default. Gemini uses a live model. Auto can call Gemini when credentials are present.",
    )
