// The ledger. Every check and every decision appends one line to .essay/ledger.jsonl.
// `essay.mjs stats` reads it back, so waste is a number and not an impression.
import fs from 'node:fs';
import path from 'node:path';
import { readIf } from './util.mjs';
import { getStage } from './stage.mjs';

const file = (root) => path.join(root, '.essay', 'ledger.jsonl');

// event: { event: 'gate' | 'measure' | 'review' | 'change' | 'deny' | 'hold' | 'stage' | 'variant', ... }
export function logEvent(root, event) {
  try {
    fs.mkdirSync(path.dirname(file(root)), { recursive: true });
    fs.appendFileSync(file(root), JSON.stringify({ at: new Date().toISOString(), stage: getStage(root), ...event }) + '\n');
  } catch { /* the ledger never blocks work */ }
}

export function readLedger(root) {
  return (readIf(file(root)) || '').split('\n').filter(Boolean).map((l) => { try { return JSON.parse(l); } catch { return null; } }).filter(Boolean);
}

const pct = (a, b) => (b ? `${Math.round((100 * a) / b)}%` : 'n/a');

export function ledgerStats(root) {
  const ev = readLedger(root);
  const of = (name) => ev.filter((e) => e.event === name);
  const changes = of('change');
  const kept = changes.filter((c) => c.kept).length;
  const gates = of('gate');
  const gateFail = gates.filter((g) => !g.ok).length;
  const reviews = of('review');
  const counts = new Map();
  for (const e of ev) for (const r of e.rules || []) counts.set(r, (counts.get(r) || 0) + 1);
  const top = [...counts.entries()].sort((a, b) => b[1] - a[1]).slice(0, 8);
  const byStage = {};
  for (const e of ev) byStage[e.stage] = (byStage[e.stage] || 0) + 1;
  const data = {
    events: ev.length,
    since: ev[0] ? ev[0].at : null,
    changes: changes.length,
    kept,
    reverted: changes.length - kept,
    reverted_share: changes.length ? (changes.length - kept) / changes.length : null,
    gate_runs: gates.length,
    gate_failed: gateFail,
    writes_denied: of('deny').length,
    stops_held: of('hold').length,
    reviews: reviews.length,
    reviews_failed: reviews.filter((r) => !r.ok).length,
    variants_picked: of('variant').length,
    rules: Object.fromEntries(top),
    by_stage: byStage,
  };
  if (!ev.length) return { data, text: 'The ledger is empty. `gate`, `measure`, `review-verify` and `log` each add a line.' };
  const text = [
    `ledger: ${ev.length} events since ${data.since.slice(0, 10)}`,
    `changes: ${changes.length} (${kept} kept, ${data.reverted} reverted; ${pct(data.reverted, changes.length)} reverted)`,
    `gate runs: ${gates.length} (${gateFail} failed; ${pct(gateFail, gates.length)})`,
    `writes denied by hooks: ${data.writes_denied}. stops held by hooks: ${data.stops_held}`,
    `reviews: ${reviews.length} (${data.reviews_failed} failed)`,
    `variants picked: ${data.variants_picked}`,
    top.length ? `rules that failed most: ${top.map(([r, n]) => `${r} ×${n}`).join(', ')}` : 'no rule has failed yet',
    `by stage: ${Object.entries(byStage).map(([s, n]) => `${s} ${n}`).join(', ')}`,
  ].join('\n');
  return { data, text };
}
