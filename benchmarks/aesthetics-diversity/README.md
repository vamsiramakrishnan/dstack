# Aesthetics Diversity & Anti-Slop Benchmark (`Gemini Embedding 2` × `Gemini Decision 2`)

This benchmark empirically tests and calibrates the two orthogonal pillars required for a non-slop, high-diversity `aesthetics.db`:

1. **Calibrated Anti-Slop & Subject-Portability Gating (`gemini-decision-2`, `POST /v1beta/decisions`):**
   - Evaluates 5 independent questions (`is_generic_slop`, `has_physical_mechanism`, `has_subject_leakage`, `craft_specificity` 0–4 rubric, and 11-way `aesthetic_family`) in a single zero-output-token pass (`$0.10 / 1M input tokens`).
   - Also acts as a **gray-zone pairwise redundancy arbiter** (`are_functionally_duplicate` + `distinctness_score`) for style pairs whose embedding similarity falls in the ambiguous overlap band between near-duplicates and distinct same-family siblings.
2. **Modality-Separated Distance Geometry (`gemini-embedding-2`):**
   - Keeps `text_vec` and `image_vec` in strictly separate L2-normalized 768-d spaces to eliminate cross-modal cosine baseline bias.
   - Measures true portfolio spread via **Vendi Score** ($\exp(-\sum \lambda_i \ln \lambda_i)$ on the normalized Gram matrix), mean/min pairwise cosine distance, duplicate-cluster collision rate, and aesthetic family Shannon entropy.

## Ground-Truth Labeled Corpus (`style_corpus_100.json`, $N = 100$)

| Bucket | Count | Purpose |
|---|---:|---|
| `canonical` | 60 | 10 orthogonal design families × 6 concrete mechanisms each (spatial/optical typography, printmaking, photographic darkroom, architectural/technical, editorial grid, 3D material craft, cinematography, scientific/cartographic, packaging/industrial, motion/illustration) |
| `slop` | 20 | 20 topically spread AI slop clichés (neon cyberpunk, dark SaaS KPI cards, luxury CGI gold, boho arches, vaporwave, etc.) engineered to **fool naive embedding-only MMR** into selecting "diverse slop" |
| `near_duplicate` | 12 | Paraphrased clones across 5 duplicate groups (including 3 rewrites of the Anamorphic Perspective Typography Poster) engineered to **fool quality-only Top-K** into mode collapse |
| `subject_leakage` | 8 | Optically strong, non-slop craft descriptions that hardcode literal scenes/landmarks/brands, testing separation of optical craft from style portability |

Plus **Suite D (Multimodal Pixel Validation, 18 images)**: 12 real high-craft visual plates from `skills/dstack/exemplars/` and `showcases/images/` (reeded glass, rain nocturne, submerged caustics, kintsugi Fresnel, 3D SVG extrude, 35mm optical rig, tactile atlas, archival cinema, studio rangefinder, oil painting, editorial covers), 2 slight-crop (92%) visual near-duplicates, and 4 synthetic digital-slop plates (dark SaaS KPI cards, sterile neon gradient, flat clip-art boxes, generic PPT bullets).

## Running

```bash
# Regenerate the 100-style corpus
python3 benchmarks/aesthetics-diversity/build_corpus.py

# Fast offline validation (zero API calls)
python3 benchmarks/aesthetics-diversity/run_benchmark.py --backend local

# Full live evaluation with Gemini Embedding 2 + Gemini Decision 2
python3 benchmarks/aesthetics-diversity/run_benchmark.py --backend gemini --workers 8

# Run unit tests (diversity engine + LanceDB engine)
python3 -m unittest -v tests/test_aesthetics_diversity.py tests/test_aesthetics_db.py

# Build a live 500+ style gated LanceDB universe (~/.dstack/aesthetics.lance)
python3 skills/dstack/scripts/dstack_aesthetics_harvest.py \
  --db ~/.dstack/aesthetics.lance --backend gemini \
  --report-out benchmarks/aesthetics-diversity/harvest_report_gemini.json

# Query the LanceDB universe (Hybrid BM25 + Embedding 2 RRF + Anti-Slop MMR + Visual Contact Sheet)
python3 skills/dstack/scripts/dstack_aesthetics_db.py search \
  "architectural optical illusion typography poster" --k 6 \
  --sheet benchmarks/aesthetics-diversity/search_contact_sheet.jpg

# Find mathematically distant anti-slop Wildcards
python3 skills/dstack/scripts/dstack_aesthetics_db.py wildcard \
  --away-from spatial/anamorphic-perspective-type --k 4

# Compile a blueprint + active branch rules + orthogonal SREF chord + optical rig
python3 skills/dstack/scripts/dstack_aesthetics_db.py compile \
  spatial/anamorphic-perspective-type \
  --set TITLE=PHASE --set SPATIAL_SYSTEM=angled-fins --set MAIN_COLOR=#C84B31 \
  --sref print/two-ink-risograph-overprint::4.0 \
  --optical rig/hasselblad-portra-daylight
```
