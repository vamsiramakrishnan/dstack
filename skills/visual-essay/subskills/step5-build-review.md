# Sub-Skill: Step 5 — Compile, Stage Gates, Blind Review & Ledger (`v5.9.0`)

Use `vstudio essay <cmd>` (or `node scripts/essay.mjs <cmd>`). Check the active stage first (`essay stage`): gates **inform** in `sketch`/`block` and **block** in `refine`/`polish`.

## 1. Scaffold, Variants & Compile (Never Hand-Edit Generated Files!)
```bash
vstudio essay init --profile flat --scaffold   # or --profile noir; installs runtime + .agents/hooks.json
vstudio essay validate .                       # checks F01..V03 across 4 specs + variants/*.md
vstudio essay compile .                        # emits src/tokens.{js,css}, src/variants.js, .essay/*
```
- **Zero-code look exploration (`sketch`)**: Author 2–4 `variants/<name>.md` override tables → `vstudio essay capture --variants --url <url>` → `vstudio essay measure --variants` → pick with `vstudio essay variant pick <name>` (writes values with `src: me`).
- **Cost-tagged capabilities (`polish`)**: `vstudio essay recipe list` / `show <name>` / `add <name>` (`post`, `mono-grade`, `ascii-pass`, `gltf-scrub`, `instanced-field`, `clip-reveal`, `p5-faceplate`). Add the recipe's tokens & rules tagged `agent` and compile.

## 2. One-Change Iteration Loop (`refine` & `polish`)
1. Ensure the page implements the `INTERFACES.md` contract (`createEssay` provides `?p=`, `?v=`, `?freeze=1`, `dataset.essayReady = '1'`, `window.__essay`, and `window.renderAt(t)` for `vstudio render-mp4`).
2. State the single change + Rule ID → make the edit → run:
   ```bash
   vstudio essay gate .                         # validate + AST/fallback lint (incl. dead tokens & M46–M48)
   vstudio essay capture . --url <url_or_html>  # isolated-Chromium stills + run.json + first .essay/baseline/
   vstudio essay measure .                      # CIE Lab ΔE, centroid_x/y, touches_edge, lightness, chroma, run metrics
   ```
3. **Blind A/B Review (Structured JSON Verdict)**: Invoke `blind_eye_reviewer` passing **ONLY** `.essay/review-packet.md` (or `review-packet-motion.md`), Side `A` from `.essay/baseline/`, and Side `B` from `review/` — zero source code, zero change description. It writes `.essay/verdict.json` (and `.essay/verdict-motion.json`), verified by `vstudio essay review-verify`.
4. **Keep or Revert + Ledger**: Keep **ONLY** if `gate`, `measure`, and `review-verify` all pass and `prefers === "B"`. Record every iteration:
   ```bash
   vstudio essay log "<change>" --rule <ID> --kept      # snapshots review/ -> .essay/baseline/
   # or: vstudio essay log "<change>" --rule <ID> --reverted
   ```
   After **3 reverted attempts** at one rule, stop and ask the user. Before ending a session, run `vstudio essay stats` (and `vstudio essay gate --full` on the production build).
5. **Design-System Round-Trip & Video**: Run `vstudio essay handoff .` (`handoff/essay-handoff.json` + `design-system/project/tokens.json`), `vstudio essay import-tokens <tokens.json> --write` on return, and `vstudio render-mp4` (`window.renderAt(t)`) for Director's Cut MP4 export.
