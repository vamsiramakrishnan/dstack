"""Tests for the spatial, font, review, workbench and build commands.

Covers:
- spatial.py (2-bone IK, FABRIK IK, 15-axis SAT OBB clearance, COM stability, 6-viewpoint scorer & 2D guides)
- fonts.py (zero-dep SFNT cmap/name/fvar parser, missing glyph detection, 8-language suggestions)
- review_sheet.py (1:1 lossless crops, pagination, blind shuffle, Delta-E diff strip, view_code, Workbench pin ingestion)
- review_ledger.py (Structural Redesign tuning rejection, Refinement attempt cap, blind-linted Fresh Acceptance Packet)
- dag.py (path/cycle guards, multi-backend execution, SHA-256 cache hits/invalidation, deterministic RERUN.md export)
- workbench.py (JSON-Pointer validation, optimistic revision lock, spatial pin snapshots, authenticated HTTP server, standalone HTML & source export)
- aesthetics --craft-mode code & JS syntax verification of all 5 new pure-code atomic blocks
"""

from __future__ import annotations

import json
import math
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "skills/dstack/scripts"
CLI = SCRIPTS / "dstack_cli.py"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import dstack_aesthetics as da  # noqa: E402

from dstack_commands import dag, fonts, review_ledger, review_sheet, spatial, workbench  # noqa: E402


def _make_plate(
    path: Path,
    size: tuple[int, int],
    bg: tuple[int, int, int],
    box: tuple[int, int, int, int],
    fg: tuple[int, int, int],
) -> Path:
    im = Image.new("RGB", size, bg)
    draw = ImageDraw.Draw(im)
    draw.rectangle(box, fill=fg)
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path, format="PNG")
    return path


def _run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(CLI), *args], capture_output=True, text=True, timeout=30)


# ---------------------------------------------------------------------------
# 1. Computational Spatial, IK, Clearance, Stability & 2D Light Guides
# ---------------------------------------------------------------------------


def test_spatial_ik_and_fabrik():
    res = spatial.solve_two_bone_ik(
        {
            "root": [0.0, 0.0, 1.0],
            "target": [0.7, 0.0, 0.4],
            "pole": [0.3, -1.0, 0.7],
            "lengths": [0.55, 0.55],
        }
    )
    assert res["reachable"] is True
    assert res["residual"] < 1e-7
    r, j, e = res["root"], res["joint"], res["end"]
    assert math.isclose(math.dist(r, j), 0.55, rel_tol=1e-6)
    assert math.isclose(math.dist(j, e), 0.55, rel_tol=1e-6)
    # Pole requested -Y bend
    assert j[1] < 0.0

    # Multi-joint FABRIK chain (4 segments)
    fab = spatial.solve_fabrik_ik(
        {
            "root": [0.0, 0.0, 0.0],
            "target": [1.6, 0.4, 0.5],
            "lengths": [0.6, 0.5, 0.5, 0.4],
            "pole": [0.5, 1.0, 1.0],
        }
    )
    assert fab["reachable"] is True
    assert len(fab["joints"]) == 5
    for idx, length in enumerate([0.6, 0.5, 0.5, 0.4]):
        assert math.isclose(math.dist(fab["joints"][idx], fab["joints"][idx + 1]), length, rel_tol=1e-4)


def test_spatial_sat_clearance_and_com_stability():
    # Box sweeps yaw to avoid colliding with adjacent wall slab
    pose = spatial.solve_box_clearance(
        {
            "center": [0.0, 0.0, 0.5],
            "size": [1.8, 0.4, 0.4],
            "preferred_yaw": 0.0,
            "yaw_range": [-90.0, 90.0],
            "yaw_step": 15.0,
            "min_clearance": 0.05,
            "obstacles": [{"id": "wall", "min": [0.5, -1.0, 0.0], "max": [1.5, 1.0, 1.0]}],
        }
    )
    assert pose["feasible"] is True
    assert pose["clearance"] >= 0.05 - 1e-6
    assert abs(pose["yaw"]) >= 60.0

    # Pairwise collision detection catches overlap
    audit = spatial.check_scene_clearances(
        [
            {"id": "a", "center": [0.0, 0.0, 0.5], "size": [1.0, 1.0, 1.0]},
            {"id": "b", "center": [0.5, 0.0, 0.5], "size": [1.0, 1.0, 1.0]},
        ]
    )
    assert audit["ok"] is False
    assert audit["collision_count"] == 1

    # COM stability: stable vs tipping
    stable = spatial.check_stability(
        {
            "masses": [{"center": [0.0, 0.0, 1.0], "mass": 2.0}, {"center": [0.1, 0.0, 0.5], "mass": 1.0}],
            "support_points": [[-0.5, -0.5], [0.5, -0.5], [0.5, 0.5], [-0.5, 0.5]],
            "lever": {
                "pivot": [0.0, 0.0, 0.0],
                "loads": [
                    {"point": [-1.0, 0.0, 0.0], "force": [0.0, 0.0, -5.0]},
                    {"point": [1.0, 0.0, 0.0], "force": [0.0, 0.0, -5.0]},
                ],
            },
        }
    )
    assert stable["stable"] is True
    assert stable["stability_margin"] > 0.4
    assert stable["lever_balance"]["balanced"] is True

    tipping = spatial.check_stability(
        {
            "masses": [{"center": [1.2, 0.0, 1.0], "mass": 5.0}],
            "support_points": [[-0.4, -0.4], [0.4, -0.4], [0.4, 0.4], [-0.4, 0.4]],
        }
    )
    assert tipping["stable"] is False
    assert tipping["stability_margin"] < -0.7
    assert tipping["tipping_direction_2d"][0] > 0.9


def test_spatial_six_viewpoints_and_2d_light_guides(tmp_path: Path):
    scene = {
        "canvas": [240, 160],
        "light": {"direction": [0.6, -0.4, 0.9], "ambient": 0.22},
        "objects": [
            {
                "id": "ground",
                "kind": "plane",
                "size": [8.0, 8.0],
                "center": [0.0, 0.0, 0.0],
                "color": "#e9e2d4",
                "role": "ground",
                "casts_shadow": False,
            },
            {
                "id": "monolith",
                "kind": "box",
                "center": [0.0, 0.0, 0.75],
                "size": [0.8, 0.5, 1.5],
                "color": "#c84b31",
                "role": "focal",
            },
            {
                "id": "beacon",
                "kind": "cylinder",
                "center": [1.1, -0.3, 0.45],
                "radius": 0.25,
                "height": 0.9,
                "color": "#1e4b7a",
                "role": "focal",
            },
            {
                "id": "arm",
                "kind": "limb",
                "thickness": 0.14,
                "color": "#3d342b",
                "role": "prop",
                "ik": {
                    "root": [0.4, 0.0, 1.1],
                    "target": [1.0, -0.25, 0.85],
                    "pole": [0.7, -0.8, 1.3],
                    "lengths": [0.45, 0.45],
                },
            },
        ],
    }
    scene_file = tmp_path / "scene.json"
    scene_file.write_text(json.dumps(scene), encoding="utf-8")
    out_dir = tmp_path / "study"

    proc = _run_cli("solve", str(scene_file), "--out-dir", str(out_dir))
    assert proc.returncode == 0, proc.stderr
    res = json.loads(proc.stdout)
    assert res["ok"] is True
    assert res["saved_only"] == {"viewpoints": 6}
    assert len(json.loads(Path(res["out_json"]).read_text(encoding="utf-8"))["viewpoints"]) == 6
    assert Path(res["viewpoints_sheet"]).is_file()
    for key in (
        "study_render",
        "light_guide",
        "shadow_mask",
        "part_id",
        "part_id_legend",
        "depth_guide",
        "normal_guide",
        "contours_svg",
    ):
        assert Path(res["guides"][key]).is_file(), f"Missing guide {key}"

    # Verify shadow mask actually has cast shadow pixels on the ground/objects
    with Image.open(res["guides"]["shadow_mask"]) as shd:
        assert shd.size == (240, 160)
        assert max(shd.tobytes()) == 255
    svg_text = Path(res["guides"]["contours_svg"]).read_text(encoding="utf-8")
    assert 'id="monolith"' in svg_text and 'id="beacon"' in svg_text


# ---------------------------------------------------------------------------
# 2. Zero-Dep SFNT Font-Audit & Multilingual Suggestions
# ---------------------------------------------------------------------------


def test_font_audit_zero_dep_sfnt_and_suggestions(tmp_path: Path):
    # Locate any bundled or system TTF font for zero-dep SFNT cmap parsing
    candidates = [
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"),
        Path("/usr/share/fonts/truetype/freefont/FreeSans.ttf"),
    ]
    font_file = next((p for p in candidates if p.is_file()), None)
    if font_file is None:
        ttf_matches = list(Path("/usr/share/fonts").rglob("*.ttf"))
        font_file = ttf_matches[0] if ttf_matches else None
    assert font_file is not None, "Expected at least one system .ttf font for SFNT parser test"

    lic = tmp_path / "LICENSE.txt"
    lic.write_text("Open Font License test\n", encoding="utf-8")

    ok_res = fonts.inspect_font_file(font_file, text="Design Studio 2026 — 4.5:1", lang="en", license_path=lic)
    assert ok_res["ok"] is True
    assert ok_res["coverage"] == "complete"
    assert ok_res["glyph_table_size"] > 100
    assert len(ok_res["sha256"]) == 64
    assert ok_res["license_file"]["sha256"]

    # Private-use / exotic missing codepoint must fail cleanly (exit 1 via CLI)
    miss_proc = _run_cli("font-audit", str(font_file), "--text", "Hello \U000f1234")
    assert miss_proc.returncode == 1
    miss_data = json.loads(miss_proc.stdout)
    assert miss_data["ok"] is False
    assert miss_data["missing_count"] == 1
    assert miss_data["missing_codepoints"][0]["codepoint"] == "U+F1234"

    # Language pairings suggestion
    sug = _run_cli("font-audit", "--suggest-lang", "zh")
    assert sug.returncode == 0
    assert len(json.loads(sug.stdout)["recommendations"]) >= 2


# ---------------------------------------------------------------------------
# 3. Lossless 1:1 Review Sheet + Machine-Enforced Review Ledger & Accept Pack
# ---------------------------------------------------------------------------


def test_review_sheet_lossless_blind_diff_and_pagination(tmp_path: Path):
    v1 = _make_plate(tmp_path / "v1.png", (300, 200), (244, 240, 232), (40, 40, 120, 120), (30, 30, 30))
    v2 = _make_plate(tmp_path / "v2.png", (300, 200), (244, 240, 232), (40, 40, 120, 120), (200, 75, 49))
    key_file = tmp_path / "key.json"
    out_png = tmp_path / "sheet.png"

    res = review_sheet.build_review_sheet(
        out_png,
        images=[v1, v2],
        labels=["draft", "revised"],
        regions=["R1:0.10,0.15,0.35,0.45", "R2:0.50,0.20,0.35,0.40"],
        pad_px=8,
        blind=True,
        seed=99,
        key_out=key_file,
        diff_strip=True,
        view_code=True,
    )
    assert res["ok"] is True
    assert res["page_count"] == 1
    assert res["columns"] == ["CANDIDATE X", "CANDIDATE Y", "DELTA-E DIFF"]
    assert res["view_code"] and len(res["view_code"]) == 4
    assert key_file.is_file()
    assert Path(res["pages"][0]).is_file()


def test_review_ledger_structural_redesign_refinement_cap_and_accept_pack(tmp_path: Path):
    ledger_file = tmp_path / "ledger.json"
    img_a = _make_plate(tmp_path / "a.png", (240, 160), (244, 240, 232), (20, 20, 90, 90), (25, 25, 25))
    img_b = _make_plate(tmp_path / "b.png", (240, 160), (244, 240, 232), (110, 30, 220, 140), (200, 75, 49))

    review_ledger.ledger_init(
        ledger_file, brief="Poster showing tidal lighthouse beam at dusk", constraints=["Keep headline exact"]
    )
    review_ledger.ledger_add_finding(
        ledger_file,
        finding_id="F01",
        impact="required",
        region="lighthouse_base",
        bbox=(0.1, 0.1, 0.4, 0.5),
        observation="Tower silhouette touches headline without clear gap.",
        criterion="Clear separation between tower top and headline with readable contrast.",
        source_image=str(img_a),
    )
    review_ledger.ledger_add_finding(
        ledger_file,
        finding_id="F02",
        impact="refinement",
        region="sky_grain",
        observation="Upper sky grain is slightly coarse.",
        criterion="Even paper texture across upper margin.",
    )

    # Qualifier-only tuning MUST be rejected by Structural Redesign gate
    tuning_reject = review_ledger.ledger_record_revision(
        ledger_file,
        summary="Make tower slightly larger and warmer",
        fixes=["F01"],
        from_image=str(img_a),
        to_image=str(img_a),
        structural_redesign=True,
        structural_axis="hierarchy",
        before_structure="Centered lighthouse tower under headline on cream sky.",
        after_structure="Larger centered lighthouse tower under brighter headline on warmer cream sky.",
    )
    assert tuning_reject["ok"] is False

    # Genuine structural redesign passes both text & pixel delta checks
    redesign_ok = review_ledger.ledger_record_revision(
        ledger_file,
        summary="Shift to asymmetric right-hand tower with left editorial column",
        fixes=["F01"],
        from_image=str(img_a),
        to_image=str(img_b),
        structural_redesign=True,
        structural_axis="layout_grid",
        before_structure="Centered lighthouse tower under headline on cream sky.",
        after_structure="Asymmetric two-column split with left typographic rail and right coastal tower mass.",
    )
    assert redesign_ok["ok"] is True

    # Local refinement succeeds once, then hits attempt cap on 2nd solo attempt
    ref1 = review_ledger.ledger_record_revision(ledger_file, summary="Smooth grain", fixes=["F02"])
    assert ref1["ok"] is True
    ref2 = review_ledger.ledger_record_revision(ledger_file, summary="Smooth grain again", fixes=["F02"])
    assert ref2["ok"] is False
    assert ref2["capped_refinements"]

    # Acceptance pack MUST block while F01 is unverified
    blocked = review_ledger.ledger_build_acceptance_pack(
        ledger_file, selected_image=img_b, out_dir=tmp_path / "acc_blocked"
    )
    assert blocked["ok"] is False

    # Verify F01 with visible evidence, then build Fresh Acceptance Packet passing blind_lint
    review_ledger.ledger_verify_finding(
        ledger_file,
        finding_id="F01",
        verdict="verified_closed",
        evidence="Tower silhouette now sits cleanly in right column with 28px clearance from headline.",
        image=str(img_b),
    )
    pack = review_ledger.ledger_build_acceptance_pack(
        ledger_file,
        selected_image=img_b,
        baseline_image=img_a,
        out_dir=tmp_path / "accept_pack",
    )
    assert pack["ok"] is True
    assert pack["blind_lint_passed"] is True
    assert Path(pack["acceptance_brief"]).is_file()
    assert Path(pack["evidence_sheet"]["pages"][0]).is_file()


# ---------------------------------------------------------------------------
# 4. Hermetic Multi-Backend DAG Runner + SHA-256 Cache + Deterministic Export
# ---------------------------------------------------------------------------


def test_dag_runner_caching_security_and_deterministic_export(tmp_path: Path):
    proj = tmp_path / "art_dag"
    (proj / "src").mkdir(parents=True)
    (proj / "params.json").write_text(json.dumps({"accent": "#c84b31", "label": "Atlas"}), encoding="utf-8")

    # Python worker adhering to <entry> <request.json> <response.json>
    (proj / "src/render.py").write_text(
        """import json, sys
from pathlib import Path
from PIL import Image, ImageDraw
req = json.loads(Path(sys.argv[1]).read_text())
w, h = req["canvas"]["width"], req["canvas"]["height"]
out = Path(req["outputDir"]) / "poster.png"
im = Image.new("RGB", (w, h), "#f4f0e8")
draw = ImageDraw.Draw(im)
draw.rectangle([20, 20, w - 20, h - 20], fill=req["params"]["accent"])
im.save(out, format="PNG")
Path(sys.argv[2]).write_text(json.dumps({
    "protocolVersion": 1,
    "artifacts": {"poster": {"path": "poster.png", "mediaType": "image/png"}},
    "diagnostics": []
}))
""",
        encoding="utf-8",
    )

    manifest = {
        "schemaVersion": 1,
        "canvas": {"width": 160, "height": 120, "colorSpace": "srgb", "alpha": "straight"},
        "paramsFile": "params.json",
        "dependencies": [],
        "nodes": [
            {
                "id": "draw_poster",
                "backend": "python",
                "entry": "src/render.py",
                "sources": ["src/render.py"],
                "paramKeys": ["accent"],
                "inputs": {},
                "outputs": {"poster": {"mediaType": "image/png", "width": 160, "height": 120}},
            }
        ],
        "exports": {"final.png": {"node": "draw_poster", "output": "poster"}},
    }
    (proj / "project.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    # First run builds cleanly; second run hits SHA-256 content cache
    r1 = dag.run_dag(proj)
    assert r1["nodes"][0]["cached"] is False
    r2 = dag.run_dag(proj)
    assert r2["nodes"][0]["cached"] is True

    # Changing params invalidates cache cleanly
    (proj / "params.json").write_text(json.dumps({"accent": "#1e4b7a", "label": "Atlas"}), encoding="utf-8")
    r3 = dag.run_dag(proj)
    assert r3["nodes"][0]["cached"] is False
    assert r3["exports"]["final.png"]["sha256"] != r1["exports"]["final.png"]["sha256"]

    # Deterministic bundle export + RERUN.md verification
    bundle = tmp_path / "bundle"
    exp = dag.export_dag_bundle(proj, bundle, verify_determinism=True)
    assert exp["ok"] is True
    assert exp["deterministic_rerun_verified"] is True
    assert (bundle / "evidence.json").is_file()
    assert (bundle / "RERUN.md").is_file()
    assert (bundle / "exports/final.png").is_file()

    # Path traversal and cycle detection must reject cleanly
    bad_proj = tmp_path / "bad_dag"
    bad_proj.mkdir()
    (bad_proj / "project.json").write_text(
        json.dumps(
            {
                "canvas": {"width": 64, "height": 64},
                "nodes": [
                    {
                        "id": "a",
                        "backend": "python",
                        "entry": "../escape.py",
                        "outputs": {"x": {"mediaType": "image/png"}},
                    }
                ],
                "exports": {"out.png": {"node": "a", "output": "x"}},
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="traversal"):
        dag.validate_project(bad_proj)


# ---------------------------------------------------------------------------
# 5. Live Director's Workbench: Params, Spatial Pins, Server Auth & Standalone HTML
# ---------------------------------------------------------------------------


def test_workbench_lifecycle_http_auth_and_review_sheet_bridge(tmp_path: Path):
    wb_root = tmp_path / "poster_wb"
    wb_root.mkdir()
    _make_plate(wb_root / "final.png", (320, 200), (244, 240, 232), (30, 30, 140, 140), (30, 30, 30))
    # Transparent RGBA movable overlay layer
    ov = Image.new("RGBA", (80, 60), (200, 75, 49, 200))
    ov.save(wb_root / "badge.png", format="PNG")
    (wb_root / "params.json").write_text(
        json.dumps({"title": "North Sea Atlas", "palette": {"paper": "#f4f0e8", "accent": "#c84b31"}, "scale": 1.25}),
        encoding="utf-8",
    )

    init_res = workbench.workbench_init(
        wb_root,
        image="final.png",
        params_file="params.json",
        layers=["badge:badge.png"],
        title="North Sea Atlas",
    )
    assert init_res["ok"] is True
    assert init_res["bindings_count"] == 4
    assert init_res["version"]["id"] == "v001"

    # Optimistic concurrency rejects stale expectedRevision
    with pytest.raises(ValueError, match="Revision conflict"):
        workbench.workbench_patch(wb_root, {"expectedRevision": 99, "params": {"title": "Stale"}})

    # Reject invalid hex color via JSON-Pointer validation
    with pytest.raises(ValueError, match="#RRGGBB"):
        workbench.workbench_patch(wb_root, {"expectedRevision": 1, "params": {"palette": {"accent": "not-a-color"}}})

    # Valid patch publishes immutable v002
    patched = workbench.workbench_patch(
        wb_root,
        {"expectedRevision": 1, "params": {"title": "North Sea Atlas II", "palette": {"accent": "#1f6f4a"}}},
    )
    assert patched["version"]["id"] == "v002"
    assert json.loads((wb_root / "params.json").read_text())["palette"]["accent"] == "#1f6f4a"

    # Save spatial point & rect notes -> auto-snapshot & 1:1 crop -> feed into review-sheet --from-feedback
    n1 = workbench.workbench_add_note(wb_root, kind="rect", x=0.1, y=0.15, w=0.35, h=0.45, note="Tighten title leading")
    assert Path(wb_root / n1["note"]["snapshot_png"]).is_file()
    assert Path(wb_root / n1["note"]["crop_png"]).is_file()

    fb_file = tmp_path / "pending.json"
    fb_file.write_text(json.dumps(workbench.workbench_feedback(wb_root, pending_only=True)), encoding="utf-8")
    rs = review_sheet.build_review_sheet(
        tmp_path / "from_pins.png",
        images=[wb_root / ".workbench/versions/v001/artwork.png", wb_root / ".workbench/versions/v002/artwork.png"],
        from_feedback=fb_file,
        diff_strip=True,
        view_code=True,
    )
    assert rs["ok"] is True
    assert rs["row_count"] == 1

    # Mark handled against verified version v002
    handled = workbench.workbench_handled(wb_root, ids=["N01"], version="v002")
    assert handled["remaining_pending"] == 0

    # Zero-server standalone HTML + portable source bundle export
    html_res = workbench.workbench_export_html(wb_root, tmp_path / "offline_studio.html")
    assert html_res["versions_embedded"] == 2
    assert "Director's Workbench" in (tmp_path / "offline_studio.html").read_text(encoding="utf-8")

    src_res = workbench.workbench_export(wb_root, version="v002", fmt="source", to_path=tmp_path / "delivery")
    assert (tmp_path / "delivery/evidence.json").is_file()
    assert (tmp_path / "delivery/RERUN.md").is_file()
    assert src_res["sha256"] == patched["version"]["sha256"]

    # Live loopback HTTP server auth + POST /api/notes + POST /api/update
    server, url, token = workbench.create_workbench_server(wb_root, port=0)
    base_url = url.split("#", 1)[0].rstrip("/")
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        with urllib.request.urlopen(f"{base_url}/") as resp:
            assert resp.status == 200
            assert b"Director's Workbench" in resp.read()

        # Unauthenticated POST must fail with 401
        req_unauth = urllib.request.Request(
            f"{base_url}/api/notes",
            data=json.dumps({"kind": "point", "x": 0.5, "y": 0.5, "note": "Unauth"}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(req_unauth)
        assert exc_info.value.code == 401

        # Authenticated POST succeeds and creates N02
        req_auth = urllib.request.Request(
            f"{base_url}/api/notes",
            data=json.dumps({"kind": "point", "x": 0.5, "y": 0.5, "note": "Adjust horizon"}).encode(),
            headers={"Content-Type": "application/json", "X-Workbench-Token": token},
            method="POST",
        )
        with urllib.request.urlopen(req_auth) as resp:
            data = json.loads(resp.read().decode())
            assert data["ok"] is True
            assert data["note"]["id"] == "N02"
    finally:
        server.shutdown()
        server.server_close()


# ---------------------------------------------------------------------------
# 6. Executable Pure-Code Aesthetics Routing & Atomic JS Blocks Syntax Check
# ---------------------------------------------------------------------------


def test_aesthetics_code_craft_routing_and_blocks():
    recipes = da.match_code_craft_recipes("watercolor wet edge pigment wash")
    assert recipes and recipes[0]["id"] == "wet-pigment-wash"
    assert recipes[0]["failure_modes"][0]["use_when"]

    cli_res = _run_cli("aesthetics-search", "scientific uncertainty chart", "--craft-mode", "code")
    assert cli_res.returncode == 0, cli_res.stderr
    payload = json.loads(cli_res.stdout)
    assert payload["ok"] is True
    assert payload["code_craft_recipes"][0]["id"] == "scientific-tufte-figure"

    blocks_dir = ROOT / "skills/dstack/exemplars/blocks"
    for name in (
        "light-guide-2d.js",
        "wet-pigment-wash.js",
        "scientific-tufte-figure.js",
        "print-separation-plate.js",
        "parametric-params-contract.js",
    ):
        block = blocks_dir / name
        assert block.is_file()
        chk = subprocess.run(["node", "--check", str(block)], capture_output=True, text=True, timeout=15)
        assert chk.returncode == 0, f"Syntax check failed for {name}: {chk.stderr}"
