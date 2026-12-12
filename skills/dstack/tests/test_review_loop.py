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

from dstack_commands import review_findings as rf  # noqa: E402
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


# ---------------------------------------------------------------------------------------------
# Findings: from checked replies to a findings record, a report and checked decisions
# ---------------------------------------------------------------------------------------------

FACTS = rf.round_facts(SPEC, "S1")
READER_PIDS = {
    ("cold", "a"): "c01d0000000a",
    ("cold", "b"): "c01d0000000b",
    ("cold", "c"): "c01d0000000c",
    ("structure", "a"): "570c0000000a",
    ("brief", "a"): "b21ef000000a",
}
COLD_A, COLD_B, COLD_C = (READER_PIDS[("cold", letter)] for letter in "abc")
STRUCTURE, BRIEF_READER = READER_PIDS[("structure", "a")], READER_PIDS[("brief", "a")]
# Answers that raise nothing, so that a test adds only what it is about.
QUIET: dict[str, dict[str, Any]] = {
    "cold": {"unreadable": []},
    "structure": {"touches": [], "emphasis": []},
    "brief": {"broken": {"declared": "B6:G6", "others": []}, "extra": []},
}


def _reader(lens: str, instance: str = "a", /, **over: Any) -> dict[str, Any]:
    """One completed reader whose reply went through the reply check of review_packets."""
    packet = _packet(lens, pid=READER_PIDS[(lens, instance)], instance=instance)
    text = json.dumps(REPLIES[lens](packet, **{**QUIET[lens], **over}))
    reply, error = rp.validate_reply(lens, text, packet)
    if error is not None:
        raise AssertionError(f"the {lens} reply of this test is not a valid reply: {error}")
    result = rp.check_reply(lens, text, packet)
    assert result["reply"] == reply
    return {"pid": packet["pid"], "lens": lens, "instance": instance, **result}


def _silent(lens: str, instance: str = "a") -> dict[str, Any]:
    """One reader that did not run: no reply was saved."""
    packet = _packet(lens, pid=READER_PIDS[(lens, instance)], instance=instance)
    return {"pid": packet["pid"], "lens": lens, "instance": instance, **rp.check_reply(lens, None, packet)}


def _readers(
    cold: tuple[dict[str, Any] | None, ...] = ({}, {}, {}),
    structure: dict[str, Any] | None = None,
    brief: dict[str, Any] | None = None,
    *,
    not_run: tuple[str, ...] = (),
) -> list[dict[str, Any]]:
    """The five readers of a round. ``None`` in ``cold``, or a lens in ``not_run``, is a reader that did not run."""
    rows = [_silent("cold", i) if over is None else _reader("cold", i, **over) for i, over in zip("abc", cold)]
    for lens, over in (("structure", structure), ("brief", brief)):
        rows.append(_silent(lens) if lens in not_run else _reader(lens, **(over or {})))
    return rows


def _record(readers: list[dict[str, Any]], round_no: int = 1, **more: Any) -> dict[str, Any]:
    return rf.build_findings(
        readers, FACTS, target="main", round_no=round_no, png_sha256="ab" * 32, spec_hash=SPEC["hash"], **more
    )


def _decided(record: dict[str, Any], **decisions: dict[str, Any]) -> dict[str, Any]:
    """An earlier round with decisions; ``f1_2={"decision": ...}`` decides finding f1.2."""
    entries = {item.replace("_", "."): entry for item, entry in decisions.items()}
    return {
        "round": record["round"],
        "findings": record,
        "decisions": {"round": record["round"], "purpose_match": True, "decisions": entries},
    }


def _by_class(findings: list[dict[str, Any]], name: str) -> list[dict[str, Any]]:
    return [finding for finding in findings if finding["class"] == name]


def _patch_render(cells: str, ground: str, ink: str, size: tuple[int, int] = (400, 400)) -> bytes:
    """A render whose given region is filled with ``ground`` and carries bars of ``ink``, like lines of text."""
    image = Image.new("RGB", size, "#0b41c2")
    draw = ImageDraw.Draw(image)
    x0, y0, x1, y1 = rp.cells_to_box(cells, *size)
    draw.rectangle([x0, y0, x1 - 1, y1 - 1], fill=ground)
    for y in range(y0 + 8, y1 - 8, 16):
        draw.rectangle([x0 + 8, y, x1 - 9, y + 6], fill=ink)
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


FIX = {"decision": "fix", "change": "Move the date line up by one row."}
KEEP = {"decision": "keep", "reason": "It is the declared break.", "user_words": "Leave it, that is the point."}
UNREADABLE_TWICE = ({"unreadable": [{"cells": "F8:H8", "reason": "too_small"}]},) * 2 + ({},)


class FindingsDerivationTests(_TempFolder):
    """Class C: checked replies become findings by the table, and by nothing else."""

    def derive(self, readers: list[dict[str, Any]], **more: Any) -> list[dict[str, Any]]:
        return rf.derive_findings(readers, FACTS, **more)

    def test_class_table_matches_the_design(self) -> None:
        table = {
            "text-wrong": ("blocker", "subject", "stage", "always", "cold"),
            "required-missing": ("blocker", "subject", "stage", "always", "brief"),
            "unreadable-text": ("measured", "cells", None, "when_blocking", "cold"),
            "first-read-miss": ("major", "subject", "intent.first", "always", "cold"),
            "no-gist": ("major", "subject", None, "always", "cold"),
            "break-not-visible": ("major", "subject", "intent.broken", "always", "brief"),
            "motif-no-job": ("major", "cells", "intent.motif", "always", "brief"),
            "outside-absent": ("major", "subject", "intent.outside", "always", "brief"),
            "rule-broken": ("major", "cells", "asked", "always", "brief"),
            "stray-text": ("major", "cells", "stage", "always", "brief"),
            "no-visible-job": ("major", "cells", None, "always", "cold"),
            "unidentified": ("major", "cells", None, "always", "cold"),
            "text-touch": ("major", "cells", None, "always", "structure"),
            "competing-first": ("nit", "cells", None, "always", "structure"),
            "size-flip": ("nit", "cells", None, "always", "structure"),
            "extra-object": ("nit", "cells", "stage", "always", "brief"),
            "touch": ("nit", "cells", None, "never", "structure"),
            "over-emphasis": ("nit", "cells", None, "never", "structure"),
            "other-break": ("nit", "cells", "intent.broken", "never", "brief"),
            "ornament": ("nit", "cells", "stage", "never", "brief"),
            "purpose-mismatch": ("major", "subject", None, "cannot_keep", None),
        }
        self.assertEqual(list(rf.CLASSES), list(table))
        for name, entry in rf.CLASSES.items():
            got = tuple(entry[key] for key in ("severity", "key", "rule", "user_words", "lens"))
            self.assertEqual(got, table[name], name)
        promoting = [name for name, entry in rf.CLASSES.items() if entry["promotes"]]
        self.assertEqual(promoting, ["competing-first", "size-flip", "extra-object"])
        # No class that can be a blocker rests on one structure reader's word.
        for name, entry in rf.CLASSES.items():
            if entry["severity"] in ("blocker", "measured"):
                self.assertNotEqual(entry["lens"], "structure", name)

    def test_quiet_round_has_no_findings_and_is_clean(self) -> None:
        record = _record(_readers())
        self.assertEqual(record["findings"], [])
        self.assertEqual((record["blocking"], record["clean"]), (0, True))
        self.assertEqual(record["lenses"], dict.fromkeys(("cold", "structure", "brief"), "completed"))
        self.assertEqual(set(record["eye_results"].values()), {"pass"})
        self.assertEqual(list(record["eye_results"]), ["D10", "T10", "T11", "T12", "T13", "A10", "A40"])
        self.assertEqual(record["reviewers"][0], {"reviewer": "tier0", "status": "passed"})
        self.assertEqual(json.loads(json.dumps(record)), record)

    def test_text_wrong_needs_two_cold_readers_and_is_blocker(self) -> None:
        wrong = {"text": [{"string": "TIDE LNE", "cells": "B2:G3"}, {"string": "14 March, 21:40", "cells": "B7:E7"}]}
        self.assertEqual(_by_class(self.derive(_readers(cold=(wrong, {}, {}))), "text-wrong"), [])

        found = _by_class(self.derive(_readers(cold=(wrong, {}, wrong))), "text-wrong")
        self.assertEqual(len(found), 1)
        finding = found[0]
        self.assertEqual((finding["severity"], finding["rule"]), ("blocker", "D10"))
        self.assertEqual(finding["key"], {"type": "subject", "value": "t1"})
        self.assertEqual((finding["witnesses"], finding["cells"]), (2, "B2:G3"))
        self.assertIn('"TIDE LNE"', finding["observed"])
        self.assertIn('"TIDE LINE"', finding["expected"])
        self.assertEqual(finding["sources"], [{"pid": COLD_A, "field": "text"}, {"pid": COLD_C, "field": "text"}])

        # Typographic marks, case and spacing are not a difference; a string split over two blocks is found.
        same = {"text": [{"string": "Tide  Line", "cells": "B2:G3"}, {"string": "14 March, 21:40", "cells": "B7"}]}
        split = {
            "text": [
                {"string": "TIDE", "cells": "B2"},
                {"string": "LINE", "cells": "C2"},
                {"string": "14 March, 21:40", "cells": "B7"},
            ]
        }
        self.assertEqual(_by_class(self.derive(_readers(cold=(same, split, same))), "text-wrong"), [])
        # Nothing was copied at all: both literals are raised, with no nearest string and no place.
        blank = {"text": []}
        found = _by_class(self.derive(_readers(cold=(blank, blank, None))), "text-wrong")
        self.assertEqual([f["key"]["value"] for f in found], ["t1", "t2"])
        self.assertIsNone(found[0]["cells"])
        self.assertIn("No reader copied anything like it.", found[0]["observed"])

    def test_required_missing_is_blocker(self) -> None:
        required = {**dict.fromkeys(_packet("brief")["required_ids"], "B2:G3"), "t3": "absent", "o2": "ABSENT"}
        found = _by_class(self.derive(_readers(brief={"required": required})), "required-missing")
        self.assertEqual(
            [f["key"] for f in found], [{"type": "subject", "value": "t3"}, {"type": "subject", "value": "o2"}]
        )
        for finding in found:
            self.assertEqual((finding["severity"], finding["rule"], finding["witnesses"]), ("blocker", "D10", 1))
        self.assertIn("date", found[0]["expected"])
        self.assertIn("floor", found[1]["expected"])
        self.assertEqual(found[0]["sources"], [{"pid": BRIEF_READER, "field": "required.t3"}])

    def _measured_round(self, ground: str, ink: str, cold: tuple[Any, ...] = UNREADABLE_TWICE) -> dict[str, Any]:
        render = self.tmp / "S1.png"
        render.write_bytes(_patch_render("F8:H8", ground, ink))
        return _record(_readers(cold=cold), render=render, round_dir=self.tmp / "round-01")

    def test_unreadable_two_witnesses_low_contrast_is_blocker(self) -> None:
        record = self._measured_round("#777777", "#aaaaaa")  # about 2 to 1
        (finding,) = record["findings"]
        self.assertEqual(
            (finding["class"], finding["severity"], finding["witnesses"]), ("unreadable-text", "blocker", 2)
        )
        self.assertEqual(finding["key"], {"type": "cells", "value": "F8:H8"})
        self.assertTrue(1.5 < finding["measured"]["contrast"] < 2.5, finding["measured"])
        self.assertEqual(finding["measured"]["crop"], "round-01/crops/f1.1.png")
        crop = self.tmp / "round-01" / "crops" / "f1.1.png"
        with Image.open(crop) as image:
            self.assertEqual(image.size, (150, 50))
        self.assertEqual([p.name for p in crop.parent.iterdir()], ["f1.1.png"])
        self.assertTrue(finding["blocking"])
        self.assertFalse(record["clean"])

    def test_unreadable_two_witnesses_high_contrast_is_major(self) -> None:
        record = self._measured_round("#ffffff", "#000000")
        (finding,) = record["findings"]
        self.assertEqual((finding["severity"], finding["blocking"]), ("major", True))
        self.assertGreater(finding["measured"]["contrast"], 15)
        # Garbled or cut off text is a blocker whatever the contrast.
        garbled = ({"unreadable": [{"cells": "F8:H8", "reason": "garbled"}]},) + UNREADABLE_TWICE[1:]
        self.assertEqual(self._measured_round("#ffffff", "#000000", garbled)["findings"][0]["severity"], "blocker")

    def test_unreadable_single_witness_is_nit(self) -> None:
        one = ({"unreadable": [{"cells": "F8:H8", "reason": "garbled"}]}, {}, {})
        readers = _readers(cold=one)
        self.assertEqual(rf.to_measure(readers), [])
        (finding,) = self.derive(readers)
        self.assertEqual((finding["class"], finding["severity"], finding["measured"]), ("unreadable-text", "nit", None))
        # Two readers at different places are two single reports, not one report with two witnesses.
        apart = (
            {"unreadable": [{"cells": "A1", "reason": "too_small"}]},
            {"unreadable": [{"cells": "H8", "reason": "too_small"}]},
            {},
        )
        self.assertEqual([f["severity"] for f in self.derive(_readers(cold=apart))], ["nit", "nit"])

    def test_two_witness_place_without_a_measurement_is_refused(self) -> None:
        readers = _readers(cold=UNREADABLE_TWICE)
        self.assertEqual(rf.to_measure(readers), ["F8:H8"])
        with self.assertRaisesRegex(ValueError, "F8:H8 has no measurement"):
            self.derive(readers)
        with self.assertRaisesRegex(ValueError, "pass 'render' and 'round_dir'"):
            _record(readers)
        found = self.derive(readers, measured={"F8:H8": {"contrast": 7.0}})
        self.assertEqual(found[0]["severity"], "major")

    def test_measure_crop_writes_the_region_and_measures_it(self) -> None:
        render = self.tmp / "S1.png"
        render.write_bytes(_patch_render("B2:C2", "#ffffff", "#000000"))
        got = rf.measure_crop(render, "B2:C2", self.tmp / "crops" / "x.png")
        self.assertEqual(got["contrast"], 21.0)
        self.assertEqual(sorted(got["colours"]), ["#000000", "#FFFFFF"])
        flat = rf.measure_crop(render, "H8", self.tmp / "crops" / "flat.png")
        self.assertEqual(flat["contrast"], 1.0)
        with self.assertRaises(FileNotFoundError):
            rf.measure_crop(self.tmp / "none.png", "B2", self.tmp / "y.png")
        with self.assertRaises(ValueError):
            rf.measure_crop(render, "Z9", self.tmp / "y.png")
        (self.tmp / "bad.png").write_text("not an image", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "not an image"):
            rf.measure_crop(self.tmp / "bad.png", "B2", self.tmp / "y.png")

    def test_first_read_passes_at_two_of_three(self) -> None:
        elsewhere = {"first": {"name": "title", "cells": "B2:G3"}}
        readers = _readers(cold=({}, elsewhere, {"first": {"name": "line", "cells": "D5"}}))
        read = rf.first_read(readers, FACTS)
        self.assertEqual((read["focal"], read["matched"], read["readers"], read["pass"]), ("A5:H5", 2, 3, True))
        self.assertEqual(read["intent_first"], "the tide line across the lower third")
        self.assertEqual(read["brief"], BRIEF)
        self.assertEqual([entry["matched"] for entry in read["reads"]], [True, False, True])
        self.assertEqual(read["reads"][1]["first"], {"name": "title", "cells": "B2:G3"})
        self.assertEqual(
            set(read["reads"][0]), {"pid", "gist", "first", "order", "audience", "action", "first_too_wide", "matched"}
        )
        self.assertEqual(_by_class(self.derive(readers), "first-read-miss"), [])
        self.assertEqual(rf.eye_results(readers, FACTS)["T10"], "pass")

        # One of three is a miss, and the finding says where the others looked.
        readers = _readers(cold=({}, elsewhere, elsewhere))
        (finding,) = _by_class(self.derive(readers), "first-read-miss")
        self.assertEqual((finding["severity"], finding["rule"], finding["witnesses"]), ("major", "T10", 2))
        self.assertEqual(finding["key"], {"type": "subject", "value": "first"})
        self.assertEqual(finding["cells"], "B2:G3")
        self.assertIn("1 of 3 readers looked first at A5:H5.", finding["observed"])
        self.assertIn('"title" (B2:G3)', finding["observed"])
        self.assertNotIn("did not agree", finding["observed"])
        self.assertIn("intent.first: the tide line across the lower third.", finding["expected"])
        self.assertEqual(rf.eye_results(readers, FACTS)["T10"], "fail")

    def test_first_region_over_16_cells_is_scored_as_no_match(self) -> None:
        wide = {"first": {"name": "everything", "cells": "A1:H8"}}
        readers = _readers(cold=({}, wide, wide))
        read = rf.first_read(readers, FACTS)
        self.assertEqual([entry["first_too_wide"] for entry in read["reads"]], [False, True, True])
        self.assertEqual(
            (read["matched"], read["pass"]), (1, False), "A1:H8 contains the focal centre and still must not match"
        )
        (finding,) = _by_class(self.derive(readers), "first-read-miss")
        self.assertIn("too wide to single anything out", finding["observed"])
        self.assertIn("did not agree", finding["observed"])

    def test_first_read_miss_when_focal_absent(self) -> None:
        readers = _readers(brief={"first_element": {"cells": "absent"}})
        read = rf.first_read(readers, FACTS)
        self.assertEqual((read["focal"], read["matched"], read["pass"]), ("absent", 0, False))
        (finding,) = _by_class(self.derive(readers), "first-read-miss")
        self.assertTrue(finding["observed"].startswith("The element in intent.first was not found."))
        self.assertEqual(finding["witnesses"], 1)
        self.assertIn({"pid": BRIEF_READER, "field": "first_element"}, finding["sources"])

    def test_first_read_miss_states_readers_disagree(self) -> None:
        cold = tuple(
            {"first": {"name": name, "cells": cells}}
            for name, cells in (("title", "B2"), ("dot", "F7"), ("date", "B8"))
        )
        (finding,) = _by_class(self.derive(_readers(cold=cold)), "first-read-miss")
        self.assertIn("0 of 3 readers looked first at A5:H5.", finding["observed"])
        self.assertTrue(finding["observed"].endswith("The readers did not agree with each other."))
        self.assertEqual(len(finding["sources"]), 4)

    def test_first_read_is_not_judged_without_two_cold_readers_or_the_brief_reader(self) -> None:
        for readers in (_readers(cold=({}, None, None)), _readers(not_run=("brief",))):
            read = rf.first_read(readers, FACTS)
            self.assertIsNone(read["pass"])
            self.assertEqual(_by_class(self.derive(readers), "first-read-miss"), [])
            self.assertEqual(rf.eye_results(readers, FACTS)["T10"], "not_judged")

    def test_no_gist_needs_two_readers(self) -> None:
        lost = {"gist": "Cannot tell"}
        self.assertEqual(_by_class(self.derive(_readers(cold=(lost, {}, {}))), "no-gist"), [])
        (finding,) = _by_class(self.derive(_readers(cold=(lost, {}, lost))), "no-gist")
        self.assertEqual((finding["severity"], finding["witnesses"], finding["rule"]), ("major", 2, None))
        self.assertEqual(finding["key"], {"type": "subject", "value": "gist"})

    def test_intent_classes_break_motif_outside(self) -> None:
        brief = {
            "broken": {"declared": "not_visible", "others": [{"what": "dot cut by the frame", "cells": "H6"}]},
            "motif": [{"cells": "F5", "job": "marks low water"}, {"cells": "A1", "job": "no job"}],
            "outside": {"cells": "absent", "what": ""},
            "rules": {"A10": {"cells": "C4:D4", "what": "a green line"}, "A40": {"cells": "none_found", "what": ""}},
            "extra": [
                {"name": "slogan", "cells": "A8:C8", "kind": "text"},
                {"name": "gull", "cells": "G1", "kind": "object"},
                {"name": "star", "cells": "H1", "kind": "ornament"},
            ],
        }
        readers = _readers(brief=brief)
        found = {finding["class"]: finding for finding in self.derive(readers)}
        expected = {
            "break-not-visible": ("major", "T11", {"type": "subject", "value": "intent.broken"}),
            "motif-no-job": ("major", "T12", {"type": "cells", "value": "A1"}),
            "outside-absent": ("major", "T13", {"type": "subject", "value": "intent.outside"}),
            "rule-broken": ("major", "A10", {"type": "cells", "value": "C4:D4"}),
            "stray-text": ("major", "D10", {"type": "cells", "value": "A8:C8"}),
            "extra-object": ("nit", "D10", {"type": "cells", "value": "G1"}),
            "ornament": ("nit", "D10", {"type": "cells", "value": "H1"}),
            "other-break": ("nit", "T11", {"type": "cells", "value": "H6"}),
        }
        self.assertEqual(set(found), set(expected))
        for name, (severity, rule, key) in expected.items():
            self.assertEqual(
                (found[name]["severity"], found[name]["rule"], found[name]["key"]), (severity, rule, key), name
            )
        self.assertIn('"a green line"', found["rule-broken"]["observed"])
        results = rf.eye_results(readers, FACTS, list(found.values()))
        self.assertEqual(
            results,
            {"D10": "fail", "T10": "pass", "T11": "fail", "T12": "fail", "T13": "fail", "A10": "fail", "A40": "pass"},
        )

    def test_empty_motif_list_passes_t12(self) -> None:
        readers = _readers(brief={"motif": []})
        self.assertEqual(self.derive(readers), [])
        self.assertEqual(rf.eye_results(readers, FACTS)["T12"], "pass")

    def test_structure_classes_touch_emphasis_and_size_flip(self) -> None:
        structure = {
            "thumb_first": {"name": "dot", "cells": "F5"},
            "touches": [
                {"a": "title", "b": "date", "cells": "B4", "both_text": "yes"},
                {"a": "date line", "b": "frame", "cells": "B8", "both_text": "no"},
            ],
            "emphasis": [{"name": "title", "cells": "B2:G3", "devices": ["size", "weight", "capitals"]}],
        }
        found = {finding["class"]: finding for finding in self.derive(_readers(structure=structure))}
        self.assertEqual(set(found), {"text-touch", "touch", "over-emphasis", "size-flip"})
        self.assertEqual(
            [found[name]["severity"] for name in ("text-touch", "touch", "over-emphasis", "size-flip")],
            ["major", "nit", "nit", "nit"],
        )
        self.assertEqual(
            found["size-flip"]["key"], {"type": "cells", "value": "B2:G3"}, "the key is the cells of rank 1"
        )
        self.assertEqual(
            found["size-flip"]["sources"],
            [{"pid": STRUCTURE, "field": "thumb_first"}, {"pid": STRUCTURE, "field": "ranks"}],
        )

    def test_competing_first_is_nit_then_major_on_second_round(self) -> None:
        ties = {"ties": [{"name": "tide line", "cells": "A5:H5"}]}
        first = _record(_readers(structure=ties))
        (finding,) = first["findings"]
        self.assertEqual(
            (finding["class"], finding["severity"], finding["blocking"]), ("competing-first", "nit", False)
        )
        self.assertTrue(first["clean"], "one structure reader's word does not block")

        again = _record(
            _readers(structure={"ties": [{"name": "white band", "cells": "B5:G5"}]}), 2, earlier=[_decided(first)]
        )
        (finding,) = again["findings"]
        self.assertEqual((finding["severity"], finding["status"], finding["blocking"]), ("major", "new", True))
        self.assertFalse(again["clean"])

        elsewhere = _record(
            _readers(structure={"ties": [{"name": "dot", "cells": "F7"}]}), 2, earlier=[_decided(first)]
        )
        self.assertEqual(elsewhere["findings"][0]["severity"], "nit", "another place is another report")
        kept = _record(_readers(structure=ties), 2, earlier=[_decided(first, f1_1=KEEP)])
        self.assertEqual((kept["findings"][0]["severity"], kept["findings"][0]["status"]), ("nit", "settled"))
        # A class that does not promote stays a nit however often it is reported.
        touch = {"touches": [{"a": "date line", "b": "frame", "cells": "B8", "both_text": "no"}]}
        twice = _record(_readers(structure=touch), 2, earlier=[_decided(_record(_readers(structure=touch)))])
        self.assertEqual(twice["findings"][0]["severity"], "nit")

    def test_things_swap_effects_are_counters_not_findings(self) -> None:
        things = [{"name": f"shape {i}", "cells": "A1", "job": "sets_place_or_mood"} for i in range(5)]
        cold = ({"things": things}, {"things": things[:2]}, {"things": []})
        structure = {
            "effects": {"shadows": 4, "glows": 2, "gradients": 1, "outlines": 0, "rounded_boxes": 3, "badges": 1}
        }
        brief = {"swap": [{"name": "tide line", "cells": "A5:H5"}, {"name": "dot", "cells": "F5"}]}
        record = _record(_readers(cold=cold, structure=structure, brief=brief))
        self.assertEqual(record["findings"], [])
        self.assertTrue(record["clean"])
        want = {"things_median": 2, "effects_total": 11, "swap": 2, "type_faces": 2, "type_sizes": 2}
        self.assertEqual(record["counters"], {**want, "round_1": {"things_median": 2, "effects_total": 11, "swap": 2}})
        self.assertEqual(record["printed"]["swap"], brief["swap"])
        self.assertEqual([entry["count"] for entry in record["printed"]["things"]], [5, 2, 0])
        self.assertEqual(record["printed"]["thumb_text"][0], {"pid": COLD_A, "words": ["TIDE LINE"]})

        later = _record(_readers(), 2, earlier=[_decided(record)])
        self.assertEqual(later["counters"]["effects_total"], 1)
        self.assertEqual(later["counters"]["round_1"], {"things_median": 2, "effects_total": 11, "swap": 2})
        half = rf.counters(
            _readers(cold=({"things": things}, {"things": things[:2]}, None), not_run=("structure", "brief"))
        )
        self.assertEqual(
            (half["things_median"], half["effects_total"], half["swap"], half["type_faces"]), (3.5, None, None, None)
        )

    def test_no_job_and_unknown_things_need_two_witnesses(self) -> None:
        idle = {
            "things": [{"name": "grey bar", "cells": "C7:D7", "job": "none_visible"}],
            "unknown": [{"cells": "H2", "looks_like": "a smudge"}],
        }
        near = {
            "things": [{"name": "bar", "cells": "C7:E7", "job": "None visible"}],
            "unknown": [{"cells": "A8", "looks_like": "a blot"}],
        }
        record = _record(_readers(cold=(idle, near, {})))
        (finding,) = record["findings"]
        self.assertEqual((finding["class"], finding["severity"], finding["witnesses"]), ("no-visible-job", "major", 2))
        self.assertEqual(
            finding["sources"], [{"pid": COLD_A, "field": "things[0]"}, {"pid": COLD_B, "field": "things[0]"}]
        )
        self.assertIn('"grey bar", "bar"', finding["observed"])
        single = record["printed"]["single_reports"]
        self.assertEqual(
            [(entry["class"], entry["cells"], entry["pid"]) for entry in single],
            [("unidentified", "H2", COLD_A), ("unidentified", "A8", COLD_B)],
        )

        both = _record(_readers(cold=(idle, {**near, "unknown": [{"cells": "H2", "looks_like": "a mark"}]}, {})))
        self.assertEqual([f["class"] for f in both["findings"]], ["no-visible-job", "unidentified"])
        self.assertEqual(both["printed"]["single_reports"], [])

    def test_eye_results_not_judged_when_brief_not_run(self) -> None:
        record = _record(_readers(not_run=("brief",)))
        self.assertEqual(set(record["eye_results"].values()), {"not_judged"})
        self.assertEqual(list(record["eye_results"]), ["D10", "T10", "T11", "T12", "T13", "A10", "A40"])
        self.assertEqual(record["lenses"], {"cold": "completed", "structure": "completed", "brief": "not_run"})
        self.assertEqual(
            (record["blocking"], record["clean"]), (0, False), "a lens that did not run is never a clean lens"
        )
        row = record["reviewers"][-1]
        self.assertEqual((row["status"], row["error"]), ("not_run", "no reply was saved"))
        # One cold reader is not the cold lens.
        record = _record(_readers(cold=({}, None, None)))
        self.assertEqual((record["lenses"]["cold"], record["clean"]), ("not_run", False))
        self.assertEqual(record["eye_results"]["T10"], "not_judged")
        self.assertEqual(record["eye_results"]["T11"], "pass")
        # A spec without an intent row leaves its rule unjudged and raises nothing for it.
        facts = {**FACTS, "intent": {"first": FACTS["intent"]["first"]}}
        packet = _packet("brief", pid=BRIEF_READER, intent_keys=["first"])
        result = rp.check_reply("brief", json.dumps(_brief_reply(packet, extra=[])), packet)
        self.assertEqual(result["status"], "completed")
        readers = [*_readers()[:4], {"pid": BRIEF_READER, "lens": "brief", "instance": "a", **result}]
        self.assertEqual(rf.derive_findings(readers, facts), [])
        results = rf.eye_results(readers, facts)
        self.assertEqual(
            (results["T10"], results["T11"], results["T12"], results["T13"]),
            ("pass", "not_judged", "not_judged", "not_judged"),
        )

    def test_text_wrong_fails_the_stage_rule_even_when_the_brief_reader_finds_everything(self) -> None:
        blank = {"text": []}
        record = _record(_readers(cold=(blank, blank, {})))
        self.assertEqual([f["class"] for f in record["findings"]], ["text-wrong", "text-wrong"])
        self.assertEqual(record["eye_results"]["D10"], "fail")

    def test_kept_finding_is_settled_in_later_round(self) -> None:
        touch = {"touches": [{"a": "title", "b": "date", "cells": "B4:C4", "both_text": "yes"}]}
        first = _record(_readers(structure=touch))
        self.assertEqual((first["findings"][0]["id"], first["blocking"]), ("f1.1", 1))
        kept = _decided(first, f1_1=KEEP)

        near = {"touches": [{"a": "heading", "b": "day", "cells": "B4", "both_text": "yes"}]}
        second = _record(_readers(structure=near), 2, earlier=[kept])
        (finding,) = second["findings"]
        self.assertEqual(
            (finding["status"], finding["ref"], finding["blocking"], finding["raised_again"]),
            ("settled", "f1.1", False, 1),
        )
        self.assertEqual((second["blocking"], second["clean"]), (0, True))
        self.assertEqual(
            second["counts"],
            {"blocker": 0, "major": 0, "nit": 0, "settled": 1, "reopened": 0, "regressions": 0, "stuck": 0},
        )

        # The keep still holds a round later, when the round between took no decision on it.
        third = _record(_readers(structure=touch), 3, earlier=[kept, _decided(second)])
        self.assertEqual(
            (third["findings"][0]["status"], third["findings"][0]["ref"], third["findings"][0]["raised_again"]),
            ("settled", "f1.1", 2),
        )
        # The same class at another place is a new finding, and so is another class at the same place.
        far = {"touches": [{"a": "title", "b": "date", "cells": "G8", "both_text": "yes"}]}
        self.assertEqual(_record(_readers(structure=far), 2, earlier=[kept])["findings"][0]["status"], "new")
        other = {"touches": [{"a": "title", "b": "frame", "cells": "B4", "both_text": "no"}]}
        self.assertEqual(_record(_readers(structure=other), 2, earlier=[kept])["findings"][0]["status"], "new")
        # A much larger region does not match a kept one (the size guard).
        large = {"touches": [{"a": "title", "b": "date", "cells": "A1:H8", "both_text": "yes"}]}
        self.assertEqual(_record(_readers(structure=large), 2, earlier=[kept])["findings"][0]["status"], "new")
        # A question is not a decision: nothing is settled by it.
        asked = _decided(first, f1_1={"decision": "ask", "question": "Is this touch wanted?"})
        self.assertEqual(_record(_readers(structure=touch), 2, earlier=[asked])["findings"][0]["status"], "new")

    def test_rule_broken_matches_earlier_rounds_only_under_the_same_rule(self) -> None:
        def broken(rule: str) -> dict[str, Any]:
            rules = {name: {"cells": "none_found", "what": ""} for name in ("A10", "A40")}
            return {"rules": {**rules, rule: {"cells": "C4", "what": "a green line"}}}

        first = _record(_readers(brief=broken("A10")))
        kept = _decided(first, f1_1=KEEP)
        self.assertEqual(_record(_readers(brief=broken("A10")), 2, earlier=[kept])["findings"][0]["status"], "settled")
        self.assertEqual(_record(_readers(brief=broken("A40")), 2, earlier=[kept])["findings"][0]["status"], "new")

    def test_fixed_finding_raised_again_is_reopened_and_blocks(self) -> None:
        absent = {"outside": {"cells": "absent", "what": ""}}
        first = _record(_readers(brief=absent))
        second = _record(_readers(brief=absent), 2, earlier=[_decided(first, f1_1=FIX)])
        (finding,) = second["findings"]
        self.assertEqual(
            (finding["status"], finding["ref"], finding["blocking"], finding["failed_fixes"]),
            ("reopened", "f1.1", True, 1),
        )
        self.assertEqual((second["blocking"], second["clean"]), (1, False))
        self.assertEqual((second["counts"]["reopened"], second["counts"]["stuck"]), (1, 0))

        earlier = [_decided(first, f1_1=FIX), _decided(second, f2_1=FIX)]
        third = _record(_readers(brief=absent), 3, earlier=earlier)
        (finding,) = third["findings"]
        self.assertEqual((finding["status"], finding["ref"], finding["failed_fixes"]), ("reopened", "f2.1", 2))
        self.assertEqual(third["counts"]["stuck"], 1, "raised three times and fixed twice")
        # The latest decision wins: a keep in round 2 settles it, whatever round 1 decided.
        earlier = [_decided(first, f1_1=FIX), _decided(second, f2_1=KEEP)]
        self.assertEqual(_record(_readers(brief=absent), 3, earlier=earlier)["findings"][0]["status"], "settled")

    def test_regression_needs_overlap_with_changed_cells(self) -> None:
        quiet = _record(_readers())
        touch = {"touches": [{"a": "title", "b": "date", "cells": "B4:C4", "both_text": "yes"}]}

        def second(
            changed: str | None, earlier: list[dict[str, Any]], structure: dict[str, Any] = touch
        ) -> dict[str, Any]:
            diff = None if changed is None else {"changed_pct": 3.0, "changed_cells": changed, "size_mismatch": False}
            return _record(_readers(structure=structure), 2, earlier=earlier, diff_prev=diff)

        hit = second("C4:E6", [_decided(quiet)])
        self.assertTrue(hit["findings"][0]["regression"])
        self.assertEqual(hit["counts"]["regressions"], 1)
        self.assertFalse(second("F6:H8", [_decided(quiet)])["findings"][0]["regression"], "no overlap")
        self.assertFalse(second(None, [_decided(quiet)])["findings"][0]["regression"], "nothing changed")
        # A nit is never a regression, and neither is a finding that came back after a fix.
        nit = {"touches": [{"a": "date", "b": "frame", "cells": "B4", "both_text": "no"}]}
        self.assertFalse(second("A1:H8", [_decided(quiet)], nit)["findings"][0]["regression"])
        before = _record(_readers(structure=touch))
        self.assertFalse(second("A1:H8", [_decided(before, f1_1=FIX)])["findings"][0]["regression"])
        # The lens did not run the round before: its finding is not new evidence of a change.
        blind = _record(_readers(not_run=("structure",)))
        self.assertFalse(second("A1:H8", [_decided(blind)])["findings"][0]["regression"])
        # A finding without a place cannot be tied to the change.
        gist = _record(
            _readers(cold=({"gist": "cannot tell"},) * 3),
            2,
            earlier=[_decided(quiet)],
            diff_prev={"changed_cells": "A1:H8"},
        )
        self.assertFalse(gist["findings"][0]["regression"])

    def test_every_finding_lists_its_sources(self) -> None:
        render = self.tmp / "S1.png"
        render.write_bytes(_patch_render("F8:H8", "#777777", "#aaaaaa"))
        loud = {
            "gist": "cannot tell",
            "first": {"name": "title", "cells": "B2"},
            "text": [],
            "unreadable": [{"cells": "F8:H8", "reason": "too_small"}],
        }
        loud["things"] = [{"name": "bar", "cells": "C7", "job": "none_visible"}]
        loud["unknown"] = [{"cells": "H2", "looks_like": "a smudge"}]
        structure = {
            "thumb_first": {"name": "dot", "cells": "F5"},
            "ties": [{"name": "tide line", "cells": "A5:H5"}],
            "touches": [
                {"a": "t", "b": "d", "cells": "B4", "both_text": "yes"},
                {"a": "d", "b": "frame", "cells": "B8", "both_text": "no"},
            ],
            "emphasis": [{"name": "title", "cells": "B2:G3", "devices": ["size", "weight", "capitals"]}],
        }
        brief = {
            "broken": {"declared": "not_visible", "others": [{"what": "rotated date", "cells": "H6"}]},
            "motif": [{"cells": "A1", "job": "no job"}],
            "outside": {"cells": "absent", "what": ""},
            "required": {**dict.fromkeys(_packet("brief")["required_ids"], "B2:G3"), "o1": "absent"},
            "rules": {"A10": {"cells": "C4", "what": "a green line"}, "A40": {"cells": "none_found", "what": ""}},
            "extra": [
                {"name": "slogan", "cells": "A8", "kind": "text"},
                {"name": "gull", "cells": "G1", "kind": "object"},
                {"name": "star", "cells": "H1", "kind": "ornament"},
            ],
        }
        readers = _readers(cold=(loud, loud, loud), structure=structure, brief=brief)
        record = _record(readers, render=render, round_dir=self.tmp / "round-01")
        found = record["findings"]
        self.assertEqual({finding["class"] for finding in found}, set(rf.CLASSES) - {"purpose-mismatch"})
        replies = {reader["pid"]: reader["reply"] for reader in readers}
        for finding in found:
            self.assertTrue(finding["sources"], finding["class"])
            for source in finding["sources"]:
                self.assertIn(source["pid"], replies, finding["class"])
                self.assertIn(re.split(r"[.\[]", source["field"])[0], replies[source["pid"]], finding["class"])
            self.assertTrue(finding["observed"] and finding["expected"], finding["class"])
            self.assertNotIn("{", finding["expected"], finding["class"])
        # Ids follow severity, then class, then key; blocking is every blocker and major.
        self.assertEqual([finding["id"] for finding in found], [f"f1.{k}" for k in range(1, len(found) + 1)])
        order = [(rf.SEVERITIES.index(finding["severity"]), finding["class"]) for finding in found]
        self.assertEqual(order, sorted(order))
        self.assertEqual(record["blocking"], sum(finding["severity"] != "nit" for finding in found))
        self.assertEqual(record["counts"]["blocker"] + record["counts"]["major"], record["blocking"])
        self.assertEqual(
            set(found[0]),
            {
                "id",
                "class",
                "rule",
                "severity",
                "key",
                "cells",
                "witnesses",
                "sources",
                "observed",
                "expected",
                "measured",
                "lens",
                "status",
                "ref",
                "regression",
                "failed_fixes",
                "raised_again",
                "blocking",
            },
        )

    def test_two_reports_of_one_issue_in_a_round_become_one_finding(self) -> None:
        extra = [
            {"name": "slogan", "cells": "A8:B8", "kind": "text"},
            {"name": "tag line", "cells": "A8", "kind": "text"},
            {"name": "url", "cells": "H1", "kind": "text"},
        ]
        found = self.derive(_readers(brief={"extra": extra}))
        self.assertEqual([(f["key"]["value"], f["witnesses"]) for f in found], [("A8:B8", 1), ("H1", 1)])
        self.assertEqual(
            found[0]["sources"],
            [{"pid": BRIEF_READER, "field": "extra[0]"}, {"pid": BRIEF_READER, "field": "extra[1]"}],
        )
        self.assertIn('"slogan"', found[0]["observed"])
        self.assertIn('"tag line"', found[0]["observed"])

    def test_same_inputs_give_the_same_record(self) -> None:
        ties = {"ties": [{"name": "tide line", "cells": "A5:H5"}]}
        make = lambda: _record(_readers(cold=({"gist": "cannot tell"},) * 3, structure=ties))  # noqa: E731
        self.assertEqual(json.dumps(make(), sort_keys=True), json.dumps(make(), sort_keys=True))
        self.assertNotIn('"at"', json.dumps(make()), "a findings record holds no time")

    def test_round_facts_come_from_the_spec_and_are_plain_data(self) -> None:
        self.assertEqual(FACTS["scene"], "S1")
        self.assertEqual(FACTS["intent_rules"], {"first": "T10", "broken": "T11", "motif": "T12", "outside": "T13"})
        self.assertEqual((FACTS["stage_rule"], FACTS["project_rules"]), ("D10", ["A10", "A40"]))
        self.assertEqual([entry["id"] for entry in FACTS["required"]], ["t1", "t2", "t3", "o1", "o2", "o3"])
        self.assertEqual(
            [entry["kind"] for entry in FACTS["required"]], ["literal", "literal", "role", "object", "object", "object"]
        )
        self.assertEqual(FACTS["project_rules"], _packet("brief")["rules"])
        self.assertEqual(json.loads(json.dumps(FACTS)), FACTS)
        bare = rf.round_facts(_spec(intent_motif=None, essay_brief=None), "S1")
        self.assertEqual((list(bare["intent"]), bare["brief"]), (["first", "broken", "outside"], None))
        with self.assertRaises(ValueError):
            rf.round_facts(SPEC, "S9")
        with self.assertRaises(ValueError):
            rf.round_facts({"tokens": "x"}, "S1")

    def test_wrongly_shaped_inputs_are_value_errors(self) -> None:
        good = _readers()
        record = _record(good)
        junk: tuple[Any, ...] = (
            None,
            3,
            "x",
            {},
            [None],
            [{}],
            {"round": "1"},
            [{"pid": 1}],
            {"findings": 3, "round": 1},
        )
        calls = [
            lambda value: rf.derive_findings(value, FACTS),
            lambda value: rf.derive_findings(good, value),
            lambda value: rf.derive_findings([{**good[0], "reply": value}, *good[1:]], FACTS),
            lambda value: rf.derive_findings(
                [{**good[0], "reply": {**good[0]["reply"], "text": value}}, *good[1:]], FACTS
            ),
            lambda value: rf.derive_findings(
                [*good[:4], {**good[4], "reply": {**good[4]["reply"], "required": value}}], FACTS
            ),
            lambda value: rf.first_read(value, FACTS),
            lambda value: rf.first_read([{**good[0], "reply": {"first": value}}, *good[1:]], FACTS),
            lambda value: rf.eye_results(value, FACTS),
            lambda value: rf.counters([*good[:3], {**good[3], "reply": {"effects": value}}, good[4]]),
            lambda value: rf.printed_answers(value),
            lambda value: rf.lens_status(value),
            lambda value: rf.match_earlier(value, []),
            lambda value: rf.match_earlier([], [value]),
            lambda value: (
                rf.match_earlier([], [{"round": 1, "findings": record, "decisions": value}])
                if value is not None
                else rf.match_earlier(3)
            ),
            lambda value: (
                rf.match_earlier(record["findings"], [], diff_prev=value) if value is not None else rf.match_earlier(3)
            ),
            lambda value: rf.number_findings(value, 1),
            lambda value: rf.finding_counts(value),
            lambda value: rf.render_report(value),
            lambda value: rf.render_report(record, value) if value is not None else rf.render_report(None),
            lambda value: rf.validate_decisions({}, value),
            lambda value: rf.compare_spec_reads(value, value),
            lambda value: rf.render_spec_read(value),
            lambda value: (
                rf.build_findings(good, FACTS, target=value, round_no=1, png_sha256="a", spec_hash="b")
                if not isinstance(value, str)
                else rf.build_findings(good, FACTS, target="m", round_no=0, png_sha256="a", spec_hash="b")
            ),
            lambda value: rf.build_findings(
                good, FACTS, target="m", round_no=2, png_sha256="a", spec_hash="b", earlier=[value]
            ),
        ]
        # Junk inside one reply field may read as "nothing listed", and a diff with no changed cells as "no change".
        inside_a_reply = (3, 4, 6, 8, 14)
        for number, call in enumerate(calls):
            for value in junk:
                # Whatever the value, the only error a caller ever has to catch is ValueError.
                try:
                    call(value)
                except ValueError:
                    continue
                self.assertTrue(number in inside_a_reply or value == {}, f"call {number} took {value!r}")
        with self.assertRaises(ValueError):
            rf.number_findings([], 0)
        self.assertEqual(rf.derive_findings([], FACTS), [], "no reader, no finding")
        self.assertEqual(rf.lens_status([]), dict.fromkeys(("cold", "structure", "brief"), "not_run"))
        with self.assertRaisesRegex(ValueError, "listed twice"):
            rf.lens_status([good[0], good[0]])
        with self.assertRaisesRegex(ValueError, "must come before round 1"):
            _record(good, 1, earlier=[_decided(record)])


class DecisionTests(unittest.TestCase):
    """The author's decisions file: what cannot be read (exit 2) and what breaks a rule (exit 1)."""

    def setUp(self) -> None:
        structure = {
            "ties": [{"name": "tide line", "cells": "A5:H5"}],
            "touches": [
                {"a": "title", "b": "date", "cells": "B4", "both_text": "yes"},
                {"a": "date", "b": "frame", "cells": "B8", "both_text": "no"},
            ],
        }
        required = {**dict.fromkeys(_packet("brief")["required_ids"], "B2:G3"), "o1": "absent"}
        self.record = _record(_readers(structure=structure, brief={"required": required}))
        self.ids = {finding["class"]: finding["id"] for finding in self.record["findings"]}
        self.assertEqual(
            self.ids, {"required-missing": "f1.1", "text-touch": "f1.2", "competing-first": "f1.3", "touch": "f1.4"}
        )

    def check(self, decisions: dict[str, Any] | None = None, **top: Any) -> dict[str, Any]:
        base = {"f1.1": dict(FIX), "f1.2": dict(KEEP)}
        return rf.validate_decisions(
            {"round": 1, "purpose_match": True, "decisions": {**base, **(decisions or {})}, **top}, self.record
        )

    def assertProblem(self, result: dict[str, Any], kind: int, item: str | None, text: str) -> None:
        self.assertFalse(result["ok"])
        self.assertIsNone(result["decisions"])
        self.assertEqual(result["exit"], kind, result["errors"])
        hits = [e for e in result["errors"] if e["id"] == item and text in e["error"] and e["exit"] == kind]
        self.assertTrue(hits, result["errors"])

    def test_valid_decisions_give_the_canonical_record(self) -> None:
        nit = {"f1.4": {"decision": "keep", "reason": "  The date sits on the edge on purpose. ", "note": "x"}}
        result = self.check(nit, comment="for the next agent")
        self.assertEqual((result["ok"], result["exit"], result["errors"]), (True, 0, []))
        self.assertEqual(result["counts"], {"fix": 1, "keep": 2, "ask": 0})
        self.assertIs(result["purpose_match"], True)
        self.assertEqual(result["ignored_keys"], ["comment", "f1.4.note"])
        self.assertEqual(
            result["decisions"],
            {
                "round": 1,
                "purpose_match": True,
                "decisions": {
                    "f1.1": FIX,
                    "f1.2": KEEP,
                    "f1.4": {"decision": "keep", "reason": "The date sits on the edge on purpose."},
                },
            },
        )
        # The order of the entries in the file does not change the record.
        swapped = rf.validate_decisions(
            {"decisions": {"f1.2": KEEP, "f1.1": FIX}, "purpose_match": True, "round": 1}, self.record
        )
        self.assertEqual(json.dumps(swapped["decisions"]), json.dumps(self.check()["decisions"]))
        ask = self.check(
            {
                "f1.2": {"decision": "ask", "question": "Should the title touch the date?"},
                "f1.1": {**FIX, "cells": "A2:H7"},
            }
        )
        self.assertEqual((ask["ok"], ask["counts"]), (True, {"fix": 1, "keep": 0, "ask": 1}))
        self.assertEqual(ask["decisions"]["decisions"]["f1.1"]["cells"], "A2:H7")

    def test_files_that_cannot_be_read_are_the_exit_2_kind(self) -> None:
        for bad in (None, [], "text", 3):
            self.assertProblem(rf.validate_decisions(bad, self.record), 2, None, "not one JSON object")
        self.assertProblem(self.check(round=2), 2, None, "'round' must be 1")
        self.assertProblem(rf.validate_decisions({"decisions": {}}, self.record), 2, None, "'round' must be 1")
        self.assertProblem(self.check(round=True), 2, None, "'round' must be 1")
        not_object = rf.validate_decisions({"round": 1, "purpose_match": True, "decisions": []}, self.record)
        self.assertProblem(not_object, 2, None, "'decisions' must be an object")
        self.assertProblem(self.check(purpose_match="yes"), 2, None, "'purpose_match' must be true or false")
        self.assertProblem(self.check({"f9.9": dict(FIX)}), 2, "f9.9", "is not a finding of round 1")
        self.assertProblem(self.check({"f1.2": "keep"}), 2, "f1.2", "must be an object")
        self.assertProblem(
            self.check({"f1.2": {"decision": "defer"}}), 2, "f1.2", "'decision' must be one of: fix, keep, ask"
        )
        self.assertProblem(self.check({"f1.2": {"reason": "x"}}), 2, "f1.2", "'decision' must be one of")
        self.assertProblem(self.check({"f1.1": {"decision": "fix", "change": 12}}), 2, "f1.1", "'change' must be text")

    def test_severity_key_anywhere_is_the_exit_2_kind(self) -> None:
        self.assertProblem(self.check({"f1.2": {**KEEP, "severity": "nit"}}), 2, "f1.2", "Nobody regrades a finding")
        self.assertProblem(self.check(severity="nit"), 2, None, "Nobody regrades a finding")
        self.assertProblem(self.check({"f1.2": {**KEEP, "meta": [{"severity": "nit"}]}}), 2, "f1.2", "Nobody regrades")

    def test_broken_rules_are_the_exit_1_kind(self) -> None:
        missing = rf.validate_decisions({"round": 1, "purpose_match": True, "decisions": {"f1.1": FIX}}, self.record)
        self.assertProblem(missing, 1, "f1.2", "has no decision")
        self.assertProblem(self.check({"f1.1": {"decision": "fix"}}), 1, "f1.1", "A fix needs 'change'")
        self.assertProblem(
            self.check({"f1.1": {"decision": "fix", "change": "move it"}}), 1, "f1.1", "at least 10 characters"
        )
        self.assertProblem(self.check({"f1.1": {**FIX, "cells": "middle"}}), 1, "f1.1", "'cells' must be a cell")
        self.assertProblem(
            self.check({"f1.2": {"decision": "keep", "user_words": "Leave it."}}), 1, "f1.2", "A keep needs 'reason'"
        )
        self.assertProblem(
            self.check({"f1.2": {"decision": "keep", "reason": "It is fine."}}), 1, "f1.2", "needs 'user_words'"
        )
        self.assertProblem(self.check({"f1.2": {**KEEP, "user_words": "   "}}), 1, "f1.2", "needs 'user_words'")
        self.assertProblem(
            self.check({"f1.1": {"decision": "keep", "reason": "Not needed."}}), 1, "f1.1", "Keeping a blocker"
        )
        # A class marked for the user needs the user's words even while it is a nit.
        self.assertProblem(
            self.check({"f1.3": {"decision": "keep", "reason": "Two heavy things."}}),
            1,
            "f1.3",
            "Keeping a nit competing-first",
        )
        self.assertTrue(self.check({"f1.3": dict(KEEP)})["ok"])
        self.assertProblem(self.check({"f1.2": {"decision": "ask"}}), 1, "f1.2", "ends in '?'")
        self.assertProblem(
            self.check({"f1.2": {"decision": "ask", "question": "Keep the touch."}}), 1, "f1.2", "ends in '?'"
        )
        # Unreadable beats a broken rule: the exit is the worse of the two.
        both = self.check({"f1.1": {"decision": "fix"}, "f0.0": dict(FIX)})
        self.assertEqual((both["exit"], sorted({e["exit"] for e in both["errors"]})), (2, [1, 2]))

    def test_purpose_match_rules(self) -> None:
        entries = {"f1.1": FIX, "f1.2": KEEP}
        missing = rf.validate_decisions({"round": 1, "decisions": entries}, self.record)
        self.assertProblem(missing, 1, None, "'purpose_match' is missing")
        no_entry = rf.validate_decisions({"round": 1, "purpose_match": False, "decisions": entries}, self.record)
        self.assertProblem(no_entry, 1, "purpose", "add a 'purpose' entry")
        self.assertProblem(self.check({"purpose": dict(KEEP)}, purpose_match=False), 1, "purpose", "cannot be kept")
        self.assertProblem(self.check({"purpose": dict(FIX)}), 1, "purpose", "only taken when 'purpose_match' is false")
        for entry in (FIX, {"decision": "ask", "question": "Is this a poster or a cover?"}):
            result = self.check({"purpose": dict(entry)}, purpose_match=False)
            self.assertTrue(result["ok"], result["errors"])
            self.assertIs(result["purpose_match"], False)
            self.assertEqual(list(result["decisions"]["decisions"]), ["f1.1", "f1.2", "purpose"])
        # When the cold lens did not run there is no gist to compare, so nothing is asked.
        record = _record(_readers(cold=({}, None, None)))
        result = rf.validate_decisions({"round": 1, "decisions": {}}, record)
        self.assertEqual((result["ok"], result["decisions"]), (True, {"round": 1, "decisions": {}}))

    def test_decision_on_a_settled_finding_is_the_exit_1_kind(self) -> None:
        touch = {"touches": [{"a": "title", "b": "date", "cells": "B4", "both_text": "yes"}]}
        first = _record(_readers(structure=touch))
        second = _record(_readers(structure=touch), 2, earlier=[_decided(first, f1_1=KEEP)])
        self.assertEqual(second["findings"][0]["status"], "settled")
        result = rf.validate_decisions({"round": 2, "purpose_match": True, "decisions": {"f2.1": dict(KEEP)}}, second)
        self.assertProblem(result, 1, "f2.1", "settled by an earlier keep")
        self.assertTrue(rf.validate_decisions({"round": 2, "purpose_match": True, "decisions": {}}, second)["ok"])

    def test_a_promoted_nit_needs_a_decision_and_the_users_words_to_keep(self) -> None:
        ties = {"ties": [{"name": "tide line", "cells": "A5:H5"}]}
        second = _record(_readers(structure=ties), 2, earlier=[_decided(_record(_readers(structure=ties)))])
        self.assertEqual(second["findings"][0]["severity"], "major")
        none = rf.validate_decisions({"round": 2, "purpose_match": True, "decisions": {}}, second)
        self.assertProblem(none, 1, "f2.1", "This major finding has no decision")
        self.assertTrue(rf.keep_needs_user_words(second["findings"][0]))
        self.assertFalse(rf.keep_needs_user_words(self.record["findings"][3]))

    def test_any_decisions_value_gives_a_result_and_never_raises(self) -> None:
        values: tuple[Any, ...] = (
            None,
            0,
            "",
            [],
            {},
            [1],
            {"a": None},
            True,
            1.5,
            "fix",
            {"decision": []},
            {"decision": {}},
        )
        for top in values:
            self.assertIn(rf.validate_decisions(top, self.record)["exit"], (1, 2), repr(top))
            for key in ("round", "purpose_match", "decisions"):
                result = rf.validate_decisions(
                    {"round": 1, "purpose_match": True, "decisions": {}, key: top}, self.record
                )
                self.assertIn(result["exit"], (1, 2), (key, top))
            for item in ("f1.1", "purpose", "zz"):
                self.assertIn(self.check({item: top})["exit"], (1, 2), (item, top))
                for field in ("decision", "change", "reason", "user_words", "question", "cells"):
                    self.assertIn(
                        self.check({item: {**FIX, **KEEP, field: top}})["exit"], (0, 1, 2), (item, field, top)
                    )


class ReportTests(_TempFolder):
    """report.md: its sections, their order, and the same bytes for the same inputs."""

    SECTIONS = [
        "## Reviewer status",
        "## First read",
        "## Counters",
        "## Findings",
        "## Settled and raised again",
        "## Eye rules",
    ]
    AFTER = ["## Decisions", "## Kept on the user's words"]

    def records(self) -> tuple[dict[str, Any], dict[str, Any]]:
        touch = {
            "touches": [
                {"a": "title", "b": "date", "cells": "B4", "both_text": "yes"},
                {"a": "date", "b": "frame", "cells": "B8", "both_text": "no"},
            ]
        }
        cold = (
            {"unknown": [{"cells": "H2", "looks_like": "a smudge"}]},
            {"first": {"name": "title", "cells": "B2:G3"}},
            {"first": {"name": "everything", "cells": "A1:H8"}},
        )
        first = _record(_readers(structure=touch))
        render = self.tmp / "S1.png"
        render.write_bytes(_patch_render("F8:H8", "#777777", "#aaaaaa"))
        cold = tuple({**over, "unreadable": [{"cells": "F8:H8", "reason": "too_small"}]} for over in cold)
        second = _record(
            _readers(cold=cold, structure=touch),
            2,
            earlier=[_decided(first, f1_1=KEEP)],
            render=render,
            round_dir=self.tmp / "round-02",
            gate={"tier0_pass": True, "measure": {"passed": 7, "failed": 0, "not_measured": 0, "not_applicable": 1}},
        )
        return first, second

    def headings(self, text: str) -> list[str]:
        return [line for line in text.splitlines() if line.startswith("## ")]

    def test_sections_are_present_and_in_order(self) -> None:
        _, record = self.records()
        text = rf.render_report(record)
        self.assertEqual(self.headings(text), self.SECTIONS)
        self.assertTrue(
            text.startswith(
                "# Review of main, round 2\n\nRender abababababab. Spec b64a5162111c. This round is not clean: 2 blocking."
            )
        )
        self.assertTrue(text.endswith("\n") and not text.endswith("\n\n"))
        self.assertIn("| measure | passed | not measured: 0, not applicable: 1 |", text)
        self.assertIn(f"| cold a ({COLD_A}) | completed |  |", text)
        # First read: every reader's own words, then the brief, the intent and the score.
        self.assertIn('  - gist: "This is a poster for a night field study on a coast."', text)
        self.assertIn('  - first: "everything" A1:H8 (wider than 16 cells: counts as no match)', text)
        self.assertIn(f'- essay.brief: "{BRIEF}"', text)
        self.assertIn('- intent.first: "the tide line across the lower third"', text)
        self.assertIn("- focal cells, from the brief reader: A5:H5", text)
        self.assertIn("- 1 of 3 matched. The first read does not pass.", text)
        self.assertIn("| effects in the whole image | 1 | 1 |", text)
        # Findings: blockers, then majors, then nits, each with what the design lists.
        self.assertLess(text.index("### Blocker"), text.index("### Major"))
        self.assertLess(text.index("### Major"), text.index("### Nit"))
        self.assertIn("- **f2.1** unreadable-text (new, blocks)", text)
        self.assertIn("  - measured: contrast", text)
        self.assertIn("crop round-02/crops/f2.1.png", text)
        self.assertIn("- **f2.3** text-touch (settled, matches f1.1)", text)
        self.assertIn(f"  - sources: {STRUCTURE} touches\\[0]", text)
        self.assertIn(f'- unidentified at H2: "a smudge" (reader {COLD_A})', text)
        self.assertIn("| f2.3 | f1.1 | 1 |", text)
        self.assertIn("| T10 | fail |", text)
        for finding in record["findings"]:
            self.assertIn(f"**{finding['id']}** {finding['class']}", text)
            self.assertIn(f"  - observed: {finding['observed']}", text)

    def test_after_resolve_two_sections_follow(self) -> None:
        _, record = self.records()
        entries = {
            "f2.1": {**FIX, "cells": "F8:H8"},
            "f2.2": dict(KEEP),
            "f2.4": {"decision": "keep", "reason": "Wanted."},
        }
        checked = rf.validate_decisions(
            {
                "round": 2,
                "purpose_match": False,
                "decisions": {**entries, "purpose": {"decision": "ask", "question": "Is it a poster?"}},
            },
            record,
        )
        self.assertTrue(checked["ok"], checked["errors"])
        text = rf.render_report(record, checked["decisions"])
        self.assertEqual(self.headings(text), self.SECTIONS + self.AFTER)
        self.assertTrue(
            text.startswith(rf.render_report(record).rstrip("\n")), "the first part does not change after resolve"
        )
        self.assertIn("The author says the cold readers' gist does not match the brief. This round is not clean.", text)
        self.assertIn("| f2.1 | fix | Move the date line up by one row. (cells F8:H8) |", text)
        self.assertIn("| purpose | ask | Is it a poster? |", text)
        self.assertIn('| f2.2 | major | first-read-miss | "Leave it, that is the point." |', text)
        self.assertNotIn("| f2.4 | nit", text, "a keep without the user's words is not listed as one")
        empty = rf.render_report(record, {"round": 2, "decisions": {}})
        self.assertIn("No decisions.", empty)
        self.assertTrue(empty.endswith("## Kept on the user's words\n\nNone.\n"))

    def test_same_inputs_give_the_same_bytes(self) -> None:
        first, second = self.records()
        decisions = {"round": 2, "purpose_match": True, "decisions": {"f2.2": dict(KEEP), "f2.1": dict(FIX)}}
        for record, decided in ((first, None), (second, None), (second, decisions)):
            one = rf.render_report(record, decided).encode("utf-8")
            again = rf.render_report(json.loads(json.dumps(record)), copy.deepcopy(decided)).encode("utf-8")
            self.assertEqual(one, again)
        text = rf.render_report(second, decisions)
        self.assertLess(text.index("| f2.1 | fix"), text.index("| f2.2 | keep"), "decisions are listed in id order")
        self.assertIsNone(re.search(r"\d{4}-\d{2}-\d{2}", text), "a report holds no date")

    def test_a_quiet_round_and_a_round_without_readers_still_have_every_section(self) -> None:
        quiet = rf.render_report(_record(_readers()))
        self.assertEqual(self.headings(quiet), self.SECTIONS)
        self.assertIn("All three lenses ran and nothing blocks: this round is clean.", quiet)
        self.assertIn("## Findings\n\nNo findings.\n", quiet)
        self.assertIn("## Settled and raised again\n\nNone.\n", quiet)
        silent = _record(_readers(cold=(None, None, None), not_run=("structure", "brief")))
        text = rf.render_report(silent)
        self.assertEqual(self.headings(text), self.SECTIONS)
        self.assertIn("- No cold reader completed.", text)
        self.assertIn("The first read was not judged.", text)
        self.assertIn("| T10 | not judged |", text)
        self.assertIn("| things per cold reader (median) | not counted | not counted |", text)
        self.assertEqual(text.count("| not_run | no reply was saved |"), 5)

    def test_reviewer_text_cannot_add_a_row_a_heading_or_a_link(self) -> None:
        nasty = "x | y\n## Decisions\n[click](http://example.com) `code` <b>"
        cold = (
            {"gist": nasty, "first": {"name": nasty, "cells": "B2"}, "unknown": [{"cells": "H2", "looks_like": nasty}]},
            {},
            {},
        )
        structure = {"touches": [{"a": nasty, "b": "frame", "cells": "B8", "both_text": "no"}]}
        record = _record(_readers(cold=cold, structure=structure))
        record["reviewers"][2]["ignored_keys"] = [nasty]
        decisions = {
            "round": 1,
            "purpose_match": True,
            "decisions": {"f1.1": {"decision": "keep", "reason": nasty, "user_words": nasty}},
        }
        text = rf.render_report(record, decisions)
        self.assertEqual(self.headings(text), self.SECTIONS + self.AFTER)
        for line in text.splitlines():
            if "click" in line:
                self.assertNotRegex(line, r"(?<!\\)\[click", line)
                self.assertNotRegex(line, r"(?<!\\)\|\s*y", line)
                self.assertNotRegex(line, r"(?<!\\)`code", line)
                self.assertNotRegex(line, r"(?<!\\)<b>", line)
        table = [line for line in text.splitlines() if line.startswith("| f1.1 | keep")]
        self.assertEqual(len(re.findall(r"(?<!\\)\|", table[0])), 4, table)


class SpecReadCompareTests(unittest.TestCase):
    """The written half: two readings of the spec, compared field by field."""

    def reply(self, **over: Any) -> dict[str, Any]:
        packet = _packet("spec-read")
        base = {
            "objects": [{"name": "wall", "cells": "A1:H6"}, {"name": "dot", "cells": "F5"}],
            "colours": {
                role: {"token": f"color.{role}", "applied_to": "something"} for role in ("ground", "ink", "accent")
            },
            "type": {"faces": 1, "sizes": 2},
            "undecided": [],
        }
        reply, error = rp.validate_reply("spec-read", json.dumps(_spec_read_reply(packet, **{**base, **over})), packet)
        self.assertIsNone(error)
        return reply

    def fields(self, result: dict[str, Any]) -> list[str]:
        return [question["field"] for question in result["questions"]]

    def test_two_readings_that_agree_raise_no_question(self) -> None:
        other = self.reply(
            gist="The files call for a night poster that shows a shoreline.",
            first={"name": "tide line", "cells": "C6:F6"},
            text=["14 March,  21:40", "Tide Line"],
            objects=[{"name": "back wall", "cells": "A1:H5"}, {"name": "orange dot", "cells": "G5"}],
            colours={
                role: {"token": f"`color.{role}`", "applied_to": "other words"} for role in ("ground", "ink", "accent")
            },
        )
        result = rf.compare_spec_reads(self.reply(), other)
        self.assertEqual((result["agreed"], result["questions"]), (True, []))
        self.assertEqual(
            result["gists"], {"a": "The files call for a poster that shows a tide line at night.", "b": other["gist"]}
        )
        text = rf.render_spec_read(result, SPEC["hash"])
        self.assertTrue(text.startswith("# Two readings of the spec b64a5162111c\n"))
        self.assertIn("None. The two readings agree", text)
        self.assertIn(f'- Reader b: "{other["gist"]}"', text)

    def test_each_difference_raises_its_question(self) -> None:
        base = self.reply()
        cases = {
            "first.cells": {"first": {"name": "title", "cells": "B2:C2"}},
            "text": {"text": ["TIDE LINE"]},
            "objects": {"objects": [{"name": "wall", "cells": "A1:H6"}]},
            "colours.ink.token": {"colours": {**base["colours"], "ink": {"token": "color.type", "applied_to": "x"}}},
            "type.faces": {"type": {"faces": 2, "sizes": 2}},
            "type.sizes": {"type": {"faces": 1, "sizes": 3}},
        }
        for field, over in cases.items():
            result = rf.compare_spec_reads(base, self.reply(**over))
            self.assertEqual((result["agreed"], self.fields(result)), (False, [field]), field)
            question = result["questions"][0]
            self.assertEqual(set(question), {"field", "a", "b", "ask"})
            self.assertTrue(question["ask"].endswith("?"), question["ask"])
            self.assertEqual(self.fields(rf.compare_spec_reads(self.reply(**over), base)), [field], "either order")
        first = rf.compare_spec_reads(base, self.reply(**cases["first.cells"]))["questions"][0]
        self.assertEqual((first["a"], first["b"]), ("A6:H6", "B2:C2"))
        self.assertEqual(
            first["ask"], "The two readers place the first element at A6:H6 and B2:C2. Where should it be?"
        )
        text = rf.compare_spec_reads(base, self.reply(**cases["text"]))["questions"][0]
        self.assertIn('"14 march, 21:40"', text["ask"])

    def test_spec_does_not_say_is_a_question_even_when_both_say_it(self) -> None:
        silent = {
            "first": {"name": "the title", "cells": "Spec does not say"},
            "objects": [{"name": "wall", "cells": "A1:H6"}, {"name": "dot", "cells": "spec does not say"}],
            "colours": {role: {"token": "spec does not say", "applied_to": ""} for role in ("ground", "ink", "accent")},
            "type": {"faces": "spec does not say", "sizes": "spec does not say"},
        }
        result = rf.compare_spec_reads(self.reply(**silent), self.reply(**silent))
        want = [
            "first.cells",
            "objects",
            "colours.ground.token",
            "colours.ink.token",
            "colours.accent.token",
            "type.faces",
            "type.sizes",
        ]
        self.assertEqual(self.fields(result), want)
        self.assertIn('"dot"', result["questions"][1]["ask"])
        one_sided = rf.compare_spec_reads(self.reply(), self.reply(type={"faces": "spec does not say", "sizes": 2}))
        self.assertEqual(self.fields(one_sided), ["type.faces"])

    def test_every_undecided_item_is_a_question_word_for_word(self) -> None:
        a = self.reply(undecided=["the typeface", "where the title sits"])
        b = self.reply(undecided=["The Typeface", "the light direction"])
        result = rf.compare_spec_reads(a, b)
        got = [(q["a"], q["b"]) for q in result["questions"]]
        self.assertEqual(
            got, [("the typeface", "The Typeface"), ("where the title sits", None), (None, "the light direction")]
        )
        self.assertEqual(set(self.fields(result)), {"undecided"})
        self.assertIn('"the light direction"', result["questions"][2]["ask"])
        text = rf.render_spec_read(result)
        self.assertIn("3. A reader would have to decide this alone:", text)
        self.assertIn("   - reader a: did not list it", text)
        self.assertEqual(text, rf.render_spec_read(json.loads(json.dumps(result))))

    def test_gists_are_printed_and_never_compared(self) -> None:
        result = rf.compare_spec_reads(
            self.reply(), self.reply(gist="The files call for a book cover that shows a ship.")
        )
        self.assertTrue(result["agreed"])
        self.assertIn("a book cover", rf.render_spec_read(result))


if __name__ == "__main__":
    unittest.main()
