"""Project specs: drafting from references, approval, and judging renders against the spec."""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import dstack_cli  # noqa: E402
import dstack_darkroom  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

from dstack_commands.spec import essay_script, spec_check, spec_draft, spec_route, spec_validate  # noqa: E402


def _essay_available() -> bool:
    try:
        essay_script()
    except FileNotFoundError:
        return False
    return shutil.which("node") is not None


requires_essay = unittest.skipUnless(_essay_available(), "needs Node.js and the visual-essay skill")
BRIEF = "A poster for a coastal field-study night: the tide line is the event"


def _references(folder: Path) -> dict[str, Path]:
    a = Image.new("RGB", (800, 1000), "#0b41c2")
    d = ImageDraw.Draw(a)
    d.rectangle([0, 770, 800, 1000], fill="#d1c2af")
    d.ellipse([500, 600, 540, 640], fill="#fc4109")
    d.rectangle([60, 80, 400, 140], fill="#201e1f")
    b = Image.new("RGB", (800, 1000), "#0d44c0")
    d = ImageDraw.Draw(b)
    d.rectangle([0, 740, 800, 1000], fill="#d4c4ae")
    d.rectangle([480, 560, 530, 620], fill="#f9450c")
    off = Image.new("RGB", (1080, 1350), "#f2f2f2")
    d = ImageDraw.Draw(off)
    for i, col in enumerate(["#ff00aa", "#00e5ff", "#7cff00", "#ffcc00", "#8a2be2"]):
        d.rectangle([i * 216, 300, i * 216 + 215, 1100], fill=col)
    paths = {"a": folder / "ref-a.png", "b": folder / "ref-b.jpg", "off": folder / "off-brief.png"}
    a.save(paths["a"])
    b.save(paths["b"], quality=92)
    off.save(paths["off"])
    return paths


def _approve(project: Path) -> None:
    """Stand in for the user: answer every placeholder, confirm every proposal, close the questions, approve."""
    answers = {
        "intent.first": "the tide line across the lower third",
        "intent.broken": "the title sits below the fold line, to make the reader look down",
        "intent.motif": "an orange dot marks low water",
        "intent.outside": "tide tables: one column of times, set flush left",
        "essay.reader": "a visitor who should come to the shore at 21:40",
    }
    for name in ("aesthetics.md", "design.md", "taste.md"):
        path = project / name
        text = path.read_text(encoding="utf-8").replace("status: draft", "status: approved")
        for token, value in answers.items():
            text = re.sub(rf"(\| {re.escape(token)} \| )<[^>]*>", rf"\g<1>{value}", text)
        text = re.sub(
            r"\| <[^>]*> \| <[^>]*> \| <[^>]*> \| <[^>]*> \|",
            "| The tide line crosses the poster at the horizon. | title, date | wall, floor, dot | dot |",
            text,
        )
        text = text.replace("| agent |", "| me |").replace("`agent`", "`me`")
        text = re.sub(r"## Open questions\n\n(?:- .*\n)+", "## Open questions\n\n", text)
        path.write_text(text, encoding="utf-8")


def _cli(*args: str) -> tuple[int, dict]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = dstack_cli.main(list(args))
    return code, json.loads(buf.getvalue())


@requires_essay
class SpecDraftAndCheckTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.refs = _references(self.tmp)
        self.project = self.tmp / "project"
        self.draft = spec_draft(self.project, [str(self.refs["a"]), str(self.refs["b"])], brief=BRIEF, size="1080x1350")

    def test_draft_measures_the_references_and_leaves_judgement_to_the_user(self) -> None:
        self.assertEqual(sorted(self.draft["written"]), ["aesthetics.md", "design.md", "taste.md"])
        self.assertIn("color.accent", [p["token"] for p in self.draft["palette"]])
        open_items = self.draft["open"]
        self.assertEqual(open_items["errors"], [])
        for token in ("intent.first", "intent.broken", "intent.motif", "intent.outside"):
            self.assertIn(token, open_items["placeholders"])
        self.assertTrue(open_items["unconfirmed"])
        self.assertIn(BRIEF, (self.project / "design.md").read_text(encoding="utf-8"))

    def test_references_pass_and_an_off_brief_render_fails(self) -> None:
        for ref in ("a", "b"):
            self.assertEqual(spec_check(self.project, [str(self.refs[ref])])["failed_rules"], [], ref)
        off = spec_check(self.project, [str(self.refs["off"])])
        self.assertFalse(off["ok"])
        self.assertIn("T70", off["failed_rules"])
        self.assertTrue(all({"value", "bound", "assert"} <= set(f) for f in off["failures"]))
        self.assertIn("T10", off["eye_rules"])

    def test_a_spec_with_a_required_file_missing_is_not_approved(self) -> None:
        _approve(self.project)
        self.assertTrue(spec_validate(self.project)["approved"])
        self.assertEqual(spec_validate(self.project)["missing"], [], "motion.md is optional for a still")
        (self.project / "taste.md").unlink()
        status = spec_validate(self.project)
        self.assertEqual((status["approved"], status["missing"]), (False, ["taste.md"]))
        check = spec_check(self.project, [str(self.refs["a"])])
        self.assertEqual((check["approved"], check["missing"]), (False, ["taste.md"]))
        routed = spec_route(
            {"route": "SHIP_APPROVED", "tier0_pass": True}, {**check, "failures": [], "failed_rules": []}
        )
        self.assertEqual(routed["route"], "HUMAN_TASTE_PINUP")
        self.assertIn("taste.md", routed["reason"])

    def test_the_stage_question_says_what_the_scene_asks_for(self) -> None:
        _approve(self.project)
        question = spec_check(self.project, [str(self.refs["a"])])["eye_rules"]["D10"]
        self.assertIn("Scene S1 has", question)
        self.assertIn("title, date", question)

    def test_jury_routes_by_the_spec(self) -> None:
        code, off = _cli("jury", str(self.refs["off"]), "--spec", str(self.project), "--backend", "local")
        self.assertEqual((code, off["route"]), (1, "REVISE_TO_SPEC"))
        self.assertIn("heuristic_route", off)
        self.assertIn("T70", off["spec"]["failed_rules"])

        _, draft = _cli("jury", str(self.refs["a"]), "--spec", str(self.project), "--backend", "local")
        self.assertEqual(draft["route"], "HUMAN_TASTE_PINUP")
        self.assertIn("not approved", draft["reason"])

        _approve(self.project)
        status = spec_validate(self.project)
        self.assertTrue(status["approved"], status["errors"])
        _, approved = _cli("jury", str(self.refs["a"]), "--spec", str(self.project), "--backend", "local")
        self.assertEqual(approved["route"], "HUMAN_TASTE_PINUP")
        self.assertIn("T10", approved["pinup_checklist"])
        self.assertIn("the tide line across the lower third", approved["pinup_checklist"]["T10"])

    def test_live_jury_answers_the_spec_eye_rules(self) -> None:
        _approve(self.project)
        check = spec_check(self.project, [str(self.refs["a"])])
        base = ("t0_legibility", "clean_calm_ground", "chromatic_discipline", "no_slop_clutter", "optical_cohesion")
        sent: dict = {}

        def fake_urlopen(request, timeout=0):
            body = json.loads(request.data.decode("utf-8"))
            sent.update(body["questions"])
            answers = {k: {"noul": 0.9, "confidence": 0.95} for k in body["questions"]}
            answers["spec_T10"] = {"noul": 0.1, "confidence": 0.9}
            return io.BytesIO(json.dumps({"answers": answers}).encode("utf-8"))

        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}),
            patch.dict(sys.modules, {"google": None}),
            patch("urllib.request.urlopen", fake_urlopen),
        ):
            result = dstack_darkroom.calibrate_jury(self.refs["a"], backend="gemini", spec_questions=check["eye_rules"])
        self.assertTrue(set(base) <= set(sent))
        self.assertIn("the tide line across the lower third", sent["spec_T10"]["instructions"])
        routed = spec_route(result, check, result["spec_answers"])
        self.assertEqual(routed["route"], "REVISE_TO_SPEC")
        self.assertIn("T10", routed["reason"])


class SpecRouteTests(unittest.TestCase):
    """The routing order, without Node: Tier 0, measured rules, approval, then eye rules."""

    def check(self, **over) -> dict:
        base = {
            "project": "p",
            "approved": True,
            "drafts": [],
            "errors": [],
            "measure": {},
            "failures": [],
            "failed_rules": [],
            "eye_rules": {"T10": "Does this image follow the rule: one focal point"},
        }
        return {**base, **over}

    jury = {"route": "ANTIPODE_JUMP", "tier0_pass": True, "ok": False}

    def test_tier0_first(self) -> None:
        self.assertEqual(spec_route({**self.jury, "tier0_pass": False}, self.check())["route"], "AUTO_FIX_HTML")

    def test_measured_failures_before_approval(self) -> None:
        failure = {"id": "T70", "assert": "share(color.field) in x", "value": 0.1, "bound": "in [0.6, 0.8]"}
        out = spec_route(
            self.jury, self.check(approved=False, drafts=["taste.md"], failures=[failure], failed_rules=["T70"])
        )
        self.assertEqual(out["route"], "REVISE_TO_SPEC")
        self.assertEqual(out["heuristic_route"], "ANTIPODE_JUMP")

    def test_eye_answers(self) -> None:
        cases = [
            ({"T10": {"p_yes": 0.9, "confidence": 0.9}}, "SHIP_APPROVED"),
            ({"T10": {"p_yes": 0.2, "confidence": 0.9}}, "REVISE_TO_SPEC"),
            ({"T10": {"p_yes": 0.9, "confidence": 0.3}}, "HUMAN_TASTE_PINUP"),
            (None, "HUMAN_TASTE_PINUP"),
        ]
        for answers, route in cases:
            self.assertEqual(spec_route(self.jury, self.check(), answers)["route"], route, answers)
        self.assertEqual(spec_route(self.jury, self.check(eye_rules={}))["route"], "SHIP_APPROVED")


if __name__ == "__main__":
    unittest.main()
