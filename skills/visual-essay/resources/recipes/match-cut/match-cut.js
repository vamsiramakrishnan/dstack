// Recipe: match-cut (Zero-dependency pure 2D Canvas geometric match-cut plate layer)
// Plugs directly into createEssay({ layers }) using ONLY frame.p / frame.now.
// Pure deterministic mulberry32 PRNG; strictly clock-driven without internal loops or direct scroll reads.

export const MATCH_CUT_ANCHOR_MODES = Object.freeze(['circle', 'horizon', 'axis', 'bbox']);
export const MATCH_CUT_CURVES = Object.freeze(['constant', 'accelerate', 'decelerate', 'pulse']);

function clamp(v, lo, hi) {
  return v < lo ? lo : v > hi ? hi : v;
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

export function buildCutSchedule(count, durationSec = 5.0, fps = 24, curve = 'accelerate') {
  const n = Math.max(1, Math.floor(Number(count) || 1));
  const dur = Number(durationSec) > 0 ? Number(durationSec) : 5.0;
  const rate = Math.max(1, Math.floor(Number(fps) || 24));
  const mode = MATCH_CUT_CURVES.includes(curve) ? curve : 'accelerate';
  const totalFrames = Math.max(1, Math.round(dur * rate));

  const weights = [];
  let wSum = 0;
  for (let i = 0; i < n; i++) {
    const u = n > 1 ? i / (n - 1) : 0;
    let w = 1.0;
    if (mode === 'accelerate') w = 2.6 * Math.pow(1 - u, 1.45) + 0.35;
    else if (mode === 'decelerate') w = 2.6 * Math.pow(u, 1.45) + 0.35;
    else if (mode === 'pulse') w = 0.55 + 0.95 * (0.5 + 0.5 * Math.cos(2 * Math.PI * u));
    weights.push(w);
    wSum += w;
  }

  const norm = weights.map((w) => w / (wSum || 1));
  const counts = new Array(n).fill(totalFrames >= n ? 1 : 0);
  const rem = totalFrames >= n ? totalFrames - n : totalFrames;
  const raw = norm.map((nw) => rem * nw);
  const floors = raw.map((x) => Math.floor(x));
  const left = rem - floors.reduce((a, b) => a + b, 0);
  const order = raw
    .map((x, idx) => ({ idx, frac: x - floors[idx] }))
    .sort((a, b) => b.frac - a.frac || a.idx - b.idx);
  for (let k = 0; k < left; k++) floors[order[k].idx] += 1;
  for (let i = 0; i < n; i++) counts[i] += floors[i];

  const cuts = [];
  let cursor = 0;
  for (let i = 0; i < n; i++) {
    const sf = cursor;
    const ef = i === n - 1 ? totalFrames : cursor + counts[i];
    cursor = ef;
    const pStart = sf / totalFrames;
    const pEnd = i === n - 1 ? 1.0 : ef / totalFrames;
    const sSec = pStart * dur;
    const eSec = i === n - 1 ? dur : pEnd * dur;
    cuts.push({
      index: i,
      start_sec: Number(sSec.toFixed(6)),
      end_sec: Number(eSec.toFixed(6)),
      dur_sec: Number(Math.max(0, eSec - sSec).toFixed(6)),
      start_frame: sf,
      end_frame: ef,
      p_start: Number(pStart.toFixed(6)),
      p_end: Number(pEnd.toFixed(6)),
    });
  }
  return cuts;
}

const FALLBACK_SPECIMENS = [
  { title: 'Planispheric Astrolabe', tone: 'rgb(200, 158, 85)', rim: 'rgb(66, 47, 20)', bg: 'rgb(239, 228, 209)', spokes: 12 },
  { title: 'Lunar Crater Plate', tone: 'rgb(158, 154, 144)', rim: 'rgb(44, 44, 48)', bg: 'rgb(232, 227, 218)', spokes: 8 },
  { title: 'Botanical Cross-Section', tone: 'rgb(215, 139, 50)', rim: 'rgb(91, 55, 22)', bg: 'rgb(243, 237, 224)', spokes: 10 },
  { title: 'Silver Denarius Obverse', tone: 'rgb(179, 175, 166)', rim: 'rgb(60, 58, 54)', bg: 'rgb(234, 226, 212)', spokes: 16 },
  { title: 'Portolan Compass Rose', tone: 'rgb(180, 64, 42)', rim: 'rgb(32, 45, 59)', bg: 'rgb(240, 230, 210)', spokes: 16 },
  { title: 'Solar Eclipse Corona', tone: 'rgb(20, 21, 26)', rim: 'rgb(228, 183, 104)', bg: 'rgb(32, 33, 39)', spokes: 24 },
  { title: 'Marine Chronometer Dial', tone: 'rgb(245, 241, 231)', rim: 'rgb(34, 59, 94)', bg: 'rgb(235, 225, 207)', spokes: 12 },
  { title: 'Pantheon Coffered Oculus', tone: 'rgb(207, 217, 221)', rim: 'rgb(51, 43, 34)', bg: 'rgb(230, 220, 201)', spokes: 20 },
];

function createCottonGrainCanvas(seed) {
  if (typeof document === 'undefined') return null;
  const c = document.createElement('canvas');
  c.width = 96;
  c.height = 96;
  const g = c.getContext('2d');
  if (!g) return null;
  const rnd = mulberry32(seed | 0);
  const img = g.createImageData(96, 96);
  for (let i = 0; i < 96 * 96; i++) {
    const lum = clamp(Math.round(234 + (rnd() - 0.5) * 16), 0, 255);
    const off = i * 4;
    img.data[off] = lum;
    img.data[off + 1] = Math.max(0, lum - 3);
    img.data[off + 2] = Math.max(0, lum - 8);
    img.data[off + 3] = 22;
  }
  g.putImageData(img, 0, 0);
  return c;
}

function resolveDrawable(entry) {
  if (!entry) return null;
  const candidate = entry.image || entry.drawable || entry;
  if (typeof candidate === 'string') return null;
  const iw = candidate.naturalWidth || candidate.videoWidth || candidate.width || 0;
  const ih = candidate.naturalHeight || candidate.videoHeight || candidate.height || 0;
  if (iw > 0 && ih > 0) return candidate;
  return null;
}

function drawFallbackSpecimen(ctx, cx, cy, R, idx, anchorMode, seed) {
  const spec = FALLBACK_SPECIMENS[idx % FALLBACK_SPECIMENS.length];
  const rnd = mulberry32((seed + idx * 7919) | 0);

  if (anchorMode === 'horizon') {
    // Architectural horizon study locked strictly at cy
    const half = R * 1.9;
    ctx.fillStyle = spec.bg;
    ctx.fillRect(cx - half, cy - half, half * 2, half);
    ctx.fillStyle = spec.tone;
    ctx.fillRect(cx - half, cy, half * 2, half);
    ctx.beginPath();
    ctx.moveTo(cx - half, cy);
    ctx.lineTo(cx + half, cy);
    ctx.lineWidth = 2;
    ctx.strokeStyle = spec.rim;
    ctx.stroke();
    return;
  }

  if (anchorMode === 'axis') {
    // Axial specimen spindle locked vertically through (cx, cy)
    ctx.save();
    ctx.beginPath();
    ctx.moveTo(cx, cy - R * 1.25);
    ctx.lineTo(cx + R * 0.34, cy);
    ctx.lineTo(cx, cy + R * 1.25);
    ctx.lineTo(cx - R * 0.34, cy);
    ctx.closePath();
    ctx.fillStyle = spec.tone;
    ctx.fill();
    ctx.lineWidth = 2;
    ctx.strokeStyle = spec.rim;
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(cx, cy - R * 1.35);
    ctx.lineTo(cx, cy + R * 1.35);
    ctx.lineWidth = 1.2;
    ctx.stroke();
    ctx.restore();
    return;
  }

  // Default circular / bbox archival plate locked strictly to (cx, cy, R)
  ctx.save();
  ctx.beginPath();
  ctx.arc(cx, cy, R, 0, Math.PI * 2);
  ctx.fillStyle = spec.tone;
  ctx.fill();
  ctx.lineWidth = 2.2;
  ctx.strokeStyle = spec.rim;
  ctx.stroke();

  ctx.beginPath();
  ctx.arc(cx, cy, R * 0.84, 0, Math.PI * 2);
  ctx.lineWidth = 1.1;
  ctx.strokeStyle = spec.rim;
  ctx.stroke();

  for (let s = 0; s < spec.spokes; s++) {
    const a = (s / spec.spokes) * Math.PI * 2;
    const inner = s % 2 === 0 ? R * 0.18 : R * 0.52;
    ctx.beginPath();
    ctx.moveTo(cx + Math.cos(a) * inner, cy + Math.sin(a) * inner);
    ctx.lineTo(cx + Math.cos(a) * R * 0.84, cy + Math.sin(a) * R * 0.84);
    ctx.lineWidth = s % 2 === 0 ? 1.2 : 0.7;
    ctx.strokeStyle = spec.rim;
    ctx.stroke();
  }

  for (let d = 0; d < 6; d++) {
    const a = rnd() * Math.PI * 2;
    const dist = R * (0.24 + rnd() * 0.45);
    ctx.beginPath();
    ctx.arc(cx + Math.cos(a) * dist, cy + Math.sin(a) * dist, R * 0.04, 0, Math.PI * 2);
    ctx.fillStyle = spec.rim;
    ctx.fill();
  }

  ctx.beginPath();
  ctx.arc(cx, cy, R * 0.1, 0, Math.PI * 2);
  ctx.fillStyle = spec.bg;
  ctx.fill();
  ctx.lineWidth = 1.4;
  ctx.strokeStyle = spec.rim;
  ctx.stroke();
  ctx.restore();
}

function drawReticle(ctx, cx, cy, R, plateW, plateH, anchorMode, color) {
  ctx.save();
  ctx.strokeStyle = color;
  ctx.fillStyle = color;

  if (anchorMode === 'horizon') {
    ctx.lineWidth = 1.4;
    ctx.setLineDash([7, 5]);
    ctx.beginPath();
    ctx.moveTo(cx - plateW * 0.56, cy);
    ctx.lineTo(cx + plateW * 0.56, cy);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.beginPath();
    ctx.arc(cx, cy, 3.5, 0, Math.PI * 2);
    ctx.stroke();
  } else if (anchorMode === 'axis') {
    ctx.lineWidth = 1.4;
    ctx.setLineDash([7, 5]);
    ctx.beginPath();
    ctx.moveTo(cx, cy - plateH * 0.54);
    ctx.lineTo(cx, cy + plateH * 0.54);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.beginPath();
    ctx.arc(cx, cy, 4, 0, Math.PI * 2);
    ctx.stroke();
  } else if (anchorMode === 'bbox') {
    ctx.lineWidth = 1.4;
    ctx.setLineDash([6, 4]);
    ctx.strokeRect(cx - R, cy - R, R * 2, R * 2);
    ctx.setLineDash([]);
    ctx.beginPath();
    ctx.moveTo(cx - 10, cy);
    ctx.lineTo(cx + 10, cy);
    ctx.moveTo(cx, cy - 10);
    ctx.lineTo(cx, cy + 10);
    ctx.stroke();
  } else {
    ctx.lineWidth = 1.4;
    ctx.setLineDash([7, 5]);
    ctx.beginPath();
    ctx.arc(cx, cy, R, 0, Math.PI * 2);
    ctx.stroke();
    ctx.setLineDash([]);
    const arm = Math.max(8, R * 0.11);
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(cx - arm, cy);
    ctx.lineTo(cx + arm, cy);
    ctx.moveTo(cx, cy - arm);
    ctx.lineTo(cx, cy + arm);
    ctx.stroke();
  }
  ctx.restore();
}

export function createMatchCutLayer(options = {}) {
  const cfg = {
    anchorMode: MATCH_CUT_ANCHOR_MODES.includes(options.anchorMode) ? options.anchorMode : 'circle',
    curve: MATCH_CUT_CURVES.includes(options.curve) ? options.curve : 'accelerate',
    durationSec: Number(options.durationSec) > 0 ? Number(options.durationSec) : 8.0,
    fps: Math.max(1, Math.floor(Number(options.fps) || 24)),
    showReticle: options.showReticle !== false,
    reticleColor: options.reticleColor || 'rgba(191, 73, 43, 0.82)',
    ground: options.ground || 'rgb(241, 232, 217)',
    ink: options.ink || 'rgb(36, 30, 25)',
    seed: Number.isFinite(options.seed) ? (options.seed | 0) : 156804,
    targetAnchor: {
      cx: Number(options.targetAnchor?.cx ?? 0.5),
      cy: Number(options.targetAnchor?.cy ?? 0.5),
      r: Number(options.targetAnchor?.r ?? 0.28),
      horizon_y: Number(options.targetAnchor?.horizon_y ?? 0.5),
    },
    baseUrl: typeof options.baseUrl === 'string' ? options.baseUrl : '',
    showCaption: options.showCaption !== false,
  };

  let canvas = options.canvas || (typeof document !== 'undefined' ? document.createElement('canvas') : null);
  let ctx = canvas ? canvas.getContext('2d') : null;
  let grainCanvas = createCottonGrainCanvas(cfg.seed);

  let width = Number(options.width) || 960;
  let height = Number(options.height) || 540;
  let dpr = 1;

  let frames = Array.isArray(options.frames) ? options.frames.slice() : [];
  let loadedImages = [];
  let scheduleCuts = [];
  let lastStats = {
    cutIndex: 0,
    cutCount: 0,
    progress: 0,
    anchorMode: cfg.anchorMode,
    curve: cfg.curve,
  };

  function hydrateSchedule(sched) {
    if (sched && Array.isArray(sched.cuts) && sched.cuts.length > 0) {
      scheduleCuts = sched.cuts.map((c, idx) => ({
        index: idx,
        ...c,
        p_start: Number(c.p_start ?? idx / sched.cuts.length),
        p_end: Number(c.p_end ?? (idx + 1) / sched.cuts.length),
      }));
      if (Number(sched.duration_sec) > 0) cfg.durationSec = Number(sched.duration_sec);
      if (sched.mode && MATCH_CUT_ANCHOR_MODES.includes(sched.mode)) cfg.anchorMode = sched.mode;
      if (sched.curve && MATCH_CUT_CURVES.includes(sched.curve)) cfg.curve = sched.curve;
      if (sched.target_anchor && typeof sched.target_anchor === 'object') {
        cfg.targetAnchor = { ...cfg.targetAnchor, ...sched.target_anchor };
      }
      if (frames.length === 0 && typeof Image !== 'undefined') {
        const prefix = cfg.baseUrl ? cfg.baseUrl.replace(/\/?$/, '/') : '';
        loadedImages = scheduleCuts.map((c) => {
          const src = c.url || (c.file ? prefix + c.file : '');
          if (!src) return null;
          const im = new Image();
          im.src = src;
          return im;
        });
      }
    } else if (Array.isArray(sched) && sched.length > 0) {
      scheduleCuts = sched.slice();
    } else {
      const count = frames.length > 0 ? frames.length : FALLBACK_SPECIMENS.length;
      scheduleCuts = buildCutSchedule(count, cfg.durationSec, cfg.fps, cfg.curve);
    }
  }

  function hydrateFrames(nextFrames) {
    frames = Array.isArray(nextFrames) ? nextFrames.slice() : [];
    loadedImages = frames.map((item) => {
      if (typeof item === 'string' && typeof Image !== 'undefined') {
        const im = new Image();
        im.src = item;
        return im;
      }
      if (item && typeof item.url === 'string' && !item.image && typeof Image !== 'undefined') {
        const im = new Image();
        im.src = item.url;
        return im;
      }
      return resolveDrawable(item);
    });
  }

  hydrateFrames(frames);
  hydrateSchedule(options.schedule || null);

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
  }

  function resolveCut(p) {
    const cuts = scheduleCuts.length > 0
      ? scheduleCuts
      : buildCutSchedule(frames.length || FALLBACK_SPECIMENS.length, cfg.durationSec, cfg.fps, cfg.curve);
    const clamped = clamp(p, 0, 1);
    for (let i = 0; i < cuts.length; i++) {
      const c = cuts[i];
      if (clamped < c.p_end || i === cuts.length - 1) {
        const span = Math.max(1e-5, c.p_end - c.p_start);
        return {
          cut: c,
          index: i,
          count: cuts.length,
          localP: clamp((clamped - c.p_start) / span, 0, 1),
        };
      }
    }
    return { cut: cuts[0], index: 0, count: cuts.length, localP: 0 };
  }

  function render(frameOrSec = 0) {
    let p = 0;
    if (typeof frameOrSec === 'object' && frameOrSec !== null) {
      if (frameOrSec.p != null) p = clamp(Number(frameOrSec.p), 0, 1);
      else if (frameOrSec.progress != null) p = clamp(Number(frameOrSec.progress), 0, 1);
      else if (frameOrSec.now != null) p = clamp((Number(frameOrSec.now) * 0.001) / cfg.durationSec, 0, 1);
    } else {
      const tSec = Number(frameOrSec) || 0;
      p = cfg.durationSec > 0 ? clamp(tSec / cfg.durationSec, 0, 1) : 0;
    }

    const active = resolveCut(p);
    lastStats = {
      index: active.index,
      cutIndex: active.index,
      cutCount: active.count,
      progress: p,
      anchorMode: cfg.anchorMode,
      curve: cfg.curve,
    };

    if (!ctx || !canvas) return lastStats;

    ctx.save();
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const spec = FALLBACK_SPECIMENS[active.index % FALLBACK_SPECIMENS.length];
    const plateBg = active.cut.matte_hex || spec.bg || cfg.ground;
    ctx.fillStyle = cfg.ground;
    ctx.fillRect(0, 0, width, height);

    if (grainCanvas) {
      const pat = ctx.createPattern(grainCanvas, 'repeat');
      if (pat) {
        ctx.fillStyle = pat;
        ctx.fillRect(0, 0, width, height);
      }
    }

    const plateSize = Math.round(Math.min(width * 0.72, height * 0.72));
    const px0 = Math.round((width - plateSize) * 0.5);
    const py0 = Math.round((height - plateSize) * 0.5);
    const cx = px0 + cfg.targetAnchor.cx * plateSize;
    const cy = py0 + (cfg.anchorMode === 'horizon' ? cfg.targetAnchor.horizon_y : cfg.targetAnchor.cy) * plateSize;
    const R = cfg.targetAnchor.r * plateSize;

    ctx.save();
    ctx.fillStyle = plateBg;
    ctx.fillRect(px0, py0, plateSize, plateSize);
    ctx.beginPath();
    ctx.rect(px0, py0, plateSize, plateSize);
    ctx.clip();

    const drawable = resolveDrawable(loadedImages[active.index] || frames[active.index]);
    if (drawable) {
      ctx.drawImage(drawable, px0, py0, plateSize, plateSize);
    } else {
      const microScale = 1.0 + (active.localP - 0.5) * 0.012;
      ctx.save();
      ctx.translate(cx, cy);
      ctx.scale(microScale, microScale);
      ctx.translate(-cx, -cy);
      drawFallbackSpecimen(ctx, cx, cy, R, active.index, cfg.anchorMode, cfg.seed);
      ctx.restore();
    }
    ctx.restore();

    ctx.strokeStyle = 'rgba(36, 30, 25, 0.16)';
    ctx.lineWidth = 1;
    ctx.strokeRect(px0 + 0.5, py0 + 0.5, plateSize - 1, plateSize - 1);

    if (cfg.showReticle) {
      drawReticle(ctx, cx, cy, R, plateSize, plateSize, cfg.anchorMode, cfg.reticleColor);
    }

    if (cfg.showCaption) {
      const label = (active.cut.title || frames[active.index]?.title || spec.title || '').toUpperCase();
      ctx.fillStyle = cfg.ink;
      ctx.font = '500 11px Georgia, serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'top';
      ctx.fillText(
        `PLATE ${String(active.index + 1).padStart(2, '0')}/${String(active.count).padStart(2, '0')} · ${label}`,
        width * 0.5,
        Math.min(height - 20, py0 + plateSize + 14)
      );
    }

    ctx.restore();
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

  function setSchedule(schedule) {
    hydrateSchedule(schedule);
  }

  function setFrames(nextFrames) {
    hydrateFrames(nextFrames);
    if (!options.schedule) {
      hydrateSchedule(null);
    }
  }

  function setAnchorMode(mode) {
    if (!MATCH_CUT_ANCHOR_MODES.includes(mode)) {
      throw new Error(`Unknown match-cut anchor mode: ${mode}`);
    }
    cfg.anchorMode = mode;
  }

  function setCurve(curve) {
    if (!MATCH_CUT_CURVES.includes(curve)) {
      throw new Error(`Unknown match-cut curve: ${curve}`);
    }
    cfg.curve = curve;
    const count = scheduleCuts.length || frames.length || FALLBACK_SPECIMENS.length;
    scheduleCuts = buildCutSchedule(count, cfg.durationSec, cfg.fps, cfg.curve);
  }

  function setShowReticle(on) {
    cfg.showReticle = Boolean(on);
  }

  function setOptions(patch = {}) {
    if (patch.anchorMode !== undefined) setAnchorMode(patch.anchorMode);
    if (patch.curve !== undefined) setCurve(patch.curve);
    if (patch.showReticle !== undefined) setShowReticle(patch.showReticle);
    if (patch.reticleColor !== undefined) cfg.reticleColor = patch.reticleColor;
    if (patch.ground !== undefined) cfg.ground = patch.ground;
    if (patch.frames !== undefined) setFrames(patch.frames);
    if (patch.schedule !== undefined) setSchedule(patch.schedule);
  }

  function dispose() {
    loadedImages = [];
    frames = [];
    scheduleCuts = [];
    if (canvas && canvas.parentElement) canvas.parentElement.removeChild(canvas);
    canvas = null;
    ctx = null;
    grainCanvas = null;
  }

  resize(width, height);

  return {
    name: 'match-cut',
    canvas,
    init,
    resize,
    render,
    setSchedule,
    setFrames,
    setAnchorMode,
    setCurve,
    setShowReticle,
    setOptions,
    stats: () => ({ ...lastStats }),
    dispose,
  };
}
