"""The last layer: one system for a piece that exists, and everything brought into it. It comes from the work of one master
if there is one, or else out of the piece itself.

Every part of a draft is made and repaired by itself, so each brings its own size, gap, edge and pace. Each is fine alone,
and together they look put together. Here the browser says what is really there, somebody decides the few values that the
piece runs on, and only the passages that do not follow are changed. The idea, the words and what people do in it stay."""

from __future__ import annotations

import io
import json
import re
import shutil
from collections import Counter
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps

from . import drafts as d
from . import originals
from .direction import SYSTEM, read_json

POLISHED = "polished.json"
ROW = "row.jpg"  # all of them small, for whoever builds the page
PARTS = "parts.json"  # which picture belongs to which of the things that come back
MOST_PARTS = 24
_IN_VIEW = "of it in view)"
_SMALLER = "- Your last changes were not taken, none of them, because pictures that filled a view became stamps. Mend the same faults again, and every picture stays at least as large as it is: words move to its calm side, get a lighter or darker colour, or the picture is ordered anew with room for them.\n"
_STAMPS = "Composed to fill a view, and put into the old layout as a strip or a stamp"
# Every line of words in the window: what it is set in, and where it stands.
_WORDS = """() => {
  const found = [], unseen = one => { for (let box = one; box; box = box.parentElement) { const look = getComputedStyle(box);
    if (look.clipPath.startsWith('inset(50%') || look.clip.startsWith('rect(0') || look.overflow === 'hidden' && Math.min(box.clientWidth, box.clientHeight) < 3 && look.position === 'absolute') return true; } };
  const pinned = one => { for (let box = one; box; box = box.parentElement) if (/fixed|sticky/.test(getComputedStyle(box).position)) return box; return null; };
  const stands = [], shown = {opacityProperty: true, visibilityProperty: true};
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walk.nextNode()) {
    const node = walk.currentNode, text = node.data.replace(/\\s+/g, ' ').trim(), holder = node.parentElement;
    if (!/[\\p{L}\\p{N}]/u.test(text) || !holder.checkVisibility(shown) || holder.closest('script, style, option') || unseen(holder)) continue;
    const range = document.createRange(); range.selectNodeContents(node);
    const lines = [];
    for (const r of range.getClientRects()) {
      if (r.width < 2 || r.height < 2) continue;
      const last = lines.at(-1);
      if (last && Math.abs(last[1] - r.top) < r.height / 2) { last[2] = Math.max(last[2], r.right); last[0] = Math.min(last[0], r.left); }
      else lines.push([r.left, r.top, r.right, r.bottom]);
    }
    // what has slid under a bar that stays is neither seen nor hard to read
    const under = l => { const top = document.elementFromPoint((l[0] + l[2]) / 2, (l[1] + l[3]) / 2), bar = top && pinned(top); return bar && !bar.contains(holder) && !top.contains(holder); };
    for (let i = lines.length - 1; i >= 0; i--) if (under(lines[i])) lines.splice(i, 1);
    if (!lines.length || !lines.some(l => l[3] > 0 && l[1] < innerHeight && l[2] > 0 && l[0] < innerWidth)) continue;
    let seen = 1; for (let box = holder; box; box = box.parentElement) seen *= parseFloat(getComputedStyle(box).opacity);
    if (seen < .06) continue;
    const look = getComputedStyle(holder);
    let block = holder; while (block.parentElement && getComputedStyle(block).display.startsWith('inline')) block = block.parentElement;
    const whole = block.innerText || '';
    const pin = pinned(holder); if (!stands.includes(pin)) stands.push(pin);
    found.push({pin: stands.indexOf(pin), text: text.slice(0, 40), words: text.split(' ').length, last: text.split(' ').at(-1), alone: whole.trim().length === text.length,
      size: Math.round(parseFloat(look.fontSize) * 10) / 10, weight: look.fontWeight, family: look.fontFamily.split(',')[0].replace(/["']/g, ''),
      leading: Math.round(parseFloat(look.lineHeight) / parseFloat(look.fontSize) * 100) / 100 || 0,
      tracking: Math.round(parseFloat(look.letterSpacing) / parseFloat(look.fontSize) * 1000) / 1000 || 0,
      colour: look.color, seen, align: look.textAlign, lines});
  }
  return found;
}"""
_PICTURES = """() => {
  const found = [];
  for (const one of document.querySelectorAll('body *')) {
    const look = getComputedStyle(one), drawn = one.tagName === 'IMG' ? one.currentSrc || one.src : (look.backgroundImage.match(/url\\("?([^")]+)/) || [])[1];
    const name = drawn && !drawn.startsWith('data:') && drawn.split(/[?#]/)[0].split('/').at(-1), box = one.getBoundingClientRect();
    if (!name || !/^(ground|part)-/.test(name) || !one.checkVisibility() || box.width < 2 || box.height < 2) continue;
    let [left, top, right, bottom] = [box.left, box.top, box.right, box.bottom];
    for (let out = one.parentElement; out && out !== document.body; out = out.parentElement) if (getComputedStyle(out).overflow !== 'visible') {
      const cut = out.getBoundingClientRect(); left = Math.max(left, cut.left); top = Math.max(top, cut.top); right = Math.min(right, cut.right); bottom = Math.min(bottom, cut.bottom); }
    found.push({name, box: [box.width, box.height], seen: [Math.max(0, Math.min(right, innerWidth) - Math.max(left, 0)), Math.max(0, bottom - top)], whole: (one.tagName === 'IMG' ? look.objectFit : look.backgroundSize) === 'contain'});
  }
  return found;
}"""
_PACE = """() => {
  const count = {};
  for (const one of document.querySelectorAll('body, body *')) {
    const look = getComputedStyle(one), times = look.transitionDuration.split(', '), curves = look.transitionTimingFunction.split(/, (?![^(]*\\))/);
    times.forEach((time, i) => { if (parseFloat(time)) { const key = time + ' ' + curves[i % curves.length]; count[key] = (count[key] || 0) + 1; } });
  }
  return count;
}"""
_HIDE = "*,*::before,*::after{color:transparent!important;-webkit-text-fill-color:transparent!important;text-shadow:none!important;transition:none!important}svg text{fill:transparent!important}"


def _light(colour: Sequence[float]) -> float:
    part = [c / 255 / 12.92 if c <= 10 else ((c / 255 + 0.055) / 1.055) ** 2.4 for c in colour[:3]]
    return 0.2126 * part[0] + 0.7152 * part[1] + 0.0722 * part[2]


def _contrast(ground: Image.Image, line: Sequence[float], colour: str, seen: float) -> tuple[float, float] | None:
    """The contrast of a line with the darkest and the lightest part of what lies behind it. The lower one is what counts."""
    left, top, right, bottom = line
    box = (max(0, int(left)), max(0, int(top)), min(ground.width, int(right)), min(ground.height, int(bottom)))
    if box[2] - box[0] < 4 or box[3] - box[1] < 4:
        return None
    rgba = [
        float(one) for one in colour[colour.index("(") + 1 : -1].replace("/", ",").replace(" ", ",").split(",") if one
    ]
    seen *= rgba[3] if len(rgba) > 3 else 1
    raw = ground.crop(box).resize((40, 8)).tobytes()
    pixels = sorted((tuple(raw[at : at + 3]) for at in range(0, len(raw), 3)), key=_light)
    ratios = []
    for behind in (pixels[len(pixels) // 12], pixels[-len(pixels) // 12]):
        ink = _light([c * seen + b * (1 - seen) for c, b in zip(rgba[:3], behind, strict=True)])
        ratios.append((max(ink, _light(behind)) + 0.05) / (min(ink, _light(behind)) + 0.05))
    return min(ratios), max(ratios)


def _strokes(ground: Image.Image, line: Sequence[float], colour: str) -> float:
    """How much of what lies behind the letters is nearly as light as they are, while the rest is not: drawn lines."""
    box = tuple(int(max(0, min(at, end))) for at, end in zip(line, ground.size * 2, strict=True))
    if box[2] - box[0] < 4 or box[3] - box[1] < 4:
        return 0
    ink = _light([float(one) for one in re.findall(r"[\d.]+", colour)[:3]]) + 0.05
    raw = ground.crop(box).tobytes()
    lights = sorted(_light(raw[at : at + 3]) + 0.05 for at in range(0, len(raw), 3))
    away = [max(ink, one) / min(ink, one) for one in lights]
    middle = away[len(away) // 2]
    return sum(one < middle**0.5 for one in away) / len(away) if middle >= 4.5 else 0


def _shown(file: Path, one: dict[str, Any], width: int, height: int) -> tuple[float, float, float]:
    """How much of the window's width and of the window a picture takes, and how much of the picture can be seen."""
    seen = one["seen"][0] * one["seen"][1]
    wide, share = one["seen"][0] / width, seen / (width * height)
    if one["whole"] or not file.is_file():
        return wide, share, 1
    with Image.open(file) as picture:
        scale = max(one["box"][0] / picture.width, one["box"][1] / picture.height)
        return wide, share, min(1, seen / (picture.width * picture.height * scale**2))


def _stamps(pictures: list[dict[str, Any]], window: str) -> list[str]:
    """Pictures that were composed to be a view, and that were put into the old layout as small strips."""
    best: dict[str, dict[str, Any]] = {}
    for one in pictures:
        if (
            one["share"] * one["shown"]
            > best.get(one["name"], {"share": 0, "shown": 0})["share"] * best.get(one["name"], {"shown": 0})["shown"]
        ):
            best[one["name"]] = one
    phone = window == "phone"
    return [
        f"{name} ({one['wide']:.0%} of the width, {one['share']:.0%} of the window, {one['shown']:.0%} {_IN_VIEW}"
        for name, one in sorted(best.items())
        if ("phone" in name) <= phone
        and (
            one["shown"] < 0.5
            or one["share"] < (0.2 if phone else 0.25)
            or one["wide"] < (0.85 if phone else 0.4)
            or (name.startswith("ground") and one["wide"] < 0.85)
        )
        and not (phone and name.startswith("ground") and "phone" not in name)
    ]


def _shrunk(views: list[list[dict[str, Any]]], width: int, window: str, system: dict[str, Any] | None) -> list[str]:
    """The enormous words, held against the share of the width that they have on their sheet."""
    plain = lambda text: re.sub(r"\W+", " ", str(text)).strip().casefold()  # noqa: E731
    out = []
    for one in (system or {}).get("enormous") or ():
        if not isinstance(one, dict) or not isinstance(one.get("wide"), (int, float)) or one.get("window") != window:
            continue
        line, best = plain(one.get("line")), 0.0
        for view in views if line else ():
            rows = [
                (*row, word["size"])
                for word in view
                if (text := plain(word["text"])) and (line in text or f" {text} " in f" {line} ")
                for row in word["lines"]
            ]
            run: tuple[float, ...] | None = None
            for row in sorted(rows, key=lambda row: (round((row[1] + row[3]) / 2 / row[4]), row[0])):
                goes_on = run and abs(run[1] - row[1]) < row[4] / 2 and row[0] - run[2] < row[4]
                run = (run[0], run[1], max(run[2], row[2])) if run and goes_on else (row[0], row[1], row[2])
                best = max(best, (run[2] - run[0]) / width)
        if best and best < 0.8 * one["wide"]:
            out.append(f"“{one['line']}” takes {best:.0%} of the width, and {one['wide']:.0%} on its sheet")
    return out


def _windows(plan: dict[str, Any]) -> list[tuple[str, int, int]]:
    if plan["size"]:
        width, height = plan["size"]
        return [("piece", d._CSS_WIDTH, round(height * d._CSS_WIDTH / width))]
    if plan["medium"] == "screen":
        device = plan.get("device") or d.PHONE
        return [("screen", device["width"], device["height"])]
    if plan["medium"] == "slides":
        return [("slides", 1920, 1080)]
    return [("laptop", 1440, 900), ("phone", 390, 844)]


def measure(plan: dict[str, Any], version: Path, close: Path | None = None) -> dict[str, Any]:
    """What the piece is really made of, view by view, as the browser draws it. With `close`, also every view full size."""
    from dstack_tooling import launch_chromium
    from playwright.sync_api import sync_playwright

    result: dict[str, Any] = {}
    with d._BROWSERS, sync_playwright() as driver:
        browser = launch_chromium(driver)
        for name, width, height in _windows(plan):
            page = browser.new_page(viewport={"width": width, "height": height}, is_mobile=name == "phone")
            page.goto((version / "index.html").resolve().as_uri(), wait_until="load", timeout=45000)
            page.evaluate("document.fonts.ready.then(() => true)")
            page.wait_for_timeout(1500)
            stops = d._stops(page, height)
            views = []
            for stop in stops:
                page.evaluate("top => window.scrollTo({top, behavior: 'instant'})", stop)
                page.wait_for_timeout(600)
                words = page.evaluate(_WORDS)
                if close:
                    close.mkdir(parents=True, exist_ok=True)
                    page.screenshot(
                        path=close / f"{name}-{len(views) + 1:02}.jpg", type="jpeg", quality=88, timeout=40000
                    )
                style = page.add_style_tag(content=_HIDE)
                ground = Image.open(io.BytesIO(page.screenshot(timeout=40000))).convert("RGB")
                style.evaluate("one => one.remove()")
                for one in words:
                    ratios = [_contrast(ground, line, one["colour"], one["seen"]) for line in one["lines"]]
                    one["contrast"] = min((round(low, 1) for low, _ in filter(None, ratios)), default=None)
                    one["strokes"] = max((_strokes(ground, core, one["colour"]) for core in _cores(one)), default=0)
                views.append(words)
            pictures = page.evaluate(_PICTURES)
            for one in pictures:
                one["wide"], one["share"], one["shown"] = _shown(version / one["name"], one, width, height)
            result[name] = {
                "pictures": pictures,
                "views": views,
                "screens": stops[-1] / height + 1,
                "pace": page.evaluate(_PACE),
                "width": width,
                "height": height,
            }
            page.close()
        browser.close()
    return result


def report(measured: dict[str, Any], system: dict[str, Any] | None = None) -> str:
    """The numbers as somebody would want to hear them who has to bring order into it."""
    out = []
    for name, seen in measured.items():
        views, width = seen["views"], seen["width"]
        every = [one for view in views for one in view]
        kinds: dict[tuple[Any, ...], list[Any]] = {}
        for one in every:
            kind = kinds.setdefault(
                (one["size"], one["family"], one["weight"], one["leading"], one["tracking"]), [0, one["text"]]
            )
            kind[0] += one["words"]
        out.append(f"\n{name}, {width} pixels wide")
        if (screens := round(seen.get("screens", 1))) > len(views):
            out.append(f"- {screens} screens long. You see {len(views)} of them, from its top to its end.")
        out.append(f"- {len(kinds)} kinds of letters (size, family, weight, line height, tracking, words, example):")
        for (size, family, weight, leading, tracking), (words, text) in sorted(
            kinds.items(), key=lambda one: -one[0][0]
        )[:24]:
            out.append(f"  {size:g} {family} {weight}, {leading:g}, {tracking:g}em, {words} words, “{text}”")
        sizes = sorted({one["size"] for one in every})
        near = [f"{a:g} and {b:g}" for a, b in zip(sizes, sizes[1:], strict=False) if b / a < 1.15]
        if near:
            out.append(f"- Sizes that nobody can tell apart: {', '.join(near[:8])}")
        if outside := _outside(every, name, system):
            out.append(f"- Outside the system that you decided: {', '.join(outside[:14])}")
        if stamps := _stamps(seen.get("pictures", []), name):
            out.append(f"- {_STAMPS}: {', '.join(stamps)}")
        if shrunk := _shrunk(views, width, name, system):
            out.append(f"- Enormous on the sheet and not here: {'; '.join(shrunk)}")
        colours = Counter((one["colour"], round(one["seen"], 1)) for one in every)
        out.append(
            f"- {len(colours)} colours of letters: "
            + ", ".join(f"{c}{f' at {s:g}' if s < 1 else ''}" for (c, s), _ in colours.most_common(12))
        )
        for number, view in enumerate(views, start=1):
            said = _in_view(view, width)
            if said:
                out.append(f"- view {number}: " + "; ".join(said))
        if seen["pace"]:
            paces = Counter(seen["pace"]).most_common(10)
            out.append(f"- {len(seen['pace'])} paces of movement: " + ", ".join(f"{pace} ({n})" for pace, n in paces))
    return "\n".join(out)


def _in_view(view: list[dict[str, Any]], width: int) -> list[str]:
    said = []
    lefts = sorted(
        {
            (round(one["lines"][0][0]), one["text"])
            for one in view
            if one["align"] in ("start", "left", "-webkit-auto") and one["alone"]
        }
    )
    if len({left for left, _ in lefts}) > 5:
        said.append(f"words begin at {len({left for left, _ in lefts})} different left edges")
    edges = [
        f"“{a[1][:22]}” at {a[0]} and “{b[1][:22]}” at {b[0]}"
        for a, b in zip(lefts, lefts[1:], strict=False)
        if 2 <= b[0] - a[0] <= 14
    ]
    if edges:
        said.append("left edges that nearly line up: " + ", ".join(edges[:4]))
    alone = [f"“{one['last']}” after “{one['text'][:26]}”" for one in view
             if len(one["lines"]) > 1 and one["alone"] and one["lines"][-1][2] - one["lines"][-1][0] < 0.25 * max(row[2] - row[0] for row in one["lines"])]  # fmt: skip
    if alone:
        said.append("one word alone in the last line: " + ", ".join(alone[:4]))
    faint = [
        f"“{one['text'][:30]}” {one['contrast']} to 1"
        for one in view
        if one["contrast"] and one["contrast"] < (3 if one["size"] >= 24 else 4.5)
    ]
    if faint:
        said.append("hard to read on what lies behind it: " + ", ".join(faint[:6]))
    drawn = [f"“{one['text'][:30]}”" for one in view if one.get("strokes", 0) >= 0.01]
    if drawn:
        said.append("lines or spots of the picture run through the letters. Move the words to its calm side or order the picture anew with room there, and do not make it smaller: " + ", ".join(drawn[:4]))  # fmt: skip
    crossed = []
    for number, one in enumerate(view):
        for other in view[number + 1 :]:
            if one["pin"] == other["pin"] and any(_over(a, b) > 0.15 for a in _cores(one) for b in _cores(other)):
                crossed.append(f"“{one['text'][:22]}” and “{other['text'][:22]}”")
    if crossed:
        said.append("words on words: " + ", ".join(crossed[:4]))
    if (long := [one for one in view if len(one["lines"]) > 2 and max(row[2] - row[0] for row in one["lines"]) > 36 * one["size"]]):  # fmt: skip
        said.append(f"lines too long to read well: “{long[0]['text'][:30]}”")
    return said


def _cores(one: dict[str, Any]) -> list[tuple[float, float, float, float]]:
    """The letters themselves. The box of a line is taller than they are, so large lines that are set tight would touch."""
    half = 0.36 * one["size"]
    return [
        (left, (top + bottom) / 2 - half, right, (top + bottom) / 2 + half) for left, top, right, bottom in one["lines"]
    ]


def _over(a: Sequence[float], b: Sequence[float]) -> float:
    wide, high = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
    if wide <= 0 or high <= 0:
        return 0.0
    return wide * high / min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))


def _outside(words: list[dict[str, Any]], name: str, system: dict[str, Any] | None) -> list[str]:
    """The sizes in the browser that the system does not have. Nobody has to find them by eye."""
    sizes = ((system or {}).get("sizes") or {}).get(name)
    allowed = [one.get("px") for one in sizes if isinstance(one, dict)] if isinstance(sizes, list) else []
    allowed = [one for one in allowed if isinstance(one, int | float)]
    if not allowed:
        return []
    wrong = {one["size"]: one["text"] for one in words if all(abs(one["size"] - size) > 0.6 for size in allowed)}
    return [f"{size:g} (“{text[:30]}”)" for size, text in sorted(wrong.items(), reverse=True)]


_DESIGN = """You are the head of design of a small studio whose work people recognise from across a street. This piece is good, and it is not finished. It looks put together: every part was made and mended by itself, and each brought its own size, edge, gap, colour and pace. You give it its last layer, and an engineer builds what you write. The engineer does not see what you see, so an adjective is worth nothing to them: name the thing by its words, the view and the value.

You see {names}. The request was:
{brief}
{taste}
The idea is: {idea}

The browser has measured it:
{numbers}
{originals}{earlier}
1. **The bar.** {bar}Which one view of the piece is the best, and what exactly makes it so? If there are sheets called meant, they are the bar, and the old layout gives way to them. The others have to stand next to it as if the same hand had made them on the same day.
2. **The system.** {source}
3. **Every view**, held against the bar. What does it take away, move, crop, enlarge, align, break differently? Look at it as a print on a wall: where does the eye land first, and is that the point? If its composition is only decent, compose it anew out of what is there: say what becomes how large, what is cropped where, what runs over the edge, where the words stand. Do things touch, almost touch, or almost line up? Does a line break where the sentence breathes? Is every picture cropped on purpose, is nobody cut off where the picture goes on, does the light in it agree with the next one, and are words where the picture leaves room for them? Is the space around the main thing decided, or left over? Is anything faint because nobody dared to take it out?
4. **What goes.** You may take away anything that is not a fact people need or a thing they use. Prefer it to mending. You add nothing: no label, no line, no box, no effect.
5. **The pictures.** If there is an original-1, every picture that is seen is made anew in its hand, also a good one: two hands in one piece are what makes it look put together. Each shows the same thing, people and place as before, and is composed as boldly as the work: what is how large, from where, cropped where, what is left out, where it stays empty for which words. Do not describe a style, the work stands beside it. A picture that has to fit another one, like the same room at another moment or a layer over it, is made out of the new one. Without an original, make at most four anew out of themselves, where one is only handsome or by another hand than the rest.

{again}Leave the idea, the words of the request and what people do in it as they are. What is loud, odd or huge is on purpose. Polish makes it surer, never quieter: if something is large and good, it may become larger.

Answer with this JSON and nothing else: {{"bar": "the view, and what makes it so good", "system": {{"sizes": {{{windows}}}, "families": ["family, weight, what for"], "colours": ["value, what for"], "edges": "...", "gaps": "...", "pace": "time and curve, what for"{large}}}, "views": [{{"view": "laptop-02", "do": ["one exact change", "..."]}}], "pictures": [{{"file": "its name now", "becomes": "all that it shows, and how it is composed", "from": "the new picture that it is made out of, or an empty text"}}], "goes": ["..."]}}{enough}"""
_SIZES = """As few sizes of letters as it can live with, far enough apart that each jump is meant: usually three, seldom more than four, for each window in pixels. The families, weights and colours that stay. The edges that words and pictures stand on, and the few gaps between them. One way in which things move, with its time and its curve, and one slower one only if something large moves."""
_OWN = "Read it out of that view, not out of a book, and not a calmer one than the piece has. "
_AGAIN = """This piece has been made in this hand before, and this goes over it once more. So what is good in it stays exactly as it is, first of all the best view, with its picture, its words and their places. Say under bar which one that is. A picture that is in this hand already is made anew only if you can name the fault in it, such as a word that nobody asked for or somebody cut in half, and then out of itself. The rest comes up to the best view. The system that was decided is this, and it changes only where it is wrong:
{system}

"""
_LARGE = ', "enormous": [{"line": "one line of the enormous words, as it breaks on the sheet", "window": "laptop or phone", "wide": 0.85}]'
_FROM_WORK = "It comes out of original-1 and the sheets called meant, which were composed in that hand for this piece, and not out of how the piece looks now. What the piece has of its own in ground, colour, line, texture and letters goes, also where it is tidy or has been praised: two hands in one piece are none. Whoever knows the work has to know it again in any view, also in one without a picture, in a list and in a button. Ask of each part what this person would have made of it with their tools. Something that would only be a quotation of the work, or a costume over the old layout, is worse than nothing. What the piece says, and what people do in it, stays. Measure on each sheet which share of its width every line of the enormous words takes, and write it under enormous. The browser holds the page against it. "
_SHEETS = """You see {names}. The request was:
{brief}

The idea is: {idea}
{originals}
The piece is made anew in this hand, and before anybody builds it, a painter who has the work in front of them composes up to five sheets: the first view, the ones that carry most, and one for a phone. Choose them from the whole length of the piece, one of each kind that it has, also a list or a table. What comes back three times or more, like entries, steps or chapters, is most of a long piece: draw one of them as its sheet, and list all of them under \"repeats\", because each gets a picture that shows only what this one is about, as a thing or an event that can be seen. For each sheet say what one has to understand or feel there without reading, which few words are the enormous ones, and which other words lead, exactly as they are in the piece. The enormous ones are what the view has to tell, never a name of the site, a menu or a label. Leave out everything that is only there to be used, such as menus, search, buttons and links: the engineer puts it in later, in the same hand. Seldom more than thirty words on a sheet. The painter composes. So do not say where anything stands, how large it is or how the piece does it now: whoever gets a layout draws the old page in new colours.

Answer with this JSON and nothing else: {{"drawings": [{{"view": "laptop-01", "says": "what one understands there without reading, and what stands against what", "enormous": "the few words that are enormous", "words": ["the other words that lead, in order"], "repeats": [{{"name": "its title, as in the piece", "says": "what one sees that is true of this one alone"}}]}}]}}"""
_PART = """{hand}Draw “{name}”, one of a row of pictures that this person makes for the same piece. What one sees: {says}

One large thing or event carries it, and it can be told in a second, also when it is small. It is composed for itself, out of the means of the work: which part is enormous, how it is cropped, where it is heavy and where nearly empty follow from what it shows. Nothing is there only to fill the ground. Full to the edges, seen flat, without any word, number or letter. {calm}"""
_CALM = (
    "The left third stays calm, because words will stand there.",
    "The right third stays calm, because words will stand there.",
    "The lower third stays calm, because words will stand there.",
)
_SHEET = """{hand}Make one full sheet, seen flat, filled to its edges{phone}. It belongs to a piece whose idea is: {idea}

What one understands here without reading: {says}
Enormous on it: {enormous}
Its other words, spelled exactly like this, and no others: {words}

You get no layout, and what you make does not look like a web page: no menu, no rows of boxes, no columns of equal cards. You compose the sheet as this person composed the work, out of the means that the work has. Things may run over the edges, stand upright or be cut off, and all of it is certain. The words can be read at once, because their size says in what order."""
_ENOUGH = """
This is the second look. Say only what still falls short of what you decided, or what the changes have spoiled. If a view is there, leave it out."""
_BUILD = """You are the engineer of the studio. The head of design has written down how this piece gets finished, and you make the file do exactly that. You see {names}.

{spec}

{numbers}

How you do it:
- The system stands once, at the top of the CSS, as custom properties: the sizes, colours, gaps and pace. Everything in the file uses these and nothing else, also what a script sets. A size is one fixed value for each window, so that the browser arrives at the value that was decided.
- Repair the cause where it stands. Do not lay new rules over old ones: a rule that no longer does anything goes.
- What goes is taken out of the page, its style and its script. Whatever is left there still has to work, with a finger, a mouse and the keyboard.
- Large lines get `text-wrap: balance`, or a break where the sentence breathes. No word stands alone in the last line.
- A picture that is made anew is an order in the head: <script type="application/json" id="pictures">{{"new-name.webp": {{"prompt": "all that it shows, and how it is composed", "aspect": "16:9"}}}}</script>. If there is an original-1, it goes along by itself, so say no style, and do not name the old picture: it would win against the work. "from": "another-new-name.webp" makes one out of another, and its prompt then says what changes and that all else stays. Without an original, "from" is the old picture. Add "cut": true if the old one stands on a transparent ground. Then use the new name wherever the old one stood. If there is such a block, put the order into it. An empty place for words is part of the scene, like a wall or a sky that goes on behind the people. Never order a strip above or below the scene: it cuts people off in the middle of nowhere.
- Change nothing that the specification does not ask for.
{drawn}{lost}
Answer with this JSON and nothing else: {{"repairs": [{{"wrong": "what this does, in a few words", "old": "a passage of the file, copied exactly, that stands there only once", "new": "what comes in its place, or an empty text"}}]}}. Take whole rules or lines as a passage, so that it stands there only once. Passages must not overlap.{css}

The file is:
{html}"""


_SCHOOL = """You are a historian of design with a merciless eye. You see {names}, a piece for this request:
{brief}

The idea is: {idea}

{ask}

Answer with this JSON and nothing else: {{{as_json}}}"""
_BAR = "First look long at original-1, and then at the piece. The piece has to become one that this person could have made. What does the work dare, and with what certainty, that the piece only hints at? That difference is your work here, and the system, the ground, the colours and the letters come from the work. "


_EACH = """What comes back has a picture of its own for each, and you see all of them small, in this order, in "row": {parts}. Each picture is the ground of its own section, as wide as the window, with the title large on its calm side and the rest below it, or it takes a large half of the section from edge to edge, with the words on the other half. Its one large thing is whole. The old columns, cards and strips of these sections go, because a picture that is put into them as a stamp tells nothing. The browser measures how large each one is. Every file name stands written out in the page, and a picture further down loads lazily. It stays easy to run through, to search and to jump in. """
_DRAWN = """- The pictures called "meant" are sheets that were composed for this piece after the work. They lead, also against the old layout. Build these views as they are drawn: the same scale, crop, ground, colours, empty places and kind of letters, and all other views as if the same person had drawn them too. Do not rebuild in code what the painter has drawn, because shapes in code are always weaker. {parts}The files {grounds} are these sheets without their words, and lie next to the page already. Each of them is what its view shows, over the whole window, and the words stand on it as real text, as large and exactly where the painter has put them, without a patch behind them. The enormous words take the same share of the width as on the sheet, which stands in the system. All of them are on the page when you are done, because that is checked. Boxes, cards and bars of the old layout that stood there go. If a view is longer than its sheet, like a list, the sheet opens it, and what follows is composed out of its parts. What moves, or what somebody can use, is its own picture that you order out of the same sheet, "from": "meant-1.jpg", with "cut": true. A view without a sheet of its own gets a picture out of the sheet that is closest to it. Make sure that text on a picture can be read, that it is never cut off, and that a phone gets the upright sheet. A drawing gives no facts: words and numbers come from the file, and everything that one can use there, such as a menu, a search or a button, is still there, still works, and is made by the same hand.
"""
_WORDLESS = "Exactly this picture, with nothing moved and nothing added, only without any word, number or letter. What lies behind them goes on as it does around them, calm enough that other words can stand there."
_LETTERS = """- Take the family that comes closest to the letters of the work, from Google Fonts or from the stylesheet that is linked already.
"""
_CSS = """ If most of the style changes, do not patch it: add "css" to the JSON, the whole new content of the style element, which then takes the place of the old one. The passages are then only for what stands outside of it. Every class that the page or its script uses still has its rules."""
_SHORTER = "\n\nYour last answer was too long to arrive. Give the css as a whole, and only the passages outside of it that matter most. There is another pass for the rest."


def _draw(plan: dict[str, Any], here: Path, views: Sequence[Path], model: str, spent: dict[str, int]) -> list[Path]:
    """The views that carry the piece, composed by the hand that it gets, before anybody decides or builds anything.

    The painter gets the words and what they have to say, and no layout. Otherwise it is the old page in new colours."""
    from dstack_media import generate_nb3_image

    works, folder = here / originals.FOLDER, here / "hand"
    if there := sorted(folder.glob("meant-*.jpg")):
        with ThreadPoolExecutor(4) as pool:
            spent["pictures"] += sum(pool.map(_wordless, there))
        return there
    seen = [*originals.there(works), *views]
    names = [one.stem for one in seen]
    idea = plan["ideas"][int(here.name) - 1]["idea"]
    note = _SHEETS.format(names=", ".join(names), brief=plan["brief"], idea=idea, originals=originals.text(works))
    said = read_json(d._ask_maker(note, seen, model, spent, names)).get("drawings")
    asked = [one for one in said or () if isinstance(one, dict) and one.get("words")][: d.MOST_FRAMES]
    folder.mkdir(exist_ok=True)
    (folder / "sheets.json").write_text(json.dumps(asked, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    def draw(one: tuple[int, dict[str, Any]]) -> Path | None:
        number, view = one
        phone = "phone" in str(view.get("view"))
        file = folder / f"meant-{number}{'-phone' if phone else ''}.jpg"
        shape = "9:16" if phone else "2:3" if plan["medium"] == "picture" else "16:9"
        words = view["words"] if isinstance(view["words"], list) else [view["words"]]
        words = " / ".join(f"“{one}”" for one in words)
        note = _SHEET.format(hand=originals.led(works), phone=", upright, for a phone" if phone else "", idea=idea, says=view.get("says", ""), enormous=f"“{view['enormous']}”" if view.get("enormous") else "the one thing that says it", words=words)  # fmt: skip
        try:
            generate_nb3_image(note, file, aspect_ratio=shape, fmt="JPEG", ref_images=originals.hand(works))
        except (RuntimeError, ValueError, OSError):
            return None
        spent["pictures"] += 1
        spent["pictures"] += _wordless(file)
        return file

    with ThreadPoolExecutor(4) as pool:
        sheets = [file for file in pool.map(draw, enumerate(asked, start=1)) if file]
    _repeat(folder, works, asked, spent)
    return sheets


def _repeat(folder: Path, works: Path, asked: Sequence[dict[str, Any]], spent: dict[str, int]) -> None:
    """A picture for each of the things that come back. Without one, the longest part of a piece stays a plain list."""
    from dstack_media import generate_nb3_image

    rows = [
        (folder / f"part-{number}-{at:02}.jpg", _CALM[at % len(_CALM)], one)
        for number, view in enumerate(asked, start=1)
        for at, one in enumerate(view.get("repeats") or (), start=1)
        if isinstance(one, dict) and one.get("name") and one.get("says")
    ]

    def draw(row: tuple[Path, str, dict[str, Any]]) -> tuple[str, str] | None:
        file, calm, one = row
        note = _PART.format(hand=originals.led(works), name=one["name"], says=one["says"], calm=calm)
        try:  # with a sheet beside the work, they were all painted into the ground of that sheet
            generate_nb3_image(note, file, aspect_ratio="3:2", fmt="JPEG", ref_images=originals.hand(works))  # fmt: skip
        except (RuntimeError, ValueError, OSError):
            return None
        spent["pictures"] += 1
        return file.name, f"“{one['name']}”, calm in its {calm.split()[1]} third"

    with ThreadPoolExecutor(4) as pool:
        made = dict(filter(None, pool.map(draw, rows[:MOST_PARTS])))
    if made:
        (folder / PARTS).write_text(json.dumps(made, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        row = Image.new("RGB", (4 * 390, (len(made) + 3) // 4 * 270), "white")
        for at, name in enumerate(made):
            with Image.open(folder / name) as picture:
                row.paste(ImageOps.fit(picture.convert("RGB"), (380, 254)), (at % 4 * 390, at // 4 * 270))
        row.save(folder / ROW, quality=88)


def _parts(folder: Path) -> dict[str, str]:
    return read_json((folder / PARTS).read_text(encoding="utf-8")) if (folder / PARTS).is_file() else {}


def _ground(sheet: Path) -> Path:
    return sheet.with_name(sheet.name.replace("meant", "ground"))


def _wordless(sheet: Path) -> int:
    """The sheet without its words, for the page. The engineer would leave it out, or build it again in weaker shapes."""
    from dstack_media import generate_nb3_image
    from PIL import Image

    if _ground(sheet).is_file():
        return 0
    try:
        with Image.open(sheet) as picture:
            wide = picture.width / picture.height
        shape = "16:9" if wide > 1 else "2:3" if wide > 0.6 else "9:16"
        generate_nb3_image(_WORDLESS, _ground(sheet), aspect_ratio=shape, fmt="JPEG", image_size="2K", ref_images=[("the picture", sheet)])  # fmt: skip
    except (RuntimeError, ValueError, OSError):
        return 0
    return 1


def _grounds(sheets: Sequence[Path]) -> list[Path]:
    return [ground for sheet in sheets if (ground := _ground(sheet)).is_file()]


def _new_css(html: str, answer: str) -> str:
    css = read_json(answer).get("css")
    styles = list(re.finditer(r"(<style\b[^>]*>)(.*?)(</style>)", html, re.S | re.I))
    if not isinstance(css, str) or len(css) < 200 or "</style" in css.lower() or not styles:
        return html
    main = max(styles, key=lambda one: len(one[2]))
    return html[: main.start(2)] + "\n" + css.strip() + "\n" + html[main.end(2) :]


def _design_note(
    plan: dict[str, Any],
    idea: dict[str, Any],
    names: list[str],
    numbers: str,
    earlier: str = "",
    school: str = "",
    hand: bool = False,
    again: str = "",
) -> str:
    windows = ", ".join(f'"{name}": [{{"px": 0, "for": "..."}}]' for name, _, _ in _windows(plan))
    if earlier:
        earlier = (
            f"\nThis is what you decided when you saw it first. It has been built, and you see the result:\n{earlier}\n"
        )
    return _DESIGN.format(names=", ".join(names), brief=plan["brief"], taste=d._taste_note(plan), idea=idea["idea"], numbers=numbers,
                          originals=school, bar=_BAR if school else "", earlier=earlier, windows=windows, again=again, large=_LARGE if hand else "", enough=_ENOUGH if earlier else "", source=(_FROM_WORK if hand else _OWN) + _SIZES)  # fmt: skip


def _school_note(plan: dict[str, Any], idea: dict[str, Any], names: list[str]) -> str:
    return _SCHOOL.format(
        names=", ".join(names), brief=plan["brief"], idea=idea["idea"], ask=originals.ASK, as_json=originals.AS_JSON
    )


def _looked(plan: dict[str, Any], version: Path, system: dict[str, Any] | None = None) -> tuple[list[Path], str]:
    close = version.parent / f"close-{version.name}"
    shutil.rmtree(close, ignore_errors=True)
    numbers = report(measure(plan, version, close), system)
    return sorted(close.glob("*.jpg")), numbers


def polish_draft(
    folder: str | Path,
    draft: str,
    *,
    taste: str | Path | None = None,
    after: str | None = None,
    backend: str = "local",
    model: str = d.DEFAULT_MAKER,
) -> dict[str, Any]:
    """The next version of a draft that exists: the same piece, on one system. The versions before it stay."""
    target, plan, here, start = d.find_draft(folder, draft)
    plan["taste"] = d._text(taste) if taste else ""
    idea = plan["ideas"][int(here.name) - 1]
    new = here / f"v{int(d._versions(here)[-1].name[1:]) + 1}"
    views, numbers = _looked(plan, start)
    names = [view.stem for view in views]
    works = here / originals.FOLDER
    school = (idea.get("direction") or {}).get("school")
    if after:  # the user knows whose hand they want
        who, _, work = (part.strip() for part in after.partition(","))
        school = {"name": who, "asked": True, "originals": [{"who": who, "work": work}]}
        shutil.rmtree(works, ignore_errors=True)
    if backend == "local":
        if not (works / originals.CREDITS).is_file() and not school:
            given = here / "school.json"
            if not given.is_file():
                note = _school_note(plan, idea, [str(view) for view in views])
                (here / "school-note.txt").write_text(note, encoding="utf-8")
                return {"ok": True, "note": str(here / "school-note.txt"),
                        "next": f"Give this note to an agent that can see pictures. Save its JSON as {given}. Then run this command again."}  # fmt: skip
            school = read_json(given.read_text(encoding="utf-8")).get("school")
        seen = originals.bring(school, works)
        d._copy(start, new, None)
        note = _design_note(
            plan, idea, [str(view) for view in [*seen, *views]], numbers, school=originals.text(works), hand=bool(seen)
        )
        note += (
            f"\n\nWrite the answer to {here / 'polish.json'}, and its 'system' alone to {here / SYSTEM}. Then be the engineer, or "
            "give it to another agent, and change the file until it follows:\n"
            + _BUILD.partition("How you do it:\n")[2].partition("{drawn}")[0]
            + (_LETTERS if seen else "")
            + f"\nThe file is {new / 'index.html'}. Change it there."
        )
        (new / "note.txt").write_text(note, encoding="utf-8")
        return {"ok": True, "note": str(new / "note.txt"), "measured": numbers,
                "next": f"Do what the note says, in {new}. {start} stays as it is. Then run 'drafts polish' for {here.name}/{new.name} "
                "to measure it again, until nothing is left that you did not mean."}  # fmt: skip
    spent = {"calls": 0, "input_tokens": 0, "output_tokens": 0, "pictures": 0}
    page, spec, done, lost = new / "index.html", {}, [], ""
    broken = d._seen(plan, start)[1]
    if not (works / originals.CREDITS).is_file():
        if not school:
            school = read_json(d._ask_maker(_school_note(plan, idea, names), views, model, spent, names)).get("school")
        ask = lambda note, seen=(): d._ask_maker(note, seen, model, spent, [one.stem for one in seen])  # noqa: E731
        originals.bring(school, works, f"The piece: {idea['idea']}", ask)
    masters = originals.there(works)
    drawn = _draw(plan, here, views, model, spent) if masters else []
    parts = _parts(here / "hand") if drawn else {}
    row = [here / "hand" / ROW] if parts else []
    given = [*_grounds(drawn), *(here / "hand" / name for name in parts)]
    each = _EACH.format(parts="; ".join(f"{file} is {name}" for file, name in parts.items())) if parts else ""
    before = here / SYSTEM
    again = _AGAIN.format(system=before.read_text(encoding="utf-8")) if masters and before.is_file() else ""
    for turn in range(3 if masters else 2):  # what is built is looked at once more, by whoever decided it
        earlier = json.dumps(spec, ensure_ascii=False, indent=1) if turn else ""
        shown = [*(one.stem for one in (*masters, *drawn, *row)), *names]
        note = _design_note(plan, idea, shown, numbers, earlier, originals.text(works), bool(masters), again)
        said = read_json(d._ask_maker(note, [*masters, *drawn, *row, *views], model, spent, shown))
        spec = said if not turn else {**said, "system": spec["system"]}  # it does not change its mind about the system
        if not isinstance(spec.get("system"), dict):
            raise ValueError("The designer did not decide on a system. Run the same command again.")
        if turn and not spec.get("views") and not spec.get("goes") and not lost and _STAMPS not in numbers:
            break
        html = ((new if turn else start) / "index.html").read_text(encoding="utf-8")
        text = json.dumps(spec, ensure_ascii=False, indent=1)
        note = _BUILD.format(names=", ".join(shown), spec=text, numbers=numbers, lost=lost, html=html,
                             drawn=(_DRAWN.format(grounds=", ".join(one.name for one in _grounds(drawn)), parts=each) if drawn else "") + (_LETTERS if masters else ""), css=_CSS if masters else "")  # fmt: skip
        try:
            answer = d._ask_maker(note, [*masters, *drawn, *row, *views], model, spent, shown)
        except RuntimeError as error:
            if "MAX_TOKENS" not in str(error):
                raise
            answer = d._ask_maker(note + _SHORTER, [*masters, *drawn, *row, *views], model, spent, shown)
        better, repaired = d._repair(html, answer)
        if masters:
            better = _new_css(better, answer)
        missed = [
            str(one.get("wrong")) for one in read_json(answer).get("repairs", []) if one.get("wrong") not in repaired
        ]
        lost = (
            "- These did not arrive last time, because the passage was not in the file just once: "
            + "; ".join(missed)
            + "\n"
            if missed
            else ""
        )
        if not turn:  # not before there is something to change, or a run that stopped would leave a copy as a version
            d._copy(start, new, None)
            for sheet in (*drawn, *given):  # an order can be made out of a sheet
                with Image.open(sheet) as picture:
                    picture.convert("RGB").save(new / sheet.name, "JPEG", quality=82, progressive=True)
        lost += "".join(
            f"- This picture could not be made: {one}\n" for one in d._take_pictures(new, better, spent, 24)
        )
        lost += "".join(
            f"- {one.name} is not on the page yet. Its view is still the old layout. Build it now.\n"
            for one in given
            if one.name not in better and one.stem not in better
        )
        page.write_text(better, encoding="utf-8")
        if len(d._seen(plan, new, fresh=True)[1]) > len(broken) and turn:  # the second look must not spoil the first
            page.write_text(html, encoding="utf-8")
            break
        looked = _looked(plan, new, spec["system"])
        if turn and looked[1].count(_IN_VIEW) > numbers.count(_IN_VIEW):  # it got rid of a fault by getting smaller
            page.write_text(html, encoding="utf-8")
            lost = _SMALLER
            views, numbers = _looked(plan, new, spec["system"])
            continue
        done += repaired
        (here / SYSTEM).write_text(json.dumps(spec["system"], indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        views, numbers = looked
        names = [view.stem for view in views]
    d._proof(plan, new, model, spent)
    (new / POLISHED).write_text(json.dumps(done, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    views, numbers = _looked(plan, new, spec["system"])
    return {"ok": True, "version": str(page), "before": str(start / "index.html"), "system": str(here / SYSTEM), "changed": len(done), "originals": str(works / originals.CREDITS),
            "views": str(views[0].parent), "measured": numbers, "used": spent,
            "next": "Open both, all the way down, and show the user both. If the piece became quieter than it was, say so."}  # fmt: skip
