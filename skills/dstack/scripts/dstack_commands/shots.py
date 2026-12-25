"""The shot list: what each picture sees, checked before it is paid for, and what came back too often after it."""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from .common import _load_json_file
from .kit import KIT, kit

VIEWER, IN_FRAME = "viewer", "in_frame"

# What a picture model fills in by habit when nobody decides it. The questions are the documentation.
QUESTIONS: dict[str, str] = {
    "happens": "What is happening, small enough for a normal day?",
    "who_feels": f"Who has the feeling: '{VIEWER}', whose eyes we borrow, or '{IN_FRAME}', somebody we watch?",
    "looker": "Who is looking, and from where? Cast them too: age, skin, clothes.",
    "feeling_does": "What does the feeling do to what they see: what is left, what fades, what do they notice about "
    "themselves?",
    "story": "What happened a moment ago, and which small thing do they do now because of it?",
    "sees_first": "Where do their eyes stop?",
    "finds_late": "What do they, or we, find second?",
    "difference": "How small is the difference that matters? Put it in plain words or numbers.",
    "people": "Who else is there, and what are they busy with? Say 'nobody' if that is so.",
    "place": "Where is it? Name the city and the room, a place this person is in every week.",
    "camera": "Where do we stand: how far, how high, and what is right in front of us?",
    "way": "How is it made? A name from the kit, or 'own: ' and what that does to the picture.",
    "why_this_way": "What does that say that a plain view at eye level would not? For 'plain': why is that enough?",
    "light": "Which light does this place really have at that hour, and which colors?",
    "prompt": "What is there and what happens. Never name the subject. 'way' adds its own words.",
}
# Two different subjects that share one of these come back as one picture.
MUST_DIFFER = ("looker", "place", "camera", "light")
OWN_WAY = "own:"
# A model has no lens and no shutter. These words cost room in the prompt and change next to nothing.
_SETTINGS = re.compile(r"\bf/\d[\d.]*|\b1/\d+ ?s(?:ec\w*)?\b|\bISO ?\d+|\b\d{2,3} ?mm\b", re.I)


def taste_lines(folder: str | Path = ".") -> tuple[Path | None, list[str]]:
    """What this person kept and rejected, in their own words: the project's file, or else the one in their home."""
    for path in (Path(folder) / "TASTE.md", Path.home() / ".dstack" / "TASTE.md"):
        if path.is_file():
            return path, read_taste(path)
    return None, []


def read_taste(path: Path) -> list[str]:
    lines = (line.strip().lstrip("-* ").strip() for line in path.read_text(encoding="utf-8").splitlines())
    return [line for line in lines if line and not line.startswith("#")]


def _words(value: Any) -> str:
    return " ".join(re.findall(r"\w+", str(value or "").lower()))


def start_shots(path: str | Path, subjects: Sequence[str]) -> dict[str, Any]:
    """Write an empty shot list. An existing one is somebody's work, so it is never replaced."""
    target = Path(path)
    if target.exists():
        raise ValueError(f"{target} exists already. Add rows to it, or choose another name.")
    if not subjects:
        raise ValueError("--subjects needs at least one name.")
    target.parent.mkdir(parents=True, exist_ok=True)
    rows = [{"name": subject, "subject": subject, **dict.fromkeys(QUESTIONS, "")} for subject in subjects]
    target.write_text(json.dumps({"shots": rows}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"ok": True, "plan": str(target), "questions": QUESTIONS, "kit": kit(), **_taste()}


def _taste() -> dict[str, Any]:
    path, lines = taste_lines()
    if path is None:
        return {
            "taste": None,
            "taste_note": "No TASTE.md yet. Say so, and write down what the user says of the result.",
        }
    return {"taste": lines, "taste_note": f"From {path}. A line here beats any reader, and any rule of dstack."}


def _load_shots(path: str | Path) -> list[dict[str, Any]]:
    data = _load_json_file(path)
    rows = data.get("shots") if isinstance(data, dict) else None
    if not isinstance(rows, list) or not rows or not all(isinstance(row, dict) for row in rows):
        raise ValueError(
            f'{path} needs a list of pictures: {{"shots": [{{"name": ...}}]}}. "shot-list start" writes one.'
        )
    names = [str(row.get("name") or "").strip() for row in rows]
    if "" in names or len(set(names)) < len(names):
        raise ValueError(f"Every picture in {path} needs a name of its own.")
    return rows


def check_shots(path: str | Path) -> dict[str, Any]:
    """Find what was left to the model's habit, before the pictures are paid for."""
    rows = _load_shots(path)
    problems: list[dict[str, str]] = []

    def add(row: dict[str, Any], field: str, fix: str) -> None:
        problems.append({"shot": str(row["name"]), "field": field, "fix": fix})

    for row in rows:
        subject = _words(row.get("subject"))
        if not subject:
            add(row, "subject", "What is the picture about? One word or a few.")
        for field, question in QUESTIONS.items():
            if not _words(row.get(field)):
                add(row, field, question)
        feels = str(row.get("who_feels") or "").strip()
        if feels and feels not in (VIEWER, IN_FRAME):
            add(row, "who_feels", f"Write '{VIEWER}' or '{IN_FRAME}'.")
        if feels == IN_FRAME and not _words(row.get("why_watch")):
            add(
                row,
                "why_watch",
                "We watch somebody have the feeling, which is the picture everyone expects. Show what they see "
                "instead, or say in why_watch what only watching can show.",
            )
        if subject and re.search(rf"\b{re.escape(subject)}\b", _words(row.get("prompt"))):
            add(row, "prompt", f"It names the subject, '{row['subject']}', which brings back the average picture.")
        way = str(row.get("way") or "").strip()
        if way and way not in KIT and not _words(way.removeprefix(OWN_WAY) if way.startswith(OWN_WAY) else ""):
            add(row, "way", f"Not in the kit. Write '{OWN_WAY} ' and what it does, or one of: {', '.join(KIT)}.")
        if settings := _SETTINGS.findall(f"{row.get('prompt') or ''} {way}"):
            field = "way" if _SETTINGS.search(way) else "prompt"
            add(row, field, f"The model has no camera to set to {settings[0]}. Say what that does to the picture.")
    for index, row in enumerate(rows):
        for other in rows[:index]:
            rivals = _words(other.get("subject")) == _words(row.get("subject"))
            if (
                rivals
                and not row.get("parent")
                and not other.get("parent")
                and row.get("way") == other.get("way") != ""
            ):
                add(
                    row,
                    "way",
                    f"'{other['name']}' is made the same way. Rivals differ in it. A child names its parent.",
                )
                break
    for field in MUST_DIFFER:
        first: dict[str, dict[str, Any]] = {}
        for row in rows:
            value = _words(row.get(field))
            other = first.setdefault(value, row) if value else row
            if _words(other.get("subject")) != _words(row.get("subject")):
                add(row, field, f"It is the same as in '{other['name']}'.")
    return {"ok": not problems, "shots": [str(row["name"]) for row in rows], "problems": problems, **_taste()}


def shot_prompt(spec: str) -> tuple[str, list[str]]:
    """Words and references of one row, given as ``shots.json#name``, once the whole list has passed."""
    path, _, name = spec.rpartition("#")
    if not path or not name:
        raise ValueError(f"--shot takes the file and the name of a picture, such as shots.json#kitchen, not '{spec}'.")
    result = check_shots(path)
    if name not in result["shots"]:
        raise ValueError(f"{path} has no picture called '{name}'. It has: {', '.join(result['shots'])}.")
    if not result["ok"]:
        first = result["problems"][0]
        raise ValueError(
            f"{path} is not ready: {len(result['problems'])} open. First: {first['shot']}, {first['field']}: "
            f"{first['fix']} 'shot-list check {path}' shows all of them."
        )
    row = next(row for row in _load_shots(path) if str(row["name"]).strip() == name)
    way = str(row["way"]).strip()
    words = KIT[way].say if way in KIT else way.removeprefix(OWN_WAY).strip()
    prompt = f"{str(row['prompt']).strip()} {words}".strip()
    if not (guide := str(row.get("guide") or "").strip()):
        return prompt, []
    drawn = Path(path).parent / guide
    if not drawn.is_file():
        raise ValueError(f"{name}: the guide {drawn} does not exist. 'solve <scene.json> --out-dir <folder>' draws it.")
    note = (
        "One image is a rough model of this scene in gray blocks. Take only the place of the camera and of each thing."
    )
    return f"{prompt} {note} Real people and real things stand where the blocks are.", [f"composition:{drawn}"]


# Words that only hold a note together, and what a reader writes when something is not there.
_JOINTS = frozenset(
    "a an the of at in on to with from for by off as is are her his their its one two seen looking body".split()
)
_ABSENT = frozenset(("none", "nothing", "not visible", "not shown", "n a", "no"))


def _tokens(note: str) -> list[str]:
    return re.findall(r"\w+(?:['’-]\w+)*", note.lower())


def _phrases(note: str) -> set[str]:
    """Every run of up to four words in a note such as ``angle: seated eye-level, straight-on``, without its label."""
    found = set()
    for part in re.split(r"[,;:/()]|\band\b", note.split(":", 1)[-1]):
        words = _tokens(part)
        if " ".join(words) in _ABSENT:
            continue
        for start in range(len(words)):
            for end in range(start + 1, min(start + 4, len(words)) + 1):
                if words[start] not in _JOINTS and words[end - 1] not in _JOINTS:
                    found.add(" ".join(words[start:end]))
    return found


def find_repeats(path: str | Path, allow: Sequence[str] = ()) -> dict[str, Any]:
    """Count what a reader saw in each picture. What returns in more than half of them has become a habit.

    A reader never writes the same note twice in the same words, so this counts phrases, not whole notes.
    """
    seen = _load_json_file(path)
    if not isinstance(seen, dict) or not all(
        isinstance(tags, list) and all(isinstance(tag, str) for tag in tags) for tags in seen.values()
    ):
        raise ValueError(
            f'{path} needs a list of short notes for each picture: {{"A": ["seen from behind", "window"]}}.'
        )
    if len(seen) < 3:
        raise ValueError(f"{path} has {len(seen)} pictures. A repeat needs at least 3 to be one.")
    where: dict[str, list[str]] = {}
    for picture, notes in seen.items():
        for phrase in sorted(set().union(*map(_phrases, notes))):
            where.setdefault(phrase, []).append(picture)
    limit = max(3, len(seen) // 2 + 1)
    often = sorted(((p, found) for p, found in where.items() if len(found) >= limit), key=lambda item: -len(item[1]))
    # "eye-level" says nothing more once "seated eye-level" was seen in the same pictures.
    often = [
        (phrase, found)
        for phrase, found in often
        if not any(phrase != longer and f" {phrase} " in f" {longer} " and found == same for longer, same in often)
    ]
    allowed = [" ".join(_tokens(tag)) for tag in allow]

    def on_purpose(phrase: str) -> bool:
        return any(tag and (f" {tag} " in f" {phrase} " or f" {phrase} " in f" {tag} ") for tag in allowed)

    return {
        "ok": all(on_purpose(tag) for tag, _ in often),
        "pictures": len(seen),
        "habit_from": limit,
        "repeats": [{"seen": tag, "in": found} for tag, found in often if not on_purpose(tag)],
        "on_purpose": [{"seen": tag, "in": found} for tag, found in often if on_purpose(tag)],
        "next": "For each repeat, change it in all but one or two pictures, or pass --allow if it is the idea.",
    }
