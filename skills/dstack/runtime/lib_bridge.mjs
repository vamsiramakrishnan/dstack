#!/usr/bin/env node
/**
 * dstack v6.0.0 Offline Deterministic Library Bridge
 * Provides Markdown AST parsing (remark), orthogonal layered layout (ELK.js),
 * perceptual OKLCH/APCA color science (culori + apca-w3), 2D spatial overlap
 * detection (rbush), and exact font bezier outline geometry (opentype.js).
 */
import fs from "node:fs";
import path from "node:path";
import * as culori from "culori";
import { APCAcontrast, sRGBtoY } from "apca-w3";
import ELK from "elkjs/lib/elk.bundled.js";
import opentype from "opentype.js";
import polylabel from "polylabel";
import { contours as d3Contours } from "d3-contour";
import RBush from "rbush";
import { unified } from "unified";
import remarkParse from "remark-parse";
import remarkGfm from "remark-gfm";
import remarkFrontmatter from "remark-frontmatter";

export const LOCAL_FONTS = {
  sans_bold: "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
  sans_regular: "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
  freesans_bold: "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
  serif_bold: "/usr/share/fonts/truetype/freefont/FreeSerifBold.ttf",
  serif_regular: "/usr/share/fonts/truetype/freefont/FreeSerif.ttf",
  mono_bold: "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
  mono_regular: "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
};

const toOklch = culori.converter("oklch");
const toRgb = culori.converter("rgb");

function extractText(node) {
  if (!node) return "";
  if (typeof node.value === "string") return node.value;
  if (Array.isArray(node.children)) {
    return node.children.map(extractText).join("");
  }
  return "";
}

function parseMarkdownFile(filePath) {
  const abs = path.resolve(filePath);
  const src = fs.readFileSync(abs, "utf8");
  const tree = unified()
    .use(remarkParse)
    .use(remarkGfm)
    .use(remarkFrontmatter, ["yaml", "toml"])
    .parse(src);

  const headings = [];
  const tables = [];
  const codeFences = [];
  const listItems = [];
  let frontmatter = null;
  const headingStack = [];

  function walk(node) {
    if (!node) return;
    if (node.type === "yaml" || node.type === "toml") {
      frontmatter = node.value;
    } else if (node.type === "heading") {
      const text = extractText(node).trim();
      const depth = node.depth || 1;
      while (headingStack.length > 0 && headingStack[headingStack.length - 1].depth >= depth) {
        headingStack.pop();
      }
      const hObj = {
        depth,
        text,
        parent: headingStack.length ? headingStack[headingStack.length - 1].text : null,
      };
      headings.push(hObj);
      headingStack.push(hObj);
    } else if (node.type === "table") {
      const rows = (node.children || []).map((row) =>
        (row.children || []).map((cell) => extractText(cell).trim())
      );
      if (rows.length > 0) {
        tables.push({
          section: headingStack.length ? headingStack[headingStack.length - 1].text : null,
          headers: rows[0],
          rows: rows.slice(1),
        });
      }
    } else if (node.type === "code") {
      codeFences.push({
        section: headingStack.length ? headingStack[headingStack.length - 1].text : null,
        lang: node.lang || "",
        value: String(node.value || "").slice(0, 1200),
      });
    } else if (node.type === "listItem") {
      const txt = extractText(node).trim().replace(/\s+/g, " ");
      if (txt) {
        listItems.push({
          section: headingStack.length ? headingStack[headingStack.length - 1].text : null,
          text: txt.slice(0, 320),
        });
      }
    }
    if (Array.isArray(node.children)) {
      for (const ch of node.children) walk(ch);
    }
  }
  walk(tree);

  const ruleMatches = src.match(/\b(?:[ADMT]\d{2}|T[01]-[a-z-]+)\b/g) || [];
  const ruleIds = Array.from(new Set(ruleMatches));

  return {
    file: abs,
    basename: path.basename(abs),
    line_count: src.split("\n").length,
    frontmatter,
    headings,
    tables,
    code_fences: codeFences,
    list_items: listItems,
    rule_ids: ruleIds,
  };
}

function parseRgb255(hexStr) {
  const c = toRgb(hexStr);
  if (!c) throw new Error(`Invalid color: ${hexStr}`);
  const r = Math.round(Math.max(0, Math.min(1, c.r)) * 255);
  const g = Math.round(Math.max(0, Math.min(1, c.g)) * 255);
  const b = Math.round(Math.max(0, Math.min(1, c.b)) * 255);
  return { r, g, b, hex: culori.formatHex(c).toUpperCase() };
}

function cmdApcaCheck(fgHex, bgHex) {
  const fg = parseRgb255(fgHex);
  const bg = parseRgb255(bgHex);
  const lcSigned = Number(
    APCAcontrast(sRGBtoY([fg.r, fg.g, fg.b]), sRGBtoY([bg.r, bg.g, bg.b]))
  );
  const absLc = Math.abs(lcSigned);
  const fgOk = toOklch(fg.hex);
  const bgOk = toOklch(bg.hex);
  return {
    ok: absLc >= 45.0,
    ok_body: absLc >= 60.0,
    ok_display: absLc >= 45.0,
    apca_lc: Number(lcSigned.toFixed(2)),
    apca_abs_lc: Number(absLc.toFixed(2)),
    fg_hex: fg.hex,
    bg_hex: bg.hex,
    fg_oklch: {
      l: Number((fgOk.l || 0).toFixed(4)),
      c: Number((fgOk.c || 0).toFixed(4)),
      h: Number((fgOk.h || 0).toFixed(2)),
    },
    bg_oklch: {
      l: Number((bgOk.l || 0).toFixed(4)),
      c: Number((bgOk.c || 0).toFixed(4)),
      h: Number((bgOk.h || 0).toFixed(2)),
    },
  };
}

function cmdOklchPalette(baseHex, countStr, mode = "analog") {
  const n = Math.max(2, Math.min(12, Number(countStr) || 4));
  const base = toOklch(baseHex);
  if (!base) throw new Error(`Invalid base hex: ${baseHex}`);
  const baseL = Math.max(0.25, Math.min(0.85, base.l ?? 0.58));
  const baseC = Math.max(0.06, Math.min(0.26, base.c ?? 0.16));
  const baseH = base.h ?? 310;

  let hueOffsets = [];
  if (mode === "dyad") {
    for (let i = 0; i < n; i++) {
      hueOffsets.push(i % 2 === 0 ? (i * 8) : 165 + (i - 1) * 8);
    }
  } else if (mode === "fixed-n") {
    const step = 360 / n;
    for (let i = 0; i < n; i++) hueOffsets.push(i * step);
  } else {
    // analog electric wedge (e.g. cobalt -> UV -> pink)
    const spread = 56;
    for (let i = 0; i < n; i++) {
      const frac = n === 1 ? 0 : i / (n - 1) - 0.5;
      hueOffsets.push(frac * spread);
    }
  }

  const swatches = hueOffsets.map((dh, idx) => {
    const h = ((baseH + dh) % 360 + 360) % 360;
    const l = Math.max(0.18, Math.min(0.92, baseL + (idx % 2 === 0 ? 0.04 : -0.05)));
    const c = Math.max(0.04, Math.min(0.28, baseC));
    const rgb = culori.clampChroma({ mode: "oklch", l, c, h }, "oklch");
    const hex = culori.formatHex(rgb).toUpperCase();
    return {
      index: idx,
      hex,
      oklch: { l: Number(l.toFixed(4)), c: Number(c.toFixed(4)), h: Number(h.toFixed(2)) },
    };
  });

  return {
    ok: true,
    command: "oklch-palette",
    mode,
    base_hex: culori.formatHex(base).toUpperCase(),
    count: swatches.length,
    swatches,
  };
}

function cmdRbushOverlap(boxesPath) {
  const raw = JSON.parse(fs.readFileSync(path.resolve(boxesPath), "utf8"));
  const boxes = Array.isArray(raw) ? raw : raw.boxes || [];
  const tree = new RBush();
  const normalized = boxes.map((b, i) => ({
    id: String(b.id ?? b.text ?? `box_${i}`),
    minX: Number(b.minX ?? b.x ?? 0),
    minY: Number(b.minY ?? b.y ?? 0),
    maxX: Number(b.maxX ?? (Number(b.x ?? 0) + Number(b.width ?? b.w ?? 0))),
    maxY: Number(b.maxY ?? (Number(b.y ?? 0) + Number(b.height ?? b.h ?? 0))),
  }));
  tree.load(normalized);

  const seen = new Set();
  const overlaps = [];
  for (const box of normalized) {
    // 1px strict touch allowance via tiny 0.5px inset
    const query = {
      minX: box.minX + 0.5,
      minY: box.minY + 0.5,
      maxX: box.maxX - 0.5,
      maxY: box.maxY - 0.5,
    };
    if (query.maxX <= query.minX || query.maxY <= query.minY) continue;
    const hits = tree.search(query);
    for (const h of hits) {
      if (h.id === box.id) continue;
      const pairKey = [box.id, h.id].sort().join("||");
      if (seen.has(pairKey)) continue;
      seen.add(pairKey);
      const ix = Math.max(0, Math.min(box.maxX, h.maxX) - Math.max(box.minX, h.minX));
      const iy = Math.max(0, Math.min(box.maxY, h.maxY) - Math.max(box.minY, h.minY));
      if (ix > 1.0 && iy > 1.0) {
        overlaps.push({
          a: box.id,
          b: h.id,
          overlap_px: [Number(ix.toFixed(1)), Number(iy.toFixed(1))],
          overlap_area: Number((ix * iy).toFixed(1)),
        });
      }
    }
  }

  return {
    ok: overlaps.length === 0,
    command: "rbush-overlap",
    box_count: normalized.length,
    overlap_count: overlaps.length,
    overlaps,
  };
}

function cmdOpentypeOutline(fontArg, text, fontSizeArg) {
  const fontPath = LOCAL_FONTS[fontArg] || path.resolve(fontArg);
  const font = opentype.loadSync(fontPath);
  const fontSize = Number(fontSizeArg) || 120;
  const p = font.getPath(text, 0, 0, fontSize);
  const bb = p.getBoundingBox();

  // Compute individual glyph bounding boxes along advance positions
  let cursorX = 0;
  const glyphBoxes = [];
  const glyphs = font.stringToGlyphs(text);
  const scale = fontSize / font.unitsPerEm;
  for (let i = 0; i < glyphs.length; i++) {
    const g = glyphs[i];
    if (i > 0) {
      cursorX += font.getKerningValue(glyphs[i - 1], g) * scale;
    }
    const gp = g.getPath(cursorX, 0, fontSize);
    const gbb = gp.getBoundingBox();
    glyphBoxes.push({
      index: i,
      char: text[i],
      x1: Number(gbb.x1.toFixed(2)),
      y1: Number(gbb.y1.toFixed(2)),
      x2: Number(gbb.x2.toFixed(2)),
      y2: Number(gbb.y2.toFixed(2)),
      width: Number((gbb.x2 - gbb.x1).toFixed(2)),
      height: Number((gbb.y2 - gbb.y1).toFixed(2)),
      d: gp.toPathData(2),
    });
    cursorX += (g.advanceWidth || 0) * scale;
  }

  return {
    ok: true,
    command: "opentype-outline",
    font: fontPath,
    text,
    font_size: fontSize,
    path_d: p.toPathData(2),
    bbox: {
      x1: Number(bb.x1.toFixed(2)),
      y1: Number(bb.y1.toFixed(2)),
      x2: Number(bb.x2.toFixed(2)),
      y2: Number(bb.y2.toFixed(2)),
      width: Number((bb.x2 - bb.x1).toFixed(2)),
      height: Number((bb.y2 - bb.y1).toFixed(2)),
    },
    advance_width: Number(cursorX.toFixed(2)),
    glyph_boxes: glyphBoxes,
  };
}

async function cmdElkLayout(graphPath) {
  const graph = JSON.parse(fs.readFileSync(path.resolve(graphPath), "utf8"));
  graph.layoutOptions = {
    "elk.algorithm": "layered",
    "elk.direction": "DOWN",
    "elk.edgeRouting": "ORTHOGONAL",
    "elk.spacing.nodeNode": "36",
    "elk.layered.spacing.nodeNodeBetweenLayers": "54",
    "elk.hierarchyHandling": "INCLUDE_CHILDREN",
    "elk.padding": "[top=42,left=24,bottom=24,right=24]",
    ...(graph.layoutOptions || {}),
  };
  const elk = new ELK();
  const laid = await elk.layout(graph);
  return {
    ok: true,
    command: "elk-layout",
    width: laid.width,
    height: laid.height,
    graph: laid,
  };
}

function cmdContourTerrain(specPath) {
  const spec = JSON.parse(fs.readFileSync(path.resolve(specPath), "utf8"));
  const gw = Number(spec.grid_w || 72);
  const gh = Number(spec.grid_h || 96);
  const targetW = Number(spec.width || 1000);
  const targetH = Number(spec.height || 1000);
  const peaks = spec.peaks || [
    { x: 0.30, y: 0.36, amp: 1.0, sigma: 0.16, role: "canon" },
    { x: 0.72, y: 0.68, amp: -0.95, sigma: 0.18, role: "slop" },
  ];
  const values = new Array(gw * gh);
  let vmin = Infinity, vmax = -Infinity;
  for (let j = 0; j < gh; j++) {
    const ny = j / (gh - 1);
    for (let i = 0; i < gw; i++) {
      const nx = i / (gw - 1);
      let v = 0;
      for (const pk of peaks) {
        const dx = nx - Number(pk.x);
        const dy = ny - Number(pk.y);
        const s2 = 2 * Math.pow(Number(pk.sigma || 0.16), 2);
        v += Number(pk.amp || 1.0) * Math.exp(-(dx * dx + dy * dy) / s2);
      }
      values[j * gw + i] = v;
      if (v < vmin) vmin = v;
      if (v > vmax) vmax = v;
    }
  }
  const levels = Number(spec.levels || 12);
  const thresholds = [];
  for (let k = 1; k < levels; k++) {
    thresholds.push(vmin + ((vmax - vmin) * k) / levels);
  }
  const sx = targetW / gw;
  const sy = targetH / gh;
  const contours = d3Contours().size([gw, gh]).thresholds(thresholds)(values);
  const paths = contours.map((c, idx) => {
    const parts = [];
    for (const poly of c.coordinates) {
      for (const ring of poly) {
        if (!ring.length) continue;
        parts.push(
          ring
            .map(([px, py], pi) => `${pi === 0 ? "M" : "L"}${(px * sx).toFixed(1)},${(py * sy).toFixed(1)}`)
            .join(" ") + " Z"
        );
      }
    }
    return {
      index: idx,
      value: Number(c.value.toFixed(4)),
      polarity: c.value >= 0 ? "canon_ridge" : "slop_basin",
      d: parts.join(" "),
    };
  });
  return {
    ok: true,
    command: "contour-terrain",
    width: targetW,
    height: targetH,
    thresholds: thresholds.map((t) => Number(t.toFixed(3))),
    contours: paths,
  };
}

function cmdPolylabelPocket(specPath) {
  const poly = JSON.parse(fs.readFileSync(path.resolve(specPath), "utf8"));
  const pt = polylabel(poly, 1.0);
  return {
    ok: true,
    command: "polylabel-pocket",
    center: [Number(pt[0].toFixed(2)), Number(pt[1].toFixed(2))],
    inscribed_radius: Number((pt.distance || 0).toFixed(2)),
  };
}

async function main() {
  const args = process.argv.slice(2);
  const cmd = args[0];
  try {
    let res;
    if (cmd === "fonts") {
      res = { ok: true, fonts: LOCAL_FONTS };
    } else if (cmd === "md-ast") {
      const files = args.slice(1);
      if (!files.length) throw new Error("Usage: lib_bridge.mjs md-ast <file1.md> ...");
      res = { ok: true, command: "md-ast", documents: files.map(parseMarkdownFile) };
    } else if (cmd === "elk-layout") {
      if (!args[1]) throw new Error("Usage: lib_bridge.mjs elk-layout <graph.json>");
      res = await cmdElkLayout(args[1]);
    } else if (cmd === "apca-check") {
      if (!args[1] || !args[2]) throw new Error("Usage: lib_bridge.mjs apca-check <fg_hex> <bg_hex>");
      res = cmdApcaCheck(args[1], args[2]);
    } else if (cmd === "oklch-palette") {
      const modeIdx = args.indexOf("--mode");
      const mode = modeIdx >= 0 ? args[modeIdx + 1] : "analog";
      res = cmdOklchPalette(args[1] || "#3A66F0", args[2] || "5", mode);
    } else if (cmd === "rbush-overlap") {
      if (!args[1]) throw new Error("Usage: lib_bridge.mjs rbush-overlap <boxes.json>");
      res = cmdRbushOverlap(args[1]);
    } else if (cmd === "opentype-outline") {
      if (!args[1] || !args[2]) throw new Error("Usage: lib_bridge.mjs opentype-outline <font_path_or_alias> <text> [font_size]");
      res = cmdOpentypeOutline(args[1], args[2], args[3] || "140");
    } else if (cmd === "contour-terrain") {
      if (!args[1]) throw new Error("Usage: lib_bridge.mjs contour-terrain <spec.json>");
      res = cmdContourTerrain(args[1]);
    } else if (cmd === "polylabel-pocket") {
      if (!args[1]) throw new Error("Usage: lib_bridge.mjs polylabel-pocket <polygon.json>");
      res = cmdPolylabelPocket(args[1]);
    } else {
      throw new Error(`Unknown command '${cmd}'. Valid: fonts, md-ast, elk-layout, apca-check, oklch-palette, rbush-overlap, opentype-outline, contour-terrain, polylabel-pocket`);
    }
    process.stdout.write(JSON.stringify(res, null, 2) + "\n");
    process.exit(res.ok === false ? 1 : 0);
  } catch (err) {
    process.stderr.write(JSON.stringify({ ok: false, error: err.message }) + "\n");
    process.exit(2);
  }
}

if (import.meta.url === `file://${process.argv[1]}`) {
  main();
}
