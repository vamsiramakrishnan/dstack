"""Geometric Match-Cut Anchor Detection, Tempo Scheduling & Sequence Registration (Pure Python + Pillow)."""

from __future__ import annotations

import colorsys
import json
import math
import os
import statistics
from typing import Any

from PIL import Image, ImageDraw, ImageFilter

from . import StudioError

VALID_ANCHOR_MODES = ("circle", "horizon", "axis", "bbox")
VALID_CURVES = ("constant", "accelerate", "decelerate", "pulse")
VALID_SORT_BY = ("none", "luma", "hue", "scale")


def _clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def _rgb_to_hex(rgb: tuple[float, float, float] | list[float]) -> str:
    return "#{:02X}{:02X}{:02X}".format(
        max(0, min(255, int(round(rgb[0])))),
        max(0, min(255, int(round(rgb[1])))),
        max(0, min(255, int(round(rgb[2])))),
    )


def _open_rgb(image_path: str) -> tuple[str, Image.Image]:
    if not isinstance(image_path, str) or not image_path.strip():
        raise StudioError("invalid_input", "image_path must be a non-empty file path.")
    path = os.path.abspath(image_path)
    if not os.path.isfile(path):
        raise StudioError(
            "not_found",
            f"Image file not found: {path}",
            hint="Verify the plate path exists and is readable.",
        )
    try:
        with Image.open(path) as im:
            rgb = im.convert("RGB")
    except Exception as exc:
        raise StudioError(
            "invalid_input",
            f"Failed to decode image '{path}': {exc}",
            hint="Provide a valid PNG, JPEG, or WebP image.",
        ) from exc
    return path, rgb


def _sample_border_matte(img: Image.Image) -> tuple[int, int, int]:
    """Sample channel-wise median RGB along the 4 border edges for seamless matte padding."""
    small = img.resize((96, 96), Image.Resampling.BILINEAR)
    px = small.tobytes()
    rs: list[int] = []
    gs: list[int] = []
    bs: list[int] = []
    w, h = 96, 96
    band = 3
    for y in range(h):
        for x in range(w):
            if x < band or x >= w - band or y < band or y >= h - band:
                off = (y * w + x) * 3
                rs.append(px[off])
                gs.append(px[off + 1])
                bs.append(px[off + 2])
    return (
        int(round(statistics.median(rs))) if rs else 235,
        int(round(statistics.median(gs))) if gs else 228,
        int(round(statistics.median(bs))) if bs else 216,
    )


def _color_metrics(img: Image.Image) -> tuple[float, str, float]:
    """Return (mean_luma, dominant_hex, hue_deg) on an RGB image."""
    small = img.resize((96, 96), Image.Resampling.BILINEAR)
    raw = small.tobytes()
    n = 96 * 96
    l_sum = 0.0
    for i in range(0, len(raw), 3):
        l_sum += 0.299 * raw[i] + 0.587 * raw[i + 1] + 0.114 * raw[i + 2]
    mean_luma = round(l_sum / max(1, n), 2)

    q = small.quantize(colors=8, method=Image.Quantize.MEDIANCUT)
    pal = q.getpalette() or []
    counts = sorted(q.getcolors(maxcolors=256) or [], reverse=True)
    dom_rgb = (128, 128, 128)
    best_sat_rgb: tuple[int, int, int] | None = None
    best_sat_score = -1.0
    for cnt, idx in counts:
        rgb = (pal[idx * 3], pal[idx * 3 + 1], pal[idx * 3 + 2])
        if best_sat_score < 0:
            dom_rgb = rgb
        h_v, s_v, v_v = colorsys.rgb_to_hsv(rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0)
        score = s_v * (0.35 + 0.65 * (cnt / max(1, n))) * (1.0 if 0.12 < v_v < 0.94 else 0.4)
        if score > best_sat_score:
            best_sat_score = score
            best_sat_rgb = rgb

    hue_src = best_sat_rgb or dom_rgb
    h_val, _, _ = colorsys.rgb_to_hsv(hue_src[0] / 255.0, hue_src[1] / 255.0, hue_src[2] / 255.0)
    return mean_luma, _rgb_to_hex(dom_rgb), round(h_val * 360.0, 2)


def _compute_edge_and_fg_maps(
    img: Image.Image, max_dim: int = 200
) -> tuple[int, int, list[float], list[float], tuple[int, int, int]]:
    """Compute Sobel gradient magnitude and border-matte contrast maps on a downsampled frame."""
    orig_w, orig_h = img.size
    if orig_w >= orig_h:
        sw = max(24, min(orig_w, max_dim))
        sh = max(24, int(round(orig_h * sw / max(1, orig_w))))
    else:
        sh = max(24, min(orig_h, max_dim))
        sw = max(24, int(round(orig_w * sh / max(1, orig_h))))

    small_rgb = img.resize((sw, sh), Image.Resampling.BILINEAR)
    bg_rgb = _sample_border_matte(img)
    bg_r, bg_g, bg_b = bg_rgb

    small_gray = small_rgb.convert("L").filter(ImageFilter.GaussianBlur(radius=0.9))
    g_bytes = small_gray.tobytes()
    rgb_bytes = small_rgb.tobytes()

    total = sw * sh
    grad = [0.0] * total
    fg = [0.0] * total

    for y in range(sh):
        row_off = y * sw
        for x in range(sw):
            idx = row_off + x
            ro = idx * 3
            dr = rgb_bytes[ro] - bg_r
            dg = rgb_bytes[ro + 1] - bg_g
            db = rgb_bytes[ro + 2] - bg_b
            fg[idx] = math.sqrt(dr * dr + dg * dg + db * db)

            if 2 <= x < sw - 2 and 2 <= y < sh - 2:
                tl = g_bytes[(y - 1) * sw + (x - 1)]
                tc = g_bytes[(y - 1) * sw + x]
                tr = g_bytes[(y - 1) * sw + (x + 1)]
                ml = g_bytes[y * sw + (x - 1)]
                mr = g_bytes[y * sw + (x + 1)]
                bl = g_bytes[(y + 1) * sw + (x - 1)]
                bc = g_bytes[(y + 1) * sw + x]
                br = g_bytes[(y + 1) * sw + (x + 1)]
                gx = (tr + 2 * mr + br) - (tl + 2 * ml + bl)
                gy = (bl + 2 * bc + br) - (tl + 2 * tc + tr)
                grad[idx] = math.hypot(gx, gy) * 0.25

    return sw, sh, grad, fg, bg_rgb


def _weighted_quantile(values: list[tuple[float, float]], q: float) -> float:
    if not values:
        return 0.0
    pairs = sorted(values, key=lambda item: item[0])
    total_w = sum(w for _, w in pairs)
    if total_w <= 0:
        return pairs[len(pairs) // 2][0]
    target = total_w * _clamp(q, 0.0, 1.0)
    acc = 0.0
    for val, w in pairs:
        acc += w
        if acc >= target:
            return val
    return pairs[-1][0]


def _kasa_circle_fit(points: list[tuple[float, float, float]]) -> tuple[float, float, float] | None:
    """Closed-form weighted 2x2 algebraic Kasa circle fit in centered isotropic pixel coordinates."""
    w_sum = sum(w for _, _, w in points)
    if w_sum <= 1e-9 or len(points) < 6:
        return None
    mx = sum(x * w for x, _, w in points) / w_sum
    my = sum(y * w for _, y, w in points) / w_sum

    suu = svv = suv = suuu = svvv = suvv = svuu = 0.0
    for x, y, w in points:
        u = x - mx
        v = y - my
        uu = u * u
        vv = v * v
        suu += w * uu
        svv += w * vv
        suv += w * u * v
        suuu += w * uu * u
        svvv += w * vv * v
        suvv += w * u * vv
        svuu += w * v * uu

    det = suu * svv - suv * suv
    if abs(det) <= 1e-6:
        return None
    rhs1 = 0.5 * (suuu + suvv)
    rhs2 = 0.5 * (svvv + svuu)
    uc = (rhs1 * svv - rhs2 * suv) / det
    vc = (rhs2 * suu - rhs1 * suv) / det
    rad_sq = uc * uc + vc * vc + (suu + svv) / w_sum
    if rad_sq <= 1e-6:
        return None
    return (mx + uc, my + vc, math.sqrt(rad_sq))


def _detect_circle_heuristic(img: Image.Image) -> dict[str, Any]:
    orig_w, orig_h = img.size
    min_dim = float(min(orig_w, orig_h))
    sw, sh, grad, fg, _ = _compute_edge_and_fg_maps(img, max_dim=200)
    sx_scale = orig_w / float(sw)
    sy_scale = orig_h / float(sh)

    nonzero_g = sorted(v for v in grad if v > 1.0)
    peak_g = nonzero_g[int(len(nonzero_g) * 0.995)] if nonzero_g else 0.0
    edge_thr = max(14.0, peak_g * 0.35)

    edge_pts: list[tuple[float, float, float]] = []
    if peak_g >= 10.0:
        for y in range(2, sh - 2):
            row_off = y * sw
            py = (y + 0.5) * sy_scale
            for x in range(2, sw - 2):
                g = grad[row_off + x]
                if g >= edge_thr:
                    px = (x + 0.5) * sx_scale
                    edge_pts.append((px, py, g))

    if len(edge_pts) < 12:
        nonzero_f = sorted(v for v in fg if v > 1.0)
        peak_f = nonzero_f[int(len(nonzero_f) * 0.99)] if nonzero_f else 0.0
        fg_thr = max(14.0, peak_f * 0.38)
        edge_pts = []
        if peak_f >= 10.0:
            for y in range(2, sh - 2):
                row_off = y * sw
                py = (y + 0.5) * sy_scale
                for x in range(2, sw - 2):
                    fv = fg[row_off + x]
                    if fv >= fg_thr:
                        edge_pts.append(((x + 0.5) * sx_scale, py, fv))

    if len(edge_pts) < 6:
        return {
            "cx": 0.5,
            "cy": 0.5,
            "r": 0.28,
            "confidence": 0.1,
        }

    w_sum = sum(w for _, _, w in edge_pts)
    cx_px = sum(x * w for x, _, w in edge_pts) / w_sum
    cy_px = sum(y * w for _, y, w in edge_pts) / w_sum

    c_dists = [(math.hypot(x - cx_px, y - cy_px), w) for x, y, w in edge_pts]
    r_rms = math.sqrt(sum(w * (d * d) for d, w in c_dists) / w_sum)
    r_med = _weighted_quantile(c_dists, 0.5)
    c_res = math.sqrt(sum(w * ((d - r_rms) ** 2) for d, w in c_dists) / w_sum) / max(r_rms, 1.0)

    best_cx, best_cy, best_r = cx_px, cy_px, r_med if c_res < 0.2 else _weighted_quantile(c_dists, 0.85)
    best_res = c_res

    kasa = _kasa_circle_fit(edge_pts)
    if kasa is not None:
        kx, ky, kr = kasa
        if (
            0.02 * orig_w <= kx <= 0.98 * orig_w
            and 0.02 * orig_h <= ky <= 0.98 * orig_h
            and 0.03 * min_dim <= kr <= 0.65 * min_dim
        ):
            k_res = math.sqrt(
                sum(w * ((math.hypot(x - kx, y - ky) - kr) ** 2) for x, y, w in edge_pts) / w_sum
            ) / max(kr, 1.0)
            if k_res <= c_res + 0.015 and k_res < 0.28:
                best_cx, best_cy, best_r = kx, ky, kr
                best_res = k_res

    best_r = _clamp(best_r, 0.03 * min_dim, 0.65 * min_dim)
    confidence = round(_clamp(1.0 - best_res * 2.1, 0.15, 0.99), 4)
    return {
        "cx": round(_clamp(best_cx / orig_w, 0.0, 1.0), 5),
        "cy": round(_clamp(best_cy / orig_h, 0.0, 1.0), 5),
        "r": round(best_r / min_dim, 5),
        "confidence": confidence,
    }


def _detect_horizon_heuristic(img: Image.Image) -> dict[str, Any]:
    orig_w, orig_h = img.size
    sw = max(48, min(orig_w, 200))
    sh = max(48, min(orig_h, int(round(orig_h * sw / max(1, orig_w)))))
    gray = img.convert("L").resize((sw, sh), Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(radius=0.8))
    buf = gray.tobytes()

    y0 = max(2, int(round(sh * 0.15)))
    y1 = min(sh - 3, int(round(sh * 0.85)))

    row_means = [0.0] * sh
    for y in range(sh):
        off = y * sw
        row_means[y] = sum(buf[off : off + sw]) / float(sw)

    scores: list[tuple[int, float]] = []
    for y in range(y0, y1 + 1):
        up = (y - 1) * sw
        dn = (y + 1) * sw
        local_grad = 0.0
        for x in range(sw):
            local_grad += abs(buf[dn + x] - buf[up + x])
        local_grad /= float(sw)
        band_step = abs(row_means[y + 1] - row_means[y - 1])
        score = local_grad * 0.55 + band_step * 0.85
        scores.append((y, score))

    if not scores:
        return {"cx": 0.5, "cy": 0.5, "horizon_y": 0.5, "r": None, "angle_deg": 0.0, "confidence": 0.1}

    best_y, best_score = max(scores, key=lambda item: item[1])
    med_score = statistics.median(s for _, s in scores)
    ratio = best_score / max(med_score, 1.0)
    confidence = round(_clamp((ratio - 1.0) / 4.5, 0.15, 0.99), 4)
    hy = round(_clamp((best_y + 0.5) / float(sh), 0.15, 0.85), 5)
    return {
        "cx": 0.5,
        "cy": hy,
        "horizon_y": hy,
        "r": None,
        "angle_deg": 0.0,
        "confidence": confidence,
    }


def _detect_axis_heuristic(img: Image.Image) -> dict[str, Any]:
    orig_w, orig_h = img.size
    min_dim = float(min(orig_w, orig_h))
    sw, sh, grad, fg, _ = _compute_edge_and_fg_maps(img, max_dim=180)
    sx_scale = orig_w / float(sw)
    sy_scale = orig_h / float(sh)

    peak_f = max(fg) if fg else 0.0
    peak_g = max(grad) if grad else 0.0
    f_thr = max(14.0, peak_f * 0.30)
    g_thr = max(14.0, peak_g * 0.32)

    pts: list[tuple[float, float, float]] = []
    for y in range(2, sh - 2):
        row_off = y * sw
        py = (y + 0.5) * sy_scale
        for x in range(2, sw - 2):
            idx = row_off + x
            w = 0.0
            if fg[idx] >= f_thr:
                w += fg[idx]
            if grad[idx] >= g_thr:
                w += grad[idx] * 1.25
            if w > 0.0:
                pts.append(((x + 0.5) * sx_scale, py, w))

    if len(pts) < 6:
        return {"cx": 0.5, "cy": 0.5, "angle_deg": 0.0, "r": 0.28, "confidence": 0.1}

    w_sum = sum(w for _, _, w in pts)
    mx = sum(x * w for x, _, w in pts) / w_sum
    my = sum(y * w for _, y, w in pts) / w_sum

    mu20 = sum(w * ((x - mx) ** 2) for x, _, w in pts) / w_sum
    mu02 = sum(w * ((y - my) ** 2) for _, y, w in pts) / w_sum
    mu11 = sum(w * (x - mx) * (y - my) for x, y, w in pts) / w_sum

    angle_rad = 0.5 * math.atan2(2.0 * mu11, mu20 - mu02)
    angle_deg = math.degrees(angle_rad)
    while angle_deg > 90.0:
        angle_deg -= 180.0
    while angle_deg < -90.0:
        angle_deg += 180.0

    trace = max(mu20 + mu02, 1e-6)
    anisotropy = math.sqrt((mu20 - mu02) ** 2 + 4.0 * mu11 * mu11) / trace
    # Major semi-axis scale estimate (2 * sqrt(lambda_max)) normalized to min_dim
    lam_max = 0.5 * (trace + math.sqrt((mu20 - mu02) ** 2 + 4.0 * mu11 * mu11))
    est_r = _clamp((1.8 * math.sqrt(max(lam_max, 1.0))) / min_dim, 0.05, 0.6)
    confidence = round(_clamp(0.2 + anisotropy * 0.78, 0.15, 0.99), 4)

    return {
        "cx": round(_clamp(mx / orig_w, 0.0, 1.0), 5),
        "cy": round(_clamp(my / orig_h, 0.0, 1.0), 5),
        "angle_deg": round(angle_deg, 3),
        "r": round(est_r, 5),
        "confidence": confidence,
    }


def _parse_box_2d(box_2d: Any, orig_w: int, orig_h: int) -> dict[str, Any]:
    if not isinstance(box_2d, (list, tuple)) or len(box_2d) != 4:
        raise StudioError(
            "invalid_input",
            "override['box_2d'] must be a 4-element list [ymin, xmin, ymax, xmax] in 0..1000.",
        )
    try:
        ymin, xmin, ymax, xmax = [float(v) for v in box_2d]
    except (TypeError, ValueError) as exc:
        raise StudioError("invalid_input", f"Non-numeric values in box_2d: {exc}") from exc

    ymin = _clamp(ymin, 0.0, 1000.0)
    xmin = _clamp(xmin, 0.0, 1000.0)
    ymax = _clamp(ymax, 0.0, 1000.0)
    xmax = _clamp(xmax, 0.0, 1000.0)
    if ymax <= ymin or xmax <= xmin:
        raise StudioError(
            "invalid_input",
            f"Invalid box_2d bounds (require ymax > ymin and xmax > xmin): {box_2d}",
        )

    cx = ((xmin + xmax) * 0.5) / 1000.0
    cy = ((ymin + ymax) * 0.5) / 1000.0
    bw_px = ((xmax - xmin) / 1000.0) * orig_w
    bh_px = ((ymax - ymin) / 1000.0) * orig_h
    min_dim = float(min(orig_w, orig_h))
    r_norm = (0.5 * max(bw_px, bh_px)) / max(1.0, min_dim)
    return {
        "cx": round(cx, 5),
        "cy": round(cy, 5),
        "r": round(_clamp(r_norm, 0.02, 0.8), 5),
        "box_2d": [round(ymin, 2), round(xmin, 2), round(ymax, 2), round(xmax, 2)],
        "bbox_scale": round(max(bw_px / orig_w, bh_px / orig_h), 5),
    }


def _detect_bbox_heuristic(img: Image.Image) -> dict[str, Any]:
    orig_w, orig_h = img.size
    sw, sh, grad, fg, _ = _compute_edge_and_fg_maps(img, max_dim=160)
    peak_f = max(fg) if fg else 0.0
    peak_g = max(grad) if grad else 0.0
    f_thr = max(16.0, peak_f * 0.30)
    g_thr = max(16.0, peak_g * 0.35)

    xs: list[int] = []
    ys: list[int] = []
    for y in range(2, sh - 2):
        off = y * sw
        for x in range(2, sw - 2):
            idx = off + x
            if fg[idx] >= f_thr or grad[idx] >= g_thr:
                xs.append(x)
                ys.append(y)

    if len(xs) < 6:
        parsed = _parse_box_2d([220, 220, 780, 780], orig_w, orig_h)
        parsed["confidence"] = 0.15
        return parsed

    xmin = (min(xs) / float(sw)) * 1000.0
    xmax = ((max(xs) + 1) / float(sw)) * 1000.0
    ymin = (min(ys) / float(sh)) * 1000.0
    ymax = ((max(ys) + 1) / float(sh)) * 1000.0
    parsed = _parse_box_2d([ymin, xmin, ymax, xmax], orig_w, orig_h)
    parsed["confidence"] = 0.72
    return parsed


def detect_anchor(
    image_path: str,
    mode: str = "circle",
    override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Detect geometric registration anchor and color metrics for a plate image."""
    if mode not in VALID_ANCHOR_MODES:
        raise StudioError(
            "invalid_input",
            f"Unsupported anchor mode: '{mode}'.",
            hint=f"Choose one of: {', '.join(VALID_ANCHOR_MODES)}",
        )
    if override is not None and not isinstance(override, dict):
        raise StudioError("invalid_input", "override must be a dict or None.")

    abs_path, img = _open_rgb(image_path)
    orig_w, orig_h = img.size
    mean_luma, dominant_hex, hue_deg = _color_metrics(img)

    if mode == "circle":
        base = _detect_circle_heuristic(img)
    elif mode == "horizon":
        base = _detect_horizon_heuristic(img)
    elif mode == "axis":
        base = _detect_axis_heuristic(img)
    else:  # bbox
        if override and "box_2d" in override and override["box_2d"] is not None:
            base = _parse_box_2d(override["box_2d"], orig_w, orig_h)
            base["confidence"] = 1.0
        else:
            base = _detect_bbox_heuristic(img)

    overridden = False
    if override:
        if "box_2d" in override and override["box_2d"] is not None:
            parsed = _parse_box_2d(override["box_2d"], orig_w, orig_h)
            base.update(parsed)
            overridden = True
        for key in ("cx", "cy", "r", "horizon_y", "angle_deg"):
            if key in override and override[key] is not None:
                val = float(override[key])
                if key in ("cx", "cy", "horizon_y"):
                    val = _clamp(val, 0.0, 1.0)
                elif key == "r":
                    val = _clamp(val, 0.01, 1.0)
                elif key == "angle_deg":
                    while val > 90.0:
                        val -= 180.0
                    while val < -90.0:
                        val += 180.0
                base[key] = round(val, 5)
                overridden = True
        if "horizon_y" in override and override["horizon_y"] is not None and "cy" not in override:
            base["cy"] = base["horizon_y"]
        if overridden:
            base["confidence"] = 1.0

    result: dict[str, Any] = {
        "ok": True,
        "image_path": abs_path,
        "mode": mode,
        "dims": {"width": orig_w, "height": orig_h},
        "cx": base.get("cx", 0.5),
        "cy": base.get("cy", 0.5),
        "r": base.get("r"),
        "horizon_y": base.get("horizon_y", base.get("cy", 0.5) if mode == "horizon" else None),
        "angle_deg": base.get("angle_deg", 0.0),
        "box_2d": base.get("box_2d"),
        "confidence": base.get("confidence", 0.5),
        "overridden": overridden,
        "mean_luma": mean_luma,
        "dominant_hex": dominant_hex,
        "hue_deg": hue_deg,
    }
    return result


def build_cut_schedule(
    count: int,
    duration_sec: float = 5.0,
    fps: int = 24,
    curve: str = "accelerate",
) -> list[dict[str, Any]]:
    """Build deterministic match-cut timing schedule summing cleanly to duration_sec and round(duration_sec*fps) frames."""
    if not isinstance(count, int) or count < 1:
        raise StudioError("invalid_input", "count must be an integer >= 1.")
    if duration_sec <= 0:
        raise StudioError("invalid_input", "duration_sec must be > 0.")
    if not isinstance(fps, int) or fps < 1:
        raise StudioError("invalid_input", "fps must be an integer >= 1.")
    if curve not in VALID_CURVES:
        raise StudioError(
            "invalid_input",
            f"Unsupported tempo curve: '{curve}'.",
            hint=f"Choose one of: {', '.join(VALID_CURVES)}",
        )

    total_frames = max(1, int(round(duration_sec * fps)))

    weights: list[float] = []
    for i in range(count):
        u = i / float(max(1, count - 1)) if count > 1 else 0.0
        if curve == "constant":
            w = 1.0
        elif curve == "accelerate":
            w = 2.6 * ((1.0 - u) ** 1.45) + 0.35
        elif curve == "decelerate":
            w = 2.6 * (u ** 1.45) + 0.35
        else:  # pulse
            w = 0.55 + 0.95 * (0.5 + 0.5 * math.cos(2.0 * math.pi * u))
        weights.append(w)

    w_sum = sum(weights) or 1.0
    norm_w = [w / w_sum for w in weights]

    # Hamilton / largest-remainder exact integer frame allocation summing to total_frames
    if total_frames >= count:
        base_frames = [1] * count
        rem = total_frames - count
        raw_extra = [rem * nw for nw in norm_w]
        floors = [int(math.floor(x)) for x in raw_extra]
        leftover = rem - sum(floors)
        order = sorted(range(count), key=lambda i: (raw_extra[i] - floors[i], -i), reverse=True)
        for i in order[:leftover]:
            floors[i] += 1
        frame_counts = [base_frames[i] + floors[i] for i in range(count)]
    else:
        raw = [total_frames * nw for nw in norm_w]
        frame_counts = [int(math.floor(x)) for x in raw]
        leftover = total_frames - sum(frame_counts)
        order = sorted(range(count), key=lambda i: (raw[i] - frame_counts[i], -i), reverse=True)
        for i in order[:leftover]:
            frame_counts[i] += 1

    cuts: list[dict[str, Any]] = []
    cursor_frame = 0
    for i, fc in enumerate(frame_counts):
        start_f = cursor_frame
        end_f = total_frames if i == count - 1 else cursor_frame + fc
        cursor_frame = end_f
        p_start = start_f / float(total_frames)
        p_end = 1.0 if i == count - 1 else (end_f / float(total_frames))
        start_sec = round(p_start * duration_sec, 6)
        end_sec = round(duration_sec, 6) if i == count - 1 else round(p_end * duration_sec, 6)
        dur_sec = round(max(0.0, end_sec - start_sec), 6)
        cuts.append(
            {
                "index": i,
                "start_sec": start_sec,
                "end_sec": end_sec,
                "dur_sec": dur_sec,
                "start_frame": start_f,
                "end_frame": end_f,
                "p_start": round(p_start, 6),
                "p_end": round(p_end, 6),
            }
        )
    return cuts


def _lookup_override(path: str, overrides: dict[str, dict[str, Any]] | None) -> dict[str, Any] | None:
    if not overrides:
        return None
    abs_p = os.path.abspath(path)
    base = os.path.basename(abs_p)
    stem = os.path.splitext(base)[0]
    for key in (path, abs_p, base, stem):
        if key in overrides and isinstance(overrides[key], dict):
            return overrides[key]
    return None


def _default_target_anchor(mode: str, custom: dict[str, Any] | None) -> dict[str, Any]:
    target: dict[str, Any] = {
        "cx": 0.5,
        "cy": 0.5,
        "r": 0.28,
        "horizon_y": 0.52,
        "angle_deg": 0.0,
    }
    if custom:
        if not isinstance(custom, dict):
            raise StudioError("invalid_input", "target_anchor must be a dict or None.")
        for k in ("cx", "cy", "r", "horizon_y", "angle_deg"):
            if k in custom and custom[k] is not None:
                target[k] = float(custom[k])
        if mode == "horizon" and "horizon_y" in custom and "cy" not in custom:
            target["cy"] = target["horizon_y"]
    if mode == "horizon":
        target["cy"] = target["horizon_y"]
    return target


def _warp_plate(
    img: Image.Image,
    anchor: dict[str, Any],
    mode: str,
    size: tuple[int, int],
    target: dict[str, Any],
) -> tuple[Image.Image, dict[str, Any]]:
    """Compute exact affine transform onto (out_w, out_h) with edge-sampled matte backdrop."""
    src_w, src_h = img.size
    out_w, out_h = int(size[0]), int(size[1])
    src_min = float(min(src_w, src_h))
    out_min = float(min(out_w, out_h))

    sx = float(anchor["cx"]) * src_w
    sy = float(anchor["cy"]) * src_h
    tx = float(target["cx"]) * out_w
    ty = float(target["cy"]) * out_h

    theta_deg = 0.0
    if mode == "horizon":
        sy = float(anchor.get("horizon_y", anchor["cy"])) * src_h
        ty = float(target.get("horizon_y", target["cy"])) * out_h
        scale = max(out_w / float(src_w), out_h / float(src_h))
        sx = src_w * 0.5
        tx = out_w * 0.5
    elif mode == "axis":
        src_r = float(anchor.get("r") or 0.28) * src_min
        tgt_r = float(target.get("r") or 0.28) * out_min
        scale = _clamp(tgt_r / max(src_r, 1.0), 0.2, 5.0)
        theta_deg = float(target.get("angle_deg", 0.0)) - float(anchor.get("angle_deg", 0.0))
    else:  # circle or bbox
        src_r = float(anchor.get("r") or 0.28) * src_min
        tgt_r = float(target.get("r") or 0.28) * out_min
        scale = _clamp(tgt_r / max(src_r, 1.0), 0.15, 6.0)

    theta = math.radians(theta_deg)
    inv_s = 1.0 / max(scale, 1e-6)
    cos_t = math.cos(theta)
    sin_t = math.sin(theta)

    # PIL Image.transform AFFINE maps output (x, y) -> source (a*x + b*y + c, d*x + e*y + f)
    a = inv_s * cos_t
    b = inv_s * sin_t
    c = sx - a * tx - b * ty
    d = -inv_s * sin_t
    e = inv_s * cos_t
    f = sy - d * tx - e * ty

    matte_rgb = _sample_border_matte(img)
    src_rgba = img.convert("RGBA")
    # Gently feather outermost 2px alpha edge so border seams dissolve cleanly into matte
    alpha_mask = Image.new("L", (src_w, src_h), 255)
    if src_w > 12 and src_h > 12:
        adraw = ImageDraw.Draw(alpha_mask)
        adraw.rectangle([0, 0, src_w - 1, src_h - 1], outline=96, width=1)
        adraw.rectangle([1, 1, src_w - 2, src_h - 2], outline=192, width=1)
    src_rgba.putalpha(alpha_mask)

    warped = src_rgba.transform(
        (out_w, out_h),
        Image.Transform.AFFINE,
        (a, b, c, d, e, f),
        resample=Image.Resampling.BICUBIC,
        fillcolor=(0, 0, 0, 0),
    )
    backdrop = Image.new("RGBA", (out_w, out_h), (matte_rgb[0], matte_rgb[1], matte_rgb[2], 255))
    composited = Image.alpha_composite(backdrop, warped).convert("RGB")

    # Verify exact mathematical forward projection of source anchor through inverse of (a,b,c,d,e,f)
    det = a * e - b * d
    proj_x = (e * (sx - c) - b * (sy - f)) / det
    proj_y = (-d * (sx - c) + a * (sy - f)) / det
    warp_info = {
        "scale": round(scale, 5),
        "rotation_deg": round(theta_deg, 3),
        "matte_hex": _rgb_to_hex(matte_rgb),
        "projected_target_px": [round(proj_x, 3), round(proj_y, 3)],
        "affine_inv": [round(v, 6) for v in (a, b, c, d, e, f)],
    }
    return composited, warp_info


def _draw_reticle(
    draw: ImageDraw.ImageDraw,
    ox: int,
    oy: int,
    cell_w: int,
    cell_h: int,
    mode: str,
    target: dict[str, Any],
) -> None:
    color = (212, 92, 62)
    cx = ox + float(target["cx"]) * cell_w
    cy = oy + float(target["cy"]) * cell_h
    min_d = float(min(cell_w, cell_h))

    if mode == "horizon":
        hy = oy + float(target.get("horizon_y", target["cy"])) * cell_h
        draw.line([(ox, hy), (ox + cell_w, hy)], fill=color, width=2)
        draw.ellipse([cx - 4, hy - 4, cx + 4, hy + 4], outline=color, width=1)
    elif mode == "axis":
        ang = math.radians(float(target.get("angle_deg", 0.0)))
        half_len = min_d * 0.38
        dx = math.cos(ang) * half_len
        dy = math.sin(ang) * half_len
        draw.line([(cx - dx, cy - dy), (cx + dx, cy + dy)], fill=color, width=2)
        draw.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], outline=color, width=1)
    else:  # circle or bbox
        rad = float(target.get("r", 0.28)) * min_d
        if mode == "bbox":
            draw.rectangle([cx - rad, cy - rad, cx + rad, cy + rad], outline=color, width=2)
        else:
            draw.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], outline=color, width=2)
        arm = max(8.0, min_d * 0.06)
        draw.line([(cx - arm, cy), (cx + arm, cy)], fill=color, width=1)
        draw.line([(cx, cy - arm), (cx, cy + arm)], fill=color, width=1)


def _build_match_cut_sheet(
    frame_records: list[dict[str, Any]],
    out_path: str,
    mode: str,
    target: dict[str, Any],
    draw_reticle: bool,
) -> str:
    n = len(frame_records)
    cols = min(4, max(2, int(math.ceil(math.sqrt(n))))) if n > 1 else 1
    rows = int(math.ceil(n / float(cols)))
    cell_size = 320
    pad = 14
    label_h = 26
    sheet_w = cols * cell_size + (cols + 1) * pad
    sheet_h = rows * (cell_size + label_h) + (rows + 1) * pad

    sheet = Image.new("RGB", (sheet_w, sheet_h), (20, 18, 17))
    draw = ImageDraw.Draw(sheet)

    for idx, rec in enumerate(frame_records):
        r, c = divmod(idx, cols)
        x0 = pad + c * (cell_size + pad)
        y0 = pad + r * (cell_size + label_h + pad)
        lbl = f"#{idx:02d} {rec['start_sec']:.2f}s d={rec['jitter_px']:.1f}px {os.path.basename(rec['source_path'])[:18]}"
        draw.text((x0 + 2, y0 + 5), lbl, fill=(238, 232, 222))

        with Image.open(rec["output_path"]) as im:
            thumb = im.convert("RGB")
            thumb.thumbnail((cell_size, cell_size), Image.Resampling.LANCZOS)
        ox = x0 + (cell_size - thumb.width) // 2
        oy = y0 + label_h + (cell_size - thumb.height) // 2
        sheet.paste(thumb, (ox, oy))
        if draw_reticle:
            _draw_reticle(draw, ox, oy, thumb.width, thumb.height, mode, target)

    sheet.save(out_path, format="JPEG", quality=90)
    return out_path


def register_sequence(
    image_paths: list[str],
    out_dir: str,
    mode: str = "circle",
    size: tuple[int, int] = (1080, 1080),
    target_anchor: dict[str, Any] | None = None,
    overrides: dict[str, dict[str, Any]] | None = None,
    sort_by: str = "none",
    curve: str = "accelerate",
    duration_sec: float = 5.0,
    fps: int = 24,
    draw_reticle_on_sheet: bool = True,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Detect anchors, sort, affine-register frames onto a locked target, and emit schedule + contact sheet."""
    if not isinstance(image_paths, list) or not image_paths:
        raise StudioError("invalid_input", "image_paths must be a non-empty list of image paths.")
    if mode not in VALID_ANCHOR_MODES:
        raise StudioError(
            "invalid_input",
            f"Unsupported anchor mode: '{mode}'.",
            hint=f"Choose one of: {', '.join(VALID_ANCHOR_MODES)}",
        )
    if sort_by not in VALID_SORT_BY:
        raise StudioError(
            "invalid_input",
            f"Unsupported sort_by value: '{sort_by}'.",
            hint=f"Choose one of: {', '.join(VALID_SORT_BY)}",
        )
    if not isinstance(size, (tuple, list)) or len(size) != 2 or int(size[0]) < 32 or int(size[1]) < 32:
        raise StudioError("invalid_input", "size must be a (width, height) tuple of integers >= 32.")

    out_w, out_h = int(size[0]), int(size[1])
    target = _default_target_anchor(mode, target_anchor)
    abs_out = os.path.abspath(out_dir)
    schedule_path = os.path.join(abs_out, "cut_schedule.json")
    sheet_path = os.path.join(abs_out, "match_cut_sheet.jpg")

    detected_entries: list[tuple[str, dict[str, Any]]] = []
    for p in image_paths:
        ov = _lookup_override(p, overrides)
        anc = detect_anchor(p, mode=mode, override=ov)
        detected_entries.append((anc["image_path"], anc))

    if sort_by == "luma":
        detected_entries.sort(key=lambda item: float(item[1]["mean_luma"]))
    elif sort_by == "hue":
        detected_entries.sort(key=lambda item: float(item[1]["hue_deg"]))
    elif sort_by == "scale":
        detected_entries.sort(key=lambda item: float(item[1].get("r") or 0.0))

    cuts = build_cut_schedule(len(detected_entries), duration_sec=duration_sec, fps=fps, curve=curve)

    if dry_run:
        planned_frames: list[dict[str, Any]] = []
        for idx, ((src_abs, anc), cut) in enumerate(zip(detected_entries, cuts)):
            fname = f"frame_{idx:03d}.jpg"
            planned_frames.append(
                {
                    **cut,
                    "file": fname,
                    "output_path": os.path.join(abs_out, fname),
                    "source_path": src_abs,
                    "anchor": anc,
                    "jitter_px": 0.0,
                }
            )
        return {
            "ok": True,
            "dry_run": True,
            "mode": mode,
            "count": len(planned_frames),
            "size": [out_w, out_h],
            "target_anchor": target,
            "sort_by": sort_by,
            "curve": curve,
            "duration_sec": float(duration_sec),
            "fps": int(fps),
            "max_jitter_px": 0.0,
            "mean_jitter_px": 0.0,
            "schedule_path": schedule_path,
            "contact_sheet": sheet_path,
            "frames": planned_frames,
        }

    os.makedirs(abs_out, exist_ok=True)
    frame_records: list[dict[str, Any]] = []
    jitters: list[float] = []

    for idx, ((src_abs, anc), cut) in enumerate(zip(detected_entries, cuts)):
        _, src_img = _open_rgb(src_abs)
        warped_img, warp_info = _warp_plate(src_img, anc, mode, (out_w, out_h), target)
        fname = f"frame_{idx:03d}.jpg"
        out_path = os.path.join(abs_out, fname)
        warped_img.save(out_path, format="JPEG", quality=92)

        # Post-warp anchor verification
        tx_px = float(target["cx"]) * out_w
        ty_px = float(target.get("horizon_y", target["cy"]) if mode == "horizon" else target["cy"]) * out_h
        if anc.get("overridden") or mode == "bbox":
            px_out, py_out = warp_info["projected_target_px"]
            jitter_px = math.hypot(px_out - tx_px, py_out - ty_px)
            post_anchor = None
        else:
            post_anchor = detect_anchor(out_path, mode=mode)
            if mode == "horizon":
                post_y = float(post_anchor.get("horizon_y", post_anchor["cy"])) * out_h
                jitter_px = abs(post_y - ty_px)
            else:
                post_x = float(post_anchor["cx"]) * out_w
                post_y = float(post_anchor["cy"]) * out_h
                jitter_px = math.hypot(post_x - tx_px, post_y - ty_px)

        jitter_px = round(jitter_px, 3)
        jitters.append(jitter_px)
        frame_records.append(
            {
                **cut,
                "file": fname,
                "output_path": out_path,
                "source_path": src_abs,
                "title": os.path.splitext(os.path.basename(src_abs))[0],
                "anchor": anc,
                "post_anchor": post_anchor,
                "warp": warp_info,
                "jitter_px": jitter_px,
            }
        )

    max_jitter = round(max(jitters), 3) if jitters else 0.0
    mean_jitter = round(statistics.mean(jitters), 3) if jitters else 0.0

    _build_match_cut_sheet(frame_records, sheet_path, mode, target, draw_reticle_on_sheet)

    schedule_doc = {
        "schema": "visual-essay-studio.match-cut.schedule/v1",
        "mode": mode,
        "size": [out_w, out_h],
        "target_anchor": target,
        "sort_by": sort_by,
        "curve": curve,
        "duration_sec": float(duration_sec),
        "fps": int(fps),
        "max_jitter_px": max_jitter,
        "mean_jitter_px": mean_jitter,
        "cuts": [
            {
                "index": rec["index"],
                "file": rec["file"],
                "title": rec["title"],
                "start_sec": rec["start_sec"],
                "end_sec": rec["end_sec"],
                "dur_sec": rec["dur_sec"],
                "start_frame": rec["start_frame"],
                "end_frame": rec["end_frame"],
                "p_start": rec["p_start"],
                "p_end": rec["p_end"],
                "jitter_px": rec["jitter_px"],
                "matte_hex": rec["warp"]["matte_hex"],
                "mean_luma": rec["anchor"]["mean_luma"],
                "dominant_hex": rec["anchor"]["dominant_hex"],
            }
            for rec in frame_records
        ],
    }
    with open(schedule_path, "w", encoding="utf-8") as sf:
        json.dump(schedule_doc, sf, indent=2)

    return {
        "ok": True,
        "dry_run": False,
        "mode": mode,
        "count": len(frame_records),
        "size": [out_w, out_h],
        "target_anchor": target,
        "sort_by": sort_by,
        "curve": curve,
        "duration_sec": float(duration_sec),
        "fps": int(fps),
        "max_jitter_px": max_jitter,
        "mean_jitter_px": mean_jitter,
        "schedule_path": schedule_path,
        "contact_sheet": sheet_path,
        "frames": frame_records,
    }
