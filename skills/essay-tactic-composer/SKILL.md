---
name: essay-tactic-composer
description: Query visual-essay-studio's real bundled assets (12 verified interactive HTML tactics and exemplar kits including archival-match-cut.html, 11 cost-tagged visual-essay JS recipes including match-cut, 10 public-domain archives, 9 Aesthetic World Packs, and the 6-Pillar engine catalog) as composable lenses across the 4-Axis Operator Grammar, inspect live open-URL references via Playwright QA and image measurement, and graft 1-3 orthogonal tactics onto one unified single-clock runtime. Use when selecting composable craft lenses, querying public-domain archives/match-cuts, grafting bundled tactics onto bus-runtime.js, or auditing an open reference URL before building. Do not use for end-to-end essay orchestration (use visual-essay-studio), 4-spec validation alone (use visual-essay), or 1P image/PBR/audio generation (use essay-gemini-art-director).
metadata:
    author: visual-essay-studio
    version: 6.1.0
license: MIT
compatibility: "Requires visual-essay-studio (bin/vstudio + sdk/python/visual_essay_sdk) and visual-essay recipes."
---
# Essay Tactic Composer (`v6.1.0` — 4-Axis Composable Lenses, 12 Tactics & 11 Recipes)

Compose **verified** interactive tactics, exemplar kits, archival match-cuts, and cost-tagged JS recipes from `/home/antigravity/.gemini/skills/visual-essay-studio/` as **orthogonal SDK craft lenses** across the **4-Axis Composable Operator Grammar** (**Source Matter** × **Transform/Craft Operator** × **Subject-Derived Substrate & Light** × **Temporal Grammar**, with `custom(...)` & cross-operator hybrids first-class) onto one unified clock (`sdk/js/bus-runtime.js` `window.renderAt(t)` + `createElementBus`).

## Real Bundled Inventory & CLI Commands

Set `VSTUDIO=/home/antigravity/.gemini/skills/visual-essay-studio/bin/vstudio`:

```bash
# 12 verified interactive HTML tactics (8 atomic incl. archival-match-cut.html + 4 exemplars) & 4 kits
python3 -B "$VSTUDIO" tactics
python3 -B "$VSTUDIO" kits

# 10 public-domain archives (6 keyless + 4 env-key) & geometric match-cut registration (circle|horizon|axis|bbox)
python3 -B "$VSTUDIO" archives sources
python3 -B "$VSTUDIO" match-cut register assets/archives/*.jpg --mode circle --out assets/match_cut/

# 9 Aesthetic World Packs (starting coordinates, not preset walls) & 6-Pillar engine catalog
python3 -B "$VSTUDIO" aesthetics
python3 -B "$VSTUDIO" engines

# 11 cost-tagged visual-essay JS recipes
# (post, mono-grade, ascii-pass, gltf-scrub, instanced-field, clip-reveal, p5-faceplate, craft-pbr, diptych-overlay, field-grid, match-cut)
python3 -B "$VSTUDIO" essay recipe list

# Real open-URL visual inspection, palette/safe-zone measurement & reference observation
python3 -B "$VSTUDIO" qa "<https://open-site.example>" ./ref_audit --scroll 0,0.35,0.7
python3 -B "$VSTUDIO" overlay inspect ./ref_audit/contact_sheet.jpg
python3 -B "$VSTUDIO" essay observe ./ref_audit/desktop_000.png --label R1
```

## Gotchas
- **Compose across axes (max 2–3 orthogonal lenses)**: Combine unexpected operators across planes (`z: 1..5`, e.g., `archival-pd` + `geometric-anchor-match-cut` + `scalar-field-quantize`) without stacking competing tricks on the same plane.
- **Unify every grafted lens onto `bus-runtime.js`**: Wire every imported HTML tactic or `visual-essay` recipe to `createStudioBus()` / `window.renderAt(t)` and `createElementBus()` so `?p=`, `seek-gate`, and `render-mp4` stay `100%` deterministic.
- **Never bypass anti-bot or login walls**: External URL inspection via `qa` / `capture_and_audit` is strictly for polite `200 OK` open pages—abort immediately on `401`/`403`/`429`, CAPTCHAs, or Cloudflare Turnstile gates.

## Progressive Disclosure Sub-Skill Router (`get_skill_resources`)

| Task | Sub-Skill (`subskills/...`) | When to Load |
|---|---|---|
| **4-Axis Lenses, 12 Tactics & 11 Recipes Cookbook** | `subskills/vault-cookbook.md` | Composing 1–3 of the 12 bundled tactics/exemplars (`archival-match-cut.html`, etc.), inspecting the 11 `visual-essay` recipes, or querying `visual_essay_sdk`. |
| **Polite Live Open-URL Reference Auditing** | `subskills/live-harvester.md` | Measuring a user-supplied open `200 OK` reference site into `contact_sheet.jpg`, `qa_report.json`, palette chords, and `R1..R7` facts via `qa`, `overlay inspect`, and `essay observe`. |