#!/usr/bin/env python3
"""
dstack_transmute.py — Image-First Web Transmutation ("Dream -> Decompose -> Live DOM").

Enables art directors to break free from the CSS rectangular box model and generic SaaS UI
tropes by dreaming non-box visual studies first (`dream_web_studies`), then decomposing and
transmuting the chosen study (`transmute_web_study`) into real semantic, WCAG-verified,
responsive, mask-coupled HTML/SVG/CSS with `<style id="dstack-tokens">` support.

Backend contract:
- `--backend local` (default): Zero network calls and zero `google.genai` imports.
  Synthesizes distinct deterministic study plates in Pillow and runs offline decomposition
  + relief extraction + WCAG token adjustment.
- `--backend gemini`: Explicit 1P `gemini-nano-banana-3` (`v1beta/interactions`) generation and
  semantic multi-layer RGBA decomposition, recording provider, model, latency, usage, and
  SHA-256 receipts.
"""

from __future__ import annotations

import base64
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import html as html_lib
import io
import json
import math
from pathlib import Path
import random
from typing import Any

from PIL import Image, ImageDraw, ImageFilter

import dstack_darkroom
import dstack_product

MODES = ("operate", "read", "persuade", "experience")

_MODE_DIRECTIONS: dict[str, list[dict[str, str]]] = {
    "operate": [
        {
            "id": "watercolor_ledger",
            "name": "Cold-Press Watercolor & Ink Field Sheet",
            "surface_palette": "warm cotton paper #F6F1E7, pine green #2E6F5E, burnt sienna #B84A32, slate ink #1A1D21",
            "composition": (
                "Non-boxed tactile editorial sheet on textured cream cotton rag paper. Hand-painted watercolor "
                "map or organic topography bleeds seamlessly into crisp ink hairline tables and sparse tabular telemetry "
                "on the right, with generous margin breathing room and zero floating rectangular drop-shadow cards."
            ),
        },
        {
            "id": "botanical_ridge",
            "name": "Botanical Ridge-Plot Monograph Plate",
            "surface_palette": "bone vellum #F4EFE4, deep moss #1E5442, muted lichen #6C8A78, charcoal ink #171B1E",
            "composition": (
                "Full-bleed cream parchment surface anchored by a sweeping multi-layered botanical green ink "
                "ridge-area visualization spanning the center horizon, with unboxed hairline callout metrics above "
                "and quiet horizontal rhythm strips below."
            ),
        },
        {
            "id": "drafting_vellum",
            "name": "Architectural Vellum & Prussian Blueprint",
            "surface_palette": "drafting vellum #EFECE4, Prussian blue #214B78, vermilion rule #C03D29, graphite #1B1E23",
            "composition": (
                "Sunlit architectural drafting board aesthetic with subtle engineering gridlines fading softly "
                "into unprinted margins, technical elevation contours overlapping an organic cutaway vignette, "
                "and razor-sharp Swiss tabular numerals pinned with 45-degree leader rules."
            ),
        },
    ],
    "read": [
        {
            "id": "marginalia_essay",
            "name": "Dip-Pen Marginalia & Open Margins",
            "surface_palette": "rag paper #FBF8F1, dip-pen iron-gall ink #1C1A17, ultramarine highlight #294A8D, crimson #A63329",
            "composition": (
                "Wide-margined book spread where delicate dip-pen ink marginalia sketches and numbered footnotes "
                "wrap beside clean editorial serif prose, breaking across invisible grid boundaries over warm paper grain."
            ),
        },
        {
            "id": "torn_watercolor_folio",
            "name": "Torn Watercolor Wash & Translucent Sheet",
            "surface_palette": "salt paper #F5F6F8, cerulean ocean wash #28649C, ochre sepia #8C633A, ink #151922",
            "composition": (
                "Expressive hand-brushed watercolor margin washes frame a breathing central photograph and clean "
                "editorial typography without rectangular borders."
            ),
        },
        {
            "id": "linocut_monograph",
            "name": "Carved Linocut Broadsheet",
            "surface_palette": "off-white newsprint #F2EDE2, woodblock black #161513, terracotta stamp #BC432B",
            "composition": (
                "Bold woodcut & linocut ink relief illustrations integrated directly with sharp grotesque headlines "
                "and asymmetrically placed numbered annotation callouts."
            ),
        },
    ],
    "persuade": [
        {
            "id": "risograph_manifesto",
            "name": "Two-Plate Risograph Broadsheet",
            "surface_palette": "warm cream stock #F4EFE4, cobalt ink #2146C7, terracotta ink #C8452E, carbon #16181E",
            "composition": (
                "Editorial frontispiece using overlapping risograph ink shapes and large display typography "
                "integrated directly with a bold central visual argument, zero SaaS cards or gradients."
            ),
        },
        {
            "id": "atelier_cutaway",
            "name": "Physical Studio Diagram & Specimen Board",
            "surface_palette": "travertine plaster #EFECE5, brushed brass #9C7228, graphite #1B1D22, emerald #1D6346",
            "composition": (
                "Daylight physical studio plate pairing tactile brass/paper specimen geometry with crisp hairline "
                "annotations and clear numerical proof."
            ),
        },
        {
            "id": "swiss_grid_rupture",
            "name": "Constructivist Diagonal Tension Poster",
            "surface_palette": "gallery bone #F6F5F0, signal vermilion #D13423, dense obsidian #121417",
            "composition": (
                "High-contrast editorial typography rupturing a disciplined Swiss baseline grid around an "
                "unframed foreground silhouette."
            ),
        },
    ],
    "experience": [
        {
            "id": "diorama_workbench",
            "name": "Sunlit Physical Diorama Stage",
            "surface_palette": "chalk plaster #F0EBE1, honey oak #C9A97E, cobalt glass #2254A8, carbon #14171D",
            "composition": (
                "Open spatial workbench lit by diagonal afternoon window mullions, leaving clean negative space "
                "in the upper band for tethered 45-degree leader callouts over moving mechanical hardware."
            ),
        },
        {
            "id": "ink_wash_theater",
            "name": "Interactive Ink-Wash Paper Stage",
            "surface_palette": "ivory rice paper #F7F4EC, indigo wash #223B6E, vermilion seal #BE392A",
            "composition": (
                "Flowing ink-wash contour fields responding to a single interactive state lever, framed asymmetrically "
                "with generous open negative space."
            ),
        },
        {
            "id": "blueprint_kinematics",
            "name": "Engineering Kinematics Elevation Study",
            "surface_palette": "vellum #F2EFE7, deep cyanotype #1B446E, brass #A87A2A",
            "composition": (
                "Clean sectional drawing paired with moving brass-toned linkages and live quantitative delta stamps."
            ),
        },
    ],
}

_ANTI_SLOP_CLAUSE = (
    "Strictly avoid dark purple or indigo linear-gradient hero banners, glowing neon pills, "
    "glassmorphism floating SaaS widget boxes, and uniform rectangular Flexbox card grids. "
    "Embrace continuous physical surface space where organic forms, ink lines, and paper grain flow freely."
)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _aspect_size(aspect_ratio: str, long_edge: int = 960) -> tuple[int, int]:
    ratio = dstack_darkroom._NB3_SUPPORTED_RATIOS.get(aspect_ratio, 16.0 / 9.0)
    if ratio >= 1.0:
        w = int(long_edge)
        h = max(64, int(round(w / ratio)))
    else:
        h = int(long_edge)
        w = max(64, int(round(h * ratio)))
    return w, h


def _summarize_data_for_prompt(data: dict[str, Any] | None) -> str:
    if not isinstance(data, dict) or not data:
        return ""
    parts: list[str] = []
    if data.get("title"):
        parts.append(f"Primary title: {data['title']}")
    if data.get("subtitle"):
        parts.append(f"Subtitle: {data['subtitle']}")
    metrics = data.get("metrics")
    if isinstance(metrics, list) and metrics:
        formatted = []
        for m in metrics[:8]:
            if isinstance(m, dict):
                lbl = str(m.get("label") or "").strip()
                val = str(m.get("value") or "").strip()
                if lbl and val:
                    formatted.append(f"{lbl}: {val}")
        if formatted:
            parts.append("Real metrics: " + ", ".join(formatted))
    sections = data.get("sections") or data.get("nav")
    if isinstance(sections, list) and sections:
        parts.append("Sections: " + ", ".join(str(s) for s in sections[:6]))
    controls = data.get("controls")
    if isinstance(controls, list) and controls:
        parts.append("Interactive controls: " + ", ".join(str(c) for c in controls[:5]))
    return " | ".join(parts)


def _synthesize_local_study_plate(
    study_id: str,
    title: str,
    brief: str,
    out_path: Path,
    *,
    idx: int,
    size: tuple[int, int],
) -> dict[str, Any]:
    """Generate a deterministic, visually distinct offline web-study plate in Pillow."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    w, h = size
    palettes = [
        ((246, 241, 231), (229, 239, 232), (38, 108, 86), (186, 74, 50), (26, 29, 34)),
        ((243, 239, 228), (223, 233, 243), (33, 75, 120), (192, 61, 41), (24, 27, 35)),
        ((250, 246, 239), (244, 228, 221), (184, 58, 42), (46, 86, 128), (22, 20, 20)),
        ((239, 244, 238), (218, 234, 222), (24, 92, 64), (168, 118, 44), (19, 26, 22)),
    ]
    bg, wash, primary, accent, ink = palettes[idx % len(palettes)]
    seed = int.from_bytes(hashlib.sha256(f"{study_id}:{brief}:{idx}".encode("utf-8")).digest()[:8], "big")
    rng = random.Random(seed)

    im = Image.new("RGB", (w, h), bg)
    draw = ImageDraw.Draw(im)

    # Organic non-rectangular watercolor/vellum background washes (no CSS boxes!)
    if idx % 3 == 0:
        draw.ellipse(
            (int(w * 0.04), int(h * 0.14), int(w * 0.56), int(h * 0.90)),
            fill=wash,
        )
        draw.pieslice(
            (int(w * 0.09), int(h * 0.24), int(w * 0.49), int(h * 0.80)),
            start=15,
            end=295,
            fill=primary,
        )
    elif idx % 3 == 1:
        pts_top = [(0, int(h * 0.68))]
        for step in range(9):
            px_x = int(w * (step / 8.0))
            px_y = int(h * (0.36 + 0.18 * math.sin(step * 0.9 + idx)))
            pts_top.append((px_x, px_y))
        pts_top.extend([(w, int(h * 0.72)), (w, h), (0, h)])
        draw.polygon(pts_top, fill=wash)
        ridge = [(int(w * (s / 12.0)), int(h * (0.48 + 0.12 * math.cos(s * 0.85 + idx)))) for s in range(13)]
        draw.line(ridge, fill=primary, width=max(4, w // 120))
    else:
        draw.polygon(
            [
                (int(w * 0.03), int(h * 0.18)),
                (int(w * 0.62), int(h * 0.10)),
                (int(w * 0.52), int(h * 0.88)),
                (int(w * 0.05), int(h * 0.82)),
            ],
            fill=wash,
        )
        draw.arc(
            (int(w * 0.12), int(h * 0.22), int(w * 0.54), int(h * 0.78)),
            start=20,
            end=260,
            fill=primary,
            width=max(5, w // 110),
        )

    # Accent organic route / focal ink stroke + hairline metric marks on opposite quadrant
    curve = []
    for s in range(10):
        t = s / 9.0
        cx = int(w * (0.14 + 0.34 * t + 0.03 * math.sin(t * math.tau + idx)))
        cy = int(h * (0.58 - 0.18 * math.sin(t * math.pi + idx * 0.4)))
        curve.append((cx, cy))
    draw.line(curve, fill=accent, width=max(3, w // 160))
    for k, (mx, my) in enumerate(curve[::2]):
        r = max(5, w // 90)
        draw.ellipse((mx - r, my - r, mx + r, my + r), fill=accent if k == 0 else bg, outline=ink, width=2)

    # Editorial hairline typography bands (unboxed!)
    rule_x0 = int(w * 0.60)
    rule_x1 = int(w * 0.94)
    draw.rectangle((int(w * 0.06), int(h * 0.08), int(w * 0.44), int(h * 0.115)), fill=ink)
    draw.line((int(w * 0.06), int(h * 0.14), int(w * 0.94), int(h * 0.14)), fill=ink, width=2)
    for row in range(5):
        ry = int(h * (0.24 + row * 0.12))
        bar_w = int((rule_x1 - rule_x0) * rng.uniform(0.45, 0.95))
        draw.line((rule_x0, ry, rule_x1, ry), fill=ink, width=1)
        draw.rectangle((rule_x0, ry + 8, rule_x0 + bar_w, ry + 16), fill=primary if row % 2 == 0 else accent)

    raw_buf = io.BytesIO()
    im.filter(ImageFilter.SMOOTH_MORE).save(raw_buf, format="PNG", optimize=True)
    raw = raw_buf.getvalue()
    out_path.write_bytes(raw)
    return {
        "id": study_id,
        "name": title,
        "backend": "local",
        "provider": "local-deterministic",
        "model": "pillow-dream-study-v1",
        "latency_s": 0.0,
        "usage": {},
        "path": str(out_path),
        "bytes": len(raw),
        "sha256": _sha256_bytes(raw),
    }


def _generate_gemini_study_plate(
    study_id: str,
    title: str,
    prompt: str,
    out_path: Path,
    *,
    aspect_ratio: str,
    model: str,
    api_key: str,
) -> dict[str, Any]:
    """Generate a live Nano Banana 3 visual web study via v1beta/interactions."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    last_err: str | None = None
    candidates = [model] + ([] if model == "gemini-nano-banana-2.1" else ["gemini-nano-banana-2.1"])
    for candidate_model in candidates:
        try:
            payload = {
                "model": candidate_model,
                "input": prompt,
                "response_format": {
                    "type": "image",
                    "mime_type": "image/png",
                    "aspect_ratio": aspect_ratio,
                },
                "store": False,
            }
            data, latency_s = dstack_darkroom._nb3_interactions_post(payload, api_key=api_key, timeout=200)
            media = dstack_darkroom._extract_interaction_media(data)
            if not media:
                raise ValueError(f"{candidate_model} returned 0 images (status={data.get('status')}).")
            raw = media[0]["raw"]
            out_path.write_bytes(raw)
            return {
                "id": study_id,
                "name": title,
                "backend": "gemini",
                "provider": "gemini-developer-api",
                "model": candidate_model,
                "latency_s": latency_s,
                "usage": data.get("usage") or {},
                "path": str(out_path),
                "bytes": len(raw),
                "sha256": _sha256_bytes(raw),
            }
        except Exception as exc:
            last_err = str(exc)
    raise ValueError(f"Live Gemini study generation failed for {study_id}: {last_err}")


def dream_web_studies(
    brief: str,
    out_dir: str | Path,
    *,
    mode: str = "operate",
    data: dict[str, Any] | None = None,
    directions: list[dict[str, Any]] | None = None,
    count: int = 3,
    aspect_ratio: str = "16:9",
    backend: str = "local",
    model: str = dstack_darkroom._NB3_DEFAULT_MODEL,
    blind: bool = False,
    seed: int = 42,
    key_out: str | Path | None = None,
    title: str | None = None,
) -> dict[str, Any]:
    """Generate box-breaking visual web studies (`dream-web`) and assemble a pin-up comparison sheet."""
    if not isinstance(brief, str) or not brief.strip():
        raise ValueError("dream-web requires a non-empty design brief.")
    if mode not in MODES:
        raise ValueError(f"Unsupported surface mode {mode!r}; expected one of {MODES}.")
    if backend not in ("local", "gemini"):
        raise ValueError(f"Unsupported backend {backend!r}; choose 'local' or 'gemini'.")
    if not isinstance(count, int) or not 2 <= count <= 6:
        raise ValueError(f"count must be an integer between 2 and 6, got {count!r}.")
    if aspect_ratio not in dstack_darkroom._NB3_SUPPORTED_RATIOS:
        raise ValueError(
            f"Unsupported aspect_ratio {aspect_ratio!r}; expected one of {tuple(dstack_darkroom._NB3_SUPPORTED_RATIOS)}."
        )

    out_root = Path(out_dir).resolve()
    out_root.mkdir(parents=True, exist_ok=True)
    data_summary = _summarize_data_for_prompt(data)

    resolved_dirs: list[dict[str, str]] = []
    if directions is not None:
        if not isinstance(directions, list) or len(directions) < 2:
            raise ValueError("--directions must supply a JSON list of at least 2 direction objects.")
        for idx, item in enumerate(directions[:count]):
            if not isinstance(item, dict):
                raise ValueError(f"Direction #{idx + 1} must be an object.")
            did = str(item.get("id") or f"study_{idx + 1}").strip()
            dname = str(item.get("name") or did).strip()
            raw_prompt = str(item.get("prompt") or "").strip()
            if not raw_prompt:
                medium = str(item.get("medium") or "continuous organic surface with physical craft medium").strip()
                claim = str(item.get("claim") or item.get("proof") or brief).strip()
                raw_prompt = (
                    f"High-craft full-screen web interface mockup for: {brief.strip()}. "
                    f"Visual direction ({dname}): {medium}. Core thesis: {claim}. "
                    + (f"Content ground truth: {data_summary}. " if data_summary else "")
                    + _ANTI_SLOP_CLAUSE
                )
            resolved_dirs.append({"id": did, "name": dname, "prompt": raw_prompt})
        if len(resolved_dirs) < 2:
            raise ValueError("Need at least 2 valid directions for dream-web comparison.")
    else:
        presets = _MODE_DIRECTIONS[mode]
        for idx in range(count):
            base = presets[idx % len(presets)]
            did = base["id"] if idx < len(presets) else f"{base['id']}_{idx + 1}"
            dname = base["name"]
            prompt = (
                f"High-craft full-screen editorial web application design mockup (16:9 viewport) for: {brief.strip()}. "
                f"Surface mode: {mode}. Aesthetic direction ({dname}): palette using {base['surface_palette']}. "
                f"Layout architecture: {base['composition']} "
                + (f"Real information and telemetry to compose around: {data_summary}. " if data_summary else "")
                + f"{_ANTI_SLOP_CLAUSE} Zero browser frame chrome, zero Lorem Ipsum."
            )
            resolved_dirs.append({"id": did, "name": dname, "prompt": prompt})

    study_results: list[dict[str, Any]] = []
    size = _aspect_size(aspect_ratio, long_edge=960)

    if backend == "local":
        for idx, d in enumerate(resolved_dirs):
            safe_id = "".join(ch if (ch.isalnum() or ch in ("_", "-")) else "_" for ch in d["id"])
            img_path = out_root / f"study_{idx + 1:02d}_{safe_id}.png"
            rec = _synthesize_local_study_plate(d["id"], d["name"], brief, img_path, idx=idx, size=size)
            rec["prompt"] = d["prompt"]
            study_results.append(rec)
    else:
        api_key = dstack_darkroom._resolve_gemini_api_key()
        if not api_key:
            raise ValueError("gemini backend requires GEMINI_API_KEY, GOOGLE_API_KEY, or GEMINI_ACCESS_TOKEN.")
        ordered: dict[int, dict[str, Any]] = {}
        with ThreadPoolExecutor(max_workers=min(3, len(resolved_dirs))) as pool:
            futs = {}
            for idx, d in enumerate(resolved_dirs):
                safe_id = "".join(ch if (ch.isalnum() or ch in ("_", "-")) else "_" for ch in d["id"])
                img_path = out_root / f"study_{idx + 1:02d}_{safe_id}.png"
                fut = pool.submit(
                    _generate_gemini_study_plate,
                    d["id"],
                    d["name"],
                    d["prompt"],
                    img_path,
                    aspect_ratio=aspect_ratio,
                    model=model,
                    api_key=api_key,
                )
                futs[fut] = (idx, d["prompt"])
            for fut in as_completed(futs):
                idx, pr = futs[fut]
                res = fut.result()
                res["prompt"] = pr
                ordered[idx] = res
        study_results = [ordered[i] for i in range(len(resolved_dirs))]

    from dstack_cli import comp_sheet

    pinup_html = out_root / "dream_pinup.html"
    actual_key_out = Path(key_out).resolve() if key_out is not None else (out_root / "dream_answer_key.json")
    sheet_title = title or f"Dream-Web Studies — {brief.strip()[:64]}"
    sheet = comp_sheet(
        [r["path"] for r in study_results],
        pinup_html,
        titles=[r["name"] for r in study_results],
        notes=[f"{r['id']} · {r['model']}" for r in study_results],
        blind=blind,
        seed=seed,
        key_out=actual_key_out if blind else None,
        title=sheet_title,
    )

    manifest = {
        "ok": True,
        "command": "dream-web",
        "brief": brief.strip(),
        "mode": mode,
        "backend": backend,
        "provider": "gemini-developer-api" if backend == "gemini" else "local-deterministic",
        "aspect_ratio": aspect_ratio,
        "pinup_html": str(pinup_html),
        "key_out": sheet.get("key_path"),
        "blind": bool(blind),
        "studies": study_results,
    }
    manifest_path = out_root / "dream_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    manifest["manifest_path"] = str(manifest_path)
    return manifest


def _rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(
        max(0, min(255, int(round(rgb[0])))),
        max(0, min(255, int(round(rgb[1])))),
        max(0, min(255, int(round(rgb[2])))),
    )


def _blend_hex(hex_a: str, hex_b: str, t: float) -> str:
    ra, ga, ba = dstack_product._hex_to_rgb(hex_a)
    rb, gb, bb = dstack_product._hex_to_rgb(hex_b)
    return _rgb_to_hex((ra * (1.0 - t) + rb * t, ga * (1.0 - t) + gb * t, ba * (1.0 - t) + bb * t))


def _ensure_wcag_contrast(fg_hex: str, bg_hexes: list[str], *, min_ratio: float = 4.5) -> str:
    """Adjust foreground color luminance toward black or white until WCAG >= min_ratio against all grounds."""
    def passes(cand: str) -> bool:
        return all(dstack_product._wcag_ratio(cand, bg) >= min_ratio for bg in bg_hexes)

    if passes(fg_hex):
        return fg_hex

    # Try darkening toward black and lightening toward white, pick highest/first satisfying minimal shift
    candidates: list[tuple[float, str]] = []
    for target in ("#0F1216", "#FAF9F5"):
        for step in range(1, 21):
            t = step / 20.0
            cand = _blend_hex(fg_hex, target, t)
            if passes(cand):
                candidates.append((t, cand))
                break
    if candidates:
        candidates.sort(key=lambda item: item[0])
        return candidates[0][1]

    # Hard fallback guaranteeing contrast on average ground luminance
    avg_lum = sum(dstack_product._relative_luminance(dstack_product._hex_to_rgb(bg)) for bg in bg_hexes) / max(1, len(bg_hexes))
    return "#121519" if avg_lum > 0.35 else "#F7F5EF"


def _sample_palette_from_layers(
    src_path: Path, l0_path: Path, l1_path: Path | None
) -> dict[str, Any]:
    """Extract WCAG-compliant surface, ink, muted-ink, and accent tokens from decomposed layers."""
    with Image.open(l0_path) as im0:
        rgb0 = im0.convert("RGB").resize((64, 64), Image.Resampling.BILINEAR)
        px0 = list(rgb0.getdata())

    # Median ground channel values from L0 substrate
    rs = sorted(p[0] for p in px0)
    gs = sorted(p[1] for p in px0)
    bs = sorted(p[2] for p in px0)
    mid = len(rs) // 2
    paper_rgb = (rs[mid], gs[mid], bs[mid])
    paper_hex = _rgb_to_hex(paper_rgb)

    with Image.open(src_path) as ims:
        src_small = ims.convert("RGB").resize((80, 80), Image.Resampling.BILINEAR)
        src_px = list(src_small.getdata())

    fg_pixels: list[tuple[int, int, int]] = []
    if l1_path and l1_path.is_file():
        with Image.open(l1_path) as im1:
            rgba1 = im1.convert("RGBA").resize((80, 80), Image.Resampling.BILINEAR)
            fg_pixels = [(r, g, b) for (r, g, b, a) in rgba1.getdata() if a > 32]
    if not fg_pixels:
        fg_pixels = src_px

    # Find highest-chroma mid-tone color for accent, and darkest/lightest contrastive color for ink
    best_accent_rgb = None
    best_chroma = -1.0
    for r, g, b in fg_pixels:
        chroma = max(r, g, b) - min(r, g, b)
        lum = 0.299 * r + 0.587 * g + 0.114 * b
        if 36 <= lum <= 220 and chroma > best_chroma:
            best_chroma = float(chroma)
            best_accent_rgb = (r, g, b)
    if best_accent_rgb is None or best_chroma < 18:
        best_accent_rgb = (33, 92, 118) if sum(paper_rgb) / 3 > 128 else (120, 178, 224)

    paper_lum = dstack_product._relative_luminance(paper_rgb)
    is_light = paper_lum >= 0.35
    surface_tint = _blend_hex(paper_hex, _rgb_to_hex(best_accent_rgb), 0.08 if is_light else 0.14)

    raw_ink = "#16191F" if is_light else "#F4F2EC"
    raw_muted = _blend_hex(raw_ink, paper_hex, 0.32)
    raw_accent = _rgb_to_hex(best_accent_rgb)

    grounds = [paper_hex, surface_tint]
    ink_hex = _ensure_wcag_contrast(raw_ink, grounds, min_ratio=7.0)
    muted_hex = _ensure_wcag_contrast(raw_muted, grounds, min_ratio=4.6)
    accent_hex = _ensure_wcag_contrast(raw_accent, grounds, min_ratio=4.55)

    return {
        "--paper-color": paper_hex,
        "--surface-tint": surface_tint,
        "--ink-color": ink_hex,
        "--muted-ink": muted_hex,
        "--accent-color": accent_hex,
        "contrast": {
            "wcag_ink_ratio": min(dstack_product._wcag_ratio(ink_hex, g) for g in grounds),
            "wcag_muted_ratio": min(dstack_product._wcag_ratio(muted_hex, g) for g in grounds),
            "wcag_accent_ratio": min(dstack_product._wcag_ratio(accent_hex, g) for g in grounds),
        },
    }


def _extract_organic_silhouette(l1_path: Path | None) -> dict[str, Any]:
    """Trace an RGBA foreground plate into a CSS polygon and SVG objectBoundingBox mask."""
    default_pts: list[tuple[float, float]] = [
        (0.08, 0.10), (0.34, 0.04), (0.68, 0.06), (0.91, 0.16),
        (0.96, 0.44), (0.92, 0.74), (0.82, 0.93), (0.48, 0.96),
        (0.16, 0.91), (0.04, 0.68), (0.05, 0.36),
    ]
    pts = list(default_pts)

    if l1_path and l1_path.is_file():
        with Image.open(l1_path) as im:
            rgba = im.convert("RGBA")
            w, h = rgba.size
            if max(w, h) > 128:
                rgba = rgba.resize((96, max(16, round(96 * h / max(1, w)))), Image.Resampling.BILINEAR)
            rw, rh = rgba.size
            alpha = rgba.split()[3].load()
            bands = 10
            left_pts: list[tuple[float, float]] = []
            right_pts: list[tuple[float, float]] = []
            for bi in range(bands):
                y0 = int(bi * rh / bands)
                y1 = max(y0 + 1, int((bi + 1) * rh / bands))
                min_x = rw
                max_x = -1
                for y in range(y0, y1):
                    for x in range(rw):
                        if alpha[x, y] > 24:
                            if x < min_x:
                                min_x = x
                            if x > max_x:
                                max_x = x
                cy = ((y0 + y1) * 0.5) / max(1, rh)
                if max_x > min_x + max(4, rw // 12):
                    lx = max(0.01, min(0.99, min_x / rw))
                    rx = max(0.01, min(0.99, (max_x + 1) / rw))
                    left_pts.append((round(lx, 3), round(cy, 3)))
                    right_pts.append((round(rx, 3), round(cy, 3)))
            if len(left_pts) >= 4:
                pts = right_pts + list(reversed(left_pts))

    css_poly = "polygon(" + ", ".join(f"{x * 100:.1f}% {y * 100:.1f}%" for x, y in pts) + ")"
    svg_path = "M " + " L ".join(f"{x:.3f} {y:.3f}" for x, y in pts) + " Z"
    notch_svg = (
        '<mask id="dstack-card-notch" maskContentUnits="objectBoundingBox">'
        '<rect width="1" height="1" fill="white" />'
        '<path d="M 1.1,0 C 0.36,0.12 0.36,0.88 1.1,1 L 1.1,0 Z" fill="black" />'
        "</mask>"
    )
    return {
        "points": pts,
        "organic_polygon_css": css_poly,
        "organic_mask_svg_path": svg_path,
        "adjacent_notch_mask_svg": notch_svg,
    }


def _synthesize_grain_png(out_path: Path, seed_tag: str) -> Path:
    """Create a subtle tileable grayscale RGBA grain texture PNG for CSS mask/texture coupling."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    size = 128
    rng = random.Random(int.from_bytes(hashlib.sha256(seed_tag.encode("utf-8")).digest()[:8], "big"))
    im = Image.new("RGBA", (size, size), (24, 24, 24, 0))
    px = im.load()
    for y in range(size):
        for x in range(size):
            a = rng.randint(4, 24)
            v = rng.randint(18, 42)
            px[x, y] = (v, v, v, a)
    im.filter(ImageFilter.GaussianBlur(radius=0.6)).save(out_path, format="PNG", optimize=True)
    return out_path


def _file_to_data_uri(fp: Path, *, max_edge: int = 1280, fmt: str = "WEBP", quality: int = 82) -> str:
    ext = fmt.upper()
    if ext == "PNG":
        with Image.open(fp) as im:
            rgba = im.convert("RGBA")
            if max(rgba.width, rgba.height) > max_edge:
                scale = max_edge / float(max(rgba.width, rgba.height))
                rgba = rgba.resize((max(8, round(rgba.width * scale)), max(8, round(rgba.height * scale))), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            rgba.save(buf, format="PNG", optimize=True)
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    with Image.open(fp) as im:
        rgb = im.convert("RGB")
        if max(rgb.width, rgb.height) > max_edge:
            scale = max_edge / float(max(rgb.width, rgb.height))
            rgb = rgb.resize((max(8, round(rgb.width * scale)), max(8, round(rgb.height * scale))), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        rgb.save(buf, format="WEBP", quality=quality)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def _build_transmuted_assets(
    *,
    tokens: dict[str, Any],
    silhouette: dict[str, Any],
    l0_path: Path,
    l1_path: Path | None,
    grain_path: Path,
    mode: str,
    title: str,
    data: dict[str, Any] | None,
) -> tuple[str, str]:
    """Build reusable transmute_tokens.css and zero-CDN responsive transmuted_scaffold.html."""
    heading_font = 'Georgia, "Iowan Old Style", serif' if mode in ("read", "persuade") else '-apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", sans-serif'
    heading_size = "2.25rem" if mode in ("read", "persuade") else "2.0rem"
    body_size = "1rem"
    canvas_max_w = "1080px"
    mask_feather = "18px"

    token_map = {
        "--paper-color": tokens["--paper-color"],
        "--surface-tint": tokens["--surface-tint"],
        "--ink-color": tokens["--ink-color"],
        "--muted-ink": tokens["--muted-ink"],
        "--accent-color": tokens["--accent-color"],
        "--heading-font": heading_font,
        "--heading-size": heading_size,
        "--body-size": body_size,
        "--canvas-max-w": canvas_max_w,
        "--mask-feather": mask_feather,
    }
    tokens_body = "\n".join(f"  {k}: {v};" for k, v in token_map.items())

    l0_uri = _file_to_data_uri(l0_path, max_edge=960, fmt="WEBP", quality=78)
    l1_uri = _file_to_data_uri(l1_path, max_edge=760, fmt="PNG") if (l1_path and l1_path.is_file()) else l0_uri
    grain_uri = "data:image/png;base64," + base64.b64encode(grain_path.read_bytes()).decode("ascii")

    css_rules = f"""<style id="dstack-tokens">:root {{
{tokens_body}
}}</style>
<style>
  *, *::before, *::after {{ box-sizing: border-box; }}
  html {{ font-size: 16px; }}
  body {{
    margin: 0;
    min-height: 100dvh;
    background-color: var(--paper-color);
    color: var(--ink-color);
    font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", sans-serif;
    font-size: var(--body-size);
    line-height: 1.55;
    overflow-wrap: break-word;
    background-image: linear-gradient(165deg, var(--paper-color) 0%, var(--surface-tint) 100%);
  }}
  :where(button, a, input, [tabindex]):focus-visible {{
    outline: 2px solid var(--accent-color);
    outline-offset: 3px;
  }}
  .dstack-shell {{
    position: relative;
    max-width: var(--canvas-max-w);
    margin: 0 auto;
    padding: max(20px, env(safe-area-inset-top, 0px)) max(20px, env(safe-area-inset-right, 0px)) max(32px, env(safe-area-inset-bottom, 0px)) max(20px, env(safe-area-inset-left, 0px));
  }}
  .dstack-header {{
    border-bottom: 1.5px solid var(--ink-color);
    padding-bottom: 14px;
    margin-bottom: 24px;
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: baseline;
    gap: 12px;
  }}
  .dstack-kicker {{
    font-family: ui-monospace, "SF Mono", Menlo, monospace;
    font-size: 12px;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--accent-color);
    margin: 0 0 6px;
  }}
  h1 {{
    margin: 0;
    font-family: var(--heading-font);
    font-size: var(--heading-size);
    line-height: 1.12;
    letter-spacing: -0.02em;
    color: var(--ink-color);
    text-wrap: balance;
  }}
  .dstack-sub {{
    margin: 6px 0 0;
    color: var(--muted-ink);
    max-width: 62ch;
    text-wrap: pretty;
  }}
  .dstack-controls {{
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
  }}
  .dstack-btn {{
    appearance: none;
    border: 1.5px solid var(--accent-color);
    background: transparent;
    color: var(--accent-color);
    font: 600 13px/1.2 -apple-system, BlinkMacSystemFont, "Inter", sans-serif;
    padding: 8px 14px;
    min-height: 44px;
    border-radius: 999px;
    cursor: pointer;
    transition: background-color 140ms ease, color 140ms ease;
  }}
  .dstack-btn[aria-pressed="true"] {{
    background-color: var(--accent-color);
    color: var(--paper-color);
  }}
  .dstack-stage-grid {{
    display: grid;
    grid-template-columns: minmax(0, 1.15fr) minmax(0, 0.85fr);
    gap: 28px;
    align-items: start;
  }}
  .dstack-plate-wrap {{
    position: relative;
    padding: 8px;
    background-color: var(--surface-tint);
    border-radius: calc(var(--mask-feather) * 0.75);
  }}
  .dstack-masked-plate {{
    display: block;
    width: 100%;
    max-width: 100%;
    height: auto;
    aspect-ratio: 16 / 10;
    object-fit: cover;
    -webkit-mask-image: url(#dstack-organic-mask);
    mask-image: url(#dstack-organic-mask);
    -webkit-mask-size: 100% 100%;
    mask-size: 100% 100%;
    -webkit-mask-repeat: no-repeat;
    mask-repeat: no-repeat;
  }}
  @supports (not (mask-image: url(#x))) and (not (-webkit-mask-image: url(#x))) {{
    .dstack-masked-plate {{
      clip-path: {silhouette["organic_polygon_css"]};
    }}
  }}
  .dstack-metrics {{
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 14px 20px;
    border-top: 1px solid var(--muted-ink);
    padding-top: 14px;
  }}
  .dstack-metric {{
    border-bottom: 1px solid var(--surface-tint);
    padding-bottom: 10px;
  }}
  .dstack-metric-label {{
    display: block;
    font-size: 12px;
    color: var(--muted-ink);
    text-transform: uppercase;
    letter-spacing: 0.05em;
  }}
  .dstack-metric-val {{
    display: block;
    margin-top: 2px;
    font-size: 1.55rem;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
    color: var(--ink-color);
  }}
  /* Adjacent Element SVG Masking so body text is NEVER clipped */
  .dstack-shaped-card {{
    display: flex;
    margin-top: 18px;
    filter: drop-shadow(0 6px 14px rgba(18, 22, 28, 0.08));
  }}
  .dstack-card-body {{
    flex: 1;
    background-color: var(--surface-tint);
    color: var(--ink-color);
    padding: 16px 18px;
    border-top-left-radius: 14px;
    border-bottom-left-radius: 14px;
    border-left: 3px solid var(--accent-color);
  }}
  .dstack-card-body h2 {{
    margin: 0 0 4px;
    font-size: 1.05rem;
    font-family: var(--heading-font);
  }}
  .dstack-card-body p {{
    margin: 0;
    font-size: 14px;
    color: var(--muted-ink);
  }}
  .dstack-card-accent {{
    width: 44px;
    flex-shrink: 0;
    background-color: var(--surface-tint);
    border-top-right-radius: 14px;
    border-bottom-right-radius: 14px;
    -webkit-mask-image: url(#dstack-card-notch);
    mask-image: url(#dstack-card-notch);
    -webkit-mask-size: 100% 100%;
    mask-size: 100% 100%;
  }}
  .dstack-substrate-overlay {{
    position: fixed;
    inset: 0;
    pointer-events: none;
    opacity: 0.08;
    background-image: url("{grain_uri}");
    background-repeat: repeat;
    mix-blend-mode: multiply;
  }}
  @media (max-width: 740px) {{
    .dstack-stage-grid {{
      grid-template-columns: minmax(0, 1fr);
    }}
  }}
  @media (prefers-reduced-motion: reduce) {{
    *, *::before, *::after {{
      transition-duration: 0.01ms !important;
      animation-duration: 0.01ms !important;
    }}
  }}
</style>"""

    safe_title = html_lib.escape(title or (data or {}).get("title") or "Transmuted Image-First Surface")
    safe_sub = html_lib.escape((data or {}).get("subtitle") or "Decomposed from an image-first study into WCAG-verified tokens, SVG masks, and responsive semantic DOM.")
    raw_metrics = (data or {}).get("metrics") or [
        {"label": "Primary Distance", "value": "12.4 km"},
        {"label": "Moving Time", "value": "58:21"},
        {"label": "Avg Pace", "value": "4:42 /km"},
        {"label": "Elevation Gain", "value": "186 m"},
    ]
    metrics_html = "\n".join(
        f'<div class="dstack-metric" data-group="{"primary" if i < 2 else "secondary"}">'
        f'<span class="dstack-metric-label">{html_lib.escape(str(m.get("label", "")))}</span>'
        f'<strong class="dstack-metric-val">{html_lib.escape(str(m.get("value", "")))}</strong>'
        f"</div>"
        for i, m in enumerate(raw_metrics[:6])
        if isinstance(m, dict)
    )
    controls = (data or {}).get("controls") or ["All Layers", "Primary Only"]
    ctrl_buttons = "\n".join(
        f'<button type="button" class="dstack-btn" data-filter="{i}" aria-pressed="{"true" if i == 0 else "false"}">{html_lib.escape(str(c))}</button>'
        for i, c in enumerate(controls[:3])
    )

    scaffold_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{safe_title}</title>
{css_rules}
</head>
<body>
<div class="dstack-substrate-overlay" aria-hidden="true"></div>
<svg width="0" height="0" style="position:absolute" aria-hidden="true">
  <defs>
    <mask id="dstack-organic-mask" maskContentUnits="objectBoundingBox">
      <path d="{silhouette["organic_mask_svg_path"]}" fill="white" />
    </mask>
    {silhouette["adjacent_notch_mask_svg"]}
  </defs>
</svg>
<main class="dstack-shell">
  <header class="dstack-header">
    <div>
      <p class="dstack-kicker">Dream -&gt; Decompose -&gt; Live DOM</p>
      <h1>{safe_title}</h1>
      <p class="dstack-sub">{safe_sub}</p>
    </div>
    <div class="dstack-controls" role="group" aria-label="View filters">
      {ctrl_buttons}
    </div>
  </header>
  <section class="dstack-stage-grid" aria-label="Organic illustration and live telemetry">
    <div class="dstack-plate-wrap">
      <img class="dstack-masked-plate" src="{l1_uri}" alt="Decomposed foreground plate integrated with organic SVG mask">
    </div>
    <div>
      <div class="dstack-metrics" id="dstack-metrics">
        {metrics_html}
      </div>
      <div class="dstack-shaped-card">
        <div class="dstack-card-body">
          <h2>Unmasked Semantic Callout</h2>
          <p>Adjacent Element SVG Masking shapes the container edge without ever clipping readable copy or tabular data.</p>
        </div>
        <div class="dstack-card-accent" aria-hidden="true"></div>
      </div>
    </div>
  </section>
</main>
<script>
(() => {{
  const btns = Array.from(document.querySelectorAll('.dstack-btn'));
  const rows = Array.from(document.querySelectorAll('.dstack-metric'));
  btns.forEach((btn, idx) => {{
    btn.addEventListener('click', () => {{
      btns.forEach((b, j) => b.setAttribute('aria-pressed', String(j === idx)));
      rows.forEach((row) => {{
        row.style.display = (idx === 1 && row.dataset.group !== 'primary') ? 'none' : '';
      }});
    }});
  }});
  window.__DSTACK_READY__ = true;
}})();
</script>
</body>
</html>
"""
    return css_rules, scaffold_html


def transmute_web_study(
    image_path: str | Path,
    out_dir: str | Path,
    *,
    data: dict[str, Any] | None = None,
    title: str | None = None,
    mode: str = "operate",
    backend: str = "local",
    scaffold: bool = True,
) -> dict[str, Any]:
    """Decompose an image study into WCAG tokens, organic SVG masks, relief/grain textures, and live DOM."""
    src = Path(image_path).resolve()
    if not src.is_file():
        raise FileNotFoundError(f"Study image not found: {src}")
    if mode not in MODES:
        raise ValueError(f"Unsupported surface mode {mode!r}; expected one of {MODES}.")
    if backend not in ("local", "gemini"):
        raise ValueError(f"Unsupported backend {backend!r}; choose 'local' or 'gemini'.")

    out_root = Path(out_dir).resolve()
    out_root.mkdir(parents=True, exist_ok=True)

    # 1. Decompose image study into L0 substrate + L1+ RGBA silhouettes
    layers_dir = out_root / "layers"
    decomp = dstack_darkroom.decompose_layers(src, layers_dir, prefix=src.stem, backend=backend)
    layers = decomp.get("layers") or []
    l0_path = Path(layers[0]["path"]) if layers else src
    l1_path = Path(layers[1]["path"]) if len(layers) > 1 else None

    # 2. Extract 2.5D substrate relief + tileable fiber grain PNG
    assets_dir = out_root / "assets"
    relief = dstack_darkroom.extract_relief_maps(l0_path, assets_dir, prefix="substrate", strength=1.8, max_dim=256)
    grain_path = _synthesize_grain_png(assets_dir / "substrate_grain.png", f"{src.name}:{decomp.get('backend')}")

    # 3. Extract WCAG AA (>= 4.5:1) color palette and organic silhouette polygon/SVG masks
    tokens = _sample_palette_from_layers(src, l0_path, l1_path)
    silhouette = _extract_organic_silhouette(l1_path)

    # 4. Write reusable tokens CSS + optional zero-CDN responsive semantic HTML scaffold
    css_rules, scaffold_html = _build_transmuted_assets(
        tokens=tokens,
        silhouette=silhouette,
        l0_path=l0_path,
        l1_path=l1_path,
        grain_path=grain_path,
        mode=mode,
        title=title or src.stem.replace("_", " ").title(),
        data=data,
    )
    css_path = out_root / "transmute_tokens.css"
    css_path.write_text(css_rules + "\n", encoding="utf-8")

    scaffold_path: Path | None = None
    if scaffold:
        scaffold_path = out_root / "transmuted_scaffold.html"
        scaffold_path.write_text(scaffold_html, encoding="utf-8")

    manifest = {
        "ok": True,
        "command": "transmute-web",
        "backend": backend,
        "provider": "gemini-developer-api" if backend == "gemini" else "local-deterministic",
        "mode": mode,
        "source": str(src),
        "source_sha256": _sha256_bytes(src.read_bytes()),
        "layers_manifest": decomp.get("manifest_path"),
        "l0_substrate": str(l0_path),
        "l1_foreground": str(l1_path) if l1_path else None,
        "substrate_grain": str(grain_path),
        "relief": relief,
        "tokens": {k: v for k, v in tokens.items() if k.startswith("--")},
        "contrast": tokens["contrast"],
        "silhouette": silhouette,
        "css_path": str(css_path),
        "scaffold_html": str(scaffold_path) if scaffold_path else None,
    }
    manifest_path = out_root / "transmute_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    manifest["manifest_path"] = str(manifest_path)
    return manifest
