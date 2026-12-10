"""Capture a static project's editable direction sources for the reference ballot."""

from pathlib import Path
from tempfile import TemporaryDirectory

import dstack_revision


def capture_sheet(manifest_path, out_html, *, notes=None, blind=False, seed=42, key_out=None, title="Direction review"):
    from dstack_cli import comp_sheet

    try:
        from playwright.sync_api import Error, sync_playwright
    except ImportError as exc:
        raise ValueError("Capturing HTML references requires Playwright and its Chromium browser.") from exc

    manifest = Path(manifest_path).resolve()
    project = dstack_revision._json(manifest)
    directions = project.get("directions")
    if not isinstance(directions, dict) or not 2 <= len(directions) or (blind and len(directions) > 6):
        raise ValueError("A project pin-up needs at least two directions (at most six for a blind review).")
    viewport = project.get("proof_viewport", [1200, 900])
    if not isinstance(viewport, list) or len(viewport) != 2 or not all(type(n) is int and 1 <= n <= 8192 for n in viewport):
        raise ValueError("proof_viewport must contain width and height in pixels, each between 1 and 8192.")
    digest = dstack_revision.project_snapshot(manifest)
    with TemporaryDirectory() as directory:
        images = []
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch()
                for index, spec in enumerate(directions.values()):
                    source = dstack_revision._project_file(manifest, spec)
                    context = browser.new_context(viewport={"width": viewport[0], "height": viewport[1]},
                                                  java_script_enabled=False, reduced_motion="reduce", offline=True)
                    page = context.new_page()
                    # Use a synthetic origin so relative dependencies are observed and rejected,
                    # including local paths that would be broken in a detached revision preview.
                    origin = "https://proof.invalid/"
                    external = []
                    def serve(route):
                        if route.request.is_navigation_request() and route.request.url == origin:
                            route.fulfill(content_type="text/html; charset=utf-8", body=source.read_bytes())
                        else:
                            external.append(route.request.resource_type)
                            route.abort()
                    page.route("**/*", serve)
                    page.goto(origin, wait_until="load")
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
        if digest != dstack_revision.project_snapshot(manifest):
            raise ValueError("A source changed during capture. Generate a fresh pin-up.")
        return comp_sheet(images, out_html, titles=list(directions), notes=notes, blind=blind, seed=seed,
                          key_out=key_out, title=title, project_snapshot=digest)
