#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = ["pillow>=10.0.0"]
# ///
"""dstack v8.2.0 command-line toolkit — lean deterministic media, Three.js bundling, editing craft study, temporal QA, and pixel/DOM primitives.

Run ``python3 dstack_cli.py --help`` for the command list and ``<command> --help`` for each
command's options.

Exit codes:
    0  Pass / operation succeeded
    1  Check failed (contrast, pixel-audit, pixel-diff, dom-audit, video-qa, edit-audit, lint-critique, diversity-check, finish-audit)
    2  Usage, I/O, or validation error
"""

from __future__ import annotations

import sys
from pathlib import Path

_THIS_DIR = str(Path(__file__).resolve().parent)
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)

# Active deterministic primitive modules.
import dstack_bundle  # noqa: E402,F401
import dstack_cinema  # noqa: E402,F401
import dstack_darkroom  # noqa: E402,F401
import dstack_media  # noqa: E402,F401
import dstack_studio  # noqa: E402,F401
import dstack_tooling  # noqa: E402,F401

from dstack_commands.audio_flex import (  # noqa: E402,F401
    bake_audio_flex,
    parse_band_specs,
)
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
    BLIND_SLOTS,
    CANDIDATE_CODES,
    IMAGE_EXTENSIONS,
    blind_lint,
    blind_pack,
    grade_ab,
)
from dstack_commands.cli import build_parser, main  # noqa: E402,F401
from dstack_commands.common import (  # noqa: E402,F401
    _delta_e76,
    _load_font,
    _load_json_file,
    _parse_csv_list,
    _parse_hex,
    _relative_luminance,
    _rgb_to_hex,
    _rgb_to_lab,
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
    BANNED_ADJECTIVES,
    UNSLOP_METAPHOR_NOUNS,
    UNSLOP_VOCAB,
    lint_critique,
)
from dstack_commands.dag import (  # noqa: E402,F401
    export_dag_bundle,
    run_dag,
    validate_project,
)
from dstack_commands.edit_study import (  # noqa: E402,F401
    BUILT_IN_SEEDS,
    PACING_AND_STORY_CANON,
    PULL_MECHANISMS,
    analyze_local_video_seams,
    edit_audit,
    emit_editing_skill,
    parse_study_sources,
    render_edit_study_room,
    run_edit_study,
    validate_source,
)
from dstack_commands.fonts import (  # noqa: E402,F401
    OPEN_FONT_RECOMMENDATIONS,
    inspect_font_file,
    inspect_html_fonts,
    suggest_open_fonts,
)
from dstack_commands.framing import (  # noqa: E402,F401
    _auto_trim_white_border,
    _parse_aspect_ratio,
    crop_cell,
    safe_zone,
)
from dstack_commands.matte import (  # noqa: E402,F401
    extract_matte,
)
from dstack_commands.review_ledger import (  # noqa: E402,F401
    STRUCTURAL_AXES,
    check_structural_redesign,
    ledger_add_finding,
    ledger_build_acceptance_pack,
    ledger_init,
    ledger_record_revision,
    ledger_status,
    ledger_verify_finding,
)
from dstack_commands.review_sheet import (  # noqa: E402,F401
    build_review_sheet,
    load_regions_from_feedback,
    parse_region_spec,
)
from dstack_commands.rooms import (  # noqa: E402,F401
    listen_room,
    motion_pair,
    script_rehearse,
)
from dstack_commands.sandwich import (  # noqa: E402,F401
    build_hybrid_sandwich,
)
from dstack_commands.spatial import (  # noqa: E402,F401
    check_scene_clearances,
    check_stability,
    run_solve,
    solve_box_clearance,
    solve_fabrik_ik,
    solve_scene,
    solve_two_bone_ik,
)
from dstack_commands.temporal import (  # noqa: E402,F401
    analyze_flash_and_cadence,
    analyze_tempo,
    check_color_headers,
    load_edit_plan,
    parse_srt,
    verify_audio_sync,
    video_qa,
)
from dstack_commands.workbench import (  # noqa: E402,F401
    create_workbench_server,
    workbench_add_note,
    workbench_export,
    workbench_export_html,
    workbench_feedback,
    workbench_handled,
    workbench_init,
    workbench_inspect,
    workbench_patch,
    workbench_render,
)

if __name__ == "__main__":
    sys.exit(main())
