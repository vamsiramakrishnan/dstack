"""Mode A Seamless PBR Craft Swatch Atlas (Pure Python + Pillow, zero numpy)."""

from __future__ import annotations

import json
import math
import os
from typing import Any

from PIL import Image, ImageChops, ImageFilter

from . import StudioError, overlays

_SOBEL_LUT_CACHE: dict[int, list[bytes]] = {}


def _raised_cosine_1d_mask(length: int, half_band: int, horizontal: bool) -> Image.Image:
    """Create a 1D raised-cosine alpha mask peaking (255) at length//2 and 0 outside half_band."""
    center = length // 2
    vals = bytearray(length)
    hb = max(2, half_band)
    for i in range(length):
        d = abs(i - center)
        if d < hb:
            w = 0.5 * (1.0 + math.cos(math.pi * d / hb))
            vals[i] = max(0, min(255, int(round(w * 255.0))))
        else:
            vals[i] = 0
    if horizontal:
        row = Image.frombytes("L", (length, 1), bytes(vals))
        return row.resize((length, length), Image.Resampling.NEAREST)
    col = Image.frombytes("L", (1, length), bytes(vals))
    return col.resize((length, length), Image.Resampling.NEAREST)


def make_seamless_tile(
    img: Image.Image, size: int = 512, blend_frac: float = 0.14
) -> Image.Image:
    """Center-crop, resize to size x size, and remove X/Y edge seams via separable cosine blending."""
    if size < 16:
        raise StudioError("invalid_input", f"Tile size must be >= 16, got {size}.")
    if not (0.02 <= blend_frac <= 0.45):
        raise StudioError(
            "invalid_input", f"blend_frac must be in [0.02, 0.45], got {blend_frac}."
        )

    rgb = img.convert("RGB")
    w, h = rgb.size
    side = min(w, h)
    left = (w - side) // 2
    top = (h - side) // 2
    cropped = rgb.crop((left, top, left + side, top + side))
    tile = cropped.resize((size, size), Image.Resampling.LANCZOS)

    half = size // 2
    half_band = max(4, min(half - 2, int(round(size * blend_frac))))

    # Pass 1: eliminate horizontal seam via X-only wrap offset + 1D X mask
    offset_x = ImageChops.offset(tile, half, 0)
    mask_x = _raised_cosine_1d_mask(size, half_band, horizontal=True)
    tile_x = Image.composite(tile, offset_x, mask_x)

    # Pass 2: eliminate vertical seam via Y-only wrap offset + 1D Y mask
    offset_y = ImageChops.offset(tile_x, 0, half)
    mask_y = _raised_cosine_1d_mask(size, half_band, horizontal=False)
    return Image.composite(tile_x, offset_y, mask_y)


def _wrap_pad_1px(gray: Image.Image) -> Image.Image:
    """Pad a grayscale image by 1px toroidally on all 4 sides so Sobel filters tile seamlessly."""
    w, h = gray.size
    padded = Image.new("L", (w + 2, h + 2))
    padded.paste(gray, (1, 1))
    # Edges
    padded.paste(gray.crop((0, h - 1, w, h)), (1, 0))
    padded.paste(gray.crop((0, 0, w, 1)), (1, h + 1))
    padded.paste(gray.crop((w - 1, 0, w, h)), (0, 1))
    padded.paste(gray.crop((0, 0, 1, h)), (w + 1, 1))
    # Corners
    padded.putpixel((0, 0), gray.getpixel((w - 1, h - 1)))
    padded.putpixel((w + 1, 0), gray.getpixel((0, h - 1)))
    padded.putpixel((0, h + 1), gray.getpixel((w - 1, 0)))
    padded.putpixel((w + 1, h + 1), gray.getpixel((0, 0)))
    return padded


def _get_sobel_lut(strength_q: int) -> list[bytes]:
    cached = _SOBEL_LUT_CACHE.get(strength_q)
    if cached is not None:
        return cached
    strength = strength_q / 100.0
    lut: list[bytes] = [b""] * 65536
    for gx_b in range(256):
        nx = -((gx_b - 128) / 127.0) * strength
        nx2 = nx * nx
        base_idx = gx_b << 8
        for gy_b in range(256):
            ny = ((gy_b - 128) / 127.0) * strength
            inv_len = 1.0 / math.sqrt(nx2 + ny * ny + 1.0)
            r = max(0, min(255, int(round((nx * inv_len * 0.5 + 0.5) * 255.0))))
            g = max(0, min(255, int(round((ny * inv_len * 0.5 + 0.5) * 255.0))))
            b = max(0, min(255, int(round((1.0 * inv_len * 0.5 + 0.5) * 255.0))))
            lut[base_idx | gy_b] = bytes((r, g, b))
    _SOBEL_LUT_CACHE[strength_q] = lut
    return lut


def derive_sobel_normal(img: Image.Image, strength: float = 2.6) -> Image.Image:
    """Derive a tileable tangent-space RGB normal map via C-backed Pillow 3x3 Sobel kernels."""
    if strength < 0.0:
        raise StudioError("invalid_input", f"normal strength must be >= 0, got {strength}.")
    gray = img.convert("L")
    w, h = gray.size
    padded = _wrap_pad_1px(gray)

    kx = ImageFilter.Kernel((3, 3), (-1, 0, 1, -2, 0, 2, -1, 0, 1), scale=8, offset=128)
    ky = ImageFilter.Kernel((3, 3), (-1, -2, -1, 0, 0, 0, 1, 2, 1), scale=8, offset=128)

    gx_img = padded.filter(kx).crop((1, 1, w + 1, h + 1))
    gy_img = padded.filter(ky).crop((1, 1, w + 1, h + 1))

    lut = _get_sobel_lut(int(round(strength * 100)))
    gx_bytes = gx_img.tobytes()
    gy_bytes = gy_img.tobytes()
    out_bytes = b"".join(lut[(x << 8) | y] for x, y in zip(gx_bytes, gy_bytes))
    return Image.frombytes("RGB", (w, h), out_bytes)


def derive_roughness_map(
    img: Image.Image, lo: float = 0.84, hi: float = 0.98
) -> Image.Image:
    """Map inverted normalized luminance into matte craft roughness range [lo, hi] (L channel)."""
    if not (0.0 <= lo <= hi <= 1.0):
        raise StudioError(
            "invalid_input",
            f"roughness_range must satisfy 0.0 <= lo <= hi <= 1.0, got ({lo}, {hi}).",
        )
    gray = img.convert("L")
    hist = gray.histogram()
    total = sum(hist) or 1

    # Find p2 and p98 percentiles so outliers don't flatten roughness contrast
    lo_target = total * 0.02
    hi_target = total * 0.98
    acc = 0
    p_lo, p_hi = 0, 255
    found_lo = False
    for val, cnt in enumerate(hist):
        acc += cnt
        if not found_lo and acc >= lo_target:
            p_lo = val
            found_lo = True
        if acc >= hi_target:
            p_hi = val
            break
    span = max(1, p_hi - p_lo)

    out_lo = int(round(lo * 255.0))
    out_hi = int(round(hi * 255.0))
    out_span = out_hi - out_lo

    table: list[int] = []
    for v in range(256):
        norm = max(0.0, min(1.0, (v - p_lo) / span))
        inv = 1.0 - norm
        table.append(max(0, min(255, int(round(out_lo + inv * out_span)))))
    return gray.point(table)


def _save_map(img: Image.Image, path: str, fmt: str) -> None:
    fmt_u = fmt.upper()
    if fmt_u == "WEBP":
        img.save(path, format="WEBP", quality=92, method=4)
    elif fmt_u in ("JPG", "JPEG"):
        img.save(path, format="JPEG", quality=92)
    else:
        img.save(path, format="PNG")


def build_pbr_set(
    swatch_path: str,
    out_dir: str,
    *,
    name: str | None = None,
    size: int = 512,
    normal_strength: float = 2.6,
    roughness_range: tuple[float, float] = (0.84, 0.98),
    fmt: str = "webp",
    dry_run: bool = False,
) -> dict[str, Any]:
    """Build seamless albedo, Sobel tangent-space normal, and matte roughness maps from a swatch."""
    src_abs = os.path.abspath(swatch_path)
    if not os.path.isfile(src_abs):
        raise StudioError(
            "not_found",
            f"Swatch image not found: {src_abs}",
            hint="Provide an existing macro craft swatch image.",
        )

    ext = fmt.lower().lstrip(".")
    if ext not in ("webp", "png", "jpg", "jpeg"):
        raise StudioError(
            "invalid_input",
            f"Unsupported texture format: {fmt}",
            hint="Use 'webp', 'png', or 'jpg'.",
        )

    try:
        src_img = Image.open(src_abs).convert("RGB")
    except Exception as exc:
        raise StudioError(
            "invalid_input", f"Unable to open swatch '{src_abs}': {exc}"
        ) from exc

    mat_name = name or os.path.splitext(os.path.basename(src_abs))[0]
    albedo = make_seamless_tile(src_img, size=size)
    normal = derive_sobel_normal(albedo, strength=normal_strength)
    roughness = derive_roughness_map(
        albedo, lo=float(roughness_range[0]), hi=float(roughness_range[1])
    )
    palette = overlays.extract_palette(albedo, k=5)

    out_abs = os.path.abspath(out_dir)
    albedo_path = os.path.join(out_abs, f"{mat_name}_albedo.{ext}")
    normal_path = os.path.join(out_abs, f"{mat_name}_normal.{ext}")
    roughness_path = os.path.join(out_abs, f"{mat_name}_roughness.{ext}")

    if not dry_run:
        os.makedirs(out_abs, exist_ok=True)
        _save_map(albedo, albedo_path, ext)
        _save_map(normal, normal_path, ext)
        _save_map(roughness, roughness_path, ext)

    return {
        "ok": True,
        "name": mat_name,
        "source": src_abs,
        "dry_run": dry_run,
        "size": size,
        "format": ext,
        "files": {
            "albedo": albedo_path,
            "normal": normal_path,
            "roughness": roughness_path,
        },
        "palette": [item["hex"] for item in palette],
        "palette_details": palette,
        "normal_strength": normal_strength,
        "roughness_range": [float(roughness_range[0]), float(roughness_range[1])],
        "threejs_hint": (
            "albedo.colorSpace = THREE.SRGBColorSpace; "
            "normal.colorSpace = THREE.NoColorSpace; "
            "roughness.colorSpace = THREE.NoColorSpace; "
            "wrapS = wrapT = THREE.RepeatWrapping; roughness: 1.0, metalness: 0.0."
        ),
    }


def batch_build_pbr(
    swatch_paths: list[str], out_dir: str, **kwargs: Any
) -> dict[str, Any]:
    """Process a batch of swatch images and emit materials_manifest.json."""
    if not isinstance(swatch_paths, list):
        raise StudioError("invalid_input", "swatch_paths must be a list of file paths.")

    dry_run = bool(kwargs.get("dry_run", False))
    sets = [build_pbr_set(p, out_dir, **kwargs) for p in swatch_paths]
    out_abs = os.path.abspath(out_dir)
    manifest_path = os.path.join(out_abs, "materials_manifest.json")

    manifest_doc = {
        "ok": True,
        "count": len(sets),
        "dry_run": dry_run,
        "materials": sets,
        "manifest": manifest_path,
    }

    if not dry_run:
        os.makedirs(out_abs, exist_ok=True)
        with open(manifest_path, "w", encoding="utf-8") as fh:
            json.dump(manifest_doc, fh, indent=2)

    return manifest_doc
