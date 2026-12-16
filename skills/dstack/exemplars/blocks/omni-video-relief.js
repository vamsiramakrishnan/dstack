/**
 * Atomic Block 02: Gemini Omni 1.2 Flash `--seamless-loop` VideoTexture on NB3 Depth + Normal Relief.
 *
 * Maps a live Omni 1080p loop (or static NB3 plate fallback under reduced motion / paused) onto
 * a Nano Banana 3 `perceive --mode depth` displacement mesh with `perceive --mode normals` studio relighting.
 */

export function buildOmniVideoRelief(THREE, assets, options = {}) {
  const {
    width = 3.0,
    height = 4.0,
    segmentsX = 96,
    segmentsY = 128,
    displacementScale = 0.32,
    normalScale = 1.15,
    roughness = 0.52,
    metalness = 0.08,
  } = options;

  const loader = new THREE.TextureLoader();
  const stillTex = loader.load(assets.stillUrl);
  stillTex.colorSpace = THREE.SRGBColorSpace;
  stillTex.anisotropy = 4;

  const depthTex = assets.depthUrl ? loader.load(assets.depthUrl) : null;
  const normalTex = assets.normalUrl ? loader.load(assets.normalUrl) : null;

  let videoEl = null;
  let videoTex = null;
  if (assets.videoUrl) {
    videoEl = document.createElement("video");
    videoEl.src = assets.videoUrl;
    videoEl.loop = true;
    videoEl.muted = true;
    videoEl.playsInline = true;
    videoEl.crossOrigin = "anonymous";
    videoEl.preload = "auto";

    videoTex = new THREE.VideoTexture(videoEl);
    videoTex.colorSpace = THREE.SRGBColorSpace;
    videoTex.minFilter = THREE.LinearFilter;
    videoTex.magFilter = THREE.LinearFilter;
    videoTex.generateMipmaps = false;
  }

  const geometry = new THREE.PlaneGeometry(width, height, segmentsX, segmentsY);
  const material = new THREE.MeshPhysicalMaterial({
    map: stillTex,
    displacementMap: depthTex,
    displacementScale,
    displacementBias: -displacementScale * 0.45,
    normalMap: normalTex,
    normalScale: new THREE.Vector2(normalScale, normalScale),
    roughness,
    metalness,
    clearcoat: 0.14,
    clearcoatRoughness: 0.38,
  });

  const mesh = new THREE.Mesh(geometry, material);
  mesh.name = "omni_living_relief";
  mesh.castShadow = true;
  mesh.receiveShadow = true;

  const activateVideo = async () => {
    if (!videoEl || !videoTex) return false;
    try {
      await videoEl.play();
      material.map = videoTex;
      material.needsUpdate = true;
      return true;
    } catch {
      return false;
    }
  };

  const pauseVideo = () => {
    if (videoEl) videoEl.pause();
  };

  const useStill = () => {
    pauseVideo();
    material.map = stillTex;
    material.needsUpdate = true;
  };

  return { mesh, material, videoEl, videoTex, stillTex, activateVideo, pauseVideo, useStill };
}
