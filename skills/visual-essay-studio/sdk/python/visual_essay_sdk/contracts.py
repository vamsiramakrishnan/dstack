"""Architectural contracts, palettes, layouts, static verifier, and project scaffolding."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from typing import Any

from . import SIBLING_VISUAL_ESSAY, SKILL_ROOT, StudioError

PALETTES: dict[str, dict[str, str]] = {
    "swiss-paper": {
        "ground": "#f6f2ea",
        "surface": "#ede7db",
        "ink": "#161513",
        "muted": "#5d5850",
        "accent": "#c84b31",
        "serif": "'Newsreader', Georgia, serif",
        "sans": "'Inter', system-ui, -apple-system, sans-serif",
        "mono": "'JetBrains Mono', ui-monospace, monospace",
        "fonts_url": "https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500&family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,600;1,6..72,400&display=swap",
    },
    "obsidian-atlas": {
        "ground": "#0c0f14",
        "surface": "#151a23",
        "ink": "#f2efe9",
        "muted": "#949cab",
        "accent": "#e8a848",
        "serif": "'Instrument Serif', Georgia, serif",
        "sans": "'Inter', system-ui, -apple-system, sans-serif",
        "mono": "'JetBrains Mono', ui-monospace, monospace",
        "fonts_url": "https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500&display=swap",
    },
    "botanical-cream": {
        "ground": "#f4f3ec",
        "surface": "#e8e6da",
        "ink": "#1c261f",
        "muted": "#56635a",
        "accent": "#2d6a4f",
        "serif": "'Cormorant Garamond', Georgia, serif",
        "sans": "'Plus Jakarta Sans', system-ui, -apple-system, sans-serif",
        "mono": "'IBM Plex Mono', ui-monospace, monospace",
        "fonts_url": "https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,500;0,700;1,500&family=IBM+Plex+Mono:wght@400;500&family=Plus+Jakarta+Sans:wght@400;500;600&display=swap",
    },
    "blueprint-cobalt": {
        "ground": "#0B41C2",
        "surface": "#144ED4",
        "ink": "#F4EFE8",
        "muted": "#C9D6F2",
        "accent": "#FC4109",
        "serif": "'Instrument Serif', Georgia, serif",
        "sans": "'Bricolage Grotesque', system-ui, -apple-system, sans-serif",
        "mono": "'Cutive Mono', ui-monospace, monospace",
        "fonts_url": "https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:wght@400;500;600&family=Cutive+Mono&family=Instrument+Serif:ital@0;1&display=swap",
    },
    "terracotta-folio": {
        "ground": "#faf6f1",
        "surface": "#f0e7dc",
        "ink": "#241914",
        "muted": "#705d52",
        "accent": "#b84a27",
        "serif": "'Playfair Display', Georgia, serif",
        "sans": "'Source Sans 3', system-ui, -apple-system, sans-serif",
        "mono": "'IBM Plex Mono', ui-monospace, monospace",
        "fonts_url": "https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=Playfair+Display:ital,wght@0,500;0,700;1,500&family=Source+Sans+3:wght@400;500;600&display=swap",
    },
    "heliotrope-sage": {
        "ground": "#213A2C",
        "surface": "#2A4837",
        "ink": "#EEF2E6",
        "muted": "#B7C6B9",
        "accent": "#DCFA68",
        "serif": "'Instrument Serif', Georgia, serif",
        "sans": "'Plus Jakarta Sans', system-ui, -apple-system, sans-serif",
        "mono": "'JetBrains Mono', ui-monospace, monospace",
        "fonts_url": "https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&family=JetBrains+Mono:wght@400;500&family=Plus+Jakarta+Sans:wght@400;500;600&display=swap",
    },
    "warm-paper-diptych": {
        "ground": "#F1E0CC",
        "surface": "#E6D2B9",
        "ink": "#5C493A",
        "muted": "#826C5B",
        "accent": "#B85136",
        "serif": "'Cormorant Garamond', Georgia, serif",
        "sans": "'Inter', system-ui, -apple-system, sans-serif",
        "mono": "'IBM Plex Mono', ui-monospace, monospace",
        "fonts_url": "https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,500;0,700;1,500&family=IBM+Plex+Mono:wght@400;500&family=Inter:wght@400;500;600&display=swap",
    },
}

LAYOUT_CSS: dict[str, str] = {
    "editorial-spread": ".essay-shell { display: grid; grid-template-columns: minmax(0, 5fr) minmax(0, 7fr); gap: clamp(2rem, 5vw, 5rem); max-width: 1380px; margin: 0 auto; padding: 6rem clamp(1.25rem, 4vw, 4rem); }",
    "split-stage": ".essay-shell { display: grid; grid-template-columns: minmax(280px, 38%) minmax(0, 62%); gap: 0; min-height: 100vh; } .stage-plane { position: sticky; top: 0; height: 100vh; } .editorial-plane { padding: 5.5rem clamp(1.5rem, 3.5vw, 3.5rem); }",
    "swiss-marginalia": ".essay-shell { display: grid; grid-template-columns: minmax(160px, 20%) minmax(0, 54%) minmax(180px, 26%); gap: clamp(1.5rem, 3vw, 3rem); max-width: 1440px; margin: 0 auto; padding: 5.5rem 2rem; }",
    "optical-world": ".stage-plane { position: fixed; inset: 0; z-index: 1; } .editorial-plane { position: relative; z-index: 10; max-width: 44ch; margin-left: clamp(1.5rem, 6vw, 5rem); padding: 14vh 0 24vh; }",
    "bento-microlab": ".essay-shell { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 1px; background: color-mix(in srgb, var(--ink) 14%, transparent); max-width: 1400px; margin: 5rem auto; border: 1px solid color-mix(in srgb, var(--ink) 14%, transparent); } .stage-plane { grid-column: span 2; min-height: 62vh; background: var(--ground); } .editorial-plane { grid-column: span 2; background: var(--ground); padding: clamp(1.5rem, 3vw, 3rem); }",
    "kinetic-manifesto": ".stage-plane { position: fixed; inset: 0; z-index: 1; pointer-events: none; } .editorial-plane { position: relative; z-index: 10; max-width: 1200px; margin: 0 auto; padding: 18vh clamp(1.25rem, 5vw, 5rem); }",
    "papercraft-diorama": ".essay-shell { display: grid; grid-template-columns: minmax(0, 42%) minmax(0, 58%); gap: 2rem; align-items: start; max-width: 1420px; margin: 0 auto; padding: 5rem clamp(1.25rem, 4vw, 3.5rem); } .stage-plane { position: sticky; top: 4.5rem; height: 78vh; border-radius: 4px; }",
    "panoramic-frieze": ".stage-plane { position: sticky; top: 0; height: 100vh; overflow: hidden; } .editorial-plane { position: relative; z-index: 10; max-width: 42ch; margin: -32vh 0 18vh clamp(1.5rem, 7vw, 6rem); }",
    "diptych-distillation": ".essay-shell { display: grid; grid-template-columns: minmax(0, 1fr); max-width: 820px; margin: 4.5rem auto 3rem; padding: 0 1.25rem; gap: 2.5rem; } .stage-plane { position: sticky; top: 4.5rem; aspect-ratio: 3 / 4; max-height: 82vh; width: min(100%, 560px); margin: 0 auto; display: grid; grid-template-rows: 50.5fr 49.5fr; background: var(--ground); } .editorial-plane { max-width: 56ch; margin: 0 auto; padding: 2rem 0 4rem; }",
}

EXEMPLAR_KITS: dict[str, dict[str, Any]] = {
    "explorable-lab": {
        "file": "assets/exemplars/explorable-lab-ciechanowski.html",
        "lineage": "Bartosz Ciechanowski x Bret Victor (Tangle)",
        "mechanisms": [
            "draggable inline prose numbers",
            "2-stage live physics canvas",
            "live equation updating inside prose",
            "opt-in Web Audio tone",
        ],
    },
    "editorial-spread": {
        "file": "assets/exemplars/editorial-spread-pudding.html",
        "lineage": "The Pudding x NYT Magazine x Works in Progress",
        "mechanisms": [
            "pure CSS sticky 38/62 split-stage",
            "prose-linked colored data pills",
            "Swiss marginalia",
            "Act-3 side flip",
        ],
    },
    "kinetic-manifesto": {
        "file": "assets/exemplars/kinetic-manifesto-human.html",
        "lineage": "HUMAN.md x basement.studio",
        "mechanisms": [
            "8:1 optical serif scale shock",
            "deliberate blank tension pause",
            "interactive rigid-body clutter scatter",
            "Skip to plain text",
        ],
    },
    "bento-optical": {
        "file": "assets/exemplars/bento-optical-gallery.html",
        "lineage": "recent.design x Papercraft x Single-Bus Multi-Plane",
        "mechanisms": [
            "1px architectural Bento grid",
            "4 orthogonal planes on 1 bus",
            "2.5D Papercraft prism parallax",
            "live SVG spectrum wave",
        ],
    },
}

AESTHETIC_WORLDS: list[dict[str, Any]] = [
    {
        "id": "bayer-stipple-herbarium",
        "title": "Bayer Stipple Herbarium (Heliotrope)",
        "palette": "heliotrope-sage",
        "layout": "optical-world",
        "surface_finish": "WebGL2 8x8 ordered Bayer dither + 1px Ulm drafting ink linework",
        "best_for": "Systems explainers, botanical field plates, and out-of-band FBO specimen worlds",
    },
    {
        "id": "pop-surreal-cutout",
        "title": "Pop-Surreal Cutout Stage (HUMAN.md)",
        "palette": "swiss-paper",
        "layout": "kinetic-manifesto",
        "surface_finish": "8:1 optical serif shock over uncluttered warm paper + rigid-body rupture",
        "best_for": "Manifestos, thesis essays, and tactile editorial interruptions",
    },
    {
        "id": "botanical-field-journal",
        "title": "8fps Botanical Field Journal",
        "palette": "botanical-cream",
        "layout": "papercraft-diorama",
        "surface_finish": "Seeded 8fps Rough.js hand-inked hachure + stepped cardstock planes",
        "best_for": "Natural history, storybook geology, and warm educational dioramas",
    },
    {
        "id": "kinetic-redacted-newsprint",
        "title": "Kinetic Redacted Newsprint",
        "palette": "swiss-paper",
        "layout": "swiss-marginalia",
        "surface_finish": "3-track Swiss dossier grid with SDF prose silhouettes and redaction reveals",
        "best_for": "Investigative journalism, legal/policy timelines, and archival dossiers",
    },
    {
        "id": "night-dive-pixel-cinema",
        "title": "Night-Dive 16-Bit Pixel Cinema",
        "palette": "obsidian-atlas",
        "layout": "panoramic-frieze",
        "surface_finish": "12fps stepped 288x162 indexed pixel framebuffer with warm tungsten highlights",
        "best_for": "Oceanic/atmospheric depth plunges and nocturnal vertical narratives",
    },
    {
        "id": "architectural-depth-hologram",
        "title": "Architectural Depth Hologram",
        "palette": "blueprint-cobalt",
        "layout": "bento-microlab",
        "surface_finish": "Cobalt drafting ground with 2.5D orthographic depth-peel shader",
        "best_for": "Optics, hardware cutaways, and structural engineering X-rays",
    },
    {
        "id": "obsidian-math-proof",
        "title": "3Blue1Brown Obsidian Math",
        "palette": "obsidian-atlas",
        "layout": "split-stage",
        "surface_finish": "Dark slate void + scrubbed SVG proofs + color-coded equation terms",
        "best_for": "Mathematical theorems, neural architectures, and state-machine proofs",
    },
    {
        "id": "risograph-woodblock",
        "title": "2-Ink Risograph Woodblock",
        "palette": "terracotta-folio",
        "layout": "editorial-spread",
        "surface_finish": "5:7 asymmetric book spread with halftone tooth and terracotta ink spot",
        "best_for": "Cultural history, literary commentary, and printmaking essays",
    },
    {
        "id": "warm-cotton-diptych",
        "title": "Warm Cotton Diptych Print (@maercihh Mode C)",
        "palette": "warm-paper-diptych",
        "layout": "diptych-distillation",
        "surface_finish": "50/50 35mm documentary photograph + gouache miniature on handmade cotton paper",
        "best_for": "Open-web photography essays, architecture, urbanism, and living archival plates",
    },
]

SIX_PILLARS: dict[str, dict[str, Any]] = {
    "depth": {
        "name": "Depth",
        "engines": ["Three.js (esbuild zero-CDN)", "R3F", "Blender headless (.glb)", "Babylon.js 8"],
        "clock_hook": "window.renderAt(t) / ?p= driving deterministic camera & mesh transforms",
        "guardrail": "Set outputColorSpace = THREE.SRGBColorSpace (or explicit THREE.NoColorSpace on FBO/PBR normal/roughness maps) + NoToneMapping; tighten camera.near on macro zooms.",
    },
    "bounce": {
        "name": "Bounce",
        "engines": ["GSAP (ScrollTrigger, Flip)", "anime.js", "Motion", "closed-form zeta springs"],
        "clock_hook": "Pause internal tickers (gsap.globalTimeline.pause().time(t)); closed-form spring(dt, zeta, omega0)",
        "guardrail": "Complete decisive mechanical state changes by localP <= 0.38 so 50% midpoint stills hold resolved proof states.",
    },
    "equations": {
        "name": "Equations",
        "engines": ["Manim (ManimCommunity/manim)", "Motion Canvas", "scrubbed SVG proofs"],
        "clock_hook": "Parametric curves & stroke-dashoffset synced directly to timing.json / renderAt(t)",
        "guardrail": "Color-code algebraic terms identically to geometric elements so zero legend hunting is required.",
    },
    "video": {
        "name": "Video",
        "engines": ["vstudio render-mp4 (image2pipe)", "Remotion", "Mediabunny", "1P Google Media ONLY (Veo 3.1, Nano Banana, Gemini Omni Flash, Lyria)"],
        "clock_hook": "Render frames 0..N-1 deterministically via window.renderAt(t)",
        "guardrail": "Never duplicate frame N on loops; strictly 1P Google generative media; target MP4 < 20 MB.",
    },
    "graphics": {
        "name": "Graphics",
        "engines": ["p5.js (instance mode noLoop())", "PixiJS v8", "Lottie", "8fps Rough.js"],
        "clock_hook": "p.noLoop(); p.randomSeed(s); p.redraw() / app.ticker.stop() / anim.goToAndStop(t*1000, true)",
        "guardrail": "Redraw only the active primary p5.js lens per frame; paint 100% opaque tokens on 4A CanvasTexture faceplates.",
    },
    "editing": {
        "name": "Editing",
        "engines": ["Theatre.js", "vstudio beat-grid", "librosa / faster-whisper", "FFmpeg"],
        "clock_hook": "sheet.sequence.position = t; +1 frame foley offset from timing.json",
        "guardrail": "Pass freezedetect=n=-60dB:d=0.5 (motion-gate) and post-AAC ebur128 <= -2.0 dBTP (audio-gate).",
    },
}

CANONICAL_CLOCK_HUBS = frozenset({"essay.js", "bus-runtime.js", "essay-bus.js", "element-bus.js"})


def _read_bus_runtime_fallback() -> str:
    sdk_bus = os.path.join(SKILL_ROOT, "sdk", "js", "bus-runtime.js")
    if os.path.isfile(sdk_bus):
        with open(sdk_bus, "r", encoding="utf-8") as fh:
            return fh.read()
    return """// Unified single-clock runtime fallback for Visual Essay Studio
export function createStudioBus({ durationSec = 18, onRender = null } = {}) {
  const dur = Math.max(0.001, Number(durationSec) || 18);
  const subs = new Set();
  let t = 0, progress = 0, frozen = false, rafId = 0, lastMs = 0;
  const emit = (dt = 0) => {
    const snap = { t, p: progress, dt, frozen, manualMode: frozen, durationSec: dur };
    for (const fn of subs) fn(snap);
    if (typeof onRender === 'function') onRender(snap);
  };
  const renderAt = (tSec) => {
    if (rafId) cancelAnimationFrame(rafId);
    rafId = 0; frozen = true;
    t = Math.min(dur, Math.max(0, Number(tSec) || 0));
    progress = t / dur; emit(0);
    return { t, p: progress };
  };
  const seek = (p) => renderAt(Math.min(1, Math.max(0, Number(p) || 0)) * dur);
  const step = (dt = 1 / 24) => { t = Math.min(dur, Math.max(0, t + dt)); progress = t / dur; emit(dt); };
  const tick = (now) => {
    if (frozen) { rafId = 0; return; }
    const dt = lastMs ? Math.min(0.05, Math.max(0, (now - lastMs) / 1000)) : 0;
    lastMs = now; t = (t + dt) % dur; progress = t / dur; emit(dt);
    rafId = requestAnimationFrame(tick);
  };
  const start = () => {
    document.documentElement.dataset.essayReady = '1';
    window.__ready = true;
    emit(0);
    if (!frozen && !rafId) { lastMs = performance.now(); rafId = requestAnimationFrame(tick); }
  };
  if (typeof window !== 'undefined') {
    window.renderAt = renderAt;
    window.__essay = { durationSec: dur, get progress() { return progress; }, seek, renderAt, step };
    window.__ESSAY__ = { setManualMode(on) { frozen = !!on; }, step, renderAt, snapScene(v = 0.5) { return seek(v); } };
  }
  return { subscribe(fn) { subs.add(fn); return () => subs.delete(fn); }, renderAt, seek, step, start };
}
"""


def doctor() -> dict[str, Any]:
    """Probe local toolchain and hardware without printing or exiting."""
    def which_ver(bin_name: str, ver_args: list[str]) -> dict[str, Any]:
        path = shutil.which(bin_name)
        if not path:
            return {"installed": False}
        try:
            r = subprocess.run([path] + ver_args, capture_output=True, text=True, timeout=5)
            out_txt = (r.stdout or r.stderr).strip()
            line = out_txt.splitlines()[0] if out_txt else ""
            return {"installed": True, "path": path, "version": line[:120]}
        except Exception as exc:
            return {"installed": True, "path": path, "error": str(exc)}

    has_playwright = False
    chromium_path: str | None = None
    chromium_installed = False
    try:
        import playwright  # noqa: F401
        has_playwright = True
    except ImportError:
        pass

    # Check Playwright browser cache & system chromium without launching a browser
    pw_cache = os.path.expanduser("~/.cache/ms-playwright")
    if os.path.isdir(pw_cache):
        for entry in sorted(os.listdir(pw_cache)):
            if "chromium" in entry.lower():
                cand = os.path.join(pw_cache, entry, "chrome-linux", "chrome")
                if os.path.isfile(cand):
                    chromium_installed = True
                    chromium_path = cand
                    break
                cand_headless = os.path.join(pw_cache, entry, "chrome-linux", "chrome-headless-shell")
                if os.path.isfile(cand_headless):
                    chromium_installed = True
                    chromium_path = cand_headless
                    break
    if not chromium_installed:
        sys_chr = shutil.which("chromium") or shutil.which("chromium-browser") or shutil.which("google-chrome")
        if sys_chr:
            chromium_installed = True
            chromium_path = sys_chr

    has_pillow = False
    pillow_ver = None
    try:
        import PIL
        has_pillow = True
        pillow_ver = getattr(PIL, "__version__", None)
    except ImportError:
        pass

    essay_mjs_path = os.path.join(SIBLING_VISUAL_ESSAY, "scripts", "essay.mjs")
    essay_mjs_ok = os.path.isfile(essay_mjs_path)

    cpus = os.cpu_count() or 2
    mem_gb = None
    if os.path.exists("/proc/meminfo"):
        with open("/proc/meminfo", encoding="utf-8") as fh:
            for ln in fh:
                if ln.startswith("MemTotal:"):
                    mem_gb = round(int(ln.split()[1]) / (1024 * 1024), 2)
                    break

    gpu_present = os.path.exists("/dev/nvidia0") or os.path.exists("/dev/dri/renderD128")
    rec_workers = 1 if (not gpu_present and cpus <= 4) else min(2, cpus // 2)
    rec_pixel_scale = 0.72 if not gpu_present else 1.0

    ffmpeg_info = which_ver("ffmpeg", ["-version"])
    ffprobe_info = which_ver("ffprobe", ["-version"])
    node_info = which_ver("node", ["--version"])
    python_info = which_ver("python3", ["--version"])

    ok = bool(has_playwright and has_pillow and ffmpeg_info["installed"] and node_info["installed"])
    return {
        "ok": ok,
        "system": {"cpus": cpus, "ram_gb": mem_gb, "gpu_device_present": gpu_present},
        "tools": {
            "python3": python_info,
            "node": node_info,
            "ffmpeg": ffmpeg_info,
            "ffprobe": ffprobe_info,
            "PIL": {"installed": has_pillow, "version": pillow_ver},
            "playwright": {"installed": has_playwright},
            "chromium": {"installed": chromium_installed, "path": chromium_path},
            "visual_essay_cli": {"installed": essay_mjs_ok, "path": essay_mjs_path},
        },
        "recommendations": {
            "max_parallel_webgl_browsers": rec_workers,
            "export_pixel_scale": rec_pixel_scale,
            "recommended_chunk_frames": 450 if not gpu_present else 1200,
            "target_mp4_max_mb": 20.0,
        },
    }


def list_kits() -> dict[str, Any]:
    """List bundled composable HTML exemplar kits and verify file existence."""
    out: dict[str, Any] = {}
    for key, meta in EXEMPLAR_KITS.items():
        abs_path = os.path.join(SKILL_ROOT, meta["file"])
        out[key] = {**meta, "path": abs_path, "exists": os.path.isfile(abs_path)}
    return {
        "ok": all(v["exists"] for v in out.values()),
        "count": len(out),
        "kits": out,
    }


def list_tactics() -> dict[str, Any]:
    """List atomic tactics from assets/tactics/index.json and check existence."""
    idx_path = os.path.join(SKILL_ROOT, "assets", "tactics", "index.json")
    if not os.path.isfile(idx_path):
        raise StudioError(
            "not_found",
            f"Tactic index missing: {idx_path}",
            hint="Verify visual-essay-studio/assets/tactics/index.json exists.",
        )
    try:
        with open(idx_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except Exception as exc:
        raise StudioError("invalid_input", f"Invalid JSON in {idx_path}: {exc}") from exc

    tactics: list[dict[str, Any]] = []
    for item in data.get("tactics", []):
        rel_file = str(item.get("file", ""))
        abs_p = os.path.join(SKILL_ROOT, rel_file)
        tactics.append({**item, "path": abs_p, "exists": os.path.isfile(abs_p)})
    return {
        "ok": all(t["exists"] for t in tactics),
        "count": len(tactics),
        "tactics": tactics,
    }


def list_aesthetics() -> dict[str, Any]:
    """Return all 9 spatial layouts, 7 offline palette packs, and 9 signature aesthetic world packs."""
    return {
        "ok": True,
        "layout_count": len(LAYOUT_CSS),
        "layouts": sorted(LAYOUT_CSS.keys()),
        "palette_count": len(PALETTES),
        "palettes": {k: {pk: pv for pk, pv in v.items() if pk != "fonts_url"} for k, v in PALETTES.items()},
        "world_count": len(AESTHETIC_WORLDS),
        "worlds": AESTHETIC_WORLDS,
    }


def list_engines(pillar: str | None = None) -> dict[str, Any]:
    """Return 6-Pillar engine router metadata, optionally filtered by a single pillar."""
    if pillar is not None:
        key = pillar.strip().lower()
        if key not in SIX_PILLARS:
            raise StudioError(
                "invalid_input",
                f"Unknown pillar '{pillar}'.",
                hint=f"Valid pillars: {', '.join(sorted(SIX_PILLARS.keys()))}",
            )
        return {
            "ok": True,
            "pillar": key,
            "count": 1,
            "pillars": {key: SIX_PILLARS[key]},
        }
    return {
        "ok": True,
        "pillar": None,
        "count": len(SIX_PILLARS),
        "pillars": SIX_PILLARS,
    }


def _stage_stub(stack: list[str], pal: dict[str, str]) -> str:
    if "pixi" in stack:
        return f"""// src/planes/stage.js — PixiJS v8 Plane (Async init, Retina crisp, subscribed to single-clock bus)
export async function mountStage(container, bus) {{
  const {{ Application, Graphics }} = await import('https://cdn.jsdelivr.net/npm/pixi.js@8.6.6/dist/pixi.min.mjs');
  const app = new Application();
  await app.init({{
    resizeTo: container,
    background: '{pal["ground"]}',
    antialias: true,
    resolution: Math.min(window.devicePixelRatio || 1, 2),
    autoDensity: true,
    autoStart: false,
  }});
  container.appendChild(app.canvas);

  const orb = new Graphics().circle(0, 0, 56).fill('{pal["accent"]}');
  app.stage.addChild(orb);

  bus.subscribe((state) => {{
    const w = app.screen.width;
    const h = app.screen.height;
    orb.x = w * (0.64 + Math.sin(state.t * 0.9) * 0.04);
    orb.y = h * (0.48 - state.p * 0.12);
    app.render();
  }});
  return {{ app }};
}}
"""
    if "three" in stack:
        return f"""// src/planes/stage.js — Vanilla Three.js Plane (SRGBColorSpace + single-clock bus)
export async function mountStage(container, bus) {{
  const THREE = await import('https://cdn.jsdelivr.net/npm/three@0.170.0/build/three.module.js');
  const renderer = new THREE.WebGLRenderer({{ antialias: true, powerPreference: 'high-performance' }});
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(container.clientWidth || window.innerWidth, container.clientHeight || window.innerHeight);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  container.appendChild(renderer.domElement);

  const scene = new THREE.Scene();
  scene.background = new THREE.Color('{pal["ground"]}');
  const camera = new THREE.PerspectiveCamera(28, (container.clientWidth || 1280) / (container.clientHeight || 720), 0.1, 2000);
  camera.position.set(0, 1.4, 7.2);

  const hemi = new THREE.HemisphereLight(0xfffaf0, 0x3b4860, 1.15);
  scene.add(hemi);
  const key = new THREE.DirectionalLight(0xfff4e0, 1.6);
  key.position.set(4, 6, 4);
  scene.add(key);

  const mesh = new THREE.Mesh(
    new THREE.IcosahedronGeometry(1.15, 2),
    new THREE.MeshStandardMaterial({{ color: '{pal["accent"]}', roughness: 0.9, metalness: 0.0 }})
  );
  mesh.position.x = 0.78;
  scene.add(mesh);

  window.addEventListener('resize', () => {{
    const w = container.clientWidth || window.innerWidth;
    const h = container.clientHeight || window.innerHeight;
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    renderer.setSize(w, h);
  }});

  bus.subscribe((state) => {{
    mesh.rotation.y = state.t * 0.35 + state.p * Math.PI;
    mesh.rotation.x = state.p * 0.6;
    renderer.render(scene, camera);
  }});
  return {{ renderer, scene, camera }};
}}
"""
    if "babylon" in stack:
        return """// src/planes/stage.js — Babylon.js 8 Plane (PBR environment IBL + single-clock bus)
export async function mountStage(container, bus) {
  const canvas = document.createElement('canvas');
  canvas.style.cssText = 'width:100%;height:100%;display:block;';
  container.appendChild(canvas);
  // Always initialize environmentTexture / createDefaultEnvironment for PBRMaterial:
  // scene.createDefaultEnvironment({ createSkybox: false, createGround: false });
  bus.subscribe(() => {});
  return { canvas };
}
"""
    return f"""// src/planes/stage.js — Pure 2D Canvas Plane (Retina crisp, subscribed to single-clock bus)
export async function mountStage(container, bus) {{
  const canvas = document.createElement('canvas');
  canvas.style.cssText = 'width:100%;height:100%;display:block;';
  container.appendChild(canvas);
  const ctx = canvas.getContext('2d');

  function resize() {{
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = (container.clientWidth || window.innerWidth) * dpr;
    canvas.height = (container.clientHeight || window.innerHeight) * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }}
  resize();
  window.addEventListener('resize', resize);

  bus.subscribe((state) => {{
    const w = container.clientWidth || window.innerWidth;
    const h = container.clientHeight || window.innerHeight;
    ctx.fillStyle = '{pal["ground"]}';
    ctx.fillRect(0, 0, w, h);
    ctx.fillStyle = '{pal["accent"]}';
    ctx.beginPath();
    ctx.arc(w * 0.64, h * (0.5 - state.p * 0.14), 52 + Math.sin(state.t) * 6, 0, Math.PI * 2);
    ctx.fill();
  }});
  return {{ canvas }};
}}
"""


def scaffold_project(
    out_dir: str,
    *,
    mode: str = "A",
    layout: str = "split-stage",
    stack_csv: str = "three,gsap",
    palette: str = "swiss-paper",
    title: str = "Untitled Visual Essay",
    kit: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Scaffold a Visual Essay Studio workspace wired to unified single-clock bus-runtime.js."""
    mode_norm = str(mode).strip().upper()
    if mode_norm not in ("A", "B", "C"):
        raise StudioError(
            "invalid_input",
            f"Unknown mode '{mode}'.",
            hint="Choose one of: A, B, C",
        )
    if palette not in PALETTES:
        raise StudioError(
            "invalid_input",
            f"Unknown palette '{palette}'.",
            hint=f"Choose from: {', '.join(sorted(PALETTES.keys()))}",
        )

    abs_out = os.path.abspath(out_dir)
    pal = PALETTES[palette]
    mode_meta = {"mode": mode_norm, "palette": palette, "layout": layout}
    bus_runtime_src = _read_bus_runtime_fallback()

    if kit:
        if kit not in EXEMPLAR_KITS:
            raise StudioError(
                "invalid_input",
                f"Unknown kit '{kit}'.",
                hint=f"Choose from: {', '.join(sorted(EXEMPLAR_KITS.keys()))}",
            )
        src_html = os.path.join(SKILL_ROOT, EXEMPLAR_KITS[kit]["file"])
        if not os.path.isfile(src_html):
            raise StudioError("not_found", f"Kit HTML missing: {src_html}")

        out_html = os.path.join(abs_out, "index.html")
        out_bus = os.path.join(abs_out, "src", "bus-runtime.js")
        out_manifest = os.path.join(abs_out, "assets", "manifest.json")
        out_mode = os.path.join(abs_out, ".essay", "studio-mode.json")
        planned = sorted([out_html, out_bus, out_manifest, out_mode])

        if dry_run:
            return {
                "ok": True,
                "dry_run": True,
                "scaffold_mode": "kit-bootstrap",
                "mode": mode_norm,
                "kit": kit,
                "lineage": EXEMPLAR_KITS[kit]["lineage"],
                "out_dir": abs_out,
                "files_created": planned,
            }

        with open(src_html, encoding="utf-8") as fh:
            html = fh.read()
        html = re.sub(r"<title>.*?</title>", f"<title>{title}</title>", html, count=1, flags=re.DOTALL)
        if "bus-runtime.js" not in html:
            shim = (
                "\n<script type=\"module\">\n"
                "  import { createStudioBus } from './src/bus-runtime.js';\n"
                "  if (!window.renderAt) { const b = createStudioBus({ durationSec: 18 }); b.start(); }\n"
                "  else { document.documentElement.dataset.essayReady = '1'; }\n"
                "</script>\n</body>"
            )
            if "</body>" in html:
                html = html.replace("</body>", shim, 1)
            else:
                html += shim

        manifest = {
            "providerPolicy": "google-gemini-only",
            "bootstrappedFromKit": kit,
            "mode": mode_norm,
            "models": {
                "imageWorkhorse": "gemini-nano-banana-2.1",
                "imagePro": "gemini-3-pro-image",
                "imageLite": "gemini-3.1-flash-lite-image",
                "videoEditAndLoops": "gemini-omni-flash",
                "videoCinemaBridge": "veo-3.1",
            },
            "styleBible": "assets/style_bible.png",
            "palette": {k: pal[k] for k in ("ground", "surface", "ink", "muted", "accent")},
            "assets": [],
        }

        os.makedirs(os.path.join(abs_out, "assets"), exist_ok=True)
        os.makedirs(os.path.join(abs_out, "src"), exist_ok=True)
        os.makedirs(os.path.join(abs_out, ".essay"), exist_ok=True)
        with open(out_html, "w", encoding="utf-8") as fh:
            fh.write(html)
        with open(out_bus, "w", encoding="utf-8") as fh:
            fh.write(bus_runtime_src)
        with open(out_manifest, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(manifest, indent=2) + "\n")
        with open(out_mode, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(mode_meta, indent=2) + "\n")

        return {
            "ok": True,
            "dry_run": False,
            "scaffold_mode": "kit-bootstrap",
            "mode": mode_norm,
            "kit": kit,
            "lineage": EXEMPLAR_KITS[kit]["lineage"],
            "out_dir": abs_out,
            "files_created": planned,
        }

    if layout not in LAYOUT_CSS:
        raise StudioError(
            "invalid_input",
            f"Unknown layout '{layout}'.",
            hint=f"Choose from: {', '.join(sorted(LAYOUT_CSS.keys()))}",
        )

    stack = [s.strip().lower() for s in stack_csv.split(",") if s.strip()]

    essay_bus_js = """// src/essay-bus.js — Adapter bridging unified bus-runtime.js into plane modules
import { createStudioBus, createElementBus } from './bus-runtime.js';

export function createEssayBus({ durationSec = 18 } = {}) {
  const studio = createStudioBus({ durationSec });
  const elementBus = createElementBus(studio);
  const state = {
    t: 0,
    dt: 0,
    p: 0,
    progress: 0,
    beatId: '01_hook',
    theme: 'default',
    manualMode: false,
    pointer: { x: 0.5, y: 0.5 },
    metrics: {},
  };
  const subs = new Set();

  studio.subscribe((snap) => {
    state.t = snap.t;
    state.dt = snap.dt;
    state.p = snap.p;
    state.progress = snap.p;
    state.manualMode = snap.manualMode;
    for (const fn of subs) fn(state);
  });

  function emit(patch = {}) {
    Object.assign(state, patch);
    for (const fn of subs) fn(state);
  }

  function subscribe(fn) {
    subs.add(fn);
    return () => subs.delete(fn);
  }

  return {
    state,
    studio,
    elementBus,
    emit,
    subscribe,
    renderAt: studio.renderAt,
    seek: studio.seek,
    step: studio.step,
    start: studio.start,
  };
}
"""

    editorial_js = """// src/planes/editorial.js — Scroll Progress, Chapter Index & Mandatory Plain-Text Escape Hatch
export function mountEditorial(bus) {
  const beats = Array.from(document.querySelectorAll('[data-beat]'));
  const readerBtn = document.getElementById('toggle-plain-text');

  if (readerBtn) {
    readerBtn.addEventListener('click', () => {
      const on = document.body.classList.toggle('plain-text-mode');
      readerBtn.setAttribute('aria-pressed', String(on));
      readerBtn.textContent = on ? 'Return to interactive view' : 'Skip to plain text';
    });
  }

  function syncScroll() {
    if (bus.state.manualMode) return;
    const maxScroll = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
    const progress = Math.min(1, Math.max(0, window.scrollY / maxScroll));
    let activeBeat = beats[0]?.dataset.beat || '01_hook';
    for (const el of beats) {
      if (el.getBoundingClientRect().top <= window.innerHeight * 0.45) {
        activeBeat = el.dataset.beat;
      }
    }
    bus.emit({ progress, p: progress, beatId: activeBeat });
  }

  window.addEventListener('scroll', syncScroll, { passive: true });
  window.addEventListener('pointermove', (e) => {
    bus.emit({ pointer: { x: e.clientX / window.innerWidth, y: e.clientY / window.innerHeight } });
  }, { passive: true });

  syncScroll();
}
"""

    audio_js = """// src/planes/audio.js — Zero-Asset Web Audio Foley Plane (Muted by Default)
export function mountAudio(bus) {
  let ctx = null;
  let enabled = false;
  let lastBeat = null;
  const btn = document.getElementById('toggle-audio');

  if (btn) {
    btn.addEventListener('click', () => {
      enabled = !enabled;
      if (enabled && !ctx) ctx = new (window.AudioContext || window.webkitAudioContext)();
      if (ctx && enabled) ctx.resume();
      btn.setAttribute('aria-pressed', String(enabled));
      btn.textContent = enabled ? 'Sound: On' : 'Sound: Off';
    });
  }

  bus.subscribe((state) => {
    if (!enabled || !ctx || state.beatId === lastBeat) return;
    lastBeat = state.beatId;
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = 'sine';
    osc.frequency.setValueAtTime(220, ctx.currentTime);
    gain.gain.setValueAtTime(0.0001, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.04, ctx.currentTime + 0.03);
    gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + 0.35);
    osc.connect(gain).connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.38);
  });
}
"""

    index_html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{title}</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="{pal['fonts_url']}" rel="stylesheet" />
  <style>
    /* First CSS Rule: Zero White Flash on Load */
    html, body {{
      margin: 0;
      padding: 0;
      background: {pal['ground']};
      color: {pal['ink']};
      font-family: {pal['sans']};
      -webkit-font-smoothing: antialiased;
    }}
    :root {{
      --ground: {pal['ground']};
      --surface: {pal['surface']};
      --ink: {pal['ink']};
      --muted: {pal['muted']};
      --accent: {pal['accent']};
      --font-serif: {pal['serif']};
      --font-sans: {pal['sans']};
      --font-mono: {pal['mono']};
    }}
    * {{ box-sizing: border-box; }}
    .top-bar {{
      position: fixed; top: 0; left: 0; right: 0; z-index: 50;
      display: flex; align-items: center; justify-content: space-between;
      padding: 0.85rem clamp(1rem, 3vw, 2.5rem);
      background: color-mix(in srgb, var(--ground) 86%, transparent);
      backdrop-filter: blur(10px);
      border-bottom: 1px solid color-mix(in srgb, var(--ink) 10%, transparent);
      font-family: var(--font-mono); font-size: 0.75rem; letter-spacing: 0.04em;
    }}
    .top-controls {{ display: flex; gap: 0.75rem; align-items: center; }}
    .top-controls a, .top-controls button {{
      color: var(--muted); background: transparent; border: 1px solid color-mix(in srgb, var(--ink) 16%, transparent);
      padding: 0.32rem 0.65rem; border-radius: 999px; cursor: pointer; text-decoration: none;
      font: inherit;
    }}
    .top-controls button:hover, .top-controls a:hover {{ color: var(--ink); border-color: var(--ink); }}
    {LAYOUT_CSS[layout]}
    .beat {{ min-height: 78vh; display: flex; flex-direction: column; justify-content: center; gap: 1.15rem; }}
    .eyebrow {{ font-family: var(--font-mono); font-size: 0.74rem; text-transform: uppercase; letter-spacing: 0.14em; color: var(--accent); }}
    h1 {{ font-family: var(--font-serif); font-size: clamp(2.8rem, 6.4vw, 5.6rem); line-height: 0.98; letter-spacing: -0.025em; margin: 0; font-weight: 500; }}
    h2 {{ font-family: var(--font-serif); font-size: clamp(1.85rem, 3.4vw, 3rem); line-height: 1.08; margin: 0; font-weight: 500; }}
    p {{ font-size: clamp(1rem, 1.15vw, 1.125rem); line-height: 1.65; color: var(--muted); max-width: 48ch; margin: 0; }}
    .metric {{ font-family: var(--font-mono); font-variant-numeric: tabular-nums; color: var(--ink); font-size: 0.9rem; }}
    body.plain-text-mode .stage-plane {{ display: none !important; }}
    body.plain-text-mode .essay-shell {{ display: block; max-width: 68ch; margin: 0 auto; padding: 6rem 1.5rem; }}
    body.plain-text-mode .beat {{ min-height: auto; margin-bottom: 3rem; }}
    @media (max-width: 820px) {{
      .essay-shell {{ display: block; }}
      .stage-plane {{ position: relative; height: 52vh; }}
    }}
    @media (prefers-reduced-motion: reduce) {{
      *, *::before, *::after {{ animation-duration: 0.001ms !important; transition-duration: 0.001ms !important; scroll-behavior: auto !important; }}
    }}
  </style>
</head>
<body data-mode="{mode_norm}" data-layout="{layout}" data-palette="{palette}">
  <header class="top-bar" aria-label="Essay navigation">
    <nav class="top-controls" aria-label="Chapter Index">
      <a href="#act-1">01 Hook</a>
      <a href="#act-2">02 Mechanism</a>
      <a href="#act-3">03 Paradox</a>
      <a href="#act-4">04 Resonance</a>
    </nav>
    <div class="top-controls">
      <button id="toggle-audio" type="button" aria-pressed="false">Sound: Off</button>
      <button id="toggle-plain-text" type="button" aria-pressed="false">Skip to plain text</button>
    </div>
  </header>

  <main class="essay-shell">
    <article class="editorial-plane">
      <section class="beat" id="act-1" data-beat="01_hook">
        <span class="eyebrow">01 · Hook</span>
        <h1>{title}</h1>
        <p>Replace this opening beat with the concrete human anchor that breaks the reader's first intuition in under 3 seconds.</p>
      </section>
      <section class="beat" id="act-2" data-beat="02_mechanism">
        <span class="eyebrow">02 · Mechanism</span>
        <h2>How the hidden mechanism actually works</h2>
        <p>Keep each beat to at most 4 focal elements (Cowan's limit). Let the interactive stage prove the point before prose explains it.</p>
      </section>
      <section class="beat" id="act-3" data-beat="03_paradox">
        <span class="eyebrow">03 · Paradox &amp; Reveal</span>
        <h2>The scale shock</h2>
        <p class="metric">0.5 g × 1,000,000,000 = 500,000 kg</p>
      </section>
      <section class="beat" id="act-4" data-beat="04_resonance">
        <span class="eyebrow">04 · Resonance</span>
        <h2>What changes once you see it</h2>
        <p>End with calm editorial restraint and one resolving visual state worth screenshotting.</p>
      </section>
    </article>
    <aside class="stage-plane" id="stage" aria-label="Interactive visual stage"></aside>
  </main>

  <script type="module">
    import {{ createEssayBus }} from './src/essay-bus.js';
    import {{ mountStage }} from './src/planes/stage.js';
    import {{ mountEditorial }} from './src/planes/editorial.js';
    import {{ mountAudio }} from './src/planes/audio.js';

    const bus = createEssayBus();
    await mountStage(document.getElementById('stage'), bus);
    mountEditorial(bus);
    mountAudio(bus);
    bus.start();
  </script>
</body>
</html>
"""

    manifest = {
        "providerPolicy": "google-gemini-only",
        "mode": mode_norm,
        "models": {
            "imageWorkhorse": "gemini-nano-banana-2.1",
            "imagePro": "gemini-3-pro-image",
            "imageLite": "gemini-3.1-flash-lite-image",
            "videoEditAndLoops": "gemini-omni-flash",
            "videoCinemaBridge": "veo-3.1",
        },
        "styleBible": "assets/style_bible.png",
        "palette": {k: pal[k] for k in ("ground", "surface", "ink", "muted", "accent")},
        "assets": [],
    }

    spec_md = f"""# DESIGN_SPEC — {title}

- **Studio Mode:** `{mode_norm}`
- **Spatial Structure (`subskills/metaphor-and-worlds.md`):** `{layout}`
- **Editorial Palette Pack:** `{palette}` (`ground: {pal['ground']}`, `ink: {pal['ink']}`, `accent: {pal['accent']}`)
- **Multi-Library Stack (`subskills/six-pillar-engines.md`):** `{', '.join(stack)}`
- **Generative Media Stack (Google / Gemini Only):** `Nano Banana 2.1` / `Nano Banana Pro` / `Gemini Omni Flash` / `Veo 3.1`
- **One Intentional Rule Break:** _[State the single rule broken on purpose and why]_
- **3-Candidate Metaphor Winner:** _[State winning visual metaphor & why candidates 2 and 3 were cut]_

## 4-Act Narrative Arc
1. **01 Hook** — Familiar human anchor (3-second mute comprehension)
2. **02 Mechanism** — Direct manipulation lab (3–5 controls max, Hick's law)
3. **03 Paradox / Reveal** — Silence/pause + scale shock
4. **04 Resonance** — Calm resolving frame (Peak-End rule)
"""

    files = {
        os.path.join(abs_out, "index.html"): index_html,
        os.path.join(abs_out, "src", "bus-runtime.js"): bus_runtime_src,
        os.path.join(abs_out, "src", "essay-bus.js"): essay_bus_js,
        os.path.join(abs_out, "src", "planes", "stage.js"): _stage_stub(stack, pal),
        os.path.join(abs_out, "src", "planes", "editorial.js"): editorial_js,
        os.path.join(abs_out, "src", "planes", "audio.js"): audio_js,
        os.path.join(abs_out, "assets", "manifest.json"): json.dumps(manifest, indent=2) + "\n",
        os.path.join(abs_out, "DESIGN_SPEC.md"): spec_md,
        os.path.join(abs_out, ".essay", "studio-mode.json"): json.dumps(mode_meta, indent=2) + "\n",
    }

    if not dry_run:
        os.makedirs(os.path.join(abs_out, "src", "planes"), exist_ok=True)
        os.makedirs(os.path.join(abs_out, "assets"), exist_ok=True)
        os.makedirs(os.path.join(abs_out, ".essay"), exist_ok=True)
        for path, content in files.items():
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(content)

    return {
        "ok": True,
        "dry_run": dry_run,
        "out_dir": abs_out,
        "mode": mode_norm,
        "layout": layout,
        "palette": palette,
        "stack": stack,
        "files_created": sorted(files.keys()),
    }


def _detect_project_mode(target: str, explicit_mode: str) -> str:
    if explicit_mode and explicit_mode.lower() != "auto":
        m = explicit_mode.strip().upper()
        if m not in ("A", "B", "C"):
            raise StudioError("invalid_input", f"Invalid mode '{explicit_mode}'; choose auto, A, B, or C.")
        return m

    base_dir = target if os.path.isdir(target) else os.path.dirname(os.path.abspath(target))
    mode_file = os.path.join(base_dir, ".essay", "studio-mode.json")
    if os.path.isfile(mode_file):
        try:
            with open(mode_file, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            m = str(data.get("mode", "")).strip().upper()
            if m in ("A", "B", "C"):
                return m
        except Exception:
            pass
    return "auto"


def verify_project(target: str, *, mode: str = "auto") -> dict[str, Any]:
    """Static architectural and engine Silent-Failure Pitfalls verifier."""
    abs_target = os.path.abspath(target)
    if os.path.isfile(abs_target):
        paths = [abs_target]
        is_multi_plane = os.path.basename(abs_target) in CANONICAL_CLOCK_HUBS
    elif os.path.isdir(abs_target):
        paths = []
        skip_dirs = {"node_modules", ".git", "__pycache__", "dist", "build", "review", ".essay"}
        for root, dirs, fns in os.walk(abs_target):
            dirs[:] = [d for d in dirs if d not in skip_dirs]
            for fn in fns:
                if fn.endswith((".html", ".js", ".mjs", ".ts", ".tsx", ".jsx", ".css")):
                    paths.append(os.path.join(root, fn))
        paths.sort()
        norm_rels = {os.path.relpath(p, abs_target).replace("\\", "/") for p in paths}
        has_split_planes = any(
            r.startswith(("src/planes/", "src/stages/", "src/elements/", "src/parts/", "src/lenses/"))
            for r in norm_rels
        )
        is_multi_plane = has_split_planes or any(
            os.path.basename(p) in {"essay.js", "essay-bus.js", "element-bus.js"} for p in paths
        )
    else:
        raise StudioError("not_found", f"Target not found: {abs_target}")

    detected_mode = _detect_project_mode(abs_target, mode)
    errors: list[str] = []
    warnings: list[str] = []
    combined_css_html = ""
    raf_total = 0
    has_render_at = False

    for p in paths:
        rel = os.path.relpath(p, abs_target) if os.path.isdir(abs_target) else os.path.basename(p)
        base = os.path.basename(p)
        with open(p, encoding="utf-8", errors="ignore") as fh:
            text = fh.read()
        lines = text.splitlines()
        if p.endswith((".html", ".css")):
            combined_css_html += "\n" + text

        if "renderAt" in text:
            has_render_at = True

        # 1. Single-clock / rogue RAF loop detection across ALL canonical clock hubs
        for ln_no, ln in enumerate(lines, 1):
            stripped = ln.strip()
            if stripped.startswith("//") or stripped.startswith("*"):
                continue
            if "requestAnimationFrame(" in ln:
                raf_total += 1
                if is_multi_plane and base not in CANONICAL_CLOCK_HUBS:
                    errors.append(
                        f"{rel}:{ln_no} — Rogue requestAnimationFrame outside canonical clock hub ({', '.join(sorted(CANONICAL_CLOCK_HUBS))})"
                    )

        # 2. PixiJS v8 async init pitfall
        if re.search(r"new\s+(?:PIXI\.)?Application\s*\(\s*\{", text) and ".init(" not in text:
            errors.append(f"{rel} — PixiJS v8 pitfall: sync Application({{...}}) constructor without await app.init()")

        # 3. Three.js CanvasTexture colorSpace pitfall (skip when explicit NoColorSpace is declared!)
        if "CanvasTexture(" in text and "SRGBColorSpace" not in text and "NoColorSpace" not in text:
            warnings.append(
                f"{rel} — Three.js pitfall: CanvasTexture used without THREE.SRGBColorSpace or explicit THREE.NoColorSpace"
            )

        # 4. R3F useFrame pitfalls
        if "useFrame(" in text:
            if re.search(r"useFrame\([\s\S]{0,600}?\bset[A-Z]\w*\s*\(", text):
                errors.append(f"{rel} — R3F pitfall: React setState detected inside useFrame (causes 60fps re-renders)")
            if re.search(r"useFrame\([\s\S]{0,600}?new\s+THREE\.Vector[234]\s*\(", text):
                warnings.append(f"{rel} — R3F pitfall: per-frame THREE.Vector allocation inside useFrame (hoist scratch vector)")

        # 5. Babylon.js PBR environment IBL pitfall
        if "PBRMaterial" in text and ("environmentTexture" not in text and "createDefaultEnvironment" not in text):
            warnings.append(
                f"{rel} — Babylon.js pitfall: PBRMaterial without environmentTexture / createDefaultEnvironment (renders pitch-black)"
            )

        # 6. Mode A Anti-Tacky & True-3D checks
        if detected_mode == "A":
            if "AdditiveBlending" in text:
                warnings.append(
                    f"{rel} — Mode A Anti-Tacky warning: AdditiveBlending neon glow sprites detected (prefer matte PBR + warm practical lights)"
                )
            if "PlaneGeometry(" in text and ("stages/" in rel.replace("\\", "/") or base == "stage.js" or "poster" in text.lower() or "backdrop" in text.lower()):
                warnings.append(
                    f"{rel} — Mode A True-3D warning: PlaneGeometry detected in stage/backdrop (avoid flat-poster fake-3D worlds)"
                )

    if paths and not has_render_at:
        warnings.append("Missing deterministic window.renderAt(tSec) hook for capture & MP4 export")

    if not is_multi_plane and raf_total > 1:
        warnings.append(f"Found {raf_total} requestAnimationFrame loops in single-file project; consolidate to 1 master clock")

    # 7. Zero-white-flash CSS & prefers-reduced-motion check
    if combined_css_html:
        if not re.search(r"(?:html|body)[^{]*\{[^}]*background(?:-color)?\s*:", combined_css_html, re.IGNORECASE):
            warnings.append("Missing explicit background on html/body (risk of white flash on load)")
        if "prefers-reduced-motion" not in combined_css_html:
            warnings.append("Missing @media (prefers-reduced-motion: reduce) accessibility grace rule")

    return {
        "ok": len(errors) == 0,
        "target": abs_target,
        "mode": detected_mode,
        "files_scanned": len(paths),
        "multi_plane_bus_detected": is_multi_plane,
        "has_render_at": has_render_at,
        "errors": errors,
        "warnings": warnings,
    }


def validate_edl(edl_path: str | dict[str, Any]) -> dict[str, Any]:
    """Validate a Director's Cut Edit Decision List JSON path or dict."""
    if isinstance(edl_path, str):
        abs_edl = os.path.abspath(edl_path)
        if not os.path.isfile(abs_edl):
            raise StudioError("not_found", f"EDL file not found: {abs_edl}")
        try:
            with open(abs_edl, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except Exception as exc:
            raise StudioError("invalid_input", f"Invalid EDL JSON '{abs_edl}': {exc}") from exc
    elif isinstance(edl_path, dict):
        data = edl_path
    else:
        raise StudioError("invalid_input", "edl_path must be a file path or JSON dict.")

    if not isinstance(data, dict):
        raise StudioError("invalid_input", "EDL must be a JSON object.")

    shots = data.get("shots", [])
    total_dur = float(data.get("total_dur", 0))
    errors: list[str] = []
    warnings: list[str] = []

    if not shots:
        errors.append("EDL contains zero shots.")

    prev_t1 = 0.0
    for idx, sh in enumerate(shots):
        name = sh.get("name", f"shot_{idx}")
        t0 = float(sh.get("t0", -1))
        t1 = float(sh.get("t1", -1))
        dur = round(t1 - t0, 3)
        if abs(t0 - prev_t1) > 0.02:
            errors.append(f"{name}: timeline gap/overlap (expected t0={prev_t1:.2f}, got {t0:.2f})")
        if dur < 1.5:
            warnings.append(f"{name}: very short shot ({dur}s < 1.5s) — risk of unreadable text")
        if dur > 6.5:
            warnings.append(f"{name}: long shot ({dur}s > 6.5s) — consider splitting or cutting angle")
        if not (sh.get("copy") or "").strip():
            warnings.append(f"{name}: empty mute-first copy")
        cues = sh.get("cues", [])
        cues_sorted = sorted(float(c) for c in cues)
        for i in range(len(cues_sorted) - 2):
            if cues_sorted[i + 2] - cues_sorted[i] < 0.25:
                warnings.append(
                    f"{name}: >=3 cues clustered within 0.25s at t={cues_sorted[i]:.2f}s (max 2/beat)"
                )
        prev_t1 = t1

    if total_dur > 0 and abs(prev_t1 - total_dur) > 0.05:
        errors.append(f"Total duration mismatch: last shot ends at {prev_t1:.2f}s vs total_dur={total_dur:.2f}s")

    return {
        "ok": len(errors) == 0,
        "shot_count": len(shots),
        "total_dur": round(prev_t1, 3),
        "errors": errors,
        "warnings": warnings,
    }


def render_board(
    dag_path: str,
    out_md_path: str,
    *,
    title: str = "Visual Essay Production Board",
    dry_run: bool = False,
) -> dict[str, Any]:
    """Compile studio-dag.json into a Markdown Production Board with Mermaid DAG."""
    abs_dag = os.path.abspath(dag_path)
    if not os.path.isfile(abs_dag):
        raise StudioError("not_found", f"DAG JSON not found: {abs_dag}")
    try:
        with open(abs_dag, "r", encoding="utf-8") as fh:
            dag = json.load(fh)
    except Exception as exc:
        raise StudioError("invalid_input", f"Invalid DAG JSON '{abs_dag}': {exc}") from exc

    lines = [
        f"# {title}",
        "",
        "> [!IMPORTANT]",
        f"> Media Provider Policy: `{dag.get('media_provider_policy', 'google-gemini-only')}` · DAG Version `{dag.get('version', '2.0')}`",
        "",
        "## Live Studio Execution DAG",
        "",
        "```mermaid",
        "flowchart TD",
    ]
    prev_gate = None
    for w in dag.get("waves", []):
        wid = w["id"]
        lines.append(f'    subgraph {wid}["{w["title"]}"]')
        for n in w.get("nodes", []):
            lines.append(f'        {n["id"]}["{n["role"]}"]')
        lines.append("    end")
        for n in w.get("nodes", []):
            deps = n.get("depends_on") or ([prev_gate] if prev_gate else [])
            for d in deps:
                lines.append(f"    {d} --> {n['id']}")
        gate = w.get("sync_gate")
        if gate:
            gid = gate["id"]
            label = f"{gid} (Human Approval)" if gate.get("human_approval") else gid
            lines.append(f'    {gid}{{"{label}"}}')
            for n in w.get("nodes", []):
                lines.append(f"    {n['id']} --> {gid}")
            prev_gate = gid
    lines += [
        "```",
        "",
        "## Wave Deliverables & Verification Gates",
        "",
        "| Wave | Specialists / Nodes | Mode | CLI / Sync Gate | Status |",
        "|---|---|---|---|---|",
    ]
    for w in dag.get("waves", []):
        node_names = ", ".join(f"`{n['id']}`" for n in w.get("nodes", []))
        gate = w.get("sync_gate") or {}
        gate_txt = f"`{gate.get('cli_command')}`" if gate.get("cli_command") else (gate.get("bar") or "Lead sign-off")
        lines.append(f"| **{w['title']}** | {node_names} | `{w.get('mode', 'single')}` | {gate_txt} | Pending |")
    lines.append("")

    abs_out = os.path.abspath(out_md_path)
    if not dry_run:
        parent = os.path.dirname(abs_out)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(abs_out, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines))

    return {
        "ok": True,
        "dry_run": dry_run,
        "dag": abs_dag,
        "board_md": abs_out,
        "wave_count": len(dag.get("waves", [])),
    }
