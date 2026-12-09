// Writes the demo scene of the noir profile: a floor, a slab, a ball, a camera, and one clip that moves the ball and the camera.
// It stands in for a Blender export. Run: node test/make-demo-gltf.mjs
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const OUT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', 'resources', 'profiles', 'noir', 'scaffold', 'public', 'assets', 'scene.gltf');

// Makes every triangle wind counter-clockwise when seen from the side its normals point to.
function orient(m) {
  const p = (i) => m.positions.slice(i * 3, i * 3 + 3);
  for (let t = 0; t < m.indices.length; t += 3) {
    const [a, b, c] = [m.indices[t], m.indices[t + 1], m.indices[t + 2]];
    const [pa, pb, pc] = [p(a), p(b), p(c)];
    const u = pb.map((v, i) => v - pa[i]);
    const w = pc.map((v, i) => v - pa[i]);
    const n = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]];
    const want = m.normals.slice(a * 3, a * 3 + 3);
    if (n[0] * want[0] + n[1] * want[1] + n[2] * want[2] < 0) { m.indices[t + 1] = c; m.indices[t + 2] = b; }
  }
  return m;
}

function plane(size) {
  const h = size / 2;
  return orient({ positions: [-h, 0, -h, h, 0, -h, -h, 0, h, h, 0, h], normals: [0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0], indices: [0, 2, 1, 2, 3, 1] });
}

function box(w, h, d) {
  const m = { positions: [], normals: [], indices: [] };
  const half = [w / 2, h / 2, d / 2];
  for (let axis = 0; axis < 3; axis++) {
    for (const sign of [-1, 1]) {
      const [u, v] = [(axis + 1) % 3, (axis + 2) % 3];
      const base = m.positions.length / 3;
      for (const [su, sv] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) {
        const pos = [0, 0, 0];
        pos[axis] = sign * half[axis]; pos[u] = su * half[u]; pos[v] = sv * half[v];
        const nor = [0, 0, 0];
        nor[axis] = sign;
        m.positions.push(...pos);
        m.normals.push(...nor);
      }
      m.indices.push(base, base + 1, base + 2, base + 2, base + 1, base + 3);
    }
  }
  return orient(m);
}

function sphere(r, rings, segs) {
  const m = { positions: [], normals: [], indices: [] };
  for (let i = 0; i <= rings; i++) {
    for (let j = 0; j <= segs; j++) {
      const th = (i * Math.PI) / rings;
      const ph = (j * 2 * Math.PI) / segs;
      const n = [Math.sin(th) * Math.cos(ph), Math.cos(th), Math.sin(th) * Math.sin(ph)];
      m.normals.push(...n);
      m.positions.push(...n.map((v) => v * r));
    }
  }
  for (let i = 0; i < rings; i++) {
    for (let j = 0; j < segs; j++) {
      const a = i * (segs + 1) + j;
      const b = a + segs + 1;
      if (i > 0) m.indices.push(a, b, a + 1);
      if (i < rings - 1) m.indices.push(b, b + 1, a + 1);
    }
  }
  return orient(m);
}

const chunks = [];
const bufferViews = [];
const accessors = [];
let offset = 0;
function push(typed, target) {
  const bytes = Buffer.from(typed.buffer, typed.byteOffset, typed.byteLength);
  const pad = (4 - (bytes.length % 4)) % 4;
  chunks.push(bytes, Buffer.alloc(pad));
  bufferViews.push({ buffer: 0, byteOffset: offset, byteLength: bytes.length, ...(target ? { target } : {}) });
  offset += bytes.length + pad;
  return bufferViews.length - 1;
}
function accessor(view, componentType, count, type, extra = {}) {
  accessors.push({ bufferView: view, componentType, count, type, ...extra });
  return accessors.length - 1;
}
function mesh(m, material) {
  const pos = new Float32Array(m.positions);
  const min = [Infinity, Infinity, Infinity];
  const max = [-Infinity, -Infinity, -Infinity];
  for (let i = 0; i < pos.length; i += 3) for (let k = 0; k < 3; k++) { min[k] = Math.min(min[k], pos[i + k]); max[k] = Math.max(max[k], pos[i + k]); }
  const POSITION = accessor(push(pos, 34962), 5126, pos.length / 3, 'VEC3', { min, max });
  const NORMAL = accessor(push(new Float32Array(m.normals), 34962), 5126, m.normals.length / 3, 'VEC3');
  const indices = accessor(push(new Uint16Array(m.indices), 34963), 5123, m.indices.length, 'SCALAR');
  return { primitives: [{ attributes: { POSITION, NORMAL }, indices, material }] };
}

const meshes = [mesh(plane(24), 0), mesh(box(1, 3, 0.5), 1), mesh(sphere(0.6, 16, 24), 2)];
const times = accessor(push(new Float32Array([0, 4])), 5126, 2, 'SCALAR', { min: [0], max: [4] });
const ballPath = accessor(push(new Float32Array([-2.2, 0.6, 1.0, -0.4, 0.6, 1.0])), 5126, 2, 'VEC3');
const cameraPath = accessor(push(new Float32Array([0, 1.7, 9, 0.8, 1.5, 6.2])), 5126, 2, 'VEC3');
const pitch = (-6 * Math.PI) / 180 / 2;

const gltf = {
  asset: { version: '2.0', generator: 'visual-essay demo scene' },
  scene: 0,
  scenes: [{ name: 'set', nodes: [0, 1, 2, 3] }],
  nodes: [
    { name: 'floor', mesh: 0 },
    { name: 'slab', mesh: 1, translation: [1.2, 1.5, 0] },
    { name: 'ball', mesh: 2, translation: [-2.2, 0.6, 1.0] },
    { name: 'camera', camera: 0, translation: [0, 1.7, 9], rotation: [Math.sin(pitch), 0, 0, Math.cos(pitch)] },
  ],
  cameras: [{ type: 'perspective', perspective: { yfov: 0.6, znear: 0.1, zfar: 100 } }],
  materials: [
    { name: 'floor', pbrMetallicRoughness: { baseColorFactor: [0.5, 0.5, 0.5, 1], metallicFactor: 0, roughnessFactor: 0.95 } },
    { name: 'slab', pbrMetallicRoughness: { baseColorFactor: [0.8, 0.8, 0.8, 1], metallicFactor: 0, roughnessFactor: 0.6 } },
    { name: 'ball', pbrMetallicRoughness: { baseColorFactor: [0.9, 0.9, 0.9, 1], metallicFactor: 0, roughnessFactor: 0.35 } },
  ],
  meshes,
  animations: [{
    name: 'take',
    samplers: [{ input: times, output: ballPath, interpolation: 'LINEAR' }, { input: times, output: cameraPath, interpolation: 'LINEAR' }],
    channels: [{ sampler: 0, target: { node: 2, path: 'translation' } }, { sampler: 1, target: { node: 3, path: 'translation' } }],
  }],
  accessors,
  bufferViews,
  buffers: [{ byteLength: offset, uri: `data:application/octet-stream;base64,${Buffer.concat(chunks).toString('base64')}` }],
};

fs.mkdirSync(path.dirname(OUT), { recursive: true });
fs.writeFileSync(OUT, JSON.stringify(gltf));
console.log(`wrote ${OUT} (${fs.statSync(OUT).size} bytes, ${accessors.length} accessors)`);
