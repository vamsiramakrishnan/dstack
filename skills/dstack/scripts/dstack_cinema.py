#!/usr/bin/env python3
"""dstack v7.0 Playable 3D World, 1P Generative Media & Cross-Skill Cinema Engine CLI.

Powers gesture-explorable, playable multi-world 3D presentations and visual essays:
  1. `cinema_scaffold`: scaffolds modular `scenes/01_*.js .. NN_*.js` with playable 3D `hotspots`,
     Nano Banana 3 PBR relief hooks (`applyPBR`), and daylight physicality defaults.
  2. `cinema_bundle`: packs cached Three.js + optional `media_bundle.js` (`window.__DSTACK_MEDIA__`
     from `dstack_media.py`) + `cinema_foley.js` + `cinema_engine.js` + `scenes/*.js` into ONE
     zero-CDN, CSP-proof, mobile-accessible HTML artifact with SVG-tethered spatial pop-up typography.
  3. `cinema_qa`: launches Playwright Chromium (SwiftShader WebGL), captures every `(scene, beat)`
     and mid-transition frame, verifies Cross-Skill Studio Bus (`window.renderAt` / `window.__essay`),
     verifies the `+32°/+16°` 3D Orbit-Proof parallax gate (`setOrbit(32, 16)`), inspects Playable
     World capabilities (hotspots, PBR maps, Omni videos, Lyria loops), scores Taste ($T^+$/$T^-$),
     and stitches `cinema_qa_sheet.jpg` for someone to look at.
"""

from __future__ import annotations

import html
import json
import re
import shutil
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import quote

import dstack_darkroom
from dstack_bundle import bundle_js
from PIL import Image, ImageChops, ImageDraw, ImageStat

SKILL_DIR = Path(__file__).resolve().parent.parent
RUNTIME_DIR = SKILL_DIR / "runtime"
DEFAULT_MANIFOLD_PATH = SKILL_DIR / "data" / "default_taste_manifold.json"


def _inline_script(source: str) -> str:
    return re.sub(r"</(?=script\b)", r"<\\/", source, flags=re.IGNORECASE)


def cinema_scaffold(
    out_dir: str | Path,
    *,
    title: str = "Untitled Playable 3D World Atlas",
    scenes: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Scaffold a modular Playable 3D World project directory ready for parallel per-world authoring."""
    root = Path(out_dir).resolve()
    scenes_dir = root / "scenes"
    scenes_dir.mkdir(parents=True, exist_ok=True)

    scene_specs = scenes or [
        {"id": "transfer", "title": "Release one ball"},
        {"id": "gap", "title": "Break the chain"},
        {"id": "pair", "title": "Release two balls"},
    ]
    common = root / "scene-common.js"
    if not common.exists():
        shutil.copyfile(RUNTIME_DIR / "cradle.js", common)

    created_files: list[str] = []
    manifest_entries: list[dict[str, Any]] = []
    for idx, sp in enumerate(scene_specs, start=1):
        sid = re.sub(r"[^a-z0-9_-]+", "-", str(sp.get("id") or f"scene-{idx}").lower()).strip("-") or f"scene-{idx}"
        stitle = str(sp.get("title") or f"Scene {idx}")
        enter = str(sp.get("enterWith") or "fade")
        fname = f"{idx:02d}_{sid.replace('-', '_')}.js"
        fpath = scenes_dir / fname
        shot = {"id": sid, "title": stitle, "enterWith": enter}
        if not scenes:
            shot.update(count=2 if idx == 3 else 1, gap=idx == 2, yaw=(16, 0, -16)[idx - 1])
        fpath.write_text(
            f"window.__CINEMA_SCENES__.push(cradleShot({json.dumps(shot, indent=2)}));\n",
            encoding="utf-8",
        )
        created_files.append(str(fpath))
        manifest_entries.append({"file": f"scenes/{fname}", "id": sid, "title": stitle, "enterWith": enter})

    manifest = {"title": title, "engine": "dstack-playable-world-v7.0", "scenes": manifest_entries}
    mpath = root / "manifest.json"
    mpath.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    return {
        "ok": True,
        "command": "cinema-scaffold",
        "project_dir": str(root),
        "manifest_path": str(mpath),
        "common_path": str(common),
        "scene_count": len(created_files),
        "scenes": created_files,
    }


def cinema_bundle(
    project_dir: str | Path,
    out_html: str | Path,
    *,
    title: str | None = None,
) -> dict[str, Any]:
    """Bundle Three.js + optional media_bundle.js + cinema_foley.js + cinema_engine.js + scenes/*.js into one zero-CDN HTML."""
    proj = Path(project_dir).resolve()
    scenes_dir = proj / "scenes"
    if not scenes_dir.is_dir():
        raise FileNotFoundError(f"Scenes directory not found: {scenes_dir}")

    scene_files = sorted(scenes_dir.glob("*.js"))
    if not scene_files:
        raise ValueError(f"No scene JS files found under {scenes_dir}")

    manifest_title = title
    manifest_ui = "pins"
    mpath = proj / "manifest.json"
    if mpath.is_file():
        try:
            manifest_data = json.loads(mpath.read_text(encoding="utf-8"))
            if manifest_title is None:
                manifest_title = str(manifest_data.get("title") or "")
            raw_ui = str(manifest_data.get("ui") or "pins").strip().lower()
            if raw_ui in ("pins", "diegetic", "silent"):
                manifest_ui = raw_ui
        except Exception:
            pass
    doc_title = html.escape(manifest_title or proj.name)

    three_iife = bundle_js(
        'import * as THREE from "three";\n'
        'import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";\n'
        'import { EffectComposer } from "three/examples/jsm/postprocessing/EffectComposer.js";\n'
        'import { RenderPass } from "three/examples/jsm/postprocessing/RenderPass.js";\n'
        'import { UnrealBloomPass } from "three/examples/jsm/postprocessing/UnrealBloomPass.js";\n'
        'import { ShaderPass } from "three/examples/jsm/postprocessing/ShaderPass.js";\n'
        'import { OutputPass } from "three/examples/jsm/postprocessing/OutputPass.js";\n'
        'import { GTAOPass } from "three/examples/jsm/postprocessing/GTAOPass.js";\n'
        'import { BokehPass } from "three/examples/jsm/postprocessing/BokehPass.js";\n'
        'import { SMAAPass } from "three/examples/jsm/postprocessing/SMAAPass.js";\n'
        'import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";\n'
        'window.THREE = THREE;\n'
        'window.THREE_ADDONS = { RoomEnvironment, EffectComposer, RenderPass, UnrealBloomPass, ShaderPass, OutputPass, GTAOPass, BokehPass, SMAAPass, RoundedBoxGeometry };\n'
    )
    foley_src = (RUNTIME_DIR / "cinema_foley.js").read_text(encoding="utf-8")
    engine_src = (RUNTIME_DIR / "cinema_engine.js").read_text(encoding="utf-8")

    media_js_path = proj / "media_bundle.js"
    has_media_bundle = media_js_path.is_file()
    media_script_block = ""
    if has_media_bundle:
        raw_media = _inline_script(media_js_path.read_text(encoding="utf-8"))
        media_script_block = f"<script>\n{raw_media}\n</script>\n"

    scene_chunks: list[str] = []
    common = proj / "scene-common.js"
    if common.is_file():
        scene_chunks.append(_inline_script(common.read_text(encoding="utf-8")) + "\n")
    for sf in scene_files:
        safe = _inline_script(sf.read_text(encoding="utf-8"))
        scene_chunks.append(f"// === {json.dumps(sf.name)} ===\n{safe}\n")

    default_tokens: dict[str, str] = {
        "--world-fov-scale": "1",
        "--world-zoom-default": "1",
        "--world-exposure": "1.02",
        "--world-sun-intensity": "1",
        "--world-env-intensity": "1",
        "--world-cyclorama-opacity": "0.24",
        "--world-pbr-normal-scale": "1",
        "--pin-card-bg": "#fcfaf5",
        "--pin-card-ink": "#15181f",
        "--pin-accent": "#2b5cff",
        "--pin-title-size": "16.5px",
    }
    tokens_json_path = proj / "tokens.json"
    if tokens_json_path.is_file():
        try:
            loaded_tokens = json.loads(tokens_json_path.read_text(encoding="utf-8"))
            if isinstance(loaded_tokens, dict):
                for tk, tv in loaded_tokens.items():
                    if isinstance(tk, str) and tk.startswith("--") and isinstance(tv, (str, int, float)):
                        default_tokens[tk] = str(tv)
        except Exception:
            pass
    tokens_css = "\n".join(f"  {tk}: {tv};" for tk, tv in default_tokens.items())

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<title>{doc_title}</title>
<style id="dstack-tokens">:root {{
{tokens_css}
}}</style>
<style>
  :root {{
    --bg:#f4f2ed;
    --panel:rgba(16,18,24,0.93);
    --paper-card:var(--pin-card-bg, #fcfaf5);
    --paper-ink:var(--pin-card-ink, #15181f);
    --paper-sub:#464c58;
    --paper-line:rgba(21,24,31,0.22);
    --text:#f3f2ee;
    --dim:#a3aab7;
    --sel:var(--pin-accent, #2b5cff);
    --brass:#a67c2e;
    --target-size:32px;
  }}
  @media (pointer: coarse), (max-width: 720px) {{ :root {{ --target-size:44px; }} }}
  html, body {{
    height:100%; height:100dvh; margin:0; padding:0; overflow:hidden;
    overscroll-behavior:none; background:var(--bg); color:var(--text);
    font:15px/1.48 -apple-system,BlinkMacSystemFont,"Inter","Geist","Segoe UI",sans-serif;
    -webkit-user-select:none; user-select:none; -webkit-tap-highlight-color:transparent;
  }}
  #stage {{
    position:fixed; inset:0; width:100%; height:100%; height:100dvh;
    display:block; outline:none; touch-action:none; background:var(--bg); cursor:grab;
    --active-fov-scale:var(--world-fov-scale, 1);
    --active-zoom-default:var(--world-zoom-default, 1);
    --active-exposure:var(--world-exposure, 1.02);
    --active-sun-intensity:var(--world-sun-intensity, 1);
    --active-env-intensity:var(--world-env-intensity, 1);
    --active-cyclorama-opacity:var(--world-cyclorama-opacity, 0.24);
    --active-pbr-normal-scale:var(--world-pbr-normal-scale, 1);
  }}
  :where(button, input):focus-visible {{
    outline:2px solid var(--sel);
    outline-offset:3px;
  }}

  /* 3D-Projected Spatial Pop-Up Typography & 45-degree SVG Leader Pins */
  #spatial-pins {{
    position:fixed; inset:0; pointer-events:none; z-index:24;
    transition:opacity 180ms ease-out;
  }}
  .pin-svg {{
    position:absolute; inset:0; width:100%; height:100%; overflow:hidden; pointer-events:none;
  }}
  .pin-leader {{
    fill:none; stroke:rgba(22,25,32,0.56); stroke-width:1.35;
    stroke-dasharray:3 2; transition:opacity 160ms ease-out;
  }}
  .pin-anchor-dot {{
    fill:var(--sel); stroke:#ffffff; stroke-width:1.6;
  }}
  .pin-beacon {{
    position:absolute; left:0; top:0; pointer-events:auto;
    display:inline-flex; align-items:center; justify-content:center; gap:6px;
    min-inline-size:var(--target-size); min-block-size:var(--target-size); padding:4px 10px 4px 6px;
    border-radius:999px; border:1px solid rgba(20,23,30,0.22);
    background:var(--paper-card); color:var(--paper-ink);
    box-shadow:0 4px 14px rgba(15,18,26,0.14);
    font:600 12px/1 ui-monospace,"SF Mono",SFMono-Regular,Menlo,monospace;
    cursor:pointer; will-change:transform,opacity;
    transition:box-shadow 150ms ease-out, background-color 150ms ease-out, border-color 150ms ease-out;
  }}
  .pin-beacon:hover {{
    box-shadow:0 6px 18px rgba(15,18,26,0.20);
    border-color:var(--sel);
  }}
  .pin-beacon:active {{ transform:scale(0.96); }}
  .pin-beacon.is-active {{
    background:#171a22; color:#f8f7f3; border-color:var(--sel);
    box-shadow:0 6px 20px rgba(43,92,255,0.26);
  }}
  .pin-num {{
    display:inline-grid; place-items:center; width:20px; height:20px;
    border-radius:50%; background:rgba(21,24,31,0.10); font-size:12px;
  }}
  .pin-beacon.is-active .pin-num {{ background:var(--sel); color:#fff; }}
  .pin-chip {{ letter-spacing:0.01em; white-space:nowrap; }}
  @media (max-width: 600px) {{
    .pin-chip {{ display:none; }}
    .pin-beacon {{ padding:4px; }}
  }}

  .pin-portal {{
    position:absolute; left:0; top:0; pointer-events:auto;
    display:inline-flex; align-items:center; gap:7px;
    min-block-size:var(--target-size); padding:5px 12px;
    border-radius:999px; border:1px solid rgba(166,124,46,0.55);
    background:rgba(26,23,18,0.94); color:#f7efe0;
    box-shadow:0 6px 18px rgba(0,0,0,0.22);
    font:600 12px/1 ui-monospace,"SF Mono",SFMono-Regular,Menlo,monospace;
    cursor:pointer; transition:box-shadow 150ms ease-out, scale 150ms ease-out;
  }}
  .pin-portal:hover {{ border-color:#e2b969; box-shadow:0 8px 22px rgba(0,0,0,0.28); }}
  .pin-portal:active {{ scale:0.96; }}
  @media (max-height: 450px) {{ .pin-portal {{ display:none; }} }}

  .pin-card {{
    position:absolute; left:0; top:0; pointer-events:auto; z-index:6;
    box-sizing:border-box; padding:14px 16px 13px;
    border-radius:10px; border:1px solid rgba(21,24,31,0.18);
    background:var(--paper-card); color:var(--paper-ink);
    box-shadow:0 14px 34px rgba(14,17,24,0.16), 0 1px 0 rgba(255,255,255,0.8) inset;
    transform-origin:center bottom;
    animation:pin-fade 160ms ease-out both;
  }}
  .pin-card.is-sky {{
    background:rgba(15,25,42,0.95); color:#f4f7fc;
    border-color:rgba(216,228,248,0.26);
    box-shadow:0 16px 38px rgba(5,10,20,0.42);
  }}
  @media (prefers-reduced-motion: no-preference) {{
    .pin-card {{
      animation:pin-grow 240ms ease-out both, pin-fade 150ms ease-out both;
    }}
  }}
  @keyframes pin-grow {{ from {{ scale:0.96; }} }}
  @keyframes pin-fade {{ from {{ opacity:0; }} }}
  .pin-card-head {{
    display:flex; align-items:center; justify-content:space-between; gap:8px; margin-bottom:5px;
  }}
  .pin-badge {{
    font:600 12px/1.2 ui-monospace,"SF Mono",SFMono-Regular,Menlo,monospace;
    letter-spacing:0.05em; text-transform:uppercase; color:var(--sel);
  }}
  .pin-card.is-sky .pin-badge {{ color:#8fb4ff; }}
  .pin-close {{
    all:unset; cursor:pointer; display:grid; place-items:center;
    width:24px; height:24px; border-radius:50%;
    color:rgba(21,24,31,0.55); font-size:16px; line-height:1;
  }}
  .pin-card.is-sky .pin-close {{ color:rgba(240,245,255,0.68); }}
  .pin-close:hover {{ background:rgba(21,24,31,0.08); }}
  .pin-title {{
    margin:0 0 5px; font-size:var(--pin-title-size, 16.5px); line-height:1.22; font-weight:600; letter-spacing:-0.018em;
  }}
  .pin-body {{
    margin:0; font-size:13.2px; line-height:1.45; color:var(--paper-sub); text-wrap:pretty;
  }}
  .pin-card.is-sky .pin-body {{ color:rgba(232,239,250,0.84); }}
  .pin-bridge {{
    margin-top:8px; padding-top:7px; border-top:1px solid rgba(21,24,31,0.10);
    font:500 12px/1.35 ui-monospace,"SF Mono",SFMono-Regular,Menlo,monospace;
    color:rgba(21,24,31,0.72);
  }}
  .pin-card.is-sky .pin-bridge {{ border-top-color:rgba(220,232,250,0.16); color:rgba(218,230,248,0.80); }}
  .pin-actions {{ display:flex; align-items:center; justify-content:flex-end; margin-top:9px; }}
  .pin-act-btn {{
    border:1px solid rgba(43,92,255,0.28); border-radius:6px;
    background:rgba(43,92,255,0.09); color:var(--sel);
    padding:5px 10px; min-block-size:28px; min-inline-size:var(--target-size);
    font:600 12px/1 ui-monospace,"SF Mono",SFMono-Regular,Menlo,monospace;
    cursor:pointer; transition:background-color 140ms ease-out, scale 140ms ease-out;
  }}
  .pin-card.is-sky .pin-act-btn {{
    background:rgba(143,180,255,0.16); color:#d8e5ff; border-color:rgba(143,180,255,0.38);
  }}
  .pin-act-btn:hover {{ background:rgba(43,92,255,0.17); }}
  .pin-act-btn:active {{ scale:0.97; }}
  @media (pointer: coarse), (max-width: 720px) {{
    .pin-close {{ width:var(--target-size); height:var(--target-size); font-size:20px; margin:-8px -8px -8px 0; }}
    .pin-act-btn {{ min-block-size:var(--target-size); padding:8px 14px; font-size:12.5px; }}
  }}

  /* Tactile Bottom World Exploration Dock */
  #world-dock {{
    position:fixed; left:50%; bottom:max(12px, env(safe-area-inset-bottom, 0px));
    transform:translateX(-50%); z-index:30;
    display:flex; align-items:center; gap:5px;
    padding:5px 8px; border-radius:999px;
    background:rgba(22,24,31,0.93); border:1px solid rgba(245,243,238,0.18);
    box-shadow:0 8px 26px rgba(10,12,18,0.26);
    width:max-content;
    max-width:calc(100% - 16px - env(safe-area-inset-left, 0px) - env(safe-area-inset-right, 0px));
  }}
  .dock-btn, .dock-spot {{
    border:none; background:transparent; color:#f2f0ea;
    min-inline-size:var(--target-size); min-block-size:var(--target-size);
    padding:0 8px; border-radius:999px; cursor:pointer;
    font:600 12px/1 ui-monospace,"SF Mono",SFMono-Regular,Menlo,monospace;
    display:inline-flex; align-items:center; justify-content:center;
    transition:background-color 140ms ease-out, scale 140ms ease-out, opacity 140ms ease-out;
  }}
  .dock-btn:hover:not(:disabled), .dock-spot:hover {{ background:rgba(255,255,255,0.13); }}
  .dock-btn:active:not(:disabled), .dock-spot:active {{ scale:0.95; }}
  .dock-btn:disabled {{ opacity:0.34; cursor:default; }}
  .dock-btn.is-on {{ color:#8fb4ff; background:rgba(43,92,255,0.22); }}
  .dock-layer {{ padding:0 10px; color:#d7dce6; border:1px solid rgba(255,255,255,0.12); }}
  .dock-spots {{
    display:inline-flex; align-items:center; gap:3px;
    padding:0 4px; border-left:1px solid rgba(255,255,255,0.12); border-right:1px solid rgba(255,255,255,0.12);
  }}
  .dock-spot {{ min-inline-size:28px; min-block-size:28px; padding:0 6px; font-size:12px; color:#b9c0ce; }}
  @media (pointer: coarse), (max-width: 720px) {{ .dock-spot {{ min-inline-size:var(--target-size); min-block-size:var(--target-size); }} }}
  .dock-spot.is-active {{ background:var(--sel); color:#ffffff; }}

  /* Presenter & Overview Drawers */
  #ui {{ position:fixed; inset:0; pointer-events:none; z-index:40; }}
  #ui > * {{ pointer-events:auto; }}
  .scene-intervention {{
    position:absolute; right:max(12px, env(safe-area-inset-right, 0px));
    bottom:max(58px, calc(50px + env(safe-area-inset-bottom, 0px)));
    max-width:min(320px, calc(100% - 24px - env(safe-area-inset-left, 0px) - env(safe-area-inset-right, 0px)));
    padding:2px 12px 8px; border-radius:6px;
    background:#fcfbf8; color:#191a19; box-shadow:0 4px 16px rgba(10,12,18,0.14), 0 0 0 1px #777;
  }}
  .scene-intervention label {{ display:flex; align-items:center; gap:8px; min-block-size:44px; cursor:pointer; font-weight:600; }}
  .scene-intervention input {{ inline-size:1.2em; aspect-ratio:1; margin:0; accent-color:var(--sel); cursor:pointer; }}
  .scene-intervention output {{ display:block; font-size:13px; }}

  #ui .scene-caption {{
    position:absolute; left:5vw; top:max(5vh, env(safe-area-inset-top)); color:#14262b; pointer-events:none;
  }}
  .scene-caption small {{ font:600 12px/1.3 ui-monospace,monospace; text-transform:uppercase; letter-spacing:.13em; }}
  .scene-caption h1 {{ font:normal clamp(29px,4vw,62px)/1.08 Georgia,serif; margin:6px 0 0; letter-spacing:-.045em; }}
  .scene-intervention.has-caption {{
    right:5vw; top:max(5vh, env(safe-area-inset-top)); bottom:auto; max-width:245px;
    padding:0; box-shadow:none; background:none; color:#14262b; font-size:15px;
  }}
  .scene-intervention.has-caption input {{ margin:0; accent-color:#a12c1b; }}
  .scene-intervention.has-caption output {{ font-size:14px; line-height:1.35; }}
  #world-dock.has-caption {{ background:#14262b; padding:5px; }}
  #world-dock.has-caption .dock-spot {{ padding:0 14px; font:600 14px/1 system-ui,sans-serif; }}
  #world-dock.has-caption .dock-spot.is-active {{ color:#14262b; background:#f7f2e8; }}
  @media (max-width:720px) {{
    .scene-intervention.has-caption {{ top:auto; bottom:12vh; left:5vw; max-width:90vw; }}
    #world-dock.has-caption .dock-layer {{ display:none; }}
    #world-dock.has-caption .dock-spot {{ padding:0 8px; }}
    #world-dock.has-caption {{ gap:1px; }}
  }}
  @media (max-width:380px) {{
    #world-dock.has-caption [data-act="sound"] {{ display:none; }}
  }}
  @media (max-height:520px) {{
    #ui .scene-caption {{ top:10px; left:12px; }}
    .scene-caption small, .scene-intervention.has-caption output {{ display:none; }}
    .scene-caption h1 {{ font-size:20px; }}
    .scene-intervention.has-caption {{ top:6px; right:12px; bottom:auto; left:auto; }}
    #world-dock.has-caption {{ bottom:4px; }}
  }}

  body.idle {{ cursor:none; }}
  body.idle #world-dock {{ opacity:0.35; }}
  .notes {{ position:absolute; left:0; right:0; bottom:0; padding:18px max(28px, env(safe-area-inset-right, 0px)) calc(18px + env(safe-area-inset-bottom, 0px)) max(28px, env(safe-area-inset-left, 0px)); background:var(--panel); border-top:1px solid rgba(243,242,238,0.14); display:grid; grid-template-columns:minmax(0,1fr) auto; gap:8px 32px; align-items:start; }}
  .notes p {{ margin:0; max-width:72ch; font-size:17px; white-space:pre-line; text-wrap:pretty; overflow-wrap:break-word; }}
  .notes .meta {{ color:var(--dim); font-family:ui-monospace,SFMono-Regular,Menlo,monospace; font-size:13px; font-variant-numeric:tabular-nums; text-align:right; white-space:nowrap; }}
  .over {{ position:absolute; inset:0; background:rgba(12,13,17,0.96); overflow:auto; -webkit-overflow-scrolling:touch; padding:max(24px, env(safe-area-inset-top, 0px)) max(24px, env(safe-area-inset-right, 0px)) max(28px, env(safe-area-inset-bottom, 0px)) max(24px, env(safe-area-inset-left, 0px)); display:grid; grid-template-columns:repeat(auto-fill,minmax(min(280px,100%),1fr)); gap:22px; align-content:start; }}
  .over button {{ all:unset; cursor:pointer; display:grid; gap:8px; min-block-size:var(--target-size); min-inline-size:var(--target-size); }}
  .over .th {{ aspect-ratio:16/9; background:#1c2029 center/cover; border-radius:4px; outline:2px solid rgba(243,242,238,0.14); outline-offset:3px; }}
  .over button:hover .th, .over button:focus-visible .th, .over button[aria-current=true] .th {{ outline-color:var(--sel); }}
  .over span {{ color:var(--dim); font-size:13px; font-family:ui-monospace,SFMono-Regular,Menlo,monospace; text-wrap:balance; }}
  .ladder, .over {{ grid-auto-rows:max-content; }}
  .ladder {{ position:absolute; inset:0; background:rgba(12,13,17,0.96); overflow:auto; -webkit-overflow-scrolling:touch; padding:max(24px, env(safe-area-inset-top, 0px)) max(28px, env(safe-area-inset-right, 0px)) max(32px, env(safe-area-inset-bottom, 0px)) max(28px, env(safe-area-inset-left, 0px)); display:grid; gap:10px; align-content:start; max-width:980px; margin:0 auto; }}
  .ladder button {{ all:unset; cursor:pointer; display:grid; grid-template-columns:56px minmax(0,1fr); gap:14px; padding:12px 16px; border-radius:6px; border:1px solid rgba(243,242,238,0.12); background:rgba(24,27,36,0.78); min-block-size:var(--target-size); }}
  .ladder button:hover, .ladder button:focus-visible, .ladder button[aria-current=true] {{ border-color:var(--sel); background:rgba(43,92,255,0.14); }}
  .ladder .lnum {{ font-family:ui-monospace,SFMono-Regular,Menlo,monospace; font-size:13px; color:var(--dim); font-variant-numeric:tabular-nums; padding-top:2px; }}
  .ladder .lbody {{ display:grid; gap:3px; }}
  .ladder .ltitle {{ font-weight:600; font-size:15px; color:var(--text); }}
  .ladder .lchain {{ font-size:12.5px; color:var(--dim); font-family:ui-monospace,SFMono-Regular,Menlo,monospace; }}
  .help {{ position:absolute; right:max(24px, env(safe-area-inset-right, 0px)); bottom:max(68px, env(safe-area-inset-bottom, 0px)); background:var(--panel); border:1px solid rgba(243,242,238,0.16); border-radius:8px; padding:18px 22px; display:grid; grid-template-columns:auto auto; gap:6px 22px; font-size:13px; }}
  .help b {{ font-family:ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--text); }}
  .help span {{ color:var(--dim); }}
  @media (max-width: 560px) {{
    /* Two rows: moving between scenes, then the controls of this scene. */
    #world-dock:not(.has-caption) {{ flex-wrap:wrap; justify-content:center; border-radius:18px; padding:6px 8px; gap:4px; }}
    #world-dock:not(.has-caption)::before {{ content:""; order:1; flex-basis:100%; }}
    #world-dock:not(.has-caption) :is(.dock-spots, [data-act="reset"], [data-act="sound"]) {{ order:2; }}
    .dock-spots {{ border-left:0; border-right:0; padding:0 2px; }}
    .scene-intervention:not(.has-caption) {{ bottom:max(122px, calc(114px + env(safe-area-inset-bottom, 0px))); }}
    .notes {{
      grid-template-columns:1fr;
      padding:14px max(16px, env(safe-area-inset-right, 0px)) calc(14px + env(safe-area-inset-bottom, 0px)) max(16px, env(safe-area-inset-left, 0px));
    }}
    .notes p {{ font-size:15px; }}
    .notes .meta {{ text-align:left; white-space:normal; }}
    .ladder {{
      padding:max(16px, env(safe-area-inset-top, 0px)) max(14px, env(safe-area-inset-right, 0px)) max(24px, env(safe-area-inset-bottom, 0px)) max(14px, env(safe-area-inset-left, 0px));
    }}
    .ladder button {{ grid-template-columns:44px minmax(0,1fr); gap:10px; padding:12px; }}
    .help {{
      left:max(12px, env(safe-area-inset-left, 0px)); right:max(12px, env(safe-area-inset-right, 0px));
      bottom:max(122px, calc(114px + env(safe-area-inset-bottom, 0px))); padding:14px 16px; gap:6px 14px;
    }}
  }}

  /* Diegetic / Silent Cinema Mode */
  #diegetic-reticle {{
    position:fixed; left:0; top:0; width:24px; height:24px; margin:-12px 0 0 -12px;
    border-radius:50%; pointer-events:none; z-index:35; opacity:0;
    border:1.5px solid rgba(255,252,245,0.92);
    box-shadow:0 0 0 1px rgba(15,18,24,0.46), 0 0 12px rgba(255,252,245,0.22);
    transform:var(--reticle-pos, translate3d(-99px,-99px,0)) scale(0.72);
    transition:opacity 140ms ease-out, transform 140ms ease-out;
  }}
  #diegetic-reticle.is-hover {{ opacity:1; transform:var(--reticle-pos, translate3d(-99px,-99px,0)) scale(1); }}
  #diegetic-reticle.is-pulse {{ opacity:1; transform:var(--reticle-pos, translate3d(-99px,-99px,0)) scale(1.38); }}

  body.ui-diegetic.idle {{ cursor:auto; }}
  body.ui-diegetic #spatial-pins {{ display:none; }}
  body.ui-diegetic #world-dock {{
    padding:4px 10px; gap:4px;
    background:rgba(14,16,22,0.56);
    backdrop-filter:blur(12px); -webkit-backdrop-filter:blur(12px);
    border:1px solid rgba(255,255,255,0.20);
    box-shadow:0 6px 22px rgba(0,0,0,0.18);
    transition:opacity 420ms ease;
  }}
  body.ui-diegetic.idle #world-dock {{ opacity:0.26; }}
  body.ui-diegetic #world-dock:hover,
  body.ui-diegetic #world-dock:focus-within {{ opacity:0.96; }}
  .dock-dots {{ display:inline-flex; align-items:center; gap:2px; padding-right:2px; }}
  .dock-dot-btn {{
    all:unset; cursor:pointer; display:inline-grid; place-items:center;
    min-inline-size:24px; min-block-size:26px; border-radius:999px;
  }}
  @media (pointer: coarse), (max-width: 720px) {{ .dock-dot-btn {{ min-inline-size:var(--target-size); min-block-size:var(--target-size); }} }}
  .dock-dot {{
    width:7px; height:7px; border-radius:999px;
    background:rgba(255,255,255,0.42);
    transition:width 220ms ease-out, background-color 180ms ease-out;
  }}
  .dock-dot-btn:hover .dock-dot {{ background:rgba(255,255,255,0.82); }}
  .dock-dot-btn.is-active .dock-dot {{ width:18px; background:rgba(255,255,255,0.96); }}
  .dock-sep {{
    width:1px; height:14px; background:rgba(255,255,255,0.18); margin:0 2px;
  }}
  .dock-icon {{
    border:none; background:transparent; color:rgba(255,255,255,0.78);
    min-inline-size:26px; min-block-size:26px; padding:0 4px;
    border-radius:999px; cursor:pointer;
    font:600 12px/1 ui-monospace,"SF Mono",SFMono-Regular,Menlo,monospace;
    display:inline-flex; align-items:center; justify-content:center;
    transition:background-color 140ms ease-out, color 140ms ease-out, scale 140ms ease-out;
  }}
  @media (pointer: coarse), (max-width: 720px) {{ .dock-icon {{ min-inline-size:var(--target-size); min-block-size:var(--target-size); }} }}
  .dock-icon:hover {{ background:rgba(255,255,255,0.14); color:#ffffff; }}
  .dock-icon.is-on {{ background:rgba(255,255,255,0.22); color:#ffffff; }}

  .field-notes {{
    position:fixed; left:max(18px, env(safe-area-inset-left, 0px));
    bottom:max(62px, calc(54px + env(safe-area-inset-bottom, 0px)));
    max-width:min(348px, calc(100vw - 36px));
    padding:14px 16px; border-radius:12px;
    background:rgba(15,17,22,0.88);
    backdrop-filter:blur(16px); -webkit-backdrop-filter:blur(16px);
    color:#f4f2ec; border:1px solid rgba(255,255,255,0.14);
    box-shadow:0 16px 40px rgba(0,0,0,0.34);
  }}
  .fn-head {{
    display:flex; align-items:center; justify-content:space-between; margin-bottom:5px;
  }}
  .fn-kicker {{
    font:600 12px/1 ui-monospace,"SF Mono",SFMono-Regular,Menlo,monospace;
    letter-spacing:0.06em; color:rgba(244,242,236,0.58);
  }}
  .fn-close {{
    all:unset; cursor:pointer; width:24px; height:24px; border-radius:50%;
    display:grid; place-items:center; color:rgba(244,242,236,0.68); font-size:16px;
  }}
  .fn-close:hover {{ background:rgba(255,255,255,0.12); color:#ffffff; }}
  .fn-title {{ margin:0 0 6px; font-size:15px; line-height:1.25; font-weight:600; }}
  .fn-body {{ margin:0; font-size:13px; line-height:1.45; color:rgba(244,242,236,0.82); text-wrap:pretty; }}
  .fn-toggles {{ display:flex; flex-wrap:wrap; gap:6px; margin-top:11px; }}
  .fn-pill {{
    border:1px solid rgba(255,255,255,0.18); border-radius:999px;
    background:rgba(255,255,255,0.06); color:#f4f2ec;
    padding:5px 10px; min-block-size:28px; cursor:pointer;
    font:600 12px/1 ui-monospace,"SF Mono",SFMono-Regular,Menlo,monospace;
  }}
  .fn-pill:hover {{ background:rgba(255,255,255,0.14); }}
  .fn-pill.is-on {{ background:rgba(244,242,236,0.92); color:#121318; border-color:transparent; }}
  .fn-pill.is-warn {{ background:rgba(235,64,42,0.88); color:#ffffff; border-color:transparent; }}
  @media (pointer: coarse), (max-width: 720px) {{ .fn-pill, .fn-close {{ min-inline-size:var(--target-size); min-block-size:var(--target-size); }} }}
</style>
</head>
<body>
<main>
  <canvas id="stage" tabindex="0" aria-label="{doc_title}"></canvas>
</main>
<div id="spatial-pins"></div>
<nav id="world-dock" aria-label="3D World Controls"></nav>
<div id="ui"></div>
<script>
{three_iife}
</script>
{media_script_block}<script>
{foley_src}
</script>
<script>
{engine_src}
</script>
<script>
window.__CINEMA_SCENES__ = [];
{''.join(scene_chunks)}
window.bootCinemaDeck(THREE, window.__CINEMA_SCENES__, {{ uiMode: {json.dumps(manifest_ui)} }});
</script>
</body>
</html>
"""
    out_p = Path(out_html).resolve()
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(html_doc, encoding="utf-8")

    src_assets = (proj / "assets")
    has_assets_dir = src_assets.is_dir()
    if has_assets_dir:
        dst_assets = out_p.parent / "assets"
        if src_assets.resolve() != dst_assets.resolve():
            shutil.copytree(
                src_assets,
                dst_assets,
                dirs_exist_ok=True,
                ignore=shutil.ignore_patterns("swatches", "*.raw.*", "style_bible.jpg", "world_media_manifest.json"),
            )

    has_external_cdn = bool(
        re.search(
            r"""(?:src|href)\s*=\s*["']https?://|@import\s+url\(\s*["']?https?://""",
            html_doc,
            re.IGNORECASE,
        )
    )

    return {
        "ok": True,
        "command": "cinema-bundle",
        "out_html": str(out_p),
        "scene_count": len(scene_files),
        "scenes": [f.name for f in scene_files],
        "has_media_bundle": has_media_bundle,
        "has_assets_dir": has_assets_dir,
        "bytes": out_p.stat().st_size,
        "zero_cdn": not has_external_cdn,
    }


class _QuietStaticHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return


def cinema_qa(
    html_path: str | Path,
    out_dir: str | Path,
    *,
    viewport: tuple[int, int] = (1280, 720),
    capture_transitions: bool = True,
    strict_taste: bool = True,
    manifold_path: str | Path | None = None,
    verify_orbit: bool = True,
) -> dict[str, Any]:
    """Capture every (scene, beat) + mid-transition frame, verify Cross-Skill Bus & +32°/+16° 3D Orbit Proof, and score Taste."""
    from playwright.sync_api import sync_playwright

    hp = Path(html_path).resolve()
    if not hp.is_file():
        raise FileNotFoundError(f"HTML deck not found: {hp}")

    resolved_manifold = Path(manifold_path).resolve() if manifold_path else None
    if resolved_manifold is not None and not resolved_manifold.is_file():
        raise FileNotFoundError(f"Manifold file not found: {resolved_manifold}")
    use_manifold = resolved_manifold is not None

    out_p = Path(out_dir).resolve()
    out_p.mkdir(parents=True, exist_ok=True)
    vw, vh = int(viewport[0]), int(viewport[1])

    console_errors: list[str] = []
    page_errors: list[str] = []
    frames: list[dict[str, Any]] = []
    cross_skill_bus: dict[str, Any] = {}
    world_capabilities: dict[str, Any] = {}
    orbit_proofs: list[dict[str, Any]] = []

    httpd: ThreadingHTTPServer | None = None
    base_url = hp.as_uri()
    if (hp.parent / "assets").is_dir():
        handler = partial(_QuietStaticHandler, directory=str(hp.parent))
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        base_url = f"http://127.0.0.1:{httpd.server_address[1]}/{quote(hp.name)}"

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                args=[
                    "--use-gl=angle",
                    "--use-angle=swiftshader",
                    "--enable-unsafe-swiftshader",
                    "--ignore-gpu-blocklist",
                    "--no-sandbox",
                ]
            )
            page = browser.new_page(viewport={"width": vw, "height": vh}, device_scale_factor=1)
            page.on("pageerror", lambda err: page_errors.append(str(err)))
            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)

            # Use ?freeze=1&hud=0 for clean Taste Manifold scoring on pure WebGL frames first
            page.goto(f"{base_url}?freeze=1&hud=0", wait_until="load", timeout=45000)
            page.wait_for_function("window.__DSTACK_READY__ === true && !!window.deck", timeout=15000)

            cross_skill_bus = page.evaluate(
                """() => ({
                  has_renderAt: typeof window.renderAt === 'function',
                  has_essay_bus: !!window.__essay && typeof window.__essay.seek === 'function',
                  has_setOrbit: !!window.__essay && typeof window.__essay.setOrbit === 'function',
                  essay_ready_attr: document.documentElement.dataset.essayReady === '1',
                  duration_sec: window.__essay ? window.__essay.durationSec : 0
                })"""
            )

            manifest = page.evaluate("() => window.deck.manifest()")
            for s in manifest:
                s_idx = int(s["index"])
                n_beats = int(s["beats"])
                for b_idx in range(n_beats):
                    page.evaluate(
                        """async ([si, bi]) => {
                            window.deck.seek(si, bi, 1.0, 2.5);
                            if (window.deck.whenReady) await window.deck.whenReady();
                        }""",
                        [s_idx, b_idx],
                    )
                    page.wait_for_timeout(60)
                    shot = out_p / f"s{s_idx:02d}_b{b_idx:02d}_{s['id']}.png"
                    page.screenshot(path=str(shot), timeout=60000)
                    with Image.open(shot) as im:
                        gray = im.convert("L")
                        stat = ImageStat.Stat(gray)
                        luma_std = round(stat.stddev[0], 2)
                        luma_mean = round(stat.mean[0] / 255.0, 4)

                    frame_rec: dict[str, Any] = {
                        "kind": "beat",
                        "scene_index": s_idx,
                        "scene_id": s["id"],
                        "beat": b_idx,
                        "label": f"S{s_idx + 1:02d} B{b_idx + 1}/{n_beats} · {s['title']}",
                        "path": str(shot),
                        "luma_mean": luma_mean,
                        "luma_std": luma_std,
                        "non_flat": luma_std >= 2.0,
                    }
                    if use_manifold and resolved_manifold is not None:
                        ts = dstack_darkroom.taste_score(resolved_manifold, shot, backend="local")
                        frame_rec["taste_pull"] = ts["taste_pull"]
                        frame_rec["in_slop_basin"] = bool(ts["in_slop_basin"])
                        frame_rec["nearest_positive"] = ts["nearest_positive"]["label"]
                        frame_rec["nearest_slop"] = ts["nearest_slop"]["label"]
                    frames.append(frame_rec)

                if capture_transitions and s_idx < len(manifest) - 1:
                    next_s = manifest[s_idx + 1]
                    page.evaluate("async ([fi, ti]) => { window.deck.transitionAt(fi, ti, 0.5); if (window.deck.whenReady) { await window.deck.whenReady({ render: false }); window.deck.transitionAt(fi, ti, 0.5); } }", [s_idx, s_idx + 1])
                    page.wait_for_timeout(60)
                    tshot = out_p / f"t{s_idx:02d}_to_{s_idx + 1:02d}_{next_s['enterWith']}.png"
                    page.screenshot(path=str(tshot), timeout=60000)
                    with Image.open(tshot) as im:
                        luma_std = round(ImageStat.Stat(im.convert("L")).stddev[0], 2)
                    frames.append({
                        "kind": "transition",
                        "from_scene": s_idx,
                        "to_scene": s_idx + 1,
                        "transition": next_s["enterWith"],
                        "label": f"TRANS S{s_idx + 1}->S{s_idx + 2} ({next_s['enterWith']})",
                        "path": str(tshot),
                        "luma_std": luma_std,
                        "non_flat": luma_std >= 2.0,
                    })

            # +32° / +16° Volumetric 3D Orbit-Proof Gate on sample scenes
            if verify_orbit and manifest:
                sample_indices = sorted({0, min(1, len(manifest) - 1), len(manifest) // 2, len(manifest) - 1})
                for si in sample_indices:
                    s = manifest[si]
                    target_beat = 1 if (si == 0 and int(s["beats"]) > 1) else 0
                    base_shot = out_p / f"s{si:02d}_b{target_beat:02d}_{s['id']}.png"
                    orbit_state = page.evaluate(
                        """async ([idx, bi]) => {
                            window.deck.seek(idx, bi, 1.0, 2.5);
                            window.__essay.setOrbit(32, 16);
                            if (window.deck.whenReady) await window.deck.whenReady();
                            return window.deck.info();
                        }""",
                        [si, target_beat],
                    )
                    same_beat = orbit_state["index"] == si and orbit_state["beat"] == target_beat
                    page.wait_for_timeout(70)
                    orb_shot = out_p / f"orbit32_s{si:02d}_b{target_beat:02d}_{s['id']}.png"
                    page.screenshot(path=str(orb_shot), timeout=60000)
                    with Image.open(base_shot) as im0, Image.open(orb_shot) as im1:
                        diff = ImageChops.difference(im0.convert("RGB"), im1.convert("RGB"))
                        mae = round(sum(ImageStat.Stat(diff).mean) / 3.0, 2)
                        orb_std = round(ImageStat.Stat(im1.convert("L")).stddev[0], 2)
                    orbit_proofs.append({
                        "scene_index": si,
                        "scene_id": s["id"],
                        "beat": target_beat,
                        "orbit_path": str(orb_shot),
                        "parallax_mae": mae,
                        "orbit_luma_std": orb_std,
                        "same_beat": same_beat,
                        "volumetric_3d_ok": same_beat and mae >= 2.0 and orb_std >= 2.0,
                    })
                page.evaluate("() => window.__essay.setOrbit(0, 0)")

            world_capabilities = page.evaluate(
                "() => (window.deck && window.deck.worldCapabilities) ? window.deck.worldCapabilities() : {}"
            )

            # Also capture interactive Spatial Pop-Up UI proof frame (without ?hud=0)
            mid_idx = min(len(manifest) - 1, max(1, len(manifest) // 2))
            page.goto(f"{base_url}?freeze=1", wait_until="load", timeout=45000)
            page.wait_for_function("window.__DSTACK_READY__ === true && !!window.deck", timeout=15000)
            page.evaluate(
                """async (idx) => {
                    window.deck.seek(idx, 0, 1.0, 2.5);
                    if (window.deck.whenReady) await window.deck.whenReady();
                    if (window.deck.triggerHotspot) window.deck.triggerHotspot(0);
                    if (window.deck.whenReady) await window.deck.whenReady();
                }""",
                mid_idx,
            )
            page.wait_for_timeout(120)
            ui_proof_path = out_p / "spatial_pins_ui_proof.png"
            page.screenshot(path=str(ui_proof_path), animations="allow", timeout=60000)
            world_capabilities["spatial_pins_ui_proof"] = str(ui_proof_path)

            browser.close()
    finally:
        if httpd is not None:
            httpd.shutdown()
            httpd.server_close()

    # Stitch a labeled contact sheet (3 columns) for someone to look at
    cw, ch, bar, pad = 420, 236, 26, 8
    cols = 3
    rows = max(1, (len(frames) + cols - 1) // cols)
    sheet = Image.new("RGB", (cols * (cw + pad) + pad, rows * (ch + bar + pad) + pad), (20, 22, 27))
    draw = ImageDraw.Draw(sheet)
    for idx, fr in enumerate(frames):
        r, c = divmod(idx, cols)
        x = pad + c * (cw + pad)
        y = pad + r * (ch + bar + pad)
        with Image.open(fr["path"]) as im:
            sheet.paste(im.convert("RGB").resize((cw, ch), Image.Resampling.LANCZOS), (x, y))
        is_bad = fr.get("in_slop_basin", False)
        bar_bg = (92, 24, 28) if is_bad else (28, 31, 38)
        draw.rectangle((x, y + ch, x + cw, y + ch + bar), fill=bar_bg)
        tp_tag = f" [T={fr['taste_pull']:+.2f}]" if "taste_pull" in fr else ""
        draw.text((x + 8, y + ch + 7), (fr["label"][:42] + tp_tag)[:54], fill=(242, 240, 234))

    sheet_path = out_p / "cinema_qa_sheet.jpg"
    sheet.save(sheet_path, quality=90)

    flat_frames = [f["label"] for f in frames if not f["non_flat"]]
    beat_frames = [f for f in frames if f["kind"] == "beat"]
    slop_frames = [f["label"] for f in beat_frames if f.get("in_slop_basin")]
    mean_taste_pull = (
        round(sum(float(f.get("taste_pull", 0.0)) for f in beat_frames) / max(1, len(beat_frames)), 4)
        if use_manifold and beat_frames
        else None
    )
    slop_ratio = round(len(slop_frames) / max(1, len(beat_frames)), 4) if (use_manifold and beat_frames) else 0.0
    taste_gate_ok = (not use_manifold) or (slop_ratio <= 0.25 and (mean_taste_pull or 0.0) >= 0.0)
    cross_skill_bus_ok = bool(
        cross_skill_bus.get("has_renderAt")
        and cross_skill_bus.get("has_essay_bus")
        and cross_skill_bus.get("essay_ready_attr")
    )
    orbit_proof_ok = (not verify_orbit) or all(op["volumetric_3d_ok"] for op in orbit_proofs)

    ok = (
        len(console_errors) == 0
        and len(page_errors) == 0
        and len(flat_frames) == 0
        and len(frames) > 0
        and cross_skill_bus_ok
        and orbit_proof_ok
        and (taste_gate_ok if (use_manifold and strict_taste) else True)
    )

    return {
        "ok": ok,
        "command": "cinema-qa",
        "html": str(hp),
        "sheet_path": str(sheet_path),
        "frame_count": len(frames),
        "cross_skill_bus_ok": cross_skill_bus_ok,
        "cross_skill_bus": cross_skill_bus,
        "orbit_proof_ok": orbit_proof_ok,
        "orbit_proofs": orbit_proofs,
        "world_capabilities": world_capabilities,
        "manifold_used": str(resolved_manifold) if resolved_manifold else None,
        "taste_gate_ok": taste_gate_ok,
        "strict_taste": strict_taste,
        "mean_taste_pull": mean_taste_pull,
        "slop_ratio": slop_ratio,
        "slop_frames": slop_frames,
        "console_errors": console_errors,
        "page_errors": page_errors,
        "flat_frames": flat_frames,
        "frames": frames,
    }
