"""Check the authored motion in a real browser, including the frames before and after contact."""

import base64
import io
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageChops, ImageStat

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import dstack_cinema
import dstack_patchloop

pytestmark = pytest.mark.browser
playwright = pytest.importorskip("playwright.sync_api")


@pytest.fixture(scope="module")
def browser():
    with playwright.sync_playwright() as driver:
        instance = driver.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
        yield instance
        instance.close()


@pytest.fixture(scope="module")
def cradle(tmp_path_factory):
    root = tmp_path_factory.mktemp("cradle")
    project = root / "instrument"
    result = dstack_cinema.cinema_scaffold(project)
    model = Path(result["common_path"])
    assert model in dstack_patchloop._resolve_target_files(project, [])
    assert len(result["scenes"]) == 3
    deck = root / "cradle.html"
    assert dstack_cinema.cinema_bundle(project, deck)["scene_count"] == 3
    return deck.as_uri()


def frame(page):
    return Image.open(io.BytesIO(page.screenshot())).convert("RGB")


def test_fade_preserves_the_rendered_color_at_both_cuts(browser, cradle):
    page = browser.new_page(viewport={"width": 640, "height": 400}, offline=True)
    page.goto(cradle + "?freeze=1&hud=0")
    page.wait_for_function("window.__DSTACK_READY__")

    def capture(expression):
        page.evaluate(expression)
        return frame(page)

    def compare(actual, expected):
        # Compare the entire displayed image. A linear offscreen buffer used to
        # flash the background and lose over 20 levels per RGB channel at t=0.
        assert max(ImageStat.Stat(ImageChops.difference(actual, expected)).mean) < 1

    for width, height in ((640, 400), (390, 620)):
        page.set_viewport_size({"width": width, "height": height})
        a = capture("deck.seek(0, 1, 1, 2.2, false)")
        b = capture("deck.seek(1, 0, 0.6, 0.8, false)")
        compare(capture("deck.transitionAt(0, 1, 0)"), a)
        compare(capture("deck.transitionAt(0, 1, 0.5)"), Image.blend(a, b, 0.5))
        compare(capture("deck.transitionAt(0, 1, 1)"), b)
    page.close()


def test_cradle_contact_and_release_reverse_exactly(browser, cradle):
    page = browser.new_page(viewport={"width": 640, "height": 400}, offline=True)
    page.goto(cradle + "?freeze=1&hud=0")
    page.wait_for_function("window.__DSTACK_READY__")

    def at(t):
        page.evaluate("t => window.renderAt(t)", t)
        return frame(page)

    lifted = at(0.5)
    impact = at(2.0)
    result = at(3.1)

    def motion_bounds(a, b):
        # Ignore faint shadow fringes well beyond the moving ball.
        return ImageChops.difference(a, b).convert("L").point(lambda px: 255 if px > 25 else 0).getbbox()

    assert motion_bounds(lifted, impact)[2] < 320
    assert motion_bounds(impact, result)[0] > 320
    assert not ImageChops.difference(result, at(3.9)).getbbox()
    assert not ImageChops.difference(impact, at(2.0)).getbbox()
    page.evaluate("deck.setIntervention(true)")
    split = at(3.1)
    assert ImageChops.difference(result, split).getbbox()
    assert not ImageChops.difference(split, at(3.9)).getbbox()
    page.close()


def test_touching_the_visible_red_ball_releases_it_without_labels(browser, cradle):
    page = browser.new_page(viewport={"width": 360, "height": 760}, reduced_motion="reduce", has_touch=True)
    page.goto(cradle + "?ui=diegetic")
    page.wait_for_function("window.__DSTACK_READY__ && __essay.stats().frameCount > 0")
    red, green, _ = frame(page).split()
    left, top, right, bottom = ImageChops.subtract(red, green).point(lambda v: 255 if v > 100 else 0).getbbox()
    page.touchscreen.tap((left + right) / 2, (top + bottom) / 2)
    assert page.evaluate("deck.info().beat") == 1
    page.close()


def test_cradle_reduced_motion_and_mobile_controls(browser, cradle):
    page = browser.new_page(viewport={"width": 320, "height": 640}, reduced_motion="reduce", has_touch=True)
    page.goto(cradle)
    page.wait_for_function("window.__DSTACK_READY__")
    page.get_by_text("Which ball will swing out?").wait_for()
    page.get_by_role("button", name="Release", exact=True).click()
    page.get_by_text("Ball 6 swings", exact=False).wait_for()
    page.get_by_role("checkbox", name="Open a gap").check()
    page.get_by_text("Ball 3 swings", exact=False).wait_for()
    assert page.evaluate("""() => [...document.querySelectorAll('#world-dock button, .scene-intervention')].every(el => {
        const r = el.getBoundingClientRect();
        return r.left >= 0 && r.right <= innerWidth && r.bottom <= innerHeight;
    })""")

    # With reduced motion the very first rendered pose after release is the final pose.
    def pixels():
        return page.evaluate("document.querySelector('#stage').toDataURL()")

    still = pixels()
    page.evaluate("deck.seek(0, 1, 1)")
    assert pixels() == still
    page.close()


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="video fixture requires FFmpeg")
def test_story_video_holds_and_scrubs_while_ambient_texture_loops(browser, tmp_path):
    video = tmp_path / "shot.webm"
    subprocess.run(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=64x48:rate=10:duration=1",
            "-an",
            "-c:v",
            "libvpx-vp9",
            str(video),
        ],
        check=True,
    )
    uri = "data:video/webm;base64," + base64.b64encode(video.read_bytes()).decode()
    media = {"videos": {"cut": uri, "water": uri}, "videoShots": {"cut": {"durationSec": 1, "holdSec": 0.2}}}
    (tmp_path / "media_bundle.js").write_text("window.__DSTACK_MEDIA__=" + json.dumps(media))
    (tmp_path / "scenes").mkdir()
    (tmp_path / "scenes" / "01.js").write_text("""
    window.__CINEMA_SCENES__.push({
      id: 'shot', title: 'Shot', create({THREE, createOmniVideoTexture}) {
        const texture = createOmniVideoTexture('cut');
        window.shot = texture.image;
        window.ambient = createOmniVideoTexture('water').image;
        const scene = new THREE.Scene();
        scene.background = texture;
        const camera = new THREE.OrthographicCamera(-1,1,1,-1,.1,10);
        return { render(r) { r.render(scene,camera); } };
      }
    });
    """)
    out = tmp_path / "test.html"
    dstack_cinema.cinema_bundle(tmp_path, out)
    page = browser.new_page(viewport={"width": 320, "height": 200})
    page.goto(out.as_uri() + "?freeze=1&hud=0")
    page.wait_for_function("window.__DSTACK_READY__")
    assert page.evaluate("!shot.loop && shot.paused && ambient.loop")

    def at(t):
        page.evaluate("async t => { renderAt(t); await deck.whenReady(); }", t)
        return frame(page)

    first = at(0.1)
    final = at(2)
    assert ImageChops.difference(first, final).getbbox()
    # Verify the texture presented to WebGL. currentTime can be correct one frame before the pixels.
    for _ in range(3):
        assert not ImageChops.difference(first, at(0.1)).getbbox()
        assert not ImageChops.difference(final, at(2)).getbbox()
    assert not ImageChops.difference(first, at(0.1)).getbbox()
    page.evaluate("__essay.setManualMode(false)")
    page.wait_for_function("shot.ended && !ambient.paused")
    page.evaluate("__essay.setManualMode(true); __essay.setManualMode(false)")
    assert page.evaluate("shot.ended && shot.paused")
    page.close()
