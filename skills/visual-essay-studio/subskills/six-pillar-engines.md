# Sub-Skill: 6-Pillar Engine Router & Silent-Failure Guardrails

Query engines offline: `bin/vstudio engines [--pillar depth|bounce|equations|video|graphics|editing]`. Assign **at most 1 engine per visual plane**, stepped from **one master clock** (`window.renderAt(t)` / `?p=`).

## 1. Six Pillars
| Pillar | Primary Engines | Deterministic Clock Hook & Silent-Failure Guardrail |
|---|---|---|
| **Depth** | `Three.js` (`esbuild` zero-CDN), `R3F`, headless `Blender` (`blender -b --factory-startup -P` → `.glb`), `Babylon.js 8` | Set `outputColorSpace = SRGBColorSpace` + `NoToneMapping` (use `THREE.NoColorSpace` on PBR normal/roughness & FBOs); dynamically tighten `camera.near` on macro zooms; verify non-intersection in Blender Python before export. |
| **Bounce** | `GSAP` (`ScrollTrigger`, `Flip`), `anime.js`, `Motion`, `src/springs.js` | Pause internal tickers in capture mode (`gsap.globalTimeline.pause(); .time(t)` / `timeline.seek(t*1000)`); use closed-form $\zeta$ springs for `renderAt(t)`. |
| **Equations** | `Manim` (`ManimCommunity/manim`), `Motion Canvas` | Render self-animating proofs/state machines to transparent `.webm`/`.mp4` or port parametric curves synced to `timing.json`. |
| **Video** | `bin/vstudio render-mp4` (`image2pipe`), `Remotion`, `Mediabunny`, **1P Google Media ONLY** | Render frames `0..N-1` (never duplicate frame `N` on loops). **Strictly 1P Google models (`Veo 3.1`, `Nano Banana`, `Gemini Omni Flash`, `Lyria`)** — zero Wan/Hunyuan/LTX/Sora/Runway/Kling. |
| **Graphics** | `p5.js` (instance mode `noLoop()`), `PixiJS v8`, `Lottie`, `8 fps Rough.js` | `p.noLoop(); p.randomSeed(s); p.redraw()` from `renderAt(t)` (`p5.js` Data-Microscope Lenses); `app.ticker.stop()` (Pixi); `anim.goToAndStop(t*1000, true)` (Lottie). |
| **Editing** | `Theatre.js`, `bin/vstudio beat-grid`, `librosa` / `faster-whisper`, `FFmpeg` | `sheet.sequence.position = t`; `freezedetect=n=-60dB:d=0.5` + post-AAC `ebur128=peak=true` (`<= -2.0 dBTP`). |

## 2. esbuild Zero-CDN Bundling Rules
- Inline bundled JS safely using a **replacement callback**: `html.replace('/*__BUNDLE__*/', () => code.replace(/<\/script>/gi, '<\\/script>'))` (never raw string replacement, which corrupts `$&` inside minified Three.js/GSAP!).
- Set `window.__ready = true` only after `document.fonts.ready`, procedural `<canvas>` textures, and `.glb` buffers resolve.
