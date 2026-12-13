"""Capture the same authored state from different camera positions, including asset-backed scenes."""

import json
import sys
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import dstack_cinema

pytestmark = pytest.mark.browser
playwright = pytest.importorskip("playwright.sync_api")

SCENE = """
window.__CINEMA_SCENES__.push({
  id: 'sample', title: 'Sample',
  beats: [{dur: 1}],
  create({ THREE, setupPhysicalWorld, getPBR, registerInteractive }) {
    const scene = new THREE.Scene();
    setupPhysicalWorld(scene, {bg: 0xffffff});
    const camera = new THREE.PerspectiveCamera(40, 1.5, 0.1, 100);
    camera.position.set(0, 1, 5);
    camera.lookAt(0, 0, 0);
    const texture = getPBR('sample')?.albedo;
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(2, 1, 1),
      new THREE.MeshBasicMaterial({map: texture || null, color: 0x204080}));
    scene.add(mesh);
    registerInteractive(mesh, {
      id: 'gear', kind: 'mechanism',
      onClick(state) { state.play.turns = (state.play.turns || 0) + 1; }
    });
    return {
      render(renderer, state) {
        window.pose = [state.beat, state.beatT, state.sceneT];
        window.turns = state.play.turns || 0;
        mesh.rotation.y = window.turns * 0.4;
        renderer.render(scene, camera);
      }
    };
  }
});
"""


@pytest.fixture
def project(tmp_path):
    project = tmp_path / "project"
    (project / "scenes").mkdir(parents=True)
    (project / "scenes/sample.js").write_text(SCENE)
    (project / "manifest.json").write_text(json.dumps({"ui": "diegetic"}))
    return project


@pytest.fixture
def frozen_scene(project, tmp_path):
    out = tmp_path / "deck.html"
    dstack_cinema.cinema_bundle(project, out)
    with playwright.sync_playwright() as driver:
        browser = driver.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
        page = browser.new_page(viewport={"width": 360, "height": 240})
        page.goto(out.as_uri() + "?freeze=1")
        page.wait_for_function("window.__DSTACK_READY__")
        yield page
        browser.close()


def test_camera_input_keeps_an_opening_scene_on_its_only_beat(frozen_scene):
    page = frozen_scene
    page.evaluate("deck.seek(0, 0, .375, .375)")
    page.evaluate("__essay.setOrbit(32, 16)")
    assert page.evaluate("pose") == [0, 0.375, 0.375]
    page.evaluate("__essay.setOrbit(0, 0)")
    page.mouse.move(180, 90)
    page.mouse.wheel(0, 150)
    page.wait_for_function("deck.info().exploration.zoom > 1")
    assert page.evaluate("pose") == [0, 0.375, 0.375]
    page.mouse.down()
    page.mouse.move(220, 90)
    page.mouse.up()
    page.wait_for_function("Math.abs(deck.info().exploration.yaw) > 1")
    assert page.evaluate("pose") == [0, 0.375, 0.375]


def test_qa_and_pointer_use_the_same_registered_mechanism(frozen_scene):
    page = frozen_scene
    assert page.evaluate("deck.triggerHotspot('missing')") is None
    assert page.evaluate("deck.triggerHotspot('gear').id") == "gear"
    assert page.evaluate("turns") == 1
    assert page.evaluate("deck.triggerHotspot(0).id") == "gear"
    assert page.evaluate("turns") == 2
    page.mouse.click(180, 120)
    assert page.evaluate("turns") == 3


def test_qa_rejects_broken_image_bytes_even_if_http_succeeds(project, tmp_path):
    (project / "assets").mkdir()
    (project / "assets/map.png").write_bytes(b"invalid image data")
    (project / "media_bundle.js").write_text(
        'window.__DSTACK_MEDIA__ = {"bundleMode":"assets","pbr":{"sample":{"albedo":"assets/map.png"}}};'
    )
    out = tmp_path / "deck.html"
    dstack_cinema.cinema_bundle(project, out)
    result = dstack_cinema.cinema_qa(out, tmp_path / "failed", viewport=(360, 240))
    assert not result["ok"]
    assert any("assets/map.png" in err for err in result["console_errors"])
    # The same scene should pass with a valid image, including URL delimiters in the HTML filename.
    Image.new("RGB", (4, 4), "white").save(tmp_path / "assets/map.png")
    renamed = out.rename(tmp_path / "Study #1.html")
    result = dstack_cinema.cinema_qa(renamed, tmp_path / "fixed", viewport=(360, 240))
    assert result["ok"], result
    assert result["orbit_proofs"][0]["beat"] == 0
    assert result["orbit_proofs"][0]["same_beat"]


def test_qa_does_not_count_a_beat_change_as_parallax(tmp_path):
    # A standalone, older deck can expose the expected API but change content when orbited.
    deck = tmp_path / "legacy #1.html"
    deck.write_text("""<!doctype html>
    <html data-essay-ready="1"><style>
    body { background: linear-gradient(90deg, black 50%, white 50%); }
    </style><script>
    window.__DSTACK_READY__ = true;
    let beat = 0;
    window.renderAt = () => {};
    window.__essay = {
      seek() {},
      setOrbit(yaw) {
        if (yaw) {
          beat = 1;
          document.body.style.background = 'linear-gradient(90deg, white 50%, black 50%)';
        }
      }
    };
    window.deck = {
      manifest: () => [{id: 'legacy', title: 'Legacy', index: 0, beats: 1}],
      seek: (index, b) => { beat = b; },
      info: () => ({index: 0, beat})
    };
    </script><body></body></html>""")
    result = dstack_cinema.cinema_qa(deck, tmp_path / "qa", viewport=(360, 240))
    proof = result["orbit_proofs"][0]
    assert proof["parallax_mae"] > 200
    assert not proof["same_beat"]
    assert not result["orbit_proof_ok"]
    assert not result["ok"]
