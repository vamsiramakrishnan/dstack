"""sandwich: compose a five-plane layered HTML page from plates."""

from __future__ import annotations

import base64
import html
import io
import tempfile
from pathlib import Path
from typing import Any

import dstack_darkroom
from PIL import Image

from .common import _load_json_file, _parse_hex, _rgb_to_hex, _wcag_contrast_ratio

_SANDWICH_SUBSTRATES: dict[str, dict[str, str]] = {
    "obsidian": {
        "label": "Obsidian Matte",
        "base_hex": "#0B0B0D",
        "default_ink": "#F7F5EF",
        "accent_rule": "#E03A1E",
        "bg_css": "radial-gradient(circle at 50% 38%, #18181D 0%, #0B0B0D 66%, #050507 100%)",
        "grain_freq": "0.84",
        "grain_opacity": "0.10",
        "grain_blend": "screen",
    },
    "cotton": {
        "label": "Cotton Rag Paper",
        "base_hex": "#F3EFE6",
        "default_ink": "#161513",
        "accent_rule": "#C62B1A",
        "bg_css": "radial-gradient(circle at 50% 35%, #FAF7F0 0%, #F3EFE6 68%, #E6E0D3 100%)",
        "grain_freq": "0.68",
        "grain_opacity": "0.09",
        "grain_blend": "multiply",
    },
    "concrete": {
        "label": "Brutalist Concrete",
        "base_hex": "#232528",
        "default_ink": "#F7F5EF",
        "accent_rule": "#D4FF1A",
        "bg_css": "linear-gradient(162deg, #2D3034 0%, #232528 52%, #191B1E 100%)",
        "grain_freq": "0.55",
        "grain_opacity": "0.14",
        "grain_blend": "overlay",
    },
    "klein": {
        "label": "Klein Ultramarine",
        "base_hex": "#12347A",
        "default_ink": "#F7F5EF",
        "accent_rule": "#FF9E1B",
        "bg_css": "radial-gradient(circle at 50% 42%, #19449C 0%, #12347A 64%, #0B2252 100%)",
        "grain_freq": "0.76",
        "grain_opacity": "0.11",
        "grain_blend": "soft-light",
    },
}


_SANDWICH_GEOMETRIES: tuple[str, ...] = (
    "vermilion-disc",
    "obsidian-void",
    "suprematist-square",
    "crimson-laser",
    "acid-slice",
    "cyanotype-grid",
)


_SANDWICH_TYPE_LAYOUTS: tuple[str, ...] = (
    "didone-bleed",
    "stacked-column",
    "swiss-vertical",
    "wedge-italic",
)


_SANDWICH_BLENDS: tuple[str, ...] = ("normal", "screen", "multiply", "difference")


_SANDWICH_FRONT_RULES: tuple[str, ...] = (
    "specimen-index",
    "editorial-issue",
    "industrial-spec",
    "minimal-stamp",
)


# Maps collide_aesthetics archetype IDs to coordinated 5-plane Z-Sandwich defaults
_RECIPE_ARCHETYPE_MAP: dict[str, dict[str, str]] = {
    "z_sandwich_gel_dyad": {
        "substrate": "obsidian",
        "geometry": "vermilion-disc",
        "type_layout": "didone-bleed",
        "ink_hex": "#F7F5EF",
        "blend": "normal",
        "front_rule": "editorial-issue",
    },
    "flat_disc_macro_break": {
        "substrate": "obsidian",
        "geometry": "vermilion-disc",
        "type_layout": "stacked-column",
        "ink_hex": "#F7F806",
        "blend": "normal",
        "front_rule": "industrial-spec",
    },
    "mist_void_whisper": {
        "substrate": "cotton",
        "geometry": "obsidian-void",
        "type_layout": "swiss-vertical",
        "ink_hex": "#C62B1A",
        "blend": "normal",
        "front_rule": "minimal-stamp",
    },
    "brutalist_bw_acid_slice": {
        "substrate": "concrete",
        "geometry": "acid-slice",
        "type_layout": "stacked-column",
        "ink_hex": "#D4FF1A",
        "blend": "normal",
        "front_rule": "industrial-spec",
    },
    "cyanotype_archival_plate": {
        "substrate": "cotton",
        "geometry": "cyanotype-grid",
        "type_layout": "didone-bleed",
        "ink_hex": "#143B6B",
        "blend": "multiply",
        "front_rule": "specimen-index",
    },
    "diagonal_razor_cut": {
        "substrate": "obsidian",
        "geometry": "acid-slice",
        "type_layout": "wedge-italic",
        "ink_hex": "#F7F5EF",
        "blend": "normal",
        "front_rule": "editorial-issue",
    },
    "torn_collage_vermilion_dot": {
        "substrate": "cotton",
        "geometry": "vermilion-disc",
        "type_layout": "stacked-column",
        "ink_hex": "#161513",
        "blend": "normal",
        "front_rule": "specimen-index",
    },
    "terracotta_horizon_slot": {
        "substrate": "cotton",
        "geometry": "obsidian-void",
        "type_layout": "didone-bleed",
        "ink_hex": "#161513",
        "blend": "normal",
        "front_rule": "minimal-stamp",
    },
    "cobalt_amber_nocturne_box": {
        "substrate": "klein",
        "geometry": "obsidian-void",
        "type_layout": "didone-bleed",
        "ink_hex": "#F7F5EF",
        "blend": "screen",
        "front_rule": "specimen-index",
    },
    "swiss_black_square_object": {
        "substrate": "cotton",
        "geometry": "suprematist-square",
        "type_layout": "didone-bleed",
        "ink_hex": "#161513",
        "blend": "normal",
        "front_rule": "minimal-stamp",
    },
    "nocturnal_crimson_beam": {
        "substrate": "obsidian",
        "geometry": "crimson-laser",
        "type_layout": "swiss-vertical",
        "ink_hex": "#E2E6EA",
        "blend": "screen",
        "front_rule": "industrial-spec",
    },
    "klein_disc_acid_raptor": {
        "substrate": "klein",
        "geometry": "acid-slice",
        "type_layout": "stacked-column",
        "ink_hex": "#E6FF1A",
        "blend": "normal",
        "front_rule": "industrial-spec",
    },
}


def _encode_alpha_plate_uri(plate_path: Path, *, max_edge: int = 1600) -> tuple[str, int, int]:
    """Encode an RGBA plate as inline base64 WebP (with PNG fallback) preserving transparency."""
    with Image.open(plate_path) as im:
        orig_w, orig_h = im.size
        rgba = im.convert("RGBA")
        if max(orig_w, orig_h) > max_edge:
            scale = max_edge / float(max(orig_w, orig_h))
            rgba = rgba.resize(
                (max(1, round(orig_w * scale)), max(1, round(orig_h * scale))),
                Image.Resampling.LANCZOS,
            )
        buf = io.BytesIO()
        try:
            rgba.save(buf, format="WEBP", quality=88, method=4)
            mime = "image/webp"
        except Exception:
            buf = io.BytesIO()
            rgba.save(buf, format="PNG", optimize=True)
            mime = "image/png"
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return f"data:{mime};base64,{b64}", orig_w, orig_h


def _resolve_recipe_defaults(recipe_data: Any) -> dict[str, str]:
    """Extract default sandwich parameters from a collide --out-json payload or single recipe dict."""
    if not isinstance(recipe_data, dict):
        raise ValueError("recipe JSON must be a JSON object")

    defaults: dict[str, str] = {}
    cell: dict[str, Any] = recipe_data
    subject_str = recipe_data.get("subject")

    cells = recipe_data.get("cells")
    if isinstance(cells, list) and cells and isinstance(cells[0], dict):
        cell = cells[0]

    arch_id = cell.get("id")
    if isinstance(arch_id, str) and arch_id in _RECIPE_ARCHETYPE_MAP:
        defaults.update(_RECIPE_ARCHETYPE_MAP[arch_id])
    elif isinstance(cell.get("polarity"), str):
        defaults["substrate"] = "cotton" if cell["polarity"].lower() == "light" else "obsidian"

    if isinstance(cell.get("title"), str) and cell["title"].strip():
        defaults["title"] = cell["title"].strip()
    if isinstance(subject_str, str) and subject_str.strip() and "caption" not in cell:
        defaults["caption"] = f"FIG. 01 // {subject_str.strip().upper()[:42]}"

    key_aliases: tuple[tuple[str, tuple[str, ...]], ...] = (
        ("title", ("title",)),
        ("caption", ("caption",)),
        ("substrate", ("substrate",)),
        ("geometry", ("geometry",)),
        ("type_layout", ("type_layout", "type-layout")),
        ("ink_hex", ("ink_hex", "ink-hex")),
        ("blend", ("blend",)),
        ("front_rule", ("front_rule", "front-rule")),
    )
    for target_key, aliases in key_aliases:
        for alias in aliases:
            val = cell.get(alias)
            if isinstance(val, str) and val.strip():
                defaults[target_key] = val.strip()
                break
    return defaults


def _render_z1_geometry_svg(geometry: str, substrate: str) -> str:
    """Build crisp inline SVG graphic field for Z1 with zero external URIs."""
    is_light = substrate == "cotton"
    hairline = "rgba(22,21,19,0.22)" if is_light else "rgba(247,245,239,0.22)"
    if geometry == "vermilion-disc":
        inner = (
            '<circle cx="485" cy="615" r="295" fill="#E03A1E" />'
            f'<circle cx="485" cy="615" r="335" fill="none" stroke="{hairline}" stroke-width="1.2" stroke-dasharray="4 8" />'
            f'<line x1="60" y1="615" x2="840" y2="615" stroke="{hairline}" stroke-width="1" />'
            f'<line x1="485" y1="140" x2="485" y2="1060" stroke="{hairline}" stroke-width="1" />'
        )
    elif geometry == "obsidian-void":
        stroke = "#161513" if is_light else "rgba(247,245,239,0.38)"
        inner = (
            '<rect x="135" y="190" width="630" height="820" rx="315" fill="#050506" />'
            f'<rect x="115" y="170" width="670" height="860" rx="335" fill="none" stroke="{stroke}" stroke-width="1.4" />'
            f'<circle cx="450" cy="600" r="14" fill="none" stroke="{hairline}" stroke-width="1.2" />'
        )
    elif geometry == "suprematist-square":
        rim = "rgba(22,21,19,0.25)" if is_light else "rgba(247,245,239,0.45)"
        inner = (
            '<rect x="155" y="295" width="540" height="540" fill="#101012" stroke="' + rim + '" stroke-width="1.5" />'
            '<rect x="612" y="210" width="128" height="22" fill="#E03A1E" />'
            f'<line x1="155" y1="882" x2="695" y2="882" stroke="{hairline}" stroke-width="1.4" />'
        )
    elif geometry == "crimson-laser":
        inner = (
            "<defs>"
            '<linearGradient id="z1-laser-glow" x1="0" y1="0" x2="0" y2="1">'
            '<stop offset="0%" stop-color="#E51A2E" stop-opacity="0" />'
            '<stop offset="46%" stop-color="#E51A2E" stop-opacity="0.48" />'
            '<stop offset="50%" stop-color="#FF5A68" stop-opacity="0.95" />'
            '<stop offset="54%" stop-color="#E51A2E" stop-opacity="0.48" />'
            '<stop offset="100%" stop-color="#E51A2E" stop-opacity="0" />'
            "</linearGradient>"
            "</defs>"
            '<rect x="0" y="510" width="900" height="190" fill="url(#z1-laser-glow)" />'
            '<line x1="0" y1="605" x2="900" y2="605" stroke="#FFEDF0" stroke-width="2.4" />'
            f'<line x1="60" y1="572" x2="840" y2="572" stroke="{hairline}" stroke-width="1" />'
            f'<line x1="60" y1="638" x2="840" y2="638" stroke="{hairline}" stroke-width="1" />'
        )
    elif geometry == "acid-slice":
        inner = (
            '<polygon points="0,785 900,315 900,535 0,1005" fill="#D4FF1A" />'
            f'<line x1="0" y1="755" x2="900" y2="285" stroke="{hairline}" stroke-width="1.4" />'
            f'<line x1="0" y1="1035" x2="900" y2="565" stroke="{hairline}" stroke-width="1.4" />'
        )
    else:  # cyanotype-grid
        grid_stroke = "rgba(20,59,107,0.34)" if is_light else "rgba(130,185,255,0.32)"
        grid_bold = "rgba(20,59,107,0.68)" if is_light else "rgba(166,208,255,0.62)"
        v_lines = "".join(
            f'<line x1="{x}" y1="72" x2="{x}" y2="1128" stroke="{grid_stroke}" stroke-width="1" />'
            for x in range(90, 811, 90)
        )
        h_lines = "".join(
            f'<line x1="72" y1="{y}" x2="828" y2="{y}" stroke="{grid_stroke}" stroke-width="1" />'
            for y in range(120, 1081, 120)
        )
        inner = (
            v_lines
            + h_lines
            + f'<rect x="72" y="72" width="756" height="1056" fill="none" stroke="{grid_bold}" stroke-width="1.8" />'
            + f'<circle cx="450" cy="600" r="245" fill="none" stroke="{grid_bold}" stroke-width="1.4" stroke-dasharray="6 6" />'
            + f'<line x1="450" y1="72" x2="450" y2="1128" stroke="{grid_bold}" stroke-width="1.2" />'
            + f'<line x1="72" y1="600" x2="828" y2="600" stroke="{grid_bold}" stroke-width="1.2" />'
        )

    return (
        '<svg class="z1-svg" viewBox="0 0 900 1200" preserveAspectRatio="xMidYMid slice" '
        f'aria-hidden="true">{inner}</svg>'
    )


def _render_z4_front_rule_html(front_rule: str, caption_escaped: str, ink_hex: str, accent_hex: str) -> str:
    """Build Z4 front-interleave vector rule + razor-sharp micro-colophon crossing over Z3."""
    if front_rule == "editorial-issue":
        return (
            '<div class="z4-layer z4-editorial">'
            f'  <div class="z4-top-bar" style="border-color:{ink_hex};color:{ink_hex};">'
            "    <span>ISSUE 04 &middot; VOL. IV</span>"
            "    <span>ARCHIVAL EDITION</span>"
            "  </div>"
            f'  <div class="z4-cross-rule" style="background:{accent_hex};"></div>'
            f'  <div class="z4-foot" style="border-color:{ink_hex};color:{ink_hex};">'
            '    <span class="z4-tag">DSTACK // Z-SANDWICH</span>'
            f'    <span id="z4-caption-text" class="z4-caption">{caption_escaped}</span>'
            "  </div>"
            "</div>"
        )
    if front_rule == "industrial-spec":
        return (
            '<div class="z4-layer z4-industrial">'
            '  <svg class="z4-svg" viewBox="0 0 900 1200" preserveAspectRatio="none" aria-hidden="true">'
            f'    <path d="M48 84 V48 H84 M816 48 H852 V84 M48 1116 V1152 H84 M816 1152 H852 V1116" fill="none" stroke="{ink_hex}" stroke-width="2" />'
            f'    <line x1="48" y1="864" x2="852" y2="864" stroke="{accent_hex}" stroke-width="2" />'
            f'    <line x1="450" y1="846" x2="450" y2="882" stroke="{accent_hex}" stroke-width="2" />'
            "  </svg>"
            f'  <div class="z4-spec-bar" style="color:{ink_hex};">'
            "    <span>SPEC // 05-PLANE HYBRID</span>"
            f'    <span id="z4-caption-text" class="z4-caption">{caption_escaped}</span>'
            "  </div>"
            "</div>"
        )
    if front_rule == "minimal-stamp":
        return (
            '<div class="z4-layer z4-minimal">'
            f'  <div class="z4-min-rule" style="background:{accent_hex};"></div>'
            f'  <div class="z4-min-colophon" style="color:{ink_hex};">'
            f'    <span id="z4-caption-text" class="z4-caption">{caption_escaped}</span>'
            "  </div>"
            "</div>"
        )
    # specimen-index (default)
    return (
        '<div class="z4-layer z4-specimen">'
        '  <svg class="z4-svg" viewBox="0 0 900 1200" preserveAspectRatio="none" aria-hidden="true">'
        f'    <line x1="56" y1="834" x2="844" y2="834" stroke="{ink_hex}" stroke-width="1.5" stroke-opacity="0.88" />'
        f'    <circle cx="56" cy="834" r="5" fill="{accent_hex}" />'
        f'    <circle cx="844" cy="834" r="5" fill="none" stroke="{ink_hex}" stroke-width="1.5" />'
        f'    <line x1="56" y1="1126" x2="844" y2="1126" stroke="{ink_hex}" stroke-width="1" stroke-opacity="0.45" />'
        "  </svg>"
        f'  <div class="z4-specimen-meta" style="color:{ink_hex};">'
        f'    <span id="z4-caption-text" class="z4-caption">{caption_escaped}</span>'
        '    <span class="z4-serial">Z0&ndash;Z4 // COMPOSITE</span>'
        "  </div>"
        "</div>"
    )


def build_hybrid_sandwich(
    plate_path: str | Path,
    out_html: str | Path,
    *,
    title: str | None = None,
    caption: str | None = None,
    substrate: str | None = None,
    geometry: str | None = None,
    type_layout: str | None = None,
    ink_hex: str | None = None,
    blend: str | None = None,
    front_rule: str | None = None,
    recipe_json: str | Path | None = None,
    bg_plate: str | Path | None = None,
    optical_pass: bool = False,
    normal_map: str | Path | None = None,
) -> dict[str, Any]:
    """Build a self-contained, zero-CDN 5-Plane Hybrid Z-Sandwich interactive HTML artifact.

    Optional Living Darkroom / Obsessive Artist upgrades:
      - bg_plate: Full-bleed de-occluded Z0 photographic substrate (e.g. L0 from `dstack decompose`).
      - optical_pass: Enables substrate ink absorption (mix-blend-mode: multiply + 0.45px press bleed),
        SVG <feDisplacementMap> + scatter blur refraction behind Z3's alpha mask driven by a Sobel
        normal map, and a unifying top-level Z5 analog film grain overlay (soft-light).
      - normal_map: Optional explicit tangent-space normal map PNG (auto-extracted from plate_path
        via dstack_darkroom.extract_relief_maps when optical_pass=True and normal_map is None).
    """
    plate = Path(plate_path)
    if not plate.is_file():
        raise FileNotFoundError(f"Plate image not found: {plate}")

    recipe_defaults: dict[str, str] = {}
    if recipe_json is not None:
        recipe_defaults = _resolve_recipe_defaults(_load_json_file(recipe_json))

    final_substrate = substrate or recipe_defaults.get("substrate") or "obsidian"
    if final_substrate not in _SANDWICH_SUBSTRATES:
        raise ValueError(f"Unsupported substrate '{final_substrate}'; choose from {', '.join(_SANDWICH_SUBSTRATES)}.")
    sub_cfg = _SANDWICH_SUBSTRATES[final_substrate]

    final_geometry = geometry or recipe_defaults.get("geometry") or "vermilion-disc"
    if final_geometry not in _SANDWICH_GEOMETRIES:
        raise ValueError(f"Unsupported geometry '{final_geometry}'; choose from {', '.join(_SANDWICH_GEOMETRIES)}.")

    final_type_layout = type_layout or recipe_defaults.get("type_layout") or "didone-bleed"
    if final_type_layout not in _SANDWICH_TYPE_LAYOUTS:
        raise ValueError(
            f"Unsupported type_layout '{final_type_layout}'; choose from {', '.join(_SANDWICH_TYPE_LAYOUTS)}."
        )

    final_blend = blend or recipe_defaults.get("blend") or "normal"
    if final_blend not in _SANDWICH_BLENDS:
        raise ValueError(f"Unsupported blend '{final_blend}'; choose from {', '.join(_SANDWICH_BLENDS)}.")

    final_front_rule = front_rule or recipe_defaults.get("front_rule") or "specimen-index"
    if final_front_rule not in _SANDWICH_FRONT_RULES:
        raise ValueError(
            f"Unsupported front_rule '{final_front_rule}'; choose from {', '.join(_SANDWICH_FRONT_RULES)}."
        )

    final_title = title if title is not None else (recipe_defaults.get("title") or "DRIFT")
    final_caption = caption if caption is not None else (recipe_defaults.get("caption") or "FIG. 01 // Z-SANDWICH")

    raw_ink = ink_hex if ink_hex is not None else (recipe_defaults.get("ink_hex") or sub_cfg["default_ink"])
    ink_rgb = _parse_hex(raw_ink)
    final_ink_hex = _rgb_to_hex(ink_rgb)

    base_hex = sub_cfg["base_hex"]
    base_rgb = _parse_hex(base_hex)
    wcag_ratio = round(_wcag_contrast_ratio(ink_rgb, base_rgb), 2)
    if wcag_ratio >= 7.0:
        wcag_tier, wcag_cls = "AAA", "wcag-aaa"
    elif wcag_ratio >= 4.5:
        wcag_tier, wcag_cls = "AA", "wcag-aa"
    elif wcag_ratio >= 3.0:
        wcag_tier, wcag_cls = "AA-LG", "wcag-lg"
    else:
        wcag_tier, wcag_cls = "FAIL", "wcag-fail"

    plate_uri, orig_w, orig_h = _encode_alpha_plate_uri(plate)

    bg_plate_uri: str | None = None
    if bg_plate is not None:
        bg_p = Path(bg_plate)
        if not bg_p.is_file():
            raise FileNotFoundError(f"Background plate not found: {bg_p}")
        bg_plate_uri, _bw, _bh = _encode_alpha_plate_uri(bg_p)

    normal_map_uri: str | None = None
    normal_source = "none"
    if normal_map is not None:
        nm_p = Path(normal_map)
        if not nm_p.is_file():
            raise FileNotFoundError(f"Normal map not found: {nm_p}")
        normal_map_uri, _nw, _nh = _encode_alpha_plate_uri(nm_p)
        normal_source = str(nm_p)
    elif optical_pass:
        with tempfile.TemporaryDirectory() as tmp_rel:
            rel_res = dstack_darkroom.extract_relief_maps(
                plate,
                tmp_rel,
                prefix="auto_relief",
                strength=2.8,
                max_dim=320,
            )
            normal_map_uri, _nw, _nh = _encode_alpha_plate_uri(Path(rel_res["normal_path"]))
            normal_source = "auto_extracted_sobel_normal"

    is_light_ground = (final_substrate == "cotton") or (bg_plate_uri is not None)
    z2_optical_blend = "multiply" if is_light_ground else "screen"

    title_esc = html.escape(final_title, quote=True)
    caption_esc = html.escape(final_caption, quote=True)
    z1_svg = _render_z1_geometry_svg(final_geometry, final_substrate)
    z4_html = _render_z4_front_rule_html(final_front_rule, caption_esc, final_ink_hex, sub_cfg["accent_rule"])
    blend_opts = "".join(
        f'<option value="{b}"{" selected" if b == final_blend else ""}>{b.upper()}</option>' for b in _SANDWICH_BLENDS
    )

    bg_plate_html = (
        f'<img id="z0-bg-plate" class="z0-bg-plate" src="{bg_plate_uri}" alt="De-occluded Z0 background plate" draggable="false" />'
        if bg_plate_uri
        else ""
    )
    z3_mode_cls = " full-bleed-plate" if bg_plate_uri else ""
    stage_optical_cls = " optical-pass" if optical_pass else ""
    opt_btn_cls = " active" if optical_pass else ""
    opt_aria = "true" if optical_pass else "false"

    if normal_map_uri:
        refract_filter_body = (
            f'<feImage href="{normal_map_uri}" result="nmap" preserveAspectRatio="none" />'
            '<feDisplacementMap in="SourceGraphic" in2="nmap" scale="16" xChannelSelector="R" yChannelSelector="G" result="disp" />'
            '<feGaussianBlur in="disp" stdDeviation="2.0" />'
        )
    else:
        refract_filter_body = (
            '<feTurbulence type="fractalNoise" baseFrequency="0.014 0.028" numOctaves="2" seed="7" result="nmap" />'
            '<feDisplacementMap in="SourceGraphic" in2="nmap" scale="14" xChannelSelector="R" yChannelSelector="G" result="disp" />'
            '<feGaussianBlur in="disp" stdDeviation="1.8" />'
        )

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{title_esc} — 5-Plane Hybrid Z-Sandwich</title>
  <style>
    :root {{
      --shell-bg: #111214;
      --panel-bg: #181A1E;
      --panel-border: #2B2E35;
      --panel-ink: #F2F0EA;
      --panel-muted: #989BA4;
      --accent: {sub_cfg["accent_rule"]};
      --ink: {final_ink_hex};
      --sub-base: {base_hex};
      --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      --sans: "Helvetica Neue", -apple-system, BlinkMacSystemFont, "Segoe UI", Arial, sans-serif;
      --didone: "Didot", "Bodoni 72", "Bodoni MT", "Playfair Display", Georgia, "Times New Roman", serif;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      min-height: 100vh;
      background: var(--shell-bg);
      color: var(--panel-ink);
      font-family: var(--sans);
      display: flex;
      flex-direction: column;
      -webkit-font-smoothing: antialiased;
    }}
    .toolbar {{
      position: sticky;
      top: 0;
      z-index: 40;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 10px 14px;
      padding: 10px 16px;
      background: rgba(24, 26, 30, 0.94);
      border-bottom: 1px solid var(--panel-border);
      backdrop-filter: blur(8px);
    }}
    .tb-group {{
      display: flex;
      align-items: center;
      gap: 6px;
    }}
    .tb-label {{
      font-family: var(--mono);
      font-size: 12px;
      font-weight: 700;
      letter-spacing: 0.08em;
      color: var(--panel-muted);
      text-transform: uppercase;
    }}
    .tb-input, .tb-select {{
      background: #0F1013;
      color: var(--panel-ink);
      border: 1px solid var(--panel-border);
      border-radius: 5px;
      padding: 5px 8px;
      font-family: var(--mono);
      font-size: 12px;
      outline: none;
    }}
    .tb-input:focus, .tb-select:focus {{ border-color: #7D8496; }}
    .tb-input-title {{ width: 112px; font-weight: 700; }}
    .tb-input-cap {{ width: 176px; }}
    .tb-range {{
      width: 118px;
      accent-color: var(--accent);
      cursor: pointer;
    }}
    .tb-val {{
      font-family: var(--mono);
      font-size: 12px;
      font-weight: 700;
      min-width: 36px;
      text-align: right;
      color: var(--panel-ink);
    }}
    .tb-btn {{
      appearance: none;
      border: 1px solid var(--panel-border);
      background: #0F1013;
      color: var(--panel-ink);
      font-family: var(--mono);
      font-size: 12px;
      font-weight: 700;
      padding: 5px 9px;
      border-radius: 5px;
      cursor: pointer;
    }}
    .tb-btn:hover {{ border-color: #6B7280; }}
    .tb-btn.active {{
      background: #F2F0EA;
      color: #111214;
      border-color: #F2F0EA;
    }}
    .plane-btn {{
      padding: 4px 7px;
      font-size: 12px;
      letter-spacing: 0.04em;
    }}
    .plane-btn.off {{
      opacity: 0.38;
      text-decoration: line-through;
    }}
    .tb-btn, .tb-input, .tb-select, .tb-range {{ min-block-size: 28px; }}
    .tb-btn {{ min-inline-size: 28px; }}
    /* On a touch screen the controls grow and stay in one row that scrolls sideways. */
    @media (pointer: coarse), (max-width: 1023px) {{
      .toolbar {{ flex-wrap: nowrap; overflow-x: auto; }}
      .toolbar > * {{ flex: none; }}
      .tb-btn, .tb-input, .tb-select, .tb-range {{ min-block-size: 44px; }}
      .tb-btn {{ min-inline-size: 44px; }}
    }}
    .wcag-badge {{
      margin-left: auto;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 4px 9px;
      border-radius: 999px;
      font-family: var(--mono);
      font-size: 12px;
      font-weight: 700;
      letter-spacing: 0.05em;
      border: 1px solid var(--panel-border);
      background: #0F1013;
    }}
    .wcag-swatch {{
      width: 11px;
      height: 11px;
      border-radius: 50%;
      border: 1px solid rgba(255, 255, 255, 0.35);
      display: inline-block;
    }}
    .wcag-aaa {{ color: #7EE787; border-color: rgba(126, 231, 135, 0.38); }}
    .wcag-aa {{ color: #A5D6FF; border-color: rgba(165, 214, 255, 0.38); }}
    .wcag-lg {{ color: #F2CC60; border-color: rgba(242, 204, 96, 0.38); }}
    .wcag-fail {{ color: #FF7B72; border-color: rgba(255, 123, 114, 0.45); }}

    .workbench {{
      flex: 1;
      display: grid;
      place-items: center;
      padding: 28px 24px 36px;
      perspective: 1450px;
      overflow: hidden;
    }}
    .poster-stage {{
      position: relative;
      width: min(540px, 88vw);
      aspect-ratio: 3 / 4;
      container-type: inline-size;
      transform-style: preserve-3d;
    }}
    .poster-stage.notan-mode {{
      filter: grayscale(100%) contrast(1.24);
    }}
    .poster-3d {{
      position: relative;
      width: 100%;
      height: 100%;
      transform-style: preserve-3d;
      will-change: transform;
      transform: rotateX(0deg) rotateY(0deg) scale(1);
    }}
    .z-plane {{
      position: absolute;
      inset: 0;
      transform-style: preserve-3d;
      will-change: transform, opacity;
      transform: translateZ(0px);
    }}
    .z-plane.plane-hidden {{
      opacity: 0 !important;
      pointer-events: none;
    }}
    @media (prefers-reduced-motion: no-preference) {{
      .poster-3d,
      .z-plane,
      .plane-callout {{
        transition: transform 180ms cubic-bezier(0.22, 1, 0.36, 1), opacity 180ms ease;
      }}
    }}

    /* Side plane callout labels revealed during 3D Explode */
    .plane-callout {{
      position: absolute;
      right: -136px;
      width: 124px;
      padding: 3px 7px;
      border-left: 2px solid var(--accent);
      background: rgba(17, 18, 20, 0.88);
      color: #F2F0EA;
      font-family: var(--mono);
      font-size: 12px;
      font-weight: 700;
      letter-spacing: 0.06em;
      pointer-events: none;
      opacity: 0;
      transform: translateX(-10px);
    }}
    .callout-z0 {{ top: 12%; }}
    .callout-z1 {{ top: 27%; }}
    .callout-z2 {{ top: 42%; }}
    .callout-z3 {{ top: 57%; }}
    .callout-z4 {{ top: 72%; }}
    .callout-z5 {{ top: 86%; }}

    /* Z0: Procedural CSS + SVG feTurbulence Substrate (or De-Occluded Photo Plate) */
    .plane-z0 {{
      background: {sub_cfg["bg_css"]};
      box-shadow: 0 24px 68px rgba(0, 0, 0, 0.56);
      overflow: hidden;
    }}
    .z0-bg-plate {{
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
      object-fit: cover;
      display: block;
      pointer-events: none;
    }}
    .z0-grain {{
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
      opacity: {sub_cfg["grain_opacity"]};
      mix-blend-mode: {sub_cfg["grain_blend"]};
      pointer-events: none;
    }}

    /* Z1: Crisp Inline SVG Graphic Field */
    .plane-z1 {{ overflow: hidden; pointer-events: none; }}
    .z1-svg {{ width: 100%; height: 100%; display: block; }}

    /* Z2: Live Editable Monumental HTML Display Typography (behind Z3) */
    .plane-z2 {{
      overflow: hidden;
      display: flex;
      padding: 5%;
      color: var(--ink);
    }}
    .z2-title {{
      margin: 0;
      color: var(--ink);
      user-select: text;
      outline: none;
    }}
    /* Obsessive Artist Optical-Pass: Substrate ink absorption + masked normal-map refraction */
    .poster-stage.optical-pass .plane-z2 {{
      mix-blend-mode: {z2_optical_blend};
    }}
    .poster-stage.optical-pass .z2-title {{
      text-shadow: 0 0 0.45px rgba(22, 21, 19, 0.34);
      opacity: 0.94;
    }}
    .z2-refract-layer {{
      position: absolute;
      inset: 0;
      display: flex;
      padding: 5%;
      color: var(--ink);
      pointer-events: none;
      opacity: 0;
      filter: url(#dstack-optical-refract);
      mask-image: url("{plate_uri}");
      -webkit-mask-image: url("{plate_uri}");
      mask-repeat: no-repeat;
      -webkit-mask-repeat: no-repeat;
      mask-position: center;
      -webkit-mask-position: center;
      mask-size: {"cover" if bg_plate_uri else "contain"};
      -webkit-mask-size: {"cover" if bg_plate_uri else "contain"};
      mix-blend-mode: {z2_optical_blend};
    }}
    .poster-stage.optical-pass .z2-refract-layer {{
      opacity: 0.72;
    }}
    .layout-didone-bleed {{
      align-items: flex-start;
      justify-content: center;
      padding: 0;
    }}
    .layout-didone-bleed .z2-title {{
      font-family: var(--didone);
      font-size: clamp(68px, 24cqw, 168px);
      font-weight: 400;
      line-height: 0.78;
      letter-spacing: -0.04em;
      text-transform: uppercase;
      margin-top: -0.06em;
      white-space: nowrap;
      text-align: center;
    }}
    /* The capitals touch the top edge in every font. The line height above gets that right only for Didot's. */
    @supports (text-box: trim-start cap alphabetic) {{
      .layout-didone-bleed .z2-title {{ text-box: trim-start cap alphabetic; margin-top: 0; }}
    }}
    .layout-stacked-column {{
      align-items: stretch;
      justify-content: flex-start;
      padding: 4% 4% 4% 3.5%;
    }}
    .layout-stacked-column .z2-title {{
      font-family: var(--sans);
      font-size: clamp(56px, 19cqw, 134px);
      font-weight: 900;
      line-height: 0.84;
      letter-spacing: -0.05em;
      text-transform: uppercase;
      max-width: 68%;
      word-break: break-word;
    }}
    .layout-swiss-vertical {{
      align-items: flex-start;
      justify-content: flex-start;
      padding: 6% 5%;
    }}
    .layout-swiss-vertical .z2-title {{
      font-family: var(--didone);
      font-size: clamp(48px, 15cqw, 108px);
      font-weight: 400;
      line-height: 0.9;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      writing-mode: vertical-rl;
      padding-left: 10px;
      border-left: 2px solid var(--accent);
    }}
    .layout-wedge-italic {{
      align-items: center;
      justify-content: center;
      padding: 0 4%;
    }}
    .layout-wedge-italic .z2-title {{
      font-family: var(--didone);
      font-style: italic;
      font-size: clamp(58px, 20cqw, 140px);
      font-weight: 400;
      line-height: 0.88;
      letter-spacing: -0.02em;
      transform: rotate(-11deg) translateY(-10%);
      text-align: center;
    }}

    /* Z3: Embedded Alpha-Cutout Plate physically breaking Z2 */
    .plane-z3 {{
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 7% 6% 8%;
      pointer-events: none;
    }}
    .plane-z3.full-bleed-plate {{
      padding: 0;
    }}
    .z3-plate {{
      max-width: 92%;
      max-height: 86%;
      width: auto;
      height: auto;
      object-fit: contain;
      display: block;
      mix-blend-mode: {final_blend};
      filter: drop-shadow(0 20px 36px rgba(0, 0, 0, 0.34));
    }}
    .plane-z3.full-bleed-plate .z3-plate {{
      max-width: 100%;
      max-height: 100%;
      width: 100%;
      height: 100%;
      object-fit: cover;
      filter: none;
    }}

    /* Z4: Front-Interleave Vector Rule + Razor-Sharp Micro-Colophon */
    /* On a small poster the captions give up their letter spacing before they wrap. */
    .plane-z4 {{ pointer-events: none; overflow: hidden; --track: clamp(0px, 1cqw - 3.5px, 0.13em); }}
    .z4-layer {{ position: relative; width: 100%; height: 100%; }}
    .z4-svg {{ position: absolute; inset: 0; width: 100%; height: 100%; display: block; }}
    .z4-caption {{
      font-family: var(--mono);
      font-size: 12px;
      font-weight: 700;
      letter-spacing: var(--track);
      text-transform: uppercase;
    }}
    .z4-specimen-meta {{
      position: absolute;
      left: 6.2%;
      right: 6.2%;
      bottom: 7.4%;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      font-family: var(--mono);
      font-size: 12px;
      letter-spacing: var(--track);
    }}
    .z4-serial {{ opacity: 0.72; }}
    .z4-top-bar {{
      position: absolute;
      top: 4.2%;
      left: 5.5%;
      right: 5.5%;
      padding-bottom: 6px;
      border-bottom: 1px solid;
      display: flex;
      justify-content: space-between;
      font-family: var(--mono);
      font-size: 12px;
      letter-spacing: var(--track);
    }}
    .z4-cross-rule {{
      position: absolute;
      left: 5.5%;
      right: 5.5%;
      top: 72%;
      height: 2px;
      opacity: 0.9;
    }}
    .z4-foot {{
      position: absolute;
      left: 5.5%;
      right: 5.5%;
      bottom: 4.5%;
      padding-top: 7px;
      border-top: 1px solid;
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      gap: 10px;
      font-family: var(--mono);
      font-size: 12px;
      letter-spacing: var(--track);
    }}
    .z4-tag {{ opacity: 0.72; }}
    .z4-spec-bar {{
      position: absolute;
      left: 5.5%;
      right: 5.5%;
      bottom: 5.6%;
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-family: var(--mono);
      font-size: 12px;
      letter-spacing: var(--track);
    }}
    .z4-min-rule {{
      position: absolute;
      left: 6%;
      bottom: 10.5%;
      width: 24%;
      height: 2px;
    }}
    .z4-min-colophon {{
      position: absolute;
      left: 6%;
      bottom: 6%;
    }}

    /* Z5: Unifying Analog Film Grain (active in Optical Pass) */
    .plane-z5 {{
      pointer-events: none;
      overflow: hidden;
      opacity: 0;
      mix-blend-mode: soft-light;
    }}
    .poster-stage.optical-pass .plane-z5 {{
      opacity: 0.24;
    }}
    .z5-film-grain {{
      width: 100%;
      height: 100%;
      display: block;
    }}

    @media (max-width: 780px) {{
      .plane-callout {{ display: none; }}
      .wcag-badge {{ margin-left: 0; }}
    }}
  </style>
</head>
<body>
  <svg width="0" height="0" style="position:absolute;width:0;height:0;overflow:hidden;" aria-hidden="true">
    <defs>
      <filter id="dstack-optical-refract" x="-10%" y="-10%" width="120%" height="120%" color-interpolation-filters="sRGB">
        {refract_filter_body}
      </filter>
    </defs>
  </svg>

  <header class="toolbar" role="toolbar" aria-label="Z-Sandwich Controls">
    <div class="tb-group">
      <label class="tb-label" for="ctrl-explode">3D Explode</label>
      <input id="ctrl-explode" class="tb-range" type="range" min="0" max="100" value="0" />
      <span id="ctrl-explode-val" class="tb-val">0%</span>
    </div>
    <div class="tb-group">
      <button id="btn-notan" class="tb-btn" type="button" aria-pressed="false" title="Toggle Grayscale Two-Value Notan [G]">[G] Notan</button>
      <button id="btn-optical" class="tb-btn{opt_btn_cls}" type="button" aria-pressed="{opt_aria}" title="Toggle Obsessive Optical-Pass (multiply ink + feDisplacementMap refraction + Z5 grain) [O]">[O] Optical Pass</button>
    </div>
    <div class="tb-group" role="group" aria-label="Plane Visibility">
      <span class="tb-label">Planes</span>
      <button class="tb-btn plane-btn active" type="button" data-plane="z0" aria-pressed="true">Z0</button>
      <button class="tb-btn plane-btn active" type="button" data-plane="z1" aria-pressed="true">Z1</button>
      <button class="tb-btn plane-btn active" type="button" data-plane="z2" aria-pressed="true">Z2</button>
      <button class="tb-btn plane-btn active" type="button" data-plane="z3" aria-pressed="true">Z3</button>
      <button class="tb-btn plane-btn active" type="button" data-plane="z4" aria-pressed="true">Z4</button>
      <button class="tb-btn plane-btn active" type="button" data-plane="z5" aria-pressed="true">Z5</button>
    </div>
    <div class="tb-group">
      <label class="tb-label" for="ctrl-title">Title</label>
      <input id="ctrl-title" class="tb-input tb-input-title" type="text" value="{title_esc}" />
    </div>
    <div class="tb-group">
      <label class="tb-label" for="ctrl-caption">Caption</label>
      <input id="ctrl-caption" class="tb-input tb-input-cap" type="text" value="{caption_esc}" />
    </div>
    <div class="tb-group">
      <label class="tb-label" for="ctrl-blend">Blend</label>
      <select id="ctrl-blend" class="tb-select">{blend_opts}</select>
    </div>
    <div class="wcag-badge {wcag_cls}" title="WCAG 2.1 contrast between ink {final_ink_hex} and substrate {base_hex}">
      <span class="wcag-swatch" style="background:{final_ink_hex};"></span>
      <span class="wcag-swatch" style="background:{base_hex};"></span>
      <span>WCAG {wcag_ratio:.2f}:1 &middot; {wcag_tier}</span>
    </div>
  </header>

  <main class="workbench">
    <section id="poster-stage" class="poster-stage{stage_optical_cls}" aria-label="5-Plane Hybrid Z-Sandwich Composition">
      <div id="poster-3d" class="poster-3d">
        <div class="z-plane plane-z0" data-plane-idx="0">
          {bg_plate_html}
          <svg class="z0-grain" viewBox="0 0 300 400" preserveAspectRatio="none" aria-hidden="true">
            <filter id="dstack-grain">
              <feTurbulence type="fractalNoise" baseFrequency="{sub_cfg["grain_freq"]}" numOctaves="3" stitchTiles="stitch" />
              <feColorMatrix type="saturate" values="0" />
            </filter>
            <rect width="100%" height="100%" filter="url(#dstack-grain)" />
          </svg>
          <span class="plane-callout callout-z0">Z0 SUBSTRATE</span>
        </div>

        <div class="z-plane plane-z1" data-plane-idx="1">
          {z1_svg}
          <span class="plane-callout callout-z1">Z1 GRAPHIC</span>
        </div>

        <div class="z-plane plane-z2 layout-{final_type_layout}" data-plane-idx="2">
          <h1 id="z2-title-text" class="z2-title" contenteditable="true" spellcheck="false">{title_esc}</h1>
          <div class="z2-refract-layer layout-{final_type_layout}" aria-hidden="true">
            <span id="z2-title-refract" class="z2-title">{title_esc}</span>
          </div>
          <span class="plane-callout callout-z2">Z2 DISPLAY TYPE</span>
        </div>

        <div class="z-plane plane-z3{z3_mode_cls}" data-plane-idx="3">
          <img id="z3-plate-img" class="z3-plate" src="{plate_uri}" alt="{title_esc} alpha plate" draggable="false" />
          <span class="plane-callout callout-z3">Z3 ALPHA PLATE</span>
        </div>

        <div class="z-plane plane-z4" data-plane-idx="4">
          {z4_html}
          <span class="plane-callout callout-z4">Z4 FRONT RULE</span>
        </div>

        <div class="z-plane plane-z5" data-plane-idx="5">
          <svg class="z5-film-grain" viewBox="0 0 300 400" preserveAspectRatio="none" aria-hidden="true">
            <filter id="dstack-z5-film">
              <feTurbulence type="fractalNoise" baseFrequency="0.82" numOctaves="2" stitchTiles="stitch" />
              <feColorMatrix type="saturate" values="0" />
            </filter>
            <rect width="100%" height="100%" filter="url(#dstack-z5-film)" />
          </svg>
          <span class="plane-callout callout-z5">Z5 FILM UNIFIER</span>
        </div>
      </div>
    </section>
  </main>

  <script>
    (function () {{
      const stage = document.getElementById("poster-stage");
      const poster3d = document.getElementById("poster-3d");
      const planes = Array.from(document.querySelectorAll(".z-plane"));
      const callouts = Array.from(document.querySelectorAll(".plane-callout"));
      const explodeRange = document.getElementById("ctrl-explode");
      const explodeVal = document.getElementById("ctrl-explode-val");
      const btnNotan = document.getElementById("btn-notan");
      const btnOptical = document.getElementById("btn-optical");
      const titleInput = document.getElementById("ctrl-title");
      const titleNode = document.getElementById("z2-title-text");
      const titleRefract = document.getElementById("z2-title-refract");
      const captionInput = document.getElementById("ctrl-caption");
      const captionNode = document.getElementById("z4-caption-text");
      const blendSelect = document.getElementById("ctrl-blend");
      const plateImg = document.getElementById("z3-plate-img");
      const planeButtons = Array.from(document.querySelectorAll(".plane-btn"));

      function updateExplode(pct) {{
        const t = Math.max(0, Math.min(100, Number(pct) || 0)) / 100;
        explodeVal.textContent = Math.round(t * 100) + "%";
        const rx = (t * 14).toFixed(2);
        const ry = (-t * 36).toFixed(2);
        const sc = (1 - t * 0.14).toFixed(3);
        poster3d.style.transform = `rotateX(${{rx}}deg) rotateY(${{ry}}deg) scale(${{sc}})`;
        planes.forEach((el) => {{
          const idx = Number(el.dataset.planeIdx || 0);
          const tz = ((idx - 2) * t * 56).toFixed(1);
          el.style.transform = `translateZ(${{tz}}px)`;
        }});
        const labelOpacity = Math.min(1, t * 2.4).toFixed(2);
        const labelShift = ((1 - Math.min(1, t * 2.0)) * -10).toFixed(1);
        callouts.forEach((el) => {{
          el.style.opacity = labelOpacity;
          el.style.transform = `translateX(${{labelShift}}px)`;
        }});
      }}

      explodeRange.addEventListener("input", (e) => updateExplode(e.target.value));

      function toggleNotan() {{
        const on = stage.classList.toggle("notan-mode");
        btnNotan.classList.toggle("active", on);
        btnNotan.setAttribute("aria-pressed", String(on));
      }}
      btnNotan.addEventListener("click", toggleNotan);

      function toggleOptical() {{
        const on = stage.classList.toggle("optical-pass");
        btnOptical.classList.toggle("active", on);
        btnOptical.setAttribute("aria-pressed", String(on));
      }}
      btnOptical.addEventListener("click", toggleOptical);

      document.addEventListener("keydown", (e) => {{
        const tag = (e.target && e.target.tagName) ? e.target.tagName.toLowerCase() : "";
        if (tag === "input" || tag === "textarea" || tag === "select" || (e.target && e.target.isContentEditable)) {{
          return;
        }}
        if (!e.metaKey && !e.ctrlKey && !e.altKey && e.key.toLowerCase() === "g") {{
          e.preventDefault();
          toggleNotan();
        }} else if (!e.metaKey && !e.ctrlKey && !e.altKey && e.key.toLowerCase() === "o") {{
          e.preventDefault();
          toggleOptical();
        }}
      }});

      planeButtons.forEach((btn) => {{
        btn.addEventListener("click", () => {{
          const key = btn.dataset.plane;
          const target = document.querySelector(".plane-" + key);
          if (!target) return;
          const hidden = target.classList.toggle("plane-hidden");
          btn.classList.toggle("active", !hidden);
          btn.classList.toggle("off", hidden);
          btn.setAttribute("aria-pressed", String(!hidden));
        }});
      }});

      titleInput.addEventListener("input", (e) => {{
        titleNode.textContent = e.target.value;
        if (titleRefract) titleRefract.textContent = e.target.value;
      }});
      titleNode.addEventListener("input", () => {{
        const txt = titleNode.textContent || "";
        titleInput.value = txt;
        if (titleRefract) titleRefract.textContent = txt;
      }});
      captionInput.addEventListener("input", (e) => {{
        if (captionNode) captionNode.textContent = e.target.value;
      }});
      blendSelect.addEventListener("change", (e) => {{
        plateImg.style.mixBlendMode = e.target.value;
      }});
    }})();
  </script>
</body>
</html>
"""

    out_path = Path(out_html)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    html_bytes = html_doc.encode("utf-8")
    out_path.write_bytes(html_bytes)

    return {
        "ok": True,
        "command": "sandwich",
        "out_html": str(out_path),
        "title": final_title,
        "substrate": final_substrate,
        "geometry": final_geometry,
        "type_layout": final_type_layout,
        "ink_hex": final_ink_hex,
        "blend": final_blend,
        "front_rule": final_front_rule,
        "bg_plate": str(bg_plate) if bg_plate is not None else None,
        "optical_pass": bool(optical_pass),
        "normal_map": normal_source,
        "wcag_contrast": wcag_ratio,
        "plate_size": [orig_w, orig_h],
        "bytes": len(html_bytes),
    }
