#!/usr/bin/env python3
"""Tests for offline world-media generation and scoped revisions across Playable 3D Worlds."""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageChops

SKILL_DIR = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = SKILL_DIR / "scripts"
CLI = SCRIPTS_DIR / "dstack_cli.py"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import dstack_cinema
import dstack_media
import dstack_pinup
import dstack_revision

requires_browser = unittest.skipUnless(importlib.util.find_spec("playwright"), "needs Playwright and Chromium")


class WorldMediaAnd3DScopedRevisionTests(unittest.TestCase):
    def test_world_media_defaults_to_offline_local_without_genai_imports(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "world_proj"
            spec = {
                "pbr_size": 128,
                "swatches": {
                    "limestone": "honed warm Jura limestone",
                    "brass": "brushed horological brass",
                },
                "domes": {
                    "atelier": "sunlit north-window studio interior",
                },
                "audio": {
                    "atelier_loop": "quiet acoustic marimba ambient loop",
                },
            }
            with patch.object(
                dstack_media,
                "_get_genai_client",
                side_effect=AssertionError("offline local backend must never instantiate google.genai"),
            ):
                report = dstack_media.build_world_media_kit(proj, spec, backend="local")

            self.assertTrue(report["ok"])
            self.assertEqual(report["backend"], "local")
            self.assertEqual(report["provider"], "local-deterministic")
            self.assertEqual(len(report["style_bible"]["sha256"]), 64)
            self.assertIn("atelier", report["domes"])
            self.assertTrue(report["domes"]["atelier"]["seamless_v2"])
            self.assertIn("atelier_loop", report["audio"])
            media_js = Path(report["media_bundle_js"])
            self.assertTrue(media_js.is_file())
            txt = media_js.read_text(encoding="utf-8")
            self.assertTrue(txt.startswith("window.__DSTACK_MEDIA__ = "))
            self.assertIn('"limestone"', txt)
            self.assertIn('"brass"', txt)
            self.assertIn('"atelier"', txt)

    @requires_browser
    def test_3d_world_blind_pinup_and_scoped_series_revision_end_to_end(self) -> None:
        from playwright.sync_api import sync_playwright

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Scaffold two 3D World series episodes + two distinct 3D lighting/typography directions
            dir_daylight = root / "src_daylight"
            dir_amber = root / "src_amber"
            dstack_cinema.cinema_scaffold(
                dir_daylight,
                title="World 01",
                scenes=[{"id": "calib", "title": "01 · Calibration World", "enterWith": "fade"}],
            )
            dstack_cinema.cinema_scaffold(
                dir_amber,
                title="World 01 Amber",
                scenes=[{"id": "calib", "title": "01 · Calibration World", "enterWith": "fade"}],
            )
            (dir_daylight / "tokens.json").write_text(
                json.dumps(
                    {
                        "--world-fov-scale": "1",
                        "--world-zoom-default": "1",
                        "--world-exposure": "1.02",
                        "--world-sun-intensity": "1",
                        "--world-env-intensity": "1",
                        "--world-cyclorama-opacity": "0.24",
                        "--world-pbr-normal-scale": "1",
                        "--pin-card-bg": "#fcfaf5",
                        "--pin-card-ink": "#15181f",
                        "--pin-accent": "#2b5cff",
                        "--pin-title-size": "16.5px",
                    }
                ),
                encoding="utf-8",
            )
            (dir_amber / "tokens.json").write_text(
                json.dumps(
                    {
                        "--world-fov-scale": "1.22",
                        "--world-zoom-default": "0.78",
                        "--world-exposure": "1.45",
                        "--world-sun-intensity": "1.85",
                        "--world-env-intensity": "1.35",
                        "--world-cyclorama-opacity": "0.38",
                        "--world-pbr-normal-scale": "1.4",
                        "--pin-card-bg": "#191c24",
                        "--pin-card-ink": "#f6f3ec",
                        "--pin-accent": "#d97706",
                        "--pin-title-size": "19px",
                    }
                ),
                encoding="utf-8",
            )

            project_dir = root / "series_project"
            project_dir.mkdir()
            ep1_html = project_dir / "episode1.html"
            ep2_html = project_dir / "episode2.html"
            ref_amber_html = project_dir / "ref_amber.html"
            dstack_cinema.cinema_bundle(dir_daylight, ep1_html, title="Episode 1")
            dstack_cinema.cinema_bundle(dir_daylight, ep2_html, title="Episode 2")
            dstack_cinema.cinema_bundle(dir_amber, ref_amber_html, title="Amber Reference")

            manifest = project_dir / "project.json"
            manifest.write_text(
                json.dumps(
                    {
                        "webgl_proof": True,
                        "proof_viewport": [420, 280],
                        "properties": {
                            "geometry": ["--world-fov-scale", "--world-zoom-default"],
                            "light": [
                                "--world-exposure",
                                "--world-sun-intensity",
                                "--world-env-intensity",
                                "--world-cyclorama-opacity",
                                "--world-pbr-normal-scale",
                            ],
                            "typography": [
                                "--pin-card-bg",
                                "--pin-card-ink",
                                "--pin-accent",
                                "--pin-title-size",
                            ],
                        },
                        "directions": {
                            "Daylight": {"source": "episode1.html"},
                            "Amber": {"source": "ref_amber.html"},
                        },
                        "assets": {
                            "ep1": {"source": "episode1.html", "series": "agents-3d", "locks": ["geometry"]},
                            "ep2": {"source": "episode2.html", "series": "agents-3d", "locks": ["geometry"]},
                        },
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )

            review_dir = root / "review"
            pinup_html = review_dir / "pinup.html"
            key_json = review_dir / "private" / "key.json"
            sheet = dstack_pinup.capture_sheet(
                manifest,
                pinup_html,
                blind=True,
                seed=7,
                key_out=key_json,
                title="3D World Direction Pin-Up",
            )
            self.assertTrue(sheet["ok"])
            self.assertTrue(pinup_html.is_file())
            key_data = json.loads(key_json.read_text(encoding="utf-8"))
            amber_slot = next(slot for slot, meta in key_data["candidates"].items() if meta["label"] == "Amber")
            daylight_slot = next(slot for slot, meta in key_data["candidates"].items() if meta["label"] == "Daylight")

            verdict = review_dir / "verdict.json"
            verdict.write_text(
                json.dumps(
                    {
                        "mode": "blind",
                        "review_id": key_data["review_id"],
                        "project_snapshot": key_data["project_snapshot"],
                        "prefer": daylight_slot,
                        "scope": "series",
                        "graft": {"light": amber_slot, "typography": amber_slot},
                        "locks": ["geometry"],
                        "notes": "Keep Daylight camera framing, graft Amber raking light and dark slate callout cards across the series.",
                    }
                ),
                encoding="utf-8",
            )

            proposal = dstack_revision.propose_revision(manifest, "ep1", verdict, review_dir, key=key_json)
            self.assertTrue(proposal["ok"])
            self.assertEqual(set(proposal["previews"]), {"ep1", "ep2"})
            self.assertEqual(proposal["changes"]["ep1"]["--world-exposure"]["after"], "1.45")
            self.assertEqual(proposal["changes"]["ep2"]["--pin-accent"]["after"], "#d97706")
            self.assertNotIn("--world-fov-scale", proposal["changes"]["ep1"])

            # Verify live 3D WebGL pixels actually change between original Daylight ep1 and revised candidate!
            cand_ep1 = Path(proposal["previews"]["ep1"])
            with sync_playwright() as pw:
                browser = pw.chromium.launch(
                    args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"]
                )
                shots = []
                for html_file in (ep1_html, cand_ep1):
                    page = browser.new_page(viewport={"width": 420, "height": 280}, reduced_motion="reduce")
                    page.goto(f"{html_file.as_uri()}?freeze=1")
                    page.wait_for_function("window.__DSTACK_READY__ === true", timeout=15000)
                    caps = page.evaluate("window.deck.worldCapabilities()")
                    shots.append((caps, Image.open(BytesIO(page.screenshot(animations="disabled"))).convert("RGB")))
                    page.close()
                browser.close()

            self.assertAlmostEqual(shots[0][0]["tokens"]["exposure"], 1.02, places=2)
            self.assertAlmostEqual(shots[1][0]["tokens"]["exposure"], 1.45, places=2)
            self.assertIsNotNone(ImageChops.difference(shots[0][1], shots[1][1]).getbbox())

            # Accept and undo across the 3D series
            cid = proposal["candidate_id"]
            acc = dstack_revision.accept_revision(review_dir, cid)
            self.assertEqual(acc["status"], "accepted")
            state = json.loads((review_dir / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(state["assets"], {"ep1": cid, "ep2": cid})

            undone = dstack_revision.undo_revision(review_dir, cid)
            self.assertEqual(undone["status"], "undone")
            state_after = json.loads((review_dir / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(state_after["assets"], {})


if __name__ == "__main__":
    unittest.main()
