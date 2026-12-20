/**
 * dstack Atomic Block — Publication-Grade Scientific Results Figure (Zero-Chartjunk SVG)
 *
 * Encodes Tufte × Nature/Science figure discipline:
 *   - Shared aligned scales across comparative series, zero floating legend boxes.
 *   - Direct endpoint callouts with exact tabular numerals and visible uncertainty bands (CI / SD).
 *   - Hairline axes with ticks strictly within the data range (range-frame).
 */

export function renderScientificSeriesSVG(spec) {
  const width = spec.width ?? 760;
  const height = spec.height ?? 420;
  const pad = { top: 44, right: 148, bottom: 52, left: 64 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;

  const series = spec.series || [];
  const allX = series.flatMap((s) => s.points.map((p) => p.x));
  const allY = series.flatMap((s) => s.points.flatMap((p) => [p.lo ?? p.y, p.hi ?? p.y]));
  const xMin = spec.xMin ?? Math.min(...allX);
  const xMax = spec.xMax ?? Math.max(...allX);
  const yMin = spec.yMin ?? Math.min(0, ...allY);
  const yMax = spec.yMax ?? Math.max(...allY);

  const sx = (x) => pad.left + ((x - xMin) / (xMax - xMin || 1)) * plotW;
  const sy = (y) => pad.top + plotH - ((y - yMin) / (yMax - yMin || 1)) * plotH;

  const layers = [
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${width} ${height}" width="${width}" height="${height}" style="font-family:Inter,system-ui,sans-serif;font-variant-numeric:tabular-nums">`,
    `  <rect width="${width}" height="${height}" fill="${spec.paper || "#f7f5f0"}"/>`,
    `  <text x="${pad.left}" y="26" font-size="15" font-weight="700" fill="#1b1611">${spec.title || ""}</text>`,
  ];

  // Range-frame baseline & subtle horizontal reference ticks
  const yTicks = spec.yTicks || [yMin, yMin + (yMax - yMin) * 0.5, yMax];
  for (const yt of yTicks) {
    const py = sy(yt).toFixed(1);
    layers.push(`  <line x1="${pad.left}" y1="${py}" x2="${pad.left + plotW}" y2="${py}" stroke="#dcd6ca" stroke-width="0.75"/>`);
    layers.push(`  <text x="${pad.left - 8}" y="${(Number(py) + 4).toFixed(1)}" text-anchor="end" font-size="11" fill="#5b5347">${yt.toFixed(spec.yDecimals ?? 0)}${spec.yUnit || ""}</text>`);
  }
  layers.push(`  <line x1="${pad.left}" y1="${pad.top + plotH}" x2="${pad.left + plotW}" y2="${pad.top + plotH}" stroke="#1b1611" stroke-width="1"/>`);

  for (const s of series) {
    const color = s.color || "#006d66";
    // Uncertainty ribbon (lo..hi) if supplied
    if (s.points.some((p) => p.lo !== undefined && p.hi !== undefined)) {
      const topPts = s.points.map((p) => `${sx(p.x).toFixed(1)},${sy(p.hi ?? p.y).toFixed(1)}`);
      const botPts = [...s.points].reverse().map((p) => `${sx(p.x).toFixed(1)},${sy(p.lo ?? p.y).toFixed(1)}`);
      layers.push(`  <polygon points="${[...topPts, ...botPts].join(" ")}" fill="${color}" fill-opacity="0.16"/>`);
    }
    const lineD = s.points.map((p, i) => `${i === 0 ? "M" : "L"}${sx(p.x).toFixed(1)},${sy(p.y).toFixed(1)}`).join(" ");
    layers.push(`  <path d="${lineD}" fill="none" stroke="${color}" stroke-width="${s.strokeWidth ?? 2.2}" stroke-linecap="round"/>`);
    for (const p of s.points) {
      layers.push(`  <circle cx="${sx(p.x).toFixed(1)}" cy="${sy(p.y).toFixed(1)}" r="3.2" fill="${color}" stroke="#f7f5f0" stroke-width="1.2"/>`);
    }
    const last = s.points[s.points.length - 1];
    if (last) {
      layers.push(
        `  <text x="${(sx(last.x) + 10).toFixed(1)}" y="${(sy(last.y) + 4).toFixed(1)}" font-size="12" font-weight="600" fill="${color}">${s.label} (${last.y}${spec.yUnit || ""})</text>`,
      );
    }
  }

  if (spec.xLabel) {
    layers.push(`  <text x="${(pad.left + plotW * 0.5).toFixed(1)}" y="${height - 14}" text-anchor="middle" font-size="11" fill="#5b5347">${spec.xLabel}</text>`);
  }
  layers.push("</svg>");
  return layers.join("\n");
}
