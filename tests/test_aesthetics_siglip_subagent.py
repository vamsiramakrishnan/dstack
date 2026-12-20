"""Offline unit tests for dstack_siglip2, dstack_aesthetics_subagent, and HF Viewer sharded export."""

from __future__ import annotations

import base64
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pytest
from PIL import Image, ImageDraw

np = pytest.importorskip("numpy")
pytest.importorskip("lancedb")
pq = pytest.importorskip("pyarrow.parquet")

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "skills" / "dstack" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import dstack_aesthetics_db as ddb  # noqa: E402
import dstack_aesthetics_subagent as dsub  # noqa: E402
import dstack_aesthetics_sync as dsync  # noqa: E402
import dstack_siglip2 as s2  # noqa: E402


def _make_plate_jpeg(bg: tuple[int, int, int], fg: tuple[int, int, int], accent: tuple[int, int, int]) -> bytes:
    im = Image.new("RGB", (320, 320), bg)
    dr = ImageDraw.Draw(im)
    dr.rectangle((24, 24, 190, 290), fill=fg)
    dr.ellipse((145, 70, 296, 220), fill=accent)
    for y in range(235, 300, 10):
        dr.line((195, y, 305, y), fill=(25, 25, 28), width=3)
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=88)
    return buf.getvalue()


class _FakeSigLIP2:
    """Deterministic lightweight 768-d embedder mock for fast offline unit tests."""

    def embed_texts(self, texts, *, batch_size: int = 32) -> np.ndarray:
        out = []
        for _idx, t in enumerate(texts):
            rng = np.random.default_rng(abs(hash(str(t))) % (2**32))
            v = rng.standard_normal(768).astype(np.float32)
            v /= max(1e-8, float(np.linalg.norm(v)))
            out.append(v)
        return np.vstack(out) if out else np.zeros((0, 768), dtype=np.float32)

    def embed_images(self, images, *, batch_size: int = 16) -> np.ndarray:
        out = []
        for b in images:
            raw = b if isinstance(b, (bytes, bytearray)) else b.tobytes()
            rng = np.random.default_rng(abs(hash(raw[:128])) % (2**32))
            v = rng.standard_normal(768).astype(np.float32)
            v /= max(1e-8, float(np.linalg.norm(v)))
            out.append(v)
        return np.vstack(out) if out else np.zeros((0, 768), dtype=np.float32)

    def embed_text(self, text: str) -> list[float]:
        return self.embed_texts([text])[0].tolist()

    def embed_image(self, img_or_bytes) -> list[float]:
        return self.embed_images([img_or_bytes])[0].tolist()


class TestSigLIP2AndSubagentPipeline(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_format_style_for_siglip_packs_key_fields(self) -> None:
        txt = s2.format_style_for_siglip({
            "title": "Swiss Vermilion Grid",
            "predicted_family": "editorial_grid",
            "medium": ["offset-lithograph", "poster"],
            "summary": "High-contrast asymmetrical grid.",
            "text_sref": {"surface_physics": "uncoated cotton rag", "lighting_geometry": "flat copy stand"},
            "prompt_text": "Asymmetrical 6-column modular layout for {{SUBJECT}}.",
        })
        self.assertIn("Swiss Vermilion Grid", txt)
        self.assertIn("editorial grid", txt)
        self.assertIn("uncoated cotton rag", txt)

    def test_subagent_commit_reembed_and_hf_viewer_export(self) -> None:
        fake = _FakeSigLIP2()
        db_path = self.tmp / "aesthetics.lance"
        wave_dir = self.tmp / "wave"
        wave_dir.mkdir()
        cp_path = self.tmp / "checkpoint.jsonl"

        img1 = _make_plate_jpeg((242, 236, 224), (24, 28, 34), (200, 75, 49))
        img2 = _make_plate_jpeg((16, 24, 38), (226, 186, 98), (34, 124, 165))
        p1 = ddb.measure_image_plate(img1)
        p2 = ddb.measure_image_plate(img2)

        meta_plates = [
            {
                "slot": 1,
                "seed_id": "hf-crello/aaa1",
                "checkpoint_key": "hf-crello:c1",
                "source": "hf-crello",
                "source_url": "https://huggingface.co/datasets/cyberagent/crello#id=c1",
                "license": "CDLA-Permissive-2.0 (cyberagent/crello)",
                "title_hint": "Swiss poster",
                "medium_hint": "poster",
                "dhash": "0011223344556677",
                "aspect_ratio": p1["aspect_ratio"],
                "mean_luma": p1["mean_luma"],
                "contrast_std": p1["contrast_std"],
                "key_luminance": p1["key_luminance"],
                "palette_hexes": p1["palette_hexes"],
                "primary_hex": p1["primary_hex"],
                "primary_lab": p1["primary_lab"],
                "thumb_webp_b64": base64.b64encode(p1["thumb_webp"]).decode("ascii"),
                "image_vec": fake.embed_image(p1["thumb_webp"]),
            },
            {
                "slot": 2,
                "seed_id": "hf-crello/bbb2",
                "checkpoint_key": "hf-crello:c2",
                "source": "hf-crello",
                "source_url": "https://huggingface.co/datasets/cyberagent/crello#id=c2",
                "license": "CDLA-Permissive-2.0 (cyberagent/crello)",
                "title_hint": "Promo slop",
                "medium_hint": "banner",
                "dhash": "8899aabbccddeeff",
                "aspect_ratio": p2["aspect_ratio"],
                "mean_luma": p2["mean_luma"],
                "contrast_std": p2["contrast_std"],
                "key_luminance": p2["key_luminance"],
                "palette_hexes": p2["palette_hexes"],
                "primary_hex": p2["primary_hex"],
                "primary_lab": p2["primary_lab"],
                "thumb_webp_b64": base64.b64encode(p2["thumb_webp"]).decode("ascii"),
                "image_vec": fake.embed_image(p2["thumb_webp"]),
            },
        ]
        meta_p = wave_dir / "sheet_01_meta.json"
        dist_p = wave_dir / "distilled_sheet_01.json"
        meta_p.write_text(json.dumps({"sheet_id": 1, "plates": meta_plates}), encoding="utf-8")
        dist_p.write_text(
            json.dumps([
                {
                    "slot": 1,
                    "accepted": True,
                    "id_slug": "swiss-vermilion-modular-grid",
                    "title": "Swiss Vermilion Modular Poster Grid",
                    "summary": "Asymmetrical 6-column modular Swiss typography with vermilion accent bar on newsprint.",
                    "family": "editorial_grid",
                    "medium": ["offset-lithograph", "poster"],
                    "prompt_text": "Render {{SUBJECT}} within an asymmetrical 6-column Swiss modular poster grid printed on matte cream rag paper #F2ECE0 with dense carbon black #181C22 typography and one disciplined vermilion #C84B31 anchor bar.",
                    "text_sref": {
                        "surface_physics": "matte cream uncoated rag paper with subtle lithographic ink tooth",
                        "lighting_geometry": "even diffuse copy-stand lighting with zero synthetic sheen",
                        "chroma_budget": "bone #F2ECE0, carbon #181C22, vermilion #C84B31",
                        "composition_topology": "asymmetrical 6-column grid with 40% open margin",
                        "line_and_edge": "razor-sharp grotesque type with delicate paper ink absorption",
                        "anti_slop_exclusions": "no glossy gradients, no SaaS cards",
                    },
                    "invariants": ["Strict modular column alignment.", "Authentic matte uncoated paper stock."],
                    "anti_slop": ["no generic glossy CGI", "no cluttered drop shadows"],
                    "p_visual_slop": 0.04,
                    "p_slop": 0.03,
                    "p_mechanism": 0.95,
                    "p_subject_leakage": 0.04,
                    "visual_craft_score": 3.6,
                    "craft_score": 3.7,
                },
                {
                    "slot": 2,
                    "accepted": False,
                    "p_visual_slop": 0.88,
                    "p_slop": 0.88,
                    "craft_score": 1.1,
                    "reject_reason": "Generic promo template",
                },
            ]),
            encoding="utf-8",
        )
        (wave_dir / "wave_manifest.json").write_text(
            json.dumps({
                "ok": True,
                "sheets": [{"sheet_id": 1, "meta_json": str(meta_p), "out_json": str(dist_p)}],
            }),
            encoding="utf-8",
        )

        with mock.patch.object(s2, "get_siglip2", return_value=fake):
            res = dsub.commit_subagent_wave(wave_dir=wave_dir, db_path=db_path, checkpoint_path=cp_path)
            self.assertTrue(res["ok"])
            self.assertEqual(res["committed_new"], 1)
            self.assertEqual(res["dropped_stats"]["subagent_rejected_slop_or_low_craft"], 1)

            re_res = dsub.reembed_db_siglip2(db_path=db_path)
            self.assertTrue(re_res["ok"])
            self.assertEqual(re_res["reembedded_text_rows"], 1)
            self.assertEqual(re_res["reembedded_image_rows"], 1)

            # Export bundle and verify HF Viewer sharded Parquet has native Image struct metadata
            bundle_dir = self.tmp / "bundle"
            exp = dsync.export_corpus_bundle(db_path=db_path, out_dir=bundle_dir, include_atlas=False, include_lance_tar=False)
            self.assertTrue(exp["ok"])
            shard_p = bundle_dir / "data" / "train-00000-of-00001.parquet"
            self.assertTrue(shard_p.is_file())
            tbl = pq.read_table(shard_p)
            self.assertEqual(tbl.num_rows, 1)
            self.assertIn("image", tbl.column_names)
            hf_meta = json.loads(tbl.schema.metadata[b"huggingface"].decode("utf-8"))
            self.assertEqual(hf_meta["info"]["features"]["image"]["_type"], "Image")


if __name__ == "__main__":
    unittest.main()
