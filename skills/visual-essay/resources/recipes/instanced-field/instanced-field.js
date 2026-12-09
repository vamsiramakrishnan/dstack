// A grid of quads drawn in one call. Use it for rain, dust, glyph tiles or any crowd of like shapes.
// update(place) calls place(object, u, v, index) for every instance; set the object's position, rotation and scale.
import { InstancedMesh, MeshBasicMaterial, Object3D, PlaneGeometry } from 'three';

export function instancedField({ columns, rows, width, height, color, material = null }) {
  const count = columns * rows;
  const mesh = new InstancedMesh(new PlaneGeometry(width, height), material || new MeshBasicMaterial({ color }), count);
  mesh.frustumCulled = false;
  const object = new Object3D();
  return {
    mesh,
    count,
    update(place) {
      let index = 0;
      for (let r = 0; r < rows; r++) {
        for (let c = 0; c < columns; c++) {
          object.position.set(0, 0, 0);
          object.rotation.set(0, 0, 0);
          object.scale.set(1, 1, 1);
          place(object, columns > 1 ? c / (columns - 1) : 0, rows > 1 ? r / (rows - 1) : 0, index);
          object.updateMatrix();
          mesh.setMatrixAt(index, object.matrix);
          index += 1;
        }
      }
      mesh.instanceMatrix.needsUpdate = true;
    },
  };
}
