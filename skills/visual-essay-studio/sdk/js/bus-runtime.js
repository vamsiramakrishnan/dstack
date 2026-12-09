// Zero-dependency unified single-clock runtime & ElementBus contract for Visual Essay Studio
const clamp = (v, lo, hi) => (Number.isFinite(v) ? Math.min(hi, Math.max(lo, v)) : lo);

export function createStudioBus({ durationSec = 18, onRender = null, onOrbit = null } = {}) {
  const dur = Math.max(0.001, Number(durationSec) || 18), subs = new Set();
  const hasWin = typeof window !== 'undefined';
  const params = hasWin && typeof location !== 'undefined' ? new URLSearchParams(location.search) : new URLSearchParams();
  const reducedMotion = Boolean(hasWin && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches);
  const oParts = (params.get('orbit') || '').split(',').map(Number);
  const orbit = {
    yaw: Number.isFinite(oParts[0]) ? oParts[0] : 0,
    pitch: Number.isFinite(oParts[1]) ? oParts[1] : 0,
    active: params.has('orbit') && oParts.length >= 2 && oParts.every(Number.isFinite),
  };

  let t = 0, progress = 0, rafId = 0, lastMs = 0, frameCount = 0, started = false, theme = null, exportQuality = false;
  let frozen = params.get('freeze') === '1' || params.get('freeze') === 'true';
  if (params.has('t')) { t = clamp(parseFloat(params.get('t')), 0, dur); progress = t / dur; frozen = true; }
  else if (params.has('p')) { progress = clamp(parseFloat(params.get('p')), 0, 1); t = progress * dur; frozen = true; }

  const emit = (dt = 0) => {
    frameCount += 1;
    const snap = { t, p: progress, dt, frozen, manualMode: frozen, reducedMotion, orbit: { ...orbit }, durationSec: dur, theme, exportQuality };
    for (const fn of subs) fn(snap);
    if (typeof onRender === 'function') onRender(snap);
    return snap;
  };
  const stopRaf = () => { if (rafId && hasWin && typeof cancelAnimationFrame === 'function') cancelAnimationFrame(rafId); rafId = 0; };
  const renderAt = (tSec) => { stopRaf(); frozen = true; t = clamp(Number(tSec), 0, dur); progress = t / dur; emit(0); return { t, p: progress }; };
  const seek = (p) => renderAt(clamp(Number(p), 0, 1) * dur);
  const setOrbit = (yawDeg = 0, pitchDeg = 0) => {
    orbit.yaw = Number(yawDeg) || 0; orbit.pitch = Number(pitchDeg) || 0; orbit.active = true;
    if (typeof onOrbit === 'function') onOrbit({ ...orbit });
    emit(0);
    return { ...orbit };
  };
  const step = (dtSec = 1 / 24) => {
    const dt = Number.isFinite(Number(dtSec)) ? Number(dtSec) : 1 / 24;
    t = clamp(t + dt, 0, dur); progress = t / dur; emit(dt);
    return { t, p: progress };
  };
  const tick = (nowMs) => {
    if (frozen) { rafId = 0; return; }
    const dt = lastMs ? Math.min(0.05, Math.max(0, (nowMs - lastMs) / 1000)) : 0;
    lastMs = nowMs; t = (t + dt) % dur; progress = t / dur; emit(dt);
    rafId = requestAnimationFrame(tick);
  };
  const setManualMode = (on) => {
    frozen = Boolean(on);
    if (frozen) stopRaf();
    else if (started && !rafId && hasWin && typeof requestAnimationFrame === 'function') { lastMs = performance.now(); rafId = requestAnimationFrame(tick); }
  };
  const start = () => {
    started = true;
    if (typeof document !== 'undefined') document.documentElement.dataset.essayReady = '1';
    if (hasWin) window.__ready = true;
    if (orbit.active && typeof onOrbit === 'function') onOrbit({ ...orbit });
    emit(0);
    if (!frozen && !rafId && hasWin && typeof requestAnimationFrame === 'function') { lastMs = performance.now(); rafId = requestAnimationFrame(tick); }
    return bus;
  };
  const bus = {
    durationSec: dur, get progress() { return progress; }, get t() { return t; },
    get frozen() { return frozen; }, get reducedMotion() { return reducedMotion; }, get orbit() { return { ...orbit }; },
    subscribe(fn) { if (typeof fn === 'function') subs.add(fn); return () => subs.delete(fn); },
    start, stop: () => { frozen = true; stopRaf(); }, renderAt, seek, setOrbit, setManualMode, step,
    stats: () => ({ t, p: progress, durationSec: dur, frozen, reducedMotion, orbit: { ...orbit }, subscribers: subs.size, frameCount }),
  };

  if (hasWin) {
    window.renderAt = renderAt;
    window.__essay = { durationSec: dur, get progress() { return progress; }, seek, renderAt, setOrbit, setManualMode, step, stats: bus.stats, bus };
    window.__ESSAY__ = {
      setManualMode, step, renderAt,
      snapScene(v = 0.5) { return Number(v) >= 0 && Number(v) <= 1 ? seek(v) : renderAt(v); },
      setTheme(next) { theme = next; if (typeof document !== 'undefined' && next != null) document.documentElement.dataset.theme = String(next); emit(0); },
      setCamOverride(yaw, pitch) { return typeof yaw === 'object' && yaw ? setOrbit(yaw.yaw ?? yaw[0], yaw.pitch ?? yaw[1]) : setOrbit(yaw, pitch); },
      setExportQuality(on) { exportQuality = Boolean(on); emit(0); },
      refreshShadows() { emit(0); },
    };
  }
  return bus;
}

export function createElementBus(studioBus = null) {
  const anchors = new Map();
  const eb = {
    clock: { t: 0, p: 0, wallT: 0, sceneIdx: 0, localP: 0, frozen: false, reducedMotion: false },
    tracking: { cursorNDC: { x: 0.12, y: 0.08 }, velocity: { vx: 0, vy: 0 }, isFollowingUser: false, headingDeg: 142 },
    lever: { dragging: false, offsets: [0, 0, 0, 0, 0, 0], targets: [0, 0, 0, 0, 0, 0] },
    setAnchor(id, worldPos, worldNormal = { x: 0, y: 1, z: 0 }, meta = {}) {
      anchors.set(id, { id, worldPos, worldNormal, meta, screen: { x: 0, y: 0, visible: false, facing: 1 } });
    },
    projectAnchors(camera, w, h) {
      for (const a of anchors.values()) {
        const p = typeof a.worldPos?.clone === 'function' ? a.worldPos.clone().project(camera) : { x: a.worldPos?.x ?? 0, y: a.worldPos?.y ?? 0, z: a.worldPos?.z ?? 0 };
        let facing = 1;
        if (camera?.position && a.worldNormal && a.worldPos) {
          const dx = camera.position.x - a.worldPos.x, dy = camera.position.y - a.worldPos.y, dz = camera.position.z - a.worldPos.z;
          const len = Math.hypot(dx, dy, dz) || 1;
          facing = ((a.worldNormal.x || 0) * dx + (a.worldNormal.y || 0) * dy + (a.worldNormal.z || 0) * dz) / len;
        }
        a.screen = { x: (p.x * 0.5 + 0.5) * w, y: (-p.y * 0.5 + 0.5) * h, visible: p.z >= -1 && p.z <= 1 && facing > 0, facing };
      }
      return eb.getAllAnchors();
    },
    getAllAnchors: () => Array.from(anchors.values()),
  };
  if (studioBus?.subscribe) studioBus.subscribe(({ t, p, frozen, reducedMotion }) => Object.assign(eb.clock, { t, p, wallT: t, frozen, reducedMotion }));
  return eb;
}
