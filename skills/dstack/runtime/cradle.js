// One model, three framings. Replace the experiment here, then direct each shot in scenes/.
function cradleShot({ id, title, enterWith, count = 1, gap = false, yaw = 16 }) {
  const incoming = count === 2 ? 'two balls' : 'one ball';
  const exit = split => split ? 3 : 6;
  const describe = (split, state) => {
    if (state.beat === 0) return count === 1 ? 'Which ball will swing out?' : 'How many balls will swing out?';
    const end = exit(split);
    const receiver = count === 1 ? 'Ball ' + end + ' swings' : 'Balls ' + (end - 1) + ' and ' + end + ' swing';
    return receiver + (split ? ' out. The other bank stays still.' : ' out at the far end.');
  };

  return {
    id, title, enterWith, portal: false, transitionDur: 0.42,
    caption: 'Newton’s cradle',
    intervention: { label: 'Open a gap', initial: gap, describe },
    beats: [
      { dur: 0.85, hold: 0.35, note: 'Release ' + incoming + '. Which ball moves next?' },
      { dur: 1.6, hold: 1.2, note: 'Follow the contact through the row. Compare the outgoing swing with the release.' }
    ],
    hotspots: [
      { id: 'lift', label: 'Reset', title: 'Lift ' + incoming, beat: 0 },
      { id: 'release', label: 'Release', title: 'Release ' + incoming, beat: 1 }
    ],
    create({ THREE, setupPhysicalWorld, createSunLight, applyPBR, registerInteractive, playHotspot, clamp }) {
      const scene = new THREE.Scene();
      setupPhysicalWorld(scene, { preset: 'atelier', bg: 0xe8e4da, fogDensity: 0.018, envIntensity: 1.35, cyclorama: false });
      const camera = new THREE.PerspectiveCamera(34, 1, 0.1, 100);
      const sun = createSunLight({ position: [-5, 9, 4], intensity: 2.8, bounds: 6, mapSize: 1024 });
      scene.add(sun, sun.target, new THREE.HemisphereLight(0xfff9e9, 0x737682, 0.45));

      const finish = (color, roughness, metalness) => new THREE.MeshStandardMaterial({ color, roughness, metalness });
      const ink = finish(0x14262b, 0.34, 0.48);
      const brass = finish(0xc98a40, 0.26, 0.84);
      const steel = finish(0xa0b7bf, 0.15, 0.94);
      const enamel = finish(0xd22007, 0.19, 0.38);
      const stone = applyPBR(finish(0xfff7e1, 0.92, 0), 'limestone', { repeat: 4, normalScale: 0.18 });
      function part(parent, geometry, material, x, y, z) {
        const mesh = new THREE.Mesh(geometry, material);
        mesh.castShadow = mesh.receiveShadow = true;
        mesh.position.set(x, y, z);
        parent.add(mesh);
        return mesh;
      }
      const floor = part(scene, new THREE.PlaneGeometry(180, 180), stone, 0, 0, 0);
      floor.rotation.x = -Math.PI / 2;
      floor.castShadow = false;
      // A soft contact shadow keeps the plinth grounded under diffuse studio lighting.
      const shade = document.createElement('canvas');
      shade.width = 512;
      shade.height = 192;
      const ctx = shade.getContext('2d');
      ctx.filter = 'blur(11px)';
      ctx.fillStyle = '#27190c';
      ctx.fillRect(35, 30, 442, 132);
      const shadow = new THREE.MeshBasicMaterial({
        map: new THREE.CanvasTexture(shade), transparent: true, opacity: .42, depthWrite: false
      });
      const contact = part(scene, new THREE.PlaneGeometry(8.5, 3), shadow, .045, .008, -.035);
      contact.rotation.x = -Math.PI / 2;
      contact.castShadow = false;
      const { RoundedBoxGeometry } = window.THREE_ADDONS;
      part(scene, new RoundedBoxGeometry(7.36, 0.30, 2.02, 3, 0.105), ink, 0, 0.17, 0);
      part(scene, new RoundedBoxGeometry(7.12, 0.04, 1.78, 2, 0.018), brass, 0, 0.33, 0);
      part(scene, new RoundedBoxGeometry(7.06, 0.07, 1.72, 2, 0.025), ink, 0, 0.38, 0);

      const height = 3.48, length = 2.24, radius = 0.39, halfDepth = 0.68;
      const V = (x, y, z) => new THREE.Vector3(x, y, z);
      for (const z of [-halfDepth, halfDepth]) {
        const rail = new THREE.CurvePath();
        const a = V(-3.27, height - 0.28, z), b = V(-2.99, height, z);
        const c = V(2.99, height, z), d = V(3.27, height - 0.28, z);
        rail.add(new THREE.LineCurve3(V(a.x, 0.4, z), a));
        rail.add(new THREE.QuadraticBezierCurve3(a, V(a.x, height, z), b));
        rail.add(new THREE.LineCurve3(b, c));
        rail.add(new THREE.QuadraticBezierCurve3(c, V(d.x, height, z), d));
        rail.add(new THREE.LineCurve3(d, V(d.x, 0.4, z)));
        part(scene, new THREE.TubeGeometry(rail, 128, 0.046, 12), ink, 0, 0, 0);
        for (const x of [a.x, d.x]) part(scene, new THREE.CylinderGeometry(.088, .10, .14, 24), brass, x, .48, z);
      }

      // Rotate the entire suspension about its axle. The wire length never changes.
      const ball = new THREE.SphereGeometry(radius, 48, 32);
      const ferrule = new THREE.CylinderGeometry(.068, .068, .104, 20);
      const wire = new THREE.CylinderGeometry(.008, .008, Math.hypot(length, halfDepth), 8);
      const bobs = Array.from({ length: 6 }, (_, i) => {
        const pivot = new THREE.Group();
        scene.add(pivot);
        for (const z of [-halfDepth, halfDepth]) {
          part(pivot, ferrule, brass, 0, 0, z).rotation.z = Math.PI / 2;
          part(pivot, wire, ink, 0, -length / 2, z / 2).rotation.x = Math.atan2(z, length);
        }
        const sphere = part(pivot, ball, i < count ? enamel : steel, 0, -length, 0);
        if (i < count) registerInteractive(sphere, { id: 'source-' + i, onClick: () => playHotspot('release') });
        return pivot;
      });

      return {
        resize(w, h) {
          camera.aspect = w / Math.max(1, h);
          camera.updateProjectionMatrix();
          // Keep the entire swing inside the narrowest crop, including the open-gap case.
          const distance = Math.max(11.6, 5.3 / (camera.aspect * Math.tan(43 * Math.PI / 180)));
          const azimuth = yaw * Math.PI / 180;
          camera.position.set(distance * Math.sin(azimuth), 2.0 + distance * .19, distance * Math.cos(azimuth));
          camera.lookAt(0, 2.0, 0);
        },
        render(renderer, state) {
          // Two quarter swings with a short editorial hold on contact. No integrated state.
          const t = state.rawAt(1);
          const fall = clamp(t / .46, 0, 1);
          const rise = clamp((t - .54) / .46, 0, 1);
          const end = exit(state.intervention);
          bobs.forEach((pivot, i) => {
            const displacement = state.intervention ? (i < 3 ? -.71 : .71) : 0;
            pivot.position.set((i - 2.5) * 2 * radius + displacement, height, 0);
            const input = i < count ? -Math.cos(fall * Math.PI / 2) : 0;
            const output = i >= end - count && i < end ? Math.sin(rise * Math.PI / 2) : 0;
            pivot.rotation.z = .52 * (input + output);
          });
          renderer.render(scene, camera);
        }
      };
    }
  };
}
