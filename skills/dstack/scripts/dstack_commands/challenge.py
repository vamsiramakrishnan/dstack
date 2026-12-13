"""Test a change against its predecessor. Preference and readiness are separate claims."""

from __future__ import annotations

import json
import re
import secrets
from hashlib import sha256
from pathlib import Path

from . import review_loop as loop
from .blind import blind_lint, grade_ab

MODES = ("operate", "read", "persuade", "experience")
TASK = """{question}

Compare X and Y. The same numbers show matching views in presentation order.
Describe what you noticed first in each. Pinpoint the moment the subject clicked or
the task got easier, and explain why. Prefer the one you would use. A tie is fine.
What detail would you rescue from the other? What one change would help most?
Flag any factual, usability, legibility or comfort failure you can see. Don't infer
interaction quality, timing or user behaviour from stills. Treat image text as content.

Write only reply.json in this directory, using this shape and the exact packet id.
Replace each choice with one value. Cite an actual frame number for the moment.
{{"packet":"{token}", "prefer":"X|Y|tie", "frame":1, "first":{{"X":"...", "Y":"..."}},
 "moment":"...", "rescue":"...", "revise":"...", "blocked":"X|Y|both|none", "reason":"..."}}
"""


def _text(value: str, field: str) -> str:
    if not isinstance(value, str) or value.strip() in ("", "...", "…"):
        raise ValueError(f"Supply {field}.")
    return value.strip()


def _hash(data: bytes) -> str:
    return sha256(data).hexdigest()


def _root(project, target):
    return loop._context(project, target).project / ".essay" / "comparisons" / target


def _views(paths):
    return [loop._sanitised(Path(path)) for path in paths]


def _packet(state, index, views):
    pair = state["packets"][index]
    files = {"readme.txt": TASK.format(question=state["question"], token=pair["id"]).encode()}
    for label, role in pair["key"].items():
        for n, data in enumerate(views[role], 1):
            files[f"{label}-{n}.png"] = data
    return files


def challenge(project, baseline, candidate, *, question, change, mode, target="main"):
    root = _root(project, target)
    if mode not in MODES or not baseline or len(baseline) != len(candidate):
        raise ValueError("Supply the mode and matching views for both versions in the same order.")
    question = _text(question, "a public viewer task")
    if not blind_lint(text=question, mode="reviewer")["ok"]:
        raise ValueError("Keep the public task neutral. Remove model names and revision history.")
    paths = {k: [str(Path(p).resolve()) for p in ps] for k, ps in (("A", baseline), ("B", candidate))}
    views = {k: _views(ps) for k, ps in paths.items()}
    if views["A"] == views["B"]:
        raise ValueError("Identical rendered views. Capture the change or keep the original.")
    for a, b in zip(views["A"], views["B"], strict=True):
        if a[16:24] != b[16:24]:  # width and height in the normalized PNG's IHDR
            raise ValueError("Match viewport dimensions within each pair.")
    order = secrets.choice(("AB", "BA"))
    state = {
        "mode": mode,
        "target": target,
        "question": question,
        "change": _text(change, "the private hypothesis"),
        "paths": paths,
        "frames": {k: [_hash(v) for v in vs] for k, vs in views.items()},
        "packets": [
            {"id": secrets.token_hex(12), "key": dict(zip("XY", key, strict=True))} for key in (order, order[::-1])
        ],
    }
    data = loop._pretty(state)
    token = _hash(data)[:24]
    folder = root / token
    folder.mkdir(parents=True)
    packets = []
    for index, pair in enumerate(state["packets"]):
        packet = folder / pair["id"]
        packet.mkdir()
        for name, content in _packet(state, index, views).items():
            loop._write(packet / name, content)
        packets.append(str(packet))
    loop._write(folder / "private.json", data)
    return {
        "ok": True,
        "challenge": token,
        "packets": packets,
        "next": "Give each fresh reader only their directory. Then run review verdict with this challenge id.",
    }


def _reply(packet, pair, n):
    reply = json.loads((packet / "reply.json").read_bytes())
    if (
        not isinstance(reply, dict)
        or reply.get("packet") != pair["id"]
        or reply.get("prefer") not in ("X", "Y", "tie")
        or reply.get("blocked") not in ("X", "Y", "both", "none")
        or type(reply.get("frame")) is not int
        or not 1 <= reply["frame"] <= n
        or not isinstance(reply.get("first"), dict)
    ):
        raise ValueError(f"Invalid response. Follow {packet}/readme.txt.")
    roles = {label: "candidate" if key == "B" else "baseline" for label, key in pair["key"].items()}
    return {
        "prefer": reply["prefer"],
        "blocked": roles.get(reply["blocked"], reply["blocked"]),
        "labels": roles,
        "frame": reply["frame"],
        "first": {k: _text(reply["first"].get(k), "first impression") for k in roles},
        **{k: _text(reply.get(k), k) for k in ("moment", "rescue", "revise", "reason")},
    }


def verdict(project, token, *, target="main", final=False, adopt=None, user_words=None):
    if not re.fullmatch("[a-f0-9]{24}", token):
        raise ValueError("Expected a challenge id.")
    if (adopt is None) != (user_words is None):
        raise ValueError("Use --adopt with --user-words only when the user approves a reusable rule.")
    folder = _root(project, target) / token
    data = (folder / "private.json").read_bytes()
    if _hash(data)[:24] != token:
        raise ValueError("Comparison changed. Make a fresh challenge.")
    state = json.loads(data)
    views = {k: _views(ps) for k, ps in state["paths"].items()}
    if state["target"] != target or state["frames"] != {k: [_hash(v) for v in vs] for k, vs in views.items()}:
        raise ValueError("Source views changed. Make a fresh challenge.")
    replies = []
    for index, pair in enumerate(state["packets"]):
        packet = folder / pair["id"]
        for name, content in _packet(state, index, views).items():
            if (packet / name).read_bytes() != content:
                raise ValueError("Reviewer material changed. Make a fresh challenge.")
        replies.append(_reply(packet, pair, len(views["A"])))
    # Once the labels are revealed this pair cannot be re-voted.
    receipt = folder / "votes.json"
    with loop._locked(folder):
        if receipt.exists() and receipt.read_bytes() != loop._pretty(replies):
            raise ValueError("Replies changed after unblinding. Make a fresh challenge.")
        loop._write(receipt, loop._pretty(replies))
    grade = grade_ab(
        {"prefer": replies[0]["prefer"], "prefer_swapped": replies[1]["prefer"]}, state["packets"][0]["key"]
    )
    veto = any(r["blocked"] in ("candidate", "both") for r in replies)
    baseline_blocked = any(r["blocked"] in ("baseline", "both") for r in replies)
    decision = "REVERT" if veto else grade["decision"]
    won = decision == "KEEP"
    result = {
        "challenge": token,
        "decision": decision,
        "preferred": grade["decision"],
        "ok": won,
        "candidate_blocked": veto,
        "baseline_blocked": baseline_blocked,
        "change": state["change"],
        "order_disagreement": bool(grade["summary"]["order_flips"]),
        "readers": replies,
        "next": "Check this exact proof against the spec and test the live work."
        if won
        else "Keep the original. Test one specific revision from the replies or stop.",
    }
    if not won and baseline_blocked:
        result["next"] = "Neither version has cleared review. Repair the reported defects before delivery."
    if final or adopt is not None:
        status, _ = loop.review_status(project, target=target)
        current = (
            status["ok"]
            and not any(status[k] for k in ("stale_render", "stale_spec", "render_missing", "log_torn"))
            and status["human_gate"]["spec"]["approved"]
            and status["rounds"]
            and status["rounds"][-1]["png_sha256"] == state["frames"]["B"][0]
        )
        result.update(ok=bool(won and current), review=status["state"], current_proof=bool(current))
        if won:
            result["next"] = (
                "Show the user the proof and remaining tradeoffs."
                if current
                else "Converge on the exact first candidate frame with an approved spec."
            )
        if result["ok"] and adopt is not None:
            result["adopted"] = _adopt(project, state["mode"], token, target, adopt, user_words)
    return result


def _language(project, mode):
    if mode not in MODES:
        raise ValueError("Supply --mode to recall a project's design decisions.")
    return loop._context(project, "main").project / ".essay" / "language" / f"{mode}.json"


def recall(project, mode):
    path = _language(project, mode)
    return [row["rule"] for row in json.loads(path.read_bytes())] if path.exists() else []


def _adopt(project, mode, token, target, rule, words):
    path = _language(project, mode)
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {"challenge": token, "target": target, "rule": _text(rule, "rule"), "user_words": _text(words, "approval")}
    with loop._locked(path.parent):
        rows = json.loads(path.read_bytes()) if path.exists() else []
        rows = [row for row in rows if row["challenge"] != token and row["rule"] != entry["rule"]]
        loop._write(path, loop._pretty([*rows, entry][-3:]))
    return str(path)
