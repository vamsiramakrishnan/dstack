import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, PngImagePlugin

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import benchmark as b


class MatchedStudy(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.study = root / "study"
        protocol = b.read(b.HERE / "protocol.example.json")
        protocol.update(host_build="test-build", browser_build="test-browser", models={"reasoning": "test-only"},
                        candidate_commit="1" * 40, width=24, height=16)
        path = root / "protocol.json"
        b.write(path, protocol)
        b.init(self.study, path)
        meta = PngImagePlugin.PngInfo()
        meta.add_text("source", "SECRET_ARTIFACT_LABEL")
        Image.new("RGB", (24, 16), "navy").save(self.study / "private.png", pnginfo=meta)
        (self.study / "art.html").write_text("SECRET_ARTIFACT_LABEL")
        self.log = b.read(self.study / "runs.json")
        for r in self.log["runs"]:
            r.update(status="complete", before="private.png", after="private.png", artifact="art.html",
                     evidence="art.html", human_minutes=2, elapsed_minutes=4, spend_usd=1, turns=2, accepted=True)
            r["protected"] = dict.fromkeys(r["protected"], "pass")
        self.rows = {(r["brief"], r["arm"]): r for r in self.log["runs"]}

    def pack(self):
        b.write(self.study / "runs.json", self.log)
        b.pack(self.study)
        return self.study / "pack"

    def test_blinding_no_source_sidecars_or_bytes(self):
        root = self.pack()
        key = b.read(root / "key.json")
        self.assertEqual(len(key["reviews"]), 24)
        self.assertEqual(len(key["tasks"]), 12)
        for path in (root / "public").rglob("*"):
            if path.is_file():
                self.assertNotIn(b"SECRET_ARTIFACT_LABEL", path.read_bytes())
                self.assertNotIn(path.name, {"key.json", "plan.json", "runs.json", "art.html"})
        for judge in b.JUDGES:
            assigned = [p["brief"] for p in key["reviews"].values() if p["judge"] == judge]
            self.assertEqual(len(assigned), len(set(assigned)))
        for bid in {r["brief"] for r in self.log["runs"]}:
            for control in ("stock", "current"):
                seats = [p["X"] == "candidate" for p in key["reviews"].values()
                         if p["brief"] == bid and p["control"] == control]
                self.assertIn(sum(seats), (1, 2))
        self.assertEqual(b.report(self.study)["paired_brief_counts"]["stock"]["pending"], 4)

    def test_votes_failures_outcomes_cost_and_denominators(self):
        r = self.rows["cloud-mass", "stock"]
        r.update(status="failed", failure="build failed", accepted=False)
        self.rows["capacity-review", "candidate"]["spend_usd"] = 8
        self.rows["quota-console", "candidate"]["protected"]["south-denied"] = "fail"
        self.rows["reservoir-response", "candidate"]["accepted"] = False
        root = self.pack()
        key = b.read(root / "key.json")
        for judge in b.JUDGES:
            path = root / "public" / "directors" / judge / "ballot.json"
            ballot = b.read(path)
            for t, v in ballot.items():
                p = key["reviews"][t]
                choice = "TIE" if p["brief"] == "quota-console" else ("X" if p["X"] == "candidate" else "Y")
                v.update(choice=choice, observation="Read the corrected visual before judging.")
            b.write(path, ballot)
        answers = b.read(root / "viewer-responses.json")
        ticket = next(t for t, (bid, arm) in key["tasks"].items() if bid == "cloud-mass" and arm == "candidate")
        answers[ticket] = dict(participant="P001", seconds=23, answer="Doubles", evidence="art.html")
        b.write(root / "viewer-responses.json", answers)
        report = b.report(self.study)
        self.assertEqual(report["paired_brief_counts"]["stock"],
                         {"control_failed": 1, "candidate_failed": 1, "tie": 1, "candidate_win": 1})
        arm = report["arms"]["candidate"]
        self.assertEqual((arm["total_usd"], arm["usd_per_verified_accept"], arm["protected_violations"]), (11, 11, 1))
        self.assertEqual(arm["viewers"], dict(assigned=3, completed=1, correct=1, seconds_total=23))
        other = next(t for t, (bid, arm) in key["tasks"].items() if bid == "cloud-mass" and arm == "current")
        answers[other] = answers[ticket]
        b.write(root / "viewer-responses.json", answers)
        with self.assertRaisesRegex(ValueError, "exposed"):
            b.report(self.study)

    def test_incomplete_unmatched_or_unreadable_inputs(self):
        self.log["runs"].pop()
        with self.assertRaisesRegex(ValueError, "all three"):
            self.pack()
        self.log["runs"] = list(self.rows.values())
        self.rows["quota-console", "candidate"]["status"] = "pending"
        with self.assertRaisesRegex(ValueError, "Unfinished"):
            self.pack()
        self.rows["quota-console", "candidate"]["status"] = "complete"
        Image.new("RGB", (10, 20)).save(self.study / "private.png")
        with self.assertRaisesRegex(ValueError, "matched-size"):
            self.pack()
        self.assertFalse((self.study / "pack").exists())

    def test_report_rechecks_the_original_submissions_including_failed_attempts(self):
        row = self.rows["cloud-mass", "current"]
        row.update(status="failed", accepted=False, failure="build failed", evidence="failure.txt")
        failure = self.study / "failure.txt"
        failure.write_text("trace")
        self.pack()
        for name in ("private.png", "art.html", "failure.txt"):
            with self.subTest(name=name):
                path = self.study / name
                original = path.read_bytes()
                path.write_bytes(original + b"changed")
                with self.assertRaisesRegex(ValueError, "changed after packing"):
                    b.report(self.study)
                path.write_bytes(original)
        self.assertEqual(b.report(self.study)["arms"]["candidate"]["verified_accepts"], 4)
        failure.unlink()
        with self.assertRaisesRegex(ValueError, "Missing study-local"):
            b.report(self.study)

    def test_report_rejects_changed_stimuli_but_allows_filled_ballots(self):
        root = self.pack()
        frame = next(root.glob("public/directors/*/*/X-after.png"))
        frame.write_bytes(b"different image")
        with self.assertRaisesRegex(ValueError, "changed after packing"):
            b.report(self.study)

    def test_playable_3d_world_brief_suite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            study = root / "study3d"
            protocol = b.read(b.HERE / "protocol.example.json")
            protocol.update(
                host_build="test-build",
                browser_build="test-browser",
                models={"reasoning": "test-only"},
                candidate_commit="2" * 40,
                width=24,
                height=16,
            )
            proto_path = root / "protocol.json"
            b.write(proto_path, protocol)
            b.init(study, proto_path, briefs_path=b.HERE / "briefs_3d_world.json")
            Image.new("RGB", (24, 16), "slateblue").save(study / "frame.png")
            (study / "world.html").write_text("<html></html>")
            log = b.read(study / "runs.json")
            self.assertEqual(len(log["runs"]), 15)
            for r in log["runs"]:
                r.update(
                    status="complete",
                    before="frame.png",
                    after="frame.png",
                    artifact="world.html",
                    evidence="world.html",
                    human_minutes=3,
                    elapsed_minutes=5,
                    spend_usd=1.2,
                    turns=2,
                    accepted=True,
                )
                r["protected"] = dict.fromkeys(r["protected"], "pass")
            b.write(study / "runs.json", log)
            b.pack(study)
            key = b.read(study / "pack" / "key.json")
            self.assertEqual(len(key["reviews"]), 30)
            self.assertEqual(len(key["tasks"]), 15)
            self.assertIn("agentic-feedback-3d", b.report(study)["per_brief_preferences"])


if __name__ == "__main__":
    unittest.main()

