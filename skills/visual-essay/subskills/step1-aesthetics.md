# Sub-Skill: Step 1 — Authoring `aesthetics.md` (The Reusable Look)

`aesthetics.md` owns **only the look**: `color`, `type`, `material`, `surface`, `shadow`, `light`, `space`, `radius`. It reads **no other file**, so one approved `aesthetics.md` can be reused directly across multiple essays!

1. Measure reference images first. `essay.mjs draft <image...> --brief "<the user's words>"` writes draft `aesthetics.md`, `design.md` and `taste.md` from them in one step, with every measured value cited; `essay.mjs observe <image>` (or `vstudio essay observe <image>`) prints the facts for one image. Use zero adjectives.
2. Author `aesthetics.md` using the strict `resources/FORMAT.md` grammar below (`A10..A39` Do, `A40..A69` Don't, `A70..A99` Constraints). Remove every `>` line and replace all `human-md.ai` example rows before approval.
3. Validate mechanically via `node scripts/essay.mjs validate .` (or `vstudio essay validate .`), then **STOP and wait for user approval** (`status: approved`, zero `agent` sources `A01`).

```markdown
---
spec: aesthetics
title: <name of the look>
status: draft
---

# aesthetics.md

> This file owns the look: color, type, material, surface, shadow, light, space, radius.
> It reads no other file, so one aesthetics.md can serve several essays.
> Every row and rule below is an example taken from one reference. Replace each with what this look's references support.
> Remove every line that starts with ">" before approval.

## Observations

> Write 5 to 8 facts per reference that you can measure or point to. Use no adjectives.
- O1 [human-md.ai] The wall is one colour, #0b41c2, and the floor is one colour, #d1c2af.
- O2 [human-md.ai] Text is #201e1f on light fills and #f4efe8 on colour. No pure black or white appears.
- O3 [human-md.ai] One accent, #fc4109, sits on one object and one dot.
- O4 [human-md.ai] Three typefaces have one job each: a display face at weight 800, a serif, a mono for labels.
- O5 [human-md.ai] Objects are flat cut-outs with painted shadows, tinted #2b0b02 at 38 to 50% opacity.
- O6 [human-md.ai] A noise layer at 6% opacity covers the frame.
- O7 [human-md.ai] The wall carries a highlight of 7% white at its top-left corner.

## Parameters

> One row per value. `range` says how far the value may move without a new approval.
> `src` is an observation ID, `me` (the user said it) or `agent` (you propose it; the user has not confirmed it).

| token | value | range | src | note |
|---|---|---|---|---|
| color.ink | #201e1f | fixed | O2 | darkest value; text on light fills |
| color.paper | #f4efe8 | fixed | O2 | lightest value; text on colour |
| color.field | #0b41c2 | fixed | O1 | wall |
| color.ground | #d1c2af | fixed | O1 | floor |
| color.accent | #fc4109 | fixed | O3 | the motif, plus one object per scene |
| material.model | unlit | one-of: unlit, lit | O5 | unlit means MeshBasicMaterial and no lights |
| surface.grain.opacity | 0.06 | 0.03..0.08 | O6 | full-frame noise layer |
| surface.highlight.opacity | 0.07 | 0..0.07 | O7 | white highlight on a flat fill |
| shadow.tint | #2b0b02 | fixed | O5 | painted shadows take this tint, never neutral black |
| shadow.opacity | 0.45 | 0.35..0.50 | O5 | |
| space.margin | 24px | 16px..40px | agent | page margin for DOM type |
| radius.pill | 999px | fixed | agent | header buttons |

> A table whose first header cell is a namespace defines one token per cell: `type.display.weight` and so on.

| type | family | weight | size | tracking | src | role |
|---|---|---|---|---|---|---|
| display | Bricolage Grotesque | 800 | clamp(48px, 7vw, 140px) | -0.045em | O4 | titles |
| contrast | Instrument Serif | 400 | clamp(41px, 6vw, 120px) | -0.01em | O4 | one word set against the display face |
| label | Cutive Mono | 400 | 15px | 0.04em | O4 | captions and metadata |

## Do

> One rule per line: ID, text of 20 words or fewer, then a check tag and a src tag.
> `spec`, `code` and `measure` rules need an `assert:` line. `eye` rules go to the reviewer and take none.
- A10 Set `outputColorSpace` to `SRGBColorSpace` and `toneMapping` to `NoToneMapping`, so token colours render exactly. `code` `agent`
  - assert: require-assign outputColorSpace = SRGBColorSpace; require-assign toneMapping = NoToneMapping
- A11 Give each shadow its own plane in `shadow.tint` at `shadow.opacity`, with normal blending. `eye` `O5`
- A12 Keep paint texture on flat fills, beneath the grain layer. `eye` `O6`
- A13 Set essay text in the DOM, in the three type roles. `code` `O4`
  - assert: no-ident TextGeometry, FontLoader; no-module troika

## Don't

> Each Don't names the default it refuses, then what replaces it.
- A40 Don't write a colour literal in the source. Add a `color` token and import it. `code` `me`
  - assert: no-literal hex
- A41 Don't use pure black or pure white. Use `color.ink` and `color.paper`. `spec` `O2`
  - assert: equals(color.*, "#000000") == 0; equals(color.*, "#ffffff") == 0
- A42 Don't light the scene. Use `material.model` and the painted shadows of A11. `code` `O5`
  - assert: no-ident AmbientLight, DirectionalLight, PointLight, SpotLight, HemisphereLight, shadowMap, MeshStandardMaterial, MeshPhysicalMaterial, PMREMGenerator
- A43 Don't add bloom, depth of field or colour grading. Grain is the only full-frame effect. `code` `O6`
  - assert: no-ident UnrealBloomPass, BokehPass, AfterimagePass, LUTPass
- A44 Don't use a gradient as a background. Use one flat `color` token under `surface.highlight.opacity`. `eye` `O7`
- A45 Don't add particles, fog or glass. Use the objects that design.md names. `code` `me`
  - assert: no-ident Points, PointsMaterial, Fog, FogExp2, MeshTransmissionMaterial

## Constraints

> A constraint fails the build when broken, whatever the render looks like.
- A70 Text contrast is 4.5:1 or higher on both fills. `spec` `me`
  - assert: contrast(color.ink, color.ground) >= 4.5; contrast(color.paper, color.field) >= 4.5
- A71 The look uses 3 typefaces at most. `spec` `O4`
  - assert: distinct(type.*.family) <= 3
- A72 The display size is 6 times the label size, or more, at the desktop viewport. `spec` `agent`
  - assert: ratio(type.display.size, type.label.size) >= 6
- A73 The palette holds 8 colours at most. `spec` `agent`
  - assert: count(color.*) <= 8

## Open questions

> At most 5. The user can answer each in one line. Write "none yet" when there are none.
- none yet
```
