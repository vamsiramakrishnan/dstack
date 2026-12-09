// Value and range parsing, colour maths, CSS length evaluation.
const NUM_RE = /^(-?(?:\d+\.?\d*|\.\d+))\s*(px|em|rem|vw|vh|%|s|ms|deg|°|x)?$/;
const HEX_RE = /^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$/;

export function parseNumber(s) {
  const m = String(s).trim().match(NUM_RE);
  return m ? { n: Number(m[1]), unit: m[2] === '°' ? 'deg' : m[2] || '' } : null;
}

export function normHex(s) {
  let h = s.trim().toLowerCase().slice(1);
  if (h.length === 3) h = h.split('').map((c) => c + c).join('');
  return '#' + h;
}

export function parseValue(raw) {
  const s = String(raw).trim();
  let m;
  if (HEX_RE.test(s)) return { type: 'color', hex: normHex(s) };
  if ((m = s.match(/^(\d+)\s*[x×]\s*(\d+)$/))) return { type: 'size', w: Number(m[1]), h: Number(m[2]) };
  if ((m = s.match(/^(.+?)\.\.(.+)$/))) {
    const a = parseNumber(m[1]);
    const b = parseNumber(m[2]);
    if (a && b) return { type: 'interval', lo: a.n, hi: b.n, unit: b.unit || a.unit || '' };
  }
  if (s.startsWith('[') && s.endsWith(']')) {
    return { type: 'list', items: s.slice(1, -1).split(',').map((x) => x.trim()).filter(Boolean) };
  }
  const parts = s.split(',').map((x) => x.trim());
  if (parts.length === 4 && parts.every((p) => /^-?(?:\d+\.?\d*|\.\d+)$/.test(p))) return { type: 'bezier', v: parts.map(Number) };
  if (/^linear$|^steps\(\d+\)$/.test(s)) return { type: 'ease', css: s };
  const n = parseNumber(s);
  if (n) return { type: 'number', ...n };
  if ((m = s.match(/^clamp\((.+)\)$/))) {
    const a = m[1].split(',').map((x) => parseNumber(x.trim()));
    if (a.length === 3 && a.every(Boolean)) return { type: 'length', css: s, clamp: a };
  }
  return { type: 'string', s };
}

// Range column: fixed | a..b | >=a | <=b | one-of: x, y
export function parseRange(raw) {
  const s = String(raw || '').trim();
  if (!s || s === 'fixed' || s === '-') return { kind: 'fixed' };
  let m;
  if ((m = s.match(/^one-of:\s*(.+)$/i))) return { kind: 'oneof', items: m[1].split(/[,|]/).map((x) => x.replace(/\\$/, '').trim()).filter(Boolean) };
  if ((m = s.match(/^(>=|<=)\s*(.+)$/))) {
    const n = parseNumber(m[2]);
    if (!n) return null;
    return m[1] === '>=' ? { kind: 'span', lo: n.n, hi: Infinity, unit: n.unit } : { kind: 'span', lo: -Infinity, hi: n.n, unit: n.unit };
  }
  if ((m = s.match(/^(.+?)\.\.(.+)$/))) {
    const a = parseNumber(m[1]);
    const b = parseNumber(m[2]);
    if (a && b && a.n <= b.n) return { kind: 'span', lo: a.n, hi: b.n, unit: b.unit || a.unit || '' };
  }
  return null;
}

// Returns null when the value fits, else a short reason.
export function rangeProblem(value, range) {
  if (!range || range.kind === 'fixed') return null;
  if (range.kind === 'oneof') {
    const s = value.type === 'string' ? value.s : value.css || String(value.n ?? '');
    return range.items.includes(s) ? null : `must be one of: ${range.items.join(', ')}`;
  }
  const units = (u) => (range.unit && u && range.unit !== u ? `unit ${u} does not match range unit ${range.unit}` : null);
  if (value.type === 'number') return units(value.unit) || (value.n < range.lo || value.n > range.hi ? `${value.n} is outside ${fmtSpan(range)}` : null);
  if (value.type === 'interval') return units(value.unit) || (value.lo < range.lo || value.hi > range.hi ? `${value.lo}..${value.hi} is outside ${fmtSpan(range)}` : null);
  return 'a numeric range needs a numeric value';
}
const fmtSpan = (r) => `${r.lo === -Infinity ? '' : r.lo}..${r.hi === Infinity ? '' : r.hi}${r.unit || ''}`;

// ---- colour ----
export function hexToRgb(hex) {
  const h = normHex(hex).slice(1);
  return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16));
}
const lin = (c) => {
  const v = c / 255;
  return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
};
export function luminance(rgb) {
  const [r, g, b] = rgb.map(lin);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}
export function contrast(hexA, hexB) {
  const a = luminance(hexToRgb(hexA));
  const b = luminance(hexToRgb(hexB));
  return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
}
export function rgbToLab(rgb) {
  const [r, g, b] = rgb.map(lin);
  const x = (0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047;
  const y = 0.2126729 * r + 0.7151522 * g + 0.072175 * b;
  const z = (0.0193339 * r + 0.119192 * g + 0.9503041 * b) / 1.08883;
  const f = (t) => (t > 0.008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116);
  const [fx, fy, fz] = [f(x), f(y), f(z)];
  return [116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)];
}

// ---- lengths ----
// Evaluates a parsed value to px at a viewport. Returns null when it has no px meaning.
export function lengthPx(value, viewport = { w: 1440, h: 900 }) {
  const one = (n) => {
    switch (n.unit) {
      case '': case 'px': return n.n;
      case 'vw': return (n.n * viewport.w) / 100;
      case 'vh': return (n.n * viewport.h) / 100;
      case 'rem': case 'em': return n.n * 16;
      default: return null;
    }
  };
  if (value.type === 'number') return one(value);
  if (value.type === 'length') {
    const [lo, pref, hi] = value.clamp.map(one);
    if ([lo, pref, hi].some((v) => v === null)) return null;
    return Math.min(Math.max(pref, lo), hi);
  }
  return null;
}

// Value as it appears in generated JavaScript.
export function jsValue(v) {
  switch (v.type) {
    case 'color': return v.hex;
    case 'size': return { w: v.w, h: v.h };
    case 'interval': return [v.lo, v.hi];
    case 'list': return v.items;
    case 'bezier': return v.v;
    case 'ease': return v.css;
    case 'length': return v.css;
    case 'number': return ['', 's', 'ms', 'deg', 'x'].includes(v.unit) ? v.n : `${v.n}${v.unit}`;
    default: return v.s;
  }
}

// Value as a CSS custom property, or null when it has no CSS form.
export function cssValue(v) {
  switch (v.type) {
    case 'color': return v.hex;
    case 'bezier': return `cubic-bezier(${v.v.join(', ')})`;
    case 'ease': return v.css;
    case 'length': return v.css;
    case 'number': return `${v.n}${v.unit === 'x' ? '' : v.unit}`;
    case 'string': return /^[A-Za-z0-9 ,.'"_-]+$/.test(v.s) && v.s.length < 80 ? v.s : null;
    default: return null;
  }
}
