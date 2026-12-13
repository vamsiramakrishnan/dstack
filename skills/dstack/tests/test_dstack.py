#!/usr/bin/env python3
"""Tests for the dstack skill and CLI."""

from __future__ import annotations

import importlib.util
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

SKILL_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = SKILL_DIR / "scripts"
CLI_PATH = SCRIPTS_DIR / "dstack_cli.py"
SKILL_MD = SKILL_DIR / "SKILL.md"
PLAYBOOKS_MD = SKILL_DIR / "references" / "playbooks.md"
MECHANISMS_MD = SKILL_DIR / "references" / "mechanisms.md"
RUBRICS_MD = SKILL_DIR / "references" / "rubrics.md"
EVALS_JSON = SKILL_DIR / "evals" / "evals.json"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import dstack_cli  # noqa: E402

requires_browser = unittest.skipUnless(importlib.util.find_spec("playwright"), "needs Playwright and Chromium")


def _run_cli(args: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-B", str(CLI_PATH), *args],
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        check=False,
    )


def _make_plate(
    path: Path,
    bg: tuple[int, int, int],
    fg: tuple[int, int, int] | None = None,
    *,
    size: tuple[int, int] = (160, 120),
    fg_box: tuple[int, int, int, int] | None = None,
    grain_sigma: float = 0.0,
    seed: int = 1,
) -> Path:
    img = Image.new("RGB", size, bg)
    if grain_sigma > 0.0:
        rng = random.Random(seed)
        px = img.load()
        for y in range(size[1]):
            for x in range(size[0]):
                noise = round(rng.gauss(0.0, grain_sigma))
                px[x, y] = (
                    max(0, min(255, bg[0] + noise)),
                    max(0, min(255, bg[1] + noise)),
                    max(0, min(255, bg[2] + noise)),
                )
    if fg is not None:
        draw = ImageDraw.Draw(img)
        box = fg_box or (size[0] // 3, size[1] // 3, 2 * size[0] // 3, 2 * size[1] // 3)
        draw.rectangle(box, fill=fg)
    img.save(path)
    return path


class TestSkillCompliance(unittest.TestCase):
    def test_skill_md_frontmatter_and_line_budget(self) -> None:
        self.assertTrue(SKILL_MD.is_file())
        self.assertTrue(PLAYBOOKS_MD.is_file())
        self.assertTrue(MECHANISMS_MD.is_file())
        self.assertTrue(RUBRICS_MD.is_file())
        self.assertTrue((SKILL_DIR / "references" / "living-darkroom.md").is_file())
        text = SKILL_MD.read_text(encoding="utf-8")
        lines = text.splitlines()
        self.assertLessEqual(len(lines), 95, f"SKILL.md has {len(lines)} lines (> 95)")

        match = re.match(r"^---\n(.*?)\n---\n", text, flags=re.DOTALL)
        self.assertIsNotNone(match, "Missing YAML frontmatter block")
        fm = match.group(1)

        self.assertIn("name: dstack", fm)
        self.assertIn("license: MIT", fm)
        self.assertIn("compatibility:", fm)
        root = SKILL_DIR.parents[1]
        version = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
        self.assertRegex(fm, rf'(?m)^\s*version:\s*["\']?{re.escape(version)}["\']?\s*$')
        homepage = (root / "docs/index.html").read_text(encoding="utf-8")
        self.assertIn(f'<span class="release-tag">v{version}</span>', homepage)
        self.assertIn(f"<title>dstack v{version} ", homepage)
        self.assertRegex(fm, r'author:\s*["\']?visual-essay-studio["\']?')

        desc_match = re.search(
            r'^description:\s*["\'](.+?)["\']\s*$', fm, flags=re.MULTILINE
        )
        self.assertIsNotNone(desc_match, "Missing quoted description in frontmatter")
        desc = desc_match.group(1)
        self.assertLessEqual(len(desc), 1024)
        self.assertIn("Use when", desc)
        self.assertIn("Do not use for", desc)

        for required_token in (
            "## Sibling skills",
            "## Code versus generated media",
            "## The loop",
            "reframe + sharpen",
            "subject-epistemology",
            "world-media",
            "collide",
            "matte",
            "relief",
            "sandwich",
            "taste",
            "jury",
            "plane-swarm",
            "chromatic-poster",
            "atelier-world",
            "dna extract",
            "shoot",
            "perceive",
            "Tier 0",
            "Tier 1",
            "## References",
            "## CLI",
            "## Handing off to /pstack",
            "## Gotchas",
            "references/living-darkroom.md",
            "references/mechanisms.md",
            "references/playbooks.md",
            "references/rubrics.md",
            "lint-critique",
            "contrast",
            "pixel-audit",
            "pixel-diff",
            "blind-lint",
            "blind-pack",
            "comp-sheet",
            "grade-ab",
            "diversity-check",
            "ledger",
            "crop-cell",
            "safe-zone",
        ):
            self.assertIn(required_token, text)

    def test_cli_is_executable_and_pep723(self) -> None:
        self.assertTrue(CLI_PATH.is_file())
        self.assertTrue(os.access(CLI_PATH, os.X_OK), "dstack_cli.py must be executable")
        head = CLI_PATH.read_text(encoding="utf-8")[:350]
        self.assertIn("# /// script", head)
        self.assertIn('requires-python = ">=3.12"', head)
        self.assertIn("pillow", head.lower())

    def test_evals_json_structure_and_balance(self) -> None:
        self.assertTrue(EVALS_JSON.is_file())
        data = json.loads(EVALS_JSON.read_text(encoding="utf-8"))
        self.assertEqual(data["skill_name"], "dstack")
        self.assertEqual(data["version"], "7.3.0")
        queries = data["trigger_queries"]
        self.assertEqual(len(queries), 30)
        pos = [q for q in queries if q["should_trigger"] is True]
        neg = [q for q in queries if q["should_trigger"] is False]
        self.assertEqual(len(pos), 15)
        self.assertEqual(len(neg), 15)
        self.assertEqual(len(data["evals"]), 7)


class TestHelpZeroSideEffects(unittest.TestCase):
    def test_help_flags_exit_zero_with_zero_cwd_writes(self) -> None:
        help_invocations = [
            ["--help"],
            ["world-media", "--help"],
            ["dna", "--help"],
            ["dna", "extract", "--help"],
            ["shoot", "--help"],
            ["perceive", "--help"],
            ["lint-critique", "--help"],
            ["contrast", "--help"],
            ["pixel-audit", "--help"],
            ["pixel-diff", "--help"],
            ["blind-lint", "--help"],
            ["blind-pack", "--help"],
            ["comp-sheet", "--help"],
            ["grade-ab", "--help"],
            ["diversity-check", "--help"],
            ["ledger", "--help"],
            ["ledger", "dummy.jsonl", "add", "--help"],
            ["ledger", "dummy.jsonl", "stats", "--help"],
            ["ledger", "dummy.jsonl", "diagnose", "--help"],
            ["crop-cell", "--help"],
            ["safe-zone", "--help"],
            ["collide", "--help"],
            ["matte", "--help"],
            ["sandwich", "--help"],
            ["relief", "--help"],
            ["taste", "--help"],
            ["taste", "m.json", "add", "--help"],
            ["taste", "m.json", "score", "--help"],
            ["taste", "m.json", "antipode", "--help"],
            ["jury", "--help"],
            ["read-proof", "--help"],
            ["revise", "--help"],
            ["accept-revision", "--help"],
            ["undo-revision", "--help"],
            ["cinema-scaffold", "--help"],
            ["cinema-bundle", "--help"],
            ["cinema-qa", "--help"],
            ["dream-web", "--help"],
            ["transmute-web", "--help"],
            ["review", "--help"],
            ["review", "pack", "--help"],
            ["review", "merge", "--help"],
            ["review", "resolve", "--help"],
            ["review", "status", "--help"],
            ["review", "spec", "--help"],
        ]
        for args in help_invocations:
            with tempfile.TemporaryDirectory() as tmp:
                tmp_path = Path(tmp)
                proc = _run_cli(args, cwd=tmp_path)
                self.assertEqual(proc.returncode, 0, f"{args} stderr: {proc.stderr}")
                self.assertEqual(list(tmp_path.iterdir()), [], f"{args} wrote to CWD")


class TestLintCritique(unittest.TestCase):
    def test_pure_lint_pass_and_fail(self) -> None:
        failing = (
            "The layout looks clean and modern.\n"
            "Card borders feel sleek and premium.\n"
        )
        res_fail = dstack_cli.lint_critique(failing)
        self.assertFalse(res_fail["ok"])
        self.assertEqual(res_fail["total_lines"], 2)
        self.assertEqual(len(res_fail["violations"]), 2)
        self.assertEqual(res_fail["violations"][0]["line"], 1)
        self.assertEqual(res_fail["violations"][0]["adjectives"], ["clean", "modern"])
        self.assertEqual(res_fail["violations"][1]["adjectives"], ["sleek", "premium"])
        self.assertEqual(res_fail["objective_density"], 0.0)

        passing = "\n".join(
            [
                "Background is clean #F4F1EA with #1A1917 ink.",
                "Minimalist margin preserves 84% negative space.",
                "Crisp 2px stroke rotated 15deg over 300ms at 60fps.",
                "Bold voice stem hits -16 LUFS and -1.5 dB peak over 1.2s.",
                "Vibrant 16:9 frame anchors focal cx=0.42 cy=0.35 box_2d=[10,20,80,90].",
                "Polished ΔE=28 contrast passes M50, O3, and A12.",
                "Cohesive dE=19 separation.",
                "Clean hierarchy satisfies T0 legibility.",
                "Dense layout looks polished under T1 and override:min_calm=0.28.",
                "Sleek ground separation holds ΔE>=24 across plates.",
            ]
        )
        res_pass = dstack_cli.lint_critique(passing)
        self.assertTrue(res_pass["ok"], res_pass)
        self.assertEqual(res_pass["violations"], [])
        self.assertEqual(res_pass["objective_density"], 1.0)

    def test_lint_does_not_false_anchor_plain_letter_s(self) -> None:
        res = dstack_cli.lint_critique("This hero is clean and cohesive.")
        self.assertFalse(res["ok"])
        self.assertEqual(res["violations"][0]["adjectives"], ["clean", "cohesive"])

    def test_cli_lint_file_and_text_and_error(self) -> None:
        proc_fail = _run_cli(["lint-critique", "--text", "Stunning and gorgeous card."])
        self.assertEqual(proc_fail.returncode, 1)
        data_fail = json.loads(proc_fail.stdout)
        self.assertFalse(data_fail["ok"])

        with tempfile.TemporaryDirectory() as tmp:
            critique_file = Path(tmp) / "critique.txt"
            critique_file.write_text(
                "Sharp 4.5:1 contrast with bold #FF3B30 callout (T0).\n", encoding="utf-8"
            )
            proc_pass = _run_cli(["lint-critique", str(critique_file)])
            self.assertEqual(proc_pass.returncode, 0)
            self.assertTrue(json.loads(proc_pass.stdout)["ok"])

        proc_err = _run_cli(["lint-critique", "/nonexistent/path.txt"])
        self.assertEqual(proc_err.returncode, 2)


class TestContrast(unittest.TestCase):
    def test_wcag_exact_ratios_and_suggestions(self) -> None:
        bw = dstack_cli.contrast_check("#000000", "#FFFFFF")
        self.assertTrue(bw["ok"])
        self.assertEqual(bw["contrast_ratio"], 21.0)
        self.assertTrue(bw["aa_normal"])
        self.assertTrue(bw["aa_large"])
        self.assertTrue(bw["aaa"])
        self.assertAlmostEqual(bw["delta_e"], 100.0, delta=0.5)
        self.assertIsNone(bw["suggested_fg_hex"])

        # Classic WCAG AA boundary: #767676 on white passes (>= 4.5), #777777 fails (< 4.5)
        edge_pass = dstack_cli.contrast_check("#767676", "#FFFFFF")
        self.assertTrue(edge_pass["aa_normal"])
        self.assertFalse(edge_pass["aaa"])

        edge_fail = dstack_cli.contrast_check("#777777", "#FFFFFF")
        self.assertFalse(edge_fail["ok"])
        self.assertFalse(edge_fail["aa_normal"])
        self.assertTrue(edge_fail["aa_large"])
        self.assertIsNotNone(edge_fail["suggested_fg_hex"])
        recheck = dstack_cli.contrast_check(edge_fail["suggested_fg_hex"], "#FFFFFF")
        self.assertTrue(recheck["aa_normal"])
        self.assertGreaterEqual(recheck["contrast_ratio"], 4.5)

        # Chromatic fail on light, dark, and mid-gray grounds all yield valid >= 4.5 suggestions
        for fg, bg in (
            ("#FF9966", "#FFFFFF"),
            ("#555A66", "#111419"),
            ("#777777", "#777777"),
            ("#B0C4DE", "#F4F1EA"),
        ):
            res = dstack_cli.contrast_check(fg, bg)
            self.assertFalse(res["aa_normal"])
            self.assertIsNotNone(res["suggested_fg_hex"])
            verified = dstack_cli.contrast_check(res["suggested_fg_hex"], bg)
            self.assertGreaterEqual(verified["contrast_ratio"], 4.5, (fg, bg, res))

    def test_cli_contrast_exit_codes(self) -> None:
        p0 = _run_cli(["contrast", "#1B1A17", "#F4F1EA", "--json"])
        self.assertEqual(p0.returncode, 0, p0.stderr)
        d0 = json.loads(p0.stdout)
        self.assertTrue(d0["aa_normal"])
        self.assertGreater(d0["contrast_ratio"], 12.0)

        p1 = _run_cli(["contrast", "#999", "#fff"])
        self.assertEqual(p1.returncode, 1)
        d1 = json.loads(p1.stdout)
        self.assertFalse(d1["aa_normal"])
        self.assertIsNotNone(d1["suggested_fg_hex"])
        self.assertGreaterEqual(d1["suggested_contrast_ratio"], 4.5)

        p2 = _run_cli(["contrast", "not-a-hex", "#FFFFFF"])
        self.assertEqual(p2.returncode, 2)


class TestPixelAudit(unittest.TestCase):
    def test_calm_light_and_dark_plates_and_grain(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            light_img = _make_plate(
                t / "light.png", bg=(244, 241, 234), fg=(27, 26, 23), grain_sigma=0.0
            )
            res_l = dstack_cli.pixel_audit(light_img)
            self.assertTrue(res_l["ok"], res_l)
            self.assertTrue(res_l["tier0_pass"])
            self.assertTrue(res_l["tier1_pass"])
            self.assertEqual(res_l["recommended_polarity"], "light")
            self.assertGreater(res_l["warmth_rb"], 0.0)
            self.assertGreaterEqual(res_l["calm_ground_ratio"], 0.55)
            self.assertGreater(res_l["figure_ground_delta_e"], 50.0)
            self.assertEqual(res_l["accent_share"], 0.0)
            self.assertEqual(res_l["bg_grain_std"], 0.0)
            self.assertGreaterEqual(len(res_l["dominant_palette"]), 2)

            dark_img = _make_plate(
                t / "dark.png", bg=(18, 22, 31), fg=(242, 239, 233), grain_sigma=0.0
            )
            res_d = dstack_cli.pixel_audit(dark_img)
            self.assertTrue(res_d["ok"], res_d)
            self.assertEqual(res_d["recommended_polarity"], "dark")
            self.assertLess(res_d["warmth_rb"], 0.0)

            grain_img = _make_plate(
                t / "grain.png", bg=(240, 236, 228), fg=(25, 25, 25), grain_sigma=4.5, seed=7
            )
            res_g = dstack_cli.pixel_audit(grain_img, min_grain=2.0)
            self.assertTrue(res_g["ok"], res_g)
            self.assertGreater(res_g["bg_grain_std"], 2.5)

            # Flat image fails --min-grain 2.0
            res_flat_grain = dstack_cli.pixel_audit(light_img, min_grain=2.0)
            self.assertFalse(res_flat_grain["ok"])
            self.assertFalse(res_flat_grain["tier1_pass"])

    def test_tier1_overrides_and_tier0_immutability(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            # High vivid-red accent (> 25%) + busy top half
            accent_img = _make_plate(
                t / "accent.png",
                bg=(244, 241, 234),
                fg=(225, 45, 35),
                fg_box=(20, 20, 140, 100),
            )
            p_fail = _run_cli(["pixel-audit", str(accent_img)])
            self.assertEqual(p_fail.returncode, 1)
            d_fail = json.loads(p_fail.stdout)
            self.assertTrue(d_fail["tier0_pass"])
            self.assertFalse(d_fail["tier1_pass"])
            self.assertGreater(d_fail["accent_share"], 0.25)

            # Declared Tier 1 overrides allow pass
            p_override = _run_cli(
                [
                    "pixel-audit",
                    str(accent_img),
                    "--override",
                    "max_accent=0.70:vermilion-poster-field",
                    "--override",
                    "min_calm=0.20:poster-block",
                ]
            )
            self.assertEqual(p_override.returncode, 0, p_override.stdout)
            d_ov = json.loads(p_override.stdout)
            self.assertTrue(d_ov["ok"])
            self.assertEqual(len(d_ov["overrides_applied"]), 2)

            # Attempting to override Tier 0 must fail
            p_t0 = _run_cli(
                ["pixel-audit", str(accent_img), "--override", "T0-figure-ground=1.0:illegal"]
            )
            self.assertEqual(p_t0.returncode, 1)
            d_t0 = json.loads(p_t0.stdout)
            self.assertFalse(d_t0["tier0_pass"])

            # Completely flat solid image fails Tier 0
            flat_img = _make_plate(t / "flat.png", bg=(240, 240, 240), fg=None)
            p_flat = _run_cli(["pixel-audit", str(flat_img)])
            self.assertEqual(p_flat.returncode, 1)
            self.assertFalse(json.loads(p_flat.stdout)["tier0_pass"])

            # Missing file -> exit 2
            p_miss = _run_cli(["pixel-audit", str(t / "missing.png")])
            self.assertEqual(p_miss.returncode, 2)


class TestBlindPack(unittest.TestCase):
    def _make_images(self, tmp: Path) -> tuple[Path, Path]:
        img_a = tmp / "secret_specific_baseline.png"
        img_b = tmp / "secret_generalized_v2.rgba.png"
        Image.new("RGB", (160, 120), (200, 40, 40)).save(img_a)
        Image.new("RGBA", (120, 90), (40, 80, 200, 255)).save(img_b)
        return img_a, img_b

    def test_deterministic_shuffle_and_zero_leaks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            img_a, img_b = self._make_images(tmp_path)

            out_s1 = tmp_path / "pack_1"
            out_s2 = tmp_path / "pack_2"
            dstack_cli.blind_pack(img_a, img_b, out_s1, seed=42)

            opp_seed = None
            key_1 = json.loads((out_s1 / "answer_key.json").read_text(encoding="utf-8"))
            for candidate_seed in range(1, 50):
                probe_dir = tmp_path / f"probe_{candidate_seed}"
                dstack_cli.blind_pack(img_a, img_b, probe_dir, seed=candidate_seed)
                probe_key = json.loads((probe_dir / "answer_key.json").read_text(encoding="utf-8"))
                if probe_key["X"] != key_1["X"]:
                    opp_seed = candidate_seed
                    break
            self.assertIsNotNone(opp_seed, "Expected another seed to flip X/Y order")

            res_dup = dstack_cli.blind_pack(img_a, img_b, out_s2, seed=42)
            self.assertTrue(res_dup["ok"])
            self.assertEqual(
                (out_s1 / "answer_key.json").read_text(encoding="utf-8"),
                (out_s2 / "answer_key.json").read_text(encoding="utf-8"),
            )
            self.assertEqual(
                (out_s1 / "blind_sheet.jpg").read_bytes(),
                (out_s2 / "blind_sheet.jpg").read_bytes(),
            )

            sheet_path = out_s1 / "blind_sheet.jpg"
            raw_bytes = sheet_path.read_bytes().lower()
            for forbidden in (b"specific", b"generalized", b"secret_", b"baseline", b"v2"):
                self.assertNotIn(forbidden, raw_bytes)
            with Image.open(sheet_path) as im:
                self.assertEqual(im.format, "JPEG")
                self.assertEqual(im.getexif(), {})
                self.assertGreater(im.width, 280)
                self.assertGreater(im.height, 140)

    def test_cli_blind_pack(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            img_a, img_b = self._make_images(tmp_path)
            out_dir = tmp_path / "cli_out"
            proc = _run_cli(
                [
                    "blind-pack",
                    str(img_a),
                    str(img_b),
                    str(out_dir),
                    "--seed",
                    "7",
                    "--label-a",
                    "cand_alpha",
                    "--label-b",
                    "cand_beta",
                ]
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            payload = json.loads(proc.stdout)
            self.assertTrue(payload["ok"])
            self.assertTrue((out_dir / "blind_sheet.jpg").is_file())
            key = json.loads((out_dir / "answer_key.json").read_text(encoding="utf-8"))
            self.assertEqual(set((key["X"], key["Y"])), {"cand_alpha", "cand_beta"})

    def test_n_candidate_blind_pack_3_and_6(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            colors = [
                (200, 60, 60),
                (60, 140, 200),
                (60, 170, 90),
                (210, 170, 50),
                (140, 70, 190),
                (40, 40, 45),
            ]
            imgs = []
            for idx, col in enumerate(colors):
                p = t / f"leaky_source_cand_{idx}.png"
                Image.new("RGB", (140, 100), col).save(p)
                imgs.append(p)

            # 3 candidates
            out3 = t / "out3"
            p3 = _run_cli(
                [
                    "blind-pack",
                    str(imgs[0]),
                    str(imgs[1]),
                    str(imgs[2]),
                    str(out3),
                    "--seed",
                    "19",
                    "--labels",
                    "proven,hybrid,wildcard",
                ]
            )
            self.assertEqual(p3.returncode, 0, p3.stderr)
            d3 = json.loads(p3.stdout)
            self.assertEqual(d3["count"], 3)
            k3 = json.loads((out3 / "answer_key.json").read_text(encoding="utf-8"))
            self.assertEqual(set(k3["candidates"].keys()), {"X", "Y", "Z"})
            self.assertEqual(
                {k3["candidates"][s]["label"] for s in ("X", "Y", "Z")},
                {"proven", "hybrid", "wildcard"},
            )
            raw3 = (out3 / "blind_sheet.jpg").read_bytes().lower()
            for leaked in (b"leaky_source", b"proven", b"hybrid", b"wildcard"):
                self.assertNotIn(leaked, raw3)

            # 6 candidates (2x3 tile grid)
            out6 = t / "out6"
            p6 = _run_cli(
                [
                    "blind-pack",
                    *[str(p) for p in imgs],
                    str(out6),
                    "--seed",
                    "99",
                    "--labels",
                    "l1,l2,l3,l4,l5,l6",
                ]
            )
            self.assertEqual(p6.returncode, 0, p6.stderr)
            k6 = json.loads((out6 / "answer_key.json").read_text(encoding="utf-8"))
            self.assertEqual(set(k6["candidates"].keys()), {"X", "Y", "Z", "W", "V", "U"})

            # Validation errors: 7 images or label count mismatch -> exit 2
            p_err = _run_cli(
                ["blind-pack", str(imgs[0]), str(imgs[1]), str(imgs[2]), str(t / "bad"), "--labels", "only,two"]
            )
            self.assertEqual(p_err.returncode, 2)


class TestCompSheet(unittest.TestCase):
    def test_non_blind_and_blind_zero_leak_html(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            p1 = _make_plate(t / "secret_proven_run.png", bg=(244, 241, 234), fg=(27, 26, 23))
            p2 = _make_plate(t / "secret_hybrid_run.png", bg=(18, 22, 31), fg=(235, 228, 215))
            p3 = _make_plate(t / "secret_wildcard_run.png", bg=(35, 62, 52), fg=(240, 200, 90))

            # 1. Non-blind Studio Audit Mode
            out_open = t / "arena_open.html"
            res_open = _run_cli(
                [
                    "comp-sheet",
                    str(p1),
                    str(p2),
                    str(p3),
                    "--out",
                    str(out_open),
                    "--titles",
                    "Proven,Cross-Hybrid,Wildcard",
                    "--notes",
                    "Warm cotton split|Dark blueprint|Deep moss wild",
                    "--title",
                    "Hero Study Arena",
                ]
            )
            self.assertEqual(res_open.returncode, 0, res_open.stderr)
            d_open = json.loads(res_open.stdout)
            self.assertTrue(d_open["ok"])
            self.assertFalse(d_open["blind"])
            html_open = out_open.read_text(encoding="utf-8")
            self.assertIn("<!DOCTYPE html>", html_open)
            self.assertIn("data:image/jpeg;base64,", html_open)
            self.assertNotIn("http://", html_open)
            self.assertNotIn("https://", html_open)
            for token in (
                "Hero Study Arena",
                "PROVEN",
                "CROSS-HYBRID",
                "WILDCARD",
                "Warm cotton split",
                "Dark blueprint",
                "Deep moss wild",
                "Grayscale Value",
                "Edge Silhouette",
                "Sync Loupe",
                "LUMA",
                "CALM",
            ):
                self.assertIn(token, html_open)

            # 2. Sealed Blind Mode — STRICT zero-leak verification
            out_blind = t / "arena_blind.html"
            key_out = t / "blind_key.json"
            res_blind = _run_cli(
                [
                    "comp-sheet",
                    str(p1),
                    str(p2),
                    str(p3),
                    "--out",
                    str(out_blind),
                    "--titles",
                    "SecretAlpha,SecretBeta,SecretGamma",
                    "--notes",
                    "LeakyNoteOne|LeakyNoteTwo|LeakyNoteThree",
                    "--title",
                    "LeakySuperTitle",
                    "--blind",
                    "--seed",
                    "42",
                    "--key-out",
                    str(key_out),
                ]
            )
            self.assertEqual(res_blind.returncode, 0, res_blind.stderr)
            d_blind = json.loads(res_blind.stdout)
            self.assertTrue(d_blind["blind"])
            self.assertTrue(key_out.is_file())
            key_data = json.loads(key_out.read_text(encoding="utf-8"))
            self.assertEqual(set(key_data["candidates"].keys()), {"X", "Y", "Z"})

            html_blind = out_blind.read_text(encoding="utf-8")
            html_blind_low = html_blind.lower()
            for slot in ("CANDIDATE X", "CANDIDATE Y", "CANDIDATE Z"):
                self.assertIn(slot, html_blind)
            for forbidden in (
                "secret_proven",
                "secret_hybrid",
                "secret_wildcard",
                "secretalpha",
                "secretbeta",
                "secretgamma",
                "leakynote",
                "leakysupertitle",
                "proven",
                "hybrid",
                "wildcard",
                "http://",
                "https://",
            ):
                self.assertNotIn(forbidden, html_blind_low)


class TestGradeAB(unittest.TestCase):
    def setUp(self) -> None:
        self.key = {
            "seed": 42,
            "X": "generalized",
            "Y": "specific",
            "mapping": {
                "X": {"candidate": "B", "label": "generalized"},
                "Y": {"candidate": "A", "label": "specific"},
            },
        }

    def test_grade_ab_keep_decision(self) -> None:
        verdict = {
            "cases": [
                {"id": "id_1", "kind": "ID", "prefer": "X", "bleed_a": 0, "bleed_b": 0},
                {"id": "id_2", "kind": "ID", "prefer": "X", "bleed_a": 0, "bleed_b": 0},
                {"id": "id_3", "kind": "ID", "prefer": "tie", "bleed_a": 0, "bleed_b": 0},
                {"id": "ood_1", "kind": "OOD", "prefer": "X", "bleed_a": 2, "bleed_b": 0},
                {"id": "ood_2", "kind": "OOD", "prefer": "X", "bleed_a": 1, "bleed_b": 0},
                {"id": "ood_3", "kind": "OOD", "prefer": "tie", "bleed_a": 1, "bleed_b": 0},
            ]
        }
        ma = {"ok": True, "errors": 0, "turns": 10, "tokens": 10000}
        mb = {"ok": True, "errors": 0, "turns": 9, "tokens": 9500}
        res = dstack_cli.grade_ab(verdict, self.key, metrics_a=ma, metrics_b=mb)
        self.assertTrue(res["ok"])
        self.assertEqual(res["decision"], "KEEP")
        s = res["summary"]
        self.assertEqual(s["id_wins_b"], 2)
        self.assertEqual(s["id_ties"], 1)
        self.assertAlmostEqual(s["id_blind_win_rate"], 0.6667, places=4)
        self.assertEqual(s["ood_bleed_delta"], -4)
        self.assertFalse(s["mechanical_regression"])
        self.assertEqual(s["turn_ratio"], 0.9)
        self.assertEqual(s["token_ratio"], 0.95)

    def test_grade_ab_revert_on_bleed_or_regression_or_id_loss(self) -> None:
        v_bleed = {
            "cases": [
                {"id": "id_1", "kind": "ID", "prefer": "X"},
                {"id": "ood_1", "kind": "OOD", "prefer": "X", "bleed_a": 0, "bleed_b": 2},
            ]
        }
        res_bleed = dstack_cli.grade_ab(v_bleed, self.key)
        self.assertFalse(res_bleed["ok"])
        self.assertEqual(res_bleed["decision"], "REVERT")
        self.assertEqual(res_bleed["summary"]["ood_bleed_delta"], 2)

        v_single_b = {"prefer": "X"}
        res_mech = dstack_cli.grade_ab(
            v_single_b, self.key, metrics_a={"ok": True}, metrics_b={"ok": False}
        )
        self.assertFalse(res_mech["ok"])
        self.assertEqual(res_mech["decision"], "REVERT")
        self.assertTrue(res_mech["summary"]["mechanical_regression"])

        res_a = dstack_cli.grade_ab({"prefer": "Y"}, self.key)
        self.assertFalse(res_a["ok"])
        self.assertEqual(res_a["decision"], "REVERT")

    def test_grade_ab_tune_on_token_bloat_or_tie(self) -> None:
        res_tie = dstack_cli.grade_ab({"prefer": "tie"}, self.key)
        self.assertFalse(res_tie["ok"])
        self.assertEqual(res_tie["decision"], "TUNE")

        res_bloat = dstack_cli.grade_ab(
            {"prefer": "X"},
            self.key,
            metrics_a={"ok": True, "turns": 4, "tokens": 1000},
            metrics_b={"ok": True, "turns": 8, "tokens": 2000},
        )
        self.assertFalse(res_bloat["ok"])
        self.assertEqual(res_bloat["decision"], "TUNE")
        self.assertEqual(res_bloat["summary"]["turn_ratio"], 2.0)

    def test_grade_ab_multi_case_answer_key(self) -> None:
        multi_key = {
            "seed": 42,
            "cases": {
                "id_01": {"X": "generalized", "Y": "specific", "kind": "ID"},
                "id_02": {"X": "specific", "Y": "generalized", "kind": "ID"},
                "ood_01": {"X": "generalized", "Y": "specific", "kind": "OOD"},
                "ood_02": {"X": "specific", "Y": "generalized", "kind": "OOD"},
            },
        }
        # Always pick generalized regardless of whether it was placed in X or Y
        verdict_keep = {
            "cases": [
                {"id": "id_01", "prefer": "X"},
                {"id": "id_02", "prefer": "Y"},
                {"id": "ood_01", "prefer": "X", "bleed_x": 0, "bleed_y": 2},
                {"id": "ood_02", "prefer": "Y", "bleed_x": 1, "bleed_y": 0},
            ]
        }
        res_keep = dstack_cli.grade_ab(verdict_keep, multi_key)
        self.assertTrue(res_keep["ok"])
        self.assertEqual(res_keep["decision"], "KEEP")
        self.assertEqual(res_keep["summary"]["id_wins_b"], 2)
        self.assertEqual(res_keep["summary"]["ood_wins_b"], 2)
        self.assertEqual(res_keep["summary"]["ood_bleed_a"], 3)
        self.assertEqual(res_keep["summary"]["ood_bleed_b"], 0)
        self.assertEqual(res_keep["summary"]["ood_bleed_delta"], -3)

        # CLI run with multi-case key
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            kp = p / "multi_key.json"
            vp = p / "multi_verdict.json"
            kp.write_text(json.dumps(multi_key), encoding="utf-8")
            vp.write_text(json.dumps(verdict_keep), encoding="utf-8")
            proc = _run_cli(["grade-ab", "--verdict", str(vp), "--key", str(kp)])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(json.loads(proc.stdout)["decision"], "KEEP")

    def test_cli_grade_ab(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            k_path = p / "key.json"
            v_keep = p / "verdict_keep.json"
            v_rev = p / "verdict_rev.json"
            k_path.write_text(json.dumps(self.key), encoding="utf-8")
            v_keep.write_text(json.dumps({"prefer": "X"}), encoding="utf-8")
            v_rev.write_text(json.dumps({"prefer": "Y"}), encoding="utf-8")

            p0 = _run_cli(["grade-ab", "--verdict", str(v_keep), "--key", str(k_path)])
            self.assertEqual(p0.returncode, 0)
            self.assertEqual(json.loads(p0.stdout)["decision"], "KEEP")

            p1 = _run_cli(["grade-ab", "--verdict", str(v_rev), "--key", str(k_path)])
            self.assertEqual(p1.returncode, 1)
            self.assertEqual(json.loads(p1.stdout)["decision"], "REVERT")


class TestDiversityCheck(unittest.TestCase):
    def test_diverse_portfolio_passes_and_monochrome_collapse_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            diverse_dir = t / "diverse"
            diverse_dir.mkdir()
            _make_plate(diverse_dir / "01_rag.png", bg=(244, 241, 234), fg=(27, 26, 23))
            _make_plate(diverse_dir / "02_obsidian.png", bg=(16, 20, 28), fg=(236, 232, 224))
            _make_plate(diverse_dir / "03_moss.png", bg=(30, 56, 46), fg=(235, 198, 108))
            _make_plate(diverse_dir / "04_slate.png", bg=(210, 224, 238), fg=(24, 42, 68))

            ops_ok = t / "ops_ok.json"
            ops_ok.write_text(
                json.dumps(["asymmetric-split", "blueprint-cutaway", "radial-atlas", "litho-monolith"]),
                encoding="utf-8",
            )
            p_pass = _run_cli(
                [
                    "diversity-check",
                    str(diverse_dir),
                    "--min-palette-de",
                    "14.0",
                    "--min-polarity-spread",
                    "0.5",
                    "--operators-json",
                    str(ops_ok),
                ]
            )
            self.assertEqual(p_pass.returncode, 0, p_pass.stdout)
            d_pass = json.loads(p_pass.stdout)
            self.assertTrue(d_pass["ok"])
            self.assertFalse(d_pass["collapse_warning"])
            self.assertGreaterEqual(d_pass["mean_pairwise_de"], 14.0)
            self.assertEqual(d_pass["polarity_balance"]["light"], 2)
            self.assertEqual(d_pass["polarity_balance"]["dark"], 2)
            self.assertFalse(d_pass["operator_analysis"]["operator_collapse"])

            # Operator reuse collapse (>50% on 4 prompts)
            ops_bad = t / "ops_bad.json"
            ops_bad.write_text(
                json.dumps(["asymmetric-split", "asymmetric-split", "asymmetric-split", "radial-atlas"]),
                encoding="utf-8",
            )
            p_op_fail = _run_cli(
                ["diversity-check", str(diverse_dir), "--operators-json", str(ops_bad)]
            )
            self.assertEqual(p_op_fail.returncode, 1)
            d_op = json.loads(p_op_fail.stdout)
            self.assertTrue(d_op["collapse_warning"])
            self.assertTrue(d_op["operator_analysis"]["operator_collapse"])

            # Monochrome collapsed portfolio (all near-identical warm cream)
            mono_dir = t / "mono"
            mono_dir.mkdir()
            for idx, bg in enumerate(
                [(244, 241, 234), (243, 240, 232), (245, 242, 236), (242, 239, 231)]
            ):
                _make_plate(mono_dir / f"m{idx}.png", bg=bg, fg=(27, 26, 23))

            p_mono = _run_cli(["diversity-check", str(mono_dir), "--min-palette-de", "14.0"])
            self.assertEqual(p_mono.returncode, 1)
            d_mono = json.loads(p_mono.stdout)
            self.assertFalse(d_mono["ok"])
            self.assertTrue(d_mono["collapse_warning"])
            self.assertLess(d_mono["mean_pairwise_de"], 14.0)
            self.assertGreater(len(d_mono["reasons"]), 0)

            # Single image -> error exit 2
            p_err = _run_cli(["diversity-check", str(diverse_dir / "01_rag.png")])
            self.assertEqual(p_err.returncode, 2)


class TestVisualLedger(unittest.TestCase):
    def test_ledger_add_and_stats_pure_and_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ledger_file = Path(tmp) / "sub" / "visual_ledger.jsonl"

            r1 = dstack_cli.ledger_add(
                ledger_file,
                rule="O3",
                hypothesis="Raise key light +12deg to separate figure from slate ground",
                verdict="kept",
                before="b1.png",
                after="a1.png",
            )
            self.assertTrue(r1["ok"])

            p2 = _run_cli(
                [
                    "ledger",
                    str(ledger_file),
                    "add",
                    "--rule",
                    "O4",
                    "--hypothesis",
                    "Reduce grain std from 9.5 to 4.2",
                    "--verdict",
                    "reverted",
                ]
            )
            self.assertEqual(p2.returncode, 0, p2.stderr)

            p3 = _run_cli(
                [
                    "ledger",
                    str(ledger_file),
                    "add",
                    "--rule",
                    "O4",
                    "--hypothesis",
                    "Try 1.8px stroke cap",
                    "--verdict",
                    "reverted",
                ]
            )
            self.assertEqual(p3.returncode, 0, p3.stderr)

            p4 = _run_cli(
                [
                    "ledger",
                    str(ledger_file),
                    "add",
                    "--rule",
                    "M50",
                    "--hypothesis",
                    "Lock deterministic seed table",
                    "--verdict",
                    "kept",
                ]
            )
            self.assertEqual(p4.returncode, 0, p4.stderr)

            p_stats = _run_cli(["ledger", str(ledger_file), "stats"])
            self.assertEqual(p_stats.returncode, 0, p_stats.stderr)
            stats = json.loads(p_stats.stdout)
            self.assertTrue(stats["ok"])
            self.assertEqual(stats["total"], 4)
            self.assertEqual(stats["kept"], 2)
            self.assertEqual(stats["reverted"], 2)
            self.assertEqual(stats["keep_rate"], 0.5)
            self.assertEqual(stats["top_failing_rules"], [{"rule": "O4", "reverted": 2}])
            self.assertFalse(stats["habit_warning"])

            p_missing = _run_cli(["ledger", str(Path(tmp) / "missing.jsonl"), "stats"])
            self.assertEqual(p_missing.returncode, 2)

    def test_ledger_operators_palette_override_and_habit_warning(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            lf = Path(tmp) / "habits.jsonl"

            # 2 consecutive kept with same primary operator -> habit_warning False
            for step in (1, 2):
                p = _run_cli(
                    [
                        "ledger",
                        str(lf),
                        "add",
                        "--rule",
                        "T1-calm-ground",
                        "--hypothesis",
                        f"Shift split #{step}",
                        "--verdict",
                        "kept",
                        "--operators",
                        "asymmetric-split,warm-grain",
                        "--palette",
                        "#F4F1EA,#1B1A17",
                        "--override",
                        "T1-calm-ground=0.45:dense-chart",
                    ]
                )
                self.assertEqual(p.returncode, 0, p.stderr)

            # Intervening reverted entry with different operator should NOT reset kept streak
            p_rev = _run_cli(
                [
                    "ledger",
                    str(lf),
                    "add",
                    "--rule",
                    "O2",
                    "--hypothesis",
                    "Tried radial layout",
                    "--verdict",
                    "reverted",
                    "--operators",
                    "radial-atlas",
                ]
            )
            self.assertEqual(p_rev.returncode, 0, p_rev.stderr)

            s2 = dstack_cli.ledger_stats(lf)
            self.assertFalse(s2["habit_warning"])

            # 3rd consecutive kept entry with same primary operator -> habit_warning True!
            p3 = _run_cli(
                [
                    "ledger",
                    str(lf),
                    "add",
                    "--rule",
                    "O3",
                    "--hypothesis",
                    "Shift split #3",
                    "--verdict",
                    "kept",
                    "--operators",
                    "asymmetric-split",
                ]
            )
            self.assertEqual(p3.returncode, 0, p3.stderr)

            s3 = dstack_cli.ledger_stats(lf)
            self.assertTrue(s3["habit_warning"])
            self.assertEqual(s3["operator_counts"]["asymmetric-split"], 3)
            self.assertEqual(s3["recent_operators"][-3:], ["asymmetric-split"] * 3)

            # Break the streak with an orthogonal kept operator -> habit_warning False
            dstack_cli.ledger_add(
                lf,
                rule="O5",
                hypothesis="Switch to blueprint cutaway",
                verdict="kept",
                operators=["blueprint-cutaway"],
            )
            s4 = dstack_cli.ledger_stats(lf)
            self.assertFalse(s4["habit_warning"])

            # Invalid hex in --palette -> exit 2
            p_bad = _run_cli(
                [
                    "ledger",
                    str(lf),
                    "add",
                    "--rule",
                    "O1",
                    "--hypothesis",
                    "Bad hex",
                    "--verdict",
                    "kept",
                    "--palette",
                    "not-hex",
                ]
            )
            self.assertEqual(p_bad.returncode, 2)


class TestLintCritiqueUnslop(unittest.TestCase):
    def test_unslop_flags_ai_vocab_metaphors_and_phrases(self) -> None:
        sloppy = (
            "This layout elevates the user experience with seamless hierarchy (T0).\n"
            "The grid serves as a timeless paradigm for editorial design.\n"
            "It is not just a card, but a curated substrate.\n"
        )
        # Default mode passes because line 1 is anchored and lines 2-3 lack BANNED_ADJECTIVES
        res_default = dstack_cli.lint_critique(sloppy)
        self.assertTrue(res_default["ok"])
        self.assertNotIn("unslop_violations", res_default)

        # --unslop mode catches all three lines
        res_unslop = dstack_cli.lint_critique(sloppy, unslop=True)
        self.assertFalse(res_unslop["ok"])
        self.assertEqual(len(res_unslop["unslop_violations"]), 3)
        self.assertIn("seamless", res_unslop["unslop_violations"][0]["patterns"])
        self.assertIn("phrase:serves_as", res_unslop["unslop_violations"][1]["patterns"])
        self.assertIn("phrase:not_just_but", res_unslop["unslop_violations"][2]["patterns"])

        # Clean anchored technical critique passes --unslop
        clean = "Headline 48px #1B1A17 on #F4F1EA achieves 15.2:1 contrast with 74% calm ground (T0)."
        p_ok = _run_cli(["lint-critique", "--unslop", "--text", clean])
        self.assertEqual(p_ok.returncode, 0, p_ok.stdout)
        p_fail = _run_cli(["lint-critique", "--unslop", "--text", sloppy])
        self.assertEqual(p_fail.returncode, 1)


class TestPixelDiff(unittest.TestCase):
    def test_identical_vs_localized_change_and_heatmap(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            img_a = _make_plate(root / "before.png", bg=(244, 241, 234), fg=(27, 26, 23))
            img_same = _make_plate(root / "same.png", bg=(244, 241, 234), fg=(27, 26, 23))
            # Shift only a localized 40x30 patch in the top-left corner
            img_changed = root / "after.png"
            with Image.open(img_a) as im:
                im2 = im.copy()
                draw = ImageDraw.Draw(im2)
                draw.rectangle((10, 12, 49, 41), fill=(200, 75, 49))
                im2.save(img_changed)
            img_small = _make_plate(root / "small.png", bg=(244, 241, 234), size=(80, 60))
            heatmap = root / "diff_heat.png"

            # Identical passes strict parity, fails --expect-change
            res_parity = dstack_cli.pixel_diff(
                img_a, img_same, max_mean_de=0.0, max_changed_pct=0.0
            )
            self.assertTrue(res_parity["ok"])
            self.assertFalse(res_parity["did_work_happen"])
            self.assertEqual(res_parity["mean_delta_e"], 0.0)
            self.assertIsNone(res_parity["changed_box_2d"])

            p_noop = _run_cli(["pixel-diff", str(img_a), str(img_same), "--expect-change"])
            self.assertEqual(p_noop.returncode, 1)

            # Localized change passes --expect-change, reports tight changed_box_2d & writes heatmap
            p_diff = _run_cli(
                [
                    "pixel-diff",
                    str(img_a),
                    str(img_changed),
                    "--expect-change",
                    "--max-changed-pct",
                    "15.0",
                    "--out-heatmap",
                    str(heatmap),
                ]
            )
            self.assertEqual(p_diff.returncode, 0, p_diff.stdout)
            data = json.loads(p_diff.stdout)
            self.assertTrue(data["did_work_happen"])
            self.assertGreater(data["max_delta_e"], 30.0)
            self.assertIsNotNone(data["changed_box_2d"])
            x0, y0, x1, y1 = data["changed_box_2d"]
            self.assertLessEqual(abs(x0 - 10), 2)
            self.assertLessEqual(abs(y0 - 12), 2)
            self.assertLessEqual(abs(x1 - 50), 2)
            self.assertLessEqual(abs(y1 - 42), 2)
            self.assertTrue(heatmap.is_file())

            # Exceeding --max-changed-pct fails (exit 1)
            p_strict = _run_cli(
                ["pixel-diff", str(img_a), str(img_changed), "--max-changed-pct", "1.0"]
            )
            self.assertEqual(p_strict.returncode, 1)

            # Dimension mismatch fails cleanly (exit 1)
            p_mismatch = _run_cli(["pixel-diff", str(img_a), str(img_small)])
            self.assertEqual(p_mismatch.returncode, 1)
            self.assertTrue(json.loads(p_mismatch.stdout)["size_mismatch"])


class TestBlindLint(unittest.TestCase):
    def test_candidate_and_judge_leak_detection_and_clean_comp_sheet(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Candidate mode catches meta-eval terms and chain-eliciting cues
            bad_prompt = "Build a poster for this eval benchmark and list which skills you applied."
            res_cand = dstack_cli.blind_lint(text=bad_prompt, mode="candidate")
            self.assertFalse(res_cand["ok"])
            kinds = {lk["kind"] for lk in res_cand["leaks"]}
            self.assertIn("meta_eval_term", kinds)
            self.assertIn("chain_eliciting_cue", kinds)

            clean_prompt = "Design a botanical plate poster for alpine lichens on warm rag paper."
            self.assertTrue(dstack_cli.blind_lint(text=clean_prompt, mode="candidate")["ok"])

            # Judge mode catches model names and variant labels, plus forbidden terms
            leaky_dir = root / "judge_pkg"
            leaky_dir.mkdir()
            (leaky_dir / "generalized_notes.md").write_text(
                "Rendered by Claude Opus for the baseline arm.\n", encoding="utf-8"
            )
            p_leak = _run_cli(["blind-lint", str(leaky_dir), "--mode", "judge"])
            self.assertEqual(p_leak.returncode, 1)
            leak_data = json.loads(p_leak.stdout)
            self.assertGreaterEqual(leak_data["leak_count"], 3)

            # Real --blind comp-sheet HTML must pass blind-lint --mode judge with zero leaks
            p1 = _make_plate(root / "secret_proven_alpha.png", bg=(244, 241, 234), fg=(27, 26, 23))
            p2 = _make_plate(root / "secret_wildcard_beta.png", bg=(18, 22, 28), fg=(235, 232, 225))
            blind_html = root / "sealed_sheet.html"
            dstack_cli.comp_sheet(
                [p1, p2],
                blind_html,
                titles=["Proven Alpha", "Wildcard Beta"],
                notes=["note one", "note two"],
                blind=True,
                seed=42,
                key_out=root / "answer_key.json",
            )
            p_clean = _run_cli(
                [
                    "blind-lint",
                    str(blind_html),
                    "--mode",
                    "judge",
                    "--forbidden-terms",
                    "secret_proven_alpha,secret_wildcard_beta,Proven Alpha,Wildcard Beta",
                ]
            )
            self.assertEqual(p_clean.returncode, 0, p_clean.stdout)

    def test_reviewer_mode_flags_history_words_and_model_names(self) -> None:
        history = "round 3 of 5, the previous iteration was fixed"
        p_history = _run_cli(["blind-lint", "--text", history, "--mode", "reviewer"])
        self.assertEqual(p_history.returncode, 1, p_history.stdout)
        data = json.loads(p_history.stdout)
        self.assertEqual(data["mode"], "reviewer")
        self.assertEqual({lk["kind"] for lk in data["leaks"]}, {"history_leak"})
        self.assertEqual(set(data["leaks"][0]["matches"]), {"round", "previous", "iteration", "fixed"})

        # The two older profiles do not know these words, and still pass the same text.
        for mode in ("candidate", "judge"):
            self.assertEqual(_run_cli(["blind-lint", "--text", history, "--mode", mode]).returncode, 0, mode)

        named = f"Rendered by {dstack_cli.BLIND_JUDGE_MODEL_TERMS[0]} for the wall."
        p_model = _run_cli(["blind-lint", "--text", named, "--mode", "reviewer"])
        self.assertEqual(p_model.returncode, 1)
        self.assertEqual([lk["kind"] for lk in json.loads(p_model.stdout)["leaks"]], ["model_name_leak"])

        clean = "Name the one thing your eye lands on first, and give its cells."
        p_clean = _run_cli(["blind-lint", "--text", clean, "--mode", "reviewer", "--forbidden-terms", "tide,line"])
        self.assertEqual(p_clean.returncode, 0, p_clean.stdout)
        p_term = _run_cli(["blind-lint", "--text", "The tide poster.", "--mode", "reviewer", "--forbidden-terms", "tide"])
        self.assertEqual(p_term.returncode, 1)

        p_bad = _run_cli(["blind-lint", "--text", clean, "--mode", "author"])
        self.assertEqual(p_bad.returncode, 2)


class TestGradeABDualPass(unittest.TestCase):
    def test_order_swap_consistency_and_flip_coercion_to_tie(self) -> None:
        key = {
            "seed": 42,
            "cases": {
                "id_01": {"X": "generalized", "Y": "specific", "kind": "ID"},
                "id_02": {"X": "specific", "Y": "generalized", "kind": "ID"},
                "ood_01": {"X": "generalized", "Y": "specific", "kind": "OOD"},
            },
        }
        # Consistent dual-pass wins for B (pass1 X -> pass2 swapped Y both select generalized)
        verdict_consistent = {
            "cases": [
                {"id": "id_01", "prefer": "X", "prefer_swapped": "Y"},
                {"id": "id_02", "prefer": "Y", "prefer_swapped": "X"},
                {"id": "ood_01", "prefer": "X", "prefer_swapped": "Y", "bleed_a": 2, "bleed_b": 0},
            ]
        }
        res_ok = dstack_cli.grade_ab(verdict_consistent, key)
        self.assertEqual(res_ok["decision"], "KEEP")
        self.assertEqual(res_ok["summary"]["dual_pass_cases"], 3)
        self.assertEqual(res_ok["summary"]["order_flips"], 0)
        self.assertEqual(res_ok["summary"]["order_flip_rate"], 0.0)
        self.assertFalse(res_ok["summary"]["position_bias_warning"])

        # Judge always picks left slot "X" on both passes -> position bias flips coerce to tie!
        verdict_biased = {
            "cases": [
                {"id": "id_01", "prefer": "X", "prefer_swapped": "X"},
                {"id": "id_02", "prefer": "X", "prefer_swapped": "X"},
                {"id": "ood_01", "prefer": "X", "prefer_swapped": "Y"},
            ]
        }
        res_flip = dstack_cli.grade_ab(verdict_biased, key)
        self.assertEqual(res_flip["summary"]["order_flips"], 2)
        self.assertAlmostEqual(res_flip["summary"]["order_flip_rate"], 0.6667, places=3)
        self.assertTrue(res_flip["summary"]["position_bias_warning"])
        self.assertEqual(res_flip["summary"]["id_ties"], 2)


class TestLedgerPremiseAndDiagnose(unittest.TestCase):
    def test_premise_warning_and_diagnose_escalations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            clean_lf = Path(tmp) / "clean.jsonl"
            dstack_cli.ledger_add(
                clean_lf,
                rule="T1-bg-grain",
                hypothesis="Add 3.2 std grain",
                verdict="kept",
                operators=["paper-grain"],
                delta_e=2.8,
            )
            p_clean = _run_cli(["ledger", str(clean_lf), "diagnose"])
            self.assertEqual(p_clean.returncode, 0, p_clean.stdout)
            self.assertFalse(json.loads(p_clean.stdout)["action_required"])

            stuck_lf = Path(tmp) / "stuck.jsonl"
            for i in (1, 2):
                p_add = _run_cli(
                    [
                        "ledger",
                        str(stuck_lf),
                        "add",
                        "--rule",
                        "T0-wcag-body",
                        "--premise",
                        "White text fits directly over busy hero photo",
                        "--hypothesis",
                        f"Tweak shadow blur attempt {i}",
                        "--verdict",
                        "reverted",
                        "--delta-e",
                        "1.4",
                        "--override",
                        "T1-calm-ground=0.30:busy-hero",
                    ]
                )
                self.assertEqual(p_add.returncode, 0, p_add.stderr)

            stats = dstack_cli.ledger_stats(stuck_lf)
            self.assertTrue(stats["premise_warning"])
            self.assertEqual(len(stats["mistake_classes"]), 1)
            self.assertEqual(stats["mistake_classes"][0]["rule"], "T0-wcag-body")

            p_diag = _run_cli(["ledger", str(stuck_lf), "diagnose"])
            self.assertEqual(p_diag.returncode, 1)
            diag = json.loads(p_diag.stdout)
            self.assertTrue(diag["action_required"])
            self.assertTrue(diag["premise_warning"])
            self.assertEqual(
                diag["mistake_classes"][0]["recommended_level"],
                "L1: Grammar/Token Architecture",
            )
            self.assertEqual(len(diag["override_fatigue"]), 1)


class TestChromaticPosterPreset(unittest.TestCase):
    def test_2hue_dyad_passes_chromatic_poster_while_rainbow_clutter_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Disciplined 2-hue dyad on jet black (~30% crimson + electric yellow)
            dyad_path = root / "dyad_poster.png"
            im = Image.new("RGB", (180, 240), (7, 7, 7))
            d = ImageDraw.Draw(im)
            d.ellipse((35, 55, 145, 165), fill=(198, 10, 3))
            d.rectangle((6, 15, 32, 220), fill=(247, 248, 6))
            im.save(dyad_path)

            # Fails minimal default (accent_share > 2%)
            p_min = _run_cli(["pixel-audit", str(dyad_path)])
            self.assertEqual(p_min.returncode, 1)

            # Passes chromatic-poster preset (2 hue clusters, fg_de > 40)
            p_chr = _run_cli(["pixel-audit", str(dyad_path), "--preset", "chromatic-poster"])
            self.assertEqual(p_chr.returncode, 0, p_chr.stdout)
            chr_data = json.loads(p_chr.stdout)
            self.assertEqual(chr_data["preset"], "chromatic-poster")
            self.assertEqual(chr_data["chromatic_hue_clusters"], 2)

            # 5-hue rainbow clutter on jet black fails T1-hue-clusters under chromatic-poster
            rainbow_path = root / "rainbow_soup.png"
            im_r = Image.new("RGB", (180, 240), (10, 10, 10))
            dr = ImageDraw.Draw(im_r)
            stripes = [
                (230, 25, 25),    # red
                (245, 230, 15),   # yellow
                (20, 200, 55),    # green
                (10, 185, 235),   # cyan
                (170, 30, 235),   # purple
            ]
            for idx, col in enumerate(stripes):
                y0 = 20 + idx * 36
                dr.rectangle((30, y0, 150, y0 + 28), fill=col)
            im_r.save(rainbow_path)

            p_rain = _run_cli(["pixel-audit", str(rainbow_path), "--preset", "chromatic-poster"])
            self.assertEqual(p_rain.returncode, 1)
            rain_data = json.loads(p_rain.stdout)
            self.assertGreaterEqual(rain_data["chromatic_hue_clusters"], 4)
            rules = [v["rule"] for v in rain_data["violations"]]
            self.assertIn("T1-hue-clusters", rules)


class TestCropCell(unittest.TestCase):
    def test_single_cell_grayscale_and_split_all_for_diversity_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Build a synthetic 3x3 contact sheet with white gutters and 9 distinct colored plates
            sheet_path = root / "sheet_3x3.png"
            sheet = Image.new("RGB", (360, 480), (255, 255, 255))
            draw = ImageDraw.Draw(sheet)
            palette = [
                (244, 241, 234), (12, 14, 18), (180, 88, 56),
                (18, 52, 122), (11, 60, 73), (240, 236, 224),
                (20, 20, 22), (212, 188, 156), (198, 10, 3),
            ]
            idx = 0
            for r in range(3):
                for c in range(3):
                    x0 = c * 120 + 10
                    y0 = r * 160 + 10
                    x1 = (c + 1) * 120 - 10
                    y1 = (r + 1) * 160 - 24
                    draw.rectangle((x0, y0, x1, y1), fill=palette[idx])
                    draw.rectangle((x0 + 25, y0 + 30, x1 - 25, y1 - 30), fill=(245, 245, 245) if idx % 2 else (20, 20, 20))
                    idx += 1
            sheet.save(sheet_path)

            c5 = root / "cell5.png"
            p_one = _run_cli(["crop-cell", str(sheet_path), "--cell", "5", "--out", str(c5)])
            self.assertEqual(p_one.returncode, 0, p_one.stderr)
            self.assertTrue(c5.is_file())

            c5_gray = root / "cell5_gray.png"
            p_gray = _run_cli(["crop-cell", str(sheet_path), "--cell", "5", "--grayscale", "--out", str(c5_gray)])
            self.assertEqual(p_gray.returncode, 0, p_gray.stderr)
            with Image.open(c5_gray) as gim:
                px = gim.getpixel((gim.width // 2, gim.height // 2))
                self.assertEqual(px[0], px[1])
                self.assertEqual(px[1], px[2])

            cells_dir = root / "split_cells"
            p_split = _run_cli(["crop-cell", str(sheet_path), "--split-all", "--out-dir", str(cells_dir)])
            self.assertEqual(p_split.returncode, 0, p_split.stderr)
            split_data = json.loads(p_split.stdout)
            self.assertEqual(split_data["count"], 9)

            # Split tiles feed straight into diversity-check
            p_div = _run_cli(["diversity-check", str(cells_dir), "--min-palette-de", "14.0", "--min-polarity-spread", "0.5"])
            self.assertEqual(p_div.returncode, 0, p_div.stdout)


class TestSafeZone(unittest.TestCase):
    def test_aspect_ratio_validation_and_overlay(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p_34 = _make_plate(root / "cover_34.png", bg=(20, 20, 24), fg=(235, 232, 224), size=(300, 400))
            p_169 = _make_plate(root / "wide_169.png", bg=(20, 20, 24), fg=(235, 232, 224), size=(320, 180))
            ov = root / "safe_overlay.png"

            r_ok = _run_cli([
                "safe-zone", str(p_34), "--ratio", "3:4",
                "--top-band-pct", "12", "--bottom-band-pct", "10",
                "--out-overlay", str(ov),
            ])
            self.assertEqual(r_ok.returncode, 0, r_ok.stdout)
            data = json.loads(r_ok.stdout)
            self.assertTrue(data["ok"])
            self.assertEqual(data["ratio_error_pct"], 0.0)
            self.assertIsNotNone(data["top_band_box_2d"])
            self.assertIsNotNone(data["bottom_band_box_2d"])
            self.assertTrue(ov.is_file())

            r_fail = _run_cli(["safe-zone", str(p_169), "--ratio", "3:4"])
            self.assertEqual(r_fail.returncode, 1)
            self.assertEqual(json.loads(r_fail.stdout)["violations"][0]["rule"], "T0-aspect-ratio")


class TestCollide(unittest.TestCase):
    def test_polar_opposite_generation_balance_and_ledger_habit_avoidance(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out_json = root / "recipes.json"
            p = _run_cli([
                "collide",
                "--subject", "Antique brass chronometer",
                "--n", "9",
                "--seed", "42",
                "--titles", "TICK,GEAR,DIAL,NOON,AXIS,SLICE,BRASS,DUSK,CORE",
                "--out-json", str(out_json),
            ])
            self.assertEqual(p.returncode, 0, p.stderr)
            data = json.loads(p.stdout)
            self.assertTrue(data["ok"])
            self.assertEqual(data["count"], 9)
            self.assertGreaterEqual(data["polarity_balance"]["spread"], 0.65)
            self.assertEqual(len({c["id"] for c in data["cells"]}), 9)
            self.assertIn("TICK", data["contact_sheet_prompt"])
            self.assertIn("ZERO extra unquoted micro-copy", data["contact_sheet_prompt"])
            self.assertTrue(out_json.is_file())

            # With a ledger heavily using 'mist-void' and 'vertical-didone', collide(n=4) avoids them
            lf = root / "habits.jsonl"
            for _ in range(4):
                dstack_cli.ledger_add(
                    lf,
                    rule="O1",
                    hypothesis="repeat mist void",
                    verdict="kept",
                    operators=["mist-void", "vertical-didone"],
                )
            res_avoid = dstack_cli.collide_aesthetics("Chronometer", n=4, seed=42, ledger_path=lf)
            chosen_ids = {c["id"] for c in res_avoid["cells"]}
            self.assertNotIn("mist_void_whisper", chosen_ids)


class TestMatte(unittest.TestCase):
    def test_solid_black_hole_fill_and_optical_translucency(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Solid bowl-like plate on pure black with an interior #000000 shadow pocket
            solid_src = root / "bowl_black.png"
            im = Image.new("RGB", (120, 120), (0, 0, 0))
            draw = ImageDraw.Draw(im)
            draw.rectangle((26, 26, 94, 94), fill=(210, 175, 80))
            draw.rectangle((46, 46, 74, 74), fill=(0, 0, 0))  # interior shadow pocket
            im.save(solid_src)

            solid_out = root / "bowl.webp"
            b64_txt = root / "bowl_uri.txt"
            r_solid = _run_cli([
                "matte", str(solid_src),
                "--out", str(solid_out),
                "--mode", "solid",
                "--bg", "black",
                "--b64-out", str(b64_txt),
            ])
            self.assertEqual(r_solid.returncode, 0, r_solid.stderr)
            d_solid = json.loads(r_solid.stdout)
            self.assertTrue(d_solid["ok"])
            self.assertTrue(solid_out.is_file())
            self.assertTrue(b64_txt.is_file())
            self.assertTrue(b64_txt.read_text(encoding="utf-8").startswith("data:image/webp;base64,"))
            with Image.open(solid_out) as res_im:
                rgba = res_im.convert("RGBA")
                self.assertEqual(rgba.getpixel((2, 2))[3], 0)
                self.assertGreaterEqual(rgba.getpixel((60, 60))[3], 245)  # interior black pocket preserved

            # Optical translucent glass glow plate on pure black
            opt_src = root / "glow_black.png"
            oim = Image.new("RGB", (120, 120), (0, 0, 0))
            odraw = ImageDraw.Draw(oim)
            odraw.rectangle((30, 30, 90, 90), fill=(95, 130, 220))  # translucent mid-level
            odraw.rectangle((50, 50, 70, 70), fill=(255, 240, 220))  # bright core
            oim.save(opt_src)

            opt_out = root / "glow.png"
            r_opt = _run_cli([
                "matte", str(opt_src),
                "--out", str(opt_out),
                "--mode", "optical",
                "--bg", "black",
            ])
            self.assertEqual(r_opt.returncode, 0, r_opt.stderr)
            d_opt = json.loads(r_opt.stdout)
            self.assertGreater(d_opt["translucent_pct"], 5.0)
            with Image.open(opt_out) as res_opt:
                rgba_opt = res_opt.convert("RGBA")
                self.assertEqual(rgba_opt.getpixel((2, 2))[3], 0)
                mid_alpha = rgba_opt.getpixel((38, 38))[3]
                self.assertGreater(mid_alpha, 40)
                self.assertLess(mid_alpha, 250)


class TestSandwich(unittest.TestCase):
    def test_5plane_hybrid_sandwich_and_recipe_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plate = root / "plate.webp"
            Image.new("RGBA", (180, 240), (30, 120, 220, 180)).save(plate, format="WEBP")

            recipes_json = root / "recipes.json"
            _run_cli([
                "collide",
                "--subject", "Studio specimen",
                "--n", "4",
                "--seed", "7",
                "--out-json", str(recipes_json),
            ])

            out_html = root / "cover_sandwich.html"
            r = _run_cli([
                "sandwich",
                "--plate", str(plate),
                "--out", str(out_html),
                "--title", "DRIFT",
                "--substrate", "obsidian",
                "--ink-hex", "#F7F5EF",
                "--recipe-json", str(recipes_json),
            ])
            self.assertEqual(r.returncode, 0, r.stderr)
            data = json.loads(r.stdout)
            self.assertTrue(data["ok"])
            self.assertEqual(data["command"], "sandwich")
            self.assertGreater(data["wcag_contrast"], 10.0)
            self.assertTrue(out_html.is_file())

            html_text = out_html.read_text(encoding="utf-8")
            self.assertNotIn("http://", html_text)
            self.assertNotIn("https://", html_text)
            self.assertIn("data:image/webp;base64,", html_text)
            self.assertIn("<feTurbulence", html_text)
            self.assertIn("prefers-reduced-motion: no-preference", html_text)
            self.assertIn("DRIFT", html_text)


class TestRelief(unittest.TestCase):
    def test_sobel_normal_depth_and_roughness_extraction(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plate = root / "relief_src.png"
            im = Image.new("RGBA", (120, 120), (0, 0, 0, 0))
            draw = ImageDraw.Draw(im)
            draw.ellipse((20, 20, 100, 100), fill=(90, 95, 105, 255))
            draw.line((30, 50, 90, 75), fill=(235, 195, 70, 255), width=4)  # gold Kintsugi ridge
            im.save(plate)

            out_dir = root / "maps"
            b64_out = root / "maps_b64.json"
            r = _run_cli([
                "relief", str(plate),
                "--out-dir", str(out_dir),
                "--prefix", "bowl",
                "--strength", "3.0",
                "--b64-json", str(b64_out),
            ])
            self.assertEqual(r.returncode, 0, r.stderr)
            d = json.loads(r.stdout)
            self.assertTrue(d["ok"])
            self.assertGreater(d["relief_energy"], 0.0)
            self.assertTrue(Path(d["normal_path"]).is_file())
            self.assertTrue(Path(d["depth_path"]).is_file())
            self.assertTrue(Path(d["roughness_path"]).is_file())
            self.assertTrue(b64_out.is_file())
            with Image.open(d["normal_path"]) as n_im:
                self.assertEqual(n_im.mode, "RGB")
                # Exterior alpha==0 pixels should stay flat tangent-space blue (128,128,255)
                self.assertEqual(n_im.getpixel((2, 2)), (128, 128, 255))


class TestTasteManifold(unittest.TestCase):
    def test_taste_manifold_separates_canon_and_neon_slop_and_antipode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            canon1 = _make_plate(root / "canon1.png", bg=(242, 238, 230), fg=(18, 18, 22), grain_sigma=1.5, seed=1)
            canon2 = _make_plate(root / "canon2.png", bg=(14, 15, 20), fg=(225, 52, 42), grain_sigma=1.0, seed=2)
            slop = root / "slop.png"
            # Construct noisy multi-hue neon cyan/magenta cluttered plate across margins
            rng = random.Random(9)
            sim = Image.new("RGB", (120, 160), (20, 0, 40))
            spx = sim.load()
            palette = [(0, 255, 255), (255, 0, 230), (190, 0, 255), (255, 220, 0), (0, 255, 140)]
            for y in range(160):
                for x in range(120):
                    spx[x, y] = palette[(x // 5 + y // 5 + rng.randint(0, 4)) % len(palette)]
            sim.save(slop)

            man = root / "manifold.json"
            self.assertEqual(_run_cli(["taste", str(man), "add", str(canon1), "--pole", "positive", "--label", "LIGHT", "--backend", "local"]).returncode, 0)
            self.assertEqual(_run_cli(["taste", str(man), "add", str(canon2), "--pole", "positive", "--label", "DARK", "--backend", "local"]).returncode, 0)
            self.assertEqual(_run_cli(["taste", str(man), "add", str(slop), "--pole", "negative", "--label", "SLOP", "--backend", "local"]).returncode, 0)

            cand_clean = _make_plate(root / "cand_clean.png", bg=(240, 236, 228), fg=(28, 28, 34), seed=5)
            r_ok = _run_cli(["taste", str(man), "score", str(cand_clean), "--backend", "local"])
            self.assertEqual(r_ok.returncode, 0, r_ok.stdout)
            d_ok = json.loads(r_ok.stdout)
            self.assertFalse(d_ok["in_slop_basin"])
            self.assertGreater(d_ok["taste_pull"], 0.0)

            r_bad = _run_cli(["taste", str(man), "score", str(slop), "--backend", "local"])
            self.assertEqual(r_bad.returncode, 1)
            d_bad = json.loads(r_bad.stdout)
            self.assertTrue(d_bad["in_slop_basin"])

            r_ant = _run_cli(["taste", str(man), "antipode"])
            self.assertEqual(r_ant.returncode, 0, r_ant.stderr)
            d_ant = json.loads(r_ant.stdout)
            self.assertGreater(d_ant["pairwise_distance"], 0.05)


class TestJury(unittest.TestCase):
    def test_calibrated_jury_routes_clean_vs_slop(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            clean = _make_plate(root / "clean.png", bg=(244, 240, 232), fg=(18, 18, 22), size=(150, 200))
            r_clean = _run_cli(["jury", str(clean), "--preset", "editorial", "--backend", "local"])
            self.assertEqual(r_clean.returncode, 0, r_clean.stdout)
            d_clean = json.loads(r_clean.stdout)
            self.assertEqual(d_clean["route"], "SHIP_APPROVED")
            self.assertIn("mean_confidence", d_clean)

            slop = root / "slop.png"
            rng = random.Random(11)
            sim = Image.new("RGB", (150, 200), (0, 255, 255))
            spx = sim.load()
            for y in range(200):
                for x in range(150):
                    spx[x, y] = (255, 0, 240) if ((x // 4 + y // 4 + rng.randint(0, 1)) % 2 == 0) else (0, 255, 255)
            sim.save(slop)
            r_slop = _run_cli(["jury", str(slop), "--preset", "chromatic-poster", "--backend", "local"])
            self.assertEqual(r_slop.returncode, 1)
            d_slop = json.loads(r_slop.stdout)
            self.assertEqual(d_slop["route"], "ANTIPODE_JUMP")


class TestDenseInstrumentPreset(unittest.TestCase):
    def test_dense_instrument_preset_allows_three_semantic_hues_and_blocks_four(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # 160x120 = 19,200 px. Calm paper #F4F2EC + white panels #FFFFFF + crisp dark rules #141519
            # plus 3 small semantic chromatic blocks (20x20 each -> 400 px = 2.08% each, total 6.25% <= 8%)
            im = Image.new("RGB", (160, 120), (244, 242, 236))
            draw = ImageDraw.Draw(im)
            draw.rectangle((10, 10, 74, 110), fill=(255, 255, 255), outline=(20, 21, 25), width=2)
            draw.rectangle((86, 10, 150, 110), fill=(255, 255, 255), outline=(20, 21, 25), width=2)
            draw.rectangle((16, 18, 36, 38), fill=(230, 35, 35))    # ~35deg red
            draw.rectangle((94, 18, 114, 38), fill=(195, 195, 20))  # ~100deg yellow
            draw.rectangle((94, 48, 114, 68), fill=(20, 130, 230))  # ~260deg cobalt-blue
            good_path = root / "dense_ok.png"
            im.save(good_path)

            res_ok = dstack_cli.pixel_audit(good_path, preset="dense-instrument")
            self.assertTrue(res_ok["ok"], res_ok)
            self.assertTrue(res_ok["tier0_pass"])
            self.assertTrue(res_ok["tier1_pass"])
            self.assertLessEqual(res_ok["chromatic_hue_clusters"], 3)
            self.assertLessEqual(res_ok["accent_share"], 0.08)

            # Add a 4th distinct high-chroma hue (magenta #E119D2, ~330deg) -> violates max_hue_clusters=3
            im4 = im.copy()
            d4 = ImageDraw.Draw(im4)
            d4.rectangle((16, 48, 36, 68), fill=(225, 25, 210))
            bad4_path = root / "dense_4hues.png"
            im4.save(bad4_path)
            res_4h = dstack_cli.pixel_audit(bad4_path, preset="dense-instrument")
            self.assertFalse(res_4h["ok"])
            self.assertFalse(res_4h["tier1_pass"])
            self.assertGreater(res_4h["chromatic_hue_clusters"], 3)

            # Low figure-ground separation must STILL fail Tier 0 even with T1 overrides
            flat_bad = _make_plate(root / "low_fg.png", bg=(128, 128, 128), fg=(131, 131, 131))
            res_t0 = dstack_cli.pixel_audit(
                flat_bad, preset="dense-instrument", overrides=["min_calm=0.10:test"]
            )
            self.assertFalse(res_t0["tier0_pass"])
            self.assertFalse(res_t0["ok"])


class TestVisualGenome(unittest.TestCase):
    def test_genome_axes_compatibility_budget_transgression_and_forks(self) -> None:
        import dstack_genome

        atoms = dstack_genome.list_atoms()
        self.assertTrue(atoms["ok"])
        for ax in ("G", "T", "C", "S", "O", "X"):
            self.assertIn(ax, atoms["axes"])
        self.assertGreaterEqual(len(atoms["reference_genomes"]), 5)

        valid_braun = dstack_genome.validate_genome(
            dstack_genome.REFERENCE_GENOMES["braun-ulm-schematic"], budget=3.0
        )
        self.assertTrue(valid_braun["ok"], valid_braun)
        self.assertLessEqual(valid_braun["total_energy"], 3.0)

        # Incompatible cross-axis pair check (hand-brushed-counterpoint x exploded-plane-cutaway)
        bad_pair = {
            "preset": "dense-instrument",
            "genes": {
                "G": "axonometric-cutaway",
                "T": "hand-brushed-counterpoint",
                "C": "semantic-3-role",
                "S": "clinical-zero-grain",
                "O": "exploded-plane-cutaway",
                "X": "micro-vs-monumental-15-1",
            },
        }
        v_pair = dstack_genome.validate_genome(bad_pair, budget=3.5)
        self.assertFalse(v_pair["ok"])
        self.assertTrue(any("Incompatible" in e for e in v_pair["errors"]))

        # Over-budget check
        v_budget = dstack_genome.validate_genome(
            dstack_genome.REFERENCE_GENOMES["braun-ulm-schematic"], budget=1.2
        )
        self.assertFalse(v_budget["ok"])
        self.assertTrue(any("Budget exceeded" in e for e in v_budget["errors"]))

        # Tier 0 transgression must ALWAYS be rejected
        t0_bad = dict(dstack_genome.REFERENCE_GENOMES["braun-ulm-schematic"])
        t0_bad["transgression"] = {
            "rule": "T0-wcag-body",
            "override_flag": "contrast=2.0",
            "compensation_note": "Trying to break Tier 0 contrast illegally.",
        }
        v_t0 = dstack_genome.validate_genome(t0_bad, budget=3.0)
        self.assertFalse(v_t0["ok"])
        self.assertTrue(any("Tier 0" in e for e in v_t0["errors"]))

        # Compensated Tier 1 transgression passes cleanly
        t1_ok = dstack_genome.validate_genome(
            dstack_genome.REFERENCE_GENOMES["tufte-phase-terrain"], budget=3.0
        )
        self.assertTrue(t1_ok["ok"], t1_ok)
        self.assertEqual(t1_ok["transgression_cost"], 0.20)
        self.assertEqual(len(t1_ok["override_flags"]), 1)

        # 3-fork Guided Micro-Evolution in both modes
        for mode in ("md-visual", "poster"):
            evolved = dstack_genome.spawn_three_forks("Architecture Map", mode=mode, budget=3.0)
            self.assertTrue(evolved["ok"])
            self.assertEqual(evolved["fork_count"], 3)
            hero_ops = [f["genes"]["O"] for f in evolved["forks"]]
            self.assertEqual(len(set(hero_ops)), 3)


class TestGenomeConditionedJury(unittest.TestCase):
    def test_jury_uses_genome_preset_and_transgression_questions(self) -> None:
        import dstack_darkroom
        import dstack_genome

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plate = _make_plate(root / "terrain.png", bg=(244, 239, 230), fg=(143, 34, 45), size=(150, 200))
            fork_c = dstack_genome.spawn_three_forks("Test Terrain", mode="md-visual")["forks"][2]
            res = dstack_darkroom.calibrate_jury(
                plate, preset="minimal", genome=fork_c, backend="local"
            )
            self.assertEqual(res["preset"], fork_c["preset"])
            self.assertEqual(res["genome_id"], fork_c["id"])
            self.assertIn("route", res)
            self.assertIn("t0_legibility", res["answers"])
            self.assertEqual(res["route"], "SHIP_APPROVED")


class TestLibBridgeAndTooling(unittest.TestCase):
    @requires_browser
    def test_new_cli_help_flags_and_tooling_pipeline(self) -> None:
        new_help_invocations = [
            ["genome", "--help"],
            ["genome", "list-atoms", "--help"],
            ["genome", "validate", "--help"],
            ["genome", "evolve", "--help"],
            ["md-ast", "--help"],
            ["precompute", "--help"],
            ["dom-audit", "--help"],
            ["gate-render", "--help"],
        ]
        for args in new_help_invocations:
            with tempfile.TemporaryDirectory() as tmp:
                tmp_path = Path(tmp)
                proc = _run_cli(args, cwd=tmp_path)
                self.assertEqual(proc.returncode, 0, f"{args} stderr: {proc.stderr}")
                self.assertEqual(list(tmp_path.iterdir()), [], f"{args} wrote to CWD")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ir_path = root / "doc_ir.json"
            proc_ast = _run_cli(["md-ast", str(RUBRICS_MD), "--ir-out", str(ir_path)])
            self.assertEqual(proc_ast.returncode, 0, proc_ast.stderr)
            d_ast = json.loads(proc_ast.stdout)
            self.assertTrue(d_ast["ok"])
            self.assertEqual(len(d_ast["documents"]), 1)
            self.assertGreater(len(d_ast["documents"][0]["headings"]), 0)
            self.assertIn("T0-wcag-body", d_ast["documents"][0]["rule_ids"])
            self.assertTrue(ir_path.is_file())

            forks_path = root / "forks.json"
            proc_ev = _run_cli([
                "genome", "evolve", "--subject", "Spec Test", "--mode", "md-visual", "--out", str(forks_path)
            ])
            self.assertEqual(proc_ev.returncode, 0, proc_ev.stderr)
            fork_a_path = root / "fork_a.json"
            fork_a = json.loads(forks_path.read_text(encoding="utf-8"))["forks"][0]
            fork_a_path.write_text(json.dumps(fork_a), encoding="utf-8")

            pre_dir = root / "pre"
            proc_pre = _run_cli([
                "precompute", "--genome", str(fork_a_path), "--ir", str(ir_path), "--out-dir", str(pre_dir)
            ])
            self.assertEqual(proc_pre.returncode, 0, proc_pre.stderr)
            bundle = json.loads((pre_dir / "precomputed_libs.json").read_text(encoding="utf-8"))
            self.assertIn("graph", bundle["elk_layout"])
            self.assertIn("apca_verified", bundle["palette_tokens"])
            self.assertTrue(bundle["headline_outline"]["path_d"].startswith("M"))
            self.assertGreater(len(bundle["contour_terrain"]["contours"]), 0)
            self.assertIn("center", bundle["calm_pocket"])

            # dom-audit clean HTML vs overlapping HTML
            clean_html = root / "clean.html"
            clean_html.write_text(
                """<!DOCTYPE html><html><head><style>html,body{margin:0;width:600px;height:400px;overflow:hidden;position:relative;background:#F4F2EC;}svg{display:block;}</style></head><body>
                <svg width="600" height="400"><rect x="20" y="20" width="200" height="80" fill="#FFFFFF" stroke="#141519"/></svg>
                <div style="position:absolute;left:36px;top:36px;color:#141519;font:16px sans-serif;">Clean Header</div>
                <div style="position:absolute;left:36px;top:160px;color:#141519;font:14px sans-serif;">Clear Body</div>
                <script>window.__DSTACK_READY__=true;</script></body></html>""",
                encoding="utf-8",
            )
            proc_clean = _run_cli(["dom-audit", str(clean_html), "--viewport", "600x400", "--out-png", str(root / "clean.png")])
            self.assertEqual(proc_clean.returncode, 0, proc_clean.stdout)
            d_clean = json.loads(proc_clean.stdout)
            self.assertTrue(d_clean["ok"])
            self.assertEqual(d_clean["overlap_count"], 0)

            overlap_html = root / "overlap.html"
            overlap_html.write_text(
                """<!DOCTYPE html><html><head><style>html,body{margin:0;width:600px;height:400px;overflow:hidden;position:relative;background:#F4F2EC;}svg{display:block;}</style></head><body>
                <svg width="600" height="400"></svg>
                <div style="position:absolute;left:40px;top:40px;font:18px sans-serif;">First Colliding Label</div>
                <div style="position:absolute;left:45px;top:42px;font:18px sans-serif;">Second Colliding Label</div>
                <script>window.__DSTACK_READY__=true;</script></body></html>""",
                encoding="utf-8",
            )
            proc_ov = _run_cli(["dom-audit", str(overlap_html), "--viewport", "600x400", "--out-png", str(root / "overlap.png")])
            self.assertEqual(proc_ov.returncode, 1, proc_ov.stdout)
            d_ov = json.loads(proc_ov.stdout)
            self.assertFalse(d_ov["ok"])
            self.assertGreaterEqual(d_ov["overlap_count"], 1)


class TestNanoBanana3OpticalDarkroom(unittest.TestCase):
    def test_nb3_help_flags_zero_cwd_writes(self) -> None:
        for args in (["decompose", "--help"], ["svg-layer", "--help"], ["rebake", "--help"]):
            with tempfile.TemporaryDirectory() as tmp:
                tmp_path = Path(tmp)
                proc = _run_cli(args, cwd=tmp_path)
                self.assertEqual(proc.returncode, 0, f"{args} stderr: {proc.stderr}")
                self.assertEqual(list(tmp_path.iterdir()), [], f"{args} wrote to CWD")

    def test_decompose_local_offline_and_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plate = _make_plate(root / "scene.png", bg=(242, 238, 229), fg=(28, 62, 130), size=(120, 160))
            out_dir = root / "layers"
            proc = _run_cli(["decompose", str(plate), "--out-dir", str(out_dir), "--backend", "local", "--prefix", "scene"])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            res = json.loads(proc.stdout)
            self.assertTrue(res["ok"])
            self.assertEqual(res["layer_count"], 2)
            self.assertEqual(res["layers"][0]["mode"], "RGB")
            self.assertEqual(res["layers"][1]["mode"], "RGBA")
            self.assertGreater(res["layers"][1]["transparent_pct"], 40.0)
            self.assertEqual(len(res["layers"][1]["alpha_bbox_norm"]), 4)
            self.assertTrue((out_dir / "layers_manifest.json").is_file())

    def test_svg_layer_cdn_strip_and_dom_parser(self) -> None:
        import dstack_darkroom

        sample_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 864 1152">
          <defs>
            <style>@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;700&display=swap');</style>
            <mask id="inside-prism-mask"><rect width="100%" height="100%" fill="white"/></mask>
            <filter id="refract"><feDisplacementMap in="SourceGraphic" scale="16"/></filter>
          </defs>
          <g id="bg-layer"><rect width="864" height="1152" fill="#F4EFE6"/></g>
          <g id="type-layer" style="mix-blend-mode: multiply;"><text x="80" y="160">PRISM 03</text></g>
        </svg>"""
        cleaned, report = dstack_darkroom.sanitize_and_inspect_svg(sample_svg, strip_cdn=True)
        self.assertTrue(report["zero_cdn_clean"])
        self.assertEqual(report["stripped_cdn_count"], 1)
        self.assertNotIn("fonts.googleapis.com", cleaned)
        self.assertEqual(report["text_count"], 1)
        self.assertEqual(report["layer_ids"], ["bg-layer", "type-layer"])
        self.assertEqual(report["mask_ids"], ["inside-prism-mask"])
        self.assertTrue(report["has_displacement_map"])
        self.assertTrue(report["has_blend_mode"])

    def test_sandwich_bg_plate_and_optical_pass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bg_img = _make_plate(root / "L0_bg.png", bg=(244, 239, 230), fg=None, size=(120, 160))
            fg = Image.new("RGBA", (120, 160), (0, 0, 0, 0))
            draw = ImageDraw.Draw(fg)
            draw.ellipse((24, 36, 96, 124), fill=(210, 200, 185, 165))
            fg_path = root / "L3_veil.png"
            fg.save(fg_path)

            out_html = root / "optical_sandwich.html"
            proc = _run_cli([
                "sandwich",
                "--plate", str(fg_path),
                "--bg-plate", str(bg_img),
                "--optical-pass",
                "--title", "QUIET",
                "--substrate", "cotton",
                "--out", str(out_html),
            ])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            res = json.loads(proc.stdout)
            self.assertTrue(res["ok"])
            self.assertTrue(res["optical_pass"])
            self.assertEqual(res["normal_map"], "auto_extracted_sobel_normal")
            html_txt = out_html.read_text(encoding="utf-8")
            self.assertIn("z0-bg-plate", html_txt)
            self.assertIn("mix-blend-mode: multiply", html_txt)
            self.assertIn("<feDisplacementMap", html_txt)
            self.assertIn("dstack-z5-film", html_txt)
            self.assertIn("btn-optical", html_txt)
            self.assertNotIn("https://", html_txt)
            self.assertNotIn("http://", html_txt)


class TestThreeBridgesAndDeck(unittest.TestCase):
    def test_bridge_help_flags_zero_cwd_writes(self) -> None:
        for args in (["three-stage", "--help"], ["deck", "--help"], ["clay-bake", "--help"]):
            with tempfile.TemporaryDirectory() as tmp:
                tmp_path = Path(tmp)
                proc = _run_cli(args, cwd=tmp_path)
                self.assertEqual(proc.returncode, 0, f"{args} stderr: {proc.stderr}")
                self.assertEqual(list(tmp_path.iterdir()), [], f"{args} wrote to CWD")

    @requires_browser
    def test_three_stage_and_deck_and_clay_bake_offline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            l0 = _make_plate(root / "L0_bg.png", bg=(242, 237, 228), fg=None, size=(160, 200))
            fg = Image.new("RGBA", (160, 200), (0, 0, 0, 0))
            draw = ImageDraw.Draw(fg)
            draw.ellipse((32, 40, 128, 160), fill=(210, 140, 118, 175))
            l1 = root / "L1_veil.png"
            fg.save(l1)

            # 1. three-stage
            stage_html = root / "stage.html"
            p_ts = _run_cli([
                "three-stage",
                "--layers", f"{l0},{l1}",
                "--out", str(stage_html),
                "--title", "TEST STAGE",
                "--hero-mesh", "prism",
                "--max-dim", "256",
            ])
            self.assertEqual(p_ts.returncode, 0, p_ts.stderr)
            r_ts = json.loads(p_ts.stdout)
            self.assertTrue(r_ts["ok"])
            self.assertEqual(r_ts["layer_count"], 2)
            st_txt = stage_html.read_text(encoding="utf-8")
            self.assertIn("PMREMGenerator", st_txt)
            self.assertIn("ShadowMaterial", st_txt)
            self.assertIn("THREE.NoColorSpace", st_txt)
            self.assertIn("window.renderAt", st_txt)
            self.assertNotIn("https://", st_txt)

            # 2. deck
            deck_md = root / "keynote.md"
            deck_md.write_text(
                """# Optical Architecture Keynote

## QUIET LIGHT
<!-- archetype: hero-optical -->
Three.js spatial truth paired with Nano Banana 3 material optics.
> Opening frame showing silk refraction over cotton rag.

## Pipeline Architecture
<!-- archetype: system-elk -->
- Epistemology Probe -> Visual Genome
- Visual Genome -> Decomposed Layers
- Decomposed Layers -> Optical Stage
- Optical Stage -> Pixel Court Jury

## Perceptual Manifold
<!-- archetype: data-contour -->
<!-- metric: ΔE >= 28 · M50 <= 0.12 -->
- Contrastive T+ canon vs T- slop repulsion.
- Confidence-gated routing with 0 output tokens.

## Live Optical Coupling
<!-- archetype: counterfactual -->
<!-- counterfactual: Normal-Map Refraction Intensity -->
- Drag to inspect cohesion vs geometry lock in real time.
""",
                encoding="utf-8",
            )
            deck_html = root / "deck.html"
            p_dk = _run_cli([
                "deck",
                str(deck_md),
                "--out", str(deck_html),
                "--hero-plate", str(l1),
                "--hero-bg", str(l0),
            ])
            self.assertEqual(p_dk.returncode, 0, p_dk.stderr)
            r_dk = json.loads(p_dk.stdout)
            self.assertTrue(r_dk["ok"])
            self.assertEqual(r_dk["slide_count"], 4)
            dk_txt = deck_html.read_text(encoding="utf-8")
            self.assertIn("<feDisplacementMap", dk_txt)
            self.assertIn("elk-svg", dk_txt)
            self.assertIn("ΔE >= 28 · M50 <= 0.12".replace(">", "&gt;").replace("<", "&lt;"), dk_txt)
            self.assertIn("Normal-Map Refraction Intensity", dk_txt)
            self.assertNotIn("Slop Risk", dk_txt)
            self.assertNotIn("PHASE-SPACE FIELD", dk_txt)
            self.assertNotIn("https://", dk_txt)

            # 3. clay-bake (offline local backend)
            cb_dir = root / "clay_out"
            p_cb = _run_cli([
                "clay-bake",
                "--out-dir", str(cb_dir),
                "--geometry", "prism",
                "--backend", "local",
                "--angle-deg", "20",
            ])
            self.assertEqual(p_cb.returncode, 0, p_cb.stderr)
            r_cb = json.loads(p_cb.stdout)
            self.assertTrue(r_cb["ok"])
            self.assertTrue(Path(r_cb["clay_path"]).is_file())
            self.assertTrue(Path(r_cb["depth_path"]).is_file())
            self.assertTrue(Path(r_cb["baked_path"]).is_file())
            self.assertTrue(Path(r_cb["viewer_html"]).is_file())
            vw_txt = Path(r_cb["viewer_html"]).read_text(encoding="utf-8")
            self.assertIn("uProjView", vw_txt)
            self.assertNotIn("https://", vw_txt)


class TestProductModesA11yAndDesignMd(unittest.TestCase):
    def test_product_help_flags_zero_cwd_writes(self) -> None:
        for args in (
            ["design-md", "--help"],
            ["steer", "--help"],
            ["dom-audit", "--help"],
            ["gate-render", "--help"],
        ):
            with tempfile.TemporaryDirectory() as tmp:
                tmp_path = Path(tmp)
                proc = _run_cli(args, cwd=tmp_path)
                self.assertEqual(proc.returncode, 0, f"{args} stderr: {proc.stderr}")
                self.assertEqual(list(tmp_path.iterdir()), [], f"{args} wrote to CWD")
                if args[0] in ("dom-audit", "gate-render"):
                    self.assertIn("--responsive", proc.stdout)
                    self.assertIn("--a11y", proc.stdout)

    def test_design_md_extracts_tokens_wcag_and_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "app_src"
            src.mkdir()
            (src / "tokens.css").write_text(
                """
:root {
  --bg-ground: #F6F3EC;
  --ink-primary: #141413;
  --accent-signal: #C83E2B;
  --radius-card: 6px;
}
body {
  background: #F6F3EC;
  color: #141413;
  font-family: "IBM Plex Sans", system-ui, sans-serif;
  font-size: 15px;
}
@media (max-width: 768px) { .sidebar { display: none; } }
@media (prefers-reduced-motion: reduce) { * { transition: none; } }
""",
                encoding="utf-8",
            )
            (src / "dashboard.html").write_text(
                """<main class="dashboard"><aside class="sidebar"></aside><table><tr><td>42.1</td></tr></table></main>""",
                encoding="utf-8",
            )
            out_md = root / "DESIGN.md"
            out_json = root / "design_tokens.json"
            proc = _run_cli([
                "design-md",
                str(src),
                "--out", str(out_md),
                "--json-out", str(out_json),
                "--name", "Telemetry Ops",
            ])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            res = json.loads(proc.stdout)
            self.assertTrue(res["ok"])
            self.assertEqual(res["inferred_surface_mode"], "operate")
            self.assertEqual(res["audit_preset"], "dense-instrument")
            self.assertEqual(res["roles"]["ground"], "#F6F3EC")
            self.assertEqual(res["roles"]["ink"], "#141413")
            self.assertEqual(res["roles"]["accent"], "#C83E2B")
            self.assertTrue(res["has_media_queries"])
            self.assertTrue(res["has_reduced_motion"])
            self.assertEqual(res["contrast_warnings"], [])
            self.assertTrue(out_md.is_file())
            self.assertTrue(out_json.is_file())
            md_txt = out_md.read_text(encoding="utf-8")
            self.assertIn("# DESIGN.md — Telemetry Ops", md_txt)
            self.assertIn("`operate`", md_txt)
            self.assertIn("`#F6F3EC`", md_txt)
            self.assertIn("`PASS`", md_txt)

    def test_steer_verbs_modes_dials_and_genome_patch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            g_file = root / "genome.json"
            g_file.write_text(json.dumps({"id": "g_ops_1", "preset": "editorial"}), encoding="utf-8")

            proc = _run_cli([
                "steer",
                "harden",
                "--mode", "operate",
                "--variance", "2",
                "--density", "8",
                "--motion", "2",
                "--genome", str(g_file),
            ])
            self.assertEqual(proc.returncode, 0, proc.stderr)
            res = json.loads(proc.stdout)
            self.assertTrue(res["ok"])
            self.assertEqual(res["verb"], "harden")
            self.assertEqual(res["surface_mode"], "operate")
            self.assertEqual(res["audit_preset"], "dense-instrument")
            self.assertEqual(res["dials"], {"variance": 2, "density": 8, "motion": 2})
            self.assertEqual(res["genome_patch"]["source_genome_id"], "g_ops_1")
            self.assertFalse(res["genome_patch"]["allow_one_t1_break"])

            # Invalid dial bounds -> exit 2
            bad = _run_cli(["steer", "bolder", "--variance", "15"])
            self.assertEqual(bad.returncode, 2)

    @requires_browser
    def test_dom_audit_responsive_and_a11y_pass_and_fail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            good_html = root / "good_app.html"
            good_html.write_text(
                """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { background: #F4F1EA; color: #161513; font: 16px/1.55 system-ui, sans-serif; padding: 24px; }
  main { max-width: 960px; margin: 0 auto; display: flex; flex-direction: column; gap: 16px; }
  button { min-width: 140px; min-height: 48px; padding: 12px 20px; font-size: 15px; background: #161513; color: #F4F1EA; border: none; }
  @media (prefers-reduced-motion: reduce) { * { transition: none !important; } }
</style></head>
<body><main>
  <h1>Operational Telemetry</h1>
  <p>Clean responsive layout with readable 16px body text and proper 48px touch targets.</p>
  <button type="button">Run Diagnostics</button>
</main></body></html>""",
                encoding="utf-8",
            )
            good_png = root / "good.png"
            p_good = _run_cli(["dom-audit", str(good_html), "--responsive", "--a11y", "--out-png", str(good_png)])
            self.assertEqual(p_good.returncode, 0, p_good.stdout + p_good.stderr)
            r_good = json.loads(p_good.stdout)
            self.assertTrue(r_good["ok"], r_good)
            self.assertTrue(r_good["responsive"])
            self.assertEqual(len(r_good["responsive_viewports"]), 3)
            self.assertTrue(r_good["a11y"]["ok"])
            self.assertTrue(r_good["a11y"]["primary"]["has_reduced_motion_css"])
            self.assertTrue(good_png.is_file())
            self.assertTrue((root / "good_768.png").is_file())
            self.assertTrue((root / "good_390.png").is_file())

            bad_html = root / "bad_app.html"
            bad_html.write_text(
                """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<style>
  body { margin: 0; width: 640px; }
  p { font-size: 9px; }
  button { width: 16px; height: 16px; padding: 0; }
</style></head>
<body>
  <img src="data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw==" width="40" height="40">
  <button type="button"></button>
  <p>Microscopic 9px copy with horizontal overflow on 390px mobile.</p>
</body></html>""",
                encoding="utf-8",
            )
            p_bad = _run_cli(["dom-audit", str(bad_html), "--responsive", "--a11y", "--out-png", str(root / "bad.png")])
            self.assertEqual(p_bad.returncode, 1, p_bad.stdout + p_bad.stderr)
            r_bad = json.loads(p_bad.stdout)
            self.assertFalse(r_bad["ok"])
            self.assertFalse(r_bad["a11y"]["ok"])
            rules = {v["rule"] for v in r_bad["a11y"]["violations"]}
            self.assertIn("a11y-img-alt", rules)
            self.assertIn("a11y-control-label", rules)
            self.assertIn("a11y-tap-target", rules)
            self.assertIn("a11y-body-font-floor", rules)
            # Mobile 390px viewport catches horizontal overflow
            mobile_rep = [vp for vp in r_bad["responsive_viewports"] if vp["viewport"][0] == 390][0]
            self.assertGreater(mobile_rep["overflow_x_px"], 100)


class TestConceptFirstAndAntiCliche(unittest.TestCase):
    def test_stage0_help_flags_zero_cwd_writes(self) -> None:
        for args in (["concept-check", "--help"], ["pitch-worlds", "--help"]):
            with tempfile.TemporaryDirectory() as tmp:
                tmp_path = Path(tmp)
                proc = _run_cli(args, cwd=tmp_path)
                self.assertEqual(proc.returncode, 0, f"{args} stderr: {proc.stderr}")
                self.assertEqual(list(tmp_path.iterdir()), [], f"{args} wrote to CWD")

    def test_concept_check_rejects_beige_props_and_passes_narrative_wit(self) -> None:
        beige_prompt = (
            "Minimalist gallery plinth with a fluted crystal prism and amber glass sphere on an "
            "obsidian slate table in north-window atelier daylight, plus a 2-column card grid and telemetry strip."
        )
        p_fail = _run_cli(["concept-check", "--text", beige_prompt, "--presentation"])
        self.assertEqual(p_fail.returncode, 1)
        r_fail = json.loads(p_fail.stdout)
        self.assertFalse(r_fail["ok"])
        self.assertEqual(r_fail["verdict"], "REJECT_GENERIC_PROP")
        rules = {v["rule"] for v in r_fail["violations"]}
        self.assertIn("C0-cliche-beige-prop", rules)
        self.assertIn("C0-hide-the-text-fail", rules)
        self.assertIn("C0-anti-dashboard-slide", rules)

        strong_concept = (
            "New Yorker style editorial illustration of a frantic 1960s telephone switchboard operator "
            "tangled in 100 chaotic red patch cords on the left, contrasting with a calm conductor "
            "snapping one clean universal plug into a neat wall of sockets on the right."
        )
        p_pass = _run_cli(["concept-check", "--text", strong_concept, "--presentation"])
        self.assertEqual(p_pass.returncode, 0, p_pass.stdout + p_pass.stderr)
        r_pass = json.loads(p_pass.stdout)
        self.assertTrue(r_pass["ok"])
        self.assertEqual(r_pass["verdict"], "PASS_CONCEPT")

    def test_pitch_worlds_and_expressive_narrative_preset(self) -> None:
        p_pw = _run_cli(["pitch-worlds", "Evolution of AI Agents"])
        self.assertEqual(p_pw.returncode, 0, p_pw.stderr)
        r_pw = json.loads(p_pw.stdout)
        self.assertTrue(r_pw["ok"])
        self.assertEqual(r_pw["world_count"], 4)
        ids = {w["id"] for w in r_pw["worlds"]}
        self.assertEqual(len(ids), r_pw["world_count"])
        for world in r_pw["worlds"]:
            self.assertIn(world["evidence"], r_pw["subject"])
            self.assertTrue(world["proof"])

        # Verify expressive-narrative preset allows vibrant multi-hue full-bleed art
        with tempfile.TemporaryDirectory() as tmp:
            vivid = Path(tmp) / "vivid.png"
            img = Image.new("RGB", (160, 120), (242, 232, 200))
            draw = ImageDraw.Draw(img)
            draw.rectangle((0, 0, 40, 120), fill=(215, 45, 38))
            draw.rectangle((40, 0, 80, 120), fill=(30, 95, 195))
            draw.rectangle((80, 0, 120, 120), fill=(235, 185, 25))
            draw.rectangle((120, 0, 160, 120), fill=(32, 145, 78))
            img.save(vivid)
            p_ex = _run_cli(["pixel-audit", str(vivid), "--preset", "expressive-narrative"])
            self.assertEqual(p_ex.returncode, 0, p_ex.stdout + p_ex.stderr)
            r_ex = json.loads(p_ex.stdout)
            self.assertTrue(r_ex["ok"], r_ex)


class TestCinemaEngine(unittest.TestCase):
    def test_cinema_help_flags_zero_cwd_writes(self) -> None:
        for args in (
            ["cinema-scaffold", "--help"],
            ["cinema-bundle", "--help"],
            ["cinema-qa", "--help"],
        ):
            with tempfile.TemporaryDirectory() as tmp:
                tmp_path = Path(tmp)
                proc = _run_cli(args, cwd=tmp_path)
                self.assertEqual(proc.returncode, 0, f"{args} stderr: {proc.stderr}")
                self.assertEqual(list(tmp_path.iterdir()), [], f"{args} wrote to CWD")

    @requires_browser
    def test_cinema_scaffold_bundle_and_webgl_qa_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proj = root / "mini_talk"
            p_sc = _run_cli(["cinema-scaffold", str(proj), "--title", "Mini 3D Test"])
            self.assertEqual(p_sc.returncode, 0, p_sc.stderr)
            r_sc = json.loads(p_sc.stdout)
            self.assertTrue(r_sc["ok"])
            self.assertEqual(r_sc["scene_count"], 3)

            out_html = root / "mini_talk.html"
            p_bn = _run_cli(["cinema-bundle", str(proj), "--out", str(out_html)])
            self.assertEqual(p_bn.returncode, 0, p_bn.stderr)
            r_bn = json.loads(p_bn.stdout)
            self.assertTrue(r_bn["ok"])
            self.assertTrue(r_bn["zero_cdn"])
            self.assertTrue(out_html.is_file())

            qa_dir = root / "qa_out"
            p_qa = _run_cli(["cinema-qa", str(out_html), "--out-dir", str(qa_dir), "--viewport", "640x360"])
            self.assertEqual(p_qa.returncode, 0, p_qa.stdout + p_qa.stderr)
            r_qa = json.loads(p_qa.stdout)
            self.assertTrue(r_qa["ok"], r_qa)
            self.assertTrue(r_qa["cross_skill_bus_ok"], r_qa)
            self.assertTrue(r_qa["taste_gate_ok"], r_qa)
            self.assertEqual(r_qa["console_errors"], [])
            self.assertEqual(r_qa["page_errors"], [])
            self.assertEqual(r_qa["flat_frames"], [])
            # 3 scenes * 2 beats + 2 transitions = 8 captured frames
            self.assertEqual(r_qa["frame_count"], 8)
            self.assertTrue(Path(r_qa["sheet_path"]).is_file())


class TestQueryConditionedConceptAndInterop(unittest.TestCase):
    def test_query_earns_domain_motifs_while_unprompted_defaults_are_flagged(self) -> None:
        # 1. Unprompted sci-fi plasma core on an unrelated query is flagged as unearned default
        scifi_draft = "A glowing plasma core inside a gyroscopic ring with a floating hud pill."
        p_unearned = _run_cli([
            "concept-check",
            "--text",
            scifi_draft,
            "--query",
            "Quarterly retail accounting workflow",
            "--presentation",
        ])
        self.assertEqual(p_unearned.returncode, 1)
        rules = {v["rule"] for v in json.loads(p_unearned.stdout)["violations"]}
        self.assertIn("C0-unearned-scifi-default", rules)

        # 2. The EXACT same plasma core & torus PASSES when earned by the user's query (e.g. Tokamak fusion)!
        fusion_draft = "A glowing plasma core confined inside a magnetic torus chamber."
        p_earned_fusion = _run_cli([
            "concept-check",
            "--text",
            fusion_draft,
            "--query",
            "Explain Tokamak nuclear fusion plasma confinement",
            "--presentation",
        ])
        self.assertEqual(p_earned_fusion.returncode, 0, p_earned_fusion.stdout)
        self.assertTrue(json.loads(p_earned_fusion.stdout)["ok"])

        # 3. Travertine plinth & glass prism PASS when earned by an architecture/stone/optics query!
        arch_draft = "Sunlight passing through a glass prism onto a travertine plinth."
        p_earned_arch = _run_cli([
            "concept-check",
            "--text",
            arch_draft,
            "--query",
            "Roman travertine stone architecture and glass optics exhibition",
        ])
        self.assertEqual(p_earned_arch.returncode, 0, p_earned_arch.stdout)
        self.assertTrue(json.loads(p_earned_arch.stdout)["ok"])

    def test_pstack_ledger_export_tsv(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            lf = root / "visual.jsonl"
            dstack_cli.ledger_add(
                lf,
                rule="Q0-query-alignment",
                premise="Derive lighting and materiality from the user's query",
                hypothesis="Add PMREM IBL and soft shadows matched to chosen world",
                verdict="kept",
                operators=["pmrem-ibl", "pcf-shadow"],
                delta_e=18.4,
            )
            tsv_out = root / "decisions.tsv"
            p_tsv = _run_cli(["ledger", str(lf), "export-tsv", "--out", str(tsv_out)])
            self.assertEqual(p_tsv.returncode, 0, p_tsv.stdout)
            tsv_lines = tsv_out.read_text(encoding="utf-8").strip().splitlines()
            self.assertEqual(tsv_lines[0], "ts\tphase\tdecision\twhy\tevidence\tresult")
            self.assertEqual(len(tsv_lines), 2)
            self.assertIn("Q0-query-alignment", tsv_lines[1])
            self.assertIn("kept", tsv_lines[1])

    def test_technical_causal_writing_gate(self) -> None:
        # 1. Empty bumper-sticker slogans fail --technical with C0-slogan-starvation
        p_slogan = _run_cli([
            "concept-check",
            "--text",
            "One call. Then it stops. One standard plug. A raw model scatters.",
            "--query",
            "Explain autoregressive LLMs, tool calling, MCP, and harnesses",
            "--technical",
        ])
        self.assertEqual(p_slogan.returncode, 1)
        rules = {v["rule"] for v in json.loads(p_slogan.stdout)["violations"]}
        self.assertIn("C0-slogan-starvation", rules)

        # 2. First-principles causal mechanism chain passes --technical cleanly
        p_causal = _run_cli([
            "concept-check",
            "--text",
            (
                "An autoregressive model predicts the next token and appends it back to the input sequence. "
                "Functions execute deterministic code from typed schemas. Combining them lets the model emit "
                "a structured function call, while MCP provides one protocol to list and fetch tool schemas on "
                "demand, a loop feeds returned tokens back into context, and a deterministic harness constrains "
                "and verifies every edit."
            ),
            "--query",
            "Explain autoregressive LLMs, tool calling, MCP, and harnesses",
            "--technical",
        ])
        self.assertEqual(p_causal.returncode, 0, p_causal.stdout)
        self.assertTrue(json.loads(p_causal.stdout)["ok"])

    def test_causal_ladder_check_continuity_and_breaks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            good_md = root / "good_ladder.md"
            good_md.write_text(
                """### Layer 01: Code Execution as Planning and Execution
- **Solves:** Multi-turn JSON tool round-trips flood the context window with raw payloads.
- **Mechanism:** The model writes and executes a Python program with loops, branches, and SDK imports to filter data in memory.
- **Unblocks:** Composing twenty SDK calls into one turn and returning only compact tokens.
- **Next Problem:** Executing arbitrary generated code on a bare host machine risks filesystem damage and leaked credentials.

### Layer 02: Sandboxed Code Execution
- **Solves:** Arbitrary generated code threatening the host machine filesystem and raw credentials.
- **Mechanism:** Execute scripts inside isolated microVM sandboxes with boundary proxy token swapping.
- **Unblocks:** Safe full-computer code execution without exposing secrets.
""",
                encoding="utf-8",
            )
            p_good = _run_cli(["ladder-check", str(good_md), "--query", "code execution and sandboxes"])
            self.assertEqual(p_good.returncode, 0, p_good.stdout)
            res_good = json.loads(p_good.stdout)
            self.assertTrue(res_good["ok"])
            self.assertEqual(res_good["layer_count"], 2)
            self.assertEqual(res_good["verified_links"], 1)

            bad_md = root / "broken_ladder.md"
            bad_md.write_text(
                """### Layer 01: Autoregressive Token Prediction
- **Solves:** Static regex parsers cannot model open natural language.
- **Mechanism:** Predict the next token and append it to the sequence.
- **Unblocks:** Fluent prose synthesis.
- **Next Problem:** Frozen weights cannot query live databases.

### Layer 02: Ceramic Glaze Kiln Firing
- **Solves:** Clay pots crack under thermal shock during cooling.
- **Mechanism:** Ramp kiln temperature deterministically across vitrification stages.
- **Unblocks:** Durable stoneware vessels.
""",
                encoding="utf-8",
            )
            p_bad = _run_cli(["ladder-check", str(bad_md), "--query", "agents evolution"])
            self.assertEqual(p_bad.returncode, 1)
            bad_rules = {v["rule"] for v in json.loads(p_bad.stdout)["violations"]}
            self.assertIn("L2-broken-causal-handoff", bad_rules)

    @requires_browser
    def test_playable_3d_world_orbit_hotspots_and_media_bundle(self) -> None:
        import dstack_cinema
        import dstack_media

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # 1. Verify smoothstep equirectangular horizontal wrap leaves zero boundary jump
            dome_img = Image.new("RGB", (240, 120))
            for x in range(240):
                for y in range(120):
                    dome_img.putpixel((x, y), (40 + int(x * 0.6), 90, 180))
            dome_path = root / "test_dome.webp"
            dome_img.save(dome_path, format="WEBP", quality=95)
            dstack_media.make_equirect_seamless(dome_path)
            with Image.open(dome_path) as wrapped:
                l_px = wrapped.getpixel((0, 60))
                r_px = wrapped.getpixel((239, 60))
                self.assertLessEqual(max(abs(l_px[c] - r_px[c]) for c in range(3)), 8)

            # 2. Verify Playable 3D World scaffold + media_bundle.js embedding + +32/+16 Orbit-Proof QA
            proj_dir = root / "playable_world"
            scaf = dstack_cinema.cinema_scaffold(proj_dir, title="Playable 3D World Test")
            self.assertTrue(scaf["ok"])
            # Write minimal valid media_bundle.js stub to test zero-CDN media embedding
            (proj_dir / "media_bundle.js").write_text(
                'window.__DSTACK_MEDIA__ = {"pbr":{},"domes":{},"videos":{},"audio":{}};\n',
                encoding="utf-8",
            )
            out_html = root / "playable_world.html"
            bun = dstack_cinema.cinema_bundle(proj_dir, out_html)
            self.assertTrue(bun["ok"])
            self.assertTrue(bun["has_media_bundle"])
            self.assertTrue(bun["zero_cdn"])

            qa_dir = root / "qa"
            qa = dstack_cinema.cinema_qa(out_html, qa_dir, capture_transitions=False, strict_taste=False)
            self.assertTrue(qa["ok"], json.dumps(qa, indent=2))
            self.assertTrue(qa["cross_skill_bus_ok"])
            self.assertTrue(qa["orbit_proof_ok"])
            caps = qa["world_capabilities"]
            self.assertEqual(caps.get("engine"), "dstack-playable-world-v7.0")
            self.assertGreaterEqual(int(caps.get("totalHotspotsAcrossWorlds", 0)), 6)
            self.assertTrue(Path(caps["spatial_pins_ui_proof"]).is_file())


if __name__ == "__main__":
    unittest.main()


