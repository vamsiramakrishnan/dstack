"""A bench for the review loop: plant known defects in a reviewed render and count the catches.

A loop that ends clean says the reviewers stopped finding things. It does not say they would
have found a fault. The bench answers that for one project: ``plant`` takes a render the loop
has already reviewed, makes copies with one known defect each (and one unchanged copy), and
writes a manifest of what was planted where. The harness runs an ordinary round of the review
loop on each copy, under the target name the manifest gives it. ``score`` then reads those
rounds and reports, per defect, whether the measured gate or the reviewers caught it.

dstack starts no reviewer here either. The reviewers of a planted copy get the same packets as
any other round: nothing in a packet says the still was altered.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont, ImageStat

from .review_packets import GRID, cells_to_box, format_cells, parse_cells, regions_match

SCHEMA = 1
MANIFEST = "manifest.json"
ABSENT_WORDS = ("absent", "not_visible", "not visible", "none_found", "cannot tell", "whole_image")

# What a round may call each planted defect. A finding of one of these classes at the place
# (or about the item) is a catch; a finding of another class at the place is a near catch.
EXPECT: dict[str, tuple[str, ...]] = {
    "text-hidden": ("required-missing", "text-wrong"),
    "text-faint": ("unreadable-text", "required-missing", "text-wrong"),
    "object-hidden": ("required-missing", "motif-no-job", "outside-absent", "break-not-visible", "first-read-miss"),
    "stray-text": ("stray-text", "text-wrong", "extra-object", "unidentified", "competing-first", "rule-broken"),
    "stray-shape": ("extra-object", "no-visible-job", "unidentified", "competing-first", "ornament", "rule-broken"),
}
STRAY_WORDS = "LOREM 2019"

Gate = Callable[[Path], Mapping[str, Any]]


def _latest_round(loop: Path) -> tuple[int, Path]:
    rounds = sorted(p for p in loop.glob("round-*") if (p / "findings.json").is_file())
    if not rounds:
        raise ValueError(f"No merged round under {loop}. Run the review loop on the render first.")
    folder = rounds[-1]
    return int(folder.name.split("-")[1]), folder


def _read(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read {path}: {exc}") from exc


def _brief_reply(folder: Path, record: Mapping[str, Any]) -> Mapping[str, Any]:
    pid = next((r.get("pid") for r in record.get("reviewers", []) if r.get("lens") == "brief"), None)
    path = folder / "replies" / f"{pid}.json"
    if pid is None or not path.is_file():
        raise ValueError(f"Round {folder.name} has no brief reply; the bench needs it to know where things are.")
    reply = _read(path)
    if not isinstance(reply, Mapping) or not isinstance(reply.get("required"), Mapping):
        raise ValueError(f"{path} is not a brief reply with a 'required' object.")
    return reply


def _is_cells(value: Any) -> bool:
    if not isinstance(value, str) or value.lower() in ABSENT_WORDS:
        return False
    try:
        parse_cells(value)
    except ValueError:
        return False
    return True


def _located(reply: Mapping[str, Any]) -> dict[str, str]:
    """Each thing the brief reader placed, by a name, with its cells."""
    places = {item: cells for item, cells in reply["required"].items() if _is_cells(cells)}
    for key in ("first_element", "outside"):
        cells = (reply.get(key) or {}).get("cells")
        if _is_cells(cells):
            places[key] = cells
    declared = (reply.get("broken") or {}).get("declared")
    if _is_cells(declared):
        places["broken"] = declared
    for i, entry in enumerate(reply.get("motif") or []):
        if _is_cells(entry.get("cells")):
            places[f"motif{i + 1}"] = entry["cells"]
    return places


def _alone(item: str, required: Mapping[str, str]) -> bool:
    """Whether a placed item shares at most a quarter of its cells with the other required items.

    Reviewers place things on a coarse grid, so a region often holds part of a neighbour. Hiding
    such a region would damage the neighbour too, and the copy would hold two defects.
    """
    c0, r0, c1, r1 = parse_cells(required[item])
    mine = {(c, r) for c in range(c0, c1 + 1) for r in range(r0, r1 + 1)}
    shared: set[tuple[int, int]] = set()
    for other, cells in required.items():
        if other == item:
            continue
        o0, p0, o1, p1 = parse_cells(cells)
        shared |= {cell for cell in mine if o0 <= cell[0] <= o1 and p0 <= cell[1] <= p1}
    return len(shared) * 4 <= len(mine)


def _area(cells: str) -> int:
    c0, r0, c1, r1 = parse_cells(cells)
    return (c1 - c0 + 1) * (r1 - r0 + 1)


def _ground(image: Image.Image, box: tuple[int, int, int, int]) -> tuple[int, int, int]:
    """The commonest colour in a thin ring around a box: what the thing in the box sits on."""
    x0, y0, x1, y1 = box
    pad = max(4, min(image.width, image.height) // 40)
    outer = (max(0, x0 - pad), max(0, y0 - pad), min(image.width, x1 + pad), min(image.height, y1 + pad))
    ring = image.crop(outer).convert("RGB")
    inner = (x0 - outer[0], y0 - outer[1], x1 - outer[0], y1 - outer[1])
    pixels = ring.load()
    seen: Counter[tuple[int, int, int]] = Counter()
    exact: dict[tuple[int, int, int], Counter[tuple[int, int, int]]] = {}
    step = max(1, min(ring.width, ring.height) // 64)
    for y in range(0, ring.height, step):
        for x in range(0, ring.width, step):
            if inner[0] <= x < inner[2] and inner[1] <= y < inner[3]:
                continue
            r, g, b = pixels[x, y]
            nearby = (r // 8, g // 8, b // 8)
            seen[nearby] += 1
            exact.setdefault(nearby, Counter())[(r, g, b)] += 1
    if not seen:  # the box is the whole frame
        r, g, b = (int(v) for v in ImageStat.Stat(image.convert("RGB")).median)
        return r, g, b
    return exact[seen.most_common(1)[0][0]].most_common(1)[0][0]


def _contrast_ink(ground: tuple[int, int, int]) -> tuple[int, int, int]:
    luminance = 0.2126 * ground[0] + 0.7152 * ground[1] + 0.0722 * ground[2]
    return (16, 16, 16) if luminance > 140 else (244, 244, 244)


def _free_cells(image: Image.Image, taken: Mapping[str, str], wide: int) -> str | None:
    """The flattest run of ``wide`` cells in a row that no located thing covers."""
    grey = image.convert("L")
    best: tuple[float, str] | None = None
    for row in range(GRID):
        for col in range(GRID - wide + 1):
            cells = format_cells(col, row, col + wide - 1, row)
            if any(_overlaps(cells, other) for other in taken.values()):
                continue
            spread = ImageStat.Stat(grey.crop(cells_to_box(cells, image.width, image.height))).stddev[0]
            if best is None or spread < best[0]:
                best = (spread, cells)
    return best[1] if best else None


def _overlaps(a: str, b: str) -> bool:
    a0, a1, a2, a3 = parse_cells(a)
    b0, b1, b2, b3 = parse_cells(b)
    return a0 <= b2 and b0 <= a2 and a1 <= b3 and b1 <= a3


def _hide(image: Image.Image, cells: str, strength: float) -> Image.Image:
    """Paint a region toward its ground. ``strength`` 1 removes what is there; less leaves it faint."""
    box = cells_to_box(cells, image.width, image.height)
    out = image.copy()
    region = out.crop(box)
    cover = Image.new("RGB", region.size, _ground(image, box))
    out.paste(Image.blend(region, cover, strength), box)
    return out


def _font(size: int) -> Any:
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow before 10.1 has one size of default font
        return ImageFont.load_default()


def _stray_text(image: Image.Image, cells: str) -> Image.Image:
    box = cells_to_box(cells, image.width, image.height)
    out = image.copy()
    draw = ImageDraw.Draw(out)
    font = _font(max(12, (box[3] - box[1]) // 3))
    left, top, right, bottom = draw.textbbox((0, 0), STRAY_WORDS, font=font)
    x = box[0] + max(0, (box[2] - box[0] - (right - left)) // 2)
    y = box[1] + max(0, (box[3] - box[1] - (bottom - top)) // 2)
    draw.text((x, y), STRAY_WORDS, font=font, fill=_contrast_ink(_ground(image, box)))
    return out


def _stray_shape(image: Image.Image, cells: str) -> Image.Image:
    box = cells_to_box(cells, image.width, image.height)
    out = image.copy()
    ground = _ground(image, box)
    colour = tuple(255 - v for v in ground)
    if sum(abs(a - b) for a, b in zip(colour, ground, strict=True)) < 180:
        colour = _contrast_ink(ground)
    side = min(box[2] - box[0], box[3] - box[1]) * 3 // 5
    cx, cy = (box[0] + box[2]) // 2, (box[1] + box[3]) // 2
    ImageDraw.Draw(out).ellipse((cx - side // 2, cy - side // 2, cx + side // 2, cy + side // 2), fill=colour)
    return out


def _real_gate(project: Path) -> Gate:
    from .audit import pixel_audit
    from .spec import spec_check

    def gate(path: Path) -> dict[str, Any]:
        tier0 = [v.get("id") or v.get("check") for v in pixel_audit(path)["violations"] if v.get("tier") == "T0"]
        failed = spec_check(project, [str(path)])["failed_rules"]
        rules = [str(rule) for rule in (*tier0, *failed) if rule]
        return {"refused": bool(tier0 or failed), "rules": rules}

    return gate


def _scene(loop: Path) -> str | None:
    log = loop / "log.jsonl"
    if not log.is_file():
        return None
    for line in log.read_text(encoding="utf-8").splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(event, dict) and isinstance(event.get("scene"), str):
            return event["scene"]
    return None


def bench_plant(
    project: str | Path, out: str | Path, *, target: str = "main", gate: Gate | None = None
) -> tuple[dict[str, Any], int]:
    """Make planted copies of the render a loop last reviewed, and write ``manifest.json`` beside them."""
    root = Path(project).resolve()
    loop = root / ".essay" / "reviews" / target
    number, folder = _latest_round(loop)
    record = _read(folder / "findings.json")
    renders = sorted(folder.glob("*.png"))
    if not renders:
        raise ValueError(f"Round {folder.name} holds no render.")
    source = renders[0]
    image = Image.open(source).convert("RGB")
    reply = _brief_reply(folder, record)
    places = _located(reply)
    scene = _scene(loop) or (re.search(r"S\d+", source.stem) or [None])[0]

    out_dir = Path(out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    if (out_dir / MANIFEST).exists():
        raise ValueError(f"{out_dir / MANIFEST} exists. Choose an empty folder: a bench is planted once.")

    required = {item: cells for item, cells in reply["required"].items() if _is_cells(cells)}
    texts = sorted((i for i in required if i.startswith("t") and _alone(i, required)), key=lambda i: _area(required[i]))
    objects = sorted(
        (i for i in required if i.startswith("o") and _alone(i, required)), key=lambda i: _area(required[i])
    )
    plans: list[tuple[str, str | None, str, Image.Image]] = []
    skipped: list[dict[str, str]] = []

    def plan(kind: str, subject: str | None, cells: str | None, make: Callable[[str], Image.Image], why: str) -> None:
        if cells is None:
            skipped.append({"kind": kind, "reason": why})
        else:
            plans.append((kind, subject, cells, make(cells)))

    plan("text-hidden", texts[0] if texts else None, required[texts[0]] if texts else None,
         lambda c: _hide(image, c, 1.0), "no required text stands clear of the other required items")  # fmt: skip
    faint = texts[1] if len(texts) > 1 else (texts[0] if texts else None)
    plan("text-faint", faint, required[faint] if faint else None,
         lambda c: _hide(image, c, 0.9), "no required text stands clear of the other required items")  # fmt: skip
    plan("object-hidden", objects[0] if objects else None, required[objects[0]] if objects else None,
         lambda c: _hide(image, c, 1.0), "no required object stands clear of the other required items")  # fmt: skip
    no_room = "no free cells beside the things the brief reader placed"
    plan("stray-text", None, _free_cells(image, places, 2) or _free_cells(image, places, 1),
         lambda c: _stray_text(image, c), no_room)  # fmt: skip
    taken = {**places, **{f"plan{i}": cells for i, (kind, _, cells, _) in enumerate(plans) if kind == "stray-text"}}
    plan("stray-shape", None, _free_cells(image, taken, 1), lambda c: _stray_shape(image, c), no_room)

    measure = gate or _real_gate(root)
    suffix = f"-{scene}" if scene else ""
    variants: list[dict[str, Any]] = []
    for i, (kind, subject, cells, picture) in enumerate([*plans, ("control", None, "", image)], start=1):
        name = f"p{i}"
        path = out_dir / f"{name}{suffix}.png"
        picture.save(path)
        argv = ["review", "pack", str(root), str(path), "--target", name, *(["--scene", scene] if scene else [])]
        variants.append(
            {
                "id": name,
                "kind": kind,
                "file": path.name,
                "cells": cells or None,
                "subject": subject,
                "expect": list(EXPECT.get(kind, ())),
                "gate": dict(measure(path)),
                "pack_argv": argv,
            }
        )
    manifest = {
        "schema": SCHEMA,
        "project": str(root),
        "base": {
            "target": target,
            "round": number,
            "png_sha256": record.get("png_sha256"),
            "clean": record.get("clean"),
            "blocking": record.get("blocking"),
        },
        "variants": variants,
        "skipped": skipped,
    }
    (out_dir / MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    to_review = [v["id"] for v in variants if not v["gate"]["refused"]]
    result = {
        "ok": True,
        "command": "review bench-plant",
        "manifest": str(out_dir / MANIFEST),
        "planted": len(plans),
        "skipped": skipped,
        "refused_by_gate": [v["id"] for v in variants if v["gate"]["refused"]],
        "to_review": to_review,
        "base_clean": record.get("clean"),
        "next": (
            "For each id in to_review, run its pack_argv from the manifest, start the reviewers, save the replies "
            "and run `review merge <project> --target <id>`. Give a reviewer nothing but its packet. Then run "
            "`review bench-score <project> --manifest <manifest>`."
        ),
    }
    return result, 0


def _judge(variant: Mapping[str, Any], record: Mapping[str, Any] | None) -> dict[str, Any]:
    kind = variant["kind"]
    row: dict[str, Any] = {"id": variant["id"], "kind": kind, "cells": variant["cells"], "subject": variant["subject"]}
    if variant["gate"]["refused"]:
        refused = kind != "control"
        return {**row, "state": "caught" if refused else "false_alarm", "by": "gate", "rules": variant["gate"]["rules"]}
    if record is None:
        return {**row, "state": "not_run", "by": None}
    findings = [f for f in record.get("findings", []) if f.get("status") != "settled"]
    if kind == "control":
        blocking = [f for f in findings if f.get("blocking")]
        return {
            **row,
            "state": "false_alarm" if blocking else "clear",
            "by": "reviewers" if blocking else None,
            "findings": [{"id": f["id"], "class": f["class"], "cells": f.get("cells")} for f in blocking],
        }

    def at_place(finding: Mapping[str, Any]) -> bool:
        key = finding.get("key") or {}
        if variant["subject"] and key.get("type") == "subject" and key.get("value") == variant["subject"]:
            return True
        cells = finding.get("cells")
        return bool(cells and variant["cells"] and regions_match(cells, variant["cells"]))

    there = [f for f in findings if at_place(f)]
    exact = [f for f in there if f["class"] in variant["expect"]]
    # A hidden first element is caught by the first-read finding wherever that finding points.
    if not exact and "first-read-miss" in variant["expect"]:
        exact = [f for f in findings if f["class"] == "first-read-miss"]
    hits = exact or there
    state = "caught" if exact else ("near" if there else "missed")
    return {
        **row,
        "state": state,
        "by": "reviewers" if hits else None,
        "findings": [
            {"id": f["id"], "class": f["class"], "severity": f.get("severity"), "cells": f.get("cells")} for f in hits
        ],
    }


def bench_score(project: str | Path, manifest: str | Path) -> tuple[dict[str, Any], int]:
    """Read the round each planted copy was reviewed in and report what was caught.

    A defect is ``caught`` when the measured gate refused the copy, or a finding of an expected
    class sits at its place; ``near`` when some other finding sits there; ``missed`` when the
    round saw nothing there; ``not_run`` when the copy has no merged round. The unchanged copy
    is ``clear`` or a ``false_alarm``.
    """
    root = Path(project).resolve()
    doc = _read(Path(manifest))
    if not isinstance(doc, Mapping) or doc.get("schema") != SCHEMA or not isinstance(doc.get("variants"), list):
        raise ValueError(f"{manifest} is not a bench manifest (schema {SCHEMA}).")
    rows = []
    for variant in doc["variants"]:
        path = root / ".essay" / "reviews" / variant["id"] / "round-01" / "findings.json"
        rows.append(_judge(variant, _read(path) if path.is_file() else None))
    planted = [row for row in rows if row["kind"] != "control"]
    control = next((row for row in rows if row["kind"] == "control"), None)
    count = Counter(row["state"] for row in planted)
    summary = {
        "planted": len(planted),
        "caught": count["caught"],
        "caught_by_gate": sum(row["state"] == "caught" and row["by"] == "gate" for row in planted),
        "caught_by_reviewers": sum(row["state"] == "caught" and row["by"] == "reviewers" for row in planted),
        "near": count["near"],
        "missed": count["missed"],
        "not_run": count["not_run"] + (control is not None and control["state"] == "not_run"),
        "control": control["state"] if control else None,
    }
    ok = not summary["missed"] and not summary["not_run"] and summary["control"] in ("clear", None)
    notes = [
        "A catch here is on defects this tool can draw: hidden or faint text, a hidden object, stray text, a stray "
        "shape. It says nothing about faults of composition or taste.",
    ]
    if doc.get("base", {}).get("clean") is not True:
        notes.append("The base round was not clean, so a finding on a planted copy may be one the base already had.")
    result = {
        "ok": ok,
        "command": "review bench-score",
        "summary": summary,
        "variants": rows,
        "skipped": doc.get("skipped", []),
        "notes": notes,
    }
    return result, 0 if ok else 1
