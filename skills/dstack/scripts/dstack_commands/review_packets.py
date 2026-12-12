"""Review packets: what one fresh reviewer is given, and what its reply must look like.

A packet is one folder. It holds a prompt and the few files one lens may open: the render, a
small copy of it, a copy with an 8 by 8 grid drawn on it, and for some lenses a short text
taken from the project spec. A reviewer is started with the path of the prompt and nothing
else, and replies with one JSON object.

This module builds packets, checks that a packet tells the reviewer nothing about the work's
history, and checks replies. It never starts a reviewer, keeps no state and grades nothing.
The parts, in the order a caller meets them:

- cells: ``parse_cells``, ``format_cells``, ``cells_count``, ``cells_centre``, ``regions_match``,
  ``box_to_cells``, ``cells_to_box``, ``cluster``
- images: ``make_thumb``, ``make_grid``
- ids: ``packet_id``, ``view_code``, ``spec_read_packet_id``, ``is_packet_id``
- the spec as a reviewer may see it: ``scene_ids``, ``scene_requirements``, ``required_words``,
  ``intent_keys``, ``intent_rules``, ``project_rules``, ``build_brief_md``, ``build_declared_md``,
  ``declared_overrides``
- packets: ``build_prompt``, ``build_packet``, ``lint_packet_path``, ``lint_packet``,
  ``packet_folder_problems``, ``check_packet_folder``, ``ignored_file``, ``remove_packet``
- replies: ``reply_shape``, ``reply_schema``, ``check_reply``, ``validate_reply``,
  ``first_too_wide``, ``normalise_text``

A **packet** below is always the dict ``build_packet`` returns. It is safe to store as JSON and
to pass back to the other functions later.
"""

from __future__ import annotations

import hashlib
import io
import json
import math
import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from .blind import blind_lint
from .common import _load_font
from .spec import eye_rule_texts, fill_tokens

# ---------------------------------------------------------------------------------------------
# Names shared with the modules built on this one
# ---------------------------------------------------------------------------------------------

GRID = 8
COLUMNS = "ABCDEFGH"
CELLS_PATTERN = r"^[A-H][1-8](:[A-H][1-8])?$"
_CELLS_RE = re.compile(r"([A-H])([1-8])(?::([A-H])([1-8]))?")

MAX_FIRST_CELLS = 16  # a "first thing seen" wider than this singles nothing out
SIZE_GUARD = 4  # with the size guard, the larger region covers at most this many times the smaller
THUMB_LONG_EDGE = 240
VIEW_CODE_ALPHABET = "ACDEFHJKLMNPRTUVWXY34679"
MAX_REPLY_BYTES = 16_384

LENS_DIR = Path(__file__).parent / "review_lenses"
IMAGE_LENSES: tuple[str, ...] = ("cold", "structure", "brief")
LENSES: tuple[str, ...] = (*IMAGE_LENSES, "spec-read")
# The five reviewers of one round, in instance order.
ROUND_PACKETS: tuple[tuple[str, str], ...] = (
    ("cold", "a"),
    ("cold", "b"),
    ("cold", "c"),
    ("structure", "a"),
    ("brief", "a"),
)
SPEC_READ_INSTANCES: tuple[str, ...] = ("a", "b")
SPEC_FILES: tuple[str, ...] = ("aesthetics.md", "design.md", "taste.md")
# Every file of a packet, by lens. The prompt names the others in this order.
LENS_FILES: dict[str, tuple[str, ...]] = {
    "cold": ("prompt.md", "thumb.png", "render.png", "grid.png"),
    "structure": ("prompt.md", "declared.md", "thumb.png", "render.png", "grid.png"),
    "brief": ("prompt.md", "brief.md", "render.png", "grid.png"),
    "spec-read": ("prompt.md", *SPEC_FILES),
}
# Files an operating system adds unasked, each with the bytes such a file starts with. A file of
# that name is left alone only when it is a plain file that starts with them.
IGNORED_FILES: dict[str, bytes] = {
    ".DS_Store": b"\x00\x00\x00\x01Bud1",
    "Thumbs.db": bytes.fromhex("d0cf11e0a1b11ae1"),
}
# The folder names dstack itself puts in a packet path. None may be a word the reviewer lint flags.
PACKET_PATH_WORDS: tuple[str, ...] = ("essay", "reviews", "packets", "spec-read")
PACKETS_DIR = ".packets"  # under <project>/.essay/reviews/; not a target name, which has no dot
MAX_PATH_WORDS = 3  # a folder name with more words than this reads as a sentence
MAX_NAME_PARTS = 6  # the same, when the words are joined by hyphens, underscores or dots
MAX_OVERRIDE_CHARS = 200  # a longer `override:` line of taste.md is cut in declared.md

INTENT_KEYS: tuple[str, ...] = ("first", "broken", "motif", "outside")
# The key of the brief reader's reply that answers each intent row.
INTENT_REPLY_KEYS: dict[str, str] = {
    "first": "first_element",
    "broken": "broken",
    "motif": "motif",
    "outside": "outside",
}
STAGE_RULE = "D10"

# Set words a question offers in place of an answer.
ABSENT = "absent"
NOT_VISIBLE = "not_visible"
WHOLE_IMAGE = "whole_image"  # the declared break is not at one place
NONE_FOUND = "none_found"
CANNOT_TELL = "cannot tell"
NOTHING = "nothing"
NO_JOB = "no job"
SPEC_SILENT = "spec does not say"

# Closed lists.
UNREADABLE_REASONS: tuple[str, ...] = ("too_small", "low_contrast", "cut_off", "garbled", "overlapped")
THING_JOBS: tuple[str, ...] = (
    "identifies_subject",
    "gives_information",
    "directs_eye",
    "separates_or_groups",
    "sets_place_or_mood",
    "none_visible",
)
EMPHASIS_DEVICES: tuple[str, ...] = (
    "size",
    "weight",
    "colour",
    "capitals",
    "underline",
    "outline",
    "box",
    "shadow",
    "glow",
)
EXTRA_KINDS: tuple[str, ...] = ("text", "object", "ornament")
EFFECTS: tuple[str, ...] = ("shadows", "glows", "gradients", "outlines", "rounded_boxes", "badges")
COLOUR_ROLES: tuple[str, ...] = ("ground", "ink", "accent")
_WORD_ALIASES: dict[str, str] = {"color": "colour"}

# Most characters in one string of a reply.
NAME_CHARS = 200
SENTENCE_CHARS = 400
TRANSCRIPT_CHARS = 2000

_PID_RE = re.compile(r"[0-9a-f]{12}")
_QUOTED_RE = re.compile(r'"([^"]*)"')
_WORD_RE = re.compile(r"[^\W\d_]{4,}")
_NAME_PART_RE = re.compile(r"[^\W\d_]+")
_SCENE_TOKEN_RE = re.compile(r"scene\.([^.]+)\.(.+)")


# ---------------------------------------------------------------------------------------------
# Cells
# ---------------------------------------------------------------------------------------------


def parse_cells(cells: str) -> tuple[int, int, int, int]:
    """Read ``C2`` or ``C2:E4`` as (first column, first row, last column, last row), counted from 0.

    ``C2`` gives ``(2, 1, 2, 1)`` and ``C2:E4`` gives ``(2, 1, 4, 3)``. Raises ValueError for
    anything else, including a rectangle whose second cell is left of or above its first.
    """
    match = _CELLS_RE.fullmatch(cells) if isinstance(cells, str) else None
    if match is None:
        raise ValueError(f"{_short(cells)} is not a cell such as C2 or a rectangle such as C2:E4")
    col0, row0 = COLUMNS.index(match[1]), int(match[2]) - 1
    col1, row1 = (COLUMNS.index(match[3]), int(match[4]) - 1) if match[3] else (col0, row0)
    if col1 < col0 or row1 < row0:
        raise ValueError(f"{cells} is reversed: write the top-left cell first, then the bottom-right cell")
    return col0, row0, col1, row1


def format_cells(col0: int, row0: int, col1: int, row1: int) -> str:
    """Write 0-based column and row numbers back as ``C2`` or ``C2:E4``. The reverse of ``parse_cells``."""
    for value in (col0, row0, col1, row1):
        if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value < GRID:
            raise ValueError(f"Columns and rows run from 0 to {GRID - 1}; got {_short(value)}")
    if col1 < col0 or row1 < row0:
        raise ValueError("The second cell must not be left of or above the first")
    first = f"{COLUMNS[col0]}{row0 + 1}"
    return first if (col0, row0) == (col1, row1) else f"{first}:{COLUMNS[col1]}{row1 + 1}"


def cells_count(cells: str) -> int:
    """How many cells a region covers. ``C2`` covers 1 and ``C2:E4`` covers 9."""
    col0, row0, col1, row1 = parse_cells(cells)
    return (col1 - col0 + 1) * (row1 - row0 + 1)


def cells_centre(cells: str) -> tuple[float, float]:
    """The centre of a region in grid units, as (x, y). ``C2:E4`` gives ``(3.5, 2.5)``."""
    col0, row0, col1, row1 = parse_cells(cells)
    return (col0 + col1 + 1) / 2, (row0 + row1 + 1) / 2


def regions_match(a: str, b: str, *, size_guard: bool = False) -> bool:
    """Whether two regions point at the same place: either contains the centre of the other.

    A centre on a region's edge counts as inside it. With ``size_guard`` the regions must also
    be of similar size: the larger covers at most four times as many cells as the smaller. Use
    the guard when grouping items and when matching a finding to an earlier one, so that one
    very large region does not match everything. Leave it off when scoring the first read,
    where a reader may point at one cell inside a large element.
    """
    region_a, region_b = parse_cells(a), parse_cells(b)
    if size_guard:
        small, large = sorted((cells_count(a), cells_count(b)))
        if large > SIZE_GUARD * small:
            return False
    return _contains(region_a, cells_centre(b)) or _contains(region_b, cells_centre(a))


def _contains(region: tuple[int, int, int, int], point: tuple[float, float]) -> bool:
    col0, row0, col1, row1 = region
    return col0 <= point[0] <= col1 + 1 and row0 <= point[1] <= row1 + 1


def box_to_cells(box: Sequence[float], width: int, height: int) -> str:
    """The smallest region that covers a pixel box ``[x0, y0, x1, y1]`` of a width by height image.

    The box is the kind ``pixel_diff`` returns as ``changed_box_2d``: x1 and y1 lie just past
    the last pixel. A box that reaches outside the image is cut to it. A pixel belongs to the
    cell whose grid lines, as ``make_grid`` draws them, enclose it, so this is the reverse of
    ``cells_to_box``.
    """
    if (
        isinstance(box, (str, bytes))
        or not isinstance(box, Sequence)
        or len(box) != 4
        or not all(_is_number(v) for v in box)
    ):
        raise ValueError(f"A pixel box is four numbers [x0, y0, x1, y1]; got {_short(box)}")
    _check_size(width, height)
    x0, y0, x1, y1 = box
    col0, col1 = _span(x0, x1, width)
    row0, row1 = _span(y0, y1, height)
    return format_cells(col0, row0, col1, row1)


def _span(low: float, high: float, size: int) -> tuple[int, int]:
    """The first and last column (or row) that the pixels from low up to, not including, high fall in."""
    first_pixel = min(max(math.floor(low), 0), size - 1)
    last_pixel = min(max(math.ceil(high) - 1, first_pixel), size - 1)
    return _cell_of(first_pixel, size), _cell_of(last_pixel, size)


def _cell_of(pixel: int, size: int) -> int:
    return max(index for index in range(GRID) if _grid_line(index, size) <= pixel)


def cells_to_box(cells: str, width: int, height: int) -> tuple[int, int, int, int]:
    """The pixel box ``(x0, y0, x1, y1)`` of a region in a width by height image, for cropping.

    x1 and y1 lie just past the last pixel, as ``Image.crop`` expects. The box is never empty.
    The grid lines of ``make_grid`` are drawn at the same pixel positions.
    """
    col0, row0, col1, row1 = parse_cells(cells)
    _check_size(width, height)
    x0, x1 = _pixels(col0, col1, width)
    y0, y1 = _pixels(row0, row1, height)
    return x0, y0, x1, y1


def _pixels(first: int, last: int, size: int) -> tuple[int, int]:
    low = min(_grid_line(first, size), size - 1)
    return low, min(size, max(_grid_line(last + 1, size), low + 1))


def _grid_line(index: int, size: int) -> int:
    return round(index * size / GRID)


def cluster(items: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Group located items from several readers that point at the same place.

    Each item is a mapping with ``reader`` (anything that names the reader, such as the packet
    id) and ``cells`` (a region); its other keys are kept. Pass the items reader by reader, in
    instance order. An item joins the first group whose first member it matches
    (``regions_match`` with the size guard); otherwise it starts a group.

    Returns one dict per group, in the order the groups started::

        {"cells": <cells of the first member>, "members": [<the items>],
         "readers": [<each reader once, in order>], "witnesses": <number of readers>}
    """
    if isinstance(items, (str, bytes, Mapping)) or not isinstance(items, Sequence):
        raise ValueError("cluster needs a list of items")
    groups: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, Mapping) or "reader" not in item or "cells" not in item:
            raise ValueError(f"Each item to cluster needs 'reader' and 'cells'; got {_short(item)}")
        parse_cells(item["cells"])
        group = next((g for g in groups if regions_match(g["cells"], item["cells"], size_guard=True)), None)
        if group is None:
            group = {"cells": item["cells"], "members": [], "readers": [], "witnesses": 0}
            groups.append(group)
        group["members"].append(dict(item))
        if item["reader"] not in group["readers"]:
            group["readers"].append(item["reader"])
            group["witnesses"] = len(group["readers"])
    return groups


# ---------------------------------------------------------------------------------------------
# Images
# ---------------------------------------------------------------------------------------------


def make_thumb(render: bytes) -> bytes:
    """A PNG copy of the render whose long edge is 240 px. A smaller render keeps its size."""
    image = _open_image(render)
    long_edge = max(image.size)
    if long_edge > THUMB_LONG_EDGE:
        scale = THUMB_LONG_EDGE / long_edge
        size = (max(1, round(image.width * scale)), max(1, round(image.height * scale)))
        image = image.resize(size, Image.Resampling.LANCZOS)
    return _png(image)


def make_grid(render: bytes, code: str) -> bytes:
    """A PNG copy of the render with the 8 by 8 grid, its labels and the view code drawn on it.

    With M = max(48, long edge / 40), the picture is (width + M) by (height + 2M): column
    letters A to H in the top margin, row numbers 1 to 8 in the left margin, and ``CODE: <code>``
    in the bottom margin. A reviewer copies the code into its reply, which shows that it could
    see the image.
    """
    image = _open_image(render)
    _check_view_code(code)
    width, height = image.size
    long_edge = max(width, height)
    margin = max(48, round(long_edge / 40))
    canvas = Image.new("RGB", (width + margin, height + 2 * margin), "white")
    canvas.paste(image, (margin, margin))
    draw = ImageDraw.Draw(canvas)

    outer = max(2, long_edge // 500)
    inner = max(1, outer // 2)
    xs = [margin + _grid_line(i, width) for i in range(GRID + 1)]
    ys = [margin + _grid_line(i, height) for i in range(GRID + 1)]
    for fill, line_width in (("white", outer), ("black", inner)):
        for x in xs:
            draw.line([(x, margin), (x, margin + height)], fill=fill, width=line_width)
        for y in ys:
            draw.line([(margin, y), (margin + width, y)], fill=fill, width=line_width)

    font_size = int(margin * 0.6)
    font = _load_font(font_size)
    for i in range(GRID):
        _centred(draw, ((xs[i] + xs[i + 1]) / 2, margin / 2), COLUMNS[i], font)
        _centred(draw, (margin / 2, (ys[i] + ys[i + 1]) / 2), str(i + 1), font)

    label = f"CODE: {code}"
    pad = margin // 4
    while font_size > 8 and draw.textlength(label, font=font) > canvas.width - 2 * pad:
        font_size -= 2  # a very narrow render: shrink the code until all of it fits
        font = _load_font(font_size)
    box = draw.textbbox((0, 0), label, font=font)
    draw.text((pad - box[0], margin + height + margin / 2 - (box[1] + box[3]) / 2), label, fill="black", font=font)
    return _png(canvas)


def _centred(draw: ImageDraw.ImageDraw, centre: tuple[float, float], text: str, font: Any) -> None:
    box = draw.textbbox((0, 0), text, font=font)
    draw.text((centre[0] - (box[0] + box[2]) / 2, centre[1] - (box[1] + box[3]) / 2), text, fill="black", font=font)


def _open_image(render: bytes) -> Image.Image:
    if not isinstance(render, (bytes, bytearray)) or not render:
        raise ValueError("The render must be given as the bytes of an image file.")
    try:
        with Image.open(io.BytesIO(render)) as source:
            return source.convert("RGB")
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError("The render is not an image that can be opened.") from exc


def _png(image: Image.Image) -> bytes:
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


# ---------------------------------------------------------------------------------------------
# Ids
# ---------------------------------------------------------------------------------------------


def packet_id(log_head: str, lens: str, instance: str) -> str:
    """The id of one packet of a round: 12 hex characters from the log head, the lens and the instance.

    ``log_head`` is the head of the loop's log before the round is recorded, so packing the
    same round again gives the same ids, and an id says nothing about the round or the lens.
    """
    return _digest(["packet", log_head, lens, instance]).hex()[:12]


def view_code(log_head: str, lens: str, instance: str) -> str:
    """The four characters drawn on a packet's ``grid.png``, from the same inputs as ``packet_id``."""
    digest = _digest(["view", log_head, lens, instance])
    return "".join(VIEW_CODE_ALPHABET[digest[i] % len(VIEW_CODE_ALPHABET)] for i in range(4))


def spec_read_packet_id(spec_hash: str, instance: str) -> str:
    """The id of one spec-read packet: 12 hex characters from the spec hash and the instance."""
    return _digest(["spec-read", spec_hash, instance]).hex()[:12]


def is_packet_id(name: str) -> bool:
    """Whether a name has the form of a packet id: 12 hex characters."""
    return isinstance(name, str) and _PID_RE.fullmatch(name) is not None


def _digest(parts: list[Any]) -> bytes:
    from dstack_revision import _encoded

    if not all(isinstance(part, str) and part for part in parts):
        raise ValueError("An id is made from non-empty strings")
    return hashlib.sha256(_encoded(parts)).digest()


# ---------------------------------------------------------------------------------------------
# The spec, as far as a reviewer may see it
# ---------------------------------------------------------------------------------------------


def scene_ids(spec: Mapping[str, Any]) -> list[str]:
    """The ids of the scene rows in design.md, in file order (``["S1"]`` for a drafted spec)."""
    _checked_spec(spec)
    ids: list[str] = []
    for token in spec["tokens"]:
        match = _SCENE_TOKEN_RE.fullmatch(token["name"])
        if match and match[1] not in ids:
            ids.append(match[1])
    return ids


def scene_requirements(spec: Mapping[str, Any], scene: str) -> dict[str, Any]:
    """What one scene row requires: its literal text, its text roles and its objects.

    In the scene's ``text`` cell a string in double quotes is literal: it is matched against
    what reviewers transcribe. Any other entry is a role (such as ``title``) that the brief
    reader only locates. Entries are split on ``;`` and ``,``; a quoted string may contain
    both. Text ids run t1, t2, ... (literals first), object ids o1, o2, ...

    Returns::

        {"scene": "S1", "direction": <the stage direction, or None>,
         "text": [{"id": "t1", "kind": "literal", "value": "TIDE LINE"},
                  {"id": "t2", "kind": "role", "value": "date"}],
         "objects": [{"id": "o1", "value": "wall"}],
         "literals": ["TIDE LINE"],
         "ids": ["t1", "t2", "o1"]}

    ``ids`` are the keys the brief reader's ``required`` answer must have. A cell that is still
    a placeholder counts as empty. Raises ValueError for a scene that design.md does not have.
    """
    values = _checked_spec(spec)
    known = scene_ids(spec)
    if scene not in known:
        raise ValueError(f"Scene {_short(scene)} is not in design.md. Scenes: {', '.join(known) or 'none'}.")
    text_cell = _straight_quotes(values.get(f"scene.{scene}.text", ""))
    literals = _unique(found.strip() for found in _QUOTED_RE.findall(text_cell))
    roles = _unique(_entries(_QUOTED_RE.sub(",", text_cell)))
    text = [{"id": f"t{i}", "kind": "literal", "value": value} for i, value in enumerate(literals, start=1)]
    text += [{"id": f"t{i}", "kind": "role", "value": value} for i, value in enumerate(roles, start=len(literals) + 1)]
    objects = [
        {"id": f"o{i}", "value": value}
        for i, value in enumerate(_unique(_entries(values.get(f"scene.{scene}.objects", ""))), start=1)
    ]
    return {
        "scene": scene,
        "direction": values.get(f"scene.{scene}.direction"),
        "text": text,
        "objects": objects,
        "literals": literals,
        "ids": [entry["id"] for entry in (*text, *objects)],
    }


def required_words(literals: Sequence[str]) -> list[str]:
    """The words of four or more letters in the literal required strings, lower case, each once.

    These are the words a packet path must not contain (``lint_packet_path``): a reviewer that
    reads ``/work/tide-line-poster/`` already knows what the title says.
    """
    if isinstance(literals, (str, bytes)) or not isinstance(literals, Sequence):
        raise ValueError("required_words needs a list of strings")
    return _unique(
        word
        for literal in literals
        if isinstance(literal, str)
        for word in _WORD_RE.findall(unicodedata.normalize("NFKC", literal).casefold())
    )


def intent_keys(spec: Mapping[str, Any]) -> list[str]:
    """Which of ``first``, ``broken``, ``motif`` and ``outside`` have a filled ``intent.*`` row."""
    values = _checked_spec(spec)
    return [key for key in INTENT_KEYS if f"intent.{key}" in values]


def intent_rules(spec: Mapping[str, Any]) -> dict[str, str]:
    """The eye rule that cites each intent row, as ``{"first": "T10", "broken": "T11", ...}``.

    A key is missing when no eye rule cites that row. These rules are not asked as yes or no
    questions: the brief reader locates what the row names.
    """
    _checked_spec(spec)
    found: dict[str, str] = {}
    for rule in spec["rules"]:
        for key in _cited_intents(rule):
            found.setdefault(key, rule["id"])
    return {key: found[key] for key in INTENT_KEYS if key in found}


def project_rules(spec: Mapping[str, Any], scene: str) -> dict[str, str]:
    """The eye rules the brief reader answers one by one, as id to text, in file order.

    These are the eye rules that cite no intent row, are not the stage rule (``D10``), and
    whose scope is empty or names the scene. Tokens a rule cites are followed by their values.
    """
    _checked_spec(spec)
    texts = eye_rule_texts(dict(spec))
    return {
        rule["id"]: texts[rule["id"]]
        for rule in spec["rules"]
        if rule["check"] == "eye"
        and rule["id"] != STAGE_RULE
        and not _cited_intents(rule)
        and (not rule.get("scope") or scene in rule["scope"])
    }


def build_brief_md(spec: Mapping[str, Any], scene: str) -> str:
    """The text of a brief packet's ``brief.md``: the request, one scene row, the intent rows, the rules.

    It holds nothing else from the spec: no reader, no thresholds, no observations. The ids it
    prints (t1, o1, A40 ...) are the ones ``scene_requirements`` and ``project_rules`` return.
    """
    values = _checked_spec(spec)
    needs = scene_requirements(spec, scene)

    def filled(text: str | None) -> str:
        return fill_tokens(dict(spec), text) if text else "(not given)"

    lines = ["# Brief", f"request: {filled(values.get('essay.brief'))}", ""]
    lines += [f"## Scene {scene}", f"direction: {filled(needs['direction'])}", "required text:"]
    for entry in needs["text"]:
        shown = f'"{entry["value"]}"' if entry["kind"] == "literal" else f"role: {entry['value']}"
        lines.append(f"- {entry['id']} {shown}")
    if not needs["text"]:
        lines.append("- none")
    lines.append("required objects:")
    lines += [f"- {entry['id']} {entry['value']}" for entry in needs["objects"]] or ["- none"]
    lines += ["", "## Intent"]
    lines += [f"- intent.{key}: {filled(values[f'intent.{key}'])}" for key in intent_keys(spec)] or ["- none"]
    lines += ["", "## Project rules"]
    lines += [f"- {rule}: {text}" for rule, text in project_rules(spec, scene).items()] or ["- none"]
    return "\n".join(lines) + "\n"


def build_declared_md(spec: Mapping[str, Any], project: str | Path) -> str:
    """The text of a structure packet's ``declared.md``: what the piece departs from on purpose.

    It holds the value of ``intent.broken`` and every line of ``<project>/taste.md`` that
    contains ``override:``, so the structure reader does not report a break the user asked for.
    """
    values = _checked_spec(spec)
    lines = ["# Declared", "", "This piece departs from the usual on purpose in these ways:", ""]
    lines.append(f"- intent.broken: {values['intent.broken']}" if "intent.broken" in values else "- none declared")
    lines += [f"- {line}" for line in declared_overrides(project)]
    return "\n".join(lines) + "\n"


def declared_overrides(project: str | Path) -> list[str]:
    """Every line of ``<project>/taste.md`` that contains ``override:``, as ``declared.md`` prints it.

    The list mark is dropped, and a line longer than 200 characters is cut there: an override
    names a rule and what replaces it, and needs no more. These lines reach the structure
    reader, so a spec change prints the ones that were added or removed.
    """
    taste = Path(project) / "taste.md"
    if not taste.is_file():
        return []
    found: list[str] = []
    for line in taste.read_text(encoding="utf-8", errors="replace").splitlines():
        if "override:" in line and line.strip():
            found.append(" ".join(line.strip().lstrip("-*").split())[:MAX_OVERRIDE_CHARS])
    return found


def _checked_spec(spec: Mapping[str, Any]) -> dict[str, str]:
    """Check the shape ``load_spec`` returns and give the filled token values by name."""
    if (
        not isinstance(spec, Mapping)
        or not isinstance(spec.get("tokens"), list)
        or not isinstance(spec.get("rules"), list)
    ):
        raise ValueError("Pass the project spec as load_spec returns it: an object with 'tokens' and 'rules'.")
    values: dict[str, str] = {}
    for token in spec["tokens"]:
        if (
            not isinstance(token, Mapping)
            or not isinstance(token.get("name"), str)
            or not isinstance(token.get("raw"), str)
            or "placeholder" not in token
        ):
            raise ValueError(f"A spec token needs 'name', 'raw' and 'placeholder'; got {_short(token)}")
        if not token["placeholder"]:
            values[token["name"]] = token["raw"]
    for rule in spec["rules"]:
        scope = rule.get("scope") if isinstance(rule, Mapping) else None
        if (
            not isinstance(rule, Mapping)
            or not all(isinstance(rule.get(key), str) for key in ("id", "text", "check"))
            or not (scope is None or (isinstance(scope, list) and all(isinstance(s, str) for s in scope)))
        ):
            raise ValueError(f"A spec rule needs 'id', 'text', 'check' and a list or no 'scope'; got {_short(rule)}")
    return values


def _cited_intents(rule: Mapping[str, Any]) -> list[str]:
    if rule["check"] != "eye":
        return []
    return [key for key in INTENT_KEYS if f"`intent.{key}`" in rule["text"]]


def _entries(cell: str) -> list[str]:
    return [entry.strip() for entry in re.split(r"[;,]", cell) if entry.strip()]


def _unique(values: Any) -> list[str]:
    seen: list[str] = []
    for value in values:
        if value and value not in seen:
            seen.append(value)
    return seen


def _straight_quotes(text: str) -> str:
    return text.replace("“", '"').replace("”", '"')


# ---------------------------------------------------------------------------------------------
# Packets
# ---------------------------------------------------------------------------------------------


def lens_text(name: str) -> str:
    """The text of one lens file: ``shared``, ``cold``, ``structure``, ``brief`` or ``spec-read``."""
    if name not in ("shared", *LENSES):
        raise ValueError(f"Unknown lens {_short(name)}; expected one of: {', '.join(LENSES)}")
    return (LENS_DIR / f"{name}.md").read_text(encoding="utf-8")


def build_prompt(
    lens: str,
    folder: str | Path,
    pid: str,
    *,
    rules: Sequence[str] = (),
    required_ids: Sequence[str] = (),
    intents: Sequence[str] = INTENT_KEYS,
) -> str:
    """The text of a packet's ``prompt.md``: the shared header and the lens file, filled in.

    ``{packet}`` and ``{files}`` are replaced. The folder path is not printed: the caller
    chooses that path, and a prompt holds no text the caller chose. ``folder`` is taken and
    left unused, so a prompt is the same wherever its packet is built. For the brief lens,
    ``rules``, ``required_ids`` and ``intents`` decide the reply shape, and the question for
    an intent row the spec does not have is left out. The spec-read lens has its own header,
    because its reader sees no image. No other text can enter a prompt.
    """
    _check_lens(lens)
    text = lens_text(lens) if lens == "spec-read" else lens_text("shared") + "\n" + lens_text(lens)
    lines: list[str] = []
    number = 0
    for line in text.splitlines():
        condition = re.match(r"\{if (\w+)\}", line)
        if condition:
            if condition[1] not in intents:
                continue
            line = line[condition.end() :]
        if line.startswith("{n}. "):
            number += 1
            line = f"{number}. {line[5:]}"
        lines.append(line)
    shape = reply_shape(lens, {"rules": rules, "required_ids": required_ids, "intent_keys": intents})
    fill = {
        "packet": pid,
        "files": ", ".join(name for name in LENS_FILES[lens] if name != "prompt.md"),
        "shape": "{" + ",\n ".join(f"{json.dumps(key)}: {json.dumps(value)}" for key, value in shape.items()) + "}",
    }
    return re.sub(r"\{(packet|files|shape)\}", lambda match: fill[match[1]], "\n".join(lines)) + "\n"


def build_packet(
    packet_root: str | Path,
    *,
    lens: str,
    instance: str,
    pid: str,
    view_code: str | None = None,
    render: bytes | None = None,
    spec: Mapping[str, Any] | None = None,
    scene: str | None = None,
    project: str | Path | None = None,
) -> dict[str, Any]:
    """Write one packet folder, ``<packet_root>/<pid>/``, and return its packet dict.

    What each lens needs besides ``lens``, ``instance`` and ``pid``:

    - ``cold``: ``view_code``, ``render``
    - ``structure``: ``view_code``, ``render``, ``spec``, ``project`` (for ``declared.md``)
    - ``brief``: ``view_code``, ``render``, ``spec``, ``scene`` (for ``brief.md``)
    - ``spec-read``: ``spec``, ``project`` (the three spec files are copied; no image, no code)

    ``render`` is the bytes of the sanitised PNG of the round; it is written unchanged as
    ``render.png``. ``pid`` and ``view_code`` come from ``packet_id`` and ``view_code`` (or
    ``spec_read_packet_id``). ``spec`` is what ``load_spec`` returns.

    Building the same packet twice writes the same bytes. Files of the packet that already
    exist are overwritten; a folder that holds anything else is refused with a ValueError that
    names the file, and nothing is written.

    Returns the packet dict (``dir`` is absolute; ``files`` maps every file to its sha256)::

        {"pid": "3f9a1c2b7d10", "lens": "brief", "instance": "a", "view_code": "K7WM",
         "dir": "/abs/packets/3f9a1c2b7d10",
         "rules": ["A10", "A40"],            # brief: the project rule ids to answer; else []
         "required_ids": ["t1", "o1"],       # brief: the ids printed in brief.md; else []
         "intent_keys": ["first", "broken"], # brief: the intent rows the spec has; else []
         "files": {"prompt.md": "<sha256>", "brief.md": "...", "render.png": "...", "grid.png": "..."}}

    A spec-read packet has ``view_code`` None and one more key, ``brief_words``: the first five
    words of ``essay.brief``, which its reader must copy.
    """
    _check_lens(lens)
    if not isinstance(instance, str) or not re.fullmatch(r"[a-z]", instance):
        raise ValueError(f"A packet instance is one letter such as 'a'; got {_short(instance)}")
    if not isinstance(pid, str) or not _PID_RE.fullmatch(pid):
        raise ValueError(f"A packet id is 12 hex characters; got {_short(pid)}")
    folder = Path(packet_root).resolve() / pid
    packet: dict[str, Any] = {
        "pid": pid,
        "lens": lens,
        "instance": instance,
        "view_code": None,
        "dir": str(folder),
        "rules": [],
        "required_ids": [],
        "intent_keys": [],
    }
    files: dict[str, bytes] = {}
    if lens == "spec-read":
        values = _checked_spec(_needed(spec, "spec", lens))
        packet["brief_words"] = " ".join(values.get("essay.brief", "").split()[:5])
        for name in SPEC_FILES:
            source = Path(_needed(project, "project", lens)) / name
            if not source.is_file():
                raise FileNotFoundError(f"Spec file not found: {source}")
            files[name] = source.read_bytes()
    else:
        packet["view_code"] = _check_view_code(view_code)
        if not isinstance(_needed(render, "render", lens), (bytes, bytearray)):
            raise ValueError("The render must be given as the bytes of an image file.")
        files["render.png"] = bytes(render)
        files["grid.png"] = make_grid(files["render.png"], packet["view_code"])
        if lens in ("cold", "structure"):
            files["thumb.png"] = make_thumb(files["render.png"])
        if lens == "structure":
            declared = build_declared_md(_needed(spec, "spec", lens), _needed(project, "project", lens))
            files["declared.md"] = declared.encode("utf-8")
        if lens == "brief":
            spec, scene = _needed(spec, "spec", lens), _needed(scene, "scene", lens)
            files["brief.md"] = build_brief_md(spec, scene).encode("utf-8")
            packet["rules"] = list(project_rules(spec, scene))
            packet["required_ids"] = scene_requirements(spec, scene)["ids"]
            packet["intent_keys"] = intent_keys(spec)
    prompt = build_prompt(
        lens, folder, pid, rules=packet["rules"], required_ids=packet["required_ids"], intents=packet["intent_keys"]
    )
    files["prompt.md"] = prompt.encode("utf-8")

    stray = _stray_entries(folder, files)
    if stray:
        raise ValueError(
            f"Packet folder {folder} holds a file that is not part of the packet: {stray[0]}. "
            "Remove it, or pass --packet-root to build the packets in another folder."
        )
    folder.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        path = folder / name
        if not (path.is_file() and path.read_bytes() == data):
            path.write_bytes(data)
    packet["files"] = {name: hashlib.sha256(files[name]).hexdigest() for name in LENS_FILES[lens]}
    return packet


def default_packet_root(project: str | Path, target: str) -> Path:
    """Where packets are built when the caller names no folder.

    ``<project>/.essay/reviews/.packets/<12 hex>/``, where the hex is a hash of the target
    name. The target name itself is left out of the path: the caller chooses it, and a
    reviewer reads the path of its prompt.
    """
    if not isinstance(target, str) or not target:
        raise ValueError("default_packet_root needs the target name")
    tag = hashlib.sha256(target.encode("utf-8")).hexdigest()[:12]
    return Path(project).resolve() / ".essay" / "reviews" / PACKETS_DIR / tag


def lint_packet_path(path: str | Path, required_words: Sequence[str] = ()) -> dict[str, Any]:
    """Check a packet folder path, or the packet root, for words a reviewer must not be given.

    A reviewer is handed the path of its prompt, so the path is part of what it reads. The path
    is made absolute first. Run this on the packet root before any state is written.

    - A word from ``required_words`` (see ``required_words``) or a model or vendor name in the
      path is a leak: ``ok`` is false and ``error`` holds a ``PACKET_LEAK`` message that names
      the word and says how to rerun. Raise it as a ValueError.
    - A folder name that holds a line break or another control character, more than three
      words, or more than six words joined by hyphens, underscores or dots, is a leak of kind
      ``free_text``: it can carry a sentence to the reviewer. A sentence spread over several
      short folder names is not caught.
    - A history word (``round``, ``loop``, ``fixed`` ...) in the path is only a warning: the
      user may have named a folder that way, and dstack's own folder names never contain one.

    Returns ``{"ok": bool, "path": str, "error": str | None,
    "leaks": [{"where": "path", "kind": "required_text" | "model_name" | "free_text",
    "term": str, "line": 0}], "warnings": [str]}``.
    """
    if isinstance(required_words, (str, bytes)) or not isinstance(required_words, Sequence):
        raise ValueError("required_words must be a list of words")
    resolved = str(Path(path).resolve())
    for part in Path(resolved).parts:
        if (
            any(unicodedata.category(char) == "Cc" for char in part)
            or len(part.split()) > MAX_PATH_WORDS
            or len(_NAME_PART_RE.findall(part)) > MAX_NAME_PARTS
        ):
            shown = " ".join(part.split())
            error = (
                f"PACKET_LEAK: the packet folder path has a folder name that reads as a sentence or holds a "
                f"line break: {_short(shown)}. A reviewer reads that path. Rerun with --packet-root <the "
                f"absolute path of a folder whose names have at most {MAX_PATH_WORDS} words each>."
            )
            leak = {"where": "path", "kind": "free_text", "term": shown, "line": 0}
            return {"ok": False, "path": resolved, "error": error, "leaks": [leak], "warnings": []}
    found = blind_lint(
        text=resolved, mode="reviewer", forbidden_terms=[w for w in required_words if isinstance(w, str)]
    )
    kinds = {"forbidden_term": "required_text", "model_name_leak": "model_name"}
    leaks: list[dict[str, Any]] = []
    warnings: list[str] = []
    for leak in found["leaks"]:
        for term in leak["matches"]:
            if leak["kind"] in kinds:
                entry = {"where": "path", "kind": kinds[leak["kind"]], "term": term, "line": 0}
                if entry not in leaks:
                    leaks.append(entry)
            else:
                warning = (
                    f'The packet folder path contains "{term}". A reviewer reads that path; '
                    "pass --packet-root if the word says something about this work."
                )
                if warning not in warnings:
                    warnings.append(warning)
    error = None
    if leaks:
        what = {"required_text": "a word from the required text", "model_name": "a name a reviewer must not be given"}
        error = (
            f'PACKET_LEAK: the packet folder path {resolved} contains "{leaks[0]["term"]}", '
            f"{what[leaks[0]['kind']]}. Rerun with --packet-root <a folder outside the project whose path "
            "does not contain that word>. Give its absolute path."
        )
    return {"ok": not leaks, "path": resolved, "error": error, "leaks": leaks, "warnings": warnings}


def lint_packet(packet: Mapping[str, Any], required_words: Sequence[str] = ()) -> dict[str, Any]:
    """Check a built packet: the text of its prompt, then its folder path.

    The prompt is checked with the full ``reviewer`` lint (model names and history words). The
    folder path inside the prompt is left out of that check, because ``lint_packet_path`` checks
    it with its own rule. A hit in the prompt means a lens file is at fault, not the caller.

    ``declared.md`` and ``brief.md`` hold text from the project spec, which the user approved.
    A model or vendor name or a history word there is not an error; each is listed once under
    ``text_warnings``, for the caller to print.

    Returns the same shape as ``lint_packet_path`` plus ``text_warnings``; a prompt leak has
    ``where`` "prompt", ``kind`` "model_name" or "history" and the line number. When ``ok`` is
    false, raise ``error`` as a ValueError after removing the packets.
    """
    fields = _checked_packet(packet)
    prompt_path = Path(fields["dir"]) / "prompt.md"
    if not prompt_path.is_file():
        raise ValueError(f"Packet file {prompt_path} is missing. Build the packet first.")
    prompt = prompt_path.read_text(encoding="utf-8", errors="replace").replace(fields["dir"], "FOLDER")
    result = lint_packet_path(fields["dir"], required_words)
    kinds = {"model_name_leak": "model_name", "history_leak": "history"}
    leaks = [
        {"where": "prompt", "kind": kinds.get(leak["kind"], leak["kind"]), "term": term, "line": leak["line"]}
        for leak in blind_lint(text=prompt, mode="reviewer")["leaks"]
        for term in leak["matches"]
    ]
    if leaks:
        result["error"] = (
            f'PACKET_LEAK: the reviewer prompt contains "{leaks[0]["term"]}" on line {leaks[0]["line"]}. '
            f"This is a fault in the dstack lens file for the {fields['lens']} lens; report it."
        )
    result["leaks"] = leaks + result["leaks"]
    result["ok"] = not result["leaks"]
    result["text_warnings"] = []
    for name in ("declared.md", "brief.md"):
        path = Path(fields["dir"]) / name
        if name not in fields["files"] or not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        terms = sorted({term for leak in blind_lint(text=text, mode="reviewer")["leaks"] for term in leak["matches"]})
        if terms:
            quoted = ", ".join(f'"{term}"' for term in terms)
            result["text_warnings"].append(
                f"{name}, which a reviewer reads, contains {quoted}. The text comes from the project spec. "
                "Check that it tells the reviewer nothing about earlier reviews or how the image was made."
            )
    return result


def packet_folder_problems(packet: Mapping[str, Any]) -> list[dict[str, str]]:
    """What is wrong with a packet folder, compared with the files and hashes the packet lists.

    Returns ``[]`` when the folder holds exactly those files with those hashes. A ``.DS_Store``
    or ``Thumbs.db`` that an operating system wrote is ignored (``ignored_file``). Otherwise one entry per problem:
    ``{"file": str, "problem": "extra" | "changed" | "missing", "message": str}``. Each message
    names the file and says what to do.
    """
    fields = _checked_packet(packet)
    folder = Path(fields["dir"])
    problems: list[dict[str, str]] = []
    state = "Run `review pack` with the same render to build it again."
    if not folder.is_dir():
        return [{"file": "", "problem": "missing", "message": f"Packet folder {folder} is missing. {state}"}]
    for name in _stray_entries(folder, fields["files"]):
        message = (
            f"Packet folder {folder} holds a file that is not part of the packet: {name}. "
            "Remove it and run `review merge` again."
        )
        problems.append({"file": name, "problem": "extra", "message": message})
    for name, digest in fields["files"].items():
        path = folder / name
        if not path.is_file():
            problems.append({"file": name, "problem": "missing", "message": f"Packet file {path} is missing. {state}"})
        elif hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            message = f"Packet file {path} changed after the packet was built. {state}"
            problems.append({"file": name, "problem": "changed", "message": message})
    return problems


def check_packet_folder(packet: Mapping[str, Any]) -> None:
    """Raise ValueError with the first message of ``packet_folder_problems``; return None when there is none."""
    problems = packet_folder_problems(packet)
    if problems:
        raise ValueError(problems[0]["message"])


def remove_packet(packet: Mapping[str, Any]) -> None:
    """Delete the files a packet lists, and its folder when that leaves it empty.

    Nothing else is deleted: a file that is not part of the packet stays, and so does its folder.
    """
    fields = _checked_packet(packet)
    folder = Path(fields["dir"])
    if not folder.is_dir():
        return
    for name in fields["files"]:
        if (folder / name).is_file():
            (folder / name).unlink()
    for name in IGNORED_FILES:
        if ignored_file(folder / name):
            (folder / name).unlink()
    if not any(folder.iterdir()):
        folder.rmdir()


def ignored_file(path: Path) -> bool:
    """Whether a path is a ``.DS_Store`` or ``Thumbs.db`` that an operating system wrote.

    It must be a plain file, not a folder or a link, and start with the bytes such a file
    starts with. A text file given one of these names is not ignored: it is an extra file.
    """
    magic = IGNORED_FILES.get(path.name)
    if magic is None or path.is_symlink() or not path.is_file():
        return False
    with path.open("rb") as handle:
        return handle.read(len(magic)) == magic


def _stray_entries(folder: Path, files: Mapping[str, Any]) -> list[str]:
    if not folder.is_dir():
        return []
    return sorted(e.name for e in folder.iterdir() if e.name not in files and not ignored_file(e))


def _checked_packet(packet: Mapping[str, Any]) -> dict[str, Any]:
    """Check the shape of a packet dict that may have been read back from a file."""
    if not isinstance(packet, Mapping):
        raise ValueError(f"A packet is an object as build_packet returns it; got {_short(packet)}")
    lens = packet.get("lens")
    _check_lens(lens)
    pid, folder, files = packet.get("pid"), packet.get("dir"), packet.get("files")
    if not isinstance(pid, str) or not _PID_RE.fullmatch(pid):
        raise ValueError(f"The packet has no valid 'pid'; got {_short(pid)}")
    if not isinstance(folder, str) or not folder:
        raise ValueError(f"Packet {pid} has no 'dir'")
    if not isinstance(files, Mapping) or not all(isinstance(k, str) and isinstance(v, str) for k, v in files.items()):
        raise ValueError(f"Packet {pid} has no 'files' object of file name to sha256")
    if set(files) != set(LENS_FILES[lens]):
        raise ValueError(f"Packet {pid} must list exactly these files: {', '.join(LENS_FILES[lens])}")
    code = packet.get("view_code")
    if lens != "spec-read":
        _check_view_code(code)
    elif not isinstance(packet.get("brief_words"), str):
        raise ValueError(f"Packet {pid} has no 'brief_words'")
    return {
        "pid": pid,
        "lens": lens,
        "dir": folder,
        "files": dict(files),
        "view_code": code,
        **_reply_ids(packet, lens),
    }


def _reply_ids(packet: Mapping[str, Any], lens: str) -> dict[str, Any]:
    """The parts of a packet that decide the shape of its reply."""
    out: dict[str, Any] = {"rules": [], "required_ids": [], "intent_keys": [], "brief_words": ""}
    if not isinstance(packet, Mapping):
        raise ValueError(f"A packet is an object as build_packet returns it; got {_short(packet)}")
    if lens == "brief":
        for key in ("rules", "required_ids", "intent_keys"):
            value = packet.get(key)
            if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
                raise ValueError(f"A brief packet needs '{key}' as a list of strings")
            if not all(isinstance(entry, str) and entry for entry in value) or len(set(value)) != len(value):
                raise ValueError(f"A brief packet needs '{key}' as a list of different strings")
            out[key] = list(value)
        if not set(out["intent_keys"]) <= set(INTENT_KEYS):
            raise ValueError(f"'intent_keys' may only hold: {', '.join(INTENT_KEYS)}")
    if lens == "spec-read" and isinstance(packet.get("brief_words"), str):
        out["brief_words"] = packet["brief_words"]
    return out


def _check_lens(lens: Any) -> None:
    if lens not in LENSES:
        raise ValueError(f"Unknown lens {_short(lens)}; expected one of: {', '.join(LENSES)}")


def _check_view_code(code: Any) -> str:
    if not isinstance(code, str) or len(code) != 4 or any(c not in VIEW_CODE_ALPHABET for c in code):
        raise ValueError(f"A view code is four characters from {VIEW_CODE_ALPHABET}; got {_short(code)}")
    return code


def _needed(value: Any, name: str, lens: str) -> Any:
    if value is None:
        raise ValueError(f"A {lens} packet needs '{name}'")
    return value


# ---------------------------------------------------------------------------------------------
# Replies
# ---------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class _Node:
    """One part of a reply shape: what kind of value it is and what bounds it."""

    kind: str  # text, cells, word, count, rank, list, object or map
    cap: int = NAME_CHARS  # text: the most characters
    words: tuple[str, ...] = ()  # text, cells, count: set words allowed; word: the closed list
    item: _Node | None = None  # list and map: the shape of each entry
    limit: int | None = None  # list: the most entries that are read
    fields: tuple[tuple[str, _Node], ...] = ()  # object: its keys
    ids: tuple[str, ...] = ()  # map: its exact keys
    lenient: tuple[str, ...] = ()  # object: keys that may be left out when 'cells' is a set word
    example: Any = None  # what the printed reply shape shows, when not the plain default


class _Invalid(Exception):
    """A reply fails a check. The message is the one-line reason recorded for the reviewer."""


def _text(cap: int = NAME_CHARS, *words: str) -> _Node:
    return _Node("text", cap=cap, words=words)


def _cells(*words: str, example: Any = None) -> _Node:
    return _Node("cells", words=words, example=example)


def _word(*words: str, example: Any = None) -> _Node:
    return _Node("word", words=words, example=example)


def _list(item: _Node, limit: int | None = None, example: Any = None) -> _Node:
    return _Node("list", item=item, limit=limit, example=example)


def _object(lenient: tuple[str, ...] = (), **fields: _Node) -> _Node:
    return _Node("object", fields=tuple(fields.items()), lenient=lenient)


_COUNT = _Node("count")
_NAMED = _object(name=_text(), cells=_cells())


def _reply_fields(lens: str, ids: Mapping[str, Any]) -> dict[str, _Node]:
    """The lens-specific keys of a reply, in the order the prompt prints them."""
    if lens == "cold":
        return {
            "gist": _text(SENTENCE_CHARS, CANNOT_TELL),
            "first": _NAMED,
            "thumb_text": _list(_text(TRANSCRIPT_CHARS)),
            "order": _list(_NAMED, limit=4),
            "audience": _text(NAME_CHARS, CANNOT_TELL),
            "action": _text(NAME_CHARS, NOTHING, CANNOT_TELL),
            "text": _list(_object(string=_text(TRANSCRIPT_CHARS), cells=_cells())),
            "unreadable": _list(_object(cells=_cells(), reason=_word(*UNREADABLE_REASONS))),
            "things": _list(_object(name=_text(), cells=_cells(), job=_word(*THING_JOBS)), limit=12),
            "unknown": _list(_object(cells=_cells(), looks_like=_text())),
        }
    if lens == "structure":
        return {
            "thumb_first": _NAMED,
            "ranks": _list(_object(rank=_Node("rank"), name=_text(), cells=_cells()), limit=3),
            "ties": _list(_NAMED),
            "touches": _list(
                _object(a=_text(), b=_text(), cells=_cells(), both_text=_word("yes", "no", example="yes")), limit=8
            ),
            "type": _object(
                faces=_COUNT,
                weights=_COUNT,
                sizes=_list(_object(sample=_text(), cells=_cells()), limit=8),
                longest_line_chars=_COUNT,
                longest_line_start=_text(),
            ),
            "emphasis": _list(
                _object(name=_text(), cells=_cells(), devices=_list(_word(*EMPHASIS_DEVICES), example=[]))
            ),
            "effects": _object(**dict.fromkeys(EFFECTS, _COUNT)),
        }
    if lens == "brief":
        intent = {
            "first": _object(cells=_cells(ABSENT)),
            "broken": _object(
                declared=_cells(NOT_VISIBLE, WHOLE_IMAGE),
                others=_list(_object(what=_text(SENTENCE_CHARS), cells=_cells())),
            ),
            "motif": _list(_object(cells=_cells(), job=_text(SENTENCE_CHARS, NO_JOB))),
            "outside": _object(("what",), cells=_cells(ABSENT), what=_text(SENTENCE_CHARS)),
        }
        fields = {INTENT_REPLY_KEYS[key]: intent[key] for key in INTENT_KEYS if key in ids["intent_keys"]}
        answer = _object(
            ("what",), cells=_cells(NONE_FOUND, CANNOT_TELL, example=NONE_FOUND), what=_text(SENTENCE_CHARS)
        )
        fields["required"] = _Node("map", ids=tuple(ids["required_ids"]), item=_cells(ABSENT))
        fields["extra"] = _list(
            _object(name=_text(), cells=_cells(), kind=_word(*EXTRA_KINDS, example="text")), limit=8
        )
        fields["swap"] = _list(_NAMED)
        fields["rules"] = _Node("map", ids=tuple(ids["rules"]), item=answer)
        return fields
    role = _object(token=_text(NAME_CHARS, SPEC_SILENT), applied_to=_text())
    count = _Node("count", words=(SPEC_SILENT,))
    return {
        "brief_words": _text(),
        "gist": _text(SENTENCE_CHARS),
        "first": _object(name=_text(), cells=_cells(SPEC_SILENT)),
        "text": _list(_text(TRANSCRIPT_CHARS)),
        "objects": _list(_object(name=_text(), cells=_cells(SPEC_SILENT))),
        "colours": _object(**dict.fromkeys(COLOUR_ROLES, role)),
        "type": _object(faces=count, sizes=count),
        "undecided": _list(_text(), limit=10),
    }


def reply_shape(lens: str, packet: Mapping[str, Any]) -> dict[str, Any]:
    """The empty reply of a packet: every key a reply must have, with placeholder values.

    It is the shape printed at the end of the prompt. For the brief lens it depends on the
    packet's ``rules``, ``required_ids`` and ``intent_keys``; for the other lenses only the
    lens matters.
    """
    _check_lens(lens)
    shape: dict[str, Any] = {"packet": ""}
    if lens != "spec-read":
        shape.update(view_code="", opened=[])
    shape.update({key: _example(node) for key, node in _reply_fields(lens, _reply_ids(packet, lens)).items()})
    return shape


def _example(node: _Node) -> Any:
    if node.example is not None:
        return node.example
    if node.kind in ("count", "rank"):
        return 0 if node.kind == "count" else 1
    if node.kind == "list":
        return [_example(node.item)]
    if node.kind == "object":
        return {key: _example(child) for key, child in node.fields}
    if node.kind == "map":
        return {key: _example(node.item) for key in node.ids}
    return ""


def reply_schema(lens: str, packet: Mapping[str, Any]) -> dict[str, Any]:
    """A JSON Schema (draft 2020-12) for the reply of one packet.

    For a harness that can make a reviewer answer in a given structure. Every key of the reply
    shape is required and other keys are allowed. ``packet`` is fixed to the packet id;
    ``view_code`` is left open, because the reviewer must read it from the image. The schema
    is a convenience: ``check_reply`` checks every reply whether or not one was used.

    ``packet`` needs ``pid`` and, for the brief lens, ``rules``, ``required_ids`` and
    ``intent_keys``; a packet dict from ``build_packet`` or from a stored round has them.
    """
    _check_lens(lens)
    pid = packet.get("pid") if isinstance(packet, Mapping) else None
    if not isinstance(pid, str) or not _PID_RE.fullmatch(pid):
        raise ValueError(f"The packet has no valid 'pid'; got {_short(pid)}")
    properties: dict[str, Any] = {"packet": {"type": "string", "enum": [pid]}}
    if lens != "spec-read":
        properties["view_code"] = {"type": "string"}
        properties["opened"] = {"type": "array", "items": {"type": "string"}}
    properties.update({key: _schema(node) for key, node in _reply_fields(lens, _reply_ids(packet, lens)).items()})
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": True,
    }


def _schema(node: _Node) -> dict[str, Any]:
    if node.kind == "text":
        return {"type": "string"}
    if node.kind == "cells":
        region = CELLS_PATTERN[1:-1]
        return {"type": "string", "pattern": f"^({'|'.join((region, *node.words))})$" if node.words else CELLS_PATTERN}
    if node.kind == "word":
        return {"type": "string", "enum": list(node.words)}
    if node.kind == "count":
        return {"type": ["integer", "string"]} if node.words else {"type": "integer"}
    if node.kind == "rank":
        return {"type": "integer", "enum": [1, 2, 3]}
    if node.kind == "list":
        return {"type": "array", "items": _schema(node.item)}
    fields = node.fields if node.kind == "object" else tuple((key, node.item) for key in node.ids)
    return {
        "type": "object",
        "properties": {key: _schema(child) for key, child in fields},
        "required": [key for key, _ in fields],
        "additionalProperties": True,
    }


def check_reply(lens: str, reply_text: str | bytes | None, packet: Mapping[str, Any]) -> dict[str, Any]:
    """Check one reviewer reply against its packet, and say what was set aside while reading it.

    ``reply_text`` is the saved reply as the harness wrote it (None when there is no file).
    Surrounding white space and one surrounding code fence are removed; nothing else is.

    A reply is ``completed`` when it is one JSON object of at most 16,384 bytes, names this
    packet and the view code drawn on its ``grid.png``, lists every packet file except
    ``prompt.md`` under ``opened``, and has every key of the reply shape with the right type:
    every ``cells`` value a region or the set word its question allows, every word from a
    closed list in that list, every string within its character cap. For the brief lens the
    keys of ``rules`` and ``required`` must be exactly the packet's ids. Otherwise the reviewer
    is ``not_run`` and ``error`` gives the first reason in one line.

    Lenient on purpose: numbers, ratios and percentages in free text are accepted; keys that
    are not asked for are ignored; a list longer than its limit is cut to the limit; a cold
    ``first`` wider than 16 cells stays valid (see ``first_too_wide``); set words and closed
    words are matched without regard to case; ``what`` may be left out beside a set word.

    Returns::

        {"status": "completed" | "not_run", "error": str | None,
         "reply": <the checked reply, or None>,
         "ignored_keys": ["severity", "first.confidence"],  # keys that were not asked for
         "outside_packet": ["notes.txt"],   # entries of "opened" that are not packet files
         "truncated": bool}                 # a list was longer than its limit

    The checked reply holds only the keys of the reply shape. Set words and closed words are
    in their canonical spelling (``absent``, ``cannot tell``, ``none_visible`` ...), so later
    code can compare them with ``==``; every other string is as the reviewer wrote it.

    Raises ValueError only when ``packet`` itself is malformed or is not a packet of ``lens``.
    """
    fields = _checked_packet(packet)
    if lens != fields["lens"]:
        raise ValueError(f"Packet {fields['pid']} is a {fields['lens']} packet, not a {_short(lens)} packet")
    notes: dict[str, Any] = {"ignored_keys": [], "outside_packet": [], "truncated": False}
    try:
        reply = _read_reply(lens, reply_text, fields, notes)
    except _Invalid as reason:
        return {"status": "not_run", "error": str(reason), "reply": None, **notes}
    return {"status": "completed", "error": None, "reply": reply, **notes}


def validate_reply(
    lens: str, reply_text: str | bytes | None, packet: Mapping[str, Any]
) -> tuple[dict[str, Any] | None, str | None]:
    """Check one reviewer reply; return ``(reply, None)`` when it is valid, else ``(None, reason)``.

    The short form of ``check_reply``, which also reports ignored keys, files opened outside
    the packet and cut lists.
    """
    result = check_reply(lens, reply_text, packet)
    return result["reply"], result["error"]


def first_too_wide(reply: Mapping[str, Any]) -> bool:
    """Whether a checked cold reply's ``first`` covers more than 16 cells.

    Such a reader singled nothing out: it stays a completed reader and counts as not matching
    the focal region.
    """
    first = reply.get("first") if isinstance(reply, Mapping) else None
    if not isinstance(first, Mapping):
        raise ValueError("first_too_wide needs a checked cold reply")
    return cells_count(first.get("cells")) > MAX_FIRST_CELLS


def normalise_text(text: str) -> str:
    """Text in the form used to compare what was required with what a reader copied.

    NFKC, lower case by casefold, white space collapsed, and curly quotes, primes, dashes, the
    ellipsis character and non-breaking spaces written in their ASCII forms.
    """
    if not isinstance(text, str):
        raise ValueError(f"normalise_text needs a string; got {_short(text)}")
    text = unicodedata.normalize("NFKC", text).translate(_ASCII_FORMS)
    return " ".join(text.casefold().split())


_ASCII_FORMS = str.maketrans(
    {
        "‘": "'",
        "’": "'",
        "‚": "'",
        "′": "'",
        "“": '"',
        "”": '"',
        "„": '"',
        "″": '"',
        "‐": "-",
        "‑": "-",
        "‒": "-",
        "–": "-",
        "—": "-",
        "―": "-",
        "−": "-",
        "…": "...",
        " ": " ",
        " ": " ",
    }
)


def _read_reply(lens: str, reply_text: Any, packet: dict[str, Any], notes: dict[str, Any]) -> dict[str, Any]:
    data = _parse_reply(reply_text)
    reply: dict[str, Any] = {}

    for key in ("packet", "view_code", "opened") if lens != "spec-read" else ("packet",):
        if key not in data:
            raise _Invalid(f"missing key: {key}")
    if not isinstance(data["packet"], str) or data["packet"].strip() != packet["pid"]:
        raise _Invalid("packet does not match")
    reply["packet"] = packet["pid"]
    if lens != "spec-read":
        if not isinstance(data["view_code"], str) or data["view_code"].strip().upper() != packet["view_code"]:
            raise _Invalid("view_code does not match")
        reply["view_code"] = packet["view_code"]
        opened = data["opened"]
        if not isinstance(opened, list) or not all(isinstance(entry, str) for entry in opened):
            raise _Invalid("opened: not a list of file names")
        names = [re.split(r"[\\/]", entry.strip())[-1].casefold() for entry in opened]
        for name in packet["files"]:
            if name != "prompt.md" and name.casefold() not in names:
                raise _Invalid(f"opened does not list {name}")
        known = {name.casefold() for name in packet["files"]}
        notes["outside_packet"] = [entry for entry, name in zip(opened, names) if name not in known]
        reply["opened"] = list(opened)

    fields = _reply_fields(lens, packet)
    for key, node in fields.items():
        if key not in data:
            raise _Invalid(f"missing key: {key}")
        reply[key] = _checked(node, data[key], key, notes)
    notes["ignored_keys"] = [key for key in data if key not in reply] + notes["ignored_keys"]

    if lens == "structure" and not any(entry["rank"] == 1 for entry in reply["ranks"]):
        raise _Invalid("ranks: no entry has rank 1")
    if lens == "spec-read" and packet["brief_words"]:
        if normalise_text(reply["brief_words"]).strip("\"'.") != normalise_text(packet["brief_words"]).strip("\"'."):
            raise _Invalid("brief_words does not match the first five words of essay.brief")
    return reply


def _parse_reply(reply_text: Any) -> dict[str, Any]:
    if reply_text is None:
        raise _Invalid("no reply was saved")
    if isinstance(reply_text, (bytes, bytearray)):
        try:
            reply_text = bytes(reply_text).decode("utf-8")
        except UnicodeDecodeError:
            raise _Invalid("the reply is not UTF-8 text") from None
    if not isinstance(reply_text, str):
        raise _Invalid("the reply is not text")
    text = reply_text.lstrip("﻿").strip()
    if text.startswith("```") and text.endswith("```") and "\n" in text:
        text = text[text.index("\n") + 1 : -3].strip()
    if not text:
        raise _Invalid("the reply is empty")
    if len(text.encode("utf-8", errors="replace")) > MAX_REPLY_BYTES:
        raise _Invalid(f"the reply is larger than {MAX_REPLY_BYTES:,} bytes")
    try:
        data = json.loads(text)
    except (ValueError, RecursionError):
        raise _Invalid("the reply is not valid JSON") from None
    if not isinstance(data, dict):
        raise _Invalid("the reply is not one JSON object")
    try:
        json.dumps(data, ensure_ascii=False).encode("utf-8")
    except (UnicodeEncodeError, RecursionError):
        raise _Invalid("the reply holds a character that is not valid text") from None
    return data


def _checked(node: _Node, value: Any, path: str, notes: dict[str, Any]) -> Any:
    """The value in checked form, or ``_Invalid`` with the path and the reason."""
    if node.kind == "text":
        if not isinstance(value, str):
            raise _Invalid(f"{path}: not a string")
        if len(value) > node.cap:
            raise _Invalid(f"{path}: longer than {node.cap} characters")
        return _set_word(value, node.words) or value
    if node.kind == "cells":
        if not isinstance(value, str):
            raise _Invalid(f"{path}: not a string")
        word = _set_word(value, node.words)
        if word:
            return word
        try:
            parse_cells(value.strip())
        except ValueError:
            allowed = "".join(f" or `{w}`" for w in node.words)
            raise _Invalid(f"{path}: {_short(value)} is not a cell, a rectangle of cells{allowed}") from None
        return value.strip()
    if node.kind == "word":
        word = (
            _set_word(_WORD_ALIASES.get(value.strip().casefold(), value), node.words)
            if isinstance(value, str)
            else None
        )
        if not word:
            raise _Invalid(f"{path}: {_short(value)} is not one of: {', '.join(node.words)}")
        return word
    if node.kind in ("count", "rank"):
        if isinstance(value, str) and _set_word(value, node.words):
            return _set_word(value, node.words)
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise _Invalid(f"{path}: not a whole number")
        if node.kind == "rank" and value not in (1, 2, 3):
            raise _Invalid(f"{path}: not 1, 2 or 3")
        return value
    if node.kind == "list":
        if not isinstance(value, list):
            raise _Invalid(f"{path}: not a list")
        if node.limit is not None and len(value) > node.limit:
            value = value[: node.limit]
            notes["truncated"] = True
        checked = [_checked(node.item, entry, f"{path}[{i}]", notes) for i, entry in enumerate(value)]
        return _unique(checked) if node.item.kind == "word" else checked
    if not isinstance(value, dict):
        raise _Invalid(f"{path}: not an object")
    if node.kind == "map":
        missing = [key for key in node.ids if key not in value]
        extra = [key for key in value if key not in node.ids]
        if missing or extra:
            problem = f"no answer for {', '.join(missing)}" if missing else f"{_short(extra[0])} was not asked"
            raise _Invalid(f"{path}: {problem}; its keys must be exactly: {', '.join(node.ids) or 'none'}")
        return {key: _checked(node.item, value[key], f"{path}.{key}", notes) for key in node.ids}
    out: dict[str, Any] = {}
    set_words = next((child.words for key, child in node.fields if key == "cells"), ())
    for key, child in node.fields:
        if key in value:
            out[key] = _checked(child, value[key], f"{path}.{key}", notes)
        elif key in node.lenient and out.get("cells") in set_words:
            out[key] = ""
        else:
            raise _Invalid(f"missing key: {path}.{key}")
    for key in value:
        label = re.sub(r"\[\d+\]", "", f"{path}.{key}")
        if key not in out and label not in notes["ignored_keys"]:
            notes["ignored_keys"].append(label)
    return out


def _set_word(value: str, words: Sequence[str]) -> str | None:
    """The canonical spelling of a set word, when the value is one, whatever its case or spacing."""
    plain = _plain_word(value)
    return next((word for word in words if _plain_word(word) == plain), None)


def _plain_word(value: str) -> str:
    return re.sub(r"[\s_-]+", "_", value.strip().strip(".`\"'").casefold())


# ---------------------------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------------------------


def _short(value: Any) -> str:
    text = repr(value)
    return text if len(text) <= 48 else text[:45] + "..."


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _check_size(width: Any, height: Any) -> None:
    for value in (width, height):
        if not isinstance(value, int) or isinstance(value, bool) or value < 1:
            raise ValueError(f"Image width and height are whole numbers of pixels above 0; got {_short(value)}")
