"""Unit tests for LanceDB-backed dstack_aesthetics_db.py and dstack_aesthetics_harvest.py."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pytest
from PIL import Image

pytest.importorskip("lancedb")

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

    def test_elo_vote_competitive_repulsion_and_cie_lab_harmony(self) -> None:
        # 1. Elo vote persists wins/losses and shifts rating cleanly
        v = self.db.record_vote(
            "print/cyanotype-botanical",
            ["spatial/anamorphic-perspective-type", "rig/hasselblad-portra-daylight"],
            k_factor=32.0,
        )
        self.assertTrue(v["ok"])
        self.assertGreater(v["winner"]["elo_after"], 1525.0)
        self.assertEqual(v["winner"]["elo_wins"], 2)
        rec = self.db.get("print/cyanotype-botanical")
        self.assertGreater(rec["scores"]["elo_rating"], 1525.0)
        self.assertEqual(rec["scores"]["elo_wins"], 2)
        loser_rec = self.db.get("spatial/anamorphic-perspective-type")
        self.assertLess(loser_rec["scores"]["elo_rating"], 1490.0)
        self.assertEqual(loser_rec["scores"]["elo_losses"], 1)

        # 2. Competitive hex repulsion (--avoid-hex) drops Prussian blue cyanotype
        avoid_res = self.db.search(None, avoid_hex="#0E3B7C", min_avoid_de=22.0, k=5, backend="local", anti_slop=True)
        avoid_ids = [h["id"] for h in avoid_res["hits"]]
        self.assertNotIn("print/cyanotype-botanical", avoid_ids)
        self.assertIn("spatial/anamorphic-perspective-type", avoid_ids)

        # 3. Competitive visual repulsion (--away-from-image) drops the blue reference plate itself
        repel_res = self.db.search(
            None,
            away_from_image=self.img_blue_path,
            repel_ceiling=0.90,
            require_visual=True,
            k=5,
            backend="local",
            anti_slop=True,
        )
        repel_ids = [h["id"] for h in repel_res["hits"]]
        self.assertNotIn("print/cyanotype-botanical", repel_ids)
        self.assertIn("spatial/anamorphic-perspective-type", repel_ids)
        self.assertGreaterEqual(repel_res["repel_dropped"], 1)

        # 4. CIE Lab complementary harmony maps blue toward warm orange/terracotta opponent
        targets = ddb.lab_harmony_targets("#0E3B7C", harmony="complementary")
        base_lab = ddb.hex_to_lab("#0E3B7C")
        self.assertAlmostEqual(targets[0][1], -base_lab[1], places=4)
        self.assertAlmostEqual(targets[0][2], -base_lab[2], places=4)

    def test_multimodal_nb3_payload_compile_and_verify_transfer(self) -> None:
        payload_path = self.tmp_dir / "nb3_payload.json"
        comp = self.db.compile_blueprint(
            "spatial/anamorphic-perspective-type",
            slot_values={"TITLE": "TURN", "SPATIAL_SYSTEM": "shadows"},
            sref_specs=["print/cyanotype-botanical::0.8"],
            attach_refs=True,
            nb3_aspect_ratio="9:16",
            nb3_image_size="2K",
            emit_nb3_payload=payload_path,
        )
        self.assertTrue(payload_path.is_file())
        self.assertEqual(len(comp["attached_refs"]), 1)
        self.assertEqual(comp["attached_refs"][0]["id"], "print/cyanotype-botanical")
        saved = json.loads(payload_path.read_text(encoding="utf-8"))
        self.assertEqual(saved["model"], "gemini-nano-banana-3")
        self.assertEqual(saved["response_format"]["aspect_ratio"], "9:16")
        self.assertIsInstance(saved["input"], list)
        self.assertEqual(saved["input"][0]["type"], "text")
        self.assertIn("MULTIMODAL STYLE TRANSFER PROTOCOL", saved["input"][0]["text"])
        self.assertEqual(saved["input"][1]["type"], "image")
        self.assertEqual(saved["input"][1]["mime_type"], "image/jpeg")

        # Offline probes are stand-ins: the sheet is drawn, and the library keeps no score from them.
        style = "spatial/anamorphic-perspective-type"
        proof_jpg = self.tmp_dir / "transfer_proof.jpg"
        offline = self.db.verify_transfer(style, backend="local", proof_sheet=proof_jpg)
        self.assertTrue(offline["placeholder"])
        self.assertTrue(proof_jpg.is_file())
        self.assertEqual(self.db.get(style)["scores"]["transfer_fidelity"], -1.0)

        # A live check stores what it measured.
        probe = ddb._synthesize_local_proof_jpeg("probe")
        with (
            mock.patch.object(ddb, "render_proof_image", return_value=(probe, 0.1)),
            mock.patch.object(da, "embed_style_image", return_value=[1.0] * 8),
            mock.patch.object(da, "call_decision_model", side_effect=lambda *a, **k: da._local_decide_image(probe)),
        ):
            live = self.db.verify_transfer(style, backend="gemini")
        self.assertNotIn("placeholder", live)
        self.assertGreaterEqual(live["transfer_fidelity"], 0.0)
        self.assertLessEqual(live["transfer_fidelity"], 1.0)
        stored = self.db.get(style)["scores"]["transfer_fidelity"]
        self.assertAlmostEqual(stored, live["transfer_fidelity"], places=3)

    def test_schema_migration_and_inbox_ingestion(self) -> None:
        import lancedb
        import pyarrow as pa

        # Build a legacy table missing collection, transfer_fidelity, elo_wins, elo_losses
        mig_path = self.tmp_dir / "legacy.lance"
        full_schema = ddb.build_arrow_schema(128)
        drop_cols = {"collection", "transfer_fidelity", "elo_wins", "elo_losses"}
        legacy_schema = pa.schema([f for f in full_schema if f.name not in drop_cols])
        row = ddb.normalize_record({
            "id": "legacy/plate-1",
            "title": "Legacy Plate",
            "prompt_text": "Matte linen botanical engraving with fine copperplate hatching.",
            "text_vec": da.embed_style_text("linen botanical copperplate", backend="local", dim=128),
        }, dim=128)
        legacy_row = {k: v for k, v in row.items() if k not in drop_cols}
        conn = lancedb.connect(str(mig_path))
        conn.create_table(ddb.TABLE_NAME, data=[legacy_row], schema=legacy_schema, mode="overwrite")

        # Opening via AestheticsDB must auto-migrate in-place without losing rows
        mdb = ddb.AestheticsDB(mig_path, dim=128)
        rec = mdb.get("legacy/plate-1")
        self.assertEqual(rec["collection"], "public-cc0")
        self.assertEqual(rec["scores"]["elo_wins"], 0)
        self.assertEqual(rec["scores"]["transfer_fidelity"], -1.0)

        # Personal drop-in inbox ingestion (.txt prompt, X bookmark .json, .png image)
        inbox = self.tmp_dir / "my_inbox"
        inbox.mkdir()
        (inbox / "terracotta.txt").write_text(
            "Anamorphic perspective cast terracotta louvers arranged along a 45-degree colonnade with physical shadow occlusion and raking daylight, matte mineral pigment #C84B31 on archival travertine, Hasselblad medium-format film grain.",
            encoding="utf-8",
        )
        (inbox / "x_bookmarks.json").write_text(
            json.dumps([
                {
                    "tweet": {
                        "full_text": "RT @designer: Brutalist poured concrete atrium with recessed negative-space stencil typography, physical occlusion shadows, architectural daylight perspective, and subtle 35mm film grain https://t.co/abc123 #architecture"
                    }
                }
            ]),
            encoding="utf-8",
        )
        # Create a textured high-contrast PNG plate with tactile grain
        from PIL import ImageDraw

        im = Image.new("RGB", (320, 320), (242, 236, 224))
        dr = ImageDraw.Draw(im)
        dr.rectangle((28, 28, 175, 290), fill=(28, 34, 46))
        dr.ellipse((150, 70, 295, 215), fill=(198, 72, 46))
        px = im.load()
        for y in range(320):
            for x in range(320):
                r, g, b = px[x, y]
                n = ((x * 13 + y * 29) % 23) - 11
                px[x, y] = (max(0, min(255, r + n)), max(0, min(255, g + n)), max(0, min(255, b + n)))
        im.save(inbox / "specimen.png", format="PNG")

        res = mdb.ingest_inbox(inbox, collection="personal", backend="local", dup_cos_ceiling=0.98)
        self.assertTrue(res["ok"])
        self.assertGreaterEqual(res["accepted"], 2)
        personal_hits = mdb.search(None, collection="personal", k=10, backend="local", anti_slop=False)
        self.assertGreaterEqual(personal_hits["count"], 2)

    def test_nb2_render_proofs_helium_redistill_and_atlas(self) -> None:
        import dstack_aesthetics_atlas as atlas
        import dstack_aesthetics_bulk as dbulk

        # 1. Bootstrap missing visual proof for text-only optical_rig row in self.db
        st_before = self.db.stats()
        self.assertEqual(st_before["with_image_vec_and_thumb"], 2)
        pr_rep = dbulk.render_missing_proofs(
            db_path=self.db_path,
            limit=2,
            families=["photographic_darkroom"],
            backend="local",
            workers=2,
        )
        self.assertTrue(pr_rep["ok"])
        self.assertEqual(pr_rep["bootstrapped_visual"], 1)
        self.assertEqual(self.db.stats()["with_image_vec_and_thumb"], 3)

        # 2. Export self-contained interactive 2D Taste-Space Atlas HTML
        atlas_html = self.tmp_dir / "taste_atlas.html"
        at_rep = atlas.build_taste_atlas(db_path=self.db_path, out_html=atlas_html)
        self.assertTrue(at_rep["ok"])
        self.assertEqual(at_rep["total_nodes"], 4)
        self.assertEqual(at_rep["visual_nodes"], 3)
        html_txt = atlas_html.read_text(encoding="utf-8")
        self.assertIn("AestheticsDB Taste-Space Atlas", html_txt)
        self.assertIn("spatial/anamorphic-perspective-type", html_txt)
        self.assertIn("data:image/webp;base64,", html_txt)

    def test_open_storage_export_pull_merge_and_duckdb_verify(self) -> None:
        import dstack_aesthetics_sync as sync

        # Insert one personal record that MUST be excluded from public commercial-clean exports!
        self.db.upsert([{
            "id": "personal/private-brand-ref",
            "title": "Private Client Moodboard",
            "collection": "personal",
            "source": "inbox:private",
            "license": "Personal Reference (User Inbox)",
            "prompt_text": "Private unreleased brand study.",
            "text_vec": da.embed_style_text("private unreleased brand study", backend="local", dim=128),
        }])
        self.assertEqual(self.db.stats()["total_styles"], 5)

        bundle_dir = self.tmp_dir / "open_bundle"
        exp = sync.export_corpus_bundle(
            db_path=self.db_path,
            out_dir=bundle_dir,
            github_repo="vamsiramakrishnan/dstack",
            release_tag="aesthetics-corpus-test",
        )
        self.assertTrue(exp["ok"])
        self.assertEqual(exp["total_styles"], 4)  # personal record strictly excluded!
        self.assertEqual(exp["excluded_private_or_nc_rows"], 1)
        self.assertTrue((bundle_dir / "aesthetics-corpus.parquet").is_file())
        self.assertTrue((bundle_dir / "aesthetics-corpus-lite.parquet").is_file())
        self.assertTrue((bundle_dir / "aesthetics-lance.tar.gz").is_file())
        self.assertTrue((bundle_dir / "aesthetics-atlas.html").is_file())
        self.assertTrue((bundle_dir / "manifest.json").is_file())
        self.assertTrue((bundle_dir / "README.md").is_file())

        # 1. Pull Parquet from bundle directory with SHA-256 verification
        pulled_pq = self.tmp_dir / "pulled_pq.lance"
        p1 = sync.pull_corpus(db_path=pulled_pq, url=str(bundle_dir), mode="parquet", verify_sha256=True)
        self.assertTrue(p1["ok"])
        self.assertTrue(p1["sha256_verified"])
        self.assertEqual(p1["total_styles"], 4)
        self.assertEqual(p1["visual_styles"], 2)

        # 2. Pull with --merge preserves existing personal records while adding public styles!
        pdb = ddb.AestheticsDB(pulled_pq)
        pdb.upsert([{
            "id": "personal/kept-on-merge",
            "title": "Kept Personal Style",
            "collection": "personal",
            "prompt_text": "Personal matte watercolor blueprint.",
            "text_vec": da.embed_style_text("personal watercolor", backend="local", dim=128),
        }])
        p_merge = sync.pull_corpus(db_path=pulled_pq, url=str(bundle_dir), mode="parquet", merge=True)
        self.assertEqual(p_merge["total_styles"], 5)
        self.assertEqual(pdb.get("personal/kept-on-merge")["collection"], "personal")

        # 3. Pull pre-indexed LanceDB tarball with SHA-256 verification
        pulled_tar = self.tmp_dir / "pulled_tar.lance"
        p2 = sync.pull_corpus(db_path=pulled_tar, url=str(bundle_dir), mode="lance-tar", verify_sha256=True)
        self.assertTrue(p2["ok"])
        self.assertTrue(p2["sha256_verified"])
        self.assertEqual(p2["total_styles"], 4)

        # 4. DuckDB zero-copy SQL verification directly on Parquet file
        ver = sync.verify_remote_parquet(str(bundle_dir / "aesthetics-corpus-lite.parquet"))
        self.assertTrue(ver["ok"])
        self.assertEqual(ver["total_rows"], 4)
        self.assertEqual(ver["visual_rows"], 2)


FULL = [768**-0.5] * 768  # SigLIP and Gemini fill all 768 places, and a local vector only the first 128


@pytest.fixture
def siglip_library(tmp_path):
    db = ddb.AestheticsDB(tmp_path / "styles.lance")
    plate = _make_jpeg((200, 90, 40))
    style = {"id": "print/linen", "kind": "blueprint", "title": "Linen plate", "prompt_text": "A plate on linen"}
    db.create_or_overwrite([style | {"text_vec": FULL, "image_vec": FULL, "thumb_webp": plate}])
    return db


def test_styles_are_only_compared_with_the_backend_that_embedded_them(siglip_library, tmp_path):
    found = siglip_library.search("linen", backend="local", anti_slop=False)
    assert [hit["id"] for hit in found["hits"]] == ["print/linen"] and found["modality"] == "bm25"
    assert found["note"].startswith("Ranked by words only.") and "--backend siglip" in found["note"]
    missed = siglip_library.search("concrete", backend="local", anti_slop=False)
    assert missed["hits"] == [] and "--backend siglip" in missed["note"]
    (tmp_path / "plate.jpg").write_bytes(_make_jpeg((200, 90, 40)))
    for image in ("image_path", "away_from_image"):
        with pytest.raises(ValueError, match="--backend siglip"):
            siglip_library.search("linen", backend="local", **{image: tmp_path / "plate.jpg"})
    (tmp_path / "inbox").mkdir()
    with pytest.raises(ValueError, match="--backend siglip"):
        siglip_library.ingest_inbox(tmp_path / "inbox", backend="local")
    with mock.patch.object(da, "embed_style_text", return_value=FULL):
        found = siglip_library.search("linen", backend="siglip", anti_slop=False)
    assert found["hits"][0]["id"] == "print/linen" and "note" not in found
    assert siglip_library.search(None, near_hex="#c85a28", backend="local", anti_slop=False)["ok"] is True  # no vector is used


def test_a_library_with_vectors_of_two_backends_has_to_be_converted(siglip_library):
    siglip_library.upsert([{"id": "own/ink", "title": "Ink", "text_vec": da.embed_style_text("ink", backend="local")}])
    for backend in ("local", "siglip"):
        assert not siglip_library.comparable(backend)
    found = siglip_library.search("ink", backend="siglip", anti_slop=False)
    assert found["hits"][0]["id"] == "own/ink" and "--mode reembed-siglip" in found["note"]


def test_a_transfer_test_leaves_out_a_comparison_that_means_nothing(siglip_library):
    assert siglip_library.verify_transfer("print/linen", backend="local")["anchor_sim"] is None


def test_a_download_never_replaces_your_own_styles_or_mixes_two_backends(siglip_library, tmp_path):
    import dstack_aesthetics_sync as sync

    corpus = str(tmp_path / "bundle")
    sync.export_corpus_bundle(db_path=siglip_library.db_path, out_dir=corpus, include_atlas=False)
    mine = ddb.AestheticsDB(tmp_path / "mine.lance")
    vector = da.embed_style_text("ink", backend="local")
    mine.upsert([{"id": "own/ink", "title": "Ink", "collection": "personal", "text_vec": vector}])
    for mode in ("parquet", "lance-tar"):
        with pytest.raises(ValueError, match="1 of your own styles.*--merge"):
            sync.pull_corpus(db_path=mine.db_path, url=corpus, mode=mode)
    with pytest.raises(ValueError, match="--mode reembed-siglip"):
        sync.pull_corpus(db_path=mine.db_path, url=corpus, merge=True)
    assert mine.get("own/ink")["title"] == "Ink"
    mine.upsert([{"id": "own/ink", "title": "Ink", "collection": "personal", "text_vec": FULL}])
    assert sync.pull_corpus(db_path=mine.db_path, url=corpus, merge=True)["total_styles"] == 2


def _row(db: ddb.AestheticsDB, style_id: str) -> dict:
    return db.open_table().search().where(f"id = '{style_id}'").to_list()[0]


def test_a_second_run_over_the_inbox_keeps_votes_and_pictures(siglip_library, tmp_path):
    """The one prompt is there already, and the other one starts with the same 42 characters."""
    db = ddb.AestheticsDB(tmp_path / "mine.lance")
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    start = "Create an editorial poster in the style of a "
    (inbox / "a.txt").write_text(start + "letterpress broadside on cotton rag with deep deboss and two spot inks.")
    (inbox / "b.txt").write_text(start + "cyanotype photogram of ferns, prussian blue wash, taped edges, raking sun.")
    clear = {"is_duplicate": False}
    with (
        mock.patch.object(ddb.AestheticsDB, "check_duplicate", return_value=clear),
        mock.patch.object(da, "passes_anti_slop_gate", return_value=True),
    ):
        first = db.ingest_inbox(inbox, backend="local")
        ids = [item["id"] for item in first["items"]]
        assert len(set(ids)) == 2 == db.open_table().count_rows()
        db.record_vote(ids[0], [ids[1]])
        db.open_table().update(where=f"id = '{ids[0]}'", values={"thumb_webp": b"a proof"})
        again = db.ingest_inbox(inbox, backend="local")
    assert [item["stage"] for item in again["items"]] == ["unchanged"] * 2
    kept = _row(db, ids[0])
    assert (kept["thumb_webp"], kept["elo_wins"]) == (b"a proof", 1)
    db.upsert([db.get(ids[0]) | {"elo_wins": 0, "elo_losses": 0, "summary": "Described again"}])
    assert (_row(db, ids[0])["elo_wins"], _row(db, ids[0])["summary"]) == (1, "Described again")


def test_the_first_style_of_a_library_keeps_all_its_fields(tmp_path):
    db = ddb.AestheticsDB(tmp_path / "new.lance")
    db.upsert([{"id": "own/ink", "title": "Ink", "slots": {"SUBJECT": {}}, "invariants": ["A grid"], "medium": ["ink"]}])
    style = db.get("own/ink")
    assert (list(style["slots"]), style["invariants"], style["medium"]) == (["SUBJECT"], ["A grid"], ["ink"])


@pytest.fixture
def corpus(siglip_library, tmp_path):
    import dstack_aesthetics_sync as sync

    sync.export_corpus_bundle(db_path=siglip_library.db_path, out_dir=tmp_path / "bundle", include_atlas=False)
    return str(tmp_path / "bundle")


@pytest.mark.parametrize("how", [{}, {"merge": True}, {"mode": "lite"}, {"mode": "lite", "merge": True}, {"mode": "lance-tar"}])
def test_an_update_keeps_votes_pictures_and_other_files(corpus, tmp_path, how):
    import dstack_aesthetics_sync as sync

    folder = tmp_path / "project"
    sync.pull_corpus(db_path=folder, url=corpus)
    (folder / "notes.md").write_text("Mine")
    db = ddb.AestheticsDB(folder)
    before = _row(db, "print/linen")["thumb_webp"]
    db.open_table().update(where="id = 'print/linen'", values={"elo_rating": 1532.0, "elo_wins": 2})
    sync.pull_corpus(db_path=folder, url=corpus, **how)
    row = _row(ddb.AestheticsDB(folder), "print/linen")
    assert (row["elo_rating"], row["elo_wins"]) == (1532.0, 2)
    assert before and row["thumb_webp"] == before
    assert (folder / "notes.md").read_text() == "Mine"


def test_an_update_never_drops_a_harvested_style_or_replaces_your_own(corpus, tmp_path):
    import dstack_aesthetics_sync as sync

    db = ddb.AestheticsDB(tmp_path / "mine.lance")
    db.upsert([{"id": "sref/plate", "title": "Plate", "source": "cma-cc0", "text_vec": FULL}])
    for mode in ("parquet", "lance-tar"):
        with pytest.raises(ValueError, match="1 styles of yours.*--merge"):
            sync.pull_corpus(db_path=db.db_path, url=corpus, mode=mode)
    db.upsert([{"id": "print/linen", "title": "My linen", "collection": "personal", "text_vec": FULL}])
    assert sync.pull_corpus(db_path=db.db_path, url=corpus, merge=True)["total_styles"] == 2
    db = ddb.AestheticsDB(db.db_path)
    assert (db.get("sref/plate")["title"], db.get("print/linen")["title"]) == ("Plate", "My linen")


def test_a_library_of_starter_styles_is_replaced_and_its_rebuild_keeps_your_own(corpus, tmp_path):
    import dstack_aesthetics_sync as sync

    path = tmp_path / "mine.lance"
    dh.build_universe(db_path=path, backend="local", matrix_limit=5, workers=2)
    ddb.AestheticsDB(path).upsert([{"id": "own/ink", "title": "Ink", "collection": "personal"}])
    dh.build_universe(db_path=path, backend="local", matrix_limit=5, workers=2)
    db = ddb.AestheticsDB(path)
    assert db.get("own/ink")["title"] == "Ink"
    db.open_table().delete("id = 'own/ink'")
    assert sync.pull_corpus(db_path=path, url=corpus)["total_styles"] == 1


def test_a_reference_can_be_added_to_a_downloaded_library_without_a_key(siglip_library, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    style = "Letterpress broadside on cotton rag with deep deboss, two spot inks and a visible grid of wood type."
    clear = {"is_duplicate": False}
    with (
        mock.patch.object(da, "embed_style_text", return_value=FULL),
        mock.patch.object(ddb.AestheticsDB, "check_duplicate", return_value=clear),
    ):
        assert siglip_library.ingest_prompt(style, backend="siglip")["accepted"] is True


def test_pictures_and_texts_can_come_from_different_backends(tmp_path):
    db = ddb.AestheticsDB(tmp_path / "mixed.lance")
    vector = da.embed_style_text("linen", backend="local")
    db.upsert([{"id": "a/linen", "title": "Linen", "text_vec": vector, "image_vec": FULL, "thumb_webp": b"x"}])
    assert "note" not in db.search("linen", backend="local", anti_slop=False)
    (tmp_path / "plate.jpg").write_bytes(_make_jpeg((200, 90, 40)))
    with pytest.raises(ValueError, match="cannot be compared"):
        db.search(None, image_path=tmp_path / "plate.jpg", backend="local")


if __name__ == "__main__":
    unittest.main()
