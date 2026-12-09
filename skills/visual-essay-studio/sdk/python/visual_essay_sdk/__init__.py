"""Visual Essay Studio Python SDK (Pure Python 3.12 stdlib + Pillow)."""

from __future__ import annotations

import importlib
import os
from typing import Any

VERSION = "8.2.0"
SKILL_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
SIBLING_VISUAL_ESSAY = os.path.abspath(os.path.join(SKILL_ROOT, "..", "visual-essay"))

_SUBMODULES = frozenset(
    {
        "contracts",
        "materials",
        "overlays",
        "archives",
        "match_cut",
        "qa",
        "cinema",
        "audio",
        "agents",
    }
)


class StudioError(Exception):
    """Structured unrecoverable error raised by Visual Essay Studio SDK calls."""

    def __init__(self, code: str, message: str, hint: str = "") -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.hint = hint

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": False,
            "error_code": self.code,
            "error": self.message,
            "hint": self.hint,
        }


def __getattr__(name: str) -> Any:
    if name in _SUBMODULES:
        return importlib.import_module(f".{name}", __name__)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(list(globals().keys()) + list(_SUBMODULES))


__all__ = [
    "VERSION",
    "SKILL_ROOT",
    "SIBLING_VISUAL_ESSAY",
    "StudioError",
    "contracts",
    "materials",
    "overlays",
    "archives",
    "match_cut",
    "qa",
    "cinema",
    "audio",
    "agents",
]
