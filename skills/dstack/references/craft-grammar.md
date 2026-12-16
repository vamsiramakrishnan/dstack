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

### B. Five Cinematography Dials (For NB3 `shoot`, Omni `1080p`, and Three.js Rigs)

Never write "cinematic lighting." Specify one physical optical rig:

1. **`deakins-naturalism`** — Single motivated practical or window key (`4:1–8:1` negative fill ratio), airborne dust/mist catching backlight, `32–40mm` eye-level framing, honest color temperature.
2. **`lubezki-drift`** — `18–24mm` close-focus wide lens, continuous fluid Steadicam push-in, golden/blue-hour backlit silhouettes, organic optical flare.
3. **`doyle-step-print`** — Slow-shutter `1/8s` kinetic smear, foreground refraction (rain-streaked glass, doorways, mullions), sodium-amber vs. deep emerald shadow split.
4. **`hoytema-macro`** — `65mm` large-format razor-thin depth of field, tactile micro-texture (steel grain, amber meniscus, paper fibers, dust), dead-calm tripod micro-drift.
5. **`yeoman-planimetric`** — Locked `90°` orthogonal front-on elevation, symmetric center-weighted staging, warm tungsten + deliberate production-design color chords.

### C. Four Animation Craft Levers (What Separates Cinema from CSS Slop)

1. **On-Twos Boil (`12fps`) vs. Smooth Camera (`24fps`):** Step drawn ink, highlighter strokes, paper cutouts, and hand-typed stamps on `Math.floor(t * 12) / 12` with `0.8–1.6px` deterministic boil jitter while 3D camera pushes glide at `24fps`.
2. **Anticipation & Overshoot (Zero Linear Tweens):** Replace constant-speed `t / duration` slides with physical `easeOutExpo` / `easeOutBack` (`overshoot 1.04`) and `60–120ms` staggered follow-through so every pin, clipping, and bar feels weighted.
3. **Shared Substrate & Grain Bridge:** When editing live Omni cinema alongside Three.js/Canvas graphics, lock both to the **same warm black floor, color temperature, and subtle 35mm film-grain pass** so cuts never feel like an HTML slide pasted onto film.
4. **Physical Depth & Contact Shadows:** Every paper card, map pin, or extruded SVG contour in 3D space must cast a directional contact shadow onto the textured surface below it, framed by optical vignette/edge DOF falloff.

## 2. Mandatory Wildcard Anti-Slop Dispatch

When launching Generation 1 parallel variants (`2–3` candidates), **at least one variant MUST be a Wildcard** that explicitly rejects the obvious dark-void / card-grid default (for example: high-key sunlit paper `tactile-atlas`, `cut-paper-cinema`, or `kinetic-miniature` instead of a dark panel grid). Let blind visual selection choose strictly from rendered pixels.

## 3. Tier-1 Anti-Slop Auto-Veto (Blind Review Kill Switches)

Tier-0 gates (`contrast`, `dom-audit`, `pixel-diff`) catch broken layouts, **not taste-dead layouts**. A blind reviewer (`research` subagent inspecting `blind_sheet.jpg`) MUST auto-veto any candidate exhibiting these 5 defects:

1. **SaaS Dashboard Syndrome:** Rounded-rectangle stat cards (`border-radius` + thin gray/white borders) floating on a flat `#0b0e14` void for an editorial, documentary, or story piece.
2. **Sterile Flat Vector:** Crisp uniform-stroke Canvas2D/SVG lines over untextured digital gradients with zero physical substrate (no paper/linen/film/stone/metal grain or directional light falloff).
3. **PowerPoint Linear Motion:** Simultaneous linear fades (`opacity: 0->1`) or robotic constant-speed bars without easing, stagger, or tactile boil.
4. **Two-World Seam:** Hard-cutting between warm 35mm archival cinema and a cold blue-black HTML screen with mismatched black floor and zero shared grain.
5. **Explanatory UI Clutter:** Badges, telemetry pills, floating HUD boxes, or dense text paragraphs explaining what the framing and physical diagram should make immediately legible.
