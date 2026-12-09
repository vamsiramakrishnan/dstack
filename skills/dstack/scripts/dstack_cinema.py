#!/usr/bin/env python3
"""dstack v6.0 Zero-Chrome 3D Cinema Deck Scaffolding, Offline Bundling & Beat-by-Beat WebGL QA.

Powers the modular multi-scene workflow inspired by forensic study of full-window
Three.js cinema presentations:
  1. `cinema_scaffold`: scaffolds a modular `scenes/01_*.js .. NN_*.js` workspace for parallel subagents.
  2. `cinema_bundle`: packs cached Three.js (`three.module.min.js`) + `cinema_foley.js` + `cinema_engine.js`
     + all `scenes/*.js` into ONE zero-CDN, CSP-proof, self-contained HTML artifact.
  3. `cinema_qa`: launches Playwright Chromium (SwiftShader WebGL), seeks every `(scene, beat)` and
     mid-transition frame via `window.deck.seek(...)`, verifies zero console/page errors and non-flat
     WebGL frames, and stitches a labeled proof sheet `cinema_qa_sheet.jpg` for See-First `view_file`.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageStat

SKILL_DIR = Path(__file__).resolve().parent.parent
RUNTIME_DIR = SKILL_DIR / "runtime"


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
    {{ dur: 1.2, sfx: "click", note: "{title} — Beat 1: establish the 3D world." }},
    {{ dur: 1.4, sfx: "swell", note: "{title} — Beat 2: trigger spatial transformation." }}
  ],
  create({{ THREE, createTextPlane, easeOutCubic }}) {{
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x0c0f16);
    scene.fog = new THREE.FogExp2(0x0c0f16, 0.045);

    const camera = new THREE.PerspectiveCamera(42, 16 / 9, 0.1, 120);
    camera.position.set(0, 1.4, 9.5);

    const amb = new THREE.AmbientLight(0xd8e2ff, 0.6);
    const key = new THREE.DirectionalLight(0xfff1dc, 1.8);
    key.position.set(5, 8, 6);
    scene.add(amb, key);

    const geo = new THREE.IcosahedronGeometry(1.5, 2);
    const mat = new THREE.MeshStandardMaterial({{ color: 0x3b82f6, roughness: 0.25, metalness: 0.65 }});
    const mesh = new THREE.Mesh(geo, mat);
    mesh.position.set(2.2, 0.2, 0);
    scene.add(mesh);

    const titlePlane = createTextPlane({{
      kicker: "SCENE {num:02d}",
      lines: ["{title}"],
      sub: "Replace with bespoke 3D InstancedMesh + GLSL scene choreography.",
      worldWidth: 6.2,
    }});
    titlePlane.position.set(-2.4, 0.4, 0);
    scene.add(titlePlane);

    return {{
      resize(w, h) {{
        camera.aspect = w / Math.max(1, h);
        camera.updateProjectionMatrix();
      }},
      render(renderer, state) {{
        const b1 = state.at(1);
        mesh.rotation.y = state.sceneT * 0.45 + b1 * Math.PI;
        mesh.scale.setScalar(1 + b1 * 0.35);
        camera.position.x = state.pointer.x * 0.45;
        camera.position.y = 1.4 - state.pointer.y * 0.3;
        camera.lookAt(0, 0.2, 0);
        renderer.render(scene, camera);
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
        {"id": "core-shift", "title": "The Structural Shift", "enterWith": "tear"},
        {"id": "scale-finale", "title": "Scale & Horizon", "enterWith": "portal-in"},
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

    manifest = {"title": title, "engine": "dstack-cinema-v6", "scenes": manifest_entries}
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
        # Guard against closing </script> tags inside string literals
        safe = raw.replace("</script>", "<\\/script>")
        scene_chunks.append(f"// === {sf.name} ===\n{safe}\n")

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no, viewport-fit=cover">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<title>{doc_title}</title>
<style>
  /* One full-window picture. The only chrome is what the presenter asks for. */
  :root {{ --bg:#090b10; --panel:rgba(14,17,24,0.92); --text:#f3f0e8; --dim:#9da5b4; --sel:#3b82f6; color-scheme:dark; }}
  html, body {{ height:100%; height:100dvh; margin:0; padding:0; overflow:hidden; overscroll-behavior:none; background:var(--bg); color:var(--text); font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif; -webkit-user-select:none; user-select:none; -webkit-tap-highlight-color:transparent; }}
  #stage {{ position:fixed; inset:0; width:100%; height:100%; height:100dvh; display:block; outline:none; touch-action:none; }}
  #ui {{ position:fixed; inset:0; pointer-events:none; z-index:40; }}
  #ui > * {{ pointer-events:auto; }}
  body.idle {{ cursor:none; }}
  .notes {{ position:absolute; left:0; right:0; bottom:0; padding:18px 28px calc(18px + env(safe-area-inset-bottom, 0px)); background:var(--panel); border-top:1px solid rgba(243,240,232,0.14); display:grid; grid-template-columns:minmax(0,1fr) auto; gap:8px 32px; align-items:start; }}
  .notes p {{ margin:0; max-width:72ch; font-size:17px; white-space:pre-line; }}
  .notes .meta {{ color:var(--dim); font-family:ui-monospace,SFMono-Regular,Menlo,monospace; font-size:13px; font-variant-numeric:tabular-nums; text-align:right; white-space:nowrap; }}
  .over {{ position:absolute; inset:0; background:rgba(10,12,17,0.96); overflow:auto; -webkit-overflow-scrolling:touch; padding:calc(24px + env(safe-area-inset-top, 0px)) 24px calc(28px + env(safe-area-inset-bottom, 0px)); display:grid; grid-template-columns:repeat(auto-fill,minmax(min(280px,100%),1fr)); gap:22px; align-content:start; }}
  .over button {{ all:unset; cursor:pointer; display:grid; gap:8px; }}
  .over .th {{ aspect-ratio:16/9; background:#171b24 center/cover; border-radius:4px; outline:2px solid rgba(243,240,232,0.12); outline-offset:3px; }}
  .over button:hover .th, .over button:focus-visible .th, .over button[aria-current=true] .th {{ outline-color:var(--sel); }}
  .over span {{ color:var(--dim); font-size:13px; font-family:ui-monospace,SFMono-Regular,Menlo,monospace; }}
  .help {{ position:absolute; right:24px; bottom:calc(24px + env(safe-area-inset-bottom, 0px)); background:var(--panel); border:1px solid rgba(243,240,232,0.16); border-radius:6px; padding:18px 22px; display:grid; grid-template-columns:auto auto; gap:6px 22px; font-size:13px; }}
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
) -> dict[str, Any]:
    """Capture every (scene, beat) + mid-transition WebGL frame via Playwright and stitch a labeled proof sheet."""
    from playwright.sync_api import sync_playwright

    hp = Path(html_path).resolve()
    if not hp.is_file():
        raise FileNotFoundError(f"HTML deck not found: {hp}")

    out_p = Path(out_dir).resolve()
    out_p.mkdir(parents=True, exist_ok=True)
    vw, vh = int(viewport[0]), int(viewport[1])

    console_errors: list[str] = []
    page_errors: list[str] = []
    frames: list[dict[str, Any]] = []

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

        page.goto(f"file://{hp}", wait_until="load", timeout=45000)
        page.wait_for_function("window.__DSTACK_READY__ === true && !!window.deck", timeout=15000)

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
                    luma_std = round(ImageStat.Stat(gray).stddev[0], 2)
                frames.append({
                    "kind": "beat",
                    "scene_index": s_idx,
                    "scene_id": s["id"],
                    "beat": b_idx,
                    "label": f"S{s_idx + 1:02d} B{b_idx + 1}/{n_beats} · {s['title']}",
                    "path": str(shot),
                    "luma_std": luma_std,
                    "non_flat": luma_std >= 2.0,
                })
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

    # Stitch labeled contact sheet (3 columns) for mandatory See-First view_file inspection
    cw, ch, bar, pad = 420, 236, 26, 8
    cols = 3
    rows = max(1, (len(frames) + cols - 1) // cols)
    sheet = Image.new("RGB", (cols * (cw + pad) + pad, rows * (ch + bar + pad) + pad), (12, 14, 19))
    draw = ImageDraw.Draw(sheet)
    for idx, fr in enumerate(frames):
        r, c = divmod(idx, cols)
        x = pad + c * (cw + pad)
        y = pad + r * (ch + bar + pad)
        with Image.open(fr["path"]) as im:
            sheet.paste(im.convert("RGB").resize((cw, ch), Image.Resampling.LANCZOS), (x, y))
        draw.rectangle((x, y + ch, x + cw, y + ch + bar), fill=(22, 26, 34))
        draw.text((x + 8, y + ch + 7), fr["label"][:52], fill=(242, 240, 234))

    sheet_path = out_p / "cinema_qa_sheet.jpg"
    sheet.save(sheet_path, quality=90)

    flat_frames = [f["label"] for f in frames if not f["non_flat"]]
    ok = (len(console_errors) == 0) and (len(page_errors) == 0) and (len(flat_frames) == 0) and (len(frames) > 0)

    return {
        "ok": ok,
        "command": "cinema-qa",
        "html": str(hp),
        "sheet_path": str(sheet_path),
        "frame_count": len(frames),
        "console_errors": console_errors,
        "page_errors": page_errors,
        "flat_frames": flat_frames,
        "frames": frames,
    }
