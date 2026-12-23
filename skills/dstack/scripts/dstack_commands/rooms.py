"""Offline, zero-CDN HTML review rooms for time-based media: script-rehearse, motion-pair, and listen-room.

Pure Python 3.12 stdlib + FFmpeg/ffprobe. Built with semantic landmarks, keyboard navigation,
high-contrast focus rings, accent-color fallbacks, and XSS-safe DOM rendering.
Inspired by Cinetic v3's local studio rooms (MIT, Leonxlnx/cinetic) and extended with dstack's
blind evolutionary ballots (`answer_key.json` / `grade-ab`).
"""

from __future__ import annotations

import base64
import html
import json
import math
import mimetypes
import os
import random
import re
import shutil
import subprocess
import tempfile
import uuid
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from .blind import BLIND_SLOTS, CANDIDATE_CODES, _build_blind_answer_key, fresh_seed, write_answer_key
from .temporal import (
    _require_tool,
    analyze_tempo,
    decode_audio_mono,
    load_edit_plan,
    probe_video_metadata,
)

_MAX_INLINE_BYTES = 18 * 1024 * 1024  # 18 MB cap for base64 inline data URIs


def _safe_json_script(payload: Any) -> str:
    """Serialize JSON safely for embedding inside <script type="application/json">."""
    return json.dumps(payload, separators=(",", ":")).replace("</", "<\\/")


def _media_source_uri(
    media_path: Path, out_html: Path, *, embed: bool = True, max_bytes: int = _MAX_INLINE_BYTES
) -> tuple[str, bool]:
    """Return a data URI when embed=True and within size cap, else a relative file path."""
    mime, _ = mimetypes.guess_type(media_path.name)
    if not mime:
        ext = media_path.suffix.lower()
        mime = {
            ".mp4": "video/mp4",
            ".webm": "video/webm",
            ".wav": "audio/wav",
            ".mp3": "audio/mpeg",
            ".m4a": "audio/mp4",
            ".ogg": "audio/ogg",
        }.get(ext, "application/octet-stream")
    size = media_path.stat().st_size
    if embed and size <= max_bytes:
        b64 = base64.b64encode(media_path.read_bytes()).decode("ascii")
        return f"data:{mime};base64,{b64}", True
    rel = os.path.relpath(media_path.resolve(), out_html.resolve().parent)
    return Path(rel).as_posix(), False


def _blind_media_uri(media_path: Path, out_html: Path, slot: str, *, embed: bool, max_bytes: int) -> tuple[str, bool]:
    """Like ``_media_source_uri``, but the page never sees the file's own name or its metadata tags."""
    ffmpeg = _require_tool("ffmpeg")
    with tempfile.TemporaryDirectory() as tmp:
        clean = Path(tmp) / f"{slot}{media_path.suffix.lower()}"
        strip = ["-map_metadata", "-1", "-map_chapters", "-1", "-c", "copy", "-fflags", "+bitexact"]
        run = subprocess.run([ffmpeg, "-v", "error", "-i", str(media_path), *strip, str(clean)], capture_output=True)
        if run.returncode != 0:
            raise ValueError(f"FFmpeg could not copy {media_path}: {run.stderr.decode(errors='replace').strip()}")
        if not embed or clean.stat().st_size > max_bytes:
            kept = out_html.parent / f"{out_html.stem}_media" / clean.name
            kept.parent.mkdir(parents=True, exist_ok=True)
            clean = Path(shutil.copy(clean, kept))
        return _media_source_uri(clean, out_html, embed=embed, max_bytes=max_bytes)


def _measure_audio_ebu_and_profile(audio_path: Path) -> dict[str, Any]:
    """Measure EBU R128 loudness/true peak, duration, waveform peaks, and 3-band spectral tilt."""
    ffmpeg = _require_tool("ffmpeg")
    ffprobe = _require_tool("ffprobe")
    p = audio_path.resolve()
    if not p.is_file():
        raise FileNotFoundError(f"Audio file not found: {p}")

    probe_out = subprocess.check_output(
        [ffprobe, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(p)],
        text=True,
    )
    info = json.loads(probe_out)
    a_stream = next((s for s in info.get("streams", []) if s.get("codec_type") == "audio"), None)
    if a_stream is None:
        raise ValueError(f"No audio stream found in {p}")
    dur = float(a_stream.get("duration") or info.get("format", {}).get("duration") or 0.0)

    ebu = subprocess.run(
        [ffmpeg, "-hide_banner", "-i", str(p), "-af", "ebur128=peak=true", "-vn", "-sn", "-dn", "-f", "null", "-"],
        capture_output=True,
        text=True,
    )
    lufs_vals = re.findall(r"\bI:\s*([-\d.]+)\s*LUFS", ebu.stderr)
    tp_vals = re.findall(r"\bPeak:\s*([-\d.]+)\s*dBFS", ebu.stderr)
    lufs = float(lufs_vals[-1]) if lufs_vals else -24.0
    true_peak = float(tp_vals[-1]) if tp_vals else -3.0

    # Lightweight 120-bin waveform peak trace & 3-band rough tilt (low/mid/high) via 1-pole filters.
    samples = decode_audio_mono(p, rate=24000)
    n = len(samples)
    bins = 120
    peaks: list[float] = []
    if n > 0:
        step = max(1, n // bins)
        for i in range(bins):
            lo = i * step
            hi = min(n, lo + step)
            if lo >= n:
                peaks.append(0.0)
                continue
            pk = 0.0
            for j in range(lo, hi, max(1, (hi - lo) // 64)):
                av = abs(samples[j])
                if av > pk:
                    pk = av
            peaks.append(round(min(1.0, pk), 3))
    else:
        peaks = [0.0] * bins

    # Simple 1-pole crossover energy estimate at 250 Hz and 2500 Hz (sr=24000).
    a_lo = 1.0 - math.exp(-2.0 * math.pi * 250.0 / 24000.0)
    a_hi = 1.0 - math.exp(-2.0 * math.pi * 2500.0 / 24000.0)
    lp_lo = 0.0
    lp_hi = 0.0
    e_lo = e_mid = e_hi = 1e-12
    stride = max(1, n // 48000)
    for j in range(0, n, stride):
        x = samples[j]
        lp_lo += a_lo * (x - lp_lo)
        lp_hi += a_hi * (x - lp_hi)
        mid = lp_hi - lp_lo
        hi_v = x - lp_hi
        e_lo += lp_lo * lp_lo
        e_mid += mid * mid
        e_hi += hi_v * hi_v
    total_e = e_lo + e_mid + e_hi

    return {
        "path": str(p),
        "duration_sec": round(dur, 4),
        "sample_rate": int(a_stream.get("sample_rate") or 48000),
        "channels": int(a_stream.get("channels") or 2),
        "integrated_lufs": round(lufs, 2),
        "true_peak_dbtp": round(true_peak, 2),
        "peaks": peaks,
        "bands": {
            "low": round(e_lo / total_e, 3),
            "mid": round(e_mid / total_e, 3),
            "high": round(e_hi / total_e, 3),
        },
    }


_SHARED_BASE_CSS = """
:root {
  --bg: #111316;
  --surface: #181c21;
  --surface-2: #20262e;
  --border: #2c3440;
  --ink: #f2f4f8;
  --ink-muted: #9aa5b4;
  --accent: #e59a3c;
  --accent-ink: #111316;
  --ok: #5bc28c;
  --warn: #e9b44c;
  --danger: #e46c6c;
  --mono: ui-monospace, "SFMono-Regular", Menlo, Consolas, monospace;
  --sans: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  color-scheme: only dark;
  accent-color: var(--accent);
}
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; background: var(--bg); color: var(--ink); font-family: var(--sans); line-height: 1.45; }
.skip-link {
  position: fixed; left: 12px; top: 8px; background: var(--accent); color: var(--accent-ink);
  padding: 10px 14px; min-block-size: 44px; min-inline-size: 44px; border-radius: 6px;
  font-weight: 600; text-decoration: none; z-index: 999; display: inline-flex; align-items: center;
}
.skip-link:not(:focus):not(:focus-visible):not(:active) {
  clip-path: inset(50%); pointer-events: none; opacity: 0;
}
.visually-hidden:where(:not(:focus-within, :active)) {
  position: absolute !important; clip-path: inset(50%) !important; overflow: hidden !important;
  width: 1px !important; height: 1px !important; margin: -1px !important; padding: 0 !important;
  border: 0 !important; white-space: nowrap !important;
}
header.topbar {
  display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px;
  padding: 14px 20px; border-bottom: 1px solid var(--border); background: var(--surface);
}
header.topbar h1 { margin: 0; font-size: 1.05rem; font-weight: 650; letter-spacing: -0.01em; }
.meta-row { display: flex; flex-wrap: wrap; gap: 10px; font-family: var(--mono); font-size: 0.78rem; color: var(--ink-muted); }
.pill {
  display: inline-flex; align-items: center; gap: 5px; padding: 3px 9px; border-radius: 999px;
  border: 1px solid var(--border); background: var(--surface-2); font-family: var(--mono); font-size: 0.74rem;
}
.pill-warn { border-color: rgba(233, 180, 76, 0.55); color: var(--warn); }
.pill-ok { border-color: rgba(91, 194, 140, 0.5); color: var(--ok); }
.pill-blind { border-color: rgba(229, 154, 60, 0.65); color: var(--accent); }
.toolbar {
  display: flex; flex-wrap: wrap; align-items: center; gap: 8px;
  padding: 10px 20px; border-bottom: 1px solid var(--border); background: var(--surface);
}
button, select {
  font: inherit; color: var(--ink); background: var(--surface-2); border: 1px solid var(--border);
  border-radius: 6px; padding: 6px 12px; min-block-size: 36px; min-inline-size: 36px;
  cursor: pointer; font-size: 0.86rem; transition: border-color 0.12s ease, background-color 0.12s ease;
}
button:hover { border-color: var(--accent); }
button[aria-pressed="true"], button.active {
  background: var(--accent); color: var(--accent-ink); border-color: var(--accent); font-weight: 600;
}
:where(button, input, select, textarea, a):focus-visible {
  outline: 2px solid var(--accent); outline-offset: 2px;
}
input[type="range"] { accent-color: var(--accent); cursor: pointer; min-block-size: 32px; }
@supports not (accent-color: #e59a3c) {
  input[type="range"] { -webkit-appearance: none; appearance: none; background: transparent; }
  input[type="range"]::-webkit-slider-runnable-track { height: 6px; border-radius: 3px; background: var(--border); }
  input[type="range"]::-webkit-slider-thumb {
    -webkit-appearance: none; width: 16px; height: 16px; border-radius: 50%; background: var(--accent); margin-top: -5px;
  }
}
kbd {
  display: inline-block; padding: 1px 5px; font-family: var(--mono); font-size: 0.72rem;
  border: 1px solid var(--border); border-radius: 4px; background: var(--bg); color: var(--ink-muted);
}
main { padding: 18px 20px 28px; max-width: 1400px; margin: 0 auto; }
@media (max-width: 640px), (pointer: coarse) {
  button, select, input[type="range"], input[type="text"], .skip-link {
    min-block-size: 44px; min-inline-size: 44px;
  }
}
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { transition-duration: 0.001ms !important; animation-duration: 0.001ms !important; }
}
"""

_TOOLBAR_ROVING_JS = """
(function initToolbarNav() {
  if ('focusGroup' in HTMLElement.prototype) return;
  document.querySelectorAll('[role="toolbar"]').forEach((bar) => {
    const items = Array.from(bar.querySelectorAll('button, input, select')).filter((el) => !el.disabled);
    if (!items.length) return;
    items.forEach((el, idx) => { el.tabIndex = idx === 0 ? 0 : -1; });
    bar.addEventListener('focusin', (e) => {
      if (items.includes(e.target)) items.forEach((el) => { el.tabIndex = el === e.target ? 0 : -1; });
    });
    bar.addEventListener('keydown', (e) => {
      const i = items.indexOf(document.activeElement);
      if (i < 0) return;
      if (e.target.tagName === 'INPUT' && (e.key === 'ArrowLeft' || e.key === 'ArrowRight')) return;
      let next = -1;
      if (e.key === 'ArrowRight') next = (i + 1) % items.length;
      else if (e.key === 'ArrowLeft') next = (i - 1 + items.length) % items.length;
      else if (e.key === 'Home') next = 0;
      else if (e.key === 'End') next = items.length - 1;
      if (next >= 0) { e.preventDefault(); items[next].focus(); }
    });
  });
})();
"""


def script_rehearse(
    plan_path: str | Path,
    out_html: str | Path,
    *,
    audio_path: str | Path | None = None,
    fps: float = 60.0,
    title: str | None = None,
    embed_media: bool = True,
) -> dict[str, Any]:
    """Generate a zero-CDN offline Script Rehearsal room from an .srt or edit.json plan."""
    plan = load_edit_plan(plan_path, fps=fps)
    out_path = Path(out_html).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    audio_uri = None
    audio_embedded = False
    if audio_path is not None:
        ap = Path(audio_path).resolve()
        if not ap.is_file():
            raise FileNotFoundError(f"Audio file not found: {ap}")
        audio_uri, audio_embedded = _media_source_uri(ap, out_path, embed=embed_media)

    room_title = title or f"Script Rehearsal · {Path(plan['source']).stem}"
    payload = {
        "title": room_title,
        "fps": plan["fps"],
        "total_sec": plan["total_sec"],
        "median_wpm": plan["median_wpm"],
        "max_wpm": plan["max_wpm"],
        "total_words": plan["total_words"],
        "spoken_lines": plan["spoken_lines"],
        "carry_coverage": plan["carry_coverage"],
        "fast_reads": plan["fast_reads"],
        "audio_uri": audio_uri,
        "cues": plan["cues"],
    }

    html_doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(room_title)}</title>
<style>
{_SHARED_BASE_CSS}
.rehearse-layout {{ display: grid; grid-template-columns: minmax(0, 1.55fr) minmax(290px, 1fr); gap: 18px; align-items: start; }}
@media (max-width: 920px) {{ .rehearse-layout {{ grid-template-columns: 1fr; }} }}
.stage-shell {{
  background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: 16px;
  display: flex; flex-direction: column; gap: 14px;
}}
.stage-viewport {{
  position: relative; width: 100%; aspect-ratio: 16 / 9; margin: 0 auto; border-radius: 8px;
  background: #0d0f12; color: #f6f3ec; border: 1px solid var(--border);
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  padding: 8% 9%; text-align: center; transition: max-width 0.16s ease, background-color 0.16s ease, color 0.16s ease;
}}
.stage-viewport.phone {{ max-width: 390px; aspect-ratio: 9 / 14; padding: 10% 8%; }}
.stage-viewport.paper {{
  color-scheme: only light; background: #f5f0e6; color: #191815; border-color: #d6ccba;
}}
.stage-eyebrow {{
  position: absolute; top: 14px; left: 16px; right: 16px; display: flex; justify-content: space-between;
  font-family: var(--mono); font-size: 0.74rem; opacity: 0.65;
}}
.stage-line {{
  font-size: clamp(1.3rem, 2.9vw, 2.35rem); font-weight: 500; letter-spacing: -0.02em;
  line-height: 1.24; max-width: 24ch; margin: 0;
}}
.stage-viewport.phone .stage-line {{ font-size: 1.22rem; max-width: 18ch; }}
.stage-carry {{
  position: absolute; bottom: 14px; left: 16px; right: 16px; font-family: var(--mono); font-size: 0.76rem;
  opacity: 0.78; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}}
.scrubber-row {{ display: flex; align-items: center; gap: 12px; }}
.scrubber-row input[type="range"] {{ flex: 1; }}
.time-readout {{ font-family: var(--mono); font-size: 0.85rem; min-width: 13ch; text-align: right; }}
.cue-list-panel {{
  background: var(--surface); border: 1px solid var(--border); border-radius: 10px;
  max-height: 74vh; overflow-y: auto; padding: 10px;
}}
.cue-list-panel h2 {{ margin: 4px 6px 10px; font-size: 0.9rem; color: var(--ink-muted); font-weight: 600; }}
.cue-list {{ list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 6px; }}
.cue-btn {{
  width: 100%; text-align: left; display: grid; grid-template-columns: 74px minmax(0, 1fr) auto; gap: 8px;
  align-items: baseline; padding: 8px 10px; background: var(--bg); border: 1px solid var(--border);
}}
.cue-btn.is-active {{ border-color: var(--accent); background: rgba(229, 154, 60, 0.14); }}
.cue-ts {{ font-family: var(--mono); font-size: 0.75rem; color: var(--ink-muted); }}
.cue-text {{ font-size: 0.86rem; color: var(--ink); }}
.cue-carry-tag {{ display: block; font-family: var(--mono); font-size: 0.72rem; color: var(--accent); margin-top: 3px; }}
.cue-wpm {{ font-family: var(--mono); font-size: 0.72rem; color: var(--ink-muted); }}
.cue-wpm.fast {{ color: var(--warn); font-weight: 600; }}
.notes-bar {{ display: flex; gap: 8px; align-items: center; margin-top: 4px; }}
.notes-bar input {{
  flex: 1; background: var(--bg); color: var(--ink); border: 1px solid var(--border);
  border-radius: 6px; padding: 8px 10px; font: inherit; font-size: 0.86rem; min-block-size: 44px;
}}
</style>
</head>
<body>
<a href="#main-stage" class="skip-link">Skip to rehearsal stage</a>
<header class="topbar">
  <h1>{html.escape(room_title)}</h1>
  <div class="meta-row">
    <span class="pill">{plan["cue_count"]} cues</span>
    <span class="pill">{plan["total_words"]} words</span>
    <span class="pill">median {plan["median_wpm"]} WPM</span>
    <span class="pill {"pill-warn" if plan["fast_reads"] else "pill-ok"}">{len(plan["fast_reads"])} fast reads</span>
    <span class="pill">{plan["total_sec"]:.2f}s @ {plan["fps"]:g} fps</span>
  </div>
</header>

<div class="toolbar" role="toolbar" aria-label="Rehearsal playback controls" focusgroup="toolbar">
  <button type="button" id="btn-play" aria-pressed="false">Play <kbd>Space</kbd></button>
  <button type="button" id="btn-prev" aria-label="Previous cue">Prev <kbd>&larr;</kbd></button>
  <button type="button" id="btn-next" aria-label="Next cue">Next <kbd>&rarr;</kbd></button>
  <button type="button" id="btn-loop" aria-pressed="false">Loop cue <kbd>L</kbd></button>
  <button type="button" id="btn-phone" aria-pressed="false">Phone 390px <kbd>P</kbd></button>
  <button type="button" id="btn-paper" aria-pressed="false">Paper ground <kbd>G</kbd></button>
  <button type="button" id="btn-rate" aria-label="Playback speed">1.00&times;</button>
  <button type="button" id="btn-reset">Reset <kbd>R</kbd></button>
  <button type="button" id="btn-export">Copy Notes JSON</button>
</div>

<main id="main-stage" tabindex="-1">
  <div id="status-live" class="visually-hidden" aria-live="polite"></div>
  <div class="rehearse-layout">
    <section class="stage-shell" aria-label="Words-only stage">
      <div class="stage-viewport" id="viewport">
        <div class="stage-eyebrow">
          <span id="stage-idx">Cue 0 / {plan["cue_count"]}</span>
          <span id="stage-wpm">0 WPM</span>
        </div>
        <p class="stage-line" id="stage-line">Press Play to rehearse words on mute.</p>
        <div class="stage-carry" id="stage-carry"></div>
      </div>

      <div class="scrubber-row">
        <label for="scrubber" class="visually-hidden">Timeline position in seconds</label>
        <input id="scrubber" type="range" min="0" max="{plan["total_sec"]:.3f}" step="0.01" value="0">
        <span class="time-readout" id="time-readout">00:00.00 / {plan["total_sec"]:.2f}s</span>
      </div>

      <div class="notes-bar">
        <label for="cue-note" class="visually-hidden">Editorial note for current cue</label>
        <input id="cue-note" type="text" placeholder="Add pacing or carry note for active cue...">
        <button type="button" id="btn-save-note">Save note</button>
      </div>
      {"<audio id='rehearse-audio' preload='auto' controls style='width:100%'></audio>" if audio_uri else ""}
    </section>

    <aside class="cue-list-panel" aria-label="Timed script cue sheet">
      <h2>Timed Script &amp; Reading Windows</h2>
      <ul class="cue-list" id="cue-list" role="list"></ul>
    </aside>
  </div>
</main>

<script id="room-data" type="application/json">{_safe_json_script(payload)}</script>
<script>
{_TOOLBAR_ROVING_JS}
const DATA = JSON.parse(document.getElementById('room-data').textContent);
const cues = DATA.cues;
const totalSec = Math.max(0.1, Number(DATA.total_sec) || 1);
const viewport = document.getElementById('viewport');
const stageLine = document.getElementById('stage-line');
const stageIdx = document.getElementById('stage-idx');
const stageWpm = document.getElementById('stage-wpm');
const stageCarry = document.getElementById('stage-carry');
const scrubber = document.getElementById('scrubber');
const timeReadout = document.getElementById('time-readout');
const cueList = document.getElementById('cue-list');
const noteInput = document.getElementById('cue-note');
const liveStatus = document.getElementById('status-live');
const audioEl = document.getElementById('rehearse-audio');

if (audioEl && DATA.audio_uri) audioEl.src = DATA.audio_uri;

const rates = [0.75, 1.0, 1.25];
let rateIdx = 1;
let playing = false;
let loopCue = false;
let curTime = 0;
let activeIdx = -1;
let lastRaf = 0;
const notes = {{}};

function fmtTime(sec) {{
  const m = Math.floor(sec / 60);
  const s = (sec - m * 60).toFixed(2).padStart(5, '0');
  return String(m).padStart(2, '0') + ':' + s;
}}

function announce(msg) {{ liveStatus.textContent = msg; }}

const cueButtons = cues.map((c, idx) => {{
  const li = document.createElement('li');
  const btn = document.createElement('button');
  btn.type = 'button';
  btn.className = 'cue-btn';
  const ts = document.createElement('span');
  ts.className = 'cue-ts';
  ts.textContent = fmtTime(c.start_sec);
  const body = document.createElement('span');
  body.className = 'cue-text';
  body.textContent = c.line || ('[' + c.kind + '] ' + c.label);
  if (c.carry) {{
    const ct = document.createElement('span');
    ct.className = 'cue-carry-tag';
    ct.textContent = 'carry: ' + c.carry;
    body.appendChild(ct);
  }}
  const wpm = document.createElement('span');
  wpm.className = 'cue-wpm' + (c.wpm > 220 ? ' fast' : '');
  wpm.textContent = c.wpm > 0 ? (Math.round(c.wpm) + ' wpm') : (c.duration_sec.toFixed(1) + 's');
  btn.append(ts, body, wpm);
  btn.addEventListener('click', () => seek(c.start_sec + 0.001));
  li.appendChild(btn);
  cueList.appendChild(li);
  return btn;
}});

function findCueAt(t) {{
  for (let i = 0; i < cues.length; i++) {{
    if (t >= cues[i].start_sec && t <= cues[i].end_sec) return i;
  }}
  return -1;
}}

function renderAt(t) {{
  curTime = Math.max(0, Math.min(totalSec, t));
  scrubber.value = curTime.toFixed(3);
  timeReadout.textContent = fmtTime(curTime) + ' / ' + fmtTime(totalSec);
  const idx = findCueAt(curTime);
  if (idx !== activeIdx) {{
    if (activeIdx >= 0 && cueButtons[activeIdx]) cueButtons[activeIdx].classList.remove('is-active');
    activeIdx = idx;
    if (activeIdx >= 0) {{
      const c = cues[activeIdx];
      cueButtons[activeIdx].classList.add('is-active');
      cueButtons[activeIdx].scrollIntoView({{ block: 'nearest' }});
      stageIdx.textContent = 'Cue ' + c.index + ' / ' + cues.length + ' (' + c.duration_sec.toFixed(2) + 's)';
      stageWpm.textContent = c.wpm > 0 ? (Math.round(c.wpm) + ' WPM') : c.kind;
      stageLine.textContent = c.line || ('[' + c.label + ']');
      stageCarry.textContent = c.carry ? ('Carry: ' + c.carry) : (notes[c.index] ? ('Note: ' + notes[c.index]) : '');
      noteInput.value = notes[c.index] || '';
    }} else {{
      stageIdx.textContent = 'Pause / visual beat';
      stageWpm.textContent = '0 WPM';
      stageLine.textContent = '';
      stageCarry.textContent = '';
    }}
  }}
}}

function seek(t) {{
  renderAt(t);
  if (audioEl) audioEl.currentTime = Math.min(audioEl.duration || totalSec, curTime);
}}

function setPlaying(next) {{
  playing = next;
  const btn = document.getElementById('btn-play');
  btn.setAttribute('aria-pressed', String(playing));
  btn.firstChild.textContent = playing ? 'Pause ' : 'Play ';
  if (audioEl) {{
    audioEl.playbackRate = rates[rateIdx];
    if (playing) {{
      audioEl.currentTime = curTime;
      audioEl.play().catch(() => {{}});
    }} else {{
      audioEl.pause();
    }}
  }}
  if (playing) {{
    lastRaf = performance.now();
    requestAnimationFrame(tick);
  }}
}}

function tick(now) {{
  if (!playing) return;
  const dt = Math.min(0.1, (now - lastRaf) / 1000) * rates[rateIdx];
  lastRaf = now;
  let nextT = audioEl && !audioEl.paused ? audioEl.currentTime : (curTime + dt);
  if (loopCue && activeIdx >= 0 && nextT >= cues[activeIdx].end_sec) {{
    nextT = cues[activeIdx].start_sec + 0.001;
    if (audioEl) audioEl.currentTime = nextT;
  }} else if (nextT >= totalSec) {{
    setPlaying(false);
    renderAt(totalSec);
    return;
  }}
  renderAt(nextT);
  requestAnimationFrame(tick);
}}

document.getElementById('btn-play').addEventListener('click', () => setPlaying(!playing));
document.getElementById('btn-prev').addEventListener('click', () => {{
  const target = activeIdx > 0 ? activeIdx - 1 : 0;
  seek(cues[target].start_sec + 0.001);
}});
document.getElementById('btn-next').addEventListener('click', () => {{
  const target = Math.min(cues.length - 1, activeIdx + 1);
  seek(cues[target].start_sec + 0.001);
}});
document.getElementById('btn-loop').addEventListener('click', (e) => {{
  loopCue = !loopCue;
  e.currentTarget.setAttribute('aria-pressed', String(loopCue));
  announce(loopCue ? 'Loop active cue on' : 'Loop active cue off');
}});
document.getElementById('btn-phone').addEventListener('click', (e) => {{
  const on = viewport.classList.toggle('phone');
  e.currentTarget.setAttribute('aria-pressed', String(on));
  announce(on ? 'Phone 390px preview on' : 'Wide 16:9 stage on');
}});
document.getElementById('btn-paper').addEventListener('click', (e) => {{
  const on = viewport.classList.toggle('paper');
  e.currentTarget.setAttribute('aria-pressed', String(on));
  announce(on ? 'Paper ground on' : 'Dark ground on');
}});
document.getElementById('btn-rate').addEventListener('click', (e) => {{
  rateIdx = (rateIdx + 1) % rates.length;
  e.currentTarget.textContent = rates[rateIdx].toFixed(2) + 'x';
  if (audioEl) audioEl.playbackRate = rates[rateIdx];
  announce('Playback speed ' + rates[rateIdx] + 'x');
}});
document.getElementById('btn-reset').addEventListener('click', () => {{ setPlaying(false); seek(0); }});
document.getElementById('btn-save-note').addEventListener('click', () => {{
  if (activeIdx < 0) return;
  const id = cues[activeIdx].index;
  notes[id] = noteInput.value.trim();
  stageCarry.textContent = notes[id] ? ('Note: ' + notes[id]) : (cues[activeIdx].carry ? ('Carry: ' + cues[activeIdx].carry) : '');
  announce('Saved note for cue ' + id);
}});
document.getElementById('btn-export').addEventListener('click', async () => {{
  const out = JSON.stringify({{ title: DATA.title, notes, fast_reads: DATA.fast_reads }}, null, 2);
  try {{
    await navigator.clipboard.writeText(out);
    announce('Copied rehearsal notes JSON to clipboard');
  }} catch {{
    window.prompt('Copy rehearsal notes JSON:', out);
  }}
}});
scrubber.addEventListener('input', () => {{
  setPlaying(false);
  seek(parseFloat(scrubber.value));
}});

document.addEventListener('keydown', (e) => {{
  if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') return;
  if (e.key === ' ') {{ e.preventDefault(); setPlaying(!playing); }}
  else if (e.key === 'ArrowLeft') {{ e.preventDefault(); document.getElementById('btn-prev').click(); }}
  else if (e.key === 'ArrowRight') {{ e.preventDefault(); document.getElementById('btn-next').click(); }}
  else if (e.key === 'l' || e.key === 'L') document.getElementById('btn-loop').click();
  else if (e.key === 'p' || e.key === 'P') document.getElementById('btn-phone').click();
  else if (e.key === 'g' || e.key === 'G') document.getElementById('btn-paper').click();
  else if (e.key === 'r' || e.key === 'R') document.getElementById('btn-reset').click();
}});

renderAt(0);
</script>
</body>
</html>
"""
    out_path.write_text(html_doc, encoding="utf-8")
    return {
        "ok": True,
        "room": "script-rehearse",
        "html": str(out_path),
        "source": plan["source"],
        "cue_count": plan["cue_count"],
        "spoken_lines": plan["spoken_lines"],
        "total_words": plan["total_words"],
        "total_sec": plan["total_sec"],
        "median_wpm": plan["median_wpm"],
        "fast_read_count": len(plan["fast_reads"]),
        "audio_attached": audio_uri is not None,
        "audio_embedded": audio_embedded,
    }


def _unused_blind_options(blind: bool, seed: int | None, key_out: str | Path | None) -> list[str]:
    if blind:
        return []
    unused = ["The seed was not used, because the room is not blind."] if seed is not None else []
    if key_out is not None:
        unused.append(f"No answer key was written to {key_out}, because the room is not blind.")
    return unused


def motion_pair(
    clip_a: str | Path,
    clip_b: str | Path,
    out_html: str | Path,
    *,
    frame_a: int = 0,
    frame_b: int = 0,
    label_a: str | None = None,
    label_b: str | None = None,
    blind: bool = False,
    seed: int | None = None,
    key_out: str | Path | None = None,
    title: str = "Motion Pair Studio",
    embed_media: bool = True,
) -> dict[str, Any]:
    """Generate a zero-CDN frame-aligned side-by-side motion comparator with ROI diff and optional blind sealing."""
    pa = Path(clip_a).resolve()
    pb = Path(clip_b).resolve()
    if not pa.is_file():
        raise FileNotFoundError(f"Clip A not found: {pa}")
    if not pb.is_file():
        raise FileNotFoundError(f"Clip B not found: {pb}")

    out_path = Path(out_html).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    meta_a = probe_video_metadata(pa)
    meta_b = probe_video_metadata(pb)
    tempo_a = analyze_tempo(pa, tail=0.0)
    tempo_b = analyze_tempo(pb, tail=0.0)

    fps_a = meta_a["fps"] or 24.0
    fps_b = meta_b["fps"] or 24.0

    items = [
        {
            "orig_idx": 0,
            "code": CANDIDATE_CODES[0],
            "label": (label_a or pa.stem).strip(),
            "path": pa,
            "fps": fps_a,
            "duration": meta_a["duration_sec"],
            "anchor_sec": round(frame_a / fps_a, 6),
            "anchor_frame": frame_a,
            "dimensions": [meta_a["width"], meta_a["height"]],
            "median_area": tempo_a["median_area"],
            "median_center": tempo_a["median_center"],
            "trace": [[s["t"], s["area"], s["center"]] for s in tempo_a["samples"]],
        },
        {
            "orig_idx": 1,
            "code": CANDIDATE_CODES[1],
            "label": (label_b or pb.stem).strip(),
            "path": pb,
            "fps": fps_b,
            "duration": meta_b["duration_sec"],
            "anchor_sec": round(frame_b / fps_b, 6),
            "anchor_frame": frame_b,
            "dimensions": [meta_b["width"], meta_b["height"]],
            "median_area": tempo_b["median_area"],
            "median_center": tempo_b["median_center"],
            "trace": [[s["t"], s["area"], s["center"]] for s in tempo_b["samples"]],
        },
    ]

    key_path_str: str | None = None
    review_id = uuid.uuid4().hex
    if blind:
        seed = fresh_seed(seed)
        rng = random.Random(seed)
        rng.shuffle(items)
        key_data = _build_blind_answer_key(
            [(it["orig_idx"], it["code"], it["label"]) for it in items],
            seed=seed,
            label_a=(label_a or pa.stem).strip(),
            label_b=(label_b or pb.stem).strip(),
        )
        key_data["review_id"] = review_id
        key_data["blind_html"] = str(out_path)
        key_path_str = str(write_answer_key(key_data, out_path, key_out))
        for idx, it in enumerate(items):
            it["display_label"] = f"CANDIDATE {BLIND_SLOTS[idx]}"
            it["slot"] = BLIND_SLOTS[idx]
            it["uri"], it["embedded"] = _blind_media_uri(
                it["path"], out_path, it["slot"], embed=embed_media, max_bytes=8 * 1024 * 1024
            )
    else:
        for idx, it in enumerate(items):
            it["display_label"] = it["label"]
            it["slot"] = "A" if idx == 0 else "B"
            it["uri"], it["embedded"] = _media_source_uri(
                it["path"], out_path, embed=embed_media, max_bytes=8 * 1024 * 1024
            )
    unused = _unused_blind_options(blind, seed, key_out)

    # Strip secret labels when blind=True.
    public_items = [
        {
            "slot": it["slot"],
            "label": it["display_label"],
            "uri": it["uri"],
            "fps": it["fps"],
            "duration": it["duration"],
            "anchor_sec": it["anchor_sec"],
            "dimensions": it["dimensions"],
            "median_area": it["median_area"],
            "median_center": it["median_center"],
            "trace": it["trace"],
        }
        for it in items
    ]
    min_rel = -min(it["anchor_sec"] for it in public_items)
    max_rel = max(it["duration"] - it["anchor_sec"] for it in public_items)

    payload = {
        "title": title,
        "blind": blind,
        "review_id": review_id,
        "min_rel": round(min_rel, 4),
        "max_rel": round(max(0.1, max_rel), 4),
        "clips": public_items,
    }

    html_doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>
{_SHARED_BASE_CSS}
.pair-grid {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }}
.pair-grid.single {{ grid-template-columns: 1fr; max-width: 960px; margin: 0 auto; }}
@media (max-width: 860px) {{ .pair-grid {{ grid-template-columns: 1fr; }} }}
.clip-card {{
  background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: 12px;
  display: flex; flex-direction: column; gap: 10px;
}}
.clip-card.hidden-slot {{ display: none; }}
.clip-head {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; }}
.clip-head h2 {{ margin: 0; font-size: 0.95rem; }}
.video-wrap {{
  position: relative; width: 100%; background: #000; border-radius: 6px; overflow: hidden; cursor: crosshair;
  user-select: none; touch-action: none;
}}
.video-wrap video {{ display: block; width: 100%; height: auto; }}
.roi-box {{
  position: absolute; border: 2px solid var(--accent); background: rgba(229, 154, 60, 0.14);
  pointer-events: none; display: none;
}}
.metrics-line {{ display: flex; flex-wrap: wrap; gap: 8px; font-family: var(--mono); font-size: 0.76rem; color: var(--ink-muted); }}
.trace-canvas {{ width: 100%; height: 52px; display: block; background: var(--bg); border-radius: 6px; border: 1px solid var(--border); }}
.scrubber-bar {{
  margin-top: 14px; background: var(--surface); border: 1px solid var(--border); border-radius: 10px;
  padding: 12px 16px; display: flex; flex-wrap: wrap; align-items: center; gap: 12px;
}}
.scrubber-bar input[type="range"] {{ flex: 1; min-width: 200px; }}
.ballot-bar {{
  margin-top: 14px; background: var(--surface); border: 1px solid var(--border); border-radius: 10px;
  padding: 12px 16px; display: flex; flex-wrap: wrap; align-items: center; gap: 10px;
}}
.ballot-bar input {{
  flex: 1; min-width: 200px; background: var(--bg); color: var(--ink); border: 1px solid var(--border);
  border-radius: 6px; padding: 8px 10px; font: inherit; min-block-size: 44px;
}}
</style>
</head>
<body>
<a href="#main-stage" class="skip-link">Skip to motion pair comparator</a>
<header class="topbar">
  <h1>{html.escape(title)}</h1>
  <div class="meta-row">
    {"<span class='pill pill-blind'>BLIND SEALED</span>" if blind else "<span class='pill'>SIDE-BY-SIDE</span>"}
    <span class="pill">Aligned event &Delta;t = 0.000s</span>
    <span class="pill">Drag on video to set ROI · <kbd>D</kbd> ROI motion diff</span>
  </div>
</header>

<div class="toolbar" role="toolbar" aria-label="Motion comparison controls" focusgroup="toolbar">
  <button type="button" id="btn-play" aria-pressed="false">Play <kbd>Space</kbd></button>
  <button type="button" id="btn-zero">Event 0 <kbd>0</kbd></button>
  <button type="button" id="btn-back">-1f <kbd>,</kbd></button>
  <button type="button" id="btn-fwd">+1f <kbd>.</kbd></button>
  <button type="button" id="btn-view" aria-pressed="false">Overlay Flip <kbd>S</kbd></button>
  <button type="button" id="btn-diff" aria-pressed="false">ROI Diff <kbd>D</kbd></button>
  <button type="button" id="btn-audio">Audio: Muted <kbd>A</kbd></button>
  <button type="button" id="btn-clear-roi">Clear ROI</button>
</div>

<main id="main-stage" tabindex="-1">
  <div id="status-live" class="visually-hidden" aria-live="polite"></div>
  <div class="pair-grid" id="pair-grid">
    <article class="clip-card" id="card-0">
      <div class="clip-head">
        <h2>{html.escape(public_items[0]["label"])}</h2>
        <span class="pill">{public_items[0]["fps"]:g} fps · {public_items[0]["dimensions"][0]}&times;{public_items[0]["dimensions"][1]}</span>
      </div>
      <div class="video-wrap" data-idx="0">
        <video id="vid-0" playsinline muted preload="auto"></video>
        <div class="roi-box" id="roi-0"></div>
      </div>
      <div class="metrics-line" id="met-0"></div>
      <canvas class="trace-canvas" id="trace-0" width="480" height="52" aria-label="Motion pace curve for clip 1"></canvas>
    </article>

    <article class="clip-card" id="card-1">
      <div class="clip-head">
        <h2>{html.escape(public_items[1]["label"])}</h2>
        <span class="pill">{public_items[1]["fps"]:g} fps · {public_items[1]["dimensions"][0]}&times;{public_items[1]["dimensions"][1]}</span>
      </div>
      <div class="video-wrap" data-idx="1">
        <video id="vid-1" playsinline muted preload="auto"></video>
        <div class="roi-box" id="roi-1"></div>
      </div>
      <div class="metrics-line" id="met-1"></div>
      <canvas class="trace-canvas" id="trace-1" width="480" height="52" aria-label="Motion pace curve for clip 2"></canvas>
    </article>
  </div>

  <div class="scrubber-bar">
    <label for="rel-scrub" class="visually-hidden">Relative time around aligned event</label>
    <input id="rel-scrub" type="range" min="{payload["min_rel"]}" max="{payload["max_rel"]}" step="0.005" value="0">
    <span class="pill" id="rel-readout">&Delta;t = +0.000s</span>
  </div>

  <div class="ballot-bar" aria-label="Selection verdict">
    <button type="button" class="verdict-btn" data-pick="{html.escape(public_items[0]["slot"])}">Prefer {html.escape(public_items[0]["label"])}</button>
    <button type="button" class="verdict-btn" data-pick="{html.escape(public_items[1]["slot"])}">Prefer {html.escape(public_items[1]["label"])}</button>
    <button type="button" class="verdict-btn" data-pick="TIE">Tie</button>
    <label for="verdict-note" class="visually-hidden">Verdict rationale</label>
    <input id="verdict-note" type="text" placeholder="Observable motion reason (e.g. headline stays still while bg moves)...">
    <button type="button" id="btn-copy-verdict">Copy Verdict JSON</button>
  </div>
</main>

<script id="pair-data" type="application/json">{_safe_json_script(payload)}</script>
<script>
{_TOOLBAR_ROVING_JS}
const DATA = JSON.parse(document.getElementById('pair-data').textContent);
const vids = [document.getElementById('vid-0'), document.getElementById('vid-1')];
const cards = [document.getElementById('card-0'), document.getElementById('card-1')];
const rois = [document.getElementById('roi-0'), document.getElementById('roi-1')];
const mets = [document.getElementById('met-0'), document.getElementById('met-1')];
const traces = [document.getElementById('trace-0'), document.getElementById('trace-1')];
const scrub = document.getElementById('rel-scrub');
const readout = document.getElementById('rel-readout');
const live = document.getElementById('status-live');
const grid = document.getElementById('pair-grid');

DATA.clips.forEach((c, i) => {{ vids[i].src = c.uri; }});

let playing = false;
let overlayMode = false;
let overlayIdx = 0;
let diffMode = false;
let audioMode = 0; // 0 muted, 1 clip 0, 2 clip 1
let relTime = 0;
let roiRect = null; // normalized {{x, y, w, h}}
let pickedSlot = null;
const prevPixels = [null, null];
const off = document.createElement('canvas');
off.width = 160; off.height = 90;
const octx = off.getContext('2d', {{ willReadFrequently: true }});

function drawTrace(idx, tAbs) {{
  const cv = traces[idx];
  const ctx = cv.getContext('2d');
  const w = cv.width, h = cv.height;
  ctx.clearRect(0, 0, w, h);
  const c = DATA.clips[idx];
  const pts = c.trace || [];
  if (pts.length > 1) {{
    ctx.strokeStyle = '#5bc28c';
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    pts.forEach((p, k) => {{
      const x = (p[0] / Math.max(0.1, c.duration)) * w;
      const y = h - Math.min(1, p[1] * 2.5) * (h - 8) - 4;
      if (k === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }});
    ctx.stroke();
    ctx.strokeStyle = '#e59a3c';
    ctx.beginPath();
    pts.forEach((p, k) => {{
      const x = (p[0] / Math.max(0.1, c.duration)) * w;
      const y = h - Math.min(1, p[2] * 2.5) * (h - 8) - 4;
      if (k === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }});
    ctx.stroke();
  }}
  const px = (Math.max(0, Math.min(c.duration, tAbs)) / Math.max(0.1, c.duration)) * w;
  ctx.strokeStyle = '#ffffff';
  ctx.lineWidth = 1.5;
  ctx.beginPath(); ctx.moveTo(px, 0); ctx.lineTo(px, h); ctx.stroke();
}}

function measureRoiDelta(idx) {{
  const v = vids[idx];
  if (v.readyState < 2) return null;
  octx.drawImage(v, 0, 0, off.width, off.height);
  const cur = octx.getImageData(0, 0, off.width, off.height).data;
  const prev = prevPixels[idx];
  prevPixels[idx] = new Uint8ClampedArray(cur);
  if (!prev) return null;
  const rx0 = roiRect ? Math.floor(roiRect.x * off.width) : Math.floor(off.width * 0.25);
  const rx1 = roiRect ? Math.ceil((roiRect.x + roiRect.w) * off.width) : Math.ceil(off.width * 0.75);
  const ry0 = roiRect ? Math.floor(roiRect.y * off.height) : Math.floor(off.height * 0.25);
  const ry1 = roiRect ? Math.ceil((roiRect.y + roiRect.h) * off.height) : Math.ceil(off.height * 0.75);
  let inChg = 0, inTot = 0, outChg = 0, outTot = 0;
  for (let y = 0; y < off.height; y++) {{
    for (let x = 0; x < off.width; x++) {{
      const k = (y * off.width + x) * 4;
      const ch = Math.max(Math.abs(cur[k] - prev[k]), Math.abs(cur[k + 1] - prev[k + 1]), Math.abs(cur[k + 2] - prev[k + 2])) > 16;
      const inside = x >= rx0 && x < rx1 && y >= ry0 && y < ry1;
      if (inside) {{ inTot++; if (ch) inChg++; }} else {{ outTot++; if (ch) outChg++; }}
    }}
  }}
  return {{ inside: (100 * inChg / Math.max(1, inTot)).toFixed(1), outside: (100 * outChg / Math.max(1, outTot)).toFixed(1) }};
}}

function updateMetrics() {{
  DATA.clips.forEach((c, i) => {{
    const tAbs = Math.max(0, Math.min(c.duration, c.anchor_sec + relTime));
    const fNum = Math.round(tAbs * c.fps);
    let txt = 'frame ' + fNum + ' (' + tAbs.toFixed(3) + 's) · med area ' + (c.median_area * 100).toFixed(1) + '% · center ' + (c.median_center * 100).toFixed(1) + '%';
    if (diffMode) {{
      const d = measureRoiDelta(i);
      if (d) txt += ' · ROI ' + d.inside + '% vs outside ' + d.outside + '%';
    }}
    mets[i].textContent = txt;
    drawTrace(i, tAbs);
  }});
}}

function syncToRel(rt) {{
  relTime = Math.max(DATA.min_rel, Math.min(DATA.max_rel, rt));
  scrub.value = relTime.toFixed(3);
  readout.textContent = '\u0394t = ' + (relTime >= 0 ? '+' : '') + relTime.toFixed(3) + 's';
  DATA.clips.forEach((c, i) => {{
    const target = Math.max(0, Math.min(c.duration - 0.001, c.anchor_sec + relTime));
    if (Math.abs(vids[i].currentTime - target) > 0.004) vids[i].currentTime = target;
  }});
  updateMetrics();
}}

function setPlaying(next) {{
  playing = next;
  const btn = document.getElementById('btn-play');
  btn.setAttribute('aria-pressed', String(playing));
  btn.firstChild.textContent = playing ? 'Pause ' : 'Play ';
  vids.forEach((v) => {{ if (playing) v.play().catch(() => {{}}); else v.pause(); }});
  if (playing) requestAnimationFrame(loop);
}}

function loop() {{
  if (!playing) return;
  const masterRel = vids[0].currentTime - DATA.clips[0].anchor_sec;
  if (masterRel >= DATA.max_rel - 0.02) {{
    setPlaying(false);
    syncToRel(DATA.min_rel);
    return;
  }}
  relTime = masterRel;
  scrub.value = relTime.toFixed(3);
  readout.textContent = '\u0394t = ' + (relTime >= 0 ? '+' : '') + relTime.toFixed(3) + 's';
  const expected1 = Math.max(0, Math.min(DATA.clips[1].duration, DATA.clips[1].anchor_sec + relTime));
  if (Math.abs(vids[1].currentTime - expected1) > 0.06) vids[1].currentTime = expected1;
  updateMetrics();
  requestAnimationFrame(loop);
}}

function applyRoiVisual() {{
  rois.forEach((box) => {{
    if (!roiRect) {{ box.style.display = 'none'; return; }}
    box.style.display = 'block';
    box.style.left = (roiRect.x * 100) + '%';
    box.style.top = (roiRect.y * 100) + '%';
    box.style.width = (roiRect.w * 100) + '%';
    box.style.height = (roiRect.h * 100) + '%';
  }});
}}

document.querySelectorAll('.video-wrap').forEach((wrap) => {{
  let startPt = null;
  wrap.addEventListener('pointerdown', (e) => {{
    const r = wrap.getBoundingClientRect();
    startPt = {{ x: (e.clientX - r.left) / r.width, y: (e.clientY - r.top) / r.height }};
    wrap.setPointerCapture(e.pointerId);
  }});
  wrap.addEventListener('pointermove', (e) => {{
    if (!startPt) return;
    const r = wrap.getBoundingClientRect();
    const x2 = Math.max(0, Math.min(1, (e.clientX - r.left) / r.width));
    const y2 = Math.max(0, Math.min(1, (e.clientY - r.top) / r.height));
    roiRect = {{ x: Math.min(startPt.x, x2), y: Math.min(startPt.y, y2), w: Math.abs(x2 - startPt.x), h: Math.abs(y2 - startPt.y) }};
    applyRoiVisual();
  }});
  wrap.addEventListener('pointerup', () => {{
    if (startPt && roiRect && (roiRect.w < 0.02 || roiRect.h < 0.02)) roiRect = null;
    startPt = null;
    applyRoiVisual();
    if (roiRect) {{ diffMode = true; document.getElementById('btn-diff').setAttribute('aria-pressed', 'true'); updateMetrics(); }}
  }});
}});

document.getElementById('btn-play').addEventListener('click', () => setPlaying(!playing));
document.getElementById('btn-zero').addEventListener('click', () => {{ setPlaying(false); syncToRel(0); }});
document.getElementById('btn-back').addEventListener('click', () => {{ setPlaying(false); syncToRel(relTime - 1 / DATA.clips[0].fps); }});
document.getElementById('btn-fwd').addEventListener('click', () => {{ setPlaying(false); syncToRel(relTime + 1 / DATA.clips[0].fps); }});
document.getElementById('btn-view').addEventListener('click', (e) => {{
  if (!overlayMode) {{
    overlayMode = true; overlayIdx = 0;
    grid.classList.add('single');
    cards[0].classList.remove('hidden-slot'); cards[1].classList.add('hidden-slot');
  }} else if (overlayIdx === 0) {{
    overlayIdx = 1;
    cards[0].classList.add('hidden-slot'); cards[1].classList.remove('hidden-slot');
  }} else {{
    overlayMode = false;
    grid.classList.remove('single');
    cards[0].classList.remove('hidden-slot'); cards[1].classList.remove('hidden-slot');
  }}
  e.currentTarget.setAttribute('aria-pressed', String(overlayMode));
  live.textContent = overlayMode ? ('Overlay showing ' + DATA.clips[overlayIdx].label) : 'Side-by-side mode';
}});
document.getElementById('btn-diff').addEventListener('click', (e) => {{
  diffMode = !diffMode;
  e.currentTarget.setAttribute('aria-pressed', String(diffMode));
  updateMetrics();
  live.textContent = diffMode ? 'ROI motion diff enabled' : 'ROI motion diff disabled';
}});
document.getElementById('btn-audio').addEventListener('click', (e) => {{
  audioMode = (audioMode + 1) % 3;
  vids[0].muted = audioMode !== 1;
  vids[1].muted = audioMode !== 2;
  const lbl = audioMode === 0 ? 'Muted' : DATA.clips[audioMode - 1].label;
  e.currentTarget.firstChild.textContent = 'Audio: ' + lbl + ' ';
  live.textContent = 'Audio source ' + lbl;
}});
document.getElementById('btn-clear-roi').addEventListener('click', () => {{ roiRect = null; applyRoiVisual(); updateMetrics(); }});
scrub.addEventListener('input', () => {{ setPlaying(false); syncToRel(parseFloat(scrub.value)); }});

document.querySelectorAll('.verdict-btn').forEach((btn) => {{
  btn.addEventListener('click', () => {{
    pickedSlot = btn.dataset.pick;
    document.querySelectorAll('.verdict-btn').forEach((b) => b.setAttribute('aria-pressed', String(b === btn)));
    live.textContent = 'Selected ' + pickedSlot;
  }});
}});
document.getElementById('btn-copy-verdict').addEventListener('click', async () => {{
  const payload = {{
    review_id: DATA.review_id,
    winner: pickedSlot || 'UNDECIDED',
    reason: document.getElementById('verdict-note').value.trim(),
    aligned_rel_sec: Number(relTime.toFixed(3)),
  }};
  const txt = JSON.stringify(payload, null, 2);
  try {{ await navigator.clipboard.writeText(txt); live.textContent = 'Verdict JSON copied'; }}
  catch {{ window.prompt('Copy verdict JSON:', txt); }}
}});

document.addEventListener('keydown', (e) => {{
  if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') return;
  if (e.key === ' ') {{ e.preventDefault(); setPlaying(!playing); }}
  else if (e.key === '0') {{ e.preventDefault(); document.getElementById('btn-zero').click(); }}
  else if (e.key === ',') {{ e.preventDefault(); document.getElementById('btn-back').click(); }}
  else if (e.key === '.') {{ e.preventDefault(); document.getElementById('btn-fwd').click(); }}
  else if (e.key === 's' || e.key === 'S') document.getElementById('btn-view').click();
  else if (e.key === 'd' || e.key === 'D') document.getElementById('btn-diff').click();
  else if (e.key === 'a' || e.key === 'A') document.getElementById('btn-audio').click();
}});

vids[0].addEventListener('loadedmetadata', () => syncToRel(0));
vids[1].addEventListener('loadedmetadata', () => syncToRel(0));
updateMetrics();
</script>
</body>
</html>
"""
    out_path.write_text(html_doc, encoding="utf-8")
    return {
        "ok": True,
        "room": "motion-pair",
        "html": str(out_path),
        "blind": blind,
        "answer_key": key_path_str,
        "aligned_frames": [frame_a, frame_b],
        "embedded": [it["embedded"] for it in items],
        **({"unused": unused} if unused else {}),
    }


def listen_room(
    audio_paths: Sequence[str | Path],
    out_html: str | Path,
    *,
    labels: Sequence[str] | None = None,
    picture_path: str | Path | None = None,
    cues_path: str | Path | None = None,
    sfx_path: str | Path | None = None,
    target_lufs: float = -14.0,
    fps: float = 60.0,
    blind: bool = False,
    seed: int | None = None,
    key_out: str | Path | None = None,
    title: str = "Listening Room",
    embed_media: bool = True,
) -> dict[str, Any]:
    """Generate a zero-CDN LUFS-matched blind A/B audio listening room with mono small-speaker sim and SFX solo."""
    paths = [Path(p).resolve() for p in audio_paths]
    if len(paths) < 2:
        raise ValueError(f"listen-room requires at least 2 audio tracks, got {len(paths)}")
    if blind and len(paths) > len(BLIND_SLOTS):
        raise ValueError(f"Blind listen-room supports up to {len(BLIND_SLOTS)} tracks, got {len(paths)}")
    if labels is not None and len(labels) != len(paths):
        raise ValueError(f"Number of labels ({len(labels)}) must match number of tracks ({len(paths)})")

    out_path = Path(out_html).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    tracks_raw: list[dict[str, Any]] = []
    for idx, ap in enumerate(paths):
        prof = _measure_audio_ebu_and_profile(ap)
        desired_gain_db = target_lufs - prof["integrated_lufs"]
        max_safe_gain_db = -1.0 - prof["true_peak_dbtp"]
        applied_gain_db = round(min(desired_gain_db, max_safe_gain_db), 2)
        gain_lin = round(10.0 ** (applied_gain_db / 20.0), 5)
        lbl = labels[idx].strip() if labels is not None else ap.stem
        tracks_raw.append(
            {
                "orig_idx": idx,
                "code": CANDIDATE_CODES[idx] if idx < len(CANDIDATE_CODES) else f"T{idx + 1}",
                "label": lbl,
                "path": ap,
                "duration_sec": prof["duration_sec"],
                "integrated_lufs": prof["integrated_lufs"],
                "true_peak_dbtp": prof["true_peak_dbtp"],
                "applied_gain_db": applied_gain_db,
                "gain_linear": gain_lin,
                "peaks": prof["peaks"],
                "bands": prof["bands"],
            }
        )

    review_id = uuid.uuid4().hex
    key_path_str: str | None = None
    if blind:
        seed = fresh_seed(seed)
        rng = random.Random(seed)
        rng.shuffle(tracks_raw)
        key_data = _build_blind_answer_key(
            [(t["orig_idx"], t["code"], t["label"]) for t in tracks_raw],
            seed=seed,
            label_a=(labels[0].strip() if labels else paths[0].stem) if len(paths) == 2 else None,
            label_b=(labels[1].strip() if labels else paths[1].stem) if len(paths) == 2 else None,
        )
        key_data["review_id"] = review_id
        key_data["blind_html"] = str(out_path)
        key_path_str = str(write_answer_key(key_data, out_path, key_out))

    public_tracks: list[dict[str, Any]] = []
    for idx, t in enumerate(tracks_raw):
        slot = BLIND_SLOTS[idx] if blind else f"T{idx + 1}"
        if blind:
            uri, _ = _blind_media_uri(t["path"], out_path, slot, embed=embed_media, max_bytes=6 * 1024 * 1024)
        else:
            uri, _ = _media_source_uri(t["path"], out_path, embed=embed_media, max_bytes=6 * 1024 * 1024)
        public_tracks.append(
            {
                "slot": slot,
                "label": f"TRACK {slot}" if blind else t["label"],
                "uri": uri,
                "duration_sec": t["duration_sec"],
                "gain_linear": t["gain_linear"],
                "applied_gain_db": None if blind else t["applied_gain_db"],
                "integrated_lufs": None if blind else t["integrated_lufs"],
                "true_peak_dbtp": None if blind else t["true_peak_dbtp"],
                "peaks": t["peaks"],
                "bands": t["bands"],
            }
        )

    pic_uri = None
    if picture_path is not None:
        pp = Path(picture_path).resolve()
        if not pp.is_file():
            raise FileNotFoundError(f"Picture file not found: {pp}")
        pic_uri, _ = _media_source_uri(pp, out_path, embed=embed_media, max_bytes=10 * 1024 * 1024)

    sfx_uri = None
    if sfx_path is not None:
        sp_path = Path(sfx_path).resolve()
        if not sp_path.is_file():
            raise FileNotFoundError(f"SFX stem file not found: {sp_path}")
        sfx_uri, _ = _media_source_uri(sp_path, out_path, embed=embed_media, max_bytes=6 * 1024 * 1024)

    cues_out: list[dict[str, Any]] = []
    if cues_path is not None:
        plan = load_edit_plan(cues_path, fps=fps)
        cues_out = [
            {
                "label": (c["line"][:42] if c["line"] else c["label"]),
                "start_sec": c["start_sec"],
                "end_sec": c["end_sec"],
            }
            for c in plan["cues"][:24]
        ]

    max_dur = max(t["duration_sec"] for t in public_tracks)
    payload = {
        "title": title,
        "blind": blind,
        "review_id": review_id,
        "target_lufs": target_lufs,
        "duration_sec": round(max_dur, 3),
        "picture_uri": pic_uri,
        "sfx_uri": sfx_uri,
        "cues": cues_out,
        "tracks": public_tracks,
    }

    html_doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>
{_SHARED_BASE_CSS}
.listen-grid {{ display: grid; grid-template-columns: minmax(0, 1.3fr) minmax(280px, 1fr); gap: 18px; align-items: start; }}
@media (max-width: 900px) {{ .listen-grid {{ grid-template-columns: 1fr; }} }}
.panel {{
  background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: 14px;
  display: flex; flex-direction: column; gap: 12px;
}}
.panel h2 {{ margin: 0; font-size: 0.92rem; color: var(--ink-muted); }}
video#pic {{ width: 100%; border-radius: 8px; background: #000; display: block; }}
.track-card {{
  border: 1px solid var(--border); border-radius: 8px; padding: 10px 12px; background: var(--bg);
  display: flex; flex-direction: column; gap: 8px; cursor: pointer; text-align: left; width: 100%;
}}
.track-card.is-active {{ border-color: var(--accent); background: rgba(229, 154, 60, 0.12); }}
.track-head {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; width: 100%; }}
.wave-cv {{ width: 100%; height: 42px; display: block; }}
.band-bars {{ display: flex; gap: 8px; font-family: var(--mono); font-size: 0.72rem; color: var(--ink-muted); }}
.cue-chips {{ display: flex; flex-wrap: wrap; gap: 6px; }}
.cue-chips button {{ font-size: 0.78rem; padding: 6px 10px; min-block-size: 36px; }}
@media (max-width: 640px), (pointer: coarse) {{ .cue-chips button {{ min-block-size: 44px; }} }}
.scrubber-row {{ display: flex; align-items: center; gap: 10px; }}
.scrubber-row input[type="range"] {{ flex: 1; }}
</style>
</head>
<body>
<a href="#main-stage" class="skip-link">Skip to listening room</a>
<header class="topbar">
  <h1>{html.escape(title)}</h1>
  <div class="meta-row">
    {"<span class='pill pill-blind'>BLIND SEALED</span>" if blind else "<span class='pill pill-ok'>LOUDNESS MATCHED</span>"}
    <span class="pill">Target {target_lufs:g} LUFS (constant gain)</span>
    <span class="pill">{len(public_tracks)} mixes · {max_dur:.2f}s</span>
  </div>
</header>

<div class="toolbar" role="toolbar" aria-label="Listening controls" focusgroup="toolbar">
  <button type="button" id="btn-play" aria-pressed="false">Play <kbd>Space</kbd></button>
  <button type="button" id="btn-prev-trk">Prev Mix <kbd>[</kbd></button>
  <button type="button" id="btn-next-trk">Next Mix <kbd>]</kbd></button>
  <button type="button" id="btn-mono" aria-pressed="false">Small Speaker Mono <kbd>M</kbd></button>
  {"<button type='button' id='btn-sfx' aria-pressed='false'>SFX: Mix <kbd>X</kbd></button>" if sfx_uri else ""}
  <button type="button" id="btn-reset">Reset <kbd>R</kbd></button>
  <button type="button" id="btn-copy-verdict">Vote for This Mix (Copy JSON)</button>
</div>

<main id="main-stage" tabindex="-1">
  <div id="status-live" class="visually-hidden" aria-live="polite"></div>
  <div class="listen-grid">
    <section class="panel" aria-label="Picture and timeline">
      {"<video id='pic' playsinline muted preload='auto'></video>" if pic_uri else "<h2>Audio-Only Master Clock</h2>"}
      <div class="scrubber-row">
        <label for="scrub" class="visually-hidden">Playback position</label>
        <input id="scrub" type="range" min="0" max="{max_dur:.3f}" step="0.01" value="0">
        <span class="pill" id="clock">0.00s / {max_dur:.2f}s</span>
      </div>
      {"<div><h2>Cue Loops (0.5s lead-in)</h2><div class='cue-chips' id='cue-chips'></div></div>" if cues_out else ""}
    </section>

    <section class="panel" aria-label="Loudness-matched mixes">
      <h2>Switch Mixes at Equal Loudness (<kbd>[</kbd> / <kbd>]</kbd>)</h2>
      <div id="track-list" style="display:flex;flex-direction:column;gap:8px;"></div>
    </section>
  </div>
</main>

<script id="listen-data" type="application/json">{_safe_json_script(payload)}</script>
<script>
{_TOOLBAR_ROVING_JS}
const DATA = JSON.parse(document.getElementById('listen-data').textContent);
const pic = document.getElementById('pic');
if (pic && DATA.picture_uri) {{
  pic.src = DATA.picture_uri;
  pic.addEventListener('loadedmetadata', () => {{
    if (!playing && curTime === 0) pic.currentTime = Math.min(1.0, (pic.duration || DATA.duration_sec) * 0.42);
  }}, {{ once: true }});
}}
const scrub = document.getElementById('scrub');
const clockEl = document.getElementById('clock');
const live = document.getElementById('status-live');
const trackList = document.getElementById('track-list');

let ctx = null;
let monoMode = false;
let sfxMode = 0; // 0 = mix + sfx, 1 = music only, 2 = sfx solo
let activeTrack = 0;
let playing = false;
let loopBounds = null;
let curTime = 0;

const audioEls = [];
const gainNodes = [];
let sfxEl = null, sfxGain = null;
let masterBus = null, hpFilter = null, lpFilter = null, monoMerger = null;

function ensureAudioGraph() {{
  if (ctx) return;
  const AC = window.AudioContext || window.webkitAudioContext;
  ctx = new AC();
  masterBus = ctx.createGain();
  hpFilter = ctx.createBiquadFilter();
  hpFilter.type = 'highpass'; hpFilter.frequency.value = 20;
  lpFilter = ctx.createBiquadFilter();
  lpFilter.type = 'lowpass'; lpFilter.frequency.value = 20000;
  masterBus.connect(hpFilter);
  hpFilter.connect(lpFilter);
  lpFilter.connect(ctx.destination);

  DATA.tracks.forEach((t, idx) => {{
    const el = new Audio(t.uri);
    el.preload = 'auto';
    const src = ctx.createMediaElementSource(el);
    const g = ctx.createGain();
    g.gain.value = idx === activeTrack ? t.gain_linear : 0;
    src.connect(g);
    g.connect(masterBus);
    audioEls.push(el);
    gainNodes.push(g);
  }});

  if (DATA.sfx_uri) {{
    sfxEl = new Audio(DATA.sfx_uri);
    sfxEl.preload = 'auto';
    const sSrc = ctx.createMediaElementSource(sfxEl);
    sfxGain = ctx.createGain();
    sfxGain.gain.value = 1.0;
    sSrc.connect(sfxGain);
    sfxGain.connect(masterBus);
  }}
  applyMixRouting();
}}

function applyMixRouting() {{
  if (!ctx) return;
  const now = ctx.currentTime;
  gainNodes.forEach((g, idx) => {{
    const want = (idx === activeTrack && sfxMode !== 2) ? DATA.tracks[idx].gain_linear : 0.0;
    g.gain.setTargetAtTime(want, now, 0.012);
  }});
  if (sfxGain) {{
    sfxGain.gain.setTargetAtTime(sfxMode === 1 ? 0.0 : 1.0, now, 0.012);
  }}
  hpFilter.frequency.setTargetAtTime(monoMode ? 280 : 20, now, 0.015);
  lpFilter.frequency.setTargetAtTime(monoMode ? 3400 : 20000, now, 0.015);
  masterBus.channelCountMode = monoMode ? 'explicit' : 'max';
  masterBus.channelCount = monoMode ? 1 : 2;
}}

const trackCards = DATA.tracks.map((t, idx) => {{
  const btn = document.createElement('button');
  btn.type = 'button';
  btn.className = 'track-card' + (idx === 0 ? ' is-active' : '');
  const head = document.createElement('div');
  head.className = 'track-head';
  const name = document.createElement('strong');
  name.textContent = t.label;
  const badge = document.createElement('span');
  badge.className = 'pill';
  badge.textContent = DATA.blind ? (t.duration_sec.toFixed(1) + 's') : (t.integrated_lufs + ' LUFS (' + (t.applied_gain_db >= 0 ? '+' : '') + t.applied_gain_db + ' dB)');
  head.append(name, badge);

  const cv = document.createElement('canvas');
  cv.className = 'wave-cv';
  cv.width = 360; cv.height = 42;
  const c2 = cv.getContext('2d');
  c2.fillStyle = '#2c3440';
  t.peaks.forEach((pk, k) => {{
    const h = Math.max(2, pk * 36);
    c2.fillRect(k * 3, (42 - h) / 2, 2, h);
  }});

  const bands = document.createElement('div');
  bands.className = 'band-bars';
  bands.textContent = 'Low ' + Math.round(t.bands.low * 100) + '% · Mid ' + Math.round(t.bands.mid * 100) + '% · High ' + Math.round(t.bands.high * 100) + '%';

  btn.append(head, cv, bands);
  btn.addEventListener('click', () => selectTrack(idx));
  trackList.appendChild(btn);
  return btn;
}});

function selectTrack(idx) {{
  activeTrack = (idx + DATA.tracks.length) % DATA.tracks.length;
  trackCards.forEach((c, i) => c.classList.toggle('is-active', i === activeTrack));
  applyMixRouting();
  live.textContent = 'Listening to ' + DATA.tracks[activeTrack].label;
}}

function seekAll(t) {{
  curTime = Math.max(0, Math.min(DATA.duration_sec, t));
  scrub.value = curTime.toFixed(3);
  clockEl.textContent = curTime.toFixed(2) + 's / ' + DATA.duration_sec.toFixed(2) + 's';
  audioEls.forEach((el) => {{ el.currentTime = Math.min(el.duration || DATA.duration_sec, curTime); }});
  if (sfxEl) sfxEl.currentTime = Math.min(sfxEl.duration || DATA.duration_sec, curTime);
  if (pic) pic.currentTime = Math.min(pic.duration || DATA.duration_sec, curTime);
}}

function setPlaying(next) {{
  ensureAudioGraph();
  if (ctx.state === 'suspended') ctx.resume();
  playing = next;
  const btn = document.getElementById('btn-play');
  btn.setAttribute('aria-pressed', String(playing));
  btn.firstChild.textContent = playing ? 'Pause ' : 'Play ';
  if (playing) {{
    seekAll(curTime);
    audioEls.forEach((el) => el.play().catch(() => {{}}));
    if (sfxEl) sfxEl.play().catch(() => {{}});
    if (pic) pic.play().catch(() => {{}});
    requestAnimationFrame(tick);
  }} else {{
    audioEls.forEach((el) => el.pause());
    if (sfxEl) sfxEl.pause();
    if (pic) pic.pause();
  }}
}}

function tick() {{
  if (!playing) return;
  const lead = audioEls[activeTrack];
  if (lead) curTime = lead.currentTime;
  if (loopBounds && curTime >= loopBounds[1]) {{
    seekAll(loopBounds[0]);
  }} else if (curTime >= DATA.duration_sec - 0.02) {{
    setPlaying(false);
    seekAll(0);
    return;
  }}
  scrub.value = curTime.toFixed(3);
  clockEl.textContent = curTime.toFixed(2) + 's / ' + DATA.duration_sec.toFixed(2) + 's';
  requestAnimationFrame(tick);
}}

const cueHost = document.getElementById('cue-chips');
if (cueHost) {{
  DATA.cues.forEach((c) => {{
    const b = document.createElement('button');
    b.type = 'button';
    b.textContent = c.start_sec.toFixed(1) + 's · ' + c.label;
    b.addEventListener('click', () => {{
      const s = Math.max(0, c.start_sec - 0.5);
      loopBounds = [s, Math.min(DATA.duration_sec, c.end_sec + 0.25)];
      seekAll(s);
      setPlaying(true);
      live.textContent = 'Looping cue ' + c.label;
    }});
    cueHost.appendChild(b);
  }});
}}

document.getElementById('btn-play').addEventListener('click', () => setPlaying(!playing));
document.getElementById('btn-prev-trk').addEventListener('click', () => selectTrack(activeTrack - 1));
document.getElementById('btn-next-trk').addEventListener('click', () => selectTrack(activeTrack + 1));
document.getElementById('btn-mono').addEventListener('click', (e) => {{
  ensureAudioGraph();
  monoMode = !monoMode;
  e.currentTarget.setAttribute('aria-pressed', String(monoMode));
  applyMixRouting();
  live.textContent = monoMode ? 'Small speaker mono simulation on' : 'Stereo full-range on';
}});
const sfxBtn = document.getElementById('btn-sfx');
if (sfxBtn) {{
  sfxBtn.addEventListener('click', () => {{
    ensureAudioGraph();
    sfxMode = (sfxMode + 1) % 3;
    const names = ['Mix', 'Music Only', 'SFX Solo'];
    sfxBtn.firstChild.textContent = 'SFX: ' + names[sfxMode] + ' ';
    sfxBtn.setAttribute('aria-pressed', String(sfxMode !== 0));
    applyMixRouting();
    live.textContent = 'Stem mode ' + names[sfxMode];
  }});
}}
document.getElementById('btn-reset').addEventListener('click', () => {{ loopBounds = null; setPlaying(false); seekAll(0); }});
document.getElementById('btn-copy-verdict').addEventListener('click', async () => {{
  const out = JSON.stringify({{
    review_id: DATA.review_id,
    winner: DATA.tracks[activeTrack].slot,
    active_label: DATA.tracks[activeTrack].label,
    checked_mono: monoMode,
  }}, null, 2);
  try {{ await navigator.clipboard.writeText(out); live.textContent = 'Copied audio verdict JSON'; }}
  catch {{ window.prompt('Copy audio verdict JSON:', out); }}
}});
scrub.addEventListener('input', () => {{ loopBounds = null; seekAll(parseFloat(scrub.value)); }});

document.addEventListener('keydown', (e) => {{
  if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') return;
  if (e.key === ' ') {{ e.preventDefault(); setPlaying(!playing); }}
  else if (e.key === '[') selectTrack(activeTrack - 1);
  else if (e.key === ']') selectTrack(activeTrack + 1);
  else if (e.key === 'm' || e.key === 'M') document.getElementById('btn-mono').click();
  else if ((e.key === 'x' || e.key === 'X') && sfxBtn) sfxBtn.click();
  else if (e.key === 'r' || e.key === 'R') document.getElementById('btn-reset').click();
}});
</script>
</body>
</html>
"""
    out_path.write_text(html_doc, encoding="utf-8")
    unused = _unused_blind_options(blind, seed, key_out)
    return {
        "ok": True,
        "room": "listen-room",
        "html": str(out_path),
        "blind": blind,
        "answer_key": key_path_str,
        "target_lufs": target_lufs,
        "track_count": len(public_tracks),
        "tracks": [
            {
                "slot": t["slot"],
                "label": t["label"],
                "integrated_lufs": t["integrated_lufs"],
                "true_peak_dbtp": t["true_peak_dbtp"],
                "applied_gain_db": t["applied_gain_db"],
            }
            for t in public_tracks
        ],
        **({"unused": unused} if unused else {}),
    }
