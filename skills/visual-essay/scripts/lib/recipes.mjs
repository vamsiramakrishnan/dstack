// Recipes. A recipe is one tested capability: a module, the tokens it reads, the rules it brings and its cost.
// `recipe add` copies the module. The tokens and rules go into the spec through the normal, gated path.
import fs from 'node:fs';
import path from 'node:path';
import { readIf, SKILL_DIR } from './util.mjs';

const DIR = path.join(SKILL_DIR, 'resources', 'recipes');

function front(text) {
  const m = text.match(/^---\n([\s\S]*?)\n---\n?/);
  const out = {};
  if (m) for (const line of m[1].split('\n')) { const k = line.match(/^([\w-]+):\s*(.*)$/); if (k) out[k[1]] = k[2].trim(); }
  return { meta: out, body: m ? text.slice(m[0].length) : text };
}

export function listRecipes() {
  let names = [];
  try { names = fs.readdirSync(DIR).filter((n) => fs.existsSync(path.join(DIR, n, 'recipe.md'))).sort(); } catch { return []; }
  return names.map((name) => {
    const { meta } = front(readIf(path.join(DIR, name, 'recipe.md')) || '');
    return { name, layer: meta.layer || '', does: meta.does || '', cost: meta.cost || '', needs: meta.needs || '' };
  });
}

export function showRecipe(name) {
  const text = readIf(path.join(DIR, name, 'recipe.md'));
  return text === null ? null : text;
}

// `seen` holds the recipes already handled in this run, so a shared dependency is copied and reported once.
export function addRecipe(root, name, into = 'src/recipes', seen = new Set()) {
  const from = path.join(DIR, name);
  if (!fs.existsSync(path.join(from, 'recipe.md'))) return { error: `no recipe named ${name}. Known: ${listRecipes().map((r) => r.name).join(', ')}` };
  const { meta, body } = front(readIf(path.join(from, 'recipe.md')));
  if (seen.has(name)) return { done: [], body };
  seen.add(name);
  const done = [];
  // A recipe may need others (ascii-pass needs post). Those come first.
  for (const dep of (meta.needs || '').split(',').map((x) => x.trim()).filter(Boolean)) {
    const r = addRecipe(root, dep, into, seen);
    if (r.error) return r;
    done.push(...r.done);
  }
  for (const f of fs.readdirSync(from)) {
    if (f === 'recipe.md') continue;
    const dst = path.join(root, into, f);
    if (fs.existsSync(dst)) { done.push(`kept     ${into}/${f}`); continue; }
    fs.mkdirSync(path.dirname(dst), { recursive: true });
    fs.copyFileSync(path.join(from, f), dst);
    done.push(`created  ${into}/${f}`);
  }
  return { done, body };
}
