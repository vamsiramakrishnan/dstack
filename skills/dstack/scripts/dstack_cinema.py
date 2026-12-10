#!/usr/bin/env python3
"""dstack v6.1 Zero-Chrome Physical Daylight & Cross-Skill 3D Cinema Engine CLI.

Powers modular multi-scene 3D cinema decks with architectural daylight physicality
(PMREMGenerator HDR IBL + 2048x2048 PCFSoftShadowMap + pixel-locked FBO grotesk overlay),
unified Cross-Skill Studio Bus compatibility (window.renderAt / window.__essay), and
Taste Manifold ($T^+$ canon vs $T^-$ kitsch/slop) gating:
  1. `cinema_scaffold`: scaffolds modular `scenes/01_*.js .. NN_*.js` with daylight physicality defaults.
  2. `cinema_bundle`: packs cached Three.js + `cinema_foley.js` + `cinema_engine.js` + `scenes/*.js`
     into ONE zero-CDN, CSP-proof, mobile-accessible HTML artifact.
  3. `cinema_qa`: launches Playwright Chromium (SwiftShader WebGL), captures every `(scene, beat)`
     and mid-transition frame, verifies Cross-Skill Studio Bus (`window.renderAt` / `window.__essay`),
     scores every beat against `data/default_taste_manifold.json` ($T^+$/$T^-$) to reject dark-neon
     sci-fi kitsch, and stitches `cinema_qa_sheet.jpg` for mandatory Art-Director `view_file` pin-up.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageStat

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


_DEFAULT_SCENE_TEMPLATE = """// Scene {num:02d}: {title}
window.__CINEMA_SCENES__.push({{
  id: "{sid}",
  title: "{title}",
  enterWith: "{enter_with}",
  beats: [
    {{ dur: 3.4, hold: 0.8, sfx: "click", note: "{title} — Beat 1: establish tactile daylight world." }},
    {{ dur: 3.8, hold: 1.0, sfx: "swell", note: "{title} — Beat 2: physical scale shift." }}
  ],
  create({{ THREE, setupPhysicalWorld, createSunLight, createOverlay, lerp }}) {{
    const scene = new THREE.Scene();
    setupPhysicalWorld(scene, {{ preset: "daylight", bg: 0xf3f0ea, fogDensity: 0.012 }});

    const camera = new THREE.PerspectiveCamera(38, 16 / 9, 0.1, 120);
    camera.position.set(0, 2.6, 9.2);

    const hemi = new THREE.HemisphereLight(0xffffff, 0xd8d0c4, 0.72);
    const sun = createSunLight({{ position: [6, 11, 7], intensity: 2.2, bounds: 10 }});
    scene.add(hemi, sun, sun.target);

    const floor = new THREE.Mesh(
      new THREE.PlaneGeometry(60, 60),
      new THREE.MeshStandardMaterial({{ color: 0xebe6dc, roughness: 0.92, metalness: 0.0 }})
    );
    floor.rotation.x = -Math.PI / 2;
    floor.receiveShadow = true;
    scene.add(floor);

    const blockMat = new THREE.MeshPhysicalMaterial({{
      color: 0xfaf8f4,
      roughness: 0.42,
      metalness: 0.02,
      clearcoat: 0.08,
    }});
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
      text: "{title}.",
      page: "{num}",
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
        hero.rotation.y = -0.28 + b1 * 0.52;
        hero.position.y = lerp(1.2, 1.55, b1);
        marker.position.x = lerp(0.15, 1.05, b1);
        const oy = (state.orbit && state.orbit.active) ? (state.orbit.yaw * Math.PI) / 180 : 0;
        camera.position.x = Math.sin(oy) * 9.2 + state.pointer.x * 0.35;
        camera.position.z = Math.cos(oy) * 9.2;
        camera.position.y = 2.6 - state.pointer.y * 0.2;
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
    title: str = "Untitled 3D Cinema Keynote",
    scenes: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Scaffold a modular Zero-Chrome 3D Cinema project directory ready for parallel per-scene authoring."""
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

    manifest = {"title": title, "engine": "dstack-cinema-v6.1", "scenes": manifest_entries}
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
    """Bundle Three.js + cinema_foley.js + cinema_engine.js + scenes/*.js into one zero-CDN self-contained HTML."""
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

    scene_chunks: list[str] = []
    for sf in scene_files:
        raw = sf.read_text(encoding="utf-8")
        safe = raw.replace("</script>", "<\\/script>")
        scene_chunks.append(f"// === {sf.name} ===\n{safe}\n")

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<title>{doc_title}</title>
<style>
  /* One full-window picture. The only chrome is what the presenter asks for. */
  :root {{ --bg:#f4f2ed; --panel:rgba(16,18,24,0.93); --text:#f3f2ee; --dim:#a3aab7; --sel:#2b5cff; --target-size:24px; }}
  @media (pointer: coarse) {{ :root {{ --target-size:44px; }} }}
  html, body {{ height:100%; height:100dvh; margin:0; padding:0; overflow:hidden; overscroll-behavior:none; background:var(--bg); color:var(--text); font:15px/1.5 -apple-system,BlinkMacSystemFont,"Inter","Segoe UI",sans-serif; -webkit-user-select:none; user-select:none; -webkit-tap-highlight-color:transparent; }}
  #stage {{ position:fixed; inset:0; width:100%; height:100%; height:100dvh; display:block; outline:none; touch-action:none; background:var(--bg); }}
  #ui {{ position:fixed; inset:0; pointer-events:none; z-index:40; }}
  #ui > * {{ pointer-events:auto; }}
  .scene-intervention {{ position:absolute; right:max(12px,env(safe-area-inset-right)); bottom:max(12px,env(safe-area-inset-bottom)); max-width:min(320px,85vw); padding:2px 12px 8px; border-radius:5px; background:#fcfbf8; color:#191a19; box-shadow:0 0 0 1px #777; }}
  .scene-intervention label {{ display:flex; align-items:center; gap:8px; min-height:44px; cursor:pointer; font-weight:600; }}
  .scene-intervention input {{ width:18px; height:18px; }}
  .scene-intervention output {{ display:block; font-size:13px; }}

  body.idle {{ cursor:none; }}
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
  .help {{ position:absolute; right:max(24px, env(safe-area-inset-right, 0px)); bottom:max(24px, env(safe-area-inset-bottom, 0px)); background:var(--panel); border:1px solid rgba(243,242,238,0.16); border-radius:6px; padding:18px 22px; display:grid; grid-template-columns:auto auto; gap:6px 22px; font-size:13px; }}
  .help b {{ font-family:ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--text); }}
  .help span {{ color:var(--dim); }}
</style>
</head>
<body>
<main>
  <canvas id="stage" tabindex="0" aria-label="{doc_title}"></canvas>
</main>
<div id="ui"></div>
<script>
{three_iife}
</script>
<script>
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
) -> dict[str, Any]:
    """Capture every (scene, beat) + mid-transition frame, verify Cross-Skill Studio Bus, and score Taste ($T^+$/$T^-$)."""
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

        page.goto(f"file://{hp}?freeze=1", wait_until="load", timeout=45000)
        page.wait_for_function("window.__DSTACK_READY__ === true && !!window.deck", timeout=15000)

        cross_skill_bus = page.evaluate(
            """() => ({
              has_renderAt: typeof window.renderAt === 'function',
              has_essay_bus: !!window.__essay && typeof window.__essay.seek === 'function',
              essay_ready_attr: document.documentElement.dataset.essayReady === '1',
              duration_sec: window.__essay ? window.__essay.durationSec : 0
            })"""
        )

        manifest = page.evaluate("() => window.deck.manifest()")
        for s in manifest:
            s_idx = int(s["index"])
            n_beats = int(s["beats"])
            for b_idx in range(n_beats):
                page.evaluate("([si, bi]) => window.deck.seek(si, bi, 1.0, 2.5)", [s_idx, b_idx])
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

    ok = (
        len(console_errors) == 0
        and len(page_errors) == 0
        and len(flat_frames) == 0
        and len(frames) > 0
        and cross_skill_bus_ok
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
