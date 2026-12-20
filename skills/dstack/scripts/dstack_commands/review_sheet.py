"""Lossless 1:1 matched-scale region-by-version review contact sheets.

Combines:
- Zero-resizing 1:1 pixel crops (never hides edge/type/contact artifacts behind downscaling).
- Strict ICC color profile consistency checks across compared crops.
- Auto-pagination at row boundaries respecting ``--max-side``.
- Direct normalized-bbox cropping (``id:x,y,w,h``) AND direct ingestion of Workbench pending
  spatial pin feedback (``--from-feedback``) so the agent never crops regions by hand.
- Optional blind label shuffling producing a standard ``answer_key.json`` compatible with
  ``dstack_cli.py grade-ab``.
- Optional perceptual pixel-diff strip (CIE76 Delta-E heatmap) beside 2-version comparisons.
- Optional deterministic 4-character ``CODE: XXXX`` anti-skip stamp matching ``review_lenses``.
"""

from __future__ import annotations

import hashlib
import json
import random
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from .blind import BLIND_SLOTS, CANDIDATE_CODES, _build_blind_answer_key
from .common import _delta_e76, _load_font, _rgb_to_lab, _to_rgb

GAP = 10
LABEL_HEIGHT = 24
FOOTER_HEIGHT = 26


def parse_region_spec(raw: str) -> tuple[str, tuple[float, float, float, float]]:
    """Parse ``ID:x,y,w,h`` normalized coordinates in ``[0, 1]``."""
    if ":" not in raw:
        raise ValueError(f"Invalid region spec '{raw}'; expected ID:x,y,w,h (normalized 0..1)")
    ident, coords = raw.split(":", 1)
    ident = ident.strip()
    if not ident:
        raise ValueError(f"Empty region ID in '{raw}'")
    parts = [p.strip() for p in coords.split(",")]
    if len(parts) != 4:
        raise ValueError(f"Region '{ident}' needs 4 comma-separated floats (x,y,w,h), got '{coords}'")
    x, y, w, h = (float(p) for p in parts)
    if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0 and w > 0.0 and h > 0.0):
        raise ValueError(f"Region '{ident}' coordinates out of bounds: {(x, y, w, h)}")
    return (ident, (x, y, min(w, 1.0 - x), min(h, 1.0 - y)))


def load_regions_from_feedback(
    feedback_path: str | Path, *, point_box_frac: float = 0.16
) -> list[tuple[str, tuple[float, float, float, float]]]:
    """Convert Workbench pending spatial pin JSON into normalized crop regions."""
    path = Path(feedback_path)
    data = json.loads(path.read_text(encoding="utf-8"))
    notes = data.get("notes", data if isinstance(data, list) else [])
    regions: list[tuple[str, tuple[float, float, float, float]]] = []
    half = point_box_frac * 0.5
    for idx, note in enumerate(notes, 1):
        nid = str(note.get("id", f"P{idx}"))
        if note.get("kind") == "point" or ("w" not in note and "h" not in note):
            cx = float(note.get("x", 0.5))
            cy = float(note.get("y", 0.5))
            x0 = max(0.0, min(1.0 - point_box_frac, cx - half))
            y0 = max(0.0, min(1.0 - point_box_frac, cy - half))
            regions.append((nid, (x0, y0, min(point_box_frac, 1.0 - x0), min(point_box_frac, 1.0 - y0))))
        else:
            x0 = max(0.0, min(1.0, float(note["x"])))
            y0 = max(0.0, min(1.0, float(note["y"])))
            w = max(0.02, min(1.0 - x0, float(note["w"])))
            h = max(0.02, min(1.0 - y0, float(note["h"])))
            regions.append((nid, (x0, y0, w, h)))
    if not regions:
        raise ValueError(f"No spatial notes found in feedback file: {path}")
    return regions


def _compute_diff_strip(img_a: Image.Image, img_b: Image.Image, threshold: float = 3.0) -> Image.Image:
    """Create a perceptual CIE76 Lab Delta-E diff heatmap of identical pixel dimensions."""
    a_rgb = _to_rgb(img_a)
    b_rgb = _to_rgb(img_b)
    w, h = a_rgb.size
    raw_a = a_rgb.tobytes()
    raw_b = b_rgb.tobytes()
    lab_cache: dict[tuple[int, int, int], tuple[float, float, float]] = {}

    def _lab(rgb: tuple[int, int, int]) -> tuple[float, float, float]:
        val = lab_cache.get(rgb)
        if val is None:
            val = _rgb_to_lab(rgb)
            lab_cache[rgb] = val
        return val

    out_buf = bytearray(w * h * 3)
    for off in range(0, w * h * 3, 3):
        ra, ga, ba = raw_a[off], raw_a[off + 1], raw_a[off + 2]
        rb, gb, bb = raw_b[off], raw_b[off + 1], raw_b[off + 2]
        if ra == rb and ga == gb and ba == bb:
            out_buf[off] = 24
            out_buf[off + 1] = 24
            out_buf[off + 2] = 28
            continue
        de = _delta_e76(_lab((ra, ga, ba)), _lab((rb, gb, bb)))
        if de < threshold:
            lum = int(round(0.299 * ra + 0.587 * ga + 0.114 * ba)) // 4
            out_buf[off] = lum
            out_buf[off + 1] = lum
            out_buf[off + 2] = min(255, lum + 4)
        else:
            t = min(1.0, (de - threshold) / 35.0)
            out_buf[off] = int(round(220 + 35 * t))
            out_buf[off + 1] = int(round(190 * (1.0 - t * 0.78)))
            out_buf[off + 2] = int(round(48 * (1.0 - t)))
    return Image.frombytes("RGB", (w, h), bytes(out_buf))


def _crop_normalized(im: Image.Image, bbox: tuple[float, float, float, float], pad_px: int = 0) -> Image.Image:
    w, h = im.size
    x, y, bw, bh = bbox
    left = max(0, int(round(x * w)) - pad_px)
    top = max(0, int(round(y * h)) - pad_px)
    right = min(w, int(round((x + bw) * w)) + pad_px)
    bottom = min(h, int(round((y + bh) * h)) + pad_px)
    if right <= left:
        right = min(w, left + 1)
    if bottom <= top:
        bottom = min(h, top + 1)
    crop = im.crop((left, top, right, bottom))
    if "icc_profile" in im.info:
        crop.info["icc_profile"] = im.info["icc_profile"]
    return crop


def _deterministic_view_code(seed_parts: Sequence[str]) -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    digest = hashlib.sha256("|".join(seed_parts).encode("utf-8")).digest()
    return "".join(alphabet[digest[i] % len(alphabet)] for i in range(4))


def _split_pages(
    rows: list[tuple[str, list[Image.Image]]],
    width: int,
    max_side: int,
    footer_h: int,
) -> list[list[tuple[str, list[Image.Image]]]]:
    pages: list[list[tuple[str, list[Image.Image]]]] = [[]]
    height = GAP + LABEL_HEIGHT + footer_h
    for name, crops in rows:
        row_h = LABEL_HEIGHT + crops[0].height + GAP
        if width > max_side or GAP + LABEL_HEIGHT + row_h + footer_h > max_side:
            raise ValueError(
                f"Row '{name}' ({width}x{GAP + LABEL_HEIGHT + row_h + footer_h}) exceeds --max-side {max_side}px at 1:1 scale. "
                "Increase --max-side, split regions, or inspect original crops."
            )
        if height + row_h > max_side and pages[-1]:
            pages.append([])
            height = GAP + LABEL_HEIGHT + footer_h
        pages[-1].append((name, crops))
        height += row_h
    return pages


def build_review_sheet(
    out_path: str | Path,
    *,
    labels: Sequence[str] | None = None,
    row_specs: Sequence[Sequence[str]] | None = None,
    images: Sequence[str | Path] | None = None,
    regions: Sequence[str] | None = None,
    from_feedback: str | Path | None = None,
    pad_px: int = 16,
    max_side: int = 1800,
    blind: bool = False,
    seed: int = 42,
    key_out: str | Path | None = None,
    diff_strip: bool = False,
    view_code: bool = False,
) -> dict[str, Any]:
    """Assemble 1:1 lossless region-by-version review sheets with optional blind shuffle & ΔE diff."""
    rows: list[tuple[str, list[Image.Image]]] = []
    source_paths: list[Path] = []

    if row_specs:
        if not labels:
            raise ValueError("Provide --labels when supplying explicit --row crop files")
        version_labels = list(labels)
        if len(set(version_labels)) != len(version_labels):
            raise ValueError("Version labels must be unique")
        for spec in row_specs:
            if len(spec) < 2:
                raise ValueError("Each --row needs a region ID followed by one crop path per version")
            r_name, *r_paths = spec
            if len(r_paths) != len(version_labels):
                raise ValueError(f"Row '{r_name}' has {len(r_paths)} crops, expected {len(version_labels)}")
            crops: list[Image.Image] = []
            for p_str in r_paths:
                p = Path(p_str)
                source_paths.append(p.resolve())
                with Image.open(p) as im:
                    if im.mode not in ("RGB", "RGBA"):
                        raise ValueError(f"Crop {p} must be RGB or RGBA, got {im.mode}")
                    copied = im.copy()
                    if "icc_profile" in im.info:
                        copied.info["icc_profile"] = im.info["icc_profile"]
                    crops.append(copied)
            if len({c.size for c in crops}) != 1:
                raise ValueError(f"All crops in row '{r_name}' must have identical 1:1 pixel dimensions")
            rows.append((r_name, crops))
    elif images:
        img_paths = [Path(p) for p in images]
        if len(img_paths) < 1:
            raise ValueError("Provide at least one image path")
        source_paths.extend(p.resolve() for p in img_paths)
        loaded_imgs: list[Image.Image] = []
        for p in img_paths:
            with Image.open(p) as im:
                if im.mode not in ("RGB", "RGBA"):
                    im = im.convert("RGB")
                copied = im.copy()
                if "icc_profile" in im.info:
                    copied.info["icc_profile"] = im.info["icc_profile"]
                loaded_imgs.append(copied)
        if len({im.size for im in loaded_imgs}) != 1:
            raise ValueError("All full images must share identical pixel dimensions for matched-scale region slicing")

        parsed_regions: list[tuple[str, tuple[float, float, float, float]]] = []
        if from_feedback is not None:
            parsed_regions.extend(load_regions_from_feedback(from_feedback))
        for raw_reg in regions or ():
            parsed_regions.append(parse_region_spec(raw_reg))
        if not parsed_regions:
            raise ValueError("Provide --region ID:x,y,w,h or --from-feedback when slicing full --images")

        version_labels = list(labels) if labels else [p.stem for p in img_paths]
        if len(version_labels) != len(img_paths):
            raise ValueError(f"Expected {len(img_paths)} labels to match --images, got {len(version_labels)}")
        for r_name, bbox in parsed_regions:
            crops = [_crop_normalized(im, bbox, pad_px=pad_px) for im in loaded_imgs]
            rows.append((r_name, crops))
    else:
        raise ValueError("Provide either --row specifications or --images with --region/--from-feedback")

    # Verify ICC color space consistency before any shuffling or compositing
    profiles = {crop.info.get("icc_profile") for _, crops in rows for crop in crops}
    if len(profiles) != 1:
        raise ValueError("Crops mix different ICC color profiles; normalize color spaces before packing")
    icc_profile = profiles.pop()

    # Optional blind column shuffle (compatible with blind.py / grade-ab answer_key.json)
    answer_key: dict[str, Any] | None = None
    col_labels = list(version_labels)
    if blind:
        n = len(version_labels)
        if n > len(BLIND_SLOTS):
            raise ValueError(f"Blind review-sheet supports at most {len(BLIND_SLOTS)} versions, got {n}")
        indexed = [(i, CANDIDATE_CODES[i], version_labels[i]) for i in range(n)]
        rng = random.Random(seed)
        rng.shuffle(indexed)
        order = [orig_i for orig_i, _, _ in indexed]
        rows = [(r_name, [crops[i] for i in order]) for r_name, crops in rows]
        col_labels = [f"CANDIDATE {BLIND_SLOTS[slot_idx]}" for slot_idx in range(n)]
        answer_key = _build_blind_answer_key(
            indexed,
            seed,
            label_a=version_labels[0] if n == 2 else None,
            label_b=version_labels[1] if n == 2 else None,
        )
        if key_out is not None:
            kp = Path(key_out)
            kp.parent.mkdir(parents=True, exist_ok=True)
            kp.write_text(json.dumps(answer_key, indent=2) + "\n", encoding="utf-8")

    # Optional perceptual Delta-E diff strip for 2-version comparisons
    if diff_strip:
        if len(col_labels) != 2:
            raise ValueError("--diff-strip requires exactly 2 compared versions")
        col_labels.append("DELTA-E DIFF")
        rows = [(r_name, [*crops, _compute_diff_strip(crops[0], crops[1])]) for r_name, crops in rows]

    font = _load_font(15)
    col_w = max(
        max(c.width for _, crops in rows for c in crops),
        max(int(font.getbbox(lbl)[2]) for lbl in col_labels),
    )
    width = max(
        GAP + len(col_labels) * (col_w + GAP),
        2 * GAP + max(int(font.getbbox(name)[2]) for name, _ in rows),
    )
    footer_h = FOOTER_HEIGHT if view_code else 0
    pages = _split_pages(rows, width, max_side, footer_h)

    out_p = Path(out_path)
    out_paths = (
        [out_p]
        if len(pages) == 1
        else [out_p.with_name(f"{out_p.stem}-{idx:02d}{out_p.suffix or '.png'}") for idx in range(1, len(pages) + 1)]
    )
    if set(source_paths).intersection(p.resolve() for p in out_paths):
        raise ValueError("Output path must not overwrite an input crop/image file")
    out_p.parent.mkdir(parents=True, exist_ok=True)

    code_value = (
        _deterministic_view_code([str(p.name) for p in out_paths] + [r for r, _ in rows] + [str(seed)])
        if view_code
        else None
    )

    for page_path, page_rows in zip(out_paths, pages):
        height = GAP + LABEL_HEIGHT + sum(LABEL_HEIGHT + crops[0].height + GAP for _, crops in page_rows) + footer_h
        mode = "RGBA" if any(c.mode == "RGBA" for _, crops in page_rows for c in crops) else "RGB"
        bg = (239, 239, 239, 255) if mode == "RGBA" else (239, 239, 239)
        sheet = Image.new(mode, (width, height), bg)
        draw = ImageDraw.Draw(sheet)
        for idx, lbl in enumerate(col_labels):
            draw.text((GAP + idx * (col_w + GAP), GAP), lbl, fill=(20, 20, 20), font=font)
        top = GAP + LABEL_HEIGHT
        for r_name, crops in page_rows:
            draw.text((GAP, top), r_name, fill=(20, 20, 20), font=font)
            for idx, crop in enumerate(crops):
                left = GAP + idx * (col_w + GAP)
                sheet.paste(crop, (left, top + LABEL_HEIGHT))
            top += LABEL_HEIGHT + crops[0].height + GAP
        if code_value is not None:
            draw.text((GAP, height - FOOTER_HEIGHT + 4), f"CODE: {code_value}", fill=(36, 36, 36), font=font)
        save_kwargs: dict[str, Any] = {"format": "PNG", "compress_level": 3}
        if icc_profile is not None:
            save_kwargs["icc_profile"] = icc_profile
        sheet.save(page_path, **save_kwargs)

    return {
        "ok": True,
        "schema": "dstack.review-sheet/v1",
        "pages": [str(p) for p in out_paths],
        "page_count": len(out_paths),
        "row_count": len(rows),
        "columns": col_labels,
        "blind": blind,
        "answer_key_path": str(key_out) if (blind and key_out is not None) else None,
        "diff_strip": diff_strip,
        "view_code": code_value,
        "icc_profile_preserved": icc_profile is not None,
    }
