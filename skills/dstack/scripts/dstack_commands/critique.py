"""lint-critique: reject unanchored adjectives and AI review filler in critique text."""

from __future__ import annotations

import re
from typing import Any

BANNED_ADJECTIVES: tuple[str, ...] = (
    "clean",
    "modern",
    "sleek",
    "minimalist",
    "aesthetic",
    "premium",
    "bold",
    "stunning",
    "classy",
    "polished",
    "cohesive",
    "beautiful",
    "gorgeous",
    "nice",
    "vibrant",
    "crisp",
)


# Adapted from pstack/unslop: AI design-review filler vocabulary, abstract metaphor
# nouns, and structural slop phrases caught when --unslop is enabled on lint-critique.
UNSLOP_VOCAB: tuple[str, ...] = (
    "additionally",
    "bespoke",
    "crucial",
    "curated",
    "delve",
    "effortless",
    "elevate",
    "enhance",
    "foster",
    "holistic",
    "landscape",
    "leverage",
    "pivotal",
    "seamless",
    "showcase",
    "sophisticated",
    "striking",
    "synergy",
    "testament",
    "timeless",
    "underscore",
    "utilize",
)


UNSLOP_METAPHOR_NOUNS: tuple[str, ...] = (
    "flywheel",
    "harness",
    "nexus",
    "north star",
    "paradigm",
    "primitive",
    "ratchet",
    "scaffolding",
    "substrate",
    "surface",
    "vector",
    "wedge",
)


_UNSLOP_VOCAB_RE = re.compile(
    r"\b(" + "|".join(re.escape(w) for w in UNSLOP_VOCAB) + r")\b",
    re.IGNORECASE,
)


_UNSLOP_METAPHOR_RE = re.compile(
    r"\b(" + "|".join(re.escape(w) for w in UNSLOP_METAPHOR_NOUNS) + r")\b",
    re.IGNORECASE,
)


_UNSLOP_PHRASE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("not_just_but", re.compile(r"\bnot\s+just\b[^.\n]{1,80}\bbut\b", re.IGNORECASE)),
    ("serves_as", re.compile(r"\b(?:serves|stands)\s+as\b|\bboasts\b", re.IGNORECASE)),
    ("filler_phrase", re.compile(r"\bin\s+order\s+to\b|\bit\s+is\s+important\s+to\s+note\b", re.IGNORECASE)),
)


_ADJECTIVE_RE = re.compile(
    r"\b(" + "|".join(re.escape(w) for w in BANNED_ADJECTIVES) + r")\b",
    re.IGNORECASE,
)


# Objective measurements allowed to anchor a critique line:
# hex (#RGB/#RRGGBB/#RRGGBBAA), %, px, deg, ms, s, fps, LUFS, dB/dBFS,
# ratio x:y, cx/cy, box_2d, ΔE/dE (+ optional numeric comparator), M50,
# O1..O6, A10..T99, T0/T1 tier tags, and override:<contract> anchors.
_OBJECTIVE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"#[0-9A-Fa-f]{3}(?:[0-9A-Fa-f]{3}(?:[0-9A-Fa-f]{2})?)?\b"),
    re.compile(r"-?\d+(?:\.\d+)?\s*%"),
    re.compile(r"-?\d+(?:\.\d+)?\s*(?:px|deg|ms|s|fps|LUFS|dBFS|dB)\b", re.IGNORECASE),
    re.compile(r"\b\d+(?:\.\d+)?\s*:\s*\d+(?:\.\d+)?\b"),
    re.compile(r"\b(?:cx|cy|box_2d)\b", re.IGNORECASE),
    re.compile(r"(?<![A-Za-z0-9_])(?:ΔE|dE)(?:76|2000|00)?(?:\s*(?:<=|>=|[=<>~≈])\s*\d+(?:\.\d+)?)?(?![A-Za-z0-9_])"),
    re.compile(r"\b(?:M50|O[1-6]|[A-T][1-9]\d)\b"),
    re.compile(r"\b(?:T[01]|Tier\s*[01])\b"),
    re.compile(r"\boverride\s*:\s*\S+", re.IGNORECASE),
)


def _has_objective_anchor(line: str) -> bool:
    return any(p.search(line) is not None for p in _OBJECTIVE_PATTERNS)


def lint_critique(text: str, *, unslop: bool = False) -> dict[str, Any]:
    """Scan critique text for banned empty adjectives lacking same-line objective anchors.

    When unslop=True, also flags AI design-prose slop vocabulary, unanchored abstract
    metaphor nouns, and structural filler phrases adapted from pstack/unslop.
    """
    lines = text.splitlines()
    violations: list[dict[str, Any]] = []
    unslop_violations: list[dict[str, Any]] = []
    non_empty_lines = 0
    objective_lines = 0

    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped:
            continue
        non_empty_lines += 1
        has_obj = _has_objective_anchor(line)
        if has_obj:
            objective_lines += 1

        matches = _ADJECTIVE_RE.findall(line)
        if matches and not has_obj:
            seen: list[str] = []
            for adj in matches:
                low = adj.lower()
                if low not in seen:
                    seen.append(low)
            violations.append(
                {
                    "line": idx,
                    "adjectives": seen,
                    "text": line,
                }
            )

        if unslop:
            slop_hits: list[str] = []
            for word in _UNSLOP_VOCAB_RE.findall(line):
                low = word.lower()
                if low not in slop_hits:
                    slop_hits.append(low)
            if not has_obj:
                for noun in _UNSLOP_METAPHOR_RE.findall(line):
                    low = f"metaphor:{noun.lower()}"
                    if low not in slop_hits:
                        slop_hits.append(low)
            for rule_name, pattern in _UNSLOP_PHRASE_PATTERNS:
                if pattern.search(line) is not None:
                    tag = f"phrase:{rule_name}"
                    if tag not in slop_hits:
                        slop_hits.append(tag)
            if slop_hits:
                unslop_violations.append(
                    {
                        "line": idx,
                        "patterns": slop_hits,
                        "text": line,
                    }
                )

    density = round(objective_lines / non_empty_lines, 4) if non_empty_lines > 0 else 0.0
    result: dict[str, Any] = {
        "ok": len(violations) == 0 and (not unslop or len(unslop_violations) == 0),
        "total_lines": len(lines),
        "violations": violations,
        "objective_density": density,
    }
    if unslop:
        result["unslop_violations"] = unslop_violations
    return result
