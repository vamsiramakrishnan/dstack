---
recipe: gltf-scrub
layer: three
does: Loads a glTF scene, such as a Blender export, and sets its animation clips and camera from scroll progress.
cost: the draw calls and triangles of the scene itself; no cost per frame beyond one mixer update
needs:
---

## When to use

Use it when the set, the camera move or an object's motion is authored in Blender. The clip then follows progress, so each frame is the same on every visit and in both scroll directions.

## Use

```js
import { gltfScrub } from './recipes/gltf-scrub.js';

const world = await gltfScrub(T.object.scene.url);   // in init; put the file in public/assets
timeline.track(0, [{ at: 0, duration: scenes.length * unit, ease: T.ease.scrub, to: 1 }], (k) => { state.clip = k; });
// in render:
world.seek(state.clip);
renderer.render(world.scene, world.camera);
```

Give a track a shorter span to play a clip inside one scene. In resize, set `world.camera.aspect` and call `updateProjectionMatrix()`.

## Blender export

Export glTF 2.0 with cameras and animations included. Name the objects that code must find (`world.scene.getObjectByName('slab')`).

## Tokens to add

design.md:

| token | value | range | src | note |
|---|---|---|---|---|
| object.scene.url | assets/scene.gltf | fixed | agent | the Blender export; it lives in public/assets |

## Rules to add

Replace the `__` IDs with the next free IDs in that part.

- D__ Load the set from one glTF file and take its camera and clips from that file. `code` `agent`
  - assert: calls(gltfScrub) == 1
- M__ Don't advance a clip by a clock. Set its time from progress. `code` `agent`
  - assert: no-ident getDelta, getElapsedTime

## Limits

- Every clip is stretched over the same span. Give clips equal length in Blender, or scrub them with separate tracks.
- Draco or KTX2 compressed files need their decoders set on the loader; this module loads plain glTF and GLB.
