/**
 * Atomic Block 03: Three.js 0.187.0 Studio Softboxes (RectAreaLight), Refractive Glass, and Crisp Line2 Callouts.
 *
 * Bundle offline via:
 *   python3 skills/dstack/scripts/dstack_cli.py bundle --addons rect-light,lines,env --out three-kit.js
 */

export function rigStudioLights(THREE, { RectAreaLightUniformsLib, RoomEnvironment }, renderer, scene) {
  RectAreaLightUniformsLib.init();

  const pmrem = new THREE.PMREMGenerator(renderer);
  const envTex = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environment = envTex;
  scene.environmentIntensity = 0.65;
  pmrem.dispose();

  const keySoftbox = new THREE.RectAreaLight(0xfff0dc, 4.6, 3.6, 4.8);
  keySoftbox.position.set(-2.8, 1.9, 3.4);
  keySoftbox.lookAt(0, 0, 0);
  scene.add(keySoftbox);

  const rimSoftbox = new THREE.RectAreaLight(0x9dc2f2, 3.2, 2.4, 5.0);
  rimSoftbox.position.set(3.2, 0.8, 1.4);
  rimSoftbox.lookAt(0, 0, 0);
  scene.add(rimSoftbox);

  const shadowKey = new THREE.DirectionalLight(0xfff4e6, 1.35);
  shadowKey.position.set(-2.4, 3.2, 4.2);
  shadowKey.castShadow = true;
  shadowKey.shadow.mapSize.set(1024, 1024);
  shadowKey.shadow.bias = -0.0005;
  scene.add(shadowKey);

  return { keySoftbox, rimSoftbox, shadowKey, envTex };
}

export function buildArchitecturalGlassPane(THREE, { width = 3.2, height = 4.2, thickness = 0.08 } = {}) {
  const geom = new THREE.BoxGeometry(width, height, thickness);
  const mat = new THREE.MeshPhysicalMaterial({
    color: 0xffffff,
    transmission: 0.92,
    ior: 1.52,
    thickness: 0.45,
    dispersion: 0.18,
    roughness: 0.08,
    metalness: 0.0,
    attenuationColor: new THREE.Color(0xdce8f2),
    attenuationDistance: 4.5,
  });
  const pane = new THREE.Mesh(geom, mat);
  pane.name = "architectural_glass_pane";
  return pane;
}

export function buildSwissCalloutLine(THREE, { Line2, LineGeometry, LineMaterial }, pointsXYZ, options = {}) {
  const { color = 0xe8dfd1, linewidth = 1.6, opacity = 0.82, viewport = [1280, 720] } = options;
  const geom = new LineGeometry();
  geom.setPositions(pointsXYZ);
  const mat = new LineMaterial({
    color,
    linewidth,
    transparent: opacity < 1,
    opacity,
    dashed: false,
  });
  mat.resolution.set(viewport[0], viewport[1]);
  const line = new Line2(geom, mat);
  line.computeLineDistances();
  return line;
}
