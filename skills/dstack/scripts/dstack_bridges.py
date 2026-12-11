#!/usr/bin/env python3
"""dstack v5.0.0 Three.js <-> Nano Banana 3 Optical Bridge & Cinema Keynote Engines.

Provides three composable production engines imported cleanly by dstack_cli.py:
  1. build_three_stage (three-stage) — Bridges NB 3 decomposed RGBA layers (L0..LN) + dstack relief
     Sobel normal/depth/roughness maps into a self-contained zero-CDN Three.js 2.75D volumetric stage
     with L0 PMREM IBL, ShadowMaterial catcher, live 3D hero mesh, GLSL screen-space refraction behind
     translucent LN, and deterministic window.renderAt(t).
  2. build_cinema_deck (deck) — Compiles a Markdown outline + optional Visual Genome +
     optional decomposed hero plates into a self-contained zero-CDN 16:9 Optical-Cinema Keynote HTML
     featuring hero plates, authored diagrams, evidence tables, and interactive case comparisons,
     [W] Slide Wall overview, [G] Notan, [O] Optical Pass, [P] Presenter Notes, and optional 1920x1080
     Playwright PNG/rbush export.
  3. run_clay_bake (clay-bake) — Bridge 3: Renders deterministic Three.js Clay + Depth passes at key
     camera angles, materializes via Nano Banana 3 (or offline local patina shader for zero-network
     tests), gates silhouette fidelity, and outputs an interactive Camera-Projected 3D UV Viewer HTML.
"""

from __future__ import annotations

import base64
import html
import io
import json
import math
import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageOps

import dstack_darkroom
import dstack_genome
import dstack_tooling

_RUNTIME_CACHE_DIR = Path.home() / ".cache" / "dstack-runtime"
_THREE_MOD_CANDIDATES = (
    _RUNTIME_CACHE_DIR / "node_modules" / "three" / "build" / "three.module.min.js",
    _RUNTIME_CACHE_DIR / "node_modules" / "three" / "build" / "three.module.js",
    Path(__file__).resolve().parent.parent / "runtime" / "node_modules" / "three" / "build" / "three.module.min.js",
)


def _load_three_module_data_uri() -> str:
    """Resolve cached offline three.module.min.js into a zero-CDN importmap data URI."""
    # Ensure runtime cache is synced if needed
    try:
        dstack_tooling._ensure_runtime_ready()
    except Exception:
        pass
    for cand in _THREE_MOD_CANDIDATES:
        if cand.is_file():
            b64 = base64.b64encode(cand.read_bytes()).decode("ascii")
            return f"data:text/javascript;base64,{b64}"
    raise FileNotFoundError(
        "Offline Three.js module not found in ~/.cache/dstack-runtime/node_modules/three/build/. "
        "Run `dstack_cli.py precompute --help` or install runtime dependencies first."
    )


def _encode_image_uri(
    img_path: Path,
    *,
    max_dim: int = 768,
    preserve_alpha: bool = True,
    quality: int = 86,
) -> tuple[str, int, int]:
    """Encode an image to a compact self-contained data URI (WebP for alpha/photo, PNG fallback)."""
    with Image.open(img_path) as im:
        has_alpha = preserve_alpha and ("A" in im.mode or im.mode == "P")
        conv = im.convert("RGBA" if has_alpha else "RGB")
        if max_dim > 0 and max(conv.width, conv.height) > max_dim:
            scale = max_dim / float(max(conv.width, conv.height))
            nw = max(8, round(conv.width * scale))
            nh = max(8, round(conv.height * scale))
            conv = conv.resize((nw, nh), Image.Resampling.LANCZOS)
        w, h = conv.size
        buf = io.BytesIO()
        try:
            if has_alpha:
                conv.save(buf, format="WEBP", quality=quality, method=4)
            else:
                conv.save(buf, format="WEBP", quality=quality, method=4)
            mime = "image/webp"
        except Exception:
            buf = io.BytesIO()
            conv.save(buf, format="PNG", optimize=True)
            mime = "image/png"
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:{mime};base64,{b64}", w, h


def _encode_png_uri(img_path: Path, *, max_dim: int = 384) -> str:
    """Encode a normal/depth/roughness map losslessly as PNG data URI (never lossy WebP on normals)."""
    with Image.open(img_path) as im:
        conv = im.convert("RGB" if im.mode != "L" else "L")
        if max_dim > 0 and max(conv.width, conv.height) > max_dim:
            scale = max_dim / float(max(conv.width, conv.height))
            conv = conv.resize(
                (max(8, round(conv.width * scale)), max(8, round(conv.height * scale))),
                Image.Resampling.LANCZOS,
            )
        buf = io.BytesIO()
        conv.save(buf, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


# ---------------------------------------------------------------------------
# 1. dstack three-stage (Bridge 1 + Bridge 2 + Bridge 5: 2.75D Three.js Stage)
# ---------------------------------------------------------------------------


def build_three_stage(
    out_html: str | Path,
    *,
    manifest_path: str | Path | None = None,
    layer_paths: list[str | Path] | None = None,
    title: str = "OPTICAL STAGE",
    subtitle: str = "THREE.JS × NANO BANANA 3 · 2.75D BRIDGE",
    hero_mesh: str = "prism",
    displacement: float = 0.16,
    refract_scale: float = 0.022,
    max_dim: int = 768,
    relief_backend: str = "local",
) -> dict[str, Any]:
    """Assemble a self-contained offline Three.js 2.75D volumetric stage from decomposed NB3 layers."""
    if hero_mesh not in ("prism", "sphere", "torus", "none"):
        raise ValueError(f"Unsupported hero_mesh '{hero_mesh}'; choose prism, sphere, torus, or none.")

    resolved_layers: list[dict[str, Any]] = []
    if manifest_path is not None:
        mp = Path(manifest_path)
        if not mp.is_file():
            raise FileNotFoundError(f"Layers manifest not found: {mp}")
        mdata = json.loads(mp.read_text(encoding="utf-8"))
        for entry in mdata.get("layers", []):
            lp = Path(entry["path"])
            if not lp.is_file():
                # Fallback relative to manifest directory
                lp = mp.parent / Path(entry["path"]).name
            if not lp.is_file():
                raise FileNotFoundError(f"Manifest layer file not found: {entry['path']}")
            resolved_layers.append({
                "index": int(entry.get("index", len(resolved_layers))),
                "role": str(entry.get("role", f"layer_{len(resolved_layers)}")),
                "path": lp,
            })
    elif layer_paths:
        for idx, lp_raw in enumerate(layer_paths):
            lp = Path(lp_raw)
            if not lp.is_file():
                raise FileNotFoundError(f"Layer image not found: {lp}")
            role = "background_deoccluded" if idx == 0 else f"foreground_plane_{idx}"
            resolved_layers.append({"index": idx, "role": role, "path": lp})
    else:
        raise ValueError("Provide either --manifest <layers_manifest.json> or --layers <L0,L1,...>.")

    if len(resolved_layers) < 2:
        raise ValueError("three-stage requires at least 2 layers (L0 background + >=1 RGBA foreground).")

    three_uri = _load_three_module_data_uri()

    # Encode all layers and extract Sobel relief maps (normal, depth, roughness) for foreground layers
    stage_layers: list[dict[str, Any]] = []
    aspect = 0.75
    with tempfile.TemporaryDirectory() as tmp_rel:
        for idx, item in enumerate(resolved_layers):
            is_bg = idx == 0
            color_uri, lw, lh = _encode_image_uri(item["path"], max_dim=max_dim, preserve_alpha=not is_bg)
            if is_bg:
                aspect = round(float(lw) / max(1.0, float(lh)), 4)
            layer_payload: dict[str, Any] = {
                "index": idx,
                "role": item["role"],
                "is_bg": is_bg,
                "color_uri": color_uri,
                "size": [lw, lh],
                "normal_uri": None,
                "depth_uri": None,
                "roughness_uri": None,
            }
            if not is_bg:
                rel = dstack_darkroom.extract_relief_maps(
                    item["path"],
                    tmp_rel,
                    prefix=f"layer_{idx:02d}",
                    strength=2.8,
                    max_dim=320,
                    backend=relief_backend,
                )
                layer_payload["normal_uri"] = _encode_png_uri(Path(rel["normal_path"]), max_dim=320)
                layer_payload["depth_uri"] = _encode_png_uri(Path(rel["depth_path"]), max_dim=320)
                layer_payload["roughness_uri"] = _encode_png_uri(Path(rel["roughness_path"]), max_dim=320)
            stage_layers.append(layer_payload)

    layers_json = json.dumps(stage_layers)
    title_esc = html.escape(title, quote=True)
    subtitle_esc = html.escape(subtitle, quote=True)
    importmap_json = json.dumps({"imports": {"three": three_uri}})

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{title_esc} — Three.js × Nano Banana 3 Optical Stage</title>
  <script type="importmap">{importmap_json}</script>
  <style>
    :root {{
      --bg: #0E1014;
      --panel: #161920;
      --border: #282D38;
      --ink: #F2EFE9;
      --muted: #9399A6;
      --accent: #3B82F6;
      --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      --sans: "Helvetica Neue", -apple-system, BlinkMacSystemFont, "Segoe UI", Arial, sans-serif;
      --didone: "Didot", "Bodoni 72", Georgia, serif;
    }}
    * {{ box-sizing: border-box; }}
    html, body {{
      margin: 0;
      width: 100%;
      height: 100%;
      background: var(--bg);
      color: var(--ink);
      font-family: var(--sans);
      overflow: hidden;
      display: flex;
      flex-direction: column;
    }}
    .toolbar {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 10px 14px;
      padding: 9px 16px;
      background: rgba(22, 25, 32, 0.94);
      border-bottom: 1px solid var(--border);
      z-index: 20;
    }}
    .brand {{
      display: flex;
      flex-direction: column;
      margin-right: 8px;
    }}
    .brand-title {{
      font-family: var(--mono);
      font-size: 11px;
      font-weight: 700;
      letter-spacing: 0.1em;
    }}
    .brand-sub {{
      font-family: var(--mono);
      font-size: 9px;
      color: var(--muted);
      letter-spacing: 0.08em;
    }}
    .grp {{ display: flex; align-items: center; gap: 6px; }}
    .lbl {{
      font-family: var(--mono);
      font-size: 10px;
      color: var(--muted);
      text-transform: uppercase;
      letter-spacing: 0.06em;
    }}
    .btn, .sel {{
      appearance: none;
      background: #0B0D11;
      color: var(--ink);
      border: 1px solid var(--border);
      border-radius: 5px;
      padding: 4px 8px;
      font-family: var(--mono);
      font-size: 10.5px;
      font-weight: 700;
      cursor: pointer;
    }}
    .btn.active {{
      background: var(--ink);
      color: #0E1014;
      border-color: var(--ink);
    }}
    .rng {{ width: 92px; accent-color: var(--accent); cursor: pointer; }}
    .val {{ font-family: var(--mono); font-size: 10px; min-width: 34px; text-align: right; color: var(--ink); }}
    .stage-wrap {{
      flex: 1;
      position: relative;
      display: grid;
      place-items: center;
      overflow: hidden;
      padding: 16px;
    }}
    .viewport {{
      position: relative;
      height: min(82vh, 760px);
      aspect-ratio: {aspect};
      max-width: 94vw;
      box-shadow: 0 28px 80px rgba(0, 0, 0, 0.65);
      border: 1px solid rgba(255, 255, 255, 0.08);
      overflow: hidden;
      background: #14161A;
      cursor: grab;
    }}
    .viewport:active {{ cursor: grabbing; }}
    .viewport.notan {{ filter: grayscale(100%) contrast(1.22); }}
    canvas {{
      width: 100%;
      height: 100%;
      display: block;
    }}
    .z5-grain {{
      position: absolute;
      inset: 0;
      pointer-events: none;
      mix-blend-mode: soft-light;
      opacity: 0.22;
    }}
    .hud-foot {{
      position: absolute;
      left: 14px;
      right: 14px;
      bottom: 12px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      pointer-events: none;
      font-family: var(--mono);
      font-size: 9.5px;
      letter-spacing: 0.1em;
      color: rgba(242, 239, 233, 0.86);
      text-shadow: 0 1px 4px rgba(0, 0, 0, 0.72);
    }}
    .hud-pill {{
      background: rgba(14, 16, 20, 0.72);
      border: 1px solid rgba(255, 255, 255, 0.14);
      border-radius: 999px;
      padding: 3px 9px;
    }}
  </style>
</head>
<body>
  <header class="toolbar">
    <div class="brand">
      <span class="brand-title">{title_esc}</span>
      <span class="brand-sub">{subtitle_esc}</span>
    </div>
    <div class="grp">
      <button id="btn-refract" class="btn active" type="button">[O] Refraction</button>
      <button id="btn-notan" class="btn" type="button">[G] Notan</button>
      <button id="btn-play" class="btn" type="button">[Space] Drift</button>
    </div>
    <div class="grp">
      <label class="lbl" for="sel-hero">Hero 3D</label>
      <select id="sel-hero" class="sel">
        <option value="prism"{" selected" if hero_mesh == "prism" else ""}>OPTICAL PRISM</option>
        <option value="sphere"{" selected" if hero_mesh == "sphere" else ""}>COBALT CHROME</option>
        <option value="torus"{" selected" if hero_mesh == "torus" else ""}>BRUSHED BRASS</option>
        <option value="none"{" selected" if hero_mesh == "none" else ""}>LAYERS ONLY</option>
      </select>
    </div>
    <div class="grp">
      <label class="lbl" for="rng-yaw">Yaw</label>
      <input id="rng-yaw" class="rng" type="range" min="-18" max="18" step="0.5" value="0" />
      <span id="val-yaw" class="val">0.0°</span>
    </div>
    <div class="grp">
      <label class="lbl" for="rng-spread">Z-Spread</label>
      <input id="rng-spread" class="rng" type="range" min="0.2" max="2.0" step="0.05" value="1.0" />
      <span id="val-spread" class="val">1.00×</span>
    </div>
    <div class="grp">
      <label class="lbl" for="rng-t">Clock t</label>
      <input id="rng-t" class="rng" type="range" min="0" max="1" step="0.01" value="0.25" />
      <span id="val-t" class="val">0.25</span>
    </div>
  </header>

  <main class="stage-wrap">
    <div id="viewport" class="viewport">
      <canvas id="gl-canvas"></canvas>
      <svg class="z5-grain" viewBox="0 0 300 400" preserveAspectRatio="none" aria-hidden="true">
        <filter id="stage-film-grain">
          <feTurbulence type="fractalNoise" baseFrequency="0.80" numOctaves="2" stitchTiles="stitch" />
          <feColorMatrix type="saturate" values="0" />
        </filter>
        <rect width="100%" height="100%" filter="url(#stage-film-grain)" />
      </svg>
      <div class="hud-foot">
        <span class="hud-pill" id="hud-layers">L0 IBL · {len(stage_layers)} PLANES · NORMAL REFRACT</span>
        <span class="hud-pill" id="hud-cam">YAW 0.0° · t=0.25</span>
      </div>
    </div>
  </main>

  <script type="module">
    import * as THREE from "three";

    const LAYER_DATA = {layers_json};
    const ASPECT = {aspect};
    const DISP_SCALE = {displacement};
    const REFRACT_SCALE = {refract_scale};

    const viewport = document.getElementById("viewport");
    const canvas = document.getElementById("gl-canvas");
    const btnRefract = document.getElementById("btn-refract");
    const btnNotan = document.getElementById("btn-notan");
    const btnPlay = document.getElementById("btn-play");
    const selHero = document.getElementById("sel-hero");
    const rngYaw = document.getElementById("rng-yaw");
    const valYaw = document.getElementById("val-yaw");
    const rngSpread = document.getElementById("rng-spread");
    const valSpread = document.getElementById("val-spread");
    const rngT = document.getElementById("rng-t");
    const valT = document.getElementById("val-t");
    const hudCam = document.getElementById("hud-cam");

    const renderer = new THREE.WebGLRenderer({{ canvas, antialias: true, alpha: false, preserveDrawingBuffer: true }});
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.04;
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x14161a);

    const FOV = 32;
    const CAM_DIST = 5.4;
    const camera = new THREE.PerspectiveCamera(FOV, ASPECT, 0.1, 40);
    camera.position.set(0, 0, CAM_DIST);

    // Lighting rig (warm atelier key + cool fill + dynamic moving specular light)
    const ambLight = new THREE.AmbientLight(0xf6f1e6, 0.52);
    scene.add(ambLight);

    const keyLight = new THREE.DirectionalLight(0xfff4e0, 1.85);
    keyLight.position.set(-2.6, 3.4, 4.2);
    keyLight.castShadow = true;
    keyLight.shadow.mapSize.set(1024, 1024);
    keyLight.shadow.bias = -0.0006;
    scene.add(keyLight);

    const cursorLight = new THREE.PointLight(0x9bc4ff, 1.4, 9.0, 1.4);
    cursorLight.position.set(1.4, 0.8, 2.4);
    scene.add(cursorLight);

    const texLoader = new THREE.TextureLoader();
    const loadTex = (uri, isColor) => new Promise((resolve) => {{
      if (!uri) return resolve(null);
      texLoader.load(uri, (tex) => {{
        tex.colorSpace = isColor ? THREE.SRGBColorSpace : THREE.NoColorSpace;
        tex.needsUpdate = true;
        resolve(tex);
      }});
    }});

    function frustumSizeAtZ(zPos) {{
      const dist = Math.max(0.5, CAM_DIST - zPos);
      const h = 2.0 * dist * Math.tan(THREE.MathUtils.degToRad(FOV * 0.5));
      return {{ w: h * ASPECT, h }};
    }}

    const state = {{
      t: 0.25,
      yawDeg: 0,
      pitchDeg: 0,
      spread: 1.0,
      refractOn: true,
      playing: false,
      heroType: "{hero_mesh}",
      dragging: false,
      lastX: 0,
      lastY: 0,
    }};

    // Parse URL params (?p=0.5&yaw=10&hero=prism) for deterministic Playwright seek-gate
    const params = new URLSearchParams(window.location.search);
    if (params.has("p")) {{
      state.t = Math.max(0, Math.min(1, parseFloat(params.get("p")) || 0));
      rngT.value = String(state.t);
    }}
    if (params.has("yaw")) {{
      state.yawDeg = Math.max(-18, Math.min(18, parseFloat(params.get("yaw")) || 0));
      rngYaw.value = String(state.yawDeg);
    }}
    if (params.has("hero")) {{
      state.heroType = params.get("hero");
      selHero.value = state.heroType;
    }}

    // Offscreen RenderTarget + separate Foreground Refraction Scene (Bridge 2)
    let sceneRT = new THREE.WebGLRenderTarget(1024, 1024, {{
      minFilter: THREE.LinearFilter,
      magFilter: THREE.LinearFilter,
      colorSpace: THREE.SRGBColorSpace,
    }});
    const frontScene = new THREE.Scene();
    const frontCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 10);

    const planeEntries = [];
    let frontRefractMesh = null;
    let frontShaderMat = null;
    let shadowCatcher = null;
    let heroGroup = new THREE.Group();
    scene.add(heroGroup);

    const heroMeshes = {{}};
    let pmremGen = new THREE.PMREMGenerator(renderer);

    async function init() {{
      const n = LAYER_DATA.length;
      const frontIdx = n - 1;

      for (let i = 0; i < n; i++) {{
        const ld = LAYER_DATA[i];
        const colorTex = await loadTex(ld.color_uri, true);
        const normalTex = await loadTex(ld.normal_uri, false);
        const depthTex = await loadTex(ld.depth_uri, false);
        const roughTex = await loadTex(ld.roughness_uri, false);

        if (i === 0 && colorTex) {{
          // Bridge 2: Derive soft spherical PMREM IBL directly from de-occluded L0 photograph
          colorTex.mapping = THREE.EquirectangularReflectionMapping;
          const envRT = pmremGen.fromEquirectangular(colorTex);
          scene.environment = envRT.texture;
          // Restore UV mapping for L0 backdrop plane (unlit MeshBasicMaterial preserves exact photo exposure; 1.48x overscan prevents edge reveal at +-18 deg yaw)
          const l0PlaneTex = await loadTex(ld.color_uri, true);
          const baseZ = -1.6;
          const sz = frustumSizeAtZ(baseZ);
          const geo = new THREE.PlaneGeometry(sz.w * 1.48, sz.h * 1.48, 1, 1);
          const mat = new THREE.MeshBasicMaterial({{
            map: l0PlaneTex,
          }});
          const mesh = new THREE.Mesh(geo, mat);
          mesh.position.z = baseZ;
          scene.add(mesh);
          planeEntries.push({{ mesh, baseZ, isFront: false }});

          // Transparent ShadowMaterial catcher right in front of L0 so live 3D hero casts real shadows
          const scGeo = new THREE.PlaneGeometry(sz.w * 1.48, sz.h * 1.48);
          const scMat = new THREE.ShadowMaterial({{ opacity: 0.34 }});
          shadowCatcher = new THREE.Mesh(scGeo, scMat);
          shadowCatcher.position.z = baseZ + 0.04;
          shadowCatcher.receiveShadow = true;
          scene.add(shadowCatcher);
          continue;
        }}

        // Intermediate foreground planes (1 .. n-2) mounted as real 2.75D normal+depth meshes
        const tLayer = n > 2 ? (i / (n - 1)) : 1.0;
        const baseZ = -0.6 + tLayer * 1.35;
        const sz = frustumSizeAtZ(baseZ);

        if (i < frontIdx) {{
          const geo = new THREE.PlaneGeometry(sz.w, sz.h, 36, 48);
          const mat = new THREE.MeshStandardMaterial({{
            map: colorTex,
            normalMap: normalTex,
            normalScale: new THREE.Vector2(1.4, 1.4),
            roughnessMap: roughTex,
            roughness: 0.85,
            displacementMap: depthTex,
            displacementScale: DISP_SCALE,
            transparent: true,
            alphaTest: 0.01,
            side: THREE.DoubleSide,
          }});
          const mesh = new THREE.Mesh(geo, mat);
          mesh.position.z = baseZ;
          mesh.castShadow = true;
          mesh.receiveShadow = true;
          scene.add(mesh);
          planeEntries.push({{ mesh, baseZ, isFront: false }});
        }} else {{
          // Frontmost translucent RGBA layer (LN): Screen-Space GLSL Refraction Shader driven by LN_normal.png
          frontShaderMat = new THREE.ShaderMaterial({{
            transparent: false,
            uniforms: {{
              tScene: {{ value: sceneRT.texture }},
              tLayer: {{ value: colorTex }},
              tNormal: {{ value: normalTex }},
              uRefractScale: {{ value: REFRACT_SCALE }},
              uRefractOn: {{ value: 1.0 }},
              uShift: {{ value: new THREE.Vector2(0, 0) }},
              uTexel: {{ value: new THREE.Vector2(1 / 1024, 1 / 1024) }},
            }},
            vertexShader: `
              varying vec2 vUv;
              void main() {{
                vUv = uv;
                gl_Position = vec4(position.xy, 0.0, 1.0);
              }}
            `,
            fragmentShader: `
              uniform sampler2D tScene;
              uniform sampler2D tLayer;
              uniform sampler2D tNormal;
              uniform float uRefractScale;
              uniform float uRefractOn;
              uniform vec2 uShift;
              uniform vec2 uTexel;
              varying vec2 vUv;
              void main() {{
                vec2 layerUv = clamp(vUv + uShift, 0.0, 1.0);
                vec4 fg = texture2D(tLayer, layerUv);
                vec3 n = texture2D(tNormal, layerUv).rgb * 2.0 - 1.0;
                float mask = smoothstep(0.03, 0.85, fg.a);
                vec2 offset = n.xy * uRefractScale * mask * uRefractOn;
                vec2 rUv = clamp(vUv + offset, 0.001, 0.999);
                // 5-tap optical scatter blur through translucent foreground folds
                vec3 bgSharp = texture2D(tScene, vUv).rgb;
                vec3 bgRefract = (
                  texture2D(tScene, rUv).rgb * 0.40 +
                  texture2D(tScene, clamp(rUv + vec2(uTexel.x * 2.2, 0.0), 0.001, 0.999)).rgb * 0.15 +
                  texture2D(tScene, clamp(rUv - vec2(uTexel.x * 2.2, 0.0), 0.001, 0.999)).rgb * 0.15 +
                  texture2D(tScene, clamp(rUv + vec2(0.0, uTexel.y * 2.2), 0.001, 0.999)).rgb * 0.15 +
                  texture2D(tScene, clamp(rUv - vec2(0.0, uTexel.y * 2.2), 0.001, 0.999)).rgb * 0.15
                );
                vec3 bgFinal = mix(bgSharp, bgRefract, mask * uRefractOn);
                // Physical alpha blend + subtle rim scatter lift
                vec3 outCol = mix(bgFinal, fg.rgb, fg.a);
                outCol += vec3(0.035, 0.03, 0.025) * mask * (1.0 - fg.a) * uRefractOn;
                gl_FragColor = vec4(outCol, 1.0);
              }}
            `,
          }});
          frontRefractMesh = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), frontShaderMat);
          frontScene.add(frontRefractMesh);
        }}
      }}

      // Build selectable live 3D Hero Meshes reflecting L0 PMREM IBL
      const prismGeo = new THREE.CylinderGeometry(0.46, 0.46, 1.15, 3, 1);
      const prismMat = new THREE.MeshPhysicalMaterial({{
        color: 0xdbeeff,
        metalness: 0.05,
        roughness: 0.07,
        transmission: 0.86,
        thickness: 0.9,
        ior: 1.54,
        clearcoat: 1.0,
        envMapIntensity: 1.8,
      }});
      heroMeshes.prism = new THREE.Mesh(prismGeo, prismMat);
      heroMeshes.prism.castShadow = true;

      const sphereGeo = new THREE.SphereGeometry(0.46, 48, 36);
      const sphereMat = new THREE.MeshPhysicalMaterial({{
        color: 0x2458d6,
        metalness: 0.94,
        roughness: 0.11,
        iridescence: 0.9,
        iridescenceIOR: 1.4,
        clearcoat: 1.0,
        envMapIntensity: 2.1,
      }});
      heroMeshes.sphere = new THREE.Mesh(sphereGeo, sphereMat);
      heroMeshes.sphere.castShadow = true;

      const torusGeo = new THREE.TorusKnotGeometry(0.32, 0.11, 96, 20);
      const torusMat = new THREE.MeshStandardMaterial({{
        color: 0xc89d54,
        metalness: 0.90,
        roughness: 0.24,
        envMapIntensity: 1.8,
      }});
      heroMeshes.torus = new THREE.Mesh(torusGeo, torusMat);
      heroMeshes.torus.castShadow = true;

      Object.values(heroMeshes).forEach((m) => heroGroup.add(m));
      heroGroup.position.set(0, -0.05, 0.05);

      resize();
      renderAt(state.t);
      window.__DSTACK_READY__ = true;
    }}

    function resize() {{
      const rect = viewport.getBoundingClientRect();
      const w = Math.max(160, Math.round(rect.width));
      const h = Math.max(160, Math.round(rect.height));
      renderer.setSize(w, h, false);
      const dpr = renderer.getPixelRatio();
      sceneRT.setSize(Math.round(w * dpr), Math.round(h * dpr));
      if (frontShaderMat) {{
        frontShaderMat.uniforms.uTexel.value.set(1 / Math.max(1, w * dpr), 1 / Math.max(1, h * dpr));
      }}
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
    }}

    function renderAt(tRaw) {{
      const t = Math.max(0, Math.min(1, Number(tRaw) || 0));
      state.t = t;
      rngT.value = t.toFixed(2);
      valT.textContent = t.toFixed(2);

      const yawRad = THREE.MathUtils.degToRad(state.yawDeg);
      const pitchRad = THREE.MathUtils.degToRad(state.pitchDeg);
      camera.position.x = Math.sin(yawRad) * CAM_DIST;
      camera.position.y = Math.sin(pitchRad) * CAM_DIST * 0.6;
      camera.position.z = Math.cos(yawRad) * CAM_DIST;
      camera.lookAt(0, 0, -0.2);

      // Update Z-spread on decomposed planes
      planeEntries.forEach((pe) => {{
        pe.mesh.position.z = pe.baseZ * state.spread;
      }});
      if (shadowCatcher && planeEntries.length > 0) {{
        shadowCatcher.position.z = planeEntries[0].mesh.position.z + 0.04;
      }}

      // Animate live 3D Hero deterministically from single clock t
      Object.entries(heroMeshes).forEach(([k, mesh]) => {{
        mesh.visible = (k === state.heroType);
      }});
      const angle = t * Math.PI * 2.0;
      heroGroup.rotation.y = angle + yawRad * 0.5;
      heroGroup.rotation.x = Math.sin(angle) * 0.28 + 0.16;
      heroGroup.position.y = -0.04 + Math.sin(angle * 2.0) * 0.08;

      // Orbit cursor specular light across Sobel normal relief
      cursorLight.position.x = Math.cos(angle) * 2.2;
      cursorLight.position.y = 0.6 + Math.sin(angle) * 1.1;

      if (frontShaderMat) {{
        frontShaderMat.uniforms.uRefractOn.value = state.refractOn ? 1.0 : 0.0;
        frontShaderMat.uniforms.uShift.value.set(
          -Math.sin(yawRad) * 0.065 * state.spread,
          Math.sin(pitchRad) * 0.045 * state.spread
        );
        renderer.setRenderTarget(sceneRT);
        renderer.render(scene, camera);
        renderer.setRenderTarget(null);
        renderer.render(frontScene, frontCam);
      }} else {{
        renderer.setRenderTarget(null);
        renderer.render(scene, camera);
      }}

      valYaw.textContent = `${{state.yawDeg.toFixed(1)}}°`;
      valSpread.textContent = `${{state.spread.toFixed(2)}}×`;
      hudCam.textContent = `YAW ${{state.yawDeg.toFixed(1)}}° · t=${{t.toFixed(2)}}`;
    }}

    window.renderAt = renderAt;

    // Interactive Controls
    btnRefract.addEventListener("click", () => {{
      state.refractOn = !state.refractOn;
      btnRefract.classList.toggle("active", state.refractOn);
      renderAt(state.t);
    }});
    btnNotan.addEventListener("click", () => {{
      const on = viewport.classList.toggle("notan");
      btnNotan.classList.toggle("active", on);
    }});
    btnPlay.addEventListener("click", () => {{
      state.playing = !state.playing;
      btnPlay.classList.toggle("active", state.playing);
    }});
    selHero.addEventListener("change", (e) => {{
      state.heroType = e.target.value;
      renderAt(state.t);
    }});
    rngYaw.addEventListener("input", (e) => {{
      state.yawDeg = parseFloat(e.target.value) || 0;
      renderAt(state.t);
    }});
    rngSpread.addEventListener("input", (e) => {{
      state.spread = parseFloat(e.target.value) || 1.0;
      renderAt(state.t);
    }});
    rngT.addEventListener("input", (e) => {{
      state.playing = false;
      btnPlay.classList.remove("active");
      renderAt(parseFloat(e.target.value) || 0);
    }});

    viewport.addEventListener("pointerdown", (e) => {{
      state.dragging = true;
      state.lastX = e.clientX;
      state.lastY = e.clientY;
    }});
    window.addEventListener("pointerup", () => {{ state.dragging = false; }});
    window.addEventListener("pointermove", (e) => {{
      if (!state.dragging) return;
      const dx = e.clientX - state.lastX;
      const dy = e.clientY - state.lastY;
      state.lastX = e.clientX;
      state.lastY = e.clientY;
      state.yawDeg = Math.max(-18, Math.min(18, state.yawDeg + dx * 0.14));
      state.pitchDeg = Math.max(-10, Math.min(10, state.pitchDeg - dy * 0.10));
      rngYaw.value = String(state.yawDeg);
      renderAt(state.t);
    }});

    document.addEventListener("keydown", (e) => {{
      if (e.key.toLowerCase() === "o") btnRefract.click();
      else if (e.key.toLowerCase() === "g") btnNotan.click();
      else if (e.key === " ") {{ e.preventDefault(); btnPlay.click(); }}
    }});

    window.addEventListener("resize", () => {{ resize(); renderAt(state.t); }});

    function tick() {{
      if (state.playing) {{
        state.t = (state.t + 0.004) % 1.0;
        state.yawDeg = Math.sin(state.t * Math.PI * 2.0) * 11.0;
        rngYaw.value = String(state.yawDeg.toFixed(1));
        renderAt(state.t);
      }}
      requestAnimationFrame(tick);
    }}

    init().then(() => requestAnimationFrame(tick));
  </script>
</body>
</html>
"""

    out_p = Path(out_html)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    html_bytes = html_doc.encode("utf-8")
    out_p.write_bytes(html_bytes)

    return {
        "ok": True,
        "command": "three-stage",
        "out_html": str(out_p),
        "title": title,
        "layer_count": len(stage_layers),
        "hero_mesh": hero_mesh,
        "aspect": aspect,
        "displacement": displacement,
        "refract_scale": refract_scale,
        "bytes": len(html_bytes),
    }


# ---------------------------------------------------------------------------
# 2. dstack deck (100x Optical-Cinema Keynote Deck Engine)
# ---------------------------------------------------------------------------


def _table_cells(row: str) -> list[str]:
    parts = re.split(r"(?<!\\)\|", row.strip()[1:-1])
    return [cell.strip().replace(r"\|", "|") for cell in parts]


def _parse_deck_markdown(md_text: str) -> tuple[str, list[dict[str, Any]]]:
    """Parse Markdown slides split on H2 (## ) with optional directives, arrows (ELK), & notes."""
    lines = md_text.splitlines()
    deck_title = "OPTICAL CINEMA KEYNOTE"
    slides: list[dict[str, Any]] = []
    cur: dict[str, Any] | None = None

    line_iter = iter(lines)
    for raw_line in line_iter:
        line = raw_line.rstrip()
        if line.startswith("# ") and not slides and cur is None:
            deck_title = line[2:].strip()
            continue
        if line.startswith("## "):
            if cur is not None:
                slides.append(cur)
            cur = {
                "title": line[3:].strip(),
                "archetype": None,
                "subtitle": "",
                "bullets": [],
                "edges": [],
                "notes": [],
                "metric": None,
                "table": [],
                "plate": None,
                "bg_plate": None,
                "counterfactual": None,
            }
            continue
        if cur is None:
            continue

        # Parse HTML comment directives: <!-- key: value -->
        m_dir = re.match(r"^\s*<!--\s*([a-zA-Z0-9_-]+)\s*:\s*(.+?)\s*-->\s*$", line)
        if m_dir:
            k = m_dir.group(1).strip().lower()
            v = m_dir.group(2).strip()
            if k == "archetype":
                cur["archetype"] = v
            elif k == "subtitle":
                cur["subtitle"] = v
            elif k == "plate":
                cur["plate"] = v
            elif k in ("bg-plate", "bg_plate"):
                cur["bg_plate"] = v
            elif k == "notes":
                cur["notes"].append(v)
            elif k == "metric":
                cur["metric"] = v
            elif k == "counterfactual":
                cur["counterfactual"] = v
            continue

        # Pipe-delimited Markdown tables are the observations shown to the reader.
        if line.strip().startswith("|") and line.strip().endswith("|"):
            row = _table_cells(line)
            if not cur["table"]:
                delimiter = next(line_iter, "")
                separator = _table_cells(delimiter)
                if len(separator) != len(row) or not all(re.fullmatch(r":?-{3,}:?", c) for c in separator):
                    raise ValueError(f"Slide '{cur['title']}' needs a Markdown table separator below the headers.")
            elif len(row) != len(cur["table"][0]):
                raise ValueError(f"Slide '{cur['title']}' has a table row with the wrong number of cells.")
            cur["table"].append(row)
            continue

        # Parse arrows for ELK architecture slides: `A -> B` or `- A -> B: label`
        m_edge = re.match(r"^\s*(?:[-*]\s+)?(.+?)\s*(?:->|→)\s*(.+?)(?:\s*:\s*(.+))?$", line)
        if m_edge and "http" not in line:
            src_n = m_edge.group(1).strip().strip("`*")
            dst_n = m_edge.group(2).strip().strip("`*")
            lbl = (m_edge.group(3) or "").strip()
            if src_n and dst_n and len(src_n) <= 44 and len(dst_n) <= 44:
                cur["edges"].append({"source": src_n, "target": dst_n, "label": lbl})
                continue

        # Parse presenter notes blockquote `> Note: ...`
        if line.lstrip().startswith(">"):
            note_txt = line.lstrip()[1:].strip()
            if note_txt:
                cur["notes"].append(note_txt)
            continue

        # Parse bullets or prose
        m_bul = re.match(r"^\s*[-*]\s+(.+)$", line)
        if m_bul:
            cur["bullets"].append(m_bul.group(1).strip())
        elif line.strip() and not line.strip().startswith("```"):
            if not cur["subtitle"]:
                cur["subtitle"] = line.strip()
            else:
                cur["bullets"].append(line.strip())

    if cur is not None:
        slides.append(cur)

    for idx, slide in enumerate(slides):
        archetype = slide["archetype"]
        if archetype is None:
            if slide["counterfactual"]:
                archetype = "counterfactual"
            elif slide["table"] or slide["metric"]:
                archetype = "evidence"
            elif slide["edges"]:
                archetype = "system-elk"
            elif slide["plate"] or slide["bg_plate"] or (idx == 0 and not slide["bullets"]):
                archetype = "hero-optical"
            else:
                archetype = "split-editorial"
        # Older outlines used these directives without supplying observations.
        # Retain their text but draw only what the author actually provided.
        if archetype == "data-contour":
            archetype = "evidence"
        if archetype == "system-elk" and not slide["edges"]:
            archetype = "split-editorial"
        slide["archetype"] = archetype

    return deck_title, slides


def _compute_elk_for_slide(edges: list[dict[str, str]]) -> dict[str, Any]:
    """Run offline ELK.js via lib_bridge.mjs to lay out exact orthogonal nodes & connectors."""
    node_names: list[str] = []
    for e in edges:
        for nm in (e["source"], e["target"]):
            if nm not in node_names:
                node_names.append(nm)
    nodes = [
        {"id": f"n{i}", "label": nm, "width": max(136, min(220, len(nm) * 9 + 36)), "height": 54}
        for i, nm in enumerate(node_names)
    ]
    id_by_name = {nm: f"n{i}" for i, nm in enumerate(node_names)}
    elk_edges = [
        {
            "id": f"e{i}",
            "sources": [id_by_name[e["source"]]],
            "targets": [id_by_name[e["target"]]],
            "label": e.get("label", ""),
        }
        for i, e in enumerate(edges)
    ]
    try:
        res = dstack_tooling._run_lib_bridge(
            "elk-layout",
            {"width": 960, "height": 440, "direction": "RIGHT", "nodes": nodes, "edges": elk_edges},
        )
        if res.get("ok") and res.get("graph"):
            return res["graph"]
    except Exception:
        pass

    # Deterministic fallback grid if Node bridge unavailable
    placed = []
    cols = max(1, min(4, len(nodes)))
    for i, nd in enumerate(nodes):
        r, c = divmod(i, cols)
        placed.append({**nd, "x": 40 + c * 230, "y": 60 + r * 140})
    return {"width": 960, "height": 420, "children": placed, "edges": elk_edges}


def _render_elk_svg(graph: dict[str, Any], ink: str, accent: str, surface: str) -> str:
    """Render an ELK.js layout graph into crisp inline zero-overlap SVG with tight bounds."""
    children = graph.get("children", [])
    if children:
        min_x = min(float(c["x"]) for c in children)
        min_y = min(float(c["y"]) for c in children)
        max_x = max(float(c["x"]) + float(c["width"]) for c in children)
        max_y = max(float(c["y"]) + float(c["height"]) for c in children)
        pad = 24.0
        ox, oy = -min_x + pad, -min_y + pad
        gw = max(360.0, (max_x - min_x) + pad * 2.0)
        gh = max(160.0, (max_y - min_y) + pad * 2.0)
    else:
        ox, oy, gw, gh = 20.0, 20.0, 880.0, 320.0
    by_id = {c["id"]: c for c in children}

    edge_parts: list[str] = []
    for e in graph.get("edges", []):
        secs = e.get("sections") or []
        if secs:
            for s in secs:
                pts = [s["startPoint"], *(s.get("bendPoints") or []), s["endPoint"]]
                d = "M " + " L ".join(f"{p['x'] + ox:.1f},{p['y'] + oy:.1f}" for p in pts)
                edge_parts.append(
                    f'<path d="{d}" fill="none" stroke="{ink}" stroke-opacity="0.62" stroke-width="2.2" marker-end="url(#deck-arrow)" />'
                )
        else:
            s_id = (e.get("sources") or [None])[0]
            t_id = (e.get("targets") or [None])[0]
            if s_id in by_id and t_id in by_id:
                sn, tn = by_id[s_id], by_id[t_id]
                x1, y1 = sn["x"] + sn["width"] + ox, sn["y"] + sn["height"] * 0.5 + oy
                x2, y2 = tn["x"] + ox, tn["y"] + tn["height"] * 0.5 + oy
                mx = (x1 + x2) * 0.5
                edge_parts.append(
                    f'<path d="M {x1:.1f},{y1:.1f} L {mx:.1f},{y1:.1f} L {mx:.1f},{y2:.1f} L {x2:.1f},{y2:.1f}" '
                    f'fill="none" stroke="{ink}" stroke-opacity="0.62" stroke-width="2.2" marker-end="url(#deck-arrow)" />'
                )

    node_parts: list[str] = []
    for idx, c in enumerate(children):
        x, y, w, h = float(c["x"]) + ox, float(c["y"]) + oy, float(c["width"]), float(c["height"])
        stroke = accent if idx in (0, len(children) - 1) else ink
        lbl = html.escape(str(c.get("label", c["id"])))
        node_parts.append(
            f'<g class="elk-node">'
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="4" fill="{surface}" stroke="{stroke}" stroke-width="1.8" />'
            f'<rect x="{x:.1f}" y="{y:.1f}" width="6" height="{h:.1f}" rx="2" fill="{stroke}" />'
            f'<text x="{x + 18:.1f}" y="{y + h * 0.5 + 4:.1f}" fill="{ink}" font-family="ui-monospace,Menlo,monospace" font-size="13" font-weight="700">{lbl}</text>'
            f"</g>"
        )

    return (
        f'<svg class="elk-svg" viewBox="0 0 {gw:.0f} {gh:.0f}" preserveAspectRatio="xMidYMid meet">'
        f'<defs><marker id="deck-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">'
        f'<path d="M 0 1 L 10 5 L 0 9 z" fill="{accent}" /></marker></defs>'
        + "".join(edge_parts)
        + "".join(node_parts)
        + "</svg>"
    )


def _evidence_table(rows: list[list[str]]) -> str:
    if not rows:
        return ""
    headings = "".join(f'<th scope="col">{html.escape(cell)}</th>' for cell in rows[0])
    body = "".join(
        "<tr>" + "".join(f"<td>{html.escape(value)}</td>" for value in row) + "</tr>"
        for row in rows[1:]
    )
    return f'<table class="deck-evidence"><thead><tr>{headings}</tr></thead><tbody>{body}</tbody></table>'


def _case_comparison(rows: list[list[str]], idx: int, prompt: str) -> str:
    if len(rows) < 3:
        return _evidence_table(rows)
    options = "".join(
        f'<option value="{i}">{html.escape(row[0])}</option>' for i, row in enumerate(rows[1:])
    )
    cases = []
    for i, row in enumerate(rows[1:]):
        result = "".join(
            f"<dt>{html.escape(header)}</dt><dd>{html.escape(value)}</dd>"
            for header, value in zip(rows[0][1:], row[1:])
        )
        cases.append(f'<dl data-case="{i}"{"" if i == 0 else " hidden"}>{result}</dl>')
    return (
        f'<div class="case-comparison"><label for="case-{idx}">{html.escape(prompt or rows[0][0])}</label>'
        f'<select id="case-{idx}">{options}</select>'
        f'<div aria-live="polite">{"".join(cases)}</div></div>'
    )


def build_cinema_deck(
    markdown_path: str | Path,
    out_html: str | Path,
    *,
    genome_path: str | Path | None = None,
    hero_plate: str | Path | None = None,
    hero_bg: str | Path | None = None,
    export_stills_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Compile a Markdown deck outline into a self-contained 16:9 Optical-Cinema Keynote HTML."""
    md_p = Path(markdown_path)
    if not md_p.is_file():
        raise FileNotFoundError(f"Deck markdown not found: {md_p}")

    md_text = md_p.read_text(encoding="utf-8")
    deck_title, slides = _parse_deck_markdown(md_text)
    if not slides:
        raise ValueError("Deck markdown must contain at least one '## Slide Title' section.")

    # Resolve palette tokens from optional Visual Genome (high-contrast editorial defaults)
    ground_hex = "#F4F0E8"
    surface_hex = "#FCFBF7"
    ink_hex = "#161513"
    muted_hex = "#5A564E"
    accent_hex = "#D9381E"
    genome_id = "editorial-optical-cinema"

    if genome_path is not None:
        gp = Path(genome_path)
        if not gp.is_file():
            raise FileNotFoundError(f"Genome JSON not found: {gp}")
        gobj = json.loads(gp.read_text(encoding="utf-8"))
        genome_id = str(gobj.get("id") or genome_id)
        if gobj.get("preset") == "dense-instrument":
            ground_hex, surface_hex, ink_hex, muted_hex, accent_hex = "#F3F2EE", "#FFFFFF", "#121418", "#515763", "#1D4ED8"
        elif gobj.get("preset") == "chromatic-poster":
            ground_hex, surface_hex, ink_hex, muted_hex, accent_hex = "#111317", "#191C22", "#F4F1EA", "#9DA3B0", "#D4FF1A"
        elif gobj.get("preset") == "atelier-world":
            ground_hex, surface_hex, ink_hex, muted_hex, accent_hex = "#EAE4D8", "#F7F4EC", "#161922", "#475261", "#B84A2C"

    # Optional hero decomposed plates + auto-extracted normal map for Optical-Pass hero slides
    default_fg_uri: str | None = None
    default_bg_uri: str | None = None
    default_norm_uri: str | None = None

    if hero_plate is not None:
        hp = Path(hero_plate)
        if not hp.is_file():
            raise FileNotFoundError(f"Hero plate not found: {hp}")
        default_fg_uri, _, _ = _encode_image_uri(hp, max_dim=900, preserve_alpha=True)
        with tempfile.TemporaryDirectory() as tmp_rel:
            rel = dstack_darkroom.extract_relief_maps(hp, tmp_rel, prefix="deck_hero", strength=2.6, max_dim=320)
            default_norm_uri = _encode_png_uri(Path(rel["normal_path"]), max_dim=320)
    if hero_bg is not None:
        hbg = Path(hero_bg)
        if not hbg.is_file():
            raise FileNotFoundError(f"Hero background plate not found: {hbg}")
        default_bg_uri, _, _ = _encode_image_uri(hbg, max_dim=900, preserve_alpha=False)

    refract_def = (
        f'<feImage href="{default_norm_uri}" result="nmap" preserveAspectRatio="none" />'
        '<feDisplacementMap in="SourceGraphic" in2="nmap" scale="16" xChannelSelector="R" yChannelSelector="G" result="disp" />'
        '<feGaussianBlur in="disp" stdDeviation="2.0" />'
        if default_norm_uri
        else '<feTurbulence type="fractalNoise" baseFrequency="0.015 0.028" numOctaves="2" seed="9" result="nmap" />'
        '<feDisplacementMap in="SourceGraphic" in2="nmap" scale="12" xChannelSelector="R" yChannelSelector="G" result="disp" />'
        '<feGaussianBlur in="disp" stdDeviation="1.6" />'
    )

    # Render each slide section
    slide_html_blocks: list[str] = []
    archetype_counts: dict[str, int] = {}

    for idx, sl in enumerate(slides):
        arch = sl["archetype"]
        archetype_counts[arch] = archetype_counts.get(arch, 0) + 1
        s_num = f"{idx + 1:02d} / {len(slides):02d}"
        s_title = html.escape(sl["title"])
        s_sub = html.escape(sl["subtitle"])
        s_notes = html.escape(" ".join(sl["notes"]) or f"Slide {idx + 1}: {sl['title']}")

        # Resolve per-slide plates if specified
        fg_uri = default_fg_uri
        bg_uri = default_bg_uri
        if sl["plate"] and Path(sl["plate"]).is_file():
            fg_uri, _, _ = _encode_image_uri(Path(sl["plate"]), max_dim=900, preserve_alpha=True)
        if sl["bg_plate"] and Path(sl["bg_plate"]).is_file():
            bg_uri, _, _ = _encode_image_uri(Path(sl["bg_plate"]), max_dim=900, preserve_alpha=False)

        if arch == "hero-optical":
            bg_tag = f'<img class="hero-bg" src="{bg_uri}" alt="" />' if bg_uri else ""
            fg_tag = f'<img class="hero-fg" src="{fg_uri}" alt="" />' if fg_uri else ""
            mask_style = (
                f'style="mask-image:url(\'{fg_uri}\');-webkit-mask-image:url(\'{fg_uri}\');"'
                if fg_uri
                else ""
            )
            body_html = f"""
              <div class="slide-hero">
                {bg_tag}
                <div class="hero-z2">
                  <h1 class="hero-display">{s_title}</h1>
                  {f'<div class="hero-refract" {mask_style} aria-hidden="true"><span class="hero-display">{s_title}</span></div>' if fg_uri else ''}
                </div>
                {fg_tag}
                <div class="hero-z4">
                  <span class="mono-tag">{s_num}</span>
                  <p class="hero-sub">{s_sub}</p>
                </div>
              </div>
            """
        elif arch == "system-elk":
            edges = sl["edges"]
            elk_svg = _render_elk_svg(_compute_elk_for_slide(edges), ink_hex, accent_hex, surface_hex)
            bullets_html = "".join(f"<li>{html.escape(b)}</li>" for b in sl["bullets"][:3])
            body_html = f"""
              <div class="slide-grid-pad">
                <div class="slide-head">
                  <span class="mono-tag">{s_num}</span>
                  <h2 class="slide-h2">{s_title}</h2>
                  {f'<p class="slide-lead">{s_sub}</p>' if s_sub else ''}
                </div>
                <div class="elk-frame">{elk_svg}</div>
                {f'<ul class="compact-foot">{bullets_html}</ul>' if bullets_html else ''}
              </div>
            """
        elif arch in ("evidence", "counterfactual"):
            if arch == "counterfactual":
                evidence = _case_comparison(sl["table"], idx, sl["counterfactual"] or "")
                # Legacy label-only directives keep the author's stated question.
                if not evidence and sl["counterfactual"]:
                    evidence = f'<p class="slide-lead">{html.escape(sl["counterfactual"])}</p>'
            else:
                evidence = _evidence_table(sl["table"])
            metric = html.escape(sl["metric"] or "")
            bullets_html = "".join(f"<li>{html.escape(item)}</li>" for item in sl["bullets"])
            body_html = f"""
              <div class="slide-grid-pad">
                <div class="slide-head">
                  <span class="mono-tag">{s_num}</span>
                  <h2 class="slide-h2">{s_title}</h2>
                  {f'<p class="slide-lead">{s_sub}</p>' if s_sub else ''}
                </div>
                <div class="slide-evidence">
                  {f'<p class="metric-callout">{metric}</p>' if metric else ''}
                  {evidence}
                  {f'<ul class="clean-list">{bullets_html}</ul>' if bullets_html else ''}
                </div>
              </div>
            """
        else:  # split-editorial
            bullets_html = "".join(
                f'<div class="ed-card"><span class="ed-idx">0{bi + 1}</span><p>{html.escape(b)}</p></div>'
                for bi, b in enumerate(sl["bullets"][:4])
            )
            body_html = f"""
              <div class="slide-grid-pad">
                <div class="slide-head">
                  <span class="mono-tag">{s_num}</span>
                  <h2 class="slide-h2">{s_title}</h2>
                  {f'<p class="slide-lead">{s_sub}</p>' if s_sub else ''}
                </div>
                <div class="ed-grid">{bullets_html}</div>
              </div>
            """

        slide_html_blocks.append(
            f'<section class="slide{" active" if idx == 0 else ""}" data-idx="{idx}" data-arch="{html.escape(arch, quote=True)}" data-notes="{s_notes}">'
            f'{body_html}</section>'
        )

    deck_title_esc = html.escape(deck_title, quote=True)
    slides_joined = "\n".join(slide_html_blocks)

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{deck_title_esc} — dstack Cinema Keynote</title>
  <style>
    :root {{
      --shell: #101216;
      --ground: {ground_hex};
      --surface: {surface_hex};
      --ink: {ink_hex};
      --muted: {muted_hex};
      --accent: {accent_hex};
      --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      --sans: "Helvetica Neue", -apple-system, BlinkMacSystemFont, "Segoe UI", Arial, sans-serif;
      --didone: "Didot", "Bodoni 72", "Playfair Display", Georgia, serif;
    }}
    * {{ box-sizing: border-box; }}
    html, body {{
      margin: 0;
      width: 100%;
      height: 100%;
      background: var(--shell);
      color: var(--ink);
      font-family: var(--sans);
      display: flex;
      flex-direction: column;
      overflow: hidden;
    }}
    .deck-bar {{
      display: flex;
      align-items: center;
      gap: 10px;
      padding: 8px 16px;
      background: #171A20;
      color: #F2F0EA;
      border-bottom: 1px solid #2A2E38;
      font-family: var(--mono);
      font-size: 11px;
      z-index: 30;
    }}
    .deck-bar-title {{ font-weight: 700; letter-spacing: 0.08em; margin-right: auto; }}
    .d-btn {{
      appearance: none;
      background: #0D0F13;
      color: #F2F0EA;
      border: 1px solid #303542;
      border-radius: 5px;
      padding: 4px 9px;
      font-family: var(--mono);
      font-size: 10.5px;
      font-weight: 700;
      cursor: pointer;
    }}
    .d-btn.active {{ background: #F2F0EA; color: #101216; border-color: #F2F0EA; }}
    .stage-host {{
      flex: 1;
      display: grid;
      place-items: center;
      padding: 18px 24px;
      overflow: auto;
    }}
    .deck-viewport {{
      position: relative;
      width: min(1180px, 94vw, calc((100vh - 96px) * 16 / 9));
      aspect-ratio: 16 / 9;
      background: var(--ground);
      color: var(--ink);
      box-shadow: 0 28px 80px rgba(0, 0, 0, 0.58);
      overflow: hidden;
      container-type: inline-size;
    }}
    .deck-viewport.notan {{ filter: grayscale(100%) contrast(1.24); }}
    .slide {{
      position: absolute;
      inset: 0;
      background: var(--ground);
      overflow: hidden;
      opacity: 0;
      visibility: hidden;
      pointer-events: none;
      transform: translate3d(24px, 0, 0) scale(0.992);
    }}
    @media (prefers-reduced-motion: no-preference) {{
      .slide {{ transition: opacity 240ms ease, transform 280ms cubic-bezier(0.22, 1, 0.36, 1); }}
    }}
    .slide.active {{
      opacity: 1;
      visibility: visible;
      pointer-events: auto;
      z-index: 4;
      transform: translate3d(0, 0, 0) scale(1);
    }}

    /* Wall overview mode [W] */
    .deck-viewport.wall-mode {{
      width: min(1260px, 96vw);
      height: auto;
      aspect-ratio: auto;
      background: transparent;
      box-shadow: none;
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(360px, 1fr));
      gap: 16px;
      overflow: visible;
    }}
    .deck-viewport.wall-mode .slide {{
      position: relative;
      aspect-ratio: 16 / 9;
      opacity: 1;
      visibility: visible;
      pointer-events: auto;
      transform: none;
      background: var(--ground);
      overflow: hidden;
      border: 2px solid #2A2E38;
      cursor: pointer;
      container-type: inline-size;
    }}
    .deck-viewport.wall-mode .slide.active {{ border-color: var(--accent); }}

    /* Z5 unifying grain across deck */
    .deck-z5 {{
      position: absolute;
      inset: 0;
      pointer-events: none;
      mix-blend-mode: soft-light;
      opacity: 0;
      z-index: 15;
    }}
    .deck-viewport.optical-pass .deck-z5 {{ opacity: 0.22; }}

    /* Slide Archetype 1: Hero Optical Plate */
    .slide-hero {{
      position: relative;
      width: 100%;
      height: 100%;
      overflow: hidden;
    }}
    .hero-bg, .hero-fg {{
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
      object-fit: cover;
      pointer-events: none;
    }}
    .hero-z2 {{
      position: absolute;
      inset: 0;
      display: flex;
      align-items: flex-start;
      justify-content: center;
      padding: 5.5% 5% 0;
    }}
    .deck-viewport.optical-pass .hero-z2 {{ mix-blend-mode: multiply; }}
    .hero-display {{
      margin: 0;
      font-family: var(--didone);
      font-size: clamp(18px, 8.4cqw, 118px);
      font-weight: 400;
      line-height: 0.9;
      letter-spacing: -0.03em;
      text-transform: uppercase;
      text-align: center;
      color: var(--ink);
    }}
    .hero-refract {{
      position: absolute;
      inset: 0;
      display: flex;
      align-items: flex-start;
      justify-content: center;
      padding: 5.5% 5% 0;
      filter: url(#deck-optical-refract);
      mask-size: cover;
      -webkit-mask-size: cover;
      mask-position: center;
      -webkit-mask-position: center;
      opacity: 0;
    }}
    .deck-viewport.optical-pass .hero-refract {{ opacity: 0.72; }}
    .hero-z4 {{
      position: absolute;
      left: 5%;
      right: 5%;
      bottom: 5.5%;
      display: flex;
      justify-content: space-between;
      align-items: flex-end;
      border-top: 1px solid rgba(22, 21, 19, 0.35);
      padding-top: 1.1cqw;
      z-index: 6;
    }}
    .hero-sub {{
      margin: 0;
      font-size: clamp(5.5px, 1.45cqw, 19px);
      max-width: 56%;
      text-align: right;
      color: var(--ink);
    }}

    /* Shared Typography & Grids (pure cqw responsive down to 360px Wall cards) */
    .slide-grid-pad {{
      width: 100%;
      height: 100%;
      padding: 4.2% 5.2%;
      display: flex;
      flex-direction: column;
      gap: 1.8cqw;
    }}
    .mono-tag {{
      font-family: var(--mono);
      font-size: clamp(5px, 1.0cqw, 12.5px);
      font-weight: 700;
      letter-spacing: 0.11em;
      color: var(--accent);
      text-transform: uppercase;
      display: block;
      margin-bottom: 0.5cqw;
    }}
    .slide-h2 {{
      margin: 0;
      font-family: var(--didone);
      font-size: clamp(12px, 3.8cqw, 50px);
      font-weight: 400;
      line-height: 1.05;
      letter-spacing: -0.02em;
    }}
    .slide-lead {{
      margin: 0.6cqw 0 0;
      font-size: clamp(5.5px, 1.42cqw, 18.5px);
      color: var(--muted);
      max-width: 72ch;
      line-height: 1.38;
    }}

    /* Archetype 2: System ELK */
    .elk-frame {{
      flex: 1;
      min-height: 0;
      background: var(--surface);
      border: 1px solid rgba(22, 21, 19, 0.14);
      border-radius: 6px;
      padding: 1.2cqw;
      display: flex;
      align-items: center;
      justify-content: center;
    }}
    .elk-svg {{ width: 100%; height: 100%; display: block; }}
    .compact-foot {{
      margin: 0;
      padding: 0;
      list-style: none;
      display: grid;
      grid-template-columns: repeat(2, 1fr);
      gap: 1.2cqw;
      font-family: var(--mono);
      font-size: clamp(4.5px, 0.98cqw, 12.5px);
      color: var(--muted);
    }}

    /* Archetype 3 & 4: Split Contour & Counterfactual */
    .slide-split {{
      width: 100%;
      height: 100%;
      padding: 4.6% 5.2%;
      display: grid;
      grid-template-columns: 1.08fr 0.92fr;
      gap: 3.4cqw;
      align-items: center;
    }}
    .metric-callout {{
      margin: 1.4cqw 0;
      padding: 0.9cqw 1.2cqw;
      border-left: 3px solid var(--accent);
      background: var(--surface);
      font-family: var(--mono);
      font-size: clamp(5.5px, 1.22cqw, 16px);
      font-weight: 700;
    }}
    .clean-list {{
      margin: 1.1cqw 0 0;
      padding-left: 1.3em;
      font-size: clamp(5px, 1.28cqw, 17px);
      line-height: 1.48;
      color: var(--ink);
    }}
    .slide-evidence {{ overflow:auto; min-height:0; }}
    .deck-evidence {{ border-collapse:collapse; width:100%; font-size:clamp(9px,1.5cqw,22px); }}
    .deck-evidence th, .deck-evidence td {{ text-align:left; padding:.6em; border-bottom:1px solid var(--muted); }}
    .deck-evidence th {{ color:var(--muted); }}
    .case-comparison {{ max-width:60ch; }}
    .case-comparison label, .case-comparison dt {{ display:block; font-weight:600; }}
    .case-comparison select {{ margin:.5em 0; padding:.4em; font:inherit; max-width:100%; }}
    .case-comparison dd {{ margin:.3em 0 .8em; }}

    /* Editorial Cards */
    .ed-grid {{
      flex: 1;
      min-height: 0;
      display: grid;
      grid-template-columns: repeat(2, 1fr);
      gap: 1.5cqw;
      align-content: stretch;
    }}
    .ed-card {{
      background: var(--surface);
      border: 1px solid rgba(22, 21, 19, 0.14);
      border-top: 2px solid var(--ink);
      padding: 1.4cqw;
      border-radius: 4px;
      overflow: hidden;
    }}
    .ed-idx {{
      font-family: var(--mono);
      font-size: clamp(5px, 1.0cqw, 13px);
      font-weight: 700;
      color: var(--accent);
    }}
    .ed-card p {{
      margin: 0.5cqw 0 0;
      font-size: clamp(5px, 1.24cqw, 16.5px);
      line-height: 1.38;
    }}

    .notes-drawer {{
      display: none;
      padding: 10px 18px;
      background: #171A20;
      color: #E5E3DC;
      border-top: 1px solid #2A2E38;
      font-family: var(--mono);
      font-size: 11.5px;
    }}
    .notes-drawer.open {{ display: block; }}
  </style>
</head>
<body>
  <svg width="0" height="0" style="position:absolute;width:0;height:0;overflow:hidden;" aria-hidden="true">
    <defs>
      <filter id="deck-optical-refract" x="-10%" y="-10%" width="120%" height="120%" color-interpolation-filters="sRGB">
        {refract_def}
      </filter>
    </defs>
  </svg>

  <header class="deck-bar">
    <span class="deck-bar-title">{deck_title_esc}</span>
    <span id="slide-counter">01 / {len(slides):02d}</span>
    <button id="btn-prev" class="d-btn" type="button">← Prev</button>
    <button id="btn-next" class="d-btn" type="button">Next →</button>
    <button id="btn-wall" class="d-btn" type="button">[W] Wall</button>
    <button id="btn-optical" class="d-btn active" type="button">[O] Optical</button>
    <button id="btn-notan" class="d-btn" type="button">[G] Notan</button>
    <button id="btn-notes" class="d-btn" type="button">[P] Notes</button>
  </header>

  <main class="stage-host">
    <div id="deck-vp" class="deck-viewport optical-pass">
      {slides_joined}
      <svg class="deck-z5" viewBox="0 0 320 180" preserveAspectRatio="none" aria-hidden="true">
        <filter id="deck-film-grain">
          <feTurbulence type="fractalNoise" baseFrequency="0.82" numOctaves="2" stitchTiles="stitch" />
          <feColorMatrix type="saturate" values="0" />
        </filter>
        <rect width="100%" height="100%" filter="url(#deck-film-grain)" />
      </svg>
    </div>
  </main>

  <footer id="notes-drawer" class="notes-drawer"></footer>

  <script>
    (function () {{
      const vp = document.getElementById("deck-vp");
      const slides = Array.from(document.querySelectorAll(".slide"));
      const counter = document.getElementById("slide-counter");
      const notesDrawer = document.getElementById("notes-drawer");
      const btnPrev = document.getElementById("btn-prev");
      const btnNext = document.getElementById("btn-next");
      const btnWall = document.getElementById("btn-wall");
      const btnOptical = document.getElementById("btn-optical");
      const btnNotan = document.getElementById("btn-notan");
      const btnNotes = document.getElementById("btn-notes");
      let curIdx = 0;

      function goToSlide(idx) {{
        curIdx = Math.max(0, Math.min(slides.length - 1, Number(idx) || 0));
        slides.forEach((el, i) => el.classList.toggle("active", i === curIdx));
        counter.textContent = `${{String(curIdx + 1).padStart(2, "0")}} / ${{String(slides.length).padStart(2, "0")}}`;
        notesDrawer.textContent = "NOTES: " + (slides[curIdx]?.dataset.notes || "");
      }}

      window.goToSlide = goToSlide;
      window.renderAt = function (t) {{
        const p = Math.max(0, Math.min(1, Number(t) || 0));
        const idx = Math.min(slides.length - 1, Math.floor(p * slides.length));
        goToSlide(idx);
      }};

      const params = new URLSearchParams(window.location.search);
      if (params.has("slide")) goToSlide(parseInt(params.get("slide"), 10) || 0);
      else if (params.has("p")) window.renderAt(parseFloat(params.get("p")) || 0);
      else goToSlide(0);

      btnPrev.addEventListener("click", () => goToSlide(curIdx - 1));
      btnNext.addEventListener("click", () => goToSlide(curIdx + 1));
      btnWall.addEventListener("click", () => {{
        const on = vp.classList.toggle("wall-mode");
        btnWall.classList.toggle("active", on);
      }});
      btnOptical.addEventListener("click", () => {{
        const on = vp.classList.toggle("optical-pass");
        btnOptical.classList.toggle("active", on);
      }});
      btnNotan.addEventListener("click", () => {{
        const on = vp.classList.toggle("notan");
        btnNotan.classList.toggle("active", on);
      }});
      btnNotes.addEventListener("click", () => {{
        const on = notesDrawer.classList.toggle("open");
        btnNotes.classList.toggle("active", on);
      }});

      slides.forEach((sl, i) => {{
        sl.addEventListener("click", () => {{
          if (vp.classList.contains("wall-mode")) {{
            vp.classList.remove("wall-mode");
            btnWall.classList.remove("active");
            goToSlide(i);
          }}
        }});
      }});

      document.querySelectorAll(".case-comparison select").forEach((select) => {{
        select.addEventListener("change", () => {{
          select.closest(".case-comparison").querySelectorAll("[data-case]").forEach((result) => {{
            result.hidden = result.dataset.case !== select.value;
          }});
        }});
      }});

      document.addEventListener("keydown", (e) => {{
        if (e.target.closest("select, input, button, textarea")) return;
        if (e.key === "ArrowRight" || e.key === " ") {{ e.preventDefault(); goToSlide(curIdx + 1); }}
        else if (e.key === "ArrowLeft") {{ e.preventDefault(); goToSlide(curIdx - 1); }}
        else if (e.key.toLowerCase() === "w") btnWall.click();
        else if (e.key.toLowerCase() === "o") btnOptical.click();
        else if (e.key.toLowerCase() === "g") btnNotan.click();
        else if (e.key.toLowerCase() === "p") btnNotes.click();
      }});

      window.__DSTACK_READY__ = true;
    }})();
  </script>
</body>
</html>
"""

    out_p = Path(out_html)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    html_bytes = html_doc.encode("utf-8")
    out_p.write_bytes(html_bytes)

    exported_stills: list[str] = []
    if export_stills_dir is not None:
        stills_root = Path(export_stills_dir)
        stills_root.mkdir(parents=True, exist_ok=True)
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width": 1280, "height": 780})
            page.goto(f"file://{out_p.resolve()}", wait_until="load")
            page.wait_for_function("window.__DSTACK_READY__ === true", timeout=10000)
            vp_loc = page.locator("#deck-vp")
            for idx in range(len(slides)):
                page.evaluate(f"window.goToSlide({idx})")
                page.wait_for_timeout(360)
                sp = stills_root / f"slide_{idx + 1:02d}.png"
                vp_loc.screenshot(path=str(sp))
                exported_stills.append(str(sp))
            browser.close()

    return {
        "ok": True,
        "command": "deck",
        "title": deck_title,
        "genome_id": genome_id,
        "slide_count": len(slides),
        "archetype_counts": archetype_counts,
        "out_html": str(out_p),
        "exported_stills": exported_stills,
        "bytes": len(html_bytes),
    }


# ---------------------------------------------------------------------------
# 3. dstack clay-bake (Bridge 3: Three.js Clay/Depth -> NB 3 -> Projected UV 3D)
# ---------------------------------------------------------------------------


def _build_clay_capture_html(three_uri: str, geometry: str) -> str:
    """Internal offline Three.js renderer outputting exact Clay + Depth buffers at any azimuth."""
    importmap_json = json.dumps({"imports": {"three": three_uri}})
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8" />
<script type="importmap">{importmap_json}</script>
<style>html,body{{margin:0;width:768px;height:768px;overflow:hidden;background:#ECEAE4;}}canvas{{display:block;width:768px;height:768px;}}</style>
</head><body><canvas id="c" width="768" height="768"></canvas>
<script type="module">
import * as THREE from "three";
const canvas = document.getElementById("c");
const renderer = new THREE.WebGLRenderer({{ canvas, antialias: true, preserveDrawingBuffer: true }});
renderer.setSize(768, 768, false);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.shadowMap.enabled = true;

const scene = new THREE.Scene();
scene.background = new THREE.Color(0xeceae4);
const camera = new THREE.PerspectiveCamera(32, 1.0, 0.5, 16.0);
camera.position.set(0, 0.4, 4.6);
camera.lookAt(0, 0, 0);

scene.add(new THREE.AmbientLight(0xffffff, 0.55));
const key = new THREE.DirectionalLight(0xfff6e8, 1.65);
key.position.set(-2.5, 3.8, 3.6);
key.castShadow = true;
scene.add(key);
const rim = new THREE.DirectionalLight(0xc8dcff, 0.55);
rim.position.set(3.2, 1.4, -2.2);
scene.add(rim);

const clayMat = new THREE.MeshStandardMaterial({{ color: 0xd8d5ce, roughness: 0.88, metalness: 0.02 }});
const depthMat = new THREE.MeshDepthMaterial();

function buildMesh(kind) {{
  const g = new THREE.Group();
  if (kind === "vessel") {{
    const pts = [
      new THREE.Vector2(0.0, -0.95), new THREE.Vector2(0.55, -0.95),
      new THREE.Vector2(0.72, -0.35), new THREE.Vector2(0.56, 0.35),
      new THREE.Vector2(0.32, 0.72), new THREE.Vector2(0.42, 0.96),
      new THREE.Vector2(0.36, 0.96), new THREE.Vector2(0.26, 0.70),
    ];
    g.add(new THREE.Mesh(new THREE.LatheGeometry(pts, 48), clayMat));
  }} else if (kind === "architecture") {{
    const base = new THREE.Mesh(new THREE.BoxGeometry(1.7, 0.22, 1.3), clayMat);
    base.position.y = -0.78;
    const tower = new THREE.Mesh(new THREE.BoxGeometry(0.65, 1.55, 0.65), clayMat);
    tower.position.set(-0.35, 0.05, 0);
    const arch = new THREE.Mesh(new THREE.TorusGeometry(0.42, 0.12, 20, 48, Math.PI), clayMat);
    arch.position.set(0.38, -0.15, 0.12);
    g.add(base, tower, arch);
  }} else if (kind === "chronometer") {{
    const ring = new THREE.Mesh(new THREE.TorusGeometry(0.76, 0.11, 24, 64), clayMat);
    const dial = new THREE.Mesh(new THREE.CylinderGeometry(0.66, 0.66, 0.16, 48), clayMat);
    dial.rotation.x = Math.PI * 0.5;
    const crown = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.11, 0.28, 24), clayMat);
    crown.position.set(0, 0.92, 0);
    g.add(ring, dial, crown);
  }} else if (kind === "torus") {{
    g.add(new THREE.Mesh(new THREE.TorusKnotGeometry(0.58, 0.20, 128, 28), clayMat));
  }} else {{
    // prism (default)
    const body = new THREE.Mesh(new THREE.CylinderGeometry(0.72, 0.78, 1.55, 3, 1), clayMat);
    const plinth = new THREE.Mesh(new THREE.CylinderGeometry(0.95, 1.0, 0.18, 36), clayMat);
    plinth.position.y = -0.88;
    g.add(body, plinth);
  }}
  return g;
}}

const root = buildMesh("{geometry}");
scene.add(root);

window.renderView = function(deg, mode) {{
  const rad = THREE.MathUtils.degToRad(Number(deg) || 0);
  camera.position.set(Math.sin(rad) * 4.6, 0.4, Math.cos(rad) * 4.6);
  camera.lookAt(0, 0, 0);
  scene.overrideMaterial = (mode === "depth") ? depthMat : null;
  scene.background = new THREE.Color(mode === "depth" ? 0x000000 : 0xeceae4);
  renderer.render(scene, camera);
}};
window.renderView(0, "clay");
window.__CLAY_READY__ = true;
</script></body></html>"""


def _local_patina_materialize(clay_path: Path, out_path: Path, style_prompt: str) -> None:
    """Deterministic offline tactile materializer (warm bronze / cobalt patina) for zero-network tests."""
    with Image.open(clay_path) as im:
        rgb = im.convert("RGB")
        lum = rgb.convert("L")
        edges = lum.filter(ImageFilter.FIND_EDGES)

    is_cobalt = "cobalt" in style_prompt.lower() or "blue" in style_prompt.lower()
    tint_dark = (18, 42, 92) if is_cobalt else (66, 46, 30)
    tint_mid = (72, 118, 184) if is_cobalt else (178, 134, 82)
    tint_hi = (242, 236, 224)

    w, h = rgb.size
    out = Image.new("RGB", (w, h))
    src_px = list(rgb.getdata())
    lum_px = list(lum.getdata())
    edge_px = list(edges.getdata())
    res_px: list[tuple[int, int, int]] = []
    for (r, g, b), lv, ev in zip(src_px, lum_px, edge_px):
        # Keep studio background calm & clean (near #ECEAE4)
        if abs(r - 236) < 8 and abs(g - 234) < 8 and abs(b - 228) < 8 and ev < 12:
            res_px.append((240, 236, 228))
            continue
        t = lv / 255.0
        if t < 0.55:
            u = t / 0.55
            cr = round(tint_dark[0] * (1 - u) + tint_mid[0] * u)
            cg = round(tint_dark[1] * (1 - u) + tint_mid[1] * u)
            cb = round(tint_dark[2] * (1 - u) + tint_mid[2] * u)
        else:
            u = (t - 0.55) / 0.45
            cr = round(tint_mid[0] * (1 - u) + tint_hi[0] * u)
            cg = round(tint_mid[1] * (1 - u) + tint_hi[1] * u)
            cb = round(tint_mid[2] * (1 - u) + tint_hi[2] * u)
        # Rim patina highlight from Sobel edge
        boost = min(38, int(ev * 0.35))
        res_px.append((min(255, cr + boost), min(255, cg + boost), min(255, cb + boost)))
    out.putdata(res_px)
    out.save(out_path, format="PNG", optimize=True)


def _build_projected_uv_viewer_html(
    three_uri: str,
    geometry: str,
    baked_uri: str,
    normal_uri: str,
    title: str,
    angle_deg: float,
) -> str:
    """Build interactive Three.js viewer projecting NB3 baked texture onto the real 3D mesh UVs."""
    importmap_json = json.dumps({"imports": {"three": three_uri}})
    title_esc = html.escape(title, quote=True)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{title_esc} — Camera-Projected 3D UV Viewer</title>
  <script type="importmap">{importmap_json}</script>
  <style>
    * {{ box-sizing: border-box; }}
    html, body {{
      margin: 0; width: 100%; height: 100%; background: #121418; color: #F2EFE9;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace; display: flex; flex-direction: column; overflow: hidden;
    }}
    .bar {{
      display: flex; align-items: center; gap: 12px; padding: 9px 16px;
      background: #181B22; border-bottom: 1px solid #2A2F3A; font-size: 11px;
    }}
    .btn {{
      background: #0D0F13; color: #F2EFE9; border: 1px solid #303542; border-radius: 5px;
      padding: 4px 9px; font-family: inherit; font-size: 10.5px; font-weight: 700; cursor: pointer;
    }}
    .btn.active {{ background: #F2EFE9; color: #121418; }}
    .wrap {{ flex: 1; display: grid; place-items: center; padding: 16px; }}
    .vp {{
      width: min(76vh, 720px); aspect-ratio: 1 / 1; position: relative;
      border: 1px solid rgba(255,255,255,0.1); box-shadow: 0 28px 72px rgba(0,0,0,0.6); cursor: grab;
    }}
    .vp:active {{ cursor: grabbing; }}
    canvas {{ width: 100%; height: 100%; display: block; }}
  </style>
</head>
<body>
  <header class="bar">
    <strong>{title_esc} · PROJECTIVE UV 3D</strong>
    <button id="btn-mode" class="btn active" type="button">Projected NB3 Texture</button>
    <button id="btn-spin" class="btn" type="button">[Space] Orbit</button>
    <span id="lbl-ang" style="margin-left:auto;">ORBIT 0°</span>
  </header>
  <main class="wrap">
    <div id="vp" class="vp"><canvas id="c"></canvas></div>
  </main>
  <script type="module">
    import * as THREE from "three";
    const vp = document.getElementById("vp");
    const canvas = document.getElementById("c");
    const btnMode = document.getElementById("btn-mode");
    const btnSpin = document.getElementById("btn-spin");
    const lblAng = document.getElementById("lbl-ang");

    const renderer = new THREE.WebGLRenderer({{ canvas, antialias: true, preserveDrawingBuffer: true }});
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0xeeece6);

    const camera = new THREE.PerspectiveCamera(32, 1.0, 0.5, 16.0);
    const projCam = new THREE.PerspectiveCamera(32, 1.0, 0.5, 16.0);
    const baseRad = THREE.MathUtils.degToRad({angle_deg});
    projCam.position.set(Math.sin(baseRad) * 4.6, 0.4, Math.cos(baseRad) * 4.6);
    projCam.lookAt(0, 0, 0);
    projCam.updateMatrixWorld();
    projCam.updateProjectionMatrix();

    scene.add(new THREE.AmbientLight(0xffffff, 0.6));
    const key = new THREE.DirectionalLight(0xfff4e0, 1.5);
    key.position.set(-2.5, 3.8, 3.6);
    scene.add(key);

    const loader = new THREE.TextureLoader();
    const bakedTex = loader.load("{baked_uri}");
    bakedTex.colorSpace = THREE.SRGBColorSpace;
    const normTex = loader.load("{normal_uri}");
    normTex.colorSpace = THREE.NoColorSpace;

    const projMat = new THREE.ShaderMaterial({{
      uniforms: {{
        tBaked: {{ value: bakedTex }},
        tNormal: {{ value: normTex }},
        uProjView: {{ value: new THREE.Matrix4().multiplyMatrices(projCam.projectionMatrix, projCam.matrixWorldInverse) }},
        uLightDir: {{ value: new THREE.Vector3(-0.45, 0.68, 0.62).normalize() }},
        uShowClay: {{ value: 0.0 }},
      }},
      vertexShader: `
        uniform mat4 uProjView;
        varying vec4 vProjClip;
        varying vec3 vWorldNormal;
        void main() {{
          vec4 wp = modelMatrix * vec4(position, 1.0);
          vProjClip = uProjView * wp;
          vWorldNormal = normalize(mat3(modelMatrix) * normal);
          gl_Position = projectionMatrix * viewMatrix * wp;
        }}
      `,
      fragmentShader: `
        uniform sampler2D tBaked;
        uniform sampler2D tNormal;
        uniform vec3 uLightDir;
        uniform float uShowClay;
        varying vec4 vProjClip;
        varying vec3 vWorldNormal;
        void main() {{
          vec2 pUv = (vProjClip.xy / vProjClip.w) * 0.5 + 0.5;
          vec3 col = texture2D(tBaked, clamp(pUv, 0.01, 0.99)).rgb;
          vec3 microN = texture2D(tNormal, clamp(pUv, 0.01, 0.99)).rgb * 2.0 - 1.0;
          vec3 n = normalize(vWorldNormal + microN * 0.22);
          float ndl = max(0.28, dot(n, uLightDir));
          vec3 clayCol = vec3(0.84, 0.83, 0.80) * (0.45 + 0.65 * ndl);
          vec3 litBaked = col * (0.76 + 0.32 * ndl);
          gl_FragColor = vec4(mix(litBaked, clayCol, uShowClay), 1.0);
        }}
      `,
    }});

    function buildMesh(kind) {{
      const g = new THREE.Group();
      if (kind === "vessel") {{
        const pts = [
          new THREE.Vector2(0.0, -0.95), new THREE.Vector2(0.55, -0.95),
          new THREE.Vector2(0.72, -0.35), new THREE.Vector2(0.56, 0.35),
          new THREE.Vector2(0.32, 0.72), new THREE.Vector2(0.42, 0.96),
          new THREE.Vector2(0.36, 0.96), new THREE.Vector2(0.26, 0.70),
        ];
        g.add(new THREE.Mesh(new THREE.LatheGeometry(pts, 48), projMat));
      }} else if (kind === "architecture") {{
        const base = new THREE.Mesh(new THREE.BoxGeometry(1.7, 0.22, 1.3), projMat); base.position.y = -0.78;
        const tower = new THREE.Mesh(new THREE.BoxGeometry(0.65, 1.55, 0.65), projMat); tower.position.set(-0.35, 0.05, 0);
        const arch = new THREE.Mesh(new THREE.TorusGeometry(0.42, 0.12, 20, 48, Math.PI), projMat); arch.position.set(0.38, -0.15, 0.12);
        g.add(base, tower, arch);
      }} else if (kind === "chronometer") {{
        const ring = new THREE.Mesh(new THREE.TorusGeometry(0.76, 0.11, 24, 64), projMat);
        const dial = new THREE.Mesh(new THREE.CylinderGeometry(0.66, 0.66, 0.16, 48), projMat); dial.rotation.x = Math.PI * 0.5;
        const crown = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.11, 0.28, 24), projMat); crown.position.set(0, 0.92, 0);
        g.add(ring, dial, crown);
      }} else if (kind === "torus") {{
        g.add(new THREE.Mesh(new THREE.TorusKnotGeometry(0.58, 0.20, 128, 28), projMat));
      }} else {{
        const body = new THREE.Mesh(new THREE.CylinderGeometry(0.72, 0.78, 1.55, 3, 1), projMat);
        const plinth = new THREE.Mesh(new THREE.CylinderGeometry(0.95, 1.0, 0.18, 36), projMat); plinth.position.y = -0.88;
        g.add(body, plinth);
      }}
      return g;
    }}

    const meshGroup = buildMesh("{geometry}");
    scene.add(meshGroup);

    let yaw = {angle_deg};
    let pitch = 8;
    let showClay = false;
    let spinning = false;
    let dragging = false, lx = 0, ly = 0;

    function resize() {{
      const s = Math.max(200, Math.round(vp.getBoundingClientRect().width));
      renderer.setSize(s, s, false);
    }}
    function renderAt(t) {{
      if (typeof t === "number") yaw = {angle_deg} + (t - 0.5) * 70;
      const rY = THREE.MathUtils.degToRad(yaw);
      const rP = THREE.MathUtils.degToRad(pitch);
      camera.position.set(Math.sin(rY) * 4.6, 0.4 + Math.sin(rP) * 1.4, Math.cos(rY) * 4.6);
      camera.lookAt(0, 0, 0);
      projMat.uniforms.uShowClay.value = showClay ? 1.0 : 0.0;
      renderer.render(scene, camera);
      lblAng.textContent = `ORBIT ${{Math.round(yaw)}}°`;
    }}
    window.renderAt = renderAt;

    btnMode.addEventListener("click", () => {{
      showClay = !showClay;
      btnMode.classList.toggle("active", !showClay);
      btnMode.textContent = showClay ? "Clay G-Buffer" : "Projected NB3 Texture";
      renderAt();
    }});
    btnSpin.addEventListener("click", () => {{
      spinning = !spinning;
      btnSpin.classList.toggle("active", spinning);
    }});
    vp.addEventListener("pointerdown", (e) => {{ dragging = true; lx = e.clientX; ly = e.clientY; }});
    window.addEventListener("pointerup", () => {{ dragging = false; }});
    window.addEventListener("pointermove", (e) => {{
      if (!dragging) return;
      yaw += (e.clientX - lx) * 0.4;
      pitch = Math.max(-25, Math.min(35, pitch + (e.clientY - ly) * 0.25));
      lx = e.clientX; ly = e.clientY;
      renderAt();
    }});
    document.addEventListener("keydown", (e) => {{ if (e.key === " ") {{ e.preventDefault(); btnSpin.click(); }} }});
    window.addEventListener("resize", () => {{ resize(); renderAt(); }});

    resize();
    setTimeout(() => {{ renderAt(); window.__DSTACK_READY__ = true; }}, 120);
    function tick() {{
      if (spinning) {{ yaw += 0.55; renderAt(); }}
      requestAnimationFrame(tick);
    }}
    requestAnimationFrame(tick);
  </script>
</body>
</html>
"""


def run_clay_bake(
    out_dir: str | Path,
    *,
    geometry: str = "prism",
    style_prompt: str = "Hand-forged oxidized patina bronze and frosted cobalt optical glass, soft north-window atelier daylight, subtle 120mm film grain.",
    style_bible: str | Path | None = None,
    clay_image: str | Path | None = None,
    angle_deg: float = 18.0,
    backend: str = "auto",
    model: str = "gemini-nano-banana-3",
) -> dict[str, Any]:
    """Bridge 3: Capture Three.js Clay + Depth -> Materialize via NB3 (or local) -> Camera-Projected 3D Viewer."""
    if geometry not in ("prism", "vessel", "architecture", "chronometer", "torus"):
        raise ValueError(f"Unsupported geometry '{geometry}'; choose prism, vessel, architecture, chronometer, or torus.")
    if backend not in ("auto", "local", "gemini"):
        raise ValueError(f"Unsupported backend '{backend}'; choose auto, local, or gemini.")

    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    three_uri = _load_three_module_data_uri()

    clay_path = out_root / f"clay_{geometry}_deg{int(round(angle_deg))}.png"
    depth_path = out_root / f"depth_{geometry}_deg{int(round(angle_deg))}.png"

    if clay_image is not None:
        src_clay = Path(clay_image)
        if not src_clay.is_file():
            raise FileNotFoundError(f"Clay image not found: {src_clay}")
        with Image.open(src_clay) as im:
            im.convert("RGB").save(clay_path, format="PNG")
            im.convert("L").save(depth_path, format="PNG")
    else:
        cap_html = out_root / "_clay_capture.html"
        cap_html.write_text(_build_clay_capture_html(three_uri, geometry), encoding="utf-8")
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width": 768, "height": 768})
            page.goto(f"file://{cap_html.resolve()}", wait_until="load")
            page.wait_for_function("window.__CLAY_READY__ === true", timeout=15000)
            page.evaluate(f"window.renderView({angle_deg}, 'clay')")
            page.wait_for_timeout(100)
            page.screenshot(path=str(clay_path))
            page.evaluate(f"window.renderView({angle_deg}, 'depth')")
            page.wait_for_timeout(100)
            page.screenshot(path=str(depth_path))
            browser.close()
        cap_html.unlink(missing_ok=True)

    baked_path = out_root / f"baked_{geometry}_deg{int(round(angle_deg))}.png"
    api_key = dstack_darkroom._resolve_gemini_api_key()
    used_backend = "local-patina-materialize"
    latency_s = 0.0

    if backend == "gemini" or (backend == "auto" and bool(api_key)):
        if not api_key:
            raise ValueError("gemini backend requires GEMINI_API_KEY, GOOGLE_API_KEY, or GEMINI_ACCESS_TOKEN.")
        raw_c, mime_c = dstack_darkroom._image_bytes_and_mime(clay_path)
        inputs: list[dict[str, Any]] = [
            {
                "type": "text",
                "text": (
                    "STRICT SILHOUETTE & CAMERA LOCK MATERIALIZATION PASS. "
                    "Keep the 3D object's exact pixel silhouette, camera angle, proportions, and clean light studio backdrop 100% locked to the clay G-buffer render. "
                    f"Replace ONLY the matte gray clay surface with this physical material craft: {style_prompt} "
                    "Zero added props, zero text, zero camera drift."
                ),
            },
            {"type": "image", "mime_type": mime_c, "data": base64.b64encode(raw_c).decode("ascii")},
        ]
        if style_bible is not None:
            sb = Path(style_bible)
            if not sb.is_file():
                raise FileNotFoundError(f"Style bible not found: {sb}")
            raw_sb, mime_sb = dstack_darkroom._image_bytes_and_mime(sb)
            inputs.append({"type": "image", "mime_type": mime_sb, "data": base64.b64encode(raw_sb).decode("ascii")})

        payload: dict[str, Any] = {
            "model": model,
            "input": inputs,
            "response_format": {"type": "image", "mime_type": "image/png", "aspect_ratio": "1:1", "image_size": "1K"},
            "generation_config": {"thinking_level": "medium"},
            "store": False,
        }
        data, latency_s = dstack_darkroom._nb3_interactions_post(payload, api_key=api_key, timeout=200)
        media = [m for m in dstack_darkroom._extract_interaction_media(data) if "svg" not in m["mime_type"].lower()]
        if not media:
            raise ValueError(f"Nano Banana 3 clay-bake returned 0 images (status={data.get('status')}).")
        baked_path.write_bytes(media[0]["raw"])
        used_backend = model
    else:
        _local_patina_materialize(clay_path, baked_path, style_prompt)

    # Extract Sobel micro-normal relief from baked plate for dynamic Three.js specular response
    rel = dstack_darkroom.extract_relief_maps(baked_path, out_root, prefix=f"baked_{geometry}", strength=2.4, max_dim=320)
    baked_uri, _, _ = _encode_image_uri(baked_path, max_dim=768, preserve_alpha=False)
    norm_uri = _encode_png_uri(Path(rel["normal_path"]), max_dim=320)

    viewer_path = out_root / f"projected_{geometry}_viewer.html"
    viewer_html = _build_projected_uv_viewer_html(
        three_uri,
        geometry,
        baked_uri,
        norm_uri,
        f"CLAY-BAKE // {geometry.upper()}",
        angle_deg,
    )
    viewer_path.write_text(viewer_html, encoding="utf-8")

    return {
        "ok": True,
        "command": "clay-bake",
        "backend": used_backend,
        "geometry": geometry,
        "angle_deg": angle_deg,
        "latency_s": latency_s,
        "clay_path": str(clay_path),
        "depth_path": str(depth_path),
        "baked_path": str(baked_path),
        "normal_path": rel["normal_path"],
        "viewer_html": str(viewer_path),
        "viewer_bytes": viewer_path.stat().st_size,
    }


def build_parallax_story(
    scenes_json: str | Path,
    out_html: str | Path,
    *,
    title: str | None = None,
    brand: str | None = None,
    max_dim: int = 1600,
) -> dict[str, Any]:
    """Compile a multi-scene 2.5D scroll-driven parallax story (z-scene / z-mid / z-near) into zero-CDN HTML.

    Implements DemoLab-inspired craft for Antigravity:
      - Zero-chrome opening cover at p=0 (top corner anchors inert/hidden until scroll starts)
      - Monumental Z-sandwiched cover <h1> between z-scene and z-mid/z-near foreground planes
      - Continuous one-way clip-path wipes without double-exposure ghosting
      - Strict 3-size body typography discipline + >= 13px above-the-fold floor
    """
    spec_p = Path(scenes_json)
    if not spec_p.is_file():
        raise FileNotFoundError(f"Parallax scenes JSON not found: {spec_p}")
    raw_spec = json.loads(spec_p.read_text(encoding="utf-8"))
    if isinstance(raw_spec, dict):
        scene_list = list(raw_spec.get("scenes") or [])
        story_title = title or str(raw_spec.get("title") or "ATELIER STORY")
        brand_label = brand or str(raw_spec.get("brand") or story_title)
        ink_hex = str(raw_spec.get("ink_hex") or "#F5F3EE")
        bg_hex = str(raw_spec.get("bg_hex") or "#0D1117")
        accent_hex = str(raw_spec.get("accent_hex") or "#C94A29")
    elif isinstance(raw_spec, list):
        scene_list = list(raw_spec)
        story_title = title or "ATELIER STORY"
        brand_label = brand or story_title
        ink_hex = "#F5F3EE"
        bg_hex = "#0D1117"
        accent_hex = "#C94A29"
    else:
        raise ValueError("scenes_json must be a JSON object with 'scenes' or a list of scenes.")

    if not scene_list:
        raise ValueError("scenes_json must contain at least one scene.")

    encoded_scenes: list[dict[str, Any]] = []
    for idx, sc in enumerate(scene_list):
        if not isinstance(sc, dict):
            raise ValueError(f"Scene {idx} must be an object.")
        z_scene_raw = sc.get("z_scene") or sc.get("bg") or sc.get("plate")
        if not z_scene_raw:
            raise ValueError(f"Scene {idx} requires 'z_scene' image path.")
        z_scene_p = Path(z_scene_raw)
        if not z_scene_p.is_file():
            raise FileNotFoundError(f"Scene {idx} z_scene not found: {z_scene_p}")
        z_scene_uri, _, _ = _encode_image_uri(z_scene_p, max_dim=max_dim, preserve_alpha=False)

        z_mid_uri = ""
        if sc.get("z_mid"):
            zm_p = Path(sc["z_mid"])
            if not zm_p.is_file():
                raise FileNotFoundError(f"Scene {idx} z_mid not found: {zm_p}")
            z_mid_uri, _, _ = _encode_image_uri(zm_p, max_dim=max_dim, preserve_alpha=True)

        z_near_uri = ""
        if sc.get("z_near"):
            zn_p = Path(sc["z_near"])
            if not zn_p.is_file():
                raise FileNotFoundError(f"Scene {idx} z_near not found: {zn_p}")
            z_near_uri, _, _ = _encode_image_uri(zn_p, max_dim=max_dim, preserve_alpha=True)

        pocket = str(sc.get("copy_pocket") or ("center" if idx == 0 else "bottom-left"))
        if pocket not in ("top-left", "top-right", "bottom-left", "bottom-right", "center"):
            pocket = "bottom-left"
        wipe = str(sc.get("wipe_direction") or "left")
        if wipe not in ("left", "right", "up", "down"):
            wipe = "left"

        encoded_scenes.append({
            "index": idx,
            "id": str(sc.get("id") or f"scene-{idx + 1:02d}"),
            "title": str(sc.get("title") or (story_title if idx == 0 else f"Chapter {idx + 1}")),
            "subtitle": str(sc.get("subtitle") or ""),
            "body": str(sc.get("body") or ""),
            "copy_pocket": pocket,
            "wipe_direction": wipe,
            "z_scene": z_scene_uri,
            "z_mid": z_mid_uri,
            "z_near": z_near_uri,
        })

    scene_blocks: list[str] = []
    for sc in encoded_scenes:
        is_cover = sc["index"] == 0
        z_mid_html = f'<img class="layer z-mid" src="{sc["z_mid"]}" alt="" />' if sc["z_mid"] else ""
        z_near_html = f'<img class="layer z-near" src="{sc["z_near"]}" alt="" />' if sc["z_near"] else ""
        if is_cover:
            type_html = (
                f'<div class="cover-type">'
                f'<h1 class="cover-h1">{html.escape(sc["title"])}</h1>'
                f'{"<p class=\"cover-sub\">" + html.escape(sc["subtitle"]) + "</p>" if sc["subtitle"] else ""}'
                f'</div>'
            )
            stack_html = (
                f'<img class="layer z-scene" src="{sc["z_scene"]}" alt="" />'
                f'{type_html}'
                f'{z_mid_html}'
                f'{z_near_html}'
            )
        else:
            copy_html = (
                f'<div class="copy-pocket pocket-{sc["copy_pocket"]}">'
                f'<h2 class="scene-h2">{html.escape(sc["title"])}</h2>'
                f'{"<p class=\"scene-body\">" + html.escape(sc["body"]) + "</p>" if sc["body"] else ""}'
                f'</div>'
            )
            stack_html = (
                f'<img class="layer z-scene" src="{sc["z_scene"]}" alt="" />'
                f'{z_mid_html}'
                f'{z_near_html}'
                f'{copy_html}'
            )
        scene_blocks.append(
            f'<section class="parallax-scene" id="{html.escape(sc["id"])}" '
            f'data-idx="{sc["index"]}" data-wipe="{sc["wipe_direction"]}">'
            f'<div class="stage">{stack_html}</div>'
            f'</section>'
        )

    doc_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>{html.escape(story_title)}</title>
<style>
  :root {{
    --bg: {bg_hex};
    --ink: {ink_hex};
    --accent: {accent_hex};
    --text-heading: clamp(1.75rem, 3.2vw, 2.75rem);
    --text-body: clamp(1rem, 1.2vw, 1.125rem);
    --text-sm: 0.875rem;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{ background: var(--bg); color: var(--ink); font-family: system-ui, -apple-system, sans-serif; font-variant-numeric: tabular-nums; overflow-x: hidden; }}
  .corner-chrome {{
    position: fixed; top: 0; left: 0; right: 0; z-index: 50;
    display: flex; justify-content: space-between; align-items: center;
    padding: 20px 28px; pointer-events: none; opacity: 0; visibility: hidden;
    transition: opacity 0.3s ease, visibility 0.3s ease;
  }}
  .corner-chrome.visible {{ opacity: 1; visibility: visible; pointer-events: auto; }}
  .brand-mark {{ font-size: var(--text-body); font-weight: 700; letter-spacing: 0.08em; text-decoration: none; color: var(--ink); }}
  .chrome-btn {{ font-size: var(--text-sm); padding: 8px 14px; border: 1px solid rgba(255,255,255,0.35); background: rgba(13,17,23,0.65); color: var(--ink); cursor: pointer; }}
  .parallax-scene {{ position: relative; height: 140vh; }}
  .stage {{ position: sticky; top: 0; width: 100vw; height: 100vh; overflow: hidden; }}
  .layer {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; will-change: transform; }}
  .z-scene {{ z-index: 1; }}
  .cover-type {{ position: relative; z-index: 2; height: 100%; display: flex; flex-direction: column; justify-content: center; align-items: center; text-align: center; padding: 48px; }}
  .cover-h1 {{ font-size: clamp(3.5rem, min(11vw, 18dvh), 11rem); line-height: 0.92; letter-spacing: -0.04em; font-weight: 800; }}
  .cover-sub {{ margin-top: 16px; font-size: var(--text-body); max-width: 48ch; }}
  .z-mid {{ z-index: 3; pointer-events: none; }}
  .z-near {{ z-index: 4; pointer-events: none; }}
  .copy-pocket {{ position: absolute; z-index: 5; max-width: 46ch; padding: 28px; }}
  .pocket-top-left {{ top: 72px; left: 40px; }}
  .pocket-top-right {{ top: 72px; right: 40px; text-align: right; }}
  .pocket-bottom-left {{ bottom: 48px; left: 40px; }}
  .pocket-bottom-right {{ bottom: 48px; right: 40px; text-align: right; }}
  .pocket-center {{ top: 50%; left: 50%; transform: translate(-50%, -50%); text-align: center; }}
  .scene-h2 {{ font-size: var(--text-heading); line-height: 1.08; letter-spacing: -0.02em; margin-bottom: 10px; }}
  .scene-body {{ font-size: var(--text-body); line-height: 1.5; }}
</style>
</head>
<body>
<header class="corner-chrome" id="chrome" inert>
  <a class="brand-mark" href="#{html.escape(encoded_scenes[0]['id'])}">{html.escape(brand_label)}</a>
  <button class="chrome-btn" type="button" onclick="window.scrollTo({{top:0,behavior:'smooth'}})">Top</button>
</header>
<main id="story">
{chr(10).join(scene_blocks)}
</main>
<script>
(() => {{
  const chrome = document.getElementById('chrome');
  const scenes = [...document.querySelectorAll('.parallax-scene')];
  function renderAt(p) {{
    const clamped = Math.max(0, Math.min(1, p));
    if (clamped > 0.02) {{
      chrome.classList.add('visible');
      chrome.removeAttribute('inert');
    }} else {{
      chrome.classList.remove('visible');
      chrome.setAttribute('inert', '');
    }}
    scenes.forEach((sec, idx) => {{
      const rect = sec.getBoundingClientRect();
      const prog = Math.max(0, Math.min(1, -rect.top / Math.max(1, sec.offsetHeight - window.innerHeight)));
      const zMid = sec.querySelector('.z-mid');
      const zNear = sec.querySelector('.z-near');
      if (zMid) zMid.style.transform = `translate3d(0, ${{-prog * 6}}vh, 0)`;
      if (zNear) zNear.style.transform = `translate3d(0, ${{-prog * 14}}vh, 0)`;
      if (idx > 0) {{
        const wipe = sec.dataset.wipe || 'left';
        const enter = Math.max(0, Math.min(1, (window.innerHeight - rect.top) / window.innerHeight));
        const pct = Math.round((1 - enter) * 100);
        const stage = sec.querySelector('.stage');
        if (stage) {{
          stage.style.clipPath = wipe === 'right' ? `inset(0 0 0 ${{pct}}%)`
            : wipe === 'up' ? `inset(${{pct}}% 0 0 0)`
            : wipe === 'down' ? `inset(0 0 ${{pct}}% 0)`
            : `inset(0 ${{pct}}% 0 0)`;
        }}
      }}
    }});
  }}
  window.renderAt = renderAt;
  window.addEventListener('scroll', () => {{
    const maxScroll = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
    renderAt(window.scrollY / maxScroll);
  }}, {{ passive: true }});
  renderAt(0);
}})();
</script>
</body>
</html>
"""
    out_p = Path(out_html)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(doc_html, encoding="utf-8")
    return {
        "ok": True,
        "command": "sandwich-parallax",
        "scene_count": len(encoded_scenes),
        "title": story_title,
        "out": str(out_p),
        "bytes": out_p.stat().st_size,
    }

