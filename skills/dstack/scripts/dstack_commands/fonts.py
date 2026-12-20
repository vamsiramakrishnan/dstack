"""Typography & multilingual font-coverage audit (zero-dependency SFNT parser + live HTML fallback check).

Supports two complementary audit modes:
1. **Static font file mode** (`.ttf`, `.otf`, `.ttc`, or `.woff`/`.woff2` with optional ``fontTools``):
   Parses SFNT ``cmap`` (Format 4 + Format 12 full-Unicode BMP/SMP), ``name``, and ``fvar``
   (variable-font axes) directly via Python's stdlib ``struct`` — zero pip installs required.
   Computes SHA-256 checksums, optional license file hashes, script breakdown, and exact missing
   codepoints so CJK/Arabic/Cyrillic/math/editorial glyphs never silently render as tofu.
2. **Live HTML/SVG mode** (via Playwright Chromium when target is `.html`/`.htm`/`.svg`):
   Inspects ``document.fonts`` actual loaded status vs. computed CSS ``font-family`` stacks on
   every visible text element, catching silent system font fallbacks before delivery.
"""

from __future__ import annotations

import hashlib
import struct
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

# Curated open-license font pairing catalog across 8 major script ecosystems.
OPEN_FONT_RECOMMENDATIONS: dict[str, list[dict[str, Any]]] = {
    "en": [
        {
            "family": "Instrument Serif",
            "role": "display",
            "license": "OFL-1.1",
            "pair_with": ["Inter", "IBM Plex Mono"],
        },
        {"family": "Newsreader", "role": "editorial", "license": "OFL-1.1", "pair_with": ["Inter", "JetBrains Mono"]},
        {"family": "Inter", "role": "ui_sans", "license": "OFL-1.1", "pair_with": ["Newsreader", "JetBrains Mono"]},
        {
            "family": "IBM Plex Sans",
            "role": "technical_sans",
            "license": "OFL-1.1",
            "pair_with": ["IBM Plex Serif", "IBM Plex Mono"],
        },
        {
            "family": "JetBrains Mono",
            "role": "tabular_mono",
            "license": "OFL-1.1",
            "pair_with": ["Inter", "Space Grotesk"],
        },
    ],
    "zh": [
        {
            "family": "Noto Serif SC",
            "role": "display_editorial",
            "license": "OFL-1.1",
            "pair_with": ["Noto Sans SC", "IBM Plex Mono"],
        },
        {
            "family": "Noto Sans SC",
            "role": "ui_sans",
            "license": "OFL-1.1",
            "pair_with": ["Noto Serif SC", "JetBrains Mono"],
        },
        {"family": "LXGW WenKai", "role": "calligraphic_body", "license": "OFL-1.1", "pair_with": ["Noto Sans SC"]},
    ],
    "ja": [
        {
            "family": "Noto Serif JP",
            "role": "editorial",
            "license": "OFL-1.1",
            "pair_with": ["Noto Sans JP", "IBM Plex Mono"],
        },
        {"family": "Noto Sans JP", "role": "ui_sans", "license": "OFL-1.1", "pair_with": ["Noto Serif JP"]},
    ],
    "ko": [
        {"family": "Noto Serif KR", "role": "editorial", "license": "OFL-1.1", "pair_with": ["Noto Sans KR"]},
        {"family": "Noto Sans KR", "role": "ui_sans", "license": "OFL-1.1", "pair_with": ["Noto Serif KR"]},
    ],
    "ar": [
        {"family": "Amiri", "role": "editorial_naskh", "license": "OFL-1.1", "pair_with": ["Noto Sans Arabic"]},
        {"family": "Noto Sans Arabic", "role": "ui_sans", "license": "OFL-1.1", "pair_with": ["Amiri"]},
    ],
    "ru": [
        {"family": "PT Serif", "role": "editorial", "license": "OFL-1.1", "pair_with": ["PT Sans", "JetBrains Mono"]},
        {"family": "Inter", "role": "ui_sans", "license": "OFL-1.1", "pair_with": ["Lora", "JetBrains Mono"]},
    ],
    "fr": [
        {"family": "EB Garamond", "role": "editorial", "license": "OFL-1.1", "pair_with": ["Inter", "IBM Plex Mono"]},
        {"family": "Source Serif 4", "role": "book", "license": "OFL-1.1", "pair_with": ["Source Sans 3"]},
    ],
    "es": [
        {"family": "Lora", "role": "editorial", "license": "OFL-1.1", "pair_with": ["Inter", "IBM Plex Mono"]},
        {"family": "IBM Plex Sans", "role": "ui_sans", "license": "OFL-1.1", "pair_with": ["IBM Plex Serif"]},
    ],
}

_GENERIC_CSS_FAMILIES = frozenset(
    {
        "serif",
        "sans-serif",
        "monospace",
        "cursive",
        "fantasy",
        "system-ui",
        "ui-serif",
        "ui-sans-serif",
        "ui-monospace",
        "ui-rounded",
        "emoji",
        "math",
        "fangsong",
    }
)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _classify_script(cp: int) -> str:
    if 0x0000 <= cp <= 0x024F or 0x1E00 <= cp <= 0x1EFF:
        return "latin"
    if 0x4E00 <= cp <= 0x9FFF or 0x3400 <= cp <= 0x4DBF or 0x20000 <= cp <= 0x2EBEF:
        return "cjk_han"
    if 0x3040 <= cp <= 0x30FF:
        return "japanese_kana"
    if 0xAC00 <= cp <= 0xD7AF or 0x1100 <= cp <= 0x11FF:
        return "korean_hangul"
    if 0x0600 <= cp <= 0x06FF or 0x0750 <= cp <= 0x077F or 0xFB50 <= cp <= 0xFDFF:
        return "arabic"
    if 0x0400 <= cp <= 0x052F:
        return "cyrillic"
    if 0x0370 <= cp <= 0x03FF:
        return "greek"
    if 0x2000 <= cp <= 0x27BF:
        return "punctuation_symbols_math"
    return "other"


def _should_ignore_cp(ch: str) -> bool:
    cp = ord(ch)
    if ch.isspace():
        return True
    cat = unicodedata.category(ch)
    if cat in {"Cc", "Cf"}:
        return True
    if 0xFE00 <= cp <= 0xFE0F or 0xE0100 <= cp <= 0xE01EF:
        return True
    return False


# ---------------------------------------------------------------------------
# Pure-Python SFNT (TTF / OTF / TTC) Binary Table Parser
# ---------------------------------------------------------------------------


def _read_sfnt_tables(data: bytes, face_index: int = 0) -> dict[bytes, tuple[int, int]]:
    if len(data) < 12:
        raise ValueError("Font file is too short to be a valid SFNT font")
    tag = data[:4]
    offset = 0
    if tag == b"ttcf":
        num_fonts = struct.unpack_from(">I", data, 8)[0]
        if face_index < 0 or face_index >= num_fonts:
            raise ValueError(f"TTC face_index {face_index} out of range [0, {num_fonts - 1}]")
        offset = struct.unpack_from(">I", data, 12 + face_index * 4)[0]
        tag = data[offset : offset + 4]
    if tag not in (b"\x00\x01\x00\x00", b"OTTO", b"true", b"typ1"):
        raise ValueError(f"Unsupported font container tag {tag!r}; expected TTF/OTF/TTC")
    num_tables = struct.unpack_from(">H", data, offset + 4)[0]
    tables: dict[bytes, tuple[int, int]] = {}
    rec = offset + 12
    for _ in range(num_tables):
        t_tag, _chk, t_off, t_len = struct.unpack_from(">4sIII", data, rec)
        tables[t_tag] = (t_off, t_len)
        rec += 16
    return tables


def _parse_cmap_format4(data: bytes, sub_off: int) -> set[int]:
    seg_count_x2 = struct.unpack_from(">H", data, sub_off + 6)[0]
    seg_count = seg_count_x2 // 2
    end_off = sub_off + 14
    start_off = end_off + seg_count_x2 + 2
    delta_off = start_off + seg_count_x2
    range_off = delta_off + seg_count_x2
    covered: set[int] = set()
    for i in range(seg_count):
        end_code = struct.unpack_from(">H", data, end_off + i * 2)[0]
        start_code = struct.unpack_from(">H", data, start_off + i * 2)[0]
        id_delta = struct.unpack_from(">h", data, delta_off + i * 2)[0]
        id_range_offset = struct.unpack_from(">H", data, range_off + i * 2)[0]
        if start_code == 0xFFFF and end_code == 0xFFFF:
            break
        if id_range_offset == 0:
            for cp in range(start_code, end_code + 1):
                if (cp + id_delta) & 0xFFFF != 0:
                    covered.add(cp)
        else:
            pos_base = range_off + i * 2 + id_range_offset
            for cp in range(start_code, end_code + 1):
                g_pos = pos_base + (cp - start_code) * 2
                if g_pos + 2 <= len(data):
                    glyph_id = struct.unpack_from(">H", data, g_pos)[0]
                    if glyph_id != 0 and ((glyph_id + id_delta) & 0xFFFF) != 0:
                        covered.add(cp)
    return covered


def _parse_cmap_format12(data: bytes, sub_off: int) -> set[int]:
    num_groups = struct.unpack_from(">I", data, sub_off + 12)[0]
    covered: set[int] = set()
    pos = sub_off + 16
    for _ in range(num_groups):
        start_cp, end_cp, start_gid = struct.unpack_from(">III", data, pos)
        pos += 12
        # Guard against malformed enormous ranges
        if end_cp >= start_cp and (end_cp - start_cp) <= 0x20000:
            for idx in range(end_cp - start_cp + 1):
                if start_gid + idx != 0:
                    covered.add(start_cp + idx)
    return covered


def _extract_sfnt_cmap(data: bytes, tables: dict[bytes, tuple[int, int]]) -> set[int]:
    if b"cmap" not in tables:
        raise ValueError("Font is missing required SFNT 'cmap' table")
    cmap_off, _cmap_len = tables[b"cmap"]
    num_subtables = struct.unpack_from(">H", data, cmap_off + 2)[0]
    records: list[tuple[int, int, int, int]] = []
    pos = cmap_off + 4
    for _ in range(num_subtables):
        plat_id, enc_id, sub_rel = struct.unpack_from(">HHI", data, pos)
        pos += 8
        sub_off = cmap_off + sub_rel
        fmt = struct.unpack_from(">H", data, sub_off)[0]
        records.append((plat_id, enc_id, fmt, sub_off))

    # Prefer full Unicode format 12, then BMP Unicode format 4
    priority = [
        (3, 10, 12),
        (0, 4, 12),
        (0, 3, 12),
        (3, 1, 4),
        (0, 3, 4),
        (0, 1, 4),
        (0, 0, 4),
    ]
    for target_p, target_e, target_f in priority:
        for plat_id, enc_id, fmt, sub_off in records:
            if (plat_id, enc_id, fmt) == (target_p, target_e, target_f):
                return _parse_cmap_format12(data, sub_off) if fmt == 12 else _parse_cmap_format4(data, sub_off)
    for _plat_id, _enc_id, fmt, sub_off in records:
        if fmt == 12:
            return _parse_cmap_format12(data, sub_off)
        if fmt == 4:
            return _parse_cmap_format4(data, sub_off)
    raise ValueError("No supported Unicode cmap subtable (format 4 or 12) found in font")


def _extract_sfnt_names(data: bytes, tables: dict[bytes, tuple[int, int]]) -> dict[str, str]:
    if b"name" not in tables:
        return {}
    off, _length = tables[b"name"]
    count, str_rel = struct.unpack_from(">HH", data, off + 2)
    str_off = off + str_rel
    wanted = {1: "family", 2: "subfamily", 4: "full_name", 13: "license"}
    found: dict[str, str] = {}
    pos = off + 6
    for _ in range(count):
        plat_id, _enc_id, _lang_id, name_id, n_len, n_off = struct.unpack_from(">HHHHHH", data, pos)
        pos += 12
        if name_id not in wanted:
            continue
        key = wanted[name_id]
        raw = data[str_off + n_off : str_off + n_off + n_len]
        try:
            text = raw.decode("utf-16-be") if plat_id in (0, 3) else raw.decode("latin-1")
        except UnicodeDecodeError:
            continue
        text = text.strip()
        if text and (key not in found or plat_id == 3):
            found[key] = text
    return found


def _extract_sfnt_fvar(data: bytes, tables: dict[bytes, tuple[int, int]]) -> list[dict[str, Any]]:
    if b"fvar" not in tables:
        return []
    off, _length = tables[b"fvar"]
    axes_off, _reserved, axis_count, axis_size = struct.unpack_from(">HHHH", data, off + 4)
    axes: list[dict[str, Any]] = []
    pos = off + axes_off
    for _ in range(axis_count):
        tag_bytes, min_v, def_v, max_v = struct.unpack_from(">4siii", data, pos)
        pos += axis_size
        axes.append(
            {
                "tag": tag_bytes.decode("ascii", errors="replace"),
                "min": round(min_v / 65536.0, 3),
                "default": round(def_v / 65536.0, 3),
                "max": round(max_v / 65536.0, 3),
            }
        )
    return axes


def inspect_font_file(
    font_path: str | Path,
    *,
    text: str = "",
    lang: str | None = None,
    face_index: int = 0,
    license_path: str | Path | None = None,
) -> dict[str, Any]:
    """Verify font binary validity, variable axes, SHA-256 provenance, and exact glyph coverage."""
    path = Path(font_path)
    if not path.is_file():
        raise FileNotFoundError(f"Font file not found: {path}")

    digest = _sha256_file(path)
    raw = path.read_bytes()
    names: dict[str, str] = {}
    axes: list[dict[str, Any]] = []

    if raw[:4] in (b"wOFF", b"wOF2"):
        try:
            from fontTools.ttLib import TTFont  # type: ignore[import-not-found]
        except ImportError as exc:
            raise ValueError(
                f"WOFF/WOFF2 inspection requires optional 'fonttools'; supply the .ttf/.otf source for zero-dep inspection ({path.name})."
            ) from exc
        with TTFont(path, lazy=True) as tt:
            covered = set((tt.getBestCmap() or {}).keys())
    else:
        tables = _read_sfnt_tables(raw, face_index=face_index)
        covered = _extract_sfnt_cmap(raw, tables)
        names = _extract_sfnt_names(raw, tables)
        axes = _extract_sfnt_fvar(raw, tables)

    checked_chars = sorted({ch for ch in text if not _should_ignore_cp(ch)}, key=ord)
    missing: list[dict[str, Any]] = []
    script_counts: Counter[str] = Counter()
    for ch in checked_chars:
        cp = ord(ch)
        script = _classify_script(cp)
        script_counts[script] += 1
        if cp not in covered:
            missing.append(
                {
                    "char": ch,
                    "codepoint": f"U+{cp:04X}",
                    "script": script,
                    "name": unicodedata.name(ch, "UNKNOWN"),
                }
            )

    total_checked = len(checked_chars)
    cov_ratio = 1.0 if total_checked == 0 else (total_checked - len(missing)) / total_checked

    lic_info: dict[str, Any] | None = None
    if license_path is not None:
        lp = Path(license_path)
        if not lp.is_file():
            raise FileNotFoundError(f"License file not found: {lp}")
        lic_info = {"path": str(lp), "sha256": _sha256_file(lp)}

    return {
        "ok": len(missing) == 0,
        "schema": "dstack.font-audit/v1",
        "mode": "file",
        "path": str(path),
        "sha256": digest,
        "face_index": face_index,
        "family": names.get("family") or path.stem,
        "subfamily": names.get("subfamily", ""),
        "full_name": names.get("full_name", ""),
        "embedded_license_present": bool(names.get("license")),
        "license_file": lic_info,
        "glyph_table_size": len(covered),
        "variable_axes": axes,
        "language": lang,
        "checked_unique_chars": total_checked,
        "coverage_ratio": round(cov_ratio, 6),
        "coverage": "complete" if not missing else "missing",
        "scripts_checked": dict(sorted(script_counts.items())),
        "missing_count": len(missing),
        "missing_codepoints": missing,
    }


def inspect_html_fonts(html_path: str | Path, *, viewport: tuple[int, int] = (1440, 900)) -> dict[str, Any]:
    """Inspect an HTML/SVG page in headless Chromium for unloaded fonts and silent system fallbacks."""
    path = Path(html_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"HTML/SVG file not found: {path}")
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise ValueError("Live HTML font-audit requires Playwright and Chromium.") from exc

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        context = browser.new_context(viewport={"width": viewport[0], "height": viewport[1]}, offline=True)
        page = context.new_page()
        page.goto(path.as_uri(), wait_until="load")
        page.evaluate("document.fonts.ready.then(() => true)")
        report = page.evaluate(
            """() => {
              const faces = Array.from(document.fonts).map(f => ({
                family: f.family.replace(/^['"]|['"]$/g, ''),
                weight: String(f.weight),
                style: String(f.style),
                status: String(f.status),
              }));
              const loadedSet = new Set(faces.filter(f => f.status === 'loaded').map(f => f.family.toLowerCase()));
              const failedFaces = faces.filter(f => f.status === 'error');
              const usedPrimary = {};
              const nodes = document.querySelectorAll('body *');
              for (const el of nodes) {
                const text = Array.from(el.childNodes)
                  .filter(n => n.nodeType === Node.TEXT_NODE)
                  .map(n => n.textContent || '')
                  .join('').trim();
                if (!text) continue;
                const style = getComputedStyle(el);
                if (style.display === 'none' || style.visibility === 'hidden') continue;
                const stack = style.fontFamily.split(',').map(s => s.trim().replace(/^['"]|['"]$/g, '')).filter(Boolean);
                const primary = stack[0] || '';
                if (!usedPrimary[primary]) usedPrimary[primary] = { count: 0, sample: text.slice(0, 48), stack };
                usedPrimary[primary].count += 1;
              }
              return { faces, loaded: Array.from(loadedSet), failedFaces, usedPrimary };
            }"""
        )
        browser.close()

    loaded_lower = {f.lower() for f in report["loaded"]}
    fallback_risks: list[dict[str, Any]] = []
    for primary, meta in report["usedPrimary"].items():
        if not primary or primary.lower() in _GENERIC_CSS_FAMILIES:
            continue
        if report["faces"] and primary.lower() not in loaded_lower:
            fallback_risks.append(
                {
                    "declared_primary": primary,
                    "element_count": meta["count"],
                    "sample": meta["sample"],
                    "reason": "Declared primary family is not among loaded @font-face entries (possible silent system fallback).",
                }
            )

    failed_faces = report["failedFaces"]
    ok = len(failed_faces) == 0 and len(fallback_risks) == 0
    return {
        "ok": ok,
        "schema": "dstack.font-audit/v1",
        "mode": "html",
        "path": str(path),
        "font_faces": report["faces"],
        "loaded_families": sorted(report["loaded"]),
        "failed_faces": failed_faces,
        "used_primary_families": report["usedPrimary"],
        "fallback_risks": fallback_risks,
    }


def suggest_open_fonts(lang: str) -> dict[str, Any]:
    """Return curated OFL/Apache open-license typeface pairings for a target language code."""
    code = lang.strip().lower().split("-")[0]
    recs = OPEN_FONT_RECOMMENDATIONS.get(code)
    if recs is None:
        raise ValueError(f"Unsupported language '{lang}'; choose from {', '.join(sorted(OPEN_FONT_RECOMMENDATIONS))}")
    return {
        "ok": True,
        "schema": "dstack.font-audit/v1",
        "mode": "suggest",
        "language": code,
        "recommendations": recs,
    }
