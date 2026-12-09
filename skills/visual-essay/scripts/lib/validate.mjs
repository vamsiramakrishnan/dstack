// Builds the model from the four spec files and reports every defect with file, line and code.
import path from 'node:path';
import { SPEC_FILES, KINDS, OWNER, PARTS, REQUIRED_SECTIONS, BANNED, EXPECT, DIAG } from './schema.mjs';
import { parseSpec } from './parse.mjs';
import { parseValue, parseRange, rangeProblem } from './values.mjs';
import { parseAssertions, analyze, evaluate, staticBound, Skip } from './expr.mjs';
import { readIf, sha, words, norm, globMatch, profilePaths } from './util.mjs';

const WARN = new Set(['R03', 'R05', 'O02', 'X03', 'A03', 'E01', 'G01', 'S04']);
const SOFT_WHEN_DRAFT = new Set(['S03', 'P09']);

export function evalContext(model, extra = {}) {
  return {
    token: (n) => model.tokens.get(n),
    glob: (p) => [...model.tokens.values()].filter((t) => globMatch(p, t.name)),
    viewport: model.viewport,
    ...extra,
  };
}

// opts: { override: {kind: text}, localOnly: bool, only: [kinds], strict: bool, templates: bool }
export function loadModel(root, opts = {}) {
  const diags = [];
  const model = { root, files: {}, missing: [], tokens: new Map(), rules: [], scenes: [], observations: {}, viewport: { w: 1440, h: 900 }, hash: '' };

  for (const [kind, name] of Object.entries(SPEC_FILES)) {
    if (opts.only && !opts.only.includes(kind)) continue;
    const text = opts.override && opts.override[kind] !== undefined ? opts.override[kind] : readIf(path.join(root, name));
    if (text === null) { model.missing.push(kind); continue; }
    model.files[kind] = { name, text, parsed: parseSpec(text, name) };
  }
  model.hash = sha(Object.keys(SPEC_FILES).map((k) => (model.files[k] ? norm(model.files[k].text) : '')).join('\n\u0000\n'));

  const add = (kind, line, code, msg, level) => {
    const f = model.files[kind];
    const approved = f && f.parsed.front.status === 'approved';
    let lvl = level || (WARN.has(code) ? 'warn' : 'error');
    if (SOFT_WHEN_DRAFT.has(code)) lvl = approved ? 'error' : 'warn';
    if (opts.strict && lvl === 'warn') lvl = 'error';
    diags.push({ file: SPEC_FILES[kind], kind, line: line || 1, code, level: lvl, msg: msg || DIAG[code] });
  };

  // ---- per-file checks ----
  for (const [kind, f] of Object.entries(model.files)) {
    const p = f.parsed;
    const K = KINDS[kind];
    for (const dg of p.diags) add(kind, dg.line, dg.code, dg.msg);
    if (!p.front.spec || !KINDS[p.front.spec]) add(kind, 1, 'F01', `frontmatter needs \`spec: ${kind}\``);
    else if (p.front.spec !== kind) add(kind, 1, 'F02', `\`spec: ${p.front.spec}\` does not match ${f.name}`);
    if (!['draft', 'approved'].includes(p.front.status)) add(kind, 1, 'F03');
    const approved = p.front.status === 'approved';

    for (const s of REQUIRED_SECTIONS) if (!p.sections.some((x) => x.name === s)) add(kind, 1, 'S01', `section "## ${s}" is missing`);
    for (const l of p.leftovers) add(kind, l.line, 'S02', `not a ${l.section === 'Observations' ? 'well-formed observation (`- O1 [reference] fact`)' : 'rule (`- ' + K.prefix + '10 text \\`check\\` \\`src\\``)'}: "${l.text.slice(0, 60)}"`);
    if (p.instructions.length) add(kind, p.instructions[0].line, 'S03', `${p.instructions.length} template instruction line(s) starting with ">" remain`);

    const obs = new Set();
    for (const o of p.observations) { if (obs.has(o.id)) add(kind, o.line, 'O01', `${o.id} is used twice`); obs.add(o.id); }
    model.observations[kind] = p.observations;
    const cited = new Set();
    const srcOk = (src, line, what) => {
      if (!src) { add(kind, line, 'P08', `${what} has no src; use an observation ID, \`me\` or \`agent\``); return; }
      if (/^O\d+$/.test(src)) { if (!obs.has(src)) add(kind, line, 'P08', `${what} cites ${src}, which is not in this file's Observations`); else cited.add(src); } else if (!['me', 'agent'].includes(src)) add(kind, line, 'P08', `${what} has unknown src \`${src}\``);
      if (src === 'agent' && approved) add(kind, line, 'A01', `${what} is still tagged \`agent\`; confirm it (\`me\`), cite an observation, or remove it`);
    };

    // tokens
    const seen = new Map();
    for (const t of p.tokens) {
      const what = `token ${t.name}`;
      if (!/^[a-z][a-z0-9]*(\.[A-Za-z0-9_-]+)+$/.test(t.name)) { add(kind, t.line, 'P01', `\`${t.name}\`: use lower-case namespace, then dotted segments`); continue; }
      const ns = t.name.split('.')[0];
      if (OWNER[ns] !== kind) {
        add(kind, t.line, 'P02', OWNER[ns] ? `\`${ns}.*\` belongs in ${SPEC_FILES[OWNER[ns]]}` : `unknown namespace \`${ns}\`; ${f.name} owns: ${K.owns.join(', ')}`);
        continue;
      }
      if (seen.has(t.name)) { add(kind, t.line, 'P03', `${what} is also defined on line ${seen.get(t.name)}`); continue; }
      seen.set(t.name, t.line);
      const src = t.table === 'matrix' && !t.hasSrcCol ? 'me' : t.src;
      srcOk(src, t.line, what);
      const entry = { name: t.name, kind, file: f.name, line: t.line, cell: t.cell, srcCell: t.srcCell, raw: t.raw, src, note: t.note, rangeRaw: t.range, value: { type: 'string', s: t.raw }, range: { kind: 'fixed' } };
      if (/^<[^>]*>$/.test(t.raw) || /<[a-z][^>]*>/i.test(t.raw)) {
        add(kind, t.line, 'P09', `${what} still holds a placeholder`);
        entry.placeholder = true;
      } else {
        entry.value = parseValue(t.raw);
        const want = EXPECT.find(([re]) => re.test(t.name));
        if (want && !want[1].includes(entry.value.type)) add(kind, t.line, 'P04', `${what}: "${t.raw}" is ${entry.value.type}; expected ${want[1].join(' or ')}`);
        const range = parseRange(t.range);
        if (!range) add(kind, t.line, 'P06', `${what}: range "${t.range}" is not fixed, a..b, >=a, <=b or one-of: x, y`);
        else {
          entry.range = range;
          const prob = rangeProblem(entry.value, range);
          if (prob) add(kind, t.line, 'P05', `${what}: ${prob}`);
        }
      }
      model.tokens.set(t.name, entry);
    }
    for (const name of seen.keys()) {
      const child = [...seen.keys()].find((n) => n.startsWith(name + '.'));
      if (child) add(kind, seen.get(name), 'P07', `token ${name} is a value, and ${child} treats it as a group`);
    }

    // rules
    const ids = new Set();
    let eye = 0;
    for (const r of p.rules) {
      const m = r.id.match(/^([A-Z])(\d{2,3})$/);
      const [lo, hi] = PARTS[r.part];
      if (!m || m[1] !== K.prefix) add(kind, r.line, 'R01', `${r.id}: IDs in ${f.name} start with ${K.prefix}`);
      else if (Number(m[2]) < lo || Number(m[2]) > hi) add(kind, r.line, 'R01', `${r.id}: "${r.part}" rules are numbered ${K.prefix}${lo} to ${K.prefix}${hi}`);
      if (ids.has(r.id)) add(kind, r.line, 'R01', `${r.id} is used twice`);
      ids.add(r.id);
      if (r.check.length !== 1 || r.src.length !== 1) add(kind, r.line, 'R02', `${r.id} needs exactly one check tag (spec, code, measure, eye) and one src tag at the end of the line`);
      else srcOk(r.src[0], r.line, `rule ${r.id}`);
      const check = r.check[0];
      if (!r.text) add(kind, r.line, 'R01', `${r.id} has no text`);
      if (words(r.text) > 20) add(kind, r.line, 'R03', `${r.id} has ${words(r.text)} words; the limit is 20`);
      const plain = r.text.replace(/`[^`]*`/g, ' ').toLowerCase();
      const bad = BANNED.filter((w) => new RegExp(`\\b${w}\\b`).test(plain));
      if (bad.length) add(kind, r.line, 'R04', `${r.id} uses "${bad.join('", "')}"; state a number, a token or an identifier`);
      if (r.part === "Don't" && !/[.;:]\s+\S/.test(r.text)) add(kind, r.line, 'R05', `${r.id} names no replacement; add a second sentence that says what to use`);
      if (check === 'eye') { eye++; if (r.asserts.length) add(kind, r.asserts[0].line, 'R06', `${r.id} is an eye rule; remove the assert or change the check tag`); } else if (check && !r.asserts.length) add(kind, r.line, 'R06', `${r.id} is tagged \`${check}\` and has no \`assert:\` line; add one or tag it \`eye\``);
      const rule = { id: r.id, kind, file: f.name, line: r.line, part: r.part, text: r.text, check, src: r.src[0], scope: r.scope, asserts: [] };
      for (const a of r.asserts) {
        let parsed;
        try { parsed = parseAssertions(a.raw); } catch (e) { add(kind, a.line, 'R07', `${r.id}: ${e.message}`); continue; }
        for (const one of parsed) {
          const info = analyze(one.ast);
          const allowed = { spec: ['spec'], code: ['code', 'spec'], measure: ['measure', 'spec'] }[check] || [];
          const outside = [...info.domains].filter((dm) => !allowed.includes(dm));
          if (check !== 'eye' && outside.length) add(kind, a.line, 'R08', `${r.id} is tagged \`${check}\`, and "${one.src}" needs \`${outside[0]}\``);
          else if ((check === 'code' || check === 'measure') && !info.domains.has(check)) add(kind, a.line, 'R08', `${r.id}: "${one.src}" needs tokens only; tag the rule \`spec\``);
          rule.asserts.push({ src: one.src, ast: one.ast, info, line: a.line });
        }
      }
      model.rules.push(rule);
    }
    if (kind !== 'taste' && p.rules.length >= 4 && eye / p.rules.length > 0.5) add(kind, (p.sections.find((s) => s.name === 'Do') || {}).line, 'E01', `${eye} of ${p.rules.length} rules are \`eye\`; move what can be measured to spec, code or measure`);
    for (const o of p.observations) if (!cited.has(o.id)) add(kind, o.line, 'O02', `${o.id} is not cited by any token or rule`);
    if (approved) for (const q of p.questions) add(kind, q.line, 'A02', `open question remains: "${q.text.slice(0, 60)}"`);
  }

  // ---- derived model ----
  const vp = model.tokens.get('viewport.desktop');
  if (vp && vp.value.type === 'size') model.viewport = { w: vp.value.w, h: vp.value.h };
  const sceneIds = [];
  for (const t of model.tokens.values()) {
    const m = t.name.match(/^scene\.([^.]+)\.(.+)$/);
    if (!m) continue;
    let sc = model.scenes.find((s) => s.id === m[1]);
    if (!sc) { sc = { id: m[1], line: t.line }; model.scenes.push(sc); sceneIds.push(m[1]); }
    sc[m[2]] = t.raw;
  }

  // ---- token references and read direction ----
  for (const rule of model.rules) {
    const K = KINDS[rule.kind];
    for (const a of rule.asserts) {
      for (const ref of a.info.tokens) {
        const ns = ref.split('.')[0];
        const owner = OWNER[ns];
        if (!owner) { add(rule.kind, a.line, 'R09', `${rule.id}: \`${ref}\` is not a token, a function or a measured value`); continue; }
        if (owner !== rule.kind && !K.reads.includes(owner)) { add(rule.kind, a.line, 'R10', `${rule.id} reads \`${ref}\` from ${SPEC_FILES[owner]}; ${rule.file} may read: ${K.reads.map((k) => SPEC_FILES[k]).join(', ') || 'no other file'}`); continue; }
        if (opts.localOnly && owner !== rule.kind) continue;
        if (!model.files[owner]) { add(rule.kind, a.line, 'R09', `${rule.id}: \`${ref}\` cannot be checked until ${SPEC_FILES[owner]} exists`, 'warn'); continue; }
        const hit = ref.includes('*') ? [...model.tokens.keys()].some((n) => globMatch(ref, n)) : model.tokens.has(ref);
        if (!hit) add(rule.kind, a.line, 'R09', `${rule.id}: no token matches \`${ref}\``);
      }
    }
    if (rule.scope && model.files.design && !opts.localOnly) for (const s of rule.scope) if (!sceneIds.includes(s)) add(rule.kind, rule.line, 'R11', `${rule.id}: scene ${s} is not in design.md`);
  }

  if (!opts.localOnly) {
    const ctx = evalContext(model);
    // ---- duplicates, contradictions, overlaps ----
    const groups = new Map();
    for (const rule of model.rules) {
      for (const a of rule.asserts) {
        const b = staticBound(a.ast, ctx);
        if (!b) continue;
        if (!groups.has(b.key)) groups.set(b.key, []);
        groups.get(b.key).push({ rule, a, ...b });
      }
    }
    for (const list of groups.values()) {
      for (let i = 1; i < list.length; i++) {
        for (let j = 0; j < i; j++) {
          const [x, y] = [list[i], list[j]];
          if (x.rule.id === y.rule.id) continue;
          // Scoped rules only meet when they share a scene. An unscoped rule meets every rule.
          if (x.rule.scope && y.rule.scope && !x.rule.scope.some((sc) => y.rule.scope.includes(sc))) continue;
          if (x.lo === y.lo && x.hi === y.hi) add(x.rule.kind, x.a.line, 'X01', `${x.rule.id} repeats the assertion of ${y.rule.id} (${y.rule.file}): "${x.a.src}". Keep it in one file`);
          else if (Math.max(x.lo, y.lo) > Math.min(x.hi, y.hi)) add(x.rule.kind, x.a.line, 'X02', `${x.rule.id} ("${x.a.src}") contradicts ${y.rule.id} ("${y.a.src}")`);
          else add(x.rule.kind, x.a.line, 'X03', `${x.rule.id} and ${y.rule.id} both constrain ${x.key}; merge them`);
        }
      }
    }
    // ---- a name that one rule forbids and another requires ----
    const forbidden = new Map();
    const required = [];
    for (const list of groups.values()) {
      for (const g of list) {
        const m = g.key.match(/^(uses|calls|assigns)\(([^)]*)\)$/);
        if (!m) continue;
        const names = m[2].split(',').map((s) => s.trim());
        if (m[1] === 'uses' && g.hi === 0) forbidden.set(names[0], g.rule);
        if (g.lo >= 1) required.push({ names, rule: g.rule, a: g.a });
      }
    }
    for (const rq of required) for (const n of rq.names) if (forbidden.has(n) && forbidden.get(n).id !== rq.rule.id) add(rq.rule.kind, rq.a.line, 'X04', `${rq.rule.id} requires \`${n}\`, and ${forbidden.get(n).id} forbids it`);

    // ---- spec assertions are evaluated now ----
    for (const rule of model.rules) {
      if (rule.check !== 'spec') continue;
      for (const a of rule.asserts) {
        try {
          const r = evaluate(a.ast, ctx);
          if (!r.ok) add(rule.kind, a.line, 'X05', `${rule.id} fails: ${a.src} → ${r.value}, needs ${r.bound}`);
        } catch (e) {
          if (!(e instanceof Skip) && !/unknown token|no token/.test(e.message)) add(rule.kind, a.line, 'R07', `${rule.id}: ${e.message}`);
        }
      }
    }
    // ---- generated tokens freshness ----
    const gen = readIf(path.join(root, opts.out || 'src', 'tokens.js'));
    if (gen) {
      const m = gen.match(/spec-hash: ([0-9a-f]+)/);
      if (m && m[1] !== model.hash && Object.keys(model.files).length) add(Object.keys(model.files)[0], 1, 'G01', `${opts.out || 'src'}/tokens.js was generated from an older spec; run \`essay.mjs compile\``);
    }
    // ---- rows copied unchanged from the template ----
    if (opts.templates !== false) {
      for (const [kind, f] of Object.entries(model.files)) {
        const tpl = readIf(path.join(profilePaths((readIf(path.join(root, '.essay', 'profile')) || 'flat').trim()).templates, SPEC_FILES[kind]));
        if (!tpl || norm(tpl) === norm(f.text)) continue;
        const tplRows = new Set(tpl.split('\n').map((l) => l.trim().replace(/\s+/g, ' ')).filter((l) => /^(\||- O\d+ )/.test(l) && !/^\|[\s:|-]+\|$/.test(l)));
        const kept = [];
        f.text.split('\n').forEach((l, idx) => {
          const t = l.trim().replace(/\s+/g, ' ');
          if (tplRows.has(t) && !/^\|\s*(token|type|scene|rejection)\s*\|/i.test(t)) kept.push(idx + 1);
        });
        if (kept.length) add(kind, kept[0], 'A03', `${kept.length} observation or parameter row(s) are unchanged from the template (lines ${kept.slice(0, 8).join(', ')}${kept.length > 8 ? ', …' : ''}); confirm that this essay's references support them`);
      }
    }
  }

  const order = Object.values(SPEC_FILES);
  diags.sort((a, b) => order.indexOf(a.file) - order.indexOf(b.file) || a.line - b.line);
  return { model, diags };
}

export function formatDiags(diags) {
  return diags.map((d) => `${d.file}:${d.line}: ${d.level === 'error' ? 'error' : 'warn '} ${d.code} ${d.msg}`).join('\n');
}

export function summary(model, diags) {
  const errors = diags.filter((d) => d.level === 'error').length;
  const warns = diags.length - errors;
  const files = Object.entries(SPEC_FILES).map(([kind, name]) => {
    const f = model.files[kind];
    if (!f) return `${name}: missing`;
    const rules = model.rules.filter((r) => r.kind === kind);
    const toks = [...model.tokens.values()].filter((t) => t.kind === kind);
    const agent = rules.filter((r) => r.src === 'agent').length + toks.filter((t) => t.src === 'agent').length;
    const by = (c) => rules.filter((r) => r.check === c).length;
    return `${name}: ${f.parsed.front.status || 'no status'}, ${toks.length} tokens, ${rules.length} rules (spec ${by('spec')}, code ${by('code')}, measure ${by('measure')}, eye ${by('eye')}), ${agent} unconfirmed`;
  });
  return { errors, warns, text: `${files.join('\n')}\n${errors} error(s), ${warns} warning(s). spec-hash ${model.hash}` };
}
