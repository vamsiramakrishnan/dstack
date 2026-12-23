"""Unit, integration, Gemini mock, and skill-audit tests for edit-study and edit-audit."""

from __future__ import annotations

import array
import io
import json
import math
import shutil
import subprocess
import sys
import urllib.error
import wave
from pathlib import Path
from unittest.mock import patch

import pytest
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "skills/dstack/scripts"
REPO_SCRIPTS = ROOT / "scripts"
SDK_PY = ROOT / "skills/visual-essay-studio/sdk/python"
CLI = SCRIPTS / "dstack_cli.py"

for p in (str(SCRIPTS), str(REPO_SCRIPTS), str(SDK_PY)):
    if p not in sys.path:
        sys.path.insert(0, p)

import skill_audit  # noqa: E402
import skill_manifest  # noqa: E402

from dstack_commands.edit_study import (  # noqa: E402
    _GEMINI_STUDY_SCHEMA,
    CUT_RELATIONS,
    PACING_AND_STORY_CANON,
    PULL_MECHANISMS,
    _truncate_words,
    build_gemini_video_payload,
    edit_audit,
    emit_editing_skill,
    parse_study_sources,
    run_edit_study,
    validate_source,
)

USER_PACING_LIST = """pacing and story
when do you cut, pause, or let a beat land?

01 / compressing an action
youtube.com/watch?v=pdLEHf…
The Power of Simple Editing / Andrew
skip repeated steps and keep the same object in view as you switch angles

02 / cutting on the beat
youtube.com/watch?v=dhpazq…
Five Editing Secrets for Storytelling / Tim Runia
cut in early so the action hits the beat

03 / how to land a joke
youtube.com/watch?v=D6N_0Q…
How to Edit Like a God / Sleepy Charlie
set a steady pace, then let someone break it for the punchline

04 / when to leave a pause
youtube.com/watch?v=o1kDjW…
How I Know When to Cut / Tommy DeWitt
cut the pause, then put it back if the line changes meaning

05 / setting up the next feature
youtube.com/watch?v=v12aSI…
How to Make Launch Videos / Y Combinator
let the first feature create a need for the next. play a song too loud, then turn it down by voice
"""


class _FakeHTTPResp:
    def __init__(self, payload: dict):
        self._raw = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_parse_curated_study_list_and_flag_truncated_links_without_halting(tmp_path: Path):
    study_md = tmp_path / "pacing.md"
    study_md.write_text(
        USER_PACING_LIST + "\n06 / valid public link\nhttps://youtu.be/dQw4w9WgXcQ?t=42\nExample / Studio\nSound leads picture\n",
        encoding="utf-8",
    )

    parsed = parse_study_sources([study_md])
    assert parsed["title"] == "pacing and story"
    assert parsed["guiding_question"] == "when do you cut, pause, or let a beat land?"
    assert len(parsed["sources"]) == 6
    assert parsed["sources"][0]["topic"] == "compressing an action"
    assert parsed["sources"][0]["source_title"] == "The Power of Simple Editing"
    assert parsed["sources"][0]["creator"] == "Andrew"
    assert "same object in view" in parsed["sources"][0]["seed_note"]

    # Offline run flags all 5 truncated links cleanly while preserving the 1 valid YouTube link in pending_live_sources
    res = run_edit_study([study_md], backend="local", keep_flagged_notes=True)
    assert res["ok"] is True
    assert res["flagged_count"] == 5
    assert all(fl["reason_code"] == "truncated_url" for fl in res["flagged_sources"])
    assert res["pending_live_count"] == 1
    assert res["pending_live_sources"][0]["normalized_source"] == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    # Kept seed notes are explicitly marked unwatched—never fabricated as watched_with_sound
    assert res["choice_count"] == 6
    assert all(c["source_ref"]["provenance"] == "note_seeded_unwatched" for c in res["choices"])


def test_validate_source_variants(tmp_path: Path):
    clip = tmp_path / "demo.mp4"
    clip.write_bytes(b"\x00\x00\x00\x18ftypmp42")
    bad_ext = tmp_path / "notes.pdf"
    bad_ext.write_bytes(b"%PDF-1.4")

    v_yt = validate_source({"raw_source": "https://www.youtube.com/watch?v=9hE5-98ZeCg&t=1m15s"})
    assert v_yt["ok"] is True
    assert v_yt["source_kind"] == "youtube"
    assert v_yt["normalized_source"] == "https://www.youtube.com/watch?v=9hE5-98ZeCg"
    assert v_yt["start_offset_hint"] == "75s"

    v_short = validate_source({"raw_source": "youtube.com/shorts/9hE5-98ZeCg"})
    assert v_short["ok"] is True
    assert v_short["normalized_source"] == "https://www.youtube.com/watch?v=9hE5-98ZeCg"

    v_trunc = validate_source({"raw_source": "youtube.com/watch?v=pdLEHf…"})
    assert v_trunc["ok"] is False and v_trunc["reason_code"] == "truncated_url"

    v_short_id = validate_source({"raw_source": "https://youtu.be/abc123"})
    assert v_short_id["ok"] is False and v_short_id["reason_code"] == "truncated_url"

    v_file = validate_source({"raw_source": str(clip)})
    assert v_file["ok"] is True and v_file["source_kind"] == "local_video"

    v_missing = validate_source({"raw_source": str(tmp_path / "missing.mp4")})
    assert v_missing["ok"] is False and v_missing["reason_code"] == "file_not_found"

    v_bad_ext = validate_source({"raw_source": str(bad_ext)})
    assert v_bad_ext["ok"] is False and v_bad_ext["reason_code"] == "unsupported_media"

    v_gem = validate_source({"raw_source": "files/abc123_xyz"})
    assert v_gem["ok"] is True and v_gem["source_kind"] == "gemini_file"

    v_other = validate_source({"raw_source": "https://example.com/watch/123"})
    assert v_other["ok"] is False and v_other["reason_code"] == "unsupported_video_host"


def test_seed_canon_emits_skill_audit_clean_reusable_skill_and_study_room(tmp_path: Path):
    skills_root = tmp_path / "skills"
    emitted_dir = skills_root / "pacing-and-story"
    playbook_out = tmp_path / "playbook.json"
    room_out = tmp_path / "study-room.html"

    res = run_edit_study(
        inline_text="01 / broken ref\nyoutube.com/watch?v=pdLEHf…\nAndrew\n<script>alert('xss')</script>",
        seed="pacing-and-story",
        out_playbook=playbook_out,
        emit_skill_dir=emitted_dir,
        out_room=room_out,
    )
    assert res["ok"] is True
    assert res["choice_count"] == len(PACING_AND_STORY_CANON["choices"]) == 5
    assert res["flagged_count"] == 1
    assert playbook_out.is_file()
    assert room_out.is_file()

    # Every canonical choice defines verified YouTube URL, complete removal test, skip condition, spotting cue, and valid cut-seam pull/relation
    pb_data = json.loads(playbook_out.read_text(encoding="utf-8"))
    assert pb_data["critique_hygiene"]["ok"] is True
    assert pb_data["critique_hygiene"]["violation_count"] == 0
    for ch in res["choices"]:
        assert validate_source({"raw_source": ch["source_ref"]["source"]})["ok"] is True
        assert ch["editors_choice"]
        assert ch["what_breaks_if_removed"]
        assert ch["why_it_works"]
        assert ch["when_to_skip"]
        assert ch["how_to_spot"]
        assert len(ch["cut_seams"]) >= 1
        for seam in ch["cut_seams"]:
            assert seam["pull_mechanism"] in PULL_MECHANISMS
            assert seam["cut_point"]["relation"] in CUT_RELATIONS
            assert seam["before_cut"]["visual"] and seam["before_cut"]["audio"]
            assert seam["after_cut"]["visual"] and seam["after_cut"]["audio"]
            assert seam["what_pulls_you_in"]

    # Emitted skill MUST pass dstack's own scripts/skill_audit.py with ZERO errors and ZERO warnings!
    emitted = res["emitted_skill"]
    assert emitted["skill_md_bytes"] <= 10 * 1024
    manifests = skill_manifest.load_all(skills_root)
    auditor = skill_audit.SkillAudit(skills_root, manifests, run_examples=False)
    auditor.audit()
    assert auditor.findings == [], f"Unexpected skill_audit findings on emitted skill: {auditor.findings}"

    # Offline Study Room HTML is zero-CDN, accessible, and XSS-safe
    html_text = room_out.read_text(encoding="utf-8")
    assert 'role="toolbar"' in html_text
    assert 'aria-live="polite"' in html_text
    assert "https://cdn." not in html_text and "https://unpkg." not in html_text
    assert "<script>alert('xss')</script>" not in html_text
    assert "Compressing an Action" in html_text
    assert "Flagged / Unopened Links" in html_text


def test_gemini_payload_sound_on_and_resilient_batch_execution(tmp_path: Path):
    # 1. Verify static sound-on payload places video BEFORE text and requests ["frames", "audio"]
    static_payload, static_bg = build_gemini_video_payload(
        "https://www.youtube.com/watch?v=9hE5-98ZeCg",
        "Study cuts.",
        processing="static",
        fps=2.0,
        start_offset="00:15",
        end_offset="01:00",
        resolution="medium",
    )
    assert static_bg is False
    assert static_payload["store"] is False
    assert static_payload["input"][0]["type"] == "video"
    assert static_payload["input"][1]["type"] == "text"
    assert static_payload["input"][0]["processing"] == {
        "type": "static",
        "content_layers": ["frames", "audio"],
        "fps": 2.0,
        "start_offset": "15s",
        "end_offset": "60s",
    }

    # 2. Verify agentic payload enables background polling (omitting store=False)
    ag_payload, ag_bg = build_gemini_video_payload(
        "https://www.youtube.com/watch?v=9hE5-98ZeCg",
        "Study long video.",
        processing="agentic",
    )
    assert ag_bg is True
    assert ag_payload["background"] is True
    assert "store" not in ag_payload
    assert ag_payload["input"][0]["processing"] == "agentic"

    # 3. Resilient live batch: link 1 -> HTTP 403 private, link 2 -> model flags inaccessible, link 3 -> watched_with_sound!
    good_json = {
        "source_accessible": True,
        "access_note": "Watched full video with audio.",
        "sound_profile": {
            "audio_heard": True,
            "dialogue_cadence": "Crisp 145 WPM with 350ms pause before turn.",
            "music_and_sfx": "Percussive pulse ducks cleanly on vocal lead.",
            "j_l_cuts_observed": "J-cut voice lead 240ms ahead of visual reveal at 00:42.",
        },
        "choices": [
            {
                "id": "j-cut-voice-pull",
                "title": "Voice-First J-Cut Across Scene Reveal",
                "category": "sound-bridge",
                "timestamps": ["00:41-00:44"],
                "editors_choice": "Bring the narrator's next sentence in 240ms before cutting from the studio bench to the outdoor reveal.",
                "what_breaks_if_removed": "Cutting audio and picture together makes the location jump feel abrupt and resets viewer curiosity.",
                "why_it_works": "Hearing the new acoustic space and question ahead of the frame pulls attention across the visual splice.",
                "when_to_skip": "Skip during shock reveals or comedic smash cuts where simultaneous picture+sound impact is the point.",
                "how_to_spot": "If scene changes feel like disconnected slides, inspect audio waveforms in listen-room for zero overlap across cuts.",
                "sound_cues": "240ms incoming voice lead over decaying bench foley.",
                "cut_seams": [
                    {
                        "timestamp": "00:42",
                        "before_cut": {
                            "visual": "Close-up on brass dial settling to rest.",
                            "audio": "Incoming narrator line begins 240ms before picture cut.",
                            "narrative_state": "Dial setup closes while voice opens the outdoor question.",
                        },
                        "cut_point": {"relation": "audio-lead-j-cut", "audio_offset_ms": -240},
                        "after_cut": {
                            "visual": "Wide outdoor horizon matches the speaker's new question.",
                            "audio": "Voice continues seamlessly as wind ambience rises.",
                            "narrative_state": "Viewer lands in the new location already expecting the subject.",
                        },
                        "pull_mechanism": "sound-lead-j-cut",
                        "what_pulls_you_in": "The incoming voice starts 240ms early and pulls the eye smoothly into the outdoor shot.",
                    }
                ],
            }
        ],
    }
    blocked_json = {
        "source_accessible": False,
        "access_note": "Video unavailable or age-restricted.",
        "sound_profile": {
            "audio_heard": False,
            "dialogue_cadence": "",
            "music_and_sfx": "",
            "j_l_cuts_observed": "",
        },
        "choices": [],
    }

    call_idx = 0

    def fake_urlopen(req, timeout=240):
        nonlocal call_idx
        call_idx += 1
        if call_idx == 1:
            raise urllib.error.HTTPError(
                req.full_url, 403, "Forbidden", {}, io.BytesIO(b'{"error":"Private video"}')
            )
        if call_idx == 2:
            return _FakeHTTPResp(
                {"steps": [{"type": "model_output", "content": [{"type": "text", "text": json.dumps(blocked_json)}]}]}
            )
        return _FakeHTTPResp(
            {
                "usage": {"total_tokens": 1840},
                "steps": [{"type": "model_output", "content": [{"type": "text", "text": json.dumps(good_json)}]}],
            }
        )

    skill_out = tmp_path / "compiled-skill"
    with patch.dict("os.environ", {"GEMINI_API_KEY": "test-key-not-real"}), patch(
        "urllib.request.urlopen", side_effect=fake_urlopen
    ):
        res = run_edit_study(
            [
                "https://www.youtube.com/watch?v=aaaaaaaaaaa",
                "https://www.youtube.com/watch?v=bbbbbbbbbbb",
                "https://www.youtube.com/watch?v=ccccccccccc",
                "youtube.com/watch?v=pdLEHf…",  # also truncated in same batch!
            ],
            backend="gemini",
            emit_skill_dir=skill_out,
        )

    assert res["ok"] is True
    assert res["backend"] == "gemini"
    assert res["flagged_count"] == 3  # truncated + HTTP 403 + source_accessible=false
    assert res["choice_count"] == 1
    assert res["choices"][0]["id"] == "j-cut-voice-pull"
    assert res["choices"][0]["source_ref"]["provenance"] == "watched_with_sound"
    assert len(res["receipts"]) == 1 and res["receipts"][0]["usage"]["total_tokens"] == 1840
    assert (skill_out / "SKILL.md").is_file()
    assert "Voice-First J-Cut" in (skill_out / "SKILL.md").read_text(encoding="utf-8")


def test_edit_audit_on_srt_and_edit_json_and_cli(tmp_path: Path):
    # 1. SRT with a zero-pause pivot ("Yet it almost never happened."), a flat 4-beat cadence, and a rushed cue
    srt = tmp_path / "script.srt"
    srt.write_text(
        "1\n00:00:00,000 --> 00:00:03,000\nFirst steady beat opens the story cleanly today.\n\n"
        "2\n00:00:03,200 --> 00:00:06,200\nSecond steady beat builds the claim at pace.\n\n"
        "3\n00:00:06,400 --> 00:00:09,400\nThird steady beat keeps the exact same meter.\n\n"
        "4\n00:00:09,600 --> 00:00:12,600\nFourth steady beat holds the same pacing again.\n\n"
        "5\n00:00:12,600 --> 00:00:14,200\nYet it almost never happened.\n\n"
        "6\n00:00:17,800 --> 00:00:18,300\nWay too many rushed words compressed tightly here.\n",
        encoding="utf-8",
    )

    rep = edit_audit(srt)
    rules = {f["rule"] for f in rep["findings"]}
    assert "zero-pause-turn" in rules
    assert "uncarried-long-gap" in rules
    assert "flat-cadence-run" in rules
    assert "rushed-beat" in rules
    assert rep["ok"] is False  # rushed-beat is an error

    # 2. edit.json with missing carry/pull vs complete carry/pull
    plan_missing = tmp_path / "edit_missing.json"
    plan_missing.write_text(
        json.dumps(
            [
                {"start_sec": 0.0, "end_sec": 2.0, "line": "Play a song loudly."},
                {"start_sec": 2.4, "end_sec": 4.8, "line": "Turn it down by voice."},
            ]
        ),
        encoding="utf-8",
    )
    rep_m = edit_audit(plan_missing, strict=True)
    assert rep_m["ok"] is False
    assert any(f["rule"] == "missing-cut-pull" for f in rep_m["findings"])

    plan_clean = tmp_path / "edit_clean.json"
    plan_clean.write_text(
        json.dumps(
            [
                {
                    "start_sec": 0.0,
                    "end_sec": 2.0,
                    "line": "Play a song loudly.",
                    "carry": "Speaker volume spikes",
                    "setup_for": "voice-duck",
                },
                {
                    "start_sec": 2.4,
                    "end_sec": 5.4,
                    "line": "Turn it down by voice.",
                    "carry": "Loud track ducks cleanly on command",
                    "pull": "causal-need",
                },
            ]
        ),
        encoding="utf-8",
    )
    rep_c = edit_audit(plan_clean, strict=True)
    assert rep_c["ok"] is True
    assert rep_c["findings"] == []

    # 3. Subprocess CLI smoke test: edit-study --seed -> edit-audit --playbook
    pb = tmp_path / "out_pb.json"
    sk = tmp_path / "emitted_skill"
    p_study = subprocess.run(
        [
            sys.executable,
            str(CLI),
            "edit-study",
            "--seed",
            "pacing-and-story",
            "--out",
            str(pb),
            "--emit-skill",
            str(sk),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    study_out = json.loads(p_study.stdout)
    assert study_out["ok"] is True and study_out["choice_count"] == 5

    p_audit = subprocess.run(
        [
            sys.executable,
            str(CLI),
            "edit-audit",
            str(plan_clean),
            "--playbook",
            str(pb),
            "--strict",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    audit_out = json.loads(p_audit.stdout)
    assert audit_out["ok"] is True


def test_edit_study_and_audit_on_local_mp4_with_ffmpeg(tmp_path: Path):
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("ffmpeg/ffprobe not installed")

    from visual_essay_sdk import cinema

    # Build a 3s clip with an abrupt visual cut at 1.5s and an audio transient leading at 1.25s (-250ms J-cut!)
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir()
    for i in range(72):
        bg = (22, 30, 44) if i < 36 else (238, 224, 198)
        im = Image.new("RGB", (320, 180), bg)
        draw = ImageDraw.Draw(im)
        draw.rectangle([40 + (i % 10) * 6, 40, 140, 140], fill=(210, 80, 45))
        im.save(frames_dir / f"f_{i:05d}.jpg", format="JPEG", quality=90)

    rate = 48000
    n = rate * 3
    buf = array.array("h", [0] * (n * 2))
    for i in range(n):
        t = i / rate
        v = 0.015 * math.sin(2.0 * math.pi * 120.0 * t)
        dt = t - 1.25
        if 0.0 <= dt <= 0.14:
            v += 0.78 * math.exp(-dt * 24.0) * math.sin(2.0 * math.pi * 880.0 * dt)
        s = max(-32767, min(32767, int(round(v * 32767.0))))
        buf[i * 2] = s
        buf[i * 2 + 1] = s
    wav = tmp_path / "jcut.wav"
    with wave.open(str(wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(buf.tobytes())

    mp4 = tmp_path / "jcut.mp4"
    cinema.encode_mp4(str(frames_dir), str(mp4), wav_path=str(wav), fps=24, total_dur=3.0)

    res = run_edit_study([mp4], backend="local")
    assert res["ok"] is True
    assert res["choice_count"] == 1
    assert res["choices"][0]["source_ref"]["provenance"] == "local_av_probed"
    seams = res["choices"][0]["cut_seams"]
    assert len(seams) >= 1
    assert any(s["pull_mechanism"] == "sound-lead-j-cut" for s in seams)

    aud = edit_audit(mp4)
    assert aud["ok"] is True
    assert aud["has_audio"] is True
    assert aud["visual_cut_count"] >= 1


def _clip(tmp_path: Path, seconds: float, cuts: list[float], sounds: list[tuple[float, float]]) -> Path:
    """A clip with hard cuts between flat shots and a tone burst at each (start, length) in ``sounds``."""
    from visual_essay_sdk import cinema

    frames_dir = tmp_path / "frames"
    frames_dir.mkdir()
    shots = [(22, 30, 44), (150, 96, 60), (238, 224, 198)]
    for i in range(int(seconds * 24)):
        shot = sum(i >= round(cut * 24) for cut in cuts)
        # The last shot is the light one, so that the encoder's fade to black moves a lot in every frame.
        im = Image.new("RGB", (320, 180), shots[shot + len(shots) - 1 - len(cuts)])
        ImageDraw.Draw(im).rectangle([40 + (i % 10) * 6, 40, 140, 140], fill=(210, 80, 45))
        im.save(frames_dir / f"f_{i:05d}.jpg", format="JPEG", quality=90)

    rate = 48000
    samples = array.array("h")
    for i in range(int(rate * seconds)):
        t = i / rate
        v = 0.015 * math.sin(2.0 * math.pi * 120.0 * t)
        for start, length in sounds:
            if 0.0 <= t - start <= length:
                v += 0.6 * math.sin(2.0 * math.pi * 880.0 * t)
        samples.extend([max(-32767, min(32767, int(v * 32767)))] * 2)
    wav = tmp_path / "sound.wav"
    with wave.open(str(wav), "wb") as out:
        out.setnchannels(2)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(samples.tobytes())

    mp4 = tmp_path / "clip.mp4"
    cinema.encode_mp4(str(frames_dir), str(mp4), wav_path=str(wav), fps=24, total_dur=seconds)
    return mp4


@pytest.mark.parametrize(
    ("seconds", "cuts", "sounds", "expected"),
    [
        # A sound that carries into the first cut. A second sound that stops well before the next cut.
        (6.0, [2.0, 4.0], [(1.7, 0.7), (3.3, 0.12)], ["sound-lead-j-cut", "meaning-pause"]),
        # A short lead with other timing, then a cut with its sound on it.
        (5.0, [1.3, 3.6], [(1.0, 0.25), (3.6, 0.3)], ["sound-lead-j-cut", "beat-anticipation"]),
        # No cut at all: only the encoder's fade in and fade out.
        (3.0, [], [(1.0, 0.3)], []),
    ],
)
def test_edit_study_reports_only_the_cuts_that_are_there(tmp_path: Path, seconds, cuts, sounds, expected):
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("ffmpeg/ffprobe not installed")

    res = run_edit_study([_clip(tmp_path, seconds, cuts, sounds)], backend="local")

    seams = res["choices"][0]["cut_seams"] if cuts else []
    assert [seam["timestamp_sec"] for seam in seams] == pytest.approx(cuts, abs=0.13)
    assert [seam["pull_mechanism"] for seam in seams] == expected


def test_gemini_generic_choice_ids_do_not_collide_and_relations_normalize(tmp_path: Path):
    # 1. Verify schema enforces CUT_RELATIONS and PULL_MECHANISMS enums
    seam_props = _GEMINI_STUDY_SCHEMA["properties"]["choices"]["items"]["properties"]["cut_seams"]["items"]["properties"]
    assert seam_props["cut_point"]["properties"]["relation"]["enum"] == list(CUT_RELATIONS)
    assert seam_props["pull_mechanism"]["enum"] == sorted(PULL_MECHANISMS.keys())

    def _mk_choice(cid: str, title: str, relation: str, pull: str = "beat-anticipation") -> dict:
        return {
            "id": cid,
            "title": title,
            "category": "pacing",
            "timestamps": ["00:10"],
            "editors_choice": f"Apply {title} across the splice.",
            "what_breaks_if_removed": f"Removing {title} breaks transition timing.",
            "why_it_works": "Bridges attention across the cut boundary.",
            "when_to_skip": "Skip during unscripted static testimony.",
            "how_to_spot": "Inspect waveform and cut timing together.",
            "sound_cues": "Listen for transient lead across the splice.",
            "cut_seams": [
                {
                    "timestamp": "00:10",
                    "before_cut": {"visual": "Shot A", "audio": "Audio A", "narrative_state": "Setup"},
                    "cut_point": {"relation": relation, "audio_offset_ms": -200},
                    "after_cut": {"visual": "Shot B", "audio": "Audio B", "narrative_state": "Payoff"},
                    "pull_mechanism": pull,
                    "what_pulls_you_in": "Carry across splice.",
                }
            ],
        }

    # Two distinct videos BOTH return generic "choice-1" AND an identical non-generic id "shared-turn"
    resp_v1 = {
        "source_accessible": True,
        "sound_profile": {"audio_heard": True},
        "choices": [
            _mk_choice("choice-1", "Hold Breath Before Reveal", "Dialogue-carry L-cut across movement", "meaning-pause"),
            _mk_choice("shared-turn", "Abrupt Silence Turn", "pattern-break", "rhythm-break"),
        ],
    }
    resp_v2 = {
        "source_accessible": True,
        "sound_profile": {"audio_heard": True},
        "choices": [
            _mk_choice("choice-1", "Cut Early Into Eyebrow Snap", "early-pre-beat", "beat-anticipation"),
            _mk_choice("shared-turn", "Abrupt Silence Turn", "audio-lead-j-cut", "sound-lead-j-cut"),
        ],
    }

    responses = [resp_v1, resp_v2]

    def fake_urlopen(req, timeout=240):
        body = json.loads(req.data.decode("utf-8"))
        uri = body["input"][0]["uri"]
        payload = responses[0] if "aaaaaaaaaaa" in uri else responses[1]
        return _FakeHTTPResp(
            {"steps": [{"type": "model_output", "content": [{"type": "text", "text": json.dumps(payload)}]}]}
        )

    with patch.dict("os.environ", {"GEMINI_API_KEY": "test-key-not-real"}), patch(
        "urllib.request.urlopen", side_effect=fake_urlopen
    ):
        res = run_edit_study(
            [
                "https://www.youtube.com/watch?v=aaaaaaaaaaa",
                "https://www.youtube.com/watch?v=bbbbbbbbbbb",
            ],
            backend="gemini",
            workers=1,
        )

    assert res["ok"] is True
    # Zero cross-video overwrites: all 4 choices across both videos survive!
    assert res["choice_count"] == 4
    ids = [c["id"] for c in res["choices"]]
    assert len(set(ids)) == 4
    assert "choice-1" not in ids
    assert "hold-breath-before-reveal" in ids
    assert "cut-early-into-eyebrow-snap" in ids
    assert "shared-turn" in ids and "shared-turn-2" in ids

    # Free-form prose relation normalized to "hard-cut"; valid enum preserved verbatim
    by_id = {c["id"]: c for c in res["choices"]}
    assert by_id["hold-breath-before-reveal"]["cut_seams"][0]["cut_point"]["relation"] == "hard-cut"
    assert by_id["cut-early-into-eyebrow-snap"]["cut_seams"][0]["cut_point"]["relation"] == "early-pre-beat"
    assert by_id["shared-turn"]["cut_seams"][0]["cut_point"]["relation"] == "pattern-break"
    assert by_id["shared-turn-2"]["cut_seams"][0]["cut_point"]["relation"] == "audio-lead-j-cut"


def test_large_playbook_shards_cut_seams_cleanly_and_truncates_on_word_boundaries(tmp_path: Path):
    # Word-boundary truncation never splits a word across the boundary
    sample = "Scan the dialogue waveform carefully before SupercalifragilisticToken boundary words appear."
    truncated = _truncate_words(sample, 60)
    assert truncated.endswith("…")
    assert len(truncated) <= 60
    assert "Supercalifragilistic" not in truncated  # entire word dropped instead of sliced mid-word

    # Build a 14-choice playbook large enough to trigger BOTH compact SKILL.md (<10 KB) and cut-seams sharding (<25 KB/doc)
    long_desc = (
        "Hold the outgoing gesture across 240ms of incoming voiceover lead so the spatial anchor remains locked "
        "while the acoustic tension resolves on the first downbeat of the incoming frame. "
    ) * 4
    choices = []
    for i in range(1, 15):
        choices.append(
            {
                "id": f"craft-pattern-{i:02d}",
                "title": f"Craft Pattern {i:02d}: Multi-Seam Audio Carry",
                "category": "pacing-and-story",
                "source_ref": {
                    "title": f"Reference Essay {i:02d}",
                    "creator": f"Editor {i:02d}",
                    "source": f"https://www.youtube.com/watch?v=vid{i:08d}",
                    "timestamps": [f"0{i % 9}:15", f"0{i % 9}:42"],
                    "provenance": "watched_with_sound",
                },
                "editors_choice": long_desc,
                "what_breaks_if_removed": long_desc,
                "why_it_works": long_desc,
                "when_to_skip": "Skip during raw archival testimony where uninterrupted real-time duration matters.",
                "how_to_spot": (
                    f"Inspect the dialogue waveform and cut seams carefully around beat {i:02d} in edit-audit before the "
                    "UnbreakableBoundaryWordToken spans across consecutive splice points."
                ),
                "sound_cues": "240ms incoming audio bridge over decaying foley.",
                "cut_seams": [
                    {
                        "timestamp": f"0{i % 9}:15",
                        "before_cut": {"visual": long_desc, "audio": "Dialogue pickup", "narrative_state": "Setup"},
                        "cut_point": {"relation": "audio-lead-j-cut", "audio_offset_ms": -240},
                        "after_cut": {"visual": long_desc, "audio": "Room tone settles", "narrative_state": "Payoff"},
                        "pull_mechanism": "sound-lead-j-cut",
                        "what_pulls_you_in": "Voice starts 240ms before the splice.",
                    }
                ],
                "dstack_checks": ["edit-audit", "listen-room"],
            }
        )

    large_pb = {
        "schema": "dstack.edit-study/v1",
        "title": "Large Editing Craft Study",
        "guiding_question": "When do you cut, pause, or let a beat land?",
        "choices": choices,
        "flagged_sources": [],
    }
    skills_root = tmp_path / "skills"
    emitted_dir = skills_root / "large-craft"

    info = emit_editing_skill(large_pb, emitted_dir)
    assert info["skill_md_bytes"] <= 10 * 1024

    # Compact SKILL.md must not slice UnbreakableBoundaryWordToken mid-word
    skill_text = Path(info["skill_md"]).read_text(encoding="utf-8")
    assert "UnbreakableBoundary" not in skill_text

    # References must auto-shard into cut-seams-01.md, cut-seams-02.md, ... all <= 25 KB
    refs = emitted_dir / "references"
    shards = sorted(refs.glob("cut-seams-*.md"))
    assert len(shards) >= 2
    for md_file in refs.glob("*.md"):
        assert md_file.stat().st_size <= 25 * 1024, f"{md_file.name} exceeded 25 KB budget"
    index_md = (refs / "cut-seams.md").read_text(encoding="utf-8")
    assert "cut-seams-01.md" in index_md and "cut-seams-02.md" in index_md

    # Must pass scripts/skill_audit.py with ZERO errors and ZERO warnings!
    manifests = skill_manifest.load_all(skills_root)
    auditor = skill_audit.SkillAudit(skills_root, manifests, run_examples=False)
    auditor.audit()
    assert auditor.findings == [], f"Unexpected skill_audit findings on sharded skill: {auditor.findings}"

    # Re-emitting a smaller 1-choice playbook into the SAME directory must delete stale shards cleanly
    small_pb = {**large_pb, "choices": choices[:1]}
    emit_editing_skill(small_pb, emitted_dir)
    assert list(refs.glob("cut-seams-*.md")) == []
    manifests2 = skill_manifest.load_all(skills_root)
    auditor2 = skill_audit.SkillAudit(skills_root, manifests2, run_examples=False)
    auditor2.audit()
    assert auditor2.findings == [], f"Stale shard left skill_audit findings: {auditor2.findings}"

