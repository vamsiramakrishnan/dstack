# Zero-Chrome 3D Cinema Engine (`cinema-scaffold` · `cinema-bundle` · `cinema-qa`)

Style-agnostic, full-window Three.js + Dual-FBO GLSL + procedural Web Audio runtime for interactive talks, explainers, and spatial narratives. **The engine owns rendering physics, timing, transitions, and cross-skill clocks — never a hardcoded house aesthetic.** Every visual world, lighting key, metaphor register, and typographic voice must be derived from the **user's query, subject domain, and references**.

## Mandatory Creation Sequence: Writing → Imagery → Design

1. **First — Deductive Causal Script (Zero Visuals Yet):** Write the step-by-step causal chain from first principles (`Base mechanism -> Boundary -> Next primitive -> Combined capability -> Bottleneck forcing next stage`). Use concrete domain nouns and verbs; never starve technical explanations into vague 4-word bumper-sticker metaphors.
2. **Second — Mechanistic 3D Imagery:** Invent physical/spatial mechanisms whose moving parts faithfully enact each beat's exact causal operation (never pick pretty props first and bend the writing to fit them).
3. **Third — Typographic, Spatial & Audio Design:** Compose `createOverlay({ text, sub, page })` (causal headline + crisp 1-line technical mechanism sub-copy in a 50–65ch widescreen column) with diegetic labels, lighting physics, and Dual-FBO transitions.

## Core Engine Capabilities (Neutral Primitives, Query-Driven Aesthetic)

1. **Zero Permanent Chrome + On-Demand Causal Ladder (`L`):** One full-window `<canvas id="stage">`, auto-hiding cursor (`body.idle`), and an empty `#ui` container. Causal Evolution Ladder (`L`, showing each chapter's `Solves → Unblocks` chain), overview grid (`O`/`G`), presenter notes (`N`), chapter jump (`[`/`]`), pause (`P`), help (`?`), mute (`M`), and blackout (`B`) appear only on demand.
2. **Query-Derived World, Lighting & Automatic GPU Eviction (`setupPhysicalWorld` · `createSunLight` · `park()`):**
   - Derive palette, lighting mood, and material language directly from the user's prompt and subject epistemology.
   - Cached `THREE.PMREMGenerator` IBL + `2048×2048` `PCFSoftShadowMap` ground physical surfaces, while engine-level `park()` automatically disposes GPU geometries, textures, and shadow maps outside a $\pm 2$-scene sliding window so 15–30 scene decks keep a flat VRAM footprint on desktop and mobile.
3. **Causal-Link Editorial Typography (`createOverlay` & `createTextPlane`):**
   - `createOverlay({ kicker, text, sub, bridge, page })` renders an aspect-adaptive, orphan-free orthographic Canvas2D pass *inside* `rtA`/`rtB` — pairing top-left `kicker` (`LAYER NN · SOLVES: ...`), main claim (`text`), concrete mechanism (`sub`), and bottom-left causal handoff (`bridge`: `UNBLOCKS: ... → NEXT: ...`) with zero HUD boxes or perspective blur.
   - `createTextPlane(opts)` places diegetic tokens, schemas, and instrument markings directly onto 3D surfaces inside the mechanism.
4. **Multi-Beat Choreography, Dual-FBO Transitions & Unified Studio Bus:**
   - 8 Dual-FBO GLSL shaders (`tear`, `fold`, `slam`, `portal-in`, `portal-out`, `wash`, `line`, `fade`) + `cinema_foley.js` + automatic `window.renderAt(t)` / `window.__essay` clock bus (`bin/vstudio verify-contract`, `seek-gate`, `render-mp4`).
5. **Deterministic WebGL QA (`cinema-qa`):**
   - Captures every `(scene, beat)` and mid-transition frame in Playwright WebGL, verifies `0` console/page errors, non-flat frames, and `cross_skill_bus_ok` (plus optional `--manifold <ref.json>`).

---

## CLI & Cross-Skill Workflow

```bash
CLI=scripts/dstack_cli.py

# 1. Verify unbroken multi-layer causal ladder (Solves -> Mechanism -> Unblocks -> Next Problem)
python3 -B "$CLI" ladder-check causal_ladder.md --query "<user query>"

# 2. Scaffold & bundle modular 3D cinema scenes (01_*.js .. NN_*.js) -> one zero-CDN HTML
python3 -B "$CLI" cinema-scaffold ./my_talk --title "<Query Title>"
python3 -B "$CLI" cinema-bundle ./my_talk --out ./my_talk.html

# 3. Run beat-by-beat WebGL + Cross-Skill Studio Bus QA (optionally pass --manifold <ref.json>)
python3 -B "$CLI" cinema-qa ./my_talk.html --out-dir ./qa_frames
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

For a simulated intervention in a 3D scene, declare `intervention: {label, initial, describe(enabled, state)}` on the scene definition. Its keyboard-accessible checkbox updates `state.intervention`. Compute the scene state from that value and the beat clock on every render, including seeks. Bind the geometry, annotation and accessible description to that calculation. The agentic-loop scene in `docs/agents-cinema.html#agentic-loop-2` retains a 14 cm error when feedback is disconnected, then corrects it when reconnected. `renderAt(t)` exports the selected scenario without controls.
