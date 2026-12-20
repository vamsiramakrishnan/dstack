/**
 * dstack Atomic Block — Receiver-Clipped 2D Light & Occlusion Guide Compositor
 *
 * Consumes pixel-aligned guides emitted by ``dstack_cli.py solve scene.json --out-dir out/``:
 *   - ``guides/light_guide.png``   (Lambertian direct + ambient luminance)
 *   - ``guides/shadow_mask.png``   (cast shadow receivers)
 *   - ``guides/part_id.png``       (flat RGB object IDs for exact receiver clipping)
 *   - ``guides/part_id_legend.json``
 *
 * Keeps cast shadows and warm/cool light splits strictly clipped inside each visible
 * 2D receiver surface (never bleeding across foreground sleeves, props, or ledges).
 */

export function hexToRgb(hex) {
  const clean = String(hex).replace(/^#/, "");
  return [
    parseInt(clean.slice(0, 2), 16),
    parseInt(clean.slice(2, 4), 16),
    parseInt(clean.slice(4, 6), 16),
  ];
}

export function extractReceiverMask(partIdImageData, targetHex, tolerance = 4) {
  const [tr, tg, tb] = hexToRgb(targetHex);
  const { data, width, height } = partIdImageData;
  const mask = new Uint8Array(width * height);
  for (let i = 0, p = 0; i < data.length; i += 4, p++) {
    if (
      Math.abs(data[i] - tr) <= tolerance &&
      Math.abs(data[i + 1] - tg) <= tolerance &&
      Math.abs(data[i + 2] - tb) <= tolerance
    ) {
      mask[p] = 1;
    }
  }
  return mask;
}

/**
 * Apply receiver-clipped directional key light & cool shadow tint directly onto a 2D canvas.
 * @param {CanvasRenderingContext2D} ctx - 2D painting canvas already containing flat/painted receiver fills
 * @param {object} guides - { lightData: ImageData, shadowData: ImageData, partIdData: ImageData }
 * @param {object} options - { receiverHex, warmTint: [r,g,b], shadowTint: [r,g,b], shadowStrength: 0.42 }
 */
export function applyReceiverLightGuide(ctx, guides, options) {
  const { width, height } = ctx.canvas;
  const frame = ctx.getImageData(0, 0, width, height);
  const dst = frame.data;
  const light = guides.lightData.data;
  const shadow = guides.shadowData.data;
  const mask = options.receiverHex
    ? extractReceiverMask(guides.partIdData, options.receiverHex)
    : null;

  const warm = options.warmTint || [255, 244, 224];
  const cool = options.shadowTint || [48, 62, 86];
  const strength = options.shadowStrength ?? 0.42;

  for (let i = 0, p = 0; i < dst.length; i += 4, p++) {
    if (mask && !mask[p]) continue;
    const lum = light[i] / 255;
    const inShadow = shadow[i] > 127 ? 1 : 0;
    const shade = inShadow ? Math.max(0.28, lum * (1 - strength)) : Math.min(1.12, 0.72 + lum * 0.4);
    for (let c = 0; c < 3; c++) {
      const litVal = dst[i + c] * shade * (0.85 + 0.15 * (warm[c] / 255));
      const mixed = inShadow ? litVal * (1 - strength * 0.55) + cool[c] * (strength * 0.55) : litVal;
      dst[i + c] = Math.max(0, Math.min(255, Math.round(mixed)));
    }
  }
  ctx.putImageData(frame, 0, 0);
}
