"""Stage: Three.js scenes, decks and playable 3D presentations."""

from __future__ import annotations

import argparse
import re
from typing import Any

import dstack_bridges
import dstack_cinema

from ..common import _load_json_file, _parse_csv_list, emit
from ._registry import Command


def _add_three_stage(sub: Any) -> None:
    p_ts = sub.add_parser(
        "three-stage",
        help="Scaffold a self-contained offline Three.js 2.75D volumetric stage + L0 PMREM IBL + L3 GLSL refraction from decomposed NB3 layers.",
    )
    p_ts.add_argument("--manifest", default=None, help="Path to layers_manifest.json from `dstack decompose`.")
    p_ts.add_argument("--layers", default=None, help="Comma-separated ordered layer image paths (L0_bg,L1_fg,...).")
    p_ts.add_argument("--out", required=True, help="Output self-contained offline HTML artifact path.")
    p_ts.add_argument("--title", default="OPTICAL STAGE", help="Stage HUD title.")
    p_ts.add_argument("--subtitle", default="THREE.JS × NANO BANANA 3 · 2.75D BRIDGE", help="Stage HUD subtitle.")
    p_ts.add_argument(
        "--hero-mesh",
        choices=["prism", "sphere", "torus", "none"],
        default="prism",
        help="Live 3D hero mesh inserted between L0 and LN reflecting L0 PMREM IBL (default: prism).",
    )
    p_ts.add_argument(
        "--displacement", type=float, default=0.16, help="Relief depth displacement scale (default: 0.16)."
    )
    p_ts.add_argument(
        "--refract-scale", type=float, default=0.022, help="GLSL screen-space refraction strength (default: 0.022)."
    )
    p_ts.add_argument("--max-dim", type=int, default=768, help="Max embedded image dimension in px (default: 768).")
    p_ts.add_argument(
        "--relief-backend",
        choices=["local", "gemini"],
        default="local",
        help="Normal/depth map backend (default: local).",
    )


def _run_three_stage(args: argparse.Namespace) -> int | None:
    parsed_layers = _parse_csv_list(args.layers) if args.layers else None
    result = dstack_bridges.build_three_stage(
        args.out,
        manifest_path=args.manifest,
        layer_paths=parsed_layers,
        title=args.title,
        subtitle=args.subtitle,
        hero_mesh=args.hero_mesh,
        displacement=args.displacement,
        refract_scale=args.refract_scale,
        max_dim=args.max_dim,
        relief_backend=args.relief_backend,
    )
    return emit(result)


def _add_deck(sub: Any) -> None:
    p_dk = sub.add_parser(
        "deck",
        help="Compile a Markdown deck outline into a self-contained zero-CDN 16:9 Optical-Cinema Keynote HTML.",
    )
    p_dk.add_argument("markdown", help="Path to Markdown deck outline (## Slide Title sections).")
    p_dk.add_argument("--out", required=True, help="Output self-contained Keynote HTML path.")
    p_dk.add_argument("--genome", default=None, help="Optional Visual Genome JSON path.")
    p_dk.add_argument("--hero-plate", default=None, help="Optional RGBA foreground plate for hero-optical slides.")
    p_dk.add_argument("--hero-bg", default=None, help="Optional de-occluded background plate for hero-optical slides.")
    p_dk.add_argument(
        "--export-stills", default=None, help="Optional directory to render 16:9 Playwright PNG stills per slide."
    )


def _run_deck(args: argparse.Namespace) -> int | None:
    result = dstack_bridges.build_cinema_deck(
        args.markdown,
        args.out,
        genome_path=args.genome,
        hero_plate=args.hero_plate,
        hero_bg=args.hero_bg,
        export_stills_dir=args.export_stills,
    )
    return emit(result)


def _add_clay_bake(sub: Any) -> None:
    p_cb = sub.add_parser(
        "clay-bake",
        help="Bridge 3: Render Three.js Clay + Depth -> Materialize via NB3 (or local) -> Camera-Projected 3D UV Viewer.",
    )
    p_cb.add_argument(
        "--out-dir", required=True, help="Output directory for clay/depth/baked plates and projected viewer HTML."
    )
    p_cb.add_argument(
        "--geometry",
        choices=["prism", "vessel", "architecture", "chronometer", "torus"],
        default="prism",
        help="Built-in Three.js clay geometry preset (default: prism).",
    )
    p_cb.add_argument(
        "--style-prompt",
        default="Subject-derived physical material craft specified by the active concept brief.",
        help="Physical material craft prompt for NB3 materialization (derive from the subject, never default props).",
    )
    p_cb.add_argument("--style-bible", default=None, help="Optional style bible reference image path.")
    p_cb.add_argument(
        "--clay-image", default=None, help="Optional custom Three.js clay render image (skips headless capture)."
    )
    p_cb.add_argument("--angle-deg", type=float, default=18.0, help="Camera azimuth angle in degrees (default: 18.0).")
    p_cb.add_argument("--backend", choices=["auto", "local", "gemini"], default="auto", help="Materialization backend.")
    p_cb.add_argument(
        "--model", default="gemini-nano-banana-3", help="Gemini model ID (default: gemini-nano-banana-3)."
    )


def _run_clay_bake(args: argparse.Namespace) -> int | None:
    result = dstack_bridges.run_clay_bake(
        args.out_dir,
        geometry=args.geometry,
        style_prompt=args.style_prompt,
        style_bible=args.style_bible,
        clay_image=args.clay_image,
        angle_deg=args.angle_deg,
        backend=args.backend,
        model=args.model,
    )
    return emit(result)


def _add_world_media(sub: Any) -> None:
    p_wm = sub.add_parser(
        "world-media",
        help="Generate world media kit for playable 3D worlds (offline deterministic local default, or 1P Gemini Nano Banana 3 PBR/domes + Omni 1.2 Flash video loops + Lyria looping audio).",
    )
    p_wm.add_argument("project_dir", help="Target 3D world project directory.")
    p_wm.add_argument(
        "--spec", required=True, help="JSON spec file listing swatches, domes, videos, and audio prompts."
    )
    p_wm.add_argument(
        "--backend",
        choices=("local", "gemini"),
        default="local",
        help="Media synthesis backend: 'local' (offline deterministic default) or 'gemini' (explicit 1P Developer API).",
    )
    p_wm.add_argument(
        "--force", action="store_true", help="Regenerate assets instead of reusing cached backend receipts."
    )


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
        help="Scaffold a modular Zero-Chrome 3D Cinema presentation project (scenes/01_*.js .. NN_*.js) for parallel per-scene authoring.",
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
        help="Capture every (scene, beat) and mid-transition WebGL frame, verify Cross-Skill Studio Bus, and gate Taste ($T^+$/$T^-$).",
    )
    p_cqa.add_argument("html", help="Path to bundled 3D cinema HTML presentation.")
    p_cqa.add_argument("--out-dir", required=True, help="Output directory for per-beat PNGs and cinema_qa_sheet.jpg.")
    p_cqa.add_argument("--viewport", default="1280x720", help="Viewport WxH (default: 1280x720).")
    p_cqa.add_argument("--no-transitions", action="store_true", help="Skip mid-transition FBO shader captures.")
    p_cqa.add_argument(
        "--no-strict-taste",
        action="store_true",
        help="Report $T^+$/$T^-$ taste/kitsch scores without failing exit code.",
    )
    p_cqa.add_argument(
        "--manifold",
        default=None,
        help="Optional custom Taste Manifold JSON (defaults to data/default_taste_manifold.json).",
    )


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


COMMANDS: tuple[Command, ...] = (
    Command(("three-stage",), _add_three_stage, _run_three_stage),
    Command(("deck",), _add_deck, _run_deck),
    Command(("clay-bake",), _add_clay_bake, _run_clay_bake),
    Command(("world-media",), _add_world_media, _run_world_media),
    Command(("portal-bundle",), _add_portal_bundle, _run_portal_bundle),
    Command(("cinema-scaffold",), _add_cinema_scaffold, _run_cinema_scaffold),
    Command(("cinema-bundle",), _add_cinema_bundle, _run_cinema_bundle),
    Command(("cinema-qa",), _add_cinema_qa, _run_cinema_qa),
)
