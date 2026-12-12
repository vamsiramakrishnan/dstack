// Drafts aesthetics.md, design.md and taste.md for one brief from its reference images.
// Every value is measured from the references, with the same analyser that later checks the renders,
// so each reference passes the drafted constraints. Judgement stays with the user: the intent rows are
// left empty, proposals are tagged `agent`, and every file starts as a draft.
import fs from 'node:fs';
import path from 'node:path';
import { observe, decode } from './observe.mjs';
import { analyse } from './measure.mjs';
import { rgbToLab, hexToRgb } from './values.mjs';
import { writeFile } from './util.mjs';

const MATCH_DE = 28;
const MERGE_DE = 14;
const MAX_TOKENS = 8;

const r2 = (v) => Math.round(v * 100) / 100;
const pct = (v) => `${(v * 100).toFixed(v < 0.1 ? 1 : 0)}%`;
const clamp01 = (v) => Math.max(0, Math.min(1, v));
// A table cell holds the user's words verbatim, minus what would break the table or read as a placeholder.
const cell = (s) => String(s).replace(/\s+/g, ' ').replace(/\|/g, '/').replace(/</g, '‹').replace(/>/g, '›').trim();
const chroma = (lab) => Math.hypot(lab[1], lab[2]);

class Obs {
  constructor() { this.rows = []; }
  add(ref, text) { const id = `O${this.rows.length + 1}`; this.rows.push(`- ${id} [${ref}] ${text}`); return id; }
  get text() { return this.rows.join('\n'); }
}

function front(spec, title) {
  return `---\nspec: ${spec}\ntitle: ${cell(title)}\nstatus: draft\n---\n\n# ${spec}.md\n\n`;
}

// Pools the colours of every reference and names one token per cluster.
function palette(refs, obs) {
  const clusters = [];
  refs.forEach((r) => {
    for (const c of r.observed.colours) {
      const lab = rgbToLab(hexToRgb(c.hex));
      let home = clusters.find((k) => Math.hypot(k.lab[0] - lab[0], k.lab[1] - lab[1], k.lab[2] - lab[2]) < MERGE_DE);
      if (!home) { home = { lab, hex: c.hex, share: 0, src: null }; clusters.push(home); }
      home.share += c.share / refs.length;
      if (!home.src) home.src = c.obs;
    }
  });
  clusters.sort((a, b) => b.share - a.share);
  const named = [];
  const take = (role, pick, note) => {
    const c = pick(clusters.filter((k) => !k.role));
    if (c && named.length < MAX_TOKENS) { c.role = role; c.note = note; named.push(c); }
  };
  const significant = (ks) => ks.filter((k) => k.share >= 0.01);
  take('field', (ks) => ks[0], 'largest share of the references');
  take('ground', (ks) => ks.find((k) => k.share >= 0.1), 'second large area');
  take('accent', (ks) => ks.filter((k) => k.share <= 0.12 && chroma(k.lab) >= 35).sort((a, b) => chroma(b.lab) - chroma(a.lab))[0], 'small area, highest chroma');
  take('ink', (ks) => significant(ks).sort((a, b) => a.lab[0] - b.lab[0])[0], 'darkest value');
  take('paper', (ks) => significant(ks).sort((a, b) => b.lab[0] - a.lab[0])[0], 'lightest value');
  let n = 1;
  for (const k of clusters.filter((c) => !c.role && c.share > 0.02)) take(`tone${n++}`, () => k, 'covers more than 2%');
  return named;
}

function aestheticsMd(title, refs, tokens, obs) {
  const rows = tokens.map((t) => `| color.${t.role} | ${t.hex} | fixed | ${t.src} | ${t.note}; role proposed by draft, confirm it |`);
  return front('aesthetics', title) + `## Observations

${obs.text}

## Parameters

| token | value | range | src | note |
|---|---|---|---|---|
${rows.join('\n')}

## Do

- A10 Take every fill, line and type colour from \`color.*\`. \`eye\` \`agent\`

## Don't

- A40 Don't introduce a colour that has no token. Add the token first. \`eye\` \`agent\`

## Constraints

- A70 The palette holds at most ${Math.max(tokens.length, 2)} colour tokens. \`spec\` \`agent\`
  - assert: count(color.*) <= ${Math.max(tokens.length, 2)}

## Open questions

- Which typefaces carry display, text and labels? Add \`type.*\` rows from the references or the user.
- Does the brief need material, surface, shadow or grain? Add those rows only from a reference.
`;
}

function designMd(title, brief, refs, size, obs) {
  const first = refs[0];
  const line = first.observed.lines[0];
  const viewport = size ? `| viewport.desktop | ${size} | fixed | me | output size |` : `| viewport.desktop | 1440x900 | fixed | agent | confirm the output size with the user |`;
  const horizon = line ? `\n| layout.horizon | ${line.at} | ${r2(clamp01(line.at - 0.05))}..${r2(clamp01(line.at + 0.05))} | ${line.obs} | line where the dominant colour changes, as a share of frame height |` : '';
  return front('design', title) + `## Observations

${obs.text}

## Parameters

| token | value | range | src | note |
|---|---|---|---|---|
| essay.brief | ${cell(brief)} | fixed | me | the user's request, verbatim |
| essay.reader | <who sees it, and what they should think or do afterwards> | fixed | me | ask the user |
${viewport}${horizon}

| scene | direction | text | objects | accent |
|---|---|---|---|---|
| S1 | <one sentence: what the still shows> | <the words set in type> | <the objects on stage> | <the object that carries the accent> |

## Do

- D10 Show in each still what its stage direction says, and nothing else. \`eye\` \`agent\`

## Don't

## Constraints

## Open questions

- Write the stage direction of S1 from the brief, and add a row for each further scene or format.
`;
}

// The references are measured with the drafted palette, exactly as a render will be.
function tasteMd(title, brief, refs, tokens, obs) {
  const has = (role) => tokens.some((t) => t.role === role);
  const stats = refs.map((r) => r.stats);
  const span = (vals, pad, lo = 0, hi = 1) => `${r2(Math.max(lo, Math.min(...vals) - pad))}..${r2(Math.min(hi, Math.max(...vals) + pad))}`;
  const params = [];
  const rules = [];
  const add = (token, value, range, src, note, rule, assert) => {
    params.push(`| ${token} | ${value} | ${range} | ${src} | ${note} |`);
    rules.push(`- T${70 + rules.length} ${rule} \`measure\` \`${src}\`\n  - assert: ${assert}`);
  };
  add('threshold.field.share', span(stats.map((s) => s.field), 0.08), 'fixed', stats[0].obs.field, 'share of a still in `color.field`',
    'The field colour covers `threshold.field.share` of each still.', 'share(color.field) in threshold.field.share');
  if (has('accent')) {
    add('threshold.accent.share', `0..${r2(Math.max(0.02, Math.max(...stats.map((s) => s.accent)) * 1.5))}`, 'fixed', stats[0].obs.accent, 'share of a still in `color.accent`',
      'The accent covers `threshold.accent.share` of each still.', 'share(color.accent) in threshold.accent.share');
  }
  const most = Math.max(...stats.map((s) => s.above));
  add('threshold.colours.max', most, `${Math.max(1, most - 1)}..${most + 2}`, stats[0].obs.above, 'colour tokens that each cover more than 2% of a still',
    'At most `threshold.colours.max` colours each cover more than 2% of a still.', 'tokens_above(0.02) <= threshold.colours.max');
  add('threshold.other.share', `0..${r2(Math.max(0.1, Math.max(...stats.map((s) => s.other)) + 0.05))}`, 'fixed', stats[0].obs.other, 'pixels that match no colour token',
    'Pixels outside the palette stay within `threshold.other.share`.', 'share(other) in threshold.other.share');
  if (has('accent') && stats.every((s) => s.accentX !== null)) {
    add('threshold.subject.x', span(stats.map((s) => s.accentX), 0.06), 'fixed', stats[0].obs.accentX, 'centre of the accent, as a share of frame width',
      'The accent sits within `threshold.subject.x` of frame width.', 'centroid_x(color.accent) in threshold.subject.x');
  }
  add('threshold.lightness.mean', span(stats.map((s) => s.lightness), 0.1), 'fixed', stats[0].obs.light, 'mean lightness of a still, 0 to 1',
    'Mean lightness stays within `threshold.lightness.mean`.', 'lightness_mean in threshold.lightness.mean');
  add('threshold.chroma.max', Math.round(Math.max(...stats.map((s) => s.chroma)) + 10), 'fixed', stats[0].obs.light, '95th-percentile Lab chroma of a still',
    '95th-percentile chroma stays at or under `threshold.chroma.max`.', 'chroma_p95 <= threshold.chroma.max');
  return front('taste', title) + `## Observations

${obs.text}

## Parameters

| token | value | range | src | note |
|---|---|---|---|---|
| intent.first | <the first thing the viewer should notice> | fixed | me | ask the user |
| intent.broken | <the rule broken on purpose, and the reason> | fixed | me | ask the user |
| intent.motif | <the motif, and its job each time it appears> | fixed | me | ask the user |
| intent.outside | <the reference from outside the genre, and the one rule it contributes> | fixed | me | ask the user |
${params.join('\n')}
| threshold.match.de | ${MATCH_DE} | 15..40 | agent | CIE76 distance within which a pixel counts as a token's colour |

| rejection | date | scene | what | why | rule |
|---|---|---|---|---|---|

## Do

- T10 Make \`intent.first\` the first thing a viewer notices in each still. \`eye\` \`agent\`
- T11 Break the rule in \`intent.broken\` on purpose, and no other. \`eye\` \`agent\`
- T12 Give the motif in \`intent.motif\` its job, or leave it out of that still. \`eye\` \`agent\`
- T13 Apply the one rule that \`intent.outside\` contributes. \`eye\` \`agent\`

## Don't

## Constraints

${rules.join('\n')}

## Open questions

- Ask the user for the four \`intent.*\` rows. Do not write them yourself.
- Each threshold spans the references. Narrow or widen one only with the user's agreement.

## Notes

### Brief

${cell(brief)}

### References

${refs.map((r) => `- ${r.label} (${r.observed.width}x${r.observed.height})`).join('\n')}
`;
}

export async function draft(root, files, opts = {}) {
  const brief = String(opts.brief || '').trim();
  if (!brief) return { error: 'draft needs --brief "<the user\'s request, in their words>"' };
  if (!files.length) return { error: 'draft needs at least one reference image' };
  if (opts.size && !/^\d+x\d+$/.test(opts.size)) return { error: `--size must be WIDTHxHEIGHT, such as 1080x1350; got ${opts.size}` };
  const title = opts.title || brief.split(/\s+/).slice(0, 8).join(' ');

  const aesObs = new Obs();
  const designObs = new Obs();
  const refs = [];
  const labels = new Set();
  for (const file of files) {
    // Small colours are kept only when they are saturated enough to be an accent, so a dot of colour is not lost.
    const observed = await observe(root, file, { min: 0.001 });
    if (observed.error) return { error: `${file}: ${observed.error}` };
    const large = observed.colours.filter((c) => c.share >= 0.005).slice(0, 8);
    const accents = observed.colours.filter((c) => c.share < 0.005 && chroma(rgbToLab(hexToRgb(c.hex))) >= 35).slice(0, 2);
    observed.colours = [...large, ...accents];
    let label = path.basename(file);
    for (let k = 2; labels.has(label); k++) label = `${path.basename(file)}#${k}`;
    labels.add(label);
    for (const c of observed.colours) c.obs = aesObs.add(label, `${c.hex} covers ${pct(c.share)} of the frame.`);
    aesObs.add(label, `${observed.above2pct} colours each cover more than 2% of the frame.`);
    designObs.add(label, `The frame is ${observed.width}x${observed.height}, an aspect ratio of ${r2(observed.width / observed.height)}.`);
    for (const l of observed.lines.slice(0, 3)) l.obs = designObs.add(label, `A horizontal line at ${l.at} of frame height separates ${l.from} from ${l.to}.`);
    refs.push({ file, label, observed });
  }

  const tokens = palette(refs, aesObs);
  const pal = tokens.map((t) => ({ name: `color.${t.role}`, lab: rgbToLab(hexToRgb(t.hex)) }));
  const tasteObs = new Obs();
  for (const r of refs) {
    const img = await decode(root, r.file);
    const st = analyse(img, pal, MATCH_DE);
    const share = (role) => st.shares[`color.${role}`] || 0;
    const s = {
      field: share('field'),
      accent: share('accent'),
      above: Object.entries(st.shares).filter(([k, v]) => k !== 'other' && v > 0.02).length,
      other: st.shares.other,
      accentX: st.centroid['color.accent'] ? st.centroid['color.accent'].x : null,
      lightness: st.lightness_mean,
      chroma: st.chroma_p95,
      obs: {},
    };
    s.obs.field = tasteObs.add(r.label, `The field colour covers ${pct(s.field)} of the frame.`);
    if (pal.some((p) => p.name === 'color.accent')) s.obs.accent = tasteObs.add(r.label, `The accent colour covers ${pct(s.accent)} of the frame.`);
    s.obs.above = tasteObs.add(r.label, `${s.above} palette colours each cover more than 2% of the frame.`);
    s.obs.other = tasteObs.add(r.label, `Pixels that match no palette colour cover ${pct(s.other)} of the frame.`);
    if (s.accentX !== null) s.obs.accentX = tasteObs.add(r.label, `The centre of the accent sits at ${s.accentX} of frame width.`);
    s.obs.light = tasteObs.add(r.label, `Mean lightness is ${r2(s.lightness)}; 95th-percentile chroma is ${s.chroma}.`);
    r.stats = s;
  }

  const out = {
    'aesthetics.md': aestheticsMd(title, refs, tokens, aesObs),
    'design.md': designMd(title, brief, refs, opts.size, designObs),
    'taste.md': tasteMd(title, brief, refs, tokens, tasteObs),
  };
  const written = [];
  const kept = [];
  for (const [name, text] of Object.entries(out)) {
    const dst = path.join(root, name);
    if (fs.existsSync(dst) && !opts.force) { kept.push(name); continue; }
    writeFile(dst, text);
    written.push(name);
  }
  return {
    written,
    kept,
    palette: tokens.map((t) => ({ token: `color.${t.role}`, hex: t.hex, share: r2(t.share) })),
    references: refs.map((r) => ({ file: r.file, ...r.stats, obs: undefined })),
  };
}

export function formatDraft(r) {
  if (r.error) return `draft: ${r.error}`;
  const lines = [];
  for (const f of r.written) lines.push(`created  ${f}`);
  for (const f of r.kept) lines.push(`kept     ${f} (exists; pass --force to replace it)`);
  lines.push(`palette  ${r.palette.map((p) => `${p.token} ${p.hex}`).join(', ')}`);
  lines.push('', 'Next:',
    '1. Ask the user for the four intent rows in taste.md. Do not write them yourself.',
    '2. Write the stage direction for S1 in design.md, and the type rows in aesthetics.md, from the brief.',
    '3. Check every observation against the references; confirm or rename the proposed colour roles.',
    '4. Run validate, then ask the user to approve each file (status: approved).');
  return lines.join('\n');
}
