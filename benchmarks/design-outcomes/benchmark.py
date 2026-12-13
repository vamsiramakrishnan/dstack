#!/usr/bin/env python3
"""Offline collection and blind evaluation of matched dstack design runs."""
import argparse
import hashlib
import html
import json
import math
import os
import random
import re
import secrets
import sys
import tempfile
from collections import Counter
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
ARMS = ("stock", "current", "candidate")
JUDGES = ("R1", "R2", "R3", "R4", "R5", "R6")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def fingerprint(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def stimuli(public):
    """Only ballots may change after the reviewer and viewer packets are prepared."""
    return {path.relative_to(public).as_posix(): digest(path) for path in public.rglob("*")
            if path.is_file() and path.name != "ballot.json"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def number(value, label, *, integer=False, positive=False):
    require(type(value) in (int, float) and math.isfinite(value) and value >= 0, f"Invalid {label}")
    if integer:
        require(type(value) is int, f"{label} must be an integer")
    if positive:
        require(value > 0, f"{label} must be positive")
    return value


def init(study, protocol_path, briefs_path=None):
    p = read(protocol_path)
    for name in ("host_build", "browser_build"):
        require(isinstance(p.get(name), str) and p[name].strip() and "REPLACE" not in p[name], f"Pin {name}")
    require(isinstance(p.get("models"), dict) and p["models"].get("reasoning"), "Pin model IDs by role")
    for role, name in p["models"].items():
        require(isinstance(name, str) and name.strip() and "REPLACE" not in name, f"Pin model for {role}")
    for name in ("baseline_commit", "candidate_commit"):
        require(re.fullmatch(r"[0-9a-f]{40}", p.get(name, "")), f"Pin {name} to an exact commit")
    require(p["baseline_commit"] != p["candidate_commit"], "Baseline and candidate commits must differ")
    for name in ("width", "height", "viewers_per_arm", "max_turns"):
        number(p[name], name, integer=True, positive=True)
    for name in ("max_usd", "max_minutes"):
        number(p[name], name, positive=True)
    require(p["dpr"] == 1, "Capture at device scale factor 1")
    briefs = read(Path(briefs_path) if briefs_path is not None else (HERE / "briefs.json"))
    seed = secrets.randbits(128)
    plan = {"protocol": p, "briefs": briefs, "seed": seed}
    rng = random.Random(seed)
    rows = []
    for brief in briefs:
        for arm in ARMS:
            rows.append({
                "brief": brief["id"], "arm": arm, "status": "pending", "failure": "",
                "before": "", "after": "", "artifact": "", "evidence": "",
                "human_minutes": None, "elapsed_minutes": None, "spend_usd": None, "turns": None,
                "accepted": None, "protected": dict.fromkeys(brief["locks"], "unverified"),
            })
    rng.shuffle(rows)
    study.mkdir(parents=True, exist_ok=False)
    write(study / "plan.json", plan)
    write(study / "runs.json", {"plan_hash": fingerprint(plan), "runs": rows})


def evidence_file(study, name, field):
    require(isinstance(name, str) and bool(name.strip()) and not Path(name).is_absolute(), f"Supply relative {field}")
    path = (study / name).resolve()
    require(path.is_relative_to(study.resolve()) and path.is_file(), f"Missing study-local {field}: {name}")
    return path


def check_runs(study, plan, log):
    require(log["plan_hash"] == fingerprint(plan), "Plan changed after initialization")
    briefs = {b["id"]: b for b in plan["briefs"]}
    p = plan["protocol"]
    expected = {(b, a) for b in briefs for a in ARMS}
    rows = {}
    for row in log["runs"]:
        k = row["brief"], row["arm"]
        require(k in expected and k not in rows, f"Unexpected or duplicate run {k}")
        rows[k] = row.copy()
        r = rows[k]
        require(r["status"] in ("complete", "failed"), f"Unfinished run {k}")
        for name in ("human_minutes", "elapsed_minutes", "spend_usd", "turns"):
            number(r[name], f"{k} {name}", integer=(name == "turns"))
        require(type(r["accepted"]) is bool, f"Record sponsor acceptance for {k}")
        require(set(r["protected"]) == set(briefs[k[0]]["locks"]), f"Missing protected checks for {k}")
        require(all(v in ("pass", "fail", "unverified") for v in r["protected"].values()), f"Invalid check for {k}")
        submitted = {"evidence": evidence_file(study, r["evidence"], "private run evidence")}
        if r["status"] == "complete":
            for field in ("before", "after", "artifact"):
                submitted[field] = evidence_file(study, r[field], field)
        else:
            require(isinstance(r["failure"], str) and r["failure"].strip(), f"Record reason for failed {k}")
            require(not r["accepted"], f"Failed run cannot be accepted: {k}")
        r["sha256"] = {field: digest(source) for field, source in submitted.items()}
        r["over_cap"] = any(r[m] > p[cap] for m, cap in (
            ("spend_usd", "max_usd"), ("elapsed_minutes", "max_minutes"), ("turns", "max_turns")))
        r["eligible"] = r["status"] == "complete" and not r["over_cap"]
    require(set(rows) == expected, "Each brief needs all three arms, including failed attempts")
    return rows


def clean_capture(src, target, size):
    with Image.open(src) as im:
        require(im.format == "PNG" and im.size == size and getattr(im, "n_frames", 1) == 1,
                f"Use a single, matched-size PNG capture: {src}")
        rgba = im.convert("RGBA")
        require(rgba.getextrema()[3] == (255, 255), f"Capture must be opaque: {src}")
        rgb = rgba.convert("RGB")
        # Reconstruct pixels so ICC, EXIF, filenames, text chunks and trailing bytes cannot travel.
        Image.frombytes("RGB", rgb.size, rgb.tobytes()).save(target, format="PNG")


def token(rng):
    return f"{rng.getrandbits(96):024x}"


def comparison_html(brief):
    e = html.escape
    panels = []
    for slot in ("X", "Y"):
        panels.append(f"<section><h2>{slot}</h2>" + "".join(
            f"<h3>{stage}</h3><img alt='{stage} capture for {slot}' src='{slot}-{stage}.png'>"
            for stage in ("before", "after")) + "</section>")
    return ("<!doctype html><meta charset=utf-8><title>Design review</title>"
            "<style>body{font:16px system-ui;margin:2em}main{display:grid;grid-template-columns:1fr 1fr;gap:1em}"
            "img{width:100%;height:auto}section{min-width:0}</style><h1>Design review</h1>"
            f"<p>{e(brief['brief'])}</p><p>Requested edit: {e(brief['correction'])}</p>"
            "<p>Which design best communicates the brief and carries the direction through the edit? "
            "Record X, Y or TIE and one observation in your ballot. Open captures for full-size detail.</p>"
            f"<main>{''.join(panels)}</main>")


def pack(study):
    plan = read(study / "plan.json")
    rows = check_runs(study, plan, read(study / "runs.json"))
    p = plan["protocol"]
    rng = random.Random(plan["seed"] ^ 0xD357)
    target = study / "pack"
    require(not target.exists(), "Review pack already exists")
    with tempfile.TemporaryDirectory(dir=study) as tmp:
        root = Path(tmp) / "pack"
        public = root / "public"
        public.mkdir(parents=True)
        key = {"plan_hash": fingerprint(plan), "runs": list(rows.values()), "reviews": {}, "tasks": {}}
        ballots = {r: {} for r in JUDGES}
        answers = {}
        normalized = Path(tmp) / "captures"
        normalized.mkdir()
        for (bid, arm), row in rows.items():
            if row["eligible"]:
                for stage in ("before", "after"):
                    clean_capture(evidence_file(study, row[stage], stage), normalized / f"{bid}-{arm}-{stage}.png",
                                  (p["width"], p["height"]))
        for brief in plan["briefs"]:
            bid = brief["id"]
            for arm in ARMS:
                if not rows[bid, arm]["eligible"]:
                    continue
                for _ in range(p["viewers_per_arm"]):
                    ticket = token(rng)
                    key["tasks"][ticket] = [bid, arm]
                    folder = public / "viewers" / ticket
                    folder.mkdir(parents=True)
                    options = brief["options"].copy()
                    rng.shuffle(options)
                    write(folder / "task.json", {"question": brief["task"], "options": options})
                    answers[ticket] = {"participant": "", "answer": "", "seconds": None, "evidence": ""}
            panel = list(JUDGES)
            rng.shuffle(panel)
            for index, control in enumerate(("stock", "current")):
                if not all(rows[bid, arm]["eligible"] for arm in ("candidate", control)):
                    continue
                offset = rng.randrange(2)
                judges = panel[3 * index:3 * index + 3]
                for i, judge in enumerate(judges):
                    x, y = ("candidate", control) if (offset + i) % 2 == 0 else (control, "candidate")
                    ticket = token(rng)
                    key["reviews"][ticket] = {"brief": bid, "control": control, "judge": judge, "X": x, "Y": y}
                    folder = public / "directors" / judge / ticket
                    folder.mkdir(parents=True)
                    for slot, arm in (("X", x), ("Y", y)):
                        for stage in ("before", "after"):
                            (folder / f"{slot}-{stage}.png").write_bytes((normalized / f"{bid}-{arm}-{stage}.png").read_bytes())
                    (folder / "index.html").write_text(comparison_html(brief), encoding="utf-8")
                    ballots[judge][ticket] = {"choice": "", "observation": ""}
        for judge, ballot in ballots.items():
            folder = public / "directors" / judge
            folder.mkdir(parents=True, exist_ok=True)
            tickets = list(ballot)
            rng.shuffle(tickets)
            write(folder / "ballot.json", {t: ballot[t] for t in tickets})
        key["stimuli"] = stimuli(public)
        write(root / "key.json", key)
        write(root / "viewer-responses.json", answers)
        os.rename(root, target)


def report(study):
    plan = read(study / "plan.json")
    root = study / "pack"
    key = read(root / "key.json")
    require(key["plan_hash"] == fingerprint(plan), "Frozen plan differs from packed plan")
    # Verify the snapshot, independent of any subsequent edits to the intake log.
    rows = check_runs(study, plan, key)
    for original in key["runs"]:
        run = original["brief"], original["arm"]
        require(rows[run]["sha256"] == original.get("sha256"), f"Submission changed after packing: {run}")
    if "stimuli" in key:
        require(stimuli(root / "public") == key["stimuli"], "Review materials changed after packing")
    results = {}
    for brief in plan["briefs"]:
        bid = brief["id"]
        results[bid] = {}
        for control in ("stock", "current"):
            c_ok = rows[bid, "candidate"]["eligible"]
            b_ok = rows[bid, control]["eligible"]
            disposition = { (True, True): "pending", (True, False): "control_failed",
                            (False, True): "candidate_failed", (False, False): "both_failed" }[c_ok, b_ok]
            results[bid][control] = {"outcome": disposition, "votes": Counter()}
    for judge in JUDGES:
        ballot = read(root / "public" / "directors" / judge / "ballot.json")
        expected = {t for t, e in key["reviews"].items() if e["judge"] == judge}
        require(set(ballot) == expected, f"Unexpected or missing tickets for {judge}")
        for ticket, vote in ballot.items():
            pair = key["reviews"][ticket]
            choice = vote["choice"]
            require(choice in ("", "TIE", "X", "Y"), f"Invalid vote for {ticket}")
            if choice:
                require(isinstance(vote["observation"], str) and vote["observation"].strip(), f"Give an observation for {ticket}")
                result = results[pair["brief"]][pair["control"]]
                result["votes"]["tie" if choice == "TIE" else pair[choice]] += 1
    counts = {"stock": Counter(), "current": Counter()}
    for per_brief in results.values():
        for control, result in per_brief.items():
            votes = result["votes"]
            if sum(votes.values()) == 3:
                result["outcome"] = ("candidate_win" if votes["candidate"] >= 2 else
                                     "control_win" if votes[control] >= 2 else "tie")
            counts[control][result["outcome"]] += 1
    responses = read(root / "viewer-responses.json")
    require(set(responses) == set(key["tasks"]), "Viewer-response ticket mismatch")
    briefs = {b["id"]: b for b in plan["briefs"]}
    participants = set()
    for r in rows.values():
        r["viewer"] = {"assigned": 0, "completed": 0, "correct": 0, "seconds_total": 0}
    for ticket, (bid, arm) in key["tasks"].items():
        response = responses[ticket]
        viewer = rows[bid, arm]["viewer"]
        viewer["assigned"] += 1
        if response == {"participant": "", "answer": "", "seconds": None, "evidence": ""}:
            continue
        require(response["answer"] in [*briefs[bid]["options"], "NO_ANSWER"], f"Invalid viewer answer for {ticket}")
        person = response["participant"]
        require(isinstance(person, str) and person.strip(), f"Missing pseudonym for {ticket}")
        require((bid, person) not in participants, f"Viewer exposed to this brief twice: {person}, {bid}")
        participants.add((bid, person))
        evidence_file(study, response["evidence"], "private viewer observation")
        viewer["seconds_total"] += number(response["seconds"], f"task seconds for {ticket}")
        viewer["completed"] += 1
        viewer["correct"] += int(response["answer"] == briefs[bid]["answer"])
    totals = {}
    for arm in ARMS:
        group = [r for (_, a), r in rows.items() if a == arm]
        accepted = sum(r["eligible"] and r["accepted"] and all(v == "pass" for v in r["protected"].values()) for r in group)
        spend = sum(r["spend_usd"] for r in group)
        human = sum(r["human_minutes"] for r in group)
        totals[arm] = {
            "attempts": len(group), "eligible_runs": sum(r["eligible"] for r in group),
            "failed_or_over_cap": sum(not r["eligible"] for r in group),
            "verified_accepts": accepted, "protected_violations": sum(list(r["protected"].values()).count("fail") for r in group),
            "unverified_checks": sum(list(r["protected"].values()).count("unverified") for r in group),
            "total_usd": round(spend, 4), "total_human_minutes": round(human, 3),
            "usd_per_verified_accept": round(spend / accepted, 4) if accepted else None,
            "human_minutes_per_verified_accept": round(human / accepted, 3) if accepted else None,
            "viewers": {k: sum(r["viewer"][k] for r in group) for k in group[0]["viewer"]},
        }
    return {"scope": "Descriptive pilot. Each contrast counts briefs once. No population interval or lift claim.",
            "stimuli_verified": "stimuli" in key,
            "paired_brief_counts": counts, "per_brief_preferences": results, "arms": totals, "run_evidence": list(rows.values())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for name in ("init", "pack", "report"):
        cmd = sub.add_parser(name)
        cmd.add_argument("study", type=Path)
        if name == "init":
            cmd.add_argument("--protocol", required=True, type=Path)
            cmd.add_argument("--briefs", default=None, type=Path)
    args = parser.parse_args()
    if args.action == "init":
        init(args.study, args.protocol, briefs_path=args.briefs)
    elif args.action == "pack":
        pack(args.study)
    else:
        print(json.dumps(report(args.study), indent=2, allow_nan=False))


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, ValueError) as e:
        sys.exit(f"Benchmark error: {e}")
