# Evolution Loop (Harness-Native + Anti-Gaming Gates)

Antigravity already has parallel subagents (`invoke_subagent` / `/swarm`), multimodal visual inspection (`view_file`), direct code editing, and `git` rollback. Execute the evolutionary loop directly in the harness, backed by deterministic anti-gaming gates (`review-ledger`, `review-sheet`, `blind-pack`, `solve`).

## 0. Read-Before-Propose Reset

Read `SKILL.md`, inspect [exemplars/INDEX.jpg](../exemplars/INDEX.jpg), and reconstruct a crisp source brief (explicit constraints, approved decisions, open choices) *before* proposing imagery, palettes, layouts, or tool roles. Discard any unapproved visual proposal generated prior to reading.

## The Atomic Repetitive Unit

Run 1 to 3 generations per deliverable. Record findings and enforce revision caps in a ledger (`dstack_cli.py review-ledger init <out>/ledger.json --brief "..."`).

### 1. Borrow, Solve & Route
- Inspect [exemplars/INDEX.jpg](../exemplars/INDEX.jpg) with `view_file` and pick your surface stack in [Design Sensibilities](design-sensibilities.md) or pure-code craft in [Computational Craft](computational-craft.md).
- Commit to a **Craft Tuple** (`Archetype × Dial/Chord × Motion Craft`) from [Craft Grammar](craft-grammar.md) before writing code or prompts, and borrow 2–3 orthogonal blocks from `exemplars/blocks/`.
- **Dual-Route Spatial Study:** When viewpoint, pose, occlusion, or cast shadows carry the picture (even for stylized 2D art or NB3 shoots), run `dstack_cli.py solve <project>/scene.json --out-dir <out>/study_3d/` to score 6 viewpoints with measured visibility and emit pixel-aligned 2D light/shadow/part-ID/depth guides before detailed painting.

### 2. Parallel Dispatch (Divergent Hypotheses + Wildcard)
- Spawn 2–3 independent candidate branches or artifacts concurrently via `invoke_subagent` (or parallel media shoots).
- Each candidate must test a **structural** difference—grid architecture, viewpoint, spatial enclosure, information density, relational color chord, direct-manipulation control, or shader optics—never a superficial palette tint.
- **Mandatory Wildcard:** At least one candidate MUST reject the obvious dark-void / rounded-card default and commit to a physical high-craft system (`swiss-editorial` with Sanzo Wada / Kenya Hara quiet ground, `braun-instrument`, `tufte-analytical`, `tactile-atlas`, or `cut-paper-cinema`).
- **Observed-After-Receipt Rule:** Render and receive the image in a completed tool call before forming a diagnosis or coding a dependent revision. Never pre-code a later revision or author a diagnosis before inspecting pixels.

### 3. Capture, Blind Anti-Slop Selection & Impact Classification
- Render every candidate at delivery size (`1440×900`, `390×844`, and `+32°/+16°` 3D orbit when interactive) via Playwright Chromium.
- Pack whole candidates anonymously (`dstack_cli.py blind-pack`) and pack 1:1 matched-scale local crops (`dstack_cli.py review-sheet --images <v1> <v2> --region R1:x,y,w,h --blind --diff-strip --view-code`).
- Spawn a fresh-context `research` subagent given **only** the blind sheet(s) (zero branch names, prompts, or authoring history):
  1. Run the **Tier-1 Anti-Slop Auto-Veto** ([Craft Grammar §3](craft-grammar.md)).
  2. Name the winning slot anchored by observable pixel facts (`dstack_cli.py lint-critique --unslop`) and quote any `CODE:` stamp.
  3. Identify **one concrete trait** to graft from a runner-up.
  4. Classify remaining findings in `review-ledger add` as **`required`** (blocks acceptance; carried until verified with pixel evidence) vs. **`refinement`** (capped at 1 solo attempt to stop endless polish loops).

### 4. Whole-Image Structural Redesign, Crossover & Fresh Acceptance Gate
- **Mandatory Structural Redesign (Open-Ended Study):** Generation 2's first image-informed revision MUST change a governing structural axis (`viewpoint`, `layout_grid`, `hierarchy`, `enclosure_occlusion`, `figure_ground`, `typography_path`, `interaction_model`, `medium_construction`), validated via `dstack_cli.py review-ledger revise --structural-redesign` (rejects qualifier-only tuning like "larger/brighter/softer" and verifies real pixel delta).
- Graft the winning trait and resolve every open `required` finding together. Run Tier-0 + craft gates (`contrast`, `font-audit`, `dom-audit --responsive --a11y --craft`, `pixel-audit`, `pixel-diff`), verify findings (`review-ledger verify`), and keep via `git` only on visible/ergonomic gain.
- **Separate Fresh Acceptance Reviewer:** Before final delivery (or opening `dstack_cli.py workbench`), run `dstack_cli.py review-ledger accept-pack` to strip author history/verdicts, pass `blind-lint --mode reviewer`, and hand the exact selected image + matched baseline crops to a fresh isolated reviewer for final pass/return.

