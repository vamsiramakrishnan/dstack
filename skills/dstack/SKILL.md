---
name: dstack
description: 'Use when directing a product UI, editorial cover, keynote or visual essay in Antigravity. Turn a brief or existing design into alternative directions, compare rendered evidence, and revise the chosen work. Do not use for backend implementation without a visual deliverable.'
metadata:
    author: visual-essay-studio
    version: 5.0.0
license: MIT
compatibility: "Python >=3.12 and Pillow. Visual capture uses Playwright and Chromium. Advanced layout and 3D use Node and installed JS dependencies. Google model calls require an available endpoint and a spend allowance."
---

# dstack

Start with the audience, their task or question, and what they should see change. Reuse decisions the user has already made. Show one small proof of the next consequential choice. If the brief specifies an exact direction, start with its first reviewable render.

| Surface | First proof | Ask the designer to judge |
|---|---|---|
| Operate | A real task with pending, failure, and recovered states | Which decision can the operator make here? |
| Read | A passage with its figure at reading width and on a phone | Where does the explanation become hard to follow? |
| Persuade | Opening claim, supporting evidence and the cut between them | Which piece of evidence makes the claim believable? |
| Experience | One playable beat with a visible before and after | What does the visitor discover by acting? |

## 4 Native Studio Loops

1. **Propose.** Define the fact, interaction or brand element that must survive. Use `reframe + sharpen` or the `subject-epistemology` probe when the premise is unclear. For open briefs, show two or three small, labeled alternatives with different treatments of the same content. A contact sheet should show actual work.
2. **Choose.** Compare structure, crop, mechanism, or reading order. Capture the designer's choice, reason and scope. A rejection can concern one crop in one composition. Seek explicit evidence before generalizing it into a project preference.
3. **Build.** Render the chosen proof at its real size. Bind meaningful elements to source components or layers. For explanatory pieces, let the reader change an input and see its consequence. Use the same underlying facts for the figure, caption and interaction.
4. **Revise.** Save the render as an Antigravity image artifact for regional comments. Record its revision, frame, viewport, affected element and the surrounding content to preserve. Produce a candidate, show the local change in context, then accept the chosen revision. Reopen a direction only when the premise changes.

## Native Medium Split

Keep factual labels, numbers, controls, geometry, and time in HTML, SVG, WebGL, or the source data. Use Google image generation for material, lighting, illustration, or an editable raster layer. For decks or essays read the narrative guide when a beat needs a mechanism. For product UI test the actual interaction and responsive states first.

## Reference Routing

Read one reference when the current decision calls for it.

| Need | Load |
|---|---|
| First-party model access, cost, a region comment or an Antigravity handoff | [Antigravity workflows](references/workflows.md) |
| Resolve a weak premise or causal step | [Concept-first direction](references/concept-first.md) |
| Choose surface controls or audit an existing app | [Product modes and steering](references/product-modes-and-steering.md) |
| Apply a regional change to an editable HTML token or a series | [Scoped revisions and runnable example](references/scoped-revisions.md) |
| Compare alternative directions | [Blind proof and compositing playbooks](references/playbooks.md) |
| Layer extraction, alpha, protected edits or local taste estimates | [Living Darkroom](references/living-darkroom.md) |
| Set code and image responsibilities or implement parallel forks | [Genome and harness](references/genome-and-harness.md) |
| Compose a 3D sequence or share a playback clock | [Cinema presentations](references/cinema-presentations.md) |
| Interpret Tier 0 hard requirements and Tier 1 aesthetic preferences | [Rubrics](references/rubrics.md) |
| Reframe a repeated rejection | [Critique mechanisms](references/mechanisms.md) |

## CLI Toolkit

Run `python3 scripts/dstack_cli.py --help` from the installed dstack skill. Load command help as needed.

- Direction and review use `pitch-worlds`, `genome evolve`, `comp-sheet`, `blind-pack`, `blind-lint`, `grade-ab`, `revise` and `accept-revision`.
- Layout and registered edits use `contrast`, `safe-zone`, `pixel-audit`, `pixel-diff`, `dom-audit --responsive --a11y` and `rebake`.
- For image-heavy work, `collide` and `crop-cell` explore studies. `matte`, `relief`, and `sandwich` prepare and composite layers. Open the plane-swarm playbook only when the layers can be authored independently.
- `taste`, `jury`, `diversity-check`, `lint-critique` and `ledger` expose evidence. A `chromatic-poster` palette constraint belongs to a brief that requests that treatment.

## 4 Reverse Lessons for /pstack

Share the causal claim, the candidate renders, the reason for the human selection, and the locked source elements. The `ledger` can export decisions for another tool.

## Studio Gotchas

Set `--backend local` on commands that support it for offline work. The default `auto` mode on several legacy commands may dispatch when credentials exist. Record actual endpoint and usage for live calls. Inspect the result at delivery size and verify factual content, interaction, contrast and cropping before delivery.
