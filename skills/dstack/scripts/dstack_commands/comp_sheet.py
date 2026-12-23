"""comp-sheet: one HTML page, with everything in it, for comparing versions and recording a choice."""

from __future__ import annotations

import base64
import html
import io
import json
import random
import re
import uuid
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from PIL import Image

from .audit import pixel_audit
from .blind import BLIND_SLOTS, CANDIDATE_CODES, _build_blind_answer_key, fresh_seed, write_answer_key
from .common import _to_rgb

RUNTIME = Path(__file__).resolve().parents[2] / "runtime"


def _encode_plate_b64(img_path: Path, max_width: int = 1600) -> tuple[str, int, int]:
    """The image as a data URI, wide enough for the magnifier to show its real pixels, and its original size."""
    with Image.open(img_path) as im:
        rgb = _to_rgb(im)
        nat_w, nat_h = rgb.size
        if nat_w > max_width:
            rgb = rgb.resize((max_width, max(1, round(nat_h * max_width / nat_w))), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        rgb.info.clear()  # a JPEG comment copied from the source can name the candidate
        rgb.save(buf, format="JPEG", quality=88, subsampling=0)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return f"data:image/jpeg;base64,{b64}", nat_w, nat_h


def _classify_divergence_badge(title: str) -> tuple[str, str] | None:
    low = title.lower()
    if "wildcard" in low or "uncharted" in low:
        return ("Wildcard", "badge-wildcard")
    if "hybrid" in low or "cross" in low:
        return ("Hybrid", "badge-hybrid")
    if "proven" in low or "baseline" in low:
        return ("Proven", "badge-proven")
    return None


def _facts(path: Path, width: int, height: int) -> str:
    """The measured size, brightness, quiet area, contrast and colors of one image."""
    audit = pixel_audit(path)
    swatches = "".join(
        f'<span style="background:{c["hex"]}" title="{c["hex"]}, {c["share"]:.0%} of the image"></span>'
        for c in audit["dominant_palette"]
    )
    return (
        '<div class="facts">'
        f"<span><b>{width} × {height}</b> px</span>"
        f"<span>brightness <b>{audit['mean_luma'] / 255:.0%}</b></span>"
        f"<span>quiet area <b>{audit['calm_ground_ratio']:.0%}</b></span>"
        f"<span>strong color <b>{audit['accent_share']:.0%}</b></span>"
        f"<span>subject against ground <b>ΔE {audit['figure_ground_delta_e']:.0f}</b></span>"
        f'<span class="swatches">{swatches}</span>'
        "</div>"
    )


def _card(slot: str, heading: str, image: str, below: str = "", badge: str = "") -> str:
    slot, heading = html.escape(slot), html.escape(heading)
    return (
        f'<article class="plate-card" data-slot="{slot}">\n'
        f'<header class="card-head"><h2>{heading}</h2>{badge}'
        f'<button type="button" data-choose="{slot}" aria-label="Choose {slot}" aria-pressed="false">Choose</button>'
        "</header>\n"
        f'<div class="plate-stage"><img class="plate-img" src="{image}" alt="{heading}" draggable="false">'
        '<div class="reference-box" aria-hidden="true" hidden></div><div class="loupe" aria-hidden="true"></div></div>\n'
        f"<div>{below}</div></article>"
    )


def comp_sheet(
    images: Sequence[str | Path],
    out_html: str | Path,
    *,
    titles: Sequence[str] | None = None,
    notes: Sequence[str] | None = None,
    blind: bool = False,
    seed: int | None = None,
    key_out: str | Path | None = None,
    title: str | None = None,
    reveal: bool = False,
    project_snapshot: str | None = None,
) -> dict[str, Any]:
    """Write a page that shows the images side by side and saves the reader's choice as JSON.

    A blind page names no candidate anywhere. With ``reveal`` it shows the names after a choice is saved, so they are
    in its source: use that for a person without the answer key, never for an agent that can read the file.
    """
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
    unused: list[str] = []
    if blind:
        seed = fresh_seed(seed)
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
        if notes is not None:
            key_data["notes"] = {BLIND_SLOTS[i]: it["note"] for i, it in enumerate(raw_items)}
            unused.append("The notes are not shown on a blind sheet. They are kept in the answer key.")
        key_path_str = str(write_answer_key(key_data, out_path, key_out))
    else:
        if seed is not None:
            unused.append("The seed was not used, because the sheet is not blind.")
        if key_out is not None:
            unused.append(f"No answer key was written to {key_out}, because the sheet is not blind.")
        if reveal:
            unused.append("--reveal was not used, because the sheet is not blind.")

    cards: list[str] = []
    names: dict[str, str] = {}
    for idx, item in enumerate(raw_items):
        slot = BLIND_SLOTS[idx] if blind else item["label"]
        names[slot] = item["label"]
        data_uri, nat_w, nat_h = _encode_plate_b64(item["path"])
        if blind:
            cards.append(_card(slot, f"Version {slot}", data_uri))
            continue
        below = _facts(item["path"], nat_w, nat_h)
        if item["note"]:
            below += f'<p class="card-note">{html.escape(item["note"])}</p>'
        badge = _classify_divergence_badge(slot)
        tag = f'<span class="badge {badge[1]}">{badge[0]}</span>' if badge else ""
        cards.append(_card(slot, slot, data_uri, below, tag))

    sheet: dict[str, Any] = {"mode": "blind" if blind else "audit", "review_id": review_id}
    if project_snapshot:
        sheet["project_snapshot"] = project_snapshot
    if blind and reveal:
        sheet["labels"] = names
    parts = {
        "title": html.escape("Which version is best?" if blind else title or "Compare versions"),
        "cards": "\n".join(cards),
        "slots": "".join(f"<option>{html.escape(slot)}</option>" for slot in names),
        "regions": (RUNTIME / "pinup_regions.js").read_text(encoding="utf-8"),
        "sheet": json.dumps(sheet, ensure_ascii=False).replace("<", "\\u003c"),
    }
    page = re.sub(
        r"<!--(title|cards|slots)-->|/\*(regions|sheet)\*/",
        lambda mark: parts[mark[1] or mark[2]],
        (RUNTIME / "comp_sheet.html").read_text(encoding="utf-8"),
    )
    out_path.write_text(page, encoding="utf-8")

    result: dict[str, Any] = {
        "ok": True,
        "out_html": str(out_path),
        "blind": blind,
        "count": n,
        "answer_key": key_path_str,
    }
    if unused:
        result["unused"] = unused
    return result
