#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["pillow>=10.0.0"]
# ///
"""dstack command-line toolkit.

Run ``python3 dstack_cli.py --help`` for the command list and ``<command> --help`` for each
command's options. The implementation lives in the ``dstack_commands`` package next to this
file; this module is the stable entry point and re-exports the functions earlier versions
defined here (``pixel_audit``, ``grade_ab``, ``lint_critique`` ...), so existing imports of
``dstack_cli`` keep working.

Exit codes:
    0  Pass / operation succeeded
    1  Check failed (lint/blinding/contrast/pixel/diff/safe-zone/diversity/diagnose/taste/jury fail, or A/B REVERT/TUNE)
    2  Usage, I/O, or validation error
"""

from __future__ import annotations

import sys
from pathlib import Path

_THIS_DIR = str(Path(__file__).resolve().parent)
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)

# Sibling feature modules, kept importable as dstack_cli attributes for compatibility.
import dstack_bridges  # noqa: E402,F401
import dstack_cinema  # noqa: E402,F401
import dstack_darkroom  # noqa: E402,F401
import dstack_genome  # noqa: E402,F401
import dstack_product  # noqa: E402,F401
import dstack_tooling  # noqa: E402,F401

from dstack_commands.audit import (  # noqa: E402,F401
    _OVERRIDE_ALIASES,
    _TIER0_KEYS,
    _TIER1_RULE_NAMES,
    AUDIT_PRESETS,
    _extract_palette_clusters,
    _measure_accent_share,
    _measure_bg_grain_std,
    _measure_calm_ground_ratio,
    _measure_chromatic_hue_clusters,
    _measure_edge_entropy,
    _parse_audit_overrides,
    contrast_check,
    pixel_audit,
)
from dstack_commands.blind import (  # noqa: E402,F401
    _DATA_URI_RE,
    BLIND_CANDIDATE_LEAK_TERMS,
    BLIND_CHAIN_CUES,
    BLIND_JUDGE_MODEL_TERMS,
    BLIND_JUDGE_VARIANT_TERMS,
    BLIND_SLOTS,
    CANDIDATE_CODES,
    IMAGE_EXTENSIONS,
    TEXT_SCAN_EXTENSIONS,
    _build_blind_answer_key,
    _compile_term_regex,
    _extract_mechanical_regression,
    _extract_ratio,
    _resolve_key_mapping,
    _scan_text_for_leaks,
    blind_lint,
    blind_pack,
    grade_ab,
)
from dstack_commands.cli import build_parser, main  # noqa: E402,F401
from dstack_commands.collide import (  # noqa: E402,F401
    _COLLIDE_ARCHETYPES,
    _DEFAULT_COLLIDE_TITLES,
    _WORLD_COLLIDE_ARCHETYPES,
    collide_aesthetics,
)

# Re-exported implementation (the public surface of dstack_cli before the package split).
from dstack_commands.common import (  # noqa: E402,F401
    _D65_XN,
    _D65_YN,
    _D65_ZN,
    _HEX_RE,
    _LAB_EPS,
    _LAB_KAPPA_DIV,
    _delta_e76,
    _lab_f,
    _lab_f_inv,
    _lab_to_in_gamut_rgb,
    _lab_to_linear_rgb,
    _linear_to_srgb,
    _load_font,
    _load_json_file,
    _parse_csv_list,
    _parse_hex,
    _relative_luminance,
    _rgb_to_hex,
    _rgb_to_lab,
    _srgb_to_linear,
    _suggest_fg_hex,
    _to_rgb,
    _wcag_contrast_ratio,
    emit,
)
from dstack_commands.comp_sheet import (  # noqa: E402,F401
    _classify_divergence_badge,
    _encode_plate_b64,
    comp_sheet,
)
from dstack_commands.compare import (  # noqa: E402,F401
    _collect_image_paths,
    _palette_chord_delta_e,
    _parse_operators_payload,
    _render_diff_heatmap,
    diversity_check,
    pixel_diff,
)
from dstack_commands.critique import (  # noqa: E402,F401
    _ADJECTIVE_RE,
    _OBJECTIVE_PATTERNS,
    _UNSLOP_METAPHOR_RE,
    _UNSLOP_PHRASE_PATTERNS,
    _UNSLOP_VOCAB_RE,
    BANNED_ADJECTIVES,
    UNSLOP_METAPHOR_NOUNS,
    UNSLOP_VOCAB,
    _has_objective_anchor,
    lint_critique,
)
from dstack_commands.framing import (  # noqa: E402,F401
    _auto_trim_white_border,
    _parse_aspect_ratio,
    crop_cell,
    safe_zone,
)
from dstack_commands.ledger import (  # noqa: E402,F401
    _read_ledger_entries,
    _recommend_enforcement_level,
    ledger_add,
    ledger_diagnose,
    ledger_export_tsv,
    ledger_stats,
)
from dstack_commands.matte import (  # noqa: E402,F401
    _EXTERIOR_TO_FG_LUT,
    _apply_optical_matte,
    _apply_solid_matte,
    _exterior_bfs_fg_mask,
    _to_rgb_on_bg,
    extract_matte,
)
from dstack_commands.sandwich import (  # noqa: E402,F401
    _RECIPE_ARCHETYPE_MAP,
    _SANDWICH_BLENDS,
    _SANDWICH_FRONT_RULES,
    _SANDWICH_GEOMETRIES,
    _SANDWICH_SUBSTRATES,
    _SANDWICH_TYPE_LAYOUTS,
    _encode_alpha_plate_uri,
    _render_z1_geometry_svg,
    _render_z4_front_rule_html,
    _resolve_recipe_defaults,
    build_hybrid_sandwich,
)

if __name__ == "__main__":
    sys.exit(main())
