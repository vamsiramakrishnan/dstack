---
name: dstack
description: 'Art-direction & Living Darkroom compositing stack (perceptual counterpart to pstack): craft reframing, Native Medium Split (Pure Raster vs 5-Plane Hybrid Z-Sandwich vs Live Code), polar-opposite proofing (collide, crop-cell), alpha keying (matte), 2.5D normal/depth/roughness extraction (relief), hybrid compositing (sandwich), Taste Manifold Canon/Slop geometry (taste), calibrated confidence-gated routing (jury), plane-swarm fan-out, multimodal view_file + Playwright proofing, sealed blind pin-up (blind-pack, blind-lint, lint-critique --unslop, grade-ab), pixel gates (pixel-audit, pixel-diff, safe-zone, contrast, diversity-check), and premise-breaking (ledger, attack-the-premise, correct, reflect, no-prose). Use when art-directing posters, covers, visual essays, UI, reframing briefs, or hybrid renders. Do not use for pure backend coding or bug fixes (use pstack).'
metadata:
    author: visual-essay-studio
    version: 5.0.0
license: MIT
compatibility: "Requires Python >=3.12 with Pillow (PIL); optional Playwright for HTML/hybrid proofing, Node >=20 for offline runtime/lib_bridge.mjs, and google-genai >=3.5.0 for live Embedding 2 / Decision 1 backends. Composes with pstack, visual-essay-studio, essay-gemini-art-director, and generative_ui."
---
# dstack v5.0.0 — Living Darkroom & Hybrid Compositing Stack

Perceptual counterpart to `pstack`. Fuses cold studio hygiene (`WCAG`, Lab `ΔE`, zero matte halos, tight hue budgets) with a **Bidirectional Living Darkroom**: Nano Banana 3 native `RGBA` + single-call Layer Decomposition (`decompose`), editable layered SVG (`svg-layer`), 2.5D normal/roughness relief (`relief`), optical-pass `sandwich` compositing, final-stage geometry-locked light/reflection re-bake (`rebake`), geometric Taste Manifolds ($T^+$ canon vs $T^-$ slop), and calibrated confidence-gated routing.

## Native Medium Split

Route every piece to **Pure Raster**, **5-Plane Hybrid Z-Sandwich**, or **Live Code** by each engine's native craft strength:

| Engine / Surface | Native Superpower | Never Ask It To Do |
|---|---|---|
| **Multimodal Vision + Decisions** (`view_file`, `[G]` notan, `gemini-decision-1`) | Optical pin-up critique, semantic segmentation/landmarks (`[y,x]`), and calibrated confidence gating (`jury`) | Judge rendered craft from CSS alone or eyeball exact WCAG/ΔE numbers |
| **Nano Banana 3 + Omni** (`gemini-nano-banana-3`, `gemini-omni-1.2-flash`) | Native `RGBA` cutouts (`background="transparent"`), single-call `decompose`, editable `svg-layer`, soft-mask visual doodle edits, final-stage `rebake`, `3×3 collide` sheets | Set `< 10px` colophons, replace ELK schematics (`dense-instrument`), or burn `rebake` in early loops |
| **HTML + SVG + WebGL + Playwright** (`sandwich --optical-pass` + `relief`) | 5-plane Z-Sandwich (`Z0` de-occluded/procedural substrate, `Z1` SVG field, `Z2` multiply display type + `<feDisplacementMap>` refraction, `Z3` RGBA plate + 2.5D relief, `Z4` front rule, `Z5` unifying grain) | Fake physical sculpture or macro lens refraction in flat static CSS |
| **Python CLI + Embeddings** (`scripts/dstack_cli.py`, `gemini-embedding-2`) | Deterministic `matte`, `decompose`, `svg-layer`, `relief`, `sandwich`, `rebake`, `taste`, `jury`, `pixel-audit`, `pixel-diff`, `safe-zone`, `contrast`, `blind-pack`, `grade-ab`, `diversity-check`, `ledger` | Rule unilaterally on tight ambiguous taste calls without human pin-up |

## 4 Native Studio Loops (Mapped to /pstack)

1. **Reframe & Route** *(pstack: reframe + architect)* — Sharpen vague briefs via `reframe + sharpen` (8–12 domain terms, 2–3 cross-field borrows with break points), derive material grammar via `subject-epistemology`, evolve 3 orthogonal forks via `genome evolve` (6 genes, Balanced Attention Budget `B=3.0`, `<=1` compensated Tier 1 break), query `taste antipode`, pick the Native Medium Split, and lock `grammar-lock`: unbreakable **Tier 0** physics (`contrast >= 4.5:1`, `figure-ground ΔE >= 12`, `M50` seek parity) vs overridable **Tier 1** presets (`minimal`, `editorial`, `chromatic-poster`, `dense-instrument`).
2. **Play, Decompose & Precompute in Parallel** *(pstack: arena + swarm)* — Extract `.md` specs via `md-ast` + Doc Analyst `invoke_subagent`; run `collide` for 9 polar-opposite aesthetics + `crop-cell`; shoot native `RGBA` or peel photos via `decompose` (single-call `L0..LN` + alpha `bbox` manifest) or `matte` (strict 1:1 studio cutouts), draft editable vectors with `svg-layer`, extract `relief`, fan out `plane-swarm` + `precompute` (`ELK.js`, `Culori`/`apca-w3`, `opentype.js`, `d3-contour`, `polylabel`) to native Antigravity Code Workers, assemble in `sandwich --bg-plate --optical-pass`, and pin up forks in `comp-sheet`.
3. **See-First Pin-Up, Final Re-Bake & Confidence Jury** *(pstack: interrogate + prove-it-works)* — Never ship an uninspected frame. Gate live HTML renders via `dom-audit` + `gate-render` (Playwright + `rbush` 0-overlaps + `safe-zone` + `pixel-audit` + `pixel-diff --expect-change` + `contrast` + `diversity-check` + `taste score` + `jury` [`SHIP_APPROVED` | `AUTO_FIX_HTML` | `ROUND_TRIP_RELIGHT` | `ANTIPODE_JUMP` | `HUMAN_TASTE_PINUP`]). On `ROUND_TRIP_RELIGHT` (only after layout locks, never on `dense-instrument`), run final-stage `rebake` (geometry-locked light/reflection pass gated by `pixel-diff` + `jury`), inspect pixels via `view_file` + `[G]` notan, and seal reviews with `blind-lint`, `blind-pack`, `lint-critique --unslop`, and `grade-ab`.
4. **Premise Break & Encode** *(pstack: attack-the-premise + correct + no-prose)* — Log hypotheses, premises, rule IDs, ΔE, and verdicts in `visual-ledger`. On `premise_warning` (`>= 2` reverts), break the premise (promote failed pure-raster Z-order/micro-copy to Hybrid Z-Sandwich; fix composition, never scrims; cut clutter via semantic subtraction). Encode recurring fixes via `correct`, distill canon picks into $T^+$ / $T^-$ + `reflect`, and prune dead prose via `no-prose` ablation.

## Reference Routing

| Studio Phase / Need | Reference |
|---|---|
| **Stage 0 Concept-First (START HERE)**: Hide-the-Text Test, Anti-Cliché Guard, 4-World Pin-Up, Anti-Delusion | [references/concept-first.md](references/concept-first.md) |
| **Zero-Chrome 3D Cinema Decks**: Dual-FBO GLSL Transitions, Multi-Beat Scenes, Procedural Audio, Per-Scene Subagents | [references/cinema-presentations.md](references/cinema-presentations.md) |
| Product Surface Modes (`operate`/`read`/`persuade`/`experience`), 8 Steering Verbs, `DESIGN.md` & Responsive/A11y | [references/product-modes-and-steering.md](references/product-modes-and-steering.md) |
| Three.js ↔ NB 3 Optical Bridge (5 modes), 100× domain stack & 7 native Antigravity `/swarm` workflows | [references/workflows.md](references/workflows.md) |
| Visual Genome (`B=3.0`), 4 regimes (`dense-instrument`), offline JS libraries, Antigravity native subagents | [references/genome-and-harness.md](references/genome-and-harness.md) |
| Living Darkroom (NB 3 `decompose`, `svg-layer`, soft-mask edits, `relief`, optical-pass, `rebake`, `taste`, `jury`, 2D→3D) | [references/living-darkroom.md](references/living-darkroom.md) |
| Medium Split, `collide`, `plane-swarm`, `matte`/`sandwich`, `comp-sheet`, `pixel-court`, `look-dev-loop`, diversity | [references/playbooks.md](references/playbooks.md) |
| `reframe + sharpen`, Native Reframe Writer, `attack-the-premise`, `correct`, `reflect`, `no-prose`, `visual-parity` | [references/mechanisms.md](references/mechanisms.md) |
| Tier 0/1 `grammar-lock`, `pixel-audit --preset`, Alpha Keying / Z-Sandwich contract, Enforcement Ladder | [references/rubrics.md](references/rubrics.md) |

## CLI Toolkit (scripts/dstack_cli.py + darkroom + genome + tooling + product + cinema)

Python >=3.12 + PIL + optional Playwright & cached Node JS libraries (`0` pass, `1` gate fail, `2` error; `--help` zero CWD writes):

- **Stage 0 Concept, Product Modes & DOM/A11y**: `pitch-worlds` (4 orthogonal Narrative Visual Worlds), `concept-check` (Hide-the-Text + dual AI-neon & beige-prop cliché scanner), `design-md` (codebase token/WCAG scan → `DESIGN.md`), `steer` (8 verbs × 4 Surface Modes × 3 dials), `genome` (`list-atoms`/`validate`/`evolve`), `md-ast`, `precompute`, `dom-audit` (`--responsive` + `--a11y` + `rbush`), `gate-render`.
- **Zero-Chrome 3D Cinema & Darkroom**: `cinema-scaffold` (modular `scenes/01..NN.js` for parallel subagents), `cinema-bundle` (zero-CDN Three.js + Dual-FBO transitions + Web Audio foley → 1 HTML), `cinema-qa` (Playwright WebGL beat-by-beat + transition sheet), `collide`, `crop-cell`, `matte`, `decompose`, `svg-layer`, `relief`, `sandwich`, `rebake`, `three-stage`, `deck`, `clay-bake`.
- **Taste & Confidence Routing**: `taste` (`add --pole positive|negative|history` / `score` / `antipode`), `jury` (calibrated confidence router + optional `--compare` & `gemini-decision-1`).
- **Pixel Gates**: `safe-zone`, `pixel-audit` (`minimal`|`editorial`|`chromatic-poster`|`dense-instrument`|`expressive-narrative`), `pixel-diff` (`--expect-change` + heatmap), `contrast`, `diversity-check`.
- **Blind Pin-Up & Ledger**: `blind-lint`, `blind-pack`, `comp-sheet`, `lint-critique` (`--unslop`), `grade-ab`, `ledger` (`add`/`stats`/`diagnose`).

## 4 Reverse Lessons for /pstack

1. **Confidence-gated pin-ups prevent silent over-automation** — Auto-heal deterministic physics; yield low-confidence forks to human judgment.
2. **Geometric canons ($T^+$ / $T^-$) outscale sprawling lint prose** — Contrastive attraction/repulsion vectors capture style without doc bloat.
3. **Round-trip bidirectional synthesis beats one-shot pipes** — Feeding optically coupled browser renders into final-stage `rebake` marries physics and crisp vector code.
4. **Up-front budgets & sensory proofs catch hidden regressions** — Attention/layer budgets (`B=3.0`), `rbush` overlap checks, notan views, and pixel diffs expose flaws missed by unit assertions.

## Studio Gotchas

- **`"ok": true` NEVER means good art** — Green CLI checks only verify layout hygiene, NOT conceptual wit or beauty. Pass `concept-check` (Hide-the-Text Test) and pin up **4 radically different visual worlds** (`pitch-worlds`) for the user *before* generating full decks.
- **Ban BOTH purple AI slop AND beige hotel-lobby prop slop** — Never default to travertine plinths, brass orbs, glass prisms, or empty Kinfolk rooms unless native to the subject; use `--preset expressive-narrative` for rich illustration/cinema so hygiene gates don't sterilize color.
- **No raw 3×3 sheets or blind CSS-only sign-off** — Always pull cells with `crop-cell` and inspect Playwright PNGs with `view_file` + `[G]` notan.
- **Zero coding-agent taste inference** — Keep native coding subagents on AST/library wiring and `gate-render` repair; leave taste to real human pin-ups, $T^+$/$T^-$, and `gemini-decision-1`.
- **Guard `decompose` registration & `rebake` budget** — Check `layers_manifest.json` `alpha_bbox_norm`; run `rebake` only as final polish after layout locks, never on `dense-instrument` schematics.
- **Never breach Tier 0 or leak blind runs** — Gate blind packets with `blind-lint`, keep contrast/figure-ground unbreakable, break stalled premises cleanly.