"""Check the pixels a reader sees, independently of PortalGL's measured bounds."""

import io
import os
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageChops

pytestmark = pytest.mark.browser
CLI = Path(__file__).resolve().parents[1] / "scripts" / "dstack_cli.py"

ARTICLE = """<!doctype html><html><head><style>
body { margin: 0; overflow-anchor: none; }
[data-portal] { margin-left: 10vw; width: 60vw; height: 140px; }
</style></head><body>
<div id="intro" style="height: 24px"></div>
<div data-portal="red"><span>Red plate</span></div>
<div style="height: 176px"></div>
<div data-portal="blue"><span>Blue plate</span></div>
<div style="height: 360px"></div>
</body></html>"""

FIGURES = """
import * as THREE from 'three';
window.draws = {};
window.disposed = [];
export default function ({id, host, invalidate, signal}) {
  const camera = new THREE.PerspectiveCamera(90, 1, 0.1, 10);
  camera.position.z = 1;
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(id);
  const marker = new THREE.Mesh(new THREE.PlaneGeometry(.2, .2), new THREE.MeshBasicMaterial({color: 0}));
  scene.add(marker);
  host.addEventListener('click', () => { marker.visible = false; invalidate(); }, {signal});
  const sample = window.draws[id] = {frames: 0};
  return {
    scene, camera,
    frame({progress, reducedMotion}) {
      sample.frames++;
      Object.assign(sample, {progress, reducedMotion, aspect: camera.aspect});
    },
    dispose() { window.disposed.push(id); marker.geometry.dispose(); marker.material.dispose(); }
  };
}
"""


@pytest.fixture(scope="module")
def article(tmp_path_factory):
    root = tmp_path_factory.mktemp("portal")
    (root / "index.html").write_text(ARTICLE)
    (root / "figures.js").write_text(FIGURES)
    out = root / "article.html"
    subprocess.run([sys.executable, str(CLI), "portal-bundle", str(root), "--out", str(out)], check=True)
    return out.as_uri()


@pytest.fixture(scope="module")
def browser():
    with pytest.importorskip("playwright.sync_api").sync_playwright() as driver:
        executable = os.getenv("DSTACK_TEST_CHROMIUM")
        if not executable and not Path(driver.chromium.executable_path).is_file():
            pytest.skip("Install Playwright Chromium or set DSTACK_TEST_CHROMIUM")
        instance = driver.chromium.launch(
            executable_path=executable, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"]
        )
        yield instance
        instance.close()


@pytest.fixture
def page(browser):
    page = browser.new_page(viewport={"width": 480, "height": 320}, device_scale_factor=2, offline=True)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    yield page
    page.close()
    assert not errors


def pixels(page, red, blue=None):
    # Subtract the channels to exclude both the white page and the black camera markers.
    image = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
    r, _, b = image.split()
    assert ImageChops.subtract(r, b).getbbox() == red
    assert ImageChops.subtract(b, r).getbbox() == blue
    return image


def test_shared_canvas_tracks_full_hosts_when_partly_visible(page, article):
    page.goto(article)
    page.wait_for_selector("[data-portal-live]")
    assert page.locator("canvas").count() == 1
    assert page.evaluate("Object.keys(draws)") == ["red"]
    initial = pixels(page, (96, 48, 672, 328))

    page.evaluate("scrollTo(0, 86)")
    page.wait_for_function("window.draws.blue?.frames > 0")
    cropped = pixels(page, (96, 0, 672, 156), (96, 508, 672, 640))
    # The marker moves with its full view. Reframing the camera to the visible crop fails here.
    assert cropped.getpixel((384, 16)) == (0, 0, 0)
    assert page.evaluate("draws.red.progress") == pytest.approx(382 / 460)

    page.set_viewport_size({"width": 360, "height": 320})
    page.wait_for_function("draws.red.aspect === 216 / 140")
    pixels(page, (72, 0, 504, 156), (72, 508, 504, 640))
    # Reflow above the hosts, without resizing either host or the viewport.
    page.evaluate("document.getElementById('intro').style.height = '54px'")
    page.wait_for_function("Math.abs(draws.red.progress - 352 / 460) < .001")
    pixels(page, (72, 0, 504, 216), (72, 568, 504, 640))
    page.evaluate("scrollTo(0, 460)")
    page.wait_for_function("draws.blue.progress > .88")
    pixels(page, None, (72, 0, 504, 100))
    stopped = page.evaluate("draws.red.frames")
    before = page.evaluate("draws.blue.frames")
    page.evaluate("dstackPortals.invalidate()")
    page.wait_for_function("n => draws.blue.frames > n", arg=before)
    assert page.evaluate("draws.red.frames") == stopped

    page.evaluate("scrollTo(0, 0); document.getElementById('intro').style.height = '24px'")
    page.set_viewport_size({"width": 480, "height": 320})
    page.wait_for_function("Math.abs(draws.red.progress - 296 / 460) < .001 && draws.red.aspect === 288 / 140")
    assert ImageChops.difference(initial, pixels(page, (96, 48, 672, 328))).getbbox() is None


def test_reduced_motion_allows_input_then_goes_idle_and_disposes(page, article):
    page.emulate_media(reduced_motion="reduce")
    page.goto(article)
    page.wait_for_selector("[data-portal-live]")
    assert page.evaluate("draws.red.reducedMotion && draws.red.progress === .5")
    assert not page.get_by_text("Red plate").is_visible()
    assert pixels(page, (96, 48, 672, 328)).getpixel((384, 188)) == (0, 0, 0)
    before = page.evaluate("draws.red.frames")
    page.mouse.click(192, 94)
    page.wait_for_function("n => draws.red.frames > n", arg=before)
    assert pixels(page, (96, 48, 672, 328)).getpixel((384, 188)) == (255, 0, 0)
    count = page.evaluate("draws.red.frames")
    page.evaluate("new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")
    assert page.evaluate("draws.red.frames") == count
    page.evaluate("const api = dstackPortals; api.destroy(); api.destroy()")
    assert page.evaluate("disposed") == ["red"]
    assert page.locator("canvas").count() == 0
    assert page.get_by_text("Red plate").is_visible()


def test_without_webgl_the_article_still_reads(page, article):
    page.add_init_script("HTMLCanvasElement.prototype.getContext = () => null")
    page.goto(article)
    assert page.locator("[data-portal-live]").count() == 0
    assert page.get_by_text("Red plate").is_visible()
    assert page.get_by_text("Blue plate").is_visible()


def test_context_loss_restores_the_fallback_until_redraw(page, article):
    page.goto(article)
    page.wait_for_selector("[data-portal-live]")
    page.evaluate("""() => {
        const gl = document.querySelector('canvas').getContext('webgl2');
        window.loss = gl.getExtension('WEBGL_lose_context');
        loss.loseContext();
    }""")
    page.get_by_text("Red plate").wait_for(state="visible")
    assert page.locator("[data-portal-live]").count() == 0
    page.evaluate("loss.restoreContext()")
    page.wait_for_selector("[data-portal-live]")
    assert not page.get_by_text("Red plate").is_visible()
    pixels(page, (96, 48, 672, 328))


def test_gear_comparison_keeps_one_input_across_three_figures(browser, tmp_path):
    gears = CLI.parents[1] / "examples" / "gears"
    out = tmp_path / "working parts.html"
    subprocess.run([sys.executable, str(CLI), "portal-bundle", str(gears), "--out", str(out)], check=True)
    page = browser.new_page(viewport={"width": 1080, "height": 800}, offline=True, reduced_motion="reduce")
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
    try:
        page.goto(out.as_uri())
        page.wait_for_selector('[data-portal="pair"][data-portal-live]')
        page.get_by_role("button").first.click()
        assert page.locator("[data-in]").inner_text() == "360°"
        assert page.locator("[data-out]").all_inner_texts() == ["180°"] * 3
        page.get_by_role("slider").first.press("Home")
        page.get_by_role("link", name="Add a gear").click()
        page.wait_for_selector('[data-portal="idler"][data-portal-live]')
        assert page.locator("canvas").count() == 1

        def gears_only():
            page.evaluate("new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))")
            return Image.open(io.BytesIO(page.locator(".studies").screenshot())).convert("RGB")

        initial = gears_only()
        page.get_by_role("slider").last.fill("180")
        moved = gears_only()
        assert page.locator("[data-out]").all_inner_texts() == ["90°"] * 3
        assert page.get_by_role("slider").first.input_value() == "180"
        for half in (0, 1):
            left = half * moved.width // 2
            box = (left, 80, left + moved.width // 2, moved.height - 50)
            assert ImageChops.difference(initial.crop(box), moved.crop(box)).getbbox()
        for teeth in ("18", "36", "24"):
            page.get_by_role("combobox").select_option(teeth)
            assert page.locator("[data-poster-idler]").text_content() == f"{teeth} ↺"
            assert page.locator("[data-equation]").inner_text() == f"(−18 / {teeth}) × (−{teeth} / 36) = ½"
            assert page.locator("[data-out]").all_inner_texts() == ["90°"] * 3
        page.get_by_role("slider").last.press("Home")
        assert not ImageChops.difference(initial, gears_only()).getbbox()

        # Restoring geometry alone leaves the GPU-generated environment map black.
        page.evaluate("""() => {
            const gl = document.querySelector('canvas').getContext('webgl2');
            window.loss = gl.getExtension('WEBGL_lose_context');
            loss.loseContext();
        }""")
        page.locator("[data-poster-idler]").wait_for(state="visible")
        page.evaluate("loss.restoreContext()")
        page.wait_for_selector('[data-portal="idler"][data-portal-live]')
        assert not ImageChops.difference(initial, gears_only()).getbbox()
        assert not errors
    finally:
        page.close()
