# Sub-Skill: Explorable 3D Diorama Worlds, Multi-Medium PBR Craft & Parallel Native Set-Building

Pure-code Three.js written blind by an LLM turns tacky (neon glows, glossy CG plastic, untextured `ConeGeometry` mountains). Conversely, pasting finished `Nano Banana 3` pictures onto flat `PlaneGeometry` billboards achieves taste but **fails exploration** — the viewer is only watching a sprite move in front of a static 2D image.

This sub-skill separates **Layer 1 rigid craft invariants**, **Layer 2 typed `medium` parameters**, and **Layer 3 optional named preset skins** so both playful tactile worlds and stark physical/architectural worlds stay genuinely explorable, 360°-volume 3D dioramas built in parallel via **Antigravity Native Subagent Set-Builder fan-out**.

---

## 1. Mode Router (Wave 0 Gate — Choose BEFORE Any Spec or Code!)
Never force hardware-explainer chrome onto a poetic, geological, or narrative visual essay:
- **Mode A · Explorable 3D Story World** (*Earth & ocean science, architecture, history, ecology, biography, children's wonder*): Full-bleed **true 3D miniature worlds** built from `Nano Banana` **PBR material swatches** (`albedo + derived normal + bounded roughness`) matched to the chosen **`medium`** axis + **telephoto cinema framing** + **real-time drag-to-orbit 3D exploration & clickable 3D prop inspection**. **STRICTLY BAN**: flat static-image background posters, stationary pedestals, left slide-deck sidebars, Mode B `.hud-telemetry` blocks, `p5.js` diagram plaques, and SVG callout pin boxes.
- **Mode B · Mechanical / System Explainer** (*compilers, harnesses, protocols, optics, music theory, economics*): Core-machinery 3D assembly + diegetic `4A` `p5.js` cutaway faceplates + `mechanisms.md` + `K52` Break-It counterfactuals.

---

## 2. Layer 1 · Universal Quantitative Invariants & Anti-Tacky Refusal Laws (Rigid)
Every Mode A world, regardless of `medium`, MUST satisfy every floor below:
1. **Zero Flat-Poster Fake Worlds (HARD RULE)**: NEVER construct a hero scene by pasting a finished `Nano Banana` scene image onto a flat `PlaneGeometry` billboard and sliding a sprite in front of it. Use `Nano Banana` renders as **3D set-design blueprints** and **macro material swatches** to clothe **real, multi-sided, 360°-explorable 3D meshes**.
2. **Zero Blind Untextured Primitives**: Never leave raw untextured `ConeGeometry` mountains, plain `SphereGeometry` clouds, or flat-colored boxes. Sculpt multi-part, displaced, beveled organic or architectural geometry (`LatheGeometry`, `TubeGeometry`, noise-displaced terrain/cutaways, beveled extrusions) wrapped in **multi-channel PBR textures**.
3. **Multi-Channel PBR Relief & Zero Neon/Plastic**: Ban `AdditiveBlending` cyan/magenta glow sprites, glossy `MeshPhongMaterial` spheres, and garish neon gradients. Every surface requires **`SRGBColorSpace` albedo + `THREE.NoColorSpace` Sobel `normalMap` + bounded `roughnessMap`** (`bin/vstudio materials`) so real micro-relief catches light cleanly without CG plastic sheen.
4. **Restraint, Contrast & Clock Discipline**: Maintain `calm_ground_ratio >= 0.55`, `accent <= 2%`, DOM/HUD contrast `>= 4.5:1`, `0px` horizontal overflow (`1440×900` & `390×844`), `0` text overlaps, and deterministic `window.renderAt(t)` (`M50 <= 0.6`, `M51 = 0`).
5. **Telephoto Cinema Framing & Calibrated Lighting**: Never fly a `50°–60°` wide-angle camera down a straight Z-tunnel. Use a **telephoto miniature lens (`24°–30°` FOV)** with real `PCFSoftShadowMap` shadows and calibrated studio key/fill + localized miniature practical lamps (inside caves, vents, craters, or lanterns).
6. **Zero Mismatched Sci-Fi Glass HUDs**: Never float glowing blue glassmorphism docks over Mode A dioramas. Use matte archival HUD tabs matched to the stage's medium polarity, `1px` hairline ink borders, and quiet typography.
7. **360° Explorability & `+32° / +16°` Orbit Proof**: Users can seamlessly **scroll / play the story rail** OR **click-drag anywhere on the canvas to orbit (`±55°` yaw, `±30°` pitch) & zoom**, and **click real 3D props** (raycasted `interactables`) to inspect them with quiet field notes.

---

## 3. Layer 2 · Mode A `medium` Parameter Axis (1 Clear Default + 4 Typed Alternatives)
Select **one** `medium` in Wave 0 so material physics match the subject—never let dark obsidian hydrothermal vents, bronze astrolabes, or Brutalist concrete worlds accidentally inherit wool yarn or clay dinosaur toes:

| `medium` Value | Surface & PBR Profile | Ideal Subject Domains |
|---|---|---|
| **`tactile-craft`** *(Default)* | Matte `roughness: 0.85–0.98`, `metalness: 0.0`, `MeshPhysicalMaterial` Charlie fabric `sheen: 0.75–0.95` on knitted yarn & needle-felt + finger-pressed clay & balsa wood. | Storybooks, children's wonder, natural history fables, cozy ecological journeys. |
| **`architectural-stone-timber`** | Honed limestone, weathered concrete, charred cedar, stratified slate, matte lime plaster (`roughness: 0.78–0.95`, `metalness: 0.0`) with crisp crevice/pore Sobel normals. | Brutalist architecture, bridges, dams, archaeological ruins, tectonic strata. |
| **`cast-glass-metal`** | Refractive blown/cast glass (`transmission`/`ior`), brushed bronze/brass/iron (`metalness: 0.82–0.95`, `roughness: 0.22–0.48`), or fractured volcanic obsidian paired with matte mineral basalt (`roughness: 0.82–0.95`). | Deep-sea hydrothermal vents, bronze astrolabes, optical benches, precision horology. |
| **`ceramic-paper`** | Unglazed bisque porcelain, folded cotton rag, cut-paper strata, subtle mineral glaze (`roughness: 0.75–0.96`, `metalness: 0.0`) with paper-tooth normal relief. | Museum vessels, botanical anatomy, origami/topographic reliefs, culinary/craft essays. |
| **`field-grid-table`** | Procedural spatial lattice / dot-contour tabletop field (`window.renderAt(t)` elevation & density coupled to primary physical variable) paired with physical marker specimens. | Parametric landscapes, acoustic/wave lattices, demographic & orbital distributions. |

---

## 4. Layer 3 · Named Preset Skins (Explicitly Optional Examples `e.g.`)
- **e.g., *Wes Anderson / Clangers wool-felt*** (`medium: tactile-craft`): `3500K` studio tabletop tungsten, chunky knitted wool, sage/ochre needle-felt hills, tiny silver rain-wires, balsa wood frames, and clay dinosaur toes — use when the subject invites stop-motion fable craft, **never** as a default over dark mineral, industrial, or maritime subjects.
- **e.g., *GridPlayground Field-Grid*** (`medium: field-grid-table`): Dark or archival matte tabletop calibrated to `procedural-field-grid` contours where every grid node responds deterministically to `window.renderAt(t)`.

---

## 5. Strategic `Nano Banana 3` -> Explorable 3D World Pipeline (4 Steps)
1. **Step 1 · Lock `style_bible.png` + Concept Set Blueprints (Zero Code First)**:
   - Generate ONE master `Nano Banana 3` Style Bible (`<project>/assets/style_bible.png`) locking the selected **`medium`**, studio lighting, and palette. Extract exact hex tokens programmatically via PIL.
   - Generate style-locked `Nano Banana 3` concept blueprints (`ImagePaths: [style_bible.png]`) for each stage so every 3D builder sees the exact target silhouette and material juxtaposition—**never pasting those blueprints directly as flat scene posters**.
2. **Step 2 · Generate Seamless `Nano Banana 3` Macro PBR Swatch Atlas**:
   - Pass `style_bible.png` in `ImagePaths` to generate clean, flat-lit, orthogonal **macro material swatches** matching the chosen `medium` (e.g., knitted wool & terracotta for `tactile-craft`, board-formed concrete & cedar for `architectural-stone-timber`, basalt & brushed bronze for `cast-glass-metal`).
   - Process every swatch via `bin/vstudio materials <swatches...> --out src/assets/pbr` (`visual_essay_sdk.materials.batch_build_pbr`) to produce seamless `512×512` WebP **Albedo Maps** (`SRGBColorSpace`), derived **Sobel Tangent-Space Normal Maps** (`NoColorSpace`), and **Roughness Maps** (`NoColorSpace`).
3. **Step 3 · Parallel Native Subagent 3D Set-Builder Fan-Out (`N` Disjoint Stages)**:
   - Freeze `src/worldData.js` (continuous world coordinates `X`, 3D Catmull-Rom hero path, chapters, tabs, hotspot definitions) and `src/materials.js` (shared PBR texture + `medium`-appropriate material factory) once in the lead turn.
   - Launch **`N` parallel native `diorama_set_builder` subagents** in ONE `invoke_subagent` batch — each owning one disjoint module (`src/stages/stage1_*.js` .. `src/stages/stageN_*.js`) with:
     `export function createStage(ctx) -> { group, interactables, update(state) }`
   - Mount all `N` stages via `worldEngine.js` inside a continuous curved painted cyclorama dome (zero billboard seams from any orbit angle).
4. **Step 4 · Mandatory `+32° / +16°` 3D Orbit-Proof & Look-Dev Parity Gate**:
   - Capture default hero views (`?p=...`) AND **angled 3D orbit-proof shots (`?p=...&orbit=32,16`)** across key stages (`bin/vstudio qa index.html review/ --orbit 32,16`).
   - Visually inspect default, orbit-proof, mobile (`390×844`), and `style_bible.png` side-by-side via `view_file` verifying back-side volume, multi-channel PBR relief, `calm_ground_ratio >= 0.55`, `accent <= 2%`, `0px` overflow, `M50 <= 0.6`, and `M51 = 0`.
