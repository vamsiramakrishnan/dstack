"""Ways to say something, in any medium, and what this person chose before.

A look is chosen last. First comes what the viewer should go through: of many things only one is left, or two things
are nearly the same. A long exposure, a gray chart with one red line and a film whose sound drops out all say the
first of these. So the ways are listed by what they do, and the medium comes second.

The order learns from choices, not from adjectives. ``keep_way`` writes down what won, against what, and why.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, NamedTuple

from .kit import KIT

EFFECTS: dict[str, str] = {
    "one-left": "Of many things, only one is left",
    "almost-same": "Two things are nearly the same, and the small difference is what counts",
    "missing": "Something that should be there is not",
    "changed": "It is not what it was a moment ago",
    "too-much": "It is more than anyone can take in",
    "found-late": "What matters is seen second",
}


class How(NamedTuple):
    medium: str
    does: tuple[str, ...]
    how: str
    tool: str = ""
    block: str = ""  # working code in exemplars/blocks that a maker can start from


_IN_PICTURES: dict[str, tuple[str, ...]] = {
    "plain": ("almost-same", "found-late"),
    "across-the-street": ("one-left", "found-late"),
    "world-rushes-by": ("one-left", "too-much"),
    "swing-along": ("one-left", "changed"),
    "from-the-ground": ("too-much",),
    "straight-down": ("missing", "too-much", "found-late"),
    "two-places-in-one": ("almost-same", "found-late"),
    "against-the-light": ("missing",),
    "near-and-far": ("almost-same",),
    "one-detail": ("one-left",),
    "caught-by-flash": ("one-left",),
    "one-small-light": ("one-left", "missing"),
    "tiny-in-it": ("too-much", "found-late"),
    "twice-on-one-film": ("changed", "almost-same"),
    "frames-in-a-row": ("changed",),
    "cut-out": ("missing",),
    "finished-and-sketched": ("one-left", "almost-same"),
    "two-inks": ("one-left",),
}

WAYS: dict[str, How] = {
    **{
        name: How("picture", does, KIT[name].say or KIT[name].good_for, KIT[name].tool)
        for name, does in _IN_PICTURES.items()
    },
    # A page, a product screen, a slide
    "one-in-ink": How(
        "page",
        ("one-left",),
        "Set the one line that matters in full ink and at a larger size. Everything that is in order stays small and gray",
    ),
    "fold-the-rest": How(
        "page",
        ("one-left", "too-much"),
        "Fold all that is fine into one line with its number, such as '41 lines match', and leave the exception open",
    ),
    "side-by-side": How(
        "page",
        ("almost-same", "changed"),
        "Put both values on one baseline in the same type, and color only the characters that differ",
    ),
    "was-and-is": How(
        "page",
        ("changed", "almost-same"),
        "Keep the old value, struck through, next to the new one, and let it change in its place",
    ),
    "hold-the-place": How(
        "page",
        ("missing",),
        "Leave the empty place at its full size, and say in it what belongs there and who can bring it",
    ),
    "ask-at-the-gap": How(
        "page",
        ("missing", "one-left"),
        "Put the field exactly where the gap is. Nothing else on the page asks for anything",
    ),
    "one-by-one": How(
        "page",
        ("too-much",),
        "Show every single item at its true number, and let the scrolling take as long as it takes",
    ),
    "answer-then-proof": How(
        "page", ("one-left", "found-late"), "Give the answer in one line. The evidence opens under it for who wants it"
    ),
    "guess-first": How(
        "page",
        ("found-late", "changed", "almost-same"),
        "Let the reader set a value first. Then put the real one beside theirs",
    ),
    "break-the-row": How(
        "page", ("found-late", "missing"), "Set strictly equal blocks in a strict grid, and let a single one break it"
    ),
    "step-back": How(
        "page",
        ("too-much", "found-late", "changed"),
        "Start with one item at full size, and step back until it is one dot among all the others",
    ),
    "one-part-builds-all": How(
        "page",
        ("too-much", "changed"),
        "Take one small thing out of the story, and build every picture, figure and large word from it, all the way down. "
        "An amount is that many of them, so that it can be counted, and what changes is where they stand. Count only what "
        "the request says",
        block="one-part-builds-all.js",
    ),
    # A chart
    "gray-but-one": How(
        "chart", ("one-left",), "Draw all series in the same light gray and one in color, with its name at its end"
    ),
    "twins": How("chart", ("almost-same", "changed"), "Put two small charts with the same scale side by side"),
    "draw-the-difference": How(
        "chart",
        ("almost-same", "one-left"),
        "Draw the difference between the two, from a line at zero, not both of them",
    ),
    "leave-the-gap": How(
        "chart", ("missing",), "Break the line where there is no data, and write how long that lasts. Never bridge it"
    ),
    "expected-shape": How(
        "chart", ("missing", "almost-same"), "Draw what was expected as an empty outline, and what came inside it"
    ),
    "then-to-now": How(
        "chart", ("changed",), "One dot for then, one for now and a line between them, sorted by how far they moved"
    ),
    "one-mark-each": How("chart", ("too-much",), "Draw one mark for every case, and no bar that sums them up"),
    "off-the-scale": How(
        "chart", ("too-much", "one-left"), "Let the value run out of the frame at its true scale. Do not cut the axis"
    ),
    "second-reading": How(
        "chart", ("found-late",), "The large shape comes first. One quiet note points at the exception inside it"
    ),
    "draw-it-first": How(
        "chart",
        ("found-late", "changed"),
        "The reader draws the line that they expect. Then the real one appears over it",
    ),
    "strip-of-days": How(
        "chart",
        ("found-late", "missing", "too-much"),
        "One thin strip for each day. The break in the pattern shows itself",
    ),
    # A film: picture, sound and time
    "sound-drops-out": How(
        "film", ("one-left",), "Every sound goes at once, except the one that they are listening to", "audio-flex"
    ),
    "still-in-the-stream": How(
        "film", ("one-left", "too-much"), "One person holds still while everybody else runs past them", "expose"
    ),
    "same-shot-twice": How(
        "film",
        ("almost-same", "changed", "missing"),
        "Return to exactly the same frame later. One thing in it is different",
        "omni",
    ),
    "cut-on-the-shape": How(
        "film",
        ("almost-same", "changed"),
        "Cut from one thing to its double in another life, at the same place in the frame",
    ),
    "both-at-once": How(
        "film",
        ("almost-same", "changed"),
        "Split the frame. Both sides run in step until one of them does not",
        "motion-pair",
    ),
    "pull-the-focus": How(
        "film", ("found-late", "one-left"), "Move the focus slowly from the one to the other, without a cut", "expose"
    ),
    "stay-too-long": How(
        "film", ("missing", "found-late"), "Stay on the empty place for some seconds after they have left it"
    ),
    "hear-it-first": How(
        "film",
        ("found-late", "changed"),
        "We hear it over the old picture before the cut shows what it is",
        "edit-audit",
    ),
    "keep-the-answer-back": How("film", ("missing",), "Show only the face that reacts, and cut what it reacts to"),
    "pile-up": How(
        "film", ("too-much",), "Every layer comes on top of the last one without a rest. Then cut to silence"
    ),
    "in-real-time": How("film", ("too-much",), "One take, uncut, for as long as it really takes"),
    # A scene in 3D, or a story that the viewer handles
    "light-only-one": How(
        "scene", ("one-left",), "One small lamp, close to the one thing. The rest is only outlines", "solve"
    ),
    "clay-but-one": How(
        "scene", ("one-left", "almost-same"), "Everything is bare clay. One thing has its real material"
    ),
    "fog-the-rest": How(
        "scene", ("one-left", "found-late"), "Haze takes away everything that is further than one step"
    ),
    "true-to-size": How(
        "scene", ("too-much", "almost-same"), "Put it beside a person, both at their real size", "solve"
    ),
    "one-place-to-stand": How(
        "scene",
        ("found-late", "almost-same"),
        "The parts line up from one single viewpoint, and the viewer has to find it",
        "solve",
    ),
    "empty-stand": How(
        "scene", ("missing",), "The dust, the light and the marks on the ground still show where it stood"
    ),
    "take-one-away": How(
        "scene", ("missing", "changed"), "The viewer takes out one part, and everything that rested on it moves"
    ),
    "shadow-tells": How(
        "scene", ("missing", "found-late"), "The shadow shows something that is not on the object", "solve"
    ),
    "one-handle": How("scene", ("changed", "too-much"), "The viewer moves one quantity, and everything follows it"),
    "two-ages": How("scene", ("changed", "almost-same"), "The same thing twice, years apart, in the same light"),
    "from-inside": How(
        "scene", ("too-much", "found-late"), "Start inside one detail, and step out until we see what it was"
    ),
}

# Slides and stories are made of the others.
MEDIA: dict[str, tuple[str, ...]] = {
    "picture": ("picture",),
    "page": ("page",),
    "chart": ("chart",),
    "film": ("film",),
    "scene": ("scene",),
    "slides": ("page", "chart"),
    "story": ("page", "scene", "film"),
}
BLOCKS = Path(__file__).resolve().parents[2] / "exemplars" / "blocks"


def some_ways(medium: str, brief: str, how_many: int = 4) -> list[str]:
    """A few ways for this kind of piece, others for each request, so that none of them becomes a habit."""
    fitting = MEDIA.get("page" if medium == "screen" else medium, ())
    names = [name for name, way in WAYS.items() if way.medium in fitting]
    names.sort(key=lambda name: hashlib.sha256(f"{brief}|{name}".encode()).hexdigest())
    if medium != "page":
        return names[:how_many]
    timed = [name for name, way in WAYS.items() if way.medium in ("film", "scene")]  # time passes on a page too
    timed.sort(key=lambda name: hashlib.sha256(f"{brief}|{name}".encode()).hexdigest())
    return names[:how_many] + timed[:2]


def _record(path: str | Path) -> list[dict[str, Any]]:
    source = Path(path)
    if not source.is_file():
        return []
    rows = []
    for number, line in enumerate(source.read_text(encoding="utf-8").splitlines(), start=1):
        if line.strip():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as error:
                raise ValueError(f"{source}, line {number} is not JSON: {error.msg}") from error
    return rows


def suggest_ways(path: str | Path, does: str, medium: str, brief: str) -> dict[str, Any]:
    """Two ways that suit this person, and one that they have hardly seen."""
    if not brief.strip():
        raise ValueError("--brief is empty. Say in one line what this piece is about.")
    record = _record(path)
    chosen = [row for row in record if row.get("by", "user") == "user"]
    latest = [row["way"] for row in record[-3:]]

    def tried(name: str) -> tuple[int, int]:
        return sum(row["way"] == name for row in chosen), sum(name in row.get("over", ()) for row in chosen)

    def liking(name: str) -> float:
        won, lost = tried(name)
        # The same way three times in a row is a habit, also when it is a good one.
        return (won + 1) / (won + lost + 2) - 0.25 * max(0, latest.count(name) - 1)

    def lot(name: str) -> str:  # without a record, two briefs do not get the same answer
        return hashlib.sha256(f"{brief}|{name}".encode()).hexdigest()

    names = [name for name, way in WAYS.items() if way.medium in MEDIA[medium] and does in way.does]
    names.sort(key=lambda name: (-liking(name), lot(name)))
    rest = sorted(names[2:], key=lambda name: (sum(tried(name)), lot(name)))

    def show(name: str, role: str) -> dict[str, Any]:
        won, lost = tried(name)
        said = [row["why"] for row in chosen if row["way"] == name or name in row.get("over", ())]
        return {
            "way": name,
            "role": role,
            "how": WAYS[name].how,
            **({"tool": WAYS[name].tool} if WAYS[name].tool else {}),
            **({"code": str(BLOCKS / WAYS[name].block)} if WAYS[name].block else {}),
            "because": f"Kept {won} of {won + lost} times." if won + lost else "This person has not seen it yet.",
            **({"they_said": said[-2:]} if said else {}),
        }

    return {
        "ok": True,
        "does": f"{does}: {EFFECTS[does]}",
        "ways": [*(show(name, "likely") for name in names[:2]), *(show(name, "wild card") for name in rest[:1])],
        "choices_so_far": len(chosen),
        "next": "Build the first one, and let critics see it: 'loop start piece.json --medium "
        f"{medium}', then 'loop ask'. Build the wild card as its rival, and ask again with --changed all.",
    }


def keep_way(
    path: str | Path, way: str, over: Sequence[str], why: str, *, by: str = "user", brief: str = ""
) -> dict[str, Any]:
    """Write down one choice. Only what the user chose counts as their taste."""
    for name in (way, *over):
        if name not in WAYS:
            raise ValueError(f"There is no way called '{name}'. 'ways suggest' shows the names.")
    if not over or way in over:
        raise ValueError("--over names the ways that lost. A choice needs something that was not chosen.")
    if not why.strip():
        raise ValueError("--why is empty. Write the reason in the words of the person who chose.")
    row = {"way": way, "over": list(over), "why": why.strip(), "by": by, "brief": brief.strip()}
    row["on"] = datetime.now(UTC).date().isoformat()
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8") as out:
        out.write(json.dumps(row, ensure_ascii=False) + "\n")
    note = "It changes what 'ways suggest' offers." if by == "user" else "It is kept as a note, and not as their taste."
    return {"ok": True, "path": str(target), "kept": row, "note": note}
