# dstack v4.0.0 Studio Playbooks

Field workflows for the **4 Native Studio Loops** and every command in `scripts/dstack_cli.py`. Upstream brief reframing, premise-breaking, structural mistake escalation, and blinded rule ablation live in [mechanisms.md](mechanisms.md). Perceptual thresholds, the Medium Split Matrix, Z-Sandwich contracts, chromatic presets, and the Enforcement Table live in [rubrics.md](rubrics.md).

---

## Loop 1: Subject Epistemology, Medium Split & `grammar-lock`

Derive the material world, medium, and non-negotiable physics from the subject *before* writing code, prompts, or layout grids. If the brief is foggy or relies on vague adjectives, run [`reframe`](mechanisms.md#1-reframe--craft-vocabulary-reframing) and [`sharpen`](mechanisms.md#2-sharpen--brief-deepening-before-first-proof) first.

### 1.1 Subject Epistemology & Native Medium Split

1. **Interrogate the Subject's Physical Lineage**:
   - Ask: *What physical artifact, instrument, press, or archival surface would this subject naturally inhabit?* (e.g., phosphor trace on obsidian glass, botanical copperplate on warm cotton rag, thermal cartography on matte slate—never stamp one house style onto an alien subject).
   - Lock polarity (`light` vs `dark`), a 3–5 hex palette chord, and typographic temperament directly from that lineage.
2. **Route via the Native Medium Split** (see [rubrics.md](rubrics.md#native-medium-split-matrix)):
   - **Pure Raster**: Full-bleed photographic, painterly, or atmospheric plates with zero text or a single loose quoted display word and zero `< 10px` micro-copy.
   - **5-Plane Hybrid Z-Sandwich** (`matte` + `sandwich`): Covers, posters, and specimen plates needing exact display type *behind* a macro subject (`Z2` occluded by `Z3`), strict slot-count parity, or razor-sharp `< 10px` colophons and hairline rules (`Z4`).
   - **Pure Code / Interactive**: Product UI, data visualizations, scrollytelling essays, typographic specimens, and deterministic motion/shaders (`M50 <= 0.6`).

### 1.2 `grammar-lock` (Tier 0 Physics vs Tier 1 Craft Defaults)

1. **Pre-Flight Every Ink/Ground Pair with `contrast`**:
   ```bash
   scripts/dstack_cli.py contrast "#6E6A61" "#F4F1EA" --json
   ```
   - Exit `0` proves WCAG AA normal (`>= 4.5:1`) and reports CIE76 `ΔE`.
   - On exit `1`, adopt `suggested_fg_hex` (nearest luminance-corrected match at `>= 4.5:1`) or revise the ground value.
2. **Separate Unbreakable Tier 0 (`T0`) from Overridable Tier 1 (`T1`)**:
   - **Tier 0 (`T0`)** never bends: `contrast >= 4.5:1` body (`>= 3.0:1` display), `figure_ground_delta_e >= 12`, non-flat frame (`luma_std >= 2.0` or `ΔE >= 12`), valid dimensions (`>= 32x32 px`), and `M50 <= 0.6` seek parity. Any attempt to override a `T0` rule exits `1`.
   - **Tier 1 (`T1`)** craft defaults (`min_calm=0.55`, `max_accent=0.02`, `min_grain=0.0`) adapt either via `--preset` (`minimal`, `editorial`, `chromatic-poster`) or an explicit declared contract:
     ```bash
     scripts/dstack_cli.py pixel-audit frame.png \
       --override "min_calm=0.28:dense-topographic-cartography" \
       --override "max_accent=0.14:thermal-choropleth-scale"
     ```

---

## Loop 2: Proofing, Fan-Out & Hybrid Compositing

Never ship the first render and never fork three cosmetic clones. Explore wide, isolate structural winners blindly, parallelize along orthogonal planes, and composite hybrid plates deterministically.

### 2.1 `collide` — Polar-Opposite Contact-Sheet Proofing & Single-Cell Grounding

Invent fresh, high-tension visual directions by colliding polar opposites across the [6 Collision Axes](rubrics.md#6-polar-opposite-collision-axes-collide), proofing 9 directions in one 3×3 contact sheet, and promoting a single clean cell to full resolution.

1. **Generate 9 Polar-Opposite Recipes (`collide`)**:
   ```bash
   scripts/dstack_cli.py collide \
     --subject "Antique brass mechanical chronometer" \
     --n 9 --seed 42 --ledger lookdev.jsonl \
     --out-json collide_recipes.json

   # Wordless Atelier World mode (grounded in optional World DNA):
   scripts/dstack_cli.py collide \
     --subject "Vintage mechanical espresso lever" \
     --mode world --dna world_dna.json --out-json world_recipes.json
   ```
   - Poster mode balances light/dark polarity (`spread >= 0.67`), pairs polar opposites (`Flat Vector Disc × Hyper-Tactile Macro`, `Classical Didone × Dual-Gel Flash`, `80% Calm Void × Vertical Vermilion Serif`), enforces **1 Primary Skeleton + <= 1 Auxiliary Operator**, downweights operators overused in `--ledger`, and emits a ready-to-shoot `contact_sheet_prompt` with exact 1-word quoted titles. `--mode world` switches to wordless physical-world / fine-art staging (`atelier-world` preset, hard directional light, f/8–f/11 optics, zero text).
2. **Shoot a 1-Shot 3×3 Proof Sheet & Gate Spread (`crop-cell` + `diversity-check`)**:
   ```bash
   scripts/dstack_cli.py crop-cell sheet_3x3.png --split-all --out-dir cells/
   scripts/dstack_cli.py diversity-check cells/ --min-palette-de 18.0 --min-polarity-spread 0.5
   ```
   - Never ship low-res cropped tiles from a 3×3 grid as final plates.
3. **Select Blindly & Promote via Single-Cell Grounding (`crop-cell --cell N`)**:
   - Judge the top 3–6 cells in a sealed `comp-sheet --blind` arena under `[G]` Grayscale Notan and `[E]` Edge-Silhouette; pick **1 Winning Skeleton** and optionally graft **1 Winning Operator** (never average).
   - Crop **only** the winning cell (plus an optional `--grayscale` value skeleton) before style/layout transfer—never feed an uncropped 3×3 sheet into an image model (prevents neighbor-cell density bleed):
     ```bash
     scripts/dstack_cli.py crop-cell sheet_3x3.png --cell 2 --out anchor_cell02.png
     scripts/dstack_cli.py crop-cell sheet_3x3.png --cell 2 --grayscale --out anchor_cell02_gray.png
     ```
   - Enforce **Role-Separated Conditioning**: `IMAGE 1 = SUBJECT IDENTITY ONLY`, `IMAGE 2 = LAYOUT + TYPE + GRAIN ONLY (ZERO REFERENCE SUBJECT/TEXT)`, `IMAGE 3 = GRAYSCALE NOTAN SKELETON`.
   - **Slot-Count Parity & Micro-Copy Cutoff**: Match letter slot count when transferring stacked/edge-bleed display type (a 5-slot vertical column needs a 5-letter word). Keep `< 10px` billing blocks, colophons, and hairline UI out of raster prompts—promote straight to [Playbook 2.4](#24-matte--decompose--sandwich---optical-pass--5-plane-hybrid-z-sandwich-compositing).
4. **Z-Occlusion Rescue & Final Trim Gate (`pixel-audit --preset` + `safe-zone`)**:
   - If a pure-raster 3-plane Z-sandwich flips into text-on-top, try at most one targeted occlusion pass keeping `>= 50%` of each glyph's distinguishing counter unobstructed (verified via `pixel-diff --expect-change`). If it slips twice, stop re-prompting and execute **Medium Promotion** into a 5-Plane Hybrid Z-Sandwich ([`attack-the-premise`](mechanisms.md#3-attack-the-premise--premise-breaker--medium-promotion-gate)).
   - Gate the final full-res render against its chromatic preset and trim/safe zones:
     ```bash
     scripts/dstack_cli.py pixel-audit final_cover.png --preset chromatic-poster
     scripts/dstack_cli.py safe-zone final_cover.png --ratio 3:4 --bottom-band-pct 10 --out-overlay safe_preview.png
     ```

### 2.2 `comp-sheet` — Divergence Quota Arena

When building full plates or UI compositions without a 3×3 forge, enforce the **Divergence Quota (`1 Proven + 1 Cross-Hybrid + 1 Uncharted Wildcard`)**:

- **Proven**: High-confidence compositional archetype anchored in the subject's primary canon.
- **Cross-Hybrid**: Grafts a structural operator from a neighboring discipline (e.g., architectural section cut + Swiss tabular marginalia).
- **Uncharted Wildcard**: Breaks one habitual polarity, scale, or medium assumption to test whether a sharper reading exists.

1. **Build the Interactive `<agent-embed>` Arena**:
   ```bash
   # Studio Audit Mode (metrics strip, Lab swatches, PROVEN / CROSS-HYBRID / WILDCARD badges)
   scripts/dstack_cli.py comp-sheet proven.png hybrid.png wildcard.png \
     --out comp_sheet.html \
     --titles "Proven,Cross-Hybrid,Wildcard" \
     --notes "Warm cotton rag asymmetric split|Dark brass blueprint cutaway|Full-bleed monochrome lithograph" \
     --title "Hero Exploration Arena"

   # Sealed Blind Arena Mode (strips filenames, titles, notes, badges, metrics; writes answer_key.json)
   scripts/dstack_cli.py comp-sheet proven.png hybrid.png wildcard.png \
     --out blind_arena.html --blind --seed 42 --key-out answer_key.json
   ```
   - Present inline with `<agent-embed src="file://<artifact_dir>/comp_sheet.html"></agent-embed>`.
2. **Run the Three Studio Loupe Checks**:
   - **`[G]` Two-Value Notan / Grayscale Check**: Strip chroma to luminance; confirm focal subject and headline hierarchy read immediately at thumbnail distance.
   - **`[E]` Edge-Silhouette Check**: High-contrast inverted contour view; verify silhouettes separate cleanly without tangling into high-frequency noise.
   - **`[L]` 2× Synchronized Loupe**: Inspect identical normalized `(u, v)` patches across every plate simultaneously (kerning, edge halos, paper grain, specular roll-off).
3. **Graft, Never Average**: Export the **Vote & Graft** verdict JSON naming one structural geometry base plus targeted lighting or typographic grafts.

### 2.3 `plane-swarm` — Multi-Plane Studio Fan-Out

Decompose complex visual builds along orthogonal sensory planes rather than arbitrary file slices, launching parallel specialists concurrently via `invoke_subagent` with strict disjoint path ownership:

| Plane | Studio Scope | Disjoint Ownership |
|---|---|---|
| Spatial / Camera | Grid geometry, 3D stage, camera framing, trim proportions | `planes/stage.*` |
| Typography / DOM | Live SVG/DOM display type, marginalia, `< 10px` colophon, reading hierarchy | `planes/type.*` |
| Shader / Material | Keyed alpha plates, craft PBR maps, substrate grain, color grading | `planes/materials.*` |
| Motion / Audio | Single-clock `renderAt(t)`, springs, foley WAV, `M50` seek parity | `planes/timeline.*` |

- Every worker shares only the locked `grammar-lock` token contract and single-clock bus interface; zero overlapping file edits.
- Composite at integration time, capture a real PNG render, inspect with `view_file`, and gate through `pixel-audit` and `pixel-court`.

### 2.4 `matte` / `decompose` + `sandwich --optical-pass` — 5-Plane Hybrid Z-Sandwich Compositing

When pure generative raster cannot guarantee physical Z-depth occlusion, exact letter slot-count parity, or `< 10px` micro-typography, separate the photographic planes from live vector typography and composite with real optical coupling in HTML/SVG/CSS.

1. **Acquire Clean `Z0`/`Z3` Planes (Choose Native `RGBA`, `decompose`, or `matte`):**
   - **Native `RGBA` Prop (`gemini-nano-banana-3`, `background="transparent"`):** Best for fresh text-free hero objects with zero backdrop spill.
   - **Single-Call Photo Peel (`dstack_cli.py decompose`):** Best for existing photography or editorial scenes where you need a de-occluded `L0` substrate + translucent `RGBA` foreground planes (`L1..LN`) in one pass. Check `alpha_bbox_norm` in `layers_manifest.json` for subtle prop re-centering.
   - **Strict 1:1 Studio Key (`dstack_cli.py matte`):** Best when pixel-locked 1:1 registration or optical glow on pure `#000000`/`#FFFFFF` studio grounds is mandatory:
     ```bash
     # Translucent glass, glow, bioluminescence, atmospheric bloom on #000000
     scripts/dstack_cli.py matte subject_black.png --mode optical --out subject_alpha.webp

     # Opaque stone, brass, porcelain, matte specimens (exterior BFS + interior hole-fill + edge feather)
     scripts/dstack_cli.py matte subject_white.png --mode solid --out subject_alpha.webp
     ```
   - Inspect the foreground `RGBA` plate directly with `view_file` before compositing to confirm clean silhouette separation and zero halo.
2. **Assemble the Optically Coupled Z-Stack (`sandwich --optical-pass`)**:
   - Build the self-contained HTML/SVG composition with explicit depth planes and optical coupling:
     - **`Z0` Substrate**: De-occluded photo (`--bg-plate`) or procedural CSS/SVG cotton rag, litho grain, or obsidian sweep.
     - **`Z1` SVG Graphic Field**: Flat geometric disc, Suprematist counter-block, hairline margin frame, or calibrated rule grid.
     - **`Z2` Live Display Type (Behind Subject)**: Crisp HTML/SVG display headline with `mix-blend-mode: multiply` ink absorption + Sobel normal-map `<feDisplacementMap>` refraction behind translucent `Z3` alpha masks (`--optical-pass`), keeping `>= 50%` of each glyph's distinguishing counter unobstructed.
     - **`Z3` Keyed / Decomposed `RGBA` Subject**: `subject_alpha.webp` or `L01..LNN` PNG anchored cleanly across `Z2`.
     - **`Z4` Front-Interleave Vector Rule & `< 10px` Colophon**: Razor-sharp SVG hairlines, index numbers, crop ticks, and `< 10px` colophon copy at native DPI.
     - **`Z5` Unifying Analog Film Grain (`soft-light`)**: Eliminates the sterile frequency mismatch between vector type and photographic planes.
   ```bash
   scripts/dstack_cli.py sandwich --plate subject_alpha.png --bg-plate bg_L00.png \
     --optical-pass --title "QUIET" --substrate cotton --out sandwich.html
   ```
3. **Inspect 3D Exploded Z-Stack, `[O]` Optical Pass, `[G]` Notan & Optional Final `rebake`**:
   - Open the `sandwich` artifact (or embed via `<agent-embed>`) to inspect **3D Explode**, toggle **`[O]` Optical Pass** vs naive sticker, and verify **`[G]` two-value notan**.
   - Capture the production frame via Playwright PNG screenshot, inspect with `view_file`, then gate with `pixel-audit`, `safe-zone`, and `jury`. Only if `jury` flags `ROUND_TRIP_RELIGHT` (detached shadows/reflections on photographic composites — never on `dense-instrument` schematics), run one final-stage `dstack_cli.py rebake` pass after layout locks.

---

## Loop 3: See-First Pin-Up, Blind Wall Crit & Look-Dev

Never judge a visual piece from code, CSS tokens, or stdout JSON alone. Put the real pixels on the wall first, seal out confirmation bias, and advance only on single-variable measured gains.

### 3.1 See-First Multimodal Pin-Up (`view_file` + Playwright)

- **Always look at real rendered PNGs before critiquing or shipping**:
  - For raster plates (`collide`, full-res renders, `matte` cutouts): call `view_file` directly on the PNG/WebP.
  - For HTML/SVG/CSS/WebGL/hybrid Z-sandwich builds: render a deterministic full-resolution screenshot via Playwright at the target aspect ratio and call `view_file` on the resulting PNG.
- Check with your own eyes for defects metrics can dilute: matte edge halos, tangled silhouettes, busted kerning pairs, awkward glyph occlusion, unintended text clipping, and dead visual rhythm.

### 3.2 `pixel-court` + `blind-eye` — Blind Wall Crit

Eliminate confirmation bias and empty taste adjectives.

1. **Seal 2–6 Plates into a Leak-Free Contact Sheet (`blind-pack` + `blind-lint`)**:
   ```bash
   # 2-candidate A/B
   scripts/dstack_cli.py blind-pack specific.png generalized.png blind_out/ \
     --seed 42 --label-a specific --label-b generalized

   # 2-to-6 candidate wall (CANDIDATE X, Y, Z, W, V, U)
   scripts/dstack_cli.py blind-pack p1.png p2.png p3.png p4.png blind_out/ \
     --seed 42 --labels proven,hybrid,wildcard,graft_v1

   # Gate zero leaks before dispatching to any judge
   scripts/dstack_cli.py blind-lint blind_out/ --mode judge --forbidden-terms "specific,generalized"
   ```
   - `blind_sheet.jpg` is EXIF-stripped with zero filenames or source labels. Hand the judge **only** `blind_sheet.jpg` (or `--blind` `comp-sheet` HTML) and the numeric rubric.
2. **Audit Pixels Objectively (`pixel-audit`)**:
   ```bash
   scripts/dstack_cli.py pixel-audit candidate.png --min-calm 0.55 --max-accent 0.02 --min-grain 2.0
   ```
   - Inspect `mean_luma`, `warmth_rb`, `bg_grain_std`, `calm_ground_ratio`, `accent_share`, `chromatic_hue_clusters`, `figure_ground_delta_e`, `edge_entropy`, `dominant_palette`, `tier0_pass`, `tier1_pass`, and `violations[]`.
3. **Gate Written Critique with `lint-critique --unslop`**:
   ```bash
   scripts/dstack_cli.py lint-critique critique.txt --unslop
   ```
   - Any line containing a banned subjective adjective (`clean`, `modern`, `sleek`, `minimalist`, `aesthetic`, `premium`, `bold`, `stunning`, `classy`, `polished`, `cohesive`, `beautiful`, `gorgeous`, `nice`, `vibrant`, `crisp`) **must** anchor that line with a measurable token (`#RRGGBB`, `%`, `px`, `deg`, `ms`, `s`, `fps`, `LUFS`, `dB`, `x:y`, `cx`/`cy`, `box_2d`, `ΔE`/`dE`, `M50`, `O1..O6`, `A10..T99`, `T0`/`T1`, or `override:<contract>`).
   - `--unslop` also rejects AI review filler (`elevate`, `seamless`, `not just X, but Y`, `serves as`, unanchored abstract metaphor nouns). See the [Zero-Adjective Translation Cheatsheet](rubrics.md#zero-adjective-critique-translation-cheatsheet).

### 3.3 `look-dev-loop` + `visual-ledger`

Run visual refinement like a calibrated darkroom—one lever per pass, measured diff, and automatic habit/premise alarms.

1. **Pin the Baseline**: Capture `before.png`, view it via `view_file`, and record `pixel-audit` metrics.
2. **Turn ONE Visual Lever**: Mutate a single variable (key-light elevation `+12deg`, leading `1.35 -> 1.45`, rag grain `0 -> 3.8`).
3. **Prove Pixels Moved Where Intended (`pixel-diff` + `view_file`)**:
   ```bash
   scripts/dstack_cli.py pixel-diff step01.png step02.png --expect-change --out-heatmap step02_diff.png
   ```
   - Confirm `did_work_happen: true`, `changed_box_2d` matches the target zone without collateral drift, and visually confirm the new PNG with `view_file`.
4. **Log Every Keep & Revert in `visual-ledger`**:
   ```bash
   scripts/dstack_cli.py ledger lookdev.jsonl add \
     --rule T1-bg-grain \
     --premise "Warm rag ground needs micro-grain to separate from flat UI chrome" \
     --hypothesis "Add 3.8 std cotton-rag micro-grain to calm flat #F4F1EA ground" \
     --verdict kept \
     --before step01.png --after step02.png \
     --delta-e 3.1 \
     --operators paper-grain,warm-shift \
     --palette "#F4F1EA,#1B1A17,#C84B31" \
     --override "T1-min-grain=3.0:archival-print"
   ```
   - If the target regresses or breaks another rule, revert immediately and record `--verdict reverted`.
5. **Check Studio Alarms (`stats` + `diagnose`)**:
   ```bash
   scripts/dstack_cli.py ledger lookdev.jsonl stats
   scripts/dstack_cli.py ledger lookdev.jsonl diagnose
   ```
   - `habit_warning: true` (last 3+ `kept` passes repeat one primary operator): drop that reflex and reach for an orthogonal operator.
   - `premise_warning: true` (`>= 2` reverts fail the same rule or share one premise): stop tweaking and jump to Loop 4 ([`attack-the-premise`](mechanisms.md#3-attack-the-premise--premise-breaker--medium-promotion-gate) + [`correct`](mechanisms.md#4-correct--design-enforcement-ladder)).

### 3.4 `semantic-subtraction` — Subtraction & No Scrims

Defensive borders, boxes, and dark gradient scrims are telltale signs of unresolved composition.

1. **Run the Subtraction Pass**: List every card border, drop shadow, pill badge, divider, and backdrop tint. For each one ask: *"If removed, does a `T0` invariant or causal reading fail?"* If no, cut it.
2. **Fix Composition, Never Paste Scrims**: When type over photography misses `contrast` (`< 4.5:1`), never smear a dark `linear-gradient` band across the plate. Instead re-crop or shift the focal subject to carve out a calm negative-space pocket (`box_2d`), rebalance figure-ground luminance, move copy into an archival off-plate margin, or interleave via `Z2`/`Z3` Z-Sandwich.

### 3.5 `portfolio-diversity` — Anti-Sameness Gate

Keep multi-plate essays, series, and benchmark runs from collapsing into one repetitive house look.

```bash
scripts/dstack_cli.py diversity-check renders/ \
  --min-palette-de 14.0 \
  --min-polarity-spread 0.5 \
  --operators-json prompt_operators.json
```
- Audits pairwise ground + palette-chord CIE76 `ΔE` (`mean_pairwise_de`, `min_pairwise_de`, `closest_pair`), `luma_std_across_portfolio`, `polarity_balance` (`spread` in `[0, 1]`), `calm_ratio_spread`, `edge_entropy_spread`, and Shannon `operator_entropy` (flagging collapse if `> 50%` of prompts in sets `>= 4` reuse one primary operator).
- On `collapse_warning: true` (exit `1`), inspect `closest_pair` and `reasons[]`, re-derive the colliding plate from its own subject epistemology, and re-gate until exit `0`.

### 3.6 `generalization-ab` — 6-Prompt ID/OOD Dual-Pass Blind A/B

When generalizing a specialized skill or visual grammar (`A = specific` -> `B = generalized`), prove it holds in-distribution (ID) craft while eliminating out-of-distribution (OOD) style bleed.

1. **Curate the 6-Prompt Suite**: **3 ID prompts** (original domain sweet spot) + **3 OOD prompts** (shifted subject/medium testing zero domain bleed). Gate candidate prompts and workspaces with `blind-lint --mode candidate`.
2. **Seal Blind Packets**: Pack with `blind-pack` or `comp-sheet --blind`, verify with `blind-lint --mode judge`, and keep `answer_key.json`:
   ```json
   {
     "seed": 42,
     "cases": {
       "id_01": {"X": "generalized", "Y": "specific", "kind": "ID"},
       "ood_01": {"X": "specific", "Y": "generalized", "kind": "OOD"}
     }
   }
   ```
3. **Dual-Pass Order-Swapped Verdict & `grade-ab`**:
   - Judge each pair twice—original order (`prefer`) and X/Y-swapped (`prefer_swapped`). Any flip collapses to `tie`; `order_flip_rate > 0.34` triggers `position_bias_warning: true`.
   ```bash
   scripts/dstack_cli.py grade-ab \
     --verdict verdict.json --key answer_key.json \
     --metrics-a metrics_a.json --metrics-b metrics_b.json
   ```
   - **`KEEP` (exit `0`)**: Zero mechanical regression, `ood_bleed_delta <= 0`, ID & OOD parity/wins held, turn & token ratios `<= 1.25`.
   - **`REVERT` (exit `1`)**: Mechanical regression, increased OOD bleed (`delta > 0`), or ID blind loss.
   - **`TUNE` (exit `1`)**: Mixed signal (tie, elevated order-flip rate, or `> 1.25x` turn/token ratio)—refine the grammar and re-run.
4. **Verify Portfolio Range**: Run `diversity-check` across all 6 generalized `B` outputs to prove generalization did not flatten into monochrome sameness.

---

## Loop 4: Premise-Breaking, Enforcement & Studio Memory

When look-dev stalls, errors repeat across runs, or style guides bloat into dogma, escalate out of pixel-pushing into structural refinement in [mechanisms.md](mechanisms.md):

- **Stalled premise or failed raster Z-order/micro-copy (`premise_warning`)** -> [`attack-the-premise`](mechanisms.md#3-attack-the-premise--premise-breaker--medium-promotion-gate) (including Medium Promotion to 5-Plane Hybrid Z-Sandwich).
- **Recurring failure class (`>= 2` hits in `ledger diagnose`)** -> [`correct`](mechanisms.md#4-correct--design-enforcement-ladder) (encode at L1 tokens -> L2 CLI gate -> L3 parity check before L4 prose).
- **Post-run durable craft capture** -> [`reflect`](mechanisms.md#5-reflect--post-run-studio-distillation).
- **Bloated or dogmatic style-guide prose** -> [`no-prose`](mechanisms.md#6-no-prose--blinded-design-rule-ablation) (3-arm blinded ablation).
- **Zero-drift migrations & multimodal proof** -> [`visual-parity`](mechanisms.md#7-visual-parity--pixel-diff-proof--multimodal-vision-verification).
