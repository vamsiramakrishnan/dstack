---
recipe: match-cut
layer: canvas2d
does: Renders geometrically registered public-domain archival plates on a locked anchor reticle (circle, horizon, axis, or bbox) across deterministic tempo curves driven purely by frame.p / frame.now.
cost: 1 2D canvas pass (+1 cached 96x96 cotton-paper pattern); <2ms/frame under SwiftShader (0 WebGL draw calls)
needs:
---

## When to use

Use it when a visual essay compares forms across centuries, disciplines, or scales via rhythmic geometric match cuts—such as aligning astrolabes, lunar craters, botanical cross-sections, coins, compass roses, and architectural oculi onto one immutable center reticle, horizon datum, or principal axis.

## Pipeline with `vstudio archives` + `vstudio match-cut`

Fetch provenance-tracked public-domain plates and register them to sub-2px jitter before wiring the resulting `cut_schedule.json` into `createMatchCutLayer`:

```bash
# 1. Inspect available public-domain connectors (6 keyless + 4 optional env-key)
bin/vstudio archives sources

# 2. Search keyless museum vaults and save candidates
bin/vstudio archives search "astrolabe brass" --sources keyless --limit 10 --out /tmp/candidates.json

# 3. Download verified plates + SHA-256 provenance manifest.json
bin/vstudio archives fetch /tmp/candidates.json ./plates/raw --min-long-edge 800

# 4. Affine-register sequence onto a locked circular anchor and emit cut_schedule.json + contact sheet
bin/vstudio match-cut register ./plates/raw/*.jpg \
  --out ./plates/registered \
  --mode circle \
  --size 1080x1080 \
  --sort-by luma \
  --curve accelerate \
  --duration 8.0 \
  --fps 24
```

## Use

```js
import { createMatchCutLayer, buildCutSchedule } from './recipes/match-cut.js';

const schedule = await fetch('./plates/registered/cut_schedule.json').then((r) => r.json());

const matchCut = createMatchCutLayer({
  schedule,
  baseUrl: './plates/registered/',
  anchorMode: 'circle',      // 'circle' | 'horizon' | 'axis' | 'bbox'
  curve: 'accelerate',       // 'constant' | 'accelerate' | 'decelerate' | 'pulse'
  showReticle: true,
  reticleColor: 'rgba(191, 73, 43, 0.82)',
  ground: '#f1e8d9',
});

// Plug directly into createEssay({ tokens, scenes, variants, layers: [matchCut] })
// Or drive manually: matchCut.render({ p: 0.42 }) / matchCut.setCurve('pulse')
```

When `frames` and `schedule` are omitted, `createMatchCutLayer` renders 8 deterministic built-in procedural archival specimens locked to `(0.5, 0.5, r=0.28)` so essays preview offline with zero external fetches.

## Tokens to add

design.md:

| token | value | range | src | note |
|---|---|---|---|---|
| object.matchcut.radius | 0.28 | 0.16..0.42 | agent | locked normalized anchor radius relative to plate size |
| object.matchcut.reticle | 1 | 0..1 | agent | show calibrated registration reticle overlay |

motion.md:

| token | value | range | src | note |
|---|---|---|---|---|
| dur.matchcut.sequence | 8.0 | 2.0..24.0 | agent | total match-cut montage cycle duration in seconds |

## Rules to add

Replace `D__` with the next free ID in `design.md`.

- D__ Align archival match-cut sequences through `createMatchCutLayer` using pre-registered plates or deterministic fallback specimens. `code` `agent`
  - assert: calls(createMatchCutLayer) >= 1

## Limits

- Never call `Math.random()` inside custom frame callbacks or overlays (`M48`); paper grain and procedural specimens use deterministic `mulberry32` seeding.
- `render(frameOrSec)` reads ONLY `frame.p` / `frame.progress` / `frame.now` from `createEssay` (or numeric `tSec`); never read `window.scrollY` or start an internal `requestAnimationFrame` loop (`M46`, `M47`).
- Keep `max_jitter_px <= 2.5` in `cut_schedule.json`; if a complex historical engraving fools heuristic edge detection, pass explicit Gemini Omni `box_2d` or `(cx, cy, r)` overrides to `bin/vstudio match-cut register --overrides`.
