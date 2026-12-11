"""collide: combine opposing aesthetic archetypes into direction cards."""

from __future__ import annotations

import json
import random
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from .ledger import ledger_stats

_COLLIDE_ARCHETYPES: tuple[dict[str, Any], ...] = (
    {
        "id": "z_sandwich_gel_dyad",
        "polarity": "dark",
        "preset": "chromatic-poster",
        "polar_tension": "Classical Hairline Didone × Dual-Gel Studio Flash",
        "surface_tension": "hyper-tactile-macro-on-jet-black",
        "z_depth": "3-plane-z-sandwich",
        "scale_polarity": "edge-bleed-monumental-15to1",
        "chromatic_mode": "jet-black #000000 + vermilion #FF4D1A + cobalt-rim #2A4BFF (diegetic light-to-type)",
        "type_temperament": "condensed high-contrast Didone serif bleeding off top edge + tiny right-margin micro-copy",
        "primary_skeleton": "A: Subject-Led Extreme Close-Up",
        "auxiliary_operator": "B: Type-Behind-Subject Z-Sandwich",
        "operators": ["z-sandwich", "dual-gel-dyad", "didone-bleed"],
    },
    {
        "id": "flat_disc_macro_break",
        "polarity": "dark",
        "preset": "chromatic-poster",
        "polar_tension": "100% Flat Screenprint Ink × Hyper-Real Macro Detail",
        "surface_tension": "flat-vector-disc-x-macro-photo",
        "z_depth": "graphic-disc-plane-break",
        "scale_polarity": "edge-bleed-monumental-15to1",
        "chromatic_mode": "matte black #070707 + flat crimson disc #C60A03 + electric yellow #F7F806",
        "type_temperament": "giant stacked bold condensed grotesque column on left + tiny wide-tracked white bottom-right label",
        "primary_skeleton": "D: Flat Geometric Disc Field",
        "auxiliary_operator": "A: Foreground Subject Breaking Disc Boundary",
        "operators": ["flat-disc-break", "chromatic-dyad", "grotesque-stack"],
    },
    {
        "id": "mist_void_whisper",
        "polarity": "light",
        "preset": "minimal",
        "polar_tension": "80% Calm Fog Void × Razor Vertical Vermilion Serif",
        "surface_tension": "cotton-rag-paper-x-atmospheric-mist",
        "z_depth": "2d-swiss-asymmetry",
        "scale_polarity": "whisper-void-80pct",
        "chromatic_mode": "pale mist rag #EAEAE6 (80% calm) + charcoal ink #1E1D1B + <2% vermilion #D83124",
        "type_temperament": "rotated 90deg clockwise vertical vermilion serif on upper left + thin vertical rule",
        "primary_skeleton": "C: Vast Negative-Space Horizon",
        "auxiliary_operator": "B: Vertical Rotated Masthead",
        "operators": ["mist-void", "vertical-didone", "micro-scale-figure"],
    },
    {
        "id": "brutalist_bw_acid_slice",
        "polarity": "dark",
        "preset": "chromatic-poster",
        "polar_tension": "Raw Monochrome Concrete × Acid-Lime Industrial Type",
        "surface_tension": "monochrome-grain-x-neon-ink",
        "z_depth": "edge-locked-type-slab",
        "scale_polarity": "extreme-macro-crop",
        "chromatic_mode": "high-contrast B&W #0A0A0A/#E6E6E6 + single acid-lime #C8FF1A slab",
        "type_temperament": "colossal vertical sans-serif cropping flush along right edge",
        "primary_skeleton": "B: Colossal Edge-Cropped Type",
        "auxiliary_operator": "C: Hard Architectural Shadow Crop",
        "operators": ["brutalist-bw", "acid-lime-type", "macro-architecture"],
    },
    {
        "id": "cyanotype_archival_plate",
        "polarity": "light",
        "preset": "editorial",
        "polar_tension": "19th-c Prussian Cyanotype × Swiss Typographic Precision",
        "surface_tension": "handmade-rag-paper-x-prussian-blueprint",
        "z_depth": "flat-museum-plate",
        "scale_polarity": "centered-specimen-margin",
        "chromatic_mode": "warm cotton rag #F3EFE6 + Prussian indigo #143B6B (monochrome tint)",
        "type_temperament": "crisp spaced uppercase sans-serif header + clean specimen plate number",
        "primary_skeleton": "D: Isolated Museum Specimen",
        "auxiliary_operator": "B: Archival Swiss Header",
        "operators": ["cyanotype-rag", "specimen-plate", "monochrome-indigo"],
    },
    {
        "id": "diagonal_razor_cut",
        "polarity": "dark",
        "preset": "editorial",
        "polar_tension": "Turbulent Organic Texture × Surgical White Diagonal Void",
        "surface_tension": "dynamic-photo-x-razor-vector-wedge",
        "z_depth": "diagonal-razor-slice",
        "scale_polarity": "full-bleed-vs-sliver",
        "chromatic_mode": "deep ocean teal #0B3C49 + pure paper white #F8F7F3 razor wedge + obsidian ink #111111",
        "type_temperament": "refined italic serif centered cleanly inside the diagonal white slice",
        "primary_skeleton": "C: Diagonal Kinetic Split",
        "auxiliary_operator": "D: Negative-Space Paper Wedge",
        "operators": ["diagonal-slice", "italic-wedge", "teal-white-cut"],
    },
    {
        "id": "torn_collage_vermilion_dot",
        "polarity": "light",
        "preset": "editorial",
        "polar_tension": "Torn Raw Kraft Paper × Geometric Constructivist Circle",
        "surface_tension": "ripped-kraft-x-archival-bw-photo",
        "z_depth": "layered-paper-tear",
        "scale_polarity": "collage-rift-reveal",
        "chromatic_mode": "warm kraft #D4BC9C + crisp B&W photo insert + single flat vermilion disc #E6391F",
        "type_temperament": "stacked heavy black grotesque letters anchored along the right kraft margin",
        "primary_skeleton": "D: Torn-Paper Reveal",
        "auxiliary_operator": "B: Stacked Grotesque Column",
        "operators": ["torn-kraft", "constructivist-dot", "bw-insert"],
    },
    {
        "id": "terracotta_horizon_slot",
        "polarity": "light",
        "preset": "editorial",
        "polar_tension": "Matte Earth-Pigment Monolith × Narrow Cinematic Letterbox",
        "surface_tension": "terracotta-fiber-paper-x-crisp-photo-slot",
        "z_depth": "recessed-letterbox-window",
        "scale_polarity": "narrow-horizon-strip",
        "chromatic_mode": "warm terracotta rag #B35838 + cream serif ink #F6EFE2 + muted photographic window",
        "type_temperament": "wide-tracked classical serif centered below the letterbox strip",
        "primary_skeleton": "C: Narrow Horizontal Aperture",
        "auxiliary_operator": "D: Monochromatic Pigment Frame",
        "operators": ["terracotta-rag", "letterbox-slot", "tracked-serif"],
    },
    {
        "id": "cobalt_amber_nocturne_box",
        "polarity": "dark",
        "preset": "chromatic-poster",
        "polar_tension": "Deep Klein Cobalt Field × Tiny Warm Incandescent Core",
        "surface_tension": "flat-cobalt-matte-x-luminous-core",
        "z_depth": "centered-floating-window",
        "scale_polarity": "vast-field-vs-jewel-center",
        "chromatic_mode": "deep Klein blue #12347A (75% field) + warm amber glow #FF9E1B center + crisp white #FFFFFF",
        "type_temperament": "wide-tracked geometric uppercase sans-serif floating cleanly above the center jewel frame",
        "primary_skeleton": "D: Jewel-in-Field Aperture",
        "auxiliary_operator": "C: Warm-vs-Cool Luminance Core",
        "operators": ["klein-field", "amber-jewel", "tracked-grotesque"],
    },
    {
        "id": "swiss_black_square_object",
        "polarity": "light",
        "preset": "minimal",
        "polar_tension": "Suprematist Black Square × Organic Tactile Silhouette",
        "surface_tension": "matte-ivory-paper-x-pure-ink-square",
        "z_depth": "foreground-overlap-on-geometry",
        "scale_polarity": "balanced-museum-asymmetry",
        "chromatic_mode": "warm ivory #F1ECE1 + pure matte black #111111 square + one natural material accent",
        "type_temperament": "clean classical serif anchored at bottom margin with wide negative space",
        "primary_skeleton": "D: Geometric Counter-Block",
        "auxiliary_operator": "A: Tactile Subject Crossing Block Edge",
        "operators": ["suprematist-square", "ivory-rag", "museum-serif"],
    },
    {
        "id": "nocturnal_crimson_beam",
        "polarity": "dark",
        "preset": "chromatic-poster",
        "polar_tension": "90% Pitch-Black Darkness × Single Horizontal Laser Beam",
        "surface_tension": "velvet-black-void-x-volumetric-light",
        "z_depth": "atmospheric-depth-fog",
        "scale_polarity": "whisper-void-80pct",
        "chromatic_mode": "obsidian #050506 (85%) + crimson volumetric beam #E51A2E + hairline silver #D8DCE0",
        "type_temperament": "ultra-thin wide-tracked silver sans-serif floating in the upper dark void",
        "primary_skeleton": "C: Chiaroscuro Light Axis",
        "auxiliary_operator": "B: Whisper Upper Credit Line",
        "operators": ["chiaroscuro-void", "crimson-beam", "silver-hairline"],
    },
    {
        "id": "klein_disc_acid_raptor",
        "polarity": "dark",
        "preset": "chromatic-poster",
        "polar_tension": "Matte Cobalt Disc × Acid-Lime Brutalist Stack",
        "surface_tension": "flat-vector-disc-x-macro-photo",
        "z_depth": "graphic-disc-plane-break",
        "scale_polarity": "edge-bleed-monumental-15to1",
        "chromatic_mode": "jet black #060607 + flat Klein blue disc #1246D6 + acid-lime #E6FF1A",
        "type_temperament": "giant stacked acid-lime grotesque column on left edge + crisp white tracked micro-label",
        "primary_skeleton": "D: Flat Geometric Disc Field",
        "auxiliary_operator": "B: Edge-Bleed Vertical Column",
        "operators": ["klein-disc", "acid-lime-stack", "flat-x-macro"],
    },
)


_WORLD_COLLIDE_ARCHETYPES: tuple[dict[str, Any], ...] = (
    {
        "id": "beadwork_industrial_plinth",
        "polarity": "light",
        "preset": "atelier-world",
        "polar_tension": "Artisan Glass Seed-Beadwork × Precision Industrial Machine",
        "surface_tension": "seed-beadwork-brass-x-sunlit-limewash",
        "z_depth": "plinth-side-profile-stage",
        "scale_polarity": "cropped-atelier-profile",
        "chromatic_mode": "sunlit dusty-blue limewash #9EA4AB + deep lapis #1A1F33 + coral cabochon #C94A29 + brushed brass",
        "type_temperament": "none (wordless plate)",
        "lighting_grammar": "hard 45-degree natural Mediterranean sunlight casting razor-sharp dark cast shadow",
        "camera_optics": "90mm macro lens at f/11 deep focus, subtle 35mm film grain, zero bokeh",
        "primary_skeleton": "D: Industrial Profile Grafted with Heritage Craft",
        "auxiliary_operator": "A: Coral Dial & Brass Accent Anchor",
        "operators": ["beadwork-graft", "hard-daylight", "plinth-profile"],
    },
    {
        "id": "burlwood_sculptural_still_life",
        "polarity": "dark",
        "preset": "atelier-world",
        "polar_tension": "Carved Burlwood Pedestal × Beaded Sunburst Geometry",
        "surface_tension": "gloss-walnut-burl-x-matte-mineral-wall",
        "z_depth": "layered-pedestal-still-life",
        "scale_polarity": "foreground-object-against-totem",
        "chromatic_mode": "slate Prussian plaster #536D89 + honey walnut burl #814020 + cobalt/coral radiating beadwork",
        "type_temperament": "none (wordless plate)",
        "lighting_grammar": "crisp directional side-sunlight raking across ribbed ceramic and burlwood grain",
        "camera_optics": "80mm medium-format still life at f/11, crisp shadow edge on textured plaster",
        "primary_skeleton": "A: Tabletop Object + Sculptural Background Totem",
        "auxiliary_operator": "D: Radial Sunburst Motif",
        "operators": ["burlwood-pedestal", "radial-inlay", "raking-sunlight"],
    },
    {
        "id": "flatlay_craft_grid_cobalt",
        "polarity": "dark",
        "preset": "atelier-world",
        "polar_tension": "Repeated Ornate Craft Vessels × Uniform Mineral Cobalt Field",
        "surface_tension": "all-over-floral-beadwork-x-matte-indigo-felt",
        "z_depth": "isometric-tabletop-grid",
        "scale_polarity": "multi-vessel-color-study",
        "chromatic_mode": "cobalt slate ground #395182 + brass finials + alternating crimson, moss, periwinkle & obsidian craft skins",
        "type_temperament": "none (wordless plate)",
        "lighting_grammar": "unapologetic high-angle direct noon sunlight throwing crisp parallel dark shadows",
        "camera_optics": "elevated 50mm three-quarter studio view at f/11 edge-to-edge sharpness",
        "primary_skeleton": "D: Isometric Multi-Colorway Grid",
        "auxiliary_operator": "C: Hard Parallel Cast Shadows",
        "operators": ["isometric-flatlay", "craft-colorway-study", "hard-cast-shadow"],
    },
    {
        "id": "canyon_plaster_modernist_rug",
        "polarity": "light",
        "preset": "atelier-world",
        "polar_tension": "Tubular Bauhaus Chrome × Carved Rock & Persian Kilim",
        "surface_tension": "polished-chrome-x-limewash-arch-x-woven-rug",
        "z_depth": "architectural-threshold-canyon",
        "scale_polarity": "human-scale-chair-in-geology",
        "chromatic_mode": "warm limestone plaster #A1A2A0 + denim upholstery #547690 + crimson/ochre woven Persian rug + clear sky",
        "type_temperament": "none (wordless plate)",
        "lighting_grammar": "hard overhead desert sun carving crisp shadows across white limewash wall and rock",
        "camera_optics": "50mm architectural side-profile at f/11, natural daylight exposure, 35mm film tooth",
        "primary_skeleton": "C: Geological Arch Framing Design Object",
        "auxiliary_operator": "A: Side-Profile Cantilever",
        "operators": ["canyon-arch", "bauhaus-vs-kilim", "desert-sun"],
    },
    {
        "id": "coastal_concrete_inlay_horizon",
        "polarity": "dark",
        "preset": "atelier-world",
        "polar_tension": "Fractured Aggregate Concrete × Gold & Cobalt Cloud Embroidery",
        "surface_tension": "raw-concrete-fracture-x-silk-cloud-mosaic",
        "z_depth": "ruin-monolith-over-horizon",
        "scale_polarity": "monumental-slab-over-low-bench",
        "chromatic_mode": "deep Mediterranean sea/sky #345171 + weathered travertine #908470 + lapis & cream cloud inlay + terracotta accent",
        "type_temperament": "none (wordless plate)",
        "lighting_grammar": "bright coastal daylight separating dark sea horizon from sunlit limestone pier",
        "camera_optics": "35mm architectural wide shot at f/11, sharp foreground concrete aggregate",
        "primary_skeleton": "C: Fractured Overhang + Low Horizon Anchored Bench",
        "auxiliary_operator": "D: Inlaid Cloud Pattern Over Ruin",
        "operators": ["concrete-ruin-inlay", "coastal-horizon", "low-bench-anchor"],
    },
    {
        "id": "plein_air_oil_anachronism",
        "polarity": "light",
        "preset": "atelier-world",
        "polar_tension": "19th-c Academic Plein-Air Oil Painting × Deadpan Modern Anachronism",
        "surface_tension": "visible-oil-brushwork-x-crisp-modern-silhouette",
        "z_depth": "alley-perspective-street-stage",
        "scale_polarity": "street-level-narrative-figure",
        "chromatic_mode": "sunlit Provençal limestone #CFBC94 + weathered sage shutters #857A4D + one burnt-orange focal accent",
        "type_temperament": "none (wordless plate)",
        "lighting_grammar": "late-afternoon Provençal street sun with warm limestone bounce light",
        "camera_optics": "authentic 19th-century oil-on-canvas pigment glaze and fine impasto brushwork, zero digital sheen",
        "primary_skeleton": "A: Full-Body Narrative Figure in Street Stage",
        "auxiliary_operator": "C: Recessed Background Window Observer",
        "operators": ["plein-air-oil", "deadpan-anachronism", "provencal-street"],
    },
    {
        "id": "matte_gouache_aerial_path",
        "polarity": "dark",
        "preset": "atelier-world",
        "polar_tension": "Dense Botanical Gouache Cliffs × Winding White Sand Ribbon + Tiny Figure",
        "surface_tension": "flat-matte-gouache-pigment-x-micro-foliage",
        "z_depth": "steep-aerial-canyon-corridor",
        "scale_polarity": "100to1-landscape-vs-solitary-walker",
        "chromatic_mode": "deep olive canopy #202710 + nocturnal Prussian surf #0D2235 + luminous chalk path + periwinkle blossoms",
        "type_temperament": "none (wordless plate)",
        "lighting_grammar": "flat luminous twilight pigment contrast separating white path from deep olive slopes",
        "camera_optics": "high-elevation illustrative bird's-eye view, opaque matte gouache brush tooth",
        "primary_skeleton": "C: S-Curve Negative Path + Solitary Scale Figure",
        "auxiliary_operator": "A: Framing Flowering Canopy",
        "operators": ["matte-gouache", "winding-path-void", "solitary-scale-figure"],
    },
    {
        "id": "telephoto_brutalist_crimson_monolith",
        "polarity": "dark",
        "preset": "atelier-world",
        "polar_tension": "Symmetrical Brutalist Concrete Lattice × Crimson Carpet + Solitary Figure",
        "surface_tension": "weathered-cast-concrete-x-deep-red-woven-runner",
        "z_depth": "orthographic-layered-facade",
        "scale_polarity": "100to1-megastructure-vs-single-person",
        "chromatic_mode": "weathered pale concrete #A09E99 + deep carmine-crimson #661610 + obsidian shadow voids #261714",
        "type_temperament": "none (wordless plate)",
        "lighting_grammar": "even architectural daylight revealing shadow depth inside recessed bays",
        "camera_optics": "300mm compressed telephoto deadpan front elevation at f/11, zero perspective distortion",
        "primary_skeleton": "C: Bilateral Symmetrical Grid + Dead-Center Figure",
        "auxiliary_operator": "D: Vertical Crimson Ribbon Axis",
        "operators": ["telephoto-elevation", "crimson-carpet-axis", "solitary-scale-figure"],
    },
    {
        "id": "hollow_megastructure_courtyard",
        "polarity": "light",
        "preset": "atelier-world",
        "polar_tension": "Sunlit Salmon-Pink Concrete Tower × Shadowed Emerald Courtyard + Tiny Figure",
        "surface_tension": "sun-bleached-painted-concrete-x-dark-turf-void",
        "z_depth": "carved-interior-crater",
        "scale_polarity": "100to1-carved-tower-vs-lone-athlete",
        "chromatic_mode": "pastel terracotta-pink tower #A66263 + deep shadow turf #0F230E + dark navy sea horizon #0E1427",
        "type_temperament": "none (wordless plate)",
        "lighting_grammar": "hard oblique high sun cutting clean diagonal shadow across carved interior basin",
        "camera_optics": "200mm elevated telephoto lens capturing crisp window details and dark ocean backdrop",
        "primary_skeleton": "C: Carved Crater Void + Single Center Figure",
        "auxiliary_operator": "D: Sea-to-Tower Layer Compression",
        "operators": ["carved-megastructure", "oblique-basin-shadow", "solitary-scale-figure"],
    },
    {
        "id": "minimal_sky_sculptural_silhouette",
        "polarity": "light",
        "preset": "atelier-world",
        "polar_tension": "70% Calm Cerulean Sky Void × Sculptural Lacquered Machine",
        "surface_tension": "gloss-patterned-enamel-x-raw-suede-x-matte-sky",
        "z_depth": "clean-silhouette-stage",
        "scale_polarity": "architectural-curve-in-open-sky",
        "chromatic_mode": "clear cerulean sky #7C9CBD + cobalt lacquer #1A212F + ivory porcelain + saddle suede #724026 + coral accent",
        "type_temperament": "none (wordless plate)",
        "lighting_grammar": "crisp side-raking natural sunlight catching specular brass highlights against matte sky",
        "camera_optics": "105mm editorial product portrait at f/11, razor-sharp silhouette, zero vignette",
        "primary_skeleton": "C: Negative Sky Void + C-Curve Silhouette",
        "auxiliary_operator": "A: Single Surreal Eye/Porcelain Detail",
        "operators": ["calm-sky-silhouette", "enamel-brass-craft", "hard-specular-sun"],
    },
)


_DEFAULT_COLLIDE_TITLES: tuple[str, ...] = (
    "PULSE",
    "APEX",
    "MIST",
    "FORM",
    "INDEX",
    "SLICE",
    "CRAFT",
    "DUSK",
    "CORE",
    "AXIS",
    "GLOW",
    "EDGE",
)


def collide_aesthetics(
    subject: str,
    *,
    n: int = 9,
    seed: int = 42,
    ledger_path: str | Path | None = None,
    titles: Sequence[str] | None = None,
    out_json: str | Path | None = None,
    mode: str = "poster",
    dna_path: str | Path | None = None,
) -> dict[str, Any]:
    """Generate N maximally distant polar-opposite combinatorial aesthetic recipes + 3x3 prompt."""
    clean_subject = subject.strip()
    if not clean_subject:
        raise ValueError("subject must be non-empty")
    if mode not in ("poster", "world"):
        raise ValueError(f"Unsupported collide mode '{mode}'; choose 'poster' or 'world'.")

    archetypes = _WORLD_COLLIDE_ARCHETYPES if mode == "world" else _COLLIDE_ARCHETYPES
    if n < 2 or n > len(archetypes):
        raise ValueError(f"n must be between 2 and {len(archetypes)} for mode='{mode}', got {n}")

    dna_obj: dict[str, Any] | None = None
    if dna_path is not None:
        dp = Path(dna_path)
        if not dp.is_file():
            raise FileNotFoundError(f"World DNA JSON not found: {dp}")
        dna_obj = json.loads(dp.read_text(encoding="utf-8"))

    used_ops: Counter[str] = Counter()
    if ledger_path is not None:
        lp = Path(ledger_path)
        if lp.is_file():
            stats = ledger_stats(lp)
            for op, cnt in stats["operator_counts"].items():
                used_ops[op.lower()] += cnt

    rng = random.Random(seed)
    pool = list(archetypes)
    rng.shuffle(pool)

    # Greedy max-diversity selection balancing light/dark polarity and penalizing ledger habits
    selected: list[dict[str, Any]] = []
    remaining = list(pool)
    light_cnt = 0
    dark_cnt = 0

    for _step in range(n):
        want_polarity = "dark" if dark_cnt <= light_cnt else "light"
        best_idx = 0
        best_score = -1e9
        for idx, cand in enumerate(remaining):
            score = 0.0
            # Strongly reward alternating polarity to guarantee >= 0.5 polarity spread
            if cand["polarity"] == want_polarity:
                score += 6.0
            # Reward orthogonal distance from already-selected archetypes
            for prev in selected:
                if cand["z_depth"] != prev["z_depth"]:
                    score += 1.5
                if cand["surface_tension"] != prev["surface_tension"]:
                    score += 1.5
                if cand["scale_polarity"] != prev["scale_polarity"]:
                    score += 1.2
                if cand["primary_skeleton"] != prev["primary_skeleton"]:
                    score += 2.0
            # Penalize operators overused in prior visual-ledger runs
            habit_pen = sum(used_ops.get(op.lower(), 0) for op in cand["operators"])
            score -= habit_pen * 2.5
            # Tiny deterministic jitter for seed exploration
            score += rng.random() * 0.15
            if score > best_score:
                best_score = score
                best_idx = idx
        picked = remaining.pop(best_idx)
        selected.append(picked)
        if picked["polarity"] == "light":
            light_cnt += 1
        else:
            dark_cnt += 1

    title_list = list(titles) if titles else list(_DEFAULT_COLLIDE_TITLES)
    cells: list[dict[str, Any]] = []
    dna_hexes = []
    dna_lighting = ""
    dna_anti_slop = ""
    if dna_obj:
        dna_hexes = list(dna_obj.get("dominant_hex_chord") or [])
        directives = dna_obj.get("prompt_directives") or {}
        dna_lighting = str(directives.get("lighting_directive") or "")
        dna_anti_slop = str(directives.get("anti_slop_block") or "")

    if mode == "world":
        prompt_lines: list[str] = [
            f'A clean 3:4 art-direction contact sheet showing a 3x3 grid of {n} distinct, tactile physical-world / fine-art studies for the subject "{clean_subject}", separated by thin crisp #FFFFFF gutters.',
            f'Under each rectangle, place ONLY a tiny centered index number "1" through "{n}".',
            "STRICT RULES: WORDLESS PLATES ONLY — ZERO text, ZERO headlines, ZERO watermarks, ZERO logos, ZERO softbox neon glow, ZERO artificial shallow bokeh. Every plate must obey authentic material craft, f/8-f/11 depth clarity, and directional light:",
        ]
        if dna_hexes:
            prompt_lines.append(
                f"DNA PIGMENT CHORD LOCK: Anchor every cell within {' · '.join(dna_hexes[:5])} (<= 2 high-chroma hue families)."
            )
        if dna_lighting:
            prompt_lines.append(f"DNA LIGHTING BASELINE: {dna_lighting}")
    else:
        prompt_lines = [
            f'A clean 3:4 editorial contact sheet showing a 3x3 grid of {n} radically distinct graphic cover concepts for the subject "{clean_subject}", separated by thin crisp white gutters on a pure #FFFFFF sheet.',
            f'Under each rectangle, place a small centered black sans-serif number "1" through "{n}" in reading order with identical font size and baseline alignment.',
            "STRICT RULES: Render ONLY the exact quoted 1-word title in each cell (ZERO extra unquoted micro-copy, ZERO Lorem Ipsum, ZERO tiny captions). Every cell MUST use its own distinct polarity, surface contrast, and layout skeleton:",
        ]

    for idx, arch in enumerate(selected, start=1):
        word = title_list[(idx - 1) % len(title_list)].strip().upper()
        cell_rec = {
            "cell": idx,
            "id": arch["id"],
            "title": None if mode == "world" else word,
            "polarity": arch["polarity"],
            "audit_preset": arch["preset"],
            "polar_tension": arch["polar_tension"],
            "primary_skeleton": arch["primary_skeleton"],
            "auxiliary_operator": arch["auxiliary_operator"],
            "surface_tension": arch["surface_tension"],
            "z_depth": arch["z_depth"],
            "scale_polarity": arch["scale_polarity"],
            "chromatic_mode": arch["chromatic_mode"],
            "type_temperament": arch["type_temperament"],
            "operators": list(arch["operators"]),
        }
        if mode == "world":
            cell_rec["lighting_grammar"] = arch["lighting_grammar"]
            cell_rec["camera_optics"] = arch["camera_optics"]
        cells.append(cell_rec)
        if mode == "world":
            prompt_lines.append(
                f'{idx}. Wordless study of "{clean_subject}" — {arch["chromatic_mode"]}; '
                f"framing: {arch['primary_skeleton']} + {arch['auxiliary_operator']} ({arch['z_depth']}); "
                f"light: {arch['lighting_grammar']}; optics: {arch['camera_optics']}."
            )
        else:
            prompt_lines.append(
                f'{idx}. Subject "{clean_subject}" in {arch["chromatic_mode"]}; '
                f"composition: {arch['primary_skeleton']} + {arch['auxiliary_operator']} ({arch['z_depth']}); "
                f'typography: {arch["type_temperament"]} reading EXACT word "{word}" only.'
            )

    if mode == "world":
        tail = "Museum monograph quality, crisp material grain, zero overlapping cells, clean white gutters, zero text inside frames."
        if dna_anti_slop:
            tail += f" {dna_anti_slop}"
        prompt_lines.append(tail)
    else:
        prompt_lines.append(
            "Museum graphic design anthology quality, zero overlapping cells, clean white gutters, razor-sharp letterforms."
        )

    pol_spread = round(min(light_cnt, dark_cnt) / (n / 2.0), 4)
    payload: dict[str, Any] = {
        "ok": True,
        "mode": mode,
        "subject": clean_subject,
        "seed": seed,
        "count": n,
        "dna_source": str(dna_path) if dna_path is not None else None,
        "polarity_balance": {"light": light_cnt, "dark": dark_cnt, "spread": pol_spread},
        "ledger_habits_avoided": dict(used_ops),
        "cells": cells,
        "contact_sheet_prompt": "\n".join(prompt_lines),
    }

    if out_json is not None:
        jp = Path(out_json)
        jp.parent.mkdir(parents=True, exist_ok=True)
        jp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        payload["out_json"] = str(jp)

    return payload
