"""Darkroom: image layers, generation, perception and taste scoring."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import dstack_bridges
import dstack_darkroom

from ..audit import AUDIT_PRESETS
from ..common import emit
from ..matte import extract_matte
from ..sandwich import (
    _SANDWICH_BLENDS,
    _SANDWICH_FRONT_RULES,
    _SANDWICH_GEOMETRIES,
    _SANDWICH_SUBSTRATES,
    _SANDWICH_TYPE_LAYOUTS,
    build_hybrid_sandwich,
)
from ..spec import spec_check, spec_route
from ._registry import Command, add_backend


def _add_matte(sub: Any) -> None:
    p_matte = sub.add_parser(
        "matte",
        help="Extract a clean alpha-cutout RGBA plate (PNG/WebP) from a pure black or white background.",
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
        help="Extract Sobel tangent-space Normal, Pseudo-Depth, and Micro-Roughness maps from a 2D plate.",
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
        help="Compose a self-contained, zero-CDN 5-Plane Hybrid Z-Sandwich interactive HTML artifact.",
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
    if args.scenes_json:
        result = dstack_bridges.build_parallax_story(
            args.scenes_json,
            args.out,
            title=args.title,
            brand=args.brand,
        )
    else:
        if not args.plate:
            raise ValueError("sandwich requires --plate (or --scenes-json for multi-scene parallax).")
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
        help="Decompose a flat plate into ordered RGBA layers + alpha bbox manifest via Nano Banana 3 (or offline local).",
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
        help="Generate a layered SVG and a PNG preview using a live Gemini request.",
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
    )
    return emit(result)


def _add_rebake(sub: Any) -> None:
    p_reb = sub.add_parser(
        "rebake",
        help="Relight an image using a live Gemini request, then check pixel changes and jury scores.",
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


def _add_taste(sub: Any) -> None:
    p_taste = sub.add_parser(
        "taste",
        help="Manage Personal Taste Manifold (T+ canon / T- slop / H history), score candidates, or compute antipode jumps.",
    )
    p_taste.add_argument("manifold_path", help="Path to JSON taste manifold file.")
    taste_sub = p_taste.add_subparsers(dest="taste_cmd", required=True)

    p_tadd = taste_sub.add_parser(
        "add", help="Embed and add an image anchor to T+ (positive), T- (negative), or history."
    )
    p_tadd.add_argument("image", help="Path to anchor image.")
    p_tadd.add_argument(
        "--pole",
        choices=["positive", "negative", "history"],
        default="positive",
        help="Manifold pole: positive (T+ canon), negative (T- slop), or history (H portfolio).",
    )
    p_tadd.add_argument("--label", help="Optional short anchor label (defaults to image stem).")
    p_tadd.add_argument("--notes", default="", help="Optional craft rationale note.")
    add_backend(p_tadd)

    p_tscore = taste_sub.add_parser(
        "score", help="Score a candidate plate against T+ attraction, T- slop, and H novelty."
    )
    p_tscore.add_argument("image", help="Path to candidate image.")
    p_tscore.add_argument("--lambda-slop", type=float, default=0.85, help="T- slop repulsion weight (default: 0.85).")
    p_tscore.add_argument(
        "--alpha-history", type=float, default=0.25, help="History similarity penalty weight (default: 0.25)."
    )
    add_backend(p_tscore)

    p_tant = taste_sub.add_parser(
        "antipode", help="Compute an antipode vector jumping out of T- slop and portfolio ruts."
    )
    p_tant.add_argument("--anchor-a", help="Optional first positive anchor label/id.")
    p_tant.add_argument("--anchor-b", help="Optional second positive anchor label/id.")
    add_backend(p_tant)


def _run_taste(args: argparse.Namespace) -> int | None:
    if args.taste_cmd == "add":
        result = dstack_darkroom.taste_add(
            args.manifold_path,
            args.image,
            pole=args.pole,
            label=args.label,
            notes=args.notes,
            backend=args.backend,
        )
        return emit(result, gate=False)
    if args.taste_cmd == "score":
        result = dstack_darkroom.taste_score(
            args.manifold_path,
            args.image,
            lambda_slop=args.lambda_slop,
            alpha_history=args.alpha_history,
            backend=args.backend,
        )
        # Strip raw 64-dim float vector from default CLI print? Keep full JSON compact or round floats:
        out_view = dict(result)
        if "vector" in out_view:
            out_view["vector"] = [round(x, 4) for x in out_view["vector"]]
        print(json.dumps(out_view, indent=2))
        return 0 if out_view["ok"] else 1
    if args.taste_cmd == "antipode":
        result = dstack_darkroom.taste_antipode(
            args.manifold_path,
            anchor_a=args.anchor_a,
            anchor_b=args.anchor_b,
            backend=args.backend,
        )
        return emit(result, gate=False)


def _add_jury(sub: Any) -> None:
    p_jury = sub.add_parser(
        "jury",
        help="Run calibrated confidence-gated jury (local-calibrated-v6 or gemini-decision-1) emitting studio action route.",
    )
    p_jury.add_argument("image", help="Path to candidate plate or screenshot.")
    p_jury.add_argument("--compare", help="Optional second candidate path to check pairwise taste ambiguity margin.")
    p_jury.add_argument("--manifold", help="Optional taste manifold JSON to fold T+/T- TastePull into routing.")
    p_jury.add_argument("--genome", help="Optional Visual Genome JSON path to condition jury questions and overrides.")
    p_jury.add_argument(
        "--preset",
        choices=sorted(AUDIT_PRESETS.keys()),
        default="editorial",
        help="Perceptual audit preset (default: editorial).",
    )
    add_backend(p_jury)
    p_jury.add_argument("--high-conf", type=float, default=0.85, help="High confidence threshold (default: 0.85).")
    p_jury.add_argument(
        "--low-conf",
        type=float,
        default=0.60,
        help="Low confidence threshold yielding to HUMAN_TASTE_PINUP (default: 0.60).",
    )
    p_jury.add_argument(
        "--spec",
        help="Project directory with aesthetics.md, design.md and taste.md (see `spec draft`). Judges the render "
        "against that spec: measured rules, approval, then eye rules. The built-in colour heuristics become advice.",
    )


def _run_jury(args: argparse.Namespace) -> int | None:
    check = spec_check(args.spec, [args.image]) if getattr(args, "spec", None) else None
    genome_obj = None
    if getattr(args, "genome", None):
        gp = Path(args.genome)
        if not gp.is_file():
            raise FileNotFoundError(f"Genome file not found: {gp}")
        genome_obj = json.loads(gp.read_text(encoding="utf-8"))
    result = dstack_darkroom.calibrate_jury(
        args.image,
        compare_path=args.compare,
        manifold_path=args.manifold,
        preset=args.preset,
        genome=genome_obj,
        backend=args.backend,
        high_conf=args.high_conf,
        low_conf=args.low_conf,
        spec_questions=check["eye_rules"] if check else None,
    )
    if check is not None:
        result = spec_route(result, check, result.get("spec_answers") or None, low_conf=args.low_conf)
    return emit(result)


def _add_dna(sub: Any) -> None:
    p_dna = sub.add_parser(
        "dna",
        help="Distill repeatable World DNA & portable 6-slot Text-SREFs from reference plates.",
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
        return emit(result)
    if args.dna_cmd == "srefs":
        return emit(dstack_studio.list_srefs(sref_dir=args.sref_dir))


def _add_shoot(sub: Any) -> None:
    p_shoot = sub.add_parser(
        "shoot",
        help="Role-separated multi-reference, weighted SREF chord & multi-turn Nano Banana 3 studio shoot + automatic pixel-audit/taste/jury gate.",
    )
    p_shoot.add_argument("--prompt", required=True, help="Subject and staging prompt.")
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
        choices=["leica-500t-noir", "hasselblad-portra-daylight", "arri-cooke-anamorphic", "pentax67-velvia-dusk", "deadpan-surreal-35mm"],
        default=None,
        help="Optional calibrated camera + lens + film stock + darkroom post-processing rig preset.",
    )
    p_shoot.add_argument("--camera", default=None, help="Explicit camera body (e.g. 'Leica M6 TTL 35mm', 'Hasselblad 500C/M').")
    p_shoot.add_argument("--lens", default=None, help="Explicit lens & aperture (e.g. 'Summilux-M 50mm f/1.4 ASPH at f/1.4').")
    p_shoot.add_argument("--stock", "--film-stock", dest="film_stock", default=None, help="Explicit film stock or sensor profile (e.g. 'Kodak Vision3 500T pushed +1').")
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
        default="atelier-world",
        help="Post-shoot audit preset (default: atelier-world).",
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

    result = dstack_studio.shoot_plate(
        args.prompt,
        args.out,
        refs=args.ref,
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
        help="Iteratively edit a Stage 1 image in a stateful loop (Stage 0 -> Stage 1 -> Stage 2 ...) with pixel-diff, audit/jury gates, rollback, and loop_sheet.jpg.",
    )
    p_ref.add_argument("--stage1", default=None, help="Initial Stage 1 image path (required when starting a new session).")
    p_ref.add_argument("--out-dir", required=True, help="Output directory for stage plates, session JSON, and loop_sheet.jpg.")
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
    p_ref.add_argument("--mask", default=None, help="Optional hard-mask PNG (white edits, black preserves) applied across stages.")
    p_ref.add_argument(
        "--sref",
        action="append",
        default=[],
        help="Weighted style reference as 'handle_or_dna_json::weight' (repeatable).",
    )
    p_ref.add_argument("--sref-mode", choices=["text", "hybrid"], default="text", help="SREF compilation mode (default: text).")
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
        choices=["leica-500t-noir", "hasselblad-portra-daylight", "arri-cooke-anamorphic", "pentax67-velvia-dusk", "deadpan-surreal-35mm"],
        default=None,
        help="Optional calibrated camera + lens + film stock + darkroom post-processing rig preset.",
    )
    p_ref.add_argument("--camera", default=None, help="Explicit camera body preserved across refine stages.")
    p_ref.add_argument("--lens", default=None, help="Explicit lens & aperture preserved across refine stages.")
    p_ref.add_argument("--stock", "--film-stock", dest="film_stock", default=None, help="Explicit film stock or sensor profile.")
    p_ref.add_argument(
        "--post",
        action="append",
        default=[],
        help="Explicit darkroom / DI post-processing technique applied across stages (repeatable).",
    )
    p_ref.add_argument("--palette", default=None, help="Optional comma-separated HEX pigment lock.")
    p_ref.add_argument("--aspect-ratio", default=None, help="Optional aspect ratio override (inferred from Stage 1 if omitted).")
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
        default="atelier-world",
        help="Post-stage audit preset (default: atelier-world).",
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
        help="Promptable Visual Perception via Nano Banana 3 lossless PNGs (normals, metric depth, or referring segmentation -> regions.json).",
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
        help="Apply deterministic photochemical 35mm/medium-format print finishing (optical softness, red-channel halation, S-curve, vignette, halide grain).",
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
    p_ff.add_argument("--vignette", type=float, default=None, help="Optional optical corner falloff override (0.0-0.8).")
    p_ff.add_argument("--softness", type=float, default=None, help="Optional optical acutance softening blend (0.0-0.6).")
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
        help="Adversarial optical finish, lighting motivation & surreal-integration critic returning PASS / REFINE_PATCH / RESHOOT_REQUIRED + actionable next_edit_patch.",
    )
    p_fa.add_argument("image", help="Rendered image path to audit.")
    p_fa.add_argument("--brief", default="", help="Optional original brief/intent to check prop-source and surreal coherence.")
    p_fa.add_argument("--min-score", type=int, default=4, help="Minimum score (1-5) required across all 4 axes to PASS (default: 4).")
    p_fa.add_argument("--backend", choices=["local", "gemini"], default="local", help="Audit backend (default: local).")
    p_fa.add_argument("--model", default="gemini-4-hydrogen", help="Gemini vision model when --backend gemini (default: gemini-4-hydrogen).")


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
    Command(("matte",), _add_matte, _run_matte),
    Command(("relief",), _add_relief, _run_relief),
    Command(("sandwich",), _add_sandwich, _run_sandwich),
    Command(("decompose",), _add_decompose, _run_decompose),
    Command(("svg-layer",), _add_svg_layer, _run_svg_layer),
    Command(("rebake",), _add_rebake, _run_rebake),
    Command(("taste",), _add_taste, _run_taste),
    Command(("jury",), _add_jury, _run_jury),
    Command(("dna",), _add_dna, _run_dna),
    Command(("shoot",), _add_shoot, _run_shoot),
    Command(("refine",), _add_refine, _run_refine),
    Command(("perceive",), _add_perceive, _run_perceive),
    Command(("film-finish",), _add_film_finish, _run_film_finish),
    Command(("finish-audit",), _add_finish_audit, _run_finish_audit),
)
