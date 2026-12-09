// Round trip with Claude Design.
//   handoff:        spec + results in one JSON file, and the look as a Claude Design System project.
//   import-tokens:  token edits made in Claude Design, applied back to aesthetics.md.
import fs from 'node:fs';
import path from 'node:path';
import { SPEC_FILES } from './schema.mjs';
import { lengthPx, parseValue, normHex } from './values.mjs';
import { specJson } from './compile.mjs';
import { splitRow } from './parse.mjs';
import { readIf, writeFile, walkFiles, rel } from './util.mjs';
import { getStage, blockers } from './stage.mjs';
import { ledgerStats } from './ledger.mjs';
import { loadVariants } from './variants.mjs';

const DS_NAME = /^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$/;
const stack = (family) => `"${family}", ${/mono/i.test(family) ? 'ui-monospace, monospace' : /serif/i.test(family) && !/sans/i.test(family) ? 'Georgia, serif' : 'system-ui, sans-serif'}`;

// tokens.json in the list shape that the Claude Design System type reads. A name-to-value map would show empty there.
export function designSystemTokens(model) {
  const title = (model.files.aesthetics && model.files.aesthetics.parsed.front.title) || (model.files.design && model.files.design.parsed.front.title) || 'Visual essay';
  const map = {};
  const used = new Set();
  // Colour, spacing and radius tokens drop their namespace (`color.field` becomes `field`). Others keep it.
  const name = (token) => {
    const ns = token.split('.')[0];
    let n = ['color', 'space', 'radius'].includes(ns) ? token.split('.').slice(1).join('-') : token.replace(/\./g, '-');
    if (used.has(n) || !DS_NAME.test(n)) n = token.replace(/\./g, '-');
    used.add(n);
    map[n] = token;
    return n;
  };
  const toks = [...model.tokens.values()].filter((t) => !t.placeholder);
  const px = (t) => { const v = lengthPx(t.value, model.viewport); return v === null ? null : `${Math.round(v * 10) / 10}px`; };
  const out = { name: title, version: 1 };

  out.color = {
    themes: [{ id: 'default', name: 'Default' }],
    tokens: toks.filter((t) => t.value.type === 'color' && (t.name.startsWith('color.') || t.name === 'shadow.tint')).map((t) => ({ name: name(t.name), value: { default: t.value.hex }, usage: t.note || '' })),
  };

  const roles = [...new Set(toks.filter((t) => /^type\.[^.]+\.family$/.test(t.name)).map((t) => t.name.split('.')[1]))];
  if (roles.length) {
    const get = (role, key) => model.tokens.get(`type.${role}.${key}`);
    out.type = { fonts: [], families: {}, groups: [{ name: 'Essay', family: roles[0].toLowerCase(), styles: [] }] };
    for (const role of roles) {
      out.type.families[role.toLowerCase()] = stack(get(role, 'family').raw);
      const size = get(role, 'size');
      const style = { name: role, family: role.toLowerCase(), fontSize: size ? px(size) : null };
      const w = get(role, 'weight');
      const ls = get(role, 'tracking');
      const lh = get(role, 'leading');
      if (w && w.value.type === 'number') style.fontWeight = w.value.n;
      if (ls && ls.value.type === 'number') style.letterSpacing = `${ls.value.n}${ls.value.unit || 'px'}`;
      if (lh && lh.value.type === 'number') style.lineHeight = lh.value.unit ? `${lh.value.n}${lh.value.unit}` : lh.value.n;
      style.usage = (get(role, 'family').note || '').slice(0, 200);
      if (style.fontSize) out.type.groups[0].styles.push(style);
    }
  }
  const family = (ns) => toks.filter((t) => t.name.startsWith(ns + '.') && px(t)).map((t) => ({ name: name(t.name), value: px(t), usage: t.note || '' }));
  const spacing = family('space');
  const radius = family('radius');
  if (spacing.length) out.spacing = { tokens: spacing };
  if (radius.length) out.radius = { tokens: radius };
  const opacity = toks.filter((t) => /\.opacity$/.test(t.name) && t.value.type === 'number').map((t) => ({ name: name(t.name), value: String(t.value.n), usage: t.note || '' }));
  if (opacity.length) out.opacity = { tokens: opacity };
  out.meta = { source: 'visual-essay aesthetics.md', specHash: model.hash, map };
  return out;
}

const body = (text, heading) => `# ${heading}\n\n${text.replace(/^---\n[\s\S]*?\n---\n/, '').replace(/^#\s+.*\n/m, '').trim()}\n`;

function latest(root, name) {
  try { return JSON.parse(readIf(path.join(root, '.essay', name)) || 'null'); } catch { return null; }
}

export function handoff(root, model, diags) {
  const dir = path.join(root, 'handoff');
  const spec = specJson(model);
  const unconfirmed = [
    ...spec.tokens.filter((t) => t.src === 'agent').map((t) => `${t.file}:${t.line} token ${t.name} = ${t.raw}`),
    ...spec.rules.filter((r) => r.src === 'agent').map((r) => `${r.file}:${r.line} rule ${r.id} ${r.text}`),
  ];
  const rejections = {};
  for (const t of model.tokens.values()) {
    const m = t.name.match(/^rejection\.([^.]+)\.(.+)$/);
    if (m && !t.placeholder) (rejections[m[1]] = rejections[m[1]] || {})[m[2]] = t.raw;
  }
  const stills = walkFiles(path.join(root, 'review'), ['.png']).map((f) => rel(root, f));
  const stage = getStage(root);
  const before = blockers(root, model, diags);
  const variants = Object.fromEntries(Object.entries(loadVariants(root, model).variants).map(([name, v]) => [name, { file: v.file, note: v.note, overrides: Object.fromEntries(v.overrides.map((o) => [o.token, o.raw])) }]));
  const ledger = ledgerStats(root).data;
  const bundle = {
    format: 'visual-essay-handoff/2',
    generated_at: new Date().toISOString(),
    how_to_continue: 'Give this file to Claude with any stills you want judged. The four spec files inside are the source of truth; Claude returns edited spec files that must pass `essay.mjs validate`.',
    hash: model.hash,
    profile: (readIf(path.join(root, '.essay', 'profile')) || 'flat').trim(),
    stage: { name: stage, before_next: before },
    variants,
    ledger,
    files: Object.fromEntries(Object.entries(model.files).map(([, f]) => [f.name, f.text])),
    spec,
    diagnostics: diags,
    unconfirmed,
    rejections,
    results: { lint: latest(root, 'last-lint.json'), measure: latest(root, 'last-measure.json'), run: latest(root, 'run.json'), verdict: latest(root, 'verdict.json') },
    stills,
  };
  const written = [];
  const put = (p, text) => { writeFile(path.join(dir, p), text); written.push(`handoff/${p}`); };
  put('essay-handoff.json', JSON.stringify(bundle, null, 2) + '\n');

  const errors = diags.filter((d) => d.level === 'error');
  const md = [
    '# Hand-off',
    '',
    `Spec hash ${model.hash}. Generated ${bundle.generated_at}.`,
    `Profile ${bundle.profile}. Stage ${stage}.${before.length ? ` Before the next stage: ${before.join('; ')}.` : ''}`,
    '',
    '## Files',
    ...Object.entries(spec.files).map(([n, f]) => `- ${n}: ${f.status}`),
    ...spec.missing.map((n) => `- ${n}: missing`),
    '',
    `## Unconfirmed agent proposals (${unconfirmed.length})`,
    ...(unconfirmed.length ? unconfirmed.map((u) => `- ${u}`) : ['- none']),
    '',
    '## Open questions',
    ...Object.entries(spec.questions).flatMap(([n, qs]) => qs.map((q) => `- ${n}: ${q}`)).concat(Object.values(spec.questions).some((q) => q.length) ? [] : ['- none']),
    '',
    `## Validation errors (${errors.length})`,
    ...(errors.length ? errors.map((d) => `- ${d.file}:${d.line} ${d.code} ${d.msg}`) : ['- none']),
    '',
    `## Rejections logged (${Object.keys(rejections).length})`,
    ...Object.entries(rejections).map(([id, r]) => `- ${id} ${r.scene || ''}: ${r.what || ''} — "${r.why || ''}" → ${r.rule || 'no rule yet'}`),
    '',
    `## Variants (${Object.keys(variants).length})`,
    ...(Object.keys(variants).length ? Object.entries(variants).map(([n, v]) => `- ${n}: ${Object.entries(v.overrides).map(([t, r]) => `${t} = ${r}`).join(', ')}${v.note ? ` (${v.note})` : ''}`) : ['- none']),
    '',
    '## Ledger',
    ledger.events ? `- ${ledger.changes} change(s): ${ledger.kept} kept, ${ledger.reverted} reverted` : '- empty',
    ...(ledger.events ? [`- ${ledger.gate_runs} gate run(s), ${ledger.gate_failed} failed; ${ledger.writes_denied} write(s) denied; ${ledger.stops_held} stop(s) held`, `- rules that failed most: ${Object.entries(ledger.rules).map(([r, n]) => `${r} ×${n}`).join(', ') || 'none'}`] : []),
    '',
    `## Stills (${stills.length})`,
    ...stills.slice(0, 40).map((s) => `- ${s}`),
    '',
  ].join('\n');
  put('HANDOFF.md', md);

  if (model.files.aesthetics) {
    put('design-system/project/tokens.json', JSON.stringify(designSystemTokens(model), null, 2) + '\n');
    put('design-system/project/README.md', body(model.files.aesthetics.text, model.files.aesthetics.parsed.front.title || 'Look'));
    if (model.files.design) put('design-system/project/Structure.md', body(model.files.design.text, 'Structure'));
    if (model.files.motion) put('design-system/project/Motion.md', body(model.files.motion.text, 'Motion'));
    if (model.files.taste) put('design-system/project/Taste.md', body(model.files.taste.text, 'Taste'));
  }
  return written;
}

// Reads a Claude Design System tokens.json and reports where aesthetics.md differs. With write, updates the value cells.
export function importTokens(root, model, file, write) {
  const ds = JSON.parse(fs.readFileSync(path.resolve(root, file), 'utf8'));
  const map = (ds.meta && ds.meta.map) || {};
  const changes = [];
  const added = [];
  const theme = ds.color && ds.color.themes && ds.color.themes[0] ? ds.color.themes[0].id : null;
  const find = (dsName, guesses) => {
    const n = map[dsName] || guesses.find((g) => model.tokens.has(g));
    return n ? model.tokens.get(n) : null;
  };
  const consider = (tk, dsName, to, same) => {
    if (!tk) { added.push(`${dsName} = ${to}`); return; }
    if (!same(tk)) changes.push({ token: tk.name, file: tk.file, line: tk.line, cell: tk.cell, from: tk.raw, to });
  };
  for (const t of (ds.color && ds.color.tokens) || []) {
    const v = typeof t.value === 'string' ? t.value : t.value && (t.value[theme] || Object.values(t.value)[0]);
    if (!v || !/^#[0-9a-f]{3,8}$/i.test(v)) continue;
    consider(find(t.name, [`color.${t.name}`, t.name.replace(/-/g, '.')]), t.name, normHex(v), (tk) => tk.value.type === 'color' && tk.value.hex === normHex(v));
  }
  for (const [fam, ns] of [['spacing', 'space'], ['radius', 'radius'], ['opacity', 'surface']]) {
    for (const t of (ds[fam] && ds[fam].tokens) || []) {
      const tk = find(t.name, [`${ns}.${t.name}`, `${ns}.${t.name.replace(new RegExp(`^${ns}-`), '')}`, t.name.replace(/-/g, '.')]);
      const want = parseValue(String(t.value));
      consider(tk, t.name, String(t.value), (k) => {
        if (k.value.type === 'number' && want.type === 'number') return k.value.n === want.n && (k.value.unit || 'px') === (want.unit || 'px') || (fam === 'opacity' && k.value.n === want.n);
        if (k.value.type === 'length') { const p = lengthPx(k.value, model.viewport); return want.type === 'number' && Math.abs(p - want.n) < 0.06; }
        return k.raw === String(t.value);
      });
    }
  }
  for (const g of (ds.type && ds.type.groups) || []) {
    for (const s of g.styles || []) {
      const role = s.name;
      const fam = ds.type.families && ds.type.families[s.family || g.family];
      const first = fam ? fam.split(',')[0].replace(/["']/g, '').trim() : null;
      const pairs = [['family', first], ['weight', s.fontWeight], ['tracking', s.letterSpacing]];
      for (const [key, val] of pairs) {
        if (val === undefined || val === null) continue;
        const tk = model.tokens.get(`type.${role}.${key}`);
        if (!tk) continue;
        const want = parseValue(String(val));
        const same = key === 'family' ? tk.raw === String(val) : tk.value.type === 'number' && want.type === 'number' && tk.value.n === want.n;
        if (!same) changes.push({ token: tk.name, file: tk.file, line: tk.line, cell: tk.cell, from: tk.raw, to: String(val) });
      }
      const size = model.tokens.get(`type.${role}.size`);
      if (size && s.fontSize && size.value.type === 'number') {
        const want = parseValue(String(s.fontSize));
        if (want.type === 'number' && want.n !== size.value.n) changes.push({ token: size.name, file: size.file, line: size.line, cell: size.cell, from: size.raw, to: String(s.fontSize) });
      }
    }
  }
  let written = false;
  if (write && changes.length) {
    const p = path.join(root, SPEC_FILES.aesthetics);
    const lines = fs.readFileSync(p, 'utf8').split('\n');
    for (const c of changes.filter((x) => x.file === SPEC_FILES.aesthetics)) {
      const cells = splitRow(lines[c.line - 1]);
      cells[c.cell] = c.to;
      lines[c.line - 1] = `| ${cells.map((x) => x.replace(/\|/g, '\\|')).join(' | ')} |`;
    }
    const text = lines.join('\n').replace(/^(---\n[\s\S]*?)status:\s*approved/m, '$1status: draft');
    fs.writeFileSync(p, text);
    written = true;
  }
  return { changes, added, written };
}
