#!/usr/bin/env python3
"""dstack v6.0.0 Visual Genome, Compatibility Graph, Attention Budget & Guided Micro-Evolution.

Decomposes visual design into 6 orthogonal atomic axes with explicit energy costs
under a balanced Attention/Entropy Budget (default B=3.0), compatibility & polar-tension
edges, compensated Tier 1 rule transgression (never Tier 0), and deterministic 3-fork
Guided Micro-Evolution (Exploit x Polar Crossbreed x Compensated Transgression).
"""

from __future__ import annotations

import random
import re
from typing import Any

DEFAULT_ATTENTION_BUDGET = 3.0
TRANSGRESSION_SURCHARGE = 0.20

# The geometry follows the operation being illustrated. Keep the surrounding
# typography and palette constant within a comparison.
_FIGURE_LAYOUTS = {
    "type-rhythm": ("swiss-3col-margin", 0.40, "Set the rhythm with spacing"),
    "frame-edge": ("full-bleed-axial", 0.35, "Crop on a defining contour"),
    "surface-light": ("void-80-20", 0.45, "Locate a surface detail by its light"),
    "locked-take": ("full-bleed-axial", 0.35, "Hold the viewpoint through the change"),
    "match-cut": ("diptych-50-50", 0.45, "Register the action across a cut"),
    "unit-to-whole": ("swiss-3col-margin", 0.45, "Group counted units into a whole"),
    "threshold-gap": ("full-bleed-axial", 0.35, "Measure the gap to a shared boundary"),
    "time-trace": ("full-bleed-axial", 0.55, "Trace a changing value on one clock"),
    "registered-difference": ("diptych-50-50", 0.35, "Compare aligned landmarks"),
    "change-one-input": ("full-bleed-axial", 0.50, "Overlay one controlled change"),
    "follow-the-mark": ("swiss-3col-margin", 0.45, "Follow a mark through the operation"),
    "detail-in-context": ("void-80-20", 0.40, "Enlarge a detail beside its source"),
}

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
        "record-row": {
            "axis": "spatial_cage",
            "label": "Record with adjacent evidence and controls",
            "energy_cost": 0.30,
            "preset_hint": "dense-instrument",
            "tags": ["record", "inline"],
        },
        "detail-pane": {
            "axis": "spatial_cage",
            "label": "Selected record and focused detail pane",
            "energy_cost": 0.35,
            "preset_hint": "dense-instrument",
            "tags": ["record", "detail"],
        },
        "plinth-profile-stage": {
            "axis": "spatial_cage",
            "label": "Architectural Side-Profile on Tactile Plinth",
            "energy_cost": 0.35,
            "preset_hint": "atelier-world",
            "tags": ["world", "plinth", "profile", "atelier"],
        },
        "telephoto-monolith-elevation": {
            "axis": "spatial_cage",
            "label": "Deadpan Telephoto Architectural Elevation",
            "energy_cost": 0.40,
            "preset_hint": "atelier-world",
            "tags": ["world", "architecture", "monolith", "symmetry"],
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
        "wordless-plate": {
            "axis": "typography",
            "label": "Wordless Plate (Zero Typography)",
            "energy_cost": 0.00,
            "preset_hint": "atelier-world",
            "tags": ["world", "wordless", "atelier", "pure-image"],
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
        "mineral-pigment-dyad": {
            "axis": "chromatic",
            "label": "Mineral Pigment Dyad (Lapis / Terracotta / Brass)",
            "energy_cost": 0.40,
            "preset_hint": "atelier-world",
            "tags": ["world", "mineral", "cobalt", "terracotta", "atelier"],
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
        "artisan-inlay-craft": {
            "axis": "surface",
            "label": "Seed-Beadwork, Silk Brocade & Cloisonne Inlay",
            "energy_cost": 0.65,
            "preset_hint": "atelier-world",
            "tags": ["world", "craft", "beadwork", "brocade", "atelier"],
        },
        "raw-mineral-limewash": {
            "axis": "surface",
            "label": "Sunlit Limewash Plaster, Travertine & Raw Concrete",
            "energy_cost": 0.35,
            "preset_hint": "atelier-world",
            "tags": ["world", "mineral", "limestone", "plaster", "atelier"],
        },
        "plein-air-oil-impasto": {
            "axis": "surface",
            "label": "19th-c Plein-Air Academic Oil Brushwork & Glaze",
            "energy_cost": 0.55,
            "preset_hint": "atelier-world",
            "tags": ["world", "oil", "painting", "atelier"],
        },
        "matte-gouache-tempera": {
            "axis": "surface",
            "label": "Flat Matte Gouache & Egg-Tempera Pigment Wash",
            "energy_cost": 0.50,
            "preset_hint": "atelier-world",
            "tags": ["world", "gouache", "illustration", "atelier"],
        },
        "35mm-hard-daylight": {
            "axis": "surface",
            "label": "Hard Direct Sunlight at f/8-f/11 with 35mm Grain",
            "energy_cost": 0.35,
            "preset_hint": "atelier-world",
            "tags": ["world", "daylight", "photography", "grain"],
        },
    },
    "O": {
        **{
            key: {"axis": "hero_operator", "label": label, "energy_cost": cost,
                  "preset_hint": "editorial", "tags": ["figure", key]}
            for key, (_, cost, label) in _FIGURE_LAYOUTS.items()
        },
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
        "inline-action": {
            "axis": "hero_operator",
            "label": "Act and recover in place",
            "energy_cost": 0.35,
            "preset_hint": "dense-instrument",
            "tags": ["action", "inline"],
        },
        "inspect-then-confirm": {
            "axis": "hero_operator",
            "label": "Inspect the proposed change before confirming",
            "energy_cost": 0.40,
            "preset_hint": "dense-instrument",
            "tags": ["inspect", "confirm"],
        },
        "contour-phase-terrain": {
            "axis": "hero_operator",
            "label": "Continuous d3-Contour Phase-Space Manifold Terrain",
            "energy_cost": 0.65,
            "preset_hint": "editorial",
            "tags": ["contour", "manifold", "terrain"],
        },
        "material-culture-graft": {
            "axis": "hero_operator",
            "label": "Artisan Folk Craft Grafted onto Modern Industrial Form",
            "energy_cost": 0.75,
            "preset_hint": "atelier-world",
            "tags": ["world", "craft", "graft", "industrial", "atelier"],
        },
        "deadpan-anachronism": {
            "axis": "hero_operator",
            "label": "Deadpan Historical/Modern Object Collision (Zero Caricature)",
            "energy_cost": 0.70,
            "preset_hint": "atelier-world",
            "tags": ["world", "anachronism", "narrative", "painting"],
        },
        "scale-figure-monolith": {
            "axis": "hero_operator",
            "label": "100:1 Monumental Mass Anchored by Solitary Tiny Figure",
            "energy_cost": 0.65,
            "preset_hint": "atelier-world",
            "tags": ["world", "scale", "monolith", "figure"],
        },
        "carved-geological-frame": {
            "axis": "hero_operator",
            "label": "Raw Rock / Brutalist Mass Framing Design Specimen",
            "energy_cost": 0.70,
            "preset_hint": "atelier-world",
            "tags": ["world", "geology", "canyon", "architecture"],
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
        "record-vs-change": {
            "axis": "tension_law",
            "label": "Emphasize the change against a stable record",
            "energy_cost": 0.35,
            "preset_hint": "dense-instrument",
            "tags": ["record", "change"],
        },
        "silence-vs-voltage": {
            "axis": "tension_law",
            "label": "Calm Negative Void x Single High-Voltage Focal",
            "energy_cost": 0.45,
            "preset_hint": "editorial",
            "tags": ["silence", "minimal", "focal"],
        },
        "craft-vs-industrial-form": {
            "axis": "tension_law",
            "label": "Ornamental Handcraft x Crisp Industrial Geometry",
            "energy_cost": 0.50,
            "preset_hint": "atelier-world",
            "tags": ["world", "craft", "industrial", "atelier"],
        },
        "historical-medium-vs-modern-subject": {
            "axis": "tension_law",
            "label": "Old-Master Medium Honesty x Contemporary Subject",
            "energy_cost": 0.55,
            "preset_hint": "atelier-world",
            "tags": ["world", "anachronism", "medium", "painting"],
        },
        "hard-sunlight-vs-matte-mineral": {
            "axis": "tension_law",
            "label": "Crisp Hard Sunlight Shadows x Matte Mineral Ground",
            "energy_cost": 0.40,
            "preset_hint": "atelier-world",
            "tags": ["world", "sunlight", "mineral", "shadows"],
        },
    },
}

# Canonical incompatible gene pairs (structural/material mud or era clash)
INCOMPATIBLE_PAIRS: tuple[tuple[str, str, str], ...] = (
    ("clinical-zero-grain", "risograph-fold-crease", "Cannot assert zero-grain clinical vector surface simultaneously with risograph fold creases."),
    ("clinical-zero-grain", "cmyk-4angle-halftone", "Cannot combine zero-grain vector clinical surface with coarse 4-angle CMYK halftone screens."),
    ("clinical-zero-grain", "silver-gelatin-grain", "Cannot mix clinical zero-grain vector finish with darkroom silver-gelatin film grain."),
    ("clinical-zero-grain", "artisan-inlay-craft", "Cannot assert zero-grain clinical vector surface simultaneously with tactile artisan inlay craft."),
    ("clinical-zero-grain", "material-culture-graft", "Cannot combine clinical zero-grain vector surface with tactile material-culture craft grafts."),
    ("clinical-zero-grain", "carved-geological-frame", "Cannot combine clinical zero-grain vector surface with raw geological framing."),
    ("clinical-zero-grain", "craft-vs-industrial-form", "Cannot combine clinical zero-grain vector surface with ornamental craft-vs-industrial tension."),
    ("clinical-zero-grain", "plein-air-oil-impasto", "Cannot combine clinical zero-grain vector surface with plein-air oil impasto brushwork."),
    ("clinical-zero-grain", "matte-gouache-tempera", "Cannot combine clinical zero-grain vector surface with matte gouache pigment wash."),
    ("wordless-plate", "z-sandwich-type-behind", "Wordless plates contain zero display typography to interleave behind foreground planes."),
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
    ("plinth-profile-stage", "material-culture-graft", "Minimalist plinth stage anchors dense heritage beadwork/inlay on industrial geometry."),
    ("plein-air-oil-impasto", "deadpan-anachronism", "Serious Old-Master plein-air brushwork sells deadpan modern anachronism without caricature."),
    ("telephoto-monolith-elevation", "scale-figure-monolith", "Telephoto architectural symmetry magnifies 100:1 scale contrast against a solitary human figure."),
    ("raw-mineral-limewash", "carved-geological-frame", "Sunlit mineral plaster bridges raw rock formations and sculptural furniture/design forms."),
)

# Bind a local task proof to its interaction, independent of board order or seed.
# Keep these layouts outside the ranked pool of illustration and poster styles.
_TASK_LAYOUTS = {"inline-action": "record-row", "inspect-then-confirm": "detail-pane"}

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
    "atelier-craft-graft": {
        "name": "Sunlit Atelier Craft-Graft Object Study",
        "preset": "atelier-world",
        "genes": {
            "G": "plinth-profile-stage",
            "T": "wordless-plate",
            "C": "mineral-pigment-dyad",
            "S": "artisan-inlay-craft",
            "O": "material-culture-graft",
            "X": "craft-vs-industrial-form",
        },
        "transgression": None,
        "description": "Seed-beadwork, cloisonne, or silk inlay grafted onto crisp modern hardware on honed plinth under hard sunlight.",
    },
    "monolith-scale-plate": {
        "name": "Telephoto Architectural Monolith x Scale Figure",
        "preset": "atelier-world",
        "genes": {
            "G": "telephoto-monolith-elevation",
            "T": "wordless-plate",
            "C": "achromatic-plus-1-accent",
            "S": "35mm-hard-daylight",
            "O": "scale-figure-monolith",
            "X": "hard-sunlight-vs-matte-mineral",
        },
        "transgression": None,
        "description": "Monumental telephoto elevation with hard directional daylight shadows anchored by a solitary human figure.",
    },
    "deadpan-anachronism-oil": {
        "name": "Old-Master Plein-Air Anachronism Plate",
        "preset": "atelier-world",
        "genes": {
            "G": "full-bleed-axial",
            "T": "wordless-plate",
            "C": "mineral-pigment-dyad",
            "S": "plein-air-oil-impasto",
            "O": "deadpan-anachronism",
            "X": "historical-medium-vs-modern-subject",
        },
        "transgression": None,
        "description": "19th-century academic plein-air oil brushwork treating a contemporary anachronistic subject with deadpan seriousness.",
    },
    "geological-atelier-frame": {
        "name": "Carved Geological Canyon x Modernist Specimen",
        "preset": "atelier-world",
        "genes": {
            "G": "void-80-20",
            "T": "wordless-plate",
            "C": "mineral-pigment-dyad",
            "S": "raw-mineral-limewash",
            "O": "carved-geological-frame",
            "X": "craft-vs-industrial-form",
        },
        "transgression": None,
        "description": "Raw rock and sunlit limewash masonry framing sculptural industrial design over textured woven craft.",
    },
}

VALID_PRESETS = ("minimal", "editorial", "chromatic-poster", "dense-instrument", "atelier-world")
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
        if not isinstance(atom_id, str) or atom_id not in axis_map:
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


def _genome_terms(text: str) -> set[str]:
    return set(re.findall(r"[a-z]{3,}", text.casefold())) - {"and", "the", "with", "from", "for", "into", "one", "single"}


def spawn_three_forks(
    subject: str,
    *,
    mode: str = "md-visual",
    parent_genome: str | None = None,
    budget: float = DEFAULT_ATTENTION_BUDGET,
    seed: int = 2026,
    directions: list[dict[str, Any]] | dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compile the brief's proof directions into validated working genomes."""
    import dstack_product

    if mode not in ("md-visual", "poster", "world"):
        raise ValueError(f"Unsupported mode '{mode}'; choose 'md-visual', 'poster', or 'world'.")
    if parent_genome and parent_genome not in REFERENCE_GENOMES:
        raise ValueError(f"Unknown parent genome '{parent_genome}'.")
    board = dstack_product.pitch_visual_worlds(subject, count=4 if directions is not None else 3, directions=directions)
    local_proofs = mode == "md-visual" and board["origin"] == "proof_assignments" and not board["reference"]
    task = board["surface_mode"] == "operate"
    layouts = _TASK_LAYOUTS if task else _FIGURE_LAYOUTS
    candidates = list(REFERENCE_GENOMES)
    random.Random(seed).shuffle(candidates)  # Tiebreak only when evidence ranks two baselines equally.
    validated_forks = []
    used_operators: set[str] = set()
    for index, direction in enumerate(board["worlds"]):
        interaction = direction.get("interaction")
        if "genes" in direction:
            genome = {k: direction[k] for k in ("genes", "preset", "transgression") if k in direction}
            lineage = "authored"
        elif local_proofs and not (index == 0 and parent_genome) and isinstance(interaction, str) and interaction in layouts:
            lineage = interaction
            genome = {
                "preset": "dense-instrument" if task else "editorial",
                "genes": {
                    "G": _TASK_LAYOUTS[interaction] if task else _FIGURE_LAYOUTS[interaction][0],
                    "O": interaction,
                    "X": "record-vs-change" if task else "silence-vs-voltage",
                    "T": "tabular-mono" if task else "tight-neogrotesk",
                    "C": "semantic-3-role" if task else "achromatic-plus-1-accent",
                    "S": "clinical-zero-grain",
                },
                "transgression": None,
                "description": GENOME_AXES["O"][interaction]["label"],
            }
        else:
            words = _genome_terms(" ".join(str(direction.get(k, "")) for k in ("name", "claim", "evidence", "proof", "medium")))
            cues = _genome_terms(direction.get("medium", ""))
            ranked = []
            for key in candidates:
                reference = REFERENCE_GENOMES[key]
                if mode == "md-visual" and reference["preset"] == "atelier-world":
                    continue
                if mode == "world" and reference["preset"] != "atelier-world":
                    continue
                operator = reference["genes"]["O"]
                if operator in used_operators and board["surface_mode"] != "operate":
                    continue
                if not validate_genome(reference, budget=budget)["ok"]:
                    continue
                atoms = [GENOME_AXES[axis][atom] for axis, atom in reference["genes"].items()]
                tags = {tag for atom in atoms for tag in atom["tags"]}
                corpus = _genome_terms(" ".join([key, reference["description"], *tags, *reference["genes"].values()]))
                score = len(words & corpus) + 2 * len(cues & corpus)
                if board["surface_mode"] == "operate" and reference["preset"] == "dense-instrument":
                    score += 4
                if mode == "poster" and "poster" in tags:
                    score += 1
                if mode == "world" and ("world" in tags or reference["preset"] == "atelier-world"):
                    score += 4
                ranked.append((score, key))
            if not ranked:
                raise ValueError(f"No distinct working genome fits direction '{direction['id']}' at budget {budget}.")
            lineage = parent_genome if index == 0 and parent_genome else max(ranked, key=lambda item: item[0])[1]
            genome = dict(REFERENCE_GENOMES[lineage])
        checked = validate_genome(genome, budget=budget)
        if not checked["ok"]:
            raise ValueError(f"Direction '{direction['id']}' failed genome validation: {checked['errors']}")
        used_operators.add(genome["genes"]["O"])
        validated_forks.append({
            **genome,
            "name": direction["name"],
            "id": direction["id"],
            "lineage": lineage,
            "direction": direction,
            "subject": subject,
            "mode": mode,
            "preset": checked["preset"],
            "validation": checked,
            "jury_profile": {
                "preset": checked["preset"],
                "hero_operator": genome["genes"]["O"],
                "has_transgression": bool(genome.get("transgression")),
                "override_flags": checked["override_flags"],
            },
        })

    return {
        "ok": True,
        "command": "genome-evolve",
        "origin": board["origin"],
        "reference": board["reference"],
        "surface_mode": board["surface_mode"],
        "subject": subject,
        "mode": mode,
        "seed": seed,
        "budget": budget,
        "fork_count": len(validated_forks),
        "forks": validated_forks,
    }
