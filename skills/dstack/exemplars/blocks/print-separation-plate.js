/**
 * dstack Atomic Block — Spot-Ink Print Separation & Overprint Plate (Risograph / Woodcut / Halftone)
 *
 * Separates artwork into physical ink plates (e.g. Indigo + Vermilion + Ochre on warm cotton rag)
 * with realistic multiply overprint, controlled sub-pixel plate misregistration, and optional
 * rotated halftone dot screens.
 */

export function drawHalftoneScreen(ctx, width, height, { angleDeg = 15, spacing = 7, hex = "#1f3a68", densityFn }) {
  const rad = (angleDeg * Math.PI) / 180;
  const cos = Math.cos(rad);
  const sin = Math.sin(rad);
  const diag = Math.hypot(width, height);
  const cx = width * 0.5;
  const cy = height * 0.5;

  ctx.save();
  ctx.fillStyle = hex;
  for (let u = -diag * 0.5; u <= diag * 0.5; u += spacing) {
    for (let v = -diag * 0.5; v <= diag * 0.5; v += spacing) {
      const x = cx + u * cos - v * sin;
      const y = cy + u * sin + v * cos;
      if (x < -spacing || x > width + spacing || y < -spacing || y > height + spacing) continue;
      const d = Math.max(0, Math.min(1, densityFn(x / width, y / height)));
      if (d <= 0.03) continue;
      const r = Math.sqrt(d) * spacing * 0.52;
      ctx.beginPath();
      ctx.arc(x, y, r, 0, Math.PI * 2);
      ctx.fill();
    }
  }
  ctx.restore();
}

/**
 * Composite separated spot-ink offscreen canvases onto a warm paper substrate with physical
 * overprint multiply and controlled press misregistration.
 * @param {CanvasRenderingContext2D} dstCtx
 * @param {Array<{canvas: HTMLCanvasElement, dx?: number, dy?: number, opacity?: number}>} plates
 * @param {string} paperHex
 */
export function compositeInkPlates(dstCtx, plates, paperHex = "#f3ede0") {
  const { width, height } = dstCtx.canvas;
  dstCtx.save();
  dstCtx.globalCompositeOperation = "source-over";
  dstCtx.fillStyle = paperHex;
  dstCtx.fillRect(0, 0, width, height);

  dstCtx.globalCompositeOperation = "multiply";
  for (const plate of plates) {
    dstCtx.globalAlpha = plate.opacity ?? 0.92;
    dstCtx.drawImage(plate.canvas, plate.dx ?? 0, plate.dy ?? 0);
  }
  dstCtx.restore();
}
