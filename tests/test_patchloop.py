"""Tests for hybrid 1P media plates, EffectComposer bundle, and executable critique-patch loop."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "skills" / "dstack" / "scripts"


def _run_py(code: str, cwd: Path | None = None) -> dict:
    proc = subprocess.run(
        ["python3", "-c", code],
        cwd=cwd or ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout)


class PatchLoopAndHybridMediaTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_world_media_kit_builds_rgba_plates_and_bundles_them(self) -> None:
        proj = self.root / "world_proj"
        proj.mkdir()
        code = f"""
import json, sys
from pathlib import Path
from PIL import Image
sys.path.insert(0, {str(SCRIPTS_DIR)!r})
import dstack_media

proj = Path({str(proj)!r})
spec = {{
    "style_bible_prompt": "Warm limestone atelier under soft daylight",
    "swatches": {{"limestone": "Honed pale cream limestone"}},
    "domes": {{"atelier": "Soft gallery horizon sky"}},
    "plates": {{"hero_cutout": {{"prompt": "Sculpted terracotta frond", "aspect_ratio": "3:4"}}}},
}}
report = dstack_media.build_world_media_kit(proj, spec, backend="local", force=True)
assert report["ok"] is True
assert "hero_cutout" in report["plates"]
plate_png = Path(report["plates"]["hero_cutout"]["path"])
with Image.open(plate_png) as im:
    assert "A" in im.getbands()
    lo, hi = im.getchannel("A").getextrema()
    assert lo < 30 and hi > 220
assert Path(report["plates"]["hero_cutout"]["normal_path"]).is_file()
assert Path(report["plates"]["hero_cutout"]["depth_path"]).is_file()
assert Path(report["plates"]["hero_cutout"]["roughness_path"]).is_file()
bundle_js = Path(report["media_bundle_js"]).read_text(encoding="utf-8")
payload = json.loads(bundle_js.removeprefix("window.__DSTACK_MEDIA__ = ").rstrip(";\\n"))
pe = payload["plates"]["hero_cutout"]
assert pe["albedo"].startswith("data:image/webp;base64,")
assert pe["normal"].startswith("data:image/webp;base64,")
assert pe["depth"].startswith("data:image/webp;base64,")
assert pe["roughness"].startswith("data:image/webp;base64,")
print(json.dumps({{"ok": True, "plate_keys": sorted(pe.keys())}}))
"""
        out = _run_py(code)
        self.assertTrue(out["ok"])
        self.assertIn("depth", out["plate_keys"])

    def test_cinema_bundle_exposes_three_addons_depth_plate_and_composer(self) -> None:
        proj = self.root / "cinema_proj"
        scenes = proj / "scenes"
        scenes.mkdir(parents=True)
        (proj / "manifest.json").write_text(json.dumps({"title": "Hybrid Test", "ui": "diegetic"}), encoding="utf-8")
        (scenes / "01_one.js").write_text(
            """(function (global) {
  window.DSTACK_SCENES = window.DSTACK_SCENES || [];
  window.DSTACK_SCENES.push({
    id: 'one',
    title: 'One',
    beats: [{ dur: 3, note: '' }],
    create(h) {
      const s = new h.THREE.Scene();
      const c = new h.THREE.PerspectiveCamera(40, 16/9, 0.1, 100);
      c.position.set(0, 1.5, 4);
      c.lookAt(0, 0.5, 0);
      const comp = h.createCinemaComposer(s, c, { grain: 0.02 });
      const plate = h.createDepthPlate('hero_cutout', { width: 1.4 });
      s.add(plate);
      return { render(r, st, dt) { comp.render(dt); } };
    }
  });
})(window);
""",
            encoding="utf-8",
        )
        out_html = self.root / "out.html"
        code = f"""
import json, sys
from pathlib import Path
sys.path.insert(0, {str(SCRIPTS_DIR)!r})
import dstack_cinema

res = dstack_cinema.cinema_bundle({str(proj)!r}, {str(out_html)!r})
assert res["ok"] is True
html_text = Path({str(out_html)!r}).read_text(encoding="utf-8")
print(json.dumps({{
    "ok": True,
    "has_addons": "THREE_ADDONS" in html_text,
    "has_plate": "function createDepthPlate" in html_text,
    "has_composer": "function createCinemaComposer" in html_text,
    "has_rig_guard": "inCameraRig" in html_text,
}}))
"""
        out = _run_py(code)
        self.assertTrue(out["ok"] and out["has_addons"] and out["has_plate"] and out["has_composer"] and out["has_rig_guard"])

    def test_critique_patch_validation_apply_and_rollback(self) -> None:
        proj = self.root / "patch_proj"
        scenes = proj / "scenes"
        scenes.mkdir(parents=True)
        (proj / "tokens.json").write_text(
            json.dumps(
                {
                    "--world-exposure": "0.85",
                    "--world-pbr-normal-scale": "0.90",
                    "--world-cyclorama-opacity": "0.40",
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        scene_file = scenes / "01_test.js"
        original_scene = (
            "const composer = h.createCinemaComposer(scene, cam, {\n"
            "  bloomStrength: 0.14,\n"
            "  grain: 0.008,\n"
            "});\n"
        )
        scene_file.write_text(original_scene, encoding="utf-8")

        render_png = self.root / "render.png"
        ref_png = self.root / "ref.png"
        out_json = self.root / "critique.json"
        out_patch = self.root / "critique.patch"
        out_html = self.root / "verified.html"

        code = f"""
import json, random, sys
from pathlib import Path
from PIL import Image, ImageDraw
sys.path.insert(0, {str(SCRIPTS_DIR)!r})
import dstack_cinema, dstack_patchloop

def make_png(path, rgb, grain):
    rng = random.Random(7)
    im = Image.new("RGB", (200, 140), rgb)
    if grain > 0:
        px = im.load()
        for y in range(140):
            for x in range(200):
                d = rng.randint(-grain, grain)
                px[x, y] = tuple(max(0, min(255, rgb[c] + d)) for c in range(3))
        ImageDraw.Draw(im).rectangle((65, 35, 135, 105), fill=(240, 224, 196))
    im.save(path, format="PNG")

proj = Path({str(proj)!r})
render_png = Path({str(render_png)!r})
ref_png = Path({str(ref_png)!r})
out_json = Path({str(out_json)!r})
out_patch = Path({str(out_patch)!r})
make_png(render_png, (32, 34, 38), 0)
make_png(ref_png, (152, 146, 134), 10)

c_res = dstack_patchloop.critique_patch(
    render_png, proj, refs=[str(ref_png)],
    out_json=out_json, out_patch=out_patch, backend="local", max_patches=4,
)
assert c_res["ok"] is True
assert c_res["verdict"] == "PATCH"
assert c_res["critique_lint"]["ok"] is True
assert len(c_res["patches"]) >= 2
assert "--- a/" in c_res["unified_diff"] and "+++ b/" in c_res["unified_diff"]

validated, rejected, _bufs, _diff = dstack_patchloop._validate_and_preview_patches(
    proj,
    [
        {{"kind": "code_hunk", "file": "scenes/01_test.js", "old_snippet": "missing", "new_snippet": "x"}},
        {{"kind": "code_hunk", "file": "../outside.txt", "old_snippet": "a", "new_snippet": "b"}},
    ],
)
assert validated == [] and len(rejected) == 2

dry = dstack_patchloop.apply_patch(out_json, proj, dry_run=True)
assert dry["ok"] is True and dry["dry_run"] is True
assert json.loads((proj / "tokens.json").read_text())["--world-exposure"] == "0.85"

applied = dstack_patchloop.apply_patch(out_json, proj, dry_run=False)
assert applied["ok"] is True and applied["rolled_back"] is False
assert json.loads((proj / "tokens.json").read_text())["--world-exposure"] != "0.85"

# Reset and test automatic rollback when cinema_qa fails
(proj / "tokens.json").write_text(
    json.dumps({{"--world-exposure": "0.85", "--world-pbr-normal-scale": "0.90"}}, indent=2) + "\\n",
    encoding="utf-8",
)
scene_file = proj / "scenes" / "01_test.js"
scene_file.write_text({original_scene!r}, encoding="utf-8")

dstack_cinema.cinema_bundle = lambda *a, **k: {{"ok": True}}
dstack_cinema.cinema_qa = lambda *a, **k: {{"ok": False, "flat_frames": [0]}}
rolled = dstack_patchloop.apply_patch(
    out_json, proj, verify_html={str(out_html)!r}, qa_dir={str(self.root / 'qa')!r}, rollback_on_fail=True
)
assert rolled["ok"] is False and rolled["rolled_back"] is True
assert json.loads((proj / "tokens.json").read_text())["--world-exposure"] == "0.85"
assert scene_file.read_text() == {original_scene!r}
print(json.dumps({{"ok": True, "patches": len(c_res["patches"]), "rolled_back": rolled["rolled_back"]}}))
"""
        out = _run_py(code)
        self.assertTrue(out["ok"])
        self.assertTrue(out["rolled_back"])
        self.assertGreaterEqual(out["patches"], 2)

    def test_cli_registers_critique_patch_and_apply_patch(self) -> None:
        code = f"""
import json, sys
sys.path.insert(0, {str(SCRIPTS_DIR)!r})
from dstack_commands.cli import build_parser

parser = build_parser()
ns1 = parser.parse_args(["critique-patch", "r.png", "proj", "--ref", "c.png", "--backend", "local"])
assert ns1.command == "critique-patch" and ns1.refs == ["c.png"] and ns1.model == "gemini-4-neon"
ns2 = parser.parse_args(["apply-patch", "p.json", "proj", "--dry-run", "--no-rollback"])
assert ns2.command == "apply-patch" and ns2.dry_run is True and ns2.no_rollback is True
print(json.dumps({{"ok": True}}))
"""
        out = _run_py(code)
        self.assertTrue(out["ok"])

    def test_assets_bundle_mode_ao_maps_and_photoreal_engine_passes(self) -> None:
        proj = self.root / "assets_proj"
        proj.mkdir()
        code = f"""
import json, sys
from pathlib import Path
sys.path.insert(0, {str(SCRIPTS_DIR)!r})
import dstack_media

proj = Path({str(proj)!r})
spec = {{
    "style_bible_prompt": "Travertine and brass architectural gallery",
    "bundle_mode": "assets",
    "pbr_size": 128,
    "swatches": {{"travertine": "Honed beige Roman travertine slab"}},
    "domes": {{"atelier": "Soft sunlit plaster dome"}},
    "plates": {{"keyhole": {{"prompt": "Sunlit fern arch", "aspect_ratio": "3:4"}}}},
}}
report = dstack_media.build_world_media_kit(proj, spec, backend="local", force=True)
assert report["ok"] is True
assert report["bundle_mode"] == "assets"
bundle_js = Path(report["media_bundle_js"]).read_text(encoding="utf-8")
payload = json.loads(bundle_js.removeprefix("window.__DSTACK_MEDIA__ = ").rstrip(";\\n"))
assert payload["bundleMode"] == "assets"
pbr = payload["pbr"]["travertine"]
assert pbr["albedo"].startswith("assets/pbr/") and (proj / pbr["albedo"]).is_file()
assert (proj / pbr["normal"]).is_file()
assert (proj / pbr["roughness"]).is_file()
assert payload["domes"]["atelier"].startswith("assets/domes/") and (proj / payload["domes"]["atelier"]).is_file()
plate = payload["plates"]["keyhole"]
assert plate["albedo"].startswith("assets/plates/") and (proj / plate["albedo"]).is_file()
assert plate["ao"].startswith("assets/plates/") and plate["ao"].endswith("_ao.png") and (proj / plate["ao"]).is_file()

perc_dir = proj / "assets" / "pbr_perc"
perc_res = dstack_media._build_pbr_from_perception(
    [str(proj / "assets" / "swatches" / "travertine.png")],
    perc_dir,
    size=128,
    backend="local",
)
assert perc_res["ok"] is True
assert (perc_dir / "travertine_ao.png").is_file()
assert (perc_dir / "travertine_normal.png").is_file()
assert (perc_dir / "travertine_depth.png").is_file()
assert (perc_dir / "travertine_roughness.png").is_file()
assert (perc_dir / "travertine_albedo.webp").is_file()

engine_js = Path({str(ROOT / 'skills' / 'dstack' / 'runtime' / 'cinema_engine.js')!r}).read_text(encoding="utf-8")
cinema_py = Path({str(SCRIPTS_DIR / 'dstack_cinema.py')!r}).read_text(encoding="utf-8")
for marker in ("AgXToneMapping", "GTAOPass", "BokehPass", "setWorldEnvironmentFromDome", "aoMap"):
    assert marker in engine_js, f"Missing {{marker}} in cinema_engine.js"
assert "RoundedBoxGeometry" in cinema_py
print(json.dumps({{"ok": True, "plate_ao": plate["ao"], "bundle_mode": payload["bundleMode"]}}))
"""
        out = _run_py(code)
        self.assertTrue(out["ok"])
        self.assertEqual(out["bundle_mode"], "assets")


class PatchTransactionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.enterContext(patch.object(sys, "path", [str(SCRIPTS_DIR), *sys.path]))
        import dstack_patchloop

        self.loop = dstack_patchloop
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.proj = self.root / "project"
        (self.proj / "scenes").mkdir(parents=True)
        self.tokens = self.proj / "tokens.json"
        self.tokens.write_text('{"--world-exposure": "1"}\n')
        self.scene = self.proj / "scenes" / "one.js"
        self.scene.write_text("const grain = 0.1;\n")
        self.spec = self.proj / "media_spec.json"
        self.html = self.root / "output" / "deck.html"
        self.pj = self.root / "patch.json"
        self.token = {"kind": "token_patch", "token": "--world-exposure", "old_value": "1", "new_value": "2"}
        self.hunk = {"kind": "code_hunk", "file": "scenes/one.js", "old_snippet": "0.1", "new_snippet": "0.2"}
        self.media = {"kind": "media_regen", "asset_kind": "dome", "asset_name": "sky", "prompt": "Evening"}

    def apply(self, *edits, **kwargs):
        self.pj.write_text(json.dumps({"patches": edits}))
        return self.loop.apply_patch(self.pj, self.proj, **kwargs)

    def test_preflight_never_applies_a_valid_prefix(self) -> None:
        for edits, options in (
            ([self.hunk, {**self.token, "old_value": "0.9"}], {}),
            ([self.hunk, None], {}),
            ([self.hunk, {**self.media, "asset_name": "../sky"}], {}),
            ([self.hunk, self.media], {"run_media_regen": True}),
            ([self.hunk], {"qa_dir": self.root / "qa"}),
            ([self.hunk], {"verify_html": self.scene}),
            ([self.token], {"verify_html": self.scene}),
            ([self.token], {"verify_html": self.html, "qa_dir": self.scene}),
        ):
            with self.subTest(edits=edits, options=options):
                report = self.apply(*edits, **options)
                self.assertFalse(report["ok"])
                self.assertEqual(report["applied_count"], 0)
                self.assertEqual(self.scene.read_text(), "const grain = 0.1;\n")
                self.assertFalse((self.proj / ".dstack_patch_backups").exists())

    def test_critique_rejects_unselected_file_and_untrusted_symlink(self) -> None:
        from PIL import Image

        render = self.root / "frame.png"
        Image.new("RGB", (100, 100), "gray").save(render)
        for edits, verdict in (([self.hunk], "REJECTED_ALL"), ([self.token, self.hunk], "REJECTED_PARTIAL")):
            with patch.object(self.loop, "_call_gemini_patch_critic", return_value={"patches": edits}):
                report = self.loop.critique_patch(
                    render, self.proj, target_files=["tokens.json"], backend="gemini", out_json=self.pj
                )
            self.assertFalse(report["ok"])
            self.assertEqual(report["verdict"], verdict)
            self.assertFalse(self.loop.apply_patch(self.pj, self.proj)["ok"])
            self.assertEqual(self.tokens.read_text(), '{"--world-exposure": "1"}\n')
        with self.assertRaisesRegex(ValueError, "separate file"):
            self.loop.critique_patch(render, self.proj, out_json=self.tokens)
        (self.proj / "scenes/linked.js").symlink_to(self.pj)
        with self.assertRaisesRegex(ValueError, "escapes project_dir"):
            self.loop.critique_patch(render, self.proj)

    def test_verbatim_hunks_and_diffs_preserve_line_endings(self) -> None:
        self.scene.write_bytes(b"// one\r\nconst grain = 0.1;")
        preview = self.apply(self.hunk, dry_run=True)
        self.assertIn("-const grain = 0.1;\n\\ No newline at end of file\n+const grain = 0.2;", preview["unified_diff"])
        self.assertEqual(self.apply(self.hunk)["unified_diff"], preview["unified_diff"])
        self.assertEqual(self.scene.read_bytes(), b"// one\r\nconst grain = 0.2;")
        self.scene.write_text("aaa")
        self.assertFalse(self.apply({**self.hunk, "old_snippet": "aa"})["ok"])

    def test_write_error_restores_earlier_files_and_preserves_user_tmp(self) -> None:
        sibling = self.tokens.with_suffix(".json.tmp")
        sibling.write_text("keep")
        original = self.loop.os.replace

        def fail_second(src, dst):
            if dst == self.scene:
                raise OSError("disk full")
            original(src, dst)

        with patch.object(self.loop.os, "replace", fail_second):
            report = self.apply(self.token, self.hunk)
        self.assertIn("disk full", report["error"])
        self.assertTrue(report["rolled_back"])
        self.assertEqual(self.tokens.read_text(), '{"--world-exposure": "1"}\n')
        self.assertEqual(sibling.read_text(), "keep")

    def test_media_is_explicit_and_errors_restore_the_spec_and_sources(self) -> None:
        self.spec.write_text('{"domes": {"sky":"Noon"}}')
        pending = self.apply(self.media)
        self.assertEqual(pending["pending_media"], [{"section": "domes", "name": "sky"}])
        self.assertEqual(pending["applied_count"], 0)
        for result in (RuntimeError("offline"), {"ok": False, "errors": ["offline"]}):
            with self.subTest(result=result), patch("dstack_media.build_world_media_kit", side_effect=[result]):
                report = self.apply(self.token, self.media, run_media_regen=True)
                self.assertTrue(report["rolled_back"])
                self.assertIn("offline", report["error"])
                self.assertEqual(self.spec.read_text(), '{"domes": {"sky":"Noon"}}')
                self.assertEqual(self.tokens.read_text(), '{"--world-exposure": "1"}\n')

    def test_failed_bundle_checks_status_and_respects_keep_edits(self) -> None:
        self.html.parent.mkdir()
        self.html.write_text("last good")

        def fail_bundle(project, output):
            output.write_text("bad build")
            return {"ok": False, "error": "cannot build"}

        with patch("dstack_cinema.cinema_bundle", fail_bundle):
            first = self.apply(self.hunk, verify_html=self.html)
            self.assertFalse(first["ok"])
            self.assertTrue(first["rolled_back"])
            self.assertEqual(first["changed_files"], [])
            self.assertEqual(self.html.read_text(), "last good")
            second = self.apply(self.hunk, verify_html=self.html, rollback_on_fail=False)
            self.assertFalse(second["ok"])
            self.assertFalse(second["rolled_back"])
            self.assertNotEqual(first["backup_dir"], second["backup_dir"])
            self.assertEqual(self.scene.read_text(), "const grain = 0.2;\n")
            self.assertEqual(self.html.read_text(), "bad build")

    def test_failed_qa_removes_new_html_and_restores_generated_and_published_assets(self) -> None:
        spec = '{"bundle_mode":"assets","domes":{"sky":{"prompt":"Noon","size":[128,64]}}}'
        self.spec.write_text(spec)
        dome = self.proj / "assets/domes/sky.webp"
        published = self.html.parent / "assets/domes/sky.webp"
        for path in (dome, published):
            path.parent.mkdir(parents=True)
            path.write_bytes(b"previous")
        bundle = self.proj / "media_bundle.js"
        bundle.write_text("original")
        with patch("dstack_cinema.cinema_qa", return_value={"ok": False, "flat_frames": ["one"]}) as qa:
            report = self.apply(
                self.token, self.media, run_media_regen=True, verify_html=self.html, qa_dir=self.root / "qa"
            )
        qa.assert_called_once_with(self.html, self.root / "qa")
        self.assertTrue(report["verification"]["bundle"]["ok"])
        self.assertFalse(report["ok"])
        self.assertTrue(report["rolled_back"])
        self.assertEqual(report["applied_count"], 0)
        self.assertFalse(self.html.exists())
        self.assertEqual(self.spec.read_text(), spec)
        self.assertEqual(bundle.read_text(), "original")
        self.assertFalse((self.proj / "assets/world_media_manifest.json").exists())
        self.assertEqual(dome.read_bytes(), b"previous")
        self.assertEqual(published.read_bytes(), b"previous")
