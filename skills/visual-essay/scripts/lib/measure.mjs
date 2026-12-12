// Measures review stills and runs every `measure` rule.
// Per still: the share, centre and edge contact of each colour token, plus lightness and chroma of the frame.
// Per run: the values that capture wrote to .essay/run.json.
import fs from 'node:fs';
import path from 'node:path';
import { evaluate, Skip, STILL_VARS } from './expr.mjs';
import { evalContext } from './validate.mjs';
import { hexToRgb, rgbToLab } from './values.mjs';
import { projectImport, readIf, rel, walkFiles } from './util.mjs';
import { loadVariants } from './variants.mjs';

const EDGE_BAND = 0.01;
const PNG_SIGNATURE = Buffer.from('89504e470d0a1a0a', 'hex');
const Pillow = pillowPngShim();
const PIXEL_FUNCS = ['share', 'tokens_above', 'centroid_x', 'centroid_y', 'touches_edge'];
// A colour that is absent from a still has no centre. A rule about its centre does not apply to that still.
class Absent extends Skip {}

import { execFileSync } from 'node:child_process';

function pillowPngShim() {
  class PillowPNG {
    constructor({ width, height }) {
      this.width = width;
      this.height = height;
      this.data = Buffer.alloc(width * height * 4);
    }
  }
  PillowPNG.sync = {
    read(buf) {
      const py = `
import io, struct, sys
from PIL import Image
im = Image.open(io.BytesIO(sys.stdin.buffer.read())).convert("RGBA")
w, h = im.size
sys.stdout.buffer.write(struct.pack(">II", w, h) + im.tobytes())
`;
      const raw = execFileSync('python3', ['-B', '-c', py], { input: buf, maxBuffer: 64 * 1024 * 1024 });
      const width = raw.readUInt32BE(0);
      const height = raw.readUInt32BE(4);
      return { width, height, data: raw.subarray(8) };
    },
    write(png) {
      const hdr = Buffer.alloc(8);
      hdr.writeUInt32BE(png.width, 0);
      hdr.writeUInt32BE(png.height, 4);
      const py = `
import io, struct, sys
from PIL import Image
raw = sys.stdin.buffer.read()
w, h = struct.unpack(">II", raw[:8])
im = Image.frombytes("RGBA", (w, h), raw[8:])
out = io.BytesIO()
im.save(out, format="PNG")
sys.stdout.buffer.write(out.getvalue())
`;
      return execFileSync('python3', ['-B', '-c', py], { input: Buffer.concat([hdr, Buffer.from(png.data)]), maxBuffer: 64 * 1024 * 1024 });
    },
  };
  return PillowPNG;
}

export async function loadPng(root) {
  const mod = await projectImport('pngjs', root);
  if (mod) return mod.PNG || (mod.default && mod.default.PNG);
  try {
    execFileSync('python3', ['-B', '-c', 'import PIL'], { stdio: 'ignore' });
    return Pillow;
  } catch {
    return null;
  }
}

// Classifies sampled pixels to the nearest colour token (CIE76 distance in Lab).
// Pixels farther than `maxDe` from every token count as `other`.
export function analyse(png, palette, maxDe) {
  const { width, height, data } = png;
  const step = Math.max(1, Math.ceil(Math.sqrt((width * height) / 200000)));
  const acc = Object.fromEntries([...palette.map((p) => p.name), 'other'].map((name) => [name, { n: 0, x: 0, y: 0, edge: 0 }]));
  const light = new Uint32Array(101);
  const chroma = new Uint32Array(151);
  let n = 0;
  let lightSum = 0;
  const cache = new Map();
  const [x0, x1, y0, y1] = [width * EDGE_BAND, width * (1 - EDGE_BAND), height * EDGE_BAND, height * (1 - EDGE_BAND)];
  for (let y = 0; y < height; y += step) {
    for (let x = 0; x < width; x += step) {
      const i = (y * width + x) * 4;
      const key = ((data[i] >> 2) << 12) | ((data[i + 1] >> 2) << 6) | (data[i + 2] >> 2);
      let e = cache.get(key);
      if (e === undefined) {
        const lab = rgbToLab([data[i], data[i + 1], data[i + 2]]);
        let best = Infinity;
        let name = 'other';
        for (const p of palette) {
          const d = Math.hypot(lab[0] - p.lab[0], lab[1] - p.lab[1], lab[2] - p.lab[2]);
          if (d < best) { best = d; name = p.name; }
        }
        if (best > maxDe) name = 'other';
        e = { name, l: Math.max(0, Math.min(100, lab[0])), c: Math.hypot(lab[1], lab[2]) };
        cache.set(key, e);
      }
      const a = acc[e.name];
      a.n++; a.x += x; a.y += y;
      if (x < x0 || x >= x1 || y < y0 || y >= y1) a.edge++;
      light[Math.round(e.l)]++;
      chroma[Math.min(150, Math.round(e.c))]++;
      lightSum += e.l;
      n++;
    }
  }
  const pctl = (hist, q) => { let run = 0; for (let k = 0; k < hist.length; k++) { run += hist[k]; if (run >= q * n) return k; } return hist.length - 1; };
  const round = (v) => Math.round(v * 1000) / 1000;
  const minEdge = Math.max(20, 0.0002 * n);
  const out = { shares: {}, centroid: {}, edge: {}, sampled: n };
  for (const [name, a] of Object.entries(acc)) {
    out.shares[name] = a.n / n;
    out.centroid[name] = a.n ? { x: round(a.x / a.n / width), y: round(a.y / a.n / height) } : null;
    out.edge[name] = a.edge >= minEdge ? 1 : 0;
  }
  out.lightness_mean = round(lightSum / n / 100);
  out.lightness_p05 = pctl(light, 0.05) / 100;
  out.lightness_p95 = pctl(light, 0.95) / 100;
  out.chroma_p95 = pctl(chroma, 0.95);
  return out;
}

const SHEET = /^(transition|variants)-/;

// opts.variants: also measure the stills of each variant, which sit one folder deeper (review/<viewport>/<variant>/).
// Without it only the base look is measured, so a variant that was not picked cannot fail a later stage.
export async function measure(root, model, files, opts = {}) {
  const PNG = await loadPng(root);
  if (!PNG) return { skipped: 'pngjs is not installed in this project. Run: npm i -D pngjs' };
  if (!files || !files.length) {
    const dir = path.join(root, 'review');
    files = walkFiles(dir, ['.png']).filter((f) => !SHEET.test(path.basename(f)) && (opts.variants || path.relative(dir, f).split(path.sep).length === 2));
  }
  const { variants } = loadVariants(root, model);
  const deTok = model.tokens.get('threshold.match.de');
  const maxDe = deTok && deTok.value.type === 'number' ? deTok.value.n : 28;
  let run = null;
  try { run = JSON.parse(readIf(path.join(root, '.essay', 'run.json')) || 'null'); } catch { run = null; }

  const rules = model.rules.filter((r) => r.check === 'measure');
  const results = [];
  const record = (rule, a, where, fn) => {
    try {
      const r = fn();
      results.push({ id: rule.id, file: rule.file, text: rule.text, assert: a.src, where, ok: r.ok, value: r.value, bound: r.bound });
    } catch (e) {
      if (e instanceof Absent) results.push({ id: rule.id, file: rule.file, text: rule.text, assert: a.src, where, ok: null, na: true, value: 'not applicable', bound: e.message });
      else results.push({ id: rule.id, file: rule.file, text: rule.text, assert: a.src, where, ok: e instanceof Skip ? null : false, value: e instanceof Skip ? 'not measured' : 'error', bound: e.message });
    }
  };
  const perStill = (a) => PIXEL_FUNCS.some((f) => a.info.funcs.has(f)) || STILL_VARS.some((v) => a.info.vars.has(v));

  const stills = [];
  for (const f of files) {
    const abs = path.resolve(root, f);
    const name = rel(root, abs);
    const variant = Object.keys(variants).find((v) => name.split('/').includes(v)) || null;
    // A variant's stills are judged against the variant's own values.
    const over = new Map(variant ? variants[variant].overrides.map((o) => [o.token, o]) : []);
    const token = (n) => { const t = model.tokens.get(n); return t && over.has(n) ? { ...t, raw: over.get(n).raw, value: over.get(n).value } : t; };
    const palette = [...model.tokens.keys()].filter((n) => n.startsWith('color.')).map(token).filter((t) => t.value.type === 'color').map((t) => ({ name: t.name, lab: rgbToLab(hexToRgb(t.value.hex)) }));
    // References can include JPEGs alongside PNG captures, even when pngjs is installed.
    const bytes = fs.readFileSync(abs);
    const decoder = bytes.subarray(0, PNG_SIGNATURE.length).equals(PNG_SIGNATURE) ? PNG : Pillow;
    const st = analyse(decoder.sync.read(bytes), palette, maxDe);
    const scene = (path.basename(abs).match(/(S\d+)/) || [])[1] || null;
    const r3 = (v) => Math.round(v * 1000) / 1000;
    stills.push({ file: name, scene, variant, shares: Object.fromEntries(Object.entries(st.shares).map(([k, v]) => [k, r3(v)])), lightness: [st.lightness_p05, st.lightness_mean, st.lightness_p95], chroma_p95: st.chroma_p95 });
    const known = (n) => { if (!(n in st.shares)) throw new Error(`${n} is not a colour token`); };
    const m = {
      share: (n) => { known(n); return st.shares[n]; },
      tokens_above: (x) => Object.entries(st.shares).filter(([k, v]) => k !== 'other' && v > x).length,
      tokensAbove: (x) => Object.entries(st.shares).filter(([k, v]) => k !== 'other' && v > x).length,
      centroid_x: (n) => { known(n); if (!st.centroid[n]) throw new Absent(`${n} does not appear in this still`); return st.centroid[n].x; },
      centroid_y: (n) => { known(n); if (!st.centroid[n]) throw new Absent(`${n} does not appear in this still`); return st.centroid[n].y; },
      touches_edge: (n) => { known(n); return st.edge[n]; },
    };
    const vars = { ...(run || {}), lightness_mean: st.lightness_mean, lightness_p05: st.lightness_p05, lightness_p95: st.lightness_p95, chroma_p95: st.chroma_p95 };
    const ctx = { ...evalContext(model, { measure: m, vars }), token };
    for (const rule of rules) {
      if (rule.scope && scene && !rule.scope.includes(scene)) continue;
      for (const a of rule.asserts) if (perStill(a)) record(rule, a, name, () => evaluate(a.ast, ctx));
    }
  }
  const ctxRun = evalContext(model, { vars: run || {} });
  for (const rule of rules) for (const a of rule.asserts) if (!perStill(a)) record(rule, a, 'run', () => evaluate(a.ast, ctxRun));

  const failed = results.filter((r) => r.ok === false);
  return { stills, results, failed: failed.length, unmeasured: results.filter((r) => r.ok === null && !r.na).length, not_applicable: results.filter((r) => r.na).length, rules: [...new Set(failed.map((r) => r.id))], run };
}

export function formatMeasure(r) {
  if (r.skipped) return `measure skipped: ${r.skipped}`;
  const out = [];
  for (const s of r.stills) {
    const top = Object.entries(s.shares).filter(([, v]) => v >= 0.005).sort((a, b) => b[1] - a[1]).map(([k, v]) => `${k.replace('color.', '')} ${(v * 100).toFixed(1)}%`).join(', ');
    out.push(`${s.file}: ${top} | lightness ${s.lightness.join('/')} chroma ${s.chroma_p95}`);
  }
  for (const x of r.results) {
    if (x.ok === true || x.na) continue;
    out.push(`${x.where}: ${x.ok === null ? 'warn  not measured' : 'error'} ${x.id} ${x.text}\n    ${x.assert} → ${x.value}${x.ok === null ? '' : `, needs ${x.bound}`}`);
  }
  out.push(`${r.stills.length} still(s), ${r.results.filter((x) => x.ok).length} assertion(s) pass, ${r.failed} fail, ${r.unmeasured} not measured${r.not_applicable ? `, ${r.not_applicable} not applicable (the colour is absent from the still)` : ''}.`);
  return out.join('\n');
}
