"""The shot list: what each picture sees, checked before it is paid for, and what came back too often after it."""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from .common import _load_json_file

VIEWER, IN_FRAME = "viewer", "in_frame"

# What a picture model fills in by habit when nobody decides it. The questions are the documentation.
QUESTIONS: dict[str, str] = {
    "happens": "What is happening, small enough for a normal day?",
    "who_feels": f"Who has the feeling: '{VIEWER}', whose eyes we borrow, or '{IN_FRAME}', somebody we watch?",
    "looker": "Who is looking, and from where? Cast them too: age, skin, clothes.",
    "sees_first": "Where do their eyes stop?",
    "finds_late": "What do they, or we, find second?",
    "difference": "How small is the difference that matters? Put it in plain words or numbers.",
    "people": "Who else is there, and what are they busy with? Say 'nobody' if that is so.",
    "place": "Where is it? Name the city and the room, a place this person is in every week.",
    "camera": "How far away, how high, from which side?",
    "light": "Which light does this place really have at that hour, and which colors?",
    "prompt": "The words for the model. Never name the subject in them.",
}
# Two different subjects that share one of these come back as one picture.
MUST_DIFFER = ("looker", "place", "camera", "light")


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
    return {"ok": True, "plan": str(target), "questions": QUESTIONS, **_taste()}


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
    for field in MUST_DIFFER:
        first: dict[str, dict[str, Any]] = {}
        for row in rows:
            value = _words(row.get(field))
            other = first.setdefault(value, row) if value else row
            if _words(other.get("subject")) != _words(row.get("subject")):
                add(row, field, f"It is the same as in '{other['name']}'.")
    return {"ok": not problems, "shots": [str(row["name"]) for row in rows], "problems": problems, **_taste()}


def shot_prompt(spec: str) -> str:
    """The prompt of one row, given as ``shots.json#name``, once the whole list has passed."""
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
    return str(row["prompt"]).strip()


def find_repeats(path: str | Path, allow: Sequence[str] = ()) -> dict[str, Any]:
    """Count what a reader saw in each picture. What returns in more than a third of them has become a habit."""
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
    for picture, tags in seen.items():
        for tag in dict.fromkeys(_words(tag) for tag in tags):
            if tag:
                where.setdefault(tag, []).append(picture)
    limit = max(3, len(seen) // 3 + 1)
    often = sorted((item for item in where.items() if len(item[1]) >= limit), key=lambda item: -len(item[1]))
    allowed = {_words(tag) for tag in allow}
    return {
        "ok": all(tag in allowed for tag, _ in often),
        "pictures": len(seen),
        "habit_from": limit,
        "repeats": [{"seen": tag, "in": found} for tag, found in often if tag not in allowed],
        "on_purpose": [{"seen": tag, "in": found} for tag, found in often if tag in allowed],
        "next": "For each repeat, change it in all but one or two pictures, or pass --allow if it is the idea.",
    }
