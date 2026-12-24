"""Zero-CDN editorial Director's Workbench UI (Braun × Müller-Brockmann craft, zero dark-SaaS card soup).

Used in both:
1. Live authenticated loopback mode (``dstack_cli.py workbench serve``) — full Update re-render,
   persisted spatial pin snapshots, layer drag/resize, and JSON-Pointer param writes.
2. Zero-server standalone HTML mode (``dstack_cli.py workbench export-html``) — offline review,
   split-wipe version diffing, spatial annotation drafting, and one-click Agent Handoff copy.
"""

from __future__ import annotations

import json
from typing import Any


def render_workbench_html(bootstrap: dict[str, Any], *, live: bool = True) -> str:
    """Render the self-contained single-file Director's Workbench HTML page."""
    boot_json = json.dumps(bootstrap, ensure_ascii=False).replace("</", "<\\/")
    live_flag = "true" if live else "false"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{bootstrap.get("title", "dstack Workbench")} — Director's Workbench</title>
<style>
  :root {{
    --paper: #f4f0e8;
    --paper-alt: #ece6da;
    --ink: #1b1611;
    --ink-muted: #5b5347;
    --rule: #cfc7b8;
    --signal: #c84b31;
    --ok: #1f6f4a;
    --warn: #9a5b13;
    --mono: ui-monospace, "SFMono-Regular", Menlo, Consolas, monospace;
    --sans: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", sans-serif;
  }}
  * {{ box-sizing: border-box; }}
  html, body {{ margin: 0; height: 100%; background: var(--paper); color: var(--ink); font-family: var(--sans); font-size: 13px; }}
  button, input, select, textarea {{ font: inherit; color: inherit; }}
  .shell {{ display: grid; grid-template-rows: 46px 1fr; height: 100vh; }}
  .topbar {{
    display: flex; align-items: center; justify-content: space-between; gap: 12px;
    padding: 0 16px; border-bottom: 1px solid var(--rule); background: var(--paper);
  }}
  .brand {{ display: flex; align-items: baseline; gap: 10px; }}
  .brand h1 {{ margin: 0; font-size: 14px; font-weight: 700; letter-spacing: 0.02em; }}
  .tag {{ font-family: var(--mono); font-size: 12px; color: var(--ink-muted); font-variant-numeric: tabular-nums; }}
  .toolbar {{ display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }}
  .btn {{
    border: 1px solid var(--rule); background: transparent; padding: 6px 10px; min-height: 30px; min-width: 30px;
    cursor: pointer; font-size: 12px; font-weight: 500; transition: background 120ms cubic-bezier(0.23,1,0.32,1);
  }}
  .btn:hover {{ background: var(--paper-alt); }}
  .btn:focus-visible {{ outline: 2px solid var(--signal); outline-offset: 1px; }}
  .btn.active {{ background: var(--ink); color: var(--paper); border-color: var(--ink); }}
  .btn.primary {{ background: var(--signal); color: #fff; border-color: var(--signal); }}
  .btn.primary:hover {{ filter: brightness(0.94); }}
  kbd {{ font-family: var(--mono); font-size: 12px; padding: 1px 4px; border: 1px solid currentColor; opacity: 0.8; }}
  .workspace {{ display: grid; grid-template-columns: 1fr 340px; min-height: 0; }}
  @media (prefers-reduced-motion: reduce) {{
    *, *::before, *::after {{ transition: none !important; animation: none !important; }}
  }}
  .stage-wrap {{
    position: relative; overflow: auto; display: flex; align-items: center; justify-content: center;
    padding: 20px; background: #e8e2d5;
  }}
  .canvas-frame {{
    position: relative; display: inline-block; background: #fff; box-shadow: 0 1px 0 var(--rule), 0 12px 32px rgba(27,22,17,0.10);
    user-select: none; max-width: 100%;
  }}
  .canvas-frame img.base {{ display: block; max-width: 100%; max-height: calc(100vh - 110px); width: auto; height: auto; }}
  .canvas-frame iframe.live-html {{ display: block; border: 0; background: #fff; }}
  .wipe-overlay {{
    position: absolute; inset: 0; overflow: hidden; pointer-events: none;
    border-right: 2px solid var(--signal); display: none;
  }}
  .wipe-overlay img {{ position: absolute; top: 0; left: 0; width: 100%; height: 100%; object-fit: contain; max-width: none; }}
  .overlay-layer {{ position: absolute; inset: 0; pointer-events: none; }}
  .managed-layer {{
    position: absolute; border: 1px dashed transparent; pointer-events: auto; cursor: move;
  }}
  .managed-layer.selected {{ border-color: var(--signal); background: rgba(200,75,49,0.06); }}
  .pin-marker {{
    position: absolute; transform: translate(-50%, -50%); width: 28px; height: 28px; border-radius: 50%;
    background: var(--signal); color: #fff; font-family: var(--mono); font-size: 12px; font-weight: 700;
    display: flex; align-items: center; justify-content: center; border: 2px solid #fff; padding: 0;
    box-shadow: 0 2px 6px rgba(0,0,0,0.28); pointer-events: auto; cursor: pointer;
  }}
  .pin-marker.handled {{ background: var(--ok); opacity: 0.72; }}
  .rect-marker {{
    position: absolute; border: 2px solid var(--signal); background: rgba(200,75,49,0.12);
    pointer-events: auto; cursor: pointer; padding: 0; text-align: left;
  }}
  .rect-marker.handled {{ border-color: var(--ok); background: rgba(31,111,74,0.08); }}
  .rect-tag {{
    position: absolute; top: -18px; left: -2px; background: var(--signal); color: #fff;
    font-family: var(--mono); font-size: 12px; padding: 1px 5px;
  }}
  .rect-marker.handled .rect-tag {{ background: var(--ok); }}
  .draft-rect {{
    position: absolute; border: 2px dashed var(--signal); background: rgba(200,75,49,0.14);
    pointer-events: none; display: none;
  }}
  .sidebar {{
    border-left: 1px solid var(--rule); background: var(--paper); display: flex; flex-direction: column; min-height: 0;
  }}
  .tabs {{ display: flex; border-bottom: 1px solid var(--rule); }}
  .tab {{
    flex: 1; padding: 10px 6px; min-height: 36px; border: 0; border-bottom: 2px solid transparent; background: transparent;
    cursor: pointer; font-size: 12px; font-weight: 600; color: var(--ink-muted);
  }}
  .tab.active {{ color: var(--ink); border-bottom-color: var(--signal); }}
  .tab:focus-visible {{ outline: 2px solid var(--signal); outline-offset: -2px; }}
  .pane {{ flex: 1; overflow: auto; padding: 14px; display: none; }}
  .pane.active {{ display: block; }}
  .field {{ margin-bottom: 12px; padding-bottom: 10px; border-bottom: 1px solid var(--paper-alt); }}
  .field label {{ display: flex; justify-content: space-between; font-size: 12px; font-weight: 600; margin-bottom: 4px; }}
  .field .ptr {{ font-family: var(--mono); font-size: 12px; color: var(--ink-muted); font-weight: 400; }}
  .field input[type="text"], .field input[type="number"], .field select, .field textarea {{
    width: 100%; min-height: 32px; border: 1px solid var(--rule); background: #fff; padding: 6px 8px;
  }}
  .field input[type="color"] {{ min-width: 36px; min-height: 32px; padding: 2px; border: 1px solid var(--rule); background: #fff; }}
  .field input[type="checkbox"] {{ width: 24px; height: 24px; accent-color: var(--signal); }}
  .color-row {{ display: flex; align-items: center; gap: 8px; }}
  .wcag-badge {{ font-family: var(--mono); font-size: 12px; padding: 2px 5px; border: 1px solid var(--rule); font-variant-numeric: tabular-nums; }}
  .wcag-pass {{ color: var(--ok); border-color: var(--ok); }}
  .wcag-fail {{ color: var(--signal); border-color: var(--signal); }}
  .note-item {{ padding: 8px 0; border-bottom: 1px solid var(--rule); }}
  .note-head {{ display: flex; justify-content: space-between; font-family: var(--mono); font-size: 12px; }}
  .note-body {{ margin: 4px 0 0; line-height: 1.45; }}
  .status-bar {{
    padding: 8px 14px; border-top: 1px solid var(--rule); font-family: var(--mono); font-size: 12px;
    color: var(--ink-muted); display: flex; justify-content: space-between; gap: 8px;
  }}
  .wipe-bar {{
    position: fixed; bottom: 16px; left: 20px; background: var(--paper); border: 1px solid var(--rule);
    padding: 6px 10px; display: none; align-items: center; gap: 8px; font-family: var(--mono); font-size: 12px;
  }}
  @media (max-width: 900px) {{
    .shell {{ grid-template-rows: auto 1fr; }}
    .topbar {{ padding: 8px 12px; flex-wrap: wrap; }}
    .workspace {{ grid-template-columns: 1fr; grid-template-rows: 48vh 1fr; }}
    .btn, .tab, select, textarea,
    .field input[type="text"], .field input[type="number"], .field select, .field textarea,
    .field input[type="color"] {{ min-height: 44px; min-width: 44px; }}
    .field input[type="checkbox"] {{ width: 44px; height: 44px; }}
  }}
</style>
</head>
<body>
<div class="shell">
  <header class="topbar">
    <div class="brand">
      <h1 id="wb-title"></h1>
      <span class="tag" id="wb-meta"></span>
    </div>
    <div class="toolbar">
      <button type="button" class="btn active" data-tool="select" title="Select layers">Select</button>
      <button type="button" class="btn" data-tool="point" title="Pin a point note (P)">Pin <kbd>P</kbd></button>
      <button type="button" class="btn" data-tool="rect" title="Draw region note (R)">Box <kbd>R</kbd></button>
      <button type="button" class="btn" id="btn-wipe" title="Split-wipe version compare (W)">Compare <kbd>W</kbd></button>
      <select id="sel-version" aria-label="Active version" class="btn"></select>
      <select id="sel-viewport" aria-label="Viewport preset" class="btn" style="display:none">
        <option value="1440x900">Desktop 1440×900</option>
        <option value="768x1024">Tablet 768×1024</option>
        <option value="390x844">Mobile 390×844</option>
      </select>
      <button type="button" class="btn primary" id="btn-update" title="Re-render & publish new version (U)">Update <kbd>U</kbd></button>
      <button type="button" class="btn" id="btn-handoff" title="Copy structured agent handoff">Copy Handoff</button>
    </div>
  </header>

  <main class="workspace">
    <section class="stage-wrap">
      <div class="canvas-frame" id="canvas-frame">
        <img class="base" id="base-img" alt="Active artwork version">
        <iframe class="live-html" id="live-iframe" title="Interactive stage preview" style="display:none"></iframe>
        <div class="wipe-overlay" id="wipe-overlay"><img id="wipe-img" alt="Comparison version"></div>
        <div class="overlay-layer" id="overlay-layer"></div>
        <div class="draft-rect" id="draft-rect"></div>
      </div>
      <div class="wipe-bar" id="wipe-bar">
        <label for="sel-compare">Compare vs</label>
        <select id="sel-compare" aria-label="Comparison version"></select>
        <input type="range" id="wipe-slider" aria-label="Split-wipe comparison slider" min="0" max="100" value="50">
        <span id="wipe-pct">50%</span>
      </div>
    </section>

    <aside class="sidebar">
      <nav class="tabs" role="tablist">
        <button type="button" class="tab active" role="tab" aria-selected="true" data-pane="params">Params</button>
        <button type="button" class="tab" role="tab" aria-selected="false" data-pane="layers">Layers</button>
        <button type="button" class="tab" role="tab" aria-selected="false" data-pane="notes">Notes (<span id="note-count">0</span>)</button>
      </nav>

      <div class="pane active" id="pane-params"></div>
      <div class="pane" id="pane-layers"></div>
      <div class="pane" id="pane-notes">
        <div id="note-composer" style="display:none; margin-bottom:12px; padding-bottom:10px; border-bottom:1px solid var(--rule);">
          <div class="tag" id="draft-coords"></div>
          <textarea id="draft-text" aria-label="Spatial revision note" rows="3" placeholder="Describe the visible change needed in this region..." style="width:100%; margin:6px 0; border:1px solid var(--rule); padding:6px;"></textarea>
          <div style="display:flex; gap:6px;">
            <button type="button" class="btn primary" id="btn-save-note">Save Pin</button>
            <button type="button" class="btn" id="btn-cancel-note">Cancel</button>
          </div>
        </div>
        <div id="notes-list"></div>
      </div>

      <div class="status-bar">
        <span id="status-msg">Ready</span>
        <span id="rev-tag">rev 0</span>
      </div>
    </aside>
  </main>
</div>

<script>
const LIVE = {live_flag};
let STATE = {boot_json};
let TOKEN = "";
if (location.hash && location.hash.includes("token=")) {{
  const m = location.hash.match(/token=([^&]+)/);
  if (m) {{
    TOKEN = decodeURIComponent(m[1]);
    history.replaceState(null, "", location.pathname + location.search);
  }}
}}

let activeTool = "select";
let activeVersion = STATE.activeVersion || (STATE.versions[STATE.versions.length - 1] || {{}}).id || "v001";
let compareMode = false;
let draftNote = null;
let dragStart = null;
let pendingParams = Object.assign({{}}, STATE.params || {{}});

function setStatus(msg) {{ document.getElementById("status-msg").textContent = msg; }}

async function api(path, method = "GET", body = null) {{
  if (!LIVE) throw new Error("Standalone offline mode: copy handoff JSON for the agent.");
  const headers = {{ "Content-Type": "application/json" }};
  if (TOKEN) headers["X-Workbench-Token"] = TOKEN;
  const res = await fetch(path, {{ method, headers, body: body ? JSON.stringify(body) : null }});
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || ("HTTP " + res.status));
  return data;
}}

function relLum(hex) {{
  const h = (hex || "").replace("#", "");
  if (h.length !== 6) return null;
  const ch = [0, 2, 4].map(i => parseInt(h.slice(i, i + 2), 16) / 255).map(c => c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4));
  return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2];
}}

function contrastRatio(a, b) {{
  const la = relLum(a), lb = relLum(b);
  if (la === null || lb === null) return null;
  return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
}}

function getPointer(obj, ptr) {{
  const parts = ptr.replace(/^\\//, "").split("/").filter(Boolean);
  let cur = obj;
  for (const p of parts) {{ if (cur == null) return undefined; cur = cur[p]; }}
  return cur;
}}

function setPointer(obj, ptr, val) {{
  const parts = ptr.replace(/^\\//, "").split("/").filter(Boolean);
  let cur = obj;
  for (let i = 0; i < parts.length - 1; i++) {{
    if (typeof cur[parts[i]] !== "object" || cur[parts[i]] === null) cur[parts[i]] = {{}};
    cur = cur[parts[i]];
  }}
  cur[parts[parts.length - 1]] = val;
}}

function versionObj(vid) {{ return (STATE.versions || []).find(v => v.id === vid) || (STATE.versions || [])[0]; }}

function renderAll() {{
  document.getElementById("wb-title").textContent = STATE.title || STATE.id;
  document.getElementById("wb-meta").textContent =
    `${{STATE.canvas.width}}×${{STATE.canvas.height}} · ${{STATE.kind}} · ${{activeVersion}}`;
  document.getElementById("rev-tag").textContent = `rev ${{STATE.edits.revision || 0}}`;

  const selVer = document.getElementById("sel-version");
  const selCmp = document.getElementById("sel-compare");
  selVer.innerHTML = "";
  selCmp.innerHTML = "";
  for (const v of STATE.versions || []) {{
    const o1 = new Option(v.id, v.id, false, v.id === activeVersion);
    const o2 = new Option(v.id, v.id);
    selVer.add(o1);
    selCmp.add(o2);
  }}
  if ((STATE.versions || []).length > 1) selCmp.selectedIndex = 0;

  const baseImg = document.getElementById("base-img");
  const iframe = document.getElementById("live-iframe");
  const selVp = document.getElementById("sel-viewport");
  const v = versionObj(activeVersion);

  if (STATE.kind === "html" && v && v.htmlUrl) {{
    baseImg.style.display = "none";
    iframe.style.display = "block";
    selVp.style.display = "inline-block";
    const [vw, vh] = selVp.value.split("x").map(Number);
    iframe.style.width = vw + "px";
    iframe.style.height = vh + "px";
    if (iframe.src !== v.htmlUrl) iframe.src = v.htmlUrl;
  }} else if (v) {{
    iframe.style.display = "none";
    selVp.style.display = "none";
    baseImg.style.display = "block";
    baseImg.src = v.imageUrl;
  }}

  renderParams();
  renderLayers();
  renderNotes();
  renderOverlays();
  updateWipe();
}}

function renderParams() {{
  const root = document.getElementById("pane-params");
  const bindings = STATE.bindings || [];
  if (!bindings.length) {{
    root.innerHTML = `<p class="tag">No typed JSON-Pointer bindings registered. Edit source or add bindings in workbench.json.</p>`;
    return;
  }}
  const groundBinding = bindings.find(b => b.type === "color" && /bg|paper|ground|canvas/i.test(b.id));
  const groundHex = groundBinding ? getPointer(pendingParams, groundBinding.pointer) : "#f4f0e8";
  root.innerHTML = "";
  for (const b of bindings) {{
    const val = getPointer(pendingParams, b.pointer);
    const wrap = document.createElement("div");
    wrap.className = "field";
    const lbl = document.createElement("label");
    const fid = "param-" + b.id;
    lbl.setAttribute("for", fid);
    lbl.innerHTML = `<span>${{b.label || b.id}}</span><span class="ptr">${{b.pointer}}</span>`;
    wrap.appendChild(lbl);

    if (b.type === "color") {{
      const row = document.createElement("div");
      row.className = "color-row";
      const picker = document.createElement("input");
      picker.type = "color";
      picker.setAttribute("aria-label", (b.label || b.id) + " color swatch");
      picker.value = typeof val === "string" && /^#[0-9a-fA-F]{{6}}$/.test(val) ? val : "#1b1611";
      const txt = document.createElement("input");
      txt.type = "text"; txt.id = fid; txt.setAttribute("aria-label", (b.label || b.id) + " hex value"); txt.value = val || "#1b1611";
      const badge = document.createElement("span");
      const updateBadge = (hx) => {{
        const cr = contrastRatio(hx, groundHex);
        if (!cr || b === groundBinding) {{ badge.textContent = "BG"; badge.className = "wcag-badge"; return; }}
        badge.textContent = cr.toFixed(1) + ":1";
        badge.className = "wcag-badge " + (cr >= 4.5 ? "wcag-pass" : "wcag-fail");
      }};
      updateBadge(txt.value);
      const sync = (hx) => {{ txt.value = hx; if (/^#[0-9a-fA-F]{{6}}$/.test(hx)) picker.value = hx; setPointer(pendingParams, b.pointer, hx); updateBadge(hx); }};
      picker.addEventListener("input", () => sync(picker.value));
      txt.addEventListener("change", () => sync(txt.value.trim()));
      row.append(picker, txt, badge);
      wrap.appendChild(row);
    }} else if (b.type === "number") {{
      const inp = document.createElement("input");
      inp.type = "number"; inp.id = fid; inp.setAttribute("aria-label", b.label || b.id);
      if (b.min !== undefined) inp.min = b.min;
      if (b.max !== undefined) inp.max = b.max;
      if (b.step !== undefined) inp.step = b.step;
      inp.value = val ?? 0;
      inp.addEventListener("change", () => setPointer(pendingParams, b.pointer, Number(inp.value)));
      wrap.appendChild(inp);
    }} else if (b.type === "boolean") {{
      const inp = document.createElement("input");
      inp.type = "checkbox"; inp.id = fid; inp.setAttribute("aria-label", b.label || b.id); inp.checked = Boolean(val);
      inp.addEventListener("change", () => setPointer(pendingParams, b.pointer, inp.checked));
      wrap.appendChild(inp);
    }} else if (b.type === "enum" && Array.isArray(b.choices)) {{
      const sel = document.createElement("select");
      sel.id = fid; sel.setAttribute("aria-label", b.label || b.id);
      for (const ch of b.choices) sel.add(new Option(String(ch), String(ch), false, ch === val));
      sel.addEventListener("change", () => setPointer(pendingParams, b.pointer, sel.value));
      wrap.appendChild(sel);
    }} else {{
      const inp = document.createElement("input");
      inp.type = "text"; inp.id = fid; inp.setAttribute("aria-label", b.label || b.id); inp.value = val ?? "";
      inp.addEventListener("change", () => setPointer(pendingParams, b.pointer, inp.value));
      wrap.appendChild(inp);
    }}
    root.appendChild(wrap);
  }}
}}

function renderLayers() {{
  const root = document.getElementById("pane-layers");
  root.innerHTML = "";
  const layers = (STATE.edits && STATE.edits.layers) || [];
  for (const layer of layers) {{
    const box = document.createElement("div");
    box.className = "field";
    box.innerHTML = `<label><span>${{layer.id}} (${{layer.kind}})</span><span class="ptr">${{layer.locked ? "locked" : "editable"}}</span></label>`;
    if (!layer.locked && layer.kind === "text") {{
      const t = document.createElement("input");
      t.type = "text"; t.setAttribute("aria-label", layer.id + " layer text"); t.value = layer.text || "";
      t.addEventListener("change", () => {{ layer.text = t.value; renderOverlays(); }});
      box.appendChild(t);
    }}
    if (!layer.locked) {{
      const pos = document.createElement("div");
      pos.className = "tag";
      pos.textContent = `x=${{layer.x || 0}} y=${{layer.y || 0}} w=${{layer.width || "auto"}} h=${{layer.height || "auto"}}`;
      box.appendChild(pos);
    }}
    root.appendChild(box);
  }}
}}

function renderNotes() {{
  const notes = STATE.notes || [];
  const pending = notes.filter(n => n.status !== "handled");
  document.getElementById("note-count").textContent = String(pending.length);
  const root = document.getElementById("notes-list");
  root.innerHTML = "";
  if (!notes.length) {{
    root.innerHTML = `<p class="tag">Select Pin (P) or Box (R) and click/drag on the canvas to anchor revision notes.</p>`;
    return;
  }}
  for (const n of notes) {{
    const div = document.createElement("div");
    div.className = "note-item";
    const coords = n.kind === "rect"
      ? `(${{(n.x*100).toFixed(1)}}%, ${{(n.y*100).toFixed(1)}}% · ${{(n.w*100).toFixed(1)}}×${{(n.h*100).toFixed(1)}}%)`
      : `(${{(n.x*100).toFixed(1)}}%, ${{(n.y*100).toFixed(1)}}%)`;
    div.innerHTML = `
      <div class="note-head">
        <strong>${{n.id}} · ${{n.version}} · ${{n.status}}</strong>
        <span>${{coords}}</span>
      </div>
      <p class="note-body">${{n.note}}</p>`;
    root.appendChild(div);
  }}
}}

function renderOverlays() {{
  const layer = document.getElementById("overlay-layer");
  layer.innerHTML = "";
  for (const l of (STATE.edits && STATE.edits.layers) || []) {{
    if (l.kind === "text" && l.visible !== false) {{
      const el = document.createElement("div");
      el.className = "managed-layer";
      el.style.left = ((l.x || 0) / STATE.canvas.width * 100) + "%";
      el.style.top = ((l.y || 0) / STATE.canvas.height * 100) + "%";
      el.style.fontSize = (l.fontSize || 24) + "px";
      el.style.color = l.color || "#1b1611";
      el.textContent = l.text || "";
      layer.appendChild(el);
    }}
  }}
  for (const n of STATE.notes || []) {{
    if (n.kind === "rect") {{
      const r = document.createElement("button");
      r.type = "button";
      r.className = "rect-marker" + (n.status === "handled" ? " handled" : "");
      r.style.left = (n.x * 100) + "%"; r.style.top = (n.y * 100) + "%";
      r.style.width = (n.w * 100) + "%"; r.style.height = (n.h * 100) + "%";
      r.innerHTML = `<span class="rect-tag">${{n.id}}</span>`;
      r.setAttribute("aria-label", `${{n.id}}: ${{n.note}}`);
      r.title = n.note;
      layer.appendChild(r);
    }} else {{
      const p = document.createElement("button");
      p.type = "button";
      p.className = "pin-marker" + (n.status === "handled" ? " handled" : "");
      p.style.left = (n.x * 100) + "%"; p.style.top = (n.y * 100) + "%";
      p.textContent = n.id.replace(/^N/, "");
      p.setAttribute("aria-label", `${{n.id}}: ${{n.note}}`);
      p.title = n.note;
      layer.appendChild(p);
    }}
  }}
}}

function updateWipe() {{
  const bar = document.getElementById("wipe-bar");
  const ov = document.getElementById("wipe-overlay");
  const img = document.getElementById("wipe-img");
  bar.style.display = compareMode ? "flex" : "none";
  ov.style.display = compareMode ? "block" : "none";
  if (!compareMode) return;
  const cmpVer = versionObj(document.getElementById("sel-compare").value);
  if (cmpVer) img.src = cmpVer.imageUrl;
  const pct = document.getElementById("wipe-slider").value;
  ov.style.width = pct + "%";
  document.getElementById("wipe-pct").textContent = pct + "%";
}}

function normCoords(ev) {{
  const rect = document.getElementById("canvas-frame").getBoundingClientRect();
  return [
    Math.max(0, Math.min(1, (ev.clientX - rect.left) / rect.width)),
    Math.max(0, Math.min(1, (ev.clientY - rect.top) / rect.height)),
  ];
}}

const frame = document.getElementById("canvas-frame");
const draftRectEl = document.getElementById("draft-rect");
frame.addEventListener("pointerdown", (ev) => {{
  if (activeTool === "select") return;
  const [x, y] = normCoords(ev);
  if (activeTool === "point") {{
    draftNote = {{ kind: "point", x: Number(x.toFixed(4)), y: Number(y.toFixed(4)), version: activeVersion }};
    openComposer();
  }} else if (activeTool === "rect") {{
    dragStart = [x, y];
    draftRectEl.style.display = "block";
    draftRectEl.style.left = (x * 100) + "%"; draftRectEl.style.top = (y * 100) + "%";
    draftRectEl.style.width = "0%"; draftRectEl.style.height = "0%";
  }}
}});
frame.addEventListener("pointermove", (ev) => {{
  if (!dragStart) return;
  const [x, y] = normCoords(ev);
  const x0 = Math.min(dragStart[0], x), y0 = Math.min(dragStart[1], y);
  draftRectEl.style.left = (x0 * 100) + "%"; draftRectEl.style.top = (y0 * 100) + "%";
  draftRectEl.style.width = (Math.abs(x - dragStart[0]) * 100) + "%";
  draftRectEl.style.height = (Math.abs(y - dragStart[1]) * 100) + "%";
}});
frame.addEventListener("pointerup", (ev) => {{
  if (!dragStart) return;
  const [x, y] = normCoords(ev);
  const x0 = Math.min(dragStart[0], x), y0 = Math.min(dragStart[1], y);
  const w = Math.abs(x - dragStart[0]), h = Math.abs(y - dragStart[1]);
  dragStart = null;
  draftRectEl.style.display = "none";
  if (w < 0.01 || h < 0.01) return;
  draftNote = {{
    kind: "rect", x: Number(x0.toFixed(4)), y: Number(y0.toFixed(4)),
    w: Number(w.toFixed(4)), h: Number(h.toFixed(4)), version: activeVersion,
  }};
  openComposer();
}});

function openComposer() {{
  document.querySelector('[data-pane="notes"]').click();
  document.getElementById("note-composer").style.display = "block";
  document.getElementById("draft-coords").textContent = JSON.stringify(draftNote);
  document.getElementById("draft-text").focus();
}}

document.getElementById("btn-cancel-note").addEventListener("click", () => {{
  draftNote = null;
  document.getElementById("note-composer").style.display = "none";
}});

document.getElementById("btn-save-note").addEventListener("click", async () => {{
  const text = document.getElementById("draft-text").value.trim();
  if (!draftNote || !text) return;
  const payload = Object.assign({{}}, draftNote, {{ note: text, viewport: document.getElementById("sel-viewport").value }});
  if (LIVE) {{
    try {{
      setStatus("Saving spatial pin + snapshot...");
      const res = await api("/api/notes", "POST", payload);
      STATE.notes = res.notes;
      setStatus("Saved " + res.note.id);
    }} catch (err) {{ setStatus("Error: " + err.message); return; }}
  }} else {{
    payload.id = "N" + String((STATE.notes || []).length + 1).padStart(2, "0");
    payload.status = "pending";
    STATE.notes = [...(STATE.notes || []), payload];
    setStatus("Saved locally (copy handoff to send to agent)");
  }}
  draftNote = null;
  document.getElementById("draft-text").value = "";
  document.getElementById("note-composer").style.display = "none";
  renderNotes();
  renderOverlays();
}});

document.getElementById("btn-update").addEventListener("click", async () => {{
  if (!LIVE) {{ setStatus("Offline mode: copy handoff JSON for agent re-render."); return; }}
  try {{
    setStatus("Updating & rendering immutable version...");
    const res = await api("/api/update", "POST", {{
      params: pendingParams,
      edits: STATE.edits,
      expectedRevision: STATE.edits.revision || 0,
    }});
    STATE = res.state;
    activeVersion = res.version.id;
    pendingParams = Object.assign({{}}, STATE.params || {{}});
    renderAll();
    setStatus("Published " + res.version.id);
  }} catch (err) {{ setStatus("Update failed: " + err.message); }}
}});

document.getElementById("btn-handoff").addEventListener("click", async () => {{
  const pending = (STATE.notes || []).filter(n => n.status !== "handled");
  const handoff = {{
    schema: "dstack.workbench-handoff/v1",
    artworkId: STATE.id,
    activeVersion,
    pendingNotes: pending,
    params: pendingParams,
    nextCommand: `python3 skills/dstack/scripts/dstack_cli.py workbench feedback ${{STATE.rootHint || "."}} --pending`,
  }};
  const txt = JSON.stringify(handoff, null, 2);
  try {{ await navigator.clipboard.writeText(txt); setStatus("Copied structured handoff JSON."); }}
  catch (_) {{ window.prompt("Copy handoff JSON:", txt); }}
}});

document.querySelectorAll("[data-tool]").forEach(btn => btn.addEventListener("click", () => {{
  activeTool = btn.dataset.tool;
  document.querySelectorAll("[data-tool]").forEach(b => b.classList.toggle("active", b === btn));
}}));
document.querySelectorAll("[data-pane]").forEach(tab => tab.addEventListener("click", () => {{
  document.querySelectorAll("[data-pane]").forEach(t => t.classList.toggle("active", t === tab));
  document.querySelectorAll(".pane").forEach(p => p.classList.toggle("active", p.id === "pane-" + tab.dataset.pane));
}}));
document.getElementById("sel-version").addEventListener("change", (e) => {{ activeVersion = e.target.value; renderAll(); }});
document.getElementById("sel-viewport").addEventListener("change", renderAll);
document.getElementById("sel-compare").addEventListener("change", updateWipe);
document.getElementById("wipe-slider").addEventListener("input", updateWipe);
document.getElementById("btn-wipe").addEventListener("click", () => {{
  compareMode = !compareMode;
  document.getElementById("btn-wipe").classList.toggle("active", compareMode);
  updateWipe();
}});
window.addEventListener("keydown", (e) => {{
  if (["INPUT", "TEXTAREA", "SELECT"].includes((document.activeElement || {{}}).tagName)) return;
  if (e.key === "p" || e.key === "P") document.querySelector('[data-tool="point"]').click();
  if (e.key === "r" || e.key === "R") document.querySelector('[data-tool="rect"]').click();
  if (e.key === "w" || e.key === "W") document.getElementById("btn-wipe").click();
  if (e.key === "u" || e.key === "U") document.getElementById("btn-update").click();
}});

renderAll();
</script>
</body>
</html>
"""
