"""Apply pin-up choices to declared CSS bindings in an editable HTML composition."""
from __future__ import annotations

import errno
import hashlib
import json
import math
import os
import re
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Any

PROPERTIES = ("geometry", "light", "typography")
TOKEN = r"--[A-Za-z_][A-Za-z0-9_-]*"
STYLE = re.compile(r"""<style\s+id=(["'])dstack-tokens\1\s*>\s*:root\s*\{(?P<body>[^{}]*)\}\s*</style\s*>""", re.I)
DECL = re.compile(rf"\s*(?P<name>{TOKEN})\s*:\s*(?P<value>[^;{{}}]+?)\s*;")
ASSET_ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]*")
DIGEST = re.compile(r"[a-f0-9]{64}")


def _json(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return value


def _encoded(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _record(root: Path, candidate: str) -> dict:
    if not isinstance(candidate, str) or not DIGEST.fullmatch(candidate):
        raise ValueError("Invalid candidate ID")
    record = _json(root / "candidates" / candidate / "revision.json")
    if _hash(_encoded(record)) != candidate:
        raise ValueError(f"Candidate receipt changed: {candidate}")
    return record


def _snapshot(root: Path, candidate: str, asset: str) -> bytes:
    record = _record(root, candidate)
    data = (root / "candidates" / candidate / f"{asset}.html").read_bytes()
    if _hash(data) != record["outputs"][asset]:
        raise ValueError(f"Candidate HTML changed for {asset}. Propose a fresh revision.")
    return data


def _project_file(manifest: Path, spec: dict) -> Path:
    if not isinstance(spec, dict) or not isinstance(spec.get("source"), str) or not spec["source"].strip():
        raise ValueError("Every editable asset and reference direction needs a relative HTML source path")
    if Path(spec["source"]).is_absolute():
        raise ValueError("Editable source paths must be relative to the manifest")
    src = (manifest.parent / spec["source"]).resolve()
    if not src.is_relative_to(manifest.parent):
        raise ValueError("Editable sources must be inside the manifest directory")
    return src


def _project(manifest: Path) -> dict:
    project = _json(manifest)
    for section in ("assets", "directions", "properties"):
        if not isinstance(project.get(section), dict) or not project[section]:
            raise ValueError(f"Project manifest needs a non-empty {section} object")
    return project


def project_snapshot(manifest: str | Path) -> str:
    """Bind a review sheet to its portable manifest and every declared editable source."""
    manifest = Path(manifest).resolve()
    return _snapshot_hash(manifest, _project(manifest))


def _snapshot_hash(manifest: Path, project: dict) -> str:
    sources = {_project_file(manifest, spec) for section in ("directions", "assets") for spec in project[section].values()}
    hashes = {path.relative_to(manifest.parent).as_posix(): _hash(path.read_bytes()) for path in sources}
    return _hash(_encoded({"manifest": project, "sources": hashes}))


def _tokens(source: str) -> dict[str, tuple[str, int, int]]:
    blocks = list(STYLE.finditer(source))
    if len(blocks) != 1:
        raise ValueError('Expected one <style id="dstack-tokens"> with a literal :root token block')
    body = blocks[0]["body"]
    offset = blocks[0].start("body")
    pos = 0
    result = {}
    while body[pos:].strip():
        decl = DECL.match(body, pos)
        if not decl:
            raise ValueError("Each editable CSS token must end with a semicolon")
        name, value = decl["name"], decl["value"]
        if name in result or re.search(r"\b(?:var|url)\s*\(|/\*|<|!", value, re.I):
            raise ValueError(f"Expected a unique literal CSS token value for {name}")
        result[name] = (value, offset + decl.start("value"), offset + decl.end("value"))
        pos = decl.end()
    return result


def _box(value: Any) -> tuple[float, float, float, float]:
    if not isinstance(value, list) or len(value) != 4 or any(type(v) not in (int, float) or not math.isfinite(v) for v in value):
        raise ValueError("A reference region requires four finite normalized numbers [x,y,width,height]")
    x, y, w, h = value
    if min(x, y) < 0 or min(w, h) <= 0 or max(x+w, y+h) > 1.000001:
        raise ValueError("Reference region must fit inside the proof (0..1)")
    return x, y, w, h


def _zone(direction: dict, prop: str, box: list, tokens: list) -> tuple[str, list]:
    x, y, w, h = _box(box)
    matches = []
    for zone in direction.get("regions", {}).get(prop, []):
        a, b, c, d = _box(zone["box"])
        if a <= x+w/2 <= a+c and b <= y+h/2 <= b+d:
            area = max(0, min(x+w, a+c)-max(x, a)) * max(0, min(y+h, b+d)-max(y, b))
            if area >= w*h/2:
                matches.append(zone)
    if len(matches) != 1:
        raise ValueError(f"Region for {prop} must identify exactly one authored reference layer; matched {len(matches)}")
    zone = matches[0]
    subset = zone["tokens"]
    if not zone.get("name") or not isinstance(subset, list) or not subset or not set(subset).issubset(tokens):
        raise ValueError(f"Invalid token binding for {prop} reference layer")
    return zone["name"], subset


def _properties(mapping: Any, name: str) -> dict:
    if not isinstance(mapping, dict) or set(mapping) - set(PROPERTIES):
        raise ValueError(f"{name} must map geometry, light or typography")
    return mapping


def _locks(value: Any) -> set[str]:
    if not isinstance(value, list) or any(p not in PROPERTIES for p in value):
        raise ValueError("locks must list geometry, light or typography")
    return set(value)


def _resolve_direction(slot: str, key: dict | None, project: dict) -> str:
    if not isinstance(slot, str) or not slot.strip():
        raise ValueError("A reference direction must be a non-empty candidate name or slot")
    if key is not None:
        entry = key.get("candidates", {}).get(slot)
        if not isinstance(entry, dict) or not entry.get("label"):
            raise ValueError(f"Unknown sealed candidate slot {slot!r}")
        slot = entry["label"]
    if slot not in project["directions"]:
        raise ValueError(f"Unknown direction {slot!r} in the project manifest")
    return slot


def _decision(project: dict, verdict: dict, key: dict | None) -> dict:
    mode = verdict.get("mode", "audit")
    if mode not in ("blind", "audit") or (mode == "blind") != (key is not None):
        raise ValueError("Blind verdicts require their private answer key; audit verdicts use direction labels directly")
    if key is not None and verdict.get("review_id") != key.get("review_id"):
        raise ValueError("Verdict and answer key belong to different pin-ups")
    prefer = verdict.get("prefer")
    if not isinstance(prefer, str) or not prefer:
        raise ValueError("A verdict must include prefer (a candidate label, slot, or tie)")
    winner = None if prefer == "tie" else _resolve_direction(prefer, key, project)
    graft = _properties(verdict.get("graft", {}), "graft")
    bindings = _properties(project["properties"], "properties")
    seen = set()
    for prop, names in bindings.items():
        if not isinstance(names, list) or not names or any(not isinstance(n, str) or not re.fullmatch(TOKEN, n) for n in names):
            raise ValueError(f"Expected CSS custom property names for {prop}")
        if len(set(names)) != len(names) or seen.intersection(names):
            raise ValueError("A CSS token must have one property owner")
        seen.update(names)
    locks = _locks(verdict.get("locks", []))
    if set(graft) - bindings.keys() or set(graft) & locks:
        raise ValueError("A selected graft is unbound or explicitly locked")
    if not graft and winner is None:
        raise ValueError("A tied verdict requires at least one explicit graft")
    selected = ({p: _resolve_direction(v, key, project) for p, v in graft.items()} if graft
                else {p: winner for p in bindings if p not in locks})
    regions = _properties(verdict.get("regions", {}), "regions")
    notes = _properties(verdict.get("reference_notes", {}), "reference_notes")
    if (set(regions) | set(notes)) - selected.keys():
        raise ValueError("Every region and reference note must describe a selected property")
    if not isinstance(verdict.get("notes", ""), str) or any(not isinstance(n, str) for n in notes.values()):
        raise ValueError("Verdict notes must be text")
    scope = verdict.get("scope", "asset")
    if scope not in ("series", "asset"):
        raise ValueError("scope must be asset or series")
    decisions = {}
    for prop, label in selected.items():
        direction = project["directions"][label]
        tokens = bindings[prop]
        region = regions.get(prop)
        layer = None
        if prop in regions:
            layer, tokens = _zone(direction, prop, region, tokens)
        decisions[prop] = dict(direction=label, tokens=tokens, region=region, layer=layer, note=notes.get(prop, ""))
    return dict(prefer=winner or "tie", graft=decisions, scope=scope, locks=sorted(locks), notes=verdict.get("notes", ""),
                review_id=verdict.get("review_id"))


def _state(root: Path, manifest: Path) -> dict:
    path = root / "state.json"
    if path.exists():
        state = _json(path)
        if state["manifest"] != str(manifest):
            raise ValueError("Revision directory already belongs to a different project")
        return state
    return dict(manifest=str(manifest), assets={}, locks={}, history=[])


def _patch(source: str, tokens: dict, requested: dict) -> tuple[str, dict]:
    replacements = []
    changed = {}
    for token, new in requested.items():
        if token not in tokens:
            continue
        old, start, end = tokens[token]
        if old == new:
            continue
        if not re.search(rf"var\(\s*{re.escape(token)}\s*[,)]", source):
            raise ValueError(f"Editable token {token} has no CSS var() consumer")
        replacements.append((start, end, new))
        changed[token] = {"before": old, "after": new}
    for start, end, new in sorted(replacements, reverse=True):
        source = source[:start] + new + source[end:]
    return source, changed


def propose_revision(
    manifest: str | Path, asset: str, verdict: str | Path, out_dir: str | Path, *, key: str | Path | None = None
) -> dict:
    """Generate immutable editable HTML candidates. The original and current revision stay intact."""
    manifest = Path(manifest).resolve()
    root = Path(out_dir).resolve()
    project = _project(manifest)
    assets = project["assets"]
    if asset not in assets or any(not ASSET_ID.fullmatch(a) for a in assets):
        raise ValueError("Unknown asset or invalid asset ID in manifest")
    ballot = _json(Path(verdict))
    answer_key = _json(Path(key)) if key is not None else None
    sealed_snapshot = answer_key.get("project_snapshot") if answer_key else None
    reviewed = ballot.get("project_snapshot")
    if (sealed_snapshot is not None and reviewed != sealed_snapshot) or (
        reviewed is not None and reviewed != _snapshot_hash(manifest, project)
    ):
        raise ValueError("Project changed since the pin-up, or the ballot belongs to a different project. Generate a new sheet.")
    choice = _decision(project, ballot, answer_key)
    state = _state(root, manifest)
    series = assets[asset].get("series")
    if choice["scope"] == "series" and not series:
        raise ValueError(f"{asset} needs a series to use series scope")
    targets = [asset] if choice["scope"] == "asset" else [
        name for name, spec in assets.items() if spec.get("series") == series
    ]
    inputs = {}

    def read(spec: dict) -> bytes:
        path = _project_file(manifest, spec)
        data = path.read_bytes()
        inputs[path.relative_to(manifest.parent).as_posix()] = _hash(data)
        return data

    values = {}
    for prop, graft in choice["graft"].items():
        ref = _tokens(read(project["directions"][graft["direction"]]).decode())
        if set(graft["tokens"]) - ref.keys():
            raise ValueError(f"Reference is missing tokens for {prop}")
        values[prop] = {name: ref[name][0] for name in graft["tokens"]}

    outputs, changes, observed, preserved = {}, {}, {}, {}
    prior_locks, locks_added, originals = {}, {}, {}
    accepted_locks = state.get("locks", {})
    for target in targets:
        spec = assets[target]
        observed[target] = state["assets"].get(target)
        base = (_snapshot(root, observed[target], target) if observed[target] else read(spec)).decode()
        tokens = _tokens(base)
        if not observed[target]:
            originals[target] = _project_file(manifest, spec).relative_to(manifest.parent).as_posix()
        prior_locks[target] = accepted_locks.get(target, [])
        new = set(choice["locks"]) - set(prior_locks[target]) - _locks(spec.get("locks", []))
        if new:
            locks_added[target] = sorted(new)
        locked = _locks(spec.get("locks", [])) | set(prior_locks[target]) | set(choice["locks"])
        preserved[target] = sorted(locked)
        requested = {n: v for p, vals in values.items() if p not in locked for n, v in vals.items()}
        updated, delta = _patch(base, tokens, requested)
        if delta:
            outputs[target] = updated.encode()
            changes[target] = delta
    if not outputs and not locks_added:
        raise ValueError("No editable HTML changes. Selected values already match, are locked, or have no bound target.")
    record = dict(version=1, manifest=str(manifest), manifest_sha256=_hash(_encoded(project)), inputs=inputs,
                  base=observed, originals=originals, base_locks=prior_locks, locks_added=locks_added,
                  project_snapshot=reviewed, asset=asset, decision=choice, preserved=preserved, changes=changes,
                  outputs={name: _hash(data) for name, data in outputs.items()})
    candidate = _hash(_encoded(record))
    objects = root / "candidates"
    objects.mkdir(parents=True, exist_ok=True)
    dest = objects / candidate
    with tempfile.TemporaryDirectory(dir=objects) as tmp:
        stage = Path(tmp) / "candidate"
        stage.mkdir()
        for name, data in outputs.items():
            (stage / f"{name}.html").write_bytes(data)
        (stage / "revision.json").write_bytes(_encoded(record) + b"\n")
        try:
            stage.rename(dest)
        except OSError as exc:
            if exc.errno not in (errno.EEXIST, errno.ENOTEMPTY):
                raise
            for name in outputs:
                _snapshot(root, candidate, name)
    return dict(ok=True, status="proposed", candidate_id=candidate, receipt=str(dest / "revision.json"),
                previews={name: str(dest / f"{name}.html") for name in outputs}, changes=changes,
                locks_added=locks_added, unchanged=[name for name in targets if name not in changes])


@contextmanager
def _exclusive(root: Path):
    with (root / ".state.lock").open("a+b") as lock:
        if os.name == "nt":
            import msvcrt
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def _save(root: Path, state: dict):
    with tempfile.NamedTemporaryFile(dir=root, delete=False) as temp:
        temp.write(_encoded(state) + b"\n")
        temp.flush()
        os.fsync(temp.fileno())
    try:
        os.replace(temp.name, root / "state.json")
    finally:
        Path(temp.name).unlink(missing_ok=True)


def accept_revision(out_dir: str | Path, candidate_id: str) -> dict:
    """Validate the proposal inputs and atomically activate the candidate for every affected asset."""
    root = Path(out_dir).resolve()
    record = _record(root, candidate_id)
    manifest = Path(record["manifest"])
    with _exclusive(root):
        state = _state(root, manifest)
        for name in record["outputs"]:
            _snapshot(root, candidate_id, name)
        if candidate_id in state["history"]:
            return dict(ok=True, status="already_accepted", candidate_id=candidate_id, state=str(root / "state.json"))
        if any(state["assets"].get(name) != prior for name, prior in record["base"].items()) or any(
            state.get("locks", {}).get(name, []) != prior for name, prior in record["base_locks"].items()
        ):
            raise ValueError("Another accepted decision changed the scoped assets. Propose the revision again.")
        if record["project_snapshot"] is not None and project_snapshot(manifest) != record["project_snapshot"]:
            raise ValueError("Project changed since the pin-up. Generate a new sheet.")
        if _hash(_encoded(_json(manifest))) != record["manifest_sha256"] or any(
            _hash((manifest.parent / path).read_bytes()) != digest for path, digest in record["inputs"].items()
        ):
            raise ValueError("Source or bindings changed since this proposal. Propose the revision again.")
        for name, prior in record["base"].items():
            if prior:
                _snapshot(root, prior, name)
        for name, additions in record["locks_added"].items():
            state.setdefault("locks", {})[name] = sorted(set(record["base_locks"][name]) | set(additions))
        state["assets"].update(dict.fromkeys(record["outputs"], candidate_id))
        state["history"].append(candidate_id)
        _save(root, state)
    return dict(ok=True, status="accepted", candidate_id=candidate_id, state=str(root / "state.json"),
                active={name: str(root / "candidates" / candidate_id / f"{name}.html") for name in record["outputs"]})


def undo_revision(out_dir: str | Path, candidate_id: str) -> dict:
    """Remove the most recent acceptance and restore the recorded base pointers."""
    root = Path(out_dir).resolve()
    record = _record(root, candidate_id)
    with _exclusive(root):
        state = _state(root, Path(record["manifest"]))
        if not state["history"] or state["history"][-1] != candidate_id:
            raise ValueError("Only the most recently accepted revision can be undone")
        for name in record["outputs"]:
            prior = record["base"][name]
            if prior is None:
                src = record["originals"][name]
                if _hash((Path(record["manifest"]).parent / src).read_bytes()) != record["inputs"][src]:
                    raise ValueError(f"Original source for {name} changed. Restore the reviewed source before undo.")
                state["assets"].pop(name)
            else:
                _snapshot(root, prior, name)
                state["assets"][name] = prior
        for name in record["locks_added"]:
            if record["base_locks"][name]:
                state["locks"][name] = record["base_locks"][name]
            else:
                state["locks"].pop(name)
        state["history"].pop()
        _save(root, state)
    return dict(ok=True, status="undone", candidate_id=candidate_id, state=str(root / "state.json"))
