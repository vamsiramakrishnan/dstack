#!/usr/bin/env python3
"""Open Public Storage Export, Pull, Publish & Remote Verification for AestheticsDB.

Packages ``~/.dstack/aesthetics.lance`` into open, commercially clean, zero-lock-in
distribution artifacts with SHA-256 integrity manifests:
  1. ``aesthetics-corpus.parquet``      — Full ZSTD Apache Parquet (vectors + WebP thumbs + prompts)
  2. ``aesthetics-corpus-lite.parquet`` — Compact ZSTD Parquet without WebP blobs (fast SQL/vector)
  3. ``aesthetics-lance.tar.gz``        — Pre-indexed, MVCC-compacted LanceDB snapshot
  4. ``aesthetics-atlas.html``          — Self-contained interactive 2D Visual Taste-Space Atlas
  5. ``manifest.json``                  — Provenance audit, stats, SHA-256 checksums, direct URLs
  6. ``README.md``                      — Open Dataset Card (Hugging Face + GitHub Release compatible)

Supports free public open hosting on:
  - **GitHub Open-Data Repo + GitHub Pages** (free CDN on ``raw.githubusercontent.com`` + live interactive 2D Taste-Space Atlas)
  - **GitHub Releases** (free, unlimited CDN bandwidth, up to 2 GB/asset, direct DuckDB HTTPS Parquet queries)
  - **Hugging Face Hub Datasets** (free 300 GB+ public storage + built-in Dataset Viewer, via ``HF_TOKEN``)
  - **Any public HTTPS / S3 / R2 / local path** for vendor-agnostic ``pull`` hydration.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import dstack_aesthetics_atlas as atlas  # noqa: E402
import dstack_aesthetics_db as ddb  # noqa: E402

DEFAULT_CORPUS_REPO = "vamsiramakrishnan/dstack-aesthetics-corpus"
DEFAULT_CORPUS_BRANCH = "main"
DEFAULT_GITHUB_REPO = "vamsiramakrishnan/dstack"
DEFAULT_RELEASE_TAG = "aesthetics-corpus-v1"
UA = {"User-Agent": "dstack-aesthetics-sync/1.0 (https://github.com/vamsiramakrishnan/dstack)"}

_FORBIDDEN_PUBLIC_LICENSE_TOKENS = ("-nc-", "non-commercial", "noncommercial", "personal reference")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(1 << 20)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _is_public_commercial_clean(row: dict[str, Any]) -> bool:
    col = str(row.get("collection") or "public-cc0").lower()
    if col in ("personal", "private"):
        return False
    lic = str(row.get("license") or "").lower()
    return not any(tok in lic for tok in _FORBIDDEN_PUBLIC_LICENSE_TOKENS)


def _download_bytes(url: str, dest: Path, *, timeout: int = 120) -> int:
    if url.startswith("file://"):
        src = Path(url[len("file://") :])
        shutil.copy2(src, dest)
        return dest.stat().st_size
    p = Path(url)
    if p.is_file():
        shutil.copy2(p, dest)
        return dest.stat().st_size
    req = urllib.request.Request(url, headers=UA)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    total = 0
    with urllib.request.urlopen(req, timeout=timeout) as resp, tmp.open("wb") as fh:
        while True:
            chunk = resp.read(1 << 18)
            if not chunk:
                break
            fh.write(chunk)
            total += len(chunk)
    tmp.replace(dest)
    return total


def _build_dataset_card(manifest: dict[str, Any]) -> str:
    tag = manifest["release_tag"]
    base_url = manifest["release_base_url"]
    pages_url = manifest.get("pages_atlas_url") or f"{base_url}/aesthetics-atlas.html"
    full_pq = f"{base_url}/aesthetics-corpus.parquet"
    lite_pq = f"{base_url}/aesthetics-corpus-lite.parquet"
    atlas_url = f"{base_url}/aesthetics-atlas.html"

    fam_rows = "\n".join(
        f"| `{fam}` | {manifest['by_family'].get(fam, 0)} | {manifest['visual_by_family'].get(fam, 0)} |"
        for fam in sorted(manifest["by_family"].keys(), key=lambda f: -manifest["by_family"][f])
    )
    lic_rows = "\n".join(
        f"| {lic} | {cnt} |" for lic, cnt in manifest["by_license"].items()
    )
    file_rows = "\n".join(
        f"| `{name}` | {info['mb']:.2f} MB | `{info['sha256'][:16]}...` |"
        for name, info in manifest["files"].items()
    )

    n_styles = int(manifest.get("total_styles") or 0)
    if n_styles < 1000:
        size_cat = "n<1K"
    elif n_styles < 10000:
        size_cat = "1K<n<10K"
    elif n_styles < 100000:
        size_cat = "10K<n<100K"
    else:
        size_cat = "100K<n<1M"

    hf_repo = manifest.get("hf_repo") or "vamsiramakrishnan/dstack-aesthetics-cc0"
    embed_stack = manifest.get("embed_model") or "google/siglip2-b16-224 (768-d open-weights two-tower)"
    has_hf_shards = bool(manifest.get("hf_viewer_shards"))
    default_cfg_path = "data/train-*.parquet" if has_hf_shards else "aesthetics-corpus.parquet"

    return f"""---
license: cc0-1.0
task_categories:
  - image-to-text
  - text-to-image
  - zero-shot-image-classification
tags:
  - aesthetics
  - design
  - art-direction
  - lancedb
  - parquet
  - siglip2
  - multimodal
  - cc0
  - dstack
pretty_name: dstack Open Multimodal Aesthetics Corpus ({tag})
size_categories:
  - {size_cat}
configs:
  - config_name: default
    default: true
    data_files:
      - split: train
        path: {default_cfg_path}
  - config_name: lancedb_full
    data_files:
      - split: train
        path: aesthetics-corpus.parquet
  - config_name: lite
    data_files:
      - split: train
        path: aesthetics-corpus-lite.parquet
---

# dstack Open Multimodal Aesthetics Corpus (`{tag}`)

A **100% commercially clean (CC0 / Public Domain / MIT / CDLA-Permissive-2.0)** multimodal aesthetics universe for art-direction agents, visual essays, and Nano Banana 3 shoots.

- **Total verified styles:** `{manifest['total_styles']}`
- **Visual plates (`image_vec` + 320px WebP thumbnails):** `{manifest['visual_styles']}`
- **Mean quality / craft / anti-slop:** `Q = {manifest['mean_quality_score']:.3f}` · `craft = {manifest['mean_craft_score']:.2f}/4` · `p_slop = {manifest['mean_p_slop']:.3f}`
- **Embedding diversity:** `sample60 Vendi = {manifest['sample60_vendi_score']:.2f}` · `family entropy = {manifest['family_entropy_bits']:.2f} bits`
- **Unified open vector space:** `{embed_stack}` (strictly separated 768-d `text_vec` and `image_vec` columns, zero API lock-in)
- **Interactive 2D Visual Taste-Space Atlas:** [{pages_url}]({pages_url})

## Instant Hydration (1 Command)

```bash
python3 skills/dstack/scripts/dstack_cli.py aesthetics-sync pull
python3 skills/dstack/scripts/dstack_cli.py aesthetics-search "architectural brutalist poster" --backend siglip --k 6
```

Or pull the pre-indexed LanceDB snapshot directly (0 index build time):

```bash
python3 skills/dstack/scripts/dstack_cli.py aesthetics-sync pull --mode lance-tar
```

## Zero-Download Remote SQL via DuckDB

Query the open Apache Parquet corpus directly over HTTPS or Hugging Face Hub without downloading the full database:

```sql
INSTALL httpfs; LOAD httpfs;
SELECT id, title, predicted_family, ROUND(craft_score, 2) AS craft, primary_hex
FROM read_parquet('{lite_pq}')
WHERE p_slop <= 0.10 AND craft_score >= 3.4
ORDER BY quality_score DESC
LIMIT 15;
```

Or via Hugging Face Datasets Python / `hf://`:

```python
from datasets import load_dataset
ds = load_dataset("{hf_repo}", split="train")
```

Direct artifact links:
- Full Parquet (with 320px WebP thumbnails & 768-d SigLIP 2 vectors): `{full_pq}`
- Lite Parquet (768-d SigLIP 2 vectors + metadata only): `{lite_pq}`
- Interactive 2D Taste-Space Atlas (Live Web): `{pages_url}`
- Standalone Atlas HTML download: `{atlas_url}`

## Family Distribution

| Family | Total Styles | Visual Plates |
|---|---:|---:|
{fam_rows}

## License Provenance (100% Commercially Clean)

| License | Styles |
|---|---:|
{lic_rows}

## Release Artifacts & SHA-256 Checksums

| File | Size | SHA-256 (prefix) |
|---|---:|---|
{file_rows}
"""


def export_corpus_bundle(
    *,
    db_path: str | Path | None = None,
    out_dir: str | Path,
    github_repo: str = DEFAULT_CORPUS_REPO,
    release_tag: str = DEFAULT_RELEASE_TAG,
    host_kind: str = "git-repo",
    branch: str = DEFAULT_CORPUS_BRANCH,
    include_personal: bool = False,
    include_atlas: bool = True,
    include_lance_tar: bool = True,
    atlas_thumb_dim: int = 104,
) -> dict[str, Any]:
    """Export AestheticsDB into open Parquet, Lite Parquet, compacted LanceDB tarball, 2D Atlas, README & manifest."""
    db = ddb.AestheticsDB(db_path)
    tbl = db.open_table()
    n_raw = tbl.count_rows()
    if n_raw <= 0:
        raise ValueError(f"AestheticsDB at {db.db_path} has 0 rows to export.")

    out = Path(out_dir).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)

    full_arrow: pa.Table = tbl.to_arrow()
    rows = full_arrow.to_pylist()
    if include_personal:
        clean_rows = rows
        excluded_count = 0
    else:
        clean_rows = [r for r in rows if _is_public_commercial_clean(r)]
        excluded_count = len(rows) - len(clean_rows)

    if not clean_rows:
        raise ValueError("No commercially clean public styles available to export.")

    schema = ddb.build_arrow_schema(db.dim)
    # Build clean Arrow table strictly conforming to canonical schema
    clean_table = pa.Table.from_pylist(clean_rows, schema=schema)

    # 1. Full ZSTD Apache Parquet (with 768-d text_vec, image_vec, and thumb_webp)
    full_pq_path = out / "aesthetics-corpus.parquet"
    pq.write_table(clean_table, full_pq_path, compression="zstd", compression_level=6)

    # 2. Lite ZSTD Apache Parquet (vectors + metadata, no binary thumb_webp)
    lite_cols = [name for name in clean_table.column_names if name != "thumb_webp"]
    lite_table = clean_table.select(lite_cols)
    lite_pq_path = out / "aesthetics-corpus-lite.parquet"
    pq.write_table(lite_table, lite_pq_path, compression="zstd", compression_level=6)

    # 2b. Hugging Face Dataset Viewer sharded Parquet (native HF Image preview column + clean metadata + vectors)
    hf_data_dir = out / "data"
    hf_data_dir.mkdir(parents=True, exist_ok=True)
    # Clean any stale shards from previous exports into the same directory
    for stale in hf_data_dir.glob("train-*.parquet"):
        stale.unlink()
    hf_shard_rows = 2000
    n_shards = max(1, (len(clean_rows) + hf_shard_rows - 1) // hf_shard_rows)
    hf_image_type = pa.struct([pa.field("bytes", pa.binary()), pa.field("path", pa.string())])
    hf_schema = pa.schema(
        [
            pa.field("image", hf_image_type),
            pa.field("id", pa.string()),
            pa.field("kind", pa.string()),
            pa.field("title", pa.string()),
            pa.field("summary", pa.string()),
            pa.field("predicted_family", pa.string()),
            pa.field("source", pa.string()),
            pa.field("license", pa.string()),
            pa.field("primary_hex", pa.string()),
            pa.field("key_luminance", pa.string()),
            pa.field("craft_score", pa.float32()),
            pa.field("quality_score", pa.float32()),
            pa.field("p_slop", pa.float32()),
            pa.field("prompt_text", pa.string()),
            pa.field("text_sref_json", pa.string()),
            pa.field("invariants_json", pa.string()),
            pa.field("anti_slop_json", pa.string()),
            pa.field("palette_hexes_json", pa.string()),
            pa.field("source_url", pa.string()),
            pa.field("has_image_vec", pa.bool_()),
            pa.field("text_vec", pa.list_(pa.float32(), db.dim)),
            pa.field("image_vec", pa.list_(pa.float32(), db.dim)),
        ],
        metadata={
            b"huggingface": json.dumps(
                {
                    "info": {
                        "features": {
                            "image": {"_type": "Image"},
                            "id": {"dtype": "string", "_type": "Value"},
                            "kind": {"dtype": "string", "_type": "Value"},
                            "title": {"dtype": "string", "_type": "Value"},
                            "summary": {"dtype": "string", "_type": "Value"},
                            "predicted_family": {"dtype": "string", "_type": "Value"},
                            "source": {"dtype": "string", "_type": "Value"},
                            "license": {"dtype": "string", "_type": "Value"},
                            "primary_hex": {"dtype": "string", "_type": "Value"},
                            "key_luminance": {"dtype": "string", "_type": "Value"},
                            "craft_score": {"dtype": "float32", "_type": "Value"},
                            "quality_score": {"dtype": "float32", "_type": "Value"},
                            "p_slop": {"dtype": "float32", "_type": "Value"},
                            "prompt_text": {"dtype": "string", "_type": "Value"},
                            "text_sref_json": {"dtype": "string", "_type": "Value"},
                            "invariants_json": {"dtype": "string", "_type": "Value"},
                            "anti_slop_json": {"dtype": "string", "_type": "Value"},
                            "palette_hexes_json": {"dtype": "string", "_type": "Value"},
                            "source_url": {"dtype": "string", "_type": "Value"},
                            "has_image_vec": {"dtype": "bool", "_type": "Value"},
                            "text_vec": {"feature": {"dtype": "float32", "_type": "Value"}, "length": db.dim, "_type": "Sequence"},
                            "image_vec": {"feature": {"dtype": "float32", "_type": "Value"}, "length": db.dim, "_type": "Sequence"},
                        }
                    }
                }
            ).encode("utf-8")
        },
    )
    hf_viewer_shards: list[str] = []
    for s_i in range(n_shards):
        chunk = clean_rows[s_i * hf_shard_rows : (s_i + 1) * hf_shard_rows]
        hf_chunk = []
        for r in chunk:
            tb = r.get("thumb_webp")
            has_tb = bool(tb and len(tb) > 20)
            img_cell = (
                {"bytes": bytes(tb), "path": f"{str(r['id']).replace('/', '__')}.webp"}
                if has_tb
                else None
            )
            hf_chunk.append({
                "image": img_cell,
                "id": r["id"],
                "kind": r["kind"],
                "title": r["title"],
                "summary": r["summary"],
                "predicted_family": r["predicted_family"],
                "source": r["source"],
                "license": r["license"],
                "primary_hex": r["primary_hex"],
                "key_luminance": r["key_luminance"],
                "craft_score": r["craft_score"],
                "quality_score": r["quality_score"],
                "p_slop": r["p_slop"],
                "prompt_text": r["prompt_text"],
                "text_sref_json": r["text_sref_json"],
                "invariants_json": r["invariants_json"],
                "anti_slop_json": r["anti_slop_json"],
                "palette_hexes_json": r["palette_hexes_json"],
                "source_url": r["source_url"],
                "has_image_vec": r["has_image_vec"],
                "text_vec": r["text_vec"],
                "image_vec": r["image_vec"],
            })
        shard_rel = f"data/train-{s_i:05d}-of-{n_shards:05d}.parquet"
        pq.write_table(
            pa.Table.from_pylist(hf_chunk, schema=hf_schema),
            out / shard_rel,
            compression="zstd",
            compression_level=6,
        )
        hf_viewer_shards.append(shard_rel)

    # 3. Clean compacted LanceDB snapshot (built in temp dir so zero personal rows / zero old MVCC versions leak!)
    lance_tar_path = out / "aesthetics-lance.tar.gz"
    atlas_html_path = out / "aesthetics-atlas.html"

    with tempfile.TemporaryDirectory() as td:
        clean_lance_dir = Path(td) / "aesthetics.lance"
        clean_db = ddb.AestheticsDB(clean_lance_dir, dim=db.dim)
        # Write Arrow table directly to LanceDB preserving exact schema & binary blobs
        ctbl = clean_db.db.create_table(ddb.TABLE_NAME, data=clean_table, schema=schema, mode="overwrite")
        clean_db._build_fts_index(ctbl)
        clean_db.ensure_indexes(compact=True, prune_old_versions=True)
        clean_stats = clean_db.stats()

        if include_lance_tar:
            with tarfile.open(lance_tar_path, "w:gz", compresslevel=6) as tf:
                tf.add(clean_lance_dir, arcname="aesthetics.lance")

        if include_atlas:
            atlas.build_taste_atlas(
                db_path=clean_lance_dir,
                out_html=atlas_html_path,
                title=f"dstack Open Aesthetics Corpus ({release_tag}) — 2D Taste-Space Atlas",
                max_items=max(2500, len(clean_rows)),
                thumb_dim=atlas_thumb_dim,
            )

    if host_kind == "release":
        release_base_url = f"https://github.com/{github_repo}/releases/download/{release_tag}"
        pages_atlas_url = f"{release_base_url}/aesthetics-atlas.html"
    else:
        release_base_url = f"https://raw.githubusercontent.com/{github_repo}/{branch}"
        owner, rname = github_repo.split("/", 1) if "/" in github_repo else ("vamsiramakrishnan", github_repo)
        pages_atlas_url = f"https://{owner}.github.io/{rname}/"

    artifact_paths = [full_pq_path, lite_pq_path]
    if include_lance_tar and lance_tar_path.is_file():
        artifact_paths.append(lance_tar_path)
    if include_atlas and atlas_html_path.is_file():
        artifact_paths.append(atlas_html_path)

    files_meta: dict[str, dict[str, Any]] = {}
    for apath in artifact_paths:
        sz = apath.stat().st_size
        files_meta[apath.name] = {
            "bytes": sz,
            "mb": round(sz / (1024 * 1024), 2),
            "sha256": sha256_file(apath),
            "url": f"{release_base_url}/{apath.name}",
        }

    manifest: dict[str, Any] = {
        "ok": True,
        "schema_version": 3,
        "embed_dim": db.dim,
        "embed_model": "google/siglip2-b16-224 (768-d open-weights two-tower)",
        "host_kind": host_kind,
        "github_repo": github_repo,
        "branch": branch,
        "release_tag": release_tag,
        "release_base_url": release_base_url,
        "pages_atlas_url": pages_atlas_url,
        "hf_viewer_shards": hf_viewer_shards,
        "created_at_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "commercial_clean_verified": not include_personal,
        "excluded_private_or_nc_rows": excluded_count,
        "total_styles": clean_stats["total_styles"],
        "visual_styles": clean_stats["with_image_vec_and_thumb"],
        "verified_transfer_count": clean_stats["verified_transfer_count"],
        "mean_transfer_fidelity": clean_stats["mean_transfer_fidelity"],
        "family_entropy_bits": clean_stats["family_entropy_bits"],
        "sample60_vendi_score": clean_stats["sample60_vendi_score"],
        "mean_quality_score": clean_stats["mean_quality_score"],
        "mean_craft_score": clean_stats["mean_craft_score"],
        "mean_p_slop": clean_stats["mean_p_slop"],
        "by_kind": clean_stats["by_kind"],
        "by_family": clean_stats["by_family"],
        "visual_by_family": clean_stats["visual_by_family"],
        "by_source": clean_stats["by_source"],
        "by_license": clean_stats["by_license"],
        "files": files_meta,
    }

    readme_path = out / "README.md"
    readme_path.write_text(_build_dataset_card(manifest), encoding="utf-8")

    manifest_path = out / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    return {
        "ok": True,
        "out_dir": str(out),
        "manifest_path": str(manifest_path),
        "readme_path": str(readme_path),
        "total_styles": manifest["total_styles"],
        "visual_styles": manifest["visual_styles"],
        "excluded_private_or_nc_rows": excluded_count,
        "files": files_meta,
    }


def _safe_extract_tar(tar_path: Path, dest_dir: Path) -> None:
    """Safely extract tar archive while preventing path-traversal entries."""
    dest_resolved = dest_dir.resolve()
    with tarfile.open(tar_path, "r:*") as tf:
        for member in tf.getmembers():
            target = (dest_resolved / member.name).resolve()
            if not str(target).startswith(str(dest_resolved)):
                raise ValueError(f"Unsafe tar member path: {member.name}")
        try:
            tf.extractall(dest_resolved, filter="data")
        except TypeError:
            tf.extractall(dest_resolved)


# The styles that every new library starts with. They can always be made again.
_STARTER_SOURCES = {
    "dstack-canon",
    "dstack-exemplar",
    "dstack-optical-rig",
    "taxonomic-matrix",
    "visual-essay-palette",
    "visual-essay-world",
}


def _carry_over(db: ddb.AestheticsDB, download: pa.Table, *, merge: bool) -> pa.Table:
    """Give the downloaded styles the votes and pictures that the library has for them, and refuse to drop a style."""
    tbl = db.open_table()
    columns = ["id", "source", "thumb_webp", *ddb.VOTES]
    stored = {row["id"]: row for row in tbl.search().select(columns).limit(tbl.count_rows() or 1).to_list()}

    def voted(row: dict[str, Any]) -> bool:
        return bool(row["elo_wins"] or row["elo_losses"])

    if not merge:
        absent = [stored[key] for key in stored.keys() - set(download["id"].to_pylist())]
        lost = sum(voted(row) or row["source"] not in _STARTER_SOURCES for row in absent)
        if lost:
            raise ValueError(
                f"{db.db_path} holds {lost} styles of yours, harvested or voted on, that this download does not have, "
                "and it would replace them. Add --merge to keep them, or name another library with --db."
            )
    rows = download.select(columns).to_pylist()
    for row in rows:
        old = stored.get(row["id"])
        if old and voted(old):
            row.update({name: old[name] for name in ddb.VOTES})
        if old and not row["thumb_webp"]:
            row["thumb_webp"] = old["thumb_webp"]
    for name in ("thumb_webp", *ddb.VOTES):
        at = download.schema.get_field_index(name)
        field = download.schema.field(at)
        download = download.set_column(at, field, pa.array([row[name] for row in rows], type=field.type))
    return download


def pull_corpus(
    *,
    db_path: str | Path | None = None,
    url: str | None = None,
    github_repo: str = DEFAULT_CORPUS_REPO,
    branch: str = DEFAULT_CORPUS_BRANCH,
    release_tag: str | None = None,
    mode: str = "parquet",
    verify_sha256: bool = True,
    merge: bool = False,
) -> dict[str, Any]:
    """Download an open AestheticsDB Parquet or pre-indexed Lance snapshot and hydrate local LanceDB."""
    if mode not in ("parquet", "lite", "lance-tar"):
        raise ValueError(f"Invalid pull mode '{mode}'; expected parquet, lite, or lance-tar")

    if merge and mode == "lance-tar":
        raise ValueError("--merge is supported for parquet/lite pulls; use --mode parquet --merge.")

    target_db_path = ddb.resolve_db_path(db_path)
    library = ddb.AestheticsDB(target_db_path)
    own = library.open_table().count_rows("collection != 'public-cc0'") if library.has_table() else 0
    if own and not merge:
        raise ValueError(
            f"{target_db_path} holds {own} of your own styles, and this download would replace them. "
            "Add --merge to keep them, or name another library with --db."
        )

    artifact_name = {
        "parquet": "aesthetics-corpus.parquet",
        "lite": "aesthetics-corpus-lite.parquet",
        "lance-tar": "aesthetics-lance.tar.gz",
    }[mode]

    manifest_data: dict[str, Any] | None = None
    expected_sha: str | None = None

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        if url:
            if url.endswith((".parquet", ".tar.gz", ".tgz")):
                dl_url = url
                sib_manifest = url.rsplit("/", 1)[0] + "/manifest.json" if "/" in url else ""
                if verify_sha256 and sib_manifest:
                    try:
                        mpath = tmp / "manifest.json"
                        _download_bytes(sib_manifest, mpath, timeout=20)
                        manifest_data = json.loads(mpath.read_text(encoding="utf-8"))
                    except Exception:
                        manifest_data = None
            else:
                base = url.rstrip("/")
                dl_url = f"{base}/{artifact_name}"
                try:
                    mpath = tmp / "manifest.json"
                    _download_bytes(f"{base}/manifest.json", mpath, timeout=30)
                    manifest_data = json.loads(mpath.read_text(encoding="utf-8"))
                except Exception:
                    manifest_data = None
        else:
            if release_tag:
                base = f"https://github.com/{github_repo}/releases/download/{release_tag}"
            else:
                base = f"https://raw.githubusercontent.com/{github_repo}/{branch}"
            dl_url = f"{base}/{artifact_name}"
            if verify_sha256:
                mpath = tmp / "manifest.json"
                _download_bytes(f"{base}/manifest.json", mpath, timeout=30)
                manifest_data = json.loads(mpath.read_text(encoding="utf-8"))

        if manifest_data and artifact_name in (manifest_data.get("files") or {}):
            expected_sha = str(manifest_data["files"][artifact_name].get("sha256") or "")

        local_art = tmp / artifact_name
        dl_bytes = _download_bytes(dl_url, local_art, timeout=180)
        actual_sha = sha256_file(local_art)
        sha_verified = False
        if expected_sha:
            if actual_sha != expected_sha:
                raise ValueError(f"SHA-256 mismatch for {artifact_name}: expected {expected_sha}, got {actual_sha}")
            sha_verified = True

        if mode == "lance-tar":
            extract_root = tmp / "unpacked"
            extract_root.mkdir()
            _safe_extract_tar(local_art, extract_root)
            unpacked_db = extract_root / "aesthetics.lance"
            if not unpacked_db.is_dir():
                raise ValueError("Archive did not contain expected 'aesthetics.lance/' directory.")
            arrow_tbl = ddb.AestheticsDB(unpacked_db).open_table().to_arrow()
        else:
            arrow_tbl = pq.read_table(local_art)
        vec_field = arrow_tbl.schema.field("text_vec")
        dim = int(vec_field.type.list_size) if hasattr(vec_field.type, "list_size") else 768
        if "thumb_webp" not in arrow_tbl.column_names:
            empty_thumbs = pa.array([b""] * arrow_tbl.num_rows, type=pa.binary())
            arrow_tbl = arrow_tbl.append_column("thumb_webp", empty_thumbs)
        schema = ddb.build_arrow_schema(dim)
        arrow_tbl = arrow_tbl.select([f.name for f in schema]).cast(schema)

        db = ddb.AestheticsDB(target_db_path, dim=dim)
        if db.has_table():
            arrow_tbl = _carry_over(db, arrow_tbl, merge=merge)
        if merge and db.has_table():
            db.require_comparable("siglip" if ddb.are_full(arrow_tbl["text_vec"]).any() else "local")
            tbl = db.open_table()
            (
                tbl.merge_insert("id")
                .when_matched_update_all(where="target.collection = 'public-cc0'")  # not a style of your own
                .when_not_matched_insert_all()
                .execute(arrow_tbl)
            )
            db._build_fts_index(tbl)
        else:
            tbl = db.db.create_table(ddb.TABLE_NAME, data=arrow_tbl, schema=schema, mode="overwrite")
            db._build_fts_index(tbl)

        idx = db.ensure_indexes(compact=True, prune_old_versions=True)
        st = db.stats()
        return {
            "ok": True,
            "mode": mode,
            "merged": merge,
            "source_url": dl_url,
            "downloaded_mb": round(dl_bytes / (1024 * 1024), 2),
            "sha256": actual_sha,
            "sha256_verified": sha_verified,
            "db_path": str(target_db_path),
            "total_styles": st["total_styles"],
            "visual_styles": st["with_image_vec_and_thumb"],
            "indices_built": len(idx.get("built") or []),
        }


def publish_git_repo(
    bundle_dir: str | Path,
    *,
    repo: str = DEFAULT_CORPUS_REPO,
    branch: str = DEFAULT_CORPUS_BRANCH,
    commit_message: str | None = None,
    enable_pages: bool = True,
) -> dict[str, Any]:
    """Publish exported open AestheticsDB bundle to a dedicated public GitHub open-data repo + live GitHub Pages Atlas."""
    bdir = Path(bundle_dir).expanduser().resolve()
    manifest_path = bdir / "manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"manifest.json not found in {bdir}; run export first.")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    remote_url = f"https://github.com/{repo}.git"
    msg = commit_message or (
        f"Publish {manifest['release_tag']}: {manifest['total_styles']} styles / "
        f"{manifest['visual_styles']} visual plates (CC0/PD)"
    )

    with tempfile.TemporaryDirectory() as td:
        work = Path(td) / "repo"
        work.mkdir()
        # Use a clean single-commit snapshot push so binary dataset updates never bloat repo history
        for cmd in (
            ["git", "init", "-b", branch],
            ["git", "config", "user.name", "dstack-bot"],
            ["git", "config", "user.email", "dstack-bot@users.noreply.github.com"],
            ["git", "remote", "add", "origin", remote_url],
        ):
            r = subprocess.run(cmd, cwd=work, capture_output=True, text=True)
            if r.returncode != 0:
                raise RuntimeError(f"{' '.join(cmd)} failed: {r.stderr or r.stdout}")

        copied: list[str] = []
        for fname in (
            "README.md",
            "manifest.json",
            "aesthetics-corpus.parquet",
            "aesthetics-corpus-lite.parquet",
            "aesthetics-lance.tar.gz",
            "aesthetics-atlas.html",
        ):
            src = bdir / fname
            if src.is_file():
                shutil.copy2(src, work / fname)
                copied.append(fname)

        # Serve the interactive 2D Visual Taste-Space Atlas directly at the GitHub Pages root!
        if (work / "aesthetics-atlas.html").is_file():
            shutil.copy2(work / "aesthetics-atlas.html", work / "index.html")
            (work / ".nojekyll").write_text("", encoding="utf-8")
            copied.append("index.html")

        for cmd in (
            ["git", "add", "-A"],
            ["git", "commit", "-m", msg],
            ["git", "push", "--force", "-u", "origin", branch],
        ):
            r = subprocess.run(cmd, cwd=work, capture_output=True, text=True)
            if r.returncode != 0:
                raise RuntimeError(f"{' '.join(cmd)} failed: {r.stderr or r.stdout}")

    pages_enabled = False
    owner, rname = repo.split("/", 1) if "/" in repo else ("vamsiramakrishnan", repo)
    pages_url = f"https://{owner}.github.io/{rname}/"
    if enable_pages:
        pr = subprocess.run(
            [
                "gh", "api", f"repos/{repo}/pages",
                "--method", "POST",
                "-f", f"source[branch]={branch}",
                "-f", "source[path]=/",
            ],
            capture_output=True,
            text=True,
        )
        pages_enabled = pr.returncode == 0 or "already exists" in (pr.stderr + pr.stdout).lower()

    raw_base = f"https://raw.githubusercontent.com/{repo}/{branch}"
    return {
        "ok": True,
        "target": "git-repo",
        "repo": repo,
        "branch": branch,
        "repo_url": f"https://github.com/{repo}",
        "pages_atlas_url": pages_url,
        "pages_enabled": pages_enabled,
        "files_published": copied,
        "manifest_url": f"{raw_base}/manifest.json",
        "parquet_url": f"{raw_base}/aesthetics-corpus.parquet",
        "lite_parquet_url": f"{raw_base}/aesthetics-corpus-lite.parquet",
        "lance_tar_url": f"{raw_base}/aesthetics-lance.tar.gz",
    }


def publish_github_release(
    bundle_dir: str | Path,
    *,
    github_repo: str = DEFAULT_GITHUB_REPO,
    release_tag: str = DEFAULT_RELEASE_TAG,
    title: str | None = None,
) -> dict[str, Any]:
    """Publish exported open AestheticsDB bundle assets to a public GitHub Release via gh CLI."""
    bdir = Path(bundle_dir).expanduser().resolve()
    manifest_path = bdir / "manifest.json"
    readme_path = bdir / "README.md"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"manifest.json not found in {bdir}; run export first.")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    assets = [manifest_path]
    for fname in manifest.get("files", {}).keys():
        fpath = bdir / fname
        if fpath.is_file():
            assets.append(fpath)

    rel_title = title or (
        f"dstack Open Aesthetics Corpus ({release_tag}) — "
        f"{manifest['total_styles']} Styles / {manifest['visual_styles']} Visual Plates"
    )

    chk = subprocess.run(
        ["gh", "release", "view", release_tag, "--repo", github_repo],
        capture_output=True,
        text=True,
    )
    if chk.returncode == 0:
        cmd = ["gh", "release", "upload", release_tag, "--repo", github_repo, "--clobber", *[str(a) for a in assets]]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"gh release upload failed: {res.stderr or res.stdout}")
        if readme_path.is_file():
            subprocess.run(
                ["gh", "release", "edit", release_tag, "--repo", github_repo, "--title", rel_title, "--notes-file", str(readme_path)],
                capture_output=True,
                text=True,
                check=False,
            )
        action = "updated"
    else:
        cmd = [
            "gh", "release", "create", release_tag,
            "--repo", github_repo,
            "--title", rel_title,
            "--latest=false",
        ]
        if readme_path.is_file():
            cmd.extend(["--notes-file", str(readme_path)])
        cmd.extend(str(a) for a in assets)
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"gh release create failed: {res.stderr or res.stdout}")
        action = "created"

    release_url = f"https://github.com/{github_repo}/releases/tag/{release_tag}"
    return {
        "ok": True,
        "target": "github-release",
        "action": action,
        "github_repo": github_repo,
        "release_tag": release_tag,
        "release_url": release_url,
        "assets_uploaded": [a.name for a in assets],
        "parquet_url": f"https://github.com/{github_repo}/releases/download/{release_tag}/aesthetics-corpus.parquet",
        "lite_parquet_url": f"https://github.com/{github_repo}/releases/download/{release_tag}/aesthetics-corpus-lite.parquet",
        "atlas_url": f"https://github.com/{github_repo}/releases/download/{release_tag}/aesthetics-atlas.html",
    }


def publish_huggingface_dataset(
    bundle_dir: str | Path,
    *,
    hf_repo: str,
    private: bool = False,
) -> dict[str, Any]:
    """Mirror an exported open AestheticsDB bundle to Hugging Face Datasets (requires HF_TOKEN & huggingface_hub)."""
    token = os.environ.get("HF_TOKEN", "").strip()
    if not token:
        raise RuntimeError("HF_TOKEN environment variable is required to publish to Hugging Face Hub.")
    # Route LFS uploads over standard HTTPS/S3 instead of Xet CAS so corporate/sandbox HTTP proxies succeed cleanly
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
    from huggingface_hub import CommitOperationAdd, HfApi

    bdir = Path(bundle_dir).expanduser().resolve()
    api = HfApi(token=token)
    api.create_repo(repo_id=hf_repo, repo_type="dataset", private=private, exist_ok=True)

    files_to_upload: list[tuple[Path, str]] = []
    for fname in ("README.md", "manifest.json", "aesthetics-corpus.parquet", "aesthetics-corpus-lite.parquet", "aesthetics-atlas.html"):
        fpath = bdir / fname
        if fpath.is_file():
            files_to_upload.append((fpath, fname))

    data_dir = bdir / "data"
    if data_dir.is_dir():
        for shard in sorted(data_dir.glob("train-*.parquet")):
            files_to_upload.append((shard, f"data/{shard.name}"))

    if not files_to_upload:
        raise FileNotFoundError(f"No export artifacts found in {bdir}")

    ops = [CommitOperationAdd(path_in_repo=rel, path_or_fileobj=str(fp)) for fp, rel in files_to_upload]
    manifest_p = bdir / "manifest.json"
    commit_msg = "Publish dstack Open Multimodal Aesthetics Corpus"
    if manifest_p.is_file():
        try:
            m = json.loads(manifest_p.read_text(encoding="utf-8"))
            commit_msg = (
                f"Publish {m.get('release_tag', 'corpus')}: "
                f"{m.get('total_styles', 0)} styles / {m.get('visual_styles', 0)} visual plates (SigLIP 2 768-d)"
            )
        except Exception:
            pass

    api.create_commit(
        repo_id=hf_repo,
        repo_type="dataset",
        operations=ops,
        commit_message=commit_msg,
    )
    uploaded = [rel for _, rel in files_to_upload]
    return {
        "ok": True,
        "target": "huggingface",
        "hf_repo": hf_repo,
        "dataset_url": f"https://huggingface.co/datasets/{hf_repo}",
        "files_uploaded": uploaded,
    }


def verify_remote_parquet(parquet_url: str) -> dict[str, Any]:
    """Verify zero-download remote HTTPS Parquet queryability directly via DuckDB httpfs."""
    import duckdb

    safe_url = str(parquet_url).replace("'", "''")
    con = duckdb.connect()
    if parquet_url.startswith(("http://", "https://")):
        con.execute("INSTALL httpfs; LOAD httpfs;")
    row = con.execute(
        f"""
        SELECT
            COUNT(*) AS total_rows,
            SUM(CASE WHEN has_image_vec THEN 1 ELSE 0 END) AS visual_rows,
            ROUND(AVG(quality_score), 4) AS mean_quality,
            ROUND(AVG(craft_score), 4) AS mean_craft,
            ROUND(AVG(p_slop), 4) AS mean_slop
        FROM read_parquet('{safe_url}')
        """
    ).fetchone()
    fams = con.execute(
        f"""
        SELECT predicted_family, COUNT(*) AS cnt
        FROM read_parquet('{safe_url}')
        GROUP BY predicted_family
        ORDER BY cnt DESC
        """
    ).fetchall()
    con.close()
    return {
        "ok": True,
        "parquet_url": parquet_url,
        "total_rows": int(row[0]),
        "visual_rows": int(row[1]),
        "mean_quality": float(row[2]),
        "mean_craft": float(row[3]),
        "mean_slop": float(row[4]),
        "by_family": {str(f): int(c) for f, c in fams},
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="dstack_aesthetics_sync.py",
        description="Export, pull, publish (GitHub open-data repo / GitHub Releases / Hugging Face), and DuckDB-verify open AestheticsDB bundles.",
    )
    ap.add_argument("--db", default=None, help="Local LanceDB path (default: ~/.dstack/aesthetics.lance).")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_exp = sub.add_parser("export", help="Export commercially clean Parquet, Lite Parquet, compacted LanceDB tarball, Atlas & manifest.")
    p_exp.add_argument("--db", dest="sub_db", default=None, help="Local LanceDB path (default: ~/.dstack/aesthetics.lance).")
    p_exp.add_argument("--out-dir", required=True, help="Output directory for release artifacts.")
    p_exp.add_argument("--repo", default=DEFAULT_CORPUS_REPO)
    p_exp.add_argument("--branch", default=DEFAULT_CORPUS_BRANCH)
    p_exp.add_argument("--tag", default=DEFAULT_RELEASE_TAG)
    p_exp.add_argument("--host-kind", choices=("git-repo", "release"), default="git-repo")
    p_exp.add_argument("--include-personal", action="store_true", help="Include personal/private collection rows (default: excluded).")
    p_exp.add_argument("--no-atlas", action="store_true")
    p_exp.add_argument("--no-lance-tar", action="store_true")
    p_exp.add_argument("--atlas-thumb-dim", type=int, default=104)

    p_pull = sub.add_parser("pull", help="Download open AestheticsDB Parquet or pre-indexed Lance snapshot and hydrate locally.")
    p_pull.add_argument("--db", dest="sub_db", default=None, help="Local LanceDB path (default: ~/.dstack/aesthetics.lance).")
    p_pull.add_argument("--url", default=None, help="Direct Parquet/tarball URL, base URL, or local bundle path.")
    p_pull.add_argument("--repo", default=DEFAULT_CORPUS_REPO)
    p_pull.add_argument("--branch", default=DEFAULT_CORPUS_BRANCH)
    p_pull.add_argument("--tag", default=None, help="Optional GitHub Release tag (if pulling from Releases instead of git-repo).")
    p_pull.add_argument("--mode", choices=("parquet", "lite", "lance-tar"), default="parquet")
    p_pull.add_argument("--no-verify-sha256", action="store_true")
    p_pull.add_argument("--merge", action="store_true", help="Merge into existing DB instead of overwriting (preserves local styles).")

    p_pub = sub.add_parser("publish", help="Publish an exported open bundle to a GitHub open-data repo, GitHub Releases, or Hugging Face Hub.")
    p_pub.add_argument("--bundle-dir", required=True, help="Directory created by `export`.")
    p_pub.add_argument("--target", choices=("git-repo", "github-release", "hf"), default="git-repo")
    p_pub.add_argument("--repo", default=DEFAULT_CORPUS_REPO, help="Target owner/repo or Hugging Face dataset repo.")
    p_pub.add_argument("--branch", default=DEFAULT_CORPUS_BRANCH)
    p_pub.add_argument("--tag", default=DEFAULT_RELEASE_TAG)
    p_pub.add_argument("--title", default=None)
    p_pub.add_argument("--no-pages", action="store_true")
    p_pub.add_argument("--private", action="store_true")

    p_ver = sub.add_parser("verify-remote", help="Run a zero-download DuckDB SQL check directly against a hosted Parquet URL.")
    p_ver.add_argument("--url", required=True, help="Public HTTPS URL or local path to aesthetics-corpus(-lite).parquet.")

    args = ap.parse_args(argv)
    db_path = getattr(args, "sub_db", None) or args.db
    if args.cmd == "export":
        res = export_corpus_bundle(
            db_path=db_path,
            out_dir=args.out_dir,
            github_repo=args.repo,
            release_tag=args.tag,
            host_kind=args.host_kind,
            branch=args.branch,
            include_personal=args.include_personal,
            include_atlas=not args.no_atlas,
            include_lance_tar=not args.no_lance_tar,
            atlas_thumb_dim=args.atlas_thumb_dim,
        )
    elif args.cmd == "pull":
        res = pull_corpus(
            db_path=db_path,
            url=args.url,
            github_repo=args.repo,
            branch=args.branch,
            release_tag=args.tag,
            mode=args.mode,
            verify_sha256=not args.no_verify_sha256,
            merge=args.merge,
        )
    elif args.cmd == "publish":
        if args.target == "git-repo":
            res = publish_git_repo(
                args.bundle_dir,
                repo=args.repo,
                branch=args.branch,
                commit_message=args.title,
                enable_pages=not args.no_pages,
            )
        elif args.target == "github-release":
            res = publish_github_release(args.bundle_dir, github_repo=args.repo, release_tag=args.tag, title=args.title)
        else:
            res = publish_huggingface_dataset(args.bundle_dir, hf_repo=args.repo, private=args.private)
    elif args.cmd == "verify-remote":
        res = verify_remote_parquet(args.url)
    else:
        return 2

    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
