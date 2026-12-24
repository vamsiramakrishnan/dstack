// Captures review stills and run metrics with Playwright.
//
// The page interface (see resources/INTERFACES.md):
//   ?p=<progress>   render one still at that progress with idle motion frozen
//   ?v=<variant>    apply that variant's token overrides
//   ?freeze=1       run live with idle motion frozen
//   document.documentElement.dataset.essayReady = '1'   set after the first complete frame
//   window.__essay.seek(p), window.__essay.stats()       what the layers report, as seen from outside
import fs from 'node:fs';
import path from 'node:path';
import { loadPng } from './measure.mjs';
import { loadVariants } from './variants.mjs';
import { projectImport } from './util.mjs';

import { execFileSync } from 'node:child_process';

const ARGS = ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--enable-webgl', '--ignore-gpu-blocklist', '--disable-dev-shm-usage', '--hide-scrollbars'];

function normalizeUrl(root, rawUrl) {
  const u = rawUrl || 'http://localhost:5173/';
  if (/^https?:\/\/|^file:\/\//i.test(u)) return u;
  const abs = path.resolve(root, u);
  return fs.existsSync(abs) ? `file://${abs}` : u;
}

function hasPythonPlaywright() {
  try {
    execFileSync('python3', ['-B', '-c', 'import playwright, PIL'], { stdio: 'ignore' });
    return true;
  } catch {
    return false;
  }
}

function captureViaPython(root, model, opts, mode = 'base') {
  const url = normalizeUrl(root, opts.url);
  const outDir = path.join(root, opts.out || 'review');
  const { viewports, scenes, fractions, transition, settle } = plan(model);
  const { variants } = loadVariants(root, model);
  const variantNames = mode === 'variants'
    ? (opts.names && opts.names.length ? opts.names : Object.keys(variants)).filter((n) => variants[n])
    : [];
  if (mode === 'variants' && !variantNames.length) {
    return { skipped: 'no variants to capture. Add variants/<name>.md with a `| token | value |` table.' };
  }
  const cfg = { root, url, outDir, viewports, scenes, fractions, transition, settle, headed: !!opts.headed, mode, variantNames, args: ARGS };
  const py = `
import io, json, math, os, sys
from datetime import datetime, timezone
from PIL import Image
from playwright.sync_api import sync_playwright

cfg = json.loads(sys.argv[1])
root, url, out_dir = cfg["root"], cfg["url"], cfg["outDir"]
viewports, scenes, fractions = cfg["viewports"], cfg["scenes"], cfg["fractions"]
transition, settle, headed, mode = cfg["transition"], cfg["settle"], cfg["headed"], cfg["mode"]
variant_names, launch_args = cfg["variantNames"], cfg["args"]

def with_query(u, q):
    return u + ("&" if "?" in u else "?") + q

def wait_ready(page):
    try:
        page.wait_for_function("document.documentElement.dataset.essayReady === '1'", timeout=6000)
        return True
    except Exception:
        page.wait_for_timeout(700)
        return False

def diff_share(a_bytes, b_bytes, tol=12):
    a = Image.open(io.BytesIO(a_bytes)).convert("RGB")
    b = Image.open(io.BytesIO(b_bytes)).convert("RGB")
    if a.size != b.size:
        return 1.0
    ab, bb = a.tobytes(), b.tobytes()
    bad = 0
    total = len(ab) // 3
    for i in range(0, len(ab), 3):
        if abs(ab[i] - bb[i]) > tol or abs(ab[i+1] - bb[i+1]) > tol or abs(ab[i+2] - bb[i+2]) > tol:
            bad += 1
    return bad / max(1, total)

def make_sheet(bufs):
    ims = [Image.open(io.BytesIO(b)).convert("RGB") for b in bufs]
    k = max(1, math.ceil(ims[0].width / 480))
    w, h = ims[0].width // k, ims[0].height // k
    gap = 8
    out = Image.new("RGB", (len(ims) * w + (len(ims) - 1) * gap, h), (255, 255, 255))
    for n, im in enumerate(ims):
        out.paste(im.resize((w, h), Image.Resampling.LANCZOS), (n * (w + gap), 0))
    bio = io.BytesIO()
    out.save(bio, format="PNG")
    return bio.getvalue()

def rel_path(fp):
    return os.path.relpath(fp, root).replace(os.sep, "/")

def shoot(ctx, p_val, vname=None):
    page = ctx.new_page()
    q = f"p={p_val:.4f}" + (f"&v={vname}" if vname else "")
    page.goto(with_query(url, q), wait_until="load")
    is_ready = wait_ready(page)
    try:
        probe = page.evaluate("() => { const e = window.__essay; const ok = !!e && typeof e.seek === 'function' && typeof e.stats === 'function'; return { interface: ok, stats: ok ? e.stats() : null }; }")
    except Exception:
        probe = {"interface": False, "stats": None}
    buf = page.screenshot()
    page.close()
    return buf, is_ready, probe

stills, sheets = [], []
run = {
    "url": url, "at": datetime.now(timezone.utc).isoformat(), "headless": not headed,
    "deterministic": None, "reversible": None, "interface": None, "reduced_static": None,
    "draw_calls": None, "triangles": None, "frame_ms_p95": None, "load_kb": None, "text_words": None, "notes": []
}

with sync_playwright() as pw:
    if mode == "variants":
        for vp in viewports:
            # Isolated Chromium per viewport pass prevents SwiftShader OOM
            browser = pw.chromium.launch(channel="chromium", headless=not headed, args=launch_args)
            ctx = browser.new_context(viewport={"width": vp["w"], "height": vp["h"]}, device_scale_factor=1)
            for sc in scenes:
                mid_p = sc["lo"] + 0.5 * (sc["hi"] - sc["lo"])
                frames = []
                for vname in [None, *variant_names]:
                    d = os.path.join(out_dir, vp["name"], vname or "")
                    os.makedirs(d, exist_ok=True)
                    buf, _, _ = shoot(ctx, mid_p, vname)
                    fp = os.path.join(d, f"{sc['id']}-050.png")
                    with open(fp, "wb") as f: f.write(buf)
                    stills.append(rel_path(fp))
                    frames.append(buf)
                sfp = os.path.join(out_dir, vp["name"], f"variants-{sc['id']}.png")
                with open(sfp, "wb") as f: f.write(make_sheet(frames))
                sheets.append({"file": rel_path(sfp), "order": ["base", *variant_names]})
            ctx.close()
            browser.close()
        print(json.dumps({"stills": stills, "sheets": sheets, "names": variant_names}))
        sys.exit(0)

    for vi, vp in enumerate(viewports):
        # Isolated Chromium per viewport pass prevents SwiftShader OOM
        browser = pw.chromium.launch(channel="chromium", headless=not headed, args=launch_args)
        ctx = browser.new_context(viewport={"width": vp["w"], "height": vp["h"]}, device_scale_factor=1)
        d = os.path.join(out_dir, vp["name"])
        os.makedirs(d, exist_ok=True)
        for sc in scenes:
            for frac in fractions:
                buf, is_ready, probe = shoot(ctx, sc["lo"] + frac * (sc["hi"] - sc["lo"]))
                fp = os.path.join(d, f"{sc['id']}-{int(round(frac * 100)):03d}.png")
                with open(fp, "wb") as f: f.write(buf)
                stills.append(rel_path(fp))
                if vi == 0:
                    run["interface"] = 0 if run["interface"] == 0 else (1 if (probe.get("interface") and is_ready) else 0)
                    st = probe.get("stats") or {}
                    for k in ("draw_calls", "triangles"):
                        if isinstance(st.get(k), (int, float)):
                            run[k] = max(run[k] or 0, st[k])
        if transition >= 2:
            for i in range(len(scenes) - 1):
                edge = scenes[i]["hi"]
                delta = 0.25 * min(scenes[i]["hi"] - scenes[i]["lo"], scenes[i+1]["hi"] - scenes[i+1]["lo"])
                frames = [shoot(ctx, edge - delta + (2 * delta * n) / (transition - 1))[0] for n in range(transition)]
                sfp = os.path.join(d, f"transition-{scenes[i]['id']}-{scenes[i+1]['id']}.png")
                with open(sfp, "wb") as f: f.write(make_sheet(frames))
        if vi == 0:
            if run["interface"] != 1:
                run["notes"].append("interface is 0: the page must set the ready flag and expose window.__essay.seek and window.__essay.stats.")
            mid0 = scenes[0]["lo"] + 0.5 * (scenes[0]["hi"] - scenes[0]["lo"])
            a_buf, _, _ = shoot(ctx, mid0)
            b_buf, _, _ = shoot(ctx, mid0)
            run["deterministic"] = 1 if diff_share(a_buf, b_buf, 0) == 0 else 0

            page = ctx.new_page()
            total_bytes = [0]
            is_dev = [False]
            def on_resp(res):
                u_res = res.url
                if any(tok in u_res for tok in ("/@vite/", "/node_modules/.vite/", "webpack-dev-server", "/@fs/")):
                    is_dev[0] = True
                try: total_bytes[0] += len(res.body())
                except Exception: pass
            page.on("response", on_resp)
            page.goto(with_query(url, "freeze=1"), wait_until="networkidle")
            wait_ready(page)
            if url.startswith("file://"):
                run["load_kb"] = round(os.path.getsize(url[7:]) / 1024.0)
            elif is_dev[0]:
                run["notes"].append("load_kb not measured: this is a dev server. Capture a production build.")
            else:
                run["load_kb"] = round(total_bytes[0] / 1024.0)
            run["text_words"] = page.evaluate("() => { const el = document.querySelector('[data-essay-text], article, main'); return el ? (el.textContent || '').trim().split(/\\s+/).filter(Boolean).length : 0; }")

            max_y = page.evaluate("() => document.documentElement.scrollHeight - window.innerHeight")
            if max_y > 0:
                page.evaluate("(y) => window.scrollTo(0, y)", 0.8 * max_y)
                page.wait_for_timeout(min(settle, 2500))
                page.evaluate("(y) => window.scrollTo(0, y)", 0.4 * max_y)
                page.wait_for_timeout(min(settle, 2500))
                live_buf = page.screenshot()
                ref_buf, _, _ = shoot(ctx, 0.4)
                run["reversible"] = 1 if diff_share(live_buf, ref_buf, 12) <= 0.005 else 0
            else:
                run["reversible"] = 1
            page.close()

            calm = browser.new_context(viewport={"width": vp["w"], "height": vp["h"]}, device_scale_factor=1, reduced_motion="reduce")
            rp = calm.new_page()
            rp.goto(url, wait_until="load")
            wait_ready(rp)
            if rp.locator("canvas").count() > 0:
                c0 = rp.locator("canvas").first.screenshot()
                rmax = rp.evaluate("() => document.documentElement.scrollHeight - window.innerHeight")
                rp.evaluate("(y) => window.scrollTo(0, y)", max(0, 0.5 * rmax))
                rp.wait_for_timeout(min(settle, 1500))
                c1 = rp.locator("canvas").first.screenshot()
                run["reduced_static"] = 1 if diff_share(c0, c1, 2) <= 0.001 else 0
            else:
                run["reduced_static"] = 1
            calm.close()
            if not headed:
                run["notes"].append("frame_ms_p95 not measured: headless Chrome renders in software. Run capture with --headed.")
        ctx.close()
        browser.close()

os.makedirs(os.path.join(root, ".essay"), exist_ok=True)
with open(os.path.join(root, ".essay", "run.json"), "w") as f:
    json.dump(run, f, indent=2)
print(json.dumps({"stills": stills, "run": run}))
`;
  const raw = execFileSync('python3', ['-B', '-c', py, JSON.stringify(cfg)], { encoding: 'utf8', maxBuffer: 32 * 1024 * 1024 });
  return JSON.parse(raw.trim());
}

function plan(model) {
  const viewports = [...model.tokens.values()].filter((t) => t.name.startsWith('viewport.') && t.value.type === 'size').map((t) => ({ name: t.name.split('.')[1], w: t.value.w, h: t.value.h }));
  if (!viewports.length) viewports.push({ name: 'desktop', w: 1440, h: 900 });
  const ids = model.scenes.length ? model.scenes.map((s) => s.id) : ['S1'];
  const scenes = ids.map((id, i) => {
    const span = model.tokens.get(`scene.${id}.span`);
    return span && span.value.type === 'interval' ? { id, lo: span.value.lo, hi: span.value.hi } : { id, lo: i / ids.length, hi: (i + 1) / ids.length };
  });
  const list = model.tokens.get('capture.stills');
  const fractions = list && list.value.type === 'list' ? list.value.items.map(Number).filter((n) => n >= 0 && n <= 1) : [0, 0.25, 0.5, 0.75, 1];
  const tr = model.tokens.get('capture.transition');
  const smooth = model.tokens.get('scroll.smooth');
  return { viewports, scenes, fractions, transition: tr && tr.value.type === 'number' ? tr.value.n : 6, settle: (smooth && smooth.value.type === 'number' ? smooth.value.n : 1) * 2000 + 400 };
}

const ready = (page) => page.waitForFunction("document.documentElement.dataset.essayReady === '1'", null, { timeout: 6000 }).then(() => true).catch(() => page.waitForTimeout(700).then(() => false));
const withQuery = (url, q) => url + (url.includes('?') ? '&' : '?') + q;
const mid = (sc) => sc.lo + 0.5 * (sc.hi - sc.lo);
const relPath = (root, file) => path.relative(root, file).split(path.sep).join('/');

function diffShare(PNG, a, b, tol = 12) {
  const x = PNG.sync.read(a);
  const y = PNG.sync.read(b);
  if (x.width !== y.width || x.height !== y.height) return 1;
  let bad = 0;
  for (let i = 0; i < x.data.length; i += 4) if (Math.abs(x.data[i] - y.data[i]) > tol || Math.abs(x.data[i + 1] - y.data[i + 1]) > tol || Math.abs(x.data[i + 2] - y.data[i + 2]) > tol) bad++;
  return bad / (x.data.length / 4);
}

// Tiles frames left to right at reduced size, with a white gap between them.
function sheet(PNG, buffers) {
  const frames = buffers.map((b) => PNG.sync.read(b));
  const k = Math.max(1, Math.ceil(frames[0].width / 480));
  const w = Math.floor(frames[0].width / k);
  const h = Math.floor(frames[0].height / k);
  const gap = 8;
  const out = new PNG({ width: frames.length * w + (frames.length - 1) * gap, height: h });
  out.data.fill(255);
  frames.forEach((f, n) => {
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const s = ((y * k) * f.width + x * k) * 4;
      const d = (y * out.width + n * (w + gap) + x) * 4;
      out.data[d] = f.data[s]; out.data[d + 1] = f.data[s + 1]; out.data[d + 2] = f.data[s + 2]; out.data[d + 3] = 255;
    }
  });
  return PNG.sync.write(out);
}

async function open(root, opts) {
  const pw = (await projectImport('playwright', root)) || (await projectImport('playwright-core', root));
  if (!pw) return { skipped: 'playwright is not installed in this project. Run: npm i -D playwright && npx playwright install chromium' };
  const chromium = pw.chromium || (pw.default && pw.default.chromium);
  const launch = (extra) => chromium.launch({ channel: 'chromium', headless: !opts.headed, args: ARGS, ...extra });
  let browser;
  try { browser = await launch(process.env.ESSAY_CHROME ? { executablePath: process.env.ESSAY_CHROME } : {}); } catch { browser = await launch({ channel: 'chrome' }); }
  return { browser };
}

// One still. Returns the PNG buffer, whether the page signalled ready, and what window.__essay reports.
async function shoot(context, url, p, variant) {
  const page = await context.newPage();
  await page.goto(withQuery(url, `p=${p.toFixed(4)}${variant ? `&v=${variant}` : ''}`), { waitUntil: 'load' });
  const isReady = await ready(page);
  const probe = await page.evaluate(() => {
    const e = window.__essay;
    const ok = !!e && typeof e.seek === 'function' && typeof e.stats === 'function';
    return { interface: ok, stats: ok ? e.stats() : null };
  }).catch(() => ({ interface: false, stats: null }));
  const buf = await page.screenshot();
  await page.close();
  return { buf, ready: isReady, ...probe };
}

// opts: { url, headed, out }
export async function capture(root, model, opts = {}) {
  const pw = (await projectImport('playwright', root)) || (await projectImport('playwright-core', root));
  if (!pw) {
    if (hasPythonPlaywright()) return captureViaPython(root, model, opts, 'base');
    return { skipped: 'playwright is not installed (neither Node playwright nor Python playwright).' };
  }
  const PNG = await loadPng(root);
  const url = normalizeUrl(root, opts.url);
  const outDir = path.join(root, opts.out || 'review');
  const { viewports, scenes, fractions, transition, settle } = plan(model);
  const run = { url, at: new Date().toISOString(), headless: !opts.headed, deterministic: null, reversible: null, interface: null, reduced_static: null, draw_calls: null, triangles: null, frame_ms_p95: null, load_kb: null, text_words: null, notes: [] };
  const stills = [];
  for (const [vi, vp] of viewports.entries()) {
    // Isolated Chromium per viewport pass prevents SwiftShader OOM on heavy multi-scene essays
    const o = await open(root, opts);
    if (o.skipped) return o;
    const { browser } = o;
    try {
      const context = await browser.newContext({ viewport: { width: vp.w, height: vp.h }, deviceScaleFactor: 1 });
      const dir = path.join(outDir, vp.name);
      fs.mkdirSync(dir, { recursive: true });
      const shot = async (p) => (await shoot(context, url, p)).buf;

      for (const sc of scenes) {
        for (const f of fractions) {
          const s = await shoot(context, url, sc.lo + f * (sc.hi - sc.lo));
          const file = path.join(dir, `${sc.id}-${String(Math.round(f * 100)).padStart(3, '0')}.png`);
          fs.writeFileSync(file, s.buf);
          stills.push(relPath(root, file));
          if (vi === 0) {
            run.interface = run.interface === 0 ? 0 : (s.interface && s.ready ? 1 : 0);
            if (s.stats) for (const k of ['draw_calls', 'triangles']) if (typeof s.stats[k] === 'number') run[k] = Math.max(run[k] || 0, s.stats[k]);
          }
        }
      }
      if (PNG && transition >= 2) {
        for (let i = 0; i + 1 < scenes.length; i++) {
          const edge = scenes[i].hi;
          const d = 0.25 * Math.min(scenes[i].hi - scenes[i].lo, scenes[i + 1].hi - scenes[i + 1].lo);
          const frames = [];
          for (let n = 0; n < transition; n++) frames.push(await shot(edge - d + (2 * d * n) / (transition - 1)));
          fs.writeFileSync(path.join(dir, `transition-${scenes[i].id}-${scenes[i + 1].id}.png`), sheet(PNG, frames));
        }
      }
      if (vi === 0) {
        if (run.interface !== 1) run.notes.push('interface is 0: the page must set the ready flag and expose window.__essay.seek and window.__essay.stats.');
        const [a, b] = [await shot(mid(scenes[0])), await shot(mid(scenes[0]))];
        run.deterministic = PNG ? (diffShare(PNG, a, b, 0) === 0 ? 1 : 0) : (a.equals(b) ? 1 : 0);

        const page = await context.newPage();
        let bytes = 0;
        let dev = false;
        page.on('response', async (res) => {
          if (/\/@vite\/|\/node_modules\/\.vite\/|webpack-dev-server|\/@fs\//.test(res.url())) dev = true;
          try { bytes += (await res.body()).length; } catch { /* no body */ }
        });
        await page.goto(withQuery(url, 'freeze=1'), { waitUntil: 'networkidle' });
        await ready(page);
        if (url.startsWith('file://')) run.load_kb = Math.round(fs.statSync(url.slice(7)).size / 1024);
        else if (dev) run.notes.push('load_kb not measured: this is a dev server. Capture a production build (for example `vite preview`).');
        else run.load_kb = Math.round(bytes / 1024);
        run.text_words = await page.evaluate(() => {
          const el = document.querySelector('[data-essay-text], article, main');
          return el ? (el.textContent || '').trim().split(/\s+/).filter(Boolean).length : 0;
        });

        const max = await page.evaluate(() => document.documentElement.scrollHeight - window.innerHeight);
        if (max > 0 && PNG) {
          await page.evaluate((y) => window.scrollTo(0, y), 0.8 * max);
          await page.waitForTimeout(settle);
          await page.evaluate((y) => window.scrollTo(0, y), 0.4 * max);
          await page.waitForTimeout(settle);
          const live = await page.screenshot();
          run.reversible = diffShare(PNG, live, await shot(0.4)) <= 0.005 ? 1 : 0;
        }
        await page.close();

        if (PNG) {
          const calm = await browser.newContext({ viewport: { width: vp.w, height: vp.h }, deviceScaleFactor: 1, reducedMotion: 'reduce' });
          const rp = await calm.newPage();
          await rp.goto(url, { waitUntil: 'load' });
          await ready(rp);
          const canvas = rp.locator('canvas').first();
          if (await canvas.count()) {
            const before = await canvas.screenshot();
            const rmax = await rp.evaluate(() => document.documentElement.scrollHeight - window.innerHeight);
            await rp.evaluate((y) => window.scrollTo(0, y), Math.max(0, 0.5 * rmax));
            await rp.waitForTimeout(Math.min(settle, 1500));
            run.reduced_static = diffShare(PNG, before, await canvas.screenshot(), 2) <= 0.001 ? 1 : 0;
          } else run.reduced_static = 1;
          await calm.close();
        }

        if (!opts.headed) run.notes.push('frame_ms_p95 not measured: headless Chrome renders in software. Run capture with --headed.');
        else {
          const perf = await context.newPage();
          await perf.goto(url, { waitUntil: 'load' });
          await ready(perf);
          run.frame_ms_p95 = await perf.evaluate(() => new Promise((resolve) => {
            const maxY = document.documentElement.scrollHeight - window.innerHeight;
            const deltas = [];
            const t0 = performance.now();
            let last = t0;
            const tick = (now) => {
              deltas.push(now - last);
              last = now;
              const k = Math.min(1, (now - t0) / 3000);
              window.scrollTo(0, k * maxY);
              if (k < 1) requestAnimationFrame(tick);
              else { deltas.sort((x, y) => x - y); resolve(Math.round(deltas[Math.floor(deltas.length * 0.95)] * 10) / 10); }
            };
            requestAnimationFrame(tick);
          }));
          await perf.close();
        }
      }
      await context.close();
    } finally {
      await browser.close();
    }
  }
  fs.mkdirSync(path.join(root, '.essay'), { recursive: true });
  fs.writeFileSync(path.join(root, '.essay', 'run.json'), JSON.stringify(run, null, 2) + '\n');
  return { stills, run };
}

// The baseline is the last kept state: the stills and transition sheets that a reviewer sees as A.
// The first capture creates it. After that, only `essay.mjs log --kept` replaces it.
const KEEP = /^(S\d+-\d{3}|transition-.+)\.png$/;
const baselineDir = (root) => path.join(root, '.essay', 'baseline');
export const hasBaseline = (root) => fs.existsSync(baselineDir(root));
export function saveBaseline(root, out = 'review') {
  const from = path.join(root, out);
  let viewports = [];
  try { viewports = fs.readdirSync(from, { withFileTypes: true }).filter((e) => e.isDirectory()).map((e) => e.name); } catch { return 0; }
  const files = viewports.flatMap((vp) => fs.readdirSync(path.join(from, vp)).filter((f) => KEEP.test(f)).map((f) => path.join(vp, f)));
  if (!files.length) return 0;
  fs.rmSync(baselineDir(root), { recursive: true, force: true });
  for (const f of files) {
    fs.mkdirSync(path.dirname(path.join(baselineDir(root), f)), { recursive: true });
    fs.copyFileSync(path.join(from, f), path.join(baselineDir(root), f));
  }
  return files.length;
}

// Quick comparison for the sketch stage: one still per scene for the base look and for each variant, tiled side by side.
// opts: { url, headed, out, names }
export async function captureVariants(root, model, opts = {}) {
  const { variants } = loadVariants(root, model);
  const names = (opts.names && opts.names.length ? opts.names : Object.keys(variants)).filter((n) => variants[n]);
  if (!names.length) return { skipped: 'no variants to capture. Add variants/<name>.md with a `| token | value |` table.' };
  const pw = (await projectImport('playwright', root)) || (await projectImport('playwright-core', root));
  if (!pw) {
    if (hasPythonPlaywright()) return captureViaPython(root, model, opts, 'variants');
    return { skipped: 'playwright is not installed (neither Node playwright nor Python playwright).' };
  }
  const PNG = await loadPng(root);
  const url = normalizeUrl(root, opts.url);
  const outDir = path.join(root, opts.out || 'review');
  const { viewports, scenes } = plan(model);
  const stills = [];
  const sheets = [];
  for (const vp of viewports) {
    const o = await open(root, opts);
    if (o.skipped) return o;
    const { browser } = o;
    try {
      const context = await browser.newContext({ viewport: { width: vp.w, height: vp.h }, deviceScaleFactor: 1 });
      for (const sc of scenes) {
        const frames = [];
        for (const name of [null, ...names]) {
          const dir = path.join(outDir, vp.name, name || '');
          fs.mkdirSync(dir, { recursive: true });
          const s = await shoot(context, url, mid(sc), name);
          const file = path.join(dir, `${sc.id}-050.png`);
          fs.writeFileSync(file, s.buf);
          stills.push(relPath(root, file));
          frames.push(s.buf);
        }
        if (PNG) {
          const file = path.join(outDir, vp.name, `variants-${sc.id}.png`);
          fs.writeFileSync(file, sheet(PNG, frames));
          sheets.push({ file: relPath(root, file), order: ['base', ...names] });
        }
      }
      await context.close();
    } finally {
      await browser.close();
    }
  }
  return { stills, sheets, names };
}
