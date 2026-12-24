"""The ``aesthetics`` commands."""

from __future__ import annotations

import argparse
import contextlib
import io
from pathlib import Path
from typing import Any

from ..common import emit
from ..requirements import explain
from ._registry import Command

SUMMARY = "Find and reuse a visual style"


def _library(db_path: str | None, *, fill: bool = True) -> Any:
    """Open the style library. An empty one is first filled, offline, with the styles that ship with dstack.

    These are embedded locally, so do not ``fill`` a library that gets styles from another backend.
    """
    import dstack_aesthetics_db as ddb

    db = ddb.AestheticsDB(db_path)
    if fill and not db.has_table():
        import dstack_aesthetics_harvest as harvest

        with contextlib.redirect_stdout(io.StringIO()):
            harvest.build_universe(db_path=db.db_path, backend="local")
    return db


def _add_db(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--db", default=None, help="LanceDB path (default: $DSTACK_AESTHETICS_DB or ~/.dstack/aesthetics.lance)."
    )


def _add_embedder(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--backend",
        choices=("local", "siglip", "gemini"),
        default="local",
        help="How styles are compared: local by default, siglip downloads a model once, gemini calls Google.",
    )


def _add_distill(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--distill-model",
        default="gemini-4-helium",
        help="Gemini model that describes a picture, with --backend gemini.",
    )
    parser.add_argument(
        "--thinking-level",
        default="LOW",
        choices=("MINIMAL", "LOW", "MEDIUM", "HIGH", "NONE"),
        help="How much that model thinks before it answers.",
    )


def _parse_kv(items: list[str] | None) -> dict[str, str]:
    out: dict[str, str] = {}
    for raw in items or ():
        if "=" not in raw:
            raise ValueError(f"Expected KEY=VALUE for --set, got '{raw}'")
        k, v = raw.split("=", 1)
        out[k.strip()] = v.strip()
    return out


def _add_search(sub: Any) -> None:
    p = sub.add_parser(
        "aesthetics-search",
        help="Search visual styles and code recipes by words, color or image",
    )
    p.add_argument("query", nargs="?", default=None, help="Natural language style or compositional mechanism query.")
    _add_db(p)
    p.add_argument("--image", default=None, help="Reference image path for pure image_vec similarity search.")
    p.add_argument("--kind", default=None, help="Atom kind filter (blueprint, sref, optical_rig, palette, world).")
    p.add_argument("--family", default=None, help="Canonical aesthetic family filter.")
    p.add_argument("--collection", default=None, help="Collection namespace filter (e.g. public-cc0, personal).")
    p.add_argument(
        "--key",
        dest="key_luminance",
        choices=("low-key", "mid", "high-key"),
        default=None,
        help="Keep only dark, medium or bright styles.",
    )
    p.add_argument("--near-hex", default=None, help="Brand hex anchor for CIE Lab matching (e.g. #C84B31).")
    p.add_argument(
        "--harmony",
        choices=("none", "complementary", "split-complementary", "analogous"),
        default="none",
        help="With --near-hex, look for this harmony of the color instead of the color itself.",
    )
    p.add_argument(
        "--max-de", type=float, default=24.0, help="Largest color difference (Delta E) that --near-hex accepts."
    )
    p.add_argument("--avoid-hex", default=None, help="Comma-separated competitor hex colors to repel.")
    p.add_argument(
        "--min-avoid-de",
        type=float,
        default=22.0,
        help="Smallest color difference (Delta E) to every --avoid-hex color.",
    )
    p.add_argument("--away-from-image", default=None, help="Competitor image path to visually repel via image_vec.")
    p.add_argument(
        "--repel-ceiling",
        type=float,
        default=0.78,
        help="Drop styles at least this similar (0 to 1) to --away-from-image.",
    )
    p.add_argument("--visual-only", action="store_true", help="Restrict results to visual styles with thumbnails.")
    p.add_argument("--k", type=int, default=6, help="Number of styles to return.")
    p.add_argument("--no-anti-slop", action="store_true", help="Also return styles that failed the quality filter.")
    p.add_argument("--no-wildcard", action="store_true", help="Do not keep the last place for an unexpected style.")
    p.add_argument("--sheet", default=None, help="Optional JPEG path for contact sheet.")
    p.add_argument(
        "--craft-mode",
        choices=("all", "code", "hybrid", "optical"),
        default="all",
        help="Include executable pure-code failure-mode recipes ('code' works offline without LanceDB; default: all).",
    )
    _add_embedder(p)


def _run_search(args: argparse.Namespace) -> int | None:
    import dstack_aesthetics as da

    code_recipes = (
        da.match_code_craft_recipes(args.query, family=args.family, limit=max(1, min(args.k, 4)))
        if args.craft_mode in ("all", "code", "hybrid")
        else []
    )
    recipes_only = {"ok": True, "query": args.query, "family": args.family, "code_craft_recipes": code_recipes}
    if args.craft_mode == "code":
        return emit(recipes_only, gate=False)

    try:
        db = _library(args.db)
    except ImportError as exc:
        missing = explain(exc)
        if not missing or not code_recipes:
            raise
        # The recipes ship with the skill, so they still answer the question without the optional library.
        return emit({**recipes_only, "library": missing}, gate=False)

    res = db.search(
        args.query,
        image_path=args.image,
        kind=args.kind,
        family=args.family,
        collection=args.collection,
        key_luminance=args.key_luminance,
        near_hex=args.near_hex,
        harmony=args.harmony,
        max_de=args.max_de,
        avoid_hex=args.avoid_hex,
        min_avoid_de=args.min_avoid_de,
        away_from_image=args.away_from_image,
        repel_ceiling=args.repel_ceiling,
        require_visual=args.visual_only,
        k=args.k,
        anti_slop=not args.no_anti_slop,
        wildcard_slot=not args.no_wildcard,
        backend=args.backend,
        sheet_out=args.sheet,
    )
    if code_recipes:
        res["code_craft_recipes"] = code_recipes
    return emit(res, gate=False)


def _add_compile(sub: Any) -> None:
    p = sub.add_parser(
        "aesthetics-compile",
        help="Turn a style from the library into an image prompt",
    )
    p.add_argument("style_id", help="Style ID, as aesthetics-search prints it.")
    _add_db(p)
    p.add_argument("--set", dest="sets", action="append", help="Slot assignment KEY=VALUE (repeatable).")
    p.add_argument("--sref", dest="srefs", action="append", help="Orthogonal SREF ID or ID::weight (repeatable).")
    p.add_argument("--optical", default=None, help="Optional optical_rig style ID.")
    p.add_argument("--attach-refs", action="store_true", help="Attach base64 JPEG reference plates from LanceDB.")
    p.add_argument("--emit-nb3-payload", default=None, help="Write ready-to-POST Nano Banana 3 JSON payload to path.")
    p.add_argument("--aspect", default="3:4", help="Aspect ratio in the prompt payload.")
    p.add_argument("--size", default="2K", help="Image size in the prompt payload.")
    p.add_argument(
        "--thinking",
        default="HIGH",
        choices=("MINIMAL", "LOW", "MEDIUM", "HIGH"),
        help="Thinking level in the prompt payload.",
    )
    p.add_argument("--out", default=None, help="Optional path to save compiled metadata JSON.")


def _run_compile(args: argparse.Namespace) -> int | None:
    import json

    db = _library(args.db)
    res = db.compile_blueprint(
        args.style_id,
        slot_values=_parse_kv(args.sets),
        sref_specs=args.srefs,
        optical_id=args.optical,
        attach_refs=args.attach_refs,
        nb3_aspect_ratio=args.aspect,
        nb3_image_size=args.size,
        nb3_thinking_level=args.thinking,
        emit_nb3_payload=args.emit_nb3_payload,
    )
    if args.out:
        Path(args.out).write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    out = dict(res)
    if "nb3_payload" in out:
        out["nb3_payload_ready"] = True
        out.pop("nb3_payload", None)
    return emit(out, gate=False)


def _add_vote(sub: Any) -> None:
    p = sub.add_parser(
        "aesthetics-vote",
        help="Record which style won a comparison",
    )
    _add_db(p)
    p.add_argument("--winner", required=True, help="Winning style ID.")
    p.add_argument("--losers", required=True, help="Comma-separated losing style IDs.")
    p.add_argument("--k-factor", type=float, default=32.0, help="How far one vote moves the ratings (Elo K factor).")


def _run_vote(args: argparse.Namespace) -> int | None:
    db = _library(args.db)
    losers = [x.strip() for x in args.losers.split(",") if x.strip()]
    return emit(db.record_vote(args.winner, losers, k_factor=args.k_factor), gate=False)


def _add_verify(sub: Any) -> None:
    p = sub.add_parser(
        "aesthetics-verify",
        help="Test a style on two unrelated subjects",
    )
    p.add_argument("style_id", help="Style ID to transfer-verify.")
    _add_db(p)
    p.add_argument(
        "--probe", action="append", default=None, help="Custom probe subject (pass twice to override defaults)."
    )
    p.add_argument(
        "--model",
        default="gemini-3.1-flash-lite-image",
        help="Model that draws the two subjects, with --backend gemini.",
    )
    p.add_argument("--proof-sheet", default=None, help="Optional JPEG proof sheet path.")
    _add_embedder(p)


def _run_verify(args: argparse.Namespace) -> int | None:
    db = _library(args.db)
    res = db.verify_transfer(
        args.style_id,
        probes=args.probe,
        backend=args.backend,
        model=args.model,
        proof_sheet=args.proof_sheet,
    )
    return emit(res, gate=False)


def _add_inbox(sub: Any) -> None:
    p = sub.add_parser(
        "aesthetics-inbox",
        help="Add your own references and prompts to the library",
    )
    p.add_argument("inbox_dir", help="Folder containing personal prompts, bookmark JSON exports, or reference images.")
    _add_db(p)
    p.add_argument("--collection", default="personal", help="Collection to add the references to.")
    _add_distill(p)
    _add_embedder(p)


def _run_inbox(args: argparse.Namespace) -> int | None:
    db = _library(args.db, fill=args.backend == "local")
    res = db.ingest_inbox(
        args.inbox_dir,
        collection=args.collection,
        backend=args.backend,
        distill_model=args.distill_model,
        thinking_level=None if args.thinking_level == "NONE" else args.thinking_level,
    )
    return emit(res, gate=False)


def _add_harvest(sub: Any) -> None:
    p = sub.add_parser(
        "aesthetics-harvest",
        help="Add public-domain references to the library",
    )
    _add_db(p)
    p.add_argument(
        "--mode",
        choices=(
            "stream",
            "render-proofs",
            "redistill-helium",
            "auto-balance",
            "reembed-siglip",
            "subagent-pack",
            "subagent-commit",
        ),
        default="auto-balance",
        help="Fill the thinnest style families (default), stream every source, or run one maintenance step.",
    )
    _add_embedder(p)
    _add_distill(p)
    p.add_argument(
        "--proof-model",
        default="gemini-3.1-flash-lite-image",
        help="Model that draws missing samples, with --backend gemini.",
    )
    p.add_argument(
        "--chndm-design", type=int, default=35, help="Most pictures to take from the Cooper Hewitt design museum."
    )
    p.add_argument("--wellcome", type=int, default=35, help="Most pictures to take from the Wellcome Collection.")
    p.add_argument(
        "--loc-habs", type=int, default=30, help="Most pictures to take from the Library of Congress building surveys."
    )
    p.add_argument("--openverse", type=int, default=30, help="Most pictures to take from Openverse.")
    p.add_argument("--crello", type=int, default=150, help="Most pictures to take from the Crello design layouts.")
    p.add_argument("--cma", type=int, default=80, help="Most pictures to take from the Cleveland Museum of Art.")
    p.add_argument("--nga", type=int, default=80, help="Most pictures to take from the National Gallery of Art.")
    p.add_argument("--wave-dir", default=None, help="Directory for subagent-pack output or subagent-commit input.")
    p.add_argument("--target-plates", type=int, default=256, help="Pictures that subagent-pack collects.")
    p.add_argument("--proof-limit", type=int, default=60, help="Most missing samples to draw.")
    p.add_argument("--redistill-limit", type=int, default=60, help="Most styles that redistill-helium describes again.")
    p.add_argument("--families", default=None, help="Comma-separated style families for render-proofs.")
    p.add_argument("--target-per-family", type=int, default=30, help="Pictures that auto-balance wants in each family.")
    p.add_argument("--gap-per-source", type=int, default=30, help="Most pictures auto-balance takes from one source.")
    p.add_argument("--wave", type=int, default=0, help="Raise by one for each run to get different pictures.")
    p.add_argument("--workers", type=int, default=10, help="Downloads that run at the same time.")
    p.add_argument("--report-out", default=None, help="Write the full report to this JSON file.")


def _run_harvest(args: argparse.Namespace) -> int | None:
    if args.mode in ("reembed-siglip", "subagent-pack", "subagent-commit"):
        import dstack_aesthetics_subagent as subagent

        if args.mode == "reembed-siglip":
            return emit(subagent.reembed_db_siglip2(db_path=_library(args.db).db_path), gate=False)
        if not args.wave_dir:
            raise ValueError(f"aesthetics-harvest --mode {args.mode} requires --wave-dir <dir>.")
        _library(args.db, fill=False).require_comparable("siglip")
        if args.mode == "subagent-pack":
            res = subagent.pack_subagent_wave(
                out_dir=args.wave_dir,
                db_path=args.db,
                target_plates=args.target_plates,
                crello_limit=args.crello,
                chndm_design_limit=args.chndm_design,
                wellcome_limit=args.wellcome,
                cma_limit=args.cma,
                nga_limit=args.nga,
                wave=args.wave,
                workers=args.workers,
            )
            return emit(res, gate=False)
        return emit(subagent.commit_subagent_wave(wave_dir=args.wave_dir, db_path=args.db), gate=False)

    import dstack_aesthetics_bulk as bulk

    _library(args.db, fill=args.backend == "local").require_comparable(args.backend)
    tl = None if args.thinking_level == "NONE" else args.thinking_level
    if args.mode == "render-proofs":
        fams = [x.strip() for x in args.families.split(",") if x.strip()] if args.families else None
        res = bulk.render_missing_proofs(
            db_path=args.db,
            limit=args.proof_limit,
            families=fams,
            proof_model=args.proof_model,
            backend=args.backend,
            workers=args.workers,
            report_out=args.report_out,
        )
    elif args.mode == "redistill-helium":
        res = bulk.redistill_with_helium(
            db_path=args.db,
            limit=args.redistill_limit,
            distill_model=args.distill_model,
            thinking_level=tl,
            backend=args.backend,
            workers=args.workers,
            report_out=args.report_out,
        )
    elif args.mode == "auto-balance":
        res = bulk.run_auto_balance(
            db_path=args.db,
            target_visual_per_family=args.target_per_family,
            proof_limit=args.proof_limit,
            gap_stream_per_source=args.gap_per_source,
            wave=args.wave,
            backend=args.backend,
            distill_model=args.distill_model,
            thinking_level=tl,
            proof_model=args.proof_model,
            workers=args.workers,
            report_out=args.report_out,
        )
    else:
        res = bulk.run_bulk_visual_stream(
            db_path=args.db,
            backend=args.backend,
            distill_model=args.distill_model,
            thinking_level=tl,
            smithsonian_units=(),
            cma_limit=0,
            nga_limit=0,
            chndm_design_limit=args.chndm_design,
            wellcome_limit=args.wellcome,
            loc_habs_limit=args.loc_habs,
            openverse_limit=args.openverse,
            wave=args.wave,
            workers=args.workers,
            report_out=args.report_out,
        )
    return emit(res, gate=False)


def _add_atlas(sub: Any) -> None:
    p = sub.add_parser(
        "aesthetics-atlas",
        help="Export the library as an interactive map",
    )
    _add_db(p)
    p.add_argument("--out", required=True, help="Output self-contained HTML file path.")
    p.add_argument("--title", default="dstack AestheticsDB — 2D Visual Taste-Space Atlas", help="Title of the page.")
    p.add_argument("--max-items", type=int, default=2000, help="Most styles to show.")
    p.add_argument("--thumb-dim", type=int, default=128, help="Thumbnail size in pixels.")


def _run_atlas(args: argparse.Namespace) -> int | None:
    import dstack_aesthetics_atlas as atlas

    res = atlas.build_taste_atlas(
        db_path=_library(args.db).db_path,
        out_html=args.out,
        title=args.title,
        max_items=args.max_items,
        thumb_dim=args.thumb_dim,
    )
    return emit(res, gate=False)


# Offline-safe mirror of commercially clean open visual sources so aesthetics-sources works even without LanceDB installed.
_OFFLINE_SOURCE_REGISTRY: dict[str, dict[str, Any]] = {
    "smithsonian-chndm": {
        "title": "Smithsonian Cooper Hewitt National Design Museum",
        "license": "CC0 1.0 (Smithsonian Open Access)",
        "commercial_safe": True,
        "estimated_pool": 57000,
    },
    "smithsonian-chndm-design": {
        "title": "Smithsonian Cooper Hewitt Graphic, Poster, Packaging & Product Design",
        "license": "CC0 1.0 (Smithsonian Open Access)",
        "commercial_safe": True,
        "estimated_pool": 18000,
    },
    "smithsonian-saam": {
        "title": "Smithsonian American Art Museum",
        "license": "CC0 1.0 (Smithsonian Open Access)",
        "commercial_safe": True,
        "estimated_pool": 28000,
    },
    "smithsonian-fsg": {
        "title": "Smithsonian National Museum of Asian Art",
        "license": "CC0 1.0 (Smithsonian Open Access)",
        "commercial_safe": True,
        "estimated_pool": 40000,
    },
    "smithsonian-nasm": {
        "title": "Smithsonian National Air and Space Museum",
        "license": "CC0 1.0 (Smithsonian Open Access)",
        "commercial_safe": True,
        "estimated_pool": 12000,
    },
    "smithsonian-nmah": {
        "title": "Smithsonian National Museum of American History",
        "license": "CC0 1.0 (Smithsonian Open Access)",
        "commercial_safe": True,
        "estimated_pool": 100000,
    },
    "cma-cc0": {
        "title": "Cleveland Museum of Art Open Access",
        "license": "CC0 1.0 (Cleveland Museum of Art)",
        "commercial_safe": True,
        "estimated_pool": 41907,
    },
    "nga-cc0": {
        "title": "National Gallery of Art Open Data",
        "license": "CC0 1.0 (National Gallery of Art)",
        "commercial_safe": True,
        "estimated_pool": 130000,
    },
    "wellcome-cc0": {
        "title": "Wellcome Collection Open Access (Scientific, Botanical & Poster Plates)",
        "license": "CC0 1.0 / Public Domain Mark (Wellcome Collection)",
        "commercial_safe": True,
        "estimated_pool": 120000,
    },
    "loc-habs": {
        "title": "Library of Congress HABS/HAER Architectural Drawings & Photography",
        "license": "Public Domain (US Government / Library of Congress)",
        "commercial_safe": True,
        "estimated_pool": 45000,
    },
    "openverse-cc0": {
        "title": "Openverse CC0 & Public Domain Mark Contemporary Visual Archive",
        "license": "CC0 1.0 / Public Domain Mark (Openverse)",
        "commercial_safe": True,
        "estimated_pool": 250000,
    },
    "hf-crello": {
        "title": "Hugging Face cyberagent/crello Graphic Design Layouts",
        "license": "CDLA-Permissive-2.0 (cyberagent/crello)",
        "commercial_safe": True,
        "estimated_pool": 19000,
    },
    "hf-poster100k": {
        "title": "Hugging Face PosterCraft/Poster100K (NC Research Opt-In)",
        "license": "CC-BY-NC-SA-4.0 (PosterCraft/Poster100K)",
        "commercial_safe": False,
        "estimated_pool": 100000,
    },
}


def _add_sources(sub: Any) -> None:
    p = sub.add_parser(
        "aesthetics-sources",
        help="List the public sources that the library can draw from",
    )
    _add_db(p)
    p.add_argument("--stats", action="store_true", help="Include live AestheticsDB stats when DB exists.")


def _run_sources(args: argparse.Namespace) -> int | None:
    try:
        import dstack_aesthetics_bulk as bulk

        sources = bulk.BULK_SOURCE_REGISTRY
    except Exception:
        sources = _OFFLINE_SOURCE_REGISTRY

    commercial_clean = {k: v for k, v in sources.items() if v.get("commercial_safe")}
    out: dict[str, Any] = {
        "ok": True,
        "commercial_clean_sources": len(commercial_clean),
        "total_estimated_cc0_pd_pool": sum(int(v.get("estimated_pool", 0)) for v in commercial_clean.values()),
        "sources": sources,
    }
    if args.stats:
        import dstack_aesthetics_db as ddb

        db = ddb.AestheticsDB(args.db)
        out["db_stats"] = db.stats() if db.has_table() else {"initialized": False, "db_path": str(db.db_path)}
    return emit(out, gate=False)


def _add_sync(sub: Any) -> None:
    p = sub.add_parser(
        "aesthetics-sync",
        help="Download, export or publish the style library",
    )
    p.add_argument("action", choices=("export", "pull", "publish", "verify-remote"), help="Open storage sync action.")
    _add_db(p)
    p.add_argument("--out-dir", default=None, help="Output bundle directory for `export`.")
    p.add_argument("--bundle-dir", default=None, help="Input bundle directory for `publish`.")
    p.add_argument(
        "--url",
        default=None,
        help="Public HTTPS Parquet/tarball URL, base URL, or local path for `pull`/`verify-remote`.",
    )
    p.add_argument(
        "--target",
        choices=("git-repo", "github-release", "hf"),
        default="git-repo",
        help="Open hosting target for `publish`.",
    )
    p.add_argument(
        "--host-kind", choices=("git-repo", "release"), default="git-repo", help="URL layout for `export` manifest."
    )
    p.add_argument(
        "--repo",
        default="vamsiramakrishnan/dstack-aesthetics-corpus",
        help="Open-data GitHub repo or Hugging Face dataset repo.",
    )
    p.add_argument("--branch", default="main", help="Git branch for git-repo hosting.")
    p.add_argument(
        "--tag",
        default=None,
        help="Release tag (optional for pull; defaults to aesthetics-corpus-v1 for export/release).",
    )
    p.add_argument(
        "--mode", choices=("parquet", "lite", "lance-tar"), default="parquet", help="Download mode for `pull`."
    )
    p.add_argument(
        "--merge", action="store_true", help="Merge pulled styles into existing DB (preserves personal styles)."
    )
    p.add_argument(
        "--include-personal", action="store_true", help="Include personal/private collection rows on `export`."
    )
    p.add_argument("--no-verify-sha256", action="store_true", help="Skip the checksum of a `pull`.")
    p.add_argument("--no-atlas", action="store_true", help="Leave the interactive map out of an `export`.")
    p.add_argument("--no-lance-tar", action="store_true", help="Leave the LanceDB archive out of an `export`.")
    p.add_argument("--no-pages", action="store_true", help="Do not turn on GitHub Pages with `publish`.")
    p.add_argument("--title", default=None, help="Commit message or release title for `publish`.")
    p.add_argument("--private", action="store_true", help="Make a Hugging Face dataset private.")


def _run_sync(args: argparse.Namespace) -> int | None:
    import dstack_aesthetics_sync as sync

    if args.action == "export":
        if not args.out_dir:
            raise ValueError("aesthetics-sync export requires --out-dir <dir>.")
        res = sync.export_corpus_bundle(
            db_path=_library(args.db).db_path,
            out_dir=args.out_dir,
            github_repo=args.repo,
            release_tag=args.tag or sync.DEFAULT_RELEASE_TAG,
            host_kind=args.host_kind,
            branch=args.branch,
            include_personal=args.include_personal,
            include_atlas=not args.no_atlas,
            include_lance_tar=not args.no_lance_tar,
        )
    elif args.action == "pull":
        res = sync.pull_corpus(
            db_path=args.db,
            url=args.url,
            github_repo=args.repo,
            branch=args.branch,
            release_tag=args.tag,
            mode=args.mode,
            verify_sha256=not args.no_verify_sha256,
            merge=args.merge,
        )
    elif args.action == "publish":
        bdir = args.bundle_dir or args.out_dir
        if not bdir:
            raise ValueError("aesthetics-sync publish requires --bundle-dir <dir>.")
        if args.target == "git-repo":
            res = sync.publish_git_repo(
                bdir,
                repo=args.repo,
                branch=args.branch,
                commit_message=args.title,
                enable_pages=not args.no_pages,
            )
        elif args.target == "github-release":
            res = sync.publish_github_release(
                bdir,
                github_repo=args.repo,
                release_tag=args.tag or sync.DEFAULT_RELEASE_TAG,
                title=args.title,
            )
        else:
            res = sync.publish_huggingface_dataset(bdir, hf_repo=args.repo, private=args.private)
    elif args.action == "verify-remote":
        if not args.url:
            raise ValueError("aesthetics-sync verify-remote requires --url <parquet_url>.")
        res = sync.verify_remote_parquet(args.url)
    else:
        raise ValueError(f"Unknown aesthetics-sync action: {args.action}")
    return emit(res, gate=False)


COMMANDS: tuple[Command, ...] = (
    Command(("aesthetics-search",), _add_search, _run_search, 'aesthetics-search "risograph poster"'),
    Command(
        ("aesthetics-compile",),
        _add_compile,
        _run_compile,
        "aesthetics-compile print/two-ink-risograph-overprint",
        ("library",),
    ),
    Command(
        ("aesthetics-vote",),
        _add_vote,
        _run_vote,
        "aesthetics-vote --winner print/two-ink-risograph-overprint --losers print/wpa-flat-silkscreen-poster",
        ("library",),
    ),
    Command(
        ("aesthetics-verify",),
        _add_verify,
        _run_verify,
        "aesthetics-verify print/two-ink-risograph-overprint --proof-sheet proof.jpg",
        ("library",),
        stand_in=True,
    ),
    Command(("aesthetics-inbox",), _add_inbox, _run_inbox, "aesthetics-inbox my-references", ("library",)),
    Command(
        ("aesthetics-harvest",),
        _add_harvest,
        _run_harvest,
        "aesthetics-harvest --mode stream --wellcome 20",
        ("library",),
    ),
    Command(("aesthetics-atlas",), _add_atlas, _run_atlas, "aesthetics-atlas --out atlas.html", ("library",)),
    Command(("aesthetics-sources",), _add_sources, _run_sources, "aesthetics-sources"),
    Command(("aesthetics-sync",), _add_sync, _run_sync, "aesthetics-sync export --out-dir styles", ("library",)),
)
