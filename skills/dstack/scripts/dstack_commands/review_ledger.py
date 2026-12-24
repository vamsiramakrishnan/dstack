"""Machine-enforced evolutionary review ledger & Fresh Acceptance Gate.

Closes common agentic visual-review failure modes:
1. **Impact classification**: separates ``required`` repairs (block acceptance and carry
   across stages until verified with before/after pixel evidence) from ``refinement`` polish
   items (hard-capped at ``max_refinement_attempts`` to prevent infinite micro-tweaks).
2. **Whole-Image Structural Redesign Gate**: the study stage needs one redesign along a declared
   structural axis. What the author declares and what is measured from the two images are reported
   apart. A declaration that only changes size, color or spacing words fails, and so do two images
   that barely differ. Neither check can see structure, so the acceptance packet asks the reviewer.
3. **Fresh Acceptance Gate (``accept-pack``)**: strips author history, revision counts, prior
   verdicts, and model names; packs matched before/after ``review-sheet`` crops + a clean
   acceptance brief; and runs ``blind_lint(..., mode="reviewer")`` to prove zero leaks.
"""

from __future__ import annotations

import json
import re
import shlex
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .blind import blind_lint
from .common import open_upright
from .compare import pixel_diff
from .review_sheet import build_review_sheet, checked_box

SCHEMA_VERSION = "dstack.review-ledger/v1"

# Each axis, in words that an independent reviewer can answer without knowing which image came first.
STRUCTURAL_AXES: dict[str, str] = {
    "viewpoint": "viewpoint (where the scene is seen from)",
    "layout_grid": "layout grid (the columns and rows, and how blocks line up)",
    "hierarchy": "hierarchy (what you read first, second and third)",
    "enclosure_occlusion": "enclosure and overlap (what frames, holds or hides what)",
    "figure_ground": "figure and ground (what reads as the subject and what as the background)",
    "typography_path": "type path (the order in which the type leads your eye)",
    "interaction_model": "interaction model (what a person can do, and how)",
    "medium_construction": "medium and construction (what it looks made of, and how it is built)",
}
MIN_CHANGED_PCT = 3.0
MIN_MEAN_DELTA_E = 1.5

# Qualifiers that indicate local tuning when stripped from before/after structural sentences.
_TUNING_QUALIFIERS: frozenset[str] = frozenset(
    {
        "larger",
        "smaller",
        "bigger",
        "shorter",
        "taller",
        "wider",
        "narrower",
        "brighter",
        "darker",
        "lighter",
        "softer",
        "sharper",
        "warmer",
        "cooler",
        "richer",
        "cleaner",
        "crisper",
        "stronger",
        "subtler",
        "subtle",
        "slightly",
        "more",
        "less",
        "better",
        "higher",
        "lower",
        "deeper",
        "muted",
        "vibrant",
        "polished",
        "refined",
        "tweaked",
        "adjusted",
        "contrast",
        "saturation",
        "padding",
        "spacing",
    }
)

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _load_ledger(path: str | Path) -> dict[str, Any]:
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"Review ledger not found: {p}")
    data = json.loads(p.read_text(encoding="utf-8"))
    if data.get("schema") != SCHEMA_VERSION:
        raise ValueError(f"Expected schema {SCHEMA_VERSION}, got {data.get('schema')!r}")
    return data


def _save_ledger(path: str | Path, data: dict[str, Any]) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _content_words(sentence: str) -> list[str]:
    """The words of a description, in order, without filler and without size, color or spacing words."""
    stop = {"a", "an", "the", "is", "are", "with", "of", "in", "on", "to", "for", "and", "or", "by", "at", "from"}
    return [tok for tok in _TOKEN_RE.findall(sentence.lower()) if tok not in stop and tok not in _TUNING_QUALIFIERS]


def _measure_change(before_image: str | Path, after_image: str | Path, min_changed_pct: float) -> dict[str, Any]:
    """How much the pixels differ. Images of different sizes are compared over the area that both cover."""
    diff = pixel_diff(before_image, after_image)
    changed_pct, mean_de = float(diff["changed_pixel_pct"]), float(diff["mean_delta_e"])
    measured: dict[str, Any] = {
        "changed_pct": changed_pct,
        "mean_delta_e": mean_de,
        "min_changed_pct": min_changed_pct,
        "min_mean_delta_e": MIN_MEAN_DELTA_E,
        "compared_size": [diff["width"], diff["height"]],
        "passed": changed_pct >= min_changed_pct and mean_de >= MIN_MEAN_DELTA_E,
    }
    if diff["size_mismatch"]:
        measured["before_size"], measured["after_size"] = diff["before_size"], diff["after_size"]
    return measured


def check_structural_redesign(
    before_desc: str,
    after_desc: str,
    structural_axis: str,
    *,
    before_image: str | Path | None = None,
    after_image: str | Path | None = None,
    min_changed_pct: float = MIN_CHANGED_PCT,
) -> dict[str, Any]:
    """Check a declared redesign. ``declared`` is the author's word; ``measured`` comes from the two images."""
    if structural_axis not in STRUCTURAL_AXES:
        raise ValueError(
            f"Invalid structural_axis '{structural_axis}'; choose from {', '.join(sorted(STRUCTURAL_AXES))}"
        )
    before_words, after_words = _content_words(before_desc), _content_words(after_desc)
    if not before_words or not after_words:
        raise ValueError("Provide concrete whole-image structural descriptions for before and after")

    reasons: list[str] = []
    if before_words == after_words:
        reasons.append(
            "The two descriptions say the same thing once size, color and spacing words are left out. "
            "That is tuning, not a structural change. Say what moved, split, merged or was added."
        )

    measured: dict[str, Any] | None = None
    given = sum(image is not None for image in (before_image, after_image))
    if given == 2:
        measured = _measure_change(before_image, after_image, min_changed_pct)
        note = (
            "The pixel change shows that the image changed, not that its structure did. "
            "accept-pack asks the reviewer to confirm the declared axis."
        )
        if not measured["passed"]:
            reasons.append(
                f"The images barely differ: {measured['changed_pct']:.2f}% of pixels changed "
                f"(mean color difference {measured['mean_delta_e']:.2f}). A redesign needs at least "
                f"{min_changed_pct}% and {MIN_MEAN_DELTA_E}."
            )
    else:
        note = (
            f"Nothing was measured: {'only one image was' if given else 'no images were'} given. "
            "This rests on the author's description alone. Add --from-image and --to-image to measure the change."
        )
    return {
        "ok": not reasons,
        "structural_axis": structural_axis,
        "declared": {"axis": structural_axis, "before": before_desc.strip(), "after": after_desc.strip()},
        "measured": measured,
        "note": note,
        "reasons": reasons,
    }


def _command(*args: str) -> str:
    """A command line to paste. Words in capitals are for the caller to replace."""
    return " ".join(["dstack_cli.py review-ledger", *args])


def _redesign_commands(ledger_path: str | Path, image: str = "FINAL.png", out_dir: str = "PACKET") -> dict[str, str]:
    ledger = shlex.quote(str(ledger_path))
    return {
        "record_the_redesign": _command(
            "revise",
            ledger,
            '--summary "WHAT CHANGED" --structural-redesign --axis AXIS',
            '--before-structure "THE OLD STRUCTURE" --after-structure "THE NEW STRUCTURE"',
            "--from-image BEFORE.png --to-image AFTER.png",
        ),
        "axes": ", ".join(STRUCTURAL_AXES),
        "or_waive_it": _command(
            "accept-pack",
            ledger,
            f"--image {shlex.quote(image)}",
            f"--out-dir {shlex.quote(out_dir)}",
            "--no-structural-redesign",
        ),
    }


def _redesign_missing(data: dict[str, Any]) -> bool:
    return bool(data.get("require_structural_redesign")) and not data.get("structural_redesign_completed")


def _last_redesign(data: dict[str, Any]) -> dict[str, Any] | None:
    return next((rev for rev in reversed(data["revisions"]) if rev.get("structural_redesign")), None)


def _independence(data: dict[str, Any]) -> list[tuple[str, str]]:
    """Closed findings for which the record does not show that a second person checked the fix."""
    doubts: list[tuple[str, str]] = []
    for finding in data["findings"]:
        if finding["status"] != "verified_closed":
            continue
        reviewer = finding["verification_history"][-1].get("reviewer")
        authors = [rev.get("author") for rev in data["revisions"] if finding["id"] in rev["fixes"]]
        if not reviewer:
            doubts.append((finding["id"], "no reviewer was named"))
        elif not authors or None in authors:
            doubts.append((finding["id"], "no author was named for the fix"))
        elif reviewer.casefold() in {author.casefold() for author in authors}:
            doubts.append((finding["id"], f"{reviewer} both revised and verified it"))
    return doubts


def _independence_report(data: dict[str, Any]) -> dict[str, Any]:
    doubts = _independence(data)
    return {"ok": not doubts, "findings": [f"{fid}: {why}" for fid, why in doubts]}


def ledger_init(
    ledger_path: str | Path,
    *,
    brief: str,
    stage: str = "study",
    constraints: list[str] | None = None,
    max_refinement_attempts: int = 1,
    require_structural_redesign: bool = True,
) -> dict[str, Any]:
    """Initialize a fresh review ledger after reading the source brief."""
    if stage not in ("study", "formal"):
        raise ValueError(f"Stage must be 'study' or 'formal', got {stage!r}")
    if not brief.strip():
        raise ValueError("Source brief cannot be empty")
    data: dict[str, Any] = {
        "schema": SCHEMA_VERSION,
        "created_at": _utc_now(),
        "brief": brief.strip(),
        "constraints": [c.strip() for c in (constraints or []) if c.strip()],
        "stage": stage,
        "max_refinement_attempts": max(1, int(max_refinement_attempts)),
        "require_structural_redesign": bool(require_structural_redesign),
        "structural_redesign_completed": False,
        "findings": [],
        "revisions": [],
    }
    replaced = None
    if Path(ledger_path).is_file():
        old = _load_ledger(ledger_path)
        replaced = f"Replaced a ledger that held {len(old['findings'])} findings and {len(old['revisions'])} revisions."
    _save_ledger(ledger_path, data)
    steps = ["Verify each required finding with review-ledger verify."]
    if require_structural_redesign:
        steps.append("Record one structural redesign, or start again with --no-structural-redesign if none is needed.")
    return {
        "ok": True,
        "ledger": str(ledger_path),
        "stage": stage,
        "require_structural_redesign": data["require_structural_redesign"],
        "before_acceptance": steps,
        **({"warnings": [replaced]} if replaced else {}),
    }


def _missing_files(**recorded: str | None) -> list[str]:
    return [
        f"--{flag.replace('_', '-')}: there is no file at {path}. The path was recorded as given."
        for flag, path in recorded.items()
        if path is not None and not Path(path).is_file()
    ]


def ledger_add_finding(
    ledger_path: str | Path,
    *,
    finding_id: str | None = None,
    impact: str,
    observation: str,
    criterion: str,
    region: str = "whole",
    bbox: tuple[float, float, float, float] | None = None,
    source_image: str | None = None,
) -> dict[str, Any]:
    """Record a reviewer finding as ``required`` (blocks ship) or ``refinement`` (attempt-capped)."""
    if impact not in ("required", "refinement"):
        raise ValueError(f"Impact must be 'required' or 'refinement', got {impact!r}")
    if not observation.strip() or not criterion.strip():
        raise ValueError("Both 'observation' and 'criterion' must be concrete, non-empty visual statements")
    data = _load_ledger(ledger_path)
    fid = finding_id or f"F{len(data['findings']) + 1:02d}"
    if any(f["id"] == fid for f in data["findings"]):
        raise ValueError(f"Finding ID '{fid}' already exists in ledger")
    if bbox is not None:
        bbox = checked_box(fid, *bbox)
    entry: dict[str, Any] = {
        "id": fid,
        "impact": impact,
        "stage_opened": data["stage"],
        "region": region.strip() or "whole",
        "bbox": list(bbox) if bbox is not None else None,
        "observation": observation.strip(),
        "criterion": criterion.strip(),
        "source_image": source_image,
        "status": "open",
        "attempts": 0,
        "verification_history": [],
        "created_at": _utc_now(),
    }
    data["findings"].append(entry)
    _save_ledger(ledger_path, data)
    warnings = _missing_files(source_image=source_image)
    return {"ok": True, "finding": entry, **({"warnings": warnings} if warnings else {})}


def ledger_record_revision(
    ledger_path: str | Path,
    *,
    summary: str,
    fixes: list[str] | None = None,
    from_image: str | None = None,
    to_image: str | None = None,
    structural_redesign: bool = False,
    structural_axis: str | None = None,
    before_structure: str | None = None,
    after_structure: str | None = None,
    author: str | None = None,
) -> dict[str, Any]:
    """Log a revision pass, enforcing refinement attempt caps and optional structural redesign gate."""
    data = _load_ledger(ledger_path)
    fix_ids = [f.strip() for f in (fixes or []) if f.strip()]
    by_id = {f["id"]: f for f in data["findings"]}
    unknown = [fid for fid in fix_ids if fid not in by_id]
    if unknown:
        raise ValueError(f"Unknown finding IDs: {', '.join(unknown)}")

    # Enforce hard attempt cap on local refinements
    cap = int(data.get("max_refinement_attempts", 1))
    has_required_in_pass = any(by_id[fid]["impact"] == "required" for fid in fix_ids)
    capped_violations: list[str] = []
    for fid in fix_ids:
        f = by_id[fid]
        if f["impact"] == "refinement":
            allowed = cap + (1 if has_required_in_pass else 0)
            if f["attempts"] >= allowed:
                capped_violations.append(f"{fid} (attempts={f['attempts']}, cap={allowed})")
    if capped_violations:
        return {
            "ok": False,
            "error": "Refinement attempt cap exceeded; stop micro-polishing and promote or fix required issues.",
            "capped_refinements": capped_violations,
        }

    redesign_report: dict[str, Any] | None = None
    unused: list[str] = []
    if structural_redesign:
        if not structural_axis or not before_structure or not after_structure:
            raise ValueError("--structural-redesign requires --axis, --before-structure, and --after-structure")
        redesign_report = check_structural_redesign(
            before_structure,
            after_structure,
            structural_axis,
            before_image=from_image,
            after_image=to_image,
        )
        if not redesign_report["ok"]:
            return {
                "ok": False,
                "error": "The structural redesign gate rejected this revision, so nothing was recorded.",
                "redesign_check": redesign_report,
                "next": _redesign_commands(ledger_path),
            }
        data["structural_redesign_completed"] = True
    else:
        given = {
            "--axis": structural_axis,
            "--before-structure": before_structure,
            "--after-structure": after_structure,
        }
        unused = [f"{flag} was not used. Add --structural-redesign to check it." for flag, v in given.items() if v]

    for fid in fix_ids:
        by_id[fid]["attempts"] += 1
        if by_id[fid]["status"] == "open":
            by_id[fid]["status"] = "claimed_fixed"

    rev_id = f"R{len(data['revisions']) + 1:02d}"
    rev = {
        "id": rev_id,
        "stage": data["stage"],
        "summary": summary.strip(),
        "fixes": fix_ids,
        "author": (author or "").strip() or None,
        # Absolute, so that accept-pack finds the images from any folder.
        "from_image": str(Path(from_image).resolve()) if from_image else None,
        "to_image": str(Path(to_image).resolve()) if to_image else None,
        "structural_redesign": structural_redesign,
        "redesign_check": redesign_report,
        "timestamp": _utc_now(),
    }
    data["revisions"].append(rev)
    _save_ledger(ledger_path, data)
    warnings = _missing_files(from_image=from_image, to_image=to_image)
    return {
        "ok": True,
        "revision": rev,
        "structural_redesign_completed": data["structural_redesign_completed"],
        **({"unused": unused} if unused else {}),
        **({"warnings": warnings} if warnings else {}),
    }


def ledger_verify_finding(
    ledger_path: str | Path,
    *,
    finding_id: str,
    verdict: str,
    evidence: str,
    image: str | None = None,
    reviewer: str | None = None,
) -> dict[str, Any]:
    """Close, reopen, or withdraw a finding strictly with observed pixel evidence."""
    if verdict not in ("verified_closed", "still_open", "regressed", "withdrawn"):
        raise ValueError(f"Invalid verdict {verdict!r}")
    if len(evidence.strip()) < 10:
        raise ValueError("Verification requires concrete visible evidence (>= 10 characters)")
    data = _load_ledger(ledger_path)
    target = next((f for f in data["findings"] if f["id"] == finding_id), None)
    if target is None:
        raise ValueError(f"Finding '{finding_id}' not found")
    target["status"] = "open" if verdict in ("still_open", "regressed") else verdict
    target["verification_history"].append(
        {
            "verdict": verdict,
            "evidence": evidence.strip(),
            "image": image,
            "reviewer": (reviewer or "").strip() or None,
            "timestamp": _utc_now(),
        }
    )
    _save_ledger(ledger_path, data)
    warnings = _missing_files(image=image)
    return {"ok": True, "finding": target, **({"warnings": warnings} if warnings else {})}


def ledger_status(ledger_path: str | Path) -> dict[str, Any]:
    """Compute gate readiness across open required findings, refinements, and redesign requirement."""
    data = _load_ledger(ledger_path)
    findings = data["findings"]
    open_required = [
        f for f in findings if f["impact"] == "required" and f["status"] not in ("verified_closed", "withdrawn")
    ]
    closed_required = [
        f for f in findings if f["impact"] == "required" and f["status"] in ("verified_closed", "withdrawn")
    ]
    open_refinements = [
        f for f in findings if f["impact"] == "refinement" and f["status"] not in ("verified_closed", "withdrawn")
    ]
    redesign_missing = _redesign_missing(data)
    ready = len(open_required) == 0 and not redesign_missing
    redesign = _last_redesign(data)
    check = (redesign or {}).get("redesign_check") or {}
    evidence = {key: check[key] for key in ("declared", "measured", "note") if key in check}
    next_steps: dict[str, str] = {}
    if open_required:
        next_steps["verify_each_open_finding"] = _command(
            "verify",
            shlex.quote(str(ledger_path)),
            f"--id {open_required[0]['id']} --verdict verified_closed",
            '--evidence "WHAT YOU SEE" --reviewer NAME',
        )
    if redesign_missing:
        next_steps |= _redesign_commands(ledger_path)
    return {
        "ok": ready,
        "schema": SCHEMA_VERSION,
        "stage": data["stage"],
        "ready_for_acceptance": ready,
        "redesign_required": bool(data.get("require_structural_redesign")),
        "structural_redesign_completed": bool(data.get("structural_redesign_completed")),
        "open_required_count": len(open_required),
        "closed_required_count": len(closed_required),
        "open_refinement_count": len(open_refinements),
        "revision_count": len(data["revisions"]),
        "open_required_ids": [f["id"] for f in open_required],
        "open_refinement_ids": [f["id"] for f in open_refinements],
        "redesign_waived": bool(data.get("structural_redesign_waived")),
        "redesign_evidence": evidence or None,
        "independence": _independence_report(data),
        **({"next": next_steps} if next_steps else {}),
    }


def _plain_png(source: Path, target: Path) -> None:
    """Copy the pixels of an image and nothing else: tags and comments can name the version."""
    image = open_upright(source)
    icc_profile = image.info.get("icc_profile")
    image = image.convert("RGBA" if "A" in image.getbands() or "transparency" in image.info else "RGB")
    image.info.clear()
    image.save(target, format="PNG", icc_profile=icc_profile)


def _evidence_sheet(
    out_dir: Path,
    before: Path,
    after: Path,
    findings: list[dict[str, Any]],
    *,
    whole: bool,
    seed: int | None,
) -> tuple[dict[str, Any], list[str]]:
    """Put the two images side by side, blind: a crop for each finding with a box, and the whole image if asked."""
    size_a, size_b = open_upright(before).size, open_upright(after).size
    same_size, longest = size_a == size_b, max(*size_a, *size_b)
    boxed = [f for f in findings if f.get("bbox") and len(f["bbox"]) == 4]
    unused: list[str] = []
    if boxed and not same_size:
        unused.append("The finding boxes were not cropped, because the two images differ in size.")
        boxed = []
    regions = [f"{f['id']}:{','.join(str(v) for v in f['bbox'])}" for f in boxed]
    if whole or len(boxed) < len(findings) or not regions:
        regions.append("whole:0,0,1,1")
    sheet = build_review_sheet(
        out_dir / "evidence_sheet.png",
        images=[before, after],
        labels=["reference_plate", "submitted_plate"],
        regions=regions,
        blind=True,
        seed=seed,
        key_out=out_dir.parent / f"{out_dir.name}_answer_key.json",
        max_side=max(1800, longest + 100),  # a whole image is one crop, so the page must hold it
        diff_strip=True,
        view_code=True,
    )
    return sheet, unused + sheet.get("unused", [])


def ledger_build_acceptance_pack(
    ledger_path: str | Path,
    *,
    selected_image: str | Path,
    out_dir: str | Path,
    more_images: Sequence[str | Path] = (),
    baseline_image: str | Path | None = None,
    seed: int | None = None,
    allow_carried: bool = False,
    waive_redesign: bool = False,
) -> dict[str, Any]:
    """Build a blind-linted Fresh Acceptance Reviewer packet stripping author history and prior verdicts.

    ``more_images`` show the same work at another size or in another state. The before image is
    ``baseline_image``, or else the one recorded with the structural redesign.
    """
    data = _load_ledger(ledger_path)
    unused: list[str] = []
    waive_now = waive_redesign and _redesign_missing(data)
    if waive_redesign and not waive_now:
        unused.append("--no-structural-redesign was not used: the redesign gate is not blocking this ledger.")
    status = ledger_status(ledger_path)
    blocked = bool(status["open_required_ids"]) or (_redesign_missing(data) and not waive_now)
    if blocked and not allow_carried:
        reasons = []
        next_steps: dict[str, str] = {}
        if status["open_required_ids"]:
            reasons.append(f"Required findings are still open: {', '.join(status['open_required_ids'])}.")
            next_steps["verify_each_open_finding"] = status["next"]["verify_each_open_finding"]
        if _redesign_missing(data) and not waive_now:
            commands = _redesign_commands(ledger_path, str(selected_image), str(out_dir))
            reasons.append(
                f"No structural redesign is recorded. Record one with: {commands['record_the_redesign']} "
                f"(AXIS is one of {commands['axes']}). Or waive this gate with --no-structural-redesign: "
                f"{commands['or_waive_it']}"
            )
            next_steps |= commands
        return {
            "ok": False,
            "error": " ".join(["Not ready for acceptance.", *reasons]),
            "next": next_steps,
            "status": {key: value for key, value in status.items() if key != "next"},
        }

    shown = [Path(image).resolve() for image in (selected_image, *more_images)]
    for path in shown:
        if not path.is_file():
            raise FileNotFoundError(f"Selected image not found: {path}")
    base_path = None
    if baseline_image is not None:
        base_path = Path(baseline_image).resolve()
        if not base_path.is_file():
            raise FileNotFoundError(f"Baseline image not found: {base_path}")
    redesign = _last_redesign(data)
    recorded = (redesign or {}).get("from_image")
    recorded_path = Path(recorded) if recorded and Path(recorded).is_file() else None
    before = base_path or recorded_path

    out_p = Path(out_dir).resolve()  # so that "." has a parent, where the answer key goes
    replaced = [path for path in out_p.glob("*.png") if re.fullmatch(r"evidence_sheet|selected_work(_\d+)?", path.stem)]
    for path in filter(None, (*shown, base_path, recorded_path)):
        # An image from the earlier packet would be lost here, or replaced first and then compared with itself.
        if any(old.exists() and path.samefile(old) for old in replaced):
            elsewhere = out_p.with_name(f"{out_p.name}-2")
            raise ValueError(
                f"{path} belongs to the packet that this command would replace. "
                f"Write the new packet to another folder, such as --out-dir {shlex.quote(str(elsewhere))}"
            )
    out_p.mkdir(parents=True, exist_ok=True)
    for old in replaced:
        old.unlink()
    # Copy the images under neutral names, so that no path tells a version or its history
    neutral_final = out_p / "selected_work.png"
    neutral = [neutral_final, *(out_p / f"selected_work_{n}.png" for n in range(2, len(shown) + 1))]
    for source, target in zip(shown, neutral):
        _plain_png(source, target)

    required_findings = [f for f in data["findings"] if f["impact"] == "required" and f["status"] != "withdrawn"]

    # Build clean, history-free acceptance prompt (zero words from BLIND_REVIEWER_HISTORY_TERMS!)
    lines = [
        "# Independent Acceptance Check",
        "",
        f"Inspect {', '.join(f'`{image.name}`' for image in neutral)} cold against the brief and observable checks below.",
        *(["They show one piece of work at different sizes or in different states."] if more_images else []),
        "Do not assume any check already passes. Report pass or return with direct visible evidence for each item.",
        "",
        "## Original Brief",
        data["brief"],
        "",
    ]
    if data.get("constraints"):
        lines.append("## Explicit Requirements")
        for c in data["constraints"]:
            lines.append(f"- {c}")
        lines.append("")
    if required_findings:
        lines.append("## Observable Criteria to Verify")
        for idx, f in enumerate(required_findings, 1):
            lines.append(f"{idx}. **[{f['id']}]** ({f['region']}): {f['criterion']}")
        lines.append("")
    doubted = [fid for fid, _ in _independence(data) if any(f["id"] == fid for f in required_findings)]
    if doubted:
        lines.append("## Your Check Is the Only Independent One")
        lines.append(f"No second person has signed off on these items: {', '.join(doubted)}. Look closely at each.")
        lines.append("")

    # The gate cannot see structure, so a fresh pair of eyes is asked whether the declared axis really differs.
    question = None
    axis_check: dict[str, Any] | None = None
    if redesign is not None:
        axis = redesign["redesign_check"]["structural_axis"]
        axis_check = {"axis": axis, "asked": before is not None}
        if before is None:
            axis_check["why_not"] = "There is no image from before the redesign. Pass --baseline-image."
        else:
            question = STRUCTURAL_AXES[axis]
            axis_check["before_image"] = str(before)

    sheet_info: dict[str, Any] | None = None
    if before is not None:
        sheet_info, notes = _evidence_sheet(
            out_p, before, neutral_final, required_findings, whole=question is not None, seed=seed
        )
        unused += notes
        pages = ", ".join(f"`{Path(page).name}`" for page in sheet_info["pages"])
        lines.append("## Matched 1:1 Region Crops")
        lines.append(
            f"Inspect {pages}. Two versions of the work appear as CANDIDATE X and CANDIDATE Y, in a random order. "
            "Quote the 4-character `CODE:` printed at the bottom."
        )
        lines.append("")
        if question is not None:
            lines.append("## One Question About Structure")
            lines.append(
                f"Look at the images named `whole`. Do CANDIDATE X and CANDIDATE Y differ in {question}? "
                "Answer yes or no, and name what differs. A change of color, size or spacing alone is a no."
            )
            lines.append("")
    elif seed is not None:
        unused.append("The seed was not used, because no evidence sheet was made.")

    brief_path = out_p / "acceptance_packet.md"
    brief_path.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")

    # Enforce zero blinding leakage via dstack's reviewer-mode blind_lint
    lint = blind_lint(out_p, mode="reviewer")
    if not lint.get("ok"):
        return {
            "ok": False,
            "error": "Acceptance packet failed reviewer blind-lint; remove leaked history/model terms from brief or criteria.",
            "blind_lint": lint,
            "packet_dir": str(out_p),
        }

    if waive_now:
        data["require_structural_redesign"] = False
        data["structural_redesign_waived"] = True
        _save_ledger(ledger_path, data)

    return {
        "ok": True,
        "schema": SCHEMA_VERSION,
        "packet_dir": str(out_p),
        "acceptance_brief": str(brief_path),
        "selected_work": str(neutral_final),
        **({"more_images": [str(image) for image in neutral[1:]]} if more_images else {}),
        "evidence_sheet": sheet_info,
        "blind_lint_passed": True,
        "criteria_count": len(required_findings),
        "independence": _independence_report(data),
        "axis_check": axis_check,
        **({"redesign_waived": True} if waive_now else {}),
        **({"unused": unused} if unused else {}),
    }
