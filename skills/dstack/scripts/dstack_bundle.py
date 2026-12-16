"""Bundle browser entry points and Three.js 0.187.0 add-on kits against dstack's locked, offline runtime."""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any

_RUNTIME = Path(__file__).resolve().parents[1] / "runtime"
_CACHE = Path.home() / ".cache" / "dstack-runtime"
_REINSTALL = "Run ./install.sh --only dstack --with-runtime from the dstack checkout."

# Curated Three.js 0.187.0 built-in add-on bundles (zero CDN, zero extra npm installs).
THREE_ADDON_GROUPS: dict[str, list[tuple[str, str]]] = {
    "svg": [
        ("SVGLoader", "three/addons/loaders/SVGLoader.js"),
    ],
    "lines": [
        ("Line2", "three/addons/lines/Line2.js"),
        ("LineGeometry", "three/addons/lines/LineGeometry.js"),
        ("LineMaterial", "three/addons/lines/LineMaterial.js"),
    ],
    "rect-light": [
        ("RectAreaLightUniformsLib", "three/addons/lights/RectAreaLightUniformsLib.js"),
        ("RectAreaLightHelper", "three/addons/helpers/RectAreaLightHelper.js"),
    ],
    "controls": [
        ("OrbitControls", "three/addons/controls/OrbitControls.js"),
    ],
    "env": [
        ("RoomEnvironment", "three/addons/environments/RoomEnvironment.js"),
        ("LightProbeGenerator", "three/addons/lights/LightProbeGenerator.js"),
        ("GroundedSkybox", "three/addons/objects/GroundedSkybox.js"),
    ],
    "reflector": [
        ("Reflector", "three/addons/objects/Reflector.js"),
    ],
    "water": [
        ("Water2", "three/addons/objects/Water2.js"),
    ],
    "post": [
        ("EffectComposer", "three/addons/postprocessing/EffectComposer.js"),
        ("RenderPass", "three/addons/postprocessing/RenderPass.js"),
        ("ShaderPass", "three/addons/postprocessing/ShaderPass.js"),
        ("UnrealBloomPass", "three/addons/postprocessing/UnrealBloomPass.js"),
        ("OutputPass", "three/addons/postprocessing/OutputPass.js"),
        ("FilmPass", "three/addons/postprocessing/FilmPass.js"),
        ("HalftonePass", "three/addons/postprocessing/HalftonePass.js"),
    ],
    "lut": [
        ("LUTCubeLoader", "three/addons/loaders/LUTCubeLoader.js"),
        ("LUTPass", "three/addons/postprocessing/LUTPass.js"),
    ],
    "geometries": [
        ("RoundedBoxGeometry", "three/addons/geometries/RoundedBoxGeometry.js"),
    ],
}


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


def _run_esbuild(
    *,
    source: str | None = None,
    entry_path: Path | None = None,
    format: str = "iife",
) -> str:
    if format not in ("iife", "esm"):
        raise ValueError("Expected an iife or esm bundle")
    if (source is None) == (entry_path is None):
        raise ValueError("Provide exactly one of source or entry_path")
    runtime = _runtime_dir()
    modules = runtime / "node_modules"
    with tempfile.TemporaryDirectory() as folder:
        output = Path(folder) / "bundle.js"
        meta = Path(folder) / "meta.json"
        cmd = [
            str(modules / ".bin/esbuild"),
            *([] if entry_path is None else [str(entry_path.resolve())]),
            "--bundle",
            "--platform=browser",
            "--alias:three=three",
            "--alias:portalgl=portalgl",
            f"--format={format}",
            "--minify",
            "--legal-comments=inline",
            f"--metafile={meta}",
            f"--outfile={output}",
        ]
        result = subprocess.run(
            cmd,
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

    notices = []
    for name in ("three", "portalgl", "tiny-emitter"):
        if any(f"node_modules/{name}/" in path for path in graph["inputs"]):
            lic = modules / name / "LICENSE"
            if lic.is_file():
                notices.append(f"/*! {name}\n{lic.read_text(encoding='utf-8').rstrip()}\n*/\n")
    bundle = "".join(notices) + js
    if re.search(r"</script\b", bundle, re.IGNORECASE):
        raise ValueError("Cannot safely embed a raw closing script tag in the JavaScript bundle")
    return bundle


def bundle_js(source: str, *, format: str = "iife") -> str:
    """Produce a single inline script or a standalone ESM for an import map."""
    return _run_esbuild(source=source, format=format)


def bundle_entry(entry_path: str | Path, out_path: str | Path, *, format: str = "iife") -> dict[str, Any]:
    """Bundle an ES module entry file (+ relative local imports + locked Three.js/addons) into one offline JS file."""
    src = Path(entry_path).resolve()
    if not src.is_file():
        raise FileNotFoundError(f"Entry file not found: {src}")
    out = Path(out_path).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    bundle = _run_esbuild(entry_path=src, format=format)
    out.write_text(bundle, encoding="utf-8")
    return {
        "ok": True,
        "command": "bundle",
        "mode": "entry",
        "entry": str(src),
        "out": str(out),
        "format": format,
        "bytes": out.stat().st_size,
    }


def bundle_three_kit(
    addons: list[str] | tuple[str, ...],
    out_path: str | Path,
    *,
    global_name: str = "DSTACK_THREE",
    format: str = "iife",
) -> dict[str, Any]:
    """Bundle Three.js 0.187.0 + selected built-in add-on groups into a zero-CDN browser bundle."""
    if not re.fullmatch(r"[A-Za-z_$][A-Za-z0-9_$]*", global_name):
        raise ValueError(f"Invalid JS global identifier: {global_name!r}")
    requested = [a.strip().lower() for a in addons if a and a.strip()]
    if not requested:
        requested = ["controls", "env"]
    if "all" in requested:
        selected_groups = list(THREE_ADDON_GROUPS)
    else:
        unknown = [g for g in requested if g not in THREE_ADDON_GROUPS]
        if unknown:
            valid = ", ".join(["all", *THREE_ADDON_GROUPS])
            raise ValueError(f"Unknown Three.js addon group(s): {', '.join(unknown)}. Valid: {valid}")
        selected_groups = list(dict.fromkeys(requested))

    imports = ['import * as THREE from "three";']
    exports = ["THREE"]
    seen: set[str] = set()
    for group in selected_groups:
        for sym, spec in THREE_ADDON_GROUPS[group]:
            if sym in seen:
                continue
            seen.add(sym)
            imports.append(f'import {{ {sym} }} from "{spec}";')
            exports.append(sym)

    if format == "iife":
        body = "\n".join(imports) + f"\nwindow.{global_name} = {{ {', '.join(exports)} }};\n"
    else:
        body = "\n".join(imports) + f"\nexport {{ {', '.join(exports)} }};\nexport default {{ {', '.join(exports)} }};\n"

    out = Path(out_path).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    bundle = _run_esbuild(source=body, format=format)
    out.write_text(bundle, encoding="utf-8")
    return {
        "ok": True,
        "command": "bundle",
        "mode": "three-kit",
        "addons": selected_groups,
        "exports": exports,
        "global_name": global_name if format == "iife" else None,
        "out": str(out),
        "format": format,
        "bytes": out.stat().st_size,
    }
