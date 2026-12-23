"""The optional tools: what each one is, how to tell that it is installed, and how to install it.

A command names the tools it needs in ``Command.needs``. ``doctor`` reports them before work starts, and
``explain`` turns a failure caused by a missing one into a message that says what to install.
"""

from __future__ import annotations

import importlib.util
import os
import shutil
from collections.abc import Callable
from typing import Any, NamedTuple


class Need(NamedTuple):
    what: str
    install: str
    found: Callable[[], bool]
    modules: tuple[str, ...] = ()  # a failed import of one of these means that this need is missing


def _importable(*modules: str) -> bool:
    return all(importlib.util.find_spec(module) is not None for module in modules)


def _browser() -> bool:
    if not _importable("playwright"):
        return False
    from playwright.sync_api import sync_playwright

    with sync_playwright() as driver:
        return os.path.isfile(driver.chromium.executable_path)


def _runtime() -> bool:
    import dstack_bundle

    try:
        dstack_bundle._runtime_dir()
    except FileNotFoundError:
        return False
    return shutil.which("node") is not None


NEEDS: dict[str, Need] = {
    "browser": Need(
        "Playwright and Chromium",
        "python3 -m pip install playwright && python3 -m playwright install chromium",
        _browser,
        ("playwright",),
    ),
    "runtime": Need(
        "Node 22 and the dstack JavaScript runtime",
        "./install.sh --only dstack --with-runtime, from the dstack checkout",
        _runtime,
    ),
    "ffmpeg": Need(
        "FFmpeg",
        "brew install ffmpeg, or apt-get install ffmpeg",
        lambda: shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None,
    ),
    "library": Need(
        "LanceDB, PyArrow, DuckDB and NumPy",
        "python3 -m pip install lancedb pyarrow duckdb numpy",
        lambda: _importable("lancedb", "pyarrow", "duckdb", "numpy"),
        ("lancedb", "pyarrow", "duckdb", "numpy"),
    ),
    "gemini": Need(
        "a Gemini API key",
        "export GEMINI_API_KEY=your-key",
        lambda: any(os.environ.get(name) for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GEMINI_ACCESS_TOKEN")),
    ),
}


def explain(exc: Exception) -> dict[str, str] | None:
    """Say what to install when ``exc`` comes from a missing optional tool, or return None."""
    if isinstance(exc, ImportError):
        module = (exc.name or "").split(".")[0]
        need = next((need for need in NEEDS.values() if module in need.modules), None)
        if need:
            return {"error": f"This needs {need.what}: Python cannot import {module!r}.", "install": need.install}
        if module and not module.startswith("dstack"):
            return {
                "error": f"This needs the Python package {module!r}.",
                "install": f"python3 -m pip install {module}",
            }
    if type(exc).__module__.startswith("playwright") and "Executable doesn't exist" in str(exc):
        need = NEEDS["browser"]
        return {"error": f"This needs {need.what}: no Chromium is installed for Playwright.", "install": need.install}
    return None


def report(commands: list[dict[str, Any]]) -> dict[str, Any]:
    """Which optional tools are here, and which commands wait for a missing one."""
    found = {key: need.found() for key, need in NEEDS.items()}
    missing = [
        {
            "need": key,
            "what": need.what,
            "install": need.install,
            "commands": [command["name"] for command in commands if key in command["needs"]],
        }
        for key, need in NEEDS.items()
        if not found[key]
    ]
    ready = [command for command in commands if all(found[key] for key in command["needs"])]
    return {
        "ok": True,
        "ready": len(ready),
        "commands": len(commands),
        "found": [key for key in NEEDS if found[key]],
        "missing": missing,
    }
