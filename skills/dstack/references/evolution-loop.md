# Evolution Loop (Harness-Native)

Antigravity already has parallel subagents (`invoke_subagent` / `/swarm`), multimodal visual inspection (`view_file`), direct code editing, and `git` rollback. Do not build Python state machines around those primitives—execute the evolutionary loop directly in the harness.

## The Atomic Repetitive Unit

Run 1 to 3 generations per deliverable. Each generation is four tight steps:

### 1. Borrow & Route
- Inspect [exemplars/INDEX.jpg](../exemplars/INDEX.jpg) with `view_file` and pick your surface stack in [Design Sensibilities](design-sensibilities.md).
- Commit to a **Craft Tuple** (`Archetype × Dial/Chord × Motion Craft`) from [Craft Grammar](craft-grammar.md) before writing code or prompts.
- Read 2–3 orthogonal blocks from `exemplars/blocks/` (e.g., `swiss-typographic-tokens.css` + `fluid-ui-motion.js` + `keyboard-command-surface.js`, or `tactile-atlas-stage.js` + `motion-craft-timing.js`).
- Write one crisp sentence naming the viewer's felt moment or operator decision and the single physical or interactive mechanism (Bret Victor live causality, Norman signifier, or optical physics) that makes it unmistakable.

### 2. Parallel Dispatch (Divergent Hypotheses + Wildcard)
- Spawn 2–3 independent candidate branches or artifacts concurrently via `invoke_subagent` (or parallel media shoots).
- Each candidate must test a **structural** difference—grid architecture, information density, camera distance, relational color chord, direct-manipulation control, or shader optics—never a superficial palette tint.
- **Mandatory Wildcard:** At least one candidate MUST reject the obvious dark-void / rounded-card default and commit to a physical high-craft system (`swiss-editorial` with Sanzo Wada / Kenya Hara quiet ground, `braun-instrument`, `tufte-analytical`, `tactile-atlas`, or `cut-paper-cinema`).
- Keep code modular: put tokens, motion physics, Three.js rigs, and media manifests in small editable files so traits can be crossed over cleanly.

### 3. Capture & Blind Anti-Slop Selection
- Render every candidate at delivery size (`1440×900`, `390×844`, and `+32°/+16°` 3D orbit when interactive) via Playwright Chromium.
- Pack candidate screenshots anonymously:
  ```bash
  python3 scripts/dstack_cli.py blind-pack <out>/cand_a.png <out>/cand_b.png <out>/cand_c.png <out>/blind/
  ```
- Spawn a fresh-context `research` subagent given **only** `<out>/blind/blind_sheet.jpg` (zero branch names, prompts, or authoring history). Keep deliberate friction in the decision (Emil Kowalski *AI for UI*)—never accept the first plausible render without articulating *why* it wins:
  1. Run the **Tier-1 Anti-Slop Auto-Veto** ([Craft Grammar §3](craft-grammar.md)): auto-reject dark SaaS card soup, nested border clutter, sterile vectors/chartjunk, sluggish/`scale(0)` motion, uncalibrated prose measure or shifting digits, missing signifiers, or mismatched film/HTML seams.
  2. Name the single winning slot (`CANDIDATE X/Y/Z`) anchored by observable pixel facts (`dstack_cli.py lint-critique --unslop`).
  3. Identify **one concrete detail** to graft from a runner-up (e.g., grid rail alignment, value hierarchy, rim-light falloff, inline sparkline density, or negative space ratio).
  4. Name the worst remaining visual or ergonomic flaw on the winner.

### 4. Crossover, Gate & Keep/Revert
- Graft the winning trait and fix the top flaw directly in source code (or via `dstack_cli.py refine` for stills / `dstack_cli.py omni --previous-interaction-id` for video).
- Run deterministic Tier-0 + craft gates (`contrast`, `dom-audit --responsive --a11y --craft`, `pixel-audit`, `pixel-diff`).
- Re-capture and visually compare before vs. after with `view_file`. Keep the change (`git commit` or promote artifact) **only** if the rendered pixels and interactions strictly improved; otherwise `git checkout` / revert and try an orthogonal mutation.
