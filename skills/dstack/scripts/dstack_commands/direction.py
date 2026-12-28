"""Who decides what: a director before a piece is built, and an editor who has only seen it.

Makers that got every fact and every rule used all of them. The words, the look and what is left out are therefore decided
by somebody who does not build, and what goes again is decided by somebody who did not make it."""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from . import originals

SYSTEM = "system.json"
EDITED = "edit.json"

# What one "view" is, and how many there may be.
_VIEWS = {
    "picture": "It is one single view.",
    "chart": "It is one single view.",
    "page": "A view is what fills the window at one moment on the way down. Most pages need three to six.",
    "story": "A view is what fills the window at one moment on the way through. Most need five to nine.",
    "slides": "A view is a slide.",
    "screen": "The first view is the screen as people find it, and the others are what it becomes after a tap. Most need two to four.",
}


def direct_note(brief: str, taste: str, forbidden: Sequence[str], ideas: Sequence[str], fixed: Sequence[bool], kind: str, medium: str, fonts: str) -> str:  # fmt: skip
    """For one director, who sees all ideas. ``fixed``: the person has already chosen how this one looks."""
    listed = "\n\n".join(
        f"{number}. {idea}{chr(10) + 'How it looks is chosen already. Leave "look" empty.' if done else ''}"
        for number, (idea, done) in enumerate(zip(ideas, fixed, strict=True), start=1)
    )
    return f"""{brief}
{taste}
You are the director. You build nothing. {len(ideas)} makers will each build one of these ideas for a {kind}, and each will do exactly what you decide here and add nothing to it:

{listed}

What everybody makes for this, and what none of them may become:
{chr(10).join(f"- {one}" for one in forbidden)}

Decide four things for each.

What it says. The request holds everything that is known, and that is far more than anybody wants to hear. Write one sentence that somebody would repeat to a friend the next day. Everything in the piece serves that sentence. A fact that does not is opened by those who look for it, or is left out, and you say which.

The views. {_VIEWS[medium]} {"" if medium in ("picture", "chart") else "Take as few as it needs. In each one the idea does something that it has not done before, so that the last is as strong as the first, and none could be cut out and put under another idea. What people came to do is one of these views, in the same world and with the same care, and never an ordinary form or list below the good part. "}Write the words of each view as they will stand there, all of them, buttons too. Read them aloud: a person talks to another one, in sentences, and says each thing once in the whole piece. No label over what speaks for itself, no word about the design or how to use it. If a view still works without a word, the word goes. Where the words come out of a data file that will be replaced, write them with what is in it now, in {{curly brackets}}.
Use only what the request says. When a view needs something that nobody gave, such as names, dates, places or a number to call, do not make it up and do not give an example that looks real: first try a view that does not need it, and else write [what is missing] in square brackets, so that everybody sees that it is still to come. List all of these under "missing", as questions to the person who asks.

{originals.ASK} No two of these ideas share a school.

The look. It comes out of the idea and the school and belongs to no other subject. Say what is how large first: in each view one thing fills most of the window or runs over its edges, so near that one sees what it is made of, and its few words are huge or stand in the room that it leaves. A small thing on a wide ground is a catalogue. Then say what the ground is, which letters, how large against the window, which colours with their values and how much room each one takes, and what is empty. What nobody decides always comes out the same: an off-white ground, a fine serif with italics, one red or orange accent, small grey captions, or all that on near-black with a monospaced face. If one of yours looks like that, somebody has to be able to say why. Side by side, no two may look as if the same person had made them. {fonts} Name the real families.

Answer with this JSON and nothing else: {{"directions": [{{"says": "the sentence", {originals.AS_JSON}, "look": "60 to 120 words that a stranger can build from", "views": [{{"shows": "the one thing that fills it, and what happens to it", "does": "what the hand does there and how it answers, or an empty text", "words": ["every word that stands there, in order"]}}], "opened": "which facts are there only for those who look, and what they open", "left_out": "which facts are nowhere, and why nobody misses them", "missing": ["what the person who asks still has to tell"]}}]}}, one for each idea, in the same order."""


def read_directions(answer: str, how_many: int) -> list[dict[str, Any]]:
    said = read_json(answer).get("directions")
    good = isinstance(said, list) and len(said) >= how_many
    if not good or not all(isinstance(one, dict) and isinstance(one.get("views"), list) and one["views"] for one in said):  # fmt: skip
        raise ValueError("The directions are not the JSON that the note asks for. Run the command again.")
    return said[:how_many]


def direction_text(idea: dict[str, Any]) -> str:
    """What the maker of this idea gets from the director."""
    told = idea.get("direction")
    if not told:
        return ""
    lines = [f"\nIt says: {told.get('says', '')}"]
    if told.get("look"):
        lines.append(f"How it looks, like this and like nothing else: {told['look']}")
    for number, view in enumerate(told["views"], start=1):
        if isinstance(view, dict):
            words = view.get("words") or []
            words = [words] if isinstance(words, str) else words
            lines.append(f"View {number}: {view.get('shows', '')} {view.get('does') or ''}".rstrip())
            lines.append(f"  Words: {' / '.join(map(str, words)) or 'none'}")
    lines.append(f"Only for those who look: {told.get('opened') or 'nothing'}")
    if any("[" in str(view) for view in told["views"]):
        lines.append("What stands in square brackets is still to come from the person who asks. Set it like that.")
    lines.append(
        "These words are all the words. You may take some away or make one better, and you may not add any: no label, hint, "
        "number, heading, menu or note. If a view looks bare, make what is in it larger or better."
    )
    return "\n".join(lines) + "\n"


FRAMES = """
The pictures called "meant" are how the director has drawn the views, and "phone" is the first one on a phone. They lie next to the file. Take their composition: what is how large and how near, what runs over the edge, how much stays empty, the light, the weight of the letters. Your piece has to stand beside them and be better, never smaller or tidier. They are drawings: set words, figures and controls in code, exact, and make pictures new and large, also "from" one of them. Do not paste them in. Names, times and figures that are only in a drawing are made up: the words above count.
"""
FRAMES_BY_HAND = """
Before you build, draw each view with the image tool that you have, in the look above and with one thing far larger than the rest. Look at the drawings, and build up to them: how large, how near, what runs over the edge, how much stays empty. Without such a tool, write down for each view how much of the window its one thing takes.
"""


def frame_prompt(
    told: dict[str, Any], idea: str, view: dict[str, Any], kind: str, again: bool, phone: bool, masters: str = ""
) -> str:
    """One view of the finished piece, for a model that draws. It composes better than code that cannot see."""
    words = view.get("words") or []
    words = [words] if isinstance(words, str) else words
    open_ones = any("[" in str(one) for one in words)  # it would fill them with names that nobody gave
    words = [re.sub(r"[{}]", "", str(one)) for one in words if "[" not in str(one)]
    written = " / ".join(f"“{one}”" for one in words)
    return (
        f"One view of a finished {kind}, {'on a phone, upright' if phone else 'seen flat and straight on'}. It fills the frame "
        "to its edges: no browser, no device, no frame, not a photo of a design.\n"
        + (
            "The image that you get is its first view. This is the same piece, by the same hand, with the same things in it"
            + (
                ", composed anew for the narrow upright screen.\n"
                if phone
                else ", at another moment and from another distance or side: go close, step back, turn. Never the same picture with other words.\n"
            )
            if again
            else ""
        )
        + (f"{masters}\nThis is a new image of its own, as good as those.\n" if masters else "")
        + f"The idea: {idea}\nThis view: {view.get('shows', '')}\nThe look: {told.get('look') or 'as in the idea'}\n"
        + (
            f"The only text in it, spelled exactly like this: {written}. No other letters, numbers or labels.\n"
            if words
            else "There is no text in it.\n"
        )
        + (
            "Leave a calm empty place where a list will stand later. Do not write anything there.\n"
            if open_ones
            else ""
        )
        + "Compose it like a great art director: one thing is far larger and nearer than all the rest and may run over the "
        "edges, and the words are huge or stand calmly in the room that it leaves. Nothing generic."
    )


def edit_note(
    brief: str, idea: str, names: Sequence[str], alive: str, counts: str, taste: str, tool: bool, drawn: bool
) -> str:
    """For somebody who has not made it. They get neither the code nor the reasons, only what people will see."""
    feeling = (
        ""
        if tool
        else " Then say what you feel, and what in the view does that. If it is only the light, the place or the material, it "
        "leaves people cold, however handsome it is: say what would have to happen there, and to whom."
    )
    meant = (
        " The pictures called 'meant' are how it was drawn before it was built. Where has it become smaller, fainter, emptier "
        "or more usual than there? That has to come back, or be passed. Take "
        "only the composition from them: names, times and figures in a drawing are made up, and what stands in square brackets "
        "is still to come and stays like that."
        if drawn
        else ""
    )
    return f"""You are the editor. Somebody else made this, and you have never seen it before: {", ".join(names)}.{alive} There are two versions, v1 and v2, for the same request:
{brief}
{taste}
The idea was: {idea}

You do not make it safe. You protect the one thing that nobody else would have done, and take away what stands in its way. What is odd, loud, large, dark or slow is not a fault. What is weak, usual or too much is.
1. Which version would you still remember tomorrow? Not which one is tidier. If you waver, take the one that you are less sure about.
2. What is the one thing in it that has to stay, whatever else happens? Name it.{feeling}
3. Go through every view, not only the first, laptop and phone. Cover the rest and look at this one alone: would you print it? If it is weaker than the first, it has usually gone back to what pages always look like: a list, a form, a row of boxes, small text on an empty ground. Say what would have to fill it instead, out of the same idea.{meant} A view that says nothing new goes. But do not pour what stands in two views into one: there both become small.
4. What has to go? Name each thing by its words: what is said twice, labels, hints, counters, boxes, lines, small print, a second accent, anything that wants attention without being the point.
5. What looks careless? Words over something that makes them hard to read, edges that nearly meet, a size that is almost the same as another, a movement that jumps.
{counts}
Answer with this JSON and nothing else: {{"go_on_from": "v1 or v2", "take_over": "what is better in the other one and belongs here too, or an empty text", "stays": "the one thing", "views": [{{"view": "laptop, third view", "now": "why it is weaker", "instead": "what fills it, or 'cut'"}}], "goes": ["..."], "careless": ["..."]}}"""


def read_edit(answer: str) -> dict[str, Any]:
    """An editor who says nothing usable is no reason to stop: the maker then judges alone."""
    try:
        return read_json(answer)
    except ValueError:
        return {}


def edit_text(edit: dict[str, Any]) -> str:
    if not edit:
        return ""

    def several(value: Any) -> list[Any]:
        return value if isinstance(value, list) else [value] if value else []

    lines = ["\nAn editor who had never seen it has looked at every view. This is decided:"]
    lines += [f"- Go on from {edit['go_on_from']}."] if edit.get("go_on_from") else []
    lines += [f"- Take over from the other version: {edit['take_over']}"] if edit.get("take_over") else []
    lines += [f"- This stays, and gets the room that the rest gives up: {edit['stays']}"] if edit.get("stays") else []
    lines += [
        f"- {view.get('view')}: {view.get('now')} Instead: {view.get('instead')}"
        for view in several(edit.get("views"))
        if isinstance(view, dict)
    ]
    lines += [f"- Goes: {one}" for one in several(edit.get("goes"))]
    lines += [f"- Careless: {one}" for one in several(edit.get("careless"))]
    lines.append("What goes is really gone, and nothing comes in its place. How you do the rest is yours.\n")
    return "\n".join(lines)


def read_json(answer: str) -> dict[str, Any]:
    found = re.search(r"\{.*\}", answer, re.S)
    try:
        said = json.loads(found[0]) if found else None
    except json.JSONDecodeError:
        said = None
    if not isinstance(said, dict):
        raise ValueError("The answer is not the JSON that the note asks for. Run the command again.")
    return said


def system_text(folder: Path) -> str:
    """The system of a draft that was polished, for whoever changes it next."""
    kept = folder / SYSTEM
    if not kept.is_file():
        return ""
    system = json.dumps(json.loads(kept.read_text(encoding="utf-8")), ensure_ascii=False, indent=1)
    return (
        f"\nThis piece runs on one system. What you change or add uses these values and brings no others:\n{system}\n"
    )
