// Self-test for the validator, the compiler, the hooks, stages, variants, the ledger, recipes and the measures.
// Run: node test/run.mjs
// With ESSAY_TEST_MODULES=<node_modules that holds @babel/parser and pngjs> it also runs the source and measure checks.
// Each case edits a copy of the templates and names the diagnostic code that must appear.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { loadModel } from '../scripts/lib/validate.mjs';
import { compile } from '../scripts/lib/compile.mjs';
import { runHook } from '../scripts/lib/hook.mjs';
import { handoff, importTokens, designSystemTokens } from '../scripts/lib/handoff.mjs';
import { SKILL_DIR, PROFILES, profilePaths } from '../scripts/lib/util.mjs';
import { loadVariants, variantsJs, pickVariant } from '../scripts/lib/variants.mjs';
import { getStage, setStage, gatesBlock, nextStage, blockers } from '../scripts/lib/stage.mjs';
import { logEvent, ledgerStats } from '../scripts/lib/ledger.mjs';
import { listRecipes, addRecipe } from '../scripts/lib/recipes.mjs';
import { analyse } from '../scripts/lib/measure.mjs';
import { saveBaseline, hasBaseline } from '../scripts/lib/capture.mjs';
import { lint } from '../scripts/lib/lint.mjs';
import { hexToRgb, rgbToLab } from '../scripts/lib/values.mjs';
import { execFileSync } from 'node:child_process';

const TPL = path.join(SKILL_DIR, 'resources', 'templates');
let pass = 0;
let fail = 0;
const ok = (cond, name, extra = '') => { if (cond) pass++; else { fail++; console.log(`FAIL ${name} ${extra}`); } };

function project(edit = {}, tpl = TPL) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'essay-'));
  for (const f of ['design.md', 'aesthetics.md', 'motion.md', 'taste.md']) {
    let text = fs.readFileSync(path.join(tpl, f), 'utf8');
    if (edit[f]) text = edit[f](text);
    if (text !== null) fs.writeFileSync(path.join(dir, f), text);
  }
  return dir;
}
const after = (anchor, add) => (t) => { if (!t.includes(anchor)) throw new Error(`anchor not found: ${anchor}`); return t.replace(anchor, anchor + '\n' + add); };
const swap = (a, b) => (t) => { if (!t.includes(a)) throw new Error(`text not found: ${a}`); return t.replace(a, b); };
const codes = (dir, opts) => loadModel(dir, opts).diags;
const expect = (name, edit, code, level = 'error') => {
  let diags;
  try { diags = codes(project(edit)); } catch (e) { ok(false, name, e.message); return; }
  ok(diags.some((d) => d.code === code && d.level === level), name, `wanted ${level} ${code}, got: ${[...new Set(diags.filter((d) => d.level === 'error' || d.code === code).map((d) => d.code))].join(' ') || 'nothing'}`);
};

// ---- baseline ----
{
  const diags = codes(project());
  ok(!diags.some((d) => d.level === 'error'), 'templates validate without errors', diags.filter((d) => d.level === 'error').map((d) => `${d.file}:${d.line} ${d.code}`).join(' '));
}

// ---- ownership and independence ----
expect('token in the wrong file', { 'aesthetics.md': after('| color.ink | #201e1f | fixed | O2 | darkest value; text on light fills |', '| scroll.fast | 1s | fixed | me | |') }, 'P02');
expect('unknown namespace', { 'design.md': after('| viewport.phone | 390x844 | fixed | me | |', '| vibe.level | 3 | fixed | me | |') }, 'P02');
expect('aesthetics may not read design', { 'aesthetics.md': after('  - assert: count(color.*) <= 8', '- A74 The horizon stays low. `spec` `me`\n  - assert: layout.horizon >= 0.5') }, 'R10');
expect('motion may not read aesthetics', { 'motion.md': after('  - assert: dur.camera <= scroll.units', '- M75 The field is a colour. `spec` `me`\n  - assert: count(color.*) >= 1') }, 'R10');
expect('unknown token in an assertion', { 'taste.md': after('  - assert: share(other) in threshold.other.share', '- T75 Nope stays low. `measure` `me`\n  - assert: share(color.nope) <= 0.1') }, 'R09');
expect('same assertion in two files', { 'design.md': after('  - assert: deps() <= 2', '- D41 Don\'t use orbit controls. Use scroll. `code` `me`\n  - assert: no-ident OrbitControls') }, 'X01');
expect('contradictory bounds', { 'taste.md': after('  - assert: share(other) in threshold.other.share', '- T75 The field stays small. `measure` `me`\n  - assert: share(color.field) <= 0.3') }, 'X02');
expect('overlapping bounds', { 'taste.md': after('  - assert: share(other) in threshold.other.share', '- T75 The field stays under 0.65. `measure` `me`\n  - assert: share(color.field) <= 0.65') }, 'X03', 'warn');
expect('scoped rules on different scenes do not collide', { 'taste.md': after('  - assert: share(other) in threshold.other.share', '- T75 The field is gone once the wall lifts. `measure` `me`\n  - assert: share(color.field) <= 0.1\n  - scope: S2') }, 'P09', 'warn');
{
  const diags = codes(project({ 'taste.md': after('  - assert: share(other) in threshold.other.share', '- T75 The field is gone once the wall lifts. `measure` `me`\n  - assert: share(color.field) <= 0.1\n  - scope: S2') }));
  ok(!diags.some((d) => d.code === 'X02' || d.code === 'X03'), 'no contradiction is reported across disjoint scopes');
}
expect('one rule requires what another forbids', { 'design.md': after('  - assert: uses(renderOrder) >= 1', '- D14 Poll on a timer. `code` `me`\n  - assert: require-call setInterval') }, 'X04');

// ---- values ----
expect('pure black breaks a spec rule', { 'aesthetics.md': swap('| color.ink | #201e1f |', '| color.ink | #000000 |') }, 'X05');
expect('low contrast breaks a spec rule', { 'aesthetics.md': swap('| color.paper | #f4efe8 |', '| color.paper | #5577cc |') }, 'X05');
expect('value outside its range', { 'motion.md': swap('| dur.base | 0.5 |', '| dur.base | 2.5 |') }, 'P05');
expect('wrong value type', { 'motion.md': swap('| ease.reveal | 0.18, 0.82, 0.24, 1 |', '| ease.reveal | fast |') }, 'P04');
expect('malformed range', { 'motion.md': swap('| dur.base | 0.5 | 0.25..0.9 |', '| dur.base | 0.5 | about half |') }, 'P06');
expect('duplicate token', { 'motion.md': after('| dur.base | 0.5 | 0.25..0.9 | O3 | |', '| dur.base | 0.6 | 0.25..0.9 | O3 | |') }, 'P03');
expect('token is both value and group', { 'motion.md': after('| dur.base | 0.5 | 0.25..0.9 | O3 | |', '| dur.base.fast | 0.3 | 0.25..0.9 | O3 | |') }, 'P07');
expect('missing src', { 'motion.md': swap('| dur.base | 0.5 | 0.25..0.9 | O3 | |', '| dur.base | 0.5 | 0.25..0.9 | | |') }, 'P08');
expect('src cites a missing observation', { 'motion.md': swap('| dur.base | 0.5 | 0.25..0.9 | O3 | |', '| dur.base | 0.5 | 0.25..0.9 | O9 | |') }, 'P08');

// ---- rules ----
expect('eye rule with an assert', { 'aesthetics.md': swap('Keep paint texture on flat fills, beneath the grain layer. `eye` `O6`', 'Keep paint texture on flat fills, beneath the grain layer. `eye` `O6`\n  - assert: no-literal hex') }, 'R06');
expect('code rule without an assert', { 'aesthetics.md': swap('  - assert: no-literal hex\n', '') }, 'R06');
expect('assert syntax error', { 'aesthetics.md': swap('contrast(color.ink, color.ground) >= 4.5;', 'contrast(color.ink color.ground) >= 4.5;') }, 'R07');
expect('unknown function', { 'aesthetics.md': swap('count(color.*) <= 8', 'howmany(color.*) <= 8') }, 'R07');
expect('spec rule that needs the source', { 'aesthetics.md': swap('  - assert: count(color.*) <= 8', '  - assert: uses(Fog) == 0') }, 'R08');
expect('code rule that needs only tokens', { 'design.md': swap('  - assert: deps() <= 2', '  - assert: count(scene.*.direction) >= 2') }, 'R08');
expect('ID outside its part range', { 'design.md': swap('- D13 Show', '- D45 Show') }, 'R01');
expect('ID with the wrong prefix', { 'taste.md': swap('- T10 Give', '- X10 Give') }, 'R01');
expect('duplicate ID', { 'taste.md': swap('- T11 Remove', '- T10 Remove') }, 'R01');
expect('rule without tags', { 'taste.md': swap('- T10 Give each scene one idea. `eye` `me`', '- T10 Give each scene one idea.') }, 'R02');
expect('rule that depends on an adjective', { 'taste.md': swap('- T10 Give each scene one idea.', '- T10 Keep each scene clean and modern.') }, 'R04');
expect('rule over 20 words', { 'taste.md': swap('- T10 Give each scene one idea.', '- T10 Give each scene one idea and one idea only and then check once more that there is one idea in it and no more.') }, 'R03', 'warn');
expect("Don't without a replacement", { 'taste.md': swap("- T40 Don't centre and mirror a layout. Use T12.", "- T40 Don't centre and mirror a layout") }, 'R05', 'warn');
expect('prose inside a rule section', { 'taste.md': after('## Do\n', 'Remember to make it feel right.') }, 'S02');
expect('unknown scene in scope', { 'taste.md': swap('  - assert: share(color.accent) in threshold.accent.share', '  - assert: share(color.accent) in threshold.accent.share\n  - scope: S9') }, 'R11');
expect('mostly eye rules', { 'design.md': swap('- D11 Cap the pixel ratio at `build.dpr.max`. `code` `agent`\n  - assert: require-call setPixelRatio\n- D12 Give every plane an explicit `renderOrder`, following `layout.order`. `code` `O4`\n  - assert: uses(renderOrder) >= 1', '- D11 Cap the pixel ratio. `eye` `agent`\n- D12 Order the planes. `eye` `O4`\n- D14 One. `eye` `me`\n- D15 Two. `eye` `me`\n- D16 Three. `eye` `me`\n- D17 Four. `eye` `me`\n- D18 Five. `eye` `me`\n- D19 Six. `eye` `me`') }, 'E01', 'warn');

// ---- structure ----
expect('missing section', { 'motion.md': swap('## Open questions', '## Later') }, 'S01');
expect('missing frontmatter', { 'motion.md': (t) => t.replace(/^---\n[\s\S]*?\n---\n/, '') }, 'F01');
expect('spec does not match the file', { 'motion.md': swap('spec: motion', 'spec: taste') }, 'F02');
expect('bad status', { 'motion.md': swap('status: draft', 'status: done') }, 'F03');
expect('duplicate observation', { 'motion.md': swap('- O2 [human-md.ai] Easings', '- O1 [human-md.ai] Easings') }, 'O01');
expect('observation never cited', { 'motion.md': after('- O7 [human-md.ai] Idle motion is a 3.5% scale breathe, a 14 px drift, and grain that shifts 6 times per 0.9 s.', '- O8 [human-md.ai] The header has two buttons.') }, 'O02', 'warn');
expect('unknown table', { 'motion.md': after('## Parameters\n', '| name | thing |\n|---|---|\n| a | b |\n') }, 'S04', 'warn');

// ---- approval gate ----
expect('approved with agent sources', { 'motion.md': swap('status: draft', 'status: approved') }, 'A01');
expect('approved with template instructions', { 'motion.md': swap('status: draft', 'status: approved') }, 'S03');
expect('approved with placeholders', { 'taste.md': swap('status: draft', 'status: approved') }, 'P09');
expect('approved with open questions', { 'motion.md': (t) => t.replace('status: draft', 'status: approved').replace('- none yet', '- Which easing for the camera?') }, 'A02');
expect('rows kept from the template', { 'motion.md': swap('| dur.base | 0.5 |', '| dur.base | 0.6 |') }, 'A03', 'warn');

// ---- missing files are tolerated while the set is being written ----
{
  const dir = project({ 'aesthetics.md': () => null, 'motion.md': () => null, 'taste.md': () => null });
  ok(!codes(dir).some((d) => d.level === 'error'), 'design.md alone validates');
}

// ---- compile ----
{
  const dir = project();
  const { model } = loadModel(dir);
  compile(model, dir);
  const js = fs.readFileSync(path.join(dir, 'src', 'tokens.js'), 'utf8');
  const css = fs.readFileSync(path.join(dir, 'src', 'tokens.css'), 'utf8');
  const mod = await import(path.join(dir, 'src', 'tokens.js'));
  ok(mod.tokens.color.field === '#0b41c2', 'tokens.js holds colours');
  ok(Array.isArray(mod.tokens.ease.exit) && mod.tokens.ease.exit[1] === -0.16, 'tokens.js holds easing curves');
  ok(mod.tokens.dur.base === 0.5 && mod.tokens.scroll.smooth === 1.7, 'tokens.js holds numbers without units');
  ok(mod.tokens.type.display.size.startsWith('clamp('), 'tokens.js keeps CSS lengths as strings');
  ok(mod.scenes.length === 2 && mod.scenes[0].id === 'S1', 'tokens.js exports the scenes');
  ok(!('intent' in mod.tokens) && !('essay' in mod.tokens), 'prose namespaces stay out of tokens.js');
  ok(css.includes('--color-field: #0b41c2;') && css.includes('--ease-camera: cubic-bezier(0.62, 0, 0.22, 1);'), 'tokens.css holds custom properties');
  ok(js.includes(`spec-hash: ${model.hash}`), 'tokens.js carries the spec hash');
  ok(!codes(dir).some((d) => d.code === 'G01'), 'fresh tokens raise no staleness warning');
  fs.appendFileSync(path.join(dir, 'motion.md'), '\n');
  fs.writeFileSync(path.join(dir, 'motion.md'), fs.readFileSync(path.join(dir, 'motion.md'), 'utf8').replace('| dur.base | 0.5 |', '| dur.base | 0.6 |'));
  ok(codes(dir).some((d) => d.code === 'G01'), 'a spec edit makes the tokens stale');

  // ---- hand-off and import ----
  const fresh = loadModel(dir);
  const files = handoff(dir, fresh.model, fresh.diags);
  ok(files.includes('handoff/essay-handoff.json') && files.includes('handoff/design-system/project/tokens.json'), 'handoff writes the bundle and the design-system project');
  const ds = designSystemTokens(fresh.model);
  ok(Array.isArray(ds.color.tokens) && ds.color.tokens.find((t) => t.name === 'field').value.default === '#0b41c2', 'design-system colours are a list with theme values');
  ok(ds.type.groups[0].styles.find((s) => s.name === 'display').fontSize === '100.8px', 'design-system type sizes are px at the desktop viewport');
  ok(ds.meta.map.field === 'color.field', 'design-system names map back to tokens');
  ds.color.tokens.find((t) => t.name === 'field').value.default = '#123456';
  fs.writeFileSync(path.join(dir, 'edited.json'), JSON.stringify(ds));
  const imp = importTokens(dir, fresh.model, 'edited.json', true);
  ok(imp.changes.length === 1 && imp.changes[0].token === 'color.field' && imp.written, 'import finds the one edited token');
  ok(fs.readFileSync(path.join(dir, 'aesthetics.md'), 'utf8').includes('| color.field | #123456 |'), 'import rewrites the value cell');
}

// ---- hooks ----
{
  const dir = project();
  const call = (event, input) => runHook(event, JSON.stringify({ workspacePaths: [dir], conversationId: 'c1', ...input }));
  const write = (file, CodeContent) => ({ toolCall: { name: 'write_to_file', args: { TargetFile: path.join(dir, file), CodeContent } } });
  const tpl = (f) => fs.readFileSync(path.join(TPL, f), 'utf8');

  let r = await call('PreToolUse', write('motion.md', tpl('motion.md')));
  ok(r.decision === 'allow', 'hook allows a valid spec write', JSON.stringify(r));
  r = await call('PreToolUse', write('motion.md', tpl('motion.md').replace('| dur.base | 0.5 |', '| dur.base | 9 |')));
  ok(r.decision === 'deny' && /P05/.test(r.reason), 'hook denies an invalid spec write', JSON.stringify(r));
  r = await call('PreToolUse', write('motion.md', tpl('motion.md').replace('status: draft', 'status: approved')));
  ok(r.decision === 'deny' && /A01/.test(r.reason), 'hook denies approval while agent sources remain', JSON.stringify(r).slice(0, 200));
  r = await call('PreToolUse', { toolCall: { name: 'replace_file_content', args: { TargetFile: path.join(dir, 'motion.md'), TargetContent: '| dur.base | 0.5 |', ReplacementContent: '| dur.base | 0.7 |' } } });
  ok(r.decision === 'allow', 'hook simulates a replace edit', JSON.stringify(r));
  r = await call('PreToolUse', { toolCall: { name: 'run_command', args: { CommandLine: 'ls' } } });
  ok(r.decision === 'allow', 'hook ignores other tools');
  const cwd = process.cwd();
  process.chdir(dir);
  r = await runHook('PreToolUse', 'not json');
  process.chdir(cwd);
  ok(r.decision === 'allow', 'hook fails open on bad input');
  ok(fs.existsSync(path.join(dir, '.essay', 'hook.log')), 'a hook error is logged');

  // the tools and arguments that Antigravity sends now, copied from a run of its CLI 1.6.4
  const now = (name, file, args) => ({ toolCall: { id: 't1', name, args: { Path: path.join(dir, file), ...args } } });
  const bad = tpl('motion.md').replace('| dur.base | 0.5 |', '| dur.base | 9 |');
  r = await call('PreToolUse', now('write_file', 'motion.md', { Content: tpl('motion.md'), Overwrite: true }));
  ok(r.decision === 'allow', 'hook allows a valid write_file', JSON.stringify(r));
  r = await call('PreToolUse', now('write_file', 'motion.md', { Content: bad, Overwrite: true }));
  ok(r.decision === 'deny' && /P05/.test(r.reason), 'hook denies an invalid write_file', JSON.stringify(r));
  r = await call('PreToolUse', now('edit_file', 'motion.md', { Target: '| dur.base | 0.5 |', Replacement: '| dur.base | 9 |' }));
  ok(r.decision === 'deny' && /P05/.test(r.reason), 'hook denies an invalid edit_file', JSON.stringify(r));
  r = await call('PreToolUse', now('edit_file', 'motion.md', { Edits: [{ Target: 'status: draft', Replacement: 'status:  draft' }, { Target: '| dur.base | 0.5 |', Replacement: '| dur.base | 9 |' }] }));
  ok(r.decision === 'deny' && /P05/.test(r.reason), 'hook reads every edit of one edit_file call', JSON.stringify(r));
  fs.mkdirSync(path.join(dir, 'src'), { recursive: true });
  fs.writeFileSync(path.join(dir, 'src', 'made.js'), '// GENERATED by visual-essay\n');
  r = await call('PreToolUse', now('write_file', 'src/made.js', { Content: 'x', Append: true }));
  ok(r.decision === 'deny' && /generated/.test(r.reason), 'hook protects a generated file from write_file', JSON.stringify(r));
  fs.rmSync(path.join(dir, 'src'), { recursive: true });
  fs.writeFileSync(path.join(dir, 'motion.md'), bad);
  await call('PostToolUse', now('edit_file', 'motion.md', { Target: 'a', Replacement: 'b' }));
  ok(/P05/.test(fs.readFileSync(path.join(dir, '.essay', 'status.json'), 'utf8')), 'an edit_file updates the status');
  r = await call('PreInvocation', {});
  ok(r.injectSteps && /P05/.test(r.injectSteps[0].systemMessage.systemMessage), 'the agent hears of a failure after its edit');
  fs.writeFileSync(path.join(dir, 'motion.md'), tpl('motion.md'));

  // the installed hooks must name the tools that the handler reads, or it never runs
  const installed = JSON.parse(fs.readFileSync(path.join(SKILL_DIR, 'resources', 'hooks.json'), 'utf8'))['visual-essay'];
  for (const event of ['PreToolUse', 'PostToolUse']) for (const tool of ['write_file', 'edit_file', 'write_to_file', 'replace_file_content', 'multi_replace_file_content']) {
    ok(new RegExp(`^(?:${installed[event][0].matcher})$`).test(tool), `hooks.json runs ${event} for ${tool}`);
  }
  fs.mkdirSync(path.join(dir, '.agents'), { recursive: true });
  fs.writeFileSync(path.join(dir, '.agents', 'hooks.json'), JSON.stringify({ 'visual-essay': { PreToolUse: [{ matcher: 'write_to_file|replace_file_content' }] } }));
  r = await call('SessionStart', {});
  ok(/names tools that Antigravity has retired/.test(r.injectSteps[0].systemMessage.systemMessage), 'SessionStart says that an older hooks.json checks nothing');
  fs.writeFileSync(path.join(dir, '.agents', 'hooks.json'), JSON.stringify({ 'visual-essay': installed }));
  r = await call('SessionStart', {});
  ok(!/retired/.test(r.injectSteps[0].systemMessage.systemMessage), 'SessionStart is quiet about a current hooks.json');

  // an approved file asks the user before it changes
  const approved = tpl('design.md').replace('status: draft', 'status: approved');
  fs.writeFileSync(path.join(dir, 'design.md'), approved);
  r = await call('PreToolUse', { toolCall: { name: 'replace_file_content', args: { TargetFile: path.join(dir, 'design.md'), TargetContent: '| layout.horizon | 0.77 |', ReplacementContent: '| layout.horizon | 0.75 |' } } });
  ok(r.decision === 'deny' || r.decision === 'force_ask', 'hook guards an approved file', JSON.stringify(r).slice(0, 160));
  fs.writeFileSync(path.join(dir, 'design.md'), tpl('design.md'));

  r = await call('SessionStart', {});
  ok(r.injectSteps && /spec status/.test(r.injectSteps[0].systemMessage.systemMessage), 'SessionStart injects the status');
  r = await call('Stop', { fullyIdle: true });
  ok(r.decision === 'stop', 'Stop lets a clean project stop', JSON.stringify(r));
  fs.writeFileSync(path.join(dir, 'motion.md'), tpl('motion.md').replace('| dur.base | 0.5 |', '| dur.base | 9 |'));
  r = await call('Stop', { fullyIdle: true });
  ok(r.decision === 'continue' && /P05/.test(r.reason), 'Stop holds the agent while validation fails');
  await call('Stop', {}); await call('Stop', {});
  r = await call('Stop', {});
  ok(r.decision === 'stop', 'Stop opens after three attempts');
  fs.mkdirSync(path.join(dir, '.essay'), { recursive: true });
  fs.writeFileSync(path.join(dir, '.essay', 'gate-off'), '');
  r = await call('PreToolUse', write('motion.md', 'garbage'));
  ok(r.decision === 'allow', 'gate-off file disables the gates');
}

// ======== version 2 ========
const CLI = path.join(SKILL_DIR, 'scripts', 'essay.mjs');
const cli = (dir, ...args) => {
  try { return { code: 0, out: execFileSync(process.execPath, [CLI, ...args, '--root', dir], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] }) }; } catch (e) { return { code: e.status, out: `${e.stdout || ''}${e.stderr || ''}` }; }
};
const put = (dir, file, text) => { fs.mkdirSync(path.dirname(path.join(dir, file)), { recursive: true }); fs.writeFileSync(path.join(dir, file), text); };

// ---- profiles ----
{
  ok(PROFILES.includes('flat') && PROFILES.includes('noir'), 'profiles are found in the profiles folder', PROFILES.join(' '));
  const diags = codes(project({}, profilePaths('noir').templates));
  ok(!diags.some((d) => d.level === 'error'), 'noir templates validate without errors', diags.filter((d) => d.level === 'error').map((d) => `${d.file}:${d.line} ${d.code}`).join(' '));
}

// ---- new assertion functions keep to their check kind ----
expect('news() is a code function', { 'aesthetics.md': swap('  - assert: count(color.*) <= 8', '  - assert: news(SpotLight) == 0') }, 'R08');
expect('touches_edge() is a measure function', { 'aesthetics.md': swap('  - assert: count(color.*) <= 8', '  - assert: touches_edge(color.accent) == 0') }, 'R08');
expect('a run value is a measure value', { 'aesthetics.md': swap('  - assert: count(color.*) <= 8', '  - assert: interface == 1') }, 'R08');
{
  const diags = codes(project({ 'taste.md': after('  - assert: share(other) in threshold.other.share', '- T76 The accent stays inside the frame and low in it. `measure` `me`\n  - assert: touches_edge(color.accent) == 0; centroid_y(color.accent) >= 0.5; lightness_p95 <= 1; chroma_p95 >= 0') }));
  ok(!diags.some((d) => d.level === 'error'), 'pixel functions and still values parse in a measure rule', diags.filter((d) => d.level === 'error').map((d) => `${d.code} ${d.msg}`).join(' | '));
}
{
  const diags = codes(project({ 'aesthetics.md': after('  - assert: no-literal hex', '- A46 Don\'t add a light. Use painted shadows. `code` `me`\n  - assert: news(SpotLight) == 0') }));
  ok(!diags.some((d) => d.level === 'error'), 'news() parses in a code rule', diags.filter((d) => d.level === 'error').map((d) => `${d.code} ${d.msg}`).join(' | '));
}

// ---- variants ----
{
  const dir = project();
  put(dir, 'variants/warm.md', '---\nvariant: warm\nnote: a rust wall\n---\n\n| token | value |\n|---|---|\n| color.field | #8f3b1f |\n| layout.horizon | 0.72 |\n');
  let { model } = loadModel(dir);
  let vr = loadVariants(dir, model);
  ok(!vr.diags.length && vr.variants.warm.overrides.length === 2, 'a variant of two overrides loads cleanly', JSON.stringify(vr.diags));
  const js = variantsJs(model, vr.variants);
  ok(js.includes('"color.field": "#8f3b1f"') && js.includes('"--color-field": "#8f3b1f"') && js.includes('"layout.horizon": 0.72'), 'variants.js holds JS and CSS overrides');
  compile(model, dir);
  ok(fs.existsSync(path.join(dir, 'src', 'variants.js')), 'compile writes variants.js');

  put(dir, 'variants/bad.md', '| token | value |\n|---|---|\n| color.nope | #112233 |\n| color.ink | fast |\n| layout.horizon | 0.2 |\n');
  vr = loadVariants(dir, model);
  const has = (code, level) => vr.diags.some((d) => d.code === code && d.level === level && d.file === 'variants/bad.md');
  ok(has('V01', 'error'), 'a variant that names an unknown token is refused (V01)');
  ok(has('V02', 'error'), 'a variant value of the wrong type is refused (V02)');
  ok(has('V03', 'warn'), 'a variant value outside the range is reported (V03)');
  fs.unlinkSync(path.join(dir, 'variants', 'bad.md'));

  vr = loadVariants(dir, model);
  const r = pickVariant(dir, model, vr.variants, 'warm');
  const a = fs.readFileSync(path.join(dir, 'aesthetics.md'), 'utf8');
  const d = fs.readFileSync(path.join(dir, 'design.md'), 'utf8');
  ok(r.changes.length === 2 && /\| color\.field \| #8f3b1f \| fixed \| me \|/.test(a) && /\| layout\.horizon \| 0\.72 \| [^|]+ \| me \|/.test(d), 'variant pick writes the values with src me');
  ok(!loadModel(dir).diags.some((x) => x.level === 'error'), 'the spec still validates after a pick');
  ok(pickVariant(dir, model, vr.variants, 'nope').error, 'picking an unknown variant reports an error');
}

// ---- stages ----
{
  const dir = project();
  ok(getStage(dir) === 'refine' && gatesBlock(dir), 'a project without a stage file blocks, as in version 1');
  setStage(dir, 'sketch');
  ok(getStage(dir) === 'sketch' && !gatesBlock(dir), 'sketch informs');
  ok(nextStage('sketch') === 'block' && nextStage('block') === 'refine' && nextStage('polish') === null, 'stages run sketch, block, refine, polish');
  const { model, diags } = loadModel(dir);
  ok(blockers(dir, model, diags).some((b) => /approved aesthetics\.md/.test(b)), 'sketch waits for an approved aesthetics.md');
  setStage(dir, 'block');
  const need = blockers(dir, model, diags).join(' | ');
  ok(/design\.md/.test(need) && /motion\.md/.test(need) && /deterministic == 1/.test(need) && /interface == 1/.test(need), 'block waits for design.md, motion.md and a clean capture', need);
  put(dir, '.essay/run.json', JSON.stringify({ deterministic: 1, interface: 1 }));
  ok(!/deterministic|interface/.test(blockers(dir, model, diags).join(' | ')), 'a capture run satisfies the capture requirements');

  // the CLI: exit codes follow the stage
  const bad = project({ 'motion.md': swap('| dur.base | 0.5 |', '| dur.base | 9 |') });
  setStage(bad, 'sketch');
  ok(cli(bad, 'gate').code === 0, 'gate informs in sketch (exit 0)');
  ok(cli(bad, 'gate', '--block').code === 1, 'gate --block fails in sketch (exit 1)');
  ok(cli(bad, 'stage', 'next').code === 1, 'stage next refuses while requirements are unmet');
  ok(cli(bad, 'stage', 'polish').code === 1, 'a stage more than one step ahead needs --force');
  ok(cli(bad, 'stage', 'refine', '--force').code === 0 && getStage(bad) === 'refine', 'stage <name> --force sets the stage');
  ok(cli(bad, 'gate').code === 1, 'gate blocks in refine (exit 1)');
}

// ---- hooks follow the stage ----
{
  const dir = project();
  setStage(dir, 'sketch');
  const call = (event, input) => runHook(event, JSON.stringify({ workspacePaths: [dir], conversationId: 'c2', ...input }));
  const write = (file, CodeContent) => ({ toolCall: { name: 'write_to_file', args: { TargetFile: path.join(dir, file), CodeContent } } });
  const tpl = (f) => fs.readFileSync(path.join(TPL, f), 'utf8');
  let r = await call('PreToolUse', write('motion.md', tpl('motion.md').replace('| dur.base | 0.5 |', '| dur.base | 9 |')));
  ok(r.decision === 'allow', 'in sketch an invalid spec write goes through', JSON.stringify(r).slice(0, 160));
  r = await call('PreToolUse', write('motion.md', tpl('motion.md').replace('status: draft', 'status: approved')));
  ok(r.decision === 'deny' && /A01/.test(r.reason), 'in sketch approval with agent sources is still denied');
  fs.writeFileSync(path.join(dir, 'motion.md'), tpl('motion.md').replace('| dur.base | 0.5 |', '| dur.base | 9 |'));
  r = await call('Stop', {});
  ok(r.decision === 'stop', 'in sketch Stop does not hold the agent');
  setStage(dir, 'refine');
  r = await call('Stop', {});
  ok(r.decision === 'continue', 'in refine Stop holds the agent');
  const led = ledgerStats(dir).data;
  ok(led.writes_denied === 1 && led.stops_held === 1 && led.rules.A01 === 1, 'denies and holds reach the ledger', JSON.stringify(led));

  // the runtime and the generated files are protected in every stage
  setStage(dir, 'sketch');
  const runtime = fs.readFileSync(path.join(SKILL_DIR, 'resources', 'runtime', 'src', 'essay.js'), 'utf8');
  put(dir, 'src/essay.js', runtime);
  r = await call('PreToolUse', write('src/essay.js', runtime.replace('const tau', 'const tau2')));
  ok(r.decision === 'force_ask' && /runtime/.test(r.reason), 'a write to the runtime asks the user', JSON.stringify(r).slice(0, 160));
  r = await call('PreToolUse', write('src/layers/new.js', '// RUNTIME of visual-essay\nexport const y = 1;\n'));
  ok(r.decision === 'deny' && /only essay\.mjs/.test(r.reason), 'a forged runtime header is denied');
  r = await call('PreToolUse', write('src/new.js', '// GENERATED by visual-essay\nexport const y = 1;\n'));
  ok(r.decision === 'deny', 'a forged generated header is denied');
  const { model } = loadModel(dir);
  compile(model, dir);
  r = await call('PreToolUse', write('src/tokens.js', 'export const tokens = {};'));
  ok(r.decision === 'deny' && /generated/.test(r.reason), 'a write to a generated file is denied');
}

// ---- ledger ----
{
  const dir = project();
  setStage(dir, 'refine');
  ok(/empty/.test(ledgerStats(dir).text), 'an empty ledger says so');
  logEvent(dir, { event: 'change', text: 'a', rule: 'D12', rules: [], kept: true });
  logEvent(dir, { event: 'change', text: 'b', rule: 'T10', rules: ['T10'], kept: false });
  logEvent(dir, { event: 'change', text: 'c', rule: 'T10', rules: ['T10'], kept: false });
  logEvent(dir, { event: 'gate', ok: false, failures: 2, rules: ['A40', 'T10'] });
  logEvent(dir, { event: 'gate', ok: true, failures: 0, rules: [] });
  const s = ledgerStats(dir).data;
  ok(s.changes === 3 && s.kept === 1 && s.reverted === 2 && Math.abs(s.reverted_share - 2 / 3) < 1e-9, 'the ledger counts kept and reverted changes');
  ok(s.gate_runs === 2 && s.gate_failed === 1 && s.rules.T10 === 3 && s.rules.A40 === 1 && s.by_stage.refine === 5, 'the ledger counts gate runs and failing rules', JSON.stringify(s));
  const r = cli(dir, 'log', 'lowered the horizon', '--rule', 'D12', '--kept');
  ok(r.code === 0 && /logged: kept/.test(r.out) && ledgerStats(dir).data.changes === 4, 'the log command appends a change');
  ok(cli(dir, 'log', 'no outcome given').code === 2, 'log without --kept or --reverted is refused');
}

// ---- baseline ----
{
  const dir = project();
  for (const f of ['review/desktop/S1-050.png', 'review/desktop/transition-S1-S2.png', 'review/desktop/variants-S1.png', 'review/desktop/warm/S1-050.png', 'review/phone/S2-100.png']) put(dir, f, 'png');
  ok(!hasBaseline(dir), 'a new project has no baseline');
  const n = saveBaseline(dir);
  const base = path.join(dir, '.essay', 'baseline');
  ok(n === 3 && fs.existsSync(path.join(base, 'desktop', 'S1-050.png')) && fs.existsSync(path.join(base, 'desktop', 'transition-S1-S2.png')) && fs.existsSync(path.join(base, 'phone', 'S2-100.png')), 'the baseline holds stills and transition sheets', String(n));
  ok(!fs.existsSync(path.join(base, 'desktop', 'variants-S1.png')) && !fs.existsSync(path.join(base, 'desktop', 'warm')), 'the baseline leaves variant stills and sheets out');
  fs.unlinkSync(path.join(dir, 'review', 'phone', 'S2-100.png'));
  saveBaseline(dir);
  ok(!fs.existsSync(path.join(base, 'phone', 'S2-100.png')), 'a new baseline replaces the old one');
}

// ---- recipes ----
{
  const names = listRecipes().map((r) => r.name);
  ok(['ascii-pass', 'clip-reveal', 'gltf-scrub', 'instanced-field', 'mono-grade', 'post'].every((n) => names.includes(n)), 'six recipes are listed', names.join(' '));
  ok(listRecipes().every((r) => r.does && r.cost && r.layer), 'every recipe states what it does, its layer and its cost');
  const dir = project();
  const r = addRecipe(dir, 'ascii-pass');
  ok(!r.error && fs.existsSync(path.join(dir, 'src', 'recipes', 'ascii-pass.js')) && fs.existsSync(path.join(dir, 'src', 'recipes', 'post.js')), 'recipe add copies the module and the module it needs');
  ok(/Tokens to add/.test(r.body) && /Rules to add/.test(r.body), 'recipe add returns the tokens and rules to add');
  ok(addRecipe(dir, 'no-such-recipe').error, 'an unknown recipe reports an error');
  ok(!fs.readFileSync(path.join(dir, 'aesthetics.md'), 'utf8').includes('surface.ascii'), 'recipe add leaves the spec files alone');
}

// ---- init ----
{
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'essay-init-'));
  const r = cli(dir, 'init', '--profile', 'noir', '--scaffold');
  const lines = r.out.split('\n');
  ok(r.code === 0 && fs.readFileSync(path.join(dir, '.essay', 'profile'), 'utf8').trim() === 'noir' && getStage(dir) === 'sketch', 'init records the profile and starts in sketch', r.out.slice(0, 200));
  ok(['src/essay.js', 'src/timeline.js', 'src/main.js', 'src/layers/scene.js', 'src/recipes/post.js', 'src/recipes/ascii-pass.js', 'public/assets/scene.gltf', 'AGENTS.md', '.agents/hooks.json'].every((f) => fs.existsSync(path.join(dir, f))), 'init --scaffold copies the scaffold, the runtime and the recipes');
  ok(lines.filter((l) => /src\/recipes\/post\.js/.test(l)).length === 1, 'init reports each recipe module once');
  ok(JSON.parse(fs.readFileSync(path.join(dir, '.agents', 'hooks.json'), 'utf8'))['visual-essay'].Stop, 'init installs the hooks entry');
  ok(/RUNTIME of visual-essay/.test(fs.readFileSync(path.join(dir, 'src', 'essay.js'), 'utf8').slice(0, 300)), 'the runtime carries its header');
  ok(!loadModel(dir).diags.some((d) => d.level === 'error'), 'a freshly initialised noir project validates');
  ok(cli(dir, 'init', '--profile', 'nope').code === 2, 'an unknown profile is refused');
}

// ---- measuring a still ----
{
  const W = 200;
  const H = 100;
  const data = Buffer.alloc(W * H * 4, 255);
  const fill = (hex, x0, y0, x1, y1) => { const [r, g, b] = hexToRgb(hex); for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) { const i = (y * W + x) * 4; data[i] = r; data[i + 1] = g; data[i + 2] = b; } };
  fill('#0b41c2', 0, 0, W, 70);       // field: the top 70%
  fill('#d1c2af', 0, 70, W, H);       // ground: the bottom 30%
  fill('#fc4109', 120, 60, 140, 70);  // accent: a block centred at x = 0.65, y = 0.65
  const palette = [['color.field', '#0b41c2'], ['color.ground', '#d1c2af'], ['color.accent', '#fc4109'], ['color.ink', '#201e1f']].map(([name, hex]) => ({ name, lab: rgbToLab(hexToRgb(hex)) }));
  const st = analyse({ width: W, height: H, data }, palette, 28);
  const near = (a, b, tol) => Math.abs(a - b) <= tol;
  ok(near(st.shares['color.field'], 0.69, 0.01) && near(st.shares['color.ground'], 0.30, 0.01) && near(st.shares['color.accent'], 0.01, 0.002) && st.shares['color.ink'] === 0, 'shares follow the painted areas', JSON.stringify(st.shares));
  ok(near(st.centroid['color.accent'].x, 0.65, 0.01) && near(st.centroid['color.accent'].y, 0.65, 0.01), 'the centroid of the accent is where it was painted', JSON.stringify(st.centroid['color.accent']));
  ok(st.edge['color.accent'] === 0 && st.edge['color.field'] === 1 && st.edge['color.ground'] === 1, 'edge contact is found for the fills and not for the block');
  ok(st.centroid['color.ink'] === null, 'a colour that is absent has no centroid');
  ok(st.chroma_p95 > 30 && st.lightness_p05 < st.lightness_p95, 'a coloured still has chroma and a lightness spread');
  const grey = Buffer.alloc(W * H * 4, 128);
  const g = analyse({ width: W, height: H, data: grey }, palette, 28);
  ok(g.chroma_p95 <= 1 && near(g.shares.other, 1, 1e-9), 'a grey still has no chroma and matches no token');
}

// ---- hand-off, version 2 ----
{
  const dir = project();
  setStage(dir, 'sketch');
  put(dir, 'variants/warm.md', '| token | value |\n|---|---|\n| color.field | #8f3b1f |\n');
  logEvent(dir, { event: 'change', text: 'a', rule: 'D12', rules: [], kept: true });
  const { model, diags } = loadModel(dir);
  handoff(dir, model, diags);
  const b = JSON.parse(fs.readFileSync(path.join(dir, 'handoff', 'essay-handoff.json'), 'utf8'));
  ok(b.format === 'visual-essay-handoff/2' && b.stage.name === 'sketch' && b.stage.before_next.length > 0, 'the hand-off names the stage and what it still requires');
  ok(b.variants.warm.overrides['color.field'] === '#8f3b1f' && b.ledger.changes === 1 && b.profile === 'flat', 'the hand-off carries variants, ledger figures and the profile');
}

// ---- source and measure checks that need @babel/parser and pngjs ----
// Source, dead-token, layer-rule, CIE Lab measure, hook, and v5.9.0 zero-install checks.
// Runs with @babel/parser + pngjs when ESSAY_TEST_MODULES is set, and with built-in fallbacks otherwise.
{
  const mods = process.env.ESSAY_TEST_MODULES;
  const hasMods = !!mods && fs.existsSync(path.join(mods, '@babel', 'parser'));
  const withSource = (code, stage = 'refine') => {
    const dir = project();
    if (hasMods) fs.symlinkSync(mods, path.join(dir, 'node_modules'));
    put(dir, 'package.json', '{ "type": "module", "dependencies": { "three": "0.187.0" } }');
    put(dir, 'src/a.js', code);
    setStage(dir, stage);
    return dir;
  };
  const dead = async (code) => { const dir = withSource(code); return (await lint(dir, loadModel(dir).model, {})).dead; };
  const T = "import { tokens as T } from './tokens.js';\n";
  let d = await dead(`${T}export const a = T.idle.drift.x + T.idle.drift.y;`);
  ok(!d.includes('idle.drift.x') && !d.includes('idle.drift.y'), 'a token read by its whole name is in use');
  d = await dead(`${T}const k = T.idle.drift;\nexport const a = k.x;`);
  ok(!d.includes('idle.drift.x') && d.includes('idle.drift.y'), 'a token read through an alias is in use; its unread sibling is not');
  d = await dead(`${T}const { x } = T.idle.drift;\nexport const a = x;`);
  ok(!d.includes('idle.drift.x') && d.includes('idle.drift.y'), 'a destructured token is in use');
  d = await dead(`${T}export const a = (k) => T.idle.drift[k];`);
  ok(!d.includes('idle.drift.x') && !d.includes('idle.drift.y'), 'a group read by a computed key is in use');
  d = await dead('// reads T.idle.drift.x in prose only\nexport const a = 1;');
  ok(d.includes('idle.drift.x'), 'a token named only in a comment is not in use');
  d = await dead('const key = { ease: [0, 0, 1, 1] };\nexport const a = key.ease[0];');
  ok(d.includes('ease.scrub'), 'a property of another object does not count as a token group');

  // the layer rules
  const layer = withSource('export const y = () => window.scrollY + Math.random();\nrequestAnimationFrame(() => {});');
  let r = await lint(layer, loadModel(layer).model, {});
  const ids = r.violations.map((v) => v.id);
  ok(['M46', 'M47', 'M48'].every((id) => ids.includes(id)), 'a layer that reads scroll, loops and calls random breaks M46, M47 and M48', ids.join(' '));
  put(layer, 'src/a.js', 'export const a = 1;');
  put(layer, 'src/essay.js', fs.readFileSync(path.join(SKILL_DIR, 'resources', 'runtime', 'src', 'essay.js'), 'utf8'));
  r = await lint(layer, loadModel(layer).model, {});
  ok(!r.violations.some((v) => ['M46', 'M47'].includes(v.id)), 'the runtime itself is not judged by the layer rules', r.violations.map((v) => v.id).join(' '));
  ok(!r.dead.includes('scroll.smooth') && !r.dead.includes('scroll.units'), 'tokens that the runtime reads are in use');

  // measure: base stills by default, variant stills on request, absent colours are not applicable (zero-install via Pillow or pngjs)
  const { measure, loadPng } = await import('../scripts/lib/measure.mjs');
  const PNG = await loadPng(layer);
  ok(!!PNG, 'PNG encoder/decoder loads without npm pngjs (via Pillow shim or pngjs)');
  const still = (accent) => {
    const png = new PNG({ width: 200, height: 100 });
    const paint = (hex, x0, y0, x1, y1) => { const [r, g, b] = hexToRgb(hex); for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) { const i = (y * 200 + x) * 4; png.data[i] = r; png.data[i + 1] = g; png.data[i + 2] = b; png.data[i + 3] = 255; } };
    paint('#0b41c2', 0, 0, 200, 70);
    paint('#d1c2af', 0, 70, 200, 100);
    if (accent) paint('#fc4109', 126, 62, 134, 70);
    return PNG.sync.write(png);
  };
  const dir = withSource('export const a = 1;');
  put(dir, 'variants/tall.md', '| token | value |\n|---|---|\n| object.block.height | 0.3 |\n');
  put(dir, 'review/desktop/S1-050.png', still(true));
  put(dir, 'review/desktop/S1-000.png', still(false));
  put(dir, 'review/desktop/tall/S1-050.png', still(true));
  put(dir, 'review/desktop/variants-S1.png', still(true));
  const model = loadModel(dir).model;
  let m = await measure(dir, model, []);
  ok(m.stills.length === 2 && m.stills.every((x) => x.variant === null), 'measure reads the base stills only, and no sheets', m.stills.map((x) => x.file).join(' '));
  ok(m.not_applicable >= 1 && !m.results.some((x) => x.na && x.ok !== null), 'a rule about the centre of an absent colour is not applicable');
  ok(m.results.some((x) => x.id === 'T75' && x.ok === true), 'the centre of the accent is measured where the accent appears', JSON.stringify(m.results.filter((x) => x.id === 'T75')));
  m = await measure(dir, model, [], { variants: true });
  ok(m.stills.length === 3 && m.stills.some((x) => x.variant === 'tall'), 'measure --variants adds the variant stills');

  // observe zero-install via Pillow fallback
  const { observe } = await import('../scripts/lib/observe.mjs');
  const obs = await observe(dir, 'review/desktop/S1-050.png');
  ok(!obs.error && obs.colours.length >= 2 && obs.lines.some((l) => Math.abs(l.at - 0.7) <= 0.05), 'observe measures CIE Lab colour clusters and horizontal horizon line', JSON.stringify(obs));

  // hooks on source writes follow the stage
  const call = (dir, file, CodeContent) => runHook('PreToolUse', JSON.stringify({ workspacePaths: [dir], toolCall: { name: 'write_to_file', args: { TargetFile: path.join(dir, file), CodeContent } } }));
  const sk = withSource('export const a = 1;', 'sketch');
  let h = await call(sk, 'src/b.js', "export const c = '#ff0000';");
  ok(h.decision === 'allow', 'in sketch a source write that breaks a code rule goes through');
  setStage(sk, 'refine');
  h = await call(sk, 'src/b.js', "export const c = '#ff0000';");
  ok(h.decision === 'deny' && /A40/.test(h.reason), 'in refine the same write is denied with the rule ID');
  h = await call(sk, 'src/b.js', 'export const y = () => window.scrollY;');
  ok(h.decision === 'deny' && /M46/.test(h.reason), 'in refine a layer that reads scroll is denied');
  h = await call(sk, 'src/b.js', "import { tokens } from './tokens.js';\nexport const c = tokens.color.field;");
  ok(h.decision === 'allow', 'in refine a write that reads tokens goes through');

  // v5.9.0 studio additions: 7th recipe (p5-faceplate) & runtime renderAt(t)
  const { listRecipes, addRecipe } = await import('../scripts/lib/recipes.mjs');
  ok(listRecipes().some((x) => x.name === 'p5-faceplate'), 'v5.9.0 bundles the 7th p5-faceplate diegetic recipe');
  const addRes = addRecipe(dir, 'p5-faceplate');
  ok(!addRes.error && fs.existsSync(path.join(dir, 'src/recipes/p5-faceplate.js')), 'recipe add p5-faceplate installs p5-faceplate.js');
  const runtimeSrc = fs.readFileSync(path.join(SKILL_DIR, 'resources', 'runtime', 'src', 'essay.js'), 'utf8');
  ok(runtimeSrc.includes('window.renderAt = renderAt'), 'runtime essay.js exposes stateless window.renderAt(t) for MP4 mastering');

  // v6.0.0 studio additions: craft-pbr, diptych-overlay & Mode A/B hook guards
  const listed = listRecipes();
  for (const rName of ['craft-pbr', 'diptych-overlay']) {
    const entry = listed.find((x) => x.name === rName);
    ok(entry && entry.does && entry.cost && entry.layer, `recipe ${rName} is listed with does, cost, and layer`, JSON.stringify(entry));
    const res = addRecipe(dir, rName);
    ok(!res.error && fs.existsSync(path.join(dir, 'src/recipes', `${rName}.js`)), `recipe add ${rName} installs cleanly`);
  }

  const p5Src = fs.readFileSync(path.join(SKILL_DIR, 'resources', 'recipes', 'p5-faceplate', 'p5-faceplate.js'), 'utf8');
  ok(p5Src.includes("colorSpace = 'srgb'") && p5Src.includes('NoColorSpace'), 'p5-faceplate supports optional colorSpace for Mode B FBOs');

  const modeBDir = project();
  setStage(modeBDir, 'sketch');
  put(modeBDir, '.essay/studio-mode.json', JSON.stringify({ mode: 'B' }));
  const badFboCode = "import * as THREE from 'three';\n// fboScreen (1.0, 0.0, 1.0)\nconst tex = new THREE.CanvasTexture(c);\ntex.colorSpace = THREE.SRGBColorSpace;\n";
  const mbRes = await call(modeBDir, 'src/bayer.js', badFboCode);
  ok(mbRes.decision === 'deny' && /NoColorSpace/.test(mbRes.reason), 'Mode B hook catches SRGBColorSpace FBO collision', JSON.stringify(mbRes));

  const modeADir = project();
  setStage(modeADir, 'refine');
  put(modeADir, '.essay/studio-mode.json', JSON.stringify({ mode: 'A' }));
  const badStageCode = "import * as THREE from 'three';\nconst mat = new THREE.MeshBasicMaterial({ blending: THREE.AdditiveBlending });\n";
  const maRes = await call(modeADir, 'src/stages/stage1.js', badStageCode);
  ok(maRes.decision === 'deny' && /AdditiveBlending/.test(maRes.reason), 'Mode A hook denies AdditiveBlending in src/stages/ during blocking stage', JSON.stringify(maRes));

  setStage(modeADir, 'sketch');
  put(modeADir, 'src/stages/stage1.js', badStageCode);
  const maPost = await runHook('PostToolUse', JSON.stringify({ workspacePaths: [modeADir], toolCall: { name: 'write_to_file', args: { TargetFile: path.join(modeADir, 'src/stages/stage1.js'), CodeContent: badStageCode } } }));
  ok(maPost.injectSteps && /AdditiveBlending/.test(maPost.injectSteps[0].systemMessage.systemMessage), 'Mode A PostToolUse warns in non-blocking sketch stage', JSON.stringify(maPost));

  put(modeBDir, '.essay/studio-mode.json', '{ malformed json');
  const malformedRes = await call(modeBDir, 'src/bayer.js', badFboCode);
  ok(malformedRes.decision === 'allow', 'studio-mode hook fails open on malformed .essay/studio-mode.json', JSON.stringify(malformedRes));

  // field-grid procedural 2D Canvas recipe checks
  const fgEntry = listRecipes().find((x) => x.name === 'field-grid');
  ok(fgEntry && fgEntry.layer === 'canvas2d' && fgEntry.does && /2D canvas pass/i.test(fgEntry.cost), 'field-grid recipe is listed with layer, does, and cost', JSON.stringify(fgEntry));
  const fgAdd = addRecipe(dir, 'field-grid');
  ok(!fgAdd.error && fs.existsSync(path.join(dir, 'src/recipes/field-grid.js')) && /Tokens to add/.test(fgAdd.body) && /Rules to add/.test(fgAdd.body), 'recipe add field-grid installs field-grid.js and prints tokens/rules');

  const fgPath = path.join(SKILL_DIR, 'resources', 'recipes', 'field-grid', 'field-grid.js');
  const fgSrc = fs.readFileSync(fgPath, 'utf8');
  ok(!/Math\.random\s*\(/.test(fgSrc) && !/requestAnimationFrame\s*\(/.test(fgSrc), 'field-grid.js contains zero Math.random() and zero requestAnimationFrame()');

  const fgMod = await import(fgPath);
  const presetKeys = Object.keys(fgMod.FIELD_GRID_PRESETS || {});
  ok(['botanical', 'routeMap', 'asciiShade', 'contours', 'imageDistill'].every((k) => presetKeys.includes(k)), 'FIELD_GRID_PRESETS exports all 5 presets', presetKeys.join(','));
  const fgInst = fgMod.fieldGridLayer({ preset: 'botanical', seed: 42, width: 320, height: 180 });
  ok(['render', 'setPreset', 'setImageSource', 'resize', 'dispose'].every((fn) => typeof fgInst[fn] === 'function'), 'fieldGridLayer returns unified layer interface');
  const stFrame = fgInst.render({ p: 0.5, now: null });
  fgInst.setPreset('routeMap');
  const stSec = fgInst.render(4.5, { x: 0.4, y: 0.6, active: true });
  fgInst.setPreset('imageDistill');
  fgInst.setImageSource((nx, ny) => 0.3 + 0.4 * nx * ny);
  const stImg = fgInst.render(9.0);
  fgInst.resize(640, 360);
  fgInst.dispose();
  ok(stFrame.progress === 0.5 && stSec.layers >= 3 && stImg.layers >= 2, 'fieldGridLayer renders both createEssay frames and numeric tSec cleanly');

  const fgProject = withSource("import { tokens as T } from './tokens.js';\nimport { fieldGridLayer } from './recipes/field-grid.js';\nexport const g = fieldGridLayer({ ground: T.color.ground });\n");
  addRecipe(fgProject, 'field-grid');
  const fgLint = await lint(fgProject, loadModel(fgProject).model, {});
  ok(!fgLint.violations.some((v) => ['A40', 'M46', 'M47', 'M48'].includes(v.id)), 'field-grid.js passes A40, M46, M47, and M48 lint rules', JSON.stringify(fgLint.violations));

  // match-cut geometric archival registration recipe checks (11th recipe)
  const mcEntry = listRecipes().find((x) => x.name === 'match-cut');
  ok(mcEntry && mcEntry.layer === 'canvas2d' && mcEntry.does && /2D canvas/i.test(mcEntry.cost), 'match-cut recipe is listed with layer, does, and cost', JSON.stringify(mcEntry));
  const mcAdd = addRecipe(dir, 'match-cut');
  ok(!mcAdd.error && fs.existsSync(path.join(dir, 'src/recipes/match-cut.js')) && /Tokens to add/.test(mcAdd.body) && /Rules to add/.test(mcAdd.body), 'recipe add match-cut installs match-cut.js and prints tokens/rules');

  const mcPath = path.join(SKILL_DIR, 'resources', 'recipes', 'match-cut', 'match-cut.js');
  const mcSrc = fs.readFileSync(mcPath, 'utf8');
  ok(!/Math\.random\s*\(/.test(mcSrc) && !/requestAnimationFrame\s*\(/.test(mcSrc) && !/\bscrollY\b/.test(mcSrc), 'match-cut.js contains zero Math.random(), zero requestAnimationFrame(), and zero scrollY');

  const mcMod = await import(mcPath);
  ok(Array.isArray(mcMod.MATCH_CUT_ANCHOR_MODES) && ['circle', 'horizon', 'axis', 'bbox'].every((m) => mcMod.MATCH_CUT_ANCHOR_MODES.includes(m)), 'MATCH_CUT_ANCHOR_MODES exports all 4 anchor modes');
  const mcSched = mcMod.buildCutSchedule(8, 5.0, 24, 'accelerate');
  ok(mcSched.length === 8 && mcSched[0].start_frame === 0 && mcSched[7].end_frame === 120, 'buildCutSchedule allocates exact 120 frames across 8 cuts for 5s @ 24fps', JSON.stringify(mcSched[7]));
  const mcInst = mcMod.createMatchCutLayer({ anchorMode: 'circle', curve: 'accelerate', width: 320, height: 320 });
  ok(['init', 'render', 'resize', 'setAnchorMode', 'setCurve', 'setShowReticle', 'dispose'].every((fn) => typeof mcInst[fn] === 'function'), 'createMatchCutLayer returns unified layer interface');
  const mcFrame = mcInst.render({ p: 0.5, now: 2.5 });
  mcInst.setAnchorMode('horizon');
  mcInst.setCurve('pulse');
  const mcSec = mcInst.render(1.25);
  mcInst.resize(640, 640);
  mcInst.dispose();
  ok(mcFrame && typeof mcFrame.index === 'number' && mcSec && mcSec.anchorMode === 'horizon', 'createMatchCutLayer renders createEssay frames and numeric tSec cleanly');

  const mcProject = withSource("import { tokens as T } from './tokens.js';\nimport { createMatchCutLayer } from './recipes/match-cut.js';\nexport const m = createMatchCutLayer({ ground: T.color.ground });\n");
  addRecipe(mcProject, 'match-cut');
  const mcLint = await lint(mcProject, loadModel(mcProject).model, {});
  ok(!mcLint.violations.some((v) => ['A40', 'M46', 'M47', 'M48'].includes(v.id)), 'match-cut.js passes A40, M46, M47, and M48 lint rules', JSON.stringify(mcLint.violations));
}

// ---- draft: spec files measured from a brief's references ----
{
  const { draft } = await import('../scripts/lib/draft.mjs');
  const { measure } = await import('../scripts/lib/measure.mjs');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'essay-draft-'));
  const py = `
import sys
from PIL import Image, ImageDraw
out = sys.argv[1]
a = Image.new("RGB", (800, 1000), "#0b41c2"); d = ImageDraw.Draw(a)
d.rectangle([0, 770, 800, 1000], fill="#d1c2af"); d.ellipse([500, 600, 540, 640], fill="#fc4109"); d.rectangle([60, 80, 400, 140], fill="#201e1f")
a.save(out + "/ref-a.png")
b = Image.new("RGB", (800, 1000), "#0d44c0"); d = ImageDraw.Draw(b)
d.rectangle([0, 740, 800, 1000], fill="#d4c4ae"); d.rectangle([480, 560, 530, 620], fill="#f9450c")
b.save(out + "/ref-b.jpg", quality=92)
c = Image.new("RGB", (1080, 1350), "#f2f2f2"); d = ImageDraw.Draw(c)
for i, col in enumerate(["#ff00aa", "#00e5ff", "#7cff00", "#ffcc00", "#8a2be2"]): d.rectangle([i * 216, 300, i * 216 + 215, 1100], fill=col)
c.save(out + "/off-brief.png")
`;
  let havePillow = true;
  try { execFileSync('python3', ['-B', '-c', py, dir]); } catch { havePillow = false; }
  if (!havePillow) console.log('skip draft checks: Pillow is not installed');
  else {
    ok((await draft(dir, ['ref-a.png'], {})).error, 'draft refuses to run without the brief');
    const brief = 'A poster for a coastal field-study night: the tide line is the event';
    const r = await draft(dir, ['ref-a.png', 'ref-b.jpg'], { brief, size: '1080x1350' });
    ok(!r.error && r.written.length === 3 && !fs.existsSync(path.join(dir, 'motion.md')), 'draft writes aesthetics.md, design.md and taste.md', JSON.stringify(r));
    ok(['color.field', 'color.ground', 'color.accent'].every((t) => r.palette.some((p) => p.token === t)), 'draft names the field, ground and a small saturated accent', JSON.stringify(r.palette));
    const { model, diags } = loadModel(dir);
    ok(!diags.some((d) => d.level === 'error'), 'a fresh draft validates without errors', diags.filter((d) => d.level === 'error').map((d) => `${d.file}:${d.line} ${d.code} ${d.msg}`).join('; '));
    ok(model.tokens.get('essay.brief').raw === brief, 'the brief is kept verbatim in design.md');
    ok(['first', 'broken', 'motif', 'outside'].every((k) => diags.some((d) => d.code === 'P09' && d.msg.includes(`intent.${k}`))), 'the four intent rows are left for the user');
    ok(model.rules.filter((x) => x.check === 'measure').every((x) => /^O\d+$/.test(x.src)), 'every drafted measure rule cites a measured observation');
    const refs = await measure(dir, model, ['ref-a.png', 'ref-b.jpg']);
    ok(!refs.skipped && refs.failed === 0 && refs.results.length >= 10, 'each reference passes the constraints drafted from it', JSON.stringify(refs.results.filter((x) => !x.ok)));
    // Exercise the optional decoder path even on CI without npm dependencies.
    const mixed = fs.mkdtempSync(path.join(os.tmpdir(), 'essay-mixed-'));
    put(mixed, 'node_modules/pngjs/index.js', 'exports.PNG = { sync: { read() { throw Error("JPEG sent to pngjs"); } } };');
    fs.copyFileSync(path.join(dir, 'ref-b.jpg'), path.join(mixed, 'renamed.png'));
    const renamed = await measure(mixed, model, ['renamed.png']);
    ok(JSON.stringify(renamed.stills[0].shares) === JSON.stringify(refs.stills[1].shares), 'measure picks the decoder by signature even for a mislabeled JPEG');
    const off = await measure(dir, model, ['off-brief.png']);
    ok(['T70', 'T73'].every((id) => off.rules.includes(id)), 'an off-brief render fails the drafted constraints', JSON.stringify(off.rules));
    fs.writeFileSync(path.join(dir, 'taste.md'), fs.readFileSync(path.join(dir, 'taste.md'), 'utf8').replace('status: draft', 'status: approved'));
    const approved = loadModel(dir).diags;
    ok(['P09', 'A01', 'A02'].every((c) => approved.some((d) => d.file === 'taste.md' && d.code === c && d.level === 'error')), 'taste.md cannot be approved before the user answers the intent rows and open questions');
    const again = await draft(dir, ['ref-a.png'], { brief });
    ok(again.written.length === 0 && again.kept.length === 3, 'draft keeps existing spec files unless forced');
  }
}

console.log(`${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
