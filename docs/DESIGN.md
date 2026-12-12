# DESIGN.md — dstack Studio Website

> Extracted automatically by `dstack design-md` from `docs` (13 file(s) scanned).

## 1. Surface Mode & Craft Contract
- **Inferred Surface Mode:** `persuade` (Marketing / Launch / Landing / Deck)
- **Audit Preset:** `editorial` · **Attention Budget Ceiling:** `B <= 3.0`
- **Recommended Medium:** 5-Plane Hybrid Z-Sandwich + Live Code
- **Default Macro Dials (1–10):** `variance=7`, `density=4`, `motion=6`
- **Responsive CSS Detected:** `yes` · **Reduced Motion Detected:** `yes`

## 2. Color System & WCAG 2.1 Contrast Audit
- **Ground:** `#F4F2EC`
- **Ink:** `#1A1917`
- **Accent:** `#C84B31`

| Pair | Foreground | Background | WCAG 2.1 Ratio | Status |
|---|---|---|---|---|
| `ink_on_ground` | `#1A1917` | `#F4F2EC` | `15.69:1` | `PASS` |
| `accent_on_ground` | `#C84B31` | `#F4F2EC` | `4.16:1` | `PASS` |

**Top Detected Hex Swatches:** `#F4F0E8` (37x), `#16191F` (27x), `#14171C` (24x), `#FFFFFF` (22x), `#161513` (20x), `#B23A24` (16x), `#6BA3FF` (14x), `#FBF9F4` (13x)

### CSS Color Tokens
- `--bg: #F4F2EC;`
- `--surface: #FAF9F5;`
- `--ink: #1A1917;`
- `--muted: #66635B;`
- `--border: #DDDAD0;`
- `--accent: #C84B31;`
- `--shell: #101216;`
- `--ground: #F4F0E8;`
- `--paper-ground: #F4F0E8;`
- `--paper-elevated: #FBF9F4;`
- `--stone-mat: #EAE4D7;`
- `--hairline-rule: #D5CEC0;`
- `--ink-primary: #14171C;`
- `--ink-muted: #525760;`
- `--accent-cobalt: #0E44B8;`
- `--accent-vermilion: #B23A24;`
- `--accent-spruce: #1B5E4B;`
- `--stage-ground: #111317;`
- `--stage-ink: #F4F0E8;`
- `--panel: #FFFFFF;`

## 3. Typography & Radii
- **Font Stack (10x):** `ui-monospace, "SF Mono", Menlo, monospace`
- **Font Stack (3x):** `inherit`
- **Font Stack (2x):** `'Liberation Sans', 'FreeSans', system-ui, sans-serif`
- **Font Stack (2x):** `-apple-system, BlinkMacSystemFont, "Inter", sans-serif`
- **Font Stack (1x):** `ui-monospace, SFMono-Regular, Menlo, monospace`
- **Font Stack (1x):** `"Liberation Sans", "FreeSans", system-ui, -apple-system, sans-serif`
- **Detected `px` Size Range:** `9px` → `124px`
- **Border Radii:** `3px` (54x), `2px` (22x), `6px` (5x), `4px` (3x), `999px` (3x), `50%` (3x)

## 4. Mode Guardrails & Anti-Slop Locks
- Lead above the fold with one clear visual thesis, crisp H1, and a single primary CTA.
- Use optical coupling (multiply display type, relief normals, film grain) instead of generic card grids.
- Audit 1440px, 768px, and 390px viewports via `dom-audit --responsive --a11y`.
- Validate hero-to-ground figure-ground ΔE >= 18 and WCAG >= 4.5:1 on every CTA and caption.

## 5. Verification Gates (`dstack`)
```bash
python3 scripts/dstack_cli.py dom-audit <entry.html> --responsive --a11y
python3 scripts/dstack_cli.py pixel-audit <render.png> --preset editorial
python3 scripts/dstack_cli.py steer polish --mode persuade
```
