#!/usr/bin/env python3
"""Zero-API-Cost Open-Weights (SigLIP 2) + Multimodal Subagent Scaling Pipeline for AestheticsDB.

Replaces paid AI Studio embedding/distillation calls with:
  1. ``reembed`` — Re-embed all existing LanceDB rows into a unified 768-d Google SigLIP 2 B/16 224
     vector space (``text_vec`` + ``image_vec``) so 100% of old and new styles live in one consistent
     open-weights embedding space.
  2. ``pack`` — Harvest fresh unseen commercially clean plates (HF ``cyberagent/crello`` via
     datasets-server, Smithsonian Cooper Hewitt Design / NASM / NMAH / SAAM CC0, Wellcome CC0,
     Cleveland Museum of Art CC0, National Gallery of Art CC0), filter via dHash + SigLIP 2 visual
     dedup + farthest-point diversity selection, and pack into numbered 4x4 (16-plate) contact sheets
     ready for parallel multimodal subagent visual gating & distillation.
  3. ``commit`` — Validate subagent-produced ``distilled_sheet_XX.json`` files, embed distilled text
     with SigLIP 2, enforce anti-slop & near-duplicate gates, upsert atomically into LanceDB,
     update checkpoint, and compact/re-index.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import math
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from collections import Counter
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow as pa
from PIL import Image, ImageDraw

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import dstack_aesthetics as da  # noqa: E402
import dstack_aesthetics_bulk as bulk  # noqa: E402
import dstack_aesthetics_db as ddb  # noqa: E402
import dstack_siglip2 as siglip2  # noqa: E402

UA = {"User-Agent": "dstack-aesthetics-subagent/1.0 (https://github.com/vamsiramakrishnan/dstack)"}

# High-craft Crello formats (indices/names we prefer over generic social ad banners)
_CRELLO_PREFERRED_FORMATS = {
    "poster",
    "book cover",
    "magazine cover",
    "flyer",
    "postcard",
    "album cover",
    "invitation",
    "brochure",
    "card",
    "menu",
    "certificate",
    "ticket",
    "logo",
    "label",
    "graphic",
    "presentation",
    "newsletter",
    "infographic",
    "calendar",
    "gift certificate",
}

_CRELLO_SLOP_KEYWORDS = (
    "black friday",
    "cyber monday",
    "discount",
    "50% off",
    "sale off",
    "promo code",
    "buy now",
    "subscribe",
    "giveaway",
    "webinar",
    "flash sale",
)


def stream_hf_crello_datasets_server(
    *,
    limit: int = 120,
    wave: int = 0,
    seen_keys: set[str] | None = None,
    workers: int = 8,
) -> list[dict[str, Any]]:
    """Stream CDLA-Permissive-2.0 graphic design plates from cyberagent/crello via HF datasets-server.

    Avoids LFS/Xet CDN redirects by fetching rows & cached-asset previews directly from
    ``datasets-server.huggingface.co``, pre-filtering away generic promo ad banners.
    """
    seen = seen_keys or set()
    # Dataset train split has ~19,400 rows. Stride across diverse offsets per wave.
    total_rows = 19000
    base_stride = 977
    pages_to_scan = max(4, math.ceil((limit * 3.2) / 100))
    candidates: list[dict[str, Any]] = []
    seen_local: set[str] = set()

    for p_idx in range(pages_to_scan):
        if len(candidates) >= int(limit * 1.9):
            break
        offset = ((wave * 2111) + (p_idx * base_stride)) % max(1, total_rows - 100)
        url = (
            "https://datasets-server.huggingface.co/rows"
            f"?dataset=cyberagent/crello&config=default&split=train&offset={offset}&length=100"
        )
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=22) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
        except Exception:
            continue

        # Parse ClassLabel names for format/category if present
        fmt_names: list[str] = []
        cat_names: list[str] = []
        for feat in payload.get("features") or []:
            if feat.get("name") == "format" and isinstance((feat.get("type") or {}).get("names"), list):
                fmt_names = [str(x).lower() for x in feat["type"]["names"]]
            elif feat.get("name") == "category" and isinstance((feat.get("type") or {}).get("names"), list):
                cat_names = [str(x).lower() for x in feat["type"]["names"]]

        for wrapper in payload.get("rows") or []:
            row = wrapper.get("row") or {}
            cid = str(row.get("id") or "")
            if not cid:
                continue
            ckey = f"hf-crello:{cid}"
            if ckey in seen or ckey in seen_local:
                continue
            prev = row.get("preview")
            src_url = prev.get("src") if isinstance(prev, dict) else None
            if not isinstance(src_url, str) or not src_url.startswith("http"):
                continue

            cw = int(row.get("canvas_width") or 0)
            ch = int(row.get("canvas_height") or 0)
            if cw < 350 or ch < 350:
                continue
            ar = cw / max(1, ch)
            if ar < 0.45 or ar > 2.0:
                continue

            title = str(row.get("title") or "").strip()
            kws = [str(k).strip() for k in (row.get("keywords") or []) if k]
            hay = f"{title} {' '.join(kws)}".lower()
            if any(bad in hay for bad in _CRELLO_SLOP_KEYWORDS):
                continue

            fmt_idx = row.get("format")
            fmt_label = fmt_names[fmt_idx] if isinstance(fmt_idx, int) and 0 <= fmt_idx < len(fmt_names) else str(fmt_idx or "")
            cat_idx = row.get("category")
            cat_label = cat_names[cat_idx] if isinstance(cat_idx, int) and 0 <= cat_idx < len(cat_names) else str(cat_idx or "")

            # Prioritize editorial/poster/packaging/book/graphic layouts
            is_pref = any(pf in fmt_label for pf in _CRELLO_PREFERRED_FORMATS) or any(
                w in hay for w in ("poster", "editorial", "magazine", "book", "packaging", "typography", "exhibition", "concert", "architecture", "retro", "bauhaus", "minimal", "geometric", "botanical", "art", "music", "cinema", "film")
            )
            if not is_pref and len(candidates) > limit // 3:
                continue

            seen_local.add(ckey)
            kw_str = ", ".join(kws[:4])
            candidates.append({
                "checkpoint_key": ckey,
                "source": "hf-crello",
                "source_url": f"https://huggingface.co/datasets/cyberagent/crello#id={cid}",
                "license": "CDLA-Permissive-2.0 (cyberagent/crello)",
                "title_hint": f"Crello [{fmt_label or cat_label or 'layout'}]: {title[:68]}" + (f" ({kw_str})" if kw_str else ""),
                "medium_hint": fmt_label or "graphic-design-layout",
                "dl_url": src_url,
            })

    def _dl(cand: dict[str, Any]) -> dict[str, Any] | None:
        try:
            req = urllib.request.Request(cand["dl_url"], headers=UA)
            with urllib.request.urlopen(req, timeout=16) as resp:
                raw = resp.read()
            if len(raw) < 4000:
                return None
            h = hashlib.blake2b(raw[:4096], digest_size=6).hexdigest()
            return {
                "seed_id": f"hf-crello/{h}",
                "checkpoint_key": cand["checkpoint_key"],
                "source": "hf-crello",
                "source_url": cand["source_url"],
                "license": cand["license"],
                "title_hint": cand["title_hint"][:140],
                "medium_hint": cand["medium_hint"],
                "img_bytes": raw,
            }
        except Exception:
            return None

    out: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for res in ex.map(_dl, candidates[: int(limit * 1.6)]):
            if res and res["seed_id"] not in seen_ids:
                seen_ids.add(res["seed_id"])
                out.append(res)
                if len(out) >= limit:
                    break
    return out


# ---------------------------------------------------------------------------
# 1. Re-embed existing LanceDB into unified 768-d Google SigLIP 2 space
# ---------------------------------------------------------------------------


def reembed_db_siglip2(
    *,
    db_path: str | Path | None = None,
    batch_size_text: int = 32,
    batch_size_image: int = 16,
) -> dict[str, Any]:
    """Re-embed every existing style in AestheticsDB into unified 768-d Google SigLIP 2 B/16 224 space."""
    t0 = time.time()
    db = ddb.AestheticsDB(db_path, dim=siglip2.SIGLIP2_DIM)
    tbl = db.open_table()
    full_arrow: pa.Table = tbl.to_arrow()
    rows = full_arrow.to_pylist()
    n = len(rows)
    if n == 0:
        raise ValueError(f"AestheticsDB at {db.db_path} has 0 rows.")

    print(f"[Re-embed] Loading Google SigLIP 2 B/16 224 (768-d) for {n} rows...", flush=True)
    model = siglip2.get_siglip2()
    t_load = time.time() - t0
    print(f"[Re-embed] Model ready in {t_load:.2f}s. Embedding {n} style texts...", flush=True)

    # 1. Batch text embeddings (using high-signal 64-token SigLIP formatter)
    t1 = time.time()
    texts = [siglip2.format_style_for_siglip(r) for r in rows]
    text_vecs = model.embed_texts(texts, batch_size=batch_size_text)
    t_txt = time.time() - t1
    print(f"[Re-embed] Embedded {n} texts in {t_txt:.1f}s ({t_txt/n*1000:.1f} ms/text).", flush=True)

    # 2. Batch image embeddings for all visual rows holding valid thumb_webp bytes
    vis_indices: list[int] = []
    vis_blobs: list[bytes] = []
    for idx, r in enumerate(rows):
        blob = r.get("thumb_webp")
        if blob and len(blob) > 100:
            vis_indices.append(idx)
            vis_blobs.append(bytes(blob))

    print(f"[Re-embed] Embedding {len(vis_blobs)} visual plate thumbnails...", flush=True)
    t2 = time.time()
    img_vecs = model.embed_images(vis_blobs, batch_size=batch_size_image)
    t_img = time.time() - t2
    print(
        f"[Re-embed] Embedded {len(vis_blobs)} images in {t_img:.1f}s "
        f"({t_img/max(1, len(vis_blobs))*1000:.1f} ms/img).",
        flush=True,
    )

    # Assign unified 768-d SigLIP 2 vectors cleanly back into rows
    zero_vec = [0.0] * siglip2.SIGLIP2_DIM
    vis_pos_map = {row_idx: pos for pos, row_idx in enumerate(vis_indices)}
    for idx, r in enumerate(rows):
        r["text_vec"] = text_vecs[idx].tolist()
        if idx in vis_pos_map:
            r["image_vec"] = img_vecs[vis_pos_map[idx]].tolist()
            r["has_image_vec"] = True
        else:
            r["image_vec"] = zero_vec
            r["has_image_vec"] = False

    schema = ddb.build_arrow_schema(siglip2.SIGLIP2_DIM)
    new_table = pa.Table.from_pylist(rows, schema=schema)
    new_tbl = db.db.create_table(ddb.TABLE_NAME, data=new_table, schema=schema, mode="overwrite")
    db._build_fts_index(new_tbl)
    idx_res = db.ensure_indexes(compact=True, prune_old_versions=True)
    st = db.stats()

    # Cross-modal alignment health check: mean diagonal dot product vs random off-diagonal dot product
    if len(vis_indices) >= 20:
        sample_idx = np.linspace(0, len(vis_indices) - 1, min(60, len(vis_indices)), dtype=int)
        s_img = img_vecs[sample_idx]
        s_txt = text_vecs[[vis_indices[i] for i in sample_idx]]
        cm = s_img @ s_txt.T
        diag_mean = float(np.mean(np.diag(cm)))
        off_mean = float((np.sum(cm) - np.sum(np.diag(cm))) / (cm.size - cm.shape[0]))
    else:
        diag_mean, off_mean = 0.0, 0.0

    return {
        "ok": True,
        "embed_model": "google/siglip2-b16-224",
        "embed_dim": siglip2.SIGLIP2_DIM,
        "db_path": str(db.db_path),
        "reembedded_text_rows": n,
        "reembedded_image_rows": len(vis_indices),
        "elapsed_sec": round(time.time() - t0, 2),
        "text_sec": round(t_txt, 2),
        "image_sec": round(t_img, 2),
        "cross_modal_diag_cos": round(diag_mean, 4),
        "cross_modal_offdiag_cos": round(off_mean, 4),
        "sample60_vendi_score": st["sample60_vendi_score"],
        "disk_mb": st["disk_mb"],
        "indices": idx_res.get("built") or [],
    }


# ---------------------------------------------------------------------------
# 2. Pack fresh CC0 / Crello plates into numbered 4x4 (16-plate) contact sheets
# ---------------------------------------------------------------------------


def _render_4x4_sheet(items: Sequence[dict[str, Any]], sheet_idx: int, out_jpg: Path) -> None:
    """Render a crisp 4x4 (up to 16 plates) numbered contact sheet for multimodal subagent review."""
    cols, rows_n = 4, 4
    cell_w, cell_h = 390, 410
    pad = 12
    hdr_h = 44
    W = cols * cell_w + (cols + 1) * pad
    H = hdr_h + rows_n * cell_h + (rows_n + 1) * pad
    canvas = Image.new("RGB", (W, H), (22, 24, 30))
    draw = ImageDraw.Draw(canvas)
    draw.text(
        (pad, 13),
        f"DSTACK AESTHETICS SUBAGENT SHEET #{sheet_idx:02d}  ({len(items)} PLATES — VISUAL GATE & DISTILL)",
        fill=(238, 234, 224),
    )

    for idx, it in enumerate(items[:16]):
        r = idx // cols
        c = idx % cols
        x = pad + c * (cell_w + pad)
        y = hdr_h + pad + r * (cell_h + pad)
        draw.rectangle((x, y, x + cell_w, y + cell_h), fill=(32, 35, 43), outline=(72, 78, 92), width=2)

        # Header badge (#01 .. #16)
        badge_bg = (212, 86, 52) if it["source"] == "hf-crello" else (58, 128, 96)
        draw.rectangle((x + 2, y + 2, x + 58, y + 26), fill=badge_bg)
        draw.text((x + 10, y + 7), f"#{idx + 1:02d}", fill=(255, 255, 255))

        src_lbl = f"{it['source']} | {it['key_luminance']}".encode("ascii", "replace").decode("ascii")[:36]
        draw.text((x + 64, y + 7), src_lbl, fill=(215, 218, 226))

        # Plate image centered in 374x326 frame
        img_bytes = base64.b64decode(it["thumb_webp_b64"])
        with Image.open(io.BytesIO(img_bytes)) as tim:
            im = tim.convert("RGB")
            im.thumbnail((cell_w - 14, cell_h - 82), Image.Resampling.LANCZOS)
            ox = x + (cell_w - im.width) // 2
            oy = y + 30 + ((cell_h - 82) - im.height) // 2
            canvas.paste(im, (ox, oy))

        # Palette swatch strip (5 dominant hexes)
        hexes = it.get("palette_hexes") or []
        sw_w = (cell_w - 16) // max(1, min(5, len(hexes)))
        sy = y + cell_h - 46
        for s_i, hx in enumerate(hexes[:5]):
            clean = hx.lstrip("#")
            if len(clean) == 6:
                rgb = (int(clean[0:2], 16), int(clean[2:4], 16), int(clean[4:6], 16))
                draw.rectangle((x + 8 + s_i * sw_w, sy, x + 8 + (s_i + 1) * sw_w - 2, sy + 14), fill=rgb)

        hint = str(it.get("title_hint") or "").encode("ascii", "replace").decode("ascii")[:49]
        draw.text((x + 8, y + cell_h - 26), hint, fill=(196, 200, 210))

    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_jpg, format="JPEG", quality=88)


def pack_subagent_wave(
    *,
    out_dir: str | Path,
    db_path: str | Path | None = None,
    target_plates: int = 256,
    crello_limit: int = 150,
    chndm_design_limit: int = 110,
    wellcome_limit: int = 80,
    cma_limit: int = 80,
    nga_limit: int = 80,
    nasm_limit: int = 45,
    saam_limit: int = 45,
    visual_dup_ceiling: float = 0.89,
    wave: int = 10,
    workers: int = 8,
    checkpoint_path: Path | None = bulk.DEFAULT_CHECKPOINT_PATH,
) -> dict[str, Any]:
    """Harvest unseen CC0/CDLA plates, dedup+spread with SigLIP 2, and pack into 4x4 contact sheets."""
    t0 = time.time()
    out = Path(out_dir).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)

    db = ddb.AestheticsDB(db_path)
    existing_vecs: list[list[float]] = []
    existing_ids: set[str] = set()
    if db.has_table():
        tbl = db.open_table()
        n_rows = tbl.count_rows()
        if n_rows > 0:
            rows = tbl.search().select(["id", "has_image_vec", "image_vec"]).limit(n_rows).to_list()
            existing_ids = {r["id"] for r in rows}
            existing_vecs = [r["image_vec"] for r in rows if r.get("has_image_vec")]

    seen_keys, seen_dhashes = bulk.load_checkpoint(checkpoint_path)
    print(
        f"[Pack 1/4] Streaming unseen CC0/CDLA-Permissive-2.0 plates (wave={wave}, existing_visual={len(existing_vecs)})...",
        flush=True,
    )

    jobs: list[tuple[str, Any]] = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        if crello_limit > 0:
            jobs.append((
                "hf-crello",
                ex.submit(stream_hf_crello_datasets_server, limit=crello_limit, wave=wave, seen_keys=seen_keys, workers=workers),
            ))
        if chndm_design_limit > 0:
            jobs.append((
                "smithsonian-chndm-design",
                ex.submit(
                    bulk.stream_smithsonian_chndm_design,
                    limit=chndm_design_limit,
                    shard_count=64,
                    shard_offset=(wave * 29) % 256,
                    seen_keys=seen_keys,
                    workers=workers,
                ),
            ))
        if wellcome_limit > 0:
            jobs.append((
                "wellcome-cc0",
                ex.submit(bulk.stream_wellcome_cc0, limit=wellcome_limit, wave=(wave % 3), seen_keys=seen_keys, workers=workers),
            ))
        if cma_limit > 0:
            jobs.append((
                "cma-cc0",
                ex.submit(bulk.stream_cma_cc0, limit=cma_limit, skip_offset=(wave * 67) % 1500, seen_keys=seen_keys, workers=workers),
            ))
        if nga_limit > 0:
            jobs.append((
                "nga-cc0",
                ex.submit(bulk.stream_nga_cc0, limit=nga_limit, wave_seed=wave + 7, seen_keys=seen_keys, workers=workers),
            ))
        if nasm_limit > 0:
            jobs.append((
                "smithsonian-nasm",
                ex.submit(
                    bulk.stream_smithsonian_cc0,
                    "nasm",
                    limit=nasm_limit,
                    max_per_type=max(5, nasm_limit // 5),
                    shard_count=32,
                    shard_offset=(wave * 19) % 256,
                    seen_keys=seen_keys,
                    workers=6,
                ),
            ))
        if saam_limit > 0:
            jobs.append((
                "smithsonian-saam",
                ex.submit(
                    bulk.stream_smithsonian_cc0,
                    "saam",
                    limit=saam_limit,
                    max_per_type=max(5, saam_limit // 5),
                    shard_count=32,
                    shard_offset=(wave * 31) % 256,
                    seen_keys=seen_keys,
                    workers=6,
                ),
            ))

        raw_items: list[dict[str, Any]] = []
        raw_by_source: dict[str, int] = {}
        for src_name, fut in jobs:
            try:
                got = fut.result()
            except Exception as exc:
                print(f"  [warn] {src_name} failed: {exc}", flush=True)
                got = []
            raw_by_source[src_name] = len(got)
            raw_items.extend(got)

    print(f"[Pack 2/4] Streamed {len(raw_items)} raw plates: {raw_by_source}. Running Stage-0 Pillow + dHash...", flush=True)

    # Stage 0: Pillow decode, resolution/contrast check, dHash dedup, CIE Lab + WebP
    stage0_items: list[dict[str, Any]] = []
    batch_dhashes: list[str] = list(seen_dhashes)
    dropped = Counter()
    for it in raw_items:
        raw_b = it.get("img_bytes") or b""
        if not raw_b:
            dropped["empty"] += 1
            continue
        try:
            pstats = ddb.measure_image_plate(raw_b, thumb_max_dim=320, min_dim=260)
            dh = bulk.compute_dhash64(raw_b)
        except Exception:
            dropped["decode_or_minres"] += 1
            continue
        if pstats["contrast_std"] < 0.065 or pstats["mean_luma"] > 0.96 or pstats["mean_luma"] < 0.04:
            dropped["low_contrast"] += 1
            continue
        if any(bulk._dhash_hamming(dh, prev) <= 4 for prev in batch_dhashes):
            dropped["dhash_dup"] += 1
            continue
        batch_dhashes.append(dh)
        stage0_items.append({
            "seed_id": it["seed_id"],
            "checkpoint_key": it["checkpoint_key"],
            "source": it["source"],
            "source_url": it["source_url"],
            "license": it["license"],
            "title_hint": it["title_hint"],
            "medium_hint": it["medium_hint"],
            "dhash": dh,
            "width": pstats["width"],
            "height": pstats["height"],
            "aspect_ratio": pstats["aspect_ratio"],
            "mean_luma": pstats["mean_luma"],
            "contrast_std": pstats["contrast_std"],
            "key_luminance": pstats["key_luminance"],
            "palette_hexes": pstats["palette_hexes"],
            "primary_hex": pstats["primary_hex"],
            "primary_lab": pstats["primary_lab"],
            "thumb_webp_b64": base64.b64encode(pstats["thumb_webp"]).decode("ascii"),
            "_thumb_bytes": pstats["thumb_webp"],
        })

    print(
        f"[Pack 3/4] Stage-0 survivors: {len(stage0_items)} (dropped: {dict(dropped)}). "
        "Embedding with local Google SigLIP 2 B/16 224...",
        flush=True,
    )
    if not stage0_items:
        raise RuntimeError("No stage-0 visual plates survived harvesting.")

    model = siglip2.get_siglip2()
    cand_vecs = model.embed_images([x["_thumb_bytes"] for x in stage0_items], batch_size=16)

    # Visual dedup against existing DB + intra-batch
    existing_idx = bulk.FastCosineIndex(existing_vecs, dim=siglip2.SIGLIP2_DIM)
    batch_idx = bulk.FastCosineIndex([], dim=siglip2.SIGLIP2_DIM)
    unique_items: list[dict[str, Any]] = []
    for it, vec in zip(stage0_items, cand_vecs):
        vlist = vec.tolist()
        if existing_idx.max_sim(vlist)[0] >= visual_dup_ceiling or batch_idx.max_sim(vlist)[0] >= visual_dup_ceiling:
            dropped["siglip2_visual_dup"] += 1
            continue
        batch_idx.add(vlist)
        it["image_vec"] = vlist
        it.pop("_thumb_bytes", None)
        unique_items.append(it)

    # Farthest-point diversity selection to fill biggest visual gaps in AestheticsDB!
    if target_plates > 0 and len(unique_items) > target_plates:
        selected = bulk._farthest_point_select(
            unique_items, budget=target_plates, existing_index=existing_idx, vec_key="image_vec"
        )
        dropped["farthest_point_thinned"] = len(unique_items) - len(selected)
    else:
        selected = unique_items

    # Interleave sources across sheets so every subagent sees a balanced cross-section
    by_src: dict[str, list[dict[str, Any]]] = {}
    for it in selected:
        by_src.setdefault(it["source"], []).append(it)
    ordered: list[dict[str, Any]] = []
    src_keys = sorted(by_src.keys(), key=lambda s: -len(by_src[s]))
    while any(by_src.values()):
        for sk in src_keys:
            if by_src[sk]:
                ordered.append(by_src[sk].pop(0))

    print(f"[Pack 4/4] Packing {len(ordered)} maximally diverse plates into 4x4 contact sheets...", flush=True)
    sheets_meta: list[dict[str, Any]] = []
    for s_idx, start in enumerate(range(0, len(ordered), 16), 1):
        chunk = ordered[start : start + 16]
        for slot_i, item in enumerate(chunk, 1):
            item["slot"] = slot_i
        jpg_path = out / f"sheet_{s_idx:02d}.jpg"
        meta_path = out / f"sheet_{s_idx:02d}_meta.json"
        _render_4x4_sheet(chunk, s_idx, jpg_path)
        meta_path.write_text(json.dumps({"sheet_id": s_idx, "plates": chunk}, ensure_ascii=False), encoding="utf-8")
        sheets_meta.append({
            "sheet_id": s_idx,
            "jpg": str(jpg_path),
            "meta_json": str(meta_path),
            "out_json": str(out / f"distilled_sheet_{s_idx:02d}.json"),
            "plate_count": len(chunk),
            "sources": dict(Counter(x["source"] for x in chunk)),
        })

    manifest = {
        "ok": True,
        "out_dir": str(out),
        "wave": wave,
        "elapsed_sec": round(time.time() - t0, 2),
        "raw_by_source": raw_by_source,
        "raw_total": len(raw_items),
        "dropped": dict(dropped),
        "packed_plates": len(ordered),
        "packed_by_source": dict(Counter(x["source"] for x in ordered)),
        "sheet_count": len(sheets_meta),
        "sheets": sheets_meta,
    }
    (out / "wave_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifest


# ---------------------------------------------------------------------------
# 3. Commit subagent-distilled JSON sheets into LanceDB with SigLIP 2 text_vec
# ---------------------------------------------------------------------------

_VALID_FAMILIES = set(da.AESTHETIC_FAMILIES.keys()) - {"generic_slop"}


def commit_subagent_wave(
    *,
    wave_dir: str | Path,
    db_path: str | Path | None = None,
    max_slop_prob: float = 0.35,
    max_visual_slop_prob: float = 0.38,
    min_craft_score: float = 2.5,
    text_dup_ceiling: float = 0.90,
    visual_dup_ceiling: float = 0.90,
    checkpoint_path: Path | None = bulk.DEFAULT_CHECKPOINT_PATH,
) -> dict[str, Any]:
    """Validate subagent-distilled sheets, embed with SigLIP 2, dedup, and commit atomically into LanceDB."""
    t0 = time.time()
    wdir = Path(wave_dir).expanduser().resolve()
    manifest_p = wdir / "wave_manifest.json"
    if not manifest_p.is_file():
        raise FileNotFoundError(f"wave_manifest.json not found in {wdir}")
    manifest = json.loads(manifest_p.read_text(encoding="utf-8"))

    db = ddb.AestheticsDB(db_path, dim=siglip2.SIGLIP2_DIM)
    existing_rows: list[dict[str, Any]] = []
    if db.has_table():
        tbl = db.open_table()
        n_rows = tbl.count_rows()
        if n_rows > 0:
            existing_rows = (
                tbl.search()
                .select(["id", "kind", "has_image_vec", "text_vec", "image_vec"])
                .limit(n_rows)
                .to_list()
            )
    existing_ids = {r["id"] for r in existing_rows}
    img_index = bulk.FastCosineIndex([r["image_vec"] for r in existing_rows if r.get("has_image_vec")], dim=db.dim)
    text_index = bulk.FastCosineIndex(
        [r["text_vec"] for r in existing_rows if r.get("kind") in ("blueprint", "sref")], dim=db.dim
    )

    stats = Counter()
    candidates: list[dict[str, Any]] = []
    checkpoint_entries: list[dict[str, Any]] = []

    for sh in manifest.get("sheets") or []:
        meta_p = Path(sh["meta_json"])
        dist_p = Path(sh["out_json"])
        if not dist_p.is_file():
            stats["missing_distilled_sheet"] += 1
            continue
        meta_plates = {int(p["slot"]): p for p in json.loads(meta_p.read_text(encoding="utf-8")).get("plates") or []}
        raw_dist = json.loads(dist_p.read_text(encoding="utf-8"))
        dist_list = raw_dist if isinstance(raw_dist, list) else (raw_dist.get("plates") or raw_dist.get("styles") or [])

        for entry in dist_list:
            if not isinstance(entry, dict):
                continue
            slot = int(entry.get("slot") or 0)
            pm = meta_plates.get(slot)
            if not pm:
                stats["unknown_slot"] += 1
                continue

            accepted = bool(entry.get("accepted", True))
            p_vslop = float(entry.get("p_visual_slop", 0.08 if accepted else 0.90))
            p_slop = float(entry.get("p_slop", 0.06 if accepted else 0.90))
            p_leak = float(entry.get("p_subject_leakage", 0.08))
            p_mech = float(entry.get("p_mechanism", 0.90))
            v_craft = float(entry.get("visual_craft_score", entry.get("craft_score", 3.3)))
            craft = float(entry.get("craft_score", v_craft))

            if (not accepted) or p_slop > max_slop_prob or p_vslop > max_visual_slop_prob or craft < min_craft_score:
                stats["subagent_rejected_slop_or_low_craft"] += 1
                checkpoint_entries.append({
                    "key": pm["checkpoint_key"],
                    "dhash": pm["dhash"],
                    "status": "rejected_subagent_gate",
                    "reason": str(entry.get("reject_reason") or "slop_or_low_craft")[:120],
                })
                continue

            title = str(entry.get("title") or "").strip()
            prompt_text = str(entry.get("prompt_text") or "").strip()
            summary = str(entry.get("summary") or "").strip()
            ts = entry.get("text_sref") or {}
            if len(title) < 4 or len(prompt_text) < 60 or not isinstance(ts, dict):
                stats["invalid_schema_dropped"] += 1
                continue

            fam = str(entry.get("family") or "printmaking_archival").strip()
            if fam not in _VALID_FAMILIES:
                fam = "printmaking_archival"

            # Guard against boilerplate AI slop buzzwords sneaking into distilled prompts
            low_p = prompt_text.lower()
            if any(b in low_p for b in ("8k masterpiece", "trending on artstation", "ultra-detailed", "hyper-realistic")):
                stats["buzzword_guard_dropped"] += 1
                continue

            qual = max(
                0.0,
                min(1.0, (1.0 - p_slop) * (0.45 * min(1.0, craft / 4.0) + 0.35 * p_mech + 0.20 * (1.0 - p_leak))),
            )

            med = entry.get("medium") or [pm.get("medium_hint") or "visual-craft"]
            if isinstance(med, str):
                med = [med]
            invs = [str(x).strip() for x in (entry.get("invariants") or []) if str(x).strip()][:5]
            anti = [str(x).strip() for x in (entry.get("anti_slop") or []) if str(x).strip()][:5]
            sub = entry.get("substrate") or {}
            if not isinstance(sub, dict):
                sub = {}

            slug_src = str(entry.get("id_slug") or title)
            clean_slug = re.sub(r"[^a-z0-9]+", "-", slug_src.lower()).strip("-")[:48]
            base_id = f"sref/{clean_slug}" if clean_slug else pm["seed_id"]
            sid = bulk._slug_unique(base_id, existing_ids)
            existing_ids.add(sid)

            rec = {
                "id": sid,
                "kind": "sref" if entry.get("kind") != "blueprint" else "blueprint",
                "title": title[:110],
                "summary": (summary or prompt_text[:180])[:240],
                "family": fam,
                "predicted_family": fam,
                "medium": [str(m) for m in med[:5]],
                "aspect_ratios": [pm.get("aspect_ratio") or "3:4", "4:3", "9:16"],
                "typography_role": str(entry.get("typography_role") or "none"),
                "substrate": sub,
                "lineage": [pm["source"], "subagent-multimodal-distill", "siglip2-b16-224"],
                "source": pm["source"],
                "source_url": pm["source_url"],
                "license": pm["license"],
                "collection": "public-cc0",
                "prompt_text": prompt_text,
                "slots": entry.get("slots") if isinstance(entry.get("slots"), dict) else {"SUBJECT": {"type": "string", "default": "architectural object"}},
                "branch_rules": entry.get("branch_rules") if isinstance(entry.get("branch_rules"), dict) else {},
                "text_sref": {
                    "surface_physics": str(ts.get("surface_physics") or ""),
                    "lighting_geometry": str(ts.get("lighting_geometry") or ""),
                    "chroma_budget": str(ts.get("chroma_budget") or ""),
                    "composition_topology": str(ts.get("composition_topology") or ""),
                    "line_and_edge": str(ts.get("line_and_edge") or ""),
                    "anti_slop_exclusions": str(ts.get("anti_slop_exclusions") or ""),
                },
                "invariants": invs or ["Preserve authentic physical substrate texture and optical lighting geometry."],
                "anti_slop": anti or ["no glossy synthetic plastic CGI sheen", "no generic AI neon glow"],
                "palette_hexes": pm["palette_hexes"],
                "primary_hex": pm["primary_hex"],
                "primary_lab": pm["primary_lab"],
                "mean_luma": pm["mean_luma"],
                "contrast_std": pm["contrast_std"],
                "key_luminance": pm["key_luminance"],
                "scores": {
                    "p_slop": round(p_slop, 4),
                    "p_mechanism": round(p_mech, 4),
                    "p_subject_leakage": round(p_leak, 4),
                    "craft_score": round(craft, 4),
                    "quality_score": round(qual, 4),
                    "predicted_family": fam,
                },
                "image_scores": {
                    "p_visual_slop": round(p_vslop, 4),
                    "visual_craft_score": round(v_craft, 4),
                },
                "image_vec": pm["image_vec"],
                "thumb_webp": base64.b64decode(pm["thumb_webp_b64"]),
                "_checkpoint_key": pm["checkpoint_key"],
                "_dhash": pm["dhash"],
            }
            candidates.append(rec)

    if not candidates:
        bulk.append_checkpoint(checkpoint_path, checkpoint_entries)
        return {"ok": True, "committed_new": 0, "stats": dict(stats)}

    print(f"[Commit] Embedding {len(candidates)} distilled texts with Google SigLIP 2 B/16 224...", flush=True)
    model = siglip2.get_siglip2()
    tvecs = model.embed_texts([siglip2.format_style_for_siglip(c) for c in candidates], batch_size=32)

    to_commit: list[dict[str, Any]] = []
    by_source = Counter()
    by_family = Counter()
    for rec, tv in zip(candidates, tvecs):
        tv_list = tv.tolist()
        iv_list = rec["image_vec"]
        if img_index.max_sim(iv_list)[0] >= visual_dup_ceiling:
            stats["visual_dedup_dropped"] += 1
            checkpoint_entries.append({"key": rec["_checkpoint_key"], "dhash": rec["_dhash"], "status": "dup_visual"})
            continue
        if text_index.max_sim(tv_list)[0] >= text_dup_ceiling:
            stats["text_dedup_dropped"] += 1
            checkpoint_entries.append({"key": rec["_checkpoint_key"], "dhash": rec["_dhash"], "status": "dup_text"})
            continue
        rec["text_vec"] = tv_list
        ck = rec.pop("_checkpoint_key")
        dh = rec.pop("_dhash")
        img_index.add(iv_list)
        text_index.add(tv_list)
        to_commit.append(rec)
        by_source[rec["source"]] += 1
        by_family[rec["predicted_family"]] += 1
        checkpoint_entries.append({"key": ck, "dhash": dh, "status": "committed", "id": rec["id"]})

    if to_commit:
        db.upsert(to_commit)
        db.ensure_indexes(compact=True, prune_old_versions=True)
    bulk.append_checkpoint(checkpoint_path, checkpoint_entries)
    st = db.stats()

    return {
        "ok": True,
        "elapsed_sec": round(time.time() - t0, 2),
        "committed_new": len(to_commit),
        "committed_by_source": dict(by_source),
        "committed_by_family": dict(by_family),
        "dropped_stats": dict(stats),
        "db_total_after": st["total_styles"],
        "db_visual_after": st["with_image_vec_and_thumb"],
        "family_entropy_bits": st["family_entropy_bits"],
        "sample60_vendi_score": st["sample60_vendi_score"],
        "disk_mb": st["disk_mb"],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="dstack_aesthetics_subagent.py",
        description="Zero-API-cost SigLIP 2 re-embedding + 4x4 contact-sheet subagent distillation pipeline.",
    )
    ap.add_argument("--db", default=None, help="LanceDB path (default: ~/.dstack/aesthetics.lance).")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_re = sub.add_parser("reembed", help="Re-embed all existing LanceDB rows into unified 768-d Google SigLIP 2 space.")
    p_re.add_argument("--batch-text", type=int, default=32)
    p_re.add_argument("--batch-image", type=int, default=16)

    p_pk = sub.add_parser("pack", help="Harvest unseen CC0/Crello plates & pack into 4x4 subagent contact sheets.")
    p_pk.add_argument("--out-dir", required=True)
    p_pk.add_argument("--target", type=int, default=256)
    p_pk.add_argument("--crello", type=int, default=150)
    p_pk.add_argument("--chndm-design", type=int, default=110)
    p_pk.add_argument("--wellcome", type=int, default=80)
    p_pk.add_argument("--cma", type=int, default=80)
    p_pk.add_argument("--nga", type=int, default=80)
    p_pk.add_argument("--nasm", type=int, default=45)
    p_pk.add_argument("--saam", type=int, default=45)
    p_pk.add_argument("--wave", type=int, default=10)
    p_pk.add_argument("--workers", type=int, default=8)

    p_cm = sub.add_parser("commit", help="Validate subagent-distilled JSON sheets and commit into LanceDB.")
    p_cm.add_argument("--wave-dir", required=True)
    p_cm.add_argument("--max-slop", type=float, default=0.35)
    p_cm.add_argument("--min-craft", type=float, default=2.5)

    args = ap.parse_args(argv)
    if args.cmd == "reembed":
        res = reembed_db_siglip2(db_path=args.db, batch_size_text=args.batch_text, batch_size_image=args.batch_image)
    elif args.cmd == "pack":
        res = pack_subagent_wave(
            out_dir=args.out_dir,
            db_path=args.db,
            target_plates=args.target,
            crello_limit=args.crello,
            chndm_design_limit=args.chndm_design,
            wellcome_limit=args.wellcome,
            cma_limit=args.cma,
            nga_limit=args.nga,
            nasm_limit=args.nasm,
            saam_limit=args.saam,
            wave=args.wave,
            workers=args.workers,
        )
    elif args.cmd == "commit":
        res = commit_subagent_wave(
            wave_dir=args.wave_dir,
            db_path=args.db,
            max_slop_prob=args.max_slop,
            min_craft_score=args.min_craft,
        )
    else:
        return 2

    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
