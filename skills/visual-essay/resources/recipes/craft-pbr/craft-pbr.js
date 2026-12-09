// Recipe: craft-pbr (Mode A tactile PBR material factory for wool, felt, clay, and wood)
// Enforces linear NoColorSpace on normal/roughness maps and SRGBColorSpace on albedo maps.
import * as THREE from 'three';

function configureMap(tex, colorSpace, repeat) {
  if (!tex) return null;
  tex.colorSpace = colorSpace;
  if (repeat != null) {
    const rx = Array.isArray(repeat) ? repeat[0] : repeat;
    const ry = Array.isArray(repeat) ? repeat[1] : repeat;
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    tex.repeat.set(rx, ry);
  }
  tex.needsUpdate = true;
  return tex;
}

export function craftPbrMaterial({
  albedo = null,
  normal = null,
  roughness = null,
  roughnessValue = 0.92,
  metalness = 0.0,
  sheen = 0.88,
  sheenRoughness = 0.78,
  sheenColor = null,
  color = null,
  normalScale = 1.0,
  repeat = null,
  envMapIntensity = 0.35,
  ...rest
} = {}) {
  const map = configureMap(albedo, THREE.SRGBColorSpace, repeat);
  const normalMap = configureMap(normal, THREE.NoColorSpace, repeat);
  const roughnessMap = configureMap(roughness, THREE.NoColorSpace, repeat);

  const params = {
    map,
    normalMap,
    normalScale: new THREE.Vector2(normalScale, normalScale),
    roughnessMap,
    roughness: roughnessValue,
    metalness,
    sheen,
    sheenRoughness,
    envMapIntensity,
    ...rest,
  };

  if (color !== null && color !== undefined) params.color = color;
  if (sheenColor !== null && sheenColor !== undefined) params.sheenColor = sheenColor;

  return new THREE.MeshPhysicalMaterial(params);
}
