/**
 * dstack Atomic Block — Zero-Coupling Parametric & Workbench Layer Contract
 *
 * Keep drawing code clean and independent of workbench internals during creation:
 * consume a small typed ``params.json`` object and optionally register separate delivered
 * layers only after native artwork review & selection completes.
 */

export function resolveParams(defaults, overrides = {}) {
  const out = structuredClone(defaults);
  for (const [k, v] of Object.entries(overrides || {})) {
    if (v && typeof v === "object" && !Array.isArray(v) && out[k] && typeof out[k] === "object") {
      out[k] = resolveParams(out[k], v);
    } else if (v !== undefined) {
      out[k] = v;
    }
  }
  return out;
}

/**
 * Emit a standard dstack.dag/v1 worker response JSON for ``node`` backend nodes.
 * @param {Record<string, {path: string, mediaType: string, role?: string}>} artifacts
 * @param {string[]} diagnostics
 */
export function buildWorkerResponse(artifacts, diagnostics = []) {
  return {
    protocolVersion: 1,
    artifacts,
    diagnostics,
  };
}
