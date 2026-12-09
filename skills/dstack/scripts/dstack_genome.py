#!/usr/bin/env python3
"""dstack v6.0.0 Visual Genome, Compatibility Graph, Attention Budget & Guided Micro-Evolution.

Decomposes visual design into 6 orthogonal atomic axes with explicit energy costs
under a balanced Attention/Entropy Budget (default B=3.0), compatibility & polar-tension
edges, compensated Tier 1 rule transgression (never Tier 0), and deterministic 3-fork
Guided Micro-Evolution (Exploit x Polar Crossbreed x Compensated Transgression).
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

DEFAULT_ATTENTION_BUDGET = 3.0
TRANSGRESSION_SURCHARGE = 0.20

# ---------------------------------------------------------------------------
# 1. Six-Gene Visual Genome Taxonomy
# ---------------------------------------------------------------------------

GENOME_AXES: dict[str, dict[str, dict[str, Any]]] = {
    "G": {
        "swiss-3col-margin": {
            "axis": "spatial_cage",
            "label": "Swiss 3-Column Structural Cage",
            "energy_cost": 0.30,
            "preset_hint": "chromatic-poster",
            "tags": ["grid", "structured", "strict"],
        },
        "full-bleed-axial": {
            "axis": "spatial_cage",
            "label": "Full-Bleed Axial Center",
            "energy_cost": 0.45,
            "preset_hint": "editorial",
            "tags": ["bleed", "editorial", "monumental"],
        },
        "void-80-20": {
            "axis": "spatial_cage",
            "label": "80/20 Negative-Space Void",
            "energy_cost": 0.25,
            "preset_hint": "minimal",
            "tags": ["calm", "negative-space", "minimal"],
        },
        "diptych-50-50": {
            "axis": "spatial_cage",
            "label": "50/50 Dual-Register Diptych",
            "energy_cost": 0.35,
            "preset_hint": "editorial",
            "tags": ["split", "editorial", "contrast"],
        },
        "axonometric-cutaway": {
            "axis": "spatial_cage",
            "label": "Layered Axonometric / Schematic Cutaway",
            "energy_cost": 0.55,
            "preset_hint": "dense-instrument",
            "tags": ["technical", "layered", "blueprint"],
        },
    },
    "T": {
        "tight-neogrotesk": {
            "axis": "typography",
            "label": "Single-Family Tight-Tracked Neo-Grotesk",
            "energy_cost": 0.30,
            "preset_hint": "chromatic-poster",
            "tags": ["swiss", "grotesk", "clean"],
        },
        "didone-14-1": {
            "axis": "typography",
            "label": "14:1 High-Contrast Didone Display Serif",
            "energy_cost": 0.45,
            "preset_hint": "editorial",
            "tags": ["editorial", "classical", "serif"],
        },
        "tabular-mono": {
            "axis": "typography",
            "label": "Precision Tabular Monospace Instrument",
            "energy_cost": 0.25,
            "preset_hint": "dense-instrument",
            "tags": ["technical", "mono", "instrument"],
        },
        "vertical-brutalist": {
            "axis": "typography",
            "label": "Vertical Brutalist Edge Stack",
            "energy_cost": 0.65,
            "preset_hint": "chromatic-poster",
            "tags": ["brutalist", "kinetic", "poster"],
        },
        "hand-brushed-counterpoint": {
            "axis": "typography",
            "label": "Organic Hand-Brushed Counterpoint",
            "energy_cost": 0.75,
            "preset_hint": "editorial",
            "tags": ["organic", "expressive", "calligraphic"],
        },
    },
    "C": {
        "achromatic-plus-1-accent": {
            "axis": "chromatic",
            "label": "Achromatic Ground + 1 Solitary Chroma Accent",
            "energy_cost": 0.30,
            "preset_hint": "editorial",
            "tags": ["restrained", "editorial", "high-contrast"],
        },
        "single-wedge-duotone": {
            "axis": "chromatic",
            "label": "Single-Wedge Electric Duotone (270°-330°)",
            "energy_cost": 0.55,
            "preset_hint": "chromatic-poster",
            "tags": ["electric", "single-wedge", "poster"],
        },
        "fixed-6-ink-algorithmic": {
            "axis": "chromatic",
            "label": "Fixed-6 Closed Algorithmic Palette",
            "energy_cost": 0.95,
            "preset_hint": "chromatic-poster",
            "tags": ["multi-ink", "algorithmic", "high-energy"],
        },
        "warm-platinum-mono": {
            "axis": "chromatic",
            "label": "Warm Platinum-Palladium Monochrome",
            "energy_cost": 0.25,
            "preset_hint": "minimal",
            "tags": ["archival", "calm", "monochrome"],
        },
        "semantic-3-role": {
            "axis": "chromatic",
            "label": "Clinical 3-Role Semantic Signal Encoding",
            "energy_cost": 0.35,
            "preset_hint": "dense-instrument",
            "tags": ["technical", "semantic", "data"],
        },
    },
    "S": {
        "cotton-rag-fiber": {
            "axis": "surface",
            "label": "Uncoated Warm Cotton Rag Paper Tooth",
            "energy_cost": 0.30,
            "preset_hint": "editorial",
            "tags": ["tactile", "archival", "paper"],
        },
        "risograph-fold-crease": {
            "axis": "surface",
            "label": "Risograph Ink Stipple + Wheatpaste Fold Crease",
            "energy_cost": 0.50,
            "preset_hint": "chromatic-poster",
            "tags": ["print", "riso", "tactile"],
        },
        "cmyk-4angle-halftone": {
            "axis": "surface",
            "label": "4-Angle Rosette CMYK Magazine Halftone",
            "energy_cost": 0.60,
            "preset_hint": "editorial",
            "tags": ["halftone", "print", "cmyk"],
        },
        "silver-gelatin-grain": {
            "axis": "surface",
            "label": "Ilford HP5 Silver-Gelatin Darkroom Grain",
            "energy_cost": 0.40,
            "preset_hint": "editorial",
            "tags": ["photo", "darkroom", "silver"],
        },
        "clinical-zero-grain": {
            "axis": "surface",
            "label": "Clinical Zero-Grain Vector Instrument Surface",
            "energy_cost": 0.20,
            "preset_hint": "dense-instrument",
            "tags": ["clinical", "vector", "instrument"],
        },
    },
    "O": {
        "z-sandwich-type-behind": {
            "axis": "hero_operator",
            "label": "5-Plane Z-Sandwich (Subject Occludes Display Type)",
            "energy_cost": 0.65,
            "preset_hint": "editorial",
            "tags": ["z-sandwich", "depth", "typography"],
        },
        "razor-slit-over-degraded": {
            "axis": "hero_operator",
            "label": "Tilted Razor-Sharp Photographic Slit Over Flood",
            "energy_cost": 0.80,
            "preset_hint": "chromatic-poster",
            "tags": ["slit", "sharp-vs-soft", "poster"],
        },
        "quantized-pixel-kinetic": {
            "axis": "hero_operator",
            "label": "Quantized Pixel Stairs + Kinetic Radial Type",
            "energy_cost": 0.85,
            "preset_hint": "chromatic-poster",
            "tags": ["pixel", "kinetic", "radical"],
        },
        "step-repeat-echo": {
            "axis": "hero_operator",
            "label": "Step-and-Repeat Motion Exposure Echo",
            "energy_cost": 0.75,
            "preset_hint": "chromatic-poster",
            "tags": ["echo", "lithography", "motion"],
        },
        "translucent-veil-refraction": {
            "axis": "hero_operator",
            "label": "Translucent Woven Silk/Organza Light Transmission",
            "energy_cost": 0.70,
            "preset_hint": "editorial",
            "tags": ["optical", "silk", "light"],
        },
        "interlaced-bezier-knot": {
            "axis": "hero_operator",
            "label": "Interlaced Algorithmic Over/Under Bezier Knot",
            "energy_cost": 0.75,
            "preset_hint": "chromatic-poster",
            "tags": ["algorithmic", "knot", "vector"],
        },
        "exploded-plane-cutaway": {
            "axis": "hero_operator",
            "label": "Orthogonal ELK/Cutaway Plane Architecture",
            "energy_cost": 0.60,
            "preset_hint": "dense-instrument",
            "tags": ["elk", "architecture", "cutaway"],
        },
        "contour-phase-terrain": {
            "axis": "hero_operator",
            "label": "Continuous d3-Contour Phase-Space Manifold Terrain",
            "energy_cost": 0.65,
            "preset_hint": "editorial",
            "tags": ["contour", "manifold", "terrain"],
        },
    },
    "X": {
        "rigid-cage-vs-wild-center": {
            "axis": "tension_law",
            "label": "Rigid Outer Grid Cage x Wild Center Experiment",
            "energy_cost": 0.40,
            "preset_hint": "chromatic-poster",
            "tags": ["polarity", "cage", "tension"],
        },
        "sharp-vs-destroyed": {
            "axis": "tension_law",
            "label": "Razor-Sharp Focus x Optically Degraded Field",
            "energy_cost": 0.55,
            "preset_hint": "chromatic-poster",
            "tags": ["optical", "contrast", "polarity"],
        },
        "flat-ink-vs-macro-photo": {
            "axis": "tension_law",
            "label": "100% Flat Screenprint Ink x Macro Realism",
            "energy_cost": 0.50,
            "preset_hint": "editorial",
            "tags": ["flat-vs-macro", "hybrid"],
        },
        "micro-vs-monumental-15-1": {
            "axis": "tension_law",
            "label": "Micro Telemetry x 15:1 Monumental Display Scale",
            "energy_cost": 0.45,
            "preset_hint": "dense-instrument",
            "tags": ["scale", "hierarchy"],
        },
        "silence-vs-voltage": {
            "axis": "tension_law",
            "label": "Calm Negative Void x Single High-Voltage Focal",
            "energy_cost": 0.45,
            "preset_hint": "editorial",
            "tags": ["silence", "minimal", "focal"],
        },
    },
}

# Canonical incompatible gene pairs (structural/material mud or era clash)
INCOMPATIBLE_PAIRS: tuple[tuple[str, str, str], ...] = (
    ("clinical-zero-grain", "risograph-fold-crease", "Cannot assert zero-grain clinical vector surface simultaneously with risograph fold creases."),
    ("clinical-zero-grain", "cmyk-4angle-halftone", "Cannot combine zero-grain vector clinical surface with coarse 4-angle CMYK halftone screens."),
    ("clinical-zero-grain", "silver-gelatin-grain", "Cannot mix clinical zero-grain vector finish with darkroom silver-gelatin film grain."),
    ("hand-brushed-counterpoint", "exploded-plane-cutaway", "Brush calligraphy conflicts with precision orthogonal engineering cutaways."),
    ("quantized-pixel-kinetic", "warm-platinum-mono", "Heavy coarse pixel stairs clash with delicate Japanese platinum-palladium quietude."),
    ("fixed-6-ink-algorithmic", "silver-gelatin-grain", "Closed 6-color ink system conflicts with monochrome silver-gelatin photo emulsion."),
)

# High-value polar collisions explicitly rewarded for crisp tension
POLAR_TENSIONS: tuple[tuple[str, str, str], ...] = (
    ("swiss-3col-margin", "razor-slit-over-degraded", "Rigid 3-column Swiss margin cages an exploded, high-contrast razor eye-slit."),
    ("swiss-3col-margin", "quantized-pixel-kinetic", "Mechanical typographic grid anchors kinetic spokes over stepped pixelation."),
    ("void-80-20", "cmyk-4angle-halftone", "Whisper-clean negative space intensifies dense 4-angle print rosettes."),
    ("didone-14-1", "contour-phase-terrain", "Classical editorial serif bridges mathematical phase-space isolines."),
    ("axonometric-cutaway", "micro-vs-monumental-15-1", "Macro typographic monument frames crisp sub-millimeter telemetry planes."),
)

REFERENCE_GENOMES: dict[str, dict[str, Any]] = {
    "braun-ulm-schematic": {
        "name": "Braun / Ulm Architectural Blueprint",
        "preset": "dense-instrument",
        "genes": {
            "G": "axonometric-cutaway",
            "T": "tabular-mono",
            "C": "semantic-3-role",
            "S": "clinical-zero-grain",
            "O": "exploded-plane-cutaway",
            "X": "micro-vs-monumental-15-1",
        },
        "transgression": None,
        "description": "Precision Swiss/Ulm orthogonal engineering schematic with zero decorative clutter.",
    },
    "oliver-hamrin-swiss-riso": {
        "name": "Neo-Swiss x Risograph Disruption",
        "preset": "chromatic-poster",
        "genes": {
            "G": "swiss-3col-margin",
            "T": "tight-neogrotesk",
            "C": "single-wedge-duotone",
            "S": "risograph-fold-crease",
            "O": "razor-slit-over-degraded",
            "X": "rigid-cage-vs-wild-center",
        },
        "transgression": None,
        "description": "Strict 3-col Neo-Grotesk outer cage locking electric 270°-330° ink flood & razor-sharp optical slit.",
    },
    "tufte-phase-terrain": {
        "name": "Phase-Space Manifold x Archival Halftone",
        "preset": "editorial",
        "genes": {
            "G": "void-80-20",
            "T": "didone-14-1",
            "C": "achromatic-plus-1-accent",
            "S": "cmyk-4angle-halftone",
            "O": "contour-phase-terrain",
            "X": "silence-vs-voltage",
        },
        "transgression": {
            "rule": "T1-calm-ground",
            "override_flag": "min_calm=0.32:continuous-phase-space-isoline-field",
            "compensation_note": "Maintains 0%-chroma paper margin & polylabel T0 headline pocket while contour isolines span 68% of canvas.",
        },
        "description": "Continuous d3-contour manifold field printed on archival paper with declared Tier 1 calm-ground override.",
    },
    "muse-editorial-veil": {
        "name": "MUSE Editorial Veil & Restraint",
        "preset": "editorial",
        "genes": {
            "G": "full-bleed-axial",
            "T": "didone-14-1",
            "C": "achromatic-plus-1-accent",
            "S": "silver-gelatin-grain",
            "O": "translucent-veil-refraction",
            "X": "silence-vs-voltage",
        },
        "transgression": None,
        "description": "Silver-gelatin architecture with a single translucent silk chroma transmitting Didone typography.",
    },
    "archival-cmyk-plate": {
        "name": "Archival Z-Sandwich x 4-Angle Halftone",
        "preset": "editorial",
        "genes": {
            "G": "void-80-20",
            "T": "didone-14-1",
            "C": "achromatic-plus-1-accent",
            "S": "cmyk-4angle-halftone",
            "O": "z-sandwich-type-behind",
            "X": "silence-vs-voltage",
        },
        "transgression": None,
        "description": "Monumental Didone masthead interleaved behind macro portrait silhouette in 4-angle CMYK halftone.",
    },
}

VALID_PRESETS = ("minimal", "editorial", "chromatic-poster", "dense-instrument")
OVERIDABLE_TIER1_RULES = ("T1-calm-ground", "T1-accent-share", "T1-bg-grain", "T1-hue-clusters", "T1-portfolio-de")


def list_atoms() -> dict[str, Any]:
    return {
        "ok": True,
        "command": "genome-list-atoms",
        "default_budget": DEFAULT_ATTENTION_BUDGET,
        "presets": list(VALID_PRESETS),
        "axes": GENOME_AXES,
        "incompatible_pairs": [
            {"a": a, "b": b, "reason": r} for a, b, r in INCOMPATIBLE_PAIRS
        ],
        "polar_tensions": [
            {"a": a, "b": b, "synergy": s} for a, b, s in POLAR_TENSIONS
        ],
        "reference_genomes": list(REFERENCE_GENOMES.keys()),
    }


def validate_genome(genome: dict[str, Any], *, budget: float = DEFAULT_ATTENTION_BUDGET) -> dict[str, Any]:
    """Validate 6-gene genome against compatibility graph, Tier 0 invariance, and Attention Budget."""
    errors: list[str] = []
    warnings: list[str] = []

    genes = genome.get("genes") or {}
    if not isinstance(genes, dict):
        return {"ok": False, "errors": ["Missing 'genes' dict."], "total_energy": 0.0}

    preset = str(genome.get("preset") or "editorial")
    if preset not in VALID_PRESETS:
        errors.append(f"Unknown preset '{preset}'; valid presets: {VALID_PRESETS}.")

    axis_energies: dict[str, float] = {}
    chosen_atoms: list[str] = []
    for axis_key in ("G", "T", "C", "S", "O", "X"):
        atom_id = genes.get(axis_key)
        axis_map = GENOME_AXES[axis_key]
        if not atom_id or atom_id not in axis_map:
            errors.append(f"Axis '{axis_key}' has unknown or missing atom '{atom_id}'.")
            continue
        atom = axis_map[atom_id]
        axis_energies[axis_key] = float(atom["energy_cost"])
        chosen_atoms.append(atom_id)

    # Compatibility graph check
    chosen_set = set(chosen_atoms)
    for a, b, reason in INCOMPATIBLE_PAIRS:
        if a in chosen_set and b in chosen_set:
            errors.append(f"Incompatible gene pair ({a} x {b}): {reason}")

    # Polar tension synergy tracking
    polar_hits = []
    for a, b, syn in POLAR_TENSIONS:
        if a in chosen_set and b in chosen_set:
            polar_hits.append({"pair": [a, b], "synergy": syn})

    # Tier 1 Compensated Transgression check (never Tier 0, at most 1 break)
    override_flags: list[str] = []
    transgression = genome.get("transgression")
    transgression_cost = 0.0
    if isinstance(transgression, list):
        errors.append("At most ONE Tier 1 transgression is allowed per genome (found list).")
    elif isinstance(transgression, dict) and transgression:
        rule = str(transgression.get("rule") or "")
        override_flag = str(transgression.get("override_flag") or "").strip()
        comp_note = str(transgression.get("compensation_note") or "").strip()
        if rule.upper().startswith("T0"):
            errors.append(f"Tier 0 rule '{rule}' cannot be transgressed (hard unbreakable physics).")
        elif rule not in OVERIDABLE_TIER1_RULES:
            errors.append(f"Transgression rule '{rule}' is not a valid overridable Tier 1 rule ({OVERIDABLE_TIER1_RULES}).")
        if not override_flag or "=" not in override_flag:
            errors.append("Transgression requires a machine-verifiable 'override_flag' like 'min_calm=0.32:reason'.")
        else:
            override_flags.append(override_flag)
        if len(comp_note) < 12:
            errors.append("Transgression requires a concrete 'compensation_note' explaining what orthogonal axes tighten to pay for it.")
        transgression_cost = TRANSGRESSION_SURCHARGE

    total_energy = round(sum(axis_energies.values()) + transgression_cost, 3)
    if total_energy > budget + 1e-9:
        errors.append(
            f"Attention/Entropy Budget exceeded: {total_energy:.2f} > B={budget:.2f}. "
            "Tighten 1-2 orthogonal axes (Cage, Type, Surface, or Chroma) before rendering."
        )

    if len(errors) == 0 and total_energy < 1.3:
        warnings.append("Low creative energy (< 1.3); composition risks feeling timid without a hero tension axis.")

    return {
        "ok": len(errors) == 0,
        "command": "genome-validate",
        "preset": preset,
        "budget": budget,
        "total_energy": total_energy,
        "headroom": round(budget - total_energy, 3),
        "axis_energies": axis_energies,
        "transgression_cost": transgression_cost,
        "override_flags": override_flags,
        "polar_tensions_hit": polar_hits,
        "errors": errors,
        "warnings": warnings,
    }


def spawn_three_forks(
    subject: str,
    *,
    mode: str = "md-visual",
    parent_genome: str | None = None,
    budget: float = DEFAULT_ATTENTION_BUDGET,
    seed: int = 2026,
) -> dict[str, Any]:
    """Generate 3 strictly orthogonal Balanced-Tension forks for Guided Micro-Evolution:
    Fork A (Exploit Elite), Fork B (Polar Crossbreed), Fork C (Compensated Tier 1 Transgression).
    """
    rng = random.Random(seed)
    if mode not in ("md-visual", "poster"):
        raise ValueError(f"Unsupported mode '{mode}'; choose 'md-visual' or 'poster'.")

    if mode == "md-visual":
        fork_a = dict(REFERENCE_GENOMES["braun-ulm-schematic"])
        fork_a["id"] = "fork_a_exploit"
        fork_a["lineage"] = "Exploit Elite (Braun/Ulm Schematic Architecture)"

        fork_b = dict(REFERENCE_GENOMES["oliver-hamrin-swiss-riso"])
        fork_b["id"] = "fork_b_crossbreed"
        fork_b["lineage"] = "Polar Crossbreed (Neo-Swiss 3-Col Cage x Risograph Razor-Slit Metaphor)"

        fork_c = dict(REFERENCE_GENOMES["tufte-phase-terrain"])
        fork_c["id"] = "fork_c_transgression"
        fork_c["lineage"] = "Compensated Tier 1 Transgression (d3-Contour Phase Terrain x 4-Angle CMYK Halftone)"
    else:
        # Poster creative mode with stochastic exploration within validated grammar
        parent_key = parent_genome if parent_genome in REFERENCE_GENOMES else "muse-editorial-veil"
        fork_a = dict(REFERENCE_GENOMES[parent_key])
        fork_a["id"] = "fork_a_exploit"
        fork_a["lineage"] = f"Exploit Elite ({fork_a['name']})"

        fork_b = dict(REFERENCE_GENOMES["oliver-hamrin-swiss-riso"])
        cross_ops = ["razor-slit-over-degraded", "quantized-pixel-kinetic", "step-repeat-echo"]
        fork_b["genes"] = dict(fork_b["genes"], O=rng.choice(cross_ops))
        fork_b["id"] = "fork_b_crossbreed"
        fork_b["lineage"] = "Polar Crossbreed (Neo-Swiss 3-Col x Electric Single-Wedge Operator)"

        fork_c = {
            "name": "Compensated High-Voltage CMYK Z-Sandwich",
            "id": "fork_c_transgression",
            "lineage": "Compensated Tier 1 Transgression (High-Chroma Field x 0%-Chroma Rag Void)",
            "preset": "chromatic-poster",
            "genes": {
                "G": "void-80-20",
                "T": "tight-neogrotesk",
                "C": "single-wedge-duotone",
                "S": "cmyk-4angle-halftone",
                "O": "z-sandwich-type-behind",
                "X": "silence-vs-voltage",
            },
            "transgression": {
                "rule": "T1-accent-share",
                "override_flag": "max_accent=0.42:single-wedge-voltage-flood",
                "compensation_note": "Caps palette to single hue cluster and enforces 80/20 void negative space for zero-scrim clarity.",
            },
            "description": "Breaks minimal accent ceiling via a single chromatic wedge paid for by 80/20 calm void.",
        }

    # Allow slight non-colliding seed perturbation only when extra headroom permits on poster mode
    forks = [fork_a, fork_b, fork_c]
    validated_forks = []
    for fk in forks:
        v = validate_genome(fk, budget=budget)
        if not v["ok"]:
            raise ValueError(f"Fork '{fk['id']}' failed genome validation: {v['errors']}")
        fk_out = dict(fk)
        fk_out["subject"] = subject
        fk_out["mode"] = mode
        fk_out["validation"] = v
        fk_out["jury_profile"] = {
            "preset": v["preset"],
            "hero_operator": fk["genes"]["O"],
            "has_transgression": bool(fk.get("transgression")),
            "override_flags": v["override_flags"],
        }
        validated_forks.append(fk_out)

    # Assert orthogonality: all 3 forks have distinct hero operators
    ops = [f["genes"]["O"] for f in validated_forks]
    if len(set(ops)) != 3:
        raise ValueError(f"Forks must span 3 distinct Hero Operators, got {ops}")

    return {
        "ok": True,
        "command": "genome-evolve",
        "subject": subject,
        "mode": mode,
        "seed": seed,
        "budget": budget,
        "fork_count": len(validated_forks),
        "forks": validated_forks,
    }
