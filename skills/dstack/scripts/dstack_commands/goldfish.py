"""The loop: a critic without a memory points at what is wrong, and one part changes at a time.

A piece is a plan (what it says, what is seen first), its views (pictures of it) and its parts. The critic gets the
views and nothing else, so it cannot be told what to see. It answers with places, and a place belongs to a part. So
"it feels busy" becomes "remake the crowd". The change stays only if fresh critics prefer it without knowing which
version is the new one. Otherwise the files go back to what they were.

This file knows nothing about any model. A better maker or a better critic makes the same loop better.
"""

from __future__ import annotations

import base64
import hashlib
import http.client
import io
import json
import re
import shutil
import time
import urllib.error
import urllib.request
from collections import Counter
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from PIL import Image

from .common import _load_json_file
from .looks import compare_look
from .ways import EFFECTS, MEDIA, suggest_ways

MADE: dict[str, str] = {
    "drawn": "shapes, lines and type in code",
    "material": "paint, cloth, water, glass or print that code simulates",
    "lit": "a 3D scene with a camera, light and shadow",
    "photographed": "a plate from an image model or a camera",
    "filmed": "a clip from a video model or a camera",
}
FREE = ("film", "slides", "story")  # no rule says how one of these is made, so habit decides
QUESTIONS: dict[str, str] = {
    "brief": "What did the user ask for? The whole request with its facts, in their words. Only the proofreaders get it.",
    "say": "What should somebody have felt or understood when they look away? One sentence.",
    "turn": "What does everybody expect here, and what is there instead? If people are in it: whom do we stay with, and what "
    "do we learn about them that the first view did not promise? Bags packed, door locked, car gone is a list, not a story. "
    "The dog that still waits at the window is a turn. Only a page that people use may leave this empty.",
    "idea": "Which one idea does everything follow from? The form does what the subject does: the page about a flood "
    "rises over its own words. If the message is the same without the form, it is a costume, not an idea. "
    "'ways dare' finds one that others would not make.",
    "breaks": "Which rule of good work does the idea break, that a careful maker would keep? If there is none, it is not a "
    "risk yet. Never break these: the facts are true, people get what they came for, and everybody can read and use it.",
    "does": f"What does the piece do to them? One of: {', '.join(EFFECTS)}.",
    "made": f"How is the main part made? Begin with one of: {'; '.join(f'{key} ({what})' for key, what in MADE.items())}. Then say "
    "which moment only this way can give, one that people play again. Code draws flat shapes by habit, and everybody's code does.",
    "fades": "What is there but should not be noticed?",
    "look_from": "Which real thing in the world of this subject do the colors, the type and the material come from? "
    "Name the thing, not a style or a designer: the enamel sign at the stop, the tape on a removal box.",
    "deliver": "The finished files that the user asked for, such as film.mp4, in the folder of this plan. They exist before "
    "the first critic is asked, so that there is something to hand over whenever the time or the money runs out.",
    "views": "Pictures of the piece, in order: the picture, each screen size, the slides, or frames of the film.",
    "parts": "What it is built from. Each has a name, a role (first, then or quiet), its files, 'follows' (how its form, color "
    "or words come from the idea), 'risk': true if it carries the broken rule, and its boxes: "
    "{view number: [x, y, width, height]}, from 0 to 1, and a list of boxes if it is in several places. Files that several parts need go into 'shared'.",
}
ROLES = ("first", "then", "quiet")
LAST_QUESTION: dict[str, str] = {
    "picture": "Through whose eyes do we see this, what do they look at, and what do they feel in that second?",
    "page": "What is this page for, what would you press first, and what do you expect to happen?",
    "chart": "What is the answer, in one sentence with a number in it?",
    "film": "The views are frames in their order. Whom are you with, and what changes for them? Say how view 1 made you expect it to end, and whether it ends like that.",
    "scene": "What would you touch or turn first, and what do you expect to happen?",
    "slides": "The views are slides in their order. Say the whole talk in one line. Which slide would you drop?",
    "story": "The views are steps in their order. What did you expect after view 1, and what do you know at the end instead?",
}
DEFAULT_CRITIC = "gemini-flash-latest"  # an alias, so that the critic gets better without a change here
_FAMILY = "https://generativelanguage.googleapis.com/v1beta/models"


def start_loop(path: str | Path, medium: str, brief: str = "") -> dict[str, Any]:
    target = Path(path)
    if target.exists():
        raise ValueError(f"{target} exists already. Go on with it, or choose another name.")
    part = {"name": "", "role": "first", "follows": "", "risk": False, "files": [], "boxes": {"1": [0, 0, 0, 0]}}
    plan = {
        "medium": medium,
        "brief": brief.strip(),
        "say": "",
        "turn": "",
        "idea": "",
        "breaks": "",
        "does": "",
        "made": "",
        "fades": "",
        "look_from": "",
        "deliver": [],
        "views": [],
        "parts": [part],
        "shared": [],
        "rounds": [],
    }
    target.parent.mkdir(parents=True, exist_ok=True)
    _record(target).unlink(missing_ok=True)  # of an earlier piece with this name
    target.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"ok": True, "path": str(target), "questions": QUESTIONS, "effects": EFFECTS}


def _box(value: Any) -> tuple[float, float, float, float]:
    x, y, w, h = (float(number) for number in value)
    if not (0 <= x < 1 and 0 <= y < 1 and 0 < w <= 1 and 0 < h <= 1):
        raise ValueError
    return x, y, w, h


def _places(value: Any) -> list[tuple[float, float, float, float]]:
    """The box of a part in one view, or its boxes if it is in several places."""
    return [_box(box) for box in (value if value and isinstance(value[0], (list, tuple)) else [value])]


def _load(path: str | Path, sketch: bool | None = None) -> tuple[Path, dict[str, Any]]:
    """The plan, once it says enough to judge the piece by. A sketch has no finished files yet."""
    source, plan = Path(path), _load_json_file(path)
    if _record(source).is_file():
        plan["rounds"] = _load_json_file(_record(source))
    plan.setdefault("rounds", [])
    if sketch is None:
        sketch = bool(plan.get("rounds") and plan["rounds"][-1].get("sketch"))
    wrong = [
        f"{key}: {QUESTIONS[key]}"
        for key in QUESTIONS
        if not plan.get(key)
        and not (plan.get("medium") == "page" and key in ("turn", "idea", "breaks"))
        and not (plan.get("medium") not in FREE and key == "made")
    ]
    if plan.get("made") and _way(plan) not in MADE:
        wrong.append(f"made: '{plan['made']}' does not begin with one of {', '.join(MADE)}.")
    if plan.get("medium") not in MEDIA:
        wrong.append(f"medium: one of {', '.join(MEDIA)}.")
    if plan.get("does") and plan["does"] not in EFFECTS:
        wrong.append(f"does: '{plan['does']}' is not one of {', '.join(EFFECTS)}.")
    views, names = plan.get("views") or [], [part.get("name") for part in plan.get("parts") or []]
    every = [
        *(plan.get("deliver") or ()),
        *views,
        *(file for part in plan.get("parts") or [] for file in part.get("files") or ()),
        *_shared(plan),
    ]
    _check_files(source, every)
    later = set(plan.get("deliver") or ()) - set(views) if sketch else set()
    wrong += [f"{file} does not exist." for file in every if file not in later and not (source.parent / file).is_file()]
    if len(set(names)) != len(names) or not all(names):
        wrong.append("parts: every part needs a name of its own.")
    for part in plan.get("parts") or []:
        name = part.get("name") or "a part"
        if plan.get("idea") and not part.get("follows"):
            wrong.append(
                f"{name}: 'follows' is empty. Say how it comes from the idea. What does not follow from it belongs to "
                "another piece: change it until it does, or leave it out."
            )
        if part.get("role") not in ROLES:
            wrong.append(f"{name}: its role is one of {', '.join(ROLES)}.")
        for view, box in (part.get("boxes") or {}).items():
            try:
                _places(box)
                if not 1 <= int(view) <= len(views):
                    raise ValueError
            except (TypeError, ValueError):
                wrong.append(
                    f"{name}: the box of view {view} is not [x, y, width, height] from 0 to 1, or a list of those, in a view that exists."
                )
    if not any(part.get("role") == "first" and part.get("boxes") for part in plan.get("parts") or []):
        wrong.append("parts: no part has the role 'first' and a box. What should be seen first?")
    if wrong:
        raise ValueError(f"{path} is not ready. " + " ".join(wrong))
    return source, plan


def _way(plan: dict[str, Any]) -> str:
    return next(iter(re.findall(r"[a-z]+", str(plan.get("made") or "").lower())), "")


def _store(source: Path) -> Path:
    return source.parent / f".{source.stem}"


def _record(source: Path) -> Path:
    """What happened in each round, out of the way of whoever writes the plan.

    In two of five live runs an agent wrote the plan anew for a second idea, lost the rounds, and made some up.
    """
    return _store(source) / "rounds.json"


def _save(source: Path, plan: dict[str, Any]) -> None:
    text = json.dumps(plan["rounds"], indent=2, ensure_ascii=False)
    _record(source).parent.mkdir(parents=True, exist_ok=True)
    _record(source).write_text(text + "\n", encoding="utf-8")
    source.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _digest(file: Path) -> str:
    return hashlib.sha256(file.read_bytes()).hexdigest()


def _shared(plan: dict[str, Any]) -> list[str]:
    """Files that hold the parts together, such as page.html. A change to one is a change of the structure."""
    return list(plan.get("shared") or ())


def _files(plan: dict[str, Any]) -> list[str]:
    return list(
        dict.fromkeys(
            [
                *plan["deliver"],
                *plan["views"],
                *(file for part in plan["parts"] for file in part.get("files", ())),
                *_shared(plan),
            ]
        )
    )


def _check_files(source: Path, files: Sequence[str]) -> None:
    """Keep working files separate from the plan, round records and archived copies."""
    root, store = source.parent.resolve(), _store(source)
    if store.is_symlink():
        raise ValueError(f"{store} must be a local archive directory.")
    for file in files:
        path = Path(file)
        target = (root / path).resolve()
        if path.is_absolute() or ".." in path.parts or not target.is_relative_to(root):
            raise ValueError(f"{file} is outside the folder of the plan.")
        if target == source.resolve() or target.is_relative_to(root / store.name) or target != root / path:
            raise ValueError(f"{file} must be a working file, separate from the plan, archive and symbolic links.")


def _best(plan: dict[str, Any]) -> dict[str, Any] | None:
    return next((entry for entry in reversed(plan["rounds"]) if entry.get("kept")), None)


ALSO = {"idea": 2, "proof": 2, "numbers": 3}  # packets of their own, and how many read each
_IDEA = (
    "say",
    "turn",
    "idea",
    "breaks",
    "does",
    "made",
    "fades",
    "look_from",
    "deliver",
    "views",
    "shared",
    "parts",
    "keep",
)


def _proof_note(brief: str, views: int, sketch: bool) -> str:
    """For the last pair of eyes. In a test, critics praised a poster whose big cross was over the wrong half.

    Asked for mistakes, none of three proofreaders saw it. Asked to look first as if they could not read, four of four did.
    They also praised a sheet that says it folds into a bag, and cannot, and a chart that names a cause that nobody knew.
    One of six proofreaders objected. Asked for just that, nine of nine did.
    """
    return (
        f'Somebody asked for this: "{brief}"\n'
        "You see what was made, called A. The files are named after the view: A_1 is view 1."
        f"{f' There are {views} views, in order.' if views > 1 else ''} You are the last one who looks at it before it goes "
        "out. Do not judge taste, style or the idea.\n"
        "First pretend that you cannot read. What do the pictures, crosses, arrows, colors, sizes and directions alone say "
        "about each thing: which is good, bad, gone, wanted, more, less? Then read the words, and compare.\n"
        "Then list only plain mistakes that its maker would be ashamed of:\n"
        "- a cross, arrow, color, size or picture that says something else about a thing than the words or the request do;\n"
        "- a fact that differs from the request, or two that contradict each other;\n"
        "- something that it tells people to do with it, such as fold, cut, scan, call or press, and that would not work. "
        "Go through it step by step, with the sizes and places that you see;\n"
        "- a cause or a guess that is told as if it were known.\n"
        + (
            "It is a rough sketch, so leave out everything that only lacks a finish.\n"
            if sketch
            else "- words or numbers that are cut off, covered, run over something else or cannot be read;\n"
            "- something that is broken, empty or missing.\n"
        )
        + "at: the number of the view, then x and y from 0 to 1, measured from its top left corner.\n\n"
        "Answer with this JSON and nothing else. The list is empty if there is none:\n"
        '{"packet": "proof", "without_words": "what it says to somebody who cannot read, in two sentences", '
        '"mistakes": [{"at": [view, x, y], "what": "what one sees, and why it is wrong"}]}\n'
    )


def _numbers_note(brief: str) -> str:
    """For the small print. A short label often claims something else than the fact it stands for.

    None of three proofreaders found one on a slide. Asked to go through the labels one by one, 6 of 9 did. Every milder wording of
    this question made them miss it, so they also object to some figures of speech, and the maker decides.
    """
    return (
        f'Somebody asked for this: "{brief}"\n'
        "You see what was made, called A. The files are named after the view: A_1 is view 1. Do not judge how it looks.\n"
        "Copy out every sentence and label that holds a number, word for word, the smallest and the shortened ones above "
        "all. For each one write down who does or did what, if somebody reads only these words. Then write down the "
        "sentence of the request that this number comes from, and who does or did what there.\n"
        "same: yes if both say the same thing about the same people or things, or if it follows by calculation. no if the "
        "words claim something else, such as another verb, group, time or unit, even if one can guess what is meant. new if "
        "the request says nothing about it.\n"
        "instead: if it is no, a wording as short that is true.\n"
        "Leave out numbers of pages, tables, scales and marks.\n"
        "at: the number of the view, then x and y from 0 to 1, measured from its top left corner.\n\n"
        "Answer with this JSON and nothing else:\n"
        '{"packet": "numbers", "numbers": [{"at": [view, x, y], "label": "...", "claims": "...", "request": "...", '
        '"same": "yes, no or new", "instead": "..."}]}\n'
    )


def _idea_note(idea: str, views: int) -> str:
    """For other critics than the ones who have to say what it tells, because these know what was meant."""
    return (
        "You see one thing, called A. The files are named after the view: A_1 is view 1."
        f"{f' There are {views} views, in order.' if views > 1 else ''}\n"
        f'Its maker says that everything in it follows from this idea: "{idea}"\n'
        "Do not judge whether the idea is good. Look at what is there, and be strict.\n\n"
        "beside: what stands next to the idea and could stand in any other piece on this subject: a column of text, a "
        "headline with a paragraph, an ordinary chart or card, buttons, a footer. What the idea needs in order to be "
        "read, such as its own labels, is not beside it.\n"
        "share_beside: 0 to 100. How much of the area of all views, together, does that take?\n"
        "missing: up to three things that the idea promises and the views do not do.\n\n"
        "Answer with this JSON and nothing else:\n"
        '{"packet": "idea", "beside": ["..."], "share_beside": 0, "missing": ["..."]}\n'
    )


def _filled(answers: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Whether the idea is the piece, or a panel in it.

    Critics do not agree on how much an idea takes, but they do on what stands beside it. Eight of them for each piece
    gave a film 0, a chart 16 to 22, a page with a text column 42 to 48, and slides with the idea in the footer 55 to 65.
    """
    found = [re.search(r"\d+(?:\.\d+)?", str(answer.get("share_beside", ""))) for answer in answers]
    shares = [float(number[0]) for number in found if number]
    if not shares:
        raise ValueError("The answers to the packet 'idea' have no number under 'share_beside'.")
    beside = round(sum(shares) / len(shares))
    return {
        "percent": 100 - beside,
        "whole": beside <= 33,
        "beside_it": [str(what) for answer in answers for what in answer.get("beside") or ()],
        "promised_and_missing": [str(what) for answer in answers for what in answer.get("missing") or ()],
    }


def _note(
    medium: str, packet: int, versions: Sequence[str], views: int, seek: bool = False, sketch: bool = False
) -> str:
    several = len(versions) > 1
    look = (
        '{"looks": [[view, x, y], [view, x, y], [view, x, y]], "tells": "...", "felt": "...", '
        '"friend": "yes or no", "spare": [{"at": [view, x, y], "what": "..."}], '
        '"ordinary": [{"at": [view, x, y], "what": "..."}], "faults": [{"at": [view, x, y], "what": "..."}]}'
    )
    if seek:
        look = f'{look[:-1]}, "missing": ["..."]}}'
    shape = ", ".join(f'"{version}": {look}' for version in versions)
    choice = ', "better": "A, B or same", "because": "..."' if several else ""
    return (
        f"You see {'two versions, A and B, of one thing' if several else 'one thing, called A'}, "
        "and you know nothing about it.\n"
        "The files are named after the version and the view: A_1 is view 1 of A."
        f"{f' There are {views} views.' if views > 1 else ''}\n"
        + (
            "It is a rough sketch. Do not judge its finish, only what it says and what it does to you.\n\n"
            if sketch
            else "It was made with a computer, so do not judge whether it looks real.\n\n"
        )
        + "looks: where your eyes go first, next and last. Each is a point such as [1, 0.4, 0.6]: the number of the "
        "view, then x and y from 0 to 1, measured from its top left corner.\n"
        f"tells: what it leaves you with, in two sentences at most. {LAST_QUESTION[medium]}\n"
        "felt: what you felt, and for whom. Say nothing if you only understood it.\n"
        "friend: would you describe this to a friend tomorrow, because you have not seen anything like it? You are hard "
        "to impress.\n"
        "spare: up to three things that you would not miss if they were gone. Leave the list empty if you need all.\n"
        "ordinary: up to three things that you have seen a hundred times before, such as a layout, a color or a way to "
        "say it. Leave the list empty if it is all its own.\n"
        "faults: up to three things that weaken it. Say what you see there, not how to repair it. Leave the list empty "
        "if nothing does.\n"
        + (
            "missing: up to three things that you looked for and did not find. Leave the list empty if nothing is.\n"
            if seek
            else ""
        )
        + (
            "better: the version that you would rather keep, and because: what you can see that makes it so.\n"
            if several
            else ""
        )
        + f'\nAnswer with this JSON and nothing else:\n{{"packet": {packet}, {shape}{choice}}}\n'
    )


def ask_goldfish(
    path: str | Path,
    out_dir: str | Path,
    *,
    changed: str | None = None,
    cut: bool = False,
    fix: bool = False,
    sketch: bool = False,
    why: str = "",
    backend: str = "local",
    readers: int = 4,
    model: str = DEFAULT_CRITIC,
) -> dict[str, Any]:
    """Keep a copy of this version, and make a packet for critics who know nothing about it."""
    source, plan = _load(path, sketch)
    best, folder = _best(plan), source.parent
    if plan["rounds"] and "kept" not in plan["rounds"][-1]:
        raise ValueError("The last packet has no answer yet. Run 'loop judge' with it first.")
    names = [part["name"] for part in plan["parts"]]
    if best and best.get("sketch") and not sketch:
        if rough := [file for file in plan["deliver"] if _mark(folder / file) in _stand_ins(plan)]:
            raise ValueError(f"{', '.join(rough)} is still the sketch. Finish the piece, and save it there.")
        best = None  # the first finished version stands alone. Next to it a sketch would only show how rough it is
    elif best and sketch and not best.get("sketch"):
        raise ValueError("There is a finished version already. Leave --sketch out, and use --changed all for a rival.")
    first = plan["rounds"][0].get("plan", {}) if len(plan["rounds"]) == 1 else {}
    if sketch and plan["medium"] in FREE and first.get("made") and "as asked" not in plan["made"].lower():
        if _way(first) == _way(plan):
            raise ValueError(
                f"Both sketches are {_way(plan)}, so nobody can tell what another way would do for them. Make this one in "
                f"another way, with 'made' beginning with one of {', '.join(way for way in MADE if way != _way(plan))}. If the user "
                "asked for this way, write 'as asked' behind it."
            )
    alone = cut or fix
    if alone and (cut and fix or not best or sketch or changed or not why.strip()):
        flag = "--cut" if cut else "--fix"
        raise ValueError(
            f"{flag} is for a finished version that critics have seen already, and it may touch several parts at once. So "
            f'leave --changed out, and name what you {"took out" if cut else "repaired"}: {flag} --why "...".'
        )
    if best:
        before = _store(source) / str(best["round"])
        moved = [
            part["name"]
            for part in plan["parts"]
            if any(
                not (before / file).is_file() or _digest(before / file) != _digest(folder / file)
                for file in part.get("files", ())
            )
        ]
        if any(
            not (before / file).is_file() or _digest(before / file) != _digest(folder / file) for file in _shared(plan)
        ):
            moved.append("a shared file")
        if not alone and (changed not in (*names, "all") or not why.strip()):
            raise ValueError(
                f'Say what you changed and what it should do: --changed <part> --why "...". The parts are {", ".join(names)}. '
                "Use 'all' for a new structure."
            )
        if not alone and changed != "all" and (others := [name for name in moved if name != changed]):
            raise ValueError(
                f"Also changed: {', '.join(others)}. If two parts change at once, nobody can tell which one helped. "
                "Put them back, or use --changed all."
            )
        if all(
            (before / view).is_file() and _digest(before / view) == _digest(folder / view) for view in plan["views"]
        ):
            raise ValueError("The views are the same as in the version that you kept. Render them again.")
        built_from = {*_shared(plan), *(file for part in plan["parts"] for file in part.get("files", ()))}
        stale = [
            file
            for file in plan["deliver"]
            if file not in built_from and (before / file).is_file() and _digest(before / file) == _digest(folder / file)
        ]
        if stale and not sketch:
            raise ValueError(f"{', '.join(stale)} still shows the version before this change. Render it again.")
    number = len(plan["rounds"]) + 1
    saved_files = []
    for file in _files(plan):
        if not (folder / file).is_file() or _mark(folder / file) in _stand_ins(plan):
            continue  # a sketch has no finished files yet, or only the copy of an earlier one
        copy = _store(source) / str(number) / file
        copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(folder / file, copy)
        saved_files.append(file)

    # Critics often take the version that they see first. So half of them get the new one as A, and half as B.
    sides = [{"A": number}]
    if best and not alone:  # what was taken out is judged alone, see judge()
        sides = [{"A": number, "B": best["round"]}, {"A": best["round"], "B": number}]
        if backend == "gemini" and readers % 2:
            raise ValueError("--readers takes an even number, because each half sees the versions in another order.")
    out = Path(out_dir)
    if out.exists() and any(out.iterdir()):
        raise ValueError(f"{out} is not empty. A critic must not find an older packet in it.")
    packets: list[tuple[list[Path], str]] = []
    for name, versions in enumerate(sides, start=1):
        packet = out / str(name)
        packet.mkdir(parents=True, exist_ok=True)
        pictures = []
        for side, at in versions.items():
            has = plan if at == number else plan["rounds"][at - 1].get("plan", plan)
            for index, view in enumerate(has["views"], start=1):
                picture = packet / f"{side}_{index}{Path(view).suffix.lower()}"
                shutil.copyfile(_store(source) / str(at) / view, picture)
                pictures.append(picture)
        note = _note(plan["medium"], name, list(versions), len(plan["views"]), alone or not best, sketch)
        (packet / "NOTE.txt").write_text(note, encoding="utf-8")
        packets.append((pictures, note))
    entry = {"round": number, "changed": changed, "why": why.strip(), "sides": sides, "boxes": _boxes(plan)}
    entry["files"] = saved_files
    entry |= {name: True for name, on in (("cut", cut), ("fix", fix), ("sketch", sketch)) if on}
    # A rival has another idea and other parts. If it loses, the plan has to go back with the files.
    entry["plan"] = json.loads(json.dumps({key: plan[key] for key in _IDEA if key in plan}))
    others = {"proof": _proof_note(plan["brief"], len(plan["views"]), sketch)}
    if not sketch and any(sign.isdigit() for sign in plan["brief"]):
        others["numbers"] = _numbers_note(plan["brief"])
    if plan.get("idea"):
        others["idea"] = _idea_note(plan["idea"], len(plan["views"]))
    special: dict[str, tuple[list[Path], str]] = {}
    for name, note in others.items():
        packet = out / name
        packet.mkdir()
        shown = []
        for index, view in enumerate(plan["views"], start=1):
            shown.append(packet / f"A_{index}{Path(view).suffix.lower()}")
            shutil.copyfile(folder / view, shown[-1])
        (packet / "NOTE.txt").write_text(note, encoding="utf-8")
        special[name] = (shown, note)
    entry["asks_also"] = list(special)
    plan["rounds"].append(entry)
    result: dict[str, Any] = {
        "ok": True,
        "round": number,
        "packets": [str(out / str(n + 1)) for n in range(len(sides))],
    }
    if plan["medium"] != "picture":  # a photograph takes its colors from its place
        result["look"] = compare_look(source.parent / plan["views"][0], source)
    if backend == "gemini":
        answers = _store(source) / str(number) / "answers.json"
        try:
            with ThreadPoolExecutor(len(special)) as pool:
                asked = {
                    name: pool.submit(_ask_gemini, [packet], ALSO[name], model) for name, packet in special.items()
                }
                found = _ask_gemini(packets, readers // len(sides), model)
                found += [answer | {"packet": name} for name, some in asked.items() for answer in some.result()]
        except Exception:
            shutil.rmtree(out)  # it was empty before, and the next try needs it to be
            raise
        answers.write_text(json.dumps(found, indent=2, ensure_ascii=False), encoding="utf-8")
        result |= {"answers": str(answers), "readers": len(found)}
        result["next"] = f"loop judge {path} --answers {answers}"
    else:
        who = "Start two agents for each packet" if len(sides) > 1 else "Start four agents"
        who += "".join(f", {ALSO[name]} for the packet '{name}'" for name in special) + ","
        result["next"] = (
            f"{who} that have not seen the work, and give each one its packet and nothing else. Put all their answers "
            f"in one JSON list outside {out}, and run 'loop judge {path} --answers <list>'."
        )
    _save(source, plan)
    return result


def _ask_gemini(packets: Sequence[tuple[list[Path], str]], each: int, model: str) -> list[dict[str, Any]]:
    """As many answers to every packet, because the order of the versions sways a critic."""
    from .edit_study import _resolve_gemini_api_key

    key = _resolve_gemini_api_key()
    if not key:
        raise ValueError("--backend gemini needs a Gemini API key. Without one, give the packets to separate agents.")
    bodies = []
    for pictures, note in packets:
        parts: list[dict[str, Any]] = []
        for picture in pictures:
            with Image.open(picture) as opened:
                small = opened.convert("RGB")
            small.thumbnail((1600, 1600))
            data = io.BytesIO()
            small.save(data, "JPEG", quality=90)
            parts += [
                {"text": picture.stem},
                {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(data.getvalue()).decode()}},
            ]
        bodies.append(
            {
                "contents": [{"parts": [*parts, {"text": note}]}],
                "generationConfig": {"responseMimeType": "application/json"},
            }
        )

    lost: list[str] = []

    def read(turn: int) -> dict[str, Any] | None:
        request = urllib.request.Request(
            f"{_FAMILY}/{model}:generateContent",
            json.dumps(bodies[turn % len(bodies)]).encode(),
            {"Content-Type": "application/json", "x-goog-api-key": key},
        )
        slow = 0
        for wait in (3, 10, 25, 0):
            try:
                with urllib.request.urlopen(request, timeout=150) as response:
                    answer = json.load(response)
                break
            except urllib.error.HTTPError as error:
                said = f"Gemini answered {error.code}: {error.read().decode(errors='replace')[:300]}"
                if error.code not in (429, 500, 502, 503, 504):
                    raise RuntimeError(said) from error
            except (OSError, http.client.HTTPException, ValueError) as error:  # it takes too long, or breaks off
                said, slow = f"Gemini did not finish its answer: {error}", slow + 1
            if not wait or slow == 2:
                lost.append(said)
                return None  # the others have answered, and were paid for
            time.sleep(wait)
        try:
            text = "".join(part.get("text", "") for part in answer["candidates"][0]["content"]["parts"])
            found = json.loads(re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M))
        except (KeyError, IndexError, json.JSONDecodeError):
            return None  # one reader who does not finish does not spoil the round; the number of readers is reported
        return {**found, "packet": turn % len(bodies) + 1} if isinstance(found, dict) else None

    with ThreadPoolExecutor(min(each * len(bodies), 6)) as pool:
        answers = [answer for answer in pool.map(read, range(each * len(bodies))) if answer]
    answered = [[answer for answer in answers if answer["packet"] == name + 1] for name in range(len(bodies))]
    even = min(map(len, answered))
    if not even:
        why = f" {lost[-1]}" if lost else ""
        raise RuntimeError(f"Too few readers answered with the JSON that the note asks for. Try again.{why}")
    return [answer for some in answered for answer in some[:even]]


NEAR = 0.07  # critics who mean the same thing point this close to each other, as a share of the view
NOWHERE = "a place outside every part"


def _place(point: Any) -> tuple[int, float, float]:
    """A point of a reader. They write the view as 2, "2" or, after the name of its file, "B_2"."""
    view, x, y = point
    return int(str(view).rpartition("_")[2]), float(x), float(y)


def _at(boxes: dict[str, dict[str, Any]], point: tuple[int, float, float]) -> str | None:
    """The part at a point. Of two that overlap, the smaller one is meant."""
    view, x, y = point
    hit = []
    for name, places in boxes.items():
        for left, top, w, h in _places(places[str(view)]) if places.get(str(view)) else ():
            if left - 0.01 <= x <= left + w + 0.01 and top - 0.01 <= y <= top + h + 0.01:
                hit.append((w * h, name))
    return min(hit)[1] if hit else None


def _points(answer: dict[str, Any], which: str) -> list[tuple[int, float, float]]:
    try:
        points = [_place(point) for point in answer[which]["looks"]]
    except (KeyError, TypeError, ValueError):
        points = []
    if not points:
        side = answer[which]["side"]
        raise ValueError(f'Reader {answer["reader"]}: "{side}" has no list of looks such as [[1, 0.4, 0.6], ...].')
    return points


def _named(answer: dict[str, Any], key: str) -> list[tuple[tuple[int, float, float] | None, str]]:
    """What a reader faults or would not miss. Without a usable point it still counts, only not for a part."""
    found = []
    for fault in answer.get(key) or ():
        try:
            at = _place(fault["at"])
        except (KeyError, TypeError, ValueError):
            at = None
        found.append((at, str(fault.get("what", "")) if isinstance(fault, dict) else str(fault)))
    return found


def _boxes(plan: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {part["name"]: dict(part.get("boxes") or {}) for part in plan["parts"]}


def _sorted_out(entry: dict[str, Any], answers: Any, file: str | Path) -> list[dict[str, Any]]:
    """The answers by version, 'new' and 'old', whatever letter each critic saw."""
    answers = answers if isinstance(answers, list) else [answers]
    if not answers or not all(isinstance(answer, dict) for answer in answers):
        raise ValueError(f"{file} holds no answers.")
    out, count = [], Counter()
    for reader, answer in enumerate(answers, start=1):
        packet = answer.get("packet", 1 if len(entry["sides"]) == 1 else None)
        if packet not in range(1, len(entry["sides"]) + 1):
            raise ValueError(f'Reader {reader}: "packet" has to be the number in their note.')
        count[packet] += 1
        letters = {side: "new" if at == entry["round"] else "old" for side, at in entry["sides"][packet - 1].items()}
        found = {which: {**(answer.get(side) or {}), "side": side} for side, which in letters.items()}
        better = str(answer.get("better", "same")).strip().upper()
        out.append({**found, "better": letters.get(better, "same"), "took": better, "reader": reader})
    if len(set(count.values())) > 1 or len(count) != len(entry["sides"]):
        raise ValueError(
            "Each packet needs the same number of answers. Critics lean towards the version that they see first, and "
            "only an even split cancels that."
        )
    return out


def _same_thing(
    answers: Sequence[dict[str, Any]], which: str, boxes: dict[str, dict[str, Any]]
) -> list[dict[str, Any]]:
    """What at least half of the critics would not miss, by its place. A part can hold ten things, a place holds one."""
    said = [
        (answer["reader"], at, what)
        for answer in answers
        for at, what in _named(answer[which], "spare")
        if at is not None
    ]
    things: list[dict[str, Any]] = []
    left = said
    while left:
        near = [
            [other for other in left if other[1][0] == at[0] and all(abs(other[1][i] - at[i]) <= NEAR for i in (1, 2))]
            for _, at, _ in left
        ]
        most = max(near, key=lambda some: len({reader for reader, _, _ in some}))
        readers = len({reader for reader, _, _ in most})
        if readers < max(2, len(answers) / 2):
            break
        at = most[0][1]
        things.append(
            {"at": list(at), "part": _at(boxes, at), "readers": readers, "what": [what for _, _, what in most]}
        )
        left = [other for other in left if other not in most]
    return things


def _seen(plan: dict[str, Any], answers: Sequence[dict[str, Any]], which: str, number: int) -> dict[str, Any]:
    boxes = plan["rounds"][number - 1]["boxes"]  # where the parts were in that version, not where they are now
    role = {part["name"]: part["role"] for part in plan["rounds"][number - 1].get("plan", plan)["parts"]}
    first: Counter[str] = Counter()
    second, strays = 0, []
    at_first: dict[str, list[list[float]]] = {}
    for answer in answers:
        points = _points(answer, which)
        looks = [_at(boxes, point) for point in points]
        first[looks[0] or NOWHERE] += 1
        at_first.setdefault(looks[0] or NOWHERE, []).append(list(points[0]))
        if looks[0] is None:
            strays.append(list(points[0]))
        second += any(name and role.get(name) == "then" for name in looks[1:])
    by_part: dict[str, dict[str, list[str]]] = {"faults": {}, "spare": {}, "ordinary": {}}
    for key, parts in by_part.items():
        for answer in answers:
            named: dict[str, str] = {}
            for at, what in _named(answer[which], key):
                named.setdefault((at and _at(boxes, at)) or NOWHERE, what)
            for name, what in named.items():  # one reader counts once for a part
                parts.setdefault(name, []).append(what)
    right = sum(count for name, count in first.items() if role.get(name) == "first")
    return {
        "first": dict(first.most_common()),
        "first_right": right / len(answers),
        "then_right": second / len(answers),
        **by_part,
        "nobody_misses": _same_thing(answers, which, boxes),
        "missing": [str(what) for answer in answers for what in answer[which].get("missing") or ()],
        "at_first": at_first,
        "strays": strays,
        "tells": [str(answer[which].get("tells", "")) for answer in answers],
        "felt": [str(answer[which].get("felt", "")) for answer in answers],
        "friend": sum(str(answer[which].get("friend", "")).strip().lower().startswith("yes") for answer in answers),
    }


def _restore(
    source: Path, plan: dict[str, Any], stored: dict[str, Any], outgoing: dict[str, Any]
) -> tuple[list[str], list[str]]:
    """Switch between saved rounds. Only the outgoing round's own unchanged files may be removed."""
    root = source.parent
    snapshot, other = (_store(source) / str(one["round"]) for one in (stored, outgoing))
    outgoing_files = outgoing.get("files")
    if outgoing_files is None:
        outgoing_files = [file for file in _files(plan) if (other / file).is_file()]
    saved_plan = stored.get("plan") or {}
    if "files" in stored:
        for key in _IDEA:
            plan.pop(key, None)
    plan.update(json.loads(json.dumps(saved_plan)))
    wanted = _files(plan)
    _check_files(source, [*outgoing_files, *wanted])
    # Older rounds did not record which sketch deliverables were already on disk.
    saved = stored.get("files")
    if saved is None:
        saved = [
            file
            for file in wanted
            if not stored.get("sketch")
            or file not in plan["deliver"]
            or file in plan["views"]
            or (snapshot / file).is_file()
        ]
    if not set(saved).issubset(wanted):
        raise ValueError(f"Cannot restore round {stored['round']}: files do not match its plan.")
    for folder, names in ((snapshot, saved), (other, outgoing_files)):
        if folder.is_symlink() or any((folder / name).resolve() != folder.resolve() / name for name in names):
            raise ValueError(f"Cannot restore through a symbolic link in {folder}.")
    missing = [file for file in saved if not (snapshot / file).is_file()]
    if missing:
        raise ValueError(f"Cannot restore round {stored['round']}: saved files are missing: {', '.join(missing)}.")

    # Check before touching working files. A new edit may have landed while the critics were looking.
    selected = {Path(file) for file in saved}
    removed, restored = [], []
    for file in outgoing_files:
        target, copy = root / file, other / file
        if not target.is_file():
            continue
        if Path(file) in selected and _digest(target) == _digest(snapshot / file):
            continue
        if not copy.is_file() or _digest(target) != _digest(copy):
            raise ValueError(f"Cannot restore over newer work in {file}. Save it separately before judging again.")
        if Path(file) not in selected:
            removed.append(file)
    for file in saved:
        copy, target = snapshot / file, root / file
        if not target.is_file() or _digest(copy) != _digest(target):
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(copy, target)
            restored.append(file)
    for file in removed:
        (root / file).unlink()
    for part in plan["parts"]:
        part["boxes"] = stored["boxes"].get(part["name"], part.get("boxes"))
    return restored, removed


def judge(
    path: str | Path,
    answers_file: str | Path,
    *,
    story: str | None = None,
    closer: str | None = None,
    taste: str | Path = "",
) -> dict[str, Any]:
    """Keep or undo the last change, and name the one part to work on next."""
    source, plan = _load(path)
    if not plan["rounds"]:
        raise ValueError("There is nothing to judge. Run 'loop ask' first.")
    entry = plan["rounds"][-1]
    before = entry.pop("kept", None)  # judged already, when somebody has read what the critics tell
    if before is not None and story is closer is None:
        raise ValueError("This round is judged. Add --story or --closer, or change a part and run 'loop ask'.")
    closer = entry["closer"] = closer or entry.get("closer")
    given = _load_json_file(answers_file)
    given = given if isinstance(given, list) else [given]
    also = {
        name: [answer for answer in given if isinstance(answer, dict) and answer.get("packet") == name] for name in ALSO
    }
    about, proofs = also["idea"], also["proof"] + [_wrong_labels(answer) for answer in also["numbers"]]
    rest = [answer for answer in given if not (isinstance(answer, dict) and answer.get("packet") in ALSO)]
    answers = _sorted_out(entry, rest, answers_file)
    for name, some in also.items():
        if name in entry.get("asks_also", ()) and not some:
            raise ValueError(
                f"Nobody has answered the packet '{name}'. Give it to {ALSO[name]} agents who get no other packet."
            )
    number, earlier = entry["round"], plan["rounds"][:-1]
    fill = entry["fill"] = _filled(about) if about else None
    entry["mistakes"] = _mistakes(proofs)
    rivals = {which: at for at in entry["sides"][0].values() for which in [("old", "new")[at == number]]}
    seen = {at: _seen(plan, answers, which, at) for which, at in rivals.items()}
    for at, found in seen.items():
        (_store(source) / str(at) / "seen.json").write_text(json.dumps(found, ensure_ascii=False), encoding="utf-8")
    new, old, reason = seen[number], None, "It is the first version."
    kept = True
    if entry.get("cut"):
        # In a test, 8 of 8 critics would not miss a table, and none of 8 missed it when it was gone. But when 8 saw
        # both versions side by side, 5 wanted it back. So a cut is never compared, or nothing could ever go.
        last = _best(plan)
        old = seen[last["round"]] = _load_json_file(_store(source) / str(last["round"]) / "seen.json")
        fell = new["first_right"] <= 0.5 < old["first_right"]
        kept = not fell and story != "misses" and closer != "old"
        reason = "What you took out is not needed, unless the readers now tell less or look for it."
        if fell:
            reason = "Without it, fewer of them look at the right thing first."
        elif not kept:
            reason = "Without it, the piece says less."
        entry.pop("needed", None)
        if not kept:
            entry["needed"] = [thing["at"] for thing in old["nobody_misses"]]
    elif entry.get("fix"):  # a mistake is not a matter of taste, so nobody votes on it
        last = _best(plan)
        old = seen[last["round"]] = _load_json_file(_store(source) / str(last["round"]) / "seen.json")
        kept = closer != "old" and not new["first_right"] <= 0.5 < old["first_right"]
        reason = "The repair stays." if kept else "Since the repair, fewer of them look at the right thing first."
    elif "old" in rivals:
        old = seen[rivals["old"]]
        votes = Counter(answer["better"] for answer in answers)
        entry["votes"] = {which: votes[which] for which in ("new", "old", "same")}
        # One reader who looks elsewhere is chance. Two, or the majority, are not.
        lost = round((old["first_right"] - new["first_right"]) * len(answers))
        fell = lost > 1 or new["first_right"] <= 0.5 < old["first_right"]
        liked = votes["new"] > votes["old"] or (
            votes["new"] == votes["old"] and new["first_right"] > old["first_right"]
        )
        # What two more would tell a friend about beats what most find nicer. Votes alone always end at the safe one.
        if abs(more := new["friend"] - old["friend"]) > 1 or (more and votes["new"] == votes["old"]):
            liked = more > 0
        # A tidy piece with the idea in a panel is what critics are used to, so they vote for it.
        filled_before = (_best(plan) or {}).get("fill")
        if fill and filled_before and abs(fill["percent"] - filled_before["percent"]) >= 15:
            liked = fill["percent"] > filled_before["percent"]
        # Critics like the cleaner version. If that alone decided, every round would polish the meaning away.
        kept = not fell and (closer == "new" or (liked and closer != "old"))
        reason = f"{votes['new']} of {len(answers)} prefer the new version, and {votes['old']} the old one." + (
            " Fewer of them look at the right thing first." if fell else ""
        )
        if fill and filled_before:
            reason += (
                f" The idea fills {fill['percent']} percent of the new one, and {filled_before['percent']} of the old."
            )
        if new["friend"] != old["friend"]:
            reason += f" {new['friend']} would tell a friend about the new one, and {old['friend']} about the old one."
        if len({answer["took"] for answer in answers}) == 1 and votes["new"] == votes["old"]:
            reason += " All of them took the version that they saw first, so they see no real difference."
        if closer in ("new", "old") and not fell:
            reason += f" What the {closer} one tells is closer to what you meant, and that comes first."
    previous = _best(plan)
    entry["kept"], entry["reason"] = kept, reason
    restored, removed = [], []
    if kept != (before is not False):  # the folder holds the other version. Do not touch newer work without a reason
        stored, outgoing = (entry, previous) if kept else (previous, entry)
        restored, removed = _restore(source, plan, stored, outgoing)
    now = seen[_best(plan)["round"]]
    entry |= {"first_right": now["first_right"], "then_right": now["then_right"]}

    work = _next_step(plan, now, sum(now["first"].values()))
    if (
        story == "misses" and not entry.get("cut") and now["first_right"] > 0.5
    ):  # a better finish does not help a piece that says something else
        work = {
            "part": "all",
            "because": "The eyes go where they should, but the readers tell another story.",
            "do": "Find the one thing that makes them tell it, and change only the part that it belongs to.",
        }
    filled = _best(plan).get("fill")
    if (
        filled
        and not filled["whole"]
        and not entry.get("sketch")
        and sum(bool(past.get("grow")) for past in earlier) < 2
    ):
        entry["grow"] = True
        work = {
            "part": "all",
            "because": f"The idea fills only {filled['percent']} percent. Beside it stand: "
            + " / ".join(filled["beside_it"]),
            "promised_and_missing": filled["promised_and_missing"],
            "do": "Repair nothing yet. Let the idea grow to the edge of every view. Each headline, text column, panel and "
            "footer beside it says something: let the idea itself say that, or drop it. If it cannot carry the facts, it "
            "is the wrong idea: take the next one from 'ways dare'. Ask with --changed all.",
        }
    told = now["friend"] or any(past.get("pushed") for past in earlier)
    if plan.get("idea") and not told and not any(entry.get(kind) for kind in ("sketch", "grow", "fix", "cut")):
        entry["pushed"] = True  # once is enough: critics are slow to love anything
        work = {
            "part": "all",
            "because": "Nobody would tell a friend about it.",
            "do": "Repair nothing yet, because repairs do not change that. Read 'they_felt': who is in this, and what do "
            "they lose or gain? If nobody is, or nobody cares, or it falls apart into things that have nothing to do with "
            "each other, build the idea whose sketch lost, or another one from 'ways dare', and ask with --changed all. If "
            "people did feel something, take this idea further, to where you would hesitate. If it fails, the old files "
            "come back.",
        }
    best = _best(plan)
    wrong = best.get("mistakes") or []
    if (
        wrong
        and not any(entry.get(kind) for kind in ("grow", "pushed"))
        and not all(past.get("fix") for past in plan["rounds"][-2:])
    ):
        later = work
        work = {
            "part": "all",
            "because": f"There {'is a mistake' if len(wrong) == 1 else f'are {len(wrong)} mistakes'} that anybody can see.",
            "mistakes": wrong,
            "do": "Look at each place yourself, repair all of them in one go, change nothing else, and run 'loop ask' with "
            "--fix. If the user wants one of them so, or everybody takes a figure of speech as it is meant, leave it. If nothing is left to repair, go on with 'after_that'.",
            "after_that": later,
        }
    if entry.get("sketch"):
        work = _hand_over(source, plan) | _after_sketch(plan, now)
    risky = [part["name"] for part in plan["parts"] if part.get("risk")]
    if work and (work["part"] in risky or any(thing["in"] in risky for thing in work.get("take_out", ()))):
        work["but"] = (
            f"This carries the risk that you chose: {plan.get('breaks')} Some have to dislike it, or it is none. Repair how "
            "it is made, and keep the risk. Only if people no longer get what they came for, go back."
        )
    if work and work["part"] != "all":
        tries = [past for past in plan["rounds"] if past.get("changed") == work["part"]]
        if len(tries) >= 2 and not any(past.get("kept") for past in tries[-2:]):
            work["do"] = "Two attempts did not help. Do not turn it up or down again. Make this part in another way."
            offers = suggest_ways(taste or source.parent / "taste.jsonl", plan["does"], plan["medium"], plan["say"])
            work["ways"] = [{key: way[key] for key in ("way", "how")} for way in offers["ways"]]
    undone = [past.get("kept") for past in plan["rounds"][-3:]] == [False] * 3
    if undone and work:
        work["stop"] = "Three changes in a row did not help. Show the user the version that you have, and ask them."
    entry["next"] = work["part"] if work else None
    _save(source, plan)
    done = work is None and story == "fits"
    advice = _advice(entry, story, closer, old)
    return {
        "ok": True,
        "round": number,
        "kept": kept,
        "reason": reason,
        **({"put_back": restored} if restored else {}),
        **({"removed": removed} if removed else {}),
        "would_tell_a_friend": now["friend"],
        **({"idea_fills": filled} if filled else {}),
        "looked_first_at": now["first"],
        "meant": plan["say"],
        "readers_tell": {"new": new["tells"], "old": old["tells"]} if old else new["tells"],
        "they_felt": now.get("felt", []),
        "faults": now["faults"],
        "would_not_miss": now["spare"],
        **({"looked_for_and_did_not_find": new["missing"]} if new["missing"] else {}),
        "seen_a_hundred_times": now["ordinary"],
        "done": done,
        "next": work
        or (
            "Show it to the user, and write down what they say."
            if done
            else "Read 'readers_tell' next to 'meant'. Then run this once more with --story fits or --story misses."
        ),
        **({"and": advice} if advice else {}),
    }


def _hand_over(source: Path, plan: dict[str, Any]) -> dict[str, Any]:
    """Save the sketch that leads as the files the user asked for, until the finished ones take their place.

    In a live run the time ended after the sketches. The best poster of all was in the folder, and nothing under its name.
    """
    best, root = _best(plan) or {}, source.parent
    has, made = best.get("plan") or plan, {}
    ours = _stand_ins(plan)
    built = [*_shared(has), *(file for part in has["parts"] for file in part.get("files", ()))]
    last = plan["rounds"][-1]
    missing = []
    for file in plan["deliver"]:
        target, kind = root / file, Path(file).suffix.lower()
        lost = _store(source) / str(last["round"]) / file if last is not best else None
        of_loser = lost and lost.is_file() and target.is_file() and _digest(lost) == _digest(target)
        if target.is_file() and _mark(target) not in ours:
            if not of_loser or (_store(source) / str(best["round"]) / file).is_file():
                continue  # somebody made this one, so leave it alone
        same = [one for one in dict.fromkeys(built) if Path(one).suffix.lower() == kind]
        beside = [one for one in same if (root / one).parent == target.parent]  # or its own files are out of reach
        if kind in Image.registered_extensions() and len(has["views"]) == 1:
            target.parent.mkdir(parents=True, exist_ok=True)
            view = _store(source) / str(best["round"]) / has["views"][0]
            if view.suffix.lower() == kind:
                shutil.copyfile(view, target)
            else:
                with Image.open(view) as picture:
                    picture.convert("RGB").save(target)
        elif len(same) == len(beside) == 1 and same[0] != file:
            shutil.copyfile(_store(source) / str(best["round"]) / same[0], target)
        else:
            missing.append(file)
            continue
        made[file] = _mark(target)
    if made:
        best["stand_in"] = made
    found: dict[str, Any] = {}
    if made:
        found["saved_for_now"] = (
            f"The sketch that leads is saved as {', '.join(made)}, so that there is always a piece."
        )
    if missing:
        found["before_anything_else"] = (
            f"Save this sketch as {', '.join(missing)} now, rough as it is, so that there is a piece if the time or the "
            "money runs out."
        )
    return found


def _stand_ins(plan: dict[str, Any]) -> set[str]:
    return {mark for past in plan["rounds"] for mark in (past.get("stand_in") or {}).values()}


def _mark(file: Path) -> str:
    """Which copy this is. A finished file may look the same as its sketch, but it is written anew."""
    return f"{_digest(file)} {file.stat().st_mtime_ns}"


def _after_sketch(plan: dict[str, Any], seen: dict[str, Any]) -> dict[str, Any]:
    """A sketch costs little, so there are two of them before one is finished."""
    best, sketches = _best(plan) or {}, sum(bool(entry.get("sketch")) for entry in plan["rounds"])
    work: dict[str, Any] = {"part": "all"}
    if sketches < 2 or (sketches < 4 and not seen["friend"]):
        work["because"] = (
            "One idea is no choice." if sketches < 2 else "Nobody would tell a friend about any of the sketches so far."
        )
        work["do"] = (
            "Sketch another idea from 'ways dare', one in which something else happens"
            + (", and make it in another way than this one, see 'made'" if plan["medium"] in FREE else "")
            + ". Write it into the plan in place of "
            "this one, with its own parts and views, and run 'loop ask --sketch --changed all --why \"<the "
            "idea>\"'. If it loses, this one comes back, plan and files."
        )
    else:
        work["because"] = f"'{plan.get('idea') or plan['say']}' is the sketch that stayed."
        work["do"] = (
            "Finish it: every view, every fact and the files under 'deliver'. Keep what the sketch does to people, and keep "
            "it the whole piece. What you add for the finish is where ideas shrink. Make every plate and clip anew at the size "
            "of its closest look, because nothing from a sketch survives being enlarged. Then run 'loop ask' without --sketch."
        )
    fill = best.get("fill") or {}
    more = {"mistakes": best.get("mistakes"), "beside_it": fill.get("beside_it"), "they_missed": seen.get("missing")}
    return work | {key: value for key, value in more.items() if value}


def _wrong_labels(answer: dict[str, Any]) -> dict[str, Any]:
    """What a reader of the small print objects to, in the words of a proofreader."""
    rows = answer.get("numbers")
    return {
        "mistakes": [
            {
                "at": row.get("at"),
                "what": f"'{row.get('label', '')}' says: {row.get('claims', '')} The request says: {row.get('request', '')}"
                + (f" Perhaps: '{row['instead']}'." if row.get("instead") else ""),
            }
            for row in (rows if isinstance(rows, list) else ())
            if isinstance(row, dict) and str(row.get("same", "")).strip().lower().startswith("no")
        ]
    }


def _mistakes(proofs: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """What proofreaders found. Two who point at the same place mean the same thing."""
    found: list[dict[str, Any]] = []
    for reader, proof in enumerate(proofs):
        for at, what in _named(proof, "mistakes"):
            same = next(
                (
                    one
                    for one in found
                    if at
                    and one["at"]
                    and one["at"][0] == at[0]
                    and all(abs(one["at"][i] - at[i]) <= NEAR for i in (1, 2))
                ),
                None,
            )
            if same:
                same["readers"].add(reader)
            else:
                found.append({"at": list(at) if at else None, "what": what, "readers": {reader}})
    return [{**one, "readers": len(one["readers"])} for one in sorted(found, key=lambda one: -len(one["readers"]))]


def _advice(entry: dict[str, Any], story: str | None, closer: str | None, old: dict[str, Any] | None) -> str:
    if entry.get("cut"):
        if not entry["kept"] or story:
            return ""
        return (
            "Compare what the readers tell now and before. If they tell less, or look for what you took out, run this "
            "again with --story misses, and it comes back. A hole where it was is no reason: close it."
        )
    if old and closer is None:
        return "If one version tells more of what you meant, run this again with --closer new or --closer old."
    return ""


def _next_step(plan: dict[str, Any], seen: dict[str, Any], readers: int) -> dict[str, Any] | None:
    """What can go, then one part by what it costs the piece: the wrong first look, the missed second, a shared fault."""
    role = {part["name"]: part["role"] for part in plan["parts"]}
    needed = [*(plan.get("keep") or ()), *(at for past in plan["rounds"] for at in past.get("needed", ()))]
    things = [
        thing
        for thing in seen["nobody_misses"]
        if not any(
            thing["at"][0] == at[0] and all(abs(thing["at"][i] - at[i]) <= NEAR for i in (1, 2)) for at in needed
        )
    ]
    if any(thing["readers"] > readers / 2 for thing in things):
        return {
            "part": "all",
            "because": f"{things[0]['readers']} of {readers} would not miss the same thing.",
            "take_out": [{"at": thing["at"], "in": thing["part"], "what": thing["what"][0]} for thing in things],
            "do": "Take all of it out in one go, and let what stays use the room, so that no hole is left. Put nothing "
            "in its place, and do not say it somewhere else. Then run 'loop ask' with --cut. But nobody misses a source, a "
            "unit, a warning or a way out before they need it: leave those, and add their 'at' to 'keep' in the plan.",
        }
    if seen["first_right"] <= 0.5:
        thief = next(name for name in seen["first"] if role.get(name) != "first")
        if thief == NOWHERE:
            return {
                "part": "all",
                "because": f"{seen['first'][thief]} of {readers} look first at {thief}: {seen['strays']}.",
                "do": "Look what is there, and add it to 'parts' with its box, its files and its role. If it says what the "
                "piece should say, its role is 'first'. If not, make it quieter.",
            }
        return {
            "part": thief,
            "because": f"{seen['first'][thief]} of {readers} look first at {thief}, at {seen['at_first'][thief]}.",
            "do": "Make it quieter: less contrast, color, sharpness, size or face. Do not make the right thing louder.",
        }
    if "then" in role.values() and seen["then_right"] <= 0.5:
        part = next(name for name, kind in role.items() if kind == "then")
        return {
            "part": part,
            "because": f"Only {round(seen['then_right'] * readers)} of {readers} ever look at {part}.",
            "do": "Tie it to what is seen first: the same color, the same shape, or a place next to it.",
        }
    shared = sorted(
        ((len(what), name) for name, what in seen["faults"].items() if len(what) > readers / 2), reverse=True
    )
    if shared:
        name = shared[0][1]
        return {
            "part": name if name in role else "all",
            "because": f"{shared[0][0]} of {readers} point at {name}.",
            "do": "Repair what they describe, and nothing else: " + " / ".join(seen["faults"][name]),
        }
    # Everybody can name something ordinary. Only when all of them mean the same part is it a habit of the maker.
    habit = next((name for name, what in seen["ordinary"].items() if len(what) == readers and name in role), None)
    if habit:
        return {
            "part": habit,
            "because": f"All {readers} have seen {habit} a hundred times before.",
            "do": "Make it from the thing that you named under 'look_from': its real ground, its lettering, how it is made. "
            "They have seen: " + " / ".join(seen["ordinary"][habit]),
        }
    return None
