# Zero-Chrome 3D Cinema Engine (`cinema-scaffold` · `cinema-bundle` · `cinema-qa`)

Style-agnostic, full-window Three.js + Dual-FBO GLSL + procedural Web Audio runtime for interactive talks, explainers, and spatial narratives. **The engine owns rendering physics, timing, transitions, and cross-skill clocks — never a hardcoded house aesthetic.** Every visual world, lighting key, metaphor register, and typographic voice must be derived from the **user's query, subject domain, and references**.

## Core Engine Capabilities (Neutral Primitives, Query-Driven Aesthetic)

1. **Zero Permanent Chrome:** One full-window `<canvas id="stage">`, auto-hiding cursor (`body.idle`), and an empty `#ui` container. Presenter notes (`N`), overview grid (`O`/`G`), pause (`P`), help (`?`), mute (`M`), and blackout (`B`) appear only on demand.
2. **Query-Derived World & Lighting (`setupPhysicalWorld` + `createSunLight`):**
   - Derive palette, lighting mood (daylight, nocturnal, clinical studio, high-chroma graphic, archival, or custom shader), and material language directly from the user's prompt and subject epistemology (composing with `visual-essay-studio` Wave 0).
   - When 3D dielectric or metallic surfaces need realistic light-wrap and contact grounding, use `setupPhysicalWorld(scene, { preset, bg, fogDensity, envIntensity })` (`THREE.PMREMGenerator` IBL) and `createSunLight({ mapSize: 2048 })` (`PCFSoftShadowMap`) so materials don't render as unlit plastic.
3. **Composable Typography (`createOverlay` & `createTextPlane`):**
   - `createOverlay(opts)` renders an aspect-adaptive, pixel-locked orthographic Canvas2D pass *inside* `rtA`/`rtB` so Dual-FBO transitions tear/fold text cleanly without 3D perspective blur or mobile portrait clipping. Font family, weight, hierarchy, color, and alignment adapt to the query's voice.
   - `createTextPlane(opts)` places typography directly onto 3D surfaces inside the world when spatial/diegetic integration calls for it.
4. **Craft Coherence Over Unprompted Gimmicks:**
   - Commit coherently to the visual grammar chosen for the query rather than stacking unrelated effects or falling back to unprompted stock tropes disconnected from the brief. Let clear spatial/causal choreography carry the concept without redundant explanatory clutter.
5. **Multi-Beat Choreography & Dual-FBO Transitions (`beats` · `enterWith`):**
   - Pace `beats: [{ dur, hold, page, sfx, note }]` to match the query's rhythm (fast kinetic cuts vs slow contemplative camera glides).
   - Transition between scenes via 8 Dual-FBO GLSL shaders (`tear`, `fold`, `slam`, `portal-in`, `portal-out`, `wash`, `line`, `fade`) + procedural Web Audio foley (`cinema_foley.js`).
6. **Unified Cross-Skill Studio Bus (`window.renderAt(t)` + `window.__essay`):**
   - Every bundled HTML automatically exposes `window.deck` **and** the `visual-essay-studio` / `visual-essay` clock contract (`window.renderAt(t)`, `window.__essay`, `?p=0..1`, `?t=sec`, `?freeze=1`, `?orbit=yaw,pitch`, `data-essay-ready="1"`), enabling `bin/vstudio verify-contract`, `seek-gate`, `qa --orbit 32,16`, and `render-mp4` directly.
7. **Deterministic WebGL QA + Optional Reference Manifold (`cinema-qa`):**
   - Captures every `(scene, beat)` and mid-transition frame in Playwright WebGL, checks `0` console/page errors, non-flat frames, and `cross_skill_bus_ok`.
   - Pass `--manifold <project_or_ref_manifold.json>` only when scoring alignment against a user-chosen reference aesthetic ($T^+$/$T^-$).

---

## CLI & Cross-Skill Workflow

```bash
CLI=scripts/dstack_cli.py

# 1. Check concept alignment against the user's actual query (flags only unearned stock defaults)
python3 -B "$CLI" concept-check storyboard.md --query "<user query>" --presentation

# 2. Scaffold modular 3D cinema project & author scenes/01_*.js .. NN_*.js in parallel
python3 -B "$CLI" cinema-scaffold ./my_talk --title "<Query Title>"

# 3. Bundle cached Three.js + cinema_foley.js + cinema_engine.js + scenes/*.js -> one zero-CDN HTML
python3 -B "$CLI" cinema-bundle ./my_talk --out ./my_talk.html

# 4. Run beat-by-beat WebGL + Cross-Skill Studio Bus QA (optionally pass --manifold <ref.json>)
python3 -B "$CLI" cinema-qa ./my_talk.html --out-dir ./qa_frames
```
