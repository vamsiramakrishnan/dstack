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
import os
import random
import shutil
import struct
import subprocess
import sys
import wave
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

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
    return hashlib.sha256(path.read_bytes()).hexdigest()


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
    explicit_roles = [f"Image {idx}={role}" for idx, (role, _) in enumerate(resolved_refs, start=1) if role != "reference"]
    if explicit_roles and "[role=" not in text_prompt and "IMAGE " not in text_prompt:
        text_prompt = f"[Reference roles: {', '.join(explicit_roles)}]\n{text_prompt}"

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


def make_equirect_seamless(img_path: str | Path) -> None:
    """Smoothstep-blend left/right horizontal wrap margin of a cyclorama so 360-degree orbit has zero seam or band."""
    p = Path(img_path)
    im = Image.open(p).convert("RGB")
    w, h = im.size
    blend_w = max(24, w // 7)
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
    shifted.save(p, format=fmt, quality=88 if fmt == "WEBP" else 84)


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


def generate_omni_loop(
    prompt: str,
    out_webm: str | Path,
    *,
    duration_sec: int = 4,
    width: int = 480,
) -> dict[str, Any]:
    """Generate an organic ambient clip with Gemini Omni 1.2 Flash (v1beta) and crossfade-loop it seamlessly into compact WebM."""
    out_p = Path(out_webm)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    raw_mp4 = out_p.with_suffix(".raw.mp4")

    client = _get_genai_client(timeout_sec=420, api_version="v1beta")
    interaction = client.interactions.create(
        model="gemini-omni-1.2-flash",
        input=[{"type": "text", "text": prompt}],
        response_format={
            "type": "video",
            "delivery": "uri",
            "aspect_ratio": "16:9",
            "duration": f"{max(3, min(8, int(duration_sec)))}s",
            "resolution": "360p",
        },
    )
    out_vid = getattr(interaction, "output_video", None)
    vid_uri = getattr(out_vid, "uri", None) if out_vid else None
    vid_data = getattr(out_vid, "data", None) if out_vid else None
    if not vid_uri and not vid_data:
        for st in (getattr(interaction, "steps", None) or []):
            for part in (getattr(st, "content", None) or []):
                if getattr(part, "type", "") == "video":
                    vid_uri = vid_uri or getattr(part, "uri", None)
                    vid_data = vid_data or getattr(part, "data", None)
    if vid_data:
        raw_mp4.write_bytes(base64.b64decode(vid_data) if isinstance(vid_data, str) else bytes(vid_data))
    elif vid_uri:
        video_bytes = client.files.download(file=vid_uri)
        raw_mp4.write_bytes(video_bytes)
    else:
        raise RuntimeError("No output_video returned from gemini-omni-1.2-flash")

    xfade_d = 1.0
    body_d = max(2.0, float(duration_sec) - xfade_d)
    vf = (
        f"[0:v]scale={width}:-2:flags=lanczos,fps=20,split[main][head];"
        f"[main]trim=start={xfade_d}:end={duration_sec},setpts=PTS-STARTPTS[m];"
        f"[head]trim=start=0:end={xfade_d},setpts=PTS-STARTPTS[h];"
        f"[m][h]xfade=transition=fade:duration={xfade_d}:offset={max(0.5, body_d - xfade_d)}[v]"
    )
    cmd = [
        "ffmpeg", "-y", "-i", str(raw_mp4),
        "-filter_complex", vf,
        "-map", "[v]", "-an",
        "-c:v", "libvpx-vp9", "-b:v", "260k", "-crf", "36",
        str(out_p),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(raw_mp4),
                "-vf", f"scale={width}:-2:flags=lanczos,fps=20",
                "-an", "-c:v", "libvpx-vp9", "-b:v", "260k", "-crf", "36",
                str(out_p),
            ],
            check=True,
            capture_output=True,
        )
    raw_mp4.unlink(missing_ok=True)
    return {
        "ok": True,
        "backend": "gemini",
        "provider": "gemini-developer-api",
        "model": "gemini-omni-1.2-flash",
        "usage": _extract_usage(interaction),
        "path": str(out_p),
        "bytes": out_p.stat().st_size,
        "sha256": _sha256_file(out_p),
    }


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


def _generate_plate_cutout(
    name: str,
    entry: dict[str, Any],
    plate_path: Path,
    plates_relief_dir: Path,
    *,
    perception: bool = False,
) -> dict[str, Any]:
    """Generate a transparent RGBA NB3 relief plate (with opaque fallback keying) + normal/depth/ao/roughness maps."""
    import dstack_darkroom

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
    relief = dstack_darkroom.extract_relief_maps(
        plate_path,
        plates_relief_dir,
        prefix=name,
        strength=entry["relief_strength"],
        backend="gemini" if perception else "local",
        image_size="1K" if max(target_size) <= 1280 else "2K",
        thinking_level="medium",
    )
    res["has_alpha"] = True
    res["size"] = relief["size"]
    res["normal_path"] = relief["normal_path"]
    res["depth_path"] = relief["depth_path"]
    res["roughness_path"] = relief["roughness_path"]
    res["ao_path"] = relief.get("ao_path")
    res["relief_backend"] = relief.get("backend")
    res["relief_energy"] = relief["relief_energy"]
    return res


def _img_matches_size(path: Path, expected: tuple[int, int] | None) -> bool:
    if not expected or not path.is_file():
        return path.is_file()
    try:
        with Image.open(path) as im:
            return im.size == tuple(expected)
    except Exception:
        return False


def build_world_media_kit(
    project_dir: str | Path,
    spec: dict[str, Any],
    *,
    backend: str = "local",
    force: bool = False,
) -> dict[str, Any]:
    """Build a self-contained or external-asset PBR + Cyclorama + Relief Plate + Video + Audio world media kit."""
    import dstack_darkroom

    if backend not in ("local", "gemini"):
        raise ValueError(f"Unsupported world-media backend {backend!r}; choose 'local' or 'gemini'.")

    vstudio_sdk = _resolve_vstudio_sdk_dir()

    bundle_mode = str(spec.get("bundle_mode") or "inline").strip().lower()
    if bundle_mode not in ("inline", "assets"):
        raise ValueError(f"Unsupported bundle_mode {bundle_mode!r}; choose 'inline' or 'assets'.")
    pbr_size = int(spec.get("pbr_size") or 256)
    pbr_perception = bool(spec.get("pbr_perception", False)) and backend == "gemini"
    plate_perception = bool(spec.get("plate_perception", False)) and backend == "gemini"
    dome_quality = int(spec.get("dome_quality") or 88)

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
        "bundle_mode": bundle_mode,
        "provider": "gemini-developer-api" if backend == "gemini" else "local-deterministic",
        "vstudio_sdk_resolved": vstudio_sdk is not None,
        "project_dir": str(proj),
        "pbr": {},
        "domes": {},
        "plates": {},
        "videos": {},
        "audio": {},
    }

    bible_prompt = spec.get("style_bible_prompt") or (
        "Architectural physical-computing atelier style bible: honed warm Jura limestone, "
        "quarter-sawn steamed beechwood, brushed horological brass, bead-blasted charcoal aluminum, "
        "and 300gsm cold-press cotton rag paper under raking north-window daylight. No text."
    )
    bible_path = assets_dir / "style_bible.jpg"
    if not force and prev_manifest.get("style_bible") and bible_path.is_file() and bible_path.stat().st_size > 512:
        report["style_bible"] = {**prev_manifest["style_bible"], "cached": True}
    elif backend == "local":
        report["style_bible"] = synthesize_local_image(
            "style_bible", bible_prompt, bible_path, size=(640, 360), fmt="JPEG", quality=84
        )
    else:
        report["style_bible"] = generate_nb3_image(
            bible_prompt, bible_path, aspect_ratio="16:9", resize_to=(1024, 576), fmt="JPEG", quality=85
        )

    swatch_specs: dict[str, Any] = spec.get("swatches", {})
    dome_specs: dict[str, Any] = spec.get("domes", {})
    plate_specs: dict[str, Any] = spec.get("plates", {})
    video_specs: dict[str, Any] = spec.get("videos", {})
    audio_specs: dict[str, Any] = spec.get("audio", {})

    swatch_files: list[str] = []
    if backend == "local":
        for name, raw_sw in swatch_specs.items():
            s_entry = _parse_media_entry(raw_sw, default_aspect="1:1", default_size=(256, 256))
            sw_p = swatches_dir / f"{name}.png"
            if not force and sw_p.is_file() and prev_manifest and _img_matches_size(sw_p, s_entry["size"]):
                swatch_files.append(str(sw_p))
            else:
                res = synthesize_local_image(name, s_entry["prompt"], sw_p, size=s_entry["size"] or (256, 256), fmt="PNG")
                swatch_files.append(res["path"])

        for name, raw_dm in dome_specs.items():
            d_entry = _parse_media_entry(raw_dm, default_aspect="16:9", default_size=(640, 360))
            dm_p = domes_dir / f"{name}.webp"
            prev_dm = (prev_manifest.get("domes") or {}).get(name) or {}
            if not force and dm_p.is_file() and prev_dm.get("seamless_v2") and _img_matches_size(dm_p, d_entry["size"]):
                report["domes"][name] = prev_dm
            else:
                res = synthesize_local_image(name, d_entry["prompt"], dm_p, size=d_entry["size"] or (640, 360), fmt="WEBP", quality=dome_quality)
                make_equirect_seamless(dm_p)
                res["seamless_v2"] = True
                res["bytes"] = dm_p.stat().st_size
                res["sha256"] = _sha256_file(dm_p)
                report["domes"][name] = res

        for name, raw_pl in plate_specs.items():
            p_entry = _parse_media_entry(raw_pl, default_aspect="3:4", default_size=(384, 512))
            pl_p = plates_dir / f"{name}.png"
            prev_pl = (prev_manifest.get("plates") or {}).get(name) or {}
            if (
                not force
                and pl_p.is_file()
                and prev_pl.get("ok")
                and _img_matches_size(pl_p, p_entry["size"])
                and Path(str(prev_pl.get("normal_path") or "")).is_file()
                and Path(str(prev_pl.get("depth_path") or "")).is_file()
            ):
                report["plates"][name] = prev_pl
            else:
                res = synthesize_local_plate(name, p_entry["prompt"], pl_p, size=p_entry["size"] or (384, 512))
                relief = dstack_darkroom.extract_relief_maps(
                    pl_p,
                    plates_relief_dir,
                    prefix=name,
                    strength=p_entry["relief_strength"],
                    backend="local",
                )
                res["size"] = relief["size"]
                res["normal_path"] = relief["normal_path"]
                res["depth_path"] = relief["depth_path"]
                res["roughness_path"] = relief["roughness_path"]
                res["ao_path"] = relief.get("ao_path")
                res["relief_backend"] = relief.get("backend")
                res["relief_energy"] = relief["relief_energy"]
                report["plates"][name] = res

        for name, vid_prompt in video_specs.items():
            vp = video_dir / f"{name}.webm"
            prev_vid = (prev_manifest.get("videos") or {}).get(name) or {}
            if not force and vp.is_file() and prev_vid.get("ok"):
                report["videos"][name] = prev_vid
            else:
                report["videos"][name] = synthesize_local_video_loop(name, vid_prompt, vp)

        for name, aud_prompt in audio_specs.items():
            ap = audio_dir / f"{name}.mp3"
            prev_aud = (prev_manifest.get("audio") or {}).get(name) or {}
            prev_path = Path(prev_aud["path"]) if prev_aud.get("path") else ap
            if not force and prev_aud.get("ok") and prev_path.is_file():
                report["audio"][name] = prev_aud
            else:
                report["audio"][name] = synthesize_local_audio_loop(name, aud_prompt, ap, loop_sec=4.0)
    else:
        futures: dict[Any, tuple[str, str]] = {}
        with ThreadPoolExecutor(max_workers=6) as pool:
            default_sw_sz = (max(512, pbr_size), max(512, pbr_size))
            for name, raw_sw in swatch_specs.items():
                s_entry = _parse_media_entry(raw_sw, default_aspect="1:1", default_size=default_sw_sz)
                sw_sz = s_entry["size"] or default_sw_sz
                sw_p = swatches_dir / f"{name}.png"
                if not force and prev_manifest and sw_p.is_file() and sw_p.stat().st_size > 1024 and _img_matches_size(sw_p, sw_sz):
                    swatch_files.append(str(sw_p))
                    continue
                full_p = (
                    f"Flat, shadow-free, straight-down orthographic macro material texture swatch: {s_entry['prompt']}. "
                    "Uniform overcast studio illumination, zero directional cast shadows, zero specular glare, "
                    "100% seamless edge-to-edge surface grain, zero perspective, zero text, zero objects."
                )
                futures[pool.submit(
                    generate_nb3_image,
                    full_p,
                    sw_p,
                    aspect_ratio=s_entry["aspect_ratio"] or "1:1",
                    ref_image_path=None if s_entry["ref_images"] else bible_path,
                    ref_images=s_entry["ref_images"],
                    resize_to=sw_sz,
                    image_size="2K" if max(sw_sz) >= 1024 else "1K",
                    fmt="PNG",
                )] = ("swatch", name)

            for name, raw_dm in dome_specs.items():
                d_entry = _parse_media_entry(raw_dm, default_aspect="16:9", default_size=(1024, 512))
                dm_sz = d_entry["size"] or (1024, 512)
                dm_p = domes_dir / f"{name}.webp"
                prev_dm = (prev_manifest.get("domes") or {}).get(name) or {}
                if not force and dm_p.is_file() and prev_dm.get("seamless_v2") and _img_matches_size(dm_p, dm_sz):
                    report["domes"][name] = prev_dm
                    continue
                futures[pool.submit(
                    generate_nb3_image,
                    d_entry["prompt"],
                    dm_p,
                    aspect_ratio=d_entry["aspect_ratio"] or "16:9",
                    ref_images=d_entry["ref_images"],
                    resize_to=dm_sz,
                    image_size="2K" if max(dm_sz) > 1024 else "1K",
                    fmt="WEBP",
                    quality=dome_quality,
                )] = ("dome", name)

            for name, raw_pl in plate_specs.items():
                p_entry = _parse_media_entry(raw_pl, default_aspect="3:4", default_size=(512, 680))
                pl_sz = p_entry["size"] or (512, 680)
                pl_p = plates_dir / f"{name}.png"
                prev_pl = (prev_manifest.get("plates") or {}).get(name) or {}
                relief_ok = (not plate_perception) or (
                    prev_pl.get("relief_backend") == "gemini-nano-banana-3"
                    and Path(str(prev_pl.get("ao_path") or "")).is_file()
                )
                if (
                    not force
                    and pl_p.is_file()
                    and pl_p.stat().st_size > 1024
                    and prev_pl.get("ok")
                    and _img_matches_size(pl_p, pl_sz)
                    and Path(str(prev_pl.get("normal_path") or "")).is_file()
                    and Path(str(prev_pl.get("depth_path") or "")).is_file()
                    and relief_ok
                ):
                    report["plates"][name] = prev_pl
                    continue
                futures[pool.submit(
                    _generate_plate_cutout,
                    name,
                    p_entry,
                    pl_p,
                    plates_relief_dir,
                    perception=plate_perception,
                )] = ("plate", name)

            for name, vid_prompt in video_specs.items():
                vp = video_dir / f"{name}.webm"
                prev_vid = (prev_manifest.get("videos") or {}).get(name) or {}
                if not force and vp.is_file() and vp.stat().st_size > 1024 and prev_vid.get("ok"):
                    report["videos"][name] = prev_vid
                    continue
                futures[pool.submit(
                    generate_omni_loop,
                    vid_prompt,
                    vp,
                    duration_sec=4,
                    width=448,
                )] = ("video", name)

            for name, aud_prompt in audio_specs.items():
                ap = audio_dir / f"{name}.mp3"
                prev_aud = (prev_manifest.get("audio") or {}).get(name) or {}
                if not force and ap.is_file() and ap.stat().st_size >= 16384 and prev_aud.get("ok"):
                    report["audio"][name] = prev_aud
                    continue
                futures[pool.submit(
                    generate_lyria_loop,
                    aud_prompt,
                    ap,
                    loop_sec=18.0,
                )] = ("audio", name)

            for fut in as_completed(futures):
                kind, name = futures[fut]
                try:
                    res = fut.result()
                    if kind == "swatch":
                        swatch_files.append(res["path"])
                    elif kind == "dome":
                        make_equirect_seamless(res["path"])
                        res["seamless_v2"] = True
                        res["bytes"] = Path(res["path"]).stat().st_size
                        res["sha256"] = _sha256_file(Path(res["path"]))
                        report["domes"][name] = res
                    elif kind == "plate":
                        report["plates"][name] = res
                    elif kind == "video":
                        report["videos"][name] = res
                    elif kind == "audio":
                        report["audio"][name] = res
                except Exception as e:
                    report.setdefault("warnings", []).append(f"{kind}:{name} failed: {e}")

    # 3. Build seamless Albedo + Normal + Depth + AO + Roughness PBR maps
    def _find_pbr_map(mat_name: str, kind: str) -> Path | None:
        ext_order = (".webp", ".png") if kind == "albedo" else (".png", ".webp")
        for ext in ext_order:
            cand = pbr_dir / f"{mat_name}_{kind}{ext}"
            if cand.is_file():
                return cand
        return None

    prev_pbr = prev_manifest.get("pbr") or {}
    if pbr_perception:
        all_pbr_exist = bool(swatch_specs) and all(
            (pbr_dir / f"{n}_albedo.webp").is_file()
            and (pbr_dir / f"{n}_normal.png").is_file()
            and (pbr_dir / f"{n}_roughness.png").is_file()
            and (pbr_dir / f"{n}_ao.png").is_file()
            and (pbr_dir / f"{n}_depth.png").is_file()
            for n in swatch_specs
        )
        cache_pbr_ok = (
            not force
            and all_pbr_exist
            and prev_pbr.get("ok")
            and prev_pbr.get("provider") == "gemini-nb3-perception"
            and int(prev_pbr.get("size") or 0) == pbr_size
        )
        if cache_pbr_ok:
            report["pbr"] = prev_pbr
        elif swatch_files:
            report["pbr"] = _build_pbr_from_perception(sorted(swatch_files), pbr_dir, size=pbr_size, backend="gemini")
    else:
        all_pbr_exist = bool(swatch_specs) and all(
            _find_pbr_map(n, "albedo") is not None
            and _find_pbr_map(n, "normal") is not None
            and _find_pbr_map(n, "roughness") is not None
            for n in swatch_specs
        )
        size_matches = True
        if swatch_specs and all_pbr_exist:
            first_alb = _find_pbr_map(next(iter(swatch_specs)), "albedo")
            size_matches = first_alb is not None and _img_matches_size(first_alb, (pbr_size, pbr_size))
        if not force and all_pbr_exist and size_matches and prev_pbr.get("ok"):
            report["pbr"] = prev_pbr
        elif swatch_files:
            if vstudio_sdk is not None:
                from visual_essay_sdk import materials as vs_materials

                pbr_manifest = vs_materials.batch_build_pbr(
                    sorted(swatch_files),
                    pbr_dir,
                    size=pbr_size,
                    normal_strength=2.5,
                    fmt="webp",
                )
                pbr_manifest["provider"] = "visual_essay_sdk.materials"
                for wp in pbr_dir.glob("*.webp"):
                    im = Image.open(wp)
                    im.save(wp, format="WEBP", quality=76)
                report["pbr"] = pbr_manifest
            else:
                report["pbr"] = _fallback_build_pbr(sorted(swatch_files), pbr_dir, size=pbr_size)

    # 4. Pack window.__DSTACK_MEDIA__ JS payload (either inline base64 or sibling assets/ relative URLs)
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

    def _encode_webp_uri(fp: Path, *, quality: int = 78, rgba: bool = False) -> tuple[str, int, int]:
        with Image.open(fp) as raw:
            conv = raw.convert("RGBA" if rgba else "RGB")
            w_px, h_px = conv.size
            buf = io.BytesIO()
            conv.save(buf, format="WEBP", quality=quality)
        return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode("ascii"), w_px, h_px

    def _pack_asset(fp: Path, mime: str, *, webp_q: int | None = None, rgba: bool = False) -> str:
        if bundle_mode == "assets":
            return fp.resolve().relative_to(proj).as_posix()
        if webp_q is not None:
            return _encode_webp_uri(fp, quality=webp_q, rgba=rgba)[0]
        return _to_data_uri(fp, mime)

    for name in swatch_specs:
        alb = _find_pbr_map(name, "albedo")
        nrm = _find_pbr_map(name, "normal")
        rgh = _find_pbr_map(name, "roughness")
        if alb and nrm and rgh:
            rec_pbr: dict[str, str] = {
                "albedo": _pack_asset(alb, "image/png" if alb.suffix == ".png" else "image/webp"),
                "normal": _pack_asset(nrm, "image/png" if nrm.suffix == ".png" else "image/webp"),
                "roughness": _pack_asset(rgh, "image/png" if rgh.suffix == ".png" else "image/webp"),
            }
            ao_p = _find_pbr_map(name, "ao")
            dpt_p = _find_pbr_map(name, "depth")
            if ao_p:
                rec_pbr["ao"] = _pack_asset(ao_p, "image/png" if ao_p.suffix == ".png" else "image/webp")
            if dpt_p:
                rec_pbr["depth"] = _pack_asset(dpt_p, "image/png" if dpt_p.suffix == ".png" else "image/webp")
            bundle_payload["pbr"][name] = rec_pbr

    for name in dome_specs:
        dp = domes_dir / f"{name}.webp"
        if dp.is_file():
            bundle_payload["domes"][name] = _pack_asset(dp, "image/webp")

    for name in plate_specs:
        pl_meta = report["plates"].get(name) or {}
        alb_p = Path(str(pl_meta.get("path") or (plates_dir / f"{name}.png")))
        nrm_p = Path(str(pl_meta.get("normal_path") or (plates_relief_dir / f"{name}_normal.png")))
        dpt_p = Path(str(pl_meta.get("depth_path") or (plates_relief_dir / f"{name}_depth.png")))
        rgh_p = Path(str(pl_meta.get("roughness_path") or (plates_relief_dir / f"{name}_roughness.png")))
        ao_p = Path(str(pl_meta.get("ao_path") or (plates_relief_dir / f"{name}_ao.png")))
        if alb_p.is_file() and nrm_p.is_file() and dpt_p.is_file() and rgh_p.is_file():
            if bundle_mode == "assets":
                with Image.open(alb_p) as im_sz:
                    pw, ph = im_sz.size
                rec_plate: dict[str, Any] = {
                    "width": pw,
                    "height": ph,
                    "albedo": alb_p.resolve().relative_to(proj).as_posix(),
                    "normal": nrm_p.resolve().relative_to(proj).as_posix(),
                    "depth": dpt_p.resolve().relative_to(proj).as_posix(),
                    "roughness": rgh_p.resolve().relative_to(proj).as_posix(),
                }
                if ao_p.is_file():
                    rec_plate["ao"] = ao_p.resolve().relative_to(proj).as_posix()
            else:
                alb_uri, pw, ph = _encode_webp_uri(alb_p, quality=82, rgba=True)
                nrm_uri, _, _ = _encode_webp_uri(nrm_p, quality=76, rgba=False)
                dpt_uri, _, _ = _encode_webp_uri(dpt_p, quality=76, rgba=False)
                rgh_uri, _, _ = _encode_webp_uri(rgh_p, quality=76, rgba=False)
                rec_plate = {
                    "width": pw,
                    "height": ph,
                    "albedo": alb_uri,
                    "normal": nrm_uri,
                    "depth": dpt_uri,
                    "roughness": rgh_uri,
                }
                if ao_p.is_file():
                    rec_plate["ao"] = _encode_webp_uri(ao_p, quality=76, rgba=False)[0]
            bundle_payload["plates"][name] = rec_plate

    for name in video_specs:
        vp = video_dir / f"{name}.webm"
        if vp.is_file():
            bundle_payload["videos"][name] = _pack_asset(vp, "video/webm")

    for name in audio_specs:
        aud_meta = report["audio"].get(name) or {}
        aud_path = Path(aud_meta["path"]) if aud_meta.get("path") else (audio_dir / f"{name}.mp3")
        aud_mime = str(aud_meta.get("mime") or ("audio/wav" if aud_path.suffix.lower() == ".wav" else "audio/mpeg"))
        if aud_path.is_file():
            bundle_payload["audio"][name] = _pack_asset(aud_path, aud_mime)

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
