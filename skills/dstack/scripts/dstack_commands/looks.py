"""What a piece looks like at a glance, and how often the last ones looked the same.

A ban on one look makes the next one the habit. So this counts, and asks where the look comes from.
"""

from __future__ import annotations

import colorsys
import json
from collections import Counter
from pathlib import Path
from typing import Any

from PIL import Image

_HUES = ((20, "red"), (45, "orange"), (70, "yellow"), (165, "green"), (255, "blue"), (345, "purple"), (361, "red"))
# Runs with an agent, four subjects and no word about color: every page and chart came out on cream. After a warning
# about cream, every one came out on a pale blue-gray. So this is only a reminder: the critics find the next habit.
HABITS = {"cream", "blue-gray"}


def _hue(degrees: float) -> str:
    return next(name for end, name in _HUES if degrees < end)


def measure_look(view: str | Path) -> dict[str, str]:
    """The ground that fills most of a picture, and the strongest color on it."""
    with Image.open(view) as opened:
        small = opened.convert("RGB").resize((120, 120), Image.Resampling.BOX)
    raw = small.tobytes()
    pixels = list(zip(raw[0::3], raw[1::3], raw[2::3], strict=True))
    common = Counter(tuple(value // 16 for value in pixel) for pixel in pixels).most_common(1)[0][0]
    near = [pixel for pixel in pixels if tuple(value // 16 for value in pixel) == common]
    red, green, blue = (sum(pixel[i] for pixel in near) / len(near) for i in range(3))
    light = (red + green + blue) / 3
    hue, _, _ = colorsys.rgb_to_hsv(red / 255, green / 255, blue / 255)
    spread = max(red, green, blue) - min(red, green, blue)
    if light > 215 and spread < 45:
        ground = "cream" if red - blue > 4 else "blue-gray" if blue - red > 4 else "white"
    elif light < 45:
        ground = "near-black"
    else:
        ground = _hue(hue * 360) if spread > 30 else "gray"
    accents: Counter[str] = Counter()
    for pixel in pixels:
        h, s, v = colorsys.rgb_to_hsv(*(value / 255 for value in pixel))
        if s > 0.55 and v > 0.35:
            accents[_hue(h * 360)] += 1
    accents.pop(ground, None)
    accent = next((name for name, count in accents.most_common(1) if count >= len(pixels) * 0.002), "none")
    return {"ground": ground, "accent": accent}


def compare_look(view: str | Path, piece: str | Path, record: str | Path | None = None) -> dict[str, Any]:
    """The look of this piece, next to the last five others that were made on this computer."""
    look, book = measure_look(view), Path(record) if record else Path.home() / ".dstack" / "looks.jsonl"
    name = str(Path(piece).resolve())
    try:
        rows = [json.loads(line) for line in book.read_text(encoding="utf-8").splitlines() if line.strip()]
    except (OSError, ValueError):
        rows = []
    others = [row for row in rows if row.get("piece") != name]
    try:
        book.parent.mkdir(parents=True, exist_ok=True)
        lines = [json.dumps(row) for row in [*others[-50:], {"piece": name, **look}]]
        book.write_text("\n".join(lines) + "\n", encoding="utf-8")
    except OSError:
        pass  # in a sandbox the home folder may be closed. The look is still compared with the habit below
    same = sum(row.get("ground") == look["ground"] for row in others[-5:])
    said = f"{same} of the last {len(others[-5:])} pieces had a {look['ground']} ground too." if same >= 2 else ""
    if look["ground"] in HABITS:
        said = f"{said} A pale {look['ground']} is what comes when nobody chooses.".strip()
    if said:
        look["habit"] = f"{said} Does 'look_from' really give this ground? If not, take the one that it gives."
    return look
