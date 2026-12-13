---
name: dstack
description: 'Use when directing a product UI, editorial cover, playable 3D presentation, keynote or visual essay in Antigravity. Turn a brief or existing design into alternative directions, synthesize 1P world media, compare rendered evidence, and apply scoped revisions. Do not use for pure backend implementation or bug fixes without a visual deliverable (use pstack).'
metadata:
    author: visual-essay-studio
    version: 7.5.0
license: MIT
compatibility: "Python >=3.12 and Pillow. Visual capture and WebGL Orbit-Proof QA use Playwright and Chromium. Project specs (`spec`, `jury --spec`), advanced layout and 3D bundling use Node >=20; the spec tools come from the visual-essay skill installed alongside. Live 1P Google model calls (--backend gemini or --gemini-model) require an available endpoint and spend allowance."
---

# dstack

Turn a brief into a few rendered alternatives, let the designer choose, build the choice at delivery size, and revise it one region at a time without losing decisions already made.

Start with the audience, their task or question, and what they should see change. Reuse decisions the user has already made. Show one small proof of the next decision that matters. If the brief already fixes a direction, start with its first reviewable render.

| Surface | First proof | Ask the designer |
|---|---|---|
| Operate | A real task with pending, failure and recovered states | Which decision can the operator make here? |
| Read | A passage with its figure at reading width and on a phone | Where does the explanation become hard to follow? |
| Persuade | The opening claim, its evidence and the cut between them | Which piece of evidence makes the claim believable? |
| Experience | One playable 3D world or beat with a visible before and after | What does the visitor discover by orbiting, zooming or acting? |

## The loop

1. **Propose.** Name the claim, interaction or brand element that must survive (`concept-check --technical`, `ladder-check`). If the premise is unclear, use `reframe + sharpen` or `subject-epistemology`. For an open brief or a web layout, show two or three labelled alternatives that treat the same facts differently (`pitch-worlds`, `dream-web`, `genome evolve`). To ground a series in reference images, run `dna extract`, then `collide --mode world`.
2. **Choose.** Compare structure, crop, mechanism or reading order side by side (`comp-sheet`, `blind-pack`, `read-proof`). Record the choice, the reason, the region and the scope (one `asset` or the whole `series`). Ask for more evidence before turning one local rejection into a global preference.
3. **Ground.** Write the project's spec from the chosen direction and its reference images: `spec draft <project> <refs> --brief "<the user's words>"` measures the references into draft `aesthetics.md`, `design.md` and `taste.md`. Ask the user for the four `intent.*` rows, write the stage direction and type rows from the brief, and get each file approved. See [Project spec](references/project-spec.md).
4. **Build.** Render the chosen proof at delivery size. Turn a chosen web study into tokens, masks and a DOM scaffold with `transmute-web`, or bind design tokens (`<style id="dstack-tokens">`) to source components, lighting or PBR layers (`world-media`, `shoot`, `cinema-bundle`, `sandwich`). When an input drives the story, let the reader change it and see the consequence computed from the same data. Judge every render with `jury <render> --spec <project>`: it fails measured rules with their values and lists the eye rules a reviewer must judge. Then close the loop with fresh reviewers: `review pack`, `merge`, `resolve`, `status` ([Review loop](references/review-loop.md)).
5. **Revise.** Save the render as an Antigravity image artifact or a pin-up (`comp-sheet --manifest`) to collect regional comments. Create a hash-checked candidate with `revise` (`perceive --mode segment` can draw the regions), compare it against protected neighbours (`rebake --regions`, `pixel-diff`), then `accept-revision` or `undo-revision`. Use `critique-patch` and `apply-patch` for executable render-to-code fixes. Log each rejection in the user's words in `taste.md` and propose one rule from it; add the rule only when the user agrees.

## Code versus generated media

Keep labels, numbers, controls, 3D geometry and timing in HTML, SVG, WebGL or source data, where they stay exact and editable. Use Google generative media for material grain (`perceive --mode normals` PBR maps), lighting enclosures, atmospheric video, illustration (`shoot`, preset `atelier-world`) and editable raster layers (`decompose`, `svg-layer`). Test responsive states and keyboard and touch controls before polishing.

Tier 0 requirements (facts, accessibility, function) are never traded away. Tier 1 aesthetic thresholds, such as the `chromatic-poster` preset, can be overridden when the designer approves.

## Sibling skills

For presentations, explainers and visual essays, prefer a playable 3D world the viewer can orbit and act on over a wall of static slides.

- **3D worlds:** `visual-essay-studio` (`visual_essay_sdk`) with `modern-web-guidance`. Scaffold with `cinema-scaffold`, bundle with `cinema-bundle`, and check the `+32°/+16°` orbit with `cinema-qa`.
- **Materials, domes, video and sound:** `essay-gemini-art-director` with `world-media`. `--backend local` works offline. `--backend gemini` calls Nano Banana 3, Gemini Omni and Lyria.
- **Callouts, archive match cuts and counterfactual controls:** `essay-tactic-composer`, with every layer driven by one `window.renderAt(t)` / `window.__essay` clock.

## References

| Need | Read |
|---|---|
| First-party model access, cost, region comments, Antigravity `/swarm` handoffs | [Antigravity workflows](references/workflows.md) |
| Lock the causal writing, pitch directions, ask a cold reader about a frame | [Concept-first direction](references/concept-first.md) |
| Choose surface controls (`operate`, `read`, `persuade`, `experience`) or audit an app | [Product modes and steering](references/product-modes-and-steering.md) |
| Dream full-page web studies (`dream-web`) and turn one into accessible SVG and DOM (`transmute-web`) | [Image-first web](references/image-first-web.md) |
| Write this brief's look, structure and judgement from its references, then judge renders against it (`spec`, `jury --spec`) | [Project spec](references/project-spec.md) |
| Review a render with fresh-context reviewers until two clean rounds (`review`), and a spec before approval (`review spec`) | [Review loop](references/review-loop.md) |
| Check that the reviewers catch planted faults on a reviewed still (`review bench-plant`, `review bench-score`) | [Test the reviewers](references/review-bench.md) |
| Apply a regional change to editable HTML tokens (`dstack-tokens`), a series, or `critique-patch` / `apply-patch` | [Scoped revisions](references/scoped-revisions.md) |
| Scroll an article with several live 3D figures or compare mechanisms on one input | [PortalGL figures](references/portal-figures.md) |
| Playable 3D worlds, `ui: "diegetic"`, gestures, 1K PBR+AO, AgX/GTAO/Bokeh, `world-media` | [Cinema presentations](references/cinema-presentations.md) |
| Compare directions blind, or fan out independent layers (`plane-swarm`) | [Blind proof and compositing playbooks](references/playbooks.md) |
| Layers, alpha, `dna extract`, `shoot`, `perceive`, protected `rebake`, `taste` and `jury` | [Living Darkroom](references/living-darkroom.md) |
| Split code and image responsibilities, evolve parallel forks | [Genome and harness](references/genome-and-harness.md) |
| Tier 0 requirements and Tier 1 presets (`chromatic-poster`, `atelier-world`) | [Rubrics](references/rubrics.md) |
| Break a streak of rejections (`attack-the-premise`, `correct`, `reflect`) | [Critique mechanisms](references/mechanisms.md) |

## CLI

Run `python3 scripts/dstack_cli.py --help` from the installed skill, and `<command> --help` when you need a command's options. Commands print JSON and exit 0 on success, 1 when a check fails, and 2 on a usage or input error.

| Group | Commands |
|---|---|
| Direction | `concept-check`, `ladder-check`, `pitch-worlds`, `dream-web`, `transmute-web`, `genome`, `collide`, `steer`, `design-md`, `spec` |
| Review | `comp-sheet`, `blind-pack`, `blind-lint`, `grade-ab`, `read-proof`, `lint-critique` (`--unslop`), `diversity-check`, `ledger`, `revise`, `accept-revision`, `undo-revision`, `review`, `critique-patch`, `apply-patch` |
| Checks | `contrast`, `pixel-audit`, `pixel-diff`, `safe-zone`, `crop-cell`, `dom-audit --responsive --a11y`, `gate-render`, `md-ast`, `precompute` |
| Darkroom | `matte`, `relief`, `sandwich`, `decompose`, `svg-layer`, `rebake`, `taste`, `jury`, `dna extract`, `shoot`, `perceive` |
| Stage | `portal-bundle`, `three-stage`, `deck`, `clay-bake`, `world-media`, `cinema-scaffold`, `cinema-bundle`, `cinema-qa` |

## Handing off to /pstack

Pass on the causal claim, the candidate renders, the reason and scope of the designer's choice, and the locked regions and tokens. Export decisions with `ledger <file> export-tsv`, and share one playback clock through `window.renderAt(t)` and `window.__essay`.

## Gotchas

- `world-media`, `dream-web`, `transmute-web`, `read-proof`, `rebake`, `dna extract`, `shoot`, `perceive` and `relief` default to `--backend local`. `taste`, `jury` and `critique-patch` default to `auto`, which calls a live model when credentials exist, so pass `--backend local` for offline runs.
- Whenever a live Gemini endpoint is used, record the provider, model and usage.
- Before delivery, look at the default view, the `+32°/+16°` orbited view and the mobile render with `view_file`.
