"""The ``darkroom`` commands."""

from __future__ import annotations

import argparse
from typing import Any

import dstack_darkroom

from ..audit import AUDIT_PRESETS
from ..common import _parse_csv_list, emit
from ..expose import expose
from ..matte import extract_matte
from ..sandwich import (
    _SANDWICH_BLENDS,
    _SANDWICH_FRONT_RULES,
    _SANDWICH_GEOMETRIES,
    _SANDWICH_SUBSTRATES,
    _SANDWICH_TYPE_LAYOUTS,
    build_hybrid_sandwich,
)
from ..shots import check_shots, find_repeats, shot_prompt, start_shots
from ._registry import Command, add_backend
from .review import Action, add_actions, emit_action

SUMMARY = "Prepare, generate and finish still images"


def _add_matte(sub: Any) -> None:
    p_matte = sub.add_parser(
        "matte",
        help="Cut a subject out of a plain black or white background",
    )
    p_matte.add_argument("image", help="Path to source image on pure black or white background.")
    p_matte.add_argument("--out", required=True, help="Output RGBA plate path (.png or .webp).")
    p_matte.add_argument(
        "--mode",
        choices=["optical", "solid"],
        default="solid",
        help="Keying mode: 'solid' (default, 2-pass exterior BFS + close) or 'optical' (smooth translucent alpha).",
    )
    p_matte.add_argument(
        "--bg",
        choices=["black", "white"],
        default="black",
        help="Source plate background polarity: 'black' (default) or 'white'.",
    )
    p_matte.add_argument(
        "--threshold",
        type=int,
        default=10,
        help="Background matte floor threshold in [0, 254] (default: 10).",
    )
    p_matte.add_argument(
        "--feather",
        type=float,
        default=0.8,
        help="Gaussian edge feather radius in px for solid mode (default: 0.8).",
    )
    p_matte.add_argument(
        "--max-dim",
        type=int,
        default=0,
        help="Optional max output dimension in px preserving aspect ratio via LANCZOS (default: 0 = original).",
    )
    p_matte.add_argument(
        "--quality",
        type=int,
        default=86,
        help="WebP compression quality in [1, 100] when --out ends with .webp (default: 86).",
    )
    p_matte.add_argument(
        "--b64-out",
        help="Optional path to write inline data:image/...;base64,... URI text.",
    )


def _run_matte(args: argparse.Namespace) -> int | None:
    result = extract_matte(
        args.image,
        args.out,
        mode=args.mode,
        bg=args.bg,
        threshold=args.threshold,
        feather=args.feather,
        max_dim=args.max_dim,
        quality=args.quality,
        b64_out=args.b64_out,
    )
    return emit(result, gate=False)


def _add_relief(sub: Any) -> None:
    p_rel = sub.add_parser(
        "relief",
        help="Make normal, depth and roughness maps from a flat image",
    )
    p_rel.add_argument("image", help="Path to source 2D image or RGBA cutout.")
    p_rel.add_argument(
        "--out-dir", required=True, help="Output directory for *_normal.png, *_depth.png, *_roughness.png."
    )
    p_rel.add_argument("--prefix", help="Optional filename prefix (defaults to input stem).")
    p_rel.add_argument("--strength", type=float, default=2.6, help="Sobel normal bump strength (default: 2.6).")
    p_rel.add_argument(
        "--max-dim", type=int, default=0, help="Optional max output dimension in px (default: 0 = original)."
    )
    p_rel.add_argument("--b64-json", help="Optional path to write compact base64 PNG URIs JSON.")
    p_rel.add_argument(
        "--backend",
        choices=["local", "gemini"],
        default="local",
        help="Normal/depth map backend: local (Sobel, default) or gemini (NB3 3D perception).",
    )
    p_rel.add_argument(
        "--model",
        default="gemini-nano-banana-3",
        help="Gemini model ID when --backend gemini (default: gemini-nano-banana-3).",
    )


def _run_relief(args: argparse.Namespace) -> int | None:
    result = dstack_darkroom.extract_relief_maps(
        args.image,
        args.out_dir,
        prefix=args.prefix,
        strength=args.strength,
        max_dim=args.max_dim,
        b64_json=args.b64_json,
        backend=args.backend,
        model=args.model,
    )
    return emit(result, gate=False)


def _add_sandwich(sub: Any) -> None:
    p_sand = sub.add_parser(
        "sandwich",
        help="Stack a cut-out, type and graphics into one layered HTML page",
    )
    p_sand.add_argument("--plate", default=None, help="Path to foreground plate image (PNG/WebP/JPG).")
    p_sand.add_argument(
        "--scenes-json", default=None, help="Optional multi-scene 2.5D parallax JSON (z_scene/z_mid/z_near)."
    )
    p_sand.add_argument("--brand", default=None, help="Optional brand wordmark for --scenes-json corner chrome.")
    p_sand.add_argument("--out", required=True, help="Output self-contained HTML artifact path.")
    p_sand.add_argument(
        "--title",
        default=None,
        help='Monumental Z2 display title (default: "DRIFT", or from --recipe-json).',
    )
    p_sand.add_argument(
        "--caption",
        default=None,
        help='Z4 front-interleave micro-colophon caption (default: "FIG. 01 // Z-SANDWICH").',
    )
    p_sand.add_argument(
        "--substrate",
        choices=list(_SANDWICH_SUBSTRATES.keys()),
        default=None,
        help="Z0 procedural substrate: obsidian (default), cotton, concrete, or klein.",
    )
    p_sand.add_argument(
        "--geometry",
        choices=list(_SANDWICH_GEOMETRIES),
        default=None,
        help="Z1 inline SVG graphic field (default: vermilion-disc).",
    )
    p_sand.add_argument(
        "--type-layout",
        choices=list(_SANDWICH_TYPE_LAYOUTS),
        default=None,
        help="Z2 monumental display typography layout (default: didone-bleed).",
    )
    p_sand.add_argument(
        "--ink-hex",
        default=None,
        help='Primary ink hex color for Z2/Z4 (default: "#F7F5EF" on dark substrates, "#161513" on cotton).',
    )
    p_sand.add_argument(
        "--blend",
        choices=list(_SANDWICH_BLENDS),
        default=None,
        help="Initial Z3 CSS mix-blend-mode: normal (default), screen, multiply, or difference.",
    )
    p_sand.add_argument(
        "--front-rule",
        choices=list(_SANDWICH_FRONT_RULES),
        default=None,
        help="Z4 front-interleave vector rule & colophon style (default: specimen-index).",
    )
    p_sand.add_argument(
        "--recipe-json",
        default=None,
        help="Optional collide --out-json or recipe JSON file supplying default parameters.",
    )
    p_sand.add_argument(
        "--bg-plate",
        default=None,
        help="Optional full-bleed de-occluded Z0 background plate image (e.g. L0 from decompose).",
    )
    p_sand.add_argument(
        "--optical-pass",
        action="store_true",
        help="Enable Obsessive Optical-Pass (multiply ink absorption, normal-map feDisplacementMap refraction behind Z3, unifying Z5 film grain).",
    )
    p_sand.add_argument(
        "--normal-map",
        default=None,
        help="Optional tangent-space normal map PNG driving Z2 optical refraction (auto-extracted from --plate if --optical-pass is set).",
    )


def _run_sandwich(args: argparse.Namespace) -> int | None:
    if not args.plate:
        raise ValueError("sandwich requires --plate.")
    result = build_hybrid_sandwich(
        args.plate,
        args.out,
        title=args.title,
        caption=args.caption,
        substrate=args.substrate,
        geometry=args.geometry,
        type_layout=args.type_layout,
        ink_hex=args.ink_hex,
        blend=args.blend,
        front_rule=args.front_rule,
        recipe_json=args.recipe_json,
        bg_plate=args.bg_plate,
        optical_pass=args.optical_pass,
        normal_map=args.normal_map,
    )
    return emit(result, gate=False)


def _add_decompose(sub: Any) -> None:
    p_dec = sub.add_parser(
        "decompose",
        help="Split a flat image into a background and foreground layers",
    )
    p_dec.add_argument("image", help="Path to source image to decompose.")
    p_dec.add_argument("--out-dir", required=True, help="Output directory for L00..LNN PNGs and layers_manifest.json.")
    p_dec.add_argument("--prefix", default=None, help="Optional filename prefix (defaults to input stem).")
    p_dec.add_argument(
        "--prompt",
        default="Decompose the layers in this image.",
        help='Layer decomposition prompt (default: "Decompose the layers in this image.").',
    )
    p_dec.add_argument(
        "--model", default="gemini-nano-banana-3", help="Gemini model ID (default: gemini-nano-banana-3)."
    )
    add_backend(p_dec)


def _run_decompose(args: argparse.Namespace) -> int | None:
    result = dstack_darkroom.decompose_layers(
        args.image,
        args.out_dir,
        model=args.model,
        prefix=args.prefix,
        prompt=args.prompt,
        backend=args.backend,
    )
    return emit(result)


def _add_svg_layer(sub: Any) -> None:
    p_svgl = sub.add_parser(
        "svg-layer",
        help="Generate an editable, layered SVG with a live model",
    )
    p_svgl.add_argument(
        "--prompt", required=True, help="Design prompt describing the editable layered SVG composition."
    )
    p_svgl.add_argument("--out-dir", required=True, help="Output directory for .svg, _preview.png, and manifest.")
    p_svgl.add_argument("--aspect-ratio", default="3:4", help="Target aspect ratio (default: 3:4).")
    p_svgl.add_argument("--image-size", default="1K", help="Target image size: 1K, 2K, 4K (default: 1K).")
    p_svgl.add_argument("--prefix", default="svg_plate", help="Output filename prefix (default: svg_plate).")
    p_svgl.add_argument("--image", default=None, help="Optional reference image path to condition SVG layering.")
    p_svgl.add_argument(
        "--model", default="gemini-nano-banana-3", help="Gemini model ID (default: gemini-nano-banana-3)."
    )
    p_svgl.add_argument(
        "--keep-cdn",
        action="store_true",
        help="Preserve external @import url(https://...) rules (stripped by default for offline zero-CDN compliance).",
    )
    p_svgl.add_argument(
        "--extrude-ready",
        action="store_true",
        help="Optimize SVG layer groups and closed filled contours for Three.js SVGLoader + ExtrudeGeometry 3D extrusion.",
    )


def _run_svg_layer(args: argparse.Namespace) -> int | None:
    result = dstack_darkroom.generate_svg_layering(
        args.prompt,
        args.out_dir,
        aspect_ratio=args.aspect_ratio,
        image_size=args.image_size,
        model=args.model,
        prefix=args.prefix,
        strip_cdn=not args.keep_cdn,
        image_path=args.image,
        extrude_ready=args.extrude_ready,
    )
    return emit(result)


def _add_rebake(sub: Any) -> None:
    p_reb = sub.add_parser(
        "rebake",
        help="Redo the light and shadow of a composite with a live model",
    )
    p_reb.add_argument(
        "composite", help="Path to assembled composite image needing final optical light/shadow marriage."
    )
    p_reb.add_argument("--out", required=True, help="Output path for the physics-rebaked image (.jpg or .png).")
    p_reb.add_argument("--regions", help="JSON file defining protected, editable and shadow pixel rectangles.")
    p_reb.add_argument(
        "--instruction",
        default=None,
        help="Optional specific light/shadow/reflection notes appended to strict geometry-lock prompt.",
    )
    p_reb.add_argument(
        "--aspect-ratio", default=None, help="Optional aspect ratio override (auto-inferred from composite if omitted)."
    )
    p_reb.add_argument("--image-size", default="1K", help="Output image size (default: 1K).")
    p_reb.add_argument(
        "--thinking-level",
        choices=["high", "medium", "minimal"],
        default="high",
        help="Nano Banana 3 thinking level (default: high; use only as final polish pass).",
    )
    p_reb.add_argument(
        "--model", default="gemini-nano-banana-3", help="Gemini model ID (default: gemini-nano-banana-3)."
    )
    p_reb.add_argument("--manifold", default=None, help="Optional Taste Manifold JSON for before/after jury scoring.")
    p_reb.add_argument(
        "--preset",
        choices=sorted(AUDIT_PRESETS.keys()),
        default="editorial",
        help="Jury audit preset (default: editorial).",
    )
    p_reb.add_argument("--heatmap", default=None, help="Optional output path for CIE76 pixel-diff heatmap PNG.")
    add_backend(p_reb, "--jury-backend")


def _run_rebake(args: argparse.Namespace) -> int | None:
    result = dstack_darkroom.rebake_physics(
        args.composite,
        args.out,
        instruction=args.instruction,
        aspect_ratio=args.aspect_ratio,
        image_size=args.image_size,
        thinking_level=args.thinking_level,
        model=args.model,
        manifold_path=args.manifold,
        preset=args.preset,
        regions_path=args.regions,
        diff_heatmap_out=args.heatmap,
        jury_backend=args.jury_backend,
    )
    return emit(result)


def _add_dna(sub: Any) -> None:
    p_dna = sub.add_parser(
        "dna",
        help="Measure reference images and save their look as a reusable style",
    )
    dna_sub = p_dna.add_subparsers(dest="dna_cmd", required=True)
    p_dna_ext = dna_sub.add_parser(
        "extract",
        help="Extract structured World DNA JSON + 6-slot Text-SREF from 1+ reference images and optionally seed a T+ taste manifold.",
    )
    p_dna_ext.add_argument("images", nargs="+", help="Reference image path(s).")
    p_dna_ext.add_argument("--out", required=True, help="Output World DNA JSON path.")
    p_dna_ext.add_argument("--name", default=None, help="Optional world/series title.")
    p_dna_ext.add_argument(
        "--seed-manifold", default=None, help="Optional Taste Manifold JSON path to seed with T+ anchors."
    )
    p_dna_ext.add_argument(
        "--save-sref",
        default=None,
        help="Optional SREF handle slug (e.g. 'kodak-35mm') to save into the local SREF library for `--sref handle::weight`.",
    )
    p_dna_ext.add_argument(
        "--sref-dir",
        default=None,
        help="Optional SREF library directory override (default: $DSTACK_SREF_DIR or ~/.dstack/srefs).",
    )
    p_dna_ext.add_argument(
        "--backend", choices=["local", "gemini"], default="local", help="Analysis backend (default: local)."
    )
    p_dna_ext.add_argument(
        "--model",
        default="gemini-4-hydrogen",
        help="Gemini model ID when --backend gemini (default: gemini-4-hydrogen).",
    )

    p_dna_srefs = dna_sub.add_parser(
        "srefs",
        help="List saved portable Text-SREF handles in the local SREF library.",
    )
    p_dna_srefs.add_argument(
        "--sref-dir",
        default=None,
        help="Optional SREF library directory override (default: $DSTACK_SREF_DIR or ~/.dstack/srefs).",
    )


def _run_dna(args: argparse.Namespace) -> int | None:
    import dstack_studio

    if args.dna_cmd == "extract":
        result = dstack_studio.extract_world_dna(
            args.images,
            args.out,
            name=args.name,
            seed_manifold=args.seed_manifold,
            save_sref=args.save_sref,
            sref_dir=args.sref_dir,
            backend=args.backend,
            model=args.model,
        )
        return emit(result, saved=("per_image_measurements", "text_sref", "art_direction_analysis"))
    if args.dna_cmd == "srefs":
        return emit(dstack_studio.list_srefs(sref_dir=args.sref_dir))


_SHOT_ACTIONS: dict[str, Action] = {
    "start": Action(
        "Write an empty list, and show its questions and the user's taste",
        "shot-list start shots.json --subjects pride,relief",
        {"--subjects": {"required": True, "help": "Comma-separated subjects, one row for each."}},
    ),
    "check": Action("Find what was left to the model's habit", "shot-list check examples/shots.json", {}),
    "repeats": Action(
        "Find what a reader saw in too many pictures",
        "shot-list repeats examples/seen.json --allow daylight",
        {"--allow": {"action": "append", "default": [], "help": "A repeat that is the idea of the set (repeatable)."}},
    ),
}


def _add_shot_list(sub: Any) -> None:
    p = sub.add_parser("shot-list", help="Plan what each picture sees, and find what repeats")
    add_actions(p, "file", "Path to the shot list, or for 'repeats' to the notes of a reader.", _SHOT_ACTIONS)


def _run_shot_list(args: argparse.Namespace) -> int | None:
    if args.action == "start":
        return emit_action(args, start_shots(args.file, _parse_csv_list(args.subjects)))
    if args.action == "check":
        return emit_action(args, check_shots(args.file), gate=True)
    return emit_action(args, find_repeats(args.file, args.allow), gate=True)


def _add_expose(sub: Any) -> None:
    p = sub.add_parser("expose", help="Add up the frames of a clip into one long exposure")
    p.add_argument("clips", nargs="+", metavar="CLIP", help="One or more clips from the same locked camera.")
    p.add_argument("--out", required=True, help="Output image path.")
    p.add_argument(
        "--skip", type=float, default=0.0, help="Seconds to leave out at the start of each clip (default: 0)."
    )
    p.add_argument("--still", help="The sharp picture that the clips were made from, also at a higher resolution.")
    p.add_argument(
        "--hold",
        action="append",
        default=[],
        metavar="X,Y,W,H",
        help="A place of --still that stays sharp, from 0 to 1. It runs out softly, like focus (repeatable).",
    )
    p.add_argument("--softness", type=float, default=0.25, help="How softly the held places run out (default: 0.25).")


def _run_expose(args: argparse.Namespace) -> int | None:
    hold = []
    for value in args.hold:
        numbers = [float(number) for number in value.split(",")]
        if len(numbers) != 4 or min(numbers) < 0 or max(numbers) > 1:
            raise ValueError(f"--hold takes x,y,width,height from 0 to 1, not '{value}'.")
        hold.append(tuple(numbers))
    result = expose(args.clips, args.out, skip=args.skip, still=args.still, hold=hold, softness=args.softness)
    return emit(result, gate=False)


def _add_shoot(sub: Any) -> None:
    p_shoot = sub.add_parser(
        "shoot",
        help="Generate a photograph from a prompt, references and camera settings",
    )
    words = p_shoot.add_mutually_exclusive_group(required=True)
    words.add_argument("--prompt", help="Subject and staging prompt.")
    words.add_argument(
        "--shot", help="Take the prompt from a shot list, as shots.json#name. The list has to pass 'shot-list check'."
    )
    p_shoot.add_argument("--out", required=True, help="Output image path (.png, .jpg, or .webp).")
    p_shoot.add_argument("--dna", default=None, help="Optional World DNA JSON path from `dna extract`.")
    p_shoot.add_argument(
        "--ref",
        action="append",
        default=[],
        help="Reference image as 'role:path' (e.g. material:ref1.png, lighting:ref2.png) or bare path (repeatable, <= 14 refs).",
    )
    p_shoot.add_argument(
        "--sref",
        action="append",
        default=[],
        help="Weighted style reference as 'handle_or_dna_json::weight' (repeatable, e.g. --sref noir::8.7 --sref linen::3.1).",
    )
    p_shoot.add_argument(
        "--sref-mode",
        choices=["text", "hybrid"],
        default="text",
        help="SREF compilation mode: 'text' (portable 6-slot text chord) or 'hybrid' (text chord + anchor images).",
    )
    p_shoot.add_argument(
        "--sref-dir",
        default=None,
        help="Optional SREF library directory override (default: $DSTACK_SREF_DIR or ~/.dstack/srefs).",
    )
    p_shoot.add_argument(
        "--raw",
        action="store_true",
        help="Enable raw optical honesty lock (anti-beautification, un-retouched texture, no stock gloss).",
    )
    p_shoot.add_argument(
        "--p",
        "--personalize",
        dest="personalize",
        action="store_true",
        help="Inject personal taste profile from TASTE.md / ~/.dstack/TASTE.md (or --taste-md).",
    )
    p_shoot.add_argument(
        "--taste-md",
        default=None,
        help="Optional explicit path to a TASTE.md personalization file.",
    )
    p_shoot.add_argument(
        "--from-turn",
        type=int,
        default=None,
        help="Branch/continue from a specific turn number in --session instead of the latest turn.",
    )
    p_shoot.add_argument(
        "--lock",
        action="append",
        default=[],
        help="Explicit invariant to preserve across edits (repeatable).",
    )
    p_shoot.add_argument(
        "--optical-preset",
        choices=[
            "leica-500t-noir",
            "hasselblad-portra-daylight",
            "arri-cooke-anamorphic",
            "pentax67-velvia-dusk",
            "deadpan-surreal-35mm",
        ],
        default=None,
        help="Optional calibrated camera + lens + film stock + darkroom post-processing rig preset.",
    )
    p_shoot.add_argument(
        "--camera", default=None, help="Explicit camera body (e.g. 'Leica M6 TTL 35mm', 'Hasselblad 500C/M')."
    )
    p_shoot.add_argument(
        "--lens", default=None, help="Explicit lens & aperture (e.g. 'Summilux-M 50mm f/1.4 ASPH at f/1.4')."
    )
    p_shoot.add_argument(
        "--stock",
        "--film-stock",
        dest="film_stock",
        default=None,
        help="Explicit film stock or sensor profile (e.g. 'Kodak Vision3 500T pushed +1').",
    )
    p_shoot.add_argument(
        "--post",
        action="append",
        default=[],
        help="Explicit darkroom / DI post-processing technique (repeatable, e.g. 'Kodak 2383 print curve, lifted shadow toe, 35mm halation').",
    )
    p_shoot.add_argument(
        "--palette", default=None, help="Optional comma-separated HEX pigment lock (e.g. '#1A1F33,#C94A29,#9EA4AB')."
    )
    p_shoot.add_argument("--aspect-ratio", default="3:4", help="Target aspect ratio (default: 3:4).")
    p_shoot.add_argument(
        "--image-size", choices=["1K", "2K", "4K", "8K"], default="2K", help="Output resolution tier (default: 2K)."
    )
    p_shoot.add_argument(
        "--thinking-level",
        choices=["minimal", "medium", "high"],
        default="high",
        help="NB3 thinking level (default: high).",
    )
    p_shoot.add_argument(
        "--background",
        choices=["auto", "transparent", "opaque"],
        default="auto",
        help="Background mode (transparent emits RGBA PNG).",
    )
    p_shoot.add_argument(
        "--mask", default=None, help="Optional hard-mask PNG (white edits, black preserves) paired with first --ref."
    )
    p_shoot.add_argument(
        "--session",
        default=None,
        help="Optional session JSON path enabling multi-turn previous_interaction_id continuity.",
    )
    p_shoot.add_argument(
        "--preset",
        choices=sorted(AUDIT_PRESETS.keys()),
        default="expressive-narrative",
        help="Post-shoot audit preset (default: expressive-narrative).",
    )
    p_shoot.add_argument("--manifold", default=None, help="Optional Taste Manifold JSON for post-shoot scoring.")
    p_shoot.add_argument(
        "--no-dna-refs",
        action="store_true",
        help="Apply DNA prompt directives/palette without attaching DNA anchor images.",
    )
    p_shoot.add_argument(
        "--backend", choices=["local", "gemini"], default="local", help="Generation backend (default: local)."
    )
    p_shoot.add_argument(
        "--model", default="gemini-nano-banana-3", help="Gemini model ID (default: gemini-nano-banana-3)."
    )


def _run_shoot(args: argparse.Namespace) -> int | None:
    import dstack_studio

    prompt, guides = shot_prompt(args.shot) if args.shot else (args.prompt, [])
    result = dstack_studio.shoot_plate(
        prompt,
        args.out,
        refs=[*args.ref, *guides],
        dna_path=args.dna,
        srefs=args.sref,
        sref_mode=args.sref_mode,
        sref_dir=args.sref_dir,
        raw=args.raw,
        personalize=args.personalize,
        taste_md=args.taste_md,
        from_turn=args.from_turn,
        lock_notes=args.lock,
        camera=args.camera,
        lens=args.lens,
        film_stock=args.film_stock,
        post_process=args.post,
        optical_preset=args.optical_preset,
        palette=args.palette,
        aspect_ratio=args.aspect_ratio,
        image_size=args.image_size,
        thinking_level=args.thinking_level,
        background=args.background,
        mask_path=args.mask,
        session_path=args.session,
        preset=args.preset,
        manifold_path=args.manifold,
        include_dna_refs=not args.no_dna_refs,
        backend=args.backend,
        model=args.model,
    )
    return emit(result)


def _add_refine(sub: Any) -> None:
    p_ref = sub.add_parser(
        "refine",
        help="Edit an image in steps, and keep or roll back each one",
    )
    p_ref.add_argument(
        "--stage1", default=None, help="Initial Stage 1 image path (required when starting a new session)."
    )
    p_ref.add_argument(
        "--out-dir", required=True, help="Output directory for stage plates, session JSON, and loop_sheet.jpg."
    )
    p_ref.add_argument(
        "--edit",
        action="append",
        required=True,
        help="Iterative edit delta applied in sequence (repeatable, e.g. --edit 'add fog' --edit 'warm lamp glow').",
    )
    p_ref.add_argument(
        "--lock",
        action="append",
        default=[],
        help="Explicit invariant to preserve across all loop stages (repeatable).",
    )
    p_ref.add_argument(
        "--session",
        default=None,
        help="Optional session JSON path (defaults to <out-dir>/refine_session.json; pass existing session to resume/branch).",
    )
    p_ref.add_argument(
        "--from-turn",
        type=int,
        default=None,
        help="Branch the refine loop from a specific prior turn number in --session.",
    )
    p_ref.add_argument(
        "--mask", default=None, help="Optional hard-mask PNG (white edits, black preserves) applied across stages."
    )
    p_ref.add_argument(
        "--sref",
        action="append",
        default=[],
        help="Weighted style reference as 'handle_or_dna_json::weight' (repeatable).",
    )
    p_ref.add_argument(
        "--sref-mode", choices=["text", "hybrid"], default="text", help="SREF compilation mode (default: text)."
    )
    p_ref.add_argument("--sref-dir", default=None, help="Optional SREF library directory override.")
    p_ref.add_argument("--raw", action="store_true", help="Enable raw optical honesty lock across all stages.")
    p_ref.add_argument(
        "--p",
        "--personalize",
        dest="personalize",
        action="store_true",
        help="Inject personal taste profile from TASTE.md / ~/.dstack/TASTE.md.",
    )
    p_ref.add_argument("--taste-md", default=None, help="Optional explicit path to a TASTE.md personalization file.")
    p_ref.add_argument(
        "--optical-preset",
        choices=[
            "leica-500t-noir",
            "hasselblad-portra-daylight",
            "arri-cooke-anamorphic",
            "pentax67-velvia-dusk",
            "deadpan-surreal-35mm",
        ],
        default=None,
        help="Optional calibrated camera + lens + film stock + darkroom post-processing rig preset.",
    )
    p_ref.add_argument("--camera", default=None, help="Explicit camera body preserved across refine stages.")
    p_ref.add_argument("--lens", default=None, help="Explicit lens & aperture preserved across refine stages.")
    p_ref.add_argument(
        "--stock", "--film-stock", dest="film_stock", default=None, help="Explicit film stock or sensor profile."
    )
    p_ref.add_argument(
        "--post",
        action="append",
        default=[],
        help="Explicit darkroom / DI post-processing technique applied across stages (repeatable).",
    )
    p_ref.add_argument("--palette", default=None, help="Optional comma-separated HEX pigment lock.")
    p_ref.add_argument(
        "--aspect-ratio", default=None, help="Optional aspect ratio override (inferred from Stage 1 if omitted)."
    )
    p_ref.add_argument(
        "--image-size", choices=["1K", "2K", "4K", "8K"], default="2K", help="Output resolution tier (default: 2K)."
    )
    p_ref.add_argument(
        "--thinking-level",
        choices=["minimal", "medium", "high"],
        default="high",
        help="NB3 thinking level (default: high).",
    )
    p_ref.add_argument(
        "--preset",
        choices=sorted(AUDIT_PRESETS.keys()),
        default="expressive-narrative",
        help="Post-stage audit preset (default: expressive-narrative).",
    )
    p_ref.add_argument("--manifold", default=None, help="Optional Taste Manifold JSON for post-stage scoring.")
    p_ref.add_argument(
        "--rollback-on-fail",
        action="store_true",
        help="Keep the prior active head if a stage fails Tier-0 audit or is routed REJECT_REGENERATE.",
    )
    p_ref.add_argument(
        "--backend", choices=["local", "gemini"], default="local", help="Generation backend (default: local)."
    )
    p_ref.add_argument(
        "--model", default="gemini-nano-banana-3", help="Gemini model ID (default: gemini-nano-banana-3)."
    )


def _run_refine(args: argparse.Namespace) -> int | None:
    import dstack_studio

    result = dstack_studio.refine_stage_loop(
        args.edit,
        args.out_dir,
        stage1_path=args.stage1,
        session_path=args.session,
        from_turn=args.from_turn,
        lock_notes=args.lock,
        mask_path=args.mask,
        srefs=args.sref,
        sref_mode=args.sref_mode,
        sref_dir=args.sref_dir,
        raw=args.raw,
        personalize=args.personalize,
        taste_md=args.taste_md,
        camera=args.camera,
        lens=args.lens,
        film_stock=args.film_stock,
        post_process=args.post,
        optical_preset=args.optical_preset,
        palette=args.palette,
        aspect_ratio=args.aspect_ratio,
        image_size=args.image_size,
        thinking_level=args.thinking_level,
        preset=args.preset,
        manifold_path=args.manifold,
        rollback_on_fail=args.rollback_on_fail,
        backend=args.backend,
        model=args.model,
    )
    return emit(result)


def _add_perceive(sub: Any) -> None:
    p_perc = sub.add_parser(
        "perceive",
        help="Estimate the surface normals, depth or mask of an image",
    )
    p_perc.add_argument("image", help="Source image path.")
    p_perc.add_argument("--out-dir", required=True, help="Output directory for perceived PNG map.")
    p_perc.add_argument(
        "--mode", choices=["normals", "depth", "segment"], default="normals", help="Perception task (default: normals)."
    )
    p_perc.add_argument(
        "--target", default=None, help="Natural-language target description (required for --mode segment)."
    )
    p_perc.add_argument(
        "--role",
        choices=["protected", "editable", "shadow"],
        default="protected",
        help="Region role when writing --regions-out (default: protected).",
    )
    p_perc.add_argument(
        "--regions-out",
        default=None,
        help="Optional regions.json path (creates or merges target pixel bbox for `rebake`).",
    )
    p_perc.add_argument(
        "--transparent-surface",
        choices=["first-surface", "through-glass"],
        default="first-surface",
        help="Glass handling for --mode depth (default: first-surface).",
    )
    p_perc.add_argument(
        "--aspect-ratio", default=None, help="Optional aspect ratio override (inferred from source if omitted)."
    )
    p_perc.add_argument(
        "--image-size", choices=["1K", "2K", "4K", "8K"], default="2K", help="NB3 output size (default: 2K)."
    )
    p_perc.add_argument(
        "--thinking-level",
        choices=["minimal", "medium", "high"],
        default="high",
        help="NB3 thinking level (default: high).",
    )
    p_perc.add_argument("--prefix", default=None, help="Optional output filename prefix.")
    p_perc.add_argument(
        "--backend", choices=["local", "gemini"], default="local", help="Perception backend (default: local)."
    )
    p_perc.add_argument(
        "--model", default="gemini-nano-banana-3", help="Gemini model ID (default: gemini-nano-banana-3)."
    )


def _run_perceive(args: argparse.Namespace) -> int | None:
    import dstack_studio

    result = dstack_studio.perceive_visual_map(
        args.image,
        args.out_dir,
        mode=args.mode,
        target=args.target,
        role=args.role,
        regions_out=args.regions_out,
        transparent_surface=args.transparent_surface,
        aspect_ratio=args.aspect_ratio,
        image_size=args.image_size,
        thinking_level=args.thinking_level,
        prefix=args.prefix,
        backend=args.backend,
        model=args.model,
    )
    return emit(result)


def _add_film_finish(sub: Any) -> None:
    p_ff = sub.add_parser(
        "film-finish",
        help="Add film grain, halation and print tone to an image",
    )
    p_ff.add_argument("image", help="Source image path.")
    p_ff.add_argument("--out", required=True, help="Output finished image path.")
    p_ff.add_argument(
        "--profile",
        choices=["2383-noir", "portra-cprint", "kodachrome-dye", "trix-selenium"],
        default="2383-noir",
        help="Photochemical print profile (default: 2383-noir).",
    )
    p_ff.add_argument("--halation", type=float, default=None, help="Optional halation strength override (0.0-1.0).")
    p_ff.add_argument("--grain", type=float, default=None, help="Optional silver-halide grain strength override.")
    p_ff.add_argument(
        "--vignette", type=float, default=None, help="Optional optical corner falloff override (0.0-0.8)."
    )
    p_ff.add_argument(
        "--softness", type=float, default=None, help="Optional optical acutance softening blend (0.0-0.6)."
    )
    p_ff.add_argument("--seed", type=int, default=42, help="Deterministic grain seed (default: 42).")


def _run_film_finish(args: argparse.Namespace) -> int | None:
    import dstack_studio

    return emit(
        dstack_studio.apply_film_finish(
            args.image,
            args.out,
            profile=args.profile,
            halation=args.halation,
            grain=args.grain,
            vignette=args.vignette,
            softness=args.softness,
            seed=args.seed,
        )
    )


def _add_finish_audit(sub: Any) -> None:
    p_fa = sub.add_parser(
        "finish-audit",
        help="Score the light and finish of an image and suggest the next edit",
    )
    p_fa.add_argument("image", help="Rendered image path to audit.")
    p_fa.add_argument(
        "--brief", default="", help="Optional original brief/intent to check prop-source and surreal coherence."
    )
    p_fa.add_argument(
        "--min-score", type=int, default=4, help="Minimum score (1-5) required across all 4 axes to PASS (default: 4)."
    )
    p_fa.add_argument("--backend", choices=["local", "gemini"], default="local", help="Audit backend (default: local).")
    p_fa.add_argument(
        "--model",
        default="gemini-4-hydrogen",
        help="Gemini vision model when --backend gemini (default: gemini-4-hydrogen).",
    )


def _run_finish_audit(args: argparse.Namespace) -> int | None:
    import dstack_studio

    return emit(
        dstack_studio.finish_audit(
            args.image,
            brief=args.brief,
            min_score=args.min_score,
            backend=args.backend,
            model=args.model,
        )
    )


COMMANDS: tuple[Command, ...] = (
    Command(("matte",), _add_matte, _run_matte, "matte cup-on-black.png --out cup.png"),
    Command(("relief",), _add_relief, _run_relief, "relief cup.png --out-dir maps"),
    Command(("sandwich",), _add_sandwich, _run_sandwich, "sandwich --plate cup.png --title DRIFT --out drift.html"),
    Command(("decompose",), _add_decompose, _run_decompose, "decompose poster.png --out-dir layers"),
    Command(
        ("svg-layer",),
        _add_svg_layer,
        _run_svg_layer,
        'svg-layer --prompt "Three river bends in flat ink" --out-dir river',
        ("gemini",),
    ),
    Command(("rebake",), _add_rebake, _run_rebake, "rebake composite.png --out final.jpg", ("gemini",)),
    Command(("dna",), _add_dna, _run_dna, "dna extract ref-1.png ref-2.png --out style.json"),
    Command(("shot-list",), _add_shot_list, _run_shot_list, "shot-list check examples/shots.json"),
    Command(("expose",), _add_expose, _run_expose, "expose take-1.mp4 take-2.mp4 --out long-exposure.png", ("ffmpeg",)),
    Command(
        ("shoot",),
        _add_shoot,
        _run_shoot,
        'shoot --prompt "A brass camera on pale stone" --out camera.png',
        stand_in=True,
    ),
    Command(
        ("refine",),
        _add_refine,
        _run_refine,
        'refine --stage1 camera.png --edit "warmer lamp" --out-dir rounds',
        stand_in=True,
    ),
    Command(("perceive",), _add_perceive, _run_perceive, "perceive camera.png --mode normals --out-dir maps"),
    Command(
        ("film-finish",),
        _add_film_finish,
        _run_film_finish,
        "film-finish camera.png --profile portra-cprint --out print.png",
    ),
    Command(("finish-audit",), _add_finish_audit, _run_finish_audit, "finish-audit print.png --min-score 3"),
)
