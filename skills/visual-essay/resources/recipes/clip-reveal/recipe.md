---
recipe: clip-reveal
layer: three
does: Hides the part of an object beyond a plane, so the object can rise from behind a floor or slide out of a wall.
cost: no extra draw call; one clipping plane per material
needs:
---

## When to use

Use it when an object must enter from behind an edge that is not the frame edge. Move the object with a timeline track; the plane hides the part that has not yet arrived.

## Use

```js
import { clipReveal } from './recipes/clip-reveal.js';

const slab = world.scene.getObjectByName('slab');
clipReveal(renderer, slab.material, { height: 0 });   // hide everything below y = 0
const rest = slab.position.y;
timeline.track(rest - T.object.slab.height, [{ at: T.dur.short, duration: T.dur.camera, ease: T.ease.reveal, to: rest }], (y) => { slab.position.y = y; });
```

Pass `normal: [1, 0, 0]` for a vertical plane. `setHeight(value)` on the returned object moves the plane.

## Tokens to add

design.md:

| token | value | range | src | note |
|---|---|---|---|---|
| object.slab.height | 3 | 1..6 | agent | height of the object in scene units |

## Rules to add

None beyond the motion rules that already govern the track.

## Limits

- The plane clips the materials you pass. A material shared with another object clips that object too; clone it first.
- It sets `renderer.localClippingEnabled = true`.
