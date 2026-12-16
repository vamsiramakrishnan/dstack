/**
 * Atomic Block 04: Reeded Architectural Glass + Depth Parallax Occlusion Mapping (POM) GLSL Block.
 *
 * Pair with a Nano Banana 3 hero plate (`uAlbedo`), `perceive --mode depth` (`uDepth`),
 * and `perceive --mode normals` (`uNormal`).
 */

export const REEDED_POM_VERTEX = /* glsl */ `
  uniform sampler2D uDepth;
  uniform float uRelief;
  varying vec2 vUv;
  varying float vDepth;
  void main() {
    vUv = uv;
    float d = texture2D(uDepth, uv).r;
    vDepth = d;
    vec3 displaced = position + normal * (d - 0.5) * uRelief;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(displaced, 1.0);
  }
`;

export const REEDED_POM_FRAGMENT = /* glsl */ `
  uniform sampler2D uAlbedo;
  uniform sampler2D uDepth;
  uniform sampler2D uNormal;
  uniform vec2 uPointer;
  uniform float uTime;
  uniform float uReeds;       // e.g. 28.0 flutes across X
  uniform float uRefraction;  // e.g. 0.018
  uniform float uGrain;       // e.g. 0.032
  varying vec2 vUv;

  float hash12(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
  }

  void main() {
    // 1. Depth-weighted parallax offset
    float d = texture2D(uDepth, vUv).r;
    vec2 uv = vUv + uPointer * (d - 0.5) * 0.035;

    // 2. Vertical fluted architectural glass lens distortion + subtle chromatic dispersion
    float phase = uv.x * uReeds * 6.2831853;
    float slope = sin(phase);
    vec2 refractUv = clamp(uv + vec2(slope * uRefraction, 0.0), 0.002, 0.998);
    float r = texture2D(uAlbedo, clamp(refractUv + vec2(0.0022 * slope, 0.0), 0.002, 0.998)).r;
    float g = texture2D(uAlbedo, refractUv).g;
    float b = texture2D(uAlbedo, clamp(refractUv - vec2(0.0022 * slope, 0.0), 0.002, 0.998)).b;
    vec3 col = vec3(r, g, b);

    // 3. NB3 normal-map studio relighting + flute specular ridge
    vec3 n = normalize(texture2D(uNormal, refractUv).rgb * 2.0 - 1.0);
    vec3 lightDir = normalize(vec3(-0.35 + uPointer.x * 0.65, 0.45 - uPointer.y * 0.5, 0.85));
    float ndl = max(dot(n, lightDir), 0.0);
    col *= mix(0.84, 1.16, ndl);
    col += pow(max(cos(phase), 0.0), 18.0) * 0.085;

    // 4. Photochemical corner vignette + fine silver-halide grain
    float vig = smoothstep(0.95, 0.25, length(vUv - 0.5));
    col *= mix(0.76, 1.0, vig);
    col += (hash12(gl_FragCoord.xy + fract(uTime) * 19.0) - 0.5) * uGrain;
    gl_FragColor = vec4(col, 1.0);
  }
`;
