"""comp-sheet: a self-contained HTML board for comparing candidate plates."""

from __future__ import annotations

import base64
import html
import io
import random
import uuid
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from PIL import Image

from .audit import pixel_audit
from .blind import BLIND_SLOTS, CANDIDATE_CODES, _build_blind_answer_key, fresh_seed, write_answer_key
from .common import _to_rgb


def _encode_plate_b64(img_path: Path, max_edge: int = 960) -> tuple[str, int, int]:
    with Image.open(img_path) as im:
        rgb = _to_rgb(im)
        nat_w, nat_h = rgb.size
        if max(nat_w, nat_h) > max_edge:
            rgb.thumbnail((max_edge, max_edge), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        rgb.info.clear()  # a JPEG comment copied from the source can name the candidate
        rgb.save(buf, format="JPEG", quality=88, subsampling=0)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return f"data:image/jpeg;base64,{b64}", nat_w, nat_h


def _classify_divergence_badge(title: str) -> tuple[str, str] | None:
    low = title.lower()
    if "wildcard" in low or "uncharted" in low:
        return ("WILDCARD", "badge-wildcard")
    if "hybrid" in low or "cross" in low:
        return ("CROSS-HYBRID", "badge-hybrid")
    if "proven" in low or "baseline" in low:
        return ("PROVEN", "badge-proven")
    return None


def comp_sheet(
    images: Sequence[str | Path],
    out_html: str | Path,
    *,
    titles: Sequence[str] | None = None,
    notes: Sequence[str] | None = None,
    blind: bool = False,
    seed: int | None = None,
    key_out: str | Path | None = None,
    title: str = "Comp-Sheet Arena",
    max_edge: int = 960,
    project_snapshot: str | None = None,
) -> dict[str, Any]:
    """Generate a self-contained, zero-CDN <agent-embed>-ready interactive Comp-Sheet Arena."""
    img_paths = [Path(p) for p in images]
    n = len(img_paths)
    if n < 2:
        raise ValueError(f"comp-sheet requires at least 2 images, got {n}")
    if blind and n > len(BLIND_SLOTS):
        raise ValueError(f"Blind comp-sheet supports up to {len(BLIND_SLOTS)} images, got {n}")

    for idx, p in enumerate(img_paths):
        if not p.is_file():
            raise FileNotFoundError(f"Image {idx + 1} not found: {p}")

    if titles is not None and len(titles) != n:
        raise ValueError(f"Number of titles ({len(titles)}) must match number of images ({n})")
    if notes is not None and len(notes) != n:
        raise ValueError(f"Number of notes ({len(notes)}) must match number of images ({n})")

    out_path = Path(out_html)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    # Prepare items (shuffle and strip all source metadata when blind=True)
    raw_items: list[dict[str, Any]] = []
    for idx, p in enumerate(img_paths):
        lbl = titles[idx].strip() if titles is not None else p.stem
        note = notes[idx].strip() if notes is not None else ""
        raw_items.append(
            {
                "orig_idx": idx,
                "code": CANDIDATE_CODES[idx] if idx < len(CANDIDATE_CODES) else f"C{idx + 1}",
                "path": p,
                "label": lbl,
                "note": note,
            }
        )

    review_id = uuid.uuid4().hex
    key_path_str: str | None = None
    unused: list[str] = []
    if blind:
        seed = fresh_seed(seed)
        rng = random.Random(seed)
        rng.shuffle(raw_items)
        key_data = _build_blind_answer_key(
            [(it["orig_idx"], it["code"], it["label"]) for it in raw_items],
            seed=seed,
            label_a=titles[0].strip() if (n == 2 and titles is not None) else (img_paths[0].stem if n == 2 else None),
            label_b=titles[1].strip() if (n == 2 and titles is not None) else (img_paths[1].stem if n == 2 else None),
        )
        key_data["review_id"] = review_id
        if project_snapshot:
            key_data["project_snapshot"] = project_snapshot
        key_data["blind_html"] = str(out_path)
        if notes is not None:
            key_data["notes"] = {BLIND_SLOTS[i]: it["note"] for i, it in enumerate(raw_items)}
            unused.append("The notes are not shown on a blind sheet. They are kept in the answer key.")
        key_path_str = str(write_answer_key(key_data, out_path, key_out))
    else:
        if seed is not None:
            unused.append("The seed was not used, because the sheet is not blind.")
        if key_out is not None:
            unused.append(f"No answer key was written to {key_out}, because the sheet is not blind.")

    cards_html: list[str] = []
    slot_ids: list[str] = []

    for idx, item in enumerate(raw_items):
        data_uri, nat_w, nat_h = _encode_plate_b64(item["path"], max_edge=max_edge)
        if blind:
            slot = BLIND_SLOTS[idx]
            slot_ids.append(slot)
            card_title = f"CANDIDATE {slot}"
            badge_html = '<span class="pill pill-blind">SEALED</span>'
            meta_html = ""
            note_html = ""
        else:
            slot = item["label"]
            slot_ids.append(slot)
            card_title = item["label"]
            badge_info = _classify_divergence_badge(card_title)
            if badge_info is not None:
                badge_html = f'<span class="pill {badge_info[1]}">{html.escape(badge_info[0])}</span>'
            else:
                badge_html = f'<span class="pill pill-neutral">#{idx + 1}</span>'

            audit = pixel_audit(item["path"])
            swatches = "".join(
                f'<span class="swatch" style="background:{html.escape(c["hex"])}" '
                f'title="{html.escape(c["hex"])} ({round(c["share"] * 100, 1)}%)"></span>'
                for c in audit["dominant_palette"]
            )
            pol = audit["recommended_polarity"].upper()
            meta_html = (
                '<div class="metrics-strip">'
                f'<div class="metric"><span class="m-k">LUMA</span><span class="m-v">{audit["mean_luma"]} ({pol})</span></div>'
                f'<div class="metric"><span class="m-k">CALM</span><span class="m-v">{round(audit["calm_ground_ratio"] * 100, 1)}%</span></div>'
                f'<div class="metric"><span class="m-k">FG &Delta;E</span><span class="m-v">{audit["figure_ground_delta_e"]}</span></div>'
                f'<div class="metric"><span class="m-k">ACCENT</span><span class="m-v">{round(audit["accent_share"] * 100, 1)}%</span></div>'
                f'<div class="metric"><span class="m-k">SIZE</span><span class="m-v">{nat_w}&times;{nat_h}</span></div>'
                f'<div class="swatches">{swatches}</div>'
                "</div>"
            )
            note_html = f'<p class="card-note">{html.escape(item["note"])}</p>' if item["note"] else ""

        cards_html.append(
            f'<article class="plate-card" data-slot="{html.escape(slot)}">'
            f'  <header class="card-head">'
            f'    <h2 class="card-title">{html.escape(card_title)}</h2>'
            f"    {badge_html}"
            f"  </header>"
            f'  <div class="plate-stage" data-plate-idx="{idx}">'
            f'    <img class="plate-img" src="{data_uri}" alt="{html.escape(card_title)}" draggable="false" />'
            f'    <div class="reference-box" aria-hidden="true" hidden></div>'
            f'    <div class="loupe" aria-hidden="true"></div>'
            f"  </div>"
            f"  {meta_html}"
            f"  {note_html}"
            f"</article>"
        )

    page_title = "Sealed Blind Comp-Sheet Arena" if blind else title
    mode_tag = "BLIND SEALED MODE" if blind else "STUDIO AUDIT MODE"

    pref_options = (
        "".join(
            f'<option value="{html.escape(s)}">{html.escape(f"CANDIDATE {s}" if blind else s)}</option>'
            for s in slot_ids
        )
        + '<option value="tie">Tie</option>'
    )

    graft_options = '<option value="">— none —</option>' + "".join(
        f'<option value="{html.escape(s)}">{html.escape(f"CANDIDATE {s}" if blind else s)}</option>' for s in slot_ids
    )

    badge_styles = (
        """
    .pill-blind { background: #1E242B; color: #F4F1EA; border: 1px solid #3C4652; }
        """
        if blind
        else """
    .badge-proven { background: #E3EBE6; color: #1E4631; border: 1px solid #B9D0C2; }
    .badge-hybrid { background: #F7EAD9; color: #7C3F0D; border: 1px solid #E5C299; }
    .badge-wildcard { background: #E2E9FA; color: #1D3E8A; border: 1px solid #B5C8F5; }
    .pill-neutral { background: #ECEAE3; color: #4A4741; border: 1px solid #D5D2C8; }
        """
    )

    region_script = (Path(__file__).resolve().parents[2] / "runtime" / "pinup_regions.js").read_text(encoding="utf-8")
    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{html.escape(page_title)}</title>
  <style>
    :root {{
      --bg: #F4F2EC;
      --surface: #FAF9F5;
      --ink: #1A1917;
      --muted: #66635B;
      --border: #DDDAD0;
      --accent: #C84B31;
      --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      --sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background: var(--bg);
      color: var(--ink);
      font-family: var(--sans);
      line-height: 1.45;
      -webkit-font-smoothing: antialiased;
    }}
    .topbar {{
      position: sticky;
      top: 0;
      z-index: 20;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px 16px;
      padding: 12px 18px;
      background: rgba(250, 249, 245, 0.94);
      backdrop-filter: blur(8px);
      border-bottom: 1px solid var(--border);
    }}
    .brand {{
      display: flex;
      align-items: center;
      gap: 10px;
    }}
    .brand h1 {{
      margin: 0;
      font-size: 15px;
      font-weight: 700;
      letter-spacing: -0.01em;
    }}
    .mode-chip {{
      font-family: var(--mono);
      font-size: 10px;
      font-weight: 700;
      letter-spacing: 0.08em;
      padding: 3px 7px;
      border-radius: 4px;
      background: #1A1917;
      color: #F4F2EC;
    }}
    .controls {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
    }}
    .btn {{
      appearance: none;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--ink);
      font-family: var(--mono);
      font-size: 11px;
      font-weight: 600;
      padding: 6px 10px;
      border-radius: 6px;
      cursor: pointer;
      transition: background 120ms ease, border-color 120ms ease, color 120ms ease;
    }}
    .btn:hover {{ border-color: #9E9A8F; }}
    .btn.active {{
      background: #1A1917;
      color: #FAF9F5;
      border-color: #1A1917;
    }}
    .btn-primary {{
      background: var(--accent);
      color: #FFFFFF;
      border-color: var(--accent);
    }}
    .btn-primary:hover {{ background: #A93B24; border-color: #A93B24; }}
    .arena {{
      max-width: 1680px;
      margin: 0 auto;
      padding: 18px;
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
      gap: 16px;
    }}
    .arena.cols-1 {{ grid-template-columns: 1fr; }}
    .arena.cols-2 {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
    .arena.cols-3 {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }}
    @media (max-width: 720px) {{
      .arena.cols-2, .arena.cols-3 {{ grid-template-columns: 1fr; }}
    }}
    .plate-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 10px;
      overflow: hidden;
      display: flex;
      flex-direction: column;
    }}
    .card-head {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      padding: 10px 14px;
      border-bottom: 1px solid var(--border);
    }}
    .card-title {{
      margin: 0;
      font-size: 13px;
      font-weight: 700;
      letter-spacing: 0.02em;
    }}
    .pill {{
      font-family: var(--mono);
      font-size: 10px;
      font-weight: 700;
      letter-spacing: 0.06em;
      padding: 2px 7px;
      border-radius: 999px;
      white-space: nowrap;
    }}
    {badge_styles}
    .plate-stage {{
      position: relative;
      background: #E8E5DC;
      overflow: hidden;
      cursor: default;
      user-select: none;
    }}
    body.loupe-on .plate-stage {{ cursor: crosshair; }}
    .plate-img {{
      display: block;
      width: 100%;
      height: auto;
      transition: filter 140ms ease;
    }}
    body.filter-gray .plate-img,
    body.filter-gray .loupe {{ filter: grayscale(100%); }}
    body.filter-edge .plate-img,
    body.filter-edge .loupe {{ filter: grayscale(100%) contrast(300%) invert(100%); }}
    .loupe {{
      display: none;
      position: absolute;
      width: 152px;
      height: 152px;
      border-radius: 50%;
      border: 2px solid #FFFFFF;
      box-shadow: 0 0 0 1px rgba(26, 25, 23, 0.7), 0 8px 24px rgba(0, 0, 0, 0.28);
      pointer-events: none;
      background-repeat: no-repeat;
      transform: translate(-50%, -50%);
      z-index: 10;
    }}
    body.loupe-on .loupe.visible {{ display: block; }}
    .metrics-strip {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 10px 14px;
      padding: 10px 14px;
      border-top: 1px solid var(--border);
      background: #F7F5EF;
      font-family: var(--mono);
      font-size: 11px;
    }}
    .metric {{ display: flex; flex-direction: column; gap: 1px; }}
    .m-k {{ font-size: 9px; color: var(--muted); letter-spacing: 0.07em; }}
    .m-v {{ font-weight: 700; color: var(--ink); }}
    .swatches {{
      margin-left: auto;
      display: flex;
      align-items: center;
      gap: 4px;
    }}
    .swatch {{
      width: 16px;
      height: 16px;
      border-radius: 4px;
      border: 1px solid rgba(26, 25, 23, 0.22);
      display: inline-block;
    }}
    .card-note {{
      margin: 0;
      padding: 9px 14px 11px;
      font-size: 12px;
      color: var(--muted);
      border-top: 1px solid var(--border);
    }}
    .verdict-panel {{
      max-width: 1680px;
      margin: 0 auto 24px;
      padding: 0 18px;
    }}
    .verdict-box {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 14px 16px;
    }}
    .verdict-head {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      margin-bottom: 12px;
    }}
    .verdict-head h3 {{
      margin: 0;
      font-size: 13px;
      font-weight: 700;
      letter-spacing: 0.02em;
    }}
    .verdict-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
      gap: 10px;
      margin-bottom: 10px;
    }}
    .field label {{
      display: block;
      font-family: var(--mono);
      font-size: 10px;
      font-weight: 700;
      letter-spacing: 0.06em;
      color: var(--muted);
      margin-bottom: 4px;
    }}
    .field select, .field textarea {{
      width: 100%;
      font-family: var(--sans);
      font-size: 12px;
      padding: 6px 8px;
      border-radius: 6px;
      border: 1px solid var(--border);
      background: #FFFFFF;
      color: var(--ink);
    }}
    .json-out {{
      margin: 10px 0 0;
      padding: 10px 12px;
      border-radius: 6px;
      background: #1A1917;
      color: #EAE7DF;
      font-family: var(--mono);
      font-size: 11px;
      overflow-x: auto;
      display: none;
    }}
    .json-out.visible {{ display: block; }}
    .reference-box {{ position: absolute; pointer-events: none; border: 2px solid white;
      box-shadow: 0 0 0 1px #222, inset 0 0 0 1px #222; }}
    .mark-reference .plate-stage {{ touch-action: none; cursor: crosshair; }}
    .reference-fields {{ margin: 12px 0; }}
    .reference-fields input[type=number] {{ width: 6em; }}
    .reference-fields label {{ display: inline-block; margin: 4px; }}
    summary {{ cursor: pointer; }}
  </style>
</head>
<body>
  <header class="topbar">
    <div class="brand">
      <span class="mode-chip">{mode_tag}</span>
      <h1>{html.escape(page_title)}</h1>
    </div>
    <div class="controls">
      <button type="button" class="btn" id="btn-loupe" title="Shortcut: L">2&times; Sync Loupe [L]</button>
      <button type="button" class="btn" id="btn-gray" title="Shortcut: G">Grayscale Value [G]</button>
      <button type="button" class="btn" id="btn-edge" title="Shortcut: E">Edge Silhouette [E]</button>
      <button type="button" class="btn active" data-cols="auto">Auto</button>
      <button type="button" class="btn" data-cols="2">2-up</button>
      <button type="button" class="btn" data-cols="3">3-up</button>
    </div>
  </header>

  <main class="arena" id="arena">
    {"".join(cards_html)}
  </main>

  <section class="verdict-panel">
    <div class="verdict-box">
      <div class="verdict-head">
        <h3>Vote &amp; Graft Selection</h3>
        <div class="controls">
          <button type="button" class="btn btn-primary" id="btn-export">Export Verdict JSON</button>
          <button type="button" class="btn" id="btn-copy">Copy JSON</button>
        </div>
      </div>
      <div class="verdict-grid">
        <div class="field">
          <label for="sel-prefer">OVERALL PREFER</label>
          <select id="sel-prefer">{pref_options}</select>
        </div>
        <div class="field">
          <label for="sel-geom">GRAFT: GEOMETRY / LAYOUT</label>
          <select id="sel-geom">{graft_options}</select>
        </div>
        <div class="field">
          <label for="sel-light">GRAFT: LIGHT / VALUE</label>
          <select id="sel-light">{graft_options}</select>
        </div>
        <div class="field">
          <label for="sel-type">GRAFT: TYPOGRAPHY / HIERARCHY</label>
          <select id="sel-type">{graft_options}</select>
        </div>
      </div>
      <div class="field">
        <label for="sel-scope">Apply the decision to</label>
        <select id="sel-scope"><option value="asset">This asset</option><option value="series">The series</option></select>
      </div>
      <details id="reference-detail" class="reference-fields">
        <summary>Direct a detail</summary>
        <label>Attribute <select id="detail-property"><option value="geometry">Layout</option>
          <option value="light">Light</option><option value="typography">Typography</option></select></label>
        <p>Drag a rectangle on the source image, or choose its graft source above and enter the crop in percentages.</p>
        <div>
          <label>Left % <input type="number" min="0" max="100" step="any" data-region-coordinate></label>
          <label>Top % <input type="number" min="0" max="100" step="any" data-region-coordinate></label>
          <label>Width % <input type="number" min="0" max="100" step="any" data-region-coordinate></label>
          <label>Height % <input type="number" min="0" max="100" step="any" data-region-coordinate></label>
          <button type="button" id="show-source" class="btn">Go to image</button>
          <button type="button" id="set-region" class="btn">Apply crop</button>
          <button type="button" id="clear-region" class="btn">Use whole attribute</button>
        </div>
        <span id="detail-status" role="status"></span>
        <div class="field"><label for="detail-note">What should carry forward from this detail?</label>
          <textarea id="detail-note" rows="2"></textarea></div>
        <fieldset><legend>Preserve the current design's attributes</legend>
          <label><input type="checkbox" name="lock-attribute" value="geometry"> Layout</label>
          <label><input type="checkbox" name="lock-attribute" value="light"> Light</label>
          <label><input type="checkbox" name="lock-attribute" value="typography"> Typography</label>
        </fieldset>
      </details>
      <div class="field">
        <label for="txt-notes">Decision notes</label>
        <textarea id="txt-notes" rows="2" placeholder="e.g. CANDIDATE X holds 78% calm ground and ΔE=42 figure separation (T0, O3)."></textarea>
      </div>
      <pre class="json-out" id="json-out"></pre>
    </div>
  </section>

  <script>
    {region_script}
    (function () {{
      const readReference = setupPinupRegions();
      const IS_BLIND = {"true" if blind else "false"};
      const btnLoupe = document.getElementById("btn-loupe");
      const btnGray = document.getElementById("btn-gray");
      const btnEdge = document.getElementById("btn-edge");
      const arena = document.getElementById("arena");
      const stages = Array.from(document.querySelectorAll(".plate-stage"));

      function toggleLoupe() {{
        const on = document.body.classList.toggle("loupe-on");
        btnLoupe.classList.toggle("active", on);
        if (!on) {{
          stages.forEach((s) => s.querySelector(".loupe").classList.remove("visible"));
        }}
      }}
      function toggleGray() {{
        document.body.classList.remove("filter-edge");
        btnEdge.classList.remove("active");
        const on = document.body.classList.toggle("filter-gray");
        btnGray.classList.toggle("active", on);
      }}
      function toggleEdge() {{
        document.body.classList.remove("filter-gray");
        btnGray.classList.remove("active");
        const on = document.body.classList.toggle("filter-edge");
        btnEdge.classList.toggle("active", on);
      }}

      btnLoupe.addEventListener("click", toggleLoupe);
      btnGray.addEventListener("click", toggleGray);
      btnEdge.addEventListener("click", toggleEdge);

      document.querySelectorAll("[data-cols]").forEach((btn) => {{
        btn.addEventListener("click", () => {{
          document.querySelectorAll("[data-cols]").forEach((b) => b.classList.remove("active"));
          btn.classList.add("active");
          arena.classList.remove("cols-1", "cols-2", "cols-3");
          const c = btn.getAttribute("data-cols");
          if (c === "2") arena.classList.add("cols-2");
          if (c === "3") arena.classList.add("cols-3");
        }});
      }});

      document.addEventListener("keydown", (e) => {{
        if (e.target && (e.target.tagName === "TEXTAREA" || e.target.tagName === "SELECT" || e.target.tagName === "INPUT")) return;
        const k = e.key.toLowerCase();
        if (k === "l") toggleLoupe();
        if (k === "g") toggleGray();
        if (k === "e") toggleEdge();
      }});

      function updateLoupes(u, v, show) {{
        stages.forEach((stage) => {{
          const img = stage.querySelector(".plate-img");
          const loupe = stage.querySelector(".loupe");
          if (!show || !document.body.classList.contains("loupe-on")) {{
            loupe.classList.remove("visible");
            return;
          }}
          const rect = img.getBoundingClientRect();
          const x = u * rect.width;
          const y = v * rect.height;
          const zoom = 2.0;
          const r = 76;
          loupe.style.left = x + "px";
          loupe.style.top = y + "px";
          loupe.style.backgroundImage = 'url("' + img.src + '")';
          loupe.style.backgroundSize = (rect.width * zoom) + "px " + (rect.height * zoom) + "px";
          loupe.style.backgroundPosition = (-(x * zoom - r)) + "px " + (-(y * zoom - r)) + "px";
          loupe.classList.add("visible");
        }});
      }}

      stages.forEach((stage) => {{
        stage.addEventListener("mousemove", (e) => {{
          if (!document.body.classList.contains("loupe-on")) return;
          const img = stage.querySelector(".plate-img");
          const rect = img.getBoundingClientRect();
          const u = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
          const v = Math.max(0, Math.min(1, (e.clientY - rect.top) / rect.height));
          updateLoupes(u, v, true);
        }});
        stage.addEventListener("mouseleave", () => updateLoupes(0, 0, false));
      }});

      function buildVerdictPayload() {{
        const graft = {{}};
        const geom = document.getElementById("sel-geom").value;
        const light = document.getElementById("sel-light").value;
        const type = document.getElementById("sel-type").value;
        if (geom) graft.geometry = geom;
        if (light) graft.light = light;
        if (type) graft.typography = type;
        return {{
          mode: IS_BLIND ? "blind" : "audit",
          review_id: "{review_id}",
          {f'project_snapshot: "{project_snapshot}",' if project_snapshot else ""}
          ...readReference(),
          prefer: document.getElementById("sel-prefer").value,
          graft: graft,
          notes: document.getElementById("txt-notes").value.trim(),
        }};
      }}

      const outPre = document.getElementById("json-out");
      document.getElementById("btn-export").addEventListener("click", () => {{
        const payload = JSON.stringify(buildVerdictPayload(), null, 2);
        outPre.textContent = payload;
        outPre.classList.add("visible");
        try {{
          const blob = new Blob([payload + "\\n"], {{ type: "application/json" }});
          const url = URL.createObjectURL(blob);
          const a = document.createElement("a");
          a.href = url;
          a.download = IS_BLIND ? "blind_verdict.json" : "comp_sheet_verdict.json";
          a.click();
          setTimeout(() => URL.revokeObjectURL(url), 500);
        }} catch (_) {{}}
      }});

      document.getElementById("btn-copy").addEventListener("click", () => {{
        const payload = JSON.stringify(buildVerdictPayload(), null, 2);
        outPre.textContent = payload;
        outPre.classList.add("visible");
        if (navigator.clipboard && navigator.clipboard.writeText) {{
          navigator.clipboard.writeText(payload).catch(() => {{}});
        }}
      }});
    }})();
  </script>
</body>
</html>
"""

    out_path.write_text(html_doc, encoding="utf-8")

    result: dict[str, Any] = {
        "ok": True,
        "out_html": str(out_path),
        "blind": blind,
        "count": n,
        "answer_key": key_path_str,
    }
    if unused:
        result["unused"] = unused
    return result
