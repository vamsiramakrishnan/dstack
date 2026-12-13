"""Verify shot direction at the provider boundary and across real, offline WebM encoding."""

import json
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))
import dstack_media as media


@pytest.fixture
def spec():
    example = (SKILL / "references/directing-video.md").read_text().split("```json\n", 1)[1].split("```", 1)[0]
    return json.loads(example)


def _payload(project):
    script = (project / "media_bundle.js").read_text()
    return json.loads(script.removeprefix("window.__DSTACK_MEDIA__ = ").rstrip(";\n"))


def _mock_omni(monkeypatch, data):
    # Never contact live providers, including a style board on a video-only build.
    create = Mock(return_value=SimpleNamespace(output_video=SimpleNamespace(data=data)))
    client = SimpleNamespace(interactions=SimpleNamespace(create=create))
    monkeypatch.setattr(media, "_get_genai_client", lambda **opts: client)
    monkeypatch.setattr(media, "generate_nb3_image", lambda *a, **kw: pytest.fail("unexpected image request"))
    return create


def test_one_directed_request_per_new_take_and_no_loop_crossfade(tmp_path, spec, monkeypatch):
    create = _mock_omni(monkeypatch, b"clip")
    monkeypatch.setattr(media.shutil, "which", lambda _: "/usr/bin/ffmpeg")
    commands = []

    def encode(command, **kwargs):
        commands.append(command)
        Path(command[-1]).write_bytes(b"encoded")
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(media.subprocess, "run", encode)
    first = media.build_world_media_kit(tmp_path, spec, backend="gemini")
    assert first["ok"]
    create.assert_called_once()
    request = create.call_args.kwargs
    assert request["response_format"]["duration"] == "5s"
    assert request["response_format"]["type"] == "video"
    text = request["input"][0]["text"]
    shot = spec["videos"]["footprint"]
    for field in ("prompt", "opening", "action", "ending", "camera", "continuity"):
        assert shot[field] in text
    assert "1-second hold" in text
    assert "xfade" not in " ".join(commands[0])
    assert "tpad=stop_mode=clone" in " ".join(commands[0])
    bundle = _payload(tmp_path)
    assert bundle["videos"]["footprint"] == "assets/video/footprint.webm"
    assert bundle["videoShots"] == {"footprint": {"durationSec": 6, "holdSec": 1}}
    assert media.build_world_media_kit(tmp_path, spec, backend="gemini")["videos"]["footprint"]["cached"]
    create.assert_called_once()
    shot["camera"] = "Lower the camera to the height of the pebble."
    assert media.build_world_media_kit(tmp_path, spec, backend="gemini")["ok"]
    assert create.call_count == 2 and shot["camera"] in create.call_args.kwargs["input"][0]["text"]
    spec["videos"] = {"footprint": "Light on the water"}
    assert media.build_world_media_kit(tmp_path, spec, backend="gemini")["ok"]
    assert create.call_args.kwargs["input"] == [{"type": "text", "text": "Light on the water"}]
    assert "xfade=" in " ".join(commands[-1])
    assert "videoShots" not in _payload(tmp_path)


@pytest.mark.parametrize(
    "edit",
    [
        {"action": ""},
        {"camera": 0},
        {"continuity": None},
        {"mode": "loop"},
        {"hold_sec": -1},
        {"hold_sec": 0.033},
        {"duration_sec": 2},
        {"duration_sec": 4.5},
    ],
)
def test_incomplete_direction_fails_before_any_request(tmp_path, spec, edit, monkeypatch):
    create = _mock_omni(monkeypatch, b"clip")
    spec["videos"]["footprint"].update(edit)
    with pytest.raises(ValueError, match=r"videos\.footprint"):
        media.build_world_media_kit(tmp_path, spec, backend="gemini")
    create.assert_not_called()


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="Needs FFmpeg with VP9")
def test_encoded_take_keeps_both_endpoints_and_twenty_frame_hold(tmp_path, spec, monkeypatch):
    source = tmp_path / "take.mp4"
    # Three distinct intervals make a trimmed opening or crossfade at the end observable.
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=red:s=160x90:r=20:d=5",
            "-vf",
            "drawbox=c=green:t=fill:enable='gte(t,1)',drawbox=c=blue:t=fill:enable='gte(t,4)'",
            "-c:v",
            "mpeg4",
            str(source),
        ],
        check=True,
        capture_output=True,
    )
    create = _mock_omni(monkeypatch, source.read_bytes())
    report = media.build_world_media_kit(tmp_path, spec, backend="gemini")
    assert report["ok"]
    clip = report["videos"]["footprint"]["path"]
    pixels = subprocess.check_output(
        ["ffmpeg", "-loglevel", "error", "-i", clip, "-vf", "scale=1:1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    )
    assert len(pixels) == 120 * 3
    assert pixels[0] > 220 and pixels[2] < 30
    assert pixels[50 * 3 + 1] > 90
    for frame in range(99, 120):
        assert pixels[frame * 3 + 2] > 220 and pixels[frame * 3] < 30
    proof = media.build_world_media_kit(tmp_path, spec)
    assert proof["videos"]["footprint"]["timing_only"] is True
    create.assert_called_once()
