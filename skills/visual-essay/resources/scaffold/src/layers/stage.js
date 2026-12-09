// The three.js layer of the flat profile: unlit planes, one orthographic camera, painted shadows.
// It implements the layer interface: name, init, resize, render, stats.
import * as THREE from 'three';

export function stageLayer(canvas) {
  let renderer;
  let camera;
  let scene;
  let subject;
  let block;
  let idle;

  return {
    name: 'three',

    init({ tokens: T, timeline, unit }) {
      renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
      renderer.outputColorSpace = THREE.SRGBColorSpace;
      renderer.toneMapping = THREE.NoToneMapping;
      renderer.setPixelRatio(Math.min(window.devicePixelRatio, T.build.dpr.max));
      renderer.setClearColor(T.color.paper);

      // Stage space: x and y run from 0 to 1 across the frame, with y up.
      camera = new THREE.OrthographicCamera(0, 1, 1, 0, -1, 1);
      scene = new THREE.Scene();

      // Planes are added back to front, in the order of layout.order.
      let order = 0;
      const plane = (color, x, y, width, height) => {
        const material = new THREE.MeshBasicMaterial({ color, transparent: true, depthWrite: false, depthTest: false });
        const mesh = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), material);
        mesh.renderOrder = order++;
        mesh.scale.set(width, height, 1);
        mesh.position.set(x + width / 2, y + height / 2, 0);
        scene.add(mesh);
        return mesh;
      };

      const floorLine = 1 - T.layout.horizon;
      block = T.object.block;
      idle = T.idle;
      const wall = plane(T.color.field, 0, floorLine, 1, T.layout.horizon);
      plane(T.color.ground, 0, 0, 1, floorLine);
      const shadow = plane(T.shadow.tint, 0, floorLine - block.height / 8, block.width * 2, block.height / 8);
      shadow.material.opacity = T.shadow.opacity;
      subject = plane(T.color.accent, 0, floorLine, block.width, block.height);

      // S1: the block slides in along the floor line, from beyond the right edge to layout.subject.x.
      timeline.track(1 + block.width, [{ at: T.dur.short, duration: T.dur.long, ease: T.ease.reveal, to: T.layout.subject.x }], (x) => {
        subject.position.x = x;
        shadow.position.x = x + block.width;
      });
      // S2: the wall lifts away upward.
      const wallY = wall.position.y;
      timeline.track(wallY, [{ at: unit + T.dur.base, duration: T.dur.camera, ease: T.ease.camera, to: wallY + 1 }], (y) => { wall.position.y = y; });
    },

    resize(width, height) {
      renderer.setSize(width, height, false);
    },

    render({ now }) {
      if (now !== null) {
        // Idle motion is the only motion on wall-clock time.
        const breathe = 1 + (idle.breathe.scale - 1) * (0.5 + 0.5 * Math.sin(now / 1000));
        subject.scale.set(block.width * breathe, block.height * breathe, 1);
      }
      renderer.render(scene, camera);
    },

    stats() {
      return { draw_calls: renderer.info.render.calls, triangles: renderer.info.render.triangles };
    },
  };
}
