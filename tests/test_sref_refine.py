"""Tests for 6-slot portable Text-SREFs, weighted multi-SREF chords, --raw/--p, and iterative `refine` stage-edit loops."""

from __future__ import annotations

import inspect
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "skills" / "dstack" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import dstack_cli  # noqa: E402
import dstack_darkroom  # noqa: E402
import dstack_studio  # noqa: E402

CLI = SCRIPTS_DIR / "dstack_cli.py"


def _make_plate(path: Path, bg: tuple[int, int, int], fg: tuple[int, int, int], size: tuple[int, int] = (384, 512)) -> Path:
    im = Image.new("RGB", size, bg)
    draw = ImageDraw.Draw(im)
    w, h = size
    draw.rounded_rectangle((w // 4, h // 4, 3 * w // 4, 3 * h // 4), radius=18, fill=fg)
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path, format="PNG")
    return path


def _run_cli(*args: str) -> tuple[int, dict]:
    proc = subprocess.run(
        [sys.executable, str(CLI), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.stdout.strip(), f"Empty stdout (rc={proc.returncode}, stderr={proc.stderr})"
    return proc.returncode, json.loads(proc.stdout)


def test_parse_sref_spec_and_weighted_chord(tmp_path: Path) -> None:
    sref_dir = tmp_path / "srefs"
    # Seed 4 saved SREF handles with distinct palettes and cues
    specs = [
        ("alpha-micro", (220, 210, 196), (34, 38, 52)),
        ("beta-surface", (28, 36, 56), (218, 172, 92)),
        ("gamma-spine", (236, 228, 214), (178, 54, 42)),
        ("delta-light", (20, 26, 34), (88, 152, 168)),
    ]
    for slug, bg, fg in specs:
        img = _make_plate(tmp_path / f"{slug}.png", bg, fg)
        dna_out = tmp_path / f"{slug}.json"
        doc = dstack_studio.extract_world_dna([img], dna_out, name=slug, save_sref=slug, sref_dir=sref_dir)
        assert doc["ok"] is True
        assert doc["sref_handle"] == slug
        assert "text_sref" in doc
        assert {
            "medium_optics",
            "focus_motion",
            "lighting_geometry",
            "chroma_budget",
            "surface_physics",
            "anti_slop",
            "rendered",
        }.issubset(doc["text_sref"].keys())

    # Verify CLI `dna srefs` lists all 4 handles
    rc, listed = _run_cli("dna", "srefs", "--sref-dir", str(sref_dir))
    assert rc == 0 and listed["ok"] is True
    assert listed["count"] == 4

    # Compile Midjourney-style weighted chord: 0.8 : 4.7 : 8.7 : 3.1
    chord = dstack_studio.compile_sref_chord(
        [
            "alpha-micro::0.8",
            "beta-surface::4.7",
            "gamma-spine::8.7",
            "delta-light::3.1",
        ],
        sref_dir=sref_dir,
    )
    ordered = [w["handle"] for w in chord["normalized"]]
    assert ordered == ["gamma-spine", "beta-surface", "delta-light", "alpha-micro"]
    roles = [w["role"] for w in chord["normalized"]]
    assert roles == ["SPINE", "SURFACE & SILHOUETTE", "LIGHTING & OPTICS", "MICRO-ANOMALY"]
    assert abs(sum(w["share"] for w in chord["normalized"]) - 1.0) < 0.01
    assert "gamma-spine" in chord["chord_text"]
    assert len(chord["anchor_images"]) >= 2


def test_shoot_sref_raw_personalize_and_from_turn_cli(tmp_path: Path) -> None:
    sref_dir = tmp_path / "srefs"
    ref_img = _make_plate(tmp_path / "ref.png", (232, 224, 210), (36, 42, 64))
    rc, dna = _run_cli(
        "dna", "extract", str(ref_img),
        "--out", str(tmp_path / "ref_dna.json"),
        "--save-sref", "atelier-grain",
        "--sref-dir", str(sref_dir),
    )
    assert rc == 0 and dna["sref_handle"] == "atelier-grain"

    taste_md = tmp_path / "TASTE.md"
    taste_md.write_text("# Personal Taste\n- Favor matte cotton paper grain and directional raking daylight.\n- Zero neon magenta bloom.\n", encoding="utf-8")

    session_json = tmp_path / "shoot_session.json"
    out1 = tmp_path / "shot1.png"
    rc1, res1 = _run_cli(
        "shoot",
        "--prompt", "Brass transit compass on limestone slab.",
        "--out", str(out1),
        "--sref", "atelier-grain::6.5",
        "--sref-dir", str(sref_dir),
        "--raw",
        "--p",
        "--taste-md", str(taste_md),
        "--lock", "Keep the compass centered on the slab",
        "--session", str(session_json),
        "--backend", "local",
    )
    assert rc1 == 0 and res1["ok"] is True
    assert res1["raw"] is True
    assert res1["personalize"] is True
    assert res1["turn"] == 1
    assert "[RAW MODE :: --raw]" in res1["compiled_prompt"]
    assert "PERSONAL TASTE PROFILE" in res1["compiled_prompt"]
    assert "Locked invariants" in res1["compiled_prompt"]
    assert "WEIGHTED TEXT-SREF CHORD" in res1["compiled_prompt"]

    # Turn 2 editing Turn 1, then Turn 3 branching explicitly from Turn 1 via --from-turn 1
    out2 = tmp_path / "shot2.png"
    rc2, res2 = _run_cli(
        "shoot",
        "--prompt", "Add morning condensation droplets on the limestone.",
        "--out", str(out2),
        "--session", str(session_json),
        "--backend", "local",
    )
    assert rc2 == 0 and res2["turn"] == 2 and res2["parent_turn"] == 1
    assert res2["stage_diff"] is not None

    out3 = tmp_path / "shot3_branch.png"
    rc3, res3 = _run_cli(
        "shoot",
        "--prompt", "Shift key light to late dusk amber instead of droplets.",
        "--out", str(out3),
        "--session", str(session_json),
        "--from-turn", "1",
        "--backend", "local",
    )
    assert rc3 == 0 and res3["turn"] == 3 and res3["parent_turn"] == 1
    assert any(r["role"] == "base" and Path(r["path"]).resolve() == out1.resolve() for r in res3["refs_used"])


def test_refine_iterative_stage_loop_and_rollback(tmp_path: Path, monkeypatch) -> None:
    stage1 = _make_plate(tmp_path / "stage1.png", (236, 228, 216), (32, 38, 56))
    run_dir = tmp_path / "refine_run"

    # Run a 2-stage iterative loop via CLI
    rc, res = _run_cli(
        "refine",
        "--stage1", str(stage1),
        "--out-dir", str(run_dir),
        "--lock", "Keep the 3:4 framing and primary silhouette fixed",
        "--edit", "Introduce warm raking side light across the left edge.",
        "--edit", "Deepen the cast shadow and add fine analog grain.",
        "--raw",
        "--backend", "local",
    )
    assert rc == 0 and res["ok"] is True
    assert res["stages_run"] == 2
    assert res["active_turn"] == 2
    assert Path(res["loop_sheet"]).is_file()
    assert Path(res["session_path"]).is_file()
    assert res["stages"][0]["parent_turn"] == 0
    assert res["stages"][1]["parent_turn"] == 1
    assert res["stages"][1]["drift_from_stage1"] is not None

    # Branch from Turn 1 via CLI into a follow-up edit
    rc_b, res_b = _run_cli(
        "refine",
        "--session", res["session_path"],
        "--out-dir", str(run_dir),
        "--from-turn", "1",
        "--edit", "Alternative pass: cool overcast fog instead of deep shadow.",
        "--backend", "local",
    )
    assert rc_b == 0 and res_b["stages"][0]["parent_turn"] == 1
    assert res_b["active_turn"] == 3

    # Verify --rollback-on-fail keeps active head unchanged when a stage fails
    orig_shoot = dstack_studio.shoot_plate

    def _failing_shoot(*args, **kwargs):
        out = orig_shoot(*args, **kwargs)
        out["ok"] = False
        out["jury"]["route"] = "REJECT_REGENERATE"
        return out

    monkeypatch.setattr(dstack_studio, "shoot_plate", _failing_shoot)
    rb_res = dstack_studio.refine_stage_loop(
        ["Bad overcooked neon pass"],
        run_dir,
        session_path=res["session_path"],
        rollback_on_fail=True,
        backend="local",
    )
    assert rb_res["rolled_back_count"] == 1
    assert rb_res["stages"][0]["rolled_back"] is True
    assert rb_res["active_turn"] == 3  # stayed at Turn 3 instead of advancing to Turn 4


def test_camera_lens_stock_and_post_controls(tmp_path: Path) -> None:
    out_img = tmp_path / "optical_rig.png"
    rc, res = _run_cli(
        "shoot",
        "--prompt", "Rain-slicked harbor pier at blue hour.",
        "--out", str(out_img),
        "--optical-preset", "leica-500t-noir",
        "--lens", "Leica Noctilux-M 50mm f/0.95 ASPH wide open",
        "--post", "Subtle 1/8 Black Pro-Mist highlight bloom",
        "--raw",
        "--backend", "local",
    )
    assert rc == 0 and res["ok"] is True
    assert res["optical_rig"]["optical_preset"] == "leica-500t-noir"
    assert "Leica M6" in res["optical_rig"]["camera"]
    assert "Noctilux-M 50mm" in res["optical_rig"]["lens"]
    assert "[OPTICAL RIG & DARKROOM POST-PROCESSING]" in res["compiled_prompt"]
    assert "Leica Noctilux-M 50mm f/0.95 ASPH" in res["compiled_prompt"]
    assert "1/8 Black Pro-Mist highlight bloom" in res["compiled_prompt"]


def test_film_finish_and_finish_audit_cli(tmp_path: Path) -> None:
    src = _make_plate(tmp_path / "raw_plate.png", (18, 24, 34), (235, 192, 128))
    finished = tmp_path / "finished_2383.png"
    rc_ff, res_ff = _run_cli(
        "film-finish",
        str(src),
        "--out", str(finished),
        "--profile", "2383-noir",
        "--seed", "7",
    )
    assert rc_ff == 0 and res_ff["ok"] is True
    assert finished.is_file()
    assert res_ff["profile"] == "2383-noir"

    rc_fa, res_fa = _run_cli(
        "finish-audit",
        str(finished),
        "--brief", "Test nocturnal cinema plate",
        "--backend", "local",
    )
    assert rc_fa in (0, 1)
    assert res_fa["command"] == "finish-audit"
    assert set(res_fa["scores"].keys()) == {
        "lighting_motivation",
        "surreal_integration",
        "optical_finish",
        "composition_tension",
    }
    assert res_fa["route"] in ("PASS", "REFINE_PATCH", "RESHOOT_REQUIRED")




def test_a_personal_taste_is_read_and_never_made_up(tmp_path, monkeypatch):
    """Without a file, --p used to send calm space, film grain and matte blacks as this person's own taste."""
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ValueError, match="no personal taste"):
        dstack_studio.compile_personal_taste_block()
    (tmp_path / "home" / ".dstack").mkdir(parents=True)
    (tmp_path / "home" / ".dstack" / "TASTE.md").write_text("- Rejected the sunset, because it tells me what to feel.\n")
    assert "Rejected the sunset" in dstack_studio.compile_personal_taste_block()
    (tmp_path / "TASTE.md").write_text("- Kept the crooked one, because nobody posed for it.\n")
    block = dstack_studio.compile_personal_taste_block()
    assert "crooked one" in block and "sunset" not in block


def test_shoot_adds_no_art_direction_of_its_own():
    """A plain prompt has to reach the model plain, or every picture gets the same look."""
    brief = "Two men carry a wardrobe down a narrow stair."
    sent = dstack_studio._shoot_prompt(
        brief, [], None, [], explicit_palette=False, ratio="3:4", transparent=False, masked=False, continuing=False
    )
    assert sent.startswith(brief)
    for word in ("light", "focus", "detail", "photograph", "grain"):
        assert word not in sent.removeprefix(brief).lower()


def test_shoot_does_not_judge_a_crowded_colorful_picture_like_a_poster(tmp_path):
    """The old default wanted calm ground and two hues, so it marked down any busy street."""
    picture = Image.new("RGB", (480, 640), "#ddd3bf")
    draw = ImageDraw.Draw(picture)
    for i in range(600):
        x, y = (i * 97) % 480, (i * 61) % 640
        draw.rectangle([x, y, x + 20, y + 28], fill=("#b3402c", "#2f5f8f", "#d9a52b", "#3f7a4d", "#241f1c")[i % 5])
    picture.save(tmp_path / "street.png")
    default = inspect.signature(dstack_studio.shoot_plate).parameters["preset"].default
    assert dstack_cli.pixel_audit(tmp_path / "street.png", preset="atelier-world")["tier1_pass"] is False
    verdict = dstack_darkroom.calibrate_jury(tmp_path / "street.png", preset=default, backend="local")
    assert verdict["tier1_pass"], verdict


def test_the_picture_guide_shows_references_the_way_shoot_reads_them(tmp_path):
    """The guide said role=path, which shoot takes for the name of a file."""
    guide = (SCRIPTS_DIR.parent / "references" / "pictures.md").read_text(encoding="utf-8")
    shown = re.findall(r"--ref (\S+?)<", guide)
    assert shown
    for role in shown:
        assert dstack_studio._parse_ref_spec(f"{role}{tmp_path / 'a.png'}")[0] == role.rstrip(":=") in dstack_studio._ROLE_GUIDES
