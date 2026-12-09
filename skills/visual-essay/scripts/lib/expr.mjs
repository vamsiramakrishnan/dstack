// Assertion language. One parser serves spec, code and measure rules.
//
//   contrast(color.ink, color.ground) >= 4.5      spec: evaluated from tokens alone
//   no-ident OrbitControls, shadowMap             code: sugar for uses(X) == 0
//   share(color.field) in threshold.field.share   measure: evaluated on a still
//
// Put spaces around + - * / so that names such as `no-ident` stay whole.
import { contrast, lengthPx, normHex } from './values.mjs';

export const FUNCS = {
  // spec: tokens only
  contrast: { domain: 'spec', args: ['token', 'token'] },
  count: { domain: 'spec', args: ['glob'] },
  distinct: { domain: 'spec', args: ['glob'] },
  equals: { domain: 'spec', args: ['glob', 'value'] },
  ratio: { domain: 'spec', args: ['num', 'num'] },
  // code: facts from the parsed source
  uses: { domain: 'code', args: ['name'] },
  imports: { domain: 'code', args: ['name'] },
  calls: { domain: 'code', args: ['name'] },
  assigns: { domain: 'code', args: ['name', 'name'] },
  literals: { domain: 'code', args: ['name'] },
  mentions: { domain: 'code', args: ['name'] },
  news: { domain: 'code', args: ['name'] },
  deps: { domain: 'code', args: [] },
  pinned: { domain: 'code', args: ['name'] },
  // measure: pixels of a still
  share: { domain: 'measure', args: ['name'] },
  tokens_above: { domain: 'measure', args: ['num'] },
  centroid_x: { domain: 'measure', args: ['name'] },
  centroid_y: { domain: 'measure', args: ['name'] },
  touches_edge: { domain: 'measure', args: ['name'] },
};
// measure: values of one still
export const STILL_VARS = ['lightness_mean', 'lightness_p05', 'lightness_p95', 'chroma_p95'];
// measure: values of one capture run
export const RUN_VARS = ['frame_ms_p95', 'deterministic', 'reversible', 'load_kb', 'text_words', 'draw_calls', 'triangles', 'interface', 'reduced_static'];
export const VARS = Object.fromEntries([...STILL_VARS, ...RUN_VARS].map((v) => [v, 'measure']));
const PIXEL_FUNCS = ['share', 'centroid_x', 'centroid_y', 'touches_edge'];
export const LITERAL_KINDS = ['hex', 'ease', 'duration'];

const NAME_KINDS = new Set(['name', 'token', 'glob', 'value']);
const CMP = ['<=', '>=', '==', '!=', '<', '>'];
const SUGAR = { 'no-ident': ['uses', '==', 0], 'no-module': ['imports', '==', 0], 'require-call': ['calls', '>=', 1], 'no-literal': ['literals', '==', 0] };

export class Skip extends Error {}

function tokenize(src) {
  const re = /\s*(?:(\d+\.?\d*|\.\d+)(%?)|([A-Za-z_][A-Za-z0-9_-]*(?:\.(?:\*|[A-Za-z0-9_-]+))*)|"((?:[^"\\]|\\.)*)"|(<=|>=|==|!=|<|>|\(|\)|\[|\]|,|\+|-|\*|\/))/y;
  const out = [];
  let pos = 0;
  while (pos < src.length && src.slice(pos).trim()) {
    re.lastIndex = pos;
    const m = re.exec(src);
    if (!m) throw new Error(`unexpected "${src.slice(pos).trim().slice(0, 16)}"`);
    pos = re.lastIndex;
    if (m[1] !== undefined) out.push({ t: 'num', v: Number(m[1]) / (m[2] ? 100 : 1) });
    else if (m[3] !== undefined) out.push({ t: 'id', v: m[3] });
    else if (m[4] !== undefined) out.push({ t: 'str', v: m[4] });
    else out.push({ t: 'op', v: m[5] });
  }
  return out;
}

class Parser {
  constructor(toks) { this.t = toks; this.i = 0; }
  peek() { return this.t[this.i]; }
  isOp(v) { const k = this.peek(); return !!k && k.t === 'op' && k.v === v; }
  eat(v) { if (this.isOp(v)) { this.i++; return true; } return false; }
  need(v) { if (!this.eat(v)) throw new Error(`expected "${v}"`); }
  end() { if (this.i < this.t.length) throw new Error(`unexpected "${this.t[this.i].v}"`); }

  assertion() {
    const l = this.sum();
    const k = this.peek();
    if (!k) throw new Error('a comparison is missing (for example `>= 1`)');
    if (k.t === 'id' && k.v === 'in') {
      this.i++;
      let r;
      if (this.eat('[')) {
        const lo = this.sum(); this.need(','); const hi = this.sum(); this.need(']');
        r = { t: 'interval', lo, hi };
      } else r = this.sum();
      this.end();
      return { t: 'cmp', op: 'in', l, r };
    }
    if (k.t === 'op' && CMP.includes(k.v)) {
      this.i++;
      const r = this.sum();
      this.end();
      return { t: 'cmp', op: k.v, l, r };
    }
    throw new Error(`unexpected "${k.v}"`);
  }
  sum() {
    let l = this.term();
    while (this.isOp('+') || this.isOp('-')) { const op = this.t[this.i++].v; l = { t: 'bin', op, l, r: this.term() }; }
    return l;
  }
  term() {
    let l = this.factor();
    while (this.isOp('*') || this.isOp('/')) { const op = this.t[this.i++].v; l = { t: 'bin', op, l, r: this.factor() }; }
    return l;
  }
  factor() {
    const k = this.t[this.i++];
    if (!k) throw new Error('unexpected end');
    if (k.t === 'num') return { t: 'num', v: k.v };
    if (k.t === 'str') return { t: 'str', v: k.v };
    if (k.t === 'op' && k.v === '-') return { t: 'neg', e: this.factor() };
    if (k.t === 'op' && k.v === '(') { const e = this.sum(); this.need(')'); return e; }
    if (k.t === 'id') {
      if (!this.eat('(')) return { t: 'ref', name: k.v };
      const spec = FUNCS[k.v];
      if (!spec) throw new Error(`unknown function ${k.v}()`);
      const args = [];
      if (!this.isOp(')')) {
        do {
          const kind = spec.args[args.length];
          if (kind === undefined) throw new Error(`${k.v}() takes ${spec.args.length} argument(s)`);
          if (NAME_KINDS.has(kind)) {
            const a = this.t[this.i++];
            if (!a || a.t === 'op') throw new Error(`${k.v}() needs a name`);
            args.push({ t: 'name', v: String(a.v) });
          } else args.push(this.sum());
        } while (this.eat(','));
      }
      this.need(')');
      if (args.length !== spec.args.length) throw new Error(`${k.v}() takes ${spec.args.length} argument(s)`);
      return { t: 'call', name: k.v, args };
    }
    throw new Error(`unexpected "${k.v}"`);
  }
}

const call = (name, names) => ({ t: 'call', name, args: names.map((v) => ({ t: 'name', v })) });

// One `assert:` value can hold several assertions, separated by ";". Throws on a syntax error.
export function parseAssertions(raw) {
  const out = [];
  for (const piece of String(raw).split(';').map((s) => s.trim()).filter(Boolean)) {
    const m = piece.match(/^(no-ident|no-module|require-call|no-literal|require-assign)\s+(.+)$/);
    if (m && m[1] === 'require-assign') {
      const mm = m[2].match(/^([\w$]+)\s*=\s*([\w$.]+)$/);
      if (!mm) throw new Error('require-assign needs the form `prop = Value`');
      out.push({ src: piece, ast: { t: 'cmp', op: '>=', l: call('assigns', [mm[1], mm[2]]), r: { t: 'num', v: 1 } } });
    } else if (m) {
      const [fn, op, n] = SUGAR[m[1]];
      const names = m[2].split(',').map((s) => s.trim().replace(/^["'`]|["'`]$/g, '')).filter(Boolean);
      if (fn === 'literals') for (const k of names) if (!LITERAL_KINDS.includes(k)) throw new Error(`no-literal takes: ${LITERAL_KINDS.join(', ')}`);
      for (const name of names) out.push({ src: `${m[1]} ${name}`, ast: { t: 'cmp', op, l: call(fn, [name]), r: { t: 'num', v: n } } });
    } else {
      out.push({ src: piece, ast: new Parser(tokenize(piece)).assertion() });
    }
  }
  if (!out.length) throw new Error('assertion is empty');
  return out;
}

export function print(n) {
  switch (n.t) {
    case 'num': return String(n.v);
    case 'str': return JSON.stringify(n.v);
    case 'name': return n.v;
    case 'ref': return n.name;
    case 'neg': return `-${print(n.e)}`;
    case 'bin': return `(${print(n.l)} ${n.op} ${print(n.r)})`;
    case 'call': return `${n.name}(${n.args.map(print).join(', ')})`;
    case 'interval': return `[${print(n.lo)}, ${print(n.hi)}]`;
    case 'cmp': return `${print(n.l)} ${n.op} ${print(n.r)}`;
    default: return '?';
  }
}

// Which functions, variables and tokens an assertion touches.
export function analyze(ast) {
  const info = { funcs: new Set(), domains: new Set(), vars: new Set(), tokens: [] };
  const visit = (n) => {
    if (!n) return;
    if (n.t === 'call') {
      const spec = FUNCS[n.name];
      info.funcs.add(n.name);
      info.domains.add(spec.domain);
      n.args.forEach((a, i) => {
        const kind = spec.args[i];
        if (kind === 'token' || kind === 'glob') info.tokens.push(a.v);
        else if (PIXEL_FUNCS.includes(n.name)) { if (a.v !== 'other') info.tokens.push(a.v); } else if (kind === 'num') visit(a);
      });
    } else if (n.t === 'ref') {
      if (n.name in VARS) { info.vars.add(n.name); info.domains.add(VARS[n.name]); } else info.tokens.push(n.name);
    } else if (n.t === 'bin' || n.t === 'cmp') { visit(n.l); visit(n.r); } else if (n.t === 'neg') visit(n.e);
    else if (n.t === 'interval') { visit(n.lo); visit(n.hi); }
  };
  visit(ast);
  return info;
}

function tokenNumber(name, ctx) {
  const tk = ctx.token(name);
  if (!tk) throw new Error(`unknown token ${name}`);
  const v = tk.value;
  if (v.type === 'number') {
    if (v.unit === '%') return v.n / 100;
    const px = lengthPx(v, ctx.viewport);
    return px === null ? v.n : px;
  }
  if (v.type === 'length') {
    const px = lengthPx(v, ctx.viewport);
    if (px === null) throw new Error(`${name} has no px value`);
    return px;
  }
  if (v.type === 'interval') throw new Error(`${name} is an interval; use \`in ${name}\``);
  throw new Error(`${name} is not a number`);
}

function callValue(n, ctx, val) {
  const names = n.args.map((a) => (a.t === 'name' ? a.v : null));
  const colour = (name) => {
    const tk = ctx.token(name);
    if (!tk) throw new Error(`unknown token ${name}`);
    if (tk.value.type !== 'color') throw new Error(`${name} is not a colour`);
    return tk.value.hex;
  };
  switch (n.name) {
    case 'contrast': return contrast(colour(names[0]), colour(names[1]));
    case 'count': return ctx.glob(names[0]).length;
    case 'distinct': return new Set(ctx.glob(names[0]).map((t) => t.raw.trim().toLowerCase())).size;
    case 'equals': {
      const want = /^#[0-9a-f]{3,8}$/i.test(names[1]) ? normHex(names[1]) : names[1].toLowerCase();
      return ctx.glob(names[0]).filter((t) => (t.value.type === 'color' ? t.value.hex : t.raw.trim().toLowerCase()) === want).length;
    }
    case 'ratio': return val(n.args[0]) / val(n.args[1]);
    case 'share': case 'centroid_x': case 'centroid_y': case 'touches_edge':
      if (!ctx.measure) throw new Skip('no still measured');
      return ctx.measure[n.name](names[0]);
    case 'tokens_above':
      if (!ctx.measure) throw new Skip('no still measured');
      return ctx.measure.tokensAbove(val(n.args[0]));
    default: {
      if (!ctx.code) throw new Skip('source not scanned');
      const r = ctx.code[n.name](...names);
      if (Array.isArray(r)) { ctx.sites = r; return r.length; }
      return r;
    }
  }
}

// ctx: { token(name), glob(pattern), viewport, code?, measure?, vars? }
export function evaluate(ast, ctx) {
  ctx.sites = null;
  const val = (n) => {
    switch (n.t) {
      case 'num': return n.v;
      case 'neg': return -val(n.e);
      case 'bin': { const a = val(n.l); const b = val(n.r); return n.op === '+' ? a + b : n.op === '-' ? a - b : n.op === '*' ? a * b : a / b; }
      case 'ref':
        if (n.name in VARS) {
          const v = ctx.vars ? ctx.vars[n.name] : undefined;
          if (v === undefined || v === null) throw new Skip(`${n.name} is not measured yet`);
          return Number(v);
        }
        return tokenNumber(n.name, ctx);
      case 'call': return callValue(n, ctx, val);
      default: throw new Error('expected a number');
    }
  };
  const l = val(ast.l);
  const sites = ctx.sites;
  const r3 = (x) => Math.round(x * 1000) / 1000;
  if (ast.op === 'in') {
    let lo; let hi;
    if (ast.r.t === 'interval') { lo = val(ast.r.lo); hi = val(ast.r.hi); } else if (ast.r.t === 'ref') {
      const tk = ctx.token(ast.r.name);
      if (!tk) throw new Error(`unknown token ${ast.r.name}`);
      if (tk.value.type !== 'interval') throw new Error(`${ast.r.name} is not an interval`);
      const k = tk.value.unit === '%' ? 100 : 1;
      lo = tk.value.lo / k; hi = tk.value.hi / k;
    } else throw new Error('`in` needs [a, b] or an interval token');
    return { ok: l >= lo - 1e-9 && l <= hi + 1e-9, value: r3(l), bound: `in [${r3(lo)}, ${r3(hi)}]`, lo, hi, sites };
  }
  const r = val(ast.r);
  const ok = { '<=': l <= r + 1e-9, '>=': l >= r - 1e-9, '==': Math.abs(l - r) < 1e-9, '!=': Math.abs(l - r) >= 1e-9, '<': l < r, '>': l > r }[ast.op];
  return { ok, value: r3(l), bound: `${ast.op} ${r3(r)}`, r, sites };
}

// The interval an assertion allows for its left side, when the right side is static. Used to find contradictions.
export function staticBound(ast, ctx) {
  if (ast.op === '!=') return null;
  const key = print(ast.l);
  const probe = { ...ctx, code: null, measure: null, vars: null };
  const num = (n) => {
    const fake = { t: 'cmp', op: '==', l: n, r: { t: 'num', v: 0 } };
    return evaluate(fake, probe).value;
  };
  try {
    if (ast.op === 'in') {
      if (ast.r.t === 'interval') return { key, lo: num(ast.r.lo), hi: num(ast.r.hi) };
      const tk = ctx.token(ast.r.name);
      if (!tk || tk.value.type !== 'interval') return null;
      const k = tk.value.unit === '%' ? 100 : 1;
      return { key, lo: tk.value.lo / k, hi: tk.value.hi / k };
    }
    const r = num(ast.r);
    if (ast.op === '==') return { key, lo: r, hi: r };
    if (ast.op === '<=' || ast.op === '<') return { key, lo: -Infinity, hi: r };
    return { key, lo: r, hi: Infinity };
  } catch {
    return null;
  }
}
