/**
 * Atomic Block 10: Deterministic Audio-Flex Driver & Cut-Safe Shutter Helper (ES Module).
 *
 * Consumes `dstack_cli.py audio-flex` JSON curves (`dstack.audio-flex/v1`) inside any Three.js
 * or Canvas `window.renderAt(t)` scene—giving causal, damped-spring audio reactivity at arbitrary
 * fractional shutter times with zero WebAudio jitter in headless MP4 exports.
 */

export function sampleCurveArray(arr, controlHz, tSec) {
  if (!arr || !arr.length) return 0;
  if (tSec <= 0) return arr[0];
  const fIdx = tSec * controlHz;
  const i0 = Math.floor(fIdx);
  if (i0 >= arr.length - 1) return arr[arr.length - 1];
  const frac = fIdx - i0;
  return arr[i0] + (arr[i0 + 1] - arr[i0]) * frac;
}

export function sampleAudioFlex(curve, band, tSec, { mode = "flex", gain = 1.0 } = {}) {
  const b = curve?.bands?.[band];
  if (!b) return 0;
  const arr = mode === "raw" ? b.raw : b.flex;
  return sampleCurveArray(arr, curve.control_hz || 400, tSec) * gain;
}

// Bind one or more audio-flex bands directly onto Three.js ShaderMaterial uniforms inside renderAt(t).
export function bindAudioFlexUniforms(material, curve, tSec, mapping = { uAudioSub: "sub", uAudioPerc: "perc", uAudioVoice: "voice" }) {
  if (!material?.uniforms || !curve) return;
  for (const [uniformName, spec] of Object.entries(mapping)) {
    const u = material.uniforms[uniformName];
    if (!u) continue;
    if (typeof spec === "string") {
      u.value = sampleAudioFlex(curve, spec, tSec);
    } else {
      u.value = sampleAudioFlex(curve, spec.band, tSec, spec);
    }
  }
}

// Cut-safe subframe exposure timestamps: opens forward on frame 0 and hard cuts (zero double-exposure).
export function shutterTimes(frameIdx, fps = 60, { samples = 1, shutter = 0.42, isCut = false } = {}) {
  if (samples <= 1) return [frameIdx / fps];
  const bias = frameIdx === 0 || isCut ? 0.0 : -0.5;
  const out = [];
  for (let j = 0; j < samples; j++) {
    out.push(Math.max(0, (frameIdx + shutter * ((j + 0.5) / samples + bias)) / fps));
  }
  return out;
}
