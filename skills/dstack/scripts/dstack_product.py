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

import json
import re
from collections import Counter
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
        f"python3 scripts/dstack_cli.py dom-audit <entry.html> --responsive --a11y",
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

NARRATIVE_VISUAL_WORLDS: tuple[dict[str, Any], ...] = (
    {
        "id": "editorial_conceptual_wit",
        "name": "Editorial Conceptual Wit",
        "lineage": "The New Yorker · Christoph Niemann · Malika Favre · NYT Op-Ed Illustration",
        "medium": "Bold graphic editorial illustration (flat gouache / ink / silkscreen print texture, unapologetic color)",
        "hide_the_text_rule": "Every frame is ONE unmistakable visual pun, physical inversion, or witty causal gag that makes a viewer grin and 'get it' in 1.5 seconds with zero words.",
        "anti_cliche_lock": "Zero floating glass orbs, zero hotel-lobby beige rooms, zero glowing sci-fi brains.",
        "recommended_preset": "expressive-narrative",
    },
    {
        "id": "cutaway_mechanical_world",
        "name": "Intricate Architectural Cutaway & Living Cross-Section",
        "lineage": "Stephen Biesty · Isometric Technical Cutaways · Wes Anderson Miniature Sets · Studio Ghibli Machinery",
        "medium": "Rich hand-illustrated or miniature-diorama isometric cross-section packed with readable visual cause-and-effect",
        "hide_the_text_rule": "Viewers can trace the literal physical flow of inputs, wires, switches, workers, safety valves, and bottlenecks directly across the cross-section.",
        "anti_cliche_lock": "Dense narrative storytelling beats empty minimalist voids; every room/detail earns its place by explaining the mechanism.",
        "recommended_preset": "expressive-narrative",
    },
    {
        "id": "brutalist_print_manifesto",
        "name": "High-Chroma Print Manifesto & Photomontage",
        "lineage": "Paula Scher · Swiss Constructivism · Japanese Risograph Zines · Rodchenko Collages",
        "medium": "Tactile halftone newsprint, torn archival photography, overprinted fluorescent/vermilion/cobalt risograph inks, explosive kinetic typography",
        "hide_the_text_rule": "Scale, contrast, cropping, and visual collision (e.g., 100 tangled patch cords vs 1 giant stamped plug) carry the argument physically.",
        "anti_cliche_lock": "No polite quiet beige templates; commit to fearless graphic tension and unmistakable editorial voice.",
        "recommended_preset": "chromatic-poster",
    },
    {
        "id": "surreal_human_documentary",
        "name": "Surreal Human-Scale Documentary Cinema",
        "lineage": "Spike Jonze · Michel Gondry · Gregory Crewdson · Practical-Effects Film Stills",
        "medium": "35mm cinematic photography featuring real human actors, hands, tactile physical props, and impossible scale inversions in real-world rooms",
        "hide_the_text_rule": "Put a real person or tangible real-world scene inside the metaphor (e.g., a frantic vintage telephone switchboard operator drowned in cords; a tiny pilot inside a vast glass-and-steel air traffic control tower).",
        "anti_cliche_lock": "Humanity, humor, lived-in physical environments, and emotional drama — never sterile empty studio tabletop props.",
        "recommended_preset": "expressive-narrative",
    },
)


def check_visual_concept(
    text: str,
    *,
    allow_materials: list[str] | None = None,
    presentation_mode: bool = False,
) -> dict[str, Any]:
    """Run Stage 0 Concept-First Gate: Hide-the-Text test + Anti-Cliché (AI Neon + Beige Prop) scanner."""
    raw = (text or "").strip()
    if not raw:
        raise ValueError("Concept text/prompt must be non-empty.")

    low = raw.lower()
    allowed = {m.strip().lower() for m in (allow_materials or []) if m.strip()}
    violations: list[dict[str, Any]] = []

    beige_hits = [
        phrase for phrase in BANNED_BEIGE_PROP_CLICHES
        if phrase in low and not any(a in phrase for a in allowed)
    ]
    if beige_hits:
        violations.append({
            "rule": "C0-cliche-beige-prop",
            "hits": beige_hits,
            "message": (
                f"Detected {len(beige_hits)} recycled hotel-lobby/beige-prop cliche(s) ({', '.join(beige_hits[:4])}). "
                "Derive imagery from the subject's actual human/mechanical story, not travertine/brass/glass orbs."
            ),
        })

    saas_hits = [phrase for phrase in BANNED_AI_SAAS_CLICHES if phrase in low]
    if saas_hits:
        violations.append({
            "rule": "C0-cliche-ai-saas",
            "hits": saas_hits,
            "message": f"Detected generic AI SaaS visual cliche(s): {', '.join(saas_hits[:4])}.",
        })

    prop_matches = _ABSTRACT_PROP_RE.findall(raw)
    narrative_cues = any(
        w in low
        for w in (
            "person", "human", "hand", "hands", "operator", "pilot", "worker", "factory",
            "switchboard", "cockpit", "blueprint", "cutaway", "comic", "cartoon", "puppet",
            "orchestra", "conductor", "traffic", "tangled", "maze", "bridge", "train",
            "engine", "aircraft", "airline", "assembly", "workshop", "stage", "crowd",
            "editorial illustration", "risograph", "collage", "photomontage", "satire",
        )
    )
    if prop_matches and not narrative_cues:
        violations.append({
            "rule": "C0-hide-the-text-fail",
            "hits": prop_matches[:5],
            "message": (
                "Fails the Hide-the-Text Test: relies on abstract floating/sculptural props without "
                "concrete actors, causal action, or recognizable visual storytelling."
            ),
        })

    if presentation_mode:
        dash_hits = _DASHBOARD_SLIDE_RE.findall(raw)
        if dash_hits:
            violations.append({
                "rule": "C0-anti-dashboard-slide",
                "hits": dash_hits[:5],
                "message": (
                    f"Keynote plan defaults to dashboard UI chrome ({', '.join(dash_hits[:3])}). "
                    "Replace UI card/widget boxes with unmistakable full-bleed visual storytelling."
                ),
            })

    ok = len(violations) == 0
    return {
        "ok": ok,
        "command": "concept-check",
        "verdict": "PASS_CONCEPT" if ok else "REJECT_GENERIC_PROP",
        "violation_count": len(violations),
        "violations": violations,
        "hide_the_text_checklist": [
            "Cover every word on screen: can a stranger still guess the exact idea in 2 seconds?",
            "Is there a concrete visual contrast, causal action, human scale, or conceptual wit — not a lone prop?",
            "Did you show 3–4 genuinely different visual worlds to the human BEFORE full production?",
            "Remember: green mechanical checks (dom-audit / pixel-audit ok: true) NEVER mean the art is interesting.",
        ],
    }


def pitch_visual_worlds(subject: str, *, count: int = 4) -> dict[str, Any]:
    """Generate 4 radically orthogonal Narrative Visual Worlds (zero beige-prop defaults) for pre-build human pin-up."""
    subj = (subject or "").strip()
    if not subj:
        raise ValueError("Subject must be non-empty.")
    n = max(2, min(len(NARRATIVE_VISUAL_WORLDS), int(count)))
    selected = [dict(w) for w in NARRATIVE_VISUAL_WORLDS[:n]]
    for w in selected:
        w["subject_hook"] = (
            f"Translate '{subj}' into {w['name']} ({w['medium']}): {w['hide_the_text_rule']}"
        )
    return {
        "ok": True,
        "command": "pitch-worlds",
        "subject": subj,
        "world_count": len(selected),
        "worlds": selected,
        "mandatory_workflow": (
            "Shoot 1 vivid proof plate per world (4 genuinely different visual idioms), "
            "inspect all 4 via view_file, run the Hide-the-Text Test, and pin up all 4 to the user BEFORE building the full deck or app."
        ),
    }

