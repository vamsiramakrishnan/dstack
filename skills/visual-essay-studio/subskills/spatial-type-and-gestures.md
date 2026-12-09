# Sub-Skill: World-Native Spatial Typography, Clearance Geometry & Isomorphic Touch

Never stack beats in a fixed `.story-layer` sidebar column (*slide-deck slop*). Keep stage copy inside the world's spatial grammar while placing full `essay.md` prose in semantic HTML (`D16`).

## 1. Layer 1 · Universal Quantitative Invariants (Rigid)
- **Zero-Hex CSS Custom Property Injection (`D10`, `D30`)**: Never write `#xxxxxx` literals in `index.template.html` or CSS (`bin/vstudio verify-contract .` flags `D30`). Inject `TOKENS.palette` onto `:root` at boot (`applyRootTokens()` → `--field`, `--ground`, `--ink`, `--paper`, `--accent`) and reference `var(--token)` everywhere in HTML, CSS, and SVG.
- **Readability & Spatial Restraint Floors**: Contrast `>= 4.5:1` across all captions, pins, and HUD tabs; `calm_ground_ratio >= 0.55`; `accent <= 2%`; `0px` horizontal overflow (`1440×900` & `390×844`); `0` text-box overlaps; `0` clipped glyphs.
- **Ban Orphaned Mid-Frame Hairlines (`T11`)**: Never draw decorative full-width horizontal lines behind Z-split words — they collide with 3D meshes and duplicate the `horizon` datum ruler.
- **Zero Ellipsis Chopping & Double-Escaping (`R1.4`, `D51`)**: Never chop pin words with `…` ellipses and never double-escape entities inside `<code>` tags (write literal `<code><EOS></code>`, not `<code>&lt;EOS&gt;</code>`, when `editorial.js` calls `escapeHtml()`).
- **Single Phonetic Header & Inline Counterfactual Dock (`T11`, `K15`)**: Display top-left phonetic headers on `S1` only (`sceneIdx === 0`). Place live counterfactual Break-It triggers (`#dock-break-btn`) inline inside `.explore-controls` (single-row `flex-wrap: nowrap` on `390px` phone) — zero floating corner inset boxes.

## 2. Layer 2 · Clearance Geometry Law (Computed Anchors, Never Hardcoded Magic Percentages)
Never force rigid magic `top` percentages onto arbitrary HUD heights, aspect ratios, or 3D silhouettes. Compute Z-split display and pin placement from live layout geometry:
1. **Vertical HUD Clearance**:
   $$\text{wordTop} \ge \text{hudBottom} + 24\text{ px}$$
   Measure the bottom edge of the active top HUD stack (`#narration-wrap` + `.hud-telemetry` in Mode B, or chapter header in Mode A/C) so display glyphs never collide with narration or telemetry at either `1440×900` or `390×844`.
2. **Outside-Silhouette Exclusion & Margin Pin Gutters (`R1.4`, `D51`)**:
   - Place Z-split display words and route `1px` `45°` SVG `<polyline>` shelves **strictly outside** the projected 3D specimen bounding box (`<= 0.35 * vw` left gutter, `>= 0.76 * vw` right gutter on desktop) over a `1px 4px` `var(--field)` label backing (`>= 4.5:1` contrast, e.g. `13.6:1`).
   - On Mode B cutaway stages with `4A` diegetic faceplates, place on-part stamps strictly on the **outer bezel**, never over the live screen.
   - In Mode C, anchor live vector DOM typography strictly inside verified `safe_negative_zones[]` from `photo_reading.json`.
3. **Worked Desktop Example (`e.g.` `1440×900` Mode B Ulm Spread)**: When top-left `#narration-wrap` + `.hud-telemetry` terminates around `36.5%` viewport height and the 3D apparatus occupies `[0.36..0.75] * vw`, the Clearance Geometry Law yields `.z-word-left` at `top: 39.2%` (`>= hudBottom + 24px`) and `.z-word-right` at `top: 12.2%`. Treat those exact percentages as a solved example for that geometry—not a universal constant across every layout or viewport.

## 3. Six Spatial Type Topologies & Isomorphic Touch (`R3.3`)
- Rotate across `z-split-figure-ground`, `3d-specimen-pins`, `3d-svg-textpath-curve` (`min chord >= 390 px`), `sky-flythrough-letters`, `coupled-oscillator-flock`, and `tactile-ritual-circle`.
- Expose direct-manipulation drag-to-swirl (`±38°`), `2.15×` click-part cutaway zoom, and stage counterfactual toggles (`touch-action: pan-y`) zeroed automatically when `?p=` is active (`M50 <= 0.6`).
