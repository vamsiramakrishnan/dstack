// Borrowable atomic block: tactile-atlas-stage.js
// Tilted 3D Three.js archival paper map stage (Sam Ellis / Johnny Harris × Archival Cinema):
// real NB3 aged topographic map texture + raking tungsten studio light + 3D brass pins +
// catenary red-thread arcs + physical contact shadows.
import * as THREE from "three";
import { Line2 } from "three/addons/lines/Line2.js";
import { LineGeometry } from "three/addons/lines/LineGeometry.js";
import { LineMaterial } from "three/addons/lines/LineMaterial.js";

export function createTactileAtlasStage({
  scene,
  mapTexture,
  bumpTexture = null,
  width = 16,
  height = 9.6,
}) {
  const root = new THREE.Group();
  scene.add(root);

  // Gently undulating paper terrain (subtle physical curl, never flat plastic).
  const geo = new THREE.PlaneGeometry(width, height, 64, 40);
  const pos = geo.attributes.position;
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i);
    const y = pos.getY(i);
    const curl = Math.sin(x * 0.42) * Math.cos(y * 0.55) * 0.055 + Math.sin((x + y) * 0.9) * 0.018;
    pos.setZ(i, curl);
  }
  geo.computeVertexNormals();

  mapTexture.colorSpace = THREE.SRGBColorSpace;
  mapTexture.anisotropy = 8;

  const mat = new THREE.MeshStandardMaterial({
    map: mapTexture,
    bumpMap: bumpTexture || mapTexture,
    bumpScale: 0.032,
    roughness: 0.88,
    metalness: 0.02,
  });
  const mapMesh = new THREE.Mesh(geo, mat);
  mapMesh.rotation.x = -Math.PI / 2;
  mapMesh.receiveShadow = true;
  root.add(mapMesh);

  // Raking warm drafting-table tungsten key + cool skylight fill.
  const key = new THREE.DirectionalLight(0xffe4bc, 2.35);
  key.position.set(-5.8, 7.2, 4.4);
  key.castShadow = true;
  key.shadow.mapSize.set(2048, 2048);
  key.shadow.radius = 4;
  key.shadow.bias = -0.0004;
  scene.add(key);

  const fill = new THREE.HemisphereLight(0xf6eedf, 0x3b2d1f, 0.72);
  scene.add(fill);

  const pinGroup = new THREE.Group();
  root.add(pinGroup);

  function addBrassPin(x, z, { color = 0xb83a2b, scale = 1.0 } = {}) {
    const g = new THREE.Group();
    const shaft = new THREE.Mesh(
      new THREE.CylinderGeometry(0.022, 0.008, 0.34, 14),
      new THREE.MeshStandardMaterial({ color: 0xc9a35a, metalness: 0.86, roughness: 0.24 }),
    );
    shaft.position.y = 0.17;
    shaft.castShadow = true;
    g.add(shaft);

    const head = new THREE.Mesh(
      new THREE.SphereGeometry(0.115, 20, 16),
      new THREE.MeshStandardMaterial({ color, roughness: 0.34, metalness: 0.14 }),
    );
    head.position.y = 0.37;
    head.castShadow = true;
    g.add(head);

    g.position.set(x, 0.02, z);
    g.scale.setScalar(scale);
    pinGroup.add(g);
    return g;
  }

  function addThreadArc(fromXZ, toXZ, { color = 0xb02e23, lift = 0.65, linewidth = 3.2, resolution = [1920, 1080] } = {}) {
    const pts = [];
    const steps = 42;
    for (let i = 0; i <= steps; i++) {
      const f = i / steps;
      const x = THREE.MathUtils.lerp(fromXZ[0], toXZ[0], f);
      const z = THREE.MathUtils.lerp(fromXZ[1], toXZ[1], f);
      const y = 0.08 + Math.sin(f * Math.PI) * lift;
      pts.push(x, y, z);
    }
    const lineGeo = new LineGeometry();
    lineGeo.setPositions(pts);
    const lineMat = new LineMaterial({
      color,
      linewidth,
      worldUnits: false,
      resolution: new THREE.Vector2(resolution[0], resolution[1]),
      transparent: true,
      opacity: 0.92,
    });
    const line = new Line2(lineGeo, lineMat);
    line.computeLineDistances();
    root.add(line);
    return { line, pts };
  }

  return { root, mapMesh, addBrassPin, addThreadArc, key, fill };
}
