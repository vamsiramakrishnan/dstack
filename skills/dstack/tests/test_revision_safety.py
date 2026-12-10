"""Revision transport fixtures. No live model calls."""

import base64
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import dstack_cli
import dstack_darkroom as darkroom


def image_response(image, fmt="PNG"):
    buf = io.BytesIO()
    image.save(buf, format=fmt)
    content = {"type": "image", "mime_type": f"image/{fmt.lower()}", "data": base64.b64encode(buf.getvalue()).decode()}
    return {"steps": [{"type": "model_output", "content": [content]}]}, 0.01


class TestRevisionSafety(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.src = self.root / "render.png"
        self.out = self.root / "approved.png"
        self.regions = self.root / "regions.json"
        self.original = Image.new("RGB", (96, 96), "#eeeae0")
        self.original.paste("#1b1816", (24, 20, 68, 72))
        self.original.save(self.src)
        self.original.save(self.out)
        self.previous = self.out.read_bytes()

    def submit(self, image, *flags, destination=None):
        output = io.StringIO()
        error = io.StringIO()
        with (patch.dict(os.environ, {"GEMINI_API_KEY": "offline-test"}),
              patch.object(darkroom, "_nb3_interactions_post", return_value=image_response(image)) as transport,
              redirect_stderr(error), redirect_stdout(output)):
            status = dstack_cli.main(["rebake", str(self.src), "--out", str(destination or self.out),
                                      "--jury-backend", "local", *flags])
        self.assertFalse(any(self.root.glob(".dstack-rebake-*")))
        return status, json.loads(output.getvalue()) if output.getvalue() else {}, transport

    def test_whole_image_change_refused_and_result_matches_pixel_diff(self):
        Image.new("RGB", (96, 96), "black").save(self.src)
        changed = Image.new("RGB", (96, 96), "white")
        status, report, _ = self.submit(changed)
        self.assertEqual(status, 1)
        self.assertEqual(report["changed_pixel_pct"], 100)
        self.assertEqual(report["locked_pixel_pct"], 0)
        self.assertFalse(report["promoted"])
        self.assertIsNone(report["jury_after"])
        self.assertEqual(self.out.read_bytes(), self.previous)

    def test_size_mismatch_and_noop_and_invalid_image_leave_source_in_place(self):
        for image, rule in ((Image.new("RGB", (48, 48)), "T0-parity-dimensions"),
                            (self.original, "T0-work-happened")):
            with self.subTest(rule=rule):
                status, report, _ = self.submit(image, destination=self.src)
                self.assertEqual(status, 1)
                self.assertIn(rule, [v["rule"] for v in report["violations"]])
                self.assertEqual(self.src.read_bytes(), self.previous)
        self.assertEqual(self.submit(self.original, "--heatmap", str(self.src))[0], 2)
        self.assertEqual(self.src.read_bytes(), self.previous)
        response, latency = image_response(self.original)
        response["steps"][0]["content"][0]["data"] = base64.b64encode(b"invalid").decode()
        with (patch.dict(os.environ, {"GEMINI_API_KEY": "offline-test"}),
              patch.object(darkroom, "_nb3_interactions_post", return_value=(response, latency)),
              self.assertRaises(OSError)):
            darkroom.rebake_physics(self.src, self.src)
        self.assertEqual(self.src.read_bytes(), self.previous)

    def test_deterministic_tier0_blocks_a_small_hygiene_failure(self):
        Image.new("RGB", (96, 96), "#eeeeee").save(self.src)
        image = Image.new("RGB", (96, 96), "#eeeeee")
        image.paste("#e0e0e0", (0, 0, 8, 8))
        status, report, _ = self.submit(image)
        self.assertEqual(status, 1)
        self.assertIn("revision-tier0", [v["rule"] for v in report["violations"]])
        self.assertEqual(self.out.read_bytes(), self.previous)

    def test_alpha_drift_cannot_hide_against_the_comparison_background(self):
        source = Image.new("RGBA", (96, 96), (245, 244, 240, 255))
        source.paste((10, 10, 10, 255), (36, 24, 65, 72))
        source.save(self.src)
        changed = source.copy()
        changed.paste((245, 244, 240, 0), (0, 0, 35, 96))
        changed.paste((20, 20, 20, 255), (39, 34, 45, 40))
        status, report, _ = self.submit(changed)
        self.assertEqual(status, 1)
        self.assertLess(report["changed_pixel_pct"], 15)
        self.assertIn("alpha", [r["kind"] for r in report["region_checks"] if not r["ok"]])
        self.assertEqual(self.out.read_bytes(), self.previous)

    def test_jpeg_promotion_and_stale_source(self):
        candidate = self.original.copy()
        candidate.paste("#98938a", (22, 72, 66, 78))
        output = self.root / "hero.jpg"
        with (patch.dict(os.environ, {"GEMINI_API_KEY": "offline-test"}),
              patch.object(darkroom, "_nb3_interactions_post", return_value=image_response(candidate, "JPEG"))):
            report = darkroom.rebake_physics(self.src, output, jury_backend="local")
        self.assertTrue(report["promoted"], report)
        with Image.open(output) as im:
            self.assertEqual(im.format, "JPEG")

        def edit_source_during_generation(*args, **kwargs):
            Image.new("RGB", self.original.size, "violet").save(self.src)
            return image_response(candidate)

        with (patch.dict(os.environ, {"GEMINI_API_KEY": "offline-test"}),
              patch.object(darkroom, "_nb3_interactions_post", side_effect=edit_source_during_generation)):
            report = darkroom.rebake_physics(self.src, self.src, jury_backend="local")
        self.assertFalse(report["promoted"])
        self.assertEqual(report["violations"][0]["rule"], "revision-stale-source")
        with Image.open(self.src) as im:
            self.assertEqual(im.getpixel((0, 0)), (238, 130, 238))

    def test_locked_label_and_unlisted_pixels_and_in_place_shadow(self):
        self.regions.write_text(json.dumps({
            "editable": [{"name": "material", "box": [24, 20, 68, 60]}],
            "protected": [{"name": "logo", "box": [27, 30, 42, 40]}],
            "shadow": [{"name": "contact", "box": [20, 72, 75, 80]}],
        }))
        for point, rule in (((29, 32), "protected"), ((3, 3), "outside")):
            changed = self.original.copy().convert("RGBA")
            changed.putpixel(point, (40, 120, 254, 160))
            status, report, _ = self.submit(changed, "--regions", str(self.regions))
            self.assertEqual(status, 1)
            self.assertIn(rule, [r["kind"] for r in report["region_checks"] if not r["ok"]])
            self.assertEqual(self.out.read_bytes(), self.previous)
        candidate = self.original.copy()
        candidate.paste("#8a8580", (27, 72, 42, 77))
        status, report, _ = self.submit(candidate, "--regions", str(self.regions), destination=self.src)
        self.assertEqual(status, 0, report)
        self.assertTrue(report["promoted"])
        with Image.open(self.src) as published:
            self.assertEqual(published.tobytes(), candidate.tobytes())

    def test_invalid_regions_rejected_before_transport(self):
        self.regions.write_text('{"protected":[{"name":"logo","box":[-1,0,2,3]}]}')
        status, _, transport = self.submit(self.original, "--regions", str(self.regions))
        self.assertEqual(status, 2)
        transport.assert_not_called()
        self.assertEqual(self.out.read_bytes(), self.previous)


class TestContextualJury(unittest.TestCase):
    def test_live_routing_honors_tier0_and_uncertainty(self):
        with tempfile.TemporaryDirectory() as directory:
            plate = Path(directory) / "hero.png"
            image = Image.new("RGB", (128, 128), "#eeeae0")
            image.paste("#191716", (44, 34, 86, 94))
            image.save(plate)
            client = Mock()
            questions = darkroom._build_jury_questions("editorial", None)
            answers = {key: SimpleNamespace(noul=0.95, confidence=0.94) for key in questions}
            client.decisions.create.return_value = SimpleNamespace(answers=answers)
            google = SimpleNamespace(genai=SimpleNamespace(Client=lambda **kw: client))
            with patch.dict(sys.modules, {"google": google}), patch.dict(os.environ, {"GEMINI_API_KEY": "fixture"}):
                def route():
                    return darkroom.calibrate_jury(plate, backend="gemini")["route"]
                self.assertEqual(route(), "SHIP_APPROVED")
                answers["optical_cohesion"] = SimpleNamespace(noul=0.1, confidence=0.4)
                self.assertEqual(route(), "HUMAN_TASTE_PINUP")
                answers["optical_cohesion"] = SimpleNamespace(noul=0.1, confidence=0.95)
                self.assertEqual(route(), "ROUND_TRIP_RELIGHT")
                for answer in answers.values():
                    answer.noul, answer.confidence = 0.95, 0.75
                self.assertEqual(route(), "HUMAN_TASTE_PINUP")
                Image.new("RGB", image.size, "#777777").save(plate)
                self.assertEqual(route(), "AUTO_FIX_HTML")

    def test_approved_project_palette_and_conflicting_negative_reference(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            plate = root / "brand.png"
            anchors = root / "references.json"
            image = Image.new("RGB", (96, 96), (255, 0, 222))
            image.paste((0, 255, 255), (24, 20, 68, 72))
            image.save(plate)
            darkroom.taste_add(anchors, plate, label="event brand", backend="local")
            score = darkroom.taste_score(anchors, plate, backend="local")
            self.assertTrue(score["color_warning"])
            self.assertEqual(score["palette_reference"], "event brand")
            self.assertFalse(score["in_slop_basin"])
            darkroom.taste_add(anchors, plate, pole="negative", label="rejected direction", backend="local")
            self.assertTrue(darkroom.taste_score(anchors, plate, backend="local")["in_slop_basin"])


if __name__ == "__main__":
    unittest.main()
