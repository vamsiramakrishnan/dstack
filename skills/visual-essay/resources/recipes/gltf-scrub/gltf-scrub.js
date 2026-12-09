// Loads a glTF scene (for example a Blender export) and scrubs its animation clips by progress.
// Nothing plays on a clock: seek(k) sets every clip to k of its length, so a frame depends on progress alone.
import { AnimationMixer } from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

export async function gltfScrub(url) {
  const gltf = await new GLTFLoader().loadAsync(url);
  const mixer = new AnimationMixer(gltf.scene);
  const actions = gltf.animations.map((clip) => mixer.clipAction(clip).play());
  return {
    scene: gltf.scene,
    camera: gltf.cameras[0] || null,
    clips: gltf.animations.map((clip) => clip.name),
    // k runs from 0 to 1. Each clip stops just short of its end, so no clip wraps round to its start.
    seek(k) {
      const t = Math.min(Math.max(k, 0), 1);
      for (const action of actions) action.time = t * action.getClip().duration * 0.9999;
      mixer.update(0);
    },
  };
}
