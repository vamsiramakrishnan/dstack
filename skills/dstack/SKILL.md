---
name: dstack
description: 'Use when directing a product UI, editorial cover, playable 3D presentation, keynote or visual essay in Antigravity. Improve composition, copy, images, motion and video through independent proofs, blind comparisons and scoped revisions. Do not use for pure backend implementation or bug fixes without a visual deliverable (use pstack).'
metadata:
    author: visual-essay-studio
    version: 7.7.0
license: MIT
compatibility: "Python >=3.12 and Pillow. Visual capture and WebGL Orbit-Proof QA use Playwright and Chromium. Project specs (`spec`, `jury --spec`), advanced layout and 3D bundling use Node >=20; the spec tools come from the visual-essay skill installed alongside. Live 1P Google model calls (--backend gemini or --gemini-model) require an available endpoint and spend allowance."
---

# dstack

Design for the moment someone understands, acts or feels something they could describe afterward. Start by writing that moment in the viewer's words. For a cloud story, try “I dragged the sky. The number doubled. How can that much water look so light?” For a payment screen, “I can retry without losing the note I just wrote.”

Read [Art direction](references/art-direction.md) for an open brief or a substantial revision. Load the guide for the medium you choose. Keep the user's decisions and reuse their references. A request to fix a clipped caption needs the fix and a check at delivery size.

| Surface | First proof | What would earn another pass? |
|---|---|---|
| Operate | One decision through failure and recovery | Someone hesitates over the action or has to retype anything |
| Read | A passage with its figure at reading width and on a phone | The reader can repeat the number but cannot explain it |
| Persuade | The opening claim, its evidence and the cut between them | The image still works under a competing claim |
| Experience | One playable beat with an input and a consequence | The visitor moves the camera and learns nothing new |

## The loop

1. **Direct.** Name the audience, the fact or feeling to protect, and the hardest moment to get right. Use `reframe + sharpen` or `subject-epistemology` for a weak premise. Read approved decisions with `pitch-worlds --project <project> --mode <surface>`. For an open brief, make two independent proofs from the same facts. Change how the viewer discovers the idea. For a fixed direction, preserve it and test one detail inside it.
2. **Look.** Render at delivery size. Cover the headline. Point to the detail that could only belong here. Remove the most expensive flourish and look again. Pin up the real alternatives (`comp-sheet --manifest`). Respect an explicit choice. Record the reason and the scope, one asset or the series.
3. **Ground.** For a project, run `spec draft <project> <refs> --brief "<the user's words>"`. Fill stage direction and type from the brief. Get the user's four `intent.*` rows and approval of `aesthetics.md`, `design.md` and `taste.md`. See [Project spec](references/project-spec.md).
4. **Challenge.** For a material design change, keep the strongest render intact. Predict one improvement privately. Compare matching views with `review challenge`. Give the two packets to fresh readers separately. Run `review verdict`. A split, tie or blocked challenger leaves the original in place. Rescue a detail from the other version. Render and compare again before claiming a gain. After two attempts, show the strongest safe work and what remains uncertain.
5. **Verify.** Run `jury <render> --spec <project>` then `review pack`, `merge`, `resolve`, `status` ([Review loop](references/review-loop.md)). Fix a region with `revise` or `critique-patch`, check protected neighbours, test the actual interaction and recompare changed pixels. For a claimed improvement run `review verdict --final`. Only carry a rule forward with the user's explicit approval. Never substitute a reviewer vote for the user's decision.

## Code versus generated media

Write the line, compose the frame, then choose the tool. Keep facts, labels, controls, geometry and time editable in source. Use Nano Banana for a particular surface, light or illustration. Give each reference one job (`dna extract`, `collide`, `shoot`). Test the real crop. Try the beat muted, paused, on a phone and with reduced motion.

Tier 0 requirements (facts, accessibility, function) are never traded away. The designer can override Tier 1 aesthetic thresholds such as the `chromatic-poster` preset.

## Sibling skills

Use 3D when viewpoint, depth or movement reveals something a flat figure hides.

- **3D worlds:** `visual-essay-studio` (`visual_essay_sdk`) with `modern-web-guidance`. Scaffold with `cinema-scaffold`, bundle with `cinema-bundle`, and check the `+32°/+16°` orbit with `cinema-qa`.
- **Materials, domes, video and sound:** `essay-gemini-art-director` with `world-media`. `--backend local` works offline. `--backend gemini` calls Nano Banana 3, Gemini Omni and Lyria.
- **Callouts, archive match cuts and counterfactual controls:** `essay-tactic-composer`, with every layer driven by one `window.renderAt(t)` / `window.__essay` clock.

## References

| Need | Read |
|---|---|
| Direct a shot with a beginning, a change and a final hold | [Video storytelling](references/directing-video.md) |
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
| Layers, alpha, `dna extract`/`srefs`, `shoot --sref --raw --p`, `refine`, `perceive`, `rebake`, `taste`, `jury` | [Living Darkroom](references/living-darkroom.md) |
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
| Darkroom | `matte`, `relief`, `sandwich`, `decompose`, `svg-layer`, `rebake`, `taste`, `jury`, `dna extract`, `dna srefs`, `shoot`, `refine`, `film-finish`, `finish-audit`, `perceive` |
| Stage | `portal-bundle`, `three-stage`, `deck`, `clay-bake`, `world-media`, `cinema-scaffold`, `cinema-bundle`, `cinema-qa` |

## Handing off to /pstack

Pass on the causal claim, the candidate renders, the reason and scope of the designer's choice, and the locked regions and tokens. Export decisions with `ledger <file> export-tsv`, and share one playback clock through `window.renderAt(t)` and `window.__essay`.

## Gotchas

- Selectable backends default to local. `--backend gemini`, `--backend auto`, `--gemini-model` and `--media-backend gemini` can incur charges. `svg-layer` and `rebake` require live generation. `--jury-backend local` only controls scoring. Confirm the budget before a live call.
- Whenever a live Gemini endpoint is used, record the provider, model and usage.
- Inspect the default and phone renders. For 3D, also inspect the `+32°/+16°` orbit.
