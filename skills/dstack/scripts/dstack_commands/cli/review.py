"""Review: blind comparison, critique, decisions and scoped revisions."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from ..blind import blind_lint, blind_pack, grade_ab
from ..common import _load_json_file, _parse_csv_list, emit
from ..comp_sheet import comp_sheet
from ..compare import diversity_check
from ..critique import lint_critique
from ..ledger import ledger_add, ledger_diagnose, ledger_export_tsv, ledger_stats
from ._registry import Command


def _add_comp_sheet(sub: Any) -> None:
    p_comp = sub.add_parser(
        "comp-sheet",
        help="Generate a self-contained, zero-CDN <agent-embed> interactive Comp-Sheet Arena HTML.",
    )
    p_comp.add_argument("images", nargs="*", help="Two or more candidate image paths.")
    p_comp.add_argument(
        "--manifest",
        help="Capture the actual editable HTML directions from a project manifest instead of supplying images.",
    )
    p_comp.add_argument("--out", required=True, help="Output HTML file path.")
    p_comp.add_argument("--titles", help='Comma-separated titles (e.g. "Proven,Cross-Hybrid,Wildcard").')
    p_comp.add_argument("--notes", help='Pipe-separated per-candidate notes (e.g. "n1|n2|n3").')
    p_comp.add_argument(
        "--blind",
        action="store_true",
        help="Seal into deterministic CANDIDATE X..U with all titles/notes/filenames stripped.",
    )
    p_comp.add_argument("--seed", type=int, default=42, help="Deterministic seed for --blind mode.")
    p_comp.add_argument(
        "--key-out",
        help="Path to write answer_key.json in --blind mode (default: sibling answer_key.json).",
    )
    p_comp.add_argument(
        "--title",
        default="Comp-Sheet Arena",
        help='Arena header title in non-blind mode (default: "Comp-Sheet Arena").',
    )


def _run_comp_sheet(args: argparse.Namespace) -> int | None:
    parsed_titles = _parse_csv_list(args.titles) if args.titles is not None else None
    parsed_notes = [n.strip() for n in args.notes.split("|")] if args.notes is not None else None
    options = dict(notes=parsed_notes, blind=args.blind, seed=args.seed, key_out=args.key_out, title=args.title)
    if args.manifest:
        from dstack_pinup import capture_sheet

        if args.images or args.titles:
            raise ValueError("Project pin-ups use the sources and labels declared in the manifest.")
        result = capture_sheet(args.manifest, args.out, **options)
    else:
        result = comp_sheet(args.images, args.out, titles=parsed_titles, **options)
    return emit(result, gate=False)


def _add_blind_pack(sub: Any) -> None:
    p_pack = sub.add_parser(
        "blind-pack",
        help="Deterministically pack 2 to 6 candidate images into a leak-free CANDIDATE X..U sheet.",
    )
    p_pack.add_argument(
        "paths",
        nargs="+",
        metavar="IMG ... OUT_DIR",
        help="2 to 6 candidate image paths followed by output directory.",
    )
    p_pack.add_argument("--seed", type=int, default=42, help="Deterministic shuffle seed (default: 42).")
    p_pack.add_argument("--label-a", default="specific", help="Hidden label for A in 2-image mode (default: specific).")
    p_pack.add_argument(
        "--label-b",
        default="generalized",
        help="Hidden label for B in 2-image mode (default: generalized).",
    )
    p_pack.add_argument(
        "--labels",
        help="Comma-separated hidden labels matching image count for 2-6 candidates.",
    )


def _run_blind_pack(args: argparse.Namespace) -> int | None:
    if len(args.paths) < 3:
        raise ValueError(
            "blind-pack requires at least 2 images and an output directory: <img1> <img2> [<img3> ...] <out_dir>"
        )
    img_args = args.paths[:-1]
    out_dir = args.paths[-1]
    parsed_labels = _parse_csv_list(args.labels) if args.labels is not None else None
    if len(img_args) == 2 and parsed_labels is None:
        result = blind_pack(
            img_args[0],
            img_args[1],
            out_dir,
            seed=args.seed,
            label_a=args.label_a,
            label_b=args.label_b,
        )
    else:
        result = blind_pack(
            images=img_args,
            out_dir=out_dir,
            seed=args.seed,
            labels=parsed_labels,
        )
    return emit(result, gate=False)


def _add_blind_lint(sub: Any) -> None:
    p_blint = sub.add_parser(
        "blind-lint",
        help="Scan prompts, files, or directories for blinding & contamination leaks.",
    )
    p_blint.add_argument("path", nargs="?", help="File or directory path to scan.")
    p_blint.add_argument("--text", help="Inline prompt/packet text to scan.")
    p_blint.add_argument(
        "--mode",
        choices=["candidate", "judge", "reviewer"],
        default="candidate",
        help=(
            "Blinding profile: 'candidate' (meta-eval + chain cues), 'judge' (models + variant labels) "
            "or 'reviewer' (models + words that give away the work's history)."
        ),
    )
    p_blint.add_argument(
        "--forbidden-terms",
        help="Optional comma-separated extra forbidden terms (filenames, custom titles, branch names).",
    )


def _run_blind_lint(args: argparse.Namespace) -> int | None:
    result = blind_lint(
        args.path,
        text=args.text,
        mode=args.mode,
        forbidden_terms=args.forbidden_terms,
    )
    return emit(result)


def _add_grade_ab(sub: Any) -> None:
    p_grade = sub.add_parser(
        "grade-ab",
        help="Unseal single/multi-case or dual-pass swapped blind verdicts and emit KEEP/REVERT/TUNE.",
    )
    p_grade.add_argument("--verdict", required=True, help="Path to blind verdict JSON.")
    p_grade.add_argument("--key", required=True, help="Path to answer_key.json.")
    p_grade.add_argument("--metrics-a", help="Optional path to Candidate A metrics JSON.")
    p_grade.add_argument("--metrics-b", help="Optional path to Candidate B metrics JSON.")


def _run_grade_ab(args: argparse.Namespace) -> int | None:
    verdict_data = _load_json_file(args.verdict)
    key_data = _load_json_file(args.key)
    ma = _load_json_file(args.metrics_a) if args.metrics_a else None
    mb = _load_json_file(args.metrics_b) if args.metrics_b else None
    result = grade_ab(verdict_data, key_data, metrics_a=ma, metrics_b=mb)
    return emit(result)


def _add_read_proof(sub: Any) -> None:
    p_read = sub.add_parser("read-proof", help="Ask a finite-choice question about a rendered proof.")
    p_read.add_argument("image")
    p_read.add_argument("--question", required=True, help="Public question to show the reader.")
    p_read.add_argument("--choice", action="append", required=True, help="Possible answer (repeat).")
    p_read.add_argument("--backend", choices=("local", "gemini"), default="local")
    p_read.add_argument("--ballot", help="Output path for a standalone human ballot (required in local mode).")


def _run_read_proof(args: argparse.Namespace) -> int | None:
    from dstack_reader import read_proof

    result = read_proof(args.image, args.question, args.choice, backend=args.backend, ballot_path=args.ballot)
    return emit(result)


def _add_lint_critique(sub: Any) -> None:
    p_lint = sub.add_parser(
        "lint-critique",
        help="Reject unanchored empty adjectives (and optional --unslop AI prose tells) in critique text.",
    )
    p_lint.add_argument("file", nargs="?", help="Path to critique text file.")
    p_lint.add_argument("--text", help="Inline critique text to lint.")
    p_lint.add_argument(
        "--unslop",
        action="store_true",
        help="Also reject AI design-review slop vocabulary, abstract metaphor nouns, and filler phrases.",
    )


def _run_lint_critique(args: argparse.Namespace) -> int | None:
    if args.text is not None and args.file is not None:
        raise ValueError("Provide either <file> or --text, not both.")
    if args.text is not None:
        content = args.text
    elif args.file is not None:
        f = Path(args.file)
        if not f.is_file():
            raise FileNotFoundError(f"Critique file not found: {f}")
        content = f.read_text(encoding="utf-8")
    else:
        raise ValueError("Must provide either <file> or --text.")
    result = lint_critique(content, unslop=args.unslop)
    return emit(result)


def _add_diversity_check(sub: Any) -> None:
    p_div = sub.add_parser(
        "diversity-check",
        help="Audit portfolio perceptual diversity (palette ΔE, polarity spread, operator entropy).",
    )
    p_div.add_argument(
        "paths",
        nargs="+",
        help="Two or more image paths, or directories containing images.",
    )
    p_div.add_argument(
        "--min-palette-de",
        type=float,
        default=14.0,
        help="Minimum mean pairwise palette chord ΔE (default: 14.0).",
    )
    p_div.add_argument(
        "--min-polarity-spread",
        type=float,
        default=0.0,
        help="Minimum light/dark polarity balance spread in [0.0, 1.0] (default: 0.0).",
    )
    p_div.add_argument(
        "--operators-json",
        help="Optional JSON file listing primary operators per prompt to check operator entropy.",
    )


def _run_diversity_check(args: argparse.Namespace) -> int | None:
    ops_payload = _load_json_file(args.operators_json) if args.operators_json else None
    result = diversity_check(
        args.paths,
        min_palette_de=args.min_palette_de,
        min_polarity_spread=args.min_polarity_spread,
        operators_data=ops_payload,
    )
    return emit(result)


def _add_ledger(sub: Any) -> None:
    p_ledger = sub.add_parser(
        "ledger",
        help="Append to, summarize, or diagnose an append-only JSONL visual decision ledger.",
    )
    p_ledger.add_argument("ledger_path", help="Path to JSONL ledger file.")
    ledger_sub = p_ledger.add_subparsers(dest="ledger_cmd", required=True)

    p_add = ledger_sub.add_parser("add", help="Append a kept/reverted hypothesis entry.")
    p_add.add_argument("--rule", required=True, help="Grammar rule ID (e.g. O3, T1-calm-ground, M50).")
    p_add.add_argument("--hypothesis", required=True, help="Single-variable hypothesis tested.")
    p_add.add_argument("--verdict", required=True, choices=["kept", "reverted"], help="Outcome verdict.")
    p_add.add_argument("--before", help="Optional before image/artifact path.")
    p_add.add_argument("--after", help="Optional after image/artifact path.")
    p_add.add_argument("--operators", help="Optional comma-separated operators (e.g. reframe,light-lift).")
    p_add.add_argument("--palette", help="Optional comma-separated hex chord (e.g. #F4F1EA,#1B1A17).")
    p_add.add_argument("--override", help="Optional declared Tier 1 override contract (rule=contract).")
    p_add.add_argument("--premise", help="Optional underlying design premise assumed by this iteration.")
    p_add.add_argument("--delta-e", type=float, help="Optional measured CIE76 ΔE shift from pixel-diff.")

    ledger_sub.add_parser(
        "stats",
        help="Summarize keep rate, failing rules, habit warning, and premise-breaker warning.",
    )
    ledger_sub.add_parser(
        "diagnose",
        help="Mine recurring mistake classes, premise-breaker stops, habit streaks, and override fatigue.",
    )
    p_etsv = ledger_sub.add_parser(
        "export-tsv",
        help="Export JSONL visual decision ledger into pstack decisions.tsv format.",
    )
    p_etsv.add_argument("--out", required=True, help="Output path for pstack decisions.tsv file.")


def _run_ledger(args: argparse.Namespace) -> int | None:
    if args.ledger_cmd == "add":
        result = ledger_add(
            args.ledger_path,
            rule=args.rule,
            hypothesis=args.hypothesis,
            verdict=args.verdict,
            before=args.before,
            after=args.after,
            operators=args.operators,
            palette=args.palette,
            override=args.override,
            premise=args.premise,
            delta_e=args.delta_e,
        )
        return emit(result, gate=False)
    if args.ledger_cmd == "stats":
        result = ledger_stats(args.ledger_path)
        return emit(result, gate=False)
    if args.ledger_cmd == "diagnose":
        result = ledger_diagnose(args.ledger_path)
        return emit(result)
    if args.ledger_cmd == "export-tsv":
        result = ledger_export_tsv(args.ledger_path, args.out)
        return emit(result, gate=False)


def _add_revise(sub: Any) -> None:
    p_revision = sub.add_parser("revise", help="Render a scoped candidate from a pin-up ballot.")
    p_revision.add_argument("--manifest", required=True, help="Editable design project JSON.")
    p_revision.add_argument("--asset", required=True, help="Asset ID to revise.")
    p_revision.add_argument("--verdict", required=True, help="Exported pin-up ballot JSON.")
    p_revision.add_argument("--key", help="Private answer key for a blind ballot.")
    p_revision.add_argument("--out-dir", required=True, help="Project review history and candidate previews.")
    for name, help_text in (
        ("accept-revision", "Promote the specified candidate in its review project."),
        ("undo-revision", "Undo the most recent accepted candidate in its review project."),
    ):
        p_review = sub.add_parser(name, help=help_text)
        p_review.add_argument("--out-dir", required=True)
        p_review.add_argument("--candidate", required=True, help="Candidate ID returned by revise.")


def _run_revise(args: argparse.Namespace) -> int | None:
    import dstack_revision

    if args.command == "revise":
        result = dstack_revision.propose_revision(args.manifest, args.asset, args.verdict, args.out_dir, key=args.key)
    elif args.command == "accept-revision":
        result = dstack_revision.accept_revision(args.out_dir, args.candidate)
    else:
        result = dstack_revision.undo_revision(args.out_dir, args.candidate)
    return emit(result)


def _add_review(sub: Any) -> None:
    p_review = sub.add_parser(
        "review",
        help="Run fresh reviewers over a render, round by round, until a stated stop rule.",
        description=(
            "The review loop. `pack` measures a render and builds one packet per reviewer; the harness starts "
            "the reviewers and saves their replies; `merge` turns the replies into findings; `resolve` records "
            "a decision on each finding or the user's answer to a stop; `status` says what to do next. "
            "`spec` has two readers describe the image the spec calls for, before any render exists. "
            "Each verb prints one JSON object. Read `state` in it, not only the exit code."
        ),
    )
    verbs = p_review.add_subparsers(dest="review_cmd", required=True, metavar="<verb>")

    def verb(name: str, help_text: str) -> Any:
        parser = verbs.add_parser(name, help=help_text, description=help_text)
        parser.add_argument("project", help="Project folder that holds aesthetics.md, design.md and taste.md.")
        parser.add_argument(
            "--target", default="main", help="Name of the loop (default: main). Use another name for a second still."
        )
        return parser

    p_pack = verb("pack", "Measure a render and, when it passes, open a round with five reviewer packets.")
    p_pack.add_argument("render", help="The rendered image to review.")
    p_pack.add_argument(
        "--scene", help="Scene id from design.md (default: the S<digits> in the file name, or the spec's only scene)."
    )
    p_pack.add_argument(
        "--cap", type=int, help="Rounds before the loop stops and asks the user, 2 to 10 (default: 5). First pack only."
    )
    p_pack.add_argument(
        "--packet-root",
        help=(
            "Absolute path of the folder to build the packet folders in "
            "(default: <project>/.essay/reviews/.packets/<hash>/). First pack only."
        ),
    )

    p_merge = verb("merge", "Check the saved replies of the open round and write its findings and report.")
    p_merge.add_argument(
        "--final",
        action="store_true",
        help="Merge even when a reply is missing or invalid; that reviewer is recorded as not run.",
    )

    p_resolve = verb("resolve", "Record a decision on each finding, or the user's answer when the loop has stopped.")
    how = p_resolve.add_mutually_exclusive_group(required=True)
    how.add_argument("--decisions", metavar="FILE", help="JSON file with fix, keep or ask for each finding.")
    how.add_argument(
        "--answer",
        choices=["continue", "accept", "back", "spec-change"],
        help="The user's answer to a stop. Needs --user-words.",
    )
    p_resolve.add_argument("--user-words", metavar="TEXT", help="What the user said, in their own words.")
    p_resolve.add_argument(
        "--add-rounds", type=int, metavar="N", help="With --answer continue: rounds to add (default: 2)."
    )

    p_status = verb("status", "Print the state of the loop and what to do next. Writes nothing.")
    p_status.add_argument(
        "--after", metavar="HEAD", help="A log_head from an earlier call; reports if the log was cut since."
    )

    p_spec = verb("spec", "Have two readers describe the image the spec calls for and list where they differ.")
    p_spec.add_argument(
        "--packet-root",
        help=(
            "Absolute path of the folder to build the two packet folders in "
            "(default: <project>/.essay/reviews/.packets/<hash>/)."
        ),
    )

    p_plant = verb(
        "bench-plant", "Make copies of the last reviewed render with one known defect each, to test the reviewers."
    )
    p_plant.add_argument("--out", required=True, metavar="DIR", help="Empty folder for the copies and manifest.json.")
    p_score = verb("bench-score", "Report which planted defects the gate or the reviewers caught.")
    p_score.add_argument("--manifest", required=True, metavar="FILE", help="The manifest.json bench-plant wrote.")


def _run_review(args: argparse.Namespace) -> int | None:
    from .. import review_bench, review_loop

    verb = args.review_cmd
    if verb == "bench-plant":
        result, code = review_bench.bench_plant(args.project, args.out, target=args.target)
    elif verb == "bench-score":
        result, code = review_bench.bench_score(args.project, args.manifest)
    elif verb == "pack":
        result, code = review_loop.review_pack(
            args.project,
            args.render,
            target=args.target,
            scene=args.scene,
            cap=args.cap,
            packet_root=args.packet_root,
        )
    elif verb == "merge":
        result, code = review_loop.review_merge(args.project, target=args.target, final=args.final)
    elif verb == "resolve":
        result, code = review_loop.review_resolve(
            args.project,
            target=args.target,
            decisions=args.decisions,
            answer=args.answer,
            user_words=args.user_words,
            add_rounds=args.add_rounds,
        )
    elif verb == "status":
        result, code = review_loop.review_status(args.project, target=args.target, after=args.after)
    elif verb == "spec":
        result, code = review_loop.review_spec(args.project, target=args.target, packet_root=args.packet_root)
    else:
        return None
    emit(result, gate=False)
    return code


COMMANDS: tuple[Command, ...] = (
    Command(("comp-sheet",), _add_comp_sheet, _run_comp_sheet),
    Command(("blind-pack",), _add_blind_pack, _run_blind_pack),
    Command(("blind-lint",), _add_blind_lint, _run_blind_lint),
    Command(("grade-ab",), _add_grade_ab, _run_grade_ab),
    Command(("read-proof",), _add_read_proof, _run_read_proof),
    Command(("lint-critique",), _add_lint_critique, _run_lint_critique),
    Command(("diversity-check",), _add_diversity_check, _run_diversity_check),
    Command(("ledger",), _add_ledger, _run_ledger),
    Command(("revise", "accept-revision", "undo-revision"), _add_revise, _run_revise),
    Command(("review",), _add_review, _run_review),
)
