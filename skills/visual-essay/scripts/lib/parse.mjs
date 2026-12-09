// Line-based parser for the four spec files. Every parsed item keeps its line number.
import { PARTS, CHECKS, META_COLS, OWNER, REQUIRED_SECTIONS, FREE_SECTIONS } from './schema.mjs';

const KNOWN_SECTIONS = [...REQUIRED_SECTIONS, ...FREE_SECTIONS];
const isSrcTag = (t) => /^(me|agent|O\d+)$/.test(t);
const isTag = (t) => CHECKS.includes(t) || isSrcTag(t);
const unquote = (s) => s.replace(/^`([^`]*)`$/, '$1').trim();

function sectionName(raw) {
  const s = raw.replace(/^\d+[.)]?\s+/, '').replace(/[’`]/g, "'").trim();
  return KNOWN_SECTIONS.find((k) => k.toLowerCase() === s.toLowerCase()) || s;
}

// Splits a table row on unescaped pipes.
export function splitRow(line) {
  const cells = [];
  let cur = '';
  const s = line.trim();
  for (let i = 0; i < s.length; i++) {
    if (s[i] === '\\' && s[i + 1] === '|') { cur += '|'; i++; } else if (s[i] === '|') { cells.push(cur); cur = ''; } else cur += s[i];
  }
  cells.push(cur);
  if (cells.length && !cells[0].trim()) cells.shift();
  if (cells.length && !cells[cells.length - 1].trim()) cells.pop();
  return cells.map((c) => c.trim());
}

function parseTable(rows, out) {
  if (rows.length < 2) return;
  const header = rows[0].cells.map((c) => unquote(c).toLowerCase());
  const body = rows.slice(1).filter((r) => !r.cells.every((c) => /^:?-+:?$/.test(c)));
  const col = (name) => header.indexOf(name);
  if (header[0] === 'token') {
    if (col('value') < 0) { out.diags.push({ line: rows[0].line, code: 'S04', msg: 'token table needs a `value` column' }); return; }
    for (const r of body) {
      const name = unquote(r.cells[0] || '');
      if (!name) continue;
      out.tokens.push({
        name,
        raw: unquote(r.cells[col('value')] || ''),
        range: col('range') >= 0 ? unquote(r.cells[col('range')] || '') : '',
        src: col('src') >= 0 ? unquote(r.cells[col('src')] || '') : '',
        note: col('note') >= 0 ? r.cells[col('note')] || '' : '',
        line: r.line,
        cell: col('value'),
        srcCell: col('src'),
        table: 'token',
      });
    }
    return;
  }
  if (OWNER[header[0]]) {
    const ns = header[0];
    for (const r of body) {
      const row = unquote(r.cells[0] || '');
      if (!row) continue;
      const src = col('src') >= 0 ? unquote(r.cells[col('src')] || '') : '';
      const noteCol = header.findIndex((h, i) => i > 0 && META_COLS.has(h) && h !== 'src');
      const note = noteCol >= 0 ? r.cells[noteCol] || '' : '';
      for (let j = 1; j < header.length; j++) {
        if (META_COLS.has(header[j])) continue;
        const raw = unquote(r.cells[j] || '');
        if (!raw || raw === '-' || raw.toLowerCase() === 'n/a') continue;
        out.tokens.push({ name: `${ns}.${row}.${header[j]}`, raw, range: '', src, note, line: r.line, cell: j, srcCell: col('src'), table: 'matrix', row, hasSrcCol: col('src') >= 0 });
      }
    }
    return;
  }
  out.diags.push({ line: rows[0].line, code: 'S04', msg: `first header cell is \`${header[0]}\`; use \`token\` or a namespace such as \`type\` or \`scene\`` });
}

export function parseSpec(text, file) {
  const lines = String(text).replace(/\r\n?/g, '\n').split('\n');
  const out = {
    file, front: {}, sections: [], observations: [], tokens: [], rules: [], questions: [],
    instructions: [], leftovers: [], diags: [], lineCount: lines.length,
  };
  let i = 0;
  if ((lines[0] || '').trim() === '---') {
    i = 1;
    while (i < lines.length && lines[i].trim() !== '---') {
      const m = lines[i].match(/^([A-Za-z_][\w-]*):\s*(.*)$/);
      if (m) out.front[m[1]] = m[2].trim().replace(/^["']|["']$/g, '');
      i++;
    }
    out.frontEnd = i + 1;
    i++;
  } else {
    out.diags.push({ line: 1, code: 'F01', msg: 'file must start with a frontmatter block: ---, spec:, status:, ---' });
  }

  let section = null;
  let inFence = false;
  let inComment = false;
  let lastRule = null;
  for (; i < lines.length; i++) {
    const raw = lines[i];
    const ln = i + 1;
    const t = raw.trim();
    if (inFence) { if (t.startsWith('```')) inFence = false; continue; }
    if (t.startsWith('```')) { inFence = true; continue; }
    if (inComment) { if (t.includes('-->')) inComment = false; continue; }
    if (t.startsWith('<!--')) { if (!t.includes('-->')) inComment = true; continue; }
    if (!t) continue;
    let m;
    if (/^#\s+/.test(t)) continue;
    if ((m = t.match(/^##\s+(.*)$/))) {
      section = sectionName(m[1]);
      out.sections.push({ name: section, line: ln });
      lastRule = null;
      continue;
    }
    if (/^#{3,}\s/.test(t)) continue;
    if (t.startsWith('>')) { out.instructions.push({ line: ln, text: t }); continue; }
    if (t.startsWith('|')) {
      const rows = [];
      while (i < lines.length && lines[i].trim().startsWith('|')) { rows.push({ line: i + 1, cells: splitRow(lines[i]) }); i++; }
      i--;
      parseTable(rows, out);
      lastRule = null;
      continue;
    }
    if (lastRule && (m = raw.match(/^\s{2,}[-*]\s+(assert|scope):\s*(.+)$/))) {
      if (m[1] === 'assert') lastRule.asserts.push({ raw: m[2].trim(), line: ln });
      else lastRule.scope = m[2].split(',').map((s) => s.trim()).filter(Boolean);
      continue;
    }
    if (section in PARTS) {
      if (/^[-*]?\s*none( yet)?\.?$/i.test(t)) continue;
      if ((m = t.match(/^[-*]\s+([A-Z]\d{2,3})\s+(.*)$/))) {
        let body = m[2];
        const tags = [];
        let mm;
        while ((mm = body.match(/\s*`([^`]+)`\s*$/)) && isTag(mm[1].trim())) { tags.unshift(mm[1].trim()); body = body.slice(0, mm.index); }
        lastRule = {
          id: m[1], part: section, text: body.trim(), tags,
          check: tags.filter((x) => CHECKS.includes(x)), src: tags.filter(isSrcTag),
          asserts: [], scope: null, line: ln,
        };
        out.rules.push(lastRule);
        continue;
      }
      out.leftovers.push({ line: ln, text: t, section });
      continue;
    }
    lastRule = null;
    if (section === 'Observations') {
      if (/^[-*]?\s*none( yet)?\.?$/i.test(t)) continue;
      if ((m = t.match(/^[-*]\s+(O\d+)\s+\[([^\]]+)\]\s+(.+)$/))) out.observations.push({ id: m[1], label: m[2].trim(), text: m[3].trim(), line: ln });
      else out.leftovers.push({ line: ln, text: t, section });
      continue;
    }
    if (section === 'Open questions') {
      if (/^[-*]?\s*none( yet)?\.?$/i.test(t)) continue;
      if ((m = t.match(/^[-*]\s+(.+)$/))) out.questions.push({ text: m[1].trim(), line: ln });
      continue;
    }
    // Any other text (labels between tables, Notes) is prose for people. The machine ignores it.
  }
  return out;
}
