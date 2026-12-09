---
recipe: post
layer: three
does: A post chain for WebGLRenderer. The scene renders to a target, then full-frame passes run in order.
cost: 1 extra draw call and 2 triangles per pass; one half-float target and two byte targets at frame size
needs:
---

## When to use

Use it when the whole frame needs a treatment: a grade, glyphs, a dither. Other recipes (mono-grade, ascii-pass) are passes for this chain.

## Use

```js
import { createPost, pass } from './recipes/post.js';

const post = createPost(renderer);          // in init
post.add(pass(fragmentShader, uniforms));   // one call per pass, in order
post.resize();                              // in resize, after renderer.setSize
renderer.info.reset();                      // in render, when renderer.info.autoReset is false
post.render(scene, camera);
```

## Contract between passes

- The first pass reads linear scene colour and returns display-referred colour.
- Every later pass reads and returns display-referred colour.
- The last pass draws to the screen.
- Every pass material has the uniforms `tInput` and `uResolution`.
- Pass a token colour to a shader with `displayColour(value)`.

## Rules to add

None. The recipes that add passes bring their own rules.

## Limits

- It targets WebGLRenderer. On WebGPURenderer, write the passes as TSL nodes instead.
- Set `renderer.info.autoReset = false` and call `renderer.info.reset()` once per frame, or `stats()` reports the last pass only.
