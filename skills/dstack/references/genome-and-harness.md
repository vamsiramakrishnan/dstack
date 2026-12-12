# dstack — Visual Genome, Offline Library Runtime & Native Subagent Architecture

`dstack` turns aesthetic evolution, Markdown-to-Visual compilation (`md2vis`), and library-backed HTML/SVG/WebGL synthesis into a strictly separated engineering pipeline using Antigravity's native environment (`define_subagent` / `invoke_subagent`) plus offline deterministic JS libraries: **never** does an agent eyeball coordinates, and **never** does a coding subagent infer subjective taste.

---

## 1. Five Perceptual Gate Regimes (Physics & Signal Budgets, Not Styles)

Rather than storing 50 brittle house styles, `pixel-audit --preset` validates signal budgets across **5 orthogonal gate regimes**:

| Regime (`--preset`) | `min_calm` | `max_accent` (`C* > 38`) | `max_hue_clusters` | `min_fg_de` | Domain Fit |
|---|---:|---:|---:|---:|---|
| **`minimal`** | `0.55` | `0.02` | exempt | `12.0` | Whisper minimalism, UI dashboards, monochrome coastal plates |
| **`editorial`** | `0.50` | `0.12` | `2` | `24.0` | Magazine spreads, archival halftones, phase-space terrains |
| **`chromatic-poster`** | `0.45` | `0.45` | `2` | `40.0` | High-voltage single-wedge graphic floods, Neo-Swiss × Risograph plates |
| **`dense-instrument`** | `0.28` | `0.08` | `3` (semantic) | `24.0` | Architecture schematics, `design.md` cutaways, ELK DAGs, cartography |
| **`atelier-world`** | `0.32` | `0.35` | `2` | `32.0` | Tactile craft objects, sunlit architectural plates, plein-air painting, wordless world series |

---

## 2. Six-Gene Visual Genome & Attention Budget (`B = 3.0`)

Every visual artifact decomposes into six atomic genes (`dstack_cli.py genome list-atoms`):

- **`G` (Spatial Cage):** `swiss-3col-margin`, `full-bleed-axial`, `void-80-20`, `diptych-50-50`, `axonometric-cutaway`, `plinth-profile-stage`, `telephoto-monolith-elevation`
- **`T` (Typography Temperament):** `tight-neogrotesk`, `didone-14-1`, `tabular-mono`, `vertical-brutalist`, `hand-brushed-counterpoint`, `wordless-plate` (`0.00` energy)
- **`C` (Chromatic Strategy):** `achromatic-plus-1-accent`, `single-wedge-duotone`, `fixed-6-ink-algorithmic`, `warm-platinum-mono`, `semantic-3-role`, `mineral-pigment-dyad`
- **`S` (Surface / Print Tooth):** `cotton-rag-fiber`, `risograph-fold-crease`, `cmyk-4angle-halftone`, `silver-gelatin-grain`, `clinical-zero-grain`, `artisan-inlay-craft`, `raw-mineral-limewash`, `plein-air-oil-impasto`, `matte-gouache-tempera`, `35mm-hard-daylight`
- **`O` (Hero Optical Operator):** `z-sandwich-type-behind`, `razor-slit-over-degraded`, `quantized-pixel-kinetic`, `step-repeat-echo`, `translucent-veil-refraction`, `interlaced-bezier-knot`, `exploded-plane-cutaway`, `contour-phase-terrain`, `material-culture-graft`, `deadpan-anachronism`, `scale-figure-monolith`, `carved-geological-frame`
- **`X` (Tension Law):** `rigid-cage-vs-wild-center`, `sharp-vs-destroyed`, `flat-ink-vs-macro-photo`, `micro-vs-monumental-15-1`, `silence-vs-voltage`, `craft-vs-industrial-form`, `historical-medium-vs-modern-subject`, `hard-sunlight-vs-matte-mineral`

### Non-Sloppy Constraints (`validate_genome`)
1. **Compatibility & Polar Tension Graph:** Blocks muddy clashes (e.g. `hand-brushed-counterpoint` × `exploded-plane-cutaway`, `clinical-zero-grain` × `artisan-inlay-craft`) and rewards proven polar collisions (`swiss-3col-margin` × `razor-slit-over-degraded`, `plinth-profile-stage` × `material-culture-graft`, `plein-air-oil-impasto` × `deadpan-anachronism`).
2. **Balanced Attention Budget (`B = 3.0` default):** Total gene energy must satisfy `total_energy <= budget`. Spending high voltage on chroma (`C`) or kinetic operators (`O`) forces tightening orthogonal axes (`G`, `T`, `S`). Using `wordless-plate` (`0.00`) frees budget for dense physical craft (`artisan-inlay-craft` × `material-culture-graft`).
3. **Compensated Tier 1 Transgression (`<= 1` break):** A genome may break **at most one Tier 1** rule (`T1-*`) by declaring `{rule, override_flag, compensation_note}` (`+0.20` budget surcharge). **Tier 0 (`T0-*`) breaks are strictly illegal and rejected immediately.**
4. **Compile the direction into a working genome.** `genome evolve --directions board.json` preserves each direction's claim, exact evidence quote and proof (`--mode md-visual|poster|world`). Explicit genes are validated as supplied. Without explicit genes, the compiler ranks eligible reference genomes using the brief, proof and medium. The seed breaks ties. An open brief receives up to three working proofs by default. A recovery workflow or a locked reference can use fewer. Two operational states can share typography, color and composition. Review the results in a blind pin-up when there is a meaningful choice.

---

## 3. Offline Deterministic Library Runtime (`runtime/lib_bridge.mjs`)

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

## 4. Antigravity Native Subagent Workflow & Strict Taste Separation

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
