# Computational Craft, Spatial Solving, DAGs & Director's Workbench

Use computation *before* drawing pixels whenever pose, occlusion, cast shadows, physical support, multilingual typography, or post-delivery direct editing govern the deliverable. Every primitive below runs locally in pure Python 3.12 + Pillow with zero external build steps.

## 1. Dual-Route Spatial Study & Computational Solver (`solve`)

For any spatial illustration, 3D diorama, cutaway, or narrative scene with meaningful depth (even when the final medium is 2D watercolor, ink, SVG, or a Nano Banana 3 shoot):

1. **Test viewpoint & occlusion in simplified 3D first.** Author a compact scene JSON (`objects` of `box`/`slab`/`plane`/`sphere`/`cylinder`/`limb`, optional `cameras`, and directional `light`) and score 6 distinct viewpoints automatically:
   ```bash
   python3 scripts/dstack_cli.py solve <project>/scene.json --out-dir <out>/study_3d/
   ```
   `solve` computes an exact perspective z-buffer + directional shadow map for every camera, outputting:
   - `viewpoints_sheet.png`: labeled 6-view contact sheet paired with measured `focal_coverage`, `min_focal_visibility` (catches hidden hands/props immediately), `quiet_space_ratio`, `clipped_focals`, `merged_focal_silhouettes`, and `occlusion_order_back_to_front`.
   - `guides/`: pixel-aligned `light_guide.png`, `shadow_mask.png`, `part_id.png` + `part_id_legend.json`, `depth_guide.png`, `normal_guide.png`, and back-to-front `contours.svg`.
2. **Place limbs, clear props & verify balance deterministically:**
   - **2-Bone & Multi-Joint FABRIK IK (`--mode ik` / `--mode fabrik`):** Solves exact joint coordinates with pole vectors and interior joint-angle bounds (`min_angle_deg`/`max_angle_deg`) before drawing limbs.
   - **15-Axis SAT Oriented-Box Clearance (`--mode box` / `--mode clearances`):** Sweeps collision-free yaw poses and audits pairwise signed gaps (catching interpenetrations and accidental tangencies).
   - **Static Center-of-Mass Stability (`--mode stability`):** Projects combined COM onto the 2D convex hull of the support footprint and checks optional lever moment balance so bodies never float or tip.
3. **Transfer computed light strictly inside each 2D receiver:** Borrow [light-guide-2d.js](../exemplars/blocks/light-guide-2d.js) to clip cast shadows to each visible painted surface from `part_id.png`, or feed `depth_guide.png`/`light_guide.png` into `shoot --sref` and `relief`.

## 2. Diagnostic Pure-Code Craft Rules (`Use when / Fix / Judge`)

When a brief calls for zero-GenAI pure-code illustration, printmaking, or scientific figures, route through `aesthetics-search "<query>" --craft-mode code` and pair one of the atomic blocks in `exemplars/blocks/` with concrete visual failure-mode checks:

| Medium / Deliverable | Atomic Block | Diagnostic Rule (`Use when` → `Fix` → `Judge`) |
|---|---|---|
| **Wet Pigment & Watercolor** | [wet-pigment-wash.js](../exemplars/blocks/wet-pigment-wash.js) | *Use when* forms look like uniform flat fills or uniform Gaussian blur. *Fix:* layer unequal transparent washes with explicit `wet`/`firm`/`dry` edge roles, reserve paper whites before darks, and keep opaque occlusion separate from transparency. *Judge:* broad tonal turns read at thumbnail scale before paper grain appears. |
| **Print Separations (Riso/Woodcut/Halftone)** | [print-separation-plate.js](../exemplars/blocks/print-separation-plate.js) | *Use when* color feels like smooth digital gradients instead of physical ink plates. *Fix:* separate into 2–4 spot-ink plates composited via `multiply` over warm cotton rag with controlled sub-pixel press shift and rotated halftone screens. *Judge:* overprint darks derive naturally from overlapping plates. |
| **Scientific & Analytical Figures** | [scientific-tufte-figure.js](../exemplars/blocks/scientific-tufte-figure.js) | *Use when* multi-series charts hide uncertainty behind floating legends and box grids. *Fix:* align shared scales, attach direct endpoint labels with `tabular-nums`, show explicit `lo..hi` confidence bands, and strip non-data ink. *Judge:* every claim reads directly on the curve without eye tennis. |
| **2D Calculated Light & Occlusion** | [light-guide-2d.js](../exemplars/blocks/light-guide-2d.js) | *Use when* cast shadows float across foreground objects or ignore shared light direction. *Fix:* generate `part_id.png` + `shadow_mask.png` via `solve` and clip light strictly inside each receiver surface. *Judge:* trace one shadow edge across an object junction and verify front/back continuity. |
| **Everything from one part** | [one-part-builds-all.js](../exemplars/blocks/one-part-builds-all.js) | *Use when* the parts are the subject, such as stitches, bricks or seeds, or when an amount has to be counted. *Fix:* draw as always, and let the block set one part at each place of a grid. Choose the part from the story, never a dot by habit. *Judge:* somebody can count the parts and get the figure in the text. Wrong for food, skin and cloth, which have to show their own surface. |
| **Parametric / Editable Source** | [parametric-params-contract.js](../exemplars/blocks/parametric-params-contract.js) | *Use when* artwork must support rapid human parameter tuning or reproducible DAG rebuilds. *Fix:* consume a small typed `params.json` file without coupling drawing code to workbench internals. |

## 3. Multilingual Typography & Silent-Fallback Gate (`font-audit`)

Never trust system font substitution on posters, editorial spreads, or CJK/Arabic/Cyrillic artwork:

```bash
python3 scripts/dstack_cli.py font-audit --suggest-lang zh
python3 scripts/dstack_cli.py font-audit <project>/fonts/NotoSerifSC.ttf --text "山川异域" --license <project>/fonts/OFL.txt
python3 scripts/dstack_cli.py font-audit <project>/index.html
```

- **Zero-dep SFNT inspection:** Parses TrueType/OpenType/TTC `cmap` (Formats 4 & 12), `name`, and `fvar` variable-axis tables directly in stdlib Python, catching missing glyphs (tofu) and recording SHA-256 + license provenance.
- **Live HTML fallback inspection:** Launches headless Chromium, awaits `document.fonts.ready`, and flags declared primary families missing from loaded `@font-face` entries.

## 4. Hermetic Multi-Backend DAG & Reproducible Bundles (`dag`)

Coordinate multi-tool pipelines (`python`, `node`, `dstack`, or external executables like `typst`/`resvg`/`blender`) via `<project>/project.json` with strict path containment, cycle detection, and SHA-256 content-addressed caching:

```bash
python3 scripts/dstack_cli.py dag validate <project>
python3 scripts/dstack_cli.py dag run <project>
python3 scripts/dstack_cli.py dag export <project> --to <out>/bundle --verify-determinism
```

`dag export --verify-determinism` bundles `exports/`, `source/`, `evidence.json` (SHA-256 receipts for every source, param, node, and output), and `RERUN.md`, re-running cleanly with `--no-cache` to prove byte-identical reproducibility.

## 5. Live Director's Workbench & Spatial Pin Loop (`workbench`)

**Strict Stage Boundary:** Complete native artwork creation, blind review, and final selection *before* initializing or registering the workbench. Never simplify medium handling, flatten author-delivered layers, or rewrite art code solely to fit a schema.

```bash
# 1. Register selected final (PNG, interactive HTML/3D stage, or project.json DAG export)
python3 scripts/dstack_cli.py workbench init <project> --image final.png --params params.json --layer hero:layers/hero.png

# 2. Launch authenticated loopback studio (or zero-server standalone HTML for remote review)
python3 scripts/dstack_cli.py workbench serve <project>
python3 scripts/dstack_cli.py workbench export-html <project> --to <out>/studio.html

# 3. Spatial pin feedback -> matched 1:1 review crops -> verified version -> handled
python3 scripts/dstack_cli.py workbench feedback <project> --pending > <out>/pending.json
python3 scripts/dstack_cli.py review-sheet --out <out>/pin_check.png --images v1.png v2.png --from-feedback <out>/pending.json --diff-strip --view-code
python3 scripts/dstack_cli.py workbench handled <project> --ids N01 --version v002
python3 scripts/dstack_cli.py workbench export <project> --version v002 --format source --to <out>/delivery
```

- Typed RFC-6901 **JSON-Pointer bindings** (`text`, `number`, `color` with live WCAG contrast badges, `boolean`, `enum`) reject undeclared or out-of-range writes.
- Agent patches (`workbench patch <project> --file patch.json`) require `expectedRevision` optimistic locking so concurrent user edits are never clobbered.
- Every saved point or rectangle pin captures both an annotated context PNG and a 1:1 crop PNG inside `.workbench/snapshots/`.
