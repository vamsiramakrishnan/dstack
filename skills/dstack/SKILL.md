---
name: dstack
description: 'Art-direction & Living Darkroom compositing stack (perceptual counterpart to pstack): craft reframing, Native Medium Split (Pure Raster vs 5-Plane Hybrid Z-Sandwich vs Live Code), polar-opposite proofing (collide, crop-cell), alpha keying (matte), 2.5D normal/depth/roughness extraction (relief), hybrid compositing (sandwich), Taste Manifold Canon/Slop geometry (taste), calibrated confidence-gated routing (jury), plane-swarm fan-out, multimodal view_file + Playwright proofing, sealed blind pin-up (blind-pack, blind-lint, lint-critique --unslop, grade-ab), pixel gates (pixel-audit, pixel-diff, safe-zone, contrast, diversity-check), and premise-breaking (ledger, attack-the-premise, correct, reflect, no-prose). Use when art-directing posters, covers, visual essays, UI, reframing briefs, or hybrid renders. Do not use for pure backend coding or bug fixes (use pstack).'
metadata:
    author: visual-essay-studio
    version: 5.0.0
license: MIT
compatibility: "Requires Python >=3.12 with Pillow (PIL); optional Playwright for HTML/hybrid proofing, Node >=20 for offline runtime/lib_bridge.mjs, and google-genai >=3.5.0 for live Embedding 2 / Decision 1 backends. Composes with pstack, visual-essay-studio, visual-essay, essay-gemini-art-director, essay-tactic-composer, modern-web-guidance, web-app-development, and generative_ui."
---
# dstack v5.0.0 — Query-Grounded Art-Direction, Living Darkroom & 3D Cinema Stack

Perceptual counterpart to `pstack`. **Style-agnostic craft & compositing engine** — never imposes a hardcoded house palette or prop list; every visual world, lighting key, metaphor, and typographic voice is derived from the **user's query, subject epistemology, and references**. Fuses perceptual hygiene (`WCAG`, Lab `ΔE`, zero matte halos) with Nano Banana 3 `RGBA` + `decompose` + `svg-layer` + `relief` + `sandwich --optical-pass` + `rebake`, Three.js Zero-Chrome 3D Cinema (`PMREMGenerator` IBL, `PCFSoftShadowMap`, Dual-FBO transitions, `createOverlay`), reference-seeded Taste Manifolds ($T^+$ / $T^-$), and unified cross-skill clocks (`window.renderAt(t)` / `window.__essay` + `pstack` `decisions.tsv`).

## Native Medium Split

Route every piece to **Pure Raster**, **5-Plane Hybrid Z-Sandwich**, or **Live Code** by each engine's native craft strength:

| Engine / Surface | Native Superpower | Never Ask It To Do |
|---|---|---|
| **Multimodal Vision + Decisions** (`view_file`, `[G]` notan, `gemini-decision-1`) | Art-Director pin-up critique, semantic landmarks (`[y,x]`), and calibrated confidence gating (`jury`) | Sign off in QA-only mode (`console_errors==0`) without judging fit to the user's query |
| **Nano Banana 3 + Omni** (`gemini-nano-banana-3`, `gemini-omni-1.2-flash`) | Native `RGBA` cutouts, single-call `decompose`, editable `svg-layer`, soft-mask edits, final-stage `rebake`, `3×3 collide` sheets | Set `< 10px` colophons, replace ELK schematics (`dense-instrument`), or burn `rebake` early |
| **HTML + SVG + WebGL Cinema** (`sandwich --optical-pass`, `cinema-bundle`) | 5-plane Z-Sandwich (`Z0..Z5`) & Zero-Chrome 3D Cinema (`PMREMGenerator` IBL, `PCFSoftShadowMap`, Dual-FBO shaders, `createOverlay`) | Force one frozen house aesthetic across queries or ship unlit plastic 3D without matching light |
| **Python CLI + Embeddings** (`scripts/dstack_cli.py`, `gemini-embedding-2`) | Query-aware `concept-check --query`, `cinema-qa`, `matte`, `decompose`, `relief`, `sandwich`, `rebake`, `taste`, `jury`, `pixel-audit`, `pixel-diff`, `safe-zone`, `contrast`, `blind-pack`, `grade-ab`, `diversity-check`, `ledger` | Rule unilaterally on tight ambiguous taste calls without human pin-up |

## 4 Native Studio Loops & Cross-Skill Interoperability

1. **Write First, Derive Imagery Second, Design Third** *(pstack: reframe + architect; visual-essay-studio Wave 0)* — Lock the **first-principles causal writing spine** *before* inventing props (`reframe + sharpen`, `Base mechanism -> Boundary -> Next primitive -> Combined capability -> Bottleneck`), then derive mechanistic imagery that physically enacts each step (`subject-epistemology`), verify via `concept-check --query "<user query>" [--technical]`, evolve divergent forks via `genome evolve` (`B=3.0`) / `pitch-worlds` / `taste antipode`, and lock **Tier 0** physics (`contrast >= 4.5:1`, `figure-ground ΔE >= 12`, `M50` seek parity) vs **Tier 1** presets (`minimal`, `editorial`, `chromatic-poster`, `dense-instrument`, `expressive-narrative`).
2. **Play, Decompose & Build in Parallel** *(pstack: arena + swarm; modern-web-guidance; web-app-development)* — Run `collide` + `crop-cell`; peel layers via `decompose`/`matte` + `svg-layer` + `relief`; or scaffold modular 3D scenes via `cinema-scaffold`, fanning out `plane-swarm` / disjoint scene files to parallel subagents and assembling via `cinema-bundle` / `sandwich` / `comp-sheet`.
3. **See-First Pin-Up, Cross-Skill QA & Re-Bake** *(pstack: interrogate; visual-essay-studio; generative_ui)* — Gate web UI via `dom-audit --responsive --a11y` + `gate-render`, and gate 3D decks via `cinema-qa` (verifying `cross_skill_bus_ok` [`window.renderAt(t)` + `window.__essay` for `bin/vstudio verify-contract`, `seek-gate`, and `render-mp4`] + optional `--manifold <ref.json>` alignment). Run final `rebake` only after layout locks; inspect renders via `view_file` (`blind-lint`, `blind-pack`, `lint-critique --unslop`, `grade-ab`), and deliver standalone artifacts with `ArtifactMetadata` (`UserFacing: true`).
4. **Premise Break & Encode** *(pstack: attack-the-premise + show-me-your-work)* — Log iterations in `ledger` and export `decisions.tsv` (`ledger <file> export-tsv --out decisions.tsv`) for `pstack`. On `premise_warning` (`>= 2` reverts), break the premise cleanly (`correct`, `reflect`, `no-prose`).

## Reference Routing

| Studio Phase / Need | Reference |
|---|---|
| **Stage 0 Writing → Mechanistic Imagery → Design**: Causal Spine, Earned vs Unearned Defaults, `pitch-worlds` | [references/concept-first.md](references/concept-first.md) |
| **Zero-Chrome 3D Cinema Engine**: IBL, Soft Shadows, Dual-FBO Shaders, `createOverlay`, Cross-Skill Bus | [references/cinema-presentations.md](references/cinema-presentations.md) |
| Product Surface Modes (`operate`/`read`/`persuade`/`experience`), 8 Steering Verbs, `DESIGN.md` & A11y | [references/product-modes-and-steering.md](references/product-modes-and-steering.md) |
| Three.js ↔ NB 3 Optical Bridge (5 modes), 100× domain stack & 7 native Antigravity `/swarm` workflows | [references/workflows.md](references/workflows.md) |
| Visual Genome (`B=3.0`), 4 regimes (`dense-instrument`), offline JS libraries, Antigravity native subagents | [references/genome-and-harness.md](references/genome-and-harness.md) |
| Living Darkroom (NB 3 `decompose`, `svg-layer`, soft-mask edits, `relief`, optical-pass, `rebake`, `taste`, `jury`) | [references/living-darkroom.md](references/living-darkroom.md) |
| Medium Split, `collide`, `plane-swarm`, `matte`/`sandwich`, `comp-sheet`, `pixel-court`, `look-dev-loop`, diversity | [references/playbooks.md](references/playbooks.md) |
| `reframe + sharpen`, Native Reframe Writer, `attack-the-premise`, `correct`, `reflect`, `no-prose`, `visual-parity` | [references/mechanisms.md](references/mechanisms.md) |
| Tier 0/1 `grammar-lock`, `pixel-audit --preset`, Alpha Keying / Z-Sandwich contract, Enforcement Ladder | [references/rubrics.md](references/rubrics.md) |

## CLI Toolkit (scripts/dstack_cli.py + darkroom + genome + tooling + product + cinema)

- **Stage 0 Causal Spine, Query Concept, Product Modes & DOM/A11y**: `ladder-check` (`Solves -> Mechanism -> Unblocks -> Next Problem`), `concept-check` (`--query "<user query>" --technical`), `pitch-worlds`, `design-md`, `steer`, `genome`, `md-ast`, `precompute`, `dom-audit` (`--responsive --a11y`), `gate-render`.
- **Zero-Chrome 3D Cinema & Darkroom**: `cinema-scaffold`, `cinema-bundle` (zero-CDN Three.js + IBL/shadows + `createOverlay` [`kicker`/`text`/`sub`/`bridge`] + LRU GPU `park()` + `[L]` Causal Ladder + `window.renderAt`/`window.__essay`), `cinema-qa` (Playwright WebGL + Cross-Skill Bus + optional `--manifold`), `collide`, `crop-cell`, `matte`, `decompose`, `svg-layer`, `relief`, `sandwich`, `rebake`, `three-stage`, `deck`, `clay-bake`.
- **Taste, Pixel Gates & pstack Bridge**: `taste`, `jury`, `safe-zone`, `pixel-audit`, `pixel-diff`, `contrast`, `diversity-check`, `blind-lint`, `blind-pack`, `comp-sheet`, `lint-critique --unslop`, `grade-ab`, `ledger` (`add`/`stats`/`diagnose`/`export-tsv`).

## 4 Reverse Lessons for /pstack

1. **Writing spine precedes visual metaphor** — Derive mechanisms from first principles before choosing props; never let pretty props dictate empty slogans.
2. **Query-seeded canons ($T^+$ / $T^-$) beat hardcoded lint rules** — Seed manifolds from the user's reference or chosen proof fork, never one global style.
3. **Engine physics serves any aesthetic** — Proper IBL, shadows, and FBO typography make dark, bright, graphic, or tactile worlds equally convincing.
4. **Shared clocks unify skills** — Exposing `window.renderAt(t)` + `window.__essay` + `decisions.tsv` lets `dstack`, `visual-essay-studio`, `visual-essay`, and `pstack` compose zero-friction.

## Studio Gotchas

- **Never invent imagery before locking the writing spine** — For technical or explanatory queries, establish the step-by-step causal argument first, then derive mechanisms that enact those exact steps, then design typography and layout.
- **Never hardcode an aesthetic — derive from the user's query** — No material, palette, or lighting mood is globally mandated or banned; only flag *unearned* stock defaults disconnected from `--query`.
- **`"ok": true` NEVER means good art** — Always inspect renders and `cinema_qa_sheet.jpg` via `view_file` as an Art Director checking coherence, material honesty, and fidelity to the user's intent/reference.
- **Zero coding-agent taste inference** — Keep coding subagents on verified briefs; keep Tier 0 unbreakable, guard `decompose`/`rebake` budgets, and gate blind runs with `blind-lint`.