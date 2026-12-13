"""The brief, decisions and scope must survive proof planning and genome compilation."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from dstack_genome import REFERENCE_GENOMES, spawn_three_forks
from dstack_product import check_causal_ladder, check_visual_concept, pitch_visual_worlds


class DirectionTests(unittest.TestCase):
    def test_expressive_briefs_start_with_the_medium_and_keep_the_whole_brief(self):
        briefs = [
            ("A poster for a concert built around a minute of silence. Keep 6 names legible.",
             ["type-rhythm", "frame-edge"]),
            ("A portfolio for a ceramicist. The pinholes in the blue glaze are the subject.",
             ["surface-light", "frame-edge"]),
            ("A 6 second silent film. The tide erases a footprint. A single stone stays in place.",
             ["locked-take", "match-cut"]),
        ]
        for brief, operations in briefs:
            board = pitch_visual_worlds(brief, mode="persuade", count=2)
            self.assertEqual([w["interaction"] for w in board["worlds"]], operations)
            forks = spawn_three_forks(brief, directions=board)["forks"]
            self.assertEqual([fork["genes"]["O"] for fork in forks], operations)
            for fork in forks:
                self.assertEqual(fork["direction"]["evidence"], brief)
                self.assertTrue(fork["validation"]["ok"])
                self.assertNotIn("ask for the decision", fork["direction"]["viewer_test"])

    def test_form_never_displaces_an_explicit_relationship_or_a_lock(self):
        brief = "Poster showing which vessels exceed a maximum of 50 ml."
        self.assertEqual(pitch_visual_worlds(brief)["worlds"][0]["interaction"], "threshold-gap")
        self.assertEqual(pitch_visual_worlds("An interactive essay on fog")["surface_mode"], "experience")
        self.assertEqual(pitch_visual_worlds("A film about the tide", reference="Use this one shot.")["world_count"], 1)
        for prompt, forbidden in (
            ("A poster without lettering", "type-rhythm"),
            ("A single-shot film. Show a change of light.", "match-cut"),
            ("The portfolio holds 300 shares", "surface-light"),
        ):
            self.assertNotIn(forbidden, {w["interaction"] for w in pitch_visual_worlds(prompt)["worlds"]})

    def test_briefs_change_the_proofs_and_the_working_genomes(self):
        science = "Why a cloud weighs half a million kilograms"
        task = "Repair a failed accounts-payable match"
        scale = pitch_visual_worlds(science)["worlds"][0]
        self.assertIn("count or ratio", scale["proof"])
        task_board = pitch_visual_worlds(task)
        self.assertEqual(task_board["surface_mode"], "operate")
        self.assertEqual(task_board["world_count"], 2)
        self.assertIn("restored state", task_board["worlds"][1]["proof"])
        science_genes = [f["genes"] for f in spawn_three_forks(science)["forks"]]
        task_genes = [f["genes"] for f in spawn_three_forks(task)["forks"]]
        self.assertNotEqual(science_genes, task_genes)
        self.assertTrue(all(f["preset"] == "dense-instrument" for f in spawn_three_forks(task)["forks"]))

    def test_operate_cli_compares_the_same_decision_and_recovery(self):
        brief = "Resolve a booking conflict. Room 21 seats 8, but 12 people accepted. Keep keyboard access."
        cli = [sys.executable, str(Path(__file__).resolve().parents[1] / "scripts/dstack_cli.py")]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "directions.json"
            path.write_bytes(subprocess.check_output([*cli, "pitch-worlds", brief, "--mode", "operate", "--count", "2"]))
            compiled = json.loads(subprocess.check_output(
                [*cli, "genome", "evolve", "--subject", brief, "--directions", str(path)]
            ))
        inline, inspect = compiled["forks"]
        for fork in (inline, inspect):
            self.assertTrue(fork["validation"]["ok"])
            self.assertEqual(fork["direction"]["evidence"], brief)
            self.assertIn(brief, fork["direction"]["proof"])
            self.assertIn("restored state", fork["direction"]["proof"])
        self.assertEqual(inline["genes"]["O"], "inline-action")
        self.assertEqual(inspect["genes"]["O"], "inspect-then-confirm")
        self.assertEqual({k for k in inline["genes"] if inline["genes"][k] != inspect["genes"][k]}, {"G", "O"})

    def test_operate_layouts_follow_the_proof_and_respect_explicit_choices(self):
        brief = "Approve a repair estimate"
        board = pitch_visual_worlds(brief)
        board["worlds"].reverse()
        forks = spawn_three_forks(brief, directions=board, seed=16)["forks"]
        self.assertEqual(forks[0]["genes"]["O"], "inspect-then-confirm")
        self.assertEqual(forks[1]["genes"]["O"], "inline-action")
        parent = spawn_three_forks(brief, directions=board, parent_genome="braun-ulm-schematic")
        self.assertEqual(parent["forks"][0]["lineage"], "braun-ulm-schematic")
        with self.assertRaisesRegex(ValueError, "Budget"):
            spawn_three_forks(brief, directions=board, budget=0.5)
        board["worlds"][0]["genes"] = REFERENCE_GENOMES["braun-ulm-schematic"]["genes"]
        self.assertEqual(spawn_three_forks(brief, directions=board)["forks"][0]["lineage"], "authored")
        locked = pitch_visual_worlds(brief, reference="Preserve the existing form.")
        self.assertEqual(spawn_three_forks(brief, directions=locked)["fork_count"], 1)
        for mode in ("read", "persuade", "experience"):
            other = pitch_visual_worlds(brief, mode=mode)
            for fork in spawn_three_forks(brief, directions=other)["forks"]:
                self.assertNotIn(fork["genes"]["O"], {"inline-action", "inspect-then-confirm"})

    def test_later_quantity_keeps_the_verbatim_decimal_and_units(self):
        for amount in ("0.25", "0,25", ".25"):
            clause = f"{amount} mm of travel per turn"
            board = pitch_visual_worlds(f"Explain the screw. {clause}. Follow the thread.", mode="read", count=1)
            scale = board["worlds"][0]
            self.assertEqual(scale["evidence"], clause)
            self.assertIn("count or ratio", scale["proof"])
            self.assertIn(clause, scale["proof"])

    def test_same_surface_selects_different_proofs_from_the_relationship(self):
        studies = [
            ("A roll holds 0.8 metres of fabric per turn. Let the reader change only the turn count.",
             ["unit-to-whole", "change-one-input"]),
            ("The shelf holds a maximum of 15 kg. Each crate weighs 9 kg. Show whether both fit.",
             ["threshold-gap", "registered-difference"]),
            ("The bus starts 3 km ahead. It travels 1 km per minute. Let the reader advance time.",
             ["time-trace", "change-one-input"]),
        ]
        for brief, operators in studies:
            board = pitch_visual_worlds(brief, mode="read", count=2)
            forks = spawn_three_forks(brief, directions=board, seed=4)["forks"]
            self.assertEqual([fork["genes"]["O"] for fork in forks], operators)
            self.assertEqual(len({fork["direction"]["viewer_test"] for fork in forks}), 2)
            for fork in forks:
                self.assertEqual(fork["direction"]["constraint"], brief.split(". ")[-1].rstrip("."))
                self.assertIn(fork["direction"]["evidence"], brief)
                self.assertIn("phone", fork["direction"]["viewer_test"])
                self.assertTrue(fork["validation"]["ok"])

    def test_relationship_survives_surface_change_but_the_viewer_task_changes(self):
        brief = "Opening at 8 degrees, the angle changes by 2 degrees per second. Preserve the starting angle."
        tests = set()
        for mode in ("read", "persuade", "experience"):
            world = pitch_visual_worlds(brief, mode=mode, count=1)["worlds"][0]
            self.assertEqual(world["interaction"], "time-trace")
            self.assertIn("2 degrees per second", world["evidence"])
            tests.add(world["viewer_test"])
        self.assertEqual(len(tests), 3)

    def test_incidental_numbers_do_not_drive_the_proof(self):
        title = "Chapter 2. Winter edition, 2026-12-13. Updated 14 December 2026."
        board = pitch_visual_worlds(f"{title} Show how the dye sets.", mode="read")
        self.assertNotIn("unit-to-whole", {w["interaction"] for w in board["worlds"]})
        brief = f"{title} Each strip contains 0.25 grams. Keep the weave visible."
        board = pitch_visual_worlds(brief, mode="read")
        self.assertEqual(board["worlds"][0]["evidence"], "Each strip contains 0.25 grams")
        board["worlds"][0]["constraint"] = "An invented requirement"
        with self.assertRaisesRegex(ValueError, "constraint"):
            spawn_three_forks(brief, directions=board)

    def test_mechanism_and_control_take_precedence_over_incidental_measurements(self):
        brief = "A belt drives a wheel 4 cm across. Let the visitor disconnect the belt."
        board = pitch_visual_worlds(brief, count=2)
        self.assertEqual(board["surface_mode"], "experience")
        self.assertEqual([w["interaction"] for w in board["worlds"]], ["follow-the-mark", "change-one-input"])
        world = pitch_visual_worlds("Compare rough vs. polished surfaces.", mode="read")["worlds"][0]
        self.assertIn("polished surfaces", world["evidence"])

    def test_reference_and_comparison_choose_different_proofs(self):
        brief = "Compare wet clay versus fired clay"
        board = pitch_visual_worlds(brief)
        self.assertIn("same viewpoint and scale", board["worlds"][0]["proof"])
        reference = "Keep the crop and the existing type measure."
        board = pitch_visual_worlds(brief, reference=reference)
        self.assertEqual(board["world_count"], 1)
        self.assertEqual(board["worlds"][0]["evidence"], reference)
        compiled = spawn_three_forks(brief, directions=board)
        self.assertEqual(compiled["origin"], "proof_assignments")
        self.assertEqual(compiled["reference"], reference)
        self.assertEqual(compiled["forks"][0]["direction"]["evidence_source"], "reference")
        with self.assertRaisesRegex(ValueError, "different brief"):
            spawn_three_forks("Something else", directions=board)

    def test_authored_directions_survive_compilation_and_validate_evidence(self):
        brief = "Distinguish a flywheel from a brake"
        reference = "The spindle must stay centered."
        world = {
            "id": "spindle-motion", "name": "Follow the mark on the rim",
            "claim": "A moving mark makes rotation visible.", "evidence": "spindle must stay centered",
            "proof": "Place the same mark on both rims. Compare the next three positions.",
            "medium": "an unpainted pencil animation",
            "genes": REFERENCE_GENOMES["braun-ulm-schematic"]["genes"], "preset": "dense-instrument",
        }
        board = pitch_visual_worlds(brief, directions=[world], reference=reference)
        self.assertEqual(board["origin"], "authored_directions")
        result = spawn_three_forks(brief, directions=board)["forks"][0]
        self.assertEqual(result["lineage"], "authored")
        self.assertEqual(result["genes"], world["genes"])
        self.assertEqual(result["direction"]["medium"], world["medium"])
        for field in ("claim", "proof", "id"):
            second = {**world, "id": "second", "proof": "Independent proof", "claim": "Independent claim", field: world[field]}
            with self.assertRaisesRegex(ValueError, f"distinct {field}"):
                pitch_visual_worlds(brief, directions=[world, second], reference=reference)
        with self.assertRaisesRegex(ValueError, "verbatim"):
            pitch_visual_worlds(brief, directions=[{**world, "evidence": "not supplied"}])

    def test_exhibit_treatments_keep_distinct_observations(self):
        brief = "Reveal the erased date in the expedition notebook. Preserve the original paper fibers."
        directions = [
            {"id": "light", "name": "Follow the indentation",
             "claim": "The visitor can read the original impression without a caption.",
             "evidence": "erased date in the expedition notebook",
             "proof": "Move raking light across the fixed page until the indentation becomes legible.",
             "medium": "photographic light study"},
            {"id": "texture", "name": "Distinguish a stain",
             "claim": "Reversing light separates an indentation from an ink stain.",
             "evidence": "Preserve the original paper fibers",
             "proof": "Register two frames from opposite light directions. Check which edge reverses its shadow.",
             "medium": "registered photographic pair"},
        ]
        board = pitch_visual_worlds(brief, mode="experience", directions=directions)
        self.assertEqual(board["surface_mode"], "experience")
        forks = spawn_three_forks(brief, directions=board)["forks"]
        self.assertEqual([f["direction"]["proof"] for f in forks], [d["proof"] for d in directions])
        self.assertTrue(all(f["direction"]["evidence_source"] == "brief" for f in forks))

    def test_text_heuristics_do_not_certify_a_render_or_prefer_software_words(self):
        for concept in ("A floating prism.", "A floating prism on stage."):
            report = check_visual_concept(concept, query="Why a cloud is heavy")
            self.assertFalse(report["ok"])
            self.assertEqual(report["check_scope"], "text_lint")
        self.assertFalse(check_visual_concept("The context token schema and deterministic function.", technical_mode=True)["ok"])
        self.assertFalse(check_visual_concept("Because.", technical_mode=True)["ok"])
        for concept in ("Drag slows the falling droplets because air resists their motion.",
                        "If volume doubles at fixed concentration, liquid mass doubles.",
                        "Mechanism: Enlarge the volume.\nResult: Liquid mass increases."):
            self.assertTrue(check_visual_concept(concept, technical_mode=True)["ok"])
        self.assertFalse(check_visual_concept("Mechanism: Only one field.", technical_mode=True)["ok"])

    def test_ladder_uses_the_problem_that_is_actually_handed_off(self):
        report = check_causal_ladder(json.dumps([
            {"solves": "Unclear outcomes", "mechanism": "Count visible records",
             "unblocks": "Observe temperature", "next_problem": "Missing receipt"},
            {"solves": "Rising temperature", "mechanism": "Regulate airflow", "unblocks": "Stable resin"},
        ]))
        self.assertFalse(report["ok"])
        self.assertEqual(report["check_scope"], "field_presence_and_lexical_overlap")


if __name__ == "__main__":
    unittest.main()
