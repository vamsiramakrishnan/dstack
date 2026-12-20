"""Core unit tests for dstack v8.0.0 lean CLI, Gemini Omni 1.2 Flash engine, and Three.js 0.187.0 bundler."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "skills/dstack/scripts"
CLI = SCRIPTS / "dstack_cli.py"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import dstack_bundle  # noqa: E402
import dstack_media  # noqa: E402

from dstack_commands.cli import GROUPS, build_parser, iter_commands  # noqa: E402


def test_v8_cli_surface_is_lean_and_complete():
    group_names = [g.__name__.split(".")[-1] for g in GROUPS]
    assert group_names == ["darkroom", "stage", "checks", "review", "aesthetics"]
    cmd_names = {name for cmd in iter_commands() for name in cmd.names}
    assert len(cmd_names) == 52
    for required in (
        "omni",
        "bundle",
        "audio-flex",
        "solve",
        "dag",
        "workbench",
        "svg-layer",
        "decompose",
        "perceive",
        "shoot",
        "refine",
        "film-finish",
        "finish-audit",
        "contrast",
        "pixel-audit",
        "pixel-diff",
        "dom-audit",
        "video-qa",
        "edit-audit",
        "font-audit",
        "blind-pack",
        "comp-sheet",
        "grade-ab",
        "lint-critique",
        "diversity-check",
        "script-rehearse",
        "motion-pair",
        "listen-room",
        "edit-study",
        "review-sheet",
        "review-ledger",
        "cinema-bundle",
        "portal-bundle",
        "aesthetics-search",
        "aesthetics-sync",
    ):
        assert required in cmd_names
    parser = build_parser()
    assert parser is not None


def test_omni_constraint_validation_and_natural_language_binding():
    ok = dstack_media.validate_omni_constraints(
        duration_sec=10,
        resolution="1080p",
        aspect_ratio="9:16",
        first_frame="a.png",
        last_frame="a.png",
        ref_images=["r1.png", "r2.png"],
    )
    assert ok["resolution"] == "1080p"
    assert ok["aspect_ratio"] == "9:16"
    assert ok["duration_sec"] == 10

    with pytest.raises(ValueError, match="requires --first-frame"):
        dstack_media.validate_omni_constraints(last_frame="b.png")
    with pytest.raises(ValueError, match="3..10s maximum"):
        dstack_media.validate_omni_constraints(duration_sec=12, first_frame="a.png", last_frame="b.png")
    with pytest.raises(ValueError, match="Unsupported Omni resolution"):
        dstack_media.validate_omni_constraints(resolution="8k")
    with pytest.raises(ValueError, match="Up to 6 reference images"):
        dstack_media.validate_omni_constraints(ref_images=[f"r{i}.png" for i in range(7)])
    with pytest.raises(ValueError, match="only supported on new generations"):
        dstack_media.validate_omni_constraints(ref_videos=["ref.mp4"], video_path="src.mp4")
    with pytest.raises(ValueError, match="At most 1 reference video"):
        dstack_media.validate_omni_constraints(duration_sec=12, ref_videos=["v1.mp4", "v2.mp4"])

    # Natural language binding must never emit deprecated XML tags.
    loop_prompt = dstack_media._build_omni_prompt("Slow drifting mist", first_frame="a.png", last_frame="a.png")
    assert "both the starting frame and the final frame" in loop_prompt
    assert "<FIRST_FRAME>" not in loop_prompt
    interp_prompt = dstack_media._build_omni_prompt("Day turns to dusk", first_frame="a.png", last_frame="b.png")
    assert "first image as the starting frame and the second image as the final frame" in interp_prompt


def test_omni_local_preview_cli(tmp_path: Path):
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg not installed")
    img = tmp_path / "frame.png"
    Image.new("RGB", (360, 640), (140, 30, 24)).save(img)
    out_mp4 = tmp_path / "loop.mp4"
    proc = subprocess.run(
        [
            sys.executable,
            str(CLI),
            "omni",
            "Gentle studio shimmer",
            "--first-frame",
            str(img),
            "--seamless-loop",
            "--resolution",
            "1080p",
            "--aspect-ratio",
            "9:16",
            "--duration",
            "3",
            "--out",
            str(out_mp4),
            "--backend",
            "local",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    payload = json.loads(proc.stdout)
    assert payload["ok"] is True
    assert payload["seamless_loop"] is True
    assert payload["resolution"] == "1080p"
    assert out_mp4.is_file() and out_mp4.stat().st_size > 1000


def test_bundle_three_kit_and_custom_entry(tmp_path: Path):
    kit_out = tmp_path / "three-kit.js"
    kit_res = dstack_bundle.bundle_three_kit(["svg", "lines", "rect-light", "controls", "env"], kit_out)
    assert kit_res["ok"] is True
    assert "SVGLoader" in kit_res["exports"]
    assert "Line2" in kit_res["exports"]
    assert "RectAreaLightUniformsLib" in kit_res["exports"]
    assert kit_out.is_file() and kit_out.stat().st_size > 200_000

    helper = tmp_path / "helper.js"
    helper.write_text("export const LABEL = 'dstack-v8';\n", encoding="utf-8")
    entry = tmp_path / "scene.js"
    entry.write_text(
        'import * as THREE from "three";\n'
        'import { SVGLoader } from "three/addons/loaders/SVGLoader.js";\n'
        'import { LABEL } from "./helper.js";\n'
        "window.__PROOF__ = { rev: THREE.REVISION, hasSvg: Boolean(SVGLoader), label: LABEL };\n",
        encoding="utf-8",
    )
    entry_out = tmp_path / "scene.bundle.js"
    entry_res = dstack_bundle.bundle_entry(entry, entry_out)
    assert entry_res["ok"] is True
    assert "dstack-v8" in entry_out.read_text(encoding="utf-8")


def test_exemplar_shelf_and_blocks_exist():
    ex_dir = ROOT / "skills/dstack/exemplars"
    assert (ex_dir / "INDEX.jpg").is_file()
    for thumb in (
        "01_reeded_monolith.jpg",
        "02_nocturne_rain.jpg",
        "03_submerged_caustics.jpg",
        "04_kintsugi_fresnel.jpg",
        "05_svg_extrude_studio.jpg",
        "06_deadpan_35mm.jpg",
        "07_tactile_atlas.jpg",
        "08_archival_cinema.jpg",
    ):
        assert (ex_dir / thumb).is_file()
    for block in (
        "svg-extrude-3d.js",
        "omni-video-relief.js",
        "studio-rect-lights-and-lines.js",
        "reeded-glass-pom.glsl.js",
        "caustics-and-fresnel.glsl.js",
        "optical-rig-shoot.sh",
        "tactile-atlas-stage.js",
        "motion-craft-timing.js",
        "depth-front-and-spill.glsl.js",
        "audio-flex-driver.js",
        "kinetic-type-continuity.js",
        "swiss-typographic-tokens.css",
        "fluid-ui-motion.js",
        "keyboard-command-surface.js",
        "tufte-data-micro.js",
    ):
        assert (ex_dir / "blocks" / block).is_file()
    assert (ROOT / "skills/dstack/references/craft-grammar.md").is_file()
    assert (ROOT / "skills/dstack/references/design-sensibilities.md").is_file()
    assert (ROOT / "skills/dstack/references/editing-craft.md").is_file()
