// Borrowable atomic block: tufte-data-micro.js
// Sensibilities: Edward Tufte (high data-ink ratio inline sparklines, direct endpoint labels,
// shared-scale small multiples, zero chartjunk), Massimo Vignelli (45°/90° octilinear schematic
// routing for diagrammatic honesty), Susan Kare (crisp integer/half-pixel 16x16 geometric icons),
// Bloomberg Terminal & SBB CFF FFS (tabular direct-readout legibility).

function escAttr(str) {
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

// Edward Tufte word-sized inline sparkline SVG: zero axes, zero boxes, optional normal band,
// direct endpoint dot + terminal value readout.
export function renderSparklineSVG(values, {
  width = 112,
  height = 24,
  stroke = "currentColor",
  accent = "#b63322",
  band = null, // optional [low, high] normal reference band
  domain = null, // optional [min, max] shared across small multiples
  label = "",
} = {}) {
  const pts = (values || []).map(Number).filter(Number.isFinite);
  if (pts.length < 2) {
    return `<svg width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" aria-hidden="true"></svg>`;
  }
  const padX = 4;
  const padY = 4;
  const lo = domain ? domain[0] : Math.min(...pts);
  const hi = domain ? domain[1] : Math.max(...pts);
  const span = hi - lo || 1;
  const innerW = width - padX * 2;
  const innerH = height - padY * 2;

  const toX = (i) => padX + (i / (pts.length - 1)) * innerW;
  const toY = (v) => padY + innerH - ((v - lo) / span) * innerH;

  const d = pts
    .map((v, i) => `${i === 0 ? "M" : "L"}${toX(i).toFixed(1)} ${toY(v).toFixed(1)}`)
    .join(" ");

  let bandEl = "";
  if (Array.isArray(band) && band.length === 2) {
    const yTop = toY(Math.max(band[0], band[1]));
    const yBot = toY(Math.min(band[0], band[1]));
    bandEl = `<rect x="${padX}" y="${yTop.toFixed(1)}" width="${innerW}" height="${Math.max(1, yBot - yTop).toFixed(1)}" fill="currentColor" opacity="0.08" />`;
  }

  const lastX = toX(pts.length - 1).toFixed(1);
  const lastY = toY(pts[pts.length - 1]).toFixed(1);
  const aria = label
    ? `role="img" aria-label="${escAttr(label)}"`
    : `aria-hidden="true"`;

  return (
    `<svg width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" fill="none" ${aria}>` +
    bandEl +
    `<path d="${d}" stroke="${escAttr(stroke)}" stroke-width="1.35" stroke-linecap="round" stroke-linejoin="round" />` +
    `<circle cx="${lastX}" cy="${lastY}" r="2.2" fill="${escAttr(accent)}" />` +
    `</svg>`
  );
}

// Edward Tufte small multiples: computes one shared [min, max] domain across all series
// so visual slopes are strictly honest across panels.
export function renderSmallMultiples(seriesList, options = {}) {
  const allVals = seriesList.flatMap((s) => (s.values || []).map(Number).filter(Number.isFinite));
  const sharedDomain = allVals.length ? [Math.min(...allVals), Math.max(...allVals)] : [0, 1];
  return seriesList.map((s) => {
    const last = s.values && s.values.length ? s.values[s.values.length - 1] : null;
    return {
      id: s.id || s.label,
      label: s.label,
      latest: last,
      domain: sharedDomain,
      svg: renderSparklineSVG(s.values, { ...options, domain: sharedDomain, label: s.label }),
    };
  });
}

// Massimo Vignelli 1972 NYC Subway / Harry Beck octilinear (45° / 90°) SVG schematic path
// connecting (x1, y1) to (x2, y2) with zero arbitrary diagonal clutter.
export function octilinearPath(x1, y1, x2, y2, { diagonalFirst = true } = {}) {
  const dx = x2 - x1;
  const dy = y2 - y1;
  const adx = Math.abs(dx);
  const ady = Math.abs(dy);
  if (adx < 0.01 || ady < 0.01 || Math.abs(adx - ady) < 0.01) {
    return `M${x1} ${y1} L${x2} ${y2}`;
  }
  const diag = Math.min(adx, ady);
  const sx = Math.sign(dx);
  const sy = Math.sign(dy);
  const mx = diagonalFirst ? x1 + sx * diag : x2 - sx * diag;
  const my = diagonalFirst ? y1 + sy * diag : y2 - sy * diag;
  return `M${x1} ${y1} L${mx} ${my} L${x2} ${y2}`;
}

// Susan Kare / Otl Aicher inspired pixel-economy 16x16 integer-grid geometric icons.
const CRISP_ICONS = Object.freeze({
  command: '<path d="M5 6a1.5 1.5 0 1 1 1.5-1.5V6H5Zm4.5 0V4.5A1.5 1.5 0 1 1 11 6H9.5ZM6.5 6h3v4h-3V6ZM5 10h1.5v1.5A1.5 1.5 0 1 1 5 10Zm4.5 0H11a1.5 1.5 0 1 1-1.5 1.5V10Z"/>',
  undo: '<path d="M6 4 2.5 7.5 6 11M3 7.5h6.5a3 3 0 0 1 0 6H7"/>',
  check: '<path d="M3 8.5 6.5 12 13 4.5"/>',
  alert: '<path d="M8 2.5 14 13H2L8 2.5ZM8 6.5v3M8 11.2v.3"/>',
  sliders: '<path d="M2.5 4.5h11M2.5 8h11M2.5 11.5h11M5.5 3v3M10.5 6.5v3M7 10v3"/>',
  arrowRight: '<path d="M3 8h10M9.5 4.5 13 8l-3.5 3.5"/>',
});

export function renderCrispIcon(name, { size = 16, strokeWidth = 1.5, title = "" } = {}) {
  const glyph = CRISP_ICONS[name];
  if (!glyph) {
    throw new Error(`Unknown crisp icon '${name}'; available: ${Object.keys(CRISP_ICONS).join(", ")}`);
  }
  const aria = title ? `role="img" aria-label="${escAttr(title)}"` : `aria-hidden="true"`;
  return (
    `<svg width="${size}" height="${size}" viewBox="0 0 16 16" fill="none" ` +
    `stroke="currentColor" stroke-width="${strokeWidth}" stroke-linecap="square" stroke-linejoin="miter" ${aria}>` +
    glyph +
    `</svg>`
  );
}
