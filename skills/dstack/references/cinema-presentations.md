# Zero-Chrome 3D Cinema Presentations (`cinema-scaffold` · `cinema-bundle` · `cinema-qa`)

For dynamic concepts, system evolutions, and keynote talks, **never trap the story inside static PowerPoint slide buckets or 2D dashboard cards**. Build a **full-window Three.js + custom GLSL + procedural Web Audio multi-beat cinema engine** modeled on the 8 core primitives of world-class interactive talks:

1. **Zero Permanent Chrome:** One full-window `<canvas id="stage">`, auto-hiding cursor (`body.idle`), and an empty `#ui` container. Presenter notes (`N`), visual overview grid (`O`/`G`), help (`?`), mute (`M`), and blackout (`B`) appear *only* when asked.
2. **Modular Per-Scene Engineering (Never One-Shot Monoliths):** Scaffold a project (`scenes/01_*.js .. NN_*.js`), assign **1 dedicated parallel subagent per 3D scene** so every scene gets custom GLSL shaders, `InstancedMesh` crowds, volumetric fog/lighting, and 2–3 dramatic beats, then bundle into ONE zero-CDN offline HTML via `cinema-bundle`.
3. **Multi-Beat Physical Choreography (`beats: [{dur, sfx, note}]`):** Pressing `→` / `Space` / Click steps through physical beats *inside* each 3D world (`state.at(b)` + continuous `state.sceneT` for live ticking counters) before transitioning out.
4. **Dual-FBO GPU Transitions (`enterWith`):** Outgoing Scene A renders into `rtA`, incoming Scene B into `rtB`, composited through 7 real-time GLSL shaders (`tear`, `fold`, `slam`, `portal-in`, `portal-out`, `wash`, `line`, `fade`).
5. **In-World HiDPI Typography (`createTextPlane`):** Render crisp headlines, italic highlights, live odometers, and optional PowerPoint selection bounding boxes (`selectionBox: true`) *directly inside WebGL space* so typography tears, folds, and enters 3D portals alongside geometry.
6. **Procedural Web Audio Foley (`cinema_foley.js`):** Zero external MP3s — filtered pink/brown noise sweeps, sub-thumps, and harmonic swells coupled to every beat (`click`, `snap`, `fault`, `verify`, `swell`) and transition (`tear`, `slam`, `portal-in`, `fold`, `wash`, `line`).
7. **Scale, Atmosphere & Unifying Visual Motif:** Use `InstancedMesh` (thousands of nodes, towering monoliths, cloud decks, real `FogExp2` + `ACESFilmicToneMapping`) instead of 5 flat 2D circles. Carry ONE unifying visual motif across the entire talk (e.g., PowerPoint selection handles colliding with monumental 3D physics).
8. **Beat-by-Beat Visual QA (`cinema-qa`):** Launch Playwright SwiftShader WebGL to capture **every `(scene, beat)` AND mid-transition shader frame** into `cinema_qa_sheet.jpg`, verify zero console errors and non-flat pixel variance, and inspect every frame via `view_file` before shipping.

---

## CLI Workflow

```bash
CLI=scripts/dstack_cli.py

# 1. Scaffold modular 3D cinema project (one scene file per parallel subagent)
python3 -B "$CLI" cinema-scaffold ./my_talk --title "Evolution of Agents"

# 2. Fan out parallel subagents to author scenes/01_*.js .. 07_*.js independently
#    Each scene calls window.__CINEMA_SCENES__.push({ id, title, enterWith, beats, create({ THREE, createTextPlane, foley }) })

# 3. Bundle cached Three.js + cinema_foley.js + cinema_engine.js + scenes/*.js -> one zero-CDN HTML
python3 -B "$CLI" cinema-bundle ./my_talk --out ./my_talk.html

# 4. Run beat-by-beat + mid-transition Playwright WebGL QA and inspect cinema_qa_sheet.jpg via view_file
python3 -B "$CLI" cinema-qa ./my_talk.html --out-dir ./qa_frames
```
