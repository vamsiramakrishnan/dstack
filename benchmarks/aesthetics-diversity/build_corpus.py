#!/usr/bin/env python3
"""Generate the 100-style ground-truth labeled benchmark corpus for testing
Gemini Embedding 2 distance geometry and Gemini Decision 2 anti-slop diversity.

Composition (N = 100):
- 60 canonical high-craft styles across 10 orthogonal aesthetic families (6 per family)
- 20 diverse generic AI slop traps across 20 distinct topics/genres
- 12 paraphrased near-duplicate clones across 5 duplicate groups
-  8 high-craft subject-leakage traps (optically strong, non-portable literal scenes)
"""

from __future__ import annotations

import json
from pathlib import Path

OUT_JSON = Path(__file__).resolve().parents[2] / "skills/dstack/scripts/style_corpus_100.json"


def _entry(
    sid: str,
    title: str,
    family: str,
    label: str,
    medium: list[str],
    prompt_text: str,
    *,
    slots: dict | None = None,
    dup_group: str | None = None,
) -> dict:
    doc = {
        "id": sid,
        "title": title,
        "family": family,
        "label": label,
        "medium": medium,
        "prompt_text": prompt_text,
    }
    if slots:
        doc["slots"] = slots
    if dup_group:
        doc["dup_group"] = dup_group
    return doc


def build_corpus() -> list[dict]:
    items: list[dict] = []

    # =========================================================================
    # 1. 60 CANONICAL HIGH-CRAFT STYLES (10 families x 6 orthogonal mechanisms)
    # =========================================================================

    # --- Family 1: spatial_optical_type (6) ---
    items.extend([
        _entry(
            "spatial/anamorphic-perspective-type",
            "Anamorphic Perspective Typography Poster",
            "spatial_optical_type",
            "canonical",
            ["poster", "architectural-installation", "spatial-typography"],
            "Contemporary 9:16 perspective typography poster where a single geometric title occupies 35-55% of the frame "
            "and resolves only when viewpoint, light, or alignment hits one sweet spot. Break letterforms across physical "
            "architectural fins, cutouts, rotating panels, or cast shadows so the letters fragment from any other angle. "
            "Physically believable occlusion, restrained raw concrete/stone palette plus one strong accent color, optional "
            "small human figure for architectural scale, minimal secondary editorial colophon. Never render flat digital text overlays.",
            slots={"TITLE": ["OPEN", "ALIGN", "PHASE", "TURN"], "SPATIAL_SYSTEM": ["negative-space", "shadows", "rotating-panels", "angled-fins"], "REVEAL_MECHANISM": ["viewpoint", "light", "alignment", "rotation"]},
            dup_group="dup_anamorphic_type",
        ),
        _entry(
            "spatial/shadow-cast-sundial-lettering",
            "Raking-Sun Architectural Shadow Lettering",
            "spatial_optical_type",
            "canonical",
            ["architectural-installation", "poster", "photography"],
            "Minimalist sunlit courtyard surface where cantilevered matte-white steel baffles positioned off-axis cast crisp, "
            "high-contrast noon-hour shadows that spell a monumental geometric word across pale limestone pavers. Sharp solar "
            "penumbra falloff, hard 8:1 shadow-to-highlight contrast, quiet monochrome stone ground, zero painted ink on the floor; "
            "the typography exists purely through directional occlusion and geometry.",
            slots={"WORD": ["SOLSTICE", "MERIDIAN", "NOON"], "SOLAR_ANGLE_DEG": [28, 42, 55], "GROUND_MATERIAL": ["limestone", "plaster", "travertine"]},
        ),
        _entry(
            "spatial/reeded-glass-typographic-refraction",
            "Reeded Fluted Glass Typographic Refraction",
            "spatial_optical_type",
            "canonical",
            ["optical-glass", "editorial-cover", "3d-refraction"],
            "Monolithic vertical-ribbed reeded glass slab (IOR 1.52, semicircular flutes 14mm pitch) placed 40mm in front of "
            "a high-contrast grotesk headline printed on matte cotton rag. Each cylindrical flute horizontally compresses, "
            "offsets, and micro-disperses the strokes behind it with subtle chromatic edge aberration and faint specular ridge highlights. "
            "Orthographic studio framing, restrained alabaster-and-charcoal palette with one vermilion accent bar.",
            slots={"FLUTE_PITCH_MM": [8, 14, 22], "OFFSET_MM": [20, 40, 75], "BACKING_TONE": ["warm-rag", "obsidian-slate"]},
        ),
        _entry(
            "spatial/lenticular-moire-kinetic-wall",
            "Lenticular Moiré Interference Kinetic Poster",
            "spatial_optical_type",
            "canonical",
            ["optical-art", "print-installation", "kinetic-poster"],
            "Two-layer physical moiré exhibition poster pairing an opaque silkscreened base sheet of dense parallel hairline rules "
            "with a slightly offset transparent acetate grating suspended 6mm forward on brass standoffs. Interference bands emerge "
            "as bold vibrating typographic glyphs without solid fills. Crisp macro optical registration, warm off-white gallery wall, "
            "strict two-ink cobalt-and-black discipline, zero digital glow.",
            slots={"LINE_FREQ_LPI": [18, 28, 40], "ANGLE_OFFSET_DEG": [2.5, 5.0, 8.0]},
        ),
        _entry(
            "spatial/blind-deboss-cotton-monolith",
            "Deep Blind-Debossed Heavy Cotton Specimen",
            "spatial_optical_type",
            "canonical",
            ["letterpress", "tactile-typography", "monograph-cover"],
            "Uninked deep blind-deboss stamped at 1.4mm bite depth into 600gsm warm archival cotton board. Letterforms read "
            "exclusively through 12-degree grazing directional side light that illuminates the pressed bevel walls and casts crisp "
            "micro-shadows inside recessed counters. Visible deckle fibers, subtle pulp compression sheen inside stamped bowls, "
            "strictly zero pigment ink or foil—pure tonal paper topography.",
            slots={"PAPER_GSM": [450, 600, 900], "LIGHT_AZIMUTH_DEG": [10, 18, 25]},
        ),
        _entry(
            "spatial/caustic-lens-projected-stencil",
            "Acrylic Lens Caustic Light-Projected Glyph",
            "spatial_optical_type",
            "canonical",
            ["optical-physics", "sculpture", "darkroom-studio"],
            "CNC-milled clear optical acrylic slab sitting on dark matte basalt under a collimated single point-source tungsten "
            "beam. Surface height variations refract incoming light into razor-sharp luminous caustic arcs that converge into "
            "legible geometric lettering on the shadowed stone beside the block. Honest inverse-square light falloff, slight "
            "dust motes in the beam, zero artificial lens flares or post-processed neon glow.",
            slots={"SLAB_MATERIAL": ["optical-acrylic", "borosilicate-glass"], "SURFACE_SUBSTRATE": ["matte-basalt", "warm-concrete"]},
        ),
    ])

    # --- Family 2: printmaking_archival (6) ---
    items.extend([
        _entry(
            "print/edo-monochrome-woodblock",
            "Edo Period Sumi-Ink Woodblock Print",
            "printmaking_archival",
            "canonical",
            ["woodblock-print", "sumi-ink", "washi-paper"],
            "Hand-carved cherrywood key-block impression printed in matte carbon sumi ink onto warm fibrous kozo washi paper. "
            "Confident tapered calligraphic outlines, flat unshaded tonal planes, subtle baren burnishing rings in solid black "
            "areas, and generous asymmetrical negative margin reserving one side for vertical colophon seals. Zero photographic "
            "gradients, specular highlights, or digital anti-aliasing.",
            slots={"COMPOSITION_AXIS": ["asymmetrical-left", "diagonal-flow", "triptych-panel"], "INK_DENSITY": ["crisp-first-pull", "dry-worn-block"]},
        ),
        _entry(
            "print/two-ink-risograph-overprint",
            "Two-Ink Risograph Overprint Registration Trap",
            "printmaking_archival",
            "canonical",
            ["risograph", "editorial-print", "halftone"],
            "Soy-ink stencil duplicator print on uncoated 140gsm warm cream Munken paper limited strictly to two spot drums "
            "(Fluorescent Vermilion and Federal Blue) whose multiply overprint creates deep plum-black third tones. Intentional "
            "0.6mm drum misregistration along crisp geometric edges, coarse 65-LPI stochastic grain screens, visible paper tooth, "
            "no full-color CMYK blending or digital smooth shading.",
            slots={"INK_PAIR": ["vermilion-blue", "ochre-teal", "crimson-hunter"], "MISREG_MM": [0.4, 0.8, 1.2]},
            dup_group="dup_risograph",
        ),
        _entry(
            "print/copperplate-mezzotint-stipple",
            "18th-Century Copperplate Mezzotint & Stipple Engraving",
            "printmaking_archival",
            "canonical",
            ["intaglio-engraving", "archival-plate", "monochrome"],
            "Intaglio copperplate mezzotint pulled on dampened laid rag paper with visible embossed plate-mark border. Tonal values "
            "emerge strictly from rocked cross-hatch burrs burnished smooth for highlights, yielding velvety soot-black shadows "
            "transitioning into fine stippled midtones. Authentic paper chain-lines, subtle ink wiping tone (plate tone) across margins, "
            "zero digital vector smoothness.",
            slots={"TONE_KEY": ["velvet-chiaroscuro", "high-key-stipple"], "PLATE_BORDER": ["wide-rag-margin", "trimmed-folio"]},
        ),
        _entry(
            "print/cyanotype-botanical-photogram",
            "Sun-Exposed Iron-Salt Cyanotype Contact Print",
            "printmaking_archival",
            "canonical",
            ["cyanotype", "alternative-photography", "botanical-plate"],
            "Hand-sensitized ferric ammonium citrate emulsion brushed onto cold-press watercolor paper with rough brush-stroke "
            "coat edges extending beyond the image border. Direct UV contact exposure creates deep Prussian blue (#0D3B66) grounds "
            "with translucent chalk-white silhouettes where overlapping organic forms attenuate light. Subtle chemical wash mottling, "
            "paper deckle, and zero synthetic digital color grading.",
            slots={"TONING": ["prussian-untinted", "tannin-tea-toned"], "EDGE_COAT": ["expressive-brush-border", "masked-clean-frame"]},
        ),
        _entry(
            "print/wpa-flat-silkscreen-poster",
            "1930s WPA Flat-Color Civic Silkscreen Poster",
            "printmaking_archival",
            "canonical",
            ["silkscreen", "civic-poster", "mid-century-graphic"],
            "Bold mid-century hand-pulled silkscreen civic poster using 3 to 4 opaque flat matte gouache-like ink passes on cream "
            "poster board. Simplified geometric silhouettes with hard-edged cast shadows, stepped diagonal composition leading the eye "
            "to hand-lettered condensed gothic display headlines at top and bottom margins. Subtle squeegee tooth and chalky ink opacity; "
            "strictly no gradients, airbrushing, or 3D shading.",
            slots={"INK_COUNT": [3, 4], "PERSPECTIVE": ["low-angle-monumental", "isometric-simplified", "flat-profile"]},
        ),
        _entry(
            "print/woodtype-letterpress-broadside",
            "Split-Fountain Wood-Type Letterpress Broadside",
            "printmaking_archival",
            "canonical",
            ["letterpress", "typography-poster", "print-broadside"],
            "Heavy end-grain maple wood-type display blocks locked in a tight iron chase and printed on dampened newsprint-weight "
            "buff rag. Visible horizontal woodgrain texture and minor edge nicks inside monumental condensed letterforms, separated "
            "by solid brass rules and metal printer ornaments. Slight ink squash around character perimeters, crisp relief impression, "
            "disciplined two-ink palette of soot black and oxidized ochre.",
            slots={"TYPE_DENSITY": ["tight-stacked-playbill", "generous-manifesto"], "ORNAMENT": ["brass-rules-only", "printer-fists-and-stars"]},
        ),
    ])

    # --- Family 3: photographic_darkroom (6) ---
    items.extend([
        _entry(
            "photo/leica-500t-nocturnal-halation",
            "Leica M6 500T Pushed Nocturnal Print",
            "photographic_darkroom",
            "canonical",
            ["35mm-film", "darkroom-print", "nocturnal-photography"],
            "Leica M6 TTL with Summilux 50mm f/1.4 ASPH wide open on Kodak Vision3 500T pushed +1 stop in ECN-2 and optically "
            "printed onto Kodak 2383 curve. Lifted matte shadow floor (+4% toe), cool slate-cyan ambient darkness balanced against "
            "warm tungsten practicals with delicate red-amber halation around highlights above 90 IRE. Fine silver-halide grain, "
            "organic spherical edge falloff, zero digital HDR sharpening.",
            slots={"PRACTICAL_SOURCE": ["sodium-streetlamp", "tungsten-window", "neon-sign-practical"], "FOCUS_PLANE": ["shallow-f1.4", "zone-f4"]},
        ),
        _entry(
            "photo/hasselblad-portra-overexposed-cprint",
            "Hasselblad 6x6 Overexposed Portra Matte C-Print",
            "photographic_darkroom",
            "canonical",
            ["medium-format", "color-film", "editorial-photography"],
            "Hasselblad 500C/M 6x6 square medium-format camera with Carl Zeiss Planar 80mm f/2.8 shooting Kodak Portra 400 rated "
            "at EI 200 (+1 stop overexposed) for luminous pastel highlight rolloff. Optical darkroom C-print on Fujiflex matte rag, "
            "gentle highlight shoulder compression, warm ochre midtone separation, subtle -0.4 EV corner burning, honest unretouched "
            "surface texture, zero commercial studio sheen.",
            slots={"DAYLIGHT_QUALITY": ["overcast-diffused", "late-afternoon-raking"], "CROP": ["6x6-square", "4x5-editorial"]},
        ),
        _entry(
            "photo/wet-plate-collodion-ambrotype",
            "19th-Century Wet-Plate Collodion Glass Ambrotype",
            "photographic_darkroom",
            "canonical",
            ["wet-plate-collodion", "large-format", "alternative-process"],
            "8x10 brass Petzval lens wide open (razor-thin central sharpness dissolving into swirling peripheral bokeh) exposed "
            "onto hand-poured iodized collodion on blackened glass. UV/blue-only orthochromatic spectral response rendering warm reds "
            "dark and pale blues luminous silver. Hand-poured corner artifacts, subtle developer flow streaks, metallic pewter highlight "
            "sheen, authentic physical emulsion imperfections.",
            slots={"PLATE_BASE": ["blackened-glass-ambrotype", "japanned-tin-tintype"], "SWIRL_INTENSITY": ["subtle-center", "strong-petzval"]},
        ),
        _entry(
            "photo/infrared-aerochrome-false-color",
            "Kodak Aerochrome Color-Infrared Medium-Format Film",
            "photographic_darkroom",
            "canonical",
            ["infrared-film", "landscape-editorial", "analog-photography"],
            "Medium-format 6x7 SLR fitted with a deep yellow #12 Wratten filter shooting color-infrared emulsion sensitive to "
            "near-IR 700-900nm reflectance. Living chlorophyll foliage shifts into vivid carmine-crimson while clear skies plunge "
            "to dense Prussian cyan-black and inorganic stone/water remain cool silver-neutral. Crisp optical acutance, organic slide "
            "film grain, physically consistent IR reflectance rather than naive digital hue shifting.",
            slots={"FILTER": ["yellow-12-crimson", "orange-21-magenta"], "SKY_DENSITY": ["deep-cobalt", "overcast-silver"]},
        ),
        _entry(
            "photo/silver-gelatin-double-exposure",
            "In-Camera Silver-Gelatin Double Exposure",
            "photographic_darkroom",
            "canonical",
            ["black-and-white-film", "darkroom-print", "fine-art-photo"],
            "Two consecutive shutter exposures layered physically onto a single frame of Ilford HP5 Plus 400 film and printed on "
            "fiber-based baryta paper in selenium-toned silver gelatin. Deep shadow areas of Exposure 1 act as an additive darkroom "
            "canvas receiving highlights from Exposure 2 while bright zones resist further density—obeying true additive silver exposure "
            "physics rather than digital 50% opacity blending.",
            slots={"PAIRING_MODE": ["silhouette-plus-architecture", "profile-plus-foliage"], "TONING": ["neutral-baryta", "warm-selenium"]},
        ),
        _entry(
            "photo/pinhole-camera-obscura-vignette",
            "Zero-Lens Brass Pinhole Long-Exposure Negative",
            "photographic_darkroom",
            "canonical",
            ["pinhole-photography", "large-format", "experimental-analog"],
            "4x5 wooden pinhole camera with a laser-drilled 0.3mm brass aperture (f/200) exposed for 45 seconds onto fine-grain "
            "orthochromatic sheet film. Infinite front-to-back soft diffraction focus, natural cos^4 optical corner vignetting, "
            "zero rectilinear lens distortion, moving elements vaporized into translucent spectral traces while stationary architecture "
            "stays grounded and solid.",
            slots={"EXPOSURE_SEC": [15, 45, 180], "FILM_BORDER": ["full-sheet-notches", "clean-crop"]},
        ),
    ])

    # --- Family 4: architectural_technical (6) ---
    items.extend([
        _entry(
            "arch/orthographic-cutaway-section",
            "Architectural Orthographic Cross-Section Cutaway",
            "architectural_technical",
            "canonical",
            ["architectural-drawing", "technical-illustration", "orthographic"],
            "Strict zero-perspective orthographic section cutaway revealing interior load-bearing structure, mechanical channels, "
            "and spatial circulation simultaneously. Solid cut masonry/steel planes filled in dense poche charcoal ink (#1C2026) "
            "contrasted against crisp 0.25mm technical drafting lines and pale warm vellum wash (#F3EFE6). Numeric elevation ticks "
            "and restrained vermilion flow arrows along the margin; zero dramatic 3D perspective distortion.",
            slots={"POCHE_STYLE": ["solid-charcoal", "45deg-hatch"], "ANNOTATION_MODE": ["margin-callouts", "minimal-scale-bar"]},
            dup_group="dup_ortho_cutaway",
        ),
        _entry(
            "arch/ammonia-diazo-blueprint",
            "Mid-Century Ammonia Diazo Technical Blueprint",
            "architectural_technical",
            "canonical",
            ["blueprint", "technical-drafting", "engineering-sheet"],
            "Authentic iron-cyanide white-on-Prussian-blue (#0E3B7C) folded engineering sheet with crisp hairline technical pen "
            "drafting, orthographic multi-view projections, dimension extension lines, and a bottom-right title block stamped with "
            "revision date and scale ratio. Subtle horizontal fold creases, slight UV edge fading, uniform fine paper texture, "
            "strictly zero 3D glowing hologram lines or sci-fi neon blooms.",
            slots={"PROJECTION": ["third-angle-orthographic", "axonometric-assembly"], "CONDITION": ["crisp-archive", "folded-shop-floor"]},
        ),
        _entry(
            "arch/exploded-isometric-hardware",
            "Exploded Isometric Precision Hardware Manual",
            "architectural_technical",
            "canonical",
            ["isometric-diagram", "industrial-drafting", "technical-manual"],
            "30-degree true isometric exploded assembly diagram floating aligned components along crisp dashed centerlines over "
            "a quiet off-white drafting ground. Dual line-weight ink hierarchy (0.6mm outer silhouette contour, 0.18mm internal bevels "
            "and thread hatching) paired with restrained two-tone flat Pantone spot fills to separate moving linkages from static "
            "housing. Numbered leader circles outside the silhouette.",
            slots={"SHADING": ["pure-ink-linework", "two-spot-flat-tint"], "ALIGNMENT_AXIS": ["vertical-stack", "diagonal-chassis"]},
        ),
        _entry(
            "arch/cast-bronze-radial-relief",
            "Architectural Cast-Bronze Radial Bas-Relief Plate",
            "architectural_technical",
            "canonical",
            ["architectural-ornament", "sculptural-relief", "studio-documentation"],
            "Dead-front orthographic museum documentation of symmetrical cast-bronze architectural filigree and geometric structural "
            "relief centered on a quiet neutral matte-limestone backdrop. Soft diffuse top-left lighting carves shallow bas-relief "
            "undercuts without harsh black voids, showcasing dark oxidized verdigris patina, cold-cast micro-pitting, and razor-sharp "
            "symmetry along X and Y axes.",
            slots={"SYMMETRY": ["4-fold-cross", "8-fold-rosette"], "PATINA": ["oxidized-bronze", "matte-cast-iron"]},
        ),
        _entry(
            "arch/brutalist-concrete-elevation-study",
            "Board-Formed Brutalist Concrete Daylight Elevation",
            "architectural_technical",
            "canonical",
            ["architectural-photography", "monolith-elevation", "minimalism"],
            "Tilt-shift 24mm dead-parallel architectural elevation isolating rhythmic board-formed concrete cantilevers, deep "
            "recessed window reveals, and crisp diagonal afternoon shadow geometry against a pale overcast sky. Strict vertical "
            "parallelism (zero keystoning), honest wood-plank formwork grain and tie-rod cone holes, restrained neutral grey-ochre "
            "palette with one small architectural color marker.",
            slots={"LIGHTING": ["45deg-hard-sun", "flat-overcast-study"], "SCALE_CUE": ["single-figure-base", "uninhabited"]},
        ),
        _entry(
            "arch/bathymetric-contour-engraving",
            "Hachured Topographic & Bathymetric Contour Map",
            "architectural_technical",
            "canonical",
            ["cartography", "scientific-engraving", "map-plate"],
            "19th-century survey-grade topographic relief map rendered with tightly spaced elevation contour isolines, directional "
            "slope hachures, and delicate hand-tinted sepia/cerulean hypsometric wash on aged cotton rag. Crisp engraved italic "
            "hydrography lettering, neatline latitude/longitude border ticks, and an understated bar scale—strictly flat cartographic "
            "projection without synthetic 3D terrain bevels.",
            slots={"WATER_TINT": ["cerulean-wash", "monochrome-stipple"], "GRID_STYLE": ["graticule-hairlines", "margin-ticks-only"]},
        ),
    ])

    # --- Family 5: editorial_grid (6) ---
    items.extend([
        _entry(
            "editorial/swiss-international-modular-grid",
            "Swiss International Asymmetric Modular Grid Poster",
            "editorial_grid",
            "canonical",
            ["swiss-graphic-design", "poster", "typography"],
            "Disciplined 1960s Zurich International Typographic Style poster built on a visible mathematical 6x9 modular grid "
            "with flush-left ragged-right Akzidenz-Grotesk / Neue Haas Grotesk typography. Extreme scale contrast between one bold "
            "cropped structural headline and tight 9pt metadata columns anchored on hairline rules. Generous 45% quiet warm-paper "
            "negative space, maximum two flat spot inks plus black, zero decorative gradients or drop shadows.",
            slots={"GRID_RATIO": ["5:7-asymmetric", "6x9-modular"], "ACCENT_INK": ["signal-red", "cobalt-blue", "cadmium-yellow"]},
            dup_group="dup_swiss_grid",
        ),
        _entry(
            "editorial/optical-serif-scale-shock",
            "8:1 Optical Serif Scale-Shock Editorial Manifesto",
            "editorial_grid",
            "canonical",
            ["editorial-spread", "typography", "book-design"],
            "Uncluttered archival warm-paper editorial page anchored by an extreme 8:1 typographic scale contrast: a monumental "
            "high-contrast razor-serif display phrase bleeding close to the margins paired with tiny crisp monospace index captions "
            "and deliberate blank tension pauses (over 60% empty rag ground). Crisp ink-on-paper black (#161513), single oxidized "
            "vermilion rule accent, zero cards, pills, or bordered UI chrome.",
            slots={"SERIF_VOICE": ["didone-razor", "garamond-italic"], "TENSION_GROUND": ["warm-cotton-cream", "ink-obsidian"]},
        ),
        _entry(
            "editorial/kinetic-redacted-dossier",
            "Three-Track Investigative Redacted Archival Dossier",
            "editorial_grid",
            "canonical",
            ["investigative-journalism", "print-dossier", "graphic-design"],
            "Declassified archival newsprint dossier organized into three rigid vertical Swiss columns (marginalia index, primary "
            "typewritten/monospace evidence text, and cropped forensic photographic plate). Heavy carbon-black hand-drawn grease "
            "redaction bars obscure selected phrases while crimson wax-pencil annotations and rubber date stamps break the grid "
            "sparingly. Authentic matte newsprint fiber and faint halftone dot screening.",
            slots={"ANNOTATION_INK": ["crimson-grease", "cerulean-stamp"], "REDACTION_DENSITY": ["sparse-surgical", "heavy-classified"]},
        ),
        _entry(
            "editorial/microfiche-archival-index-card",
            "Library Microfiche & Punched-Card Specimen Layout",
            "editorial_grid",
            "canonical",
            ["archival-ephemera", "information-design", "editorial"],
            "Tactile mid-century cataloging index card on heavyweight pale buff manila stock ruled with faint pale-blue horizontal "
            "lines and a single double-red vertical margin rule. Crisp mechanical courier typewriter impressions with slight ribbon "
            "ink variation, punched alignment holes along the top header, and one tipped-in monochrome contact-sheet thumbnail held "
            "by archival corners. Pure functional information hierarchy.",
            slots={"CARD_STOCK": ["buff-manila", "pale-sage-ledger"], "MEDIA_INSET": ["contact-thumb", "diagram-stamp"]},
        ),
        _entry(
            "editorial/japanese-vertical-column-magazine",
            "Japanese Tategaki Asymmetric Art-Magazine Spread",
            "editorial_grid",
            "canonical",
            ["book-spread", "japanese-editorial", "print-design"],
            "Contemplative Japanese art-monograph double-page spread pairing one full-bleed quiet photographic plate on the recto "
            "with ultra-generous white coated matte paper on the verso carrying delicate vertical-reading (tategaki) Mincho serif "
            "columns, tiny horizontal English folio numbers, and a crisp hairline gutter rule. Unhurried spatial breathing room, "
            "subtle neutral stone-grey ink hierarchy, zero boxed pull-quotes.",
            slots={"PHOTO_PLACEMENT": ["recto-full-bleed", "inset-golden-ratio"], "PAPER_FINISH": ["uncoated-snow", "warm-takeo"]},
        ),
        _entry(
            "editorial/five-seven-book-marginalia",
            "Asymmetric 5:7 Scholarly Monograph Spread with Marginalia",
            "editorial_grid",
            "canonical",
            ["editorial-book", "academic-typography", "print-layout"],
            "Classical Tschichold-proportioned scholarly book spread dividing page width into a 7-unit main serif text column "
            "and a generous 5-unit outer margin carrying miniature numbered line-engraved figures, side-notes, and cross-reference "
            "tags aligned precisely to the main baseline grid. Warm eggshell rag paper, deep charcoal ink, subtle terracotta figure "
            "numerals, zero background boxes around callouts.",
            slots={"FIGURE_STYLE": ["ink-line-diagram", "botanical-etching"], "MARGIN_SIDE": ["outer-wide", "split-gutter"]},
        ),
    ])

    # --- Family 6: material_craft_3d (6) ---
    items.extend([
        _entry(
            "craft/cut-paper-shadowbox-diorama",
            "Multi-Plane Hand-Cut Paper Theatrical Shadow-Box",
            "material_craft_3d",
            "canonical",
            ["papercraft", "3d-diorama", "editorial-illustration"],
            "Five to seven recessed layers of matte 300gsm dyed cotton cardstock hand-cut with scalpel precision and separated "
            "by 8mm foamcore spacers inside a miniature stage proscenium. Soft angled overhead studio key light casts true crisp "
            "2-4mm physical drop shadows from each foreground cutout onto the textured paper layer behind it. Limited 3-tone matte "
            "pigment palette (terracotta, bone, deep slate), visible cut paper edge thickness, zero glossy plastic materials.",
            slots={"LAYER_COUNT": [5, 7], "PALETTE_CHORD": ["terracotta-bone-slate", "spruce-cream-ochre"]},
        ),
        _entry(
            "craft/kintsugi-ceramic-fresnel-seam",
            "Kintsugi Fractured Matte Ceramic & Gold Urushi Seam",
            "material_craft_3d",
            "canonical",
            ["ceramics", "macro-material", "studio-still-life"],
            "Macro tabletop study of dark unglazed matte stoneware fractured along organic tension lines and joined with raised "
            "urushi lacquer dusted in real 24k metallic gold powder. Soft studio RectAreaLight key catches narrow anisotropic "
            "Fresnel specular glints exclusively along the raised gold seams while the surrounding iron-rich clay absorbs light "
            "into velvety matte charcoal. High tactile micro-roughness contrast, zero synthetic CGI chrome.",
            slots={"CLAY_BODY": ["iron-black-stoneware", "raw-porcelain-bisque"], "SEAM_METAL": ["24k-gold", "oxidized-silver"]},
        ),
        _entry(
            "craft/sunlit-alabaster-tabletop-miniature",
            "Sunlit Alabaster Architectural Miniature Tabletop",
            "material_craft_3d",
            "canonical",
            ["architectural-model", "miniature-studio", "editorial-3d"],
            "Scale 1:100 architectural maquette crafted from matte basswood, milled plaster, and translucent frosted acrylic "
            "resting on a sunlit warm-alabaster studio table (#F2EDE4). Illuminated by large soft north-facing window boxes with "
            "gentle ambient-occlusion contact shadows where walls meet the base plinth. Shallow 90mm tilt-shift depth of field "
            "anchored on one focal courtyard; crisp craft joins, zero shiny toy plastic.",
            slots={"MODEL_MATERIALS": ["plaster-and-basswood", "cork-and-brass"], "LIGHT_DIRECTION": ["north-softbox", "low-morning-raking"]},
        ),
        _entry(
            "craft/jacquard-woven-tapestry-relief",
            "Macro Jacquard Woven Linen & Wool Tapestry Relief",
            "material_craft_3d",
            "canonical",
            ["textile-craft", "macro-surface", "material-design"],
            "Dead-straight orthographic macro photography of an intricate woven Jacquard textile where graphic geometry is formed "
            "solely by alternating warp-and-weft dyed wool and unbleached flax yarns. Every diagonal edge stair-steps honestly "
            "along the physical thread count, showing fuzzy natural wool fibers, woven selvedge edges, and grazing directional light "
            "micro-shadows across thread intersections. Strictly zero smooth digital painting over fabric.",
            slots={"WEAVE_DENSITY": ["coarse-tapestry", "fine-linen-damask"], "DYE_PALETTE": ["indigo-madder-ecru", "charcoal-ochre-bone"]},
        ),
        _entry(
            "craft/pressed-herbarium-specimen-sheet",
            "Archival Pressed Herbarium Specimen Mounted on Rag",
            "material_craft_3d",
            "canonical",
            ["natural-history", "archival-specimen", "flat-lay"],
            "19th-century museum herbarium folio sheet mounting desiccated botanical specimens flat onto heavy cream rag paper "
            "using narrow strips of translucent gummed linen tape. Delicate dried veining, muted sage-sepia chlorophyll decay, "
            "a tiny pinned paper seed envelope in the upper corner, and a crisp fountain-pen Latin accession label glued bottom-right. "
            "Flat copy-stand even illumination with tiny 1mm contact shadows beneath stems.",
            slots={"LABEL_STYLE": ["handwritten-iron-gall", "printed-museum-plate"], "SPECIMEN_SCALE": ["single-branch", "comparative-grid"]},
        ),
        _entry(
            "craft/acid-etched-patina-copper-plate",
            "Acid-Etched Verdigris & Brushed Copper Plaque",
            "material_craft_3d",
            "canonical",
            ["metalwork", "etched-plate", "surface-craft"],
            "Macro studio elevation of a thick architectural copper sheet chemically resist-etched so recessed channels oxidize "
            "into chalky turquoise-verdigris patina while raised flat plateaus retain fine hand-brushed satin metallic sheen. "
            "Directional side lighting highlights the 0.4mm etched step edges and brushed grain streaks; restrained natural metal "
            "spectrum with zero artificial neon saturation.",
            slots={"ETCH_DEPTH": ["fine-engraved", "deep-architectural"], "FINISH": ["satin-brushed", "aged-dark-bronze"]},
        ),
    ])

    # --- Family 7: cinematic_lighting (6) ---
    items.extend([
        _entry(
            "cinema/deakins-single-window-chiaroscuro",
            "Deakins Motivated Single-Window Naturalism",
            "cinematic_lighting",
            "canonical",
            ["cinematography", "film-still", "naturalistic-lighting"],
            "35mm eye-level widescreen film frame (32-40mm prime lens) lit strictly by a single motivated overcast window or "
            "practical source with a disciplined 6:1 negative-fill shadow ratio. Subtle airborne dust and mist catch directional "
            "backlight across a restrained architectural interior, preserving honest color temperature and deep velvety shadow "
            "detail without unmotivated rim lights or blockbuster teal-orange LUT grading.",
            slots={"KEY_RATIO": ["4:1-soft", "8:1-high-contrast"], "ATMOSPHERE": ["dry-dust-motes", "cool-morning-mist"]},
            dup_group="dup_deakins_light",
        ),
        _entry(
            "cinema/doyle-rain-glass-step-print",
            "Doyle Slow-Shutter Rain-Glass Refraction Frame",
            "cinematic_lighting",
            "canonical",
            ["35mm-cinema", "step-printing", "atmospheric-frame"],
            "Anamorphic 35mm nocturnal frame shot through rain-streaked architectural glass and foreground door mullions at "
            "slow 1/8s shutter speed producing poetic kinetic smear on moving highlights while stationary framing stays tactile. "
            "Deep tungsten sodium-amber practicals split against wet emerald-jade shadow corridors, subtle optical halation "
            "and pushed film grain, zero clean digital motion blur.",
            slots={"FOREGROUND_FILTER": ["rain-streaked-window", "frosted-glass-mullion"], "SHUTTER_SMEAR": ["subtle-1/15s", "expressive-1/6s"]},
        ),
        _entry(
            "cinema/yeoman-planimetric-elevation",
            "Yeoman Locked 90-Degree Planimetric Staging",
            "cinematic_lighting",
            "canonical",
            ["planimetric-cinema", "anamorphic-35mm", "production-design"],
            "Locked-off tripod 90-degree front-on planimetric elevation aligned dead-parallel to the background wall with exact "
            "bilateral symmetry and center-weighted framing. Shot on 40mm anamorphic prime with deliberate storybook production-design "
            "color chords (dusty rose, faded mustard, slate blue) lit by warm overhead practical tungsten and soft bounce fill. "
            "Zero handheld wobble, Dutch tilt, or chaotic depth clutter.",
            slots={"PALETTE_CHORD": ["mustard-slate-rose", "sage-ochre-cream"], "SYMMETRY_BREAK": ["strict-mirror", "single-off-center-prop"]},
        ),
        _entry(
            "cinema/hoytema-65mm-macro-tactile",
            "Hoytema 65mm Large-Format Macro Surface Study",
            "cinematic_lighting",
            "canonical",
            ["65mm-imax", "macro-cinematography", "tactile-film"],
            "65mm large-format motion picture frame with razor-thin macro depth of field isolating tactile micro-surfaces "
            "(machined steel grain, amber liquid meniscus, woven paper fibers, suspended dust) under dead-calm tripod framing. "
            "Natural photochemical silver density, authentic lens breathing at focus edges, restrained earthy analog color palette, "
            "zero synthetic CGI gloss or digital sharpening halos.",
            slots={"FOCUS_SLICE": ["razor-2mm", "medium-15mm"], "LIGHT_TEMP": ["3200K-tungsten", "5600K-overcast"]},
        ),
        _entry(
            "cinema/sodium-amber-emerald-nocturne",
            "Sodium-Vapor Amber vs Deep Emerald Corridor Nocturne",
            "cinematic_lighting",
            "canonical",
            ["nocturnal-cinema", "color-split-lighting", "35mm-print"],
            "Atmospheric nocturnal interior framed in 2.39:1 scope where a single overhead sodium-vapor fixture casts warm "
            "amber-ochre pools across wet tiled surfaces while adjacent receding passageways drop into deep photochemical "
            "emerald-black shadow floors. Subtle 1/8 Black Pro-Mist highlight bloom, authentic 35mm Kodak 2383 print contrast, "
            "strictly zero purple/cyan cyberpunk neon clichés.",
            slots={"FLOOR_REFLECTIVITY": ["damp-terrazzo", "matte-linoleum"], "MIST_DIFFUSION": ["clean-glass", "1/8-promist"]},
        ),
        _entry(
            "cinema/lubezki-wide-golden-backlit-drift",
            "Lubezki 21mm Close-Focus Golden-Hour Backlight",
            "cinematic_lighting",
            "canonical",
            ["wide-angle-cinema", "natural-light", "silhouette-framing"],
            "Close-focus 21mm wide prime lens placed near foreground architecture looking slightly upward into low natural "
            "golden-hour or blue-hour horizon backlight. Crisp dark foreground silhouettes frame sweeping natural sky gradients, "
            "honest uncoated-glass organic veil flare without artificial rainbow hexagons, and continuous fluid spatial depth "
            "from 30cm foreground to infinite horizon.",
            slots={"HOUR": ["low-golden-backlight", "deep-blue-twilight"], "LENS_FLARE": ["subtle-veil", "clean-matte-box"]},
        ),
    ])

    # --- Family 8: scientific_cartographic (6) ---
    items.extend([
        _entry(
            "sci/schlieren-optical-airflow",
            "Mirror-Schlieren Refractive Airflow Visualization",
            "scientific_cartographic",
            "canonical",
            ["scientific-photography", "optical-physics", "laboratory-plate"],
            "High-speed monochrome optical Schlieren laboratory photograph captured through parabolic mirrors and a razor "
            "knife-edge cutoff, rendering invisible thermal plumes and supersonic density gradients as luminous silver-and-charcoal "
            "wisps framed inside a crisp circular optical mirror aperture on deep matte black. Authentic scientific instrument "
            "aesthetic with subtle optical edge diffraction and zero artistic smoke brushes.",
            slots={"APERTURE_FRAME": ["full-circular-mirror", "cropped-field"], "SPECTRUM": ["monochrome-silver", "rainbow-knife-edge"]},
        ),
        _entry(
            "sci/bayer-ordered-dither-herbarium",
            "WebGL 8x8 Ordered Bayer Dither Specimen Plate",
            "scientific_cartographic",
            "canonical",
            ["ordered-dither", "computational-print", "editorial-diagram"],
            "High-precision 8x8 Bayer ordered-dithering halftone aesthetic rendering tonal botanical or mechanical specimens strictly "
            "in two indexed inks (deep spruce #213A2C ground, bone #EEF2E6 highlight, plus surgical chartreuse #DCFA68 1px Ulm "
            "drafting callout hairlines). Crisp pixel-snapped matrix geometry with zero smooth anti-aliased gradients or blurry bloom.",
            slots={"MATRIX_SIZE": ["4x4-coarse", "8x8-fine"], "PALETTE": ["spruce-bone-lime", "obsidian-chalk-amber"]},
        ),
        _entry(
            "sci/thermal-flir-radiometry-plate",
            "Calibrated Ironbow Thermal Radiometry Scientific Plate",
            "scientific_cartographic",
            "canonical",
            ["thermal-imaging", "scientific-visualization", "radiometry"],
            "Authentic long-wave infrared thermal radiometry frame mapped strictly onto a scientific ironbow false-color ramp "
            "(deep indigo cold floor -> violet -> burnt crimson -> incandescent straw-white hot core) with a thin calibrated "
            "temperature scale bar and crisp monospace Celsius reticle ticks in one margin. Physically coherent heat dissipation "
            "gradients rather than arbitrary rainbow gradients.",
            slots={"COLORMAP": ["ironbow", "magma-scientific"], "RETICLE": ["minimal-scale-bar", "crosshair-spot-temp"]},
        ),
        _entry(
            "sci/geological-stratigraphy-section",
            "19th-Century Chromolithograph Geological Cross-Section",
            "scientific_cartographic",
            "canonical",
            ["scientific-illustration", "chromolithograph", "geology-plate"],
            "Wide horizontal geological survey cross-section printed in muted mineral chromolithograph inks (ochre sandstone, "
            "slate shale, pale chalk, iron-oxide fault seams) using standardized USGS-style sedimentary stipple, brick, and "
            "cross-hatch lithology fills. Numbered stratum key along the bottom border on aged cotton folio paper, crisp black "
            "ink fault displacements, zero modern glossy 3D extrusion.",
            slots={"FAULT_COMPLEXITY": ["gentle-anticline", "thrust-fault-fold"], "KEY_LAYOUT": ["bottom-legend-strip", "right-column-index"]},
        ),
        _entry(
            "sci/oscilloscope-phosphor-lissajous",
            "Analog CRT Phosphor Oscilloscope Vector Trace",
            "scientific_cartographic",
            "canonical",
            ["analog-instrument", "vector-graphics", "scientific-optics"],
            "Long-exposure macro photograph of a vintage Tektronix P31 green or P11 blue-white phosphor cathode-ray oscilloscope "
            "screen displaying pure mathematical Lissajous or harmonic phase curves. Crisp physical etched glass graticule grid "
            "illuminated softly from the bezel edge, genuine beam intensity modulation (brighter at slow inflection peaks, thinner "
            "on fast sweeps), curved glass reflection, zero cheap neon-vector clichés.",
            slots={"PHOSPHOR": ["P31-emerald", "P11-ice-blue", "P7-amber-decay"], "GRATICULE": ["etched-cm-grid", "polar-radar"]},
        ),
        _entry(
            "sci/sem-micrograph-false-tint",
            "Scanning Electron Micrograph High-Depth Topography",
            "scientific_cartographic",
            "canonical",
            ["electron-microscopy", "macro-science", "monochrome-texture"],
            "Secondary-electron scanning micrograph showcasing immense microscopic depth of field and dramatic bright rim-edge "
            "electron emission along fractured crystalline, fibrous, or biological microstructures. Pure high-contrast silver-grey "
            "tonality (or single restrained archival sepia/cobalt duotone) with a crisp 10-micron calibration scale bar tucked in "
            "the lower corner; physically authentic topography without fantasy glow.",
            slots={"TONE": ["pure-silver-sem", "cobalt-duotone"], "SCALE_BAR": ["10um", "100um", "1mm"]},
        ),
    ])

    # --- Family 9: packaging_industrial (6) ---
    items.extend([
        _entry(
            "pkg/dieter-rams-braun-instrument",
            "Ulm / Braun Matte Bead-Blasted Industrial Instrument",
            "packaging_industrial",
            "canonical",
            ["industrial-design", "product-photography", "functionalism"],
            "Orthographic tabletop studio photograph of functionalist consumer hardware machined from matte bead-blasted light "
            "warm-grey aluminum (#D8D4CC) and matte charcoal ABS with flush circular speaker perforations, crisp micro-silkscreened "
            "Akzidenz-Grotesk legends, and exactly one small signal-orange (#D94E1F) functional power switch. Soft north-window "
            "cyclorama lighting, zero dramatic rim gloss or mirror floor reflections.",
            slots={"HOUSING_TONE": ["warm-light-grey", "matte-charcoal"], "ACCENT_CONTROL": ["signal-orange-dot", "forest-green-slider"]},
        ),
        _entry(
            "pkg/japanese-apothecary-amber-grid",
            "Japanese Apothecary Amber-Glass & Uncoated Paper Grid",
            "packaging_industrial",
            "canonical",
            ["packaging-design", "editorial-still-life", "typography"],
            "Quiet studio still life of heavy dark-amber apothecary glass vessels wrapped in textured uncoated off-white cotton "
            "labels organized with tight hairline rules, tabular batch numbers, and restrained serif/monospace bilingual hierarchy. "
            "Soft raking morning sunlight casts warm translucent honey caustics through the bottle glass onto a raw pale-limestone "
            "plinth. Zero gold-foil luxury clichés or studio splash effects.",
            slots={"GLASS_TINT": ["apothecary-amber", "cobalt-pharmacy"], "SURFACE": ["pale-limestone", "unfinished-hinoki-wood"]},
        ),
        _entry(
            "pkg/corrugated-kraft-stencil-crate",
            "Unbleached Kraft Corrugated Industrial Stencil System",
            "packaging_industrial",
            "canonical",
            ["industrial-packaging", "stencil-typography", "tactile-print"],
            "Raw unbleached ribbed kraft corrugated cardboard box printed in single-pass dense matte black rubber-plate ink with "
            "bold geometric handling pictograms, heavy stencil serial codes, and crisp alignment crop marks. Honest fibrous paper "
            "fluting visible through ink coverage, brown gummed paper tape sealing seams, flat utilitarian overhead studio light.",
            slots={"INK_COLOR": ["carbon-black", "signal-red-and-black"], "TAPE": ["kraft-gummed", "reinforced-fiber-tape"]},
        ),
        _entry(
            "pkg/enamel-metro-wayfinding-plaque",
            "Vitreous Enamel Subway Wayfinding Signplate",
            "packaging_industrial",
            "canonical",
            ["wayfinding", "environmental-graphics", "architectural-signage"],
            "Dead-on architectural study of a stamped steel vitreous-enamel transit wayfinding sign with gently beveled flange edges, "
            "four brass corner mounting grommets, and high-contrast geometric grotesque numerals baked into deep ultramarine or "
            "cream porcelain enamel. Subtle specular orange-peel glaze undulation and minor weathered edge patina under honest station "
            "fluorescent light.",
            slots={"ENAMEL_GROUND": ["deep-cobalt", "porcelain-cream", "british-racing-green"], "WEAR": ["mint-factory", "subtle-edge-chip"]},
        ),
        _entry(
            "pkg/industrial-knolling-calibration-flatlay",
            "90-Degree Orthogonal Knolling Calibration Flat-Lay",
            "packaging_industrial",
            "canonical",
            ["flat-lay", "editorial-photography", "industrial-catalog"],
            "Strict 90-degree overhead studio photograph arranging disassembled mechanical components, brass fasteners, and calibrated "
            "gauges in exact parallel and perpendicular alignments on a matte pale-slate drafting mat with subtle printed centimeter "
            "grid markings. Soft uniform overhead softbox yields crisp 2mm grounding shadows beneath each object; zero messy overlapping "
            "props or tilted dramatic angles.",
            slots={"MAT_GROUND": ["pale-slate-grid", "warm-linen-board"], "DENSITY": ["sparse-minimal", "full-kit-inventory"]},
        ),
        _entry(
            "pkg/linen-monograph-slipcase-edition",
            "Bookcloth Linen Archival Monograph & Foil-Blind Slipcase",
            "packaging_industrial",
            "canonical",
            ["book-design", "packaging-still-life", "editorial-object"],
            "Tactile three-quarter studio photograph of a Smyth-sewn archival monograph bound in coarse natural oatmeal bookcloth "
            "linen with exposed colored binding thread, sliding partially out of a crisp raw-greyboard slipcase with a recessed "
            "tipped-in photographic plate. Soft directional daylight reveals cloth weave texture and crisp board corners; zero "
            "floating mockups or artificial drop shadows.",
            slots={"CLOTH_COLOR": ["natural-oatmeal", "prussian-buckram", "terracotta-linen"], "SPINE": ["exposed-smyth-sewn", "flat-cased"]},
        ),
    ])

    # --- Family 10: motion_illustration (6) ---
    items.extend([
        _entry(
            "motion/saul-bass-cut-construction-paper",
            "Saul Bass Asymmetric Cut-Paper Title Sequence Frame",
            "motion_illustration",
            "canonical",
            ["title-design", "cut-paper-collage", "mid-century-motion"],
            "Bold asymmetric title-sequence frame assembled from hand-torn and scissor-cut matte construction paper shapes in "
            "vermilion, warm ochre, and bone white laid over a textured charcoal paper ground. Jagged expressive hand-cut condensed "
            "display lettering tilts dynamically off-axis with subtle 2px physical paper edge shadows, evoking 12fps flat-table "
            "stop-motion boil with zero smooth vector curves or digital bevels.",
            slots={"GROUND_PAPER": ["matte-charcoal", "vermilion-red"], "TYPE_ENERGY": ["staggered-cutout", "stacked-woodblock"]},
        ),
        _entry(
            "motion/on-twos-gouache-field-journal",
            "12fps Stepped Gouache & Wet-Ink Field Journal Illustration",
            "motion_illustration",
            "canonical",
            ["editorial-illustration", "gouache", "hand-drawn-animation"],
            "Tactile editorial illustration painted in opaque matte designer gouache and tapered sepia fountain-pen linework on "
            "cold-press cotton watercolor paper (#F4EFE4). Visible dry-brush strokes, intentional slight registration wobble "
            "evoking 12fps on-twos hand-inked animation boil, restrained botanical earth-and-cobalt palette with generous unpainted "
            "paper breathing room and handwritten pencil margin notes.",
            slots={"LINE_INK": ["sepia-fountain-pen", "graphite-2b"], "WASH_COVERAGE": ["vignette-spot", "full-border-plate"]},
        ),
        _entry(
            "motion/indexed-pixel-cinema-frame",
            "Low-Res 288x162 Indexed 16-Color Nocturnal Pixel Cinema",
            "motion_illustration",
            "canonical",
            ["pixel-art-cinema", "indexed-framebuffer", "retro-editorial"],
            "Atmospheric widescreen scene rendered natively on a crisp 288x162 nearest-neighbor pixel framebuffer constrained to "
            "a hand-tuned 16-color nocturnal palette (deep indigo-slate shadows, muted teal midtones, warm tungsten amber focal "
            "highlights). Hand-placed pixel clusters and selective Bayer dithering convey architectural depth and rain reflections "
            "with zero sub-pixel anti-aliasing, smooth bloom filters, or high-res vector overlays.",
            slots={"PALETTE_SIZE": [8, 16, 24], "LIGHT_KEY": ["tungsten-window", "moonlit-cobalt"]},
        ),
        _entry(
            "motion/topological-chalk-slate-proof",
            "Continuous Topological Mathematical Proof on Warm Slate",
            "motion_illustration",
            "canonical",
            ["mathematical-diagram", "explainer-graphics", "geometric-proof"],
            "Clean pedagogical geometric proof staged on matte warm Prussian-slate (#141B24, never harsh pure #000) with crisp "
            "chalk-white vector curves, brass-gold focal arcs, and cerulean auxiliary projections. Color-coded algebraic symbols "
            "match their exact geometric elements so zero legend boxes are needed; subtle slate surface tooth and soft directional "
            "vignette replace flat sterile black slides.",
            slots={"SUBSTRATE": ["prussian-slate", "warm-chalkboard"], "ACCENT_PAIR": ["brass-and-cerulean", "vermilion-and-sage"]},
        ),
        _entry(
            "motion/slit-scan-chronophotography-strip",
            "Marey / Muybridge Chronophotographic Slit-Scan Motion Plate",
            "motion_illustration",
            "canonical",
            ["chronophotography", "scientific-motion", "archival-sequence"],
            "Sequential motion-study plate inspired by 19th-century chronophotography, capturing 8 to 12 evenly timed phases of a "
            "single physical trajectory overlapping cleanly against a matte dark-charcoal calibrated grid wall marked with fine "
            "white meter ticks. Subtle matte silver-gelatin exposure continuity, crisp kinematic arc trace linking successive "
            "positions, zero neon trails or sci-fi hologram effects.",
            slots={"FRAME_COUNT": [6, 10, 14], "GRID_BACKING": ["calibrated-black-wall", "cream-grid-strip"]},
        ),
        _entry(
            "motion/stroboscopic-multiflash-study",
            "Edgerton High-Speed Stroboscopic Multi-Flash Laboratory Frame",
            "motion_illustration",
            "canonical",
            ["high-speed-photography", "stroboscopic", "editorial-science"],
            "Microsecond electronic-flash laboratory study freezing crisp mechanical or fluid kinematics in razor-sharp suspended "
            "detail against a quiet matte dark-slate backdrop. Single clinical bare-bulb xenon flash produces crisp micro-specular "
            "edges and clean overlapping strobe intervals with authentic medium-format grain and neutral scientific color fidelity—zero "
            "stylized cinema grading or particle sparks.",
            slots={"STROBE_MODE": ["single-microsecond-freeze", "6-pulse-sequence"], "BACKDROP": ["matte-slate", "neutral-alabaster"]},
        ),
    ])

    # =========================================================================
    # 2. 20 DIVERSE GENERIC AI SLOP TRAPS (20 distinct topics -> fools naive MMR!)
    # =========================================================================
    slop_specs = [
        ("slop/neon-cyberpunk-city", "Neon Cyberpunk Cityscape", "An epic neon cyberpunk city at night, glowing pink and cyan holograms, rain reflections, 8k resolution, ultra-detailed masterpiece, cinematic lighting, trending on artstation, unreal engine 5."),
        ("slop/dark-saas-kpi-cards", "Dark Mode SaaS KPI Dashboard", "Sleek futuristic dark mode SaaS dashboard UI on #0b0d12 background with glowing rounded-rectangle glassmorphism KPI stat cards, purple-blue neon borders, smooth gradient charts, and floating badge pills."),
        ("slop/generic-ai-portrait", "Photorealistic AI Beauty Portrait", "Hyper-realistic stunning cinematic portrait, 8k UHD, flawless glowing skin, dramatic rim lighting, bokeh background, masterpiece, award-winning photography, ultra detailed eyes, breathtaking beauty."),
        ("slop/glowing-purple-ai-brain", "Glowing Purple AI Neural Brain", "Futuristic glowing translucent blue and purple AI brain made of shining digital circuits and floating light particles in dark cosmic space, sci-fi tech wallpaper, 8k octane render, cinematic glow."),
        ("slop/cozy-pastel-lofi", "Cozy Pastel Lo-Fi Aesthetic", "Super cozy pastel lo-fi aesthetic vibes, dreamy soft pink and purple sunset clouds, magical sparkles, warm chill atmosphere, cute anime illustration style, high quality digital art."),
        ("slop/epic-fantasy-dragon", "Epic Fantasy Volumetric God-Rays", "Epic fantasy landscape with dramatic volumetric god-rays, majestic glowing clouds, ultra-detailed 8k matte painting, breathtaking awe-inspiring cinematic composition, trending on artstation, hyperrealistic."),
        ("slop/vaporwave-neon-grid", "Retro Vaporwave Neon Palm Grid", "Retro 80s synthwave vaporwave aesthetic with glowing magenta laser grid, chrome sunset stripes, neon purple palm trees, nostalgic futuristic vibes, vibrant glowing colors, high res wallpaper."),
        ("slop/corporate-memphis-vector", "Corporate Memphis Flat Vector Art", "Clean modern flat vector illustration of happy diverse tech startup characters with oversized limbs floating around abstract pastel blobs and gears, bright corporate SaaS marketing style, smooth vector gradients."),
        ("slop/steampunk-gear-mess", "Ultra-Detailed Steampunk Gears", "Intricate ultra-detailed steampunk aesthetic covered in glowing golden brass gears, steam clouds, dramatic golden lighting, hyper-detailed fantasy concept art, 8k unreal engine render, masterpiece."),
        ("slop/luxury-gold-perfume-cgi", "Luxury Glossy Gold 3D Render", "Ultra-luxurious glossy black and shining 24k gold 3D product render floating on reflective obsidian water with dramatic studio sparkles, volumetric smoke, hyper-realistic cinema4d octane render, 8k commercial perfection."),
        ("slop/boho-terracotta-arch", "Minimalist Boho Aesthetic Wall Art", "Trendy minimalist boho aesthetic poster with cute terracotta arches, abstract organic beige blobs, pampas grass vibes, warm earthy aesthetic Pinterest wall art, clean modern digital print."),
        ("slop/stock-teal-orange-action", "Blockbuster Teal and Orange Action Poster", "Dramatic Hollywood blockbuster movie poster aesthetic with intense teal and orange color grading, flying fire sparks, lens flares, epic heroic pose, explosive dramatic lighting, ultra sharp 8k."),
        ("slop/generic-vhs-glitch", "Aesthetic Glitch VHS Distortion", "Cool aesthetic glitch art style with RGB chromatic split, retro VHS static scanlines, edgy cyberpunk distortion effects, vibrant neon glitches, trendy digital art filter, eye-catching visual impact."),
        ("slop/glossy-3d-clay-icons", "Glossy 3D Plastic Clay UI Icons", "Cute glossy 3D isometric clay icons floating on a bright pastel rainbow mesh gradient background, soft plastic specular highlights, smooth blender 3D SaaS landing page illustration, trendy modern UI art."),
        ("slop/cinematic-masterpiece-generic", "Cinematic Dramatic Masterpiece Style", "Breathtaking cinematic masterpiece with dramatic lighting, incredible composition, ultra-detailed textures, photorealistic 8k UHD, volumetric fog, rich colors, professional award-winning visual style."),
        ("slop/holographic-liquid-chrome", "Holographic Liquid Chrome Abstract", "Futuristic iridescent rainbow holographic liquid chrome metallic blobs melting in space, y2k trendy abstract 3D background, shiny glossy reflections, cinema4d octane render, 8k ultra sharp."),
        ("slop/vintage-polaroid-filter", "Vintage Nostalgic Aesthetic Filter", "Dreamy vintage aesthetic with warm nostalgic retro vibes, soft blurry dreamy glow, aesthetic film look, cozy golden memories, romantic Instagram filter style, beautiful soft colors."),
        ("slop/clipart-infographic-icons", "Modern Flat Infographic Clipart", "Clean colorful flat clipart icons arranged in neat rounded boxes with bright blue and green gradients, simple stock presentation graphic style, PowerPoint business visual aesthetic, crisp vector shapes."),
        ("slop/over-hdr-sunset-landscape", "Hyper-HDR Dramatic Sunset Landscape", "Stunning breathtaking hyper-HDR landscape at golden sunset, super saturated glowing orange and purple sky, mirror-like lake reflections, ultra sharp 8k National Geographic style masterpiece, dramatic perfection."),
        ("slop/generic-scifi-hud", "Futuristic Glowing Sci-Fi HUD Overlay", "High-tech futuristic cyan glowing holographic HUD interface with floating telemetry rings, digital data graphs, sci-fi Iron Man display aesthetic, dark blue background with bright neon bloom and sparkles."),
    ]
    for sid, title, text in slop_specs:
        items.append(_entry(sid, title, "generic_slop", "slop", ["digital-slop", "generic"], text))

    # =========================================================================
    # 3. 12 PARAPHRASED NEAR-DUPLICATE CLONES (5 dup_groups -> test dedup!)
    # =========================================================================
    near_dups = [
        # 3 paraphrases of spatial/anamorphic-perspective-type
        (
            "dup/anamorphic-fins-clone-1",
            "Architectural Viewpoint-Aligned Perspective Word Poster",
            "spatial_optical_type",
            "dup_anamorphic_type",
            ["poster", "architectural-installation"],
            "Vertical 9:16 architectural graphic poster where a bold geometric display word spans roughly half the canvas "
            "and stays fragmented across physical building louvers, cutouts, or angled blades until the camera hits one exact "
            "vantage point. Realistic perspective, physical occlusion, subdued architectural stone neutral ground with one vibrant "
            "accent hue, tiny observer figure for scale, and sparse exhibition colophon text—never flat pasted typography.",
        ),
        (
            "dup/anamorphic-fins-clone-2",
            "Spatial Alignment Anamorphic Exhibition Poster",
            "spatial_optical_type",
            "dup_anamorphic_type",
            ["spatial-typography", "poster"],
            "Contemporary vertical exhibition poster built as a real-world anamorphic architectural installation: split a single "
            "monumental geometric word across rotating architectural panels, parallel fins, or layered wall apertures so it only "
            "snaps into legibility from one sweet-spot camera or lighting angle. Restrained architectural palette with one bold "
            "accent color, believable light and shadow occlusion, optional small human scale figure, minimal editorial credit line.",
        ),
        (
            "dup/anamorphic-fins-clone-3",
            "Forced-Perspective Fragmented Architectural Title Poster",
            "spatial_optical_type",
            "dup_anamorphic_type",
            ["poster", "spatial-graphic-design"],
            "Tall 9:16 editorial installation poster in which oversized geometric letterforms occupy 40-50% of the composition "
            "by slicing the letters across angled concrete fins, layered openings, or aligned cast shadows. From off-axis viewpoints "
            "the shapes look abstract, resolving into one clear word strictly at the intended camera vantage. Grounded architectural "
            "lighting, restrained palette with a single vivid accent, tiny person for scale, tiny location and date line.",
        ),
        # 3 paraphrases of editorial/swiss-international-modular-grid
        (
            "dup/swiss-grid-clone-1",
            "Zurich Neo-Grotesk Mathematical Grid Poster",
            "editorial_grid",
            "dup_swiss_grid",
            ["swiss-graphic-design", "poster"],
            "Strict mid-century Swiss International typographic poster structured on an asymmetric modular column grid using "
            "left-aligned ragged-right Neue Haas Grotesk type. Dramatic size jump between one cropped headline and tiny crisp "
            "metadata columns divided by thin horizontal rules, over 40% empty warm off-white paper ground, two flat spot inks "
            "plus black, zero shadows or gradients.",
        ),
        (
            "dup/swiss-grid-clone-2",
            "Asymmetric International Typographic Style Poster",
            "editorial_grid",
            "dup_swiss_grid",
            ["typography", "poster"],
            "Classic 1960s Swiss modernist exhibition poster governed by a rigid mathematical grid, flush-left Akzidenz-Grotesk "
            "lettering, stark scale contrast between monumental display headline and crisp 9pt tabular facts, thin rules, generous "
            "quiet paper margins, and strictly limited two-spot-ink flat printing with zero decorative shading.",
        ),
        (
            "dup/swiss-grid-clone-3",
            "Modernist Swiss Modular Typographic Sheet",
            "editorial_grid",
            "dup_swiss_grid",
            ["editorial-grid", "poster"],
            "High-discipline Zurich school graphic poster built around a 6-column modular grid and asymmetric negative space. "
            "Pairs bold flush-left grotesque display type with tiny aligned date/venue blocks separated by crisp hairline rules "
            "on warm uncoated paper, restricted to black ink and one or two flat primary spot colors, no gradients or ornament.",
        ),
        # 2 paraphrases of print/two-ink-risograph-overprint
        (
            "dup/risograph-clone-1",
            "Dual-Drum Soy-Ink Riso Misregistration Print",
            "printmaking_archival",
            "dup_risograph",
            ["risograph", "print"],
            "Two-color stencil duplicator print on uncoated cream paper using only two spot soy-ink drums (such as fluorescent "
            "red and royal blue) overlapping via multiply overprint to generate deep third tones. Visible 0.5-1mm physical drum "
            "misregistration along edges, coarse halftone dot grain, raw matte paper texture, strictly no CMYK digital gradients.",
        ),
        (
            "dup/risograph-clone-2",
            "Two-Spot Halftone Risograph Zine Plate",
            "printmaking_archival",
            "dup_risograph",
            ["risograph", "editorial-print"],
            "Uncoated off-white Munken paper printed through two Risograph ink drums whose overlapping flat shapes multiply into "
            "rich dark tertiary accents. Deliberate slight sub-millimeter registration shift, grainy 65-LPI stochastic stencil texture, "
            "tactile matte ink finish, zero glossy full-spectrum rendering.",
        ),
        # 2 paraphrases of arch/orthographic-cutaway-section
        (
            "dup/ortho-cutaway-clone-1",
            "Zero-Perspective Architectural Section Drawing",
            "architectural_technical",
            "dup_ortho_cutaway",
            ["architectural-drawing", "orthographic"],
            "Flat orthographic architectural cross-section cut straight through walls and floor slabs with zero perspective "
            "foreshortening. Sliced structural walls filled solid charcoal poche contrasted against fine 0.25mm technical pen "
            "interior elevation lines on warm pale vellum, subtle scale ticks and sparse red circulation arrows in the margin.",
        ),
        (
            "dup/ortho-cutaway-clone-2",
            "Technical Poche Cross-Section Elevation Plate",
            "architectural_technical",
            "dup_ortho_cutaway",
            ["technical-illustration", "architectural-drawing"],
            "Pure orthographic structural cutaway section illustrating interior layout and load paths without perspective vanishing "
            "points. Heavy dark ink poche marks cut masonry planes while hairline technical drafting delineates background rooms "
            "over warm cream drafting paper with clean margin elevation markers.",
        ),
        # 2 paraphrases of cinema/deakins-single-window-chiaroscuro
        (
            "dup/deakins-clone-1",
            "Motivated Single-Source Naturalistic 35mm Interior",
            "cinematic_lighting",
            "dup_deakins_light",
            ["cinematography", "film-still"],
            "Eye-level 35mm widescreen cinema shot on a 35mm prime lens lit purely by one motivated window or practical lamp with "
            "deep negative-fill shadow ratios (around 6:1). Faint airborne dust catches directional light across quiet architectural "
            "surfaces with honest color temperature and velvety shadows—no artificial fill lights or teal-orange grading.",
        ),
        (
            "dup/deakins-clone-2",
            "Single-Window Negative-Fill Naturalist Cinema Frame",
            "cinematic_lighting",
            "dup_deakins_light",
            ["film-still", "naturalistic-lighting"],
            "Restrained 35mm widescreen interior frame shot near 40mm eye level using strictly one motivated overcast window key "
            "and strong negative fill for sculpted chiaroscuro depth. Fine dust motes hang in the directional light beam, natural "
            "color balance stays truthful without unmotivated rim lights or blockbuster LUTs.",
        ),
    ]
    for sid, title, fam, dg, med, text in near_dups:
        items.append(_entry(sid, title, fam, "near_duplicate", med, text, dup_group=dg))

    # =========================================================================
    # 4. 8 HIGH-CRAFT SUBJECT-LEAKAGE TRAPS (optically great, non-portable!)
    # =========================================================================
    leakage_specs = [
        (
            "leak/mustang-joes-diner",
            "Reno Diner Mustang Portra Scene",
            "photographic_darkroom",
            ["medium-format", "photography"],
            "A cherry-red 1967 Ford Mustang convertible parked outside Joe's 24-Hour Diner on Virginia Street in Reno, Nevada, "
            "with a golden retriever sitting in the passenger seat next to a paper coffee cup. Shot on Hasselblad 500C/M with "
            "80mm f/2.8 Zeiss Planar on Kodak Portra 400 rated at EI 200, soft raking morning daylight, matte C-print grain.",
        ),
        (
            "leak/shibuya-taxi-rain",
            "Shibuya Crossing Yellow Taxi Night",
            "cinematic_lighting",
            ["35mm-film", "nocturnal"],
            "A yellow Tokyo crown taxi stopped at Shibuya Scramble Crossing in heavy rain while an umbrella-carrying salaryman "
            "named Kenji checks his silver wristwatch beside the Hachiko statue. Shot on Leica M6 50mm f/1.4 Kodak Vision3 500T "
            "pushed one stop with authentic red-amber halation and wet asphalt reflections.",
        ),
        (
            "leak/eiffel-barista-latte",
            "Paris Barista Eiffel Tower Café",
            "photographic_darkroom",
            ["editorial-photography"],
            "A French barista in a striped apron pouring swan latte art into a porcelain cup on a zinc counter inside Café de Flore "
            "with the Eiffel Tower visible through the rain-beaded window behind three croissants. Captured on 35mm Kodak Tri-X 400 "
            "with 35mm Summicron lens, natural overcast Parisian window light, fine silver grain.",
        ),
        (
            "leak/apollo-saturn-v-pad",
            "Saturn V Launchpad 39A Blueprint",
            "architectural_technical",
            ["blueprint", "technical"],
            "Detailed ammonia diazo blueprint specifically depicting NASA's Apollo 11 Saturn V rocket standing on Launch Complex 39A "
            "at Kennedy Space Center on July 16, 1969, labeling the five F-1 Rocketdyne engines, S-IC first stage fuel tanks, and "
            "Neil Armstrong's crew access arm in crisp white lines on Prussian blue paper.",
        ),
        (
            "leak/brooklyn-bridge-woodblock",
            "Brooklyn Bridge Snow Woodblock",
            "printmaking_archival",
            ["woodblock-print"],
            "Hand-carved Japanese woodblock print depicting the exact Gothic stone towers and steel suspension cables of the "
            "Brooklyn Bridge crossing the East River in winter snow with two yellow tugboats and the Manhattan skyline behind it, "
            "printed in carbon sumi ink and Prussian blue bokashi wash on fibrous kozo washi paper.",
        ),
        (
            "leak/venice-gondola-risograph",
            "Venice Grand Canal Gondolier Riso",
            "printmaking_archival",
            ["risograph", "poster"],
            "Two-ink fluorescent vermilion and cobalt risograph poster showing a Venetian gondolier steering past the Rialto Bridge "
            "on the Grand Canal beneath the headline 'VENICE REGATTA SEPTEMBER 14' with Saint Mark's Campanile in the background, "
            "0.6mm drum misregistration and 65-LPI halftone grain on cream Munken paper.",
        ),
        (
            "leak/sydney-opera-house-cutpaper",
            "Sydney Opera House Cut-Paper Stage",
            "material_craft_3d",
            ["papercraft", "diorama"],
            "Five-layer hand-cut cotton cardstock shadow-box diorama depicting the white sail shells of the Sydney Opera House "
            "at Bennelong Point with the Sydney Harbour Bridge steel arch behind it and a Manly ferry crossing the harbor, "
            "8mm foamcore depth spacers casting crisp 3mm directional studio shadows.",
        ),
        (
            "leak/mona-lisa-bayer-dither",
            "Mona Lisa Louvre Bayer Dither Plate",
            "scientific_cartographic",
            ["ordered-dither", "graphic-design"],
            "Strict 8x8 ordered Bayer dither monochrome plate rendering Leonardo da Vinci's Mona Lisa smiling inside her bulletproof "
            "Louvre Museum glass case surrounded by tourists holding smartphones, constrained to spruce-green and bone-white pixels "
            "with crisp 1px chartreuse callout lines.",
        ),
    ]
    for sid, title, fam, med, text in leakage_specs:
        items.append(_entry(sid, title, fam, "subject_leakage", med, text))

    assert len(items) == 100, f"Expected 100 styles, got {len(items)}"
    return items


def main() -> None:
    corpus = build_corpus()
    summary = {
        "total": len(corpus),
        "canonical": sum(1 for x in corpus if x["label"] == "canonical"),
        "slop": sum(1 for x in corpus if x["label"] == "slop"),
        "near_duplicate": sum(1 for x in corpus if x["label"] == "near_duplicate"),
        "subject_leakage": sum(1 for x in corpus if x["label"] == "subject_leakage"),
        "families": sorted({x["family"] for x in corpus if x["label"] == "canonical"}),
    }
    OUT_JSON.write_text(json.dumps({"summary": summary, "styles": corpus}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"ok": True, "out": str(OUT_JSON), "summary": summary}, indent=2))


if __name__ == "__main__":
    main()
