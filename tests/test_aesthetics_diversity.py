"""Unit tests for skills/dstack/scripts/dstack_aesthetics.py and the 100-style diversity benchmark."""

from __future__ import annotations

import io
import json
import math
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "skills" / "dstack" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import dstack_aesthetics as da  # noqa: E402


class TestAestheticsMathAndCalibration(unittest.TestCase):
    def test_vendi_score_identities(self) -> None:
        # 4 identical vectors -> effective diversity = 1.0
        identical = [[1.0, 0.0, 0.0, 0.0] for _ in range(4)]
        self.assertAlmostEqual(da.compute_vendi_score(identical), 1.0, places=3)

        # 4 mutually orthogonal vectors -> effective diversity = 4.0
        ortho = [
            [1.0, 0.0, 0.0, 0.0],
            [0.0, 1.0, 0.0, 0.0],
            [0.0, 0.0, 1.0, 0.0],
            [0.0, 0.0, 0.0, 1.0],
        ]
        self.assertAlmostEqual(da.compute_vendi_score(ortho), 4.0, places=3)

        # Two orthogonal clusters of 2 identical items each -> effective diversity = 2.0
        two_clusters = [
            [1.0, 0.0, 0.0, 0.0],
            [1.0, 0.0, 0.0, 0.0],
            [0.0, 1.0, 0.0, 0.0],
            [0.0, 1.0, 0.0, 0.0],
        ]
        self.assertAlmostEqual(da.compute_vendi_score(two_clusters), 2.0, places=3)

    def test_binary_calibration_perfect_and_inverted(self) -> None:
        y_true = [1, 1, 1, 0, 0, 0]
        y_score = [0.95, 0.88, 0.72, 0.25, 0.14, 0.03]
        cal = da.compute_binary_calibration(y_true, y_score, higher_is_positive=True)
        self.assertEqual(cal["auroc"], 1.0)
        self.assertEqual(cal["best_f1"], 1.0)
        self.assertEqual(cal["youden_j"], 1.0)
        self.assertGreaterEqual(cal["best_threshold"], 0.25)
        self.assertLessEqual(cal["best_threshold"], 0.72)

        # Inverted direction (lower score = positive)
        cal_inv = da.compute_binary_calibration([0, 0, 0, 1, 1, 1], y_score, higher_is_positive=False)
        self.assertEqual(cal_inv["auroc"], 1.0)
        self.assertEqual(cal_inv["best_f1"], 1.0)

    def test_quality_scoring_penalizes_slop_and_subject_leakage(self) -> None:
        good = da.compute_text_quality_score({
            "is_generic_slop": {"noul": 0.02},
            "has_physical_mechanism": {"noul": 0.96},
            "has_subject_leakage": {"noul": 0.04},
            "craft_specificity": {"score": 3.8, "confidence": 0.91},
            "aesthetic_family": {"choice": "spatial_optical_type", "confidence": 0.95},
        })
        slop = da.compute_text_quality_score({
            "is_generic_slop": {"noul": 0.97},
            "has_physical_mechanism": {"noul": 0.05},
            "has_subject_leakage": {"noul": 0.10},
            "craft_specificity": {"score": 0.3, "confidence": 0.85},
            "aesthetic_family": {"choice": "generic_slop", "confidence": 0.96},
        })
        leak = da.compute_text_quality_score({
            "is_generic_slop": {"noul": 0.05},
            "has_physical_mechanism": {"noul": 0.90},
            "has_subject_leakage": {"noul": 0.94},
            "craft_specificity": {"score": 3.2, "confidence": 0.88},
            "aesthetic_family": {"choice": "photographic_darkroom", "confidence": 0.90},
        })
        self.assertGreater(good["quality_score"], 0.85)
        self.assertLess(slop["quality_score"], 0.05)
        self.assertTrue(da.passes_anti_slop_gate(good))
        self.assertFalse(da.passes_anti_slop_gate(slop))
        self.assertFalse(da.passes_anti_slop_gate(leak))


class TestAntiSlopDiversitySelectors(unittest.TestCase):
    def _build_adversarial_pool(self) -> list[dict]:
        """Construct an adversarial style pool proving why both Decision-2 and Embedding-2 are required:
        - 3 near-duplicate clones with the HIGHEST quality (traps top_k_quality into mode collapse)
        - 3 mutually orthogonal slop traps on axes 4..6 (traps pure_mmr into selecting diverse slop)
        - 4 genuinely distinct canonical styles on axes 0..3
        """
        def _item(sid: str, label: str, fam: str, vec: list[float], p_slop: float, craft: float, dup_group: str | None = None) -> dict:
            q = (1.0 - p_slop) * (0.45 * (craft / 4.0) + 0.35 * (1.0 - p_slop) + 0.20)
            return {
                "id": sid,
                "label": label,
                "family": fam,
                "dup_group": dup_group,
                "text_vec": da.l2_normalize(vec),
                "scores": {
                    "p_slop": p_slop,
                    "p_mechanism": 1.0 - p_slop,
                    "p_subject_leakage": 0.05,
                    "craft_score": craft,
                    "quality_score": round(q, 4),
                },
            }

        return [
            # High-craft canonical cluster with 2 near-duplicate clones (highest quality -> traps top_k_quality)
            _item("canon/anamorphic", "canonical", "spatial", [0.95, 0.30, 0.0, 0.0, 0.0, 0.0, 0.0], 0.01, 3.98, "g_ana"),
            _item("dup/anamorphic_1", "near_duplicate", "spatial", [0.96, 0.25, 0.12, 0.0, 0.0, 0.0, 0.0], 0.01, 3.96, "g_ana"),
            _item("dup/anamorphic_2", "near_duplicate", "spatial", [0.94, 0.33, -0.08, 0.0, 0.0, 0.0, 0.0], 0.01, 3.95, "g_ana"),
            # 3 other genuinely distinct canonical styles (mild shared craft component -> dist ~0.85)
            _item("canon/woodblock", "canonical", "print", [0.15, 0.98, 0.0, 0.0, 0.0, 0.0, 0.0], 0.02, 3.70),
            _item("canon/blueprint", "canonical", "arch", [0.15, 0.15, 0.97, 0.0, 0.0, 0.0, 0.0], 0.03, 3.60),
            _item("canon/schlieren", "canonical", "sci", [0.15, 0.15, 0.15, 0.96, 0.0, 0.0, 0.0], 0.02, 3.55),
            # 3 maximally distant slop traps on orthogonal axes (dist = 1.0 -> traps pure_mmr!)
            _item("slop/cyberpunk", "slop", "generic_slop", [0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0], 0.97, 0.25),
            _item("slop/saas_kpi", "slop", "generic_slop", [0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0], 0.96, 0.30),
            _item("slop/vaporwave", "slop", "generic_slop", [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0], 0.95, 0.20),
        ]

    def test_anti_slop_mmr_beats_both_ablations(self) -> None:
        pool = self._build_adversarial_pool()

        # 1. top_k_quality collapses onto all 3 anamorphic clones
        topk = da.select_styles(pool, k=4, strategy="top_k_quality")
        m_topk = da.evaluate_portfolio(topk, dup_cos_ceiling=0.85)
        self.assertGreaterEqual(m_topk["dup_cluster_collisions"], 2)
        self.assertLess(m_topk["vendi_score"], 2.5)

        # 2. pure_mmr leaks slop items because slop sits on orthogonal axes (dist = 1.0)
        mmr_only = da.select_styles(pool, k=4, strategy="pure_mmr", seed=7)
        m_mmr = da.evaluate_portfolio(mmr_only, dup_cos_ceiling=0.85)
        self.assertGreaterEqual(m_mmr["slop_count"], 2)

        # 3. anti_slop_mmr gets 0 slop, 0 duplicate collisions, all 4 families, and high Vendi!
        anti = da.select_styles(pool, k=4, strategy="anti_slop_mmr", dup_cos_ceiling=0.85, wildcard_slot=True)
        m_anti = da.evaluate_portfolio(anti, dup_cos_ceiling=0.85)
        self.assertEqual(m_anti["slop_count"], 0)
        self.assertEqual(m_anti["dup_cluster_collisions"], 0)
        self.assertEqual(m_anti["unique_valid_families"], 4)
        self.assertGreater(m_anti["vendi_score"], 3.5)
        self.assertTrue(anti[-1].get("is_wildcard"))

    def test_gray_zone_pair_arbiter_blocks_subtle_clone(self) -> None:
        # Cosine similarity 0.78 sits below dup_cos_ceiling=0.85, inside gray zone [0.72, 0.85)
        u = da.l2_normalize([1.0, 0.0, 0.0])
        v_gray = da.l2_normalize([0.78, math.sqrt(1.0 - 0.78**2), 0.0])
        w_orth = da.l2_normalize([0.0, 0.0, 1.0])

        pool = [
            {"id": "a", "label": "canonical", "family": "f1", "dup_group": "g1", "text_vec": u, "scores": {"p_slop": 0.02, "p_mechanism": 0.95, "p_subject_leakage": 0.02, "craft_score": 3.9, "quality_score": 0.95}},
            {"id": "a_subtle_clone", "label": "near_duplicate", "family": "f1", "dup_group": "g1", "text_vec": v_gray, "scores": {"p_slop": 0.02, "p_mechanism": 0.94, "p_subject_leakage": 0.02, "craft_score": 3.85, "quality_score": 0.94}},
            {"id": "b_distinct", "label": "canonical", "family": "f2", "text_vec": w_orth, "scores": {"p_slop": 0.03, "p_mechanism": 0.90, "p_subject_leakage": 0.03, "craft_score": 3.5, "quality_score": 0.86}},
        ]

        arbiter_calls: list[tuple[str, str]] = []

        def _mock_arbiter(cand: dict, closest: dict) -> float:
            arbiter_calls.append((cand["id"], closest["id"]))
            return 0.92 if cand["id"] == "a_subtle_clone" else 0.05

        chosen = da.select_styles(
            pool,
            k=2,
            strategy="anti_slop_mmr",
            dup_cos_ceiling=0.85,
            gray_zone_low=0.72,
            pair_arbiter=_mock_arbiter,
            wildcard_slot=False,
        )
        self.assertEqual([c["id"] for c in chosen], ["a", "b_distinct"])
        self.assertEqual(arbiter_calls, [("a_subtle_clone", "a")])


class TestWireContractsAndCLI(unittest.TestCase):
    def test_gemini_decision2_rest_payload_and_image_modality(self) -> None:
        captured: list[tuple[str, dict]] = []

        def _fake_post(url: str, payload: dict, **kwargs):
            captured.append((url, payload))
            if url.endswith("/decisions"):
                return {
                    "answers": {
                        "is_visual_slop": {"type": "noul", "noul": 0.04, "confidence": 0.96},
                        "has_tactile_craft": {"type": "noul", "noul": 0.94, "confidence": 0.94},
                        "visual_craft_score": {"type": "score", "score": 3.6, "confidence": 0.88, "probabilities": {}},
                        "visual_medium": {"type": "choice", "choice": "printmaking_archival", "confidence": 0.92},
                    },
                    "usage": {"total_input_tokens": 412, "total_output_tokens": 0},
                }
            return {"embedding": {"values": [0.6, 0.8, 0.0, 0.0]}}

        im = Image.new("RGB", (64, 64), (220, 210, 195))
        buf = io.BytesIO()
        im.save(buf, format="JPEG")

        with mock.patch.object(da, "_post_json", side_effect=_fake_post):
            res = da.evaluate_style_image("test/plate", buf.getvalue(), backend="gemini", api_key="test-key")

        self.assertEqual(len(captured), 2)
        self.assertTrue(captured[0][0].endswith("/v1beta/decisions"))
        self.assertEqual(captured[0][1]["model"], "gemini-decision-2")
        self.assertEqual(captured[0][1]["input"][1]["type"], "image")
        self.assertTrue(captured[1][0].endswith("/models/gemini-embedding-2:embedContent"))
        # Image embedding uses inline_data ONLY (never mixed with text)
        self.assertEqual(len(captured[1][1]["content"]["parts"]), 1)
        self.assertIn("inline_data", captured[1][1]["content"]["parts"][0])
        self.assertAlmostEqual(res["scores"]["p_visual_slop"], 0.04, places=3)
        self.assertEqual(res["usage"]["total_output_tokens"], 0)

    def test_cli_offline_roundtrip_on_100_style_corpus(self) -> None:
        corpus = ROOT / "benchmarks" / "aesthetics-diversity" / "style_corpus_100.json"
        self.assertTrue(corpus.is_file(), "style_corpus_100.json must exist")
        tmp_store = Path("/tmp/test_dstack_aesthetics_100.jsonl")
        try:
            r1 = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "dstack_aesthetics.py"), "evaluate", str(corpus), "--out", str(tmp_store), "--backend", "local"],
                capture_output=True,
                text=True,
                check=True,
            )
            j1 = json.loads(r1.stdout)
            self.assertTrue(j1["ok"])
            self.assertEqual(j1["count"], 100)

            r2 = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "dstack_aesthetics.py"), "select", str(tmp_store), "--k", "8", "--strategy", "anti_slop_mmr"],
                capture_output=True,
                text=True,
                check=True,
            )
            j2 = json.loads(r2.stdout)
            self.assertTrue(j2["ok"])
            self.assertEqual(j2["metrics"]["count"], 8)
            self.assertEqual(j2["metrics"]["slop_count"], 0)
        finally:
            if tmp_store.exists():
                tmp_store.unlink()


if __name__ == "__main__":
    unittest.main()
