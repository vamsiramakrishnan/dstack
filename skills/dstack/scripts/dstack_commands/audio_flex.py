"""audio-flex: bake causal band-limited audio envelopes & damped spring curves for deterministic renderAt(t).

Pure Python 3.12 stdlib (with automatic NumPy FFT fast path when available) + FFmpeg/wave decode.
Inspired by Cinetic v3's `rhythm.py:pressure(band).flex(hz, damping)` (MIT, Leonxlnx/cinetic),
adapted to emit compact 400 Hz JSON curves consumable by Three.js shaders and HTML visual essays.
"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from .temporal import decode_audio_mono

DEFAULT_BANDS: dict[str, tuple[float, float]] = {
    "sub": (20.0, 120.0),
    "low": (120.0, 400.0),
    "voice": (300.0, 2800.0),
    "perc": (620.0, 1800.0),
    "air": (3000.0, 10000.0),
}


def parse_band_specs(specs: Sequence[str] | None) -> dict[str, tuple[float, float]]:
    """Parse repeatable `name:low-high` band arguments into validated Hz ranges."""
    if not specs:
        return dict(DEFAULT_BANDS)
    out: dict[str, tuple[float, float]] = {}
    for raw in specs:
        txt = raw.strip()
        if ":" not in txt or "-" not in txt.split(":", 1)[1]:
            raise ValueError(f"Invalid --band '{raw}'; expected 'name:low-high' (e.g. perc:620-1800).")
        name, rng = txt.split(":", 1)
        name = name.strip()
        lo_s, hi_s = rng.split("-", 1)
        lo, hi = float(lo_s.strip()), float(hi_s.strip())
        if not name:
            raise ValueError(f"Empty band name in '{raw}'.")
        if not (0.0 <= lo < hi <= 24000.0):
            raise ValueError(f"Band '{name}' frequencies must satisfy 0 <= low < high <= 24000, got {lo}-{hi}.")
        out[name] = (lo, hi)
    return out


def _next_pow2(n: int) -> int:
    p = 1
    while p < n:
        p <<= 1
    return p


def _radix2_fft_inplace(re_buf: list[float], im_buf: list[float]) -> None:
    """Iterative Cooley-Tukey radix-2 FFT in pure Python for power-of-two real windows."""
    n = len(re_buf)
    j = 0
    for i in range(1, n):
        bit = n >> 1
        while j & bit:
            j ^= bit
            bit >>= 1
        j ^= bit
        if i < j:
            re_buf[i], re_buf[j] = re_buf[j], re_buf[i]
            im_buf[i], im_buf[j] = im_buf[j], im_buf[i]

    length = 2
    while length <= n:
        ang = -2.0 * math.pi / length
        wlen_r = math.cos(ang)
        wlen_i = math.sin(ang)
        half = length >> 1
        for i in range(0, n, length):
            wr = 1.0
            wi = 0.0
            for k in range(half):
                u_r = re_buf[i + k]
                u_i = im_buf[i + k]
                idx2 = i + k + half
                v_r = re_buf[idx2] * wr - im_buf[idx2] * wi
                v_i = re_buf[idx2] * wi + im_buf[idx2] * wr
                re_buf[i + k] = u_r + v_r
                im_buf[i + k] = u_i + v_i
                re_buf[idx2] = u_r - v_r
                im_buf[idx2] = u_i - v_i
                wr, wi = wr * wlen_r - wi * wlen_i, wr * wlen_i + wi * wlen_r
        length <<= 1


def _damped_spring(drive: Sequence[float], *, control_hz: float, freq_hz: float, damping: float) -> list[float]:
    """Integrate causal second-order damped harmonic oscillator: x'' + 2*zeta*w*x' + w^2*(x - u) = 0."""
    if freq_hz <= 0.0 or damping <= 0.0:
        raise ValueError(f"Spring freq_hz ({freq_hz}) and damping ({damping}) must be positive.")
    dt = 1.0 / control_hz
    # Sub-step to guarantee numerical stability even for high spring frequencies.
    substeps = max(1, int(math.ceil(freq_hz * 8.0 / control_hz)))
    h = dt / substeps
    w = 2.0 * math.pi * freq_hz
    w2 = w * w
    two_zw = 2.0 * damping * w

    x = 0.0
    v = 0.0
    out: list[float] = []
    for u in drive:
        for _ in range(substeps):
            a = w2 * (u - x) - two_zw * v
            v += a * h
            x += v * h
        out.append(round(x, 4))
    return out


def _detect_peaks(
    values: Sequence[float], control_hz: float, *, min_height: float = 0.25, min_sep_sec: float = 0.18
) -> list[float]:
    """Extract prominent causal peak timestamps for optional beat/strike diagnostics."""
    min_sep = max(1, int(round(min_sep_sec * control_hz)))
    peaks: list[float] = []
    last_i = -min_sep
    n = len(values)
    for i in range(1, n - 1):
        v = values[i]
        if v >= min_height and v >= values[i - 1] and v > values[i + 1] and (i - last_i) >= min_sep:
            peaks.append(round(i / control_hz, 4))
            last_i = i
    return peaks


def bake_audio_flex(
    media_path: str | Path,
    out_json: str | Path | None = None,
    *,
    bands: Mapping[str, tuple[float, float]] | None = None,
    control_hz: float = 400.0,
    window_ms: float = 30.0,
    attack_ms: float = 4.0,
    release_ms: float = 55.0,
    floor_db: float = -50.0,
    top_db: float = -16.0,
    spring_hz: float = 14.0,
    damping: float = 0.36,
    sample_rate: int = 48000,
) -> dict[str, Any]:
    """Bake causal Parseval band-power envelopes and damped spring responses into a deterministic JSON curve."""
    if not (25.0 <= control_hz <= 400.0):
        raise ValueError(f"control_hz must be in [25, 400], got {control_hz}")
    if not (5.0 <= window_ms <= 250.0):
        raise ValueError(f"window_ms must be in [5, 250], got {window_ms}")
    if not (floor_db < top_db):
        raise ValueError(f"floor_db ({floor_db}) must be < top_db ({top_db})")

    band_map = dict(bands) if bands is not None else dict(DEFAULT_BANDS)
    samples = decode_audio_mono(media_path, rate=sample_rate)
    if not samples:
        raise ValueError(f"Decoded audio is empty: {media_path}")

    n_samples = len(samples)
    duration_sec = round(n_samples / float(sample_rate), 4)
    hop = max(1, int(round(sample_rate / control_hz)))
    eff_control_hz = sample_rate / float(hop)

    win_n = _next_pow2(max(64, int(round(sample_rate * window_ms / 1000.0))))
    hann = [0.5 * (1.0 - math.cos(2.0 * math.pi * i / max(1, win_n - 1))) for i in range(win_n)]
    hann_sq_sum = sum(w * w for w in hann)
    bin_hz = sample_rate / float(win_n)
    half_bins = win_n // 2 + 1

    # Map each band to FFT bin indices and Parseval normalization weights.
    band_bins: dict[str, list[tuple[int, float]]] = {}
    for b_name, (lo_hz, hi_hz) in band_map.items():
        idxs: list[tuple[int, float]] = []
        for k in range(half_bins):
            f = k * bin_hz
            if f >= lo_hz and (f < hi_hz or hi_hz >= sample_rate / 2.0):
                mult = 1.0 if (k == 0 or k == win_n // 2) else 2.0
                idxs.append((k, mult / (win_n * hann_sq_sum)))
        if not idxs:
            # Fallback to nearest bin so narrow bands still work cleanly.
            nearest = max(0, min(half_bins - 1, int(round(0.5 * (lo_hz + hi_hz) / bin_hz))))
            mult = 1.0 if (nearest == 0 or nearest == win_n // 2) else 2.0
            idxs.append((nearest, mult / (win_n * hann_sq_sum)))
        band_bins[b_name] = idxs

    n_steps = max(1, (n_samples + hop - 1) // hop)
    raw_powers: dict[str, list[float]] = {name: [0.0] * n_steps for name in band_map}

    # Optional NumPy vectorized FFT fast path.
    used_numpy = False
    try:
        import numpy as np

        arr = np.asarray(samples, dtype=np.float32)
        padded = np.pad(arr, (win_n, win_n), mode="constant")
        win_np = np.asarray(hann, dtype=np.float32)
        starts = np.arange(n_steps) * hop
        # Causal window ends at sample index t (i.e. padded[s : s + win_n] covers samples [t - win_n, t)).
        for chunk_lo in range(0, n_steps, 256):
            chunk_hi = min(n_steps, chunk_lo + 256)
            batch = np.stack([padded[s : s + win_n] for s in starts[chunk_lo:chunk_hi]], axis=0)
            spec = np.fft.rfft(batch * win_np, axis=1)
            mag2 = (spec.real * spec.real + spec.imag * spec.imag).astype(np.float64)
            for b_name, pairs in band_bins.items():
                b_idx = [p[0] for p in pairs]
                b_w = np.asarray([p[1] for p in pairs], dtype=np.float64)
                pvals = (mag2[:, b_idx] * b_w).sum(axis=1)
                raw_powers[b_name][chunk_lo:chunk_hi] = pvals.tolist()
        used_numpy = True
    except ImportError:
        pass

    if not used_numpy:
        for step_idx in range(n_steps):
            end = step_idx * hop
            start = end - win_n
            re_buf = [0.0] * win_n
            im_buf = [0.0] * win_n
            lo_i = max(0, -start)
            hi_i = min(win_n, n_samples - start)
            for k in range(lo_i, hi_i):
                re_buf[k] = samples[start + k] * hann[k]
            _radix2_fft_inplace(re_buf, im_buf)
            for b_name, pairs in band_bins.items():
                acc = 0.0
                for k, weight in pairs:
                    r_v = re_buf[k]
                    i_v = im_buf[k]
                    acc += (r_v * r_v + i_v * i_v) * weight
                raw_powers[b_name][step_idx] = acc

    dt = 1.0 / eff_control_hz
    up = -math.expm1(-1000.0 * dt / attack_ms) if attack_ms > 0 else 1.0
    down = -math.expm1(-1000.0 * dt / release_ms) if release_ms > 0 else 1.0
    db_span = top_db - floor_db

    bands_payload: dict[str, Any] = {}
    for b_name, (lo_hz, hi_hz) in band_map.items():
        pows = raw_powers[b_name]
        env: list[float] = []
        y = 0.0
        for p_val in pows:
            db = 10.0 * math.log10(max(p_val, 1e-18))
            norm = max(0.0, min(1.0, (db - floor_db) / db_span))
            y += (norm - y) * (up if norm > y else down)
            env.append(round(y, 4))
        flex = _damped_spring(env, control_hz=eff_control_hz, freq_hz=spring_hz, damping=damping)
        peaks = _detect_peaks(flex, eff_control_hz)
        bands_payload[b_name] = {
            "hz_range": [lo_hz, hi_hz],
            "max_raw": round(max(env), 4) if env else 0.0,
            "max_flex": round(max(flex), 4) if flex else 0.0,
            "peak_count": len(peaks),
            "peak_times": peaks[:64],
            "raw": env,
            "flex": flex,
        }

    curve = {
        "schema": "dstack.audio-flex/v1",
        "source": str(Path(media_path).resolve()),
        "duration_sec": duration_sec,
        "control_hz": round(eff_control_hz, 3),
        "sample_count": n_steps,
        "window_ms": window_ms,
        "attack_ms": attack_ms,
        "release_ms": release_ms,
        "spring_hz": spring_hz,
        "damping": damping,
        "bands": bands_payload,
    }

    out_path_str: str | None = None
    if out_json is not None:
        out_p = Path(out_json).resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(curve, separators=(",", ":")) + "\n", encoding="utf-8")
        out_path_str = str(out_p)

    return {
        "ok": True,
        "out": out_path_str,
        "duration_sec": duration_sec,
        "control_hz": round(eff_control_hz, 3),
        "sample_count": n_steps,
        "used_numpy": used_numpy,
        "bands": {
            name: {
                "hz_range": info["hz_range"],
                "max_raw": info["max_raw"],
                "max_flex": info["max_flex"],
                "peak_count": info["peak_count"],
                "peak_times": info["peak_times"][:12],
            }
            for name, info in bands_payload.items()
        },
    }
