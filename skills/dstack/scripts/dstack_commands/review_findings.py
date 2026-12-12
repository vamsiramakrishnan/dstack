"""Review findings: what the reviewers' answers add up to, and what the author may decide.

Reviewers answer fixed questions; they never grade. This module turns the checked replies of
one round into findings with a class and a severity taken from one table (``CLASSES``), scores
the first read, compares the round with earlier rounds, writes the report text and checks the
author's decisions. It keeps no state and starts nothing. Only ``measure_crop`` writes a file,
and ``build_findings`` moves that file to the name of its finding.

The parts, in the order a merge uses them:

- what the spec asks of one scene: ``round_facts``
- the readers of a round: ``reader_rows``, ``lens_status``
- the first read: ``first_read``
- findings: ``to_measure``, ``measure_crop``, ``derive_findings``, ``match_earlier``,
  ``number_findings``, ``finding_counts``
- the rest of the record: ``eye_results``, ``counters``, ``printed_answers``
- all of it in one call: ``build_findings``
- the report: ``render_report``
- the author's decisions: ``validate_decisions``
- the written half: ``compare_spec_reads``, ``render_spec_read``

A **reader** below is one reviewer of the round as a dict with ``pid``, ``lens``, ``instance``,
``status`` and, when the status is ``completed``, ``reply``: the checked reply that
``review_packets.check_reply`` returns. Every function raises ValueError for an input of the
wrong shape.
"""

from __future__ import annotations

import difflib
import functools
import json
import os
import statistics
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from PIL import Image

from .common import _wcag_contrast_ratio
from .review_packets import (
    ABSENT,
    CANNOT_TELL,
    IMAGE_LENSES,
    INTENT_KEYS,
    NO_JOB,
    NONE_FOUND,
    NOT_VISIBLE,
    SPEC_SILENT,
    STAGE_RULE,
    cells_count,
    cells_to_box,
    cluster,
    first_too_wide,
    intent_keys,
    intent_rules,
    normalise_text,
    parse_cells,
    project_rules,
    regions_match,
    scene_requirements,
)
from .spec import fill_tokens

# ---------------------------------------------------------------------------------------------
# Names shared with the modules built on this one
# ---------------------------------------------------------------------------------------------

SCHEMA = 1
SEVERITIES: tuple[str, ...] = ("blocker", "major", "nit")
BLOCKING_SEVERITIES: tuple[str, ...] = ("blocker", "major")
STATUSES: tuple[str, ...] = ("new", "reopened", "settled")
DECISIONS: tuple[str, ...] = ("fix", "keep", "ask")
PURPOSE_ID = "purpose"  # the decisions entry that answers ``purpose_match: false``
MIN_CONTRAST = 4.5  # text that two readers could not read is a blocker under this ratio
MIN_CHANGE_CHARS = 10  # a fix must say what will change in at least this many characters
COLD_QUORUM = 2  # completed cold readers needed for the cold lens, and matches needed to pass
FIRST_READ_GUARD = 2  # a first region that holds the focal one may be at most this many times its size
STUCK_FIXES = 2  # a finding fixed this many times and raised again is stuck
MAX_DECISION_CHARS = 2000

# The value of "user_words" in CLASSES.
WORDS_ALWAYS = "always"  # a keep needs the user's words, whatever the severity
WORDS_WHEN_BLOCKING = "when_blocking"  # a keep needs them when the finding is a blocker or major
WORDS_NEVER = "never"  # a keep needs only a reason
CANNOT_KEEP = "cannot_keep"  # the finding can be fixed or asked about, never kept


def _class(
    severity: str,
    key: str,
    rule: str | None,
    user_words: str,
    lens: str | None,
    condition: str,
    expected: str,
    *,
    promotes: bool = False,
) -> dict[str, Any]:
    return {
        "severity": severity,
        "promotes": promotes,
        "key": key,
        "rule": rule,
        "user_words": user_words,
        "lens": lens,
        "condition": condition,
        "expected": expected,
    }


# The only source of severity. One entry per class of finding:
#
# - severity: "blocker", "major" or "nit"; "measured" means blocker or major for two or more
#   witnesses, decided by a measured contrast and the readers' reasons, and nit for one witness.
# - promotes: a nit of this class becomes a major when a finding of the same class at a matching
#   place was in the round before and was not settled there.
# - key: how a finding is matched within a round and across rounds: "subject" (a fixed name)
#   or "cells" (a place).
# - rule: the spec rule the finding is filed under: "stage" (the stage rule, D10), "intent.first"
#   and the like (the eye rule that cites that intent row), "asked" (the project rule the reader
#   was asked about) or None.
# - user_words: whether keeping the finding needs the user's own words (see the WORDS_ values).
# - lens: the reader the answers come from.
# - condition: when the finding is raised. expected: what the report prints as expected.
CLASSES: dict[str, dict[str, Any]] = {
    "text-wrong": _class(
        "blocker",
        "subject",
        "stage",
        WORDS_ALWAYS,
        "cold",
        "A quoted required string is missing from the text that at least 2 cold readers copied.",
        "Required text {id}: {value}. Readers can copy it as written.",
    ),
    "required-missing": _class(
        "blocker",
        "subject",
        "stage",
        WORDS_ALWAYS,
        "brief",
        "The brief reader marks a required text or object as absent.",
        "The scene row requires {id}: {value}.",
    ),
    "unreadable-text": _class(
        "measured",
        "cells",
        None,
        WORDS_WHEN_BLOCKING,
        "cold",
        "Cold readers see text they cannot read. Two or more at one place: the place is measured.",
        "Text that can be seen can be read. Its two main colours differ by at least 4.5 to 1.",
    ),
    "first-read-miss": _class(
        "major",
        "subject",
        "intent.first",
        WORDS_ALWAYS,
        "cold",
        "Fewer than 2 cold readers look first where the brief reader found the element of intent.first.",
        "intent.first: {value}. At least 2 readers look first where that element is.",
    ),
    "no-gist": _class(
        "major",
        "subject",
        None,
        WORDS_ALWAYS,
        "cold",
        "At least 2 cold readers cannot say what the image is and what it is for.",
        "A reader can say what this is and what it is for from the small image.",
    ),
    "break-not-visible": _class(
        "major",
        "subject",
        "intent.broken",
        WORDS_ALWAYS,
        "brief",
        "The brief reader cannot see where the rule in intent.broken is broken.",
        "intent.broken: {value}. The break can be pointed at.",
    ),
    "motif-no-job": _class(
        "major",
        "cells",
        "intent.motif",
        WORDS_ALWAYS,
        "brief",
        "The motif appears at a place where the brief reader sees it doing no job.",
        "intent.motif: {value}. The motif does its job wherever it appears, or is left out.",
    ),
    "outside-absent": _class(
        "major",
        "subject",
        "intent.outside",
        WORDS_ALWAYS,
        "brief",
        "The brief reader cannot find where the rule from intent.outside is applied.",
        "intent.outside: {value}. The rule can be pointed at.",
    ),
    "rule-broken": _class(
        "major",
        "cells",
        "asked",
        WORDS_ALWAYS,
        "brief",
        "The brief reader names a place where a project rule is broken.",
        "Project rule {id} holds everywhere in the image.",
    ),
    "stray-text": _class(
        "major",
        "cells",
        "stage",
        WORDS_ALWAYS,
        "brief",
        "The brief reader finds text that the scene row does not mention.",
        "The image shows what the scene row lists, and no other text.",
    ),
    "no-visible-job": _class(
        "major",
        "cells",
        None,
        WORDS_ALWAYS,
        "cold",
        "At least 2 cold readers see a thing at one place that does no job they can see.",
        "Every separate thing does a job a reader can see.",
    ),
    "unidentified": _class(
        "major",
        "cells",
        None,
        WORDS_ALWAYS,
        "cold",
        "At least 2 cold readers cannot say what the thing at one place is.",
        "A reader can say what each thing is.",
    ),
    "text-touch": _class(
        "major",
        "cells",
        None,
        WORDS_ALWAYS,
        "structure",
        "The structure reader sees two pieces of text touch or nearly touch.",
        "Text does not touch other text.",
    ),
    "competing-first": _class(
        "nit",
        "cells",
        None,
        WORDS_ALWAYS,
        "structure",
        "The structure reader sees another element as heavy as the heaviest one.",
        "One element is plainly the heaviest.",
        promotes=True,
    ),
    "size-flip": _class(
        "nit",
        "cells",
        None,
        WORDS_ALWAYS,
        "structure",
        "The heaviest element in the small image is not the heaviest in the full image.",
        "The heaviest element is the same at both sizes.",
        promotes=True,
    ),
    "extra-object": _class(
        "nit",
        "cells",
        "stage",
        WORDS_ALWAYS,
        "brief",
        "The brief reader finds an object that the scene row does not mention.",
        "The image shows what the scene row lists, and no other object.",
        promotes=True,
    ),
    "touch": _class(
        "nit",
        "cells",
        None,
        WORDS_NEVER,
        "structure",
        "The structure reader sees two elements, or an element and the frame, touch or nearly touch.",
        "Elements either overlap plainly or keep apart.",
    ),
    "over-emphasis": _class(
        "nit",
        "cells",
        None,
        WORDS_NEVER,
        "structure",
        "The structure reader lists an element that is stressed in three or more ways at once.",
        "An element is stressed in fewer than three ways.",
    ),
    "other-break": _class(
        "nit",
        "cells",
        "intent.broken",
        WORDS_NEVER,
        "brief",
        "The brief reader sees a convention broken that intent.broken does not name.",
        "Only the rule named in intent.broken is broken.",
    ),
    "ornament": _class(
        "nit",
        "cells",
        "stage",
        WORDS_NEVER,
        "brief",
        "The brief reader finds an ornament that the scene row does not mention.",
        "The image shows what the scene row lists, and no added ornament.",
    ),
    "purpose-mismatch": _class(
        "major",
        "subject",
        None,
        CANNOT_KEEP,
        None,
        "The author records that the cold readers' gist does not match the brief (purpose_match false).",
        "The cold readers' gist says what the brief asks for.",
    ),
}


def _shape_guard[F: Callable[..., Any]](function: F) -> F:
    """Make a public function answer a wrongly shaped input with ValueError, whatever was missing."""

    @functools.wraps(function)
    def guarded(*args: Any, **kwargs: Any) -> Any:
        try:
            return function(*args, **kwargs)
        except (KeyError, TypeError, IndexError, AttributeError) as exc:
            raise ValueError(
                f"{function.__name__}: an input does not have the expected shape ({type(exc).__name__}: {exc})."
            ) from exc

    return guarded  # type: ignore[return-value]


# ---------------------------------------------------------------------------------------------
# What the spec asks of one scene
# ---------------------------------------------------------------------------------------------


@_shape_guard
def round_facts(spec: Mapping[str, Any], scene: str) -> dict[str, Any]:
    """The few facts of the spec that findings are derived against, as a dict safe to store as JSON.

    ``spec`` is what ``load_spec`` returns. Take the facts when a round is opened and keep them
    with the round, so that the round can be merged later without reading the spec again.

    Returns::

        {"scene": "S1",
         "brief": <essay.brief, or None>,
         "intent": {"first": <intent.first>, ...},      # only the rows the spec has
         "intent_rules": {"first": "T10", ...},         # the eye rule citing each row
         "stage_rule": "D10" | None,
         "project_rules": ["A10", "A40"],               # the rule ids the brief reader answers
         "required": [{"id": "t1", "kind": "literal", "value": "TIDE LINE"},
                      {"id": "t2", "kind": "role", "value": "date"},
                      {"id": "o1", "kind": "object", "value": "wall"}]}
    """
    needs = scene_requirements(spec, scene)
    values = {token["name"]: token["raw"] for token in spec["tokens"] if not token["placeholder"]}

    def filled(name: str) -> str | None:
        return fill_tokens(dict(spec), values[name]) if values.get(name) else None

    required = [dict(entry) for entry in needs["text"]]
    required += [{"id": entry["id"], "kind": "object", "value": entry["value"]} for entry in needs["objects"]]
    has_stage_rule = any(rule["id"] == STAGE_RULE and rule["check"] == "eye" for rule in spec["rules"])
    return {
        "scene": scene,
        "brief": filled("essay.brief"),
        "intent": {key: filled(f"intent.{key}") for key in intent_keys(spec)},
        "intent_rules": intent_rules(spec),
        "stage_rule": STAGE_RULE if has_stage_rule else None,
        "project_rules": list(project_rules(spec, scene)),
        "required": required,
    }


def _checked_facts(facts: Any) -> dict[str, Any]:
    if not isinstance(facts, Mapping):
        raise ValueError("Pass the facts of the round as round_facts returns them.")
    brief, stage = facts.get("brief"), facts.get("stage_rule")
    intent, rules = facts.get("intent"), facts.get("intent_rules")
    asked, required = facts.get("project_rules"), facts.get("required")
    if not (brief is None or isinstance(brief, str)) or not (stage is None or isinstance(stage, str)):
        raise ValueError("The facts need 'brief' and 'stage_rule' as text or null.")
    for name, value in (("intent", intent), ("intent_rules", rules)):
        if (
            not isinstance(value, Mapping)
            or not set(value) <= set(INTENT_KEYS)
            or not all(isinstance(v, str) for v in value.values())
        ):
            raise ValueError(f"The facts need '{name}' as an object with keys from: {', '.join(INTENT_KEYS)}.")
    if not _is_list(asked) or not all(isinstance(rule, str) for rule in asked):
        raise ValueError("The facts need 'project_rules' as a list of rule ids.")
    if not _is_list(required):
        raise ValueError("The facts need 'required' as a list.")
    for entry in required:
        if (
            not isinstance(entry, Mapping)
            or not all(isinstance(entry.get(key), str) for key in ("id", "kind", "value"))
            or entry["kind"] not in ("literal", "role", "object")
        ):
            raise ValueError(f"A required entry needs 'id', 'kind' and 'value'; got {_short(entry)}")
    return {
        "scene": facts.get("scene"),
        "brief": brief,
        "intent": dict(intent),
        "intent_rules": dict(rules),
        "stage_rule": stage,
        "project_rules": list(asked),
        "required": [dict(entry) for entry in required],
    }


def _rule_of(name: str, facts: Mapping[str, Any], asked: str | None = None) -> str | None:
    """The spec rule id a class is filed under in this project, or None."""
    kind = CLASSES[name]["rule"]
    if kind == "stage":
        return facts["stage_rule"]
    if kind == "asked":
        return asked
    if kind and kind.startswith("intent."):
        return facts["intent_rules"].get(kind.split(".", 1)[1])
    return None


# ---------------------------------------------------------------------------------------------
# The readers of a round
# ---------------------------------------------------------------------------------------------


def _checked_readers(readers: Any) -> list[dict[str, Any]]:
    if not _is_list(readers):
        raise ValueError("Pass the readers of the round as a list.")
    rows: list[dict[str, Any]] = []
    for reader in readers:
        if not isinstance(reader, Mapping):
            raise ValueError(f"A reader is an object with 'pid', 'lens', 'instance' and 'status'; got {_short(reader)}")
        pid, lens, instance, status = (reader.get(key) for key in ("pid", "lens", "instance", "status"))
        if not isinstance(pid, str) or not pid or lens not in IMAGE_LENSES or not isinstance(instance, str):
            raise ValueError(f"A reader needs 'pid', 'instance' and a 'lens' from: {', '.join(IMAGE_LENSES)}.")
        if status not in ("completed", "not_run"):
            raise ValueError(f"Reader {pid}: 'status' is 'completed' or 'not_run'; got {_short(status)}")
        reply = reader.get("reply")
        if status == "completed" and not isinstance(reply, Mapping):
            raise ValueError(f"Reader {pid} is completed but has no checked 'reply'.")
        if any(row["pid"] == pid for row in rows):
            raise ValueError(f"Reader {pid} is listed twice.")
        rows.append({**reader, "reply": reply if status == "completed" else None})
    return sorted(rows, key=lambda row: (IMAGE_LENSES.index(row["lens"]), row["instance"]))


def _replies(readers: Sequence[Mapping[str, Any]], lens: str) -> list[tuple[str, Mapping[str, Any]]]:
    """(pid, checked reply) of each completed reader of one lens, in instance order."""
    return [(r["pid"], r["reply"]) for r in readers if r["lens"] == lens and r["status"] == "completed"]


def _one_reply(readers: Sequence[Mapping[str, Any]], lens: str) -> tuple[str | None, Mapping[str, Any] | None]:
    found = _replies(readers, lens)
    return found[0] if found else (None, None)


@_shape_guard
def reader_rows(readers: Sequence[Mapping[str, Any]], gate: Mapping[str, Any] | None = None) -> list[dict[str, Any]]:
    """The ``reviewers`` list of a findings record: the two instruments, then one row per reader.

    ``gate`` is the measured gate of the round as its ``pack`` event stores it. The instrument
    rows are always ``passed``, because a round exists only when the gate passed. A reader row
    has ``pid``, ``lens``, ``instance``, ``status``, ``error``, ``ignored_keys``,
    ``outside_packet`` and ``truncated``; it does not hold the reply.
    """
    measure = gate.get("measure") if isinstance(gate, Mapping) else None
    counts = {
        key: measure[key]
        for key in ("not_measured", "not_applicable")
        if isinstance(measure, Mapping) and isinstance(measure.get(key), int)
    }
    rows: list[dict[str, Any]] = [
        {"reviewer": "tier0", "status": "passed"},
        {"reviewer": "measure", "status": "passed", "not_measured": 0, "not_applicable": 0, **counts},
    ]
    for reader in _checked_readers(readers):
        error = reader.get("error")
        rows.append(
            {
                "pid": reader["pid"],
                "lens": reader["lens"],
                "instance": reader["instance"],
                "status": reader["status"],
                "error": error if isinstance(error, str) else None,
                "ignored_keys": _strings(reader.get("ignored_keys")),
                "outside_packet": _strings(reader.get("outside_packet")),
                "truncated": reader.get("truncated") is True,
            }
        )
    return rows


@_shape_guard
def lens_status(readers: Sequence[Mapping[str, Any]]) -> dict[str, str]:
    """Whether each lens ran: ``{"cold": "completed" | "not_run", "structure": ..., "brief": ...}``.

    The cold lens needs 2 completed readers; the other two need their one reader.
    """
    rows = _checked_readers(readers)
    return {
        lens: "completed" if len(_replies(rows, lens)) >= (COLD_QUORUM if lens == "cold" else 1) else "not_run"
        for lens in IMAGE_LENSES
    }


# ---------------------------------------------------------------------------------------------
# The first read
# ---------------------------------------------------------------------------------------------


@_shape_guard
def first_read(readers: Sequence[Mapping[str, Any]], facts: Mapping[str, Any]) -> dict[str, Any]:
    """Score where the cold readers looked first against where the brief reader found ``intent.first``.

    The focal region is the brief reader's ``first_element.cells``. A cold reader matches when
    its ``first`` region and the focal region match (either contains the other's centre). A
    reader may point at one cell inside a large declared element, so a small ``first`` inside
    a large focal region matches. The other way round does not: a ``first`` that holds the
    whole focal region and covers more than twice as many cells is a larger thing the
    declared element only sits inside. A ``first`` wider than 16 cells matches nothing, unless
    the focal region is itself large: then it matches when it is at most twice the focal
    region's size. The read passes at 2 matches.

    Returns::

        {"focal": "B2:G3" | "absent" | None,     # None: no brief reader, or no intent.first row
         "intent_first": <intent.first> | None, "brief": <essay.brief> | None,
         "matched": 1, "readers": 2,
         "pass": True | False | None,            # None: not judged (a lens did not run)
         "agree": bool,                          # two cold readers looked first at one place
         "reads": [{"pid", "gist", "first", "order", "audience", "action",
                    "first_too_wide": bool, "matched": bool}]}
    """
    rows, facts = _checked_readers(readers), _checked_facts(facts)
    status = lens_status(rows)
    _, brief = _one_reply(rows, "brief")
    focal = brief["first_element"]["cells"] if brief is not None and "first_element" in brief else None
    reads: list[dict[str, Any]] = []
    for pid, reply in _replies(rows, "cold"):
        too_wide = first_too_wide(reply)
        cells = reply["first"]["cells"]
        # A wide first read singles nothing out, unless the declared element is itself that large:
        # then it is held to the same size test as any other read (see _swallows).
        singled = not too_wide or (
            focal not in (None, ABSENT) and cells_count(cells) <= FIRST_READ_GUARD * cells_count(focal)
        )
        matched = (
            focal not in (None, ABSENT) and singled and regions_match(cells, focal) and not _swallows(cells, focal)
        )
        reads.append(
            {
                "pid": pid,
                "gist": reply["gist"],
                "first": {"name": reply["first"]["name"], "cells": cells},
                "order": [{"name": entry["name"], "cells": entry["cells"]} for entry in reply["order"]],
                "audience": reply["audience"],
                "action": reply["action"],
                "first_too_wide": too_wide,
                "matched": matched,
            }
        )
    narrow = [read["first"]["cells"] for read in reads if not read["first_too_wide"]]
    agree = any(regions_match(a, b) for i, a in enumerate(narrow) for b in narrow[i + 1 :])
    count = sum(read["matched"] for read in reads)
    judged = focal is not None and status["cold"] == "completed"
    return {
        "focal": focal,
        "intent_first": facts["intent"].get("first"),
        "brief": facts["brief"],
        "matched": count,
        "readers": len(reads),
        "pass": (focal != ABSENT and count >= COLD_QUORUM) if judged else None,
        "agree": agree,
        "reads": reads,
    }


def _swallows(first: str, focal: str) -> bool:
    """Whether a reader's first region holds the whole focal region and is more than twice its size."""
    a0, a1, a2, a3 = parse_cells(first)
    b0, b1, b2, b3 = parse_cells(focal)
    holds = a0 <= b0 and a1 <= b1 and a2 >= b2 and a3 >= b3
    return holds and cells_count(first) > FIRST_READ_GUARD * cells_count(focal)


# ---------------------------------------------------------------------------------------------
# Findings
# ---------------------------------------------------------------------------------------------


def _finding(
    name: str,
    facts: Mapping[str, Any],
    *,
    key: tuple[str, str],
    cells: str | None,
    readers: Sequence[str],
    sources: Sequence[tuple[str, str]],
    observed: str,
    expected: Mapping[str, str] | None = None,
    severity: str | None = None,
    asked: str | None = None,
    measured: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    entry = CLASSES[name]
    fill = {"id": "", "value": "", **(expected or {})}
    return {
        "id": None,
        "class": name,
        "rule": _rule_of(name, facts, asked),
        "severity": severity or entry["severity"],
        "key": {"type": key[0], "value": key[1]},
        "cells": cells,
        "witnesses": len(set(readers)),
        "sources": [{"pid": pid, "field": field} for pid, field in sources],
        "observed": observed,
        "expected": entry["expected"].format(**fill),
        "measured": dict(measured) if measured is not None else None,
        "lens": entry["lens"],
        "status": "new",
        "ref": None,
        "regression": False,
        "failed_fixes": 0,
        "raised_again": 0,
        "blocking": False,
        "_readers": sorted(set(readers)),
    }


def _unreadable_groups(readers: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    items = [
        {"reader": pid, "cells": entry["cells"], "reason": entry["reason"], "field": f"unreadable[{i}]"}
        for pid, reply in _replies(readers, "cold")
        for i, entry in enumerate(reply["unreadable"])
    ]
    return cluster(items)


@_shape_guard
def to_measure(readers: Sequence[Mapping[str, Any]]) -> list[str]:
    """The places that need ``measure_crop`` before findings can be derived.

    These are the regions where two or more cold readers saw text they could not read. Pass
    the measurements to ``derive_findings`` as ``{cells: <what measure_crop returned>}``.
    """
    return [group["cells"] for group in _unreadable_groups(_checked_readers(readers)) if group["witnesses"] >= 2]


@_shape_guard
def measure_crop(render: str | Path, cells: str, crop: str | Path) -> dict[str, Any]:
    """Cut a region out of the render, save it as a PNG and measure the contrast inside it.

    ``render`` is the path of the round's PNG, ``cells`` a region and ``crop`` the file to
    write. The contrast is the WCAG ratio between the two colours that cover most of the crop,
    as ``pixel_audit`` finds them. A crop of one flat colour has a contrast of 1.

    Returns ``{"contrast": 2.9, "colours": ["#0B41C2", "#D1C2AF"]}``. This is the only
    function of this module that writes a file.
    """
    from .audit import pixel_audit

    source, target = Path(render), Path(crop)
    if not source.is_file():
        raise FileNotFoundError(f"Render not found: {source}")
    try:
        with Image.open(source) as image:
            piece = image.convert("RGB").crop(cells_to_box(cells, image.width, image.height))
    except (OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError(f"The render {source} is not an image that can be opened.") from exc
    target.parent.mkdir(parents=True, exist_ok=True)
    piece.save(target, format="PNG")
    palette = sorted(pixel_audit(target)["dominant_palette"], key=lambda colour: -colour["share"])[:2]
    colours = [tuple(int(channel) for channel in colour["rgb"]) for colour in palette]
    contrast = _wcag_contrast_ratio(colours[0], colours[1]) if len(colours) == 2 else 1.0
    return {"contrast": round(contrast, 2), "colours": [colour["hex"] for colour in palette]}


@_shape_guard
def derive_findings(
    readers: Sequence[Mapping[str, Any]],
    facts: Mapping[str, Any],
    *,
    measured: Mapping[str, Mapping[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Turn the checked replies of one round into findings, by the table in ``CLASSES``.

    ``facts`` is what ``round_facts`` returns. ``measured`` maps each region ``to_measure``
    lists to what ``measure_crop`` returned for it; a region without a measurement is a
    ValueError, because the severity of that finding depends on it.

    Items from the three cold readers are grouped by place before a finding exists. After
    that, two findings of one class (and one rule, for ``rule-broken``) with the same subject
    or matching places become one: the first is kept, the sources are joined, and the
    witnesses are the different readers of both.

    The findings come back in the order they were derived, each with status ``new`` and no id.
    Pass them to ``match_earlier`` and then to ``number_findings``. A finding has::

        {"id": None, "class": "first-read-miss", "rule": "T10", "severity": "major",
         "key": {"type": "subject" | "cells", "value": "first"}, "cells": "A5:H5" | None,
         "witnesses": 2, "sources": [{"pid": "...", "field": "first"}],
         "observed": "...", "expected": "...", "measured": None | {"contrast": 2.9, ...},
         "lens": "cold", "status": "new", "ref": None, "regression": False,
         "failed_fixes": 0, "raised_again": 0, "blocking": False}
    """
    rows, facts = _checked_readers(readers), _checked_facts(facts)
    if measured is not None and not isinstance(measured, Mapping):
        raise ValueError("'measured' maps a region to what measure_crop returned for it.")
    found: list[dict[str, Any]] = []
    found += _cold_findings(rows, facts, measured or {})
    found += _structure_findings(rows, facts)
    found += _brief_findings(rows, facts)
    merged = _one_per_cause(_dedupe(found), rows)
    for finding in merged:
        del finding["_readers"]
    return merged


def _cold_findings(
    rows: Sequence[Mapping[str, Any]], facts: Mapping[str, Any], measured: Mapping[str, Any]
) -> list[dict[str, Any]]:
    cold = _replies(rows, "cold")
    found: list[dict[str, Any]] = []

    # Required text, compared with what each reader copied.
    copied = {
        pid: [(normalise_text(e["string"]), e["string"], e["cells"]) for e in reply["text"]] for pid, reply in cold
    }
    for entry in facts["required"]:
        wanted = normalise_text(entry["value"])
        if entry["kind"] != "literal" or not wanted:
            continue
        missing = [pid for pid, _ in cold if wanted not in " ".join(text for text, _, _ in copied[pid])]
        if len(missing) < 2:
            continue
        pool = {text: (raw, cells) for pid in missing for text, raw, cells in copied[pid]}
        near = difflib.get_close_matches(wanted, list(pool), n=1, cutoff=0.5)
        nearest = f"The nearest text copied was {_quote(pool[near[0]][0])} ({pool[near[0]][1]})." if near else ""
        observed = f"{len(missing)} of {len(cold)} readers did not copy {_quote(entry['value'])}. " + (
            nearest or "No reader copied anything like it."
        )
        found.append(
            _finding(
                "text-wrong",
                facts,
                key=("subject", entry["id"]),
                cells=pool[near[0]][1] if near else None,
                readers=missing,
                sources=[(pid, "text") for pid in missing],
                observed=observed,
                expected={"id": entry["id"], "value": _quote(entry["value"])},
            )
        )

    # Text that can be seen but not read.
    for group in _unreadable_groups(rows):
        reasons = _unique(member["reason"] for member in group["members"])
        sources = [(member["reader"], member["field"]) for member in group["members"]]
        where, count = group["cells"], group["witnesses"]
        if count < 2:
            observed = f"1 reader could not read text at {where} ({', '.join(reasons)})."
            found.append(
                _finding(
                    "unreadable-text",
                    facts,
                    key=("cells", where),
                    cells=where,
                    readers=group["readers"],
                    sources=sources,
                    observed=observed,
                    severity="nit",
                )
            )
            continue
        measurement = measured.get(where)
        contrast = measurement.get("contrast") if isinstance(measurement, Mapping) else None
        if not _is_number(contrast):
            raise ValueError(
                f"The region {where} has no measurement. Run measure_crop on every region to_measure lists."
            )
        hard = contrast < MIN_CONTRAST or any(reason in ("garbled", "cut_off") for reason in reasons)
        observed = (
            f"{count} readers could not read text at {where} ({', '.join(reasons)}). "
            f"The two main colours there measure {contrast:g} to 1."
        )
        found.append(
            _finding(
                "unreadable-text",
                facts,
                key=("cells", where),
                cells=where,
                readers=group["readers"],
                sources=sources,
                observed=observed,
                severity="blocker" if hard else "major",
                measured=measurement,
            )
        )

    # No gist.
    lost = [pid for pid, reply in cold if reply["gist"] == CANNOT_TELL]
    if len(lost) >= 2:
        observed = f"{len(lost)} of {len(cold)} readers could not say what this is or what it is for."
        found.append(
            _finding(
                "no-gist",
                facts,
                key=("subject", "gist"),
                cells=None,
                readers=lost,
                sources=[(pid, "gist") for pid in lost],
                observed=observed,
            )
        )

    # The first read.
    read = first_read(rows, facts)
    if read["pass"] is False:
        found.append(_first_read_finding(rows, facts, read))

    # Things with no job, and things nobody can name: raised at two witnesses.
    for name, group in _two_witness_groups(rows, facts):
        said = _unique(member["said"] for member in group["members"])
        what = "saw a thing with no job they could see" if name == "no-visible-job" else "could not say what is"
        observed = f"{group['witnesses']} readers {what} at {group['cells']}: {', '.join(_quote(s) for s in said)}."
        found.append(
            _finding(
                name,
                facts,
                key=("cells", group["cells"]),
                cells=group["cells"],
                readers=group["readers"],
                sources=[(member["reader"], member["field"]) for member in group["members"]],
                observed=observed,
            )
        )
    return found


def _located_groups(rows: Sequence[Mapping[str, Any]]) -> list[tuple[str, dict[str, Any]]]:
    """Cold readers' things with no visible job and things they could not name, grouped by place."""
    jobless: list[dict[str, Any]] = []
    unknown: list[dict[str, Any]] = []
    for pid, reply in _replies(rows, "cold"):
        for i, thing in enumerate(reply["things"]):
            if thing["job"] == "none_visible":
                jobless.append({"reader": pid, "cells": thing["cells"], "said": thing["name"], "field": f"things[{i}]"})
        for i, thing in enumerate(reply["unknown"]):
            item = {"reader": pid, "cells": thing["cells"], "said": thing["looks_like"], "field": f"unknown[{i}]"}
            unknown.append(item)
    return [("no-visible-job", group) for group in cluster(jobless)] + [
        ("unidentified", group) for group in cluster(unknown)
    ]


def _two_witness_groups(
    rows: Sequence[Mapping[str, Any]], facts: Mapping[str, Any], *, declared: bool = False
) -> list[tuple[str, dict[str, Any]]]:
    """Groups two or more cold readers reported. A thing with no visible job at a place where
    the brief reader located the motif or a required object is not raised: the brief gives it
    its job. ``declared=True`` returns those groups in place of the ones that are raised."""
    places = _declared_places(rows, facts)
    return [
        (name, group)
        for name, group in _located_groups(rows)
        if group["witnesses"] >= 2 and (name == "no-visible-job" and _is_declared(group["cells"], places)) is declared
    ]


def _first_read_finding(
    rows: Sequence[Mapping[str, Any]], facts: Mapping[str, Any], read: Mapping[str, Any]
) -> dict[str, Any]:
    brief_pid, _ = _one_reply(rows, "brief")
    others = [entry for entry in read["reads"] if not entry["matched"]]
    if read["focal"] == ABSENT:
        observed = "The element in intent.first was not found."
        witnesses = [brief_pid]
    else:
        observed = f"{read['matched']} of {read['readers']} readers looked first at {read['focal']}."
        seen = [
            f"{_quote(entry['first']['name'])} ({entry['first']['cells']}"
            + (", too wide to single anything out)" if entry["first_too_wide"] else ")")
            for entry in others
        ]
        if seen:
            observed += f" The other{'s' if len(seen) > 1 else ''} looked first at {', '.join(seen)}."
        witnesses = [entry["pid"] for entry in others]
    if not read["agree"] and read["readers"] >= 2:
        observed += " The readers did not agree with each other."
    narrow = [entry["first"]["cells"] for entry in others if not entry["first_too_wide"]]
    cells = narrow[0] if narrow else (read["focal"] if read["focal"] != ABSENT else None)
    sources = [(entry["pid"], "first") for entry in read["reads"]] + [(brief_pid, "first_element")]
    return _finding(
        "first-read-miss",
        facts,
        key=("subject", "first"),
        cells=cells,
        readers=witnesses,
        sources=sources,
        observed=observed,
        expected={"value": facts["intent"].get("first") or "(not given)"},
    )


def _structure_findings(rows: Sequence[Mapping[str, Any]], facts: Mapping[str, Any]) -> list[dict[str, Any]]:
    pid, reply = _one_reply(rows, "structure")
    if reply is None:
        return []
    found: list[dict[str, Any]] = []

    def add(name: str, cells: str, field: str, observed: str) -> None:
        found.append(
            _finding(
                name, facts, key=("cells", cells), cells=cells, readers=[pid], sources=[(pid, field)], observed=observed
            )
        )

    for i, touch in enumerate(reply["touches"]):
        both = touch["both_text"] == "yes"
        add(
            "text-touch" if both else "touch",
            touch["cells"],
            f"touches[{i}]",
            f"{_quote(touch['a'])} and {_quote(touch['b'])} touch or nearly touch at {touch['cells']}"
            + (", and both are text." if both else "."),
        )
    top = next(entry for entry in reply["ranks"] if entry["rank"] == 1)
    for i, tie in enumerate(reply["ties"]):
        add(
            "competing-first",
            tie["cells"],
            f"ties[{i}]",
            f"{_quote(tie['name'])} ({tie['cells']}) is as heavy as the heaviest element, "
            f"{_quote(top['name'])} ({top['cells']}).",
        )
    small = reply["thumb_first"]
    if not regions_match(small["cells"], top["cells"]):
        found.append(
            _finding(
                "size-flip",
                facts,
                key=("cells", top["cells"]),
                cells=top["cells"],
                readers=[pid],
                sources=[(pid, "thumb_first"), (pid, "ranks")],
                observed=(
                    f"In the small image the heaviest element is {_quote(small['name'])} ({small['cells']}); "
                    f"in the full image it is {_quote(top['name'])} ({top['cells']})."
                ),
            )
        )
    for i, entry in enumerate(reply["emphasis"]):
        add(
            "over-emphasis",
            entry["cells"],
            f"emphasis[{i}]",
            f"{_quote(entry['name'])} ({entry['cells']}) is stressed by: {', '.join(entry['devices']) or 'no device named'}.",
        )
    return found


def _brief_findings(rows: Sequence[Mapping[str, Any]], facts: Mapping[str, Any]) -> list[dict[str, Any]]:
    pid, reply = _one_reply(rows, "brief")
    if reply is None:
        return []
    found: list[dict[str, Any]] = []
    intent = facts["intent"]

    def add(name: str, key: tuple[str, str], cells: str | None, field: str, observed: str, **more: Any) -> None:
        found.append(
            _finding(
                name, facts, key=key, cells=cells, readers=[pid], sources=[(pid, field)], observed=observed, **more
            )
        )

    rows_by_id = {entry["id"]: entry for entry in facts["required"]}
    for item, answer in reply["required"].items():
        if answer == ABSENT:
            entry = rows_by_id.get(item, {"kind": "", "value": "(not in the scene row)"})
            value = _quote(entry["value"]) if entry["kind"] == "literal" else entry["value"]
            add(
                "required-missing",
                ("subject", item),
                None,
                f"required.{item}",
                f"The brief reader did not find {item} ({value}).",
                expected={"id": item, "value": value},
            )
    if "broken" in reply:
        broken = reply["broken"]
        if broken["declared"] == NOT_VISIBLE:
            add(
                "break-not-visible",
                ("subject", "intent.broken"),
                None,
                "broken.declared",
                "The brief reader could not see where the rule in intent.broken is broken.",
                expected={"value": intent.get("broken") or "(not given)"},
            )
        for i, other in enumerate(broken["others"]):
            add(
                "other-break",
                ("cells", other["cells"]),
                other["cells"],
                f"broken.others[{i}]",
                f"Another convention is broken at {other['cells']}: {_quote(other['what'])}.",
            )
    for i, entry in enumerate(reply.get("motif", [])):
        if entry["job"] == NO_JOB:
            add(
                "motif-no-job",
                ("cells", entry["cells"]),
                entry["cells"],
                f"motif[{i}]",
                f"The motif appears at {entry['cells']} and does no job there.",
                expected={"value": intent.get("motif") or "(not given)"},
            )
    if "outside" in reply and reply["outside"]["cells"] == ABSENT:
        add(
            "outside-absent",
            ("subject", "intent.outside"),
            None,
            "outside",
            "The brief reader could not find where the rule from intent.outside is applied.",
            expected={"value": intent.get("outside") or "(not given)"},
        )
    for rule, answer in reply["rules"].items():
        if answer["cells"] not in (NONE_FOUND, CANNOT_TELL):
            add(
                "rule-broken",
                ("cells", answer["cells"]),
                answer["cells"],
                f"rules.{rule}",
                f"Rule {rule} is broken at {answer['cells']}: {_quote(answer['what'])}.",
                expected={"id": rule},
                asked=rule,
            )
    kinds = {"text": "stray-text", "object": "extra-object", "ornament": "ornament"}
    for i, extra in enumerate(reply["extra"]):
        add(
            kinds[extra["kind"]],
            ("cells", extra["cells"]),
            extra["cells"],
            f"extra[{i}]",
            f"The scene row does not mention {_quote(extra['name'])} ({extra['kind']}) at {extra['cells']}.",
        )
    return found


def _one_per_cause(findings: list[dict[str, Any]], rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Leave out findings that repeat another finding of the round, or that the brief answers.

    - A required string that the cold readers copied wrongly is one finding, ``text-wrong``.
      A ``required-missing`` finding for the same string, and a ``stray-text`` finding at the
      place of the wrong text, say the same thing; their sources are added to it.
    - An element the brief reader located as ``intent.first`` is meant to be stressed, so an
      ``over-emphasis`` finding at that place is left out.
    """
    wrong = [finding for finding in findings if finding["class"] == "text-wrong"]
    _, brief = _one_reply(rows, "brief")
    focal = brief["first_element"]["cells"] if brief is not None and "first_element" in brief else None
    kept: list[dict[str, Any]] = []
    for finding in findings:
        twin = None
        if finding["class"] == "required-missing":
            twin = next((other for other in wrong if other["key"] == finding["key"]), None)
        elif finding["class"] == "stray-text":
            twin = next(
                (
                    other
                    for other in wrong
                    if other["cells"] and regions_match(other["cells"], finding["cells"], size_guard=True)
                ),
                None,
            )
        elif finding["class"] == "over-emphasis" and focal not in (None, ABSENT):
            if regions_match(finding["cells"], focal, size_guard=True):
                continue
        if twin is None:
            kept.append(finding)
            continue
        twin["sources"] += [source for source in finding["sources"] if source not in twin["sources"]]
        twin["_readers"] = sorted({*twin["_readers"], *finding["_readers"]})
        twin["witnesses"] = len(twin["_readers"])
    return kept


def _declared_places(rows: Sequence[Mapping[str, Any]], facts: Mapping[str, Any]) -> list[str]:
    """Where the brief reader located the motif doing a job, or a required object."""
    _, brief = _one_reply(rows, "brief")
    if brief is None:
        return []
    objects = {entry["id"] for entry in facts["required"] if entry["kind"] == "object"}
    places = [entry["cells"] for entry in brief.get("motif", []) if entry["job"] != NO_JOB]
    places += [cells for item, cells in brief["required"].items() if item in objects and cells != ABSENT]
    return places


def _is_declared(cells: str, places: Sequence[str]) -> bool:
    return any(regions_match(cells, place, size_guard=True) for place in places)


def _same_issue(a: Mapping[str, Any], b: Mapping[str, Any]) -> bool:
    """Whether two findings are the same issue: one class, one rule where it matters, one subject or place."""
    if a["class"] != b["class"] or a["key"]["type"] != b["key"]["type"]:
        return False
    if a["class"] == "rule-broken" and a["rule"] != b["rule"]:
        return False
    if a["key"]["type"] == "subject":
        return a["key"]["value"] == b["key"]["value"]
    return regions_match(a["key"]["value"], b["key"]["value"], size_guard=True)


def _dedupe(findings: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    kept: list[dict[str, Any]] = []
    for finding in findings:
        first = next((other for other in kept if _same_issue(other, finding)), None)
        if first is None:
            kept.append(finding)
            continue
        first["sources"] += [source for source in finding["sources"] if source not in first["sources"]]
        first["_readers"] = sorted({*first["_readers"], *finding["_readers"]})
        first["witnesses"] = len(first["_readers"])
        if finding["observed"] not in first["observed"]:
            first["observed"] += " " + finding["observed"]
        if SEVERITIES.index(finding["severity"]) < SEVERITIES.index(first["severity"]):
            first["severity"] = finding["severity"]
        if first["measured"] is None:
            first["measured"] = finding["measured"]
    return kept


def _checked_round(entry: Any) -> dict[str, Any]:
    """One earlier round: its number, its findings record and the decisions made on it."""
    if not isinstance(entry, Mapping):
        raise ValueError("An earlier round is an object with 'round', 'findings' and 'decisions'.")
    doc = _checked_doc(entry.get("findings"))
    number = entry.get("round", doc["round"])
    if number != doc["round"]:
        raise ValueError(
            f"An earlier round says it is round {_short(number)} but its findings are round {doc['round']}."
        )
    decisions = entry.get("decisions")
    if decisions is None:
        decided: dict[str, Any] = {}
    elif isinstance(decisions, Mapping) and isinstance(decisions.get("decisions"), Mapping):
        decided = dict(decisions["decisions"])
    else:
        raise ValueError(f"The decisions of round {number} are not a decisions record.")
    kinds: dict[str, str] = {}
    for item, value in decided.items():
        kind = value.get("decision") if isinstance(value, Mapping) else None
        if kind not in DECISIONS:
            raise ValueError(f"Round {number}: the decision for {_short(item)} is not one of: {', '.join(DECISIONS)}.")
        kinds[item] = kind
    words = {
        item for item, value in decided.items() if isinstance(value.get("user_words"), str) and value["user_words"]
    }
    return {"round": number, "doc": doc, "kinds": kinds, "words": words}


def _checked_doc(doc: Any) -> dict[str, Any]:
    """Check the parts of a findings record that later code reads."""
    if not isinstance(doc, Mapping):
        raise ValueError("A findings record is the object build_findings returns.")
    number, findings, lenses = doc.get("round"), doc.get("findings"), doc.get("lenses")
    if not isinstance(number, int) or isinstance(number, bool) or number < 1:
        raise ValueError(f"A findings record needs 'round' as a whole number from 1; got {_short(number)}")
    if not _is_list(findings):
        raise ValueError("A findings record needs 'findings' as a list.")
    if not isinstance(lenses, Mapping) or any(
        lenses.get(lens) not in ("completed", "not_run") for lens in IMAGE_LENSES
    ):
        raise ValueError("A findings record needs 'lenses' with cold, structure and brief.")
    seen: set[str] = set()
    for finding in findings:
        _check_finding(finding)
        if not isinstance(finding.get("id"), str) or not finding["id"] or finding["id"] in seen:
            raise ValueError(f"Each finding of a record needs its own 'id'; got {_short(finding.get('id'))}")
        seen.add(finding["id"])
    return {**doc, "findings": [dict(finding) for finding in findings], "lenses": dict(lenses)}


def _check_finding(finding: Any) -> None:
    if not isinstance(finding, Mapping):
        raise ValueError(f"A finding is an object; got {_short(finding)}")
    key = finding.get("key")
    if finding.get("class") not in CLASSES:
        raise ValueError(f"Unknown finding class {_short(finding.get('class'))}")
    if finding.get("severity") not in SEVERITIES or finding.get("status") not in STATUSES:
        raise ValueError(f"Finding {_short(finding.get('id'))} needs a known 'severity' and 'status'.")
    if (
        not isinstance(key, Mapping)
        or key.get("type") not in ("subject", "cells")
        or not isinstance(key.get("value"), str)
    ):
        raise ValueError(f"Finding {_short(finding.get('id'))} needs a 'key' with 'type' and 'value'.")
    if key["type"] == "cells":
        parse_cells(key["value"])
    if finding.get("cells") is not None:
        parse_cells(finding["cells"])


@_shape_guard
def match_earlier(
    findings: Sequence[Mapping[str, Any]],
    earlier: Sequence[Mapping[str, Any]] = (),
    *,
    diff_prev: Mapping[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Compare this round's findings with the rounds before it.

    ``findings`` is what ``derive_findings`` returns. ``earlier`` lists every earlier round as
    ``{"round": 1, "findings": <its findings record>, "decisions": <its accepted decisions
    record, or None>}``. ``diff_prev`` is the ``diff_prev`` of this round's ``pack`` event.

    For each finding, the earlier rounds are searched from the latest back for the first
    decided finding of the same class (and rule, for ``rule-broken``) with the same subject or
    a matching place (the larger region at most four times the smaller):

    - it was kept: status ``settled``. ``raised_again`` counts the rounds it has come up in since.
      A keep without the user's words settles only a finding that is no more severe than the
      one that was kept: a nit kept by the author does not settle the blocker it grew into.
    - it was fixed: status ``reopened``. ``failed_fixes`` counts the fixes that did not hold.
    - there is none: status ``new``. An ``ask`` is not a decision yet and is passed over.

    Then, for a finding that is not settled:

    - a nit of a class that promotes becomes a major when the round just before had a
      finding of that class at a matching place that was not settled there;
    - ``regression`` is true for a new blocker or major with a place, from a lens that also
      ran in the round just before, where that place overlaps the cells that changed.

    Returns new finding dicts with ``status``, ``ref``, ``severity``, ``regression``,
    ``failed_fixes``, ``raised_again`` and ``blocking`` set. They have no ids yet.
    """
    if not _is_list(findings) or not _is_list(earlier):
        raise ValueError("match_earlier needs a list of findings and a list of earlier rounds.")
    rounds = sorted((_checked_round(entry) for entry in earlier), key=lambda entry: -entry["round"])
    numbers = [entry["round"] for entry in rounds]
    if len(set(numbers)) != len(numbers):
        raise ValueError("An earlier round is listed twice.")
    previous = rounds[0] if rounds else None
    changed = _changed_cells(diff_prev)
    out: list[dict[str, Any]] = []
    for original in findings:
        _check_finding(original)
        finding = {**original, "status": "new", "ref": None, "regression": False, "failed_fixes": 0, "raised_again": 0}
        match = _decided_match(finding, rounds)
        if match is not None:
            kind, then, old = match
            finding["ref"] = old["id"]
            if kind == "keep":
                finding["status"] = "settled"
                between = {
                    entry["round"]
                    for entry in rounds
                    if entry["round"] > then
                    for other in entry["doc"]["findings"]
                    if other.get("ref") == old["id"] and other["status"] == "settled"
                }
                finding["raised_again"] = len(between) + 1
            else:
                finding["status"] = "reopened"
                before = old.get("failed_fixes", 0) if old["status"] == "reopened" else 0
                finding["failed_fixes"] = (before if isinstance(before, int) else 0) + 1
        if finding["status"] != "settled" and previous is not None:
            if finding["severity"] == "nit" and CLASSES[finding["class"]]["promotes"]:
                if any(
                    other["status"] != "settled" and _same_issue(other, finding)
                    for other in previous["doc"]["findings"]
                ):
                    finding["severity"] = "major"
            finding["regression"] = (
                finding["status"] == "new"
                and finding["severity"] in BLOCKING_SEVERITIES
                and finding["key"]["type"] == "cells"
                and changed is not None
                and previous["doc"]["lenses"].get(CLASSES[finding["class"]]["lens"]) == "completed"
                and _overlap(finding["key"]["value"], changed)
            )
        finding["blocking"] = finding["severity"] in BLOCKING_SEVERITIES and finding["status"] != "settled"
        out.append(finding)
    return out


def _decided_match(
    finding: Mapping[str, Any], rounds: Sequence[Mapping[str, Any]]
) -> tuple[str, int, Mapping[str, Any]] | None:
    for entry in rounds:
        for old in entry["doc"]["findings"]:
            kind = entry["kinds"].get(old["id"])
            same = _same_issue(old, finding) or (kind == "keep" and _same_place_renamed(old, finding))
            if kind not in ("keep", "fix") or not same:
                continue
            if kind == "keep" and not _keep_covers(old, finding, old["id"] in entry["words"]):
                continue
            return kind, entry["round"], old
    return None


def _same_place_renamed(old: Mapping[str, Any], finding: Mapping[str, Any]) -> bool:
    """Whether a finding is a kept one raised again at the same place under the catch-all class, or the reverse.

    One reader calls two shapes that meet a touch; the next files the same meeting under the
    catch-all class. The place is the same, so a keep of the first covers the second. Only the catch-all class is matched this way: two named classes at one place
    (a touch and a text touch, say) are two issues.
    """
    if "other-break" not in (old["class"], finding["class"]) or old["class"] == finding["class"]:
        return False
    if old["key"]["type"] != "cells" or finding["key"]["type"] != "cells":
        return False
    return regions_match(old["key"]["value"], finding["key"]["value"], size_guard=True)


def _keep_covers(old: Mapping[str, Any], finding: Mapping[str, Any], user_words: bool) -> bool:
    """Whether a keep settles a later finding: it was kept on the user's words, or it was at least as severe then."""
    return user_words or SEVERITIES.index(old["severity"]) <= SEVERITIES.index(finding["severity"])


def _changed_cells(diff_prev: Any) -> str | None:
    if diff_prev is None:
        return None
    if not isinstance(diff_prev, Mapping):
        raise ValueError("'diff_prev' is the object a pack event stores, or null.")
    changed = diff_prev.get("changed_cells")
    if changed is None:
        return None
    parse_cells(changed)
    return changed


def _overlap(a: str, b: str) -> bool:
    """Whether two regions share at least one cell."""
    a0, a1, a2, a3 = parse_cells(a)
    b0, b1, b2, b3 = parse_cells(b)
    return a0 <= b2 and b0 <= a2 and a1 <= b3 and b1 <= a3


@_shape_guard
def number_findings(findings: Sequence[Mapping[str, Any]], round_no: int) -> list[dict[str, Any]]:
    """Sort findings (blocker, major, nit; then class; then key) and give them ids ``f<round>.<k>``."""
    if not isinstance(round_no, int) or isinstance(round_no, bool) or round_no < 1:
        raise ValueError(f"A round number is a whole number from 1; got {_short(round_no)}")
    if not _is_list(findings):
        raise ValueError("number_findings needs a list of findings.")
    for finding in findings:
        _check_finding(finding)

    def order(finding: Mapping[str, Any]) -> tuple[Any, ...]:
        key = finding["key"]
        place = parse_cells(key["value"]) if key["type"] == "cells" else (0, 0, 0, 0)
        row_first = (place[1], place[0], place[3], place[2])
        return (
            SEVERITIES.index(finding["severity"]),
            finding["class"],
            key["type"],
            row_first,
            key["value"],
            finding.get("rule") or "",
        )

    ordered = sorted(findings, key=order)
    return [{**finding, "id": f"f{round_no}.{k}"} for k, finding in enumerate(ordered, start=1)]


@_shape_guard
def finding_counts(findings: Sequence[Mapping[str, Any]]) -> dict[str, int]:
    """The counts a ``merge`` event stores.

    ``blocker``, ``major`` and ``nit`` count the findings that are not settled, so ``blocker``
    plus ``major`` is the number that blocks. ``settled`` and ``reopened`` count by status,
    ``regressions`` counts findings flagged as one, and ``stuck`` counts blocking findings
    that were fixed twice and raised again.
    """
    for finding in findings:
        _check_finding(finding)
    counts = {severity: 0 for severity in SEVERITIES}
    counts.update(settled=0, reopened=0, regressions=0, stuck=0)
    for finding in findings:
        settled = finding["status"] == "settled"
        if settled:
            counts["settled"] += 1
        else:
            counts[finding["severity"]] += 1
        counts["reopened"] += finding["status"] == "reopened"
        counts["regressions"] += finding.get("regression") is True
        fixes = finding.get("failed_fixes", 0)
        counts["stuck"] += (
            not settled
            and finding["severity"] in BLOCKING_SEVERITIES
            and finding["status"] == "reopened"
            and isinstance(fixes, int)
            and fixes >= STUCK_FIXES
        )
    return counts


# ---------------------------------------------------------------------------------------------
# The rest of the record
# ---------------------------------------------------------------------------------------------


@_shape_guard
def eye_results(
    readers: Sequence[Mapping[str, Any]],
    facts: Mapping[str, Any],
    findings: Sequence[Mapping[str, Any]] = (),
) -> dict[str, str]:
    """``pass``, ``fail`` or ``not_judged`` for each eye rule the round can speak to.

    - the rule citing ``intent.first`` passes when the first read passes;
    - the rule citing ``intent.broken`` passes when the brief reader gives cells for the break;
    - the rule citing ``intent.motif`` passes when no appearance has ``no job`` (none at all passes);
    - the rule citing ``intent.outside`` passes when the brief reader gives cells for it;
    - the stage rule passes when nothing required is absent, no unlisted text or object was
      found, and ``findings`` holds no ``text-wrong`` finding;
    - any other project rule passes on ``none_found`` and is not judged on ``cannot tell``.

    A rule whose reader did not run, or whose intent row the spec lacks, is ``not_judged``.
    """
    rows, facts = _checked_readers(readers), _checked_facts(facts)
    _, brief = _one_reply(rows, "brief")
    results: dict[str, str] = {}

    def judge(rule: str | None, verdict: bool | None) -> None:
        if rule and rule not in results:
            results[rule] = "not_judged" if verdict is None else ("pass" if verdict else "fail")

    if facts["stage_rule"]:
        wrong = any(finding["class"] == "text-wrong" for finding in findings)
        clean_stage = None
        if brief is not None:
            clean_stage = ABSENT not in brief["required"].values() and not any(
                extra["kind"] in ("text", "object") for extra in brief["extra"]
            )
        judge(facts["stage_rule"], False if wrong and clean_stage is not None else clean_stage)
    rules = facts["intent_rules"]
    judge(rules.get("first"), first_read(rows, facts)["pass"])
    answers: dict[str, bool | None] = {"broken": None, "motif": None, "outside": None}
    if brief is not None:
        if "broken" in brief:
            answers["broken"] = brief["broken"]["declared"] != NOT_VISIBLE
        if "motif" in brief:
            answers["motif"] = all(entry["job"] != NO_JOB for entry in brief["motif"])
        if "outside" in brief:
            answers["outside"] = brief["outside"]["cells"] != ABSENT
    for key, verdict in answers.items():
        judge(rules.get(key), verdict)
    for rule in facts["project_rules"]:
        answer = brief["rules"].get(rule) if brief is not None else None
        judge(rule, None if answer is None or answer["cells"] == CANNOT_TELL else answer["cells"] == NONE_FOUND)
    return results


@_shape_guard
def counters(readers: Sequence[Mapping[str, Any]], round_1: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Counts that are printed beside round 1 and never scored.

    ``things_median`` (things per cold reader), ``effects_total``, ``swap`` (elements that
    would be redrawn for another subject), ``type_faces`` and ``type_sizes``. A count is None
    when its reader did not run. ``round_1`` is the ``counters`` of round 1's findings record;
    leave it out in round 1.
    """
    rows = _checked_readers(readers)
    things = [len(reply["things"]) for _, reply in _replies(rows, "cold")]
    _, structure = _one_reply(rows, "structure")
    _, brief = _one_reply(rows, "brief")
    median = statistics.median(things) if things else None
    now = {
        "things_median": int(median) if median is not None and float(median).is_integer() else median,
        "effects_total": sum(structure["effects"].values()) if structure is not None else None,
        "swap": len(brief["swap"]) if brief is not None else None,
        "type_faces": structure["type"]["faces"] if structure is not None else None,
        "type_sizes": len(structure["type"]["sizes"]) if structure is not None else None,
    }
    base = round_1 if round_1 is not None else now
    if not isinstance(base, Mapping):
        raise ValueError("'round_1' is the counters object of round 1.")
    return {**now, "round_1": {key: base.get(key) for key in ("things_median", "effects_total", "swap")}}


@_shape_guard
def printed_answers(readers: Sequence[Mapping[str, Any]], facts: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Answers that are never findings and are always printed in the report.

    Returns ``{"thumb_text": [{"pid", "words"}], "things": [{"pid", "count"}], "swap": [...],
    "type": {...} | None, "effects": {...} | None, "single_reports": [{"class", "pid",
    "cells", "said"}], "declared_reports": [{"cells", "said", "witnesses"}]}``.
    ``single_reports`` are things one cold reader alone saw doing no job or could not name:
    one reader is not enough to raise them. ``declared_reports`` (given ``facts``) are things
    two or more cold readers saw doing no job at a place where the brief reader located the
    motif or a required object; they are printed and not raised.
    """
    rows = _checked_readers(readers)
    declared = _two_witness_groups(rows, _checked_facts(facts), declared=True) if facts is not None else []
    cold = _replies(rows, "cold")
    _, structure = _one_reply(rows, "structure")
    _, brief = _one_reply(rows, "brief")
    kind = None
    if structure is not None:
        kind = {key: structure["type"][key] for key in ("faces", "weights", "longest_line_chars", "longest_line_start")}
        kind["sizes"] = [dict(entry) for entry in structure["type"]["sizes"]]
    single = [
        {"class": name, "pid": member["reader"], "cells": member["cells"], "said": member["said"]}
        for name, group in _located_groups(rows)
        if group["witnesses"] < 2
        for member in group["members"]
    ]
    return {
        "thumb_text": [{"pid": pid, "words": list(reply["thumb_text"])} for pid, reply in cold],
        "things": [{"pid": pid, "count": len(reply["things"])} for pid, reply in cold],
        "swap": [dict(entry) for entry in brief["swap"]] if brief is not None else [],
        "type": kind,
        "effects": dict(structure["effects"]) if structure is not None else None,
        "single_reports": single,
        "declared_reports": [
            {
                "cells": group["cells"],
                "said": _unique(member["said"] for member in group["members"]),
                "witnesses": group["witnesses"],
            }
            for _, group in declared
        ],
    }


# ---------------------------------------------------------------------------------------------
# All of it in one call
# ---------------------------------------------------------------------------------------------


@_shape_guard
def build_findings(
    readers: Sequence[Mapping[str, Any]],
    facts: Mapping[str, Any],
    *,
    target: str,
    round_no: int,
    png_sha256: str,
    spec_hash: str,
    render: str | Path | None = None,
    round_dir: str | Path | None = None,
    gate: Mapping[str, Any] | None = None,
    earlier: Sequence[Mapping[str, Any]] = (),
    diff_prev: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """The whole findings record of one round (``findings.json``), from its readers.

    ``readers``: one dict per packet of the round with ``pid``, ``lens``, ``instance`` and what
    ``check_reply`` returned (``status``, ``error``, ``reply``, ``ignored_keys``,
    ``outside_packet``, ``truncated``). ``facts``: what ``round_facts`` returned when the round
    was opened. ``render`` is the round's PNG and ``round_dir`` its folder (``.../round-02``);
    both are needed only when a place has to be measured, and the crop is then written to
    ``<round_dir>/crops/<finding id>.png``. ``gate``, ``earlier`` and ``diff_prev`` are as in
    ``reader_rows`` and ``match_earlier``.

    The record holds no time, so the same inputs give the same record. ``blocking`` and
    ``clean`` are decided here, once: a round is clean when all three lenses ran and nothing
    blocks. Nothing a later decision says can make a round clean.
    """
    rows, facts = _checked_readers(readers), _checked_facts(facts)
    for name, value in (("target", target), ("png_sha256", png_sha256), ("spec_hash", spec_hash)):
        if not isinstance(value, str) or not value:
            raise ValueError(f"build_findings needs '{name}' as text.")
    if not isinstance(round_no, int) or isinstance(round_no, bool) or round_no < 1:
        raise ValueError(f"A round number is a whole number from 1; got {_short(round_no)}")
    places = to_measure(rows)
    measured: dict[str, dict[str, Any]] = {}
    crops: dict[str, Path] = {}
    if places:
        if render is None or round_dir is None:
            raise ValueError("Readers reported text they could not read: pass 'render' and 'round_dir' to measure it.")
        for place in places:
            crops[place] = Path(round_dir) / "crops" / f"{place.replace(':', '-')}.png"
            measured[place] = measure_crop(render, place, crops[place])

    earlier_rounds = [_checked_round(entry) for entry in earlier]
    if any(entry["round"] >= round_no for entry in earlier_rounds):
        raise ValueError(f"Every earlier round must come before round {round_no}.")
    found = derive_findings(rows, facts, measured=measured)
    found = number_findings(match_earlier(found, earlier, diff_prev=diff_prev), round_no)
    for finding in found:
        place = finding["key"]["value"]
        if finding["class"] == "unreadable-text" and finding["measured"] is not None and place in crops:
            named = crops[place].with_name(f"{finding['id']}.png")
            os.replace(crops.pop(place), named)
            finding["measured"] = {**finding["measured"], "crop": f"{Path(round_dir).name}/crops/{named.name}"}
    for left_over in crops.values():
        left_over.unlink(missing_ok=True)

    lenses = lens_status(rows)
    blocking = sum(finding["blocking"] for finding in found)
    first = next((entry["doc"] for entry in earlier_rounds if entry["round"] == 1), None)
    base = first.get("counters") if first is not None else None
    return {
        "schema": SCHEMA,
        "target": target,
        "round": round_no,
        "png_sha256": png_sha256,
        "spec_hash": spec_hash,
        "reviewers": reader_rows(rows, gate),
        "lenses": lenses,
        "first_read": first_read(rows, facts),
        "counters": counters(rows, base if isinstance(base, Mapping) else None),
        "printed": printed_answers(rows, facts),
        "eye_results": eye_results(rows, facts, found),
        "findings": found,
        "counts": finding_counts(found),
        "blocking": blocking,
        "clean": all(status == "completed" for status in lenses.values()) and blocking == 0,
    }


# ---------------------------------------------------------------------------------------------
# The report
# ---------------------------------------------------------------------------------------------


@_shape_guard
def render_report(findings: Mapping[str, Any], decisions: Mapping[str, Any] | None = None) -> str:
    """The text of ``report.md`` for one round, from its findings record.

    Sections, in this order: the title; Reviewer status; First read; Counters; Findings;
    Settled and raised again; Eye rules. With ``decisions`` (the accepted decisions record of
    the round) two more follow: Decisions; Kept on the user's words. The same inputs give
    the same text. Reviewer text is printed in quotes on one line and decides nothing.
    """
    doc = _checked_doc(findings)
    found = doc["findings"]
    lines = [
        f"# Review of {_md(doc.get('target'))}, round {doc['round']}",
        "",
        f"Render {_md(str(doc.get('png_sha256'))[:12])}. Spec {_md(str(doc.get('spec_hash'))[:12])}. "
        + (
            "All three lenses ran and nothing blocks: this round is clean."
            if doc.get("clean") is True
            else f"This round is not clean: {doc.get('blocking', 0)} blocking."
        ),
        "",
        "## Reviewer status",
        "",
        "| reviewer | status | error |",
        "|---|---|---|",
    ]
    for row in doc.get("reviewers", []):
        name = row.get("reviewer") or f"{row.get('lens')} {row.get('instance')} ({row.get('pid')})"
        notes = [_md(row["error"])] if row.get("error") else []
        if row.get("reviewer") == "measure":
            notes.append(f"not measured: {row.get('not_measured', 0)}, not applicable: {row.get('not_applicable', 0)}")
        if row.get("ignored_keys"):
            notes.append("keys not asked for: " + ", ".join(_md(key) for key in row["ignored_keys"]))
        if row.get("outside_packet"):
            notes.append("opened outside the packet: " + ", ".join(_md(key) for key in row["outside_packet"]))
        if row.get("truncated"):
            notes.append("a list was longer than its limit and was cut")
        lines.append(f"| {_md(name)} | {_md(row.get('status'))} | {'; '.join(notes)} |")
    lines += ["", "Lenses: " + ", ".join(f"{lens} {doc['lenses'][lens]}" for lens in IMAGE_LENSES) + "."]

    read = doc.get("first_read") or {}
    printed = doc.get("printed") or {}
    words = {entry.get("pid"): entry.get("words", []) for entry in printed.get("thumb_text", [])}
    lines += ["", "## First read", ""]
    for entry in read.get("reads", []):
        first = entry["first"]
        note = " (wider than 16 cells: counts as no match)" if entry.get("first_too_wide") else ""
        order = ", ".join(f"{_q(step['name'])} {step['cells']}" for step in entry.get("order", [])) or "nothing"
        seen = ", ".join(_q(word) for word in words.get(entry.get("pid"), [])) or "none"
        lines += [
            f"- Reader {_md(entry.get('pid'))}",
            f"  - gist: {_q(entry.get('gist'))}",
            f"  - audience: {_q(entry.get('audience'))}",
            f"  - action: {_q(entry.get('action'))}",
            f"  - first: {_q(first['name'])} {first['cells']}{note}",
            f"  - then: {order}",
            f"  - words read in the small image: {seen}",
        ]
    if not read.get("reads"):
        lines.append("- No cold reader completed.")
    verdict = {
        True: "The first read passes.",
        False: "The first read does not pass.",
        None: "The first read was not judged.",
    }
    focal = read.get("focal")
    lines += [
        "",
        f"- essay.brief: {_q(read.get('brief')) if read.get('brief') else 'not given'}",
        f"- intent.first: {_q(read.get('intent_first')) if read.get('intent_first') else 'not given'}",
        f"- focal cells, from the brief reader: {_md(focal) if focal else 'not located'}",
        f"- {read.get('matched', 0)} of {read.get('readers', 0)} matched. {verdict[read.get('pass')]}",
    ]

    count = doc.get("counters") or {}
    base = count.get("round_1") or {}
    names = {
        "things_median": "things per cold reader (median)",
        "effects_total": "effects in the whole image",
        "swap": "elements to redraw for another subject",
        "type_faces": "typefaces",
        "type_sizes": "type sizes",
    }
    lines += [
        "",
        "## Counters",
        "",
        "Printed for comparison. Never scored.",
        "",
        "| counter | this round | round 1 |",
        "|---|---|---|",
    ]
    lines += [
        f"| {label} | {_shown(count.get(key))} | {_shown(base.get(key)) if key in base else ''} |"
        for key, label in names.items()
    ]
    lines.append("")
    if printed.get("things"):
        lines.append("- things per reader: " + ", ".join(f"{_md(e['pid'])} {e['count']}" for e in printed["things"]))
    if printed.get("effects"):
        lines.append("- effects: " + ", ".join(f"{_md(key)} {value}" for key, value in printed["effects"].items()))
    if printed.get("type"):
        kind = printed["type"]
        sizes = ", ".join(f"{_q(size['sample'])} {size['cells']}" for size in kind.get("sizes", [])) or "none"
        lines.append(
            f"- type: {kind.get('faces')} faces, {kind.get('weights')} weights; sizes, largest first: {sizes}; "
            f"longest line {kind.get('longest_line_chars')} characters, starting {_q(kind.get('longest_line_start'))}"
        )
    swaps = ", ".join(f"{_q(entry['name'])} {entry['cells']}" for entry in printed.get("swap", []))
    lines.append(f"- to redraw for another subject: {swaps or 'nothing listed'}")

    lines += ["", "## Findings", ""]
    if not found:
        lines.append("No findings.")
    for severity in SEVERITIES:
        group = [finding for finding in found if finding["severity"] == severity]
        if not group:
            continue
        lines += [f"### {severity.capitalize()}", ""]
        for finding in group:
            flags = [finding["status"]]
            flags += [f"matches {finding['ref']}"] if finding.get("ref") else []
            flags += ["came with the last change"] if finding.get("regression") else []
            flags += ["blocks"] if finding.get("blocking") else []
            sources = ", ".join(f"{_md(s.get('pid'))} {_md(s.get('field'))}" for s in finding.get("sources", []))
            lines += [
                f"- **{finding['id']}** {finding['class']} ({', '.join(flags)})",
                f"  - cells: {finding.get('cells') or 'none'}; rule: {_md(finding.get('rule')) if finding.get('rule') else 'none'}; "
                f"witnesses: {finding.get('witnesses')}",
                f"  - observed: {_md(finding.get('observed'))}",
                f"  - expected: {_md(finding.get('expected'))}",
                f"  - measured: {_measured(finding.get('measured'))}",
                f"  - sources: {sources or 'none'}",
            ]
        lines.append("")
    single = printed.get("single_reports") or []
    if single:
        lines += ["Seen by one reader only, so not raised:", ""]
        lines += [
            f"- {entry['class']} at {entry['cells']}: {_q(entry['said'])} (reader {_md(entry['pid'])})"
            for entry in single
        ]
        lines.append("")
    told = printed.get("declared_reports") or []
    if told:
        lines += ["Seen doing no job by cold readers, at a place the brief gives a job, so not raised:", ""]
        lines += [
            f"- {entry['cells']}: {', '.join(_q(said) for said in entry.get('said', []))} "
            f"({entry.get('witnesses')} readers)"
            for entry in told
        ]
        lines.append("")
    if lines[-1] == "":
        lines.pop()

    lines += ["", "## Settled and raised again", ""]
    settled = [finding for finding in found if finding["status"] == "settled"]
    if settled:
        lines += ["| id | the keep it matched | rounds raised since |", "|---|---|---|"]
        lines += [f"| {f['id']} | {_md(f.get('ref'))} | {f.get('raised_again', 0)} |" for f in settled]
    else:
        lines.append("None.")

    lines += ["", "## Eye rules", ""]
    results = doc.get("eye_results") or {}
    if results:
        filed: dict[str, list[str]] = {}
        for finding in found:
            if finding.get("rule") and finding["status"] != "settled":
                filed.setdefault(finding["rule"], []).append(finding["id"])
        lines += ["| rule | result | findings filed under it |", "|---|---|---|"]
        lines += [
            f"| {_md(rule)} | {_md(str(result).replace('_', ' '))} | {', '.join(filed.get(rule, [])) or 'none'} |"
            for rule, result in results.items()
        ]
        if any(result == "pass" and filed.get(rule) for rule, result in results.items()):
            lines += ["", "A rule can pass and still have findings filed under it: read them."]
    else:
        lines.append("None.")

    if decisions is not None:
        lines += _decision_lines(doc, decisions)
    return "\n".join(lines) + "\n"


def _decision_lines(doc: Mapping[str, Any], decisions: Mapping[str, Any]) -> list[str]:
    entries = decisions.get("decisions") if isinstance(decisions, Mapping) else None
    if not isinstance(entries, Mapping):
        raise ValueError("render_report needs the accepted decisions record, or None.")
    by_id = {finding["id"]: finding for finding in doc["findings"]}
    lines = ["", "## Decisions", ""]
    match = decisions.get("purpose_match")
    if match is not None:
        lines += [
            "The author says the cold readers' gist "
            + ("matches the brief." if match else "does not match the brief. This round is not clean."),
            "",
        ]
    says = {"fix": "change", "keep": "reason", "ask": "question"}
    if entries:
        lines += ["| id | decision | what the author wrote |", "|---|---|---|"]
    else:
        lines.append("No decisions.")
    kept: list[str] = []
    for item in sorted(entries, key=_id_order):
        entry = entries[item]
        kind = entry["decision"]
        text = _md(entry.get(says[kind]))
        if kind == "fix" and entry.get("cells"):
            text += f" (cells {_md(entry['cells'])})"
        lines.append(f"| {_md(item)} | {_md(kind)} | {text} |")
        if kind == "keep" and entry.get("user_words"):
            finding = by_id.get(item, {})
            kept.append(
                f"| {_md(item)} | {_md(finding.get('severity'))} | {_md(finding.get('class'))} | {_q(entry['user_words'])} |"
            )
    lines += ["", "## Kept on the user's words", ""]
    if kept:
        lines += ["| id | severity | class | the user's words |", "|---|---|---|---|", *kept]
    else:
        lines.append("None.")
    return lines


def _id_order(item: str) -> tuple[int, int, int, str]:
    head, _, tail = item[1:].partition(".") if item.startswith("f") else ("", "", "")
    if head.isdigit() and tail.isdigit():
        return 0, int(head), int(tail), item
    return 1, 0, 0, item


def _measured(measured: Any) -> str:
    if not isinstance(measured, Mapping):
        return "nothing"
    parts = []
    if _is_number(measured.get("contrast")):
        parts.append(f"contrast {measured['contrast']:g} to 1")
    if isinstance(measured.get("colours"), list) and measured["colours"]:
        parts.append("between " + " and ".join(_md(colour) for colour in measured["colours"]))
    if measured.get("crop"):
        parts.append(f"crop {_md(measured['crop'])}")
    return ", ".join(parts) or "nothing"


# ---------------------------------------------------------------------------------------------
# The author's decisions
# ---------------------------------------------------------------------------------------------

# How a problem in a decisions file ends the command.
UNREADABLE = 2  # the file cannot be read as a decisions file
RULE_BROKEN = 1  # the file was read, and a rule is broken


@_shape_guard
def validate_decisions(decisions: Any, findings: Mapping[str, Any]) -> dict[str, Any]:
    """Check the author's decisions file against the findings record of the latest merged round.

    ``decisions`` is the parsed file, whatever it holds; it never makes this function raise.
    ``findings`` is the findings record; a malformed record is a ValueError.

    Returns::

        {"ok": bool,
         "exit": 0 | 1 | 2,          # the worst problem: 2 unreadable, 1 a rule is broken
         "errors": [{"id": "f2.1" | None, "error": "<one sentence>", "exit": 1 | 2}],
         "decisions": {"round", "purpose_match"?, "decisions": {id: {...}}} | None,
         "counts": {"fix": 2, "keep": 1, "ask": 0},
         "purpose_match": True | False | None,
         "ignored_keys": ["f2.1.note"]}

    ``decisions`` in the result is the canonical record to store, and is None unless ``ok``.
    It holds only the keys a decision uses: ``change`` and ``cells`` for a fix, ``reason`` and
    ``user_words`` for a keep, ``question`` for an ask.

    Exit 2: not an object; ``round`` is not this round; an id that is not a finding (other
    than ``purpose``); an unknown ``decision``; a ``severity`` key anywhere; a wrong type.

    Exit 1: a blocking finding has no entry; an entry for a settled finding; a fix whose
    ``change`` is under 10 characters; a keep without ``reason``; a keep of a blocker, a major
    or a class that always needs them without ``user_words``; a keep of ``purpose``; an ask
    whose ``question`` does not end in ``?``; ``purpose_match`` missing although the cold lens
    ran; ``purpose_match`` false without a ``purpose`` entry that is a fix or an ask.
    """
    doc = _checked_doc(findings)
    errors: list[dict[str, Any]] = []
    ignored: list[str] = []

    def problem(item: str | None, error: str, kind: int) -> None:
        errors.append({"id": item, "error": error, "exit": kind})

    def done(record: dict[str, Any] | None, counts: dict[str, int], match: bool | None) -> dict[str, Any]:
        worst = max((error["exit"] for error in errors), default=0)
        return {
            "ok": worst == 0,
            "exit": worst,
            "errors": errors,
            "decisions": record if worst == 0 else None,
            "counts": counts,
            "purpose_match": match,
            "ignored_keys": ignored,
        }

    counts = {kind: 0 for kind in DECISIONS}
    if not isinstance(decisions, Mapping):
        problem(None, "The decisions file is not one JSON object.", UNREADABLE)
        return done(None, counts, None)
    regrade = "Remove the 'severity' key. Nobody regrades a finding."
    if _has_key({key: value for key, value in decisions.items() if key != "decisions"}, "severity"):
        problem(None, regrade, UNREADABLE)
    number = decisions.get("round")
    if not isinstance(number, int) or isinstance(number, bool) or number != doc["round"]:
        problem(None, f"'round' must be {doc['round']}, the latest merged round; got {_short(number)}.", UNREADABLE)
    match = decisions.get("purpose_match")
    if match is not None and not isinstance(match, bool):
        problem(None, "'purpose_match' must be true or false.", UNREADABLE)
        match = None
    entries = decisions.get("decisions")
    if not isinstance(entries, Mapping):
        problem(None, "'decisions' must be an object of finding id to decision.", UNREADABLE)
        return done(None, counts, match)
    ignored += [key for key in decisions if key not in ("round", "purpose_match", "decisions")]

    by_id = {finding["id"]: finding for finding in doc["findings"]}
    record: dict[str, Any] = {}
    for item, entry in entries.items():
        if not isinstance(item, str) or (item != PURPOSE_ID and item not in by_id):
            problem(str(item), f"{_short(item)} is not a finding of round {doc['round']}.", UNREADABLE)
            continue
        if not isinstance(entry, Mapping):
            problem(item, "The entry must be an object with a 'decision'.", UNREADABLE)
            continue
        if _has_key(entry, "severity"):
            problem(item, regrade, UNREADABLE)
        kind = entry.get("decision")
        if kind not in DECISIONS:
            problem(item, f"'decision' must be one of: {', '.join(DECISIONS)}; got {_short(kind)}.", UNREADABLE)
            continue
        fields = {"fix": ("change", "cells"), "keep": ("reason", "user_words"), "ask": ("question",)}[kind]
        clean: dict[str, Any] = {"decision": kind}
        typed = True
        for field in fields:
            value = entry.get(field)
            if value is None:
                continue
            if not isinstance(value, str):
                problem(item, f"'{field}' must be text.", UNREADABLE)
                typed = False
            elif len(value) > MAX_DECISION_CHARS:
                problem(item, f"'{field}' is longer than {MAX_DECISION_CHARS} characters.", RULE_BROKEN)
                typed = False
            elif not _is_text(value):
                problem(item, f"'{field}' holds a character that is not valid text.", UNREADABLE)
                typed = False
            elif value.strip():
                clean[field] = value.strip()
        ignored += [f"{item}.{key}" for key in entry if key != "decision" and key not in fields and key != "severity"]
        if not typed:
            continue
        counts[kind] += 1
        record[item] = clean
        finding = by_id.get(item)
        if finding is not None and finding["status"] == "settled":
            problem(
                item,
                "This finding is settled by an earlier keep. No decision is taken for it; remove the entry.",
                RULE_BROKEN,
            )
        if kind == "fix":
            if len(clean.get("change", "")) < MIN_CHANGE_CHARS:
                problem(
                    item,
                    f"A fix needs 'change': what will change, in at least {MIN_CHANGE_CHARS} characters.",
                    RULE_BROKEN,
                )
            if "cells" in clean and not _is_cells(clean["cells"]):
                problem(item, "'cells' must be a cell such as C2 or a rectangle such as C2:E4.", RULE_BROKEN)
        elif kind == "keep":
            if item == PURPOSE_ID:
                problem(item, "A purpose mismatch cannot be kept. Use fix or ask.", RULE_BROKEN)
                continue
            if "reason" not in clean:
                problem(item, "A keep needs 'reason'.", RULE_BROKEN)
            if "user_words" not in clean and keep_needs_user_words(finding):
                problem(
                    item,
                    f"Keeping a {finding['severity']} {finding['class']} finding needs 'user_words': the user's own words, quoted.",
                    RULE_BROKEN,
                )
        elif not clean.get("question", "").endswith("?"):
            problem(item, "An ask needs 'question': one sentence that ends in '?'.", RULE_BROKEN)

    for finding in doc["findings"]:
        if finding.get("blocking") is True and finding["status"] != "settled" and finding["id"] not in entries:
            problem(
                finding["id"], f"This {finding['severity']} finding has no decision. Add fix, keep or ask.", RULE_BROKEN
            )
    purpose = record.get(PURPOSE_ID)
    if match is None and doc["lenses"]["cold"] == "completed" and decisions.get("purpose_match") is None:
        problem(
            None,
            "'purpose_match' is missing. Compare the cold readers' gist with essay.brief and set it to true or false.",
            RULE_BROKEN,
        )
    if match is False and (purpose is None or purpose["decision"] not in ("fix", "ask")):
        problem(PURPOSE_ID, "'purpose_match' is false: add a 'purpose' entry that is a fix or an ask.", RULE_BROKEN)
    if match is not False and PURPOSE_ID in entries:
        problem(PURPOSE_ID, "A 'purpose' entry is only taken when 'purpose_match' is false.", RULE_BROKEN)

    canonical: dict[str, Any] = {"round": doc["round"]}
    if match is not None:
        canonical["purpose_match"] = match
    canonical["decisions"] = {item: record[item] for item in sorted(record, key=_id_order)}
    return done(canonical, counts, match)


@_shape_guard
def keep_needs_user_words(finding: Mapping[str, Any]) -> bool:
    """Whether keeping this finding needs the user's own words: a blocker, a major, or a class that always does."""
    _check_finding(finding)
    rule = CLASSES[finding["class"]]["user_words"]
    return rule in (WORDS_ALWAYS, CANNOT_KEEP) or finding["severity"] in BLOCKING_SEVERITIES


def _has_key(value: Any, name: str, depth: int = 0) -> bool:
    if depth > 8:
        return False
    if isinstance(value, Mapping):
        return name in value or any(_has_key(child, name, depth + 1) for child in value.values())
    if isinstance(value, list):
        return any(_has_key(child, name, depth + 1) for child in value)
    return False


# ---------------------------------------------------------------------------------------------
# The written half: two readings of the spec
# ---------------------------------------------------------------------------------------------

_ROLES = ("ground", "ink", "accent")


@_shape_guard
def compare_spec_reads(a: Mapping[str, Any], b: Mapping[str, Any]) -> dict[str, Any]:
    """Compare two checked ``spec-read`` replies and list what the user has to settle.

    A question is raised when the two readers place the first element differently; list
    different strings to set in type; count different objects, or cannot place one; give a
    different token for ground, ink or accent; count different typefaces or type sizes; or
    when either says the files do not decide one of these. Every item either reader lists as
    undecided is a question, word for word. The two gists are not compared.

    Returns ``{"agreed": bool, "questions": [{"field", "a", "b", "ask"}],
    "gists": {"a": str, "b": str}}``. ``agreed`` is true when there are no questions.
    """
    if not isinstance(a, Mapping) or not isinstance(b, Mapping):
        raise ValueError("compare_spec_reads needs two checked spec-read replies.")
    questions: list[dict[str, Any]] = []

    def ask(field: str, left: Any, right: Any, sentence: str) -> None:
        questions.append({"field": field, "a": left, "b": right, "ask": sentence})

    def said(value: Any) -> str:
        return "nothing the files decide" if value == SPEC_SILENT else str(value)

    first_a, first_b = a["first"]["cells"], b["first"]["cells"]
    if SPEC_SILENT in (first_a, first_b):
        ask("first.cells", first_a, first_b, "The files do not say where the first element sits. Where should it be?")
    elif not regions_match(first_a, first_b):
        ask(
            "first.cells",
            first_a,
            first_b,
            f"The two readers place the first element at {first_a} and {first_b}. Where should it be?",
        )

    text_a, text_b = sorted({normalise_text(s) for s in a["text"]}), sorted({normalise_text(s) for s in b["text"]})
    if text_a != text_b:
        only = sorted(set(text_a) ^ set(text_b))
        ask(
            "text",
            list(a["text"]),
            list(b["text"]),
            f"The two readers list different text to set in type. Only one lists: {', '.join(_quote(s) for s in only)}. "
            "Which strings must appear?",
        )

    objects_a, objects_b = a["objects"], b["objects"]
    names_a, names_b = [entry["name"] for entry in objects_a], [entry["name"] for entry in objects_b]
    if len(objects_a) != len(objects_b):
        ask(
            "objects",
            names_a,
            names_b,
            f"One reader counts {len(objects_a)} objects in the frame and the other {len(objects_b)}. Which objects are in the frame?",
        )
    unplaced = _unique(entry["name"] for entry in (*objects_a, *objects_b) if entry["cells"] == SPEC_SILENT)
    if unplaced:
        ask(
            "objects",
            names_a,
            names_b,
            f"The files do not say where these objects sit: {', '.join(_quote(name) for name in unplaced)}. Where should each be?",
        )

    for role in _ROLES:
        token_a, token_b = a["colours"][role]["token"], b["colours"][role]["token"]
        field = f"colours.{role}.token"
        if SPEC_SILENT in (token_a, token_b):
            ask(field, token_a, token_b, f"The files do not say which colour token is the {role}. Which token is it?")
        elif _token_name(token_a) != _token_name(token_b):
            ask(
                field,
                token_a,
                token_b,
                f"The two readers take the {role} from {_quote(token_a)} and {_quote(token_b)}. Which token is it?",
            )

    for key, noun in (("faces", "typefaces"), ("sizes", "type sizes")):
        count_a, count_b = a["type"][key], b["type"][key]
        if SPEC_SILENT in (count_a, count_b):
            ask(f"type.{key}", count_a, count_b, f"The files do not say how many {noun} to use. How many?")
        elif count_a != count_b:
            ask(
                f"type.{key}",
                count_a,
                count_b,
                f"The two readers count {said(count_a)} and {said(count_b)} {noun}. How many should there be?",
            )

    open_items: dict[str, dict[str, Any]] = {}
    for side, reply in (("a", a), ("b", b)):
        for item in reply["undecided"]:
            entry = open_items.setdefault(normalise_text(item), {"a": None, "b": None})
            entry[side] = entry[side] or item
    for entry in open_items.values():
        ask(
            "undecided",
            entry["a"],
            entry["b"],
            f"A reader would have to decide this alone: {_quote(entry['a'] or entry['b'])}. What should it be?",
        )

    return {"agreed": not questions, "questions": questions, "gists": {"a": a["gist"], "b": b["gist"]}}


def _token_name(token: str) -> str:
    return normalise_text(token).strip("`'\" ")


@_shape_guard
def render_spec_read(result: Mapping[str, Any], spec_hash: str = "") -> str:
    """The text of ``spec-read.md``: both gists side by side, then every question for the user."""
    if not isinstance(result, Mapping) or not _is_list(result.get("questions")):
        raise ValueError("render_spec_read needs what compare_spec_reads returned.")
    lines = ["# Two readings of the spec" + (f" {_md(str(spec_hash)[:12])}" if spec_hash else ""), ""]
    lines += [
        "Two readers were given the three spec files and nothing else. Each wrote down the image the files call for.",
        "",
        "## What each reader says the files call for",
        "",
        f"- Reader a: {_q(result['gists']['a'])}",
        f"- Reader b: {_q(result['gists']['b'])}",
        "",
        "## Questions for the user",
        "",
    ]
    if not result["questions"]:
        lines.append("None. The two readings agree, and neither reader had to decide anything alone.")
    for number, question in enumerate(result["questions"], start=1):
        lines += [
            f"{number}. {_md(question['ask'])}",
            f"   - field: {_md(question['field'])}",
            f"   - reader a: {_answer(question['a'])}",
            f"   - reader b: {_answer(question['b'])}",
        ]
    return "\n".join(lines) + "\n"


def _answer(value: Any) -> str:
    if value is None:
        return "did not list it"
    return _md(json.dumps(value, ensure_ascii=False))


# ---------------------------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------------------------


def _is_text(value: str) -> bool:
    """Whether a string can be stored as UTF-8 (a lone half of a surrogate pair cannot)."""
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _is_list(value: Any) -> bool:
    return isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray))


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _is_cells(value: Any) -> bool:
    try:
        return cells_count(value) > 0
    except ValueError:
        return False


def _strings(value: Any) -> list[str]:
    return [entry for entry in value if isinstance(entry, str)] if _is_list(value) else []


def _unique(values: Any) -> list[Any]:
    seen: list[Any] = []
    for value in values:
        if value not in seen:
            seen.append(value)
    return seen


def _short(value: Any) -> str:
    text = repr(value)
    return text if len(text) <= 48 else text[:45] + "..."


def _md(value: Any) -> str:
    """Text made safe for one line of the report: one line, with no table bar, code mark, tag or link of its own."""
    text = " ".join(str(value if value is not None else "").split())
    for mark in ("\\", "|", "`", "<", "["):
        text = text.replace(mark, "\\" + mark)
    return text


def _quote(value: Any) -> str:
    """Reviewer or spec text in double quotes on one line."""
    return json.dumps(" ".join(str(value if value is not None else "").split()), ensure_ascii=False)


def _q(value: Any) -> str:
    """Quoted text, made safe for the report."""
    return _md(_quote(value))


def _shown(value: Any) -> str:
    return "not counted" if value is None else f"{value:g}" if _is_number(value) else _md(value)
