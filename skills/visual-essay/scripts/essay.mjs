#!/usr/bin/env node
// visual-essay: parse, validate, compile and check the four spec files of a visual essay.
import fs from 'node:fs';
import path from 'node:path';
import { SPEC_FILES, DIAG, KINDS, STAGES } from './lib/schema.mjs';
import { loadModel, formatDiags, summary } from './lib/validate.mjs';
import { compile, reviewPacket } from './lib/compile.mjs';
import { loadVariants, pickVariant } from './lib/variants.mjs';
import { getStage, setStage, gatesBlock, nextStage, blockers, stageText, ORDER } from './lib/stage.mjs';
import { logEvent, ledgerStats } from './lib/ledger.mjs';
import { parseArgs, readIf, writeFile, SKILL_DIR, rel, profilePaths, PROFILES } from './lib/util.mjs';

const pad = (s, n) => String(s).padEnd(n);
const HELP = `visual-essay — spec tooling for scroll-driven three.js essays

Usage: node essay.mjs <command> [options]     (run from the project root, or pass --root <dir>)

The four spec files live in the project root. One namespace has one owner.
${Object.entries(KINDS).map(([k, v]) => `  ${pad(k + '.md', 15)}owns ${v.owns.join(', ')}\n  ${pad('', 15)}may read ${v.reads.map((r) => r + '.md').join(', ') || 'no other file'}`).join('\n')}

Start
  init [--profile ${PROFILES.join('|')}] [--scaffold] [--absolute-hooks]
                                 copy the profile's four templates and scaffold; install hooks and the AGENTS.md block
  stage [next | <name>] [--force]   show the stage and what blocks the next one; advance when nothing blocks
                                 stages: ${ORDER.map((s) => `${s} (${STAGES[s].gates === 'block' ? 'gates block' : 'gates inform'})`).join(', ')}

Write the spec
  draft <image ...> --brief "<request>" [--size WxH] [--title t] [--force]
                                 measure the references and write draft aesthetics.md, design.md and taste.md
  observe <image> [--label n]    measure a reference image: colours, shares, lightness, horizontal lines
  validate [--strict] [--json]   report every defect as file:line code message
  explain <code>                 say what a diagnostic code means (example: explain R06)
  status                         file status, rule counts, unconfirmed agent proposals, errors

Explore
  variant [list]                 list variants/<name>.md, each a table of token overrides
  variant pick <name>            write a variant's values into the spec files, with src \`me\`
  capture --variants [a,b]       one still per scene for the base look and each variant, tiled side by side
  measure --variants             which variant breaks which measure rule
  recipe [list | show <name> | add <name>]   tested capabilities: module, tokens, rules, cost

Build against it
  compile [--out src]            write src/tokens.js, src/tokens.css, src/variants.js and .essay/*.json
  lint [--src src]               run every code rule on the parsed source       needs @babel/parser
  capture [--url U] [--headed]   stills at ?p= per scene and viewport, plus run metrics   needs playwright, pngjs
  measure [png ...] [--variants] [--json]   run every measure rule on stills in review/; --variants adds each variant's stills   needs pngjs
  review-packet [--scene S1] [--motion]   reviewer prompt with the eye rules to judge
  review-verify [file]           check a verdict: complete, every eye rule passes, reviewer prefers B
  gate [--full] [--block] [--strict]   validate + lint (+ measure and verdicts); exit 1 on failure once the stage blocks
                                 --block: exit 1 on failure in every stage. --strict: also count warnings as errors

Account for the work
  log "<change>" --rule <ID> (--kept | --reverted)   record one iteration in the ledger; --kept makes review/ the new baseline
  stats [--json]                 read the ledger: changes kept and reverted, failed gates, rules that fail most

Move between tools
  handoff                        write handoff/: one JSON bundle and a Claude Design System project
  import-tokens <tokens.json> [--write]   apply token edits made in Claude Design to aesthetics.md
  hook <Event>                   Antigravity hook entry; reads the event JSON on stdin

Exit code: 0 pass, 1 a check failed, 2 the command could not run.
References in the skill folder: resources/INTERFACES.md, resources/FORMAT.md.
`;

const { flags, rest } = parseArgs(process.argv.slice(2));
const cmd = rest[0];
const DIR_CMDS = new Set(['init', 'validate', 'status', 'compile', 'lint', 'capture', 'gate', 'stats', 'handoff']);
let rootArg = flags.root;
if (!rootArg && DIR_CMDS.has(cmd) && rest[1] && fs.existsSync(rest[1]) && fs.statSync(rest[1]).isDirectory()) {
  rootArg = rest.splice(1, 1)[0];
}
const root = path.resolve(rootArg || process.cwd());
const out = (s) => process.stdout.write(s.endsWith('\n') ? s : s + '\n');
process.stdout.on('error', (e) => { if (e.code === 'EPIPE') process.exit(0); });
const save = (name, data) => writeFile(path.join(root, '.essay', name), JSON.stringify(data, null, 2) + '\n');

function requireSpec() {
  if (Object.values(SPEC_FILES).some((f) => fs.existsSync(path.join(root, f)))) return true;
  out(`No spec files in ${root}. Run \`essay.mjs init\` first.`);
  process.exitCode = 2;
  return false;
}

function copyTree(from, done, dir = '') {
  for (const e of fs.readdirSync(path.join(from, dir), { withFileTypes: true })) {
    const r = path.join(dir, e.name);
    if (e.isDirectory()) { copyTree(from, done, r); continue; }
    const dst = path.join(root, r);
    if (fs.existsSync(dst)) { done.push(`kept     ${r}`); continue; }
    fs.mkdirSync(path.dirname(dst), { recursive: true });
    fs.copyFileSync(path.join(from, r), dst);
    done.push(`created  ${r}`);
  }
}

async function main() {
  if (!cmd || cmd === 'help' || flags.help) return out(HELP);

  if (cmd === 'hook') {
    const { runHook } = await import('./lib/hook.mjs');
    const stdin = process.stdin.isTTY ? '' : await new Promise((res) => { let s = ''; process.stdin.on('data', (c) => { s += c; }); process.stdin.on('end', () => res(s)); process.stdin.on('error', () => res(s)); });
    return out(JSON.stringify(await runHook(rest[1], stdin)));
  }

  if (cmd === 'explain') {
    const code = (rest[1] || '').toUpperCase();
    return out(DIAG[code] ? `${code}: ${DIAG[code]}` : `Unknown code. Known: ${Object.keys(DIAG).join(' ')}`);
  }

  if (cmd === 'recipe') {
    const { listRecipes, showRecipe, addRecipe } = await import('./lib/recipes.mjs');
    const sub = rest[1] || 'list';
    if (sub === 'list') {
      for (const r of listRecipes()) out(`${pad(r.name, 18)}${pad(r.layer, 7)}${r.does}\n${pad('', 25)}cost: ${r.cost}`);
      return out('\nShow one with `recipe show <name>`. Copy its module with `recipe add <name>`.');
    }
    if (sub === 'show') { const t = showRecipe(rest[2] || ''); if (t === null) { out(`no recipe named ${rest[2]}`); process.exitCode = 2; return; } return out(t); }
    if (sub === 'add') {
      const r = addRecipe(root, rest[2] || '');
      if (r.error) { out(r.error); process.exitCode = 2; return; }
      out(r.done.join('\n'));
      return out(`\nThe module is in place. The recipe's tokens and rules are not: add them to the spec files yourself, tagged \`agent\`.\n\n${r.body.trim()}`);
    }
    out('usage: essay.mjs recipe [list | show <name> | add <name>]'); process.exitCode = 2; return;
  }

  if (cmd === 'init') {
    const profile = typeof flags.profile === 'string' ? flags.profile : (readIf(path.join(root, '.essay', 'profile')) || 'flat').trim();
    if (!PROFILES.includes(profile)) { out(`unknown profile "${profile}". Known: ${PROFILES.join(', ')}`); process.exitCode = 2; return; }
    const pp = profilePaths(profile);
    const done = [`profile  ${profile}`];
    for (const name of Object.values(SPEC_FILES)) {
      const dst = path.join(root, name);
      if (fs.existsSync(dst)) { done.push(`kept     ${name}`); continue; }
      fs.copyFileSync(path.join(pp.templates, name), dst);
      done.push(`created  ${name}`);
    }
    writeFile(path.join(root, '.essay', 'profile'), profile + '\n');
    if (!fs.existsSync(path.join(root, '.essay', 'stage'))) { setStage(root, 'sketch'); done.push('stage    sketch'); }
    // hooks.json: add or replace the "visual-essay" entry, keep everything else
    const script = rel(root, path.join(SKILL_DIR, 'scripts', 'essay.mjs'));
    const scriptCmd = (script.startsWith('..') || flags['absolute-hooks'] ? path.join(SKILL_DIR, 'scripts', 'essay.mjs') : script).replace(/\\/g, '/');
    const hooksPath = path.join(root, '.agents', 'hooks.json');
    let hooks = {};
    try { hooks = JSON.parse(readIf(hooksPath) || '{}'); } catch { hooks = {}; }
    hooks['visual-essay'] = JSON.parse(readIf(path.join(SKILL_DIR, 'resources', 'hooks.json')).replaceAll('__ESSAY__', scriptCmd))['visual-essay'];
    writeFile(hooksPath, JSON.stringify(hooks, null, 2) + '\n');
    done.push('updated  .agents/hooks.json (entry "visual-essay")');
    // AGENTS.md block
    const agentsPath = path.join(root, 'AGENTS.md');
    const block = readIf(path.join(SKILL_DIR, 'resources', 'agents-block.md')).replaceAll('__ESSAY__', scriptCmd);
    const cur = readIf(agentsPath) || '';
    if (/<!-- visual-essay:start -->[\s\S]*<!-- visual-essay:end -->/.test(cur)) writeFile(agentsPath, cur.replace(/<!-- visual-essay:start -->[\s\S]*<!-- visual-essay:end -->/, block.trim()));
    else writeFile(agentsPath, (cur ? cur.replace(/\s*$/, '\n\n') : '') + block.trim() + '\n');
    done.push('updated  AGENTS.md (visual-essay block)');
    if (flags.scaffold) {
      copyTree(pp.scaffold, done);
      copyTree(path.join(SKILL_DIR, 'resources', 'runtime'), done, '');
      // A profile names the recipes its scaffold uses. Their modules are copied into src/recipes.
      let meta = {};
      try { meta = JSON.parse(readIf(path.join(pp.templates, '..', 'profile.json')) || '{}'); } catch { meta = {}; }
      if (Array.isArray(meta.recipes) && meta.recipes.length) {
        const { addRecipe } = await import('./lib/recipes.mjs');
        const seen = new Set();
        for (const name of meta.recipes) { const r = addRecipe(root, name, 'src/recipes', seen); done.push(...(r.done || [`error    ${r.error}`])); }
      }
    }
    out(done.join('\n'));
    return out('\nNext: npm i --save-exact three && npm i -D vite @babel/parser pngjs jpeg-js playwright && npx playwright install chromium\nThen run `essay.mjs stage` to see what the current stage asks for.\nHook commands use a path relative to the project root. If the hooks do not fire, run init again with --absolute-hooks.');
  }

  if (cmd === 'draft') {
    const { draft, formatDraft } = await import('./lib/draft.mjs');
    const files = rest.slice(1).map((f) => path.resolve(f));
    const r = await draft(root, files, { brief: flags.brief, size: flags.size, title: flags.title, force: !!flags.force });
    out(flags.json ? JSON.stringify(r, null, 2) : formatDraft(r));
    if (r.error) { process.exitCode = 2; return; }
    if (r.written.length) logEvent(root, { event: 'draft', files: r.written, references: files.length });
    return;
  }

  if (cmd === 'observe') {
    if (!rest[1]) { out('usage: essay.mjs observe <reference.png|jpg> [--label name]'); process.exitCode = 2; return; }
    const { observe, formatObserve } = await import('./lib/observe.mjs');
    for (const f of rest.slice(1)) {
      const r = await observe(root, f);
      out(flags.json ? JSON.stringify(r, null, 2) : formatObserve(r, flags.label));
      if (r.error) process.exitCode = 2;
    }
    return;
  }

  if (cmd === 'stats') {
    const s = ledgerStats(root);
    return out(flags.json ? JSON.stringify(s.data, null, 2) : s.text);
  }

  if (cmd === 'log') {
    if (!rest[1] || (!flags.kept && !flags.reverted)) { out('usage: essay.mjs log "<what changed>" --rule <ID> (--kept | --reverted)'); process.exitCode = 2; return; }
    logEvent(root, { event: 'change', text: rest.slice(1).join(' '), rule: typeof flags.rule === 'string' ? flags.rule : null, rules: typeof flags.rule === 'string' && flags.reverted ? [flags.rule] : [], kept: !!flags.kept });
    out(`logged: ${flags.kept ? 'kept' : 'reverted'}. ${ledgerStats(root).text.split('\n')[1]}`);
    // A kept change becomes the state that the next change is compared with.
    if (flags.kept) {
      const { saveBaseline } = await import('./lib/capture.mjs');
      const n = saveBaseline(root);
      if (n) out(`baseline: ${n} file(s) from review/ are now the A side in .essay/baseline/.`);
    } else out('baseline unchanged. Capture again after the revert so that review/ shows the kept state.');
    return;
  }

  if (!requireSpec()) return;
  const { model, diags } = loadModel(root, { strict: !!flags.strict, out: flags.out });
  const vr = loadVariants(root, model);
  diags.push(...vr.diags);
  const errors = diags.filter((d) => d.level === 'error');
  const stage = getStage(root);
  const blocking = gatesBlock(root) || !!flags.strict || !!flags.block;

  switch (cmd) {
    case 'validate': {
      if (flags.json) {
        // Other tools (dstack's jury) read the rules, tokens and approval state from here instead of parsing the files.
        const files = Object.fromEntries(Object.entries(model.files).map(([k, f]) => [k, f.parsed.front.status || null]));
        const tokens = [...model.tokens.values()].map((t) => ({ name: t.name, raw: t.raw, src: t.src, file: t.file, placeholder: !!t.placeholder }));
        const rules = model.rules.map((r) => ({ id: r.id, file: r.file, part: r.part, check: r.check, src: r.src, text: r.text, scope: r.scope || null }));
        out(JSON.stringify({ hash: model.hash, stage, files, missing: model.missing, tokens, rules, diagnostics: diags }, null, 2));
      }
      else { if (diags.length) out(formatDiags(diags)); out(summary(model, diags).text); }
      process.exitCode = errors.length ? 1 : 0;
      return;
    }
    case 'status': {
      out(summary(model, diags).text);
      out(`\n${stageText(root, model, diags)}`);
      const agent = [...model.tokens.values()].filter((t) => t.src === 'agent').map((t) => `  ${t.file}:${t.line} ${t.name} = ${t.raw}`).concat(model.rules.filter((r) => r.src === 'agent').map((r) => `  ${r.file}:${r.line} ${r.id} ${r.text}`));
      if (agent.length) out(`\nUnconfirmed agent proposals (${agent.length}):\n${agent.join('\n')}`);
      if (errors.length) out(`\nErrors:\n${formatDiags(errors)}`);
      process.exitCode = errors.length ? 1 : 0;
      return;
    }
    case 'stage': {
      const want = rest[1];
      if (!want) return out(stageText(root, model, diags));
      const target = want === 'next' ? nextStage(stage) : want;
      if (!target || !STAGES[target]) { out(want === 'next' ? `${stage} is the last stage.` : `unknown stage "${want}". Stages: ${ORDER.join(', ')}`); process.exitCode = 2; return; }
      const forward = ORDER.indexOf(target) - ORDER.indexOf(stage);
      const need = forward > 0 ? blockers(root, model, diags) : [];
      if ((forward > 1 || need.length) && !flags.force) {
        out(forward > 1 ? `${target} is more than one stage ahead of ${stage}. Use --force to skip.` : `cannot enter the ${target} stage yet:\n${need.map((n) => `  - ${n}`).join('\n')}\nUse --force only when the user asks for it.`);
        process.exitCode = 1;
        return;
      }
      setStage(root, target);
      logEvent(root, { event: 'stage', from: stage, to: target, forced: !!flags.force });
      return out(stageText(root, model, diags));
    }
    case 'variant': {
      const sub = rest[1] || 'list';
      if (sub === 'list') {
        const names = Object.keys(vr.variants);
        if (!names.length) return out('No variants. Add variants/<name>.md with a `| token | value |` table of overrides, then compile.');
        for (const n of names) out(`${pad(n, 16)}${vr.variants[n].overrides.length} override(s)  ${vr.variants[n].note}\n${vr.variants[n].overrides.map((o) => `${pad('', 16)}${o.token} = ${o.raw}  (base ${model.tokens.get(o.token).raw})`).join('\n')}`);
        if (vr.diags.length) out(formatDiags(vr.diags));
        return out('\nCompare them with `capture --variants`. Keep one with `variant pick <name>`.');
      }
      if (sub === 'pick') {
        if (vr.diags.some((d) => d.level === 'error')) { out(formatDiags(vr.diags)); out('fix the variant files first.'); process.exitCode = 1; return; }
        const r = pickVariant(root, model, vr.variants, rest[2] || '');
        if (r.error) { out(r.error); process.exitCode = 2; return; }
        for (const c of r.changes) out(`${c.file}:${c.line} ${c.token}: ${c.from} → ${c.to}`);
        logEvent(root, { event: 'variant', name: rest[2], tokens: r.changes.map((c) => c.token) });
        return out(`picked ${rest[2]}: ${r.changes.length} value(s) written with src \`me\`.${r.redraft.length ? ` ${r.redraft.join(', ')} returned to draft and need approval again.` : ''}\nNext: essay.mjs validate, then essay.mjs compile.`);
      }
      out('usage: essay.mjs variant [list | pick <name>]'); process.exitCode = 2; return;
    }
    case 'compile': {
      if (errors.length) { out(formatDiags(errors)); out(`compile stopped: ${errors.length} error(s).`); process.exitCode = 1; return; }
      const fresh = loadModel(root, { out: flags.out }).model;
      const written = compile(fresh, root, flags.out || 'src');
      out(written.length ? `wrote ${written.join(', ')}` : 'generated files are already current');
      return;
    }
    case 'review-packet': return out(reviewPacket(model, flags.scene, flags.motion ? 'motion' : 'still'));
    case 'review-verify': {
      const { verifyVerdict } = await import('./lib/review.mjs');
      const r = verifyVerdict(root, model, rest[1]);
      for (const p of r.problems) out(`error verdict: ${p}`);
      for (const f of r.fails || []) out(`fail  ${f}`);
      out(r.ok ? 'verdict complete; every eye rule passes; reviewer prefers B.' : 'verdict does not pass.');
      logEvent(root, { event: 'review', kind: r.verdict && r.verdict.kind === 'motion' ? 'motion' : 'still', ok: r.ok, rules: (r.fails || []).map((f) => f.split(' ')[0]).filter((id) => /^[A-Z]\d+$/.test(id)) });
      process.exitCode = r.ok ? 0 : 1;
      return;
    }
    case 'lint': {
      const { lint, formatLint } = await import('./lib/lint.mjs');
      const r = await lint(root, model, { src: flags.src });
      out(formatLint(r));
      if (r.skipped && !r.violations) { process.exitCode = 2; return; }
      save('last-lint.json', { at: new Date().toISOString(), hash: model.hash, ...r });
      process.exitCode = r.violations.length ? 1 : 0;
      return;
    }
    case 'measure': {
      const { measure, formatMeasure } = await import('./lib/measure.mjs');
      const r = await measure(root, model, rest.slice(1), { variants: !!flags.variants });
      out(flags.json ? JSON.stringify(r, null, 2) : formatMeasure(r));
      if (r.skipped) { process.exitCode = 2; return; }
      // A comparison of variants is not a result for the base look: it is neither saved nor counted against a rule.
      if (!flags.variants) save('last-measure.json', { at: new Date().toISOString(), hash: model.hash, ...r });
      logEvent(root, { event: 'measure', ok: !r.failed, failed: r.failed, rules: flags.variants ? [] : r.rules, variants: !!flags.variants });
      process.exitCode = r.failed ? 1 : 0;
      return;
    }
    case 'capture': {
      const mod = await import('./lib/capture.mjs');
      if (flags.variants) {
        const names = typeof flags.variants === 'string' ? flags.variants.split(',').map((s) => s.trim()).filter(Boolean) : [];
        const r = await mod.captureVariants(root, model, { url: flags.url, headed: !!flags.headed, out: flags.dir, names });
        if (r.skipped) { out(`capture skipped: ${r.skipped}`); process.exitCode = 2; return; }
        for (const s of r.sheets) out(`${s.file}: left to right — ${s.order.join(', ')}`);
        return out(`${r.stills.length} still(s). Show the sheets to the user, then run \`variant pick <name>\`.`);
      }
      const r = await mod.capture(root, model, { url: flags.url, headed: !!flags.headed, out: flags.dir });
      if (r.skipped) { out(`capture skipped: ${r.skipped}`); process.exitCode = 2; return; }
      const { notes, ...numbers } = r.run;
      out(`${r.stills.length} still(s) in review/.\nrun: ${JSON.stringify(numbers)}`);
      for (const n of notes) out(`note: ${n}`);
      if (!mod.hasBaseline(root)) {
        const n = mod.saveBaseline(root, flags.dir);
        if (n) out(`baseline: ${n} file(s) saved to .essay/baseline/ as the first kept state.`);
      }
      return;
    }
    case 'gate': {
      const { lint, formatLint } = await import('./lib/lint.mjs');
      let fail = errors.length;
      const rules = [];
      if (errors.length) out(formatDiags(errors));
      const stale = diags.filter((d) => d.code === 'G01');
      if (stale.length) { out(formatDiags(stale)); fail += stale.length; }
      const l = await lint(root, model, { src: flags.src });
      out(formatLint(l));
      if (l.violations) { fail += l.violations.length; rules.push(...l.violations.map((v) => v.id)); save('last-lint.json', { at: new Date().toISOString(), hash: model.hash, ...l }); } else if (fs.existsSync(path.join(root, flags.src || 'src'))) { out('gate: the source cannot be checked until lint can run.'); fail++; }
      if (flags.full) {
        const { measure, formatMeasure } = await import('./lib/measure.mjs');
        const { verifyVerdict } = await import('./lib/review.mjs');
        const m = await measure(root, model, []);
        out(formatMeasure(m));
        if (!m.skipped) { fail += m.failed; rules.push(...m.rules); save('last-measure.json', { at: new Date().toISOString(), hash: model.hash, ...m }); }
        for (const f of ['.essay/verdict.json', '.essay/verdict-motion.json']) {
          if (f.includes('motion') && !fs.existsSync(path.join(root, f))) continue;
          const v = verifyVerdict(root, model, f);
          if (!v.ok) { out(`${f}: ${[...v.problems, ...(v.fails || [])].join('; ')}`); fail++; }
        }
      }
      logEvent(root, { event: 'gate', ok: !fail, failures: fail, full: !!flags.full, rules: [...new Set(rules)] });
      out(fail ? `gate: ${fail} failure(s).${blocking ? '' : ` Stage ${stage}: failures inform and do not block.`}` : 'gate: pass.');
      process.exitCode = fail && blocking ? 1 : 0;
      return;
    }
    case 'handoff': {
      const { handoff } = await import('./lib/handoff.mjs');
      out(`wrote ${handoff(root, model, diags).join(', ')}`);
      return;
    }
    case 'import-tokens': {
      if (!rest[1]) { out('usage: essay.mjs import-tokens <tokens.json> [--write]'); process.exitCode = 2; return; }
      const { importTokens } = await import('./lib/handoff.mjs');
      const r = importTokens(root, model, rest[1], !!flags.write);
      for (const c of r.changes) out(`${c.file}:${c.line} ${c.token}: ${c.from} → ${c.to}`);
      for (const a of r.added) out(`new in the design system, add a row by hand: ${a}`);
      out(r.changes.length ? (r.written ? `applied ${r.changes.length} change(s); aesthetics.md is now draft. Validate, then ask the user to approve.` : `${r.changes.length} change(s). Run again with --write to apply.`) : 'no differences.');
      return;
    }
    default:
      out(`Unknown command "${cmd}".\n\n${HELP}`);
      process.exitCode = 2;
  }
}

main().catch((e) => { process.stderr.write(`essay.mjs: ${e.stack || e.message}\n`); process.exitCode = 2; });
