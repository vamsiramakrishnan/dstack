"""A subcommand: the names it answers to, how to declare its arguments, and how to run it."""

from __future__ import annotations

import argparse
from collections.abc import Callable
from typing import Any, NamedTuple


class Command(NamedTuple):
    names: tuple[str, ...]
    add: Callable[[Any], None]
    run: Callable[[argparse.Namespace], int | None]
