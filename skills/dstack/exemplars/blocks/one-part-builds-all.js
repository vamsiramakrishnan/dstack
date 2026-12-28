/**
 * dstack Atomic Block: one small part builds the drawings, amounts and large words of a piece
 *
 * Draw something as you always would, with plain fills on a canvas. It is read as a grid, and a part is set at each
 * place of the grid. The part comes from the story: a stitch, a brick, a seed, a letter, a key of a keyboard, a dot. A dark
 * place gets a large part and a light place a small one, or every part keeps its size and only the ink changes.
 *
 * Use it when: the parts are the subject, or an amount has to be counted, and one thing has to hold a long piece together.
 * Wrong when: the thing has to be seen in its own surface, as food, skin and cloth do, when the part means nothing here,
 * or when every fact gets its pile of parts: 30 of them say nothing about 30 degrees. Never draw an amount that nobody gave.
 *
 *   const dog = readDrawing((ctx, w, h) => { ctx.fillStyle = "#111"; ctx.fill(new Path2D(outline)); }, 60, 40);
 *   setParts(ctx, dog, { pitch: 12, part: PARTS.dot });
 *   setParts(ctx, readWord("Open", "700 80px Georgia", 24), { pitch: 9, part: PARTS.cross, ink: "#b3261e" });
 *   setParts(ctx, countOut(39, 10), { pitch: 14 });   // 39 parts, and nothing that sums them up
 *
 * It reads only what it has drawn itself, so it also works in a file that is opened from a disk.
 */

/** Parts are drawn around 0,0 and `room` is how wide they may be. Write your own. */
export const PARTS = {
  dot: (ctx, room) => { ctx.beginPath(); ctx.arc(0, 0, room / 2, 0, 7); ctx.fill(); },
  square: (ctx, room) => ctx.fillRect(-room / 2, -room / 2, room, room),
  cross: (ctx, room) => {
    const r = room / 2, thick = room * 0.28;
    for (const turn of [Math.PI / 4, -Math.PI / 4]) { ctx.save(); ctx.rotate(turn); ctx.fillRect(-r, -thick / 2, 2 * r, thick); ctx.restore(); }
  },
  letter: (sign, face = "monospace") => (ctx, room) => {
    ctx.font = `${room * 1.25}px ${face}`; ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText(sign, 0, 0);
  },
};

/** Reads `draw(ctx, width, height)` as places on a grid: { col, row, dark (0 to 1), color }. Empty places are left out. */
export function readDrawing(draw, cols, rows, { detail = 6, least = 0.2 } = {}) {
  const sheet = document.createElement("canvas");
  sheet.width = cols * detail; sheet.height = rows * detail;
  const ctx = sheet.getContext("2d", { willReadFrequently: true });
  draw(ctx, sheet.width, sheet.height);
  const { data } = ctx.getImageData(0, 0, sheet.width, sheet.height), places = [];
  for (let row = 0; row < rows; row++) for (let col = 0; col < cols; col++) {
    let r = 0, g = 0, b = 0, a = 0;
    for (let y = 0; y < detail; y++) for (let x = 0; x < detail; x++) {
      const i = ((row * detail + y) * sheet.width + col * detail + x) * 4, alpha = data[i + 3];
      r += data[i] * alpha; g += data[i + 1] * alpha; b += data[i + 2] * alpha; a += alpha;
    }
    const cover = a / (255 * detail * detail);
    if (cover < least) continue;
    r /= a; g /= a; b /= a;
    const dark = 1 - (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255;
    places.push({ col, row, cover, dark, color: `rgb(${Math.round(r)} ${Math.round(g)} ${Math.round(b)})` });
  }
  return Object.assign(places, { cols, rows });
}

/** A word, `rows` parts high. Wait for document.fonts.ready first. Say the word in the HTML too, for screen readers. */
export function readWord(word, font, rows) {
  const ruler = document.createElement("canvas").getContext("2d"), detail = 6;
  ruler.font = font;
  const box = ruler.measureText(word), up = box.actualBoundingBoxAscent, high = up + box.actualBoundingBoxDescent;
  const left = box.actualBoundingBoxLeft, wide = left + box.actualBoundingBoxRight, scale = (rows * detail) / high;
  return readDrawing((ctx) => {
    ctx.scale(scale, scale); ctx.font = font; ctx.fillStyle = "#000"; ctx.fillText(word, left, up);
  }, Math.max(1, Math.ceil((wide * scale) / detail)), rows, { detail, least: 0.4 });
}

/** Exactly `amount` places in rows of `across`. Every part stands for one. */
export function countOut(amount, across) {
  const places = Array.from({ length: amount }, (_, i) => ({ col: i % across, row: Math.floor(i / across), cover: 1, dark: 1 }));
  return Object.assign(places, { cols: Math.min(amount, across), rows: Math.ceil(amount / across) });
}

/**
 * Sets one part at each place. `size(place)` from 0 to 1 says how much of its room a part fills, `ink` is a color or
 * `(place) => color`. `shown` from 0 to 1 lets them arrive in the order of `first(place)`: for people who ask for less
 * motion, call it once with 1.
 */
export function setParts(ctx, places, { pitch = 10, part = PARTS.dot, size = () => 0.86, ink, left = 0, top = 0, shown = 1, first } = {}) {
  const order = first && shown < 1 ? [...places].sort((a, b) => first(a) - first(b)) : places;
  for (const place of order.slice(0, Math.round(order.length * shown))) {
    ctx.save();
    ctx.translate(left + (place.col + 0.5) * pitch, top + (place.row + 0.5) * pitch);
    ctx.fillStyle = (typeof ink === "function" ? ink(place) : ink) || place.color || "#111";
    part(ctx, size(place) * pitch, place);
    ctx.restore();
  }
}

/** A canvas that is sharp on every screen. Returns its context, in CSS pixels. */
export function sharp(canvas, width, height) {
  const more = Math.min(3, window.devicePixelRatio || 1);
  canvas.width = Math.round(width * more); canvas.height = Math.round(height * more);
  canvas.style.width = `${width}px`; canvas.style.height = `${height}px`;
  const ctx = canvas.getContext("2d");
  ctx.scale(more, more);
  return ctx;
}
