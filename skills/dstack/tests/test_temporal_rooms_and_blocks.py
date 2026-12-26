"""Unit and integration tests for Track 1 (video-qa / BT.709 / shutter), Track 2 (review rooms), and Track 3 (audio-flex + blocks)."""

from __future__ import annotations

import array
import json
import math
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "skills/dstack/scripts"
SDK_PY = ROOT / "skills/visual-essay-studio/sdk/python"
CLI = SCRIPTS / "dstack_cli.py"
for p in (str(SCRIPTS), str(SDK_PY)):
    if p not in sys.path:
        sys.path.insert(0, p)

from visual_essay_sdk import cinema  # noqa: E402

from dstack_commands.audio_flex import bake_audio_flex, parse_band_specs  # noqa: E402
from dstack_commands.rooms import listen_room, motion_pair, script_rehearse  # noqa: E402
from dstack_commands.temporal import (  # noqa: E402
    analyze_flash_and_cadence,
    analyze_tempo,
    check_color_headers,
    load_edit_plan,
    measure_loudness,
    parse_srt,
    verify_audio_sync,
    video_qa,
)


def _write_test_wav(
    path: Path,
    *,
    dur_sec: float = 2.0,
    rate: int = 48000,
    hits: list[tuple[float, float, float]] | None = None,
    bg_amp: float = 0.01,
) -> Path:
    """Write a deterministic 16-bit stereo 48kHz WAV with optional damped sine strikes (t_sec, freq_hz, amp)."""
    n = int(round(dur_sec * rate))
    buf = array.array("h", [0] * (n * 2))
    hits = hits or []
    for i in range(n):
        t = i / rate
        v = bg_amp * math.sin(2.0 * math.pi * 110.0 * t)
        for t0, freq, amp in hits:
            dt = t - t0
            if 0.0 <= dt <= 0.14:
                env = math.exp(-dt * 32.0) * (1.0 - math.exp(-dt * 800.0))
                v += amp * env * math.sin(2.0 * math.pi * freq * dt)
        s = max(-32767, min(32767, int(round(v * 32767.0))))
        buf[i * 2] = s
        buf[i * 2 + 1] = s
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(buf.tobytes())
    return path


def _make_moving_frames(frame_dir: Path, *, count: int = 48, flash: bool = False) -> Path:
    """Create a deterministic sequence of moving JPEG frames (or a deliberate strobing flash sequence)."""
    frame_dir.mkdir(parents=True, exist_ok=True)
    for i in range(count):
        if flash:
            col = (245, 245, 245) if (i % 2 == 0) else (10, 10, 10)
            im = Image.new("RGB", (320, 180), col)
        else:
            im = Image.new("RGB", (320, 180), (24, 28, 36))
            draw = ImageDraw.Draw(im)
            # First half moves briskly across periphery; middle rests briefly; last part surges.
            if 16 <= i < 36:
                x = 120
            else:
                x = 20 + (i * 6) % 240
            draw.rectangle([x, 30, x + 56, 148], fill=(229, 154, 60))
            draw.ellipse([280 - (x % 220), 20, 310 - (x % 220), 70], fill=(90, 185, 140))
        im.save(frame_dir / f"f_{i:05d}.jpg", format="JPEG", quality=92)
    return frame_dir


def test_srt_and_edit_json_plan_parsing(tmp_path: Path):
    srt_text = (
        "1\n00:00:00,250 --> 00:00:04,250\nBefore vaccination, smallpox killed one in twenty children.\n\n"
        "2\n00:00:08,500 --> 00:00:09,050\nRapid six word flash headline test.\n"
    )
    srt_path = tmp_path / "script.srt"
    srt_path.write_text(srt_text, encoding="utf-8")

    raw_cues = parse_srt(srt_text)
    assert len(raw_cues) == 2
    assert raw_cues[0]["words"] == 8

    plan = load_edit_plan(srt_path, fps=60.0)
    assert plan["ok"] is True
    assert plan["source_kind"] == "srt"
    assert plan["spoken_lines"] == 2
    assert len(plan["fast_reads"]) == 1  # cue 2 is 6 words in 0.55s -> >600 WPM
    assert len(plan["long_gaps"]) == 1  # 4.25s silence gap between cue 1 and cue 2

    edit_json = tmp_path / "edit.json"
    edit_json.write_text(
        json.dumps(
            [
                {"frame": 0, "kind": "action", "label": "Open", "carry": "Needle tip centers"},
                {
                    "frame": 60,
                    "kind": "copy",
                    "line": "Half a cent",
                    "readable": 60,
                    "read_until": 150,
                    "carry": "Same tip",
                },
            ]
        ),
        encoding="utf-8",
    )
    jplan = load_edit_plan(edit_json, fps=60.0)
    assert jplan["carry_coverage"] == 1.0
    assert jplan["cues"][1]["line"] == "Half a cent"


def test_cut_safe_shutter_times_and_linear_accumulation():
    # Frame 0 and cut frames MUST open strictly forward (no pre-cut sampling!)
    t0 = cinema.shutter_times(0, 24, samples=4, shutter=0.5, cut=False)
    assert all(t >= 0.0 for t in t0)

    t_cut = cinema.shutter_times(24, 24, samples=4, shutter=0.5, cut=True)
    assert all(t >= 1.0 for t in t_cut)

    t_mid = cinema.shutter_times(24, 24, samples=4, shutter=0.5, cut=False)
    assert min(t_mid) < 1.0 < max(t_mid)

    # Linear-light average of pure black (0) and pure white (255) is ~188 sRGB (0.5 linear), NOT 128!
    black = Image.new("RGB", (4, 4), (0, 0, 0))
    white = Image.new("RGB", (4, 4), (255, 255, 255))
    mid = cinema._accumulate_linear_rgb([black, white])
    r, g, b = mid.getpixel((0, 0))
    assert 184 <= r <= 190 and r == g == b


def test_bt709_encode_video_qa_tempo_flash_and_audio_sync(tmp_path: Path):
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("ffmpeg/ffprobe not installed")

    frames = _make_moving_frames(tmp_path / "frames", count=72)
    wav = _write_test_wav(tmp_path / "sound.wav", dur_sec=3.0, hits=[(0.50, 900.0, 0.72), (1.50, 1200.0, 0.78)])
    mp4 = tmp_path / "master.mp4"
    enc = cinema.encode_mp4(str(frames), str(mp4), wav_path=str(wav), fps=24, total_dur=3.0)
    assert enc["ok"] is True

    # 1. Container & coded H.264 VUI must both report Rec.709!
    color = check_color_headers(mp4, require_bt709=True)
    assert color["ok"] is True
    assert color["is_bt709_container"] is True
    assert color["is_bt709_vui"] is True
    assert color["container_vui_match"] is True

    # 2. Grain-immune tempo report locates center vs periphery activity & review windows.
    tempo = analyze_tempo(mp4, tail=0.5, window=0.6)
    assert tempo["ok"] is True
    assert len(tempo["inspect"]) >= 1
    assert "strongest" in tempo and tempo["strongest"]["mean_area"] >= tempo["inspect"][0]["mean_area"]

    # 3. Clean video passes flash check; deliberate strobing triggers flash_windows!
    clean_sig = analyze_flash_and_cadence(mp4)
    assert clean_sig["ok"] is True
    assert clean_sig["flash_windows"] == []

    flash_frames = _make_moving_frames(tmp_path / "flash_frames", count=48, flash=True)
    flash_mp4 = tmp_path / "flash.mp4"
    cinema.encode_mp4(str(flash_frames), str(flash_mp4), fps=24, total_dur=2.0)
    flash_sig = analyze_flash_and_cadence(flash_mp4)
    assert flash_sig["ok"] is False
    assert len(flash_sig["flash_windows"]) >= 1

    # 4. Audio cue sync detects aligned hits and catches a shifted/late hit.
    cues_ok = [{"time_sec": 0.50, "action": "First strike"}, {"time_sec": 1.50, "action": "Second strike"}]
    sync_ok = verify_audio_sync(mp4, cues_ok, fps=24.0, tolerance_ms=40.0)
    assert sync_ok["ok"] is True
    assert sync_ok["on_time_count"] == 2

    cues_bad = [{"time_sec": 0.43, "action": "Misaligned cue"}]  # actual hit is 70ms later at 0.50s
    sync_bad = verify_audio_sync(mp4, cues_bad, fps=24.0, tolerance_ms=30.0)
    assert sync_bad["ok"] is False
    assert sync_bad["cues"][0]["status"] == "late"

    # 5. Unified video-qa CLI passes with --require-bt709 and --cues.
    cues_file = tmp_path / "cues.json"
    cues_file.write_text(json.dumps(cues_ok), encoding="utf-8")
    proc = subprocess.run(
        [
            sys.executable,
            str(CLI),
            "video-qa",
            str(mp4),
            "--require-bt709",
            "--tail",
            "0.5",
            "--window",
            "0.6",
            "--cues",
            str(cues_file),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    vqa = json.loads(proc.stdout)
    assert vqa["ok"] is True
    assert vqa["color"]["is_bt709_vui"] is True
    assert vqa["audio_sync"]["on_time_count"] == 2

    # 6. visual_essay_sdk motion_gate and audio_gate include enriched fields.
    mg = cinema.motion_gate(str(mp4))
    assert "tempo" in mg and "color_headers" in mg
    ag = cinema.audio_gate(str(mp4), cues_path=str(cues_file), fps=24.0)
    assert "cue_sync" in ag and ag["cue_sync"]["on_time_count"] == 2


@pytest.mark.parametrize(
    ("filters", "expected"),
    [
        ("volume=-32dB", "very quiet"),
        ("volume=6dB", None),
        ("volume=16dB", "very loud"),
        ("volume=0", "silent"),
    ],
)
def test_video_qa_warns_when_the_mix_does_not_suit_a_phone(tmp_path: Path, filters: str, expected: str | None):
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("ffmpeg/ffprobe not installed")
    mp4 = tmp_path / "post.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=160x200:r=24:d=2"]
        + ["-f", "lavfi", "-i", f"sine=f=700:r=48000:d=2,{filters}", "-c:v", "libx264", "-c:a", "aac", str(mp4)],
        check=True,
    )
    report = video_qa(mp4, tail=0.2, window=0.4)
    heard = [w for w in report["warnings"] if w.startswith("The sound")]
    assert report["ok"] is True
    assert (expected in heard[0]) if expected else heard == []


def test_video_qa_says_nothing_about_loudness_without_sound(tmp_path: Path):
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("ffmpeg/ffprobe not installed")
    mp4 = tmp_path / "mute.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=160x200:r=24:d=1"]
        + ["-c:v", "libx264", str(mp4)],
        check=True,
    )
    assert measure_loudness(mp4) is None
    report = video_qa(mp4, tail=0.2, window=0.4)
    assert report["loudness"] is None
    assert not [w for w in report["warnings"] if w.startswith("The sound")]


def test_offline_review_rooms_script_motion_pair_and_listen(tmp_path: Path):
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("ffmpeg/ffprobe not installed")

    # Script Rehearse room from .srt
    srt = tmp_path / "demo.srt"
    srt.write_text("1\n00:00:00,200 --> 00:00:01,800\nSmallpox was gone forever.\n", encoding="utf-8")
    mix_a = _write_test_wav(tmp_path / "quiet_mix.wav", dur_sec=2.0, hits=[(0.5, 440.0, 0.25)], bg_amp=0.04)
    mix_b = _write_test_wav(tmp_path / "loud_mix.wav", dur_sec=2.0, hits=[(0.5, 880.0, 0.65)], bg_amp=0.14)
    sfx = _write_test_wav(tmp_path / "sfx.wav", dur_sec=2.0, hits=[(0.5, 1600.0, 0.5)], bg_amp=0.001)

    reh_html = tmp_path / "rehearse.html"
    reh = script_rehearse(srt, reh_html, audio_path=mix_a, title="Smallpox Rehearsal")
    assert reh["ok"] is True
    html_text = reh_html.read_text(encoding="utf-8")
    assert "Smallpox was gone forever." in html_text
    assert 'role="toolbar"' in html_text
    assert 'aria-live="polite"' in html_text

    # Motion Pair room (blind mode seals labels & writes answer_key.json)
    f_a = _make_moving_frames(tmp_path / "fa", count=48)
    f_b = _make_moving_frames(tmp_path / "fb", count=48)
    clip_a = tmp_path / "secret_treatment_alpha.mp4"
    clip_b = tmp_path / "secret_treatment_beta.mp4"
    cinema.encode_mp4(str(f_a), str(clip_a), fps=24, total_dur=2.0)
    cinema.encode_mp4(str(f_b), str(clip_b), fps=24, total_dur=2.0)

    pair_html = tmp_path / "pair.html"
    pair_key = tmp_path / "pair_key.json"
    mp = motion_pair(
        clip_a,
        clip_b,
        pair_html,
        frame_a=12,
        frame_b=12,
        label_a="AlphaSecret",
        label_b="BetaSecret",
        blind=True,
        seed=7,
        key_out=pair_key,
    )
    assert mp["ok"] is True
    assert pair_key.is_file()
    pair_text = pair_html.read_text(encoding="utf-8")
    assert "CANDIDATE X" in pair_text and "CANDIDATE Y" in pair_text
    assert "AlphaSecret" not in pair_text and "BetaSecret" not in pair_text

    # Listen Room (LUFS-matched constant gain + small-speaker mono + SFX stem + blind)
    listen_html = tmp_path / "listen.html"
    listen_key = tmp_path / "listen_key.json"
    lr = listen_room(
        [mix_a, mix_b],
        listen_html,
        labels=["QuietScore", "LoudScore"],
        picture_path=clip_a,
        cues_path=srt,
        sfx_path=sfx,
        target_lufs=-14.0,
        blind=True,
        seed=11,
        key_out=listen_key,
    )
    assert lr["ok"] is True
    assert listen_key.is_file()
    listen_text = listen_html.read_text(encoding="utf-8")
    assert "TRACK X" in listen_text and "TRACK Y" in listen_text
    assert "QuietScore" not in listen_text and "LoudScore" not in listen_text
    assert "Small Speaker Mono" in listen_text
    assert "SFX:" in listen_text


def test_audio_flex_causal_spring_and_band_separation(tmp_path: Path):
    # Pure sub bass at 0.30s (70 Hz) and percussive burst at 1.00s (1100 Hz); silent before 0.25s.
    wav = _write_test_wav(
        tmp_path / "bands.wav", dur_sec=1.6, hits=[(0.30, 70.0, 0.85), (1.00, 1100.0, 0.85)], bg_amp=0.0
    )
    out_json = tmp_path / "flex.json"
    bands = parse_band_specs(["sub:30-140", "perc:700-1600"])
    res = bake_audio_flex(wav, out_json, bands=bands, control_hz=200.0, spring_hz=12.0, damping=0.35)
    assert res["ok"] is True
    data = json.loads(out_json.read_text(encoding="utf-8"))
    assert data["schema"] == "dstack.audio-flex/v1"

    # Causality: zero energy well before first strike (t < 0.20s -> index < 40 at 200Hz).
    sub_raw = data["bands"]["sub"]["raw"]
    perc_flex = data["bands"]["perc"]["flex"]
    assert max(sub_raw[:35]) == 0.0
    assert max(perc_flex[:180]) < 0.05  # perc stays quiet during the 70Hz sub strike at 0.30s
    assert max(perc_flex[195:240]) > 0.35  # perc flex peaks cleanly right after 1.00s


def test_new_exemplar_blocks_via_node():
    node = shutil.which("node")
    if not node:
        pytest.skip("node not installed")
    blocks_dir = ROOT / "skills/dstack/exemplars/blocks"
    script = f"""
    import {{ DEPTH_FRONT_AND_SPILL_GLSL }} from {json.dumps((blocks_dir / "depth-front-and-spill.glsl.js").as_uri())};
    import {{ sampleAudioFlex, shutterTimes }} from {json.dumps((blocks_dir / "audio-flex-driver.js").as_uri())};
    import {{ sharedBaselineDiff, quadGap2D }} from {json.dumps((blocks_dir / "kinetic-type-continuity.js").as_uri())};

    if (!DEPTH_FRONT_AND_SPILL_GLSL.includes("depthOrderedFront")) throw new Error("missing depthOrderedFront");
    if (!DEPTH_FRONT_AND_SPILL_GLSL.includes("linearContactSpill")) throw new Error("missing linearContactSpill");
    if (!DEPTH_FRONT_AND_SPILL_GLSL.includes("anchorCoarseCut")) throw new Error("missing anchorCoarseCut");

    const curve = {{ control_hz: 10, bands: {{ perc: {{ raw: [0, 1, 0], flex: [0, 0.8, 0.2] }} }} }};
    const mid = sampleAudioFlex(curve, "perc", 0.05);
    if (Math.abs(mid - 0.4) > 1e-6) throw new Error("bad linear interp: " + mid);

    const cutT = shutterTimes(24, 24, {{ samples: 4, shutter: 0.5, isCut: true }});
    if (cutT.some((t) => t < 1.0)) throw new Error("cut shutter sampled pre-cut");

    const diff = sharedBaselineDiff("Haben Sie Zeit?", "Hast du Zeit?");
    if (diff.shared !== "Zeit?") throw new Error("bad shared baseline: " + JSON.stringify(diff));

    const sep = quadGap2D([[0,0],[10,0],[10,10],[0,10]], [[15,0],[25,0],[25,10],[15,10]]);
    if (Math.abs(sep - 5) > 1e-5) throw new Error("bad quad gap: " + sep);
    const ov = quadGap2D([[0,0],[10,0],[10,10],[0,10]], [[8,0],[18,0],[18,10],[8,10]]);
    if (ov >= 0) throw new Error("expected negative penetration, got " + ov);
    console.log("OK");
    """
    proc = subprocess.run([node, "--input-type=module", "-e", script], capture_output=True, text=True, check=True)
    assert proc.stdout.strip() == "OK"
