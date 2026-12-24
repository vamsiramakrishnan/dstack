---
name: visual-essay-studio
description: 'Use when producing an interactive 2D or 3D visual essay, authoring a causal sequence, checking playback or exporting a film. Do not use for a single image, a product workflow or a standalone specification review.'
metadata:
    author: visual-essay-studio
    version: 8.3.0
license: MIT
compatibility: "Requires Node.js >=22, Python >=3.12 with Pillow and Playwright/Chromium. Optional: ffmpeg/ffprobe for MP4 encoding and motion/audio gates."
---
# Visual Essay Studio

Begin with one playable beat. Write what the reader expects, which input they can change and what visible result would challenge that expectation. Carry the same object, measurements and approved design details through the change. Show it at delivery size before committing to a full sequence.

## Choose an implementation

| Material or behavior the story needs | First proof | Next resource |
|---|---|---|
| A mechanism the reader must inspect from several angles | A simple mesh with a working input and an orbit capture | Cinema framing and multi-plane rendering |
| A quantified change or counterfactual | A control that updates the underlying facts and the scene together | Explainer syllogism and narration |
| A primary source or photograph | The source plate and an annotated crop at the same scale | Open-web photo overlays |
| A visual grammar already established in a project | One scene compiled from its four source specifications | The sibling visual-essay skill |

Use local scene code and existing assets first. For generated media, use an available first-party Google endpoint within the budget for that beat. Document provenance and register the image to its editable geometry and text.

## Produce and review

1. Determine what the subject, source material or existing design establishes. Inspect the current route with `bin/vstudio doctor`. Read the treatment-specific subskill below when the beat demands it.
2. For an open art-direction choice, show small studies of the same content. For a locked direction, show its first playable proof. Collect a comment on a region of a saved render. The sibling dstack skill handles blind comparisons and scoped revisions.
3. Freeze the facts, frame, named objects and master clock for the chosen treatment. A single author can implement the proof. For independent scene modules use the compiled roles and the shared `window.renderAt(t)` / `window.__essay` contract.
4. Test at the intended sizes, seek in both directions, inspect the result with explanatory copy hidden, and check keyboard and reduced-motion behavior for interactive work. For film exports run the applicable motion and audio gates on the encoded output.
5. Keep Tier 0 factual, accessibility and functional requirements explicit. Declare Tier 1 aesthetic thresholds in the project's taste specification when a measurable constraint serves an approved design.

## CLI and Python SDK
- **CLI**: `bin/vstudio {doctor|archives|match-cut|aesthetics|engines|kits|tactics|scaffold|materials|overlay|essay|verify-contract|qa|seek-gate|beat-grid|soundtrack|render-mp4|motion-gate|audio-gate|agents}`
- **Python SDK** (batch work into one call; `<skills>` is the folder that holds this skill): `PYTHONPATH=<skills>/visual-essay-studio/sdk/python python3 -B -c "from visual_essay_sdk import overlays, materials, qa, cinema, audio, contracts, agents; print(contracts.doctor()['ok'])"`
- **dstack presentations**: pages built by `dstack_cli.py cinema-bundle` expose `window.renderAt(t)`, `window.__essay` and `data-essay-ready="1"`, so `bin/vstudio verify-contract`, `seek-gate`, `qa --orbit 32,16` and `render-mp4` work on them directly.

## Gotchas
1. **One clock**: Wire every 3D, `p5.js`, archival match-cut, GSAP and DOM layer to `sdk/js/bus-runtime.js` (`window.renderAt(t)` and `window.__essay`) so `?p=` seeks and MP4 renders are deterministic.
2. **Probe before presets**: Don't apply wool felt, Ulm Bayer or warm-ivory cotton to a subject before running the Subject Epistemology Probe. Tier 0 requirements always hold; verify Tier 1 overrides with `dstack_cli.py pixel-audit --override`.
3. **Subagents and shareable previews**: Each file in `agents/` is the brief for one role. Give it to a separate agent, or in Antigravity run `bin/vstudio agents compile <role>` for each role you need and pass its fields to `define_subagent`. Antigravity cuts longer output, so do not compile every role at once. Deliver the self-contained HTML as an artifact available to the reviewer. Use the host's supported embed when available.
4. **Check `ffmpeg` and `THREE.NoColorSpace`**: Run `bin/vstudio doctor` in Wave 0. Set `THREE.NoColorSpace` on Sobel normal/roughness maps and `(1,0,1)` offscreen FBOs (`SRGBColorSpace` on albedos/renderers only).

## Subskills (open one when you need it)
| Sub-Skill (`subskills/...`) | When to Load | Real `bin/vstudio` Command |
|---|---|---|
| `subskills/metaphor-and-worlds.md` | When the subject or its visual treatment is still open | `bin/vstudio aesthetics` · `bin/vstudio archives` |
| `subskills/visual-option-interrogation.md` | When distinct visual directions need a human selection | `dstack_cli.py comp-sheet` · `diversity-check` |
| `subskills/open-web-photo-overlays.md` | 10 PD archives, 7 Mode C archetypes (`archival-match-cut`), `Gemini Omni` & `O1–O6` | `bin/vstudio archives` · `match-cut` · `overlay` |
| `subskills/cinema-framing-and-multiplane.md` | Mode A 3D dioramas, `medium` axis, PBR swatches & orbit-proof framing | `bin/vstudio materials` · `bin/vstudio qa --orbit 32,16` |
| `subskills/explainer-syllogism-and-narration.md` | Mode B `mechanisms.md`, `surface_finish` & `K52` Break-It counterfactuals | `bin/vstudio essay [validate\|compile\|gate]` |
| `subskills/p5-data-microscope.md` | Mode B `p5.js` `src/lenses/lens_*.js` faceplates | `bin/vstudio engines --pillar graphics` |
| `subskills/density-and-elements.md` | Mode B `surface_finish` FBO/grid shaders & `bus-runtime.js` wiring | `bin/vstudio scaffold` · `bin/vstudio verify-contract` |
| `subskills/agent-team-dag.md` | Which parts to give to parallel agents, and in what order | `bin/vstudio agents [list\|compile\|ctx-route]` |
| `subskills/six-pillar-engines.md` | Selecting 3D, spring, math, video, 2D, or timeline engines | `bin/vstudio engines` |
| `subskills/numbers-and-springs.md` | Translating adjectives to $\zeta$ springs & `localP <= 0.38` timing | `bin/vstudio beat-grid` · `bin/vstudio soundtrack` |
| `subskills/spatial-type-and-gestures.md` | Computed Z-split clearance, pin gutters & zero-hex CSS tokens | `bin/vstudio verify-contract .` |
| `subskills/video-mastering-and-qa.md` | Final QA stills, `render-mp4` and motion/audio gates | `bin/vstudio render-mp4` · `motion-gate` · `audio-gate` |
