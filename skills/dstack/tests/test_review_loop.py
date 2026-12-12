"""The review loop: packets for fresh reviewers, and the replies they send back.

Classes here need no Node. ``SPEC`` is hand-written in the shape ``load_spec`` returns for a
drafted and approved project; ``RealSpecShapeTests`` checks that shape against a real draft
when Node and the visual-essay skill are present.
"""

from __future__ import annotations

import copy
import hashlib
import io
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PIL import Image, ImageDraw  # noqa: E402
from test_spec import BRIEF, _approve, _references, requires_essay  # noqa: E402

from dstack_commands import review_packets as rp  # noqa: E402
from dstack_commands.blind import (  # noqa: E402
    BLIND_JUDGE_MODEL_TERMS,
    BLIND_REVIEWER_HISTORY_TERMS,
    blind_lint,
)
from dstack_commands.spec import eye_questions, eye_rule_texts  # noqa: E402

LENS_DIR = Path(__file__).resolve().parents[1] / "scripts" / "dstack_commands" / "review_lenses"
HEAD = "0" * 64
PID = "0123456789ab"
CODE = "K7WM"
HISTORY_LINE = "round 3 of 5, the previous iteration was fixed"


def _token(name: str, raw: str, file: str, *, placeholder: bool = False) -> dict[str, Any]:
    return {"name": name, "raw": raw, "src": "me", "file": file, "placeholder": placeholder}


def _rule(rule: str, check: str, text: str, scope: list[str] | None = None) -> dict[str, Any]:
    files = {"D": "design.md", "A": "aesthetics.md", "T": "taste.md"}
    return {"id": rule, "file": files[rule[0]], "part": "Do", "check": check, "src": "me", "text": text, "scope": scope}


SPEC: dict[str, Any] = {
    "hash": "b64a5162111ce07d",
    "stage": "refine",
    "files": {"design": "approved", "aesthetics": "approved", "taste": "approved"},
    "missing": ["motion"],
    "tokens": [
        _token("essay.brief", BRIEF, "design.md"),
        _token("essay.reader", "a visitor who should come to the shore at 21:40", "design.md"),
        _token("viewport.desktop", "1080x1350", "design.md"),
        _token("scene.S1.direction", "The tide line crosses the poster at the horizon.", "design.md"),
        _token("scene.S1.text", '"TIDE LINE", date; "14 March, 21:40"', "design.md"),
        _token("scene.S1.objects", "wall, floor, dot", "design.md"),
        _token("scene.S1.accent", "dot", "design.md"),
        _token("color.field", "#0b41c2", "aesthetics.md"),
        _token("color.accent", "#fc4109", "aesthetics.md"),
        _token("intent.first", "the tide line across the lower third", "taste.md"),
        _token("intent.broken", "the title sits below the fold line, to make the reader look down", "taste.md"),
        _token("intent.motif", "an orange dot marks low water", "taste.md"),
        _token("intent.outside", "tide tables: one column of times, set flush left", "taste.md"),
        _token("threshold.field.share", "0.66..0.82", "taste.md"),
    ],
    "rules": [
        _rule("D10", "eye", "Show in each still what its stage direction says, and nothing else."),
        _rule("A10", "eye", "Take every fill, line and type colour from `color.*`."),
        _rule("A40", "eye", "Don't introduce a colour that has no token. Add the token first."),
        _rule("A41", "eye", "Keep `color.accent` off the type.", ["S2"]),
        _rule("A70", "spec", "The palette holds at most 4 colour tokens."),
        _rule("T10", "eye", "Make `intent.first` the first thing a viewer notices in each still."),
        _rule("T11", "eye", "Break the rule in `intent.broken` on purpose, and no other."),
        _rule("T12", "eye", "Give the motif in `intent.motif` its job, or leave it out of that still."),
        _rule("T13", "eye", "Apply the one rule that `intent.outside` contributes."),
        _rule("T70", "measure", "The field colour covers `threshold.field.share` of each still."),
    ],
    "diagnostics": [],
}


def _spec(**tokens: str | None) -> dict[str, Any]:
    """A copy of SPEC with token values replaced (``scene_S1_text="..."``) or rows removed (``None``)."""
    spec = copy.deepcopy(SPEC)
    for key, raw in tokens.items():
        name = key.replace("_", ".")
        spec["tokens"] = [t for t in spec["tokens"] if t["name"] != name]
        if raw is not None:
            spec["tokens"].append(_token(name, raw, "design.md"))
    return spec


def _render(size: tuple[int, int] = (400, 500)) -> bytes:
    """A small poster: a blue field, a sand floor, a dark title bar and an orange dot, as PNG bytes."""
    width, height = size
    image = Image.new("RGB", size, "#0b41c2")
    draw = ImageDraw.Draw(image)
    draw.rectangle([0, int(height * 0.77), width, height], fill="#d1c2af")
    draw.rectangle([int(width * 0.1), int(height * 0.1), int(width * 0.6), int(height * 0.16)], fill="#201e1f")
    draw.ellipse([int(width * 0.6), int(height * 0.6), int(width * 0.66), int(height * 0.65)], fill="#fc4109")
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


def _packet(lens: str, **over: Any) -> dict[str, Any]:
    """A packet dict as build_packet returns it, without touching the disk."""
    packet: dict[str, Any] = {
        "pid": PID,
        "lens": lens,
        "instance": "a",
        "view_code": None if lens == "spec-read" else CODE,
        "dir": f"/work/packets/{PID}",
        "rules": ["A10", "A40"] if lens == "brief" else [],
        "required_ids": ["t1", "t2", "t3", "o1", "o2", "o3"] if lens == "brief" else [],
        "intent_keys": list(rp.INTENT_KEYS) if lens == "brief" else [],
        "files": dict.fromkeys(rp.LENS_FILES[lens], "0" * 64),
    }
    if lens == "spec-read":
        packet["brief_words"] = "A poster for a coastal"
    return {**packet, **over}


def _opened(packet: dict[str, Any]) -> list[str]:
    return [name for name in packet["files"] if name != "prompt.md"]


def _cold_reply(packet: dict[str, Any], /, **over: Any) -> dict[str, Any]:
    reply = {
        "packet": packet["pid"],
        "view_code": packet["view_code"],
        "opened": _opened(packet),
        "gist": "This is a poster for a night field study on a coast.",
        "first": {"name": "white tide line", "cells": "A5:H5"},
        "thumb_text": ["TIDE LINE"],
        "order": [{"name": "title", "cells": "B2:G3"}, {"name": "date line", "cells": "B7:E7"}],
        "audience": "people who might attend",
        "action": "note the date and come",
        "text": [{"string": "TIDE LINE", "cells": "B2:G3"}, {"string": "14 March, 21:40", "cells": "B7:E7"}],
        "unreadable": [{"cells": "F8:H8", "reason": "too_small"}],
        "things": [{"name": "horizontal white band", "cells": "A5:H5", "job": "identifies_subject"}],
        "unknown": [],
    }
    return {**reply, **over}


def _structure_reply(packet: dict[str, Any], /, **over: Any) -> dict[str, Any]:
    reply = {
        "packet": packet["pid"],
        "view_code": packet["view_code"],
        "opened": _opened(packet),
        "thumb_first": {"name": "title", "cells": "B2:G3"},
        "ranks": [
            {"rank": 1, "name": "title", "cells": "B2:G3"},
            {"rank": 2, "name": "tide line", "cells": "A5:H5"},
            {"rank": 3, "name": "date line", "cells": "B7:E7"},
        ],
        "ties": [],
        "touches": [{"a": "date line", "b": "frame", "cells": "B8", "both_text": "no"}],
        "type": {
            "faces": 2,
            "weights": 2,
            "sizes": [{"sample": "TIDE", "cells": "B2:G3"}, {"sample": "March", "cells": "B7:E7"}],
            "longest_line_chars": 15,
            "longest_line_start": "14 March, 21:40",
        },
        "emphasis": [{"name": "title", "cells": "B2:G3", "devices": ["size", "weight", "capitals"]}],
        "effects": {"shadows": 0, "glows": 0, "gradients": 1, "outlines": 0, "rounded_boxes": 0, "badges": 0},
    }
    return {**reply, **over}


def _brief_reply(packet: dict[str, Any], /, **over: Any) -> dict[str, Any]:
    reply = {
        "packet": packet["pid"],
        "view_code": packet["view_code"],
        "opened": _opened(packet),
        "first_element": {"cells": "A5:H5"},
        "broken": {"declared": "B6:G6", "others": [{"what": "dot cut by the frame", "cells": "H6"}]},
        "motif": [{"cells": "F5", "job": "marks low water on the line"}],
        "outside": {"cells": "B7:C8", "what": "one flush-left column of times"},
        "required": dict.fromkeys(packet["required_ids"], "B2:G3"),
        "extra": [{"name": "small star", "cells": "H1", "kind": "ornament"}],
        "swap": [{"name": "tide line", "cells": "A5:H5"}],
        "rules": {rule: {"cells": "none_found", "what": ""} for rule in packet["rules"]},
    }
    reply = {key: value for key, value in reply.items() if key not in _left_out(packet)}
    return {**reply, **over}


def _left_out(packet: dict[str, Any]) -> set[str]:
    return {rp.INTENT_REPLY_KEYS[key] for key in rp.INTENT_KEYS if key not in packet["intent_keys"]}


def _spec_read_reply(packet: dict[str, Any], /, **over: Any) -> dict[str, Any]:
    reply = {
        "packet": packet["pid"],
        "brief_words": packet["brief_words"],
        "gist": "The files call for a poster that shows a tide line at night.",
        "first": {"name": "the tide line", "cells": "A6:H6"},
        "text": ["TIDE LINE", "14 March, 21:40"],
        "objects": [{"name": "wall", "cells": "A1:H6"}, {"name": "dot", "cells": "spec does not say"}],
        "colours": {
            "ground": {"token": "color.ground", "applied_to": "the floor"},
            "ink": {"token": "color.ink", "applied_to": "the type"},
            "accent": {"token": "spec does not say", "applied_to": ""},
        },
        "type": {"faces": "spec does not say", "sizes": 2},
        "undecided": ["the typeface", "where the title sits"],
    }
    return {**reply, **over}


REPLIES = {"cold": _cold_reply, "structure": _structure_reply, "brief": _brief_reply, "spec-read": _spec_read_reply}


def _check(lens: str, reply: Any, packet: dict[str, Any] | None = None) -> dict[str, Any]:
    packet = packet or _packet(lens)
    text = reply if isinstance(reply, (str, bytes)) or reply is None else json.dumps(reply)
    return rp.check_reply(lens, text, packet)


def _last_json_block(text: str) -> Any:
    return json.loads(re.findall(r"```json\n(.*?)\n```", text, flags=re.S)[-1])


def _fits(schema: dict[str, Any], value: Any) -> bool:
    """Whether a value satisfies the small part of JSON Schema that reply_schema uses."""
    kinds = {"object": dict, "array": list, "string": str, "integer": int}
    wanted = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
    if not any(isinstance(value, kinds[kind]) and not isinstance(value, bool) for kind in wanted):
        return False
    if "enum" in schema and value not in schema["enum"]:
        return False
    if isinstance(value, str) and "pattern" in schema and not re.search(schema["pattern"], value):
        return False
    if isinstance(value, list):
        return all(_fits(schema["items"], entry) for entry in value)
    if isinstance(value, dict):
        if any(key not in value for key in schema["required"]):
            return False
        return all(_fits(child, value[key]) for key, child in schema["properties"].items() if key in value)
    return True


class _TempFolder(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.project = self.tmp / "project"
        self.project.mkdir()
        (self.project / "aesthetics.md").write_text("# aesthetics.md\n", encoding="utf-8")
        (self.project / "design.md").write_text("# design.md\n", encoding="utf-8")
        (self.project / "taste.md").write_text(
            "# taste.md\n\n## Notes\n\n- override: accent_cap -> duotone_balance [35%..45%]\n- plain note\n",
            encoding="utf-8",
        )
        self.root = self.tmp / "packets"
        self.render = _render()

    def build(self, lens: str, instance: str = "a", *, spec: dict[str, Any] | None = None) -> dict[str, Any]:
        if lens == "spec-read":
            pid, code = rp.spec_read_packet_id(SPEC["hash"], instance), None
        else:
            pid, code = rp.packet_id(HEAD, lens, instance), rp.view_code(HEAD, lens, instance)
        return rp.build_packet(
            self.root,
            lens=lens,
            instance=instance,
            pid=pid,
            view_code=code,
            render=None if lens == "spec-read" else self.render,
            spec=spec or SPEC,
            scene="S1",
            project=self.project,
        )


class ReviewPacketUnitTests(_TempFolder):
    """A. Cells, images, ids, spec text, packets and the reviewer lint."""

    def test_parse_cells_accepts_single_and_range_rejects_reversed(self) -> None:
        self.assertEqual(rp.parse_cells("C2"), (2, 1, 2, 1))
        self.assertEqual(rp.parse_cells("C2:E4"), (2, 1, 4, 3))
        self.assertEqual(rp.parse_cells("A1:H8"), (0, 0, 7, 7))
        self.assertEqual(rp.parse_cells("C2:C2"), (2, 1, 2, 1))
        for bad in ("E4:C2", "C4:E2", "E2:C4", "I1", "A9", "A0", "c2", "C2:", "C2-E4", "C2:E4:G6", "C2\n", " C2", ""):
            with self.assertRaises(ValueError, msg=bad):
                rp.parse_cells(bad)
        for bad in (None, 12, ["C2"], {"cells": "C2"}):
            with self.assertRaises(ValueError, msg=repr(bad)):
                rp.parse_cells(bad)
        self.assertEqual(rp.format_cells(2, 1, 4, 3), "C2:E4")
        self.assertEqual(rp.format_cells(2, 1, 2, 1), "C2")
        self.assertEqual((rp.cells_count("C2"), rp.cells_count("C2:E4"), rp.cells_count("A1:H8")), (1, 9, 64))
        self.assertEqual(rp.cells_centre("C2:E4"), (3.5, 2.5))
        self.assertEqual(rp.cells_centre("A1"), (0.5, 0.5))
        self.assertTrue(re.fullmatch(rp.CELLS_PATTERN, "C2:E4"))

    def test_regions_match_when_either_contains_centre(self) -> None:
        self.assertTrue(rp.regions_match("C2:E4", "D3"))
        self.assertTrue(rp.regions_match("D3", "C2:E4"))
        self.assertTrue(rp.regions_match("B2:C2", "C2:D2"))  # each centre lies on the other's edge
        self.assertFalse(rp.regions_match("B2", "C2"))
        self.assertFalse(rp.regions_match("A1", "H8"))
        self.assertFalse(rp.regions_match("B2:C2", "D2:E2"))
        # A reader may point at one cell inside a large element: the first read is not guarded.
        self.assertTrue(rp.regions_match("A1:H8", "D4"))

    def test_size_guard_stops_a_large_region_matching_everything(self) -> None:
        self.assertFalse(rp.regions_match("A1:H8", "D4", size_guard=True))
        self.assertTrue(rp.regions_match("C2:D3", "C2", size_guard=True))  # 4 cells against 1
        self.assertTrue(rp.regions_match("C2:E3", "C2"))
        self.assertFalse(rp.regions_match("C2:E3", "C2", size_guard=True))  # 6 cells against 1
        self.assertFalse(rp.regions_match("A1", "H8", size_guard=True))

    def test_box_to_cells_covers_changed_box(self) -> None:
        self.assertEqual(rp.box_to_cells([100, 125, 300, 375], 800, 1000), "B2:C3")
        self.assertEqual(rp.box_to_cells([0, 0, 800, 1000], 800, 1000), "A1:H8")
        self.assertEqual(rp.box_to_cells([799, 999, 800, 1000], 800, 1000), "H8")
        self.assertEqual(rp.box_to_cells([101, 126, 301, 376], 800, 1000), "B2:D4")  # one pixel into the next cell
        self.assertEqual(rp.box_to_cells([-50, -50, 5000, 20], 800, 1000), "A1:H1")
        self.assertEqual(rp.cells_to_box("B2:C3", 800, 1000), (100, 125, 300, 375))
        self.assertEqual(rp.cells_to_box("A1:H8", 801, 999), (0, 0, 801, 999))
        for size in ((1080, 1350), (801, 999), (9, 13)):
            for cells in ("A1", "H8", "C2:E4", "A1:H8", "D7:D8"):
                self.assertEqual(rp.box_to_cells(rp.cells_to_box(cells, *size), *size), cells, (cells, size))
        x0, y0, x1, y1 = rp.cells_to_box("H8", 5, 3)
        self.assertTrue(0 <= x0 < x1 <= 5 and 0 <= y0 < y1 <= 3)
        for bad in ([1, 2, 3], "1,2,3,4", [1, 2, 3, "4"], None, [1, 2, 3, float("nan")]):
            with self.assertRaises(ValueError, msg=repr(bad)):
                rp.box_to_cells(bad, 800, 1000)
        with self.assertRaises(ValueError):
            rp.box_to_cells([0, 0, 1, 1], 0, 10)

    def test_cluster_counts_distinct_readers(self) -> None:
        items = [
            {"reader": "a", "cells": "C2:D3", "reason": "too_small"},
            {"reader": "a", "cells": "C3", "reason": "garbled"},
            {"reader": "b", "cells": "C2:D2", "reason": "too_small"},
            {"reader": "c", "cells": "G7", "reason": "cut_off"},
            {"reader": "c", "cells": "A1:H8", "reason": "low_contrast"},
        ]
        groups = rp.cluster(items)
        self.assertEqual([g["cells"] for g in groups], ["C2:D3", "G7", "A1:H8"])
        self.assertEqual([g["witnesses"] for g in groups], [2, 1, 1])
        self.assertEqual(groups[0]["readers"], ["a", "b"])
        self.assertEqual([m["reason"] for m in groups[0]["members"]], ["too_small", "garbled", "too_small"])
        self.assertEqual(rp.cluster([]), [])
        for bad in ([{"cells": "C2"}], [{"reader": "a", "cells": "Z9"}], [{"reader": "a"}], ["C2"], "C2", None):
            with self.assertRaises(ValueError, msg=repr(bad)):
                rp.cluster(bad)

    def test_grid_png_size_and_code_strip(self) -> None:
        for size, margin in (((400, 500), 48), ((4000, 2000), 100), ((60, 30), 48)):
            grid = Image.open(io.BytesIO(rp.make_grid(_render(size), CODE)))
            self.assertEqual(grid.size, (size[0] + margin, size[1] + 2 * margin), size)
        render = Image.open(io.BytesIO(self.render)).convert("RGB")
        grid = Image.open(io.BytesIO(rp.make_grid(self.render, CODE))).convert("RGB")
        self.assertFalse(grid.info)
        width, height = render.size
        # The render sits at (M, M): the middle of every cell still shows the render's own pixel.
        for col in range(8):
            for row in range(8):
                x, y = int((col + 0.5) * width / 8), int((row + 0.5) * height / 8)
                self.assertEqual(grid.getpixel((48 + x, 48 + y)), render.getpixel((x, y)), (col, row))
        strip = (0, 48 + height, grid.width, grid.height)
        self.assertLess(grid.crop(strip).convert("L").getextrema()[0], 64, "the code is drawn in the bottom margin")
        self.assertLess(grid.crop((48, 0, grid.width, 48)).convert("L").getextrema()[0], 64, "column letters")
        self.assertLess(grid.crop((0, 48, 48, 48 + height)).convert("L").getextrema()[0], 64, "row numbers")
        other = Image.open(io.BytesIO(rp.make_grid(self.render, "ACDE"))).convert("RGB")
        self.assertNotEqual(grid.crop(strip).tobytes(), other.crop(strip).tobytes())
        above = (0, 0, grid.width, 48 + height)
        self.assertEqual(grid.crop(above).tobytes(), other.crop(above).tobytes(), "only the code differs")
        self.assertEqual(rp.make_grid(self.render, CODE), rp.make_grid(self.render, CODE))
        for bad in ("K7W", "k7wm", "K7WB", None):
            with self.assertRaises(ValueError, msg=repr(bad)):
                rp.make_grid(self.render, bad)
        for bad in (b"", b"not an image", "render.png", None):
            with self.assertRaises(ValueError, msg=repr(bad)):
                rp.make_grid(bad, CODE)

    def test_thumb_long_edge_240_and_never_enlarged(self) -> None:
        for size, expected in (((1080, 1350), (192, 240)), ((2000, 500), (240, 60)), ((100, 80), (100, 80))):
            thumb = Image.open(io.BytesIO(rp.make_thumb(_render(size))))
            self.assertEqual(thumb.size, expected)
            self.assertEqual(thumb.format, "PNG")
            self.assertFalse(thumb.info)
        self.assertEqual(rp.make_thumb(self.render), rp.make_thumb(self.render))
        with self.assertRaises(ValueError):
            rp.make_thumb(b"not an image")

    def test_view_code_and_pid_are_deterministic_for_one_log_head(self) -> None:
        canonical = json.dumps(["packet", HEAD, "cold", "a"], ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        self.assertEqual(rp.packet_id(HEAD, "cold", "a"), hashlib.sha256(canonical.encode()).hexdigest()[:12])
        digest = hashlib.sha256(canonical.replace("packet", "view").encode()).digest()
        self.assertEqual(rp.view_code(HEAD, "cold", "a"), "".join(rp.VIEW_CODE_ALPHABET[b % 24] for b in digest[:4]))
        self.assertEqual(len(rp.VIEW_CODE_ALPHABET), 24)

        pids = [rp.packet_id(HEAD, lens, instance) for lens, instance in rp.ROUND_PACKETS]
        codes = [rp.view_code(HEAD, lens, instance) for lens, instance in rp.ROUND_PACKETS]
        self.assertEqual(pids, [rp.packet_id(HEAD, lens, instance) for lens, instance in rp.ROUND_PACKETS])
        self.assertEqual(len(set(pids)), 5)
        for pid, code in zip(pids, codes):
            self.assertRegex(pid, r"^[0-9a-f]{12}$")
            self.assertRegex(code, rf"^[{rp.VIEW_CODE_ALPHABET}]{{4}}$")
        other_head = "1" * 64
        self.assertNotEqual(rp.packet_id(other_head, "cold", "a"), pids[0])
        self.assertNotEqual(
            rp.view_code(other_head, "cold", "a") + rp.view_code(other_head, "cold", "b"), codes[0] + codes[1]
        )
        self.assertRegex(rp.spec_read_packet_id(SPEC["hash"], "a"), r"^[0-9a-f]{12}$")
        self.assertNotEqual(rp.spec_read_packet_id(SPEC["hash"], "a"), rp.spec_read_packet_id(SPEC["hash"], "b"))
        with self.assertRaises(ValueError):
            rp.packet_id("", "cold", "a")

    def test_scene_requirements_splits_quoted_literals_roles_objects(self) -> None:
        needs = rp.scene_requirements(SPEC, "S1")
        self.assertEqual(needs["literals"], ["TIDE LINE", "14 March, 21:40"])
        self.assertEqual(
            needs["text"],
            [
                {"id": "t1", "kind": "literal", "value": "TIDE LINE"},
                {"id": "t2", "kind": "literal", "value": "14 March, 21:40"},
                {"id": "t3", "kind": "role", "value": "date"},
            ],
        )
        self.assertEqual([o["value"] for o in needs["objects"]], ["wall", "floor", "dot"])
        self.assertEqual(needs["ids"], ["t1", "t2", "t3", "o1", "o2", "o3"])
        self.assertEqual(needs["direction"], "The tide line crosses the poster at the horizon.")
        self.assertEqual(rp.required_words(needs["literals"]), ["tide", "line", "march"])
        self.assertEqual(rp.scene_ids(SPEC), ["S1"])

        roles_only = rp.scene_requirements(_spec(scene_S1_text="title, date"), "S1")
        self.assertEqual((roles_only["literals"], [t["kind"] for t in roles_only["text"]]), ([], ["role", "role"]))
        curly = rp.scene_requirements(_spec(scene_S1_text="\u201cTIDE LINE\u201d; title"), "S1")
        self.assertEqual((curly["literals"], curly["ids"][:2]), (["TIDE LINE"], ["t1", "t2"]))
        draft = copy.deepcopy(SPEC)
        for token in draft["tokens"]:
            if token["name"].startswith("scene."):
                token.update(raw="<the words set in type>", placeholder=True)
        self.assertEqual(rp.scene_requirements(draft, "S1")["ids"], [])
        self.assertIsNone(rp.scene_requirements(draft, "S1")["direction"])
        with self.assertRaisesRegex(ValueError, "S9.*not in design.md.*S1"):
            rp.scene_requirements(SPEC, "S9")

    def test_reviewer_lint_flags_history_terms(self) -> None:
        result = blind_lint(text=HISTORY_LINE, mode="reviewer")
        self.assertFalse(result["ok"])
        self.assertEqual(result["mode"], "reviewer")
        self.assertEqual({leak["kind"] for leak in result["leaks"]}, {"history_leak"})
        self.assertEqual(set(result["leaks"][0]["matches"]), {"round", "previous", "iteration", "fixed"})
        for term in BLIND_REVIEWER_HISTORY_TERMS:
            self.assertFalse(blind_lint(text=f"Look at the {term} now.", mode="reviewer")["ok"], term)
        model = blind_lint(text=f"Drawn with {BLIND_JUDGE_MODEL_TERMS[0]}.", mode="reviewer")
        self.assertEqual([leak["kind"] for leak in model["leaks"]], ["model_name_leak"])
        self.assertTrue(blind_lint(text="Count the rounded_boxes and the surrounding shapes.", mode="reviewer")["ok"])
        extra = blind_lint(text="A poster about the tide.", mode="reviewer", forbidden_terms=["tide"])
        self.assertEqual([leak["kind"] for leak in extra["leaks"]], ["forbidden_term"])

    def test_reviewer_lint_passes_every_lens_template(self) -> None:
        self.assertEqual(
            sorted(p.name for p in LENS_DIR.iterdir()),
            ["brief.md", "cold.md", "shared.md", "spec-read.md", "structure.md"],
        )
        for name in ("shared", "cold", "structure", "brief", "spec-read"):
            result = blind_lint(text=rp.lens_text(name), mode="reviewer")
            self.assertTrue(result["ok"], (name, result["leaks"]))
        for lens in rp.LENSES:
            prompt = rp.build_prompt(lens, f"/work/packets/{PID}", PID, rules=["A40"], required_ids=["t1", "o1"])
            result = blind_lint(text=prompt, mode="reviewer")
            self.assertTrue(result["ok"], (lens, result["leaks"]))
            self.assertIn(f"Folder: /work/packets/{PID}\n", prompt)
            self.assertIn(f'Put "{PID}" into "packet"', prompt)
            self.assertIn("Files: " + ", ".join(n for n in rp.LENS_FILES[lens] if n != "prompt.md") + "\n", prompt)
            self.assertNotRegex(prompt, r"\{(folder|packet|files|shape|n|if \w+)\}")
        with self.assertRaises(ValueError):
            rp.lens_text("../blind")

    def test_reviewer_lint_does_not_change_candidate_or_judge_modes(self) -> None:
        self.assertTrue(blind_lint(text=HISTORY_LINE, mode="candidate")["ok"])
        self.assertTrue(blind_lint(text=HISTORY_LINE, mode="judge")["ok"])
        words = "The judge will test a specific baseline."
        kinds = {
            mode: {leak["kind"] for leak in blind_lint(text=words, mode=mode)["leaks"]}
            for mode in ("candidate", "judge", "reviewer")
        }
        self.assertEqual(kinds["candidate"], {"meta_eval_term"})
        self.assertEqual(kinds["judge"], {"variant_label_leak"})
        self.assertEqual(kinds["reviewer"], {"history_leak"})
        matches = {
            mode: blind_lint(text=words, mode=mode)["leaks"][0]["matches"]
            for mode in ("candidate", "judge", "reviewer")
        }
        self.assertEqual(
            matches, {"candidate": ["judge", "test"], "judge": ["specific", "baseline"], "reviewer": ["baseline"]}
        )
        self.assertEqual(blind_lint(text=words)["mode"], "candidate")
        with self.assertRaisesRegex(ValueError, "'candidate', 'judge' or 'reviewer'"):
            blind_lint(text=words, mode="author")

    def test_packet_path_with_title_word_is_a_leak(self) -> None:
        words = rp.required_words(rp.scene_requirements(SPEC, "S1")["literals"])
        result = rp.lint_packet_path("/work/tide-line-poster/.essay/reviews/main/packets", words)
        self.assertFalse(result["ok"])
        self.assertEqual(
            [(leak["kind"], leak["term"]) for leak in result["leaks"]],
            [("required_text", "tide"), ("required_text", "line")],
        )
        self.assertTrue(result["error"].startswith("PACKET_LEAK: "))
        self.assertIn('"tide"', result["error"])
        self.assertIn(
            "Rerun with --packet-root <a folder outside the project whose path does not contain that word>",
            result["error"],
        )
        self.assertTrue(rp.lint_packet_path("/work/tide-line-poster/.essay/reviews/main/packets")["ok"])
        self.assertTrue(rp.lint_packet_path("/work/poster/.essay/reviews/main/packets", words)["ok"])

        named = rp.lint_packet_path(f"/home/{BLIND_JUDGE_MODEL_TERMS[0]}/poster/packets", words)
        self.assertEqual([leak["kind"] for leak in named["leaks"]], ["model_name"])
        self.assertIn("--packet-root", named["error"])
        with self.assertRaises(ValueError):
            rp.lint_packet_path("/work/poster", "tide")

    def test_history_word_in_the_users_folder_is_a_warning_not_a_leak(self) -> None:
        result = rp.lint_packet_path("/work/loop-tests/round-2/.essay/reviews/main/packets", ["tide"])
        self.assertTrue(result["ok"])
        self.assertIsNone(result["error"])
        self.assertEqual(result["leaks"], [])
        self.assertEqual(len(result["warnings"]), 2)
        self.assertIn('"loop"', result["warnings"][0])
        self.assertIn("--packet-root", result["warnings"][0])
        self.assertEqual(rp.lint_packet_path("/work/poster/.essay/reviews/main/packets")["warnings"], [])

    def test_folder_and_file_names_dstack_creates_pass_the_reviewer_lint(self) -> None:
        names = [*rp.PACKET_PATH_WORDS, "main", PID, *{name for files in rp.LENS_FILES.values() for name in files}]
        result = blind_lint(text="/" + "/".join(names), mode="reviewer")
        self.assertTrue(result["ok"], result["leaks"])
        for lens, instance in rp.ROUND_PACKETS:
            packet = self.build(lens, instance)
            folder = Path(packet["dir"])
            self.assertEqual((folder.parent, folder.name), (self.root, packet["pid"]))
            prompt_leaks = [
                leak for leak in rp.lint_packet(packet, ["tide", "line"])["leaks"] if leak["where"] == "prompt"
            ]
            self.assertEqual(prompt_leaks, [])
            for name in packet["files"]:
                self.assertNotRegex(name, r"\d")  # no round number and no lens index in a file name

    def test_lint_packet_reports_a_history_word_in_the_prompt(self) -> None:
        packet = self.build("cold")
        prompt = Path(packet["dir"]) / "prompt.md"
        prompt.write_text(prompt.read_text(encoding="utf-8") + "\nThis is round 2.\n", encoding="utf-8")
        result = rp.lint_packet(packet)
        self.assertFalse(result["ok"])
        self.assertEqual(
            [(leak["where"], leak["kind"], leak["term"]) for leak in result["leaks"]][:1],
            [("prompt", "history", "round")],
        )
        self.assertTrue(result["error"].startswith('PACKET_LEAK: the reviewer prompt contains "round"'))
        self.assertIn("report it", result["error"])

    def test_lint_packet_checks_the_path_by_the_path_rule(self) -> None:
        self.root = self.tmp / "loop-tests" / "packets"
        packet = self.build("cold")
        result = rp.lint_packet(packet)
        self.assertEqual([leak for leak in result["leaks"] if leak["where"] == "prompt"], [])
        self.assertTrue(any('"loop"' in warning for warning in result["warnings"]))
        self.root = self.tmp / "tide-poster" / "packets"
        leak = rp.lint_packet(self.build("cold"), ["tide"])
        self.assertFalse(leak["ok"])
        self.assertIn(
            ("path", "required_text", "tide"),
            [(entry["where"], entry["kind"], entry["term"]) for entry in leak["leaks"]],
        )
        self.assertIn("--packet-root", leak["error"])

    def test_build_packet_writes_exactly_the_files_of_its_lens(self) -> None:
        packets = [self.build(lens, instance) for lens, instance in rp.ROUND_PACKETS]
        packets += [self.build("spec-read", instance) for instance in rp.SPEC_READ_INSTANCES]
        self.assertEqual(len({p["pid"] for p in packets}), 7)
        for packet in packets:
            lens, folder = packet["lens"], Path(packet["dir"])
            self.assertTrue(folder.is_absolute())
            self.assertEqual(sorted(p.name for p in folder.iterdir()), sorted(rp.LENS_FILES[lens]))
            self.assertEqual(list(packet["files"]), list(rp.LENS_FILES[lens]))
            for name, digest in packet["files"].items():
                self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), digest, name)
            prompt = (folder / "prompt.md").read_text(encoding="utf-8")
            self.assertIn(f"Folder: {folder}\n", prompt)
            self.assertIn(f'"{packet["pid"]}"', prompt)
            self.assertEqual(rp.packet_folder_problems(packet), [])
            json.dumps(packet)
            if lens == "spec-read":
                self.assertIsNone(packet["view_code"])
                self.assertEqual(packet["brief_words"], "A poster for a coastal")
                self.assertEqual((folder / "taste.md").read_bytes(), (self.project / "taste.md").read_bytes())
                self.assertNotIn("grid.png", prompt)
            else:
                self.assertEqual((folder / "render.png").read_bytes(), self.render)
                self.assertNotIn(packet["view_code"], prompt)
                self.assertEqual((folder / "grid.png").read_bytes(), rp.make_grid(self.render, packet["view_code"]))
        cold_a, cold_b, _, structure, brief = packets[:5]
        self.assertEqual(cold_a["files"]["thumb.png"], cold_b["files"]["thumb.png"])
        self.assertNotEqual(cold_a["files"]["grid.png"], cold_b["files"]["grid.png"])
        self.assertEqual((cold_a["rules"], cold_a["required_ids"], cold_a["intent_keys"]), ([], [], []))
        self.assertEqual(brief["rules"], ["A10", "A40"])
        self.assertEqual(brief["required_ids"], ["t1", "t2", "t3", "o1", "o2", "o3"])
        self.assertEqual(brief["intent_keys"], ["first", "broken", "motif", "outside"])
        self.assertEqual((Path(brief["dir"]) / "brief.md").read_text(encoding="utf-8"), rp.build_brief_md(SPEC, "S1"))
        self.assertEqual(
            (Path(structure["dir"]) / "declared.md").read_text(encoding="utf-8"),
            rp.build_declared_md(SPEC, self.project),
        )
        again = self.build("brief")
        self.assertEqual(again, brief)

    def test_build_packet_overwrites_its_own_files_and_refuses_a_stray_one(self) -> None:
        packet = self.build("cold")
        folder = Path(packet["dir"])
        (folder / "grid.png").write_bytes(b"old")
        (folder / ".DS_Store").write_bytes(b"\x00")
        self.assertEqual(self.build("cold"), packet)
        self.assertEqual(rp.packet_folder_problems(packet), [])
        (folder / "notes.txt").write_text("the title should be bigger", encoding="utf-8")
        (folder / "prompt.md").write_text("changed", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "notes.txt"):
            self.build("cold")
        self.assertEqual((folder / "prompt.md").read_text(encoding="utf-8"), "changed", "a refusal writes nothing")

    def test_build_packet_names_what_is_missing(self) -> None:
        pid = rp.packet_id(HEAD, "brief", "a")
        for missing in ("render", "spec", "scene", "view_code"):
            given = {"render": self.render, "spec": SPEC, "scene": "S1", "view_code": CODE}
            given.pop(missing)
            with self.assertRaises(ValueError, msg=missing):
                rp.build_packet(self.root, lens="brief", instance="a", pid=pid, **given)
        with self.assertRaisesRegex(ValueError, "S9"):
            rp.build_packet(
                self.root,
                lens="brief",
                instance="a",
                pid=pid,
                view_code=CODE,
                render=self.render,
                spec=SPEC,
                scene="S9",
            )
        for bad in (
            {"lens": "taste"},
            {"pid": "round-01"},
            {"instance": "1"},
            {"render": "poster.png"},
            {"render": b"junk"},
        ):
            given = {"lens": "cold", "instance": "a", "pid": pid, "view_code": CODE, "render": self.render, **bad}
            with self.assertRaises(ValueError, msg=repr(bad)):
                rp.build_packet(self.root, **given)
        (self.project / "taste.md").unlink()
        with self.assertRaisesRegex(FileNotFoundError, "taste.md"):
            self.build("spec-read")
        self.assertFalse(self.root.exists(), "nothing is written when a packet cannot be built")

    def test_packet_folder_check_ignores_system_files_and_names_extra_or_changed_files(self) -> None:
        packet = self.build("structure")
        folder = Path(packet["dir"])
        rp.check_packet_folder(packet)
        (folder / ".DS_Store").write_bytes(b"\x00")
        (folder / "Thumbs.db").write_bytes(b"\x00")
        rp.check_packet_folder(packet)

        (folder / "hint.md").write_text("look at the title", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, r"hint\.md.*Remove it and run `review merge` again"):
            rp.check_packet_folder(packet)
        (folder / "hint.md").unlink()

        (folder / "declared.md").write_text("nothing is declared", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, r"declared\.md changed.*`review pack` with the same render"):
            rp.check_packet_folder(packet)
        (folder / "grid.png").unlink()
        self.assertEqual(
            [(p["file"], p["problem"]) for p in rp.packet_folder_problems(packet)],
            [("declared.md", "changed"), ("grid.png", "missing")],
        )
        shutil.rmtree(folder)
        self.assertEqual([p["problem"] for p in rp.packet_folder_problems(packet)], ["missing"])
        for bad in ({}, {**packet, "files": {"prompt.md": "0"}}, {**packet, "pid": "../x"}, {**packet, "dir": 3}, None):
            with self.assertRaises(ValueError, msg=repr(bad)):
                rp.check_packet_folder(bad)

    def test_remove_packet_deletes_only_the_packet_files(self) -> None:
        packet = self.build("cold")
        folder = Path(packet["dir"])
        (folder / ".DS_Store").write_bytes(b"\x00")
        rp.remove_packet(packet)
        self.assertFalse(folder.exists())
        rp.remove_packet(packet)

        packet = self.build("cold")
        (folder / "keep.txt").write_text("mine", encoding="utf-8")
        rp.remove_packet(packet)
        self.assertEqual([p.name for p in folder.iterdir()], ["keep.txt"])

    def test_brief_md_holds_the_request_one_scene_the_intent_and_the_project_rules(self) -> None:
        expected = "\n".join(
            [
                "# Brief",
                f"request: {BRIEF}",
                "",
                "## Scene S1",
                "direction: The tide line crosses the poster at the horizon.",
                "required text:",
                '- t1 "TIDE LINE"',
                '- t2 "14 March, 21:40"',
                "- t3 role: date",
                "required objects:",
                "- o1 wall",
                "- o2 floor",
                "- o3 dot",
                "",
                "## Intent",
                "- intent.first: the tide line across the lower third",
                "- intent.broken: the title sits below the fold line, to make the reader look down",
                "- intent.motif: an orange dot marks low water",
                "- intent.outside: tide tables: one column of times, set flush left",
                "",
                "## Project rules",
                "- A10: Take every fill, line and type colour from `color.*`.",
                "- A40: Don't introduce a colour that has no token. Add the token first.",
                "",
            ]
        )
        self.assertEqual(rp.build_brief_md(SPEC, "S1"), expected)
        text = rp.build_brief_md(SPEC, "S1")
        for hidden in ("a visitor who should come", "0.66..0.82", "#0b41c2", "D10", "T10", "T70", "A70", "A41"):
            self.assertNotIn(hidden, text)
        self.assertEqual(rp.project_rules(SPEC, "S1"), {k: eye_rule_texts(SPEC)[k] for k in ("A10", "A40")})
        self.assertEqual(list(rp.project_rules(_spec(scene_S2_text="x"), "S2")), ["A10", "A40", "A41"])
        self.assertIn(
            "- A41: Keep color.accent (#fc4109) off the type.", rp.build_brief_md(_spec(scene_S2_text="x"), "S2")
        )
        self.assertEqual(rp.intent_rules(SPEC), {"first": "T10", "broken": "T11", "motif": "T12", "outside": "T13"})

        bare = rp.build_brief_md(_spec(scene_S1_text=None, scene_S1_objects=None, intent_motif=None), "S1")
        self.assertIn("required text:\n- none\nrequired objects:\n- none\n", bare)
        self.assertNotIn("intent.motif", bare)

    def test_a_missing_intent_row_leaves_its_question_and_key_out(self) -> None:
        spec = _spec(intent_motif=None, intent_outside=None)
        self.assertEqual(rp.intent_keys(spec), ["first", "broken"])
        packet = self.build("brief", spec=spec)
        self.assertEqual(packet["intent_keys"], ["first", "broken"])
        prompt = (Path(packet["dir"]) / "prompt.md").read_text(encoding="utf-8")
        self.assertNotIn("`motif`", prompt)
        self.assertNotIn("`outside`", prompt)
        self.assertEqual(
            re.findall(r"^(\d+)\. `(\w+)`", prompt, flags=re.M),
            [
                (str(i), key)
                for i, key in enumerate(("first_element", "broken", "required", "extra", "swap", "rules"), start=1)
            ],
        )
        shape = _last_json_block(prompt)
        self.assertEqual(shape, rp.reply_shape("brief", packet))
        self.assertNotIn("motif", shape)
        self.assertNotIn("outside", shape)
        self.assertEqual(_check("brief", _brief_reply(packet), packet)["status"], "completed")
        self.assertEqual(_check("brief", {**_brief_reply(packet), "motif": []}, packet)["ignored_keys"], ["motif"])

    def test_declared_md_lists_the_declared_break_and_the_override_lines(self) -> None:
        text = rp.build_declared_md(SPEC, self.project)
        self.assertIn("- intent.broken: the title sits below the fold line, to make the reader look down\n", text)
        self.assertIn("- override: accent_cap -> duotone_balance [35%..45%]\n", text)
        self.assertNotIn("plain note", text)
        none = rp.build_declared_md(_spec(intent_broken=None), self.tmp / "no-project")
        self.assertIn("- none declared\n", none)
        self.assertNotIn("override", none)

    def test_lens_files_keep_their_pinned_phrases(self) -> None:
        shared, brief = rp.lens_text("shared"), rp.lens_text("brief")
        self.assertIn("Do not say whether it is good.", shared)
        self.assertIn("A tool measures the cells you name.", shared)
        self.assertIn("Do not say whether it is seen first.", brief)
        self.assertIn("You have no history with it and you did not make it.", shared)
        self.assertIn(
            "Do not report those departures under `ties` or `touches`.", rp.lens_text("structure").splitlines()[0]
        )
        self.assertIn("write `spec does not say`. Do not guess.", rp.lens_text("spec-read"))
        for word in (*rp.UNREADABLE_REASONS, *rp.THING_JOBS):
            self.assertIn(f"`{word}`", rp.lens_text("cold"))
        for word in (*rp.EMPHASIS_DEVICES, *rp.EFFECTS):
            self.assertIn(f"`{word}`", rp.lens_text("structure"))
        for word in (*rp.EXTRA_KINDS, rp.ABSENT, rp.NOT_VISIBLE, rp.NONE_FOUND, rp.NO_JOB):
            self.assertIn(f"`{word}`", brief)

    def test_printed_reply_shapes_are_the_shapes_that_are_checked(self) -> None:
        for lens in ("cold", "structure", "spec-read"):
            self.assertEqual(_last_json_block(rp.lens_text(lens)), rp.reply_shape(lens, {}), lens)
        packet = _packet("brief")
        prompt = rp.build_prompt(
            "brief", packet["dir"], PID, rules=packet["rules"], required_ids=packet["required_ids"]
        )
        self.assertEqual(_last_json_block(prompt), rp.reply_shape("brief", packet))
        self.assertEqual(list(rp.reply_shape("brief", packet)["rules"]), ["A10", "A40"])
        self.assertEqual(rp.reply_shape("brief", packet)["rules"]["A40"], {"cells": "none_found", "what": ""})
        self.assertTrue(prompt.rstrip().endswith("```"), "the shape is the last thing in the prompt")

    def test_a_malformed_spec_is_a_value_error(self) -> None:
        bad_specs = (
            None,
            {},
            {"tokens": [], "rules": None},
            {"tokens": [{}], "rules": []},
            {"tokens": [{"name": "essay.brief", "raw": 3, "placeholder": False}], "rules": []},
            {"tokens": [{"name": "essay.brief", "raw": "x"}], "rules": []},
            {"tokens": [], "rules": [{"id": "T10"}]},
            {"tokens": [], "rules": [{"id": "T10", "text": "x", "check": "eye", "scope": "S1"}]},
        )
        for spec in bad_specs:
            for call in (rp.scene_ids, rp.intent_keys, rp.intent_rules):
                with self.assertRaises(ValueError, msg=repr(spec)):
                    call(spec)
            for call in (rp.scene_requirements, rp.project_rules, rp.build_brief_md):
                with self.assertRaises(ValueError, msg=repr(spec)):
                    call(spec, "S1")
            with self.assertRaises(ValueError, msg=repr(spec)):
                rp.build_declared_md(spec, self.project)

    def test_eye_rule_texts_fill_tokens_and_eye_questions_keep_their_wording(self) -> None:
        texts = eye_rule_texts(SPEC)
        self.assertEqual(list(texts), ["D10", "A10", "A40", "A41", "T10", "T11", "T12", "T13"])
        self.assertEqual(
            texts["T10"],
            "Make intent.first (the tide line across the lower third) the first thing a viewer notices in each still.",
        )
        self.assertEqual(texts["A10"], "Take every fill, line and type colour from `color.*`.")
        self.assertEqual(eye_questions(SPEC), {k: f"Does this image follow the rule: {v}" for k, v in texts.items()})
        draft = _spec(intent_first=None)
        self.assertEqual(
            eye_rule_texts(draft)["T10"], "Make intent.first the first thing a viewer notices in each still."
        )

    def test_normalise_text_writes_typographic_marks_in_ascii(self) -> None:
        self.assertEqual(
            rp.normalise_text("  \u201cTide\u00a0 Line\u201d \u2014 21\u2032 \u2026 "), '"tide line" - 21\' ...'
        )
        self.assertEqual(rp.normalise_text("14\u202fMARCH \u2013 don\u2019t"), "14 march - don't")
        self.assertEqual(rp.normalise_text("\uff34\uff29\uff24\uff25"), "tide")
        with self.assertRaises(ValueError):
            rp.normalise_text(None)


@requires_essay
class RealSpecShapeTests(unittest.TestCase):
    """The names this module relies on, read from a spec that is really drafted and approved."""

    def test_a_drafted_and_approved_spec_has_the_rows_and_rules_packets_use(self) -> None:
        from dstack_commands.spec import load_spec, spec_draft

        tmp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, tmp, True)
        refs = _references(tmp)
        project = tmp / "project"
        spec_draft(project, [str(refs["a"]), str(refs["b"])], brief=BRIEF, size="1080x1350")

        draft = load_spec(project)
        self.assertEqual(rp.scene_ids(draft), ["S1"])
        self.assertEqual(rp.intent_keys(draft), [], "placeholder rows are not answers")
        self.assertEqual(rp.scene_requirements(draft, "S1")["ids"], [])

        _approve(project)
        spec = load_spec(project)
        self.assertRegex(spec["hash"], r"^[0-9a-f]{12,}$")
        for token in spec["tokens"]:
            self.assertLessEqual({"name", "raw", "placeholder"}, set(token))
        self.assertEqual({(r["scope"] is None or isinstance(r["scope"], list)) for r in spec["rules"]}, {True})
        self.assertEqual(rp.intent_keys(spec), ["first", "broken", "motif", "outside"])
        self.assertEqual(rp.intent_rules(spec), {"first": "T10", "broken": "T11", "motif": "T12", "outside": "T13"})
        self.assertEqual(list(rp.project_rules(spec, "S1")), ["A10", "A40"])
        self.assertIn(rp.STAGE_RULE, eye_rule_texts(spec))
        needs = rp.scene_requirements(spec, "S1")
        self.assertEqual(needs["ids"], ["t1", "t2", "o1", "o2", "o3"])
        self.assertEqual(needs["literals"], [], "the helper approves a scene row without a quoted string")
        brief = rp.build_brief_md(spec, "S1")
        self.assertIn(f"request: {BRIEF}\n", brief)
        self.assertIn("- intent.first: the tide line across the lower third\n", brief)
        self.assertNotIn("a visitor who should come", brief)
        self.assertNotIn("threshold", brief)

        packet = rp.build_packet(
            tmp / "packets",
            lens="spec-read",
            instance="a",
            pid=rp.spec_read_packet_id(spec["hash"], "a"),
            spec=spec,
            project=project,
        )
        self.assertEqual(packet["brief_words"], "A poster for a coastal")
        self.assertIn("essay.brief", (Path(packet["dir"]) / "design.md").read_text(encoding="utf-8"))
        self.assertIn("- intent.broken: the title sits below the fold line", rp.build_declared_md(spec, project))


class ReplyValidationTests(unittest.TestCase):
    """B. What makes a reviewer's reply completed, and what makes the reviewer not run."""

    def assertNotRun(self, result: dict[str, Any], reason: str) -> None:
        self.assertEqual((result["status"], result["reply"]), ("not_run", None), result)
        self.assertRegex(result["error"], reason)
        self.assertNotIn("\n", result["error"])

    def test_valid_cold_reply_is_completed(self) -> None:
        packet = _packet("cold")
        sent = _cold_reply(packet)
        result = _check("cold", sent, packet)
        self.assertEqual(
            result,
            {
                "status": "completed",
                "error": None,
                "reply": sent,
                "ignored_keys": [],
                "outside_packet": [],
                "truncated": False,
            },
        )
        self.assertEqual(rp.validate_reply("cold", json.dumps(sent), packet), (sent, None))
        self.assertEqual(rp.validate_reply("cold", json.dumps(sent).encode(), packet), (sent, None))
        self.assertEqual(list(result["reply"]), list(rp.reply_shape("cold", packet)))
        empty = _cold_reply(packet, thumb_text=[], order=[], text=[], unreadable=[], things=[], unknown=[])
        self.assertEqual(_check("cold", empty, packet)["status"], "completed")

    def test_valid_structure_brief_and_spec_read_replies_are_completed(self) -> None:
        for lens in ("structure", "brief", "spec-read"):
            packet = _packet(lens)
            sent = REPLIES[lens](packet)
            result = _check(lens, sent, packet)
            self.assertEqual((result["status"], result["error"]), ("completed", None), lens)
            self.assertEqual(result["reply"], sent, lens)
            self.assertEqual(list(result["reply"]), list(rp.reply_shape(lens, packet)), lens)

    def test_wrong_view_code_is_not_run(self) -> None:
        packet = _packet("cold")
        for code in ("ACDE", "", "K7W", "CODE: K7WM", None, 7):
            self.assertNotRun(_check("cold", _cold_reply(packet, view_code=code), packet), "^view_code does not match$")
        self.assertEqual(_check("cold", _cold_reply(packet, view_code=" k7wm "), packet)["reply"]["view_code"], CODE)
        without = _cold_reply(packet)
        del without["view_code"]
        self.assertNotRun(_check("cold", without, packet), "^missing key: view_code$")

    def test_wrong_packet_id_is_not_run(self) -> None:
        packet = _packet("cold")
        for pid in ("ba9876543210", "", PID[:11], None, [PID]):
            self.assertNotRun(_check("cold", _cold_reply(packet, packet=pid), packet), "^packet does not match$")
        other = _packet("spec-read")
        self.assertNotRun(
            _check("spec-read", _spec_read_reply(other, packet="ba9876543210"), other), "^packet does not match$"
        )

    def test_missing_opened_file_is_not_run(self) -> None:
        packet = _packet("cold")
        self.assertNotRun(
            _check("cold", _cold_reply(packet, opened=["render.png", "grid.png"]), packet),
            "^opened does not list thumb.png$",
        )
        self.assertNotRun(_check("cold", _cold_reply(packet, opened=[]), packet), "opened does not list")
        self.assertNotRun(_check("cold", _cold_reply(packet, opened="all of them"), packet), "^opened: not a list")
        self.assertNotRun(_check("cold", _cold_reply(packet, opened=[1, 2, 3]), packet), "^opened: not a list")
        structure = _packet("structure")
        missing = [name for name in _opened(structure) if name != "declared.md"]
        self.assertNotRun(_check("structure", _structure_reply(structure, opened=missing), structure), "declared.md")

    def test_opened_is_read_by_file_name_and_other_entries_are_listed(self) -> None:
        packet = _packet("cold")
        paths = [f"{packet['dir']}/thumb.png", "C:\\packets\\0123456789ab\\render.png", "./GRID.PNG", "prompt.md"]
        result = _check("cold", _cold_reply(packet, opened=paths), packet)
        self.assertEqual((result["status"], result["outside_packet"]), ("completed", []))
        wandered = _check(
            "cold", _cold_reply(packet, opened=[*_opened(packet), "../../design.md", "notes.txt"]), packet
        )
        self.assertEqual(wandered["status"], "completed")
        self.assertEqual(wandered["outside_packet"], ["../../design.md", "notes.txt"])

    def test_first_region_over_16_cells_counts_as_no_match(self) -> None:
        packet = _packet("cold")
        wide = _check("cold", _cold_reply(packet, first={"name": "everything", "cells": "A1:H8"}), packet)
        self.assertEqual(wide["status"], "completed", "a reader who singles nothing out is still a reader")
        self.assertTrue(rp.first_too_wide(wide["reply"]))
        self.assertTrue(
            rp.first_too_wide(
                _check("cold", _cold_reply(packet, first={"name": "band", "cells": "A1:H3"}), packet)["reply"]
            )
        )
        self.assertFalse(
            rp.first_too_wide(
                _check("cold", _cold_reply(packet, first={"name": "band", "cells": "A1:H2"}), packet)["reply"]
            )
        )
        self.assertFalse(rp.first_too_wide(_check("cold", _cold_reply(packet), packet)["reply"]))
        self.assertEqual(rp.MAX_FIRST_CELLS, 16)
        with self.assertRaises(ValueError):
            rp.first_too_wide({"first": "A1"})

    def test_numbers_in_free_text_do_not_invalidate_a_reply(self) -> None:
        packet = _packet("cold")
        sent = _cold_reply(
            packet,
            gist="This is a poster for a 50% off sale at 21:40.",
            audience="buyers who read #ff0000 12px labels at 4.5:1",
            things=[{"name": "#0b41c2 field, 74%", "cells": "A1:H6", "job": "sets_place_or_mood"}],
            text=[{"string": "14 March, 21:40 \u2014 50% #1", "cells": "B7:E7"}],
            thumb_text=["21:40", "50%"],
        )
        result = _check("cold", sent, packet)
        self.assertEqual((result["status"], result["reply"]), ("completed", sent))

    def test_brief_reply_must_answer_exactly_the_packet_rules(self) -> None:
        packet = _packet("brief")
        answer = {"cells": "none_found", "what": ""}
        self.assertEqual(_check("brief", _brief_reply(packet), packet)["status"], "completed")
        self.assertNotRun(
            _check("brief", _brief_reply(packet, rules={"A10": answer}), packet),
            "^rules: no answer for A40; its keys must be exactly: A10, A40$",
        )
        self.assertNotRun(
            _check("brief", _brief_reply(packet, rules={"A10": answer, "A40": answer, "T10": answer}), packet),
            "^rules: 'T10' was not asked",
        )
        self.assertNotRun(_check("brief", _brief_reply(packet, rules={}), packet), "^rules: no answer for A10, A40")
        self.assertNotRun(_check("brief", _brief_reply(packet, rules=[]), packet), "^rules: not an object$")
        required = dict.fromkeys(packet["required_ids"], "absent")
        self.assertEqual(
            _check("brief", _brief_reply(packet, required=required), packet)["reply"]["required"], required
        )
        self.assertNotRun(
            _check("brief", _brief_reply(packet, required={**required, "t9": "B2"}), packet),
            "^required: 't9' was not asked",
        )
        del required["o3"]
        self.assertNotRun(
            _check("brief", _brief_reply(packet, required=required), packet), "^required: no answer for o3"
        )

        broken = _brief_reply(packet, rules={"A10": {"cells": "C2:D3", "what": "a green badge"}, "A40": answer})
        self.assertEqual(
            _check("brief", broken, packet)["reply"]["rules"]["A10"], {"cells": "C2:D3", "what": "a green badge"}
        )
        none = _packet("brief", rules=[], required_ids=[])
        self.assertEqual(_check("brief", _brief_reply(none), none)["reply"]["rules"], {})
        self.assertNotRun(_check("brief", _brief_reply(none, rules={"A10": answer}), none), "must be exactly: none$")

    def test_extra_key_is_ignored_and_listed(self) -> None:
        packet = _packet("cold")
        sent = _cold_reply(packet, severity="blocker", recommendation="make the title bigger")
        sent["first"] = {**sent["first"], "confidence": 0.9}
        sent["things"] = [{**sent["things"][0], "note": "nice"}, {**sent["things"][0], "note": "again"}]
        result = _check("cold", sent, packet)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["ignored_keys"], ["severity", "recommendation", "first.confidence", "things.note"])
        self.assertNotIn("severity", result["reply"])
        self.assertEqual(result["reply"]["first"], {"name": "white tide line", "cells": "A5:H5"})
        self.assertEqual(set(result["reply"]["things"][0]), {"name", "cells", "job"})

    def test_reply_in_one_code_fence_is_accepted(self) -> None:
        packet = _packet("cold")
        sent = _cold_reply(packet)
        body = json.dumps(sent, indent=1)
        for text in (
            f"```json\n{body}\n```",
            f"```\n{body}\n```",
            f"\n\n  ```json\n{body}\n```  \n",
            f"\ufeff{body}\n",
            f"  {body}  ",
        ):
            self.assertEqual(_check("cold", text, packet)["reply"], sent, text[:12])
        self.assertNotRun(_check("cold", f"Here is my reply:\n```json\n{body}\n```", packet), "not valid JSON")
        self.assertNotRun(_check("cold", f"```json\n{body}\n```\nI hope this helps.", packet), "not valid JSON")
        self.assertNotRun(_check("cold", f"{body}\n{body}", packet), "not valid JSON")
        self.assertNotRun(_check("cold", "```\n```", packet), "empty")

    def test_reply_that_is_missing_empty_or_not_one_object_is_not_run(self) -> None:
        packet = _packet("cold")
        self.assertNotRun(_check("cold", None, packet), "^no reply was saved$")
        self.assertNotRun(_check("cold", "", packet), "^the reply is empty$")
        self.assertNotRun(_check("cold", "  \n ", packet), "^the reply is empty$")
        self.assertNotRun(_check("cold", b"\xff\xfe{}", packet), "not UTF-8")
        self.assertNotRun(_check("cold", "I could not open the image.", packet), "not valid JSON")
        self.assertNotRun(_check("cold", "[]", packet), "not one JSON object")
        self.assertNotRun(_check("cold", "null", packet), "not one JSON object")
        self.assertNotRun(_check("cold", "{}", packet), "^missing key: packet$")
        self.assertNotRun(_check("cold", "[" * 6000 + "]" * 6000, packet), "not valid JSON|not one JSON object")
        self.assertNotRun(
            _check("cold", '{"packet": ' + "9" * 6000 + "}", packet), "not valid JSON|packet does not match"
        )
        self.assertNotRun(rp.check_reply("cold", 12, packet), "not text")

    def test_reply_over_16384_bytes_is_not_run(self) -> None:
        packet = _packet("cold")
        blocks = [{"string": "x" * 1990, "cells": "B2"}] * 7
        fits = _cold_reply(packet, text=blocks)
        self.assertLess(len(json.dumps(fits)), rp.MAX_REPLY_BYTES)
        self.assertEqual(_check("cold", fits, packet)["status"], "completed")
        self.assertNotRun(
            _check("cold", _cold_reply(packet, text=blocks + blocks[:2]), packet), "larger than 16,384 bytes"
        )

    def test_bad_cells_value_is_not_run(self) -> None:
        packet = _packet("cold")
        for cells in ("Z9", "E4:C2", "c2", "C2-E4", "B2, C3", "", "absent", "the top left", None, 22, ["C2"]):
            result = _check("cold", _cold_reply(packet, first={"name": "title", "cells": cells}), packet)
            self.assertNotRun(result, "^first.cells: ")
        result = _check(
            "cold",
            _cold_reply(
                packet,
                things=[
                    {"name": "dot", "cells": "F5", "job": "directs_eye"},
                    {"name": "bar", "cells": "J1", "job": "directs_eye"},
                ],
            ),
            packet,
        )
        self.assertNotRun(result, r"^things\[1\].cells: 'J1' is not a cell, a rectangle of cells$")
        self.assertEqual(
            _check("cold", _cold_reply(packet, first={"name": "title", "cells": " B2:G3 "}), packet)["reply"]["first"][
                "cells"
            ],
            "B2:G3",
        )

        brief = _packet("brief")
        self.assertNotRun(
            _check("brief", _brief_reply(brief, first_element={"cells": "not_visible"}), brief),
            "^first_element.cells: .* or `absent`$",
        )
        self.assertNotRun(
            _check("brief", _brief_reply(brief, broken={"declared": "absent", "others": []}), brief),
            "^broken.declared: .* or `not_visible`$",
        )
        self.assertNotRun(
            _check("brief", _brief_reply(brief, motif=[{"cells": "absent", "job": "no job"}]), brief),
            r"^motif\[0\].cells: ",
        )
        self.assertNotRun(
            _check("brief", _brief_reply(brief, required={**_brief_reply(brief)["required"], "t1": "missing"}), brief),
            "^required.t1: ",
        )

    def test_set_words_and_closed_words_are_read_in_any_case(self) -> None:
        packet = _packet("cold")
        sent = _cold_reply(
            packet,
            gist="Cannot tell.",
            audience="CANNOT TELL",
            action=" Nothing ",
            unreadable=[{"cells": "F8", "reason": "Too_Small"}, {"cells": "A8", "reason": "cut off"}],
            things=[{"name": "bar", "cells": "A5:H5", "job": "none visible"}],
        )
        reply = _check("cold", sent, packet)["reply"]
        self.assertEqual((reply["gist"], reply["audience"], reply["action"]), ("cannot tell", "cannot tell", "nothing"))
        self.assertEqual([entry["reason"] for entry in reply["unreadable"]], ["too_small", "cut_off"])
        self.assertEqual(reply["things"][0]["job"], "none_visible")

        brief = _packet("brief")
        sent = _brief_reply(
            brief,
            first_element={"cells": "Absent"},
            broken={"declared": "not visible", "others": []},
            motif=[{"cells": "F5", "job": "No job"}],
            outside={"cells": "`absent`", "what": ""},
            rules={"A10": {"cells": "None found", "what": ""}, "A40": {"cells": "NONE_FOUND"}},
        )
        reply = _check("brief", sent, brief)["reply"]
        self.assertEqual(reply["first_element"]["cells"], rp.ABSENT)
        self.assertEqual(reply["broken"]["declared"], rp.NOT_VISIBLE)
        self.assertEqual(reply["motif"][0]["job"], rp.NO_JOB)
        self.assertEqual(reply["outside"], {"cells": rp.ABSENT, "what": ""})
        self.assertEqual(
            reply["rules"], {"A10": {"cells": rp.NONE_FOUND, "what": ""}, "A40": {"cells": rp.NONE_FOUND, "what": ""}}
        )

        structure = _packet("structure")
        emphasis = [{"name": "title", "cells": "B2:G3", "devices": ["Size", "color", "colour", "capitals"]}]
        touches = [{"a": "title", "b": "date", "cells": "B4", "both_text": "YES"}]
        reply = _check("structure", _structure_reply(structure, emphasis=emphasis, touches=touches), structure)["reply"]
        self.assertEqual(reply["emphasis"][0]["devices"], ["size", "colour", "capitals"])
        self.assertEqual(reply["touches"][0]["both_text"], "yes")

    def test_what_may_be_left_out_only_beside_a_set_word(self) -> None:
        brief = _packet("brief")
        answer = {"cells": "none_found", "what": ""}
        self.assertEqual(
            _check("brief", _brief_reply(brief, outside={"cells": "absent"}), brief)["reply"]["outside"],
            {"cells": "absent", "what": ""},
        )
        self.assertNotRun(
            _check("brief", _brief_reply(brief, outside={"cells": "B7:C8"}), brief), "^missing key: outside.what$"
        )
        self.assertNotRun(
            _check("brief", _brief_reply(brief, rules={"A10": {"cells": "C2"}, "A40": answer}), brief),
            "^missing key: rules.A10.what$",
        )
        self.assertNotRun(
            _check("brief", _brief_reply(brief, rules={"A10": "none_found", "A40": answer}), brief),
            "^rules.A10: not an object$",
        )

    def test_word_outside_a_closed_list_is_not_run(self) -> None:
        packet = _packet("cold")
        self.assertNotRun(
            _check("cold", _cold_reply(packet, things=[{"name": "bar", "cells": "A5", "job": "decorates"}]), packet),
            r"^things\[0\].job: 'decorates' is not one of: identifies_subject, ",
        )
        self.assertNotRun(
            _check("cold", _cold_reply(packet, unreadable=[{"cells": "A5", "reason": "blurry"}]), packet),
            r"^unreadable\[0\].reason: ",
        )
        self.assertNotRun(
            _check("cold", _cold_reply(packet, unreadable=[{"cells": "A5", "reason": None}]), packet),
            r"^unreadable\[0\].reason: ",
        )
        structure = _packet("structure")
        self.assertNotRun(
            _check(
                "structure",
                _structure_reply(structure, touches=[{"a": "x", "b": "y", "cells": "B4", "both_text": "maybe"}]),
                structure,
            ),
            r"^touches\[0\].both_text: ",
        )
        self.assertNotRun(
            _check(
                "structure",
                _structure_reply(structure, emphasis=[{"name": "t", "cells": "B2", "devices": ["size", "sparkle"]}]),
                structure,
            ),
            r"^emphasis\[0\].devices\[1\]: ",
        )
        brief = _packet("brief")
        self.assertNotRun(
            _check("brief", _brief_reply(brief, extra=[{"name": "star", "cells": "H1", "kind": "decoration"}]), brief),
            r"^extra\[0\].kind: ",
        )

    def test_long_list_is_cut_to_its_limit_and_marked_truncated(self) -> None:
        packet = _packet("cold")
        order = [{"name": f"thing {i}", "cells": "B2"} for i in range(6)]
        things = [{"name": f"thing {i}", "cells": "B2", "job": "directs_eye"} for i in range(14)]
        result = _check(
            "cold", _cold_reply(packet, order=order + [{"name": "bad", "cells": "Z9"}], things=things), packet
        )
        self.assertEqual((result["status"], result["truncated"]), ("completed", True))
        self.assertEqual(result["reply"]["order"], order[:4])
        self.assertEqual(len(result["reply"]["things"]), 12)
        many = [{"string": f"line {i}", "cells": "B2"} for i in range(80)]
        whole = _check("cold", _cold_reply(packet, text=many), packet)
        self.assertEqual(
            (len(whole["reply"]["text"]), whole["truncated"]), (80, False), "transcribed text has no limit"
        )

        structure = _packet("structure")
        touches = [{"a": "x", "b": "frame", "cells": "A1", "both_text": "no"}] * 9
        sizes = [{"sample": "word", "cells": "B2"}] * 9
        sent = _structure_reply(
            structure, touches=touches, type={**_structure_reply(structure)["type"], "sizes": sizes}
        )
        reply = _check("structure", sent, structure)
        self.assertEqual(
            (len(reply["reply"]["touches"]), len(reply["reply"]["type"]["sizes"]), reply["truncated"]), (8, 8, True)
        )
        brief = _packet("brief")
        extra = [{"name": "star", "cells": "H1", "kind": "ornament"}] * 10
        self.assertEqual(len(_check("brief", _brief_reply(brief, extra=extra), brief)["reply"]["extra"]), 8)
        reader = _packet("spec-read")
        undecided = [f"decision {i}" for i in range(12)]
        self.assertEqual(
            _check("spec-read", _spec_read_reply(reader, undecided=undecided), reader)["reply"]["undecided"],
            undecided[:10],
        )

    def test_string_over_its_character_cap_is_not_run(self) -> None:
        packet = _packet("cold")
        self.assertEqual(_check("cold", _cold_reply(packet, gist="g" * 400), packet)["status"], "completed")
        self.assertNotRun(
            _check("cold", _cold_reply(packet, gist="g" * 401), packet), "^gist: longer than 400 characters$"
        )
        self.assertEqual(_check("cold", _cold_reply(packet, audience="a" * 200), packet)["status"], "completed")
        self.assertNotRun(
            _check("cold", _cold_reply(packet, audience="a" * 201), packet), "^audience: longer than 200 characters$"
        )
        self.assertNotRun(
            _check("cold", _cold_reply(packet, first={"name": "n" * 201, "cells": "B2"}), packet),
            "^first.name: longer than 200",
        )
        self.assertEqual(
            _check("cold", _cold_reply(packet, text=[{"string": "t" * 2000, "cells": "B2"}]), packet)["status"],
            "completed",
        )
        self.assertNotRun(
            _check("cold", _cold_reply(packet, text=[{"string": "t" * 2001, "cells": "B2"}]), packet),
            r"^text\[0\].string: longer than 2000",
        )
        self.assertNotRun(
            _check("cold", _cold_reply(packet, thumb_text=["t" * 2001]), packet), r"^thumb_text\[0\]: longer than 2000"
        )
        brief = _packet("brief")
        self.assertEqual(
            _check("brief", _brief_reply(brief, outside={"cells": "B7", "what": "w" * 400}), brief)["status"],
            "completed",
        )
        self.assertNotRun(
            _check("brief", _brief_reply(brief, motif=[{"cells": "F5", "job": "j" * 401}]), brief),
            r"^motif\[0\].job: longer than 400",
        )

    def test_missing_key_or_wrong_type_is_not_run(self) -> None:
        packet = _packet("cold")
        for key in rp.reply_shape("cold", packet):
            sent = _cold_reply(packet)
            del sent[key]
            self.assertNotRun(_check("cold", sent, packet), f"^missing key: {key}$")
        self.assertNotRun(
            _check("cold", _cold_reply(packet, first={"name": "title"}), packet), "^missing key: first.cells$"
        )
        self.assertNotRun(_check("cold", _cold_reply(packet, first="title at B2"), packet), "^first: not an object$")
        self.assertNotRun(
            _check("cold", _cold_reply(packet, order={"name": "title", "cells": "B2"}), packet), "^order: not a list$"
        )
        self.assertNotRun(
            _check("cold", _cold_reply(packet, thumb_text="TIDE LINE"), packet), "^thumb_text: not a list$"
        )
        self.assertNotRun(
            _check("cold", _cold_reply(packet, thumb_text=["TIDE", 7]), packet), r"^thumb_text\[1\]: not a string$"
        )
        self.assertNotRun(_check("cold", _cold_reply(packet, gist=None), packet), "^gist: not a string$")
        self.assertNotRun(
            _check("cold", _cold_reply(packet, text=[{"cells": "B2"}]), packet), r"^missing key: text\[0\].string$"
        )

        structure = _packet("structure")
        base = _structure_reply(structure)
        for faces in ("2", None, -1, 2.5, True, [2]):
            self.assertNotRun(
                _check("structure", _structure_reply(structure, type={**base["type"], "faces": faces}), structure),
                "^type.faces: not a whole number$",
            )
        self.assertEqual(
            _check("structure", _structure_reply(structure, type={**base["type"], "faces": 2.0}), structure)["reply"][
                "type"
            ]["faces"],
            2,
        )
        self.assertNotRun(
            _check("structure", _structure_reply(structure, effects={**base["effects"], "glows": "none"}), structure),
            "^effects.glows: ",
        )
        effects = dict(base["effects"])
        del effects["badges"]
        self.assertNotRun(
            _check("structure", _structure_reply(structure, effects=effects), structure),
            "^missing key: effects.badges$",
        )
        self.assertNotRun(
            _check(
                "structure", _structure_reply(structure, ranks=[{"rank": 4, "name": "x", "cells": "B2"}]), structure
            ),
            r"^ranks\[0\].rank: not 1, 2 or 3$",
        )
        self.assertNotRun(
            _check("structure", _structure_reply(structure, ranks=base["ranks"][1:]), structure),
            "^ranks: no entry has rank 1$",
        )
        self.assertNotRun(
            _check("structure", _structure_reply(structure, ranks=[]), structure), "^ranks: no entry has rank 1$"
        )

    def test_spec_read_reply_must_copy_the_brief_words(self) -> None:
        packet = _packet("spec-read")
        for words in ("A poster for a coastal", ' "a  Poster for a coastal." ', "A poster for a\u00a0coastal"):
            self.assertEqual(
                _check("spec-read", _spec_read_reply(packet, brief_words=words), packet)["status"], "completed", words
            )
        for words in ("A poster for a tide", "", "spec does not say"):
            self.assertNotRun(
                _check("spec-read", _spec_read_reply(packet, brief_words=words), packet), "^brief_words does not match"
            )
        self.assertNotIn("view_code", rp.reply_shape("spec-read", packet))
        self.assertNotIn("opened", rp.reply_shape("spec-read", packet))

        reply = _check(
            "spec-read", _spec_read_reply(packet, first={"name": "line", "cells": "Spec does not say"}), packet
        )["reply"]
        self.assertEqual(reply["first"]["cells"], rp.SPEC_SILENT)
        self.assertEqual(reply["type"], {"faces": rp.SPEC_SILENT, "sizes": 2})
        self.assertEqual(reply["colours"]["accent"]["token"], rp.SPEC_SILENT)
        self.assertNotRun(
            _check("spec-read", _spec_read_reply(packet, type={"faces": "two", "sizes": 2}), packet),
            "^type.faces: not a whole number$",
        )
        colours = dict(_spec_read_reply(packet)["colours"])
        del colours["ink"]
        self.assertNotRun(
            _check("spec-read", _spec_read_reply(packet, colours=colours), packet), "^missing key: colours.ink$"
        )
        no_brief = _packet("spec-read", brief_words="")
        self.assertEqual(
            _check("spec-read", _spec_read_reply(no_brief, brief_words="anything"), no_brief)["status"], "completed"
        )

    def test_malformed_replies_are_not_run_and_never_raise(self) -> None:
        junk: tuple[Any, ...] = (
            None,
            True,
            0,
            -3,
            2.5,
            "x",
            "A1:H8",
            "absent",
            [],
            {},
            [None],
            [1, "x"],
            [[]],
            [{}],
            {"cells": None},
            {"cells": []},
            {"name": 1, "cells": "B2"},
            [{"cells": "B2"}],
            [{"rank": "1"}],
            {"x": {"y": [{}]}},
        )

        def variants(value: Any) -> Any:
            """Every copy of the value with one part replaced by each piece of junk."""
            yield from junk
            if isinstance(value, dict):
                for key in value:
                    yield {k: v for k, v in value.items() if k != key}
                    for changed in variants(value[key]):
                        yield {**value, key: changed}
            elif isinstance(value, list):
                for i, entry in enumerate(value):
                    for changed in variants(entry):
                        yield [*value[:i], changed, *value[i + 1 :]]

        seen = {"completed": 0, "not_run": 0}
        for lens, make in REPLIES.items():
            packet = _packet(lens)
            for candidate in variants(make(packet)):
                result = _check(lens, json.dumps(candidate), packet)
                self.assertIn(result["status"], seen, (lens, candidate))
                self.assertEqual(result["reply"] is None, result["status"] == "not_run")
                self.assertEqual(result["error"] is None, result["status"] == "completed")
                self.assertEqual(
                    rp.validate_reply(lens, json.dumps(candidate), packet), (result["reply"], result["error"])
                )
                seen[result["status"]] += 1
        self.assertGreater(seen["not_run"], 500)

    def test_a_malformed_packet_is_a_value_error_not_a_reviewer_fault(self) -> None:
        packet = _packet("cold")
        text = json.dumps(_cold_reply(packet))
        with self.assertRaisesRegex(ValueError, "is a cold packet, not a 'brief' packet"):
            rp.check_reply("brief", text, packet)
        bad_packets = (
            None,
            {},
            "packet",
            {**packet, "lens": "taste"},
            {**packet, "pid": 7},
            {**packet, "view_code": None},
            {**packet, "files": None},
            {**packet, "files": {"prompt.md": "0" * 64}},
            {k: v for k, v in packet.items() if k != "dir"},
            _packet("brief", rules=None),
            _packet("brief", rules="A10"),
            _packet("brief", required_ids=["t1", "t1"]),
            _packet("brief", intent_keys=["first", "second"]),
            {k: v for k, v in _packet("brief").items() if k != "intent_keys"},
            {k: v for k, v in _packet("spec-read").items() if k != "brief_words"},
        )
        for bad in bad_packets:
            lens = bad.get("lens", "cold") if isinstance(bad, dict) else "cold"
            with self.assertRaises(ValueError, msg=repr(bad)):
                rp.check_reply(lens if lens in rp.LENSES else "cold", text, bad)
            with self.assertRaises(ValueError, msg=repr(bad)):
                rp.validate_reply(lens if lens in rp.LENSES else "cold", text, bad)

    def test_reply_schema_requires_every_key_and_fits_the_valid_replies(self) -> None:
        for lens, make in REPLIES.items():
            packet = _packet(lens)
            schema = rp.reply_schema(lens, packet)
            self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
            self.assertEqual((schema["type"], schema["additionalProperties"]), ("object", True))
            self.assertEqual(schema["required"], list(rp.reply_shape(lens, packet)), lens)
            self.assertEqual(list(schema["properties"]), schema["required"])
            self.assertEqual(schema["properties"]["packet"], {"type": "string", "enum": [PID]})
            self.assertEqual(json.loads(json.dumps(schema)), schema)
            self.assertTrue(_fits(schema, make(packet)), lens)
            self.assertTrue(_fits(schema, {**make(packet), "severity": "major"}), "other keys are allowed")
            self.assertFalse(_fits(schema, {k: v for k, v in make(packet).items() if k != "packet"}))
            self.assertFalse(_fits(schema, make(packet, packet="ba9876543210")))
            if lens != "spec-read":
                self.assertEqual(schema["properties"]["view_code"], {"type": "string"})
                self.assertNotIn(CODE, json.dumps(schema), "the code must be read from the image")

        brief = _packet("brief", rules=["A40"], required_ids=["t1", "o1"], intent_keys=["first"])
        schema = rp.reply_schema("brief", brief)
        self.assertEqual(
            schema["required"], ["packet", "view_code", "opened", "first_element", "required", "extra", "swap", "rules"]
        )
        self.assertEqual(schema["properties"]["required"]["required"], ["t1", "o1"])
        self.assertEqual(schema["properties"]["rules"]["required"], ["A40"])
        cells = schema["properties"]["rules"]["properties"]["A40"]["properties"]["cells"]
        self.assertEqual(cells, {"type": "string", "pattern": "^([A-H][1-8](:[A-H][1-8])?|none_found)$"})
        self.assertFalse(_fits(schema, _brief_reply(brief, required={"t1": "B2", "o1": "nowhere"})))
        # A stored round keeps only pid, rules, required_ids and intent_keys: that is enough.
        stored = {key: brief[key] for key in ("pid", "rules", "required_ids", "intent_keys")}
        self.assertEqual(rp.reply_schema("brief", stored), schema)
        self.assertEqual(rp.reply_schema("cold", {"pid": PID}), rp.reply_schema("cold", _packet("cold")))
        for bad in (None, {}, {"pid": "x"}, {"pid": PID, "rules": "A40"}):
            with self.assertRaises(ValueError, msg=repr(bad)):
                rp.reply_schema("brief", bad)
        with self.assertRaises(ValueError):
            rp.reply_schema("taste", _packet("cold"))


if __name__ == "__main__":
    unittest.main()
