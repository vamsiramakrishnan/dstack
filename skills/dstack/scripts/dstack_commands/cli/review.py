"""The ``review`` commands."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Any, NamedTuple

from ..blind import blind_pack, grade_ab
from ..common import _load_json_file, _parse_csv_list, emit
from ..comp_sheet import comp_sheet
from ..compare import diversity_check
from ..critique import lint_critique
from ..dare import dare
from ..drafts import ALIVE, DEFAULT_MAKER, KINDS, change_draft, make_drafts
from ..edit_study import BUILT_IN_SEEDS, DEFAULT_GEMINI_MODEL, run_edit_study
from ..goldfish import DEFAULT_CRITIC, ask_goldfish, judge, start_loop
from ..play import make_plays
from ..polish import polish_draft
from ..review_ledger import (
    STRUCTURAL_AXES,
    ledger_add_finding,
    ledger_build_acceptance_pack,
    ledger_init,
    ledger_record_revision,
    ledger_status,
    ledger_verify_finding,
)
from ..review_sheet import build_review_sheet
from ..rooms import listen_room, motion_pair, script_rehearse
from ..sketches import SHAPES, make_sketches
from ..ways import EFFECTS, MEDIA, keep_way, suggest_ways
from ._registry import Command, add_backend

SUMMARY = "Compare versions and record decisions"

SEED_HELP = "Repeat a shuffle. By default each blind run draws a new one and records it only in the answer key."
KEY_HELP = "Where to write the private answer key (default: answer_key.json beside the output)."


class Action(NamedTuple):
    """One action of a command such as ``review-ledger``: its own options and an example that runs."""

    summary: str
    example: str
    options: dict[str, dict[str, Any]]


def add_actions(parser: argparse.ArgumentParser, target: str, target_help: str, actions: dict[str, Action]) -> None:
    """Give each action its own parser, with its own options and the required ones marked.

    Two habits of the older flat parser still work. Options can come before the action name. An option that belongs
    to another action is accepted, left out of the help, and reported by ``unused_options``.
    """
    every = {flag: spec for action in actions.values() for flag, spec in action.options.items()}
    takes_value = {flag: spec.get("action") != "store_true" for flag, spec in every.items()}
    sub = parser.add_subparsers(dest="action", required=True, metavar="<action>")
    for name, action in actions.items():
        child = sub.add_parser(
            name,
            help=action.summary,
            description=f"{action.summary}.",
            epilog=f"example:\n  dstack_cli.py {action.example}",
            formatter_class=argparse.RawDescriptionHelpFormatter,
        )
        child.add_argument(target, help=target_help)
        for flag, spec in action.options.items():
            child.add_argument(flag, **spec)
        for flag, spec in every.items():
            if flag not in action.options:
                kind = {"action": spec["action"]} if "action" in spec else {}
                child.add_argument(
                    flag, dest=f"unused:{flag}", default=argparse.SUPPRESS, help=argparse.SUPPRESS, **kind
                )

    parse = parser.parse_known_args

    def action_first(args: list[str] | None = None, namespace: Any = None) -> Any:
        args, at = list(args or []), 0
        while at < len(args) and args[at].startswith("--"):
            matches = [args[at]] if args[at] in takes_value else [f for f in takes_value if f.startswith(args[at])]
            at += 2 if matches and all(takes_value[flag] for flag in matches) else 1
        if 0 < at < len(args):
            args.insert(0, args.pop(at))
        return parse(args, namespace)

    parser.parse_known_args = action_first  # type: ignore[method-assign]


def unused_options(args: argparse.Namespace) -> list[str]:
    return [f"{key[7:]} was not used by '{args.action}'." for key in vars(args) if key.startswith("unused:")]


def emit_action(args: argparse.Namespace, result: dict[str, Any], *, gate: bool = False) -> int:
    unused = unused_options(args)
    if unused:
        result = {**result, "unused": [*result.get("unused", []), *unused]}
    return emit(result, gate=gate)


def text_or_file(value: str) -> str:
    """The text itself, or what is in the file that it names, so that a path never stands in for a brief."""
    if os.path.isfile(value):
        return Path(value).read_text(encoding="utf-8")
    if len(value.split()) == 1 and Path(value).suffix.lower() in (".txt", ".md", ".markdown"):
        raise FileNotFoundError(f"Brief not found: {value}")
    return value


_DRAFTS_COMMON: dict[str, dict[str, Any]] = {
    "--fonts": {
        "help": "A stylesheet with @font-face rules, whose fonts the pieces may use (default: Google Fonts, by link).",
    },
    "--backend": {
        "choices": ("local", "gemini"),
        "default": "local",
        "help": "local writes the notes for your own agents, one step for each call. gemini makes the pieces and their "
        "pictures, sends the request to Google and costs about 6 dollars for each draft (default: local).",
    },
    "--model": {"default": DEFAULT_MAKER, "help": f"Gemini model that makes the pieces (default: {DEFAULT_MAKER})."},
}
_DRAFTS_ACTIONS: dict[str, Action] = {
    "sketch": Action(
        "Sketch the first view in many far-apart styles, for the user to choose from",
        'drafts sketch drafts --medium page --brief "A page for a lighthouse that takes two guests for one night"',
        {
            "--medium": {"required": True, "choices": tuple(SHAPES), "help": "What you are making."},
            "--brief": {
                "required": True,
                "help": "The whole request with its facts, or a text file that holds it. Not a summary.",
            },
            "--taste": {"help": "What this user liked and disliked before, such as TASTE.md."},
            "--looks": {
                "type": int,
                "default": 24,
                "help": "How many styles, 1 to 60 (default: 24). A higher number later adds more to those that are there.",
            },
            "--backend": {
                "choices": ("local", "gemini"),
                "default": "local",
                "help": "local writes the notes and prompts for your own agents and image tool. gemini makes the sketches, "
                "sends the request to Google and costs about 10 cents for each (default: local).",
            },
            "--model": {
                "default": DEFAULT_MAKER,
                "help": f"Gemini model that finds the styles (default: {DEFAULT_MAKER}).",
            },
        },
    ),
    "play": Action(
        "Build small things to play with, each from one act of the hand, before anybody designs the page",
        'drafts play drafts --medium page --brief "A page for a lighthouse that takes two guests for one night"',
        {
            "--medium": {"required": True, "choices": ALIVE, "help": "What you are making."},
            "--brief": {
                "required": True,
                "help": "The whole request with its facts, or a text file that holds it. Not a summary.",
            },
            "--data": {"help": "The data behind it. A .json file is read while it runs, as data.js next to it."},
            "--taste": {"help": "What this user liked and disliked before, such as TASTE.md."},
            "--plays": {"type": int, "default": 6, "help": "How many, 1 to 12 (default: 6)."},
            **_DRAFTS_COMMON,
        },
    ),
    "make": Action(
        "Make several complete pieces from different ideas, each built twice, compared and repaired",
        'drafts make drafts --medium page --brief "A page for a lighthouse that takes two guests for one night"',
        {
            "--medium": {
                "required": True,
                "choices": tuple(KINDS),
                "help": "What you are making. A screen is one view of an app, and a story is a visual essay.",
            },
            "--brief": {
                "required": True,
                "help": "The whole request with its facts, or a text file that holds it. Not a summary.",
            },
            "--data": {
                "help": "The table behind it, as text such as CSV. A chart needs it. A page, screen or story reads a .json file "
                "while it runs, as data.js next to it, so you can replace the data later without a new design."
            },
            "--taste": {"help": "What this user liked and disliked before, such as TASTE.md. It goes to the makers."},
            "--ideas": {"type": int, "default": 4, "help": "How many drafts, 1 to 6 (default: 4)."},
            "--looks": {"help": "Build these sketches of 'drafts sketch' instead of new ideas, such as 3,7."},
            "--plays": {"help": "Build whole pieces out of these results of 'drafts play', such as 2,5."},
            "--way": {
                "metavar": "WAY",
                "help": "One of the drafts is told in this way, and the others are not, so that you can compare. The names are "
                "those of 'ways', such as one-part-builds-all. Without it, at most one draft uses a way.",
            },
            "--size": {"help": "Pixels of a picture or a chart, such as 2400x3400."},
            **_DRAFTS_COMMON,
        },
    ),
    "change": Action(
        "Make the next version of one draft from what the user says",
        'drafts change examples/drafts --draft 1 --say "The lamp is lovely, and I cannot read the price"',
        {
            "--draft": {
                "required": True,
                "help": "The number of the draft, such as 2, or one version of it, such as 2/v1.",
            },
            "--say": {"required": True, "help": "What the user said about it, in their words."},
            **_DRAFTS_COMMON,
        },
    ),
    "polish": Action(
        "Finish a draft that exists: measure it, decide one system out of it, and bring every part into it",
        "drafts polish examples/drafts --draft 1",
        {
            "--draft": {
                "required": True,
                "help": "The number of the draft, such as 2, or one version of it, such as 2/v3.",
            },
            "--after": {
                "help": "The master whose hand it gets, and a work if you have one in mind, such as 'William Nicholson, An Alphabet'. "
                "Without it, dstack looks at works in museums and chooses."
            },
            "--taste": {"help": "What this user liked and disliked before, such as TASTE.md."},
            "--backend": {
                "choices": ("local", "gemini"),
                "default": "local",
                "help": "local measures it and writes the notes for your own agents. gemini does it all, sends the request and "
                "the piece to Google and costs about 10 dollars and 45 minutes (default: local).",
            },
            "--model": {"default": DEFAULT_MAKER, "help": f"Gemini model for it (default: {DEFAULT_MAKER})."},
        },
    ),
}


def _add_drafts(sub: Any) -> None:
    p = sub.add_parser("drafts", help="Make several complete pieces from daring ideas, for the user to choose from")
    add_actions(p, "folder", "Folder for the drafts, such as drafts in the project.", _DRAFTS_ACTIONS)


def _run_drafts(args: argparse.Namespace) -> int | None:
    if args.action == "sketch":
        options = {name: getattr(args, name) for name in ("taste", "looks", "backend", "model")}
        return emit_action(
            args, make_sketches(args.folder, args.medium, text_or_file(args.brief), **options), gate=True
        )
    if args.action == "polish":
        return emit_action(
            args,
            polish_draft(
                args.folder, args.draft, taste=args.taste, after=args.after, backend=args.backend, model=args.model
            ),
            gate=True,
        )
    common = {"fonts": args.fonts, "backend": args.backend, "model": args.model}
    if args.action == "play":
        options = {name: getattr(args, name) for name in ("data", "taste", "plays")} | common
        return emit_action(args, make_plays(args.folder, args.medium, text_or_file(args.brief), **options), gate=True)
    if args.action == "change":
        return emit_action(args, change_draft(args.folder, args.draft, args.say, **common), gate=True)
    names = ("data", "taste", "ideas", "way", "size")
    options = {name: getattr(args, name) for name in names} | common
    for name in ("looks", "plays"):
        given = getattr(args, name)
        try:
            options[name] = [int(number) for number in _parse_csv_list(given)] if given else ()
        except ValueError:
            raise ValueError(f"--{name} takes numbers, such as 3,7, not {given}.") from None
    return emit_action(args, make_drafts(args.folder, args.medium, text_or_file(args.brief), **options), gate=True)


def _add_comp_sheet(sub: Any) -> None:
    p_comp = sub.add_parser(
        "comp-sheet",
        help="Put candidates side by side on one interactive page",
    )
    p_comp.add_argument("images", nargs="*", help="Two or more candidate image paths.")
    p_comp.add_argument(
        "--manifest",
        help="Capture editable HTML directions from a project manifest instead of supplying images.",
    )
    p_comp.add_argument("--out", required=True, help="Output HTML file path.")
    p_comp.add_argument("--titles", help='Comma-separated titles (e.g. "Proven,Cross-Hybrid,Wildcard").')
    p_comp.add_argument("--notes", help='Pipe-separated per-candidate notes (e.g. "n1|n2|n3").')
    p_comp.add_argument(
        "--blind",
        action="store_true",
        help="Shuffle the images and call them X, Y, Z, W, V and U. No title, note or file name is on the page.",
    )
    p_comp.add_argument(
        "--reveal",
        action="store_true",
        help="With --blind: show the names once a choice is saved. Anyone who reads the page source can find them.",
    )
    p_comp.add_argument("--seed", type=int, default=None, help=SEED_HELP)
    p_comp.add_argument("--key-out", help=KEY_HELP)
    p_comp.add_argument("--title", help='Page title (default: "Compare versions").')


def _run_comp_sheet(args: argparse.Namespace) -> int | None:
    parsed_titles = _parse_csv_list(args.titles) if args.titles is not None else None
    parsed_notes = [n.strip() for n in args.notes.split("|")] if args.notes is not None else None
    options = {name: getattr(args, name) for name in ("blind", "seed", "key_out", "title", "reveal")}
    options["notes"] = parsed_notes
    if args.manifest:
        from dstack_pinup import capture_sheet

        if args.images or args.titles:
            raise ValueError("Project pin-ups use the sources and labels declared in the manifest.")
        result = capture_sheet(args.manifest, args.out, **options)
    else:
        result = comp_sheet(args.images, args.out, titles=parsed_titles, **options)
    if args.blind and args.title:
        result.setdefault("unused", []).append("--title is not shown on a blind sheet.")
    return emit(result, gate=False)


_LOOP_ACTIONS: dict[str, Action] = {
    "start": Action(
        "Write an empty plan and show its questions",
        "loop start piece.json --medium page",
        {
            "--medium": {"required": True, "choices": tuple(MEDIA), "help": "What you are making."},
            "--brief": {"default": "", "help": "The whole request with its facts, in the words of the user."},
        },
    ),
    "ask": Action(
        "Keep this version and make a packet for critics who know nothing",
        "loop ask examples/loop/piece.json --out-dir packet",
        {
            "--out-dir": {"required": True, "help": "Folder to hand to the critics. It must be new or empty."},
            "--changed": {
                "help": "From the second round: the one part that you changed, or 'all' for a new structure."
            },
            "--sketch": {
                "action": "store_true",
                "help": "It is rough, and the files under 'deliver' may not exist yet. Compare two ideas like this before you "
                "finish one: the second time with --changed all.",
            },
            "--fix": {
                "action": "store_true",
                "help": "You only repaired mistakes, in any part. Nobody votes on that, so critics see this version alone.",
            },
            "--cut": {
                "action": "store_true",
                "help": "You only took things out, from any part. Critics then see this version alone, because next to "
                "a fuller one they want everything back.",
            },
            "--why": {"default": "", "help": "What the change should do, or what you took out."},
            "--backend": {
                "choices": ("local", "gemini"),
                "default": "local",
                "help": "Local only writes the packet. Gemini also asks the critics, and sends them the views.",
            },
            "--readers": {"type": int, "default": 4, "help": "With --backend gemini: how many critics (default: 4)."},
            "--model": {"default": DEFAULT_CRITIC, "help": f"With --backend gemini (default: {DEFAULT_CRITIC})."},
        },
    ),
    "judge": Action(
        "Keep or undo the change, and name the one part to work on next",
        "loop judge examples/loop/asked.json --answers examples/loop/answers.json",
        {
            "--answers": {"required": True, "help": "JSON list with what each critic answered, in any order."},
            "--story": {
                "choices": ("fits", "misses"),
                "help": "Whether the readers tell what the piece should say. It is not done until this fits.",
            },
            "--closer": {
                "choices": ("new", "old", "same"),
                "help": "Which version makes the readers tell more of what you meant. It outweighs which one they like.",
            },
        },
    ),
}


def _add_loop(sub: Any) -> None:
    p = sub.add_parser("loop", help="Let critics without a memory improve a piece, one part at a time")
    add_actions(p, "file", "Path to the plan of the piece.", _LOOP_ACTIONS)


def _run_loop(args: argparse.Namespace) -> int | None:
    if args.action == "start":
        return emit_action(args, start_loop(args.file, args.medium, args.brief))
    if args.action == "judge":
        return emit_action(args, judge(args.file, args.answers, story=args.story, closer=args.closer))
    if not 1 <= args.readers <= 12:
        raise ValueError("--readers takes a number from 1 to 12.")
    names = ("changed", "cut", "fix", "sketch", "why", "backend", "readers", "model")
    options = {name: getattr(args, name) for name in names}
    return emit_action(args, ask_goldfish(args.file, args.out_dir, **options))


_WAYS_ACTIONS: dict[str, Action] = {
    "suggest": Action(
        "Offer two ways that suit this person, and a wild card",
        'ways suggest taste.jsonl --does one-left --medium chart --brief "Only one store lost money"',
        {
            "--does": {
                "required": True,
                "choices": tuple(EFFECTS),
                "help": "What the viewer goes through. "
                + ". ".join(f"{name}: {text}" for name, text in EFFECTS.items()),
            },
            "--medium": {"required": True, "choices": tuple(MEDIA), "help": "What you are making."},
            "--brief": {"required": True, "help": "One line on what the piece is about."},
        },
    ),
    "dare": Action(
        "Find an idea for a film or a scene. For anything else, 'drafts make' finds ideas and builds them",
        'ways dare dare.json --medium film --brief "Twelve seconds about the last bus of the night"',
        {
            "--medium": {"required": True, "choices": tuple(MEDIA), "help": "What you are making."},
            "--brief": {
                "required": True,
                "help": "The whole request with its facts, not a summary. With data, add what you found in it.",
            },
            "--data": {
                "help": "The table behind it, as text such as CSV. A chart needs it: new ideas come from facts that nobody "
                "asked about.",
            },
            "--backend": {
                "choices": ("local", "gemini"),
                "default": "local",
                "help": "local writes the note for your own agents, one step for each call. gemini asks for you, sends the "
                "request to Google and costs a few cents (default: local).",
            },
            "--model": {"default": DEFAULT_CRITIC, "help": f"Gemini model (default: {DEFAULT_CRITIC})."},
        },
    ),
    "keep": Action(
        "Write down which way was chosen, against which, and why",
        'ways keep taste.jsonl --way gray-but-one --over twins --why "I saw it at once"',
        {
            "--way": {"required": True, "help": "The way that was chosen."},
            "--over": {"required": True, "help": "Comma-separated ways that lost."},
            "--why": {"required": True, "help": "The reason, in the words of the person who chose."},
            "--by": {
                "choices": ("user", "reader"),
                "default": "user",
                "help": "Who chose. Only the choices of the user change what is offered (default: user).",
            },
            "--brief": {"default": "", "help": "What the piece was about."},
        },
    ),
}


def _add_ways(sub: Any) -> None:
    p = sub.add_parser("ways", help="Suggest ways to say something, and learn which ones this person keeps")
    add_actions(p, "file", "Path to the record of choices, such as taste.jsonl in the project.", _WAYS_ACTIONS)


def _run_ways(args: argparse.Namespace) -> int | None:
    if args.action == "suggest":
        return emit_action(args, suggest_ways(args.file, args.does, args.medium, args.brief))
    if args.action == "dare":
        return emit_action(
            args,
            dare(args.file, args.medium, args.brief, data=args.data, backend=args.backend, model=args.model),
        )
    over = _parse_csv_list(args.over)
    return emit_action(args, keep_way(args.file, args.way, over, args.why, by=args.by, brief=args.brief))


def _add_blind_pack(sub: Any) -> None:
    p_pack = sub.add_parser(
        "blind-pack",
        help="Shuffle candidates onto an unlabelled sheet and keep the key apart",
    )
    p_pack.add_argument(
        "paths",
        nargs="+",
        metavar="IMG ... OUT_DIR",
        help="2 to 6 candidate image paths followed by output directory.",
    )
    p_pack.add_argument("--seed", type=int, default=None, help=SEED_HELP)
    p_pack.add_argument("--key-out", help=KEY_HELP)
    p_pack.add_argument("--labels", help="Comma-separated names for the answer key (default: the file names).")
    p_pack.add_argument("--label-a", default=None, help="With two images: the name of the first in the answer key.")
    p_pack.add_argument("--label-b", default=None, help="With two images: the name of the second in the answer key.")


def _run_blind_pack(args: argparse.Namespace) -> int | None:
    if len(args.paths) < 3:
        raise ValueError(
            "blind-pack requires at least 2 images and an output directory: <img1> <img2> [<img3> ...] <out_dir>"
        )
    img_args = args.paths[:-1]
    out_dir = args.paths[-1]
    parsed_labels = _parse_csv_list(args.labels) if args.labels is not None else None
    if (len(img_args) != 2 or parsed_labels is not None) and (args.label_a is not None or args.label_b is not None):
        raise ValueError("--label-a and --label-b are for two images without --labels. Put every name in --labels.")
    result = blind_pack(
        images=img_args,
        out_dir=out_dir,
        seed=args.seed,
        labels=parsed_labels,
        label_a=args.label_a,
        label_b=args.label_b,
        key_out=args.key_out,
    )
    return emit(result, gate=False)


def _add_grade_ab(sub: Any) -> None:
    p_grade = sub.add_parser(
        "grade-ab",
        help="Open the answer key and name the version that was chosen",
    )
    p_grade.add_argument(
        "--verdict",
        required=True,
        help='JSON file with the choice: {"prefer": "X"}, or "tie". With "cases" it is an experiment that asks whether '
        "change B beats A, and the answer is KEEP, REVERT or TUNE.",
    )
    p_grade.add_argument("--key", required=True, help="The answer key that was written with the sheet.")
    p_grade.add_argument("--metrics-a", help="For an experiment: JSON file with measurements of A.")
    p_grade.add_argument("--metrics-b", help="For an experiment: JSON file with measurements of B.")


def _run_grade_ab(args: argparse.Namespace) -> int | None:
    verdict_data = _load_json_file(args.verdict)
    key_data = _load_json_file(args.key)
    ma = _load_json_file(args.metrics_a) if args.metrics_a else None
    mb = _load_json_file(args.metrics_b) if args.metrics_b else None
    result = grade_ab(verdict_data, key_data, metrics_a=ma, metrics_b=mb)
    return emit(result)


def _add_lint_critique(sub: Any) -> None:
    p_lint = sub.add_parser(
        "lint-critique",
        help="Reject a critique that praises without evidence",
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
        help="Check that the images of a set do not all look alike",
    )
    p_div.add_argument("paths", nargs="+", help="Two or more image paths, or directories containing images.")
    p_div.add_argument(
        "--min-palette-de", type=float, default=14.0, help="Minimum mean pairwise palette ΔE (default: 14.0)."
    )
    p_div.add_argument(
        "--min-polarity-spread", type=float, default=0.0, help="Minimum light/dark polarity spread (default: 0.0)."
    )
    p_div.add_argument("--operators-json", help="Optional JSON file listing primary operators per prompt.")


def _run_diversity_check(args: argparse.Namespace) -> int | None:
    ops_payload = _load_json_file(args.operators_json) if args.operators_json else None
    result = diversity_check(
        args.paths,
        min_palette_de=args.min_palette_de,
        min_polarity_spread=args.min_polarity_spread,
        operators_data=ops_payload,
    )
    return emit(result)


def _add_script_rehearse(sub: Any) -> None:
    p = sub.add_parser(
        "script-rehearse",
        help="Read a script aloud against the clock before rendering anything",
    )
    p.add_argument("plan", help="Path to .srt subtitle file or edit.json beat map.")
    p.add_argument("--out", required=True, help="Output HTML file path.")
    p.add_argument("--audio", default=None, help="Optional soundtrack or narration audio path.")
    p.add_argument("--fps", type=float, default=None, help="Frame rate for frame-indexed plans (default: 60).")
    p.add_argument("--title", default=None, help="Optional HTML title override.")
    p.add_argument("--no-embed", action="store_true", help="Reference audio via relative path instead of data URI.")


def _run_script_rehearse(args: argparse.Namespace) -> int | None:
    result = script_rehearse(
        args.plan,
        args.out,
        audio_path=args.audio,
        fps=60.0 if args.fps is None else args.fps,
        title=args.title,
        embed_media=not args.no_embed,
    )
    if args.fps is not None and Path(args.plan).suffix.lower() == ".srt":
        result["unused"] = ["--fps was not used: .srt times are in seconds."]
    return emit(result, gate=False)


def _add_motion_pair(sub: Any) -> None:
    p = sub.add_parser(
        "motion-pair",
        help="Play two clips side by side, matched frame by frame",
    )
    p.add_argument("clip_a", help="Path to first video clip (MP4/WebM).")
    p.add_argument("clip_b", help="Path to second video clip (MP4/WebM).")
    p.add_argument("--out", required=True, help="Output HTML file path.")
    p.add_argument("--frame-a", type=int, default=0, help="Aligned event frame index in clip A (default: 0).")
    p.add_argument("--frame-b", type=int, default=0, help="Aligned event frame index in clip B (default: 0).")
    p.add_argument("--label-a", default=None, help="Optional label for clip A.")
    p.add_argument("--label-b", default=None, help="Optional label for clip B.")
    p.add_argument("--blind", action="store_true", help="Seal into CANDIDATE X/Y and write answer_key.json.")
    p.add_argument("--seed", type=int, default=None, help=SEED_HELP)
    p.add_argument("--key-out", default=None, help=KEY_HELP)
    p.add_argument("--title", default="Motion Pair Studio", help="Header title.")
    p.add_argument("--no-embed", action="store_true", help="Reference clips via relative paths instead of data URIs.")


def _run_motion_pair(args: argparse.Namespace) -> int | None:
    result = motion_pair(
        args.clip_a,
        args.clip_b,
        args.out,
        frame_a=args.frame_a,
        frame_b=args.frame_b,
        label_a=args.label_a,
        label_b=args.label_b,
        blind=args.blind,
        seed=args.seed,
        key_out=args.key_out,
        title=args.title,
        embed_media=not args.no_embed,
    )
    return emit(result, gate=False)


def _add_listen_room(sub: Any) -> None:
    p = sub.add_parser(
        "listen-room",
        help="Compare sound mixes at matched loudness",
    )
    p.add_argument("tracks", nargs="+", help="Two or more audio track paths (WAV/MP3/M4A).")
    p.add_argument("--out", required=True, help="Output HTML file path.")
    p.add_argument("--labels", default=None, help="Comma-separated labels matching track count.")
    p.add_argument("--picture", default=None, help="Optional locked MP4 picture to audition mixes against.")
    p.add_argument("--cues", default=None, help="Optional .srt, edit.json, or contact.json for cue-loop chips.")
    p.add_argument("--sfx", default=None, help="Optional isolated post-fader SFX stem WAV for solo/mute check.")
    p.add_argument(
        "--target-lufs", type=float, default=-14.0, help="Constant-gain loudness match target (default: -14)."
    )
    p.add_argument("--fps", type=float, default=None, help="Frame rate for frame-indexed cues (default: 60).")
    p.add_argument("--blind", action="store_true", help="Seal into TRACK X..U and write answer_key.json.")
    p.add_argument("--seed", type=int, default=None, help=SEED_HELP)
    p.add_argument("--key-out", default=None, help=KEY_HELP)
    p.add_argument("--title", default="Listening Room", help="Header title.")
    p.add_argument("--no-embed", action="store_true", help="Reference media via relative paths instead of data URIs.")


def _run_listen_room(args: argparse.Namespace) -> int | None:
    parsed_labels = _parse_csv_list(args.labels) if args.labels is not None else None
    result = listen_room(
        args.tracks,
        args.out,
        labels=parsed_labels,
        picture_path=args.picture,
        cues_path=args.cues,
        sfx_path=args.sfx,
        target_lufs=args.target_lufs,
        fps=60.0 if args.fps is None else args.fps,
        blind=args.blind,
        seed=args.seed,
        key_out=args.key_out,
        title=args.title,
        embed_media=not args.no_embed,
    )
    if args.fps is not None and args.cues is None:
        result.setdefault("unused", []).append("--fps was not used: it applies to --cues.")
    return emit(result, gate=False)


def _add_edit_study(sub: Any) -> None:
    p = sub.add_parser(
        "edit-study",
        help="Study how reference videos cut, and save it as a playbook",
    )
    p.add_argument(
        "sources",
        nargs="*",
        help="YouTube URLs, local video paths (.mp4/.webm/.mov), Gemini files/<id> URIs, or a curated .md/.txt/.json study list.",
    )
    p.add_argument(
        "--text",
        default=None,
        help="Inline curated study list text (supports numbered blocks, URLs, titles/creators, and notes).",
    )
    p.add_argument(
        "--seed",
        choices=sorted(BUILT_IN_SEEDS.keys()),
        default=None,
        help="Seed playbook with a built-in editing canon (e.g. pacing-and-story).",
    )
    p.add_argument(
        "--merge",
        action="append",
        default=[],
        help="Prior dstack.edit-study/v1 playbook JSON to merge into this study (repeatable).",
    )
    add_backend(p)
    p.add_argument(
        "--model",
        default=DEFAULT_GEMINI_MODEL,
        help=f"Gemini model ID when --backend gemini (default: {DEFAULT_GEMINI_MODEL}).",
    )
    p.add_argument(
        "--processing",
        choices=("default", "static", "agentic"),
        default="default",
        help="Gemini video processing mode: default (frames+audio), static (custom fps/offsets), or agentic (long-form background).",
    )
    p.add_argument(
        "--fps",
        type=float,
        default=None,
        help="Optional static frame sampling rate in (0, 24] (forces sound-on static mode).",
    )
    p.add_argument("--start-offset", default=None, help="Optional clip start offset (e.g. '45s' or '01:15').")
    p.add_argument("--end-offset", default=None, help="Optional clip end offset (e.g. '120s' or '02:00').")
    p.add_argument(
        "--resolution",
        choices=("low", "medium", "high"),
        default=None,
        help="Optional Gemini video frame media resolution.",
    )
    p.add_argument(
        "--keep-flagged-notes",
        action="store_true",
        help="Keep author notes from flagged/offline entries as explicitly tagged note_seeded_unwatched choices.",
    )
    p.add_argument("--title", default=None, help="Optional study/playbook title override.")
    p.add_argument("--question", default=None, help="Optional guiding editorial question.")
    p.add_argument("--out", default=None, help="Optional output path for dstack.edit-study/v1 JSON playbook.")
    p.add_argument(
        "--emit-skill",
        default=None,
        help="Optional target directory to compile a reusable, skill_audit-clean editing skill (SKILL.md + skill.toml + references/).",
    )
    p.add_argument(
        "--skill-name", default=None, help="Optional slug name for --emit-skill (defaults to directory basename)."
    )
    p.add_argument(
        "--out-room",
        default=None,
        help="Optional output HTML path for a zero-CDN interactive Cut-Seam Study Room.",
    )
    p.add_argument("--workers", type=int, default=1, help="Parallel Gemini study workers in [1, 4] (default: 1).")
    p.add_argument(
        "--timeout", type=int, default=240, help="HTTP timeout per live video study in seconds (default: 240)."
    )


def _run_edit_study(args: argparse.Namespace) -> int | None:
    if not args.sources and not args.text and not args.seed and not args.merge:
        raise ValueError("Provide at least one video URL/path/study list, --text, --seed, or --merge playbook.")
    result = run_edit_study(
        args.sources,
        inline_text=args.text,
        seed=args.seed,
        merge_playbooks=args.merge,
        backend=args.backend,
        model=args.model,
        processing=args.processing,
        fps=args.fps,
        start_offset=args.start_offset,
        end_offset=args.end_offset,
        resolution=args.resolution,
        keep_flagged_notes=args.keep_flagged_notes,
        title=args.title,
        guiding_question=args.question,
        out_playbook=args.out,
        emit_skill_dir=args.emit_skill,
        skill_name=args.skill_name,
        out_room=args.out_room,
        workers=args.workers,
        timeout=args.timeout,
    )
    given = {
        "--model": args.model != DEFAULT_GEMINI_MODEL,
        "--processing": args.processing != "default",
        "--fps": args.fps is not None,
        "--start-offset": args.start_offset is not None,
        "--end-offset": args.end_offset is not None,
        "--resolution": args.resolution is not None,
        "--workers": args.workers != 1,
    }
    unused = []
    if result["backend"] == "local":
        unused = [f"{flag} was not used: it applies to --backend gemini." for flag, used in given.items() if used]
    if args.skill_name and not args.emit_skill:
        unused.append("--skill-name was not used: it applies to --emit-skill.")
    if unused:
        result["unused"] = unused
    return emit(result, gate=False, saved=("choices", "receipts") if args.out else ())


def _add_review_sheet(sub: Any) -> None:
    p = sub.add_parser(
        "review-sheet",
        help="Crop the same regions out of each version at full size",
    )
    p.add_argument("--out", required=True, help="Output PNG path (or prefix when paginated).")
    p.add_argument("--labels", nargs="+", default=None, help="Column version labels.")
    p.add_argument(
        "--row", action="append", nargs="+", default=None, help="Region label followed by matching 1:1 crop files."
    )
    p.add_argument(
        "--images",
        nargs="+",
        default=None,
        help="Full-size images to slice at 1:1 scale via --region or --from-feedback.",
    )
    p.add_argument(
        "--region", action="append", default=None, dest="regions", help="Normalized bbox ID:x,y,w,h (repeatable)."
    )
    p.add_argument("--from-feedback", default=None, help="Workbench pending feedback JSON path to auto-slice regions.")
    p.add_argument("--pad-px", type=int, default=None, help="Margin in pixels around sliced regions (default: 16).")
    p.add_argument(
        "--max-side",
        type=int,
        default=1800,
        help="Largest page width and height (default: 1800). Wide rows are stacked, long sheets get more pages.",
    )
    p.add_argument("--blind", action="store_true", help="Shuffle version columns into neutral CANDIDATE X..U labels.")
    p.add_argument("--seed", type=int, default=None, help=SEED_HELP)
    p.add_argument("--key-out", default=None, help=KEY_HELP)
    p.add_argument(
        "--diff-strip", action="store_true", help="Append perceptual CIE76 Delta-E diff column (2 versions only)."
    )
    p.add_argument("--view-code", action="store_true", help="Stamp a 4-character CODE that shows the sheet was opened.")


def _run_review_sheet(args: argparse.Namespace) -> int | None:
    return emit(
        build_review_sheet(
            args.out,
            labels=args.labels,
            row_specs=args.row,
            images=args.images,
            regions=args.regions,
            from_feedback=args.from_feedback,
            pad_px=args.pad_px,
            max_side=args.max_side,
            blind=args.blind,
            seed=args.seed,
            key_out=args.key_out,
            diff_strip=args.diff_strip,
            view_code=args.view_code,
        ),
        gate=False,
    )


_LEDGER_ACTIONS: dict[str, Action] = {
    "init": Action(
        "Start a ledger from the brief",
        'review-ledger init findings.json --brief "Show why the invoice is blocked"',
        {
            "--brief": {
                "required": True,
                "help": "The request: its text, or a file that holds it. The acceptance packet quotes it, "
                "so leave out notes to reviewers.",
            },
            "--constraint": {
                "action": "append",
                "default": [],
                "dest": "constraints",
                "help": "A requirement the user stated (repeatable).",
            },
            "--stage": {"choices": ("study", "formal"), "default": "study", "help": "Current stage (default: study)."},
            "--max-refinement-attempts": {
                "type": int,
                "default": 1,
                "help": "How often one refinement may be tried on its own (default: 1).",
            },
            "--no-structural-redesign": {
                "action": "store_true",
                "help": "Do not ask for a structural redesign. For a small change to a design that is already chosen.",
            },
        },
    ),
    "add": Action(
        "Record a finding",
        'review-ledger add findings.json --observation "The total is below the fold at 390px" '
        '--criterion "The total is visible at 390px without scrolling" --region total --bbox 0.1,0.1,0.8,0.2',
        {
            "--observation": {"required": True, "help": "What can be seen now."},
            "--criterion": {"required": True, "help": "What must be true to close it."},
            "--impact": {
                "choices": ("required", "refinement"),
                "default": "required",
                "help": "required blocks acceptance; refinement is capped (default: required).",
            },
            "--id": {"dest": "finding_id", "help": "Finding ID (default: the next of F01, F02, ...)."},
            "--region": {"default": "whole", "help": "Name of the region (default: whole)."},
            "--bbox": {"help": "The region as x,y,w,h, each from 0 to 1."},
            "--source-image": {"help": "Image that shows the finding."},
        },
    ),
    "revise": Action(
        "Record a change that answers findings",
        'review-ledger revise findings.json --summary "Total moved above the line items" --fixes F01 --author maker '
        '--structural-redesign --axis hierarchy --before-structure "Line items lead and the total ends the page" '
        '--after-structure "The total leads and line items follow" --from-image a.png --to-image b.png',
        {
            "--summary": {"required": True, "help": "What changed."},
            "--fixes": {"help": "Comma-separated finding IDs that this change answers."},
            "--author": {"help": "Who made the change."},
            "--from-image": {"help": "The image before the change."},
            "--to-image": {"help": "The image after the change."},
            "--structural-redesign": {
                "action": "store_true",
                "help": "This change redesigns the structure. Needs the next three options.",
            },
            "--axis": {"help": f"What changed in the structure: {', '.join(STRUCTURAL_AXES)}."},
            "--before-structure": {"help": "The whole-image structure before."},
            "--after-structure": {"help": "The whole-image structure after."},
        },
    ),
    "verify": Action(
        "Close or reopen a finding after looking at the image",
        "review-ledger verify findings.json --id F01 --verdict verified_closed "
        '--evidence "The total now sits 24px above the fold" --reviewer checker',
        {
            "--id": {"required": True, "dest": "finding_id", "help": "Finding ID."},
            "--verdict": {
                "required": True,
                "choices": ("verified_closed", "still_open", "regressed", "withdrawn"),
                "help": "The result of the check.",
            },
            "--evidence": {"required": True, "help": "What you saw in the image."},
            "--reviewer": {"help": "Who checked. Use a different name from --author."},
            "--image": {"help": "The image you checked."},
        },
    ),
    "status": Action("Show what still blocks acceptance", "review-ledger status findings.json", {}),
    "accept-pack": Action(
        "Build the packet for a reviewer who has not seen the work",
        "review-ledger accept-pack findings.json --image b.png --baseline-image a.png --out-dir acceptance",
        {
            "--image": {
                "required": True,
                "nargs": "+",
                "help": "The finished work. Add pictures of its other sizes and states, such as a phone or an error.",
            },
            "--out-dir": {"required": True, "help": "Folder for the packet."},
            "--baseline-image": {
                "help": "The image before the work. Default: the one recorded with the structural redesign."
            },
            "--seed": {"type": int, "help": SEED_HELP},
            "--allow-carried": {"action": "store_true", "help": "Build it even with open required findings."},
            "--no-structural-redesign": {
                "action": "store_true",
                "help": "Waive the structural redesign gate and record that in the ledger.",
            },
        },
    ),
}


def _add_review_ledger(sub: Any) -> None:
    p = sub.add_parser(
        "review-ledger",
        help="Track each finding until it is fixed and checked",
    )
    add_actions(p, "ledger", "Path to the findings ledger JSON.", _LEDGER_ACTIONS)


def _run_review_ledger(args: argparse.Namespace) -> int | None:
    act = args.action
    if act == "init":
        result = ledger_init(
            args.ledger,
            brief=text_or_file(args.brief),
            stage=args.stage,
            constraints=args.constraints,
            max_refinement_attempts=args.max_refinement_attempts,
            require_structural_redesign=not args.no_structural_redesign,
        )
        return emit_action(args, result)
    if act == "add":
        bbox = None
        if args.bbox:
            parts = [float(p.strip()) for p in args.bbox.split(",")]
            if len(parts) != 4:
                raise ValueError("--bbox expects 4 comma-separated floats x,y,w,h")
            bbox = (parts[0], parts[1], parts[2], parts[3])
        result = ledger_add_finding(
            args.ledger,
            finding_id=args.finding_id,
            impact=args.impact,
            observation=args.observation,
            criterion=args.criterion,
            region=args.region,
            bbox=bbox,
            source_image=args.source_image,
        )
        return emit_action(args, result)
    if act == "revise":
        result = ledger_record_revision(
            args.ledger,
            summary=args.summary,
            fixes=_parse_csv_list(args.fixes) if args.fixes else [],
            from_image=args.from_image,
            to_image=args.to_image,
            structural_redesign=args.structural_redesign,
            structural_axis=args.axis,
            before_structure=args.before_structure,
            after_structure=args.after_structure,
            author=args.author,
        )
        return emit_action(args, result, gate=True)
    if act == "verify":
        result = ledger_verify_finding(
            args.ledger,
            finding_id=args.finding_id,
            verdict=args.verdict,
            evidence=args.evidence,
            image=args.image,
            reviewer=args.reviewer,
        )
        return emit_action(args, result)
    if act == "status":
        return emit_action(args, ledger_status(args.ledger), gate=True)
    result = ledger_build_acceptance_pack(
        args.ledger,
        selected_image=args.image[0],
        more_images=args.image[1:],
        out_dir=args.out_dir,
        baseline_image=args.baseline_image,
        seed=args.seed,
        allow_carried=args.allow_carried,
        waive_redesign=args.no_structural_redesign,
    )
    return emit_action(args, result, gate=True)


COMMANDS: tuple[Command, ...] = (
    Command(
        ("drafts",),
        _add_drafts,
        _run_drafts,
        'drafts make drafts --medium page --brief "A page for a lighthouse that takes two guests for one night"',
    ),
    Command(("loop",), _add_loop, _run_loop, "loop start piece.json --medium page"),
    Command(
        ("ways",),
        _add_ways,
        _run_ways,
        'ways suggest taste.jsonl --does one-left --medium chart --brief "Only one store lost money"',
    ),
    Command(
        ("comp-sheet",),
        _add_comp_sheet,
        _run_comp_sheet,
        'comp-sheet a.png b.png --titles "Ledger,Triage" --out compare.html',
    ),
    Command(("blind-pack",), _add_blind_pack, _run_blind_pack, "blind-pack a.png b.png blind"),
    Command(
        ("grade-ab",),
        _add_grade_ab,
        _run_grade_ab,
        "grade-ab --verdict examples/verdict.json --key examples/answer_key.json",
    ),
    Command(
        ("lint-critique",),
        _add_lint_critique,
        _run_lint_critique,
        'lint-critique --unslop --text "At 390px the total sits 40px below the fold."',
    ),
    Command(("diversity-check",), _add_diversity_check, _run_diversity_check, "diversity-check a.png b.png c.png"),
    Command(
        ("script-rehearse",),
        _add_script_rehearse,
        _run_script_rehearse,
        "script-rehearse script.srt --out rehearse.html",
    ),
    Command(
        ("motion-pair",),
        _add_motion_pair,
        _run_motion_pair,
        "motion-pair take-1.mp4 take-2.mp4 --out pair.html",
        ("ffmpeg",),
    ),
    Command(
        ("listen-room",),
        _add_listen_room,
        _run_listen_room,
        "listen-room mix-a.wav mix-b.wav --out listen.html",
        ("ffmpeg",),
    ),
    Command(
        ("edit-study",), _add_edit_study, _run_edit_study, "edit-study --seed pacing-and-story --out playbook.json"
    ),
    Command(
        ("review-sheet",),
        _add_review_sheet,
        _run_review_sheet,
        "review-sheet --images a.png b.png --region headline:0.1,0.08,0.5,0.1 --out crops.png",
    ),
    Command(
        ("review-ledger",),
        _add_review_ledger,
        _run_review_ledger,
        'review-ledger init findings.json --brief "Show why the invoice is blocked"',
    ),
)
