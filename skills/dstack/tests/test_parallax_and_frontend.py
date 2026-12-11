#!/usr/bin/env python3
"""Tests for dstack v7.2.0 DemoLab-inspired 2.5D parallax story & frontend craft discipline."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

SKILL_DIR = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = SKILL_DIR / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import dstack_bridges
import dstack_cli
import dstack_product


def _make_png(path: Path, color: tuple[int, int, int, int], *, rgba: bool = False) -> Path:
    mode = "RGBA" if rgba else "RGB"
    im = Image.new(mode, (320, 180), color if rgba else color[:3])
    if rgba:
        ImageDraw.Draw(im).rectangle((80, 40, 240, 180), fill=(26, 33, 47, 255))
    im.save(path, format="PNG")
    return path


class ParallaxAndFrontendCraftTests(unittest.TestCase):
    def test_sandwich_parallax_story_zero_chrome_and_clip_wipes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bg1 = _make_png(root / "s1_bg.png", (42, 68, 96, 255))
            mid1 = _make_png(root / "s1_mid.png", (0, 0, 0, 0), rgba=True)
            bg2 = _make_png(root / "s2_bg.png", (160, 152, 140, 255))
            spec = {
                "title": "ATELIER V72",
                "brand": "DSTACK",
                "scenes": [
                    {"id": "cover", "title": "ATELIER V72", "subtitle": "Tactile world study", "z_scene": str(bg1), "z_mid": str(mid1)},
                    {"id": "craft", "title": "Seed Beadwork", "body": "Hard 45deg Mediterranean sun.", "z_scene": str(bg2), "copy_pocket": "bottom-left", "wipe_direction": "left"},
                ],
            }
            spec_p = root / "scenes.json"
            spec_p.write_text(json.dumps(spec), encoding="utf-8")
            out_html = root / "story.html"

            rc = dstack_cli.main(["sandwich", "--scenes-json", str(spec_p), "--out", str(out_html)])
            self.assertEqual(rc, 0)
            self.assertTrue(out_html.is_file())
            html_txt = out_html.read_text(encoding="utf-8")
            self.assertIn('<header class="corner-chrome" id="chrome" inert>', html_txt)
            self.assertIn('class="cover-h1">ATELIER V72</h1>', html_txt)
            self.assertIn("clipPath", html_txt)
            self.assertIn("window.renderAt", html_txt)
            self.assertNotIn("https://", html_txt)

    def test_audit_frontend_craft_three_size_and_floor(self) -> None:
        ok_res = dstack_product.audit_frontend_craft(
            [14, 16, 28],
            font_families=["Inter", "Newsreader"],
            above_fold_min_px=14.0,
            uses_tabular_nums=True,
            has_50_50_split_hero=False,
        )
        self.assertTrue(ok_res["ok"], ok_res)

        bad_res = dstack_product.audit_frontend_craft(
            [12, 14, 16, 20, 24],
            font_families=["Inter", "Newsreader", "JetBrains Mono"],
            above_fold_min_px=11.0,
            has_50_50_split_hero=True,
        )
        self.assertFalse(bad_res["ok"])
        rules = {v["rule"] for v in bad_res["violations"]}
        self.assertIn("F1-three-size-body", rules)
        self.assertIn("F1-two-font-families", rules)
        self.assertIn("F1-above-fold-floor", rules)
        self.assertIn("F1-no-50-50-split-hero", rules)


if __name__ == "__main__":
    unittest.main()
