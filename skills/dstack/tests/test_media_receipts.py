"""Behavior checks for iterative world-media builds. Never contact a provider."""

import json
import sys
from pathlib import Path
from urllib.parse import unquote

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import dstack_media as media


def payload(project):
    source = (project / "media_bundle.js").read_text()
    return json.loads(source.removeprefix("window.__DSTACK_MEDIA__ = ").rstrip(";\n"))


def test_same_size_prompt_revision_updates_only_the_requested_art(tmp_path, monkeypatch):
    spec = {
        "pbr_size": 48,
        "swatches": {"surface": {"prompt": "brass", "size": [48, 48]}},
        "domes": {"studio": {"prompt": "morning", "size": [64, 32]}},
    }
    first = media.build_world_media_kit(tmp_path, spec)
    assert first["ok"]
    before = payload(tmp_path)
    calls = []
    synthesize = media.synthesize_local_image

    def record(name, *args, **kwargs):
        calls.append(name)
        return synthesize(name, *args, **kwargs)

    monkeypatch.setattr(media, "synthesize_local_image", record)
    second = media.build_world_media_kit(tmp_path, spec)
    assert second["media_bundle_sha256"] == first["media_bundle_sha256"]
    assert calls == []
    spec["swatches"]["surface"]["prompt"] = "oak"
    revised = media.build_world_media_kit(tmp_path, spec)
    assert revised["ok"] and calls == ["surface"]
    assert payload(tmp_path)["pbr"]["surface"]["albedo"] != before["pbr"]["surface"]["albedo"]
    assert payload(tmp_path)["domes"] == before["domes"]
    spec["domes"]["studio"]["prompt"] = "ocean"
    assert media.build_world_media_kit(tmp_path, spec)["ok"]
    assert calls == ["surface", "studio"]
    assert payload(tmp_path)["domes"] != before["domes"]


def test_missing_or_damaged_maps_are_repaired_without_regenerating_sources(tmp_path, monkeypatch):
    monkeypatch.setattr(media, "_resolve_vstudio_sdk_dir", lambda: None)
    spec = {
        "bundle_mode": "assets",
        "pbr_size": 32,
        "swatches": {"floor": {"prompt": "oak", "size": [32, 32]}},
        "plates": {"leaf #1": {"prompt": "fern", "size": [32, 48]}},
    }
    assert media.build_world_media_kit(tmp_path, spec)["ok"]
    first = payload(tmp_path)
    plate = first["plates"]["leaf #1"]
    assert "%23" in plate["roughness"]
    missing = tmp_path / unquote(plate["roughness"])
    damaged = tmp_path / first["pbr"]["floor"]["normal"]
    original = (missing.read_bytes(), damaged.read_bytes())
    missing.unlink()
    damaged.write_bytes(b"truncated")
    # Remnants from an earlier perception build cannot override the active map set.
    damaged.with_suffix(".png").write_bytes(b"obsolete")
    damaged.with_name("floor_ao.png").write_bytes(b"obsolete")
    repeated = media.build_world_media_kit(tmp_path, spec)
    assert repeated["ok"] and repeated["plates"]["leaf #1"]["cached"] and repeated["swatches"]["floor"]["cached"]
    assert (missing.read_bytes(), damaged.read_bytes()) == original
    assert payload(tmp_path) == first


def test_requested_video_cannot_silently_disappear_or_reuse_an_old_clip(tmp_path, monkeypatch):
    monkeypatch.setattr(media.shutil, "which", lambda _: None)
    old = tmp_path / "media_bundle.js"
    old.write_text("previous")
    clip = tmp_path / "assets/video/cloud.webm"
    clip.parent.mkdir(parents=True)
    clip.write_bytes(b"old clip")
    failed = media.build_world_media_kit(tmp_path, {"videos": {"cloud": "rain"}})
    assert not failed["ok"]
    assert "videos.cloud" in failed["errors"][0] and "FFmpeg" in failed["errors"][0]
    assert old.read_text() == "previous"


def test_reference_and_style_changes_invalidate_only_dependent_images(tmp_path, monkeypatch):
    calls = []

    def fake_image(prompt, path, **opts):
        calls.append(path.stem)
        if prompt == "fail":
            raise RuntimeError("simulated provider failure")
        Image.new("RGB", opts["resize_to"], "white" if prompt == "snow" else "blue").save(path)
        return {"ok": True, "path": str(path), "sha256": media._sha256_file(path)}

    monkeypatch.setattr(media, "generate_nb3_image", fake_image)
    ref = tmp_path / "ref.png"
    Image.new("RGB", (8, 8), "red").save(ref)
    spec = {
        "style_bible_prompt": "snow",
        "pbr_size": 32,
        "swatches": {"paper": {"prompt": "cotton", "size": [32, 32]}},
        "domes": {"sky": {"prompt": "sky", "size": [64, 32], "ref_images": [["style", str(ref)]]}},
    }
    assert media.build_world_media_kit(tmp_path, spec, backend="gemini")["ok"]
    assert sorted(calls) == ["paper", "sky", "style_bible"]
    calls.clear()
    spec["bundle_mode"] = "assets"
    assert media.build_world_media_kit(tmp_path, spec, backend="gemini")["ok"] and not calls
    Image.new("RGB", (8, 8), "green").save(ref)
    assert media.build_world_media_kit(tmp_path, spec, backend="gemini")["ok"] and calls == ["sky"]
    calls.clear()
    spec["style_bible_prompt"] = "ocean"
    assert media.build_world_media_kit(tmp_path, spec, backend="gemini")["ok"]
    assert calls == ["style_bible", "paper"]
    spec["domes"]["sky"]["prompt"] = "fail"
    failed = media.build_world_media_kit(tmp_path, spec, backend="gemini")
    assert not failed["ok"] and "domes.sky failed: simulated provider failure" in failed["errors"]


def test_invalid_media_name_rejected_before_generation(tmp_path, monkeypatch):
    monkeypatch.setattr(media, "generate_nb3_image", lambda *args, **kwargs: pytest.fail("unexpected model call"))
    with pytest.raises(ValueError, match="Invalid plates asset name"):
        media.build_world_media_kit(tmp_path, {"plates": {"../poster": "oak"}}, backend="gemini")


def test_perception_rebuilds_only_changed_swatch_and_switches_map_set(tmp_path, monkeypatch):
    import dstack_darkroom

    calls = []
    extract = dstack_darkroom.extract_relief_maps

    def local_relief(*args, **kwargs):
        assert kwargs["backend"] == "gemini"
        calls.append(kwargs["prefix"])
        kwargs["backend"] = "local"
        return extract(*args, **kwargs)

    def local_image(prompt, path, **opts):
        color = "black" if "slate" in prompt else "white"
        Image.new("RGB", opts["resize_to"], color).save(path)
        return {"ok": True, "path": str(path), "sha256": media._sha256_file(path)}

    monkeypatch.setattr(media, "generate_nb3_image", local_image)
    monkeypatch.setattr(dstack_darkroom, "extract_relief_maps", local_relief)
    spec = {
        "bundle_mode": "assets",
        "swatches": {name: {"prompt": "paper", "size": [48, 48]} for name in ("a", "b")},
        "pbr_size": 48,
        "pbr_perception": True,
    }
    assert media.build_world_media_kit(tmp_path, spec, backend="gemini")["ok"]
    assert sorted(calls) == ["a", "b"]
    calls.clear()
    spec["swatches"]["b"]["prompt"] = "slate"
    assert media.build_world_media_kit(tmp_path, spec, backend="gemini")["ok"]
    assert calls == ["b"]
    assert payload(tmp_path)["pbr"]["a"]["ao"].endswith("_ao.png")
    spec["pbr_perception"] = False
    assert media.build_world_media_kit(tmp_path, spec, backend="gemini")["ok"]
    assert calls == ["b"]
    for maps in payload(tmp_path)["pbr"].values():
        assert maps.keys() == {"albedo", "normal", "roughness"}
        assert maps["normal"].endswith("_normal.webp")
