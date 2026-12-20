"""Machine-enforced evolutionary review ledger & Fresh Acceptance Gate.

Closes common agentic visual-review failure modes:
1. **Impact classification**: separates ``required`` repairs (block acceptance and carry
   across stages until verified with before/after pixel evidence) from ``refinement`` polish
   items (hard-capped at ``max_refinement_attempts`` to prevent infinite micro-tweaks).
2. **Whole-Image Structural Redesign Gate**: enforces that the mandatory Generation-2 study
   redesign changes an explicit structural axis (not mere qualifier-only tuning such as
   "larger", "brighter", "softer") and optionally confirms real pixel delta via ``pixel-diff``.
3. **Fresh Acceptance Gate (``accept-pack``)**: strips author history, revision counts, prior
   verdicts, and model names; packs matched baseline-vs-final ``review-sheet`` crops + clean
   acceptance brief; and runs ``blind_lint(..., mode="reviewer")`` to prove zero leaks.
"""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .blind import blind_lint
from .compare import pixel_diff
from .review_sheet import build_review_sheet

SCHEMA_VERSION = "dstack.review-ledger/v1"

STRUCTURAL_AXES: frozenset[str] = frozenset(
    {
        "viewpoint",
        "layout_grid",
        "hierarchy",
        "enclosure_occlusion",
        "figure_ground",
        "typography_path",
        "interaction_model",
        "medium_construction",
    }
)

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


def _structural_core_tokens(sentence: str) -> set[str]:
    stop = {"a", "an", "the", "is", "are", "with", "of", "in", "on", "to", "for", "and", "or", "by", "at", "from"}
    return {tok for tok in _TOKEN_RE.findall(sentence.lower()) if tok not in stop and tok not in _TUNING_QUALIFIERS}


def check_structural_redesign(
    before_desc: str,
    after_desc: str,
    structural_axis: str,
    *,
    before_image: str | Path | None = None,
    after_image: str | Path | None = None,
    min_changed_pct: float = 3.0,
) -> dict[str, Any]:
    """Verify a redesign actually changes structure rather than qualifier-only tuning."""
    if structural_axis not in STRUCTURAL_AXES:
        raise ValueError(
            f"Invalid structural_axis '{structural_axis}'; choose from {', '.join(sorted(STRUCTURAL_AXES))}"
        )
    before_core = _structural_core_tokens(before_desc)
    after_core = _structural_core_tokens(after_desc)
    if not before_core or not after_core:
        raise ValueError("Provide concrete whole-image structural descriptions for before and after")
    union = before_core | after_core
    jaccard = len(before_core & after_core) / len(union)
    # If >= 80% of non-qualifier content words match, it is tuning disguised as redesign.
    text_is_structural = jaccard < 0.80

    pixel_check: dict[str, Any] | None = None
    pixel_is_structural = True
    if before_image is not None and after_image is not None:
        diff = pixel_diff(before_image, after_image)
        changed_pct = float(diff.get("changed_pixel_pct", diff.get("changed_pct", 0.0)))
        mean_de = float(diff.get("mean_delta_e", 0.0))
        pixel_is_structural = changed_pct >= min_changed_pct and mean_de >= 1.5
        pixel_check = {
            "changed_pct": changed_pct,
            "mean_delta_e": mean_de,
            "min_changed_pct": min_changed_pct,
            "passed": pixel_is_structural,
        }

    ok = text_is_structural and pixel_is_structural
    reasons: list[str] = []
    if not text_is_structural:
        reasons.append(
            f"Before/after structural sentences share {jaccard * 100:.0f}% non-qualifier words; this reads as local tuning, not a governing structural redesign."
        )
    if not pixel_is_structural and pixel_check is not None:
        reasons.append(
            f"Rendered pixel delta ({pixel_check['changed_pct']:.2f}% changed, mean dE={pixel_check['mean_delta_e']:.2f}) is below structural redesign threshold."
        )
    return {
        "ok": ok,
        "structural_axis": structural_axis,
        "core_token_similarity": round(jaccard, 4),
        "text_is_structural": text_is_structural,
        "pixel_check": pixel_check,
        "reasons": reasons,
    }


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
    _save_ledger(ledger_path, data)
    return {
        "ok": True,
        "ledger": str(ledger_path),
        "stage": stage,
        "require_structural_redesign": data["require_structural_redesign"],
    }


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
    return {"ok": True, "finding": entry}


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
                "error": "Structural redesign gate rejected (reads as local tuning).",
                "redesign_check": redesign_report,
            }
        data["structural_redesign_completed"] = True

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
        "from_image": from_image,
        "to_image": to_image,
        "structural_redesign": structural_redesign,
        "redesign_check": redesign_report,
        "timestamp": _utc_now(),
    }
    data["revisions"].append(rev)
    _save_ledger(ledger_path, data)
    return {"ok": True, "revision": rev, "structural_redesign_completed": data["structural_redesign_completed"]}


def ledger_verify_finding(
    ledger_path: str | Path,
    *,
    finding_id: str,
    verdict: str,
    evidence: str,
    image: str | None = None,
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
        {"verdict": verdict, "evidence": evidence.strip(), "image": image, "timestamp": _utc_now()}
    )
    _save_ledger(ledger_path, data)
    return {"ok": True, "finding": target}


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
    redesign_missing = bool(data.get("require_structural_redesign")) and not bool(
        data.get("structural_redesign_completed")
    )
    ready = len(open_required) == 0 and not redesign_missing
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
    }


def ledger_build_acceptance_pack(
    ledger_path: str | Path,
    *,
    selected_image: str | Path,
    out_dir: str | Path,
    baseline_image: str | Path | None = None,
    seed: int = 42,
    allow_carried: bool = False,
) -> dict[str, Any]:
    """Build a blind-linted Fresh Acceptance Reviewer packet stripping author history and prior verdicts."""
    data = _load_ledger(ledger_path)
    status = ledger_status(ledger_path)
    if not allow_carried and not status["ready_for_acceptance"]:
        return {
            "ok": False,
            "error": "Deliverable is not ready for acceptance: resolve open required findings and structural redesign gate first.",
            "status": status,
        }

    sel_path = Path(selected_image).resolve()
    if not sel_path.is_file():
        raise FileNotFoundError(f"Selected image not found: {sel_path}")

    out_p = Path(out_dir)
    out_p.mkdir(parents=True, exist_ok=True)
    # Copy selected image under neutral filename so path never leaks variant/version history
    neutral_final = out_p / "selected_work.png"
    neutral_final.write_bytes(sel_path.read_bytes())

    required_findings = [f for f in data["findings"] if f["impact"] == "required"]

    # Build clean, history-free acceptance prompt (zero words from BLIND_REVIEWER_HISTORY_TERMS!)
    lines = [
        "# Independent Acceptance Check",
        "",
        "Inspect `selected_work.png` cold against the brief and observable checks below.",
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

    sheet_info: dict[str, Any] | None = None
    bbox_findings = [f for f in required_findings if f.get("bbox") and len(f["bbox"]) == 4]
    if baseline_image is not None and bbox_findings:
        base_path = Path(baseline_image).resolve()
        if not base_path.is_file():
            raise FileNotFoundError(f"Baseline image not found: {base_path}")
        reg_specs = [f"{f['id']}:{f['bbox'][0]},{f['bbox'][1]},{f['bbox'][2]},{f['bbox'][3]}" for f in bbox_findings]
        sheet_info = build_review_sheet(
            out_p / "evidence_sheet.png",
            images=[base_path, sel_path],
            labels=["reference_plate", "submitted_plate"],
            regions=reg_specs,
            blind=True,
            seed=seed,
            key_out=out_p.parent / f"{out_p.name}_answer_key.json",
            diff_strip=True,
            view_code=True,
        )
        lines.append("## Matched 1:1 Region Crops")
        lines.append(
            "Inspect `evidence_sheet.png` (neutral shuffled columns + perceptual difference strip) and quote the 4-character `CODE:` printed at the bottom."
        )
        lines.append("")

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

    return {
        "ok": True,
        "schema": SCHEMA_VERSION,
        "packet_dir": str(out_p),
        "acceptance_brief": str(brief_path),
        "selected_work": str(neutral_final),
        "evidence_sheet": sheet_info,
        "blind_lint_passed": True,
        "criteria_count": len(required_findings),
    }
