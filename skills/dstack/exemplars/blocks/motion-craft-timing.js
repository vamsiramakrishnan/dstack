// Borrowable atomic block: motion-craft-timing.js
// Tactile animation physics: on-twos 12fps boil, anticipation/overshoot curves,
// grease-pencil rings, highlighter swipes, torn archival newsprint cards, and 35mm grain.

export function clamp01(x) {
  return x < 0 ? 0 : x > 1 ? 1 : x;
}

export function onTwos(t, fps = 12) {
  return Math.floor(t * fps) / fps;
}

export function boilHash(step, seed = 1) {
  const x = Math.sin(step * 127.1 + seed * 311.7) * 43758.5453123;
  return x - Math.floor(x);
}

export function boilJitter(t, seed = 1, amp = 1.2, fps = 12) {
  const step = Math.floor(t * fps);
  return {
    dx: (boilHash(step, seed) - 0.5) * 2 * amp,
    dy: (boilHash(step, seed + 17) - 0.5) * 2 * amp,
    rot: (boilHash(step, seed + 31) - 0.5) * 0.008 * amp,
  };
}

export function easeOutExpo(u) {
  const c = clamp01(u);
  return c === 1 ? 1 : 1 - Math.pow(2, -10 * c);
}

export function easeOutBack(u, overshoot = 1.45) {
  const c = clamp01(u);
  const c3 = overshoot + 1;
  return 1 + c3 * Math.pow(c - 1, 3) + overshoot * Math.pow(c - 1, 2);
}

export function easeInOutCubic(u) {
  const c = clamp01(u);
  return c < 0.5 ? 4 * c * c * c : 1 - Math.pow(-2 * c + 2, 3) / 2;
}

export function staggerProgress(t, start, dur, index = 0, gap = 0.09) {
  return clamp01((t - (start + index * gap)) / Math.max(0.001, dur));
}

// Hand-drawn grease-pencil ring with 12fps organic boil and natural stroke overlap.
export function drawGreasePencilRing(ctx, cx, cy, rx, ry, progress, t, {
  color = "#1d5b8c",
  lineWidth = 5.5,
  seed = 7,
  alpha = 0.88,
} = {}) {
  const p = clamp01(progress);
  if (p <= 0.002) return;
  const step = Math.floor(t * 12);
  const totalAngle = Math.PI * 2.14 * p;
  const segments = Math.max(8, Math.floor(68 * p));
  ctx.save();
  ctx.globalCompositeOperation = "multiply";
  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  for (let pass = 0; pass < 2; pass++) {
    ctx.beginPath();
    for (let i = 0; i <= segments; i++) {
      const f = i / segments;
      const ang = -Math.PI * 0.65 + totalAngle * f;
      const wob = (boilHash(step + i * 3 + pass * 19, seed) - 0.5) * 3.8;
      const rShift = 1 + 0.045 * Math.sin(ang * 2.3 + seed) + wob / Math.max(24, rx);
      const x = cx + Math.cos(ang) * rx * rShift + pass * 1.4;
      const y = cy + Math.sin(ang) * ry * rShift - pass * 0.9;
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }
    ctx.strokeStyle = color;
    ctx.globalAlpha = pass === 0 ? alpha : alpha * 0.42;
    ctx.lineWidth = pass === 0 ? lineWidth : lineWidth * 0.55;
    ctx.stroke();
  }
  ctx.restore();
}

// Translucent editorial highlighter swipe (multiply blend so paper grain shows through).
export function drawHighlighterSwipe(ctx, x, y, w, h, progress, t, {
  color = "rgba(232, 188, 56, 0.58)",
  seed = 3,
} = {}) {
  const p = easeOutExpo(progress);
  if (p <= 0.002) return;
  const j = boilJitter(t, seed, 0.9, 12);
  ctx.save();
  ctx.globalCompositeOperation = "multiply";
  ctx.fillStyle = color;
  ctx.beginPath();
  ctx.moveTo(x + j.dx, y + 2 + j.dy);
  ctx.lineTo(x + w * p + j.dx, y - 1.5 + j.dy);
  ctx.lineTo(x + w * p - 5 + j.dx, y + h + 1.5 + j.dy);
  ctx.lineTo(x - 4 + j.dx, y + h - 1 + j.dy);
  ctx.closePath();
  ctx.fill();
  ctx.restore();
}

// Torn-edge archival newsprint card with realistic directional drop shadow.
export function drawTornNewsprintCard(ctx, x, y, w, h, {
  tilt = -0.018,
  paperColor = "#f4ecdc",
  edgeColor = "#cfc3aa",
  seed = 11,
  shadowBlur = 24,
  shadowOffsetY = 14,
} = {}) {
  ctx.save();
  ctx.translate(x + w / 2, y + h / 2);
  ctx.rotate(tilt);
  const hw = w / 2;
  const hh = h / 2;

  const traceDeckle = () => {
    ctx.beginPath();
    ctx.moveTo(-hw, -hh);
    const stepsX = 28;
    const stepsY = 16;
    for (let i = 1; i <= stepsX; i++) {
      const f = i / stepsX;
      const tear = (boilHash(i, seed) - 0.5) * 3.2;
      ctx.lineTo(-hw + w * f, -hh + tear);
    }
    for (let i = 1; i <= stepsY; i++) {
      const f = i / stepsY;
      const tear = (boilHash(i, seed + 5) - 0.5) * 3.8;
      ctx.lineTo(hw + tear, -hh + h * f);
    }
    for (let i = 1; i <= stepsX; i++) {
      const f = i / stepsX;
      const tear = (boilHash(i, seed + 9) - 0.5) * 4.5;
      ctx.lineTo(hw - w * f, hh + tear);
    }
    for (let i = 1; i <= stepsY; i++) {
      const f = i / stepsY;
      const tear = (boilHash(i, seed + 13) - 0.5) * 3.6;
      ctx.lineTo(-hw + tear, hh - h * f);
    }
    ctx.closePath();
  };

  ctx.shadowColor = "rgba(28, 20, 12, 0.34)";
  ctx.shadowBlur = shadowBlur;
  ctx.shadowOffsetX = 6;
  ctx.shadowOffsetY = shadowOffsetY;
  traceDeckle();
  ctx.fillStyle = paperColor;
  ctx.fill();

  ctx.shadowColor = "transparent";
  ctx.strokeStyle = edgeColor;
  ctx.lineWidth = 1.25;
  ctx.stroke();
  ctx.restore();
}
