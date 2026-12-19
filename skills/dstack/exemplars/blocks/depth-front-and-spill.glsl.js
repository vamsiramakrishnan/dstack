/**
 * Atomic Block 09: Depth-Ordered Advancing Matte, Linear-Light Contact Spill & Anchor Coarse-Cut (GLSL).
 *
 * GPU-accelerated 3D evolution of Cinetic v3's `fx.Front`, `fx.spill`, and `fx.coarse_cut`:
 * drives cuts directly from NB3 `perceive --mode depth` (or any SDF/value map) in linear light,
 * projecting contact rim light across surface normals (`uNormal`) and locking resolution-drop cuts
 * to a shared visual anchor.
 */

export const DEPTH_FRONT_AND_SPILL_GLSL = /* glsl */ `
  float dfHash21(vec2 p) {
    p = fract(p * vec2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
  }

  vec3 srgbToLinear3(vec3 c) {
    vec3 lo = c / 12.92;
    vec3 hi = pow((c + 0.055) / 1.055, vec3(2.4));
    return mix(hi, lo, step(c, vec3(0.04045)));
  }

  vec3 linearToSrgb3(vec3 c) {
    vec3 clamped = clamp(c, 0.0, 1.0);
    vec3 lo = clamped * 12.92;
    vec3 hi = 1.055 * pow(clamped, vec3(1.0 / 2.4)) - 0.055;
    return mix(hi, lo, step(clamped, vec3(0.0031308)));
  }

  // Ordered advancing matte driven by an NB3 depth map or SDF field (0 = earliest, 1 = latest).
  // Returns vec2(coverage, leadingRim) in [0, 1], with deterministic cell quantization + jitter.
  vec2 depthOrderedFront(
    vec2 uv,
    float orderField,
    float progress,
    float cellCount,
    float jitter,
    float softness,
    float rimWidth
  ) {
    vec2 cellUv = (floor(uv * cellCount) + 0.5) / max(1.0, cellCount);
    float j = (dfHash21(floor(uv * cellCount)) - 0.5) * 2.0 * jitter;
    float key = clamp(orderField + j, 0.0, 1.0);
    float span = 1.0 + softness + rimWidth;
    float head = clamp(progress, 0.0, 1.0) * span;
    float coverage = 1.0 - smoothstep(head - softness, head, key);
    float rim = smoothstep(head - softness - rimWidth, head - softness * 0.4, key)
              * (1.0 - smoothstep(head - softness * 0.4, head + rimWidth * 0.35, key));
    // Guarantee clean rest states at t=0 and t=1 with zero lingering emitter.
    float restGate = smoothstep(0.0, 0.02, progress) * (1.0 - smoothstep(0.96, 1.0, progress));
    return vec2(clamp(coverage, 0.0, 1.0), clamp(rim * restGate, 0.0, 1.0));
  }

  // Linear-light emissive contact spill shaped by surface normal alignment and audio-flex impulse.
  vec3 linearContactSpill(
    vec3 baseLinear,
    float emitterMask,
    vec3 surfaceNormal,
    vec3 spillColorLinear,
    vec3 lightDir,
    float gain
  ) {
    float ndl = 0.45 + 0.55 * max(dot(normalize(surfaceNormal), normalize(lightDir)), 0.0);
    return baseLinear + spillColorLinear * (emitterMask * gain * ndl);
  }

  // Anchor-registered resolution-drop match-cut: collapses around uOrigin, switches cleanly at peak,
  // and resolves the incoming plate without cross-dissolving mismatched frames.
  vec3 anchorCoarseCut(
    sampler2D texA,
    sampler2D texB,
    vec2 uv,
    vec2 resolution,
    vec2 anchorUv,
    float progress,
    float maxCellPx,
    float peak
  ) {
    float t = clamp(progress, 0.0, 1.0);
    float k = t < peak
      ? (t / max(0.001, peak))
      : ((1.0 - t) / max(0.001, 1.0 - peak));
    float cellPx = mix(1.0, max(1.0, maxCellPx), k * k);
    vec2 px = (uv - anchorUv) * resolution;
    vec2 snappedPx = (floor(px / cellPx) + 0.5) * cellPx;
    vec2 qUv = clamp(anchorUv + snappedPx / resolution, vec2(0.001), vec2(0.999));
    return t < peak ? texture2D(texA, qUv).rgb : texture2D(texB, qUv).rgb;
  }
`;
