"""Shared colour math, image helpers and small parsing utilities."""

from __future__ import annotations

import contextlib
import json
import math
import os
import re
import sys
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

from PIL import Image, ImageFont, ImageOps

_HEX_RE = re.compile(r"^#?([0-9A-Fa-f]{3}|[0-9A-Fa-f]{6})$")


# D65 reference white for CIE XYZ -> Lab
_D65_XN = 0.95047
_D65_YN = 1.00000
_D65_ZN = 1.08883
_LAB_EPS = (6.0 / 29.0) ** 3
_LAB_KAPPA_DIV = 3.0 * (6.0 / 29.0) ** 2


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
        return t**3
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
    rgb = tuple(max(0, min(255, round(_linear_to_srgb(max(0.0, min(1.0, c))) * 255.0))) for c in best)
    return (rgb[0], rgb[1], rgb[2])


def _delta_e76(
    lab1: tuple[float, float, float] | Sequence[float],
    lab2: tuple[float, float, float] | Sequence[float],
) -> float:
    return math.sqrt((lab1[0] - lab2[0]) ** 2 + (lab1[1] - lab2[1]) ** 2 + (lab1[2] - lab2[2]) ** 2)


def _suggest_fg_hex(
    fg_rgb: tuple[int, int, int],
    bg_rgb: tuple[int, int, int],
    target_ratio: float = 4.5,
) -> tuple[str, float]:
    """Find the nearest luminance-adjusted foreground hex achieving >= target_ratio contrast."""
    fg_lab = _rgb_to_lab(fg_rgb)
    l0, a0, b0 = fg_lab
    candidates: list[tuple[float, tuple[int, int, int], float]] = []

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


def open_upright(path: str | Path) -> Image.Image:
    """The picture as a person sees it, turned the way its camera tag says, with its color profile."""
    with Image.open(path) as image:
        return ImageOps.exif_transpose(image)


def _to_rgb(img: Image.Image) -> Image.Image:
    """A copy as a person sees the picture: turned the way its camera tag says, on an opaque ground."""
    img = ImageOps.exif_transpose(img)
    if img.mode == "RGB":
        return img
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


def _parse_csv_list(val: Sequence[str] | str | None) -> list[str]:
    if val is None:
        return []
    if isinstance(val, str):
        return [tok.strip() for tok in val.split(",") if tok.strip()]
    return [str(tok).strip() for tok in val if str(tok).strip()]


def _load_json_file(path: str | Path) -> Any:
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"JSON file not found: {p}")
    return json.loads(p.read_text(encoding="utf-8"))


_results: Any = None  # the real stdout while a command runs


@contextlib.contextmanager
def results_only() -> Iterator[None]:
    """Keep stdout for the one JSON result of ``emit``. Whatever else a command prints is progress, for stderr."""
    global _results
    _results = sys.stdout
    try:
        with contextlib.redirect_stdout(sys.stderr):
            yield
    finally:
        _results = None


def emit(result: dict[str, Any], *, gate: bool = True, saved: tuple[str, ...] = ()) -> int:
    """Print a command result as JSON and return its exit code (1 when a gate fails).

    ``saved`` names the fields that are already in a file the command wrote. They are counted, not repeated,
    because an agent pays for every byte that a command prints.
    """
    shown = {key: value for key, value in result.items() if key not in saved}
    if saved:
        shown["saved_only"] = {key: len(result[key]) for key in saved if result.get(key)}
    out = _results or sys.stdout
    try:
        print(json.dumps(shown, indent=2), file=out, flush=True)
    except BrokenPipeError:  # `| head` has seen enough, and that is no error of this command
        os.dup2(os.open(os.devnull, os.O_WRONLY), out.fileno())
    return 0 if not gate or result.get("ok") else 1
