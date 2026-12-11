"""Framing helpers: crop-cell and safe-zone."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from .common import _to_rgb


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
