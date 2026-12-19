"""Rendered-pixel checks: contrast and pixel-audit."""

from __future__ import annotations

import math
import statistics
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageStat

from .common import (
    _delta_e76,
    _parse_hex,
    _relative_luminance,
    _rgb_to_hex,
    _rgb_to_lab,
    _suggest_fg_hex,
    _to_rgb,
    _wcag_contrast_ratio,
)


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
    "swiss-grid": {
        "min_calm": 0.52,
        "max_accent": 0.14,
        "min_grain": 0.0,
        "max_hue_clusters": 2,
        "min_fg_de": 30.0,
    },
    "product-ui": {
        "min_calm": 0.48,
        "max_accent": 0.06,
        "min_grain": 0.0,
        "max_hue_clusters": 2,
        "min_fg_de": 20.0,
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

    xs = [0] if grid_x == 1 else [round(i * (w - patch_sz) / (grid_x - 1)) for i in range(grid_x)]
    ys = [0] if grid_y == 1 else [round(j * (h - patch_sz) / (grid_y - 1)) for j in range(grid_y)]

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
    gx = ImageChops.difference(work_gray.crop((1, 0, w, h)), work_gray.crop((0, 0, w - 1, h)))
    gy = ImageChops.difference(work_gray.crop((0, 1, w, h)), work_gray.crop((0, 0, w, h - 1)))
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
        raise ValueError(f"Unknown preset '{preset}'; supported presets: {', '.join(sorted(AUDIT_PRESETS))}")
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
    dominant_palette = [{k: v for k, v in c.items() if k != "_lab_raw"} for c in clusters[:5]]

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
    eff_max_accent: float | None = adjusted["max_accent"] if "max_accent" in adjusted else base_max_accent
    eff_min_grain: float | None = adjusted["min_grain"] if "min_grain" in adjusted else base_min_grain
    eff_max_hues: float | None = adjusted["max_hue_clusters"] if "max_hue_clusters" in adjusted else base_max_hues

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
