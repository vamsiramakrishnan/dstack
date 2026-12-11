#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["pillow>=10.0.0"]
# ///
"""dstack v5.0.0 CLI toolkit: perceptual critique linting (+ unslop), contrast & pixel
auditing (+ chromatic-poster preset & hue-cluster discipline), perceptual pixel-diff,
blinding leak scanning (blind-lint), single-cell visual-truth cropping (crop-cell),
deterministic aspect & safe-zone overlays (safe-zone), polar-opposite combinatorial
aesthetic generation (collide), deterministic alpha matte extraction (matte),
2.5D relief map extraction (relief), 5-plane hybrid Z-sandwich HTML compositing (sandwich),
Taste Manifold Canon/Slop scoring (taste), calibrated confidence-gated routing (jury),
sealed blind packing (2-6 candidates), interactive comp-sheet arenas, dual-pass A/B grading,
portfolio diversity gating, and premise-breaking visual decision ledgers.

Exit codes:
    0  Pass / operation succeeded
    1  Check failed (lint/blinding/contrast/pixel/diff/safe-zone/diversity/diagnose/taste/jury fail, or A/B REVERT/TUNE)
    2  Usage, I/O, or validation error
"""

from __future__ import annotations

import argparse
import base64
import html
import io
import json
import math
import random
import re
import statistics
import sys
import tempfile
import uuid
from collections import Counter, deque
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageStat

_THIS_DIR = str(Path(__file__).resolve().parent)
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)

import dstack_bridges  # noqa: E402
import dstack_cinema  # noqa: E402
import dstack_darkroom  # noqa: E402
import dstack_genome  # noqa: E402
import dstack_product  # noqa: E402
import dstack_tooling  # noqa: E402

BANNED_ADJECTIVES: tuple[str, ...] = (
    "clean",
    "modern",
    "sleek",
    "minimalist",
    "aesthetic",
    "premium",
    "bold",
    "stunning",
    "classy",
    "polished",
    "cohesive",
    "beautiful",
    "gorgeous",
    "nice",
    "vibrant",
    "crisp",
)

# Adapted from pstack/unslop: AI design-review filler vocabulary, abstract metaphor
# nouns, and structural slop phrases caught when --unslop is enabled on lint-critique.
UNSLOP_VOCAB: tuple[str, ...] = (
    "additionally",
    "bespoke",
    "crucial",
    "curated",
    "delve",
    "effortless",
    "elevate",
    "enhance",
    "foster",
    "holistic",
    "landscape",
    "leverage",
    "pivotal",
    "seamless",
    "showcase",
    "sophisticated",
    "striking",
    "synergy",
    "testament",
    "timeless",
    "underscore",
    "utilize",
)

UNSLOP_METAPHOR_NOUNS: tuple[str, ...] = (
    "flywheel",
    "harness",
    "nexus",
    "north star",
    "paradigm",
    "primitive",
    "ratchet",
    "scaffolding",
    "substrate",
    "surface",
    "vector",
    "wedge",
)

_UNSLOP_VOCAB_RE = re.compile(
    r"\b(" + "|".join(re.escape(w) for w in UNSLOP_VOCAB) + r")\b",
    re.IGNORECASE,
)

_UNSLOP_METAPHOR_RE = re.compile(
    r"\b(" + "|".join(re.escape(w) for w in UNSLOP_METAPHOR_NOUNS) + r")\b",
    re.IGNORECASE,
)

_UNSLOP_PHRASE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("not_just_but", re.compile(r"\bnot\s+just\b[^.\n]{1,80}\bbut\b", re.IGNORECASE)),
    ("serves_as", re.compile(r"\b(?:serves|stands)\s+as\b|\bboasts\b", re.IGNORECASE)),
    ("filler_phrase", re.compile(r"\bin\s+order\s+to\b|\bit\s+is\s+important\s+to\s+note\b", re.IGNORECASE)),
)

# Adapted from pstack/playbooks/eval.md: blinding non-negotiables for candidate & judge packets.
BLIND_CANDIDATE_LEAK_TERMS: tuple[str, ...] = (
    "ablation",
    "arena",
    "benchmark",
    "candidate",
    "compare",
    "control arm",
    "eval",
    "evaluation",
    "experiment",
    "judge",
    "rubric",
    "score",
    "test",
    "treatment arm",
)

BLIND_CHAIN_CUES: tuple[str, ...] = (
    "list which skills",
    "name the rules you followed",
    "principles you applied",
    "principles you followed",
    "rules you applied",
    "what skills did you",
    "which principles did you",
    "which skills did you",
)

BLIND_JUDGE_MODEL_TERMS: tuple[str, ...] = (
    "anthropic",
    "chatgpt",
    "claude",
    "deepseek",
    "fable",
    "gemini",
    "gpt-4",
    "gpt-5",
    "gpt4",
    "gpt5",
    "haiku",
    "llama",
    "mistral",
    "openai",
    "opus",
    "sonnet",
)

BLIND_JUDGE_VARIANT_TERMS: tuple[str, ...] = (
    "arm_a",
    "arm_b",
    "baseline",
    "candidate_a",
    "candidate_b",
    "control",
    "cross-hybrid",
    "generalized",
    "proven",
    "specific",
    "treatment",
    "variant",
    "wildcard",
)

TEXT_SCAN_EXTENSIONS: frozenset[str] = frozenset(
    {".txt", ".md", ".html", ".htm", ".json", ".yaml", ".yml", ".css", ".js", ".py", ".tsv", ".csv"}
)

_DATA_URI_RE = re.compile(r"data:image/[a-zA-Z0-9.+-]+;base64,[A-Za-z0-9+/=]+")

BLIND_SLOTS: tuple[str, ...] = ("X", "Y", "Z", "W", "V", "U")
CANDIDATE_CODES: tuple[str, ...] = ("A", "B", "C", "D", "E", "F")
IMAGE_EXTENSIONS: frozenset[str] = frozenset(
    {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
)

_ADJECTIVE_RE = re.compile(
    r"\b(" + "|".join(re.escape(w) for w in BANNED_ADJECTIVES) + r")\b",
    re.IGNORECASE,
)

# Objective measurements allowed to anchor a critique line:
# hex (#RGB/#RRGGBB/#RRGGBBAA), %, px, deg, ms, s, fps, LUFS, dB/dBFS,
# ratio x:y, cx/cy, box_2d, ΔE/dE (+ optional numeric comparator), M50,
# O1..O6, A10..T99, T0/T1 tier tags, and override:<contract> anchors.
_OBJECTIVE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"#[0-9A-Fa-f]{3}(?:[0-9A-Fa-f]{3}(?:[0-9A-Fa-f]{2})?)?\b"),
    re.compile(r"-?\d+(?:\.\d+)?\s*%"),
    re.compile(r"-?\d+(?:\.\d+)?\s*(?:px|deg|ms|s|fps|LUFS|dBFS|dB)\b", re.IGNORECASE),
    re.compile(r"\b\d+(?:\.\d+)?\s*:\s*\d+(?:\.\d+)?\b"),
    re.compile(r"\b(?:cx|cy|box_2d)\b", re.IGNORECASE),
    re.compile(
        r"(?<![A-Za-z0-9_])(?:ΔE|dE)(?:76|2000|00)?(?:\s*(?:<=|>=|[=<>~≈])\s*\d+(?:\.\d+)?)?(?![A-Za-z0-9_])"
    ),
    re.compile(r"\b(?:M50|O[1-6]|[A-T][1-9]\d)\b"),
    re.compile(r"\b(?:T[01]|Tier\s*[01])\b"),
    re.compile(r"\boverride\s*:\s*\S+", re.IGNORECASE),
)

_HEX_RE = re.compile(r"^#?([0-9A-Fa-f]{3}|[0-9A-Fa-f]{6})$")

# D65 reference white for CIE XYZ -> Lab
_D65_XN = 0.95047
_D65_YN = 1.00000
_D65_ZN = 1.08883
_LAB_EPS = (6.0 / 29.0) ** 3
_LAB_KAPPA_DIV = 3.0 * (6.0 / 29.0) ** 2


# ---------------------------------------------------------------------------
# Color & Perceptual Math Utilities (Pure stdlib)
# ---------------------------------------------------------------------------


def _parse_hex(hex_str: str) -> tuple[int, int, int]:
    """Parse #RGB or #RRGGBB (with or without leading '#') into an (R, G, B) tuple."""
    if not isinstance(hex_str, str):
        raise ValueError(f"Invalid hex color: {hex_str!r}")
    match = _HEX_RE.match(hex_str.strip())
    if not match:
        raise ValueError(f"Invalid hex color '{hex_str}'; expected #RGB or #RRGGBB")
    digits = match.group(1)
    if len(digits) == 3:
        digits = "".join(ch * 2 for ch in digits)
    return (int(digits[0:2], 16), int(digits[2:4], 16), int(digits[4:6], 16))


def _rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    return f"#{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}"


def _srgb_to_linear(channel_8bit: float) -> float:
    c = channel_8bit / 255.0
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def _linear_to_srgb(val: float) -> float:
    if val <= 0.0031308:
        return 12.92 * val
    return 1.055 * (val ** (1.0 / 2.4)) - 0.055


def _relative_luminance(rgb: tuple[int, int, int]) -> float:
    r = _srgb_to_linear(rgb[0])
    g = _srgb_to_linear(rgb[1])
    b = _srgb_to_linear(rgb[2])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _wcag_contrast_ratio(rgb1: tuple[int, int, int], rgb2: tuple[int, int, int]) -> float:
    l1 = _relative_luminance(rgb1)
    l2 = _relative_luminance(rgb2)
    hi = max(l1, l2)
    lo = min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def _lab_f(t: float) -> float:
    if t > _LAB_EPS:
        return t ** (1.0 / 3.0)
    return (t / _LAB_KAPPA_DIV) + (4.0 / 29.0)


def _lab_f_inv(t: float) -> float:
    if t > 6.0 / 29.0:
        return t ** 3
    return _LAB_KAPPA_DIV * (t - 4.0 / 29.0)


def _rgb_to_lab(rgb: tuple[int, int, int]) -> tuple[float, float, float]:
    r = _srgb_to_linear(rgb[0])
    g = _srgb_to_linear(rgb[1])
    b = _srgb_to_linear(rgb[2])

    x = 0.4124564 * r + 0.3575761 * g + 0.1804375 * b
    y = 0.2126729 * r + 0.7151522 * g + 0.0721750 * b
    z = 0.0193339 * r + 0.1191920 * g + 0.9503041 * b

    fx = _lab_f(x / _D65_XN)
    fy = _lab_f(y / _D65_YN)
    fz = _lab_f(z / _D65_ZN)

    l_star = 116.0 * fy - 16.0
    a_star = 500.0 * (fx - fy)
    b_star = 200.0 * (fy - fz)
    return (l_star, a_star, b_star)


def _lab_to_linear_rgb(l_star: float, a_star: float, b_star: float) -> tuple[float, float, float]:
    fy = (l_star + 16.0) / 116.0
    fx = fy + (a_star / 500.0)
    fz = fy - (b_star / 200.0)

    x = _D65_XN * _lab_f_inv(fx)
    y = _D65_YN * _lab_f_inv(fy)
    z = _D65_ZN * _lab_f_inv(fz)

    r = 3.2404542 * x - 1.5371385 * y - 0.4985314 * z
    g = -0.9692660 * x + 1.8760108 * y + 0.0415560 * z
    b = 0.0556434 * x - 0.2040259 * y + 1.0572252 * z
    return (r, g, b)


def _lab_to_in_gamut_rgb(l_star: float, a_star: float, b_star: float) -> tuple[int, int, int]:
    """Map CIE Lab to nearest in-gamut 8-bit sRGB by preserving hue and scaling chroma if needed."""
    l_clamped = max(0.0, min(100.0, l_star))
    lin = _lab_to_linear_rgb(l_clamped, a_star, b_star)
    if all(-1e-6 <= c <= 1.0 + 1e-6 for c in lin):
        best = lin
    else:
        lo_s, hi_s = 0.0, 1.0
        best = _lab_to_linear_rgb(l_clamped, 0.0, 0.0)
        for _ in range(14):
            mid = 0.5 * (lo_s + hi_s)
            cand = _lab_to_linear_rgb(l_clamped, a_star * mid, b_star * mid)
            if all(-1e-6 <= c <= 1.0 + 1e-6 for c in cand):
                best = cand
                lo_s = mid
            else:
                hi_s = mid
    rgb = tuple(
        max(0, min(255, round(_linear_to_srgb(max(0.0, min(1.0, c))) * 255.0)))
        for c in best
    )
    return (rgb[0], rgb[1], rgb[2])


def _delta_e76(
    lab1: tuple[float, float, float] | Sequence[float],
    lab2: tuple[float, float, float] | Sequence[float],
) -> float:
    return math.sqrt(
        (lab1[0] - lab2[0]) ** 2 + (lab1[1] - lab2[1]) ** 2 + (lab1[2] - lab2[2]) ** 2
    )


def _suggest_fg_hex(
    fg_rgb: tuple[int, int, int],
    bg_rgb: tuple[int, int, int],
    target_ratio: float = 4.5,
) -> tuple[str, float]:
    """Find the nearest luminance-adjusted foreground hex achieving >= target_ratio contrast."""
    fg_lab = _rgb_to_lab(fg_rgb)
    l0, a0, b0 = fg_lab
    candidates: list[tuple[float, tuple[int, int, int], float]] = []

    # 1. Search darker direction [0.0 .. l0]
    dark_extreme = _lab_to_in_gamut_rgb(0.0, 0.0, 0.0)
    if _wcag_contrast_ratio(dark_extreme, bg_rgb) >= target_ratio:
        lo_l, hi_l = 0.0, l0
        best_rgb = dark_extreme
        for _ in range(22):
            mid = 0.5 * (lo_l + hi_l)
            cand = _lab_to_in_gamut_rgb(mid, a0, b0)
            if _wcag_contrast_ratio(cand, bg_rgb) >= target_ratio:
                best_rgb = cand
                lo_l = mid
            else:
                hi_l = mid
        ratio = _wcag_contrast_ratio(best_rgb, bg_rgb)
        candidates.append((_delta_e76(_rgb_to_lab(best_rgb), fg_lab), best_rgb, ratio))

    # 2. Search lighter direction [l0 .. 100.0]
    light_extreme = _lab_to_in_gamut_rgb(100.0, 0.0, 0.0)
    if _wcag_contrast_ratio(light_extreme, bg_rgb) >= target_ratio:
        lo_l, hi_l = l0, 100.0
        best_rgb = light_extreme
        for _ in range(22):
            mid = 0.5 * (lo_l + hi_l)
            cand = _lab_to_in_gamut_rgb(mid, a0, b0)
            if _wcag_contrast_ratio(cand, bg_rgb) >= target_ratio:
                best_rgb = cand
                hi_l = mid
            else:
                lo_l = mid
        ratio = _wcag_contrast_ratio(best_rgb, bg_rgb)
        candidates.append((_delta_e76(_rgb_to_lab(best_rgb), fg_lab), best_rgb, ratio))

    if not candidates:
        # Mathematically guaranteed unreachable for target_ratio <= sqrt(21) ≈ 4.58,
        # but guard fallback cleanly for any higher custom target.
        c_black = _wcag_contrast_ratio((0, 0, 0), bg_rgb)
        c_white = _wcag_contrast_ratio((255, 255, 255), bg_rgb)
        best_rgb = (0, 0, 0) if c_black >= c_white else (255, 255, 255)
        return _rgb_to_hex(best_rgb), max(c_black, c_white)

    candidates.sort(key=lambda item: item[0])
    _, chosen_rgb, chosen_ratio = candidates[0]
    return _rgb_to_hex(chosen_rgb), chosen_ratio


# ---------------------------------------------------------------------------
# 1. lint-critique
# ---------------------------------------------------------------------------


def _has_objective_anchor(line: str) -> bool:
    return any(p.search(line) is not None for p in _OBJECTIVE_PATTERNS)


def lint_critique(text: str, *, unslop: bool = False) -> dict[str, Any]:
    """Scan critique text for banned empty adjectives lacking same-line objective anchors.

    When unslop=True, also flags AI design-prose slop vocabulary, unanchored abstract
    metaphor nouns, and structural filler phrases adapted from pstack/unslop.
    """
    lines = text.splitlines()
    violations: list[dict[str, Any]] = []
    unslop_violations: list[dict[str, Any]] = []
    non_empty_lines = 0
    objective_lines = 0

    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped:
            continue
        non_empty_lines += 1
        has_obj = _has_objective_anchor(line)
        if has_obj:
            objective_lines += 1

        matches = _ADJECTIVE_RE.findall(line)
        if matches and not has_obj:
            seen: list[str] = []
            for adj in matches:
                low = adj.lower()
                if low not in seen:
                    seen.append(low)
            violations.append(
                {
                    "line": idx,
                    "adjectives": seen,
                    "text": line,
                }
            )

        if unslop:
            slop_hits: list[str] = []
            for word in _UNSLOP_VOCAB_RE.findall(line):
                low = word.lower()
                if low not in slop_hits:
                    slop_hits.append(low)
            if not has_obj:
                for noun in _UNSLOP_METAPHOR_RE.findall(line):
                    low = f"metaphor:{noun.lower()}"
                    if low not in slop_hits:
                        slop_hits.append(low)
            for rule_name, pattern in _UNSLOP_PHRASE_PATTERNS:
                if pattern.search(line) is not None:
                    tag = f"phrase:{rule_name}"
                    if tag not in slop_hits:
                        slop_hits.append(tag)
            if slop_hits:
                unslop_violations.append(
                    {
                        "line": idx,
                        "patterns": slop_hits,
                        "text": line,
                    }
                )

    density = round(objective_lines / non_empty_lines, 4) if non_empty_lines > 0 else 0.0
    result: dict[str, Any] = {
        "ok": len(violations) == 0 and (not unslop or len(unslop_violations) == 0),
        "total_lines": len(lines),
        "violations": violations,
        "objective_density": density,
    }
    if unslop:
        result["unslop_violations"] = unslop_violations
    return result


# ---------------------------------------------------------------------------
# 2. contrast
# ---------------------------------------------------------------------------


def contrast_check(fg_hex: str, bg_hex: str) -> dict[str, Any]:
    """Compute exact WCAG 2.1 contrast ratio, CIE76 Lab ΔE, pass flags, and suggested fg hex."""
    fg_rgb = _parse_hex(fg_hex)
    bg_rgb = _parse_hex(bg_hex)
    fg_norm = _rgb_to_hex(fg_rgb)
    bg_norm = _rgb_to_hex(bg_rgb)

    fg_lum = _relative_luminance(fg_rgb)
    bg_lum = _relative_luminance(bg_rgb)
    ratio = _wcag_contrast_ratio(fg_rgb, bg_rgb)

    fg_lab = _rgb_to_lab(fg_rgb)
    bg_lab = _rgb_to_lab(bg_rgb)
    delta_e = _delta_e76(fg_lab, bg_lab)

    aa_normal = ratio >= 4.5
    aa_large = ratio >= 3.0
    aaa = ratio >= 7.0

    suggested_fg: str | None = None
    suggested_ratio: float | None = None
    if not aa_normal:
        suggested_fg, s_ratio = _suggest_fg_hex(fg_rgb, bg_rgb, target_ratio=4.5)
        suggested_ratio = round(s_ratio, 4)

    return {
        "ok": aa_normal,
        "fg_hex": fg_norm,
        "bg_hex": bg_norm,
        "fg_luminance": round(fg_lum, 6),
        "bg_luminance": round(bg_lum, 6),
        "contrast_ratio": round(ratio, 4),
        "delta_e": round(delta_e, 2),
        "fg_lab": [round(v, 2) for v in fg_lab],
        "bg_lab": [round(v, 2) for v in bg_lab],
        "aa_normal": aa_normal,
        "aa_large": aa_large,
        "aaa": aaa,
        "suggested_fg_hex": suggested_fg,
        "suggested_contrast_ratio": suggested_ratio,
    }


# ---------------------------------------------------------------------------
# Image Helpers
# ---------------------------------------------------------------------------


def _to_rgb(img: Image.Image) -> Image.Image:
    if img.mode == "RGB":
        return img.copy()
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        bg = Image.new("RGBA", rgba.size, (245, 244, 240, 255))
        bg.paste(rgba, mask=rgba.split()[3])
        return bg.convert("RGB")
    return img.convert("RGB")


def _load_font(size: int) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


# ---------------------------------------------------------------------------
# 3. pixel-audit
# ---------------------------------------------------------------------------

_TIER0_KEYS = frozenset(
    {
        "t0",
        "t0-valid-dimensions",
        "t0-non-flat",
        "t0-figure-ground",
        "valid_dimensions",
        "non_flat",
        "figure_ground",
        "figure_ground_delta_e",
    }
)

_OVERRIDE_ALIASES: dict[str, str] = {
    "min_calm": "min_calm",
    "min-calm": "min_calm",
    "calm": "min_calm",
    "calm_ground": "min_calm",
    "calm_ground_ratio": "min_calm",
    "t1-calm-ground": "min_calm",
    "max_accent": "max_accent",
    "max-accent": "max_accent",
    "accent": "max_accent",
    "accent_share": "max_accent",
    "t1-accent-share": "max_accent",
    "min_grain": "min_grain",
    "min-grain": "min_grain",
    "grain": "min_grain",
    "bg_grain_std": "min_grain",
    "t1-bg-grain": "min_grain",
    "max_hue_clusters": "max_hue_clusters",
    "max-hue-clusters": "max_hue_clusters",
    "hue_clusters": "max_hue_clusters",
    "t1-hue-clusters": "max_hue_clusters",
}

_TIER1_RULE_NAMES: dict[str, str] = {
    "min_calm": "T1-calm-ground",
    "max_accent": "T1-accent-share",
    "min_grain": "T1-bg-grain",
    "max_hue_clusters": "T1-hue-clusters",
}

AUDIT_PRESETS: dict[str, dict[str, float | int | None]] = {
    "minimal": {
        "min_calm": 0.55,
        "max_accent": 0.02,
        "min_grain": 0.0,
        "max_hue_clusters": None,
        "min_fg_de": 12.0,
    },
    "editorial": {
        "min_calm": 0.50,
        "max_accent": 0.12,
        "min_grain": 0.0,
        "max_hue_clusters": 2,
        "min_fg_de": 24.0,
    },
    "chromatic-poster": {
        "min_calm": 0.45,
        "max_accent": 0.45,
        "min_grain": 0.0,
        "max_hue_clusters": 2,
        "min_fg_de": 40.0,
    },
    "dense-instrument": {
        "min_calm": 0.28,
        "max_accent": 0.08,
        "min_grain": 0.0,
        "max_hue_clusters": 3,
        "min_fg_de": 24.0,
    },
    "expressive-narrative": {
        "min_calm": 0.12,
        "max_accent": 1.0,
        "min_grain": 0.0,
        "max_hue_clusters": None,
        "min_fg_de": 16.0,
    },
    "atelier-world": {
        "min_calm": 0.32,
        "max_accent": 0.35,
        "min_grain": 0.0,
        "max_hue_clusters": 2,
        "min_fg_de": 32.0,
    },
}


def _extract_palette_clusters(work_rgb: Image.Image) -> list[dict[str, Any]]:
    """Extract sorted dominant color clusters with hex, RGB, Lab, chroma, and pixel share."""
    total_px = work_rgb.width * work_rgb.height
    if total_px == 0:
        return []

    exact = work_rgb.getcolors(maxcolors=64)
    raw_clusters: list[tuple[int, tuple[int, int, int]]] = []
    if exact is not None:
        raw_clusters = [(cnt, (c[0], c[1], c[2])) for cnt, c in exact]
    else:
        q = work_rgb.quantize(colors=12, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        pal = q.getpalette() or []
        hist = q.histogram()
        for idx, cnt in enumerate(hist):
            if cnt > 0 and (idx * 3 + 2) < len(pal):
                raw_clusters.append((cnt, (pal[idx * 3], pal[idx * 3 + 1], pal[idx * 3 + 2])))

    raw_clusters.sort(key=lambda item: -item[0])

    # Merge near-duplicate clusters within ΔE < 4.5 (weighted average in RGB) so top-5 is clean.
    merged: list[dict[str, Any]] = []
    for cnt, rgb in raw_clusters:
        lab = _rgb_to_lab(rgb)
        absorbed = False
        for existing in merged:
            if _delta_e76(existing["lab"], lab) < 4.5:
                tot = existing["count"] + cnt
                new_rgb = (
                    round((existing["rgb"][0] * existing["count"] + rgb[0] * cnt) / tot),
                    round((existing["rgb"][1] * existing["count"] + rgb[1] * cnt) / tot),
                    round((existing["rgb"][2] * existing["count"] + rgb[2] * cnt) / tot),
                )
                existing["count"] = tot
                existing["rgb"] = new_rgb
                existing["lab"] = _rgb_to_lab(new_rgb)
                absorbed = True
                break
        if not absorbed:
            merged.append({"count": cnt, "rgb": rgb, "lab": lab})

    merged.sort(key=lambda c: -c["count"])
    results: list[dict[str, Any]] = []
    for item in merged:
        lab = item["lab"]
        chroma = math.hypot(lab[1], lab[2])
        results.append(
            {
                "hex": _rgb_to_hex(item["rgb"]),
                "rgb": list(item["rgb"]),
                "lab": [round(lab[0], 2), round(lab[1], 2), round(lab[2], 2)],
                "_lab_raw": lab,
                "chroma": round(chroma, 2),
                "share": round(item["count"] / total_px, 4),
            }
        )
    return results


def _measure_calm_ground_ratio(work_gray: Image.Image) -> float:
    """Measure fraction of smooth low-variance tiles across the working grayscale image."""
    w, h = work_gray.size
    if w < 2 or h < 2:
        return 1.0
    tile = max(4, min(8, min(w, h) // 2))
    data = work_gray.tobytes()
    total_tiles = 0
    calm_tiles = 0

    for y0 in range(0, h - tile + 1, tile):
        for x0 in range(0, w - tile + 1, tile):
            s1 = 0.0
            s2 = 0.0
            n = tile * tile
            for dy in range(tile):
                row_off = (y0 + dy) * w + x0
                row = data[row_off : row_off + tile]
                for v in row:
                    s1 += v
                    s2 += v * v
            mean = s1 / n
            var = max(0.0, (s2 / n) - (mean * mean))
            if math.sqrt(var) <= 12.0:
                calm_tiles += 1
            total_tiles += 1

    return round(calm_tiles / total_tiles, 4) if total_tiles > 0 else 1.0


def _measure_bg_grain_std(native_gray: Image.Image) -> float:
    """Measure high-frequency micro-grain std on native-resolution calm background patches."""
    w, h = native_gray.size
    if w < 4 or h < 4:
        return 0.0
    patch_sz = min(16, max(4, min(w, h) // 2))
    grid_x = min(6, max(1, w // patch_sz))
    grid_y = min(6, max(1, h // patch_sz))

    xs = (
        [0]
        if grid_x == 1
        else [round(i * (w - patch_sz) / (grid_x - 1)) for i in range(grid_x)]
    )
    ys = (
        [0]
        if grid_y == 1
        else [round(j * (h - patch_sz) / (grid_y - 1)) for j in range(grid_y)]
    )

    scale = math.sqrt(9.0 / 8.0)
    patch_grains: list[float] = []

    for y0 in ys:
        for x0 in xs:
            patch = native_gray.crop((x0, y0, x0 + patch_sz, y0 + patch_sz))
            p_std = ImageStat.Stat(patch).stddev[0]
            # Exclude high-contrast object/edge patches; measure background grain only.
            if p_std > 16.0:
                continue
            buf = patch.tobytes()
            sq_sum = 0.0
            cnt = 0
            for py in range(1, patch_sz - 1):
                r_prev = (py - 1) * patch_sz
                r_curr = py * patch_sz
                r_next = (py + 1) * patch_sz
                for px in range(1, patch_sz - 1):
                    nbr_sum = (
                        buf[r_prev + px - 1]
                        + buf[r_prev + px]
                        + buf[r_prev + px + 1]
                        + buf[r_curr + px - 1]
                        + buf[r_curr + px]
                        + buf[r_curr + px + 1]
                        + buf[r_next + px - 1]
                        + buf[r_next + px]
                        + buf[r_next + px + 1]
                    )
                    res = buf[r_curr + px] - (nbr_sum / 9.0)
                    sq_sum += res * res
                    cnt += 1
            if cnt > 0:
                patch_grains.append(math.sqrt(sq_sum / cnt) * scale)

    if not patch_grains:
        return 0.0
    return round(statistics.median(patch_grains), 2)


def _measure_accent_share(work_rgb: Image.Image) -> float:
    """Measure fraction of pixels with high CIE Lab chroma (C* > 38.0)."""
    sample = work_rgb.copy()
    sample.thumbnail((128, 128), Image.Resampling.BILINEAR)
    raw = sample.tobytes()
    total = len(raw) // 3
    if total == 0:
        return 0.0

    # Quantize lookup key by >> 1 (128 levels/channel; < 0.4 Lab error) for fast exactness.
    cache: dict[tuple[int, int, int], bool] = {}
    high_chroma = 0
    for i in range(0, len(raw), 3):
        r, g, b = raw[i], raw[i + 1], raw[i + 2]
        key = (r >> 1, g >> 1, b >> 1)
        hit = cache.get(key)
        if hit is None:
            _, a_star, b_star = _rgb_to_lab((r, g, b))
            hit = math.hypot(a_star, b_star) > 38.0
            cache[key] = hit
        if hit:
            high_chroma += 1
    return round(high_chroma / total, 4)


def _measure_chromatic_hue_clusters(work_rgb: Image.Image) -> tuple[int, list[dict[str, Any]]]:
    """Count perceptually distinct high-chroma (C* > 38) Lab hue clusters via 12-bin circular peak detection.

    Distinguishes disciplined 1-2 hue chromatic dyads (e.g., vermilion + cobalt or crimson + yellow)
    from uncontrolled rainbow palette soup (>= 4 distinct hue peaks or continuous >= 180deg spectrum).
    """
    sample = work_rgb.copy()
    sample.thumbnail((128, 128), Image.Resampling.BILINEAR)
    raw = sample.tobytes()
    total = len(raw) // 3
    if total == 0:
        return 0, []

    cache: dict[tuple[int, int, int], int] = {}
    bins = [0] * 12
    for i in range(0, len(raw), 3):
        r, g, b = raw[i], raw[i + 1], raw[i + 2]
        key = (r >> 1, g >> 1, b >> 1)
        b_idx = cache.get(key)
        if b_idx is None:
            _, a_star, b_star = _rgb_to_lab((r, g, b))
            if math.hypot(a_star, b_star) > 38.0:
                ang = math.degrees(math.atan2(b_star, a_star)) % 360.0
                b_idx = int(ang // 30.0) % 12
            else:
                b_idx = -1
            cache[key] = b_idx
        if b_idx >= 0:
            bins[b_idx] += 1

    shares = [cnt / total for cnt in bins]
    min_peak_share = 0.015
    active_bins = [idx for idx, sh in enumerate(shares) if sh >= min_peak_share]
    if not active_bins:
        return 0, []

    peaks: list[dict[str, Any]] = []
    visited: set[int] = set()
    for idx in range(12):
        if idx in visited or shares[idx] < min_peak_share:
            continue
        sh = shares[idx]
        prev_sh = shares[(idx - 1) % 12]
        next_sh = shares[(idx + 1) % 12]
        if sh >= prev_sh and sh >= next_sh:
            # Handle flat equal-height plateaus as a single peak
            plateau = [idx]
            cur = (idx + 1) % 12
            while cur != idx and abs(shares[cur] - sh) < 1e-9:
                plateau.append(cur)
                cur = (cur + 1) % 12
            if shares[cur] > sh:
                continue
            for p_idx in plateau:
                visited.add(p_idx)
            center_bin = plateau[len(plateau) // 2]
            peaks.append(
                {
                    "hue_sector": f"{center_bin * 30}-{(center_bin + 1) * 30}deg",
                    "share": round(sum(shares[p_idx] for p_idx in plateau), 4),
                }
            )

    # Guard against smooth rainbow spectrums with no valleys (e.g., >= 6 active sectors >= 180deg)
    cluster_count = len(peaks)
    if len(active_bins) >= 6:
        cluster_count = max(cluster_count, len(active_bins) // 2)
    peaks.sort(key=lambda item: -item["share"])
    return cluster_count, peaks


def _measure_edge_entropy(work_gray: Image.Image) -> float:
    """Compute Shannon entropy (bits) of local pixel gradient magnitude."""
    w, h = work_gray.size
    if w < 2 or h < 2:
        return 0.0
    gx = ImageChops.difference(
        work_gray.crop((1, 0, w, h)), work_gray.crop((0, 0, w - 1, h))
    )
    gy = ImageChops.difference(
        work_gray.crop((0, 1, w, h)), work_gray.crop((0, 0, w, h - 1))
    )
    w1, h1 = w - 1, h - 1
    grad = ImageChops.lighter(gx.crop((0, 0, w1, h1)), gy.crop((0, 0, w1, h1)))
    hist = grad.histogram()
    total = sum(hist)
    if total == 0:
        return 0.0
    entropy = 0.0
    for cnt in hist:
        if cnt > 0:
            p = cnt / total
            entropy -= p * math.log2(p)
    return round(entropy, 4)


def _parse_audit_overrides(
    overrides: Sequence[str] | None,
) -> tuple[dict[str, float | None], list[dict[str, Any]], list[dict[str, Any]]]:
    """Parse --override key=val[:reason] specs into Tier 1 adjustments and Tier 0 rejections."""
    adjusted: dict[str, float | None] = {}
    applied: list[dict[str, Any]] = []
    t0_rejections: list[dict[str, Any]] = []

    if not overrides:
        return adjusted, applied, t0_rejections

    for raw in overrides:
        if "=" not in raw:
            raise ValueError(f"Invalid override '{raw}'; expected key=value[:reason]")
        raw_key, raw_rhs = raw.split("=", 1)
        key_clean = raw_key.strip().lower()
        rhs_clean = raw_rhs.strip()
        if not key_clean or not rhs_clean:
            raise ValueError(f"Invalid override '{raw}'; key and value must be non-empty")

        if ":" in rhs_clean:
            val_part, reason_part = rhs_clean.split(":", 1)
            val_str = val_part.strip()
            reason = reason_part.strip()
        else:
            val_str = rhs_clean
            reason = ""

        if key_clean in _TIER0_KEYS or key_clean.startswith("t0"):
            t0_rejections.append(
                {
                    "tier": "T0",
                    "rule": raw_key.strip(),
                    "measured": None,
                    "threshold": None,
                    "message": f"Unbreakable Tier 0 invariant '{raw_key.strip()}' cannot be overridden.",
                }
            )
            continue

        canonical = _OVERRIDE_ALIASES.get(key_clean)
        if canonical is None:
            raise ValueError(
                f"Unknown Tier 1 override key '{raw_key.strip()}'; "
                "supported keys: min_calm, max_accent, min_grain, max_hue_clusters"
            )

        if val_str.lower() in ("off", "exempt", "none", "disabled"):
            adjusted[canonical] = None
            applied.append(
                {
                    "key": canonical,
                    "rule": _TIER1_RULE_NAMES[canonical],
                    "value": "exempt",
                    "reason": reason,
                }
            )
        else:
            try:
                num_val = float(val_str)
            except ValueError as exc:
                raise ValueError(
                    f"Override value for '{raw_key.strip()}' must be numeric or 'exempt', got '{val_str}'"
                ) from exc
            adjusted[canonical] = num_val
            applied.append(
                {
                    "key": canonical,
                    "rule": _TIER1_RULE_NAMES[canonical],
                    "value": num_val,
                    "reason": reason,
                }
            )

    return adjusted, applied, t0_rejections


def pixel_audit(
    image_path: str | Path,
    min_calm: float | None = None,
    max_accent: float | None = None,
    min_grain: float | None = None,
    overrides: Sequence[str] | None = None,
    *,
    preset: str = "minimal",
    max_hue_clusters: int | None = None,
) -> dict[str, Any]:
    """Run pure-PIL perceptual audit measuring luminance, grain, palette, calm ground, accent, hue clusters, ΔE, entropy."""
    if preset not in AUDIT_PRESETS:
        raise ValueError(
            f"Unknown preset '{preset}'; supported presets: {', '.join(sorted(AUDIT_PRESETS))}"
        )
    p_cfg = AUDIT_PRESETS[preset]
    base_min_calm = float(p_cfg["min_calm"]) if min_calm is None else float(min_calm)
    base_max_accent = float(p_cfg["max_accent"]) if max_accent is None else float(max_accent)
    base_min_grain = float(p_cfg["min_grain"]) if min_grain is None else float(min_grain)
    base_max_hues: int | None = (
        int(max_hue_clusters)
        if max_hue_clusters is not None
        else (int(p_cfg["max_hue_clusters"]) if p_cfg["max_hue_clusters"] is not None else None)
    )
    preset_min_fg_de = float(p_cfg["min_fg_de"])

    path = Path(image_path)
    if not path.is_file():
        raise FileNotFoundError(f"Image not found: {path}")

    adjusted, overrides_applied, t0_violations = _parse_audit_overrides(overrides)

    with Image.open(path) as im:
        width, height = im.size
        rgb = _to_rgb(im)

    aspect_ratio = round(width / height, 4) if height > 0 else 0.0
    gray = rgb.convert("L")

    stat_rgb = ImageStat.Stat(rgb)
    mean_r, _, mean_b = stat_rgb.mean
    warmth_rb = round(mean_r - mean_b, 2)

    stat_gray = ImageStat.Stat(gray)
    mean_luma = round(stat_gray.mean[0], 2)
    luma_std = round(stat_gray.stddev[0], 2)
    recommended_polarity = "light" if mean_luma >= 128.0 else "dark"

    bg_grain_std = _measure_bg_grain_std(gray)

    work_rgb = rgb.copy()
    work_rgb.thumbnail((256, 256), Image.Resampling.BILINEAR)
    work_gray = work_rgb.convert("L")

    clusters = _extract_palette_clusters(work_rgb)
    dominant_palette = [
        {k: v for k, v in c.items() if k != "_lab_raw"} for c in clusters[:5]
    ]

    if clusters:
        ground_lab = clusters[0]["_lab_raw"]
        cluster_de = 0.0
        if len(clusters) >= 2:
            fg_clusters = [c for c in clusters[1:] if c["share"] >= 0.005]
            if not fg_clusters:
                fg_clusters = clusters[1:]
            cluster_de = max(_delta_e76(ground_lab, c["_lab_raw"]) for c in fg_clusters)
        fg_sample = work_rgb.copy()
        fg_sample.thumbnail((96, 96), Image.Resampling.BILINEAR)
        fg_raw = fg_sample.tobytes()
        de_cache: dict[tuple[int, int, int], float] = {}
        pixel_des: list[float] = []
        for idx_p in range(0, len(fg_raw), 3):
            r_p, g_p, b_p = fg_raw[idx_p], fg_raw[idx_p + 1], fg_raw[idx_p + 2]
            ck = (r_p >> 1, g_p >> 1, b_p >> 1)
            d_val = de_cache.get(ck)
            if d_val is None:
                d_val = _delta_e76(ground_lab, _rgb_to_lab((r_p, g_p, b_p)))
                de_cache[ck] = d_val
            pixel_des.append(d_val)
        p99_de = 0.0
        if pixel_des:
            pixel_des.sort()
            p99_de = pixel_des[min(len(pixel_des) - 1, int(0.99 * len(pixel_des)))]
        figure_ground_delta_e = round(max(cluster_de, p99_de), 2)
    else:
        figure_ground_delta_e = 0.0

    calm_ground_ratio = _measure_calm_ground_ratio(work_gray)
    accent_share = _measure_accent_share(work_rgb)
    chromatic_hue_clusters, chromatic_hue_peaks = _measure_chromatic_hue_clusters(work_rgb)
    edge_entropy = _measure_edge_entropy(work_gray)

    # Evaluate Tier 0 (unbreakable perceptual physics)
    violations: list[dict[str, Any]] = list(t0_violations)
    if width < 32 or height < 32:
        violations.append(
            {
                "tier": "T0",
                "rule": "T0-valid-dimensions",
                "measured": [width, height],
                "threshold": [32, 32],
                "message": f"Image dimensions {width}x{height} below minimum 32x32.",
            }
        )
    if luma_std < 2.0 and figure_ground_delta_e < 12.0:
        violations.append(
            {
                "tier": "T0",
                "rule": "T0-non-flat",
                "measured": luma_std,
                "threshold": 2.0,
                "message": f"Collapsed/flat frame: luma_std={luma_std} and figure_ground_delta_e={figure_ground_delta_e}.",
            }
        )
    if figure_ground_delta_e < 12.0:
        violations.append(
            {
                "tier": "T0",
                "rule": "T0-figure-ground",
                "measured": figure_ground_delta_e,
                "threshold": 12.0,
                "message": f"Insufficient figure-ground separation: ΔE={figure_ground_delta_e} < 12.0.",
            }
        )
    tier0_pass = not any(v["tier"] == "T0" for v in violations)

    # Evaluate Tier 1 (overridable craft defaults / preset contracts)
    eff_min_calm: float | None = adjusted["min_calm"] if "min_calm" in adjusted else base_min_calm
    eff_max_accent: float | None = (
        adjusted["max_accent"] if "max_accent" in adjusted else base_max_accent
    )
    eff_min_grain: float | None = (
        adjusted["min_grain"] if "min_grain" in adjusted else base_min_grain
    )
    eff_max_hues: float | None = (
        adjusted["max_hue_clusters"] if "max_hue_clusters" in adjusted else base_max_hues
    )

    if eff_min_calm is not None and calm_ground_ratio < eff_min_calm:
        violations.append(
            {
                "tier": "T1",
                "rule": "T1-calm-ground",
                "measured": calm_ground_ratio,
                "threshold": eff_min_calm,
                "message": f"calm_ground_ratio={calm_ground_ratio} < min_calm={eff_min_calm}.",
            }
        )
    if eff_max_accent is not None and accent_share > eff_max_accent:
        violations.append(
            {
                "tier": "T1",
                "rule": "T1-accent-share",
                "measured": accent_share,
                "threshold": eff_max_accent,
                "message": f"accent_share={accent_share} > max_accent={eff_max_accent}.",
            }
        )
    if eff_max_hues is not None and chromatic_hue_clusters > eff_max_hues:
        violations.append(
            {
                "tier": "T1",
                "rule": "T1-hue-clusters",
                "measured": chromatic_hue_clusters,
                "threshold": int(eff_max_hues),
                "message": f"chromatic_hue_clusters={chromatic_hue_clusters} > max_hue_clusters={int(eff_max_hues)} (rainbow clutter).",
            }
        )
    if preset != "minimal" and figure_ground_delta_e < preset_min_fg_de:
        violations.append(
            {
                "tier": "T1",
                "rule": "T1-preset-figure-ground",
                "measured": figure_ground_delta_e,
                "threshold": preset_min_fg_de,
                "message": f"Preset '{preset}' requires figure_ground_delta_e >= {preset_min_fg_de}, got {figure_ground_delta_e}.",
            }
        )
    if eff_min_grain is not None and eff_min_grain > 0.0 and bg_grain_std < eff_min_grain:
        violations.append(
            {
                "tier": "T1",
                "rule": "T1-bg-grain",
                "measured": bg_grain_std,
                "threshold": eff_min_grain,
                "message": f"bg_grain_std={bg_grain_std} < min_grain={eff_min_grain}.",
            }
        )
    tier1_pass = not any(v["tier"] == "T1" for v in violations)

    return {
        "ok": tier0_pass and tier1_pass,
        "preset": preset,
        "image": str(path),
        "width": width,
        "height": height,
        "aspect_ratio": aspect_ratio,
        "mean_luma": mean_luma,
        "warmth_rb": warmth_rb,
        "luma_std": luma_std,
        "bg_grain_std": bg_grain_std,
        "dominant_palette": dominant_palette,
        "calm_ground_ratio": calm_ground_ratio,
        "accent_share": accent_share,
        "chromatic_hue_clusters": chromatic_hue_clusters,
        "chromatic_hue_peaks": chromatic_hue_peaks,
        "figure_ground_delta_e": figure_ground_delta_e,
        "edge_entropy": edge_entropy,
        "recommended_polarity": recommended_polarity,
        "tier0_pass": tier0_pass,
        "tier1_pass": tier1_pass,
        "overrides_applied": overrides_applied,
        "violations": violations,
    }


# ---------------------------------------------------------------------------
# 4. blind-pack (2 to 6 candidates, 100% backward compatible with 2-image API)
# ---------------------------------------------------------------------------


def _build_blind_answer_key(
    shuffled: list[tuple[int, str, str]],
    seed: int,
    label_a: str | None = None,
    label_b: str | None = None,
) -> dict[str, Any]:
    """Construct answer_key.json preserving v1.0.0 X/Y + mapping and v2.0.0 candidates."""
    n = len(shuffled)
    mapping: dict[str, dict[str, Any]] = {}
    candidates_map: dict[str, dict[str, Any]] = {}
    key_data: dict[str, Any] = {"seed": seed}

    for slot_idx, (orig_idx, cand_code, label) in enumerate(shuffled):
        slot = BLIND_SLOTS[slot_idx]
        key_data[slot] = label
        mapping[slot] = {"candidate": cand_code, "label": label}
        candidates_map[slot] = {
            "candidate": cand_code,
            "label": label,
            "index": orig_idx,
        }

    if n == 2 and label_a is not None and label_b is not None:
        key_data["label_a"] = label_a
        key_data["label_b"] = label_b
    else:
        key_data["count"] = n

    key_data["mapping"] = mapping
    key_data["candidates"] = candidates_map
    return key_data


def blind_pack(
    img_a: str | Path | Sequence[str | Path] | None = None,
    img_b: str | Path | None = None,
    out_dir: str | Path | None = None,
    seed: int = 42,
    label_a: str = "specific",
    label_b: str = "generalized",
    *,
    images: Sequence[str | Path] | None = None,
    labels: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Deterministically shuffle 2 to 6 candidate images into a leak-free CANDIDATE X..U sheet."""
    if images is not None:
        img_list = [Path(p) for p in images]
        target_out = out_dir
    elif isinstance(img_a, (list, tuple)):
        img_list = [Path(p) for p in img_a]
        target_out = out_dir if out_dir is not None else img_b
    else:
        if img_a is None or img_b is None or out_dir is None:
            raise ValueError("Provide either (img_a, img_b, out_dir) or images=[...] + out_dir")
        img_list = [Path(img_a), Path(img_b)]
        target_out = out_dir

    if target_out is None:
        raise ValueError("out_dir must be specified")
    n = len(img_list)
    if n < 2 or n > len(BLIND_SLOTS):
        raise ValueError(f"blind-pack supports 2 to {len(BLIND_SLOTS)} images, got {n}")

    if labels is not None:
        label_list = [str(lb).strip() for lb in labels]
        if len(label_list) != n:
            raise ValueError(
                f"Number of labels ({len(label_list)}) must match number of images ({n})"
            )
    elif n == 2:
        label_list = [label_a, label_b]
    else:
        label_list = [f"candidate_{i + 1}" for i in range(n)]

    loaded: list[tuple[int, str, str, Image.Image]] = []
    for idx, p in enumerate(img_list):
        if not p.is_file():
            raise FileNotFoundError(f"Candidate image {idx + 1} not found: {p}")
        with Image.open(p) as im:
            loaded.append((idx, CANDIDATE_CODES[idx], label_list[idx], _to_rgb(im)))

    out_path = Path(target_out)
    out_path.mkdir(parents=True, exist_ok=True)

    rng = random.Random(seed)
    rng.shuffle(loaded)

    # Normalize heights proportionally so all plates read at visual parity.
    max_h = max(item[3].height for item in loaded)
    target_h = max_h if n == 2 else min(max_h, 960)
    resized_imgs: list[Image.Image] = []
    for _, _, _, im in loaded:
        if im.height != target_h:
            new_w = max(1, round(im.width * (target_h / im.height)))
            resized_imgs.append(im.resize((new_w, target_h), Image.Resampling.LANCZOS))
        else:
            resized_imgs.append(im)

    pad = 24
    gap = 24
    header_h = 48
    font = _load_font(22)

    if n == 2:
        # Preserve exact v1.0.0 2-up layout geometry
        left_img, right_img = resized_imgs[0], resized_imgs[1]
        total_w = pad + left_img.width + gap + right_img.width + pad
        total_h = pad + header_h + target_h + pad
        canvas = Image.new("RGB", (total_w, total_h), (242, 241, 236))
        draw = ImageDraw.Draw(canvas)

        left_x = pad
        right_x = pad + left_img.width + gap
        img_y = pad + header_h

        for label_text, x_pos, width in (
            ("CANDIDATE X", left_x, left_img.width),
            ("CANDIDATE Y", right_x, right_img.width),
        ):
            bbox = draw.textbbox((0, 0), label_text, font=font)
            tw = bbox[2] - bbox[0]
            th = bbox[3] - bbox[1]
            tx = x_pos + max(0, (width - tw) // 2)
            ty = pad + max(0, (header_h - th) // 2) - 2
            draw.text((tx, ty), label_text, fill=(26, 25, 23), font=font)

        divider_x = pad + left_img.width + gap // 2
        draw.line([(divider_x, pad), (divider_x, total_h - pad)], fill=(208, 206, 199), width=2)
        canvas.paste(left_img, (left_x, img_y))
        canvas.paste(right_img, (right_x, img_y))
    else:
        cols = 3 if n in (3, 5, 6) else 2
        rows = math.ceil(n / cols)
        cell_w = max(im.width for im in resized_imgs)
        cell_h = header_h + target_h
        total_w = pad * 2 + cols * cell_w + (cols - 1) * gap
        total_h = pad * 2 + rows * cell_h + (rows - 1) * gap

        canvas = Image.new("RGB", (total_w, total_h), (242, 241, 236))
        draw = ImageDraw.Draw(canvas)

        for idx, im in enumerate(resized_imgs):
            r_idx = idx // cols
            c_idx = idx % cols
            cell_x = pad + c_idx * (cell_w + gap)
            cell_y = pad + r_idx * (cell_h + gap)
            label_text = f"CANDIDATE {BLIND_SLOTS[idx]}"

            bbox = draw.textbbox((0, 0), label_text, font=font)
            tw = bbox[2] - bbox[0]
            th = bbox[3] - bbox[1]
            tx = cell_x + max(0, (cell_w - tw) // 2)
            ty = cell_y + max(0, (header_h - th) // 2) - 2
            draw.text((tx, ty), label_text, fill=(26, 25, 23), font=font)

            px = cell_x + max(0, (cell_w - im.width) // 2)
            py = cell_y + header_h
            canvas.paste(im, (px, py))

        # Crisp column & row dividers
        for c_idx in range(1, cols):
            dx = pad + c_idx * cell_w + (c_idx - 1) * gap + gap // 2
            draw.line([(dx, pad), (dx, total_h - pad)], fill=(208, 206, 199), width=2)
        for r_idx in range(1, rows):
            dy = pad + r_idx * cell_h + (r_idx - 1) * gap + gap // 2
            draw.line([(pad, dy), (total_w - pad, dy)], fill=(208, 206, 199), width=2)

    sheet_path = out_path / "blind_sheet.jpg"
    canvas.save(sheet_path, format="JPEG", quality=92, subsampling=0)

    key_data = _build_blind_answer_key(
        [(orig_idx, code, lbl) for orig_idx, code, lbl, _ in loaded],
        seed=seed,
        label_a=label_list[0] if n == 2 else None,
        label_b=label_list[1] if n == 2 else None,
    )
    key_path = out_path / "answer_key.json"
    key_path.write_text(json.dumps(key_data, indent=2) + "\n", encoding="utf-8")

    return {
        "ok": True,
        "blind_sheet": str(sheet_path),
        "answer_key": str(key_path),
        "seed": seed,
        "count": n,
        "width": total_w,
        "height": total_h,
    }


# ---------------------------------------------------------------------------
# 5. comp-sheet (Self-contained, zero-CDN <agent-embed> Interactive Arena)
# ---------------------------------------------------------------------------


def _encode_plate_b64(img_path: Path, max_edge: int = 960) -> tuple[str, int, int]:
    with Image.open(img_path) as im:
        rgb = _to_rgb(im)
        nat_w, nat_h = rgb.size
        if max(nat_w, nat_h) > max_edge:
            rgb.thumbnail((max_edge, max_edge), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        rgb.save(buf, format="JPEG", quality=88, subsampling=0)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return f"data:image/jpeg;base64,{b64}", nat_w, nat_h


def _classify_divergence_badge(title: str) -> tuple[str, str] | None:
    low = title.lower()
    if "wildcard" in low or "uncharted" in low:
        return ("WILDCARD", "badge-wildcard")
    if "hybrid" in low or "cross" in low:
        return ("CROSS-HYBRID", "badge-hybrid")
    if "proven" in low or "baseline" in low:
        return ("PROVEN", "badge-proven")
    return None


def comp_sheet(
    images: Sequence[str | Path],
    out_html: str | Path,
    *,
    titles: Sequence[str] | None = None,
    notes: Sequence[str] | None = None,
    blind: bool = False,
    seed: int = 42,
    key_out: str | Path | None = None,
    title: str = "Comp-Sheet Arena",
    max_edge: int = 960,
    project_snapshot: str | None = None,
) -> dict[str, Any]:
    """Generate a self-contained, zero-CDN <agent-embed>-ready interactive Comp-Sheet Arena."""
    img_paths = [Path(p) for p in images]
    n = len(img_paths)
    if n < 2:
        raise ValueError(f"comp-sheet requires at least 2 images, got {n}")
    if blind and n > len(BLIND_SLOTS):
        raise ValueError(f"Blind comp-sheet supports up to {len(BLIND_SLOTS)} images, got {n}")

    for idx, p in enumerate(img_paths):
        if not p.is_file():
            raise FileNotFoundError(f"Image {idx + 1} not found: {p}")

    if titles is not None and len(titles) != n:
        raise ValueError(f"Number of titles ({len(titles)}) must match number of images ({n})")
    if notes is not None and len(notes) != n:
        raise ValueError(f"Number of notes ({len(notes)}) must match number of images ({n})")

    out_path = Path(out_html)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    # Prepare items (shuffle and strip all source metadata when blind=True)
    raw_items: list[dict[str, Any]] = []
    for idx, p in enumerate(img_paths):
        lbl = titles[idx].strip() if titles is not None else p.stem
        note = notes[idx].strip() if notes is not None else ""
        raw_items.append(
            {
                "orig_idx": idx,
                "code": CANDIDATE_CODES[idx] if idx < len(CANDIDATE_CODES) else f"C{idx + 1}",
                "path": p,
                "label": lbl,
                "note": note,
            }
        )

    review_id = uuid.uuid4().hex
    key_path_str: str | None = None
    if blind:
        rng = random.Random(seed)
        rng.shuffle(raw_items)
        key_data = _build_blind_answer_key(
            [(it["orig_idx"], it["code"], it["label"]) for it in raw_items],
            seed=seed,
            label_a=titles[0].strip() if (n == 2 and titles is not None) else (img_paths[0].stem if n == 2 else None),
            label_b=titles[1].strip() if (n == 2 and titles is not None) else (img_paths[1].stem if n == 2 else None),
        )
        key_data["review_id"] = review_id
        if project_snapshot:
            key_data["project_snapshot"] = project_snapshot
        key_data["blind_html"] = str(out_path)
        actual_key_path = Path(key_out) if key_out is not None else (out_path.parent / "answer_key.json")
        if actual_key_path.resolve() == out_path.resolve():
            raise ValueError("Write the private answer key and the review sheet to different paths.")
        actual_key_path.parent.mkdir(parents=True, exist_ok=True)
        actual_key_path.write_text(json.dumps(key_data, indent=2) + "\n", encoding="utf-8")
        key_path_str = str(actual_key_path)

    cards_html: list[str] = []
    slot_ids: list[str] = []

    for idx, item in enumerate(raw_items):
        data_uri, nat_w, nat_h = _encode_plate_b64(item["path"], max_edge=max_edge)
        if blind:
            slot = BLIND_SLOTS[idx]
            slot_ids.append(slot)
            card_title = f"CANDIDATE {slot}"
            badge_html = '<span class="pill pill-blind">SEALED</span>'
            meta_html = ""
            note_html = ""
        else:
            slot = item["label"]
            slot_ids.append(slot)
            card_title = item["label"]
            badge_info = _classify_divergence_badge(card_title)
            if badge_info is not None:
                badge_html = f'<span class="pill {badge_info[1]}">{html.escape(badge_info[0])}</span>'
            else:
                badge_html = f'<span class="pill pill-neutral">#{idx + 1}</span>'

            audit = pixel_audit(item["path"])
            swatches = "".join(
                f'<span class="swatch" style="background:{html.escape(c["hex"])}" '
                f'title="{html.escape(c["hex"])} ({round(c["share"] * 100, 1)}%)"></span>'
                for c in audit["dominant_palette"]
            )
            pol = audit["recommended_polarity"].upper()
            meta_html = (
                '<div class="metrics-strip">'
                f'<div class="metric"><span class="m-k">LUMA</span><span class="m-v">{audit["mean_luma"]} ({pol})</span></div>'
                f'<div class="metric"><span class="m-k">CALM</span><span class="m-v">{round(audit["calm_ground_ratio"] * 100, 1)}%</span></div>'
                f'<div class="metric"><span class="m-k">FG &Delta;E</span><span class="m-v">{audit["figure_ground_delta_e"]}</span></div>'
                f'<div class="metric"><span class="m-k">ACCENT</span><span class="m-v">{round(audit["accent_share"] * 100, 1)}%</span></div>'
                f'<div class="metric"><span class="m-k">SIZE</span><span class="m-v">{nat_w}&times;{nat_h}</span></div>'
                f'<div class="swatches">{swatches}</div>'
                "</div>"
            )
            note_html = (
                f'<p class="card-note">{html.escape(item["note"])}</p>'
                if item["note"]
                else ""
            )

        cards_html.append(
            f'<article class="plate-card" data-slot="{html.escape(slot)}">'
            f'  <header class="card-head">'
            f'    <h2 class="card-title">{html.escape(card_title)}</h2>'
            f"    {badge_html}"
            f"  </header>"
            f'  <div class="plate-stage" data-plate-idx="{idx}">'
            f'    <img class="plate-img" src="{data_uri}" alt="{html.escape(card_title)}" draggable="false" />'
            f'    <div class="reference-box" aria-hidden="true" hidden></div>'
            f'    <div class="loupe" aria-hidden="true"></div>'
            f"  </div>"
            f"  {meta_html}"
            f"  {note_html}"
            f"</article>"
        )

    page_title = "Sealed Blind Comp-Sheet Arena" if blind else title
    mode_tag = "BLIND SEALED MODE" if blind else "STUDIO AUDIT MODE"

    pref_options = "".join(
        f'<option value="{html.escape(s)}">{html.escape(f"CANDIDATE {s}" if blind else s)}</option>'
        for s in slot_ids
    ) + '<option value="tie">Tie</option>'

    graft_options = '<option value="">— none —</option>' + "".join(
        f'<option value="{html.escape(s)}">{html.escape(f"CANDIDATE {s}" if blind else s)}</option>'
        for s in slot_ids
    )

    badge_styles = (
        """
    .pill-blind { background: #1E242B; color: #F4F1EA; border: 1px solid #3C4652; }
        """
        if blind
        else """
    .badge-proven { background: #E3EBE6; color: #1E4631; border: 1px solid #B9D0C2; }
    .badge-hybrid { background: #F7EAD9; color: #7C3F0D; border: 1px solid #E5C299; }
    .badge-wildcard { background: #E2E9FA; color: #1D3E8A; border: 1px solid #B5C8F5; }
    .pill-neutral { background: #ECEAE3; color: #4A4741; border: 1px solid #D5D2C8; }
        """
    )

    region_script = (Path(__file__).resolve().parents[1] / "runtime" / "pinup_regions.js").read_text(encoding="utf-8")
    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{html.escape(page_title)}</title>
  <style>
    :root {{
      --bg: #F4F2EC;
      --surface: #FAF9F5;
      --ink: #1A1917;
      --muted: #66635B;
      --border: #DDDAD0;
      --accent: #C84B31;
      --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      --sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: var(--bg);
      color: var(--ink);
      font-family: var(--sans);
      line-height: 1.45;
      -webkit-font-smoothing: antialiased;
    }}
    .topbar {{
      position: sticky;
      top: 0;
      z-index: 20;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px 16px;
      padding: 12px 18px;
      background: rgba(250, 249, 245, 0.94);
      backdrop-filter: blur(8px);
      border-bottom: 1px solid var(--border);
    }}
    .brand {{
      display: flex;
      align-items: center;
      gap: 10px;
    }}
    .brand h1 {{
      margin: 0;
      font-size: 15px;
      font-weight: 700;
      letter-spacing: -0.01em;
    }}
    .mode-chip {{
      font-family: var(--mono);
      font-size: 10px;
      font-weight: 700;
      letter-spacing: 0.08em;
      padding: 3px 7px;
      border-radius: 4px;
      background: #1A1917;
      color: #F4F2EC;
    }}
    .controls {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
    }}
    .btn {{
      appearance: none;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--ink);
      font-family: var(--mono);
      font-size: 11px;
      font-weight: 600;
      padding: 6px 10px;
      border-radius: 6px;
      cursor: pointer;
      transition: background 120ms ease, border-color 120ms ease, color 120ms ease;
    }}
    .btn:hover {{ border-color: #9E9A8F; }}
    .btn.active {{
      background: #1A1917;
      color: #FAF9F5;
      border-color: #1A1917;
    }}
    .btn-primary {{
      background: var(--accent);
      color: #FFFFFF;
      border-color: var(--accent);
    }}
    .btn-primary:hover {{ background: #A93B24; border-color: #A93B24; }}
    .arena {{
      max-width: 1680px;
      margin: 0 auto;
      padding: 18px;
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
      gap: 16px;
    }}
    .arena.cols-1 {{ grid-template-columns: 1fr; }}
    .arena.cols-2 {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
    .arena.cols-3 {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }}
    @media (max-width: 720px) {{
      .arena.cols-2, .arena.cols-3 {{ grid-template-columns: 1fr; }}
    }}
    .plate-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 10px;
      overflow: hidden;
      display: flex;
      flex-direction: column;
    }}
    .card-head {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      padding: 10px 14px;
      border-bottom: 1px solid var(--border);
    }}
    .card-title {{
      margin: 0;
      font-size: 13px;
      font-weight: 700;
      letter-spacing: 0.02em;
    }}
    .pill {{
      font-family: var(--mono);
      font-size: 10px;
      font-weight: 700;
      letter-spacing: 0.06em;
      padding: 2px 7px;
      border-radius: 999px;
      white-space: nowrap;
    }}
    {badge_styles}
    .plate-stage {{
      position: relative;
      background: #E8E5DC;
      overflow: hidden;
      cursor: default;
      user-select: none;
    }}
    body.loupe-on .plate-stage {{ cursor: crosshair; }}
    .plate-img {{
      display: block;
      width: 100%;
      height: auto;
      transition: filter 140ms ease;
    }}
    body.filter-gray .plate-img,
    body.filter-gray .loupe {{ filter: grayscale(100%); }}
    body.filter-edge .plate-img,
    body.filter-edge .loupe {{ filter: grayscale(100%) contrast(300%) invert(100%); }}
    .loupe {{
      display: none;
      position: absolute;
      width: 152px;
      height: 152px;
      border-radius: 50%;
      border: 2px solid #FFFFFF;
      box-shadow: 0 0 0 1px rgba(26, 25, 23, 0.7), 0 8px 24px rgba(0, 0, 0, 0.28);
      pointer-events: none;
      background-repeat: no-repeat;
      transform: translate(-50%, -50%);
      z-index: 10;
    }}
    body.loupe-on .loupe.visible {{ display: block; }}
    .metrics-strip {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 10px 14px;
      padding: 10px 14px;
      border-top: 1px solid var(--border);
      background: #F7F5EF;
      font-family: var(--mono);
      font-size: 11px;
    }}
    .metric {{ display: flex; flex-direction: column; gap: 1px; }}
    .m-k {{ font-size: 9px; color: var(--muted); letter-spacing: 0.07em; }}
    .m-v {{ font-weight: 700; color: var(--ink); }}
    .swatches {{
      margin-left: auto;
      display: flex;
      align-items: center;
      gap: 4px;
    }}
    .swatch {{
      width: 16px;
      height: 16px;
      border-radius: 4px;
      border: 1px solid rgba(26, 25, 23, 0.22);
      display: inline-block;
    }}
    .card-note {{
      margin: 0;
      padding: 9px 14px 11px;
      font-size: 12px;
      color: var(--muted);
      border-top: 1px solid var(--border);
    }}
    .verdict-panel {{
      max-width: 1680px;
      margin: 0 auto 24px;
      padding: 0 18px;
    }}
    .verdict-box {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 14px 16px;
    }}
    .verdict-head {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      margin-bottom: 12px;
    }}
    .verdict-head h3 {{
      margin: 0;
      font-size: 13px;
      font-weight: 700;
      letter-spacing: 0.02em;
    }}
    .verdict-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
      gap: 10px;
      margin-bottom: 10px;
    }}
    .field label {{
      display: block;
      font-family: var(--mono);
      font-size: 10px;
      font-weight: 700;
      letter-spacing: 0.06em;
      color: var(--muted);
      margin-bottom: 4px;
    }}
    .field select, .field textarea {{
      width: 100%;
      font-family: var(--sans);
      font-size: 12px;
      padding: 6px 8px;
      border-radius: 6px;
      border: 1px solid var(--border);
      background: #FFFFFF;
      color: var(--ink);
    }}
    .json-out {{
      margin: 10px 0 0;
      padding: 10px 12px;
      border-radius: 6px;
      background: #1A1917;
      color: #EAE7DF;
      font-family: var(--mono);
      font-size: 11px;
      overflow-x: auto;
      display: none;
    }}
    .json-out.visible {{ display: block; }}
    .reference-box {{ position: absolute; pointer-events: none; border: 2px solid white;
      box-shadow: 0 0 0 1px #222, inset 0 0 0 1px #222; }}
    .mark-reference .plate-stage {{ touch-action: none; cursor: crosshair; }}
    .reference-fields {{ margin: 12px 0; }}
    .reference-fields input[type=number] {{ width: 6em; }}
    .reference-fields label {{ display: inline-block; margin: 4px; }}
    summary {{ cursor: pointer; }}
  </style>
</head>
<body>
  <header class="topbar">
    <div class="brand">
      <span class="mode-chip">{mode_tag}</span>
      <h1>{html.escape(page_title)}</h1>
    </div>
    <div class="controls">
      <button type="button" class="btn" id="btn-loupe" title="Shortcut: L">2&times; Sync Loupe [L]</button>
      <button type="button" class="btn" id="btn-gray" title="Shortcut: G">Grayscale Value [G]</button>
      <button type="button" class="btn" id="btn-edge" title="Shortcut: E">Edge Silhouette [E]</button>
      <button type="button" class="btn active" data-cols="auto">Auto</button>
      <button type="button" class="btn" data-cols="2">2-up</button>
      <button type="button" class="btn" data-cols="3">3-up</button>
    </div>
  </header>

  <main class="arena" id="arena">
    {"".join(cards_html)}
  </main>

  <section class="verdict-panel">
    <div class="verdict-box">
      <div class="verdict-head">
        <h3>Vote &amp; Graft Selection</h3>
        <div class="controls">
          <button type="button" class="btn btn-primary" id="btn-export">Export Verdict JSON</button>
          <button type="button" class="btn" id="btn-copy">Copy JSON</button>
        </div>
      </div>
      <div class="verdict-grid">
        <div class="field">
          <label for="sel-prefer">OVERALL PREFER</label>
          <select id="sel-prefer">{pref_options}</select>
        </div>
        <div class="field">
          <label for="sel-geom">GRAFT: GEOMETRY / LAYOUT</label>
          <select id="sel-geom">{graft_options}</select>
        </div>
        <div class="field">
          <label for="sel-light">GRAFT: LIGHT / VALUE</label>
          <select id="sel-light">{graft_options}</select>
        </div>
        <div class="field">
          <label for="sel-type">GRAFT: TYPOGRAPHY / HIERARCHY</label>
          <select id="sel-type">{graft_options}</select>
        </div>
      </div>
      <div class="field">
        <label for="sel-scope">Apply the decision to</label>
        <select id="sel-scope"><option value="asset">This asset</option><option value="series">The series</option></select>
      </div>
      <details id="reference-detail" class="reference-fields">
        <summary>Direct a detail</summary>
        <label>Attribute <select id="detail-property"><option value="geometry">Layout</option>
          <option value="light">Light</option><option value="typography">Typography</option></select></label>
        <p>Drag a rectangle on the source image, or choose its graft source above and enter the crop in percentages.</p>
        <div>
          <label>Left % <input type="number" min="0" max="100" step="any" data-region-coordinate></label>
          <label>Top % <input type="number" min="0" max="100" step="any" data-region-coordinate></label>
          <label>Width % <input type="number" min="0" max="100" step="any" data-region-coordinate></label>
          <label>Height % <input type="number" min="0" max="100" step="any" data-region-coordinate></label>
          <button type="button" id="show-source" class="btn">Go to image</button>
          <button type="button" id="set-region" class="btn">Apply crop</button>
          <button type="button" id="clear-region" class="btn">Use whole attribute</button>
        </div>
        <span id="detail-status" role="status"></span>
        <div class="field"><label for="detail-note">What should carry forward from this detail?</label>
          <textarea id="detail-note" rows="2"></textarea></div>
        <fieldset><legend>Preserve the current design's attributes</legend>
          <label><input type="checkbox" name="lock-attribute" value="geometry"> Layout</label>
          <label><input type="checkbox" name="lock-attribute" value="light"> Light</label>
          <label><input type="checkbox" name="lock-attribute" value="typography"> Typography</label>
        </fieldset>
      </details>
      <div class="field">
        <label for="txt-notes">Decision notes</label>
        <textarea id="txt-notes" rows="2" placeholder="e.g. CANDIDATE X holds 78% calm ground and ΔE=42 figure separation (T0, O3)."></textarea>
      </div>
      <pre class="json-out" id="json-out"></pre>
    </div>
  </section>

  <script>
    {region_script}
    (function () {{
      const readReference = setupPinupRegions();
      const IS_BLIND = {"true" if blind else "false"};
      const btnLoupe = document.getElementById("btn-loupe");
      const btnGray = document.getElementById("btn-gray");
      const btnEdge = document.getElementById("btn-edge");
      const arena = document.getElementById("arena");
      const stages = Array.from(document.querySelectorAll(".plate-stage"));

      function toggleLoupe() {{
        const on = document.body.classList.toggle("loupe-on");
        btnLoupe.classList.toggle("active", on);
        if (!on) {{
          stages.forEach((s) => s.querySelector(".loupe").classList.remove("visible"));
        }}
      }}
      function toggleGray() {{
        document.body.classList.remove("filter-edge");
        btnEdge.classList.remove("active");
        const on = document.body.classList.toggle("filter-gray");
        btnGray.classList.toggle("active", on);
      }}
      function toggleEdge() {{
        document.body.classList.remove("filter-gray");
        btnGray.classList.remove("active");
        const on = document.body.classList.toggle("filter-edge");
        btnEdge.classList.toggle("active", on);
      }}

      btnLoupe.addEventListener("click", toggleLoupe);
      btnGray.addEventListener("click", toggleGray);
      btnEdge.addEventListener("click", toggleEdge);

      document.querySelectorAll("[data-cols]").forEach((btn) => {{
        btn.addEventListener("click", () => {{
          document.querySelectorAll("[data-cols]").forEach((b) => b.classList.remove("active"));
          btn.classList.add("active");
          arena.classList.remove("cols-1", "cols-2", "cols-3");
          const c = btn.getAttribute("data-cols");
          if (c === "2") arena.classList.add("cols-2");
          if (c === "3") arena.classList.add("cols-3");
        }});
      }});

      document.addEventListener("keydown", (e) => {{
        if (e.target && (e.target.tagName === "TEXTAREA" || e.target.tagName === "SELECT" || e.target.tagName === "INPUT")) return;
        const k = e.key.toLowerCase();
        if (k === "l") toggleLoupe();
        if (k === "g") toggleGray();
        if (k === "e") toggleEdge();
      }});

      function updateLoupes(u, v, show) {{
        stages.forEach((stage) => {{
          const img = stage.querySelector(".plate-img");
          const loupe = stage.querySelector(".loupe");
          if (!show || !document.body.classList.contains("loupe-on")) {{
            loupe.classList.remove("visible");
            return;
          }}
          const rect = img.getBoundingClientRect();
          const x = u * rect.width;
          const y = v * rect.height;
          const zoom = 2.0;
          const r = 76;
          loupe.style.left = x + "px";
          loupe.style.top = y + "px";
          loupe.style.backgroundImage = 'url("' + img.src + '")';
          loupe.style.backgroundSize = (rect.width * zoom) + "px " + (rect.height * zoom) + "px";
          loupe.style.backgroundPosition = (-(x * zoom - r)) + "px " + (-(y * zoom - r)) + "px";
          loupe.classList.add("visible");
        }});
      }}

      stages.forEach((stage) => {{
        stage.addEventListener("mousemove", (e) => {{
          if (!document.body.classList.contains("loupe-on")) return;
          const img = stage.querySelector(".plate-img");
          const rect = img.getBoundingClientRect();
          const u = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
          const v = Math.max(0, Math.min(1, (e.clientY - rect.top) / rect.height));
          updateLoupes(u, v, true);
        }});
        stage.addEventListener("mouseleave", () => updateLoupes(0, 0, false));
      }});

      function buildVerdictPayload() {{
        const graft = {{}};
        const geom = document.getElementById("sel-geom").value;
        const light = document.getElementById("sel-light").value;
        const type = document.getElementById("sel-type").value;
        if (geom) graft.geometry = geom;
        if (light) graft.light = light;
        if (type) graft.typography = type;
        return {{
          mode: IS_BLIND ? "blind" : "audit",
          review_id: "{review_id}",
          {f'project_snapshot: "{project_snapshot}",' if project_snapshot else ""}
          ...readReference(),
          prefer: document.getElementById("sel-prefer").value,
          graft: graft,
          notes: document.getElementById("txt-notes").value.trim(),
        }};
      }}

      const outPre = document.getElementById("json-out");
      document.getElementById("btn-export").addEventListener("click", () => {{
        const payload = JSON.stringify(buildVerdictPayload(), null, 2);
        outPre.textContent = payload;
        outPre.classList.add("visible");
        try {{
          const blob = new Blob([payload + "\\n"], {{ type: "application/json" }});
          const url = URL.createObjectURL(blob);
          const a = document.createElement("a");
          a.href = url;
          a.download = IS_BLIND ? "blind_verdict.json" : "comp_sheet_verdict.json";
          a.click();
          setTimeout(() => URL.revokeObjectURL(url), 500);
        }} catch (_) {{}}
      }});

      document.getElementById("btn-copy").addEventListener("click", () => {{
        const payload = JSON.stringify(buildVerdictPayload(), null, 2);
        outPre.textContent = payload;
        outPre.classList.add("visible");
        if (navigator.clipboard && navigator.clipboard.writeText) {{
          navigator.clipboard.writeText(payload).catch(() => {{}});
        }}
      }});
    }})();
  </script>
</body>
</html>
"""

    out_path.write_text(html_doc, encoding="utf-8")

    return {
        "ok": True,
        "out_html": str(out_path),
        "blind": blind,
        "count": n,
        "seed": seed if blind else None,
        "answer_key": key_path_str,
    }


# ---------------------------------------------------------------------------
# 6. grade-ab (Single-case & Multi-case answer_key.json Support)
# ---------------------------------------------------------------------------


def _resolve_key_mapping(
    key: dict[str, Any],
    default_label_a: str = "specific",
    default_label_b: str = "generalized",
) -> dict[str, str]:
    mapping = key.get("mapping")
    if isinstance(mapping, dict) and "X" in mapping and "Y" in mapping:
        mx = mapping["X"]
        my = mapping["Y"]
        if isinstance(mx, dict) and isinstance(my, dict):
            cx = mx.get("candidate")
            cy = my.get("candidate")
            if cx in ("A", "B") and cy in ("A", "B") and cx != cy:
                return {"X": cx, "Y": cy}
        elif mx in ("A", "B") and my in ("A", "B") and mx != my:
            return {"X": mx, "Y": my}

    label_a = key.get("label_a", default_label_a)
    label_b = key.get("label_b", default_label_b)
    kx = key.get("X", key.get("CANDIDATE X"))
    ky = key.get("Y", key.get("CANDIDATE Y"))
    if kx == label_a and ky == label_b:
        return {"X": "A", "Y": "B"}
    if kx == label_b and ky == label_a:
        return {"X": "B", "Y": "A"}
    if kx == "A" and ky == "B":
        return {"X": "A", "Y": "B"}
    if kx == "B" and ky == "A":
        return {"X": "B", "Y": "A"}
    if kx == "baseline" and ky == "candidate":
        return {"X": "A", "Y": "B"}
    if kx == "candidate" and ky == "baseline":
        return {"X": "B", "Y": "A"}
    raise ValueError("Cannot resolve X/Y candidate mapping from answer key")


def _extract_mechanical_regression(
    metrics_a: dict[str, Any] | None,
    metrics_b: dict[str, Any] | None,
    cases: list[dict[str, Any]],
) -> bool:
    if any(bool(c.get("mechanical_regression") or c.get("regression")) for c in cases):
        return True
    if metrics_b is not None:
        if metrics_b.get("ok") is False:
            return True
        if metrics_b.get("contract_pass") is False:
            return True
        if metrics_b.get("mechanical_pass") is False:
            return True
        if metrics_a is not None:
            if metrics_b.get("errors", 0) > metrics_a.get("errors", 0):
                return True
            if metrics_b.get("pass_rate", 1.0) < metrics_a.get("pass_rate", 1.0):
                return True
    return False


def _extract_ratio(
    metrics_a: dict[str, Any] | None,
    metrics_b: dict[str, Any] | None,
    keys: tuple[str, ...],
) -> float | None:
    if not metrics_a or not metrics_b:
        return None
    val_a = None
    val_b = None
    for k in keys:
        if k in metrics_a and val_a is None:
            val_a = metrics_a[k]
        if k in metrics_b and val_b is None:
            val_b = metrics_b[k]
    if isinstance(val_a, (int, float)) and isinstance(val_b, (int, float)) and val_a > 0:
        return round(float(val_b) / float(val_a), 4)
    return None


def grade_ab(
    verdict: dict[str, Any],
    key: dict[str, Any],
    metrics_a: dict[str, Any] | None = None,
    metrics_b: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Unseal a single-case or multi-case blind A/B verdict and compute KEEP/REVERT/TUNE."""
    default_la = str(key.get("label_a", "specific"))
    default_lb = str(key.get("label_b", "generalized"))

    key_cases_map: dict[str, dict[str, Any]] = {}
    raw_key_cases = key.get("cases")
    if isinstance(raw_key_cases, dict):
        for cid, entry in raw_key_cases.items():
            if isinstance(entry, dict):
                key_cases_map[str(cid)] = entry
    elif isinstance(raw_key_cases, list):
        for entry in raw_key_cases:
            if isinstance(entry, dict) and "id" in entry:
                key_cases_map[str(entry["id"])] = entry

    has_global_slot_map = ("X" in key and "Y" in key) or isinstance(key.get("mapping"), dict)
    global_slot_map = (
        _resolve_key_mapping(key, default_la, default_lb) if has_global_slot_map else None
    )
    if global_slot_map is None and not key_cases_map:
        raise ValueError("Cannot resolve X/Y candidate mapping from answer key")

    raw_cases = verdict.get("cases")
    if raw_cases is None:
        if "prefer" not in verdict and "prefers" not in verdict:
            raise ValueError("Verdict must contain 'cases' or 'prefer'")
        single_case: dict[str, Any] = {
            "id": verdict.get("id", "case_1"),
            "kind": verdict.get("kind", "ID"),
            "prefer": verdict.get("prefer", verdict.get("prefers")),
            "bleed_a": verdict.get("bleed_a", 0),
            "bleed_b": verdict.get("bleed_b", 0),
        }
        if "prefer_swapped" in verdict or "swap_prefer" in verdict:
            single_case["prefer_swapped"] = verdict.get(
                "prefer_swapped", verdict.get("swap_prefer")
            )
        cases = [single_case]
    elif isinstance(raw_cases, dict):
        if len(raw_cases) == 0:
            raise ValueError("Verdict 'cases' must be non-empty")
        cases = [{"id": cid, **cdata} for cid, cdata in raw_cases.items()]
    else:
        if not isinstance(raw_cases, list) or len(raw_cases) == 0:
            raise ValueError("Verdict 'cases' must be a non-empty list")
        cases = raw_cases

    id_wins_a = id_wins_b = id_ties = 0
    ood_wins_a = ood_wins_b = ood_ties = 0
    ood_bleed_a = 0
    ood_bleed_b = 0
    dual_pass_cases = 0
    order_flips = 0
    unsealed_cases: list[dict[str, Any]] = []

    for idx, case in enumerate(cases):
        case_id = str(case.get("id", f"case_{idx + 1}"))
        case_key = case.get("key")
        key_entry = key_cases_map.get(case_id)

        if isinstance(case_key, dict):
            local_map = _resolve_key_mapping(case_key, default_la, default_lb)
        elif key_entry is not None:
            local_map = _resolve_key_mapping(key_entry, default_la, default_lb)
        elif global_slot_map is not None:
            local_map = global_slot_map
        else:
            raise ValueError(f"Case ID '{case_id}' not found in multi-case answer key")

        raw_pref = case.get("prefer", case.get("prefers"))
        if not isinstance(raw_pref, str):
            raise ValueError(f"Case {idx} missing 'prefer' string")
        pref_norm = raw_pref.strip().upper()
        if pref_norm == "TIE":
            mapped = "tie"
        elif pref_norm in local_map:
            mapped = local_map[pref_norm]
        else:
            raise ValueError(
                f"Invalid blind preference '{raw_pref}' in case {idx}; expected X, Y, or tie"
            )

        raw_swap = case.get("prefer_swapped", case.get("swap_prefer"))
        order_flipped: bool | None = None
        if raw_swap is not None:
            if not isinstance(raw_swap, str):
                raise ValueError(f"Case {idx} 'prefer_swapped' must be a string")
            dual_pass_cases += 1
            swap_norm = raw_swap.strip().upper()
            swapped_map = {"X": local_map["Y"], "Y": local_map["X"]}
            if swap_norm == "TIE":
                mapped_swap = "tie"
            elif swap_norm in swapped_map:
                mapped_swap = swapped_map[swap_norm]
            else:
                raise ValueError(
                    f"Invalid swapped blind preference '{raw_swap}' in case {idx}; expected X, Y, or tie"
                )
            if mapped != mapped_swap:
                mapped = "tie"
                order_flipped = True
                order_flips += 1
            else:
                order_flipped = False

        raw_kind = case.get("kind")
        if raw_kind is None and key_entry is not None:
            raw_kind = key_entry.get("kind")
        kind = str(raw_kind if raw_kind is not None else "ID").strip().upper()
        if kind not in ("ID", "OOD"):
            raise ValueError(f"Invalid case kind '{kind}'; expected ID or OOD")

        if "bleed_x" in case or "bleed_y" in case:
            bx = int(case.get("bleed_x", 0))
            by = int(case.get("bleed_y", 0))
            ba = bx if local_map["X"] == "A" else by
            bb = bx if local_map["X"] == "B" else by
        else:
            ba = int(case.get("bleed_a", 0))
            bb = int(case.get("bleed_b", 0))

        if kind == "ID":
            if mapped == "A":
                id_wins_a += 1
            elif mapped == "B":
                id_wins_b += 1
            else:
                id_ties += 1
        else:
            if mapped == "A":
                ood_wins_a += 1
            elif mapped == "B":
                ood_wins_b += 1
            else:
                ood_ties += 1
            ood_bleed_a += ba
            ood_bleed_b += bb

        unsealed_entry: dict[str, Any] = {
            "id": case_id,
            "kind": kind,
            "blind_prefer": raw_pref,
            "winner": mapped,
            "bleed_a": ba,
            "bleed_b": bb,
        }
        if raw_swap is not None:
            unsealed_entry["blind_prefer_swapped"] = raw_swap
            unsealed_entry["order_flipped"] = order_flipped
        unsealed_cases.append(unsealed_entry)

    id_cases = id_wins_a + id_wins_b + id_ties
    ood_cases = ood_wins_a + ood_wins_b + ood_ties
    id_win_rate = round(id_wins_b / id_cases, 4) if id_cases > 0 else None
    id_non_loss_rate = round((id_wins_b + id_ties) / id_cases, 4) if id_cases > 0 else None
    ood_win_rate = round(ood_wins_b / ood_cases, 4) if ood_cases > 0 else None
    ood_bleed_delta = ood_bleed_b - ood_bleed_a
    order_flip_rate = round(order_flips / dual_pass_cases, 4) if dual_pass_cases > 0 else None
    position_bias_warning = bool(
        dual_pass_cases >= 2 and order_flip_rate is not None and order_flip_rate > 0.34
    )

    mech_reg = _extract_mechanical_regression(metrics_a, metrics_b, cases)
    turn_ratio = _extract_ratio(metrics_a, metrics_b, ("turns", "mean_turns"))
    token_ratio = _extract_ratio(metrics_a, metrics_b, ("tokens", "mean_tokens"))

    total_wins_a = id_wins_a + ood_wins_a
    total_wins_b = id_wins_b + ood_wins_b

    if mech_reg or ood_bleed_delta > 0:
        decision = "REVERT"
    elif id_cases > 0 and id_wins_a > id_wins_b:
        decision = "REVERT"
    elif id_cases == 0 and ood_cases > 0 and ood_wins_a > ood_wins_b:
        decision = "REVERT"
    elif ood_cases > 0 and ood_wins_a > ood_wins_b:
        decision = "TUNE"
    elif (turn_ratio is not None and turn_ratio > 1.25) or (
        token_ratio is not None and token_ratio > 1.25
    ):
        decision = "TUNE"
    elif (id_cases > 0 and id_wins_b > id_wins_a) or (
        id_cases == 0 and ood_cases > 0 and ood_wins_b > ood_wins_a
    ):
        decision = "KEEP"
    elif id_cases > 0 and id_wins_b == id_wins_a and ood_cases > 0 and ood_wins_b > ood_wins_a:
        decision = "KEEP"
    else:
        decision = "TUNE"

    overall_winner = (
        "B" if total_wins_b > total_wins_a else ("A" if total_wins_a > total_wins_b else "tie")
    )
    ok = decision == "KEEP"

    return {
        "ok": ok,
        "decision": decision,
        "summary": {
            "total_cases": len(cases),
            "id_cases": id_cases,
            "ood_cases": ood_cases,
            "id_wins_a": id_wins_a,
            "id_wins_b": id_wins_b,
            "id_ties": id_ties,
            "id_blind_win_rate": id_win_rate,
            "id_non_loss_rate": id_non_loss_rate,
            "ood_wins_a": ood_wins_a,
            "ood_wins_b": ood_wins_b,
            "ood_ties": ood_ties,
            "ood_blind_win_rate": ood_win_rate,
            "ood_bleed_a": ood_bleed_a,
            "ood_bleed_b": ood_bleed_b,
            "ood_bleed_delta": ood_bleed_delta,
            "dual_pass_cases": dual_pass_cases,
            "order_flips": order_flips,
            "order_flip_rate": order_flip_rate,
            "position_bias_warning": position_bias_warning,
            "mechanical_regression": mech_reg,
            "turn_ratio": turn_ratio,
            "token_ratio": token_ratio,
            "overall_winner": overall_winner,
            "cases": unsealed_cases,
        },
    }


# ---------------------------------------------------------------------------
# 7. diversity-check (Portfolio Diversity & Anti-Sameness Gate)
# ---------------------------------------------------------------------------


def _collect_image_paths(inputs: Sequence[str | Path]) -> list[Path]:
    collected: list[Path] = []
    for raw in inputs:
        p = Path(raw)
        if not p.exists():
            raise FileNotFoundError(f"Path not found: {p}")
        if p.is_dir():
            dir_imgs = sorted(
                child
                for child in p.iterdir()
                if child.is_file() and child.suffix.lower() in IMAGE_EXTENSIONS
            )
            collected.extend(dir_imgs)
        elif p.is_file():
            collected.append(p)
        else:
            raise ValueError(f"Unsupported path: {p}")
    return collected


def _palette_chord_delta_e(pal_a: list[dict[str, Any]], pal_b: list[dict[str, Any]]) -> float:
    """Compute combined ground + symmetric share-weighted palette chord CIE76 ΔE."""
    if not pal_a or not pal_b:
        return 0.0
    ground_de = _delta_e76(pal_a[0]["lab"], pal_b[0]["lab"])

    def _dir_dist(src: list[dict[str, Any]], dst: list[dict[str, Any]]) -> float:
        w_sum = sum(c["share"] for c in src)
        if w_sum <= 0.0:
            return 0.0
        acc = 0.0
        for c in src:
            nearest = min(_delta_e76(c["lab"], d["lab"]) for d in dst)
            acc += c["share"] * nearest
        return acc / w_sum

    chord_de = 0.5 * (_dir_dist(pal_a, pal_b) + _dir_dist(pal_b, pal_a))
    return 0.5 * ground_de + 0.5 * chord_de


def _parse_operators_payload(payload: Any) -> list[str]:
    """Extract primary operator per prompt from flexible JSON shapes."""
    items: list[Any]
    if isinstance(payload, list):
        items = payload
    elif isinstance(payload, dict):
        if isinstance(payload.get("prompts"), list):
            items = payload["prompts"]
        elif isinstance(payload.get("operators"), list):
            items = payload["operators"]
        else:
            items = list(payload.values())
    else:
        raise ValueError("operators JSON must be a list or object")

    primaries: list[str] = []
    for item in items:
        if isinstance(item, str) and item.strip():
            primaries.append(item.strip())
        elif isinstance(item, list) and item and isinstance(item[0], str) and item[0].strip():
            primaries.append(item[0].strip())
        elif isinstance(item, dict):
            if isinstance(item.get("operator"), str) and item["operator"].strip():
                primaries.append(item["operator"].strip())
            elif isinstance(item.get("primary_operator"), str) and item["primary_operator"].strip():
                primaries.append(item["primary_operator"].strip())
            elif isinstance(item.get("operators"), list) and item["operators"]:
                first = str(item["operators"][0]).strip()
                if first:
                    primaries.append(first)
    return primaries


def diversity_check(
    paths: Sequence[str | Path],
    *,
    min_palette_de: float = 14.0,
    min_polarity_spread: float = 0.0,
    operators_data: Any = None,
) -> dict[str, Any]:
    """Evaluate portfolio perceptual diversity across palette ΔE, polarity, complexity, and operators."""
    img_paths = _collect_image_paths(paths)
    n = len(img_paths)
    if n < 2:
        raise ValueError(f"diversity-check requires at least 2 images, found {n}")

    audits = [pixel_audit(p) for p in img_paths]

    pair_records: list[tuple[float, str, str]] = []
    for i in range(n):
        for j in range(i + 1, n):
            de = _palette_chord_delta_e(
                audits[i]["dominant_palette"], audits[j]["dominant_palette"]
            )
            pair_records.append((de, audits[i]["image"], audits[j]["image"]))

    mean_pairwise_de = round(sum(r[0] for r in pair_records) / len(pair_records), 2)
    min_rec = min(pair_records, key=lambda r: r[0])
    min_pairwise_de = round(min_rec[0], 2)
    closest_pair = {"a": min_rec[1], "b": min_rec[2], "delta_e": min_pairwise_de}

    lumas = [a["mean_luma"] for a in audits]
    luma_std_portfolio = round(statistics.pstdev(lumas), 2)

    light_cnt = sum(1 for a in audits if a["recommended_polarity"] == "light")
    dark_cnt = n - light_cnt
    pol_spread = round(min(light_cnt, dark_cnt) / (n / 2.0), 4)
    polarity_balance = {
        "light": light_cnt,
        "dark": dark_cnt,
        "light_ratio": round(light_cnt / n, 4),
        "dark_ratio": round(dark_cnt / n, 4),
        "spread": pol_spread,
    }

    calms = [a["calm_ground_ratio"] for a in audits]
    entropies = [a["edge_entropy"] for a in audits]
    calm_ratio_spread = round(max(calms) - min(calms), 4)
    edge_entropy_spread = round(max(entropies) - min(entropies), 4)

    reasons: list[str] = []
    if mean_pairwise_de < min_palette_de:
        reasons.append(
            f"Palette collapse: mean_pairwise_de={mean_pairwise_de} < min_palette_de={min_palette_de}."
        )
    if min_polarity_spread > 0.0 and pol_spread < min_polarity_spread:
        reasons.append(
            f"Polarity collapse: polarity_spread={pol_spread} < min_polarity_spread={min_polarity_spread}."
        )

    operator_analysis: dict[str, Any] | None = None
    if operators_data is not None:
        primaries = _parse_operators_payload(operators_data)
        m = len(primaries)
        counts = Counter(primaries)
        entropy = 0.0
        for cnt in counts.values():
            p = cnt / m
            entropy -= p * math.log2(p)
        if counts:
            top_op, top_cnt = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[0]
            top_share = round(top_cnt / m, 4)
        else:
            top_op, top_cnt, top_share = None, 0, 0.0

        op_collapse = m >= 4 and top_share > 0.5
        if op_collapse:
            reasons.append(
                f"Operator collapse: '{top_op}' reused in {top_cnt}/{m} ({round(top_share * 100, 1)}%) prompts (> 50%)."
            )
        operator_analysis = {
            "total_prompts": m,
            "operator_counts": dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))),
            "operator_entropy": round(entropy, 4),
            "dominant_operator": top_op,
            "dominant_share": top_share,
            "operator_collapse": op_collapse,
        }

    collapse_warning = len(reasons) > 0
    return {
        "ok": not collapse_warning,
        "collapse_warning": collapse_warning,
        "reasons": reasons,
        "image_count": n,
        "mean_pairwise_de": mean_pairwise_de,
        "min_pairwise_de": min_pairwise_de,
        "closest_pair": closest_pair,
        "luma_std_across_portfolio": luma_std_portfolio,
        "polarity_balance": polarity_balance,
        "calm_ratio_spread": calm_ratio_spread,
        "edge_entropy_spread": edge_entropy_spread,
        "operator_analysis": operator_analysis,
        "images": [
            {
                "image": a["image"],
                "mean_luma": a["mean_luma"],
                "recommended_polarity": a["recommended_polarity"],
                "calm_ground_ratio": a["calm_ground_ratio"],
                "edge_entropy": a["edge_entropy"],
                "ground_hex": a["dominant_palette"][0]["hex"] if a["dominant_palette"] else None,
            }
            for a in audits
        ],
    }


# ---------------------------------------------------------------------------
# 8. ledger (Append-only JSONL + Habit Warning + Premise-Breaker + Diagnose)
# ---------------------------------------------------------------------------


def _parse_csv_list(val: Sequence[str] | str | None) -> list[str]:
    if val is None:
        return []
    if isinstance(val, str):
        return [tok.strip() for tok in val.split(",") if tok.strip()]
    return [str(tok).strip() for tok in val if str(tok).strip()]


def ledger_add(
    ledger_path: str | Path,
    rule: str,
    hypothesis: str,
    verdict: str,
    before: str | None = None,
    after: str | None = None,
    operators: Sequence[str] | str | None = None,
    palette: Sequence[str] | str | None = None,
    override: str | None = None,
    premise: str | None = None,
    delta_e: float | None = None,
) -> dict[str, Any]:
    """Append a structured look-dev entry to a JSONL visual decision ledger."""
    if verdict not in ("kept", "reverted"):
        raise ValueError(f"Invalid verdict '{verdict}'; expected 'kept' or 'reverted'")
    if not rule.strip():
        raise ValueError("Rule ID must be non-empty")

    op_list = _parse_csv_list(operators)
    raw_palette = _parse_csv_list(palette)
    norm_palette = [_rgb_to_hex(_parse_hex(h)) for h in raw_palette]

    override_clean: str | None = None
    if override is not None:
        if "=" not in override:
            raise ValueError(f"Invalid --override '{override}'; expected rule=contract")
        lhs, rhs = override.split("=", 1)
        if not lhs.strip() or not rhs.strip():
            raise ValueError(f"Invalid --override '{override}'; rule and contract must be non-empty")
        override_clean = f"{lhs.strip()}={rhs.strip()}"

    premise_clean = premise.strip() if isinstance(premise, str) and premise.strip() else None
    delta_e_clean = round(float(delta_e), 4) if delta_e is not None else None

    path = Path(ledger_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    entry: dict[str, Any] = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "rule": rule.strip(),
        "hypothesis": hypothesis,
        "verdict": verdict,
        "before": before,
        "after": after,
        "operators": op_list,
        "palette": norm_palette,
        "override": override_clean,
        "premise": premise_clean,
        "delta_e": delta_e_clean,
    }
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")

    return {
        "ok": True,
        "action": "add",
        "ledger": str(path),
        "entry": entry,
    }


def _read_ledger_entries(ledger_path: str | Path) -> list[dict[str, Any]]:
    path = Path(ledger_path)
    if not path.is_file():
        raise FileNotFoundError(f"Ledger file not found: {path}")
    entries: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for line_no, raw in enumerate(fh, start=1):
            stripped = raw.strip()
            if not stripped:
                continue
            item = json.loads(stripped)
            verdict = item.get("verdict")
            if verdict not in ("kept", "reverted"):
                raise ValueError(f"Invalid verdict '{verdict}' at line {line_no}")
            entries.append(item)
    return entries


def ledger_stats(ledger_path: str | Path) -> dict[str, Any]:
    """Compute keep/revert stats, failing rules, operator habit warning, and premise warning."""
    path = Path(ledger_path)
    entries = _read_ledger_entries(path)

    total = 0
    kept = 0
    reverted = 0
    failing_counts: Counter[str] = Counter()
    premise_fail_counts: Counter[str] = Counter()
    premise_canonical: dict[str, str] = {}
    operator_counts: Counter[str] = Counter()
    kept_primary_ops: list[str | None] = []

    for item in entries:
        verdict = item["verdict"]
        rule = str(item.get("rule", "UNKNOWN"))
        ops = item.get("operators") or []
        if isinstance(ops, str):
            ops = _parse_csv_list(ops)
        clean_ops = [str(o).strip() for o in ops if str(o).strip()]
        for op in clean_ops:
            operator_counts[op] += 1

        total += 1
        if verdict == "kept":
            kept += 1
            kept_primary_ops.append(clean_ops[0] if clean_ops else None)
        else:
            reverted += 1
            failing_counts[rule] += 1
            raw_premise = item.get("premise")
            if isinstance(raw_premise, str) and raw_premise.strip():
                p_norm = " ".join(raw_premise.strip().lower().split())
                premise_fail_counts[p_norm] += 1
                premise_canonical.setdefault(p_norm, raw_premise.strip())

    keep_rate = round(kept / total, 4) if total > 0 else 0.0
    top_failing = [
        {"rule": rule, "reverted": count}
        for rule, count in sorted(failing_counts.items(), key=lambda kv: (-kv[1], kv[0]))
    ]
    sorted_op_counts = dict(sorted(operator_counts.items(), key=lambda kv: (-kv[1], kv[0])))

    # habit_warning: True iff the last 3+ kept entries share the exact same primary operator.
    last_three = kept_primary_ops[-3:]
    habit_warning = (
        len(last_three) == 3
        and all(op is not None for op in last_three)
        and len({op.lower() for op in last_three if op is not None}) == 1
    )
    recent_operators = [op for op in kept_primary_ops if op is not None][-5:]

    # premise_warning (from pstack/principle-attack-the-premise): True iff >= 2 reverted
    # entries fail the same rule OR share the same underlying premise.
    mistake_classes = [
        {"rule": rule, "reverted": count}
        for rule, count in sorted(failing_counts.items(), key=lambda kv: (-kv[1], kv[0]))
        if count >= 2
    ]
    premise_triggers: list[dict[str, Any]] = [
        {"type": "rule", "key": mc["rule"], "reverted": mc["reverted"]}
        for mc in mistake_classes
    ]
    for p_norm, count in sorted(premise_fail_counts.items(), key=lambda kv: (-kv[1], kv[0])):
        if count >= 2:
            premise_triggers.append(
                {"type": "premise", "key": premise_canonical[p_norm], "reverted": count}
            )
    premise_warning = len(premise_triggers) > 0

    return {
        "ok": True,
        "action": "stats",
        "ledger": str(path),
        "total": total,
        "kept": kept,
        "reverted": reverted,
        "keep_rate": keep_rate,
        "top_failing_rules": top_failing,
        "mistake_classes": mistake_classes,
        "operator_counts": sorted_op_counts,
        "recent_operators": recent_operators,
        "habit_warning": habit_warning,
        "premise_warning": premise_warning,
        "premise_triggers": premise_triggers,
    }


def _recommend_enforcement_level(rule_id: str) -> tuple[str, str]:
    low = rule_id.lower()
    if low.startswith("t0") or "wcag" in low or "contrast" in low or "figure" in low:
        return (
            "L1: Grammar/Token Architecture",
            f"Make {rule_id} unrepresentable in color/surface token definitions, then gate with `contrast` or `pixel-audit`.",
        )
    if low.startswith("t1") or "calm" in low or "accent" in low or "grain" in low:
        return (
            "L2: Executable Perceptual Gate",
            f"Lock {rule_id} threshold or domain preset in `pixel-audit` and remove decorative chrome in component layout.",
        )
    if low.startswith("m50") or "parity" in low or "seek" in low or "diff" in low:
        return (
            "L3: Visual Parity / Regression Check",
            f"Add a deterministic `pixel-diff` regression gate for {rule_id} before landing edits.",
        )
    return (
        "L1: Grammar/Token Architecture",
        f"Promote recurring failure class {rule_id} from prose into token schema, layout budget, or an executable CLI gate.",
    )


def ledger_diagnose(ledger_path: str | Path) -> dict[str, Any]:
    """Mine a visual ledger for mistake classes, premise-breaker stops, habit streaks, and override fatigue."""
    path = Path(ledger_path)
    entries = _read_ledger_entries(path)
    stats = ledger_stats(path)

    override_counts: Counter[str] = Counter()
    for item in entries:
        ov = item.get("override")
        if isinstance(ov, str) and "=" in ov:
            ov_rule = ov.split("=", 1)[0].strip()
            if ov_rule:
                override_counts[ov_rule] += 1

    total = stats["total"]
    override_fatigue: list[dict[str, Any]] = []
    if total > 0:
        for ov_rule, cnt in sorted(override_counts.items(), key=lambda kv: (-kv[1], kv[0])):
            share = round(cnt / total, 4)
            if cnt >= 2 and share > 0.30:
                override_fatigue.append(
                    {
                        "rule": ov_rule,
                        "override_count": cnt,
                        "share": share,
                        "action": (
                            f"'{ov_rule}' overridden in {cnt}/{total} ({round(share * 100, 1)}%) entries; "
                            "calibrate a domain rubric preset instead of repeating ad-hoc overrides."
                        ),
                    }
                )

    escalations: list[dict[str, Any]] = []
    for mc in stats["mistake_classes"]:
        level, action = _recommend_enforcement_level(mc["rule"])
        escalations.append(
            {
                "rule": mc["rule"],
                "reverted": mc["reverted"],
                "recommended_level": level,
                "action": action,
            }
        )

    repeated_op = (
        stats["recent_operators"][-1]
        if stats["habit_warning"] and stats["recent_operators"]
        else None
    )
    action_required = bool(
        stats["premise_warning"]
        or stats["habit_warning"]
        or len(escalations) > 0
        or len(override_fatigue) > 0
    )

    return {
        "ok": not action_required,
        "action": "diagnose",
        "ledger": str(path),
        "action_required": action_required,
        "total": total,
        "keep_rate": stats["keep_rate"],
        "premise_warning": stats["premise_warning"],
        "premise_breakers": stats["premise_triggers"],
        "mistake_classes": escalations,
        "habit_alert": {
            "active": stats["habit_warning"],
            "repeated_operator": repeated_op,
            "recent_operators": stats["recent_operators"],
        },
        "override_fatigue": override_fatigue,
    }


def ledger_export_tsv(ledger_path: str | Path, out_tsv: str | Path) -> dict[str, Any]:
    """Export a dstack JSONL visual decision ledger into pstack's show-me-your-work decisions.tsv format."""
    path = Path(ledger_path)
    entries = _read_ledger_entries(path)
    out_p = Path(out_tsv)
    out_p.parent.mkdir(parents=True, exist_ok=True)

    def _clean(val: Any) -> str:
        return re.sub(r"[\t\r\n]+", " ", str(val or "")).strip()

    lines = ["ts\tphase\tdecision\twhy\tevidence\tresult"]
    for e in entries:
        ts = _clean(e.get("timestamp") or e.get("ts") or "")
        phase = _clean(e.get("rule") or "dstack")
        ops = ",".join(e.get("operators") or [])
        decision = _clean(f"{e.get('hypothesis', '')}" + (f" [{ops}]" if ops else ""))
        why = _clean(e.get("premise") or e.get("override") or "perceptual gate iteration")
        de = e.get("delta_e")
        ev_parts = [p for p in (e.get("before"), e.get("after"), f"dE={de}" if de is not None else "") if p]
        evidence = _clean(" -> ".join(str(x) for x in ev_parts) or str(path.name))
        result = _clean(e.get("verdict") or "logged")
        lines.append(f"{ts}\t{phase}\t{decision}\t{why}\t{evidence}\t{result}")

    out_p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {
        "ok": True,
        "action": "export-tsv",
        "ledger": str(path),
        "out_tsv": str(out_p),
        "rows": len(entries),
    }


# ---------------------------------------------------------------------------
# 9. pixel-diff (Perceptual Before/After Diff & Visual Parity Gate)
# ---------------------------------------------------------------------------


def _render_diff_heatmap(
    rgb_a: Image.Image,
    de_grid: list[float],
    grid_w: int,
    grid_h: int,
    de_threshold: float,
    changed_box: list[int] | None,
    out_path: Path,
) -> None:
    """Write a perceptual ΔE heatmap PNG highlighting where pixels actually moved."""
    base_gray = rgb_a.resize((grid_w, grid_h), Image.Resampling.BILINEAR).convert("L")
    gray_bytes = base_gray.tobytes()
    out_buf = bytearray(grid_w * grid_h * 3)

    for idx, de_val in enumerate(de_grid):
        off = idx * 3
        if de_val <= de_threshold:
            g = max(12, int(gray_bytes[idx] * 0.35))
            out_buf[off] = g
            out_buf[off + 1] = g
            out_buf[off + 2] = g
        else:
            t = max(0.0, min(1.0, (de_val - de_threshold) / 38.0))
            # Amber (#F59E0B) -> Vermilion (#DC2626) ramp
            r = round(245 + (220 - 245) * t)
            g = round(158 + (38 - 158) * t)
            b = round(11 + (38 - 11) * t)
            out_buf[off] = r
            out_buf[off + 1] = g
            out_buf[off + 2] = b

    heat = Image.frombytes("RGB", (grid_w, grid_h), bytes(out_buf))
    if (grid_w, grid_h) != rgb_a.size:
        heat = heat.resize(rgb_a.size, Image.Resampling.NEAREST)
    if changed_box is not None:
        draw = ImageDraw.Draw(heat)
        x0, y0, x1, y1 = changed_box
        draw.rectangle([x0, y0, max(x0, x1 - 1), max(y0, y1 - 1)], outline=(6, 182, 212), width=2)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    heat.save(out_path, format="PNG")


def pixel_diff(
    before_path: str | Path,
    after_path: str | Path,
    *,
    de_threshold: float = 2.3,
    max_mean_de: float | None = None,
    max_changed_pct: float | None = None,
    expect_change: bool = False,
    out_heatmap: str | Path | None = None,
) -> dict[str, Any]:
    """Compute perceptual CIE76 Lab diff between before and after images.

    Supports visual-parity gates (--max-mean-de 0 --max-changed-pct 0) and
    look-dev single-variable verification (--expect-change, changed_box_2d).
    """
    p_before = Path(before_path)
    p_after = Path(after_path)
    if not p_before.is_file():
        raise FileNotFoundError(f"Before image not found: {p_before}")
    if not p_after.is_file():
        raise FileNotFoundError(f"After image not found: {p_after}")

    with Image.open(p_before) as im_a:
        rgb_a = _to_rgb(im_a)
    with Image.open(p_after) as im_b:
        rgb_b = _to_rgb(im_b)

    w_a, h_a = rgb_a.size
    w_b, h_b = rgb_b.size
    if (w_a, h_a) != (w_b, h_b):
        return {
            "ok": False,
            "before": str(p_before),
            "after": str(p_after),
            "size_mismatch": True,
            "before_size": [w_a, h_a],
            "after_size": [w_b, h_b],
            "violations": [
                {
                    "rule": "T0-parity-dimensions",
                    "message": f"Image dimensions differ: before={w_a}x{h_a} vs after={w_b}x{h_b}.",
                }
            ],
        }

    exact_diff = ImageChops.difference(rgb_a, rgb_b)
    exact_bbox = exact_diff.getbbox()
    heatmap_str: str | None = None

    if exact_bbox is None:
        mean_de = 0.0
        p95_de = 0.0
        max_de = 0.0
        changed_ratio = 0.0
        changed_box: list[int] | None = None
        did_work_happen = False
        if out_heatmap is not None:
            hp = Path(out_heatmap)
            _render_diff_heatmap(rgb_a, [0.0] * (min(w_a, 64) * min(h_a, 64)), min(w_a, 64), min(h_a, 64), de_threshold, None, hp)
            heatmap_str = str(hp)
    else:
        work_a = rgb_a.copy()
        work_b = rgb_b.copy()
        if max(w_a, h_a) > 256:
            work_a.thumbnail((256, 256), Image.Resampling.BILINEAR)
            work_b.thumbnail((256, 256), Image.Resampling.BILINEAR)
        gw, gh = work_a.size
        raw_a = work_a.tobytes()
        raw_b = work_b.tobytes()

        lab_cache: dict[tuple[int, int, int], tuple[float, float, float]] = {}

        def _cached_lab(r: int, g: int, b: int) -> tuple[float, float, float]:
            key = (r >> 1, g >> 1, b >> 1)
            val = lab_cache.get(key)
            if val is None:
                val = _rgb_to_lab((r, g, b))
                lab_cache[key] = val
            return val

        de_vals: list[float] = []
        changed_cnt = 0
        min_x = gw
        min_y = gh
        max_x = -1
        max_y = -1

        for y in range(gh):
            row_off = y * gw * 3
            for x in range(gw):
                off = row_off + x * 3
                ra, ga, ba = raw_a[off], raw_a[off + 1], raw_a[off + 2]
                rb, gb, bb = raw_b[off], raw_b[off + 1], raw_b[off + 2]
                if ra == rb and ga == gb and ba == bb:
                    de = 0.0
                else:
                    de = _delta_e76(_cached_lab(ra, ga, ba), _cached_lab(rb, gb, bb))
                de_vals.append(de)
                if de > de_threshold:
                    changed_cnt += 1
                    if x < min_x:
                        min_x = x
                    if y < min_y:
                        min_y = y
                    if x > max_x:
                        max_x = x
                    if y > max_y:
                        max_y = y

        total_px = gw * gh
        mean_de = round(sum(de_vals) / total_px, 4) if total_px > 0 else 0.0
        sorted_des = sorted(de_vals)
        p95_de = (
            round(sorted_des[min(total_px - 1, int(0.95 * total_px))], 4)
            if total_px > 0
            else 0.0
        )
        max_de = round(sorted_des[-1], 4) if total_px > 0 else 0.0
        changed_ratio = round(changed_cnt / total_px, 4) if total_px > 0 else 0.0
        did_work_happen = changed_cnt > 0 or max_de > 0.0

        if max_x >= 0 and max_y >= 0:
            sx = w_a / gw
            sy = h_a / gh
            changed_box = [
                max(0, math.floor(min_x * sx)),
                max(0, math.floor(min_y * sy)),
                min(w_a, math.ceil((max_x + 1) * sx)),
                min(h_a, math.ceil((max_y + 1) * sy)),
            ]
        else:
            changed_box = list(exact_bbox)

        if out_heatmap is not None:
            hp = Path(out_heatmap)
            _render_diff_heatmap(rgb_a, de_vals, gw, gh, de_threshold, changed_box, hp)
            heatmap_str = str(hp)

    changed_pct = round(changed_ratio * 100.0, 2)
    violations: list[dict[str, Any]] = []
    if expect_change and not did_work_happen:
        violations.append(
            {
                "rule": "T0-work-happened",
                "measured": 0.0,
                "threshold": "> 0",
                "message": "No-op render: zero pixels changed between before and after images.",
            }
        )
    if max_mean_de is not None and mean_de > max_mean_de:
        violations.append(
            {
                "rule": "T0-max-mean-de",
                "measured": mean_de,
                "threshold": max_mean_de,
                "message": f"mean_delta_e={mean_de} > max_mean_de={max_mean_de}.",
            }
        )
    if max_changed_pct is not None and changed_pct > max_changed_pct:
        violations.append(
            {
                "rule": "T0-max-changed-pct",
                "measured": changed_pct,
                "threshold": max_changed_pct,
                "message": f"changed_pixel_pct={changed_pct}% > max_changed_pct={max_changed_pct}%.",
            }
        )

    return {
        "ok": len(violations) == 0,
        "before": str(p_before),
        "after": str(p_after),
        "size_mismatch": False,
        "width": w_a,
        "height": h_a,
        "de_threshold": de_threshold,
        "mean_delta_e": mean_de,
        "p95_delta_e": p95_de,
        "max_delta_e": max_de,
        "changed_pixel_ratio": changed_ratio,
        "changed_pixel_pct": changed_pct,
        "changed_box_2d": changed_box,
        "did_work_happen": did_work_happen,
        "heatmap": heatmap_str,
        "violations": violations,
    }


# ---------------------------------------------------------------------------
# 10. blind-lint (Blinding & Contamination Leak Scanner)
# ---------------------------------------------------------------------------


def _compile_term_regex(terms: Sequence[str]) -> re.Pattern[str] | None:
    cleaned = [t.strip() for t in terms if t and t.strip()]
    if not cleaned:
        return None
    parts = []
    for t in cleaned:
        esc = re.escape(t)
        if re.match(r"^[A-Za-z0-9]", t):
            esc = r"(?<![A-Za-z0-9])" + esc
        if re.search(r"[A-Za-z0-9]$", t):
            esc = esc + r"(?![A-Za-z0-9])"
        parts.append(esc)
    return re.compile("(" + "|".join(parts) + ")", re.IGNORECASE)


def _scan_text_for_leaks(
    source_name: str,
    raw_text: str,
    mode: str,
    patterns: list[tuple[str, re.Pattern[str]]],
) -> list[dict[str, Any]]:
    sanitized = _DATA_URI_RE.sub("data:image/stripped", raw_text)
    leaks: list[dict[str, Any]] = []
    for line_no, line in enumerate(sanitized.splitlines(), start=1):
        for kind, pat in patterns:
            hits = pat.findall(line)
            if hits:
                seen: list[str] = []
                for h in hits:
                    tok = h if isinstance(h, str) else h[0]
                    low = tok.lower()
                    if low not in seen:
                        seen.append(low)
                leaks.append(
                    {
                        "source": source_name,
                        "line": line_no,
                        "kind": kind,
                        "matches": seen,
                        "snippet": line.strip()[:140],
                    }
                )
    return leaks


def blind_lint(
    target_path: str | Path | None = None,
    *,
    text: str | None = None,
    mode: str = "candidate",
    forbidden_terms: Sequence[str] | str | None = None,
) -> dict[str, Any]:
    """Scan prompts, files, or directories for blinding leaks and contamination cues."""
    if mode not in ("candidate", "judge"):
        raise ValueError(f"Invalid mode '{mode}'; expected 'candidate' or 'judge'")
    if target_path is not None and text is not None:
        raise ValueError("Provide either <path> or --text, not both.")
    if target_path is None and text is None:
        raise ValueError("Must provide either <path> or --text.")

    patterns: list[tuple[str, re.Pattern[str]]] = []
    if mode == "candidate":
        p_meta = _compile_term_regex(BLIND_CANDIDATE_LEAK_TERMS)
        p_chain = _compile_term_regex(BLIND_CHAIN_CUES)
        if p_meta is not None:
            patterns.append(("meta_eval_term", p_meta))
        if p_chain is not None:
            patterns.append(("chain_eliciting_cue", p_chain))
    else:
        p_model = _compile_term_regex(BLIND_JUDGE_MODEL_TERMS)
        p_var = _compile_term_regex(BLIND_JUDGE_VARIANT_TERMS)
        if p_model is not None:
            patterns.append(("model_name_leak", p_model))
        if p_var is not None:
            patterns.append(("variant_label_leak", p_var))

    extra_terms = _parse_csv_list(forbidden_terms)
    p_custom = _compile_term_regex(extra_terms)
    if p_custom is not None:
        patterns.append(("forbidden_term", p_custom))

    leaks: list[dict[str, Any]] = []
    scanned_files = 0

    if text is not None:
        scanned_files = 1
        leaks.extend(_scan_text_for_leaks("<inline>", text, mode, patterns))
    else:
        assert target_path is not None
        root = Path(target_path)
        if not root.exists():
            raise FileNotFoundError(f"Target path not found: {root}")
        if root.is_file():
            scanned_files = 1
            for kind, pat in patterns:
                hits = pat.findall(root.name)
                if hits:
                    leaks.append(
                        {
                            "source": str(root),
                            "line": 0,
                            "kind": f"filename:{kind}",
                            "matches": sorted({(h if isinstance(h, str) else h[0]).lower() for h in hits}),
                            "snippet": root.name,
                        }
                    )
            if root.suffix.lower() in TEXT_SCAN_EXTENSIONS or root.suffix == "":
                content = root.read_text(encoding="utf-8", errors="replace")
                leaks.extend(_scan_text_for_leaks(str(root), content, mode, patterns))
        elif root.is_dir():
            for child in sorted(root.rglob("*")):
                rel = str(child.relative_to(root))
                for kind, pat in patterns:
                    hits = pat.findall(rel)
                    if hits:
                        leaks.append(
                            {
                                "source": rel,
                                "line": 0,
                                "kind": f"path:{kind}",
                                "matches": sorted(
                                    {(h if isinstance(h, str) else h[0]).lower() for h in hits}
                                ),
                                "snippet": rel,
                            }
                        )
                if child.is_file() and (
                    child.suffix.lower() in TEXT_SCAN_EXTENSIONS or child.suffix == ""
                ):
                    scanned_files += 1
                    content = child.read_text(encoding="utf-8", errors="replace")
                    leaks.extend(_scan_text_for_leaks(rel, content, mode, patterns))
        else:
            raise ValueError(f"Unsupported target path: {root}")

    return {
        "ok": len(leaks) == 0,
        "mode": mode,
        "scanned_files": scanned_files,
        "leak_count": len(leaks),
        "leaks": leaks,
    }


# ---------------------------------------------------------------------------
# 11. crop-cell (Single-Cell Visual-Truth Anchor & 3x3 Sheet Splitter)
# ---------------------------------------------------------------------------


def _auto_trim_white_border(img: Image.Image, threshold: int = 248) -> Image.Image:
    """Trim pure/near-white gutter margins around a cropped cell without clipping dark art."""
    gray = img.convert("L")
    w, h = gray.size
    px = gray.tobytes()

    def _row_non_white(y: int) -> bool:
        off = y * w
        return any(v < threshold for v in px[off : off + w])

    def _col_non_white(x: int) -> bool:
        return any(px[y * w + x] < threshold for y in range(h))

    top = 0
    while top < h - 1 and not _row_non_white(top):
        top += 1
    bottom = h - 1
    while bottom > top and not _row_non_white(bottom):
        bottom -= 1
    left = 0
    while left < w - 1 and not _col_non_white(left):
        left += 1
    right = w - 1
    while right > left and not _col_non_white(right):
        right -= 1

    # Guard against collapsing an intentionally pure-white frame
    new_w = right - left + 1
    new_h = bottom - top + 1
    if new_w < max(16, w // 3) or new_h < max(16, h // 3):
        return img
    return img.crop((left, top, right + 1, bottom + 1))


def crop_cell(
    sheet_path: str | Path,
    *,
    rows: int = 3,
    cols: int = 3,
    cell: int | None = None,
    split_all: bool = False,
    out_path: str | Path | None = None,
    out_dir: str | Path | None = None,
    trim_margin: float = 0.04,
    trim_bottom: float = 0.12,
    auto_trim: bool = True,
    grayscale: bool = False,
) -> dict[str, Any]:
    """Extract one cell (1..rows*cols) or split all cells from a contact sheet cleanly."""
    if rows < 1 or cols < 1:
        raise ValueError("rows and cols must be >= 1")
    if split_all and cell is not None:
        raise ValueError("Specify either --cell N or --split-all, not both.")
    if not split_all and cell is None:
        raise ValueError("Must specify either --cell N or --split-all.")
    total_cells = rows * cols
    if cell is not None and (cell < 1 or cell > total_cells):
        raise ValueError(f"cell must be between 1 and {total_cells}, got {cell}")
    if not (0.0 <= trim_margin < 0.4):
        raise ValueError("trim_margin must be in [0.0, 0.4)")
    if not (0.0 <= trim_bottom < 0.45):
        raise ValueError("trim_bottom must be in [0.0, 0.45)")

    src = Path(sheet_path)
    if not src.is_file():
        raise FileNotFoundError(f"Contact sheet image not found: {src}")

    with Image.open(src) as im:
        rgb = _to_rgb(im)
    sw, sh = rgb.size
    cw = sw / cols
    ch = sh / rows

    def _extract_one(idx_1based: int) -> Image.Image:
        r_idx = (idx_1based - 1) // cols
        c_idx = (idx_1based - 1) % cols
        x0 = round(c_idx * cw + cw * trim_margin)
        y0 = round(r_idx * ch + ch * trim_margin)
        x1 = round((c_idx + 1) * cw - cw * trim_margin)
        y1 = round((r_idx + 1) * ch - ch * trim_bottom)
        if x1 <= x0 + 4 or y1 <= y0 + 4:
            raise ValueError("Trim margins collapsed cell dimensions")
        tile = rgb.crop((x0, y0, x1, y1))
        if auto_trim:
            tile = _auto_trim_white_border(tile)
        if grayscale:
            tile = tile.convert("L").convert("RGB")
        return tile

    if split_all:
        if out_dir is None:
            raise ValueError("--split-all requires --out-dir")
        dest_dir = Path(out_dir)
        dest_dir.mkdir(parents=True, exist_ok=True)
        outputs: list[dict[str, Any]] = []
        for idx in range(1, total_cells + 1):
            tile = _extract_one(idx)
            dest = dest_dir / f"cell_{idx:02d}.png"
            tile.save(dest, format="PNG")
            outputs.append(
                {
                    "cell": idx,
                    "path": str(dest),
                    "width": tile.width,
                    "height": tile.height,
                }
            )
        return {
            "ok": True,
            "mode": "split-all",
            "sheet": str(src),
            "rows": rows,
            "cols": cols,
            "count": len(outputs),
            "grayscale": grayscale,
            "outputs": outputs,
        }

    assert cell is not None
    if out_path is None:
        raise ValueError("--cell requires --out")
    dest_file = Path(out_path)
    dest_file.parent.mkdir(parents=True, exist_ok=True)
    tile = _extract_one(cell)
    tile.save(dest_file, format="PNG")
    return {
        "ok": True,
        "mode": "single-cell",
        "sheet": str(src),
        "cell": cell,
        "rows": rows,
        "cols": cols,
        "width": tile.width,
        "height": tile.height,
        "grayscale": grayscale,
        "output": str(dest_file),
    }


# ---------------------------------------------------------------------------
# 12. safe-zone (Deterministic Aspect Ratio & Safe-Zone Overlay Preview)
# ---------------------------------------------------------------------------


def _parse_aspect_ratio(spec: str) -> tuple[float, str]:
    cleaned = spec.strip()
    if ":" in cleaned:
        lhs, rhs = cleaned.split(":", 1)
        w_part = float(lhs.strip())
        h_part = float(rhs.strip())
        if w_part <= 0 or h_part <= 0:
            raise ValueError(f"Aspect ratio must be positive: '{spec}'")
        return w_part / h_part, f"{lhs.strip()}:{rhs.strip()}"
    val = float(cleaned)
    if val <= 0:
        raise ValueError(f"Aspect ratio must be positive: '{spec}'")
    return val, cleaned


def safe_zone(
    image_path: str | Path,
    *,
    ratio: str = "3:4",
    tolerance: float = 0.03,
    margin_pct: float = 6.0,
    top_band_pct: float = 0.0,
    bottom_band_pct: float = 0.0,
    out_overlay: str | Path | None = None,
) -> dict[str, Any]:
    """Validate exact aspect-ratio geometry and optionally render deterministic safe-zone overlay PNG."""
    path = Path(image_path)
    if not path.is_file():
        raise FileNotFoundError(f"Image not found: {path}")
    target_ratio, ratio_label = _parse_aspect_ratio(ratio)
    if tolerance < 0.0:
        raise ValueError("tolerance must be >= 0")
    if not (0.0 <= margin_pct < 45.0):
        raise ValueError("margin_pct must be in [0, 45)")
    if not (0.0 <= top_band_pct <= 50.0) or not (0.0 <= bottom_band_pct <= 50.0):
        raise ValueError("top_band_pct and bottom_band_pct must be in [0, 50]")

    with Image.open(path) as im:
        rgb = _to_rgb(im)
    w, h = rgb.size
    actual_ratio = w / h if h > 0 else 0.0
    rel_err = abs(actual_ratio - target_ratio) / target_ratio if target_ratio > 0 else 1.0
    ratio_pass = rel_err <= tolerance

    mx = round(w * (margin_pct / 100.0))
    my = round(h * (margin_pct / 100.0))
    top_h = round(h * (top_band_pct / 100.0))
    bot_h = round(h * (bottom_band_pct / 100.0))

    safe_box = [mx, max(my, top_h), w - mx, h - max(my, bot_h)]
    top_box = [0, 0, w, top_h] if top_h > 0 else None
    bottom_box = [0, h - bot_h, w, h] if bot_h > 0 else None

    overlay_str: str | None = None
    if out_overlay is not None:
        base_rgba = rgb.convert("RGBA")
        guide = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(guide)
        if top_box is not None:
            draw.rectangle(top_box, fill=(245, 158, 11, 72))
            draw.line([(0, top_h), (w, top_h)], fill=(245, 158, 11, 220), width=2)
        if bottom_box is not None:
            draw.rectangle(bottom_box, fill=(245, 158, 11, 72))
            draw.line([(0, h - bot_h), (w, h - bot_h)], fill=(245, 158, 11, 220), width=2)
        # Rule-of-thirds subtle guides
        for k in (1, 2):
            tx = round(w * k / 3.0)
            ty = round(h * k / 3.0)
            draw.line([(tx, 0), (tx, h)], fill=(255, 255, 255, 95), width=1)
            draw.line([(0, ty), (w, ty)], fill=(255, 255, 255, 95), width=1)
        # Safe-zone cyan frame
        draw.rectangle(
            [safe_box[0], safe_box[1], max(safe_box[0], safe_box[2] - 1), max(safe_box[1], safe_box[3] - 1)],
            outline=(6, 182, 212, 235),
            width=3,
        )
        composited = Image.alpha_composite(base_rgba, guide).convert("RGB")
        ov_path = Path(out_overlay)
        ov_path.parent.mkdir(parents=True, exist_ok=True)
        composited.save(ov_path, format="PNG")
        overlay_str = str(ov_path)

    violations: list[dict[str, Any]] = []
    if not ratio_pass:
        violations.append(
            {
                "tier": "T0",
                "rule": "T0-aspect-ratio",
                "measured": round(actual_ratio, 4),
                "threshold": round(target_ratio, 4),
                "message": (
                    f"Aspect ratio {w}x{h} ({round(actual_ratio, 4)}) deviates "
                    f"{round(rel_err * 100.0, 2)}% from target {ratio_label} "
                    f"({round(target_ratio, 4)}; tolerance {round(tolerance * 100.0, 2)}%)."
                ),
            }
        )

    return {
        "ok": ratio_pass,
        "image": str(path),
        "width": w,
        "height": h,
        "target_ratio_label": ratio_label,
        "target_ratio": round(target_ratio, 4),
        "actual_ratio": round(actual_ratio, 4),
        "ratio_error_pct": round(rel_err * 100.0, 2),
        "safe_box_2d": safe_box,
        "top_band_box_2d": top_box,
        "bottom_band_box_2d": bottom_box,
        "overlay": overlay_str,
        "violations": violations,
    }


# ---------------------------------------------------------------------------
# 13. collide (Polar-Opposite Combinatorial Aesthetic Engine)
# ---------------------------------------------------------------------------

_COLLIDE_ARCHETYPES: tuple[dict[str, Any], ...] = (
    {
        "id": "z_sandwich_gel_dyad",
        "polarity": "dark",
        "preset": "chromatic-poster",
        "polar_tension": "Classical Hairline Didone × Dual-Gel Studio Flash",
        "surface_tension": "hyper-tactile-macro-on-jet-black",
        "z_depth": "3-plane-z-sandwich",
        "scale_polarity": "edge-bleed-monumental-15to1",
        "chromatic_mode": "jet-black #000000 + vermilion #FF4D1A + cobalt-rim #2A4BFF (diegetic light-to-type)",
        "type_temperament": "condensed high-contrast Didone serif bleeding off top edge + tiny right-margin micro-copy",
        "primary_skeleton": "A: Subject-Led Extreme Close-Up",
        "auxiliary_operator": "B: Type-Behind-Subject Z-Sandwich",
        "operators": ["z-sandwich", "dual-gel-dyad", "didone-bleed"],
    },
    {
        "id": "flat_disc_macro_break",
        "polarity": "dark",
        "preset": "chromatic-poster",
        "polar_tension": "100% Flat Screenprint Ink × Hyper-Real Macro Detail",
        "surface_tension": "flat-vector-disc-x-macro-photo",
        "z_depth": "graphic-disc-plane-break",
        "scale_polarity": "edge-bleed-monumental-15to1",
        "chromatic_mode": "matte black #070707 + flat crimson disc #C60A03 + electric yellow #F7F806",
        "type_temperament": "giant stacked bold condensed grotesque column on left + tiny wide-tracked white bottom-right label",
        "primary_skeleton": "D: Flat Geometric Disc Field",
        "auxiliary_operator": "A: Foreground Subject Breaking Disc Boundary",
        "operators": ["flat-disc-break", "chromatic-dyad", "grotesque-stack"],
    },
    {
        "id": "mist_void_whisper",
        "polarity": "light",
        "preset": "minimal",
        "polar_tension": "80% Calm Fog Void × Razor Vertical Vermilion Serif",
        "surface_tension": "cotton-rag-paper-x-atmospheric-mist",
        "z_depth": "2d-swiss-asymmetry",
        "scale_polarity": "whisper-void-80pct",
        "chromatic_mode": "pale mist rag #EAEAE6 (80% calm) + charcoal ink #1E1D1B + <2% vermilion #D83124",
        "type_temperament": "rotated 90deg clockwise vertical vermilion serif on upper left + thin vertical rule",
        "primary_skeleton": "C: Vast Negative-Space Horizon",
        "auxiliary_operator": "B: Vertical Rotated Masthead",
        "operators": ["mist-void", "vertical-didone", "micro-scale-figure"],
    },
    {
        "id": "brutalist_bw_acid_slice",
        "polarity": "dark",
        "preset": "chromatic-poster",
        "polar_tension": "Raw Monochrome Concrete × Acid-Lime Industrial Type",
        "surface_tension": "monochrome-grain-x-neon-ink",
        "z_depth": "edge-locked-type-slab",
        "scale_polarity": "extreme-macro-crop",
        "chromatic_mode": "high-contrast B&W #0A0A0A/#E6E6E6 + single acid-lime #C8FF1A slab",
        "type_temperament": "colossal vertical sans-serif cropping flush along right edge",
        "primary_skeleton": "B: Colossal Edge-Cropped Type",
        "auxiliary_operator": "C: Hard Architectural Shadow Crop",
        "operators": ["brutalist-bw", "acid-lime-type", "macro-architecture"],
    },
    {
        "id": "cyanotype_archival_plate",
        "polarity": "light",
        "preset": "editorial",
        "polar_tension": "19th-c Prussian Cyanotype × Swiss Typographic Precision",
        "surface_tension": "handmade-rag-paper-x-prussian-blueprint",
        "z_depth": "flat-museum-plate",
        "scale_polarity": "centered-specimen-margin",
        "chromatic_mode": "warm cotton rag #F3EFE6 + Prussian indigo #143B6B (monochrome tint)",
        "type_temperament": "crisp spaced uppercase sans-serif header + clean specimen plate number",
        "primary_skeleton": "D: Isolated Museum Specimen",
        "auxiliary_operator": "B: Archival Swiss Header",
        "operators": ["cyanotype-rag", "specimen-plate", "monochrome-indigo"],
    },
    {
        "id": "diagonal_razor_cut",
        "polarity": "dark",
        "preset": "editorial",
        "polar_tension": "Turbulent Organic Texture × Surgical White Diagonal Void",
        "surface_tension": "dynamic-photo-x-razor-vector-wedge",
        "z_depth": "diagonal-razor-slice",
        "scale_polarity": "full-bleed-vs-sliver",
        "chromatic_mode": "deep ocean teal #0B3C49 + pure paper white #F8F7F3 razor wedge + obsidian ink #111111",
        "type_temperament": "refined italic serif centered cleanly inside the diagonal white slice",
        "primary_skeleton": "C: Diagonal Kinetic Split",
        "auxiliary_operator": "D: Negative-Space Paper Wedge",
        "operators": ["diagonal-slice", "italic-wedge", "teal-white-cut"],
    },
    {
        "id": "torn_collage_vermilion_dot",
        "polarity": "light",
        "preset": "editorial",
        "polar_tension": "Torn Raw Kraft Paper × Geometric Constructivist Circle",
        "surface_tension": "ripped-kraft-x-archival-bw-photo",
        "z_depth": "layered-paper-tear",
        "scale_polarity": "collage-rift-reveal",
        "chromatic_mode": "warm kraft #D4BC9C + crisp B&W photo insert + single flat vermilion disc #E6391F",
        "type_temperament": "stacked heavy black grotesque letters anchored along the right kraft margin",
        "primary_skeleton": "D: Torn-Paper Reveal",
        "auxiliary_operator": "B: Stacked Grotesque Column",
        "operators": ["torn-kraft", "constructivist-dot", "bw-insert"],
    },
    {
        "id": "terracotta_horizon_slot",
        "polarity": "light",
        "preset": "editorial",
        "polar_tension": "Matte Earth-Pigment Monolith × Narrow Cinematic Letterbox",
        "surface_tension": "terracotta-fiber-paper-x-crisp-photo-slot",
        "z_depth": "recessed-letterbox-window",
        "scale_polarity": "narrow-horizon-strip",
        "chromatic_mode": "warm terracotta rag #B35838 + cream serif ink #F6EFE2 + muted photographic window",
        "type_temperament": "wide-tracked classical serif centered below the letterbox strip",
        "primary_skeleton": "C: Narrow Horizontal Aperture",
        "auxiliary_operator": "D: Monochromatic Pigment Frame",
        "operators": ["terracotta-rag", "letterbox-slot", "tracked-serif"],
    },
    {
        "id": "cobalt_amber_nocturne_box",
        "polarity": "dark",
        "preset": "chromatic-poster",
        "polar_tension": "Deep Klein Cobalt Field × Tiny Warm Incandescent Core",
        "surface_tension": "flat-cobalt-matte-x-luminous-core",
        "z_depth": "centered-floating-window",
        "scale_polarity": "vast-field-vs-jewel-center",
        "chromatic_mode": "deep Klein blue #12347A (75% field) + warm amber glow #FF9E1B center + crisp white #FFFFFF",
        "type_temperament": "wide-tracked geometric uppercase sans-serif floating cleanly above the center jewel frame",
        "primary_skeleton": "D: Jewel-in-Field Aperture",
        "auxiliary_operator": "C: Warm-vs-Cool Luminance Core",
        "operators": ["klein-field", "amber-jewel", "tracked-grotesque"],
    },
    {
        "id": "swiss_black_square_object",
        "polarity": "light",
        "preset": "minimal",
        "polar_tension": "Suprematist Black Square × Organic Tactile Silhouette",
        "surface_tension": "matte-ivory-paper-x-pure-ink-square",
        "z_depth": "foreground-overlap-on-geometry",
        "scale_polarity": "balanced-museum-asymmetry",
        "chromatic_mode": "warm ivory #F1ECE1 + pure matte black #111111 square + one natural material accent",
        "type_temperament": "clean classical serif anchored at bottom margin with wide negative space",
        "primary_skeleton": "D: Geometric Counter-Block",
        "auxiliary_operator": "A: Tactile Subject Crossing Block Edge",
        "operators": ["suprematist-square", "ivory-rag", "museum-serif"],
    },
    {
        "id": "nocturnal_crimson_beam",
        "polarity": "dark",
        "preset": "chromatic-poster",
        "polar_tension": "90% Pitch-Black Darkness × Single Horizontal Laser Beam",
        "surface_tension": "velvet-black-void-x-volumetric-light",
        "z_depth": "atmospheric-depth-fog",
        "scale_polarity": "whisper-void-80pct",
        "chromatic_mode": "obsidian #050506 (85%) + crimson volumetric beam #E51A2E + hairline silver #D8DCE0",
        "type_temperament": "ultra-thin wide-tracked silver sans-serif floating in the upper dark void",
        "primary_skeleton": "C: Chiaroscuro Light Axis",
        "auxiliary_operator": "B: Whisper Upper Credit Line",
        "operators": ["chiaroscuro-void", "crimson-beam", "silver-hairline"],
    },
    {
        "id": "klein_disc_acid_raptor",
        "polarity": "dark",
        "preset": "chromatic-poster",
        "polar_tension": "Matte Cobalt Disc × Acid-Lime Brutalist Stack",
        "surface_tension": "flat-vector-disc-x-macro-photo",
        "z_depth": "graphic-disc-plane-break",
        "scale_polarity": "edge-bleed-monumental-15to1",
        "chromatic_mode": "jet black #060607 + flat Klein blue disc #1246D6 + acid-lime #E6FF1A",
        "type_temperament": "giant stacked acid-lime grotesque column on left edge + crisp white tracked micro-label",
        "primary_skeleton": "D: Flat Geometric Disc Field",
        "auxiliary_operator": "B: Edge-Bleed Vertical Column",
        "operators": ["klein-disc", "acid-lime-stack", "flat-x-macro"],
    },
)

_WORLD_COLLIDE_ARCHETYPES: tuple[dict[str, Any], ...] = (
    {
        "id": "beadwork_industrial_plinth",
        "polarity": "light",
        "preset": "atelier-world",
        "polar_tension": "Artisan Glass Seed-Beadwork × Precision Industrial Machine",
        "surface_tension": "seed-beadwork-brass-x-sunlit-limewash",
        "z_depth": "plinth-side-profile-stage",
        "scale_polarity": "cropped-atelier-profile",
        "chromatic_mode": "sunlit dusty-blue limewash #9EA4AB + deep lapis #1A1F33 + coral cabochon #C94A29 + brushed brass",
        "type_temperament": "none (wordless plate)",
        "lighting_grammar": "hard 45-degree natural Mediterranean sunlight casting razor-sharp dark cast shadow",
        "camera_optics": "90mm macro lens at f/11 deep focus, subtle 35mm film grain, zero bokeh",
        "primary_skeleton": "D: Industrial Profile Grafted with Heritage Craft",
        "auxiliary_operator": "A: Coral Dial & Brass Accent Anchor",
        "operators": ["beadwork-graft", "hard-daylight", "plinth-profile"],
    },
    {
        "id": "burlwood_sculptural_still_life",
        "polarity": "dark",
        "preset": "atelier-world",
        "polar_tension": "Carved Burlwood Pedestal × Beaded Sunburst Geometry",
        "surface_tension": "gloss-walnut-burl-x-matte-mineral-wall",
        "z_depth": "layered-pedestal-still-life",
        "scale_polarity": "foreground-object-against-totem",
        "chromatic_mode": "slate Prussian plaster #536D89 + honey walnut burl #814020 + cobalt/coral radiating beadwork",
        "type_temperament": "none (wordless plate)",
        "lighting_grammar": "crisp directional side-sunlight raking across ribbed ceramic and burlwood grain",
        "camera_optics": "80mm medium-format still life at f/11, crisp shadow edge on textured plaster",
        "primary_skeleton": "A: Tabletop Object + Sculptural Background Totem",
        "auxiliary_operator": "D: Radial Sunburst Motif",
        "operators": ["burlwood-pedestal", "radial-inlay", "raking-sunlight"],
    },
    {
        "id": "flatlay_craft_grid_cobalt",
        "polarity": "dark",
        "preset": "atelier-world",
        "polar_tension": "Repeated Ornate Craft Vessels × Uniform Mineral Cobalt Field",
        "surface_tension": "all-over-floral-beadwork-x-matte-indigo-felt",
        "z_depth": "isometric-tabletop-grid",
        "scale_polarity": "multi-vessel-color-study",
        "chromatic_mode": "cobalt slate ground #395182 + brass finials + alternating crimson, moss, periwinkle & obsidian craft skins",
        "type_temperament": "none (wordless plate)",
        "lighting_grammar": "unapologetic high-angle direct noon sunlight throwing crisp parallel dark shadows",
        "camera_optics": "elevated 50mm three-quarter studio view at f/11 edge-to-edge sharpness",
        "primary_skeleton": "D: Isometric Multi-Colorway Grid",
        "auxiliary_operator": "C: Hard Parallel Cast Shadows",
        "operators": ["isometric-flatlay", "craft-colorway-study", "hard-cast-shadow"],
    },
    {
        "id": "canyon_plaster_modernist_rug",
        "polarity": "light",
        "preset": "atelier-world",
        "polar_tension": "Tubular Bauhaus Chrome × Carved Rock & Persian Kilim",
        "surface_tension": "polished-chrome-x-limewash-arch-x-woven-rug",
        "z_depth": "architectural-threshold-canyon",
        "scale_polarity": "human-scale-chair-in-geology",
        "chromatic_mode": "warm limestone plaster #A1A2A0 + denim upholstery #547690 + crimson/ochre woven Persian rug + clear sky",
        "type_temperament": "none (wordless plate)",
        "lighting_grammar": "hard overhead desert sun carving crisp shadows across white limewash wall and rock",
        "camera_optics": "50mm architectural side-profile at f/11, natural daylight exposure, 35mm film tooth",
        "primary_skeleton": "C: Geological Arch Framing Design Object",
        "auxiliary_operator": "A: Side-Profile Cantilever",
        "operators": ["canyon-arch", "bauhaus-vs-kilim", "desert-sun"],
    },
    {
        "id": "coastal_concrete_inlay_horizon",
        "polarity": "dark",
        "preset": "atelier-world",
        "polar_tension": "Fractured Aggregate Concrete × Gold & Cobalt Cloud Embroidery",
        "surface_tension": "raw-concrete-fracture-x-silk-cloud-mosaic",
        "z_depth": "ruin-monolith-over-horizon",
        "scale_polarity": "monumental-slab-over-low-bench",
        "chromatic_mode": "deep Mediterranean sea/sky #345171 + weathered travertine #908470 + lapis & cream cloud inlay + terracotta accent",
        "type_temperament": "none (wordless plate)",
        "lighting_grammar": "bright coastal daylight separating dark sea horizon from sunlit limestone pier",
        "camera_optics": "35mm architectural wide shot at f/11, sharp foreground concrete aggregate",
        "primary_skeleton": "C: Fractured Overhang + Low Horizon Anchored Bench",
        "auxiliary_operator": "D: Inlaid Cloud Pattern Over Ruin",
        "operators": ["concrete-ruin-inlay", "coastal-horizon", "low-bench-anchor"],
    },
    {
        "id": "plein_air_oil_anachronism",
        "polarity": "light",
        "preset": "atelier-world",
        "polar_tension": "19th-c Academic Plein-Air Oil Painting × Deadpan Modern Anachronism",
        "surface_tension": "visible-oil-brushwork-x-crisp-modern-silhouette",
        "z_depth": "alley-perspective-street-stage",
        "scale_polarity": "street-level-narrative-figure",
        "chromatic_mode": "sunlit Provençal limestone #CFBC94 + weathered sage shutters #857A4D + one burnt-orange focal accent",
        "type_temperament": "none (wordless plate)",
        "lighting_grammar": "late-afternoon Provençal street sun with warm limestone bounce light",
        "camera_optics": "authentic 19th-century oil-on-canvas pigment glaze and fine impasto brushwork, zero digital sheen",
        "primary_skeleton": "A: Full-Body Narrative Figure in Street Stage",
        "auxiliary_operator": "C: Recessed Background Window Observer",
        "operators": ["plein-air-oil", "deadpan-anachronism", "provencal-street"],
    },
    {
        "id": "matte_gouache_aerial_path",
        "polarity": "dark",
        "preset": "atelier-world",
        "polar_tension": "Dense Botanical Gouache Cliffs × Winding White Sand Ribbon + Tiny Figure",
        "surface_tension": "flat-matte-gouache-pigment-x-micro-foliage",
        "z_depth": "steep-aerial-canyon-corridor",
        "scale_polarity": "100to1-landscape-vs-solitary-walker",
        "chromatic_mode": "deep olive canopy #202710 + nocturnal Prussian surf #0D2235 + luminous chalk path + periwinkle blossoms",
        "type_temperament": "none (wordless plate)",
        "lighting_grammar": "flat luminous twilight pigment contrast separating white path from deep olive slopes",
        "camera_optics": "high-elevation illustrative bird's-eye view, opaque matte gouache brush tooth",
        "primary_skeleton": "C: S-Curve Negative Path + Solitary Scale Figure",
        "auxiliary_operator": "A: Framing Flowering Canopy",
        "operators": ["matte-gouache", "winding-path-void", "solitary-scale-figure"],
    },
    {
        "id": "telephoto_brutalist_crimson_monolith",
        "polarity": "dark",
        "preset": "atelier-world",
        "polar_tension": "Symmetrical Brutalist Concrete Lattice × Crimson Carpet + Solitary Figure",
        "surface_tension": "weathered-cast-concrete-x-deep-red-woven-runner",
        "z_depth": "orthographic-layered-facade",
        "scale_polarity": "100to1-megastructure-vs-single-person",
        "chromatic_mode": "weathered pale concrete #A09E99 + deep carmine-crimson #661610 + obsidian shadow voids #261714",
        "type_temperament": "none (wordless plate)",
        "lighting_grammar": "even architectural daylight revealing shadow depth inside recessed bays",
        "camera_optics": "300mm compressed telephoto deadpan front elevation at f/11, zero perspective distortion",
        "primary_skeleton": "C: Bilateral Symmetrical Grid + Dead-Center Figure",
        "auxiliary_operator": "D: Vertical Crimson Ribbon Axis",
        "operators": ["telephoto-elevation", "crimson-carpet-axis", "solitary-scale-figure"],
    },
    {
        "id": "hollow_megastructure_courtyard",
        "polarity": "light",
        "preset": "atelier-world",
        "polar_tension": "Sunlit Salmon-Pink Concrete Tower × Shadowed Emerald Courtyard + Tiny Figure",
        "surface_tension": "sun-bleached-painted-concrete-x-dark-turf-void",
        "z_depth": "carved-interior-crater",
        "scale_polarity": "100to1-carved-tower-vs-lone-athlete",
        "chromatic_mode": "pastel terracotta-pink tower #A66263 + deep shadow turf #0F230E + dark navy sea horizon #0E1427",
        "type_temperament": "none (wordless plate)",
        "lighting_grammar": "hard oblique high sun cutting clean diagonal shadow across carved interior basin",
        "camera_optics": "200mm elevated telephoto lens capturing crisp window details and dark ocean backdrop",
        "primary_skeleton": "C: Carved Crater Void + Single Center Figure",
        "auxiliary_operator": "D: Sea-to-Tower Layer Compression",
        "operators": ["carved-megastructure", "oblique-basin-shadow", "solitary-scale-figure"],
    },
    {
        "id": "minimal_sky_sculptural_silhouette",
        "polarity": "light",
        "preset": "atelier-world",
        "polar_tension": "70% Calm Cerulean Sky Void × Sculptural Lacquered Machine",
        "surface_tension": "gloss-patterned-enamel-x-raw-suede-x-matte-sky",
        "z_depth": "clean-silhouette-stage",
        "scale_polarity": "architectural-curve-in-open-sky",
        "chromatic_mode": "clear cerulean sky #7C9CBD + cobalt lacquer #1A212F + ivory porcelain + saddle suede #724026 + coral accent",
        "type_temperament": "none (wordless plate)",
        "lighting_grammar": "crisp side-raking natural sunlight catching specular brass highlights against matte sky",
        "camera_optics": "105mm editorial product portrait at f/11, razor-sharp silhouette, zero vignette",
        "primary_skeleton": "C: Negative Sky Void + C-Curve Silhouette",
        "auxiliary_operator": "A: Single Surreal Eye/Porcelain Detail",
        "operators": ["calm-sky-silhouette", "enamel-brass-craft", "hard-specular-sun"],
    },
)

_DEFAULT_COLLIDE_TITLES: tuple[str, ...] = (
    "PULSE",
    "APEX",
    "MIST",
    "FORM",
    "INDEX",
    "SLICE",
    "CRAFT",
    "DUSK",
    "CORE",
    "AXIS",
    "GLOW",
    "EDGE",
)


def collide_aesthetics(
    subject: str,
    *,
    n: int = 9,
    seed: int = 42,
    ledger_path: str | Path | None = None,
    titles: Sequence[str] | None = None,
    out_json: str | Path | None = None,
    mode: str = "poster",
    dna_path: str | Path | None = None,
) -> dict[str, Any]:
    """Generate N maximally distant polar-opposite combinatorial aesthetic recipes + 3x3 prompt."""
    clean_subject = subject.strip()
    if not clean_subject:
        raise ValueError("subject must be non-empty")
    if mode not in ("poster", "world"):
        raise ValueError(f"Unsupported collide mode '{mode}'; choose 'poster' or 'world'.")

    archetypes = _WORLD_COLLIDE_ARCHETYPES if mode == "world" else _COLLIDE_ARCHETYPES
    if n < 2 or n > len(archetypes):
        raise ValueError(f"n must be between 2 and {len(archetypes)} for mode='{mode}', got {n}")

    dna_obj: dict[str, Any] | None = None
    if dna_path is not None:
        dp = Path(dna_path)
        if not dp.is_file():
            raise FileNotFoundError(f"World DNA JSON not found: {dp}")
        dna_obj = json.loads(dp.read_text(encoding="utf-8"))

    used_ops: Counter[str] = Counter()
    if ledger_path is not None:
        lp = Path(ledger_path)
        if lp.is_file():
            stats = ledger_stats(lp)
            for op, cnt in stats["operator_counts"].items():
                used_ops[op.lower()] += cnt

    rng = random.Random(seed)
    pool = list(archetypes)
    rng.shuffle(pool)

    # Greedy max-diversity selection balancing light/dark polarity and penalizing ledger habits
    selected: list[dict[str, Any]] = []
    remaining = list(pool)
    light_cnt = 0
    dark_cnt = 0

    for _step in range(n):
        want_polarity = "dark" if dark_cnt <= light_cnt else "light"
        best_idx = 0
        best_score = -1e9
        for idx, cand in enumerate(remaining):
            score = 0.0
            # Strongly reward alternating polarity to guarantee >= 0.5 polarity spread
            if cand["polarity"] == want_polarity:
                score += 6.0
            # Reward orthogonal distance from already-selected archetypes
            for prev in selected:
                if cand["z_depth"] != prev["z_depth"]:
                    score += 1.5
                if cand["surface_tension"] != prev["surface_tension"]:
                    score += 1.5
                if cand["scale_polarity"] != prev["scale_polarity"]:
                    score += 1.2
                if cand["primary_skeleton"] != prev["primary_skeleton"]:
                    score += 2.0
            # Penalize operators overused in prior visual-ledger runs
            habit_pen = sum(used_ops.get(op.lower(), 0) for op in cand["operators"])
            score -= habit_pen * 2.5
            # Tiny deterministic jitter for seed exploration
            score += rng.random() * 0.15
            if score > best_score:
                best_score = score
                best_idx = idx
        picked = remaining.pop(best_idx)
        selected.append(picked)
        if picked["polarity"] == "light":
            light_cnt += 1
        else:
            dark_cnt += 1

    title_list = list(titles) if titles else list(_DEFAULT_COLLIDE_TITLES)
    cells: list[dict[str, Any]] = []
    dna_hexes = []
    dna_lighting = ""
    dna_anti_slop = ""
    if dna_obj:
        dna_hexes = list(dna_obj.get("dominant_hex_chord") or [])
        directives = dna_obj.get("prompt_directives") or {}
        dna_lighting = str(directives.get("lighting_directive") or "")
        dna_anti_slop = str(directives.get("anti_slop_block") or "")

    if mode == "world":
        prompt_lines: list[str] = [
            f'A clean 3:4 art-direction contact sheet showing a 3x3 grid of {n} distinct, tactile physical-world / fine-art studies for the subject "{clean_subject}", separated by thin crisp #FFFFFF gutters.',
            f'Under each rectangle, place ONLY a tiny centered index number "1" through "{n}".',
            "STRICT RULES: WORDLESS PLATES ONLY — ZERO text, ZERO headlines, ZERO watermarks, ZERO logos, ZERO softbox neon glow, ZERO artificial shallow bokeh. Every plate must obey authentic material craft, f/8-f/11 depth clarity, and directional light:",
        ]
        if dna_hexes:
            prompt_lines.append(f'DNA PIGMENT CHORD LOCK: Anchor every cell within {" · ".join(dna_hexes[:5])} (<= 2 high-chroma hue families).')
        if dna_lighting:
            prompt_lines.append(f"DNA LIGHTING BASELINE: {dna_lighting}")
    else:
        prompt_lines = [
            f'A clean 3:4 editorial contact sheet showing a 3x3 grid of {n} radically distinct graphic cover concepts for the subject "{clean_subject}", separated by thin crisp white gutters on a pure #FFFFFF sheet.',
            f'Under each rectangle, place a small centered black sans-serif number "1" through "{n}" in reading order with identical font size and baseline alignment.',
            "STRICT RULES: Render ONLY the exact quoted 1-word title in each cell (ZERO extra unquoted micro-copy, ZERO Lorem Ipsum, ZERO tiny captions). Every cell MUST use its own distinct polarity, surface contrast, and layout skeleton:",
        ]

    for idx, arch in enumerate(selected, start=1):
        word = title_list[(idx - 1) % len(title_list)].strip().upper()
        cell_rec = {
            "cell": idx,
            "id": arch["id"],
            "title": None if mode == "world" else word,
            "polarity": arch["polarity"],
            "audit_preset": arch["preset"],
            "polar_tension": arch["polar_tension"],
            "primary_skeleton": arch["primary_skeleton"],
            "auxiliary_operator": arch["auxiliary_operator"],
            "surface_tension": arch["surface_tension"],
            "z_depth": arch["z_depth"],
            "scale_polarity": arch["scale_polarity"],
            "chromatic_mode": arch["chromatic_mode"],
            "type_temperament": arch["type_temperament"],
            "operators": list(arch["operators"]),
        }
        if mode == "world":
            cell_rec["lighting_grammar"] = arch["lighting_grammar"]
            cell_rec["camera_optics"] = arch["camera_optics"]
        cells.append(cell_rec)
        if mode == "world":
            prompt_lines.append(
                f'{idx}. Wordless study of "{clean_subject}" — {arch["chromatic_mode"]}; '
                f'framing: {arch["primary_skeleton"]} + {arch["auxiliary_operator"]} ({arch["z_depth"]}); '
                f'light: {arch["lighting_grammar"]}; optics: {arch["camera_optics"]}.'
            )
        else:
            prompt_lines.append(
                f'{idx}. Subject "{clean_subject}" in {arch["chromatic_mode"]}; '
                f'composition: {arch["primary_skeleton"]} + {arch["auxiliary_operator"]} ({arch["z_depth"]}); '
                f'typography: {arch["type_temperament"]} reading EXACT word "{word}" only.'
            )

    if mode == "world":
        tail = "Museum monograph quality, crisp material grain, zero overlapping cells, clean white gutters, zero text inside frames."
        if dna_anti_slop:
            tail += f" {dna_anti_slop}"
        prompt_lines.append(tail)
    else:
        prompt_lines.append(
            "Museum graphic design anthology quality, zero overlapping cells, clean white gutters, razor-sharp letterforms."
        )

    pol_spread = round(min(light_cnt, dark_cnt) / (n / 2.0), 4)
    payload: dict[str, Any] = {
        "ok": True,
        "mode": mode,
        "subject": clean_subject,
        "seed": seed,
        "count": n,
        "dna_source": str(dna_path) if dna_path is not None else None,
        "polarity_balance": {"light": light_cnt, "dark": dark_cnt, "spread": pol_spread},
        "ledger_habits_avoided": dict(used_ops),
        "cells": cells,
        "contact_sheet_prompt": "\n".join(prompt_lines),
    }

    if out_json is not None:
        jp = Path(out_json)
        jp.parent.mkdir(parents=True, exist_ok=True)
        jp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        payload["out_json"] = str(jp)

    return payload


# ---------------------------------------------------------------------------
# 14. matte (Deterministic Alpha Matte Extraction — Optical & Solid Modes)
# ---------------------------------------------------------------------------

_EXTERIOR_TO_FG_LUT: list[int] = [0 if i == 1 else 255 for i in range(256)]


def _to_rgb_on_bg(img: Image.Image, bg: str) -> Image.Image:
    """Convert any PIL image to RGB, compositing transparency onto pure black or white."""
    fill = (0, 0, 0, 255) if bg == "black" else (255, 255, 255, 255)
    if img.mode == "RGB":
        return img.copy()
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        canvas = Image.new("RGBA", rgba.size, fill)
        canvas.paste(rgba, mask=rgba.split()[3])
        return canvas.convert("RGB")
    return img.convert("RGB")


def _exterior_bfs_fg_mask(cand_mask: Image.Image) -> Image.Image:
    """Exterior 4-connected scanline BFS flood-fill from all 4 image borders.

    Input `cand_mask` is an 'L' image where 0 = background-eligible and 255 = foreground.
    Returns an 'L' image where 0 = exterior background reached from borders and
    255 = foreground (including all unreached interior dark/light shadow pockets).
    """
    w, h = cand_mask.size
    if w <= 0 or h <= 0:
        return cand_mask.copy()

    # state values: 0 = unvisited bg-eligible, 1 = visited exterior bg, 255 = foreground
    state = bytearray(cand_mask.tobytes())
    q: deque[tuple[int, int]] = deque()

    # Seed from top and bottom edges
    last_row_off = (h - 1) * w
    for x in range(w):
        if state[x] == 0:
            q.append((0, x))
        if h > 1 and state[last_row_off + x] == 0:
            q.append((h - 1, x))

    # Seed from left and right edges
    for y in range(1, h - 1):
        row_off = y * w
        if state[row_off] == 0:
            q.append((y, 0))
        if w > 1 and state[row_off + w - 1] == 0:
            q.append((y, w - 1))

    while q:
        y, x = q.popleft()
        row_off = y * w
        if state[row_off + x] != 0:
            continue

        lx = x
        while lx > 0 and state[row_off + lx - 1] == 0:
            lx -= 1
        rx = x
        while rx + 1 < w and state[row_off + rx + 1] == 0:
            rx += 1

        state[row_off + lx : row_off + rx + 1] = b"\x01" * (rx - lx + 1)

        if y > 0:
            up_off = row_off - w
            lim = up_off + rx + 1
            pos = state.find(b"\x00", up_off + lx, lim)
            while pos != -1:
                q.append((y - 1, pos - up_off))
                end = pos + 1
                while end < lim and state[end] == 0:
                    end += 1
                pos = state.find(b"\x00", end, lim)

        if y + 1 < h:
            dn_off = row_off + w
            lim = dn_off + rx + 1
            pos = state.find(b"\x00", dn_off + lx, lim)
            while pos != -1:
                q.append((y + 1, pos - dn_off))
                end = pos + 1
                while end < lim and state[end] == 0:
                    end += 1
                pos = state.find(b"\x00", end, lim)

    return Image.frombytes("L", (w, h), bytes(state)).point(_EXTERIOR_TO_FG_LUT)


def _apply_optical_matte(rgb: Image.Image, *, bg: str, threshold: int) -> Image.Image:
    """Smooth translucent optical key with un-premultiplied edge lift for black or white grounds."""
    w, h = rgb.size
    r_band, g_band, b_band = rgb.split()
    denom = float(max(1, 255 - threshold))

    if bg == "black":
        v_band = ImageChops.lighter(ImageChops.lighter(r_band, g_band), b_band)
        alpha_lut = [
            0
            if v <= threshold
            else min(255, max(1, round((((v - threshold) / denom) ** 0.82) * 255.0)))
            for v in range(256)
        ]
        alpha_band = v_band.point(alpha_lut)
        lift_lut = bytearray(256 * 256)
        for a in range(1, 256):
            row = a << 8
            if a == 255:
                for c in range(256):
                    lift_lut[row | c] = c
            else:
                af = a / 255.0
                gain = min(2.4, 1.0 / (af ** 0.72))
                for c in range(256):
                    val = round(c * gain)
                    lift_lut[row | c] = 255 if val > 255 else val
    else:
        min_band = ImageChops.darker(ImageChops.darker(r_band, g_band), b_band)
        alpha_lut = [
            0
            if (255 - m) <= threshold
            else min(255, max(1, round(((((255 - m) - threshold) / denom) ** 0.85) * 255.0)))
            for m in range(256)
        ]
        alpha_band = min_band.point(alpha_lut)
        lift_lut = bytearray(256 * 256)
        for c in range(256):
            lift_lut[c] = 255
        for a in range(1, 256):
            row = a << 8
            if a == 255:
                for c in range(256):
                    lift_lut[row | c] = c
            else:
                af = a / 255.0
                gain = min(2.2, 1.0 / (af ** 0.72))
                for c in range(256):
                    val = round(255.0 - (255.0 - c) * gain)
                    lift_lut[row | c] = 0 if val < 0 else (255 if val > 255 else val)

    lut_bytes = bytes(lift_lut)
    a_bytes = alpha_band.tobytes()
    r_out = Image.frombytes(
        "L", (w, h), bytes(lut_bytes[(a << 8) | c] for a, c in zip(a_bytes, r_band.tobytes()))
    )
    g_out = Image.frombytes(
        "L", (w, h), bytes(lut_bytes[(a << 8) | c] for a, c in zip(a_bytes, g_band.tobytes()))
    )
    b_out = Image.frombytes(
        "L", (w, h), bytes(lut_bytes[(a << 8) | c] for a, c in zip(a_bytes, b_band.tobytes()))
    )
    return Image.merge("RGBA", (r_out, g_out, b_out, alpha_band))


def _apply_solid_matte(
    rgb: Image.Image, *, bg: str, threshold: int, feather: float
) -> Image.Image:
    """Two-pass exterior BFS + morphological close + inward shave + Gaussian feather matte."""
    r_band, g_band, b_band = rgb.split()
    if bg == "black":
        v_band = ImageChops.lighter(ImageChops.lighter(r_band, g_band), b_band)
        cand_mask = v_band.point([0 if v <= threshold else 255 for v in range(256)])
    else:
        min_band = ImageChops.darker(ImageChops.darker(r_band, g_band), b_band)
        cutoff = 255 - threshold
        cand_mask = min_band.point([0 if m >= cutoff else 255 for m in range(256)])

    # Pass 1: Strict exterior BFS flood-fill from borders (preserves enclosed interior shadows)
    fg_mask = _exterior_bfs_fg_mask(cand_mask)

    # Morphological close to bridge narrow dark/light rim crevices, then Pass 2 exterior BFS
    closed_mask = fg_mask.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MinFilter(9))
    solid_mask = _exterior_bfs_fg_mask(closed_mask)

    # Slight 1px inward shave + smooth Gaussian edge feather to eliminate halo fringe
    shaved = solid_mask.filter(ImageFilter.MinFilter(3))
    alpha_band = shaved.filter(ImageFilter.GaussianBlur(radius=feather)) if feather > 0.0 else shaved

    rgba = rgb.copy()
    rgba.putalpha(alpha_band)
    return rgba


def extract_matte(
    image_path: str | Path,
    out_path: str | Path,
    *,
    mode: str = "solid",
    bg: str = "black",
    threshold: int = 10,
    feather: float = 0.8,
    max_dim: int = 0,
    quality: int = 86,
    b64_out: str | Path | None = None,
) -> dict[str, Any]:
    """Extract a clean alpha-cutout RGBA plate from a pure black or white background."""
    src = Path(image_path)
    if not src.is_file():
        raise FileNotFoundError(f"Input image not found: {src}")
    if mode not in ("optical", "solid"):
        raise ValueError(f"Unsupported matte mode '{mode}'; expected 'optical' or 'solid'.")
    if bg not in ("black", "white"):
        raise ValueError(f"Unsupported background '{bg}'; expected 'black' or 'white'.")
    if not (0 <= threshold <= 254):
        raise ValueError(f"threshold must be in [0, 254], got {threshold}")
    if feather < 0.0:
        raise ValueError(f"feather must be >= 0.0, got {feather}")
    if max_dim < 0:
        raise ValueError(f"max_dim must be >= 0, got {max_dim}")
    if not (1 <= quality <= 100):
        raise ValueError(f"quality must be in [1, 100], got {quality}")

    with Image.open(src) as im:
        orig_w, orig_h = im.size
        rgb = _to_rgb_on_bg(im, bg)

    if max_dim > 0 and max(rgb.width, rgb.height) > max_dim:
        scale = max_dim / float(max(rgb.width, rgb.height))
        nw = max(1, round(rgb.width * scale))
        nh = max(1, round(rgb.height * scale))
        rgb = rgb.resize((nw, nh), Image.Resampling.LANCZOS)

    if mode == "optical":
        rgba = _apply_optical_matte(rgb, bg=bg, threshold=threshold)
    else:
        rgba = _apply_solid_matte(rgb, bg=bg, threshold=threshold, feather=feather)

    ow, oh = rgba.size
    alpha_hist = rgba.split()[3].histogram()
    total_px = max(1, ow * oh)
    transparent_px = alpha_hist[0]
    opaque_px = alpha_hist[255]
    translucent_px = total_px - transparent_px - opaque_px

    out_file = Path(out_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    suffix = out_file.suffix.lower()

    buf = io.BytesIO()
    if suffix == ".webp":
        rgba.save(buf, format="WEBP", quality=quality, method=4)
        mime = "image/webp"
    else:
        rgba.save(buf, format="PNG", optimize=True)
        mime = "image/png"
    raw_bytes = buf.getvalue()
    out_file.write_bytes(raw_bytes)

    result: dict[str, Any] = {
        "ok": True,
        "command": "matte",
        "mode": mode,
        "bg": bg,
        "input_size": [orig_w, orig_h],
        "output_size": [ow, oh],
        "out_path": str(out_file),
        "opaque_pct": round((opaque_px / total_px) * 100.0, 2),
        "translucent_pct": round((translucent_px / total_px) * 100.0, 2),
        "transparent_pct": round((transparent_px / total_px) * 100.0, 2),
    }

    if b64_out is not None:
        data_uri = f"data:{mime};base64,{base64.b64encode(raw_bytes).decode('ascii')}"
        b64_path = Path(b64_out)
        b64_path.parent.mkdir(parents=True, exist_ok=True)
        b64_path.write_text(data_uri, encoding="utf-8")
        result["b64_out"] = str(b64_path)
        result["b64_chars"] = len(data_uri)

    return result


# ---------------------------------------------------------------------------
# 15. sandwich (5-Plane Hybrid Z-Sandwich Self-Contained HTML Compositor)
# ---------------------------------------------------------------------------

_SANDWICH_SUBSTRATES: dict[str, dict[str, str]] = {
    "obsidian": {
        "label": "Obsidian Matte",
        "base_hex": "#0B0B0D",
        "default_ink": "#F7F5EF",
        "accent_rule": "#E03A1E",
        "bg_css": "radial-gradient(circle at 50% 38%, #18181D 0%, #0B0B0D 66%, #050507 100%)",
        "grain_freq": "0.84",
        "grain_opacity": "0.10",
        "grain_blend": "screen",
    },
    "cotton": {
        "label": "Cotton Rag Paper",
        "base_hex": "#F3EFE6",
        "default_ink": "#161513",
        "accent_rule": "#C62B1A",
        "bg_css": "radial-gradient(circle at 50% 35%, #FAF7F0 0%, #F3EFE6 68%, #E6E0D3 100%)",
        "grain_freq": "0.68",
        "grain_opacity": "0.09",
        "grain_blend": "multiply",
    },
    "concrete": {
        "label": "Brutalist Concrete",
        "base_hex": "#232528",
        "default_ink": "#F7F5EF",
        "accent_rule": "#D4FF1A",
        "bg_css": "linear-gradient(162deg, #2D3034 0%, #232528 52%, #191B1E 100%)",
        "grain_freq": "0.55",
        "grain_opacity": "0.14",
        "grain_blend": "overlay",
    },
    "klein": {
        "label": "Klein Ultramarine",
        "base_hex": "#12347A",
        "default_ink": "#F7F5EF",
        "accent_rule": "#FF9E1B",
        "bg_css": "radial-gradient(circle at 50% 42%, #19449C 0%, #12347A 64%, #0B2252 100%)",
        "grain_freq": "0.76",
        "grain_opacity": "0.11",
        "grain_blend": "soft-light",
    },
}

_SANDWICH_GEOMETRIES: tuple[str, ...] = (
    "vermilion-disc",
    "obsidian-void",
    "suprematist-square",
    "crimson-laser",
    "acid-slice",
    "cyanotype-grid",
)

_SANDWICH_TYPE_LAYOUTS: tuple[str, ...] = (
    "didone-bleed",
    "stacked-column",
    "swiss-vertical",
    "wedge-italic",
)

_SANDWICH_BLENDS: tuple[str, ...] = ("normal", "screen", "multiply", "difference")

_SANDWICH_FRONT_RULES: tuple[str, ...] = (
    "specimen-index",
    "editorial-issue",
    "industrial-spec",
    "minimal-stamp",
)

# Maps collide_aesthetics archetype IDs to coordinated 5-plane Z-Sandwich defaults
_RECIPE_ARCHETYPE_MAP: dict[str, dict[str, str]] = {
    "z_sandwich_gel_dyad": {
        "substrate": "obsidian",
        "geometry": "vermilion-disc",
        "type_layout": "didone-bleed",
        "ink_hex": "#F7F5EF",
        "blend": "normal",
        "front_rule": "editorial-issue",
    },
    "flat_disc_macro_break": {
        "substrate": "obsidian",
        "geometry": "vermilion-disc",
        "type_layout": "stacked-column",
        "ink_hex": "#F7F806",
        "blend": "normal",
        "front_rule": "industrial-spec",
    },
    "mist_void_whisper": {
        "substrate": "cotton",
        "geometry": "obsidian-void",
        "type_layout": "swiss-vertical",
        "ink_hex": "#C62B1A",
        "blend": "normal",
        "front_rule": "minimal-stamp",
    },
    "brutalist_bw_acid_slice": {
        "substrate": "concrete",
        "geometry": "acid-slice",
        "type_layout": "stacked-column",
        "ink_hex": "#D4FF1A",
        "blend": "normal",
        "front_rule": "industrial-spec",
    },
    "cyanotype_archival_plate": {
        "substrate": "cotton",
        "geometry": "cyanotype-grid",
        "type_layout": "didone-bleed",
        "ink_hex": "#143B6B",
        "blend": "multiply",
        "front_rule": "specimen-index",
    },
    "diagonal_razor_cut": {
        "substrate": "obsidian",
        "geometry": "acid-slice",
        "type_layout": "wedge-italic",
        "ink_hex": "#F7F5EF",
        "blend": "normal",
        "front_rule": "editorial-issue",
    },
    "torn_collage_vermilion_dot": {
        "substrate": "cotton",
        "geometry": "vermilion-disc",
        "type_layout": "stacked-column",
        "ink_hex": "#161513",
        "blend": "normal",
        "front_rule": "specimen-index",
    },
    "terracotta_horizon_slot": {
        "substrate": "cotton",
        "geometry": "obsidian-void",
        "type_layout": "didone-bleed",
        "ink_hex": "#161513",
        "blend": "normal",
        "front_rule": "minimal-stamp",
    },
    "cobalt_amber_nocturne_box": {
        "substrate": "klein",
        "geometry": "obsidian-void",
        "type_layout": "didone-bleed",
        "ink_hex": "#F7F5EF",
        "blend": "screen",
        "front_rule": "specimen-index",
    },
    "swiss_black_square_object": {
        "substrate": "cotton",
        "geometry": "suprematist-square",
        "type_layout": "didone-bleed",
        "ink_hex": "#161513",
        "blend": "normal",
        "front_rule": "minimal-stamp",
    },
    "nocturnal_crimson_beam": {
        "substrate": "obsidian",
        "geometry": "crimson-laser",
        "type_layout": "swiss-vertical",
        "ink_hex": "#E2E6EA",
        "blend": "screen",
        "front_rule": "industrial-spec",
    },
    "klein_disc_acid_raptor": {
        "substrate": "klein",
        "geometry": "acid-slice",
        "type_layout": "stacked-column",
        "ink_hex": "#E6FF1A",
        "blend": "normal",
        "front_rule": "industrial-spec",
    },
}


def _encode_alpha_plate_uri(plate_path: Path, *, max_edge: int = 1600) -> tuple[str, int, int]:
    """Encode an RGBA plate as inline base64 WebP (with PNG fallback) preserving transparency."""
    with Image.open(plate_path) as im:
        orig_w, orig_h = im.size
        rgba = im.convert("RGBA")
        if max(orig_w, orig_h) > max_edge:
            scale = max_edge / float(max(orig_w, orig_h))
            rgba = rgba.resize(
                (max(1, round(orig_w * scale)), max(1, round(orig_h * scale))),
                Image.Resampling.LANCZOS,
            )
        buf = io.BytesIO()
        try:
            rgba.save(buf, format="WEBP", quality=88, method=4)
            mime = "image/webp"
        except Exception:
            buf = io.BytesIO()
            rgba.save(buf, format="PNG", optimize=True)
            mime = "image/png"
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return f"data:{mime};base64,{b64}", orig_w, orig_h


def _resolve_recipe_defaults(recipe_data: Any) -> dict[str, str]:
    """Extract default sandwich parameters from a collide --out-json payload or single recipe dict."""
    if not isinstance(recipe_data, dict):
        raise ValueError("recipe JSON must be a JSON object")

    defaults: dict[str, str] = {}
    cell: dict[str, Any] = recipe_data
    subject_str = recipe_data.get("subject")

    cells = recipe_data.get("cells")
    if isinstance(cells, list) and cells and isinstance(cells[0], dict):
        cell = cells[0]

    arch_id = cell.get("id")
    if isinstance(arch_id, str) and arch_id in _RECIPE_ARCHETYPE_MAP:
        defaults.update(_RECIPE_ARCHETYPE_MAP[arch_id])
    elif isinstance(cell.get("polarity"), str):
        defaults["substrate"] = "cotton" if cell["polarity"].lower() == "light" else "obsidian"

    if isinstance(cell.get("title"), str) and cell["title"].strip():
        defaults["title"] = cell["title"].strip()
    if isinstance(subject_str, str) and subject_str.strip() and "caption" not in cell:
        defaults["caption"] = f"FIG. 01 // {subject_str.strip().upper()[:42]}"

    key_aliases: tuple[tuple[str, tuple[str, ...]], ...] = (
        ("title", ("title",)),
        ("caption", ("caption",)),
        ("substrate", ("substrate",)),
        ("geometry", ("geometry",)),
        ("type_layout", ("type_layout", "type-layout")),
        ("ink_hex", ("ink_hex", "ink-hex")),
        ("blend", ("blend",)),
        ("front_rule", ("front_rule", "front-rule")),
    )
    for target_key, aliases in key_aliases:
        for alias in aliases:
            val = cell.get(alias)
            if isinstance(val, str) and val.strip():
                defaults[target_key] = val.strip()
                break
    return defaults


def _render_z1_geometry_svg(geometry: str, substrate: str) -> str:
    """Build crisp inline SVG graphic field for Z1 with zero external URIs."""
    is_light = substrate == "cotton"
    hairline = "rgba(22,21,19,0.22)" if is_light else "rgba(247,245,239,0.22)"
    if geometry == "vermilion-disc":
        inner = (
            '<circle cx="485" cy="615" r="295" fill="#E03A1E" />'
            f'<circle cx="485" cy="615" r="335" fill="none" stroke="{hairline}" stroke-width="1.2" stroke-dasharray="4 8" />'
            f'<line x1="60" y1="615" x2="840" y2="615" stroke="{hairline}" stroke-width="1" />'
            f'<line x1="485" y1="140" x2="485" y2="1060" stroke="{hairline}" stroke-width="1" />'
        )
    elif geometry == "obsidian-void":
        stroke = "#161513" if is_light else "rgba(247,245,239,0.38)"
        inner = (
            '<rect x="135" y="190" width="630" height="820" rx="315" fill="#050506" />'
            f'<rect x="115" y="170" width="670" height="860" rx="335" fill="none" stroke="{stroke}" stroke-width="1.4" />'
            f'<circle cx="450" cy="600" r="14" fill="none" stroke="{hairline}" stroke-width="1.2" />'
        )
    elif geometry == "suprematist-square":
        rim = "rgba(22,21,19,0.25)" if is_light else "rgba(247,245,239,0.45)"
        inner = (
            '<rect x="155" y="295" width="540" height="540" fill="#101012" stroke="'
            + rim
            + '" stroke-width="1.5" />'
            '<rect x="612" y="210" width="128" height="22" fill="#E03A1E" />'
            f'<line x1="155" y1="882" x2="695" y2="882" stroke="{hairline}" stroke-width="1.4" />'
        )
    elif geometry == "crimson-laser":
        inner = (
            "<defs>"
            '<linearGradient id="z1-laser-glow" x1="0" y1="0" x2="0" y2="1">'
            '<stop offset="0%" stop-color="#E51A2E" stop-opacity="0" />'
            '<stop offset="46%" stop-color="#E51A2E" stop-opacity="0.48" />'
            '<stop offset="50%" stop-color="#FF5A68" stop-opacity="0.95" />'
            '<stop offset="54%" stop-color="#E51A2E" stop-opacity="0.48" />'
            '<stop offset="100%" stop-color="#E51A2E" stop-opacity="0" />'
            "</linearGradient>"
            "</defs>"
            '<rect x="0" y="510" width="900" height="190" fill="url(#z1-laser-glow)" />'
            '<line x1="0" y1="605" x2="900" y2="605" stroke="#FFEDF0" stroke-width="2.4" />'
            f'<line x1="60" y1="572" x2="840" y2="572" stroke="{hairline}" stroke-width="1" />'
            f'<line x1="60" y1="638" x2="840" y2="638" stroke="{hairline}" stroke-width="1" />'
        )
    elif geometry == "acid-slice":
        inner = (
            '<polygon points="0,785 900,315 900,535 0,1005" fill="#D4FF1A" />'
            f'<line x1="0" y1="755" x2="900" y2="285" stroke="{hairline}" stroke-width="1.4" />'
            f'<line x1="0" y1="1035" x2="900" y2="565" stroke="{hairline}" stroke-width="1.4" />'
        )
    else:  # cyanotype-grid
        grid_stroke = "rgba(20,59,107,0.34)" if is_light else "rgba(130,185,255,0.32)"
        grid_bold = "rgba(20,59,107,0.68)" if is_light else "rgba(166,208,255,0.62)"
        v_lines = "".join(
            f'<line x1="{x}" y1="72" x2="{x}" y2="1128" stroke="{grid_stroke}" stroke-width="1" />'
            for x in range(90, 811, 90)
        )
        h_lines = "".join(
            f'<line x1="72" y1="{y}" x2="828" y2="{y}" stroke="{grid_stroke}" stroke-width="1" />'
            for y in range(120, 1081, 120)
        )
        inner = (
            v_lines
            + h_lines
            + f'<rect x="72" y="72" width="756" height="1056" fill="none" stroke="{grid_bold}" stroke-width="1.8" />'
            + f'<circle cx="450" cy="600" r="245" fill="none" stroke="{grid_bold}" stroke-width="1.4" stroke-dasharray="6 6" />'
            + f'<line x1="450" y1="72" x2="450" y2="1128" stroke="{grid_bold}" stroke-width="1.2" />'
            + f'<line x1="72" y1="600" x2="828" y2="600" stroke="{grid_bold}" stroke-width="1.2" />'
        )

    return (
        '<svg class="z1-svg" viewBox="0 0 900 1200" preserveAspectRatio="xMidYMid slice" '
        f'aria-hidden="true">{inner}</svg>'
    )


def _render_z4_front_rule_html(
    front_rule: str, caption_escaped: str, ink_hex: str, accent_hex: str
) -> str:
    """Build Z4 front-interleave vector rule + razor-sharp micro-colophon crossing over Z3."""
    if front_rule == "editorial-issue":
        return (
            '<div class="z4-layer z4-editorial">'
            f'  <div class="z4-top-bar" style="border-color:{ink_hex};color:{ink_hex};">'
            '    <span>ISSUE 04 &middot; VOL. IV</span>'
            '    <span>ARCHIVAL EDITION</span>'
            "  </div>"
            f'  <div class="z4-cross-rule" style="background:{accent_hex};"></div>'
            f'  <div class="z4-foot" style="border-color:{ink_hex};color:{ink_hex};">'
            '    <span class="z4-tag">DSTACK // Z-SANDWICH</span>'
            f'    <span id="z4-caption-text" class="z4-caption">{caption_escaped}</span>'
            "  </div>"
            "</div>"
        )
    if front_rule == "industrial-spec":
        return (
            '<div class="z4-layer z4-industrial">'
            '  <svg class="z4-svg" viewBox="0 0 900 1200" preserveAspectRatio="none" aria-hidden="true">'
            f'    <path d="M48 84 V48 H84 M816 48 H852 V84 M48 1116 V1152 H84 M816 1152 H852 V1116" fill="none" stroke="{ink_hex}" stroke-width="2" />'
            f'    <line x1="48" y1="864" x2="852" y2="864" stroke="{accent_hex}" stroke-width="2" />'
            f'    <line x1="450" y1="846" x2="450" y2="882" stroke="{accent_hex}" stroke-width="2" />'
            "  </svg>"
            f'  <div class="z4-spec-bar" style="color:{ink_hex};">'
            '    <span>SPEC // 05-PLANE HYBRID</span>'
            f'    <span id="z4-caption-text" class="z4-caption">{caption_escaped}</span>'
            "  </div>"
            "</div>"
        )
    if front_rule == "minimal-stamp":
        return (
            '<div class="z4-layer z4-minimal">'
            f'  <div class="z4-min-rule" style="background:{accent_hex};"></div>'
            f'  <div class="z4-min-colophon" style="color:{ink_hex};">'
            f'    <span id="z4-caption-text" class="z4-caption">{caption_escaped}</span>'
            "  </div>"
            "</div>"
        )
    # specimen-index (default)
    return (
        '<div class="z4-layer z4-specimen">'
        '  <svg class="z4-svg" viewBox="0 0 900 1200" preserveAspectRatio="none" aria-hidden="true">'
        f'    <line x1="56" y1="834" x2="844" y2="834" stroke="{ink_hex}" stroke-width="1.5" stroke-opacity="0.88" />'
        f'    <circle cx="56" cy="834" r="5" fill="{accent_hex}" />'
        f'    <circle cx="844" cy="834" r="5" fill="none" stroke="{ink_hex}" stroke-width="1.5" />'
        f'    <line x1="56" y1="1126" x2="844" y2="1126" stroke="{ink_hex}" stroke-width="1" stroke-opacity="0.45" />'
        "  </svg>"
        f'  <div class="z4-specimen-meta" style="color:{ink_hex};">'
        f'    <span id="z4-caption-text" class="z4-caption">{caption_escaped}</span>'
        '    <span class="z4-serial">Z0&ndash;Z4 // COMPOSITE</span>'
        "  </div>"
        "</div>"
    )


def build_hybrid_sandwich(
    plate_path: str | Path,
    out_html: str | Path,
    *,
    title: str | None = None,
    caption: str | None = None,
    substrate: str | None = None,
    geometry: str | None = None,
    type_layout: str | None = None,
    ink_hex: str | None = None,
    blend: str | None = None,
    front_rule: str | None = None,
    recipe_json: str | Path | None = None,
    bg_plate: str | Path | None = None,
    optical_pass: bool = False,
    normal_map: str | Path | None = None,
) -> dict[str, Any]:
    """Build a self-contained, zero-CDN 5-Plane Hybrid Z-Sandwich interactive HTML artifact.

    Optional Living Darkroom / Obsessive Artist upgrades:
      - bg_plate: Full-bleed de-occluded Z0 photographic substrate (e.g. L0 from `dstack decompose`).
      - optical_pass: Enables substrate ink absorption (mix-blend-mode: multiply + 0.45px press bleed),
        SVG <feDisplacementMap> + scatter blur refraction behind Z3's alpha mask driven by a Sobel
        normal map, and a unifying top-level Z5 analog film grain overlay (soft-light).
      - normal_map: Optional explicit tangent-space normal map PNG (auto-extracted from plate_path
        via dstack_darkroom.extract_relief_maps when optical_pass=True and normal_map is None).
    """
    plate = Path(plate_path)
    if not plate.is_file():
        raise FileNotFoundError(f"Plate image not found: {plate}")

    recipe_defaults: dict[str, str] = {}
    if recipe_json is not None:
        recipe_defaults = _resolve_recipe_defaults(_load_json_file(recipe_json))

    final_substrate = substrate or recipe_defaults.get("substrate") or "obsidian"
    if final_substrate not in _SANDWICH_SUBSTRATES:
        raise ValueError(
            f"Unsupported substrate '{final_substrate}'; choose from {', '.join(_SANDWICH_SUBSTRATES)}."
        )
    sub_cfg = _SANDWICH_SUBSTRATES[final_substrate]

    final_geometry = geometry or recipe_defaults.get("geometry") or "vermilion-disc"
    if final_geometry not in _SANDWICH_GEOMETRIES:
        raise ValueError(
            f"Unsupported geometry '{final_geometry}'; choose from {', '.join(_SANDWICH_GEOMETRIES)}."
        )

    final_type_layout = type_layout or recipe_defaults.get("type_layout") or "didone-bleed"
    if final_type_layout not in _SANDWICH_TYPE_LAYOUTS:
        raise ValueError(
            f"Unsupported type_layout '{final_type_layout}'; choose from {', '.join(_SANDWICH_TYPE_LAYOUTS)}."
        )

    final_blend = blend or recipe_defaults.get("blend") or "normal"
    if final_blend not in _SANDWICH_BLENDS:
        raise ValueError(
            f"Unsupported blend '{final_blend}'; choose from {', '.join(_SANDWICH_BLENDS)}."
        )

    final_front_rule = front_rule or recipe_defaults.get("front_rule") or "specimen-index"
    if final_front_rule not in _SANDWICH_FRONT_RULES:
        raise ValueError(
            f"Unsupported front_rule '{final_front_rule}'; choose from {', '.join(_SANDWICH_FRONT_RULES)}."
        )

    final_title = title if title is not None else (recipe_defaults.get("title") or "DRIFT")
    final_caption = (
        caption if caption is not None else (recipe_defaults.get("caption") or "FIG. 01 // Z-SANDWICH")
    )

    raw_ink = (
        ink_hex
        if ink_hex is not None
        else (recipe_defaults.get("ink_hex") or sub_cfg["default_ink"])
    )
    ink_rgb = _parse_hex(raw_ink)
    final_ink_hex = _rgb_to_hex(ink_rgb)

    base_hex = sub_cfg["base_hex"]
    base_rgb = _parse_hex(base_hex)
    wcag_ratio = round(_wcag_contrast_ratio(ink_rgb, base_rgb), 2)
    if wcag_ratio >= 7.0:
        wcag_tier, wcag_cls = "AAA", "wcag-aaa"
    elif wcag_ratio >= 4.5:
        wcag_tier, wcag_cls = "AA", "wcag-aa"
    elif wcag_ratio >= 3.0:
        wcag_tier, wcag_cls = "AA-LG", "wcag-lg"
    else:
        wcag_tier, wcag_cls = "FAIL", "wcag-fail"

    plate_uri, orig_w, orig_h = _encode_alpha_plate_uri(plate)

    bg_plate_uri: str | None = None
    if bg_plate is not None:
        bg_p = Path(bg_plate)
        if not bg_p.is_file():
            raise FileNotFoundError(f"Background plate not found: {bg_p}")
        bg_plate_uri, _bw, _bh = _encode_alpha_plate_uri(bg_p)

    normal_map_uri: str | None = None
    normal_source = "none"
    if normal_map is not None:
        nm_p = Path(normal_map)
        if not nm_p.is_file():
            raise FileNotFoundError(f"Normal map not found: {nm_p}")
        normal_map_uri, _nw, _nh = _encode_alpha_plate_uri(nm_p)
        normal_source = str(nm_p)
    elif optical_pass:
        with tempfile.TemporaryDirectory() as tmp_rel:
            rel_res = dstack_darkroom.extract_relief_maps(
                plate,
                tmp_rel,
                prefix="auto_relief",
                strength=2.8,
                max_dim=320,
            )
            normal_map_uri, _nw, _nh = _encode_alpha_plate_uri(Path(rel_res["normal_path"]))
            normal_source = "auto_extracted_sobel_normal"

    is_light_ground = (final_substrate == "cotton") or (bg_plate_uri is not None)
    z2_optical_blend = "multiply" if is_light_ground else "screen"

    title_esc = html.escape(final_title, quote=True)
    caption_esc = html.escape(final_caption, quote=True)
    z1_svg = _render_z1_geometry_svg(final_geometry, final_substrate)
    z4_html = _render_z4_front_rule_html(
        final_front_rule, caption_esc, final_ink_hex, sub_cfg["accent_rule"]
    )
    blend_opts = "".join(
        f'<option value="{b}"{" selected" if b == final_blend else ""}>{b.upper()}</option>'
        for b in _SANDWICH_BLENDS
    )

    bg_plate_html = (
        f'<img id="z0-bg-plate" class="z0-bg-plate" src="{bg_plate_uri}" alt="De-occluded Z0 background plate" draggable="false" />'
        if bg_plate_uri
        else ""
    )
    z3_mode_cls = " full-bleed-plate" if bg_plate_uri else ""
    stage_optical_cls = " optical-pass" if optical_pass else ""
    opt_btn_cls = " active" if optical_pass else ""
    opt_aria = "true" if optical_pass else "false"

    if normal_map_uri:
        refract_filter_body = (
            f'<feImage href="{normal_map_uri}" result="nmap" preserveAspectRatio="none" />'
            '<feDisplacementMap in="SourceGraphic" in2="nmap" scale="16" xChannelSelector="R" yChannelSelector="G" result="disp" />'
            '<feGaussianBlur in="disp" stdDeviation="2.0" />'
        )
    else:
        refract_filter_body = (
            '<feTurbulence type="fractalNoise" baseFrequency="0.014 0.028" numOctaves="2" seed="7" result="nmap" />'
            '<feDisplacementMap in="SourceGraphic" in2="nmap" scale="14" xChannelSelector="R" yChannelSelector="G" result="disp" />'
            '<feGaussianBlur in="disp" stdDeviation="1.8" />'
        )

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{title_esc} — 5-Plane Hybrid Z-Sandwich</title>
  <style>
    :root {{
      --shell-bg: #111214;
      --panel-bg: #181A1E;
      --panel-border: #2B2E35;
      --panel-ink: #F2F0EA;
      --panel-muted: #989BA4;
      --accent: {sub_cfg["accent_rule"]};
      --ink: {final_ink_hex};
      --sub-base: {base_hex};
      --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      --sans: "Helvetica Neue", -apple-system, BlinkMacSystemFont, "Segoe UI", Arial, sans-serif;
      --didone: "Didot", "Bodoni 72", "Bodoni MT", "Playfair Display", Georgia, "Times New Roman", serif;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      min-height: 100vh;
      background: var(--shell-bg);
      color: var(--panel-ink);
      font-family: var(--sans);
      display: flex;
      flex-direction: column;
      -webkit-font-smoothing: antialiased;
    }}
    .toolbar {{
      position: sticky;
      top: 0;
      z-index: 40;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 10px 14px;
      padding: 10px 16px;
      background: rgba(24, 26, 30, 0.94);
      border-bottom: 1px solid var(--panel-border);
      backdrop-filter: blur(8px);
    }}
    .tb-group {{
      display: flex;
      align-items: center;
      gap: 6px;
    }}
    .tb-label {{
      font-family: var(--mono);
      font-size: 10px;
      font-weight: 700;
      letter-spacing: 0.08em;
      color: var(--panel-muted);
      text-transform: uppercase;
    }}
    .tb-input, .tb-select {{
      background: #0F1013;
      color: var(--panel-ink);
      border: 1px solid var(--panel-border);
      border-radius: 5px;
      padding: 5px 8px;
      font-family: var(--mono);
      font-size: 11px;
      outline: none;
    }}
    .tb-input:focus, .tb-select:focus {{ border-color: #7D8496; }}
    .tb-input-title {{ width: 112px; font-weight: 700; }}
    .tb-input-cap {{ width: 176px; }}
    .tb-range {{
      width: 118px;
      accent-color: var(--accent);
      cursor: pointer;
    }}
    .tb-val {{
      font-family: var(--mono);
      font-size: 11px;
      font-weight: 700;
      min-width: 36px;
      text-align: right;
      color: var(--panel-ink);
    }}
    .tb-btn {{
      appearance: none;
      border: 1px solid var(--panel-border);
      background: #0F1013;
      color: var(--panel-ink);
      font-family: var(--mono);
      font-size: 11px;
      font-weight: 700;
      padding: 5px 9px;
      border-radius: 5px;
      cursor: pointer;
    }}
    .tb-btn:hover {{ border-color: #6B7280; }}
    .tb-btn.active {{
      background: #F2F0EA;
      color: #111214;
      border-color: #F2F0EA;
    }}
    .plane-btn {{
      padding: 4px 7px;
      font-size: 10px;
      letter-spacing: 0.04em;
    }}
    .plane-btn.off {{
      opacity: 0.38;
      text-decoration: line-through;
    }}
    .wcag-badge {{
      margin-left: auto;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 4px 9px;
      border-radius: 999px;
      font-family: var(--mono);
      font-size: 10px;
      font-weight: 700;
      letter-spacing: 0.05em;
      border: 1px solid var(--panel-border);
      background: #0F1013;
    }}
    .wcag-swatch {{
      width: 11px;
      height: 11px;
      border-radius: 50%;
      border: 1px solid rgba(255, 255, 255, 0.35);
      display: inline-block;
    }}
    .wcag-aaa {{ color: #7EE787; border-color: rgba(126, 231, 135, 0.38); }}
    .wcag-aa {{ color: #A5D6FF; border-color: rgba(165, 214, 255, 0.38); }}
    .wcag-lg {{ color: #F2CC60; border-color: rgba(242, 204, 96, 0.38); }}
    .wcag-fail {{ color: #FF7B72; border-color: rgba(255, 123, 114, 0.45); }}

    .workbench {{
      flex: 1;
      display: grid;
      place-items: center;
      padding: 28px 24px 36px;
      perspective: 1450px;
      overflow: hidden;
    }}
    .poster-stage {{
      position: relative;
      width: min(540px, 88vw);
      aspect-ratio: 3 / 4;
      container-type: inline-size;
      transform-style: preserve-3d;
    }}
    .poster-stage.notan-mode {{
      filter: grayscale(100%) contrast(1.24);
    }}
    .poster-3d {{
      position: relative;
      width: 100%;
      height: 100%;
      transform-style: preserve-3d;
      will-change: transform;
      transform: rotateX(0deg) rotateY(0deg) scale(1);
    }}
    .z-plane {{
      position: absolute;
      inset: 0;
      transform-style: preserve-3d;
      will-change: transform, opacity;
      transform: translateZ(0px);
    }}
    .z-plane.plane-hidden {{
      opacity: 0 !important;
      pointer-events: none;
    }}
    @media (prefers-reduced-motion: no-preference) {{
      .poster-3d,
      .z-plane,
      .plane-callout {{
        transition: transform 180ms cubic-bezier(0.22, 1, 0.36, 1), opacity 180ms ease;
      }}
    }}

    /* Side plane callout labels revealed during 3D Explode */
    .plane-callout {{
      position: absolute;
      right: -136px;
      width: 124px;
      padding: 3px 7px;
      border-left: 2px solid var(--accent);
      background: rgba(17, 18, 20, 0.88);
      color: #F2F0EA;
      font-family: var(--mono);
      font-size: 9.5px;
      font-weight: 700;
      letter-spacing: 0.06em;
      pointer-events: none;
      opacity: 0;
      transform: translateX(-10px);
    }}
    .callout-z0 {{ top: 12%; }}
    .callout-z1 {{ top: 27%; }}
    .callout-z2 {{ top: 42%; }}
    .callout-z3 {{ top: 57%; }}
    .callout-z4 {{ top: 72%; }}
    .callout-z5 {{ top: 86%; }}

    /* Z0: Procedural CSS + SVG feTurbulence Substrate (or De-Occluded Photo Plate) */
    .plane-z0 {{
      background: {sub_cfg["bg_css"]};
      box-shadow: 0 24px 68px rgba(0, 0, 0, 0.56);
      overflow: hidden;
    }}
    .z0-bg-plate {{
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
      object-fit: cover;
      display: block;
      pointer-events: none;
    }}
    .z0-grain {{
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
      opacity: {sub_cfg["grain_opacity"]};
      mix-blend-mode: {sub_cfg["grain_blend"]};
      pointer-events: none;
    }}

    /* Z1: Crisp Inline SVG Graphic Field */
    .plane-z1 {{ overflow: hidden; pointer-events: none; }}
    .z1-svg {{ width: 100%; height: 100%; display: block; }}

    /* Z2: Live Editable Monumental HTML Display Typography (behind Z3) */
    .plane-z2 {{
      overflow: hidden;
      display: flex;
      padding: 5%;
      color: var(--ink);
    }}
    .z2-title {{
      margin: 0;
      color: var(--ink);
      user-select: text;
      outline: none;
    }}
    /* Obsessive Artist Optical-Pass: Substrate ink absorption + masked normal-map refraction */
    .poster-stage.optical-pass .plane-z2 {{
      mix-blend-mode: {z2_optical_blend};
    }}
    .poster-stage.optical-pass .z2-title {{
      text-shadow: 0 0 0.45px rgba(22, 21, 19, 0.34);
      opacity: 0.94;
    }}
    .z2-refract-layer {{
      position: absolute;
      inset: 0;
      display: flex;
      padding: 5%;
      color: var(--ink);
      pointer-events: none;
      opacity: 0;
      filter: url(#dstack-optical-refract);
      mask-image: url("{plate_uri}");
      -webkit-mask-image: url("{plate_uri}");
      mask-repeat: no-repeat;
      -webkit-mask-repeat: no-repeat;
      mask-position: center;
      -webkit-mask-position: center;
      mask-size: {"cover" if bg_plate_uri else "contain"};
      -webkit-mask-size: {"cover" if bg_plate_uri else "contain"};
      mix-blend-mode: {z2_optical_blend};
    }}
    .poster-stage.optical-pass .z2-refract-layer {{
      opacity: 0.72;
    }}
    .layout-didone-bleed {{
      align-items: flex-start;
      justify-content: center;
      padding: 0;
    }}
    .layout-didone-bleed .z2-title {{
      font-family: var(--didone);
      font-size: clamp(68px, 24cqw, 168px);
      font-weight: 400;
      line-height: 0.78;
      letter-spacing: -0.04em;
      text-transform: uppercase;
      margin-top: -0.06em;
      white-space: nowrap;
      text-align: center;
    }}
    .layout-stacked-column {{
      align-items: stretch;
      justify-content: flex-start;
      padding: 4% 4% 4% 3.5%;
    }}
    .layout-stacked-column .z2-title {{
      font-family: var(--sans);
      font-size: clamp(56px, 19cqw, 134px);
      font-weight: 900;
      line-height: 0.84;
      letter-spacing: -0.05em;
      text-transform: uppercase;
      max-width: 68%;
      word-break: break-word;
    }}
    .layout-swiss-vertical {{
      align-items: flex-start;
      justify-content: flex-start;
      padding: 6% 5%;
    }}
    .layout-swiss-vertical .z2-title {{
      font-family: var(--didone);
      font-size: clamp(48px, 15cqw, 108px);
      font-weight: 400;
      line-height: 0.9;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      writing-mode: vertical-rl;
      padding-left: 10px;
      border-left: 2px solid var(--accent);
    }}
    .layout-wedge-italic {{
      align-items: center;
      justify-content: center;
      padding: 0 4%;
    }}
    .layout-wedge-italic .z2-title {{
      font-family: var(--didone);
      font-style: italic;
      font-size: clamp(58px, 20cqw, 140px);
      font-weight: 400;
      line-height: 0.88;
      letter-spacing: -0.02em;
      transform: rotate(-11deg) translateY(-10%);
      text-align: center;
    }}

    /* Z3: Embedded Alpha-Cutout Plate physically breaking Z2 */
    .plane-z3 {{
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 7% 6% 8%;
      pointer-events: none;
    }}
    .plane-z3.full-bleed-plate {{
      padding: 0;
    }}
    .z3-plate {{
      max-width: 92%;
      max-height: 86%;
      width: auto;
      height: auto;
      object-fit: contain;
      display: block;
      mix-blend-mode: {final_blend};
      filter: drop-shadow(0 20px 36px rgba(0, 0, 0, 0.34));
    }}
    .plane-z3.full-bleed-plate .z3-plate {{
      max-width: 100%;
      max-height: 100%;
      width: 100%;
      height: 100%;
      object-fit: cover;
      filter: none;
    }}

    /* Z4: Front-Interleave Vector Rule + Razor-Sharp Micro-Colophon */
    .plane-z4 {{ pointer-events: none; overflow: hidden; }}
    .z4-layer {{ position: relative; width: 100%; height: 100%; }}
    .z4-svg {{ position: absolute; inset: 0; width: 100%; height: 100%; display: block; }}
    .z4-caption {{
      font-family: var(--mono);
      font-size: clamp(9px, 2.05cqw, 12px);
      font-weight: 700;
      letter-spacing: 0.14em;
      text-transform: uppercase;
    }}
    .z4-specimen-meta {{
      position: absolute;
      left: 6.2%;
      right: 6.2%;
      bottom: 7.4%;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      font-family: var(--mono);
      font-size: clamp(8.5px, 1.9cqw, 11px);
      letter-spacing: 0.12em;
    }}
    .z4-serial {{ opacity: 0.72; }}
    .z4-top-bar {{
      position: absolute;
      top: 4.2%;
      left: 5.5%;
      right: 5.5%;
      padding-bottom: 6px;
      border-bottom: 1px solid;
      display: flex;
      justify-content: space-between;
      font-family: var(--mono);
      font-size: clamp(8.5px, 1.85cqw, 10.5px);
      letter-spacing: 0.14em;
    }}
    .z4-cross-rule {{
      position: absolute;
      left: 5.5%;
      right: 5.5%;
      top: 72%;
      height: 2px;
      opacity: 0.9;
    }}
    .z4-foot {{
      position: absolute;
      left: 5.5%;
      right: 5.5%;
      bottom: 4.5%;
      padding-top: 7px;
      border-top: 1px solid;
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      gap: 10px;
      font-family: var(--mono);
      font-size: clamp(8.5px, 1.85cqw, 10.5px);
      letter-spacing: 0.12em;
    }}
    .z4-tag {{ opacity: 0.72; }}
    .z4-spec-bar {{
      position: absolute;
      left: 5.5%;
      right: 5.5%;
      bottom: 5.6%;
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-family: var(--mono);
      font-size: clamp(8.5px, 1.85cqw, 10.5px);
      letter-spacing: 0.12em;
    }}
    .z4-min-rule {{
      position: absolute;
      left: 6%;
      bottom: 10.5%;
      width: 24%;
      height: 2px;
    }}
    .z4-min-colophon {{
      position: absolute;
      left: 6%;
      bottom: 6%;
    }}

    /* Z5: Unifying Analog Film Grain (active in Optical Pass) */
    .plane-z5 {{
      pointer-events: none;
      overflow: hidden;
      opacity: 0;
      mix-blend-mode: soft-light;
    }}
    .poster-stage.optical-pass .plane-z5 {{
      opacity: 0.24;
    }}
    .z5-film-grain {{
      width: 100%;
      height: 100%;
      display: block;
    }}

    @media (max-width: 780px) {{
      .plane-callout {{ display: none; }}
      .wcag-badge {{ margin-left: 0; }}
    }}
  </style>
</head>
<body>
  <svg width="0" height="0" style="position:absolute;width:0;height:0;overflow:hidden;" aria-hidden="true">
    <defs>
      <filter id="dstack-optical-refract" x="-10%" y="-10%" width="120%" height="120%" color-interpolation-filters="sRGB">
        {refract_filter_body}
      </filter>
    </defs>
  </svg>

  <header class="toolbar" role="toolbar" aria-label="Z-Sandwich Controls">
    <div class="tb-group">
      <label class="tb-label" for="ctrl-explode">3D Explode</label>
      <input id="ctrl-explode" class="tb-range" type="range" min="0" max="100" value="0" />
      <span id="ctrl-explode-val" class="tb-val">0%</span>
    </div>
    <div class="tb-group">
      <button id="btn-notan" class="tb-btn" type="button" aria-pressed="false" title="Toggle Grayscale Two-Value Notan [G]">[G] Notan</button>
      <button id="btn-optical" class="tb-btn{opt_btn_cls}" type="button" aria-pressed="{opt_aria}" title="Toggle Obsessive Optical-Pass (multiply ink + feDisplacementMap refraction + Z5 grain) [O]">[O] Optical Pass</button>
    </div>
    <div class="tb-group" role="group" aria-label="Plane Visibility">
      <span class="tb-label">Planes</span>
      <button class="tb-btn plane-btn active" type="button" data-plane="z0" aria-pressed="true">Z0</button>
      <button class="tb-btn plane-btn active" type="button" data-plane="z1" aria-pressed="true">Z1</button>
      <button class="tb-btn plane-btn active" type="button" data-plane="z2" aria-pressed="true">Z2</button>
      <button class="tb-btn plane-btn active" type="button" data-plane="z3" aria-pressed="true">Z3</button>
      <button class="tb-btn plane-btn active" type="button" data-plane="z4" aria-pressed="true">Z4</button>
      <button class="tb-btn plane-btn active" type="button" data-plane="z5" aria-pressed="true">Z5</button>
    </div>
    <div class="tb-group">
      <label class="tb-label" for="ctrl-title">Title</label>
      <input id="ctrl-title" class="tb-input tb-input-title" type="text" value="{title_esc}" />
    </div>
    <div class="tb-group">
      <label class="tb-label" for="ctrl-caption">Caption</label>
      <input id="ctrl-caption" class="tb-input tb-input-cap" type="text" value="{caption_esc}" />
    </div>
    <div class="tb-group">
      <label class="tb-label" for="ctrl-blend">Blend</label>
      <select id="ctrl-blend" class="tb-select">{blend_opts}</select>
    </div>
    <div class="wcag-badge {wcag_cls}" title="WCAG 2.1 contrast between ink {final_ink_hex} and substrate {base_hex}">
      <span class="wcag-swatch" style="background:{final_ink_hex};"></span>
      <span class="wcag-swatch" style="background:{base_hex};"></span>
      <span>WCAG {wcag_ratio:.2f}:1 &middot; {wcag_tier}</span>
    </div>
  </header>

  <main class="workbench">
    <section id="poster-stage" class="poster-stage{stage_optical_cls}" aria-label="5-Plane Hybrid Z-Sandwich Composition">
      <div id="poster-3d" class="poster-3d">
        <div class="z-plane plane-z0" data-plane-idx="0">
          {bg_plate_html}
          <svg class="z0-grain" viewBox="0 0 300 400" preserveAspectRatio="none" aria-hidden="true">
            <filter id="dstack-grain">
              <feTurbulence type="fractalNoise" baseFrequency="{sub_cfg["grain_freq"]}" numOctaves="3" stitchTiles="stitch" />
              <feColorMatrix type="saturate" values="0" />
            </filter>
            <rect width="100%" height="100%" filter="url(#dstack-grain)" />
          </svg>
          <span class="plane-callout callout-z0">Z0 SUBSTRATE</span>
        </div>

        <div class="z-plane plane-z1" data-plane-idx="1">
          {z1_svg}
          <span class="plane-callout callout-z1">Z1 GRAPHIC</span>
        </div>

        <div class="z-plane plane-z2 layout-{final_type_layout}" data-plane-idx="2">
          <h1 id="z2-title-text" class="z2-title" contenteditable="true" spellcheck="false">{title_esc}</h1>
          <div class="z2-refract-layer layout-{final_type_layout}" aria-hidden="true">
            <span id="z2-title-refract" class="z2-title">{title_esc}</span>
          </div>
          <span class="plane-callout callout-z2">Z2 DISPLAY TYPE</span>
        </div>

        <div class="z-plane plane-z3{z3_mode_cls}" data-plane-idx="3">
          <img id="z3-plate-img" class="z3-plate" src="{plate_uri}" alt="{title_esc} alpha plate" draggable="false" />
          <span class="plane-callout callout-z3">Z3 ALPHA PLATE</span>
        </div>

        <div class="z-plane plane-z4" data-plane-idx="4">
          {z4_html}
          <span class="plane-callout callout-z4">Z4 FRONT RULE</span>
        </div>

        <div class="z-plane plane-z5" data-plane-idx="5">
          <svg class="z5-film-grain" viewBox="0 0 300 400" preserveAspectRatio="none" aria-hidden="true">
            <filter id="dstack-z5-film">
              <feTurbulence type="fractalNoise" baseFrequency="0.82" numOctaves="2" stitchTiles="stitch" />
              <feColorMatrix type="saturate" values="0" />
            </filter>
            <rect width="100%" height="100%" filter="url(#dstack-z5-film)" />
          </svg>
          <span class="plane-callout callout-z5">Z5 FILM UNIFIER</span>
        </div>
      </div>
    </section>
  </main>

  <script>
    (function () {{
      const stage = document.getElementById("poster-stage");
      const poster3d = document.getElementById("poster-3d");
      const planes = Array.from(document.querySelectorAll(".z-plane"));
      const callouts = Array.from(document.querySelectorAll(".plane-callout"));
      const explodeRange = document.getElementById("ctrl-explode");
      const explodeVal = document.getElementById("ctrl-explode-val");
      const btnNotan = document.getElementById("btn-notan");
      const btnOptical = document.getElementById("btn-optical");
      const titleInput = document.getElementById("ctrl-title");
      const titleNode = document.getElementById("z2-title-text");
      const titleRefract = document.getElementById("z2-title-refract");
      const captionInput = document.getElementById("ctrl-caption");
      const captionNode = document.getElementById("z4-caption-text");
      const blendSelect = document.getElementById("ctrl-blend");
      const plateImg = document.getElementById("z3-plate-img");
      const planeButtons = Array.from(document.querySelectorAll(".plane-btn"));

      function updateExplode(pct) {{
        const t = Math.max(0, Math.min(100, Number(pct) || 0)) / 100;
        explodeVal.textContent = Math.round(t * 100) + "%";
        const rx = (t * 14).toFixed(2);
        const ry = (-t * 36).toFixed(2);
        const sc = (1 - t * 0.14).toFixed(3);
        poster3d.style.transform = `rotateX(${{rx}}deg) rotateY(${{ry}}deg) scale(${{sc}})`;
        planes.forEach((el) => {{
          const idx = Number(el.dataset.planeIdx || 0);
          const tz = ((idx - 2) * t * 56).toFixed(1);
          el.style.transform = `translateZ(${{tz}}px)`;
        }});
        const labelOpacity = Math.min(1, t * 2.4).toFixed(2);
        const labelShift = ((1 - Math.min(1, t * 2.0)) * -10).toFixed(1);
        callouts.forEach((el) => {{
          el.style.opacity = labelOpacity;
          el.style.transform = `translateX(${{labelShift}}px)`;
        }});
      }}

      explodeRange.addEventListener("input", (e) => updateExplode(e.target.value));

      function toggleNotan() {{
        const on = stage.classList.toggle("notan-mode");
        btnNotan.classList.toggle("active", on);
        btnNotan.setAttribute("aria-pressed", String(on));
      }}
      btnNotan.addEventListener("click", toggleNotan);

      function toggleOptical() {{
        const on = stage.classList.toggle("optical-pass");
        btnOptical.classList.toggle("active", on);
        btnOptical.setAttribute("aria-pressed", String(on));
      }}
      btnOptical.addEventListener("click", toggleOptical);

      document.addEventListener("keydown", (e) => {{
        const tag = (e.target && e.target.tagName) ? e.target.tagName.toLowerCase() : "";
        if (tag === "input" || tag === "textarea" || tag === "select" || (e.target && e.target.isContentEditable)) {{
          return;
        }}
        if (!e.metaKey && !e.ctrlKey && !e.altKey && e.key.toLowerCase() === "g") {{
          e.preventDefault();
          toggleNotan();
        }} else if (!e.metaKey && !e.ctrlKey && !e.altKey && e.key.toLowerCase() === "o") {{
          e.preventDefault();
          toggleOptical();
        }}
      }});

      planeButtons.forEach((btn) => {{
        btn.addEventListener("click", () => {{
          const key = btn.dataset.plane;
          const target = document.querySelector(".plane-" + key);
          if (!target) return;
          const hidden = target.classList.toggle("plane-hidden");
          btn.classList.toggle("active", !hidden);
          btn.classList.toggle("off", hidden);
          btn.setAttribute("aria-pressed", String(!hidden));
        }});
      }});

      titleInput.addEventListener("input", (e) => {{
        titleNode.textContent = e.target.value;
        if (titleRefract) titleRefract.textContent = e.target.value;
      }});
      titleNode.addEventListener("input", () => {{
        const txt = titleNode.textContent || "";
        titleInput.value = txt;
        if (titleRefract) titleRefract.textContent = txt;
      }});
      captionInput.addEventListener("input", (e) => {{
        if (captionNode) captionNode.textContent = e.target.value;
      }});
      blendSelect.addEventListener("change", (e) => {{
        plateImg.style.mixBlendMode = e.target.value;
      }});
    }})();
  </script>
</body>
</html>
"""

    out_path = Path(out_html)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    html_bytes = html_doc.encode("utf-8")
    out_path.write_bytes(html_bytes)

    return {
        "ok": True,
        "command": "sandwich",
        "out_html": str(out_path),
        "title": final_title,
        "substrate": final_substrate,
        "geometry": final_geometry,
        "type_layout": final_type_layout,
        "ink_hex": final_ink_hex,
        "blend": final_blend,
        "front_rule": final_front_rule,
        "bg_plate": str(bg_plate) if bg_plate is not None else None,
        "optical_pass": bool(optical_pass),
        "normal_map": normal_source,
        "wcag_contrast": wcag_ratio,
        "plate_size": [orig_w, orig_h],
        "bytes": len(html_bytes),
    }


# ---------------------------------------------------------------------------
# CLI Argument Parser & Entry Point
# ---------------------------------------------------------------------------


def _load_json_file(path: str | Path) -> Any:
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"JSON file not found: {p}")
    return json.loads(p.read_text(encoding="utf-8"))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dstack_cli.py",
        description="Art-direct a brief, compare proofs, apply scoped revisions and verify the rendered result.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # 1. lint-critique
    p_lint = sub.add_parser(
        "lint-critique",
        help="Reject unanchored empty adjectives (and optional --unslop AI prose tells) in critique text.",
    )
    p_lint.add_argument("file", nargs="?", help="Path to critique text file.")
    p_lint.add_argument("--text", help="Inline critique text to lint.")
    p_lint.add_argument(
        "--unslop",
        action="store_true",
        help="Also reject AI design-review slop vocabulary, abstract metaphor nouns, and filler phrases.",
    )

    # 2. contrast
    p_contrast = sub.add_parser(
        "contrast",
        help="Compute WCAG 2.1 contrast ratio, CIE76 Lab ΔE, pass flags, and suggested fg hex.",
    )
    p_contrast.add_argument("fg_hex", help="Foreground color hex (e.g. #1B1A17).")
    p_contrast.add_argument("bg_hex", help="Background color hex (e.g. #F4F1EA).")
    p_contrast.add_argument(
        "--json",
        action="store_true",
        help="Emit structured JSON output (default output format).",
    )

    # 3. pixel-audit
    p_audit = sub.add_parser(
        "pixel-audit",
        help="Measure perceptual image stats (luma, grain, palette, calm ground, accent, hue clusters, ΔE, entropy).",
    )
    p_audit.add_argument("image", help="Path to PNG/JPG/WebP image to audit.")
    p_audit.add_argument(
        "--preset",
        choices=sorted(AUDIT_PRESETS.keys()),
        default="minimal",
        help="Domain Tier 1 preset: minimal (default), editorial, chromatic-poster, dense-instrument, expressive-narrative, or atelier-world.",
    )
    p_audit.add_argument(
        "--min-calm",
        type=float,
        default=None,
        help="Tier 1 minimum calm_ground_ratio (defaults from --preset; 0.55 for minimal).",
    )
    p_audit.add_argument(
        "--max-accent",
        type=float,
        default=None,
        help="Tier 1 maximum high-chroma accent_share (defaults from --preset; 0.02 for minimal).",
    )
    p_audit.add_argument(
        "--min-grain",
        type=float,
        default=None,
        help="Tier 1 minimum background micro-grain std (defaults from --preset; 0.0 for minimal).",
    )
    p_audit.add_argument(
        "--max-hue-clusters",
        type=int,
        default=None,
        help="Tier 1 maximum distinct high-chroma Lab hue peaks (e.g. 2 for disciplined chromatic dyads).",
    )
    p_audit.add_argument(
        "--override",
        action="append",
        default=[],
        help="Declared Tier 1 override contract key=val[:reason] (repeatable).",
    )

    # 4. blind-pack
    p_pack = sub.add_parser(
        "blind-pack",
        help="Deterministically pack 2 to 6 candidate images into a leak-free CANDIDATE X..U sheet.",
    )
    p_pack.add_argument(
        "paths",
        nargs="+",
        metavar="IMG ... OUT_DIR",
        help="2 to 6 candidate image paths followed by output directory.",
    )
    p_pack.add_argument(
        "--seed", type=int, default=42, help="Deterministic shuffle seed (default: 42)."
    )
    p_pack.add_argument(
        "--label-a", default="specific", help="Hidden label for A in 2-image mode (default: specific)."
    )
    p_pack.add_argument(
        "--label-b",
        default="generalized",
        help="Hidden label for B in 2-image mode (default: generalized).",
    )
    p_pack.add_argument(
        "--labels",
        help="Comma-separated hidden labels matching image count for 2-6 candidates.",
    )

    # 5. comp-sheet
    p_comp = sub.add_parser(
        "comp-sheet",
        help="Generate a self-contained, zero-CDN <agent-embed> interactive Comp-Sheet Arena HTML.",
    )
    p_comp.add_argument("images", nargs="*", help="Two or more candidate image paths.")
    p_comp.add_argument("--manifest", help="Capture the actual editable HTML directions from a project manifest instead of supplying images.")
    p_comp.add_argument("--out", required=True, help="Output HTML file path.")
    p_comp.add_argument("--titles", help='Comma-separated titles (e.g. "Proven,Cross-Hybrid,Wildcard").')
    p_comp.add_argument("--notes", help='Pipe-separated per-candidate notes (e.g. "n1|n2|n3").')
    p_comp.add_argument(
        "--blind",
        action="store_true",
        help="Seal into deterministic CANDIDATE X..U with all titles/notes/filenames stripped.",
    )
    p_comp.add_argument("--seed", type=int, default=42, help="Deterministic seed for --blind mode.")
    p_comp.add_argument(
        "--key-out",
        help="Path to write answer_key.json in --blind mode (default: sibling answer_key.json).",
    )
    p_comp.add_argument(
        "--title",
        default="Comp-Sheet Arena",
        help='Arena header title in non-blind mode (default: "Comp-Sheet Arena").',
    )

    # 6. grade-ab
    p_grade = sub.add_parser(
        "grade-ab",
        help="Unseal single/multi-case or dual-pass swapped blind verdicts and emit KEEP/REVERT/TUNE.",
    )
    p_grade.add_argument("--verdict", required=True, help="Path to blind verdict JSON.")
    p_grade.add_argument("--key", required=True, help="Path to answer_key.json.")
    p_grade.add_argument("--metrics-a", help="Optional path to Candidate A metrics JSON.")
    p_grade.add_argument("--metrics-b", help="Optional path to Candidate B metrics JSON.")

    # 7. diversity-check
    p_div = sub.add_parser(
        "diversity-check",
        help="Audit portfolio perceptual diversity (palette ΔE, polarity spread, operator entropy).",
    )
    p_div.add_argument(
        "paths",
        nargs="+",
        help="Two or more image paths, or directories containing images.",
    )
    p_div.add_argument(
        "--min-palette-de",
        type=float,
        default=14.0,
        help="Minimum mean pairwise palette chord ΔE (default: 14.0).",
    )
    p_div.add_argument(
        "--min-polarity-spread",
        type=float,
        default=0.0,
        help="Minimum light/dark polarity balance spread in [0.0, 1.0] (default: 0.0).",
    )
    p_div.add_argument(
        "--operators-json",
        help="Optional JSON file listing primary operators per prompt to check operator entropy.",
    )

    # 8. ledger
    p_ledger = sub.add_parser(
        "ledger",
        help="Append to, summarize, or diagnose an append-only JSONL visual decision ledger.",
    )
    p_ledger.add_argument("ledger_path", help="Path to JSONL ledger file.")
    ledger_sub = p_ledger.add_subparsers(dest="ledger_cmd", required=True)

    p_add = ledger_sub.add_parser("add", help="Append a kept/reverted hypothesis entry.")
    p_add.add_argument("--rule", required=True, help="Grammar rule ID (e.g. O3, T1-calm-ground, M50).")
    p_add.add_argument("--hypothesis", required=True, help="Single-variable hypothesis tested.")
    p_add.add_argument("--verdict", required=True, choices=["kept", "reverted"], help="Outcome verdict.")
    p_add.add_argument("--before", help="Optional before image/artifact path.")
    p_add.add_argument("--after", help="Optional after image/artifact path.")
    p_add.add_argument("--operators", help="Optional comma-separated operators (e.g. reframe,light-lift).")
    p_add.add_argument("--palette", help="Optional comma-separated hex chord (e.g. #F4F1EA,#1B1A17).")
    p_add.add_argument("--override", help="Optional declared Tier 1 override contract (rule=contract).")
    p_add.add_argument("--premise", help="Optional underlying design premise assumed by this iteration.")
    p_add.add_argument("--delta-e", type=float, help="Optional measured CIE76 ΔE shift from pixel-diff.")

    ledger_sub.add_parser(
        "stats",
        help="Summarize keep rate, failing rules, habit warning, and premise-breaker warning.",
    )
    ledger_sub.add_parser(
        "diagnose",
        help="Mine recurring mistake classes, premise-breaker stops, habit streaks, and override fatigue.",
    )
    p_etsv = ledger_sub.add_parser(
        "export-tsv",
        help="Export JSONL visual decision ledger into pstack decisions.tsv format.",
    )
    p_etsv.add_argument("--out", required=True, help="Output path for pstack decisions.tsv file.")

    # 9. pixel-diff
    p_diff = sub.add_parser(
        "pixel-diff",
        help="Compute CIE76 Lab perceptual diff, changed_box_2d, parity gates, and optional heatmap PNG.",
    )
    p_diff.add_argument("before", help="Path to baseline/before image.")
    p_diff.add_argument("after", help="Path to candidate/after image.")
    p_diff.add_argument(
        "--de-threshold",
        type=float,
        default=2.3,
        help="CIE76 ΔE JND threshold counting a pixel as changed (default: 2.3).",
    )
    p_diff.add_argument(
        "--max-mean-de",
        type=float,
        help="Optional maximum allowed mean ΔE (e.g. 0.0 for strict visual parity).",
    )
    p_diff.add_argument(
        "--max-changed-pct",
        type=float,
        help="Optional maximum allowed percentage of pixels above ΔE threshold (0..100).",
    )
    p_diff.add_argument(
        "--expect-change",
        action="store_true",
        help="Fail if zero pixels changed (catches no-op look-dev edits).",
    )
    p_diff.add_argument(
        "--out-heatmap",
        help="Optional output path for a perceptual ΔE diff heatmap PNG.",
    )

    # 10. blind-lint
    p_blint = sub.add_parser(
        "blind-lint",
        help="Scan prompts, files, or directories for blinding & contamination leaks.",
    )
    p_blint.add_argument("path", nargs="?", help="File or directory path to scan.")
    p_blint.add_argument("--text", help="Inline prompt/packet text to scan.")
    p_blint.add_argument(
        "--mode",
        choices=["candidate", "judge"],
        default="candidate",
        help="Blinding profile: 'candidate' (meta-eval + chain cues) or 'judge' (models + variant labels).",
    )
    p_blint.add_argument(
        "--forbidden-terms",
        help="Optional comma-separated extra forbidden terms (filenames, custom titles, branch names).",
    )

    # 11. crop-cell
    p_crop = sub.add_parser(
        "crop-cell",
        help="Extract a single clean visual-truth cell or split all cells from a contact sheet.",
    )
    p_crop.add_argument("sheet", help="Path to MxN contact sheet image.")
    p_crop.add_argument("--rows", type=int, default=3, help="Grid rows (default: 3).")
    p_crop.add_argument("--cols", type=int, default=3, help="Grid columns (default: 3).")
    p_crop.add_argument("--cell", type=int, help="1-based cell index to extract (reading order).")
    p_crop.add_argument(
        "--split-all",
        action="store_true",
        help="Split all cells into cell_01.png .. cell_NN.png inside --out-dir.",
    )
    p_crop.add_argument("--out", help="Output PNG path when using --cell.")
    p_crop.add_argument("--out-dir", help="Output directory when using --split-all.")
    p_crop.add_argument(
        "--trim-margin",
        type=float,
        default=0.04,
        help="Fractional gutter trim on left/right/top of each cell (default: 0.04).",
    )
    p_crop.add_argument(
        "--trim-bottom",
        type=float,
        default=0.12,
        help="Fractional bottom trim to strip cell index numbers (default: 0.12).",
    )
    p_crop.add_argument(
        "--no-auto-trim",
        action="store_true",
        help="Disable automatic trimming of pure-white outer borders.",
    )
    p_crop.add_argument(
        "--grayscale",
        action="store_true",
        help="Convert cropped cell(s) to grayscale luminance skeletons.",
    )

    # 12. safe-zone
    p_safe = sub.add_parser(
        "safe-zone",
        help="Verify exact aspect ratio and optionally render deterministic safe-zone overlay PNG.",
    )
    p_safe.add_argument("image", help="Path to rendered image.")
    p_safe.add_argument(
        "--ratio",
        default="3:4",
        help="Target aspect ratio W:H or float (default: 3:4).",
    )
    p_safe.add_argument(
        "--tolerance",
        type=float,
        default=0.03,
        help="Allowed fractional aspect ratio tolerance (default: 0.03 = 3%%).",
    )
    p_safe.add_argument(
        "--margin-pct",
        type=float,
        default=6.0,
        help="Safe inner margin percentage on all edges (default: 6.0).",
    )
    p_safe.add_argument(
        "--top-band-pct",
        type=float,
        default=0.0,
        help="Reserved top UI/masthead band height percentage (default: 0.0).",
    )
    p_safe.add_argument(
        "--bottom-band-pct",
        type=float,
        default=0.0,
        help="Reserved bottom UI/billing-block band height percentage (default: 0.0).",
    )
    p_safe.add_argument(
        "--out-overlay",
        help="Optional path to save deterministic safe-zone overlay PNG.",
    )

    # 13. collide
    p_col = sub.add_parser(
        "collide",
        help="Generate N polar-opposite combinatorial aesthetic recipes and a 1-shot 3x3 contact-sheet prompt.",
    )
    p_col.add_argument("--subject", required=True, help="Core subject/topic to collide across polar axes.")
    p_col.add_argument("--n", type=int, default=9, help="Number of combinatorial cells (2..12, default: 9).")
    p_col.add_argument("--seed", type=int, default=42, help="Deterministic seed (default: 42).")
    p_col.add_argument(
        "--ledger",
        help="Optional visual-ledger JSONL path so collide downweights overused operators.",
    )
    p_col.add_argument(
        "--titles",
        help="Optional comma-separated 1-word exact titles for the generated cells.",
    )
    p_col.add_argument(
        "--mode",
        choices=["poster", "world"],
        default="poster",
        help="Collision domain: 'poster' (typographic cover concepts, default) or 'world' (wordless tactile/fine-art staging).",
    )
    p_col.add_argument(
        "--dna",
        default=None,
        help="Optional World DNA JSON path from `dna extract` to anchor pigment chords and lighting.",
    )
    p_col.add_argument("--out-json", help="Optional output path to save combinatorial recipes JSON.")

    # 14. matte
    p_matte = sub.add_parser(
        "matte",
        help="Extract a clean alpha-cutout RGBA plate (PNG/WebP) from a pure black or white background.",
    )
    p_matte.add_argument("image", help="Path to source image on pure black or white background.")
    p_matte.add_argument(
        "--out", required=True, help="Output RGBA plate path (.png or .webp)."
    )
    p_matte.add_argument(
        "--mode",
        choices=["optical", "solid"],
        default="solid",
        help="Keying mode: 'solid' (default, 2-pass exterior BFS + close) or 'optical' (smooth translucent alpha).",
    )
    p_matte.add_argument(
        "--bg",
        choices=["black", "white"],
        default="black",
        help="Source plate background polarity: 'black' (default) or 'white'.",
    )
    p_matte.add_argument(
        "--threshold",
        type=int,
        default=10,
        help="Background matte floor threshold in [0, 254] (default: 10).",
    )
    p_matte.add_argument(
        "--feather",
        type=float,
        default=0.8,
        help="Gaussian edge feather radius in px for solid mode (default: 0.8).",
    )
    p_matte.add_argument(
        "--max-dim",
        type=int,
        default=0,
        help="Optional max output dimension in px preserving aspect ratio via LANCZOS (default: 0 = original).",
    )
    p_matte.add_argument(
        "--quality",
        type=int,
        default=86,
        help="WebP compression quality in [1, 100] when --out ends with .webp (default: 86).",
    )
    p_matte.add_argument(
        "--b64-out",
        help="Optional path to write inline data:image/...;base64,... URI text.",
    )

    # 15. sandwich
    p_sand = sub.add_parser(
        "sandwich",
        help="Compose a self-contained, zero-CDN 5-Plane Hybrid Z-Sandwich interactive HTML artifact.",
    )
    p_sand.add_argument("--plate", default=None, help="Path to foreground plate image (PNG/WebP/JPG).")
    p_sand.add_argument("--scenes-json", default=None, help="Optional multi-scene 2.5D parallax JSON (z_scene/z_mid/z_near).")
    p_sand.add_argument("--brand", default=None, help="Optional brand wordmark for --scenes-json corner chrome.")
    p_sand.add_argument("--out", required=True, help="Output self-contained HTML artifact path.")
    p_sand.add_argument(
        "--title",
        default=None,
        help='Monumental Z2 display title (default: "DRIFT", or from --recipe-json).',
    )
    p_sand.add_argument(
        "--caption",
        default=None,
        help='Z4 front-interleave micro-colophon caption (default: "FIG. 01 // Z-SANDWICH").',
    )
    p_sand.add_argument(
        "--substrate",
        choices=list(_SANDWICH_SUBSTRATES.keys()),
        default=None,
        help="Z0 procedural substrate: obsidian (default), cotton, concrete, or klein.",
    )
    p_sand.add_argument(
        "--geometry",
        choices=list(_SANDWICH_GEOMETRIES),
        default=None,
        help="Z1 inline SVG graphic field (default: vermilion-disc).",
    )
    p_sand.add_argument(
        "--type-layout",
        choices=list(_SANDWICH_TYPE_LAYOUTS),
        default=None,
        help="Z2 monumental display typography layout (default: didone-bleed).",
    )
    p_sand.add_argument(
        "--ink-hex",
        default=None,
        help='Primary ink hex color for Z2/Z4 (default: "#F7F5EF" on dark substrates, "#161513" on cotton).',
    )
    p_sand.add_argument(
        "--blend",
        choices=list(_SANDWICH_BLENDS),
        default=None,
        help="Initial Z3 CSS mix-blend-mode: normal (default), screen, multiply, or difference.",
    )
    p_sand.add_argument(
        "--front-rule",
        choices=list(_SANDWICH_FRONT_RULES),
        default=None,
        help="Z4 front-interleave vector rule & colophon style (default: specimen-index).",
    )
    p_sand.add_argument(
        "--recipe-json",
        default=None,
        help="Optional collide --out-json or recipe JSON file supplying default parameters.",
    )
    p_sand.add_argument(
        "--bg-plate",
        default=None,
        help="Optional full-bleed de-occluded Z0 background plate image (e.g. L0 from decompose).",
    )
    p_sand.add_argument(
        "--optical-pass",
        action="store_true",
        help="Enable Obsessive Optical-Pass (multiply ink absorption, normal-map feDisplacementMap refraction behind Z3, unifying Z5 film grain).",
    )
    p_sand.add_argument(
        "--normal-map",
        default=None,
        help="Optional tangent-space normal map PNG driving Z2 optical refraction (auto-extracted from --plate if --optical-pass is set).",
    )

    # 16. relief
    p_rel = sub.add_parser(
        "relief",
        help="Extract Sobel tangent-space Normal, Pseudo-Depth, and Micro-Roughness maps from a 2D plate.",
    )
    p_rel.add_argument("image", help="Path to source 2D image or RGBA cutout.")
    p_rel.add_argument("--out-dir", required=True, help="Output directory for *_normal.png, *_depth.png, *_roughness.png.")
    p_rel.add_argument("--prefix", help="Optional filename prefix (defaults to input stem).")
    p_rel.add_argument("--strength", type=float, default=2.6, help="Sobel normal bump strength (default: 2.6).")
    p_rel.add_argument("--max-dim", type=int, default=0, help="Optional max output dimension in px (default: 0 = original).")
    p_rel.add_argument("--b64-json", help="Optional path to write compact base64 PNG URIs JSON.")
    p_rel.add_argument("--backend", choices=["local", "gemini"], default="local", help="Normal/depth map backend: local (Sobel, default) or gemini (NB3 3D perception).")
    p_rel.add_argument("--model", default="gemini-nano-banana-3", help="Gemini model ID when --backend gemini (default: gemini-nano-banana-3).")

    # 17. taste
    p_taste = sub.add_parser(
        "taste",
        help="Manage Personal Taste Manifold (T+ canon / T- slop / H history), score candidates, or compute antipode jumps.",
    )
    p_taste.add_argument("manifold_path", help="Path to JSON taste manifold file.")
    taste_sub = p_taste.add_subparsers(dest="taste_cmd", required=True)

    p_tadd = taste_sub.add_parser("add", help="Embed and add an image anchor to T+ (positive), T- (negative), or history.")
    p_tadd.add_argument("image", help="Path to anchor image.")
    p_tadd.add_argument(
        "--pole",
        choices=["positive", "negative", "history"],
        default="positive",
        help="Manifold pole: positive (T+ canon), negative (T- slop), or history (H portfolio).",
    )
    p_tadd.add_argument("--label", help="Optional short anchor label (defaults to image stem).")
    p_tadd.add_argument("--notes", default="", help="Optional craft rationale note.")
    p_tadd.add_argument(
        "--backend",
        choices=["auto", "local", "gemini"],
        default="auto",
        help="Embedding backend: auto (default), local (64-dim Perceptual Craft Vector), or gemini (gemini-embedding-2).",
    )

    p_tscore = taste_sub.add_parser("score", help="Score a candidate plate against T+ attraction, T- slop, and H novelty.")
    p_tscore.add_argument("image", help="Path to candidate image.")
    p_tscore.add_argument("--lambda-slop", type=float, default=0.85, help="T- slop repulsion weight (default: 0.85).")
    p_tscore.add_argument("--alpha-history", type=float, default=0.25, help="History similarity penalty weight (default: 0.25).")
    p_tscore.add_argument("--backend", choices=["auto", "local", "gemini"], default="auto", help="Embedding backend.")

    p_tant = taste_sub.add_parser("antipode", help="Compute an antipode vector jumping out of T- slop and portfolio ruts.")
    p_tant.add_argument("--anchor-a", help="Optional first positive anchor label/id.")
    p_tant.add_argument("--anchor-b", help="Optional second positive anchor label/id.")
    p_tant.add_argument("--backend", choices=["auto", "local", "gemini"], default="auto", help="Embedding backend.")

    # 18. jury
    p_jury = sub.add_parser(
        "jury",
        help="Run calibrated confidence-gated jury (local-calibrated-v6 or gemini-decision-1) emitting studio action route.",
    )
    p_jury.add_argument("image", help="Path to candidate plate or screenshot.")
    p_jury.add_argument("--compare", help="Optional second candidate path to check pairwise taste ambiguity margin.")
    p_jury.add_argument("--manifold", help="Optional taste manifold JSON to fold T+/T- TastePull into routing.")
    p_jury.add_argument("--genome", help="Optional Visual Genome JSON path to condition jury questions and overrides.")
    p_jury.add_argument(
        "--preset",
        choices=sorted(AUDIT_PRESETS.keys()),
        default="editorial",
        help="Perceptual audit preset (default: editorial).",
    )
    p_jury.add_argument("--backend", choices=["auto", "local", "gemini"], default="auto", help="Jury backend.")
    p_jury.add_argument("--high-conf", type=float, default=0.85, help="High confidence threshold (default: 0.85).")
    p_jury.add_argument("--low-conf", type=float, default=0.60, help="Low confidence threshold yielding to HUMAN_TASTE_PINUP (default: 0.60).")

    # 19. genome
    p_gen = sub.add_parser(
        "genome",
        help="Validate 6-gene Visual Genomes, check Attention Budgets (B=3.0), or evolve 3 orthogonal forks.",
    )
    gen_sub = p_gen.add_subparsers(dest="genome_cmd", required=True)
    gen_sub.add_parser("list-atoms", help="List all 6 axes, compatibility rules, polar tensions, and reference genomes.")
    p_gval = gen_sub.add_parser("validate", help="Validate a genome JSON against compatibility graph and budget.")
    p_gval.add_argument("genome_json", help="Path to genome JSON file.")
    p_gval.add_argument("--budget", type=float, default=3.0, help="Attention/Entropy budget ceiling (default: 3.0).")
    p_gevol = gen_sub.add_parser("evolve", help="Spawn 3 orthogonal Balanced-Tension forks (Exploit x Crossbreed x Transgression).")
    p_gevol.add_argument("--subject", required=True, help="Brief or subject theme.")
    p_gevol.add_argument("--mode", choices=["md-visual", "poster", "world"], default="md-visual", help="Fork topology mode.")
    p_gevol.add_argument("--directions", help="Authored directions or a saved pitch-worlds JSON result.")
    p_gevol.add_argument("--parent-genome", default=None, help="Optional reference parent genome ID for poster mode.")
    p_gevol.add_argument("--budget", type=float, default=3.0, help="Attention/Entropy budget ceiling (default: 3.0).")
    p_gevol.add_argument("--seed", type=int, default=2026, help="Deterministic PRNG seed.")
    p_gevol.add_argument("--out", default=None, help="Optional JSON output path.")

    # 20. md-ast
    p_mast = sub.add_parser(
        "md-ast",
        help="Parse Markdown spec files via unified/remark AST into deterministic AST stats and baseline IR.",
    )
    p_mast.add_argument("files", nargs="+", help="Markdown file path(s) to parse.")
    p_mast.add_argument("--out", default=None, help="Optional JSON output path for full parsed AST bundle.")
    p_mast.add_argument("--ir-out", default=None, help="Optional JSON output path for deterministic baseline IR.")

    # 21. precompute
    p_pre = sub.add_parser(
        "precompute",
        help="Pre-compute offline ELK layout, OKLCH/APCA tokens, OpenType paths, and d3-contour/polylabel data.",
    )
    p_pre.add_argument("--genome", required=True, help="Path to validated genome JSON.")
    p_pre.add_argument("--ir", required=True, help="Path to architectural doc_ir.json.")
    p_pre.add_argument("--out-dir", required=True, help="Output directory for precomputed_libs.json.")
    p_pre.add_argument("--hero-asset", default=None, help="Optional keyed RGBA cutout/plate copied as hero_asset.")

    # 22. dom-audit
    p_dom = sub.add_parser(
        "dom-audit",
        help="Audit HTML/SVG render in Playwright for console errors, overflow, rbush text overlaps, responsive widths, and a11y.",
    )
    p_dom.add_argument("html", help="Path to HTML file.")
    p_dom.add_argument("--viewport", default="1200x1600", help="Viewport WxH (default: 1200x1600).")
    p_dom.add_argument("--out-png", default=None, help="Optional screenshot PNG output path.")
    p_dom.add_argument(
        "--responsive",
        action="store_true",
        help="Sweep 3 standard widths (1440x900, 768x1024, 390x844) verifying 0 horizontal overflow & 0 text overlaps.",
    )
    p_dom.add_argument(
        "--a11y",
        action="store_true",
        help="Run automated DOM accessibility checks (img alt, control labels, tap target size, body font floor, reduced motion).",
    )

    # 23. gate-render
    p_gate = sub.add_parser(
        "gate-render",
        help="Run unified deterministic DOM/rbush (+ optional responsive/a11y) + safe-zone + pixel-audit + optional taste/jury gate on HTML.",
    )
    p_gate.add_argument("html", help="Path to HTML file.")
    p_gate.add_argument("--genome", required=True, help="Path to validated genome JSON.")
    p_gate.add_argument("--out-png", required=True, help="Screenshot PNG output path.")
    p_gate.add_argument("--manifold", default=None, help="Optional taste manifold JSON.")
    p_gate.add_argument("--viewport", default="1200x1600", help="Viewport WxH (default: 1200x1600).")
    p_gate.add_argument("--backend", choices=["auto", "local", "gemini"], default="auto", help="Darkroom scoring backend.")
    p_gate.add_argument("--responsive", action="store_true", help="Enable 3-width responsive sweep (1440/768/390).")
    p_gate.add_argument("--a11y", action="store_true", help="Enable automated DOM accessibility gating.")

    # 24. decompose
    p_dec = sub.add_parser(
        "decompose",
        help="Decompose a flat plate into ordered RGBA layers + alpha bbox manifest via Nano Banana 3 (or offline local).",
    )
    p_dec.add_argument("image", help="Path to source image to decompose.")
    p_dec.add_argument("--out-dir", required=True, help="Output directory for L00..LNN PNGs and layers_manifest.json.")
    p_dec.add_argument("--prefix", default=None, help="Optional filename prefix (defaults to input stem).")
    p_dec.add_argument(
        "--prompt",
        default="Decompose the layers in this image.",
        help='Layer decomposition prompt (default: "Decompose the layers in this image.").',
    )
    p_dec.add_argument("--model", default="gemini-nano-banana-3", help="Gemini model ID (default: gemini-nano-banana-3).")
    p_dec.add_argument("--backend", choices=["auto", "local", "gemini"], default="auto", help="Decomposition backend.")

    # 25. svg-layer
    p_svgl = sub.add_parser(
        "svg-layer",
        help="Generate an editable layered SVG + preview PNG via Nano Banana 3 generation_config.image_config.task='svg_layering'.",
    )
    p_svgl.add_argument("--prompt", required=True, help="Design prompt describing the editable layered SVG composition.")
    p_svgl.add_argument("--out-dir", required=True, help="Output directory for .svg, _preview.png, and manifest.")
    p_svgl.add_argument("--aspect-ratio", default="3:4", help="Target aspect ratio (default: 3:4).")
    p_svgl.add_argument("--image-size", default="1K", help="Target image size: 1K, 2K, 4K (default: 1K).")
    p_svgl.add_argument("--prefix", default="svg_plate", help="Output filename prefix (default: svg_plate).")
    p_svgl.add_argument("--image", default=None, help="Optional reference image path to condition SVG layering.")
    p_svgl.add_argument("--model", default="gemini-nano-banana-3", help="Gemini model ID (default: gemini-nano-banana-3).")
    p_svgl.add_argument(
        "--keep-cdn",
        action="store_true",
        help="Preserve external @import url(https://...) rules (stripped by default for offline zero-CDN compliance).",
    )

    # 26. rebake
    p_reb = sub.add_parser(
        "rebake",
        help="Final-stage geometry-locked light/reflection Round-Trip Physics Re-Bake via Nano Banana 3 + pixel-diff & jury gate.",
    )
    p_reb.add_argument("composite", help="Path to assembled composite image needing final optical light/shadow marriage.")
    p_reb.add_argument("--out", required=True, help="Output path for the physics-rebaked image (.jpg or .png).")
    p_reb.add_argument("--regions", help="JSON file defining protected, editable and shadow pixel rectangles.")
    p_reb.add_argument("--instruction", default=None, help="Optional specific light/shadow/reflection notes appended to strict geometry-lock prompt.")
    p_reb.add_argument("--aspect-ratio", default=None, help="Optional aspect ratio override (auto-inferred from composite if omitted).")
    p_reb.add_argument("--image-size", default="1K", help="Output image size (default: 1K).")
    p_reb.add_argument(
        "--thinking-level",
        choices=["high", "medium", "minimal"],
        default="high",
        help="Nano Banana 3 thinking level (default: high; use only as final polish pass).",
    )
    p_reb.add_argument("--model", default="gemini-nano-banana-3", help="Gemini model ID (default: gemini-nano-banana-3).")
    p_reb.add_argument("--manifold", default=None, help="Optional Taste Manifold JSON for before/after jury scoring.")
    p_reb.add_argument("--preset", choices=sorted(AUDIT_PRESETS.keys()), default="editorial", help="Jury audit preset (default: editorial).")
    p_reb.add_argument("--heatmap", default=None, help="Optional output path for CIE76 pixel-diff heatmap PNG.")
    p_reb.add_argument("--jury-backend", choices=["auto", "local", "gemini"], default="auto", help="Before/after jury backend.")

    # 27. three-stage
    p_ts = sub.add_parser(
        "three-stage",
        help="Scaffold a self-contained offline Three.js 2.75D volumetric stage + L0 PMREM IBL + L3 GLSL refraction from decomposed NB3 layers.",
    )
    p_ts.add_argument("--manifest", default=None, help="Path to layers_manifest.json from `dstack decompose`.")
    p_ts.add_argument("--layers", default=None, help="Comma-separated ordered layer image paths (L0_bg,L1_fg,...).")
    p_ts.add_argument("--out", required=True, help="Output self-contained offline HTML artifact path.")
    p_ts.add_argument("--title", default="OPTICAL STAGE", help="Stage HUD title.")
    p_ts.add_argument("--subtitle", default="THREE.JS × NANO BANANA 3 · 2.75D BRIDGE", help="Stage HUD subtitle.")
    p_ts.add_argument(
        "--hero-mesh",
        choices=["prism", "sphere", "torus", "none"],
        default="prism",
        help="Live 3D hero mesh inserted between L0 and LN reflecting L0 PMREM IBL (default: prism).",
    )
    p_ts.add_argument("--displacement", type=float, default=0.16, help="Relief depth displacement scale (default: 0.16).")
    p_ts.add_argument("--refract-scale", type=float, default=0.022, help="GLSL screen-space refraction strength (default: 0.022).")
    p_ts.add_argument("--max-dim", type=int, default=768, help="Max embedded image dimension in px (default: 768).")
    p_ts.add_argument("--relief-backend", choices=["local", "gemini"], default="local", help="Normal/depth map backend (default: local).")

    # 28. deck
    p_dk = sub.add_parser(
        "deck",
        help="Compile a Markdown deck outline into a self-contained zero-CDN 16:9 Optical-Cinema Keynote HTML.",
    )
    p_dk.add_argument("markdown", help="Path to Markdown deck outline (## Slide Title sections).")
    p_dk.add_argument("--out", required=True, help="Output self-contained Keynote HTML path.")
    p_dk.add_argument("--genome", default=None, help="Optional Visual Genome JSON path.")
    p_dk.add_argument("--hero-plate", default=None, help="Optional RGBA foreground plate for hero-optical slides.")
    p_dk.add_argument("--hero-bg", default=None, help="Optional de-occluded background plate for hero-optical slides.")
    p_dk.add_argument("--export-stills", default=None, help="Optional directory to render 16:9 Playwright PNG stills per slide.")

    # 29. clay-bake
    p_cb = sub.add_parser(
        "clay-bake",
        help="Bridge 3: Render Three.js Clay + Depth -> Materialize via NB3 (or local) -> Camera-Projected 3D UV Viewer.",
    )
    p_cb.add_argument("--out-dir", required=True, help="Output directory for clay/depth/baked plates and projected viewer HTML.")
    p_cb.add_argument(
        "--geometry",
        choices=["prism", "vessel", "architecture", "chronometer", "torus"],
        default="prism",
        help="Built-in Three.js clay geometry preset (default: prism).",
    )
    p_cb.add_argument(
        "--style-prompt",
        default="Subject-derived physical material craft specified by the active concept brief.",
        help="Physical material craft prompt for NB3 materialization (derive from the subject, never default props).",
    )
    p_cb.add_argument("--style-bible", default=None, help="Optional style bible reference image path.")
    p_cb.add_argument("--clay-image", default=None, help="Optional custom Three.js clay render image (skips headless capture).")
    p_cb.add_argument("--angle-deg", type=float, default=18.0, help="Camera azimuth angle in degrees (default: 18.0).")
    p_cb.add_argument("--backend", choices=["auto", "local", "gemini"], default="auto", help="Materialization backend.")
    p_cb.add_argument("--model", default="gemini-nano-banana-3", help="Gemini model ID (default: gemini-nano-banana-3).")

    # 30. design-md
    p_dmd = sub.add_parser(
        "design-md",
        help="Scan an existing codebase/HTML/CSS (or DESIGN.md) to extract tokens, WCAG 2.1 contrast audit, Surface Mode, and portable DESIGN.md.",
    )
    p_dmd.add_argument("target", help="Path to source file or project directory.")
    p_dmd.add_argument("--out", default=None, help="Optional output path to write portable DESIGN.md.")
    p_dmd.add_argument("--json-out", default=None, help="Optional output path for structured JSON token report.")
    p_dmd.add_argument("--name", default=None, help="Optional project name override.")

    # 31. steer
    p_st = sub.add_parser(
        "steer",
        help="Compute deterministic art-direction steering mutations from 8 human verbs, 4 Surface Modes, and 3 macro dials (1..10).",
    )
    p_st.add_argument(
        "verb",
        choices=sorted(dstack_product.STEERING_VERBS.keys()),
        help="Human-friendly steering verb.",
    )
    p_st.add_argument(
        "--mode",
        choices=sorted(dstack_product.SURFACE_MODES.keys()),
        default="persuade",
        help="Target Surface Mode: operate | read | persuade | experience (default: persuade).",
    )
    p_st.add_argument("--variance", type=int, default=None, help="Macro dial 1..10: structural/visual expressiveness.")
    p_st.add_argument("--density", type=int, default=None, help="Macro dial 1..10: information/component density.")
    p_st.add_argument("--motion", type=int, default=None, help="Macro dial 1..10: kinetic choreography intensity.")
    p_st.add_argument("--genome", default=None, help="Optional genome JSON path to attach concrete patch guidance.")

    # 32. concept-check
    p_cc = sub.add_parser(
        "concept-check",
        help="Query-conditioned Stage 0 Concept Check: honors anything earned by --query while flagging unprompted stock defaults.",
    )
    p_cc.add_argument("file", nargs="?", default=None, help="Optional path to prompt/storyboard markdown or text file.")
    p_cc.add_argument("--text", default=None, help="Inline visual concept or prompt text to check.")
    p_cc.add_argument("--query", default=None, help="The user's original query/request, which determines what visual motifs are earned.")
    p_cc.add_argument("--allow-material", action="append", default=[], help="Explicitly allow a material if native to the subject.")
    p_cc.add_argument("--presentation", action="store_true", help="Check for unrequested dashboard-widget slides.")
    p_cc.add_argument("--technical", action="store_true", help="Verify concrete first-principles causal mechanism clauses vs empty slogan writing.")

    # 33. pitch-worlds
    p_pw = sub.add_parser(
        "pitch-worlds",
        help="Compare brief-grounded directions before rendering a production design.",
    )
    p_pw.add_argument("subject", help="The brief, including the audience and desired outcome.")
    p_pw.add_argument("--count", type=int, choices=range(1, 5), default=4, help="Maximum number of directions (1..4).")
    p_pw.add_argument("--mode", choices=("operate", "read", "persuade", "experience"))
    p_pw.add_argument("--reference", help="Reference description, including aspects to preserve.")
    pitch_source = p_pw.add_mutually_exclusive_group()
    pitch_source.add_argument("--directions", help="JSON of authored directions from your agent or design team.")
    pitch_source.add_argument("--gemini-model", help="Ask this Gemini Developer API model to author directions (one live request).")

    p_read = sub.add_parser("read-proof", help="Ask a finite-choice question about a rendered proof.")
    p_read.add_argument("image")
    p_read.add_argument("--question", required=True, help="Public question to show the reader.")
    p_read.add_argument("--choice", action="append", required=True, help="Possible answer (repeat).")
    p_read.add_argument("--backend", choices=("local", "gemini"), default="local")
    p_read.add_argument("--ballot", help="Output path for a standalone human ballot (required in local mode).")

    p_revision = sub.add_parser("revise", help="Render a scoped candidate from a pin-up ballot.")
    p_revision.add_argument("--manifest", required=True, help="Editable design project JSON.")
    p_revision.add_argument("--asset", required=True, help="Asset ID to revise.")
    p_revision.add_argument("--verdict", required=True, help="Exported pin-up ballot JSON.")
    p_revision.add_argument("--key", help="Private answer key for a blind ballot.")
    p_revision.add_argument("--out-dir", required=True, help="Project review history and candidate previews.")
    for name, help_text in (
        ("accept-revision", "Promote the specified candidate in its review project."),
        ("undo-revision", "Undo the most recent accepted candidate in its review project."),
    ):
        p_review = sub.add_parser(name, help=help_text)
        p_review.add_argument("--out-dir", required=True)
        p_review.add_argument("--candidate", required=True, help="Candidate ID returned by revise.")


    # 33b. ladder-check
    p_lc = sub.add_parser(
        "ladder-check",
        help="Validate a multi-layer Causal Evolution Ladder (Layer k Solves X -> Mechanism -> Unblocks -> Layer k+1 Problem).",
    )
    p_lc.add_argument("file", help="Path to Markdown or JSON causal ladder specification.")
    p_lc.add_argument("--query", default=None, help="The user's query to condition earned domain concepts.")

    # 33c. world-media
    p_wm = sub.add_parser(
        "world-media",
        help="Generate world media kit for playable 3D worlds (offline deterministic local default, or 1P Gemini Nano Banana 3 PBR/domes + Omni 1.2 Flash video loops + Lyria looping audio).",
    )
    p_wm.add_argument("project_dir", help="Target 3D world project directory.")
    p_wm.add_argument("--spec", required=True, help="JSON spec file listing swatches, domes, videos, and audio prompts.")
    p_wm.add_argument(
        "--backend",
        choices=("local", "gemini"),
        default="local",
        help="Media synthesis backend: 'local' (offline deterministic default) or 'gemini' (explicit 1P Developer API).",
    )
    p_wm.add_argument("--force", action="store_true", help="Regenerate assets instead of reusing cached backend receipts.")

    # 33d. dream-web
    p_dw = sub.add_parser(
        "dream-web",
        help="Synthesize exploratory full-page web design studies (Dream phase) before writing HTML/CSS.",
    )
    p_dw.add_argument("brief", help="Design brief for the target web application or page.")
    p_dw.add_argument("--out-dir", required=True, help="Directory for study images, contact sheet, and blind pin-up HTML.")
    p_dw.add_argument(
        "--mode",
        choices=("operate", "read", "persuade", "experience"),
        default="operate",
        help="Primary surface mode.",
    )
    p_dw.add_argument("--data", default=None, help="Optional JSON file with domain metrics/rows to ground the study.")
    p_dw.add_argument("--directions", default=None, help="Optional JSON file specifying custom visual directions.")
    p_dw.add_argument("--count", type=int, default=3, help="Number of visual directions to synthesize (default: 3).")
    p_dw.add_argument("--aspect-ratio", default="16:9", help="Study aspect ratio (default: 16:9).")
    p_dw.add_argument(
        "--backend",
        choices=("local", "gemini"),
        default="local",
        help="Synthesis backend: 'local' (offline deterministic default) or 'gemini' (live Nano Banana 3).",
    )
    p_dw.add_argument("--model", default="gemini-nano-banana-3", help="Gemini interaction model when --backend gemini.")
    p_dw.add_argument("--blind", action="store_true", help="Generate blind pin-up labels and emit hidden answer key.")
    p_dw.add_argument("--seed", type=int, default=42, help="Deterministic seed for offline mode and blind label shuffle.")
    p_dw.add_argument("--key-out", default=None, help="Optional output path for the blind reveal key JSON.")
    p_dw.add_argument("--title", default=None, help="Optional title override for the study contact sheet.")

    # 33e. transmute-web
    p_tw = sub.add_parser(
        "transmute-web",
        help="Extract WCAG AA palette tokens, organic SVG/CSS masks, and a live DOM scaffold from a chosen dream study.",
    )
    p_tw.add_argument("image_path", help="Path to the selected dream study image (PNG/JPG/WebP).")
    p_tw.add_argument("--out-dir", required=True, help="Output directory for transmute_tokens.css, SVG masks, and HTML scaffold.")
    p_tw.add_argument("--data", default=None, help="Optional JSON file with domain data for live DOM scaffolding.")
    p_tw.add_argument("--title", default=None, help="Optional title override for the transmuted HTML scaffold.")
    p_tw.add_argument(
        "--mode",
        choices=("operate", "read", "persuade", "experience"),
        default="operate",
        help="Surface mode for the transmuted DOM scaffold.",
    )
    p_tw.add_argument(
        "--backend",
        choices=("local", "gemini"),
        default="local",
        help="Decomposition backend metadata ('local' default or 'gemini').",
    )
    p_tw.add_argument("--no-scaffold", action="store_true", help="Skip generating transmuted_scaffold.html (tokens and masks only).")

    # 34. cinema-scaffold
    p_cs = sub.add_parser(
        "cinema-scaffold",
        help="Scaffold a modular Zero-Chrome 3D Cinema presentation project (scenes/01_*.js .. NN_*.js) for parallel per-scene authoring.",
    )
    p_cs.add_argument("out_dir", help="Target directory for the modular 3D cinema project.")
    p_cs.add_argument("--title", default="Untitled 3D Cinema Keynote", help="Presentation title.")
    p_cs.add_argument("--scenes-json", default=None, help="Optional JSON file listing [{id, title, enterWith}] scenes.")

    # 35. cinema-bundle
    p_cbun = sub.add_parser(
        "cinema-bundle",
        help="Bundle cached Three.js + cinema_foley.js + cinema_engine.js + scenes/*.js into one zero-CDN self-contained HTML.",
    )
    p_cbun.add_argument("project_dir", help="Path to modular 3D cinema project containing scenes/*.js.")
    p_cbun.add_argument("--out", required=True, help="Output path for the single-file offline HTML presentation.")
    p_cbun.add_argument("--title", default=None, help="Optional HTML title override.")

    # 36. cinema-qa
    p_cqa = sub.add_parser(
        "cinema-qa",
        help="Capture every (scene, beat) and mid-transition WebGL frame, verify Cross-Skill Studio Bus, and gate Taste ($T^+$/$T^-$).",
    )
    p_cqa.add_argument("html", help="Path to bundled 3D cinema HTML presentation.")
    p_cqa.add_argument("--out-dir", required=True, help="Output directory for per-beat PNGs and cinema_qa_sheet.jpg.")
    p_cqa.add_argument("--viewport", default="1280x720", help="Viewport WxH (default: 1280x720).")
    p_cqa.add_argument("--no-transitions", action="store_true", help="Skip mid-transition FBO shader captures.")
    p_cqa.add_argument("--no-strict-taste", action="store_true", help="Report $T^+$/$T^-$ taste/kitsch scores without failing exit code.")
    p_cqa.add_argument("--manifold", default=None, help="Optional custom Taste Manifold JSON (defaults to data/default_taste_manifold.json).")

    # 37. dna
    p_dna = sub.add_parser(
        "dna",
        help="Distill repeatable World DNA (Lab HEX chords, lighting, grain, anti-slop invariants) from reference plates.",
    )
    dna_sub = p_dna.add_subparsers(dest="dna_cmd", required=True)
    p_dna_ext = dna_sub.add_parser(
        "extract",
        help="Extract structured World DNA JSON from 1+ reference images and optionally seed a T+ taste manifold.",
    )
    p_dna_ext.add_argument("images", nargs="+", help="Reference image path(s).")
    p_dna_ext.add_argument("--out", required=True, help="Output World DNA JSON path.")
    p_dna_ext.add_argument("--name", default=None, help="Optional world/series title.")
    p_dna_ext.add_argument("--seed-manifold", default=None, help="Optional Taste Manifold JSON path to seed with T+ anchors.")
    p_dna_ext.add_argument("--backend", choices=["local", "gemini"], default="local", help="Analysis backend (default: local).")
    p_dna_ext.add_argument("--model", default="gemini-4-hydrogen", help="Gemini model ID when --backend gemini (default: gemini-4-hydrogen).")

    # 38. shoot
    p_shoot = sub.add_parser(
        "shoot",
        help="Role-separated multi-reference & multi-turn Nano Banana 3 studio shoot + automatic pixel-audit/taste/jury gate.",
    )
    p_shoot.add_argument("--prompt", required=True, help="Subject and staging prompt.")
    p_shoot.add_argument("--out", required=True, help="Output image path (.png, .jpg, or .webp).")
    p_shoot.add_argument("--dna", default=None, help="Optional World DNA JSON path from `dna extract`.")
    p_shoot.add_argument(
        "--ref",
        action="append",
        default=[],
        help="Reference image as 'role:path' (e.g. material:ref1.png, lighting:ref2.png) or bare path (repeatable, <= 14 refs).",
    )
    p_shoot.add_argument("--palette", default=None, help="Optional comma-separated HEX pigment lock (e.g. '#1A1F33,#C94A29,#9EA4AB').")
    p_shoot.add_argument("--aspect-ratio", default="3:4", help="Target aspect ratio (default: 3:4).")
    p_shoot.add_argument("--image-size", choices=["1K", "2K", "4K", "8K"], default="2K", help="Output resolution tier (default: 2K).")
    p_shoot.add_argument("--thinking-level", choices=["minimal", "medium", "high"], default="high", help="NB3 thinking level (default: high).")
    p_shoot.add_argument("--background", choices=["auto", "transparent", "opaque"], default="auto", help="Background mode (transparent emits RGBA PNG).")
    p_shoot.add_argument("--mask", default=None, help="Optional hard-mask PNG (white edits, black preserves) paired with first --ref.")
    p_shoot.add_argument("--session", default=None, help="Optional session JSON path enabling multi-turn previous_interaction_id continuity.")
    p_shoot.add_argument("--preset", choices=sorted(AUDIT_PRESETS.keys()), default="atelier-world", help="Post-shoot audit preset (default: atelier-world).")
    p_shoot.add_argument("--manifold", default=None, help="Optional Taste Manifold JSON for post-shoot scoring.")
    p_shoot.add_argument("--no-dna-refs", action="store_true", help="Apply DNA prompt directives/palette without attaching DNA anchor images.")
    p_shoot.add_argument("--backend", choices=["local", "gemini"], default="local", help="Generation backend (default: local).")
    p_shoot.add_argument("--model", default="gemini-nano-banana-3", help="Gemini model ID (default: gemini-nano-banana-3).")

    # 39. perceive
    p_perc = sub.add_parser(
        "perceive",
        help="Promptable Visual Perception via Nano Banana 3 lossless PNGs (normals, metric depth, or referring segmentation -> regions.json).",
    )
    p_perc.add_argument("image", help="Source image path.")
    p_perc.add_argument("--out-dir", required=True, help="Output directory for perceived PNG map.")
    p_perc.add_argument("--mode", choices=["normals", "depth", "segment"], default="normals", help="Perception task (default: normals).")
    p_perc.add_argument("--target", default=None, help="Natural-language target description (required for --mode segment).")
    p_perc.add_argument("--role", choices=["protected", "editable", "shadow"], default="protected", help="Region role when writing --regions-out (default: protected).")
    p_perc.add_argument("--regions-out", default=None, help="Optional regions.json path (creates or merges target pixel bbox for `rebake`).")
    p_perc.add_argument(
        "--transparent-surface",
        choices=["first-surface", "through-glass"],
        default="first-surface",
        help="Glass handling for --mode depth (default: first-surface).",
    )
    p_perc.add_argument("--aspect-ratio", default=None, help="Optional aspect ratio override (inferred from source if omitted).")
    p_perc.add_argument("--image-size", choices=["1K", "2K", "4K", "8K"], default="2K", help="NB3 output size (default: 2K).")
    p_perc.add_argument("--thinking-level", choices=["minimal", "medium", "high"], default="high", help="NB3 thinking level (default: high).")
    p_perc.add_argument("--prefix", default=None, help="Optional output filename prefix.")
    p_perc.add_argument("--backend", choices=["local", "gemini"], default="local", help="Perception backend (default: local).")
    p_perc.add_argument("--model", default="gemini-nano-banana-3", help="Gemini model ID (default: gemini-nano-banana-3).")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "lint-critique":
            if args.text is not None and args.file is not None:
                raise ValueError("Provide either <file> or --text, not both.")
            if args.text is not None:
                content = args.text
            elif args.file is not None:
                f = Path(args.file)
                if not f.is_file():
                    raise FileNotFoundError(f"Critique file not found: {f}")
                content = f.read_text(encoding="utf-8")
            else:
                raise ValueError("Must provide either <file> or --text.")
            result = lint_critique(content, unslop=args.unslop)
            print(json.dumps(result, indent=2))
            return 0 if result["ok"] else 1

        if args.command == "contrast":
            result = contrast_check(args.fg_hex, args.bg_hex)
            print(json.dumps(result, indent=2))
            return 0 if result["ok"] else 1

        if args.command == "pixel-audit":
            result = pixel_audit(
                args.image,
                min_calm=args.min_calm,
                max_accent=args.max_accent,
                min_grain=args.min_grain,
                overrides=args.override,
                preset=args.preset,
                max_hue_clusters=args.max_hue_clusters,
            )
            print(json.dumps(result, indent=2))
            return 0 if result["ok"] else 1

        if args.command == "blind-pack":
            if len(args.paths) < 3:
                raise ValueError(
                    "blind-pack requires at least 2 images and an output directory: <img1> <img2> [<img3> ...] <out_dir>"
                )
            img_args = args.paths[:-1]
            out_dir = args.paths[-1]
            parsed_labels = _parse_csv_list(args.labels) if args.labels is not None else None
            if len(img_args) == 2 and parsed_labels is None:
                result = blind_pack(
                    img_args[0],
                    img_args[1],
                    out_dir,
                    seed=args.seed,
                    label_a=args.label_a,
                    label_b=args.label_b,
                )
            else:
                result = blind_pack(
                    images=img_args,
                    out_dir=out_dir,
                    seed=args.seed,
                    labels=parsed_labels,
                )
            print(json.dumps(result, indent=2))
            return 0

        if args.command == "comp-sheet":
            parsed_titles = _parse_csv_list(args.titles) if args.titles is not None else None
            parsed_notes = (
                [n.strip() for n in args.notes.split("|")] if args.notes is not None else None
            )
            options = dict(notes=parsed_notes, blind=args.blind, seed=args.seed, key_out=args.key_out, title=args.title)
            if args.manifest:
                from dstack_pinup import capture_sheet

                if args.images or args.titles:
                    raise ValueError("Project pin-ups use the sources and labels declared in the manifest.")
                result = capture_sheet(args.manifest, args.out, **options)
            else:
                result = comp_sheet(args.images, args.out, titles=parsed_titles, **options)
            print(json.dumps(result, indent=2))
            return 0

        if args.command == "grade-ab":
            verdict_data = _load_json_file(args.verdict)
            key_data = _load_json_file(args.key)
            ma = _load_json_file(args.metrics_a) if args.metrics_a else None
            mb = _load_json_file(args.metrics_b) if args.metrics_b else None
            result = grade_ab(verdict_data, key_data, metrics_a=ma, metrics_b=mb)
            print(json.dumps(result, indent=2))
            return 0 if result["ok"] else 1

        if args.command == "diversity-check":
            ops_payload = _load_json_file(args.operators_json) if args.operators_json else None
            result = diversity_check(
                args.paths,
                min_palette_de=args.min_palette_de,
                min_polarity_spread=args.min_polarity_spread,
                operators_data=ops_payload,
            )
            print(json.dumps(result, indent=2))
            return 0 if result["ok"] else 1

        if args.command == "ledger":
            if args.ledger_cmd == "add":
                result = ledger_add(
                    args.ledger_path,
                    rule=args.rule,
                    hypothesis=args.hypothesis,
                    verdict=args.verdict,
                    before=args.before,
                    after=args.after,
                    operators=args.operators,
                    palette=args.palette,
                    override=args.override,
                    premise=args.premise,
                    delta_e=args.delta_e,
                )
                print(json.dumps(result, indent=2))
                return 0
            if args.ledger_cmd == "stats":
                result = ledger_stats(args.ledger_path)
                print(json.dumps(result, indent=2))
                return 0
            if args.ledger_cmd == "diagnose":
                result = ledger_diagnose(args.ledger_path)
                print(json.dumps(result, indent=2))
                return 0 if result["ok"] else 1
            if args.ledger_cmd == "export-tsv":
                result = ledger_export_tsv(args.ledger_path, args.out)
                print(json.dumps(result, indent=2))
                return 0

        if args.command == "pixel-diff":
            result = pixel_diff(
                args.before,
                args.after,
                de_threshold=args.de_threshold,
                max_mean_de=args.max_mean_de,
                max_changed_pct=args.max_changed_pct,
                expect_change=args.expect_change,
                out_heatmap=args.out_heatmap,
            )
            print(json.dumps(result, indent=2))
            return 0 if result["ok"] else 1

        if args.command == "blind-lint":
            result = blind_lint(
                args.path,
                text=args.text,
                mode=args.mode,
                forbidden_terms=args.forbidden_terms,
            )
            print(json.dumps(result, indent=2))
            return 0 if result["ok"] else 1

        if args.command == "crop-cell":
            result = crop_cell(
                args.sheet,
                rows=args.rows,
                cols=args.cols,
                cell=args.cell,
                split_all=args.split_all,
                out_path=args.out,
                out_dir=args.out_dir,
                trim_margin=args.trim_margin,
                trim_bottom=args.trim_bottom,
                auto_trim=not args.no_auto_trim,
                grayscale=args.grayscale,
            )
            print(json.dumps(result, indent=2))
            return 0

        if args.command == "safe-zone":
            result = safe_zone(
                args.image,
                ratio=args.ratio,
                tolerance=args.tolerance,
                margin_pct=args.margin_pct,
                top_band_pct=args.top_band_pct,
                bottom_band_pct=args.bottom_band_pct,
                out_overlay=args.out_overlay,
            )
            print(json.dumps(result, indent=2))
            return 0 if result["ok"] else 1

        if args.command == "collide":
            parsed_titles = _parse_csv_list(args.titles) if args.titles is not None else None
            result = collide_aesthetics(
                args.subject,
                n=args.n,
                seed=args.seed,
                ledger_path=args.ledger,
                titles=parsed_titles,
                out_json=args.out_json,
                mode=args.mode,
                dna_path=args.dna,
            )
            print(json.dumps(result, indent=2))
            return 0

        if args.command == "matte":
            result = extract_matte(
                args.image,
                args.out,
                mode=args.mode,
                bg=args.bg,
                threshold=args.threshold,
                feather=args.feather,
                max_dim=args.max_dim,
                quality=args.quality,
                b64_out=args.b64_out,
            )
            print(json.dumps(result, indent=2))
            return 0

        if args.command == "sandwich":
            if args.scenes_json:
                result = dstack_bridges.build_parallax_story(
                    args.scenes_json,
                    args.out,
                    title=args.title,
                    brand=args.brand,
                )
            else:
                if not args.plate:
                    raise ValueError("sandwich requires --plate (or --scenes-json for multi-scene parallax).")
                result = build_hybrid_sandwich(
                    args.plate,
                    args.out,
                    title=args.title,
                    caption=args.caption,
                    substrate=args.substrate,
                    geometry=args.geometry,
                    type_layout=args.type_layout,
                    ink_hex=args.ink_hex,
                    blend=args.blend,
                    front_rule=args.front_rule,
                    recipe_json=args.recipe_json,
                    bg_plate=args.bg_plate,
                    optical_pass=args.optical_pass,
                    normal_map=args.normal_map,
                )
            print(json.dumps(result, indent=2))
            return 0

        if args.command == "relief":
            result = dstack_darkroom.extract_relief_maps(
                args.image,
                args.out_dir,
                prefix=args.prefix,
                strength=args.strength,
                max_dim=args.max_dim,
                b64_json=args.b64_json,
                backend=args.backend,
                model=args.model,
            )
            print(json.dumps(result, indent=2))
            return 0

        if args.command == "taste":
            if args.taste_cmd == "add":
                result = dstack_darkroom.taste_add(
                    args.manifold_path,
                    args.image,
                    pole=args.pole,
                    label=args.label,
                    notes=args.notes,
                    backend=args.backend,
                )
                print(json.dumps(result, indent=2))
                return 0
            if args.taste_cmd == "score":
                result = dstack_darkroom.taste_score(
                    args.manifold_path,
                    args.image,
                    lambda_slop=args.lambda_slop,
                    alpha_history=args.alpha_history,
                    backend=args.backend,
                )
                # Strip raw 64-dim float vector from default CLI print? Keep full JSON compact or round floats:
                out_view = dict(result)
                if "vector" in out_view:
                    out_view["vector"] = [round(x, 4) for x in out_view["vector"]]
                print(json.dumps(out_view, indent=2))
                return 0 if out_view["ok"] else 1
            if args.taste_cmd == "antipode":
                result = dstack_darkroom.taste_antipode(
                    args.manifold_path,
                    anchor_a=args.anchor_a,
                    anchor_b=args.anchor_b,
                    backend=args.backend,
                )
                print(json.dumps(result, indent=2))
                return 0

        if args.command == "jury":
            genome_obj = None
            if getattr(args, "genome", None):
                gp = Path(args.genome)
                if not gp.is_file():
                    raise FileNotFoundError(f"Genome file not found: {gp}")
                genome_obj = json.loads(gp.read_text(encoding="utf-8"))
            result = dstack_darkroom.calibrate_jury(
                args.image,
                compare_path=args.compare,
                manifold_path=args.manifold,
                preset=args.preset,
                genome=genome_obj,
                backend=args.backend,
                high_conf=args.high_conf,
                low_conf=args.low_conf,
            )
            print(json.dumps(result, indent=2))
            return 0 if result["ok"] else 1

        if args.command == "genome":
            if args.genome_cmd == "list-atoms":
                print(json.dumps(dstack_genome.list_atoms(), indent=2))
                return 0
            if args.genome_cmd == "validate":
                gp = Path(args.genome_json)
                if not gp.is_file():
                    raise FileNotFoundError(f"Genome file not found: {gp}")
                result = dstack_genome.validate_genome(json.loads(gp.read_text(encoding="utf-8")), budget=args.budget)
                print(json.dumps(result, indent=2))
                return 0 if result["ok"] else 1
            if args.genome_cmd == "evolve":
                result = dstack_genome.spawn_three_forks(
                    args.subject,
                    mode=args.mode,
                    parent_genome=args.parent_genome,
                    directions=_load_json_file(args.directions) if args.directions else None,
                    budget=args.budget,
                    seed=args.seed,
                )
                if args.out:
                    out_p = Path(args.out)
                    out_p.parent.mkdir(parents=True, exist_ok=True)
                    out_p.write_text(json.dumps(result, indent=2), encoding="utf-8")
                print(json.dumps(result, indent=2))
                return 0

        if args.command == "md-ast":
            result = dstack_tooling.extract_md_ast(
                args.files,
                out_path=args.out,
                ir_out_path=args.ir_out,
            )
            print(json.dumps(result, indent=2))
            return 0 if result.get("ok") else 1

        if args.command == "precompute":
            result = dstack_tooling.precompute_library_data(
                args.genome,
                args.ir,
                args.out_dir,
                hero_asset_path=args.hero_asset,
            )
            print(json.dumps(result, indent=2))
            return 0 if result.get("ok") else 1

        if args.command == "dom-audit":
            m = re.match(r"^\s*(\d+)\s*[xX]\s*(\d+)\s*$", args.viewport)
            if not m:
                raise ValueError(f"Invalid viewport '{args.viewport}'; expected WxH like 1200x1600.")
            vw, vh = int(m.group(1)), int(m.group(2))
            result = dstack_tooling.run_dom_audit(
                args.html,
                out_png=args.out_png,
                viewport=(vw, vh),
                responsive=args.responsive,
                check_a11y=args.a11y,
            )
            print(json.dumps(result, indent=2))
            return 0 if result.get("ok") else 1

        if args.command == "gate-render":
            m = re.match(r"^\s*(\d+)\s*[xX]\s*(\d+)\s*$", args.viewport)
            if not m:
                raise ValueError(f"Invalid viewport '{args.viewport}'; expected WxH like 1200x1600.")
            vw, vh = int(m.group(1)), int(m.group(2))
            result = dstack_tooling.gate_render(
                args.html,
                args.out_png,
                args.genome,
                manifold_path=args.manifold,
                viewport=(vw, vh),
                backend=args.backend,
                responsive=args.responsive,
                check_a11y=args.a11y,
            )
            print(json.dumps(result, indent=2))
            return 0 if result.get("ok") else 1

        if args.command == "decompose":
            result = dstack_darkroom.decompose_layers(
                args.image,
                args.out_dir,
                model=args.model,
                prefix=args.prefix,
                prompt=args.prompt,
                backend=args.backend,
            )
            print(json.dumps(result, indent=2))
            return 0 if result.get("ok") else 1

        if args.command == "svg-layer":
            result = dstack_darkroom.generate_svg_layering(
                args.prompt,
                args.out_dir,
                aspect_ratio=args.aspect_ratio,
                image_size=args.image_size,
                model=args.model,
                prefix=args.prefix,
                strip_cdn=not args.keep_cdn,
                image_path=args.image,
            )
            print(json.dumps(result, indent=2))
            return 0 if result.get("ok") else 1

        if args.command == "rebake":
            result = dstack_darkroom.rebake_physics(
                args.composite,
                args.out,
                instruction=args.instruction,
                aspect_ratio=args.aspect_ratio,
                image_size=args.image_size,
                thinking_level=args.thinking_level,
                model=args.model,
                manifold_path=args.manifold,
                preset=args.preset,
                regions_path=args.regions,
                diff_heatmap_out=args.heatmap,
                jury_backend=args.jury_backend,
            )
            print(json.dumps(result, indent=2))
            return 0 if result.get("ok") else 1

        if args.command == "three-stage":
            parsed_layers = _parse_csv_list(args.layers) if args.layers else None
            result = dstack_bridges.build_three_stage(
                args.out,
                manifest_path=args.manifest,
                layer_paths=parsed_layers,
                title=args.title,
                subtitle=args.subtitle,
                hero_mesh=args.hero_mesh,
                displacement=args.displacement,
                refract_scale=args.refract_scale,
                max_dim=args.max_dim,
                relief_backend=args.relief_backend,
            )
            print(json.dumps(result, indent=2))
            return 0 if result.get("ok") else 1

        if args.command == "deck":
            result = dstack_bridges.build_cinema_deck(
                args.markdown,
                args.out,
                genome_path=args.genome,
                hero_plate=args.hero_plate,
                hero_bg=args.hero_bg,
                export_stills_dir=args.export_stills,
            )
            print(json.dumps(result, indent=2))
            return 0 if result.get("ok") else 1

        if args.command == "clay-bake":
            result = dstack_bridges.run_clay_bake(
                args.out_dir,
                geometry=args.geometry,
                style_prompt=args.style_prompt,
                style_bible=args.style_bible,
                clay_image=args.clay_image,
                angle_deg=args.angle_deg,
                backend=args.backend,
                model=args.model,
            )
            print(json.dumps(result, indent=2))
            return 0 if result.get("ok") else 1

        if args.command == "design-md":
            result = dstack_product.extract_design_md(
                args.target,
                out_md=args.out,
                json_out=args.json_out,
                project_name=args.name,
            )
            print(json.dumps(result, indent=2))
            return 0 if result.get("ok") else 1

        if args.command == "steer":
            result = dstack_product.compute_steer_plan(
                args.verb,
                mode=args.mode,
                variance=args.variance,
                density=args.density,
                motion=args.motion,
                genome_path=args.genome,
            )
            print(json.dumps(result, indent=2))
            return 0 if result.get("ok") else 1

        if args.command == "concept-check":
            if args.text is not None and args.file is not None:
                raise ValueError("Provide either <file> or --text, not both.")
            if args.text is not None:
                content = args.text
            elif args.file is not None:
                fp = Path(args.file)
                if not fp.is_file():
                    raise FileNotFoundError(f"Concept file not found: {fp}")
                content = fp.read_text(encoding="utf-8")
            else:
                raise ValueError("Must provide either <file> or --text.")
            result = dstack_product.check_visual_concept(
                content,
                query=args.query,
                allow_materials=args.allow_material,
                presentation_mode=args.presentation,
                technical_mode=args.technical,
            )
            print(json.dumps(result, indent=2))
            return 0 if result.get("ok") else 1

        if args.command == "pitch-worlds":
            directions = _load_json_file(args.directions) if args.directions else None
            inference = None
            if args.gemini_model:
                from dstack_gemini import author_directions

                directions, inference = author_directions(
                    args.subject, args.reference, args.mode, args.count, model=args.gemini_model
                )
            result = dstack_product.pitch_visual_worlds(
                args.subject, count=args.count, mode=args.mode, reference=args.reference, directions=directions
            )
            if inference is not None:
                result["inference"] = inference
            print(json.dumps(result, indent=2))
            return 0 if result.get("ok") else 1

        if args.command == "read-proof":
            from dstack_reader import read_proof

            result = read_proof(args.image, args.question, args.choice, backend=args.backend, ballot_path=args.ballot)
            print(json.dumps(result, indent=2))
            return 0 if result.get("ok") else 1

        if args.command in ("revise", "accept-revision", "undo-revision"):
            import dstack_revision

            if args.command == "revise":
                result = dstack_revision.propose_revision(
                    args.manifest, args.asset, args.verdict, args.out_dir, key=args.key
                )
            elif args.command == "accept-revision":
                result = dstack_revision.accept_revision(args.out_dir, args.candidate)
            else:
                result = dstack_revision.undo_revision(args.out_dir, args.candidate)
            print(json.dumps(result, indent=2))
            return 0 if result.get("ok") else 1

        if args.command == "ladder-check":
            fp = Path(args.file)
            if not fp.is_file():
                raise FileNotFoundError(f"Causal ladder file not found: {fp}")
            result = dstack_product.check_causal_ladder(
                fp.read_text(encoding="utf-8"),
                query=args.query,
            )
            print(json.dumps(result, indent=2))
            return 0 if result.get("ok") else 1

        if args.command == "world-media":
            import dstack_media

            spec_data = _load_json_file(args.spec)
            result = dstack_media.build_world_media_kit(
                args.project_dir,
                spec_data,
                backend=args.backend,
                force=args.force,
            )
            print(json.dumps(result, indent=2))
            return 0 if result.get("ok") else 1

        if args.command == "dream-web":
            import dstack_transmute

            domain_data = _load_json_file(args.data) if args.data else None
            directions_spec = _load_json_file(args.directions) if args.directions else None
            result = dstack_transmute.dream_web_studies(
                args.brief,
                args.out_dir,
                mode=args.mode,
                data=domain_data,
                directions=directions_spec,
                count=args.count,
                aspect_ratio=args.aspect_ratio,
                backend=args.backend,
                model=args.model,
                blind=args.blind,
                seed=args.seed,
                key_out=args.key_out,
                title=args.title,
            )
            print(json.dumps(result, indent=2))
            return 0 if result.get("ok") else 1

        if args.command == "transmute-web":
            import dstack_transmute

            domain_data = _load_json_file(args.data) if args.data else None
            result = dstack_transmute.transmute_web_study(
                args.image_path,
                args.out_dir,
                data=domain_data,
                title=args.title,
                mode=args.mode,
                backend=args.backend,
                scaffold=not args.no_scaffold,
            )
            print(json.dumps(result, indent=2))
            return 0 if result.get("ok") else 1

        if args.command == "cinema-scaffold":
            scenes_spec = _load_json_file(args.scenes_json) if args.scenes_json else None
            result = dstack_cinema.cinema_scaffold(
                args.out_dir,
                title=args.title,
                scenes=scenes_spec,
            )
            print(json.dumps(result, indent=2))
            return 0 if result.get("ok") else 1

        if args.command == "cinema-bundle":
            result = dstack_cinema.cinema_bundle(
                args.project_dir,
                args.out,
                title=args.title,
            )
            print(json.dumps(result, indent=2))
            return 0 if result.get("ok") else 1

        if args.command == "cinema-qa":
            m = re.match(r"^\s*(\d+)\s*[xX]\s*(\d+)\s*$", args.viewport)
            if not m:
                raise ValueError(f"Invalid viewport '{args.viewport}'; expected WxH like 1280x720.")
            vw, vh = int(m.group(1)), int(m.group(2))
            result = dstack_cinema.cinema_qa(
                args.html,
                args.out_dir,
                viewport=(vw, vh),
                capture_transitions=not args.no_transitions,
                strict_taste=not args.no_strict_taste,
                manifold_path=args.manifold,
            )
            print(json.dumps(result, indent=2))
            return 0 if result.get("ok") else 1

        if args.command == "dna":
            import dstack_studio

            if args.dna_cmd == "extract":
                result = dstack_studio.extract_world_dna(
                    args.images,
                    args.out,
                    name=args.name,
                    seed_manifold=args.seed_manifold,
                    backend=args.backend,
                    model=args.model,
                )
                print(json.dumps(result, indent=2))
                return 0 if result.get("ok") else 1

        if args.command == "shoot":
            import dstack_studio

            result = dstack_studio.shoot_plate(
                args.prompt,
                args.out,
                refs=args.ref,
                dna_path=args.dna,
                palette=args.palette,
                aspect_ratio=args.aspect_ratio,
                image_size=args.image_size,
                thinking_level=args.thinking_level,
                background=args.background,
                mask_path=args.mask,
                session_path=args.session,
                preset=args.preset,
                manifold_path=args.manifold,
                include_dna_refs=not args.no_dna_refs,
                backend=args.backend,
                model=args.model,
            )
            print(json.dumps(result, indent=2))
            return 0 if result.get("ok") else 1

        if args.command == "perceive":
            import dstack_studio

            result = dstack_studio.perceive_visual_map(
                args.image,
                args.out_dir,
                mode=args.mode,
                target=args.target,
                role=args.role,
                regions_out=args.regions_out,
                transparent_surface=args.transparent_surface,
                aspect_ratio=args.aspect_ratio,
                image_size=args.image_size,
                thinking_level=args.thinking_level,
                prefix=args.prefix,
                backend=args.backend,
                model=args.model,
            )
            print(json.dumps(result, indent=2))
            return 0 if result.get("ok") else 1

        raise ValueError(f"Unknown command: {args.command}")

    except (FileNotFoundError, ValueError, json.JSONDecodeError, OSError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
