"""The review loop: rounds of fresh reviewers over one render, until a stated stop rule.

Five verbs sit behind ``dstack_cli.py review``. Each prints one JSON object and returns an exit
code: 0 (done), 1 (a check failed, or the state of the loop refuses the verb) or 2 (the input
cannot be used, or a stored file no longer matches the log).

- ``review_pack`` runs the measured gate on a render and, when it passes, opens a round: one
  sanitised copy of the render and five packet folders, one per reviewer.
- ``review_merge`` checks the replies the harness saved and writes the round's findings.
- ``review_resolve`` records the author's decision on each finding, or the user's answer to a stop.
- ``review_status`` reads the state and says what to do next. It never writes.
- ``review_spec`` has two readers describe the image the spec calls for, before any render exists.

The loop lives in ``<project>/.essay/reviews/<target>/``. Its one state file is ``log.jsonl``:
one event per line, each line carrying the sha256 of the line before it. Everything else is
worked out from the log on every call by ``loop_state``, which reads no file. Files the log
names (the round's image, the merged replies, the findings, the decisions) are stored with
their sha256, so an edit to any of them is noticed.

This module never starts a reviewer. The harness does that, and saves each reply unchanged.
"""

from __future__ import annotations

import functools
import hashlib
import io
import json
import os
import re
import shutil
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, NamedTuple

from PIL import Image

from . import review_findings as rf
from . import review_packets as rp
from .audit import pixel_audit
from .compare import pixel_diff
from .spec import is_approved, load_spec, open_items, spec_check

SCHEMA = 1
LOG_NAME = "log.jsonl"
LOCK_NAME = ".state.lock"
ZERO_HEAD = "0" * 64
TARGET_PATTERN = r"[a-z0-9-]{1,32}"
DEFAULT_TARGET = "main"
DEFAULT_CAP = 5
MIN_CAP = 2
MAX_CAP = 10
DEFAULT_ADD_ROUNDS = 2
ANSWERS: tuple[str, ...] = ("continue", "accept", "back", "spec-change")
EVENTS: tuple[str, ...] = ("start", "measured", "spec_changed", "pack", "repaired", "merge", "resolve", "answer")
# The files the spec tools hash. motion.md is optional; the other three make a spec.
SPEC_FILES: tuple[str, ...] = (*rp.SPEC_FILES, "motion.md")
# States in which the harness stops and shows the user what the loop holds.
WAIT_STATES: tuple[str, ...] = ("ASK", "CONVERGED", "ACCEPTED", "HALTED", "INTEGRITY")
LENS_COUNTS: dict[str, int] = {"cold": 3, "structure": 1, "brief": 1}
SPAWN = "Read the file <prompt> and do what it says. Reply with the JSON object it asks for and nothing else."
# Files some hosts hand to every new subagent. A brief written there reaches a reviewer unseen.
INSTRUCTION_FILES: tuple[str, ...] = ("AGENTS.md", "GEMINI.md", "CLAUDE.md")
PARENT_FOLDERS = 6
PENDING_DECISIONS = ".decisions.next.json"  # decisions on their way into decisions.json
RENDER_PLACEHOLDER = "<render>"
DECISIONS_PLACEHOLDER = "<decisions.json>"
NO_TRUST = (
    "This loop can no longer be trusted. Tell the user. "
    "To review again, start a new loop with `--target <another name>`."
)

_SCENE_IN_NAME = re.compile(r"S\d+")
_SCENE_ID = re.compile(r"[A-Za-z0-9_-]{1,32}")
_ROUND_DIR = re.compile(r"round-\d{2,}")
_HEAD = re.compile(r"[0-9a-f]{64}")
_STATUS_LINE = re.compile(r"(?m)^status:[ \t]*(\S*)[ \t]*\r?$\n?")
_AGENT_TAG = re.compile(r"`agent`|\|[ \t]*agent[ \t]*(?=\|)")


class IntegrityError(ValueError):
    """The log, or a file the log names, is not what the log says it is."""


class _Loop(NamedTuple):
    project: Path
    target: str
    dir: Path


def _guard[F: Callable[..., Any]](function: F) -> F:
    """Answer a wrongly shaped stored value or argument with ValueError, whatever was missing."""

    @functools.wraps(function)
    def guarded(*args: Any, **kwargs: Any) -> Any:
        try:
            return function(*args, **kwargs)
        except (KeyError, TypeError, IndexError, AttributeError) as exc:
            raise ValueError(
                f"{function.__name__}: a value does not have the expected shape ({type(exc).__name__}: {exc})."
            ) from exc

    return guarded  # type: ignore[return-value]


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _encoded(value: Any) -> bytes:
    from dstack_revision import _encoded as encoded

    return encoded(value)


@contextmanager
def _locked(folder: Path) -> Iterator[None]:
    from dstack_revision import _exclusive

    with _exclusive(folder):
        yield


def _write(path: Path, data: bytes) -> None:
    """Write a file in one step: a reader sees the old bytes or the new ones, never a part."""
    temp = path.with_name(f".{path.name}.part")
    with temp.open("wb") as out:
        out.write(data)
        out.flush()
        os.fsync(out.fileno())
    os.replace(temp, path)


def _pretty(value: Any) -> bytes:
    return (json.dumps(value, indent=1, ensure_ascii=False) + "\n").encode("utf-8")


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


# ---------------------------------------------------------------------------------------------
# The log
# ---------------------------------------------------------------------------------------------


def _log_bytes(loop: Path) -> tuple[bytes, bool]:
    """The whole lines of the log, and whether a cut-off last line was left out.

    A last line with no line end is a write that was stopped part way (a full disk, a power
    cut). The verb that was writing it never reported success, so the line never counted. It
    is left out here, and the next verb that writes removes it.
    """
    path = loop / LOG_NAME
    if not path.is_file():
        return b"", False
    data = path.read_bytes()
    if not data or data.endswith(b"\n"):
        return data, False
    return data[: data.rfind(b"\n") + 1], True


def log_torn(loop: str | Path) -> bool:
    """Whether the log ends in a cut-off line, which every reader leaves out."""
    return _log_bytes(Path(loop))[1]


def _log_lines(loop: Path) -> tuple[list[dict[str, Any]], list[str]]:
    """Every event of the log and the head after each line. Checks the numbering and the chain."""
    path = loop / LOG_NAME
    data = _log_bytes(loop)[0]
    if not data:
        return [], []
    events: list[dict[str, Any]] = []
    heads: list[str] = []
    for number, line in enumerate(data[:-1].split(b"\n"), start=1):
        try:
            event = json.loads(line.decode("utf-8"))
        except ValueError as exc:
            raise IntegrityError(f"{path} line {number} is not JSON. {NO_TRUST}") from exc
        if not isinstance(event, dict) or not isinstance(event.get("ev"), str):
            raise IntegrityError(f"{path} line {number} is not an event. {NO_TRUST}")
        if event.get("n") != number or isinstance(event.get("n"), bool):
            raise IntegrityError(f"{path} line {number} is numbered {event.get('n')!r}; a line is missing. {NO_TRUST}")
        if event.get("prev") != (heads[-1] if heads else ZERO_HEAD):
            raise IntegrityError(f"{path} line {number} does not follow the line before it. {NO_TRUST}")
        events.append(event)
        heads.append(_sha(line))
    return events, heads


def read_log(loop: str | Path) -> list[dict[str, Any]]:
    """The events of a loop's log, oldest first; ``[]`` when there is no log.

    The line numbers and the chain of hashes are checked; a break raises IntegrityError (a
    ValueError) that names the line. Files the log names are checked by ``verify_log``.
    """
    return _log_lines(Path(loop))[0]


def log_head(loop: str | Path) -> str:
    """The sha256 of the last line of the log, or 64 zeros when there is no log."""
    heads = _log_lines(Path(loop))[1]
    return heads[-1] if heads else ZERO_HEAD


def append_event(loop: str | Path, ev: str, **fields: Any) -> dict[str, Any]:
    """Add one event to the end of the log and return it. Call it with the loop's lock held.

    The event gets ``n`` (its line number), ``prev`` (the head before it) and ``at`` (the time
    now, the only time stored anywhere in a loop). The line is flushed to disk before returning.
    A cut-off last line that an earlier, stopped write left behind is removed first.
    """
    if ev not in EVENTS:
        raise ValueError(f"Unknown event {ev!r}; expected one of: {', '.join(EVENTS)}")
    folder = Path(loop)
    heads = _log_lines(folder)[1]
    event = {
        "n": len(heads) + 1,
        "prev": heads[-1] if heads else ZERO_HEAD,
        "at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "ev": ev,
        **fields,
    }
    line = _encoded(event) + b"\n"
    whole, torn = _log_bytes(folder)
    if torn:
        os.truncate(folder / LOG_NAME, len(whole))
    with (folder / LOG_NAME).open("ab") as out:
        out.write(line)
        out.flush()
        os.fsync(out.fileno())
    return json.loads(line)


def verify_log(loop: str | Path) -> list[dict[str, Any]]:
    """Read the log and check every file it names; return the events.

    Checked: the numbering and chain of the log; that each ``pack`` event holds the five
    packets of a round with the ids and view codes that follow from the log before it; that
    each ``merge`` event lists those five reviewers and that its ``lenses`` and ``clean``
    follow from what it lists; each round's image; each reply that was merged as completed;
    each round's ``findings.json`` and ``report.md``; and each round's ``decisions.json``
    against the last decisions recorded for that round. Any difference raises IntegrityError,
    which names the file or line and says what to do.

    This shows that the files are the ones the verbs wrote. It cannot show who wrote a reply.
    """
    folder = Path(loop)
    events = read_log(folder)
    try:
        _check_files(folder, events)
    except IntegrityError:
        raise
    except (KeyError, TypeError, IndexError, AttributeError, ValueError) as exc:
        raise IntegrityError(f"An event in {folder / LOG_NAME} does not have the expected shape. {NO_TRUST}") from exc
    return events


def _check_files(loop: Path, events: Sequence[Mapping[str, Any]]) -> None:
    def same(path: Path, digest: Any, what: str) -> None:
        if not path.is_file():
            raise IntegrityError(f"{what} is missing: {path}. {NO_TRUST}")
        if _sha(path.read_bytes()) != digest:
            raise IntegrityError(f"{what} changed after it was recorded: {path}. {NO_TRUST}")

    def shape(holds: bool, line: Mapping[str, Any], what: str) -> None:
        if not holds:
            raise IntegrityError(f"{loop / LOG_NAME} line {line['n']}: {what}. No verb writes such a line. {NO_TRUST}")

    packs: dict[int, Mapping[str, Any]] = {}
    merged: list[int] = []
    decisions: dict[int, Any] = {}
    for event in events:
        if event["ev"] == "pack":
            packets = event["packets"]
            shape(
                [(packet["lens"], packet["instance"]) for packet in packets] == list(rp.ROUND_PACKETS),
                event,
                "a round has three cold packets, one structure packet and one brief packet",
            )
            shape(
                all(
                    packet["pid"] == rp.packet_id(event["prev"], packet["lens"], packet["instance"])
                    and packet["view_code"] == rp.view_code(event["prev"], packet["lens"], packet["instance"])
                    for packet in packets
                ),
                event,
                "the packet ids and view codes do not follow from the log before it",
            )
            packs[event["round"]] = event
            same(loop / event["png"]["file"], event["png"]["sha256"], f"The image of round {event['round']}")
        elif event["ev"] == "merge":
            number = event["round"]
            folder = _round_dir(loop, number)
            reviewers = event["reviewers"]
            shape(
                [reviewer["pid"] for reviewer in reviewers] == [packet["pid"] for packet in packs[number]["packets"]],
                event,
                "a merge lists the five reviewers of its round",
            )
            done = {lens: 0 for lens in LENS_COUNTS}
            for reviewer in reviewers:
                shape(reviewer["status"] in ("completed", "not_run"), event, "a reviewer is completed or not_run")
                if reviewer["status"] == "completed":
                    done[reviewer["lens"]] += 1
                    reply = folder / "replies" / f"{reviewer['pid']}.json"
                    same(reply, reviewer["reply_sha256"], f"A merged reply of round {number}")
            lenses = {
                lens: "completed" if done[lens] >= (rf.COLD_QUORUM if lens == "cold" else 1) else "not_run"
                for lens in LENS_COUNTS
            }
            shape(dict(event["lenses"]) == lenses, event, "the lenses do not follow from the reviewers listed")
            clean = all(status == "completed" for status in lenses.values()) and event["blocking"] == 0
            shape(event["clean"] is clean, event, "'clean' does not follow from the lenses and the blocking count")
            same(folder / "findings.json", event["findings_sha256"], f"The findings of round {number}")
            record = _read_json(folder / "findings.json")
            shape(
                (record["round"], record["clean"], record["blocking"], dict(record["lenses"]))
                == (number, event["clean"], event["blocking"], lenses),
                event,
                "the merge does not say what its findings file says",
            )
            merged.append(number)
        elif event["ev"] == "resolve":
            decisions[event["round"]] = event["decisions_sha256"]
    for number, digest in decisions.items():
        path = _decisions_file(_round_dir(loop, number), digest)
        same(path, digest, f"The decisions of round {number}")
    for number in merged:
        folder = _round_dir(loop, number)
        decided = None
        if number in decisions:
            path = _decisions_file(folder, decisions[number])
            if path.name == PENDING_DECISIONS:
                continue  # a resolve was stopped after its event; the next verb that writes finishes it
            decided = _read_json(path)
        report = rf.render_report(_read_json(folder / "findings.json"), decided).encode("utf-8")
        same(folder / "report.md", _sha(report), f"The report of round {number}")


def _decisions_file(folder: Path, digest: Any) -> Path:
    """The file that holds the decisions the log recorded for a round.

    That is ``decisions.json``. A resolve writes the new decisions beside it first, then the
    event, then moves them into place; when it was stopped between the last two steps, the
    copy beside it is the recorded one.
    """
    main, pending = folder / "decisions.json", folder / PENDING_DECISIONS
    if (
        pending.is_file()
        and _sha(pending.read_bytes()) == digest
        and not (main.is_file() and _sha(main.read_bytes()) == digest)
    ):
        return pending
    return main


def _finish_resolve(loop: Path, events: Sequence[Mapping[str, Any]]) -> None:
    """Finish a resolve that was stopped after its event: write the report, then move the decisions into place."""
    recorded = {event["round"]: event["decisions_sha256"] for event in events if event["ev"] == "resolve"}
    for number, digest in recorded.items():
        folder = _round_dir(loop, number)
        path = _decisions_file(folder, digest)
        if path.name == PENDING_DECISIONS:
            report = rf.render_report(_read_json(folder / "findings.json"), _read_json(path))
            _write(folder / "report.md", report.encode("utf-8"))
            os.replace(path, folder / "decisions.json")


def _verified(ctx: _Loop) -> list[dict[str, Any]]:
    """The checked events, for a verb that holds the lock and may write."""
    events = verify_log(ctx.dir)
    _finish_resolve(ctx.dir, events)
    return events


def _round_dir(loop: Path, number: int) -> Path:
    if not _is_int(number) or number < 1:
        raise ValueError(f"A round number is a whole number from 1; got {number!r}")
    return loop / f"round-{number:02d}"


# ---------------------------------------------------------------------------------------------
# The state, from the events alone
# ---------------------------------------------------------------------------------------------


def _rounds(events: Sequence[Mapping[str, Any]]) -> dict[int, dict[str, Any]]:
    """The events of each round: its ``pack``, its ``merge`` and the last ``resolve`` (or None)."""
    rounds: dict[int, dict[str, Any]] = {}
    for event in events:
        kind = event["ev"]
        if kind == "pack":
            if event["round"] != len(rounds) + 1:
                raise ValueError(f"The log opens round {event['round']!r} after round {len(rounds)}.")
            rounds[event["round"]] = {"pack": event, "merge": None, "resolve": None}
        elif kind in ("merge", "resolve"):
            if event["round"] not in rounds:
                raise ValueError(f"The log has a {kind} event for round {event['round']!r}, which was never opened.")
            rounds[event["round"]][kind] = event
    return rounds


def _measured_ids(event: Mapping[str, Any]) -> set[str]:
    return {str(rule) for rule in event["failed_rules"]} | {str(v.get("rule")) for v in event["tier0"]}


@_guard
def loop_state(events: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Where a loop stands, worked out from its events and nothing else. Reads no file.

    Returns::

        {"state": "NO_LOOP" | "PACK" | "FIX_MEASURED" | "REVIEW" | "RESOLVE" | "ASK"
                  | "CONVERGED" | "ACCEPTED" | "HALTED",
         "reasons": ["cap"],          # for ASK: spec, stuck, churn, cap, question
         "reason": "<one sentence>",
         "round": 2,                  # the latest round, 0 when there is none
         "cap": 5, "cap_start": 5,
         "needs_render": bool,        # the next pack needs a changed render
         "target": str | None, "scene": str | None, "packet_root": str | None,
         "spec_hash": str | None,     # the spec the loop last agreed to work against
         "spec_snapshot": {...} | None,
         "spec_change": <the spec_changed event that waits for the user> | None,
         "measured": <the last measured event, in state FIX_MEASURED or ASK stuck> | None,
         "rounds": [{"n", "png_sha256", "spec_hash", "merged", "resolved", "clean", "blocker",
                     "major", "nit", "blocking", "not_run", "fixes", "kept", "asks",
                     "purpose_match"}]}

    The first row that applies decides the state: the user accepted or went back; a spec
    change waits for the user; three measured failures in a row share a rule (counted from the
    last ``continue`` answer); the last pack failed the measured gate and no decision came
    after it (a decisions file or an answer does not end that; a question in the decisions
    is asked first); no round yet; the latest round is not merged; not resolved; has
    a question for the user; the last two rounds are clean on one image and one spec; the
    loop is stuck, churning or at its cap; otherwise the next round can be packed.

    A round's ``clean`` is what its merge decided, unless the author then recorded that the
    readers' gist does not match the brief. No decision can make a round clean.
    """
    if isinstance(events, (str, bytes)) or not isinstance(events, Sequence):
        raise ValueError("loop_state needs the list of events of a log.")
    out: dict[str, Any] = {
        "state": "NO_LOOP",
        "reasons": [],
        "reason": "There is no review loop for this target yet.",
        "round": 0,
        "cap": None,
        "cap_start": None,
        "needs_render": False,
        "target": None,
        "scene": None,
        "packet_root": None,
        "spec_hash": None,
        "spec_snapshot": None,
        "spec_change": None,
        "measured": None,
        "rounds": [],
    }
    if not events:
        return out
    start = events[0]
    if start["ev"] != "start" or any(event["ev"] == "start" for event in events[1:]):
        raise ValueError("A log begins with one start event.")
    if any(event["ev"] not in EVENTS for event in events):
        raise ValueError("The log holds an event of an unknown kind.")
    if not _is_int(start["cap"]):
        raise ValueError("The start event has no cap.")
    cap = start["cap"]
    rounds = _rounds(events)
    answers = [event for event in events if event["ev"] == "answer"]
    spec_hash: str | None = None
    snapshot: Any = None
    pending: Mapping[str, Any] | None = None
    for event in events:
        kind = event["ev"]
        if kind == "pack":
            spec_hash, snapshot = event["spec"]["hash"], event["spec"]["snapshot"]
            if pending is not None and pending["from"] == spec_hash:
                pending = None  # the spec was put back
        elif kind == "measured":
            _measured_ids(event)
            if spec_hash is None:
                # Before the first round, the spec a failed gate was measured against is the
                # one the loop works against: widening a threshold then is a spec change too.
                spec_hash, snapshot = event["spec_hash"], event.get("snapshot")
            if pending is not None and pending["from"] == event["spec_hash"]:
                pending = None
        elif kind == "spec_changed":
            if not isinstance(event["from"], str) or not isinstance(event["to"], str):
                raise ValueError("A spec_changed event names the spec before and after.")
            pending = None if event.get("withdrawn") is True else event
        elif kind == "answer":
            if event["answer"] not in ANSWERS:
                raise ValueError(f"The log holds an answer of an unknown kind: {event['answer']!r}")
            if _is_int(event.get("cap")):
                cap = event["cap"]
            if event["answer"] == "spec-change" and pending is not None and event.get("spec_hash") == pending["to"]:
                spec_hash, snapshot = pending["to"], pending.get("snapshot", snapshot)
                pending = None

    latest = max(rounds) if rounds else 0
    summary = [_round_summary(number, rounds[number]) for number in sorted(rounds)]
    out.update(
        round=latest,
        cap=cap,
        cap_start=start["cap"],
        target=start["target"],
        scene=start["scene"],
        packet_root=start["packet_root"],
        spec_hash=spec_hash,
        spec_snapshot=snapshot,
        rounds=summary,
    )

    def decide(state: str, reason: str, reasons: Sequence[str] = (), **more: Any) -> dict[str, Any]:
        out.update(state=state, reason=reason, reasons=list(reasons), **more)
        return out

    ended = next((event for event in answers if event["answer"] in ("accept", "back")), None)
    if ended is not None:
        if ended["answer"] == "accept":
            return decide("ACCEPTED", f"The user accepted the work as it stands after round {latest}.")
        return decide("HALTED", f"The user stopped the loop after round {latest} to go back.")
    if pending is not None:
        return decide(
            "ASK",
            "The spec changed since the last round. The user decides whether it stands.",
            ["spec"],
            spec_change=pending,
        )
    # The measured gate. Answers are the user's and leave the gate where it was; so does a
    # decisions file that replaces an earlier one, and neither restarts the count; "continue" does.
    last = next(event for event in reversed(events) if event["ev"] not in ("answer", "resolve"))
    run: list[Mapping[str, Any]] = []
    for event in reversed(events):
        if event["ev"] == "measured":
            run.insert(0, event)
        elif event["ev"] == "resolve" or (event["ev"] == "answer" and event["answer"] != "continue"):
            continue
        else:
            break
    if last["ev"] == "measured" and len(run) >= 3:
        shared = set.intersection(*(_measured_ids(event) for event in run[-3:]))
        if shared:
            return decide(
                "ASK",
                f"Three renders in a row failed the same measured rule: {', '.join(sorted(shared))}.",
                ["stuck"],
                measured=last,
            )
    if last["ev"] == "measured" and summary and summary[-1]["asks"] > 0:
        return decide("ASK", f"Round {latest} has a question for the user.", ["question"])
    if last["ev"] == "measured":
        return decide(
            "FIX_MEASURED",
            "The last render failed the measured gate. No round was opened.",
            needs_render=True,
            measured=last,
        )
    if not rounds:
        return decide("PACK", "No round has been opened yet.")
    now = summary[-1]
    if not now["merged"]:
        return decide("REVIEW", f"Round {latest} is open and waits for its reviewers' replies.")
    if not now["resolved"]:
        return decide("RESOLVE", f"Round {latest} is merged and waits for a decision on each finding.")
    if now["asks"] > 0:
        return decide("ASK", f"Round {latest} has a question for the user.", ["question"])
    before = summary[-2] if latest >= 2 else None
    if (
        before is not None
        and now["clean"] is True
        and before["clean"] is True
        and now["png_sha256"] == before["png_sha256"]
        and now["spec_hash"] == before["spec_hash"]
        and now["fixes"] == 0
    ):
        return decide(
            "CONVERGED",
            f"Rounds {latest - 1} and {latest} found no unsettled blocker or major in the same image "
            "against the same spec, and every lens ran. This is not approval.",
        )
    reasons: list[str] = []
    if rounds[latest]["merge"]["counts"].get("stuck", 0) > 0:
        reasons.append("stuck")
    if (
        before is not None
        and before["fixes"] > 0
        and rounds[latest]["merge"]["counts"]["regressions"] > 0
        and now["blocking"] >= before["blocking"]
    ):
        reasons.append("churn")
    if latest >= cap:
        reasons.append("cap")
    acknowledged = any(event["answer"] == "continue" and event.get("round") == latest for event in answers)
    if reasons and not acknowledged:
        sentences = {
            "stuck": "a finding was fixed twice and raised again",
            "churn": "the last fixes brought new findings where the image changed, and no fewer block",
            "cap": f"round {latest} of {cap} is resolved and the loop has not converged",
        }
        text = "; ".join(sentences[reason] for reason in reasons)
        return decide("ASK", text[0].upper() + text[1:] + ".", reasons)
    if now["fixes"] > 0:
        return decide(
            "PACK",
            f"Round {latest} is resolved. Apply its fixes as one batch, render once, then pack.",
            needs_render=True,
        )
    return decide("PACK", f"Round {latest} is resolved with nothing to fix. Pack the same render for the next round.")


def _round_summary(number: int, entry: Mapping[str, Any]) -> dict[str, Any]:
    pack, merge, resolve = entry["pack"], entry["merge"], entry["resolve"]
    row: dict[str, Any] = {
        "n": number,
        "png_sha256": pack["png"]["sha256"],
        "spec_hash": pack["spec"]["hash"],
        "merged": merge is not None,
        "resolved": resolve is not None,
        "clean": None,
        "blocker": None,
        "major": None,
        "nit": None,
        "blocking": None,
        "not_run": None,
        "fixes": 0,
        "kept": 0,
        "asks": 0,
        "purpose_match": None,
    }
    if merge is not None:
        counts = merge["counts"]
        if not isinstance(merge["clean"], bool) or not _is_int(merge["blocking"]):
            raise ValueError(f"The merge event of round {number} has no 'clean' and 'blocking'.")
        row.update(
            clean=merge["clean"],
            blocker=counts["blocker"],
            major=counts["major"],
            nit=counts["nit"],
            blocking=merge["blocking"],
            not_run=sum(reviewer["status"] != "completed" for reviewer in merge["reviewers"]),
        )
    if resolve is not None:
        counts = resolve["counts"]
        if not all(_is_int(counts[kind]) for kind in rf.DECISIONS):
            raise ValueError(f"The resolve event of round {number} has no decision counts.")
        row.update(fixes=counts["fix"], kept=counts["keep"], asks=counts["ask"], purpose_match=resolve["purpose_match"])
        if resolve["purpose_match"] is False:
            row["clean"] = False
    return row


# ---------------------------------------------------------------------------------------------
# What every verb shares
# ---------------------------------------------------------------------------------------------


def _context(project: str | Path, target: str) -> _Loop:
    if not isinstance(target, str) or not re.fullmatch(TARGET_PATTERN, target):
        raise ValueError("--target is 1 to 32 characters: lower-case letters, digits and hyphens.")
    root = Path(project).resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Project folder not found: {root}")
    return _Loop(root, target, root / ".essay" / "reviews" / target)


def _need_log(ctx: _Loop, verb: str) -> None:
    if not (ctx.dir / LOG_NAME).is_file():
        raise ValueError(
            f"There is no review loop for target '{ctx.target}' in {ctx.project}. "
            f"Run `review pack` before `review {verb}`."
        )


def _last_source(events: Sequence[Mapping[str, Any]]) -> str | None:
    for event in reversed(events):
        if event["ev"] == "pack":
            return event["source"]["path"]
    return None


def _next(ctx: _Loop, state: Mapping[str, Any], events: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """What the harness runs next: ``argv`` is the argument list for ``dstack_cli.py``, or null."""
    name = state["state"]
    tail = ["--target", ctx.target]
    argv: list[str] | None = None
    if name in ("NO_LOOP", "PACK", "FIX_MEASURED"):
        # A new render is needed: its path is the caller's to give, not the last one's.
        render = None if state["needs_render"] else _last_source(events)
        if render is not None and not Path(render).is_file():
            render = None  # the file was moved or removed: the caller names where it is now
        argv = ["review", "pack", str(ctx.project), render or RENDER_PLACEHOLDER, *tail]
    elif name == "REVIEW":
        argv = ["review", "merge", str(ctx.project), *tail]
    elif name == "RESOLVE":
        argv = ["review", "resolve", str(ctx.project), *tail, "--decisions", DECISIONS_PLACEHOLDER]
    return {"action": name, "argv": argv, "needs_render": bool(state["needs_render"])}


def _result(ctx: _Loop, command: str, events: Sequence[Mapping[str, Any]], ok: bool, **fields: Any) -> dict[str, Any]:
    """One stdout object: the common fields, then the verb's own, then ``log_head`` and ``next``.

    The state is the one ``review status`` would print next, so every verb names the same state.
    """
    state = _effective(ctx, events)[0]
    return {
        "ok": ok,
        "command": command,
        "target": ctx.target,
        "dir": str(ctx.dir),
        "state": state["state"],
        "reasons": state["reasons"],
        "round": state["round"],
        **fields,
        "log_head": log_head(ctx.dir),
        "next": _next(ctx, state, events),
    }


def _read_json(path: Path, what: str | None = None) -> Any:
    """A JSON file. A byte order mark at its start is skipped; a file nested too deeply is not valid."""
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (ValueError, RecursionError) as exc:
        raise ValueError(f"{what} is not valid JSON: {path}" if what else f"{path} is not valid JSON.") from exc


def _effective(ctx: _Loop, events: Sequence[Mapping[str, Any]]) -> tuple[dict[str, Any], tuple[bool, bool, bool]]:
    """The state every verb reports: ``loop_state``, then what the files on disk add to it.

    Returns the state and ``(stale_render, stale_spec, render_missing)``. Three things are added:

    - a spec change that waits for the user, when the spec is again the one the loop worked
      against, no longer waits: the state is what it was before the change;
    - ``CONVERGED`` with a render or a spec that differs from the converged rounds is ``PACK``;
    - a render file that is no longer where it was packed changes no state: the image that
      was reviewed is the round's own copy. The reason says that the file is gone.
    """
    state = dict(loop_state(events))
    if state["state"] == "ASK" and state["reasons"] == ["spec"] and _spec_put_back(ctx, events, state):
        state = dict(loop_state([*events, _withdrawal(events, state["spec_change"]["from"])]))
    stale = _staleness(ctx, events, state)
    if state["state"] == "CONVERGED" and any(stale[:2]):
        what = " and ".join(name for name, changed in zip(("render", "spec"), stale) if changed)
        state.update(
            state="PACK",
            reasons=[],
            needs_render=False,
            reason=f"The {what} changed after the last round; its findings describe an older image.",
        )
    if stale[2] and state["state"] in ("CONVERGED", "PACK") and not state["needs_render"]:
        pack = _last_pack(events)
        state["reason"] += (
            f" The packed render is no longer at {pack['source']['path']}. "
            f"The image that was reviewed is {ctx.dir / pack['png']['file']}."
        )
    return state, stale


def _last_pack(events: Sequence[Mapping[str, Any]]) -> Mapping[str, Any] | None:
    return next((event for event in reversed(events) if event["ev"] == "pack"), None)


def _spec_put_back(ctx: _Loop, events: Sequence[Mapping[str, Any]], state: Mapping[str, Any]) -> bool:
    """Whether the spec on disk is again the one a waiting spec change started from.

    This is the test ``review pack`` applies: the spec's own hash, which a change of spacing
    does not move. Files that are byte for byte what the last round packed need no spec tools.
    """
    before = state["spec_change"]["from"]
    pack = _last_pack(events)
    if pack is not None and before == pack["spec"]["hash"] and _same_spec_files(ctx.project, pack):
        return True
    return _spec_hash_now(ctx.project) == before


def _same_spec_files(project: Path, pack: Mapping[str, Any]) -> bool:
    """Whether every spec file has the bytes a round was packed with (a file not there then is not there now)."""
    recorded = pack["spec"]["files"]
    return all(digest == recorded.get(name) for name, digest in _spec_file_hashes(project).items())


def _spec_hash_now(project: Path) -> str | None:
    """The approved spec hash. An empty motion.md hashes like an absent one but fails validation."""
    try:
        spec = load_spec(project)
        digest = spec["hash"] if is_approved(open_items(spec)) else None
    except Exception:  # no Node, no spec, or a spec that cannot be read: nothing to compare with
        return None
    return digest if isinstance(digest, str) and digest else None


def _withdrawal(events: Sequence[Mapping[str, Any]], spec_hash: str) -> dict[str, Any]:
    """The fields of the event that says a spec change was undone before the user answered it."""
    return {"n": len(events) + 1, "ev": "spec_changed", "from": spec_hash, "to": spec_hash, "withdrawn": True}


def _round_docs(ctx: _Loop, rounds: Mapping[int, Mapping[str, Any]]) -> dict[int, dict[str, Any]]:
    """The stored findings and decisions of every round (None where a round has none yet)."""
    docs: dict[int, dict[str, Any]] = {}
    for number, entry in rounds.items():
        folder = _round_dir(ctx.dir, number)
        docs[number] = {
            "findings": _read_json(folder / "findings.json") if entry["merge"] is not None else None,
            "decisions": _read_json(_decisions_file(folder, entry["resolve"]["decisions_sha256"]))
            if entry["resolve"] is not None
            else None,
        }
    return docs


def _packet_rows(ctx: _Loop, pack: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Each packet of a round as the harness needs it: where the prompt is and where the reply goes."""
    replies = _round_dir(ctx.dir, pack["round"]) / "replies"
    return [
        {
            "pid": packet["pid"],
            "lens": packet["lens"],
            "instance": packet["instance"],
            "prompt": str(Path(packet["dir"]) / "prompt.md"),
            "reply": str(replies / f"{packet['pid']}.json"),
            "schema": rp.reply_schema(packet["lens"], packet),
        }
        for packet in pack["packets"]
    ]


def _instruction_files(project: Path, intent: Sequence[str], packet_root: Path | None = None) -> list[dict[str, Any]]:
    """Instruction files in the project folder, the packet folder and up to six folders above each.

    ``mentions_intent`` is true when a file holds the text of an intent row: a host that gives
    such a file to every new subagent would tell a reviewer what it is meant to find.
    """
    found: list[dict[str, Any]] = []
    folders: list[Path] = []
    for base in (project, packet_root):
        for folder in (base, *list(base.parents)[:PARENT_FOLDERS]) if base is not None else ():
            if folder not in folders:
                folders.append(folder)
    for folder in folders:
        for name in INSTRUCTION_FILES:
            path = folder / name
            if path.is_file():
                text = path.read_text(encoding="utf-8", errors="replace")
                mentions = any(isinstance(value, str) and value.strip() and value in text for value in intent)
                found.append({"path": str(path), "mentions_intent": mentions})
    return found


def _spec_read_key(project: Path) -> str | None:
    """A hash of the three spec files that approval does not change, or None when one is missing.

    Approval rewrites each file's ``status:`` line and turns ``agent`` tags into ``me``. Those
    are left out, so a reading made on the draft still counts for the approved spec, and any
    other edit makes it a different spec.
    """
    parts: list[list[str]] = []
    for name in rp.SPEC_FILES:
        path = project / name
        if not path.is_file():
            return None
        text = path.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
        parts.append([name, _AGENT_TAG.sub(lambda found: found[0].replace("agent", "me"), _STATUS_LINE.sub("", text))])
    return _sha(_encoded(parts))


def _spec_statuses(project: Path) -> dict[str, str | None]:
    """The ``status:`` line of each spec file as it is on disk now (None: no file or no such line).

    ``motion.md`` is listed only when the project has one.
    """
    found: dict[str, str | None] = {}
    for name in SPEC_FILES:
        path = project / name
        if name not in rp.SPEC_FILES and not path.is_file():
            continue
        line = _STATUS_LINE.search(path.read_text(encoding="utf-8", errors="replace")) if path.is_file() else None
        found[name] = line[1] if line else None
    return found


def _spec_read_state(ctx: _Loop) -> str:
    """``agreed``, ``questions_open`` or ``not_run``: what ``review spec`` found for the spec on disk.

    A stored result counts when it was made on these spec files (status lines and ``agent``
    tags aside), its two replies are still the files it was made from, and comparing them
    again gives the same answer. Anything else is ``not_run``.
    """
    try:
        key = _spec_read_key(ctx.project)
        folders = sorted((ctx.dir / "spec-read").iterdir()) if key else []
        for folder in folders:
            path = folder / "spec-read.json"
            if not path.is_file():
                continue
            result = _read_json(path)
            if isinstance(result, dict) and result.get("read_key") == key and _spec_read_holds(folder, result):
                return "agreed" if result["agreed"] else "questions_open"
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError):
        pass
    return "not_run"


def _spec_read_holds(folder: Path, result: Mapping[str, Any]) -> bool:
    spec_hash, readers = result["spec_hash"], result["readers"]
    if folder.name != spec_hash[:12] or [reader["instance"] for reader in readers] != list(rp.SPEC_READ_INSTANCES):
        return False
    replies = []
    for reader in readers:
        pid = rp.spec_read_packet_id(spec_hash, reader["instance"])
        data = (folder / "replies" / f"{pid}.json").read_bytes()
        packet = {
            "pid": pid,
            "lens": "spec-read",
            "instance": reader["instance"],
            "dir": str(folder),
            "files": dict.fromkeys(rp.LENS_FILES["spec-read"], ""),
            "brief_words": result["brief_words"],
        }
        checked = rp.check_reply("spec-read", data, packet)
        if reader["pid"] != pid or reader["reply_sha256"] != _sha(data) or checked["status"] != "completed":
            return False
        replies.append(checked["reply"])
    compared = rf.compare_spec_reads(*replies)
    return isinstance(result["agreed"], bool) and (compared["agreed"], compared["questions"]) == (
        result["agreed"],
        result["questions"],
    )


# ---------------------------------------------------------------------------------------------
# review pack
# ---------------------------------------------------------------------------------------------


def _sanitised(source: Path, data: bytes | None = None) -> bytes:
    from dstack_reader import _rendered_png

    try:
        return _rendered_png(source if data is None else io.BytesIO(data))
    except ValueError:
        raise
    except Exception as exc:  # Pillow raises several kinds of error for a file it cannot read
        raise ValueError(f"The render cannot be read as an image: {source}") from exc


def _spec_snapshot(spec: Mapping[str, Any], project: Path) -> dict[str, Any]:
    """What a spec change is compared on: every token's value and every rule's check, scope and wording.

    Thresholds are kept apart from the other tokens, because a widened threshold is the change
    a user most needs to see. A rule's wording is its text and, for a measured rule, what it asserts.
    ``declared`` holds the ``override:`` lines of taste.md, which the structure reader is given.
    """
    tokens = {token["name"]: token["raw"] for token in spec["tokens"]}
    return {
        "declared": rp.declared_overrides(project),
        "thresholds": {name: raw for name, raw in tokens.items() if name.startswith("threshold.")},
        "tokens": {name: raw for name, raw in tokens.items() if not name.startswith("threshold.")},
        "rules": {rule["id"]: [rule["check"], rule.get("scope")] for rule in spec["rules"]},
        "wording": {
            rule["id"]: " | ".join(str(rule[key]) for key in ("text", "assert") if rule.get(key))
            for rule in spec["rules"]
        },
    }


def _spec_diff(old: Any, new: Mapping[str, Any]) -> dict[str, Any]:
    old = old if isinstance(old, Mapping) else {}
    before, after = dict(old.get("thresholds") or {}), new["thresholds"]
    rules_before, rules_after = dict(old.get("rules") or {}), new["rules"]

    def changed(key: str) -> dict[str, list[Any]]:
        """Old and new value of each entry that differs; empty when the old snapshot has no such part."""
        then, now = old.get(key), new[key]
        if not isinstance(then, Mapping):
            return {}
        return {
            name: [then.get(name), now.get(name)]
            for name in sorted(set(then) | set(now))
            if then.get(name) != now.get(name)
        }

    said, says = old.get("declared"), new["declared"]
    said = [line for line in said if isinstance(line, str)] if isinstance(said, list) else None
    return {
        "thresholds": {
            name: [before.get(name), after.get(name)]
            for name in sorted(set(before) | set(after))
            if before.get(name) != after.get(name)
        },
        "declared": {
            "removed": [line for line in said or [] if line not in says],
            "added": [line for line in says if line not in said] if said is not None else [],
        },
        "tokens": changed("tokens"),
        "rules_reworded": changed("wording"),
        "rules_removed": sorted(set(rules_before) - set(rules_after)),
        "rules_added": sorted(set(rules_after) - set(rules_before)),
        "rules_changed": {
            rule: [rules_before[rule], rules_after[rule]]
            for rule in sorted(set(rules_before) & set(rules_after))
            if rules_before[rule] != rules_after[rule]
        },
    }


def _spec_file_hashes(project: Path) -> dict[str, str | None]:
    return {name: _sha((project / name).read_bytes()) if (project / name).is_file() else None for name in SPEC_FILES}


def _pick_scene(asked: str | None, file_name: str, scenes: Sequence[str]) -> str:
    if asked is not None:
        if asked not in scenes:
            raise ValueError(f"Scene {asked!r} is not in design.md. Scenes: {', '.join(scenes) or 'none'}.")
        return asked
    named = _SCENE_IN_NAME.search(file_name)
    if named and named[0] in scenes:
        return named[0]
    if len(scenes) == 1:
        return scenes[0]
    raise ValueError(
        f"The render's file name does not say which scene it shows. Pass --scene. Scenes: {', '.join(scenes) or 'none'}."
    )


def _check_start_flags(start: Mapping[str, Any], scene: str | None, cap: int | None, packet_root: Path | None) -> None:
    given = {"--scene": (scene, start["scene"]), "--cap": (cap, start["cap"])}
    if packet_root is not None:
        given["--packet-root"] = (str(packet_root), start["packet_root"])
    for flag, (asked, stored) in given.items():
        if asked is not None and asked != stored:
            raise ValueError(
                f"{flag} was set to {stored!r} when this loop started and cannot change. "
                "Leave it out, or start a new loop with --target <another name>."
            )


def _clean_leftovers(loop: Path, rounds: Mapping[int, Any]) -> None:
    """Remove what a stopped pack left behind: temp folders, and round folders the log does not know."""
    known = {_round_dir(loop, number).name for number in rounds}
    for entry in loop.iterdir():
        if entry.is_dir() and (
            entry.name.startswith(".tmp-") or (_ROUND_DIR.fullmatch(entry.name) and entry.name not in known)
        ):
            shutil.rmtree(entry)


def _diff_prev(previous: Path, current: Path, width: int, height: int) -> tuple[dict[str, Any], bool]:
    """What changed between two round images, and whether anything changed at all."""
    diff = pixel_diff(previous, current)
    if diff.get("size_mismatch"):
        whole = {"changed_pct": 100.0, "changed_box_2d": [0, 0, width, height], "changed_cells": "A1:H8"}
        return {**whole, "size_mismatch": True}, True
    box = diff["changed_box_2d"]
    return {
        "changed_pct": diff["changed_pixel_pct"],
        "changed_box_2d": box,
        "changed_cells": rp.box_to_cells(box, width, height) if box else None,
        "size_mismatch": False,
    }, bool(diff["did_work_happen"])


@_guard
def review_pack(
    project: str | Path,
    render: str | Path,
    *,
    target: str = DEFAULT_TARGET,
    scene: str | None = None,
    cap: int | None = None,
    packet_root: str | Path | None = None,
) -> tuple[dict[str, Any], int]:
    """Open a round for one render, or say why not. Returns the stdout object and the exit code.

    The render is copied without metadata and measured first: Tier 0 of ``pixel_audit`` and
    every measured rule of the approved spec. A render that fails gets no round and no
    reviewer; the failure is logged and the exit code is 1 with reason ``FIX_MEASURED``.
    A render that passes gets a round folder and five packet folders (cold a, b and c,
    structure, brief), and the object lists each packet's ``prompt`` and ``reply`` paths.

    ``scene``, ``cap`` (2 to 10, default 5) and ``packet_root`` are stored by the first pack of
    a target; later packs may leave them out and may not change them.

    Exit 1 reasons: ``ROUND_OPEN``, ``RESOLVE``, ``ASK``, ``CONVERGED``, ``ACCEPTED``,
    ``HALTED``, ``SPEC_NOT_APPROVED``, ``SPEC_CHANGED``, ``NO_CHANGE``, ``FIX_MEASURED``.
    Raises ValueError or FileNotFoundError for what the command line reports as exit 2.

    Packing the render of an open round again returns that round with ``created`` false. A
    packet folder that is missing or changed is built again, and that is recorded.

    A first pack that cannot finish (a packet folder that cannot be made, a leak in the packet
    path) records nothing, so it can be run again with other flags.
    """
    ctx = _context(project, target)
    source = Path(render).resolve()
    if not source.is_file():
        raise FileNotFoundError(f"Render not found: {source}")
    if source.is_relative_to(ctx.dir.parent):
        raise ValueError(
            f"{source} is a file the review loop keeps. Pack the render you made, not the loop's copy of it."
        )
    if not any((ctx.project / name).is_file() for name in SPEC_FILES):
        raise ValueError(f"No project spec in {ctx.project}. Write one with `spec draft` (references/project-spec.md).")
    if scene is not None and (not isinstance(scene, str) or not _SCENE_ID.fullmatch(scene)):
        raise ValueError("--scene is a scene id from design.md, such as S1.")
    if cap is not None and (not _is_int(cap) or not MIN_CAP <= cap <= MAX_CAP):
        raise ValueError(f"--cap is a whole number from {MIN_CAP} to {MAX_CAP}.")
    root = _packet_root(packet_root)
    # A renderer can replace the file between hashing and decoding.
    data = source.read_bytes()
    source_sha = _sha(data)
    png = _sanitised(source, data)
    ctx.dir.mkdir(parents=True, exist_ok=True)
    with _locked(ctx.dir):
        try:
            return _pack(ctx, source, source_sha, png, scene, cap, root)
        except BaseException:
            _drop_bare_start(ctx.dir)
            raise


def _packet_root(given: str | Path | None) -> Path | None:
    """The folder ``--packet-root`` names, or None. It must be an absolute path that can hold folders."""
    if given is None:
        return None
    if not Path(given).is_absolute():
        raise ValueError(
            f"--packet-root must be an absolute path; got {str(given)!r}. "
            "A relative path would be read from the folder the command runs in."
        )
    root = Path(given).resolve()
    blocked = next((folder for folder in (root, *root.parents) if folder.exists() and not folder.is_dir()), None)
    if blocked is not None:
        raise ValueError(f"--packet-root must be a folder, but {blocked} is a file. Name another folder.")
    return root


def _drop_bare_start(loop: Path) -> None:
    """Remove a log that holds a start event and nothing else.

    Such a log is what a first pack leaves when it stops before its round or its measurement
    is recorded. It holds only the flags of that pack, and keeping it would pin them.
    """
    try:
        events = read_log(loop)
    except ValueError:
        return
    if len(events) == 1 and events[0]["ev"] == "start":
        (loop / LOG_NAME).unlink()


def _pack(
    ctx: _Loop, source: Path, source_sha: str, png: bytes, scene: str | None, cap: int | None, root: Path | None
) -> tuple[dict[str, Any], int]:
    command = "review pack"
    _drop_bare_start(ctx.dir)
    events = _verified(ctx)
    state = loop_state(events)
    rounds = _rounds(events)
    start = events[0] if events else None
    png_sha = _sha(png)
    if start is not None:
        _check_start_flags(start, scene, cap, root)

    def refuse(reason: str, detail: str, **more: Any) -> tuple[dict[str, Any], int]:
        return _result(ctx, command, events, False, reason=reason, detail=detail, **more), 1

    name, number = state["state"], state["round"]
    latest = rounds[number] if number else None
    if name == "REVIEW":
        if png_sha == latest["pack"]["png"]["sha256"]:
            rebuilt, problems = _repair_packets(ctx, latest["pack"], png)
            if rebuilt:
                # A reply made from a packet that was not as built is not a reply to this image.
                # The tool cannot tell, so what was built again is kept on record for the user.
                events.append(append_event(ctx.dir, "repaired", round=number, packets=rebuilt))
            if problems:
                return refuse(
                    "ROUND_OPEN",
                    f"Round {number} is open, and a packet folder is not as it was built and could not be built "
                    "again the same. Its replies cannot be merged. Remove any file listed as extra and pack again. "
                    "If that does not help, tell the user: `review resolve --answer back` ends this loop, and a "
                    "new loop starts with --target <another name>.",
                    packet_problems=problems,
                    rebuilt=rebuilt,
                )
            return _pack_result(ctx, events, latest["pack"], created=False, rebuilt=rebuilt), 0
        return refuse(
            "ROUND_OPEN",
            f"Round {number} is open for another image. Merge it first, or pack the render it was opened for.",
        )
    if name == "RESOLVE":
        return refuse(
            name, f"Round {number} is merged and waits for decisions. Run `review resolve --decisions` first."
        )
    if name in ("ACCEPTED", "HALTED"):
        return refuse(
            name, f"This loop ended as {name}. To review again, start a new loop with --target <another name>."
        )
    if name == "ASK" and state["reasons"] != ["spec"]:
        return refuse(name, f"The loop waits for the user: {state['reason']}", reasons=state["reasons"])

    spec_files = _spec_file_hashes(ctx.project)
    spec = load_spec(ctx.project)
    items = open_items(spec)
    if not is_approved(items):
        return refuse(
            "SPEC_NOT_APPROVED",
            "The project spec has missing files, errors or unapproved drafts. A round needs an approved spec.",
            open_items=items,
        )
    scenes = rp.scene_ids(spec)
    scene_id = start["scene"] if start is not None else _pick_scene(scene, source.name, scenes)
    if scene_id not in scenes or not _SCENE_ID.fullmatch(scene_id):
        raise ValueError(f"Scene {scene_id!r} is not a scene of design.md. Scenes: {', '.join(scenes) or 'none'}.")
    needs = rp.scene_requirements(spec, scene_id)
    words = rp.required_words(needs["literals"])
    packet_root = (
        Path(start["packet_root"]) if start is not None else (root or rp.default_packet_root(ctx.project, ctx.target))
    )
    path_lint = rp.lint_packet_path(packet_root, words)
    if not path_lint["ok"]:
        stored = " This loop already stores its packet folder: start a new loop with --target <another name>."
        raise ValueError(path_lint["error"] + (stored if start is not None else ""))
    if start is None:
        start = append_event(
            ctx.dir,
            "start",
            schema=SCHEMA,
            target=ctx.target,
            scene=scene_id,
            cap=cap if cap is not None else DEFAULT_CAP,
            packet_root=str(packet_root),
            lenses=dict(LENS_COUNTS),
        )
        events.append(start)

    spec_hash = spec["hash"]
    if not isinstance(spec_hash, str) or not spec_hash:
        raise ValueError("The project spec has no hash.")
    snapshot = _spec_snapshot(spec, ctx.project)
    waiting = state["spec_change"]
    ask_user = (
        "Show the user what changed, then record their answer with "
        '`review resolve --answer spec-change --user-words "..."`.'
    )
    if waiting is not None and waiting["from"] == spec_hash:
        # The spec is back to what the loop last worked against: the change no longer waits.
        gone = _withdrawal(events, spec_hash)
        append_event(ctx.dir, "spec_changed", **{key: gone[key] for key in ("from", "to", "withdrawn")})
        return _pack(ctx, source, source_sha, png, scene, cap, root)
    if waiting is not None and waiting["to"] == spec_hash:
        return refuse(
            "SPEC_CHANGED", f"The spec changed since the last round. {ask_user}", spec_change=_change(waiting)
        )
    if state["spec_hash"] is not None and spec_hash != state["spec_hash"]:
        changed = append_event(
            ctx.dir,
            "spec_changed",
            **{"from": state["spec_hash"], "to": spec_hash},
            **_spec_diff(state["spec_snapshot"], snapshot),
            snapshot=snapshot,
        )
        events.append(changed)
        return refuse(
            "SPEC_CHANGED", f"The spec changed since the last round. {ask_user}", spec_change=_change(changed)
        )

    if (
        name == "CONVERGED"
        and png_sha == latest["pack"]["png"]["sha256"]
        and spec_hash == latest["pack"]["spec"]["hash"]
    ):
        return refuse(
            name,
            "The loop has converged on this image and this spec. There is nothing new to review. "
            "A file that was saved again with the same pixels, or the same spec text, is not a change.",
        )
    has_fix = latest is not None and latest["resolve"] is not None and latest["resolve"]["counts"]["fix"] > 0
    no_change = (
        f"Round {number} has a fix decision, but the render is the same image. Apply the fixes, render, then pack."
    )
    if has_fix and png_sha == latest["pack"]["png"]["sha256"]:
        return refuse("NO_CHANGE", no_change)
    # A decisions file or an answer after a failed render does not make that render a new one.
    last = next(event for event in reversed(events) if event["ev"] not in ("resolve", "answer"))
    fix_first = (
        "The render fails the measured gate. No round was opened and no reviewer is needed. "
        "Change the render so that the listed rules pass, then pack again."
    )
    ask_first = (
        "The render fails the measured gate, and this is the third render in a row to fail the same rule. "
        "No round was opened. The loop now waits for the user: show them the failures, then record their "
        "answer with `review resolve --answer continue`, `accept` or `back`."
    )
    if last["ev"] == "measured" and last["png_sha256"] == png_sha and last["spec_hash"] == spec_hash:
        return refuse("FIX_MEASURED", fix_first, tier0=last["tier0"], failures=last["failures"])

    _clean_leftovers(ctx.dir, rounds)
    temp = ctx.dir / f".tmp-{png_sha[:8]}"
    (temp / "replies").mkdir(parents=True)
    temp_png = temp / f"{scene_id}.png"
    temp_png.write_bytes(png)
    with Image.open(io.BytesIO(png)) as image:
        width, height = image.size
    built: list[dict[str, Any]] = []
    text_warnings: list[str] = []
    try:
        diff = None
        if latest is not None:
            diff, worked = _diff_prev(ctx.dir / latest["pack"]["png"]["file"], temp_png, width, height)
            if has_fix and not worked:
                shutil.rmtree(temp)
                return refuse("NO_CHANGE", no_change)
        tier0 = [v for v in pixel_audit(temp_png)["violations"] if v.get("tier") == "T0"]
        check = spec_check(ctx.project, [str(temp_png)])
        if _spec_file_hashes(ctx.project) != spec_files:
            raise ValueError("The spec changed during measurement. Run `review pack` again.")
        still = check["stills"][0]
        if still["scene"] != scene_id or still["variant"] is not None:
            raise ValueError(
                f"The spec tools read this still as scene {still['scene']!r}, variant {still['variant']!r}, "
                f"not as scene {scene_id}. The still is measured from a copy under {ctx.dir}, and a folder "
                "name on that path equals a variant name of the spec. If that name is the target, choose "
                "another --target; otherwise the user renames the variant."
            )
        if tier0 or check["failed_rules"]:
            # The file that was measured is a copy that is removed below: name the render instead.
            failures = [{**failure, "where": str(source)} for failure in check["failures"]]
            measured = append_event(
                ctx.dir,
                "measured",
                png_sha256=png_sha,
                spec_hash=spec_hash,
                snapshot=snapshot,
                tier0=tier0,
                failed_rules=check["failed_rules"],
                failures=failures,
            )
            events.append(measured)
            shutil.rmtree(temp)
            stopped = loop_state(events)["state"] == "ASK"
            return refuse("FIX_MEASURED", ask_first if stopped else fix_first, tier0=tier0, failures=failures)

        head = log_head(ctx.dir)
        for lens, instance in rp.ROUND_PACKETS:
            packet = rp.build_packet(
                packet_root,
                lens=lens,
                instance=instance,
                pid=rp.packet_id(head, lens, instance),
                view_code=rp.view_code(head, lens, instance),
                render=png,
                spec=spec,
                scene=scene_id,
                project=ctx.project,
            )
            built.append(packet)
            lint = rp.lint_packet(packet, words)
            if not lint["ok"]:
                raise ValueError(lint["error"])
            text_warnings += [warning for warning in lint["text_warnings"] if warning not in text_warnings]
    except BaseException:
        for packet in built:
            rp.remove_packet(packet)
        shutil.rmtree(temp, ignore_errors=True)
        raise

    warnings = [*path_lint["warnings"], *text_warnings]
    named = _SCENE_IN_NAME.search(source.name)
    if named and named[0] != scene_id:
        warnings.append(
            f"The file name says {named[0]}, but this loop reviews scene {scene_id}. "
            f"The render was read as scene {scene_id}."
        )
    if needs["text"] and not needs["literals"]:
        warnings.append(f"design.md scene {scene_id} text has no quoted string; required text is located by role only")
    if check["measure"].get("not_measured"):
        warnings.append(f"{check['measure']['not_measured']} measured rule(s) could not be measured on this render")
    round_no = number + 1
    folder = _round_dir(ctx.dir, round_no)
    os.replace(temp, folder)
    pack = append_event(
        ctx.dir,
        "pack",
        round=round_no,
        source={"path": str(source), "sha256": source_sha},
        png={"file": f"{folder.name}/{scene_id}.png", "sha256": png_sha, "width": width, "height": height},
        spec={"hash": spec_hash, "files": spec_files, "snapshot": snapshot},
        gate={"tier0_pass": True, "measure": check["measure"]},
        diff_prev=diff,
        packets=built,
        facts=rf.round_facts(spec, scene_id),
        warnings=warnings,
    )
    events.append(pack)
    return _pack_result(ctx, events, pack, created=True), 0


def _repair_packets(
    ctx: _Loop, pack: Mapping[str, Any], png: bytes
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """Build again each packet folder of an open round that is missing or changed.

    Returns what was built again, as ``[{"pid", "file", "problem"}]`` (``file`` is empty for
    a whole folder), and what is still wrong. A packet is built from the round's image, the
    ids its ``pack`` event stores and the spec, so the same inputs give the same files. A
    folder that holds a file that is not part of the packet is left alone and reported. A
    packet that comes out different from the one that was logged (the spec files or the lens
    texts changed since) is reported too.
    """
    rebuilt: list[dict[str, str]] = []
    left: list[dict[str, str]] = []
    spec: dict[str, Any] | None = None
    for packet in pack["packets"]:
        problems = rp.packet_folder_problems(packet)
        if not problems:
            continue
        if any(problem["problem"] == "extra" for problem in problems):
            left += problems
            continue
        rebuilt += [{"pid": packet["pid"], "file": p["file"], "problem": p["problem"]} for p in problems]
        if spec is None and packet["lens"] in ("structure", "brief"):
            spec = load_spec(ctx.project)
        rp.build_packet(
            Path(packet["dir"]).parent,
            lens=packet["lens"],
            instance=packet["instance"],
            pid=packet["pid"],
            view_code=packet["view_code"],
            render=png,
            spec=spec,
            scene=pack["facts"]["scene"],
            project=ctx.project,
        )
        left += rp.packet_folder_problems(packet)
    return rebuilt, left


def _change(event: Mapping[str, Any]) -> dict[str, Any]:
    """A ``spec_changed`` event as it is printed: old to new, without the stored snapshot."""
    keys = ("from", "to", "thresholds", "tokens", "rules_removed", "rules_added", "rules_changed", "rules_reworded")
    return {**{key: event.get(key) for key in keys}, "declared": event.get("declared") or {"removed": [], "added": []}}


def _pack_result(
    ctx: _Loop,
    events: Sequence[Mapping[str, Any]],
    pack: Mapping[str, Any],
    *,
    created: bool,
    rebuilt: Sequence[Mapping[str, str]] = (),
) -> dict[str, Any]:
    intent = list(pack["facts"]["intent"].values())
    return _result(
        ctx,
        "review pack",
        events,
        True,
        created=created,
        rebuilt=list(rebuilt),
        png_sha256=pack["png"]["sha256"],
        spec_hash=pack["spec"]["hash"],
        gate=pack["gate"],
        packets=_packet_rows(ctx, pack),
        spawn=SPAWN,
        warnings=list(pack["warnings"]),
        instruction_files=_instruction_files(ctx.project, intent, Path(events[0]["packet_root"])),
        spec_read=_spec_read_state(ctx),
    )


# ---------------------------------------------------------------------------------------------
# review merge
# ---------------------------------------------------------------------------------------------


@_guard
def review_merge(
    project: str | Path, *, target: str = DEFAULT_TARGET, final: bool = False
) -> tuple[dict[str, Any], int]:
    """Check the replies of the open round and write its findings. Returns the object and the exit code.

    Every packet folder must still hold exactly its files. Each reply is read from the round's
    ``replies/<pid>.json`` and checked. While any reply is missing or invalid the verb writes
    nothing and exits 1, listing those packets under ``not_run``; the harness starts one new
    reviewer for each and runs the verb again with ``final=True``, which records what is still
    missing as not run. ``final`` is not taken while no reply at all has been saved. Then
    ``findings.json`` and ``report.md`` are written and the round is merged. Exit 0 means
    merged, not clean: read ``clean``.

    The verb is taken only in state ``REVIEW``; in any other state it raises ValueError.
    Merging a merged round again prints the same result with ``changed`` false.
    """
    ctx = _context(project, target)
    _need_log(ctx, "merge")
    with _locked(ctx.dir):
        events = _verified(ctx)
        rounds = _rounds(events)
        state = _effective(ctx, events)[0]
        name = state["state"]
        number = max(rounds) if rounds else 0
        entry = rounds.get(number)
        if entry is not None and entry["merge"] is not None:
            return _merge_result(ctx, events, entry["merge"], changed=False), 0
        if name in ("ACCEPTED", "HALTED"):
            raise ValueError(
                f"This loop ended as {name}. It has no round to merge. "
                "To review again, start a new loop with --target <another name>."
            )
        if entry is None:
            raise ValueError("There is no round to merge. Run `review pack` first.")
        if name != "REVIEW":
            raise ValueError(f"The loop is in state {name}; `review merge` is taken only while a round is open.")
        folder = _round_dir(ctx.dir, number)

        pack = entry["pack"]
        readers: list[dict[str, Any]] = []
        digests: dict[str, str | None] = {}
        for packet in pack["packets"]:
            rp.check_packet_folder(packet)
            path = folder / "replies" / f"{packet['pid']}.json"
            data = path.read_bytes() if path.is_file() else None
            digests[packet["pid"]] = _sha(data) if data is not None else None
            checked = rp.check_reply(packet["lens"], data, packet)
            readers.append({"pid": packet["pid"], "lens": packet["lens"], "instance": packet["instance"], **checked})
        missing = [reader["pid"] for reader in readers if reader["status"] != "completed"]
        nothing_saved = all(digest is None for digest in digests.values())
        if missing and (not final or nothing_saved):
            errors = {reader["pid"]: reader["error"] for reader in readers}
            rows = [{**row, "error": errors[row["pid"]]} for row in _packet_rows(ctx, pack) if row["pid"] in missing]
            detail = (
                f"{len(rows)} of {len(readers)} replies are missing or invalid. Nothing was written. Start one new "
                "reviewer for each packet listed, save its reply, then run `review merge --final`."
            )
            if nothing_saved:
                detail = (
                    "No reply has been saved for this round, so no reviewer has run. Nothing was written"
                    + (", and --final was not taken" if final else "")
                    + ". Start one new reviewer for each packet listed, save its reply, then run `review merge`."
                )
            out = _result(ctx, "review merge", events, False, changed=False, final=False, detail=detail, not_run=rows)
            if not nothing_saved:
                out["next"]["argv"].append("--final")  # the retry step: what is still missing is then recorded
            return out, 1

        docs = _round_docs(ctx, {n: rounds[n] for n in rounds if n < number})
        record = rf.build_findings(
            readers,
            pack["facts"],
            target=ctx.target,
            round_no=number,
            png_sha256=pack["png"]["sha256"],
            spec_hash=pack["spec"]["hash"],
            render=ctx.dir / pack["png"]["file"],
            round_dir=folder,
            gate=pack["gate"],
            earlier=[{"round": n, **docs[n]} for n in sorted(docs)],
            diff_prev=pack["diff_prev"],
        )
        data = _pretty(record)
        _write(folder / "findings.json", data)
        _write(folder / "report.md", rf.render_report(record).encode("utf-8"))
        merge = append_event(
            ctx.dir,
            "merge",
            round=number,
            final=bool(final),
            reviewers=[
                {
                    "pid": reader["pid"],
                    "lens": reader["lens"],
                    "instance": reader["instance"],
                    "status": reader["status"],
                    "error": reader["error"],
                    "reply_sha256": digests[reader["pid"]],
                }
                for reader in readers
            ],
            lenses=record["lenses"],
            findings_sha256=_sha(data),
            counts=record["counts"],
            blocking=record["blocking"],
            clean=record["clean"],
        )
        events.append(merge)
        return _merge_result(ctx, events, merge, changed=True), 0


def _merge_result(
    ctx: _Loop, events: Sequence[Mapping[str, Any]], merge: Mapping[str, Any], *, changed: bool
) -> dict[str, Any]:
    folder = _round_dir(ctx.dir, merge["round"])
    return _result(
        ctx,
        "review merge",
        events,
        True,
        round=merge["round"],
        changed=changed,
        final=merge["final"],
        lenses=merge["lenses"],
        counts=merge["counts"],
        blocking=merge["blocking"],
        clean=merge["clean"],
        findings=str(folder / "findings.json"),
        report=str(folder / "report.md"),
    )


# ---------------------------------------------------------------------------------------------
# review resolve
# ---------------------------------------------------------------------------------------------


@_guard
def review_resolve(
    project: str | Path,
    *,
    target: str = DEFAULT_TARGET,
    decisions: str | Path | None = None,
    answer: str | None = None,
    user_words: str | None = None,
    add_rounds: int | None = None,
) -> tuple[dict[str, Any], int]:
    """Record the author's decisions on the latest merged round, or the user's answer to a stop.

    Give ``decisions`` (the path of a decisions file) or ``answer`` with ``user_words``, not both.

    A decisions file is taken for the latest merged round until the next round is packed
    (states ``RESOLVE``, ``PACK``, ``FIX_MEASURED`` and ``ASK`` for the author's own question),
    but not while the loop waits for the user's answer to another stop, and not once the loop
    has converged or ended. A file that cannot be read as a decisions
    file raises ValueError (exit 2). A file that breaks a rule is exit 1 with ``errors`` and
    nothing is written. The same decisions twice are recorded once (``changed`` false).

    An answer is ``continue`` (the loop is stuck, churning or at its cap; raises the cap to at
    least the current round plus ``add_rounds``, default 2, never above 10), ``accept`` or
    ``back`` (ends the loop; taken in ``ASK``, ``PACK`` and ``FIX_MEASURED``, and ``back`` also
    while a round is open), or ``spec-change`` (the user agrees to the changed spec; taken
    only while that spec is the one on disk). An answer the state does not allow raises
    ValueError.
    """
    ctx = _context(project, target)
    if (decisions is None) == (answer is None):
        raise ValueError("Pass --decisions FILE, or --answer with --user-words, not both.")
    _need_log(ctx, "resolve")
    with _locked(ctx.dir):
        events = _verified(ctx)
        state = loop_state(events)
        if state["state"] == "ASK" and state["reasons"] == ["spec"] and _spec_put_back(ctx, events, state):
            gone = _withdrawal(events, state["spec_change"]["from"])
            events.append(append_event(ctx.dir, "spec_changed", **{k: gone[k] for k in ("from", "to", "withdrawn")}))
        if decisions is not None:
            if user_words is not None or add_rounds is not None:
                raise ValueError("--user-words and --add-rounds go with --answer, not with --decisions.")
            return _resolve_decisions(ctx, events, Path(decisions))
        return _resolve_answer(ctx, events, answer, user_words, add_rounds)


def _resolve_decisions(ctx: _Loop, events: list[dict[str, Any]], path: Path) -> tuple[dict[str, Any], int]:
    command = "review resolve"
    # The log's own state: a converged loop takes no other decisions, also while its render is changed on disk.
    state = loop_state(events)
    rounds = _rounds(events)
    name, number = state["state"], state["round"]
    latest = rounds.get(number)
    refusal = ValueError(
        f"The loop is in state {name}; it takes no decisions file now. Decisions are taken for the latest merged "
        "round until the next round is packed, and not while the loop waits for the user's answer to a stop, "
        "nor once it has converged or ended. Run `review status` to see what is next."
    )
    if latest is None or latest["merge"] is None:
        raise refusal
    if not path.is_file():
        raise FileNotFoundError(f"Decisions file not found: {path}")
    parsed = _read_json(path, "The decisions file")
    folder = _round_dir(ctx.dir, number)
    record = _read_json(folder / "findings.json")
    checked = rf.validate_decisions(parsed, record)
    ignored = [key.encode("utf-8", "replace").decode("utf-8") for key in checked["ignored_keys"]]
    last = latest["resolve"]
    recorded = checked["counts"]
    data = _encoded(checked["decisions"]) + b"\n" if checked["ok"] else None
    if data is not None and last is not None and last["decisions_sha256"] == _sha(data):
        # The same decisions again: the step already worked, whatever state it led to.
        return _result(ctx, command, events, True, changed=False, recorded=recorded, ignored_keys=ignored), 0
    if name not in ("RESOLVE", "PACK", "FIX_MEASURED") and (name, state["reasons"]) != ("ASK", ["question"]):
        raise refusal
    errors = [{"id": error["id"], "error": error["error"]} for error in checked["errors"]]
    if checked["exit"] == rf.UNREADABLE:
        unreadable = [error for error in checked["errors"] if error["exit"] == rf.UNREADABLE]
        text = " ".join(f"{error['id']}: {error['error']}" if error["id"] else error["error"] for error in unreadable)
        raise ValueError(f"The decisions file cannot be used. {text}")
    if data is None:
        detail = (
            "The decisions file breaks a rule. Nothing was written. Correct the listed entries and run the verb again."
        )
        return _result(ctx, command, events, False, changed=False, detail=detail, errors=errors), 1
    # The event is the commit. The new decisions wait beside the old ones until it is written,
    # so a stop at any point leaves files the log agrees with, and the verb can be run again.
    _write(folder / PENDING_DECISIONS, data)
    events.append(
        append_event(
            ctx.dir,
            "resolve",
            round=number,
            decisions_sha256=_sha(data),
            purpose_match=checked["purpose_match"],
            counts=recorded,
        )
    )
    _finish_resolve(ctx.dir, events)
    more = {"decisions": str(folder / "decisions.json"), "report": str(folder / "report.md")}
    return _result(ctx, command, events, True, changed=True, recorded=recorded, ignored_keys=ignored, **more), 0


def _resolve_answer(
    ctx: _Loop, events: list[dict[str, Any]], answer: str | None, user_words: str | None, add_rounds: int | None
) -> tuple[dict[str, Any], int]:
    if answer not in ANSWERS:
        raise ValueError(f"--answer is one of: {', '.join(ANSWERS)}.")
    if not isinstance(user_words, str) or not user_words.strip():
        raise ValueError("--answer needs --user-words: what the user said, in their own words.")
    if add_rounds is not None and (answer != "continue" or not _is_int(add_rounds) or not 0 <= add_rounds <= MAX_CAP):
        raise ValueError(f"--add-rounds goes with --answer continue and is a whole number from 0 to {MAX_CAP}.")
    state = _effective(ctx, events)[0]
    name, reasons, number, cap = state["state"], state["reasons"], state["round"], state["cap"]
    fields: dict[str, Any] = {"add_rounds": None, "spec_hash": None}

    def refuse(when: str) -> ValueError:
        return ValueError(
            f"The answer '{answer}' is taken only when {when}. The loop is in state {name}"
            + (f" ({', '.join(reasons)})" if reasons else "")
            + ". Run `review status` to see what is next."
        )

    if answer == "continue":
        if name != "ASK" or not set(reasons) & {"cap", "stuck", "churn"}:
            raise refuse("the loop has stopped because it is stuck, churning or at its cap")
        add = DEFAULT_ADD_ROUNDS if add_rounds is None else add_rounds
        if "cap" in reasons and add < 1:
            raise ValueError("The loop is at its cap: --add-rounds must be at least 1 to continue.")
        if number + add > MAX_CAP and number + add > cap:
            room = MAX_CAP - number
            raise ValueError(
                f"The cap cannot pass {MAX_CAP} rounds. "
                + (f"Use --add-rounds {room} or less, or" if room >= 1 else "Use")
                + " --answer accept or --answer back."
            )
        cap = max(cap, number + add)
        fields["add_rounds"] = add
    elif answer in ("accept", "back"):
        # "back" is also the way out of a round that cannot be merged.
        if name not in ("ASK", "PACK", "FIX_MEASURED") and not (answer == "back" and name == "REVIEW"):
            when = "the loop waits for the user, for the next pack or for a render that passes the measured gate"
            raise refuse(when + (", or while a round is open" if answer == "back" else ""))
    else:
        if name != "ASK" or "spec" not in reasons:
            raise refuse("a spec change waits for the user")
        agreed = state["spec_change"]["to"]
        if _spec_hash_now(ctx.project) != agreed:
            raise ValueError(
                "The spec on disk is not the changed spec the user was shown: it was edited again, or it cannot "
                "be read. Nothing was recorded. Run `review pack` to see what differs now."
            )
        fields["spec_hash"] = agreed
    event = append_event(
        ctx.dir, "answer", round=number, answer=answer, cap=cap, user_words=user_words.strip(), **fields
    )
    events.append(event)
    return _result(ctx, "review resolve", events, True, changed=True, answer=answer, cap=cap), 0


# ---------------------------------------------------------------------------------------------
# review status
# ---------------------------------------------------------------------------------------------


def _staleness(ctx: _Loop, events: Sequence[Mapping[str, Any]], state: Mapping[str, Any]) -> tuple[bool, bool, bool]:
    """Whether the render, and the spec, differ from what the last round was opened with.

    The third value says that the render file is no longer where it was packed. That is not
    a changed render: a file that was moved, renamed or removed shows no other image, and the
    image that was reviewed is the round's own copy.

    These are the tests ``review pack`` applies, so the two verbs agree. A render file whose
    bytes changed is stale only when its pixels did (the copy without metadata has another
    hash). Changed spec files need to validate against the same approved spec hash.
    """
    pack = _last_pack(events)
    if pack is None:
        return False, False, False
    source = Path(pack["source"]["path"])
    missing = not source.is_file()
    stale_render = False
    if not missing:
        try:
            data = source.read_bytes()
            if _sha(data) != pack["source"]["sha256"]:
                stale_render = _sha(_sanitised(source, data)) != pack["png"]["sha256"]
        except (ValueError, OSError):
            stale_render = True
    # Older versions could open a round with a required file missing.
    recorded = pack["spec"]
    stale_spec = (
        any(recorded["files"].get(name) is None for name in rp.SPEC_FILES)
        or state["spec_hash"] != recorded["hash"]
        or (not _same_spec_files(ctx.project, pack) and _spec_hash_now(ctx.project) != recorded["hash"])
    )
    return stale_render, stale_spec, missing


def _other_targets(ctx: _Loop) -> list[dict[str, Any]]:
    """The other review loops of this project, each with its state and round, read from its log alone."""
    found: list[dict[str, Any]] = []
    for entry in sorted(ctx.dir.parent.iterdir()) if ctx.dir.parent.is_dir() else []:
        if entry.name == ctx.target or not re.fullmatch(TARGET_PATTERN, entry.name):
            continue
        if not (entry / LOG_NAME).is_file():
            continue
        try:
            other = loop_state(read_log(entry))
            row = {"target": entry.name, "state": other["state"], "reasons": other["reasons"], "round": other["round"]}
        except ValueError:
            row = {"target": entry.name, "state": "INTEGRITY", "reasons": [], "round": None}
        found.append(row)
    return found


def _human_gate(
    ctx: _Loop,
    events: Sequence[Mapping[str, Any]],
    state: Mapping[str, Any],
    docs: Mapping[int, Mapping[str, Any]],
    stale: tuple[bool, bool, bool],
) -> dict[str, Any]:
    """What the user must be shown before the work is called done (see ``review_status``)."""
    rounds = _rounds(events)
    kept: list[dict[str, Any]] = []
    kept_by_agent = fixed = reopened = 0
    for number in sorted(docs):
        findings = (docs[number]["findings"] or {}).get("findings", [])
        reopened += sum(finding["status"] == "reopened" for finding in findings)
        by_id = {finding["id"]: finding for finding in findings}
        for item, entry in ((docs[number]["decisions"] or {}).get("decisions") or {}).items():
            if entry["decision"] == "fix":
                fixed += 1
            elif entry["decision"] == "keep" and entry.get("user_words"):
                again = sum(
                    finding.get("ref") == item and finding["status"] == "settled"
                    for later in sorted(docs)
                    if later > number
                    for finding in (docs[later]["findings"] or {}).get("findings", [])
                )
                kept.append(
                    {
                        "id": item,
                        "round": number,
                        "severity": by_id[item]["severity"] if item in by_id else None,
                        "class": by_id[item]["class"] if item in by_id else None,
                        "user_words": entry["user_words"],
                        "raised_again": again,
                    }
                )
            elif entry["decision"] == "keep":
                kept_by_agent += 1
    answers = [event for event in events if event["ev"] == "answer"]
    changes = {
        event["to"]: event for event in events if event["ev"] == "spec_changed" and event.get("withdrawn") is not True
    }
    statuses = _spec_statuses(ctx.project)
    pack = rounds[max(rounds)]["pack"] if rounds else None
    reviewers = []
    for number in sorted(rounds):
        merge = rounds[number]["merge"]
        if merge is not None:
            done = sum(reviewer["status"] == "completed" for reviewer in merge["reviewers"])
            reviewers.append({"round": number, "completed": done, "not_run": len(merge["reviewers"]) - done})
    measure = pack["gate"]["measure"] if pack is not None else {}
    intent = list(pack["facts"]["intent"].values()) if pack is not None else []
    packet_root = Path(state["packet_root"]) if isinstance(state["packet_root"], str) else None
    return {
        "kept_on_user_words": kept,
        "kept_by_agent": kept_by_agent,
        "fixed": fixed,
        "reopened": reopened,
        "spec": {
            "hash": state["spec_hash"],
            "approved": all(status == "approved" for status in statuses.values()),
            "status": statuses,
            "changes_acknowledged": [
                {
                    "from": changes[event["spec_hash"]]["from"] if event["spec_hash"] in changes else None,
                    "to": event["spec_hash"],
                    "user_words": event["user_words"],
                }
                for event in answers
                if event["answer"] == "spec-change"
            ],
        },
        "spec_read": _spec_read_state(ctx),
        "reviewers": reviewers,
        "measure": {key: measure.get(key) for key in ("not_measured", "not_applicable")},
        "cap": {
            "start": state["cap_start"],
            "now": state["cap"],
            "answers": [
                {"round": event["round"], "answer": event["answer"], "user_words": event["user_words"]}
                for event in answers
                if event["answer"] != "spec-change"
            ],
        },
        "instruction_files": _instruction_files(ctx.project, intent, packet_root),
        "packet_root": {
            "path": str(packet_root) if packet_root is not None else None,
            "other_entries": _packet_root_extras(packet_root),
        },
        "packets_rebuilt": [
            {"round": event["round"], **{key: entry.get(key) for key in ("pid", "file", "problem")}}
            for event in events
            if event["ev"] == "repaired"
            for entry in event["packets"]
        ],
        "other_targets": _other_targets(ctx),
        "stale_render": stale[0],
        "stale_spec": stale[1],
        "render_missing": stale[2],
    }


def _packet_root_extras(root: Path | None, limit: int = 20) -> list[str]:
    """Names in the packet root that are not packet folders, at most twenty.

    A reviewer is told to open only its own folder, but the folder above it is one step away.
    """
    if root is None or not root.is_dir():
        return []
    extras = sorted(entry.name for entry in root.iterdir() if not (entry.is_dir() and rp.is_packet_id(entry.name)))
    return extras[:limit]


def review_status(
    project: str | Path, *, target: str = DEFAULT_TARGET, after: str | None = None
) -> tuple[dict[str, Any], int]:
    """Say where the loop stands and what to do next. Reads only; never writes a file.

    ``after`` is a ``log_head`` printed by an earlier call: when the log no longer contains
    it, the log was cut or rewritten, and the state is ``INTEGRITY``.

    Returns the stdout object and the exit code: 0 only when the state is ``CONVERGED``, else
    1. A script must read ``state``; the exit code cannot tell "go on" from "ask the user".

    The object carries ``state``, ``reasons``, ``reason``, ``wait_for_user``, ``round``,
    ``cap``, ``stale_render``, ``stale_spec``, ``render_missing`` (the packed file was moved
    or removed, which changes no state), ``rounds`` (one row per round), ``pending``
    (packets with no saved reply), ``undecided`` (blocking findings with no decision),
    ``questions`` (the author's questions for the user), ``fixes`` (the fixes to apply before
    the next pack), ``failures`` and ``tier0`` (the last measured failure), ``spec_change``,
    ``reviewers_started`` (the cost so far) and ``human_gate``: what was kept on whose words,
    what was fixed and raised again, which reviewers ran, how the cap moved, where the packets
    are built and what else lies there, and which packet files ``review pack`` built again.
    The agent shows ``human_gate`` to the user before calling the work done.
    """
    ctx = _context(project, target)
    if after is not None and (not isinstance(after, str) or not _HEAD.fullmatch(after)):
        raise ValueError("--after is a log_head: 64 hex characters, as an earlier call printed it.")
    if not (ctx.dir / LOCK_NAME).is_file():
        return _status(ctx, after)  # taking the lock would create its file, and status never writes
    with _locked(ctx.dir):
        return _status(ctx, after)


def _status(ctx: _Loop, after: str | None) -> tuple[dict[str, Any], int]:
    try:
        events, heads = _log_lines(ctx.dir)
        if after is not None and after != ZERO_HEAD and after not in heads:
            raise IntegrityError(f"The log was truncated or rewritten since {after}. {NO_TRUST}")
        events = verify_log(ctx.dir)
        return _status_body(ctx, events)
    except ValueError as exc:
        text = str(exc) if isinstance(exc, IntegrityError) else f"{exc} {NO_TRUST}"
        return {
            "ok": False,
            "command": "review status",
            "target": ctx.target,
            "dir": str(ctx.dir),
            "state": "INTEGRITY",
            "reasons": [],
            "reason": text,
            "wait_for_user": True,
            "round": None,
            "human_gate": {"trusted": False, "reason": text},
            "log_head": None,
            "next": {"action": "INTEGRITY", "argv": None, "needs_render": False},
        }, 1


@_guard
def _status_body(ctx: _Loop, events: list[dict[str, Any]]) -> tuple[dict[str, Any], int]:
    state, stale = _effective(ctx, events)
    rounds = _rounds(events)
    docs = _round_docs(ctx, rounds)
    name, number = state["state"], state["round"]
    latest = rounds[number] if number else None
    folder = _round_dir(ctx.dir, number) if number else None
    pending: list[dict[str, Any]] = []
    undecided: list[str] = []
    questions: list[dict[str, Any]] = []
    fixes: list[dict[str, Any]] = []
    if name == "REVIEW":
        pending = [row for row in _packet_rows(ctx, latest["pack"]) if not Path(row["reply"]).is_file()]
    if latest is not None and latest["merge"] is not None:
        found = docs[number]["findings"]["findings"]
        decided = (docs[number]["decisions"] or {}).get("decisions") or {}
        if name == "RESOLVE":
            undecided = [finding["id"] for finding in found if finding["blocking"]]
        if name == "ASK":
            questions = [
                {"id": item, "question": entry.get("question")}
                for item, entry in decided.items()
                if entry["decision"] == "ask"
            ]
        if name == "PACK":
            fixes = [
                {"id": item, "change": entry.get("change"), "cells": entry.get("cells")}
                for item, entry in decided.items()
                if entry["decision"] == "fix"
            ]
    measured = state["measured"] or {}
    started = [
        len(rounds[n]["pack"]["packets"])
        + (
            sum(reviewer["status"] != "completed" for reviewer in rounds[n]["merge"]["reviewers"])
            if rounds[n]["merge"] is not None and rounds[n]["merge"]["final"]
            else 0
        )
        for n in sorted(rounds)
    ]
    merged = latest is not None and latest["merge"] is not None
    row_keys = ("n", "png_sha256", "spec_hash", "clean", "blocker", "major", "nit", "not_run", "fixes", "kept")
    result = {
        "ok": name == "CONVERGED",
        "command": "review status",
        "target": ctx.target,
        "dir": str(ctx.dir),
        "state": name,
        "reasons": state["reasons"],
        "reason": state["reason"],
        "wait_for_user": name in WAIT_STATES,
        "round": number,
        "cap": state["cap"],
        "stale_render": stale[0],
        "stale_spec": stale[1],
        "render_missing": stale[2],
        "rounds": [{key: row[key] for key in row_keys} for row in state["rounds"]],
        "pending": pending,
        "spawn": SPAWN,
        "undecided": undecided,
        "questions": questions,
        "fixes": fixes,
        "failures": list(measured.get("failures", [])),
        "tier0": list(measured.get("tier0", [])),
        "spec_change": _change(state["spec_change"]) if state["spec_change"] is not None else None,
        "findings": str(folder / "findings.json") if merged else None,
        "report": str(folder / "report.md") if merged else None,
        "reviewers_started": {"rounds": started, "total": sum(started)},
        "human_gate": _human_gate(ctx, events, state, docs, stale),
        "log_torn": log_torn(ctx.dir),
        "log_head": log_head(ctx.dir),
        "next": _next(ctx, state, events),
    }
    return result, 0 if name == "CONVERGED" else 1


# ---------------------------------------------------------------------------------------------
# review spec
# ---------------------------------------------------------------------------------------------


@_guard
def review_spec(
    project: str | Path, *, target: str = DEFAULT_TARGET, packet_root: str | Path | None = None
) -> tuple[dict[str, Any], int]:
    """Have two readers describe the image the spec calls for, and list where they differ.

    Runs before the user approves the spec; drafts are allowed. Two packets are built, each
    with the three spec files and a prompt, under the default packet folder of the target or
    under ``packet_root``. The harness starts one new reader per packet and saves each reply
    to the ``reply`` path printed. This verb keeps no log: its state is the files present.

    Returns the object and the exit code. ``state`` is ``SPEC_ERRORS`` (the spec does not
    validate; exit 1), ``REVIEW`` (a reply is missing or invalid; ``pending`` lists them;
    exit 1), ``QUESTIONS`` (the readers differ or had to decide something; exit 1) or
    ``AGREED`` (exit 0). Every question goes to the user; nothing in the spec is changed here.
    A changed spec has a new hash, so it gets a new folder and new readers.
    """
    ctx = _context(project, target)
    command = "review spec"
    spec = load_spec(ctx.project)
    base = {"command": command, "target": ctx.target, "dir": str(ctx.dir)}
    items = open_items(spec)
    errors = [*items["errors"], *(f"Missing required file: {name}" for name in items["missing"])]
    if errors:
        after = {"action": "SPEC_ERRORS", "argv": ["spec", "validate", str(ctx.project)], "needs_render": False}
        return {"ok": False, **base, "state": "SPEC_ERRORS", "errors": errors, "next": after}, 1
    spec_hash = spec["hash"]
    if not isinstance(spec_hash, str) or not re.fullmatch(r"[0-9a-f]{12,}", spec_hash):
        raise ValueError("The project spec has no usable hash.")
    folder = ctx.dir / "spec-read" / spec_hash[:12]
    root = _packet_root(packet_root) or rp.default_packet_root(ctx.project, ctx.target)
    path_lint = rp.lint_packet_path(root)
    if not path_lint["ok"]:
        raise ValueError(path_lint["error"])
    (folder / "replies").mkdir(parents=True, exist_ok=True)
    again = ["review", "spec", str(ctx.project), "--target", ctx.target]
    if packet_root is not None:
        again += ["--packet-root", str(root)]
    base.update(spec_hash=spec_hash, folder=str(folder))
    with _locked(ctx.dir):
        readers: list[dict[str, Any]] = []
        built: list[dict[str, Any]] = []
        try:
            for instance in rp.SPEC_READ_INSTANCES:
                packet = rp.build_packet(
                    root,
                    lens="spec-read",
                    instance=instance,
                    pid=rp.spec_read_packet_id(spec_hash, instance),
                    spec=spec,
                    project=ctx.project,
                )
                built.append(packet)
                lint = rp.lint_packet(packet)
                if not lint["ok"]:
                    raise ValueError(lint["error"])
        except BaseException:
            for packet in built:
                rp.remove_packet(packet)
            raise
        for packet in built:
            reply = folder / "replies" / f"{packet['pid']}.json"
            data = reply.read_bytes() if reply.is_file() else None
            checked = rp.check_reply("spec-read", data, packet)
            readers.append(
                {
                    "pid": packet["pid"],
                    "instance": packet["instance"],
                    "prompt": str(Path(packet["dir"]) / "prompt.md"),
                    "reply": str(reply),
                    "schema": rp.reply_schema("spec-read", packet),
                    "reply_sha256": _sha(data) if data is not None else None,
                    "status": checked["status"],
                    "error": checked["error"],
                    "checked": checked["reply"],
                }
            )
        pending = [
            {key: reader[key] for key in ("pid", "instance", "prompt", "reply", "error", "schema")}
            for reader in readers
            if reader["status"] != "completed"
        ]
        if pending:
            after = {"action": "REVIEW", "argv": again, "needs_render": False}
            return {
                "ok": False,
                **base,
                "state": "REVIEW",
                "pending": pending,
                "spawn": SPAWN,
                "warnings": path_lint["warnings"],
                "next": after,
            }, 1
        compared = rf.compare_spec_reads(readers[0]["checked"], readers[1]["checked"])
        stored = {
            "schema": SCHEMA,
            "spec_hash": spec_hash,
            "read_key": _spec_read_key(ctx.project),
            "brief_words": built[0]["brief_words"],
            "readers": [{key: reader[key] for key in ("pid", "instance", "reply_sha256")} for reader in readers],
            **compared,
        }
        _write(folder / "spec-read.json", _pretty(stored))
        _write(folder / "spec-read.md", rf.render_spec_read(compared, spec_hash).encode("utf-8"))
    agreed = compared["agreed"] is True
    return {
        "ok": agreed,
        **base,
        "state": "AGREED" if agreed else "QUESTIONS",
        "questions": compared["questions"],
        "gists": compared["gists"],
        "result": str(folder / "spec-read.json"),
        "report": str(folder / "spec-read.md"),
        "warnings": path_lint["warnings"],
        "next": {"action": "AGREED" if agreed else "ASK", "argv": None, "needs_render": False},
    }, 0 if agreed else 1
