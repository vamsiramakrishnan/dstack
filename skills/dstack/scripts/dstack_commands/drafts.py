"""Several complete pieces to choose from, instead of one that is polished many times.

A test on five requests asked what the money of a run buys. A run of the loop cost about 8 dollars, and 1 to 3 of them went
to critics and to keeping their books. One call that makes a whole piece cost 50 cents, and the user liked its results
better. So this spends on whole pieces: a few ideas that differ, each built to the end by a maker of its own, and then
looked at once by the one who made it.

What the first tries taught:
- 'ways dare' forbids what everybody makes. For a page about plants that took the plants away too, and left a floor plan, a
  door frame and rows of empty frames. So the treatment is forbidden, and the subject is not. An idea is a sight.
- What happens to the thing has to be in the picture. Wear and frost that code drew over a photograph looked false. A sheet
  of music with a real tear in it was the poster that the user loved.
- A tool is not a poster. Asked for sights, a screen for a driver in a hurry got a photo of a hospital and a painting of a
  bloody shirt behind its buttons. There the idea is the answer itself, drawn from time, distance and amount.
- A maker who sees the piece for the first time repairs a lot, and sometimes spoils something. So both versions stay.
- Code that places things unseen places them small and safe: a tomato on a table took four hundredths of the window. A
  picture model composes far better. So the director's views are drawn first, and the maker builds up to them.
- Rules pile up. One maker got every fact, 1200 words of rules, and also judged its own work, and pages came out crowded and
  alike. Now a director decides words and look before anything is built, and an editor who made none of it decides what goes.
"""

from __future__ import annotations

import base64
import hashlib
import http.client
import io
import json
import re
import shutil
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from . import originals
from .common import _load_font
from .direction import (
    EDITED,
    FRAMES,
    FRAMES_BY_HAND,
    direct_note,
    direction_text,
    edit_note,
    edit_text,
    frame_prompt,
    read_directions,
    read_edit,
    system_text,
)
from .ways import BLOCKS, WAYS, some_ways

DEFAULT_MAKER = "gemini-4-neon"  # the best one: the idea and the making are what one sees of the money
_API = "https://generativelanguage.googleapis.com/v1beta/models"
RECORD = "drafts.json"
DECIDED = "decisions.json"
MOST_VIEWS = 14
MOST_FRAMES = 6  # a longer piece has its look by then
MOST_PICTURES, MOST_CLIPS = 8, 2
ASPECTS = ("1:1", "3:4", "4:3", "2:3", "3:2", "9:16", "16:9", "21:9")

# What it is called, how big it is, and what this kind of piece owes to people.
KINDS: dict[str, tuple[str, str]] = {
    "picture": (
        "poster or picture",
        "It has to stop somebody from far away, and reward them when they come close. The picture and the words are one "
        "thing, not words on top of a picture. All text is exact, sharp and spelled as in the request. It is the finished, "
        "flat, full-bleed piece itself, not a photo of it on a wall.",
    ),
    "page": (
        "page",
        "The first screen has to be worth a screenshot, and it has to say what is offered. Every section after it needs its "
        "own form because its content needs it: no row of three cards, no pattern that repeats. The scroll should tell "
        "something. What people came to do is easy at any moment. Design the phone as its own composition, not as a "
        "squeezed laptop.",
    ),
    "screen": (
        "product screen",
        "The answer to the one question that people have is readable from where people stand, before any reading. What matters "
        "most looks most urgent, and you have to work out from the facts what that is. Make time, distance and amount things "
        "that one can see. Targets are as big as the hand that uses them needs, and in its reach, and nothing serious can be done by "
        "accident. Everything works when it is tapped. Do not build a list of cards. What comes after a tap is designed as "
        "well as the first view: opened with #2, #3 and so on behind its address, the file starts in the next state that "
        "people get to, at most four, so that each can be looked at.",
    ),
    "slides": (
        "set of slides",
        "Every slide is a section of 16:9 that is as wide as the window, stacked one below the other: 1920 x 1080 CSS pixels in "
        "a window of 1920, and the same slide, only smaller, on a laptop. Measure type and distances in cqw of the slide. The room understands each "
        "one in three seconds, from the back row, while somebody talks. One thought on a slide. Show numbers as amounts that "
        "people can see and feel, true to scale. The deck is one story with a turn in it, and one sight grows from the first "
        "slide to the last. Change the scale and the density from slide to slide, like music. No bullet lists, no footers, no "
        "stock icons.",
    ),
    "story": (
        "visual essay",
        "The reader does something in the first ten seconds, and it surprises them. Each step on the page changes what they "
        "believe, and the picture and the text move together. The scene is physically right. The best moment is when they "
        "catch their own mistake. It works on a laptop and on a phone, without outside libraries.",
    ),
    "chart": (
        "chart",
        "People see the finding before they read a word, and can check it afterwards. Every mark is true to scale and comes "
        "from the data. Units, source and what was left out are there, small and readable.",
    ),
}
ALIVE = ("page", "story", "screen")  # time passes in them, and people do something with them
ANSWERS = ("screen", "chart")  # people work with these: the idea is how the answer looks, and pictures are in the way
_CANVAS = {"picture": (2400, 3400), "chart": (2400, 1500)}
# Words that run past the window, or past a box that hides what is too long. Hidden overflow does not scroll, so nothing
# else reports it. What a reader can scroll to, or what is only decoration, is left alone.
_CUT_OFF = """() => {
  const found = [], walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walk.nextNode() && found.length < 3) {
    const node = walk.currentNode, text = node.data.trim(), holder = node.parentElement;
    if (!/\\w/.test(text) || !holder.checkVisibility({opacityProperty: true, visibilityProperty: true}) || holder.closest('[aria-hidden=true], script, style')) continue;
    let edge = document.documentElement.clientWidth, reachable = false;
    for (let box = holder; box && box !== document.documentElement; box = box.parentElement) {
      const flow = getComputedStyle(box).overflowX, side = box.getBoundingClientRect();
      if (flow === 'visible' || box === document.body) continue;
      if (flow === 'auto' || flow === 'scroll' || side.width < 4) { reachable = true; break; }
      edge = Math.min(edge, side.right);
    }
    if (reachable) continue;
    const words = document.createRange(); words.selectNodeContents(node);
    if ([...words.getClientRects()].some(line => line.width > 1 && line.right > edge + 2)) found.push(text.slice(0, 60));
  }
  return found;
}"""
_BROWSERS = threading.Semaphore(2)  # each one takes a processor and a gigabyte
_CSS_WIDTH = 1200  # a fixed piece is laid out at this width and photographed larger
_GENERATED = (
    "polished.json",
    "seen.json",
    "note.txt",
    "missing.txt",
    "first.jpg",
    "first-phone.jpg",
    "laptop.jpg",
    "phone.jpg",
    "alive.jpg",
    "screen.jpg",
    "states.jpg",
    "slides.jpg",
    "picture.png",
    "chart.png",
    "decisions.json",
    "counted.json",
    "repaired.json",  # what is changed has to be looked at again
)

_CRAFT = """What to say and how it looks is decided. You are here for how well it is made, and for the surprise in how it does it.
- One thing in each view is far bigger, stranger or more beautiful than all the rest. Contrast of scale is ten to one, not two to one. Let things run off the edge. True alignment, type set by eye for its size, colours in proportion and not in equal shares.
- Nothing in it is there because pages usually have it.
- Only facts from the request, also in a drawing. What nobody gave stays open.
- Everything is readable, and what looks as if it works does. What people tap is at least 44 pixels high and wide. It works with a keyboard, and holds still for people who ask for less motion."""
_FURNITURE = """Be bold with the idea, and strict with everything else. What makes a daring piece look sloppy is furniture: words about the design or how to use it, hints at keys, counters and numbers that nobody asked for, small labels over things that say themselves, the same list or link in two places, a second menu, badges, a box or a line where empty space would do, one more size, one more grey. A view says one thing. The rest comes when somebody asks for it, or in a view of its own. What the request wants to be there has to be reachable. It does not have to be in sight."""
# What stands in a view. Bold pieces that people loved had 30 to 90 words there, and those they called sloppy 260 to 430.
_COUNT = """() => {
  const sizes = new Set(), families = new Set(); let words = 0, small = 0, boxes = 0, controls = 0;
  const seen = box => box.width > 1 && box.height > 1 && box.top < innerHeight && box.bottom > 0 && box.left < innerWidth && box.right > 0;
  const shown = {opacityProperty: true, visibilityProperty: true};
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walk.nextNode()) {
    const text = walk.currentNode.data.trim(), holder = walk.currentNode.parentElement;
    if (!/[\\p{L}\\p{N}]/u.test(text) || !holder.checkVisibility(shown) || holder.closest('script, style')) continue;
    const range = document.createRange(); range.selectNodeContents(walk.currentNode);
    if (!seen(range.getBoundingClientRect())) continue;
    const look = getComputedStyle(holder), size = Math.round(parseFloat(look.fontSize)), many = text.split(/\\s+/).length;
    words += many; if (size < 13) small += many;
    sizes.add(size); families.add(look.fontFamily.split(',')[0]);
  }
  for (const one of document.body.querySelectorAll('*')) {
    if (!seen(one.getBoundingClientRect()) || !one.checkVisibility(shown)) continue;
    const look = getComputedStyle(one);
    if (look.boxShadow !== 'none' || (parseFloat(look.borderTopWidth) && parseFloat(look.borderLeftWidth))) boxes++;
    if (one.matches('a, button, input, select, summary, [role=button]')) controls++;
  }
  return {words, small, least: sizes.size ? Math.min(...sizes) : 0, most: Math.max(0, ...sizes), high: innerHeight, sizes: sizes.size, families: families.size, boxes, controls};
}"""
COUNTED = "counted.json"


def _letters(n: dict[str, Any]) -> str:
    return f" from {n['least']} to {n['most']} pixels in a window {n['high']} high" if n.get("most") else ""


def _count_note(versions: dict[str, Path]) -> str:
    """What the browser counts in every view. A maker sees pictures of them, and never how much has gathered there."""
    lines = []
    for name, version in versions.items():
        file = version / COUNTED
        for view, all_the_way in (json.loads(file.read_text(encoding="utf-8")) if file.is_file() else {}).items():
            every = all_the_way if isinstance(all_the_way, list) else [all_the_way]
            told = [
                f"{n['words']} words ({n['small']} smaller than 13 pixels), {n['sizes']} sizes{_letters(n)}, {n['boxes']} boxes, {n['controls']} to tap"
                for n in every
            ]
            label = f"{name}, {view}" if name else view
            lines.append(
                f"- {label}: " + "; ".join(f"view {number}: {one}" for number, one in enumerate(told, start=1))
            )
    if not lines:
        return ""
    return (
        "\nThe browser counts, from the first view to the last:\n"
        + "\n".join(lines)
        + "\nViews that people loved had 30 to 90 words, and those that they called sloppy had 260 to 430, with many small "
        "labels and boxes. This is no limit for a view whose idea is its many words. For all others: what is there that the "
        "idea does not need?\n"
    )


_PICTURES = f"""You can have pictures, from an excellent photographer who can also paint, draw and build models. Order each one in a block in the head: <script type="application/json" id="pictures">{{"name.webp": {{"prompt": "...", "aspect": "3:4"}}}}</script> and use it by that name, in img or CSS. Aspects: {", ".join(ASPECTS)}. At most {MOST_PICTURES}, and none at all if the idea is stronger drawn in code. If the same thing or place is in two pictures, make the second out of the first: add "from": "name.webp", and let its prompt say only what changes, and that all else stays exactly as it is. Without that the photographer has never seen the first one, and it becomes another thing.
A picture is a full rectangle. With "cut": true it is one thing alone on a transparent ground, so that a scene can also be made of several pictures. With "pixels": true code can read it as well: put <script src="pixels.js"></script> before your own, and find it as a data address in window.PICTURES["name.webp"], also for WebGL. A film of five seconds without sound is ordered in the same block, as "name.mp4", with a prompt that says what happens in it, "aspect" 16:9 or 9:16, and "from" the picture of that aspect that it starts with. Add "loop": true if it has to end where it began. At most {MOST_CLIPS} of them, because they are dear.
Say in the prompt what is seen, from where, in what light, on what material, what stays empty for words, and what may not be in it. Words, figures, controls and charts are code: never ask for them in a picture, unless lettering made by hand or in print is the idea."""

_TRUE = """What happens to the thing is in the pictures, or in what pictures and code do together, and it has to look true while it runs. A picture is part of the design, not an illustration beside it, and has no caption that says how it was made.
Everything that a browser can do is open to you. The file is also opened from a disk, so nothing may need fetch."""


TRIED = "try.json"
_TRY = """What people do in it is tried out and filmed for you. Say how: <script type="application/json" id="try">[{"do": "drag", "at": [0.3, 0.5], "to": [0.8, 0.4]}, {"do": "hold", "at": "#lamp", "ms": 900}]</script> in the head. "do" is move, drag, hold, tap, type (with "text"), key (with "key", such as ArrowRight), scroll (with "by", in window heights) or wait (with "ms"). "at" and "to" are parts of the window's width and height, or a CSS selector. At most eight steps, in the order in which somebody would do them."""


def _perform(page: Any, steps: Sequence[Any], width: int, height: int, frame: Any) -> None:
    """Do what the maker says that people do. ``frame`` keeps what one sees, also halfway through."""

    def point(where: Any) -> tuple[float, float]:
        if isinstance(where, str):
            box = page.locator(where).first.bounding_box(timeout=800)
            return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        return width * float(where[0]), height * float(where[1])

    mouse = page.mouse
    for step in list(steps)[:8]:
        try:
            what = step["do"]
            if what in ("move", "drag", "hold", "tap"):
                mouse.move(*point(step["at"]), steps=6)
            if what == "drag":
                (x, y), (to_x, to_y) = point(step["at"]), point(step["to"])
                mouse.down()
                for part in (0.25, 0.6, 1):
                    mouse.move(x + (to_x - x) * part, y + (to_y - y) * part, steps=6)
                    page.wait_for_timeout(60)
                    frame()
                mouse.up()
            elif what == "hold":
                mouse.down()
                page.wait_for_timeout(min(3000, int(step.get("ms", 800))))
                frame()
                mouse.up()
            elif what == "tap":
                mouse.down()
                mouse.up()
            elif what == "type":
                page.keyboard.type(str(step["text"])[:80], delay=40)
            elif what == "key":
                page.keyboard.press(str(step["key"]))
            elif what == "scroll":
                mouse.wheel(0, height * float(step["by"]))
            elif what == "wait":
                page.wait_for_timeout(min(4000, int(step.get("ms", 800))))
            page.wait_for_timeout(350)
            frame()
        except Exception:  # what is not there cannot be tried, and the film shows that nothing happened
            continue


def _fonts_note(fonts: Path | None) -> str:
    if fonts is None:
        return "Take one or two families from Google Fonts, with a link, and name a close system font after each."
    names = sorted(set(re.findall(r"font-family:\s*[\"']?([^\"';}]+)", fonts.read_text(encoding="utf-8"))))
    if not names:
        raise ValueError(f"{fonts} names no font family. Give a stylesheet with @font-face rules.")
    return f"{fonts.name} is next to the file. Link it. It offers these font families: {', '.join(names)}."


PHONE = {"width": 390, "height": 844, "touch": True, "seen": "in one hand"}
_DEVICE = """Before that, work out from the request on what it is used, and do not take a phone for granted: where it hangs, stands or is held, how far away the eyes are, and what the hands are like. "device": {"width": 390, "height": 844, "touch": true, "seen": "from where it is looked at, and with what hands"} belongs to the JSON too, next to the list, with the size in CSS pixels. """


def _read_device(said: dict[str, Any]) -> dict[str, Any]:
    device = said.get("device")
    try:
        width, height = int(device["width"]), int(device["height"])
        fits = 200 <= width <= 3840 and 200 <= height <= 3840
        return {"width": width, "height": height, "touch": bool(device["touch"]), "seen": str(device["seen"])[:300]} if fits else PHONE  # fmt: skip
    except (KeyError, TypeError, ValueError):
        return PHONE


def _size_note(plan: dict[str, Any]) -> str:
    if plan["medium"] == "screen":
        device = plan.get("device") or PHONE
        return (
            f" It runs on a screen of {device['width']} x {device['height']} CSS pixels, {'touched' if device['touch'] else 'with a mouse and keys'}, "
            f"and is seen {device['seen']}. Fill that screen. Even the smallest word has to be read from there, and every target hit."
        )
    if not plan["size"]:
        return ""
    width, height = plan["size"]
    return (
        f" The document is exactly {_CSS_WIDTH} x {round(height * _CSS_WIDTH / width)} CSS pixels, one flat piece that does "
        f"not scroll, and is photographed at {width} x {height}."
    )


def _taste_note(plan: dict[str, Any]) -> str:
    if not plan["taste"]:
        return ""
    return (
        "\nWhat the person who asks has liked and disliked before, in their words. It counts more than any rule here, but do "
        f"not repeat a piece that they liked:\n{plan['taste']}\n"
    )


_FEELING = """- Light, weather, steam, a texture and an empty place are a mood, not a feeling. Think the lens and the light away: what is left still has to move somebody.
- Something happens to somebody, now or a moment ago. One sees what this person cannot stop looking at, from where they are, or one finds oneself in the picture and knows how it is to be there.
- It is as small as on a normal day: a little late, almost the same, for the first time. Nobody acts, suffers or beams for the camera, and no word names the feeling."""
_SIGHT_HUNT = f"""Then find the feeling. Write down three moments in the life of the people who come to this, so small and so exact that they have never told anybody. What do they carry around, and what is different on the day when this keeps its promise? A good moment makes one of them say: "How do they know that?"

Then find 12 sights. A sight is one thing that you could stand in front of. It is not a concept, a metaphor or a diagram.<<ALIVE>>
- It shows the subject itself, or the very thing that people touch, hear, use or own in this story, large, close, and so well lit, printed or drawn that one wants to keep looking.
- One thing happens to it that has never been seen, and that comes from a fact in the request. That event says the message without a word. Say it in one short sentence with a strong verb: "The dress is still wet from the river."
- It stands in one of those moments, and makes somebody feel something at first sight, before they understand it: tenderness, hunger, dread, relief, wanting to touch, wanting to laugh.
{_FEELING}
- It fills everything, and everything else that has to be said finds its place in it: words are printed on it, cast by it, stuck to it, or stand in the space that it leaves.
- It can be made: a photograph, a painting, a print, a model or a drawing in code, whichever gives it most.
Make the 12 truly different: another thing, another distance, another time of day, another feeling, another way of making it. In at least four, the number, the time or the use in the request has left its mark on the thing itself. At most half are photographs, and at most three are dark. At least three should frighten a careful client.

Before you choose, put each of them to the test. Does it come out of this story, or was it brought in from outside to be clever? Could it happen to this thing? Does somebody get it without a caption? Could the same facts hang on another sight just as well? Then it is a costume. Things dressed up as another thing (tickets, receipts, ledgers, dashboards, floor plans, rulers), counters, empty frames, and a handsome scene in which nothing happens to anybody seldom pass."""

_ANSWER_HUNT = """Then find 12 forms that the answer can take. This is a thing that people work with, in a hurry and perhaps in bad light, so the idea is not a picture with words on it, and not a metaphor. It is the answer to their one question, so large and so plain in its form that they know it before they read.
- The facts themselves make the shape: time that runs out, distance that shrinks, how many, how late, who is in danger. What is real in the facts is drawn at its real proportion, and takes the room that it deserves. The most important thing may take two thirds of the view, and the least important a single line.
- One thing in it has never been seen in one of its kind, and somebody who does this work every day would say "of course, that is how I think of it".
- It moves with the facts: what happens to the form in ten minutes, and when somebody acts?
- It is beautiful as a well made instrument or a great book page is: by proportion, by the shapes of its letters and figures, by one or two definite colours, by empty space. Drawn in code, no photographs, paintings, textures or lit glass.
- It works on people: the danger is felt in the stomach, and calm looks calm.
Make the 12 truly different: another fact carries it, another direction, another scale, another way to act, light ground and dark ground. At least three should frighten a careful client.

Before you choose, put each of them to the test: is it read faster than a plain list would be? Cards, dials and rings that copy a machine, maps for decoration, badges, and whatever needs a legend seldom are."""


def _ways_note(plan: dict[str, Any], how_many: int) -> str:
    """What this studio knows how to build. It is offered and not asked for: a way that is in every piece is a habit."""
    if plan.get("way"):
        return f"""
Exactly one of the {how_many} ideas that you choose is told in this way, because the person who asks wants to see what it can do. It gets the same care as the others, and the way has to come out of this story. None of the others uses it:
- {plan["way"]}: {WAYS[plan["way"]].how}.
Write "way": "{plan["way"]}" into that idea.
"""
    offered = "\n".join(f"- {name}: {WAYS[name].how}." for name in some_ways(plan["medium"], plan["brief"]))
    return f"""
These ways of telling have worked before. They are tools, not ideas. At most one of the ideas that you choose may use one of them, and only if the idea was there first and gets stronger by it. None is just as good. An idea that uses one says so with "way": "its name".
{offered}
"""


def _borrowed(idea: dict[str, Any]) -> str:
    """The way of telling that an idea uses, if any. In a sketch the same word says how it is made, such as a woodcut."""
    way = idea.get("way")
    return way if isinstance(way, str) and way in WAYS else ""


def _way_text(idea: dict[str, Any]) -> str:
    name = _borrowed(idea)
    if not name:
        return ""
    way = WAYS[name]
    text = f"\nIt is told in this way: {way.how}.\n"
    if way.block:
        code = (BLOCKS / way.block).read_text(encoding="utf-8").replace("export ", "")
        text += (
            "This code does the hard part of it, and says when it is wrong. Take what you need into the file and change it as "
            f"you like. How the piece looks is yours: the code has no look of its own.\n```js\n{code}```\n"
        )
    return text


_LIVES = """ And it is alive: it runs on a screen in somebody's hand, it knows where they are in it and what they touch, and time passes in it. Find what it is together with what people do to it, and what they learn by doing it that no sentence could tell them."""
# Working code that a maker can start from, and what it is good for. It is offered, and never asked for.
BORROW = {
    "fluid-ui-motion.js": "things that are pulled, thrown and let go",
    "motion-craft-timing.js": "movement as if drawn by hand, frame by frame",
    "kinetic-type-continuity.js": "letters that keep their place while the words change",
    "print-separation-plate.js": "a picture printed in two to four inks that overlap",
    "wet-pigment-wash.js": "washes of watercolour",
    "caustics-and-fresnel.glsl.js": "light that goes through water, for a shader",
    "reeded-glass-pom.glsl.js": "ribbed glass with real depth, for a shader",
    "tufte-data-micro.js": "charts as small as a word",
}


def _borrow_note() -> str:
    offered = "; ".join(f"{name}: {what}" for name, what in BORROW.items())
    return (
        f'There is working code to start from. An idea that needs some of it names it, with "borrow": ["name.js"], at most two, '
        f"and most ideas need none: {offered}."
    )


def _code_text(idea: dict[str, Any]) -> str:
    names = idea.get("borrow")
    names = [name for name in names if isinstance(name, str) and name in BORROW][:2] if isinstance(names, list) else []
    code = "".join(
        f"\n```js\n{(BLOCKS / name).read_text(encoding='utf-8').replace('export ', '')}```\n" for name in names
    )
    return (
        f"\nThis code can be a start. Take what you need into the file, and change it as you like.{code}"
        if code
        else ""
    )


def _direct_note(plan: dict[str, Any], ideas: Sequence[dict[str, Any]], fonts: Path | None) -> str:
    kind, about = KINDS[plan["medium"]]
    return direct_note(
        f"{plan['brief']}\n\n{about}{_size_note(plan)}",
        _taste_note(plan),
        plan["everybody_makes"],
        [_idea_text(idea) for idea in ideas],
        [bool(idea.get("look") or idea.get("play")) for idea in ideas],
        kind,
        plan["medium"],
        _fonts_note(fonts),
    )


def _edit_note(plan: dict[str, Any], idea: dict[str, Any], here: Path, names: Sequence[str]) -> str:
    alive = _ALIVE_VIEW if plan["medium"] in ALIVE else ""
    counts = _count_note({"v1": here / "v1", "v2": here / "v2"})
    return edit_note(
        plan["brief"] + _size_note(plan),
        _idea_text(idea),
        names,
        alive,
        counts,
        _taste_note(plan),
        plan["medium"] in ANSWERS,
        any(name.startswith("meant") for name in names),
    )


def _ideas_note(plan: dict[str, Any], how_many: int) -> str:
    what = KINDS[plan["medium"]][0]
    alive = plan["medium"] in ALIVE and plan["medium"] not in ANSWERS
    hunt = _ANSWER_HUNT if plan["medium"] in ANSWERS else _SIGHT_HUNT.replace("<<ALIVE>>", _LIVES if alive else "")
    lives = (
        '"lives": "what it does by itself, what it does with what people do, and what has become of it at the end", '
        if alive
        else ""
    )
    return f"""{plan["brief"]}
{_taste_note(plan)}
Before anybody makes this {what}, find what it could be. You have seen everything, and you are bored by cleverness that is not also a pleasure to look at.

First write down the version that every good designer or AI would make: what one sees, the layout, the first words. Keep apart what is worn out in it (the treatment) from what people truly want to see (the subject itself). The treatment is forbidden. The subject is not: people who love a thing want to see that thing.

{hunt}
{_ways_note(plan, how_many) if plan["medium"] != "picture" or plan.get("way") else ""}
{_borrow_note() if plan["medium"] != "chart" else ""}
Then choose the {how_many} that you would hang on your own wall and that differ most from each other, also in how they are made. Order them by how much you want to see them made, not by how safe they are.

{_DEVICE if plan["medium"] == "screen" else ""}Answer with this JSON and nothing else: {{"everybody_makes": ["..."], "all": ["one line for each of the 12"], "ideas": [{{"idea": "what one sees, exactly: thing, distance, light, colour, material, what happens to it", "moment": "the small moment in somebody's life that it stands in, and who has the feeling", "feels": "what somebody feels in the first second and what in the picture does that, and what they understand in the next", {lives}"carries": "where each fact and each action finds its place in it, and what changes as one goes on", "breaks": "the rule that it breaks"}}]}}"""


_SKETCH = """The picture is sketch.jpg, the first view as the person who asks has seen and chosen it. Keep what they fell for: its composition, its scale, its colours, its hand and its humour. It is a small sketch, so make everything in it better than it is: words, figures and controls are set in code, exact, and pictures are made new and large. sketch.jpg is next to the file, and a new picture can be made "from" it. Then go on in the same world, all the way down.
"""


def _play_text(idea: dict[str, Any]) -> str:
    """The small thing to play with that the person chose. The whole piece grows out of it."""
    if not idea.get("code"):
        return ""
    return f"""
This is a small thing to play with, as the person who asks has tried and chosen it. What the hand does in it, and how it answers, is why they chose it. Keep that, make it better, and make it the way through the whole piece: everything that has to be there is reached by it, answers to it, or makes room for it. Do not put it on top of an ordinary page, and do not add a second way of working next to it, except where people who cannot do it need one.
```html
{idea["code"]}
```
"""


def _idea_text(idea: dict[str, Any]) -> str:
    return "\n".join(
        f"{label}{idea[key]}"
        for key, label in (
            ("idea", ""),
            ("moment", "The moment that it stands in: "),
            ("feels", "What it does to people: "),
            ("lives", "How it lives: "),
            ("carries", "How it tells the facts: "),
            ("breaks", "The rule that it breaks: "),
        )
        if idea.get(key)
    )


def _make_note(plan: dict[str, Any], idea: dict[str, Any], fonts: Path | None, file: Path | None = None, drawn: bool = False) -> str:  # fmt: skip
    """For one maker. ``file`` is where an agent saves the piece; a model answers with it."""
    return f"""{plan["brief"]}
{_taste_note(plan)}
You are the designer people hire when the obvious answer is not good enough. Your idea is chosen. Do not swap it for a safer one, and do not make it smaller:
{_idea_text(idea)}
{direction_text(idea)}{FRAMES if drawn else FRAMES_BY_HAND if file and plan["medium"] not in ANSWERS else ""}{_SKETCH if idea.get("look") else ""}{_play_text(idea)}{_way_text(idea)}{_code_text(idea)}
The idea is the whole piece, from edge to edge and from the first view to the last. It is never a panel, a picture or a strip beside ordinary content.

{_CRAFT}

{KINDS[plan["medium"]][1]}

{f"Save the piece as {file}: one HTML document." if file else _ANSWER}{_size_note(plan)} {_fonts_note(fonts)}
{_means(plan, by_hand=file is not None)}
{_decisions_note(file is not None)}
You will not see the result before others do, so check positions, overlaps and contrast in your head, at every size, before you write."""


_DECISIONS = """While you work, keep a list of the decisions of taste and design that the request left open and that another good designer could have made otherwise: what the piece says first, voice, type, colour, material, scale, order, movement, what a tap does, what you left out. Not what the request says, and not what nobody would do otherwise. For each one: what was open, what you chose, the other options that you really weighed, and why this one. At most twelve, the most telling ones first, in plain words that the person who asks can disagree with."""
_DECISIONS_AS = '[{"open": "...", "chose": "...", "instead": ["...", "..."], "why": "..."}]'


def _decisions_note(by_hand: bool, *, again: bool = False) -> str:
    only = " Write down only what you decided now, not what stood before." if again else ""
    where = (
        f"Save it next to the file as {DECIDED}: {_DECISIONS_AS}"
        if by_hand
        else f'Put it into the head: <script type="application/json" id="decisions">{_DECISIONS_AS}</script>. It is taken out of '
        "the file and given to them."
    )
    return f"\n{_DECISIONS}{only} {where}"


_ALIVE_VIEW = " alive.jpg shows it while it runs: what stands there one moment after the other, on arrival, while somebody scrolls, under a pointer, after a tap, and while your own steps are done."


def _dare_note(
    plan: dict[str, Any],
    idea: dict[str, Any],
    views: Sequence[str],
    turned_down: list[dict[str, Any]],
    fonts: Path | None,
    by_hand: bool = False,
) -> str:
    """For the maker, after the first version: build what was turned down without anybody having seen it."""
    options = "\n".join(
        f"- {one['open']} You turned down: {'; '.join(map(str, one['instead'])) if isinstance(one.get('instead'), list) else one.get('instead')}"
        for one in turned_down if one.get("instead")
    )  # fmt: skip
    return f"""You made this. Now you see it: {", ".join(views)}.{_ALIVE_VIEW if plan["medium"] in ALIVE else ""}
The request was:
{plan["brief"]}
The idea is: {_idea_text(idea)}

While you made it you turned these down, in your head, and nobody has ever seen them:
{options or "- You wrote nothing down. Think of what you did not dare."}

Doubt is cheap before a thing exists. So build one of them now: the one that would change most what somebody understands, feels or does here, and of which you are least sure. If they are all tame, build what you did not even dare to write down. It comes out of the same idea and out of this story. Build it for real and all the way, not as a hint of it, and let everything else give way where it has to. The version that you see stays as it is, so nothing can be lost. This one does not have to be safe. It only has to be true to the facts, and to work for everybody who comes.
{_fonts_note(fonts)}{_size_note(plan)}
{_means(plan, by_hand)}
{_decisions_note(by_hand, again=True)} The first one says what you dared, and what you expected of it."""


def _look_note(
    plan: dict[str, Any],
    idea: dict[str, Any],
    views: Sequence[str],
    broken: Sequence[str],
    said: str,
    fonts: Path | None,
    by_hand: bool = False,
    edit: dict[str, Any] | None = None,
) -> str:
    """For the maker, who sees the piece. ``said`` is what the user wants changed, ``edit`` what the editor decided."""
    first = (
        f'\nThe person who asked has seen it, and says: "{said}"\nThat comes before everything below. Do what they mean, '
        "keep what they like, and do not repair their taste.\n"
        if said
        else ""
    )
    two = (
        "\nThere are two versions. v1 is how you made it first. v2 has in it what you had turned down. Go on from the one that "
        "you would still remember tomorrow. Not being sure is no reason to go back.\n"
        if edit is not None
        else ""
    )
    faults = "\nThe browser reports: " + " | ".join(broken) + "\n" if broken else ""
    return f"""You made this. Now you see it: {", ".join(views)}.{_ALIVE_VIEW if plan["medium"] in ALIVE else ""}
The request was:
{plan["brief"]}
The idea is: {_idea_text(idea)}
{first}{two}{edit_text(edit or {})}{faults}
Then look at every view by itself, as a stranger would, the last with as much care as the first.
1. Is the idea seen at once in it, large, or is there only a handsome ground with words on it? The strongest thing takes the room that everything else gives up.
2. Say what you ordered for each picture, and then what is really there. Order a new one under a new name where it does not show it: made "from" the last one if only a part is wrong, and else described from scratch, because the photographer does not remember the last. Good pictures keep their name and are not made again.
3. {_FURNITURE}
4. Repair what is careless or broken: overlaps, words that are hard to read or lie in a halo, a box or a haze that is only there to make them readable, things that nearly line up, the same thing that looks different in two pictures, movements that jump, controls that do nothing, and facts that are wrong or that nobody gave.
If you wonder whether the idea itself goes too far, leave it, and write it down as a decision. The person who asked decides that, not you. {_fonts_note(fonts)}{_size_note(plan)}
{_means(plan, by_hand)}
{_decisions_note(by_hand, again=True)}"""


# ---------------------------------------------------------------- the maker


_START = 90  # seconds. A busy model leaves some questions in a queue for good, and answers the same one at once if asked again.
_SILENCE = 240  # seconds. It streams its thoughts too, so a line that is silent for longer is dead.


def _be_patient(response: Any) -> None:
    """It has begun to answer. From now on it may think for longer than it may take to begin."""
    line = getattr(getattr(getattr(response, "fp", None), "raw", None), "_sock", None)
    if line is not None:
        line.settimeout(_SILENCE)


def _ask_maker(
    note: str, pictures: Sequence[Path], model: str, spent: dict[str, int], names: Sequence[str] = ()
) -> str:
    """One long answer. It is read as it is written, with its thoughts, because a proxy closes a line on which nothing comes."""
    from dstack_darkroom import _resolve_gemini_api_key

    key = _resolve_gemini_api_key()
    if not key:
        raise ValueError(
            "--backend gemini needs a Gemini API key. Without one, leave --backend out and use your agents."
        )
    parts: list[dict[str, Any]] = []
    for picture, name in zip(pictures, names or [picture.stem for picture in pictures], strict=True):
        data = base64.b64encode(picture.read_bytes()).decode()
        parts += [{"text": name}, {"inline_data": {"mime_type": "image/jpeg", "data": data}}]
    body: dict[str, Any] = {
        "contents": [{"role": "user", "parts": [*parts, {"text": note}]}],
        "generationConfig": {
            "maxOutputTokens": 65000,
            "thinkingConfig": {"thinkingLevel": "high", "includeThoughts": True},
        },
    }

    def question() -> urllib.request.Request:
        return urllib.request.Request(
            f"{_API}/{model}:streamGenerateContent?alt=sse",
            json.dumps(body).encode(),
            {"Content-Type": "application/json", "x-goog-api-key": key},
        )

    said = ""
    waits = [5, 30, 60, 120, 0]  # a busy model can stay busy for minutes
    stuck = 0
    while waits:
        text, used, ended, begun = "", {}, "", False
        try:
            # A big question with many pictures may honestly need longer to begin, so it gets more time later on.
            with urllib.request.urlopen(question(), timeout=_START * (1 + stuck // 3)) as response:
                begun = True
                _be_patient(response)
                for line in response:
                    if not line.startswith(b"data:"):
                        continue
                    event = json.loads(line[5:])
                    used = event.get("usageMetadata", used)
                    for candidate in event.get("candidates", ()):
                        ended = candidate.get("finishReason", ended)
                        said_now = candidate.get("content", {}).get("parts", ())
                        text += "".join(part.get("text", "") for part in said_now if not part.get("thought"))
            if text and ended == "STOP":
                return text
            said = f"Gemini stopped before the end ({ended or 'no reason given'})."
            if ended == "MAX_TOKENS":  # it thought until no room was left for the answer, and would do so again
                thinking = body["generationConfig"]["thinkingConfig"]
                if thinking["thinkingLevel"] == "medium":
                    break
                thinking["thinkingLevel"] = "medium"  # with "low" it found nothing wrong where words lay on a picture
                continue
        except urllib.error.HTTPError as error:
            said = f"Gemini answered {error.code}: {error.read().decode(errors='replace')[:300]}"
            if error.code not in (429, 500, 502, 503, 504):
                break
        except (OSError, http.client.HTTPException, ValueError) as error:
            said = f"Gemini did not {'finish' if begun else 'begin'} its answer: {error}"
            slow = isinstance(error, TimeoutError) or isinstance(getattr(error, "reason", None), TimeoutError)
            if slow and not begun and stuck < 9:
                stuck += 1  # nothing is wrong with the question, so it is asked again at once
                continue
        finally:
            spent["calls"] += 1
            spent["input_tokens"] += used.get("promptTokenCount", 0)
            spent["output_tokens"] += used.get("candidatesTokenCount", 0) + used.get("thoughtsTokenCount", 0)
        time.sleep(waits.pop(0))
    raise RuntimeError(said)


def _ordered(html: str) -> dict[str, dict[str, str]]:
    """The pictures that a piece orders. A name is a plain file name, or it could be written anywhere."""
    found = re.search(r"<script[^>]*id=[\"']pictures[\"'][^>]*>(.*?)</script>", html, re.S)
    try:
        orders = json.loads(found[1]) if found else {}
    except json.JSONDecodeError:
        return {}
    if not isinstance(orders, dict):
        return {}

    def plain(name: Any) -> bool:
        return isinstance(name, str) and bool(re.fullmatch(r"[\w-][\w.-]*\.(png|jpe?g|webp|mp4)", name, re.I))

    return {
        name: order
        for name, order in orders.items()
        if plain(name)
        and isinstance(order, dict)
        and order.get("prompt")
        and (not order.get("from") or plain(order["from"]))
        and (not order.get("like") or re.fullmatch(r"original-\d", str(order["like"])))
    }


def _bring_data(folder: Path) -> None:
    """The data of a page lies next to it, in a file that can be replaced by a newer one without touching the design."""
    if (given := folder.parents[1] / DATA).is_file():
        shutil.copyfile(given, folder / DATA)


def _readable(folder: Path, html: str) -> None:
    """Pictures that code may read. A page that is opened from a disk cannot read a file next to it, but it can run one."""
    names = [name for name, wish in _ordered(html).items() if wish.get("pixels") and not name.lower().endswith(".mp4")]
    data = {}
    for name in names:
        if (folder / name).is_file():
            with Image.open(folder / name) as picture:
                small = picture.convert("RGBA" if "A" in picture.getbands() else "RGB")
            small.thumbnail((1600, 1600))
            small.save(kept := io.BytesIO(), "WEBP", quality=86)
            data[name] = "data:image/webp;base64," + base64.b64encode(kept.getvalue()).decode()
    if data or "pixels.js" in html:
        (folder / "pixels.js").write_text(f"window.PICTURES = {json.dumps(data)};\n", encoding="utf-8")


_BARE = "\n\nThere is no word, number or letter in it that is not asked for above, also not as a small sign."


def _take_pictures(folder: Path, html: str, spent: dict[str, int], most: int = MOST_PICTURES) -> list[str]:
    """Make the pictures that are not there yet. Returns those that could not be made.

    A picture 'from' another one is made after it and out of it. So the same thing stays the same thing."""
    from dstack_media import generate_nb3_image, generate_omni_video

    def one(order: tuple[str, dict[str, Any]]) -> str | None:
        name, wish = order
        kind = {"jpg": "JPEG", "jpeg": "JPEG", "webp": "WEBP"}.get(name.rpartition(".")[2].lower(), "PNG")
        base = folder / wish["from"] if wish.get("from") else None
        works = folder.parent / originals.FOLDER
        # a picture out of another one has its hand already, and the old one beside the work would win against it
        leads = "" if base or wish.get("like") is False else "original-1"
        like = originals.hand(works, str(wish.get("like") or leads))
        try:
            if name.lower().endswith(".mp4"):
                generate_omni_video(
                    wish["prompt"],
                    folder / name,
                    duration_sec=5,
                    aspect_ratio="9:16" if wish.get("aspect") == "9:16" else "16:9",
                    first_frame=base,
                    last_frame=base if wish.get("loop") else None,
                    keep_audio=False,
                )
                spent["clips"] = spent.get("clips", 0) + 1
                return None
            generate_nb3_image(
                (originals.led(works) if like else "") + wish["prompt"] + (_BARE if like or base else ""),
                folder / name,
                aspect_ratio=str(wish["aspect"]) if wish.get("aspect") in ASPECTS else "1:1",
                image_size="2K",
                fmt="PNG" if wish.get("cut") and kind == "JPEG" else kind,
                background="transparent" if wish.get("cut") else None,
                ref_images=([("base", base)] if base else []) + like or None,
            )
        except (RuntimeError, ValueError, OSError) as error:
            return f"{name}: {error}"[:200]
        spent["pictures"] += 1
        return None

    orders = [(name, wish) for name, wish in _ordered(html).items() if not (folder / name).exists()]
    clips = [order for order in orders if order[0].lower().endswith(".mp4")]
    wanted = [order for order in orders if order not in clips][:most] + clips[:MOST_CLIPS]
    lost: list[str] = []
    with ThreadPoolExecutor(4) as pool:
        while wanted:
            ready = [order for order in wanted if not order[1].get("from") or (folder / order[1]["from"]).is_file()]
            if not ready:  # the first one failed, or was never ordered
                return lost + [f"{name}: there is no {wish['from']} to make it from" for name, wish in wanted]
            lost += [fault for fault in pool.map(one, ready) if fault]
            wanted = [order for order in wanted if order not in ready]
    return lost


# ---------------------------------------------------------------- looking


def _sheet(pictures: Sequence[Image.Image], width: int, columns: int) -> Image.Image:
    small = [picture.resize((width, round(picture.height * width / picture.width))) for picture in pictures]
    height, gap = max(picture.height for picture in small), 12
    rows = -(-len(small) // columns)
    columns = min(columns, len(small))
    sheet = Image.new("RGB", (columns * (width + gap) - gap, rows * (height + gap) - gap), "#888888")
    for number, picture in enumerate(small):
        sheet.paste(picture, (number % columns * (width + gap), number // columns * (height + gap)))
    return sheet


_LONG_ENOUGH = 240  # seconds for all looks at one piece. A light one needs less than one minute.
_TOO_HEAVY = "It is so heavy that the browser stood still and could not draw it. A view that is only grey is one of these. Do the same with far less work for each frame"


def _render(plan: dict[str, Any], folder: Path) -> tuple[list[Path], list[str]]:
    """Look at a piece the way people will: opened from the disk, on each of its screens. Also what the browser reports."""
    from dstack_tooling import launch_chromium, listen_for_errors
    from playwright.sync_api import TimeoutError, sync_playwright

    page_file, medium, device = folder / "index.html", plan["medium"], plan.get("device") or PHONE
    views: list[Path] = []
    broken: list[str] = []
    counted: dict[str, Any] = {}
    began = time.monotonic()

    def late() -> bool:
        if time.monotonic() - began < _LONG_ENOUGH:
            return False
        broken.append(_TOO_HEAVY)
        return True

    def shot(page: Any) -> Image.Image:
        try:
            return Image.open(io.BytesIO(page.screenshot(timeout=8000 if _TOO_HEAVY in broken else 40000))).convert(
                "RGB"
            )
        except TimeoutError:  # its maker has to know, and all other views are still worth a look
            broken.append(_TOO_HEAVY)
            return Image.new("RGB", (page.viewport_size["width"], page.viewport_size["height"]), "#777")

    def keep(picture: Image.Image, name: str) -> None:
        picture.save(folder / name, quality=88)
        views.append(folder / name)

    with sync_playwright() as driver:
        browser = launch_chromium(driver)

        def opened(
            width: int, height: int, *, scale: float = 1, phone: bool = False, touch: bool = False, state: str = ""
        ) -> Any:
            context = browser.new_context(
                viewport={"width": width, "height": height},
                device_scale_factor=scale,
                is_mobile=phone,
                has_touch=phone or touch,
            )
            page = context.new_page()
            errors = listen_for_errors(page)
            page.goto(page_file.resolve().as_uri() + state, wait_until="load", timeout=45000)
            page.evaluate("document.fonts.ready.then(() => true)")
            page.wait_for_timeout(1500)  # the first movement of the piece
            broken.extend(message[:200] for messages in errors.values() for message in messages)
            return page

        def alive(width: int, height: int, touch: bool) -> None:
            """What stands there one moment after the other: on arrival, while scrolling, under a pointer, after a tap."""
            phone = width < 700
            context = browser.new_context(viewport={"width": width, "height": height}, is_mobile=phone, has_touch=touch)
            page = context.new_page()
            page.goto(page_file.resolve().as_uri(), wait_until="domcontentloaded", timeout=45000)
            rows: list[tuple[str, list[Image.Image]]] = []
            arrival = []
            for wait in (100, 400, 700, 1300, 2000):
                page.wait_for_timeout(wait)
                arrival.append(shot(page))
            rows.append(("on arrival, during 4.5 seconds", arrival))
            pointer = []
            for step in range(5):
                page.mouse.move(width * (0.15 + 0.17 * step), height * (0.35 + 0.1 * (step % 3)), steps=6)
                page.wait_for_timeout(120)
                pointer.append(shot(page))
            if not touch:
                rows.append(("under a pointer that crosses the first view", pointer))
            whole = page.evaluate("document.documentElement.scrollHeight") - height
            for start in (0.0, 0.5) if whole > height else (0.0,) if whole > 0 else ():
                if late():
                    break
                moving = []
                for step in range(5):
                    page.evaluate(
                        "top => window.scrollTo({top, behavior: 'instant'})", whole * start + height * 0.2 * step
                    )
                    page.wait_for_timeout(120)
                    moving.append(shot(page))
                rows.append((f"while somebody scrolls, {'from the top' if not start else 'from the middle'}", moving))
            taps = page.locator("button:visible, [role=button]:visible, summary:visible, canvas:visible, video:visible")
            tapped = []
            for number in range(0 if late() else min(5, taps.count())):
                try:
                    taps.nth(number).click(timeout=800, no_wait_after=True)
                    page.wait_for_timeout(500)
                    tapped.append(shot(page))
                except Exception:  # it is covered, or gone after the last tap
                    continue
            if tapped:
                rows.append(("after a tap on each thing that takes one", tapped))
            tried = folder / TRIED
            if tried.is_file() and not late():
                page.goto(page_file.resolve().as_uri(), wait_until="load", timeout=45000)
                page.wait_for_timeout(1500)
                done: list[Image.Image] = [shot(page)]
                steps = json.loads(tried.read_text(encoding="utf-8"))
                _perform(page, steps, width, height, lambda: done.append(shot(page)))
                rows.append(("while somebody does what you say that people do, step by step", done[:15]))
            context.close()
            wide = 300 if phone else 420
            sheets = [(said, _sheet(pictures, wide, 5)) for said, pictures in rows]
            sheet = Image.new(
                "RGB", (max(s.width for _, s in sheets), sum(s.height + 34 for _, s in sheets)), "#444444"
            )
            draw, top = ImageDraw.Draw(sheet), 0
            for said, strip in sheets:
                draw.text((8, top + 5), said, fill="white", font=_load_font(18))
                sheet.paste(strip, (0, top + 30))
                top += strip.height + 34
            keep(sheet, "alive.jpg")

        def walk(page: Any, name: str, height: int, width: int, columns: int) -> None:
            """Every screen on the way down, the first one also by itself."""
            stops = _stops(page, height)
            if page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") > 1:
                broken.append(f"{name} scrolls sideways")
            broken.extend(f"on the {name}, words are cut off at the right: {text}" for text in page.evaluate(_CUT_OFF))
            counted[name] = []
            pictures = []
            for stop in stops:
                if pictures and late():
                    break
                page.evaluate("top => window.scrollTo({top, behavior: 'instant'})", stop)
                page.wait_for_timeout(600)
                counted[name].append(page.evaluate(_COUNT))
                pictures.append(shot(page))
            keep(_sheet(pictures, width, columns), f"{name}.jpg")
            pictures[0].save(folder / "first.jpg" if name != "phone" else folder / "first-phone.jpg", quality=90)

        if plan["size"]:
            width, height = plan["size"]
            page = opened(_CSS_WIDTH, round(height * _CSS_WIDTH / width), scale=width / _CSS_WIDTH)
            picture = shot(page)
            picture.save(folder / f"{medium}.png")
            picture.thumbnail((1600, 1600))
            keep(picture, "first.jpg")
        elif medium == "screen":
            size, small = (device["width"], device["height"]), device["width"] < 700
            look = {"phone": small, "touch": device["touch"], "scale": 2 if small else 1}
            cell, columns = (780, 3) if small else (1200, 2)
            walk(opened(*size, **look), "screen", device["height"], cell, columns)
            seen = [shot(opened(*size, **look, state=f"#{number}")) for number in range(1, 5)]
            states = [one for number, one in enumerate(seen) if number and one.tobytes() != seen[0].tobytes()]
            if states:
                keep(_sheet(states, cell, columns), "states.jpg")
        elif medium == "slides":
            page = opened(1920, 1080)
            tops = page.evaluate(
                """() => [...document.querySelectorAll('body *')].map(e => e.getBoundingClientRect())
                    .filter(r => Math.abs(r.width - 1920) < 4 && Math.abs(r.height - 1080) < 4)
                    .map(r => Math.round(r.top + scrollY)).sort((a, b) => a - b)
                    .filter((top, i, all) => i === 0 || top - all[i - 1] > 500)"""
            )
            if len(tops) < 2:
                broken.append("no slides of 1920 x 1080 were found")
                walk(page, "slides", 1080, 960, 2)
            else:
                pictures, counted["slides"] = [], []
                for top in tops[:MOST_VIEWS]:
                    page.evaluate("top => window.scrollTo({top, behavior: 'instant'})", top)
                    page.wait_for_timeout(600)
                    counted["slides"].append(page.evaluate(_COUNT))
                    pictures.append(shot(page))
                keep(_sheet(pictures, 960, 2), "slides.jpg")
                pictures[0].save(folder / "first.jpg", quality=90)
            small = opened(1280, 720)
            if small.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth") > 1:
                broken.append("on a laptop of 1280 x 720 the slides are cut off: scale each slide to the window")
        else:
            walk(opened(1440, 900), "laptop", 900, 900, 2)
            walk(opened(390, 844, phone=True), "phone", 844, 330, 6)
        if medium in ALIVE and not late():
            alive(*((*size, device["touch"]) if medium == "screen" else (1200, 750, False)))
        browser.close()
    (folder / COUNTED).write_text(json.dumps(counted), encoding="utf-8")
    return views, list(dict.fromkeys(broken))[:6]


def _overview(folder: Path, plan: dict[str, Any]) -> Path | None:
    """All first looks on one sheet: a row for each draft, a column for each version."""
    rows = [
        [(f"{number} / {one.name}", Image.open(one / "first.jpg").convert("RGB")) for one in _versions(folder / str(number))
         if (one / "seen.json").is_file() and (one / "first.jpg").is_file()][-3:]
        for number in range(1, len(plan["ideas"]) + 1)
    ]  # fmt: skip
    rows = [row for row in rows if row]
    if not rows:
        return None
    device = plan.get("device") or PHONE
    wide = plan["medium"] in ("page", "slides", "story", "chart") or (
        plan["medium"] == "screen" and device["width"] > device["height"]
    )
    flat = [entry for row in rows for entry in row]
    cell, top, gap = 700 if wide else 460, 34, 12
    tall = max(round(picture.height * cell / picture.width) for _, picture in flat)
    columns = max(map(len, rows))
    if not wide:  # upright pieces: a column for each draft, the versions below each other
        rows = [[row[at] for row in rows if at < len(row)] for at in range(columns)]
        columns = max(map(len, rows))
    sheet = Image.new("RGB", (columns * (cell + gap) + gap, len(rows) * (tall + top + gap) + gap), "#888888")
    draw, font = ImageDraw.Draw(sheet), _load_font(20)
    for y, row in enumerate(rows):
        for x, (name, picture) in enumerate(row):
            left, upper = gap + x * (cell + gap), gap + y * (tall + top + gap)
            draw.text((left, upper + 4), name, fill="white", font=font)
            sheet.paste(picture.resize((cell, round(picture.height * cell / picture.width))), (left, upper + top))
    sheet.save(folder / "all.jpg", quality=88)
    return folder / "all.jpg"


def _versions(draft: Path) -> list[Path]:
    """The versions that are there, oldest first."""
    found = [one for one in draft.glob("v*") if one.name[1:].isdigit() and (one / "index.html").is_file()]
    return sorted(found, key=lambda one: int(one.name[1:]))


# ---------------------------------------------------------------- the two actions

_BY_HAND = (
    f"Make pictures with the image tool that you have, at most {MOST_PICTURES}, and save them next to the file. If the tool can, "
    "also cut things out on a transparent ground, and make a short film out of a picture. A picture that code has to read, also "
    "for WebGL, goes into the file as a data address. Draw in code if you have "
    "none, or if the idea is stronger that way. If the same thing is in two pictures, give the first one to the tool and change "
    "only what happens to it. Say in each prompt what is seen, from where, in what light, on what material, "
    "what stays empty for words, and what may not be in it. Words, figures, controls and charts are code."
)
_ANSWER = "Answer with the complete file only: one HTML document, no explanation."
_WHOLE = "Answer with the complete new file only, with its pictures block as before: one HTML document, no explanation."
_CODE_ONLY = "Everything is drawn in code. There are no picture files."


def _means(plan: dict[str, Any], by_hand: bool) -> str:
    """What the piece may be made of. An agent has its own tool for pictures, and a model alone has to order them."""
    tried = ""
    if plan["medium"] in ALIVE:
        tried = "\n" + (
            _TRY
            if not by_hand
            else _TRY.replace(" in the head.", f", saved next to the file as {TRIED}, without the tag.")
        )
    return (_CODE_ONLY if plan["medium"] in ANSWERS else f"{_BY_HAND if by_hand else _PICTURES}\n{_TRUE}") + tried


def _with_data(brief: str, data: str | Path | None, medium: str) -> tuple[str, str | None]:
    """The request with its data, and the file that a living piece reads it from."""
    if data is None:
        return brief.strip(), None
    table, fresh = _text(data), None
    if medium in ALIVE and Path(data).suffix.lower() == ".json":
        try:
            fresh = f"window.DATA = {json.dumps(json.loads(table), ensure_ascii=False)};\n"
        except ValueError as error:
            raise ValueError(f"{data} is not valid JSON: {error}") from None
    return f"{brief.strip()}\n\n{_LIVE_DATA if fresh else 'The data:'}\n{table}", fresh


def _same_request(kept: dict[str, Any], plan: dict[str, Any]) -> bool:
    """The words of the person and the data. How dstack explains data.js can change between two versions of it."""

    def asked(one: dict[str, Any]) -> tuple[str, str]:
        return one["medium"], re.sub(r"\nThe data lies next to your file as data\.js.*\n", "\n", one["brief"])

    return asked(kept) == asked(plan)


def make_drafts(
    folder: str | Path,
    medium: str,
    brief: str,
    *,
    data: str | Path | None = None,
    taste: str | Path | None = None,
    ideas: int = 4,
    looks: Sequence[int] = (),
    plays: Sequence[int] = (),
    way: str | None = None,
    size: str | None = None,
    fonts: str | Path | None = None,
    backend: str = "local",
    model: str = DEFAULT_MAKER,
) -> dict[str, Any]:
    """Ideas, and a direction for each: words, views and look. Its maker builds it, and then what it had turned down. An
    editor who made none of it says which one to go on from and what goes.

    Run it again to go on where it stopped."""
    if not brief.strip():
        raise ValueError(
            "--brief is empty. Give the whole request, with its facts, in the words of the person who asks."
        )
    if not 1 <= ideas <= 6:
        raise ValueError("--ideas takes a number from 1 to 6.")
    if medium == "chart" and data is None:
        raise ValueError("A chart needs --data <file> with the table that it is made from, as text.")
    if size and medium not in _CANVAS:
        raise ValueError(f"--size is for {' and '.join(_CANVAS)}. A {KINDS[medium][0]} has its own sizes.")
    if way is not None and way not in WAYS:
        raise ValueError(f"There is no way called '{way}'. There are: {', '.join(sorted(WAYS))}.")
    if way is not None and (looks or plays):
        raise ValueError("--way is for ideas that are still to be found, and --looks and --plays bring their own.")
    if looks and plays:
        raise ValueError("Take --looks or --plays, not both. Say with 'drafts change' what you like about the other.")
    target = Path(folder)
    sheet = _stylesheet(fonts)
    whole, fresh = _with_data(brief, data, medium)
    plan: dict[str, Any] = {
        "medium": medium,
        "brief": whole,
        "taste": _text(taste) if taste else "",
        "size": _size(size) or _CANVAS.get(medium),
        "way": way,
        "everybody_makes": [],
        "all": [],
        "ideas": [],
    }
    record = target / RECORD
    chosen = _chosen_plays(target, plan, plays) if plays else _chosen_looks(target, plan, looks)
    if record.is_file():
        old = json.loads(record.read_text(encoding="utf-8"))
        if not _same_request(old, plan):
            raise ValueError(f"{record} holds drafts for another request. Choose another folder.")
        plan |= {key: old[key] for key in ("everybody_makes", "all", "ideas", "size", "device") if key in old}
        if way is not None and plan["ideas"] and way not in {idea.get("way") for idea in plan["ideas"]}:
            raise ValueError(
                f"The ideas in {record} are chosen already, and none is told as {way}. Take another folder."
            )
    target.mkdir(parents=True, exist_ok=True)
    if fresh:
        (target / DATA).write_text(fresh, encoding="utf-8")
    spent = {"calls": 0, "input_tokens": 0, "output_tokens": 0, "pictures": 0}

    kind = "play" if plays else "look"
    plan["ideas"] += [one for one in chosen if one[kind] not in {there.get(kind) for there in plan["ideas"]}]
    if not plan["ideas"]:
        given = target / "ideas.json"
        if backend == "gemini":
            answer = _ask_maker(_ideas_note(plan, ideas), (), model, spent)
        elif given.is_file():
            answer = given.read_text(encoding="utf-8")
        else:
            (target / "ideas-note.txt").write_text(_ideas_note(plan, ideas), encoding="utf-8")
            return {
                "ok": True,
                "note": str(target / "ideas-note.txt"),
                "next": f"Give this note, and nothing else, to a new agent with your strongest model. Save its JSON as {given}. "
                "Then run this command again.",
            }
        plan |= _read_ideas(answer, ideas, way)
    _save(record, plan)
    new = [one for n, one in enumerate(plan["ideas"], 1) if "direction" not in one and not _versions(target / str(n))]
    if new:
        note = _direct_note(plan, new, sheet)
        given = target / "directions.json"
        if backend == "gemini":
            answer = _ask_maker(note, (), model, spent)
        elif given.is_file():
            answer = given.read_text(encoding="utf-8")
        else:
            (target / "directions-note.txt").write_text(note, encoding="utf-8")
            return {
                "ok": True,
                "note": str(target / "directions-note.txt"),
                "next": f"Give this note, and nothing else, to a new agent with your strongest model. Save its JSON as {given}. "
                "Then run this command again.",
            }
        for idea, told in zip(new, read_directions(answer, len(new)), strict=True):
            idea["direction"] = told
        given.unlink(missing_ok=True)  # another idea that is chosen later needs its own
        _save(record, plan)

    if backend == "local":
        return _go_on_by_hand(target, plan, sheet)

    def build(number: int) -> tuple[int, str]:
        idea, here = plan["ideas"][number - 1], target / str(number)
        try:
            if not _versions(here):
                shown = _bring_sketch(target, idea, here / "v1")
                works = here / originals.FOLDER
                told = idea.get("direction") or {}
                ask = lambda note, seen=(): _ask_maker(note, seen, model, spent)  # noqa: E731
                masters = originals.bring(
                    told.get("school"), works, f"The piece: {idea['idea']}", ask, told.get("look", "")
                )
                if said := originals.look(works):  # by somebody who had the work in front of them
                    told["look"] = said
                shown += _bring_frames(_drawn(target, plan, number, spent), here / "v1")
                note = _make_note(plan, idea, sheet, drawn=any(one.stem.startswith("meant") for one in shown))
                note = f"{originals.text(works)}{_ORDER_LIKE if masters else ''}\n{note}"
                _write(here / "v1", _ask_maker(note, [*masters, *shown], model, spent), sheet, spent)
            if len(_versions(here)) == 1:
                _dare(plan, here, _versions(here)[0], idea, sheet, model, spent)
            if len(_versions(here)) == 2:
                _look_again(plan, here, _versions(here)[-1], idea, "", sheet, model, spent, dared=True)
            _proof(plan, _versions(here)[-1], model, spent)
        except (RuntimeError, OSError) as error:
            return number, str(error)[:300]
        return number, ""

    with ThreadPoolExecutor(4) as pool:
        lost = {number: why for number, why in pool.map(build, range(1, len(plan["ideas"]) + 1)) if why}
    return _hand_back(target, plan, lost, spent)


def find_draft(folder: str | Path, draft: str) -> tuple[Path, dict[str, Any], Path, Path]:
    """The folder, its plan, one draft, and the version of it that was named, or the last one."""
    target = Path(folder)
    record = target / RECORD
    if not record.is_file():
        raise FileNotFoundError(f"No drafts found in {target}. Run 'drafts make' first.")
    number, _, version = draft.partition("/")
    here = target / number
    known = _versions(here) if number.isdigit() else []
    start = next((one for one in known if one.name == version), None) if version else (known[-1] if known else None)
    if start is None:
        there = [
            f"{one.parent.name}/{one.name}" for one in sorted(target.glob("*/v*")) if (one / "index.html").is_file()
        ]
        raise ValueError(f"There is no draft {draft}. There are: {', '.join(there) or 'none yet'}.")
    return target, json.loads(record.read_text(encoding="utf-8")), here, start


def change_draft(
    folder: str | Path,
    draft: str,
    say: str,
    *,
    fonts: str | Path | None = None,
    backend: str = "local",
    model: str = DEFAULT_MAKER,
) -> dict[str, Any]:
    """The next version of one draft, by what the user says about it. The versions before it stay."""
    if not say.strip():
        raise ValueError("--say is empty. Give the words of the user, not your own summary.")
    target, plan, here, start = find_draft(folder, draft)
    known, number = _versions(here), here.name
    idea, sheet = plan["ideas"][int(number) - 1], _stylesheet(fonts) or _own_stylesheet(start)
    if backend == "local":
        views, broken = _seen(plan, start)
        new = here / f"v{int(known[-1].name[1:]) + 1}"
        _copy(start, new, sheet)
        note = _look_note(plan, idea, [str(view) for view in views], broken, say.strip(), sheet, by_hand=True)
        note += _count_note({"": start}) + system_text(here)
        (new / "note.txt").write_text(note + f"\nThe file is {new / 'index.html'}. Change it there.", encoding="utf-8")
        return {
            "ok": True,
            "note": str(new / "note.txt"),
            "next": f"Do what the note says, in {new}. {start} stays as it is.",
        }
    spent = {"calls": 0, "input_tokens": 0, "output_tokens": 0, "pictures": 0}
    new = _look_again(plan, here, start, idea, say.strip(), sheet, model, spent)
    _proof(plan, new, model, spent)
    return _hand_back(target, plan, {}, spent)


def _go_on_by_hand(target: Path, plan: dict[str, Any], sheet: Path | None) -> dict[str, Any]:
    """Without a model of its own, dstack writes the notes, and the agent that called it hands them out."""
    again = "Then run this command again."
    todo = []
    for number, idea in enumerate(plan["ideas"], start=1):
        first = target / str(number) / "v1"
        if not (first / "index.html").is_file():
            first.mkdir(parents=True, exist_ok=True)
            _link_fonts(first, sheet)
            _bring_data(first)
            _bring_sketch(target, idea, first)
            note = _make_note(plan, idea, sheet, first / "index.html")
            works = target / str(number) / originals.FOLDER
            masters = originals.bring((idea.get("direction") or {}).get("school"), works)
            note = originals.text(works) + "".join(f"{one}\n" for one in masters) + note
            (first / "note.txt").write_text(note, encoding="utf-8")
            todo.append(str(first / "note.txt"))
    if todo:
        return {
            "ok": True,
            "notes": todo,
            "next": "Give each note, and nothing else, to a new agent of its own, all at the same time. If you have no other "
            f"agents, work through them one after the other. {again}",
        }
    for number, idea in enumerate(plan["ideas"], start=1):
        here = target / str(number)
        done = _versions(here)
        if len(done) != 2 or _same(*done) or (here / EDITED).is_file():
            continue
        seen = [f"{one.name} {view}" for one in done for view in _seen(plan, one, fresh=one is done[-1])[0]]
        note = _edit_note(plan, idea, here, seen) + "\nOpen these pictures first, and nothing else in these folders."
        (here / "edit-note.txt").write_text(note, encoding="utf-8")
        todo.append(str(here / "edit-note.txt"))
    if todo:
        return {
            "ok": True,
            "notes": todo,
            "next": "Give each note, and nothing else, to a new agent that has made none of the drafts. Save its JSON next to "
            f"the note as {EDITED}. {again}",
        }
    for number, idea in enumerate(plan["ideas"], start=1):
        here = target / str(number)
        done = _versions(here)
        if len(done) > 1 and _same(done[-1], done[-2]) and (done[-1] / "note.txt").is_file():
            todo.append(str(done[-1] / "note.txt"))  # nobody has worked on it yet
            continue
        if len(done) > 2:
            continue
        views, broken = _seen(plan, done[-1])
        new = here / f"v{len(done) + 1}"
        _copy(done[-1], new, sheet)
        if len(done) == 1:
            seen = [str(view) for view in views]
            note = _dare_note(plan, idea, seen, _noted(done[0]), sheet, by_hand=True) + _count_note({"": done[0]})
        else:
            seen = [f"v1 {view}" for view in _seen(plan, done[0])[0]] + [f"v2 {view}" for view in views]
            edit = read_edit((here / EDITED).read_text(encoding="utf-8"))
            note = _look_note(plan, idea, seen, broken, "", sheet, by_hand=True, edit=edit)
        note += f"\nOpen these pictures first. The file is {new / 'index.html'}. Change it there, and look again."
        (new / "note.txt").write_text(note, encoding="utf-8")
        todo.append(str(new / "note.txt"))
    if todo:
        return {"ok": True, "notes": todo, "next": f"Give each note to the agent that made this draft. {again}"}
    for number in range(1, len(plan["ideas"]) + 1):
        _seen(plan, _versions(target / str(number))[-1], fresh=True)
    return _hand_back(target, plan, {}, None)


def _dare(
    plan: dict[str, Any],
    here: Path,
    first: Path,
    idea: dict[str, Any],
    sheet: Path | None,
    model: str,
    spent: dict[str, int],
) -> Path:
    views, _ = _seen(plan, first)
    note = _dare_note(plan, idea, [view.stem for view in views], _noted(first), sheet) + _count_note({"": first})
    html = (first / "index.html").read_text(encoding="utf-8")
    answer = _ask_maker(f"{note}\n{_WHOLE}\n\nYour file is:\n{html}", views, model, spent)
    second = here / "v2"
    _copy(first, second, sheet, without_page=True)
    _write(second, answer, sheet, spent)
    return second


def _same(one: Path, other: Path) -> bool:
    return (one / "index.html").read_bytes() == (other / "index.html").read_bytes()


_PROOF = """This piece is finished, and nobody has seen it in this state. You see it now: {views}.{alive}
The request was:
{brief}{size}
{faults}
Do not judge its taste. What is bold, odd, large, loud or slow stays exactly as it is. Go through every view slowly, from top to bottom, and find only what does not work:
- a word that cannot be read, because of what lies behind it or in front of it, because it moves, or because it is too small from where people stand;
- a part that is torn, empty, flickering or drawn wrongly, or that hides another one;
- a control that does nothing, or does something else than it says;
- a figure, a name or a claim that is not in the request and does not follow from it, also in a label, a message after a tap or a text for people who cannot see the picture.
Find the cause of each in the file and repair the cause, in the smallest way that keeps everything else as it is.

Answer with this JSON and nothing else: {{"repairs": [{{"wrong": "what does not work, and where", "old": "a passage of the file, copied exactly, that stands there only once", "new": "what comes in its place"}}]}}. A repair that needs several places is several entries. If everything works, the list is empty.

The file is:
{html}"""
PROOF = "repaired.json"
DATA = "data.js"
_LIVE_DATA = """The data lies next to your file as data.js, which sets window.DATA. Load it with <script src="data.js"></script> before your own script, and build everything that comes from it out of window.DATA when the page opens: every entry, count, date and link. Do not copy it into your file. It is replaced by a newer one without you, with more in it or less, and the design has to hold then too. Its fields are what you know, not a form to fill in: say each thing once, where it means something, in a sentence instead of under a label. This is what is in it now, so that you know it well:"""


def _proof(plan: dict[str, Any], version: Path, model: str, spent: dict[str, int]) -> None:
    """The last version has been seen by nobody. Its maker looks at it, and repairs in place what does not work."""
    if (version / PROOF).is_file():
        return
    done: list[str] = []
    page = version / "index.html"
    for _ in range(2):  # what is repaired is looked at too
        views, broken = _seen(plan, version)
        html = page.read_text(encoding="utf-8")
        note = _PROOF.format(
            views=", ".join(view.stem for view in views),
            alive=_ALIVE_VIEW if plan["medium"] in ALIVE else "",
            brief=plan["brief"],
            size=_size_note(plan),
            faults="The browser reports: " + " | ".join(broken) + "\n" if broken else "",
            html=html,
        )
        better, repaired = _repair(html, _ask_maker(note, views, model, spent))
        if better == html:
            break
        page.write_text(better, encoding="utf-8")
        if len(_seen(plan, version, fresh=True)[1]) > len(broken):  # the repair broke something else
            page.write_text(html, encoding="utf-8")
            _seen(plan, version, fresh=True)
            break
        done += repaired
    (version / PROOF).write_text(json.dumps(done, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _repair(html: str, answer: str) -> tuple[str, list[str]]:
    found = re.search(r"\{.*\}", answer, re.S)
    try:
        repairs = json.loads(found[0]).get("repairs") if found else []
    except (json.JSONDecodeError, AttributeError):
        repairs = []
    asked, done = html, []
    for one in repairs if isinstance(repairs, list) else ():
        old, new = (one.get("old"), one.get("new")) if isinstance(one, dict) else (None, None)
        if isinstance(old, str) and isinstance(new, str) and old != new and asked.count(old) == html.count(old) == 1:
            html = html.replace(old, new)
            done.append(str(one.get("wrong", "")))
    return html, done


def _noted(version: Path) -> list[dict[str, Any]]:
    file = version / DECIDED
    return _read_decisions(file.read_text(encoding="utf-8")) if file.is_file() else []


def _look_again(
    plan: dict[str, Any],
    here: Path,
    start: Path,
    idea: dict[str, Any],
    said: str,
    sheet: Path | None,
    model: str,
    spent: dict[str, int],
    dared: bool = False,
) -> Path:
    views, broken = _seen(plan, start)
    html = (start / "index.html").read_text(encoding="utf-8")
    names = [view.stem for view in views]
    both, edit = "", None
    masters, works = originals.there(here / originals.FOLDER), originals.text(here / originals.FOLDER)
    if dared:
        first = here / "v1"
        before = _seen(plan, first)[0]
        names = [f"v1 {view.stem}" for view in before] + [f"v2 {view.stem}" for view in views]
        views = [*before, *views]
        frames = sorted((here / "frames").glob("meant-*.jpg"), key=lambda file: file.stem)
        names, views = [*(frame.stem for frame in frames), *names], [*frames, *views]
        both = f"\n\nYour file of v1 was:\n{(first / 'index.html').read_text(encoding='utf-8')}\n\nYour file of v2 is:\n{html}"
        names, views = [*(one.stem for one in masters), *names], [*masters, *views]
        kept = here / EDITED
        if not kept.is_file():
            kept.write_text(
                _ask_maker(works + _edit_note(plan, idea, here, names), views, model, spent, names), encoding="utf-8"
            )
        edit = read_edit(kept.read_text(encoding="utf-8"))
    elif masters:
        names, views = [*(one.stem for one in masters), *names], [*masters, *views]
    note = works + (_ORDER_LIKE if masters else "") + _look_note(plan, idea, names, broken, said, sheet, edit=edit)
    note += "" if dared else _count_note({"": start}) + system_text(here)  # the editor had the numbers
    answer = _ask_maker(
        f"{note}\n{_WHOLE}{both or f'{chr(10)}{chr(10)}Your file is:{chr(10)}{html}'}", views, model, spent, names
    )
    new = here / f"v{int(_versions(here)[-1].name[1:]) + 1}"
    _copy(start, new, sheet, without_page=True)
    _write(new, answer, sheet, spent)
    return new


_LAZY = """async () => {
  const late = [...document.images].filter(one => one.loading === 'lazy' && !one.complete);
  late.forEach(one => { one.loading = 'eager'; });
  const all = Promise.all(late.map(one => new Promise(done => { one.addEventListener('load', done); one.addEventListener('error', done); })));
  await Promise.race([all, new Promise(done => setTimeout(done, 5000))]);
}"""


def _stops(page: Any, height: int) -> list[int]:
    """Where to look on the way down. A page that is too long to see all of it is seen from its top to its end."""
    page.evaluate(_LAZY)  # before they are there, nobody knows how long it is
    whole = page.evaluate("document.documentElement.scrollHeight")
    stops = list(range(0, max(1, whole - height + 1), height))
    if stops[-1] < whole - height - 40:
        stops.append(whole - height)
    if len(stops) <= MOST_VIEWS:
        return stops
    rest = MOST_VIEWS - 3
    return stops[:3] + [stops[2 + round(at * (len(stops) - 3) / rest)] for at in range(1, rest + 1)]


def _seen(plan: dict[str, Any], version: Path, *, fresh: bool = False) -> tuple[list[Path], list[str]]:
    """Reuse a look only while its sources, render size and saved views are still there."""
    digest = hashlib.sha256(json.dumps([plan["medium"], plan["size"], plan.get("device")]).encode())
    for file in sorted(version.rglob("*")):
        if file.is_file() and file.relative_to(version).as_posix() not in _GENERATED:
            digest.update(json.dumps(file.relative_to(version).as_posix()).encode())
            with file.open("rb") as asset:
                digest.update(hashlib.file_digest(asset, "sha256").digest())
    inputs = digest.hexdigest()
    kept = version / "seen.json"
    if kept.is_file() and not fresh:
        try:
            old = json.loads(kept.read_text(encoding="utf-8"))
        except ValueError:
            old = None
        if isinstance(old, dict) and old.get("inputs") == inputs and old.get("views") and "broken" in old:
            required = [*old["views"], "first.jpg"]
            if plan["medium"] in _CANVAS:
                required.append(f"{plan['medium']}.png")
            if all(name in _GENERATED and (version / name).is_file() for name in required):
                return [version / name for name in old["views"]], old["broken"]
    # A partial render must not leave a valid-looking cache for the previous contents.
    kept.unlink(missing_ok=True)
    with _BROWSERS:
        try:
            views, broken = _render(plan, version)
        except Exception as error:
            if not type(error).__module__.startswith("playwright"):
                raise
            # One heavy piece must not take the others down with it.
            raise RuntimeError(f"The browser could not photograph {version}: {str(error).splitlines()[0]}") from error
    kept.write_text(
        json.dumps({"inputs": inputs, "views": [view.name for view in views], "broken": broken}), encoding="utf-8"
    )
    return views, broken


def _write(folder: Path, answer: str, sheet: Path | None, spent: dict[str, int]) -> None:
    found = re.search(r"<!DOCTYPE html.*</html>", answer, re.S | re.I)
    if not found:
        raise RuntimeError("The answer holds no complete HTML document. Run the command again.")
    folder.mkdir(parents=True, exist_ok=True)
    _link_fonts(folder, sheet)
    _bring_data(folder)
    html, decided = _take_decisions(found[0])
    if decided:
        (folder / DECIDED).write_text(json.dumps(decided, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    html = _take_steps(folder, html)
    lost = _take_pictures(folder, html, spent)
    _readable(folder, html)
    (folder / "index.html").write_text(html, encoding="utf-8")
    if lost:
        (folder / "missing.txt").write_text("\n".join(lost), encoding="utf-8")


def _read_decisions(text: str) -> list[dict[str, Any]]:
    try:
        said = json.loads(text)
    except json.JSONDecodeError:
        return []
    return [one for one in said if isinstance(one, dict) and one.get("open")] if isinstance(said, list) else []


def _take_decisions(html: str) -> tuple[str, list[dict[str, Any]]]:
    """The page without the notes of its maker, and the notes. Nobody who visits the page should get them."""
    block = r"[ \t]*<script[^>]*id=[\"']decisions[\"'][^>]*>(.*?)</script>\n?"
    found = re.search(block, html, re.S)
    return (re.sub(block, "", html, flags=re.S), _read_decisions(found[1])) if found else (html, [])


_ORDER_LIKE = (
    "Every picture that you order gets this work beside its prompt, so say what it shows and how it is cropped, and not in which "
    'style. A picture that needs another hand gets "like": false.\n'
)


def _take_steps(folder: Path, html: str) -> str:
    """What the maker wants to see tried goes to the camera, and not to the people who visit the page."""
    block = r"[ \t]*<script[^>]*id=[\"']try[\"'][^>]*>(.*?)</script>\n?"
    found = re.search(block, html, re.S)
    try:
        steps = json.loads(found[1]) if found else []
    except json.JSONDecodeError:
        steps = []
    if isinstance(steps, list) and steps:
        (folder / TRIED).write_text(json.dumps([one for one in steps if isinstance(one, dict)]), encoding="utf-8")
    return re.sub(block, "", html, flags=re.S)


def _decided(target: Path, plan: dict[str, Any]) -> Path | None:
    """What was decided and never asked for, in one list that the user can disagree with."""

    def line(value: Any) -> str:
        return " ".join(str(value).split())

    lines = []
    if plan.get("all"):
        lines += ["## Which ideas to build", "", "Built:"]
        lines += [f"{number}. {line(idea['idea'])}" for number, idea in enumerate(plan["ideas"], start=1)]
        lines += ["", "Found and left, or built in another form:", *(f"- {line(one)}" for one in plan["all"])]
        lines += ["", "Forbidden as what everybody makes:", *(f"- {line(one)}" for one in plan["everybody_makes"]), ""]
    for number in range(1, len(plan["ideas"]) + 1):
        for version in _versions(target / str(number)):
            made = _noted(version)
            if made:
                lines += [f"## Draft {number}, {version.name}", ""]
            for one in made:
                others = one.get("instead") or []
                others = [others] if isinstance(others, str) else others
                lines += [
                    f"- **{line(one['open'])}** {line(one.get('chose', ''))}",
                    f"  - Instead: {'; '.join(map(line, others)) or 'nothing was noted'}",
                    f"  - Why: {line(one.get('why', 'not noted'))}",
                ]
            lines += [""] if made else []
    if not lines:
        return None
    note = "What the makers of these drafts decided that the request left open. They wrote it themselves while working."
    file = target / "decisions.md"
    file.write_text("\n".join(["# Decisions of taste and design", "", note, "", *lines]), encoding="utf-8")
    return file


def _copy(old: Path, new: Path, sheet: Path | None, *, without_page: bool = False) -> None:
    """The pictures and fonts of the last version, and its page. Not what was seen or noted then."""
    skip = [*_GENERATED, *(["index.html"] if without_page else [])]
    shutil.copytree(old, new, ignore=shutil.ignore_patterns(*skip), dirs_exist_ok=True)
    _link_fonts(new, sheet)


def _link_fonts(folder: Path, sheet: Path | None) -> None:
    """The stylesheet and the font files that it names, so that a draft can be moved or sent as it is."""
    if sheet is None or (folder / sheet.name).exists():
        return
    folder.mkdir(parents=True, exist_ok=True)
    root = sheet.parent.resolve()
    for name in set(re.findall(r"url\([\"']?([^\"')]+)", sheet.read_text(encoding="utf-8"))):
        source = (root / name).resolve()
        if "://" in name or name.startswith("data:") or not source.is_relative_to(root) or not source.is_file():
            continue
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, folder / name)
    shutil.copyfile(sheet, folder / sheet.name)


def _own_stylesheet(version: Path) -> Path | None:
    return next(
        (file for file in sorted(version.glob("*.css")) if "@font-face" in file.read_text(encoding="utf-8")), None
    )


def _hand_back(
    target: Path, plan: dict[str, Any], lost: dict[int, str], spent: dict[str, int] | None
) -> dict[str, Any]:
    drafts = []
    for number, idea in enumerate(plan["ideas"], start=1):
        versions = _versions(target / str(number))
        broken = {one.name: _seen(plan, one)[1] for one in versions if (one / "seen.json").is_file()}
        entry: dict[str, Any] = {"draft": number, "idea": idea["idea"]}
        if _borrowed(idea):
            entry["way"] = idea["way"]
        entry["versions"] = [str(one / "index.html") for one in versions]
        if (idea.get("direction") or {}).get("missing"):
            entry["ask_the_user"] = idea["direction"]["missing"]
        if any(broken.values()):
            entry["broken"] = {name: faults for name, faults in broken.items() if faults}
        missing = [
            f"{one.name}: {(one / 'missing.txt').read_text('utf-8')}"
            for one in versions
            if (one / "missing.txt").is_file()
        ]
        if missing:
            entry["missing_pictures"] = missing
        repaired = {
            one.name: json.loads((one / PROOF).read_text("utf-8")) for one in versions if (one / PROOF).is_file()
        }
        if any(repaired.values()):
            entry["repaired"] = {name: faults for name, faults in repaired.items() if faults}
        if number in lost:
            entry["failed"] = lost[number]
        drafts.append(entry)
    sheet, decided = _overview(target, plan), _decided(target, plan)
    result: dict[str, Any] = {"ok": not lost, "drafts": drafts, "all": str(sheet) if sheet else None}
    if decided:
        result["decisions"] = str(decided)
    if spent is not None:
        result["used"] = spent
    if lost:
        result["next"] = "Run the same command again. It only makes what is missing."
        return result
    result["next"] = (
        "Open every draft yourself, all the way down. Repair with 'drafts change' what is only a little sloppy: a thing that "
        "changes from picture to picture, words in a halo or against an edge. 'decisions' lists what was decided without the "
        "user, with the other options: give them the ones that matter for the draft that they like. Then show the user all of them, the boldest "
        "first. Say which ones you would drop and why (contrived, sloppy, tame), but let them do it: a user circled two "
        "drafts that an agent had marked down as too dark and as saying too little. Do not ask critics. When they have "
        "chosen, run 'drafts change' with their own words, and 'ways keep' for next time. If they are away, finish the "
        "boldest, never the tidiest, copy its folder to where they want the piece, and say where the others are."
    )
    return result


def _chosen_looks(target: Path, plan: dict[str, Any], numbers: Sequence[int]) -> list[dict[str, Any]]:
    """The sketches that the person chose, as ideas. The sketch comes with each."""
    if not numbers:
        return []
    record = target / "sketches" / "sketches.json"
    if not record.is_file():
        raise ValueError(f"There are no sketches in {target}. Run 'drafts sketch' first, or leave --looks out.")
    kept = json.loads(record.read_text(encoding="utf-8"))
    if not _same_request(kept, plan):
        raise ValueError(
            "The sketches are for another request. Give the same --brief and --medium as for the sketches."
        )
    wrong = [number for number in numbers if not 1 <= number <= len(kept["looks"])]
    if wrong:
        raise ValueError(f"There is no look {wrong[0]}. There are {len(kept['looks'])}.")
    plan["device"] = kept.get("device") or PHONE
    return [kept["looks"][number - 1] | {"look": number} for number in numbers]


def _chosen_plays(target: Path, plan: dict[str, Any], numbers: Sequence[int]) -> list[dict[str, Any]]:
    """The things to play with that the person chose, as ideas, each with its code."""
    record = target / "play" / RECORD
    if not record.is_file():
        raise ValueError(f"There is nothing to play with in {target}. Run 'drafts play' first, or leave --plays out.")
    kept = json.loads(record.read_text(encoding="utf-8"))
    if not _same_request(kept, plan):
        raise ValueError("The plays are for another request. Give the same --brief, --data and --medium as for them.")
    chosen = []
    for number in numbers:
        made = _versions(target / "play" / str(number)) if 1 <= number <= len(kept["ideas"]) else []
        if not made:
            raise ValueError(f"There is no play {number}. There are {len(kept['ideas'])}.")
        code = (made[-1] / "index.html").read_text(encoding="utf-8")
        chosen.append(kept["ideas"][number - 1] | {"play": number, "code": code})
    plan["device"] = kept.get("device") or PHONE
    return chosen


def _drawn(target: Path, plan: dict[str, Any], number: int, spent: dict[str, int]) -> list[Path]:
    """The director's views, drawn before anything is built. Code that places things unseen places them small and safe.

    What cannot be drawn is left out: the words of the director are there as well."""
    idea, folder = plan["ideas"][number - 1], target / str(number) / "frames"
    views = [view for view in (idea.get("direction") or {}).get("views", ()) if isinstance(view, dict)][:MOST_FRAMES]
    if plan["medium"] in ANSWERS or idea.get("look") or idea.get("play") or not views:
        return []
    from dstack_media import generate_nb3_image

    upright = plan["medium"] == "picture"

    def draw(name: str, view: dict[str, Any], first: Path | None = None) -> None:
        file = folder / f"{name}.jpg"
        if file.is_file():
            return
        phone = name.endswith("phone")
        try:
            generate_nb3_image(
                frame_prompt(
                    idea["direction"], idea["idea"], view, KINDS[plan["medium"]][0], first is not None, phone, told
                ),
                file,
                aspect_ratio="9:16" if phone else "2:3" if upright else "16:9",
                fmt="JPEG",
                ref_images=([("the first view", first)] if first else []) + masters or None,
            )
            spent["pictures"] += 1
        except (RuntimeError, ValueError, OSError):
            return

    folder.mkdir(parents=True, exist_ok=True)
    works = target / str(number) / originals.FOLDER
    masters = originals.hand(works)
    told = originals.led(works) if masters else ""
    draw("meant-1", views[0])
    first = folder / "meant-1.jpg"
    if first.is_file():
        rest = [(f"meant-{n}", view) for n, view in enumerate(views[1:], start=2)]
        rest += [("meant-1-phone", views[0])] if plan["medium"] in ("page", "story") else []
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda one: draw(*one, first), rest))
    return sorted(folder.glob("meant-*.jpg"), key=lambda file: file.stem)


def _bring_frames(frames: Sequence[Path], folder: Path) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    return [Path(shutil.copyfile(frame, folder / frame.name)) for frame in frames]


def _bring_sketch(target: Path, idea: dict[str, Any], folder: Path) -> list[Path]:
    sketch = target / "sketches" / f"{idea.get('look')}.jpg"
    if not idea.get("look") or not sketch.is_file():
        return []
    folder.mkdir(parents=True, exist_ok=True)
    return [Path(shutil.copyfile(sketch, folder / "sketch.jpg"))]


def _read_ideas(answer: str, how_many: int, way: str | None = None) -> dict[str, Any]:
    found = re.search(r"\{.*\}", answer, re.S)
    try:
        said = json.loads(found[0]) if found else {}
    except json.JSONDecodeError:
        said = {}
    ideas = [idea for idea in said.get("ideas") or () if isinstance(idea, dict) and idea.get("idea")]
    if not ideas:
        raise ValueError("The ideas are not the JSON that the note asks for: 'everybody_makes', 'all' and 'ideas'.")
    ideas = ideas[:how_many]
    using = [idea for idea in ideas if _borrowed(idea) and way in (None, idea["way"])]
    if way is not None and not using:
        raise ValueError(f"None of the ideas is told as {way}. Run the command again to look for others.")
    for idea in ideas:
        if idea not in using[:1]:  # one of them at most, or a way becomes the look of dstack
            idea.pop("way", None)
    return {
        "everybody_makes": [str(one) for one in said.get("everybody_makes") or ()],
        "ideas": ideas,
        "all": [str(one) for one in said.get("all") or ()],
        "device": _read_device(said),
    }


def _stylesheet(fonts: str | Path | None) -> Path | None:
    if fonts is None:
        return None
    if not Path(fonts).is_file():
        raise FileNotFoundError(f"Stylesheet with fonts not found: {fonts}")
    return Path(fonts)


def _size(value: str | None) -> tuple[int, int] | None:
    if value is None:
        return None
    found = re.fullmatch(r"(\d{3,5})x(\d{3,5})", value)
    if not found:
        raise ValueError(f"--size takes a width and a height in pixels, such as 2400x3400, not {value}.")
    return int(found[1]), int(found[2])


def _text(file: str | Path) -> str:
    if not Path(file).is_file():
        raise FileNotFoundError(f"File not found: {file}")
    return Path(file).read_text(encoding="utf-8-sig").strip()


def _save(record: Path, plan: dict[str, Any]) -> None:
    kept: dict[str, Any] = {key: value for key, value in plan.items() if key != "taste"}
    record.write_text(json.dumps(kept, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
