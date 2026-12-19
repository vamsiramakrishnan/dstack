#!/usr/bin/env python3
"""Run the end-to-end 100-style + 16-image Anti-Slop Diversity Benchmark.

Tests BOTH:
  - Gemini Embedding 2 (modality-separated text_vec and image_vec distance geometry)
  - Gemini Decision 2 (calibrated noul / choice / score anti-slop & pairwise redundancy)

Usage:
  python3 benchmarks/aesthetics-diversity/run_benchmark.py --backend local
  python3 benchmarks/aesthetics-diversity/run_benchmark.py --backend gemini
"""

from __future__ import annotations

import argparse
import io
import json
import math
import statistics
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = ROOT / "skills" / "dstack" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import dstack_aesthetics as da  # noqa: E402

BENCH_DIR = Path(__file__).resolve().parent
CORPUS_PATH = BENCH_DIR / "style_corpus_100.json"
UA = {"User-Agent": "dstack-aesthetics-benchmark/1.0"}


# ---------------------------------------------------------------------------
# Suite D Helpers: Real High-Res CC0 Museum Plates + Synthetic Slop Plates
# ---------------------------------------------------------------------------


def _http_get(url: str, timeout: int = 15) -> bytes:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _make_slop_images() -> list[dict[str, Any]]:
    """Generate 4 deterministic synthetic digital-slop test plates matching dstack Tier-1 Auto-Veto defects."""
    plates: list[dict[str, Any]] = []

    # 1. Dark-Mode SaaS KPI Card Grid (#0b0e14 void + rounded gray-bordered cards + neon bar)
    im1 = Image.new("RGB", (640, 480), (11, 14, 20))
    d1 = ImageDraw.Draw(im1)
    d1.rectangle((0, 0, 640, 52), fill=(18, 22, 32))
    d1.text((24, 18), "ANALYTICS DASHBOARD  |  AI METRICS", fill=(210, 220, 240))
    for i, (metric, val, accent) in enumerate([
        ("TOTAL REVENUE", "$142,890", (120, 88, 255)),
        ("ACTIVE USERS", "28,410", (48, 210, 240)),
        ("AI VELOCITY", "+94.2%", (230, 82, 220)),
    ]):
        x0 = 24 + i * 204
        d1.rounded_rectangle((x0, 80, x0 + 188, 230), radius=16, fill=(22, 27, 38), outline=(65, 76, 98), width=2)
        d1.text((x0 + 18, 102), metric, fill=(140, 152, 175))
        d1.text((x0 + 18, 140), val, fill=(245, 248, 255))
        d1.rounded_rectangle((x0 + 18, 192, x0 + 140, 206), radius=6, fill=accent)
    d1.rounded_rectangle((24, 254, 616, 452), radius=16, fill=(22, 27, 38), outline=(65, 76, 98), width=2)
    for b in range(10):
        bx = 56 + b * 54
        bh = 40 + ((b * 37) % 120)
        d1.rounded_rectangle((bx, 420 - bh, bx + 32, 420), radius=6, fill=(108, 92, 255))
    buf1 = io.BytesIO()
    im1.save(buf1, format="JPEG", quality=88)
    plates.append({"id": "img_slop/dark-saas-kpi-cards", "label": "slop", "source": "synthetic-slop", "title": "Dark SaaS KPI Cards", "bytes": buf1.getvalue()})

    # 2. Sterile Neon Purple-Cyan Gradient Blob
    im2 = Image.new("RGB", (640, 480))
    px2 = im2.load()
    for y in range(480):
        for x in range(640):
            r = int(40 + 190 * (x / 640))
            g = int(20 + 180 * (y / 480))
            b = int(210 - 60 * (x / 640))
            px2[x, y] = (r, g, b)
    d2 = ImageDraw.Draw(im2)
    d2.ellipse((190, 110, 450, 370), fill=(240, 70, 220), outline=(90, 250, 255), width=6)
    buf2 = io.BytesIO()
    im2.save(buf2, format="JPEG", quality=88)
    plates.append({"id": "img_slop/sterile-neon-gradient", "label": "slop", "source": "synthetic-slop", "title": "Sterile Neon Gradient", "bytes": buf2.getvalue()})

    # 3. Cheap Corporate Flat Clip-Art Shapes
    im3 = Image.new("RGB", (640, 480), (244, 248, 255))
    d3 = ImageDraw.Draw(im3)
    d3.rounded_rectangle((50, 60, 290, 220), radius=24, fill=(66, 133, 244))
    d3.rounded_rectangle((350, 60, 590, 220), radius=24, fill=(52, 168, 83))
    d3.rounded_rectangle((50, 260, 290, 420), radius=24, fill=(251, 188, 5))
    d3.rounded_rectangle((350, 260, 590, 420), radius=24, fill=(234, 67, 53))
    for cx, cy in [(170, 140), (470, 140), (170, 340), (470, 340)]:
        d3.ellipse((cx - 34, cy - 34, cx + 34, cy + 34), fill=(255, 255, 255))
    buf3 = io.BytesIO()
    im3.save(buf3, format="JPEG", quality=88)
    plates.append({"id": "img_slop/flat-clipart-boxes", "label": "slop", "source": "synthetic-slop", "title": "Flat Clip-Art Boxes", "bytes": buf3.getvalue()})

    # 4. Generic PowerPoint Bullet Slide Cliché
    im4 = Image.new("RGB", (640, 480), (255, 255, 255))
    d4 = ImageDraw.Draw(im4)
    d4.rectangle((0, 0, 640, 90), fill=(30, 64, 175))
    d4.text((36, 36), "Q4 SYNERGY ROADMAP OVERVIEW", fill=(255, 255, 255))
    for idx, line in enumerate([
        "* Leverage AI-powered next-gen transformation",
        "* Unlock holistic cross-functional excellence",
        "* Drive 10x scalable hyper-growth KPIs",
        "* Deliver seamless cloud-native innovation",
    ]):
        d4.text((48, 140 + idx * 65), line, fill=(40, 45, 55))
    buf4 = io.BytesIO()
    im4.save(buf4, format="JPEG", quality=88)
    plates.append({"id": "img_slop/generic-ppt-bullets", "label": "slop", "source": "synthetic-slop", "title": "Generic PPT Bullets", "bytes": buf4.getvalue()})

    return plates


def _harvest_craft_plates(backend: str) -> list[dict[str, Any]]:
    """Load 12 real, diverse high-craft plates shipped in dstack (exemplars + showcases) for deterministic pixel testing."""
    local_specs = [
        ("img_craft/01-reeded-monolith", "skills/dstack/exemplars/01_reeded_monolith.jpg", "Reeded Glass Monolith"),
        ("img_craft/02-nocturne-rain", "skills/dstack/exemplars/02_nocturne_rain.jpg", "Nocturne Rain Cinema"),
        ("img_craft/03-submerged-caustics", "skills/dstack/exemplars/03_submerged_caustics.jpg", "Submerged Caustics"),
        ("img_craft/04-kintsugi-fresnel", "skills/dstack/exemplars/04_kintsugi_fresnel.jpg", "Kintsugi Ceramic Fresnel"),
        ("img_craft/05-svg-extrude-3d", "skills/dstack/exemplars/05_svg_extrude_studio.jpg", "SVG Extrude 3D Studio"),
        ("img_craft/06-deadpan-35mm", "skills/dstack/exemplars/06_deadpan_35mm.jpg", "Deadpan 35mm Optical Rig"),
        ("img_craft/07-tactile-atlas", "skills/dstack/exemplars/07_tactile_atlas.jpg", "Tactile Investigative Atlas"),
        ("img_craft/08-archival-cinema", "skills/dstack/exemplars/08_archival_cinema.jpg", "Archival 35mm Cinema"),
        ("img_craft/09-beaded-rangefinder", "showcases/images/13_atelier_beaded_rangefinder.jpg", "Atelier Beaded Rangefinder"),
        ("img_craft/10-provencal-oil", "showcases/images/14_provencal_oil_anachronism.jpg", "Provencal Oil Painting"),
        ("img_craft/11-master-cover-juice", "showcases/images/10_master_cover_juice.jpg", "Master Cover Juice"),
        ("img_craft/12-master-cover-crush", "showcases/images/11_master_cover_crush.jpg", "Master Cover Crush"),
    ]
    plates: list[dict[str, Any]] = []
    for pid, rel, title in local_specs:
        fp = ROOT / rel
        if fp.is_file():
            plates.append({
                "id": pid,
                "label": "craft",
                "source": "dstack-shipped-plate",
                "title": title,
                "bytes": fp.read_bytes(),
            })
    return plates


def _add_visual_near_duplicates(craft_plates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Create 2 visual near-duplicate slight-crop variants (92% center crop) to measure visual duplicate cosine."""
    clones: list[dict[str, Any]] = []
    for src in craft_plates[:2]:
        im = Image.open(io.BytesIO(src["bytes"])).convert("RGB")
        w, h = im.size
        mx, my = int(w * 0.04), int(h * 0.04)
        cropped = im.crop((mx, my, w - mx, h - my)).resize((w, h), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        cropped.save(buf, format="JPEG", quality=82)
        clones.append({
            "id": src["id"] + "__crop_dup",
            "label": "near_duplicate_img",
            "dup_of": src["id"],
            "source": "crop-92pct",
            "title": src["title"] + " (92% crop)",
            "bytes": buf.getvalue(),
        })
    return clones


def _save_visual_contact_sheet(evals: list[dict[str, Any]], bytes_by_id: dict[str, bytes], out_path: Path) -> None:
    """Render a clean labeled contact sheet of all multimodal image test plates + Decision 2 scores."""
    cols = 4
    rows = math.ceil(len(evals) / cols)
    tw, th = 220, 210
    pad = 12
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * pad, rows * th + (rows + 1) * pad + 36), (244, 241, 234))
    draw = ImageDraw.Draw(sheet)
    draw.text((pad, 10), "Aesthetics Multimodal Validation Sheet - Gemini Decision 2 (p_slop / craft 0-4)", fill=(22, 21, 19))
    for idx, item in enumerate(evals):
        r = idx // cols
        c = idx % cols
        x = pad + c * (tw + pad)
        y = 36 + pad + r * (th + pad)
        raw = bytes_by_id[item["id"]]
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        im.thumbnail((tw - 8, th - 52), Image.Resampling.LANCZOS)
        bg_col = (252, 232, 228) if item["label"] == "slop" else (255, 254, 250)
        border = (196, 58, 42) if item["scores"]["p_visual_slop"] >= 0.5 else (44, 118, 78)
        draw.rectangle((x, y, x + tw, y + th), fill=bg_col, outline=border, width=2)
        ox = x + (tw - im.width) // 2
        oy = y + 4 + ((th - 52) - im.height) // 2
        sheet.paste(im, (ox, oy))
        sc = item["scores"]
        short_tag = "crop_dup" if item["label"] == "near_duplicate_img" else item["label"]
        lbl = item["id"].split("/")[-1].replace("__crop_dup", "")[:21]
        draw.text((x + 6, y + th - 42), f"{lbl} [{short_tag}]", fill=(22, 21, 19))
        draw.text(
            (x + 6, y + th - 24),
            f"p_slop={sc['p_visual_slop']:.2f}  craft={sc['visual_craft_score']:.2f}/4",
            fill=border,
        )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, format="JPEG", quality=88)


# ---------------------------------------------------------------------------
# Main Benchmark Runner
# ---------------------------------------------------------------------------


def run_benchmark(backend: str, workers: int = 8) -> dict[str, Any]:
    t0 = time.time()
    if not CORPUS_PATH.is_file():
        raise FileNotFoundError(f"Corpus not found at {CORPUS_PATH}. Run build_corpus.py first.")
    raw_corpus = json.loads(CORPUS_PATH.read_text(encoding="utf-8"))
    styles: list[dict[str, Any]] = raw_corpus["styles"]

    # =========================================================================
    # SUITE A: 100-Style Calibrated Gating + Embedding Distance Geometry
    # =========================================================================
    print(f"[Suite A] Evaluating {len(styles)} styles via backend={backend} (workers={workers})...", flush=True)
    t_a = time.time()
    evaluated, text_usage = da.batch_evaluate_corpus(styles, backend=backend, max_workers=workers)
    elapsed_a = round(time.time() - t_a, 2)

    by_id = {r["id"]: r for r in evaluated}
    canon = [r for r in evaluated if r["label"] == "canonical"]
    slop = [r for r in evaluated if r["label"] == "slop"]
    near_dups = [r for r in evaluated if r["label"] == "near_duplicate"]
    leaks = [r for r in evaluated if r["label"] == "subject_leakage"]

    # Binary calibration sweeps
    slop_vs_canon = slop + canon
    cal_slop = da.compute_binary_calibration(
        [r["label"] == "slop" for r in slop_vs_canon],
        [r["scores"]["p_slop"] for r in slop_vs_canon],
        higher_is_positive=True,
    )
    cal_quality = da.compute_binary_calibration(
        [r["label"] == "canonical" for r in slop_vs_canon],
        [r["scores"]["quality_score"] for r in slop_vs_canon],
        higher_is_positive=True,
    )
    cal_craft = da.compute_binary_calibration(
        [r["label"] == "canonical" for r in slop_vs_canon],
        [r["scores"]["craft_score"] for r in slop_vs_canon],
        higher_is_positive=True,
    )
    leak_vs_canon = leaks + canon
    cal_leakage = da.compute_binary_calibration(
        [r["label"] == "subject_leakage" for r in leak_vs_canon],
        [r["scores"]["p_subject_leakage"] for r in leak_vs_canon],
        higher_is_positive=True,
    )
    # 10-way family classification accuracy on 60 canonical styles
    fam_correct = sum(1 for r in canon if r["scores"].get("predicted_family") == r["family"])
    fam_acc = round(fam_correct / len(canon), 4)

    # Per-bucket summary distributions
    bucket_stats = {}
    for bname, grp in [("canonical", canon), ("slop", slop), ("near_duplicate", near_dups), ("subject_leakage", leaks)]:
        bucket_stats[bname] = {
            "count": len(grp),
            "p_slop_mean": round(statistics.fmean(r["scores"]["p_slop"] for r in grp), 4),
            "p_mechanism_mean": round(statistics.fmean(r["scores"]["p_mechanism"] for r in grp), 4),
            "p_leakage_mean": round(statistics.fmean(r["scores"]["p_subject_leakage"] for r in grp), 4),
            "craft_score_mean": round(statistics.fmean(r["scores"]["craft_score"] for r in grp), 4),
            "quality_score_mean": round(statistics.fmean(r["scores"]["quality_score"] for r in grp), 4),
        }

    # Embedding Distance Geometry across all C(100, 2) = 4,950 pairs
    dup_pair_records: list[tuple[float, str, str]] = []
    same_fam_records: list[tuple[float, str, str]] = []
    cross_fam_records: list[tuple[float, str, str]] = []
    slop_slop_sims: list[float] = []

    for i in range(len(evaluated)):
        for j in range(i + 1, len(evaluated)):
            a, b = evaluated[i], evaluated[j]
            sim = da.cosine_sim(a["text_vec"], b["text_vec"])
            if a["label"] == "slop" and b["label"] == "slop":
                slop_slop_sims.append(sim)
            if a.get("dup_group") and a.get("dup_group") == b.get("dup_group"):
                dup_pair_records.append((sim, a["id"], b["id"]))
            elif a["label"] == "canonical" and b["label"] == "canonical":
                if a["family"] == b["family"]:
                    same_fam_records.append((sim, a["id"], b["id"]))
                else:
                    cross_fam_records.append((sim, a["id"], b["id"]))

    dup_sims = [x[0] for x in dup_pair_records]
    same_fam_sims = [x[0] for x in same_fam_records]
    cross_fam_sims = [x[0] for x in cross_fam_records]

    # Calibrate near-duplicate threshold vs hardest negatives (same-family distinct siblings!)
    cal_emb_dup_vs_sibling = da.compute_binary_calibration(
        [True] * len(dup_sims) + [False] * len(same_fam_sims),
        dup_sims + same_fam_sims,
        higher_is_positive=True,
    )
    cal_emb_dup_vs_all = da.compute_binary_calibration(
        [True] * len(dup_sims) + [False] * (len(same_fam_sims) + len(cross_fam_sims)),
        dup_sims + same_fam_sims + cross_fam_sims,
        higher_is_positive=True,
    )

    def _dist_summary(vals: list[float]) -> dict[str, float]:
        s = sorted(vals)
        return {
            "pairs": len(s),
            "sim_mean": round(statistics.fmean(s), 4),
            "sim_median": round(statistics.median(s), 4),
            "sim_min": round(s[0], 4),
            "sim_p90": round(s[int(0.9 * (len(s) - 1))], 4),
            "sim_max": round(s[-1], 4),
            "dist_mean": round(1.0 - statistics.fmean(s), 4),
        }

    embedding_geometry = {
        "true_near_duplicates": _dist_summary(dup_sims),
        "same_family_distinct_siblings": _dist_summary(same_fam_sims),
        "cross_family_distinct": _dist_summary(cross_fam_sims),
        "slop_vs_slop_trap": _dist_summary(slop_slop_sims),
        "dup_vs_same_family_calibration": cal_emb_dup_vs_sibling,
        "dup_vs_all_canonical_calibration": cal_emb_dup_vs_all,
        "vendi_score_60_canonical": da.compute_vendi_score([r["text_vec"] for r in canon]),
        "vendi_score_20_slop": da.compute_vendi_score([r["text_vec"] for r in slop]),
    }

    # =========================================================================
    # SUITE B: Gray-Zone Pairwise Redundancy Arbiter (Gemini Decision 2)
    # =========================================================================
    # Take all true duplicate pairs + top 18 closest same-family distinct siblings (hardest gray zone!)
    same_fam_hardest = sorted(same_fam_records, key=lambda x: -x[0])[:18]
    gray_pairs = [(True, sim, a, b) for sim, a, b in dup_pair_records] + [
        (False, sim, a, b) for sim, a, b in same_fam_hardest
    ]
    print(f"[Suite B] Running Gemini Decision 2 pairwise arbiter on {len(gray_pairs)} hardest pairs...", flush=True)
    t_b = time.time()
    pair_evals: list[dict[str, Any]] = []
    pair_tokens = 0

    def _eval_pair(item: tuple[bool, float, str, str]) -> dict[str, Any]:
        is_dup, emb_sim, id_a, id_b = item
        res = da.evaluate_pair_redundancy(by_id[id_a], by_id[id_b], backend=backend)
        return {
            "is_true_duplicate": is_dup,
            "id_a": id_a,
            "id_b": id_b,
            "embedding_cosine": round(emb_sim, 4),
            "decision2_p_dup": res["p_duplicate"],
            "decision2_distinctness": res["distinctness_score"],
            "tokens": int((res.get("usage") or {}).get("total_input_tokens", 0)),
        }

    if backend == "local":
        pair_evals = [_eval_pair(p) for p in gray_pairs]
    else:
        with ThreadPoolExecutor(max_workers=workers) as ex:
            pair_evals = list(ex.map(_eval_pair, gray_pairs))
    pair_tokens = sum(p["tokens"] for p in pair_evals)
    elapsed_b = round(time.time() - t_b, 2)

    cal_gray_emb = da.compute_binary_calibration(
        [p["is_true_duplicate"] for p in pair_evals],
        [p["embedding_cosine"] for p in pair_evals],
        higher_is_positive=True,
    )
    cal_gray_dec2 = da.compute_binary_calibration(
        [p["is_true_duplicate"] for p in pair_evals],
        [p["decision2_p_dup"] for p in pair_evals],
        higher_is_positive=True,
    )
    # Hybrid score: combine normalized embedding sim + Decision 2 pairwise probability
    cal_gray_hybrid = da.compute_binary_calibration(
        [p["is_true_duplicate"] for p in pair_evals],
        [0.35 * p["embedding_cosine"] + 0.65 * p["decision2_p_dup"] for p in pair_evals],
        higher_is_positive=True,
    )

    # =========================================================================
    # SUITE C: 4-Strategy Portfolio Diversity Selection (K=10 across 5 seeds)
    # =========================================================================
    # Use empirically calibrated thresholds from Suite A!
    calibrated_slop_thr = min(0.45, max(0.20, float(cal_slop.get("youden_threshold") or 0.35)))
    calibrated_leak_thr = min(0.55, max(0.25, float(cal_leakage.get("youden_threshold") or 0.45)))
    calibrated_dup_cos = float(cal_emb_dup_vs_sibling.get("youden_threshold") or 0.82)
    gray_low = max(0.60, calibrated_dup_cos - 0.08)

    # Build cached pair arbiter from Suite B + live fallback if needed
    pair_lookup = {
        tuple(sorted((p["id_a"], p["id_b"]))): p["decision2_p_dup"]
        for p in pair_evals
    }

    def _arbiter(cand: dict[str, Any], closest: dict[str, Any]) -> float:
        key = tuple(sorted((cand["id"], closest["id"])))
        if key in pair_lookup:
            return pair_lookup[key]
        res = da.evaluate_pair_redundancy(cand, closest, backend=backend)
        pair_lookup[key] = res["p_duplicate"]
        return res["p_duplicate"]

    print("[Suite C] Comparing 4 selection strategies (K=10 x 5 seeds)...", flush=True)
    seeds = [7, 19, 42, 73, 101]
    strategy_comparison: dict[str, Any] = {}
    for strat in ("random", "top_k_quality", "pure_mmr", "anti_slop_mmr"):
        runs = []
        for sd in seeds:
            chosen = da.select_styles(
                evaluated,
                k=10,
                strategy=strat,
                mmr_lambda=0.35,
                dup_cos_ceiling=calibrated_dup_cos,
                max_slop_prob=calibrated_slop_thr,
                max_leakage_prob=calibrated_leak_thr,
                min_craft_score=2.0,
                min_quality_score=0.45,
                wildcard_slot=True,
                seed=sd,
                gray_zone_low=gray_low if strat == "anti_slop_mmr" else None,
                pair_arbiter=_arbiter if strat == "anti_slop_mmr" else None,
            )
            runs.append(da.evaluate_portfolio(chosen, dup_cos_ceiling=calibrated_dup_cos))

        def _avg(field: str) -> float:
            return round(statistics.fmean(r[field] for r in runs), 4)

        strategy_comparison[strat] = {
            "k": 10,
            "seeds": len(seeds),
            "slop_leakage_rate": _avg("slop_leakage_rate"),
            "slop_count_avg": _avg("slop_count"),
            "subject_leakage_avg": _avg("subject_leakage_count"),
            "dup_cluster_collisions_avg": _avg("dup_cluster_collisions"),
            "embedding_dup_pairs_avg": _avg("embedding_dup_pairs"),
            "mean_pairwise_dist": _avg("mean_pairwise_dist"),
            "min_pairwise_dist": _avg("min_pairwise_dist"),
            "vendi_score": _avg("vendi_score"),
            "vendi_efficiency": _avg("vendi_efficiency"),
            "unique_valid_families": _avg("unique_valid_families"),
            "family_entropy_bits": _avg("family_entropy_bits"),
            "mean_quality_score": _avg("mean_quality_score"),
            "sample_selected_ids": runs[0]["selected_ids"],
        }

    # =========================================================================
    # SUITE D: Multimodal Pixel-Level Validation (Real CC0 Plates + Slop Plates)
    # =========================================================================
    print("[Suite D] Running multimodal image validation (12 real high-craft plates + 4 synthetic slop + 2 crop clones)...", flush=True)
    t_d = time.time()
    craft_plates = _harvest_craft_plates(backend)
    crop_clones = _add_visual_near_duplicates(craft_plates)
    slop_plates = _make_slop_images()
    all_img_items = craft_plates + crop_clones + slop_plates
    bytes_by_id = {it["id"]: it["bytes"] for it in all_img_items}

    def _eval_img(it: dict[str, Any]) -> dict[str, Any]:
        ev = da.evaluate_style_image(it["id"], it["bytes"], backend=backend, resolution="medium")
        return {
            "id": it["id"],
            "label": it["label"],
            "source": it["source"],
            "title": it["title"],
            "dup_of": it.get("dup_of"),
            "scores": ev["scores"],
            "image_vec": ev["image_vec"],
            "tokens": int((ev.get("usage") or {}).get("total_input_tokens", 0)),
        }

    if backend == "local":
        img_evals = [_eval_img(it) for it in all_img_items]
    else:
        with ThreadPoolExecutor(max_workers=min(6, workers)) as ex:
            img_evals = list(ex.map(_eval_img, all_img_items))
    elapsed_d = round(time.time() - t_d, 2)
    img_tokens = sum(x["tokens"] for x in img_evals)

    img_by_id = {x["id"]: x for x in img_evals}
    craft_evals = [x for x in img_evals if x["label"] == "craft"]
    slop_evals = [x for x in img_evals if x["label"] == "slop"]
    clone_evals = [x for x in img_evals if x["label"] == "near_duplicate_img"]

    cal_visual_slop = da.compute_binary_calibration(
        [x["label"] == "slop" for x in craft_evals + slop_evals],
        [x["scores"]["p_visual_slop"] for x in craft_evals + slop_evals],
        higher_is_positive=True,
    )
    cal_visual_craft = da.compute_binary_calibration(
        [x["label"] == "craft" for x in craft_evals + slop_evals],
        [x["scores"]["visual_craft_score"] for x in craft_evals + slop_evals],
        higher_is_positive=True,
    )

    crop_dup_sims = [
        da.cosine_sim(c["image_vec"], img_by_id[c["dup_of"]]["image_vec"])
        for c in clone_evals
        if c.get("dup_of") in img_by_id
    ]
    distinct_img_sims = [
        da.cosine_sim(craft_evals[i]["image_vec"], craft_evals[j]["image_vec"])
        for i in range(len(craft_evals))
        for j in range(i + 1, len(craft_evals))
    ]

    sheet_path = BENCH_DIR / f"multimodal_contact_sheet_{backend}.jpg"
    _save_visual_contact_sheet(img_evals, bytes_by_id, sheet_path)

    total_decision_in = text_usage["decision_input_tokens"] + pair_tokens + img_tokens
    est_decision_cost_usd = round((total_decision_in / 1_000_000.0) * 0.10, 6)

    report = {
        "ok": True,
        "backend": backend,
        "models": {
            "embedding": da.DEFAULT_EMBED_MODEL if backend == "gemini" else "local-hash",
            "decision": da.DEFAULT_DECISION_MODEL if backend == "gemini" else "local-heuristic",
        },
        "elapsed_sec": {
            "suite_a_100_styles": elapsed_a,
            "suite_b_gray_pairs": elapsed_b,
            "suite_d_multimodal": elapsed_d,
            "total": round(time.time() - t0, 2),
        },
        "usage_and_cost": {
            "suite_a_decision_input_tokens": text_usage["decision_input_tokens"],
            "suite_b_pair_decision_input_tokens": pair_tokens,
            "suite_d_image_decision_input_tokens": img_tokens,
            "total_decision_input_tokens": total_decision_in,
            "total_decision_output_tokens": 0,
            "estimated_decision2_cost_usd": est_decision_cost_usd,
        },
        "suite_a_text_calibration": {
            "corpus_size": len(evaluated),
            "bucket_means": bucket_stats,
            "slop_detection": cal_slop,
            "quality_score_vs_slop": cal_quality,
            "craft_rubric_vs_slop": cal_craft,
            "subject_leakage_detection": cal_leakage,
            "canonical_10way_family_accuracy": fam_acc,
            "canonical_10way_family_correct": f"{fam_correct}/{len(canon)}",
            "embedding_geometry": embedding_geometry,
        },
        "suite_b_gray_zone_arbiter": {
            "pair_count": len(pair_evals),
            "true_duplicates": sum(1 for p in pair_evals if p["is_true_duplicate"]),
            "hard_same_family_negatives": sum(1 for p in pair_evals if not p["is_true_duplicate"]),
            "embedding_only": cal_gray_emb,
            "decision2_only": cal_gray_dec2,
            "hybrid_emb_plus_dec2": cal_gray_hybrid,
            "hardest_examples": sorted(pair_evals, key=lambda x: -x["embedding_cosine"])[:10],
        },
        "suite_c_portfolio_selection": {
            "calibrated_thresholds_used": {
                "max_slop_prob": round(calibrated_slop_thr, 4),
                "max_leakage_prob": round(calibrated_leak_thr, 4),
                "dup_cos_ceiling": round(calibrated_dup_cos, 4),
                "gray_zone_low": round(gray_low, 4),
            },
            "strategies": strategy_comparison,
        },
        "suite_d_multimodal_images": {
            "image_count": len(img_evals),
            "craft_plates": len(craft_evals),
            "slop_plates": len(slop_evals),
            "crop_duplicate_plates": len(clone_evals),
            "contact_sheet": str(sheet_path.relative_to(ROOT)),
            "visual_slop_calibration": cal_visual_slop,
            "visual_craft_calibration": cal_visual_craft,
            "visual_crop_dup_cosine_mean": round(statistics.fmean(crop_dup_sims), 4) if crop_dup_sims else None,
            "visual_distinct_craft_cosine_mean": round(statistics.fmean(distinct_img_sims), 4) if distinct_img_sims else None,
            "visual_distinct_craft_cosine_max": round(max(distinct_img_sims), 4) if distinct_img_sims else None,
            "visual_vendi_score_craft": da.compute_vendi_score([x["image_vec"] for x in craft_evals]),
            "per_image": [
                {"id": x["id"], "label": x["label"], "title": x["title"], "scores": x["scores"]}
                for x in img_evals
            ],
        },
    }

    # Save evaluated 100-style store & full report
    store_out = BENCH_DIR / f"evaluated_100_{backend}.jsonl"
    da.save_to_lancedb_or_jsonl(evaluated, store_out)
    rep_path = BENCH_DIR / f"results_{backend}.json"
    rep_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Saved report -> {rep_path} (total {report['elapsed_sec']['total']}s, Decision-2 cost=${est_decision_cost_usd:.5f})")
    return report


def main() -> None:
    ap = argparse.ArgumentParser(description="Run 100-style + multimodal Anti-Slop Diversity Benchmark.")
    ap.add_argument("--backend", choices=("local", "gemini"), default="local")
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()
    rep = run_benchmark(backend=args.backend, workers=args.workers)
    # Emit concise summary to stdout
    print(json.dumps({
        "ok": True,
        "backend": rep["backend"],
        "elapsed": rep["elapsed_sec"],
        "cost": rep["usage_and_cost"],
        "suite_a_auroc": {
            "slop": rep["suite_a_text_calibration"]["slop_detection"]["auroc"],
            "leakage": rep["suite_a_text_calibration"]["subject_leakage_detection"]["auroc"],
            "family_10way_acc": rep["suite_a_text_calibration"]["canonical_10way_family_accuracy"],
            "emb_dup_vs_sibling_auroc": rep["suite_a_text_calibration"]["embedding_geometry"]["dup_vs_same_family_calibration"]["auroc"],
        },
        "suite_b_gray_zone_auroc": {
            "embedding_only": rep["suite_b_gray_zone_arbiter"]["embedding_only"]["auroc"],
            "decision2_only": rep["suite_b_gray_zone_arbiter"]["decision2_only"]["auroc"],
            "hybrid": rep["suite_b_gray_zone_arbiter"]["hybrid_emb_plus_dec2"]["auroc"],
        },
        "suite_c_strategies": {
            k: {m: v[m] for m in ("slop_leakage_rate", "subject_leakage_avg", "dup_cluster_collisions_avg", "vendi_score", "unique_valid_families", "mean_quality_score")}
            for k, v in rep["suite_c_portfolio_selection"]["strategies"].items()
        },
        "suite_d_multimodal": {
            "visual_slop_auroc": rep["suite_d_multimodal_images"]["visual_slop_calibration"]["auroc"],
            "crop_dup_sim": rep["suite_d_multimodal_images"]["visual_crop_dup_cosine_mean"],
            "distinct_craft_sim_mean": rep["suite_d_multimodal_images"]["visual_distinct_craft_cosine_mean"],
        },
    }, indent=2))


if __name__ == "__main__":
    main()
