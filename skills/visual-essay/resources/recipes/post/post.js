// A small post chain for WebGLRenderer: the scene renders to a target, then full-frame passes run in order.
//
// Contract between passes:
//   the first pass reads linear scene colour and returns display-referred colour;
//   every later pass reads and returns display-referred colour;
//   the last pass draws to the screen.
// Every pass material has the uniforms tInput (the previous result) and uResolution (drawing-buffer size in px).
import { Color, HalfFloatType, Mesh, OrthographicCamera, PlaneGeometry, Scene, ShaderMaterial, SRGBColorSpace, Vector2, Vector3, WebGLRenderTarget } from 'three';

const VERTEX = 'varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }';

export function pass(fragmentShader, uniforms = {}) {
  return new ShaderMaterial({
    vertexShader: VERTEX,
    fragmentShader,
    uniforms: { tInput: { value: null }, uResolution: { value: new Vector2(1, 1) }, ...uniforms },
    depthTest: false,
    depthWrite: false,
  });
}

// A token colour as display-referred numbers, for passes that write display-referred colour.
export function displayColour(value) {
  const out = { r: 0, g: 0, b: 0 };
  new Color(value).getRGB(out, SRGBColorSpace);
  return new Vector3(out.r, out.g, out.b);
}

export function createPost(renderer, { samples = 4 } = {}) {
  const quad = new Mesh(new PlaneGeometry(2, 2));
  quad.frustumCulled = false;
  const camera = new OrthographicCamera(-1, 1, 1, -1, 0, 1);
  const screen = new Scene();
  screen.add(quad);
  const sceneTarget = new WebGLRenderTarget(1, 1, { type: HalfFloatType, samples });
  const swap = [new WebGLRenderTarget(1, 1, { depthBuffer: false }), new WebGLRenderTarget(1, 1, { depthBuffer: false })];
  const passes = [];
  const size = new Vector2();

  return {
    add(material) {
      passes.push(material);
      return this;
    },
    resize() {
      renderer.getDrawingBufferSize(size);
      sceneTarget.setSize(size.x, size.y);
      for (const target of swap) target.setSize(size.x, size.y);
      for (const material of passes) material.uniforms.uResolution.value.copy(size);
    },
    render(scene, sceneCamera) {
      renderer.setRenderTarget(sceneTarget);
      renderer.render(scene, sceneCamera);
      let input = sceneTarget.texture;
      for (let i = 0; i < passes.length; i++) {
        passes[i].uniforms.tInput.value = input;
        quad.material = passes[i];
        renderer.setRenderTarget(i === passes.length - 1 ? null : swap[i % 2]);
        renderer.render(screen, camera);
        input = swap[i % 2].texture;
      }
      renderer.setRenderTarget(null);
    },
    dispose() {
      sceneTarget.dispose();
      for (const target of swap) target.dispose();
      for (const material of passes) material.dispose();
      quad.geometry.dispose();
    },
  };
}
