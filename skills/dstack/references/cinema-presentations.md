# Playable 3D Worlds & 1P Generative Media Engine (`world-media` · `cinema-scaffold` · `cinema-bundle` · `cinema-qa`)

Style-agnostic, full-window Three.js + 1P Google Generative Media + Dual-FBO GLSL + Looping Lyria Web Audio runtime for **gesture-explorable, playable 3D presentations, concept explainers, and spatial narratives**. **The engine owns 3D exploration physics, 1P material/video/audio binding, spatial pop-up typography, transitions, and cross-skill clocks — never a hardcoded house aesthetic.** Every visual world, lighting key, metaphor register, and typographic voice must be derived from the **user's query, subject domain, and references**.

## Why Playable 3D Worlds (and Active Sibling-Skill Composition) Beat Slide Clickers

1. **Active Sibling-Skill Bridges (Not Passive Prose):**
   - `dstack_media.py` (`dstack_cli.py world-media`) directly imports `visual_essay_sdk.materials.batch_build_pbr` from `visual-essay-studio` and invokes `essay-gemini-art-director`'s 1P Google media stack (`gemini-nano-banana-3`, `gemini-omni-1.2-flash`, `lyria-3-clip-preview` / `lyria-3.5`).
   - Always call `lookup_skills(["visual-essay-studio", "essay-gemini-art-director", "modern-web-guidance"])` on turn 1 when building any 3D presentation or explainer.
2. **Conflict-Free 3D Gesture Multiplexer (Explore Inside vs Fly Between Worlds):**
   - **Inside Any 3D World:**
     - **1-finger drag / Left-mouse drag (central `9%..91%` zone):** Smooth spring-damped 360° spherical orbit (`±168°` yaw, `-24°..+52°` pitch, floor-clamped).
     - **Mouse wheel / Trackpad pinch / 2-finger pinch:** Macro-to-wide 3D dolly zoom (`0.40×` close-up on Nano Banana 3 Sobel PBR grain up to `2.35×` full diorama view).
     - **Right-drag / `Shift+drag` / 2-finger midpoint drag:** 3D target pan across the bench or horizon.
     - **Tap / Click (`< 8px`):** `THREE.Raycaster` actuates 3D mechanism hotspots, counterfactual stress-tests (`state.play.counterfactual`), or the in-world **3D Causal Exit Portal (`NEXT →`)** — never hijacked for accidental PowerPoint slide-advance!
     - **Double-click / Double-tap / `[R]`:** Smooth spring reset to hero camera framing.
   - **Moving Between 3D Worlds Without Gesture Collision:**
     - **Left/Right `9%` Bezel Edge-Swipe** (mobile/touch), **Desktop 2-Finger Horizontal Trackpad Flick** (`|deltaX| > max(44, |deltaY| * 2.2)`), **Clicking the In-World 3D `NEXT →` Causal Bridge Portal**, **Bottom Tactile `#world-dock`**, or **`←` / `→` / `[` / `]`**.
3. **1P Generative Media Integration (`window.__DSTACK_MEDIA__`):**
   - **Nano Banana 3 PBR Relief, Cutout Plates & 360° Cycloramas:** Generates a cohesive `style_bible.jpg`, 4–8 orthographic macro material swatches compiled into seamless `albedo` (`THREE.SRGBColorSpace`) + tangent-space `normal`, `roughness`, `depth`, and crevice `_ao` maps (`THREE.NoColorSpace`) via `visual_essay_sdk` or perception extraction, shadow-casting RGBA `plates`, and smoothstep-wrapped 360° panoramic cyclorama domes (`SphereGeometry`, `BackSide`, up to 2K) with `bundle_mode: "assets"` support so 360° orbiting never hits empty void edges.
   - **Gemini Omni 1.2 Flash Live `THREE.VideoTexture` Portals:** Generates crossfade-looped muted WebM fluid/caustic/condenser textures (`createOmniPortal` / `createOmniVideoTexture`) mounted inside 3D optical lenses, glass sandboxes, and dream condensers.
   - **Looping Lyria Soundscapes (`cinema_foley.js` v7.0):** Generates instrumental stems via `lyria-3-clip-preview` / `lyria-3.5`, crossfade-mastered to `-20 LUFS`, played through a dual-deck Web Audio `AudioBufferSourceNode` (`loop = true`) with a zoom-coupled `BiquadFilterNode` + spatial micro-foley.
4. **Dynamic 3D-Projected Spatial Pop-Up Typography (`#spatial-pins`):**
   - Instead of static top-left slide paragraphs, `def.hotspots = [{ id, pos: [x,y,z], beat, badge, label, title, body, bridge, playKey, actionLabel }]` projects live 3D beacons onto the active mechanism.
   - Clicking a 3D part or beacon focus-dollies the camera toward `(x, y, z)`, actuates the beat or counterfactual, and springs open an architectural callout card tethered by a `1px` `45°` SVG `<polyline>` directly to `(x, y, z)` (auto-flipped away from center so it never occludes the 3D action).
5. **Checking playback with `cinema-qa`**
   - QA checks browser errors, flat frames and the playback API. A loaded texture that Chromium cannot decode fails QA even if the server returned HTTP 200. Check `console_errors` for the filename.
   - For sampled scenes, QA compares the same beat at `(0°,0°)` and `(32°,16°)`. Dragging, zooming and `setOrbit` all preserve the selected beat. The `same_beat` field in each orbit result catches older bundles that silently advance during capture.
   - Pixel differences measure the visible response to a camera change. Inspect the paired frames for actual depth and occlusion. Lighting or background changes can also move the score.

---

## CLI & Cross-Skill Workflow

```bash
CLI=scripts/dstack_cli.py

# 1. Lock & verify the causal writing spine first (Solves -> Mechanism -> Unblocks -> Next Problem)
python3 -B "$CLI" ladder-check causal_ladder.md --query "<user query>"

# 2. Generate cohesive 1P World Media Kit (Nano Banana 3 PBR + 360° Domes + Omni Video + Lyria Loops)
python3 -B "$CLI" world-media ./my_world --spec ./media_spec.json

# 3. Scaffold & bundle modular Playable 3D World scenes (01_*.js .. NN_*.js + media_bundle.js) -> zero-CDN HTML
python3 -B "$CLI" cinema-scaffold ./my_world --title "<Query Title>"
python3 -B "$CLI" cinema-bundle ./my_world --out ./my_world.html

# 4. Run WebGL + +32°/+16° 3D Orbit-Proof + Cross-Skill Bus QA (plus view_file Art-Director pin-up!)
python3 -B "$CLI" cinema-qa ./my_world.html --out-dir ./qa_frames
```

## Author evidence and interventions

The Markdown `deck` command selects the slide from its contents. Arrows describe a graph. A pipe-delimited Markdown table displays the author's values. A plain section displays its text. The legacy `data-contour` directive accepts the same table or a `metric` annotation.

For a comparison, write the question and each case. The selector presents the first column as the choices. Each choice reveals the values from its own row. State whether the values are measurements, model estimates or predictions in the lead or presenter notes.

```markdown
## What changes when the sample grows?
<!-- counterfactual: Which quantity doubles? -->
At fixed liquid water content:

| Input | Change in water mass |
| --- | --- |
| Sample volume | Twice as much |
| Cube edge | Eight times as much |
```

For a simulated intervention in a 3D scene, declare `intervention: {label, initial, describe(enabled, state)}` on the scene definition. Its keyboard-accessible checkbox updates `state.intervention`. Compute the scene state from that value and the beat clock on every render, including seeks. Bind the geometry, annotation and accessible description to that calculation. The agentic-loop scene in `<project>/docs/agents-cinema.html#agentic-loop-2` retains a 14 cm error when feedback is disconnected, then corrects it when reconnected. `renderAt(t)` exports the selected scenario without controls.

## Wordless & Diegetic Exploration (`ui: "diegetic"`)

When a 3D film or world can teach directly through physics, silhouette, shadow, sound, and tactile reaction, set `"ui": "diegetic"` inside `<project>/manifest.json`:

1. **Zero Resting Text Clutter:** Canvas header labels, SVG spatial callout cards, `"Next ->"` floating pills, and bottom-right checkbox panels stay suppressed so 100% of the frame breathes. The bottom dock compresses to quiet chapter dots plus icon-only reset (`R`), audio (`M`), and opt-in Field Notes (`I`).
2. **Direct Sculptural Play (`registerInteractive`):** Register clickable 3D parts via `registerInteractive(obj, { id, kind: 'counterfactual' | 'mechanism', hoverScale, sfx, onClick })` so hovering draws the subtle `#diegetic-reticle` ring, scales clickable contours gently (`state.hoverId`), and clicking actuates geometry plus panning Web Audio foley.
3. **Physical In-World Switches (`createDiegeticSwitch`):** Mount tactile brass-and-obsidian rocker switches directly on plinths, sills, or desert floors via `createDiegeticSwitch({ id, position, rotationY, style })` so viewers flip interventions (`state.intervention`, or `[X]`) inside the world itself instead of clicking HTML forms.
4. **Opening Parallax Settle:** On world entry, the camera sweeps a quiet `6.5°` arc over `1.35s` to signal 3D depth wordlessly before releasing control on drag or zoom (`qaHold` frames remain locked at `0°`).

To exercise an authored mechanism from a capture script, use `deck.triggerHotspot("gear")` with its registered ID or `deck.triggerHotspot(0)` for the first registered part. Both run the same action as a tap. An unknown ID returns `null` without changing the scene.

## Photorealistic Optics & External Assets (v7.5.0)

1. **External Asset Bundling (`bundle_mode: "assets"`):** Set `"bundle_mode": "assets"` in `<project>/media_spec.json` (default remains `"inline"`) to emit a compact `<project>/media_bundle.js` referencing files under `<project>/assets/` instead of huge base64 data URIs. `cinema-bundle` syncs the sibling `<project>/assets/` tree alongside the output HTML, and `cinema-qa` serves that folder over a temporary local HTTP server. For manual playback, serve the output directory over HTTP so WebGL can read the textures. Choose `inline` for a standalone HTML file.
2. **Tileable materials.** With `--backend gemini`, set `"pbr_size": 1024` and `"pbr_perception": true` to build WebP albedo plus PNG normals, estimated depth, roughness and ambient occlusion. Depth estimates are relative and carry no physical units.
3. **Lighting and cutouts.** A dome supplies a WebP environment texture for `PMREMGenerator`. Set the requested dimensions to `[2048, 1024]` for a 2K dome. With `--backend gemini`, `"plate_perception": true` requests relief maps for the cutouts. The runtime tracks decoding so QA can detect an unreadable texture even when the server returned HTTP 200.
4. **AgX Tone Mapping & Postprocessing (`runtime/cinema_engine.js`):** The Three.js r187 runtime defaults to `THREE.AgXToneMapping`, `16×` texture anisotropy, `THREE_ADDONS.RoundedBoxGeometry`, half-resolution `GTAOPass` (skipping transparent/cyclorama/plate quads), alpha-cutout-aware `BokehPass` DOF with dynamic target focus, `UnrealBloomPass`, `CinemaOpticsShader` (`uContrast`/`uSaturation`), `SMAAPass`, `OutputPass`, and `transmissionResolutionScale = 0.5`.

## Rebuilding a media kit

Edit the prompt in `media_spec.json` and rerun `world-media`. The builder checks each request and the saved file hashes in `<project>/assets/world_media_manifest.json`. A changed swatch rebuilds its material maps. A missing plate map can be repaired from the saved cutout. Switching between `inline` and `assets` reuses matching images. Use `--force` to rebuild everything.

**Cost on upgrade.** Older manifests lack input hashes. The first rebuild with `--backend gemini` can regenerate the entire kit and incur charges. The default local backend runs offline. Local video requires FFmpeg with the `libvpx-vp9` encoder. If a requested asset fails, the command returns a nonzero exit code and lists the affected assets in `errors`. Resolve those errors before bundling.
