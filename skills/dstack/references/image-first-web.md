# Image-First Web Transmutation (Dream -> Decompose -> Live DOM)

> **When to load this reference:** You are designing a web app, interactive tool, dashboard, editorial page, or campaign landing surface where standard CSS Flexbox/Grid defaults risk falling into rounded-rectangle SaaS card tropes (`border-radius: 12px` grids, glowing gradients, generic hero boxes). Instead of starting in HTML/CSS, **dream the entire surface as a physical graphic medium first**, then **decompose and transmute** it into live, responsive, accessible HTML/SVG/CSS.

---

## 1. Why Dream First?

Prompting an LLM directly for React/HTML/CSS triggers the **rectangular box reflex**: flexbox rows, SaaS card borders, generic telemetry pills, and sterile dark/white cards. Image generators (`gemini-nano-banana-3`) do not think in DOM boxes — they natively compose watercolor washes, inked paper substrates, asymmetric typography, relief contours, and bleed-edge imagery across physical media.

Yet raw screenshots are not usable websites: image text can hallucinate, static pixels cannot hover, filter, scrub time, or adapt cleanly from `1440px` desktop down to `390px` mobile. **Image-First Web Transmutation** captures the best of both worlds:

1. **Dream (`dream-web`)** — Generate 2–4 radically distinct non-box aesthetic directions using `gemini-nano-banana-3` (with optional real domain JSON metrics so proportions feel authentic), inspect/pin up blindly (`--blind`), and let the art director choose a physical medium before writing CSS.
2. **Decompose (`decompose` / `transmute-web`)** — Split the chosen design language into **clean text-free raster assets** (paper/vellum substrate, painted map/illustration plate, transparent `RGBA` vignettes) and **programmatic code layers**:
   - **Never ship AI-baked garbled text in the final page.** Render the exploratory NB3 mockup only inside a collapsible process drawer/reference sheet, and generate text-free substrate/illustration assets (`"no text, no words, no numbers, no UI chrome"`) for the live DOM.
3. **Transmute (`transmute-web`)** — Extract WCAG 2.1 AA (`>= 4.5:1`) ink/accent/paper CSS custom properties into `<style id="dstack-tokens">`, synthesize organic polygonal/SVG clip & mask wrappers, and bind semantic HTML landmarks, `tabular-nums`, keyboard/pointer controls, and responsive breakpoints.
4. **Gate (`dom-audit --responsive --a11y`)** — Prove zero horizontal overflow, zero element overlap, accessible contrast, and `>= 44×44px` mobile touch targets across `1440×900`, `768×1024`, and `390×844`.

---

## 2. CLI Workflow

### Step 1: Dream Visual Directions
```bash
python3 scripts/dstack_cli.py dream-web "Saturday Morning Run field atlas web app" \
  --out-dir ./studies \
  --mode operate \
  --data ./run_data.json \
  --directions ./directions.json \
  --count 3 \
  --blind --key-out ./studies/key.json \
  --backend gemini
```
- Omit `--backend gemini` (or pass `--backend local`) for zero-network offline deterministic studies.
- Inspect every generated frame via `view_file` before advancing. Do not judge blindly from filenames.

### Step 2: Transmute Chosen Study into Live Tokens, Masks & Scaffold
```bash
python3 scripts/dstack_cli.py transmute-web ./studies/study_01.png \
  --out-dir ./transmuted \
  --data ./run_data.json \
  --mode operate \
  --backend local
```
Outputs inside `--out-dir`:
- `transmute_manifest.json` — Extracted paper/surface/ink/muted/accent tokens with verified `>= 4.5:1` WCAG AA contrast ratios (`wcag_ink_ratio`, `wcag_accent_ratio`, `wcag_muted_ratio`), plus normalized organic silhouette polygon vertices (`silhouette.organic_polygon_css` & `organic_mask_svg_path`) and asset SHA-256 receipts.
- `layers/` & `assets/` — Decomposed `L0` substrate, `L1` foreground RGBA plate, Sobel 2.5D normal/depth/AO relief maps, and tileable paper/vellum grain PNG.
- `transmute_tokens.css` — Drop-in `<style id="dstack-tokens">:root { ... }</style>` token block + Modern Web Guidance `-webkit-mask-image` / `mask-image` & Adjacent Element SVG Masking CSS rules.
- `transmuted_scaffold.html` — Live zero-CDN semantic HTML/SVG starter (embedding inline `maskContentUnits="objectBoundingBox"` `<svg><mask>` definitions and `--dstack-tokens`) ready for `revise` / `accept-revision` / `undo-revision` and `dom-audit`.

---

## 3. Modern Web Masking & Anti-Trope Rules

- **Adjacent Element SVG Masking (Never Clip Text):** Do not apply destructive `mask-image` or `clip-path` cutouts directly onto text-bearing containers. Pair an unmasked `.dstack-card-body` beside a masked `.dstack-card-accent` sibling in a flex row, extending inner SVG mask paths slightly past `1.0` (`M 1.1,0`) to eliminate subpixel seams.
- **Pair Prefixed & Standard Masks:** Always emit both `-webkit-mask-image` and `mask-image` alongside an `@supports not (mask-image: ...)` `clip-path` fallback.
- **Unboxed Surface Hierarchy:** Replace SaaS rounded rectangles (`border-radius: 12px`, `box-shadow`) with paper/vellum grain substrates, `1px` hairline editorial rules, asymmetric margin callouts, and `font-variant-numeric: tabular-nums`.
- **Token Consumer Guarantee:** Every CSS custom property inside `<style id="dstack-tokens">` MUST hold a literal CSS value (no `var()`, `url()`, `/*`) AND have a matching `var(--token)` consumer in the stylesheet so scoped `revise` diffs validate cleanly.

---

## 4. Responsive & A11y Audit Before Delivery

```bash
python3 scripts/dstack_cli.py dom-audit ./index.html --responsive --a11y --out-png ./audit.png
```
Visually inspect `audit.png` (`1440×900`), `audit_768.png` (`768×1024`), and `audit_390.png` (`390×844`) via `view_file` to confirm painterly textures, legible contrast, aligned interactive overlays, and zero clipped copy.
