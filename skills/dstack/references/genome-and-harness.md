# Choose a visual mechanism and test the result

Decide what a viewer should be able to infer. Build the smallest pair of proofs that disagree about how to show it. Hold the text, quantities, type and palette still while the visual operation changes. Ask a new viewer to predict, decide or recover before explaining the design.

## Plan the comparison

```bash
brief='A shelf supports at most 15 kg. Two crates each weigh 9 kg. Show whether both fit.'
python3 scripts/dstack_cli.py pitch-worlds "$brief" --mode read --count 2 > board.json
python3 scripts/dstack_cli.py genome evolve --subject "$brief" --directions board.json --out forks.json
```

A shelf and two crates give the reader a question they can settle by looking. In one treatment, stack the two demands against the 15 kg line. In the other, align separate views of one crate and two crates on the same scale. Hide the result. Can the reader identify the 3 kg excess and explain why the second crate crosses the line? If both work, see which still reads at phone width.

A local board proposes a mechanism from the relationships in the brief. It keeps the exact `evidence` and, when separate, a `constraint` from the brief. Review those quotes first. The text matcher can miss an implied condition or group unrelated numbers. An agent or designer can supply better [authored directions](concept-first.md) through `--directions`. A given reference gets one aligned study.

| Evidence | Two studies to compare | What a viewer should be able to do |
|---|---|---|
| A repeated unit and a variable count | Group the units into a whole or overlay one changed input on the original | Reconstruct the total or predict what changes while one condition stays fixed |
| A limit and competing demands | Mark the gap against the boundary or align alternative states | State the margin and distinguish current conditions from proposed ones |
| A starting value and a rate | Trace one interval on a clock or change one input and rewind | Predict the next value and distinguish the rate from the running total |
| An action on a record | Act beside the affected field or inspect the change before confirming | Complete the same task and recover from the same failure using the keyboard |
| A poster or a cover | Let the spacing carry the idea or crop on a defining contour | Find the date at ticket size and name the detail that survives |
| A photographic portfolio | Reveal a surface with light or change the crop | Describe the material with the caption hidden |
| A short film | Keep the camera still or match an action across a cut | Watch muted and name the moment that changes the meaning |

The local options are exercises. Write the actual treatment before making the piece. For a poster about silence, where does the line break? For a ceramicist's portfolio, which pinhole breaks the reflection? If the exercise conflicts with the brief, write the direction yourself and pass it in `--directions`. A single-take film can compare framings inside the take.

Use each direction's `viewer_test` on the render. For an article, go to phone width and cover the explanation. For a decision slide, ask for the decision after one look. For an interactive piece, let the visitor act and reset the scene without coaching. Record the first wrong inference, where it happened and the change that resolved it.

## Pixel audit presets

A preset supplies starting thresholds for `pixel-audit`. Use the project's approved spec to judge the result.

| Regime (`--preset`) | `min_calm` | `max_accent` (`C* > 38`) | `max_hue_clusters` | `min_fg_de` | Domain Fit |
|---|---:|---:|---:|---:|---|
| **`minimal`** | `0.55` | `0.02` | exempt | `12.0` | Whisper minimalism, UI dashboards, monochrome coastal plates |
| **`editorial`** | `0.50` | `0.12` | `2` | `24.0` | Magazine spreads, archival halftones, phase-space terrains |
| **`chromatic-poster`** | `0.45` | `0.45` | `2` | `40.0` | High-voltage single-wedge graphic floods, Neo-Swiss × Risograph plates |
| **`dense-instrument`** | `0.28` | `0.08` | `3` (semantic) | `24.0` | Architecture schematics, `design.md` cutaways, ELK DAGs, cartography |
| **`atelier-world`** | `0.32` | `0.35` | `2` | `32.0` | Tactile craft objects, sunlit architectural plates, plein-air painting, wordless world series |

## Compile the choice

`genome list-atoms` lists the available layouts (`G`), typography (`T`), color (`C`), surfaces (`S`), visual operations (`O`) and contrasts (`X`). The default `md-visual` compiler binds each local proof to its operation. Reordering the board or changing the random seed preserves that choice. In a paired study, vary layout and operation together and keep the other four axes fixed.

An authored direction with explicit `genes` keeps them after validation. For other authored directions, reference studies and explicit `poster` or `world` modes, the compiler ranks compatible reference genomes using the evidence, proof and medium. A seed breaks ties. Author the genes explicitly when the brief fixes a visual choice.

`genome validate` checks compatibility and adds the six axis costs against a default budget of 3.0. A single Tier 1 override needs a rule, flag and compensation note and costs 0.20. Tier 0 requirements still apply. The budget is a planning heuristic. Validate the actual result with the viewer task and an independent review.

## Offline runtime (`runtime/lib_bridge.mjs`)

Synced automatically to `~/.cache/dstack-runtime/` (zero external CDN URLs at render time):

| Library | Bridge / CLI Command | Responsibility |
|---|---|---|
| `unified` + `remark-parse` / `gfm` / `frontmatter` | `md-ast` | Extracts real AST headings, tables, code fences, and rule IDs from `.md` specs |
| `elkjs` (`ORTHOGONAL` layered DAG) | `precompute` (`elk-layout`) | Computes exact compound plane bounds and zero-guessing orthogonal circuit wires |
| `culori` + `apca-w3` | `precompute` (`apca-check`, `oklch-palette`) | Perceptual OKLCH palettes and WCAG 3 APCA `Lc` verification (`>= 60` body / `>= 45` display) |
| `opentype.js` | `precompute` (`opentype-outline`) | Converts local `.ttf` fonts into exact SVG `<path d="...">` glyph outlines & bounding boxes |
| `rbush` + Playwright | `dom-audit`, `gate-render` | 2D R-tree intersection index auditing real leaf bounding boxes for `0` overlaps & `0` overflow |
| `d3-contour` + `polylabel` + `d3-shape` + `three` | `precompute` (`contour-terrain`, `polylabel-pocket`) | Continuous phase-space isoline SVG generation and pole-of-inaccessibility calm pockets |

---

## Review roles

Use Antigravity's native subagents (`define_subagent` + `invoke_subagent`) to split mechanical AST/code/repair execution cleanly from perceptual taste:

| Role / Surface | Strict Responsibility | Forbidden Role |
|---|---|---|
| **Antigravity Subagent: Doc Analyst** | Runs `dstack_cli.py md-ast` on Markdown specs and distills factual `doc_ir.json` (`groups`, `nodes`, `edges`, `invariants`, `failure_hatches`, `manifold_points`). | **NEVER** invent stylistic themes or ungrounded adjectives. |
| **Antigravity Subagent: Code Worker** | Given validated `genome.json`, `doc_ir.json`, `precomputed_libs.json`, and optional `hero_asset.png`, authors self-contained offline HTML/SVG/GLSL and runs `dstack_cli.py gate-render` up to 3 rounds fixing ONLY mechanical gate failures (`console_errors`, `rbush` overlaps, overflow, `safe-zone`, `T0` contrast). | **NEVER** infer subjective taste, score aesthetics, pick winning forks, or weaken Tier 0 physics. |
| **`gemini-nano-banana-3` (`decompose` / `svg-layer` / `rebake` / `matte`)** | Shoot native `RGBA` props (`background="transparent"`), single-call Layer Decomposition (`L0..LN`), editable `svg-layer`, soft-mask doodle edits, and final-stage geometry-locked `rebake` light marriage. | Multi-node ELK schematics (`dense-instrument`), tiny multi-column typography, or calling `rebake` inside early exploration loops. |
| **`gemini-embedding-2` (3072d)** | Geometric $T^+$ canon attraction, $T^-$ slop repulsion, $H$ history novelty, and `taste antipode` jumps. | Micro-layout bug detection (overlaps, clipping). |
| **`gemini-decision-1` + Blind Pin-Up** | Genome-conditioned calibrated routing (`SHIP_APPROVED` \| `AUTO_FIX_HTML` \| `ROUND_TRIP_RELIGHT` \| `ANTIPODE_JUMP` \| `HUMAN_TASTE_PINUP`, plus `REVISE_TO_SPEC` with `--spec`) + sealed human `X`/`Y`/`Z` pin-ups. | Creative code synthesis. |

```bash
# 1. Extract remark AST + baseline stats from design/spec markdown
python3 scripts/dstack_cli.py md-ast SKILL.md references/rubrics.md --out ast_bundle.json --ir-out doc_ir.json

# 2. Compile the brief into working genomes under B=3.0. Supply --directions to compile an authored board.
python3 scripts/dstack_cli.py genome evolve --subject "System Architecture" --mode md-visual --budget 3.0 --out forks.json

# 3. Save a chosen genome and precompute its rendering inputs
python3 -c 'import json; print(json.dumps(json.load(open("forks.json"))["forks"][0]))' > fork_a.json
python3 scripts/dstack_cli.py precompute --genome fork_a.json --ir doc_ir.json --out-dir fork_a/

# 4. Run unified DOM/rbush + safe-zone + pixel-audit + taste/jury gate after native subagent codegen
python3 scripts/dstack_cli.py gate-render fork_a/index.html --genome fork_a.json --out-png fork_a/render.png --manifold taste.json

# 5. Seal blind pin-up for human taste selection (zero leaks)
python3 scripts/dstack_cli.py comp-sheet fork_a/render.png fork_b/render.png fork_c/render.png --blind --out blind_pinup.html --key-out answer_key.json
```

`gate-render` returns `ok` and `render_ok` for the deterministic checks. The CLI exits with status 1 if a requested browser viewport, the safe-zone check, or the configured pixel audit fails. `mechanical_ok` covers the browser, safe-zone and Tier 0 subset. Tier 1 overrides still apply to the full pixel audit.

Use `disposition` to route the result. `repair_render` takes precedence whenever a render check fails. `review_quality` means the render passed and its primary screenshot received a jury or taste concern. `render_passed` means the checks passed and the jury raised no concern. A jury route only describes the screenshot at `jury.viewport`. The approver evaluates the actual interaction and brief before publication. An explicitly requested manifold must exist.
