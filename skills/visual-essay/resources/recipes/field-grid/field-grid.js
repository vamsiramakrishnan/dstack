// Recipe: field-grid (Zero-dependency pure 2D Canvas procedural field-grid layer)
// Deterministic mulberry32 PRNG, 5 orthogonal axes (lattice, scalar field, spatial zone, glyph shape, union/outlineOnly),
// pointer displacement, and Mode C image luminance distillation.

function clamp(v, lo, hi) {
  return v < lo ? lo : v > hi ? hi : v;
}

function smoothstep(t) {
  const c = clamp(t, 0, 1);
  return c * c * (3 - 2 * c);
}

export function mulberry32(seed) {
  let a = seed | 0;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function hash2d(ix, iy, seed) {
  let h = (Math.imul(ix | 0, 374761393) + Math.imul(iy | 0, 668265263) + Math.imul(seed | 0, 1442695041)) | 0;
  h = Math.imul(h ^ (h >>> 13), 1274126177) | 0;
  h = (h ^ (h >>> 16)) >>> 0;
  return h / 4294967296;
}

function valueNoise2d(x, y, seed) {
  const ix = Math.floor(x);
  const iy = Math.floor(y);
  const fx = smoothstep(x - ix);
  const fy = smoothstep(y - iy);
  const v00 = hash2d(ix, iy, seed);
  const v10 = hash2d(ix + 1, iy, seed);
  const v01 = hash2d(ix, iy + 1, seed);
  const v11 = hash2d(ix + 1, iy + 1, seed);
  const a = v00 + (v10 - v00) * fx;
  const b = v01 + (v11 - v01) * fx;
  return a + (b - a) * fy;
}

function fbm2d(x, y, seed, octaves = 3) {
  let sum = 0;
  let amp = 0.5;
  let norm = 0;
  let freq = 1;
  for (let o = 0; o < octaves; o++) {
    sum += valueNoise2d(x * freq, y * freq, seed + o * 1013) * amp;
    norm += amp;
    amp *= 0.5;
    freq *= 2.02;
  }
  return norm > 0 ? sum / norm : 0;
}

// Built-in deterministic Mode C architectural skyline luminance field (0 = dark silhouette, 1 = bright sky)
function syntheticSkylineLuma(nx, ny) {
  let lum = 0.88 - ny * 0.24;
  // Distant misty ridge
  const ridge = 0.54 + Math.sin(nx * 9.0 + 0.6) * 0.035 + Math.cos(nx * 21.0) * 0.015;
  if (ny > ridge) lum = Math.min(lum, 0.58);

  // Iconic stepped spire & sunlit tower slabs
  const towers = [
    { x0: 0.14, x1: 0.21, y0: 0.38, y1: 0.72, val: 0.34 },
    { x0: 0.27, x1: 0.34, y0: 0.16, y1: 0.72, val: 0.16 }, // tall spire
    { x0: 0.24, x1: 0.37, y0: 0.42, y1: 0.72, val: 0.26 },
    { x0: 0.45, x1: 0.57, y0: 0.24, y1: 0.72, val: 0.42 }, // sunlit slab
    { x0: 0.45, x1: 0.49, y0: 0.24, y1: 0.72, val: 0.22 }, // shadow edge
    { x0: 0.64, x1: 0.76, y0: 0.31, y1: 0.72, val: 0.24 },
    { x0: 0.79, x1: 0.87, y0: 0.47, y1: 0.72, val: 0.46 },
  ];
  for (const t of towers) {
    if (nx >= t.x0 && nx <= t.x1 && ny >= t.y0 && ny <= t.y1) {
      lum = Math.min(lum, t.val);
    }
  }
  // Pavilion truss roof + horizontal bridge beam
  const roofTop = 0.64 - Math.exp(-Math.pow((nx - 0.5) / 0.26, 2)) * 0.03;
  if (nx >= 0.10 && nx <= 0.90 && ny >= roofTop && ny <= roofTop + 0.055) {
    lum = Math.min(lum, 0.12);
  }
  // Ground reflection / plaza below
  if (ny > 0.72) {
    const ripple = 0.74 + Math.sin(nx * 36.0) * 0.06 + (ny - 0.72) * 0.3;
    lum = clamp(ripple, 0.45, 0.94);
  }
  return clamp(lum, 0, 1);
}

function zoneMaskAt(zone, nx, ny, p) {
  switch (zone) {
    case 'diagonal': {
      const d = nx * 0.74 + ny * 0.68;
      return smoothstep((d - 0.38) / 0.34) * (1 - smoothstep((d - 1.18) / 0.26));
    }
    case 'upperIsland': {
      const dx = (nx - 0.50) / 0.38;
      const dy = (ny - 0.34) / 0.26;
      return 1 - smoothstep((dx * dx + dy * dy - 0.45) / 0.65);
    }
    case 'lowerIsland': {
      const dx = (nx - 0.52) / 0.40;
      const dy = (ny - 0.66) / 0.25;
      return 1 - smoothstep((dx * dx + dy * dy - 0.45) / 0.65);
    }
    case 'crosscurrent': {
      const waveA = Math.abs(ny - (0.34 + Math.sin(nx * Math.PI * 1.4 + p * 1.2) * 0.16));
      const waveB = Math.abs(ny - (0.64 - Math.cos(nx * Math.PI * 1.2 - p * 1.1) * 0.15));
      const mA = 1 - smoothstep((waveA - 0.07) / 0.14);
      const mB = 1 - smoothstep((waveB - 0.07) / 0.14);
      return Math.max(mA, mB);
    }
    case 'orbit': {
      const dx = (nx - 0.50) * 1.15;
      const dy = ny - 0.48;
      const r = Math.hypot(dx, dy);
      const targetR = 0.27 + Math.sin(p * Math.PI * 2) * 0.03;
      const dist = Math.abs(r - targetR);
      return 1 - smoothstep((dist - 0.05) / 0.13);
    }
    case 'full':
    default:
      return 1;
  }
}

function createReusableCanvas() {
  if (typeof document !== 'undefined') return document.createElement('canvas');
  if (typeof OffscreenCanvas !== 'undefined') return new OffscreenCanvas(1, 1);
  return null;
}

function rasterizeImageSource(src) {
  if (!src) return null;
  if (typeof src === 'function') return { fn: src };
  if (src && src.data && typeof src.width === 'number' && typeof src.height === 'number') {
    const w = src.width;
    const h = src.height;
    const lum = new Float32Array(w * h);
    const d = src.data;
    for (let i = 0; i < w * h; i++) {
      const off = i * 4;
      lum[i] = (0.299 * d[off] + 0.587 * d[off + 1] + 0.114 * d[off + 2]) / 255;
    }
    return { w, h, lum };
  }
  const iw = src.naturalWidth || src.videoWidth || src.width || 0;
  const ih = src.naturalHeight || src.videoHeight || src.height || 0;
  if (!iw || !ih) return null;
  const tmp = createReusableCanvas();
  if (!tmp) return null;
  const maxDim = 180;
  const scale = Math.min(1, maxDim / Math.max(iw, ih));
  const w = Math.max(4, Math.round(iw * scale));
  const h = Math.max(4, Math.round(ih * scale));
  tmp.width = w;
  tmp.height = h;
  const tctx = tmp.getContext('2d', { willReadFrequently: true });
  if (!tctx) return null;
  tctx.drawImage(src, 0, 0, w, h);
  const imgData = tctx.getImageData(0, 0, w, h);
  const lum = new Float32Array(w * h);
  for (let i = 0; i < w * h; i++) {
    const off = i * 4;
    lum[i] = (0.299 * imgData.data[off] + 0.587 * imgData.data[off + 1] + 0.114 * imgData.data[off + 2]) / 255;
  }
  return { w, h, lum };
}

function sampleLuminance(cache, nx, ny, tSec, p) {
  if (!cache) return syntheticSkylineLuma(nx, ny);
  if (cache.fn) return clamp(Number(cache.fn(nx, ny, tSec, p)) || 0, 0, 1);
  const { w, h, lum } = cache;
  const fx = clamp(nx, 0, 1) * (w - 1);
  const fy = clamp(ny, 0, 1) * (h - 1);
  const x0 = Math.floor(fx);
  const y0 = Math.floor(fy);
  const x1 = Math.min(w - 1, x0 + 1);
  const y1 = Math.min(h - 1, y0 + 1);
  const tx = fx - x0;
  const ty = fy - y0;
  const a = lum[y0 * w + x0] * (1 - tx) + lum[y0 * w + x1] * tx;
  const b = lum[y1 * w + x0] * (1 - tx) + lum[y1 * w + x1] * tx;
  return a * (1 - ty) + b * ty;
}

function drawRoundedRectPath(ctx, x, y, w, h, r) {
  const rad = Math.min(r, w * 0.5, h * 0.5);
  if (rad <= 0.25) {
    ctx.beginPath();
    ctx.rect(x, y, w, h);
    return;
  }
  ctx.beginPath();
  ctx.moveTo(x + rad, y);
  ctx.lineTo(x + w - rad, y);
  ctx.quadraticCurveTo(x + w, y, x + w, y + rad);
  ctx.lineTo(x + w, y + h - rad);
  ctx.quadraticCurveTo(x + w, y + h, x + w - rad, y + h);
  ctx.lineTo(x + rad, y + h);
  ctx.quadraticCurveTo(x, y + h, x, y + h - rad);
  ctx.lineTo(x, y + rad);
  ctx.quadraticCurveTo(x, y, x + rad, y);
  ctx.closePath();
}

function drawRoundedStarPath(ctx, cx, cy, outerR, innerR, points = 4, rounding = 0.4) {
  const step = Math.PI / points;
  ctx.beginPath();
  for (let i = 0; i < points * 2; i++) {
    const a = i * step - Math.PI / 2;
    const r = i % 2 === 0 ? outerR : innerR;
    const px = cx + Math.cos(a) * r;
    const py = cy + Math.sin(a) * r;
    if (i === 0) {
      ctx.moveTo(px, py);
    } else if (rounding > 0.15) {
      const prevA = (i - 1) * step - Math.PI / 2;
      const prevR = (i - 1) % 2 === 0 ? outerR : innerR;
      const mx = cx + Math.cos((a + prevA) * 0.5) * ((r + prevR) * 0.5 * (1 - rounding * 0.35));
      const my = cy + Math.sin((a + prevA) * 0.5) * ((r + prevR) * 0.5 * (1 - rounding * 0.35));
      ctx.quadraticCurveTo(mx, my, px, py);
    } else {
      ctx.lineTo(px, py);
    }
  }
  ctx.closePath();
}

function drawGlyph(ctx, shape, cx, cy, gw, gh, rounding, val, cellSeed, chars) {
  const minDim = Math.min(gw, gh);
  if (shape === 'dot') {
    const rx = Math.max(0.75, gw * 0.5);
    const ry = Math.max(0.75, gh * 0.5);
    ctx.beginPath();
    if (Math.abs(rx - ry) < 0.25) {
      ctx.arc(cx, cy, rx, 0, Math.PI * 2);
    } else {
      ctx.ellipse(cx, cy, rx, ry, 0, 0, Math.PI * 2);
    }
    return 'path';
  }
  if (shape === 'triangle') {
    const hw = gw * 0.5;
    const hh = gh * 0.5;
    const flip = (cellSeed % 2 === 0) ? 1 : -1;
    ctx.beginPath();
    ctx.moveTo(cx, cy - hh * flip);
    ctx.lineTo(cx + hw, cy + hh * flip);
    ctx.lineTo(cx - hw, cy + hh * flip);
    ctx.closePath();
    return 'path';
  }
  if (shape === 'roundedStar') {
    const outerR = minDim * 0.52;
    const innerR = outerR * (0.36 + rounding * 0.22);
    drawRoundedStarPath(ctx, cx, cy, outerR, innerR, 4, rounding);
    return 'path';
  }
  if (shape === 'binary' || shape === 'ascii') {
    const glyphSet = shape === 'binary' ? '01' : (chars || '@%#*+=-:.');
    const idx = shape === 'binary'
      ? (cellSeed & 1)
      : clamp(Math.floor((1 - clamp(val, 0, 1)) * glyphSet.length), 0, glyphSet.length - 1);
    const ch = glyphSet[idx];
    const fontSize = Math.max(7, Math.round(gh * 0.92));
    ctx.font = `600 ${fontSize}px ui-monospace, "SFMono-Regular", Menlo, monospace`;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    return { text: ch };
  }
  // 'rect' default
  const rad = minDim * 0.5 * clamp(rounding, 0, 1);
  drawRoundedRectPath(ctx, cx - gw * 0.5, cy - gh * 0.5, gw, gh, rad);
  return 'path';
}

export const FIELD_GRID_PRESETS = {
  botanical: {
    id: 'botanical',
    label: 'Botanical system',
    theme: 'light',
    ground: 'rgb(237, 237, 237)',
    ink: 'rgb(24, 68, 43)',
    accent: 'rgb(96, 152, 108)',
    layers: [
      {
        mode: 'connectedBlobs',
        zone: 'crosscurrent',
        shape: 'rect',
        size: 28,
        gap: -1,
        aspect: 1.0,
        rounding: 0.45,
        density: 0.52,
        minBlobSize: 5,
        noiseScale: 0.16,
        fill: 'rgb(186, 208, 182)',
        stroke: null,
        weight: 0,
        union: true,
        outlineOnly: false,
      },
      {
        mode: 'connectedBlobs',
        zone: 'upperIsland',
        shape: 'rect',
        size: 26,
        gap: -1,
        aspect: 1.0,
        rounding: 0.5,
        density: 0.46,
        minBlobSize: 4,
        noiseScale: 0.19,
        fill: 'rgb(30, 88, 54)',
        stroke: null,
        weight: 0,
        union: true,
        outlineOnly: false,
      },
      {
        mode: 'connectedBlobs',
        zone: 'crosscurrent',
        shape: 'rect',
        size: 28,
        gap: -1,
        aspect: 1.0,
        rounding: 0.48,
        density: 0.49,
        minBlobSize: 4,
        noiseScale: 0.16,
        fill: null,
        stroke: 'rgb(24, 68, 43)',
        weight: 1.8,
        union: true,
        outlineOnly: true,
      },
      {
        mode: 'smoothNoise',
        zone: 'lowerIsland',
        shape: 'roundedStar',
        size: 20,
        gap: 6,
        aspect: 1.0,
        rounding: 0.65,
        variation: 0.25,
        density: 0.36,
        noiseScale: 0.24,
        fill: 'rgb(92, 146, 102)',
        stroke: null,
        weight: 0,
        union: false,
        outlineOnly: false,
      },
    ],
  },

  routeMap: {
    id: 'routeMap',
    label: 'Route map',
    theme: 'light',
    ground: 'rgb(232, 228, 222)',
    ink: 'rgb(42, 38, 36)',
    accent: 'rgb(206, 54, 42)',
    layers: [
      {
        mode: 'snakes',
        zone: 'diagonal',
        shape: 'rect',
        size: 28,
        gap: 2,
        aspect: 0.21,
        rounding: 0.1,
        density: 0.54,
        snakeCount: 11,
        fill: 'rgb(34, 152, 178)',
        stroke: null,
        weight: 0,
        union: false,
        outlineOnly: false,
      },
      {
        mode: 'connectedBlobs',
        zone: 'upperIsland',
        shape: 'rect',
        size: 26,
        gap: -1,
        aspect: 1.0,
        rounding: 0.5,
        density: 0.45,
        minBlobSize: 4,
        noiseScale: 0.2,
        fill: 'rgb(206, 54, 42)',
        stroke: null,
        weight: 0,
        union: true,
        outlineOnly: false,
      },
      {
        mode: 'connectedBlobs',
        zone: 'lowerIsland',
        shape: 'rect',
        size: 32,
        gap: -1,
        aspect: 1.0,
        rounding: 0.6,
        density: 0.48,
        minBlobSize: 4,
        noiseScale: 0.17,
        fill: 'rgb(250, 248, 244)',
        stroke: 'rgb(206, 54, 42)',
        weight: 2.0,
        union: true,
        outlineOnly: true,
      },
      {
        mode: 'snakes',
        zone: 'orbit',
        shape: 'dot',
        size: 10,
        gap: 8,
        aspect: 1.0,
        rounding: 1.0,
        density: 0.42,
        snakeCount: 7,
        fill: 'rgb(42, 38, 36)',
        stroke: null,
        weight: 0,
        union: false,
        outlineOnly: false,
      },
    ],
  },

  asciiShade: {
    id: 'asciiShade',
    label: 'ASCII shade',
    theme: 'dark',
    ground: 'rgb(11, 11, 11)',
    ink: 'rgb(242, 240, 236)',
    accent: 'rgb(228, 56, 44)',
    layers: [
      {
        mode: 'gradient',
        zone: 'full',
        shape: 'ascii',
        chars: '@%#*+=-:.',
        size: 18,
        gap: 3,
        aspect: 0.72,
        rounding: 0,
        density: 0.78,
        angle: 0.62,
        fill: 'rgb(236, 234, 228)',
        stroke: null,
        weight: 0,
        union: false,
        outlineOnly: false,
      },
      {
        mode: 'drift',
        zone: 'crosscurrent',
        shape: 'ascii',
        chars: '@%#*+=-:.',
        size: 18,
        gap: 3,
        aspect: 0.72,
        rounding: 0,
        density: 0.44,
        noiseScale: 0.18,
        fill: 'rgb(228, 56, 44)',
        stroke: null,
        weight: 0,
        union: false,
        outlineOnly: false,
      },
    ],
  },

  contours: {
    id: 'contours',
    label: 'Contours',
    theme: 'light',
    ground: 'rgb(241, 237, 228)',
    ink: 'rgb(34, 36, 40)',
    accent: 'rgb(184, 81, 54)',
    layers: [
      {
        mode: 'fractal',
        zone: 'full',
        shape: 'rect',
        size: 24,
        gap: -1,
        aspect: 1.0,
        rounding: 0.55,
        density: 0.62,
        noiseScale: 0.14,
        fill: 'rgb(225, 219, 206)',
        stroke: 'rgb(96, 102, 110)',
        weight: 1.4,
        union: true,
        outlineOnly: true,
      },
      {
        mode: 'fractal',
        zone: 'crosscurrent',
        shape: 'rect',
        size: 24,
        gap: -1,
        aspect: 1.0,
        rounding: 0.6,
        density: 0.46,
        noiseScale: 0.14,
        fill: null,
        stroke: 'rgb(34, 36, 40)',
        weight: 1.8,
        union: true,
        outlineOnly: true,
      },
      {
        mode: 'fractal',
        zone: 'upperIsland',
        shape: 'rect',
        size: 24,
        gap: -1,
        aspect: 1.0,
        rounding: 0.6,
        density: 0.34,
        noiseScale: 0.14,
        fill: null,
        stroke: 'rgb(184, 81, 54)',
        weight: 2.0,
        union: true,
        outlineOnly: true,
      },
    ],
  },

  imageDistill: {
    id: 'imageDistill',
    label: 'Image distillation',
    theme: 'light',
    ground: 'rgb(241, 224, 204)',
    ink: 'rgb(64, 50, 40)',
    accent: 'rgb(184, 81, 54)',
    layers: [
      {
        mode: 'image',
        zone: 'full',
        shape: 'dot',
        size: 13,
        gap: 4,
        aspect: 1.0,
        rounding: 1.0,
        variation: 0.25,
        density: 0.68,
        invertImage: true,
        fill: 'rgb(64, 50, 40)',
        stroke: null,
        weight: 0,
        union: false,
        outlineOnly: false,
      },
      {
        mode: 'image',
        zone: 'full',
        shape: 'rect',
        size: 22,
        gap: -1,
        aspect: 1.0,
        rounding: 0.55,
        density: 0.42,
        invertImage: true,
        fill: null,
        stroke: 'rgb(184, 81, 54)',
        weight: 1.8,
        union: true,
        outlineOnly: true,
      },
      {
        mode: 'image',
        zone: 'lowerIsland',
        shape: 'rect',
        size: 18,
        gap: 3,
        aspect: 0.22,
        rounding: 0.2,
        density: 0.50,
        invertImage: true,
        fill: 'rgb(104, 118, 86)',
        stroke: null,
        weight: 0,
        union: false,
        outlineOnly: false,
      },
    ],
  },
};

export function fieldGridLayer(options = {}) {
  const initialPreset = options.preset && FIELD_GRID_PRESETS[options.preset]
    ? options.preset
    : 'botanical';

  const cfg = {
    preset: initialPreset,
    seed: Number.isFinite(options.seed) ? (options.seed | 0) : 104729,
    durationSec: Number(options.durationSec) > 0 ? Number(options.durationSec) : 18,
    mouseStrength: clamp(Number(options.mouseStrength ?? 0.45), 0, 1),
    ground: options.ground || null,
    layers: Array.isArray(options.layers) ? options.layers : null,
  };

  let canvas = options.canvas || (typeof document !== 'undefined' ? document.createElement('canvas') : null);
  let ctx = canvas ? canvas.getContext('2d') : null;
  let unionCanvas = createReusableCanvas();
  let unionCtx = unionCanvas ? unionCanvas.getContext('2d') : null;
  let contourCanvas = createReusableCanvas();
  let contourCtx = contourCanvas ? contourCanvas.getContext('2d') : null;

  let width = Number(options.width) || 960;
  let height = Number(options.height) || 540;
  let dpr = 1;
  let pointerState = options.pointer ? { ...options.pointer } : { x: 0.5, y: 0.5, active: false };
  let imageCache = rasterizeImageSource(options.sourceImage || null);

  // Reusable scratch buffers for scalar field & BFS
  let fieldBuf = new Float32Array(0);
  let activeBuf = new Uint8Array(0);
  let visitedBuf = new Uint8Array(0);
  let bfsQueue = new Int32Array(0);
  let compCells = new Int32Array(0);

  let lastStats = { cellsDrawn: 0, layers: 0, unionPasses: 0, progress: 0 };

  function ensureBuffers(n) {
    if (fieldBuf.length < n) {
      fieldBuf = new Float32Array(n);
      activeBuf = new Uint8Array(n);
      visitedBuf = new Uint8Array(n);
      bfsQueue = new Int32Array(n);
      compCells = new Int32Array(n);
    }
  }

  function resize(w, h) {
    width = Math.max(1, Number(w) || width);
    height = Math.max(1, Number(h) || height);
    dpr = typeof window !== 'undefined' ? Math.min(window.devicePixelRatio || 1, 2) : 1;
    const pw = Math.max(1, Math.round(width * dpr));
    const ph = Math.max(1, Math.round(height * dpr));
    if (canvas && (canvas.width !== pw || canvas.height !== ph)) {
      canvas.width = pw;
      canvas.height = ph;
    }
    if (unionCanvas && (unionCanvas.width !== pw || unionCanvas.height !== ph)) {
      unionCanvas.width = pw;
      unionCanvas.height = ph;
    }
    if (contourCanvas && (contourCanvas.width !== pw || contourCanvas.height !== ph)) {
      contourCanvas.width = pw;
      contourCanvas.height = ph;
    }
  }

  function activePresetObj() {
    return FIELD_GRID_PRESETS[cfg.preset] || FIELD_GRID_PRESETS.botanical;
  }

  function resolveLayers() {
    if (cfg.layers && cfg.layers.length > 0) return cfg.layers;
    return activePresetObj().layers;
  }

  function evaluateScalarField(layer, cols, rows, p, tSec, layerIdx) {
    const mode = layer.mode || 'smoothNoise';
    const zone = layer.zone || 'full';
    const scale = Number(layer.noiseScale ?? 0.18);
    const seed = (cfg.seed + layerIdx * 7919) | 0;
    const density = clamp(Number(layer.density ?? 0.5), 0, 1);
    const total = cols * rows;
    ensureBuffers(total);

    if (mode === 'snakes') {
      fieldBuf.fill(0, 0, total);
      const rnd = mulberry32(seed);
      const count = Math.max(3, Math.round((layer.snakeCount ?? 8) * (0.45 + density * 0.9)));
      const maxSteps = Math.max(8, Math.round(Math.max(cols, rows) * 0.85));
      const growFrac = 0.45 + 0.55 * clamp(p, 0, 1);
      const steps = Math.max(4, Math.round(maxSteps * growFrac));
      for (let s = 0; s < count; s++) {
        let sx = Math.floor(rnd() * cols);
        let sy = Math.floor(rnd() * rows);
        let heading = rnd() * Math.PI * 2 + tSec * 0.12;
        for (let st = 0; st < steps; st++) {
          if (sx >= 0 && sx < cols && sy >= 0 && sy < rows) {
            const nx = cols > 1 ? sx / (cols - 1) : 0.5;
            const ny = rows > 1 ? sy / (rows - 1) : 0.5;
            const zm = zoneMaskAt(zone, nx, ny, p);
            const idx = sy * cols + sx;
            const v = (0.72 + 0.28 * (1 - st / steps)) * zm;
            if (v > fieldBuf[idx]) fieldBuf[idx] = v;
            // Soften neighbors
            if (sx + 1 < cols) fieldBuf[idx + 1] = Math.max(fieldBuf[idx + 1], v * 0.52);
            if (sy + 1 < rows) fieldBuf[idx + cols] = Math.max(fieldBuf[idx + cols], v * 0.52);
          }
          const turn = (valueNoise2d(sx * 0.25 + s * 3.1, sy * 0.25 + tSec * 0.18, seed + s) - 0.5) * 1.45;
          heading += turn;
          sx += Math.round(Math.cos(heading));
          sy += Math.round(Math.sin(heading));
          if (sx < 0 || sx >= cols || sy < 0 || sy >= rows) break;
        }
      }
      return;
    }

    const driftX = mode === 'drift' ? tSec * 0.35 : p * 0.65;
    const driftY = mode === 'drift' ? tSec * 0.22 : p * 0.35;
    const angle = Number(layer.angle ?? 0.6);
    const cosA = Math.cos(angle);
    const sinA = Math.sin(angle);
    const invertImg = layer.invertImage !== false;

    for (let r = 0; r < rows; r++) {
      const ny = rows > 1 ? r / (rows - 1) : 0.5;
      for (let c = 0; c < cols; c++) {
        const nx = cols > 1 ? c / (cols - 1) : 0.5;
        let val = 0;
        if (mode === 'random') {
          val = hash2d(c, r, seed + Math.floor(p * 10));
        } else if (mode === 'fractal' || mode === 'connectedBlobs') {
          val = fbm2d(c * scale + driftX, r * scale + driftY, seed, 3);
        } else if (mode === 'image') {
          const lum = sampleLuminance(imageCache, nx, ny, tSec, p);
          const raw = invertImg ? (1 - lum) : lum;
          // Scroll/morph distills noise away cleanly into structural anchors
          const thresholdBoost = (p - 0.5) * 0.14;
          val = clamp(raw + thresholdBoost, 0, 1);
        } else if (mode === 'gradient') {
          const proj = (nx - 0.5) * cosA + (ny - 0.5) * sinA + 0.5;
          const wave = Math.sin((nx * 3.2 - p * 1.8) * Math.PI) * 0.08;
          const grain = (hash2d(c, r, seed) - 0.5) * 0.14;
          val = clamp(proj + wave + grain, 0, 1);
        } else {
          // 'smoothNoise' or 'drift'
          val = valueNoise2d(c * scale + driftX, r * scale + driftY, seed);
        }
        const zm = zoneMaskAt(zone, nx, ny, p);
        fieldBuf[r * cols + c] = clamp(val * (0.25 + 0.75 * zm), 0, 1);
      }
    }

    if (mode === 'connectedBlobs') {
      const threshold = 1 - density;
      const minBlobSize = Math.max(2, Number(layer.minBlobSize ?? 4));
      for (let i = 0; i < total; i++) {
        activeBuf[i] = fieldBuf[i] >= threshold ? 1 : 0;
        visitedBuf[i] = 0;
      }
      for (let i = 0; i < total; i++) {
        if (!activeBuf[i] || visitedBuf[i]) continue;
        let qHead = 0;
        let qTail = 0;
        let compLen = 0;
        bfsQueue[qTail++] = i;
        visitedBuf[i] = 1;
        while (qHead < qTail) {
          const cur = bfsQueue[qHead++];
          compCells[compLen++] = cur;
          const cr = (cur / cols) | 0;
          const cc = cur - cr * cols;
          if (cc > 0) {
            const nb = cur - 1;
            if (activeBuf[nb] && !visitedBuf[nb]) { visitedBuf[nb] = 1; bfsQueue[qTail++] = nb; }
          }
          if (cc + 1 < cols) {
            const nb = cur + 1;
            if (activeBuf[nb] && !visitedBuf[nb]) { visitedBuf[nb] = 1; bfsQueue[qTail++] = nb; }
          }
          if (cr > 0) {
            const nb = cur - cols;
            if (activeBuf[nb] && !visitedBuf[nb]) { visitedBuf[nb] = 1; bfsQueue[qTail++] = nb; }
          }
          if (cr + 1 < rows) {
            const nb = cur + cols;
            if (activeBuf[nb] && !visitedBuf[nb]) { visitedBuf[nb] = 1; bfsQueue[qTail++] = nb; }
          }
        }
        if (compLen < minBlobSize) {
          for (let k = 0; k < compLen; k++) {
            fieldBuf[compCells[k]] = 0;
          }
        }
      }
    }
  }

  function renderLayerCells(targetCtx, layer, cols, rows, stepX, stepY, cellW, cellH, offX, offY, p, layerIdx, ptr, isMaskPass) {
    const density = clamp(Number(layer.density ?? 0.5), 0, 1);
    const threshold = 1 - density;
    const variation = clamp(Number(layer.variation ?? 0), 0, 1);
    const rounding = clamp(Number(layer.rounding ?? 0.35), 0, 1);
    const shape = layer.shape || 'rect';
    const chars = layer.chars || '@%#*+=-:.';
    const seed = (cfg.seed + layerIdx * 7919) | 0;
    const fill = isMaskPass ? 'rgb(0, 0, 0)' : layer.fill;
    const stroke = isMaskPass ? null : layer.stroke;
    const weight = Number(layer.weight ?? 1.5);
    const ptrActive = ptr && ptr.active && cfg.mouseStrength > 0.001;
    const ptrX = ptrActive ? clamp(ptr.x, 0, 1) : 0.5;
    const ptrY = ptrActive ? clamp(ptr.y, 0, 1) : 0.5;

    if (fill) targetCtx.fillStyle = fill;
    if (stroke && weight > 0) {
      targetCtx.strokeStyle = stroke;
      targetCtx.lineWidth = weight;
      targetCtx.lineJoin = 'round';
      targetCtx.lineCap = 'round';
    }

    let drawn = 0;
    for (let r = 0; r < rows; r++) {
      const cyBase = offY + r * stepY + cellH * 0.5;
      const ny = rows > 1 ? r / (rows - 1) : 0.5;
      for (let c = 0; c < cols; c++) {
        const idx = r * cols + c;
        let val = fieldBuf[idx];
        const nx = cols > 1 ? c / (cols - 1) : 0.5;

        let localScale = 1;
        let pushX = 0;
        let pushY = 0;
        if (ptrActive) {
          const dx = nx - ptrX;
          const dy = (ny - ptrY) * (height / width);
          const dist = Math.hypot(dx, dy);
          if (dist < 0.22) {
            const inf = smoothstep(1 - dist / 0.22) * cfg.mouseStrength;
            val = clamp(val + inf * 0.24, 0, 1);
            localScale = 1 + inf * 0.32;
            const normD = Math.max(0.001, dist);
            pushX = (dx / normD) * inf * cellW * 0.45;
            pushY = (dy / normD) * inf * cellH * 0.45;
          }
        }

        if (val < threshold) continue;
        const cellSeed = ((c * 73856093) ^ (r * 19349663) ^ seed) >>> 0;
        const jitter = variation > 0 ? 1 + (hash2d(c + 17, r - 31, seed) - 0.5) * variation * 0.7 : 1;
        const intensity = clamp((val - threshold) / Math.max(0.05, 1 - threshold), 0.15, 1);
        const scaleFactor = (shape === 'ascii' || shape === 'binary' || layer.union)
          ? localScale * jitter
          : localScale * jitter * (0.45 + 0.55 * intensity);

        const gw = Math.max(1.5, cellW * scaleFactor);
        const gh = Math.max(1.5, cellH * scaleFactor);
        const cx = offX + c * stepX + cellW * 0.5 + pushX;
        const cy = cyBase + pushY;

        const kind = drawGlyph(targetCtx, shape, cx, cy, gw, gh, rounding, val, cellSeed, chars);
        if (kind && typeof kind === 'object' && kind.text) {
          if (fill) targetCtx.fillText(kind.text, cx, cy);
          else if (stroke && weight > 0) targetCtx.strokeText(kind.text, cx, cy);
        } else {
          if (fill) targetCtx.fill();
          if (stroke && weight > 0) targetCtx.stroke();
        }
        if (isMaskPass && shape === 'rect' && c + 1 < cols && r + 1 < rows) {
          if (fieldBuf[idx + 1] >= threshold && fieldBuf[idx + cols] >= threshold && fieldBuf[idx + cols + 1] >= threshold) {
            targetCtx.fillRect(cx, cy, stepX, stepY);
          }
        }
        drawn++;
      }
    }
    return drawn;
  }

  function render(frameOrSec = 0, pointerOverride = null) {
    let p = 0;
    let tSec = 0;
    if (typeof frameOrSec === 'object' && frameOrSec !== null) {
      p = clamp(Number(frameOrSec.p ?? frameOrSec.progress ?? 0), 0, 1);
      tSec = frameOrSec.now != null ? Number(frameOrSec.now) * 0.001 : p * cfg.durationSec;
    } else {
      tSec = Number(frameOrSec) || 0;
      p = cfg.durationSec > 0 ? clamp(tSec / cfg.durationSec, 0, 1) : 0;
    }

    const ptr = pointerOverride || pointerState;
    const presetObj = activePresetObj();
    const layers = resolveLayers();
    const groundColor = cfg.ground || presetObj.ground || 'rgb(237, 237, 237)';

    if (!ctx || !canvas) {
      lastStats = { cellsDrawn: 0, layers: layers.length, unionPasses: 0, progress: p };
      return lastStats;
    }

    const pw = canvas.width;
    const ph = canvas.height;
    ctx.save();
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.fillStyle = groundColor;
    ctx.fillRect(0, 0, width, height);

    let totalDrawn = 0;
    let unionPasses = 0;

    for (let li = 0; li < layers.length; li++) {
      const layer = layers[li];
      const size = Math.max(4, Number(layer.size ?? 24));
      const aspect = clamp(Number(layer.aspect ?? 1.0), 0.08, 4.0);
      const gap = Number(layer.gap ?? 2);
      const cellW = Math.max(2, size * aspect);
      const cellH = Math.max(2, size);
      const stepX = Math.max(2, cellW + gap);
      const stepY = Math.max(2, cellH + gap);

      const padX = Number(layer.xOffset ?? 0);
      const padY = Number(layer.yOffset ?? 0);
      const cols = Math.max(2, Math.floor((width + Math.abs(gap)) / stepX));
      const rows = Math.max(2, Math.floor((height + Math.abs(gap)) / stepY));
      const gridW = (cols - 1) * stepX + cellW;
      const gridH = (rows - 1) * stepY + cellH;
      const offX = (width - gridW) * 0.5 + padX;
      const offY = (height - gridH) * 0.5 + padY;

      evaluateScalarField(layer, cols, rows, p, tSec, li);

      ctx.save();
      ctx.globalAlpha = clamp(Number(layer.alpha ?? 1), 0, 1);
      if (layer.blend) ctx.globalCompositeOperation = layer.blend;

      if (layer.union && unionCtx && contourCtx) {
        unionPasses++;
        unionCtx.save();
        unionCtx.setTransform(1, 0, 0, 1, 0, 0);
        unionCtx.globalCompositeOperation = 'source-over';
        unionCtx.clearRect(0, 0, pw, ph);
        unionCtx.setTransform(dpr, 0, 0, dpr, 0, 0);
        totalDrawn += renderLayerCells(unionCtx, layer, cols, rows, stepX, stepY, cellW, cellH, offX, offY, p, li, ptr, true);
        unionCtx.restore();

        const hasStroke = Boolean(layer.stroke) && Number(layer.weight ?? 1.5) > 0;
        const needContour = Boolean(layer.outlineOnly) || hasStroke;

        if (needContour) {
          const rad = Math.max(1, Math.min(5, Math.round(Number(layer.weight ?? 1.8) * dpr)));
          contourCtx.save();
          contourCtx.setTransform(1, 0, 0, 1, 0, 0);
          contourCtx.globalCompositeOperation = 'source-over';
          contourCtx.clearRect(0, 0, pw, ph);
          const offsets = [
            [-rad, 0], [rad, 0], [0, -rad], [0, rad],
            [-rad, -rad], [rad, -rad], [-rad, rad], [rad, rad],
          ];
          if (rad > 2) {
            const half = Math.max(1, Math.round(rad * 0.5));
            offsets.push([-half, 0], [half, 0], [0, -half], [0, half]);
          }
          for (const [ox, oy] of offsets) {
            contourCtx.drawImage(unionCanvas, ox, oy);
          }
          contourCtx.globalCompositeOperation = 'destination-out';
          contourCtx.drawImage(unionCanvas, 0, 0);
          contourCtx.globalCompositeOperation = 'source-in';
          contourCtx.fillStyle = layer.stroke || layer.fill || 'rgb(30, 30, 30)';
          contourCtx.fillRect(0, 0, pw, ph);
          contourCtx.restore();
        }

        if (!layer.outlineOnly && layer.fill) {
          unionCtx.save();
          unionCtx.setTransform(1, 0, 0, 1, 0, 0);
          unionCtx.globalCompositeOperation = 'source-in';
          unionCtx.fillStyle = layer.fill;
          unionCtx.fillRect(0, 0, pw, ph);
          unionCtx.restore();

          ctx.save();
          ctx.setTransform(1, 0, 0, 1, 0, 0);
          ctx.drawImage(unionCanvas, 0, 0);
          ctx.restore();
        }

        if (needContour) {
          ctx.save();
          ctx.setTransform(1, 0, 0, 1, 0, 0);
          ctx.drawImage(contourCanvas, 0, 0);
          ctx.restore();
        }
      } else {
        totalDrawn += renderLayerCells(ctx, layer, cols, rows, stepX, stepY, cellW, cellH, offX, offY, p, li, ptr, false);
      }

      ctx.restore();
    }

    ctx.restore();
    lastStats = { cellsDrawn: totalDrawn, layers: layers.length, unionPasses, progress: p };
    return lastStats;
  }

  function init(essayCtx) {
    if (typeof document !== 'undefined' && canvas && !canvas.parentElement) {
      const host = options.mount || document.querySelector('#stage') || document.body;
      if (host) {
        canvas.style.width = '100%';
        canvas.style.height = '100%';
        canvas.style.display = 'block';
        host.appendChild(canvas);
      }
    }
    if (essayCtx && essayCtx.tokens && essayCtx.tokens.scroll && Number(essayCtx.tokens.scroll.duration) > 0) {
      cfg.durationSec = Number(essayCtx.tokens.scroll.duration);
    }
    const rect = canvas && canvas.parentElement ? canvas.parentElement.getBoundingClientRect() : null;
    resize(rect && rect.width > 0 ? rect.width : width, rect && rect.height > 0 ? rect.height : height);
  }

  function setPreset(name) {
    if (!FIELD_GRID_PRESETS[name]) {
      throw new Error(`Unknown field-grid preset: ${name}`);
    }
    cfg.preset = name;
    cfg.layers = null;
  }

  function setImageSource(img) {
    imageCache = rasterizeImageSource(img);
  }

  function setPointer(nx, ny) {
    if (nx == null || ny == null) {
      pointerState = { x: 0.5, y: 0.5, active: false };
    } else {
      pointerState = { x: clamp(Number(nx), 0, 1), y: clamp(Number(ny), 0, 1), active: true };
    }
  }

  function setSeed(seed) {
    cfg.seed = seed | 0;
  }

  function setOptions(patch = {}) {
    if (patch.preset) setPreset(patch.preset);
    if (patch.seed !== undefined) cfg.seed = patch.seed | 0;
    if (patch.mouseStrength !== undefined) cfg.mouseStrength = clamp(Number(patch.mouseStrength), 0, 1);
    if (patch.ground !== undefined) cfg.ground = patch.ground;
    if (patch.layers !== undefined) cfg.layers = patch.layers;
    if (patch.sourceImage !== undefined) setImageSource(patch.sourceImage);
  }

  function dispose() {
    fieldBuf = new Float32Array(0);
    activeBuf = new Uint8Array(0);
    visitedBuf = new Uint8Array(0);
    bfsQueue = new Int32Array(0);
    compCells = new Int32Array(0);
    imageCache = null;
    if (canvas && canvas.parentElement) canvas.parentElement.removeChild(canvas);
    canvas = null;
    ctx = null;
    unionCanvas = null;
    unionCtx = null;
    contourCanvas = null;
    contourCtx = null;
  }

  resize(width, height);

  return {
    name: 'field-grid',
    canvas,
    init,
    resize,
    render,
    setPreset,
    setImageSource,
    setPointer,
    setSeed,
    setOptions,
    stats: () => ({ ...lastStats }),
    dispose,
  };
}
