#!/usr/bin/env python3
"""Open a page in Chromium at several widths and measure its layout, contrast and accessibility."""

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

_DOM_EVAL_JS = r"""([vw, vh, checkA11y, allowVerticalScroll, checkCraft]) => {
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

    const isVisible = (el) => {
        const st = window.getComputedStyle(el);
        if (st.display === "none" || st.visibility === "hidden" || parseFloat(st.opacity) === 0) return false;
        const r = el.getBoundingClientRect();
        return r.width > 0 && r.height > 0;
    };

    let a11y = null;
    if (checkA11y) {
        const violations = [];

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

    let craft = null;
    if (checkCraft) {
        const craftViolations = [];
        const measureCanvas = document.createElement("canvas");
        const mCtx = measureCanvas.getContext("2d");

        const parseRgba = (raw) => {
            if (!raw) return null;
            const m = raw.match(/rgba?\(\s*([\d.]+)\s*[,\s]\s*([\d.]+)\s*[,\s]\s*([\d.]+)(?:\s*[,/]\s*([\d.]+))?\s*\)/i);
            if (!m) return null;
            return {
                r: Number(m[1]),
                g: Number(m[2]),
                b: Number(m[3]),
                a: m[4] === undefined ? 1 : Number(m[4]),
            };
        };

        const compositeOver = (fg, bg) => {
            const a = fg.a;
            return {
                r: fg.r * a + bg.r * (1 - a),
                g: fg.g * a + bg.g * (1 - a),
                b: fg.b * a + bg.b * (1 - a),
                a: 1,
            };
        };

        const relLuma = (c) => {
            const lin = (v) => {
                const s = v / 255;
                return s <= 0.04045 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
            };
            return 0.2126 * lin(c.r) + 0.7152 * lin(c.g) + 0.0722 * lin(c.b);
        };

        const wcagRatio = (c1, c2) => {
            const l1 = relLuma(c1);
            const l2 = relLuma(c2);
            return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
        };

        const effectiveBg = (el) => {
            const layers = [];
            let cur = el;
            while (cur && cur.nodeType === 1) {
                const bg = parseRgba(window.getComputedStyle(cur).backgroundColor);
                if (bg && bg.a > 0.01) {
                    layers.push(bg);
                    if (bg.a >= 0.999) break;
                }
                cur = cur.parentElement;
            }
            let base = { r: 255, g: 255, b: 255, a: 1 };
            for (let i = layers.length - 1; i >= 0; i--) {
                base = compositeOver(layers[i], base);
            }
            return base;
        };

        // 1. Robert Bringhurst: prose measure (<= 88ch) and body leading (1.25 - 2.15)
        const wideProse = [];
        const badLeading = [];
        for (const p of Array.from(document.querySelectorAll("p"))) {
            if (!isVisible(p)) continue;
            const txt = (p.innerText || "").trim();
            if (txt.length < 90) continue;
            const st = window.getComputedStyle(p);
            const r = p.getBoundingClientRect();
            const fs = parseFloat(st.fontSize || "16");
            if (r.height < fs * 1.9) continue;
            if (txt.length >= 120) {
                let chW = fs * 0.52;
                if (mCtx) {
                    mCtx.font = st.font || `${fs}px sans-serif`;
                    const measured = mCtx.measureText("0").width;
                    if (measured > 2) chW = measured;
                }
                const estCh = r.width / chW;
                if (estCh > 88) {
                    wideProse.push({ est_ch: Number(estCh.toFixed(1)), width_px: Number(r.width.toFixed(1)), sample: txt.slice(0, 32) });
                }
            }
            const lh = parseFloat(st.lineHeight);
            if (Number.isFinite(lh) && fs > 0) {
                const ratio = lh / fs;
                if (ratio < 1.25 || ratio > 2.15) {
                    badLeading.push({ leading_ratio: Number(ratio.toFixed(2)), font_size_px: Number(fs.toFixed(1)), sample: txt.slice(0, 32) });
                }
            }
        }
        if (wideProse.length > 0) {
            craftViolations.push({
                rule: "craft-measure",
                lineage: "Bringhurst / Stripe",
                count: wideProse.length,
                samples: wideProse.slice(0, 5),
                message: `${wideProse.length} prose paragraph(s) exceed 88ch desktop reading measure.`,
            });
        }
        if (badLeading.length > 0) {
            craftViolations.push({
                rule: "craft-leading",
                lineage: "Bringhurst",
                count: badLeading.length,
                samples: badLeading.slice(0, 5),
                message: `${badLeading.length} prose paragraph(s) have line-height ratio outside 1.25-2.15.`,
            });
        }

        // 2. Bringhurst / SBB / Bloomberg: tabular-nums on numeric cells & [data-numeric]
        const nonTabular = [];
        const numRe = /^[\s+\-$€£¥%.,:\d/()]+$/;
        for (const el of Array.from(document.querySelectorAll("td, [data-numeric]"))) {
            if (!isVisible(el)) continue;
            const txt = (el.innerText || "").trim();
            if (!txt) continue;
            const isExplicit = el.hasAttribute("data-numeric");
            const digitCount = (txt.match(/\d/g) || []).length;
            if (!isExplicit && !(digitCount >= 2 && numRe.test(txt))) continue;
            const st = window.getComputedStyle(el);
            const fvn = (st.fontVariantNumeric || "").toLowerCase();
            const ffs = (st.fontFeatureSettings || "").toLowerCase();
            const ff = (st.fontFamily || "").toLowerCase();
            const isMono = /\b(?:mono|monospace|menlo|consolas|courier|sf mono|jetbrains)\b/.test(ff);
            if (!fvn.includes("tabular-nums") && !ffs.includes("tnum") && !isMono) {
                nonTabular.push({ tag: el.tagName.toLowerCase(), sample: txt.slice(0, 24) });
            }
        }
        if (nonTabular.length > 0) {
            craftViolations.push({
                rule: "craft-tabular-nums",
                lineage: "Bringhurst / SBB / Bloomberg",
                count: nonTabular.length,
                samples: nonTabular.slice(0, 5),
                message: `${nonTabular.length} numeric cell(s) lack font-variant-numeric: tabular-nums (or monospace).`,
            });
        }

        // 3. Emil Kowalski / WWDC 2018: UI transition ceiling, no ease-in, no layout animation, no scale(0)
        const slowUiMotion = [];
        const easeInUiMotion = [];
        const layoutAnimated = [];
        const layoutProps = new Set(["width", "height", "top", "left", "right", "bottom", "margin", "margin-top", "margin-left", "padding", "padding-top", "padding-left"]);
        const uiTargets = Array.from(document.querySelectorAll("button, a[href], input, select, textarea, [role='button'], [role='menuitem'], [role='option'], [popover], dialog"));
        for (const el of uiTargets) {
            if (!isVisible(el)) continue;
            if (el.getAttribute("data-cinema-motion") === "true" || el.closest("[data-cinema-motion='true']")) continue;
            const st = window.getComputedStyle(el);
            const props = (st.transitionProperty || "none").split(",").map(s => s.trim().toLowerCase());
            const durs = (st.transitionDuration || "0s").split(",").map(s => {
                const v = parseFloat(s);
                return s.trim().endsWith("ms") ? v : v * 1000;
            });
            const timings = (st.transitionTimingFunction || "").split(",").map(s => s.trim().toLowerCase());
            const label = (el.innerText || el.getAttribute("aria-label") || el.tagName).trim().slice(0, 24);
            for (let i = 0; i < props.length; i++) {
                const prop = props[i];
                const dur = durs[i % durs.length] || 0;
                const timing = timings[i % timings.length] || "";
                if (prop === "none" || dur <= 0) continue;
                if (dur > 400) {
                    slowUiMotion.push({ tag: el.tagName.toLowerCase(), label, property: prop, duration_ms: Math.round(dur) });
                }
                if (timing === "ease-in" || timing === "cubic-bezier(0.42, 0, 1, 1)") {
                    easeInUiMotion.push({ tag: el.tagName.toLowerCase(), label, property: prop, timing });
                }
                if (layoutProps.has(prop)) {
                    layoutAnimated.push({ tag: el.tagName.toLowerCase(), label, property: prop });
                }
            }
        }

        const scaleZeroRules = [];
        let hasFocusVisibleCss = false;
        let hasReducedMotionCss = false;
        let focusOutlineStripped = false;
        const scaleZeroRe = /(?:\bscale(?:3d)?\(\s*0(?:\s*,\s*0)*\s*\)|\bscale\s*:\s*0(?:\s|;|$))/i;
        const walkRules = (rules) => {
            for (const rule of Array.from(rules || [])) {
                const text = rule.cssText || "";
                if (text.includes("prefers-reduced-motion")) hasReducedMotionCss = true;
                if (rule.selectorText && rule.selectorText.includes(":focus-visible")) hasFocusVisibleCss = true;
                if (rule.selectorText && /:focus\b/.test(rule.selectorText) && !rule.selectorText.includes(":focus-visible")) {
                    const outVal = (rule.style && rule.style.outline) || "";
                    const outStyle = (rule.style && rule.style.outlineStyle) || "";
                    if (outVal === "none" || outVal === "0" || outVal === "0px" || outStyle === "none") {
                        focusOutlineStripped = true;
                    }
                }
                if (scaleZeroRe.test(text) && !text.includes("data-cinema-motion")) {
                    scaleZeroRules.push((rule.selectorText || rule.name || text).slice(0, 48));
                }
                if (rule.cssRules && rule.cssRules.length) walkRules(rule.cssRules);
            }
        };
        for (const sheet of Array.from(document.styleSheets)) {
            try { walkRules(sheet.cssRules); } catch (_) {}
        }

        if (slowUiMotion.length > 0) {
            craftViolations.push({
                rule: "craft-motion-duration",
                lineage: "Emil Kowalski / Linear",
                count: slowUiMotion.length,
                samples: slowUiMotion.slice(0, 5),
                message: `${slowUiMotion.length} UI transition(s) exceed 400ms perceived-speed ceiling.`,
            });
        }
        if (easeInUiMotion.length > 0) {
            craftViolations.push({
                rule: "craft-motion-ease-in",
                lineage: "Emil Kowalski",
                count: easeInUiMotion.length,
                samples: easeInUiMotion.slice(0, 5),
                message: `${easeInUiMotion.length} UI transition(s) use sluggish ease-in timing instead of ease-out.`,
            });
        }
        if (layoutAnimated.length > 0) {
            craftViolations.push({
                rule: "craft-layout-animation",
                lineage: "Emil Kowalski / Modern Web",
                count: layoutAnimated.length,
                samples: layoutAnimated.slice(0, 5),
                message: `${layoutAnimated.length} UI transition(s) animate layout properties instead of transform/opacity/clip-path.`,
            });
        }
        if (scaleZeroRules.length > 0) {
            craftViolations.push({
                rule: "craft-scale-zero",
                lineage: "Emil Kowalski / WWDC 2018",
                count: scaleZeroRules.length,
                samples: scaleZeroRules.slice(0, 5),
                message: `${scaleZeroRules.length} CSS rule(s) animate from scale(0); start popovers/dialogs from 0.95-0.97 instead.`,
            });
        }
        if (focusOutlineStripped && !hasFocusVisibleCss) {
            craftViolations.push({
                rule: "craft-focus-stripped",
                lineage: "Linear / Don Norman / Apple HIG",
                count: 1,
                samples: [":focus { outline: none } without :focus-visible replacement"],
                message: "Focus outline stripped on :focus without a :focus-visible replacement ring.",
            });
        }

        // 4. Refactoring UI / Dieter Rams: detect >= 3 nested visible bordered boxes (border soup)
        const hasVisibleBorder = (el) => {
            const st = window.getComputedStyle(el);
            const sides = [
                parseFloat(st.borderTopWidth),
                parseFloat(st.borderRightWidth),
                parseFloat(st.borderBottomWidth),
                parseFloat(st.borderLeftWidth),
            ];
            if (!sides.every(w => w >= 0.75)) return false;
            const c = parseRgba(st.borderTopColor);
            return Boolean(c && c.a > 0.05);
        };
        let maxBorderNesting = 0;
        const borderSoupSamples = [];
        for (const el of Array.from(document.querySelectorAll("div, section, article, aside, fieldset, li"))) {
            if (!isVisible(el) || !hasVisibleBorder(el)) continue;
            let depth = 1;
            let anc = el.parentElement;
            while (anc && anc !== document.body) {
                const atag = anc.tagName.toLowerCase();
                if (["div", "section", "article", "aside", "fieldset", "li"].includes(atag) && hasVisibleBorder(anc)) {
                    depth++;
                }
                anc = anc.parentElement;
            }
            if (depth > maxBorderNesting) maxBorderNesting = depth;
            if (depth >= 3 && borderSoupSamples.length < 5) {
                borderSoupSamples.push({ tag: el.tagName.toLowerCase(), className: (el.className || "").toString().slice(0, 32), depth });
            }
        }
        if (maxBorderNesting >= 3) {
            craftViolations.push({
                rule: "craft-border-soup",
                lineage: "Refactoring UI / Dieter Rams / Tufte",
                count: borderSoupSamples.length,
                samples: borderSoupSamples,
                message: `Detected ${maxBorderNesting} nested bordered containers; use spacing/alignment instead of box-on-box borders.`,
            });
        }

        // 5. Don Norman / Apple HIG / Steve Krug: non-semantic clickable div/span lacking keyboard semantics
        const badClickables = [];
        for (const el of Array.from(document.querySelectorAll("div, span"))) {
            if (!isVisible(el)) continue;
            const st = window.getComputedStyle(el);
            const parentSt = el.parentElement ? window.getComputedStyle(el.parentElement) : null;
            const hasInlineClick = el.hasAttribute("onclick");
            const ownPointer = st.cursor === "pointer" && (!parentSt || parentSt.cursor !== "pointer");
            if (!hasInlineClick && !ownPointer) continue;
            if (el.closest("a, button, label, summary, [role='button'], [role='option'], [role='menuitem'], [role='tab'], [role='slider']")) continue;
            const hasKeyboard = el.hasAttribute("tabindex") && el.hasAttribute("role");
            if (!hasKeyboard) {
                badClickables.push({ tag: el.tagName.toLowerCase(), sample: (el.innerText || "").trim().slice(0, 24) });
            }
        }
        if (badClickables.length > 0) {
            craftViolations.push({
                rule: "craft-clickable-nonsemantic",
                lineage: "Don Norman / Apple HIG / Steve Krug",
                count: badClickables.length,
                samples: badClickables.slice(0, 5),
                message: `${badClickables.length} clickable div/span element(s) lack semantic <button>/<a> or role+tabindex.`,
            });
        }

        // 6. Josef Albers relational ground + WCAG 2.1 computed contrast check
        const lowContrast = [];
        let checkedContrastCount = 0;
        const contrastTargets = Array.from(document.querySelectorAll("h1, h2, h3, p, button, a[href], td, th, label"));
        for (const el of contrastTargets) {
            if (checkedContrastCount >= 40) break;
            if (!isVisible(el)) continue;
            const txt = (el.innerText || "").trim();
            if (!txt) continue;
            const st = window.getComputedStyle(el);
            const fgRaw = parseRgba(st.color);
            if (!fgRaw) continue;
            const bg = effectiveBg(el);
            const fg = fgRaw.a < 0.999 ? compositeOver(fgRaw, bg) : fgRaw;
            const ratio = wcagRatio(fg, bg);
            const fs = parseFloat(st.fontSize || "16");
            const fw = parseInt(st.fontWeight || "400", 10) || 400;
            const isLarge = fs >= 24 || (fs >= 18.66 && fw >= 700);
            const minRatio = isLarge ? 3.0 : 4.5;
            checkedContrastCount++;
            if (ratio < minRatio - 0.05) {
                lowContrast.push({
                    tag: el.tagName.toLowerCase(),
                    ratio: Number(ratio.toFixed(2)),
                    required: minRatio,
                    sample: txt.slice(0, 24),
                });
            }
        }
        if (lowContrast.length > 0) {
            craftViolations.push({
                rule: "craft-computed-contrast",
                lineage: "Josef Albers / WCAG 2.1",
                count: lowContrast.length,
                samples: lowContrast.slice(0, 5),
                message: `${lowContrast.length} text element(s) fail relational foreground-on-ground WCAG contrast.`,
            });
        }

        const fontFamilies = new Set();
        const fontSizes = new Set();
        for (const el of Array.from(document.querySelectorAll("h1, h2, h3, p, button, td, li"))) {
            if (!isVisible(el)) continue;
            const st = window.getComputedStyle(el);
            const fam = (st.fontFamily || "").split(",")[0].trim().replace(/['"]/g, "");
            if (fam) fontFamilies.add(fam);
            fontSizes.add(Math.round(parseFloat(st.fontSize || "16")));
        }

        craft = {
            ok: craftViolations.length === 0,
            viewport_width: vw,
            violation_count: craftViolations.length,
            violations: craftViolations,
            telemetry: {
                font_family_count: fontFamilies.size,
                distinct_font_sizes: fontSizes.size,
                has_focus_visible_css: hasFocusVisibleCss,
                has_reduced_motion_css: hasReducedMotionCss,
                has_kbd_hints: Boolean(document.querySelector("kbd")),
                has_dialog_element: Boolean(document.querySelector("dialog")),
                max_border_nesting: maxBorderNesting,
                checked_contrast_count: checkedContrastCount,
            },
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
        craft,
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
    check_craft: bool = False,
) -> dict[str, Any]:
    """Render HTML via Playwright, collect leaf text boxes, check rbush 0-overlaps, overflow, responsive sweep, a11y, and craft sensibilities."""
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

                stats = page.evaluate(
                    _DOM_EVAL_JS,
                    [cur_w, cur_h, bool(check_a11y), allow_vertical_scroll, bool(check_craft)],
                )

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
                    if (responsive or check_a11y or check_craft)
                    else bool(stats.get("has_visual_surface"))
                )
                a11y_data = stats.get("a11y")
                a11y_ok = True if not check_a11y else bool(a11y_data and a11y_data.get("ok"))
                craft_data = stats.get("craft")
                craft_ok = True if not check_craft else bool(craft_data and craft_data.get("ok"))

                vp_ok = (
                    errors_ok
                    and overflow_ok
                    and oob_ok
                    and (overlap_count == 0)
                    and surface_ok
                    and a11y_ok
                    and craft_ok
                )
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
                    "craft": craft_data,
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
    if check_craft:
        all_craft_violations: list[dict[str, Any]] = []
        for r in sweep_reports:
            if r["craft"] and r["craft"].get("violations"):
                for v in r["craft"]["violations"]:
                    all_craft_violations.append({"viewport": r["viewport"], **v})
        out["craft"] = {
            "ok": len(all_craft_violations) == 0,
            "violation_count": len(all_craft_violations),
            "violations": all_craft_violations,
            "telemetry": primary["craft"]["telemetry"] if primary["craft"] else {},
            "primary": primary["craft"],
        }
    return out
