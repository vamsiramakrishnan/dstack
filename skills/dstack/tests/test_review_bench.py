"""The planted-defect bench: what it plants, where, and how it scores a round."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from dstack_commands import review_bench as rb  # noqa: E402
from dstack_commands.review_packets import cells_to_box  # noqa: E402

FIELD = (13, 64, 172)
PASS = {"refused": False, "rules": []}


def _project(root: Path, required: dict[str, str], clean: bool = True) -> Path:
    """A project folder with one merged round: a flat field, a title bar and a disc."""
    folder = root / ".essay" / "reviews" / "main" / "round-01"
    (folder / "replies").mkdir(parents=True)
    image = Image.new("RGB", (800, 800), FIELD)
    draw = ImageDraw.Draw(image)
    draw.rectangle(cells_to_box("B1:G1", 800, 800), fill=(249, 235, 221))
    draw.ellipse(cells_to_box("D4:E5", 800, 800), fill=(241, 149, 29))
    image.save(folder / "S1.png")
    record = {"reviewers": [{"pid": "aaa", "lens": "brief"}], "clean": clean, "blocking": 0, "png_sha256": "x"}
    (folder / "findings.json").write_text(json.dumps(record), encoding="utf-8")
    reply = {"required": required, "first_element": {"cells": "D4:E5"}, "motif": [], "broken": {"declared": "absent"}}
    (folder / "replies" / "aaa.json").write_text(json.dumps(reply), encoding="utf-8")
    (root / ".essay" / "reviews" / "main" / "log.jsonl").write_text('{"ev":"start","scene":"S1"}\n', encoding="utf-8")
    return root


def _round(project: Path, target: str, findings: list[dict]) -> None:
    folder = project / ".essay" / "reviews" / target / "round-01"
    folder.mkdir(parents=True)
    (folder / "findings.json").write_text(json.dumps({"findings": findings}), encoding="utf-8")


def _finding(cls: str, cells: str | None = None, subject: str | None = None, blocking: bool = True) -> dict:
    key = {"type": "subject", "value": subject} if subject else {"type": "cells", "value": cells}
    return {
        "id": "f1.1",
        "class": cls,
        "cells": cells,
        "key": key,
        "status": "new",
        "severity": "major",
        "blocking": blocking,
    }


class BenchPlantTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.project = _project(self.tmp / "project", {"t1": "B1:G1", "o1": "D4:E5"})
        self.out = self.tmp / "bench"

    def manifest(self) -> dict:
        return json.loads((self.out / rb.MANIFEST).read_text(encoding="utf-8"))

    def test_plants_one_defect_per_copy_and_an_unchanged_control(self) -> None:
        result, code = rb.bench_plant(self.project, self.out, gate=lambda path: PASS)
        self.assertEqual((code, result["planted"], result["skipped"]), (0, 5, []))
        variants = self.manifest()["variants"]
        self.assertEqual(
            [v["kind"] for v in variants],
            ["text-hidden", "text-faint", "object-hidden", "stray-text", "stray-shape", "control"],
        )
        self.assertEqual([v["id"] for v in variants], ["p1", "p2", "p3", "p4", "p5", "p6"])
        base = Image.open(self.project / ".essay/reviews/main/round-01/S1.png").convert("RGB")
        for v in variants:
            copy = Image.open(self.out / v["file"]).convert("RGB")
            self.assertNotIn(v["kind"].split("-")[0], v["file"], "a file name must not say what was planted")
            self.assertEqual(v["pack_argv"][-4:], ["--target", v["id"], "--scene", "S1"])
            if v["kind"] == "control":
                self.assertEqual(copy.tobytes(), base.tobytes())
                continue
            self.assertNotEqual(copy.tobytes(), base.tobytes(), v["kind"])
            # Nothing outside the planted cells changes.
            box = cells_to_box(v["cells"], 800, 800)
            blank = Image.new("RGB", (box[2] - box[0], box[3] - box[1]))
            rest = base.copy()
            for picture in (copy, rest):
                picture.paste(blank, box)
            self.assertEqual(copy.tobytes(), rest.tobytes(), v["kind"])

    def test_hidden_text_takes_the_colour_of_its_ground_and_strays_avoid_what_is_placed(self) -> None:
        rb.bench_plant(self.project, self.out, gate=lambda path: PASS)
        by_kind = {v["kind"]: v for v in self.manifest()["variants"]}
        hidden = Image.open(self.out / by_kind["text-hidden"]["file"]).convert("RGB")
        self.assertEqual(hidden.getpixel((400, 50)), FIELD)
        for kind in ("stray-text", "stray-shape"):
            for placed in ("B1:G1", "D4:E5"):
                self.assertFalse(rb._overlaps(by_kind[kind]["cells"], placed), kind)
        self.assertFalse(rb._overlaps(by_kind["stray-text"]["cells"], by_kind["stray-shape"]["cells"]))

    def test_an_item_that_shares_its_cells_with_a_neighbour_is_skipped_with_a_reason(self) -> None:
        project = _project(self.tmp / "crowded", {"t1": "A1:H3", "o1": "C2:H7", "o2": "C6:C7"})
        result, _ = rb.bench_plant(project, self.out, gate=lambda path: PASS)
        self.assertEqual({s["kind"] for s in result["skipped"]}, {"text-hidden", "text-faint", "object-hidden"})
        self.assertEqual(result["planted"], 2)

    def test_the_gate_result_is_recorded_and_a_refused_copy_is_not_sent_for_review(self) -> None:
        refuse = {"refused": True, "rules": ["T70"]}
        result, _ = rb.bench_plant(self.project, self.out, gate=lambda p: refuse if p.name.startswith("p1") else PASS)
        self.assertEqual((result["refused_by_gate"], "p1" in result["to_review"]), (["p1"], False))

    def test_a_bench_folder_is_planted_once_and_needs_a_merged_round(self) -> None:
        rb.bench_plant(self.project, self.out, gate=lambda path: PASS)
        with self.assertRaisesRegex(ValueError, "planted once"):
            rb.bench_plant(self.project, self.out, gate=lambda path: PASS)
        with self.assertRaisesRegex(ValueError, "No merged round"):
            rb.bench_plant(self.tmp / "nothing", self.tmp / "other", gate=lambda path: PASS)


class BenchScoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.project = _project(self.tmp / "project", {"t1": "B1:G1", "o1": "D4:E5"})
        self.out = self.tmp / "bench"
        refuse = {"refused": True, "rules": ["T70"]}
        rb.bench_plant(self.project, self.out, gate=lambda p: refuse if p.name.startswith("p1") else PASS)
        self.variants = {v["kind"]: v for v in json.loads((self.out / rb.MANIFEST).read_text())["variants"]}

    def score(self) -> tuple[dict, int]:
        return rb.bench_score(self.project, self.out / rb.MANIFEST)

    def test_states_caught_near_missed_not_run_and_the_control(self) -> None:
        v = self.variants
        _round(self.project, v["text-faint"]["id"], [_finding("required-missing", subject="t1")])
        _round(self.project, v["object-hidden"]["id"], [_finding("touch", cells="D4")])
        _round(self.project, v["stray-text"]["id"], [_finding("touch", cells="H8")])
        _round(self.project, v["control"]["id"], [])
        result, code = self.score()
        states = {row["kind"]: (row["state"], row["by"]) for row in result["variants"]}
        self.assertEqual(states["text-hidden"], ("caught", "gate"))
        self.assertEqual(states["text-faint"], ("caught", "reviewers"))
        self.assertEqual(states["object-hidden"], ("near", "reviewers"))
        self.assertEqual(states["stray-text"], ("missed", None))
        self.assertEqual(states["stray-shape"], ("not_run", None))
        self.assertEqual(states["control"], ("clear", None))
        self.assertEqual(
            result["summary"],
            {
                "planted": 5,
                "caught": 2,
                "caught_by_gate": 1,
                "caught_by_reviewers": 1,
                "near": 1,
                "missed": 1,
                "not_run": 1,
                "control": "clear",
            },
        )
        self.assertEqual((result["ok"], code), (False, 1))

    def test_all_caught_and_a_clear_control_is_ok_and_a_flag_on_the_control_is_a_false_alarm(self) -> None:
        v = self.variants
        _round(self.project, v["text-faint"]["id"], [_finding("unreadable-text", cells="C1")])
        _round(self.project, v["object-hidden"]["id"], [_finding("first-read-miss", subject="first")])
        _round(self.project, v["stray-text"]["id"], [_finding("stray-text", cells=v["stray-text"]["cells"])])
        _round(self.project, v["stray-shape"]["id"], [_finding("unidentified", cells=v["stray-shape"]["cells"])])
        _round(self.project, v["control"]["id"], [_finding("ornament", cells="A8", blocking=False)])
        result, code = self.score()
        self.assertEqual((result["ok"], code, result["summary"]["caught"]), (True, 0, 5))
        _round_path = self.project / ".essay/reviews" / v["control"]["id"] / "round-01" / "findings.json"
        _round_path.write_text(json.dumps({"findings": [_finding("touch", cells="A8")]}), encoding="utf-8")
        result, code = self.score()
        self.assertEqual((result["summary"]["control"], result["ok"], code), ("false_alarm", False, 1))

    def test_a_base_round_that_was_not_clean_is_said_so(self) -> None:
        project = _project(self.tmp / "unclean", {"t1": "B1:G1"}, clean=False)
        rb.bench_plant(project, self.tmp / "b2", gate=lambda path: PASS)
        result, _ = rb.bench_score(project, self.tmp / "b2" / rb.MANIFEST)
        self.assertTrue(any("not clean" in note for note in result["notes"]))
        with self.assertRaisesRegex(ValueError, "not a bench manifest"):
            bad = self.tmp / "bad.json"
            bad.write_text("{}", encoding="utf-8")
            rb.bench_score(project, bad)


if __name__ == "__main__":
    unittest.main()
