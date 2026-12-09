// Monochrome grade: luminance, a contrast curve around a pivot, and stepped grain.
// It is a first pass: it reads linear scene colour and returns display-referred grey.
// With `ink` and `paper` it returns the grey mapped onto those two colours instead.
import { pass, displayColour } from './post.js';

const FRAGMENT = `
uniform sampler2D tInput;
uniform float uContrast;
uniform float uPivot;
uniform float uGrain;
uniform float uSeed;
uniform float uTone;
uniform vec3 uInk;
uniform vec3 uPaper;
varying vec2 vUv;
float hash(vec2 p) { return fract(sin(dot(p + uSeed, vec2(12.9898, 78.233))) * 43758.5453); }
void main() {
  vec3 lin = texture2D(tInput, vUv).rgb;
  float y = dot(lin, vec3(0.2126, 0.7152, 0.0722));
  float d = pow(clamp(y, 0.0, 1.0), 1.0 / 2.2);
  d = (d - uPivot) * uContrast + uPivot;
  d += (hash(gl_FragCoord.xy) - 0.5) * uGrain;
  d = clamp(d, 0.0, 1.0);
  gl_FragColor = vec4(mix(vec3(d), mix(uInk, uPaper, d), uTone), 1.0);
}`;

export function monoGrade({ contrast, pivot, grain, ink = null, paper = null }) {
  const tone = ink !== null && paper !== null;
  const material = pass(FRAGMENT, {
    uContrast: { value: contrast },
    uPivot: { value: pivot },
    uGrain: { value: grain },
    uSeed: { value: 0 },
    uTone: { value: tone ? 1 : 0 },
    uInk: { value: displayColour(tone ? ink : 0) },
    uPaper: { value: displayColour(tone ? paper : 0) },
  });
  return {
    material,
    // Change the seed in steps, a few times a second, for grain that shifts. Keep it at 0 for a still.
    setSeed(step) { material.uniforms.uSeed.value = step; },
  };
}
