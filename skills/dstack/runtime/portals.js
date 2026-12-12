// Each HTML host owns a camera. One transparent drawing buffer follows the viewport.
import { TrackingContext, TrackedElement } from 'portalgl/track';
import { WebGLRenderer } from 'three';

export function mountPortals(create) {
  const canvas = document.createElement('canvas');
  const context = canvas.getContext('webgl2', { alpha: true, antialias: true });
  if (!context) {
    window.__DSTACK_READY__ ??= true; // The fallback figures are already complete.
    return null;
  }
  const renderer = new WebGLRenderer({ canvas, context, alpha: true });
  renderer.autoClear = false;
  canvas.setAttribute('aria-hidden', 'true');
  canvas.style.cssText = 'position:fixed;left:0;top:0;pointer-events:none;z-index:var(--portal-layer,1)';
  document.body.append(canvas);

  const source = new TrackingContext();
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  const lifetime = new AbortController();
  const { signal } = lifetime;
  let pending = 0;
  let lost = false;
  let width, height, ratio;

  function invalidate() {
    if (!signal.aborted && !lost && !pending) pending = requestAnimationFrame(draw);
  }
  function refresh() {
    source.refresh();
    invalidate();
  }

  const views = Array.from(document.querySelectorAll('[data-portal]'), host => {
    const tracked = new TrackedElement({ source, element: host });
    tracked.on('bounds', invalidate);
    return { host, tracked, id: host.dataset.portal };
  });

  function draw() {
    pending = 0;
    if (lost || signal.aborted) return;
    source.update();
    const dpr = Math.min(devicePixelRatio, 2);
    if (width !== innerWidth || height !== innerHeight || ratio !== dpr) {
      width = innerWidth;
      height = innerHeight;
      ratio = dpr;
      renderer.setPixelRatio(ratio);
      renderer.setSize(width, height);
    }
    renderer.setScissorTest(false);
    renderer.setClearColor(0, 0);
    renderer.clear();
    for (const view of views) {
      const { host, id, tracked: { rect } } = view;
      if (!rect || view.failed) continue;
      const { left, top, width: w, height: h } = rect;
      const x = Math.max(left, 0), y = Math.max(top, 0);
      const right = Math.min(left + w, width), bottom = Math.min(top + h, height);
      if (x >= right || y >= bottom) continue;

      try {
        view.figure ??= create({ host, id, renderer, invalidate, signal });
        const { scene, camera } = view.figure;
        if (camera.isPerspectiveCamera && camera.aspect !== w / h) {
          camera.aspect = w / h;
          camera.updateProjectionMatrix();
        }
        view.figure.frame?.({
          width: w, height: h, reducedMotion: motion.matches,
          progress: motion.matches ? 0.5 : (height - top) / (height + h),
        });
        // Only the scissor shrinks on exit. Resizing the viewport would zoom the figure.
        renderer.setViewport(left, height - top - h, w, h);
        renderer.setScissor(x, height - bottom, right - x, bottom - y);
        renderer.setScissorTest(true);
        renderer.clearDepth();
        renderer.render(scene, camera);
        host.toggleAttribute('data-portal-live', true);
      } catch (error) {
        view.failed = true;
        host.removeAttribute('data-portal-live');
        console.error('Could not render portal', id, error);
      }
    }
    renderer.setScissorTest(false);
    // Allow dom-audit to capture the first measured frame, including an article
    // whose first figure is below the fold. Respect an author-owned ready flag.
    if (views.every(view => view.tracked.rect)) window.__DSTACK_READY__ ??= true;
  }

  function showFallbacks() {
    cancelAnimationFrame(pending);
    pending = 0;
    canvas.hidden = true;
    for (const { host } of views) host.removeAttribute('data-portal-live');
  }
  function destroy() {
    if (signal.aborted) return;
    lifetime.abort();
    showFallbacks();
    reflow.disconnect();
    source.destroy();
    for (const { figure } of views) {
      try { figure?.dispose?.(); }
      catch (error) { console.error('Could not dispose portal', error); }
    }
    views.length = 0;
    renderer.dispose();
    canvas.remove();
  }
  // Content above a host can move it without changing the host's own size.
  const reflow = new ResizeObserver(refresh);
  reflow.observe(document.body);
  document.fonts.ready.then(refresh);
  window.addEventListener('resize', refresh, { signal });
  motion.addEventListener('change', invalidate, { signal });
  canvas.addEventListener('webglcontextlost', event => {
    event.preventDefault();
    lost = true;
    showFallbacks();
  }, { signal });
  canvas.addEventListener('webglcontextrestored', () => {
    lost = false;
    canvas.hidden = false;
    refresh();
  }, { signal });
  window.addEventListener('pagehide', event => { if (!event.persisted) destroy(); }, { signal });
  window.addEventListener('pageshow', refresh, { signal });
  invalidate();
  return { invalidate, refresh, destroy };
}
