import * as THREE from 'three';

const TAU = 2 * Math.PI;
const polar = (r, a) => new THREE.Vector2(r * Math.cos(a), r * Math.sin(a));

// Module 1, 20° pressure angle. Mirror one involute around each tooth's
// centreline. At the pitch circle each tooth covers just under half a pitch.
function profile(teeth) {
  const pitch = teeth / 2;
  const pressure = Math.PI / 9;
  const base = pitch * Math.cos(pressure);
  const root = pitch - 1.25;
  const tip = pitch + 1;
  const half = (Math.PI / 4 - 0.015) / pitch + Math.tan(pressure) - pressure;
  const flank = [[root, half + 0.16 / root], [root + 0.05, half + 0.04 / root]];
  for (let i = 0; i <= 7; i++) {
    const a = Math.acos(base / tip) * i / 7;
    flank.push([base / Math.cos(a), half - (Math.tan(a) - a)]);
  }
  const points = [];
  const mirror = [...flank].reverse();
  for (let i = 0; i < teeth; i++) {
    const centre = TAU * i / teeth;
    for (const [r, a] of flank) points.push(polar(r, centre - a));
    for (const [r, a] of mirror) points.push(polar(r, centre + a));
  }
  return new THREE.Shape(points);
}

function circle(radius, x = 0, y = 0) {
  const shape = new THREE.Shape();
  shape.absarc(x, y, radius, 0, TAU);
  return shape;
}

// A tooth and the index stripe both point along +X at zero rotation.
export function wheel(teeth, color) {
  const group = new THREE.Group();
  const pitch = teeth / 2;
  const rim = pitch - 2.75;
  const hub = 2 + pitch * 0.08;
  const enamel = new THREE.MeshStandardMaterial({color, metalness: 0.11, roughness: 0.42});
  const steel = new THREE.MeshStandardMaterial({color: 0xc8cace, metalness: 0.84, roughness: 0.31});
  const graphite = new THREE.MeshStandardMaterial({color: 0x232629, metalness: 0.53, roughness: 0.43});
  const ink = new THREE.MeshStandardMaterial({color: enamel.color.g > 0.5 ? 0x17232d : 0xfff8e7});
  function add(geometry, material, z = 0) {
    const mesh = new THREE.Mesh(geometry, material);
    mesh.position.z = z;
    mesh.castShadow = mesh.receiveShadow = true;
    group.add(mesh);
  }
  function plate(shape, back, front, bevel, material) {
    // Inset the bevel so the working flanks keep the exact pitch profile.
    const geometry = new THREE.ExtrudeGeometry(shape, {
      depth: front - back - 2 * bevel, curveSegments: 32,
      bevelThickness: bevel, bevelSize: bevel, bevelOffset: -bevel, bevelSegments: 2,
    });
    // Light falls off inside the bores. Bake the recess shading once so
    // changing the gear angle never needs an extra occlusion pass.
    const p = geometry.attributes.position;
    const tint = new Float32Array(3 * p.count);
    for (let i = 0; i < p.count; i++) {
      const height = (p.getZ(i) + bevel) / (front - back);
      tint.fill(0.27 + 0.73 * height, 3 * i, 3 * i + 3);
    }
    geometry.setAttribute('color', new THREE.BufferAttribute(tint, 3));
    const finish = material.clone();
    finish.vertexColors = true;
    add(geometry, finish, back + bevel);
  }
  function turn(material, points) {
    const section = points.map(([r, z]) => new THREE.Vector2(r, z));
    add(new THREE.LatheGeometry(section, 96).rotateX(Math.PI / 2), material);
  }

  const ring = profile(teeth);
  ring.holes.push(circle(rim));
  plate(ring, -1.3, 1.3, 0.11, enamel);

  // Recessed web with through holes. Offset the first hole by half a spoke
  // so the stripe sits on a solid bridge between the shaft and the rim.
  const web = circle(rim + 0.12);
  const holes = teeth === 36 ? 8 : 6;
  const orbit = (rim + hub) / 2;
  const radius = Math.min((rim - hub) * 0.365, orbit * Math.sin(Math.PI / holes) * 0.79);
  for (let i = 0; i < holes; i++) {
    const p = polar(orbit, TAU * (i + 0.5) / holes);
    web.holes.push(circle(radius, p.x, p.y));
  }
  plate(web, -1.05, 0.77, 0.13, enamel);

  // Raised boss, steel bearing races, recessed hex socket.
  turn(enamel, [[hub + 0.15, 0.77], [hub, 0.91], [hub, 1.37], [hub - 0.15, 1.52], [1.7, 1.52]]);
  turn(graphite, [[2.27, 1.5], [2.2, 1.63], [1.6, 1.63], [1.6, 1.85], [0, 1.85]]);
  turn(steel, [[2.11, 1.62], [2.11, 1.83], [2, 1.94], [1.92, 1.94],
    [1.88, 1.88], [1.84, 1.94], [1.67, 1.94], [1.62, 1.87], [1.62, 1.61]]);
  const cap = circle(1.41);
  cap.holes.push(new THREE.Path(Array.from({length: 6}, (_, i) => polar(0.78, i * TAU / 6))));
  plate(cap, 1.84, 2.5, 0.1, steel);

  const ticks = [];
  for (let i = 0; i < teeth; i++) {
    const a = TAU * i / teeth;
    const width = (i ? 0.07 : 0.32) / rim;
    const end = rim + (i === 0 ? 1.25 : i % 3 === 0 ? 0.93 : 0.54);
    ticks.push(new THREE.Shape([polar(rim + 0.17, a - width), polar(end, a - width),
      polar(end, a + width), polar(rim + 0.17, a + width)]));
  }
  add(new THREE.ShapeGeometry(ticks), ink, 1.31);
  add(new THREE.PlaneGeometry(rim - hub - 0.3, 0.64).translate(orbit, 0, 0.78), ink);
  return group;
}
