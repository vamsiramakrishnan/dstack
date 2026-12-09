// ASCII pass: each cell of the frame shows the glyph whose density matches the lightness beneath it.
// It is a later pass: it reads display-referred grey (for example from mono-grade) and writes ink and paper.
// One atlas texture holds the glyph ramp, so the whole frame costs one draw call.
import { CanvasTexture, LinearFilter, Vector2 } from 'three';
import { pass, displayColour } from './post.js';

const FRAGMENT = `
uniform sampler2D tInput;
uniform sampler2D tAtlas;
uniform vec2 uResolution;
uniform vec2 uCell;
uniform float uCount;
uniform float uMix;
uniform vec3 uInk;
uniform vec3 uPaper;
varying vec2 vUv;
void main() {
  vec2 px = vUv * uResolution;
  vec2 cell = floor(px / uCell);
  float value = texture2D(tInput, (cell + 0.5) * uCell / uResolution).r;
  float index = floor(value * (uCount - 1.0) + 0.5);
  vec2 inCell = fract(px / uCell);
  float glyph = texture2D(tAtlas, vec2((index + inCell.x) / uCount, inCell.y)).r;
  vec3 glyphs = mix(uInk, uPaper, glyph);
  vec3 image = mix(uInk, uPaper, texture2D(tInput, vUv).r);
  gl_FragColor = vec4(mix(image, glyphs, uMix), 1.0);
}`;

// The atlas is a mask: white glyphs on black, one cell per step of the ramp, starting with a blank cell.
function atlas(ramp, font, cellWidth, cellHeight) {
  const glyphs = [' ', ...ramp];
  const scale = 4;
  const canvas = document.createElement('canvas');
  canvas.width = Math.ceil(cellWidth * scale) * glyphs.length;
  canvas.height = Math.ceil(cellHeight * scale);
  const g = canvas.getContext('2d');
  g.fillStyle = 'black';
  g.fillRect(0, 0, canvas.width, canvas.height);
  g.fillStyle = 'white';
  g.font = `${Math.floor(canvas.height * 0.8)}px ${font}, ui-monospace, monospace`;
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  const step = canvas.width / glyphs.length;
  glyphs.forEach((glyph, i) => g.fillText(glyph, (i + 0.5) * step, canvas.height / 2));
  const texture = new CanvasTexture(canvas);
  texture.minFilter = LinearFilter;
  texture.magFilter = LinearFilter;
  texture.generateMipmaps = false;
  return { texture, count: glyphs.length };
}

// cell: glyph cell width in CSS px (the cell is twice as tall). ramp: glyphs from sparse to dense. mix: 0 shows the image, 1 shows glyphs.
export function asciiPass({ cell, ramp, font, ink, paper, mix = 1, pixelRatio = 1 }) {
  const width = cell * pixelRatio;
  const height = cell * 2 * pixelRatio;
  const { texture, count } = atlas(ramp, font, width, height);
  const material = pass(FRAGMENT, {
    tAtlas: { value: texture },
    uCell: { value: new Vector2(width, height) },
    uCount: { value: count },
    uMix: { value: mix },
    uInk: { value: displayColour(ink) },
    uPaper: { value: displayColour(paper) },
  });
  return { material, setMix(value) { material.uniforms.uMix.value = value; } };
}
