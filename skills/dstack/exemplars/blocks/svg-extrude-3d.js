/**
 * Atomic Block 01: Nano Banana 3 `svg-layer --extrude-ready` -> Three.js SVGLoader + ExtrudeGeometry.
 *
 * Borrow, mutate, and recombine in your Three.js scene. Bundle offline via:
 *   python3 skills/dstack/scripts/dstack_cli.py bundle --addons svg,controls,env --out three-kit.js
 */

export function buildExtrudedSvgGroup(THREE, SVGLoader, svgText, options = {}) {
  const {
    targetWidth = 2.6,
    baseDepth = 0.045,
    layerZStep = 0.055,
    bevelSize = 0.008,
    bevelThickness = 0.012,
    metalness = 0.72,
    roughness = 0.28,
    skipBackdrop = true,
  } = options;

  const loader = new SVGLoader();
  const parsed = loader.parse(svgText);
  const root = new THREE.Group();
  root.name = "nb3_svg_extruded";

  const layerIndex = new Map();
  let nextLayer = 0;

  // Estimate SVG canvas area so full-bleed background rects can be skipped optionally.
  const boundsAll = new THREE.Box2();
  const shapeEntries = [];
  for (const path of parsed.paths) {
    const style = path.userData?.style || {};
    const fill = style.fill;
    if (!fill || fill === "none" || style.fillOpacity === 0) continue;

    const shapes = path.toShapes(true);
    if (!shapes.length) continue;

    const groupEl = path.userData?.node?.closest?.("g[id]");
    const layerId = groupEl?.getAttribute("id") || `layer_${nextLayer}`;
    if (!layerIndex.has(layerId)) layerIndex.set(layerId, nextLayer++);

    for (const shape of shapes) {
      const pts = shape.getPoints(12);
      const box = new THREE.Box2().setFromPoints(pts);
      boundsAll.union(box);
      shapeEntries.push({ shape, box, color: path.color, style, layerId, order: layerIndex.get(layerId) });
    }
  }

  const totalSize = new THREE.Vector2();
  boundsAll.getSize(totalSize);
  const totalArea = Math.max(1, totalSize.x * totalSize.y);
  const center = new THREE.Vector2();
  boundsAll.getCenter(center);
  const scale = targetWidth / Math.max(1e-3, totalSize.x);

  const inner = new THREE.Group();
  for (const item of shapeEntries) {
    const sz = new THREE.Vector2();
    item.box.getSize(sz);
    const areaFrac = (sz.x * sz.y) / totalArea;
    if (skipBackdrop && areaFrac > 0.84) continue;

    const geom = new THREE.ExtrudeGeometry(item.shape, {
      depth: baseDepth / scale,
      bevelEnabled: true,
      bevelSegments: 3,
      steps: 1,
      bevelSize: bevelSize / scale,
      bevelThickness: bevelThickness / scale,
      curveSegments: 16,
    });
    geom.computeVertexNormals();

    const opacity = item.style.fillOpacity !== undefined ? parseFloat(item.style.fillOpacity) : 1.0;
    const mat = new THREE.MeshPhysicalMaterial({
      color: item.color.clone(),
      metalness,
      roughness,
      clearcoat: 0.35,
      clearcoatRoughness: 0.22,
      transparent: opacity < 0.99,
      opacity,
      side: THREE.DoubleSide,
    });

    const mesh = new THREE.Mesh(geom, mat);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    mesh.userData.svgLayer = item.layerId;
    mesh.position.z = (item.order * layerZStep) / scale;
    inner.add(mesh);
  }

  // Flip Y (SVG Y-down -> Three.js Y-up), center around origin, and scale cleanly.
  inner.scale.set(scale, -scale, scale);
  inner.position.set(-center.x * scale, center.y * scale, 0);
  root.add(inner);
  return root;
}
