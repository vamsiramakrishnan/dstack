"""Scoped reference edits through a real pin-up verdict and editable HTML sources."""
import concurrent.futures
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from dstack_revision import accept_revision, project_snapshot, propose_revision, undo_revision


class ScopedRevisionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.project = Path(self.tmp.name) / "project"
        shutil.copytree(ROOT / "examples/scoped-revision", self.project)
        self.manifest = self.project / "project.json"
        self.verdict = self.project / "verdict.json"
        self.out = Path(self.tmp.name) / "review"
        self.ballot = json.loads(self.verdict.read_text())

    def propose(self, **updates):
        self.verdict.write_text(json.dumps({**self.ballot, **updates}))
        return propose_revision(self.manifest, "cover", self.verdict, self.out)

    def test_region_uses_donor_values_and_preserves_every_other_byte(self):
        p = self.propose()
        self.assertEqual(set(p["previews"]), {"cover", "field-notes"})
        for name, src in (("cover", "estuary.html"), ("field-notes", "channel.html")):
            before = (self.project / src).read_text()
            result = Path(p["previews"][name]).read_text()
            self.assertEqual(result, before.replace("Georgia, serif;", "Arial, sans-serif;").replace(
                "15vw;" if name == "field-notes" else "16vw;", "20vw;"))
        r = json.loads(Path(p["receipt"]).read_text())
        self.assertEqual(r["decision"]["graft"]["typography"]["layer"], "Masthead")
        self.assertEqual(r["decision"]["graft"]["typography"]["region"], self.ballot["regions"]["typography"])
        self.assertEqual(r["decision"]["notes"], self.ballot["notes"])
        self.assertEqual(p["candidate_id"], self.propose()["candidate_id"])
        self.assertFalse((self.out / "state.json").exists())
        accepted = accept_revision(self.out, p["candidate_id"])
        self.assertEqual(accepted["active"], p["previews"])
        self.assertEqual(accept_revision(self.out, p["candidate_id"])["status"], "already_accepted")
        self.assertIn("Georgia, serif;", (self.project / "estuary.html").read_text())

    def test_asset_scope_and_source_drift(self):
        p = self.propose(scope="asset")
        self.assertEqual(list(p["changes"]), ["cover"])
        donor = self.project / "signal.html"
        donor.write_text(donor.read_text().replace("Arial,", "Verdana,"))
        with self.assertRaisesRegex(ValueError, "Source or bindings changed"):
            accept_revision(self.out, p["candidate_id"])
        self.assertFalse((self.out / "state.json").exists())

    def test_region_must_resolve_one_layer(self):
        with self.assertRaisesRegex(ValueError, "matched 0"):
            self.propose(regions={"typography":[0,.6,.08,.1]})
        with self.assertRaisesRegex(ValueError, "0..1"):
            self.propose(regions={"typography":[0,.8,.3,.4]})
        project = json.loads(self.manifest.read_text())
        zones = project["directions"]["Signal"]["regions"]["typography"]
        zones.append(zones[0])
        self.manifest.write_text(json.dumps(project))
        with self.assertRaisesRegex(ValueError, "matched 2"):
            self.propose()

    def test_blind_alias_requires_matching_key_and_review(self):
        ballot = {**self.ballot, "mode":"blind", "prefer":"Y", "graft":{"typography":"X"}, "review_id":"batch-a"}
        self.verdict.write_text(json.dumps(ballot))
        key = self.project / "private.json"
        aliases = {"X":{"label":"Signal"},"Y":{"label":"Estuary"}}
        key.write_text(json.dumps({"review_id":"batch-b", "candidates":aliases}))
        with self.assertRaisesRegex(ValueError, "different pin-ups"):
            propose_revision(self.manifest, "cover", self.verdict, self.out, key=key)
        with self.assertRaisesRegex(ValueError, "private answer key"):
            propose_revision(self.manifest, "cover", self.verdict, self.out)
        key.write_text(json.dumps({"review_id":"batch-a", "candidates":aliases}))
        p = propose_revision(self.manifest, "cover", self.verdict, self.out, key=key)
        self.assertEqual(p["changes"]["cover"]["--heading-font"]["after"], "Arial, sans-serif")
        ballot.pop("review_id")
        self.verdict.write_text(json.dumps(ballot))
        key.write_text(json.dumps({"candidates":aliases}))
        self.assertTrue(propose_revision(self.manifest, "cover", self.verdict, self.out, key=key)["ok"])

    def test_dependency_invalidation_and_series_locks(self):
        p = self.propose(graft={"light":"Signal"},regions={},reference_notes={},locks=[])
        self.assertEqual(list(p["previews"]), ["cover"])
        self.assertEqual(p["unchanged"], ["field-notes"])
        with self.assertRaisesRegex(ValueError, "locked"):
            self.propose(graft={"light":"Signal"},regions={},reference_notes={})

    def test_tie_and_preference_only(self):
        with self.assertRaisesRegex(ValueError, "tied verdict"):
            self.propose(prefer="tie", graft={}, regions={}, reference_notes={})
        all_props = self.propose(prefer="Signal", graft={}, regions={}, reference_notes={},scope="asset")
        self.assertEqual(set(all_props["changes"]["cover"]),
                         {"--chart-center", "--heading-font", "--heading-size", "--caption-spacing"})

    def test_conflicting_acceptance_and_undo(self):
        first = self.propose(scope="asset")
        second = self.propose(scope="asset",regions={"typography":[.3,.9,.3,.05]})
        accept_revision(self.out, first["candidate_id"])
        with self.assertRaisesRegex(ValueError, "Another accepted decision"):
            accept_revision(self.out, second["candidate_id"])
        fresh = self.propose(scope="asset",regions={"typography":[.3,.9,.3,.05]})
        accept_revision(self.out, fresh["candidate_id"])
        with self.assertRaisesRegex(ValueError, "most recently accepted"):
            undo_revision(self.out, first["candidate_id"])
        undo_revision(self.out, fresh["candidate_id"])
        self.assertEqual(json.loads((self.out / "state.json").read_text())["assets"], {"cover":first["candidate_id"]})
        undo_revision(self.out, first["candidate_id"])
        self.assertEqual(json.loads((self.out / "state.json").read_text())["assets"], {})

    def test_concurrent_retries_promote_once(self):
        p = self.propose()
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            statuses = list(pool.map(lambda _: accept_revision(self.out, p["candidate_id"])["status"], range(3)))
        self.assertCountEqual(statuses, ["accepted","already_accepted","already_accepted"])
        self.assertEqual(json.loads((self.out / "state.json").read_text())["history"], [p["candidate_id"]])

    def test_accepting_lock_persists_until_undo(self):
        p = self.propose()
        accept_revision(self.out, p["candidate_id"])
        with self.assertRaisesRegex(ValueError, "locked"):
            self.propose(scope="asset", graft={"light": "Signal"}, locks=[], regions={}, reference_notes={})
        undo_revision(self.out, p["candidate_id"])
        unlocked = self.propose(scope="asset", graft={"light": "Signal"}, locks=[], regions={}, reference_notes={})
        self.assertIn("--paper-color", unlocked["changes"]["cover"])

    def test_lock_only_decision_includes_unchanged_series_members(self):
        p = self.propose(graft={"typography":"Estuary"}, regions={"typography":[.24,.92,.2,.04]},
                         locks=["geometry"], reference_notes={})
        self.assertEqual(p["previews"], {})
        self.assertCountEqual(p["locks_added"], ["cover", "field-notes"])
        accept_revision(self.out, p["candidate_id"])
        self.assertEqual(json.loads((self.out / "state.json").read_text())["locks"],
                         {"cover":["geometry"], "field-notes":["geometry"]})
        undo_revision(self.out, p["candidate_id"])
        self.assertEqual(json.loads((self.out / "state.json").read_text())["locks"], {})

    def test_changed_original_rejects_undo(self):
        p = self.propose()
        accept_revision(self.out, p["candidate_id"])
        original = self.project / "estuary.html"
        original.write_text(original.read_text() + "<!-- manual change -->")
        with self.assertRaisesRegex(ValueError, "Original source"):
            undo_revision(self.out, p["candidate_id"])
        self.assertEqual(json.loads((self.out / "state.json").read_text())["history"], [p["candidate_id"]])

    def test_portable_snapshot_rejects_stale_proof_before_proposing(self):
        digest = project_snapshot(self.manifest)
        self.assertEqual(digest, project_snapshot(ROOT / "examples/scoped-revision/project.json"))
        p = self.propose(project_snapshot=digest, scope="asset")
        sibling = self.project / "channel.html"
        sibling.write_text(sibling.read_text().replace("Channel notes", "Tide tables"))
        with self.assertRaisesRegex(ValueError, "Project changed since"):
            self.propose(project_snapshot=digest, scope="asset")
        with self.assertRaisesRegex(ValueError, "Project changed since"):
            accept_revision(self.out, p["candidate_id"])

    def test_snapshot_required_by_private_key(self):
        ballot = {**self.ballot, "mode":"blind", "prefer":"Y", "graft":{"typography":"X"}, "review_id":"one"}
        self.verdict.write_text(json.dumps(ballot))
        key = self.project / "key.json"
        key.write_text(json.dumps({"review_id":"one", "project_snapshot":project_snapshot(self.manifest),
                                   "candidates":{"X":{"label":"Signal"}, "Y":{"label":"Estuary"}}}))
        with self.assertRaisesRegex(ValueError, "different project"):
            propose_revision(self.manifest, "cover", self.verdict, self.out, key=key)

    def test_edited_candidate_cannot_be_accepted(self):
        p = self.propose()
        Path(p["previews"]["cover"]).write_text("changed after review")
        with self.assertRaisesRegex(ValueError, "Candidate HTML changed"):
            accept_revision(self.out, p["candidate_id"])
        self.assertFalse((self.out / "state.json").exists())


if __name__ == "__main__":
    unittest.main()
