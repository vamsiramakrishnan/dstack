"""Zero-dep 48kHz 16-bit Stereo PCM Soundtrack & Beat Grid SDK."""

from __future__ import annotations

import array
import json
import math
import os
import struct
import wave
from typing import Any

from . import StudioError

SAMPLE_RATE = 48000


def _clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def _smoothstep(e0: float, e1: float, x: float) -> float:
    if e1 <= e0:
        return 1.0 if x >= e1 else 0.0
    t = (x - e0) / (e1 - e0)
    if t <= 0.0:
        return 0.0
    if t >= 1.0:
        return 1.0
    return t * t * (3.0 - 2.0 * t)


def beat_grid(
    *,
    bpm: float = 120.0,
    fps: int = 24,
    sec: float = 18.0,
    out_path: str | None = None,
) -> dict[str, Any]:
    """Compute deterministic beat/bar/frame timestamps with +1 frame foley confirmation."""
    if bpm <= 0.0:
        raise StudioError("invalid_input", f"bpm must be > 0, got {bpm}.")
    if fps <= 0:
        raise StudioError("invalid_input", f"fps must be > 0, got {fps}.")
    if sec <= 0.0:
        raise StudioError("invalid_input", f"sec must be > 0, got {sec}.")

    beat_dur = 60.0 / bpm
    frames_per_beat = fps * beat_dur
    foley_offset_sec = 1.0 / fps

    beats: list[dict[str, Any]] = []
    idx = 0
    while True:
        t = idx * beat_dur
        if t >= sec - 1e-6:
            break
        frame = int(round(t * fps))
        beats.append(
            {
                "beat": idx,
                "bar": idx // 4,
                "beat_in_bar": idx % 4,
                "time_sec": round(t, 4),
                "frame": frame,
                "foley_sec": round(t + foley_offset_sec, 4),
                "foley_frame": frame + 1,
            }
        )
        idx += 1

    payload: dict[str, Any] = {
        "ok": True,
        "bpm": bpm,
        "fps": fps,
        "duration_sec": sec,
        "beat_sec": round(beat_dur, 4),
        "frames_per_beat": round(frames_per_beat, 4),
        "foley_offset_frames": 1,
        "foley_offset_ms": round(1000.0 / fps, 2),
        "beat_count": len(beats),
        "beats": beats,
    }

    if out_path is not None:
        abs_out = os.path.abspath(out_path)
        parent = os.path.dirname(abs_out)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(abs_out, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2)
        payload["out_path"] = abs_out

    return payload


def _make_rng(seed: int):
    state = seed & 0xFFFFFFFF

    def rand() -> float:
        nonlocal state
        state = (state * 1664525 + 1013904223) & 0xFFFFFFFF
        return state / 4294967296.0

    return rand


def _mix_sample(
    dry_l: array.array,
    dry_r: array.array,
    wet_l: array.array,
    wet_r: array.array,
    i: int,
    s: float,
    pan: float,
    wet: float,
) -> None:
    ang = (pan + 1.0) * math.pi * 0.25
    p_l = math.cos(ang)
    p_r = math.sin(ang)
    dry_gain = 1.0 - wet * 0.42
    dry_l[i] += s * p_l * dry_gain
    dry_r[i] += s * p_r * dry_gain
    wet_l[i] += s * p_l * wet
    wet_r[i] += s * p_r * wet


def _add_pad(
    dry_l: array.array,
    dry_r: array.array,
    wet_l: array.array,
    wet_r: array.array,
    n_samples: int,
    t0: float,
    dur: float,
    freq: float,
    amp: float,
    pan: float,
    wet: float,
    rand,
) -> None:
    i0 = max(0, int(t0 * SAMPLE_RATE))
    i1 = min(n_samples, int((t0 + dur) * SAMPLE_RATE))
    if i1 <= i0:
        return
    ph1 = rand() * math.tau
    ph2 = rand() * math.tau
    w1 = math.tau * freq / SAMPLE_RATE
    w2 = math.tau * freq * 1.003 / SAMPLE_RATE
    att = min(0.85, dur * 0.28)
    rel = min(1.2, dur * 0.35)
    ang = (pan + 1.0) * math.pi * 0.25
    p_l = math.cos(ang)
    p_r = math.sin(ang)
    dry_gain = 1.0 - wet * 0.42
    sin = math.sin
    sr = float(SAMPLE_RATE)

    for i in range(i0, i1):
        di = i - i0
        lt = di / sr
        if lt < att:
            u = lt / att if att > 0 else 1.0
            env = u * u * (3.0 - 2.0 * u)
        elif lt > dur - rel:
            u = (dur - lt) / rel if rel > 0 else 0.0
            u = 0.0 if u < 0.0 else u
            env = u * u * (3.0 - 2.0 * u)
        else:
            env = 1.0
        s = (sin(w1 * di + ph1) + 0.42 * sin(w2 * di + ph2)) * amp * env
        sl = s * p_l
        sr_v = s * p_r
        dry_l[i] += sl * dry_gain
        dry_r[i] += sr_v * dry_gain
        wet_l[i] += sl * wet
        wet_r[i] += sr_v * wet


def _add_pulse_kick(
    dry_l: array.array,
    dry_r: array.array,
    wet_l: array.array,
    wet_r: array.array,
    n_samples: int,
    t0: float,
    amp: float = 0.14,
    f_top: float = 98.0,
    f_bot: float = 46.0,
) -> None:
    i0 = max(0, int(t0 * SAMPLE_RATE))
    i1 = min(n_samples, i0 + int(0.24 * SAMPLE_RATE))
    if i1 <= i0:
        return
    phase = 0.0
    sin = math.sin
    exp = math.exp
    tau_sr = math.tau / SAMPLE_RATE
    p_gain = 0.70710678
    dry_gain = 1.0 - 0.12 * 0.42

    for i in range(i0, i1):
        lt = (i - i0) / SAMPLE_RATE
        f = f_bot + (f_top - f_bot) * exp(-lt * 28.0)
        phase += tau_sr * f
        atk = lt / 0.004 if lt < 0.004 else 1.0
        env = atk * atk * (3.0 - 2.0 * atk) if lt < 0.004 else 1.0
        s = sin(phase) * env * exp(-lt * 13.0) * amp * p_gain
        dry_l[i] += s * dry_gain
        dry_r[i] += s * dry_gain
        wet_l[i] += s * 0.12
        wet_r[i] += s * 0.12


def _add_pluck(
    dry_l: array.array,
    dry_r: array.array,
    wet_l: array.array,
    wet_r: array.array,
    n_samples: int,
    t0: float,
    freq: float,
    amp: float = 0.14,
    pan: float = 0.0,
    decay: float = 4.6,
    wet: float = 0.42,
) -> None:
    i0 = max(0, int(t0 * SAMPLE_RATE))
    i1 = min(n_samples, i0 + int(1.0 * SAMPLE_RATE))
    if i1 <= i0:
        return
    ang = (pan + 1.0) * math.pi * 0.25
    p_l = math.cos(ang)
    p_r = math.sin(ang)
    dry_gain = 1.0 - wet * 0.42
    w1 = math.tau * freq / SAMPLE_RATE
    w2 = 2.0 * w1
    sin = math.sin
    exp = math.exp

    for i in range(i0, i1):
        di = i - i0
        lt = di / SAMPLE_RATE
        atk = lt / 0.003 if lt < 0.003 else 1.0
        env = (atk * atk * (3.0 - 2.0 * atk) if lt < 0.003 else 1.0) * exp(-lt * decay)
        s = (sin(w1 * di) + 0.35 * sin(w2 * di) * exp(-lt * 9.0)) * amp * env
        sl = s * p_l
        sr_v = s * p_r
        dry_l[i] += sl * dry_gain
        dry_r[i] += sr_v * dry_gain
        wet_l[i] += sl * wet
        wet_r[i] += sr_v * wet


def _add_whoosh(
    dry_l: array.array,
    dry_r: array.array,
    wet_l: array.array,
    wet_r: array.array,
    n_samples: int,
    t0: float,
    dur: float = 0.28,
    amp: float = 0.075,
    pan: float = 0.0,
    rand=None,
) -> None:
    i0 = max(0, int(t0 * SAMPLE_RATE))
    i1 = min(n_samples, i0 + int(dur * SAMPLE_RATE))
    if i1 <= i0:
        return
    lp = 0.0
    span = max(1, i1 - i0)
    ang = (pan + 1.0) * math.pi * 0.25
    p_l = math.cos(ang)
    p_r = math.sin(ang)
    dry_gain = 1.0 - 0.45 * 0.42
    sin = math.sin

    for i in range(i0, i1):
        u = (i - i0) / span
        env = sin(u * math.pi)
        lp += (rand() * 2.0 - 1.0 - lp) * (0.04 + 0.18 * env)
        s = lp * amp * env
        sl = s * p_l
        sr_v = s * p_r
        dry_l[i] += sl * dry_gain
        dry_r[i] += sr_v * dry_gain
        wet_l[i] += sl * 0.45
        wet_r[i] += sr_v * 0.45


def _default_cues(dur_sec: float, bpm: float) -> list[dict[str, Any]]:
    beat_sec = 60.0 / bpm
    foley_1f = 1.0 / 24.0
    cues: list[dict[str, Any]] = [
        {"type": "pad", "t": 0.0, "dur": dur_sec, "freq": 146.83, "amp": 0.068, "pan": -0.25, "wet": 0.65},
        {"type": "pad", "t": 0.0, "dur": dur_sec, "freq": 220.00, "amp": 0.056, "pan": 0.25, "wet": 0.65},
    ]
    if dur_sec >= 6.0:
        cues.append(
            {
                "type": "pad",
                "t": dur_sec * 0.5,
                "dur": dur_sec * 0.48,
                "freq": 293.66,
                "amp": 0.042,
                "pan": 0.15,
                "wet": 0.68,
            }
        )

    pentatonic = (293.66, 329.63, 369.99, 440.00, 493.88)
    t = beat_sec
    step = 0
    while t < dur_sec - 0.35:
        if step % 2 == 0:
            cues.append({"type": "kick", "t": t, "amp": 0.125})
        if step % 4 == 1:
            freq = pentatonic[(step // 4) % len(pentatonic)]
            pan = -0.22 if (step // 4) % 2 == 0 else 0.22
            cues.append(
                {
                    "type": "pluck",
                    "t": t + foley_1f,
                    "freq": freq,
                    "amp": 0.13,
                    "pan": pan,
                    "decay": 4.4,
                    "wet": 0.40,
                }
            )
        if step > 0 and step % 8 == 0 and t < dur_sec - 0.6:
            cues.append({"type": "whoosh", "t": max(0.0, t - 0.12), "dur": 0.28, "amp": 0.065, "pan": 0.0})
        t += beat_sec
        step += 1
    return cues


def synthesize_wav(
    out_wav: str,
    *,
    dur_sec: float = 12.0,
    bpm: float = 120.0,
    cues: list[dict[str, Any]] | None = None,
    seed: int = 777333,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Synthesize a mute-first safe 48kHz 16-bit stereo PCM soundtrack WAV."""
    if dur_sec <= 0.0:
        raise StudioError("invalid_input", f"dur_sec must be > 0, got {dur_sec}.")
    if bpm <= 0.0:
        raise StudioError("invalid_input", f"bpm must be > 0, got {bpm}.")

    abs_wav = os.path.abspath(out_wav)
    n_samples = int(math.ceil(SAMPLE_RATE * dur_sec))
    cue_list = cues if cues is not None else _default_cues(dur_sec, bpm)

    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "out_wav": abs_wav,
            "sample_rate": SAMPLE_RATE,
            "channels": 2,
            "bit_depth": 16,
            "duration_sec": dur_sec,
            "samples": n_samples,
            "bpm": bpm,
            "cue_count": len(cue_list),
            "target_peak_dbfs": -2.5,
            "target_rms_dbfs": [-22.0, -18.0],
        }

    dry_l = array.array("f", [0.0]) * n_samples
    dry_r = array.array("f", [0.0]) * n_samples
    wet_l = array.array("f", [0.0]) * n_samples
    wet_r = array.array("f", [0.0]) * n_samples
    rand = _make_rng(seed)

    for cue in cue_list:
        ctype = str(cue.get("type", "pluck"))
        t = float(cue.get("t", 0.0))
        if ctype == "pad":
            _add_pad(
                dry_l,
                dry_r,
                wet_l,
                wet_r,
                n_samples,
                t,
                float(cue.get("dur", 4.0)),
                float(cue.get("freq", 146.83)),
                float(cue.get("amp", 0.065)),
                float(cue.get("pan", 0.0)),
                float(cue.get("wet", 0.65)),
                rand,
            )
        elif ctype == "kick":
            _add_pulse_kick(
                dry_l,
                dry_r,
                wet_l,
                wet_r,
                n_samples,
                t,
                float(cue.get("amp", 0.14)),
                float(cue.get("f_top", 98.0)),
                float(cue.get("f_bot", 46.0)),
            )
        elif ctype == "pluck":
            _add_pluck(
                dry_l,
                dry_r,
                wet_l,
                wet_r,
                n_samples,
                t,
                float(cue.get("freq", 293.66)),
                float(cue.get("amp", 0.14)),
                float(cue.get("pan", 0.0)),
                float(cue.get("decay", 4.4)),
                float(cue.get("wet", 0.42)),
            )
        elif ctype == "whoosh":
            _add_whoosh(
                dry_l,
                dry_r,
                wet_l,
                wet_r,
                n_samples,
                t,
                float(cue.get("dur", 0.28)),
                float(cue.get("amp", 0.075)),
                float(cue.get("pan", 0.0)),
                rand,
            )
        elif ctype == "drop":
            amp = float(cue.get("amp", 0.26))
            _add_pulse_kick(dry_l, dry_r, wet_l, wet_r, n_samples, t, amp, 125.0, 36.0)
            _add_whoosh(
                dry_l, dry_r, wet_l, wet_r, n_samples, max(0.0, t - 0.12), 0.30, amp * 0.35, 0.0, rand
            )
        else:
            raise StudioError("invalid_input", f"Unsupported cue type: {ctype}")

    # Stereo comb reverb (2 tuned comb lines per channel for fast pure-Python rendering)
    d_l0, d_l1 = 1557, 1422
    d_r0, d_r1 = 1580, 1445
    buf_l0 = [0.0] * d_l0
    buf_l1 = [0.0] * d_l1
    buf_r0 = [0.0] * d_r0
    buf_r1 = [0.0] * d_r1
    idx_l0 = idx_l1 = idx_r0 = idx_r1 = 0
    fb = 0.74

    out_l = array.array("f", [0.0]) * n_samples
    out_r = array.array("f", [0.0]) * n_samples

    fade_in_n = min(n_samples // 4, int(0.18 * SAMPLE_RATE))
    fade_out_n = min(n_samples // 2, int(0.60 * SAMPLE_RATE))
    fade_out_start = n_samples - fade_out_n

    peak = 0.0
    sum_sq_pre = 0.0
    for i in range(n_samples):
        wl = wet_l[i]
        wr = wet_r[i]

        yl0 = buf_l0[idx_l0]
        buf_l0[idx_l0] = wl + yl0 * fb
        idx_l0 = idx_l0 + 1 if idx_l0 + 1 < d_l0 else 0

        yl1 = buf_l1[idx_l1]
        buf_l1[idx_l1] = wl + yl1 * fb
        idx_l1 = idx_l1 + 1 if idx_l1 + 1 < d_l1 else 0

        yr0 = buf_r0[idx_r0]
        buf_r0[idx_r0] = wr + yr0 * fb
        idx_r0 = idx_r0 + 1 if idx_r0 + 1 < d_r0 else 0

        yr1 = buf_r1[idx_r1]
        buf_r1[idx_r1] = wr + yr1 * fb
        idx_r1 = idx_r1 + 1 if idx_r1 + 1 < d_r1 else 0

        fade = 1.0
        if i < fade_in_n and fade_in_n > 0:
            u = i / fade_in_n
            fade *= u * u * (3.0 - 2.0 * u)
        if i > fade_out_start and fade_out_n > 0:
            u = (n_samples - i) / fade_out_n
            fade *= u * u * (3.0 - 2.0 * u)

        l_val = (dry_l[i] + (yl0 + yl1) * 0.20) * fade
        r_val = (dry_r[i] + (yr0 + yr1) * 0.20) * fade
        out_l[i] = l_val
        out_r[i] = r_val
        al = -l_val if l_val < 0.0 else l_val
        ar = -r_val if r_val < 0.0 else r_val
        if al > peak:
            peak = al
        if ar > peak:
            peak = ar
        sum_sq_pre += l_val * l_val + r_val * r_val

    # Target -2.5 dBFS peak ceiling and ~ -20 dBFS RMS bed (mute-first safe)
    target_peak_lin = 10.0 ** (-2.5 / 20.0)  # ~ 0.7499
    target_rms_lin = 10.0 ** (-20.0 / 20.0)  # 0.10
    pre_rms = math.sqrt(sum_sq_pre / (2.0 * n_samples)) if n_samples > 0 else 0.0

    if peak > 1e-6:
        peak_cap = target_peak_lin / peak
        rms_gain = (target_rms_lin / pre_rms) if pre_rms > 1e-6 else 1.0
        norm = min(peak_cap, max(rms_gain, min(2.5, peak_cap)))
    else:
        norm = 1.0

    # tanh soft limiter + 16-bit interleaved PCM packing
    pcm = bytearray(n_samples * 4)
    pack_into = struct.pack_into
    tanh = math.tanh
    final_peak = 0.0
    sum_sq_post = 0.0
    post_scale = target_peak_lin  # keep post-tanh ceiling <= -2.5 dBFS
    drive = norm / post_scale if post_scale > 0.0 else norm

    for i in range(n_samples):
        sl = tanh(out_l[i] * drive) * post_scale
        sr_v = tanh(out_r[i] * drive) * post_scale
        sum_sq_post += sl * sl + sr_v * sr_v
        al = -sl if sl < 0.0 else sl
        ar = -sr_v if sr_v < 0.0 else sr_v
        if al > final_peak:
            final_peak = al
        if ar > final_peak:
            final_peak = ar
        il = int(round(_clamp(sl, -1.0, 1.0) * 32767.0))
        ir = int(round(_clamp(sr_v, -1.0, 1.0) * 32767.0))
        pack_into("<hh", pcm, i * 4, il, ir)

    parent = os.path.dirname(abs_wav)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with wave.open(abs_wav, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm)

    rms_db = 20.0 * math.log10(math.sqrt(sum_sq_post / (2.0 * n_samples)) + 1e-9)
    peak_db = 20.0 * math.log10(final_peak + 1e-9)

    return {
        "ok": True,
        "dry_run": False,
        "out_wav": abs_wav,
        "sample_rate": SAMPLE_RATE,
        "channels": 2,
        "bit_depth": 16,
        "duration_sec": dur_sec,
        "samples": n_samples,
        "bpm": bpm,
        "cue_count": len(cue_list),
        "peak_dbfs": round(peak_db, 2),
        "rms_dbfs": round(rms_db, 2),
    }
