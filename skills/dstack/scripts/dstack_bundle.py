"""Bundle browser entry points against dstack's locked, offline runtime."""

import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

_RUNTIME = Path(__file__).resolve().parents[1] / "runtime"
_CACHE = Path.home() / ".cache" / "dstack-runtime"
_REINSTALL = "Run ./install.sh --only dstack --with-runtime from the dstack checkout."


def _runtime_dir() -> Path:
    """A partial local install must not hide a working shared cache, or vice versa."""
    versions = json.loads((_RUNTIME / "package.json").read_text(encoding="utf-8"))["dependencies"]
    for runtime in (_RUNTIME, _CACHE):
        modules = runtime / "node_modules"
        if not (modules / ".bin/esbuild").is_file():
            continue
        try:
            if all(
                json.loads((modules / name / "package.json").read_text(encoding="utf-8"))["version"] == versions[name]
                for name in ("esbuild", "three", "portalgl")
            ):
                return runtime
        except (OSError, ValueError, KeyError, TypeError):
            continue
    raise FileNotFoundError(f"Missing or outdated dstack JavaScript runtime. {_REINSTALL}")


def bundle_js(source: str, *, format: str = "iife") -> str:
    """Produce a single inline script or a standalone ESM for an import map."""
    if format not in ("iife", "esm"):
        raise ValueError("Expected an iife or esm bundle")
    runtime = _runtime_dir()
    modules = runtime / "node_modules"
    with tempfile.TemporaryDirectory() as folder:
        output = Path(folder) / "bundle.js"
        meta = Path(folder) / "meta.json"
        # Resolve these aliases from the runtime even inside external project files.
        # A second copy of Three breaks shared objects and camera type checks.
        result = subprocess.run(
            [
                str(modules / ".bin/esbuild"),
                "--bundle",
                "--platform=browser",
                "--alias:three=three",
                "--alias:portalgl=portalgl",
                f"--format={format}",
                "--minify",
                "--legal-comments=inline",
                f"--metafile={meta}",
                f"--outfile={output}",
            ],
            cwd=runtime,
            env={**os.environ, "NODE_PATH": str(modules)},
            input=source,
            capture_output=True,
            encoding="utf-8",
        )
        if result.returncode:
            raise ValueError(f"Could not bundle JavaScript. {result.stderr.strip()}")
        graph = json.loads(meta.read_text(encoding="utf-8"))
        files = list(graph["outputs"].values())
        if len(files) != 1 or files[0]["imports"]:
            raise ValueError("Expected one offline JavaScript file without external imports")
        js = output.read_text(encoding="utf-8")

    # These distributions also ship notices outside their JavaScript.
    notices = []
    for name in ("three", "portalgl", "tiny-emitter"):
        if any(path.startswith(f"node_modules/{name}/") for path in graph["inputs"]):
            license_text = (modules / name / "LICENSE").read_text(encoding="utf-8")
            notices.append(f"/*! {name}\n{license_text.rstrip()}\n*/\n")
    bundle = "".join(notices) + js
    # esbuild escapes normal strings. A tagged template can require raw bytes.
    if re.search(r"</script\b", bundle, re.IGNORECASE):
        raise ValueError("Cannot safely embed a raw closing script tag in the JavaScript bundle")
    return bundle
