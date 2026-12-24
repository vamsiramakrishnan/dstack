"""lint-critique: reject praise without evidence, unanchored adjectives and AI review filler."""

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


# --- Is there anything a second person could check? ------------------------------------------------------------
#
# A critique needs at least one observable fact: a size, a position, a color value, a count, or a named thing and
# what is wrong with it. "It is better" has none. The word lists lean toward accepting: they only have to tell a
# description from a bare opinion.

_COLOR = (
    r"red|orange|yellow|green|blue|purple|violet|pink|brown|black|white|gr[ae]y|cream|beige|teal|navy|gold|silver|"
    r"cyan|magenta|maroon|olive|ivory|charcoal"
)
# Things that can be pointed at. "Hand" and "eye" are left out: "on the other hand", "draws the eye".
_NOUN = (
    r"arrow|avatar|axis|background|badge|banner|bar|baseline|border|box|bullet|button|caption|card|cell|chart|"
    r"checkbox|chip|circle|column|corner|cursor|dialog|digit|divider|dot|edge|face|field|figure|fold|font|footer|form|"
    r"frame|graph|gutter|header|heading|headline|hero|icon|illustration|image|input|label|legend|letter|line|link|"
    r"list|logo|margin|menu|modal|nav|number|object|padding|panel|paragraph|photo|picture|popup|price|rectangle|row|"
    r"rule|screen|sentence|shadow|shape|sidebar|slider|square|subtitle|tab|table|text|thumbnail|title|toggle|tooltip|"
    r"total|word"
)
_COUNTABLE = (
    rf"{_NOUN}|block|color|family|group|item|layer|level|section|shade|size|step|style|typeface|weight|click|tap"
)
# Words for the work as a whole or for a quality of it. "The layout is off" points at nothing.
_ABSTRACT = frozenset(
    "approach attention balance brand candidate choice clarity color colors composition concept contrast craft design "
    "designer detail details direction draft energy experience feel feeling flow focus hierarchy idea identity "
    "improvement impression look message mood one option overall page palette point polish presence quality result "
    "rhythm sense space spacing story style system team thing things tone typography version vibe way weight "
    "whitespace whole work".split()
)
_MODIFIERS = frozenset(
    "bottom current entire first general last left new old other overall right same second top very visual whole".split()
)
_DEFECT = (
    r"overlap\w*|collid\w+|clip\w*|cropp?\w*|cut(?:s|ting)? off|cut[- ]off|truncat\w+|ellips\w+|wraps?|wrapping|"
    r"overflow\w*|spill\w*|runs? (?:off|into|past|over)|bleeds?|hides|hidden|cover(?:s|ed|ing)|obscur\w+|missing|"
    r"absent|disappear\w*|vanish\w*|invisible|unreadable|illegible|unlabell?ed|misalign\w*|unaligned|uneven|"
    r"not (?:aligned|centered|centred|visible|readable)|off[- ]cent(?:er|re)\w*|touch(?:es|ing)|crowd(?:s|ed|ing)|"
    r"crush\w+|squeez\w+|squash\w+|stretch\w+|distort\w+|pixelat\w+|blurr?\w*|duplicat\w+|repeat(?:s|ed)|"
    r"merg(?:es|ed|ing)|blends? (?:in)?to|(?:gets?|is|are) lost|flicker\w*|orphan\w*|widow(?:ed)?|"
    r"scrolls? (?:sideways|horizontally)|(?:cannot|can't|hard to) (?:be )?(?:read|see|seen|find|found|tap|tell|told)|"
    r"(?:(?:has|have|with) no|without (?:a|an|any))(?! (?:issue|problem|complaint|note|doubt|weak))"
)
_PLACE = (
    r"above|below|beneath|underneath|under|behind|in front of|beside|next to|inside|outside|against|on top of|"
    r"(?:top|bottom)[- ](?:left|right)|(?:at|on|to|near|along) the (?:very )?(?:top|bottom|left|right|cent(?:er|re)|middle)|"
    r"(?:left|right|top|bottom) (?:edge|corner|side|half|third)|aligned|cent(?:er|re)d|stacked|starts? at|ends? at|"
    r"sits (?:on|over|at|too)|(?:points|falls) (?:at|to|toward)|same (?:size|color|colour|width|height|weight) as|"
    r"(?:wider|narrower|taller|shorter|larger|smaller|bigger|thinner|thicker|darker|lighter|heavier|bolder|higher|"
    r"lower|closer|tighter|brighter|fainter) than|"
    r"too (?:small|large|big|close|far|faint|light|dark|thin|wide|narrow|long|short|low|high|tight)"
)
_MEASURED_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"#[0-9a-f]{3}(?:[0-9a-f]{3}(?:[0-9a-f]{2})?)?\b|\b(?:rgba?|hsla?|oklch)\(", re.I),
    re.compile(r"\d(?:\.\d+)?\s*%(?!\s*(?:better|worse|sure|confident|agree|improve))", re.I),
    re.compile(r"\d(?:\.\d+)?\s*(?:px|pt|rem|em|mm|cm|deg|°|ms|s|fps|lufs|dbfs|db)(?![a-z0-9])", re.I),
    re.compile(r"\b\d+(?:\.\d+)?\s*:\s*\d+(?:\.\d+)?\b|[$€£¥]\s?\d"),
    re.compile(r"(?:ΔE|\bdE)\w*\s*(?:<=|>=|[=<>~≈])?\s*\d|\b(?:cx|cy|box_2d)\b"),
    # A count: "two lines", "four different type sizes", "one column".
    re.compile(
        rf"\b(?:\d+|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|zero|no)\s+(?:[a-z-]+\s+){{0,2}}?"
        rf"(?:{_COUNTABLE})(?:e?s)\b|\b(?:one|a single)\s+(?:{_NOUN})\b",
        re.I,
    ),
    re.compile(r"\b(?:at|from|to|of|by)\s+\d+(?![\d/.]|\s*(?:%|out of))", re.I),
)
# A thing by name: from the list above, or quoted as it appears on screen.
_NAMED_RE = re.compile(rf"\b(?:{_NOUN}|axe)(?:e?s)?\b|(?<!\w)[\"“'‘][^\"”'’]{{2,60}}[\"”'’](?!\w)", re.I)
_DETERMINED_RE = re.compile(r"\b(?:the|a|an|its|his|her|their|each|every|both)\s+([a-z-]+)(?:\s+([a-z-]+))?", re.I)
_DEFECT_RE = re.compile(rf"\b(?:{_DEFECT})\b", re.I)
_PLACE_RE = re.compile(rf"\b(?:{_PLACE})\b", re.I)
_COLOR_RE = re.compile(rf"\b(?:{_COLOR})\b", re.I)


def _names_a_thing(sentence: str) -> bool:
    """A thing outside the noun list: "the kettle handle", but not "the overall composition"."""
    for match in _DETERMINED_RE.finditer(sentence):
        words = [word.lower() for word in match.groups() if word]
        head = next((word for word in words if word not in _MODIFIERS), None)
        if head and head not in _ABSTRACT:
            return True
    return False


def _states_a_fact(sentence: str) -> bool:
    # The stamp that proves a sheet was opened says nothing about the work.
    sentence = re.sub(r"\bCODE\s*:\s*\w+", " ", sentence)
    if any(pattern.search(sentence) for pattern in _MEASURED_PATTERNS):
        return True
    if _NAMED_RE.search(sentence):
        return any(pattern.search(sentence) for pattern in (_DEFECT_RE, _PLACE_RE, _COLOR_RE))
    return _DEFECT_RE.search(sentence) is not None and _names_a_thing(sentence)


def _sentences(text: str) -> list[tuple[int, str]]:
    found = []
    for number, line in enumerate(text.splitlines(), start=1):
        if line.lstrip().startswith("#"):
            continue
        line = re.sub(r"^\s*(?:[-*>]|\d+[.)])\s+", "", line)
        found += [(number, part.strip()) for part in re.split(r"(?<=[.!?;])\s+", line) if re.search(r"\w", part)]
    return found


def lint_critique(text: str, *, unslop: bool = False, require_evidence: bool = True) -> dict[str, Any]:
    """Scan critique text for banned empty adjectives lacking same-line objective anchors.

    Unless ``require_evidence`` is off, the text also needs at least one sentence with an observable fact.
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
    sentences = _sentences(text)
    if require_evidence and not any(_states_a_fact(sentence) for _, sentence in sentences):
        result["ok"] = False
        result["missing_evidence"] = {
            "fix": (
                "No sentence says anything a second person could check. Support a sentence below with a size, "
                "a position, a color value, a count, or a named element and what is wrong with it."
            ),
            "support": [{"line": line, "sentence": sentence} for line, sentence in sentences[:5]],
        }
    return result
