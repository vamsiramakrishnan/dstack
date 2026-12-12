# Sub-Skill: Step 4 — Authoring `taste.md` (Judgement & Thresholds Only)

`taste.md` owns **only judgement**: `intent`, `threshold`, `rejection`. It sits at the bottom of the read DAG and may read **all three** (`aesthetics.md`, `design.md`, `motion.md`).

1. **Ask the user for the 4 `intent.*` lines first if not already provided — NEVER invent them.**
2. If `essay.mjs draft` wrote `taste.md`, its thresholds already span the measured references and cite them: keep them, and change one only with the user. Otherwise author `taste.md` using `resources/FORMAT.md` (`T10..T39` Do, `T40..T69` Don't, `T70..T99` Constraints). Never re-declare `color.*`, `type.*`, `dur.*`, or `viewport.*` tokens (`P02`).
3. Validate all 4 files together via `node scripts/essay.mjs validate .` (or `vstudio essay validate .`), then **STOP and wait for approval** before Step 5!

```markdown
---
spec: taste
title: <essay title>
status: draft
---

# taste.md

> Owns judgement: intent, threshold, rejection. Reads aesthetics.md, design.md, and motion.md.
> Remove every line starting with ">" before approval.

## Observations

- O1 [human-md.ai] Wall field colour covers 63% of the desktop frame; floor covers 23%.
- O2 [human-md.ai] Accent colour covers 0.9% of the frame on one object and one dot.
- O3 [human-md.ai] Five palette tokens or fewer exceed 2% pixel share per still.

## Parameters

| token | value | range | src | note |
|---|---|---|---|---|
| intent.first | <first thing reader should notice> | fixed | me | user-supplied |
| intent.rule.broken | <rule broken on purpose and reason> | fixed | me | user-supplied |
| intent.motif | <motif and its job per scene> | fixed | me | user-supplied |
| intent.outside.ref | <outside-web reference and its one rule> | fixed | me | user-supplied |
| threshold.colours.max | 5 | 3..6 | O3 | palette tokens above 2% share |
| threshold.field.share | 0.55..0.72 | fixed | O1 | calm field coverage interval |
| threshold.accent.share | 0.02 | <=0.02 | O2 | max accent share per still |
| threshold.other.max | 0.05 | <=0.08 | agent | max unclassified pixel share |
| threshold.focal.count | 1 | fixed | me | reviewer names one first thing |
| rejection.count | 0 | >=0 | me | logged user rejections |

## Do

- T10 Give each scene one visual idea documented in `design.md` before coding. `eye` `me`
- T11 Subtract one element before adding another; keep it removed if review passes. `eye` `me`
- T12 Let one structural object cross a frame edge in each scene. `eye` `O1`
- T13 Put `color.accent` on one active locus per scene plus the motif. `eye` `O2`
- T14 Give the motif an active job in a scene or omit it. `eye` `me`

## Don't

- T40 Don't centre and mirror a composition. Keep off-centre placement at `layout.subject.x`. `eye` `O1`
- T41 Don't retain an element absent from `scene.*` directions. Remove it or amend `design.md`. `eye` `me`
- T42 Don't ship a render change the blind reviewer rejects. Revert and log under `rejection.*`. `eye` `me`

## Constraints

- T70 Palette tokens covering more than 2% of any still stay within `threshold.colours.max`. `measure` `O3`
  - assert: tokens_above(0.02) <= threshold.colours.max
- T71 Field pixel share stays inside `threshold.field.share` on every still. `measure` `O1`
  - assert: share(color.field) in threshold.field.share
- T72 Accent pixel share never exceeds `threshold.accent.share` on any still. `measure` `O2`
  - assert: share(color.accent) <= threshold.accent.share
- T73 Unclassified off-palette pixels stay at or below `threshold.other.max`. `measure` `agent`
  - assert: share(other) <= threshold.other.max

## Open questions

- none yet

## Notes

### Rejection log
| date | scene | rejected | user_reason | rule_added |
|---|---|---|---|---|
```
