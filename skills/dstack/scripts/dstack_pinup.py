"""Capture a project's editable direction sources (static HTML or offline WebGL 3D worlds) for the reference ballot."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any


def _load_manifest(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"Manifest not found: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object in manifest: {path}")
    return data


def _project_file(manifest: Path, spec: Any) -> Path:
    rel = spec.get("source") if isinstance(spec, dict) else spec
    if not isinstance(rel, str) or not rel.strip():
        raise ValueError("Each direction entry must define a 'source' path.")
    target = (manifest.parent / rel).resolve()
    if not target.is_relative_to(manifest.parent.resolve()):
        raise ValueError(f"Direction source escapes manifest directory: {rel}")
    if not target.is_file():
        raise FileNotFoundError(f"Direction source not found: {target}")
    return target


def _project_snapshot(manifest: Path, directions: dict[str, Any]) -> str:
    h = hashlib.sha256()
    h.update(manifest.read_bytes())
    for key in sorted(directions):
        src = _project_file(manifest, directions[key])
        h.update(key.encode("utf-8"))
        h.update(src.read_bytes())
    return h.hexdigest()


def capture_sheet(manifest_path, out_html, *, notes=None, blind=False, seed=42, key_out=None, title="Direction review"):
    from dstack_cli import comp_sheet

    try:
        from playwright.sync_api import Error, sync_playwright
    except ImportError as exc:
        raise ValueError("Capturing HTML references requires Playwright and its Chromium browser.") from exc

    manifest = Path(manifest_path).resolve()
    project = _load_manifest(manifest)
    directions = project.get("directions")
    if not isinstance(directions, dict) or not 2 <= len(directions) or (blind and len(directions) > 6):
        raise ValueError("A project pin-up needs at least two directions (at most six for a blind review).")
    viewport = project.get("proof_viewport", [1200, 900])
    if not isinstance(viewport, list) or len(viewport) != 2 or not all(type(n) is int and 1 <= n <= 8192 for n in viewport):
        raise ValueError("proof_viewport must contain width and height in pixels, each between 1 and 8192.")
    webgl_proof = bool(project.get("webgl_proof", False))
    digest = _project_snapshot(manifest, directions)
    with TemporaryDirectory() as directory:
        images = []
        try:
            with sync_playwright() as pw:
                launch_kwargs: dict[str, Any] = {}
                if webgl_proof:
                    launch_kwargs["args"] = [
                        "--use-gl=angle",
                        "--use-angle=swiftshader",
                        "--enable-unsafe-swiftshader",
                        "--ignore-gpu-blocklist",
                    ]
                browser = pw.chromium.launch(**launch_kwargs)
                for index, spec in enumerate(directions.values()):
                    source = _project_file(manifest, spec)
                    context = browser.new_context(
                        viewport={"width": viewport[0], "height": viewport[1]},
                        java_script_enabled=webgl_proof,
                        reduced_motion="reduce",
                        offline=True,
                    )
                    page = context.new_page()
                    base_origin = "https://proof.invalid/"
                    target_url = base_origin
                    if webgl_proof:
                        proof_query = spec.get("proof_query", "freeze=1") if isinstance(spec, dict) else "freeze=1"
                        proof_hash = spec.get("proof_hash", "") if isinstance(spec, dict) else ""
                        hash_suffix = f"#{proof_hash.lstrip('#')}" if isinstance(proof_hash, str) and proof_hash.strip() else ""
                        target_url = f"{base_origin}?{proof_query.lstrip('?')}{hash_suffix}"
                    nav_url_no_hash = target_url.split("#", 1)[0]
                    external: list[str] = []

                    def serve(route):
                        req_url = route.request.url
                        if route.request.is_navigation_request() and req_url.split("#", 1)[0] == nav_url_no_hash:
                            route.fulfill(content_type="text/html; charset=utf-8", body=source.read_bytes())
                        elif req_url.startswith(("data:", "blob:")):
                            route.continue_()
                        else:
                            external.append(route.request.resource_type)
                            route.abort()

                    page.route("**/*", serve)
                    page.goto(target_url, wait_until="load")
                    if webgl_proof:
                        page.wait_for_function("window.__DSTACK_READY__ === true", timeout=15000)
                        page.wait_for_timeout(80)
                    page.evaluate("document.fonts.ready.then(() => true)")
                    path = Path(directory) / f"{index}.png"
                    page.screenshot(path=str(path), animations="disabled")
                    if external:
                        raise ValueError(f"Reference {source.name} needs external content. Inline resources before capturing.")
                    context.close()
                    images.append(path)
                browser.close()
        except Error as exc:
            raise ValueError(f"Chromium could not capture the project proof: {exc}") from exc
        if digest != _project_snapshot(manifest, directions):
            raise ValueError("A source changed during capture. Generate a fresh pin-up.")
        return comp_sheet(
            images,
            out_html,
            titles=list(directions),
            notes=notes,
            blind=blind,
            seed=seed,
            key_out=key_out,
            title=title,
            project_snapshot=digest,
        )
