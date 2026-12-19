"""Stage: Gemini Omni 1.2 Flash video, offline Three.js 0.187.0 bundler, PortalGL, and playable 3D cinema stages."""

from __future__ import annotations

import argparse
import re
from typing import Any

import dstack_bundle
import dstack_cinema

from ..audio_flex import bake_audio_flex, parse_band_specs
from ..common import _load_json_file, _parse_csv_list, emit
from ._registry import Command


def _add_omni(sub: Any) -> None:
    p = sub.add_parser(
        "omni",
        help="Generate, seamlessly loop (--first-frame == --last-frame), R2V-guide, extend, or turn-by-turn edit video with Gemini Omni 1.2 Flash.",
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
        help="Bundle a local ES module scene OR a Three.js 0.187.0 add-on kit (SVGLoader, Line2, RectAreaLight, Reflector, Water2, LUTPass, Post) offline with zero CDNs.",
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
        help="Build materials, domes, Omni video shots/loops, and Lyria sound. Local mode works offline; --backend gemini calls live models.",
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
    parser = sub.add_parser("portal-bundle", help="Bundle an HTML article and its scroll-aligned Three.js figures.")
    parser.add_argument("project_dir", help="Directory with index.html and figures.js.")
    parser.add_argument("--out", required=True, help="Separate HTML output file.")


def _run_portal_bundle(args: argparse.Namespace) -> int | None:
    from dstack_portal import portal_bundle

    return emit(portal_bundle(args.project_dir, args.out))


def _add_cinema_scaffold(sub: Any) -> None:
    p_cs = sub.add_parser(
        "cinema-scaffold",
        help="Create an editable Three.js project with a shared model and three shots of Newton's cradle.",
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
        help="Bundle cached Three.js + cinema_foley.js + cinema_engine.js + scenes/*.js into one zero-CDN self-contained HTML.",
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
        help="Capture every (scene, beat) and +32/+16 deg orbit WebGL frame and verify the Studio Bus clock.",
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
        help="Bake causal band-limited Parseval envelopes and damped spring curves into 400Hz JSON for renderAt(t) and Three.js.",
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


COMMANDS: tuple[Command, ...] = (
    Command(("omni",), _add_omni, _run_omni),
    Command(("bundle",), _add_bundle, _run_bundle),
    Command(("world-media",), _add_world_media, _run_world_media),
    Command(("portal-bundle",), _add_portal_bundle, _run_portal_bundle),
    Command(("cinema-scaffold",), _add_cinema_scaffold, _run_cinema_scaffold),
    Command(("cinema-bundle",), _add_cinema_bundle, _run_cinema_bundle),
    Command(("cinema-qa",), _add_cinema_qa, _run_cinema_qa),
    Command(("audio-flex",), _add_audio_flex, _run_audio_flex),
)
