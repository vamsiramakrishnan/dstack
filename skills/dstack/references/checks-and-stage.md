# Deterministic Checks & Multi-Scene Stages

LLM eyes excel at taste, hierarchy, and mood, but cannot reliably eyeball WCAG luminance ratios, 3px text collisions, or subtle pixel drift. Run these deterministic checks on every candidate before shipping.

## Tier-0 Verification Commands

- **WCAG Contrast & CIE76 ΔE:**
  ```bash
  python3 scripts/dstack_cli.py contrast "#1A1917" "#F4F0E8"
  ```
- **Playwright Responsive DOM, Text Overlap (`rbush`), and A11y Sweep (`1440×900`, `768×1024`, `390×844`):**
  ```bash
  python3 scripts/dstack_cli.py dom-audit <project>/index.html --responsive --a11y --out-png <out>/audit.png
  ```
- **Perceptual Pixel Telemetry (luma, grain, calm ground ratio, accent share, hue clusters):**
  ```bash
  python3 scripts/dstack_cli.py pixel-audit <out>/render.png --preset editorial
  ```
- **Before/After Pixel Diff & Protected Region Guard:**
  ```bash
  python3 scripts/dstack_cli.py pixel-diff <out>/before.png <out>/after.png --heatmap <out>/diff.png
  ```
- **Portfolio Diversity & Zero-Adjective Critique Lint:**
  ```bash
  python3 scripts/dstack_cli.py diversity-check <out>/plates/ --min-palette-de 14.0
  python3 scripts/dstack_cli.py lint-critique --unslop --text "Rim highlight on arch shifts 18% warmer (#E4A862) while caption maintains 9.2:1 contrast."
  ```
- **Safe-Zone & Contact-Sheet Cell Cropping:**
  `dstack_cli.py safe-zone` and `dstack_cli.py crop-cell` verify aspect tolerances and extract grid cells deterministically.

## Stage & Multi-Scene Primitives

- **`portal-bundle`**: Bundle a scrolling HTML article with scroll-aligned Three.js PortalGL figures sharing one WebGL context (`examples/gears` is the reference project).
- **`world-media`**: Batch-build PBR swatches, seamless 360° domes, Omni 1.2 Flash video shots/loops, and Lyria audio stems from a JSON spec (`--backend local` offline or `--backend gemini` live).
- **`cinema-scaffold` / `cinema-bundle` / `cinema-qa`**: Scaffold, bundle zero-CDN, and run WebGL `+32°/+16°` orbit QA on multi-scene playable 3D presentations exposing `window.renderAt(t)` and `window.__essay` for sibling `visual-essay-studio`.
- **`comp-sheet` / `blind-pack` / `grade-ab`**: Pin up interactive zero-CDN comparison arenas and unseal blind verdicts during human or subagent selection.
