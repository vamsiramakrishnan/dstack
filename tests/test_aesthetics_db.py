"""Unit tests for LanceDB-backed dstack_aesthetics_db.py and dstack_aesthetics_harvest.py."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "skills" / "dstack" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import dstack_aesthetics as da  # noqa: E402
import dstack_aesthetics_db as ddb  # noqa: E402
import dstack_aesthetics_harvest as dh  # noqa: E402


def _make_jpeg(rgb: tuple[int, int, int], size: tuple[int, int] = (320, 320)) -> bytes:
    im = Image.new("RGB", size, rgb)
    px = im.load()
    for y in range(size[1]):
        for x in range(size[0]):
            g = ((x * 29 + y * 53) % 31) - 15
            px[x, y] = (
                max(0, min(255, rgb[0] + g)),
                max(0, min(255, rgb[1] + g)),
                max(0, min(255, rgb[2] + g)),
            )
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=86)
    return buf.getvalue()


class TestAestheticsLanceDB(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_dir = Path(self._tmp.name)
        self.db_path = self.tmp_dir / "aesthetics.lance"
        self.db = ddb.AestheticsDB(self.db_path, dim=128)

        img_warm = _make_jpeg((200, 75, 49))
        img_blue = _make_jpeg((14, 59, 124))
        ps_warm = ddb.measure_image_plate(img_warm)
        ps_blue = ddb.measure_image_plate(img_blue)

        records = [
            {
                "id": "spatial/anamorphic-perspective-type",
                "kind": "blueprint",
                "title": "Anamorphic Perspective Typography Poster",
                "family": "spatial_optical_type",
                "medium": ["poster", "architectural-installation"],
                "prompt_text": "9:16 perspective typography installation titled {{TITLE}} with {{MAIN_COLOR}} accent.",
                "slots": {
                    "TITLE": {"type": "string", "default": "PHASE"},
                    "SPATIAL_SYSTEM": {"type": "enum", "values": ["negative-space", "shadows", "angled-fins"], "default": "angled-fins"},
                    "MAIN_COLOR": {"type": "color", "default": "#C84B31"},
                },
                "branch_rules": {
                    "SPATIAL_SYSTEM": {
                        "negative-space": "Cut openings through receding walls.",
                        "shadows": "Cast aligned directional shadows.",
                        "angled-fins": "Slice the title across repeated parallel angled fins.",
                    }
                },
                "invariants": ["Title occupies 35-55% of frame physically."],
                "anti_slop": ["no flat digital text overlay"],
                "palette_hexes": ["#EAE6DE", "#C84B31", "#1E2024"],
                "primary_hex": "#C84B31",
                "scores": {"p_slop": 0.02, "p_mechanism": 0.97, "p_subject_leakage": 0.02, "craft_score": 3.8, "quality_score": 0.94, "predicted_family": "spatial_optical_type"},
                "text_vec": da.embed_style_text("anamorphic perspective typography angled fins architectural poster", backend="local", dim=128),
                "image_vec": da.embed_style_image(img_warm, backend="local", dim=128),
                "thumb_webp": ps_warm["thumb_webp"],
            },
            {
                "id": "print/cyanotype-botanical",
                "kind": "sref",
                "title": "Prussian Blue Cyanotype Photogram",
                "family": "printmaking_archival",
                "medium": ["cyanotype", "botanical-plate"],
                "prompt_text": "Sun-exposed ferric ammonium citrate cyanotype print in deep Prussian blue #0E3B7C on cold-press watercolor rag.",
                "text_sref": {
                    "surface_physics": "hand-brushed watercolor rag tooth with uneven chemical coat edges",
                    "lighting_geometry": "direct contact UV attenuation shadows",
                    "chroma_budget": "monochrome Prussian blue #0E3B7C and chalk white",
                },
                "palette_hexes": ["#0E3B7C", "#F4F2EC"],
                "primary_hex": "#0E3B7C",
                "scores": {"p_slop": 0.03, "p_mechanism": 0.95, "p_subject_leakage": 0.03, "craft_score": 3.6, "quality_score": 0.91, "predicted_family": "printmaking_archival"},
                "text_vec": da.embed_style_text("prussian blue cyanotype photogram watercolor rag botanical", backend="local", dim=128),
                "image_vec": da.embed_style_image(img_blue, backend="local", dim=128),
                "thumb_webp": ps_blue["thumb_webp"],
            },
            {
                "id": "rig/hasselblad-portra-daylight",
                "kind": "optical_rig",
                "title": "Hasselblad Portra Daylight Rig",
                "family": "photographic_darkroom",
                "medium": ["medium-format", "optical-rig"],
                "prompt_text": "Hasselblad 500C/M 80mm f/2.8 Planar on Kodak Portra 400 EI 200 matte C-print.",
                "palette_hexes": ["#F2EDE4", "#242220"],
                "primary_hex": "#F2EDE4",
                "scores": {"p_slop": 0.02, "p_mechanism": 0.96, "p_subject_leakage": 0.01, "craft_score": 3.7, "quality_score": 0.93, "predicted_family": "photographic_darkroom"},
                "text_vec": da.embed_style_text("hasselblad portra 400 medium format matte darkroom c-print", backend="local", dim=128),
            },
            {
                "id": "slop/neon-cyberpunk-trap",
                "kind": "blueprint",
                "title": "Neon Cyberpunk Masterpiece",
                "family": "generic_slop",
                "medium": ["digital-slop"],
                "prompt_text": "8k ultra detailed neon cyberpunk masterpiece dramatic cinematic lighting trending on artstation.",
                "palette_hexes": ["#FF00CC", "#00FFFF"],
                "primary_hex": "#FF00CC",
                "scores": {"p_slop": 0.97, "p_mechanism": 0.05, "p_subject_leakage": 0.15, "craft_score": 0.3, "quality_score": 0.01, "predicted_family": "generic_slop"},
                "text_vec": da.embed_style_text("neon cyberpunk masterpiece 8k cinematic lighting", backend="local", dim=128),
            },
        ]
        self.db.create_or_overwrite(records)
        self.img_blue_path = self.tmp_dir / "query_blue.jpg"
        self.img_blue_path.write_bytes(img_blue)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_hybrid_search_blocks_slop_and_filters_by_cie_lab(self) -> None:
        res = self.db.search("anamorphic perspective architectural poster", k=3, backend="local", anti_slop=True)
        self.assertTrue(res["ok"])
        ids = [h["id"] for h in res["hits"]]
        self.assertEqual(ids[0], "spatial/anamorphic-perspective-type")
        self.assertNotIn("slop/neon-cyberpunk-trap", ids)

        # Color query near vermilion #C84B31 should isolate the warm poster, not Prussian blue cyanotype
        col_res = self.db.search(None, near_hex="#C84B31", max_de=18.0, k=5, backend="local", anti_slop=True)
        col_ids = [h["id"] for h in col_res["hits"]]
        self.assertIn("spatial/anamorphic-perspective-type", col_ids)
        self.assertNotIn("print/cyanotype-botanical", col_ids)

    def test_pure_image_vec_search_and_lazy_contact_sheet(self) -> None:
        sheet = self.tmp_dir / "hits.jpg"
        res = self.db.search(image_path=self.img_blue_path, k=2, backend="local", sheet_out=sheet)
        self.assertEqual(res["modality"], "image_vec")
        self.assertEqual(res["hits"][0]["id"], "print/cyanotype-botanical")
        self.assertTrue(sheet.is_file())
        with Image.open(sheet) as im:
            self.assertGreater(im.width, 200)

    def test_compile_prunes_unused_branches_and_composes_orthogonal_layers(self) -> None:
        comp = self.db.compile_blueprint(
            "spatial/anamorphic-perspective-type",
            slot_values={"TITLE": "ALIGN", "SPATIAL_SYSTEM": "angled-fins", "MAIN_COLOR": "#0E44B8"},
            sref_specs=["print/cyanotype-botanical::5.0"],
            optical_id="rig/hasselblad-portra-daylight",
        )
        self.assertTrue(comp["ok"])
        self.assertEqual(comp["active_branches_emitted"], 1)
        self.assertEqual(comp["unused_branches_pruned"], 2)
        prompt = comp["compiled_prompt"]
        self.assertIn("parallel angled fins", prompt)
        self.assertNotIn("Cut openings through receding walls", prompt)
        self.assertNotIn("Cast aligned directional shadows", prompt)
        self.assertIn("ORTHOGONAL SREF CHORD", prompt)
        self.assertIn("OPTICAL RIG", prompt)

        # Enum validation rejects invalid slot value
        with self.assertRaises(ValueError):
            self.db.compile_blueprint("spatial/anamorphic-perspective-type", slot_values={"SPATIAL_SYSTEM": "hologram"})

    def test_wildcard_and_stats_and_offline_harvest_pipeline(self) -> None:
        wc = self.db.wildcard(["spatial/anamorphic-perspective-type"], k=2)
        self.assertEqual(wc["count"], 2)
        self.assertNotIn("spatial/anamorphic-perspective-type", [w["id"] for w in wc["wildcards"]])
        self.assertNotIn("slop/neon-cyberpunk-trap", [w["id"] for w in wc["wildcards"]])

        st = self.db.stats()
        self.assertEqual(st["total_styles"], 4)
        self.assertEqual(st["with_image_vec_and_thumb"], 2)

        # Offline harvest smoke test writes a populated LanceDB with funnel telemetry
        h_db = self.tmp_dir / "harvest.lance"
        rep = dh.build_universe(db_path=h_db, backend="local", matrix_limit=15, workers=2)
        self.assertTrue(rep["ok"])
        self.assertGreater(rep["funnel"]["committed_total"], 40)

    def test_bulk_streamer_pre_distill_dedup_checkpoint_and_indexes(self) -> None:
        import dstack_aesthetics_bulk as dbulk

        bulk_db = self.tmp_dir / "bulk.lance"
        cp_path = self.tmp_dir / "checkpoint.jsonl"

        # Create realistic high-contrast plates: 2 distinct layouts + 1 exact clone + 1 flat blank plate
        def _poster(bg: tuple[int, int, int], fg: tuple[int, int, int], accent: tuple[int, int, int], flip: bool) -> bytes:
            from PIL import ImageDraw

            im = Image.new("RGB", (320, 320), bg)
            dr = ImageDraw.Draw(im)
            if not flip:
                dr.rectangle((20, 20, 180, 290), fill=fg)
                dr.ellipse((140, 60, 300, 220), fill=accent)
                for y in range(230, 300, 12):
                    dr.line((190, y, 305, y), fill=(25, 25, 28), width=4)
            else:
                dr.polygon([(160, 15), (305, 160), (160, 305), (15, 160)], fill=fg)
                dr.rectangle((30, 30, 120, 130), fill=accent)
                dr.rectangle((210, 210, 300, 290), fill=(245, 240, 230))
            px = im.load()
            for y in range(320):
                for x in range(320):
                    r, g, b = px[x, y]
                    n = ((x * 7 + y * 13) % 19) - 9
                    px[x, y] = (max(0, min(255, r + n)), max(0, min(255, g + n)), max(0, min(255, b + n)))
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=88)
            return buf.getvalue()

        img_a = _poster((238, 232, 220), (26, 28, 34), (200, 75, 49), flip=False)
        img_b = _poster((18, 24, 38), (226, 186, 98), (34, 124, 165), flip=True)
        flat_blank = Image.new("RGB", (320, 320), (128, 128, 128))
        fb_buf = io.BytesIO()
        flat_blank.save(fb_buf, format="JPEG", quality=85)
        img_flat = fb_buf.getvalue()

        preloaded = [
            {
                "seed_id": "smithsonian-chndm/aaa1",
                "checkpoint_key": "smithsonian-chndm:rec1",
                "source": "smithsonian-chndm",
                "source_url": "https://example.org/1",
                "license": "CC0 1.0 (Smithsonian Open Access)",
                "title_hint": "Poster A",
                "medium_hint": "Poster",
                "img_bytes": img_a,
            },
            {
                "seed_id": "smithsonian-chndm/aaa2_clone",
                "checkpoint_key": "smithsonian-chndm:rec2",
                "source": "smithsonian-chndm",
                "source_url": "https://example.org/2",
                "license": "CC0 1.0 (Smithsonian Open Access)",
                "title_hint": "Poster A Clone",
                "medium_hint": "Poster",
                "img_bytes": img_a,
            },
            {
                "seed_id": "cma-cc0/bbb1",
                "checkpoint_key": "cma-cc0:rec3",
                "source": "cma-cc0",
                "source_url": "https://example.org/3",
                "license": "CC0 1.0 (Cleveland Museum of Art)",
                "title_hint": "Print B",
                "medium_hint": "Print",
                "img_bytes": img_b,
            },
            {
                "seed_id": "hf-crello/flat_slop",
                "checkpoint_key": "hf-crello:rec4",
                "source": "hf-crello",
                "source_url": "https://example.org/4",
                "license": "CDLA-Permissive-2.0 (cyberagent/crello)",
                "title_hint": "Blank card",
                "medium_hint": "graphic-design-layout",
                "img_bytes": img_flat,
            },
        ]

        rep = dbulk.run_bulk_visual_stream(
            db_path=bulk_db,
            backend="local",
            preloaded_items=preloaded,
            checkpoint_path=cp_path,
            visual_only=True,
            workers=2,
        )
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["funnel"]["stage0_low_contrast_dropped"], 1)
        self.assertEqual(rep["funnel"]["stage0_dhash_dup_dropped"], 1)
        self.assertEqual(rep["funnel"]["committed_new"], 2)
        self.assertTrue(cp_path.is_file())

        # Re-running with same checkpoint should skip via dHash & log 0 new commits
        rep2 = dbulk.run_bulk_visual_stream(
            db_path=bulk_db,
            backend="local",
            preloaded_items=preloaded,
            checkpoint_path=cp_path,
            visual_only=True,
            workers=2,
        )
        self.assertEqual(rep2["funnel"]["committed_new"], 0)

        # Verify FastCosineIndex vectorized lookup and license provenance stats
        idx = dbulk.FastCosineIndex([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], dim=3)
        sim, pos = idx.max_sim([0.99, 0.1, 0.0])
        self.assertEqual(pos, 0)
        self.assertGreater(sim, 0.99)

        bdb = ddb.AestheticsDB(bulk_db)
        st = bdb.stats()
        self.assertEqual(st["total_styles"], 2)
        self.assertIn("CC0 1.0 (Smithsonian Open Access)", st["by_license"])
        opt = bdb.ensure_indexes(min_rows_for_ann=256, compact=True)
        self.assertTrue(opt["ok"])
        self.assertIn("fts:fts_text", opt["built"])

    def test_helium_distill_defaults_and_thought_safe_json_extract(self) -> None:
        self.assertEqual(ddb.DEFAULT_DISTILL_MODEL, "gemini-4-helium")
        self.assertEqual(ddb.DEFAULT_DISTILL_THINKING_LEVEL, "LOW")
        cfg = ddb._build_gen_config(temperature=0.2, thinking_level="LOW")
        self.assertEqual(cfg["thinkingConfig"], {"thinkingLevel": "LOW"})
        cfg_none = ddb._build_gen_config(temperature=0.2, thinking_level="NONE")
        self.assertNotIn("thinkingConfig", cfg_none)

        # Ensure thought parts are ignored cleanly when extracting JSON text
        fake_resp = {
            "candidates": [{
                "content": {
                    "parts": [
                        {"thought": True, "text": "Let me analyze the lighting geometry..."},
                        {"text": '{"id": "blueprint/test-helium", "title": "Helium Test"}'},
                    ]
                }
            }]
        }
        parsed = json.loads(ddb._extract_json_text(fake_resp))
        self.assertEqual(parsed["id"], "blueprint/test-helium")


if __name__ == "__main__":
    unittest.main()
