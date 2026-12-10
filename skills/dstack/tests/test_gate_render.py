"""Regression tests for render validity and advisory quality routing."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import dstack_cli
import dstack_darkroom
import dstack_tooling


class RenderGate(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.genome = root / "genome.json"
        self.genome.write_text('{"id":"test","preset":"editorial"}')
        self.html = root / "index.html"
        self.html.write_text("<main>Test</main>")
        self.png = root / "capture.png"
        im = Image.new("RGB", (200, 120), "#f4f1ea")
        ImageDraw.Draw(im).rectangle((52, 30, 89, 75), fill="#21344a")
        im.save(self.png)
        self.dom = {
            "ok": True, "console_errors": [], "page_errors": [], "overflow_ok": True,
            "overflow_x_px": 0, "overflow_y_px": 0, "out_of_bounds_count": 0,
            "out_of_bounds": [], "overlap_count": 0, "overlaps": [], "leaf_text_count": 0,
        }
        self.capture = self.enterContext(patch.object(dstack_tooling, "run_dom_audit", return_value=self.dom))

    def execute(self, *options):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = dstack_cli.main(["gate-render", str(self.html), "--out-png", str(self.png),
                                    "--genome", str(self.genome), "--viewport", "200x120", "--backend", "local", *options])
        return code, json.loads(output.getvalue())

    def test_mobile_only_error_overrules_cleared_jury(self):
        # A valid desktop screenshot with a mobile-only runtime failure.
        self.dom["ok"] = False
        self.dom["responsive_viewports"] = []
        for i, vp in enumerate(dstack_tooling.RESPONSIVE_VIEWPORTS):
            self.dom["responsive_viewports"].append({
                "viewport": list(vp), "ok": i != 2, "console_errors": [], "page_errors": ["mobile crash"] if i == 2 else [],
                "has_visual_surface": True, "leaf_text_count": 0, "out_of_bounds_count": 0, "overflow_x_px": 0,
                "overlap_count": 0, "out_png": str(self.png),
            })
        with Image.open(self.png) as im:
            im.resize(dstack_tooling.RESPONSIVE_VIEWPORTS[0]).save(self.png)
        code, result = self.execute("--responsive")
        self.assertEqual((code, result["disposition"]), (1, "repair_render"))
        self.assertFalse(result["mechanical_ok"])
        self.assertFalse(result["render_ok"])
        self.assertFalse(result["ok"])
        self.assertEqual(result["jury"]["route"], "SHIP_APPROVED")
        self.assertTrue(result["jury"]["advisory"])
        self.assertEqual(result["dom"]["responsive_viewports"][2]["page_errors"], ["mobile crash"])

    def test_advisory_route_does_not_fail_successful_render(self):
        code, passed = self.execute()
        self.assertEqual((code, passed["disposition"]), (0, "render_passed"))
        with patch.object(dstack_darkroom, "calibrate_jury", return_value={
            "route": "HUMAN_TASTE_PINUP", "backend": "local", "mean_confidence": 0.5,
            "reason": "Review primary screenshot", "answers": {}, "taste": None,
        }):
            code, review = self.execute()
        self.assertEqual((code, review["disposition"]), (0, "review_quality"))
        self.assertTrue(review["render_ok"])
        self.assertEqual(review["jury"]["viewport"], [200, 120])

    def test_manifold_scored_once_and_existing_taste_fields_preserved(self):
        manifold = self.genome.with_name("taste.json")
        dstack_darkroom.taste_add(manifold, self.png, pole="positive", backend="local")
        with patch.object(dstack_darkroom, "taste_score", wraps=dstack_darkroom.taste_score) as score:
            code, result = self.execute("--manifold", str(manifold))
        self.assertEqual(code, 0)
        score.assert_called_once_with(manifold, self.png, backend="local")
        standalone = dstack_darkroom.calibrate_jury(self.png, manifold_path=manifold, backend="local")
        self.assertIn("tension_ridge", standalone["taste"])
        self.assertEqual(result["taste"], {k: standalone["taste"][k] for k in
                                         ("taste_pull", "in_slop_basin", "backend")})
        self.assertEqual(result["taste"]["backend"], "local-perceptual-64d")
        self.assertIsNone(dstack_darkroom.calibrate_jury(self.png, backend="local")["taste"])

    def test_explicit_missing_manifold_fails_before_rendering(self):
        with self.assertRaisesRegex(FileNotFoundError, "Taste manifold"):
            dstack_tooling.gate_render(self.html, self.png, self.genome,
                                       manifold_path=self.genome.with_name("missing.json"))
        self.capture.assert_not_called()
