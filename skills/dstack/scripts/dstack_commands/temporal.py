"""Temporal, H.264 colorimetry, pace/flash/cadence, and audio cue-sync diagnostics.

Pure Python 3.12 stdlib + Pillow + FFmpeg/ffprobe (zero mandatory NumPy dependency).
Inspired in part by Cinetic v3 (MIT, Leonxlnx/cinetic) editorial measurement tools
(`tempo.py`, `review.py`, `stage.py`), adapted for dstack's zero-dependency CLI.
"""

from __future__ import annotations

import array
import json
import math
import re
import shutil
import subprocess
import wave
from collections import deque
from collections.abc import Sequence
from fractions import Fraction
from pathlib import Path
from typing import Any

_SRT_TIME_RE = re.compile(r"^\s*(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})\s*-->\s*(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})")
_TAG_RE = re.compile(r"<[^>]+>")
_WORD_RE = re.compile(r"[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*")

_VUI_PRIMARIES = {
    1: "bt709",
    4: "bt470m",
    5: "bt470bg",
    6: "smpte170m",
    7: "smpte240m",
    9: "bt2020",
}
_VUI_TRANSFER = {
    1: "bt709",
    4: "gamma22",
    5: "gamma28",
    6: "smpte170m",
    7: "smpte240m",
    13: "iec61966-2-1",
    14: "bt2020-10",
    16: "smpte2084",
    18: "arib-std-b67",
}
_VUI_MATRIX = {
    0: "gbr",
    1: "bt709",
    5: "bt470bg",
    6: "smpte170m",
    7: "smpte240m",
    9: "bt2020nc",
}


def _require_tool(name: str) -> str:
    found = shutil.which(name)
    if not found:
        raise RuntimeError(f"Required media binary '{name}' not found on PATH. Install FFmpeg to run temporal checks.")
    return found


def _parse_srt_ts(h: str, m: str, s: str, ms: str) -> float:
    ms_padded = ms.ljust(3, "0")[:3]
    return int(h) * 3600.0 + int(m) * 60.0 + int(s) + int(ms_padded) / 1000.0


def parse_srt(text: str) -> list[dict[str, Any]]:
    """Parse SubRip (.srt) text into normalized cue records."""
    cleaned = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    blocks = re.split(r"\n{2,}", cleaned.strip())
    cues: list[dict[str, Any]] = []
    for block in blocks:
        lines = [ln.strip() for ln in block.split("\n") if ln.strip()]
        if not lines:
            continue
        ts_idx = -1
        match = None
        for idx, ln in enumerate(lines[:2]):
            m = _SRT_TIME_RE.match(ln)
            if m:
                ts_idx = idx
                match = m
                break
        if match is None:
            continue
        start_sec = _parse_srt_ts(*match.groups()[:4])
        end_sec = _parse_srt_ts(*match.groups()[4:])
        if end_sec < start_sec:
            end_sec = start_sec
        body_lines = lines[ts_idx + 1 :]
        raw_text = " ".join(body_lines).strip()
        plain = _TAG_RE.sub("", raw_text).strip()
        words = _WORD_RE.findall(plain)
        dur = max(0.0, end_sec - start_sec)
        wpm = round((len(words) / dur) * 60.0, 1) if dur > 0.05 and words else 0.0
        cues.append(
            {
                "index": len(cues) + 1,
                "start_sec": round(start_sec, 4),
                "end_sec": round(end_sec, 4),
                "duration_sec": round(dur, 4),
                "line": plain,
                "words": len(words),
                "wpm": wpm,
                "kind": "copy",
                "label": f"Cue {len(cues) + 1}",
                "carry": "",
                "motion": "",
            }
        )
    return cues


def load_edit_plan(path: str | Path, *, fps: float = 60.0) -> dict[str, Any]:
    """Load an .srt subtitle script or Cinetic/dstack edit.json beat map into one normalized plan."""
    if fps <= 0:
        raise ValueError(f"fps must be positive, got {fps}")
    p = Path(path).resolve()
    if not p.is_file():
        raise FileNotFoundError(f"Plan file not found: {p}")

    raw_text = p.read_text(encoding="utf-8")
    source_kind = "srt" if p.suffix.lower() == ".srt" else "json"
    entries: list[dict[str, Any]] = []

    if source_kind == "srt":
        for cue in parse_srt(raw_text):
            start_f = int(round(cue["start_sec"] * fps))
            end_f = max(start_f + 1, int(round(cue["end_sec"] * fps)))
            cue["frame"] = start_f
            cue["end_frame"] = end_f
            entries.append(cue)
    else:
        payload = json.loads(raw_text)
        if isinstance(payload, dict):
            raw_list = payload.get("beats") or payload.get("cues") or payload.get("lines") or payload.get("events")
            if isinstance(payload.get("fps"), (int, float)) and payload["fps"] > 0:
                fps = float(payload["fps"])
        elif isinstance(payload, list):
            raw_list = payload
        else:
            raise ValueError(f"Unsupported edit plan structure in {p}")
        if not isinstance(raw_list, list):
            raise ValueError(f"Edit plan must contain a list of beats/cues: {p}")

        for idx, item in enumerate(raw_list):
            if not isinstance(item, dict):
                continue
            if "start_sec" in item:
                start_sec = float(item["start_sec"])
                frame = int(round(start_sec * fps))
            elif "readable" in item:
                frame = int(item["readable"])
                start_sec = frame / fps
            elif "frame" in item:
                frame = int(item["frame"])
                start_sec = frame / fps
            elif "time_sec" in item:
                start_sec = float(item["time_sec"])
                frame = int(round(start_sec * fps))
            else:
                continue

            if "end_sec" in item:
                end_sec = float(item["end_sec"])
                end_frame = int(round(end_sec * fps))
            elif "read_until" in item:
                end_frame = int(item["read_until"])
                end_sec = end_frame / fps
            elif "end_frame" in item:
                end_frame = int(item["end_frame"])
                end_sec = end_frame / fps
            else:
                end_sec = None
                end_frame = None

            line = str(item.get("line") or item.get("text") or "").strip()
            words = _WORD_RE.findall(line)
            entries.append(
                {
                    "index": idx + 1,
                    "frame": frame,
                    "end_frame": end_frame,
                    "start_sec": round(start_sec, 4),
                    "end_sec": round(end_sec, 4) if end_sec is not None else None,
                    "duration_sec": round(max(0.0, end_sec - start_sec), 4) if end_sec is not None else None,
                    "line": line,
                    "words": len(words),
                    "wpm": 0.0,
                    "kind": str(item.get("kind") or ("copy" if line else "action")),
                    "label": str(item.get("label") or item.get("action") or f"Beat {idx + 1}"),
                    "carry": str(item.get("carry") or ""),
                    "motion": str(item.get("motion") or ""),
                    "role": str(item.get("role") or ""),
                }
            )

        entries.sort(key=lambda e: (e["start_sec"], e["index"]))
        # Fill missing end times from the next entry's start time (or +1.5s on the final beat).
        for i, ent in enumerate(entries):
            if ent["end_sec"] is None:
                nxt = entries[i + 1]["start_sec"] if i + 1 < len(entries) else ent["start_sec"] + 1.5
                ent["end_sec"] = round(max(ent["start_sec"] + 0.05, nxt), 4)
                ent["end_frame"] = int(round(ent["end_sec"] * fps))
                ent["duration_sec"] = round(ent["end_sec"] - ent["start_sec"], 4)
            dur = float(ent["duration_sec"] or 0.0)
            ent["wpm"] = round((ent["words"] / dur) * 60.0, 1) if dur > 0.05 and ent["words"] else 0.0

    if not entries:
        raise ValueError(f"No readable cues or beats found in {p}")

    # Compute gaps, reading pace diagnostics, and carry coverage.
    prev_end = 0.0
    fast_reads: list[dict[str, Any]] = []
    long_gaps: list[dict[str, Any]] = []
    wpms: list[float] = []
    spoken_count = 0
    total_words = 0
    carry_count = 0

    for ent in entries:
        gap = max(0.0, round(float(ent["start_sec"]) - prev_end, 4))
        ent["gap_before_sec"] = gap
        if gap >= 3.0 and prev_end > 0.0:
            long_gaps.append({"before_index": ent["index"], "start_sec": round(prev_end, 3), "gap_sec": round(gap, 3)})
        prev_end = max(prev_end, float(ent["end_sec"]))
        if ent["line"]:
            spoken_count += 1
            total_words += int(ent["words"])
            if ent["wpm"] > 0:
                wpms.append(float(ent["wpm"]))
            if ent["wpm"] > 220.0 or (int(ent["words"]) >= 3 and float(ent["duration_sec"]) < 0.7):
                fast_reads.append(
                    {
                        "index": ent["index"],
                        "start_sec": ent["start_sec"],
                        "duration_sec": ent["duration_sec"],
                        "words": ent["words"],
                        "wpm": ent["wpm"],
                        "line": ent["line"],
                    }
                )
        if ent["carry"]:
            carry_count += 1

    wpms_sorted = sorted(wpms)
    median_wpm = wpms_sorted[len(wpms_sorted) // 2] if wpms_sorted else 0.0
    total_sec = round(max(float(e["end_sec"]) for e in entries), 4)

    return {
        "ok": True,
        "source": str(p),
        "source_kind": source_kind,
        "fps": fps,
        "total_sec": total_sec,
        "total_frames": int(round(total_sec * fps)),
        "cue_count": len(entries),
        "spoken_lines": spoken_count,
        "total_words": total_words,
        "median_wpm": round(median_wpm, 1),
        "max_wpm": round(max(wpms), 1) if wpms else 0.0,
        "carry_count": carry_count,
        "carry_coverage": round(carry_count / len(entries), 3),
        "fast_reads": fast_reads,
        "long_gaps": long_gaps,
        "cues": entries,
    }


def _parse_rate(raw: str | None) -> float:
    if not raw or raw == "0/0":
        return 0.0
    try:
        return float(Fraction(raw))
    except (ValueError, ZeroDivisionError):
        return 0.0


def probe_video_metadata(video_path: str | Path) -> dict[str, Any]:
    """Probe dimensions, frame rate, duration, codec, and container color tags via ffprobe."""
    ffprobe = _require_tool("ffprobe")
    p = Path(video_path).resolve()
    if not p.is_file():
        raise FileNotFoundError(f"Video file not found: {p}")

    out = subprocess.check_output(
        [
            ffprobe,
            "-v",
            "error",
            "-show_streams",
            "-show_format",
            "-of",
            "json",
            str(p),
        ],
        text=True,
    )
    info = json.loads(out)
    streams = info.get("streams", [])
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    if v_stream is None:
        raise ValueError(f"No video stream found in {p}")
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    fmt = info.get("format", {})

    fps = _parse_rate(v_stream.get("avg_frame_rate")) or _parse_rate(v_stream.get("r_frame_rate"))
    dur = float(v_stream.get("duration") or fmt.get("duration") or 0.0)
    nb_frames_raw = v_stream.get("nb_frames")
    nb_frames = int(nb_frames_raw) if nb_frames_raw and str(nb_frames_raw).isdigit() else int(round(dur * fps))

    return {
        "path": str(p),
        "width": int(v_stream.get("width") or 0),
        "height": int(v_stream.get("height") or 0),
        "codec": v_stream.get("codec_name") or "unknown",
        "pix_fmt": v_stream.get("pix_fmt") or "unknown",
        "fps": round(fps, 4),
        "duration_sec": round(dur, 4),
        "nb_frames": nb_frames,
        "has_audio": a_stream is not None,
        "audio_codec": a_stream.get("codec_name") if a_stream else None,
        "audio_sample_rate": int(a_stream.get("sample_rate") or 0) if a_stream else 0,
        "container_color": {
            "color_space": v_stream.get("color_space") or "unknown",
            "color_primaries": v_stream.get("color_primaries") or "unknown",
            "color_transfer": v_stream.get("color_transfer") or "unknown",
            "color_range": v_stream.get("color_range") or "unknown",
        },
    }


def check_color_headers(video_path: str | Path, *, require_bt709: bool = False) -> dict[str, Any]:
    """Compare MP4 container colorimetry tags against the first coded H.264 SPS/VUI bitstream."""
    meta = probe_video_metadata(video_path)
    container = meta["container_color"]
    vui: dict[str, Any] = {
        "inspected": False,
        "video_signal_type_present_flag": None,
        "colour_description_present_flag": None,
        "color_primaries": "unknown",
        "color_transfer": "unknown",
        "color_space": "unknown",
        "color_range": "unknown",
    }

    if meta["codec"] == "h264":
        ffmpeg = _require_tool("ffmpeg")
        proc = subprocess.run(
            [
                ffmpeg,
                "-v",
                "info",
                "-i",
                meta["path"],
                "-map",
                "0:v:0",
                "-frames:v",
                "1",
                "-c",
                "copy",
                "-bsf:v",
                "trace_headers",
                "-f",
                "null",
                "-",
            ],
            capture_output=True,
            text=True,
        )
        trace = proc.stderr
        vui["inspected"] = True

        def _extract_int(field: str) -> int | None:
            m = re.search(rf"\b{field}\b\s+\S+\s*=\s*(\d+)", trace)
            return int(m.group(1)) if m else None

        vst = _extract_int("video_signal_type_present_flag")
        cdp = _extract_int("colour_description_present_flag")
        vfr = _extract_int("video_full_range_flag")
        cp = _extract_int("colour_primaries")
        tc = _extract_int("transfer_characteristics")
        mc = _extract_int("matrix_coefficients")
        vui["video_signal_type_present_flag"] = vst
        vui["colour_description_present_flag"] = cdp
        if vfr is not None:
            vui["color_range"] = "pc" if vfr == 1 else "tv"
        if cp is not None:
            vui["color_primaries"] = _VUI_PRIMARIES.get(cp, f"code:{cp}")
        if tc is not None:
            vui["color_transfer"] = _VUI_TRANSFER.get(tc, f"code:{tc}")
        if mc is not None:
            vui["color_space"] = _VUI_MATRIX.get(mc, f"code:{mc}")

    is_bt709_container = (
        container["color_space"] == "bt709"
        and container["color_primaries"] == "bt709"
        and container["color_transfer"] == "bt709"
    )
    is_bt709_vui = (
        vui["color_space"] == "bt709" and vui["color_primaries"] == "bt709" and vui["color_transfer"] == "bt709"
    )

    mismatches: list[str] = []
    warnings: list[str] = []
    if vui["inspected"]:
        for key in ("color_space", "color_primaries", "color_transfer", "color_range"):
            c_val = container[key]
            v_val = vui[key]
            if c_val != "unknown" and v_val != "unknown" and c_val != v_val:
                mismatches.append(f"{key}: container={c_val} vs h264_vui={v_val}")
            elif c_val != "unknown" and v_val == "unknown":
                warnings.append(f"{key}: container={c_val} but coded H.264 VUI omits {key}")
            elif c_val == "unknown" and v_val != "unknown":
                warnings.append(f"{key}: h264_vui={v_val} but MP4 container omits {key}")

    if not is_bt709_container:
        warnings.append("Container colorimetry is not fully tagged Rec.709 (bt709/bt709/bt709).")
    if vui["inspected"] and not is_bt709_vui:
        warnings.append("First coded H.264 SPS VUI is not tagged Rec.709; Safari/QuickTime may shift color.")

    ok = len(mismatches) == 0
    if require_bt709 and (not is_bt709_container or (vui["inspected"] and not is_bt709_vui)):
        ok = False

    return {
        "ok": ok,
        "path": meta["path"],
        "codec": meta["codec"],
        "pix_fmt": meta["pix_fmt"],
        "dimensions": [meta["width"], meta["height"]],
        "fps": meta["fps"],
        "duration_sec": meta["duration_sec"],
        "nb_frames": meta["nb_frames"],
        "container": container,
        "vui": vui,
        "is_bt709_container": is_bt709_container,
        "is_bt709_vui": is_bt709_vui,
        "container_vui_match": len(mismatches) == 0,
        "mismatches": mismatches,
        "warnings": warnings,
    }


def _stream_raw_frames(video_path: str, width: int, height: int, pix_fmt: str = "rgb24", fps: float | None = None):
    """Yield raw frame bytes one frame at a time from FFmpeg with constant memory."""
    ffmpeg = _require_tool("ffmpeg")
    vf = f"scale={width}:{height}:flags=area"
    if fps is not None:
        vf = f"fps={fps},{vf}"
    cmd = [
        ffmpeg,
        "-v",
        "error",
        "-i",
        video_path,
        "-map",
        "0:v:0",
        "-vf",
        vf,
        "-pix_fmt",
        pix_fmt,
        "-f",
        "rawvideo",
        "pipe:1",
    ]
    bpp = 3 if pix_fmt == "rgb24" else 1
    frame_bytes = width * height * bpp
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdout is not None
    try:
        while True:
            chunk = proc.stdout.read(frame_bytes)
            if len(chunk) < frame_bytes:
                break
            yield chunk
    finally:
        proc.stdout.close()
        stderr = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
        if proc.stderr:
            proc.stderr.close()
        rc = proc.wait()
        if rc != 0 and stderr.strip():
            raise RuntimeError(f"FFmpeg decode failed: {stderr.strip()}")


def _measure_rgb_change(a: bytes, b: bytes, width: int, height: int, threshold: int = 16) -> tuple[float, float, float]:
    """Fraction of pixels whose max RGB channel diff exceeds threshold (whole, center 50%, outside)."""
    try:
        import numpy as np  # optional fast path

        arr_a = np.frombuffer(a, dtype=np.uint8).reshape(height, width, 3).astype(np.int16)
        arr_b = np.frombuffer(b, dtype=np.uint8).reshape(height, width, 3).astype(np.int16)
        changed = np.max(np.abs(arr_a - arr_b), axis=-1) > threshold
        y0, y1 = height // 4, height - height // 4
        x0, x1 = width // 4, width - width // 4
        inside = changed[y0:y1, x0:x1]
        total_changed = int(changed.sum())
        inside_changed = int(inside.sum())
        total_px = width * height
        inside_px = max(1, inside.size)
        outer_px = max(1, total_px - inside_px)
        return (
            round(total_changed / total_px, 5),
            round(inside_changed / inside_px, 5),
            round((total_changed - inside_changed) / outer_px, 5),
        )
    except ImportError:
        pass

    # Pure Python 3.12 fallback (192x108 -> ~20k pixels, takes ~8ms/frame).
    y0, y1 = height // 4, height - height // 4
    x0, x1 = width // 4, width - width // 4
    total_changed = 0
    inside_changed = 0
    row_stride = width * 3
    for y in range(height):
        base = y * row_stride
        in_y = y0 <= y < y1
        for x in range(width):
            off = base + x * 3
            dr = a[off] - b[off]
            if dr < 0:
                dr = -dr
            if dr > threshold:
                total_changed += 1
                if in_y and x0 <= x < x1:
                    inside_changed += 1
                continue
            dg = a[off + 1] - b[off + 1]
            if dg < 0:
                dg = -dg
            if dg > threshold:
                total_changed += 1
                if in_y and x0 <= x < x1:
                    inside_changed += 1
                continue
            db = a[off + 2] - b[off + 2]
            if db < 0:
                db = -db
            if db > threshold:
                total_changed += 1
                if in_y and x0 <= x < x1:
                    inside_changed += 1
    total_px = max(1, width * height)
    inside_px = max(1, (y1 - y0) * (x1 - x0))
    outer_px = max(1, total_px - inside_px)
    return (
        round(total_changed / total_px, 5),
        round(inside_changed / inside_px, 5),
        round((total_changed - inside_changed) / outer_px, 5),
    )


def analyze_tempo(
    video_path: str | Path,
    *,
    tail: float = 1.2,
    window: float = 1.4,
    threshold: int = 16,
) -> dict[str, Any]:
    """Grain-immune 10Hz tempo sensor separating reading-center vs. periphery change over 200ms spans."""
    meta = probe_video_metadata(video_path)
    dur = float(meta["duration_sec"])
    if dur <= 0.25:
        raise ValueError(f"Video too short for tempo analysis ({dur}s): {meta['path']}")

    eff_tail = tail if 0.0 <= tail < dur - 0.3 else 0.0
    if not (0.4 <= window <= 30.0):
        raise ValueError(f"window must be between 0.4 and 30.0s, got {window}")

    w, h = meta["width"], meta["height"]
    scale = 192.0 / max(1, max(w, h))
    pw = max(4, int(round(w * scale / 2.0)) * 2)
    ph = max(4, int(round(h * scale / 2.0)) * 2)

    fps_src = meta["fps"] or 24.0
    history: deque[tuple[int, bytes]] = deque(maxlen=3)
    samples_rows: list[dict[str, Any]] = []
    for idx, raw in enumerate(_stream_raw_frames(meta["path"], pw, ph, pix_fmt="rgb24", fps=10.0)):
        t_cur = round(idx * 0.1, 2)
        history.append((idx, raw))
        if len(history) == 3:
            old_idx, old_buf = history[0]
            area, center, outside = _measure_rgb_change(old_buf, raw, pw, ph, threshold=threshold)
            samples_rows.append(
                {
                    "t": t_cur,
                    "frame": int(round(t_cur * fps_src)),
                    "previous": int(round((old_idx * 0.1) * fps_src)),
                    "area": area,
                    "center": center,
                    "outside": outside,
                }
            )

    body = [r for r in samples_rows if r["t"] < dur - eff_tail - 1e-6]
    if not body:
        body = samples_rows
    if not body:
        raise ValueError(f"No tempo samples decoded from {meta['path']}")

    areas = [float(r["area"]) for r in body]
    centers = [float(r["center"]) for r in body]
    outsides = [float(r["outside"]) for r in body]
    n = len(body)

    def _passage(lo: int, hi: int) -> dict[str, Any]:
        seg = areas[lo:hi]
        c_seg = centers[lo:hi]
        return {
            "start": round(max(0.0, float(body[lo]["t"]) - 0.2), 2),
            "end": round(float(body[hi - 1]["t"]), 2),
            "first": int(body[lo]["previous"]),
            "last": int(body[hi - 1]["frame"]),
            "mean_area": round(sum(seg) / max(1, len(seg)), 5),
            "mean_center": round(sum(c_seg) / max(1, len(c_seg)), 5),
            "peak_area": round(max(seg), 5),
        }

    # Quiet runs: sustained low motion in both whole frame and reading center.
    quiet = [a < 0.035 and c < 0.085 for a, c in zip(areas, centers)]
    if n > 2:
        bridged = list(quiet)
        for i in range(1, n - 1):
            if quiet[i - 1] and quiet[i + 1] and areas[i] < 0.065:
                bridged[i] = True
        quiet = bridged

    spans: list[tuple[int, int]] = []
    i = 0
    while i < n:
        if quiet[i]:
            j = i
            while j < n and quiet[j]:
                j += 1
            if j - i >= 9:
                spans.append((i, j))
            i = j
        else:
            i += 1
    spans.sort(key=lambda sp: -(sp[1] - sp[0]))
    quiet_runs = [_passage(a, b) for a, b in spans]

    # Non-overlapping weakest windows vs strongest window.
    width = min(n, max(1, round(10 * window) - 1))
    scores = [0.72 * a + 0.28 * c for a, c in zip(areas, centers)]
    win_costs: list[tuple[float, int]] = []
    running = sum(scores[:width])
    for start in range(n - width + 1):
        if start > 0:
            running += scores[start + width - 1] - scores[start - 1]
        win_costs.append((running / width, start))

    inspect_starts: list[int] = []
    for _cost, idx_start in sorted(win_costs, key=lambda x: (x[0], x[1])):
        if all(abs(idx_start - k) >= width + 1 for k in inspect_starts):
            inspect_starts.append(idx_start)
        if len(inspect_starts) == 3:
            break

    strongest_start = max(win_costs, key=lambda x: (x[0], -x[1]))[1]

    def _median(vals: Sequence[float]) -> float:
        s = sorted(vals)
        m = len(s) // 2
        return round(s[m] if len(s) % 2 else 0.5 * (s[m - 1] + s[m]), 5)

    return {
        "ok": True,
        "file": Path(meta["path"]).name,
        "seconds": round(dur, 4),
        "preview": [pw, ph],
        "fps": meta["fps"],
        "threshold": threshold,
        "body_seconds": round(max(0.0, dur - eff_tail), 4),
        "tail_ignored": eff_tail,
        "median_area": _median(areas),
        "median_center": _median(centers),
        "median_outside": _median(outsides),
        "localized_fraction": round(sum(1 for a in areas if a < 0.01) / n, 5),
        "broad_fraction": round(sum(1 for a in areas if a >= 0.08) / n, 5),
        "quiet_runs": quiet_runs,
        "inspect": [_passage(s, s + width) for s in inspect_starts],
        "strongest": _passage(strongest_start, strongest_start + width),
        "samples": samples_rows,
        "note": "Inspect the flagged windows muted beside the strongest passage. A cue to look is not a quality score.",
    }


def analyze_flash_and_cadence(video_path: str | Path, *, max_frames: int = 1800) -> dict[str, Any]:
    """Detect photosensitive local luminance flash bursts and accidental repeated-frame pulldown."""
    meta = probe_video_metadata(video_path)
    fps = meta["fps"] or 24.0
    w, h = meta["width"], meta["height"]
    scale = 160.0 / max(1, max(w, h))
    pw = max(16, int(round(w * scale / 4.0)) * 4)
    ph = max(16, int(round(h * scale / 4.0)) * 4)

    prev_frame: bytes | None = None
    prev_tile_luma: list[float] | None = None
    prev_tile_dir = [0] * 16

    tile_w, tile_h = pw // 4, ph // 4
    reversal_events: list[tuple[float, int]] = []
    frame_deltas: list[float] = []

    for idx, buf in enumerate(_stream_raw_frames(meta["path"], pw, ph, pix_fmt="gray")):
        if idx >= max_frames:
            break
        t = idx / fps
        # Compute 4x4 tile mean luminance (0..1)
        tiles: list[float] = []
        for ty in range(4):
            y0, y1 = ty * tile_h, (ty + 1) * tile_h
            for tx in range(4):
                x0, x1 = tx * tile_w, (tx + 1) * tile_w
                acc = 0
                for y in range(y0, y1):
                    row_off = y * pw
                    acc += sum(buf[row_off + x0 : row_off + x1])
                tiles.append(acc / (tile_w * tile_h * 255.0))

        if prev_tile_luma is not None:
            tile_revs = 0
            for k in range(16):
                diff = tiles[k] - prev_tile_luma[k]
                if abs(diff) >= 0.20:
                    direction = 1 if diff > 0 else -1
                    if prev_tile_dir[k] != 0 and direction != prev_tile_dir[k]:
                        tile_revs += 1
                    prev_tile_dir[k] = direction
            if tile_revs >= 2:
                reversal_events.append((t, tile_revs))

        if prev_frame is not None:
            # Strided 2x2 subsample for fast exact consecutive frame delta
            total = 0
            cnt = 0
            for off in range(0, len(buf), 4):
                d = buf[off] - prev_frame[off]
                total += -d if d < 0 else d
                cnt += 1
            frame_deltas.append(total / max(1, cnt))

        prev_frame = buf
        prev_tile_luma = tiles

    # Sliding 1-second window for flash hazard (>= 4 opposite-direction high-contrast flashes/sec)
    flash_windows: list[dict[str, Any]] = []
    if reversal_events:
        left = 0
        for right, (t_r, _) in enumerate(reversal_events):
            while reversal_events[left][0] < t_r - 1.0:
                left += 1
            count = right - left + 1
            if count >= 4:
                t_start = round(reversal_events[left][0], 3)
                t_end = round(t_r, 3)
                if not flash_windows or t_start > flash_windows[-1]["end_sec"]:
                    flash_windows.append({"start_sec": t_start, "end_sec": t_end, "reversals_in_1s": count})
                else:
                    flash_windows[-1]["end_sec"] = t_end
                    flash_windows[-1]["reversals_in_1s"] = max(flash_windows[-1]["reversals_in_1s"], count)

    # Detect sustained repeated-frame pulldown during active motion (e.g. 15/24fps inside 60fps).
    cadence_windows: list[dict[str, Any]] = []
    win_len = max(12, int(round(fps * 1.0)))
    step = max(6, win_len // 2)
    for start in range(0, max(0, len(frame_deltas) - win_len + 1), step):
        seg = frame_deltas[start : start + win_len]
        moving = sum(1 for d in seg if d >= 1.2)
        dups = sum(1 for d in seg if d < 0.25)
        dup_ratio = dups / len(seg)
        if moving >= 4 and dup_ratio >= 0.40:
            cadence_windows.append(
                {
                    "start_sec": round(start / fps, 3),
                    "end_sec": round((start + win_len) / fps, 3),
                    "duplicate_fraction": round(dup_ratio, 3),
                    "moving_steps": moving,
                }
            )

    return {
        "ok": len(flash_windows) == 0,
        "frames_scanned": len(frame_deltas) + (1 if prev_frame is not None else 0),
        "flash_windows": flash_windows,
        "cadence_windows": cadence_windows,
    }


def decode_audio_mono(media_path: str | Path, *, rate: int = 48000) -> array.array:
    """Decode any WAV/MP3/MP4 audio track into normalized float32 mono samples at `rate` Hz."""
    p = Path(media_path).resolve()
    if not p.is_file():
        raise FileNotFoundError(f"Audio/media file not found: {p}")

    # Fast pure-Python path for uncompressed 16-bit PCM WAV at matching sample rate.
    if p.suffix.lower() == ".wav":
        try:
            with wave.open(str(p), "rb") as wf:
                if wf.getframerate() == rate and wf.getsampwidth() == 2 and wf.getcomptype() == "NONE":
                    ch = wf.getnchannels()
                    raw = wf.readframes(wf.getnframes())
                    pcm = array.array("h")
                    pcm.frombytes(raw)
                    out = array.array("f")
                    inv = 1.0 / 32768.0
                    if ch == 1:
                        out.extend(s * inv for s in pcm)
                    else:
                        for i in range(0, len(pcm) - ch + 1, ch):
                            acc = 0
                            for c in range(ch):
                                acc += pcm[i + c]
                            out.append((acc / ch) * inv)
                    return out
        except wave.Error:
            pass

    ffmpeg = _require_tool("ffmpeg")
    proc = subprocess.run(
        [
            ffmpeg,
            "-v",
            "error",
            "-i",
            str(p),
            "-vn",
            "-ac",
            "1",
            "-ar",
            str(rate),
            "-f",
            "f32le",
            "pipe:1",
        ],
        capture_output=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"FFmpeg audio decode failed for {p}: {proc.stderr.decode('utf-8', errors='replace').strip()}"
        )
    samples = array.array("f")
    samples.frombytes(proc.stdout)
    return samples


def _cross_correlate_offset(
    program: array.array, take: array.array, center_idx: int, hit_idx: int, search_n: int
) -> tuple[int, float]:
    """Find sample lag maximizing normalized cross-correlation of `take` inside `program`."""
    n_prog = len(program)
    n_take = len(take)
    take_norm = math.sqrt(sum(v * v for v in take))
    if take_norm < 1e-8 or n_take == 0:
        return 0, 0.0

    # Downsample 8x (6 kHz) for fast coarse search, then refine +-16 samples at 48 kHz.
    stride = 8
    take_ds = [take[i] for i in range(0, n_take, stride)]
    t_len = len(take_ds)
    t_norm = math.sqrt(sum(v * v for v in take_ds)) or 1.0

    best_lag = 0
    best_corr = -1.0
    for lag in range(-search_n, search_n + 1, stride):
        start = center_idx + lag - hit_idx
        if start < 0 or start + n_take > n_prog:
            continue
        dot = 0.0
        p_sq = 0.0
        for j in range(t_len):
            pv = program[start + j * stride]
            dot += pv * take_ds[j]
            p_sq += pv * pv
        denom = math.sqrt(p_sq) * t_norm
        corr = dot / denom if denom > 1e-9 else 0.0
        if corr > best_corr:
            best_corr = corr
            best_lag = lag

    # Fine refinement around best_lag
    lo = max(-search_n, best_lag - stride)
    hi = min(search_n, best_lag + stride)
    fine_lag = best_lag
    fine_corr = best_corr
    for lag in range(lo, hi + 1):
        start = center_idx + lag - hit_idx
        if start < 0 or start + n_take > n_prog:
            continue
        dot = 0.0
        p_sq = 0.0
        for j in range(0, n_take, 2):
            pv = program[start + j]
            tv = take[j]
            dot += pv * tv
            p_sq += pv * pv
        denom = math.sqrt(p_sq) * (take_norm / math.sqrt(2.0))
        corr = dot / denom if denom > 1e-9 else 0.0
        if corr > fine_corr:
            fine_corr = corr
            fine_lag = lag

    return fine_lag, round(fine_corr, 4)


def verify_audio_sync(
    media_path: str | Path,
    cues: Sequence[dict[str, Any]] | str | Path,
    *,
    fps: float = 60.0,
    search_sec: float = 0.085,
    tolerance_ms: float = 35.0,
) -> dict[str, Any]:
    """Verify decoded audio transients against declared cue frames/timestamps (`contact.json` or `edit.json`)."""
    if isinstance(cues, (str, Path)):
        cue_path = Path(cues).resolve()
        if cue_path.suffix.lower() == ".srt":
            cue_list = load_edit_plan(cue_path, fps=fps)["cues"]
        else:
            raw = json.loads(cue_path.read_text(encoding="utf-8"))
            cue_list = raw.get("cues", raw.get("beats", [])) if isinstance(raw, dict) else raw
    else:
        cue_list = list(cues)

    rate = 48000
    samples = decode_audio_mono(media_path, rate=rate)
    if not samples:
        return {"ok": False, "error": "Decoded audio stream is empty.", "cues": []}

    # Build 5ms RMS envelope (200 Hz) for onset flux detection.
    hop = rate // 200  # 240 samples = 5ms
    env: list[float] = []
    for i in range(0, len(samples) - hop + 1, hop):
        sq = 0.0
        for j in range(i, i + hop, 2):
            v = samples[j]
            sq += v * v
        env.append(math.sqrt(sq / (hop / 2)))

    flux = [0.0] + [max(0.0, env[i] - env[i - 1]) for i in range(1, len(env))]
    global_med_flux = sorted(flux)[len(flux) // 2] if flux else 1e-6
    noise_floor = max(1e-5, global_med_flux * 2.5)

    results: list[dict[str, Any]] = []
    late_or_early = 0
    for idx, item in enumerate(cue_list):
        if not isinstance(item, dict):
            continue
        if "time_sec" in item:
            t_exp = float(item["time_sec"])
            frame_exp = int(round(t_exp * fps))
        elif "start_sec" in item:
            t_exp = float(item["start_sec"])
            frame_exp = int(round(t_exp * fps))
        elif "frame" in item:
            frame_exp = int(item["frame"])
            t_exp = frame_exp / fps
        else:
            continue

        action = str(item.get("action") or item.get("label") or item.get("line") or f"Cue {idx + 1}")
        take_file = item.get("take_wav")
        if take_file and Path(take_file).is_file():
            take_samples = decode_audio_mono(take_file, rate=rate)
            hit_sec = float(item.get("hit_sec", 0.0))
            lag, corr = _cross_correlate_offset(
                samples,
                take_samples,
                int(round(t_exp * rate)),
                int(round(hit_sec * rate)),
                int(round(search_sec * rate)),
            )
            offset_ms = round((lag / rate) * 1000.0, 2)
            detected_sec = round(t_exp + lag / rate, 4)
            matched = corr >= 0.25
            status = (
                "quiet"
                if not matched
                else ("on_time" if abs(offset_ms) <= tolerance_ms else ("late" if offset_ms > 0 else "early"))
            )
            if status in ("late", "early"):
                late_or_early += 1
            results.append(
                {
                    "frame": frame_exp,
                    "action": action,
                    "expected_sec": round(t_exp, 4),
                    "detected_sec": detected_sec,
                    "offset_ms": offset_ms,
                    "offset_frames": round((offset_ms / 1000.0) * fps, 2),
                    "correlation": corr,
                    "method": "cross_correlation",
                    "status": status,
                }
            )
            continue

        # Onset-flux local transient search around t_exp +- search_sec.
        c_bin = int(round(t_exp * 200.0))
        rad = max(1, int(round(search_sec * 200.0)))
        lo = max(0, c_bin - rad)
        hi = min(len(flux) - 1, c_bin + rad)
        if lo > hi or not flux:
            results.append(
                {
                    "frame": frame_exp,
                    "action": action,
                    "expected_sec": round(t_exp, 4),
                    "detected_sec": None,
                    "offset_ms": None,
                    "offset_frames": None,
                    "onset_snr_db": 0.0,
                    "method": "onset_flux",
                    "status": "out_of_range",
                }
            )
            continue

        best_bin = max(range(lo, hi + 1), key=lambda b: flux[b])
        peak_flux = flux[best_bin]
        snr_db = round(20.0 * math.log10(max(peak_flux, 1e-8) / noise_floor), 2)
        if peak_flux < noise_floor * 1.4:
            status = "quiet"
            offset_ms = None
            detected_sec = None
            offset_frames = None
        else:
            detected_sec = round(best_bin / 200.0, 4)
            offset_ms = round((detected_sec - t_exp) * 1000.0, 2)
            offset_frames = round((offset_ms / 1000.0) * fps, 2)
            status = "on_time" if abs(offset_ms) <= tolerance_ms else ("late" if offset_ms > 0 else "early")
            if status in ("late", "early"):
                late_or_early += 1

        results.append(
            {
                "frame": frame_exp,
                "action": action,
                "expected_sec": round(t_exp, 4),
                "detected_sec": detected_sec,
                "offset_ms": offset_ms,
                "offset_frames": offset_frames,
                "onset_snr_db": snr_db,
                "method": "onset_flux",
                "status": status,
            }
        )

    on_time = sum(1 for r in results if r["status"] == "on_time")
    return {
        "ok": late_or_early == 0,
        "media": str(Path(media_path).resolve()),
        "fps": fps,
        "tolerance_ms": tolerance_ms,
        "cue_count": len(results),
        "on_time_count": on_time,
        "misaligned_count": late_or_early,
        "cues": results,
    }


# Phones and social feeds play video at about -14 LUFS. Below this, a phone speaker loses the quiet half.
QUIET_LUFS = -22.0
LOUD_LUFS = -9.0


def measure_loudness(media_path: str | Path) -> dict[str, Any] | None:
    """Measure how loud a file sounds as a whole (EBU R128); None when it has no sound track."""
    proc = subprocess.run(
        [_require_tool("ffmpeg"), "-hide_banner", "-nostats", "-i", str(media_path)]
        + ["-map", "0:a:0?", "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True,
        text=True,
    )
    lufs = re.findall(r"\bI:\s*(-?[\d.]+|-inf)\s*LUFS", proc.stderr)
    if not lufs:
        return None
    peak = re.findall(r"\bPeak:\s*(-?[\d.]+|-inf)\s*dBFS", proc.stderr)
    integrated = max(-70.0, float(lufs[-1]))
    return {
        "integrated_lufs": round(integrated, 1),
        "true_peak_db": round(max(-120.0, float(peak[-1])), 1) if peak else None,
        "silent": integrated <= -69.0,
    }


def _loudness_warning(loudness: dict[str, Any] | None) -> str | None:
    if loudness is None:
        return None
    lufs = loudness["integrated_lufs"]
    if loudness["silent"]:
        return "The sound track is silent. Remove it, or check that the sound was mixed in."
    if lufs < QUIET_LUFS:
        return (
            f"The sound is very quiet ({lufs:g} LUFS; posts are usually near -14). On a phone most of it is lost: "
            "raise the whole mix, then listen again."
        )
    if lufs > LOUD_LUFS:
        return f"The sound is very loud ({lufs:g} LUFS; posts are usually near -14). Players will turn it down."
    return None


def video_qa(
    video_path: str | Path,
    *,
    tail: float = 1.2,
    window: float = 1.4,
    threshold: int = 16,
    cues_path: str | Path | None = None,
    plan_path: str | Path | None = None,
    fps: float | None = None,
    require_bt709: bool = False,
    color_only: bool = False,
) -> dict[str, Any]:
    """Run unified temporal/color/flash/cadence/sync QA on an exported video master."""
    color = check_color_headers(video_path, require_bt709=require_bt709)
    if color_only:
        return {
            "ok": color["ok"],
            "mode": "color_only",
            "color": color,
        }

    eff_fps = float(fps) if fps and fps > 0 else float(color["fps"] or 60.0)
    tempo = analyze_tempo(video_path, tail=tail, window=window, threshold=threshold)
    signal = analyze_flash_and_cadence(video_path)

    loudness = measure_loudness(video_path)

    audio_sync: dict[str, Any] | None = None
    if cues_path is not None:
        audio_sync = verify_audio_sync(video_path, cues_path, fps=eff_fps)

    script_summary: dict[str, Any] | None = None
    if plan_path is not None:
        plan = load_edit_plan(plan_path, fps=eff_fps)
        script_summary = {
            k: plan[k]
            for k in (
                "source_kind",
                "total_sec",
                "cue_count",
                "spoken_lines",
                "total_words",
                "median_wpm",
                "max_wpm",
                "carry_coverage",
                "fast_reads",
                "long_gaps",
            )
        }

    errors: list[str] = []
    warnings: list[str] = list(color.get("warnings", []))

    if not color["ok"]:
        errors.extend(color.get("mismatches", []) or ["Colorimetry failed Rec.709 verification."])
    if signal["flash_windows"]:
        errors.append(
            f"Photosensitive flash risk detected in {len(signal['flash_windows'])} window(s): "
            f"{signal['flash_windows'][0]['start_sec']}s-{signal['flash_windows'][0]['end_sec']}s"
        )
    if signal["cadence_windows"]:
        warnings.append(
            f"Repeated-frame pulldown detected in {len(signal['cadence_windows'])} window(s); check animation cadence."
        )
    if loudness_warning := _loudness_warning(loudness):
        warnings.append(loudness_warning)
    if audio_sync is not None and not audio_sync["ok"]:
        errors.append(
            f"{audio_sync['misaligned_count']} audio cue(s) landed outside +/-{audio_sync['tolerance_ms']}ms."
        )

    # Compact tempo summary (keep full samples out unless caller invokes analyze_tempo directly).
    tempo_brief = {k: v for k, v in tempo.items() if k != "samples"}

    return {
        "ok": len(errors) == 0,
        "path": color["path"],
        "errors": errors,
        "warnings": warnings,
        "color": color,
        "tempo": tempo_brief,
        "flash": {
            "ok": signal["ok"],
            "frames_scanned": signal["frames_scanned"],
            "flash_windows": signal["flash_windows"],
        },
        "cadence": {
            "cadence_windows": signal["cadence_windows"],
        },
        "loudness": loudness,
        "audio_sync": audio_sync,
        "script_summary": script_summary,
    }
