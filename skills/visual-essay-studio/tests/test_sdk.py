"""Comprehensive SDK, CLI, and Playwright Integration Test Suite for visual-essay-studio."""

from __future__ import annotations

import ast
import importlib.util
import json
import math
import os
import struct
import subprocess
import sys
import tempfile
import unittest
import wave

from PIL import Image, ImageDraw, ImageStat

# Resolve paths relative to this test file without mutating the skill tree
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_SKILL_ROOT = os.path.dirname(_THIS_DIR)
_SKILLS_BASE = os.path.dirname(_SKILL_ROOT)
_SDK_PYTHON = os.path.join(_SKILL_ROOT, "sdk", "python")

if _SDK_PYTHON not in sys.path:
    sys.path.insert(0, _SDK_PYTHON)

from visual_essay_sdk import (  # noqa: E402
    VERSION,
    StudioError,
    agents,
    archives,
    audio,
    contracts,
    match_cut,
    materials,
    overlays,
    qa,
)

requires_browser = unittest.skipUnless(importlib.util.find_spec("playwright"), "needs Playwright and Chromium")


def _make_textured_swatch(path: str, size: tuple[int, int] = (256, 256), base: tuple[int, int, int] = (176, 118, 86)) -> None:
    """Create a multi-toned tactile craft swatch image with >=5 distinct color bands."""
    w, h = size
    # 6 distinct craft thread/felt hues separated by > 45 RGB distance
    bands = [
        base,
        (max(0, base[0] - 60), max(0, base[1] - 40), min(255, base[2] + 55)),
        (min(255, base[0] + 55), min(255, base[1] + 75), min(255, base[2] + 65)),
        (max(0, base[0] - 95), min(255, base[1] + 25), max(0, base[2] - 20)),
        (min(255, base[0] + 40), max(0, base[1] - 55), max(0, base[2] - 45)),
        (48, 56, 68),
    ]
    buf = bytearray(w * h * 3)
    idx = 0
    for y in range(h):
        band_idx = (y * len(bands)) // h
        br, bg, bb = bands[band_idx % len(bands)]
        for x in range(w):
            weave = int(round(14 * math.sin(x * 0.45) * math.cos(y * 0.45)))
            buf[idx] = max(0, min(255, br + weave))
            buf[idx + 1] = max(0, min(255, bg + weave // 2))
            buf[idx + 2] = max(0, min(255, bb - weave // 3))
            idx += 3
    img = Image.frombytes("RGB", (w, h), bytes(buf))
    img.save(path, format="PNG")


def _make_valid_diptych_pair(src_path: str, ov_path: str) -> None:
    """Synthesize a source photo and a clean 50/50 textured-paper diptych passing O3/O4/O6."""
    sw, sh = 1280, 960
    src = Image.new("RGB", (sw, sh), (76, 102, 128))
    sdraw = ImageDraw.Draw(src)
    # Continuous dark architectural foreground ground so split boundary at y=0.50 is dominant
    sdraw.rectangle((0, 740, sw, sh), fill=(48, 56, 64))
    sdraw.rectangle((420, 180, 620, 740), fill=(166, 86, 66))   # terracotta tower
    sdraw.rectangle((660, 260, 880, 740), fill=(224, 208, 188))  # sunlit slab
    sdraw.rectangle((340, 700, 940, 800), fill=(62, 70, 74))     # pavilion roof
    src.save(src_path, format="PNG")

    # 3:4 diptych poster (600x800): upper 50% photo, lower 50% warm paper with grain + tiny centered echo
    ow, oh = 600, 800
    split_y = 400
    ov = Image.new("RGB", (ow, oh), (241, 224, 204))
    top_crop = src.resize((ow, split_y), Image.Resampling.BILINEAR)
    ov.paste(top_crop, (0, 0))

    # Add subtle cotton paper grain to lower half (target luma_std ~ 3.0 inside [1.5, 8.5])
    px = ov.load()
    for y in range(split_y, oh):
        for x in range(ow):
            h = ((x * 73856093) ^ (y * 19349663)) & 0xFF
            delta = int(round(((h / 255.0) - 0.5) * 10.0))
            px[x, y] = (
                max(0, min(255, 241 + delta)),
                max(0, min(255, 224 + delta)),
                max(0, min(255, 204 + delta)),
            )

    # Small centered gouache miniature inside upper 80% of lower register (width ~22%, area < 8%)
    odraw = ImageDraw.Draw(ov)
    odraw.rectangle((256, 520, 290, 608), fill=(166, 86, 66))
    odraw.rectangle((296, 538, 338, 608), fill=(224, 208, 188))
    odraw.rectangle((242, 606, 352, 622), fill=(62, 70, 74))
    ov.save(ov_path, format="PNG")


def _make_broken_crowded_diptych(ov_path: str) -> None:
    """Synthesize a broken poster with zero negative space & zero split contrast."""
    ow, oh = 600, 800
    ov = Image.new("RGB", (ow, oh), (241, 224, 204))
    draw = ImageDraw.Draw(ov)
    # Paint dark saturated clutter over almost the entire lower register
    draw.rectangle((20, 410, 580, 790), fill=(30, 180, 90))
    draw.rectangle((40, 430, 560, 770), fill=(210, 40, 160))
    ov.save(ov_path, format="PNG")


def _parse_frontmatter(md_path: str) -> tuple[dict[str, object], str]:
    with open(md_path, encoding="utf-8") as fh:
        raw = fh.read()
    lines = raw.splitlines()
    if not lines or lines[0].strip() != "---":
        raise AssertionError(f"Missing frontmatter opening '---' in {md_path}")
    end_idx = -1
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end_idx = i
            break
    if end_idx == -1:
        raise AssertionError(f"Unclosed frontmatter in {md_path}")

    meta: dict[str, object] = {}
    nested_key: str | None = None
    for line in lines[1:end_idx]:
        if not line.strip() or line.strip().startswith("#"):
            continue
        if line.startswith("  ") and nested_key and isinstance(meta.get(nested_key), dict) and ":" in line:
            k, v = line.strip().split(":", 1)
            meta[nested_key][k.strip()] = v.strip().strip('"').strip("'")
            continue
        if ":" in line:
            k, v = line.split(":", 1)
            k = k.strip()
            v = v.strip()
            if v == "":
                meta[k] = {}
                nested_key = k
            else:
                meta[k] = v.strip('"').strip("'")
                nested_key = None
    return meta, "\n".join(lines[end_idx + 1 :])


class TestVisualEssayStudioSDK(unittest.TestCase):
    """Comprehensive SDK, CLI, and integration tests using isolated TemporaryDirectory workspaces."""

    def test_a_sdk_purity_guard(self) -> None:
        """Scan every .py in sdk/python/visual_essay_sdk/ verifying zero sys.exit( and zero bare print(."""
        sdk_dir = os.path.join(_SDK_PYTHON, "visual_essay_sdk")
        py_files = sorted(f for f in os.listdir(sdk_dir) if f.endswith(".py"))
        self.assertGreaterEqual(len(py_files), 7)

        for fname in py_files:
            fpath = os.path.join(sdk_dir, fname)
            with open(fpath, encoding="utf-8") as fh:
                src = fh.read()
            tree = ast.parse(src, filename=fpath)
            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    if isinstance(node.func, ast.Name) and node.func.id == "print":
                        self.fail(f"Bare print() call found in SDK file {fname}:{node.lineno}")
                    if (
                        isinstance(node.func, ast.Attribute)
                        and isinstance(node.func.value, ast.Name)
                        and node.func.value.id == "sys"
                        and node.func.attr == "exit"
                    ):
                        self.fail(f"sys.exit() call found in SDK file {fname}:{node.lineno}")
            self.assertNotIn("sys.exit(", src, f"Raw sys.exit( found in {fname}")

    def test_b_overlays_sdk(self) -> None:
        """Verify inspect_photo, batch_inspect, compile_prompt (baked & live_dom_text), audit_overlay, and StudioError."""
        with self.assertRaises(StudioError) as ctx:
            overlays.inspect_photo("/tmp/definitely_missing_photo_xyz_12345.png")
        self.assertEqual(ctx.exception.code, "not_found")

        with tempfile.TemporaryDirectory() as tmp:
            src_good = os.path.join(tmp, "source_good.png")
            src_small = os.path.join(tmp, "source_small.png")
            ov_good = os.path.join(tmp, "diptych_good.png")
            ov_bad = os.path.join(tmp, "diptych_bad.png")

            _make_valid_diptych_pair(src_good, ov_good)
            Image.new("RGB", (600, 400), (180, 160, 140)).save(src_small, format="PNG")
            _make_broken_crowded_diptych(ov_bad)

            insp = overlays.inspect_photo(src_good)
            self.assertTrue(insp["ok"])
            self.assertEqual(insp["resolution_gate"], "pass")
            self.assertEqual(insp["dims"]["long_edge"], 1280)
            self.assertGreaterEqual(len(insp["candidate_safe_negative_zones"]), 1)
            self.assertGreaterEqual(len(insp["dominant_palette"]), 1)

            batch = overlays.batch_inspect([src_small, src_good], min_long_edge=1200)
            self.assertTrue(batch["ok"])
            self.assertEqual(batch["count"], 2)
            self.assertEqual(len(batch["passed"]), 1)
            self.assertEqual(len(batch["rejected"]), 1)
            self.assertEqual(batch["passed"][0]["source_image"], os.path.abspath(src_good))

            reading = {
                "subject_type": "coastal modernist pavilion",
                "lighting_mood": "late afternoon warm sun",
                "poetic_caption": "HARBOR STUDY.",
                "preserve_anchors": ["terracotta tower", "sunlit white slab", "truss roof"],
                "subtract_noise": ["chrome railing", "adjacent apartments"],
                "color_chord": {
                    "substrate_preset": "warm-ivory",
                    "primary_palette": ["warm ivory", "muted terracotta", "dusty blue"],
                    "lifted_accent_hex": "#A65642",
                },
                "safe_negative_zones": insp["candidate_safe_negative_zones"],
            }

            self.assertIn("field-grid-distillation", overlays.VALID_ARCHETYPES)
            for arch in overlays.VALID_ARCHETYPES:
                baked = overlays.compile_prompt(reading, archetype=arch, live_dom_text=False)
                self.assertEqual(baked["archetype"], arch)
                self.assertNotIn("ok", baked)
                if arch in ("diptych-distillation", "z-depth-sandwich", "optical-cutout-plate"):
                    self.assertEqual(baked["typography"]["text"], "HARBOR STUDY.")

                live = overlays.compile_prompt(reading, archetype=arch, live_dom_text=True)
                self.assertEqual(live["archetype"], arch)
                self.assertEqual(live["typography"]["text"], "NONE")

            fg_live = overlays.compile_prompt(reading, archetype="field-grid-distillation", live_dom_text=True)
            self.assertEqual(fg_live["archetype"], "field-grid-distillation")
            self.assertEqual(fg_live["typography"]["text"], "NONE")

            aud_pass = overlays.audit_overlay(src_good, ov_good, archetype="diptych-distillation")
            self.assertTrue(aud_pass["ok"], f"Expected valid diptych audit to pass: {aud_pass}")
            self.assertTrue(aud_pass["pass"])
            self.assertGreaterEqual(aud_pass["metrics"]["lower_negative_space_pct"], 82.0)

            aud_fail = overlays.audit_overlay(src_good, ov_bad, archetype="diptych-distillation")
            self.assertFalse(aud_fail["ok"])
            self.assertFalse(aud_fail["pass"])

    def test_c_materials_sdk(self) -> None:
        """Verify seamless tiling, Sobel normal blue dominance, matte roughness clamping, and dry-run/batch PBR."""
        with tempfile.TemporaryDirectory() as tmp:
            swatch_a = os.path.join(tmp, "wool_felt.png")
            swatch_b = os.path.join(tmp, "balsa_wood.png")
            _make_textured_swatch(swatch_a, size=(256, 256), base=(182, 108, 84))
            _make_textured_swatch(swatch_b, size=(256, 256), base=(198, 174, 136))

            src_im = Image.open(swatch_a)
            tile = materials.make_seamless_tile(src_im, size=128)
            self.assertEqual(tile.size, (128, 128))

            normal = materials.derive_sobel_normal(tile, strength=2.6)
            self.assertEqual(normal.mode, "RGB")
            b_mean = ImageStat.Stat(normal).mean[2]
            self.assertGreater(b_mean, 180.0, f"Expected neutral blue-channel dominance B > 180, got {b_mean}")

            rough = materials.derive_roughness_map(tile, lo=0.84, hi=0.98)
            self.assertEqual(rough.mode, "L")
            r_min, r_max = rough.getextrema()
            self.assertGreaterEqual(r_min, int(0.84 * 255) - 2)
            self.assertLessEqual(r_max, 255)

            dry_dir = os.path.join(tmp, "pbr_dry")
            dry_res = materials.build_pbr_set(swatch_a, dry_dir, size=128, fmt="webp", dry_run=True)
            self.assertTrue(dry_res["ok"])
            self.assertTrue(dry_res["dry_run"])
            self.assertFalse(os.path.exists(dry_dir))

            out_dir = os.path.join(tmp, "pbr_out")
            real_res = materials.build_pbr_set(swatch_a, out_dir, size=128, fmt="webp", dry_run=False)
            self.assertTrue(real_res["ok"])
            self.assertEqual(len(real_res["palette"]), 5)
            for hex_code in real_res["palette"]:
                self.assertRegex(hex_code, r"^#[0-9A-F]{6}$")
            for fpath in real_res["files"].values():
                self.assertTrue(os.path.isfile(fpath))
                self.assertTrue(fpath.endswith(".webp"))

            batch_dir = os.path.join(tmp, "pbr_batch")
            batch_res = materials.batch_build_pbr([swatch_a, swatch_b], batch_dir, size=128, fmt="webp")
            self.assertTrue(batch_res["ok"])
            self.assertEqual(batch_res["count"], 2)
            manifest_path = os.path.join(batch_dir, "materials_manifest.json")
            self.assertTrue(os.path.isfile(manifest_path))
            with open(manifest_path, encoding="utf-8") as fh:
                manifest = json.load(fh)
            self.assertEqual(manifest["count"], 2)

    def test_d_audio_sdk(self) -> None:
        """Verify beat_grid +1f foley offset and synthesize_wav dry-run + 48kHz 16-bit stereo WAV output."""
        grid = audio.beat_grid(bpm=120.0, fps=24, sec=4.0)
        self.assertTrue(grid["ok"])
        self.assertEqual(grid["foley_offset_frames"], 1)
        self.assertGreater(grid["beat_count"], 0)
        first = grid["beats"][0]
        self.assertEqual(first["foley_frame"], first["frame"] + 1)
        self.assertAlmostEqual(first["foley_sec"] - first["time_sec"], 1.0 / 24.0, places=3)

        with tempfile.TemporaryDirectory() as tmp:
            dry_wav = os.path.join(tmp, "dry.wav")
            dry_res = audio.synthesize_wav(dry_wav, dur_sec=1.0, dry_run=True)
            self.assertTrue(dry_res["ok"])
            self.assertTrue(dry_res["dry_run"])
            self.assertFalse(os.path.exists(dry_wav))

            real_wav = os.path.join(tmp, "soundtrack.wav")
            res = audio.synthesize_wav(real_wav, dur_sec=1.0, bpm=120.0, dry_run=False)
            self.assertTrue(res["ok"])
            self.assertLessEqual(res["peak_dbfs"], -1.5)
            self.assertTrue(os.path.isfile(real_wav))

            with wave.open(real_wav, "rb") as wf:
                self.assertEqual(wf.getnchannels(), 2)
                self.assertEqual(wf.getsampwidth(), 2)
                self.assertEqual(wf.getframerate(), 48000)
                n_frames = wf.getnframes()
                self.assertEqual(n_frames, 48000)
                raw = wf.readframes(n_frames)
            samples = struct.unpack(f"<{len(raw) // 2}h", raw)
            peak_amp = max(abs(s) for s in samples) / 32767.0
            peak_db = 20.0 * math.log10(max(peak_amp, 1e-9))
            self.assertLessEqual(peak_db, -1.5)

    def test_e_agents_sdk(self) -> None:
        """Verify list_agents, the arguments that define_subagent accepts, and export_ctx_route for Modes A, B, C."""
        listed = agents.list_agents()
        self.assertTrue(listed["ok"])
        self.assertGreaterEqual(listed["count"], 10)
        names = {a["name"] for a in listed["agents"]}
        self.assertIn("diorama_set_builder", names)

        compiled = agents.compile_subagents()
        self.assertTrue(compiled["ok"])
        self.assertEqual(compiled["count"], listed["count"])
        expected_keys = {
            "Name",
            "Description",
            "SystemPrompt",
            "EnableWriteTools",
            "EnableMCPTools",
            "EnableSubagentTools",
        }
        for sub in compiled["subagents"]:
            self.assertEqual(set(sub.keys()), expected_keys)
            self.assertIsInstance(sub["EnableWriteTools"], bool)
            self.assertIsInstance(sub["EnableMCPTools"], bool)
            self.assertIsInstance(sub["EnableSubagentTools"], bool)
            self.assertTrue(len(sub["SystemPrompt"]) > 20)
            self.assertNotIn("get_skill_resources", sub["SystemPrompt"])
            reading = next(ln for ln in sub["SystemPrompt"].splitlines() if ln.startswith("- **Read before you start**"))
            for path in reading.split("`")[1::2]:
                self.assertTrue(os.path.isfile(path), f"{sub['Name']} is told to read a missing file: {path}")

        for mode in ("A", "B", "C"):
            route = agents.export_ctx_route(mode=mode, goal=f"Verify Mode {mode}")
            self.assertTrue(route["ok"])
            self.assertEqual(route["schema"], "ctx.route/v1")
            self.assertEqual(route["mode"], mode)
            node_ids = [n["id"] for n in route["nodes"]]
            self.assertIn("measure_refs", node_ids)
            self.assertIn("master_cinema_mp4", node_ids)
            for node in route["nodes"]:
                for dep in node.get("deps", []):
                    self.assertIn(dep, node_ids)

    def test_f_contracts_sdk(self) -> None:
        """Verify kits, tactics, aesthetics, engines, scaffold_project, verify_project pitfalls, validate_edl, render_board."""
        kits = contracts.list_kits()
        self.assertTrue(kits["ok"])
        self.assertEqual(kits["count"], 4)

        tactics = contracts.list_tactics()
        self.assertTrue(tactics["ok"])
        self.assertEqual(tactics["count"], 12)
        tactic_map = {t["id"]: t for t in tactics["tactics"]}
        self.assertIn("procedural-field-grid", tactic_map)
        self.assertTrue(tactic_map["procedural-field-grid"]["exists"])
        self.assertIn("archival-match-cut", tactic_map)
        self.assertTrue(tactic_map["archival-match-cut"]["exists"])

        aesthetics = contracts.list_aesthetics()
        self.assertTrue(aesthetics["ok"])
        self.assertEqual(aesthetics["layout_count"], 9)
        self.assertEqual(aesthetics["palette_count"], 7)
        self.assertEqual(aesthetics["world_count"], 9)

        engines = contracts.list_engines()
        self.assertTrue(engines["ok"])
        self.assertEqual(engines["count"], 6)
        depth = contracts.list_engines("depth")
        self.assertEqual(depth["count"], 1)

        with tempfile.TemporaryDirectory() as tmp:
            # Dry-run scaffold writes nothing
            dry_dir = os.path.join(tmp, "dry_proj")
            dry_scaf = contracts.scaffold_project(dry_dir, mode="A", dry_run=True)
            self.assertTrue(dry_scaf["ok"])
            self.assertFalse(os.path.exists(dry_dir))

            # Scaffold Modes A, B, C and verify clean contracts (0 rogue RAF false positives)
            for mode in ("A", "B", "C"):
                proj = os.path.join(tmp, f"proj_{mode}")
                scaf = contracts.scaffold_project(proj, mode=mode, title=f"Mode {mode} Essay")
                self.assertTrue(scaf["ok"])
                ver = contracts.verify_project(proj, mode=mode)
                self.assertTrue(ver["ok"], f"Mode {mode} verify failed: {ver}")
                self.assertEqual(ver["errors"], [])
                self.assertTrue(ver["has_render_at"])

            # Mode B: explicit THREE.NoColorSpace on CanvasTexture must produce 0 warnings
            proj_b = os.path.join(tmp, "proj_B")
            with open(os.path.join(proj_b, "src", "planes", "stage.js"), "a", encoding="utf-8") as fh:
                fh.write("\nconst tex = new THREE.CanvasTexture(cvs);\ntex.colorSpace = THREE.NoColorSpace;\n")
            ver_b = contracts.verify_project(proj_b, mode="B")
            self.assertTrue(ver_b["ok"])
            self.assertFalse(any("CanvasTexture" in w for w in ver_b["warnings"]))

            # Mode A: AdditiveBlending must trigger Anti-Tacky warning
            proj_a = os.path.join(tmp, "proj_A")
            with open(os.path.join(proj_a, "src", "planes", "stage.js"), "a", encoding="utf-8") as fh:
                fh.write("\nconst mat = { blending: THREE.AdditiveBlending };\n")
            ver_a = contracts.verify_project(proj_a, mode="A")
            self.assertTrue(any("AdditiveBlending" in w for w in ver_a["warnings"]))

            # validate_edl
            edl_res = contracts.validate_edl(
                {
                    "total_dur": 6.0,
                    "shots": [
                        {"name": "shot_1", "t0": 0.0, "t1": 3.0, "copy": "Opening anchor", "cues": [0.5, 1.5]},
                        {"name": "shot_2", "t0": 3.0, "t1": 6.0, "copy": "Closing resolve", "cues": [3.5, 5.0]},
                    ],
                }
            )
            self.assertTrue(edl_res["ok"])
            self.assertEqual(edl_res["shot_count"], 2)

            # render_board
            dag_path = os.path.join(_SKILL_ROOT, "agents", "studio-dag.json")
            board_md = os.path.join(tmp, "BOARD.md")
            brd = contracts.render_board(dag_path, board_md)
            self.assertTrue(brd["ok"])
            self.assertTrue(os.path.isfile(board_md))
            with open(board_md, encoding="utf-8") as fh:
                self.assertIn("flowchart TD", fh.read())

    def test_g_cli_help_zero_side_effects(self) -> None:
        """Run --help on all 10 CLI entrypoints + new vstudio subcommands inside an empty temp CWD asserting rc=0 and 0 files."""
        targets = [
            ("python", os.path.join(_SKILL_ROOT, "bin", "vstudio"), ["--help"]),
            ("python", os.path.join(_SKILL_ROOT, "bin", "vstudio"), ["archives", "--help"]),
            ("python", os.path.join(_SKILL_ROOT, "bin", "vstudio"), ["match-cut", "--help"]),
            ("python", os.path.join(_SKILL_ROOT, "scripts", "capture.py"), ["--help"]),
            ("python", os.path.join(_SKILL_ROOT, "scripts", "cinema_exporter_template.py"), ["--help"]),
            ("python", os.path.join(_SKILL_ROOT, "scripts", "essay_cli.py"), ["--help"]),
            ("python", os.path.join(_SKILL_ROOT, "scripts", "eval_generalization.py"), ["--help"]),
            ("node", os.path.join(_SKILL_ROOT, "scripts", "pcm_soundtrack_template.mjs"), ["--help"]),
            ("python", os.path.join(_SKILL_ROOT, "scripts", "photo_overlay_kit.py"), ["--help"]),
            ("python", os.path.join(_SKILL_ROOT, "scripts", "prep_materials.py"), ["--help"]),
            ("python", os.path.join(_SKILL_ROOT, "scripts", "render_mp4.py"), ["--help"]),
            ("python", os.path.join(_SKILL_ROOT, "scripts", "shoot_qa.py"), ["--help"]),
        ]
        self.assertEqual(len(targets), 12)

        for kind, script_path, extra_args in targets:
            self.assertTrue(os.path.isfile(script_path), f"Missing script: {script_path}")
            with tempfile.TemporaryDirectory() as empty_cwd:
                cmd = (
                    ["node", script_path, *extra_args]
                    if kind == "node"
                    else [sys.executable, "-B", script_path, *extra_args]
                )
                proc = subprocess.run(cmd, cwd=empty_cwd, capture_output=True, text=True, timeout=15)
                self.assertEqual(
                    proc.returncode,
                    0,
                    f"--help failed for {script_path} {extra_args}: stderr={proc.stderr}",
                )
                self.assertEqual(
                    os.listdir(empty_cwd),
                    [],
                    f"--help created unexpected files in {empty_cwd} for {script_path}: {os.listdir(empty_cwd)}",
                )

    @requires_browser
    def test_h_vstudio_dispatch_and_live_playwright_qa(self) -> None:
        """Verify bin/vstudio dispatch (essay recipe list, tactics) and live Playwright seek_gate + capture_and_audit."""
        vstudio_bin = os.path.join(_SKILL_ROOT, "bin", "vstudio")

        rec_proc = subprocess.run(
            [sys.executable, "-B", vstudio_bin, "essay", "recipe", "list"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(rec_proc.returncode, 0, rec_proc.stderr)
        for recipe_name in ("craft-pbr", "diptych-overlay", "field-grid", "match-cut", "p5-faceplate"):
            self.assertIn(recipe_name, rec_proc.stdout)

        tac_proc = subprocess.run(
            [sys.executable, "-B", vstudio_bin, "tactics"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(tac_proc.returncode, 0, tac_proc.stderr)
        tac_json = json.loads(tac_proc.stdout)
        self.assertTrue(tac_json["ok"])
        self.assertEqual(tac_json["count"], 12)
        tactic_ids = {t["id"] for t in tac_json["tactics"]}
        self.assertIn("procedural-field-grid", tactic_ids)
        self.assertIn("archival-match-cut", tactic_ids)

        for tactic_name in ("diptych-photo-distillation.html", "procedural-field-grid.html", "archival-match-cut.html"):
            tactic_html = os.path.join(_SKILL_ROOT, "assets", "tactics", tactic_name)
            self.assertTrue(os.path.isfile(tactic_html), f"Missing tactic HTML: {tactic_html}")
            seek_res = qa.seek_gate(tactic_html, time_sec=3.0)
            self.assertTrue(seek_res["ok"], f"seek_gate failed for {tactic_name}: {seek_res}")
            self.assertLessEqual(seek_res["m50_mean_abs_diff"], 0.6)

            with tempfile.TemporaryDirectory() as qa_dir:
                qa_res = qa.capture_and_audit(tactic_html, qa_dir, scroll_stops=[0.0, 0.5])
                self.assertEqual(qa_res["console_errors"], [], f"console_errors for {tactic_name}: {qa_res['console_errors']}")
                self.assertEqual(qa_res["page_errors"], [], f"page_errors for {tactic_name}: {qa_res['page_errors']}")
                self.assertTrue(qa_res["ok"], f"capture_and_audit failed for {tactic_name}: {qa_res['summary']}")

    def test_i_four_skill_hygiene_and_regression(self) -> None:
        """Validate evals/evals.json v8.2.0, 5-skill frontmatter compliance, FORMAT.md placement, and zero stale paths."""
        self.assertEqual(VERSION, "8.2.0")
        evals_path = os.path.join(_SKILL_ROOT, "evals", "evals.json")
        self.assertTrue(os.path.isfile(evals_path))
        with open(evals_path, encoding="utf-8") as fh:
            evals_doc = json.load(fh)
        self.assertEqual(evals_doc["skill_name"], "visual-essay-studio")
        self.assertEqual(evals_doc["version"], "8.2.0")
        self.assertEqual(len(evals_doc["trigger_queries"]), 24)
        self.assertEqual(sum(1 for q in evals_doc["trigger_queries"] if q["should_trigger"] is True), 13)
        self.assertEqual(sum(1 for q in evals_doc["trigger_queries"] if q["should_trigger"] is False), 11)
        self.assertEqual(len(evals_doc["evals"]), 3)

        matrix = evals_doc.get("generalization_ab_matrix")
        self.assertIsInstance(matrix, list)
        self.assertEqual(len(matrix), 6)
        self.assertEqual(sum(1 for c in matrix if c.get("split") == "ID"), 3)
        self.assertEqual(sum(1 for c in matrix if c.get("split") == "OOD"), 3)
        for case in matrix:
            for req_field in ("id", "split", "mode", "prompt", "forbidden_bleed_patterns", "required_invariants"):
                self.assertIn(req_field, case, f"Missing '{req_field}' in matrix case {case.get('id')}")
            self.assertIn(case["split"], ("ID", "OOD"))
            self.assertIn(case["mode"], ("A", "B", "C"))
            self.assertIsInstance(case["forbidden_bleed_patterns"], list)
            self.assertIsInstance(case["required_invariants"], list)
            if case["split"] == "OOD":
                self.assertGreater(len(case["forbidden_bleed_patterns"]), 0)

        skill_names = (
            "visual-essay-studio",
            "visual-essay",
            "essay-gemini-art-director",
            "essay-tactic-composer",
            "dstack",
        )
        for sname in skill_names:
            sdir = os.path.join(_SKILLS_BASE, sname)
            smd = os.path.join(sdir, "SKILL.md")
            self.assertTrue(os.path.isfile(smd), f"Missing {smd}")
            meta, _body = _parse_frontmatter(smd)
            self.assertEqual(meta.get("name"), sname, f"Frontmatter name mismatch in {smd}")
            desc = str(meta.get("description", ""))
            self.assertLessEqual(len(desc), 1024, f"Description > 1024 chars in {smd}")
            self.assertIn("Use when", desc, f"Missing 'Use when' in {smd} description")
            self.assertIn("Do not use for", desc, f"Missing 'Do not use for' in {smd} description")
            for req_key in ("license", "compatibility", "metadata"):
                self.assertIn(req_key, meta, f"Missing frontmatter key '{req_key}' in {smd}")

            # Ensure zero stale /home/antigravity/visual-essay-studio-plugin references in any text file
            for root, _dirs, files in os.walk(sdir):
                if "__pycache__" in root:
                    continue
                for fn in files:
                    if fn.endswith((".md", ".py", ".mjs", ".js", ".json", ".html")) and fn != "test_sdk.py":
                        fp = os.path.join(root, fn)
                        with open(fp, encoding="utf-8", errors="ignore") as fh:
                            content = fh.read()
                        self.assertNotIn(
                            "/home/antigravity/visual-essay-studio-plugin",
                            content,
                            f"Stale plugin path found in {fp}",
                        )

        ve_dir = os.path.join(_SKILLS_BASE, "visual-essay")
        self.assertFalse(os.path.exists(os.path.join(ve_dir, "Format.md")))
        self.assertTrue(os.path.isfile(os.path.join(ve_dir, "resources", "FORMAT.md")))

    def test_j_eval_generalization_harness(self) -> None:
        """Verify eval_generalization.py list-matrix, bleed scanning, score_case, blind A/B, and portfolio diversity."""
        scripts_dir = os.path.join(_SKILL_ROOT, "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        import eval_generalization  # noqa: E402

        matrix = eval_generalization.load_matrix()
        self.assertEqual(len(matrix), 6)

        list_proc = subprocess.run(
            [sys.executable, "-B", os.path.join(scripts_dir, "eval_generalization.py"), "list-matrix"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(list_proc.returncode, 0, list_proc.stderr)
        listed = json.loads(list_proc.stdout)
        self.assertTrue(listed["ok"])
        self.assertEqual(listed["id_count"], 3)
        self.assertEqual(listed["ood_count"], 3)

        with tempfile.TemporaryDirectory() as tmp:
            spec_root = os.path.join(tmp, "specific")
            gen_root = os.path.join(tmp, "generalized")
            blind_dir = os.path.join(tmp, "blind_ab")

            for root in (spec_root, gen_root):
                contracts.scaffold_project(
                    os.path.join(root, "ID_01_water_diorama"),
                    mode="A",
                    title="Water Cycle Diorama",
                )
                contracts.scaffold_project(
                    os.path.join(root, "OOD_01_hydrothermal_vent"),
                    mode="A",
                    title="Hydrothermal Vent",
                )

            # Inject OOD exemplar bleed into baseline specific run only
            spec_ood_html = os.path.join(spec_root, "OOD_01_hydrothermal_vent", "index.html")
            with open(spec_ood_html, "a", encoding="utf-8") as fh:
                fh.write("\n<!-- leaked knitted wool Wes Anderson preset -->\n")

            s_ood = eval_generalization.score_case(
                "OOD_01_hydrothermal_vent",
                os.path.join(spec_root, "OOD_01_hydrothermal_vent"),
                turns=14,
                tokens=42000,
                no_browser=True,
            )
            g_ood = eval_generalization.score_case(
                "OOD_01_hydrothermal_vent",
                os.path.join(gen_root, "OOD_01_hydrothermal_vent"),
                turns=12,
                tokens=36000,
                no_browser=True,
            )
            self.assertFalse(s_ood["ok"])
            self.assertGreaterEqual(s_ood["bleed_count"], 2)
            self.assertTrue(g_ood["ok"])
            self.assertEqual(g_ood["bleed_count"], 0)

            verdict_keep = eval_generalization.evaluate_ab(spec_root, gen_root, no_browser=True)
            self.assertEqual(verdict_keep["recommendation"], "KEEP")
            self.assertGreaterEqual(verdict_keep["bleed_reduction"], 2)
            self.assertFalse(verdict_keep["id_quality_regression"])

            # Verify blind A/B sheet generation + answer_key.json + portfolio diversity check across 2 stills
            for root, c_id, c_ood in (
                (spec_root, (238, 226, 208), (235, 224, 206)),
                (gen_root, (238, 226, 208), (18, 24, 34)),
            ):
                for cid, color in (("ID_01_water_diorama", c_id), ("OOD_01_hydrothermal_vent", c_ood)):
                    qa_sub = os.path.join(root, cid, "qa")
                    os.makedirs(qa_sub, exist_ok=True)
                    img = Image.new("RGB", (640, 380), color)
                    draw = ImageDraw.Draw(img)
                    fg = (30, 30, 30) if sum(color) > 380 else (235, 230, 220)
                    draw.rectangle((40, 40, 140, 140), fill=fg)
                    img.save(os.path.join(qa_sub, "desktop_000.jpg"), format="JPEG")
                    img.save(os.path.join(qa_sub, "contact_sheet.jpg"), format="JPEG")

            verdict_blind = eval_generalization.evaluate_ab(
                spec_root,
                gen_root,
                blind_out=blind_dir,
                seed=42,
                no_browser=True,
            )
            self.assertEqual(verdict_blind["blind_sheets_generated"], 2)
            self.assertEqual(verdict_blind["recommendation"], "NEEDS_BLIND_REVIEW")
            self.assertIsNotNone(verdict_blind["portfolio_diversity_specific"])
            self.assertIsNotNone(verdict_blind["portfolio_diversity_generalized"])
            self.assertGreater(verdict_blind["portfolio_diversity_delta_de"], 30.0)
            key_path = os.path.join(blind_dir, "answer_key.json")
            self.assertTrue(os.path.isfile(key_path))
            with open(key_path, encoding="utf-8") as fh:
                key_data = json.load(fh)
            ood_key = key_data["cases"]["OOD_01_hydrothermal_vent"]
            self.assertEqual({ood_key["X"], ood_key["Y"]}, {"specific", "generalized"})
            self.assertEqual({ood_key["CANDIDATE X"], ood_key["CANDIDATE Y"]}, {"specific", "generalized"})
            self.assertTrue(os.path.isfile(ood_key["blind_sheet"]))

    def test_k_archives_and_match_cut_sdk(self) -> None:
        """Verify visual_essay_sdk.archives (10 libraries, offline mock search/fetch) and match_cut geometric registration + 7th archetype."""
        src_info = archives.list_sources()
        self.assertTrue(src_info["ok"])
        self.assertEqual(src_info["total"], 10)
        self.assertEqual(src_info["keyless_count"], 6)
        src_ids = {s["id"] for s in src_info["sources"]}
        for expected_lib in (
            "wikimedia",
            "met",
            "loc",
            "nasa",
            "internet_archive",
            "nga",
            "smithsonian",
            "rijksmuseum",
            "europeana",
            "nypl",
        ):
            self.assertIn(expected_lib, src_ids)

        # Offline mock search + fetch_plates provenance manifest
        with tempfile.TemporaryDirectory() as tmp:
            sample_jpg = os.path.join(tmp, "mock_plate.jpg")
            im = Image.new("RGB", (900, 900), (236, 228, 214))
            draw = ImageDraw.Draw(im)
            draw.ellipse((240, 220, 620, 600), fill=(92, 68, 44), outline=(36, 26, 18), width=8)
            im.save(sample_jpg, format="JPEG", quality=92)
            with open(sample_jpg, "rb") as fh:
                mock_jpeg_bytes = fh.read()

            def _mock_http_get(url: str, headers: dict, timeout: float) -> bytes:
                if "images-api.nasa.gov" in url:
                    return json.dumps(
                        {
                            "collection": {
                                "items": [
                                    {
                                        "data": [
                                            {
                                                "nasa_id": "APOLLO-11-CIRCLE",
                                                "title": "Lunar Eclipse Disc",
                                                "photographer": "NASA",
                                                "date_created": "1969-07-20",
                                            }
                                        ],
                                        "links": [
                                            {"rel": "preview", "href": "https://images-assets.nasa.gov/mock_circle.jpg"}
                                        ],
                                    }
                                ]
                            }
                        }
                    ).encode("utf-8")
                if "mock_circle.jpg" in url:
                    return mock_jpeg_bytes
                raise RuntimeError("HTTP 403 Forbidden")

            search_res = archives.search_public_domain(
                "circle",
                sources=["nasa", "smithsonian"],
                limit=4,
                min_long_edge=800,
                http_get=_mock_http_get,
            )
            self.assertTrue(search_res["ok"])
            self.assertEqual(search_res["count"], 1)
            self.assertEqual(search_res["items"][0]["source"], "nasa")
            self.assertTrue(any(s["source"] == "smithsonian" for s in search_res["sources_skipped"]))

            fetch_dir = os.path.join(tmp, "fetched")
            fetch_res = archives.fetch_plates(
                search_res["items"],
                fetch_dir,
                min_long_edge=800,
                http_get=_mock_http_get,
            )
            self.assertTrue(fetch_res["ok"])
            self.assertEqual(fetch_res["count"], 1)
            self.assertTrue(os.path.isfile(fetch_res["manifest_path"]))
            with open(fetch_res["manifest_path"], encoding="utf-8") as fh:
                manifest = json.load(fh)
            self.assertEqual(len(manifest["plates"]), 1)
            self.assertTrue(manifest["plates"][0]["sha256"])

            # Synthetic off-center circle sequence registration -> verify sub-pixel / <= 2.5px jitter
            raw_plates: list[str] = []
            centers = [(320, 360, 140), (540, 310, 170), (410, 520, 125), (490, 440, 155)]
            for idx_c, (cx_p, cy_p, rad_p) in enumerate(centers):
                p_path = os.path.join(tmp, f"circle_{idx_c}.jpg")
                canvas = Image.new("RGB", (800, 800), (235, 226, 212))
                dr = ImageDraw.Draw(canvas)
                dr.ellipse(
                    (cx_p - rad_p, cy_p - rad_p, cx_p + rad_p, cy_p + rad_p),
                    fill=(82, 62, 46),
                    outline=(32, 24, 18),
                    width=6,
                )
                canvas.save(p_path, format="JPEG", quality=94)
                raw_plates.append(p_path)

            reg_dir = os.path.join(tmp, "registered")
            reg_res = match_cut.register_sequence(
                raw_plates,
                reg_dir,
                mode="circle",
                size=(512, 512),
                curve="accelerate",
                duration_sec=5.0,
                fps=24,
            )
            self.assertTrue(reg_res["ok"])
            self.assertEqual(reg_res["count"], 4)
            self.assertLessEqual(reg_res["max_jitter_px"], 2.5)
            self.assertTrue(os.path.isfile(reg_res["schedule_path"]))
            self.assertTrue(os.path.isfile(reg_res["contact_sheet"]))

            # Verify 7th Mode C archetype 'archival-match-cut' in overlays SDK
            self.assertIn("archival-match-cut", overlays.VALID_ARCHETYPES)
            compiled_mc = overlays.compile_prompt(
                {
                    "source_image": raw_plates[0],
                    "subject_type": "archival-circle",
                    "preserve_anchors": ["central astrolabe disc"],
                    "subtract_noise": ["margin stains"],
                    "poetic_caption": "ORBITS IN SEQUENCE.",
                    "color_chord": {"paper_hex": "#F1E0CC", "ink_hex": "#5C493A"},
                },
                archetype="archival-match-cut",
            )
            self.assertNotIn("ok", compiled_mc)
            self.assertEqual(compiled_mc["archetype"], "archival-match-cut")
            self.assertEqual(compiled_mc["aspect_ratio"], "1:1")


if __name__ == "__main__":
    unittest.main()
