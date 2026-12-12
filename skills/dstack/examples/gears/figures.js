import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { wheel } from './wheel.js';

const input = 18, output = 36;
let middle = 24;
const rad = THREE.MathUtils.degToRad;
let degrees = 0;
let kit;

// The same angle drives every mesh and every readout, including after a seek.
function controls(invalidate, signal) {
  const sliders = document.querySelectorAll('input');
  const buttons = document.querySelectorAll('button');
  const selector = document.querySelector('select');
  selector.value = String(middle);
  selector.disabled = false;
  selector.addEventListener('change', () => {
    middle = Number(selector.value);
    document.querySelector('.initial').textContent = middle;
    document.querySelector('[data-poster-idler]').textContent = middle + ' ↺';
    document.querySelector('[data-equation]').textContent =
      `(−${input} / ${middle}) × (−${middle} / ${output}) = ½`;
    invalidate();
  }, { signal });
  let animation;
  function seek(value) {
    degrees = Math.max(0, Math.min(360, Math.round(value)));
    for (const slider of sliders) {
      slider.value = degrees;
      slider.style.setProperty('--progress', degrees / 3.6 + '%');
    }
    for (const label of document.querySelectorAll('[data-in]')) label.value = degrees + '°';
    for (const label of document.querySelectorAll('[data-out]')) label.value = degrees * input / output + '°';
    invalidate();
  }
  function stop() {
    cancelAnimationFrame(animation);
    animation = null;
    for (const button of buttons) button.querySelector('span').textContent = degrees === 360 ? 'Reset' : 'One turn';
  }
  function play() {
    if (animation) return stop();
    if (degrees === 360 || matchMedia('(prefers-reduced-motion: reduce)').matches) {
      seek(degrees === 360 ? 0 : 360);
      return stop();
    }
    const start = performance.now() - degrees / 0.1;
    const advance = time => {
      seek((time - start) * 0.1);
      if (degrees < 360) animation = requestAnimationFrame(advance);
      else stop();
    };
    animation = requestAnimationFrame(advance);
    for (const button of buttons) button.querySelector('span').textContent = 'Pause';
  }
  for (const slider of sliders) {
    slider.disabled = false;
    slider.addEventListener('input', () => { seek(slider.valueAsNumber); stop(); }, { signal });
  }
  for (const button of buttons) {
    button.disabled = false;
    button.addEventListener('click', play, { signal });
  }
  for (const host of document.querySelectorAll('[data-portal]')) {
    let origin;
    host.addEventListener('pointerdown', event => {
      if (!event.isPrimary || event.button !== 0) return;
      stop();
      host.setPointerCapture(event.pointerId);
      origin = { x: event.clientX, degrees, width: host.clientWidth };
    }, { signal });
    host.addEventListener('pointermove', event => {
      if (!origin || !host.hasPointerCapture(event.pointerId)) return;
      seek(origin.degrees + 540 * (event.clientX - origin.x) / origin.width);
      stop();
    }, { signal });
    host.addEventListener('lostpointercapture', () => { origin = null; }, { signal });
  }
  document.documentElement.toggleAttribute('data-running', true);
  signal.addEventListener('abort', () => {
    stop();
    selector.disabled = true;
    document.documentElement.removeAttribute('data-running');
  });
}

function tools(renderer, signal) {
  let light;
  // Context restoration rebuilds GPU resources but loses the rendered light map.
  function relight() {
    light?.dispose();
    renderer.shadowMap.enabled = true;
    const room = new RoomEnvironment();
    const pmrem = new THREE.PMREMGenerator(renderer);
    light = pmrem.fromScene(room, 0.04);
    room.dispose();
    pmrem.dispose();
  }
  relight();
  renderer.domElement.addEventListener('webglcontextrestored', relight, { signal });
  const wheels = new Map();
  signal.addEventListener('abort', () => {
    light.dispose();
    kit = null;
    for (const part of wheels.values()) {
      part.traverse(mesh => {
        mesh.geometry?.dispose();
        mesh.material?.dispose();
      });
    }
  });
  return {
    get environment() { return light.texture; },
    part(teeth, color) {
      const key = `${teeth}-${color}`;
      if (!wheels.has(key)) wheels.set(key, wheel(teeth, color));
      return wheels.get(key).clone();
    },
  };
}

export default function create({ id, renderer, invalidate, signal }) {
  if (!kit) {
    kit = tools(renderer, signal);
    controls(invalidate, signal);
  }
  const hero = id === 'pair';
  const idler = id === 'idler';
  const scene = new THREE.Scene();
  const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 1, 240);
  scene.environmentIntensity = 0.33;
  scene.environmentRotation.x = 1.1;
  const key = new THREE.DirectionalLight(0xfff9f0, 2.3);
  key.position.set(-38, 52, 65);
  key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024);
  key.shadow.normalBias = 0.06;
  key.shadow.radius = 4;
  Object.assign(key.shadow.camera, { left: -46, right: 46, top: 46, bottom: -46, near: 1, far: 170 });
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(180, 180), new THREE.ShadowMaterial({ opacity: 0.27 }));
  ground.receiveShadow = true;
  ground.position.z = -2.1;
  const train = new THREE.Group();
  scene.add(train, key, ground);

  const driver = kit.part(input, 0xef4320);
  const driven = kit.part(output, 0xeee8d7);
  let idle, idlerSize;
  // Pitch radii are N/2. Rotating the entire pair preserves contact.
  train.add(driver, driven);
  train.rotation.z = hero ? rad(24) : 0;
  if (hero) train.position.set(-0.3, -1.6, 0);

  return {
    scene, camera,
    frame({ width, height, progress }) {
      scene.environment = kit.environment;
      const aspect = width / height;
      const half = Math.max(hero ? 24.5 : 22, (hero ? 30.5 : 35 + middle / 2) / aspect);
      if (idler && idlerSize !== middle) {
        if (idle) train.remove(idle);
        idle = kit.part(middle, 0x383e40);
        idle.position.x = (input - output) / 2;
        train.add(idle);
        idlerSize = middle;
      }
      driver.position.x = -(output + (idler ? middle : 0)) / 2;
      driven.position.x = (input + (idler ? middle : 0)) / 2;
      Object.assign(camera, { left: -half * aspect, right: half * aspect, top: half, bottom: -half });
      camera.position.set(hero ? 14 : 0, hero ? -36 - (progress - 0.5) * 64 : -11, 100);
      camera.lookAt(0, 0, 0);
      camera.updateProjectionMatrix();

      // Teeth start half a pitch apart at each mesh. Only the number of
      // contacts controls the sign. Align index marks by whole tooth pitches.
      const a = rad(85 - degrees) - train.rotation.z;
      driver.rotation.z = a;
      if (idle) {
        idle.rotation.z = (Math.PI - a * input) / middle;
        driven.rotation.z = (a * input + 10 * Math.PI) / output;
      } else {
        driven.rotation.z = (27 * Math.PI - a * input) / output;
      }
    },
    dispose() {
      key.shadow.dispose();
      ground.geometry.dispose();
      ground.material.dispose();
    },
  };
}
