// Runs inside the audited page, after it has settled. dstack_tooling.run_dom_audit calls it once per width.
// It returns, for each broken rule, how many elements break it and up to three of them.
({ width: vw, height: vh, fitHeight, a11y, craft }) => {
    const root = document.documentElement;
    const body = document.body;
    const css = (el) => getComputedStyle(el);
    const px = (value) => Math.round(value);
    const found = {};

    // --- Naming an element --------------------------------------------------------------------------------

    const only = (selector, el) => {
        const matches = document.querySelectorAll(selector);
        return matches.length === 1 && matches[0] === el;
    };
    const selectorFor = (el) => {
        let path = "";
        for (let node = el; node; node = node.parentElement) {
            const id = node.id && `#${CSS.escape(node.id)}`;
            if (id && only(id, node)) return path ? `${id} > ${path}` : id;
            let part = CSS.escape(node.localName) + [...node.classList].slice(0, 2).map((c) => `.${CSS.escape(c)}`).join("");
            const siblings = node.parentElement ? [...node.parentElement.children] : [node];
            if (siblings.filter((other) => other.matches(part)).length > 1) {
                part += `:nth-of-type(${siblings.filter((other) => other.localName === node.localName).indexOf(node) + 1})`;
            }
            path = path ? `${part} > ${path}` : part;
            if (only(path, el)) break;
        }
        return path;
    };
    const excerpt = (el) => {
        const text = el.innerText || el.textContent || el.getAttribute("aria-label") || el.getAttribute("alt") || "";
        return text.trim().split(/\s+/).slice(0, 6).join(" ").slice(0, 40);
    };
    const report = (rule, el, measured) => {
        const entry = (found[rule] ||= { count: 0, samples: [] });
        entry.count++;
        if (entry.samples.length < 3) {
            const where = el ? { selector: selectorFor(el), text: excerpt(el) } : {};
            entry.samples.push({ ...where, found: typeof measured === "function" ? measured() : measured });
        }
    };

    // --- What can be seen ---------------------------------------------------------------------------------

    const visible = (el) => {
        while (el && css(el).display === "contents") el = el.parentElement;
        return !el || el.checkVisibility({ opacityProperty: true, visibilityProperty: true });
    };
    const hasBox = (el) => {
        const r = el.getBoundingClientRect();
        return visible(el) && r.width > 0 && r.height > 0;
    };

    // overflow on <html> (or, if <html> has none, on <body>) belongs to the page itself.
    const rootHasOverflow = css(root).overflowX !== "visible" || css(root).overflowY !== "visible";
    const pageStyle = css(rootHasOverflow || !body ? root : body);
    const locked = (value) => value === "hidden" || value === "clip";
    const scrollsX = !locked(pageStyle.overflowX);
    const scrollsY = !locked(pageStyle.overflowY);
    const rtl = css(root).direction === "rtl";
    const reachW = scrollsX ? root.scrollWidth : root.clientWidth;
    const reachH = scrollsY ? Math.max(root.scrollHeight, vh) : vh;
    const pageBox = () => {
        const left = (rtl ? root.clientWidth - reachW : 0) - scrollX;
        return { l: left, t: -scrollY, r: left + reachW, b: reachH - scrollY };
    };

    const holdsFixed = (s) =>
        s.transform !== "none" || s.translate !== "none" || s.scale !== "none" || s.rotate !== "none" ||
        s.perspective !== "none" || s.filter !== "none" || s.backdropFilter !== "none" ||
        /paint|layout|strict|content/.test(s.contain) || /transform|perspective|filter/.test(s.willChange);
    // Overflow clips along containing blocks, not along the DOM: an absolute box can escape its parent.
    const containingBlock = (el, s) => {
        if (s.position !== "fixed" && s.position !== "absolute") return el.parentElement;
        for (let node = el.parentElement; node; node = node.parentElement) {
            const t = css(node);
            if (holdsFixed(t) || (s.position === "absolute" && t.position !== "static")) return node;
        }
        return null;
    };
    const innerBox = (el) => {
        const r = el.getBoundingClientRect();
        if (!(el instanceof HTMLElement)) return { l: r.left, t: r.top, r: r.right, b: r.bottom, sx: 1, sy: 1 };
        const sx = el.offsetWidth ? r.width / el.offsetWidth : 1;
        const sy = el.offsetHeight ? r.height / el.offsetHeight : 1;
        const l = r.left + el.clientLeft * sx;
        const t = r.top + el.clientTop * sy;
        return { l, t, r: l + el.clientWidth * sx, b: t + el.clientHeight * sy, sx, sy };
    };

    const animating = new Set(
        document.getAnimations().filter((a) => a.playState === "running").map((a) => a.effect?.target),
    );
    const between = (el, stop) => {
        const chain = [];
        for (let node = el; node && node !== stop && node !== root; node = node.parentElement) chain.push(node);
        return chain;
    };
    const moving = (el, stop) => between(el, stop).some((node) => animating.has(node));
    const turned = (el) =>
        between(el, null).some((node) => {
            const s = css(node);
            return s.rotate !== "none" || !/^(none|matrix\([^,]+, 0, 0, )/.test(s.transform);
        });
    const movement = /transform|translate|left|right|top|bottom|margin/;
    // Does something between the text and the box that clips it move content around, as a carousel or drawer does?
    const shifted = (el, stop) =>
        between(el, stop).some((node) => {
            const s = css(node);
            if (node.matches('[aria-roledescription="carousel"], [aria-roledescription="slide"]')) return true;
            if (s.translate !== "none") return true;
            if (s.transform !== "none") {
                const still = /^matrix\(1, 0, 0, 1, 0, 0\)$/.test(s.transform);
                if (!still || (node.children.length > 1 && node.scrollWidth > (stop || root).clientWidth + 2)) return true;
            }
            const timed = s.transitionDuration.split(",").some((d) => parseFloat(d) > 0);
            const floating = s.position === "absolute" || s.position === "fixed";
            return timed && (movement.test(s.transitionProperty) || (floating && s.transitionProperty === "all"));
        });
    const slideTrack = (el, stop) =>
        between(el, stop).slice(1).some((node) =>
            node.children.length > 1 && node.scrollWidth > (stop || root).clientWidth + 2 && shifted(node, node.parentElement));
    // Text for screen readers and closed menus are often clipped until nothing is left to see.
    const nothingLeft = (el) => {
        const s = css(el);
        if (s.clip?.startsWith("rect") && (s.position === "absolute" || s.position === "fixed")) {
            const [top, right, bottom, left] = s.clip.match(/-?[\d.]+|auto/g).map(Number);
            if (bottom - top < 2 || right - left < 2) return true;
        }
        const [, shape, values] = /^(\w+)\(([^()]*)\)/.exec(s.clipPath) || []; // not with calc() and the like
        if (shape === "inset") {
            const share = (value, size) => (value.endsWith("%") ? parseFloat(value) / 100 : parseFloat(value) / size);
            const [top, right = top, bottom = top, left = right] = values.split(" round ")[0].split(" ");
            return share(top, el.offsetHeight) + share(bottom, el.offsetHeight) >= 1 ||
                share(left, el.offsetWidth) + share(right, el.offsetWidth) >= 1;
        }
        if (shape === "polygon") {
            const points = values.replace(/^\w+, /, "").split(", ").map((point) => point.split(" "));
            return [0, 1].some((axis) => points.every((point) => point[axis] === points[0][axis]));
        }
        return /^(circle|ellipse)$/.test(shape) && parseFloat(values) === 0;
    };
    const clipped = new Map();
    const clippedAway = (el) => {
        if (!el || el === root) return false;
        if (!clipped.has(el)) clipped.set(el, nothingLeft(el) || clippedAway(el.parentElement));
        return clipped.get(el);
    };
    const hiddenFromReaders = (el) => Boolean(el.closest('[aria-hidden="true"], [inert]'));
    const foldedAway = (el, stop) =>
        [...between(el, stop), stop].some(
            (node) => node?.id && document.querySelector(`[aria-controls~="${CSS.escape(node.id)}"][aria-expanded="false"]`),
        );
    // A skip link is off screen until it has the focus. Give it the focus and look again.
    const shownOnFocus = (el) => {
        const target = el.closest("a[href], button, input, select, textarea, [tabindex]");
        if (!target) return false;
        const before = document.activeElement;
        const settle = () => target.getAnimations({ subtree: true }).forEach((a) => { try { a.finish(); } catch {} });
        target.focus({ preventScroll: true });
        settle();
        const r = target.getBoundingClientRect();
        const shown = document.activeElement === target && r.left >= -4 && r.top >= -4 && r.right <= vw + 4 && r.bottom <= vh + 4;
        target.blur();
        before?.focus?.({ preventScroll: true });
        settle();
        return shown;
    };

    const AXES = [
        { lo: "l", hi: "r", size: "sx", overflow: "overflowX", scroll: "scrollLeft", full: "scrollWidth", sides: ["left", "right"] },
        { lo: "t", hi: "b", size: "sy", overflow: "overflowY", scroll: "scrollTop", full: "scrollHeight", sides: ["top", "bottom"] },
    ];

    // The namespace matters in a .svg document, where a plain createElement does not make a canvas.
    const canvas = document.createElementNS("http://www.w3.org/1999/xhtml", "canvas");
    const pen = canvas.getContext("2d", { willReadFrequently: true });

    // How much of a line is empty above and below its letters, and the size of the letters. In some fonts a third of
    // the line is empty. Browsers report letters in whole pixels up to 256px, and in coarser steps beyond.
    const emptyAround = (source, line) => {
        const el = source.parentElement;
        const s = css(el);
        // The box of an SVG text can hold several lines, and turned text has its empty part elsewhere.
        const upright = source.nodeType === Node.TEXT_NODE && s.writingMode === "horizontal-tb" && !turned(el);
        if (!upright) return { above: 0, below: 0, size: 0 };
        const one = document.createRange();
        let letters = "";
        for (let i = 0; i < source.length; i++) {
            one.setStart(source, i);
            one.setEnd(source, i + 1);
            if (Math.abs(one.getBoundingClientRect().top - line.top) < 1) letters += source.data[i];
        }
        const upper = letters.toUpperCase();
        const drawn = { uppercase: upper, capitalize: letters + upper, lowercase: letters.toLowerCase() }[s.textTransform];
        pen.font = `${s.fontStyle} ${s.fontWeight} 256px ${s.fontFamily}`;
        const m = pen.measureText(drawn ?? letters);
        const scale = line.height / (m.fontBoundingBoxAscent + m.fontBoundingBoxDescent);
        return {
            above: (m.fontBoundingBoxAscent - m.actualBoundingBoxAscent) * scale,
            below: (m.fontBoundingBoxDescent - m.actualBoundingBoxDescent) * scale,
            size: 256 * scale,
        };
    };

    // Follow one line of text outward. `cut` is what the reader can never see, `parked` marks text that is
    // hidden on purpose, and `shown` is the part that is on the page now.
    const place = (el, rect, source) => {
        if (clippedAway(el)) return { parked: true };
        const box = { l: rect.left, t: rect.top, r: rect.right, b: rect.bottom };
        const line = { ...box }; // moves with `box`, but keeps what other boxes have cut
        const shown = { ...box };
        let cut = null;
        let pinned = false;
        const clipShown = (to, axis) => {
            shown[axis.lo] = Math.max(shown[axis.lo], to[axis.lo]);
            shown[axis.hi] = Math.min(shown[axis.hi], to[axis.hi]);
        };
        // Returns false when the text is hidden on purpose.
        const judge = (axis, limit, by) => {
            const size = box[axis.hi] - box[axis.lo];
            let before = Math.max(0, limit[axis.lo] - box[axis.lo]);
            let after = Math.max(0, box[axis.hi] - limit[axis.hi]);
            let lost = Math.min(size, before + after);
            const gone = lost >= size - 0.5;
            // A line box is taller than its letters, so a small vertical trim hides nothing.
            const slack = axis.lo === "l" ? 4 : Math.max(4, size * 0.25);
            if (lost <= slack && !gone) return true;
            if (axis.lo === "t" && !gone && source) {
                const empty = emptyAround(source, rect);
                before = Math.max(0, limit.t - Math.max(box.t, line.t + empty.above));
                after = Math.max(0, Math.min(box.b, line.b - empty.below) - limit.b);
                lost = before + after;
                // Round letters reach up to 3% beyond the flat ones, and every browser rounds by up to a pixel.
                if (lost <= 1 + empty.size * 0.03) return true;
            }
            if (el.closest('[data-decorative="true"]') || moving(el, by)) return !gone;
            if (by) {
                const s = css(by);
                // A box folded to nothing hides its text on purpose.
                if (by instanceof HTMLElement && (by.clientWidth < 2 || by.clientHeight < 2)) return false;
                if (axis.lo === "l" && (s.textOverflow === "ellipsis" || css(el).textOverflow === "ellipsis")) return true;
                if (axis.lo === "t" && s.webkitLineClamp !== "none") return true;
                if (gone && (s.scrollSnapType !== "none" || foldedAway(el, by))) return false;
            }
            if (gone && (hiddenFromReaders(el) || shifted(el, by))) return false;
            if (!gone && slideTrack(el, by)) return true;
            if (!by) {
                // left: -9999px and the like hide text from the screen but not from a screen reader.
                if (gone && (box.r < limit.l - vw || box.b < limit.t - vh)) return false;
                if (shownOnFocus(el)) return !gone;
            }
            if (!cut || lost > cut.px) cut = { px: lost, side: axis.sides[before > after ? 0 : 1], by };
            return true;
        };

        let node = el;
        while (node && node !== root) {
            const s = css(node);
            const ownsOverflow = node === body && !rootHasOverflow;
            const inline = (s.display === "inline" && node.localName !== "svg") || s.display === "contents";
            if (!ownsOverflow && !inline) {
                const inner = innerBox(node);
                for (const axis of AXES) {
                    const overflow = s[axis.overflow] === "visible" && /paint|strict|content/.test(s.contain)
                        ? "clip" : s[axis.overflow];
                    if (overflow === "visible") continue;
                    if (overflow === "auto" || overflow === "scroll") {
                        const reversed = (axis.lo === "l" && s.direction === "rtl") || s.flexDirection.endsWith("-reverse");
                        const offset = node[axis.scroll] * inner[axis.size];
                        const full = node[axis.full] * inner[axis.size];
                        const start = reversed ? inner[axis.hi] - offset - full : inner[axis.lo] - offset;
                        if (!judge(axis, { [axis.lo]: start, [axis.hi]: start + full }, node)) return { parked: true };
                        // Whatever can be scrolled to can be brought inside this box.
                        const size = Math.min(box[axis.hi] - box[axis.lo], inner[axis.hi] - inner[axis.lo]);
                        const at = Math.min(Math.max(box[axis.lo], inner[axis.lo]), inner[axis.hi] - size);
                        clipShown(inner, axis);
                        line[axis.lo] += at - box[axis.lo];
                        line[axis.hi] += at - box[axis.lo];
                        box[axis.lo] = at;
                        box[axis.hi] = at + size;
                    } else {
                        if (!judge(axis, inner, node)) return { parked: true };
                        clipShown(inner, axis);
                        box[axis.lo] = Math.max(box[axis.lo], inner[axis.lo]);
                        box[axis.hi] = Math.max(box[axis.lo], Math.min(box[axis.hi], inner[axis.hi]));
                        if (box[axis.hi] - box[axis.lo] < 0.5) return { cut };
                    }
                }
            }
            const next = containingBlock(node, s);
            if (s.position === "fixed" && !next) pinned = true;
            node = next;
        }

        const limit = pinned ? { l: 0, t: 0, r: vw, b: vh } : pageBox();
        for (const axis of AXES) {
            if (!judge(axis, limit, null)) return { parked: true };
            clipShown(limit, axis);
        }
        return { cut, shown: shown.r - shown.l > 1 && shown.b - shown.t > 1 ? shown : null, pinned };
    };

    // --- Text ---------------------------------------------------------------------------------------------

    const blockOf = (el) => {
        while (el.parentElement && ["inline", "contents"].includes(css(el).display)) el = el.parentElement;
        return el;
    };
    const texts = new Map(); // element that owns text -> { rects, words, said, placed }
    const addText = (el, rects, source) => {
        const content = source.textContent;
        const entry = texts.get(el) || { rects: [], words: 0, said: "", placed: [] };
        texts.set(el, entry);
        entry.said += content;
        entry.words += content.split(/\s+/).filter((word) => /[\p{L}\p{N}]/u.test(word)).length;
        for (const rect of rects) {
            if (rect.width < 1 || rect.height < 1) continue;
            entry.rects.push(rect);
            entry.placed.push(place(el, rect, source));
        }
    };
    if (body) {
        const walker = document.createTreeWalker(body, NodeFilter.SHOW_TEXT);
        const range = document.createRange();
        for (let node = walker.nextNode(); node; node = walker.nextNode()) {
            const el = node.parentElement;
            if (!node.data.trim() || el.closest("svg, script, style, noscript, template") || !visible(el)) continue;
            range.selectNodeContents(node);
            addText(el, range.getClientRects(), node);
        }
    }
    for (const el of document.querySelectorAll("svg text")) {
        if (el.getAttribute("data-decorative") === "true" || !el.textContent.trim() || !visible(el)) continue;
        addText(el, [el.getBoundingClientRect()], el);
    }
    // Text that takes up space and is not hidden on purpose.
    const readable = [...texts].filter(([, t]) => t.placed.some((p) => !p.parked));

    // Cut text, one finding per block.
    const cuts = new Map();
    for (const [el, text] of readable) {
        for (const { cut } of text.placed) {
            if (!cut) continue;
            const block = el instanceof HTMLElement ? blockOf(el) : el;
            if (!cuts.has(block) || cut.px > cuts.get(block).px) cuts.set(block, cut);
        }
    }
    for (const [el, cut] of cuts) {
        report("cut-text", el, () => `${px(cut.px)}px lost at the ${cut.side}, cut by ${cut.by ? selectorFor(cut.by) : "the page edge"}`);
    }

    // Overlap: one box for each line of the text that an element owns.
    const boxes = [];
    for (const [el, { rects, said }] of texts) {
        if (el.closest('[data-decorative="true"]')) continue;
        // data-audit-text="leaf" makes one piece of text of everything inside the element.
        const owner = el.closest('[data-audit-text="leaf"]') || el;
        const words = said.trim().replace(/\s+/g, " ");
        const meta = { el: owner, words, block: blockOf(owner), layer: el.closest("dialog:modal, :popover-open") };
        // A font can be taller than its line, and with tight leading that is not a collision.
        const leading = el instanceof HTMLElement ? parseFloat(css(el).lineHeight) : NaN;
        for (const rect of rects) {
            if (rect.width < 2 || rect.height < 2) continue;
            const trim = rect.height > leading ? (rect.height - leading) / 2 : 0;
            const { left, right } = rect;
            const { shown, pinned } = place(el, { left, right, top: rect.top + trim, bottom: rect.bottom - trim });
            if (shown) boxes.push({ ...meta, ...shown, pinned });
        }
    }
    boxes.sort((a, b) => a.t - b.t);
    // A fixed bar covers the page only where the reader cannot scroll the text out from under it.
    const stuckUnder = (text, bar) =>
        text.t + scrollY < bar.b && text.b + scrollY - Math.max(0, reachH - vh) > bar.t;
    const overlapping = new Set(); // one finding for each element, however many it covers
    for (let i = 0; i < boxes.length; i++) {
        const a = boxes[i];
        for (let j = i + 1; j < boxes.length && boxes[j].t < a.b - 1; j++) {
            const b = boxes[j];
            const ix = Math.min(a.r, b.r) - Math.max(a.l, b.l);
            const iy = Math.min(a.b, b.b) - Math.max(a.t, b.t);
            // Text that flows in one block is laid out by the browser and only touches.
            if (ix <= 1 || iy <= 1 || a.block === b.block) continue;
            if (a.layer !== b.layer) continue;
            // The same words in the same place are one headline drawn in layers.
            if (a.words === b.words && Math.abs(a.l - b.l) < 2 && Math.abs(a.t - b.t) < 2) continue;
            if (a.pinned !== b.pinned && !(a.pinned ? stuckUnder(b, a) : stuckUnder(a, b))) continue;
            if (overlapping.has(a.el)) break;
            overlapping.add(a.el);
            report("text-overlap", a.el, () => `${px(ix)}x${px(iy)}px shared with ${selectorFor(b.el)}`);
            break;
        }
    }

    // Collapsed text: several words in a column with room for about one of them.
    const blocks = new Map();
    for (const [el, text] of readable) {
        if (!(el instanceof HTMLElement)) continue;
        const block = blockOf(el);
        const entry = blocks.get(block) || { rects: [], words: 0 };
        blocks.set(block, entry);
        entry.rects.push(...text.rects);
        entry.words += text.words;
    }
    for (const [el, { rects, words }] of blocks) {
        if (words < 4) continue;
        let lines = 0;
        let last = -Infinity;
        for (const rect of [...rects].sort((a, b) => a.top - b.top)) {
            if (rect.top - last > rect.height * 0.6) {
                lines++;
                last = rect.top;
            }
        }
        if (lines < 3 || words / lines > 1.25) continue;
        const s = css(el);
        if (s.writingMode !== "horizontal-tb" || s.whiteSpace.startsWith("pre") || turned(el)) continue;
        if (lines <= el.querySelectorAll("br").length + 1) continue;
        const room = el.clientWidth - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight);
        const word = rects.reduce((sum, rect) => sum + rect.width, 0) / words;
        if (room >= vw * 0.6 || room >= word * 2.5) continue;
        // A poster sets a few large words one below the other. A squeezed headline breaks them, or has no room for one.
        const size = parseFloat(s.fontSize);
        if (words < 6 && size >= 32 && lines <= words && room >= size * 3) continue;
        report("collapsed-text", el, `${words} words on ${lines} lines, column ${px(room)}px, needs ${px(word * 2.5)}px`);
    }

    if (!readable.length && !document.querySelector("svg, canvas, img, video, picture")) {
        report("blank-page", null, "no visible text, image or drawing");
    }

    // --- Scrolling ----------------------------------------------------------------------------------------

    // The elements that make the page scroll: past the edge, and not inside a box that clips or scrolls.
    // A box can also be narrow enough itself while its text spills out of it.
    const culprits = (edge, limit) => {
        const out = [];
        const size = edge === "right" ? "Width" : "Height";
        const start = edge === "right" ? "left" : "top";
        const visit = (el) => {
            for (const child of el.children) {
                if (!hasBox(child) && css(child).display !== "contents") continue;
                const rect = child.getBoundingClientRect();
                if (rect[edge] > limit + 2) out.push({ el: child, end: rect[edge] });
                else if (css(child).overflowX === "visible") {
                    const before = out.length;
                    visit(child);
                    const end = rect[start] + child[`scroll${size}`];
                    if (out.length === before && child[`client${size}`] && end > limit + 2) out.push({ el: child, end });
                }
            }
        };
        if (body) visit(body);
        return out;
    };
    // <body> can be the page's scroller when <html> has its own overflow.
    const bodyScrolls = rootHasOverflow && body && ["auto", "scroll"].includes(css(body).overflowX) && body.clientWidth >= vw - 2;
    const sideways = Math.max(scrollsX ? root.scrollWidth - root.clientWidth : 0, bodyScrolls ? body.scrollWidth - body.clientWidth : 0);
    const down = fitHeight && scrollsY ? root.scrollHeight - vh : 0;
    for (const [rule, extra, edge, limit] of [["overflow-x", sideways, "right", vw], ["overflow-y", down, "bottom", vh]]) {
        if (extra <= 2) continue;
        const wide = culprits(edge, limit);
        for (const { el, end } of wide) report(rule, el, `${px(extra)}px of scroll; ends at ${px(end)}px of ${limit}px`);
        if (!wide.length) report(rule, null, `${px(extra)}px of scroll`);
    }

    // --- Accessibility ------------------------------------------------------------------------------------

    if (a11y) {
        for (const img of document.querySelectorAll("img")) {
            if (!hasBox(img) || img.getAttribute("aria-hidden") === "true" || img.getAttribute("role") === "presentation") continue;
            if (!img.hasAttribute("alt")) report("a11y-img-alt", img, "no alt attribute");
        }

        const minTap = vw <= 480 ? 44 : 24;
        // A link in a sentence is as tall as its line. Links that only stand next to each other are a menu.
        const sentences = new Map();
        const inSentence = (el) => {
            if (el.localName !== "a" || css(el).display !== "inline") return false;
            const block = blockOf(el);
            if (!sentences.has(block)) {
                const walker = document.createTreeWalker(block, NodeFilter.SHOW_TEXT);
                let words = false;
                while (!words && walker.nextNode()) {
                    const { data, parentElement } = walker.currentNode;
                    words = /[\p{L}\p{N}]/u.test(data) && !parentElement.closest("a, button, script, style");
                }
                sentences.set(block, words);
            }
            return sentences.get(block);
        };
        // A pseudo-element that is laid over a control makes its target larger.
        const overlays = (el) =>
            ["::before", "::after"]
                .map((pseudo) => getComputedStyle(el, pseudo))
                .filter((s) => s.content !== "none" && s.position === "absolute" && s.pointerEvents !== "none")
                .map((s) => ({ width: parseFloat(s.width) || 0, height: parseFloat(s.height) || 0 }));
        for (const el of document.querySelectorAll("button, a[href], input, select, textarea, [role='button']")) {
            const type = (el.getAttribute("type") || "").toLowerCase();
            if (type === "hidden" || !hasBox(el)) continue;
            const labels = el.labels ? [...el.labels] : [];
            const attr = (name) => (el.getAttribute(name) || "").trim();
            // Only these take their name from what they hold. The options of a <select> do not name it.
            const fromContent = el.matches("button, a, [role='button']") &&
                ((el.innerText || el.textContent).trim() || el.querySelector('img[alt]:not([alt=""]), [aria-label], svg title'));
            const named =
                attr("aria-label") || attr("aria-labelledby") || attr("title") || fromContent ||
                labels.length || el.closest("label") || attr("placeholder") ||
                (["button", "submit", "reset"].includes(type) && (el.value || type !== "button")) ||
                (type === "image" && attr("alt"));
            if (!named) report("a11y-control-label", el, "no accessible name");

            if (inSentence(el)) continue;
            if (place(el, el.getBoundingClientRect()).parked) continue;
            // An image inside a link and the label of a checkbox are part of the target.
            const rects = [el, ...el.querySelectorAll("img, svg"), ...labels, el.closest("label")]
                .filter(Boolean)
                .map((part) => part.getBoundingClientRect())
                .concat(overlays(el))
                .filter((r) => r.width && r.height);
            const widest = Math.max(...rects.map((r) => r.width));
            const tallest = Math.max(...rects.map((r) => r.height));
            if (widest < minTap - 0.5 || tallest < minTap - 0.5) {
                report("a11y-tap-target", el, `${px(widest)}x${px(tallest)}px, needs ${minTap}x${minTap}px`);
            }
        }

        // How much CSS transforms and zoom shrink or enlarge the lines of an element.
        const scales = new Map();
        const scaleOf = (el) => {
            if (!el) return 1;
            if (!scales.has(el)) {
                const s = css(el);
                let own = 1;
                // An inline box ignores transforms, and an endless animation has no one size.
                if (s.display !== "inline" && !animating.has(el)) {
                    if (s.transform !== "none") {
                        const m = new DOMMatrix(s.transform);
                        own = Math.hypot(m.c, m.d);
                    }
                    if (s.scale !== "none") own *= Number(s.scale.split(" ")[1] ?? s.scale.split(" ")[0]);
                }
                scales.set(el, own * scaleOf(el.parentElement));
            }
            return scales.get(el);
        };
        // The height of the type on screen. A drawing scales its text along with itself.
        const shownSize = (el) => {
            const size = parseFloat(css(el).fontSize);
            if (el instanceof HTMLElement) return size * scaleOf(el) * el.currentCSSZoom;
            const m = el.getScreenCTM();
            return m ? size * Math.hypot(m.c, m.d) : size;
        };
        const ownsText = (el) => [...el.childNodes].some((node) => node.nodeType === Node.TEXT_NODE && node.data.trim());
        for (const [el] of readable) {
            if (el.closest('sup, sub, [data-decorative="true"]')) continue;
            // A drawing's <text> can keep its words, at other sizes, in <tspan>s.
            const parts = el instanceof SVGElement ? [el, ...el.querySelectorAll("*")].filter(ownsText) : [el];
            for (const part of parts) {
                const size = shownSize(part);
                if (size < 11.9) report("a11y-body-font-floor", part, `${Number(size.toFixed(1))}px on screen, needs 12px`);
            }
        }
    }

    // --- Craft --------------------------------------------------------------------------------------------

    let contrastChecked = 0;
    const contrastSkipped = [];
    let telemetry = null;
    if (craft) {
        // Any CSS color, whatever its notation, as sRGB.
        const colors = new Map();
        const rgba = (value) => {
            if (!colors.has(value)) {
                pen.clearRect(0, 0, 1, 1);
                pen.fillStyle = value;
                pen.fillRect(0, 0, 1, 1);
                const [r, g, b, a] = pen.getImageData(0, 0, 1, 1).data;
                colors.set(value, { r, g, b, a: a / 255 });
            }
            return colors.get(value);
        };
        const over = (top, under, alpha = top.a) => ({
            r: top.r * alpha + under.r * (1 - alpha),
            g: top.g * alpha + under.g * (1 - alpha),
            b: top.b * alpha + under.b * (1 - alpha),
            a: 1,
        });
        const luminance = (c) => {
            const linear = (v) => (v / 255 <= 0.04045 ? v / 255 / 12.92 : ((v / 255 + 0.055) / 1.055) ** 2.4);
            return 0.2126 * linear(c.r) + 0.7152 * linear(c.g) + 0.0722 * linear(c.b);
        };
        const hex = (c) => "#" + [c.r, c.g, c.b].map((v) => px(v).toString(16).padStart(2, "0")).join("");

        // The colors that can be behind an element: several under a gradient, and null under a picture.
        const grounds = new Map();
        const ground = (el) => {
            if (!el) return { colors: [{ r: 255, g: 255, b: 255, a: 1 }], owner: null };
            if (!grounds.has(el)) {
                const s = css(el);
                const fill = rgba(s.backgroundColor);
                const image = s.backgroundImage;
                // An image on the page's own color is paper grain or the like. On anything else it is a picture.
                const unknown = image.includes("url(") && !((el === root || el === body) && fill.a >= 0.999);
                const under = unknown ? null : fill.a >= 0.999 ? { colors: [fill], owner: el } : ground(el.parentElement);
                let result = under;
                if (under) {
                    let colors = fill.a && fill.a < 0.999 ? under.colors.map((c) => over(fill, c)) : under.colors;
                    const stops = (image.match(/\b(?:rgba?|hsla?|hwb|oklch|oklab|lch|lab|color)\([^()]*\)/g) || []).map(rgba);
                    colors = [...colors, ...colors.flatMap((c) => stops.map((stop) => over(stop, c)))];
                    const distinct = [...new Map(colors.map((c) => [hex(c), c])).values()].slice(0, 8);
                    result = { colors: distinct, owner: fill.a || stops.length ? el : under.owner };
                }
                grounds.set(el, result);
            }
            return grounds.get(el);
        };
        // Text placed over a picture, or over a painted box that is not its parent, cannot be measured.
        const all = [...document.querySelectorAll("body *")];
        const pictures = all.filter((el) => el.matches("img, video, canvas") || css(el).backgroundImage.includes("url("));
        const painted = all.filter((el) => el.matches("img, video, canvas") || css(el).backgroundImage !== "none" || rgba(css(el).backgroundColor).a > 0.5);
        const boxesOf = (list) => list.filter(hasBox).map((el) => ({ el, box: el.getBoundingClientRect() }));
        const [pictureBoxes, paintedBoxes] = [boxesOf(pictures), boxesOf(painted)];
        const covers = (list, el, rects) =>
            list.some(({ el: other, box }) =>
                rects.some((r) => r.left < box.right && r.right > box.left && r.top < box.bottom && r.bottom > box.top) &&
                !other.contains(el) && !el.contains(other));
        const ratios = new Map();
        const skip = (el, why) => {
            if (contrastSkipped.length < 3) contrastSkipped.push({ selector: selectorFor(el), text: excerpt(el), why });
        };
        for (const [el, text] of readable) {
            if (!(el instanceof HTMLElement)) { skip(el, "text in a drawing"); continue; }
            if (el.closest(":disabled, [aria-disabled='true']")) { skip(el, "disabled"); continue; }
            const s = css(el);
            const ink = rgba(s.webkitTextFillColor || s.color);
            const under = ground(el);
            if (!ink.a) { skip(el, "filled with something other than a color"); continue; }
            if (!under) { skip(el, "on a background picture"); continue; }
            const chain = between(el, under.owner);
            const floating = chain.some((node) => ["absolute", "fixed"].includes(css(node).position));
            if (covers(floating ? paintedBoxes : pictureBoxes, el, text.rects)) {
                skip(el, floating ? "placed over another element" : "over a picture");
                continue;
            }
            const faded = chain.reduce((product, node) => product * parseFloat(css(node).opacity), 1);
            const key = `${s.webkitTextFillColor}|${faded}|${under.colors.map(hex)}`;
            if (!ratios.has(key)) {
                // Judge against the kindest color behind the text, so that a failure is a failure everywhere.
                const tries = under.colors.map((back) => {
                    const seen = over(ink, back, ink.a * faded);
                    const [dark, light] = [luminance(seen), luminance(back)].sort((a, b) => a - b);
                    return { ratio: (light + 0.05) / (dark + 0.05), seen, back };
                });
                ratios.set(key, tries.sort((a, b) => b.ratio - a.ratio)[0]);
            }
            const { ratio, seen, back } = ratios.get(key);
            const size = parseFloat(s.fontSize);
            const needs = size >= 24 || (size >= 18.66 && parseInt(s.fontWeight, 10) >= 700) ? 3 : 4.5;
            contrastChecked++;
            if (ratio < needs - 0.05) {
                report("craft-computed-contrast", el, `${ratio.toFixed(2)}:1, needs ${needs}:1 (${hex(seen)} on ${hex(back)})`);
            }
        }

        for (const p of document.querySelectorAll("p")) {
            if (!hasBox(p)) continue;
            const text = (p.innerText || "").trim();
            if (text.length < 90) continue;
            const s = css(p);
            const width = p.getBoundingClientRect().width;
            const size = parseFloat(s.fontSize);
            if (p.getBoundingClientRect().height < size * 1.9) continue;
            if (text.length >= 120) {
                pen.font = s.font || `${size}px sans-serif`;
                const zero = pen.measureText("0").width;
                const measure = width / (zero > 2 ? zero : size * 0.52);
                if (measure > 88) report("craft-measure", p, `${px(measure)}ch, needs at most 88ch`);
            }
            const leading = parseFloat(s.lineHeight) / size;
            if (leading < 1.25 || leading > 2.15) report("craft-leading", p, `${leading.toFixed(2)}, needs 1.25 to 2.15`);
        }

        const figures = /^[\s+\-$€£¥%.,:\d/()]+$/;
        for (const el of document.querySelectorAll("td, [data-numeric]")) {
            if (!hasBox(el)) continue;
            const text = (el.innerText || "").trim();
            if (!text || (!el.hasAttribute("data-numeric") && !((text.match(/\d/g) || []).length >= 2 && figures.test(text)))) continue;
            const s = css(el);
            const mono = /\b(?:mono|monospace|menlo|consolas|courier|sf mono|jetbrains)\b/i.test(s.fontFamily);
            if (!mono && !s.fontVariantNumeric.includes("tabular-nums") && !s.fontFeatureSettings.includes("tnum")) {
                report("craft-tabular-nums", el, `font-variant-numeric: ${s.fontVariantNumeric}, needs tabular-nums`);
            }
        }

        const layoutProperties = new Set(["width", "height", "top", "left", "right", "bottom", "margin", "margin-top",
            "margin-left", "padding", "padding-top", "padding-left"]);
        const controls = "button, a[href], input, select, textarea, [role='button'], [role='menuitem'], [role='option'], [popover], dialog";
        for (const el of document.querySelectorAll(controls)) {
            if (!hasBox(el) || el.closest("[data-cinema-motion='true']")) continue;
            const s = css(el);
            const list = (value) => value.split(/,(?![^(]*\))/).map((part) => part.trim().toLowerCase());
            const durations = list(s.transitionDuration).map((d) => (d.endsWith("ms") ? parseFloat(d) : parseFloat(d) * 1000));
            const timings = list(s.transitionTimingFunction);
            const transitions = list(s.transitionProperty)
                .map((name, i) => ({ name, ms: durations[i % durations.length] || 0, timing: timings[i % timings.length] }))
                .filter((t) => t.name !== "none" && t.ms > 0);
            const slow = transitions.find((t) => t.ms > 400);
            const easeIn = transitions.find((t) => t.timing === "ease-in" || t.timing === "cubic-bezier(0.42, 0, 1, 1)");
            const layout = transitions.find((t) => layoutProperties.has(t.name));
            if (slow) report("craft-motion-duration", el, `${slow.name} takes ${px(slow.ms)}ms, needs at most 400ms`);
            if (easeIn) report("craft-motion-ease-in", el, `${easeIn.name} uses ease-in, needs ease-out`);
            if (layout) report("craft-layout-animation", el, `animates ${layout.name}, needs transform, opacity or clip-path`);
        }

        let focusVisible = false;
        let reducedMotion = false;
        let outlineRemoved = null;
        const scaleZero = /(?:\bscale(?:3d)?\(\s*0(?:\s*,\s*0)*\s*\)|\bscale\s*:\s*0(?:\s|;|$))/i;
        const walk = (rules) => {
            for (const rule of rules) {
                const text = rule.cssText || "";
                const selector = rule.selectorText || "";
                if (text.includes("prefers-reduced-motion")) reducedMotion = true;
                if (selector.includes(":focus-visible")) focusVisible = true;
                else if (/:focus\b/.test(selector)) {
                    const { outline, outlineStyle } = rule.style || {};
                    if (["none", "0", "0px"].includes(outline) || outlineStyle === "none") outlineRemoved = selector;
                }
                if (scaleZero.test(text) && !text.includes("data-cinema-motion") && !rule.cssRules?.length) {
                    const named = selector || `${rule.parentRule?.name || ""} ${rule.keyText || ""}`.trim();
                    report("craft-scale-zero", null, `${named.slice(0, 60)} starts at scale(0), needs 0.95 or more`);
                }
                if (rule.cssRules?.length) walk(rule.cssRules);
            }
        };
        for (const sheet of document.styleSheets) {
            try { walk(sheet.cssRules); } catch {}
        }
        if (outlineRemoved && !focusVisible) {
            report("craft-focus-stripped", null, `${outlineRemoved.slice(0, 60)} removes the outline, needs a :focus-visible style`);
        }

        const container = "div, section, article, aside, fieldset, li";
        const bordered = (el) => {
            const s = css(el);
            const sides = [s.borderTopWidth, s.borderRightWidth, s.borderBottomWidth, s.borderLeftWidth];
            return sides.every((side) => parseFloat(side) >= 0.75) && rgba(s.borderTopColor).a > 0.05;
        };
        let nesting = 0;
        for (const el of document.querySelectorAll(container)) {
            if (!hasBox(el) || !bordered(el)) continue;
            const depth = 1 + between(el, body).slice(1).filter((node) => node.matches(container) && bordered(node)).length;
            nesting = Math.max(nesting, depth);
            if (depth >= 3) report("craft-border-soup", el, `${depth} bordered boxes deep, needs at most 2`);
        }

        for (const el of document.querySelectorAll("div, span")) {
            if (!hasBox(el)) continue;
            const pointer = css(el).cursor === "pointer" && (!el.parentElement || css(el.parentElement).cursor !== "pointer");
            if (!el.hasAttribute("onclick") && !pointer) continue;
            if (el.closest("a, button, label, summary, [role='button'], [role='option'], [role='menuitem'], [role='tab'], [role='slider']")) continue;
            if (!el.hasAttribute("tabindex") || !el.hasAttribute("role")) {
                report("craft-clickable-nonsemantic", el, "click target without <button>, <a> or role and tabindex");
            }
        }

        const families = new Set();
        const sizes = new Set();
        for (const [el] of readable) {
            if (!(el instanceof HTMLElement)) continue;
            const s = css(el);
            families.add(s.fontFamily.split(",")[0].trim().replace(/['"]/g, ""));
            sizes.add(Number(parseFloat(s.fontSize).toFixed(1)));
        }
        telemetry = {
            font_families: [...families].sort(),
            font_sizes: [...sizes].sort((a, b) => a - b),
            has_focus_visible_css: focusVisible,
            has_reduced_motion_css: reducedMotion,
            has_kbd_hints: Boolean(document.querySelector("kbd")),
            has_dialog_element: Boolean(document.querySelector("dialog")),
            max_border_nesting: nesting,
        };
    }

    return { found, checked: { text: readable.length, contrast: contrastChecked }, contrastSkipped, telemetry };
}
