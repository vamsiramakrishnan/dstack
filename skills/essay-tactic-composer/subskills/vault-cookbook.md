# Sub-Skill: 4-Axis Composable Lenses, 12 Bundled Tactics & 11 Recipes Cookbook

Treat bundled tactics, exemplar kits, and recipes as **orthogonal SDK craft lenses** inside the **4-Axis Composable Operator Grammar** — never as closed preset templates. Discover capabilities programmatically via `visual-essay-studio/bin/vstudio` or `visual_essay_sdk`, inspect only the 1–2 HTML files you intend to graft, and compose **at most 2–3 orthogonal lenses** onto one unified `visual-essay-studio/sdk/js/bus-runtime.js` clock (`window.renderAt(t)`).

## 1. 4-Axis Composable Operator Lens Matrix (`custom(...)` Always First-Class)

| Axis | Built-In Composable Operators |
|---|---|
| **1 · Source Matter** | `sculpted-3d` · `simulation` · `archival-pd` (`bin/vstudio archives`) · `open-photo` · `typographic-silence` · `custom(...)` |
| **2 · Transform / Craft Operator (SDK Lenses)** | `tactile-pbr-relief` · `in-situ-cutaway` (`4A`) · `two-register-duality` (`@maercihh`) · `scalar-field-quantize` (`field-grid`) · `geometric-anchor-match-cut` (`bin/vstudio match-cut`) · `ordered-dither-print` (`Bayer`) · `custom(...)` |
| **3 · Substrate & Light Physics** | Subject-derived native surface (*cyanotype, sumi ink, darkroom contact sheet, oscilloscope phosphor, etched brass, rag paper, nocturnal obsidian*) — never forced from 6 fixed hex palettes. |
| **4 · Temporal Grammar** | `scroll-choreography` · `orbit-explore` · `rhythmic-match-cut` · `playable-counterfactual` · `ambient-loop` |

Actively invite **cross-operator hybrids** (e.g., `archival-pd` + `geometric-anchor-match-cut` + `scalar-field-quantize`, or `sculpted-3d` + `ordered-dither-print` + `playable-counterfactual`), and pair with `W0.5` Divergence Quota (**Native Proven A**, **Hybrid B**, **Uncharted Wildcard C**).

## 2. Programmatic Discovery (CLI & Python SDK)

```bash
VSTUDIO="${DSTACK_SKILLS_DIR:-$HOME/.gemini/config/skills}/visual-essay-studio/bin/vstudio"
python3 -B "$VSTUDIO" tactics            # 12 verified HTML entries (8 atomic tactics + 4 exemplars)
python3 -B "$VSTUDIO" kits               # 4 scaffoldable exemplar kits (--kit <id>)
python3 -B "$VSTUDIO" archives sources   # 10 public-domain archives (6 keyless + 4 optional env-key)
python3 -B "$VSTUDIO" match-cut --help   # geometric anchor registration (circle|horizon|axis|bbox)
python3 -B "$VSTUDIO" aesthetics         # 9 layouts, 7 palette seeds, 9 optional Aesthetic World Packs
python3 -B "$VSTUDIO" engines            # 6-Pillar engines & clock/guardrail contracts
python3 -B "$VSTUDIO" essay recipe list  # 11 cost-tagged JS recipes (show/add <name>)
```

Python SDK equivalents (from `${DSTACK_SKILLS_DIR:-$HOME/.gemini/config/skills}/visual-essay-studio/sdk/python`):

```python
from visual_essay_sdk import contracts, overlays

tactics = contracts.list_tactics()      # reads assets/tactics/index.json (12 entries, path + exists)
kits = contracts.list_kits()            # 4 exemplar kits
worlds = contracts.list_aesthetics()    # 9 world packs + 7 palette seeds + 9 layouts
photo_facts = overlays.inspect_photo("ref_shot.png")  # dims, palette chord, safe_negative_zones
```

## 3. The 12 Verified Bundled HTML Tactics & Exemplars (`visual-essay-studio/assets/tactics/` + `visual-essay-studio/assets/exemplars/`)

| ID | File (`visual-essay-studio/assets/...`) | 4-Axis Lens Role & Graft Pattern |
|---|---|---|
| `archival-match-cut` | `tactics/archival-match-cut.html` | **`geometric-anchor-match-cut` × `rhythmic-match-cut`**: aligns `bin/vstudio archives` plates on a shared `circle`, `horizon`, `axis`, or `bbox` anchor (`bin/vstudio match-cut`) for `<= 2px` beat-locked cuts on `window.renderAt(t)`. |
| `diptych-photo-distillation` | `tactics/diptych-photo-distillation.html` | **`two-register-duality`**: `50/50` real photo + subject-derived substrate gouache echo + cross-register `box_2d` landmark links on `window.renderAt(t)`. |
| `procedural-field-grid` | `tactics/procedural-field-grid.html` | **`scalar-field-quantize`**: parametric dot / contour / hatch spatial field-grid supporting scalar/vector fields and `mode: 'image'` distillation on `window.renderAt(t)`. |
| `rough-field-journal-sketch` | `tactics/rough-field-journal-sketch.html` | **`in-situ-cutaway` / annotation**: seeded `8 fps` Rough.js hand-inked callouts, hachure fills & traces over WebGL or `Nano Banana` plates. |
| `kinetic-text-motion-studies` | `tactics/kinetic-text-motion-studies.html` | **`typographic-silence`**: SDF prose silhouette reflow + redaction-bar declassification driven by `0..1` clock progress. |
| `simulation-fracture-glitch` | `tactics/simulation-fracture-glitch.html` | **`custom(...)` / cutaway**: WebGL CMY/RGB glitch-void shader (`uGlitch`, `uPointer`, click burst) exposing hidden wireframe layers. |
| `night-dive-pixel-cinema` | `tactics/night-dive-pixel-cinema.html` | **`ordered-dither-print` / indexed**: stepped `12 fps` `288×162` indexed pixel framebuffer for nocturnal depth plunges. |
| `holographic-depth-transition` | `tactics/holographic-depth-transition.html` | **`two-register-duality` peel**: albedo + grayscale depth-map `2.5D` contour peel (`uProgress`, `uPointer`, sonar pulse). |
| `inline-scrub-prose` (`explorable-lab`) | `exemplars/explorable-lab-ciechanowski.html` | **`playable-counterfactual`**: draggable `.scrub-num` inline spans + 2-stage live physics + live equation updates. |
| `prose-linked-ink-pills` (`editorial-spread`) | `exemplars/editorial-spread-pudding.html` | **`scroll-choreography`**: sticky `38/62` split-stage + `.ink-pill` highlighters + Act-3 side flip. |
| `clutter-scatter-physics` (`kinetic-manifesto`) | `exemplars/kinetic-manifesto-human.html` | **`typographic-silence`**: `8:1` optical serif shock + interactive rigid-body clutter scatter + deliberate silence beat. |
| `single-bus-papercraft-bento` (`bento-optical`) | `exemplars/bento-optical-gallery.html` | **multi-plane bus**: `1px` 4-plane hairline Bento grid synchronized on a single `bus` clock. |

## 4. The 11 Cost-Tagged `visual-essay` JS Recipes

Inspect any recipe's module, tokens, rules, and GPU cost with `bin/vstudio essay recipe show <name>` and copy it with `bin/vstudio essay recipe add <name>`:
- **Three.js / Shader (`three`)**: `post`, `mono-grade`, `ascii-pass`, `gltf-scrub`, `instanced-field`, `clip-reveal`, `p5-faceplate`, `craft-pbr`, `field-grid`
- **DOM / Mode C & Archival (`dom` / `canvas`)**: `diptych-overlay`, `match-cut`

## 5. Single-Clock Grafting Rule & Tier 0 Floor

When grafting any tactic or recipe into a `vstudio scaffold` project, bind its tick/progress callback to `createStudioBus()` (`visual-essay-studio/sdk/js/bus-runtime.js`) and project any 3D callouts through `createElementBus(bus).projectAnchors(camera, w, h)`. Never leave an independent `requestAnimationFrame` loop running when `?p=` or `window.renderAt(t)` pauses the bus, and preserve Tier 0 physics (`0` errors, `0px` overflow, `>= 4.5:1` contrast via `dstack_cli.py contrast`, `M50 <= 0.6`, verified licenses).
