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
import io
import json
import re
import secrets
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
from .ways import EFFECTS, MEDIA, suggest_ways

QUESTIONS: dict[str, str] = {
    "say": "What should somebody have felt or understood when they look away? One sentence.",
    "does": f"What does the piece do to them? One of: {', '.join(EFFECTS)}.",
    "fades": "What is there but should not be noticed?",
    "views": "Pictures of the piece, in order: the picture, each screen size, the slides, or frames of the film.",
    "parts": "What it is built from. Each has a name, a role (first, then or quiet), its files, and its boxes: "
    "{view number: [x, y, width, height]}, from 0 to 1. Files that several parts need go into 'shared'.",
}
ROLES = ("first", "then", "quiet")
LAST_QUESTION: dict[str, str] = {
    "picture": "Through whose eyes do we see this, what do they look at, and what do they feel in that second?",
    "page": "What is this page for, what would you press first, and what do you expect to happen?",
    "chart": "What is the answer, in one sentence with a number in it?",
    "film": "The views are frames in their order. What is different at the end, and where would you stop watching?",
    "scene": "What would you touch or turn first, and what do you expect to happen?",
    "slides": "The views are slides in their order. Say the whole talk in one line. Which slide would you drop?",
    "story": "The views are steps in their order. What do you know at the end that you did not know at the start?",
}
DEFAULT_CRITIC = "gemini-flash-latest"  # an alias, so that the critic gets better without a change here
_FAMILY = "https://generativelanguage.googleapis.com/v1beta/models"


def start_loop(path: str | Path, medium: str) -> dict[str, Any]:
    target = Path(path)
    if target.exists():
        raise ValueError(f"{target} exists already. Go on with it, or choose another name.")
    part = {"name": "", "role": "first", "files": [], "boxes": {"1": [0, 0, 0, 0]}}
    plan = {
        "medium": medium,
        "say": "",
        "does": "",
        "fades": "",
        "views": [],
        "parts": [part],
        "shared": [],
        "rounds": [],
    }
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    return {"ok": True, "path": str(target), "questions": QUESTIONS, "effects": EFFECTS}


def _box(value: Any) -> tuple[float, float, float, float]:
    x, y, w, h = (float(number) for number in value)
    if not (0 <= x < 1 and 0 <= y < 1 and 0 < w <= 1 and 0 < h <= 1):
        raise ValueError
    return x, y, w, h


def _load(path: str | Path) -> tuple[Path, dict[str, Any]]:
    """The plan, once it says enough to judge the piece by."""
    source, plan = Path(path), _load_json_file(path)
    wrong = [f"{key}: {QUESTIONS[key]}" for key in QUESTIONS if not plan.get(key)]
    if plan.get("medium") not in MEDIA:
        wrong.append(f"medium: one of {', '.join(MEDIA)}.")
    if plan.get("does") and plan["does"] not in EFFECTS:
        wrong.append(f"does: '{plan['does']}' is not one of {', '.join(EFFECTS)}.")
    views, names = plan.get("views") or [], [part.get("name") for part in plan.get("parts") or []]
    every = [*views, *(file for part in plan.get("parts") or [] for file in part.get("files") or ()), *_shared(plan)]
    root = source.parent.resolve()
    wrong += [
        f"{file} is outside the folder of the plan."
        for file in every
        if not (root / file).resolve().is_relative_to(root)
    ]
    wrong += [f"{file} does not exist." for file in every if not (source.parent / file).is_file()]
    if len(set(names)) != len(names) or not all(names):
        wrong.append("parts: every part needs a name of its own.")
    for part in plan.get("parts") or []:
        name = part.get("name") or "a part"
        if part.get("role") not in ROLES:
            wrong.append(f"{name}: its role is one of {', '.join(ROLES)}.")
        for view, box in (part.get("boxes") or {}).items():
            try:
                _box(box)
                if not 1 <= int(view) <= len(views):
                    raise ValueError
            except (TypeError, ValueError):
                wrong.append(
                    f"{name}: the box of view {view} is not [x, y, width, height] from 0 to 1 in a view that exists."
                )
    if not any(part.get("role") == "first" and part.get("boxes") for part in plan.get("parts") or []):
        wrong.append("parts: no part has the role 'first' and a box. What should be seen first?")
    if wrong:
        raise ValueError(f"{path} is not ready. " + " ".join(wrong))
    return source, plan


def _store(source: Path) -> Path:
    return source.parent / f".{source.stem}"


def _digest(file: Path) -> str:
    return hashlib.sha256(file.read_bytes()).hexdigest()


def _shared(plan: dict[str, Any]) -> list[str]:
    """Files that hold the parts together, such as page.html. A change to one is a change of the structure."""
    return list(plan.get("shared") or ())


def _files(plan: dict[str, Any]) -> list[str]:
    return list(
        dict.fromkeys(
            [*plan["views"], *(file for part in plan["parts"] for file in part.get("files", ())), *_shared(plan)]
        )
    )


def _best(plan: dict[str, Any]) -> dict[str, Any] | None:
    return next((entry for entry in reversed(plan["rounds"]) if entry.get("kept")), None)


def _note(medium: str, versions: Sequence[str], views: int) -> str:
    several = len(versions) > 1
    look = '{"looks": [[view, x, y], [view, x, y], [view, x, y]], "tells": "...", "faults": [{"at": [view, x, y], "what": "..."}]}'
    shape = ", ".join(f'"{version}": {look}' for version in versions)
    choice = ', "better": "A, B or same", "because": "..."' if several else ""
    return (
        f"You see {'two versions, A and B, of one thing' if several else 'one thing, called A'}, and you know nothing about it.\n"
        f"The files are named after the version and the view: A_1 is view 1 of A.{f' There are {views} views.' if views > 1 else ''}\n"
        "It was made with a computer, so do not judge whether it looks real.\n\n"
        "looks: where your eyes go first, next and last. Each is a point such as [1, 0.4, 0.6]: the number of the view, then x and y from 0 to 1, measured "
        "from its top left corner.\n"
        f"tells: what it leaves you with, in two sentences at most. {LAST_QUESTION[medium]}\n"
        "faults: up to three things that weaken it, each with the point where it is. Say what you see there, not how to "
        "repair it. Leave the list empty if nothing does.\n"
        + (
            "better: the version that you would rather keep, and because: what you can see that makes it so.\n"
            if several
            else ""
        )
        + f"\nAnswer with this JSON and nothing else:\n{{{shape}{choice}}}\n"
    )


def ask_goldfish(
    path: str | Path,
    out_dir: str | Path,
    *,
    changed: str | None = None,
    why: str = "",
    backend: str = "local",
    readers: int = 3,
    model: str = DEFAULT_CRITIC,
) -> dict[str, Any]:
    """Keep a copy of this version, and make a packet for critics who know nothing about it."""
    source, plan = _load(path)
    best, folder = _best(plan), source.parent
    if plan["rounds"] and "kept" not in plan["rounds"][-1]:
        raise ValueError("The last packet has no answer yet. Run 'loop judge' with it first.")
    names = [part["name"] for part in plan["parts"]]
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
        if changed not in (*names, "all") or not why.strip():
            raise ValueError(
                f'Say what you changed and what it should do: --changed <part> --why "...". The parts are {", ".join(names)}. '
                "Use 'all' for a new structure."
            )
        if changed != "all" and (others := [name for name in moved if name != changed]):
            raise ValueError(
                f"Also changed: {', '.join(others)}. If two parts change at once, nobody can tell which one helped. "
                "Put them back, or use --changed all."
            )
        if all(_digest(before / view) == _digest(folder / view) for view in plan["views"] if (before / view).is_file()):
            raise ValueError("The views are the same as in the version that you kept. Render them again.")
    number = len(plan["rounds"]) + 1
    for file in _files(plan):
        copy = _store(source) / str(number) / file
        copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(folder / file, copy)

    sides = {"A": number} if not best else dict(zip("AB", (number, best["round"]), strict=True))
    if best and secrets.randbelow(2):
        sides = {"A": best["round"], "B": number}
    packet = Path(out_dir)
    if packet.exists() and any(packet.iterdir()):
        raise ValueError(f"{packet} is not empty. A critic must not find an older packet in it.")
    packet.mkdir(parents=True, exist_ok=True)
    pictures = []
    for side, at in sides.items():
        for index, view in enumerate(plan["views"], start=1):
            picture = packet / f"{side}_{index}{Path(view).suffix.lower()}"
            shutil.copyfile(_store(source) / str(at) / view, picture)
            pictures.append(picture)
    note = _note(plan["medium"], list(sides), len(plan["views"]))
    (packet / "NOTE.txt").write_text(note, encoding="utf-8")
    plan["rounds"].append({"round": number, "changed": changed, "why": why.strip(), "sides": sides})
    plan["rounds"][-1]["boxes"] = _boxes(plan)
    result: dict[str, Any] = {"ok": True, "round": number, "packet": str(packet)}
    if backend == "gemini":
        answers = _store(source) / str(number) / "answers.json"
        try:
            found = _ask_gemini(pictures, note, readers, model)
        except Exception:
            shutil.rmtree(packet)  # it was empty before, and the next try needs it to be
            raise
        answers.write_text(json.dumps(found, indent=2, ensure_ascii=False), encoding="utf-8")
        result |= {"answers": str(answers), "readers": len(found)}
        result["next"] = f"loop judge {path} --answers {answers}"
    else:
        result["next"] = (
            "Give the packet, and nothing else, to three separate agents that have not seen the work. Put their answers "
            "in one JSON list, outside the packet, and run 'loop judge' with it."
        )
    source.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return result


def _ask_gemini(pictures: Sequence[Path], note: str, readers: int, model: str) -> list[dict[str, Any]]:
    from .edit_study import _resolve_gemini_api_key

    key = _resolve_gemini_api_key()
    if not key:
        raise ValueError("--backend gemini needs a Gemini API key. Without one, give the packet to separate agents.")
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
    body = {
        "contents": [{"parts": [*parts, {"text": note}]}],
        "generationConfig": {"responseMimeType": "application/json"},
    }

    def read(_: int) -> dict[str, Any] | None:
        request = urllib.request.Request(
            f"{_FAMILY}/{model}:generateContent",
            json.dumps(body).encode(),
            {"Content-Type": "application/json", "x-goog-api-key": key},
        )
        for wait in (3, 10, 25, 0):
            try:
                with urllib.request.urlopen(request, timeout=120) as response:
                    answer = json.load(response)
                break
            except urllib.error.HTTPError as error:
                if wait and error.code in (429, 500, 502, 503, 504):
                    time.sleep(wait)
                    continue
                said = error.read().decode(errors="replace")[:300]
                raise RuntimeError(f"Gemini answered {error.code}: {said}") from error
        try:
            text = "".join(part.get("text", "") for part in answer["candidates"][0]["content"]["parts"])
            found = json.loads(re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M))
        except (KeyError, IndexError, json.JSONDecodeError):
            return None  # one reader who does not finish does not spoil the round; the number of readers is reported
        return found if isinstance(found, dict) else None

    with ThreadPoolExecutor(min(readers, 4)) as pool:
        answers = [answer for answer in pool.map(read, range(readers)) if answer]
    if not answers:
        raise RuntimeError(
            "No reader answered with the JSON that the note asks for. Try again, or use another --model."
        )
    return answers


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
        if box := places.get(str(view)):
            left, top, w, h = _box(box)
            if left - 0.01 <= x <= left + w + 0.01 and top - 0.01 <= y <= top + h + 0.01:
                hit.append((w * h, name))
    return min(hit)[1] if hit else None


def _points(answer: dict[str, Any], side: str, reader: int) -> list[tuple[int, float, float]]:
    try:
        points = [_place(point) for point in answer[side]["looks"]]
    except (KeyError, TypeError, ValueError):
        points = []
    if not points:
        raise ValueError(f'Reader {reader}: "{side}" has no list of looks such as [[1, 0.4, 0.6], ...].')
    return points


def _faults(answer: dict[str, Any]) -> list[tuple[tuple[int, float, float] | None, str]]:
    """What a reader does not like. A fault without a usable point still counts, only not for a part."""
    found = []
    for fault in answer.get("faults") or ():
        try:
            at = _place(fault["at"])
        except (KeyError, TypeError, ValueError):
            at = None
        found.append((at, str(fault.get("what", "")) if isinstance(fault, dict) else str(fault)))
    return found


def _boxes(plan: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {part["name"]: dict(part.get("boxes") or {}) for part in plan["parts"]}


def _seen(plan: dict[str, Any], answers: Sequence[dict[str, Any]], side: str) -> dict[str, Any]:
    entry = plan["rounds"][plan["rounds"][-1]["sides"][side] - 1]
    boxes = entry["boxes"]  # where the parts were in that version, which is not where they are now
    role = {part["name"]: part["role"] for part in plan["parts"]}
    first: Counter[str] = Counter()
    second, strays = 0, []
    for reader, answer in enumerate(answers, start=1):
        looks = [_at(boxes, point) for point in _points(answer, side, reader)]
        first[looks[0] or NOWHERE] += 1
        if looks[0] is None:
            strays.append(list(_points(answer, side, reader)[0]))
        second += any(name and role.get(name) == "then" for name in looks[1:])
    faults: dict[str, list[str]] = {}
    for answer in answers:
        named = {}
        for at, what in _faults(answer[side]):
            named.setdefault((at and _at(boxes, at)) or NOWHERE, what)
        for name, what in named.items():  # one reader counts once for a part
            faults.setdefault(name, []).append(what)
    right = sum(count for name, count in first.items() if role.get(name) == "first")
    return {
        "first": dict(first.most_common()),
        "first_right": right / len(answers),
        "then_right": second / len(answers),
        "faults": faults,
        "strays": strays,
        "tells": [str(answer[side].get("tells", "")) for answer in answers],
    }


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
    answers = _load_json_file(answers_file)
    answers = answers if isinstance(answers, list) else [answers]
    if not answers or not all(isinstance(answer, dict) for answer in answers):
        raise ValueError(f"{answers_file} holds no answers.")
    sides, number = entry["sides"], entry["round"]
    mine = next(side for side, at in sides.items() if at == number)
    seen = {at: _seen(plan, answers, side) for side, at in sides.items()}
    new, old, reason = seen[number], None, "It is the first version."
    kept = True
    if len(sides) > 1:
        old_side = "B" if mine == "A" else "A"
        old = seen[sides[old_side]]
        votes = Counter(str(answer.get("better", "same")).strip().upper() for answer in answers)
        entry["votes"] = {
            "new": votes[mine],
            "old": votes[old_side],
            "same": len(answers) - votes[mine] - votes[old_side],
        }
        # One reader who looks elsewhere is chance. Two, or the majority, are not.
        lost = round((old["first_right"] - new["first_right"]) * len(answers))
        fell = lost > 1 or new["first_right"] <= 0.5 < old["first_right"]
        liked = votes[mine] > votes[old_side] or (
            votes[mine] == votes[old_side] and new["first_right"] > old["first_right"]
        )
        # Critics like the cleaner version. If that alone decided, every round would polish the meaning away.
        kept = not fell and (closer == "new" or (liked and closer != "old"))
        reason = f"{votes[mine]} of {len(answers)} prefer the new version, and {votes[old_side]} the old one." + (
            " Fewer of them look at the right thing first." if fell else ""
        )
        if closer in ("new", "old") and not fell:
            reason += f" What the {closer} one tells is closer to what you meant, and that comes first."
    entry["kept"], entry["reason"] = kept, reason
    restored = []
    if kept != (before is not False):  # the folder holds the other version. Do not touch newer work without a reason
        stored = _best(plan)
        for file in _files(plan):
            copy = _store(source) / str(stored["round"]) / file
            if copy.is_file() and _digest(copy) != _digest(source.parent / file):
                shutil.copyfile(copy, source.parent / file)
                restored.append(file)
        for part in plan["parts"]:
            part["boxes"] = stored["boxes"].get(part["name"], part.get("boxes"))
    now = seen[_best(plan)["round"]]
    entry |= {"first_right": now["first_right"], "then_right": now["then_right"]}

    work = _next_step(plan, now, len(answers))
    if story == "misses" and now["first_right"] > 0.5:  # a better finish does not help a piece that says something else
        work = {
            "part": "all",
            "because": "The eyes go where they should, but the readers tell another story.",
            "do": "Find the one thing that makes them tell it, and change only the part that it belongs to.",
        }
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
    source.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    done = work is None and story == "fits"
    return {
        "ok": True,
        "round": number,
        "kept": kept,
        "reason": reason,
        **({"put_back": restored} if restored else {}),
        "looked_first_at": now["first"],
        "meant": plan["say"],
        "readers_tell": {"new": new["tells"], "old": old["tells"]} if old else new["tells"],
        "faults": now["faults"],
        "done": done,
        "next": work
        or (
            "Show it to the user, and write down what they say."
            if done
            else "Read 'readers_tell' next to 'meant'. Then run this once more with --story fits or --story misses."
        ),
        **(
            {"and": "If one version tells more of what you meant, run this again with --closer new or --closer old."}
            if old and closer is None
            else {}
        ),
    }


def _next_step(plan: dict[str, Any], seen: dict[str, Any], readers: int) -> dict[str, Any] | None:
    """One part, by what costs the piece most: the wrong first look, then the missed second, then a shared fault."""
    role = {part["name"]: part["role"] for part in plan["parts"]}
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
            "because": f"{seen['first'][thief]} of {readers} look first at {thief}.",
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
    return None
