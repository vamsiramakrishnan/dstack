// Measures a reference image so that Observations start from pixels, not from impressions.
// Reports the colours that cover the frame, with shares, and the horizontal lines where the dominant colour changes.
import fs from 'node:fs';
import path from 'node:path';
import { rgbToLab } from './values.mjs';
import { projectImport } from './util.mjs';

import { execFileSync } from 'node:child_process';

function decodeWithPillow(absPath) {
  try {
    const py = `
import struct, sys
from PIL import Image
im = Image.open(sys.argv[1]).convert("RGBA")
w, h = im.size
sys.stdout.buffer.write(struct.pack(">II", w, h) + im.tobytes())
`;
    const raw = execFileSync('python3', ['-B', '-c', py, absPath], { maxBuffer: 64 * 1024 * 1024 });
    return { width: raw.readUInt32BE(0), height: raw.readUInt32BE(4), data: raw.subarray(8) };
  } catch {
    return null;
  }
}

export async function decode(root, file) {
  const abs = path.resolve(root, file);
  if (!fs.existsSync(abs)) return { error: `image not found: ${abs}` };
  const buf = fs.readFileSync(abs);
  if (buf[0] === 0x89 && buf[1] === 0x50) {
    const mod = await projectImport('pngjs', root);
    if (mod) {
      const png = (mod.PNG || mod.default.PNG).sync.read(buf);
      return { width: png.width, height: png.height, data: png.data };
    }
  }
  if (buf[0] === 0xff && buf[1] === 0xd8) {
    const mod = await projectImport('jpeg-js', root);
    if (mod) {
      const img = (mod.decode || mod.default.decode)(buf, { useTArray: true, maxMemoryUsageInMB: 1024 });
      return { width: img.width, height: img.height, data: img.data };
    }
  }
  const pil = decodeWithPillow(abs);
  if (pil) return pil;
  return { error: 'could not decode image (install Pillow or npm i -D pngjs jpeg-js). For video, extract frames first (ffmpeg -i ref.mov -vf fps=1 frame-%02d.png).' };
}

const hex = (c) => '#' + c.map((v) => Math.round(v).toString(16).padStart(2, '0')).join('');

export async function observe(root, file, opts = {}) {
  const img = await decode(root, file);
  if (img.error) return img;
  const { width, height, data } = img;
  const step = Math.max(1, Math.ceil(Math.sqrt((width * height) / 400000)));
  // 1. histogram on coarse bins
  const bins = new Map();
  let n = 0;
  for (let y = 0; y < height; y += step) for (let x = 0; x < width; x += step) {
    const i = (y * width + x) * 4;
    const key = ((data[i] >> 3) << 10) | ((data[i + 1] >> 3) << 5) | (data[i + 2] >> 3);
    let b = bins.get(key);
    if (!b) { b = { n: 0, r: 0, g: 0, b: 0 }; bins.set(key, b); }
    b.n++; b.r += data[i]; b.g += data[i + 1]; b.b += data[i + 2];
    n++;
  }
  // 2. merge bins whose colours sit within `de` of a larger cluster
  const de = opts.de || 14;
  const clusters = [];
  const binCluster = new Map();
  for (const [key, b] of [...bins.entries()].sort((a, c) => c[1].n - a[1].n)) {
    const rgb = [b.r / b.n, b.g / b.n, b.b / b.n];
    const lab = rgbToLab(rgb);
    let home = clusters.find((c) => Math.hypot(c.lab[0] - lab[0], c.lab[1] - lab[1], c.lab[2] - lab[2]) < de);
    if (!home) { home = { lab, n: 0, r: 0, g: 0, b: 0, id: clusters.length }; clusters.push(home); }
    home.n += b.n; home.r += b.r; home.g += b.g; home.b += b.b;
    binCluster.set(key, home.id);
  }
  const colours = clusters.map((c) => ({ id: c.id, hex: hex([c.r / c.n, c.g / c.n, c.b / c.n]), share: c.n / n })).sort((a, b) => b.share - a.share);
  // 3. horizontal lines: rows where the dominant colour changes and holds on both sides
  const rowMode = [];
  for (let y = 0; y < height; y += step) {
    const count = new Map();
    let rows = 0;
    for (let x = 0; x < width; x += step) {
      const i = (y * width + x) * 4;
      const id = binCluster.get(((data[i] >> 3) << 10) | ((data[i + 1] >> 3) << 5) | (data[i + 2] >> 3));
      count.set(id, (count.get(id) || 0) + 1);
      rows++;
    }
    const [id, c] = [...count.entries()].sort((a, b) => b[1] - a[1])[0];
    rowMode.push({ y: y / height, id, share: c / rows });
  }
  // A line is where the dominant colour of the rows above differs from that of the rows below.
  // Two rows around the line are skipped, so a shadow or an antialiased edge does not hide it.
  const lines = [];
  const W = 6;
  const modeOf = (rows) => {
    const c = new Map();
    for (const r of rows) if (r.share >= 0.5) c.set(r.id, (c.get(r.id) || 0) + 1);
    const top = [...c.entries()].sort((x, y) => y[1] - x[1])[0];
    return top && top[1] >= W - 1 ? top[0] : null;
  };
  let lastAt = -1;
  for (let i = W; i < rowMode.length - W - 2; i++) {
    const above = modeOf(rowMode.slice(i - W, i));
    const below = modeOf(rowMode.slice(i + 2, i + 2 + W));
    if (above === null || below === null || above === below) continue;
    if (lastAt >= 0 && i - lastAt <= W + 2) { lastAt = i; continue; }
    lastAt = i;
    lines.push({ at: Math.round(rowMode[i + 1].y * 1000) / 1000, from: colours.find((c) => c.id === above).hex, to: colours.find((c) => c.id === below).hex });
  }
  return { file, width, height, colours: colours.filter((c) => c.share >= (opts.min ?? 0.005)).map(({ hex: h, share }) => ({ hex: h, share: Math.round(share * 1000) / 1000 })), above2pct: colours.filter((c) => c.share > 0.02).length, lines };
}

export function formatObserve(r, label) {
  if (r.error) return `observe: ${r.error}`;
  const ref = label || path.basename(r.file);
  const out = [`${r.file} (${r.width}x${r.height})`, 'Measured facts, ready to paste under "## Observations" (renumber the IDs):'];
  let k = 1;
  const top = r.colours.slice(0, 2);
  if (top[0]) out.push(`- O${k++} [${ref}] The largest colour, ${top[0].hex}, covers ${(top[0].share * 100).toFixed(0)}% of the frame${top[1] ? `; the next, ${top[1].hex}, covers ${(top[1].share * 100).toFixed(0)}%` : ''}.`);
  out.push(`- O${k++} [${ref}] ${r.above2pct} colours each cover more than 2% of the frame.`);
  for (const c of r.colours.slice(2, 8)) out.push(`- O${k++} [${ref}] ${c.hex} covers ${(c.share * 100).toFixed(1)}% of the frame.`);
  for (const l of r.lines.slice(0, 4)) out.push(`- O${k++} [${ref}] A horizontal line at ${l.at} of frame height separates ${l.from} from ${l.to}.`);
  out.push('Check each fact against the image before you keep it. Colour values are cluster means, so confirm exact values in the source when you have it.');
  return out.join('\n');
}
