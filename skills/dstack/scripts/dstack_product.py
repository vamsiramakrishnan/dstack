#!/usr/bin/env python3
"""dstack product-surface modes, human-friendly steering verbs, and DESIGN.md token extraction.

Closes the gap between editorial/optical art-direction and everyday product UI / existing-app
redesigns with:
  - 4 Surface Modes: operate | read | persuade | experience
  - 8 Steering Verbs: bolder | quieter | distill | opticalize | reframe | harden | adapt | polish
  - 3 Macro Dials (1..10): variance, density, motion
  - `extract_design_md`: scans an existing codebase or DESIGN.md to emit portable tokens,
    WCAG 2.1 contrast audits, inferred Surface Mode, and a clean DESIGN.md contract.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# 1. Surface Modes & Macro Dials
# ---------------------------------------------------------------------------

SURFACE_MODES: dict[str, dict[str, Any]] = {
    "operate": {
        "label": "Operational UI / Dashboard / App",
        "description": "High-frequency workspaces, dashboards, forms, and settings where clarity, speed, and zero-error scanning dominate.",
        "default_preset": "dense-instrument",
        "recommended_medium": "Live Code (HTML/CSS/JS + ELK/Canvas)",
        "attention_budget_ceiling": 2.4,
        "default_dials": {"variance": 3, "density": 7, "motion": 3},
        "guardrails": [
            "Enforce >= 44x44px touch targets on mobile (<=480px) and >= 24x24px on desktop.",
            "Use font-variant-numeric: tabular-nums on all metrics, tables, and live counters.",
            "Design explicit empty, loading, error, disabled, and :focus-visible states before polish.",
            "Preserve WCAG AA (>= 4.5:1 body, >= 3.0:1 large/UI) and semantic landmarks (<main>, <nav>, <button>, <label>).",
            "Respect @media (prefers-reduced-motion: reduce); keep micro-transitions <= 180ms.",
        ],
        "forbidden_patterns": [
            "Decorative parallax or full-bleed theatrical animations that block task completion.",
            "Unlabeled icon-only buttons, hover-only critical actions, or gradient scrims over tables.",
            "Running final-stage Nano Banana 3 rebake over dense UI/schematics.",
        ],
    },
    "read": {
        "label": "Editorial / Documentation / Longform",
        "description": "Articles, essays, specifications, and technical docs optimized for sustained reading comprehension and calm rhythm.",
        "default_preset": "editorial",
        "recommended_medium": "Live Code or 5-Plane Hybrid Z-Sandwich",
        "attention_budget_ceiling": 2.6,
        "default_dials": {"variance": 5, "density": 5, "motion": 3},
        "guardrails": [
            "Constrain body measure to 60–75ch with >= 1.55 line-height and >= 15px body floor.",
            "Anchor hierarchy with a single <h1> and ordered <h2>/<h3> landmarks.",
            "Keep calm_ground_ratio >= 0.45 and accent_share <= 0.14 so ink carries the cadence.",
            "Support 3-width responsive reflow (1440px, 768px, 390px) with 0px horizontal overflow.",
        ],
        "forbidden_patterns": [
            "Multi-color badge soup (> 4 chromatic hue clusters) or floating sticky widgets blocking copy.",
            "Tiny < 12px prose or low-contrast muted gray body copy (< 4.5:1).",
        ],
    },
    "persuade": {
        "label": "Marketing / Launch / Landing / Deck",
        "description": "Hero narratives, product launches, and optical keynotes balancing memorable visual thesis with crisp conversion hierarchy.",
        "default_preset": "editorial",
        "recommended_medium": "5-Plane Hybrid Z-Sandwich + Live Code",
        "attention_budget_ceiling": 3.0,
        "default_dials": {"variance": 7, "density": 4, "motion": 6},
        "guardrails": [
            "Lead above the fold with one clear visual thesis, crisp H1, and a single primary CTA.",
            "Use optical coupling (multiply display type, relief normals, film grain) instead of generic card grids.",
            "Audit 1440px, 768px, and 390px viewports via `dom-audit --responsive --a11y`.",
            "Validate hero-to-ground figure-ground ΔE >= 18 and WCAG >= 4.5:1 on every CTA and caption.",
        ],
        "forbidden_patterns": [
            "Generic 3-column icon-card SaaS template with purple/cyan gradients on Inter.",
            "Unverified gradient scrims masking messy photography.",
        ],
    },
    "experience": {
        "label": "Visual Essay / Poster / 3D Diorama / Exhibition",
        "description": "High-craft posters, Three.js 2.75D optical stages, and scroll/orbit visual essays pushing materiality and spatial choreography.",
        "default_preset": "chromatic-poster",
        "recommended_medium": "5-Plane Hybrid Z-Sandwich / Three.js <-> NB3 Bridge",
        "attention_budget_ceiling": 3.0,
        "default_dials": {"variance": 8, "density": 4, "motion": 8},
        "guardrails": [
            "Couple every raster and vector plane optically (`sandwich --optical-pass` or `three-stage` L0 PMREM IBL + L3 GLSL refraction).",
            "Reserve final-stage `rebake` strictly after layout locks; verify with `pixel-diff --expect-change` + `jury`.",
            "Expose deterministic `window.renderAt(t)` and keyboard/notan toggles (`[G]`, `[O]`) for frame inspection.",
            "Never violate Tier 0 perceptual physics (figure-ground ΔE >= 12, contrast >= 4.5:1 on legible copy).",
        ],
        "forbidden_patterns": [
            "Shipping raw 3x3 collide contact sheets or floating un-shadowed cutouts.",
            "Unbounded animation loops without reduced-motion fallback or deterministic capture hook.",
        ],
    },
}

# ---------------------------------------------------------------------------
# 2. Eight Human-Friendly Steering Verbs
# ---------------------------------------------------------------------------

STEERING_VERBS: dict[str, dict[str, Any]] = {
    "bolder": {
        "intent": "Amplify scale contrast, figure-ground tension, and chromatic conviction without breaching Tier 0.",
        "dial_deltas": {"variance": +2, "density": -1, "motion": +1},
        "token_shifts": [
            "Increase display-to-body type ratio by >= 1.35x; tighten display tracking (-0.03em).",
            "Deepen figure-ground ΔE >= 28 by pushing ground/ink polarity or introducing 1 decisive accent.",
            "Promote flat hero framing into an asymmetric Z-Sandwich or full-bleed optical focal plate.",
        ],
        "genome_mutations": {
            "suggested_tension": "scale_asymmetry",
            "preset_hint": "chromatic-poster",
            "allow_one_t1_break": True,
        },
        "cli_pipeline": [
            "python3 scripts/dstack_cli.py pixel-audit <render.png> --preset chromatic-poster",
            "python3 scripts/dstack_cli.py contrast <fg_hex> <bg_hex>",
            "python3 scripts/dstack_cli.py pixel-diff <before.png> <after.png> --expect-change",
        ],
    },
    "quieter": {
        "intent": "Reduce visual noise, widen breathing room, calm saturation, and restore typographic stillness.",
        "dial_deltas": {"variance": -2, "density": -2, "motion": -2},
        "token_shifts": [
            "Raise calm_ground_ratio toward >= 0.55 and cap accent_share <= 0.08 (<= 2 hue clusters).",
            "Replace bordered card containers with whitespace, hairline 1px rules, and subtle tonal steps.",
            "Slow or remove ambient motion; keep only purposeful state transitions (<= 160ms).",
        ],
        "genome_mutations": {
            "suggested_tension": "negative_space_poise",
            "preset_hint": "minimal",
            "allow_one_t1_break": False,
        },
        "cli_pipeline": [
            "python3 scripts/dstack_cli.py pixel-audit <render.png> --preset minimal",
            "python3 scripts/dstack_cli.py dom-audit <page.html> --responsive --a11y",
        ],
    },
    "distill": {
        "intent": "Perform semantic subtraction: cut redundant wrappers, badges, prose, and chrome until only load-bearing craft remains.",
        "dial_deltas": {"variance": -1, "density": -3, "motion": -1},
        "token_shifts": [
            "Remove >= 30% of secondary labels, decorative pills, and nested card boxes.",
            "Collapse repetitive headings/subheads into one sharp focal claim + quantitative proof.",
            "Run `lint-critique --unslop` on all UX copy and critique notes to kill AI filler.",
        ],
        "genome_mutations": {
            "suggested_tension": "semantic_subtraction",
            "preset_hint": "editorial",
            "allow_one_t1_break": False,
        },
        "cli_pipeline": [
            "python3 scripts/dstack_cli.py lint-critique <copy.txt> --unslop",
            "python3 scripts/dstack_cli.py dom-audit <page.html> --responsive --a11y",
            "python3 scripts/dstack_cli.py pixel-audit <render.png> --preset editorial",
        ],
    },
    "opticalize": {
        "intent": "Eliminate flat 'sticker-on-DOM' look by coupling lighting, depth, refraction, normal relief, and unifying substrate grain.",
        "dial_deltas": {"variance": +1, "density": 0, "motion": +2},
        "token_shifts": [
            "Extract L0..LN via `decompose` + Sobel normals via `relief`, then assemble with `sandwich --optical-pass`.",
            "Set Z2 display ink to multiply/darken over substrate and route Z3 normal maps into `<feDisplacementMap>`.",
            "Unify all planes with a single subtle Z5 paper/film grain pass (bg_grain_std >= 1.5); run final `rebake` only after layout locks.",
        ],
        "genome_mutations": {
            "suggested_tension": "optical_coupling",
            "preset_hint": "editorial",
            "allow_one_t1_break": True,
        },
        "cli_pipeline": [
            "python3 scripts/dstack_cli.py relief <plate.png> --out-dir <relief_dir>",
            "python3 scripts/dstack_cli.py sandwich --plate <fg.png> --bg-plate <bg.png> --optical-pass --out <out.html>",
            "python3 scripts/dstack_cli.py pixel-diff <before.png> <after.png> --expect-change",
        ],
    },
    "reframe": {
        "intent": "Escape a local aesthetic rut by interrogating the brief, jumping away from T- slop, and spawning 3 polar-opposite directions.",
        "dial_deltas": {"variance": +3, "density": 0, "motion": +1},
        "token_shifts": [
            "Run `reframe + sharpen` (8–12 domain terms, 2–3 cross-field borrows with explicit break points).",
            "Query `taste antipode` and run `genome evolve` + `collide` to break out of the current visual basin.",
            "Verify fork separation with `diversity-check` before picking a winner via sealed `blind-pack`.",
        ],
        "genome_mutations": {
            "suggested_tension": "antipode_escape",
            "preset_hint": "chromatic-poster",
            "allow_one_t1_break": True,
        },
        "cli_pipeline": [
            "python3 scripts/dstack_cli.py genome evolve --subject \"<brief>\"",
            "python3 scripts/dstack_cli.py collide \"<brief>\" --n 9",
            "python3 scripts/dstack_cli.py diversity-check <forkA.png> <forkB.png> <forkC.png>",
        ],
    },
    "harden": {
        "intent": "Production-harden for real users: edge states, accessibility, keyboard focus, mobile touch targets, and zero-overlap resilience.",
        "dial_deltas": {"variance": -1, "density": +1, "motion": -2},
        "token_shifts": [
            "Add explicit empty, loading, error, long-string truncation, and `:focus-visible` states.",
            "Enforce >= 44x44px mobile touch targets, valid `alt` text, accessible labels on all buttons/inputs, and `prefers-reduced-motion`.",
            "Pass `dom-audit --responsive --a11y` cleanly across 1440px, 768px, and 390px.",
        ],
        "genome_mutations": {
            "suggested_tension": "resilient_ergonomics",
            "preset_hint": "dense-instrument",
            "allow_one_t1_break": False,
        },
        "cli_pipeline": [
            "python3 scripts/dstack_cli.py dom-audit <page.html> --responsive --a11y",
            "python3 scripts/dstack_cli.py contrast <fg_hex> <bg_hex>",
        ],
    },
    "adapt": {
        "intent": "Adapt an existing layout seamlessly across desktop (1440px), tablet (768px), and mobile (390px) — or light/dark polarity.",
        "dial_deltas": {"variance": 0, "density": 0, "motion": 0},
        "token_shifts": [
            "Replace fixed pixel widths with fluid `clamp()`, container queries (`@container`), and responsive grid stacks.",
            "Preserve typography hierarchy and >= 44x44px touch ergonomics at 390px with 0px horizontal overflow.",
            "Re-verify WCAG 2.1 contrast pairs across every polarity/breakpoint.",
        ],
        "genome_mutations": {
            "suggested_tension": "fluid_adaptation",
            "preset_hint": "editorial",
            "allow_one_t1_break": False,
        },
        "cli_pipeline": [
            "python3 scripts/dstack_cli.py dom-audit <page.html> --responsive --a11y",
            "python3 scripts/dstack_cli.py design-md <src_dir> --out DESIGN.md",
        ],
    },
    "polish": {
        "intent": "Final micro-craft alignment pass: optical kerning, baseline grid snaps, shadow warmth, and zero-defect sign-off.",
        "dial_deltas": {"variance": 0, "density": 0, "motion": 0},
        "token_shifts": [
            "Align margins, radii, and stroke weights to a consistent 4px/8px cadence.",
            "Verify zero rbush text overlaps, zero console/page errors, clean safe-zone margins, and crisp `[G]` notan silhouette.",
            "Record final metrics in `ledger add` and lock `DESIGN.md`.",
        ],
        "genome_mutations": {
            "suggested_tension": "precision_finish",
            "preset_hint": "editorial",
            "allow_one_t1_break": False,
        },
        "cli_pipeline": [
            "python3 scripts/dstack_cli.py dom-audit <page.html> --responsive --a11y",
            "python3 scripts/dstack_cli.py safe-zone <render.png>",
            "python3 scripts/dstack_cli.py pixel-audit <render.png> --preset editorial",
        ],
    },
}


def _clamp_dial(val: int) -> int:
    return max(1, min(10, int(val)))


def compute_steer_plan(
    verb: str,
    *,
    mode: str = "persuade",
    variance: int | None = None,
    density: int | None = None,
    motion: int | None = None,
    genome_path: str | Path | None = None,
) -> dict[str, Any]:
    """Compute a deterministic steering & surface-mode art-direction plan."""
    verb_key = verb.strip().lower()
    mode_key = mode.strip().lower()
    if verb_key not in STEERING_VERBS:
        raise ValueError(
            f"Unknown steering verb '{verb}'. Supported verbs: {', '.join(sorted(STEERING_VERBS))}"
        )
    if mode_key not in SURFACE_MODES:
        raise ValueError(
            f"Unknown surface mode '{mode}'. Supported modes: {', '.join(sorted(SURFACE_MODES))}"
        )

    for name, raw in (("variance", variance), ("density", density), ("motion", motion)):
        if raw is not None and not (1 <= int(raw) <= 10):
            raise ValueError(f"Dial --{name} must be between 1 and 10, got {raw}")

    m_cfg = SURFACE_MODES[mode_key]
    v_cfg = STEERING_VERBS[verb_key]
    base_dials = m_cfg["default_dials"]
    deltas = v_cfg["dial_deltas"]

    eff_dials = {
        "variance": int(variance) if variance is not None else _clamp_dial(base_dials["variance"] + deltas["variance"]),
        "density": int(density) if density is not None else _clamp_dial(base_dials["density"] + deltas["density"]),
        "motion": int(motion) if motion is not None else _clamp_dial(base_dials["motion"] + deltas["motion"]),
    }

    # Mode guardrails take priority on safety/ergonomics (e.g. operate forbids theatrical rebake).
    eff_preset = m_cfg["default_preset"]
    if mode_key in ("persuade", "experience") and verb_key in ("bolder", "quieter", "reframe"):
        eff_preset = v_cfg["genome_mutations"]["preset_hint"]

    genome_patch: dict[str, Any] | None = None
    if genome_path is not None:
        gp = Path(genome_path)
        if not gp.is_file():
            raise FileNotFoundError(f"Genome file not found: {gp}")
        g_data = json.loads(gp.read_text(encoding="utf-8"))
        genome_patch = {
            "source_genome_id": g_data.get("id"),
            "current_preset": g_data.get("preset"),
            "target_preset": eff_preset,
            "attention_budget_ceiling": m_cfg["attention_budget_ceiling"],
            "dials": eff_dials,
            "suggested_tension": v_cfg["genome_mutations"]["suggested_tension"],
            "allow_one_t1_break": bool(
                v_cfg["genome_mutations"]["allow_one_t1_break"] and mode_key != "operate"
            ),
        }

    return {
        "ok": True,
        "command": "steer",
        "verb": verb_key,
        "intent": v_cfg["intent"],
        "surface_mode": mode_key,
        "surface_label": m_cfg["label"],
        "recommended_medium": m_cfg["recommended_medium"],
        "audit_preset": eff_preset,
        "attention_budget_ceiling": m_cfg["attention_budget_ceiling"],
        "dials": eff_dials,
        "token_shifts": list(v_cfg["token_shifts"]),
        "surface_guardrails": list(m_cfg["guardrails"]),
        "forbidden_patterns": list(m_cfg["forbidden_patterns"]),
        "cli_pipeline": list(v_cfg["cli_pipeline"]),
        "genome_patch": genome_patch,
    }


# ---------------------------------------------------------------------------
# 3. Existing-Codebase Design System Extraction -> Portable DESIGN.md
# ---------------------------------------------------------------------------

_SCAN_EXTS = {
    ".css",
    ".scss",
    ".sass",
    ".less",
    ".html",
    ".htm",
    ".tsx",
    ".jsx",
    ".ts",
    ".js",
    ".mjs",
    ".json",
    ".md",
}
_SKIP_DIRS = {
    "node_modules",
    ".git",
    "__pycache__",
    "dist",
    "build",
    ".next",
    ".nuxt",
    ".venv",
    "venv",
    "vendor",
    "coverage",
}

_CSS_VAR_RE = re.compile(r"(--[a-zA-Z0-9_-]{2,64})\s*:\s*([^;}{]+);")
_HEX_RE = re.compile(r"(?<![a-zA-Z0-9_-])#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")
_RGB_RE = re.compile(r"rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})(?:\s*[,/]\s*[\d.%]+)?\s*\)")
_FONT_FAMILY_RE = re.compile(r"font-family\s*:\s*([^;}{]+);", re.IGNORECASE)
_RADIUS_RE = re.compile(r"border-radius\s*:\s*([^;}{]+);", re.IGNORECASE)
_FONT_SIZE_PX_RE = re.compile(r"font-size\s*:\s*(\d+(?:\.\d+)?)\s*px", re.IGNORECASE)


def _normalize_hex(raw: str) -> str | None:
    h = raw.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    if len(h) != 6 or not re.fullmatch(r"[0-9a-fA-F]{6}", h):
        return None
    return "#" + h.upper()


def _hex_to_rgb(hx: str) -> tuple[int, int, int]:
    h = hx.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _relative_luminance(rgb: tuple[int, int, int]) -> float:
    def _lin(c: int) -> float:
        s = c / 255.0
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4

    r, g, b = rgb
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def _wcag_ratio(hex_a: str, hex_b: str) -> float:
    la = _relative_luminance(_hex_to_rgb(hex_a))
    lb = _relative_luminance(_hex_to_rgb(hex_b))
    hi, lo = max(la, lb), min(la, lb)
    return round((hi + 0.05) / (lo + 0.05), 2)


def _rgb_saturation(rgb: tuple[int, int, int]) -> float:
    r, g, b = rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0
    mx, mn = max(r, g, b), min(r, g, b)
    if mx == 0:
        return 0.0
    return (mx - mn) / mx


def _collect_source_files(target: Path) -> list[Path]:
    if target.is_file():
        return [target]
    files: list[Path] = []
    for p in sorted(target.rglob("*")):
        if not p.is_file():
            continue
        if any(part in _SKIP_DIRS for part in p.parts):
            continue
        if p.suffix.lower() not in _SCAN_EXTS:
            continue
        try:
            if p.stat().st_size > 1_500_000:
                continue
        except OSError:
            continue
        files.append(p)
        if len(files) >= 300:
            break
    return files


def _infer_surface_mode(corpus_lower: str) -> tuple[str, list[str]]:
    scores = {"operate": 0, "read": 0, "persuade": 0, "experience": 0}
    cues: list[str] = []

    op_hits = sum(corpus_lower.count(k) for k in ("<table", "<form", "dashboard", "sidebar", "data-table", "tabular-nums", "toolbar"))
    if op_hits:
        scores["operate"] += op_hits * 2
        cues.append(f"operate_signals={op_hits}")

    rd_hits = sum(corpus_lower.count(k) for k in ("<article", "prose", "blockquote", "footnote", "chapter", "longform", "documentation"))
    if rd_hits:
        scores["read"] += rd_hits * 2
        cues.append(f"read_signals={rd_hits}")

    ex_hits = sum(corpus_lower.count(k) for k in ("three.js", "webgl", "fedisplacementmap", "pmremgenerator", "shader", "z-sandwich", "scroll-essay"))
    if ex_hits:
        scores["experience"] += ex_hits * 3
        cues.append(f"experience_signals={ex_hits}")

    ps_hits = sum(corpus_lower.count(k) for k in ("hero", "cta", "pricing", "testimonial", "landing", "waitlist", "keynote"))
    if ps_hits:
        scores["persuade"] += ps_hits * 2
        cues.append(f"persuade_signals={ps_hits}")

    best_mode = max(scores.items(), key=lambda kv: kv[1])[0]
    if scores[best_mode] == 0:
        best_mode = "persuade"
        cues.append("default_mode=persuade")
    return best_mode, cues


def extract_design_md(
    target_path: str | Path,
    *,
    out_md: str | Path | None = None,
    json_out: str | Path | None = None,
    project_name: str | None = None,
) -> dict[str, Any]:
    """Scan an existing file/directory (or DESIGN.md) and emit portable tokens + DESIGN.md."""
    tp = Path(target_path).resolve()
    if not tp.exists():
        raise FileNotFoundError(f"Target path not found: {tp}")

    files = _collect_source_files(tp)
    if not files:
        raise ValueError(f"No scannable frontend/design files found under {tp}")

    css_vars: dict[str, str] = {}
    hex_counts: Counter[str] = Counter()
    font_counts: Counter[str] = Counter()
    radius_counts: Counter[str] = Counter()
    font_sizes_px: list[float] = []
    has_media_queries = False
    has_reduced_motion = False
    existing_design_md: str | None = None
    corpus_chunks: list[str] = []

    for f in files:
        try:
            txt = f.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if f.name.upper() == "DESIGN.MD":
            existing_design_md = str(f)
        corpus_chunks.append(txt[:20_000])
        low = txt.lower()
        if "@media" in low or "@container" in low:
            has_media_queries = True
        if "prefers-reduced-motion" in low:
            has_reduced_motion = True

        for var_name, var_val in _CSS_VAR_RE.findall(txt):
            cleaned = " ".join(var_val.strip().split())
            if cleaned and len(cleaned) <= 120:
                css_vars.setdefault(var_name, cleaned)

        for hx in _HEX_RE.findall(txt):
            norm = _normalize_hex(hx)
            if norm:
                hex_counts[norm] += 1

        for r_s, g_s, b_s in _RGB_RE.findall(txt):
            ri, gi, bi = int(r_s), int(g_s), int(b_s)
            if 0 <= ri <= 255 and 0 <= gi <= 255 and 0 <= bi <= 255:
                hex_counts[f"#{ri:02X}{gi:02X}{bi:02X}"] += 1

        for ff in _FONT_FAMILY_RE.findall(txt):
            cleaned = " ".join(ff.strip().split())
            if cleaned and "var(" not in cleaned and len(cleaned) <= 120:
                font_counts[cleaned] += 1

        for rad in _RADIUS_RE.findall(txt):
            cleaned = " ".join(rad.strip().split())
            if cleaned and len(cleaned) <= 40:
                radius_counts[cleaned] += 1

        for fs in _FONT_SIZE_PX_RE.findall(txt):
            try:
                font_sizes_px.append(float(fs))
            except ValueError:
                pass

    # Categorize CSS custom properties
    var_groups: dict[str, dict[str, str]] = {
        "colors": {},
        "typography": {},
        "radii": {},
        "spacing": {},
        "other": {},
    }
    for k, v in css_vars.items():
        kl = k.lower()
        if _HEX_RE.search(v) or _RGB_RE.search(v) or any(t in kl for t in ("color", "bg", "ink", "surface", "accent", "ground", "border")):
            var_groups["colors"][k] = v
        elif any(t in kl for t in ("font", "type", "text", "leading", "tracking")):
            var_groups["typography"][k] = v
        elif "radius" in kl or "round" in kl:
            var_groups["radii"][k] = v
        elif any(t in kl for t in ("space", "gap", "pad", "margin", "grid")):
            var_groups["spacing"][k] = v
        else:
            var_groups["other"][k] = v

    # Identify Ground, Ink, and Accent roles
    palette = [{"hex": h, "count": c} for h, c in hex_counts.most_common(12)]
    ground_hex: str | None = None
    ink_hex: str | None = None
    accent_hex: str | None = None

    for k, v in var_groups["colors"].items():
        kl = k.lower()
        m = _HEX_RE.search(v)
        if not m:
            continue
        nh = _normalize_hex(m.group(1))
        if not nh:
            continue
        if ground_hex is None and any(t in kl for t in ("bg", "ground", "surface", "canvas")):
            ground_hex = nh
        elif ink_hex is None and any(t in kl for t in ("ink", "text", "fg", "foreground")):
            ink_hex = nh
        elif accent_hex is None and any(t in kl for t in ("accent", "primary", "brand", "cta")):
            accent_hex = nh

    all_hexes = [p["hex"] for p in palette]
    if ground_hex is None and all_hexes:
        # Prefer low-saturation dominant color as ground
        neutrals = [h for h in all_hexes if _rgb_saturation(_hex_to_rgb(h)) < 0.25]
        ground_hex = neutrals[0] if neutrals else all_hexes[0]

    if ink_hex is None and ground_hex and len(all_hexes) >= 2:
        others = [h for h in all_hexes if h != ground_hex]
        ink_hex = max(others, key=lambda h: _wcag_ratio(h, ground_hex))

    if accent_hex is None and all_hexes:
        chromatics = [
            h for h in all_hexes
            if h not in (ground_hex, ink_hex) and _rgb_saturation(_hex_to_rgb(h)) >= 0.30
        ]
        accent_hex = chromatics[0] if chromatics else None

    contrast_pairs: list[dict[str, Any]] = []
    contrast_warnings: list[str] = []
    if ground_hex and ink_hex:
        r_ink = _wcag_ratio(ink_hex, ground_hex)
        aa_ok = r_ink >= 4.5
        contrast_pairs.append({"role": "ink_on_ground", "fg": ink_hex, "bg": ground_hex, "ratio": r_ink, "wcag_aa": aa_ok})
        if not aa_ok:
            contrast_warnings.append(f"Primary ink {ink_hex} on ground {ground_hex} is {r_ink}:1 (< 4.5:1 WCAG AA).")
    if ground_hex and accent_hex:
        r_acc = _wcag_ratio(accent_hex, ground_hex)
        aa_large_ok = r_acc >= 3.0
        contrast_pairs.append({"role": "accent_on_ground", "fg": accent_hex, "bg": ground_hex, "ratio": r_acc, "wcag_aa_large": aa_large_ok})
        if not aa_large_ok:
            contrast_warnings.append(f"Accent {accent_hex} on ground {ground_hex} is {r_acc}:1 (< 3.0:1 UI/large AA).")

    inferred_mode, mode_cues = _infer_surface_mode("\n".join(corpus_chunks).lower())
    mode_cfg = SURFACE_MODES[inferred_mode]
    name = project_name or (tp.stem if tp.is_file() else tp.name)

    fonts = [{"stack": s, "count": c} for s, c in font_counts.most_common(6)]
    radii = [{"value": s, "count": c} for s, c in radius_counts.most_common(6)]
    min_fs = min(font_sizes_px) if font_sizes_px else None
    max_fs = max(font_sizes_px) if font_sizes_px else None

    # Render portable DESIGN.md
    md_lines: list[str] = [
        f"# DESIGN.md — {name}",
        "",
        f"> Extracted automatically by `dstack design-md` from `{tp.name}` ({len(files)} file(s) scanned).",
        "",
        "## 1. Surface Mode & Craft Contract",
        f"- **Inferred Surface Mode:** `{inferred_mode}` ({mode_cfg['label']})",
        f"- **Audit Preset:** `{mode_cfg['default_preset']}` · **Attention Budget Ceiling:** `B <= {mode_cfg['attention_budget_ceiling']}`",
        f"- **Recommended Medium:** {mode_cfg['recommended_medium']}",
        f"- **Default Macro Dials (1–10):** `variance={mode_cfg['default_dials']['variance']}`, `density={mode_cfg['default_dials']['density']}`, `motion={mode_cfg['default_dials']['motion']}`",
        f"- **Responsive CSS Detected:** `{'yes' if has_media_queries else 'no'}` · **Reduced Motion Detected:** `{'yes' if has_reduced_motion else 'no'}`",
        "",
        "## 2. Color System & WCAG 2.1 Contrast Audit",
        f"- **Ground:** `{ground_hex or 'unassigned'}`",
        f"- **Ink:** `{ink_hex or 'unassigned'}`",
        f"- **Accent:** `{accent_hex or 'unassigned'}`",
        "",
    ]
    if contrast_pairs:
        md_lines.append("| Pair | Foreground | Background | WCAG 2.1 Ratio | Status |")
        md_lines.append("|---|---|---|---|---|")
        for cp in contrast_pairs:
            passed = cp.get("wcag_aa", cp.get("wcag_aa_large", False))
            md_lines.append(f"| `{cp['role']}` | `{cp['fg']}` | `{cp['bg']}` | `{cp['ratio']}:1` | `{'PASS' if passed else 'WARN'}` |")
        md_lines.append("")
    if palette:
        md_lines.append("**Top Detected Hex Swatches:** " + ", ".join(f"`{p['hex']}` ({p['count']}x)" for p in palette[:8]))
        md_lines.append("")
    if var_groups["colors"]:
        md_lines.append("### CSS Color Tokens")
        for k, v in list(var_groups["colors"].items())[:20]:
            md_lines.append(f"- `{k}: {v};`")
        md_lines.append("")

    md_lines.append("## 3. Typography & Radii")
    if fonts:
        for f_item in fonts:
            md_lines.append(f"- **Font Stack ({f_item['count']}x):** `{f_item['stack']}`")
    else:
        md_lines.append("- *No explicit `font-family` declarations detected; define an intentional display + body pairing.*")
    if min_fs is not None and max_fs is not None:
        md_lines.append(f"- **Detected `px` Size Range:** `{min_fs:g}px` → `{max_fs:g}px`")
    if radii:
        md_lines.append("- **Border Radii:** " + ", ".join(f"`{r['value']}` ({r['count']}x)" for r in radii))
    md_lines.append("")

    md_lines.append("## 4. Mode Guardrails & Anti-Slop Locks")
    for g_rule in mode_cfg["guardrails"]:
        md_lines.append(f"- {g_rule}")
    if contrast_warnings:
        md_lines.append("")
        md_lines.append("### Contrast Warnings to Fix First")
        for w in contrast_warnings:
            md_lines.append(f"- **WARN:** {w}")
    md_lines.extend([
        "",
        "## 5. Verification Gates (`dstack`)",
        "```bash",
        "python3 scripts/dstack_cli.py dom-audit <entry.html> --responsive --a11y",
        f"python3 scripts/dstack_cli.py pixel-audit <render.png> --preset {mode_cfg['default_preset']}",
        f"python3 scripts/dstack_cli.py steer polish --mode {inferred_mode}",
        "```",
        "",
    ])
    md_text = "\n".join(md_lines)

    out_md_str: str | None = None
    if out_md is not None:
        mp = Path(out_md)
        mp.parent.mkdir(parents=True, exist_ok=True)
        mp.write_text(md_text, encoding="utf-8")
        out_md_str = str(mp)

    result: dict[str, Any] = {
        "ok": True,
        "command": "design-md",
        "project_name": name,
        "target": str(tp),
        "files_scanned": len(files),
        "existing_design_md": existing_design_md,
        "inferred_surface_mode": inferred_mode,
        "mode_signals": mode_cues,
        "audit_preset": mode_cfg["default_preset"],
        "roles": {"ground": ground_hex, "ink": ink_hex, "accent": accent_hex},
        "contrast_pairs": contrast_pairs,
        "contrast_warnings": contrast_warnings,
        "palette": palette,
        "css_var_count": len(css_vars),
        "css_vars": var_groups,
        "fonts": fonts,
        "radii": radii,
        "font_size_px_range": [min_fs, max_fs] if min_fs is not None else None,
        "has_media_queries": has_media_queries,
        "has_reduced_motion": has_reduced_motion,
        "out_md": out_md_str,
        "design_md_preview": md_text if out_md_str is None else None,
    }

    if json_out is not None:
        jp = Path(json_out)
        jp.parent.mkdir(parents=True, exist_ok=True)
        jp.write_text(json.dumps(result, indent=2), encoding="utf-8")
        result["json_out"] = str(jp)

    return result


# ---------------------------------------------------------------------------
# 4. Stage 0: Concept-First Visual Storytelling Gate & 4-World Pitch Engine
# ---------------------------------------------------------------------------

BANNED_BEIGE_PROP_CLICHES: tuple[str, ...] = (
    "travertine plinth",
    "fluted crystal prism",
    "fluted optical glass prism",
    "brushed brass vernier",
    "brushed-brass horology",
    "oxidized patina bronze",
    "north-window atelier",
    "kinfolk",
    "glass orb",
    "amber glass sphere",
    "brass pendulum",
    "obsidian slate table",
    "concentric gyroscope",
    "cotton rag fiber",
    "alabaster limestone",
    "minimalist gallery plinth",
)

BANNED_AI_SAAS_CLICHES: tuple[str, ...] = (
    "glowing neon brain",
    "purple cyan gradient",
    "holographic hud",
    "floating glassmorphism",
    "cyberpunk circuit brain",
    "glowing blue neural network",
    "futuristic robotic hand",
    "3-column icon card",
    "stock isometric rocket",
)

UNEARNED_SCIFI_STOCK_DEFAULTS: tuple[str, ...] = (
    "plasma core",
    "molten core",
    "plasma sphere",
    "crystalline monolith",
    "obsidian monolith",
    "holographic barrier",
    "hologram wall",
    "energy pulse orb",
    "gyroscopic ring",
    "armored drone",
    "space drone",
    "floating hud pill",
    "cyber pylon",
    "neon torus",
)

# Domain cues in the user's query that naturally earn specific visual vocabularies
_QUERY_DOMAIN_GRANTS: tuple[tuple[re.Pattern[str], set[str]], ...] = (
    (
        re.compile(r"\b(?:fusion|tokamak|plasma|nuclear|astrophys|stellar|solar|laser|optic|photon|quantum|reactor|space|sci-fi|scifi|spacecraft|drone|aerospace|orbital)\b", re.I),
        {"scifi", "abstract_prop"},
    ),
    (
        re.compile(r"\b(?:cyber|neon|synthwave|arcade| cyberpunk|tron|hologram|holographic|vr|ar|metaverse|gaming|futur)\b", re.I),
        {"scifi", "saas", "abstract_prop"},
    ),
    (
        re.compile(r"\b(?:stone|travertine|marble|limestone|architect|interior|horolog|watch|clock|glass|crystal|prism|brass|bronze|gallery|sculpture|minimalist|kinfolk)\b", re.I),
        {"beige", "abstract_prop"},
    ),
    (
        re.compile(r"\b(?:dashboard|admin|telemetry|analytics|kpi|metrics|saas|table|monitoring|console)\b", re.I),
        {"dashboard", "saas"},
    ),
)

_ABSTRACT_PROP_RE = re.compile(
    r"\b(?:abstract|minimalist|sculptural|floating|glowing|luminous|fluted|amber|smoked|translucent|solitary|lone)\s+"
    r"(?:glass\s+|brass\s+|crystal\s+|metal\s+|geometric\s+|optical\s+)?"
    r"(?:sphere|orb|prism|cube|torus|cylinder|ring|monolith|object|prop|pendulum)s?\b",
    re.IGNORECASE,
)

_DASHBOARD_SLIDE_RE = re.compile(
    r"\b(?:telemetry strip|2-column card grid|bullet list|admin panel|kpi widget|progress bar widget|metric card)\b",
    re.IGNORECASE,
)

def _query_earned_tokens_and_grants(query: str | None, allow_materials: list[str] | None) -> tuple[set[str], set[str]]:
    q = (query or "").strip().lower()
    tokens = {w for w in re.findall(r"[a-z0-9_-]{4,}", q)}
    for m in (allow_materials or []):
        m_low = m.strip().lower()
        if m_low:
            tokens.add(m_low)
            tokens.update(re.findall(r"[a-z0-9_-]{4,}", m_low))
    grants: set[str] = set()
    if q:
        for pat, gr in _QUERY_DOMAIN_GRANTS:
            if pat.search(q):
                grants.update(gr)
    return tokens, grants


def _is_earned_by_query(phrase: str, query_low: str, earned_tokens: set[str]) -> bool:
    p_low = phrase.lower()
    if query_low and p_low in query_low:
        return True
    p_words = [w for w in re.findall(r"[a-z0-9_-]{4,}", p_low)]
    return any(any( (w in tok or tok in w) for tok in earned_tokens ) for w in p_words)


def check_visual_concept(
    text: str,
    *,
    query: str | None = None,
    allow_materials: list[str] | None = None,
    presentation_mode: bool = False,
    technical_mode: bool = False,
) -> dict[str, Any]:
    """Query-conditioned Stage 0 Concept Check: honors anything earned by the user's query while flagging unprompted stock defaults and (when --technical) empty slogan writing."""
    raw = (text or "").strip()
    if not raw:
        raise ValueError("Concept text/prompt must be non-empty.")

    low = raw.lower()
    query_low = (query or "").strip().lower()
    earned_tokens, grants = _query_earned_tokens_and_grants(query, allow_materials)
    violations: list[dict[str, Any]] = []

    if "beige" not in grants:
        beige_hits = [
            phrase for phrase in BANNED_BEIGE_PROP_CLICHES
            if phrase in low and not _is_earned_by_query(phrase, query_low, earned_tokens)
        ]
        if beige_hits:
            violations.append({
                "rule": "C0-cliche-beige-prop",
                "hits": beige_hits,
                "message": (
                    f"Detected unprompted hotel-lobby/beige-prop default(s) ({', '.join(beige_hits[:4])}) not requested by the query. "
                    "Derive materials from the user's query (or pass --query / --allow-material if intentional)."
                ),
            })

    if "saas" not in grants:
        saas_hits = [
            phrase for phrase in BANNED_AI_SAAS_CLICHES
            if phrase in low and not _is_earned_by_query(phrase, query_low, earned_tokens)
        ]
        if saas_hits:
            violations.append({
                "rule": "C0-cliche-ai-saas",
                "hits": saas_hits,
                "message": f"Detected unprompted AI SaaS stock cliche(s) not grounded in the query: {', '.join(saas_hits[:4])}.",
            })

    if "scifi" not in grants:
        scifi_hits = [
            phrase for phrase in UNEARNED_SCIFI_STOCK_DEFAULTS
            if phrase in low and not _is_earned_by_query(phrase, query_low, earned_tokens)
        ]
        if scifi_hits:
            violations.append({
                "rule": "C0-unearned-scifi-default",
                "hits": scifi_hits,
                "message": (
                    f"Detected unprompted sci-fi hardware default(s) ({', '.join(scifi_hits[:4])}) not earned by the user's query. "
                    "If the user's query is actually sci-fi/physics/aerospace, pass --query '<user query>'."
                ),
            })

    if "abstract_prop" not in grants:
        prop_matches = [
            m for m in _ABSTRACT_PROP_RE.findall(raw)
            if not _is_earned_by_query(m, query_low, earned_tokens)
        ]
        if prop_matches:
            violations.append({
                "rule": "C0-hide-the-text-fail",
                "hits": prop_matches[:5],
                "message": (
                    "Unrequested abstract prop in the description. Cite the source or allow the material. "
                    "Readability and narrative meaning require a rendered proof."
                ),
            })

    if presentation_mode and "dashboard" not in grants:
        dash_hits = [
            m for m in _DASHBOARD_SLIDE_RE.findall(raw)
            if not _is_earned_by_query(m, query_low, earned_tokens)
        ]
        if dash_hits:
            violations.append({
                "rule": "C0-anti-dashboard-slide",
                "hits": dash_hits[:5],
                "message": (
                    f"Presentation defaults to unrequested dashboard UI widgets ({', '.join(dash_hits[:3])}). "
                    "Use visual storytelling suited to the query (unless the query asks for a dashboard)."
                ),
            })

    if technical_mode:
        if re.search(r"\bsyllogis(?:m|ms|tic)\b", low):
            violations.append({
                "rule": "C0-meta-logic-jargon",
                "hits": ["syllogism"],
                "message": "Show the step-by-step causal deduction directly through domain mechanics instead of naming logical meta-terms.",
            })
        # Indicators of an explicit relation, independent of the nouns in the brief.
        # Structured storyboards can use named input/action/result fields instead.
        connector = (
            r"\b(?:because|therefore|thereby|when|while|unless|until|causes?|allows?|"
            r"lets?|leads? to|results? in|in response to|so that|as a result)\b|→|->"
        )
        clauses = [part.strip() for part in re.split(connector, low) if part.strip()]
        explicit_relation = len(clauses) >= 2 and all(re.search(r"\w", part) for part in clauses)
        conditional = re.search(r"\b(?:if|when|as|unless)\s+\w[^.!?\n]{1,160},\s*\w", low)
        cause_field = re.search(r"^\s*[-* ]*\*{0,2}(?:cause|mechanism):\**\s*[^\s*]", low, re.M)
        result_field = re.search(r"^\s*[-* ]*\*{0,2}(?:effect|result|unblocks):\**\s*[^\s*]", low, re.M)
        if not (explicit_relation or conditional or (cause_field and result_field)):
            violations.append({
                "rule": "C0-slogan-starvation",
                "hits": [],
                "message": "State an explicit relation between a change and its consequence, or use Mechanism and Result fields.",
            })

    ok = len(violations) == 0
    return {
        "ok": ok,
        "command": "concept-check",
        "query": query or "",
        "technical_mode": technical_mode,
        "check_scope": "text_lint",
        "render_review_required": True,
        "earned_domain_grants": sorted(grants),
        "verdict": "PASS_CONCEPT" if ok else "REJECT_GENERIC_PROP",
        "violation_count": len(violations),
        "violations": violations,
        "hide_the_text_checklist": [
            "Inspect the rendered scene with explanatory copy hidden. What operation and outcome can a new viewer infer?",
            "Does each visual mechanism physically enact the writing's exact causal operation (not a loose bumper-sticker metaphor)?",
            "Is every material, lighting mood, and metaphor earned by the USER'S QUERY (never a hardcoded house style)?",
            "Remember: green mechanical checks (ok: true) verify hygiene, not technical clarity or taste.",
        ],
    }


def pitch_visual_worlds(
    subject: str,
    *,
    count: int = 4,
    mode: str | None = None,
    reference: str | None = None,
    directions: list[dict[str, Any]] | dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Prepare grounded proof assignments, or admit independently authored art directions."""
    brief = subject.strip()
    if not brief or not 1 <= count <= 4:
        raise ValueError("Supply a nonempty brief and a count between 1 and 4.")
    # A frozen pitch carries its original grounding sources through genome compilation.
    origin = "authored_directions"
    if isinstance(directions, dict):
        if directions.get("origin") == "proof_assignments":
            origin = "proof_assignments"
        if directions.get("subject", brief) != brief:
            raise ValueError("Direction board belongs to a different brief.")
        if reference is None:
            reference = directions.get("reference")
        if mode is None:
            mode = directions.get("surface_mode")
        directions = directions.get("worlds")
        if directions is None:
            raise ValueError("A direction board must contain worlds.")
    if reference is not None and not isinstance(reference, str):
        raise ValueError("Reference text must be a string.")
    reference = (reference or "").strip()
    if mode is None:
        # Infer a task only from an actionable brief. A story about a dashboard
        # can explicitly choose its surface mode with --mode.
        if re.search(r"\b(?:explorable|visitor|playable|orbit|interactive essay)\b", brief, re.I):
            mode = "experience"
        elif re.search(r"\b(?:reader|article|longform|essay)\b", brief, re.I):
            mode = "read"
        elif re.search(r"\b(?:repair|resolve|approve|reconcile|retry|recover|triage|workflow|form|operator)\b", brief, re.I):
            mode = "operate"
        else:
            mode, _ = _infer_surface_mode(brief.lower())
    if not isinstance(mode, str) or mode not in SURFACE_MODES:
        raise ValueError(f"Unknown surface mode '{mode}'.")

    if directions is None:
        worlds = _brief_proofs(brief, reference, mode)[:count]
        origin = "proof_assignments"
    else:
        if not isinstance(directions, list) or not 1 <= len(directions) <= count:
            raise ValueError(f"Supply between 1 and {count} authored directions.")
        worlds = []
        for direction in directions:
            if not isinstance(direction, dict):
                raise ValueError("Each direction must be an object.")
            for key in ("id", "name", "claim", "evidence", "proof"):
                if not isinstance(direction.get(key), str) or not direction[key].strip():
                    raise ValueError(f"Missing or empty direction field '{key}'.")
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", direction["id"]):
                raise ValueError("Direction IDs must use letters, digits, underscores or hyphens.")
            if "medium" in direction and not isinstance(direction["medium"], str):
                raise ValueError("The direction medium must be text.")
            world = dict(direction)
            quote = world["evidence"].strip()
            if quote in brief:
                source = "brief"
            elif reference and quote in reference:
                source = "reference"
            else:
                raise ValueError(f"Direction '{world['id']}' needs a verbatim evidence quote from the brief or reference text.")
            world["evidence_source"] = source
            if origin == "proof_assignments" and "constraint" in world:
                constraint = world["constraint"]
                if not isinstance(constraint, str) or not constraint.strip() or constraint not in brief:
                    raise ValueError(f"Direction '{world['id']}' needs a verbatim constraint from the brief.")
            worlds.append(world)
        for key in ("id", "proof", "claim"):
            values = {" ".join(w[key].casefold().split()) for w in worlds}
            if len(values) != len(worlds):
                raise ValueError(f"Directions require distinct {key} values.")

    return {
        "ok": True,
        "command": "pitch-worlds",
        "subject": brief,
        "reference": reference,
        "surface_mode": mode,
        "origin": origin,
        "world_count": len(worlds),
        "worlds": worlds,
        "mandatory_workflow": (
            "For local assignments, write the exact line, gesture or composition the subject calls for first. "
            "Replace any generic exercise that misses the brief with an authored direction. "
            "Render the cheapest proof that tests each claim. Inspect the rendered result. "
            "Carry the selected evidence, references and decisions into production."
        ),
    }


# The same visual operation can answer different questions on different surfaces.
# Each entry supplies a claim, staging instructions, medium and observable viewer task.
_CRAFT = {
    "type-rhythm": (
        "Set the pace in type", "Can the words carry the event's character?",
        "Set the supplied words at a steady interval. Change one gap or line break where the meaning turns. "
        "Keep the essential information readable at the smallest size.",
        "typographic study", "Read it aloud. Where did the spacing change the pace? Find the practical details at a glance.",
    ),
    "frame-edge": (
        "Let the edge finish the picture", "How little of the subject can we show and still recognise it?",
        "Move in until one unmistakable contour crosses the edge. Leave a quiet field opposite it. "
        "Choose the crop again at the narrowest size so the same detail survives.",
        "crop study", "What did the viewer recognise first? What did they imagine outside the frame?",
    ),
    "surface-light": (
        "Reveal the surface", "Which mark makes this particular object recognisable?",
        "Choose one detail from the brief that light can reveal. Show where the light catches, where it breaks "
        "and where it falls away. Keep enough of the surrounding form to locate the mark.",
        "material study", "Cover the caption. Can the viewer describe the surface and point to what gave it away?",
    ),
    "locked-take": (
        "Wait for the change", "Can a viewer see the event unfold in one take?",
        "Give the eye a fixed landmark. Let the action enter, change one relationship and leave. "
        "Keep the camera still long enough for the viewer to notice what remains.",
        "continuous shot", "Watch muted. Which instant changed the meaning of the opening image?",
    ),
    "match-cut": (
        "Cut on a shared shape", "Can the viewer follow the change across a cut?",
        "Establish the whole scene. Cut closer on a shape or movement that carries across both shots. "
        "Preserve screen direction. End on the detail that gives the opening a second meaning.",
        "matched shots", "Pause on either side of the cut. Where did the eye land, and what new fact came into view?",
    ),
}

_STUDIES = {
    **_CRAFT,
    "unit-to-whole": (
        "Build the whole from one unit", "Can the audience reconstruct the magnitude?",
        "Isolate one unit. Repeat its outline in counted groups. Leave the first unit in view and label the count or ratio at the join.",
        "nested scale drawing", "Cover the total and ask someone to derive it from the marks.",
    ),
    "threshold-gap": (
        "Find the margin", "Which side of the limit are we on?",
        "Draw the boundary first. Fit the demands against it on one axis. Reserve the accent for the gap. Draw conditional limits as dashed lines.",
        "measured boundary diagram", "Ask how much room remains or how far over the limit we are, and under which condition.",
    ),
    "time-trace": (
        "Follow one interval", "Can the audience tell a rate from a running value?",
        "Start at the given value. Advance one interval and leave a fine trace at the old position. Align the rate and running value to one clock.",
        "time series with a moving marker", "Stop one interval early. Ask for the direction and size of the next change, then reveal it.",
    ),
    "registered-difference": (
        "Align the alternatives", "Which visible difference changes the conclusion?",
        "Use the same viewpoint and scale for both states. Align the shared landmarks and mark only the difference that matters.",
        "registered diptych", "Ask which state meets the need and have the viewer point to the deciding detail.",
    ),
    "change-one-input": (
        "Try one change", "Can the audience predict the consequence of changing one input?",
        "Hold the framing fixed. Trace the original silhouette, change one permitted input, then reveal the new outline over it. Restore the original.",
        "reversible overlay", "Ask for a prediction before revealing the second state. Check which variable the viewer believed was fixed.",
    ),
    "follow-the-mark": (
        "Follow one mark", "What operation produces the result?",
        "Carry one distinctive mark through the input, operation and result. Give the operation the most space and label it where it happens.",
        "three linked views", "Hide the middle view. Ask someone to reconstruct what happened between the two ends.",
    ),
    "detail-in-context": (
        "Inspect the evidence", "Which detail supports the claim?",
        "Show a traceable source in full. Enlarge the decisive detail in place, keeping a fine registration line back to its original location.",
        "annotated source with inset", "Ask someone to locate the detail in the full source and explain what it establishes.",
    ),
}

# Suppress common label and date numbers only for matching. Quote the untouched text.
_MONTH = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|"
    r"aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
)
_LABEL_NUMBER = re.compile(
    r"\b(?:chapter|part|episode|figure|page|slide|version|section)\s+\d+(?:\.\d+)*\b|"
    rf"\b(?:\d{{1,2}}\s+{_MONTH}|{_MONTH}\s+\d{{1,2}})(?:,?\s+\d{{4}})?\b|"
    r"\b(?:19|20)\d{2}(?:[-/]\d{1,2}[-/]\d{1,2})?\b", re.I
)
_MAGNITUDE = re.compile(r"\b(?:\d+(?:[.,]\d+)*|half|double|million|billion|percent|ratio|fraction)\b", re.I)


def _study_plan(brief: str, clauses: list[str], mode: str) -> tuple[list[str], str, str]:
    """Choose a pair by relationship, then offer other ways to inspect the same evidence."""
    measured = [c for c in clauses if _MAGNITUDE.search(_LABEL_NUMBER.sub("", c))]
    comparison = next((c for c in clauses if re.search(
        r"\b(?:compare|versus|vs|compared|rather than|before and after)\b", c, re.I
    )), "")
    constraint = next((c for c in reversed(clauses) if re.search(
        r"\b(?:preserve|keep|only|fixed|without|must|unchanged|let|show|make|allow)\b", c, re.I
    )), "")
    # Keep related measurements together, including any qualifications between them.
    if measured:
        quote = brief[brief.index(measured[0]):brief.rindex(measured[-1]) + len(measured[-1])]
    else:
        quote = comparison or next((c for c in clauses if not _LABEL_NUMBER.search(c)), brief)
    timeline = re.search(
        r"\b(?:per (?:second|minute|hour|day|week|month|year)|over time|advance time|time steps?)\b", brief, re.I
    )
    limit = re.search(r"\b(?:threshold|limit|maximum|minimum|ceiling|exceeds?|at (?:most|least)|fits?|enough)\b", brief, re.I)
    control = re.search(r"\b(?:change|vary|adjust|remove|switch|toggle|reverse|disconnect|increase|decrease)\b", brief, re.I)
    causal = re.search(r"\b(?:because|drives|triggers|causes|carries|leads to|depends on|results in|raises|lowers)\b", brief, re.I)
    order = []
    if timeline:
        order.extend(("time-trace", "change-one-input"))
    if measured and (limit or (len(measured) > 1 and re.search(r"\brequires?\b", quote, re.I))):
        order.extend(("threshold-gap", "registered-difference"))
    if comparison:
        order.append("registered-difference")
    if causal:
        order.append("follow-the-mark")
    # A running time or the number of names on a bill need not be the subject.
    # Only suggest a medium study when the brief has no stronger relationship.
    if not order and not (control and mode == "experience"):
        if re.search(r"\b(?:film|video|storyboard|cinematic sequence)\b", brief, re.I):
            continuous = re.search(r"\b(?:uncut|no cuts?|without (?:a )?cuts?|(?:single|one|continuous)[ -](?:shot|take))\b", brief, re.I)
            return ["locked-take", "frame-edge" if continuous else "match-cut"], brief, ""
        if re.search(r"\b(?:poster|book cover|typography|type specimen|album cover)\b", brief, re.I):
            if not re.search(r"\b(?:(?:no|without) (?:text|type|lettering|words)|text[- ]free|wordless)\b", brief, re.I):
                return ["type-rhythm", "frame-edge"], brief, ""
            return ["frame-edge", "surface-light"], brief, ""
        if re.search(r"\b(?:photograph|photography|portrait|still life|product shot)\b", brief, re.I) or (
            not measured and re.search(r"\bportfolio\b", brief, re.I)
        ):
            return ["surface-light", "frame-edge"], brief, ""
    if control and mode == "experience":
        order.append("change-one-input")
    if measured:
        order.append("unit-to-whole")
    if control or mode == "experience":
        order.append("change-one-input")
    if len(measured) > 1:
        order.append("registered-difference")
    if mode == "persuade":
        order.append("detail-in-context")
    order.extend(("follow-the-mark", "detail-in-context", "change-one-input", "registered-difference"))
    return list(dict.fromkeys(order))[:4], quote, constraint if constraint not in quote else ""


def _brief_proofs(brief: str, reference: str, mode: str) -> list[dict[str, str]]:
    # These are questions a cheap proof can answer. The art director supplies
    # the domain interpretation and may replace every medium or composition.
    # Split after sentence punctuation followed by whitespace, never inside decimals.
    sentences = re.split(r"(?<!\bvs)[.!?;]\s+|\n+", brief, flags=re.I)
    clauses = [s.strip().rstrip(".?!:;") for s in sentences if s.strip()]
    anchor = next((s for s in clauses if s), brief)
    constraint = ""
    if reference:
        assignments = [
            ("reference-study", "Reference study", reference,
             "Which reference decisions must survive the change?",
             f"Apply “{anchor}” while preserving “{reference}”. Compare corresponding regions at the same scale.",
             "aligned reference and revision"),
        ]
    elif mode == "operate":
        recovery = "Show the completed task, then repeat with the same failure, repair and restored state."
        assignments = [
            ("inline-action", "Act in place", brief, "Can the operator decide without leaving the record?",
             f"“{brief}” Place the evidence and action beside the affected fields. Update the record in place. {recovery}",
             "record with inline controls"),
            ("inspect-then-confirm", "Inspect before confirming", brief, "Can the operator verify the consequence before committing?",
             f"“{brief}” Open a detail pane with the evidence and proposed change. Confirm, then return focus to the record. {recovery}",
             "record with a detail pane"),
        ]
    else:
        order, quote, constraint = _study_plan(brief, clauses, mode)
        assignments = []
        for key in order:
            name, claim, staging, medium, _ = _STUDIES[key]
            assignments.append((key, name, quote, claim, f"“{quote}” {staging}", medium))

    result = []
    for key, name, quote, claim, proof, medium in assignments:
        ident = hashlib.sha256((key + "\0" + quote + "\0" + brief).encode()).hexdigest()[:12]
        result.append({
            "id": f"{key}-{ident}",
            "name": name,
            "claim": claim,
            "evidence": quote,
            "evidence_source": "reference" if reference else "brief",
            "proof": proof,
            "medium": medium,
            "subject_hook": proof,
        })
        if not reference:
            result[-1]["interaction"] = key
        if reference:
            result[-1]["viewer_test"] = "Compare the same region at delivery size. Identify any change outside the brief."
        elif key in _CRAFT:
            result[-1]["viewer_test"] = _CRAFT[key][-1]
        elif mode == "operate":
            result[-1]["viewer_test"] = (
                "Use the keyboard to complete the task and recover from the same failure. "
                "Record each wrong action and any point where focus is lost."
            )
        else:
            context = {
                "read": "At phone width, hide the explanatory paragraph.",
                "persuade": "Show the opening frame once and ask for the decision.",
                "experience": "Let the visitor act without a walkthrough and reset the scene.",
            }[mode]
            result[-1]["viewer_test"] = f"{context} {_STUDIES[key][-1]}"
            if constraint:
                result[-1]["constraint"] = constraint
    return result


_LADDER_STOPWORDS = frozenset({
    "that", "this", "with", "from", "into", "when", "what", "where", "which", "while",
    "every", "their", "there", "these", "those", "still", "only", "across", "without",
    "before", "after", "through", "between", "under", "over", "cannot", "does", "have",
})


def _ladder_terms(text: str) -> set[str]:
    words = {w for w in re.findall(r"[a-z0-9_]{4,}", (text or "").lower()) if w not in _LADDER_STOPWORDS}
    # Add 4-char stems so 'schema'/'schemas', 'verify'/'verified', 'sandbox'/'sandboxed' link cleanly
    stems = {w[:5] for w in words if len(w) >= 5}
    return words | stems


def check_causal_ladder(
    content: str,
    *,
    query: str | None = None,
) -> dict[str, Any]:
    """Validate an evolutionary Causal Ladder: each Layer k must solve Problem X_k, state its Mechanism, state what it Unblocked, and link cleanly to Layer k+1's Problem."""
    raw = (content or "").strip()
    if not raw:
        raise ValueError("Causal ladder content must be non-empty.")

    layers: list[dict[str, str]] = []
    if raw.lstrip().startswith(("{", "[")):
        parsed = json.loads(raw)
        items = parsed.get("layers", []) if isinstance(parsed, dict) else parsed
        for idx, item in enumerate(items, start=1):
            layers.append({
                "index": idx,
                "title": str(item.get("title") or f"Layer {idx:02d}"),
                "solves": str(item.get("solves") or item.get("problem") or "").strip(),
                "mechanism": str(item.get("mechanism") or "").strip(),
                "unblocks": str(item.get("unblocks") or item.get("unblocked") or "").strip(),
                "next_problem": str(item.get("next_problem") or item.get("next") or "").strip(),
            })
    else:
        header_re = re.compile(r"^#{2,4}\s+(?:Layer|Stage|Act|Step)\s+\d+\s*[:·—-]\s*(.+)$", re.MULTILINE | re.IGNORECASE)
        matches = list(header_re.finditer(raw))
        for idx, m in enumerate(matches, start=1):
            start = m.end()
            end = matches[idx].start() if idx < len(matches) else len(raw)
            block = raw[start:end]

            def _extract_field(names: tuple[str, ...]) -> str:
                pat = r"^\s*[-*]?\s*\*\*(?:" + "|".join(names) + r")\s*:\*\*\s*(.+)$"
                fm = re.search(pat, block, re.MULTILINE | re.IGNORECASE)
                if fm:
                    return fm.group(1).strip()
                pat2 = r"^\s*[-*]?\s*(?:" + "|".join(names) + r")\s*:\s*(.+)$"
                fm2 = re.search(pat2, block, re.MULTILINE | re.IGNORECASE)
                return fm2.group(1).strip() if fm2 else ""

            layers.append({
                "index": idx,
                "title": m.group(1).strip(),
                "solves": _extract_field(("Solves", "Problem", "Problem Solved")),
                "mechanism": _extract_field(("Mechanism", "How It Solves It", "Solution")),
                "unblocks": _extract_field(("Unblocks", "What It Unblocked", "Unblocked")),
                "next_problem": _extract_field(("Next Problem", "Next Bottleneck", "Exposes")),
            })

    violations: list[dict[str, Any]] = []
    if len(layers) < 2:
        violations.append({
            "rule": "L0-too-few-layers",
            "message": "Causal ladder requires at least 2 layers (`### Layer NN: Title` with Solves / Mechanism / Unblocks / Next Problem).",
        })

    links: list[dict[str, Any]] = []
    for i, lyr in enumerate(layers):
        missing = [k for k in ("solves", "mechanism", "unblocks") if not lyr.get(k)]
        if i < len(layers) - 1 and not lyr.get("next_problem"):
            missing.append("next_problem")
        if missing:
            violations.append({
                "rule": "L1-incomplete-layer",
                "layer": lyr["index"],
                "title": lyr["title"],
                "missing": missing,
                "message": f"Layer {lyr['index']} ({lyr['title']}) is missing required causal field(s): {', '.join(missing)}.",
            })

        if i < len(layers) - 1:
            nxt = layers[i + 1]
            handoff_terms = _ladder_terms(lyr.get('next_problem', ''))
            target_terms = _ladder_terms(nxt.get('solves', ''))
            shared = sorted(handoff_terms & target_terms)
            linked = len(shared) >= 1
            links.append({
                "from_layer": lyr["index"],
                "to_layer": nxt["index"],
                "linked": linked,
                "shared_anchors": shared[:6],
            })
            if not linked:
                violations.append({
                    "rule": "L2-broken-causal-handoff",
                    "from_layer": lyr["index"],
                    "to_layer": nxt["index"],
                    "message": (
                        f"Broken causal link from Layer {lyr['index']} ({lyr['title']}) -> Layer {nxt['index']} ({nxt['title']}): "
                        "The stated next problem shares no content anchor with the following problem statement. Check the handoff."
                    ),
                })

    layer_prose = "\n".join(f"Mechanism: {layer['mechanism']}\nResult: {layer['unblocks']}" for layer in layers)
    concept_res = check_visual_concept(f"{raw}\n{layer_prose}", query=query, presentation_mode=True, technical_mode=True)
    for v in concept_res.get("violations", []):
        violations.append(v)

    ok = len(violations) == 0
    return {
        "ok": ok,
        "command": "ladder-check",
        "query": query or "",
        "layer_count": len(layers),
        "check_scope": "field_presence_and_lexical_overlap",
        "render_review_required": True,
        "verified_links": sum(1 for lk in links if lk["linked"]),
        "expected_links": max(0, len(layers) - 1),
        "violations": violations,
        "links": links,
        "layers": layers,
    }


def audit_frontend_craft(
    body_font_sizes_px: Sequence[float],
    *,
    font_families: Sequence[str] = (),
    above_fold_min_px: float = 13.0,
    uses_tabular_nums: bool = True,
    has_50_50_split_hero: bool = False,
) -> dict[str, Any]:
    """Verify DemoLab-inspired frontend craft discipline (<=3 body sizes, <=2 font families, >=13px above-fold, no 50/50 split)."""
    distinct_sizes = sorted({round(float(s), 2) for s in body_font_sizes_px})
    distinct_families = [f.strip() for f in dict.fromkeys(font_families) if f.strip()]
    violations: list[dict[str, Any]] = []
    if len(distinct_sizes) > 3:
        violations.append({
            "rule": "F1-three-size-body",
            "measured": len(distinct_sizes),
            "threshold": 3,
            "message": f"Body uses {len(distinct_sizes)} distinct font sizes ({distinct_sizes}); lock at most 3 body sizes.",
        })
    if len(distinct_families) > 2:
        violations.append({
            "rule": "F1-two-font-families",
            "measured": len(distinct_families),
            "threshold": 2,
            "message": f"Uses {len(distinct_families)} font families ({distinct_families}); use <= 2 families + tabular-nums.",
        })
    if above_fold_min_px < 13.0:
        violations.append({
            "rule": "F1-above-fold-floor",
            "measured": above_fold_min_px,
            "threshold": 13.0,
            "message": f"Above-the-fold text at {above_fold_min_px}px < 13px floor.",
        })
    if has_50_50_split_hero:
        violations.append({
            "rule": "F1-no-50-50-split-hero",
            "message": "Abandon the generic 50/50 split hero template; let H1 and lead visual command the full viewport.",
        })
    return {
        "ok": len(violations) == 0,
        "command": "audit-frontend-craft",
        "body_size_count": len(distinct_sizes),
        "font_family_count": len(distinct_families),
        "uses_tabular_nums": uses_tabular_nums,
        "violations": violations,
    }


