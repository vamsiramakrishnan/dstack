"""The ``stage`` commands."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

import dstack_bundle
import dstack_cinema

from ..audio_flex import bake_audio_flex, parse_band_specs
from ..common import _load_json_file, _parse_csv_list, emit
from ..dag import export_dag_bundle, run_dag, validate_project
from ..spatial import run_solve
from ..workbench import (
    create_workbench_server,
    workbench_add_note,
    workbench_export,
    workbench_export_html,
    workbench_feedback,
    workbench_handled,
    workbench_init,
    workbench_inspect,
    workbench_patch,
    workbench_render,
)
from ._registry import Command
from .review import Action, add_actions, emit_action, unused_options

SUMMARY = "Build motion, 3D and multi-step artwork"


def _add_omni(sub: Any) -> None:
    p = sub.add_parser(
        "omni",
        help="Generate, loop, extend or edit a video clip",
    )
    p.add_argument("prompt", help="Motion, camera, lighting, and sound direction prompt.")
    p.add_argument(
        "--out",
        required=True,
        help="Output video path (.mp4 keeps native audio by default; .webm for Three.js VideoTexture).",
    )
    p.add_argument(
        "--resolution",
        choices=["360p", "720p", "1080p", "4k"],
        default="720p",
        help="Output resolution (default: 720p).",
    )
    p.add_argument("--aspect-ratio", choices=["16:9", "9:16"], default="16:9", help="Aspect ratio (default: 16:9).")
    p.add_argument(
        "--duration",
        type=int,
        default=6,
        help="Clip length in seconds: 3..15 (3..10 for first+last frame or extend; default: 6).",
    )
    p.add_argument("--first-frame", default=None, help="Starting keyframe image path or Gemini File URI.")
    p.add_argument(
        "--last-frame",
        default=None,
        help="Ending keyframe image path or File URI (pass same image as --first-frame for a true zero-ghosting loop).",
    )
    p.add_argument(
        "--seamless-loop",
        action="store_true",
        help="Shorthand that locks --last-frame to --first-frame for a native seamless loop.",
    )
    p.add_argument(
        "--image",
        action="append",
        default=[],
        dest="ref_images",
        help="Reference image path or File URI (R2V/edit/extend, up to 6; repeatable).",
    )
    p.add_argument(
        "--video-reference",
        action="append",
        default=[],
        dest="ref_videos",
        help="Reference video path or File URI for motion/camera style (new gen only, up to 3; repeatable).",
    )
    p.add_argument("--video", default=None, dest="video_path", help="Source video path or File URI for video editing.")
    p.add_argument(
        "--extend",
        default=None,
        dest="extend_video",
        help="Source video path or File URI to extend (3..10s per turn, up to 30s total).",
    )
    p.add_argument(
        "--previous-interaction-id",
        default=None,
        help="Prior Omni interaction_id for turn-by-turn editing or extension.",
    )
    p.add_argument(
        "--task",
        choices=["text_to_video", "image_to_video", "reference_to_video", "edit", "extend"],
        default=None,
        help="Optional fallback task mode (normally leave unset).",
    )
    p.add_argument(
        "--strip-audio",
        action="store_true",
        help="Strip audio from uploaded input video before editing so Omni regenerates audio from scratch.",
    )
    p.add_argument(
        "--no-audio", action="store_true", help="Mute the output clip (useful for silent Three.js VideoTexture loops)."
    )
    p.add_argument("--also-webm", default=None, help="Optional companion .webm transcode path alongside .mp4.")
    p.add_argument(
        "--width",
        type=int,
        default=None,
        help="Optional scale width when encoding .webm (default: native Omni resolution).",
    )
    p.add_argument(
        "--backend",
        choices=["local", "gemini"],
        default="local",
        help="Generation backend: local (offline preview) or gemini (live Omni 1.2 Flash).",
    )
    p.add_argument(
        "--model", default="gemini-omni-1.2-flash", help="Gemini Omni model ID (default: gemini-omni-1.2-flash)."
    )
    p.add_argument("--timeout", type=int, default=600, help="HTTP timeout in seconds (default: 600; use 900+ for 4k).")


def _run_omni(args: argparse.Namespace) -> int | None:
    import dstack_media

    last_frame = args.last_frame
    if args.seamless_loop:
        if not args.first_frame:
            raise ValueError("--seamless-loop requires --first-frame.")
        last_frame = args.first_frame

    result = dstack_media.generate_omni_video(
        args.prompt,
        args.out,
        duration_sec=args.duration,
        resolution=args.resolution,
        aspect_ratio=args.aspect_ratio,
        first_frame=args.first_frame,
        last_frame=last_frame,
        ref_images=args.ref_images or None,
        ref_videos=args.ref_videos or None,
        video_path=args.video_path,
        extend_video=args.extend_video,
        previous_interaction_id=args.previous_interaction_id,
        task=args.task,
        strip_audio=args.strip_audio,
        keep_audio=not args.no_audio,
        width=args.width,
        also_webm=args.also_webm,
        backend=args.backend,
        model=args.model,
        timeout_sec=args.timeout,
    )
    return emit(result)


def _add_bundle(sub: Any) -> None:
    p = sub.add_parser(
        "bundle",
        help="Bundle a script, or a Three.js kit, into one offline file",
    )
    p.add_argument(
        "entry",
        nargs="?",
        default=None,
        help="Optional ES module .js entry file to bundle against locked Three.js/portalgl.",
    )
    p.add_argument(
        "--addons",
        default=None,
        help="Comma-separated Three.js 0.187.0 add-on groups to expose on window.<global>: svg,lines,rect-light,controls,env,reflector,water,post,lut,geometries,all.",
    )
    p.add_argument(
        "--global-name",
        default="DSTACK_THREE",
        help="Window global name for --addons IIFE bundle (default: DSTACK_THREE).",
    )
    p.add_argument("--format", choices=["iife", "esm"], default="iife", help="Bundle format (default: iife).")
    p.add_argument("--out", required=True, help="Output offline bundled .js path.")


def _run_bundle(args: argparse.Namespace) -> int | None:
    if bool(args.entry) == bool(args.addons):
        raise ValueError("Provide either <entry.js> OR --addons <groups>, not both.")
    if args.entry:
        result = dstack_bundle.bundle_entry(args.entry, args.out, format=args.format)
    else:
        groups = _parse_csv_list(args.addons)
        result = dstack_bundle.bundle_three_kit(groups, args.out, global_name=args.global_name, format=args.format)
    return emit(result, gate=False)


def _add_world_media(sub: Any) -> None:
    p_wm = sub.add_parser(
        "world-media",
        help="Make the textures, backdrops, video and sound of a 3D world",
    )
    p_wm.add_argument("project_dir", help="Target 3D world project directory.")
    p_wm.add_argument(
        "--spec", required=True, help="JSON spec file listing swatches, domes, videos, and audio prompts."
    )
    p_wm.add_argument(
        "--backend",
        choices=("local", "gemini"),
        default="local",
        help="Media synthesis backend: 'local' (offline default) or 'gemini' (explicit 1P Developer API).",
    )
    p_wm.add_argument("--force", action="store_true", help="Regenerate assets instead of reusing cached receipts.")


def _run_world_media(args: argparse.Namespace) -> int | None:
    import dstack_media

    spec_data = _load_json_file(args.spec)
    result = dstack_media.build_world_media_kit(
        args.project_dir,
        spec_data,
        backend=args.backend,
        force=args.force,
    )
    return emit(result)


def _add_portal_bundle(sub: Any) -> None:
    parser = sub.add_parser("portal-bundle", help="Bundle an article and its scrolling 3D figures into one page")
    parser.add_argument("project_dir", help="Directory with index.html and figures.js.")
    parser.add_argument("--out", required=True, help="Separate HTML output file.")


def _run_portal_bundle(args: argparse.Namespace) -> int | None:
    from dstack_portal import portal_bundle

    return emit(portal_bundle(args.project_dir, args.out))


def _add_cinema_scaffold(sub: Any) -> None:
    p_cs = sub.add_parser(
        "cinema-scaffold",
        help="Start an editable 3D presentation with three working shots",
    )
    p_cs.add_argument("out_dir", help="Target directory for the modular 3D cinema project.")
    p_cs.add_argument("--title", default="Untitled 3D Cinema Keynote", help="Presentation title.")
    p_cs.add_argument("--scenes-json", default=None, help="Optional JSON file listing [{id, title, enterWith}] scenes.")


def _run_cinema_scaffold(args: argparse.Namespace) -> int | None:
    scenes_spec = _load_json_file(args.scenes_json) if args.scenes_json else None
    result = dstack_cinema.cinema_scaffold(
        args.out_dir,
        title=args.title,
        scenes=scenes_spec,
    )
    return emit(result)


def _add_cinema_bundle(sub: Any) -> None:
    p_cbun = sub.add_parser(
        "cinema-bundle",
        help="Bundle a 3D presentation into one offline page",
    )
    p_cbun.add_argument("project_dir", help="Path to modular 3D cinema project containing scenes/*.js.")
    p_cbun.add_argument("--out", required=True, help="Output path for the single-file offline HTML presentation.")
    p_cbun.add_argument("--title", default=None, help="Optional HTML title override.")


def _run_cinema_bundle(args: argparse.Namespace) -> int | None:
    result = dstack_cinema.cinema_bundle(
        args.project_dir,
        args.out,
        title=args.title,
    )
    return emit(result)


def _add_cinema_qa(sub: Any) -> None:
    p_cqa = sub.add_parser(
        "cinema-qa",
        help="Capture every beat of a 3D presentation and check it",
    )
    p_cqa.add_argument("html", help="Path to bundled 3D cinema HTML presentation.")
    p_cqa.add_argument("--out-dir", required=True, help="Output directory for per-beat PNGs and cinema_qa_sheet.jpg.")
    p_cqa.add_argument("--viewport", default="1280x720", help="Viewport WxH (default: 1280x720).")
    p_cqa.add_argument("--no-transitions", action="store_true", help="Skip mid-transition FBO shader captures.")
    p_cqa.add_argument("--no-strict-taste", action="store_true", help="Report taste scores without failing exit code.")
    p_cqa.add_argument("--manifold", default=None, help="Optional custom Taste Manifold JSON.")


def _run_cinema_qa(args: argparse.Namespace) -> int | None:
    m = re.match(r"^\s*(\d+)\s*[xX]\s*(\d+)\s*$", args.viewport)
    if not m:
        raise ValueError(f"Invalid viewport '{args.viewport}'; expected WxH like 1280x720.")
    vw, vh = int(m.group(1)), int(m.group(2))
    result = dstack_cinema.cinema_qa(
        args.html,
        args.out_dir,
        viewport=(vw, vh),
        capture_transitions=not args.no_transitions,
        strict_taste=not args.no_strict_taste,
        manifold_path=args.manifold,
    )
    return emit(result)


def _add_audio_flex(sub: Any) -> None:
    p = sub.add_parser(
        "audio-flex",
        help="Turn a soundtrack into curves that drive motion",
    )
    p.add_argument("media", help="Path to WAV, MP3, or MP4 file with an audio stream.")
    p.add_argument("--out", required=True, help="Output JSON curve path (dstack.audio-flex/v1).")
    p.add_argument(
        "--band",
        action="append",
        default=[],
        dest="bands",
        help="Custom band spec name:low-high in Hz (repeatable; default: sub, low, voice, perc, air).",
    )
    p.add_argument("--control-hz", type=float, default=400.0, help="Envelope/spring control rate in Hz (default: 400).")
    p.add_argument("--window-ms", type=float, default=30.0, help="Causal FFT Hann window in ms (default: 30).")
    p.add_argument("--attack-ms", type=float, default=4.0, help="Envelope attack time in ms (default: 4).")
    p.add_argument("--release-ms", type=float, default=55.0, help="Envelope release time in ms (default: 55).")
    p.add_argument("--spring-hz", type=float, default=14.0, help="Damped spring natural frequency in Hz (default: 14).")
    p.add_argument("--damping", type=float, default=0.36, help="Spring damping ratio zeta (default: 0.36).")
    p.add_argument("--floor-db", type=float, default=-50.0, help="Noise floor in dB (default: -50).")
    p.add_argument("--top-db", type=float, default=-16.0, help="Full-scale saturation ceiling in dB (default: -16).")


def _run_audio_flex(args: argparse.Namespace) -> int | None:
    bands = parse_band_specs(args.bands) if args.bands else None
    result = bake_audio_flex(
        args.media,
        args.out,
        bands=bands,
        control_hz=args.control_hz,
        window_ms=args.window_ms,
        attack_ms=args.attack_ms,
        release_ms=args.release_ms,
        floor_db=args.floor_db,
        top_db=args.top_db,
        spring_hz=args.spring_hz,
        damping=args.damping,
    )
    return emit(result, gate=False)


def _add_solve(sub: Any) -> None:
    p = sub.add_parser(
        "solve",
        help="Work out poses, clearances, balance and light guides for a scene",
    )
    p.add_argument(
        "spec",
        help=(
            "JSON file; its fields choose the mode. scene: objects, light, canvas (see the example). "
            "ik: root, target, pole, lengths. fabrik: the same with more than two lengths. "
            "box: center, size, obstacles. clearances: boxes. stability: masses, support_points or support_boxes."
        ),
    )
    p.add_argument(
        "--mode",
        choices=("auto", "ik", "fabrik", "box", "clearances", "stability", "scene", "bundle"),
        default="auto",
        help="Solver mode (default: auto-detected from JSON keys).",
    )
    p.add_argument(
        "--out-dir",
        default=None,
        help="Output directory for viewpoints_sheet.png and 2D light/shadow/depth/normal/SVG guides.",
    )
    p.add_argument(
        "--camera", default=None, help="Specific camera ID to emit full-resolution 2D guides for (default: top-ranked)."
    )


def _run_solve(args: argparse.Namespace) -> int | None:
    spec = _load_json_file(args.spec)
    result = run_solve(spec, mode=args.mode, out_dir=args.out_dir, camera=args.camera)
    if args.out_dir and "viewpoints" in result:
        out_json = Path(args.out_dir) / "solve.json"
        result["out_json"] = str(out_json)
        out_json.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        return emit(result, gate=False, saved=("viewpoints",))
    return emit(result, gate=args.mode in ("clearances", "stability"))


def _add_dag(sub: Any) -> None:
    p = sub.add_parser(
        "dag",
        help="Build artwork in cached steps and export a bundle that reruns",
    )
    p.add_argument(
        "action", choices=("validate", "run", "export"), help="DAG action: validate, run, or export portable bundle."
    )
    p.add_argument("root", help="Project directory containing project.json.")
    p.add_argument(
        "--export", dest="exports", action="append", default=None, help="Specific declared export target(s) to build."
    )
    p.add_argument("--to", default=None, help="Destination bundle directory for 'dag export'.")
    p.add_argument(
        "--cache-dir", default=None, help="Custom content-addressed cache directory (default: <root>/.dstack-cache)."
    )
    p.add_argument("--no-cache", action="store_true", help="Force clean execution ignoring cached artifacts.")
    p.add_argument(
        "--verify-determinism",
        action="store_true",
        help="Re-run cleanly during export and assert identical output SHA-256.",
    )
    p.add_argument("--timeout", type=float, default=60.0, help="Per-node execution timeout in seconds (default: 60).")


def _run_dag(args: argparse.Namespace) -> int | None:
    if args.action == "validate":
        return emit(validate_project(args.root, exports=args.exports))
    if args.action == "run":
        return emit(
            run_dag(
                args.root,
                exports=args.exports,
                cache_dir=args.cache_dir,
                no_cache=args.no_cache,
                timeout_sec=args.timeout,
            ),
            gate=False,
        )
    if args.action == "export":
        if not args.to:
            raise ValueError("'dag export' requires --to <bundle_dir>")
        return emit(
            export_dag_bundle(
                args.root,
                args.to,
                exports=args.exports,
                cache_dir=args.cache_dir,
                verify_determinism=args.verify_determinism,
            )
        )
    return None


_WORKBENCH_ACTIONS: dict[str, Action] = {
    "init": Action(
        "Open a workbench on a finished piece (give --image, --html or --dag-export)",
        "workbench init piece --image poster.png",
        {
            "--image": {"help": "The finished image. It is copied into the workbench folder."},
            "--html": {"help": "A page inside the workbench folder."},
            "--dag-export": {"help": "An export name declared in project.json."},
            "--title": {"help": "Display title."},
            "--params": {"help": "A JSON file of adjustable values. It is copied in."},
            "--layer": {
                "action": "append",
                "default": [],
                "dest": "layers",
                "help": "A movable image layer, written ID:path (repeatable). It is copied in.",
            },
        },
    ),
    "inspect": Action("Print the whole state", "workbench inspect piece", {}),
    "render": Action("Publish a new version from the current settings", "workbench render piece", {}),
    "patch": Action(
        "Change values or layers, then publish a new version",
        "workbench patch piece --file patch.json",
        {"--file": {"required": True, "help": "JSON with expectedRevision, and params or edits."}},
    ),
    "note": Action(
        "Pin a note to a point or a rectangle",
        'workbench note piece --x 0.4 --y 0.2 --text "Title is tight against the top edge"',
        {
            "--x": {"required": True, "type": float, "help": "Left, from 0 to 1."},
            "--y": {"required": True, "type": float, "help": "Top, from 0 to 1."},
            "--text": {"required": True, "help": "The note."},
            "--kind": {"choices": ("point", "rect"), "default": "point", "help": "Default: point."},
            "--w": {"type": float, "help": "Width from 0 to 1, for --kind rect."},
            "--h": {"type": float, "help": "Height from 0 to 1, for --kind rect."},
            "--version": {"help": "Version the note is about (default: the latest)."},
            "--viewport": {"help": "Viewport such as 390x844."},
            "--t-sec": {"type": float, "help": "Time in an animation, in seconds."},
        },
    ),
    "feedback": Action(
        "List the notes",
        "workbench feedback piece --pending",
        {"--pending": {"action": "store_true", "help": "Only notes not yet handled."}},
    ),
    "handled": Action(
        "Mark notes as handled by a version",
        "workbench handled piece --ids N01 --version v002",
        {
            "--ids": {"required": True, "help": "Comma-separated note IDs."},
            "--version": {"required": True, "help": "The version that handles them, such as v002."},
        },
    ),
    "serve": Action(
        "Serve the workbench on this computer until you stop it",
        "workbench serve piece",
        {"--port": {"type": int, "default": 0, "help": "Port (default: any free port)."}},
    ),
    "export-html": Action(
        "Write a single page that works without a server",
        "workbench export-html piece --to studio.html",
        {"--to": {"required": True, "help": "Output .html path."}},
    ),
    "export": Action(
        "Copy one version out, as an image or as sources",
        "workbench export piece --version v002 --to final.png",
        {
            "--version": {"required": True, "help": "Version such as v002."},
            "--to": {"required": True, "help": "Output file for png, output folder for source."},
            "--format": {
                "dest": "export_format",
                "choices": ("png", "source"),
                "default": "png",
                "help": "Default: png.",
            },
        },
    ),
}


def _add_workbench(sub: Any) -> None:
    p = sub.add_parser(
        "workbench",
        help="Tune a finished piece by hand, pin notes and keep versions",
    )
    add_actions(p, "root", "The workbench folder.", _WORKBENCH_ACTIONS)


def _run_workbench(args: argparse.Namespace) -> int | None:
    act = args.action
    if act == "serve":
        server, url, _tok = create_workbench_server(args.root, port=args.port)
        started = {"ok": True, "url": url, "port": server.server_address[1]}
        if unused := unused_options(args):
            started["unused"] = unused
        emit(started)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
        return 0
    if act == "init":
        if args.dag_export is not None and (args.image is not None or args.html is not None):
            raise ValueError("--dag-export builds its own image. Remove --image and --html, or remove --dag-export.")
        result = workbench_init(
            args.root,
            image=args.image,
            html=args.html,
            dag_export=args.dag_export,
            title=args.title,
            params_file=args.params,
            layers=args.layers,
        )
    elif act == "inspect":
        result = workbench_inspect(args.root)
    elif act == "render":
        result = workbench_render(args.root)
    elif act == "patch":
        result = workbench_patch(args.root, _load_json_file(args.file))
    elif act == "note":
        result = workbench_add_note(
            args.root,
            kind=args.kind,
            x=args.x,
            y=args.y,
            w=args.w,
            h=args.h,
            note=args.text,
            version=args.version,
            viewport=args.viewport,
            t_sec=args.t_sec,
        )
        if args.kind == "point" and (args.w is not None or args.h is not None):
            result["unused"] = ["--w and --h were not used: a point has no size. Add --kind rect."]
    elif act == "feedback":
        result = workbench_feedback(args.root, pending_only=args.pending)
    elif act == "handled":
        result = workbench_handled(args.root, ids=_parse_csv_list(args.ids), version=args.version)
    elif act == "export-html":
        result = workbench_export_html(args.root, args.to)
    else:
        result = workbench_export(args.root, version=args.version, fmt=args.export_format, to_path=args.to)
    return emit_action(args, result)


COMMANDS: tuple[Command, ...] = (
    Command(
        ("omni",),
        _add_omni,
        _run_omni,
        'omni "Slow push in on the camera" --duration 4 --out push.mp4',
        ("ffmpeg",),
        stand_in=True,
    ),
    Command(("bundle",), _add_bundle, _run_bundle, "bundle --addons svg,lines,env --out three-kit.js", ("runtime",)),
    Command(
        ("world-media",),
        _add_world_media,
        _run_world_media,
        "world-media world --spec examples/world.json",
        stand_in=True,
    ),
    Command(
        ("portal-bundle",),
        _add_portal_bundle,
        _run_portal_bundle,
        "portal-bundle examples/gears --out working-parts.html",
        ("runtime",),
    ),
    Command(
        ("cinema-scaffold",),
        _add_cinema_scaffold,
        _run_cinema_scaffold,
        'cinema-scaffold cradle --title "Newton\'s cradle"',
    ),
    Command(
        ("cinema-bundle",),
        _add_cinema_bundle,
        _run_cinema_bundle,
        "cinema-bundle cradle --out cradle.html",
        ("runtime",),
    ),
    Command(("cinema-qa",), _add_cinema_qa, _run_cinema_qa, "cinema-qa cradle.html --out-dir frames", ("browser",)),
    Command(("audio-flex",), _add_audio_flex, _run_audio_flex, "audio-flex mix.wav --out curves.json", ("ffmpeg",)),
    Command(("solve",), _add_solve, _run_solve, "solve examples/figure.json --out-dir guides"),
    Command(("dag",), _add_dag, _run_dag, "dag run examples/poster-dag"),
    Command(("workbench",), _add_workbench, _run_workbench, "workbench init piece --image poster.png"),
)
