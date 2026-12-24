"""Automated Multi-Viewport Playwright QA, Orbit-Proof Capture, Contact Sheets & Seek Gate."""

from __future__ import annotations

import base64
import io
import json
import math
import os
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qsl, quote, urlencode, urlparse, urlunparse

from PIL import Image, ImageChops, ImageDraw, ImageStat

from . import StudioError

DOM_AUDIT_JS = """() => {
  const vw = window.innerWidth;
  const overflowPx = Math.max(0, Math.round(document.documentElement.scrollWidth - vw));
  const isActuallyVisible = (el) => {
    let cur = el;
    while (cur && cur.nodeType === 1) {
      const st = getComputedStyle(cur);
      if (st.display === 'none' || st.visibility === 'hidden' || parseFloat(st.opacity) < 0.15) return false;
      cur = cur.parentElement;
    }
    return true;
  };
  const textEls = Array.from(document.querySelectorAll('h1,h2,h3,p,a,button,span,div'))
    .filter(el => {
      if (el.children.length > 0) return false;
      if (el.closest('[aria-hidden="true"]')) return false;
      const txt = (el.textContent || '').trim();
      if (txt.length < 3 || !isActuallyVisible(el)) return false;
      const r = el.getBoundingClientRect();
      return r.width > 4 && r.height > 4 && r.bottom > 0 && r.top < window.innerHeight && r.right > 0 && r.left < vw;
    })
    .slice(0, 120);

  const overlaps = [];
  for (let i = 0; i < textEls.length; i++) {
    const r1 = textEls[i].getBoundingClientRect();
    for (let j = i + 1; j < textEls.length; j++) {
      const r2 = textEls[j].getBoundingClientRect();
      const ix = Math.max(0, Math.min(r1.right, r2.right) - Math.max(r1.left, r2.left));
      const iy = Math.max(0, Math.min(r1.bottom, r2.bottom) - Math.max(r1.top, r2.top));
      const area = ix * iy;
      const minArea = Math.min(r1.width * r1.height, r2.width * r2.height);
      if (minArea > 0 && area / minArea > 0.25) {
        overlaps.push([
          (textEls[i].textContent || '').trim().slice(0, 32),
          (textEls[j].textContent || '').trim().slice(0, 32),
        ]);
      }
    }
  }
  const hasReducedMotionRule = Array.from(document.styleSheets).some(ss => {
    try { return Array.from(ss.cssRules || []).some(r => (r.cssText || '').includes('prefers-reduced-motion')); }
    catch { return false; }
  });

  // Anti-Slop Structural Audit: catches SaaS landing-page card stacks & boxed toy canvases!
  const vh = window.innerHeight;
  const canvases = Array.from(document.querySelectorAll('canvas'));
  let maxStageShare = 0;
  let boxedCanvases = 0;
  let webglCount = 0;
  for (const c of canvases) {
    const r = c.getBoundingClientRect();
    const share = (Math.max(0, r.width) * Math.max(0, r.height)) / Math.max(1, vw * vh);
    if (share > maxStageShare) maxStageShare = share;
    try { if (c.getContext('webgl2') || c.getContext('webgl')) webglCount++; } catch {}
    if (r.height > 80 && r.height < vh * 0.72) {
      let p = c.parentElement, depth = 0;
      while (p && depth < 3) {
        const ps = getComputedStyle(p);
        if (parseFloat(ps.borderRadius) >= 12 && ps.boxShadow !== 'none') { boxedCanvases++; break; }
        p = p.parentElement; depth++;
      }
    }
  }
  const allEls = Array.from(document.querySelectorAll('main, section, article, div, aside, figure')).slice(0, 600);
  let continuousStage = false;
  let saasCardCount = 0;
  for (const el of allEls) {
    const st = getComputedStyle(el);
    const r = el.getBoundingClientRect();
    if ((st.position === 'sticky' || st.position === 'fixed') && r.width >= vw * 0.60 && r.height >= vh * 0.65) {
      continuousStage = true;
    }
    const rad = parseFloat(st.borderRadius) || 0;
    if (rad >= 12 && st.boxShadow !== 'none' && r.width > 180 && r.height > 120 && r.width < vw * 0.96) {
      saasCardCount++;
    }
  }
  const pillButtons = Array.from(document.querySelectorAll('button, a')).filter(el => {
    const st = getComputedStyle(el);
    return (parseFloat(st.borderRadius) || 0) >= 99 && el.getBoundingClientRect().height >= 24;
  }).length;

  // Primary display typography centroid (used across scroll stops to catch static Slide-Deck sidebars!)
  const displayNodes = Array.from(document.querySelectorAll('h1, h2, h3, [data-topology-anchor], svg text'))
    .filter(el => {
      if (el.closest('[aria-hidden="true"]') || el.closest('aside, .field-notes')) return false;
      if (!isActuallyVisible(el)) return false;
      const r = el.getBoundingClientRect();
      return r.width > 12 && r.height > 10 && r.bottom > 0 && r.top < vh && r.right > 0 && r.left < vw;
    });
  let typeCentroid = null;
  if (displayNodes.length > 0) {
    let wx = 0, wy = 0, wSum = 0;
    for (const dn of displayNodes) {
      const r = dn.getBoundingClientRect();
      const area = Math.max(1, r.width * r.height);
      wx += ((r.left + r.right) * 0.5 / vw) * area;
      wy += ((r.top + r.bottom) * 0.5 / vh) * area;
      wSum += area;
    }
    typeCentroid = [Math.round((wx / wSum) * 1000) / 1000, Math.round((wy / wSum) * 1000) / 1000];
  }

  const isEditorialPlate = continuousStage && !!document.querySelector('.poster, .diptych-frame, [data-mode="C"]');
  const slopFlags = [];
  if (!continuousStage && boxedCanvases >= 2) slopFlags.push(`boxed_multi_canvas_slop(${boxedCanvases})`);
  if (saasCardCount >= 4) slopFlags.push(`saas_card_stack(${saasCardCount})`);
  if (!isEditorialPlate && maxStageShare < 0.62 && canvases.length > 0 && (!continuousStage || boxedCanvases >= 1)) {
    slopFlags.push(`cramped_stage(${Math.round(maxStageShare*100)}%)`);
  }
  if (pillButtons > 7) slopFlags.push(`pill_button_bloat(${pillButtons})`);

  return {
    overflow_px: overflowPx,
    visible_text_nodes: textEls.length,
    text_overlaps: overlaps.slice(0, 8),
    has_reduced_motion_css: hasReducedMotionRule,
    title: document.title || '',
    type_centroid: typeCentroid,
    slop_audit: {
      continuous_stage: continuousStage,
      max_stage_viewport_share: Math.round(maxStageShare * 100) / 100,
      boxed_canvas_widgets: boxedCanvases,
      saas_card_count: saasCardCount,
      pill_buttons: pillButtons,
      webgl_canvases: webglCount,
      slop_flags: slopFlags,
    },
  };
}"""

_CHROMIUM_ARGS = [
    "--use-gl=angle",
    "--use-angle=swiftshader",
    "--enable-webgl",
    "--ignore-gpu-blocklist",
    "--disable-dev-shm-usage",
]


def _is_error(message: Any) -> bool:
    """An error of the page. A missing icon that only the browser asked for is not one."""
    return message.type == "error" and not message.location["url"].endswith("/favicon.ico")


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return


def _resolve_target_url(target: str) -> str:
    if target.startswith(("http://", "https://", "file://")):
        return target
    abs_path = os.path.abspath(target)
    if not os.path.exists(abs_path):
        raise StudioError("not_found", f"QA target not found: {abs_path}")
    return "file://" + abs_path


@contextmanager
def _serve_target(target: str) -> Iterator[str]:
    if target.startswith(("http://", "https://")):
        yield target
        return
    if target.startswith("file://"):
        parsed = urlparse(target)
        abs_path = os.path.abspath(parsed.path)
        query_suffix = f"?{parsed.query}" if parsed.query else ""
    else:
        abs_path = os.path.abspath(target)
        query_suffix = ""
    if not os.path.exists(abs_path):
        raise StudioError("not_found", f"QA target not found: {abs_path}")
    serve_dir = abs_path if os.path.isdir(abs_path) else os.path.dirname(abs_path)
    rel_name = "" if os.path.isdir(abs_path) else quote(os.path.basename(abs_path))
    handler = partial(_QuietHandler, directory=serve_dir)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    try:
        port = srv.server_address[1]
        yield f"http://127.0.0.1:{port}/{rel_name}{query_suffix}"
    finally:
        srv.shutdown()
        srv.server_close()


def _with_query_params(url: str, extra: dict[str, str]) -> str:
    parsed = urlparse(url)
    params = dict(parse_qsl(parsed.query, keep_blank_values=True))
    params.update(extra)
    new_query = urlencode(params)
    return urlunparse((parsed.scheme, parsed.netloc, parsed.path, parsed.params, new_query, parsed.fragment))


def _import_playwright():
    try:
        from playwright.sync_api import sync_playwright
        return sync_playwright
    except ImportError as exc:
        raise StudioError(
            "missing_dep",
            "Playwright for Python is not installed.",
            hint="Install via: pip install playwright && playwright install chromium",
        ) from exc


def make_contact_sheet(
    image_items: list[tuple[str, str]],
    out_path: str,
    *,
    cols: int = 2,
    cell_w: int = 640,
    cell_h: int = 380,
) -> str | None:
    """Tile labeled screenshots into a single visual QA contact sheet."""
    if not image_items:
        return None
    rows = math.ceil(len(image_items) / max(1, cols))
    pad = 16
    label_h = 28
    sheet_w = cols * cell_w + (cols + 1) * pad
    sheet_h = rows * (cell_h + label_h) + (rows + 1) * pad
    sheet = Image.new("RGB", (sheet_w, sheet_h), (14, 18, 28))
    draw = ImageDraw.Draw(sheet)

    for idx, (label, path) in enumerate(image_items):
        r, c = divmod(idx, cols)
        x0 = pad + c * (cell_w + pad)
        y0 = pad + r * (cell_h + label_h + pad)
        draw.text((x0 + 4, y0 + 6), label, fill=(236, 242, 252))
        im = Image.open(path).convert("RGB")
        im.thumbnail((cell_w, cell_h), Image.Resampling.LANCZOS)
        ox = x0 + (cell_w - im.width) // 2
        oy = y0 + label_h + (cell_h - im.height) // 2
        sheet.paste(im, (ox, oy))

    abs_out = os.path.abspath(out_path)
    parent = os.path.dirname(abs_out)
    if parent:
        os.makedirs(parent, exist_ok=True)
    sheet.save(abs_out, format="JPEG", quality=90)
    return abs_out


def build_ab_sheet(
    before_dir: str,
    after_dir: str,
    out_path: str,
    *,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Pair matching screenshots from before_dir and after_dir side-by-side."""
    abs_before = os.path.abspath(before_dir)
    abs_after = os.path.abspath(after_dir)
    if not os.path.isdir(abs_before):
        raise StudioError("not_found", f"Before directory not found: {abs_before}")
    if not os.path.isdir(abs_after):
        raise StudioError("not_found", f"After directory not found: {abs_after}")

    before_files = sorted(
        f for f in os.listdir(abs_before)
        if f.lower().endswith((".jpg", ".jpeg", ".png")) and "contact_sheet" not in f
    )
    items: list[tuple[str, str]] = []
    for fn in before_files:
        p_a = os.path.join(abs_before, fn)
        p_b = os.path.join(abs_after, fn)
        if os.path.exists(p_b):
            items.append((f"BEFORE · {fn}", p_a))
            items.append((f"AFTER  · {fn}", p_b))
    if not items:
        raise StudioError(
            "invalid_input",
            "No matching screenshot filenames found between before and after directories.",
            hint=f"Checked {abs_before} vs {abs_after}",
        )

    abs_out = os.path.abspath(out_path)
    if not dry_run:
        make_contact_sheet(items, abs_out, cols=2, cell_w=640, cell_h=380)

    return {
        "ok": True,
        "dry_run": dry_run,
        "pairs": len(items) // 2,
        "out_path": abs_out,
    }


def measure_image_stats(img_path: str) -> dict[str, Any]:
    """Compute luminance mean/std, 8x6 calm ground sparsity ratio, and focal contrast ratio."""
    abs_img = os.path.abspath(img_path)
    if not os.path.isfile(abs_img):
        raise StudioError("not_found", f"Image not found: {abs_img}")
    im = Image.open(abs_img).convert("L")
    stat = ImageStat.Stat(im)
    mean_luma = float(stat.mean[0])
    std_luma = float(stat.stddev[0])

    grid_im = im.resize((320, 180), Image.Resampling.BILINEAR)
    cell_stds: list[float] = []
    for gy in range(6):
        for gx in range(8):
            crop = grid_im.crop((gx * 40, gy * 30, (gx + 1) * 40, (gy + 1) * 30))
            cell_stds.append(float(ImageStat.Stat(crop).stddev[0]))
    cell_stds.sort()
    calm_cells = sum(1 for s in cell_stds if s < 14.0)
    calm_ratio = round(calm_cells / 48.0, 3)
    med_std = max(1.5, cell_stds[24])
    p90_std = cell_stds[int(48 * 0.90)]
    focal_ratio = round(p90_std / med_std, 2)

    return {
        "mean_luma": round(mean_luma, 2),
        "std_luma": round(std_luma, 2),
        "calm_ground_ratio": calm_ratio,
        "focal_contrast_ratio": focal_ratio,
        "likely_blank": std_luma < 6.0,
    }


def _drive_unified_clock(page: Any, frac: float) -> None:
    """Drive window.renderAt, window.__essay.seek, or window.__ESSAY__.step seamlessly."""
    page.evaluate(
        """(frac) => {
          const doc = document.documentElement;
          const maxScroll = Math.max(0, doc.scrollHeight - window.innerHeight);
          window.scrollTo(0, Math.round(maxScroll * frac));
          if (typeof window.__setProgressForCheck === 'function') {
            window.__setProgressForCheck(frac);
          }
          if (window.__essay && typeof window.__essay.seek === 'function') {
            window.__essay.seek(frac);
            return;
          }
          if (typeof window.renderAt === 'function') {
            const dur = (window.__essay && window.__essay.durationSec) || 12.0;
            window.renderAt(frac * dur);
            return;
          }
          if (window.__ESSAY__) {
            if (window.__ESSAY__.setManualMode) window.__ESSAY__.setManualMode(true);
            if (window.__ESSAY__.setExportQuality) window.__ESSAY__.setExportQuality(0.75, true);
            if (window.__ESSAY__.snapScene) {
              try { window.__ESSAY__.snapScene(frac); } catch {}
            }
            if (window.__ESSAY__.step) {
              window.__ESSAY__.step(0.05, true);
              window.__ESSAY__.step(0.05, true);
            }
          }
        }""",
        frac,
    )


def _prepare_page_clock(page: Any) -> None:
    page.evaluate(
        """() => {
          if (window.__ESSAY__) {
            if (window.__ESSAY__.setManualMode) window.__ESSAY__.setManualMode(true);
            if (window.__ESSAY__.setExportQuality) window.__ESSAY__.setExportQuality(0.75, true);
            if (window.__ESSAY__.step) window.__ESSAY__.step(0.05, true);
          } else if (window.__essay && window.__essay.setManualMode) {
            window.__essay.setManualMode(true);
          }
        }"""
    )


def capture_and_audit(
    target: str,
    out_dir: str,
    *,
    scroll_stops: tuple[float, ...] | list[float] = (0.0, 0.5),
    orbit_angles: list[tuple[float, float]] | tuple[tuple[float, float], ...] | None = None,
    check_gestures: bool = True,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Run multi-viewport Playwright capture + DOM/slop/luma/orbit-proof audit in a single browser."""
    url = _resolve_target_url(target)
    abs_out = os.path.abspath(out_dir)
    stops = [float(s) for s in scroll_stops]
    orbits = [(float(y), float(p)) for y, p in (orbit_angles or [])]

    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "target": url,
            "out_dir": abs_out,
            "scroll_stops": stops,
            "orbit_angles": orbits,
            "check_gestures": bool(check_gestures),
        }

    sync_playwright = _import_playwright()
    os.makedirs(abs_out, exist_ok=True)

    report: dict[str, Any] = {
        "ok": False,
        "target": url,
        "console_errors": [],
        "page_errors": [],
        "failed_requests": [],
        "gesture_probe": None,
        "cross_scroll_slop_flags": [],
        "captures": [],
        "orbit_captures": [],
    }
    sheet_items: list[tuple[str, str]] = []

    try:
        with _serve_target(target) as served_url:
            report["target"] = served_url
            with sync_playwright() as p:
                browser = p.chromium.launch(channel="chromium", args=_CHROMIUM_ARGS)
                try:
                    viewports: list[tuple[str, int, int, list[float]]] = [
                        ("desktop", 1280, 720, stops),
                        ("mobile", 390, 844, [0.0]),
                    ]

                    for vp_name, w, h, vp_stops in viewports:
                        page = browser.new_page(viewport={"width": w, "height": h})
                        cdp = page.context.new_cdp_session(page)
                        page.on(
                            "console",
                            lambda m, vn=vp_name: report["console_errors"].append(f"[{vn}] {m.text}")
                            if _is_error(m)
                            else None,
                        )
                        page.on(
                            "pageerror",
                            lambda e, vn=vp_name: report["page_errors"].append(f"[{vn}] {e}"),
                        )
                        page.on(
                            "response",
                            lambda r, vn=vp_name: report["failed_requests"].append(f"[{vn}] {r.status} {r.url}")
                            if r.status >= 400
                            else None,
                        )

                        page.goto(served_url, wait_until="domcontentloaded", timeout=60000)
                        try:
                            page.wait_for_function(
                                "() => document.documentElement.dataset.essayReady === '1' || typeof window.renderAt === 'function' || Boolean(window.__ESSAY__)",
                                timeout=8000,
                            )
                        except Exception:
                            pass
                        _prepare_page_clock(page)
                        page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
                        page.wait_for_timeout(300)

                        for frac in vp_stops:
                            _drive_unified_clock(page, frac)
                            page.wait_for_timeout(200)
                            tag = f"{vp_name}_{int(round(frac * 100)):03d}"
                            img_path = os.path.join(abs_out, f"{tag}.jpg")
                            shot_b64 = cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 90})["data"]
                            with open(img_path, "wb") as fp:
                                fp.write(base64.b64decode(shot_b64))
                            dom = page.evaluate(DOM_AUDIT_JS)
                            luma = measure_image_stats(img_path)
                            report["captures"].append(
                                {"tag": tag, "viewport": f"{w}x{h}", "scroll": frac, "path": img_path, "dom": dom, "image": luma}
                            )
                            sheet_items.append(
                                (f"{tag} ({w}x{h}) · ovf={dom['overflow_px']}px · std={luma['std_luma']}", img_path)
                            )

                        if vp_name == "desktop" and check_gestures:
                            _drive_unified_clock(page, 0.0)
                            page.wait_for_timeout(120)
                            pre_bytes = base64.b64decode(
                                cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 85})["data"]
                            )
                            pre_im = Image.open(io.BytesIO(pre_bytes)).convert("L")

                            page.mouse.move(w * 0.28, h * 0.22)
                            for step_i in range(1, 9):
                                u = step_i / 8.0
                                page.mouse.move(w * (0.28 + u * 0.44), h * (0.22 + math.sin(u * 3.14) * 0.05))
                            page.mouse.click(w * 0.48, h * 0.62)
                            page.evaluate(
                                """() => {
                                  if (window.__ESSAY__ && window.__ESSAY__.step) {
                                    for (let k = 0; k < 4; k++) window.__ESSAY__.step(0.025, true);
                                  }
                                }"""
                            )
                            page.wait_for_timeout(120)
                            post_bytes = base64.b64decode(
                                cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 85})["data"]
                            )
                            post_im = Image.open(io.BytesIO(post_bytes)).convert("L")
                            diff = ImageChops.difference(pre_im, post_im)
                            g_delta = round(float(ImageStat.Stat(diff).mean[0]), 3)
                            report["gesture_probe"] = {
                                "tested": True,
                                "gesture_luma_delta": g_delta,
                                "gesture_responsive": g_delta >= 0.05,
                            }

                        # Mode A 3D Orbit-Proof captures inside the SAME Chromium session!
                        if vp_name == "desktop" and orbits:
                            orbit_p = stops[min(1, len(stops) - 1)] if stops else 0.5
                            for yaw, pitch in orbits:
                                orbit_url = _with_query_params(
                                    served_url, {"p": f"{orbit_p:.3f}", "orbit": f"{yaw:g},{pitch:g}"}
                                )
                                page.goto(orbit_url, wait_until="domcontentloaded", timeout=60000)
                                try:
                                    page.wait_for_function(
                                        "() => document.documentElement.dataset.essayReady === '1' || typeof window.renderAt === 'function' || Boolean(window.__ESSAY__)",
                                        timeout=8000,
                                    )
                                except Exception:
                                    pass
                                _prepare_page_clock(page)
                                page.evaluate(
                                    """([pVal, yawVal, pitchVal]) => {
                                      if (window.__essay && window.__essay.setOrbit) {
                                        window.__essay.setOrbit(yawVal, pitchVal);
                                      } else if (window.__ESSAY__ && window.__ESSAY__.setCamOverride) {
                                        window.__ESSAY__.setCamOverride(yawVal, pitchVal);
                                      }
                                    }""",
                                    [orbit_p, yaw, pitch],
                                )
                                _drive_unified_clock(page, orbit_p)
                                page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
                                page.wait_for_timeout(240)
                                otag = f"orbit_{int(round(yaw))}_{int(round(pitch))}_p{int(round(orbit_p * 100)):03d}"
                                oimg = os.path.join(abs_out, f"{otag}.jpg")
                                shot_b64 = cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 90})["data"]
                                with open(oimg, "wb") as fp:
                                    fp.write(base64.b64decode(shot_b64))
                                dom = page.evaluate(DOM_AUDIT_JS)
                                luma = measure_image_stats(oimg)
                                entry = {
                                    "tag": otag,
                                    "viewport": f"{w}x{h}",
                                    "scroll": orbit_p,
                                    "orbit": [yaw, pitch],
                                    "path": oimg,
                                    "dom": dom,
                                    "image": luma,
                                }
                                report["orbit_captures"].append(entry)
                                report["captures"].append(entry)
                                sheet_items.append((f"{otag} (orbit {yaw:g},{pitch:g}) · std={luma['std_luma']}", oimg))

                        page.close()
                finally:
                    browser.close()
    except StudioError:
        raise
    except Exception as exc:
        raise StudioError(
            "runtime_error",
            f"Playwright QA capture failed: {exc}",
            hint="Verify Chromium is installed (playwright install chromium) and target renders cleanly.",
        ) from exc

    desktop_caps = [c for c in report["captures"] if c["tag"].startswith("desktop_")]
    centroids = [c["dom"]["type_centroid"] for c in desktop_caps if c["dom"].get("type_centroid")]
    if len(centroids) >= 4:
        xs = [pt[0] for pt in centroids]
        ys = [pt[1] for pt in centroids]
        x_spread = round(max(xs) - min(xs), 3)
        y_spread = round(max(ys) - min(ys), 3)
        report["typography_spatial_spread"] = {"x_spread": x_spread, "y_spread": y_spread, "centroids": centroids}
        if x_spread < 0.09 and y_spread < 0.08:
            report["cross_scroll_slop_flags"].append(f"slide_deck_text_column(x_spread={x_spread},y_spread={y_spread})")

    avg_calm = round(sum(c["image"].get("calm_ground_ratio", 0) for c in desktop_caps) / max(1, len(desktop_caps)), 3)
    avg_focal = round(sum(c["image"].get("focal_contrast_ratio", 1) for c in desktop_caps) / max(1, len(desktop_caps)), 2)
    report["density_sparsity_summary"] = {"avg_calm_ground_ratio": avg_calm, "avg_focal_contrast_ratio": avg_focal}
    if desktop_caps and avg_calm < 0.28:
        report["cross_scroll_slop_flags"].append(f"cluttered_low_sparsity(calm={avg_calm})")

    sheet_path = os.path.join(abs_out, "contact_sheet.jpg")
    make_contact_sheet(sheet_items, sheet_path, cols=2)

    blank_cnt = sum(1 for c in report["captures"] if c["image"]["likely_blank"])
    max_ovf = max((c["dom"]["overflow_px"] for c in report["captures"]), default=0)
    ovl_cnt = sum(len(c["dom"]["text_overlaps"]) for c in report["captures"])
    slop_flags = sorted(
        {fl for c in desktop_caps for fl in (c["dom"].get("slop_audit") or {}).get("slop_flags", [])}
        | set(report["cross_scroll_slop_flags"])
    )

    ok = (
        len(report["console_errors"]) == 0
        and len(report["page_errors"]) == 0
        and len(report["failed_requests"]) == 0
        and max_ovf == 0
        and blank_cnt == 0
        and len(slop_flags) == 0
    )

    report["ok"] = ok
    report["summary"] = {
        "captures": len(report["captures"]),
        "console_errors": len(report["console_errors"]),
        "page_errors": len(report["page_errors"]),
        "failed_requests": len(report["failed_requests"]),
        "max_overflow_px": max_ovf,
        "text_overlaps": ovl_cnt,
        "blank_frames": blank_cnt,
        "slop_flags": slop_flags,
        "contact_sheet": sheet_path,
    }

    report_path = os.path.join(abs_out, "qa_report.json")
    with open(report_path, "w", encoding="utf-8") as fp:
        json.dump(report, fp, indent=2)
    report["report_path"] = report_path
    return report


def seek_gate(
    target: str,
    *,
    time_sec: float = 5.0,
    out_dir: str | None = None,
) -> dict[str, Any]:
    """M50 Seek Determinism Gate: invoke window.renderAt(time_sec) twice (seeking away to 0.0 in between) and assert diff <= 0.6."""
    _resolve_target_url(target)
    sync_playwright = _import_playwright()

    try:
        with _serve_target(target) as served_url:
            with sync_playwright() as p:
                browser = p.chromium.launch(channel="chromium", args=_CHROMIUM_ARGS)
                try:
                    page = browser.new_page(viewport={"width": 1280, "height": 720})
                    cdp = page.context.new_cdp_session(page)
                    console_errors: list[str] = []
                    page_errors: list[str] = []
                    page.on("console", lambda m: console_errors.append(m.text) if _is_error(m) else None)
                    page.on("pageerror", lambda e: page_errors.append(str(e)))

                    page.goto(served_url, wait_until="domcontentloaded", timeout=60000)
                    try:
                        page.wait_for_function(
                            "() => document.documentElement.dataset.essayReady === '1' || typeof window.renderAt === 'function' || Boolean(window.__essay && window.__essay.renderAt)",
                            timeout=8000,
                        )
                    except Exception:
                        pass
                    page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
                    page.wait_for_timeout(200)

                    has_clock = page.evaluate(
                        "() => typeof window.renderAt === 'function' || Boolean(window.__essay && window.__essay.renderAt)"
                    )
                    if not has_clock:
                        raise StudioError(
                            "missing_hook",
                            "Target does not expose window.renderAt(tSec) or window.__essay.renderAt.",
                            hint="Wire src/bus-runtime.js createStudioBus() so window.renderAt(tSec) is defined.",
                        )

                    def _seek(ts: float) -> None:
                        page.evaluate(
                            """(ts) => {
                              if (typeof window.renderAt === 'function') window.renderAt(ts);
                              else if (window.__essay && window.__essay.renderAt) window.__essay.renderAt(ts);
                            }""",
                            float(ts),
                        )
                        page.wait_for_timeout(120)

                    _seek(time_sec)
                    shot_a = base64.b64decode(cdp.send("Page.captureScreenshot", {"format": "png"})["data"])
                    _seek(0.0)
                    _seek(time_sec)
                    shot_b = base64.b64decode(cdp.send("Page.captureScreenshot", {"format": "png"})["data"])

                    im_a = Image.open(io.BytesIO(shot_a)).convert("L")
                    im_b = Image.open(io.BytesIO(shot_b)).convert("L")
                    diff = ImageChops.difference(im_a, im_b)
                    m50_diff = round(float(ImageStat.Stat(diff).mean[0]), 4)
                    std_a = round(float(ImageStat.Stat(im_a).stddev[0]), 3)

                    saved_files: list[str] = []
                    if out_dir:
                        abs_out = os.path.abspath(out_dir)
                        os.makedirs(abs_out, exist_ok=True)
                        pa = os.path.join(abs_out, "seek_gate_a.png")
                        pb = os.path.join(abs_out, "seek_gate_b.png")
                        with open(pa, "wb") as fa:
                            fa.write(shot_a)
                        with open(pb, "wb") as fb:
                            fb.write(shot_b)
                        saved_files = [pa, pb]

                    passed = m50_diff <= 0.6 and std_a >= 5.0 and len(console_errors) == 0 and len(page_errors) == 0
                    return {
                        "ok": passed,
                        "target": served_url,
                        "time_sec": float(time_sec),
                        "m50_mean_abs_diff": m50_diff,
                        "threshold": 0.6,
                        "luma_std": std_a,
                        "console_errors": console_errors,
                        "page_errors": page_errors,
                        "saved_files": saved_files,
                    }
                finally:
                    browser.close()
    except StudioError:
        raise
    except Exception as exc:
        raise StudioError("runtime_error", f"seek_gate failed: {exc}") from exc
