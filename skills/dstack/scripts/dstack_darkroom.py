#!/usr/bin/env python3
"""dstack v5.0.0 Living Darkroom Engine (Pure stdlib + PIL; optional google-genai for --backend gemini).

Provides four composable modules imported cleanly by dstack_cli.py:
  1. extract_relief_maps (relief) — Sobel tangent-space Normal + Depth + Micro-Roughness maps.
  2. Taste Manifold (taste_add / taste_score / taste_antipode) — 64-dim Perceptual Craft Vector
     or live gemini-embedding-2 vector space with T+ canon attraction, T- slop repulsion, & antipode jump.
  3. Calibrated Jury (calibrate_jury) — Deterministic + local-calibrated-v6 or live v1beta
     gemini-decision-1 confidence-gated action router (PIXELS_PASSED | ROUND_TRIP_RELIGHT |
     AUTO_FIX_HTML | HUMAN_TASTE_PINUP | ANTIPODE_JUMP).
  4. Nano Banana 3 Optical Darkroom (decompose_layers / generate_svg_layering / rebake_physics) —
     Single-call layer decomposition with alpha bbox manifests, editable layered SVG generation
     via generation_config.image_config.task="svg_layering", and final-stage geometry-locked
     light/reflection physics re-bake gated by pixel-diff and calibrated jury.
"""

from __future__ import annotations

import base64
import io
import json
import math
import os
import re
import tempfile
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageFilter

# ---------------------------------------------------------------------------
# 1. 2.5D Physical Relief Extraction (Normal + Pseudo-Depth + Micro-Roughness)
# ---------------------------------------------------------------------------


def _pil_pixels(im: Image.Image) -> list[Any]:
    if hasattr(im, "get_flattened_data"):
        return list(im.get_flattened_data())
    return list(im.getdata())


def extract_relief_maps(
    image_path: str | Path,
    out_dir: str | Path,
    *,
    prefix: str | None = None,
    strength: float = 2.6,
    max_dim: int = 0,
    b64_json: str | Path | None = None,
    backend: str = "local",
    model: str = "_DEFAULT",
    image_size: str = "2K",
    thinking_level: str = "high",
) -> dict[str, Any]:
    """Derive tangent-space Normal, Pseudo-Depth, and Micro-Roughness maps from a 2D plate."""
    src = Path(image_path)
    if not src.is_file():
        raise FileNotFoundError(f"Input image not found: {src}")
    if strength <= 0.0:
        raise ValueError(f"strength must be > 0, got {strength}")
    if max_dim < 0:
        raise ValueError(f"max_dim must be >= 0, got {max_dim}")
    if backend not in ("local", "gemini"):
        raise ValueError(f"Unsupported relief backend '{backend}'; choose 'local' or 'gemini'.")

    used_model = _NB3_DEFAULT_MODEL if model == "_DEFAULT" else model

    with Image.open(src) as im:
        rgba = im.convert("RGBA")

    if max_dim > 0 and max(rgba.width, rgba.height) > max_dim:
        scale = max_dim / float(max(rgba.width, rgba.height))
        nw = max(8, round(rgba.width * scale))
        nh = max(8, round(rgba.height * scale))
        rgba = rgba.resize((nw, nh), Image.Resampling.LANCZOS)

    w, h = rgba.size
    rgb = rgba.convert("RGB")
    lum_im = rgb.convert("L")
    alpha_im = rgba.split()[3]

    # Pre-smoothed height and local micro-detail via PIL C filters
    height_smooth = lum_im.filter(ImageFilter.GaussianBlur(0.85))
    blur_coarse = lum_im.filter(ImageFilter.GaussianBlur(2.4))
    blur_radius = max(3.5, min(w, h) * 0.045)
    alpha_bevel = alpha_im.filter(ImageFilter.GaussianBlur(blur_radius))

    hpx = _pil_pixels(height_smooth)
    cpx = _pil_pixels(blur_coarse)
    lpx = _pil_pixels(lum_im)
    apx = _pil_pixels(alpha_im)
    bpx = _pil_pixels(alpha_bevel)
    rgb_data = _pil_pixels(rgb)

    normal_out: list[tuple[int, int, int]] = [(128, 128, 255)] * (w * h)
    depth_out: list[int] = [0] * (w * h)
    rough_out: list[int] = [180] * (w * h)

    energy_sum = 0.0
    rough_sum = 0.0
    fg_count = 0

    for y in range(h):
        ym = max(0, y - 1)
        yp = min(h - 1, y + 1)
        row_m = ym * w
        row_0 = y * w
        row_p = yp * w
        for x in range(w):
            idx = row_0 + x
            alpha_val = apx[idx]
            if alpha_val <= 8:
                continue

            xm = max(0, x - 1)
            xp = min(w - 1, x + 1)

            # 3x3 Sobel gradients on height field (+ mild depth-bevel slope)
            h00 = hpx[row_m + xm] * 0.8 + bpx[row_m + xm] * 0.2
            h01 = hpx[row_m + x] * 0.8 + bpx[row_m + x] * 0.2
            h02 = hpx[row_m + xp] * 0.8 + bpx[row_m + xp] * 0.2
            h10 = hpx[row_0 + xm] * 0.8 + bpx[row_0 + xm] * 0.2
            h12 = hpx[row_0 + xp] * 0.8 + bpx[row_0 + xp] * 0.2
            h20 = hpx[row_p + xm] * 0.8 + bpx[row_p + xm] * 0.2
            h21 = hpx[row_p + x] * 0.8 + bpx[row_p + x] * 0.2
            h22 = hpx[row_p + xp] * 0.8 + bpx[row_p + xp] * 0.2

            gx = ((-h00 - 2.0 * h10 - h20) + (h02 + 2.0 * h12 + h22)) / (4.0 * 255.0)
            gy = ((-h00 - 2.0 * h01 - h02) + (h20 + 2.0 * h21 + h22)) / (4.0 * 255.0)

            nx = -gx * strength
            ny = -gy * strength
            nz = 1.0
            inv_len = 1.0 / math.sqrt(nx * nx + ny * ny + nz * nz)
            nx *= inv_len
            ny *= inv_len
            nz *= inv_len

            normal_out[idx] = (
                max(0, min(255, round((nx * 0.5 + 0.5) * 255.0))),
                max(0, min(255, round((ny * 0.5 + 0.5) * 255.0))),
                max(0, min(255, round((nz * 0.5 + 0.5) * 255.0))),
            )

            # Depth blends silhouette distance curvature + tonal relief
            depth_val = round(0.58 * bpx[idx] + 0.42 * lpx[idx])
            depth_out[idx] = max(0, min(255, depth_val))

            # Micro-roughness: smooth metallic/glass surfaces (high chroma warm or crisp speculars) map lower (glossier),
            # pitted stone/matte paper gradient variance maps higher
            r_c, g_c, b_c = rgb_data[idx]
            detail_var = abs(lpx[idx] - cpx[idx])
            metallic_gold = max(0, min(r_c, g_c) - b_c)
            rough_val = 148.0 + detail_var * 2.4 - (lpx[idx] * 0.28) - (metallic_gold * 0.55)
            clamped_rough = max(28, min(245, round(rough_val)))
            rough_out[idx] = clamped_rough

            energy_sum += math.sqrt(gx * gx + gy * gy)
            rough_sum += clamped_rough / 255.0
            fg_count += 1

    norm_img = Image.new("RGB", (w, h))
    norm_img.putdata(normal_out)
    depth_img = Image.new("L", (w, h))
    depth_img.putdata(depth_out)
    rough_img = Image.new("L", (w, h))
    rough_img.putdata(rough_out)

    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    stem = prefix or src.stem
    norm_path = out_root / f"{stem}_normal.png"
    depth_path = out_root / f"{stem}_depth.png"
    rough_path = out_root / f"{stem}_roughness.png"
    ao_path = out_root / f"{stem}_ao.png"

    used_backend = "local"
    perception_meta: dict[str, Any] = {}
    if backend == "gemini":
        import dstack_studio

        n_res = dstack_studio.perceive_visual_map(
            src,
            out_root,
            mode="normals",
            prefix=stem,
            backend="gemini",
            model=used_model,
            image_size=image_size,
            thinking_level=thinking_level,
        )
        d_res = dstack_studio.perceive_visual_map(
            src,
            out_root,
            mode="depth",
            prefix=stem,
            backend="gemini",
            model=used_model,
            image_size=image_size,
            thinking_level=thinking_level,
        )
        with Image.open(n_res["map_path"]) as n_im:
            norm_img = n_im.convert("RGB").resize((w, h), Image.Resampling.LANCZOS)
        with Image.open(d_res["map_path"]) as d_im:
            depth_img = d_im.convert("L").resize((w, h), Image.Resampling.LANCZOS)
        used_backend = used_model
        perception_meta = {
            "normals_usage": n_res.get("usage") or {},
            "depth_usage": d_res.get("usage") or {},
        }

    # Derive crevice ambient occlusion map from depth concavity
    depth_for_ao = depth_img if depth_img.mode == "L" else depth_img.convert("L")
    ao_blur = depth_for_ao.filter(ImageFilter.GaussianBlur(radius=max(3.0, min(w, h) * 0.018)))
    d_raw = _pil_pixels(depth_for_ao)
    b_raw = _pil_pixels(ao_blur)
    ao_vals: list[int] = [255] * (w * h)
    for idx in range(w * h):
        if apx[idx] <= 8:
            continue
        cavity = max(0.0, (b_raw[idx] - d_raw[idx]) / 255.0)
        ao_f = max(0.28, 1.0 - min(0.72, cavity * 3.4))
        ao_vals[idx] = max(72, min(255, round(ao_f * 255.0)))
    ao_img = Image.new("L", (w, h))
    ao_img.putdata(ao_vals)

    norm_img.save(norm_path, format="PNG", optimize=True)
    depth_img.save(depth_path, format="PNG", optimize=True)
    rough_img.save(rough_path, format="PNG", optimize=True)
    ao_img.save(ao_path, format="PNG", optimize=True)

    mean_roughness = round(rough_sum / max(1, fg_count), 4)
    relief_energy = round(energy_sum / max(1, fg_count), 4)

    result: dict[str, Any] = {
        "ok": True,
        "command": "relief",
        "backend": used_backend,
        "size": [w, h],
        "normal_path": str(norm_path),
        "depth_path": str(depth_path),
        "roughness_path": str(rough_path),
        "ao_path": str(ao_path),
        "mean_roughness": mean_roughness,
        "relief_energy": relief_energy,
    }
    if perception_meta:
        result["perception"] = perception_meta

    if b64_json is not None:
        b64_payload: dict[str, str] = {}
        for k, im_obj in (("normal", norm_img), ("depth", depth_img), ("roughness", rough_img), ("ao", ao_img)):
            buf = io.BytesIO()
            im_obj.save(buf, format="PNG", optimize=True)
            b64_payload[k] = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
        b64_path = Path(b64_json)
        b64_path.parent.mkdir(parents=True, exist_ok=True)
        b64_path.write_text(json.dumps(b64_payload), encoding="utf-8")
        result["b64_json"] = str(b64_path)

    return result


# ---------------------------------------------------------------------------
# 2. Taste Manifold (64-dim Perceptual Craft Vector or gemini-embedding-2)
# ---------------------------------------------------------------------------


def _cosine(a: list[float], b: list[float]) -> float:
    if len(a) != len(b):
        raise ValueError(f"Embedding dimension mismatch: {len(a)} vs {len(b)}")
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na <= 1e-12 or nb <= 1e-12:
        return 0.0
    return dot / (na * nb)


def _normalize(vec: list[float]) -> list[float]:
    n = math.sqrt(sum(x * x for x in vec))
    if n <= 1e-12:
        return [0.0] * len(vec)
    return [x / n for x in vec]


def _rgb_to_hsv_fast(r: int, g: int, b: int) -> tuple[float, float, float]:
    rf, gf, bf = r / 255.0, g / 255.0, b / 255.0
    mx = max(rf, gf, bf)
    mn = min(rf, gf, bf)
    df = mx - mn
    if df < 1e-6:
        h = 0.0
    elif mx == rf:
        h = (60.0 * (((gf - bf) / df) % 6.0))
    elif mx == gf:
        h = 60.0 * (((bf - rf) / df) + 2.0)
    else:
        h = 60.0 * (((rf - gf) / df) + 4.0)
    s = 0.0 if mx < 1e-6 else df / mx
    return h % 360.0, s, mx


def _local_perceptual_64d(image_path: Path) -> tuple[list[float], dict[str, float]]:
    """Compute an L2-normalized 64-dim Perceptual Craft Vector separating monochrome/dyad/editorial discipline from multi-hue AI slop."""
    with Image.open(image_path) as im:
        if im.mode == "RGBA":
            bg = Image.new("RGB", im.size, (12, 12, 14))
            bg.paste(im, mask=im.split()[3])
            rgb = bg
        else:
            rgb = im.convert("RGB")
        small = rgb.resize((96, 128), Image.Resampling.BILINEAR)

    w, h = small.size
    pixels = _pil_pixels(small)
    n = w * h

    # Block A (16 dims): 4x4 signed two-value notan grid
    grid_sum = [0.0] * 16
    grid_cnt = [0] * 16

    # Block B (12 dims): 12 hue bins weighted by saturation energy
    hue_bins = [0.0] * 12

    # Block C (8 dims): Chroma tiers & discipline signals
    calm_cnt = 0
    muted_cnt = 0
    accent_cnt = 0
    neon_cnt = 0
    magenta_cyan_slop = 0
    mc_slop_mask = [False] * n

    # Block D (8 dims): 8-zone luma histogram
    luma_hist = [0.0] * 8
    lumas = [0.0] * n
    warmth_sum = 0.0
    sat_sum = 0.0

    margin_x = int(w * 0.12)
    margin_y = int(h * 0.12)

    for y in range(h):
        gy = min(3, (y * 4) // h)
        row_off = y * w
        for x in range(w):
            idx = row_off + x
            r, g, b = pixels[idx]
            luma = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0
            lumas[idx] = luma

            gx = min(3, (x * 4) // w)
            gidx = gy * 4 + gx
            grid_sum[gidx] += luma
            grid_cnt[gidx] += 1

            z_bin = min(7, int(luma * 8.0))
            luma_hist[z_bin] += 1.0

            warmth_sum += (r - b) / 255.0

            hue, sat, _val = _rgb_to_hsv_fast(r, g, b)
            chroma_approx = max(r, g, b) - min(r, g, b)
            sat_sum += sat

            if chroma_approx < 22:
                calm_cnt += 1
            elif chroma_approx < 65:
                muted_cnt += 1
            elif chroma_approx < 120:
                accent_cnt += 1
            else:
                neon_cnt += 1

            if sat > 0.22 and chroma_approx > 30:
                hb = min(11, int(hue // 30.0))
                hue_bins[hb] += sat

            # High-sat cyan (170..220) or electric magenta/purple (270..335) typical of neon AI slop
            if sat > 0.55 and chroma_approx > 90 and (170.0 <= hue <= 220.0 or 270.0 <= hue <= 335.0):
                magenta_cyan_slop += 1
                mc_slop_mask[idx] = True

    # Block E (12 dims): Sobel gradient orientation & clutter
    orient_bins = [0.0] * 8
    edge_sum = 0.0
    center_edge = 0.0
    center_cnt = 0
    border_edge = 0.0
    border_cnt = 0
    border_calm_cnt = 0
    clutter_px = 0

    for y in range(1, h - 1):
        row_m = (y - 1) * w
        row_0 = y * w
        row_p = (y + 1) * w
        in_center = (h * 0.22) <= y <= (h * 0.78)
        for x in range(1, w - 1):
            gx = (
                (-lumas[row_m + x - 1] - 2.0 * lumas[row_0 + x - 1] - lumas[row_p + x - 1])
                + (lumas[row_m + x + 1] + 2.0 * lumas[row_0 + x + 1] + lumas[row_p + x + 1])
            ) * 0.25
            gy = (
                (-lumas[row_m + x - 1] - 2.0 * lumas[row_m + x] - lumas[row_m + x + 1])
                + (lumas[row_p + x - 1] + 2.0 * lumas[row_p + x] + lumas[row_p + x + 1])
            ) * 0.25
            mag = math.sqrt(gx * gx + gy * gy)
            edge_sum += mag
            if mag > 0.14:
                clutter_px += 1
            ang = (math.atan2(gy, gx) + math.pi) / (2.0 * math.pi)
            ob = min(7, int(ang * 8.0))
            orient_bins[ob] += mag

            if in_center and (w * 0.22) <= x <= (w * 0.78):
                center_edge += mag
                center_cnt += 1
            elif y < margin_y or y >= h - margin_y or x < margin_x or x >= w - margin_x:
                border_edge += mag
                border_cnt += 1
                if mag < 0.085 and not mc_slop_mask[row_0 + x]:
                    border_calm_cnt += 1

    block_a = [
        ((grid_sum[i] / max(1, grid_cnt[i])) - 0.5) * 1.4
        for i in range(16)
    ]

    hue_total = sum(hue_bins) + 1e-9
    block_b = [(v / max(float(n), hue_total)) * 2.2 for v in hue_bins]

    sorted_hues = sorted(hue_bins, reverse=True)
    top2_share = (sorted_hues[0] + sorted_hues[1]) / hue_total if sum(hue_bins) > 5.0 else 1.0
    hue_entropy = 0.0
    if sum(hue_bins) > 5.0:
        for hb_val in hue_bins:
            p = hb_val / hue_total
            if p > 1e-6:
                hue_entropy -= p * math.log(p)
        hue_entropy /= math.log(12.0)

    calm_frac = calm_cnt / n
    muted_frac = muted_cnt / n
    accent_frac = accent_cnt / n
    neon_frac = neon_cnt / n
    mc_slop_frac = magenta_cyan_slop / n
    corner_calm_frac = border_calm_cnt / max(1, border_cnt)

    block_c = [
        (calm_frac - 0.5) * 1.6,
        muted_frac * 1.4,
        accent_frac * 1.2,
        -neon_frac * 2.8,
        -(hue_entropy - 0.35) * 2.4,
        -mc_slop_frac * 4.5,
        (corner_calm_frac - 0.45) * 2.2,
        (top2_share - 0.55) * 1.8,
    ]

    block_d = [(v / n) * 2.0 for v in luma_hist]

    orient_tot = sum(orient_bins) + 1e-9
    mean_edge = edge_sum / max(1, (w - 2) * (h - 2))
    clutter_frac = clutter_px / max(1, (w - 2) * (h - 2))
    border_edge_mean = border_edge / max(1, border_cnt)
    center_edge_mean = center_edge / max(1, center_cnt)
    mean_luma = sum(lumas) / n
    luma_std = math.sqrt(sum((lv - mean_luma) ** 2 for lv in lumas) / n)

    block_e = [(v / orient_tot) * 1.8 for v in orient_bins] + [
        mean_edge * 2.0,
        -(clutter_frac - 0.14) * 2.6,
        -(border_edge_mean - 0.04) * 2.5,
        luma_std * 2.0,
    ]

    luma_sorted = sorted(lumas)
    p5 = luma_sorted[int(0.05 * (n - 1))]
    p95 = luma_sorted[int(0.95 * (n - 1))]
    left_luma = sum(lumas[y * w + x] for y in range(h) for x in range(w // 2)) / max(1, n // 2)
    right_luma = sum(lumas[y * w + x] for y in range(h) for x in range(w // 2, w)) / max(1, n // 2)
    top_luma = sum(lumas[: n // 2]) / max(1, n // 2)
    bot_luma = sum(lumas[n // 2 :]) / max(1, n // 2)
    notan_split = sum(1 for lv in lumas if abs(lv - mean_luma) > 0.22) / n
    focal_ratio = min(3.0, center_edge_mean / max(0.015, border_edge_mean))

    block_f = [
        (focal_ratio - 1.2) * 0.9,
        (left_luma - right_luma) * 1.5,
        (top_luma - bot_luma) * 1.5,
        (warmth_sum / n) * 1.6,
        (p95 - p5) * 1.4,
        (1.0 - p95) * 0.8,
        p5 * 0.8,
        notan_split * 1.5,
    ]

    raw_vec = block_a + block_b + block_c + block_d + block_e + block_f
    assert len(raw_vec) == 64

    metrics = {
        "calm_frac": round(calm_frac, 4),
        "neon_frac": round(neon_frac, 4),
        "hue_entropy": round(hue_entropy, 4),
        "magenta_cyan_slop": round(mc_slop_frac, 4),
        "corner_calm": round(corner_calm_frac, 4),
        "clutter_frac": round(clutter_frac, 4),
        "top2_hue_share": round(top2_share, 4),
        "luma_std": round(luma_std, 4),
        "focal_ratio": round(focal_ratio, 4),
    }
    return _normalize(raw_vec), metrics


def _image_bytes_and_mime(src: Path) -> tuple[bytes, str]:
    suffix = src.suffix.lower()
    if suffix in (".jpg", ".jpeg"):
        return src.read_bytes(), "image/jpeg"
    if suffix == ".png":
        return src.read_bytes(), "image/png"
    buf = io.BytesIO()
    with Image.open(src) as im:
        im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB").save(buf, format="PNG")
    return buf.getvalue(), "image/png"


def _embed_image(image_path: str | Path, *, backend: str = "local") -> tuple[list[float], str, dict[str, float]]:
    src = Path(image_path)
    if not src.is_file():
        raise FileNotFoundError(f"Image not found: {src}")
    if backend not in ("auto", "local", "gemini"):
        raise ValueError(f"Unsupported backend '{backend}'; choose 'auto', 'local', or 'gemini'.")

    vec_local, metrics = _local_perceptual_64d(src)
    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_ACCESS_TOKEN") or ""
    if backend == "gemini" or (backend == "auto" and bool(api_key)):
        raw, mime = _image_bytes_and_mime(src)
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=api_key) if api_key else genai.Client()
            resp = client.models.embed_content(
                model="gemini-embedding-2",
                contents=[types.Part.from_bytes(data=raw, mime_type=mime)],
            )
            emb = _normalize([float(x) for x in resp.embeddings[0].values])
            return emb, "gemini-embedding-2", metrics
        except ImportError:
            if not api_key:
                if backend == "gemini":
                    raise ValueError("gemini-embedding-2 requires GEMINI_API_KEY or google-genai client credentials.") from None
            else:
                try:
                    b64 = base64.b64encode(raw).decode("ascii")
                    body = json.dumps({
                        "model": "models/gemini-embedding-2",
                        "content": {"parts": [{"inlineData": {"mimeType": mime, "data": b64}}]},
                    }).encode("utf-8")
                    req = urllib.request.Request(
                        "https://generativelanguage.googleapis.com/v1beta/models/gemini-embedding-2:embedContent",
                        data=body,
                        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
                        method="POST",
                    )
                    with urllib.request.urlopen(req, timeout=45) as resp:
                        data = json.loads(resp.read().decode("utf-8"))
                    vals = data.get("embedding", {}).get("values", [])
                    if not vals:
                        raise ValueError(f"Empty embedding values from gemini-embedding-2: {data}")
                    emb = _normalize([float(x) for x in vals])
                    return emb, "gemini-embedding-2", metrics
                except Exception as exc:
                    if backend == "gemini":
                        raise ValueError(f"gemini-embedding-2 backend failed: {exc}") from exc
        except Exception as exc:
            if backend == "gemini":
                raise ValueError(f"gemini-embedding-2 backend failed: {exc}") from exc

    return vec_local, "local-perceptual-64d", metrics


def _load_manifold(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {"version": "5.0.0", "backend": None, "entries": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    if "entries" not in data or not isinstance(data["entries"], list):
        raise ValueError(f"Corrupt manifold JSON at {path}")
    return data


def taste_add(
    manifold_path: str | Path,
    image_path: str | Path,
    *,
    pole: str = "positive",
    label: str | None = None,
    notes: str = "",
    backend: str = "local",
) -> dict[str, Any]:
    """Add an image anchor to the Taste Manifold under pole positive (T+), negative (T-), or history (H)."""
    if pole not in ("positive", "negative", "history"):
        raise ValueError(f"pole must be 'positive', 'negative', or 'history', got '{pole}'")
    mpath = Path(manifold_path)
    manifold = _load_manifold(mpath)
    vec, used_backend, metrics = _embed_image(image_path, backend=backend)

    if manifold.get("backend") and manifold["backend"] != used_backend and manifold["entries"]:
        raise ValueError(
            f"Manifold backend mismatch: existing entries use '{manifold['backend']}', got '{used_backend}'."
        )
    manifold["backend"] = used_backend

    src = Path(image_path)
    entry_label = label or src.stem
    entry_id = f"{pole}:{entry_label}"

    new_entry = {
        "id": entry_id,
        "pole": pole,
        "label": entry_label,
        "path": str(src),
        "notes": notes,
        "added_at": datetime.now(UTC).isoformat(),
        "metrics": metrics,
        "vector": vec,
    }
    entries = [e for e in manifold["entries"] if e.get("id") != entry_id]
    entries.append(new_entry)
    manifold["entries"] = entries

    mpath.parent.mkdir(parents=True, exist_ok=True)
    mpath.write_text(json.dumps(manifold, indent=2), encoding="utf-8")

    counts = {
        "positive": sum(1 for e in entries if e["pole"] == "positive"),
        "negative": sum(1 for e in entries if e["pole"] == "negative"),
        "history": sum(1 for e in entries if e["pole"] == "history"),
    }
    return {
        "ok": True,
        "command": "taste-add",
        "backend": used_backend,
        "id": entry_id,
        "pole": pole,
        "label": entry_label,
        "counts": counts,
        "metrics": metrics,
        "manifold_path": str(mpath),
    }


def taste_score(
    manifold_path: str | Path,
    image_path: str | Path,
    *,
    lambda_slop: float = 0.85,
    alpha_history: float = 0.25,
    backend: str = "local",
) -> dict[str, Any]:
    """Score a candidate plate against T+ canon attraction, T- slop repulsion, and portfolio H novelty."""
    mpath = Path(manifold_path)
    if not mpath.is_file():
        raise FileNotFoundError(f"Manifold file not found: {mpath}")
    manifold = _load_manifold(mpath)
    entries = manifold["entries"]
    if not entries:
        raise ValueError("Taste manifold is empty; add anchors with 'taste <file> add ...' first.")

    vec, used_backend, metrics = _embed_image(image_path, backend=backend)
    if manifold.get("backend") and manifold["backend"] != used_backend:
        if used_backend != "local-perceptual-64d" and backend == "auto":
            vec, metrics = _local_perceptual_64d(Path(image_path))
            used_backend = "local-perceptual-64d"
        else:
            raise ValueError(
                f"Manifold uses '{manifold['backend']}', candidate embedded with '{used_backend}'."
            )

    pos = [e for e in entries if e["pole"] == "positive"]
    neg = [e for e in entries if e["pole"] == "negative"]
    hist = [e for e in entries if e["pole"] == "history"]

    pos_sims = [(e["label"], _cosine(vec, e["vector"])) for e in pos]
    neg_sims = [(e["label"], _cosine(vec, e["vector"])) for e in neg]
    hist_sims = [(e["label"], _cosine(vec, e["vector"])) for e in hist]

    best_pos = max(pos_sims, key=lambda x: x[1]) if pos_sims else ("none", 0.0)
    best_neg = max(neg_sims, key=lambda x: x[1]) if neg_sims else ("none", 0.0)
    mean_hist = sum(s for _, s in hist_sims) / len(hist_sims) if hist_sims else 0.0
    max_hist = max((s for _, s in hist_sims), default=0.0)

    pos_pull = best_pos[1]
    slop_sim = best_neg[1]
    taste_pull = pos_pull - lambda_slop * slop_sim - alpha_history * mean_hist

    # A positive reference can explicitly authorize its palette for this manifold.
    # Require both a close embedding match and similar color coverage; a generic
    # affinity for the composition alone cannot waive the color heuristic.
    color_features = ("magenta_cyan_slop", "neon_frac", "hue_entropy")
    palette_reference = next((
        entry["label"] for entry, (_, similarity) in zip(pos, pos_sims)
        if similarity >= 0.95 and similarity > slop_sim
        and all(abs(metrics[k] - entry.get("metrics", {}).get(k, -1.0)) <= 0.08 for k in color_features)
    ), None)
    color_warning = (
        metrics["magenta_cyan_slop"] >= 0.14
        or (metrics["neon_frac"] >= 0.25 and metrics["hue_entropy"] >= 0.65)
    )
    # Productively surprising ridge: craft pulls toward T+ without collapsing into T- or exact clone of H
    novelty = max(0.0, 1.0 - max_hist)
    in_slop_basin = bool(
        (neg_sims and slop_sim >= pos_pull)
        or taste_pull < -0.05
        or (color_warning and palette_reference is None)
    )

    tension_ridge = max(0.0, min(1.0, (pos_pull * 0.55) + (1.0 - slop_sim) * 0.30 + novelty * 0.15))
    if in_slop_basin:
        tension_ridge = min(tension_ridge, 0.25)

    return {
        "ok": not in_slop_basin,
        "command": "taste-score",
        "backend": used_backend,
        "image": str(image_path),
        "pos_pull": round(pos_pull, 4),
        "slop_sim": round(slop_sim, 4),
        "history_sim": round(mean_hist, 4),
        "taste_pull": round(taste_pull, 4),
        "tension_ridge": round(tension_ridge, 4),
        "nearest_positive": {"label": best_pos[0], "cosine": round(best_pos[1], 4)},
        "nearest_slop": {"label": best_neg[0], "cosine": round(best_neg[1], 4)},
        "in_slop_basin": in_slop_basin,
        "color_warning": color_warning,
        "palette_reference": palette_reference,
        "metrics": metrics,
        "vector": vec,
    }


def taste_antipode(
    manifold_path: str | Path,
    *,
    anchor_a: str | None = None,
    anchor_b: str | None = None,
    backend: str = "local",
) -> dict[str, Any]:
    """Compute a generative antipode vector jumping out of portfolio ruts & T- slop basins."""
    del backend  # Stored manifold already holds aligned vectors
    mpath = Path(manifold_path)
    if not mpath.is_file():
        raise FileNotFoundError(f"Manifold file not found: {mpath}")
    manifold = _load_manifold(mpath)
    entries = manifold["entries"]
    pos = [e for e in entries if e["pole"] == "positive"]
    if len(pos) < 2:
        raise ValueError("taste antipode requires at least 2 positive (T+) anchors in the manifold.")

    if anchor_a and anchor_b:
        ea = next((e for e in pos if e["label"] == anchor_a or e["id"] == anchor_a), None)
        eb = next((e for e in pos if e["label"] == anchor_b or e["id"] == anchor_b), None)
        if not ea or not eb:
            raise ValueError(f"Specified anchors '{anchor_a}' / '{anchor_b}' not found in T+.")
        pair_dist = 1.0 - _cosine(ea["vector"], eb["vector"])
    else:
        best_pair: tuple[dict[str, Any], dict[str, Any]] = (pos[0], pos[1])
        pair_dist = -1.0
        for i in range(len(pos)):
            for j in range(i + 1, len(pos)):
                d = 1.0 - _cosine(pos[i]["vector"], pos[j]["vector"])
                if d > pair_dist:
                    pair_dist = d
                    best_pair = (pos[i], pos[j])
        ea, eb = best_pair

    dim = len(ea["vector"])
    mid = _normalize([a + b for a, b in zip(ea["vector"], eb["vector"])])

    neg = [e["vector"] for e in entries if e["pole"] == "negative"]
    hist = [e["vector"] for e in entries if e["pole"] == "history"]

    neg_mean = [sum(v[k] for v in neg) / len(neg) for k in range(dim)] if neg else [0.0] * dim
    hist_mean = [sum(v[k] for v in hist) / len(hist) for k in range(dim)] if hist else [0.0] * dim

    v_star = _normalize([
        mid[k] - 0.45 * neg_mean[k] - 0.35 * hist_mean[k]
        for k in range(dim)
    ])

    ma, mb = ea.get("metrics", {}), eb.get("metrics", {})
    shift_notes = [
        f"Bridge opposing crafts: '{ea['label']}' (calm={ma.get('calm_frac', 0):.2f}) x '{eb['label']}' (calm={mb.get('calm_frac', 0):.2f})",
        "Invert dominant polarity relative to recent history centroid and lock chromatic_hue_clusters <= 2",
        "Eliminate bokeh/neon clutter and route display typography + hairlines to Hybrid Z-Sandwich HTML/SVG",
    ]

    return {
        "ok": True,
        "command": "taste-antipode",
        "anchor_a": ea["label"],
        "anchor_b": eb["label"],
        "pairwise_distance": round(pair_dist, 4),
        "target_vector_preview": [round(x, 4) for x in v_star[:8]],
        "recommended_polar_shift": shift_notes,
    }


# ---------------------------------------------------------------------------
# 3. Calibrated Confidence-Gated Jury (local-calibrated-v5 or gemini-decision-1)
# ---------------------------------------------------------------------------


def _q_score(p_yes: float, confidence: float, rationale: str) -> dict[str, Any]:
    return {
        "p_yes": round(max(0.01, min(0.99, p_yes)), 3),
        "confidence": round(max(0.05, min(0.99, confidence)), 3),
        "rationale": rationale,
    }


def _build_jury_questions(preset: str, genome: dict[str, Any] | None) -> dict[str, dict[str, str]]:
    """Construct genome-conditioned yes/no rubrics for gemini-decision-1 (0 output tokens)."""
    genes = (genome or {}).get("genes") or {}
    hero_op = str(genes.get("O") or "")
    trans = (genome or {}).get("transgression") or {}
    t_rule = str(trans.get("rule") or "") if isinstance(trans, dict) else ""

    if hero_op in ("z-sandwich-type-behind", "razor-slit-over-degraded"):
        legib_q = (
            "Given intentional foreground occlusion or a sharp optical slit, is >= 50% of every primary "
            "display letterform unobstructed so the main title and informational copy read effortlessly?"
        )
    elif preset == "dense-instrument" or hero_op in ("exploded-plane-cutaway", "contour-phase-terrain"):
        legib_q = (
            "Are diagram nodes, orthogonal connectors, rule IDs, and schematic annotations separated cleanly "
            "from the ground with zero overlapping text labels and clear figure-ground contrast?"
        )
    else:
        legib_q = "Is the primary subject/figure clearly separated from the background with strong contrast (delta_E >= 12)?"

    if preset == "dense-instrument":
        calm_q = (
            "Does the technical schematic maintain organized visual breathing room (>= 28% calm structure/margin) "
            "with clear hierarchy instead of chaotic noodle soup?"
        )
    elif preset == "atelier-world":
        calm_q = (
            "Does the composition balance tactile material richness with clear negative-space framing or "
            "architectural calm (>= 32% smooth/structured zones) rather than chaotic visual clutter?"
        )
    elif t_rule == "T1-calm-ground":
        calm_q = (
            "Despite dense field texture/isolines across the center, does the outer paper margin and headline pocket "
            "remain calm, legible, and intentionally framed?"
        )
    else:
        calm_q = "Does the composition keep deliberate calm negative space without busy visual clutter across margins?"

    if t_rule in ("T1-hue-clusters", "T1-accent-share") or preset == "chromatic-poster":
        chroma_q = (
            "Does color act with strict intentional discipline (1 electric hue wedge or fixed algorithmic palette "
            "with zero rainbow slop bleed)?"
        )
    elif preset == "atelier-world":
        chroma_q = (
            "Are chromatic colors disciplined to <= 2 earned mineral or pigment families over a unified material "
            "ground, with zero neon glow or rainbow slop?"
        )
    elif preset == "dense-instrument":
        chroma_q = "Are saturated colors limited strictly to <= 3 functional semantic/signal roles over a neutral substrate?"
    else:
        chroma_q = "Are saturated accents restricted to <= 2 intentional hue families rather than rainbow glow?"

    no_slop_q = "Is the image free of generic neon bokeh orbs, rainbow lens flares, chrome bevels, and AI artifact clutter?"
    if preset == "dense-instrument":
        cohesion_q = "Do connectors, boxes, typography weights, and grid alignments look unified as one precision instrument plate?"
    elif preset == "atelier-world":
        cohesion_q = "Do directional lighting, cast shadows, plinth/ground contact, and surface textures belong to one coherent physical or painterly world?"
    else:
        cohesion_q = "Do rim light, shadow density, and subject edges look optically unified in one physical world?"

    return {
        "t0_legibility": {"type": "noul", "instructions": legib_q},
        "clean_calm_ground": {"type": "noul", "instructions": calm_q},
        "chromatic_discipline": {"type": "noul", "instructions": chroma_q},
        "no_slop_clutter": {"type": "noul", "instructions": no_slop_q},
        "optical_cohesion": {"type": "noul", "instructions": cohesion_q},
    }


def calibrate_jury(
    image_path: str | Path,
    *,
    compare_path: str | Path | None = None,
    manifold_path: str | Path | None = None,
    taste_result: dict[str, Any] | None = None,
    preset: str = "editorial",
    genome: dict[str, Any] | None = None,
    backend: str = "local",
    high_conf: float = 0.85,
    low_conf: float = 0.60,
    spec_questions: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Run closed-ended calibrated quality & taste questions and emit a confidence-gated studio route.

    ``spec_questions`` maps a project spec's eye-rule IDs to yes/no questions. A live backend answers
    them alongside its own questions and returns them under ``spec_answers``; the local backend cannot.
    """
    import dstack_cli

    src = Path(image_path)
    if not src.is_file():
        raise FileNotFoundError(f"Image not found: {src}")
    if backend not in ("auto", "local", "gemini"):
        raise ValueError(f"Unsupported backend '{backend}'; choose 'auto', 'local', or 'gemini'.")

    overrides: list[str] = []
    if not 0 <= low_conf <= high_conf <= 1:
        raise ValueError("Jury thresholds must satisfy 0 <= low_conf <= high_conf <= 1.")
    if isinstance(genome, dict):
        if genome.get("preset") in ("minimal", "editorial", "chromatic-poster", "dense-instrument", "atelier-world"):
            preset = str(genome["preset"])
        trans = genome.get("transgression")
        if isinstance(trans, dict) and trans.get("override_flag"):
            overrides.append(str(trans["override_flag"]))

    audit = dstack_cli.pixel_audit(src, overrides=overrides, preset=preset)
    _, craft = _local_perceptual_64d(src)
    taste_res = taste_result
    taste_summary = (
        {k: taste_res[k] for k in ("taste_pull", "tension_ridge", "in_slop_basin", "backend")}
        if taste_res is not None
        else None
    )
    if taste_res is None and manifold_path is not None:
        taste_res = taste_score(manifold_path, src, backend=backend)
        taste_summary = {k: taste_res[k] for k in ("taste_pull", "tension_ridge", "in_slop_basin", "backend")}

    api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or os.environ.get("GEMINI_ACCESS_TOKEN") or ""
    if backend == "gemini" or (backend == "auto" and bool(api_key)):
        raw, mime = _image_bytes_and_mime(src)
        b64 = base64.b64encode(raw).decode("ascii")
        questions = _build_jury_questions(preset, genome)
        spec_keys = {f"spec_{rule_id}": rule_id for rule_id in (spec_questions or {})}
        for key, rule_id in spec_keys.items():
            questions[key] = {"type": "noul", "instructions": spec_questions[rule_id]}
        spec_raw: dict[str, dict[str, float]] = {}
        answers_raw: dict[str, dict[str, float]] | None = None
        usage_out: dict[str, Any] = {}
        try:
            from google import genai

            client = genai.Client(
                api_key=api_key if api_key else None,
                http_options={"api_version": "v1beta"},
            )
            dec_resp = client.decisions.create(
                model="models/gemini-decision-1",
                input=[{"type": "image", "data": b64, "mime_type": mime}],
                questions=questions,
            )
            answers_raw = {
                k: {"noul": float(dec_resp.answers[k].noul), "confidence": float(dec_resp.answers[k].confidence)}
                for k in ("t0_legibility", "clean_calm_ground", "chromatic_discipline", "no_slop_clutter", "optical_cohesion")
            }
            spec_raw = {
                k: {"noul": float(dec_resp.answers[k].noul), "confidence": float(dec_resp.answers[k].confidence)}
                for k in spec_keys
                if k in dec_resp.answers
            }
            if getattr(dec_resp, "usage", None) is not None:
                usage_out = {
                    "total_tokens": getattr(dec_resp.usage, "total_tokens", 0),
                    "total_input_tokens": getattr(dec_resp.usage, "total_input_tokens", 0),
                    "total_output_tokens": getattr(dec_resp.usage, "total_output_tokens", 0),
                }
        except ImportError:
            if not api_key:
                if backend == "gemini":
                    raise ValueError("gemini-decision-1 requires GEMINI_API_KEY or google-genai client credentials.") from None
            else:
                try:
                    body = json.dumps({
                        "model": "models/gemini-decision-1",
                        "input": [{"type": "image", "data": b64, "mime_type": mime}],
                        "questions": questions,
                    }).encode("utf-8")
                    req = urllib.request.Request(
                        "https://generativelanguage.googleapis.com/v1beta/decisions",
                        data=body,
                        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
                        method="POST",
                    )
                    with urllib.request.urlopen(req, timeout=45) as resp:
                        data = json.loads(resp.read().decode("utf-8"))
                    ans_map = data.get("answers", {})
                    answers_raw = {
                        k: {"noul": float(ans_map[k]["noul"]), "confidence": float(ans_map[k]["confidence"])}
                        for k in ("t0_legibility", "clean_calm_ground", "chromatic_discipline", "no_slop_clutter", "optical_cohesion")
                    }
                    spec_raw = {
                        k: {"noul": float(ans_map[k]["noul"]), "confidence": float(ans_map[k]["confidence"])}
                        for k in spec_keys
                        if k in ans_map
                    }
                    usage_out = data.get("usage", {}) or {}
                except Exception as exc:
                    if backend == "gemini":
                        raise ValueError(f"gemini-decision-1 backend failed: {exc}") from exc
        except Exception as exc:
            if backend == "gemini":
                raise ValueError(f"gemini-decision-1 backend failed: {exc}") from exc

        if answers_raw is not None:
            answers_out = {
                k: {
                    "p_yes": round(max(0.01, min(0.99, answers_raw[k]["noul"])), 3),
                    "confidence": round(max(0.05, min(0.99, answers_raw[k]["confidence"])), 3),
                    "rationale": "gemini-decision-1 (0 output tokens)",
                }
                for k in ("t0_legibility", "clean_calm_ground", "chromatic_discipline", "no_slop_clutter", "optical_cohesion")
            }
            mean_conf = sum(v["confidence"] for v in answers_out.values()) / len(answers_out)
            in_slop = bool(
                answers_out["no_slop_clutter"]["p_yes"] < 0.45
                or (taste_res is not None and taste_res["in_slop_basin"])
            )
            if not audit["tier0_pass"]:
                route = "AUTO_FIX_HTML"
                reason = "The render failed a deterministic Tier 0 check."
            elif min(v["confidence"] for v in answers_out.values()) < low_conf or compare_path is not None:
                route = "HUMAN_TASTE_PINUP"
                reason = "A low-confidence observation or requested comparison requires human review."
            elif in_slop:
                route = "ANTIPODE_JUMP"
                reason = "gemini-decision-1 flagged neon/clutter slop or T- slop basin membership; trigger taste antipode jump."
            elif answers_out["t0_legibility"]["p_yes"] < 0.45:
                route = "AUTO_FIX_HTML"
                reason = "gemini-decision-1 detected weak figure-ground contrast; auto-heal in HTML/SVG tokens."
            elif answers_out["optical_cohesion"]["p_yes"] < 0.50:
                route = "ROUND_TRIP_RELIGHT"
                reason = "gemini-decision-1 detected rim/edge lighting disparity; run round-trip relight pass."
            elif (mean_conf < high_conf or not audit["tier1_pass"]
                  or min(v["p_yes"] for v in answers_out.values()) < 0.5):
                route = "HUMAN_TASTE_PINUP"
                reason = f"Mean confidence ({mean_conf:.2f}) requires human aesthetic adjudication; present blind pin-up."
            else:
                route = "PIXELS_PASSED"
                reason = "gemini-decision-1 cleared all 5 perceptual & craft checks. Nobody has judged what the image says."
            return {
                "ok": route == "PIXELS_PASSED",
                "command": "jury",
                "backend": "gemini-decision-1",
                "preset": preset,
                "genome_id": genome.get("id") if isinstance(genome, dict) else None,
                "answers": answers_out,
                "mean_confidence": round(mean_conf, 3),
                "high_conf_threshold": high_conf,
                "low_conf_threshold": low_conf,
                "compare_margin": None,
                "route": route,
                "reason": reason,
                "usage": usage_out,
                "spec_answers": {
                    spec_keys[k]: {
                        "p_yes": round(max(0.01, min(0.99, v["noul"])), 3),
                        "confidence": round(max(0.05, min(0.99, v["confidence"])), 3),
                    }
                    for k, v in spec_raw.items()
                },
                "tier0_pass": audit["tier0_pass"],
                "tier1_pass": audit["tier1_pass"],
                "taste": taste_summary,
            }

    # Local calibrated decision scorer grounded in CIE76 Lab pixel-audit + perceptual craft stats
    fg_de = float(audit["figure_ground_delta_e"])
    calm = float(audit["calm_ground_ratio"])
    hues = int(audit["chromatic_hue_clusters"])
    accent = float(audit["accent_share"])
    border_halo_risk = 1.0 - float(craft["corner_calm"])

    limits = dstack_cli.AUDIT_PRESETS[preset]
    p_leg = 0.96 if fg_de >= 25.0 else (0.82 if fg_de >= 12.0 else 0.14)
    c_leg = 0.94 if abs(fg_de - 12.0) >= 6.0 else 0.62

    calm_floor = float(limits["min_calm"])
    max_hues = limits["max_hue_clusters"]
    max_hues = 99 if max_hues is None else int(max_hues)
    p_calm = 0.92 if calm >= calm_floor else (0.68 if calm >= max(0.18, calm_floor - 0.18) else 0.20)
    c_calm = 0.90 if abs(calm - (calm_floor - 0.10)) >= 0.12 else 0.56

    p_chroma = 0.93 if (hues <= max_hues and craft["neon_frac"] < 0.22) else (0.16 if hues > max(3, max_hues) or craft["neon_frac"] >= 0.30 else 0.58)
    c_chroma = 0.91 if (hues <= 2 or hues >= 4) else 0.58

    color_penalty = craft["magenta_cyan_slop"] * 2.4 + max(0.0, craft["neon_frac"] - 0.15) * 1.4
    if taste_res is not None and taste_res["palette_reference"] is not None:
        color_penalty = 0.0
    slop_signal = color_penalty + max(0.0, craft["clutter_frac"] - 0.18) * 1.2
    p_noslop = max(0.06, min(0.95, 0.94 - slop_signal))
    c_noslop = 0.93 if (p_noslop > 0.78 or p_noslop < 0.28) else 0.55

    p_cohesion = max(0.18, min(0.94, 0.90 - border_halo_risk * 0.45 - (0.20 if accent > 0.48 else 0.0)))
    c_cohesion = 0.86 if (border_halo_risk < 0.25 or border_halo_risk > 0.65) else 0.52

    answers_out = {
        "t0_legibility": _q_score(p_leg, c_leg, f"fg_delta_e={fg_de:.1f}"),
        "clean_calm_ground": _q_score(p_calm, c_calm, f"calm_ground={calm:.2f}, corner_calm={craft['corner_calm']:.2f}"),
        "chromatic_discipline": _q_score(p_chroma, c_chroma, f"hue_clusters={hues}, neon_frac={craft['neon_frac']:.2f}"),
        "no_slop_clutter": _q_score(p_noslop, c_noslop, f"mc_slop={craft['magenta_cyan_slop']:.2f}, clutter={craft['clutter_frac']:.2f}"),
        "optical_cohesion": _q_score(p_cohesion, c_cohesion, f"corner_quiet={craft['corner_calm']:.2f}, accent={accent:.2f}"),
    }

    mean_conf = sum(v["confidence"] for v in answers_out.values()) / len(answers_out)

    # Compare image if provided (e.g., blinded taste A vs B fork)
    compare_margin: float | None = None
    if compare_path is not None:
        comp_audit = dstack_cli.pixel_audit(compare_path, preset=preset)
        score_a = (p_leg + p_calm + p_chroma + p_noslop + p_cohesion) / 5.0
        comp_hues = int(comp_audit["chromatic_hue_clusters"])
        score_b = (
            (0.96 if float(comp_audit["figure_ground_delta_e"]) >= 25.0 else 0.65)
            + (0.92 if float(comp_audit["calm_ground_ratio"]) >= calm_floor else 0.55)
            + (0.92 if comp_hues <= max_hues else 0.35)
        ) / 3.0
        compare_margin = round(abs(score_a - score_b), 3)

    # Confidence-Gated Studio Route Decision
    in_slop = (taste_res is not None and taste_res["in_slop_basin"]) or (
        answers_out["no_slop_clutter"]["p_yes"] < 0.38 and answers_out["no_slop_clutter"]["confidence"] >= low_conf
    )
    if in_slop:
        route = "ANTIPODE_JUMP"
        reason = "Plate enters T- slop basin / rainbow-bokeh clutter; trigger taste antipode jump."
    elif not audit["tier0_pass"] or (answers_out["t0_legibility"]["p_yes"] < 0.50):
        route = "AUTO_FIX_HTML"
        reason = "Tier 0 contrast or figure-ground separation failure; auto-heal in HTML/SVG tokens."
    elif answers_out["optical_cohesion"]["p_yes"] < 0.52 and answers_out["optical_cohesion"]["confidence"] >= low_conf:
        route = "ROUND_TRIP_RELIGHT"
        reason = "Edge/margin lighting disparity detected; run round-trip Nano Banana rim-light pass."
    elif compare_margin is not None and compare_margin < 0.14:
        route = "HUMAN_TASTE_PINUP"
        reason = f"Orthogonal candidates within taste ambiguity band (margin={compare_margin}); pin up for human eye."
    elif mean_conf < low_conf:
        route = "HUMAN_TASTE_PINUP"
        reason = f"Mean confidence ({mean_conf:.2f}) below threshold ({low_conf}); defer taste decision to human pin-up."
    elif mean_conf >= high_conf or (audit["tier0_pass"] and audit["tier1_pass"]):
        route = "PIXELS_PASSED"
        reason = "Contrast, color and edges pass. Nobody has judged what the image says: open it and look."
    else:
        route = "HUMAN_TASTE_PINUP"
        reason = "Mid-confidence ambiguous judgment; present blind pin-up."

    return {
        "ok": route == "PIXELS_PASSED",
        "command": "jury",
        "backend": "local-calibrated-v6",
        "preset": preset,
        "genome_id": genome.get("id") if isinstance(genome, dict) else None,
        "answers": answers_out,
        "mean_confidence": round(mean_conf, 3),
        "high_conf_threshold": high_conf,
        "low_conf_threshold": low_conf,
        "compare_margin": compare_margin,
        "route": route,
        "reason": reason,
        "tier0_pass": audit["tier0_pass"],
        "tier1_pass": audit["tier1_pass"],
        "taste": taste_summary,
    }


# ---------------------------------------------------------------------------
# 4. Nano Banana 3 Optical Darkroom (decompose / svg-layer / rebake)
# ---------------------------------------------------------------------------

_NB3_INTERACTIONS_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
_NB3_API_REVISION = "2026-05-20"
_NB3_DEFAULT_MODEL = "gemini-nano-banana-3"
_NB3_SUPPORTED_RATIOS: dict[str, float] = {
    "1:1": 1.0,
    "3:4": 0.75,
    "4:3": 4.0 / 3.0,
    "2:3": 2.0 / 3.0,
    "3:2": 1.5,
    "9:16": 9.0 / 16.0,
    "16:9": 16.0 / 9.0,
}


def _resolve_gemini_api_key() -> str:
    return (
        os.environ.get("GEMINI_API_KEY")
        or os.environ.get("GOOGLE_API_KEY")
        or os.environ.get("GEMINI_ACCESS_TOKEN")
        or ""
    )


def _infer_aspect_ratio(w: int, h: int) -> str:
    r = float(w) / max(1.0, float(h))
    return min(_NB3_SUPPORTED_RATIOS.items(), key=lambda kv: abs(kv[1] - r))[0]


def _nb3_interactions_post(
    payload: dict[str, Any],
    *,
    api_key: str,
    timeout: int = 200,
) -> tuple[dict[str, Any], float]:
    """POST to v1beta/interactions with Api-Revision: 2026-05-20 (never logs api_key)."""
    req = urllib.request.Request(
        _NB3_INTERACTIONS_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
            "Api-Revision": _NB3_API_REVISION,
        },
        method="POST",
    )
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:450]
        raise ValueError(f"Nano Banana 3 HTTP {exc.code}: {body}") from exc
    return data, round(time.perf_counter() - t0, 2)


def _extract_interaction_media(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Extract media blocks (image/svg) from v1beta/interactions model_output steps or outputs."""
    blocks: list[dict[str, Any]] = []
    for s_idx, step in enumerate(data.get("steps", []) or []):
        if step.get("type") != "model_output":
            continue
        for b_idx, blk in enumerate(step.get("content", []) or []):
            if blk.get("data"):
                blocks.append({
                    "step_idx": s_idx,
                    "block_idx": b_idx,
                    "type": str(blk.get("type") or ""),
                    "mime_type": str(blk.get("mime_type") or ""),
                    "raw": base64.b64decode(blk["data"]),
                })
    if not blocks:
        for o_idx, blk in enumerate(data.get("outputs", []) or []):
            if isinstance(blk, dict) and blk.get("data"):
                blocks.append({
                    "step_idx": 0,
                    "block_idx": o_idx,
                    "type": str(blk.get("type") or ""),
                    "mime_type": str(blk.get("mime_type") or ""),
                    "raw": base64.b64decode(blk["data"]),
                })
    return blocks


def _layer_alpha_stats(img_path: Path, alpha_thresh: int = 12) -> dict[str, Any]:
    """Inspect a decomposed layer PNG for mode, transparency %, and non-transparent bbox."""
    with Image.open(img_path) as im:
        w, h = im.size
        mode = im.mode
        has_alpha = "A" in mode
        if has_alpha:
            alpha = im.getchannel("A")
            ab = alpha.tobytes()
            trans_pct = round(100.0 * sum(1 for v in ab if v <= alpha_thresh) / max(1, len(ab)), 2)
            mask = alpha.point(lambda v: 255 if v > alpha_thresh else 0)
            bbox = list(mask.getbbox() or (0, 0, w, h))
        else:
            trans_pct = 0.0
            bbox = [0, 0, w, h]
    bbox_norm = [
        round(bbox[0] / max(1, w), 4),
        round(bbox[1] / max(1, h), 4),
        round(bbox[2] / max(1, w), 4),
        round(bbox[3] / max(1, h), 4),
    ]
    return {
        "mode": mode,
        "size": [w, h],
        "has_alpha": has_alpha,
        "transparent_pct": trans_pct,
        "alpha_bbox": bbox,
        "alpha_bbox_norm": bbox_norm,
        "bytes": img_path.stat().st_size,
    }


def _decompose_local_offline(src: Path, out_root: Path, stem: str) -> list[dict[str, Any]]:
    """Deterministic offline 2-layer decomposition (L0 RGB substrate + L1 RGBA foreground cutout)."""
    with Image.open(src) as im:
        rgb = im.convert("RGB")
        w, h = rgb.size

    px = rgb.load()
    # Estimate dominant border color from perimeter pixels
    border_r: list[int] = []
    border_g: list[int] = []
    border_b: list[int] = []
    for x in range(w):
        for y in (0, h - 1):
            r, g, b = px[x, y]
            border_r.append(r)
            border_g.append(g)
            border_b.append(b)
    for y in range(h):
        for x in (0, w - 1):
            r, g, b = px[x, y]
            border_r.append(r)
            border_g.append(g)
            border_b.append(b)

    border_r.sort()
    border_g.sort()
    border_b.sort()
    mid = len(border_r) // 2
    bg_col = (border_r[mid], border_g[mid], border_b[mid])

    l0 = Image.new("RGB", (w, h), bg_col)
    l1 = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    l1_px = l1.load()

    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y]
            dist = abs(r - bg_col[0]) + abs(g - bg_col[1]) + abs(b - bg_col[2])
            if dist > 42:
                a = min(255, int((dist - 42) * 3.5))
                l1_px[x, y] = (r, g, b, a)

    l0_path = out_root / f"{stem}_L00_bg.png"
    l1_path = out_root / f"{stem}_L01_fg.png"
    l0.save(l0_path, format="PNG", optimize=True)
    l1.save(l1_path, format="PNG", optimize=True)

    layers: list[dict[str, Any]] = []
    for idx, (role, p) in enumerate((("background_deoccluded", l0_path), ("foreground_cutout", l1_path))):
        stats = _layer_alpha_stats(p)
        layers.append({"index": idx, "role": role, "path": str(p), **stats})
    return layers


def decompose_layers(
    image_path: str | Path,
    out_dir: str | Path,
    *,
    model: str = _NB3_DEFAULT_MODEL,
    prefix: str | None = None,
    prompt: str = "Decompose the layers in this image.",
    backend: str = "local",
) -> dict[str, Any]:
    """Decompose a flat raster plate into ordered RGBA layers + alpha bbox manifest.

    Live mode calls gemini-nano-banana-3 via v1beta/interactions ("Decompose the layers in this image.");
    local mode executes deterministic offline 2-plane separation for zero-network tests.
    """
    src = Path(image_path)
    if not src.is_file():
        raise FileNotFoundError(f"Input image not found: {src}")
    if backend not in ("auto", "local", "gemini"):
        raise ValueError(f"Unsupported backend '{backend}'; choose 'auto', 'local', or 'gemini'.")

    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    stem = prefix or src.stem
    api_key = _resolve_gemini_api_key()

    used_backend = "local-offline-decompose"
    latency_s = 0.0
    usage: dict[str, Any] = {}
    layers: list[dict[str, Any]] = []

    if backend == "gemini" or (backend == "auto" and bool(api_key)):
        if not api_key:
            raise ValueError("gemini backend requires GEMINI_API_KEY, GOOGLE_API_KEY, or GEMINI_ACCESS_TOKEN.")
        raw, mime = _image_bytes_and_mime(src)
        b64 = base64.b64encode(raw).decode("ascii")
        payload: dict[str, Any] = {
            "model": model,
            "input": [
                {"type": "text", "text": prompt},
                {"type": "image", "mime_type": mime, "data": b64},
            ],
            "response_format": {"type": "image", "mime_type": "image/png"},
            "store": False,
        }
        data, latency_s = _nb3_interactions_post(payload, api_key=api_key, timeout=200)
        usage = data.get("usage") or {}
        media = _extract_interaction_media(data)
        if not media:
            raise ValueError(f"Nano Banana 3 decompose returned 0 layer images (status={data.get('status')}).")
        used_backend = model
        for idx, item in enumerate(media):
            role = "background_deoccluded" if idx == 0 else f"foreground_plane_{idx}"
            fp = out_root / f"{stem}_L{idx:02d}.png"
            fp.write_bytes(item["raw"])
            stats = _layer_alpha_stats(fp)
            layers.append({
                "index": idx,
                "role": role,
                "path": str(fp),
                "step_idx": item["step_idx"],
                **stats,
            })
    else:
        layers = _decompose_local_offline(src, out_root, stem)

    # Guardrail: note foreground layers with tight center bboxes so callers verify 1:1 registration
    fg_layers = [ly for ly in layers if ly["index"] > 0]
    registration_note = (
        "Check alpha_bbox_norm of foreground layers before 1:1 pixel re-composition; "
        "NB3 decomposition can subtly re-center isolated props (use dstack matte for strict 1:1 studio cutouts)."
    )

    manifest = {
        "ok": True,
        "command": "decompose",
        "version": "5.0.0",
        "backend": used_backend,
        "source": str(src),
        "layer_count": len(layers),
        "fg_layer_count": len(fg_layers),
        "latency_s": latency_s,
        "usage": usage,
        "registration_note": registration_note,
        "layers": layers,
    }
    manifest_path = out_root / "layers_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    manifest["manifest_path"] = str(manifest_path)
    return manifest


def sanitize_and_inspect_svg(svg_text: str, *, strip_cdn: bool = True) -> tuple[str, dict[str, Any]]:
    """Strip external CDN @import URLs (optional) and audit editable SVG DOM structure."""
    stripped_urls: list[str] = []
    cleaned = svg_text
    if strip_cdn:
        def _strip_import(match: re.Match[str]) -> str:
            stripped_urls.append(match.group(0).strip())
            return "/* dstack stripped external CDN @import for offline zero-CDN compliance */"

        cleaned = re.sub(
            r"@import\s+url\((['\"]?)https?://[^)]+\1\)\s*;?",
            _strip_import,
            cleaned,
            flags=re.IGNORECASE,
        )

    text_count = len(re.findall(r"<text\b", cleaned, flags=re.IGNORECASE))
    layer_ids = re.findall(r'<g\b[^>]*\bid=["\']([^"\']+)["\']', cleaned, flags=re.IGNORECASE)
    mask_ids = re.findall(r'<mask\b[^>]*\bid=["\']([^"\']+)["\']', cleaned, flags=re.IGNORECASE)
    has_displacement_map = bool(re.search(r"<feDisplacementMap\b", cleaned, flags=re.IGNORECASE))
    has_blend_mode = bool(re.search(r"mix-blend-mode\s*:", cleaned, flags=re.IGNORECASE))

    # Check for any remaining non-XML-namespace external http(s) URLs
    all_urls = re.findall(r"https?://[^\s\"'<>)]+", cleaned, flags=re.IGNORECASE)
    non_ns_urls = [
        u for u in all_urls
        if not u.startswith((
            "http://www.w3.org/2000/svg",
            "http://www.w3.org/1999/xlink",
            "http://www.w3.org/XML/1998/namespace",
            "https://www.w3.org/2000/svg",
        ))
    ]

    report = {
        "svg_bytes": len(cleaned.encode("utf-8")),
        "text_count": text_count,
        "layer_ids": layer_ids,
        "mask_ids": mask_ids,
        "has_displacement_map": has_displacement_map,
        "has_blend_mode": has_blend_mode,
        "stripped_cdn_count": len(stripped_urls),
        "stripped_cdn_rules": stripped_urls,
        "external_urls_remaining": non_ns_urls,
        "zero_cdn_clean": len(non_ns_urls) == 0,
    }
    return cleaned, report


def generate_svg_layering(
    prompt: str,
    out_dir: str | Path,
    *,
    aspect_ratio: str = "3:4",
    image_size: str = "1K",
    model: str = _NB3_DEFAULT_MODEL,
    prefix: str = "svg_plate",
    strip_cdn: bool = True,
    image_path: str | Path | None = None,
    extrude_ready: bool = False,
) -> dict[str, Any]:
    """Generate an editable layered SVG + flattened preview PNG via Nano Banana 3 task='svg_layering'.

    IMPORTANT API contract: 'task': 'svg_layering' MUST live inside generation_config.image_config,
    NOT response_format (response_format.task returns HTTP 400).
    """
    if not prompt or not prompt.strip():
        raise ValueError("prompt must be non-empty.")
    api_key = _resolve_gemini_api_key()
    if not api_key:
        raise ValueError("svg-layer requires GEMINI_API_KEY, GOOGLE_API_KEY, or GEMINI_ACCESS_TOKEN.")

    final_prompt = prompt.strip()
    if extrude_ready:
        final_prompt += (
            " Format cleanly for 3D Three.js SVGLoader extrusion: use distinct named <g id=\"layer_...\"> groups "
            "(backplate, frame, emblem, accents), closed vector <path>/<rect>/<circle>/<polygon> silhouettes with "
            "explicit solid hex fill attributes, crisp geometric bevel-friendly contours, zero embedded raster <image> tags, "
            "and zero CSS blur filters."
        )

    inputs: list[dict[str, Any]] = [{"type": "text", "text": final_prompt}]
    if image_path is not None:
        ref = Path(image_path)
        if not ref.is_file():
            raise FileNotFoundError(f"Reference image not found: {ref}")
        raw, mime = _image_bytes_and_mime(ref)
        inputs.append({"type": "image", "mime_type": mime, "data": base64.b64encode(raw).decode("ascii")})

    payload: dict[str, Any] = {
        "model": model,
        "input": inputs,
        "generation_config": {
            "image_config": {
                "aspect_ratio": aspect_ratio,
                "image_size": image_size,
                "task": "svg_layering",
            }
        },
        "store": False,
    }
    data, latency_s = _nb3_interactions_post(payload, api_key=api_key, timeout=200)
    media = _extract_interaction_media(data)
    if not media:
        raise ValueError(f"Nano Banana 3 svg_layering returned 0 media blocks (status={data.get('status')}).")

    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    svg_path: Path | None = None
    preview_path: Path | None = None
    dom_report: dict[str, Any] = {}

    for item in media:
        mime = item["mime_type"].lower()
        if "svg" in mime:
            raw_svg = item["raw"].decode("utf-8", errors="replace")
            cleaned_svg, dom_report = sanitize_and_inspect_svg(raw_svg, strip_cdn=strip_cdn)
            dom_report["extrude_ready"] = bool(extrude_ready)
            dom_report["layer_ids"] = re.findall(r'<g[^>]*\bid=["\']([^"\']+)["\']', cleaned_svg)[:32]
            svg_path = out_root / f"{prefix}.svg"
            svg_path.write_text(cleaned_svg, encoding="utf-8")
        elif "png" in mime or "jpeg" in mime or "jpg" in mime:
            ext = ".png" if "png" in mime else ".jpg"
            preview_path = out_root / f"{prefix}_preview{ext}"
            preview_path.write_bytes(item["raw"])

    result = {
        "ok": svg_path is not None,
        "command": "svg-layer",
        "backend": model,
        "aspect_ratio": aspect_ratio,
        "image_size": image_size,
        "latency_s": latency_s,
        "svg_path": str(svg_path) if svg_path else None,
        "preview_path": str(preview_path) if preview_path else None,
        "dom_report": dom_report,
        "usage": data.get("usage") or {},
    }
    manifest_path = out_root / f"{prefix}_svg_manifest.json"
    manifest_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    result["manifest_path"] = str(manifest_path)
    return result


_DEFAULT_REBAKE_PREAMBLE = (
    "OPTICAL PHYSICS & LIGHTING MARRIAGE PASS ONLY (strict geometry lock). "
    "Keep EVERY object's exact pixel position, size, silhouette, camera angle, background geometry, and typography 100% locked in place — "
    "DO NOT move, resize, distort, or add any objects or text. "
    "Fix ONLY physical light transport so all composited planes belong to one seamless physical photograph: "
    "grounded directional contact shadows & ambient occlusion, physically consistent reflections & refractions, "
    "cross-object bounce/light-wrap between adjacent surfaces, and unified micro-grain/highlight rolloff."
)


def _read_revision_regions(path: str | Path | None, size: tuple[int, int]) -> dict:
    if path is None:
        return {}
    regions = json.loads(Path(path).read_text(encoding="utf-8"))
    kinds = {"protected", "editable", "shadow"}
    if not isinstance(regions, dict) or regions.keys() - kinds or not regions:
        raise ValueError("Revision regions require protected, editable, or shadow lists.")
    for kind, items in regions.items():
        if not isinstance(items, list):
            raise ValueError(f"Revision regions for {kind} must be a list.")
        for item in items:
            if not isinstance(item, dict) or not isinstance(item.get("name"), str) or not item["name"].strip():
                raise ValueError(f"Every {kind} region needs a name.")
            box = item.get("box")
            if (not isinstance(box, list) or len(box) != 4 or any(type(v) is not int for v in box)
                    or not (0 <= box[0] < box[2] <= size[0] and 0 <= box[1] < box[3] <= size[1])):
                raise ValueError(f"Region {item['name']} needs a source-pixel box [left,top,right,bottom] within {size}.")
    return regions


def _check_revision_regions(before: Path, after: Path, regions: dict) -> list[dict]:
    """Check alpha and protected details at native resolution, before any downsampling."""
    with Image.open(before) as source, Image.open(after) as candidate:
        has_alpha = any("A" in im.getbands() or "transparency" in im.info for im in (source, candidate))
        if not has_alpha and not regions:
            return []
        channels = ImageChops.difference(source.convert("RGBA"), candidate.convert("RGBA")).split()
    reports = []
    if has_alpha:
        hist = channels[3].histogram()
        changed_pct = 100 * sum(hist[9:]) / sum(hist)
        reports.append({"kind": "alpha", "name": "opacity", "ok": changed_pct <= 15,
                        "changed_pixel_pct": round(changed_pct, 2), "max_changed_pct": 15, "tolerance": 8})
    if not regions:
        return reports
    delta = channels[0]
    for channel in channels[1:]:
        delta = ImageChops.lighter(delta, channel)
    for item in regions.get("protected", []):
        peak = delta.crop(item["box"]).getextrema()[1]
        reports.append({"kind": "protected", "name": item["name"], "ok": peak <= 2, "max_channel_delta": peak,
                        "tolerance": 2})
    if "editable" in regions or "shadow" in regions:
        outside = delta.copy()
        for item in regions.get("editable", []) + regions.get("shadow", []):
            outside.paste(0, item["box"])
        peak = outside.getextrema()[1]
        reports.append({"kind": "outside", "name": "outside editable and shadow regions", "ok": peak <= 8,
                        "max_channel_delta": peak, "tolerance": 8})
    return reports


def rebake_physics(
    composite_path: str | Path,
    out_path: str | Path,
    *,
    instruction: str | None = None,
    aspect_ratio: str | None = None,
    image_size: str = "1K",
    thinking_level: str = "high",
    model: str = _NB3_DEFAULT_MODEL,
    manifold_path: str | Path | None = None,
    preset: str = "editorial",
    diff_heatmap_out: str | Path | None = None,
    regions_path: str | Path | None = None,
    jury_backend: str = "local",
) -> dict[str, Any]:
    """Final-stage Light-and-Reflection-Only Round-Trip Physics Re-Bake via Nano Banana 3.

    Promote a staged candidate only after deterministic checks pass. Optical-cohesion
    scores are advisory. Region boxes use half-open source-image pixel coordinates.
    """
    import dstack_cli

    src = Path(composite_path)
    if not src.is_file():
        raise FileNotFoundError(f"Composite image not found: {src}")
    if thinking_level not in ("high", "medium", "minimal"):
        raise ValueError(f"Unsupported thinking_level '{thinking_level}'; choose 'high', 'medium', or 'minimal'.")

    api_key = _resolve_gemini_api_key()
    if not api_key:
        raise ValueError("rebake requires GEMINI_API_KEY, GOOGLE_API_KEY, or GEMINI_ACCESS_TOKEN.")

    with Image.open(src) as im:
        w, h = im.size
    regions = _read_revision_regions(regions_path, (w, h))
    ratio = aspect_ratio or _infer_aspect_ratio(w, h)
    raw, mime = _image_bytes_and_mime(src)
    b64 = base64.b64encode(raw).decode("ascii")

    out_p = Path(out_path)
    if diff_heatmap_out is not None:
        heatmap = Path(diff_heatmap_out)
        for artifact in (src, out_p, regions_path, manifold_path):
            if artifact is None:
                continue
            p = Path(artifact)
            if heatmap.resolve() == p.resolve() or (heatmap.exists() and p.exists() and heatmap.samefile(p)):
                raise ValueError("Heatmap must use a separate path from the source, output and review inputs.")
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_mime = "image/png" if out_p.suffix.lower() == ".png" else "image/jpeg"

    full_prompt = _DEFAULT_REBAKE_PREAMBLE
    if instruction and instruction.strip():
        full_prompt = f"{_DEFAULT_REBAKE_PREAMBLE}\nSpecific optical notes: {instruction.strip()}"
    if regions:
        full_prompt += "\nRegions in source pixels [left, top, right, bottom), protected takes priority: " + json.dumps(regions)

    payload: dict[str, Any] = {
        "model": model,
        "input": [
            {"type": "text", "text": full_prompt},
            {"type": "image", "mime_type": mime, "data": b64},
        ],
        "response_format": {
            "type": "image",
            "mime_type": out_mime,
            "aspect_ratio": ratio,
            "image_size": image_size,
        },
        "generation_config": {"thinking_level": thinking_level},
        "store": False,
    }
    data, latency_s = _nb3_interactions_post(payload, api_key=api_key, timeout=220)
    media = [m for m in _extract_interaction_media(data) if "svg" not in m["mime_type"].lower()]
    if not media:
        raise ValueError(f"Nano Banana 3 rebake returned 0 images (status={data.get('status')}).")

    report: dict[str, Any] = {
        "ok": False,
        "promoted": False,
        "command": "rebake",
        "backend": model,
        "thinking_level": thinking_level,
        "aspect_ratio": ratio,
        "latency_s": latency_s,
        "source_path": str(src),
        "out_path": str(out_p),
        "optical_cohesion_before": None, "optical_cohesion_after": None, "optical_cohesion_delta": None,
        "jury_before": None, "jury_after": None, "region_checks": [], "violations": [],
        "usage": data.get("usage") or {},
    }
    with tempfile.TemporaryDirectory(prefix=".dstack-rebake-", dir=out_p.parent) as staging:
        # Compare the exact submitted input even if another run updates src in flight.
        baseline = Path(staging) / ("source.png" if mime == "image/png" else "source.jpg")
        baseline.write_bytes(raw)
        candidate = Path(staging) / ("candidate" + out_p.suffix)
        candidate.write_bytes(media[0]["raw"])
        with Image.open(candidate) as image:
            expected_format = "PNG" if out_mime == "image/png" else "JPEG"
            if image.format != expected_format or getattr(image, "n_frames", 1) != 1:
                raise ValueError(f"Rebake requested a single {expected_format} image, received {image.format}.")
        diff = dstack_cli.pixel_diff(baseline, candidate, max_changed_pct=15.0, expect_change=True, out_heatmap=diff_heatmap_out)
        changes = None if diff["size_mismatch"] else diff["changed_pixel_pct"]
        report.update(changed_pixel_pct=changes, locked_pixel_pct=None if changes is None else round(100 - changes, 2),
                      mean_delta_e=diff.get("mean_delta_e"), diff_heatmap=diff.get("heatmap"),
                      violations=list(diff["violations"]))
        if not diff["size_mismatch"]:
            report["region_checks"] = _check_revision_regions(baseline, candidate, regions)
            report["violations"].extend({"rule": "revision-region", **r} for r in report["region_checks"] if not r["ok"])
        if report["violations"]:
            return report
        for point, path in (("before", baseline), ("after", candidate)):
            jury = calibrate_jury(path, manifold_path=manifold_path, preset=preset, backend=jury_backend)
            report[f"jury_{point}"] = {k: jury[k] for k in ("route", "mean_confidence", "backend", "tier0_pass")}
            report[f"optical_cohesion_{point}"] = jury["answers"]["optical_cohesion"]["p_yes"]
        report["optical_cohesion_delta"] = round(report["optical_cohesion_after"] - report["optical_cohesion_before"], 3)
        if not report["jury_after"]["tier0_pass"]:
            report["violations"].append({"rule": "revision-tier0", "message": "Candidate failed deterministic Tier 0."})
            return report
        if _image_bytes_and_mime(src)[0] != raw:
            report["violations"].append({"rule": "revision-stale-source", "message": "The source changed during review."})
            return report
        os.replace(candidate, out_p)
        report.update(ok=True, promoted=True)
    return report

