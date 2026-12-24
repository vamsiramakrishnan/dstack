#!/usr/bin/env python3
"""
dstack_media.py — First-Class World Media & PBR Pipeline for /dstack.

Follows dstack's offline-by-default / explicit-live backend contract:
- `--backend local` (default): Zero network calls and zero `google.genai` imports.
  Synthesizes deterministic procedural craft swatches & smoothstep-blended 360-degree
  cycloramas in Pillow, builds seamless Albedo + Sobel Tangent-Space Normal + Roughness
  PBR maps via sibling `visual_essay_sdk.materials` (with pure-Pillow standalone fallback),
  synthesizes looping harmonic audio stems, records SHA-256 receipts, and emits `media_bundle.js`.
- `--backend gemini`: Explicit 1P Google Developer API generation (`gemini-nano-banana-3`,
  `gemini-omni-1.2-flash` v1beta, `lyria-3-clip-preview` / `lyria-3.5` v1beta), recording
  actual provider, model, token/media usage, byte counts, and SHA-256 digests.
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import math
import mimetypes
import os
import random
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import wave
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlparse, urlunparse

from PIL import Image, ImageDraw, ImageFilter

SKILL_DIR = Path(__file__).resolve().parent.parent


def _resolve_vstudio_sdk_dir() -> Path | None:
    """Portably locate sibling `visual-essay-studio/sdk/python` if installed alongside `dstack`."""
    candidates: list[Path] = []
    env_dir = os.environ.get("DSTACK_SKILLS_DIR")
    if env_dir:
        candidates.append(Path(env_dir) / "visual-essay-studio" / "sdk" / "python")
    candidates.extend(
        [
            SKILL_DIR.parent / "visual-essay-studio" / "sdk" / "python",
            Path.home() / ".gemini" / "config" / "skills" / "visual-essay-studio" / "sdk" / "python",
            Path.home() / ".gemini" / "skills" / "visual-essay-studio" / "sdk" / "python",
        ]
    )
    for candidate in candidates:
        if candidate.is_dir():
            if str(candidate) not in sys.path:
                sys.path.insert(0, str(candidate))
            return candidate
    return None


def _sha256_file(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def _extract_usage(interaction: Any) -> dict[str, Any]:
    usage = getattr(interaction, "usage", None) or getattr(interaction, "usage_metadata", None)
    if usage is None:
        return {}
    if isinstance(usage, dict):
        return {k: v for k, v in usage.items() if isinstance(v, (int, float, str, bool))}
    out: dict[str, Any] = {}
    for attr in ("input_tokens", "output_tokens", "total_tokens", "prompt_token_count", "candidates_token_count"):
        val = getattr(usage, attr, None)
        if isinstance(val, (int, float)):
            out[attr] = val
    return out


def _get_genai_client(timeout_sec: int = 420, api_version: str | None = None):
    from google import genai
    from google.genai import types

    opts: dict[str, Any] = {"timeout": int(timeout_sec * 1000)}
    if api_version:
        opts["api_version"] = api_version
    return genai.Client(http_options=types.HttpOptions(**opts))


# The local backend draws stand-ins so that a layout can be built and tested without an API key.
# Each result says so: a stand-in that passes for finished work is worse than an error.
PLACEHOLDER = {
    "placeholder": True,
    "note": "Drawn offline as a stand-in; it does not show the prompt. Use --backend gemini for a real one.",
}


def _seed_int(tag: str) -> int:
    return int.from_bytes(hashlib.sha256(tag.encode("utf-8")).digest()[:8], "big")


def _palette_from_prompt(name: str, prompt: str) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
    text = f"{name} {prompt}".lower()
    if any(k in text for k in ("brass", "bronze", "gold", "copper")):
        return (192, 154, 82), (142, 108, 48)
    if any(k in text for k in ("wood", "oak", "beech", "ash", "walnut")):
        return (208, 174, 132), (158, 122, 82)
    if any(k in text for k in ("graphite", "charcoal", "iron", "slate", "obsidian")):
        return (66, 70, 78), (42, 46, 54)
    if any(k in text for k in ("sky", "stratosphere", "cloud", "cobalt", "ocean")):
        return (188, 212, 238), (92, 134, 188)
    if any(k in text for k in ("paper", "cotton", "linen", "chalk", "plaster")):
        return (245, 241, 233), (224, 218, 206)
    return (226, 218, 204), (186, 176, 160)


def synthesize_local_image(
    name: str,
    prompt: str,
    out_path: str | Path,
    *,
    size: tuple[int, int] = (512, 512),
    fmt: str = "PNG",
    quality: int = 84,
) -> dict[str, Any]:
    """Deterministically synthesize a tileable tactile swatch or dome offline using Pillow only."""
    out_p = Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    w, h = size
    base_rgb, accent_rgb = _palette_from_prompt(name, prompt)
    rng = random.Random(_seed_int(f"{name}:{prompt}:{w}x{h}"))

    im = Image.new("RGB", (w, h), base_rgb)
    draw = ImageDraw.Draw(im)

    # Periodic directional grain + micro-pitting so Sobel normal extraction yields crisp tactile relief
    periods_x = rng.choice((3, 4, 5))
    periods_y = rng.choice((2, 3, 4))
    phase = rng.uniform(0.0, math.tau)
    px = im.load()
    for y in range(h):
        vy = math.sin(math.tau * periods_y * (y / max(1, h)) + phase)
        grad_y = y / max(1, h - 1)
        for x in range(0, w, 2):
            vx = math.cos(math.tau * periods_x * (x / max(1, w)) - phase * 0.5)
            wave_t = 0.5 + 0.25 * vx + 0.25 * vy
            if w > h:  # equirectangular horizon shading for domes
                wave_t = 0.65 * (1.0 - abs(grad_y - 0.52)) + 0.35 * wave_t
            jitter = rng.randint(-9, 9)
            rgb = tuple(
                max(0, min(255, int(round(base_rgb[c] * (1.0 - 0.32 * wave_t) + accent_rgb[c] * (0.32 * wave_t) + jitter))))
                for c in range(3)
            )
            px[x, y] = rgb
            if x + 1 < w:
                px[x + 1, y] = rgb

    for _ in range(max(48, (w * h) // 2400)):
        cx = rng.randint(0, w - 1)
        cy = rng.randint(0, h - 1)
        rx = rng.randint(3, max(4, w // 32))
        ry = rng.randint(2, max(3, h // 40))
        delta = rng.randint(-16, 16)
        col = tuple(max(0, min(255, base_rgb[c] + delta)) for c in range(3))
        draw.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=col)

    im = im.filter(ImageFilter.GaussianBlur(radius=0.8))
    save_kwargs: dict[str, Any] = {}
    if fmt.upper() in ("JPEG", "WEBP"):
        save_kwargs["quality"] = quality
    im.save(out_p, format=fmt.upper(), **save_kwargs)
    return {
        "ok": True,
        "backend": "local",
        "provider": "local-deterministic",
        "model": "pillow-procedural-v1",
        "path": str(out_p),
        "bytes": out_p.stat().st_size,
        "sha256": _sha256_file(out_p),
    }


def synthesize_local_plate(
    name: str,
    prompt: str,
    out_path: str | Path,
    *,
    size: tuple[int, int] = (384, 512),
) -> dict[str, Any]:
    """Deterministically synthesize a contoured RGBA 2.5D depth-relief cutout offline using Pillow."""
    out_p = Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    w, h = size
    base_rgb, accent_rgb = _palette_from_prompt(name, prompt)
    rng = random.Random(_seed_int(f"plate:{name}:{prompt}:{w}x{h}"))

    color_im = Image.new("RGB", (w, h), base_rgb)
    cdraw = ImageDraw.Draw(color_im)
    for idx in range(36):
        cx = rng.randint(w // 6, (5 * w) // 6)
        cy = rng.randint(h // 6, (5 * h) // 6)
        rx = rng.randint(w // 18, w // 4)
        ry = rng.randint(h // 18, h // 4)
        t = (idx % 5) / 4.0
        tone = tuple(max(0, min(255, int(base_rgb[c] * (1.0 - 0.55 * t) + accent_rgb[c] * (0.55 * t)))) for c in range(3))
        cdraw.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=tone)
    color_im = color_im.filter(ImageFilter.GaussianBlur(radius=1.2))

    alpha_im = Image.new("L", (w, h), 0)
    adraw = ImageDraw.Draw(alpha_im)
    # Sculpt an organic / architectural silhouette inside clean transparent margins
    adraw.rounded_rectangle((int(w * 0.22), int(h * 0.14), int(w * 0.78), int(h * 0.88)), radius=w // 5, fill=255)
    for _ in range(5):
        lx = rng.randint(int(w * 0.24), int(w * 0.76))
        ly = rng.randint(int(h * 0.18), int(h * 0.78))
        lrx = rng.randint(int(w * 0.10), int(w * 0.22))
        lry = rng.randint(int(h * 0.10), int(h * 0.22))
        adraw.ellipse((lx - lrx, ly - lry, lx + lrx, ly + lry), fill=255)
    alpha_im = alpha_im.filter(ImageFilter.GaussianBlur(radius=1.0))

    rgba = color_im.convert("RGBA")
    rgba.putalpha(alpha_im)
    rgba.save(out_p, format="PNG")
    return {
        "ok": True,
        "backend": "local",
        "provider": "local-deterministic",
        "model": "pillow-plate-v1",
        "has_alpha": True,
        "path": str(out_p),
        "bytes": out_p.stat().st_size,
        "sha256": _sha256_file(out_p),
    }


def _ensure_rgba_cutout(img_path: Path, tol: float = 28.0) -> bool:
    """Guarantee a clean transparent border if a returned image arrived fully opaque."""
    with Image.open(img_path) as raw:
        rgba = raw.convert("RGBA")
    w, h = rgba.size
    px = rgba.load()
    # Sample perimeter alpha values; if true transparency is already present, leave untouched.
    border_pts = (
        [(x, 0) for x in range(0, w, max(1, w // 24))]
        + [(x, h - 1) for x in range(0, w, max(1, w // 24))]
        + [(0, y) for y in range(0, h, max(1, h // 24))]
        + [(w - 1, y) for y in range(0, h, max(1, h // 24))]
    )
    if any(px[x, y][3] < 200 for x, y in border_pts):
        return False

    # Estimate uniform backdrop color from outer corners and flood-key from perimeter.
    corners = [px[1, 1][:3], px[w - 2, 1][:3], px[1, h - 2][:3], px[w - 2, h - 2][:3]]
    bg_rgb = tuple(sorted(c[i] for c in corners)[1] for i in range(3))

    def _dist(c0: tuple[int, int, int], c1: tuple[int, int, int]) -> float:
        return math.sqrt((c0[0] - c1[0]) ** 2 + (c0[1] - c1[1]) ** 2 + (c0[2] - c1[2]) ** 2)

    visited = bytearray(w * h)
    stack: list[tuple[int, int]] = [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)]
    while stack:
        x, y = stack.pop()
        if x < 0 or x >= w or y < 0 or y >= h:
            continue
        idx = y * w + x
        if visited[idx]:
            continue
        visited[idx] = 1
        r, g, b, _ = px[x, y]
        d = _dist((r, g, b), bg_rgb)
        if d <= tol:
            px[x, y] = (r, g, b, 0)
            stack.extend(((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)))
        elif d <= tol * 1.45:
            soft = int(round(255.0 * (d - tol) / max(1.0, tol * 0.45)))
            px[x, y] = (r, g, b, max(0, min(255, soft)))
    rgba.save(img_path, format="PNG")
    return True


def _parse_media_entry(
    raw_spec: str | dict[str, Any],
    *,
    default_aspect: str,
    default_size: tuple[int, int] | None,
) -> dict[str, Any]:
    """Normalize a string prompt or structured dict entry in world_media_kit spec."""
    if isinstance(raw_spec, str):
        return {
            "prompt": raw_spec,
            "ref_images": None,
            "aspect_ratio": default_aspect,
            "size": default_size,
            "relief_strength": 2.4,
        }
    sz = raw_spec.get("size")
    norm_size = (int(sz[0]), int(sz[1])) if isinstance(sz, (list, tuple)) and len(sz) == 2 else default_size
    return {
        "prompt": str(raw_spec.get("prompt") or ""),
        "ref_images": raw_spec.get("ref_images"),
        "aspect_ratio": str(raw_spec.get("aspect_ratio") or default_aspect),
        "size": norm_size,
        "relief_strength": float(raw_spec.get("relief_strength") or 2.4),
    }


def _fallback_build_pbr(swatch_files: list[str], pbr_dir: Path, size: int = 256) -> dict[str, Any]:
    """Pure-Pillow Sobel PBR builder used only if sibling `visual_essay_sdk` is not installed."""
    materials: dict[str, Any] = {}
    for sw in swatch_files:
        src = Path(sw)
        stem = src.stem
        im = Image.open(src).convert("RGB").resize((size, size), Image.Resampling.LANCZOS)
        alb_p = pbr_dir / f"{stem}_albedo.webp"
        nrm_p = pbr_dir / f"{stem}_normal.webp"
        rgh_p = pbr_dir / f"{stem}_roughness.webp"
        im.save(alb_p, format="WEBP", quality=78)

        gray = im.convert("L")
        gp = gray.load()
        nrm = Image.new("RGB", (size, size))
        rgh = Image.new("L", (size, size))
        np_px = nrm.load()
        rp_px = rgh.load()
        for y in range(size):
            ym = (y - 1) % size
            yp = (y + 1) % size
            for x in range(size):
                xm = (x - 1) % size
                xp = (x + 1) % size
                dx = (gp[xp, y] - gp[xm, y]) / 255.0 * 2.4
                dy = (gp[x, yp] - gp[x, ym]) / 255.0 * 2.4
                inv_len = 1.0 / math.sqrt(dx * dx + dy * dy + 1.0)
                nx = int(round((-dx * inv_len * 0.5 + 0.5) * 255))
                ny = int(round((-dy * inv_len * 0.5 + 0.5) * 255))
                nz = int(round((inv_len * 0.5 + 0.5) * 255))
                np_px[x, y] = (max(0, min(255, nx)), max(0, min(255, ny)), max(128, min(255, nz)))
                rp_px[x, y] = max(64, min(236, 230 - int(gp[x, y] * 0.45)))
        nrm.save(nrm_p, format="WEBP", quality=78)
        rgh.save(rgh_p, format="WEBP", quality=78)
        materials[stem] = {
            "albedo": str(alb_p),
            "normal": str(nrm_p),
            "roughness": str(rgh_p),
        }
    return {"ok": True, "provider": "pillow-sobel-fallback", "materials": materials}


def _feather_wrap_border(path: Path, border_px: int = 6, *, is_normal: bool = False) -> None:
    """Subtly harmonize opposite perimeter margins in-place while preserving 1:1 spatial alignment."""
    with Image.open(path) as raw:
        mode = raw.mode
        im = raw.convert("RGB" if (is_normal or mode == "RGB") else "L")
    w, h = im.size
    b = max(2, min(border_px, w // 12, h // 12))
    px = im.load()
    is_rgb = im.mode == "RGB"
    for y in range(h):
        for k in range(b):
            t = k / float(b)
            w_mix = 0.5 * (1.0 - t)
            lx, rx = k, w - 1 - k
            if is_rgb:
                cl, cr = px[lx, y], px[rx, y]
                nl = tuple(int(round(cl[c] * (1.0 - w_mix) + cr[c] * w_mix)) for c in range(3))
                nr = tuple(int(round(cr[c] * (1.0 - w_mix) + cl[c] * w_mix)) for c in range(3))
                if is_normal:
                    for x_dst, col in ((lx, nl), (rx, nr)):
                        nx = (col[0] / 127.5) - 1.0
                        ny = (col[1] / 127.5) - 1.0
                        nz = max(0.05, (col[2] / 127.5) - 1.0)
                        inv = 1.0 / math.sqrt(nx * nx + ny * ny + nz * nz)
                        px[x_dst, y] = (
                            max(0, min(255, round((nx * inv * 0.5 + 0.5) * 255))),
                            max(0, min(255, round((ny * inv * 0.5 + 0.5) * 255))),
                            max(128, min(255, round((nz * inv * 0.5 + 0.5) * 255))),
                        )
                else:
                    px[lx, y], px[rx, y] = nl, nr
            else:
                cl, cr = px[lx, y], px[rx, y]
                px[lx, y] = int(round(cl * (1.0 - w_mix) + cr * w_mix))
                px[rx, y] = int(round(cr * (1.0 - w_mix) + cl * w_mix))
    for x in range(w):
        for k in range(b):
            t = k / float(b)
            w_mix = 0.5 * (1.0 - t)
            ty, by = k, h - 1 - k
            if is_rgb:
                ct, cb = px[x, ty], px[x, by]
                nt = tuple(int(round(ct[c] * (1.0 - w_mix) + cb[c] * w_mix)) for c in range(3))
                nb = tuple(int(round(cb[c] * (1.0 - w_mix) + ct[c] * w_mix)) for c in range(3))
                if is_normal:
                    for y_dst, col in ((ty, nt), (by, nb)):
                        nx = (col[0] / 127.5) - 1.0
                        ny = (col[1] / 127.5) - 1.0
                        nz = max(0.05, (col[2] / 127.5) - 1.0)
                        inv = 1.0 / math.sqrt(nx * nx + ny * ny + nz * nz)
                        px[x, y_dst] = (
                            max(0, min(255, round((nx * inv * 0.5 + 0.5) * 255))),
                            max(0, min(255, round((ny * inv * 0.5 + 0.5) * 255))),
                            max(128, min(255, round((nz * inv * 0.5 + 0.5) * 255))),
                        )
                else:
                    px[x, ty], px[x, by] = nt, nb
            else:
                ct, cb = px[x, ty], px[x, by]
                px[x, ty] = int(round(ct * (1.0 - w_mix) + cb * w_mix))
                px[x, by] = int(round(cb * (1.0 - w_mix) + ct * w_mix))
    im.save(path, format="PNG", optimize=True)


def _build_pbr_from_perception(
    swatch_files: list[str],
    pbr_dir: Path,
    *,
    size: int = 1024,
    backend: str = "gemini",
) -> dict[str, Any]:
    """Build 1K toroidal seamless albedo + lossless NB3 perception normal/depth/ao/roughness maps."""
    import dstack_darkroom

    pbr_dir.mkdir(parents=True, exist_ok=True)
    materials: dict[str, Any] = {}

    def _one(sw_path: str) -> tuple[str, dict[str, Any]]:
        src = Path(sw_path)
        stem = src.stem
        seamless_src = pbr_dir / f".{stem}_seamless.png"
        with Image.open(src) as raw:
            im = raw.convert("RGB").resize((size, size), Image.Resampling.LANCZOS)
        im.save(seamless_src, format="PNG")
        make_tile_seamless(seamless_src)

        alb_p = pbr_dir / f"{stem}_albedo.webp"
        with Image.open(seamless_src) as s_im:
            s_im.convert("RGB").save(alb_p, format="WEBP", quality=92)

        rel = dstack_darkroom.extract_relief_maps(
            seamless_src,
            pbr_dir,
            prefix=stem,
            strength=2.6,
            backend=backend,
            image_size="1K" if size <= 1024 else "2K",
            thinking_level="medium",
        )
        seamless_src.unlink(missing_ok=True)
        _feather_wrap_border(Path(rel["normal_path"]), border_px=6, is_normal=True)
        _feather_wrap_border(Path(rel["depth_path"]), border_px=6, is_normal=False)
        _feather_wrap_border(Path(rel["ao_path"]), border_px=6, is_normal=False)
        _feather_wrap_border(Path(rel["roughness_path"]), border_px=6, is_normal=False)
        return stem, {
            "albedo": str(alb_p),
            "normal": rel["normal_path"],
            "roughness": rel["roughness_path"],
            "depth": rel["depth_path"],
            "ao": rel["ao_path"],
            "backend": rel.get("backend"),
        }

    with ThreadPoolExecutor(max_workers=4) as pool:
        for stem, rec in pool.map(_one, swatch_files):
            materials[stem] = rec

    return {
        "ok": True,
        "provider": "gemini-nb3-perception" if backend == "gemini" else "local-perception",
        "size": size,
        "materials": materials,
    }


def _synthesize_harmonic_wav(out_wav: Path, *, dur_sec: float = 4.0, seed: int = 424242) -> None:
    """Deterministic click-free looping stereo ambient chord WAV (pure stdlib fallback)."""
    sr = 22050
    n_frames = max(sr, int(round(dur_sec * sr)))
    rng = random.Random(seed)
    base_freq = rng.choice((110.0, 130.81, 146.83, 164.81))
    partials = (1.0, 1.5, 2.0, 2.5)
    buf = bytearray(n_frames * 4)
    for i in range(n_frames):
        # Integer number of cycles across loop window guarantees zero seam click
        u = i / n_frames
        l_val = 0.0
        r_val = 0.0
        for idx, mult in enumerate(partials):
            cycles = max(1, int(round(base_freq * mult * dur_sec)))
            ang = math.tau * cycles * u
            amp = 0.14 / (idx + 1.0)
            mod = 0.82 + 0.18 * math.sin(math.tau * (idx + 1) * u)
            l_val += amp * mod * math.sin(ang + idx * 0.3)
            r_val += amp * mod * math.sin(ang + idx * 0.3 + 0.35)
        li = max(-32000, min(32000, int(l_val * 32767)))
        ri = max(-32000, min(32000, int(r_val * 32767)))
        struct.pack_into("<hh", buf, i * 4, li, ri)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(buf))


def synthesize_local_audio_loop(name: str, prompt: str, out_audio: Path, *, loop_sec: float = 4.0) -> dict[str, Any]:
    """Synthesize an offline deterministic ambient loop via visual_essay_sdk.audio (or stdlib wave)."""
    out_audio.parent.mkdir(parents=True, exist_ok=True)
    seed = _seed_int(f"audio:{name}:{prompt}") & 0x7FFFFFFF
    wav_tmp = out_audio.with_suffix(".local.wav")
    provider = "stdlib-harmonic-wav"
    if _resolve_vstudio_sdk_dir() is not None:
        try:
            from visual_essay_sdk import audio as vs_audio

            vs_audio.synthesize_wav(str(wav_tmp), dur_sec=loop_sec, bpm=88.0, seed=seed)
            provider = "visual_essay_sdk.audio"
        except Exception:
            _synthesize_harmonic_wav(wav_tmp, dur_sec=loop_sec, seed=seed)
    else:
        _synthesize_harmonic_wav(wav_tmp, dur_sec=loop_sec, seed=seed)

    if shutil.which("ffmpeg"):
        proc = subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(wav_tmp),
                "-af", "loudnorm=I=-20:TP=-2.0:LRA=7",
                "-ac", "2", "-ar", "44100", "-b:a", "80k",
                str(out_audio),
            ],
            capture_output=True,
        )
        if proc.returncode == 0 and out_audio.is_file() and out_audio.stat().st_size > 512:
            wav_tmp.unlink(missing_ok=True)
            return {
                "ok": True,
                "backend": "local",
                "provider": provider,
                "mime": "audio/mpeg",
                "path": str(out_audio),
                "bytes": out_audio.stat().st_size,
                "sha256": _sha256_file(out_audio),
            }

    wav_out = out_audio.with_suffix(".wav")
    wav_tmp.replace(wav_out)
    return {
        "ok": True,
        "backend": "local",
        "provider": provider,
        "mime": "audio/wav",
        "path": str(wav_out),
        "bytes": wav_out.stat().st_size,
        "sha256": _sha256_file(wav_out),
    }


def synthesize_local_video_loop(name: str, prompt: str, out_webm: Path) -> dict[str, Any]:
    """Synthesize a compact deterministic muted WebM caustic/gradient loop offline if ffmpeg is installed."""
    out_webm.parent.mkdir(parents=True, exist_ok=True)
    if not shutil.which("ffmpeg"):
        return {
            "ok": True,
            "backend": "local",
            "provider": "local-skipped-no-ffmpeg",
            "skipped": True,
        }
    base_rgb, _ = _palette_from_prompt(name, prompt)
    hex_col = f"0x{base_rgb[0]:02x}{base_rgb[1]:02x}{base_rgb[2]:02x}"
    proc = subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", f"color=c={hex_col}:s=160x90:r=12:d=1.5",
            "-an", "-c:v", "libvpx-vp9", "-b:v", "80k", "-crf", "40",
            str(out_webm),
        ],
        capture_output=True,
    )
    if proc.returncode != 0 or not out_webm.is_file():
        return {
            "ok": True,
            "backend": "local",
            "provider": "local-skipped-vp9-unavailable",
            "skipped": True,
        }
    return {
        "ok": True,
        "backend": "local",
        "provider": "ffmpeg-lavfi-deterministic",
        "path": str(out_webm),
        "bytes": out_webm.stat().st_size,
        "sha256": _sha256_file(out_webm),
    }


def generate_nb3_image(
    prompt: str,
    out_path: str | Path,
    *,
    aspect_ratio: str = "1:1",
    ref_image_path: str | Path | None = None,
    ref_images: Sequence[str | Path | tuple[str, str | Path]] | None = None,
    model: str = "gemini-nano-banana-3",
    resize_to: tuple[int, int] | None = None,
    fmt: str = "PNG",
    quality: int = 86,
    image_size: str = "1K",
    background: str | None = None,
    thinking_level: str | None = None,
    previous_interaction_id: str | None = None,
    store: bool = False,
    mask_path: str | Path | None = None,
) -> dict[str, Any]:
    """Generate or edit an image with Nano Banana 3 via SDK or v1beta/interactions REST."""
    import dstack_darkroom

    if image_size not in ("1K", "2K", "4K", "8K"):
        raise ValueError(f"Unsupported image_size '{image_size}'; choose '1K', '2K', '4K', or '8K'.")
    if background is not None and background not in ("auto", "transparent", "opaque"):
        raise ValueError(f"Unsupported background '{background}'; choose 'auto', 'transparent', or 'opaque'.")
    if thinking_level is not None and thinking_level not in ("minimal", "medium", "high"):
        raise ValueError(f"Unsupported thinking_level '{thinking_level}'; choose 'minimal', 'medium', or 'high'.")
    if background == "transparent" and fmt.upper() == "JPEG":
        raise ValueError("Transparent background requires PNG or WEBP output, not JPEG.")

    out_p = Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)

    resolved_refs: list[tuple[str, Path]] = []
    if ref_image_path and Path(ref_image_path).is_file():
        resolved_refs.append(("reference", Path(ref_image_path)))
    for item in ref_images or ():
        if isinstance(item, (tuple, list)) and len(item) == 2:
            role_name = str(item[0] or "reference").strip() or "reference"
            rp = Path(item[1])
        else:
            role_name = "reference"
            rp = Path(item)
        if not rp.is_file():
            raise FileNotFoundError(f"Reference image not found: {rp}")
        resolved_refs.append((role_name, rp))

    if len(resolved_refs) > 14:
        raise ValueError(f"Nano Banana 3 supports at most 14 reference images, got {len(resolved_refs)}.")

    if mask_path is not None:
        mp = Path(mask_path)
        if not mp.is_file():
            raise FileNotFoundError(f"Mask image not found: {mp}")
        if not resolved_refs:
            raise ValueError("mask_path requires at least one base image reference.")

    text_prompt = prompt
    for idx, (role, _) in enumerate(resolved_refs, start=1):
        marker = f"Image {idx} [role={role}]"
        if role != "reference" and marker not in text_prompt:
            text_prompt += f"\n{marker} — use only the {role} cue from this image."

    if resolved_refs or mask_path is not None:
        inputs_payload: Any = []
        for idx, (_role, rp) in enumerate(resolved_refs):
            ref_bytes, ref_mime = dstack_darkroom._image_bytes_and_mime(rp)
            blk: dict[str, Any] = {
                "type": "image",
                "data": base64.b64encode(ref_bytes).decode("ascii"),
                "mime_type": ref_mime,
            }
            if mask_path is not None and idx == 0:
                blk["annotations"] = [{"type": "image_metadata", "reference_type": "base_image"}]
            inputs_payload.append(blk)
        if mask_path is not None:
            with Image.open(mask_path) as m_im:
                m_buf = io.BytesIO()
                m_im.convert("L").save(m_buf, format="PNG")
                mask_b64 = base64.b64encode(m_buf.getvalue()).decode("ascii")
            inputs_payload.append({
                "type": "image",
                "data": mask_b64,
                "mime_type": "image/png",
                "annotations": [{"type": "image_metadata", "reference_type": "mask"}],
            })
        inputs_payload.append({"type": "text", "text": text_prompt})
    else:
        inputs_payload = text_prompt

    resp_fmt: dict[str, Any] = {
        "type": "image",
        "aspect_ratio": aspect_ratio,
        "image_size": image_size,
    }
    if fmt.upper() == "PNG" or background == "transparent" or mask_path is not None:
        resp_fmt["mime_type"] = "image/png"
    if background in ("transparent", "opaque"):
        resp_fmt["background"] = background

    nb3_only = bool(background == "transparent" or mask_path is not None or image_size == "8K")
    candidates = (model,) if (model != "gemini-nano-banana-3" or nb3_only) else (model, "gemini-nano-banana-2.1")

    last_err = None
    for candidate_model in candidates:
        raw_bytes: bytes | None = None
        interaction_id: str | None = None
        usage_out: dict[str, Any] = {}
        try:
            try:
                client = _get_genai_client(timeout_sec=300, api_version="v1beta")
                kwargs: dict[str, Any] = {
                    "model": candidate_model,
                    "input": inputs_payload,
                    "response_format": resp_fmt,
                }
                if thinking_level is not None:
                    kwargs["generation_config"] = {"thinking_level": thinking_level}
                if previous_interaction_id:
                    kwargs["previous_interaction_id"] = previous_interaction_id
                if store or previous_interaction_id:
                    kwargs["store"] = True
                else:
                    kwargs["store"] = False
                interaction = client.interactions.create(**kwargs)
                img_obj = interaction.output_image
                if not img_obj or not getattr(img_obj, "data", None):
                    raise RuntimeError(f"Empty output_image from {candidate_model}")
                raw_bytes = base64.b64decode(img_obj.data)
                interaction_id = getattr(interaction, "id", None)
                usage_out = _extract_usage(interaction)
            except ImportError:
                api_key = dstack_darkroom._resolve_gemini_api_key()
                if not api_key:
                    raise RuntimeError("Nano Banana API generation requires GEMINI_API_KEY, GOOGLE_API_KEY, or google-genai.") from None
                payload: dict[str, Any] = {
                    "model": candidate_model,
                    "input": inputs_payload,
                    "response_format": resp_fmt,
                    "store": bool(store or previous_interaction_id),
                }
                if thinking_level is not None:
                    payload["generation_config"] = {"thinking_level": thinking_level}
                if previous_interaction_id:
                    payload["previous_interaction_id"] = previous_interaction_id
                data, _ = dstack_darkroom._nb3_interactions_post(payload, api_key=api_key, timeout=300)
                media = [m for m in dstack_darkroom._extract_interaction_media(data) if "svg" not in m["mime_type"].lower()]
                if not media:
                    raise RuntimeError(f"Empty output_image from {candidate_model} (status={data.get('status')})") from None
                raw_bytes = media[0]["raw"]
                interaction_id = data.get("id")
                usage_out = data.get("usage") or {}

            im_raw = Image.open(io.BytesIO(raw_bytes))
            keep_alpha = (background == "transparent") or (fmt.upper() in ("PNG", "WEBP") and "A" in im_raw.getbands())
            im = im_raw.convert("RGBA" if keep_alpha else "RGB")
            if resize_to:
                im = im.resize(resize_to, Image.Resampling.LANCZOS)
            save_kwargs: dict[str, Any] = {}
            if fmt.upper() in ("JPEG", "WEBP"):
                save_kwargs["quality"] = quality
            im.save(out_p, format=fmt.upper(), **save_kwargs)
            return {
                "ok": True,
                "backend": "gemini",
                "provider": "gemini-developer-api",
                "model": candidate_model,
                "interaction_id": interaction_id,
                "has_alpha": "A" in im.getbands(),
                "ref_count": len(resolved_refs),
                "usage": usage_out,
                "path": str(out_p),
                "bytes": out_p.stat().st_size,
                "sha256": _sha256_file(out_p),
            }
        except ValueError as e:
            if "HTTP 400" in str(e):
                raise RuntimeError(f"Nano Banana generation failed: {e}") from e
            last_err = str(e)
        except Exception as e:
            last_err = str(e)
    raise RuntimeError(f"Nano Banana generation failed: {last_err}")


def make_equirect_seamless(img_path: str | Path, *, quality: int = 88) -> None:
    """Smoothstep-blend left/right horizontal wrap margin of a cyclorama so 360-degree orbit has zero seam or band."""
    p = Path(img_path)
    im = Image.open(p).convert("RGB")
    w, h = im.size
    blend_w = min(max(1, w // 2), max(24, w // 7))
    px_src = im.load()
    shifted = im.copy()
    px_dst = shifted.load()
    for y in range(h):
        for dx in range(blend_w):
            t = dx / max(1, blend_w - 1)  # 0.0 at outer edge -> 1.0 at inner boundary
            s = t * t * (3.0 - 2.0 * t)   # C1-continuous smoothstep: 0.0 -> 1.0 (zero jump at dx == blend_w)
            lx = dx
            rx = w - 1 - dx
            l_rgb = px_src[lx, y]
            r_rgb = px_src[rx, y]
            mid = tuple((l_rgb[c] + r_rgb[c]) * 0.5 for c in range(3))
            px_dst[lx, y] = tuple(int(round(mid[c] * (1.0 - s) + l_rgb[c] * s)) for c in range(3))
            px_dst[rx, y] = tuple(int(round(mid[c] * (1.0 - s) + r_rgb[c] * s)) for c in range(3))
    ext = p.suffix.lower()
    fmt = "WEBP" if ext == ".webp" else ("JPEG" if ext in (".jpg", ".jpeg") else "PNG")
    shifted.save(p, format=fmt, quality=quality if fmt == "WEBP" else 84)


def make_tile_seamless(img_path: str | Path) -> None:
    """Sequential X-then-Y toroidal C1 smoothstep cross-seam blend so tiled PBR textures wrap invisibly on U and V."""
    p = Path(img_path)
    with Image.open(p) as raw:
        has_alpha = "A" in raw.getbands()
        im = raw.convert("RGBA" if has_alpha else "RGB")
    w, h = im.size
    if w < 16 or h < 16:
        return
    hx, hy = w // 2, h // 2
    chans = 4 if has_alpha else 3
    band_x = max(12, min(hx - 1, int(round(w * 0.14))))
    band_y = max(12, min(hy - 1, int(round(h * 0.14))))

    # Pass 1: horizontal offset by hx, blend interior over center vertical seam only
    px1 = im.load()
    pass1 = Image.new(im.mode, (w, h))
    dst1 = pass1.load()
    for y in range(h):
        for x in range(w):
            sx = (x + hx) % w
            c_shift = px1[sx, y]
            wx = min(1.0, abs(x - hx) / float(band_x))
            keep_x = wx * wx * (3.0 - 2.0 * wx)
            if keep_x < 0.999:
                c_orig = px1[x, y]
                dst1[x, y] = tuple(int(round(c_orig[c] * (1.0 - keep_x) + c_shift[c] * keep_x)) for c in range(chans))
            else:
                dst1[x, y] = c_shift

    # Pass 2: vertical offset by hy, blend Pass-1 over center horizontal seam only
    px2 = pass1.load()
    pass2 = Image.new(im.mode, (w, h))
    dst2 = pass2.load()
    for y in range(h):
        sy = (y + hy) % h
        wy = min(1.0, abs(y - hy) / float(band_y))
        keep_y = wy * wy * (3.0 - 2.0 * wy)
        for x in range(w):
            c_shift = px2[x, sy]
            if keep_y < 0.999:
                c_orig = px2[x, y]
                dst2[x, y] = tuple(int(round(c_orig[c] * (1.0 - keep_y) + c_shift[c] * keep_y)) for c in range(chans))
            else:
                dst2[x, y] = c_shift

    ext = p.suffix.lower()
    fmt = "WEBP" if ext == ".webp" else ("JPEG" if ext in (".jpg", ".jpeg") else "PNG")
    save_kw: dict[str, Any] = {"quality": 92} if fmt in ("WEBP", "JPEG") else {"optimize": True}
    pass2.save(p, format=fmt, **save_kw)


OMNI_DEFAULT_MODEL = "gemini-omni-1.2-flash"
OMNI_RESOLUTIONS = ("360p", "720p", "1080p", "4k")
OMNI_ASPECT_RATIOS = ("16:9", "9:16")
OMNI_TASKS = ("text_to_video", "image_to_video", "reference_to_video", "edit", "extend")
_GEMINI_FILES_UPLOAD_URL = "https://generativelanguage.googleapis.com/upload/v1beta/files"
_GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta"
_GEMINI_INTERACTIONS_URL = f"{_GEMINI_API_BASE}/interactions"


def _strip_query(url: str) -> str:
    if not url:
        return ""
    parsed = urlparse(url)
    return urlunparse(parsed._replace(query=""))


def _is_gemini_file_uri(value: str | Path | None) -> bool:
    if not value:
        return False
    s = str(value)
    return "files/" in s and ("generativelanguage.googleapis.com" in s or s.startswith("files/"))


def _normalize_gemini_file_uri(uri: str) -> str:
    m = re.search(r"files/([A-Za-z0-9_-]+)", uri)
    if m:
        return f"https://generativelanguage.googleapis.com/files/{m.group(1)}"
    return _strip_query(uri)


def _detect_media_mime(path: Path) -> str:
    ext = path.suffix.lower()
    table = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
        ".mp4": "video/mp4",
        ".webm": "video/webm",
        ".mov": "video/quicktime",
        ".mp3": "audio/mpeg",
        ".wav": "audio/wav",
    }
    if ext in table:
        return table[ext]
    guess, _ = mimetypes.guess_type(str(path))
    return guess or "application/octet-stream"


def validate_omni_constraints(
    *,
    duration_sec: int | None = None,
    resolution: str = "720p",
    aspect_ratio: str = "16:9",
    first_frame: str | Path | None = None,
    last_frame: str | Path | None = None,
    ref_images: Sequence[str | Path] | None = None,
    ref_videos: Sequence[str | Path] | None = None,
    video_path: str | Path | None = None,
    extend_video: str | Path | None = None,
    task: str | None = None,
    previous_interaction_id: str | None = None,
) -> dict[str, Any]:
    """Validate Gemini Omni 1.2 Flash request parameters before uploading media or calling the API."""
    res = str(resolution or "720p").strip().lower()
    if res not in OMNI_RESOLUTIONS:
        raise ValueError(f"Unsupported Omni resolution '{resolution}'. Choose from: {', '.join(OMNI_RESOLUTIONS)}.")
    ar = str(aspect_ratio or "16:9").strip()
    if ar not in OMNI_ASPECT_RATIOS:
        raise ValueError(f"Unsupported Omni aspect ratio '{aspect_ratio}'. Choose from: {', '.join(OMNI_ASPECT_RATIOS)}.")
    if task is not None and task not in OMNI_TASKS:
        raise ValueError(f"Unsupported Omni task '{task}'. Choose from: {', '.join(OMNI_TASKS)}.")
    if last_frame and not first_frame:
        raise ValueError("--last-frame requires --first-frame.")

    dur: int | None = None
    if duration_sec is not None:
        dur = int(duration_sec)
        if dur < 3 or dur > 15:
            raise ValueError(f"Omni duration must be an integer between 3 and 15 seconds (got {dur}).")
        if dur > 10 and first_frame and last_frame:
            raise ValueError(f"First+last frame transitions support 3..10s maximum (got {dur}s).")
        if dur > 10 and (extend_video or task == "extend"):
            raise ValueError(f"Video extensions support 3..10s per turn maximum (got {dur}s).")

    imgs = [str(x) for x in (ref_images or ()) if x]
    if len(imgs) > 6:
        raise ValueError(f"Up to 6 reference images are supported (got {len(imgs)}).")

    vids = [str(x) for x in (ref_videos or ()) if x]
    if vids:
        if extend_video or video_path or previous_interaction_id or task in ("edit", "extend"):
            raise ValueError("Reference videos (--video-reference) are only supported on new generations, not edits or extensions.")
        max_rv = 1 if (dur is not None and dur > 10) else 3
        if len(vids) > max_rv:
            raise ValueError(f"At most {max_rv} reference video(s) supported for {dur or 10}s generation (got {len(vids)}).")

    return {
        "resolution": res,
        "aspect_ratio": ar,
        "duration_sec": dur,
        "ref_images": imgs,
        "ref_videos": vids,
    }


def _build_omni_prompt(
    prompt: str,
    *,
    first_frame: str | Path | None = None,
    last_frame: str | Path | None = None,
    ref_images: Sequence[str] = (),
    extend_video: str | Path | None = None,
) -> str:
    """Bind uploaded keyframes and extensions using natural language (no deprecated XML tags)."""
    text = (prompt or "").strip()

    def _append(base: str, hint: str) -> str:
        if not base:
            return hint
        sep = "" if base[-1] in ".!?" else "."
        return f"{base}{sep} {hint}"

    low = text.lower()
    if extend_video:
        if not any(tok in low for tok in ("extend", "continue", "continuation", "keep going")):
            text = f"Extend this video. {text}".strip()
    elif first_frame and last_frame:
        if str(first_frame) == str(last_frame):
            if "starting frame" not in low and "first frame" not in low:
                ref_label = "the first image" if ref_images else "this image"
                text = _append(
                    text,
                    f"Use {ref_label} as both the starting frame and the final frame for a seamless unbroken loop.",
                )
        else:
            if "starting frame" not in low and "first frame" not in low:
                text = _append(
                    text,
                    "Use the first image as the starting frame and the second image as the final frame.",
                )
    elif first_frame:
        if "starting frame" not in low and "first frame" not in low:
            ref_label = "the first image" if ref_images else "this image"
            text = _append(text, f"Use {ref_label} as the starting frame.")
    return text


def _rest_upload_gemini_file(path: Path, *, api_key: str, timeout: int = 300) -> tuple[str, str]:
    """Upload a local media file via the Gemini v1beta Files API (resumable) and poll until ACTIVE."""
    mime = _detect_media_mime(path)
    raw = path.read_bytes()
    start_req = urllib.request.Request(
        _GEMINI_FILES_UPLOAD_URL,
        data=json.dumps({"file": {"display_name": path.name}}).encode("utf-8"),
        headers={
            "x-goog-api-key": api_key,
            "X-Goog-Upload-Protocol": "resumable",
            "X-Goog-Upload-Command": "start",
            "X-Goog-Upload-Header-Content-Length": str(len(raw)),
            "X-Goog-Upload-Header-Content-Type": mime,
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(start_req, timeout=60) as resp:
        upload_url = resp.headers.get("x-goog-upload-url") or resp.headers.get("X-Goog-Upload-URL")
    if not upload_url:
        raise RuntimeError("Gemini Files API did not return X-Goog-Upload-URL.")

    put_req = urllib.request.Request(
        upload_url,
        data=raw,
        headers={
            "Content-Length": str(len(raw)),
            "X-Goog-Upload-Offset": "0",
            "X-Goog-Upload-Command": "upload, finalize",
            "Content-Type": mime,
        },
        method="POST",
    )
    with urllib.request.urlopen(put_req, timeout=timeout) as resp:
        meta = json.loads(resp.read().decode("utf-8"))
    file_obj = meta.get("file", meta)
    file_name = str(file_obj.get("name") or "")
    file_uri = str(file_obj.get("uri") or "")
    returned_mime = str(file_obj.get("mimeType") or file_obj.get("mime_type") or mime)

    state = str(file_obj.get("state") or "ACTIVE").upper()
    deadline = time.monotonic() + 300.0
    interval = 2.0
    while state == "PROCESSING" and time.monotonic() < deadline and file_name:
        time.sleep(interval)
        poll_req = urllib.request.Request(
            f"{_GEMINI_API_BASE}/{file_name.lstrip('/')}",
            headers={"x-goog-api-key": api_key},
            method="GET",
        )
        with urllib.request.urlopen(poll_req, timeout=30) as resp:
            polled = json.loads(resp.read().decode("utf-8"))
        file_obj = polled.get("file", polled)
        state = str(file_obj.get("state") or "").upper()
        file_uri = str(file_obj.get("uri") or file_uri)
        returned_mime = str(file_obj.get("mimeType") or file_obj.get("mime_type") or returned_mime)
        interval = min(10.0, interval * 1.25)

    if state == "FAILED":
        raise RuntimeError(f"Gemini Files API processing failed for {path.name}.")
    if not file_uri:
        raise RuntimeError(f"Gemini Files API returned no URI for {path.name}.")
    return _normalize_gemini_file_uri(file_uri), returned_mime


def _rest_download_gemini_file(uri: str, *, api_key: str, timeout: int = 300) -> bytes:
    """Download a Gemini Files API output URI using pure stdlib urllib."""
    m = re.search(r"files/([A-Za-z0-9_-]+)", uri)
    if m:
        url = f"{_GEMINI_API_BASE}/files/{m.group(1)}:download?alt=media"
    else:
        sep = "&" if "?" in uri else "?"
        url = f"{uri}{sep}alt=media"
    req = urllib.request.Request(url, headers={"x-goog-api-key": api_key}, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _upload_omni_asset(
    asset: str | Path,
    *,
    api_key: str,
    default_mime: str,
    strip_audio: bool = False,
    sdk_client: Any = None,
) -> tuple[str, str]:
    """Resolve an existing Gemini File URI or upload a local file (stripping audio first if requested)."""
    if _is_gemini_file_uri(asset):
        if strip_audio:
            raise ValueError("--strip-audio requires a local video file, not a remote File API URI.")
        return _normalize_gemini_file_uri(str(asset)), default_mime

    src = Path(asset)
    if not src.is_file():
        raise FileNotFoundError(f"Omni input media not found: {src}")

    with tempfile.TemporaryDirectory() as tmp:
        upload_src = src
        if strip_audio:
            if not shutil.which("ffmpeg"):
                raise ValueError("--strip-audio requires FFmpeg in PATH.")
            stripped = Path(tmp) / f"stripped_{src.name}"
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(src), "-c:v", "copy", "-an", str(stripped)],
                capture_output=True,
                check=True,
            )
            upload_src = stripped

        if sdk_client is not None:
            from google.genai import types as genai_types

            mime = _detect_media_mime(upload_src)
            uploaded = sdk_client.files.upload(
                file=str(upload_src),
                config=genai_types.UploadFileConfig(display_name=upload_src.name, mime_type=mime),
            )
            name = getattr(uploaded, "name", "")
            deadline = time.monotonic() + 300.0
            cur = uploaded
            while time.monotonic() < deadline and name:
                st = getattr(cur, "state", None)
                st_str = (st.name if hasattr(st, "name") else str(st or "")).upper()
                if st_str in ("", "ACTIVE"):
                    break
                if st_str == "FAILED":
                    raise RuntimeError(f"Gemini Files API processing failed for {upload_src.name}.")
                time.sleep(2.0)
                cur = sdk_client.files.get(name=name)
            uri = _normalize_gemini_file_uri(str(getattr(cur, "uri", "") or ""))
            out_mime = str(getattr(cur, "mime_type", None) or mime)
            return uri, out_mime

        return _rest_upload_gemini_file(upload_src, api_key=api_key)


def _video_entry(name: str, raw: str | dict[str, Any]) -> dict[str, Any]:
    """Normalize a world-media video entry (loop or directed shot) with full Omni 1.2 Flash options."""
    spec = {"prompt": raw} if isinstance(raw, str) else raw
    mode = spec.get("mode", "loop")
    duration = spec.get("duration_sec", 4)
    resolution = str(spec.get("resolution", "720p")).strip().lower()
    aspect_ratio = str(spec.get("aspect_ratio", "16:9")).strip()
    fields = ("opening", "action", "ending", "camera", "continuity")
    label = f"videos.{name}"
    if type(duration) is not int or not 3 <= duration <= 15:
        raise ValueError(f"{label}.duration_sec must be a whole number of seconds from 3 to 15.")
    if resolution not in OMNI_RESOLUTIONS:
        raise ValueError(f"{label}.resolution must be one of {OMNI_RESOLUTIONS}.")
    if aspect_ratio not in OMNI_ASPECT_RATIOS:
        raise ValueError(f"{label}.aspect_ratio must be one of {OMNI_ASPECT_RATIOS}.")
    prompt = spec.get("prompt", "")
    if not isinstance(prompt, str):
        raise ValueError(f"{label}.prompt must be text.")
    extras = {
        "resolution": resolution,
        "aspect_ratio": aspect_ratio,
        "first_frame": spec.get("first_frame"),
        "last_frame": spec.get("last_frame"),
        "ref_images": spec.get("ref_images") or [],
        "keep_audio": bool(spec.get("keep_audio", False)),
    }
    if mode == "loop":
        if any(field in spec for field in (*fields, "hold_sec")):
            raise ValueError(f"{label} needs mode 'shot' to preserve the opening and ending.")
        if not prompt.strip():
            raise ValueError(f"{label} needs a prompt for the loop.")
        return {"mode": "loop", "prompt": prompt.strip(), "duration_sec": duration, **extras}
    if mode != "shot":
        raise ValueError(f"{label}.mode must be 'shot' or 'loop'.")
    for field in fields:
        if not isinstance(spec.get(field), str) or not spec[field].strip():
            raise ValueError(f"{label}.{field} must describe the shot.")
    if spec["opening"].strip() == spec["ending"].strip():
        raise ValueError(f"{label} needs a visible change between opening and ending.")
    hold = spec.get("hold_sec", 1)
    if type(hold) not in (int, float) or not math.isfinite(hold) or hold <= 0 or not float(hold * 20).is_integer():
        raise ValueError(f"{label}.hold_sec must be positive in 0.05 second steps at 20 fps.")
    direction = (
        f"One continuous {duration}-second shot.{(' ' + prompt.strip()) if prompt.strip() else ''}\n"
        f"Opening frame: {spec['opening'].strip()}\n"
        f"Action: {spec['action'].strip()}\n"
        f"Final frame: {spec['ending'].strip()}\n"
        f"Camera: {spec['camera'].strip()}\n"
        f"Continuity: {spec['continuity'].strip()}\n"
        "Make the change legible without captions. Settle on the final composition. "
        f"Leave the {hold:g}-second hold to the editor. No loop, dissolve, reset or fade to black."
    )
    return {"mode": "shot", "prompt": direction, "duration_sec": duration, "hold_sec": hold, **extras}


def _encode_shot(inputs: list[str], output: Path, width: int, duration: int, hold: float, *, keep_audio: bool = False) -> None:
    frames = duration * 20
    vf = (
        f"scale={width}:-2:flags=lanczos,setpts=PTS-STARTPTS,fps=20,trim=end_frame={frames},"
        f"tpad=stop_mode=clone:stop=-1,trim=end_frame={frames + round(hold * 20)}"
    )
    audio_flags = ["-c:a", "libopus", "-b:a", "96k"] if keep_audio else ["-an"]
    subprocess.run(
        [
            "ffmpeg", "-y", *inputs, "-vf", vf, *audio_flags,
            "-c:v", "libvpx-vp9", "-b:v", "600k", "-crf", "30", str(output),
        ],
        capture_output=True,
        check=True,
    )


def _local_shot(path: Path, duration: int, hold: float) -> dict[str, Any]:
    """A timing proof moves a playhead through the take, then stops for the hold."""
    source = (
        f"color=c=0x171b21:s=448x252:r=20:d={duration}[base];"
        f"color=c=0xffc168:s=4x252:r=20:d={duration}[marker];"
        f"[base][marker]overlay=x='(W-w)*t/({duration}-0.05)':y=0"
    )
    _encode_shot(["-f", "lavfi", "-i", source], path, 448, duration, hold)
    return {
        "ok": True,
        "backend": "local",
        "provider": "ffmpeg-timing-proof",
        "timing_only": True,
        "path": str(path),
        "bytes": path.stat().st_size,
        "sha256": _sha256_file(path),
    }


def _transcode_webm(src_mp4: Path, out_webm: Path, *, width: int | None = None, keep_audio: bool = True) -> None:
    vf = [f"scale={width}:-2:flags=lanczos"] if width else []
    cmd = ["ffmpeg", "-y", "-i", str(src_mp4)]
    if vf:
        cmd.extend(["-vf", ",".join(vf)])
    if keep_audio:
        cmd.extend(["-c:a", "libopus", "-b:a", "112k"])
    else:
        cmd.append("-an")
    cmd.extend(["-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "28", str(out_webm)])
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 and keep_audio:
        # Source clip may have no audio track; retry cleanly with -an.
        cmd_no_audio = ["ffmpeg", "-y", "-i", str(src_mp4), *(["-vf", ",".join(vf)] if vf else []), "-an", "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "28", str(out_webm)]
        subprocess.run(cmd_no_audio, capture_output=True, check=True)
    elif proc.returncode != 0:
        raise RuntimeError(f"FFmpeg WebM transcode failed: {proc.stderr[-300:]}")


def _extract_omni_video_output(data: Any) -> tuple[str | None, str | None, str | None, dict[str, Any]]:
    """Extract (interaction_id, video_uri, video_b64_data, usage) from SDK object or REST JSON dict."""
    if isinstance(data, dict):
        inter_id = data.get("id")
        usage = data.get("usage") or {}
        out_vid = data.get("output_video")
        vid_uri = out_vid.get("uri") if isinstance(out_vid, dict) else None
        vid_data = out_vid.get("data") if isinstance(out_vid, dict) else None
        if not vid_uri and not vid_data:
            for st in data.get("steps") or []:
                for part in st.get("content") or []:
                    if isinstance(part, dict) and (part.get("type") == "video" or "video" in str(part.get("mime_type", ""))):
                        vid_uri = vid_uri or part.get("uri")
                        vid_data = vid_data or part.get("data")
        if not vid_uri and not vid_data:
            for item in data.get("outputs") or []:
                if isinstance(item, dict) and (item.get("type") == "video" or "video" in str(item.get("mime_type", ""))):
                    vid_uri = vid_uri or item.get("uri")
                    vid_data = vid_data or item.get("data")
        return inter_id, vid_uri, vid_data, usage

    inter_id = getattr(data, "id", None)
    usage = _extract_usage(data)
    out_vid = getattr(data, "output_video", None)
    vid_uri = getattr(out_vid, "uri", None) if out_vid else None
    vid_data = getattr(out_vid, "data", None) if out_vid else None
    if not vid_uri and not vid_data:
        for st in getattr(data, "steps", None) or []:
            for part in getattr(st, "content", None) or []:
                if getattr(part, "type", "") == "video":
                    vid_uri = vid_uri or getattr(part, "uri", None)
                    vid_data = vid_data or getattr(part, "data", None)
    return inter_id, vid_uri, vid_data, usage


def generate_omni_video(
    prompt: str,
    out_path: str | Path,
    *,
    duration_sec: int | None = 6,
    resolution: str = "720p",
    aspect_ratio: str = "16:9",
    first_frame: str | Path | None = None,
    last_frame: str | Path | None = None,
    ref_images: Sequence[str | Path] | None = None,
    ref_videos: Sequence[str | Path] | None = None,
    video_path: str | Path | None = None,
    extend_video: str | Path | None = None,
    previous_interaction_id: str | None = None,
    task: str | None = None,
    strip_audio: bool = False,
    keep_audio: bool = True,
    width: int | None = None,
    hold_sec: float | None = None,
    also_webm: str | Path | None = None,
    backend: str = "gemini",
    model: str = OMNI_DEFAULT_MODEL,
    timeout_sec: int = 600,
) -> dict[str, Any]:
    """Generate, loop, edit, or extend video with Gemini Omni 1.2 Flash (360p/720p/1080p/4k, 16:9 & 9:16).

    - Seamless native loop: pass identical `first_frame` and `last_frame` (zero crossfade ghosting!).
    - Reference-to-Video (R2V): pass up to 6 `ref_images` and/or up to 3 `ref_videos`.
    - Turn-by-turn editing/extension: pass `previous_interaction_id` from a prior Omni receipt.
    - Pure stdlib REST fallback: works with zero third-party SDK dependencies, or uses `google-genai` when installed.
    """
    validated = validate_omni_constraints(
        duration_sec=duration_sec,
        resolution=resolution,
        aspect_ratio=aspect_ratio,
        first_frame=first_frame,
        last_frame=last_frame,
        ref_images=ref_images,
        ref_videos=ref_videos,
        video_path=video_path,
        extend_video=extend_video,
        task=task,
        previous_interaction_id=previous_interaction_id,
    )
    out_p = Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    dur = validated["duration_sec"]
    res = validated["resolution"]
    ar = validated["aspect_ratio"]
    imgs = validated["ref_images"]
    vids = validated["ref_videos"]
    prompt_text = _build_omni_prompt(
        prompt,
        first_frame=first_frame,
        last_frame=last_frame,
        ref_images=imgs,
        extend_video=extend_video,
    )

    if backend == "local":
        if not shutil.which("ffmpeg"):
            raise ValueError("Local Omni preview requires FFmpeg.")
        eff_dur = dur or 4
        if out_p.suffix.lower() == ".webm":
            if hold_sec is not None:
                return _local_shot(out_p, eff_dur, hold_sec)
            return synthesize_local_video_loop(out_p.stem, prompt_text or "preview", out_p)
        w_px, h_px = (1280, 720) if ar == "16:9" else (720, 1280)
        if first_frame and Path(first_frame).is_file():
            subprocess.run(
                [
                    "ffmpeg", "-y", "-loop", "1", "-i", str(first_frame),
                    "-t", str(eff_dur),
                    "-vf", f"scale={w_px}:{h_px}:force_original_aspect_ratio=decrease,pad={w_px}:{h_px}:(ow-iw)/2:(oh-ih)/2",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "24", str(out_p),
                ],
                capture_output=True,
                check=True,
            )
        else:
            subprocess.run(
                [
                    "ffmpeg", "-y", "-f", "lavfi",
                    "-i", f"color=c=0x16191e:s={w_px}x{h_px}:r=24:d={eff_dur}",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(out_p),
                ],
                capture_output=True,
                check=True,
            )
        return {
            "ok": True,
            "command": "omni",
            "backend": "local",
            **PLACEHOLDER,
            "provider": "ffmpeg-local-preview",
            "model": "local-preview",
            "resolution": res,
            "aspect_ratio": ar,
            "duration_sec": eff_dur,
            "prompt": prompt_text,
            "seamless_loop": bool(first_frame and last_frame and str(first_frame) == str(last_frame)),
            "path": str(out_p),
            "bytes": out_p.stat().st_size,
            "sha256": _sha256_file(out_p),
        }

    import dstack_darkroom

    api_key = dstack_darkroom._resolve_gemini_api_key()
    if not api_key:
        raise RuntimeError("Gemini Omni requires GEMINI_API_KEY, GOOGLE_API_KEY, or GEMINI_ACCESS_TOKEN.")

    sdk_client = None
    try:
        sdk_client = _get_genai_client(timeout_sec=timeout_sec, api_version="v1beta")
    except Exception:
        sdk_client = None

    input_parts: list[dict[str, Any]] = []
    f1_uri: str | None = None
    f1_mime: str | None = None
    if first_frame:
        f1_uri, f1_mime = _upload_omni_asset(first_frame, api_key=api_key, default_mime="image/png", sdk_client=sdk_client)
        input_parts.append({"type": "image", "uri": f1_uri, "mime_type": f1_mime})
    if last_frame:
        if str(last_frame) == str(first_frame) and f1_uri:
            input_parts.append({"type": "image", "uri": f1_uri, "mime_type": f1_mime})
        else:
            f2_uri, f2_mime = _upload_omni_asset(last_frame, api_key=api_key, default_mime="image/png", sdk_client=sdk_client)
            input_parts.append({"type": "image", "uri": f2_uri, "mime_type": f2_mime})
    for img in imgs:
        img_uri, img_mime = _upload_omni_asset(img, api_key=api_key, default_mime="image/png", sdk_client=sdk_client)
        input_parts.append({"type": "image", "uri": img_uri, "mime_type": img_mime})
    if extend_video:
        ext_uri, ext_mime = _upload_omni_asset(
            extend_video, api_key=api_key, default_mime="video/mp4", strip_audio=strip_audio, sdk_client=sdk_client
        )
        input_parts.append({"type": "video", "uri": ext_uri, "mime_type": ext_mime})
    if video_path:
        vid_uri, vid_mime = _upload_omni_asset(
            video_path, api_key=api_key, default_mime="video/mp4", strip_audio=strip_audio, sdk_client=sdk_client
        )
        input_parts.append({"type": "video", "uri": vid_uri, "mime_type": vid_mime})
    for rv in vids:
        rv_uri, rv_mime = _upload_omni_asset(
            rv, api_key=api_key, default_mime="video/mp4", strip_audio=strip_audio, sdk_client=sdk_client
        )
        input_parts.append({"type": "video", "uri": rv_uri, "mime_type": rv_mime})
    input_parts.append({"type": "text", "text": prompt_text})

    response_format: dict[str, Any] = {
        "type": "video",
        "delivery": "uri",
        "resolution": res,
    }
    if task != "extend":
        response_format["aspect_ratio"] = ar
    if dur is not None:
        response_format["duration"] = f"{dur}s"

    payload: dict[str, Any] = {
        "model": model,
        "input": input_parts,
        "response_format": response_format,
    }
    if task and not previous_interaction_id:
        payload["generation_config"] = {"video_config": {"task": task}}
    if previous_interaction_id:
        payload["previous_interaction_id"] = previous_interaction_id

    t0 = time.perf_counter()
    if sdk_client is not None:
        raw_resp = sdk_client.interactions.create(**payload)
    else:
        req = urllib.request.Request(
            _GEMINI_INTERACTIONS_URL,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": api_key,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
                raw_resp = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")[:450]
            raise RuntimeError(f"Gemini Omni HTTP {exc.code}: {body}") from exc
    latency_s = round(time.perf_counter() - t0, 2)

    interaction_id, vid_uri, vid_data, usage = _extract_omni_video_output(raw_resp)
    if vid_data:
        video_bytes = base64.b64decode(vid_data) if isinstance(vid_data, str) else bytes(vid_data)
    elif vid_uri:
        if sdk_client is not None:
            video_bytes = sdk_client.files.download(file=vid_uri)
        else:
            video_bytes = _rest_download_gemini_file(vid_uri, api_key=api_key, timeout=timeout_sec)
    else:
        raise RuntimeError(f"No output_video returned from {model} (interaction_id={interaction_id}).")

    native_seamless = bool(first_frame and last_frame and str(first_frame) == str(last_frame))
    webm_out: Path | None = Path(also_webm) if also_webm else None

    with tempfile.TemporaryDirectory(dir=out_p.parent) as scratch:
        raw_mp4 = Path(scratch) / "source.mp4"
        raw_mp4.write_bytes(video_bytes)
        if out_p.suffix.lower() == ".webm":
            if not shutil.which("ffmpeg"):
                raise ValueError("Encoding .webm requires FFmpeg with libvpx-vp9.")
            encoded = Path(scratch) / "clip.webm"
            if hold_sec is not None:
                _encode_shot(["-i", str(raw_mp4)], encoded, width or 720, dur or 4, hold_sec, keep_audio=keep_audio)
            elif native_seamless or width is None:
                _transcode_webm(raw_mp4, encoded, width=width, keep_audio=keep_audio)
            else:
                _encode_loop(raw_mp4, encoded, width, dur or 4)
            encoded.replace(out_p)
        else:
            if not keep_audio and shutil.which("ffmpeg"):
                muted = Path(scratch) / "muted.mp4"
                subprocess.run(["ffmpeg", "-y", "-i", str(raw_mp4), "-c:v", "copy", "-an", str(muted)], capture_output=True, check=True)
                muted.replace(out_p)
            else:
                raw_mp4.replace(out_p)

        if webm_out is not None and shutil.which("ffmpeg"):
            webm_out.parent.mkdir(parents=True, exist_ok=True)
            _transcode_webm(out_p if out_p.suffix.lower() != ".webm" else raw_mp4, webm_out, width=width, keep_audio=keep_audio)

    result: dict[str, Any] = {
        "ok": True,
        "command": "omni",
        "backend": "gemini",
        "provider": "gemini-developer-api",
        "model": model,
        "interaction_id": interaction_id,
        "resolution": res,
        "aspect_ratio": ar,
        "duration_sec": dur,
        "seamless_loop": native_seamless,
        "keep_audio": keep_audio,
        "latency_s": latency_s,
        "usage": usage,
        "path": str(out_p),
        "bytes": out_p.stat().st_size,
        "sha256": _sha256_file(out_p),
    }
    if webm_out is not None and webm_out.is_file():
        result["webm_path"] = str(webm_out)
        result["webm_bytes"] = webm_out.stat().st_size
    return result


def generate_omni_loop(
    prompt: str,
    out_webm: str | Path,
    *,
    duration_sec: int = 5,
    width: int | None = None,
    resolution: str = "720p",
    aspect_ratio: str = "16:9",
    first_frame: str | Path | None = None,
    keep_audio: bool = False,
) -> dict[str, Any]:
    """Generate a seamless Omni loop (native zero-ghosting keyframe lock when first_frame is given)."""
    return generate_omni_video(
        prompt,
        out_webm,
        duration_sec=duration_sec,
        resolution=resolution,
        aspect_ratio=aspect_ratio,
        first_frame=first_frame,
        last_frame=first_frame,
        width=width,
        keep_audio=keep_audio,
    )


def _encode_loop(raw_mp4: Path, out_p: Path, width: int, duration_sec: int) -> None:
    xfade_d = 1.0
    body_d = max(2.0, float(duration_sec) - xfade_d)
    vf = (
        f"[0:v]scale={width}:-2:flags=lanczos,fps=24,split[main][head];"
        f"[main]trim=start={xfade_d}:end={duration_sec},setpts=PTS-STARTPTS[m];"
        f"[head]trim=start=0:end={xfade_d},setpts=PTS-STARTPTS[h];"
        f"[m][h]xfade=transition=fade:duration={xfade_d}:offset={max(0.5, body_d - xfade_d)}[v]"
    )
    cmd = [
        "ffmpeg", "-y", "-i", str(raw_mp4),
        "-filter_complex", vf,
        "-map", "[v]", "-an",
        "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "28",
        str(out_p),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        _transcode_webm(raw_mp4, out_p, width=width, keep_audio=False)


def generate_lyria_loop(
    prompt: str,
    out_mp3: str | Path,
    *,
    loop_sec: float = 18.0,
) -> dict[str, Any]:
    """Generate an instrumental ambient track with Lyria 3.5 / Lyria 3 Clip (v1beta) and master a seamless -20 LUFS loop."""
    out_p = Path(out_mp3)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    raw_audio = out_p.with_suffix(".raw.mp3")

    used_model = None
    used_usage: dict[str, Any] = {}
    last_err = None
    for m_name in ("lyria-3-clip-preview", "lyria-3.5"):
        try:
            try:
                client = _get_genai_client(timeout_sec=300, api_version="v1beta")
                interaction = client.interactions.create(
                    model=m_name,
                    input=prompt,
                )
                aud = getattr(interaction, "output_audio", None)
                aud_data = getattr(aud, "data", None) if aud else None
                if not aud_data:
                    for st in (getattr(interaction, "steps", None) or []):
                        for part in (getattr(st, "content", None) or []):
                            if getattr(part, "type", "") == "audio" and getattr(part, "data", None):
                                aud_data = part.data
                if not aud_data:
                    for out_item in (getattr(interaction, "outputs", None) or []):
                        if getattr(out_item, "type", "") == "audio" and getattr(out_item, "data", None):
                            aud_data = out_item.data
                if not aud_data:
                    raise RuntimeError(f"No output_audio returned by {m_name}")
                raw_audio.write_bytes(base64.b64decode(aud_data) if isinstance(aud_data, str) else bytes(aud_data))
                used_model = m_name
                used_usage = _extract_usage(interaction)
                break
            except ImportError:
                import dstack_darkroom

                api_key = dstack_darkroom._resolve_gemini_api_key()
                if not api_key:
                    raise RuntimeError("Lyria audio generation requires GEMINI_API_KEY, GOOGLE_API_KEY, or google-genai.") from None
                data, _ = dstack_darkroom._nb3_interactions_post(
                    {"model": m_name, "input": prompt, "store": False},
                    api_key=api_key,
                    timeout=240,
                )
                media = dstack_darkroom._extract_interaction_media(data)
                aud_blocks = [b for b in media if b["type"] == "audio" or "audio" in b["mime_type"].lower()]
                if not aud_blocks:
                    aud_blocks = media
                if not aud_blocks:
                    raise RuntimeError(f"No output_audio returned by {m_name} (status={data.get('status')})") from None
                raw_audio.write_bytes(aud_blocks[0]["raw"])
                used_model = m_name
                used_usage = data.get("usage") or {}
                break
        except Exception as e:
            last_err = str(e)

    if not used_model or not raw_audio.exists():
        raise RuntimeError(f"Lyria audio generation failed: {last_err}")

    import shutil

    if shutil.which("ffmpeg"):
        xf = 2.4
        t0 = 2.0
        main_start = t0 + xf
        main_end = min(26.0, main_start + loop_sec)
        af = (
            f"[0:a]atrim=start={main_start}:end={main_end},asetpts=PTS-STARTPTS[m];"
            f"[1:a]atrim=start={t0}:end={t0 + xf},asetpts=PTS-STARTPTS[h];"
            f"[m][h]acrossfade=d={xf}:c1=qsin:c2=qsin,loudnorm=I=-20:TP=-2.0:LRA=7[a]"
        )
        proc = subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(raw_audio), "-i", str(raw_audio),
                "-filter_complex", af,
                "-map", "[a]", "-ac", "2", "-ar", "44100", "-b:a", "88k",
                str(out_p),
            ],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0 or not out_p.is_file() or out_p.stat().st_size < 16384:
            subprocess.run(
                [
                    "ffmpeg", "-y", "-i", str(raw_audio),
                    "-ss", "1.5", "-t", str(loop_sec),
                    "-af", f"afade=t=in:st=0:d=1.4,afade=t=out:st={max(1.0, loop_sec - 1.6):.1f}:d=1.6,loudnorm=I=-20:TP=-2.0:LRA=7",
                    "-ac", "2", "-ar", "44100", "-b:a", "88k",
                    str(out_p),
                ],
                check=True,
                capture_output=True,
            )
    else:
        raw_audio.replace(out_p)
    raw_audio.unlink(missing_ok=True)
    return {
        "ok": True,
        "backend": "gemini",
        "provider": "gemini-developer-api",
        "model": used_model,
        "usage": used_usage,
        "mime": "audio/mpeg",
        "path": str(out_p),
        "bytes": out_p.stat().st_size,
        "sha256": _sha256_file(out_p),
    }


def _generate_plate_cutout(entry: dict[str, Any], plate_path: Path) -> dict[str, Any]:
    """Generate a transparent RGBA NB3 relief plate with opaque fallback keying."""
    target_size = entry["size"] or (512, 680)
    aspect = entry["aspect_ratio"] or "3:4"
    refs = entry["ref_images"]
    plate_img_size = "2K" if max(target_size) >= 768 else "1K"
    try:
        res = generate_nb3_image(
            entry["prompt"],
            plate_path,
            aspect_ratio=aspect,
            ref_images=refs,
            resize_to=target_size,
            image_size=plate_img_size,
            fmt="PNG",
            background="transparent",
            thinking_level="medium",
        )
    except Exception as exc:
        msg = str(exc).lower()
        if "background" in msg or "http 400" in msg:
            res = generate_nb3_image(
                f"{entry['prompt']} Isolated cleanly on a pure flat solid #000000 black backdrop, crisp silhouette, zero pedestal, zero text.",
                plate_path,
                aspect_ratio=aspect,
                ref_images=refs,
                resize_to=target_size,
                image_size=plate_img_size,
                fmt="PNG",
                background=None,
                thinking_level="medium",
            )
            res["transparent_fallback"] = True
        else:
            raise

    res["chroma_keyed"] = _ensure_rgba_cutout(plate_path)
    res["bytes"] = plate_path.stat().st_size
    res["sha256"] = _sha256_file(plate_path)
    res["has_alpha"] = True
    return res


def _input_hash(*values: Any) -> str:
    encoded = json.dumps(values, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode()).hexdigest()


def _matches(path: Path, digest: str | None) -> bool:
    return bool(digest and path.is_file() and _sha256_file(path) == digest)


def _build_world_pbr(
    swatches: dict[str, Any],
    directory: Path,
    previous: dict[str, Any],
    *,
    size: int,
    perception: bool,
    sdk: bool,
) -> tuple[dict[str, Any], dict[str, dict[str, Path]]]:
    """Bind the bundle to this build's map set, even when older PNG and WebP variants coexist."""
    provider = (
        "gemini-nb3-perception" if perception else ("visual_essay_sdk.materials" if sdk else "pillow-sobel-fallback")
    )
    kinds = ("albedo", "normal", "roughness", "ao", "depth") if perception else ("albedo", "normal", "roughness")
    paths = {
        name: {
            kind: directory / f"{name}_{kind}.{'png' if perception and kind != 'albedo' else 'webp'}" for kind in kinds
        }
        for name in swatches
    }
    if not paths:
        return {}, {}

    # Perception is billable per swatch. Rebuild only changed or damaged sets.
    receipts = previous.get("receipts", {})
    pending = []
    for name, maps in paths.items():
        prior = receipts.get(name, {})
        if (
            previous.get("provider") != provider
            or previous.get("size") != size
            or prior.get("swatch") != swatches[name]["sha256"]
            or not all(_matches(path, prior.get(kind)) for kind, path in maps.items())
        ):
            pending.append(swatches[name]["path"])
    if not pending and set(receipts) == set(paths):
        return previous, paths

    if perception:
        manifest = _build_pbr_from_perception(sorted(pending), directory, size=size)
        for name in paths.keys() - manifest["materials"].keys():
            manifest["materials"][name] = previous["materials"][name]
    else:
        files = sorted(entry["path"] for entry in swatches.values())
        if sdk:
            from visual_essay_sdk import materials as vs_materials

            manifest = vs_materials.batch_build_pbr(files, directory, size=size, normal_strength=2.5, fmt="webp")
            manifest["provider"] = provider
            for maps in paths.values():
                for path in maps.values():
                    with Image.open(path) as im:
                        im.load()
                        im.save(path, format="WEBP", quality=76)
        else:
            manifest = _fallback_build_pbr(files, directory, size=size)
    manifest["size"] = size
    manifest["receipts"] = {
        name: {"swatch": swatches[name]["sha256"], **{kind: _sha256_file(path) for kind, path in maps.items()}}
        for name, maps in paths.items()
    }
    return manifest, paths


def build_world_media_kit(
    project_dir: str | Path,
    spec: dict[str, Any],
    *,
    backend: str = "local",
    force: bool = False,
) -> dict[str, Any]:
    """Build a self-contained or external-asset PBR + Cyclorama + Relief Plate + Video + Audio world media kit."""
    import dstack_darkroom

    if not isinstance(spec, dict):
        raise ValueError("world-media requires a JSON object.")
    if backend not in ("local", "gemini"):
        raise ValueError(f"Unsupported world-media backend {backend!r}; choose 'local' or 'gemini'.")

    vstudio_sdk = _resolve_vstudio_sdk_dir()

    bundle_mode = str(spec.get("bundle_mode") or "inline").strip().lower()
    if bundle_mode not in ("inline", "assets"):
        raise ValueError(f"Unsupported bundle_mode {bundle_mode!r}; choose 'inline' or 'assets'.")
    pbr_size = int(spec.get("pbr_size", 256))
    pbr_perception = bool(spec.get("pbr_perception", False)) and backend == "gemini"
    plate_perception = bool(spec.get("plate_perception", False)) and backend == "gemini"
    dome_quality = int(spec.get("dome_quality", 88))
    if pbr_size < 1 or not 0 <= dome_quality <= 100:
        raise ValueError("pbr_size must be positive and dome_quality must be between 0 and 100.")

    proj = Path(project_dir).resolve()
    assets_dir = proj / "assets"
    swatches_dir = assets_dir / "swatches"
    pbr_dir = assets_dir / "pbr"
    domes_dir = assets_dir / "domes"
    plates_dir = assets_dir / "plates"
    plates_relief_dir = plates_dir / "relief"
    video_dir = assets_dir / "video"
    audio_dir = assets_dir / "audio"
    for d in (swatches_dir, pbr_dir, domes_dir, plates_dir, plates_relief_dir, video_dir, audio_dir):
        d.mkdir(parents=True, exist_ok=True)

    prev_manifest: dict[str, Any] = {}
    manifest_path = assets_dir / "world_media_manifest.json"
    if manifest_path.is_file() and not force:
        try:
            loaded = json.loads(manifest_path.read_text(encoding="utf-8"))
            if loaded.get("backend") == backend:
                prev_manifest = loaded
        except Exception:
            prev_manifest = {}

    report: dict[str, Any] = {
        "ok": True,
        "backend": backend,
        **(PLACEHOLDER if backend == "local" else {}),
        "bundle_mode": bundle_mode,
        "provider": "gemini-developer-api" if backend == "gemini" else "local-deterministic",
        "vstudio_sdk_resolved": vstudio_sdk is not None,
        "project_dir": str(proj),
        "pbr": {},
        "swatches": {},
        "domes": {},
        "plates": {},
        "videos": {},
        "audio": {},
    }

    bible_prompt = str(spec.get("style_bible_prompt") or "").strip()
    bible_path = assets_dir / "style_bible.jpg"
    live = backend == "gemini"
    swatch_size = max(512, pbr_size) if live else 256
    image_defaults = {
        "swatches": ("1:1", (swatch_size, swatch_size)),
        "domes": ("16:9", (1024, 512) if live else (640, 360)),
        "plates": ("3:4", (512, 680) if live else (384, 512)),
    }
    targets = {
        "swatches": (swatches_dir, ".png"),
        "domes": (domes_dir, ".webp"),
        "plates": (plates_dir, ".png"),
        "videos": (video_dir, ".webm"),
        "audio": (audio_dir, ".mp3"),
    }
    entries: dict[str, dict[str, Any]] = {}
    for category in targets:
        requests = spec.get(category, {})
        if not isinstance(requests, dict):
            raise ValueError(f"{category} must map asset names to prompts.")
        entries[category] = {}
        for name, raw in requests.items():
            if not isinstance(name, str) or not name.strip() or "/" in name or "\\" in name or name in (".", ".."):
                raise ValueError(f"Invalid {category} asset name: {name!r}. Expected one file stem.")
            if not isinstance(raw, (str, dict)):
                raise ValueError(f"Expected a prompt or object for {category}.{name}.")
            if category in image_defaults:
                aspect, size = image_defaults[category]
                entry = _parse_media_entry(raw, default_aspect=aspect, default_size=size)
                if min(entry["size"]) < 1:
                    raise ValueError(f"Invalid image size for {category}.{name}.")
            elif category == "videos":
                entry = _video_entry(name, raw)
            else:
                entry = {"prompt": raw if isinstance(raw, str) else str(raw.get("prompt") or "")}
            if live and entry.get("ref_images"):
                # Check reference bytes before issuing any billable calls. Replacing a
                # file in place must change the recipe even if the pathname is stable.
                refs = entry["ref_images"]
                if not isinstance(refs, (list, tuple)) or len(refs) > 14:
                    raise ValueError(f"{category}.{name}.ref_images must contain at most 14 references.")
                entry["ref_sha256"] = []
                for ref in refs:
                    if isinstance(ref, (list, tuple)) and len(ref) == 2:
                        ref = ref[1]
                    if not isinstance(ref, (str, Path)):
                        raise ValueError(f"Expected a path or [role, path] in {category}.{name}.ref_images.")
                    entry["ref_sha256"].append(_sha256_file(Path(ref)))
            entries[category][name] = entry

    bible_hash = _input_hash(backend, bible_prompt)
    prior_bible = prev_manifest.get("style_bible", {})
    if live and not bible_prompt:
        # Do not pay for a style board or condition new swatches on a previous project's aesthetic.
        report["style_bible"] = {"skipped": True}
    elif prior_bible.get("input_sha256") == bible_hash and _matches(bible_path, prior_bible.get("sha256")):
        report["style_bible"] = {**prior_bible, "path": str(bible_path), "cached": True}
    elif live:
        try:
            report["style_bible"] = generate_nb3_image(
                bible_prompt, bible_path, aspect_ratio="16:9", resize_to=(1024, 576), fmt="JPEG", quality=85
            )
        except Exception as exc:
            return {**report, "ok": False, "errors": [f"style_bible failed: {exc}"]}
    else:
        report["style_bible"] = synthesize_local_image(
            "style_bible", bible_prompt, bible_path, size=(640, 360), fmt="JPEG", quality=84
        )
    report["style_bible"]["input_sha256"] = bible_hash

    def build_asset(category: str, name: str, entry: dict[str, Any]) -> dict[str, Any]:
        folder, suffix = targets[category]
        path = folder / f"{name}{suffix}"
        prompt = entry["prompt"]
        previous = (prev_manifest.get(category) or {}).get(name, {})
        dependency = None
        if category == "swatches" and live and bible_prompt and not entry["ref_images"]:
            dependency = report["style_bible"]["sha256"]
        elif category == "domes":
            dependency = dome_quality
        key = _input_hash(backend, category, name, entry, dependency)
        cached_path = path
        if category == "audio" and not live and previous.get("mime") == "audio/wav":
            cached_path = path.with_suffix(".wav")
        if previous.get("input_sha256") == key and _matches(cached_path, previous.get("sha256")):
            return {**previous, "path": str(cached_path), "cached": True}

        if category == "videos":
            duration = entry["duration_sec"]
            omni_kw = {
                "resolution": entry.get("resolution", "720p"),
                "aspect_ratio": entry.get("aspect_ratio", "16:9"),
                "first_frame": entry.get("first_frame"),
                "keep_audio": entry.get("keep_audio", False),
            }
            if entry["mode"] == "shot":
                hold = entry["hold_sec"]
                res = (
                    generate_omni_video(
                        prompt,
                        path,
                        duration_sec=duration,
                        width=720,
                        hold_sec=hold,
                        last_frame=entry.get("last_frame"),
                        ref_images=entry.get("ref_images") or None,
                        **omni_kw,
                    )
                    if live
                    else _local_shot(path, duration, hold)
                )
                res.update(direction=prompt, duration_sec=duration, hold_sec=hold)
            else:
                res = (
                    generate_omni_loop(prompt, path, duration_sec=duration, width=720, **omni_kw)
                    if live
                    else synthesize_local_video_loop(name, prompt, path)
                )
            res["mode"] = entry["mode"]
        elif category == "audio":
            res = (
                generate_lyria_loop(prompt, path, loop_sec=18.0)
                if live
                else synthesize_local_audio_loop(name, prompt, path)
            )
        elif category == "plates":
            if live:
                res = _generate_plate_cutout(entry, path)
            else:
                res = synthesize_local_plate(name, prompt, path, size=entry["size"])
        elif category == "domes":
            if live:
                res = generate_nb3_image(
                    prompt,
                    path,
                    aspect_ratio=entry["aspect_ratio"],
                    ref_images=entry["ref_images"],
                    resize_to=entry["size"],
                    image_size="2K" if max(entry["size"]) > 1024 else "1K",
                    fmt="WEBP",
                    quality=dome_quality,
                )
            else:
                res = synthesize_local_image(name, prompt, path, size=entry["size"], fmt="WEBP", quality=dome_quality)
            make_equirect_seamless(path, quality=dome_quality)
            res["seamless_v2"] = True
            res["bytes"] = path.stat().st_size
            res["sha256"] = _sha256_file(path)
        elif live:
            full_prompt = (
                f"{prompt}\nMake a tileable surface map. Look straight at the surface and fill the frame. "
                "Carry the grain and its scale across opposite edges. Use even diffuse light so that a renderer "
                "can supply shadows and highlights later. Leave out labels, borders and sample objects."
            )
            res = generate_nb3_image(
                full_prompt,
                path,
                aspect_ratio=entry["aspect_ratio"],
                ref_images=entry["ref_images"] or ([("material", bible_path)] if bible_prompt else None),
                resize_to=entry["size"],
                image_size="2K" if max(entry["size"]) >= 1024 else "1K",
                fmt="PNG",
            )
        else:
            res = synthesize_local_image(name, prompt, path, size=entry["size"], fmt="PNG")
        if res.get("skipped") and category == "videos":
            raise ValueError("Local videos require FFmpeg with the libvpx-vp9 encoder.")
        if not res.get("ok"):
            raise ValueError(res.get("error") or "Could not generate requested asset.")
        res["input_sha256"] = key
        return res

    def build_request(category: str, name: str, entry: dict[str, Any]) -> dict[str, Any]:
        if category != "plates":
            return build_asset(category, name, entry)
        # A damaged relief map should not trigger another paid cutout generation.
        strength = entry["relief_strength"]
        plate = build_asset(category, name, {k: v for k, v in entry.items() if k != "relief_strength"})
        maps = {kind: plates_relief_dir / f"{name}_{kind}.png" for kind in ("normal", "depth", "roughness", "ao")}
        key = _input_hash(plate["sha256"], strength, plate_perception)
        if plate.get("relief_input_sha256") != key or not all(
            _matches(path, plate.get("relief_sha256", {}).get(kind)) for kind, path in maps.items()
        ):
            relief = dstack_darkroom.extract_relief_maps(
                plate["path"],
                plates_relief_dir,
                prefix=name,
                strength=strength,
                backend="gemini" if plate_perception else "local",
                image_size="1K" if max(entry["size"]) <= 1280 else "2K",
                thinking_level="medium",
            )
            plate["size"] = relief["size"]
            plate["relief_backend"] = relief.get("backend")
            plate["relief_energy"] = relief["relief_energy"]
            plate["relief_input_sha256"] = key
            plate["relief_sha256"] = {kind: _sha256_file(path) for kind, path in maps.items()}
        for kind, path in maps.items():
            plate[f"{kind}_path"] = str(path)
        return plate

    errors = []
    with ThreadPoolExecutor(max_workers=6 if live else 1) as pool:
        futures = {
            pool.submit(build_request, category, name, entry): (category, name)
            for category, requests in entries.items()
            for name, entry in requests.items()
        }
        for fut in as_completed(futures):
            category, name = futures[fut]
            try:
                report[category][name] = fut.result()
            except Exception as exc:
                errors.append(f"{category}.{name} failed: {exc}")

    # Never publish a partial bundle or pick a stale file left by a failed request.
    if errors:
        return {**report, "ok": False, "errors": sorted(errors)}
    try:
        report["pbr"], pbr_paths = _build_world_pbr(
            report["swatches"],
            pbr_dir,
            prev_manifest.get("pbr", {}),
            size=pbr_size,
            perception=pbr_perception,
            sdk=vstudio_sdk is not None,
        )
    except Exception as exc:
        return {**report, "ok": False, "errors": [f"pbr failed: {exc}"]}

    # Pack only outputs from this request, in specification order.
    bundle_payload: dict[str, Any] = {
        "bundleMode": bundle_mode,
        "pbr": {},
        "domes": {},
        "plates": {},
        "videos": {},
        "audio": {},
    }

    def _to_data_uri(fp: Path, mime: str) -> str:
        return f"data:{mime};base64," + base64.b64encode(fp.read_bytes()).decode("ascii")

    def _encode_webp_uri(fp: Path, *, albedo: bool) -> str:
        with Image.open(fp) as raw:
            conv = raw.convert("RGBA" if albedo else "RGB")
            buf = io.BytesIO()
            conv.save(buf, format="WEBP", quality=82 if albedo else 76)
        return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode("ascii")

    def _pack_asset(fp: Path, mime: str) -> str:
        if bundle_mode == "assets":
            return quote(fp.resolve().relative_to(proj).as_posix())
        return _to_data_uri(fp, mime)

    for name in entries["swatches"]:
        bundle_payload["pbr"][name] = {
            kind: _pack_asset(path, "image/png" if path.suffix == ".png" else "image/webp")
            for kind, path in pbr_paths[name].items()
        }

    for name in entries["plates"]:
        plate = report["plates"][name]
        width, height = plate["size"]
        record: dict[str, Any] = {"width": width, "height": height}
        for kind in ("albedo", "normal", "depth", "roughness", "ao"):
            path = Path(plate["path" if kind == "albedo" else f"{kind}_path"])
            if bundle_mode == "assets":
                record[kind] = _pack_asset(path, "image/png")
            else:
                record[kind] = _encode_webp_uri(path, albedo=kind == "albedo")
        bundle_payload["plates"][name] = record

    for category, mime in (("domes", "image/webp"), ("videos", "video/webm"), ("audio", "audio/mpeg")):
        for name in entries[category]:
            asset = report[category][name]
            bundle_payload[category][name] = _pack_asset(Path(asset["path"]), asset.get("mime") or mime)

    for name, video in entries["videos"].items():
        if video["mode"] == "shot":
            bundle_payload.setdefault("videoShots", {})[name] = {
                "durationSec": video["duration_sec"] + video["hold_sec"],
                "holdSec": video["hold_sec"],
            }

    media_js = proj / "media_bundle.js"
    media_js.write_text(
        "window.__DSTACK_MEDIA__ = " + json.dumps(bundle_payload, separators=(",", ":")) + ";\n",
        encoding="utf-8",
    )
    report["media_bundle_js"] = str(media_js)
    report["media_bundle_bytes"] = media_js.stat().st_size
    report["media_bundle_sha256"] = _sha256_file(media_js)

    manifest_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
