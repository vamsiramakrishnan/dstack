#!/usr/bin/env python3
"""dstack v8.0.0 Deterministic DOM, Responsive & Spatial Overlap Auditor (Playwright + RBush)."""

from __future__ import annotations

import http.server
import json
import os
import subprocess
import tempfile
import threading
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote

_SKILL_ROOT = Path(__file__).resolve().parent.parent
_RUNTIME_DIR = _SKILL_ROOT / "runtime"
_CACHE_RUNTIME_DIR = Path.home() / ".cache" / "dstack-runtime"


def get_runtime_dir() -> Path:
    for candidate in (_RUNTIME_DIR, _CACHE_RUNTIME_DIR):
        if (candidate / "node_modules").is_dir():
            return candidate
    return _RUNTIME_DIR


def call_lib_bridge(*args: str, check: bool = True) -> dict[str, Any]:
    """Invoke skills/dstack/runtime/lib_bridge.mjs cleanly against local/cached node_modules."""
    bridge = _RUNTIME_DIR / "lib_bridge.mjs"
    if not bridge.is_file():
        raise FileNotFoundError(f"dstack runtime bridge missing: {bridge}")
    rt = get_runtime_dir()
    env = dict(os.environ)
    nm = rt / "node_modules"
    if nm.is_dir():
        existing = env.get("NODE_PATH", "")
        env["NODE_PATH"] = f"{nm}{os.pathsep}{existing}" if existing else str(nm)
    proc = subprocess.run(
        ["node", str(bridge), *args],
        cwd=str(rt if nm.is_dir() else _RUNTIME_DIR),
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    if proc.returncode != 0 and check:
        raise RuntimeError(f"lib_bridge failed ({proc.returncode}): {proc.stderr.strip() or proc.stdout.strip()}")
    raw = proc.stdout.strip()
    if not raw:
        return {"ok": False, "error": proc.stderr.strip() or "empty lib_bridge output"}
    return json.loads(raw)


def _make_runtime_handler(root_dir: Path, runtime_dir: Path):
    class DualRootHandler(http.server.SimpleHTTPRequestHandler):
        def translate_path(self, req_path: str) -> str:
            clean = unquote(req_path.split("?", 1)[0].split("#", 1)[0])
            if clean.startswith("/runtime/"):
                base, rel = runtime_dir, clean[len("/runtime/"):]
            else:
                base, rel = root_dir, clean
            target = (base / rel.lstrip("/")).resolve()
            return str(target) if target.is_relative_to(base.resolve()) else ""

        def log_message(self, format: str, *args: Any) -> None:
            return

    return DualRootHandler


RESPONSIVE_VIEWPORTS: tuple[tuple[int, int], ...] = (
    (1440, 900),
    (768, 1024),
    (390, 844),
)

_DOM_EVAL_JS = """([vw, vh, checkA11y, allowVerticalScroll]) => {
    const docEl = document.documentElement;
    const scrollW = Math.max(docEl.scrollWidth, document.body ? document.body.scrollWidth : 0);
    const scrollH = Math.max(docEl.scrollHeight, document.body ? document.body.scrollHeight : 0);

    const leafBoxes = [];
    const allEls = Array.from(document.querySelectorAll("body *"));
    let idx = 0;
    for (const el of allEls) {
        const tag = el.tagName.toLowerCase();
        if (["script", "style", "meta", "link"].includes(tag)) continue;
        if (el.closest("svg")) continue;
        const st = window.getComputedStyle(el);
        if (st.display === "none" || st.visibility === "hidden" || parseFloat(st.opacity) === 0) continue;
        const hasChildEl = Array.from(el.children).some(ch => ch.tagName.toLowerCase() !== "br");
        if (hasChildEl && el.getAttribute("data-audit-text") !== "leaf") continue;
        const txt = (el.innerText || el.textContent || "").trim();
        if (!txt) continue;
        const r = el.getBoundingClientRect();
        if (r.width < 2 || r.height < 2) continue;
        leafBoxes.push({
            id: `html_${idx++}:${txt.slice(0, 24)}`,
            minX: Number(r.left.toFixed(1)),
            minY: Number(r.top.toFixed(1)),
            maxX: Number(r.right.toFixed(1)),
            maxY: Number(r.bottom.toFixed(1)),
        });
    }

    const svgTexts = Array.from(document.querySelectorAll("svg text"));
    for (const el of svgTexts) {
        if (el.getAttribute("data-decorative") === "true") continue;
        const st = window.getComputedStyle(el);
        if (st.display === "none" || st.visibility === "hidden" || parseFloat(st.opacity) === 0) continue;
        const txt = (el.textContent || "").trim();
        if (!txt) continue;
        const r = el.getBoundingClientRect();
        if (r.width < 2 || r.height < 2) continue;
        leafBoxes.push({
            id: `svg_${idx++}:${txt.slice(0, 24)}`,
            minX: Number(r.left.toFixed(1)),
            minY: Number(r.top.toFixed(1)),
            maxX: Number(r.right.toFixed(1)),
            maxY: Number(r.bottom.toFixed(1)),
        });
    }

    const outOfBounds = leafBoxes.filter(b =>
        allowVerticalScroll
            ? (b.minX < -4 || b.maxX > vw + 4)
            : (b.minX < -4 || b.minY < -4 || b.maxX > vw + 4 || b.maxY > vh + 4)
    );
    const hasCanvasOrSvg = document.querySelectorAll("svg, canvas, img").length > 0;

    let a11y = null;
    if (checkA11y) {
        const violations = [];
        const isVisible = (el) => {
            const st = window.getComputedStyle(el);
            if (st.display === "none" || st.visibility === "hidden" || parseFloat(st.opacity) === 0) return false;
            const r = el.getBoundingClientRect();
            return r.width > 0 && r.height > 0;
        };

        const imgs = Array.from(document.querySelectorAll("img"));
        const missingAlt = [];
        for (const img of imgs) {
            if (!isVisible(img)) continue;
            if (img.getAttribute("aria-hidden") === "true" || img.getAttribute("role") === "presentation") continue;
            if (!img.hasAttribute("alt")) {
                missingAlt.push((img.getAttribute("src") || "img").slice(0, 48));
            }
        }
        if (missingAlt.length > 0) {
            violations.push({
                rule: "a11y-img-alt",
                count: missingAlt.length,
                samples: missingAlt.slice(0, 5),
                message: `${missingAlt.length} visible <img> element(s) missing alt attribute.`,
            });
        }

        const controls = Array.from(document.querySelectorAll("button, a[href], input, select, textarea, [role='button']"));
        const unlabeled = [];
        const minTap = vw <= 480 ? 44 : 24;
        const smallTargets = [];

        for (const el of controls) {
            const tag = el.tagName.toLowerCase();
            if (tag === "input" && (el.getAttribute("type") || "").toLowerCase() === "hidden") continue;
            if (!isVisible(el)) continue;

            const ariaLabel = (el.getAttribute("aria-label") || "").trim();
            const ariaLabelledBy = (el.getAttribute("aria-labelledby") || "").trim();
            const title = (el.getAttribute("title") || "").trim();
            const text = (el.innerText || el.textContent || "").trim();
            const id = el.getAttribute("id");
            const hasForLabel = id ? Boolean(document.querySelector(`label[for="${CSS.escape(id)}"]`)) : false;
            const hasWrapLabel = Boolean(el.closest("label"));
            const placeholder = (el.getAttribute("placeholder") || "").trim();
            const hasName = Boolean(ariaLabel || ariaLabelledBy || title || text || hasForLabel || hasWrapLabel || (tag === "input" && placeholder));

            if (!hasName) {
                unlabeled.push(`${tag}${id ? '#' + id : ''}`);
            }

            const isInlineProseLink = tag === "a" && Boolean(el.closest("p, li"));
            if (!isInlineProseLink) {
                const r = el.getBoundingClientRect();
                if (r.width < minTap - 0.5 || r.height < minTap - 0.5) {
                    smallTargets.push({
                        tag,
                        label: (text || ariaLabel || id || tag).slice(0, 24),
                        width: Number(r.width.toFixed(1)),
                        height: Number(r.height.toFixed(1)),
                        min_required: minTap,
                    });
                }
            }
        }
        if (unlabeled.length > 0) {
            violations.push({
                rule: "a11y-control-label",
                count: unlabeled.length,
                samples: unlabeled.slice(0, 5),
                message: `${unlabeled.length} interactive control(s) lack an accessible name.`,
            });
        }
        if (smallTargets.length > 0) {
            violations.push({
                rule: "a11y-tap-target",
                count: smallTargets.length,
                samples: smallTargets.slice(0, 5),
                message: `${smallTargets.length} control(s) below ${minTap}x${minTap}px tap target minimum at ${vw}px width.`,
            });
        }

        const tinyText = [];
        for (const el of Array.from(document.querySelectorAll("p, li, td"))) {
            if (!isVisible(el)) continue;
            const txt = (el.innerText || "").trim();
            if (!txt) continue;
            const fs = parseFloat(window.getComputedStyle(el).fontSize || "16");
            if (fs < 11.9) {
                tinyText.push({ tag: el.tagName.toLowerCase(), font_size_px: Number(fs.toFixed(1)), sample: txt.slice(0, 24) });
            }
        }
        if (tinyText.length > 0) {
            violations.push({
                rule: "a11y-body-font-floor",
                count: tinyText.length,
                samples: tinyText.slice(0, 5),
                message: `${tinyText.length} body text block(s) below 12px legibility floor.`,
            });
        }

        let hasReducedMotionCss = false;
        for (const sheet of Array.from(document.styleSheets)) {
            try {
                for (const rule of Array.from(sheet.cssRules || [])) {
                    if (rule.cssText && rule.cssText.includes("prefers-reduced-motion")) {
                        hasReducedMotionCss = true;
                        break;
                    }
                }
            } catch (_) {}
            if (hasReducedMotionCss) break;
        }
        const hasMainLandmark = Boolean(document.querySelector("main, [role='main']"));
        const hasH1 = Boolean(document.querySelector("h1"));

        a11y = {
            ok: violations.length === 0,
            viewport_width: vw,
            min_tap_target_px: minTap,
            has_main_landmark: hasMainLandmark,
            has_h1: hasH1,
            has_reduced_motion_css: hasReducedMotionCss,
            violation_count: violations.length,
            violations,
        };
    }

    return {
        scrollW,
        scrollH,
        overflow_x_px: Math.max(0, scrollW - vw),
        overflow_y_px: Math.max(0, scrollH - vh),
        leaf_text_count: leafBoxes.length,
        out_of_bounds_count: outOfBounds.length,
        out_of_bounds: outOfBounds.slice(0, 8),
        has_visual_surface: hasCanvasOrSvg,
        boxes: leafBoxes,
        a11y,
    };
}"""


def _check_rbush_overlaps(boxes: list[dict[str, Any]]) -> dict[str, Any]:
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as tf:
        json.dump(boxes, tf)
        boxes_tmp = Path(tf.name)
    try:
        return call_lib_bridge("rbush-overlap", str(boxes_tmp), check=False)
    finally:
        boxes_tmp.unlink(missing_ok=True)


_READY_TIMEOUT_MS = 15_000


def _wait_for_render(page) -> None:
    """Wait for an opted-in renderer, otherwise settle fonts and layout after load."""
    uses_signal = page.evaluate("""() => '__DSTACK_READY__' in window ||
        Array.from(document.scripts).some(s => !s.src && s.textContent.includes('__DSTACK_READY__'))""")
    if uses_signal:
        page.wait_for_function("window.__DSTACK_READY__ === true", timeout=_READY_TIMEOUT_MS)
    page.wait_for_function("document.fonts.status === 'loaded'", timeout=_READY_TIMEOUT_MS)
    page.evaluate("() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => done())))")


def run_dom_audit(
    html_path: str | Path,
    *,
    out_png: str | Path | None = None,
    viewport: tuple[int, int] = (1200, 1600),
    serve_root: str | Path | None = None,
    responsive: bool = False,
    check_a11y: bool = False,
) -> dict[str, Any]:
    """Render HTML via Playwright, collect leaf text boxes, check rbush 0-overlaps, overflow, responsive sweep, and a11y."""
    from playwright.sync_api import TimeoutError as PlaywrightTimeout
    from playwright.sync_api import sync_playwright

    hp = Path(html_path).resolve()
    if not hp.is_file():
        raise FileNotFoundError(f"HTML file not found: {hp}")

    root = Path(serve_root).resolve() if serve_root else hp.parent
    rel_url = quote(hp.relative_to(root).as_posix())

    vw, vh = int(viewport[0]), int(viewport[1])
    png_path = Path(out_png) if out_png else hp.with_suffix(".png")
    png_path.parent.mkdir(parents=True, exist_ok=True)

    rt_dir = get_runtime_dir()
    handler = _make_runtime_handler(root, rt_dir)
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    srv = threading.Thread(target=httpd.serve_forever, daemon=True)
    srv.start()

    target_viewports: list[tuple[int, int]] = list(RESPONSIVE_VIEWPORTS) if responsive else [(vw, vh)]
    allow_vertical_scroll = bool(responsive)
    sweep_reports: list[dict[str, Any]] = []

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                args=[
                    "--use-gl=angle",
                    "--use-angle=swiftshader",
                    "--enable-unsafe-swiftshader",
                    "--ignore-gpu-blocklist",
                    "--no-sandbox",
                ]
            )
            for idx_vp, (cur_w, cur_h) in enumerate(target_viewports):
                c_errors: list[str] = []
                p_errors: list[str] = []
                page = browser.new_page(viewport={"width": cur_w, "height": cur_h}, device_scale_factor=1)
                page.on("pageerror", lambda err, buf=p_errors: buf.append(str(err)))
                page.on(
                    "console",
                    lambda msg, buf=c_errors: buf.append(msg.text) if msg.type == "error" else None,
                )

                page.goto(f"http://127.0.0.1:{port}/{rel_url}", wait_until="load", timeout=45000)
                try:
                    _wait_for_render(page)
                except PlaywrightTimeout:
                    p_errors.append("Render timed out waiting for window.__DSTACK_READY__ or document fonts.")

                stats = page.evaluate(_DOM_EVAL_JS, [cur_w, cur_h, bool(check_a11y), allow_vertical_scroll])

                if responsive:
                    shot_path = (
                        png_path
                        if idx_vp == 0
                        else png_path.with_name(f"{png_path.stem}_{cur_w}{png_path.suffix}")
                    )
                else:
                    shot_path = png_path
                page.screenshot(path=str(shot_path), full_page=False, animations="disabled")
                page.close()

                rb = _check_rbush_overlaps(stats.get("boxes", []))
                overlap_count = int(rb.get("overlap_count", 0))
                if responsive:
                    overflow_ok = stats.get("overflow_x_px", 0) <= 2
                else:
                    overflow_ok = (stats.get("overflow_x_px", 0) <= 2) and (stats.get("overflow_y_px", 0) <= 2)
                oob_ok = int(stats.get("out_of_bounds_count", 0)) == 0
                errors_ok = (len(c_errors) == 0) and (len(p_errors) == 0)
                surface_ok = (
                    bool(stats.get("has_visual_surface")) or (int(stats.get("leaf_text_count", 0)) > 0)
                    if (responsive or check_a11y)
                    else bool(stats.get("has_visual_surface"))
                )
                a11y_data = stats.get("a11y")
                a11y_ok = True if not check_a11y else bool(a11y_data and a11y_data.get("ok"))

                vp_ok = errors_ok and overflow_ok and oob_ok and (overlap_count == 0) and surface_ok and a11y_ok
                sweep_reports.append({
                    "ok": vp_ok,
                    "viewport": [cur_w, cur_h],
                    "out_png": str(shot_path),
                    "console_errors": c_errors,
                    "page_errors": p_errors,
                    "overflow_x_px": stats.get("overflow_x_px", 0),
                    "overflow_y_px": stats.get("overflow_y_px", 0),
                    "overflow_ok": overflow_ok,
                    "out_of_bounds_count": stats.get("out_of_bounds_count", 0),
                    "out_of_bounds": stats.get("out_of_bounds", []),
                    "leaf_text_count": stats.get("leaf_text_count", 0),
                    "overlap_count": overlap_count,
                    "overlaps": rb.get("overlaps", []),
                    "has_visual_surface": bool(stats.get("has_visual_surface")),
                    "a11y": a11y_data,
                })
            browser.close()
    finally:
        httpd.shutdown()
        httpd.server_close()
        srv.join()

    primary = sweep_reports[0]
    overall_ok = all(r["ok"] for r in sweep_reports)

    out: dict[str, Any] = {
        "ok": overall_ok,
        "command": "dom-audit",
        "html": str(hp),
        "out_png": primary["out_png"],
        "viewport": primary["viewport"],
        "console_errors": primary["console_errors"],
        "page_errors": primary["page_errors"],
        "overflow_x_px": primary["overflow_x_px"],
        "overflow_y_px": primary["overflow_y_px"],
        "overflow_ok": all(r["overflow_ok"] for r in sweep_reports),
        "out_of_bounds_count": sum(r["out_of_bounds_count"] for r in sweep_reports),
        "out_of_bounds": primary["out_of_bounds"],
        "leaf_text_count": primary["leaf_text_count"],
        "overlap_count": sum(r["overlap_count"] for r in sweep_reports),
        "overlaps": primary["overlaps"],
    }
    if responsive:
        out["responsive"] = True
        out["responsive_viewports"] = sweep_reports
    if check_a11y:
        all_a11y_violations: list[dict[str, Any]] = []
        for r in sweep_reports:
            if r["a11y"] and r["a11y"].get("violations"):
                for v in r["a11y"]["violations"]:
                    all_a11y_violations.append({"viewport": r["viewport"], **v})
        out["a11y"] = {
            "ok": len(all_a11y_violations) == 0,
            "violation_count": len(all_a11y_violations),
            "violations": all_a11y_violations,
            "primary": primary["a11y"],
        }
    return out
