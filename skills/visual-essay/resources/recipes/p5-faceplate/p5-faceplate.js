// Recipe: p5-faceplate (4A Diegetic p5.js CanvasTexture mounted on a 3D mesh with out-of-band color-key support)
// Synchronous pre-allocated 512x320 opaque canvas prevents blank initial frames on p5@1.11.3 async setup().
import * as THREE from 'three';

export function p5Faceplate({
  width = 512,
  height = 320,
  bgColor = '#f4efe8',
  zOffset = 0.018,
  colorSpace = 'srgb',
  draw,
}) {
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext('2d', { alpha: false });
  ctx.fillStyle = bgColor;
  ctx.fillRect(0, 0, width, height);

  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = colorSpace === 'none' ? THREE.NoColorSpace : THREE.SRGBColorSpace;
  texture.minFilter = THREE.LinearFilter;
  texture.magFilter = THREE.LinearFilter;
  texture.generateMipmaps = false;

  const material = new THREE.MeshBasicMaterial({
    map: texture,
    toneMapped: false,
  });

  let lastKey = '';
  function update(state, isPrimary = true) {
    // Under software WebGL (SwiftShader), redraw only the primary active faceplate to stay well below OOM budgets.
    if (!isPrimary) return false;
    const key = typeof state === 'string' ? state : JSON.stringify(state);
    if (key === lastKey) return false;
    lastKey = key;
    ctx.fillStyle = bgColor;
    ctx.fillRect(0, 0, width, height);
    if (typeof draw === 'function') draw(ctx, width, height, state);
    texture.needsUpdate = true;
    return true;
  }

  function mount(mesh) {
    mesh.material = material;
    mesh.position.z += zOffset;
    return mesh;
  }

  function dispose() {
    texture.dispose();
    material.dispose();
  }

  return { canvas, ctx, texture, material, update, mount, dispose };
}
