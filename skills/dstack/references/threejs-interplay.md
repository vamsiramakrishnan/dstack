# Three.js 0.187.0 Interplay Playbook

`skills/dstack/runtime` ships locked `three@0.187.0`, `esbuild@0.28.2`, and `portalgl@0.2.1` offline. Use `dstack_cli.py bundle` to build zero-CDN scripts importing any built-in Three.js add-on.

## 1. One-Command Offline Bundling

Bundle a custom modular ES entry file (resolves local `./blocks/*.js` + `three` + `three/addons/*`):
```bash
python3 scripts/dstack_cli.py bundle <project>/scene.js --out <project>/dist/scene.bundle.js
```

Or generate a reusable `window.DSTACK_THREE` add-on kit for rapid single-file prototypes:
```bash
python3 scripts/dstack_cli.py bundle \
  --addons svg,lines,rect-light,controls,env,reflector,post,lut \
  --out <project>/three-kit.js
```

Available `--addons` groups:
- `svg`: `SVGLoader`
- `lines`: `Line2`, `LineGeometry`, `LineMaterial`
- `rect-light`: `RectAreaLightUniformsLib`, `RectAreaLightHelper`
- `controls`: `OrbitControls`
- `env`: `RoomEnvironment`, `LightProbeGenerator`, `GroundedSkybox`
- `reflector`: `Reflector`
- `water`: `Water2`
- `post`: `EffectComposer`, `RenderPass`, `ShaderPass`, `UnrealBloomPass`, `OutputPass`, `FilmPass`, `HalftonePass`
- `lut`: `LUTCubeLoader`, `LUTPass`
- `geometries`: `RoundedBoxGeometry`
- `all`: every group above in one offline bundle

## 2. Four High-Leverage Interplays

1. **NB3 `svg-layer --extrude-ready` -> `SVGLoader` + `ExtrudeGeometry`:**
   Parse the generated SVG with `SVGLoader`, step each `<g id="...">` along Z, extrude beveled contours (`bevelEnabled: true`), and assign brushed metal or transmissive `MeshPhysicalMaterial` with real shadow casting. See [svg-extrude-3d.js](../exemplars/blocks/svg-extrude-3d.js).
2. **Gemini Omni `1080p` `--seamless-loop` -> `THREE.VideoTexture` on NB3 Relief:**
   Feed the Omni seamless loop into `THREE.VideoTexture` on a `PlaneGeometry(w, h, 96, 128)` displaced by NB3 `perceive --mode depth` and relit in real time by NB3 `perceive --mode normals`. See [omni-video-relief.js](../exemplars/blocks/omni-video-relief.js).
3. **Studio Softboxes + Glass + Crisp Hairlines:**
   Call `RectAreaLightUniformsLib.init()` for gallery-grade key/rim softboxes, `RoomEnvironment` PMREM for physically coherent metallic reflections, `MeshPhysicalMaterial` (`transmission`, `ior`, `thickness`, `dispersion`) for refractive architectural glass, and `Line2` for crisp variable-width Swiss callout leaders. See [studio-rect-lights-and-lines.js](../exemplars/blocks/studio-rect-lights-and-lines.js).
4. **Decomposed Planes + GLSL Optics:**
   Combine NB3 `decompose` RGBA foregrounds with custom GLSL [reeded-glass-pom.glsl.js](../exemplars/blocks/reeded-glass-pom.glsl.js) or [caustics-and-fresnel.glsl.js](../exemplars/blocks/caustics-and-fresnel.glsl.js).
5. **Depth-Ordered Advancing Mattes, Audio-Flex & Kinetic Continuity:**
   Drive linear-light transitions from NB3 `perceive --mode depth`/`normals` with [depth-front-and-spill.glsl.js](../exemplars/blocks/depth-front-and-spill.glsl.js), bind deterministic `dstack_cli.py audio-flex` curves and cut-safe subframe `shutterTimes` with [audio-flex-driver.js](../exemplars/blocks/audio-flex-driver.js), and enforce stationary anchor words + 3D projected label clearance (`quadGap2D`) via [kinetic-type-continuity.js](../exemplars/blocks/kinetic-type-continuity.js).

## 3. WebGL Craft & Headless Performance Rules
- Use `THREE.ACESFilmicToneMapping` (or `AgXToneMapping`) with `SRGBColorSpace` on color/video textures; leave depth and normal maps in linear space.
- Provide a visible **Pause / Play** button and honor `prefers-reduced-motion: reduce`.
- **On-demand rendering when paused & settled:** stop calling `renderer.render()` once damping velocity settles while paused so headless Playwright SwiftShader screenshots complete in milliseconds.
- Expose `window.__DSTACK_READY__ = true` once the initial frame and textures have rendered so `dom-audit` and `cinema-qa` capture deterministically.
