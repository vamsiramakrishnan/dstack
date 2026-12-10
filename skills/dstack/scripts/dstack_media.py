#!/usr/bin/env python3
"""
dstack_media.py — First-Class 1P Google Generative Media & PBR World Pipeline for /dstack.

Bridges /dstack directly to sibling `visual-essay-studio` (`visual_essay_sdk.materials`, `audio`)
and `essay-gemini-art-director` (1P Google models ONLY: `gemini-nano-banana-3`,
`gemini-omni-1.2-flash`, `lyria-3.5` / `lyria-3-clip-preview`).

Generates:
1. Subject-derived `style_bible.png` + orthogonal macro craft swatches via Nano Banana 3,
   compiled into seamless Albedo + Sobel Normal + Roughness PBR maps via `visual_essay_sdk`.
2. Panoramic 360-degree cyclorama environment textures via Nano Banana 3.
3. Seamless crossfade-looped organic `THREE.VideoTexture` clips via Gemini Omni 1.2 Flash.
4. Seamless crossfade-looped `-20 LUFS` ambient music stems via Lyria 3.5 / Lyria 3 Clip.
5. Self-contained `window.__DSTACK_MEDIA__` bundle for zero-CDN playable 3D worlds.
"""

from __future__ import annotations

import base64
from concurrent.futures import ThreadPoolExecutor, as_completed
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any

from PIL import Image

VSTUDIO_SDK_DIR = Path("/home/antigravity/.gemini/skills/visual-essay-studio/sdk/python")
if VSTUDIO_SDK_DIR.is_dir() and str(VSTUDIO_SDK_DIR) not in sys.path:
    sys.path.insert(0, str(VSTUDIO_SDK_DIR))


def _get_genai_client(timeout_sec: int = 420, api_version: str | None = None):
    from google import genai
    from google.genai import types

    opts: dict[str, Any] = {"timeout": int(timeout_sec * 1000)}
    if api_version:
        opts["api_version"] = api_version
    return genai.Client(http_options=types.HttpOptions(**opts))


def generate_nb3_image(
    prompt: str,
    out_path: str | Path,
    *,
    aspect_ratio: str = "1:1",
    ref_image_path: str | Path | None = None,
    model: str = "gemini-nano-banana-3",
    resize_to: tuple[int, int] | None = None,
    fmt: str = "PNG",
    quality: int = 86,
) -> dict[str, Any]:
    """Generate an image with Nano Banana 3 (falling back to 2.1 only on model error)."""
    out_p = Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    client = _get_genai_client(timeout_sec=180)

    inputs: Any = prompt
    if ref_image_path and Path(ref_image_path).is_file():
        ref_bytes = Path(ref_image_path).read_bytes()
        ref_b64 = base64.b64encode(ref_bytes).decode("ascii")
        mime = "image/png" if str(ref_image_path).lower().endswith(".png") else "image/jpeg"
        inputs = [
            {"type": "image", "data": ref_b64, "mime_type": mime},
            {"type": "text", "text": prompt},
        ]

    last_err = None
    for candidate_model in (model, "gemini-nano-banana-2.1"):
        try:
            interaction = client.interactions.create(
                model=candidate_model,
                input=inputs,
                response_format={"type": "image", "aspect_ratio": aspect_ratio},
            )
            img_obj = interaction.output_image
            if not img_obj or not getattr(img_obj, "data", None):
                raise RuntimeError(f"Empty output_image from {candidate_model}")
            raw_bytes = base64.b64decode(img_obj.data)
            im = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
            if resize_to:
                im = im.resize(resize_to, Image.Resampling.LANCZOS)
            save_kwargs: dict[str, Any] = {}
            if fmt.upper() in ("JPEG", "WEBP"):
                save_kwargs["quality"] = quality
            im.save(out_p, format=fmt.upper(), **save_kwargs)
            return {"ok": True, "model": candidate_model, "path": str(out_p), "bytes": out_p.stat().st_size}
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
    shifted.save(p, format=fmt, quality=84)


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

    # Create seamless crossfaded muted WebM loop via ffmpeg (split clip and xfade tail->head)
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
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if proc.returncode != 0:
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(raw_mp4),
                "-vf", f"scale={width}:-2:flags=lanczos,fps=20",
                "-an", "-c:v", "libvpx-vp9", "-b:v", "260k", "-crf", "36",
                str(out_p),
            ],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    if raw_mp4.exists():
        raw_mp4.unlink()
    return {"ok": True, "model": "gemini-omni-1.2-flash", "path": str(out_p), "bytes": out_p.stat().st_size}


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

    client = _get_genai_client(timeout_sec=300, api_version="v1beta")
    used_model = None
    last_err = None
    for m_name in ("lyria-3-clip-preview", "lyria-3.5"):
        try:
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
            break
        except Exception as e:
            last_err = str(e)

    if not used_model or not raw_audio.exists():
        # Deterministic procedural stereo ambient bed fallback via visual_essay_sdk.audio
        from visual_essay_sdk import audio as vs_audio

        wav_tmp = out_p.with_suffix(".fallback.wav")
        vs_audio.synthesize_wav(str(wav_tmp), dur_sec=loop_sec, bpm=92.0, seed=424242)
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(wav_tmp), "-af", "loudnorm=I=-21:TP=-2.0:LRA=7", "-b:a", "80k", str(out_p)],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        wav_tmp.unlink(missing_ok=True)
        return {"ok": True, "model": "visual_essay_sdk.audio-fallback", "error": last_err, "path": str(out_p), "bytes": out_p.stat().st_size}

    # Master seamless equal-power acrossfade loop using 2 independent input readers (avoids asplit+acrossfade FIFO starvation)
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
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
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
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    raw_audio.unlink(missing_ok=True)
    return {"ok": True, "model": used_model, "path": str(out_p), "bytes": out_p.stat().st_size}


def build_world_media_kit(project_dir: str | Path, spec: dict[str, Any], *, force: bool = False) -> dict[str, Any]:
    """End-to-end parallel 1P generative media builder (Nano Banana 3 PBR + Cycloramas + Omni Video + Lyria Audio)."""
    from visual_essay_sdk import materials as vs_materials

    proj = Path(project_dir).resolve()
    assets_dir = proj / "assets"
    swatches_dir = assets_dir / "swatches"
    pbr_dir = assets_dir / "pbr"
    domes_dir = assets_dir / "domes"
    video_dir = assets_dir / "video"
    audio_dir = assets_dir / "audio"
    for d in (swatches_dir, pbr_dir, domes_dir, video_dir, audio_dir):
        d.mkdir(parents=True, exist_ok=True)

    prev_manifest: dict[str, Any] = {}
    manifest_path = assets_dir / "world_media_manifest.json"
    if manifest_path.is_file() and not force:
        try:
            prev_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception:
            prev_manifest = {}

    report: dict[str, Any] = {"ok": True, "project_dir": str(proj), "pbr": {}, "domes": {}, "videos": {}, "audio": {}}

    # 1. Master Style Bible first (locks cohesive color/material DNA for swatches)
    bible_prompt = spec.get("style_bible_prompt") or (
        "Architectural physical-computing atelier style bible: honed warm Jura limestone, "
        "quarter-sawn steamed beechwood, brushed horological brass, bead-blasted charcoal aluminum, "
        "and 300gsm cold-press cotton rag paper under raking north-window daylight. No text."
    )
    bible_path = assets_dir / "style_bible.jpg"
    if not force and bible_path.is_file() and bible_path.stat().st_size > 1024:
        report["style_bible"] = prev_manifest.get("style_bible") or {
            "ok": True, "model": "gemini-nano-banana-3", "path": str(bible_path), "bytes": bible_path.stat().st_size, "cached": True
        }
    else:
        report["style_bible"] = generate_nb3_image(
            bible_prompt, bible_path, aspect_ratio="16:9", resize_to=(1024, 576), fmt="JPEG", quality=85
        )

    # 2. Fan out Swatches (NB3), Cyclorama Domes (NB3), Omni Video Loops, and Lyria Stems in parallel!
    futures: dict[Any, tuple[str, str]] = {}
    swatch_specs: dict[str, str] = spec.get("swatches", {})
    dome_specs: dict[str, str] = spec.get("domes", {})
    video_specs: dict[str, str] = spec.get("videos", {})
    audio_specs: dict[str, str] = spec.get("audio", {})

    swatch_files: list[str] = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        for name, sw_prompt in swatch_specs.items():
            sw_p = swatches_dir / f"{name}.png"
            if not force and sw_p.is_file() and sw_p.stat().st_size > 1024:
                swatch_files.append(str(sw_p))
                continue
            full_p = (
                f"Flat, shadow-free, straight-down orthographic macro material texture swatch: {sw_prompt}. "
                "Uniform diffuse studio illumination, edge-to-edge seamless surface grain, zero perspective, zero text, zero objects."
            )
            futures[pool.submit(
                generate_nb3_image,
                full_p,
                sw_p,
                aspect_ratio="1:1",
                ref_image_path=bible_path,
                resize_to=(512, 512),
                fmt="PNG",
            )] = ("swatch", name)

        for name, dm_prompt in dome_specs.items():
            dm_p = domes_dir / f"{name}.webp"
            prev_dm = (prev_manifest.get("domes") or {}).get(name) or {}
            if not force and dm_p.is_file() and prev_dm.get("seamless_v2"):
                report["domes"][name] = prev_dm
                continue
            futures[pool.submit(
                generate_nb3_image,
                dm_prompt,
                dm_p,
                aspect_ratio="16:9",
                resize_to=(1280, 720),
                fmt="WEBP",
                quality=80,
            )] = ("dome", name)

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
            if (
                not force
                and ap.is_file()
                and ap.stat().st_size >= 16384
                and prev_aud.get("ok")
                and "fallback" not in str(prev_aud.get("model", ""))
            ):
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
                    report["domes"][name] = res
                elif kind == "video":
                    report["videos"][name] = res
                elif kind == "audio":
                    report["audio"][name] = res
            except Exception as e:
                report.setdefault("warnings", []).append(f"{kind}:{name} failed: {e}")

    # 3. Synthesize seamless Albedo + Sobel Tangent-Space Normal + Bounded Roughness PBR maps via visual_essay_sdk!
    pbr_size = int(spec.get("pbr_size") or 256)
    all_pbr_exist = swatch_specs and all(
        (pbr_dir / f"{n}_albedo.webp").is_file()
        and (pbr_dir / f"{n}_normal.webp").is_file()
        and (pbr_dir / f"{n}_roughness.webp").is_file()
        for n in swatch_specs
    )
    if not force and all_pbr_exist and (prev_manifest.get("pbr") or {}).get("ok"):
        report["pbr"] = prev_manifest["pbr"]
    elif swatch_files:
        pbr_manifest = vs_materials.batch_build_pbr(
            sorted(swatch_files),
            pbr_dir,
            size=pbr_size,
            normal_strength=2.5,
            fmt="webp",
        )
        for wp in pbr_dir.glob("*.webp"):
            im = Image.open(wp)
            im.save(wp, format="WEBP", quality=76)
        report["pbr"] = pbr_manifest

    # 4. Pack self-contained window.__DSTACK_MEDIA__ JS payload for zero-CDN HTML bundling
    bundle_payload: dict[str, Any] = {"pbr": {}, "domes": {}, "videos": {}, "audio": {}}

    def _to_data_uri(fp: Path, mime: str) -> str:
        return f"data:{mime};base64," + base64.b64encode(fp.read_bytes()).decode("ascii")

    for name in swatch_specs:
        alb = pbr_dir / f"{name}_albedo.webp"
        nrm = pbr_dir / f"{name}_normal.webp"
        rgh = pbr_dir / f"{name}_roughness.webp"
        if alb.is_file() and nrm.is_file() and rgh.is_file():
            bundle_payload["pbr"][name] = {
                "albedo": _to_data_uri(alb, "image/webp"),
                "normal": _to_data_uri(nrm, "image/webp"),
                "roughness": _to_data_uri(rgh, "image/webp"),
            }

    for name in dome_specs:
        dp = domes_dir / f"{name}.webp"
        if dp.is_file():
            bundle_payload["domes"][name] = _to_data_uri(dp, "image/webp")

    for name in video_specs:
        vp = video_dir / f"{name}.webm"
        if vp.is_file():
            bundle_payload["videos"][name] = _to_data_uri(vp, "video/webm")

    for name in audio_specs:
        ap = audio_dir / f"{name}.mp3"
        if ap.is_file():
            bundle_payload["audio"][name] = _to_data_uri(ap, "audio/mpeg")

    media_js = proj / "media_bundle.js"
    media_js.write_text(
        "window.__DSTACK_MEDIA__ = " + json.dumps(bundle_payload, separators=(",", ":")) + ";\n",
        encoding="utf-8",
    )
    report["media_bundle_js"] = str(media_js)
    report["media_bundle_bytes"] = media_js.stat().st_size

    manifest_path = assets_dir / "world_media_manifest.json"
    manifest_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
