"""ledger: append-only decision log with habit warnings and diagnosis."""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .common import _parse_csv_list, _parse_hex, _rgb_to_hex


def ledger_add(
    ledger_path: str | Path,
    rule: str,
    hypothesis: str,
    verdict: str,
    before: str | None = None,
    after: str | None = None,
    operators: Sequence[str] | str | None = None,
    palette: Sequence[str] | str | None = None,
    override: str | None = None,
    premise: str | None = None,
    delta_e: float | None = None,
) -> dict[str, Any]:
    """Append a structured look-dev entry to a JSONL visual decision ledger."""
    if verdict not in ("kept", "reverted"):
        raise ValueError(f"Invalid verdict '{verdict}'; expected 'kept' or 'reverted'")
    if not rule.strip():
        raise ValueError("Rule ID must be non-empty")

    op_list = _parse_csv_list(operators)
    raw_palette = _parse_csv_list(palette)
    norm_palette = [_rgb_to_hex(_parse_hex(h)) for h in raw_palette]

    override_clean: str | None = None
    if override is not None:
        if "=" not in override:
            raise ValueError(f"Invalid --override '{override}'; expected rule=contract")
        lhs, rhs = override.split("=", 1)
        if not lhs.strip() or not rhs.strip():
            raise ValueError(f"Invalid --override '{override}'; rule and contract must be non-empty")
        override_clean = f"{lhs.strip()}={rhs.strip()}"

    premise_clean = premise.strip() if isinstance(premise, str) and premise.strip() else None
    delta_e_clean = round(float(delta_e), 4) if delta_e is not None else None

    path = Path(ledger_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    entry: dict[str, Any] = {
        "ts": datetime.now(UTC).isoformat(),
        "rule": rule.strip(),
        "hypothesis": hypothesis,
        "verdict": verdict,
        "before": before,
        "after": after,
        "operators": op_list,
        "palette": norm_palette,
        "override": override_clean,
        "premise": premise_clean,
        "delta_e": delta_e_clean,
    }
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")

    return {
        "ok": True,
        "action": "add",
        "ledger": str(path),
        "entry": entry,
    }


def _read_ledger_entries(ledger_path: str | Path) -> list[dict[str, Any]]:
    path = Path(ledger_path)
    if not path.is_file():
        raise FileNotFoundError(f"Ledger file not found: {path}")
    entries: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for line_no, raw in enumerate(fh, start=1):
            stripped = raw.strip()
            if not stripped:
                continue
            item = json.loads(stripped)
            verdict = item.get("verdict")
            if verdict not in ("kept", "reverted"):
                raise ValueError(f"Invalid verdict '{verdict}' at line {line_no}")
            entries.append(item)
    return entries


def ledger_stats(ledger_path: str | Path) -> dict[str, Any]:
    """Compute keep/revert stats, failing rules, operator habit warning, and premise warning."""
    path = Path(ledger_path)
    entries = _read_ledger_entries(path)

    total = 0
    kept = 0
    reverted = 0
    failing_counts: Counter[str] = Counter()
    premise_fail_counts: Counter[str] = Counter()
    premise_canonical: dict[str, str] = {}
    operator_counts: Counter[str] = Counter()
    kept_primary_ops: list[str | None] = []

    for item in entries:
        verdict = item["verdict"]
        rule = str(item.get("rule", "UNKNOWN"))
        ops = item.get("operators") or []
        if isinstance(ops, str):
            ops = _parse_csv_list(ops)
        clean_ops = [str(o).strip() for o in ops if str(o).strip()]
        for op in clean_ops:
            operator_counts[op] += 1

        total += 1
        if verdict == "kept":
            kept += 1
            kept_primary_ops.append(clean_ops[0] if clean_ops else None)
        else:
            reverted += 1
            failing_counts[rule] += 1
            raw_premise = item.get("premise")
            if isinstance(raw_premise, str) and raw_premise.strip():
                p_norm = " ".join(raw_premise.strip().lower().split())
                premise_fail_counts[p_norm] += 1
                premise_canonical.setdefault(p_norm, raw_premise.strip())

    keep_rate = round(kept / total, 4) if total > 0 else 0.0
    top_failing = [
        {"rule": rule, "reverted": count}
        for rule, count in sorted(failing_counts.items(), key=lambda kv: (-kv[1], kv[0]))
    ]
    sorted_op_counts = dict(sorted(operator_counts.items(), key=lambda kv: (-kv[1], kv[0])))

    # habit_warning: True iff the last 3+ kept entries share the exact same primary operator.
    last_three = kept_primary_ops[-3:]
    habit_warning = (
        len(last_three) == 3
        and all(op is not None for op in last_three)
        and len({op.lower() for op in last_three if op is not None}) == 1
    )
    recent_operators = [op for op in kept_primary_ops if op is not None][-5:]

    # premise_warning (from pstack/principle-attack-the-premise): True iff >= 2 reverted
    # entries fail the same rule OR share the same underlying premise.
    mistake_classes = [
        {"rule": rule, "reverted": count}
        for rule, count in sorted(failing_counts.items(), key=lambda kv: (-kv[1], kv[0]))
        if count >= 2
    ]
    premise_triggers: list[dict[str, Any]] = [
        {"type": "rule", "key": mc["rule"], "reverted": mc["reverted"]} for mc in mistake_classes
    ]
    for p_norm, count in sorted(premise_fail_counts.items(), key=lambda kv: (-kv[1], kv[0])):
        if count >= 2:
            premise_triggers.append({"type": "premise", "key": premise_canonical[p_norm], "reverted": count})
    premise_warning = len(premise_triggers) > 0

    return {
        "ok": True,
        "action": "stats",
        "ledger": str(path),
        "total": total,
        "kept": kept,
        "reverted": reverted,
        "keep_rate": keep_rate,
        "top_failing_rules": top_failing,
        "mistake_classes": mistake_classes,
        "operator_counts": sorted_op_counts,
        "recent_operators": recent_operators,
        "habit_warning": habit_warning,
        "premise_warning": premise_warning,
        "premise_triggers": premise_triggers,
    }


def _recommend_enforcement_level(rule_id: str) -> tuple[str, str]:
    low = rule_id.lower()
    if low.startswith("t0") or "wcag" in low or "contrast" in low or "figure" in low:
        return (
            "L1: Grammar/Token Architecture",
            f"Make {rule_id} unrepresentable in color/surface token definitions, then gate with `contrast` or `pixel-audit`.",
        )
    if low.startswith("t1") or "calm" in low or "accent" in low or "grain" in low:
        return (
            "L2: Executable Perceptual Gate",
            f"Lock {rule_id} threshold or domain preset in `pixel-audit` and remove decorative chrome in component layout.",
        )
    if low.startswith("m50") or "parity" in low or "seek" in low or "diff" in low:
        return (
            "L3: Visual Parity / Regression Check",
            f"Add a deterministic `pixel-diff` regression gate for {rule_id} before landing edits.",
        )
    return (
        "L1: Grammar/Token Architecture",
        f"Promote recurring failure class {rule_id} from prose into token schema, layout budget, or an executable CLI gate.",
    )


def ledger_diagnose(ledger_path: str | Path) -> dict[str, Any]:
    """Mine a visual ledger for mistake classes, premise-breaker stops, habit streaks, and override fatigue."""
    path = Path(ledger_path)
    entries = _read_ledger_entries(path)
    stats = ledger_stats(path)

    override_counts: Counter[str] = Counter()
    for item in entries:
        ov = item.get("override")
        if isinstance(ov, str) and "=" in ov:
            ov_rule = ov.split("=", 1)[0].strip()
            if ov_rule:
                override_counts[ov_rule] += 1

    total = stats["total"]
    override_fatigue: list[dict[str, Any]] = []
    if total > 0:
        for ov_rule, cnt in sorted(override_counts.items(), key=lambda kv: (-kv[1], kv[0])):
            share = round(cnt / total, 4)
            if cnt >= 2 and share > 0.30:
                override_fatigue.append(
                    {
                        "rule": ov_rule,
                        "override_count": cnt,
                        "share": share,
                        "action": (
                            f"'{ov_rule}' overridden in {cnt}/{total} ({round(share * 100, 1)}%) entries; "
                            "calibrate a domain rubric preset instead of repeating ad-hoc overrides."
                        ),
                    }
                )

    escalations: list[dict[str, Any]] = []
    for mc in stats["mistake_classes"]:
        level, action = _recommend_enforcement_level(mc["rule"])
        escalations.append(
            {
                "rule": mc["rule"],
                "reverted": mc["reverted"],
                "recommended_level": level,
                "action": action,
            }
        )

    repeated_op = stats["recent_operators"][-1] if stats["habit_warning"] and stats["recent_operators"] else None
    action_required = bool(
        stats["premise_warning"] or stats["habit_warning"] or len(escalations) > 0 or len(override_fatigue) > 0
    )

    return {
        "ok": not action_required,
        "action": "diagnose",
        "ledger": str(path),
        "action_required": action_required,
        "total": total,
        "keep_rate": stats["keep_rate"],
        "premise_warning": stats["premise_warning"],
        "premise_breakers": stats["premise_triggers"],
        "mistake_classes": escalations,
        "habit_alert": {
            "active": stats["habit_warning"],
            "repeated_operator": repeated_op,
            "recent_operators": stats["recent_operators"],
        },
        "override_fatigue": override_fatigue,
    }


def ledger_export_tsv(ledger_path: str | Path, out_tsv: str | Path) -> dict[str, Any]:
    """Export a dstack JSONL visual decision ledger into pstack's show-me-your-work decisions.tsv format."""
    path = Path(ledger_path)
    entries = _read_ledger_entries(path)
    out_p = Path(out_tsv)
    out_p.parent.mkdir(parents=True, exist_ok=True)

    def _clean(val: Any) -> str:
        return re.sub(r"[\t\r\n]+", " ", str(val or "")).strip()

    lines = ["ts\tphase\tdecision\twhy\tevidence\tresult"]
    for e in entries:
        ts = _clean(e.get("timestamp") or e.get("ts") or "")
        phase = _clean(e.get("rule") or "dstack")
        ops = ",".join(e.get("operators") or [])
        decision = _clean(f"{e.get('hypothesis', '')}" + (f" [{ops}]" if ops else ""))
        why = _clean(e.get("premise") or e.get("override") or "perceptual gate iteration")
        de = e.get("delta_e")
        ev_parts = [p for p in (e.get("before"), e.get("after"), f"dE={de}" if de is not None else "") if p]
        evidence = _clean(" -> ".join(str(x) for x in ev_parts) or str(path.name))
        result = _clean(e.get("verdict") or "logged")
        lines.append(f"{ts}\t{phase}\t{decision}\t{why}\t{evidence}\t{result}")

    out_p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {
        "ok": True,
        "action": "export-tsv",
        "ledger": str(path),
        "out_tsv": str(out_p),
        "rows": len(entries),
    }
