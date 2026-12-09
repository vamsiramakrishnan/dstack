// RUNTIME of visual-essay (copied by `essay.mjs init`). The skill owns this file; the layers are yours.
// One clock drives every layer. See resources/INTERFACES.md in the visual-essay skill.
//
// A layer is an object with these members:
//   name            'three', 'dom', 'pixi' …
//   init(ctx)       build the layer and add its tracks to ctx.timeline; may return a promise
//   resize(w, h)    optional; the size of the stage in CSS pixels
//   render(frame)   optional; draw the frame. frame.p is progress 0..1. frame.now is wall-clock ms, or null when idle motion is frozen
//   stats()         optional; numbers such as { draw_calls, triangles }, summed across layers
//
// The page interface, as seen from outside:
//   ?p=0.35     render one still at that progress, with idle motion frozen
//   ?v=name     apply that variant's token overrides
//   ?freeze=1   run live, with idle motion frozen
//   document.documentElement.dataset.essayReady = '1' once the first complete frame is drawn
//   window.__essay = { layers, variant, progress, seek(p), stats() }
import { Timeline } from './timeline.js';

function setPath(target, dotted, value) {
  const segs = dotted.split('.');
  let node = target;
  for (let i = 0; i < segs.length - 1; i++) {
    if (typeof node[segs[i]] !== 'object' || node[segs[i]] === null) node[segs[i]] = {};
    node = node[segs[i]];
  }
  node[segs[segs.length - 1]] = value;
}

export async function createEssay({ tokens, scenes, variants = {}, layers }) {
  const query = new URLSearchParams(window.location.search);
  const still = query.has('p') ? Number(query.get('p')) : null;
  const frozen = still !== null || query.has('freeze');
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const root = document.documentElement;
  const stage = document.querySelector('#stage');

  // A variant overrides token values. No layer needs to know that it happened.
  const T = JSON.parse(JSON.stringify(tokens));
  const variant = variants[query.get('v')] ? query.get('v') : null;
  if (variant) {
    for (const [name, value] of Object.entries(variants[variant].js)) setPath(T, name, value);
    for (const [name, value] of Object.entries(variants[variant].css)) root.style.setProperty(name, value);
  }
  if (frozen) root.classList.add('frozen');

  const unit = T.scroll.units;
  const timeline = new Timeline(scenes.length * unit);
  const ctx = { tokens: T, scenes, timeline, unit, frozen, reduced, sceneStart: (id) => Math.max(0, scenes.findIndex((s) => s.id === id)) * unit };
  for (const layer of layers) await layer.init(ctx);

  let current = still === null ? 0 : Math.min(Math.max(still, 0), 1);
  const resize = () => {
    const box = stage ? stage.getBoundingClientRect() : { width: window.innerWidth, height: window.innerHeight };
    for (const layer of layers) if (layer.resize) layer.resize(box.width, box.height);
  };
  const draw = (now) => {
    timeline.seek(current);
    const frame = { p: current, now: frozen || reduced ? null : now };
    for (const layer of layers) if (layer.render) layer.render(frame);
  };
  const stats = () => {
    const sum = {};
    for (const layer of layers) if (layer.stats) for (const [key, value] of Object.entries(layer.stats())) if (typeof value === 'number') sum[key] = (sum[key] || 0) + value;
    return sum;
  };
  const totalSec = (T.scroll && T.scroll.duration) || scenes.length * unit;
  const renderAt = (t) => {
    const p = totalSec > 0 ? Math.min(Math.max(t / totalSec, 0), 1) : 0;
    current = p;
    draw(null);
    return p;
  };
  window.__essay = {
    layers: layers.map((layer) => layer.name),
    variant,
    get progress() { return current; },
    seek(p) { current = Math.min(Math.max(p, 0), 1); draw(null); },
    renderAt,
    stats,
  };
  window.renderAt = renderAt;

  resize();
  window.addEventListener('resize', () => { resize(); draw(null); });

  if (still !== null || reduced) {
    // One frame, then stop. Reduced-motion readers get the still and the article.
    draw(null);
    root.dataset.essayReady = '1';
    return window.__essay;
  }

  const spacer = document.querySelector('#scroll');
  if (spacer) spacer.style.height = `${scenes.length * parseFloat(T.scroll.scene)}vh`;
  // Exponential smoothing that settles within scroll.smooth seconds.
  const tau = T.scroll.smooth / (10 * Math.LN2);
  let last = performance.now();
  const frame = (now) => {
    const dt = (now - last) / 1000;
    last = now;
    const max = document.documentElement.scrollHeight - window.innerHeight;
    const target = max > 0 ? window.scrollY / max : 0;
    current += (target - current) * (1 - Math.exp(-dt / tau));
    if (Math.abs(target - current) < 1e-4) current = target;
    draw(now);
    root.dataset.essayReady = '1';
    window.requestAnimationFrame(frame);
  };
  window.requestAnimationFrame(frame);
  return window.__essay;
}
