#!/usr/bin/env python3
"""Legally Clean Bulk Visual Streamer & Pre-Distillation Gating Engine for AestheticsDB.

Scales ``~/.dstack/aesthetics.lance`` from hundreds to 5,000-50,000+ real visual styles
strictly from commercially clean, open-licensed visual archives (CC0 1.0, US Gov Public
Domain, and CDLA-Permissive-2.0 — with explicit opt-in required for NC research sets):

  1. Smithsonian Open Access CC0 S3 (``smithsonian-chndm`` Cooper Hewitt Design Museum,
     ``smithsonian-saam`` American Art, ``smithsonian-fsg`` Asian Art,
     ``smithsonian-nasm`` Air & Space, ``smithsonian-nmah`` American History) — ~300k+ CC0
  2. Cleveland Museum of Art Open Access CC0 (``cma-cc0``) — 41,907 CC0 artworks across
     9 stratified craft mediums (Print, Photograph, Textile, Ceramic, Drawing, Metalwork, ...)
  3. National Gallery of Art Open Data CC0 (``nga-cc0``) — 130,000+ CC0 works via DuckDB
     SQL join of objects.csv + published_images.csv and NGA IIIF delivery
  4. Hugging Face ``cyberagent/crello`` (``hf-crello``) — ~19,000 contemporary graphic design
     layouts (CDLA-Permissive-2.0) streamed via DuckDB httpfs columnar projection on preview.bytes
  5. Optional NC Research: Hugging Face ``PosterCraft/Poster100K`` (``hf-poster100k``,
     CC-BY-NC-SA-4.0, 100,000 posters) enabled ONLY when ``--include-nc-research`` is set.

Scale-optimized 5-stage pre-distillation funnel:
  Stage 0: Zero-cost Pillow decode + min-res + blank check + 64-bit dHash dedup + CIE Lab + WebP
  Stage 1: Gemini Embedding 2 ``image_vec`` + NumPy vectorized visual dedup (cos >= 0.88)
           BEFORE paying Vision Decision-2 or Gemini 4 Helium distillation tokens!
  Stage 2: Gemini Decision 2 pixel anti-slop & tactile craft gate (0 output tokens)
  Stage 3: Gemini 4 Helium (``gemini-4-helium``, thinking=LOW) subject-stripped Blueprint +
           6-slot Text-SREF distillation (or ``--visual-only`` for ultra-fast 50k indexing)
  Stage 4: Gemini Decision 2 text anti-slop + subject-leakage gate + NumPy text dedup
           + Decision 2 gray-zone [0.83, 0.88) pairwise arbiter
  Stage 5: Resumable JSONL checkpointing + atomic LanceDB merge_insert + ANN/BTree/FTS indexing
"""

from __future__ import annotations

import argparse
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

from PIL import Image

try:
    import numpy as np
except ImportError:  # pragma: no cover
    np = None  # type: ignore[assignment]

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import dstack_aesthetics as da  # noqa: E402
import dstack_aesthetics_db as ddb  # noqa: E402

UA = {"User-Agent": "dstack-aesthetics-bulk/1.0 (https://github.com/vamsiramakrishnan/dstack)"}
DEFAULT_CACHE_DIR = Path.home() / ".dstack" / "cache"
DEFAULT_CHECKPOINT_PATH = Path.home() / ".dstack" / "bulk_checkpoint.jsonl"

# Registry of legally clean visual sources with explicit license provenance.
BULK_SOURCE_REGISTRY: dict[str, dict[str, Any]] = {
    "smithsonian-chndm": {
        "title": "Smithsonian Cooper Hewitt National Design Museum",
        "license": "CC0 1.0 (Smithsonian Open Access)",
        "commercial_safe": True,
        "estimated_pool": 57000,
        "unit": "chndm",
    },
    "smithsonian-saam": {
        "title": "Smithsonian American Art Museum",
        "license": "CC0 1.0 (Smithsonian Open Access)",
        "commercial_safe": True,
        "estimated_pool": 28000,
        "unit": "saam",
    },
    "smithsonian-fsg": {
        "title": "Smithsonian National Museum of Asian Art",
        "license": "CC0 1.0 (Smithsonian Open Access)",
        "commercial_safe": True,
        "estimated_pool": 40000,
        "unit": "fsg",
    },
    "smithsonian-nasm": {
        "title": "Smithsonian National Air and Space Museum",
        "license": "CC0 1.0 (Smithsonian Open Access)",
        "commercial_safe": True,
        "estimated_pool": 12000,
        "unit": "nasm",
    },
    "smithsonian-nmah": {
        "title": "Smithsonian National Museum of American History",
        "license": "CC0 1.0 (Smithsonian Open Access)",
        "commercial_safe": True,
        "estimated_pool": 100000,
        "unit": "nmah",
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
    "smithsonian-chndm-design": {
        "title": "Smithsonian Cooper Hewitt Graphic, Poster, Packaging & Product Design",
        "license": "CC0 1.0 (Smithsonian Open Access)",
        "commercial_safe": True,
        "estimated_pool": 18000,
        "unit": "chndm",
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


# ---------------------------------------------------------------------------
# HTTP, Perceptual dHash, Checkpointing & Vectorized Math Helpers
# ---------------------------------------------------------------------------


def _http_get(url: str, *, timeout: int = 16, retries: int = 2) -> bytes:
    last_err: Exception | None = None
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, headers=UA)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except Exception as exc:
            last_err = exc
            if attempt < retries:
                time.sleep(0.45 * (attempt + 1))
    raise last_err or RuntimeError(f"GET failed: {url}")


def _http_get_json(url: str, *, timeout: int = 16, retries: int = 2) -> Any:
    return json.loads(_http_get(url, timeout=timeout, retries=retries).decode("utf-8"))


def compute_dhash64(img_bytes: bytes) -> str:
    """Compute a 64-bit horizontal gradient perceptual hash (dHash) for zero-cost pre-dedup."""
    with Image.open(io.BytesIO(img_bytes)) as raw:
        gray = raw.convert("L").resize((9, 8), Image.Resampling.BILINEAR)
        px = list(gray.get_flattened_data()) if hasattr(gray, "get_flattened_data") else list(gray.getdata())
    bits = 0
    for row in range(8):
        off = row * 9
        for col in range(8):
            bits = (bits << 1) | (1 if px[off + col] > px[off + col + 1] else 0)
    return f"{bits:016x}"


def _dhash_hamming(h1: str, h2: str) -> int:
    return (int(h1, 16) ^ int(h2, 16)).bit_count()


def load_checkpoint(path: Path | None) -> tuple[set[str], set[str]]:
    """Return (seen_keys, seen_dhashes) from a resumable JSONL checkpoint."""
    seen_keys: set[str] = set()
    seen_dhashes: set[str] = set()
    if not path or not path.is_file():
        return seen_keys, seen_dhashes
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
            if obj.get("key"):
                seen_keys.add(str(obj["key"]))
            if obj.get("dhash"):
                seen_dhashes.add(str(obj["dhash"]))
        except Exception:
            continue
    return seen_keys, seen_dhashes


def append_checkpoint(path: Path | None, entries: Sequence[dict[str, Any]]) -> None:
    if not path or not entries:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        for e in entries:
            fh.write(json.dumps(e, ensure_ascii=False) + "\n")


class FastCosineIndex:
    """Vectorized NumPy cosine max-similarity lookup (falls back cleanly to pure Python)."""

    def __init__(self, vectors: Sequence[Sequence[float]] | None = None, *, dim: int = da.DEFAULT_EMBED_DIM) -> None:
        self.dim = dim
        self._py_vecs: list[list[float]] = []
        self._mat: Any = None
        self._pending: list[list[float]] = []
        if vectors:
            self.extend(vectors)

    def __len__(self) -> int:
        return len(self._py_vecs)

    def _flush(self) -> None:
        if np is None or not self._pending:
            return
        block = np.asarray(self._pending, dtype=np.float32)
        norms = np.linalg.norm(block, axis=1, keepdims=True)
        norms = np.where(norms > 1e-12, norms, 1.0)
        block = block / norms
        self._mat = block if self._mat is None else np.vstack([self._mat, block])
        self._pending.clear()

    def add(self, vec: Sequence[float]) -> int:
        normed = da.l2_normalize(ddb._pad_vec(vec, self.dim))
        idx = len(self._py_vecs)
        self._py_vecs.append(normed)
        if np is not None:
            self._pending.append(normed)
            if len(self._pending) >= 64:
                self._flush()
        return idx

    def extend(self, vecs: Sequence[Sequence[float]]) -> None:
        for v in vecs:
            normed = da.l2_normalize(ddb._pad_vec(v, self.dim))
            self._py_vecs.append(normed)
            if np is not None:
                self._pending.append(normed)
        self._flush()

    def max_sim(self, vec: Sequence[float]) -> tuple[float, int]:
        if not self._py_vecs:
            return (-1.0, -1)
        q = da.l2_normalize(ddb._pad_vec(vec, self.dim))
        if np is not None:
            self._flush()
            qv = np.asarray(q, dtype=np.float32)
            sims = self._mat @ qv
            best_idx = int(np.argmax(sims))
            return (float(sims[best_idx]), best_idx)
        best_s = -1.0
        best_i = -1
        for i, pv in enumerate(self._py_vecs):
            s = sum(a * b for a, b in zip(q, pv))
            if s > best_s:
                best_s = s
                best_i = i
        return (best_s, best_i)


# ---------------------------------------------------------------------------
# Connector 1: Smithsonian Open Access CC0 S3 (256 NDJSON shards per unit)
# ---------------------------------------------------------------------------


def _strided_hex_shards(count: int, *, offset: int = 0) -> list[str]:
    """Pick evenly strided shards from 00..ff so every run covers the full collection."""
    n = max(1, min(256, count))
    step = max(1, 256 // n)
    out: list[str] = []
    for i in range(n):
        idx = (offset + i * step) % 256
        out.append(f"{idx:02x}")
    return out


def stream_smithsonian_cc0(
    unit: str = "chndm",
    *,
    limit: int = 80,
    max_per_type: int = 8,
    shard_count: int = 12,
    shard_offset: int = 0,
    seen_keys: set[str] | None = None,
    workers: int = 8,
) -> list[dict[str, Any]]:
    """Stream strictly CC0 visual objects from Smithsonian Open Access S3 NDJSON shards."""
    source_tag = f"smithsonian-{unit}"
    seen = seen_keys or set()
    shards = _strided_hex_shards(shard_count, offset=shard_offset)

    # Prefer diverse design/visual object types and avoid pure text/documents
    skip_types = {"manuscript", "letter", "correspondence", "archival material", "pamphlet", "document"}
    type_counts: Counter[str] = Counter()
    candidates: list[dict[str, Any]] = []
    target_meta = int(limit * 1.8) + 12

    for sh in shards:
        if len(candidates) >= target_meta:
            break
        url = f"https://smithsonian-open-access.s3-us-west-2.amazonaws.com/metadata/edan/{unit}/{sh}.txt"
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=18) as resp:
                for raw_line in resp:
                    if len(candidates) >= target_meta:
                        break
                    try:
                        doc = json.loads(raw_line)
                    except Exception:
                        continue
                    dnr = (doc.get("content") or {}).get("descriptiveNonRepeating") or {}
                    media = ((dnr.get("online_media") or {}).get("media")) or []
                    if not media:
                        continue
                    m0 = media[0]
                    if ((m0.get("usage") or {}).get("access") or "").upper() != "CC0":
                        continue
                    img_base = str(m0.get("content") or m0.get("thumbnail") or "").strip()
                    if not img_base.startswith("http"):
                        continue
                    rec_id = str(doc.get("id") or dnr.get("record_ID") or m0.get("idsId") or "")
                    ckey = f"{source_tag}:{rec_id or img_base}"
                    if ckey in seen:
                        continue

                    idx_st = (doc.get("content") or {}).get("indexedStructured") or {}
                    obj_types = [str(x) for x in (idx_st.get("object_type") or []) if x]
                    primary_type = obj_types[0] if obj_types else "artifact"
                    if primary_type.lower() in skip_types:
                        continue
                    if type_counts[primary_type] >= max_per_type:
                        continue

                    title = str(((dnr.get("title") or {}).get("content")) or primary_type)[:110]
                    notes = (doc.get("content") or {}).get("freetext") or {}
                    phys = " ".join(
                        str(x.get("content", ""))
                        for x in (notes.get("physicalDescription") or [])[:2]
                        if isinstance(x, dict)
                    )[:100]
                    dl_url = img_base + ("&max=640" if "?" in img_base else "?max=640")
                    type_counts[primary_type] += 1
                    candidates.append({
                        "checkpoint_key": ckey,
                        "source": source_tag,
                        "source_url": str(dnr.get("record_link") or img_base),
                        "license": "CC0 1.0 (Smithsonian Open Access)",
                        "title_hint": f"{primary_type}: {title}" + (f" ({phys})" if phys else ""),
                        "medium_hint": primary_type,
                        "dl_url": dl_url,
                    })
        except Exception:
            continue

    def _dl(cand: dict[str, Any]) -> dict[str, Any] | None:
        try:
            raw = _http_get(cand["dl_url"], timeout=14, retries=1)
            h = hashlib.blake2b(raw[:4096], digest_size=6).hexdigest()
            return {
                "seed_id": f"{source_tag}/{h}",
                "checkpoint_key": cand["checkpoint_key"],
                "source": cand["source"],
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
        for res in ex.map(_dl, candidates):
            if res and res["seed_id"] not in seen_ids:
                seen_ids.add(res["seed_id"])
                out.append(res)
                if len(out) >= limit:
                    break
    return out


# ---------------------------------------------------------------------------
# Connector 2: Cleveland Museum of Art Open Access CC0 (41,907 works)
# ---------------------------------------------------------------------------

CMA_STRATA: list[str] = [
    "Print",
    "Photograph",
    "Textile",
    "Ceramic",
    "Drawing",
    "Metalwork",
    "Sculpture",
    "Glass",
    "Enamel",
]


def stream_cma_cc0(
    *,
    limit: int = 80,
    skip_offset: int = 0,
    seen_keys: set[str] | None = None,
    workers: int = 8,
) -> list[dict[str, Any]]:
    """Stream strictly CC0 works from Cleveland Museum of Art stratified across craft mediums."""
    seen = seen_keys or set()
    per_type = max(4, math.ceil((limit * 1.4) / len(CMA_STRATA)))
    candidates: list[dict[str, Any]] = []

    for idx, tp in enumerate(CMA_STRATA):
        # Stride skip across collections so each wave taps fresh eras/regions
        skip = (skip_offset + idx * 17) % 1800
        url = (
            "https://openaccess-api.clevelandart.org/api/artworks/"
            f"?has_image=1&cc0=1&type={urllib.parse.quote(tp)}&limit={per_type}&skip={skip}"
        )
        try:
            data = _http_get_json(url, timeout=16, retries=2)
        except Exception:
            continue
        for item in data.get("data") or []:
            web = ((item.get("images") or {}).get("web") or {}).get("url")
            if not web:
                continue
            acc = str(item.get("accession_number") or item.get("id") or web)
            ckey = f"cma-cc0:{acc}"
            if ckey in seen:
                continue
            title = str(item.get("title") or tp)[:90]
            tech = str(item.get("technique") or "")[:70]
            candidates.append({
                "checkpoint_key": ckey,
                "source": "cma-cc0",
                "source_url": str(item.get("url") or web),
                "license": "CC0 1.0 (Cleveland Museum of Art)",
                "title_hint": f"{tp}: {title}" + (f" [{tech}]" if tech else ""),
                "medium_hint": tp,
                "dl_url": web,
            })

    # Interleave across strata so early truncation stays balanced
    by_med: dict[str, list[dict[str, Any]]] = {}
    for c in candidates:
        by_med.setdefault(c["medium_hint"], []).append(c)
    interleaved: list[dict[str, Any]] = []
    max_len = max((len(v) for v in by_med.values()), default=0)
    for i in range(max_len):
        for tp in CMA_STRATA:
            arr = by_med.get(tp) or []
            if i < len(arr):
                interleaved.append(arr[i])

    def _dl(cand: dict[str, Any]) -> dict[str, Any] | None:
        try:
            raw = _http_get(cand["dl_url"], timeout=15, retries=1)
            h = hashlib.blake2b(raw[:4096], digest_size=6).hexdigest()
            return {
                "seed_id": f"cma-cc0/{h}",
                "checkpoint_key": cand["checkpoint_key"],
                "source": "cma-cc0",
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
        for res in ex.map(_dl, interleaved[: int(limit * 1.5)]):
            if res and res["seed_id"] not in seen_ids:
                seen_ids.add(res["seed_id"])
                out.append(res)
                if len(out) >= limit:
                    break
    return out


# ---------------------------------------------------------------------------
# Connector 3: National Gallery of Art Open Data CC0 (130,000+ works, DuckDB)
# ---------------------------------------------------------------------------

NGA_IMAGES_CSV_URL = "https://raw.githubusercontent.com/NationalGalleryOfArt/opendata/main/data/published_images.csv"
NGA_OBJECTS_CSV_URL = "https://raw.githubusercontent.com/NationalGalleryOfArt/opendata/main/data/objects.csv"


def _ensure_nga_cache(cache_dir: Path) -> tuple[Path, Path]:
    """Download NGA CC0 metadata CSVs once into local cache for instant DuckDB stratification."""
    nga_dir = cache_dir / "nga"
    nga_dir.mkdir(parents=True, exist_ok=True)
    img_csv = nga_dir / "published_images.csv"
    obj_csv = nga_dir / "objects.csv"
    for target, url in ((img_csv, NGA_IMAGES_CSV_URL), (obj_csv, NGA_OBJECTS_CSV_URL)):
        if not target.is_file() or target.stat().st_size < 1_000_000:
            tmp = target.with_suffix(".tmp")
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=60) as resp, tmp.open("wb") as fh:
                while True:
                    chunk = resp.read(1 << 18)
                    if not chunk:
                        break
                    fh.write(chunk)
            tmp.replace(target)
    return img_csv, obj_csv


def stream_nga_cc0(
    *,
    limit: int = 80,
    cache_dir: Path = DEFAULT_CACHE_DIR,
    wave_seed: int = 0,
    seen_keys: set[str] | None = None,
    workers: int = 8,
) -> list[dict[str, Any]]:
    """Stream strictly CC0 works from NGA Open Data using DuckDB SQL stratification + NGA IIIF."""
    import duckdb

    seen = seen_keys or set()
    img_csv, obj_csv = _ensure_nga_cache(cache_dir)
    con = duckdb.connect()
    target_classes = (
        "Photograph",
        "Print",
        "Drawing",
        "Index of American Design",
        "Decorative Art",
        "Sculpture",
        "Painting",
        "Portfolio",
    )
    per_cls = max(5, math.ceil((limit * 1.6) / len(target_classes)))
    cls_sql = ", ".join(f"'{c}'" for c in target_classes)
    # Deterministic hash ordering shifted by wave_seed so each wave picks non-overlapping strata!
    query = f"""
    WITH joined AS (
        SELECT
            i.uuid,
            i.iiifurl,
            o.objectid,
            COALESCE(o.title, '') AS title,
            COALESCE(o.classification, 'Artwork') AS classification,
            COALESCE(o.medium, '') AS medium,
            ROW_NUMBER() OVER (
                PARTITION BY o.classification
                ORDER BY hash(i.uuid || ':{wave_seed}')
            ) AS rn
        FROM read_csv_auto('{img_csv.as_posix()}', ignore_errors=true) i
        JOIN read_csv_auto('{obj_csv.as_posix()}', ignore_errors=true) o
          ON CAST(i.depictstmsobjectid AS VARCHAR) = CAST(o.objectid AS VARCHAR)
        WHERE CAST(i.openaccess AS VARCHAR) = '1'
          AND i.iiifurl IS NOT NULL
          AND TRY_CAST(i.width AS INTEGER) >= 512
          AND TRY_CAST(i.height AS INTEGER) >= 512
          AND i.viewtype = 'primary'
          AND o.classification IN ({cls_sql})
    )
    SELECT uuid, iiifurl, objectid, title, classification, medium
    FROM joined
    WHERE rn <= {per_cls}
    ORDER BY rn, classification
    """
    rows = con.execute(query).fetchall()
    con.close()

    candidates: list[dict[str, Any]] = []
    for uuid, iiifurl, obj_id, title, cls, med in rows:
        ckey = f"nga-cc0:{uuid}"
        if ckey in seen:
            continue
        dl_url = str(iiifurl).rstrip("/") + "/full/!640,640/0/default.jpg"
        candidates.append({
            "checkpoint_key": ckey,
            "source": "nga-cc0",
            "source_url": f"https://www.nga.gov/collection/art-object-page.{obj_id}.html",
            "license": "CC0 1.0 (National Gallery of Art)",
            "title_hint": f"{cls}: {str(title)[:85]}" + (f" [{str(med)[:55]}]" if med else ""),
            "medium_hint": str(cls),
            "dl_url": dl_url,
        })

    def _dl(cand: dict[str, Any]) -> dict[str, Any] | None:
        try:
            raw = _http_get(cand["dl_url"], timeout=15, retries=1)
            h = hashlib.blake2b(raw[:4096], digest_size=6).hexdigest()
            return {
                "seed_id": f"nga-cc0/{h}",
                "checkpoint_key": cand["checkpoint_key"],
                "source": "nga-cc0",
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
        for res in ex.map(_dl, candidates[: int(limit * 1.5)]):
            if res and res["seed_id"] not in seen_ids:
                seen_ids.add(res["seed_id"])
                out.append(res)
                if len(out) >= limit:
                    break
    return out


# ---------------------------------------------------------------------------
# Connector 4: HF cyberagent/crello via DuckDB httpfs Columnar Projection
# ---------------------------------------------------------------------------


def stream_hf_crello_duckdb(
    *,
    limit: int = 80,
    shard_offset: int = 0,
    seen_keys: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Stream contemporary graphic design previews from cyberagent/crello (CDLA-Permissive-2.0).

    Uses DuckDB httpfs columnar projection on ``preview.bytes`` so raw layer blobs (~70% of
    each Parquet file) are never transferred over the network.
    """
    import duckdb

    seen = seen_keys or set()
    tree = _http_get_json("https://huggingface.co/api/datasets/cyberagent/crello/tree/main/data", timeout=16)
    shards = sorted(f["path"] for f in tree if str(f.get("path", "")).endswith(".parquet"))
    if not shards:
        return []

    con = duckdb.connect()
    con.execute("INSTALL httpfs; LOAD httpfs;")

    out: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    # Read from strided shards starting at shard_offset; each shard has ~493 designs across 5 row groups.
    n_shards_needed = max(1, math.ceil((limit * 1.4) / 220))
    for i in range(min(n_shards_needed + 1, len(shards))):
        if len(out) >= limit:
            break
        shard = shards[(shard_offset + i * 3) % len(shards)]
        url = f"https://huggingface.co/datasets/cyberagent/crello/resolve/main/{shard}"
        need = int((limit - len(out)) * 1.6) + 15
        # Filter to poster/editorial/cover aspect ratios (avoid ultra-thin leaderboard ad banners)
        sql = f"""
        SELECT id, title, keywords, canvas_width, canvas_height, preview.bytes AS img_bytes
        FROM read_parquet('{url}')
        WHERE preview.bytes IS NOT NULL
          AND canvas_width >= 400 AND canvas_height >= 400
          AND (CAST(canvas_width AS DOUBLE) / GREATEST(1, canvas_height)) BETWEEN 0.45 AND 2.1
        LIMIT {need}
        """
        try:
            rows = con.execute(sql).fetchall()
        except Exception:
            continue
        for cid, title, kws, _cw, _ch, blob in rows:
            ckey = f"hf-crello:{cid}"
            if ckey in seen or not blob:
                continue
            raw = bytes(blob)
            h = hashlib.blake2b(raw[:4096], digest_size=6).hexdigest()
            sid = f"hf-crello/{h}"
            if sid in seen_ids:
                continue
            seen_ids.add(sid)
            kw_str = ", ".join(str(k) for k in (kws or [])[:5])
            out.append({
                "seed_id": sid,
                "checkpoint_key": ckey,
                "source": "hf-crello",
                "source_url": f"hf://datasets/cyberagent/crello/{shard}#{cid}",
                "license": "CDLA-Permissive-2.0 (cyberagent/crello)",
                "title_hint": f"Graphic layout: {str(title or 'poster')[:80]}" + (f" ({kw_str})" if kw_str else ""),
                "medium_hint": "graphic-design-layout",
                "img_bytes": raw,
            })
            if len(out) >= limit:
                break
    con.close()
    return out


def stream_hf_poster100k_duckdb(
    *,
    limit: int = 100,
    shard_index: int = 0,
    seen_keys: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Opt-in NC-Research connector for PosterCraft/Poster100K (CC-BY-NC-SA-4.0) via DuckDB Parquet."""
    import duckdb

    seen = seen_keys or set()
    tree = _http_get_json("https://huggingface.co/api/datasets/PosterCraft/Poster100K/tree/main/data", timeout=16)
    shards = sorted(f["path"] for f in tree if str(f.get("path", "")).endswith(".parquet"))
    if not shards:
        return []
    shard = shards[shard_index % len(shards)]
    url = f"https://huggingface.co/datasets/PosterCraft/Poster100K/resolve/main/{shard}"
    con = duckdb.connect()
    con.execute("INSTALL httpfs; LOAD httpfs;")
    rows = con.execute(
        f"SELECT image, caption, file_name FROM read_parquet('{url}') WHERE image IS NOT NULL LIMIT {int(limit * 1.3)}"
    ).fetchall()
    con.close()

    out: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for blob, cap, fname in rows:
        raw = bytes(blob)
        h = hashlib.blake2b(raw[:4096], digest_size=6).hexdigest()
        ckey = f"hf-poster100k:{fname or h}"
        if ckey in seen:
            continue
        sid = f"hf-poster100k/{h}"
        if sid in seen_ids:
            continue
        seen_ids.add(sid)
        out.append({
            "seed_id": sid,
            "checkpoint_key": ckey,
            "source": "hf-poster100k",
            "source_url": f"hf://datasets/PosterCraft/Poster100K/{shard}#{fname or h}",
            "license": "CC-BY-NC-SA-4.0 (PosterCraft/Poster100K)",
            "title_hint": str(cap or "Contemporary graphic poster")[:120],
            "medium_hint": "contemporary-poster",
            "img_bytes": raw,
        })
        if len(out) >= limit:
            break
    return out


# ---------------------------------------------------------------------------
# Gap-Filler Connectors: Cooper Hewitt Design, Wellcome CC0, LoC HABS, Openverse CC0
# ---------------------------------------------------------------------------

CHNDM_DESIGN_KEYWORDS: tuple[str, ...] = (
    "poster",
    "graphic",
    "packaging",
    "package",
    "book cover",
    "book jacket",
    "typography",
    "typeface",
    "brochure",
    "catalogue",
    "label",
    "industrial",
    "product",
    "lamp",
    "lighting",
    "clock",
    "radio",
    "camera",
    "chair",
    "teapot",
    "bottle",
    "vessel",
    "signage",
)


def stream_smithsonian_chndm_design(
    *,
    limit: int = 60,
    shard_count: int = 48,
    shard_offset: int = 0,
    seen_keys: set[str] | None = None,
    workers: int = 8,
) -> list[dict[str, Any]]:
    """Stream strictly CC0 Cooper Hewitt graphic, poster, packaging, typography & industrial product designs."""
    seen = seen_keys or set()
    shards = _strided_hex_shards(shard_count, offset=shard_offset)
    type_counts: Counter[str] = Counter()
    candidates: list[dict[str, Any]] = []
    target_meta = int(limit * 1.8) + 12
    max_per_bucket = max(5, limit // 5)

    for sh in shards:
        if len(candidates) >= target_meta:
            break
        url = f"https://smithsonian-open-access.s3-us-west-2.amazonaws.com/metadata/edan/chndm/{sh}.txt"
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=18) as resp:
                for raw_line in resp:
                    if len(candidates) >= target_meta:
                        break
                    try:
                        doc = json.loads(raw_line)
                    except Exception:
                        continue
                    dnr = (doc.get("content") or {}).get("descriptiveNonRepeating") or {}
                    media = ((dnr.get("online_media") or {}).get("media")) or []
                    if not media:
                        continue
                    m0 = media[0]
                    if ((m0.get("usage") or {}).get("access") or "").upper() != "CC0":
                        continue
                    img_base = str(m0.get("content") or m0.get("thumbnail") or "").strip()
                    if not img_base.startswith("http"):
                        continue

                    idx_st = (doc.get("content") or {}).get("indexedStructured") or {}
                    obj_types = [str(x) for x in (idx_st.get("object_type") or []) if x]
                    topics = [str(x) for x in (idx_st.get("topic") or []) if x]
                    title = str(((dnr.get("title") or {}).get("content")) or "")[:110]
                    haystack = " ".join([*obj_types, *topics, title]).lower()
                    matched_kw = next((kw for kw in CHNDM_DESIGN_KEYWORDS if kw in haystack), None)
                    if not matched_kw:
                        continue

                    rec_id = str(doc.get("id") or dnr.get("record_ID") or m0.get("idsId") or "")
                    ckey = f"smithsonian-chndm-design:{rec_id or img_base}"
                    if ckey in seen or f"smithsonian-chndm:{rec_id or img_base}" in seen:
                        continue
                    if type_counts[matched_kw] >= max_per_bucket:
                        continue

                    primary_type = obj_types[0] if obj_types else matched_kw.title()
                    dl_url = img_base + ("&max=640" if "?" in img_base else "?max=640")
                    type_counts[matched_kw] += 1
                    candidates.append({
                        "checkpoint_key": ckey,
                        "source": "smithsonian-chndm-design",
                        "source_url": str(dnr.get("record_link") or img_base),
                        "license": "CC0 1.0 (Smithsonian Open Access)",
                        "title_hint": f"{primary_type}: {title}",
                        "medium_hint": matched_kw,
                        "dl_url": dl_url,
                    })
        except Exception:
            continue

    def _dl(cand: dict[str, Any]) -> dict[str, Any] | None:
        try:
            raw = _http_get(cand["dl_url"], timeout=14, retries=1)
            h = hashlib.blake2b(raw[:4096], digest_size=6).hexdigest()
            return {
                "seed_id": f"smithsonian-chndm-design/{h}",
                "checkpoint_key": cand["checkpoint_key"],
                "source": cand["source"],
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
        for res in ex.map(_dl, candidates):
            if res and res["seed_id"] not in seen_ids:
                seen_ids.add(res["seed_id"])
                out.append(res)
                if len(out) >= limit:
                    break
    return out


WELLCOME_QUERIES: tuple[str, ...] = (
    "botanical engraving",
    "astronomy diagram",
    "vintage poster",
    "apothecary ceramic jar",
    "anatomy colour lithograph",
    "architectural blueprint plan",
    "alchemical woodcut",
    "microscope specimen plate",
)


def stream_wellcome_cc0(
    *,
    limit: int = 60,
    wave: int = 0,
    seen_keys: set[str] | None = None,
    workers: int = 8,
) -> list[dict[str, Any]]:
    """Stream strictly CC0 / Public Domain Mark scientific, botanical & poster plates from Wellcome Collection."""
    seen = seen_keys or set()
    candidates: list[dict[str, Any]] = []
    per_q = max(8, math.ceil((limit * 2.0) / len(WELLCOME_QUERIES)))
    page = (wave % 12) + 1

    for q in WELLCOME_QUERIES:
        url = (
            "https://api.wellcomecollection.org/catalogue/v2/images"
            f"?query={urllib.parse.quote(q)}&pageSize={min(50, per_q * 2)}&page={page}"
        )
        try:
            data = _http_get_json(url, timeout=16, retries=2)
        except Exception:
            continue
        added_q = 0
        for item in data.get("results") or []:
            thumb = item.get("thumbnail") or {}
            lic_id = str((thumb.get("license") or {}).get("id") or "").lower()
            if lic_id not in ("cc0", "pdm"):
                continue
            turl = str(thumb.get("url") or "").strip()
            if not turl.startswith("http"):
                continue
            wid = str(item.get("id") or turl)
            ckey = f"wellcome-cc0:{wid}"
            if ckey in seen:
                continue
            # Wellcome API returns IIIF info.json URLs; resolve to crisp 640px JPEG endpoints
            if turl.endswith("/info.json"):
                base_iiif = turl[: -len("/info.json")]
                dl_url = f"{base_iiif}/full/640,/0/default.jpg"
                fb_url = f"{base_iiif}/full/400,/0/default.jpg"
            else:
                dl_url = re.sub(r"/full/[^/]+/0/default\.jpg", "/full/640,/0/default.jpg", turl)
                fb_url = turl
            src_title = str((item.get("source") or {}).get("title") or q)[:100]
            candidates.append({
                "checkpoint_key": ckey,
                "source": "wellcome-cc0",
                "source_url": f"https://wellcomecollection.org/works/{(item.get('source') or {}).get('id', wid)}",
                "license": f"{lic_id.upper()} (Wellcome Collection)",
                "title_hint": f"Wellcome {q.split()[0]}: {src_title}",
                "medium_hint": q.split()[0],
                "dl_url": dl_url,
                "fallback_url": fb_url,
            })
            added_q += 1
            if added_q >= per_q:
                break

    def _dl(cand: dict[str, Any]) -> dict[str, Any] | None:
        raw: bytes | None = None
        for u in (cand["dl_url"], cand["fallback_url"]):
            try:
                raw = _http_get(u, timeout=15, retries=1)
                break
            except Exception:
                continue
        if not raw:
            return None
        h = hashlib.blake2b(raw[:4096], digest_size=6).hexdigest()
        return {
            "seed_id": f"wellcome-cc0/{h}",
            "checkpoint_key": cand["checkpoint_key"],
            "source": "wellcome-cc0",
            "source_url": cand["source_url"],
            "license": cand["license"],
            "title_hint": cand["title_hint"][:140],
            "medium_hint": cand["medium_hint"],
            "img_bytes": raw,
        }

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


LOC_HABS_QUERIES: tuple[str, ...] = (
    "measured drawing elevation",
    "modernist concrete facade",
    "steel bridge truss engineering",
    "staircase geometric interior",
    "industrial factory skylight",
    "lighthouse stone masonry",
    "observatory dome architecture",
    "art deco theater lobby",
)


def stream_loc_habs(
    *,
    limit: int = 50,
    wave: int = 0,
    seen_keys: set[str] | None = None,
    workers: int = 8,
) -> list[dict[str, Any]]:
    """Stream US Government Public Domain architectural drawings & photos from Library of Congress HABS/HAER."""
    seen = seen_keys or set()
    candidates: list[dict[str, Any]] = []
    per_q = max(6, math.ceil((limit * 1.8) / len(LOC_HABS_QUERIES)))
    page = (wave % 12) + 1

    for q in LOC_HABS_QUERIES:
        url = (
            "https://www.loc.gov/pictures/search/"
            f"?q={urllib.parse.quote(q)}&co=hh&fo=json&c={min(40, per_q * 2)}&sp={page}"
        )
        try:
            data = _http_get_json(url, timeout=16, retries=2)
        except Exception:
            continue
        added_q = 0
        for item in data.get("results") or []:
            img = item.get("image") or {}
            full_u = str(img.get("full") or img.get("thumb") or "").strip()
            if not full_u:
                continue
            if full_u.startswith("//"):
                full_u = "https:" + full_u
            if not full_u.startswith("http"):
                continue
            pk = str(item.get("pk") or item.get("call_number") or full_u)
            ckey = f"loc-habs:{pk}"
            if ckey in seen:
                continue
            title = str(item.get("title") or q)[:100]
            link_item = str((item.get("links") or {}).get("item") or full_u)
            if link_item.startswith("//"):
                link_item = "https:" + link_item
            candidates.append({
                "checkpoint_key": ckey,
                "source": "loc-habs",
                "source_url": link_item,
                "license": "Public Domain (US Gov / LoC HABS)",
                "title_hint": f"HABS architectural: {title}",
                "medium_hint": "architectural-survey",
                "dl_url": full_u,
            })
            added_q += 1
            if added_q >= per_q:
                break

    def _dl(cand: dict[str, Any]) -> dict[str, Any] | None:
        try:
            raw = _http_get(cand["dl_url"], timeout=15, retries=1)
            h = hashlib.blake2b(raw[:4096], digest_size=6).hexdigest()
            return {
                "seed_id": f"loc-habs/{h}",
                "checkpoint_key": cand["checkpoint_key"],
                "source": "loc-habs",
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


OPENVERSE_QUERIES: tuple[str, ...] = (
    "brutalist concrete architecture shadow",
    "cinematic night fog street lighting",
    "minimalist industrial design object",
    "architectural typography signage facade",
    "editorial magazine grid typography",
)


def stream_openverse_cc0(
    *,
    limit: int = 50,
    wave: int = 0,
    seen_keys: set[str] | None = None,
    workers: int = 8,
) -> list[dict[str, Any]]:
    """Stream strictly CC0 / Public Domain Mark contemporary architecture, lighting & industrial photos via Openverse."""
    seen = seen_keys or set()
    candidates: list[dict[str, Any]] = []
    per_q = max(6, math.ceil((limit * 1.8) / len(OPENVERSE_QUERIES)))
    page = (wave % 4) + 1

    tok = os.environ.get("OPENVERSE_ACCESS_TOKEN", "").strip()
    headers = dict(UA)
    if tok:
        headers["Authorization"] = f"Bearer {tok}"

    for q_idx, q in enumerate(OPENVERSE_QUERIES):
        if q_idx > 0 and not tok:
            time.sleep(0.8)
        url = (
            "https://api.openverse.org/v1/images/"
            f"?q={urllib.parse.quote(q)}&license=cc0,pdm&page_size={min(20, per_q * 2)}&page={page}"
        )
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=16) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except Exception:
            continue
        added_q = 0
        for item in data.get("results") or []:
            lic = str(item.get("license") or "").lower()
            if lic not in ("cc0", "pdm"):
                continue
            thumb_u = str(item.get("thumbnail") or "").strip()
            orig_u = str(item.get("url") or "").strip()
            dl_u = thumb_u if thumb_u.startswith("http") else orig_u
            if not dl_u.startswith("http"):
                continue
            oid = str(item.get("id") or dl_u)
            ckey = f"openverse-cc0:{oid}"
            if ckey in seen:
                continue
            title = str(item.get("title") or q)[:95]
            candidates.append({
                "checkpoint_key": ckey,
                "source": "openverse-cc0",
                "source_url": str(item.get("foreign_landing_url") or orig_u or dl_u),
                "license": f"{lic.upper()} (Openverse)",
                "title_hint": f"Contemporary {q.split()[0]}: {title}",
                "medium_hint": q.split()[0],
                "dl_url": dl_u,
                "fallback_url": orig_u if orig_u.startswith("http") else dl_u,
            })
            added_q += 1
            if added_q >= per_q:
                break

    def _dl(cand: dict[str, Any]) -> dict[str, Any] | None:
        raw: bytes | None = None
        for u in (cand["dl_url"], cand["fallback_url"]):
            try:
                raw = _http_get(u, timeout=14, retries=1)
                break
            except Exception:
                continue
        if not raw:
            return None
        h = hashlib.blake2b(raw[:4096], digest_size=6).hexdigest()
        return {
            "seed_id": f"openverse-cc0/{h}",
            "checkpoint_key": cand["checkpoint_key"],
            "source": "openverse-cc0",
            "source_url": cand["source_url"],
            "license": cand["license"],
            "title_hint": cand["title_hint"][:140],
            "medium_hint": cand["medium_hint"],
            "img_bytes": raw,
        }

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
# 5-Stage Pre-Distillation Gating, Clustering & Checkpointed Ingestion Engine
# ---------------------------------------------------------------------------


def _slug_unique(base_id: str, existing_ids: set[str]) -> str:
    clean = re.sub(r"[^a-z0-9/_-]+", "-", base_id.lower().strip()).strip("-")
    if "/" not in clean:
        clean = f"sref/{clean}"
    if clean not in existing_ids:
        return clean
    n = 2
    while f"{clean}-{n}" in existing_ids:
        n += 1
    return f"{clean}-{n}"


def _farthest_point_select(
    items: list[dict[str, Any]],
    *,
    budget: int,
    existing_index: FastCosineIndex,
    vec_key: str = "image_vec",
) -> list[dict[str, Any]]:
    """Select the maximally spread ``budget`` visual plates away from existing DB + each other."""
    if budget <= 0 or len(items) <= budget:
        return items
    # Score initial min-distance to existing DB so the anchor itself fills the biggest gap
    dists_to_existing = [1.0 - max(0.0, existing_index.max_sim(it[vec_key])[0]) for it in items]
    first_idx = max(range(len(items)), key=lambda i: dists_to_existing[i])
    selected = [items[first_idx]]
    chosen_mask = [False] * len(items)
    chosen_mask[first_idx] = True

    # Maintain running minimum distance to (existing DB U selected) in O(N * budget)
    min_dists = list(dists_to_existing)
    while len(selected) < budget:
        last_v = selected[-1][vec_key]
        best_i = -1
        best_d = -1.0
        for i, it in enumerate(items):
            if chosen_mask[i]:
                continue
            d = 1.0 - da.cosine_sim(it[vec_key], last_v)
            if d < min_dists[i]:
                min_dists[i] = d
            if min_dists[i] > best_d:
                best_d = min_dists[i]
                best_i = i
        if best_i < 0:
            break
        chosen_mask[best_i] = True
        selected.append(items[best_i])
    return selected


def estimate_scale_economics(
    funnel: dict[str, Any],
    decision_input_tokens: int,
    visual_survivors: int,
    distill_usage: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Project real Decision-2 cost, distillation token volume, & disk footprint to 1k-50k visual styles."""
    raw = max(1, int(funnel.get("raw_streamed", 0)))
    committed = max(1, int(funnel.get("committed_new", 0)))
    yield_rate = committed / raw
    dec_tok_per_committed = decision_input_tokens / committed
    dec_cost_per_1k_committed = (dec_tok_per_committed * 1000.0 / 1_000_000.0) * 0.10

    du = distill_usage or {}
    d_in = int(du.get("input_tokens", 0))
    d_th = int(du.get("thoughts_tokens", 0))
    d_out = int(du.get("output_tokens", 0))
    d_in_per_committed = d_in / committed
    d_out_total_per_committed = (d_th + d_out) / committed
    # LanceDB storage: 2x 768*4B float32 (~6 KB) + 320px WebP (~12 KB) + JSON + indexes ≈ 24 KB/row
    mb_per_1k = 24.0

    projections = {}
    for target in (1000, 5000, 10000, 50000):
        raw_needed = int(math.ceil(target / max(0.05, yield_rate)))
        projections[str(target)] = {
            "raw_images_to_stream": raw_needed,
            "est_decision2_usd": round(dec_cost_per_1k_committed * (target / 1000.0), 2),
            "est_distill_input_mtok": round((d_in_per_committed * target) / 1_000_000.0, 2),
            "est_distill_output_plus_thoughts_mtok": round((d_out_total_per_committed * target) / 1_000_000.0, 2),
            "est_lancedb_disk_mb": round(mb_per_1k * (target / 1000.0), 1),
        }
    return {
        "distill_model": du.get("model", ddb.DEFAULT_DISTILL_MODEL),
        "observed_net_yield_rate": round(yield_rate, 4),
        "decision2_tokens_per_committed_style": round(dec_tok_per_committed, 1),
        "distill_tokens_per_committed_style": {
            "input": round(d_in_per_committed, 1),
            "thoughts_plus_output": round(d_out_total_per_committed, 1),
        },
        "projections": projections,
    }


def run_bulk_visual_stream(
    *,
    db_path: str | Path | None = None,
    backend: str = "gemini",
    distill_model: str = ddb.DEFAULT_DISTILL_MODEL,
    thinking_level: str | None = ddb.DEFAULT_DISTILL_THINKING_LEVEL,
    smithsonian_units: Sequence[tuple[str, int]] = (
        ("chndm", 70),
        ("saam", 35),
        ("fsg", 35),
        ("nasm", 20),
        ("nmah", 30),
    ),
    cma_limit: int = 70,
    nga_limit: int = 70,
    chndm_design_limit: int = 0,
    wellcome_limit: int = 0,
    loc_habs_limit: int = 0,
    openverse_limit: int = 0,
    crello_limit: int = 0,
    poster100k_limit: int = 0,
    include_nc_research: bool = False,
    visual_budget: int = 0,
    visual_only: bool = False,
    visual_dup_ceiling: float = 0.88,
    text_dup_ceiling: float = 0.88,
    gray_zone_low: float = 0.83,
    wave: int = 0,
    workers: int = 10,
    cache_dir: Path = DEFAULT_CACHE_DIR,
    checkpoint_path: Path | None = DEFAULT_CHECKPOINT_PATH,
    preloaded_items: Sequence[dict[str, Any]] | None = None,
    report_out: str | Path | None = None,
) -> dict[str, Any]:
    """Execute the 5-stage pre-distillation bulk visual ingestion pipeline into LanceDB."""
    t0 = time.time()
    db = ddb.AestheticsDB(db_path)

    existing_rows: list[dict[str, Any]] = []
    if db.has_table():
        tbl = db.open_table()
        n_rows = tbl.count_rows()
        if n_rows > 0:
            existing_rows = (
                tbl.search()
                .select(["id", "kind", "title", "medium_json", "prompt_text", "slots_json", "has_image_vec", "text_vec", "image_vec"])
                .limit(n_rows)
                .to_list()
            )

    existing_ids = {r["id"] for r in existing_rows}
    img_index = FastCosineIndex([r["image_vec"] for r in existing_rows if r.get("has_image_vec")], dim=db.dim)
    # Scope text dedup against blueprint & sref rows so reference atoms (optical_rig/palette/world) stay isolated
    style_rows = [r for r in existing_rows if r.get("kind") in ("blueprint", "sref")]
    text_index = FastCosineIndex([r["text_vec"] for r in style_rows], dim=db.dim)
    text_pool_docs: list[dict[str, Any]] = [
        {
            "id": r["id"],
            "title": r["title"],
            "medium": json.loads(r.get("medium_json") or "[]"),
            "prompt_text": r.get("prompt_text") or "",
            "slots": json.loads(r.get("slots_json") or "{}"),
        }
        for r in style_rows
    ]

    seen_keys, seen_dhashes = load_checkpoint(checkpoint_path)
    print(
        f"[Bulk 0/5] Loaded {len(existing_rows)} existing styles ({len(img_index)} with image_vec) | "
        f"checkpoint keys={len(seen_keys)} | distill={distill_model} (thinking={thinking_level})",
        flush=True,
    )

    funnel: dict[str, Any] = {
        "existing_before": len(existing_rows),
        "existing_visual_before": len(img_index),
        "raw_by_source": {},
        "raw_streamed": 0,
        "stage0_decode_or_minres_dropped": 0,
        "stage0_low_contrast_dropped": 0,
        "stage0_dhash_dup_dropped": 0,
        "stage1_visual_embed_failed": 0,
        "stage1_visual_dedup_dropped": 0,
        "stage1_farthest_point_thinned": 0,
        "stage2_pixel_slop_dropped": 0,
        "stage2_pixel_passed": 0,
        "stage3_distill_failed": 0,
        "stage3_distilled_ok": 0,
        "stage4_text_slop_dropped": 0,
        "stage4_subject_leakage_dropped": 0,
        "stage4_low_craft_dropped": 0,
        "stage4_text_dedup_ceiling_dropped": 0,
        "stage4_gray_zone_arbiter_checked": 0,
        "stage4_gray_zone_arbiter_dropped": 0,
        "stage4_gray_zone_arbiter_cleared": 0,
        "committed_new": 0,
        "committed_by_source": {},
        "total_after": len(existing_rows),
    }
    tokens = {"decision_input_tokens": 0, "decision_output_tokens": 0}
    distill_usage = {
        "model": distill_model,
        "thinking_level": thinking_level,
        "input_tokens": 0,
        "thoughts_tokens": 0,
        "output_tokens": 0,
    }
    checkpoint_buffer: list[dict[str, Any]] = []

    # --- STREAMING: Gather raw images concurrently from legally clean open sources ---
    raw_items: list[dict[str, Any]] = []
    if preloaded_items is not None:
        raw_items = list(preloaded_items)
        for it in raw_items:
            src = str(it.get("source") or "preloaded")
            funnel["raw_by_source"][src] = funnel["raw_by_source"].get(src, 0) + 1
    else:
        print(f"[Bulk 1/5] Streaming legally clean CC0 / Public Domain visual plates (wave={wave})...", flush=True)
        jobs: list[tuple[str, Any]] = []
        with ThreadPoolExecutor(max_workers=8) as ex:
            for unit, lim in smithsonian_units:
                if lim > 0:
                    jobs.append((
                        f"smithsonian-{unit}",
                        ex.submit(
                            stream_smithsonian_cc0,
                            unit,
                            limit=lim,
                            max_per_type=max(5, lim // 6),
                            shard_count=24,
                            shard_offset=(wave * 17) % 256,
                            seen_keys=seen_keys,
                            workers=6,
                        ),
                    ))
            if chndm_design_limit > 0:
                jobs.append((
                    "smithsonian-chndm-design",
                    ex.submit(
                        stream_smithsonian_chndm_design,
                        limit=chndm_design_limit,
                        shard_count=48,
                        shard_offset=(wave * 23) % 256,
                        seen_keys=seen_keys,
                        workers=6,
                    ),
                ))
            if wellcome_limit > 0:
                jobs.append((
                    "wellcome-cc0",
                    ex.submit(stream_wellcome_cc0, limit=wellcome_limit, wave=wave, seen_keys=seen_keys, workers=6),
                ))
            if loc_habs_limit > 0:
                jobs.append((
                    "loc-habs",
                    ex.submit(stream_loc_habs, limit=loc_habs_limit, wave=wave, seen_keys=seen_keys, workers=6),
                ))
            if openverse_limit > 0:
                jobs.append((
                    "openverse-cc0",
                    ex.submit(stream_openverse_cc0, limit=openverse_limit, wave=wave, seen_keys=seen_keys, workers=6),
                ))
            if cma_limit > 0:
                jobs.append((
                    "cma-cc0",
                    ex.submit(stream_cma_cc0, limit=cma_limit, skip_offset=wave * 25, seen_keys=seen_keys, workers=6),
                ))
            if nga_limit > 0:
                jobs.append((
                    "nga-cc0",
                    ex.submit(stream_nga_cc0, limit=nga_limit, cache_dir=cache_dir, wave_seed=wave, seen_keys=seen_keys, workers=6),
                ))
            if crello_limit > 0:
                jobs.append((
                    "hf-crello",
                    ex.submit(stream_hf_crello_duckdb, limit=crello_limit, shard_offset=wave * 2, seen_keys=seen_keys),
                ))
            if include_nc_research and poster100k_limit > 0:
                jobs.append((
                    "hf-poster100k",
                    ex.submit(stream_hf_poster100k_duckdb, limit=poster100k_limit, shard_index=wave, seen_keys=seen_keys),
                ))

            for name, fut in jobs:
                try:
                    got = fut.result()
                    funnel["raw_by_source"][name] = len(got)
                    raw_items.extend(got)
                    print(f"  + {name:26s}: {len(got):4d} raw images", flush=True)
                except Exception as exc:
                    funnel["raw_by_source"][name] = 0
                    print(f"  ! {name:26s}: failed ({exc})", flush=True)

    funnel["raw_streamed"] = len(raw_items)
    if not raw_items:
        return {"ok": True, "funnel": funnel, "note": "No raw images streamed."}

    # --- STAGE 0: Zero-Cost Local Pillow Decode + Contrast + 64-bit dHash Dedup ---
    print(f"[Bulk 2/5] Stage 0 (zero-cost local filter/dHash) + Stage 1 (image_vec pre-dedup) on {len(raw_items)} plates...", flush=True)
    stage0_ok: list[dict[str, Any]] = []
    batch_dhashes: list[str] = list(seen_dhashes)

    for it in raw_items:
        ckey = str(it.get("checkpoint_key") or it["seed_id"])
        try:
            pstats = ddb.measure_image_plate(it["img_bytes"], thumb_max_dim=320, min_dim=256)
            dh = compute_dhash64(it["img_bytes"])
        except Exception:
            funnel["stage0_decode_or_minres_dropped"] += 1
            checkpoint_buffer.append({"key": ckey, "status": "drop_minres"})
            continue
        if pstats["contrast_std"] < 0.04:
            funnel["stage0_low_contrast_dropped"] += 1
            checkpoint_buffer.append({"key": ckey, "dhash": dh, "status": "drop_low_contrast"})
            continue
        if any(_dhash_hamming(dh, prev) <= 4 for prev in batch_dhashes):
            funnel["stage0_dhash_dup_dropped"] += 1
            checkpoint_buffer.append({"key": ckey, "dhash": dh, "status": "drop_dhash_dup"})
            continue
        batch_dhashes.append(dh)
        stage0_ok.append({**it, "plate_stats": pstats, "dhash": dh})

    # --- STAGE 1: Visual Embedding FIRST (Pre-Distillation & Pre-Decision-2 Dedup!) ---
    def _embed_img(item: dict[str, Any]) -> dict[str, Any] | None:
        try:
            vec = da.embed_style_image(item["img_bytes"], backend=backend, dim=db.dim)
            return {**item, "image_vec": vec}
        except Exception:
            return None

    embedded_imgs: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for res in ex.map(_embed_img, stage0_ok):
            if res is None:
                funnel["stage1_visual_embed_failed"] += 1
            else:
                embedded_imgs.append(res)

    visual_unique: list[dict[str, Any]] = []
    for item in embedded_imgs:
        sim, _ = img_index.max_sim(item["image_vec"])
        if sim >= visual_dup_ceiling:
            funnel["stage1_visual_dedup_dropped"] += 1
            checkpoint_buffer.append({
                "key": str(item.get("checkpoint_key") or item["seed_id"]),
                "dhash": item["dhash"],
                "status": "drop_visual_dup",
            })
            continue
        img_index.add(item["image_vec"])
        visual_unique.append(item)

    if visual_budget > 0 and len(visual_unique) > visual_budget:
        before_fp = len(visual_unique)
        pre_index = FastCosineIndex([r["image_vec"] for r in existing_rows if r.get("has_image_vec")], dim=db.dim)
        visual_unique = _farthest_point_select(visual_unique, budget=visual_budget, existing_index=pre_index)
        funnel["stage1_farthest_point_thinned"] = before_fp - len(visual_unique)

    print(
        f"  Stage 0+1 survivors: {len(visual_unique)}/{len(raw_items)} "
        f"(dropped: {funnel['stage0_decode_or_minres_dropped']} minres, "
        f"{funnel['stage0_dhash_dup_dropped']} dHash-dup, "
        f"{funnel['stage1_visual_dedup_dropped']} image_vec-dup, "
        f"{funnel['stage1_farthest_point_thinned']} farthest-point-thinned)",
        flush=True,
    )

    # --- STAGE 2: Gemini Decision 2 Pixel Anti-Slop Gate (0 output tokens) ---
    print(f"[Bulk 3/5] Stage 2 (Decision 2 pixel anti-slop gate) on {len(visual_unique)} unique plates...", flush=True)

    def _pixel_gate(item: dict[str, Any]) -> dict[str, Any] | None:
        try:
            if backend == "local":
                dec = da._local_decide_image(item["img_bytes"])
            else:
                b64 = da._prepare_jpeg_b64(item["img_bytes"], max_dim=768, quality=85)
                inp = [
                    {"type": "text", "text": "Evaluate this image strictly as an aesthetic style reference plate."},
                    {"type": "image", "data": b64, "mime_type": "image/jpeg", "resolution": "medium"},
                ]
                dec = da.call_decision_model(inp, da.STYLE_IMAGE_QUESTIONS)
            return {
                **item,
                "image_scores": da.compute_image_quality_score(dec["answers"]),
                "img_tokens": int((dec.get("usage") or {}).get("total_input_tokens", 0)),
            }
        except Exception:
            return None

    pixel_passed: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for res in ex.map(_pixel_gate, visual_unique):
            if res is None:
                continue
            tokens["decision_input_tokens"] += res["img_tokens"]
            isc = res["image_scores"]
            if isc["p_visual_slop"] > 0.40 or isc["visual_craft_score"] < 2.0:
                funnel["stage2_pixel_slop_dropped"] += 1
                checkpoint_buffer.append({
                    "key": str(res.get("checkpoint_key") or res["seed_id"]),
                    "dhash": res["dhash"],
                    "status": "drop_pixel_slop",
                    "p_visual_slop": isc["p_visual_slop"],
                    "visual_craft": isc["visual_craft_score"],
                })
                continue
            pixel_passed.append(res)

    funnel["stage2_pixel_passed"] = len(pixel_passed)
    print(
        f"  Stage 2 pixel gate survivors: {len(pixel_passed)}/{len(visual_unique)} "
        f"(dropped {funnel['stage2_pixel_slop_dropped']} pixel-slop / low-craft)",
        flush=True,
    )

    # --- STAGE 3: Subject-Stripped Distillation via Gemini 4 Helium (or fast visual-only stub) ---
    stage3_label = "visual-only stub" if visual_only else f"{distill_model} (thinking={thinking_level}) subject-stripped distill"
    print(
        f"[Bulk 4/5] Stage 3 ({stage3_label}) + Stage 4 (Decision 2 text/leakage + gray-zone dedup) on {len(pixel_passed)} plates...",
        flush=True,
    )

    def _distill_one(item: dict[str, Any]) -> dict[str, Any] | None:
        ps = item["plate_stats"]
        isc = item["image_scores"]
        if visual_only:
            med = isc.get("predicted_medium") or item.get("medium_hint") or "visual-plate"
            bp: dict[str, Any] = {
                "id": item["seed_id"],
                "kind": "sref",
                "title": f"{item.get('medium_hint', 'Plate')} Reference {item['seed_id'].split('/')[-1]}",
                "summary": f"Visually verified {med} plate ({ps['key_luminance']}, {ps['aspect_ratio']}) anchored on {', '.join(ps['palette_hexes'][:3])}.",
                "medium": [str(med), str(item.get("medium_hint") or "archival")],
                "aspect_ratios": [ps["aspect_ratio"]],
                "typography_role": "none",
                "substrate": ["archival-plate"],
                "lineage": [str(item["source"])],
                "prompt_text": f"Visual reference plate in {med} craft with {ps['key_luminance']} tonal key and measured palette {', '.join(ps['palette_hexes'][:4])}.",
                "slots": {},
                "branch_rules": {},
                "text_sref": {
                    "chroma_budget": f"palette {', '.join(ps['palette_hexes'][:4])}",
                    "surface_physics": f"authentic {med} craft texture",
                },
                "invariants": ["Preserve physical medium texture and measured palette balance."],
                "anti_slop": ["no glossy CGI sheen", "no flat digital clip-art"],
            }
        else:
            try:
                bp = ddb.distill_image_to_blueprint(
                    item["img_bytes"],
                    ps,
                    source_hint=item.get("title_hint", ""),
                    backend=backend,
                    model=distill_model,
                    thinking_level=thinking_level,
                )
            except Exception:
                return None

        bp.update({
            "source": item["source"],
            "source_url": item["source_url"],
            "license": item["license"],
            "palette_hexes": ps["palette_hexes"],
            "primary_hex": ps["primary_hex"],
            "primary_lab": ps["primary_lab"],
            "mean_luma": ps["mean_luma"],
            "contrast_std": ps["contrast_std"],
            "key_luminance": ps["key_luminance"],
            "thumb_webp": ps["thumb_webp"],
            "image_vec": item["image_vec"],
            "image_scores": isc,
            "_checkpoint_key": str(item.get("checkpoint_key") or item["seed_id"]),
            "_dhash": item["dhash"],
        })
        return bp

    distilled: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for res in ex.map(_distill_one, pixel_passed):
            if res is None:
                funnel["stage3_distill_failed"] += 1
            else:
                funnel["stage3_distilled_ok"] += 1
                du = res.get("_distill_usage") or {}
                distill_usage["input_tokens"] += int(du.get("input_tokens", 0))
                distill_usage["thoughts_tokens"] += int(du.get("thoughts_tokens", 0))
                distill_usage["output_tokens"] += int(du.get("output_tokens", 0))
                distilled.append(res)

    for rec in distilled:
        rec["id"] = _slug_unique(str(rec.get("id") or "sref/style"), existing_ids)
        existing_ids.add(rec["id"])

    # --- STAGE 4: Text Anti-Slop, Subject-Leakage & Gray-Zone Dedup ---
    accepted_new: list[dict[str, Any]] = []
    if distilled:
        if visual_only:
            for rec in distilled:
                rec["text_vec"] = da.embed_style_text(da.format_style_for_eval(rec), backend=backend, dim=db.dim)
                isc = rec["image_scores"]
                rec["scores"] = {
                    "p_slop": isc["p_visual_slop"],
                    "p_mechanism": isc["p_tactile_craft"],
                    "p_subject_leakage": 0.05,
                    "craft_score": isc["visual_craft_score"],
                    "quality_score": isc["visual_quality_score"],
                    "predicted_family": isc.get("predicted_medium") or "other",
                }
                accepted_new.append(rec)
                checkpoint_buffer.append({
                    "key": rec.get("_checkpoint_key", rec["id"]),
                    "dhash": rec.get("_dhash", ""),
                    "status": "committed",
                    "id": rec["id"],
                })
        else:
            evaluated, text_usage = da.batch_evaluate_corpus(distilled, backend=backend, embed_dim=db.dim, max_workers=workers)
            tokens["decision_input_tokens"] += text_usage["decision_input_tokens"]

            for rec in evaluated:
                sc = rec["scores"]
                ckey = rec.get("_checkpoint_key", rec["id"])
                dh = rec.get("_dhash", "")
                if sc["p_slop"] > 0.35:
                    funnel["stage4_text_slop_dropped"] += 1
                    checkpoint_buffer.append({"key": ckey, "dhash": dh, "status": "drop_text_slop"})
                    continue
                if sc["p_subject_leakage"] > 0.55:
                    funnel["stage4_subject_leakage_dropped"] += 1
                    checkpoint_buffer.append({"key": ckey, "dhash": dh, "status": "drop_subject_leakage"})
                    continue
                if sc["craft_score"] < 2.2:
                    funnel["stage4_low_craft_dropped"] += 1
                    checkpoint_buffer.append({"key": ckey, "dhash": dh, "status": "drop_low_craft"})
                    continue

                best_sim, best_idx = text_index.max_sim(rec["text_vec"])
                if best_sim >= text_dup_ceiling:
                    funnel["stage4_text_dedup_ceiling_dropped"] += 1
                    checkpoint_buffer.append({"key": ckey, "dhash": dh, "status": "drop_text_dup"})
                    continue
                if best_idx >= 0 and best_sim >= gray_zone_low:
                    funnel["stage4_gray_zone_arbiter_checked"] += 1
                    arb = da.evaluate_pair_redundancy(rec, text_pool_docs[best_idx], backend=backend)
                    tokens["decision_input_tokens"] += int((arb.get("usage") or {}).get("total_input_tokens", 0))
                    if arb["p_duplicate"] >= 0.55:
                        funnel["stage4_gray_zone_arbiter_dropped"] += 1
                        checkpoint_buffer.append({"key": ckey, "dhash": dh, "status": "drop_gray_zone_dup"})
                        continue
                    funnel["stage4_gray_zone_arbiter_cleared"] += 1

                text_index.add(rec["text_vec"])
                text_pool_docs.append(rec)
                accepted_new.append(rec)
                checkpoint_buffer.append({
                    "key": ckey,
                    "dhash": dh,
                    "status": "committed",
                    "id": rec["id"],
                    "distill_model": distill_model,
                    "quality": sc["quality_score"],
                    "craft": sc["craft_score"],
                    "p_slop": sc["p_slop"],
                    "p_leak": sc["p_subject_leakage"],
                })

    # --- STAGE 5: Atomic LanceDB Upsert + Indexes + Optimize + Checkpoint ---
    print(f"[Bulk 5/5] Committing {len(accepted_new)} verified visual styles into LanceDB & refreshing indexes...", flush=True)
    commit_res = db.upsert(accepted_new) if accepted_new else {"ok": True, "upserted": 0}
    index_res = db.ensure_indexes() if db.has_table() else {"ok": True, "skipped": True}
    append_checkpoint(checkpoint_path, checkpoint_buffer)

    by_src = Counter(r["source"] for r in accepted_new)
    db_stats = db.stats() if db.has_table() else {}
    funnel["committed_new"] = len(accepted_new)
    funnel["committed_by_source"] = dict(by_src.most_common())
    funnel["total_after"] = db_stats.get("total_styles", len(existing_rows))

    # Batch quality summary for newly committed records
    new_quality_summary = {}
    if accepted_new:
        new_quality_summary = {
            "count": len(accepted_new),
            "mean_quality_score": round(sum(float(r["scores"]["quality_score"]) for r in accepted_new) / len(accepted_new), 4),
            "mean_p_slop": round(sum(float(r["scores"]["p_slop"]) for r in accepted_new) / len(accepted_new), 4),
            "mean_p_subject_leakage": round(sum(float(r["scores"]["p_subject_leakage"]) for r in accepted_new) / len(accepted_new), 4),
            "mean_craft_score": round(sum(float(r["scores"]["craft_score"]) for r in accepted_new) / len(accepted_new), 4),
        }

    elapsed = round(time.time() - t0, 2)
    est_dec2_cost = round((tokens["decision_input_tokens"] / 1_000_000.0) * 0.10, 5)
    econ = estimate_scale_economics(funnel, tokens["decision_input_tokens"], max(1, len(pixel_passed)), distill_usage)

    report = {
        "ok": True,
        "backend": backend,
        "distill_model": distill_model,
        "thinking_level": thinking_level,
        "wave": wave,
        "visual_only": visual_only,
        "commercial_clean_only": not include_nc_research,
        "elapsed_sec": elapsed,
        "db_commit": commit_res,
        "indexes": index_res,
        "funnel": funnel,
        "new_batch_quality": new_quality_summary,
        "distill_usage": distill_usage,
        "decision2_usage": {
            **tokens,
            "estimated_decision2_cost_usd": est_dec2_cost,
        },
        "scale_economics": econ,
        "db_stats": db_stats,
    }
    if report_out:
        rp = Path(report_out)
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


# ---------------------------------------------------------------------------
# NB2-Lite Visual Proof Bootstrapper, Helium Re-Distiller & Auto-Balancer
# ---------------------------------------------------------------------------


def _row_to_upsert_doc(row: dict[str, Any]) -> dict[str, Any]:
    """Convert a raw LanceDB row back into a lossless normalize_record-compatible dict."""
    return {
        "id": row["id"],
        "kind": row["kind"],
        "title": row["title"],
        "summary": row["summary"],
        "family": row["family"],
        "predicted_family": row["predicted_family"],
        "collection": row.get("collection") or "public-cc0",
        "medium": json.loads(row.get("medium_json") or "[]"),
        "aspect_ratios": json.loads(row.get("aspect_ratios_json") or '["3:4"]'),
        "typography_role": row.get("typography_role") or "none",
        "substrate": json.loads(row.get("substrate_json") or "[]"),
        "lineage": json.loads(row.get("lineage_json") or "[]"),
        "source": row.get("source") or "curated",
        "source_url": row.get("source_url") or "",
        "license": row.get("license") or "CC0 / Original",
        "prompt_text": row.get("prompt_text") or "",
        "slots": json.loads(row.get("slots_json") or "{}"),
        "branch_rules": json.loads(row.get("branch_rules_json") or "{}"),
        "text_sref": json.loads(row.get("text_sref_json") or "{}"),
        "invariants": json.loads(row.get("invariants_json") or "[]"),
        "anti_slop": json.loads(row.get("anti_slop_json") or "[]"),
        "palette_hexes": json.loads(row.get("palette_hexes_json") or "[]"),
        "primary_hex": row.get("primary_hex") or "",
        "primary_lab": [float(row.get("lab_l", 50.0)), float(row.get("lab_a", 0.0)), float(row.get("lab_b", 0.0))],
        "mean_luma": float(row.get("mean_luma", 0.5)),
        "contrast_std": float(row.get("contrast_std", 0.0)),
        "key_luminance": row.get("key_luminance") or "mid",
        "scores": {
            "p_slop": float(row.get("p_slop", 0.05)),
            "p_mechanism": float(row.get("p_mechanism", 0.90)),
            "p_subject_leakage": float(row.get("p_subject_leakage", 0.05)),
            "craft_score": float(row.get("craft_score", 3.2)),
            "quality_score": float(row.get("quality_score", 0.85)),
            "predicted_family": row.get("predicted_family") or row.get("family") or "other",
        },
        "image_scores": {
            "p_visual_slop": float(row.get("p_visual_slop", -1.0)),
            "visual_craft_score": float(row.get("visual_craft_score", -1.0)),
        },
        "elo_rating": float(row.get("elo_rating", 1500.0)),
        "elo_wins": int(row.get("elo_wins", 0)),
        "elo_losses": int(row.get("elo_losses", 0)),
        "transfer_fidelity": float(row.get("transfer_fidelity", -1.0)),
        "text_vec": row.get("text_vec"),
        "image_vec": row.get("image_vec") if row.get("has_image_vec") else None,
        "thumb_webp": row.get("thumb_webp") or b"",
    }


def render_missing_proofs(
    *,
    db_path: str | Path | None = None,
    limit: int = 80,
    families: Sequence[str] | None = None,
    kinds: Sequence[str] | None = None,
    proof_model: str = ddb.DEFAULT_PROOF_MODEL,
    backend: str = "gemini",
    workers: int = 10,
    report_out: str | Path | None = None,
) -> dict[str, Any]:
    """Bootstrap image_vec + WebP thumbs for text-only styles via fast Nano Banana 2 Lite 1K proof renders."""
    t0 = time.time()
    db = ddb.AestheticsDB(db_path)
    tbl = db.open_table()
    n_total = tbl.count_rows()
    cols = db._select_meta_columns(include_thumb=True, include_image_vec=True)
    all_rows = tbl.search().select(cols).limit(max(1, n_total)).to_list()

    vis_counts: Counter[str] = Counter(
        (r.get("predicted_family") or r.get("family") or "other")
        for r in all_rows
        if r.get("has_image_vec")
    )

    fam_filter = {f.strip() for f in (families or ()) if f.strip()}
    kind_filter = {k.strip() for k in (kinds or ()) if k.strip()}

    missing = [
        r for r in all_rows
        if not r.get("has_image_vec")
        and (not fam_filter or (r.get("predicted_family") or r.get("family")) in fam_filter)
        and (not kind_filter or r.get("kind") in kind_filter)
    ]

    # Prioritize visually starved families and blueprints with highest text quality first
    kind_prio = {"blueprint": 0, "sref": 1, "world": 2, "optical_rig": 3, "palette": 4}
    missing.sort(
        key=lambda r: (
            vis_counts.get(r.get("predicted_family") or r.get("family") or "other", 0),
            kind_prio.get(r.get("kind", "sref"), 5),
            -float(r.get("quality_score", 0.0)),
        )
    )
    batch = missing[: max(0, limit)]
    print(
        f"[Render-Proofs] Bootstrapping {len(batch)}/{len(missing)} text-only styles via {proof_model} (workers={workers})...",
        flush=True,
    )

    def _build_proof_prompt(row: dict[str, Any]) -> str:
        kind = row.get("kind", "blueprint")
        if kind == "blueprint":
            try:
                compiled = db.compile_blueprint(row["id"])["compiled_prompt"]
            except Exception:
                compiled = row.get("prompt_text") or row.get("summary") or row["title"]
            return (
                "Create a crisp, museum-grade 1:1 visual specimen plate faithfully demonstrating this exact aesthetic blueprint:\n\n"
                + compiled
            )
        if kind == "palette":
            hexes = json.loads(row.get("palette_hexes_json") or "[]")
            return (
                f"Create a tactile architectural material still-life specimen board showcasing this exact color chord ({', '.join(hexes[:5])}): "
                f"{row.get('prompt_text') or row.get('summary')}. Clean studio daylight, matte mineral and paper swatches, zero text labels."
            )
        return (
            f"Create a museum-grade physical craft specimen plate demonstrating this aesthetic grammar ({row.get('title')}): "
            f"{row.get('prompt_text') or row.get('summary')}. No generic AI gloss, no watermarks."
        )

    def _proof_one(row: dict[str, Any]) -> dict[str, Any]:
        prompt = _build_proof_prompt(row)
        try:
            raw_img, lat = ddb.render_proof_image(prompt, backend=backend, model=proof_model, aspect_ratio="1:1", image_size="1K")
            pstats = ddb.measure_image_plate(raw_img, thumb_max_dim=320, min_dim=220)
            img_vec = ddb._pad_vec(da.embed_style_image(raw_img, backend=backend, dim=db.dim), db.dim)
            if backend == "local":
                dec = da._local_decide_image(raw_img)
            else:
                b64 = da._prepare_jpeg_b64(raw_img, max_dim=768, quality=85)
                dec = da.call_decision_model(
                    [
                        {"type": "text", "text": "Evaluate this generated aesthetic proof plate for craft and absence of AI slop."},
                        {"type": "image", "data": b64, "mime_type": "image/jpeg", "resolution": "medium"},
                    ],
                    da.STYLE_IMAGE_QUESTIONS,
                )
            isc = da.compute_image_quality_score(dec["answers"])
            return {
                "ok": True,
                "row": row,
                "plate_stats": pstats,
                "image_vec": img_vec,
                "image_scores": isc,
                "latency_s": lat,
                "dec_tokens": int((dec.get("usage") or {}).get("total_input_tokens", 0)),
            }
        except Exception as exc:
            return {"ok": False, "id": row["id"], "error": str(exc)}

    updated_docs: list[dict[str, Any]] = []
    failed = 0
    slop_dropped = 0
    latencies: list[float] = []
    dec_tokens = 0
    by_family_bootstrapped: Counter[str] = Counter()

    if batch:
        with ThreadPoolExecutor(max_workers=workers) as ex:
            for res in ex.map(_proof_one, batch):
                if not res.get("ok"):
                    failed += 1
                    continue
                dec_tokens += res["dec_tokens"]
                latencies.append(res["latency_s"])
                isc = res["image_scores"]
                if isc["p_visual_slop"] > 0.45 or isc["visual_craft_score"] < 1.8:
                    slop_dropped += 1
                    continue
                row = res["row"]
                ps = res["plate_stats"]
                doc = _row_to_upsert_doc(row)
                doc["image_vec"] = res["image_vec"]
                doc["thumb_webp"] = ps["thumb_webp"]
                doc["image_scores"] = isc
                if not doc["primary_hex"]:
                    doc["palette_hexes"] = ps["palette_hexes"]
                    doc["primary_hex"] = ps["primary_hex"]
                    doc["primary_lab"] = ps["primary_lab"]
                    doc["mean_luma"] = ps["mean_luma"]
                    doc["contrast_std"] = ps["contrast_std"]
                    doc["key_luminance"] = ps["key_luminance"]
                updated_docs.append(doc)
                fam = row.get("predicted_family") or row.get("family") or "other"
                by_family_bootstrapped[fam] += 1

    commit_res = db.upsert(updated_docs) if updated_docs else {"ok": True, "upserted": 0}
    idx_res = db.ensure_indexes() if updated_docs else {"ok": True, "skipped": True}
    db_stats = db.stats()

    report = {
        "ok": True,
        "mode": "render-proofs",
        "model": proof_model,
        "backend": backend,
        "elapsed_sec": round(time.time() - t0, 2),
        "candidates_missing_visual": len(missing),
        "attempted": len(batch),
        "bootstrapped_visual": len(updated_docs),
        "slop_dropped": slop_dropped,
        "failed": failed,
        "mean_render_latency_s": round(sum(latencies) / len(latencies), 2) if latencies else 0.0,
        "decision2_input_tokens": dec_tokens,
        "by_family_bootstrapped": dict(by_family_bootstrapped.most_common()),
        "db_commit": commit_res,
        "indexes": idx_res,
        "db_stats": db_stats,
    }
    if report_out:
        rp = Path(report_out)
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def redistill_with_helium(
    *,
    db_path: str | Path | None = None,
    limit: int = 80,
    distill_model: str = ddb.DEFAULT_DISTILL_MODEL,
    thinking_level: str | None = ddb.DEFAULT_DISTILL_THINKING_LEVEL,
    backend: str = "gemini",
    workers: int = 10,
    checkpoint_path: Path | None = DEFAULT_CHECKPOINT_PATH,
    report_out: str | Path | None = None,
) -> dict[str, Any]:
    """Upgrade legacy Flash-Lite visual rows in-place using Gemini 4 Helium from stored WebP thumbnails."""
    t0 = time.time()
    db = ddb.AestheticsDB(db_path)
    tbl = db.open_table()
    n_total = tbl.count_rows()
    cols = db._select_meta_columns(include_thumb=True, include_image_vec=True)
    all_rows = tbl.search().where("has_image_vec = true").select(cols).limit(max(1, n_total)).to_list()

    # Track IDs already distilled by target model in checkpoint JSONL
    already_upgraded: set[str] = set()
    if checkpoint_path and checkpoint_path.is_file():
        for line in checkpoint_path.read_text(encoding="utf-8", errors="ignore").splitlines():
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
                if obj.get("distill_model") == distill_model and obj.get("id"):
                    already_upgraded.add(str(obj["id"]))
            except Exception:
                continue

    # Target harvested visual rows (museum/open archives) that are not yet Helium-upgraded, lowest quality first
    harvest_prefixes = ("smithsonian-", "cma-", "nga-", "hf-", "wellcome-", "loc-", "openverse-", "met-", "artic-")
    candidates = [
        r for r in all_rows
        if (r.get("thumb_webp") or b"")
        and r["id"] not in already_upgraded
        and str(r.get("source") or "").startswith(harvest_prefixes)
    ]
    candidates.sort(key=lambda r: float(r.get("quality_score", 0.0)))
    batch = candidates[: max(0, limit)]
    print(
        f"[Redistill-Helium] Upgrading {len(batch)}/{len(candidates)} legacy visual rows with {distill_model} (thinking={thinking_level})...",
        flush=True,
    )

    distill_usage = {"model": distill_model, "input_tokens": 0, "thoughts_tokens": 0, "output_tokens": 0}

    def _redistill_one(row: dict[str, Any]) -> dict[str, Any] | None:
        raw_webp = row.get("thumb_webp") or b""
        if not raw_webp:
            return None
        try:
            with Image.open(io.BytesIO(raw_webp)) as im:
                rgb = im.convert("RGB")
                jbuf = io.BytesIO()
                rgb.save(jbuf, format="JPEG", quality=90)
                jbytes = jbuf.getvalue()
            pstats = {
                "palette_hexes": json.loads(row.get("palette_hexes_json") or "[]") or ["#808080"],
                "key_luminance": row.get("key_luminance") or "mid",
                "aspect_ratio": (json.loads(row.get("aspect_ratios_json") or '["1:1"]') or ["1:1"])[0],
            }
            new_bp = ddb.distill_image_to_blueprint(
                jbytes,
                pstats,
                source_hint=str(row.get("title") or ""),
                backend=backend,
                model=distill_model,
                thinking_level=thinking_level,
            )
            doc = _row_to_upsert_doc(row)
            # Preserve stable ID, Elo, collection, source, image_vec, thumb_webp, Lab; upgrade distilled craft text!
            for k in (
                "kind", "title", "summary", "medium", "typography_role", "substrate", "lineage",
                "prompt_text", "slots", "branch_rules", "text_sref", "invariants", "anti_slop",
            ):
                if new_bp.get(k) not in (None, "", []):
                    doc[k] = new_bp[k]
            doc["_old_quality"] = float(row.get("quality_score", 0.0))
            doc["_old_craft"] = float(row.get("craft_score", 0.0))
            doc["_old_slop"] = float(row.get("p_slop", 0.0))
            doc["_distill_usage"] = new_bp.get("_distill_usage") or {}
            return doc
        except Exception:
            return None

    distilled_docs: list[dict[str, Any]] = []
    failed = 0
    if batch:
        with ThreadPoolExecutor(max_workers=workers) as ex:
            for res in ex.map(_redistill_one, batch):
                if res is None:
                    failed += 1
                else:
                    du = res.get("_distill_usage") or {}
                    distill_usage["input_tokens"] += int(du.get("input_tokens", 0))
                    distill_usage["thoughts_tokens"] += int(du.get("thoughts_tokens", 0))
                    distill_usage["output_tokens"] += int(du.get("output_tokens", 0))
                    distilled_docs.append(res)

    upgraded: list[dict[str, Any]] = []
    rejected_regression = 0
    dec_tokens = 0
    cp_entries: list[dict[str, Any]] = []
    old_qs: list[float] = []
    new_qs: list[float] = []

    if distilled_docs:
        evaluated, text_usage = da.batch_evaluate_corpus(distilled_docs, backend=backend, embed_dim=db.dim, max_workers=workers)
        dec_tokens = text_usage["decision_input_tokens"]
        for doc in evaluated:
            sc = doc["scores"]
            old_q = float(doc.pop("_old_quality", 0.0))
            doc.pop("_old_craft", None)
            doc.pop("_old_slop", None)
            doc.pop("_distill_usage", None)
            if not da.passes_anti_slop_gate(sc, max_slop_prob=0.35, max_leakage_prob=0.55, min_craft_score=2.2):
                rejected_regression += 1
                continue
            # Accept upgrade unless it substantially regresses below legacy quality
            if sc["quality_score"] + 0.02 < old_q:
                rejected_regression += 1
                continue
            old_qs.append(old_q)
            new_qs.append(float(sc["quality_score"]))
            upgraded.append(doc)
            cp_entries.append({
                "key": f"redistill:{doc['id']}",
                "id": doc["id"],
                "status": "redistilled",
                "distill_model": distill_model,
                "old_quality": round(old_q, 4),
                "new_quality": sc["quality_score"],
                "craft": sc["craft_score"],
                "p_slop": sc["p_slop"],
            })

    commit_res = db.upsert(upgraded) if upgraded else {"ok": True, "upserted": 0}
    idx_res = db.ensure_indexes() if upgraded else {"ok": True, "skipped": True}
    append_checkpoint(checkpoint_path, cp_entries)
    db_stats = db.stats()

    report = {
        "ok": True,
        "mode": "redistill-helium",
        "distill_model": distill_model,
        "thinking_level": thinking_level,
        "backend": backend,
        "elapsed_sec": round(time.time() - t0, 2),
        "eligible_legacy_rows": len(candidates),
        "attempted": len(batch),
        "upgraded_rows": len(upgraded),
        "rejected_regression": rejected_regression,
        "failed": failed,
        "mean_quality_before": round(sum(old_qs) / len(old_qs), 4) if old_qs else None,
        "mean_quality_after": round(sum(new_qs) / len(new_qs), 4) if new_qs else None,
        "quality_delta": round((sum(new_qs) - sum(old_qs)) / len(old_qs), 4) if old_qs else 0.0,
        "distill_usage": distill_usage,
        "decision2_input_tokens": dec_tokens,
        "db_commit": commit_res,
        "indexes": idx_res,
        "db_stats": db_stats,
    }
    if report_out:
        rp = Path(report_out)
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def run_auto_balance(
    *,
    db_path: str | Path | None = None,
    target_visual_per_family: int = 30,
    proof_limit: int = 60,
    gap_stream_per_source: int = 35,
    wave: int = 0,
    backend: str = "gemini",
    distill_model: str = ddb.DEFAULT_DISTILL_MODEL,
    thinking_level: str | None = ddb.DEFAULT_DISTILL_THINKING_LEVEL,
    proof_model: str = ddb.DEFAULT_PROOF_MODEL,
    workers: int = 10,
    checkpoint_path: Path | None = DEFAULT_CHECKPOINT_PATH,
    report_out: str | Path | None = None,
) -> dict[str, Any]:
    """Detect visually starved families in AestheticsDB and automatically run gap-fillers + NB2-Lite proofs."""
    db = ddb.AestheticsDB(db_path)
    st_before = db.stats()
    vis_by_fam = st_before.get("visual_by_family") or {}
    deficits = {
        fam: max(0, target_visual_per_family - int(vis_by_fam.get(fam, 0)))
        for fam in da.AESTHETIC_FAMILIES
        if int(vis_by_fam.get(fam, 0)) < target_visual_per_family
    }
    starved = sorted(deficits.keys(), key=lambda f: -deficits[f])
    print(f"[Auto-Balance] Visually starved families (<{target_visual_per_family}): {deficits}", flush=True)

    stream_rep: dict[str, Any] | None = None
    if gap_stream_per_source > 0 and starved:
        chndm_d = gap_stream_per_source if any(f in starved for f in ("editorial_grid", "packaging_industrial", "spatial_optical_type")) else 0
        wellc = gap_stream_per_source if any(f in starved for f in ("scientific_cartographic", "printmaking_archival", "packaging_industrial")) else 0
        loch = gap_stream_per_source if any(f in starved for f in ("architectural_technical", "spatial_optical_type")) else 0
        openv = gap_stream_per_source if any(f in starved for f in ("cinematic_lighting", "spatial_optical_type", "packaging_industrial")) else 0
        if any((chndm_d, wellc, loch, openv)):
            stream_rep = run_bulk_visual_stream(
                db_path=db_path,
                backend=backend,
                distill_model=distill_model,
                thinking_level=thinking_level,
                smithsonian_units=(),
                cma_limit=0,
                nga_limit=0,
                chndm_design_limit=chndm_d,
                wellcome_limit=wellc,
                loc_habs_limit=loch,
                openverse_limit=openv,
                wave=wave,
                workers=workers,
                checkpoint_path=checkpoint_path,
            )

    proof_rep = None
    if proof_limit > 0 and backend != "local":  # the local backend has no model that could draw a style
        proof_rep = render_missing_proofs(
            db_path=db_path,
            limit=proof_limit,
            families=starved or None,
            proof_model=proof_model,
            backend=backend,
            workers=workers,
        )

    st_after = db.stats()
    report = {
        "ok": True,
        "mode": "auto-balance",
        "target_visual_per_family": target_visual_per_family,
        "deficits_before": deficits,
        "stream_report": stream_rep,
        "proof_report": proof_rep,
        "visual_by_family_before": vis_by_fam,
        "visual_by_family_after": st_after.get("visual_by_family"),
        "total_visual_before": st_before.get("with_image_vec_and_thumb"),
        "total_visual_after": st_after.get("with_image_vec_and_thumb"),
    }
    if report_out:
        rp = Path(report_out)
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="dstack_aesthetics_bulk.py",
        description="Legally clean bulk visual streamer, NB2-Lite proof bootstrapper, Helium re-distiller & auto-balancer for AestheticsDB.",
    )
    ap.add_argument("--db", default=None, help="Target LanceDB path (default: ~/.dstack/aesthetics.lance).")
    ap.add_argument(
        "--mode",
        choices=("stream", "render-proofs", "redistill-helium", "auto-balance"),
        default="stream",
        help="Execution mode (default: stream).",
    )
    ap.add_argument("--backend", choices=("local", "gemini"), default="gemini")
    ap.add_argument("--distill-model", default=ddb.DEFAULT_DISTILL_MODEL, help=f"Vision distillation model (default: {ddb.DEFAULT_DISTILL_MODEL}).")
    ap.add_argument(
        "--thinking-level",
        default=ddb.DEFAULT_DISTILL_THINKING_LEVEL,
        choices=("MINIMAL", "LOW", "MEDIUM", "HIGH", "NONE"),
        help=f"Thinking level for distillation model (default: {ddb.DEFAULT_DISTILL_THINKING_LEVEL}).",
    )
    ap.add_argument("--proof-model", default=ddb.DEFAULT_PROOF_MODEL, help=f"Proof render model (default: {ddb.DEFAULT_PROOF_MODEL}).")
    ap.add_argument("--list-sources", action="store_true", help="Print legally clean source registry with licenses & pool sizes.")
    ap.add_argument("--chndm", type=int, default=70, help="Cooper Hewitt Smithsonian Design Museum CC0 raw quota.")
    ap.add_argument("--chndm-design", type=int, default=0, help="Targeted Cooper Hewitt Posters/Packaging/Product/Typography CC0 quota.")
    ap.add_argument("--saam", type=int, default=35, help="Smithsonian American Art Museum CC0 raw quota.")
    ap.add_argument("--fsg", type=int, default=35, help="Smithsonian National Museum of Asian Art CC0 raw quota.")
    ap.add_argument("--nasm", type=int, default=20, help="Smithsonian Air & Space Museum CC0 raw quota.")
    ap.add_argument("--nmah", type=int, default=30, help="Smithsonian National Museum of American History CC0 raw quota.")
    ap.add_argument("--cma", type=int, default=70, help="Cleveland Museum of Art CC0 raw quota.")
    ap.add_argument("--nga", type=int, default=70, help="National Gallery of Art CC0 raw quota.")
    ap.add_argument("--wellcome", type=int, default=0, help="Wellcome Collection CC0/PDM scientific/botanical/poster quota.")
    ap.add_argument("--loc-habs", type=int, default=0, help="Library of Congress HABS/HAER Public Domain architectural quota.")
    ap.add_argument("--openverse", type=int, default=0, help="Openverse CC0/PDM contemporary visual archive quota.")
    ap.add_argument("--crello", type=int, default=0, help="HF cyberagent/crello (CDLA-Permissive-2.0) raw quota (default 0; 94% template slop).")
    ap.add_argument("--include-nc-research", action="store_true", help="Opt in to non-commercial research datasets (PosterCraft/Poster100K).")
    ap.add_argument("--poster100k", type=int, default=0, help="PosterCraft/Poster100K quota (requires --include-nc-research).")
    ap.add_argument("--visual-budget", type=int, default=0, help="Optional farthest-point cap after Stage 1 visual dedup (0 = keep all).")
    ap.add_argument("--visual-only", action="store_true", help="Skip vision distillation for ultra-fast 50k image_vec indexing.")
    ap.add_argument("--proof-limit", type=int, default=80, help="Max text-only styles to bootstrap via render-proofs / auto-balance.")
    ap.add_argument("--redistill-limit", type=int, default=80, help="Max legacy visual rows to upgrade in redistill-helium.")
    ap.add_argument("--families", default=None, help="Comma-separated families to target in render-proofs.")
    ap.add_argument("--kinds", default=None, help="Comma-separated kinds to target in render-proofs.")
    ap.add_argument("--target-per-family", type=int, default=30, help="Minimum visual styles per family for auto-balance.")
    ap.add_argument("--gap-per-source", type=int, default=35, help="Raw images per gap-filler source for auto-balance.")
    ap.add_argument("--wave", type=int, default=0, help="Deterministic wave index for resumable multi-wave scaling (0, 1, 2, ...).")
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--checkpoint", default=str(DEFAULT_CHECKPOINT_PATH), help="Resumable JSONL checkpoint path (pass 'none' to disable).")
    ap.add_argument("--report-out", default=None)
    args = ap.parse_args(argv)

    if args.list_sources:
        print(json.dumps({"ok": True, "sources": BULK_SOURCE_REGISTRY}, indent=2, ensure_ascii=False))
        return 0

    cp = None if str(args.checkpoint).lower() == "none" else Path(args.checkpoint).expanduser()
    tl = None if args.thinking_level == "NONE" else args.thinking_level

    if args.mode == "render-proofs":
        fams = [x.strip() for x in args.families.split(",") if x.strip()] if args.families else None
        knds = [x.strip() for x in args.kinds.split(",") if x.strip()] if args.kinds else None
        rep = render_missing_proofs(
            db_path=args.db,
            limit=args.proof_limit,
            families=fams,
            kinds=knds,
            proof_model=args.proof_model,
            backend=args.backend,
            workers=args.workers,
            report_out=args.report_out,
        )
        print(json.dumps(rep, indent=2, ensure_ascii=False))
        return 0

    if args.mode == "redistill-helium":
        rep = redistill_with_helium(
            db_path=args.db,
            limit=args.redistill_limit,
            distill_model=args.distill_model,
            thinking_level=tl,
            backend=args.backend,
            workers=args.workers,
            checkpoint_path=cp,
            report_out=args.report_out,
        )
        print(json.dumps(rep, indent=2, ensure_ascii=False))
        return 0

    if args.mode == "auto-balance":
        rep = run_auto_balance(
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
            checkpoint_path=cp,
            report_out=args.report_out,
        )
        print(json.dumps(rep, indent=2, ensure_ascii=False))
        return 0

    rep = run_bulk_visual_stream(
        db_path=args.db,
        backend=args.backend,
        distill_model=args.distill_model,
        thinking_level=tl,
        smithsonian_units=(
            ("chndm", args.chndm),
            ("saam", args.saam),
            ("fsg", args.fsg),
            ("nasm", args.nasm),
            ("nmah", args.nmah),
        ),
        cma_limit=args.cma,
        nga_limit=args.nga,
        chndm_design_limit=args.chndm_design,
        wellcome_limit=args.wellcome,
        loc_habs_limit=args.loc_habs,
        openverse_limit=args.openverse,
        crello_limit=args.crello,
        poster100k_limit=args.poster100k,
        include_nc_research=args.include_nc_research,
        visual_budget=args.visual_budget,
        visual_only=args.visual_only,
        wave=args.wave,
        workers=args.workers,
        checkpoint_path=cp,
        report_out=args.report_out,
    )
    print(json.dumps(rep, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
