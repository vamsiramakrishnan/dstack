#!/usr/bin/env python3
"""Unit tests for Image-First Web Transmutation (dream-web & transmute-web)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import dstack_darkroom  # noqa: E402
import dstack_revision  # noqa: E402
import dstack_tooling  # noqa: E402
import dstack_transmute  # noqa: E402


def _make_sample_run_data() -> dict:
    return {
        "title": "Saturday Morning Run",
        "subtitle": "Dec 6, 07:14 · Riverside Loop",
        "metrics": [
            {"label": "Distance", "value": "12.4 km", "group": "primary"},
            {"label": "Elapsed", "value": "58:21", "group": "primary"},
            {"label": "Avg Pace", "value": "4:42 /km", "group": "primary"},
            {"label": "Elevation", "value": "186 m", "group": "secondary"},
            {"label": "Avg HR", "value": "151 bpm", "group": "secondary"},
            {"label": "Cadence", "value": "174 spm", "group": "secondary"},
        ],
    }


def _make_synthetic_study(path: Path, *, paper: tuple[int, int, int], accent: tuple[int, int, int]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    im = Image.new("RGB", (640, 360), paper)
    draw = ImageDraw.Draw(im)
    draw.polygon([(90, 90), (270, 62), (340, 145), (300, 268), (128, 286), (72, 188)], fill=accent)
    draw.line([(120, 175), (210, 118), (285, 196), (175, 240), (120, 175)], fill=(250, 248, 244), width=5)
    im.save(path, format="PNG")
    return path


class TestImageFirstWebTransmutation(unittest.TestCase):
    def test_dream_web_offline_zero_network_and_blind_pinup(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "dreams"
            key_out = Path(tmp) / "blind_key.json"
            data = _make_sample_run_data()

            with patch.object(
                dstack_darkroom,
                "_nb3_interactions_post",
                side_effect=AssertionError("offline --backend local MUST NOT make Gemini HTTP calls"),
            ):
                res = dstack_transmute.dream_web_studies(
                    "Saturday Morning Run watercolor field atlas",
                    out_dir,
                    mode="operate",
                    data=data,
                    count=3,
                    backend="local",
                    blind=True,
                    seed=17,
                    key_out=key_out,
                )

            self.assertTrue(res["ok"])
            self.assertEqual(res["backend"], "local")
            self.assertEqual(res["provider"], "local-deterministic")
            self.assertEqual(len(res["studies"]), 3)
            for s in res["studies"]:
                self.assertTrue(Path(s["path"]).is_file(), s["path"])
            pinup = Path(res["pinup_html"])
            self.assertTrue(pinup.is_file())
            self.assertTrue(key_out.is_file())
            key_data = json.loads(key_out.read_text(encoding="utf-8"))
            self.assertTrue(key_data)
            pinup_text = pinup.read_text(encoding="utf-8")
            self.assertIn("CANDIDATE", pinup_text)

    def test_dream_web_and_transmute_web_cli_offline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            data_file = t / "data.json"
            data_file.write_text(json.dumps(_make_sample_run_data()), encoding="utf-8")
            dreams_dir = t / "cli_dreams"
            env = dict(os.environ)
            env.pop("GEMINI_API_KEY", None)
            env.pop("GOOGLE_API_KEY", None)
            env.pop("GEMINI_ACCESS_TOKEN", None)

            p1 = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "dstack_cli.py"),
                    "dream-web",
                    "Lakeside watercolor run log",
                    "--out-dir",
                    str(dreams_dir),
                    "--data",
                    str(data_file),
                    "--mode",
                    "operate",
                    "--count",
                    "3",
                    "--blind",
                ],
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(p1.returncode, 0, p1.stderr)
            d1 = json.loads(p1.stdout)
            self.assertTrue(d1["ok"])
            first_study = d1["studies"][0]["path"]

            transmute_dir = t / "cli_transmute"
            p2 = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "dstack_cli.py"),
                    "transmute-web",
                    first_study,
                    "--out-dir",
                    str(transmute_dir),
                    "--data",
                    str(data_file),
                    "--mode",
                    "operate",
                ],
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(p2.returncode, 0, p2.stderr)
            d2 = json.loads(p2.stdout)
            self.assertTrue(d2["ok"])
            self.assertTrue(Path(d2["css_path"]).is_file())
            self.assertTrue(Path(d2["scaffold_html"]).is_file())

    def test_transmute_wcag_masks_and_scoped_revision_cycle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            data = _make_sample_run_data()

            study_a = _make_synthetic_study(t / "study_a.png", paper=(246, 241, 231), accent=(46, 111, 94))
            study_b = _make_synthetic_study(t / "study_b.png", paper=(239, 236, 228), accent=(184, 74, 50))

            res_a = dstack_transmute.transmute_web_study(study_a, t / "out_a", data=data, mode="operate", backend="local")
            res_b = dstack_transmute.transmute_web_study(study_b, t / "out_b", data=data, mode="operate", backend="local")

            for res in (res_a, res_b):
                c = res["contrast"]
                self.assertGreaterEqual(c["wcag_ink_ratio"], 4.5, c)
                self.assertGreaterEqual(c["wcag_muted_ratio"], 4.5, c)
                self.assertGreaterEqual(c["wcag_accent_ratio"], 4.5, c)

            scaffold_a = Path(res_a["scaffold_html"]).read_text(encoding="utf-8")
            scaffold_b = Path(res_b["scaffold_html"]).read_text(encoding="utf-8")

            # Verify zero CDN + Modern Web Guidance masking contracts
            self.assertNotIn("https://", scaffold_a)
            self.assertIn('<style id="dstack-tokens">', scaffold_a)
            self.assertIn('maskContentUnits="objectBoundingBox"', scaffold_a)
            self.assertIn('id="dstack-card-notch"', scaffold_a)
            self.assertIn("-webkit-mask-image:", scaffold_a)
            self.assertIn("mask-image:", scaffold_a)
            self.assertIn("@supports", scaffold_a)
            self.assertIn("dstack-shaped-card", scaffold_a)
            self.assertIn("dstack-card-body", scaffold_a)
            self.assertIn("dstack-card-accent", scaffold_a)

            # Set up a portable scoped-revision project using the two transmuted scaffolds
            proj = t / "proj"
            proj.mkdir()
            (proj / "asset_a.html").write_text(scaffold_a, encoding="utf-8")
            (proj / "dir_b.html").write_text(scaffold_b, encoding="utf-8")

            manifest = {
                "properties": {
                    "light": ["--paper-color", "--surface-tint", "--ink-color", "--muted-ink", "--accent-color"],
                    "typography": ["--heading-font", "--heading-size", "--body-size"],
                    "geometry": ["--canvas-max-w", "--mask-feather"],
                },
                "directions": {
                    "Sage": {"source": "asset_a.html"},
                    "Sienna": {"source": "dir_b.html"},
                },
                "assets": {
                    "atlas_main": {
                        "source": "asset_a.html",
                        "series": "field_atlas",
                    }
                },
            }
            manifest_path = proj / "project.json"
            manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

            verdict_path = proj / "verdict.json"
            verdict_path.write_text(
                json.dumps(
                    {
                        "mode": "audit",
                        "prefer": "Sage",
                        "graft": {"light": "Sienna"},
                        "scope": "asset",
                        "locks": ["typography"],
                        "notes": "Graft Sienna accent/paper palette while preserving typography.",
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
            rev_dir = proj / "revisions"
            prop = dstack_revision.propose_revision(manifest_path, "atlas_main", verdict_path, rev_dir)
            cand = prop["candidate_id"]
            self.assertEqual(prop["status"], "proposed")
            self.assertIn("atlas_main", prop["changes"])
            acc = dstack_revision.accept_revision(rev_dir, cand)
            self.assertEqual(acc["status"], "accepted")
            self.assertEqual(acc["candidate_id"], cand)
            undone = dstack_revision.undo_revision(rev_dir, cand)
            self.assertEqual(undone["status"], "undone")
            self.assertEqual(undone["candidate_id"], cand)

    def test_transmuted_scaffold_passes_dom_audit_responsive_and_a11y(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            study = _make_synthetic_study(t / "study.png", paper=(246, 241, 231), accent=(46, 111, 94))
            res = dstack_transmute.transmute_web_study(
                study,
                t / "out",
                data=_make_sample_run_data(),
                mode="operate",
                backend="local",
            )
            audit_png = t / "audit.png"
            audit = dstack_tooling.run_dom_audit(
                res["scaffold_html"],
                out_png=audit_png,
                responsive=True,
                check_a11y=True,
            )
            self.assertTrue(audit["ok"], audit)
            self.assertTrue(audit_png.is_file())
            self.assertEqual(audit.get("overflow_x_px", 0), 0)
            self.assertEqual(audit.get("overlap_count", 0), 0)

    def test_watercolor_run_atlas_showcase_hygiene(self) -> None:
        repo_root = ROOT.parents[1]
        docs_html = repo_root / "docs" / "watercolor-run-atlas.html"
        showcase_html = repo_root / "showcases" / "interactive" / "image_first_watercolor_run.html"
        self.assertTrue(docs_html.is_file(), f"Missing {docs_html}")
        self.assertTrue(showcase_html.is_file(), f"Missing {showcase_html}")

        for html_file in (docs_html, showcase_html):
            text = html_file.read_text(encoding="utf-8")
            self.assertNotIn("https://", text)
            self.assertIn('<style id="dstack-tokens">', text)
            self.assertIn('maskContentUnits="objectBoundingBox"', text)
            self.assertIn("dstack-card-notch", text)
            self.assertIn("dstack-shaped-card", text)

        with tempfile.TemporaryDirectory() as tmp:
            audit = dstack_tooling.run_dom_audit(
                docs_html,
                out_png=Path(tmp) / "audit.png",
                responsive=True,
                check_a11y=True,
            )
            self.assertTrue(audit["ok"], audit)
            self.assertEqual(audit.get("overflow_x_px", 0), 0)
            self.assertEqual(audit.get("overlap_count", 0), 0)


if __name__ == "__main__":
    unittest.main()
