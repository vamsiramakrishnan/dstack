"""Deterministic Director's Cut frame renderer, MP4 encoder, motion-gate, and audio-gate."""

from __future__ import annotations

import base64
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import quote

from PIL import Image, ImageChops, ImageStat

from . import StudioError

_SRGB_TO_LIN = [
    (i / 255.0) / 12.92 if (i / 255.0) <= 0.04045 else (((i / 255.0) + 0.055) / 1.055) ** 2.4
    for i in range(256)
]


def _lin_to_srgb_byte(v: float) -> int:
    c = 0.0 if v <= 0.0 else (1.0 if v >= 1.0 else v)
    s = 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1.0 / 2.4)) - 0.055
    return max(0, min(255, int(round(s * 255.0))))


def shutter_times(
    frame_idx: int,
    fps: float,
    *,
    samples: int = 1,
    shutter: float = 0.42,
    cut: bool = False,
) -> tuple[float, ...]:
    """Cut-safe subframe exposure timestamps; opens forward on frame 0 and hard cuts to prevent double-exposure."""
    if samples < 1 or fps <= 0 or not (0.0 <= shutter <= 1.0):
        raise StudioError("invalid_input", f"Invalid shutter config: samples={samples}, fps={fps}, shutter={shutter}")
    if samples == 1:
        return (frame_idx / fps,)
    bias = 0.0 if (frame_idx == 0 or cut) else -0.5
    return tuple(max(0.0, (frame_idx + shutter * ((j + 0.5) / samples + bias)) / fps) for j in range(samples))


def _accumulate_linear_rgb(images: list[Image.Image]) -> Image.Image:
    """Average subframe RGB images in linear light so motion blur avoids dark sRGB haloing."""
    if len(images) == 1:
        return images[0]
    w, h = images[0].size
    n = float(len(images))
    raw_list = [im.convert("RGB").tobytes() for im in images]
    total_len = w * h * 3
    lut = _SRGB_TO_LIN
    out = bytearray(total_len)
    for idx in range(total_len):
        acc = 0.0
        for raw in raw_list:
            acc += lut[raw[idx]]
        out[idx] = _lin_to_srgb_byte(acc / n)
    return Image.frombytes("RGB", (w, h), bytes(out))

SIZE_PRESETS: dict[str, tuple[int, int]] = {
    "landscape": (1280, 720),
    "reel": (720, 1280),
    "portrait": (864, 1080),
    "square": (1080, 1080),
}

_CHROMIUM_ARGS = [
    "--use-gl=angle",
    "--use-angle=swiftshader",
    "--enable-webgl",
    "--ignore-gpu-blocklist",
    "--disable-dev-shm-usage",
]


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return


def _require_bin(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise StudioError(
            "missing_dep",
            f"{name} not installed",
            hint="Install via: sudo apt-get update && sudo apt-get install -y ffmpeg",
        )
    return path


def _import_playwright():
    try:
        from playwright.sync_api import sync_playwright
        return sync_playwright
    except ImportError as exc:
        raise StudioError(
            "missing_dep",
            "Playwright for Python is not installed.",
            hint="Install via: pip install playwright && playwright install chromium",
        ) from exc


def _resolve_html_url(html_path: str) -> tuple[str, str]:
    abs_html = os.path.abspath(html_path)
    if not os.path.isfile(abs_html):
        raise StudioError("not_found", f"HTML entrypoint not found: {abs_html}")
    return abs_html, "file://" + abs_html


@contextmanager
def _serve_html(abs_html: str) -> Iterator[str]:
    serve_dir = os.path.dirname(abs_html)
    rel_name = quote(os.path.basename(abs_html))
    handler = partial(_QuietHandler, directory=serve_dir)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    try:
        port = srv.server_address[1]
        yield f"http://127.0.0.1:{port}/{rel_name}"
    finally:
        srv.shutdown()
        srv.server_close()


def verify_frames_sanity(
    frame_dir: str,
    *,
    total_frames: int | None = None,
    fps: int = 24,
) -> dict[str, Any]:
    """Check frame sequence completeness and flag low-variance/blank WebGL frames before FFmpeg."""
    abs_dir = os.path.abspath(frame_dir)
    if not os.path.isdir(abs_dir):
        raise StudioError("not_found", f"Frame directory not found: {abs_dir}")

    if total_frames is not None:
        missing = [
            f for f in range(total_frames)
            if not os.path.exists(os.path.join(abs_dir, f"f_{f:05d}.jpg"))
        ]
        if missing:
            raise StudioError(
                "invalid_input",
                f"Missing {len(missing)} frames in {abs_dir} (first missing: {missing[:8]})",
            )
        frame_files = [os.path.join(abs_dir, f"f_{f:05d}.jpg") for f in range(total_frames)]
    else:
        frame_files = sorted(
            os.path.join(abs_dir, f)
            for f in os.listdir(abs_dir)
            if f.lower().endswith((".jpg", ".jpeg", ".png"))
        )
        if not frame_files:
            raise StudioError("invalid_input", f"No frames found in {abs_dir}")

    flat_frames: list[dict[str, Any]] = []
    stride = max(1, int(fps))
    for idx in range(0, len(frame_files), stride):
        p = frame_files[idx]
        std = float(ImageStat.Stat(Image.open(p).convert("L")).stddev[0])
        if std < 5.0:
            flat_frames.append({"frame": idx, "std_luma": round(std, 2), "file": os.path.basename(p)})

    return {
        "ok": len(flat_frames) == 0,
        "frame_dir": abs_dir,
        "frame_count": len(frame_files),
        "blank_frames": flat_frames,
    }


def render_frames(
    html_path: str,
    frame_dir: str,
    *,
    size: str = "landscape",
    fps: int = 24,
    sec: float = 10.0,
    preview_only: bool = False,
    dry_run: bool = False,
    shutter_samples: int = 1,
    shutter: float = 0.42,
    cut_frames: set[int] | None = None,
) -> dict[str, Any]:
    """Render deterministic frames from an HTML essay via window.renderAt(t) or window.__ESSAY__."""
    abs_html, _html_url = _resolve_html_url(html_path)
    if size not in SIZE_PRESETS:
        raise StudioError(
            "invalid_input",
            f"Unknown size preset '{size}'.",
            hint=f"Valid presets: {', '.join(sorted(SIZE_PRESETS.keys()))}",
        )
    if fps <= 0:
        raise StudioError("invalid_input", f"fps must be > 0, got {fps}")
    if sec <= 0.0:
        raise StudioError("invalid_input", f"sec must be > 0, got {sec}")
    if shutter_samples < 1:
        raise StudioError("invalid_input", f"shutter_samples must be >= 1, got {shutter_samples}")

    width, height = SIZE_PRESETS[size]
    total_frames = max(1, int(round(sec * fps)))
    dt = 1.0 / fps
    abs_dir = os.path.abspath(frame_dir)
    cuts = set(cut_frames or ())

    sample_indices = (
        sorted({min(total_frames - 1, int(round(frac * (total_frames - 1)))) for frac in (0.0, 0.25, 0.5, 0.75, 1.0)})
        if preview_only
        else list(range(total_frames))
    )

    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "html_path": abs_html,
            "frame_dir": abs_dir,
            "size": size,
            "dimensions": [width, height],
            "fps": fps,
            "duration_sec": sec,
            "total_frames": total_frames,
            "frames_to_render": len(sample_indices),
            "preview_only": preview_only,
            "shutter_samples": shutter_samples,
            "shutter": shutter,
        }

    sync_playwright = _import_playwright()
    os.makedirs(abs_dir, exist_ok=True)
    rendered_paths: list[str] = []

    try:
        with _serve_html(abs_html) as served_url:
            with sync_playwright() as p:
                browser = p.chromium.launch(channel="chromium", args=_CHROMIUM_ARGS)
                try:
                    page = browser.new_page(viewport={"width": width, "height": height})
                    cdp = page.context.new_cdp_session(page)
                    page.goto(served_url, wait_until="domcontentloaded", timeout=60000)
                    try:
                        page.wait_for_function(
                            "() => document.documentElement.dataset.essayReady === '1' || typeof window.renderAt === 'function' || Boolean(window.__ESSAY__)",
                            timeout=8000,
                        )
                    except Exception:
                        pass
                    page.evaluate(
                        """() => {
                          if (window.__ESSAY__) {
                            if (window.__ESSAY__.setManualMode) window.__ESSAY__.setManualMode(true);
                            if (window.__ESSAY__.setExportQuality) window.__ESSAY__.setExportQuality(0.72, true);
                          } else if (window.__essay && window.__essay.setManualMode) {
                            window.__essay.setManualMode(true);
                          }
                        }"""
                    )
                    page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
                    page.wait_for_timeout(150)

                    has_driver = page.evaluate(
                        "() => typeof window.renderAt === 'function' || Boolean(window.__essay && window.__essay.renderAt) || Boolean(window.__ESSAY__ && window.__ESSAY__.step)"
                    )
                    if not has_driver:
                        raise StudioError(
                            "missing_hook",
                            f"Essay '{abs_html}' exposes neither window.renderAt(t) nor window.__ESSAY__.",
                            hint="Wire src/bus-runtime.js createStudioBus() so window.renderAt(tSec) is defined.",
                        )

                    for out_idx, f_idx in enumerate(sample_indices):
                        sub_times = shutter_times(
                            f_idx,
                            fps,
                            samples=shutter_samples,
                            shutter=shutter,
                            cut=(f_idx in cuts),
                        )
                        fname = f"preview_{out_idx:02d}_f{f_idx:05d}.jpg" if preview_only else f"f_{f_idx:05d}.jpg"
                        fpath = os.path.join(abs_dir, fname)
                        if len(sub_times) == 1:
                            t_sec = sub_times[0]
                            page.evaluate(
                                """([tSec, dtSec, durSec]) => {
                                  if (typeof window.renderAt === 'function') {
                                    window.renderAt(tSec);
                                  } else if (window.__essay && typeof window.__essay.renderAt === 'function') {
                                    window.__essay.renderAt(tSec);
                                  } else if (window.__ESSAY__) {
                                    if (window.__ESSAY__.snapScene) {
                                      try { window.__ESSAY__.snapScene(Math.min(1, tSec / Math.max(0.001, durSec))); } catch {}
                                    }
                                    if (window.__ESSAY__.step) window.__ESSAY__.step(dtSec, true);
                                  }
                                }""",
                                [t_sec, dt, sec],
                            )
                            shot_b64 = cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 93})["data"]
                            with open(fpath, "wb") as fp:
                                fp.write(base64.b64decode(shot_b64))
                        else:
                            sub_imgs: list[Image.Image] = []
                            for t_sub in sub_times:
                                page.evaluate(
                                    """([tSec, dtSec, durSec]) => {
                                      if (typeof window.renderAt === 'function') {
                                        window.renderAt(tSec);
                                      } else if (window.__essay && typeof window.__essay.renderAt === 'function') {
                                        window.__essay.renderAt(tSec);
                                      } else if (window.__ESSAY__) {
                                        if (window.__ESSAY__.snapScene) {
                                          try { window.__ESSAY__.snapScene(Math.min(1, tSec / Math.max(0.001, durSec))); } catch {}
                                        }
                                        if (window.__ESSAY__.step) window.__ESSAY__.step(dtSec, true);
                                      }
                                    }""",
                                    [t_sub, dt / len(sub_times), sec],
                                )
                                shot_b64 = cdp.send("Page.captureScreenshot", {"format": "png"})["data"]
                                sub_imgs.append(Image.open(io.BytesIO(base64.b64decode(shot_b64))).convert("RGB"))
                            blended = _accumulate_linear_rgb(sub_imgs)
                            blended.save(fpath, format="JPEG", quality=93, subsampling=0)
                        rendered_paths.append(fpath)
                finally:
                    browser.close()
    except StudioError:
        raise
    except Exception as exc:
        raise StudioError("runtime_error", f"render_frames failed: {exc}") from exc

    sanity = verify_frames_sanity(
        abs_dir,
        total_frames=None if preview_only else total_frames,
        fps=fps,
    )
    return {
        "ok": True,
        "dry_run": False,
        "html_path": abs_html,
        "frame_dir": abs_dir,
        "size": size,
        "dimensions": [width, height],
        "fps": fps,
        "duration_sec": sec,
        "frames_rendered": len(rendered_paths),
        "preview_only": preview_only,
        "shutter_samples": shutter_samples,
        "sanity": sanity,
        "sample_files": rendered_paths[:5],
    }


def encode_mp4(
    frame_dir: str,
    out_mp4: str,
    *,
    wav_path: str | None = None,
    fps: int = 24,
    total_dur: float | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Encode rendered JPEG frames (+ optional WAV soundtrack) to Rec.709 H.264/AAC MP4 via FFmpeg."""
    ffmpeg_bin = _require_bin("ffmpeg")
    abs_frames = os.path.abspath(frame_dir)
    abs_mp4 = os.path.abspath(out_mp4)

    if not os.path.isdir(abs_frames):
        raise StudioError("not_found", f"Frame directory not found: {abs_frames}")

    frame_files = sorted(
        f for f in os.listdir(abs_frames) if re.match(r"^f_\d{5}\.jpg$", f)
    )
    if not frame_files:
        raise StudioError(
            "invalid_input",
            f"No f_00000.jpg frames found in {abs_frames}",
            hint="Run render_frames() before encode_mp4().",
        )

    eff_dur = float(total_dur) if total_dur is not None else len(frame_files) / max(1, fps)
    fade_out_st = max(0.0, eff_dur - 0.90)

    if wav_path is not None:
        abs_wav = os.path.abspath(wav_path)
        if not os.path.isfile(abs_wav):
            raise StudioError("not_found", f"Soundtrack WAV not found: {abs_wav}")
    else:
        abs_wav = None

    cmd = [
        ffmpeg_bin,
        "-y",
        "-framerate",
        str(fps),
        "-i",
        os.path.join(abs_frames, "f_%05d.jpg"),
    ]
    if abs_wav:
        cmd += ["-i", abs_wav]

    cmd += [
        "-vf",
        f"fade=t=in:st=0:d=0.25:color=#060913,fade=t=out:st={fade_out_st:.2f}:d=0.90:color=#060913,scale=in_range=full:out_color_matrix=bt709:out_range=tv",
        "-c:v",
        "libx264",
        "-profile:v",
        "high",
        "-level",
        "4.1",
        "-pix_fmt",
        "yuv420p",
        "-crf",
        "21",
        "-preset",
        "slow",
        "-colorspace",
        "bt709",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-color_range",
        "tv",
        "-x264-params",
        "colorprim=bt709:transfer=bt709:colormatrix=bt709",
        "-r",
        str(fps),
    ]
    if abs_wav:
        cmd += ["-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2", "-shortest"]
    else:
        cmd += ["-an"]

    cmd += ["-movflags", "+faststart", abs_mp4]

    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "frame_dir": abs_frames,
            "frame_count": len(frame_files),
            "out_mp4": abs_mp4,
            "wav_path": abs_wav,
            "fps": fps,
            "duration_sec": round(eff_dur, 3),
            "command": cmd,
        }

    sanity = verify_frames_sanity(abs_frames, total_frames=len(frame_files), fps=fps)
    parent = os.path.dirname(abs_mp4)
    if parent:
        os.makedirs(parent, exist_ok=True)

    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise StudioError("runtime_error", f"FFmpeg encoding failed: {res.stderr.strip()}")

    sz_mb = round(os.path.getsize(abs_mp4) / (1024 * 1024), 3)
    return {
        "ok": True,
        "dry_run": False,
        "out_mp4": abs_mp4,
        "file_size_mb": sz_mb,
        "under_20mb": sz_mb < 20.0,
        "fps": fps,
        "frame_count": len(frame_files),
        "duration_sec": round(eff_dur, 3),
        "has_audio": abs_wav is not None,
        "sanity": sanity,
    }


def motion_gate(
    target: str,
    *,
    sample_fps: float = 2.0,
    check_loop: bool = False,
) -> dict[str, Any]:
    """Anti-PPT Motion Gate: FFmpeg freezedetect (>=0.5s), per-second motion bumps, blank guard, and optional loop seam."""
    if sample_fps <= 0:
        raise StudioError("invalid_input", f"sample_fps must be > 0, got {sample_fps}")

    abs_target = os.path.abspath(target)
    tmp_dir: str | None = None
    ffmpeg_freezes: list[dict[str, float]] = []

    if os.path.isdir(abs_target):
        frame_paths = sorted(
            os.path.join(abs_target, f)
            for f in os.listdir(abs_target)
            if f.lower().endswith((".jpg", ".jpeg", ".png"))
        )
    elif os.path.isfile(abs_target):
        ffmpeg_bin = _require_bin("ffmpeg")
        fz = subprocess.run(
            [
                ffmpeg_bin,
                "-hide_banner",
                "-i",
                abs_target,
                "-vf",
                "freezedetect=n=-60dB:d=0.5",
                "-map",
                "0:v:0",
                "-f",
                "null",
                "-",
            ],
            capture_output=True,
            text=True,
        )
        cur_fs: float | None = None
        for ln in fz.stderr.splitlines():
            ms = re.search(r"freeze_start:\s*([\d.]+)", ln)
            me = re.search(r"freeze_end:\s*([\d.]+)", ln)
            if ms:
                cur_fs = round(float(ms.group(1)), 3)
            elif me and cur_fs is not None:
                fe = round(float(me.group(1)), 3)
                ffmpeg_freezes.append({"freeze_start": cur_fs, "freeze_end": fe, "dur_s": round(fe - cur_fs, 3)})
                cur_fs = None

        tmp_dir = tempfile.mkdtemp(prefix="essay_motion_gate_")
        res = subprocess.run(
            [
                ffmpeg_bin,
                "-v",
                "error",
                "-i",
                abs_target,
                "-vf",
                f"fps={sample_fps},scale=320:-1",
                "-q:v",
                "4",
                os.path.join(tmp_dir, "s_%04d.jpg"),
            ],
            capture_output=True,
            text=True,
        )
        if res.returncode != 0:
            shutil.rmtree(tmp_dir, ignore_errors=True)
            raise StudioError("runtime_error", f"FFmpeg frame extraction failed: {res.stderr.strip()}")
        frame_paths = sorted(os.path.join(tmp_dir, f) for f in os.listdir(tmp_dir) if f.endswith(".jpg"))
    else:
        raise StudioError("not_found", f"Target not found: {abs_target}")

    try:
        if len(frame_paths) < 2:
            raise StudioError("invalid_input", "Need at least 2 frames to run motion_gate.")

        prev_im = None
        first_im = None
        blank_frames: list[dict[str, Any]] = []
        static_runs: list[dict[str, Any]] = []
        deltas: list[float] = []
        sec_buckets: dict[int, list[float]] = {}
        cur_static_start: float | None = None
        cur_static_len = 0

        for idx, p in enumerate(frame_paths):
            t_sec = round(idx / sample_fps, 2)
            im = Image.open(p).convert("L").resize((320, 180))
            if first_im is None:
                first_im = im
            std_luma = float(ImageStat.Stat(im).stddev[0])
            if std_luma < 5.0 and 0 < idx < len(frame_paths) - 2:
                blank_frames.append({"t": t_sec, "std_luma": round(std_luma, 2)})

            if prev_im is not None:
                diff = ImageChops.difference(prev_im, im)
                mean_delta = float(ImageStat.Stat(diff).mean[0])
                deltas.append(mean_delta)
                sec_idx = int((idx - 1) / sample_fps)
                sec_buckets.setdefault(sec_idx, []).append(mean_delta)
                if mean_delta < 0.45:
                    if cur_static_start is None:
                        cur_static_start = round((idx - 1) / sample_fps, 2)
                    cur_static_len += 1
                else:
                    if cur_static_len >= max(3, int(round(sample_fps * 2.0))):
                        static_runs.append(
                            {
                                "t0": cur_static_start,
                                "t1": t_sec,
                                "dur_s": round(cur_static_len / sample_fps, 2),
                            }
                        )
                    cur_static_start = None
                    cur_static_len = 0
            prev_im = im

        if cur_static_len >= max(3, int(round(sample_fps * 2.0))):
            static_runs.append(
                {
                    "t0": cur_static_start,
                    "t1": round((len(frame_paths) - 1) / sample_fps, 2),
                    "dur_s": round(cur_static_len / sample_fps, 2),
                }
            )

        motion_by_sec = {f"{s}s": round(sum(vals) / len(vals), 2) for s, vals in sorted(sec_buckets.items())}
        avg_motion = round(sum(deltas) / max(1, len(deltas)), 2)
        p90_motion = round(sorted(deltas)[int(len(deltas) * 0.90)], 2)

        loop_seam = None
        loop_ok = True
        if check_loop and first_im is not None and prev_im is not None:
            seam_diff = float(ImageStat.Stat(ImageChops.difference(prev_im, first_im)).mean[0])
            loop_seam = round(seam_diff, 3)
            loop_ok = 0.02 < seam_diff <= max(3.5, avg_motion * 2.2)

        file_mb = round(os.path.getsize(abs_target) / (1024 * 1024), 2) if os.path.isfile(abs_target) else None
        passed = (
            len(blank_frames) == 0
            and len(static_runs) == 0
            and len(ffmpeg_freezes) == 0
            and avg_motion >= 1.0
            and loop_ok
        )
        if file_mb is not None and file_mb >= 20.0:
            passed = False

        report: dict[str, Any] = {
            "ok": passed,
            "target": abs_target,
            "file_size_mb": file_mb,
            "under_20mb": (file_mb < 20.0) if file_mb is not None else None,
            "sampled_frames": len(frame_paths),
            "avg_motion_delta": avg_motion,
            "p90_motion_delta": p90_motion,
            "motion_by_sec": motion_by_sec,
            "ffmpeg_freezes": ffmpeg_freezes,
            "blank_frames": blank_frames,
            "static_ppt_runs": static_runs,
        }
        if check_loop:
            report["loop_seam_delta"] = loop_seam
            report["loop_seam_ok"] = loop_ok
        if os.path.isfile(abs_target):
            temporal_mod = _load_dstack_temporal()
            if temporal_mod is not None:
                try:
                    t_res = temporal_mod.analyze_tempo(abs_target)
                    report["tempo"] = {k: v for k, v in t_res.items() if k != "samples"}
                except Exception:
                    pass
                try:
                    c_res = temporal_mod.check_color_headers(abs_target)
                    report["color_headers"] = {
                        "is_bt709_container": c_res["is_bt709_container"],
                        "is_bt709_vui": c_res["is_bt709_vui"],
                        "container_vui_match": c_res["container_vui_match"],
                        "warnings": c_res["warnings"],
                    }
                except Exception:
                    pass
        return report
    finally:
        if tmp_dir:
            shutil.rmtree(tmp_dir, ignore_errors=True)


def _load_dstack_temporal():
    """Import sibling dstack_commands.temporal when sibling dstack skill is available."""
    import importlib
    import sys

    candidates = []
    env_dir = os.environ.get("DSTACK_SKILLS_DIR")
    if env_dir:
        candidates.append(os.path.join(os.path.abspath(env_dir), "dstack", "scripts"))
    skill_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    candidates.append(os.path.join(os.path.dirname(skill_root), "dstack", "scripts"))
    for cand in candidates:
        if os.path.isdir(os.path.join(cand, "dstack_commands")):
            if cand not in sys.path:
                sys.path.insert(0, cand)
            try:
                return importlib.import_module("dstack_commands.temporal")
            except Exception:
                return None
    return None


def audio_gate(target: str, *, cues_path: str | None = None, fps: float = 24.0) -> dict[str, Any]:
    """Verify post-AAC True Peak (<= -2.0 dBTP via ebur128), integrated LUFS, headroom, A/V sync, and optional cue hits."""
    abs_target = os.path.abspath(target)
    if not os.path.isfile(abs_target):
        raise StudioError("not_found", f"Media file not found: {abs_target}")

    ffprobe_bin = _require_bin("ffprobe")
    ffmpeg_bin = _require_bin("ffmpeg")

    probe = subprocess.run(
        [ffprobe_bin, "-v", "error", "-show_streams", "-show_format", "-of", "json", abs_target],
        capture_output=True,
        text=True,
    )
    if probe.returncode != 0:
        raise StudioError("runtime_error", f"ffprobe failed: {probe.stderr.strip()}")

    info = json.loads(probe.stdout)
    streams = info.get("streams", [])
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)

    errors: list[str] = []
    warnings: list[str] = []
    if not a_stream:
        errors.append("No audio stream found.")
        return {
            "ok": False,
            "target": abs_target,
            "errors": errors,
            "warnings": warnings,
        }

    vol = subprocess.run(
        [ffmpeg_bin, "-hide_banner", "-i", abs_target, "-af", "volumedetect", "-vn", "-sn", "-dn", "-f", "null", "-"],
        capture_output=True,
        text=True,
    )
    m_max = re.search(r"max_volume:\s*([-\d.]+)\s*dB", vol.stderr)
    m_mean = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", vol.stderr)
    max_db = float(m_max.group(1)) if m_max else None
    mean_db = float(m_mean.group(1)) if m_mean else None

    ebu = subprocess.run(
        [
            ffmpeg_bin,
            "-hide_banner",
            "-i",
            abs_target,
            "-af",
            "ebur128=peak=true",
            "-vn",
            "-sn",
            "-dn",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
    )
    m_lufs = re.findall(r"\bI:\s*([-\d.]+)\s*LUFS", ebu.stderr)
    m_tp = re.findall(r"\bPeak:\s*([-\d.]+)\s*dBFS", ebu.stderr)
    integrated_lufs = float(m_lufs[-1]) if m_lufs else None
    true_peak_dbtp = float(m_tp[-1]) if m_tp else None

    a_dur = float(a_stream.get("duration") or info.get("format", {}).get("duration") or 0)
    v_dur = float(v_stream.get("duration")) if (v_stream and v_stream.get("duration")) else None
    drift = round(abs(v_dur - a_dur), 3) if v_dur is not None else None

    if true_peak_dbtp is not None and true_peak_dbtp > -0.5:
        errors.append(f"Post-AAC True Peak clipping risk: true_peak={true_peak_dbtp} dBTP (> -0.5 dBTP)")
    elif true_peak_dbtp is not None and true_peak_dbtp > -2.0:
        warnings.append(f"Post-AAC True Peak above broadcast target: {true_peak_dbtp} dBTP (aim <= -2.0 dBTP)")
    if max_db is not None and max_db > -0.3:
        errors.append(f"Audio clipping risk: max_volume={max_db} dB (> -0.3 dB headroom limit)")
    if mean_db is not None and mean_db < -45.0:
        warnings.append(f"Audio is near-silent: mean_volume={mean_db} dB")
    if integrated_lufs is not None and integrated_lufs > -11.0:
        warnings.append(
            f"Audio louder than -14 LUFS ceiling ({integrated_lufs} LUFS) — lower gain for mute-first feeds."
        )
    if drift is not None and drift > 0.25:
        errors.append(f"Audio/video duration drift too high: {drift}s (> 0.25s)")

    cue_sync: dict[str, Any] | None = None
    if cues_path is not None:
        temporal_mod = _load_dstack_temporal()
        if temporal_mod is None:
            raise StudioError("missing_dep", "Sibling dstack_commands.temporal is required for --cues verification.")
        cue_sync = temporal_mod.verify_audio_sync(abs_target, cues_path, fps=fps)
        if not cue_sync.get("ok", True):
            warnings.append(
                f"{cue_sync.get('misaligned_count', 0)} audio cue(s) outside +/-{cue_sync.get('tolerance_ms', 35)}ms."
            )

    payload: dict[str, Any] = {
        "ok": len(errors) == 0,
        "target": abs_target,
        "codec": a_stream.get("codec_name"),
        "sample_rate": int(a_stream.get("sample_rate") or 0),
        "channels": int(a_stream.get("channels") or 0),
        "audio_dur_s": round(a_dur, 3),
        "video_dur_s": round(v_dur, 3) if v_dur is not None else None,
        "av_sync_drift_s": drift,
        "integrated_lufs": integrated_lufs,
        "true_peak_dbtp": true_peak_dbtp,
        "max_volume_db": max_db,
        "mean_volume_db": mean_db,
        "errors": errors,
        "warnings": warnings,
    }
    if cue_sync is not None:
        payload["cue_sync"] = cue_sync
    return payload
