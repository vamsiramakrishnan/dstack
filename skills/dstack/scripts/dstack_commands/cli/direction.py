"""Direction: frame the brief and generate alternatives."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import dstack_genome
import dstack_product

from ..collide import collide_aesthetics
from ..common import _load_json_file, _parse_csv_list, emit
from ._registry import Command


def _add_concept_check(sub: Any) -> None:
    p_cc = sub.add_parser(
        "concept-check",
        help="Query-conditioned Stage 0 Concept Check: honors anything earned by --query while flagging unprompted stock defaults.",
    )
    p_cc.add_argument("file", nargs="?", default=None, help="Optional path to prompt/storyboard markdown or text file.")
    p_cc.add_argument("--text", default=None, help="Inline visual concept or prompt text to check.")
    p_cc.add_argument(
        "--query",
        default=None,
        help="The user's original query/request, which determines what visual motifs are earned.",
    )
    p_cc.add_argument(
        "--allow-material", action="append", default=[], help="Explicitly allow a material if native to the subject."
    )
    p_cc.add_argument("--presentation", action="store_true", help="Check for unrequested dashboard-widget slides.")
    p_cc.add_argument(
        "--technical",
        action="store_true",
        help="Verify concrete first-principles causal mechanism clauses vs empty slogan writing.",
    )


def _run_concept_check(args: argparse.Namespace) -> int | None:
    if args.text is not None and args.file is not None:
        raise ValueError("Provide either <file> or --text, not both.")
    if args.text is not None:
        content = args.text
    elif args.file is not None:
        fp = Path(args.file)
        if not fp.is_file():
            raise FileNotFoundError(f"Concept file not found: {fp}")
        content = fp.read_text(encoding="utf-8")
    else:
        raise ValueError("Must provide either <file> or --text.")
    result = dstack_product.check_visual_concept(
        content,
        query=args.query,
        allow_materials=args.allow_material,
        presentation_mode=args.presentation,
        technical_mode=args.technical,
    )
    return emit(result)


def _add_ladder_check(sub: Any) -> None:
    p_lc = sub.add_parser(
        "ladder-check",
        help="Validate a multi-layer Causal Evolution Ladder (Layer k Solves X -> Mechanism -> Unblocks -> Layer k+1 Problem).",
    )
    p_lc.add_argument("file", help="Path to Markdown or JSON causal ladder specification.")
    p_lc.add_argument("--query", default=None, help="The user's query to condition earned domain concepts.")


def _run_ladder_check(args: argparse.Namespace) -> int | None:
    fp = Path(args.file)
    if not fp.is_file():
        raise FileNotFoundError(f"Causal ladder file not found: {fp}")
    result = dstack_product.check_causal_ladder(
        fp.read_text(encoding="utf-8"),
        query=args.query,
    )
    return emit(result)


def _add_pitch_worlds(sub: Any) -> None:
    p_pw = sub.add_parser(
        "pitch-worlds",
        help="Compare brief-grounded directions before rendering a production design.",
    )
    p_pw.add_argument("subject", help="The brief, including the audience and desired outcome.")
    p_pw.add_argument("--count", type=int, choices=range(1, 5), default=4, help="Maximum number of directions (1..4).")
    p_pw.add_argument("--mode", choices=("operate", "read", "persuade", "experience"))
    p_pw.add_argument("--reference", help="Reference description, including aspects to preserve.")
    pitch_source = p_pw.add_mutually_exclusive_group()
    pitch_source.add_argument("--directions", help="JSON of authored directions from your agent or design team.")
    pitch_source.add_argument(
        "--gemini-model", help="Ask this Gemini Developer API model to author directions (one live request)."
    )


def _run_pitch_worlds(args: argparse.Namespace) -> int | None:
    directions = _load_json_file(args.directions) if args.directions else None
    inference = None
    if args.gemini_model:
        from dstack_gemini import author_directions

        directions, inference = author_directions(
            args.subject, args.reference, args.mode, args.count, model=args.gemini_model
        )
    result = dstack_product.pitch_visual_worlds(
        args.subject, count=args.count, mode=args.mode, reference=args.reference, directions=directions
    )
    if inference is not None:
        result["inference"] = inference
    return emit(result)


def _add_genome(sub: Any) -> None:
    p_gen = sub.add_parser(
        "genome",
        help="Validate 6-gene Visual Genomes, check Attention Budgets (B=3.0), or evolve 3 orthogonal forks.",
    )
    gen_sub = p_gen.add_subparsers(dest="genome_cmd", required=True)
    gen_sub.add_parser(
        "list-atoms", help="List all 6 axes, compatibility rules, polar tensions, and reference genomes."
    )
    p_gval = gen_sub.add_parser("validate", help="Validate a genome JSON against compatibility graph and budget.")
    p_gval.add_argument("genome_json", help="Path to genome JSON file.")
    p_gval.add_argument("--budget", type=float, default=3.0, help="Attention/Entropy budget ceiling (default: 3.0).")
    p_gevol = gen_sub.add_parser(
        "evolve", help="Spawn 3 orthogonal Balanced-Tension forks (Exploit x Crossbreed x Transgression)."
    )
    p_gevol.add_argument("--subject", required=True, help="Brief or subject theme.")
    p_gevol.add_argument(
        "--mode", choices=["md-visual", "poster", "world"], default="md-visual", help="Fork topology mode."
    )
    p_gevol.add_argument("--directions", help="Authored directions or a saved pitch-worlds JSON result.")
    p_gevol.add_argument("--parent-genome", default=None, help="Optional reference parent genome ID for poster mode.")
    p_gevol.add_argument("--budget", type=float, default=3.0, help="Attention/Entropy budget ceiling (default: 3.0).")
    p_gevol.add_argument("--seed", type=int, default=2026, help="Deterministic PRNG seed.")
    p_gevol.add_argument("--out", default=None, help="Optional JSON output path.")


def _run_genome(args: argparse.Namespace) -> int | None:
    if args.genome_cmd == "list-atoms":
        print(json.dumps(dstack_genome.list_atoms(), indent=2))
        return 0
    if args.genome_cmd == "validate":
        gp = Path(args.genome_json)
        if not gp.is_file():
            raise FileNotFoundError(f"Genome file not found: {gp}")
        result = dstack_genome.validate_genome(json.loads(gp.read_text(encoding="utf-8")), budget=args.budget)
        return emit(result)
    if args.genome_cmd == "evolve":
        result = dstack_genome.spawn_three_forks(
            args.subject,
            mode=args.mode,
            parent_genome=args.parent_genome,
            directions=_load_json_file(args.directions) if args.directions else None,
            budget=args.budget,
            seed=args.seed,
        )
        if args.out:
            out_p = Path(args.out)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(json.dumps(result, indent=2), encoding="utf-8")
        return emit(result, gate=False)


def _add_collide(sub: Any) -> None:
    p_col = sub.add_parser(
        "collide",
        help="Generate N polar-opposite combinatorial aesthetic recipes and a 1-shot 3x3 contact-sheet prompt.",
    )
    p_col.add_argument("--subject", required=True, help="Core subject/topic to collide across polar axes.")
    p_col.add_argument("--n", type=int, default=9, help="Number of combinatorial cells (2..12, default: 9).")
    p_col.add_argument("--seed", type=int, default=42, help="Deterministic seed (default: 42).")
    p_col.add_argument(
        "--ledger",
        help="Optional visual-ledger JSONL path so collide downweights overused operators.",
    )
    p_col.add_argument(
        "--titles",
        help="Optional comma-separated 1-word exact titles for the generated cells.",
    )
    p_col.add_argument(
        "--mode",
        choices=["poster", "world"],
        default="poster",
        help="Collision domain: 'poster' (typographic cover concepts, default) or 'world' (wordless tactile/fine-art staging).",
    )
    p_col.add_argument(
        "--dna",
        default=None,
        help="Optional World DNA JSON path from `dna extract` to anchor pigment chords and lighting.",
    )
    p_col.add_argument("--out-json", help="Optional output path to save combinatorial recipes JSON.")


def _run_collide(args: argparse.Namespace) -> int | None:
    parsed_titles = _parse_csv_list(args.titles) if args.titles is not None else None
    result = collide_aesthetics(
        args.subject,
        n=args.n,
        seed=args.seed,
        ledger_path=args.ledger,
        titles=parsed_titles,
        out_json=args.out_json,
        mode=args.mode,
        dna_path=args.dna,
    )
    return emit(result, gate=False)


def _add_steer(sub: Any) -> None:
    p_st = sub.add_parser(
        "steer",
        help="Compute deterministic art-direction steering mutations from 8 human verbs, 4 Surface Modes, and 3 macro dials (1..10).",
    )
    p_st.add_argument(
        "verb",
        choices=sorted(dstack_product.STEERING_VERBS.keys()),
        help="Human-friendly steering verb.",
    )
    p_st.add_argument(
        "--mode",
        choices=sorted(dstack_product.SURFACE_MODES.keys()),
        default="persuade",
        help="Target Surface Mode: operate | read | persuade | experience (default: persuade).",
    )
    p_st.add_argument("--variance", type=int, default=None, help="Macro dial 1..10: structural/visual expressiveness.")
    p_st.add_argument("--density", type=int, default=None, help="Macro dial 1..10: information/component density.")
    p_st.add_argument("--motion", type=int, default=None, help="Macro dial 1..10: kinetic choreography intensity.")
    p_st.add_argument("--genome", default=None, help="Optional genome JSON path to attach concrete patch guidance.")


def _run_steer(args: argparse.Namespace) -> int | None:
    result = dstack_product.compute_steer_plan(
        args.verb,
        mode=args.mode,
        variance=args.variance,
        density=args.density,
        motion=args.motion,
        genome_path=args.genome,
    )
    return emit(result)


def _add_design_md(sub: Any) -> None:
    p_dmd = sub.add_parser(
        "design-md",
        help="Scan an existing codebase/HTML/CSS (or DESIGN.md) to extract tokens, WCAG 2.1 contrast audit, Surface Mode, and portable DESIGN.md.",
    )
    p_dmd.add_argument("target", help="Path to source file or project directory.")
    p_dmd.add_argument("--out", default=None, help="Optional output path to write portable DESIGN.md.")
    p_dmd.add_argument("--json-out", default=None, help="Optional output path for structured JSON token report.")
    p_dmd.add_argument("--name", default=None, help="Optional project name override.")


def _run_design_md(args: argparse.Namespace) -> int | None:
    result = dstack_product.extract_design_md(
        args.target,
        out_md=args.out,
        json_out=args.json_out,
        project_name=args.name,
    )
    return emit(result)


COMMANDS: tuple[Command, ...] = (
    Command(("concept-check",), _add_concept_check, _run_concept_check),
    Command(("ladder-check",), _add_ladder_check, _run_ladder_check),
    Command(("pitch-worlds",), _add_pitch_worlds, _run_pitch_worlds),
    Command(("genome",), _add_genome, _run_genome),
    Command(("collide",), _add_collide, _run_collide),
    Command(("steer",), _add_steer, _run_steer),
    Command(("design-md",), _add_design_md, _run_design_md),
)
