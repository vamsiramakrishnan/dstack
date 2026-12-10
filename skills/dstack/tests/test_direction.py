"""The brief, decisions and scope must survive proof planning and genome compilation."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from dstack_genome import REFERENCE_GENOMES, spawn_three_forks
from dstack_product import check_causal_ladder, check_visual_concept, pitch_visual_worlds


class DirectionTests(unittest.TestCase):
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
        import json

        report = check_causal_ladder(json.dumps([
            {"solves": "Unclear outcomes", "mechanism": "Count visible records",
             "unblocks": "Observe temperature", "next_problem": "Missing receipt"},
            {"solves": "Rising temperature", "mechanism": "Regulate airflow", "unblocks": "Stable resin"},
        ]))
        self.assertFalse(report["ok"])
        self.assertEqual(report["check_scope"], "field_presence_and_lexical_overlap")


if __name__ == "__main__":
    unittest.main()
