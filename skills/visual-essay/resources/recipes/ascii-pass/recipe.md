---
recipe: ascii-pass
layer: three
does: Draws the frame as ASCII glyphs. Each cell shows the glyph whose density matches the lightness beneath it.
cost: 1 full-frame pass (1 draw call, 2 triangles); one atlas texture built once from a canvas
needs: post
---

## When to use

Use it when the picture itself should be made of characters. It is a later pass: place it after a pass that returns display-referred grey, such as mono-grade.

## Use

```js
import { asciiPass } from './recipes/ascii-pass.js';

post.add(asciiPass({
  cell: parseFloat(T.surface.ascii.cell),
  ramp: T.surface.ascii.ramp,
  font: T.type.label.family,
  ink: T.color.ink,
  paper: T.color.paper,
  mix: T.surface.ascii.mix,
  pixelRatio: renderer.getPixelRatio(),
}).material);
```

`setMix(value)` on the returned object changes the blend between the image (0) and the glyphs (1). Drive it from a timeline track to resolve a picture into characters.

## Tokens to add

aesthetics.md:

| token | value | range | src | note |
|---|---|---|---|---|
| surface.ascii.cell | 9px | 6px..16px | agent | width of a glyph cell; the cell is twice as tall |
| surface.ascii.ramp | .:-=+*#%@ | fixed | agent | glyphs from sparse to dense; a blank comes first |
| surface.ascii.mix | 1 | 0..1 | agent | 0 shows the image, 1 shows glyphs |

## Rules to add

Replace `A__` with the next free ID in that part of aesthetics.md.

- A__ Draw the glyphs in one pass from one atlas. `code` `agent`
  - assert: calls(asciiPass) == 1

## Limits

- The atlas uses the named font only if the page has loaded it. Otherwise the browser's monospace font draws the glyphs.
- Glyphs are pixels, not text. Keep the essay's words in the DOM.
