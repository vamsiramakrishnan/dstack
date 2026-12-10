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
     and stitches `cinema_qa_sheet.jpg` for mandatory Art-Director `view_file` pin-up.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageDraw, ImageStat

import dstack_darkroom

SKILL_DIR = Path(__file__).resolve().parent.parent
RUNTIME_DIR = SKILL_DIR / "runtime"
DEFAULT_MANIFOLD_PATH = SKILL_DIR / "data" / "default_taste_manifold.json"


def _find_three_module_min() -> Path:
    """Locate offline cached three.module.min.js without writing inside skill dir."""
    candidates = [
        Path.home() / ".cache" / "dstack-runtime" / "node_modules" / "three" / "build" / "three.module.min.js",
        RUNTIME_DIR / "node_modules" / "three" / "build" / "three.module.min.js",
    ]
    for p in candidates:
        if p.is_file():
            return p
    raise FileNotFoundError(
        "Cached three.module.min.js not found. Install offline JS runtime into ~/.cache/dstack-runtime/ first."
    )


def _wrap_three_as_iife(three_esm_source: str) -> str:
    """Convert Three.js ESM `export{a as Foo,...};` tail into a CSP-safe inline `const THREE = (()=>{...})();`."""
    m = re.search(r"export\s*\{([^}]+)\}\s*;?\s*$", three_esm_source)
    if not m:
        raise ValueError("Could not locate trailing ESM export block in three.module.min.js")
    exports_body = m.group(1)
    pairs: list[str] = []
    for raw_item in exports_body.split(","):
        item = raw_item.strip()
        if not item:
            continue
        if " as " in item:
            local_name, pub_name = [part.strip() for part in item.split(" as ", 1)]
            pairs.append(f"{pub_name}:{local_name}")
        else:
            pairs.append(f"{item}:{item}")
    prefix = three_esm_source[: m.start()]
    return f"const THREE = (function(){{\n{prefix}\nreturn {{{','.join(pairs)}}};\n}})();"


_DEFAULT_SCENE_TEMPLATE = """// World {num:02d}: {title}
window.__CINEMA_SCENES__.push({{
  id: "{sid}",
  title: "{title}",
  enterWith: "{enter_with}",
  beats: [
    {{ dur: 3.4, hold: 0.8, sfx: "click", note: "{title} — Beat 1: establish tactile daylight 3D world." }},
    {{ dur: 3.8, hold: 1.0, sfx: "snap", note: "{title} — Beat 2: physical mechanism actuation." }}
  ],
  hotspots: [
    {{
      id: "origin",
      pos: [0.15, 0.42, 1.15],
      beat: 0,
      badge: "PROBLEM",
      label: "Origin",
      title: "{title}",
      body: "Drag to orbit 360°, scroll/pinch to zoom into PBR surface grain, or tap any pin to actuate.",
      actionLabel: "▶ Actuate Mechanism"
    }},
    {{
      id: "mechanism",
      pos: [1.35, 1.35, 0.0],
      beat: 1,
      badge: "3D MECHANISM",
      label: "Actuate",
      title: "Physical State Shift",
      body: "Dynamic spatial typography pops up directly over the active 3D sub-assembly.",
      playKey: "counterfactual",
      actionLabel: "⚡ Toggle Counterfactual"
    }}
  ],
  create({{ THREE, setupPhysicalWorld, createSunLight, createOverlay, applyPBR, lerp }}) {{
    const scene = new THREE.Scene();
    setupPhysicalWorld(scene, {{ preset: "daylight", bg: 0xf3f0ea, fogDensity: 0.010 }});

    const camera = new THREE.PerspectiveCamera(38, 16 / 9, 0.1, 120);
    camera.position.set(0, 2.6, 9.2);

    const hemi = new THREE.HemisphereLight(0xffffff, 0xd8d0c4, 0.72);
    const sun = createSunLight({{ position: [6, 11, 7], intensity: 2.2, bounds: 10 }});
    scene.add(hemi, sun, sun.target);

    const floorMat = new THREE.MeshStandardMaterial({{ color: 0xebe6dc, roughness: 0.92, metalness: 0.0 }});
    if (applyPBR) applyPBR(floorMat, "limestone", {{ repeat: 4, normalScale: 0.36 }});
    const floor = new THREE.Mesh(new THREE.PlaneGeometry(60, 60), floorMat);
    floor.rotation.x = -Math.PI / 2;
    floor.receiveShadow = true;
    scene.add(floor);

    const blockMat = new THREE.MeshPhysicalMaterial({{
      color: 0xfaf8f4,
      roughness: 0.42,
      metalness: 0.02,
      clearcoat: 0.08,
    }});
    if (applyPBR) applyPBR(blockMat, "cotton_paper", {{ repeat: 2, normalScale: 0.3 }});
    const accentMat = new THREE.MeshPhysicalMaterial({{
      color: 0xc94a38,
      roughness: 0.48,
      metalness: 0.02,
    }});

    const hero = new THREE.Mesh(new THREE.BoxGeometry(1.15, 2.4, 0.36), blockMat);
    hero.position.set(1.35, 1.2, 0);
    hero.castShadow = true;
    hero.receiveShadow = true;
    scene.add(hero);

    const marker = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.42, 0.42), accentMat);
    marker.position.set(0.15, 0.21, 1.15);
    marker.castShadow = true;
    marker.receiveShadow = true;
    scene.add(marker);

    const overlay = createOverlay({{
      kicker: "{num:02d} · {title}",
      text: "{title}.",
      page: "{num:02d}",
      color: "#16181d",
      align: "left",
      valign: "top",
    }});

    return {{
      resize(w, h) {{
        camera.aspect = w / Math.max(1, h);
        camera.updateProjectionMatrix();
      }},
      render(renderer, state) {{
        const b1 = state.at(1);
        const cf = state.play && state.play.counterfactual ? 0.35 : 0.0;
        hero.rotation.y = -0.28 + b1 * 0.52 + cf;
        hero.position.y = lerp(1.2, 1.55, b1);
        marker.position.x = lerp(0.15, 1.05, b1);
        camera.position.x = state.pointer.x * 0.25;
        camera.position.z = 9.2;
        camera.position.y = 2.6 - state.pointer.y * 0.16;
        camera.lookAt(0.6, 1.0, 0);
        renderer.render(scene, camera);
        overlay.render(renderer);
      }},
    }};
  }}
}});
"""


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
        {"id": "cold-open", "title": "The Last Boring Slide", "enterWith": "fade"},
        {"id": "core-shift", "title": "The Physical Mechanism", "enterWith": "tear"},
        {"id": "scale-finale", "title": "Scale in Daylight", "enterWith": "fold"},
    ]

    created_files: list[str] = []
    manifest_entries: list[dict[str, Any]] = []
    for idx, sp in enumerate(scene_specs, start=1):
        sid = re.sub(r"[^a-z0-9_-]+", "-", str(sp.get("id") or f"scene-{idx}").lower()).strip("-") or f"scene-{idx}"
        stitle = str(sp.get("title") or f"Scene {idx}")
        enter = str(sp.get("enterWith") or ("fade" if idx == 1 else "tear"))
        fname = f"{idx:02d}_{sid.replace('-', '_')}.js"
        fpath = scenes_dir / fname
        fpath.write_text(
            _DEFAULT_SCENE_TEMPLATE.format(num=idx, sid=sid, title=stitle.replace('"', '\\"'), enter_with=enter),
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
    mpath = proj / "manifest.json"
    if manifest_title is None and mpath.is_file():
        try:
            manifest_title = str(json.loads(mpath.read_text(encoding="utf-8")).get("title") or "")
        except Exception:
            manifest_title = None
    doc_title = manifest_title or proj.name

    three_path = _find_three_module_min()
    three_iife = _wrap_three_as_iife(three_path.read_text(encoding="utf-8"))
    foley_src = (RUNTIME_DIR / "cinema_foley.js").read_text(encoding="utf-8")
    engine_src = (RUNTIME_DIR / "cinema_engine.js").read_text(encoding="utf-8")

    media_js_path = proj / "media_bundle.js"
    has_media_bundle = media_js_path.is_file()
    media_script_block = ""
    if has_media_bundle:
        raw_media = media_js_path.read_text(encoding="utf-8").replace("</script>", "<\\/script>")
        media_script_block = f"<script>\n{raw_media}\n</script>\n"

    scene_chunks: list[str] = []
    for sf in scene_files:
        raw = sf.read_text(encoding="utf-8")
        safe = raw.replace("</script>", "<\\/script>")
        scene_chunks.append(f"// === {sf.name} ===\n{safe}\n")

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
  @media (pointer: coarse) {{ :root {{ --target-size:44px; }} }}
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
    position:absolute; inset:0; width:100%; height:100%; overflow:visible; pointer-events:none;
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
    display:inline-flex; align-items:center; gap:6px;
    min-block-size:var(--target-size); padding:4px 10px 4px 6px;
    border-radius:999px; border:1px solid rgba(20,23,30,0.22);
    background:var(--paper-card); color:var(--paper-ink);
    box-shadow:0 4px 14px rgba(15,18,26,0.14);
    font:600 11.5px/1 ui-monospace,"SF Mono",SFMono-Regular,Menlo,monospace;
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
    border-radius:50%; background:rgba(21,24,31,0.10); font-size:11px;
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
    font:600 11.5px/1 ui-monospace,"SF Mono",SFMono-Regular,Menlo,monospace;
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
      animation:pin-grow 280ms linear(0, 0.45 15%, 1.05 38%, 0.99 64%, 1) both, pin-fade 150ms ease-out both;
    }}
  }}
  @keyframes pin-grow {{ from {{ scale:0.92; }} }}
  @keyframes pin-fade {{ from {{ opacity:0; }} }}
  .pin-card-head {{
    display:flex; align-items:center; justify-content:space-between; gap:8px; margin-bottom:5px;
  }}
  .pin-badge {{
    font:600 10.5px/1.2 ui-monospace,"SF Mono",SFMono-Regular,Menlo,monospace;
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
    font:500 11px/1.35 ui-monospace,"SF Mono",SFMono-Regular,Menlo,monospace;
    color:rgba(21,24,31,0.72);
  }}
  .pin-card.is-sky .pin-bridge {{ border-top-color:rgba(220,232,250,0.16); color:rgba(218,230,248,0.80); }}
  .pin-actions {{ display:flex; align-items:center; justify-content:flex-end; margin-top:9px; }}
  .pin-act-btn {{
    border:1px solid rgba(43,92,255,0.28); border-radius:6px;
    background:rgba(43,92,255,0.09); color:var(--sel);
    padding:5px 10px; min-block-size:28px;
    font:600 11.5px/1 ui-monospace,"SF Mono",SFMono-Regular,Menlo,monospace;
    cursor:pointer; transition:background-color 140ms ease-out, scale 140ms ease-out;
  }}
  .pin-card.is-sky .pin-act-btn {{
    background:rgba(143,180,255,0.16); color:#d8e5ff; border-color:rgba(143,180,255,0.38);
  }}
  .pin-act-btn:hover {{ background:rgba(43,92,255,0.17); }}
  .pin-act-btn:active {{ scale:0.97; }}

  /* Tactile Bottom World Exploration Dock */
  #world-dock {{
    position:fixed; left:50%; bottom:max(12px, env(safe-area-inset-bottom, 0px));
    transform:translateX(-50%); z-index:30;
    display:flex; align-items:center; gap:5px;
    padding:5px 8px; border-radius:999px;
    background:rgba(22,24,31,0.93); border:1px solid rgba(245,243,238,0.18);
    box-shadow:0 8px 26px rgba(10,12,18,0.26);
    max-width:calc(100vw - 20px);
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
  .dock-spot {{ min-inline-size:28px; min-block-size:28px; padding:0 6px; font-size:11px; color:#b9c0ce; }}
  @media (pointer: coarse) {{ .dock-spot {{ min-inline-size:36px; min-block-size:36px; }} }}
  .dock-spot.is-active {{ background:var(--sel); color:#ffffff; }}

  /* Presenter & Overview Drawers */
  #ui {{ position:fixed; inset:0; pointer-events:none; z-index:40; }}
  #ui > * {{ pointer-events:auto; }}
  .scene-intervention {{
    position:absolute; right:max(12px, env(safe-area-inset-right, 0px));
    bottom:max(58px, calc(50px + env(safe-area-inset-bottom, 0px)));
    max-width:min(320px, 85vw); padding:2px 12px 8px; border-radius:6px;
    background:#fcfbf8; color:#191a19; box-shadow:0 4px 16px rgba(10,12,18,0.14), 0 0 0 1px #777;
  }}
  .scene-intervention label {{ display:flex; align-items:center; gap:8px; min-block-size:44px; cursor:pointer; font-weight:600; }}
  .scene-intervention input {{ inline-size:1.2em; aspect-ratio:1; margin:0; accent-color:var(--sel); cursor:pointer; }}
  .scene-intervention output {{ display:block; font-size:13px; }}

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
window.bootCinemaDeck(THREE, window.__CINEMA_SCENES__);
</script>
</body>
</html>
"""
    out_p = Path(out_html).resolve()
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(html_doc, encoding="utf-8")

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
        "bytes": out_p.stat().st_size,
        "zero_cdn": not has_external_cdn,
    }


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
        page.goto(f"file://{hp}?freeze=1&hud=0", wait_until="load", timeout=45000)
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
                page.evaluate("([si, bi]) => { window.__essay.setOrbit(0, 0); window.deck.seek(si, bi, 1.0, 2.5); }", [s_idx, b_idx])
                page.wait_for_timeout(60)
                shot = out_p / f"s{s_idx:02d}_b{b_idx:02d}_{s['id']}.png"
                page.screenshot(path=str(shot))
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
                page.evaluate("([fi, ti]) => window.deck.transitionAt(fi, ti, 0.5)", [s_idx, s_idx + 1])
                page.wait_for_timeout(60)
                tshot = out_p / f"t{s_idx:02d}_to_{s_idx + 1:02d}_{next_s['enterWith']}.png"
                page.screenshot(path=str(tshot))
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
            sample_indices = sorted({min(1, len(manifest) - 1), len(manifest) // 2, len(manifest) - 1})
            for si in sample_indices:
                s = manifest[si]
                target_beat = 1 if (si == 0 and int(s["beats"]) > 1) else 0
                base_shot = out_p / f"s{si:02d}_b{target_beat:02d}_{s['id']}.png"
                page.evaluate(
                    "([idx, bi]) => { window.deck.seek(idx, bi, 1.0, 2.5); window.__essay.setOrbit(32, 16); }",
                    [si, target_beat],
                )
                page.wait_for_timeout(70)
                orb_shot = out_p / f"orbit32_s{si:02d}_b{target_beat:02d}_{s['id']}.png"
                page.screenshot(path=str(orb_shot))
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
                    "volumetric_3d_ok": mae >= 2.0 and orb_std >= 2.0,
                })
            page.evaluate("() => window.__essay.setOrbit(0, 0)")

        world_capabilities = page.evaluate(
            "() => (window.deck && window.deck.worldCapabilities) ? window.deck.worldCapabilities() : {}"
        )

        # Also capture interactive Spatial Pop-Up UI proof frame (without ?hud=0)
        mid_idx = min(len(manifest) - 1, max(1, len(manifest) // 2))
        page.goto(f"file://{hp}?freeze=1", wait_until="load", timeout=45000)
        page.wait_for_function("window.__DSTACK_READY__ === true && !!window.deck", timeout=15000)
        page.evaluate("(idx) => { window.deck.seek(idx, 0, 1.0, 2.5); if (window.deck.triggerHotspot) window.deck.triggerHotspot(0); }", mid_idx)
        page.wait_for_timeout(120)
        ui_proof_path = out_p / "spatial_pins_ui_proof.png"
        page.screenshot(path=str(ui_proof_path), animations="allow")
        world_capabilities["spatial_pins_ui_proof"] = str(ui_proof_path)

        browser.close()

    # Stitch labeled contact sheet (3 columns) for mandatory Art-Director view_file inspection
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
