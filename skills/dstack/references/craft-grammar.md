# Craft Grammar & Anti-Slop Taste Routing

Models fall back to generic dark-mode SaaS cards (`#0b0d12` void + rounded boxes + linear tweens) whenever a visual direction is left abstract. Eliminate slop at the root by committing to a **Craft Tuple** on Turn 1—before writing a single line of HTML, CSS, or prompt prose—and enforcing the **Tier-1 Anti-Slop Auto-Veto** during blind review.

## 1. Turn-1 Craft Tuple (`Archetype × Cinematography × Animation`)

Pick one row from each table and state it in one line before generating code or media:

### A. Six Storytelling & Explainer Archetypes

| Archetype | Reference Lineage | Physical Substrate & Palette | Camera & Motion Language | Borrowable Blocks |
|---|---|---|---|---|
| `tactile-atlas` | Sam Ellis · Johnny Harris · Vox Maps | Aged NB3 cotton-rag topographic maps (`#ece3d0` / sepia / warm ochre), crimson + cerulean grease-pencil, torn archival newsprint | Tilted 3D Three.js map plane, shallow DOF vignette, `24fps` dolly push + `12fps` on-twos ink/paper boil, brass pins & contact shadows | `tactile-atlas-stage.js`, `motion-craft-timing.js` |
| `geometric-proof` | 3Blue1Brown · Grant Sanderson | Matte warm-slate or Prussian blueprint (`#141b24`, never harsh `#000`), high-contrast chalk white, brass gold, cerulean | Continuous topological morphing of **one shared object in place**—zero slide cuts, zero KPI cards | `studio-rect-lights-and-lines.js`, `motion-craft-timing.js` |
| `cut-paper-cinema` | Saul Bass · Vox Earworm · Terry Gilliam | Asymmetric hand-cut matte construction paper with `2–4px` cast drop shadows, 3-ink risograph palette (`vermilion`, `ochre`, `ink-bone`) | Flat-table stop-motion cadence (`12fps` boil), crisp woodblock condensed titles, snap-overshoot assembly | `svg-extrude-3d.js`, `motion-craft-timing.js` |
| `ink-on-rag` | MinutePhysics · Feynman Diagrams | Warm cotton rag paper (`#f4efe4`) or chalk slate, tapered wet-ink fountain/brush strokes | Human hand-drawn spline reveal (`stroke-dashoffset` + organic `12fps` tremor), deliberate thinking pauses | `motion-craft-timing.js` |
| `kinetic-miniature` | Cleo Abram · NYT Graphics Studio | Sunlit warm-alabaster tabletop (`#f2ede4`), physical 3D miniatures lit by soft `RectAreaLight` boxes | Asymmetric Swiss editorial grid, crisp match-cuts and whip-pans, tactile depth cues | `studio-rect-lights-and-lines.js`, `svg-extrude-3d.js` |
| `optical-cinema` | Kogonada · Works in Progress Film | Full-bleed `16:9` / `2.39:1` NB3 + Omni 1.2 Flash 35mm plates with `film-finish` grain & halation | Unhurried tripod lock-offs or gentle dolly drift, burnt-in editorial serif lower-thirds sharing the film black floor | `optical-rig-shoot.sh`, `omni-video-relief.js` |

### A2. Six Product, Editorial & Instrument Archetypes (24-Lineage Canon)

For product UIs, docs, data workbenches, checkout flows, and hardware-inspired controls, pair one archetype below with a verified relational chord from [Design Sensibilities](design-sensibilities.md):

| Archetype | Reference Lineage | Spatial Grid, Type & Relational Color | Interaction & Motion Grammar | Borrowable Blocks |
|---|---|---|---|---|
| `swiss-editorial` | Josef Müller-Brockmann · Robert Bringhurst · IBM Guide · Kenya Hara · Paul Rand | 12-col modular grid, objective asymmetry, `45–75ch` measure, `1.5` leading, generous `Ma` ground (`hara-ma-linen` / `wada-vermilion-bone`), decisive structural rules | Quiet static reading priority; zero decorative motion; optical hover & `:focus-visible` clarity | `swiss-typographic-tokens.css` |
| `braun-instrument` | Dieter Rams · Teenage Engineering · SBB CFF FFS · Susan Kare | Matte warm-aluminum chassis (`braun-dieter` / `sbb-signal`), 1:1 color-coded functional controls/encoders, crisp `16–24px` pixel-economy icons, tabular numerals | Physical detent scrubbing, immediate live feedback, `scale: 0.97` tactile active press (`120ms` ease-out) | `swiss-typographic-tokens.css`, `keyboard-command-surface.js`, `tufte-data-micro.js` |
| `tufte-analytical` | Edward Tufte · Massimo Vignelli · Bret Victor · Donis Dondis | High data-ink ratio, zero chartjunk/grid boxes, direct endpoint labels, shared-scale small multiples, `45°/90°` octilinear schematic links (`wada-indigo-ochre`) | Live Bret Victor scrubbable inputs & instant counterfactual traces; leveling-vs-sharpening alignment | `tufte-data-micro.js`, `keyboard-command-surface.js` |
| `bloomberg-dense` | Bloomberg Terminal · SBB Timetable · Donis Dondis · Robert Bringhurst | High-density multi-pane layout, `1px` hairline cell dividers, strict monospace `tabular-nums`, peripheral semantic-only signals (`bloomberg-terminal` amber/emerald/crimson) | Zero-animation instant filtering/sorting (`<100ms`), persistent simultaneous context (no modal hides) | `swiss-typographic-tokens.css`, `tufte-data-micro.js`, `keyboard-command-surface.js` |
| `linear-command` | Linear · Apple 1987 HIG · Don Norman · Emil Kowalski · WWDC 2018 | Calm `1px` hairline chrome (`linear-calm-dark` or light chalk), box-less spacing hierarchy, unmistakable signifiers, inline `<kbd>` hints, forgiving Undo (`⌘Z`) | Native `<dialog>` `⌘K` palette with **zero-motion** keyboard nav; interruptible springs & `<250ms` ease-out on infrequent popovers (never `scale(0)`) | `keyboard-command-surface.js`, `fluid-ui-motion.js`, `swiss-typographic-tokens.css` |
| `stripe-progressive` | Stripe Docs & Checkout · Refactoring UI · Steve Krug · Josef Albers · Sanzo Wada | Two-column prose (`<=65ch`) + sticky live code/preview rail; values louder than labels; surface-tinted neutrals (`wada-moss-persimmon` / `wada-vermilion-bone`); subtle two-layer depth | Progressive disclosure, forgiving auto-formatted inputs, non-scolding inline validation, preserved state across retries | `swiss-typographic-tokens.css`, `fluid-ui-motion.js` |

### B. Five Cinematography Dials (For NB3 `shoot`, Omni `1080p`, and Three.js Rigs)

These are finishes for sets and plates. A picture that has to say something starts with [Pictures](pictures.md) instead. Never write "cinematic lighting." Specify one physical optical rig:

1. **`deakins-naturalism`** — Single motivated practical or window key (`4:1–8:1` negative fill ratio), airborne dust/mist catching backlight, `32–40mm` eye-level framing, honest color temperature.
2. **`lubezki-drift`** — `18–24mm` close-focus wide lens, continuous fluid Steadicam push-in, golden/blue-hour backlit silhouettes, organic optical flare.
3. **`doyle-step-print`** — Slow-shutter `1/8s` kinetic smear, foreground refraction (rain-streaked glass, doorways, mullions), sodium-amber vs. deep emerald shadow split.
4. **`hoytema-macro`** — `65mm` large-format razor-thin depth of field, tactile micro-texture (steel grain, amber meniscus, paper fibers, dust), dead-calm tripod micro-drift.
5. **`yeoman-planimetric`** — Locked `90°` orthogonal front-on elevation, symmetric center-weighted staging, warm tungsten + deliberate production-design color chords.

### C. Animation & Interaction Craft Levers (Cinema + Fluid UI)

**Cinema & Editorial Motion (`motion-craft-timing.js`):**
1. **On-Twos Boil (`12fps`) vs. Smooth Camera (`24fps`):** Step drawn ink, highlighter strokes, paper cutouts, and hand-typed stamps on `Math.floor(t * 12) / 12` with `0.8–1.6px` deterministic boil jitter while 3D camera pushes glide at `24fps`.
2. **Anticipation & Overshoot (Zero Linear Tweens):** Replace constant-speed `t / duration` slides with physical `easeOutExpo` / `easeOutBack` (`overshoot 1.04`) and `60–120ms` staggered follow-through.
3. **Shared Substrate & Grain Bridge:** Lock live Omni cinema and Three.js/Canvas graphics to the **same warm black floor, color temperature, and subtle 35mm film-grain pass** so cuts never feel like HTML pasted onto film.
4. **Physical Depth & Contact Shadows:** Every paper card, map pin, or extruded SVG contour in 3D space must cast a directional contact shadow onto the textured surface below it.

**Product & Fluid UI Motion (`fluid-ui-motion.js` — WWDC 2018 × Emil Kowalski):**
5. **Frequency Rule (No Motion on Repeat Actions):** NEVER animate keyboard shortcuts, `⌘K` list moves, or actions triggered `> 100x/day`. Reserve motion for spatial orientation, cause-effect feedback, and low-frequency reveals.
6. **Snappy Ease-Out (`<= 300ms`) & Never `scale(0)`:** Use strong custom `ease-out` (`cubic-bezier(0.23, 1, 0.32, 1)`)—never `ease-in`. Keep UI transitions `100–250ms` (`<= 300ms`). Popovers/dialogs start at `scale(0.95..0.97)` + `opacity: 0` from trigger `transform-origin`, never `scale(0)`.
7. **Interruptible Springs, Momentum & Rubber-Banding:** Use CSS transitions or stateful springs (`response` / `dampingFraction`) over non-interruptible `@keyframes`; feed fling velocity into `projectVelocity` and damp edges with `rubberBand`; animate only compositor properties (`transform`, `opacity`, `clip-path`).

## 2. Mandatory Wildcard Anti-Slop Dispatch

When launching Generation 1 parallel variants (`2–3` candidates), **at least one variant MUST be a Wildcard** that says it in another way (`ways suggest` offers one). It rejects both defaults: the dark page with rounded cards, and the pale page, cream or blue-gray, with one accent and small labels in capitals. Its look comes from a real thing in the subject's world, not from an archetype in this file. Let blind visual selection choose strictly from rendered pixels.

## 3. Tier-1 Anti-Slop Auto-Veto (Blind Review Kill Switches)

Tier-0 gates (`contrast`, `dom-audit`, `pixel-diff`) catch broken layouts, **not taste-dead layouts**. Any of these defects rules a candidate out. Look for them yourself before you make the sheet, above all 3 and 4, which a still picture cannot show (`dom-audit --craft` finds the slow and linear motion). The blind reviewer gets the visible ones in plain words, in the note to paste from [Review ledger](review-ledger.md):

1. **SaaS Dashboard & Border Soup Syndrome:** Rounded-rectangle stat cards (`border-radius` + thin gray/white borders) floating on a flat `#0b0e14` void, or card-inside-card nested border clutter instead of Refactoring UI box-less whitespace separation.
2. **Sterile Flat Vector & Chartjunk:** Crisp uniform-stroke lines over untextured digital gradients with zero physical substrate, or detached chart legends and heavy grid boxes violating Tufte's data-ink ratio.
3. **Sluggish, Linear, or `scale(0)` Motion:** Constant-speed linear slides, sluggish `ease-in` menus, `> 300ms` interactive UI delays, `scale(0)` pop-ins, or animated keyboard navigation violating WWDC 2018 and Emil Kowalski rules.
4. **Two-World Seam:** Hard-cutting between warm 35mm archival cinema and a cold blue-black HTML screen with mismatched black floor and zero shared grain.
5. **Explanatory UI Clutter & Mystery Signifiers:** Badges, telemetry pills, floating HUD paragraphs explaining what framing should show (Krug), or unlabeled controls lacking Don Norman affordances/signifiers and `:focus-visible` states.
6. **Typographic & Relational Color Neglect:** Body lines stretching `> 85ch` across desktop, shifting non-tabular figures in tables (Bringhurst/Bloomberg), ambiguous `2–5px` near-miss misalignments (Dondis), or untinted grey text failing Albers relational contrast on colored grounds.
