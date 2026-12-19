#!/usr/bin/env python3
"""Multi-Source Live Universe Harvester & Calibrated Anti-Slop Gating Pipeline for LanceDB.

Builds a 500–1,000+ style multimodal Aesthetics DB across 3 orthogonal supply channels:
  1. Repo Canon & Shipped Registries (60 canonical blueprints, optical rigs, worlds,
     palettes, and 12 shipped high-craft exemplar/showcase plates).
  2. Live Open Visual Corpora (Hugging Face PosterCraft/Poster100K contemporary posters,
     Library of Congress hi-res WPA/Artist Posters, Japanese Woodblocks, FSA Kodachrome,
     and NASA Open Media) -> Pillow Lab + WebP thumb -> Gemini Embedding 2 image dedup
     -> Gemini Decision 2 pixel anti-slop gate -> Gemini 3.1 Flash Lite subject-stripped
     reverse-engineering -> Gemini Decision 2 text/leakage gate -> text dedup.
  3. Taxonomic Design-Theory Mechanic Matrix (13 visual domains x 20 concrete physical/
     optical/print/3D mechanics = 260 structured blueprints) -> full Decision 2 + dedup gate.

Every acceptance and rejection is logged in a reproducible funnel telemetry report.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parents[2]
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import dstack_aesthetics as da  # noqa: E402
import dstack_aesthetics_db as ddb  # noqa: E402

UA = {"User-Agent": "dstack-aesthetics-harvester/1.0 (https://github.com/vamsiramakrishnan/dstack)"}

# ---------------------------------------------------------------------------
# Channel 1: Repo Canon, Optical Rigs, Worlds, Palettes & Shipped Plates
# ---------------------------------------------------------------------------


def load_channel1_text_seeds() -> list[dict[str, Any]]:
    """Load curated canonical blueprints + dstack optical rigs + visual-essay worlds & palettes."""
    seeds: list[dict[str, Any]] = []

    # 1A. 60 canonical blueprints from benchmarks/aesthetics-diversity/style_corpus_100.json
    corpus_path = ROOT / "benchmarks" / "aesthetics-diversity" / "style_corpus_100.json"
    if corpus_path.is_file():
        raw = json.loads(corpus_path.read_text(encoding="utf-8"))
        for st in raw.get("styles", []):
            if st.get("label") != "canonical":
                continue
            item = dict(st)
            item["kind"] = "blueprint"
            item["source"] = "dstack-canon"
            item["license"] = "MIT / Original"
            # Enrich the user's Anamorphic Perspective Typography blueprint with full branch_rules!
            if item["id"] == "spatial/anamorphic-perspective-type":
                item["aspect_ratios"] = ["9:16", "3:4", "2:3"]
                item["typography_role"] = "hero-structural"
                item["substrate"] = ["concrete", "painted-steel", "limestone", "architectural-plaster"]
                item["lineage"] = ["Felice Varini", "Swiss International", "spatial-graphic-design", "contemporary-architecture"]
                item["slots"] = {
                    "TITLE": {"type": "string", "examples": ["OPEN", "ALIGN", "PHASE", "TURN"], "default": "PHASE"},
                    "PROJECT": {"type": "string", "examples": ["VENICE ARCHITECTURE BIENNALE"], "default": "SPATIAL TYPE 2026"},
                    "SPATIAL_SYSTEM": {"type": "enum", "values": ["negative-space", "shadows", "rotating-panels", "angled-fins"], "default": "angled-fins"},
                    "REVEAL_MECHANISM": {"type": "enum", "values": ["viewpoint", "light", "alignment", "rotation"], "default": "viewpoint"},
                    "SUBJECT": {"type": "enum", "values": ["small-human-figure", "none"], "default": "small-human-figure"},
                    "MAIN_COLOR": {"type": "color", "default": "#C84B31"},
                }
                item["branch_rules"] = {
                    "SPATIAL_SYSTEM": {
                        "negative-space": "Build the letters from openings cut cleanly through multiple receding architectural layers.",
                        "shadows": "Let separate physical structures cast crisp directional shadows that align into the word.",
                        "rotating-panels": "Split the typography across rotating panels at distinct angles so they reconnect only at one precise phase.",
                        "angled-fins": "Distribute narrow slices of the word across repeated parallel angled fins so the full title appears only from one viewing direction.",
                    },
                    "SUBJECT": {
                        "small-human-figure": "Include one small human observer interacting naturally with the installation as an architectural scale reference.",
                        "none": "Keep the architectural space uninhabited for pure geometric stillness.",
                    },
                }
                item["invariants"] = [
                    "Title occupies 35-55% of the frame via physical architecture, never flat digital text overlays.",
                    "Keep perspective, scale, occlusion, lighting, and geometry physically believable like a real installation.",
                    "Use one strong accent color ({{MAIN_COLOR}}) against a restrained architectural palette with minimal secondary editorial typography.",
                ]
                item["anti_slop"] = [
                    "no flat pasted digital typography",
                    "no glossy 3D CGI render sheen",
                    "no cluttered poster badge walls",
                ]
                item["palette_hexes"] = ["#EAE6DE", "#222428", "#C84B31", "#8A867E"]
            seeds.append(item)

    # 1B. Optical presets from dstack_studio.py
    try:
        import dstack_studio  # noqa: E402

        for key, rig in getattr(dstack_studio, "_OPTICAL_PRESETS", {}).items():
            seeds.append({
                "id": f"rig/{key}",
                "kind": "optical_rig",
                "title": f"Optical Rig: {key.replace('-', ' ').title()}",
                "family": "photographic_darkroom",
                "medium": ["optical-rig", "photography", "darkroom"],
                "aspect_ratios": ["3:4", "16:9", "9:16"],
                "typography_role": "none",
                "substrate": ["35mm-film", "medium-format-film"],
                "source": "dstack-optical-rig",
                "license": "MIT / Original",
                "prompt_text": (
                    f"Camera: {rig['camera']}. Lens: {rig['lens']}. Film stock: {rig['film_stock']}. "
                    f"Darkroom grade: {rig['post']}"
                ),
                "text_sref": {
                    "medium_optics": f"{rig['camera']} with {rig['lens']}",
                    "focus_motion": rig["lens"],
                    "lighting_geometry": "motivated natural or practical photographic lighting",
                    "chroma_budget": rig["post"],
                    "surface_physics": rig["film_stock"],
                    "anti_slop": "zero digital sharpening, zero plastic HDR",
                },
                "invariants": [rig["post"]],
            })
    except Exception:
        pass

    # 1C. Aesthetic Worlds & Palettes from visual_essay_sdk/contracts.py
    sdk_py = ROOT / "skills" / "visual-essay-studio" / "sdk" / "python"
    if sdk_py.is_dir():
        if str(sdk_py) not in sys.path:
            sys.path.insert(0, str(sdk_py))
        try:
            from visual_essay_sdk import contracts  # noqa: E402

            pals = getattr(contracts, "PALETTES", {})
            for w in getattr(contracts, "AESTHETIC_WORLDS", []):
                pal = pals.get(w.get("palette", ""), {})
                hexes = [pal[k] for k in ("ground", "surface", "ink", "accent") if pal.get(k)]
                seeds.append({
                    "id": f"world/{w['id']}",
                    "kind": "world",
                    "title": w["title"],
                    "family": "editorial_grid",
                    "medium": ["interactive-essay", "editorial-web", w.get("layout", "layout")],
                    "aspect_ratios": ["16:9", "3:4"],
                    "typography_role": "overlay-editorial",
                    "source": "visual-essay-world",
                    "license": "MIT / Original",
                    "palette_hexes": hexes,
                    "prompt_text": (
                        f"Editorial visual-essay world '{w['title']}': {w['surface_finish']}. "
                        f"Layout system: {w['layout']}. Palette anchored on {', '.join(hexes)}. "
                        f"Designed for: {w['best_for']}."
                    ),
                    "invariants": [w["surface_finish"], f"Layout grammar: {w['layout']}."],
                })
            for pname, p in pals.items():
                hexes = [p[k] for k in ("ground", "surface", "ink", "muted", "accent") if p.get(k)]
                seeds.append({
                    "id": f"palette/{pname}",
                    "kind": "palette",
                    "title": f"Palette Chord: {pname.replace('-', ' ').title()}",
                    "family": "editorial_grid",
                    "medium": ["color-system", "editorial-palette"],
                    "aspect_ratios": ["16:9", "3:4", "9:16"],
                    "typography_role": "overlay-editorial",
                    "source": "visual-essay-palette",
                    "license": "MIT / Original",
                    "palette_hexes": hexes,
                    "prompt_text": (
                        f"Disciplined editorial color and typography chord '{pname}': ground {p['ground']}, "
                        f"surface {p['surface']}, primary ink {p['ink']}, muted {p['muted']}, single accent {p['accent']}. "
                        f"Typography pairing: serif {p['serif']} with sans {p['sans']} and mono {p['mono']}."
                    ),
                    "invariants": [f"Ground {p['ground']} with ink {p['ink']} and single surgical accent {p['accent']}."],
                })
        except Exception:
            pass

    return seeds


def load_channel1_shipped_plates() -> list[dict[str, Any]]:
    """Load the 12 shipped real high-craft visual plates from dstack exemplars & showcases."""
    specs = [
        ("exemplar/01-reeded-monolith", "skills/dstack/exemplars/01_reeded_monolith.jpg", "Reeded Glass Monolith"),
        ("exemplar/02-nocturne-rain", "skills/dstack/exemplars/02_nocturne_rain.jpg", "Nocturne Rain Cinema"),
        ("exemplar/03-submerged-caustics", "skills/dstack/exemplars/03_submerged_caustics.jpg", "Submerged Caustics"),
        ("exemplar/04-kintsugi-fresnel", "skills/dstack/exemplars/04_kintsugi_fresnel.jpg", "Kintsugi Ceramic Fresnel"),
        ("exemplar/05-svg-extrude-3d", "skills/dstack/exemplars/05_svg_extrude_studio.jpg", "SVG Extrude 3D Studio"),
        ("exemplar/06-deadpan-35mm", "skills/dstack/exemplars/06_deadpan_35mm.jpg", "Deadpan 35mm Optical Rig"),
        ("exemplar/07-tactile-atlas", "skills/dstack/exemplars/07_tactile_atlas.jpg", "Tactile Investigative Atlas"),
        ("exemplar/08-archival-cinema", "skills/dstack/exemplars/08_archival_cinema.jpg", "Archival 35mm Cinema"),
        ("exemplar/09-beaded-rangefinder", "showcases/images/13_atelier_beaded_rangefinder.jpg", "Atelier Beaded Rangefinder"),
        ("exemplar/10-provencal-oil", "showcases/images/14_provencal_oil_anachronism.jpg", "Provencal Oil Painting"),
        ("exemplar/11-master-cover-juice", "showcases/images/10_master_cover_juice.jpg", "Editorial Cover Juice"),
        ("exemplar/12-master-cover-crush", "showcases/images/11_master_cover_crush.jpg", "Editorial Cover Crush"),
    ]
    out: list[dict[str, Any]] = []
    for sid, rel, title in specs:
        fp = ROOT / rel
        if fp.is_file():
            out.append({
                "seed_id": sid,
                "source": "dstack-exemplar",
                "source_url": rel,
                "license": "MIT / Original",
                "title_hint": title,
                "img_bytes": fp.read_bytes(),
            })
    return out


# ---------------------------------------------------------------------------
# Channel 2: Live Open Visual Corpora Harvesters (HF Poster100K, LoC, NASA)
# ---------------------------------------------------------------------------


def _http_get(url: str, timeout: int = 18) -> bytes:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _http_get_json(url: str, timeout: int = 18) -> dict[str, Any]:
    return json.loads(_http_get(url, timeout=timeout).decode("utf-8"))


def harvest_hf_poster100k(limit: int = 120) -> list[dict[str, Any]]:
    """Pull contemporary graphic design posters across spread offsets from HF PosterCraft/Poster100K."""
    offsets = [0, 350, 750, 1200, 1700, 2300, 2900, 3600, 4400, 5200, 6000, 6600]
    per_batch = max(5, (limit + len(offsets) - 1) // len(offsets))
    collected: list[dict[str, Any]] = []
    seen_hashes: set[str] = set()

    for off in offsets:
        if len(collected) >= limit:
            break
        batch_len = min(per_batch, limit - len(collected), 20)
        url = (
            "https://datasets-server.huggingface.co/rows"
            f"?dataset=PosterCraft/Poster100K&config=default&split=train&offset={off}&length={batch_len}"
        )
        try:
            data = _http_get_json(url, timeout=25)
        except Exception:
            continue
        for rwrap in data.get("rows", []):
            row = rwrap.get("row") or {}
            img_field = row.get("image")
            raw_bytes: bytes | None = None
            if isinstance(img_field, str) and len(img_field) > 200:
                try:
                    raw_bytes = base64.b64decode(img_field)
                except Exception:
                    raw_bytes = None
            elif isinstance(img_field, dict) and img_field.get("src"):
                try:
                    raw_bytes = _http_get(img_field["src"], timeout=15)
                except Exception:
                    raw_bytes = None
            if not raw_bytes:
                continue
            h = hashlib.blake2b(raw_bytes[:4096], digest_size=6).hexdigest()
            if h in seen_hashes:
                continue
            seen_hashes.add(h)
            collected.append({
                "seed_id": f"poster100k/{h}",
                "source": "hf-poster100k",
                "source_url": f"hf://PosterCraft/Poster100K/train/{rwrap.get('row_idx', off)}",
                "license": "Open Research (PosterCraft/Poster100K)",
                "title_hint": str(row.get("caption") or "Contemporary graphic poster")[:120],
                "img_bytes": raw_bytes,
            })
            if len(collected) >= limit:
                break
    return collected


def _pick_hires_loc_jpg(urls: Sequence[Any]) -> str | None:
    jpgs = [u for u in (urls or ()) if isinstance(u, str) and u.startswith("http") and ".jpg" in u.lower()]
    if not jpgs:
        return None
    # Prefer the largest rendition (usually the last entry with 'v.jpg' or 'r.jpg')
    return jpgs[-1].split("#")[0]


def harvest_loc_collection(
    collection_slug: str,
    source_tag: str,
    *,
    limit: int = 40,
    extra_query: str = "",
    workers: int = 8,
) -> list[dict[str, Any]]:
    """Harvest high-resolution public-domain images from a Library of Congress collection."""
    candidates: list[tuple[str, str, str]] = []
    pages = max(1, (limit // 25) + 2)
    for sp in range(1, pages + 1):
        if len(candidates) >= limit * 2:
            break
        qpart = f"&q={urllib.parse.quote(extra_query)}" if extra_query else ""
        url = f"https://www.loc.gov/{collection_slug}/?fo=json&c=25&sp={sp}{qpart}"
        try:
            data = _http_get_json(url, timeout=18)
        except Exception:
            break
        for res in data.get("results", []):
            img_url = _pick_hires_loc_jpg(res.get("image_url") or [])
            if not img_url:
                continue
            title = str(res.get("title") or source_tag)[:100]
            item_url = str(res.get("url") or img_url)
            candidates.append((img_url, title, item_url))

    def _dl(item: tuple[str, str, str]) -> dict[str, Any] | None:
        img_url, title, item_url = item
        try:
            raw = _http_get(img_url, timeout=15)
            h = hashlib.blake2b(raw[:4096], digest_size=6).hexdigest()
            return {
                "seed_id": f"{source_tag}/{h}",
                "source": source_tag,
                "source_url": item_url,
                "license": "Public Domain (Library of Congress)",
                "title_hint": title,
                "img_bytes": raw,
            }
        except Exception:
            return None

    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for res in ex.map(_dl, candidates[: int(limit * 1.5)]):
            if res and res["seed_id"] not in seen:
                seen.add(res["seed_id"])
                out.append(res)
                if len(out) >= limit:
                    break
    return out


def harvest_nasa_media(limit: int = 30, *, workers: int = 8) -> list[dict[str, Any]]:
    """Harvest diverse NASA public-domain orbital topography, Schlieren, and aerospace hardware plates."""
    queries = [
        "earth topography satellite river delta",
        "schlieren supersonic airflow wind tunnel",
        "mars surface crater texture",
        "spacecraft instrument hardware engineering",
        "solar eclipse corona monochrome",
    ]
    per_q = max(4, (limit + len(queries) - 1) // len(queries))
    urls: list[tuple[str, str]] = []
    for q in queries:
        api = f"https://images-api.nasa.gov/search?q={urllib.parse.quote(q)}&media_type=image&page_size={per_q + 4}"
        try:
            data = _http_get_json(api, timeout=15)
        except Exception:
            continue
        for it in data.get("collection", {}).get("items", []):
            href = next((link.get("href") for link in (it.get("links") or []) if link.get("href", "").endswith(".jpg")), None)
            title = ((it.get("data") or [{}])[0].get("title") or q)[:100]
            if href:
                urls.append((href, title))

    def _dl(item: tuple[str, str]) -> dict[str, Any] | None:
        href, title = item
        try:
            raw = _http_get(href, timeout=15)
            h = hashlib.blake2b(raw[:4096], digest_size=6).hexdigest()
            return {
                "seed_id": f"nasa/{h}",
                "source": "nasa-pd",
                "source_url": href,
                "license": "Public Domain (NASA)",
                "title_hint": title,
                "img_bytes": raw,
            }
        except Exception:
            return None

    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for res in ex.map(_dl, urls[: int(limit * 1.5)]):
            if res and res["seed_id"] not in seen:
                seen.add(res["seed_id"])
                out.append(res)
                if len(out) >= limit:
                    break
    return out


# ---------------------------------------------------------------------------
# Channel 3: Taxonomic Design-Theory Mechanic Matrix (13 Domains x 20 Mechanics)
# ---------------------------------------------------------------------------

MATRIX_DOMAINS: list[tuple[str, str]] = [
    ("exhibition-poster", "9:16 vertical museum or biennial exhibition poster"),
    ("editorial-magazine-cover", "3:4 print magazine cover with monumental masthead"),
    ("architectural-wayfinding", "Physical environmental wayfinding signage in architecture"),
    ("industrial-product-object", "Tabletop studio industrial product design photograph"),
    ("monograph-book-spread", "16:9 double-page architectural or art monograph spread"),
    ("vinyl-album-sleeve", "1:1 square physical vinyl record sleeve and insert"),
    ("museum-packaging-system", "Tactile apothecary, archive, or monograph packaging edition"),
    ("cinema-title-key-art", "16:9 widescreen film opening-title or festival key art"),
    ("scientific-field-plate", "3:4 natural-history or laboratory scientific plate"),
    ("cartographic-atlas", "16:9 topographic, maritime, or geological atlas plate"),
    ("interactive-3d-diorama", "Playable 3D architectural or mechanical tabletop diorama"),
    ("botanical-specimen-folio", "3:4 archival botanical/mineral specimen folio sheet"),
    ("architectural-monograph", "Full-bleed architectural study & spatial installation plate"),
]

MATRIX_MECHANICS: list[tuple[str, str]] = [
    ("anamorphic-perspective-alignment", "Form or type split across physical receding planes resolving from one exact vantage"),
    ("raking-shadow-typography", "Cantilevered matte physical baffles casting razor-sharp solar letterform shadows"),
    ("reeded-glass-refraction", "Fluted cylindrical optical glass slab vertically compressing and refracting graphics behind it"),
    ("lenticular-moire-grating", "Offset suspended acetate line-grating creating interference moiré bands over print"),
    ("blind-deboss-cotton-relief", "Deep uninked 1.4mm blind deboss into 600gsm cotton rag read purely via grazing light"),
    ("caustic-acrylic-projection", "Milled clear optical acrylic refracting a point light into luminous caustic glyphs on dark stone"),
    ("two-ink-risograph-trap", "Two spot soy-ink stencil drums with intentional 0.6mm misregistration and multiply third-tone overprint"),
    ("copperplate-mezzotint-stipple", "Intaglio rocked copperplate cross-hatch burrs burnished smooth on dampened laid rag with plate mark"),
    ("cyanotype-uv-photogram", "Hand-brushed iron-salt emulsion UV contact print in Prussian blue with translucent chalk silhouettes"),
    ("woodtype-letterpress-chase", "End-grain maple wood-type display blocks with natural woodgrain texture and brass printer rules"),
    ("wet-plate-collodion-swirl", "8x10 Petzval brass-lens wet collodion ambrotype with peripheral optical swirl and orthochromatic silver tones"),
    ("infrared-aerochrome-shift", "Color-infrared medium-format emulsion shifting organic reflectance to carmine against deep cobalt sky"),
    ("orthographic-poche-cutaway", "Strict zero-perspective architectural section with dense charcoal poche walls and 0.25mm technical ink lines"),
    ("exploded-isometric-drafting", "30-degree isometric precision assembly floating components along dashed centerlines with dual line weights"),
    ("ammonia-diazo-blueprint", "Folded iron-cyanide white-on-Prussian-blue engineering sheet with title block and hairline projections"),
    ("swiss-asymmetric-modular-grid", "Mathematical 6x9 Zurich modular grid with extreme grotesk scale contrast and 45% negative space"),
    ("hand-cut-paper-shadowbox", "5-7 recessed dyed 300gsm cardstock planes separated by foamcore spacers casting physical 3mm shadows"),
    ("kintsugi-urushi-fresnel-seam", "Unglazed matte dark stoneware fractured and rejoined with raised 24k gold urushi catching narrow Fresnel glints"),
    ("bayer-ordered-dither-plate", "Crisp 8x8 Bayer ordered dithering in 2 indexed inks plus 1px architectural hairline callouts"),
    ("chronophotographic-slit-scan", "Sequential multi-phase motion study layered against a calibrated dark laboratory meter grid"),
]


def generate_matrix_blueprints(
    *,
    backend: str = "gemini",
    max_cells: int = 260,
    batch_size: int = 10,
    workers: int = 6,
    model: str = ddb.DEFAULT_DISTILL_MODEL,
) -> list[dict[str, Any]]:
    """Systematically generate structured, subject-portable Blueprints across (Domain x Mechanic) cells."""
    cells: list[tuple[str, str, str, str]] = []
    for dom_slug, dom_desc in MATRIX_DOMAINS:
        for mech_slug, mech_desc in MATRIX_MECHANICS:
            cells.append((dom_slug, dom_desc, mech_slug, mech_desc))
            if len(cells) >= max_cells:
                break
        if len(cells) >= max_cells:
            break

    if backend == "local":
        out = []
        for dom_slug, dom_desc, mech_slug, mech_desc in cells:
            out.append({
                "id": f"matrix/{dom_slug}--{mech_slug}",
                "kind": "blueprint",
                "title": f"{dom_slug.replace('-', ' ').title()} x {mech_slug.replace('-', ' ').title()}",
                "summary": f"{dom_desc} constructed via {mech_desc}.",
                "medium": [dom_slug, mech_slug],
                "aspect_ratios": ["9:16" if "poster" in dom_slug else ("1:1" if "vinyl" in dom_slug else "3:4")],
                "typography_role": "hero-structural" if "poster" in dom_slug or "cover" in dom_slug else "marginalia",
                "substrate": ["cotton-rag", "architectural-stone"],
                "lineage": [mech_slug, dom_slug],
                "source": "taxonomic-matrix",
                "license": "MIT / Original",
                "prompt_text": f"Create a {dom_desc} built physically using {mech_desc}. Keep lighting, scale, and material grain physically believable with one restrained accent hue and zero digital overlay slop.",
                "slots": {"TITLE": {"type": "string", "examples": ["PHASE", "INDEX"]}, "ACCENT_HEX": {"type": "color", "default": "#C84B31"}},
                "branch_rules": {},
                "invariants": [f"Strictly realize {mech_desc} physically.", "Maintain >= 35% quiet negative space."],
                "anti_slop": ["no glossy CGI sheen", "no flat digital text overlay"],
            })
        return out

    key = da._require_api_key()
    batches = [cells[i : i + batch_size] for i in range(0, len(cells), batch_size)]

    def _gen_batch(batch: list[tuple[str, str, str, str]]) -> list[dict[str, Any]]:
        spec_lines = "\n".join(
            f"{idx + 1}. id='matrix/{ds}--{ms}' | domain='{dd}' | physical_mechanic='{md}'"
            for idx, (ds, dd, ms, md) in enumerate(batch)
        )
        prompt = (
            "Generate a JSON array of high-craft, strictly SUBJECT-INDEPENDENT Nano Banana Blueprint objects — "
            "exactly ONE entry for each numbered (domain x physical_mechanic) cell below. "
            "CRITICAL RULES:\n"
            "- Never hardcode a specific real brand, city, landmark, or person (keep every slot abstract/parameterized).\n"
            "- Never use AI slop buzzwords ('8k masterpiece', 'cinematic lighting', 'ultra-detailed', 'trending on artstation').\n"
            "- Ground every prompt_text (75-115 words) in concrete physical materials, optical physics, lighting geometry, "
            "measured proportions, and disciplined 2-3 tone palettes with explicit HEX suggestions.\n"
            "- Include 3-4 typed parameter slots and 1 conditional branch_rules map (with 2-3 branches) so a compiler emits only the chosen branch.\n"
            "Each JSON object MUST have keys: id, title, summary, medium (array), aspect_ratios (array), typography_role "
            "('hero-structural'|'overlay-editorial'|'marginalia'|'none'), substrate (array), lineage (array), palette_hexes (array of 3-4 HEX), "
            "prompt_text, slots (object), branch_rules (object), text_sref ({medium_optics, focus_motion, lighting_geometry, chroma_budget, surface_physics, anti_slop}), "
            "invariants (array of 3), anti_slop (array of 3).\n\n"
            f"CELLS:\n{spec_lines}"
        )
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": ddb._build_gen_config(temperature=0.35),
        }
        try:
            resp = da._post_json(f"{da._API_BASE}/models/{model}:generateContent", payload, api_key=key, timeout=90)
            arr = json.loads(ddb._extract_json_text(resp))
            if not isinstance(arr, list):
                return []
            cleaned: list[dict[str, Any]] = []
            for obj in arr:
                if isinstance(obj, dict) and obj.get("id") and obj.get("prompt_text"):
                    obj["kind"] = "blueprint"
                    obj["source"] = "taxonomic-matrix"
                    obj["license"] = "MIT / Original"
                    cleaned.append(obj)
            return cleaned
        except Exception:
            return []

    results: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for chunk in ex.map(_gen_batch, batches):
            results.extend(chunk)
    return results


# ---------------------------------------------------------------------------
# Full Gated Ingestion & Deduplication Orchestrator
# ---------------------------------------------------------------------------


def _slug_unique(base_id: str, existing_ids: set[str]) -> str:
    clean = re.sub(r"[^a-z0-9/_-]+", "-", base_id.lower().strip()).strip("-")
    if "/" not in clean:
        clean = f"style/{clean}"
    if clean not in existing_ids:
        return clean
    n = 2
    while f"{clean}-{n}" in existing_ids:
        n += 1
    return f"{clean}-{n}"


def build_universe(
    *,
    db_path: str | Path | None = None,
    backend: str = "gemini",
    poster100k_limit: int = 120,
    loc_artist_limit: int = 55,
    loc_wpa_limit: int = 40,
    loc_ukiyoe_limit: int = 35,
    loc_fsa_limit: int = 35,
    nasa_limit: int = 30,
    matrix_limit: int = 260,
    workers: int = 10,
    report_out: str | Path | None = None,
) -> dict[str, Any]:
    t0 = time.time()
    funnel: dict[str, int] = {
        "ch1_text_seeds": 0,
        "ch1_shipped_plates": 0,
        "ch2_visual_raw": 0,
        "ch2_decode_or_minres_dropped": 0,
        "ch2_visual_dedup_dropped": 0,
        "ch2_visual_slop_dropped": 0,
        "ch2_distill_failed": 0,
        "ch2_distilled_ok": 0,
        "ch3_matrix_raw": 0,
        "gate_text_slop_dropped": 0,
        "gate_subject_leakage_dropped": 0,
        "gate_low_craft_dropped": 0,
        "gate_text_dedup_ceiling_dropped": 0,
        "gate_gray_zone_arbiter_checked": 0,
        "gate_gray_zone_arbiter_dropped": 0,
        "gate_gray_zone_arbiter_cleared": 0,
        "committed_total": 0,
    }
    tokens = {"decision_input_tokens": 0, "decision_output_tokens": 0}

    # --- STEP 1: Gather Channel 1 & Channel 2 raw visual specimens ---
    print("[Harvest 1/5] Loading Channel 1 canon & harvesting Channel 2 live open visual corpora...", flush=True)
    ch1_text = load_channel1_text_seeds()
    ch1_plates = load_channel1_shipped_plates()
    funnel["ch1_text_seeds"] = len(ch1_text)
    funnel["ch1_shipped_plates"] = len(ch1_plates)

    visual_raw: list[dict[str, Any]] = list(ch1_plates)
    if backend == "gemini":
        with ThreadPoolExecutor(max_workers=6) as ex:
            futs = {
                "hf-poster100k": ex.submit(harvest_hf_poster100k, poster100k_limit),
                "loc-artist-posters": ex.submit(harvest_loc_collection, "collections/artists-posters", "loc-artist-posters", limit=loc_artist_limit, workers=6),
                "loc-wpa-posters": ex.submit(harvest_loc_collection, "collections/works-progress-administration-posters", "loc-wpa-posters", limit=loc_wpa_limit, workers=6),
                "loc-japanese-prints": ex.submit(harvest_loc_collection, "collections/japanese-fine-prints-pre-1915", "loc-japanese-prints", limit=loc_ukiyoe_limit, workers=6),
                "loc-fsa-kodachrome": ex.submit(harvest_loc_collection, "collections/fsa-owi-color-photographs", "loc-fsa-kodachrome", limit=loc_fsa_limit, workers=6),
                "nasa-pd": ex.submit(harvest_nasa_media, nasa_limit, workers=6),
            }
            for name, fut in futs.items():
                try:
                    got = fut.result()
                    print(f"  + {name:22s}: {len(got)} raw images", flush=True)
                    visual_raw.extend(got)
                except Exception as exc:
                    print(f"  ! {name:22s}: failed ({exc})", flush=True)
    funnel["ch2_visual_raw"] = len(visual_raw) - len(ch1_plates)

    # --- STEP 2: Process Visual Plates (Pillow Lab/WebP -> image_vec -> Decision 2 pixel gate -> Flash-Lite distill) ---
    print(f"[Harvest 2/5] Measuring, visual-gating & reverse-engineering {len(visual_raw)} images...", flush=True)

    def _measure_and_gate_image(item: dict[str, Any]) -> dict[str, Any] | None:
        try:
            pstats = ddb.measure_image_plate(item["img_bytes"], thumb_max_dim=320, min_dim=220)
        except Exception:
            return {"_drop": "decode_or_minres"}
        try:
            ev = da.evaluate_style_image(item["seed_id"], item["img_bytes"], backend=backend, resolution="medium")
        except Exception:
            return {"_drop": "decode_or_minres"}
        return {
            **item,
            "plate_stats": pstats,
            "image_scores": ev["scores"],
            "image_vec": ev["image_vec"],
            "img_tokens": int((ev.get("usage") or {}).get("total_input_tokens", 0)),
        }

    measured_imgs: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for res in ex.map(_measure_and_gate_image, visual_raw):
            if not res or res.get("_drop"):
                funnel["ch2_decode_or_minres_dropped"] += 1
                continue
            tokens["decision_input_tokens"] += res["img_tokens"]
            sc = res["image_scores"]
            if sc["p_visual_slop"] > 0.45 or sc["visual_craft_score"] < 1.85:
                funnel["ch2_visual_slop_dropped"] += 1
                continue
            measured_imgs.append(res)

    # Visual deduplication BEFORE paying distillation tokens (cosine >= 0.89 in image_vec space)
    visual_unique: list[dict[str, Any]] = []
    accepted_img_vecs: list[list[float]] = []
    for item in measured_imgs:
        iv = item["image_vec"]
        if any(da.cosine_sim(iv, prev) >= 0.89 for prev in accepted_img_vecs):
            funnel["ch2_visual_dedup_dropped"] += 1
            continue
        accepted_img_vecs.append(iv)
        visual_unique.append(item)

    print(
        f"  Visual gate survivors: {len(visual_unique)}/{len(visual_raw)} "
        f"(dropped: {funnel['ch2_decode_or_minres_dropped']} minres, "
        f"{funnel['ch2_visual_slop_dropped']} pixel-slop, {funnel['ch2_visual_dedup_dropped']} visual-dup)",
        flush=True,
    )

    # Reverse-engineer every visual survivor into a subject-stripped Blueprint + 6-slot Text-SREF
    def _distill_one(item: dict[str, Any]) -> dict[str, Any] | None:
        try:
            bp = ddb.distill_image_to_blueprint(
                item["img_bytes"],
                item["plate_stats"],
                source_hint=item.get("title_hint", ""),
                backend=backend,
            )
            ps = item["plate_stats"]
            bp["source"] = item["source"]
            bp["source_url"] = item["source_url"]
            bp["license"] = item["license"]
            bp["palette_hexes"] = ps["palette_hexes"]
            bp["primary_hex"] = ps["primary_hex"]
            bp["primary_lab"] = ps["primary_lab"]
            bp["mean_luma"] = ps["mean_luma"]
            bp["contrast_std"] = ps["contrast_std"]
            bp["key_luminance"] = ps["key_luminance"]
            bp["thumb_webp"] = ps["thumb_webp"]
            bp["image_vec"] = item["image_vec"]
            bp["image_scores"] = item["image_scores"]
            return bp
        except Exception:
            return None

    distilled_visuals: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for res in ex.map(_distill_one, visual_unique):
            if res is None:
                funnel["ch2_distill_failed"] += 1
            else:
                funnel["ch2_distilled_ok"] += 1
                distilled_visuals.append(res)

    # --- STEP 3: Channel 3 Taxonomic Design-Theory Mechanic Matrix ---
    print(f"[Harvest 3/5] Generating Channel 3 taxonomic mechanic blueprints (target={matrix_limit})...", flush=True)
    ch3_matrix = generate_matrix_blueprints(backend=backend, max_cells=matrix_limit, batch_size=10, workers=min(8, workers))
    funnel["ch3_matrix_raw"] = len(ch3_matrix)
    print(f"  Matrix blueprints generated: {len(ch3_matrix)}", flush=True)

    # --- STEP 4: Unified Gemini Decision 2 Text Gate + Gemini Embedding 2 text_vec ---
    all_candidates = ch1_text + distilled_visuals + ch3_matrix
    # Ensure unique temporary IDs before parallel evaluation
    temp_ids: set[str] = set()
    for c in all_candidates:
        c["id"] = _slug_unique(str(c.get("id") or "style/item"), temp_ids)
        temp_ids.add(c["id"])

    print(f"[Harvest 4/5] Running calibrated Gemini Decision 2 + Embedding 2 gate on {len(all_candidates)} total candidates...", flush=True)
    evaluated, text_usage = da.batch_evaluate_corpus(all_candidates, backend=backend, max_workers=workers)
    tokens["decision_input_tokens"] += text_usage["decision_input_tokens"]

    # Apply calibrated anti-slop + anti-leakage + craft gates, then two-stage text dedup (+ gray-zone Decision 2 arbiter!)
    gated_survivors: list[dict[str, Any]] = []
    for rec in evaluated:
        sc = rec["scores"]
        # Shipped palettes/optical_rigs/worlds are deterministic reference atoms; only gate blueprints & srefs strictly
        strict = rec.get("kind") in ("blueprint", "sref")
        if strict:
            if sc["p_slop"] > 0.35:
                funnel["gate_text_slop_dropped"] += 1
                continue
            if sc["p_subject_leakage"] > 0.55:
                funnel["gate_subject_leakage_dropped"] += 1
                continue
            if sc["craft_score"] < 2.2:
                funnel["gate_low_craft_dropped"] += 1
                continue
        gated_survivors.append(rec)

    # Prioritize canonical & visual-grounded records first during dedup so rich visual plates win ties
    def _priority(r: dict[str, Any]) -> tuple[int, int, float]:
        is_canon = 2 if r.get("source") in ("dstack-canon", "dstack-exemplar", "dstack-optical-rig", "visual-essay-world", "visual-essay-palette") else (1 if r.get("image_vec") else 0)
        has_img = 1 if r.get("image_vec") else 0
        return (is_canon, has_img, float(r["scores"]["quality_score"]))

    gated_survivors.sort(key=_priority, reverse=True)

    final_records: list[dict[str, Any]] = []
    final_vecs: list[list[float]] = []
    for rec in gated_survivors:
        tv = rec["text_vec"]
        rec_bucket = "style" if rec.get("kind") in ("blueprint", "sref") else str(rec.get("kind"))
        best_sim = -1.0
        best_idx = -1
        for idx, prev_v in enumerate(final_vecs):
            prev_bucket = "style" if final_records[idx].get("kind") in ("blueprint", "sref") else str(final_records[idx].get("kind"))
            if prev_bucket != rec_bucket:
                continue
            s = da.cosine_sim(tv, prev_v)
            if s > best_sim:
                best_sim = s
                best_idx = idx

        # Hard calibrated embedding ceiling (0.88)
        if best_sim >= 0.88:
            funnel["gate_text_dedup_ceiling_dropped"] += 1
            continue

        # Gray-zone [0.83, 0.88): invoke live Gemini Decision 2 pairwise arbiter!
        if best_idx >= 0 and best_sim >= 0.83:
            funnel["gate_gray_zone_arbiter_checked"] += 1
            arb = da.evaluate_pair_redundancy(rec, final_records[best_idx], backend=backend)
            tokens["decision_input_tokens"] += int((arb.get("usage") or {}).get("total_input_tokens", 0))
            if arb["p_duplicate"] >= 0.55:
                funnel["gate_gray_zone_arbiter_dropped"] += 1
                continue
            funnel["gate_gray_zone_arbiter_cleared"] += 1

        final_records.append(rec)
        final_vecs.append(tv)

    # --- STEP 5: Commit to LanceDB + Build Native BM25 FTS Index ---
    print(f"[Harvest 5/5] Committing {len(final_records)} gated, deduplicated styles into LanceDB...", flush=True)
    db = ddb.AestheticsDB(db_path)
    commit_res = db.create_or_overwrite(final_records)
    db_stats = db.stats()
    funnel["committed_total"] = len(final_records)

    elapsed = round(time.time() - t0, 2)
    est_dec2_cost = round((tokens["decision_input_tokens"] / 1_000_000.0) * 0.10, 5)
    report = {
        "ok": True,
        "backend": backend,
        "elapsed_sec": elapsed,
        "db_commit": commit_res,
        "funnel": funnel,
        "decision2_usage": {
            **tokens,
            "estimated_decision2_cost_usd": est_dec2_cost,
        },
        "db_stats": db_stats,
    }
    if report_out:
        rp = Path(report_out)
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def generate_tradition_blueprints(
    *,
    backend: str = "gemini",
    max_traditions: int = 378,
    batch_size: int = 10,
    workers: int = 8,
    model: str = ddb.DEFAULT_DISTILL_MODEL,
) -> list[dict[str, Any]]:
    """Expand the 378 orthogonal World Visual Traditions into typed Blueprints + 6-slot Text-SREFs."""
    import dstack_aesthetics_seeds as seeds_mod  # noqa: E402

    entries = seeds_mod.WORLD_TRADITIONS[:max_traditions]
    if backend == "local":
        return [
            {
                "id": f"tradition/{slug}",
                "kind": "blueprint",
                "title": title,
                "family": fam,
                "summary": desc,
                "medium": [fam, slug],
                "aspect_ratios": ["3:4", "16:9"],
                "typography_role": "marginalia",
                "substrate": ["archival-rag"],
                "lineage": [title],
                "source": "world-traditions",
                "license": "MIT / Original",
                "prompt_text": desc,
                "slots": {"SUBJECT_FOCUS": {"type": "string", "examples": ["object", "architecture"]}},
                "branch_rules": {},
                "invariants": [desc],
                "anti_slop": ["no glossy CGI", "no neon slop"],
            }
            for fam, slug, title, desc in entries
        ]

    key = da._require_api_key()
    batches = [entries[i : i + batch_size] for i in range(0, len(entries), batch_size)]

    def _gen_batch(batch: list[tuple[str, str, str, str]]) -> list[dict[str, Any]]:
        lines = "\n".join(
            f"{idx + 1}. id='tradition/{slug}' | family='{fam}' | title='{title}' | core_physics='{desc}'"
            for idx, (fam, slug, title, desc) in enumerate(batch)
        )
        prompt = (
            "Generate a JSON array expanding each numbered authentic real-world visual tradition below into a "
            "concise, strictly SUBJECT-INDEPENDENT Nano Banana Blueprint + 6-slot Text-SREF.\n"
            "STRICT RULES:\n"
            "- Keep EVERY entry 100% subject-portable (ZERO hardcoded specific landmarks, brand names, cities, or characters).\n"
            "- Zero AI slop buzzwords ('8k masterpiece', 'cinematic lighting', 'ultra-detailed', 'trending on artstation').\n"
            "- Write a concrete 70-105 word prompt_text grounded strictly in the physical medium, optics, chemistry, geometry, "
            "substrate texture, and disciplined 2-4 HEX palette unique to THAT specific tradition.\n"
            "- Include 3 typed parameter slots and 1 conditional branch_rules object (2 concrete choices) for compiler pruning.\n"
            "Keys per object: id, title, family, summary, medium (array), aspect_ratios (array), typography_role "
            "('hero-structural'|'overlay-editorial'|'marginalia'|'none'), substrate (array), lineage (array), palette_hexes (array of 3-4 HEX), "
            "prompt_text, slots (object), branch_rules (object), text_sref ({medium_optics, focus_motion, lighting_geometry, chroma_budget, surface_physics, anti_slop}), "
            "invariants (array of 3), anti_slop (array of 3).\n\n"
            f"TRADITIONS:\n{lines}"
        )
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": ddb._build_gen_config(temperature=0.25),
        }
        try:
            resp = da._post_json(f"{da._API_BASE}/models/{model}:generateContent", payload, api_key=key, timeout=90)
            arr = json.loads(ddb._extract_json_text(resp))
            if not isinstance(arr, list):
                return []
            out: list[dict[str, Any]] = []
            for obj in arr:
                if isinstance(obj, dict) and obj.get("id") and obj.get("prompt_text"):
                    obj["kind"] = "blueprint"
                    obj["source"] = "world-traditions"
                    obj["license"] = "MIT / Original"
                    out.append(obj)
            return out
        except Exception:
            return []

    results: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for chunk in ex.map(_gen_batch, batches):
            results.extend(chunk)
    return results


def expand_universe(
    *,
    db_path: str | Path | None = None,
    backend: str = "gemini",
    loc_wpa_limit: int = 55,
    loc_ukiyoe_limit: int = 50,
    loc_maps_limit: int = 30,
    traditions_limit: int = 378,
    workers: int = 10,
    report_out: str | Path | None = None,
) -> dict[str, Any]:
    """Incrementally expand an existing LanceDB aesthetics store with polite sequential LoC plates + 378 orthogonal traditions."""
    t0 = time.time()
    db = ddb.AestheticsDB(db_path)
    existing_rows: list[dict[str, Any]] = []
    if db.has_table():
        tbl = db.open_table()
        existing_rows = tbl.search().select(db._select_meta_columns(include_image_vec=True)).limit(max(1, tbl.count_rows())).to_list()
    print(f"[Expand 1/5] Loaded {len(existing_rows)} existing styles from {db.db_path}", flush=True)

    existing_ids = {r["id"] for r in existing_rows}
    existing_img_vecs = [r["image_vec"] for r in existing_rows if r.get("has_image_vec")]
    existing_text_vecs = [r["text_vec"] for r in existing_rows]

    funnel: dict[str, int] = {
        "existing_before": len(existing_rows),
        "visual_raw": 0,
        "visual_decode_or_minres_dropped": 0,
        "visual_slop_dropped": 0,
        "visual_dedup_dropped": 0,
        "visual_distilled_ok": 0,
        "traditions_raw": 0,
        "gate_text_slop_dropped": 0,
        "gate_subject_leakage_dropped": 0,
        "gate_low_craft_dropped": 0,
        "gate_text_dedup_ceiling_dropped": 0,
        "gate_gray_zone_arbiter_checked": 0,
        "gate_gray_zone_arbiter_dropped": 0,
        "gate_gray_zone_arbiter_cleared": 0,
        "newly_committed": 0,
        "total_after": len(existing_rows),
    }
    tokens = {"decision_input_tokens": 0, "decision_output_tokens": 0}

    # Polite sequential LoC fetching (0.45s gap avoids LoC burst 429s)
    visual_raw: list[dict[str, Any]] = []
    if backend == "gemini":
        for slug, tag, lim, q in [
            ("collections/works-progress-administration-posters", "loc-wpa-posters", loc_wpa_limit, ""),
            ("collections/japanese-fine-prints-pre-1915", "loc-japanese-prints", loc_ukiyoe_limit, ""),
            ("maps", "loc-maps", loc_maps_limit, "topographic contour"),
        ]:
            if lim <= 0:
                continue
            time.sleep(0.5)
            got = harvest_loc_collection(slug, tag, limit=lim, extra_query=q, workers=4)
            print(f"  + {tag:22s}: {len(got)} raw images", flush=True)
            visual_raw.extend(got)
    funnel["visual_raw"] = len(visual_raw)

    # Process visual plates
    print(f"[Expand 2/5] Measuring, pixel-gating & distilling {len(visual_raw)} new visual plates...", flush=True)

    def _measure_and_gate_image(item: dict[str, Any]) -> dict[str, Any] | None:
        try:
            pstats = ddb.measure_image_plate(item["img_bytes"], thumb_max_dim=320, min_dim=220)
            ev = da.evaluate_style_image(item["seed_id"], item["img_bytes"], backend=backend, resolution="medium")
            return {
                **item,
                "plate_stats": pstats,
                "image_scores": ev["scores"],
                "image_vec": ev["image_vec"],
                "img_tokens": int((ev.get("usage") or {}).get("total_input_tokens", 0)),
            }
        except Exception:
            return {"_drop": "decode_or_minres"}

    measured_imgs: list[dict[str, Any]] = []
    if visual_raw:
        with ThreadPoolExecutor(max_workers=workers) as ex:
            for res in ex.map(_measure_and_gate_image, visual_raw):
                if not res or res.get("_drop"):
                    funnel["visual_decode_or_minres_dropped"] += 1
                    continue
                tokens["decision_input_tokens"] += res["img_tokens"]
                sc = res["image_scores"]
                if sc["p_visual_slop"] > 0.45 or sc["visual_craft_score"] < 1.85:
                    funnel["visual_slop_dropped"] += 1
                    continue
                measured_imgs.append(res)

    visual_unique: list[dict[str, Any]] = []
    for item in measured_imgs:
        iv = item["image_vec"]
        if any(da.cosine_sim(iv, prev) >= 0.89 for prev in existing_img_vecs):
            funnel["visual_dedup_dropped"] += 1
            continue
        existing_img_vecs.append(iv)
        visual_unique.append(item)

    def _distill_one(item: dict[str, Any]) -> dict[str, Any] | None:
        try:
            bp = ddb.distill_image_to_blueprint(
                item["img_bytes"],
                item["plate_stats"],
                source_hint=item.get("title_hint", ""),
                backend=backend,
            )
            ps = item["plate_stats"]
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
                "image_scores": item["image_scores"],
            })
            return bp
        except Exception:
            return None

    distilled_visuals: list[dict[str, Any]] = []
    if visual_unique:
        with ThreadPoolExecutor(max_workers=workers) as ex:
            for res in ex.map(_distill_one, visual_unique):
                if res is not None:
                    funnel["visual_distilled_ok"] += 1
                    distilled_visuals.append(res)

    print(f"[Expand 3/5] Expanding {traditions_limit} orthogonal World Visual Traditions...", flush=True)
    trad_bps = generate_tradition_blueprints(backend=backend, max_traditions=traditions_limit, batch_size=10, workers=min(8, workers))
    funnel["traditions_raw"] = len(trad_bps)

    all_new = distilled_visuals + trad_bps
    for c in all_new:
        c["id"] = _slug_unique(str(c.get("id") or "tradition/style"), existing_ids)
        existing_ids.add(c["id"])

    print(f"[Expand 4/5] Running calibrated Decision 2 + Embedding 2 gate on {len(all_new)} new candidates...", flush=True)
    evaluated, text_usage = da.batch_evaluate_corpus(all_new, backend=backend, max_workers=workers)
    tokens["decision_input_tokens"] += text_usage["decision_input_tokens"]

    gated_new: list[dict[str, Any]] = []
    for rec in evaluated:
        sc = rec["scores"]
        if sc["p_slop"] > 0.35:
            funnel["gate_text_slop_dropped"] += 1
            continue
        if sc["p_subject_leakage"] > 0.55:
            funnel["gate_subject_leakage_dropped"] += 1
            continue
        if sc["craft_score"] < 2.2:
            funnel["gate_low_craft_dropped"] += 1
            continue
        gated_new.append(rec)

    # Deduplicate against ALL existing LanceDB rows + newly accepted rows (with gray-zone Decision 2 arbiter!)
    pool_records: list[dict[str, Any]] = [
        {
            "id": r["id"],
            "title": r["title"],
            "medium": json.loads(r.get("medium_json") or "[]"),
            "prompt_text": r.get("prompt_text") or "",
            "slots": json.loads(r.get("slots_json") or "{}"),
        }
        for r in existing_rows
    ]
    pool_vecs = list(existing_text_vecs)
    accepted_new: list[dict[str, Any]] = []

    for rec in gated_new:
        tv = rec["text_vec"]
        best_sim = -1.0
        best_idx = -1
        for idx, pv in enumerate(pool_vecs):
            s = da.cosine_sim(tv, pv)
            if s > best_sim:
                best_sim = s
                best_idx = idx
        if best_sim >= 0.88:
            funnel["gate_text_dedup_ceiling_dropped"] += 1
            continue
        if best_idx >= 0 and best_sim >= 0.83:
            funnel["gate_gray_zone_arbiter_checked"] += 1
            arb = da.evaluate_pair_redundancy(rec, pool_records[best_idx], backend=backend)
            tokens["decision_input_tokens"] += int((arb.get("usage") or {}).get("total_input_tokens", 0))
            if arb["p_duplicate"] >= 0.55:
                funnel["gate_gray_zone_arbiter_dropped"] += 1
                continue
            funnel["gate_gray_zone_arbiter_cleared"] += 1
        accepted_new.append(rec)
        pool_records.append(rec)
        pool_vecs.append(tv)

    print(f"[Expand 5/5] Upserting {len(accepted_new)} newly verified styles into LanceDB...", flush=True)
    commit_res = db.upsert(accepted_new)
    db_stats = db.stats()
    funnel["newly_committed"] = len(accepted_new)
    funnel["total_after"] = db_stats["total_styles"]

    elapsed = round(time.time() - t0, 2)
    est_cost = round((tokens["decision_input_tokens"] / 1_000_000.0) * 0.10, 5)
    report = {
        "ok": True,
        "mode": "expand",
        "backend": backend,
        "elapsed_sec": elapsed,
        "db_commit": commit_res,
        "funnel": funnel,
        "decision2_usage": {**tokens, "estimated_decision2_cost_usd": est_cost},
        "db_stats": db_stats,
    }
    if report_out:
        rp = Path(report_out)
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build or incrementally expand a 500+ style gated multimodal Aesthetics LanceDB.")
    ap.add_argument("--mode", choices=("build", "expand"), default="build")
    ap.add_argument("--db", default=None, help="Target LanceDB path (default: ~/.dstack/aesthetics.lance).")
    ap.add_argument("--backend", choices=("local", "gemini"), default="gemini")
    ap.add_argument("--poster100k", type=int, default=120)
    ap.add_argument("--loc-artist", type=int, default=55)
    ap.add_argument("--loc-wpa", type=int, default=55)
    ap.add_argument("--loc-ukiyoe", type=int, default=50)
    ap.add_argument("--loc-fsa", type=int, default=35)
    ap.add_argument("--loc-maps", type=int, default=30)
    ap.add_argument("--nasa", type=int, default=30)
    ap.add_argument("--matrix", type=int, default=260)
    ap.add_argument("--traditions", type=int, default=378)
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--report-out", default=None)
    args = ap.parse_args(argv)

    if args.mode == "expand":
        rep = expand_universe(
            db_path=args.db,
            backend=args.backend,
            loc_wpa_limit=args.loc_wpa,
            loc_ukiyoe_limit=args.loc_ukiyoe,
            loc_maps_limit=args.loc_maps,
            traditions_limit=args.traditions,
            workers=args.workers,
            report_out=args.report_out,
        )
    else:
        rep = build_universe(
            db_path=args.db,
            backend=args.backend,
            poster100k_limit=args.poster100k,
            loc_artist_limit=args.loc_artist,
            loc_wpa_limit=args.loc_wpa,
            loc_ukiyoe_limit=args.loc_ukiyoe,
            loc_fsa_limit=args.loc_fsa,
            nasa_limit=args.nasa,
            matrix_limit=args.matrix,
            workers=args.workers,
            report_out=args.report_out,
        )
    print(json.dumps(rep, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
