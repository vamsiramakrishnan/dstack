"""Project specs: the taste a brief earns, written down and checked.

A project spec is the four files of the visual-essay format (aesthetics.md, design.md, motion.md,
taste.md) in the project directory. ``spec draft`` measures the brief's reference images and writes
them; the user supplies the intent and approves; ``spec check`` and ``jury --spec`` judge a render
against them. The format, parser and measures belong to the visual-essay skill, which is installed
next to this one; this module calls its command line rather than keeping a second copy.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

SKILLS_DIR = Path(__file__).resolve().parents[3]
TOKEN_REF = re.compile(r"`([a-z][a-z0-9]*(?:\.[A-Za-z0-9_-]+)+)`")
GROUP_REF = re.compile(r"`([a-z][a-z0-9]*(?:\.[A-Za-z0-9_-]+)*)\.\*`")
STAGE_RULE = "D10"
REQUIRED_FILES = ("aesthetics.md", "design.md", "taste.md")  # motion.md is only needed for a piece that moves


def essay_script() -> Path:
    """The visual-essay command line, from $VISUAL_ESSAY_DIR or the sibling skill directory."""
    base = Path(os.environ["VISUAL_ESSAY_DIR"]) if os.environ.get("VISUAL_ESSAY_DIR") else SKILLS_DIR / "visual-essay"
    script = base / "scripts" / "essay.mjs"
    if not script.is_file():
        raise FileNotFoundError(
            f"Project specs need the visual-essay skill next to dstack; {script} is missing. "
            "Install it with ./install.sh (dstack requires it) or set VISUAL_ESSAY_DIR."
        )
    return script


def _node() -> str:
    node = shutil.which("node")
    if not node:
        raise FileNotFoundError("Project specs need Node.js 18 or later on PATH (the spec tools are JavaScript).")
    return node


def run_essay(project: str | Path, *args: str) -> tuple[int, str, str]:
    """Run one visual-essay command against a project directory; return (exit code, stdout, stderr)."""
    root = Path(project).resolve()
    proc = subprocess.run(
        [_node(), str(essay_script()), *args, "--root", str(root)],
        capture_output=True,
        text=True,
        timeout=300,
    )
    if proc.returncode == 2:
        message = (proc.stdout.strip() or proc.stderr.strip()).splitlines()
        raise ValueError(f"essay.mjs {args[0]}: {message[-1] if message else 'could not run'}")
    return proc.returncode, proc.stdout, proc.stderr


def _json(stdout: str, what: str) -> dict[str, Any]:
    try:
        return json.loads(stdout)
    except json.JSONDecodeError as exc:
        raise ValueError(f"essay.mjs {what} did not return JSON: {stdout[:200]}") from exc


def spec_draft(
    project: str | Path,
    references: list[str],
    *,
    brief: str,
    size: str | None = None,
    title: str | None = None,
    force: bool = False,
) -> dict[str, Any]:
    """Measure the references and write draft aesthetics.md, design.md and taste.md."""
    root = Path(project)
    root.mkdir(parents=True, exist_ok=True)
    args = ["draft", *[str(Path(r).resolve()) for r in references], "--brief", brief, "--json"]
    if size:
        args += ["--size", size]
    if title:
        args += ["--title", title]
    if force:
        args.append("--force")
    _, stdout, _ = run_essay(root, *args)
    result = _json(stdout, "draft")
    spec = load_spec(root)
    return {
        "ok": True,
        "command": "spec draft",
        "project": str(root.resolve()),
        **result,
        "open": open_items(spec),
        "next": [
            "Ask the user for the four intent rows in taste.md; do not write them yourself.",
            "Write the S1 stage direction (design.md) and type rows (aesthetics.md) from the brief.",
            "Check each observation against the references; confirm or rename the colour roles.",
            "Run `spec validate`, then ask the user to approve each file.",
        ],
    }


def load_spec(project: str | Path) -> dict[str, Any]:
    """Rules, tokens, file status and diagnostics of a project spec."""
    root = Path(project)
    if not root.is_dir():
        raise FileNotFoundError(f"Spec directory not found: {root}")
    _, stdout, _ = run_essay(root, "validate", "--json")
    return _json(stdout, "validate")


def open_items(spec: dict[str, Any]) -> dict[str, Any]:
    """What still stands between the spec and approval."""
    return {
        "drafts": sorted(f"{kind}.md" for kind, status in spec["files"].items() if status != "approved"),
        "missing": sorted(n for n in map(_file_name, spec.get("missing") or []) if n in REQUIRED_FILES),
        "placeholders": [t["name"] for t in spec["tokens"] if t["placeholder"]],
        "unconfirmed": [t["name"] for t in spec["tokens"] if t["src"] == "agent"]
        + [r["id"] for r in spec["rules"] if r["src"] == "agent"],
        "errors": [
            f"{d['file']}:{d['line']} {d['code']} {d['msg']}" for d in spec["diagnostics"] if d["level"] == "error"
        ],
    }


def _file_name(name: str) -> str:
    return name if name.endswith(".md") else f"{name}.md"


def is_approved(items: dict[str, Any]) -> bool:
    """Whether the whole spec is approved: no required file is missing, none is a draft, none has an error."""
    return not items["missing"] and not items["drafts"] and not items["errors"]


def spec_validate(project: str | Path) -> dict[str, Any]:
    spec = load_spec(project)
    items = open_items(spec)
    approved = is_approved(items)
    return {
        "ok": not items["errors"],
        "command": "spec validate",
        "project": str(Path(project).resolve()),
        "approved": approved,
        "files": spec["files"],
        "rules": {
            check: sum(r["check"] == check for r in spec["rules"]) for check in ("spec", "code", "measure", "eye")
        },
        **items,
        "warnings": [
            f"{d['file']}:{d['line']} {d['code']} {d['msg']}" for d in spec["diagnostics"] if d["level"] == "warn"
        ],
    }


def fill_tokens(spec: dict[str, Any], text: str) -> str:
    """The text with each `token.name` it cites written as ``token.name (value)``.

    A name that has no row, or whose row is still a placeholder, is written without its value.
    A group such as `color.*` is followed by every filled token of that group with its value,
    so a reader who is asked to hold a still to the group can see what the group holds.
    """
    values = {t["name"]: t["raw"] for t in spec["tokens"] if not t["placeholder"]}

    def fill(match: re.Match[str]) -> str:
        name = match.group(1)
        return f"{name} ({values[name]})" if name in values else name

    def fill_group(match: re.Match[str]) -> str:
        prefix = match.group(1) + "."
        members = [f"{name} {raw}" for name, raw in values.items() if name.startswith(prefix)]
        return f"{prefix}* ({', '.join(members)})" if members else match.group(0)

    return TOKEN_REF.sub(fill, GROUP_REF.sub(fill_group, text))


def eye_rule_texts(spec: dict[str, Any]) -> dict[str, str]:
    """The text of each eye rule by id, with the tokens it names followed by their values."""
    return {r["id"]: fill_tokens(spec, r["text"]) for r in spec["rules"] if r["check"] == "eye"}


def spec_scenes(spec: dict[str, Any]) -> list[str]:
    """The scene ids the spec has rows for, in file order."""
    seen: list[str] = []
    for token in spec["tokens"]:
        parts = token["name"].split(".")
        if parts[0] == "scene" and len(parts) == 3 and parts[1] not in seen:
            seen.append(parts[1])
    return seen


def _stage_of(spec: dict[str, Any], scene: str) -> str:
    """What one scene row asks a still to show, as one sentence a reviewer can check."""
    values = {t["name"]: t["raw"] for t in spec["tokens"] if not t["placeholder"]}
    parts = [
        f"{label}: {values[f'scene.{scene}.{key}'].rstrip('.')}"
        for key, label in (("direction", "stage direction"), ("text", "text"), ("objects", "objects"))
        if f"scene.{scene}.{key}" in values
    ]
    return f"Scene {scene} " + ("has " + "; ".join(parts) if parts else "has no filled row") + "."


def eye_questions(spec: dict[str, Any], scenes: list[str] | None = None) -> dict[str, str]:
    """Each eye rule as a yes/no question, with the tokens it names replaced by their values.

    With ``scenes`` (the scenes of the stills under review), a rule scoped to other scenes is
    left out. The stage rule cites no token, so its question carries the stage direction, text
    and objects of each scene under review (every scene of the spec when none is given).
    """
    known = spec_scenes(spec)
    shown = [s for s in known if s in scenes] if scenes else known
    texts = eye_rule_texts(spec)
    out: dict[str, str] = {}
    for rule in spec["rules"]:
        if rule["check"] != "eye":
            continue
        scope = rule.get("scope")
        if scenes and scope and not set(scope) & set(scenes):
            continue
        question = f"Does this image follow the rule: {texts[rule['id']]}"
        if rule["id"] == STAGE_RULE and shown:
            question += " " + " ".join(_stage_of(spec, scene) for scene in shown)
        out[rule["id"]] = question
    return out


def spec_check(project: str | Path, images: list[str]) -> dict[str, Any]:
    """Run every measure rule of the spec on the images; list the eye rules a reviewer must judge."""
    root = Path(project)
    spec = load_spec(root)
    paths = [str(Path(i).resolve()) for i in images]
    for p in paths:
        if not Path(p).is_file():
            raise FileNotFoundError(f"Image not found: {p}")
    _, stdout, _ = run_essay(root, "measure", *paths, "--json")
    measured = _json(stdout, "measure")
    if measured.get("skipped"):
        raise ValueError(f"spec check could not measure: {measured['skipped']}")
    failures = [
        {k: r.get(k) for k in ("id", "file", "text", "assert", "where", "value", "bound")}
        for r in measured["results"]
        if r["ok"] is False
    ]
    items = open_items(spec)
    return {
        "ok": not failures and not items["errors"],
        "command": "spec check",
        "project": str(root.resolve()),
        "approved": is_approved(items),
        "drafts": items["drafts"],
        "missing": items["missing"],
        "errors": items["errors"],
        "measure": {
            "passed": sum(r["ok"] is True for r in measured["results"]),
            "failed": len(failures),
            "not_measured": measured.get("unmeasured", 0),
            "not_applicable": measured.get("not_applicable", 0),
        },
        "failures": failures,
        "failed_rules": sorted({f["id"] for f in failures}),
        "eye_rules": eye_questions(spec, sorted({s["scene"] for s in measured["stills"] if s.get("scene")})),
        "stills": measured["stills"],
    }


def spec_route(
    jury: dict[str, Any],
    check: dict[str, Any],
    eye_answers: dict[str, dict[str, Any]] | None = None,
    *,
    low_conf: float = 0.60,
) -> dict[str, Any]:
    """Decide a jury route from the project spec. The jury's own colour heuristics become advice.

    Order: Tier 0 physics, then measured rules, then approval, then eye rules (judged by a model
    when it answered them, else listed for a human pin-up).
    """
    out = dict(jury)
    out["heuristic_route"] = jury["route"]
    out["spec"] = {
        k: check[k] for k in ("project", "approved", "drafts", "measure", "failures", "failed_rules", "eye_rules")
    }
    eye = check["eye_rules"]
    if not jury.get("tier0_pass", True):
        route, reason = "AUTO_FIX_HTML", "The render failed a deterministic Tier 0 check."
    elif check["errors"]:
        route, reason = (
            "HUMAN_TASTE_PINUP",
            f"The spec has {len(check['errors'])} error(s); fix it with `spec validate` first.",
        )
    elif check["failed_rules"]:
        route = "REVISE_TO_SPEC"
        reason = "Measured rules fail: " + "; ".join(
            f"{f['id']} {f['assert']} -> {f['value']} (needs {f['bound']})" for f in check["failures"][:6]
        )
    elif not check["approved"]:
        route = "HUMAN_TASTE_PINUP"
        open_files = [*check["drafts"], *check.get("missing", [])]
        verb = "is" if len(open_files) == 1 else "are"
        reason = f"The measured rules pass, but {', '.join(open_files)} {verb} not approved; the user decides."
        if check.get("missing"):
            reason += f" Not written yet: {', '.join(check['missing'])}."
    elif eye and eye_answers:
        missing = [i for i in eye if i not in eye_answers]
        unsure = [i for i, a in eye_answers.items() if a["confidence"] < low_conf]
        broken = [i for i, a in eye_answers.items() if a["p_yes"] < 0.5 and a["confidence"] >= low_conf]
        out["spec"]["eye_answers"] = eye_answers
        if broken:
            route, reason = "REVISE_TO_SPEC", f"Eye rules judged broken: {', '.join(sorted(broken))}."
        elif missing or unsure:
            route = "HUMAN_TASTE_PINUP"
            reason = f"Eye rules need a person: {', '.join(sorted(set(missing) | set(unsure)))}."
        else:
            route, reason = "SHIP_APPROVED", "Every measured and eye rule of the approved spec passes."
    elif eye:
        route = "HUMAN_TASTE_PINUP"
        reason = f"Every measured rule passes; {len(eye)} eye rule(s) need a reviewer: {', '.join(sorted(eye))}."
        out["pinup_checklist"] = eye
    else:
        route, reason = "SHIP_APPROVED", "Every rule of the approved spec passes."
    out.update(route=route, reason=reason, ok=route == "SHIP_APPROVED")
    return out
