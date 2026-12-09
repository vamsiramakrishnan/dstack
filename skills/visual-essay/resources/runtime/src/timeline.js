// RUNTIME of visual-essay (copied by `essay.mjs init`). The skill owns this file; the layers are yours.
// A master timeline that is a pure function of progress: seek(p) always gives the same frame.
// Times and durations are timeline seconds. Easings are tokens: four numbers, or 'linear'.

// cubic-bezier(x1, y1, x2, y2), solved for x by Newton iteration with a bisection fallback.
export function bezier([x1, y1, x2, y2]) {
  const ax = 3 * x1 - 3 * x2 + 1;
  const bx = -6 * x1 + 3 * x2;
  const cx = 3 * x1;
  const ay = 3 * y1 - 3 * y2 + 1;
  const by = -6 * y1 + 3 * y2;
  const cy = 3 * y1;
  const fx = (t) => ((ax * t + bx) * t + cx) * t;
  const fy = (t) => ((ay * t + by) * t + cy) * t;
  const dx = (t) => (3 * ax * t + 2 * bx) * t + cx;
  return (x) => {
    if (x <= 0) return 0;
    if (x >= 1) return 1;
    let t = x;
    for (let i = 0; i < 8; i++) {
      const err = fx(t) - x;
      if (Math.abs(err) < 1e-6) return fy(t);
      const d = dx(t);
      if (Math.abs(d) < 1e-6) break;
      t -= err / d;
    }
    let lo = 0;
    let hi = 1;
    t = x;
    for (let i = 0; i < 30; i++) {
      const v = fx(t);
      if (Math.abs(v - x) < 1e-6) break;
      if (v < x) lo = t; else hi = t;
      t = (lo + hi) / 2;
    }
    return fy(t);
  };
}

export class Timeline {
  constructor(length) {
    this.length = length;
    this.tracks = [];
  }

  // A track owns one property. Its keys run in time order: { at, duration, ease, to }.
  // The value before the first key is `from`. Between keys the last finished value holds.
  track(from, keys, apply) {
    this.tracks.push({ from, apply, keys: keys.map((k) => ({ ...k, fn: typeof k.ease === 'string' ? (t) => t : bezier(k.ease) })) });
    return this;
  }

  seek(progress) {
    const time = Math.min(Math.max(progress, 0), 1) * this.length;
    for (const tr of this.tracks) {
      let value = tr.from;
      for (const k of tr.keys) {
        if (time < k.at) break;
        const t = Math.min((time - k.at) / k.duration, 1);
        value += (k.to - value) * k.fn(t);
        if (t < 1) break;
      }
      tr.apply(value);
    }
  }
}
