"""Many small sketches in far-apart styles, before anything is built.

A search for ideas alone gives one thought in four materials, and what nobody chose is never seen. So here every look
comes from another world of making, a sketch of its first view costs cents, and the person sees all of them.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from .common import _load_font
from .drafts import _DEVICE, DEFAULT_MAKER, KINDS, PHONE, _ask_maker, _read_device, _taste_note, _text

RECORD = "sketches.json"
SHAPES = {"picture": "2:3", "page": "16:9", "screen": "9:16", "slides": "16:9", "story": "16:9"}
WAYS = (
    "photograph",
    "painting",
    "drawing",
    "print",
    "letters only",
    "comic or picture book",
    "object, model or cloth",
    "film",
    "pattern or drawing by code",
    "diagram or map",
    "toy or game",
    "collage",
)


def _most(how_many: int) -> int:
    """How many looks may be made in the same way."""
    return max(1, -(-how_many // 8))


def _looks_note(plan: dict[str, Any], how_many: int, already: list[str]) -> str:
    what = KINDS[plan["medium"]][0]
    seen = (
        "\nThese are there already. Go somewhere else:\n" + "\n".join(f"- {one}" for one in already) if already else ""
    )
    return f"""{plan["brief"]}
{_taste_note(plan)}{seen}
Before anybody makes this {what}, show the person who asks how wide the world is. They choose from {how_many} small sketches, and each has to make them say: I did not know that it could look like this.

First, the worlds. People have printed, painted, carved, sewn, filmed, drawn, built and programmed for thousands of years and everywhere, and each way of making has its own beauty. Write down 50 worlds, each so exact that one can see it: a trade, a place and a decade, what it is made with, what it was for. "Swiss design" is not a world. "Seed packets, lithographed in five colours for a village shop, 1911" is one. Go to every continent, to the kitchen, the factory, the playground, the laboratory and the temple, and to things that were made last year. Then cross out every world that people reach for with this subject, and every world that an AI reaches for with any subject: paper, cream and serif; dark glass and glow; blueprint, terminal, Swiss grid, Bauhaus, risograph, brutalism.

Then {how_many} looks, each from another world, as far from each other as they can be.
- The world is chosen because it does something for the message that no other one does. The story of the request happens in it, with its own means: what a comic does with time, a weaver with a thread, a type founder with one letter, a game with a mistake. It is never a costume over an ordinary layout.
- How it is made is one of: {", ".join(WAYS)}. At most {_most(how_many)} looks are made in the same way.
- They differ in mood as much as in style. Some are funny, some tender, some loud, some almost silent, some crude, some exact beyond reason. Light and dark, one colour and twenty, empty and crowded. At least a quarter make one laugh or smile. At least a third should frighten a careful client.
- Each one touches somebody. Light, steam, texture and an empty place are a mood, not a feeling: something happens to a person, or the one who looks finds themself in it, in a moment as small as on a normal day.
- Each one is understood without a caption, and one idea fills it from edge to edge. The person never needs to know the name of the world.
- Learn how a craft works. Do not copy the work of a living artist, a brand or a character.

The sketch shows the first view of the finished {what}. Its words are few, and exact: the name, one line, perhaps one figure, all from the request.

{_DEVICE if plan["medium"] == "screen" else ""}Answer with this JSON and nothing else: {{"crossed_out": ["..."], "looks": [{{"name": "two or three plain words", "world": "the trade, place, time and means", "way": "one of the list above", "idea": "what one sees in the first view, exactly: what is where, how large, in what colours, made by what hand, and what happens in it", "words": ["each piece of text that stands in it, exactly"], "feels": "what somebody feels in the first second, and what they understand in the next", "carries": "how the same world tells the rest further on, with its own means", "breaks": "the rule that it breaks"}}]}}"""


def _shape(plan: dict[str, Any]) -> str:
    if plan["medium"] != "screen":
        return SHAPES[plan["medium"]]
    device = plan.get("device") or PHONE
    shapes = {"9:16": 9 / 16, "3:4": 3 / 4, "4:3": 4 / 3, "16:9": 16 / 9, "21:9": 21 / 9}
    return min(shapes, key=lambda name: abs(shapes[name] - device["width"] / device["height"]))


def _read_looks(answer: str, how_many: int) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """The looks, in their order. Too many of one kind go to the end, so that a short list stays wide."""
    found = re.search(r"\{.*\}", answer, re.S)
    try:
        said = json.loads(found[0]) if found else {}
    except json.JSONDecodeError:
        said = {}
    looks = [look for look in said.get("looks") or () if isinstance(look, dict) and look.get("idea")]
    if not looks:
        raise ValueError("The looks are not the JSON that the note asks for: 'looks', each with an 'idea'.")
    count: Counter[str] = Counter()
    first, rest = [], []
    for look in looks:
        way = str(look.get("way", "")).lower()
        count[way] += 1
        (first if count[way] <= _most(how_many) else rest).append(look)
    return (first + rest)[:how_many], _read_device(said)


def _sketch_prompt(plan: dict[str, Any], look: dict[str, Any]) -> str:
    words = " / ".join(f"“{one}”" for one in look.get("words") or ())
    written = (
        f"The only text in it, spelled exactly like this: {words}. No other letters, numbers, labels or menus."
        if words
        else "There is no text in it."
    )
    return (
        f"The first view of a finished {KINDS[plan['medium']][0]}, seen flat and straight on. It fills the frame to its "
        "edges: no browser, no device, no frame, no table under it, not a photo of a design.\n"
        f"{look['idea']}\n{written}\n"
        f"Made with the skill and the real means of this world: {look.get('world', 'the one described')}. One thing is far "
        "larger than all the rest. Exact edges, definite colours, nothing generic."
    )


def make_sketches(
    folder: str | Path,
    medium: str,
    brief: str,
    *,
    taste: str | Path | None = None,
    looks: int = 24,
    backend: str = "local",
    model: str = DEFAULT_MAKER,
) -> dict[str, Any]:
    """Looks from far-apart worlds, a sketch of each, and all of them on one sheet. A higher number adds more."""
    if not brief.strip():
        raise ValueError(
            "--brief is empty. Give the whole request, with its facts, in the words of the person who asks."
        )
    if medium not in SHAPES:
        raise ValueError(f"A {KINDS[medium][0]} is drawn from its data, not sketched. Use 'drafts make'.")
    if not 1 <= looks <= 60:
        raise ValueError("--looks takes a number from 1 to 60.")
    target = Path(folder) / "sketches"
    record = target / RECORD
    plan: dict[str, Any] = {"medium": medium, "brief": brief.strip(), "looks": []}
    if record.is_file():
        old = json.loads(record.read_text(encoding="utf-8"))
        if (old["brief"], old["medium"]) != (plan["brief"], medium):
            raise ValueError(f"{record} holds sketches for another request. Choose another folder.")
        plan["looks"] = old["looks"]
        plan["device"] = old.get("device") or PHONE
    plan["taste"] = _text(taste) if taste else ""
    target.mkdir(parents=True, exist_ok=True)
    spent = {"calls": 0, "input_tokens": 0, "output_tokens": 0, "pictures": 0}

    missing = looks - len(plan["looks"])
    if missing > 0:
        note = _looks_note(plan, missing, [f"{one.get('name', '')}: {one.get('world', '')}" for one in plan["looks"]])
        given = target / f"looks-{len(plan['looks']) + 1}.json"
        if backend == "gemini":
            answer = _ask_maker(note, (), model, spent)
        elif given.is_file():
            answer = given.read_text(encoding="utf-8")
        else:
            (target / "looks-note.txt").write_text(note, encoding="utf-8")
            return {
                "ok": True,
                "note": str(target / "looks-note.txt"),
                "next": f"Give this note, and nothing else, to a new agent with your strongest model. Save its JSON as {given}. "
                "Then run this command again.",
            }
        more, device = _read_looks(answer, missing)
        plan["looks"] += more
        plan.setdefault("device", device)
        kept = {key: value for key, value in plan.items() if key != "taste"}
        record.write_text(json.dumps(kept, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    todo = [number for number in range(1, len(plan["looks"]) + 1) if not (target / f"{number}.jpg").is_file()]
    lost = {}
    if todo and backend == "local":
        for number in todo:
            prompt = _sketch_prompt(plan, plan["looks"][number - 1])
            (target / f"{number}.txt").write_text(prompt, encoding="utf-8")
        return {
            "ok": True,
            "prompts": [str(target / f"{number}.txt") for number in todo],
            "next": f"Make a small picture from each prompt with your image tool, {_shape(plan)}, and save it under the same "
            "number, such as 1.jpg. Then run this command again.",
        }

    def draw(number: int) -> tuple[int, str]:
        from dstack_media import generate_nb3_image

        prompt = _sketch_prompt(plan, plan["looks"][number - 1])
        try:
            generate_nb3_image(prompt, target / f"{number}.jpg", aspect_ratio=_shape(plan), fmt="JPEG")
        except (RuntimeError, ValueError, OSError) as error:
            return number, str(error)[:200]
        spent["pictures"] += 1
        return number, ""

    with ThreadPoolExecutor(6) as pool:
        lost = {number: why for number, why in pool.map(draw, todo) if why}
    sheet = _wall(target, plan)
    result: dict[str, Any] = {
        "ok": not lost,
        "looks": [
            {"look": number} | {key: look.get(key, "") for key in ("name", "world", "way")}
            for number, look in enumerate(plan["looks"], start=1)
        ],
        "all": str(sheet) if sheet else None,
    }
    if backend == "gemini":
        result["used"] = spent
    if lost:
        result |= {"failed": lost, "next": "Run the same command again. It only makes what is missing."}
        return result
    result["next"] = (
        "Show the user all of them, also those that you do not like: people often love what an agent would have taken out. Say "
        "that these are sketches, with a number each. Build the ones that they choose with 'drafts make', the same brief and "
        "--looks, such as --looks 3,7. If they want to see more, run this again with a higher number. If they are away, build "
        "the three that are boldest and furthest apart."
    )
    return result


def _wall(target: Path, plan: dict[str, Any]) -> Path | None:
    """Every sketch with its number and name."""
    shown = [
        (f"{number}  {look.get('name', '')}", Image.open(target / f"{number}.jpg").convert("RGB"))
        for number, look in enumerate(plan["looks"], start=1)
        if (target / f"{number}.jpg").is_file()
    ]
    if not shown:
        return None
    upright = _shape(plan) in ("2:3", "9:16", "3:4")
    cell, columns, top, gap = (380, 6, 34, 14) if upright else (640, 4, 34, 14)
    columns = min(columns, len(shown))
    small = [(name, one.resize((cell, round(one.height * cell / one.width)))) for name, one in shown]
    tall = max(one.height for _, one in small) + top + gap
    sheet = Image.new("RGB", (columns * (cell + gap) + gap, -(-len(small) // columns) * tall + gap), "#ffffff")
    draw, font = ImageDraw.Draw(sheet), _load_font(20)
    for number, (name, one) in enumerate(small):
        left, upper = gap + number % columns * (cell + gap), gap + number // columns * tall
        draw.text((left, upper + 4), name, fill="black", font=font)
        sheet.paste(one, (left, upper + top))
    sheet.save(target / "all.jpg", quality=88)
    return target / "all.jpg"
