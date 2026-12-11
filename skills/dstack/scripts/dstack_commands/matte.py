"""matte: deterministic alpha extraction (optical and solid modes)."""

from __future__ import annotations

import base64
import io
from collections import deque
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageFilter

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
            0 if v <= threshold else min(255, max(1, round((((v - threshold) / denom) ** 0.82) * 255.0)))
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
                gain = min(2.4, 1.0 / (af**0.72))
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
                gain = min(2.2, 1.0 / (af**0.72))
                for c in range(256):
                    val = round(255.0 - (255.0 - c) * gain)
                    lift_lut[row | c] = 0 if val < 0 else (255 if val > 255 else val)

    lut_bytes = bytes(lift_lut)
    a_bytes = alpha_band.tobytes()
    r_out = Image.frombytes("L", (w, h), bytes(lut_bytes[(a << 8) | c] for a, c in zip(a_bytes, r_band.tobytes())))
    g_out = Image.frombytes("L", (w, h), bytes(lut_bytes[(a << 8) | c] for a, c in zip(a_bytes, g_band.tobytes())))
    b_out = Image.frombytes("L", (w, h), bytes(lut_bytes[(a << 8) | c] for a, c in zip(a_bytes, b_band.tobytes())))
    return Image.merge("RGBA", (r_out, g_out, b_out, alpha_band))


def _apply_solid_matte(rgb: Image.Image, *, bg: str, threshold: int, feather: float) -> Image.Image:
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
