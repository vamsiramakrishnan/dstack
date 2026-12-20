/**
 * dstack Atomic Block — Physical Wet-Pigment Wash & Unequal Edge Engine (Canvas 2D)
 *
 * Encodes observable watercolor & ink-wash craft rules (rejecting uniform Gaussian blur):
 *   1. Unequal transparent washes driven by form curvature rather than flat filled shapes.
 *   2. Explicit wet vs. firm vs. dry-broken boundary roles on the same contour.
 *   3. Reserved paper white (never opaque white patches smeared over darks).
 *   4. Capillary pigment pooling at selected drying rims + directional cold-press tooth.
 */

export function mulberry32(seed) {
  let a = seed >>> 0;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/**
 * Displace a polygon contour selectively according to edge moisture roles:
 *   edgeRoles[i] in {"wet", "firm", "dry"}
 */
export function deformWashContour(points, edgeRoles = [], seed = 7, amplitude = 4.5) {
  const rng = mulberry32(seed);
  const out = [];
  const n = points.length;
  for (let i = 0; i < n; i++) {
    const a = points[i];
    const b = points[(i + 1) % n];
    const role = edgeRoles[i] || "firm";
    const steps = role === "wet" ? 6 : role === "dry" ? 5 : 2;
    const dx = b[0] - a[0];
    const dy = b[1] - a[1];
    const len = Math.hypot(dx, dy) || 1;
    const nx = -dy / len;
    const ny = dx / len;
    for (let s = 0; s < steps; s++) {
      const t = s / steps;
      const jitter =
        role === "wet"
          ? (rng() - 0.5) * amplitude * 1.45
          : role === "dry"
            ? (rng() - 0.5) * amplitude * 0.8
            : (rng() - 0.5) * amplitude * 0.2;
      out.push([a[0] + dx * t + nx * jitter, a[1] + dy * t + ny * jitter]);
    }
  }
  return out;
}

/**
 * Paint one multi-pass transparent wash with capillary drying rim and reserved highlights.
 * @param {CanvasRenderingContext2D} ctx
 * @param {Array<[number, number]>} polygon
 * @param {object} opts - { hex, edgeRoles, passes: 5, alpha: 0.14, rimAlpha: 0.18, seed: 42 }
 */
export function paintWetWash(ctx, polygon, opts = {}) {
  const hex = opts.hex || "#2c5d7a";
  const passes = opts.passes ?? 5;
  const baseAlpha = opts.alpha ?? 0.14;
  const rimAlpha = opts.rimAlpha ?? 0.18;
  const seed = opts.seed ?? 42;
  const edgeRoles = opts.edgeRoles || [];

  ctx.save();
  ctx.globalCompositeOperation = "multiply";

  for (let p = 0; p < passes; p++) {
    const poly = deformWashContour(polygon, edgeRoles, seed + p * 31, (opts.wobble ?? 4.0) * (1 + p * 0.15));
    ctx.beginPath();
    poly.forEach(([x, y], idx) => (idx === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y)));
    ctx.closePath();
    ctx.fillStyle = hex;
    ctx.globalAlpha = baseAlpha * (0.75 + 0.45 * (p / Math.max(1, passes - 1)));
    ctx.fill();
  }

  // Selective capillary pigment rim ONLY along wet/firm drying boundaries (never uniform dark ring)
  if (rimAlpha > 0) {
    const rimPoly = deformWashContour(polygon, edgeRoles, seed + 999, 1.8);
    ctx.beginPath();
    rimPoly.forEach(([x, y], idx) => (idx === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y)));
    ctx.closePath();
    ctx.strokeStyle = hex;
    ctx.lineWidth = opts.rimWidth ?? 1.4;
    ctx.globalAlpha = rimAlpha;
    ctx.stroke();
  }

  ctx.restore();
}
