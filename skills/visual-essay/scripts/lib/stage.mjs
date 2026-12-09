// Stages. An essay moves sketch → block → refine → polish.
// In sketch and block the gates inform. In refine and polish they block.
import path from 'node:path';
import { STAGES, SPEC_FILES } from './schema.mjs';
import { readIf, writeFile } from './util.mjs';

export const ORDER = Object.keys(STAGES);

// A project without a stage file keeps the strict behaviour.
export function getStage(root) {
  const s = (readIf(path.join(root, '.essay', 'stage')) || '').trim();
  return STAGES[s] ? s : 'refine';
}
export const setStage = (root, name) => writeFile(path.join(root, '.essay', 'stage'), name + '\n');
export const gatesBlock = (root) => STAGES[getStage(root)].gates === 'block';
export const nextStage = (stage) => ORDER[ORDER.indexOf(stage) + 1] || null;

// What must hold before the essay leaves its current stage.
export function blockers(root, model, diags) {
  const stage = getStage(root);
  const approved = (k) => !!model.files[k] && model.files[k].parsed.front.status === 'approved';
  const clean = (k) => !!model.files[k] && !diags.some((d) => d.kind === k && d.level === 'error');
  const json = (name) => { try { return JSON.parse(readIf(path.join(root, '.essay', name)) || 'null'); } catch { return null; } };
  const need = [];
  const want = (ok, text) => { if (!ok) need.push(text); };
  if (stage === 'sketch') {
    want(clean('aesthetics'), 'aesthetics.md validates without errors');
    want(approved('aesthetics'), 'the user has approved aesthetics.md');
  } else if (stage === 'block') {
    for (const k of ['design', 'motion']) {
      want(clean(k), `${SPEC_FILES[k]} validates without errors`);
      want(approved(k), `the user has approved ${SPEC_FILES[k]}`);
    }
    const run = json('run.json');
    want(!!run && run.deterministic === 1, 'a capture run reports deterministic == 1');
    want(!!run && run.interface === 1, 'a capture run reports interface == 1 (the page sets the ready flag and exposes seek and stats)');
  } else if (stage === 'refine') {
    want(approved('taste'), 'the user has approved taste.md');
    want(!diags.some((d) => d.level === 'error'), 'validate reports no errors');
    const lint = json('last-lint.json');
    const meas = json('last-measure.json');
    want(!!lint && lint.hash === model.hash && Array.isArray(lint.violations) && !lint.violations.length, 'lint passes on the current spec');
    want(!!meas && meas.hash === model.hash && meas.failed === 0, 'measure passes on the current spec');
  }
  return need;
}

export function stageText(root, model, diags) {
  const stage = getStage(root);
  const need = blockers(root, model, diags);
  const next = nextStage(stage);
  const lines = [
    `stage: ${stage} (${ORDER.indexOf(stage) + 1} of ${ORDER.length}). Gates ${STAGES[stage].gates === 'block' ? 'block' : 'inform only'}.`,
    `goal: ${STAGES[stage].goal}`,
  ];
  if (!next) lines.push('This is the last stage. Release when `gate --full` passes on a production capture.');
  else if (need.length) lines.push(`before the ${next} stage:`, ...need.map((n) => `  - ${n}`));
  else lines.push(`ready for the ${next} stage. Run: essay.mjs stage next`);
  return lines.join('\n');
}
