---
recipe: instanced-field
layer: three
does: Draws a grid of quads in one call. Use it for rain, dust, glyph tiles or any crowd of like shapes.
cost: 1 draw call for the whole field; 2 triangles per instance; one matrix update per instance per frame
needs:
---

## When to use

Use it when a scene needs hundreds or thousands of like shapes. One `InstancedMesh` replaces a mesh per shape and a `Points` cloud.

## Use

```js
import { instancedField } from './recipes/instanced-field.js';

const field = instancedField({ columns: r.columns, rows: r.rows, width: r.width, height: r.length, color: T.color.paper });
scene.add(field.mesh);
// in render: place every instance from progress alone
field.update((object, u, v, index) => {
  object.position.set(u * r.spread, v * r.top, 0);
});
```

`u` and `v` run from 0 to 1 across the columns and rows. Derive any variation from `index` with a hash, never from `Math.random()`.

## Tokens to add

design.md, one group per field:

| token | value | range | src | note |
|---|---|---|---|---|
| object.rain.columns | 40 | 10..80 | agent | |
| object.rain.rows | 14 | 4..30 | agent | columns times rows instances, in one draw call |
| object.rain.width | 0.012 | 0.005..0.03 | agent | |
| object.rain.length | 0.5 | 0.2..1.0 | agent | |

## Rules to add

Replace `A__` with the next free ID in that part of aesthetics.md.

- A__ Don't draw particles with `Points`. Use the instanced-field recipe. `code` `agent`
  - assert: no-ident Points, PointsMaterial

## Limits

- The update runs in JavaScript. Past about 20,000 instances, move the placement into the vertex shader.
- `Math.random()` in `update` breaks `deterministic`.
