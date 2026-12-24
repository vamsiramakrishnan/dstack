"""A long exposure: every frame of a clip, added up as light."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFilter

_MOST = 1000  # what one tmix filter can hold


def _measure(clip: str | Path, skip: float) -> tuple[int, int, int]:
    if not Path(clip).is_file():
        raise FileNotFoundError(f"Clip not found: {clip}")
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
         "stream=width,height,nb_read_packets,avg_frame_rate", "-of", "json", str(clip)],
        capture_output=True, text=True, check=False,
    )  # fmt: skip
    streams = json.loads(probe.stdout or "{}").get("streams") or []
    if probe.returncode or not streams:
        raise ValueError(f"{clip} has no video that FFmpeg can read.")
    stream = streams[0]
    above, _, below = stream["avg_frame_rate"].partition("/")
    frames = int(stream["nb_read_packets"]) - round(skip * int(above) / max(int(below or 1), 1))
    if frames < 2:
        raise ValueError(f"{clip} is not longer than the {skip:g} seconds to skip.")
    return int(stream["width"]), int(stream["height"]), frames


def expose(
    clips: Sequence[str | Path],
    out: str | Path,
    *,
    skip: float = 0.0,
    still: str | Path | None = None,
    hold: Sequence[tuple[float, float, float, float]] = (),
    softness: float = 0.25,
) -> dict[str, Any]:
    """Add up the clips. ``hold`` keeps places of ``still`` sharp, and they run out softly like the focus of a lens."""
    if hold and still is None:
        raise ValueError("--hold needs --still: the sharp picture that the clips were made from.")
    measured = [_measure(clip, skip) for clip in clips]
    width, height = measured[0][:2]
    frames = sum(count for *_, count in measured)
    every = -(-frames // _MOST)
    light = ":".join(f"{c}='pow(val/65535,2.2)*65535'" for c in "rgb")
    paper = ":".join(f"{c}='pow(val/65535,1/2.2)*65535'" for c in "rgb")
    chains = [
        f"[{n}:v]trim=start={skip:g},setpts=N/25/TB,scale={width}:{height},setsar=1,format=gbrp16le[c{n}]"
        for n in range(len(clips))
    ]
    # Light adds up in linear light. The mean of the stored values would come out too dark in the highlights.
    # The last frame of tmix is the mean of all of them, and `update` leaves just that one on disk.
    kept = sum(1 for n in range(frames) if n % every == 0)
    chains.append(
        "".join(f"[c{n}]" for n in range(len(clips)))
        + f"concat=n={len(clips)}:v=1,select='not(mod(n,{every}))',lutrgb={light},"
        + f"tmix=frames={kept}:weights=1,lutrgb={paper},format=rgb24[out]"
    )
    target = Path(out)
    target.parent.mkdir(parents=True, exist_ok=True)
    made = target.with_name(f".{target.stem}.exposing.png")
    command = ["ffmpeg", "-v", "error", "-y"]
    for clip in clips:
        command += ["-i", str(clip)]
    command += ["-filter_complex", ";".join(chains), "-map", "[out]", "-fps_mode", "passthrough", "-update", "1"]
    try:
        run = subprocess.run([*command, str(made)], capture_output=True, text=True, check=False)
        if run.returncode or not made.is_file():
            raise RuntimeError(f"FFmpeg could not add up the frames: {run.stderr.strip()[-400:]}")
        with Image.open(made) as opened:
            picture = opened.convert("RGB")
    finally:
        made.unlink(missing_ok=True)
    if still is not None:
        with Image.open(still) as opened:
            sharp = opened.convert("RGB")
        if abs(sharp.width / sharp.height - picture.width / picture.height) > 0.02:
            raise ValueError(f"{still} has another shape than the clips. Use the picture that they started from.")
        picture = picture.resize(sharp.size, Image.Resampling.BICUBIC)
        focus = Image.new("L", sharp.size, 0)
        draw = ImageDraw.Draw(focus)
        reach = 0.0
        for x, y, w, h in hold:
            draw.ellipse([x * sharp.width, y * sharp.height, (x + w) * sharp.width, (y + h) * sharp.height], fill=255)
            reach = max(reach, min(w * sharp.width, h * sharp.height))
        picture = Image.composite(sharp, picture, focus.filter(ImageFilter.GaussianBlur(reach * softness / 2)))
    picture.save(target)
    return {
        "ok": True,
        "path": str(target),
        "size": list(picture.size),
        "frames_added_up": kept,
        "held_sharp": [list(box) for box in hold],
    }
