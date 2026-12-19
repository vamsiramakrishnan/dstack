// Borrowable atomic block: fluid-ui-motion.js
// Sensibilities: WWDC 2018 "Designing Fluid Interfaces" (interruptible springs with response +
// dampingFraction, velocity projection, rubber-banding, origin continuity) + Emil Kowalski
// "AI for UI" (frequency-based animation gate, <300ms custom ease-out, never scale(0),
// adjacent tooltip delay suppression, prefers-reduced-motion respect).

export const EASE_OUT_STRONG = "cubic-bezier(0.23, 1, 0.32, 1)";
export const EASE_OUT_QUART = "cubic-bezier(0.25, 1, 0.5, 1)";
export const EASE_IN_OUT_SMOOTH = "cubic-bezier(0.77, 0, 0.175, 1)";

export const UI_DURATION_MS = Object.freeze({
  press: 120,
  toggle: 150,
  popover: 200,
  drawer: 260,
  ceiling: 300,
});

// Emil Kowalski's frequency-based animation decision framework:
// Never animate keyboard shortcuts, high-frequency repeat actions (>100x/day), or reduced-motion.
export function shouldAnimate({
  frequency = "low", // "high" | "medium" | "low"
  isKeyboard = false,
  purpose = "spatial", // "spatial" | "feedback" | "focal" | "decorative"
  reducedMotion = null,
} = {}) {
  const prefersReduced =
    reducedMotion !== null
      ? Boolean(reducedMotion)
      : typeof window !== "undefined" &&
        typeof window.matchMedia === "function" &&
        window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (prefersReduced) return false;
  if (isKeyboard) return false;
  if (frequency === "high") return false;
  if (purpose === "decorative" && frequency !== "low") return false;
  return true;
}

// WWDC 2018 velocity projection: where a gesture naturally comes to rest under deceleration.
// velocityPxPerSec: pointer velocity at release (px/s)
// decelerationRate: 0.998 (UIScrollView normal) or 0.990 (fast)
export function projectVelocity(velocityPxPerSec, decelerationRate = 0.998) {
  const d = Math.min(0.9999, Math.max(0.8, decelerationRate));
  return (velocityPxPerSec / 1000) * (d / (1 - d));
}

// WWDC 2018 rubber-banding resistance past a scroll/drag boundary.
export function rubberBand(offset, dimension, coeff = 0.55) {
  if (dimension <= 0) return 0;
  const sign = offset < 0 ? -1 : 1;
  const abs = Math.abs(offset);
  return sign * ((abs * dimension * coeff) / (dimension + coeff * abs));
}

// WWDC 2018 interruptible spring integrator parameterized by intuitive (response, dampingFraction)
// rather than opaque stiffness/damping guesses.
// response: undamped period in seconds (e.g. 0.28s snappy, 0.42s fluid sheet)
// dampingFraction: 1.0 = critically damped (no bounce), 0.78 = subtle physical settle
export function createSpring({
  value = 0,
  target = 0,
  velocity = 0,
  response = 0.3,
  dampingFraction = 0.86,
  precision = 0.001,
} = {}) {
  const r = Math.max(0.05, response);
  const zeta = Math.max(0.1, dampingFraction);
  const omega = (2 * Math.PI) / r;
  const stiffness = omega * omega;
  const damping = 2 * zeta * omega;

  const state = { value, target, velocity, stiffness, damping };

  function step(dtSeconds) {
    // Substep if frame delta is large so physics stays unconditionally stable.
    const clamped = Math.min(0.064, Math.max(0, dtSeconds));
    const substeps = Math.max(1, Math.ceil(clamped / 0.008));
    const h = clamped / substeps;
    for (let i = 0; i < substeps; i++) {
      const disp = state.value - state.target;
      const accel = -state.stiffness * disp - state.damping * state.velocity;
      state.velocity += accel * h;
      state.value += state.velocity * h;
    }
    if (
      Math.abs(state.value - state.target) <= precision &&
      Math.abs(state.velocity) <= precision * 10
    ) {
      state.value = state.target;
      state.velocity = 0;
      return { value: state.value, velocity: 0, settled: true };
    }
    return { value: state.value, velocity: state.velocity, settled: false };
  }

  function setTarget(nextTarget, impulseVelocity = null) {
    state.target = nextTarget;
    if (typeof impulseVelocity === "number") {
      state.velocity = impulseVelocity;
    }
  }

  return { state, step, setTarget };
}

// Emil Kowalski origin-aware popover geometry: never scale from 0; anchor transform-origin to trigger.
export function computePopoverOrigin(triggerRect, popoverRect) {
  const tx = triggerRect.left + triggerRect.width / 2;
  const ty = triggerRect.top + triggerRect.height / 2;
  const ox = Math.max(0, Math.min(popoverRect.width, tx - popoverRect.left));
  const oy = Math.max(0, Math.min(popoverRect.height, ty - popoverRect.top));
  return {
    transformOrigin: `${Math.round(ox)}px ${Math.round(oy)}px`,
    initialScale: 0.96,
    initialOpacity: 0,
    durationMs: UI_DURATION_MS.popover,
    easing: EASE_OUT_STRONG,
  };
}

// Emil Kowalski adjacent tooltip delay suppression:
// First tooltip waits `openDelayMs` (400ms); moving directly to a sibling tooltip opens in 0ms
// until `cooldownMs` (350ms) elapses after leaving the group.
export function createTooltipDelayGroup({ openDelayMs = 400, cooldownMs = 350 } = {}) {
  let warmUntil = 0;
  return {
    getDelayMs(now = Date.now()) {
      return now <= warmUntil ? 0 : openDelayMs;
    },
    markOpened(now = Date.now()) {
      warmUntil = now + cooldownMs;
    },
    markClosed(now = Date.now()) {
      warmUntil = now + cooldownMs;
    },
    reset() {
      warmUntil = 0;
    },
  };
}
