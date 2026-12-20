"""Review: minimal blind comparison and measurement utilities for harness-native subagent judging."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from ..blind import blind_pack, grade_ab
from ..common import _load_json_file, _parse_csv_list, emit
from ..comp_sheet import comp_sheet
from ..compare import diversity_check
from ..critique import lint_critique
from ..edit_study import BUILT_IN_SEEDS, DEFAULT_GEMINI_MODEL, run_edit_study
from ..rooms import listen_room, motion_pair, script_rehearse
from ._registry import Command, add_backend


def _add_comp_sheet(sub: Any) -> None:
    p_comp = sub.add_parser(
        "comp-sheet",
        help="Generate a self-contained, zero-CDN <agent-embed> interactive Comp-Sheet Arena HTML.",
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
        help="Seal into deterministic CANDIDATE X..U with all titles/notes/filenames stripped.",
    )
    p_comp.add_argument("--seed", type=int, default=42, help="Deterministic seed for --blind mode.")
    p_comp.add_argument("--key-out", help="Path to write answer_key.json in --blind mode.")
    p_comp.add_argument("--title", default="Comp-Sheet Arena", help='Arena header title (default: "Comp-Sheet Arena").')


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
    p_pack.add_argument("--labels", help="Comma-separated hidden labels matching image count for 2-6 candidates.")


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
        result = blind_pack(images=img_args, out_dir=out_dir, seed=args.seed, labels=parsed_labels)
    return emit(result, gate=False)


def _add_grade_ab(sub: Any) -> None:
    p_grade = sub.add_parser(
        "grade-ab",
        help="Unseal blind verdicts against answer_key.json and emit KEEP/REVERT/TUNE.",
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
        help="Generate a zero-CDN offline words-only rehearsal room from an .srt or edit.json plan before rendering.",
    )
    p.add_argument("plan", help="Path to .srt subtitle file or edit.json beat map.")
    p.add_argument("--out", required=True, help="Output HTML file path.")
    p.add_argument("--audio", default=None, help="Optional soundtrack or narration audio path.")
    p.add_argument("--fps", type=float, default=60.0, help="Timeline frame rate for frame-indexed plans (default: 60).")
    p.add_argument("--title", default=None, help="Optional HTML title override.")
    p.add_argument("--no-embed", action="store_true", help="Reference audio via relative path instead of data URI.")


def _run_script_rehearse(args: argparse.Namespace) -> int | None:
    result = script_rehearse(
        args.plan,
        args.out,
        audio_path=args.audio,
        fps=args.fps,
        title=args.title,
        embed_media=not args.no_embed,
    )
    return emit(result, gate=False)


def _add_motion_pair(sub: Any) -> None:
    p = sub.add_parser(
        "motion-pair",
        help="Generate a zero-CDN frame-aligned side-by-side motion comparator with ROI diff and optional blind sealing.",
    )
    p.add_argument("clip_a", help="Path to first video clip (MP4/WebM).")
    p.add_argument("clip_b", help="Path to second video clip (MP4/WebM).")
    p.add_argument("--out", required=True, help="Output HTML file path.")
    p.add_argument("--frame-a", type=int, default=0, help="Aligned event frame index in clip A (default: 0).")
    p.add_argument("--frame-b", type=int, default=0, help="Aligned event frame index in clip B (default: 0).")
    p.add_argument("--label-a", default=None, help="Optional label for clip A.")
    p.add_argument("--label-b", default=None, help="Optional label for clip B.")
    p.add_argument("--blind", action="store_true", help="Seal into CANDIDATE X/Y and write answer_key.json.")
    p.add_argument("--seed", type=int, default=42, help="Deterministic shuffle seed for --blind mode.")
    p.add_argument("--key-out", default=None, help="Optional path for answer_key.json in --blind mode.")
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
        help="Generate a zero-CDN LUFS-matched blind A/B audio room with small-speaker mono sim and isolated SFX solo.",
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
    p.add_argument("--fps", type=float, default=60.0, help="Frame rate for frame-indexed cues (default: 60).")
    p.add_argument("--blind", action="store_true", help="Seal into TRACK X..U and write answer_key.json.")
    p.add_argument("--seed", type=int, default=42, help="Deterministic shuffle seed for --blind mode.")
    p.add_argument("--key-out", default=None, help="Optional path for answer_key.json in --blind mode.")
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
        fps=args.fps,
        blind=args.blind,
        seed=args.seed,
        key_out=args.key_out,
        title=args.title,
        embed_media=not args.no_embed,
    )
    return emit(result, gate=False)


def _add_edit_study(sub: Any) -> None:
    p = sub.add_parser(
        "edit-study",
        help="Study reference videos/links with sound on, flag broken links, compare cut seams, and compile a reusable editing skill.",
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
    p.add_argument("--fps", type=float, default=None, help="Optional static frame sampling rate in (0, 24] (forces sound-on static mode).")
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
    p.add_argument("--skill-name", default=None, help="Optional slug name for --emit-skill (defaults to directory basename).")
    p.add_argument(
        "--out-room",
        default=None,
        help="Optional output HTML path for a zero-CDN interactive Cut-Seam Study Room.",
    )
    p.add_argument("--workers", type=int, default=1, help="Parallel Gemini study workers in [1, 4] (default: 1).")
    p.add_argument("--timeout", type=int, default=240, help="HTTP timeout per live video study in seconds (default: 240).")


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
    return emit(result, gate=False)


COMMANDS: tuple[Command, ...] = (
    Command(("comp-sheet",), _add_comp_sheet, _run_comp_sheet),
    Command(("blind-pack",), _add_blind_pack, _run_blind_pack),
    Command(("grade-ab",), _add_grade_ab, _run_grade_ab),
    Command(("lint-critique",), _add_lint_critique, _run_lint_critique),
    Command(("diversity-check",), _add_diversity_check, _run_diversity_check),
    Command(("script-rehearse",), _add_script_rehearse, _run_script_rehearse),
    Command(("motion-pair",), _add_motion_pair, _run_motion_pair),
    Command(("listen-room",), _add_listen_room, _run_listen_room),
    Command(("edit-study",), _add_edit_study, _run_edit_study),
)
