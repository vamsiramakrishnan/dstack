/**
 * Atomic Block 11: Kinetic Type Continuity & Projected Label Clearance (ES Module).
 *
 * Ports Cinetic v3's `SharedText` / `alternates` stationary-baseline exchange logic and
 * `motion.quad_gap` convex Separating Axis Theorem (SAT) signed separation test to browser/3D
 * scenes so titles stay anchored across cuts and 3D callout labels never collide silently.
 */

export function sharedBaselineDiff(fromText, toText) {
  const a = String(fromText || "").trim();
  const b = String(toText || "").trim();
  // Find longest shared word-aligned anchor substring between successive headlines.
  const aWords = a.split(/\s+/);
  const bWords = b.split(/\s+/);
  let best = { len: 0, aStart: 0, bStart: 0 };
  for (let i = 0; i < aWords.length; i++) {
    for (let j = 0; j < bWords.length; j++) {
      let k = 0;
      while (i + k < aWords.length && j + k < bWords.length && aWords[i + k] === bWords[j + k]) {
        k++;
      }
      if (k > best.len) best = { len: k, aStart: i, bStart: j };
    }
  }
  if (best.len === 0) {
    return { shared: "", leavingLeft: a, leavingRight: "", enteringLeft: b, enteringRight: "" };
  }
  return {
    shared: aWords.slice(best.aStart, best.aStart + best.len).join(" "),
    leavingLeft: aWords.slice(0, best.aStart).join(" "),
    leavingRight: aWords.slice(best.aStart + best.len).join(" "),
    enteringLeft: bWords.slice(0, best.bStart).join(" "),
    enteringRight: bWords.slice(best.bStart + best.len).join(" "),
  };
}

function projectPoly(pts, ax, ay) {
  let lo = Infinity;
  let hi = -Infinity;
  for (const [x, y] of pts) {
    const p = x * ax + y * ay;
    if (p < lo) lo = p;
    if (p > hi) hi = p;
  }
  return [lo, hi];
}

function distPointSeg(px, py, ax, ay, bx, by) {
  const dx = bx - ax;
  const dy = by - ay;
  const len2 = dx * dx + dy * dy;
  const t = len2 > 1e-12 ? Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / len2)) : 0;
  const cx = ax + t * dx;
  const cy = ay + t * dy;
  return Math.hypot(px - cx, py - cy);
}

// Signed separation in pixels between two convex 2D quads/polygons (e.g. projected 3D label cards).
// Positive = clear gap in px; negative = penetration depth in px.
export function quadGap2D(polyA, polyB) {
  const axes = [];
  for (const poly of [polyA, polyB]) {
    for (let i = 0; i < poly.length; i++) {
      const [x1, y1] = poly[i];
      const [x2, y2] = poly[(i + 1) % poly.length];
      const ex = x2 - x1;
      const ey = y2 - y1;
      const len = Math.hypot(ex, ey);
      if (len > 1e-9) axes.push([-ey / len, ex / len]);
    }
  }
  let maxGap = -Infinity;
  for (const [ax, ay] of axes) {
    const [a0, a1] = projectPoly(polyA, ax, ay);
    const [b0, b1] = projectPoly(polyB, ax, ay);
    const gap = Math.max(b0 - a1, a0 - b1);
    if (gap > maxGap) maxGap = gap;
  }
  if (maxGap <= 0) return maxGap; // overlapping: negative penetration depth

  // Separated: exact Euclidean distance between convex hulls is min vertex-to-edge distance.
  let minDist = Infinity;
  for (const [px, py] of polyA) {
    for (let j = 0; j < polyB.length; j++) {
      const [bx1, by1] = polyB[j];
      const [bx2, by2] = polyB[(j + 1) % polyB.length];
      minDist = Math.min(minDist, distPointSeg(px, py, bx1, by1, bx2, by2));
    }
  }
  for (const [px, py] of polyB) {
    for (let j = 0; j < polyA.length; j++) {
      const [ax1, ay1] = polyA[j];
      const [ax2, ay2] = polyA[(j + 1) % polyA.length];
      minDist = Math.min(minDist, distPointSeg(px, py, ax1, ay1, ax2, ay2));
    }
  }
  return minDist;
}
