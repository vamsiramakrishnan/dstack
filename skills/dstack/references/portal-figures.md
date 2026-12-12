# 3D figures in an article

Use `portal-bundle` when a reader should be able to scroll past a figure, change an input and compare the result in a second figure. The article owns reading order, text, controls and focus. PortalGL tracks the figure rectangles. Three.js draws only the visible figures on one transparent WebGL2 canvas.

## Try a comparison

Install the locked runtime with `./install.sh --only dstack --with-runtime` from the checkout. Then run these commands from the dstack skill directory.

```sh
cp -R examples/gears /tmp/working-parts
python3 scripts/dstack_cli.py portal-bundle /tmp/working-parts --out /tmp/working-parts.html
```

Open the output offline. Move the input to 90°. The white gear moves 45°. Scroll to the two trains. They show the same input at the same scale. Adding a gear changes the direction of the output. Move the input back to zero and compare the marks.

The [article](../examples/gears/index.html) sets the layout. The [figure module](../examples/gears/figures.js) shares a single angle across all three diagrams. The [gear profile](../examples/gears/wheel.js) builds the teeth at their pitch radii. Edit the copied project and rebuild to iterate.

## Author a figure

1. Give the project an `index.html` with an explicit closing body tag and a `figures.js` module. Write the claim in HTML first.
2. Give each rectangular host a unique `data-portal` value and a size. Place a fallback inside a child element. Keep interactive controls, labels and captions outside the host. The child stays in layout and becomes invisible after the first successful draw.
3. Return a scene and camera from the module's default export. The factory runs once per host on first visibility. Keep a shared input in module scope when figures should agree. Call `invalidate()` after an edit. Use the supplied abort signal to remove event listeners on teardown.
4. Bundle the project with `python3 scripts/dstack_cli.py portal-bundle <project> --out article.html`. Use trusted source files. The command bundles JavaScript imports, including local modules and Three.js addons. Inline styles and use data URLs for media. The bundler leaves URLs in HTML, CSS and runtime fetches untouched.

A host can be as small as this one.

```html
<figure>
  <div data-portal="incline" style="height: 260px" aria-hidden="true">
    <span>0° → 45°</span>
  </div>
  <figcaption>The slope steepens from horizontal to 45°.</figcaption>
</figure>
```

The module below maps scroll position to an absolute pose. Scrolling back reverses the move without accumulating deltas.

```js
import * as THREE from 'three';

export default function create({ id, host, renderer, invalidate, signal }) {
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(45, 1, 0.1, 100);
  camera.position.z = 4;
  const beam = new THREE.Mesh(
    new THREE.BoxGeometry(2.4, 0.15, 0.35),
    new THREE.MeshNormalMaterial()
  );
  scene.add(beam);
  return {
    scene, camera,
    frame({ width, height, progress, reducedMotion }) {
      beam.rotation.z = (reducedMotion ? 1 : progress) * Math.PI / 4;
    },
    dispose() {
      beam.geometry.dispose();
      beam.material.dispose();
    }
  };
}
```

## Rendering contract

- The runtime sets perspective aspect from the full host in CSS pixels. For orthographic projections, set the frustum in `frame` and update the projection matrix. A partial view clips pixels without changing the camera.
- Progress runs from 0 at entry through the bottom of the viewport to 1 at exit through the top. Reduced motion holds it at 0.5. Keep direct manipulation available. A pinned host holds a constant progress while pinned.
- The renderer is shared. Leave its render loop, canvas size, scissor and disposal to the runtime. Dispose your own assets. No render loop runs while the article is idle.
- Use ordinary vertical document scroll. Keep hosts separate and free of masks, transformed ancestors and nested scrolling. The shared canvas overlays the page at `--portal-layer` (default 1). Put sticky navigation above that layer.
- Call `window.dstackPortals?.refresh()` after a layout change that moves a host without resizing it or the article. Use `invalidate()` for pose changes and `destroy()` to unmount. With WebGL2 unavailable, the HTML stands on its own and the controller is null.

## Check the claim

Check a phone and desktop viewport. Crop a figure halfway offscreen, resize and return to the same input. Check that framing and the caption still agree. Use the keyboard with reduced motion enabled. Disable WebGL and verify that the reader can still follow the explanation. For a full-screen, timed presentation with beats and camera controls, use [cinema](cinema-presentations.md).
