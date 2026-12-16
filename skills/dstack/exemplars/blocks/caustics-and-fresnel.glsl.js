/**
 * Atomic Block 05: Normal-Wrapped Voronoi Water Caustics & 24k Kintsugi Fresnel Seam Ignition (GLSL).
 *
 * Drop either function directly into any fragment shader that already samples NB3 `uNormal` and `uDepth`.
 */

export const CAUSTICS_AND_FRESNEL_GLSL = /* glsl */ `
  vec2 hash22(vec2 p) {
    p = vec2(dot(p, vec2(127.1, 311.7)), dot(p, vec2(269.5, 183.3)));
    return fract(sin(p) * 43758.5453);
  }

  // Animated Voronoi caustics projected across true 3D surface normals (N.xy).
  float normalWrappedCaustics(vec2 uv, vec3 surfaceNormal, float time) {
    vec2 p = (uv + surfaceNormal.xy * 0.14) * 7.5;
    vec2 n = floor(p);
    vec2 f = fract(p);
    float md = 8.0;
    for (int j = -1; j <= 1; j++) {
      for (int i = -1; i <= 1; i++) {
        vec2 g = vec2(float(i), float(j));
        vec2 o = hash22(n + g);
        o = 0.5 + 0.42 * sin(time * 0.9 + 6.2831 * o);
        float d = length(g + o - f);
        md = min(md, d);
      }
    }
    return pow(clamp(md, 0.0, 1.0), 3.6);
  }

  // Metallic 24k gold rim ignition keyed to warm-chroma seams and grazing view angles.
  vec3 kintsugiFresnelIgnition(vec3 albedo, vec3 surfaceNormal, vec3 viewDir, vec3 lightDir) {
    float goldMask = smoothstep(0.18, 0.42, (albedo.r + albedo.g * 0.65) * 0.5 - albedo.b);
    float fresnel = pow(1.0 - max(dot(normalize(surfaceNormal), normalize(viewDir)), 0.0), 3.2);
    vec3 halfVec = normalize(normalize(lightDir) + normalize(viewDir));
    float spec = pow(max(dot(normalize(surfaceNormal), halfVec), 0.0), 44.0);
    return vec3(1.0, 0.80, 0.42) * goldMask * (fresnel * 0.65 + spec * 1.1);
  }
`;
