---
name: dstack
description: 'Use when directing a product UI, editorial cover, playable 3D presentation, keynote or visual essay in Antigravity. Turn a brief or existing design into alternative directions, synthesize 1P world media, compare rendered evidence, and apply scoped revisions. Do not use for pure backend implementation or bug fixes without a visual deliverable (use pstack).'
metadata:
    author: visual-essay-studio
    version: 7.2.0
license: MIT
compatibility: "Python >=3.12 and Pillow. Visual capture and WebGL Orbit-Proof QA use Playwright and Chromium. Advanced layout and 3D bundling use Node >=20 and installed JS dependencies. Live 1P Google model calls (--backend gemini or --gemini-model) require an available endpoint and spend allowance."
---

# dstack

Start with the audience, their task or question, and what they should see change. Reuse decisions the user has already made. Show one small proof of the next consequential choice. If the brief specifies an exact direction, start with its first reviewable render.

| Surface | First proof | Ask the designer to judge |
|---|---|---|
| Operate | A real task with pending, failure, and recovered states | Which decision can the operator make here? |
| Read | A passage with its figure at reading width and on a phone | Where does the explanation become hard to follow? |
| Persuade | Opening claim, supporting evidence and the cut between them | Which piece of evidence makes the claim believable? |
| Experience | One playable 3D world or beat with a visible before and after | What does the visitor discover by orbiting, zooming, or acting? |

## Active Sibling-Skill Delegation

For presentations, concept explainers, or visual essays, prefer gesture-explorable **Playable 3D Worlds** over static slide walls and compose directly with sibling skills:
- **3D Worlds & Studio Bus**: Load `visual-essay-studio` (`visual_essay_sdk`) + `modern-web-guidance`; bundle via `cinema-scaffold` / `cinema-bundle` and verify `+32°/+16°` parallax via `cinema-qa`.
- **1P PBR, Cycloramas, Video & Sound**: Load `essay-gemini-art-director` + `world-media` (`--backend local` offline default; `--backend gemini` for Nano Banana 3 PBR/domes, Gemini Omni 1.2 Flash loops, and `-20 LUFS` Lyria stems).
- **Spatial Tactics & Archives**: Load `essay-tactic-composer` to graft SVG leader-pin callouts, archival match-cuts, and accessible `.scene-intervention` counterfactual controls onto one shared `window.renderAt(t)` / `window.__essay` clock.

## 4 Native Studio Loops

1. **Propose.** Define the causal claim, interaction or brand element that must survive (`ladder-check`, `concept-check --technical`). Use `reframe + sharpen` or `subject-epistemology` when the premise is unclear. For open briefs or web layouts, show two or three labeled alternatives (`pitch-worlds`, `dream-web`, `genome evolve`) with different treatments of the same facts, or distill reference plates into `dna extract` before running `collide --mode world`.
2. **Choose.** Compare structure, crop, mechanism, or reading order (`comp-sheet`, `blind-pack`, `read-proof`). Capture the designer's choice, reason, region, and scope (`asset` vs `series`). Seek explicit evidence before generalizing one local rejection into a global preference.
3. **Build.** Render the chosen proof at delivery size. Transmute selected web studies (`transmute-web`) or bind meaningful 2D/3D tokens (`<style id="dstack-tokens">`) to source components, lighting, or PBR layers (`world-media`, `shoot`, `cinema-bundle`, `sandwich`). Let the reader toggle an input (`intervention` / counterfactual) and see its consequence from the same underlying data.
4. **Revise.** Save the render as an Antigravity image artifact or project pin-up (`comp-sheet --manifest`) for regional direction. Propose a hash-verified candidate (`revise`), auto-mask regions via `perceive --mode segment` if needed, inspect the local change against protected neighbors (`rebake --regions`, `pixel-diff`), then promote or roll back (`accept-revision`, `undo-revision`).

## Native Medium Split

Keep factual labels, numbers, controls, 3D geometry, and time in HTML, SVG, WebGL, or source data. Use Google generative media for material grain (Sobel or `perceive --mode normals` PBR maps), 360° lighting enclosures, atmospheric video textures, illustration (`shoot`, `atelier-world`), or editable raster layers (`decompose`, `svg-layer`). Test responsive states and keyboard/touch controls before visual polish.

## Reference Routing

| Need | Load |
|---|---|
| First-party model access, cost, region comments, or Antigravity `/swarm` handoffs | [Antigravity workflows](references/workflows.md) |
| Lock causal writing first, pitch directions, or ask a cold reader about a frame | [Concept-first direction](references/concept-first.md) |
| Choose surface controls (`operate`/`read`/`persuade`/`experience`) or audit an app | [Product modes and steering](references/product-modes-and-steering.md) |
| Dream non-box web studies (`dream-web`) and transmute to WCAG SVG/DOM (`transmute-web`) | [Image-first web transmutation](references/image-first-web.md) |
| Apply a regional change to editable 2D/3D HTML tokens (`dstack-tokens`) or a series | [Scoped revisions and runnable example](references/scoped-revisions.md) |
| Playable 3D Worlds, gestures, SVG spatial pop-up pins, `world-media`, and interventions | [Cinema presentations](references/cinema-presentations.md) |
| Compare alternative directions or fan out independent layers (`plane-swarm`) | [Blind proof and compositing playbooks](references/playbooks.md) |
| Layer extraction, alpha, `dna extract`, `shoot`, `perceive`, protected `rebake`, `taste`/`jury` | [Living Darkroom](references/living-darkroom.md) |
| Set code and image responsibilities or evolve parallel forks (`B=3.0`) | [Genome and harness](references/genome-and-harness.md) |
| Interpret Tier 0 hard requirements and Tier 1 presets (`chromatic-poster`, `atelier-world`) | [Rubrics](references/rubrics.md) |
| Break a repeated rejection streak (`attack-the-premise`, `correct`, `reflect`) | [Critique mechanisms](references/mechanisms.md) |

## CLI Toolkit

Run `python3 scripts/dstack_cli.py --help` from the installed `dstack` skill. Load subcommand `--help` on demand.

- **Direction, Cold Read & Scoped Revisions**: `ladder-check`, `concept-check`, `pitch-worlds`, `dream-web`, `transmute-web`, `genome evolve`, `comp-sheet`, `blind-pack`, `blind-lint`, `read-proof`, `grade-ab`, `revise`, `accept-revision`, `undo-revision`.
- **Playable 3D Worlds, World Media & Layout Gates**: `world-media`, `cinema-scaffold`, `cinema-bundle`, `cinema-qa`, `dom-audit --responsive --a11y`, `gate-render`, `contrast`, `safe-zone`, `pixel-audit`, `pixel-diff`, `rebake`.
- **Optical Darkroom, Atelier Shoot & Taste Evidence**: `dna extract`, `collide`, `shoot`, `perceive`, `crop-cell`, `matte`, `decompose`, `svg-layer`, `relief`, `sandwich`, `three-stage`, `deck`, `clay-bake`, `taste`, `jury`, `diversity-check`, `lint-critique` (`--unslop`), `ledger`.

## 4 Reverse Lessons for /pstack

Share the causal claim, the candidate renders, the reason and scope of the human selection, and the locked source regions/tokens. Export verified decisions via `ledger <file> export-tsv` and unify playback clocks via `window.renderAt(t)` + `window.__essay`.

## Studio Gotchas

Offline-capable commands (`world-media`, `dream-web`, `transmute-web`, `read-proof`, `rebake`, `dna extract`, `shoot`, `perceive`, `relief`) default to `--backend local`; pass `--backend local` explicitly on legacy `auto` commands (`taste`, `jury`) during offline runs, and record actual provider, model, and usage whenever live Gemini endpoints are invoked. Visually inspect default, `+32°/+16°` orbited, and mobile renders via `view_file` before delivery.
