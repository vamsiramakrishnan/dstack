---
spec: aesthetics
title: <name of the look>
status: draft
---

# aesthetics.md

> Profile: noir. A lit scene under one spot light, graded to monochrome and drawn as glyphs.
> This file owns the look: color, type, material, surface, shadow, light, space, radius. It reads no other file.
> Every row and rule below is a proposal, tagged `agent`. Measure your references first, then confirm, change or remove each one.
> Remove every line that starts with ">" before approval.

## Observations

> Run `essay.mjs observe <image>` on each reference and paste the measured facts here: `- O1 [reference] fact`.
> Then replace `agent` with the observation ID on each row and rule that the fact supports.
- none yet

## Parameters

| token | value | range | src | note |
|---|---|---|---|---|
| color.ink | #0b0b0c | fixed | agent | darkest value; the ground of every frame |
| color.paper | #e9e6df | fixed | agent | lightest value; light and glyphs |
| color.mid | #8a8780 | fixed | agent | mid grey; secondary type on `color.ink` |
| material.model | lit-mono | one-of: unlit, lit-mono | agent | one spot key and one fill, graded to monochrome |
| light.key.intensity | 3.2 | 1..8 | agent | the key is a spot light; its cone leaves the rest dark |
| light.key.x | -3 | -10..10 | agent | position of the key light |
| light.key.y | 7 | 2..12 | agent | |
| light.key.z | 4 | -10..10 | agent | |
| light.key.aim.x | 0.4 | -6..6 | agent | point the key light aims at |
| light.key.aim.y | 0.6 | 0..4 | agent | |
| light.key.aim.z | 0 | -6..6 | agent | |
| light.key.angle | 0.42 | 0.2..0.9 | agent | half-angle of the cone, in radians |
| light.key.penumbra | 0.45 | 0..1 | agent | softness of the cone's edge |
| light.key.shadow | 1024 | 512..2048 | agent | shadow map size in px |
| light.key.bias | -0.0005 | -0.01..0 | agent | |
| light.fill.intensity | 0.12 | 0..0.4 | agent | ambient fill; a low value keeps shadows dark |
| surface.grade.contrast | 1.3 | 1..2 | agent | slope of the tone curve |
| surface.grade.pivot | 0.4 | 0.3..0.6 | agent | lightness that the curve turns about |
| surface.grain.opacity | 0.06 | 0.02..0.12 | agent | strength of the grain in the grade |
| surface.ascii.cell | 9px | 6px..16px | agent | width of a glyph cell; the cell is twice as tall |
| surface.ascii.ramp | .:-=+*#%@ | fixed | agent | glyphs from sparse to dense; a blank comes first |
| surface.ascii.mix | 1 | 0..1 | agent | 0 shows the graded image, 1 shows glyphs |
| space.margin | 24px | 16px..40px | agent | page margin for DOM type |

| type | family | weight | size | tracking | src | role |
|---|---|---|---|---|---|---|
| display | IBM Plex Mono | 600 | clamp(28px, 4vw, 64px) | -0.02em | agent | titles |
| label | IBM Plex Mono | 400 | 13px | 0.06em | agent | captions, metadata and the glyph atlas |

## Do

- A10 Set `outputColorSpace` to `SRGBColorSpace` and `toneMapping` to `NoToneMapping`, so token colours render exactly. `code` `agent`
  - assert: require-assign outputColorSpace = SRGBColorSpace; require-assign toneMapping = NoToneMapping
- A11 Send every frame through the monochrome grade. `code` `agent`
  - assert: calls(monoGrade) >= 1
- A12 Light the scene with one spot light as the key and one ambient fill. `code` `agent`
  - assert: news(SpotLight) == 1; news(AmbientLight) <= 1
- A13 Draw the glyphs in one pass from one atlas. `code` `agent`
  - assert: calls(asciiPass) == 1
- A14 Set essay text in the DOM, in the type roles. `code` `agent`
  - assert: no-ident TextGeometry, FontLoader; no-module troika

## Don't

- A40 Don't write a colour literal in the source. Add a `color` token and import it. `code` `me`
  - assert: no-literal hex
- A41 Don't add a second light source. Shape the frame with `light.key` and let the rest fall dark. `code` `agent`
  - assert: no-ident PointLight, DirectionalLight, HemisphereLight, RectAreaLight, PMREMGenerator
- A42 Don't add bloom, depth of field or colour grading passes. Use the grade and the glyph pass only. `code` `agent`
  - assert: no-ident UnrealBloomPass, BokehPass, AfterimagePass, LUTPass, EffectComposer
- A43 Don't draw particles with `Points`. Use the instanced-field recipe. `code` `agent`
  - assert: no-ident Points, PointsMaterial
- A44 Don't tint the image. Colour comes from `color.ink` and `color.paper` alone. `eye` `agent`

## Constraints

- A70 `color.paper` on `color.ink` has a contrast of 12:1 or higher. `spec` `agent`
  - assert: contrast(color.paper, color.ink) >= 12
- A71 The look uses 2 typefaces at most. `spec` `agent`
  - assert: distinct(type.*.family) <= 2
- A72 Every still stays monochrome. `measure` `agent`
  - assert: chroma_p95 <= 6
- A73 The darkest twentieth of every still is near black. `measure` `agent`
  - assert: lightness_p05 <= 0.12
- A74 The palette holds 4 colours at most. `spec` `agent`
  - assert: count(color.*) <= 4
- A75 `color.mid` on `color.ink` has a contrast of 4.5:1 or higher, so secondary type stays readable. `spec` `agent`
  - assert: contrast(color.mid, color.ink) >= 4.5

## Open questions

- none yet
