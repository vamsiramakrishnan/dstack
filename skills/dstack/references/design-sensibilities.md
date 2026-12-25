# Design Sensibilities Canon (24 Operational Lineages)

Taste is encodable when reduced to causal rules. This reference translates 24 foundational graphic, typographic, industrial, information, and interaction design lineages into concrete invariants, numeric thresholds, borrowable blocks, and deterministic checks for `dstack`.

## Surface Routing Matrix

Pick the primary surface first, then load its sensibility stack and borrowable blocks from `exemplars/blocks/`. The checks that a page must pass are in its row of the table in `SKILL.md`. The `pixel-audit` preset here is a guide to how calm the style is. A page that needs a large red warning can miss it and still be right.

| Surface | Primary Sensibility Stack | Target Density & Rhythm | Preset |
|---|---|---|---|
| **Editorial / Docs / Essay** | Müller-Brockmann · Bringhurst · Kenya Hara · Tufte · Stripe Docs | `45–75ch` measure, `1.45–1.6` leading, `>= 50%` quiet ground, direct-labeled figures | `swiss-grid` |
| **Product Workspace / App** | Linear · Apple HIG · Don Norman · Steve Krug · Refactoring UI · Emil Kowalski | Box-less tonal separation, `⌘K` + single-key shortcuts, `< 300ms` ease-out, zero-motion keyboard nav | `product-ui` |
| **Instrument / Hardware / Control** | Dieter Rams · Teenage Engineering · SBB CFF FFS · Susan Kare · Bret Victor | Matte neutral chassis, 1:1 semantic color-coded triggers/encoders, live scrub feedback | `dense-instrument` |
| **High-Density Ops / Terminal** | Bloomberg Terminal · SBB Timetable · Edward Tufte · Donis Dondis | Tabular monospace columns, `1px` hairlines, semantic-only peripheral color, multi-pane visibility | `dense-instrument` |
| **Checkout / Guided Flow** | Stripe Checkout · Steve Krug · Don Norman · Refactoring UI | Progressive disclosure, forgiving auto-formatted inputs, non-scolding inline errors, work preserved on retry | `product-ui` |
| **Public Status / Departures / Notice** | SBB CFF FFS · Massimo Vignelli · Don Norman · Dieter Rams | One block per route or service, the next time as the largest type, status in words as well as color, readable at arm's length in the sun | `swiss-grid` |
| **Diagram / Map / Wayfinding** | Massimo Vignelli · SBB CFF FFS · Edward Tufte · Susan Kare · Paul Rand | `45°/90°` octilinear schematic topology, direct labels, unmistakable `16–24px` silhouettes | `swiss-grid` |

## When data is old, missing or broken

Design these with the first version, not after it. People meet them on the worst day.

| State | Show |
|---|---|
| **Old data** | Its age, not only its time: "Updated 14:12, 8 minutes ago". Say so in the headline once it is too old to act on |
| **Offline** | The last data that arrived, marked as old, and where else to ask |
| **Failed** | What failed, what still works, and one next step. Keep what the person has typed |
| **Empty** | Why it is empty, and how to fill it |
| **Loading** | The layout with the previous data in it. A spinner only when there is none |

---

## Pillar 1 — Spatial Grid, Visual Syntax & Material Restraint

1. **Josef Müller-Brockmann (Swiss Modular Grids):** Construct every layout on an explicit mathematical column/row grid (`12` columns desktop, `6` tablet, `4` mobile) with consistent optical gutters (`16–24px`). Prefer **objective asymmetry** anchored on shared vertical guide rails over timid centered stacking. Every block edge must align to a grid line.
2. **Donis Dondis (*A Primer of Visual Literacy*):** Enforce **leveling vs. sharpening**—eliminate ambiguous near-misses (`2–5px` accidental offsets, near-equal weights, almost-matching greys). Elements must either align flush on the exact same axis/value or separate decisively so figure-ground tension, grouping by proximity, and directional balance read instantly.
3. **IBM Graphic Design Guide (Rand · Noyes · Vignelli · Unimark):** Maintain structural identity cohesion across every surface—headers, tables, empty states, docs, and controls share one modular rhythm, restrained horizontal dividing bands/stripes, and disciplined typographic hierarchy.
4. **Paul Rand (Form & Function):** Form *is* content. Favor unmistakable geometric silhouette, meaningful visual contrast, and earned structural wit over sterile corporate template uniformity. Remove every element whose silhouette or role cannot justify itself.
5. **Kenya Hara (*Designing Design*):** Design **emptiness (`Ma` / receptive void)** rather than bare minimalism—quiet paper/linen/stone ground is an active vessel that holds attention, not leftover space to stuff with badges. Practice *exformation* (making familiar mechanisms freshly perceptible through tactile, haptic material cues).
6. **Dieter Rams (Braun Industrial Design):** *"Less, but better."* Keep the surrounding chassis quiet, honest, and unobtrusively neutral (`#EDEBE5` warm aluminum/chalk or matte charcoal). Reserve saturated hue strictly for **functional semantic coding** (e.g. Braun's green = start/confirm, red = stop/destructive, amber = live/caution, grey = neutral utility). Zero decorative chrome.

**Borrow:** [swiss-typographic-tokens.css](../exemplars/blocks/swiss-typographic-tokens.css) (12-column grid, 4px spacing scale, box-less separation, Braun/Hara tokens).

---

## Pillar 2 — Typography, Information Architecture & Intentional Density

7. **Robert Bringhurst (*Elements of Typographic Style*):**
   - Lock running prose measure to **`45–75ch`** (target `65ch`); never let body paragraphs span a `1440px` viewport.
   - Set leading proportional to measure (`1.45–1.6` for prose, `1.05–1.2` for large display headings).
   - Enable `font-variant-numeric: tabular-nums` on every table column, price, counter, clock, and KPI so digits align vertically and never jitter during live updates.
   - Track uppercase micro-labels (`+0.05em` to `+0.10em`); never letterspace lowercase text or apply faux bold/oblique/horizontal stretch.
   - Constrain each view to `<= 2` font families (plus mono for code/data) and a harmonic type scale (`<= 5` distinct sizes per screen).
8. **Edward Tufte (Information Design):**
   - Maximize **data-ink ratio**—delete heavy chart gridlines, outer chart boxes, redundant drop shadows, and 3D distortion.
   - Use **direct labeling** on curves, bars, and endpoints instead of forcing eyes to ping-pong to a detached legend.
   - Prefer **small multiples** sharing a locked Y-axis for comparison and **word-sized inline sparklines** beside metrics (`tufte-data-micro.js`).
   - Separate layers via low-contrast muted hairlines (`1px` tinted neutral) so micro details and macro trends coexist cleanly.
9. **Massimo Vignelli (NYC Subway Map & Unigrid):**
   - Practice **diagrammatic / topological honesty**: strip irrelevant geographic or structural noise so relationships read at a glance via `45°/90°` octilinear lines, distinct semantic color channels, and clean transfer nodes.
   - Anchor complex multi-column editorial spreads with a decisive structural header band (Unigrid discipline) instead of floating miscellaneous widgets.
10. **SBB CFF FFS Design System (Swiss Federal Railways):**
    - Engineer for **glanceable operational legibility under time pressure**: stark high-contrast neutral grounds (`>= 15:1` ink), **one singular authoritative signal accent** (`#C60018` / signal red) reserved for urgent status or primary action, strict tabular timetable alignment, and unambiguous distance-readable pictograms.
11. **Bloomberg Terminal (Expert Information Density):**
    - Density is a feature when earned by expert workflows—never artificially inflate whitespace on operational terminals just to mimic a marketing page.
    - Achieve scannable density through **strict tabular monospace grids**, hairline `1px` cell dividers, simultaneous multi-pane visibility (avoid hiding live context behind modals), and **semantic-only color** (amber/emerald/crimson/cyan on quiet matte `#0D1014` charcoal) so anomalies pop peripherally.

**Borrow:** [tufte-data-micro.js](../exemplars/blocks/tufte-data-micro.js) (zero-chartjunk sparklines, shared-scale small multiples, Vignelli octilinear routes) + [swiss-typographic-tokens.css](../exemplars/blocks/swiss-typographic-tokens.css).

---

## Pillar 3 — Relational Color & Mineral Pigment Chords

12. **Josef Albers (*Interaction of Color*):**
    - **Color is strictly relational, never absolute.** The same hex reads lighter on charcoal and darker on ivory (simultaneous contrast / Bezold effect). Always verify foreground, muted text, and borders *against the actual rendered ancestor background*—never from an isolated swatch sheet.
    - Establish **luminance/value hierarchy before hue** (squint / grayscale test): if hierarchy collapses in grayscale, hue cannot save it.
    - Tint neutral greys subtly toward the surface temperature (warm bone-slate on parchment, cool blue-slate on obsidian) rather than lifeless `#808080`.
13. **Sanzo Wada (*Haishoku Sōkan* / *A Dictionary of Color Combinations*):**
    - Replace generic Tailwind indigo-on-slate defaults with disciplined 2-, 3-, or 4-color mineral/pigment chords pairing a calm low-chroma ground with unexpected warm/cool mineral accents.

### Verified Relational Chords (WCAG 2.1 AA/AAA Checked via `dstack_cli.py contrast`)

These are checked for contrast. They are not a recommendation: half of them are cream with a red or brown accent, and that has become a habit. First take the colors from the subject's own world, and check them with `contrast`. Use a chord when the subject gives none.

| Chord ID (`data-chord`) | Lineage | Ground | Surface | Primary Ink | Muted Ink | Accent 1 | Accent 2 |
|---|---|---|---|---|---|---|---|
| `wada-vermilion-bone` | Sanzo Wada · Editorial | `#F4EFE4` | `#FAF7F0` | `#1E1B18` (`14.9:1`) | `#5E574E` (`6.2:1`) | `#B63322` (`5.2:1`) | `#1F4B6E` (`8.0:1`) |
| `wada-indigo-ochre` | Sanzo Wada · Cartographic | `#F2EFE9` | `#FAF8F4` | `#182230` (`14.0:1`) | `#4E5968` (`6.2:1`) | `#234978` (`8.0:1`) | `#8F5A12` (`5.0:1`) |
| `wada-moss-persimmon` | Sanzo Wada · Print | `#EFECE4` | `#F8F6F0` | `#1F261E` (`13.1:1`) | `#525B50` (`6.0:1`) | `#3D5A40` (`6.5:1`) | `#B33F24` (`4.9:1`) |
| `braun-dieter` | Dieter Rams · Braun | `#EDEBE5` | `#F7F6F2` | `#1B1B1A` (`14.5:1`) | `#575652` (`6.2:1`) | `#1D6B3C` (`5.5:1`) | `#BF2E1A` (`4.9:1`) |
| `sbb-signal` | SBB CFF FFS · Civic | `#F6F6F6` | `#FFFFFF` | `#111111` (`17.5:1`) | `#525252` (`7.2:1`) | `#C60018` (`5.7:1`) | `#2D327D` (`10.4:1`) |
| `hara-ma-linen` | Kenya Hara · *Ma* | `#F7F5F0` | `#FDFCFA` | `#1D1C1A` (`15.6:1`) | `#605D57` (`6.0:1`) | `#6B4E3D` (`6.9:1`) | `#2E4052` (`9.8:1`) |
| `bloomberg-terminal` | Bloomberg · Dense Ops | `#0D1014` | `#141920` | `#E8ECF1` (`16.1:1`) | `#93A0B0` (`7.2:1`) | `#F0A500` (`9.2:1`) | `#36C98C` (`9.0:1`) |
| `linear-calm-dark` | Linear · Workspace | `#101216` | `#171A21` | `#ECEFF4` (`16.3:1`) | `#949CAE` (`6.8:1`) | `#7A9BFF` (`7.1:1`) | `#E06C60` (`5.8:1`) |

---

## Pillar 4 — Affordances, Iconography, Direct Manipulation & Live Causality

14. **Susan Kare (Original 1984 Mac Icons):** Engineer icons for **extreme pixel economy (`16–24px`)**. Snap strokes to integer/half-pixel grids, keep silhouettes instantly recognizable without labels, and favor concrete human visual metaphors over abstract geometric swirls.
15. **Don Norman (Affordances & Signifiers):** Close the Gulfs of Execution and Evaluation:
    - Every interactive element needs an unmistakable **signifier** before hover (never hide actions inside unlabeled mystery-meat icons or plain unstyled `<div>`s).
    - Use **natural mapping** (slider direction, button position, and control order mirror spatial/causal effect) and **forcing constraints** (prevent invalid inputs before error).
    - Deliver immediate visible state feedback on pending, success, failure, and recovery.
16. **Steve Krug (*Don't Make Me Think*):** Eliminate cognitive friction:
    - Keep navigation, search, and primary actions in **conventional, self-evident locations** where novelty only slows comprehension.
    - **Omit needless words**—cut explanatory copy in half, then cut it in half again; let visual hierarchy and crisp labels carry meaning.
    - Maintain unmistakable "you are here" orientation and distinct clickable states.
17. **Apple Original Human Interface Guidelines (1987/1992 Macintosh HIG):**
    - Favor **direct manipulation** (drag, scrub, toggle objects in place) and **see-and-point** over abstract remember-and-type forms.
    - Guarantee **forgiveness & undo** (`⌘Z` / non-destructive recovery): a failed submit or misclick must never destroy the user's entered work.
    - Prefer **modelessness**—use inline editing and non-blocking popovers/drawers before reaching for blocking modals.
18. **Bret Victor (*Inventing on Principle*):**
    - **Eliminate the blind edit-submit-guess gap.** Give users an immediate live causal connection to the underlying model: scrubbable numeric/time controls, instant reactive previews, side-by-side counterfactual toggles, and visible inline state traces so every change reveals its consequence at `60fps`.

**Borrow:** [keyboard-command-surface.js](../exemplars/blocks/keyboard-command-surface.js) (direct-manipulation scrubber, undo stack, command palette) + [tufte-data-micro.js](../exemplars/blocks/tufte-data-micro.js) (crisp pixel-snapped icons).

---

## Pillar 5 — Modern Product Craft, Hardware Mapping & Expert Ergonomics

19. **Adam Wathan & Steve Schoger (*Refactoring UI*):**
    - Establish hierarchy primarily through **font weight + muted color** (`--ink` vs. `--muted`) rather than oversized font jumps.
    - **De-emphasize labels, emphasize values** (data values louder than their field labels).
    - **Box-less separation:** prefer whitespace (`16–32px`), alignment, and subtle surface elevation steps over wrapping every group in heavy `1px` borders ("card inside card inside card" soup).
    - Constrain spacing (`4, 8, 12, 16, 24, 32, 48, 64px`), radii, and color shades (`9–10` calibrated steps); use soft two-layer shadows + subtle `1px` top inner light highlight for physical depth; design empty, error, and loading states first.
20. **Teenage Engineering (Hardware Interfaces):**
    - Apply **1:1 color-coded control-to-parameter mapping**: if an encoder, slider thumb, or detent pill is vermilion, the exact metric or curve segment it controls highlights in the same vermilion.
    - Pair matte industrial precision (crisp numeric readouts, tactile stepped detents, compact monochrome micro-displays) with purposeful playfulness.
21. **Linear (Keyboard-First UI):**
    - Treat **speed (`< 100ms` perceived latency)** as the core design feature: optimistic UI updates, zero blocking spinners for local state, zero animation lag on high-frequency navigation.
    - Ship a native `<dialog>` **Command Palette (`⌘K` / `/`)**, single-key contextual shortcuts (`J`/`K`, `C`, `Esc`) surfaced via crisp inline `<kbd>` hints, full keyboard focus traversal, and high-contrast `:focus-visible` rings (`>= 3:1` against page ground).
    - Keep chrome calm: translucent `1px` hairline dividers and quiet surface contrast so user content owns the viewport.
22. **Stripe (Docs & Checkout):**
    - **Progressive disclosure:** pair focused left-column prose (`<= 65ch`) with a synchronized sticky right-column live code/preview rail; reveal advanced options only when needed.
    - **Forgiving precision:** smart defaults, auto-formatted inputs (card groups, dates, currencies), non-scolding inline validation that tells the user *how* to fix the issue, and calm trust-building loading/retry states.

**Borrow:** [keyboard-command-surface.js](../exemplars/blocks/keyboard-command-surface.js) + [swiss-typographic-tokens.css](../exemplars/blocks/swiss-typographic-tokens.css).

---

## Pillar 6 — Fluid Physics & Design-Engineered UI Motion

23. **WWDC 2018 (*Designing Fluid Interfaces*):**
    - **Interruptibility:** every interactive transition must smoothly retarget mid-flight if the user reverses direction or taps again—prefer CSS transitions and stateful spring integrators over restarting `@keyframes`.
    - **Velocity preservation & projection:** feed pointer release velocity into spring momentum (`projectVelocity(v, 0.998) = (v / 1000) * d / (1 - d)`) so flicks land where human physics expects.
    - **Rubber-banding at boundaries:** damp over-scroll/over-drag via `rubberBand(x, dim, 0.55) = (x * dim * c) / (dim + c * x)` instead of hitting a dead brick wall.
    - **Spatial continuity:** panels, sheets, and details expand continuously from their triggering element—never teleport out of nowhere.
24. **Emil Kowalski (*AI for UI* / Design Engineering):**
    - **Frequency-based animation decision framework:** NEVER animate actions triggered `> 100x/day` or driven by keyboard shortcuts (`⌘K` list selection, `J`/`K` row moves, tab typing). Reserve motion strictly for spatial orientation, cause-effect feedback, or infrequent focal reveals.
    - **Perceived speed & `< 300ms` UI ceiling:** use strong custom **`ease-out`** (`cubic-bezier(0.23, 1, 0.32, 1)`) so response starts immediately; **NEVER use `ease-in`** on UI entrances (it feels sluggish). Keep buttons/presses `100–160ms` and popovers/menus `150–250ms` (always `<= 300ms` for interactive UI).
    - **Physical component craft:**
      - **Never animate from `scale(0)`**—real objects have physical presence; start popovers/dialogs from `scale(0.95..0.97)` + `opacity: 0` anchored at the trigger's `transform-origin`.
      - Give pressable controls subtle tactile feedback (`:active { scale: 0.97; }`).
      - Animate **compositor-only properties** (`transform`/`translate`/`scale`, `opacity`, `clip-path`)—never `width`, `height`, `top`, `left`, `margin`, or `padding`.
      - **Suppress delay on adjacent tooltips** once one tooltip in a group is already open.
      - Use a brief `2–4px` blur bridge only on large fast crossfades or mismatched shape swaps (never on small controls).
      - Guard hover enhancements with `@media (hover: hover) and (pointer: fine)` and expose hover-only actions on `:focus-within` and `@media (hover: none)`.
      - Opt into motion cleanly with `@media (prefers-reduced-motion: no-preference)` (keep color/state feedback intact while removing spatial displacement).
    - **Deliberate AI workflow friction:** do not accept the first plausible AI generation—compare real structural variants, articulate *why* one wins in concrete visual/behavioral terms, and audit rendered pixels/DOM before keeping.

**Borrow:** [fluid-ui-motion.js](../exemplars/blocks/fluid-ui-motion.js) (WWDC 2018 springs, `projectVelocity`, `rubberBand`, Kowalski frequency gate, origin-aware popover scale, adjacent-tooltip group).

---

## Canon Anti-Slop Defect → Fix Lookup (Enforced by `dom-audit --craft` & Blind Review)

| Slop Failure Mode | Violated Lineage(s) | Deterministic / Structural Fix |
|---|---|---|
| Popover/modal scales from `scale(0)` | Emil Kowalski · WWDC 2018 | Animate `scale: 0.96 -> 1` + `opacity` from trigger `transform-origin` (`craft-scale-zero`) |
| Sluggish `ease-in` or `> 300ms` UI transition | Emil Kowalski · Linear | Switch to `cubic-bezier(0.23, 1, 0.32, 1)` in `120–240ms`; remove motion on keyboard nav (`craft-motion-duration`, `craft-motion-ease-in`) |
| Animating `width`/`height`/`top`/`left` | Emil Kowalski · Modern Web | Replace with `transform` (`translate`/`scale`), `opacity`, or `clip-path` (`craft-layout-animation`) |
| Card-inside-card-inside-card border soup | Refactoring UI · Dieter Rams · Tufte | Remove nested borders; separate via `24–32px` whitespace + 1 subtle tonal step (`craft-border-soup`) |
| Body prose stretching `> 90ch` across screen | Robert Bringhurst · Stripe | Constrain reading columns to `max-width: 65ch` and `line-height: 1.5` (`craft-measure`, `craft-leading`) |
| Shifting numbers in tables / live counters | Bringhurst · SBB · Bloomberg | Set `font-variant-numeric: tabular-nums` on all numeric cells/readouts (`craft-tabular-nums`) |
| Generic untinted grey text failing contrast on colored ground | Josef Albers · Sanzo Wada | Tint neutral toward surface hue and verify `>= 4.5:1` on actual rendered ancestor (`craft-computed-contrast`, `dstack_cli.py contrast`) |
| Stripped `:focus` ring or clickable `<div>` | Linear · Don Norman · Apple HIG | Restore `:focus-visible` (`>= 3:1` ring) and use semantic `<button>` / `<a href>` (`craft-focus-stripped`, `craft-clickable-nonsemantic`) |
| Ambiguous `2–5px` misalignment / near-equal weights | Donis Dondis · Müller-Brockmann | Snap flush to shared grid rail or increase separation decisively (leveling vs. sharpening) |
| Detached chart legend + heavy gridlines | Edward Tufte · Massimo Vignelli | Label series directly at endpoints, remove grid boxes, use shared-scale small multiples |
| Blind form submit with no live preview or undo | Bret Victor · Apple HIG · Stripe | Add live reactive feedback / scrubber and preserve user input across error retries |
