// The three.js layer of the noir profile: a glTF scene under one hard light, graded to monochrome and drawn as glyphs.
// It implements the layer interface (name, init, resize, render, stats) and uses six recipes.
import * as THREE from 'three';
import { gltfScrub } from '../recipes/gltf-scrub.js';
import { createPost } from '../recipes/post.js';
import { monoGrade } from '../recipes/mono-grade.js';
import { asciiPass } from '../recipes/ascii-pass.js';
import { instancedField } from '../recipes/instanced-field.js';
import { clipReveal } from '../recipes/clip-reveal.js';

// A repeatable number between 0 and 1 for each instance. No Math.random, so a frame depends on progress alone.
const hash = (n) => {
  const s = Math.sin(n * 127.1) * 43758.5453;
  return s - Math.floor(s);
};

export function sceneLayer(canvas) {
  let renderer;
  let world;
  let post;
  let grade;
  let rain;
  let T;
  const state = { clip: 0 };

  return {
    name: 'three',

    async init({ tokens, timeline, unit, scenes }) {
      T = tokens;
      renderer = new THREE.WebGLRenderer({ canvas, antialias: false });
      renderer.outputColorSpace = THREE.SRGBColorSpace;
      renderer.toneMapping = THREE.NoToneMapping;
      renderer.setPixelRatio(Math.min(window.devicePixelRatio, T.build.dpr.max));
      renderer.shadowMap.enabled = true;
      renderer.info.autoReset = false;

      // The set, its camera and its clips come from one glTF file, as Blender exports it.
      world = await gltfScrub(T.object.scene.url);
      world.scene.background = new THREE.Color(T.color.ink);
      world.scene.traverse((object) => {
        if (object.isMesh) { object.castShadow = true; object.receiveShadow = true; }
      });

      // One key light, a spot whose cone leaves the rest of the set dark, and one low fill.
      const k = T.light.key;
      const key = new THREE.SpotLight(T.color.paper, k.intensity, 0, k.angle, k.penumbra, 0);
      key.position.set(k.x, k.y, k.z);
      key.target.position.set(k.aim.x, k.aim.y, k.aim.z);
      key.castShadow = true;
      key.shadow.mapSize.set(k.shadow, k.shadow);
      key.shadow.bias = k.bias;
      world.scene.add(key, key.target, new THREE.AmbientLight(T.color.paper, T.light.fill.intensity));

      // S1: the slab rises through the floor. The clip plane hides the part that is still below it.
      const slab = world.scene.getObjectByName('slab');
      clipReveal(renderer, slab.material, { height: 0 });
      const rest = slab.position.y;
      timeline.track(rest - T.object.slab.height, [{ at: T.dur.short, duration: T.dur.camera, ease: T.ease.reveal, to: rest }], (y) => { slab.position.y = y; });

      // The clip authored in Blender runs across the whole essay.
      timeline.track(0, [{ at: 0, duration: scenes.length * unit, ease: T.ease.scrub, to: 1 }], (k) => { state.clip = k; });

      // Rain: every streak is one instance of one quad, so the field costs one draw call.
      const r = T.object.rain;
      rain = instancedField({ columns: r.columns, rows: r.rows, width: r.width, height: r.length, color: T.color.paper });
      world.scene.add(rain.mesh);

      // Post: the grade first, then the glyphs.
      post = createPost(renderer);
      grade = monoGrade({ contrast: T.surface.grade.contrast, pivot: T.surface.grade.pivot, grain: T.surface.grain.opacity });
      post.add(grade.material);
      post.add(asciiPass({
        cell: parseFloat(T.surface.ascii.cell),
        ramp: T.surface.ascii.ramp,
        font: T.type.label.family,
        ink: T.color.ink,
        paper: T.color.paper,
        mix: T.surface.ascii.mix,
        pixelRatio: renderer.getPixelRatio(),
      }).material);
    },

    resize(width, height) {
      renderer.setSize(width, height, false);
      if (world.camera) {
        world.camera.aspect = width / height;
        world.camera.updateProjectionMatrix();
      }
      post.resize();
    },

    render({ p, now }) {
      world.seek(state.clip);
      const r = T.object.rain;
      rain.update((object, u, v, index) => {
        // Each streak falls at its own speed and wraps from the floor back to the top.
        const fall = (hash(index) + p * r.falls * (0.6 + 0.8 * hash(index + 0.5))) % 1;
        object.position.set((u - 0.5) * r.spread + (hash(index * 3.1) - 0.5) * 0.4, (1 - fall) * r.top, (hash(index * 7.3) - 0.5) * r.depth);
      });
      // Grain shifts in steps on wall-clock time. It holds still for a still.
      grade.setSeed(now === null ? 0 : Math.floor(now / ((T.idle.grain.period * 1000) / T.idle.grain.steps)));
      renderer.info.reset();
      post.render(world.scene, world.camera);
    },

    stats() {
      return { draw_calls: renderer.info.render.calls, triangles: renderer.info.render.triangles };
    },
  };
}
