// Reviewer verdicts are data. This checks that a verdict is complete and that it passes.
import path from 'node:path';
import { readIf } from './util.mjs';
import { eyeRules } from './compile.mjs';

export function verifyVerdict(root, model, file = '.essay/verdict.json') {
  const text = readIf(path.resolve(root, file));
  if (text === null) return { ok: false, problems: [`${file} does not exist`] };
  let v;
  try { v = JSON.parse(text); } catch (e) { return { ok: false, problems: [`${file} is not JSON: ${e.message}`] }; }
  const problems = [];
  const fails = [];
  if (!['A', 'B'].includes(v.prefers)) problems.push('`prefers` must be "A" or "B"');
  const kind = v.kind === 'motion' ? 'motion' : 'still';
  if (kind === 'still') {
    if (!v.first_seen || typeof v.first_seen.a !== 'string' || typeof v.first_seen.b !== 'string') problems.push('`first_seen` needs strings `a` and `b`');
    if (typeof v.remove !== 'string') problems.push('`remove` must name one element, or "none"');
  } else if (typeof v.moves_together !== 'string' || typeof v.no_role !== 'string') problems.push('a motion verdict needs strings `moves_together` and `no_role`');
  const scene = typeof v.scene === 'string' ? v.scene : null;
  const rules = eyeRules(model, kind, scene);
  const given = v.rules && typeof v.rules === 'object' ? v.rules : {};
  for (const r of rules) {
    const g = given[r.id];
    if (!g || typeof g.pass !== 'boolean') { problems.push(`rule ${r.id} has no verdict`); continue; }
    if (!g.pass) {
      if (!g.why) problems.push(`rule ${r.id} fails without a \`why\``);
      fails.push(`${r.id} ${r.text} — ${g.why || 'no reason given'}`);
    }
  }
  for (const id of Object.keys(given)) if (!rules.some((r) => r.id === id)) problems.push(`verdict names ${id}, which is not a ${kind} eye rule in scope`);
  if (v.prefers === 'A') fails.push('the reviewer prefers the previous render (A); revert the change');
  return { ok: !problems.length && !fails.length, problems, fails, verdict: v };
}
