# Deterministic Checks & Multi-Scene Stages

LLM eyes excel at taste, hierarchy, and mood, but cannot reliably eyeball WCAG luminance ratios, 3px text collisions, or subtle pixel drift. Run these deterministic checks on every candidate before shipping.

## Tier-0 Verification Commands

- **WCAG Contrast & CIE76 ΔE:**
  ```bash
  python3 scripts/dstack_cli.py contrast "#1A1917" "#F4F0E8"
  ```
- **Page layout, accessibility and craft (`dom-audit`).** Needs Playwright and Chromium, not Node.
  ```bash
  python3 scripts/dstack_cli.py dom-audit <project>/index.html --responsive --a11y --craft
  ```
  `--responsive` checks 1440x900, 768x1024 and 390x844, and lets the page scroll down. Without it, the page is a fixed canvas that must fit `--viewport`. The page is measured after fonts have loaded and entry animations have ended. It may load the files of its git repository, or of the folder that you run this from, but no hidden ones such as `.env`. A link that starts with `/` begins at the top of the site, which is the folder that has most of these files. For a project page on GitHub, it may begin with the name of the repository. A folder called `dist`, `build`, `out`, `public` or `_site` counts as a whole site, so the report names a file that the build forgot. For a folder called `docs` or `site`, that is a warning, because these are not always published alone. The result holds for the fonts of this machine. To hold on every machine, give prose a `max-width` in `ch`, and give a control a `min-width` as well as a `min-height`.
  - **Always:** page and console errors, a blank page, sideways scroll, overlapping text, text that is cut off and cannot be scrolled to, and columns squeezed to one word per line. Text in a carousel, a scroller, a closed accordion or menu, or a hidden skip link is not "cut off". Mark type that bleeds off an edge on purpose with `data-decorative="true"`.
  - **`--a11y`:** image `alt`, control names, tap targets (44px up to 480px wide, else 24px) and text of at least 12px on screen, in drawings and scaled boxes too (`sup`, `sub` and decorative text are left out).
  - **`--craft`** ([Design Sensibilities](design-sensibilities.md)): contrast of all text, prose measure (`<= 88ch`), leading (`1.25-2.15`), `tabular-nums` on numbers, transitions (`<= 400ms`, no `ease-in`, no layout properties, no `scale(0)`), a kept focus ring, fewer than three nested borders, and clickable elements a keyboard can reach. Text over a photo, canvas or video is not measured.

  The result lists what failed, by rule, with the widths and up to three samples: a CSS `selector`, its `text`, and what was `found` against what is needed. A sample taken at a later width says which. Text whose contrast could not be measured is named under `contrast_skipped`, with the reason. Screenshots go to the system's temporary folder, so that they do not litter your project, and each run overwrites them; `--out-png <out>/audit.png` keeps them. With `--responsive` they show the whole page. `warnings` say where the page would not work: when someone opens the file with a double click, when the site is published at another address than its links start with, or when `docs` is published without the files around it.
- **Perceptual Pixel Telemetry (luma, grain, calm ground ratio, accent share, hue clusters):**
  ```bash
  python3 scripts/dstack_cli.py pixel-audit <out>/render.png --preset swiss-grid
  ```
  Presets: `minimal`, `editorial`, `swiss-grid` (Müller-Brockmann/SBB/Hara), `product-ui` (Linear/Stripe/Rams), `dense-instrument` (Bloomberg/Teenage Engineering), `chromatic-poster`, `expressive-narrative`, `atelier-world`.
- **Before/After Pixel Diff & Protected Region Guard:**
  ```bash
  python3 scripts/dstack_cli.py pixel-diff <out>/before.png <out>/after.png --out-heatmap <out>/diff.png
  ```
- **Portfolio Diversity & Zero-Adjective Critique Lint:**
  ```bash
  python3 scripts/dstack_cli.py diversity-check <out>/plates/ --min-palette-de 14.0
  python3 scripts/dstack_cli.py lint-critique --unslop --text "Rim highlight on arch shifts 18% warmer (#E4A862) while caption maintains 9.2:1 contrast."
  ```
- **Safe-Zone & Contact-Sheet Cell Cropping:**
  `dstack_cli.py safe-zone` and `dstack_cli.py crop-cell` verify aspect tolerances and extract grid cells deterministically.
- **Video Mastering, Colorimetry, Tempo & Audio Cue Sync (`video-qa`):**
  ```bash
  python3 scripts/dstack_cli.py video-qa <out>/master.mp4 --require-bt709 --tail 1.2 --cues <project>/contact.json --plan <project>/script.srt
  python3 scripts/dstack_cli.py video-qa <out>/proof.mp4 --color-only --require-bt709
  ```
  Compares MP4 container colorimetry against the first coded H.264 SPS VUI bitstream, runs a grain-immune (`Δ > 16`) 10 Hz tempo check separating reading center vs. periphery (reporting weakest vs. strongest review windows rather than auto-failing deliberate pauses), flags photosensitive flash bursts and accidental pulldown cadence, warns when the whole mix is too quiet for a phone (below `-22` LUFS; posts sit near `-14`), and verifies decoded audio transients against declared cue times.
- **Editorial Pacing, Pause & Cut-Seam Audit (`edit-audit`):**
  ```bash
  python3 scripts/dstack_cli.py edit-audit <project>/script.srt --playbook <out>/editing-playbook.json
  python3 scripts/dstack_cli.py edit-audit <out>/rough-cut.mp4 --strict
  ```
  Spots zero-pause meaning pivots, uncarried gaps, flat pacing runs, rushed copy, missing `carry`/`pull` handoffs in `<project>/edit.json`, and cut-seam audio lead/lag on video clips against a compiled playbook or the built-in `pacing-and-story` canon ([Editing Craft](editing-craft.md)).

- **Multilingual Font Coverage & Fallback Audit (`font-audit`):**
  ```bash
  python3 scripts/dstack_cli.py font-audit <project>/fonts/NotoSerifSC.ttf --text "山川异域"
  python3 scripts/dstack_cli.py font-audit <project>/index.html
  ```
  Parses SFNT `cmap` (Formats 4 & 12), `name`, and `fvar` variable-axis tables directly in stdlib Python to catch missing glyphs/tofu with SHA-256 + license provenance, inspects live HTML `@font-face` fallback in Chromium, and suggests curated 8-language open-font pairings (`--suggest-lang`).

## Stage, Computational Solver, DAG, Workbench & Review Rooms

- **`solve`**: Deterministic 2-bone/FABRIK IK, 15-axis SAT OBB clearance + yaw sweep, static COM support-hull stability, 6-viewpoint z-buffer scorer, and pixel-aligned 2D light/shadow/part-ID/depth/normal/SVG guide emitter ([Computational Craft](computational-craft.md)).
- **`dag`**: Hermetic multi-backend (`python`, `node`, `dstack`, `command`) topological DAG runner with SHA-256 content-addressed cache and reproducible `evidence.json` + `RERUN.md` bundle export (`dag validate|run|export`).
- **`workbench`**: Post-selection Live Director's Workbench (authenticated loopback server + zero-server standalone HTML) with JSON-Pointer param controls + live WCAG badges, movable layers, split-wipe version compare, spatial pin snapshots, and `feedback`/`handled` handoff loop.
- **`portal-bundle`**: Bundle a scrolling HTML article with scroll-aligned Three.js PortalGL figures sharing one WebGL context (`examples/gears` is the reference project).
- **`world-media`**: Batch-build PBR swatches, seamless 360° domes, Omni 1.2 Flash video shots/loops, and Lyria audio stems from a JSON spec (`--backend local` offline or `--backend gemini` live).
- **`cinema-scaffold` / `cinema-bundle` / `cinema-qa`**: Scaffold, bundle zero-CDN, and run WebGL `+32°/+16°` orbit QA on multi-scene playable 3D presentations exposing `window.renderAt(t)` and `window.__essay` for sibling `visual-essay-studio`.
- **`audio-flex`**: Bake causal Parseval band-power envelopes (`sub`, `low`, `voice`, `perc`, `air` or custom `--band name:lo-hi`) and damped harmonic oscillator curves into deterministic `400 Hz` JSON (`dstack.audio-flex/v1`) consumed by [audio-flex-driver.js](../exemplars/blocks/audio-flex-driver.js) inside `window.renderAt(t)`:
  ```bash
  python3 scripts/dstack_cli.py audio-flex <project>/soundtrack.wav --out <out>/audio-flex.json
  ```
- **`comp-sheet` / `blind-pack` / `grade-ab` / `review-sheet` / `review-ledger`**: Pin up interactive zero-CDN image arenas, unseal blind verdicts, assemble 1:1 lossless ICC-checked region-by-version crop sheets (`review-sheet --from-feedback --diff-strip --view-code`), and enforce Required-vs-Refinement caps, Whole-Image Structural Redesign, and blind-linted Fresh Acceptance Packets (`review-ledger accept-pack`).
- **`script-rehearse` / `motion-pair` / `listen-room` / `edit-study`**: Zero-CDN offline HTML review rooms and sound-on craft distillation for time-based media:
  - `dstack_cli.py script-rehearse <project>/script.srt --out <out>/rehearse.html` — rehearse words on mute (16:9 & 390px phone preview, WPM load, `carry` notes, optional `--audio`) before rendering frames.
  - `dstack_cli.py motion-pair <out>/cand_a.mp4 <out>/cand_b.mp4 --out <out>/pair.html --blind` — frame-aligned side-by-side / overlay comparator with interactive ROI motion diff (`D`) and optional `grade-ab` blind ballot.
  - `dstack_cli.py listen-room <out>/mix_a.wav <out>/mix_b.wav --out <out>/listen.html --blind` — constant-gain LUFS-matched blind A/B listening room with small-speaker mono simulation (`M`), optional `--picture` lock, cue loops (`--cues`), and isolated SFX stem solo (`--sfx`).
  - `dstack_cli.py edit-study <project>/links.md --backend gemini --emit-skill <project>/.agents/skills/pacing-and-story --out-room <out>/study.html` — watch reference links or local clips with sound on, flag broken links without halting, dissect both sides of every cut, and compile one reusable editing skill ([Editing Craft](editing-craft.md)).
