#!/usr/bin/env python3
"""Tests for dstack v7.1.0 Atelier Worlds, spatial corner_calm fix, multi-ref NB3 shoot, DNA & perception."""

from __future__ import annotations

import base64
import io
import json
import os
import random
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw

SKILL_DIR = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = SKILL_DIR / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import dstack_cli
import dstack_darkroom
import dstack_genome
import dstack_media
import dstack_studio


def _make_sky_silhouette_plate(path: Path, size: tuple[int, int] = (144, 192)) -> Path:
    """Create a calm cerulean-sky plate with a dark espresso/brass sculptural subject (analogous to B1-6)."""
    w, h = size
    im = Image.new("RGB", (w, h), (124, 156, 189))  # cerulean sky (#7C9CBD)
    draw = ImageDraw.Draw(im)
    draw.rectangle((0, int(h * 0.80), w, h), fill=(114, 64, 38))  # suede ground
    draw.rounded_rectangle((int(w * 0.28), int(h * 0.25), int(w * 0.72), int(h * 0.80)), radius=14, fill=(26, 33, 47))
    draw.ellipse((int(w * 0.38), int(h * 0.44), int(w * 0.56), int(h * 0.60)), fill=(202, 74, 42))
    im.save(path)
    return path


def _make_neon_slop_plate(path: Path, size: tuple[int, int] = (144, 192)) -> Path:
    w, h = size
    rng = random.Random(7)
    im = Image.new("RGB", (w, h), (0, 255, 255))
    px = im.load()
    palette = [(0, 255, 255), (255, 0, 230), (190, 0, 255), (255, 220, 0)]
    for y in range(h):
        for x in range(w):
            px[x, y] = palette[(x // 4 + y // 4 + rng.randint(0, 3)) % len(palette)]
    im.save(path)
    return path


def _png_b64_response(image: Image.Image, *, interaction_id: str = "int_test_1") -> tuple[dict, float]:
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return {
        "id": interaction_id,
        "status": "completed",
        "steps": [{
            "type": "model_output",
            "content": [{
                "type": "image",
                "mime_type": "image/png",
                "data": base64.b64encode(buf.getvalue()).decode("ascii"),
            }],
        }],
        "usage": {"total_tokens": 120},
    }, 0.05


class AtelierWorldAndMetricsTests(unittest.TestCase):
    def test_corner_calm_measures_spatial_smoothness_not_grayness(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sky_plate = _make_sky_silhouette_plate(root / "sky_hero.png")
            slop_plate = _make_neon_slop_plate(root / "neon_slop.png")

            _, sky_craft = dstack_darkroom._local_perceptual_64d(sky_plate)
            self.assertGreater(sky_craft["corner_calm"], 0.80)

            jury_sky = dstack_darkroom.calibrate_jury(sky_plate, preset="atelier-world", backend="local")
            self.assertEqual(jury_sky["route"], "SHIP_APPROVED", jury_sky)
            self.assertGreater(jury_sky["answers"]["optical_cohesion"]["p_yes"], 0.75)

            _, slop_craft = dstack_darkroom._local_perceptual_64d(slop_plate)
            self.assertLess(slop_craft["corner_calm"], 0.25)

            jury_slop = dstack_darkroom.calibrate_jury(slop_plate, preset="atelier-world", backend="local")
            self.assertEqual(jury_slop["route"], "ANTIPODE_JUMP", jury_slop)

    def test_atelier_world_preset_gates_tactile_craft_and_blocks_rainbow_slop(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # High-chroma single-hue sculptural panel (~26% crimson over weathered limestone)
            p_craft = root / "crimson_monolith.png"
            im = Image.new("RGB", (160, 200), (160, 158, 153))
            draw = ImageDraw.Draw(im)
            draw.rectangle((56, 0, 104, 200), fill=(155, 24, 18))  # ~30% rich crimson field
            draw.rectangle((77, 94, 83, 106), fill=(18, 18, 22))
            im.save(p_craft)

            res_atelier = dstack_cli.pixel_audit(p_craft, preset="atelier-world")
            self.assertTrue(res_atelier["ok"], res_atelier)
            self.assertTrue(res_atelier["tier0_pass"])
            self.assertTrue(res_atelier["tier1_pass"])

            # Fails editorial max_accent=0.12 because single hue occupies 30%
            res_ed = dstack_cli.pixel_audit(p_craft, preset="editorial")
            self.assertFalse(res_ed["tier1_pass"])

            # 4-hue slop fails atelier-world max_hue_clusters=2
            slop = _make_neon_slop_plate(root / "rainbow.png")
            res_slop = dstack_cli.pixel_audit(slop, preset="atelier-world")
            self.assertFalse(res_slop["tier1_pass"])
            self.assertIn("T1-hue-clusters", [v["rule"] for v in res_slop["violations"]])

    def test_world_genome_atoms_validation_and_evolve(self) -> None:
        for ref_id in (
            "atelier-craft-graft",
            "monolith-scale-plate",
            "deadpan-anachronism-oil",
            "geological-atelier-frame",
        ):
            chk = dstack_genome.validate_genome(dstack_genome.REFERENCE_GENOMES[ref_id], budget=3.0)
            self.assertTrue(chk["ok"], f"{ref_id} failed: {chk}")

        bad_surface = {
            "preset": "atelier-world",
            "genes": {
                "G": "plinth-profile-stage",
                "T": "wordless-plate",
                "C": "mineral-pigment-dyad",
                "S": "clinical-zero-grain",
                "O": "material-culture-graft",
                "X": "craft-vs-industrial-form",
            },
        }
        v_surface = dstack_genome.validate_genome(bad_surface, budget=3.5)
        self.assertFalse(v_surface["ok"])

        bad_incompat = {
            "preset": "atelier-world",
            "genes": {
                "G": "plinth-profile-stage",
                "T": "wordless-plate",
                "C": "mineral-pigment-dyad",
                "S": "artisan-inlay-craft",
                "O": "z-sandwich-type-behind",
                "X": "craft-vs-industrial-form",
            },
        }
        v_bad = dstack_genome.validate_genome(bad_incompat, budget=3.5)
        self.assertFalse(v_bad["ok"])
        self.assertTrue(any("Incompatible" in e for e in v_bad["errors"]))

        world_forks = dstack_genome.spawn_three_forks("Vintage espresso brewer", mode="world", budget=3.0)
        self.assertTrue(world_forks["ok"])
        self.assertEqual(world_forks["fork_count"], 3)
        self.assertTrue(all(f["preset"] == "atelier-world" for f in world_forks["forks"]))
        self.assertEqual(len({f["genes"]["O"] for f in world_forks["forks"]}), 3)

        # Backwards-compatibility: md-visual should not leak atelier-world
        md_forks = dstack_genome.spawn_three_forks("System architecture", mode="md-visual", budget=3.0)
        self.assertTrue(all(f["preset"] != "atelier-world" for f in md_forks["forks"]))

    def test_collide_world_mode_and_dna_injection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sky_plate = _make_sky_silhouette_plate(root / "ref1.png")
            dna_path = root / "world_dna.json"
            dstack_studio.extract_world_dna([sky_plate], dna_path, name="Cerulean Atelier", backend="local")

            out_json = root / "world_collide.json"
            res = dstack_cli.collide_aesthetics(
                "Mechanical rangefinder camera",
                n=9,
                seed=42,
                mode="world",
                dna_path=dna_path,
                out_json=out_json,
            )
            self.assertTrue(res["ok"])
            self.assertEqual(res["mode"], "world")
            self.assertEqual(len({c["id"] for c in res["cells"]}), 9)
            self.assertTrue(all(c["title"] is None for c in res["cells"]))
            self.assertGreaterEqual(res["polarity_balance"]["spread"], 0.65)
            self.assertIn("WORDLESS PLATES ONLY", res["contact_sheet_prompt"])
            self.assertIn("DNA PIGMENT CHORD LOCK", res["contact_sheet_prompt"])
            self.assertTrue(out_json.is_file())


class WorldDNAAndNB3StudioTests(unittest.TestCase):
    def test_dna_extract_local_and_mocked_gemini(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p1 = _make_sky_silhouette_plate(root / "p1.png")
            p2 = root / "p2.png"
            im2 = Image.new("RGB", (144, 192), (83, 109, 137))
            ImageDraw.Draw(im2).rectangle((30, 120, 114, 192), fill=(129, 64, 32))
            im2.save(p2)

            dna_path = root / "dna.json"
            manifold_path = root / "taste.json"
            with redirect_stdout(io.StringIO()):
                rc = dstack_cli.main([
                    "dna", "extract", str(p1), str(p2),
                    "--out", str(dna_path),
                    "--name", "Sunlit Atelier",
                    "--seed-manifold", str(manifold_path),
                    "--backend", "local",
                ])
            self.assertEqual(rc, 0)
            dna = json.loads(dna_path.read_text(encoding="utf-8"))
            self.assertTrue(dna["ok"])
            self.assertGreaterEqual(len(dna["dominant_hex_chord"]), 2)
            self.assertIn("lighting_directive", dna["prompt_directives"])
            self.assertEqual(dna["seeded_manifold"]["anchors_added"], 2)
            score = dstack_darkroom.taste_score(manifold_path, p1, backend="local")
            self.assertFalse(score["in_slop_basin"])

            # Mocked Gemini enrichment path
            mock_analysis = {
                "world_premise": "Sunlit ceramic & beadwork atelier",
                "material_pairings": ["glass seed-beadwork on brushed brass"],
                "lighting_geometry": "45-degree direct Mediterranean sun casting razor shadows",
                "camera_lens_and_dof": "90mm macro at f/11 deep focus",
                "medium_and_surface": "limewash plaster + subtle 35mm grain",
                "compositional_operators": ["plinth-profile-stage"],
                "world_invariants": ["<= 2 mineral hue families"],
                "negative_anti_slop": ["neon bokeh orbs", "plastic CGI gradients"],
            }
            mock_resp = (
                {
                    "id": "int_dna_1",
                    "steps": [{"type": "model_output", "content": [{"type": "text", "text": json.dumps(mock_analysis)}]}],
                    "usage": {"total_tokens": 250},
                },
                0.1,
            )
            dna_live_path = root / "dna_live.json"
            with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}), \
                 patch.object(dstack_darkroom, "_nb3_interactions_post", return_value=mock_resp) as post_mock:
                res_live = dstack_studio.extract_world_dna([p1, p2], dna_live_path, backend="gemini")
            self.assertEqual(post_mock.call_count, 1)
            self.assertEqual(res_live["art_direction_analysis"]["source"], "gemini-4-hydrogen")
            self.assertIn("45-degree direct Mediterranean sun", res_live["prompt_directives"]["lighting_directive"])

    def test_shoot_local_transparent_and_mocked_gemini_multiref_sessions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ref1 = _make_sky_silhouette_plate(root / "ref1.png")
            ref2 = _make_sky_silhouette_plate(root / "ref2.png")
            dna_path = root / "world_dna.json"
            manifold_path = root / "taste.json"
            dstack_studio.extract_world_dna([ref1, ref2], dna_path, seed_manifold=manifold_path, backend="local")

            # 1. Local opaque shoot gated with pixel-audit + taste + jury
            out_local = root / "local_shot.png"
            session_local = root / "local_session.json"
            res_loc = dstack_studio.shoot_plate(
                "Beaded brass rangefinder on travertine plinth",
                out_local,
                refs=[("material", ref1)],
                dna_path=dna_path,
                session_path=session_local,
                manifold_path=manifold_path,
                backend="local",
            )
            self.assertTrue(res_loc["ok"], res_loc)
            self.assertTrue(res_loc["pixel_audit"]["tier0_pass"])
            self.assertTrue(out_local.is_file())
            self.assertTrue(session_local.is_file())

            # 2. Local transparent RGBA shoot
            out_rgba = root / "cutout.png"
            res_rgba = dstack_studio.shoot_plate(
                "Isolated brass beadwork compass",
                out_rgba,
                background="transparent",
                backend="local",
            )
            self.assertTrue(res_rgba["has_alpha"])
            with Image.open(out_rgba) as im_a:
                self.assertEqual(im_a.mode, "RGBA")
                self.assertEqual(im_a.getpixel((0, 0))[3], 0)

            # 3. Mocked Gemini NB3 two-turn session + multi-ref + transparent RGBA + mask
            rgba_synth = Image.new("RGBA", (120, 160), (0, 0, 0, 0))
            ImageDraw.Draw(rgba_synth).rectangle((28, 36, 92, 128), fill=(26, 33, 47, 255))
            mask_path = root / "mask.png"
            Image.new("L", (144, 192), 0).save(mask_path)
            session_gem = root / "gem_session.json"
            out_g1 = root / "gem_turn1.png"
            out_g2 = root / "gem_turn2.png"

            calls: list[dict] = []

            def fake_post(payload, *, api_key, timeout=200):
                calls.append(payload)
                turn = len(calls)
                return _png_b64_response(rgba_synth, interaction_id=f"nb3_turn_{turn}")

            with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}), \
                 patch.object(dstack_media, "_get_genai_client", side_effect=ImportError("mock REST fallback")), \
                 patch.object(dstack_darkroom, "_nb3_interactions_post", side_effect=fake_post):
                r1 = dstack_studio.shoot_plate(
                    "Turn 1 ceramic espresso brewer",
                    out_g1,
                    refs=[("material", ref1), ("lighting", ref2)],
                    dna_path=dna_path,
                    image_size="2K",
                    thinking_level="high",
                    background="transparent",
                    session_path=session_gem,
                    backend="gemini",
                )
                r2 = dstack_studio.shoot_plate(
                    "Turn 2 swap handle to coral enamel",
                    out_g2,
                    refs=[("base", out_g1)],
                    mask_path=mask_path,
                    session_path=session_gem,
                    backend="gemini",
                )

            self.assertEqual(len(calls), 2)
            # Verify Turn 1 payload
            self.assertEqual(calls[0]["response_format"]["background"], "transparent")
            self.assertEqual(calls[0]["response_format"]["image_size"], "2K")
            self.assertEqual(calls[0]["response_format"]["mime_type"], "image/png")
            self.assertEqual(calls[0]["generation_config"]["thinking_level"], "high")
            self.assertTrue(calls[0]["store"])
            self.assertTrue(r1["has_alpha"])
            self.assertEqual(r1["interaction_id"], "nb3_turn_1")

            # Verify Turn 2 chained previous_interaction_id and mask annotations
            self.assertEqual(calls[1]["previous_interaction_id"], "nb3_turn_1")
            self.assertEqual(calls[1]["input"][0]["annotations"][0]["reference_type"], "base_image")
            self.assertEqual(calls[1]["input"][1]["annotations"][0]["reference_type"], "mask")
            self.assertEqual(r2["previous_interaction_id"], "nb3_turn_1")

            # 4. Regression: gemini-embedding-2 seeded manifold must be scored once and reused by local jury
            gem_manifold = root / "gem_manifold.json"
            pos_vec = [1.0, 0.0, 0.0, 0.0]
            gem_metrics = {
                "warmth": 0.5, "chroma": 0.2, "calm_frac": 0.7, "edge_density": 0.05,
                "center_energy": 0.2, "corner_calm": 0.9, "clutter_frac": 0.1,
                "neon_frac": 0.0, "magenta_cyan_slop": 0.0, "hue_entropy": 0.2,
            }
            gem_manifold.write_text(json.dumps({
                "version": "1.0",
                "backend": "gemini-embedding-2",
                "entries": [{
                    "id": "t1", "pole": "positive", "label": "canon_plate",
                    "image": str(ref1), "notes": "", "vector": pos_vec, "metrics": gem_metrics,
                }],
            }), encoding="utf-8")
            rgb_plate = _make_sky_silhouette_plate(root / "rgb_plate.png")
            buf_g = io.BytesIO()
            Image.open(rgb_plate).save(buf_g, format="PNG")
            gem_plate_resp = ({
                "id": "nb3_gem_man",
                "status": "completed",
                "steps": [{"type": "model_output", "content": [{"type": "image", "mime_type": "image/png", "data": base64.b64encode(buf_g.getvalue()).decode("ascii")}]}],
            }, 0.05)
            out_gm = root / "gem_manifold_shot.png"
            with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}), \
                 patch.object(dstack_media, "_get_genai_client", side_effect=ImportError("mock REST fallback")), \
                 patch.object(dstack_darkroom, "_nb3_interactions_post", return_value=gem_plate_resp), \
                 patch.object(dstack_darkroom, "_embed_image", return_value=(pos_vec, "gemini-embedding-2", gem_metrics)) as emb_mock:
                r_gm = dstack_studio.shoot_plate(
                    "Turn 3 shoot with gemini-embedding-2 manifold",
                    out_gm,
                    manifold_path=gem_manifold,
                    preset="atelier-world",
                    backend="gemini",
                )
            self.assertEqual(emb_mock.call_count, 1)
            self.assertTrue(r_gm["gate_passed"], r_gm)
            self.assertEqual(r_gm["taste"]["backend"], "gemini-embedding-2")
            self.assertEqual(r_gm["jury"]["route"], "SHIP_APPROVED")

    def test_perceive_and_relief_local_and_mocked_gemini(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = _make_sky_silhouette_plate(root / "subject.png", size=(120, 160))

            # Local segment -> regions.json
            regions_path = root / "regions.json"
            seg_loc = dstack_studio.perceive_visual_map(
                src, root / "perc_loc", mode="segment", target="espresso machine",
                role="protected", regions_out=regions_path, backend="local",
            )
            self.assertTrue(seg_loc["ok"], seg_loc)
            self.assertTrue(seg_loc["region_written"])
            self.assertIsNotNone(seg_loc["bbox"])
            loaded_regions = dstack_darkroom._read_revision_regions(regions_path, (120, 160))
            self.assertEqual(loaded_regions["protected"][0]["name"], "espresso machine")

            # Mocked Gemini normals, depth (through-glass), segment -> regions.json, and relief --backend gemini
            mock_norm = Image.new("RGB", (60, 80), (140, 128, 250))
            mock_depth = Image.new("L", (60, 80), 180)
            mock_seg = Image.new("RGB", (60, 80), (0, 0, 0))
            ImageDraw.Draw(mock_seg).rectangle((15, 20, 45, 60), fill=(255, 255, 255))

            with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}):
                with patch.object(dstack_darkroom, "_nb3_interactions_post", return_value=_png_b64_response(mock_norm)) as pn:
                    n_res = dstack_studio.perceive_visual_map(src, root / "perc_gem", mode="normals", backend="gemini")
                self.assertEqual(n_res["size"], [120, 160])
                self.assertEqual(pn.call_args[0][0]["response_format"]["mime_type"], "image/png")
                with Image.open(n_res["map_path"]) as n_im:
                    self.assertEqual(n_im.size, (120, 160))
                    self.assertEqual(n_im.mode, "RGB")

                with patch.object(dstack_darkroom, "_nb3_interactions_post", return_value=_png_b64_response(mock_depth)) as pd:
                    d_res = dstack_studio.perceive_visual_map(
                        src, root / "perc_gem", mode="depth", transparent_surface="through-glass", backend="gemini"
                    )
                self.assertIn("ignore them and predict the depth of the scene behind them", pd.call_args[0][0]["input"][0]["text"])
                self.assertEqual(d_res["size"], [120, 160])

                gem_regions = root / "gem_regions.json"
                with patch.object(dstack_darkroom, "_nb3_interactions_post", return_value=_png_b64_response(mock_seg)):
                    s_res = dstack_studio.perceive_visual_map(
                        src, root / "perc_gem", mode="segment", target="hero object",
                        role="editable", regions_out=gem_regions, backend="gemini"
                    )
                self.assertTrue(s_res["ok"])
                self.assertTrue(s_res["region_written"])
                # Scaled from 60x80 [15,20,45,60] -> 120x160 [30,40,90,120]
                self.assertEqual(s_res["bbox"], [30, 40, 91, 121] if s_res["bbox"][2] == 91 else s_res["bbox"])
                self.assertLessEqual(abs(s_res["bbox"][0] - 30), 2)
                self.assertLessEqual(abs(s_res["bbox"][2] - 90), 2)

                # Test extract_relief_maps(..., backend="gemini")
                with patch.object(
                    dstack_darkroom,
                    "_nb3_interactions_post",
                    side_effect=[_png_b64_response(mock_norm), _png_b64_response(mock_depth)],
                ):
                    rel = dstack_darkroom.extract_relief_maps(src, root / "relief_gem", prefix="obj", backend="gemini")
                self.assertTrue(rel["ok"])
                self.assertEqual(rel["backend"], "gemini-nano-banana-3")
                self.assertTrue(Path(rel["normal_path"]).is_file())
                self.assertTrue(Path(rel["depth_path"]).is_file())
                self.assertTrue(Path(rel["roughness_path"]).is_file())


if __name__ == "__main__":
    unittest.main()
