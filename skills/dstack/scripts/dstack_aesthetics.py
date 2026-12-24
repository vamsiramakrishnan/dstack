#!/usr/bin/env python3
"""Anti-Slop Aesthetic Diversity Engine powered by Gemini Embedding 2 & Gemini Decision 2.

Provides:
1. Modality-separated embeddings via ``gemini-embedding-2`` (text_vec vs image_vec)
   so text-only blueprints and multimodal image plates never suffer cross-modal bias.
2. Calibrated multi-question anti-slop & craft gating via ``gemini-decision-2``
   (POST /v1beta/decisions, 0 output tokens, calibrated noul / choice / score).
3. Gray-zone pairwise redundancy arbitration (embedding similarity -> Decision 2 tie-breaker).
4. Empirical threshold calibration (ROC-AUC, PR-AUC, optimal F1 / Youden J sweeps)
   and Vendi Score + pairwise distance + family entropy diversity measurement.
5. Four selectable portfolio algorithms (random, top_k_quality, pure_mmr, anti_slop_mmr)
   with hard near-duplicate exclusion and mandatory anti-slop Wildcard dispatch.

Pure Python 3.12 stdlib + Pillow (optional LanceDB storage adapter when installed).
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import math
import os
import random
import re
import statistics
import time
import urllib.error
import urllib.request
from collections import Counter
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from PIL import Image, ImageStat

DEFAULT_EMBED_MODEL = "gemini-embedding-2"
DEFAULT_DECISION_MODEL = "gemini-decision-2"
DEFAULT_EMBED_DIM = 768
_API_BASE = "https://generativelanguage.googleapis.com/v1beta"
_USER_AGENT = "dstack-aesthetics/1.0"

AESTHETIC_FAMILIES: dict[str, str] = {
    "spatial_optical_type": "Anamorphic perspective, shadow-cast lettering, reeded refraction, lenticular, caustic, or architectural structural typography.",
    "printmaking_archival": "Woodblock, risograph overprint, mezzotint, cyanotype, silkscreen poster, or letterpress print craft.",
    "photographic_darkroom": "Optical film photography, darkroom C-print, wet-plate collodion, infrared film, pinhole, or double exposure.",
    "architectural_technical": "Orthographic cutaways, ammonia blueprints, exploded isometric hardware, sculptural relief, brutalist elevation, or contour drafting.",
    "editorial_grid": "Swiss modular typography, high-ratio serif scale-shock spreads, redacted investigative dossiers, marginalia, or microfiche grids.",
    "material_craft_3d": "Cut-paper shadow-box dioramas, kintsugi ceramics, sunlit tabletop miniatures, textiles, pressed herbarium, or etched metal.",
    "cinematic_lighting": "Named physical cinematography rigs: motivated window chiaroscuro, rain-glass refraction, planimetric elevation, or 65mm macro.",
    "scientific_cartographic": "Schlieren airflow, ordered Bayer dither, thermal radiometry, geological stratigraphy, oscilloscope traces, or electron microscopy.",
    "packaging_industrial": "Industrial instrument design, apothecary label grids, corrugated stencil shipping, enamel wayfinding, knolling flat-lays, or slipcases.",
    "motion_illustration": "Hand-cut construction-paper motion, stepped gouache field journals, indexed pixel cinema, topological chalk proofs, or slit-scan strips.",
    "generic_slop": "Generic AI buzzword piles, dark-mode SaaS glassmorphism clichés, plastic CGI gloss, or vague aesthetic labels without physical craft.",
}

STYLE_TEXT_QUESTIONS: dict[str, dict[str, Any]] = {
    "is_generic_slop": {
        "type": "noul",
        "instructions": (
            "Is this style description generic AI slop — relying on vague quality buzzwords "
            "('8k masterpiece', 'cinematic lighting', 'ultra-detailed', 'trending on artstation'), "
            "cliched genres ('neon cyberpunk', 'glossy purple AI waves', 'dark SaaS glassmorphism cards'), "
            "or hollow mood adjectives with no real physical craft mechanism?"
        ),
        "criteria": {
            "true_description": (
                "Generic AI buzzwords, stock visual clichés, dark SaaS dashboard tropes, or vague aesthetic labels "
                "lacking concrete physical substrate, optics, print craft, or geometric layout rules."
            ),
            "false_description": (
                "Grounded in concrete physical materials, optical physics, printmaking/typographic mechanics, "
                "architectural geometry, or explicit compositional invariants."
            ),
        },
    },
    "has_physical_mechanism": {
        "type": "noul",
        "instructions": (
            "Does this style specify at least one concrete, reproducible physical, optical, material, "
            "printmaking, architectural, or compositional mechanism (e.g., camera/lens/film physics, "
            "overprint registration, shadow-cast geometry, modular grid ratios, tactile substrate physics)?"
        ),
        "criteria": {
            "true_description": "Names explicit physical optics, material grain/substrate, print mechanics, or geometric layout rules.",
            "false_description": "Only gives high-level vibes, genre tags, or generic quality adjectives.",
        },
    },
    "has_subject_leakage": {
        "type": "noul",
        "instructions": (
            "Does this description fail to be a reusable, subject-portable style by hardcoding a specific "
            "literal scene, named person/animal/vehicle/location, or fixed narrative subject rather than "
            "leaving the subject parameterized or abstract?"
        ),
        "criteria": {
            "true_description": (
                "Hardcodes a literal specific object, character, landmark, or narrative scene (e.g., "
                "'a 1967 Ford Mustang at Joe's Diner with a golden retriever') so it cannot be directly reused on unrelated briefs."
            ),
            "false_description": (
                "Subject-independent style grammar, parameterized blueprint with slots, or generalizable craft recipe "
                "applicable to arbitrary subjects."
            ),
        },
    },
    "craft_specificity": {
        "type": "score",
        "instructions": (
            "Score the concrete craft specificity and prompt-engineering rigor of this aesthetic style for "
            "high-craft image generation."
        ),
        "criteria": [
            "0 - Pure AI slop: generic buzzwords, cliches, or ungrounded digital gloss.",
            "1 - Vague label: broad genre or mood name with almost no actionable visual constraints.",
            "2 - Partial craft: mentions a medium or palette but lacks optical, structural, or anti-slop precision.",
            "3 - Strong craft: specifies real physical substrate, lighting/optics, and clear compositional hierarchy.",
            "4 - Studio-grade blueprint: concrete physical mechanism, exact optical/material physics, disciplined palette, and anti-slop invariants.",
        ],
    },
    "aesthetic_family": {
        "type": "choice",
        "instructions": "Assign this style to its single best-fitting aesthetic discipline family.",
        "criteria": AESTHETIC_FAMILIES,
    },
}

STYLE_IMAGE_QUESTIONS: dict[str, dict[str, Any]] = {
    "is_visual_slop": {
        "type": "noul",
        "instructions": (
            "Does this image exhibit low-craft digital slop — such as generic dark-mode SaaS stat cards, "
            "sterile flat untextured neon gradients, cheap clip-art shapes, unreadable muddy compression, "
            "or plastic synthetic graphics devoid of tactile craft?"
        ),
        "criteria": {
            "true_description": (
                "Generic UI/SaaS card boilerplate, flat untextured digital gradient, cheap geometric clip-art, "
                "or degraded low-craft digital graphic."
            ),
            "false_description": (
                "Authentic archival, photographic, printmaking, architectural, or tactile fine-art/graphic craft "
                "with real material texture, optical depth, or intentional graphic hierarchy."
            ),
        },
    },
    "has_tactile_craft": {
        "type": "noul",
        "instructions": (
            "Does the image display authentic physical medium or optical craft — such as paper tooth, "
            "ink/pigment texture, carved linework, film grain, sculptural material relief, or disciplined graphic typography?"
        ),
        "criteria": {
            "true_description": "Clear physical substrate, print/ink craft, optical photography, or architectural materiality.",
            "false_description": "Sterile flat digital primitives, smooth synthetic gradients, or generic UI boxes.",
        },
    },
    "visual_craft_score": {
        "type": "score",
        "instructions": "Rate the visual craft value of this image as a style reference plate for an aesthetics database.",
        "criteria": [
            "0 - Unusable slop: sterile flat UI/clip-art, generic neon gradient, or degraded artifact.",
            "1 - Weak reference: bland or generic visual treatment with minimal distinctive craft.",
            "2 - Usable baseline: clean composition but limited surface/optical distinctiveness.",
            "3 - Strong reference: clear physical medium, disciplined palette, and recognizable visual grammar.",
            "4 - Museum/studio canon: unmistakable material physics, lighting/print craft, and compositional authority.",
        ],
    },
    "visual_medium": {
        "type": "choice",
        "instructions": "Classify the primary visual medium visible in this image.",
        "criteria": {
            "printmaking_archival": "Woodblock, engraving, etching, lithograph, risograph, or archival paper print.",
            "photographic_darkroom": "Analog/documentary photograph, silver-gelatin print, or architectural photography.",
            "graphic_poster": "Typographic poster, silkscreen, Swiss editorial graphic, or bold geometric print.",
            "architectural_object": "Architectural drawing, sculptural relief, ceramic/metal craft, or structural elevation.",
            "painting_illustration": "Oil, watercolor, gouache, botanical plate, or painterly work.",
            "generic_digital_slop": "Flat dark SaaS dashboard UI, generic neon gradient, or sterile vector clip-art.",
        },
    },
}

PAIR_REDUNDANCY_QUESTIONS: dict[str, dict[str, Any]] = {
    "are_functionally_duplicate": {
        "type": "noul",
        "instructions": (
            "Compare Style A and Style B. Are they functionally near-duplicates or paraphrases of the "
            "exact same core visual aesthetic and mechanism (meaning keeping both in a style database adds "
            "redundancy rather than genuine creative breadth)?"
        ),
        "criteria": {
            "true_description": (
                "Same core visual mechanism, medium, and compositional grammar merely rephrased or tweaked in minor parameters."
            ),
            "false_description": (
                "Distinct visual mechanisms, substrates, lighting physics, or graphic systems that produce "
                "meaningfully different artwork for the same brief."
            ),
        },
    },
    "distinctness_score": {
        "type": "score",
        "instructions": (
            "If the same brief were rendered once in Style A and once in Style B, how visually and structurally "
            "distinct would the two outputs look?"
        ),
        "criteria": [
            "0 - Virtually identical: same blueprint/style reworded.",
            "1 - Minor tweak: same mechanism with trivial color or wording shift.",
            "2 - Related siblings: same broad discipline but noticeably different execution.",
            "3 - Clearly distinct: different optical/material grammar and layout hierarchy.",
            "4 - Orthogonal worlds: radically different medium, physics, polarity, and visual language.",
        ],
    },
}


# ---------------------------------------------------------------------------
# Pure-Python HTTP + Retry helpers (zero third-party HTTP deps)
# ---------------------------------------------------------------------------


def _require_api_key(api_key: str | None = None) -> str:
    key = (api_key or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").strip()
    if not key:
        raise ValueError("Live Gemini calls require GEMINI_API_KEY (or pass --backend local).")
    return key


def _post_json(
    url: str,
    payload: dict[str, Any],
    *,
    api_key: str,
    timeout: int = 60,
    max_retries: int = 6,
) -> dict[str, Any]:
    import random

    body = json.dumps(payload).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": api_key,
        "User-Agent": _USER_AGENT,
    }
    last_err: Exception | None = None
    for attempt in range(max_retries):
        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore")[:300]
            last_err = RuntimeError(f"HTTP {exc.code} from {url}: {detail}")
            if exc.code in (429, 500, 502, 503, 504) and attempt + 1 < max_retries:
                ra = exc.headers.get("Retry-After") if exc.headers else None
                if ra and str(ra).strip().isdigit():
                    delay = min(30.0, float(ra))
                elif exc.code == 429:
                    delay = min(28.0, (2.5 * (2**attempt)) + random.uniform(0.3, 1.5))
                else:
                    delay = min(16.0, (1.0 * (2**attempt)) + random.uniform(0.1, 0.7))
                time.sleep(delay)
                continue
            raise last_err from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            last_err = RuntimeError(f"Network error calling {url}: {exc}")
            if attempt + 1 < max_retries:
                time.sleep(min(12.0, 1.2 * (2**attempt)))
                continue
            raise last_err from exc
    raise last_err or RuntimeError(f"Request failed for {url}")


# ---------------------------------------------------------------------------
# Vector Math, Spectral Vendi Score & Binary Calibration (Pure Python)
# ---------------------------------------------------------------------------


def l2_normalize(vec: Sequence[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in vec))
    if norm <= 1e-12:
        return [0.0 for _ in vec]
    inv = 1.0 / norm
    return [float(x) * inv for x in vec]


def cosine_sim(a: Sequence[float], b: Sequence[float]) -> float:
    if len(a) != len(b) or not a:
        raise ValueError(f"Vector dimension mismatch: {len(a)} vs {len(b)}")
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na <= 1e-12 or nb <= 1e-12:
        return 0.0
    return max(-1.0, min(1.0, dot / (na * nb)))


def cosine_dist(a: Sequence[float], b: Sequence[float]) -> float:
    return 1.0 - cosine_sim(a, b)


def _symmetric_eigenvalues_jacobi(matrix: list[list[float]], *, max_sweeps: int = 80, tol: float = 1e-12) -> list[float]:
    """Compute exact eigenvalues of a real symmetric matrix via cyclic Jacobi rotations."""
    n = len(matrix)
    if n == 0:
        return []
    if n == 1:
        return [float(matrix[0][0])]
    a = [list(map(float, row)) for row in matrix]
    for _ in range(max_sweeps):
        max_off = 0.0
        for p in range(n - 1):
            for q in range(p + 1, n):
                val = abs(a[p][q])
                if val > max_off:
                    max_off = val
                if val <= tol:
                    continue
                app = a[p][p]
                aqq = a[q][q]
                apq = a[p][q]
                tau = (aqq - app) / (2.0 * apq)
                t = (1.0 / (abs(tau) + math.hypot(1.0, tau))) * (1.0 if tau >= 0.0 else -1.0)
                c = 1.0 / math.hypot(1.0, t)
                s = t * c
                a[p][p] = app - t * apq
                a[q][q] = aqq + t * apq
                a[p][q] = 0.0
                a[q][p] = 0.0
                for r in range(n):
                    if r == p or r == q:
                        continue
                    arp = a[r][p]
                    arq = a[r][q]
                    a[r][p] = a[p][r] = c * arp - s * arq
                    a[r][q] = a[q][r] = s * arp + c * arq
        if max_off <= tol:
            break
    return sorted((a[i][i] for i in range(n)), reverse=True)


def compute_vendi_score(vectors: Sequence[Sequence[float]]) -> float:
    """Compute the Vendi Score (Friedman & Dieng 2023) for cosine similarity kernel K = (1/n) V V^T.

    Returns effective number of unique items in [1.0, n]. Higher = more diverse.
    """
    n = len(vectors)
    if n == 0:
        return 0.0
    if n == 1:
        return 1.0
    normed = [l2_normalize(v) for v in vectors]
    inv_n = 1.0 / n
    gram = [[0.0] * n for _ in range(n)]
    for i in range(n):
        gram[i][i] = inv_n
        vi = normed[i]
        for j in range(i + 1, n):
            vj = normed[j]
            sim = sum(x * y for x, y in zip(vi, vj))
            val = sim * inv_n
            gram[i][j] = val
            gram[j][i] = val
    eigs = _symmetric_eigenvalues_jacobi(gram)
    entropy = 0.0
    for lam in eigs:
        if lam > 1e-12:
            entropy -= lam * math.log(lam)
    return round(math.exp(entropy), 4)


def compute_binary_calibration(
    y_true: Sequence[int | bool],
    y_score: Sequence[float],
    *,
    higher_is_positive: bool = True,
) -> dict[str, Any]:
    """Compute exact ROC-AUC, PR-AUC, F1-optimal threshold, Youden J, and class score stats."""
    if len(y_true) != len(y_score) or not y_true:
        raise ValueError("y_true and y_score must be non-empty and equal length.")
    labels = [1 if bool(y) else 0 for y in y_true]
    scores = [float(s) if higher_is_positive else -float(s) for s in y_score]
    pos_total = sum(labels)
    neg_total = len(labels) - pos_total
    if pos_total == 0 or neg_total == 0:
        return {
            "n": len(labels),
            "positives": pos_total,
            "negatives": neg_total,
            "auroc": None,
            "pr_auc": None,
            "best_f1": None,
            "best_threshold": None,
        }

    # Exact ROC-AUC via Mann-Whitney U with tie handling
    pos_scores = [s for y, s in zip(labels, scores) if y == 1]
    neg_scores = [s for y, s in zip(labels, scores) if y == 0]
    wins = 0.0
    for ps in pos_scores:
        for ns in neg_scores:
            if ps > ns:
                wins += 1.0
            elif ps == ns:
                wins += 0.5
    auroc = wins / (pos_total * neg_total)

    # Sweep unique score thresholds for PR-AUC, F1, Youden J
    paired = sorted(zip(scores, labels), key=lambda x: -x[0])
    tp = 0
    fp = 0
    prev_rec = 0.0
    pr_auc = 0.0
    best_f1 = -1.0
    best_f1_thr = paired[0][0]
    best_f1_stats = (0.0, 0.0, 0.0, 0.0)  # prec, rec, tpr, fpr
    best_j = -2.0
    best_j_thr = paired[0][0]

    i = 0
    n = len(paired)
    while i < n:
        thr = paired[i][0]
        while i < n and paired[i][0] == thr:
            if paired[i][1] == 1:
                tp += 1
            else:
                fp += 1
            i += 1
        rec = tp / pos_total
        prec = tp / (tp + fp)
        fpr = fp / neg_total
        pr_auc += (rec - prev_rec) * prec
        prev_rec = rec
        f1 = (2.0 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
        if f1 > best_f1:
            best_f1 = f1
            best_f1_thr = thr
            best_f1_stats = (prec, rec, rec, fpr)
        j_stat = rec - fpr
        if j_stat > best_j:
            best_j = j_stat
            best_j_thr = thr

    raw_pos = [float(s) for y, s in zip(labels, y_score) if y == 1]
    raw_neg = [float(s) for y, s in zip(labels, y_score) if y == 0]
    out_thr = best_f1_thr if higher_is_positive else -best_f1_thr
    out_j_thr = best_j_thr if higher_is_positive else -best_j_thr

    return {
        "n": len(labels),
        "positives": pos_total,
        "negatives": neg_total,
        "auroc": round(auroc, 4),
        "pr_auc": round(pr_auc, 4),
        "best_f1": round(best_f1, 4),
        "best_threshold": round(out_thr, 4),
        "precision_at_best_f1": round(best_f1_stats[0], 4),
        "recall_at_best_f1": round(best_f1_stats[1], 4),
        "fpr_at_best_f1": round(best_f1_stats[3], 4),
        "youden_j": round(best_j, 4),
        "youden_threshold": round(out_j_thr, 4),
        "pos_mean": round(statistics.fmean(raw_pos), 4),
        "pos_median": round(statistics.median(raw_pos), 4),
        "neg_mean": round(statistics.fmean(raw_neg), 4),
        "neg_median": round(statistics.median(raw_neg), 4),
        "separation_gap": round(abs(statistics.fmean(raw_pos) - statistics.fmean(raw_neg)), 4),
    }


# ---------------------------------------------------------------------------
# Offline Local Fallbacks (deterministic, zero network)
# ---------------------------------------------------------------------------

_SLOP_CUES = (
    "8k",
    "masterpiece",
    "ultra-detailed",
    "ultra detailed",
    "trending on artstation",
    "dramatic lighting",
    "cinematic lighting",
    "neon cyberpunk",
    "glassmorphism",
    "saas",
    "kpi card",
    "volumetric god-rays",
    "hyper-realistic",
    "photorealistic masterpiece",
    "vaporwave",
    "corporate memphis",
    "clip-art",
    "liquid chrome",
    "nostalgia filter",
    "breathtaking",
)

_MECH_CUES = (
    "mm",
    "f/",
    "anamorphic",
    "risograph",
    "woodblock",
    "cyanotype",
    "orthographic",
    "isometric",
    "letterpress",
    "collodion",
    "mezzotint",
    "schlieren",
    "bayer",
    "dither",
    "silksreen",
    "silkscreen",
    "kintsugi",
    "knolling",
    "reeded",
    "lenticular",
    "caustic",
    "deboss",
    "pinhole",
    "microfiche",
    "slit-scan",
    "substrate",
    "halation",
    "grain",
    "monolith",
    "grid",
    "shadow",
    "elevation",
)


LOCAL_EMBED_DIM = 128


def _local_embed_text(text: str, dim: int = LOCAL_EMBED_DIM) -> list[float]:
    """Deterministic char-3gram + word-token signed hashing embedding for offline tests."""
    vec = [0.0] * dim
    norm = " ".join(text.lower().split())
    tokens = norm.split()
    features: list[tuple[str, float]] = []
    for tok in tokens:
        features.append((f"w:{tok}", 1.5))
    for i in range(max(0, len(norm) - 2)):
        features.append((f"c:{norm[i:i+3]}", 0.5))
    for feat, w in features:
        h = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(h[:4], "little") % dim
        sign = 1.0 if (h[4] & 1) else -1.0
        vec[idx] += sign * w
    return l2_normalize(vec)


def _local_embed_image(img_bytes: bytes, dim: int = LOCAL_EMBED_DIM) -> list[float]:
    """Deterministic spatial-color-edge histogram embedding for offline image tests."""
    im = Image.open(io.BytesIO(img_bytes)).convert("RGB").resize((32, 32), Image.Resampling.BILINEAR)
    px = list(im.get_flattened_data()) if hasattr(im, "get_flattened_data") else list(im.getdata())
    vec = [0.0] * dim
    for idx, (r, g, b) in enumerate(px):
        cell = (idx // 32 // 8) * 4 + ((idx % 32) // 8)  # 4x4 grid = 16 cells
        base = (cell * 6) % (dim - 6)
        vec[base] += r / 255.0
        vec[base + 1] += g / 255.0
        vec[base + 2] += b / 255.0
        luma = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
        sat = (max(r, g, b) - min(r, g, b)) / 255.0
        vec[base + 3] += luma
        vec[base + 4] += sat
        vec[base + 5] += luma * luma
    return l2_normalize(vec)


def _local_decide_text(text: str) -> dict[str, Any]:
    low = text.lower()
    slop_hits = sum(1 for c in _SLOP_CUES if c in low)
    mech_hits = sum(1 for c in _MECH_CUES if c in low)
    p_slop = min(0.98, max(0.02, 0.12 + 0.32 * slop_hits - 0.10 * mech_hits))
    p_mech = min(0.98, max(0.03, 0.15 + 0.25 * mech_hits - 0.15 * slop_hits))
    has_proper_scene = any(w in low for w in ("mustang", "diner", "golden retriever", "eiffel", "coffee shop", "named "))
    p_leak = 0.85 if has_proper_scene else 0.08
    craft = max(0.2, min(3.9, 1.2 + 0.65 * mech_hits - 0.85 * slop_hits))
    return {
        "answers": {
            "is_generic_slop": {"type": "noul", "noul": p_slop, "confidence": max(p_slop, 1.0 - p_slop)},
            "has_physical_mechanism": {"type": "noul", "noul": p_mech, "confidence": max(p_mech, 1.0 - p_mech)},
            "has_subject_leakage": {"type": "noul", "noul": p_leak, "confidence": max(p_leak, 1.0 - p_leak)},
            "craft_specificity": {"type": "score", "score": craft, "confidence": 0.75, "probabilities": {}},
            "aesthetic_family": {
                "type": "choice",
                "choice": "generic_slop" if p_slop >= 0.5 else None,  # it cannot tell, so the declared family stands
                "confidence": 0.70,
                "probabilities": {},
            },
        },
        "usage": {"total_input_tokens": len(text) // 4, "total_output_tokens": 0},
    }


def _local_decide_image(img_bytes: bytes) -> dict[str, Any]:
    im = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    small = im.resize((64, 64), Image.Resampling.BILINEAR)
    gray = small.convert("L")
    std_luma = ImageStat.Stat(gray).stddev[0] / 255.0
    # Synthetic flat UI/gradient heuristics for offline tests
    pxs = small.get_flattened_data() if hasattr(small, "get_flattened_data") else small.getdata()
    colors = len(set(pxs))
    looks_flat = colors < 80 or std_luma < 0.09
    p_slop = 0.85 if looks_flat else 0.12
    p_craft = 0.15 if looks_flat else 0.86
    score = 0.7 if looks_flat else 3.2
    return {
        "answers": {
            "is_visual_slop": {"type": "noul", "noul": p_slop, "confidence": max(p_slop, 1.0 - p_slop)},
            "has_tactile_craft": {"type": "noul", "noul": p_craft, "confidence": max(p_craft, 1.0 - p_craft)},
            "visual_craft_score": {"type": "score", "score": score, "confidence": 0.72, "probabilities": {}},
            "visual_medium": {
                "type": "choice",
                "choice": "generic_digital_slop" if looks_flat else "printmaking_archival",
                "confidence": 0.70,
                "probabilities": {},
            },
        },
        "usage": {"total_input_tokens": 258, "total_output_tokens": 0},
    }


# ---------------------------------------------------------------------------
# Live Gemini Embedding 2 & Gemini Decision 2 Clients
# ---------------------------------------------------------------------------


def embed_style_text(
    text: str,
    *,
    backend: str = "local",
    model: str = DEFAULT_EMBED_MODEL,
    dim: int = DEFAULT_EMBED_DIM,
    task_type: str | None = "SEMANTIC_SIMILARITY",
    api_key: str | None = None,
) -> list[float]:
    """Embed a style blueprint/SREF text into a dedicated text vector space."""
    if backend == "local":
        return _local_embed_text(text, dim=min(dim, LOCAL_EMBED_DIM))
    if backend == "siglip":
        import dstack_siglip2 as siglip2

        return siglip2.get_siglip2().embed_text(text)
    key = _require_api_key(api_key)
    payload: dict[str, Any] = {
        "model": f"models/{model}",
        "content": {"parts": [{"text": text}]},
        "outputDimensionality": dim,
    }
    if task_type:
        payload["taskType"] = task_type
    resp = _post_json(f"{_API_BASE}/models/{model}:embedContent", payload, api_key=key)
    return l2_normalize(resp["embedding"]["values"])


def _prepare_jpeg_b64(img_bytes: bytes, *, max_dim: int = 512, quality: int = 84) -> str:
    im = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    im.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=quality)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def embed_style_image(
    img_bytes: bytes,
    *,
    backend: str = "local",
    model: str = DEFAULT_EMBED_MODEL,
    dim: int = DEFAULT_EMBED_DIM,
    api_key: str | None = None,
) -> list[float]:
    """Embed a visual specimen image into a strictly separate image vector space (avoids modality gap)."""
    if backend == "local":
        return _local_embed_image(img_bytes, dim=min(dim, LOCAL_EMBED_DIM))
    if backend == "siglip":
        import dstack_siglip2 as siglip2

        return siglip2.get_siglip2().embed_image(img_bytes)
    key = _require_api_key(api_key)
    b64 = _prepare_jpeg_b64(img_bytes, max_dim=512, quality=84)
    payload: dict[str, Any] = {
        "model": f"models/{model}",
        "content": {"parts": [{"inline_data": {"mime_type": "image/jpeg", "data": b64}}]},
        "outputDimensionality": dim,
    }
    resp = _post_json(f"{_API_BASE}/models/{model}:embedContent", payload, api_key=key)
    return l2_normalize(resp["embedding"]["values"])


def call_decision_model(
    input_payload: str | list[dict[str, Any]],
    questions: dict[str, dict[str, Any]],
    *,
    model: str = DEFAULT_DECISION_MODEL,
    api_key: str | None = None,
) -> dict[str, Any]:
    """Invoke POST /v1beta/decisions on gemini-decision-2 (0 output tokens, calibrated probabilities)."""
    key = _require_api_key(api_key)
    payload = {
        "model": model,
        "input": input_payload,
        "questions": questions,
    }
    return _post_json(f"{_API_BASE}/decisions", payload, api_key=key, timeout=45)


# ---------------------------------------------------------------------------
# Anti-Slop Quality Scoring & Evaluation Primitives
# ---------------------------------------------------------------------------


def format_style_for_eval(style: dict[str, Any]) -> str:
    """Serialize a style entry cleanly for embedding & Gemini Decision 2 evaluation."""
    if isinstance(style.get("prompt_text"), str) and style["prompt_text"].strip():
        parts = [f"STYLE TITLE: {style.get('title', style.get('id', 'Untitled'))}"]
        if style.get("medium"):
            m = style["medium"]
            parts.append("MEDIUM: " + (", ".join(m) if isinstance(m, list) else str(m)))
        parts.append("DESCRIPTION / BLUEPRINT:\n" + style["prompt_text"].strip())
        if style.get("slots"):
            parts.append("PARAMETER SLOTS: " + json.dumps(style["slots"], ensure_ascii=False))
        return "\n".join(parts)
    return json.dumps(style, ensure_ascii=False)


def compute_text_quality_score(answers: dict[str, Any]) -> dict[str, Any]:
    """Combine calibrated Gemini Decision 2 probabilities into an inspectable quality score in [0, 1]."""
    p_slop = float(answers["is_generic_slop"]["noul"])
    p_mech = float(answers["has_physical_mechanism"]["noul"])
    p_leak = float(answers["has_subject_leakage"]["noul"])
    craft_raw = float(answers["craft_specificity"]["score"])
    craft_conf = float(answers["craft_specificity"]["confidence"])
    craft_norm = max(0.0, min(1.0, craft_raw / 4.0))
    family_ans = answers.get("aesthetic_family") or {}

    quality = (1.0 - p_slop) * (0.45 * craft_norm + 0.35 * p_mech + 0.20 * (1.0 - p_leak))
    return {
        "p_slop": round(p_slop, 4),
        "p_mechanism": round(p_mech, 4),
        "p_subject_leakage": round(p_leak, 4),
        "craft_score": round(craft_raw, 4),
        "craft_confidence": round(craft_conf, 4),
        "predicted_family": family_ans.get("choice"),
        "family_confidence": round(float(family_ans.get("confidence", 0.0)), 4),
        "quality_score": round(max(0.0, min(1.0, quality)), 4),
    }


def compute_image_quality_score(answers: dict[str, Any]) -> dict[str, Any]:
    """Combine calibrated multimodal image Decision 2 scores into a visual quality score in [0, 1]."""
    p_slop = float(answers["is_visual_slop"]["noul"])
    p_craft = float(answers["has_tactile_craft"]["noul"])
    v_score = float(answers["visual_craft_score"]["score"])
    v_conf = float(answers["visual_craft_score"]["confidence"])
    v_norm = max(0.0, min(1.0, v_score / 4.0))
    med_ans = answers.get("visual_medium") or {}

    quality = (1.0 - p_slop) * (0.60 * v_norm + 0.40 * p_craft)
    return {
        "p_visual_slop": round(p_slop, 4),
        "p_tactile_craft": round(p_craft, 4),
        "visual_craft_score": round(v_score, 4),
        "visual_craft_confidence": round(v_conf, 4),
        "predicted_medium": med_ans.get("choice"),
        "medium_confidence": round(float(med_ans.get("confidence", 0.0)), 4),
        "visual_quality_score": round(max(0.0, min(1.0, quality)), 4),
    }


def evaluate_style_text(
    style: dict[str, Any],
    *,
    backend: str = "local",
    decision_model: str = DEFAULT_DECISION_MODEL,
    embed_model: str = DEFAULT_EMBED_MODEL,
    embed_dim: int = DEFAULT_EMBED_DIM,
    api_key: str | None = None,
) -> dict[str, Any]:
    """Score one text style with Gemini Decision 2 (or local heuristics for local/siglip) + embed it."""
    text = format_style_for_eval(style)
    if backend in ("local", "siglip"):
        dec = _local_decide_text(text)
    else:
        dec = call_decision_model(text, STYLE_TEXT_QUESTIONS, model=decision_model, api_key=api_key)
    vec = embed_style_text(text, backend=backend, model=embed_model, dim=embed_dim, api_key=api_key)
    scores = compute_text_quality_score(dec["answers"])
    return {
        "id": style["id"],
        "scores": scores,
        "text_vec": vec,
        "usage": dec.get("usage") or {},
    }


def evaluate_style_image(
    item_id: str,
    img_bytes: bytes,
    *,
    backend: str = "local",
    decision_model: str = DEFAULT_DECISION_MODEL,
    embed_model: str = DEFAULT_EMBED_MODEL,
    embed_dim: int = DEFAULT_EMBED_DIM,
    resolution: str = "medium",
    api_key: str | None = None,
) -> dict[str, Any]:
    """Evaluate a visual style plate directly on pixels using Gemini Decision 2 (or local heuristics) + embed it."""
    if backend in ("local", "siglip"):
        dec = _local_decide_image(img_bytes)
    else:
        b64 = _prepare_jpeg_b64(img_bytes, max_dim=768, quality=85)
        inp = [
            {"type": "text", "text": "Evaluate this image strictly as an aesthetic style reference plate."},
            {"type": "image", "data": b64, "mime_type": "image/jpeg", "resolution": resolution},
        ]
        dec = call_decision_model(inp, STYLE_IMAGE_QUESTIONS, model=decision_model, api_key=api_key)
    vec = embed_style_image(img_bytes, backend=backend, model=embed_model, dim=embed_dim, api_key=api_key)
    scores = compute_image_quality_score(dec["answers"])
    return {
        "id": item_id,
        "scores": scores,
        "image_vec": vec,
        "usage": dec.get("usage") or {},
    }


def evaluate_pair_redundancy(
    style_a: dict[str, Any],
    style_b: dict[str, Any],
    *,
    backend: str = "local",
    decision_model: str = DEFAULT_DECISION_MODEL,
    api_key: str | None = None,
) -> dict[str, Any]:
    """Gray-zone pairwise redundancy check using Gemini Decision 2."""
    ta = format_style_for_eval(style_a)
    tb = format_style_for_eval(style_b)
    if backend == "local":
        sim = cosine_sim(_local_embed_text(ta), _local_embed_text(tb))
        p_dup = max(0.02, min(0.98, (sim - 0.35) / 0.50))
        return {
            "id_a": style_a["id"],
            "id_b": style_b["id"],
            "p_duplicate": round(p_dup, 4),
            "distinctness_score": round(4.0 * (1.0 - p_dup), 4),
            "usage": {"total_input_tokens": (len(ta) + len(tb)) // 4, "total_output_tokens": 0},
        }
    pair_input = f"=== STYLE A ===\n{ta}\n\n=== STYLE B ===\n{tb}"
    dec = call_decision_model(pair_input, PAIR_REDUNDANCY_QUESTIONS, model=decision_model, api_key=api_key)
    ans = dec["answers"]
    return {
        "id_a": style_a["id"],
        "id_b": style_b["id"],
        "p_duplicate": round(float(ans["are_functionally_duplicate"]["noul"]), 4),
        "p_duplicate_confidence": round(float(ans["are_functionally_duplicate"]["confidence"]), 4),
        "distinctness_score": round(float(ans["distinctness_score"]["score"]), 4),
        "distinctness_confidence": round(float(ans["distinctness_score"]["confidence"]), 4),
        "usage": dec.get("usage") or {},
    }


# ---------------------------------------------------------------------------
# Anti-Slop Diversity Selection & Portfolio Audit
# ---------------------------------------------------------------------------


def passes_anti_slop_gate(
    scores: dict[str, Any],
    *,
    max_slop_prob: float = 0.35,
    max_leakage_prob: float = 0.50,
    min_craft_score: float = 2.0,
    min_quality_score: float = 0.45,
) -> bool:
    return (
        float(scores.get("p_slop", 1.0)) <= max_slop_prob
        and float(scores.get("p_subject_leakage", 1.0)) <= max_leakage_prob
        and float(scores.get("craft_score", 0.0)) >= min_craft_score
        and float(scores.get("quality_score", 0.0)) >= min_quality_score
    )


def select_styles(
    items: Sequence[dict[str, Any]],
    *,
    k: int = 10,
    strategy: str = "anti_slop_mmr",
    vec_key: str = "text_vec",
    mmr_lambda: float = 0.35,
    family_novelty_bonus: float = 0.12,
    dup_cos_ceiling: float = 0.82,
    max_slop_prob: float = 0.35,
    max_leakage_prob: float = 0.50,
    min_craft_score: float = 2.0,
    min_quality_score: float = 0.45,
    wildcard_slot: bool = True,
    seed: int = 42,
    gray_zone_low: float | None = None,
    pair_arbiter: Callable[[dict[str, Any], dict[str, Any]], float] | None = None,
    pair_dup_threshold: float = 0.55,
) -> list[dict[str, Any]]:
    """Select K styles using one of four strategies:
    - ``random``: uniform random baseline
    - ``top_k_quality``: pure Gemini Decision 2 quality ranking (prone to mode collapse)
    - ``pure_mmr``: pure Gemini Embedding 2 farthest-point / MMR diversity (prone to diverse slop)
    - ``anti_slop_mmr``: Decision 2 calibrated anti-slop gate + quality/family-weighted MMR +
      near-duplicate exclusion ceiling (+ optional gray-zone Decision 2 arbiter) + mandatory Wildcard slot.
    """
    pool = list(items)
    if not pool or k <= 0:
        return []
    k = min(k, len(pool))

    if strategy == "random":
        rng = random.Random(seed)
        return rng.sample(pool, k)

    if strategy == "top_k_quality":
        ranked = sorted(
            pool,
            key=lambda it: (float(it["scores"]["quality_score"]), float(it["scores"]["craft_score"]), it["id"]),
            reverse=True,
        )
        return ranked[:k]

    if strategy == "pure_mmr":
        # Pure embedding farthest-point diversity starting from deterministic seed item
        rng = random.Random(seed)
        first_idx = rng.randrange(len(pool))
        selected = [pool[first_idx]]
        remaining = [it for idx, it in enumerate(pool) if idx != first_idx]
        while len(selected) < k and remaining:
            best_idx = max(
                range(len(remaining)),
                key=lambda i: min(cosine_dist(remaining[i][vec_key], s[vec_key]) for s in selected),
            )
            selected.append(remaining.pop(best_idx))
        return selected

    if strategy != "anti_slop_mmr":
        raise ValueError(f"Unknown strategy '{strategy}'. Choose from random, top_k_quality, pure_mmr, anti_slop_mmr.")

    # Stage 1: Calibrated Gemini Decision 2 anti-slop & anti-leakage gate
    gated = [
        it
        for it in pool
        if passes_anti_slop_gate(
            it["scores"],
            max_slop_prob=max_slop_prob,
            max_leakage_prob=max_leakage_prob,
            min_craft_score=min_craft_score,
            min_quality_score=min_quality_score,
        )
    ]
    if not gated:
        # Graceful fallback if every candidate failed strict thresholds: pick least-slop top half
        gated = sorted(pool, key=lambda it: float(it["scores"]["quality_score"]), reverse=True)[: max(k, len(pool) // 2)]

    # Seed with highest quality canonical anchor
    gated.sort(key=lambda it: (float(it["scores"]["quality_score"]), float(it["scores"]["craft_score"]), it["id"]), reverse=True)
    selected = [gated[0]]
    remaining = gated[1:]
    pair_cache: dict[tuple[str, str], float] = {}

    def _is_redundant(cand: dict[str, Any]) -> tuple[bool, float]:
        max_sim = -1.0
        closest: dict[str, Any] | None = None
        for s in selected:
            sim = cosine_sim(cand[vec_key], s[vec_key])
            if sim > max_sim:
                max_sim = sim
                closest = s
        if max_sim >= dup_cos_ceiling:
            return True, max_sim
        if (
            pair_arbiter is not None
            and gray_zone_low is not None
            and closest is not None
            and max_sim >= gray_zone_low
        ):
            key = tuple(sorted((cand["id"], closest["id"])))
            if key not in pair_cache:
                pair_cache[key] = float(pair_arbiter(cand, closest))
            if pair_cache[key] >= pair_dup_threshold:
                return True, max_sim
        return False, max_sim

    target_mmr = k - 1 if (wildcard_slot and k >= 3) else k
    while len(selected) < target_mmr and remaining:
        seen_pred_families = {
            s["scores"].get("predicted_family")
            for s in selected
            if s.get("scores") and s["scores"].get("predicted_family")
        }
        best_idx: int | None = None
        best_val = -1e9
        for idx, cand in enumerate(remaining):
            redundant, max_sim = _is_redundant(cand)
            if redundant:
                continue
            min_dist = 1.0 - max_sim
            q = float(cand["scores"]["quality_score"])
            pred_fam = cand["scores"].get("predicted_family")
            fam_bonus = family_novelty_bonus if (pred_fam and pred_fam not in seen_pred_families) else 0.0
            # Joint objective: calibrated Decision 2 quality + Embedding 2 min-distance + predicted family coverage
            obj = mmr_lambda * q + (1.0 - mmr_lambda) * min_dist + fam_bonus
            if obj > best_val:
                best_val = obj
                best_idx = idx
        if best_idx is None:
            break
        selected.append(remaining.pop(best_idx))

    # Stage 3: Mandatory Anti-Slop Wildcard Slot (pure farthest-point among gated high-craft survivors)
    if wildcard_slot and len(selected) < k and remaining:
        seen_pred_families = {
            s["scores"].get("predicted_family")
            for s in selected
            if s.get("scores") and s["scores"].get("predicted_family")
        }
        best_idx = None
        best_score = -1.0
        for idx, cand in enumerate(remaining):
            redundant, max_sim = _is_redundant(cand)
            if redundant:
                continue
            min_dist = 1.0 - max_sim
            pred_fam = cand["scores"].get("predicted_family")
            score = min_dist + (0.08 if (pred_fam and pred_fam not in seen_pred_families) else 0.0)
            if score > best_score:
                best_score = score
                best_idx = idx
        if best_idx is not None:
            wc = dict(remaining.pop(best_idx))
            wc["is_wildcard"] = True
            selected.append(wc)

    return selected


def evaluate_portfolio(
    selected: Sequence[dict[str, Any]],
    *,
    vec_key: str = "text_vec",
    dup_cos_ceiling: float = 0.82,
) -> dict[str, Any]:
    """Measure anti-slop quality and true embedding/taxonomic diversity of a selected style set."""
    n = len(selected)
    if n == 0:
        return {"count": 0}

    slop_cnt = sum(1 for it in selected if it.get("label") == "slop")
    leak_cnt = sum(1 for it in selected if it.get("label") == "subject_leakage")
    near_dup_cnt = sum(1 for it in selected if it.get("label") == "near_duplicate")

    # Duplicate cluster collision: two items sharing the same canonical dup_group
    group_counts = Counter(it.get("dup_group") for it in selected if it.get("dup_group"))
    cluster_collisions = sum(cnt - 1 for cnt in group_counts.values() if cnt > 1)

    dists: list[float] = []
    emb_dup_pairs = 0
    for i in range(n):
        for j in range(i + 1, n):
            sim = cosine_sim(selected[i][vec_key], selected[j][vec_key])
            dists.append(1.0 - sim)
            if sim >= dup_cos_ceiling:
                emb_dup_pairs += 1

    vecs = [it[vec_key] for it in selected]
    vendi = compute_vendi_score(vecs)

    # Family coverage & Shannon entropy (excluding slop/leakage from legitimate family count)
    valid_families = [
        it.get("family")
        for it in selected
        if it.get("label") in ("canonical", "near_duplicate") and it.get("family")
    ]
    fam_counts = Counter(valid_families)
    fam_entropy = 0.0
    if valid_families:
        m = len(valid_families)
        for cnt in fam_counts.values():
            p = cnt / m
            fam_entropy -= p * math.log2(p)

    qualities = [float(it["scores"]["quality_score"]) for it in selected if "scores" in it]
    slop_probs = [float(it["scores"]["p_slop"]) for it in selected if "scores" in it]

    return {
        "count": n,
        "canonical_count": sum(1 for it in selected if it.get("label") == "canonical"),
        "slop_count": slop_cnt,
        "slop_leakage_rate": round(slop_cnt / n, 4),
        "subject_leakage_count": leak_cnt,
        "near_duplicate_items": near_dup_cnt,
        "dup_cluster_collisions": cluster_collisions,
        "embedding_dup_pairs": emb_dup_pairs,
        "mean_pairwise_dist": round(statistics.fmean(dists), 4) if dists else 0.0,
        "min_pairwise_dist": round(min(dists), 4) if dists else 0.0,
        "vendi_score": vendi,
        "vendi_efficiency": round(vendi / n, 4),
        "unique_valid_families": len(fam_counts),
        "family_entropy_bits": round(fam_entropy, 4),
        "mean_quality_score": round(statistics.fmean(qualities), 4) if qualities else 0.0,
        "mean_p_slop": round(statistics.fmean(slop_probs), 4) if slop_probs else 0.0,
        "selected_ids": [it["id"] for it in selected],
    }


def batch_evaluate_corpus(
    styles: Sequence[dict[str, Any]],
    *,
    backend: str = "local",
    decision_model: str = DEFAULT_DECISION_MODEL,
    embed_model: str = DEFAULT_EMBED_MODEL,
    embed_dim: int = DEFAULT_EMBED_DIM,
    max_workers: int = 8,
    api_key: str | None = None,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Evaluate an entire style corpus concurrently, preserving order and summing token usage."""
    results_by_id: dict[str, dict[str, Any]] = {}
    total_tokens = {"decision_input_tokens": 0, "decision_output_tokens": 0}

    def _work(st: dict[str, Any]) -> dict[str, Any]:
        ev = evaluate_style_text(
            st,
            backend=backend,
            decision_model=decision_model,
            embed_model=embed_model,
            embed_dim=embed_dim,
            api_key=api_key,
        )
        merged = dict(st)
        merged["scores"] = ev["scores"]
        merged["text_vec"] = ev["text_vec"]
        merged["decision_usage"] = ev["usage"]
        return merged

    if backend == "local" or max_workers <= 1:
        ordered = [_work(st) for st in styles]
    else:
        with ThreadPoolExecutor(max_workers=max_workers) as ex:
            futs = {ex.submit(_work, st): st["id"] for st in styles}
            for fut in as_completed(futs):
                rec = fut.result()
                results_by_id[rec["id"]] = rec
        ordered = [results_by_id[st["id"]] for st in styles]

    for rec in ordered:
        u = rec.get("decision_usage") or {}
        total_tokens["decision_input_tokens"] += int(u.get("total_input_tokens", 0))
        total_tokens["decision_output_tokens"] += int(u.get("total_output_tokens", 0))
    return ordered, total_tokens


# ---------------------------------------------------------------------------
# Optional LanceDB Adapter (falls back to JSONL/Arrow-ready dict store)
# ---------------------------------------------------------------------------


def save_to_lancedb_or_jsonl(records: Sequence[dict[str, Any]], out_path: str | Path) -> dict[str, Any]:
    """Persist evaluated styles to JSONL when .jsonl is requested, else LanceDB if installed."""
    p = Path(out_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.suffix.lower() != ".jsonl":
        try:
            import lancedb  # type: ignore[import-not-found]

            db = lancedb.connect(str(p))
            rows = []
            for r in records:
                rows.append({
                    "id": r["id"],
                    "title": r.get("title", ""),
                    "family": r.get("family", ""),
                    "label": r.get("label", ""),
                    "prompt_text": r.get("prompt_text", ""),
                    "p_slop": float(r["scores"]["p_slop"]),
                    "craft_score": float(r["scores"]["craft_score"]),
                    "quality_score": float(r["scores"]["quality_score"]),
                    "text_vec": list(r["text_vec"]),
                })
            tbl = db.create_table("styles", data=rows, mode="overwrite")
            return {"backend": "lancedb", "path": str(p), "rows": len(rows), "table": tbl.name}
        except ImportError:
            pass
    jsonl_path = p if p.suffix == ".jsonl" else p.with_suffix(".jsonl")
    with jsonl_path.open("w", encoding="utf-8") as fh:
        for r in records:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    return {"backend": "jsonl", "path": str(jsonl_path), "rows": len(records)}


# ---------------------------------------------------------------------------
# Standalone CLI
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Executable Pure-Code Craft Recipes (Diagnostic Use-When / Fix / Judge Rules)
# ---------------------------------------------------------------------------

CODE_CRAFT_RECIPES: tuple[dict[str, Any], ...] = (
    {
        "id": "wet-pigment-wash",
        "title": "Wet Pigment, Watercolor & Ink Wash",
        "families": ["motion_illustration", "printmaking_archival"],
        "tags": ["watercolor", "wash", "ink", "gouache", "wet-on-wet", "pigment", "brush", "sumi"],
        "code_routes": ["canvas2d+wet-pigment-wash", "p5.brush+webgl2", "numpy+pillow"],
        "atomic_blocks": ["exemplars/blocks/wet-pigment-wash.js", "exemplars/blocks/light-guide-2d.js"],
        "solver_hooks": ["solve --mode scene -> part_id.png + light_guide.png"],
        "failure_modes": [
            {
                "id": "WC1",
                "use_when": "Color masses look like uniform filled polygons or flat noise.",
                "fix": "Layer unequal transparent washes across turning planes and reserve paper whites before placing darks.",
                "judge": "Broad tonal shifts describe form and depth at thumbnail scale before paper grain reads.",
            },
            {
                "id": "WC2",
                "use_when": "Every contour has uniform Gaussian softness or a uniform dark outline.",
                "fix": "Assign distinct wet, firm, and broken dry-brush roles along the same contour; restrict capillary rims to drying pools.",
                "judge": "Inspect one main boundary at 1:1 scale: soft merges and crisp dry contacts alternate purposefully.",
            },
            {
                "id": "WC3",
                "use_when": "Transparent background washes leak through solid foreground figures.",
                "fix": "Establish opaque foreground silhouettes via solve part_id.png before applying transparent pigment inside each region.",
                "judge": "Trace one key overlap junction and confirm background marks stop cleanly at the near edge.",
            },
        ],
    },
    {
        "id": "print-separation-plate",
        "title": "Spot-Ink Print Separations (Risograph, Woodcut, Halftone, Cyanotype)",
        "families": ["printmaking_archival", "editorial_grid"],
        "tags": ["riso", "risograph", "screenprint", "woodcut", "linocut", "halftone", "cyanotype", "lithography", "etching", "mezzotint"],
        "code_routes": ["canvas2d+print-separation-plate", "svg+resvg", "numpy+pillow"],
        "atomic_blocks": ["exemplars/blocks/print-separation-plate.js", "exemplars/blocks/swiss-typographic-tokens.css"],
        "solver_hooks": ["font-audit --text <headline>"],
        "failure_modes": [
            {
                "id": "PR1",
                "use_when": "Colors blend like smooth digital RGB gradients instead of physical ink plates.",
                "fix": "Restrict to 2–4 spot-ink plates composited via multiply over warm rag paper with sub-pixel registration offset.",
                "judge": "Overprint shadows arise visibly where two ink plates intersect rather than from black drop shadows.",
            },
            {
                "id": "PR2",
                "use_when": "Halftone or carved marks have identical density across foreground and distance.",
                "fix": "Modulate dot radius or woodcut gouge spacing across lit, mid, and shadow planes using rotated screen angles.",
                "judge": "Value hierarchy reads cleanly from 3x distance without moire interference.",
            },
        ],
    },
    {
        "id": "scientific-tufte-figure",
        "title": "Scientific Results, Analytical & Financial Figures",
        "families": ["scientific_cartographic", "editorial_grid"],
        "tags": ["scientific", "chart", "figure", "plot", "tufte", "data", "financial", "dashboard", "uncertainty", "isotype", "transit", "map"],
        "code_routes": ["svg+scientific-tufte-figure", "observable-plot", "matplotlib+cairo", "d3+svg"],
        "atomic_blocks": ["exemplars/blocks/scientific-tufte-figure.js", "exemplars/blocks/tufte-data-micro.js"],
        "solver_hooks": ["font-audit", "contrast", "dom-audit --craft"],
        "failure_modes": [
            {
                "id": "SC1",
                "use_when": "Detached legend boxes and heavy grid lines force eye tennis away from the data.",
                "fix": "Label series directly at endpoints with tabular-nums and trim axes strictly to the data range.",
                "judge": "Every core comparison and uncertainty band reads in under 3 seconds at delivery size.",
            },
            {
                "id": "SC2",
                "use_when": "Parallel comparison panels use silently mismatched y-scales or clipped uncertainty intervals.",
                "fix": "Lock shared scales across small multiples and render explicit lo..hi error bands.",
                "judge": "Verify identical baseline ticks and readable numerals at 1:1 crop via review-sheet.",
            },
        ],
    },
    {
        "id": "spatial-3d-guided-2d",
        "title": "3D-Guided Spatial Illustration, Blueprint, Cutaway & Exploded Assembly",
        "families": ["architectural_technical", "material_craft_3d", "cinematic_lighting"],
        "tags": ["blueprint", "cutaway", "exploded", "isometric", "diorama", "architecture", "perspective", "ik", "pose", "shadow", "comic", "ligne-claire"],
        "code_routes": ["dstack-solve+light-guide-2d", "threejs+svg-extrude", "svg+paperjs", "openscad+blender"],
        "atomic_blocks": ["exemplars/blocks/light-guide-2d.js", "exemplars/blocks/svg-extrude-3d.js", "exemplars/blocks/parametric-params-contract.js"],
        "solver_hooks": ["solve --mode scene --out-dir guides/", "solve --mode ik", "solve --mode clearances", "solve --mode stability"],
        "failure_modes": [
            {
                "id": "SP1",
                "use_when": "Figures, limbs, or stacked props float, interpenetrate, or hide key action behind foreground clutter.",
                "fix": "Run dstack_cli.py solve (6-viewpoint scorer + IK + SAT clearance + COM stability) before formal drawing.",
                "judge": "Confirm min_focal_visibility >= 0.75, zero SAT collisions, and clean front/back contour joins.",
            },
            {
                "id": "SP2",
                "use_when": "Cast shadows contradict the key light or bleed across foreground planes.",
                "fix": "Clip solve shadow_mask.png strictly inside each visible part_id.png receiver surface via light-guide-2d.js.",
                "judge": "Trace one cast shadow across a corner or support contact and verify continuous light direction.",
            },
        ],
    },
)


_STOPWORDS = frozenset("a an and as at by for from in into is it of on or that the this to with".split())


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def match_code_craft_recipes(
    query: str | None = None,
    *,
    family: str | None = None,
    limit: int = 3,
) -> list[dict[str, Any]]:
    """Rank executable pure-code craft recipes matching a query or aesthetic family."""
    q_tokens = _words(query or "") - _STOPWORDS
    scored: list[tuple[float, dict[str, Any]]] = []
    for recipe in CODE_CRAFT_RECIPES:
        score = 0.0
        if family and family in recipe["families"]:
            score += 2.5
        words = _words(" ".join([recipe["id"], recipe["title"], *recipe["tags"], *recipe["code_routes"]]))
        for tok in q_tokens:
            if tok in recipe["tags"]:
                score += 2.0
            elif tok in words:
                score += 1.0
        if score > 0 or (not q_tokens and not family):
            scored.append((score, recipe))
    scored.sort(key=lambda pair: (-pair[0], pair[1]["id"]))
    return [r for _, r in scored[: max(1, limit)]]


def _cli(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="dstack_aesthetics.py",
        description="Anti-slop aesthetic gating & embedding-distance diversity selector (Gemini Decision 2 + Embedding 2).",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_eval = sub.add_parser("evaluate", help="Evaluate a JSON style corpus with Decision 2 + Embedding 2.")
    p_eval.add_argument("corpus", help="Path to style corpus JSON (list of style objects).")
    p_eval.add_argument("--out", required=True, help="Output evaluated JSONL/Lance path.")
    p_eval.add_argument("--backend", choices=("local", "gemini"), default="local")
    p_eval.add_argument("--workers", type=int, default=8)

    p_sel = sub.add_parser("select", help="Select K diverse anti-slop styles from an evaluated JSONL or LanceDB store.")
    p_sel.add_argument("store", help="Path to evaluated JSONL file or LanceDB directory.")
    p_sel.add_argument("--k", type=int, default=10)
    p_sel.add_argument("--strategy", choices=("random", "top_k_quality", "pure_mmr", "anti_slop_mmr"), default="anti_slop_mmr")
    p_sel.add_argument("--dup-ceiling", type=float, default=0.82)
    p_sel.add_argument("--mmr-lambda", type=float, default=0.35)

    args = parser.parse_args(argv)
    if args.cmd == "evaluate":
        raw = json.loads(Path(args.corpus).read_text(encoding="utf-8"))
        styles = raw["styles"] if isinstance(raw, dict) and "styles" in raw else raw
        evaluated, usage = batch_evaluate_corpus(styles, backend=args.backend, max_workers=args.workers)
        saved = save_to_lancedb_or_jsonl(evaluated, args.out)
        print(json.dumps({"ok": True, "count": len(evaluated), "usage": usage, "saved": saved}, indent=2))
        return 0

    if args.cmd == "select":
        sp = Path(args.store)
        if sp.is_dir():
            import lancedb  # type: ignore[import-not-found]

            tbl = lancedb.connect(str(sp)).open_table("styles")
            rows = []
            for r in tbl.to_arrow().to_pylist():
                rows.append({
                    **r,
                    "scores": {
                        "p_slop": float(r.get("p_slop", 0.0)),
                        "p_subject_leakage": float(r.get("p_subject_leakage", 0.0)),
                        "craft_score": float(r.get("craft_score", 3.0)),
                        "quality_score": float(r.get("quality_score", 0.8)),
                        "predicted_family": r.get("predicted_family") or r.get("family"),
                    },
                })
        else:
            rows = [json.loads(line) for line in sp.read_text(encoding="utf-8").splitlines() if line.strip()]
        chosen = select_styles(rows, k=args.k, strategy=args.strategy, dup_cos_ceiling=args.dup_ceiling, mmr_lambda=args.mmr_lambda)
        metrics = evaluate_portfolio(chosen, dup_cos_ceiling=args.dup_ceiling)
        print(json.dumps({"ok": True, "strategy": args.strategy, "metrics": metrics}, indent=2))
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(_cli())
