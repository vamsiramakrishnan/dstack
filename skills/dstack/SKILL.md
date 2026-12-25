---
name: dstack
description: 'Use when making, comparing or checking visual work: a web page, product screen, poster, chart, diagram, illustration, 3D scene, slide deck, video edit, or images and video from Google models. Also use when a design looks generic, cluttered or AI-made, when versions need a blind comparison, or to check contrast, font coverage, a layout on phones or what changed between two screenshots. Do not use for backend code or bug fixes with nothing to look at.'
metadata:
    author: visual-essay-studio
    version: 9.0.0
license: MIT
compatibility: "Python >=3.12 and Pillow. Some commands also need Playwright with Chromium, Node 18 or newer, FFmpeg or a Gemini API key. The doctor command says what is missing."
---

# dstack

Show the hardest part first. Build two real versions, hide their names, and let someone who has not seen the work choose. Then improve one part at a time, and keep a change only if fresh eyes prefer it.

## Start here

1. **Read the brief, and `TASTE.md`** in the project or `~/.dstack`: what this user kept or rejected, and why. It beats any reviewer. When they react, add their words. Then write down what must not change, and what is open.
2. **Look at the shelf.** Open [exemplars/INDEX.jpg](exemplars/INDEX.jpg) as a picture. It shows effects to borrow, not a mood to copy.
3. **Find your row below** and open its reference before you write code or a prompt.
4. **Check the tools** with `python3 scripts/dstack_cli.py doctor`. It lists what is ready and how to install the rest.

`scripts/` is next to this file. Call the CLI by its full path from the user's project, so that its output lands there. In the references, `<project>` and `<out>` are folders of the user.

**A small change does not need the loop.** Make it, look at it, run its checks.

## What are you making?

| Deliverable | Show this first | Open | Then check with |
|---|---|---|---|
| Product screen, form, dashboard or status page | The answer people come for, and what they see when something fails | [Design sensibilities](references/design-sensibilities.md) | `dom-audit --responsive --a11y --craft` |
| Article, documentation or landing page | The main claim beside its evidence, at phone width | [Design sensibilities](references/design-sensibilities.md) | `dom-audit --responsive --a11y --craft`, `font-audit` |
| Chart or scientific figure | The comparison it has to settle | [Design sensibilities](references/design-sensibilities.md) | `contrast` |
| Poster or cover | The image or headline that carries it, at final size | [Pictures](references/pictures.md), [Craft grammar](references/craft-grammar.md) | `pixel-audit`, `contrast`, `safe-zone` |
| Scene with depth, drawn or 3D | The viewpoint: run `solve` before you paint or model | [Computational craft](references/computational-craft.md), [Three.js](references/threejs-interplay.md) | `dom-audit`, `cinema-qa` |
| Texture, plate or clip from a Google model | One frame at final size | [Darkroom and Omni](references/darkroom-and-omni.md) | `finish-audit`, `pixel-diff` |
| Picture or set that has to say something | What somebody sees at that moment | [Pictures](references/pictures.md) only | `shot-list`, a blind reader |
| Video edit or launch film | The cut where the meaning turns, with sound | [Editing craft](references/editing-craft.md) | `edit-audit`, `video-qa` |
| Page that explains by letting the reader change it | One cause and its effect | The sibling skill `visual-essay-studio`, or `visual-essay` for a scroll essay | |

Every check, with its options and limits: [Checks and stage](references/checks-and-stage.md).

## The loop

1. **Dare before you build.** Your first idea is everybody's. `ways dare` rules it out and finds one where the form does what the subject does: the page about a flood rises over its own words. Name the rule that it breaks. Any rule of taste may go. Facts, use and access may not. A form does not need this.
2. **Take the look from the subject's own world**, not from a style: the enamel sign at the stop, the glass of the meter. Every part follows from the one idea, or it goes. Two looks come by themselves, both wrong until you have a reason: the dark page with rounded cards, and pale paper with one accent and small labels in capitals.
3. **Build it bare, and finish it once.** The idea fills every view to the edge and tells every fact itself, without a text column, panel or footer beside it. Save it where the user wants it. Add only what critics miss.
4. **Ask critics who forget.** `loop ask` makes packets for agents who have not seen the work. Give them nothing else. `loop judge` keeps what they prefer, puts the other files back, and names the one part to change.
5. **Take away before you add.** Take out all that `loop judge` lists as not missed, and ask again with `--cut`. Then change one part and ask new critics. Keep the risk, although some dislike it: what a few would tell a friend about beats what most find nice. Two or three rounds are enough.
6. **Measure** with the checks in your row, show the user, and write down their choice with `ways keep`.

[Evolution loop](references/evolution-loop.md) has the details. A team that needs written proof uses the [Review ledger](references/review-ledger.md).

## The shelf

| Effect | Picture | Block |
|---|---|---|
| Ribbed glass over an image | [01](exemplars/01_reeded_monolith.jpg) | [reeded-glass-pom.glsl.js](exemplars/blocks/reeded-glass-pom.glsl.js) |
| A looping clip with relief, relit in 3D | [02](exemplars/02_nocturne_rain.jpg) | [omni-video-relief.js](exemplars/blocks/omni-video-relief.js) |
| Light under water | [03](exemplars/03_submerged_caustics.jpg) | [caustics-and-fresnel.glsl.js](exemplars/blocks/caustics-and-fresnel.glsl.js) |
| Studio lights and metal | [04](exemplars/04_kintsugi_fresnel.jpg) | [studio-rect-lights-and-lines.js](exemplars/blocks/studio-rect-lights-and-lines.js) |
| A drawing made solid | [05](exemplars/05_svg_extrude_studio.jpg) | [svg-extrude-3d.js](exemplars/blocks/svg-extrude-3d.js) |
| A photograph with a film look | [06](exemplars/06_deadpan_35mm.jpg) | [optical-rig-shoot.sh](exemplars/blocks/optical-rig-shoot.sh) |
| A map table with evidence on it | [07](exemplars/07_tactile_atlas.jpg) | [tactile-atlas-stage.js](exemplars/blocks/tactile-atlas-stage.js) |
| One scene, made in 18 ways | [09](exemplars/09_kit.jpg) | `shot-list start` |
| Film and paper timing | [08](exemplars/08_archival_cinema.jpg) | [motion-craft-timing.js](exemplars/blocks/motion-craft-timing.js) |
| Type, grid and tested color chords | | [swiss-typographic-tokens.css](exemplars/blocks/swiss-typographic-tokens.css) |
| Menus and drags that feel direct | | [fluid-ui-motion.js](exemplars/blocks/fluid-ui-motion.js) |
| Keyboard control and a command menu | | [keyboard-command-surface.js](exemplars/blocks/keyboard-command-surface.js) |
| Small charts and scientific figures | | [tufte-data-micro.js](exemplars/blocks/tufte-data-micro.js), [scientific-tufte-figure.js](exemplars/blocks/scientific-tufte-figure.js) |
| Light, watercolor and print in plain code | | [light-guide-2d.js](exemplars/blocks/light-guide-2d.js), [wet-pigment-wash.js](exemplars/blocks/wet-pigment-wash.js), [print-separation-plate.js](exemplars/blocks/print-separation-plate.js) |
| Settings that a person can change later | | [parametric-params-contract.js](exemplars/blocks/parametric-params-contract.js) |
| Transitions, type and sound that move together | | [depth-front-and-spill.glsl.js](exemplars/blocks/depth-front-and-spill.glsl.js), [kinetic-type-continuity.js](exemplars/blocks/kinetic-type-continuity.js), [audio-flex-driver.js](exemplars/blocks/audio-flex-driver.js) |

Keep type, controls, charts and geometry in code, so that they stay sharp. Use a model for photographs, sound and movement.

## Commands

Each prints JSON and exits 0 when it is done or passed, 1 when a check failed, and 2 for bad input or a missing tool. `<command> --help` shows an example that runs.

<!-- gen:commands -->
| Group | Commands |
| --- | --- |
| **Darkroom**: prepare, generate and finish still images | `matte`, `relief`, `sandwich`, `decompose`, `svg-layer`, `rebake`, `dna`, `shot-list`, `expose`, `shoot`, `refine`, `perceive`, `film-finish`, `finish-audit` |
| **Stage**: build motion, 3D and multi-step artwork | `omni`, `bundle`, `world-media`, `portal-bundle`, `cinema-scaffold`, `cinema-bundle`, `cinema-qa`, `audio-flex`, `solve`, `dag`, `workbench` |
| **Checks**: measure the result | `contrast`, `pixel-audit`, `pixel-diff`, `safe-zone`, `crop-cell`, `dom-audit`, `video-qa`, `edit-audit`, `font-audit`, `doctor` |
| **Review**: compare versions and record decisions | `loop`, `ways`, `comp-sheet`, `blind-pack`, `grade-ab`, `lint-critique`, `diversity-check`, `script-rehearse`, `motion-pair`, `listen-room`, `edit-study`, `review-sheet`, `review-ledger` |
| **Aesthetics**: find and reuse a visual style | `aesthetics-search`, `aesthetics-compile`, `aesthetics-vote`, `aesthetics-verify`, `aesthetics-inbox`, `aesthetics-harvest`, `aesthetics-atlas`, `aesthetics-sources`, `aesthetics-sync` |
<!-- /gen:commands -->

## Always

- **Do not deliver** a page with console errors, sideways scroll, overlapping or cut-off text, missing glyphs, no visible focus ring, or text below 4.5:1 contrast.
- **Keep the user's facts.** Do not invent numbers, quotes or results to fill a layout. Mark a placeholder as one. Label a generated picture as generated, and never credit the camera named in its prompt.
- **Ask before you spend.** `--backend` stays `local` unless you change it. `--backend gemini`, `svg-layer` and `rebake` send data to Google and cost money. Agree on a budget first, and report what you used. Your own turns can cost more than the pictures, so open only what your row needs.
- **Without a Gemini key**, `shoot` only draws a stand-in. In Antigravity, give the prompt to the built-in `image-generator` subagent, which uses the user's plan, and copy its picture here.
- **Keep motion quick and optional.** Use `ease-out` up to 300ms and never start from `scale(0)`. Do not animate what people do all day, such as keyboard moves. Respect `prefers-reduced-motion`, and stop drawing when nothing moves.
