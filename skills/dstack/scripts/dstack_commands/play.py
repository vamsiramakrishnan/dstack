"""Small things to play with, before anybody designs a page.

An idea for a draft is a sight: something that one could stand in front of. That gives strong pictures, and what people do
with them is added afterwards, as buttons, sliders and hints. A page whose words were its controls, with two sizes of type
and nothing to explain, made three such drafts look like catalogues in fancy dress. So this starts at the other end, from
what a hand does and what answers it. Each one is built small, with real content and nothing around it, filmed while its
own steps are done, and shown to a stranger who is told nothing.

The first eight answered the hand well, and four of the first four wore the same clothes: cream paper, a fine serif, one
red accent, small type in a corner of an empty window. Each maker knew only its own act, and nobody had asked for a look.
So one designer who sees all the acts dresses them, before anybody builds.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from . import drafts as d

STRANGER = "gemini-3.8-flash"  # quick, and knows nothing about the piece

_ACTS = """Find what people do. Do not think of a picture, a place or a look yet. An act is one thing that a finger, a thumb, a whole hand, a voice, a body or simply time does to the words, names, figures and things of this story, and what they do back.
- The act says the message. Whoever has done it has understood something about this story with their hands, before they read. If the story has two sides, doing the one feels different from doing the other.
- The content is what one touches: the words, the names, the numbers themselves. Nothing is drawn to put them into, no machine, no panel, no desk, no paper, no cards.
- The answer is there in the same instant, and follows the hand all the way. What one sees halfway is as good as the end. It is never: press, then something appears.
- The hand finds it by itself in the first three seconds, because of how the thing looks and moves. It needs no hint and no label.
- It remembers. What somebody did changes what they can do next, and after a minute it does something that it could not do in the first second.
- It is a pleasure without any reason, so that one does it again.
- It belongs to this story only. If it would do as well for another subject, drop it.
Browsers can do far more than pages ever use: they know how fast, how hard, how long and with how many fingers, how the thing is held, what is said and what is typed, what is marked, copied, printed and sent on, how large the window is, what time it is, and that somebody left and came back. At least five of your acts use something that you have never seen a page use like this.

Buttons, sliders, tabs, cards that turn, a line that is dragged between before and after, things that lie about on a table and can be pushed, something that trails the pointer, and things that fade in or move at different speeds while one scrolls: that is what everybody makes. None of it counts, whatever it is dressed up as."""


def _acts_note(plan: dict[str, Any], how_many: int) -> str:
    what = d.KINDS[plan["medium"]][0]
    return f"""{plan["brief"]}
{d._taste_note(plan)}
Before anybody designs this {what}, find out how one could move through it, in a way that people will tell others about.

First write down what every good designer or AI would let people do here. All of it is forbidden.

{_ACTS}

Write down 15, truly different: another part of the body, another speed, another kind of answer, another side of the story. At least four should make a careful client nervous. Then say each of them to a friend, in one sentence with a strong verb. Does the friend say "show me"? Choose the {how_many} where that is most certain, and that differ most from each other.

{d._DEVICE if plan["medium"] == "screen" else ""}Answer with this JSON and nothing else: {{"everybody_makes": ["..."], "all": ["one sentence for each of the 15"], "ideas": [{{"idea": "what somebody does, and what the content does back, moment by moment, exactly enough to build it", "feels": "what the hand feels, and what one has understood by it", "lives": "what makes the hand try it, what happens after ten seconds and after a minute, and what stays", "carries": "which things of the content one touches in it, in their real words", "same_for_all": "how somebody with a keyboard, with a screen reader, on a phone, or who wants less motion does the same act and gets as much from it", "breaks": "the habit of pages that it breaks"}}]}}"""


def _dress_note(plan: dict[str, Any], sheet: Path | None) -> str:
    acts = "\n\n".join(f"{number}. {_act_text(one)}" for number, one in enumerate(plan["ideas"], start=1))
    return f"""{plan["brief"]}
{d._taste_note(plan)}
These acts are chosen. Each will be built by somebody else, who does not know the others:

{acts}

Say how each one looks. People will try them one after the other, and each has to feel like another hand made it, somebody with a name and strong opinions. Seen as small pictures side by side, nobody may think that two of them belong together.
- The look comes out of the act: how these words would have to look if they really could be done this to. What is pulled is made to be pulled. Say it in ink, light, letters, weight, edge and ground, not as a thing or a place that is drawn around the words.
- What nobody decided always comes out the same: an off-white ground, a fine serif with strong contrast, italics for the second voice, one red or orange accent, small grey captions, everything in a column on the left, or else the same on near-black with a monospaced face. None of them may look like that.
- The act fills the window. What the hand touches is by far the largest thing there, as large as it can be with these words, up to the edges or over them, on a phone as well.
- Letters carry it, so choose them as if nothing else could save it: no two with the same kind of letter, and not the ones that come to mind first. {d._fonts_note(sheet)} Give the real names, and the weight, width and size against the window.
- Colours that somebody has to defend. No two with the same ground. Say how much of the window each colour takes, and what changes colour when the hand does something.

Answer with this JSON and nothing else: {{"looks": ["for each act, in the same order, 60 to 120 words that a stranger can build from: ground, letters, sizes, colours with their values, where things stand in the window, what the act does to them, and what is left out"]}}"""


def _dress(plan: dict[str, Any], answer: str) -> None:
    found = re.search(r"\{.*\}", answer, re.S)
    try:
        looks = json.loads(found[0]).get("looks") if found else None
    except (json.JSONDecodeError, AttributeError):
        looks = None
    if not isinstance(looks, list) or len(looks) < len(plan["ideas"]):
        raise ValueError("The looks are not the JSON that the note asks for. Run the command again.")
    for idea, look in zip(plan["ideas"], looks, strict=False):
        idea["looks"] = str(look)


_SMALL = """Build only this act, as a small thing to play with, for a laptop and for a phone. It is the first minute of the piece and not the piece: no header, no menu, no search, no list of everything, no credits, no words about what this is or how it works. Take from the content only what the act needs, in its real words, and build it from the data if there is data. What is not built yet is left out, and not hinted at.
Put all your care into how it answers the hand: at every speed, halfway, let go in the middle, done backwards, done wrongly, done a hundred times, with a finger as well as with a mouse. It has weight and gives way as real things do, runs smoothly on a phone, and never gets stuck. One family of type and two sizes, three at most. Few does not mean small or shy: the look above fills the window."""


def _build_note(plan: dict[str, Any], idea: dict[str, Any], sheet: Path | None, file: Path | None = None) -> str:
    taken = "\n".join(f"- {one}" for one in plan["everybody_makes"])
    return f"""{plan["brief"]}
{d._taste_note(plan)}
You build things that people cannot stop playing with, and that say something while they do. What everybody would let people do here is forbidden:
{taken}

The act is chosen. Do not swap it for a safer one:
{_act_text(idea)}

{_SMALL}

{d._FURNITURE}

{f"Save it as {file}: one HTML document." if file else d._ANSWER}{d._size_note(plan)} {d._fonts_note(sheet)}
{d._means(plan, by_hand=file is not None)}
{d._decisions_note(file is not None)}"""


def _act_text(idea: dict[str, Any]) -> str:
    same = idea.get("same_for_all")
    looks = idea.get("looks")
    return (
        d._idea_text(idea)
        + (f"\nThe same for everybody: {same}" if same else "")
        + (f"\nHow it looks, and it looks like this and like nothing else: {looks}" if looks else "")
    )


_STRANGER = """You come across this on the web. Nobody has told you anything about it. In at most 60 words: what is it about, as far as you can tell? Where would you put your finger or your pointer first, and what do you expect to happen? If you would only read or leave, say so."""


def _again_note(plan: dict[str, Any], idea: dict[str, Any], views: Sequence[str], broken: Sequence[str], said: str, sheet: Path | None, by_hand: bool = False) -> str:  # fmt: skip
    faults = "\nThe browser reports: " + " | ".join(broken) + "\n" if broken else ""
    stranger = (
        f'\nA stranger saw the first view and was told nothing. They said: "{said}"\n'
        if said
        else "\nShow the first view to somebody who knows nothing about it, and ask what they would do first.\n"
    )
    return f"""You made this small thing to play with. Now you see it: {", ".join(views)}.{d._ALIVE_VIEW}
The request was:
{plan["brief"]}
The act is:
{_act_text(idea)}
{stranger}{faults}
1. Look at the strip where your own steps are done. Does the content answer the hand at every moment, largely and visibly, or does it only change in the end? If nothing much is to be seen there, it does not work yet, whatever you meant.
2. Would the stranger's hand do the right thing? If not, change the thing itself until it invites the hand: how it stands, moves, gives way, is cut off or is not finished yet. Never add a word, an arrow or a hint.
3. Has somebody who did it understood something about this story? If it is only fun, change what the content does back until doing it says it.
4. Then take it further than you think is right. What does it do after a minute that nobody expects?
5. Does the first view look as it was meant to, that large and that sure, on the phone too? Or has it slid back to what pages usually look like?
6. Take away all that is not the act.
{d._FURNITURE} {d._fonts_note(sheet)}{d._size_note(plan)}
{d._means(plan, by_hand)}
{d._decisions_note(by_hand, again=True)}"""


def make_plays(
    folder: str | Path,
    medium: str,
    brief: str,
    *,
    data: str | Path | None = None,
    taste: str | Path | None = None,
    plays: int = 6,
    fonts: str | Path | None = None,
    backend: str = "local",
    model: str = d.DEFAULT_MAKER,
) -> dict[str, Any]:
    """Several acts, each built small and then once more by a maker who has seen it at work. Run it again to go on."""
    if not brief.strip():
        raise ValueError(
            "--brief is empty. Give the whole request, with its facts, in the words of the person who asks."
        )
    if medium not in d.ALIVE:
        raise ValueError(f"People can only play with a {', '.join(d.ALIVE)}, not with a {medium}.")
    if not 1 <= plays <= 12:
        raise ValueError("--plays takes a number from 1 to 12.")
    target, sheet = Path(folder) / "play", d._stylesheet(fonts)
    whole, fresh = d._with_data(brief, data, medium)
    plan: dict[str, Any] = {"medium": medium, "brief": whole, "taste": d._text(taste) if taste else "", "size": None}
    plan |= {"everybody_makes": [], "all": [], "ideas": []}
    record = target / d.RECORD
    if record.is_file():
        old = json.loads(record.read_text(encoding="utf-8"))
        if not d._same_request(old, plan):
            raise ValueError(f"{record} holds plays for another request. Choose another folder.")
        plan |= {key: old[key] for key in ("everybody_makes", "all", "ideas", "device") if key in old}
    target.mkdir(parents=True, exist_ok=True)
    if fresh:
        (target / d.DATA).write_text(fresh, encoding="utf-8")
    spent = {"calls": 0, "input_tokens": 0, "output_tokens": 0, "pictures": 0}
    if not plan["ideas"]:
        given = target / "ideas.json"
        note = _acts_note(plan, plays)
        if backend == "gemini":
            answer = d._ask_maker(note, (), model, spent)
        elif given.is_file():
            answer = given.read_text(encoding="utf-8")
        else:
            (target / "ideas-note.txt").write_text(note, encoding="utf-8")
            said = f"Give this note, and nothing else, to a new agent with your strongest model. Save its JSON as {given}. Then run this command again."
            return {"ok": True, "note": str(target / "ideas-note.txt"), "next": said}
        plan |= d._read_ideas(answer, plays)
        d._save(record, plan)
    if not all(idea.get("looks") for idea in plan["ideas"]):
        given = target / "looks.json"
        note = _dress_note(plan, sheet)
        if backend == "gemini":
            _dress(plan, d._ask_maker(note, (), model, spent))
        elif given.is_file():
            _dress(plan, given.read_text(encoding="utf-8"))
        else:
            (target / "looks-note.txt").write_text(note, encoding="utf-8")
            said = f"Give this note, and nothing else, to a new agent with your strongest model. Save its JSON as {given}. Then run this command again."
            return {"ok": True, "note": str(target / "looks-note.txt"), "next": said}
    d._save(record, plan)
    if backend == "local":
        return _by_hand(target, plan, sheet)

    def build(number: int) -> tuple[int, str]:
        idea, here = plan["ideas"][number - 1], target / str(number)
        try:
            if not d._versions(here):
                d._write(here / "v1", d._ask_maker(_build_note(plan, idea, sheet), (), model, spent), sheet, spent)
            if len(d._versions(here)) == 1:
                first = here / "v1"
                views, broken = d._seen(plan, first)
                try:
                    said = d._ask_maker(_STRANGER, [first / "first.jpg"], STRANGER, spent)
                except RuntimeError:
                    said = ""  # the maker still sees it at work
                note = _again_note(plan, idea, [view.stem for view in views], broken, said, sheet)
                html = (first / "index.html").read_text(encoding="utf-8")
                answer = d._ask_maker(
                    f"{note}{d._count_note({'': first})}\n{d._WHOLE}\n\nYour file is:\n{html}", views, model, spent
                )
                d._copy(first, here / "v2", sheet, without_page=True)
                d._write(here / "v2", answer, sheet, spent)
            d._proof(plan, d._versions(here)[-1], model, spent)
        except (RuntimeError, OSError) as error:
            return number, str(error)[:300]
        return number, ""

    with ThreadPoolExecutor(4) as pool:
        lost = {number: why for number, why in pool.map(build, range(1, len(plan["ideas"]) + 1)) if why}
    return _hand_back(target, plan, lost, spent)


def _by_hand(target: Path, plan: dict[str, Any], sheet: Path | None) -> dict[str, Any]:
    """The notes for the agents of the user, one step for each call."""
    for step in (1, 2):
        todo = []
        for number, idea in enumerate(plan["ideas"], start=1):
            here, new = target / str(number), target / str(number) / f"v{step}"
            if (new / "index.html").is_file() and not (step == 2 and d._same(new, here / "v1")):
                continue
            new.mkdir(parents=True, exist_ok=True)
            if step == 1:
                d._link_fonts(new, sheet)
                d._bring_data(new)
                note = _build_note(plan, idea, sheet, new / "index.html")
            else:
                views, broken = d._seen(plan, here / "v1")
                d._copy(here / "v1", new, sheet)
                note = _again_note(plan, idea, [str(view) for view in views], broken, "", sheet, by_hand=True)
                note += d._count_note({"": here / "v1"})
                note += f"\nOpen these pictures first. The file is {new / 'index.html'}. Change it there."
            (new / "note.txt").write_text(note, encoding="utf-8")
            todo.append(str(new / "note.txt"))
        if todo:
            return {
                "ok": True,
                "notes": todo,
                "next": "Give each note, and nothing else, to an agent of its own. Then run this command again.",
            }
    for number in range(1, len(plan["ideas"]) + 1):
        d._seen(plan, target / str(number) / "v2", fresh=True)
    return _hand_back(target, plan, {}, None)


def _hand_back(
    target: Path, plan: dict[str, Any], lost: dict[int, str], spent: dict[str, int] | None
) -> dict[str, Any]:
    result = d._hand_back(target, plan, lost, spent)
    result["plays"] = [
        {("play" if key == "draft" else key): value for key, value in one.items()} for one in result.pop("drafts")
    ]
    if not lost:
        result["next"] = (
            "Try each one yourself, with a mouse and at the size of a phone. Then let the user play with all of them, also those "
            "that you do not like, and say nothing about how they work: whether the hand finds it is the test. When they have "
            "chosen, build the whole piece from it with 'drafts make --plays 2', and the same --brief, --data and --medium."
        )
    return result
