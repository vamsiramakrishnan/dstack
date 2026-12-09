---
recipe: craft-pbr
layer: three
does: Creates a matte MeshPhysicalMaterial for handcrafted wool, felt, clay, or wood with SRGBColorSpace albedo and NoColorSpace normal/roughness maps.
cost: 1 PBR material draw per mesh; 0 extra render passes (uses standard three.js lighting + sheen)
needs:
---

## When to use

Use it in Mode A tactile 3D miniature dioramas whenever a sculpted hero or set prop needs physical wool, felt, terracotta clay, or painted wood micro-surface response instead of flat unlit planes or glowing additive meshes.

## Use

```js
import { craftPbrMaterial } from './recipes/craft-pbr.js';

const feltMat = craftPbrMaterial({
  albedo: albedoTex,
  normal: normalTex,
  roughness: roughnessTex,
  color: T.color.field,
  sheen: T.material.craft.sheen,
  sheenColor: T.color.paper,
  roughnessValue: T.material.craft.roughness,
});
const puppet = new THREE.Mesh(geometry, feltMat);
```

## Tokens to add

aesthetics.md:

| token | value | range | src | note |
|---|---|---|---|---|
| material.craft.sheen | 0.88 | 0.5..1.0 | agent | soft velvet/wool grazing sheen |
| material.craft.roughness | 0.92 | 0.75..1.0 | agent | matte clay/felt diffuse roughness |

## Rules to add

Replace `A__` with the next free ID in `aesthetics.md`.

- A__ Build tactile diorama props with `craftPbrMaterial` and linear normal/roughness maps. `code` `agent`
  - assert: calls(craftPbrMaterial) >= 1

## Limits

- Never assign `THREE.SRGBColorSpace` to `normal` or `roughness` maps; `craftPbrMaterial` enforces `THREE.NoColorSpace` on both and `THREE.SRGBColorSpace` on `albedo`.
- Never pair hero diorama meshes with `THREE.AdditiveBlending`; physical craft surfaces stay opaque or matte-translucent under key/fill lighting.
