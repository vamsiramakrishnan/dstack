# Evolution Loop (Harness-Native)

Antigravity already has parallel subagents (`invoke_subagent` / `/swarm`), multimodal visual inspection (`view_file`), direct code editing, and `git` rollback. Do not build Python state machines around those primitives—execute the evolutionary loop directly in the harness.

## The Atomic Repetitive Unit

Run 1 to 3 generations per deliverable. Each generation is four tight steps:

### 1. Borrow & Route
- Inspect [exemplars/INDEX.jpg](../exemplars/INDEX.jpg) with `view_file`.
- Commit to a **Craft Tuple** (`Archetype × Cinematography Dial × Animation Craft`) from [Craft Grammar](craft-grammar.md) before writing code or prompts.
- Read 2–3 orthogonal blocks from `exemplars/blocks/` (e.g., `tactile-atlas-stage.js` + `motion-craft-timing.js` + `svg-extrude-3d.js`).
- Write one crisp sentence naming the viewer's felt moment and the single physical mechanism that makes it unmistakable.

### 2. Parallel Dispatch (Divergent Hypotheses + Wildcard)
- Spawn 2–3 independent candidate branches or artifacts concurrently via `invoke_subagent` (or parallel media shoots).
- Each candidate must test a **structural** difference—camera distance, lighting geometry, physical substrate, shader optics, or 3D spatial staging—never a superficial palette tint.
- **Mandatory Wildcard:** At least one candidate MUST reject the obvious dark-void / rounded-card default and commit to a physical high-craft substrate (`tactile-atlas`, `cut-paper-cinema`, `kinetic-miniature`, or `geometric-proof`).
- Keep code modular: put shaders, Three.js rigs, and media manifests in small editable files so traits can be crossed over cleanly.

### 3. Capture & Blind Anti-Slop Selection
- Render every candidate at delivery size (`1440×900`, `390×844`, and `+32°/+16°` 3D orbit when interactive) via Playwright Chromium.
- Pack candidate screenshots anonymously:
  ```bash
  python3 scripts/dstack_cli.py blind-pack <out>/cand_a.png <out>/cand_b.png <out>/cand_c.png <out>/blind/
  ```
- Spawn a fresh-context `research` subagent given **only** `<out>/blind/blind_sheet.jpg` (zero branch names, prompts, or authoring history). Ask it to:
  1. Run the **Tier-1 Anti-Slop Auto-Veto** ([Craft Grammar §3](craft-grammar.md)): auto-reject any slot showing dark SaaS KPI cards on a flat void, sterile untextured vectors, linear PowerPoint motion, mismatched film/HTML seams, or explanatory HUD clutter.
  2. Name the single winning slot (`CANDIDATE X/Y/Z`) anchored by observable pixel facts (`dstack_cli.py lint-critique --unslop`).
  3. Identify **one concrete detail** to graft from a runner-up (e.g., rim-light falloff, bevel thickness, paper boil cadence, or negative space ratio).
  4. Name the worst remaining visual flaw on the winner.

### 4. Crossover, Gate & Keep/Revert
- Graft the winning trait and fix the top flaw directly in source code (or via `dstack_cli.py refine` for stills / `dstack_cli.py omni --previous-interaction-id` for video).
- Run deterministic Tier-0 gates (`contrast`, `dom-audit --responsive --a11y`, `pixel-diff`).
- Re-capture and visually compare before vs. after with `view_file`. Keep the change (`git commit` or promote artifact) **only** if the rendered pixels strictly improved; otherwise `git checkout` / revert and try an orthogonal mutation.
