// Hides the part of an object on the far side of a plane, so the object can rise from behind an edge.
// With the default normal the plane is horizontal: everything below `height` is hidden.
import { Plane, Vector3 } from 'three';

export function clipReveal(renderer, materials, { normal = [0, 1, 0], height = 0 } = {}) {
  renderer.localClippingEnabled = true;
  const plane = new Plane(new Vector3(normal[0], normal[1], normal[2]).normalize(), -height);
  for (const material of [].concat(materials)) {
    material.clippingPlanes = [plane];
    material.needsUpdate = true;
  }
  return { plane, setHeight(value) { plane.constant = -value; } };
}
