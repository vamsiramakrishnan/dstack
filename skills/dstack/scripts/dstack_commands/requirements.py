"""What dstack needs: how to tell that a tool is installed, and the command that installs it.

Every command needs Python 3.12 and Pillow, which ``check_basics`` looks for. A command names the optional tools it
needs in ``Command.needs``. ``doctor`` reports them before work starts, and ``explain`` turns a failure caused by a
missing one into a message that says what to install.

An older Python must be able to read this file, because it is the one that says so.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import sysconfig
from collections.abc import Callable
from pathlib import Path
from typing import Any, NamedTuple


class Need(NamedTuple):
    what: str
    install: str  # a command that can be run as it is
    found: Callable[[], bool]
    modules: tuple[str, ...] = ()  # a failed import of one of these means that this need is missing
    note: str = ""  # where to run it, or what to do on another system

    def hint(self) -> dict[str, str]:
        return {**_for_this_python(self.install), **({"note": self.note} if self.note else {})}


def _for_this_python(install: str) -> dict[str, str]:
    """Aim a ``python3 -m pip`` command at the Python that runs dstack, or it would fill another one."""
    if "python3 " not in install:
        return {"install": install}
    if shutil.which("python3") != sys.executable:
        install = install.replace("python3 ", f"{shlex.quote(sys.executable)} ")
    managed = Path(sysconfig.get_path("stdlib"), "EXTERNALLY-MANAGED").is_file() and sys.prefix == sys.base_prefix
    note = "If pip says that this environment is externally managed, add --break-system-packages or use a venv."
    return {"install": install, **({"note": note} if managed else {})}


def check_basics() -> None:
    """Before the imports that need them, continue in a newer Python or say what to install."""
    if sys.version_info < (3, 12):  # noqa: UP036 (an older Python runs this line)
        newer = next((path for n in range(40, 11, -1) if (path := shutil.which(f"python3.{n}"))), None)
        if newer:
            sys.stdout.flush()
            os.execv(newer, [newer, *sys.argv])
        found = ".".join(map(str, sys.version_info[:2]))
        problem = {
            "error": f"dstack needs Python 3.12 or newer. This is Python {found}.",
            "install": "brew install python",
            "note": "On Debian or Ubuntu, use apt-get. For other systems, see https://www.python.org/downloads/",
        }
    elif not _importable("PIL"):
        install = _for_this_python("python3 -m pip install Pillow")
        problem = {"error": "dstack needs the Python package Pillow.", **install}
    else:
        return
    print(json.dumps({"ok": False, **problem}), file=sys.stderr)
    raise SystemExit(2)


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
    node = shutil.which("node")
    version = subprocess.run([node, "--version"], capture_output=True, text=True).stdout if node else "v0"
    return int(re.sub(r"\D.*", "", version.strip()[1:]) or 0) >= 18  # the oldest that esbuild and PortalGL allow


NEEDS: dict[str, Need] = {
    "browser": Need(
        "Playwright and Chromium",
        "python3 -m pip install playwright && python3 -m playwright install chromium",
        _browser,
        ("playwright",),
    ),
    "runtime": Need(
        "Node 18 or newer and the dstack JavaScript runtime",
        "./install.sh --only dstack --with-runtime",
        _runtime,
        note="Run it in the dstack checkout.",
    ),
    "ffmpeg": Need(
        "FFmpeg",
        "brew install ffmpeg",
        lambda: shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None,
        note="On Debian or Ubuntu, use apt-get.",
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


# What pip calls a package whose module has another name.
PACKAGES = {"google": "google-genai", "fontTools": "'fonttools[woff]'", "brotli": "'fonttools[woff]'"}


def explain(exc: Exception) -> dict[str, str] | None:
    """Say what to install when ``exc`` comes from a missing optional tool, or return None."""
    if isinstance(exc, ImportError):
        named = re.match(r"No module named '?([\w.]+)", str(exc))
        module = (exc.name or (named[1] if named else "")).split(".")[0]
        need = next((need for need in NEEDS.values() if module in need.modules), None)
        if need:
            return {"error": f"This needs {need.what}: Python cannot import {module!r}.", **need.hint()}
        if module and not module.startswith("dstack"):
            install = _for_this_python(f"python3 -m pip install {PACKAGES.get(module, module)}")
            return {"error": f"This needs the Python package {module!r}.", **install}
    if type(exc).__module__.startswith("playwright") and "Executable doesn't exist" in str(exc):
        need = NEEDS["browser"]
        return {"error": f"This needs {need.what}: no Chromium is installed for Playwright.", **need.hint()}
    return None


def report(commands: list[dict[str, Any]]) -> dict[str, Any]:
    """Which optional tools are here, and which commands wait for a missing one."""
    found = {key: need.found() for key, need in NEEDS.items()}
    missing = [
        {
            "need": key,
            "what": need.what,
            **need.hint(),
            "commands": [command["name"] for command in commands if key in command["needs"]],
            **(
                {"only_stand_ins": [c["name"] for c in commands if c["gemini"] == "stand-in"]}
                if key == "gemini"
                else {}
            ),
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
