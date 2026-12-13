# Product Surface Modes, Steering Verbs & Existing-App Redesign Protocol

`dstack` is not only for exhibition posters and Three.js visual essays — it scales cleanly to everyday SaaS dashboards, documentation, marketing sites, and existing-codebase redesigns via **4 Surface Modes**, **8 Steering Verbs + 3 Macro Dials**, **portable `DESIGN.md` extraction**, and **3-width responsive + accessibility gates**.

---

## 1. The 4 Surface Modes

Before generating or editing UI, lock the surface's primary job. Mode guardrails take precedence over theatrical flourishes:

| Mode | Primary Job | Default Preset | Default Dials (`V / D / M`) | Attention Budget | Hard Ergonomic Locks |
|---|---|---|---|---|---|
| **`operate`** | Dashboards, forms, workspaces, settings | `dense-instrument` | `3 / 7 / 3` | `B <= 2.4` | `>= 44×44px` mobile tap targets, `tabular-nums`, explicit empty/loading/error/focus states, zero decorative parallax, never run `rebake` |
| **`read`** | Editorial articles, technical docs, specs | `editorial` | `5 / 5 / 3` | `B <= 2.6` | `60–75ch` line measure, `>= 1.55` line-height, `>= 15px` body floor, single `<h1>`, `calm_ground >= 0.45` |
| **`persuade`** | Landing pages, product launches, keynotes | `editorial` | `7 / 4 / 6` | `B <= 3.0` | Clear above-the-fold thesis + single primary CTA, optical coupling over generic SaaS card grids, figure-ground `ΔE >= 18` |
| **`experience`** | Visual essays, posters, 3D dioramas | `chromatic-poster` | `8 / 4 / 8` | `B <= 3.0` | Full `sandwich --optical-pass` / `three-stage` (`L0` PMREM IBL + `L3` GLSL refraction), deterministic `window.renderAt(t)`, `[G]` notan toggle |

> **Three Macro Dials (`1..10`):**
> - `--variance`: `1` = strict Swiss grid / utilitarian uniformity → `10` = asymmetric editorial tension & polar contrast.
> - `--density`: `1` = gallery breathing room → `10` = dense telemetry instrument.
> - `--motion`: `1` = static / instant state swaps → `10` = choreographed scroll/3D optical kinematics (always gated by `prefers-reduced-motion`).

---

## 2. Eight Human-Friendly Steering Verbs (`dstack_cli.py steer`)

Use natural art-direction commands instead of manually juggling 15 flags:

| Verb | What It Changes | Typical CLI Command |
|---|---|---|
| `bolder` | Boosts display/body ratio (`>= 1.35×`), deepens `ΔE >= 28`, adds decisive accent | `dstack_cli.py steer bolder --mode persuade` |
| `quieter` | Raises calm ground (`>= 0.55`), caps accent `<= 0.08`, swaps card boxes for hairlines | `dstack_cli.py steer quieter --mode read` |
| `distill` | Semantic subtraction: cuts >= 30% decorative badges/wrappers, runs `--unslop` copy audit | `dstack_cli.py steer distill --mode operate` |
| `opticalize` | Kills flat sticker-on-DOM look via `decompose` + `relief` + `sandwich --optical-pass` | `dstack_cli.py steer opticalize --mode experience` |
| `reframe` | Escapes aesthetic ruts via `reframe + sharpen`, `taste antipode`, `genome evolve`, `collide` | `dstack_cli.py steer reframe --mode persuade` |
| `harden` | Adds empty/loading/error/focus states, `>= 44×44px` tap targets, and full `--a11y` gating | `dstack_cli.py steer harden --mode operate` |
| `adapt` | Reflows cleanly across `1440px`, `768px`, and `390px` with `clamp()` / `@container` | `dstack_cli.py steer adapt --mode operate` |
| `polish` | Final 4px/8px cadence snap, safe-zone check, `[G]` notan proof, and `DESIGN.md` lock | `dstack_cli.py steer polish --mode read` |

Example with explicit macro dials and genome patching:

```bash
python3 scripts/dstack_cli.py steer harden --mode operate --variance 2 --density 8 --motion 2 --genome genome.json
```

---

## 3. Existing-App Redesign Protocol (`dstack_cli.py design-md`)

When improving an **existing repository or page** (rather than starting greenfield), never discard working tokens blindly:

1. **Extract current design DNA into portable `DESIGN.md`:**
   ```bash
   python3 scripts/dstack_cli.py design-md ./src --out DESIGN.md --json-out design_tokens.json
   ```
   This scans CSS/SCSS/HTML/TSX/JSX/Tailwind/existing `DESIGN.md` files, extracts `--*` custom properties, clusters hex/RGB palettes, computes **WCAG 2.1 contrast ratios** for `ink_on_ground` and `accent_on_ground`, checks responsive CSS + `prefers-reduced-motion`, and infers the Surface Mode.
2. **Baseline the live render before touching code:**
   ```bash
   python3 scripts/dstack_cli.py dom-audit ./index.html --responsive --a11y --out-png ./before.png
   ```
3. **Steer intentionally (one verb per pass):**
   - Fix contrast/a11y regressions first (`steer harden`), then declutter (`steer distill`), then elevate craft (`steer bolder` or `steer opticalize`).
4. **Prove improvement deterministically:**
   ```bash
   python3 scripts/dstack_cli.py dom-audit ./index.html --responsive --a11y --out-png ./after.png
   python3 scripts/dstack_cli.py pixel-diff ./before.png ./after.png --expect-change
   ```

---

## 4. 3-Width Responsive + Automated Accessibility Gate

`dom-audit` and `gate-render` wait for page load, fonts and layout. For asynchronous work, set `window.__DSTACK_READY__ = false` before the load event, then set it to `true` after the final draw. If the signal stays pending for 15 seconds the audit reports a page error and keeps a diagnostic screenshot.

Pass `--responsive` and `--a11y` to either `dom-audit` or `gate-render`:

```bash
python3 scripts/dstack_cli.py dom-audit ./app.html --responsive --a11y --out-png ./audit.png
```

- **3-Width Sweep (`--responsive`):** Renders `1440×900` (desktop), `768×1024` (tablet), and `390×844` (mobile) in one Playwright Chromium session; enforces `overflow_x_px <= 2`, zero `rbush` text overlaps, and zero console/page errors at every width (saving `audit.png`, `audit_768.png`, `audit_390.png`).
- **Automated Accessibility (`--a11y`):**
  - `a11y-img-alt` — visible non-decorative `<img>` elements must carry an `alt` attribute.
  - `a11y-control-label` — visible `<button>`, `<a href>`, `<input>`, `<select>`, `<textarea>`, `[role="button"]` must have an accessible name.
  - `a11y-tap-target` — interactive controls (excluding inline prose links) must meet `>= 44×44px` on mobile (`<= 480px`) and `>= 24×24px` on desktop.
  - `a11y-body-font-floor` — visible `<p>`, `<li>`, `<td>` copy must be `>= 12px`.
  - Plus telemetry on `<main>` landmark, `<h1>` presence, and `@media (prefers-reduced-motion)`.

---

## 5. Breaking the Box Reflex (Image-First Web Transmutation)

When CSS layout defaults start converging on rounded-rectangle SaaS cards, switch to **Image-First Web Transmutation** before writing HTML: run `dream-web` to synthesize tactile non-box studies (watercolor ledgers, botanical ridge monographs, drafting vellum), choose a direction, and run `transmute-web` to extract WCAG 2.1 AA `<style id="dstack-tokens">` properties, `objectBoundingBox` SVG masks, and semantic DOM scaffolds. See [image-first-web.md](image-first-web.md).
