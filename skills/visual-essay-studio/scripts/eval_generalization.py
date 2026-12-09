#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "pillow>=10",
#   "playwright>=1.45",
# ]
# ///
"""Visual Essay Studio — Fast Generalization A/B Eval Harness (ID vs OOD Transfer Matrix)."""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import subprocess
import sys
import tempfile
from typing import Any

from PIL import Image, ImageDraw

_SKILL_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SDK_PYTHON = os.path.join(_SKILL_ROOT, "sdk", "python")
if _SDK_PYTHON not in sys.path:
    sys.path.insert(0, _SDK_PYTHON)

from visual_essay_sdk import StudioError, contracts, qa  # noqa: E402

_DEFAULT_EVALS_PATH = os.path.join(_SKILL_ROOT, "evals", "evals.json")
_SCAN_EXTS = (".html", ".htm", ".js", ".mjs", ".css", ".md")
_SKIP_DIRS = frozenset({"node_modules", ".git", "__pycache__", "dist", "build", "qa", "review", ".essay"})


def load_matrix(evals_path: str | None = None) -> list[dict[str, Any]]:
    """Load the stratified ID/OOD generalization_ab_matrix from evals/evals.json."""
    path = os.path.abspath(evals_path or _DEFAULT_EVALS_PATH)
    if not os.path.isfile(path):
        raise StudioError("not_found", f"Evals file not found: {path}")
    try:
        with open(path, "r", encoding="utf-8") as fh:
            doc = json.load(fh)
    except Exception as exc:
        raise StudioError("invalid_input", f"Invalid JSON in {path}: {exc}") from exc

    matrix = doc.get("generalization_ab_matrix")
    if not isinstance(matrix, list) or not matrix:
        raise StudioError(
            "invalid_input",
            f"Missing or empty 'generalization_ab_matrix' in {path}.",
        )
    return matrix


def get_case(case_id: str, evals_path: str | None = None) -> dict[str, Any]:
    """Return a single matrix case by ID or raise StudioError."""
    matrix = load_matrix(evals_path)
    for case in matrix:
        if case.get("id") == case_id:
            return case
    valid_ids = ", ".join(str(c.get("id")) for c in matrix)
    raise StudioError(
        "invalid_input",
        f"Unknown matrix case_id '{case_id}'.",
        hint=f"Valid case IDs: {valid_ids}",
    )


def _iter_scannable_files(target: str) -> list[str]:
    abs_target = os.path.abspath(target)
    if os.path.isfile(abs_target):
        return [abs_target]
    if not os.path.isdir(abs_target):
        raise StudioError("not_found", f"Target not found: {abs_target}")
    found: list[str] = []
    for root, dirs, files in os.walk(abs_target):
        dirs[:] = sorted(d for d in dirs if d not in _SKIP_DIRS)
        for fn in sorted(files):
            if fn.lower().endswith(_SCAN_EXTS):
                found.append(os.path.join(root, fn))
    return found


def scan_bleed_patterns(target: str, patterns: list[str]) -> list[dict[str, Any]]:
    """Scan HTML/JS/CSS/MD files under target against forbidden_bleed_patterns."""
    if not patterns:
        return []
    abs_target = os.path.abspath(target)
    files = _iter_scannable_files(abs_target)
    compiled: list[tuple[str, re.Pattern[str]]] = []
    for pat in patterns:
        try:
            compiled.append((pat, re.compile(pat, re.IGNORECASE)))
        except re.error:
            compiled.append((pat, re.compile(re.escape(pat), re.IGNORECASE)))

    hits: list[dict[str, Any]] = []
    for fpath in files:
        rel = os.path.relpath(fpath, abs_target) if os.path.isdir(abs_target) else os.path.basename(fpath)
        with open(fpath, "r", encoding="utf-8", errors="ignore") as fh:
            for ln_no, line in enumerate(fh, 1):
                for raw_pat, regex in compiled:
                    for match in regex.finditer(line):
                        hits.append(
                            {
                                "file": rel,
                                "line": ln_no,
                                "pattern": raw_pat,
                                "match": match.group(0),
                                "snippet": line.strip()[:140],
                            }
                        )
    return hits


def _find_html_entrypoint(target: str) -> str | None:
    abs_target = os.path.abspath(target)
    if os.path.isfile(abs_target):
        return abs_target if abs_target.lower().endswith((".html", ".htm")) else None
    if not os.path.isdir(abs_target):
        return None
    root_index = os.path.join(abs_target, "index.html")
    if os.path.isfile(root_index):
        return root_index
    root_htmls = sorted(
        os.path.join(abs_target, fn)
        for fn in os.listdir(abs_target)
        if fn.lower().endswith((".html", ".htm")) and os.path.isfile(os.path.join(abs_target, fn))
    )
    if root_htmls:
        return root_htmls[0]
    for root, dirs, files in os.walk(abs_target):
        dirs[:] = sorted(d for d in dirs if d not in _SKIP_DIRS)
        for fn in sorted(files):
            if fn.lower().endswith((".html", ".htm")):
                return os.path.join(root, fn)
    return None


def score_case(
    case_or_id: str | dict[str, Any],
    target: str,
    *,
    out_qa: str | None = None,
    tokens: int | None = None,
    turns: int | None = None,
    no_browser: bool = False,
    evals_path: str | None = None,
) -> dict[str, Any]:
    """Score one generated essay directory or HTML file against a matrix case."""
    case = get_case(case_or_id, evals_path=evals_path) if isinstance(case_or_id, str) else dict(case_or_id)
    case_id = str(case["id"])
    split = str(case.get("split", "OOD")).upper()
    mode = str(case.get("mode", "auto")).upper()
    patterns = list(case.get("forbidden_bleed_patterns") or [])

    abs_target = os.path.abspath(target)
    if not os.path.exists(abs_target):
        raise StudioError("not_found", f"Target not found: {abs_target}")

    bleed_hits = scan_bleed_patterns(abs_target, patterns)
    bleed_count = len(bleed_hits)

    contract_res = contracts.verify_project(abs_target, mode=mode)
    contract_ok = bool(contract_res.get("ok", False))

    html_entry = _find_html_entrypoint(abs_target)
    qa_ok: bool | None = None
    seek_ok: bool | None = None
    calm_ground_ratio: float | None = None
    slop_flags: list[str] = []
    qa_error: str | None = None
    seek_error: str | None = None
    resolved_qa_dir: str | None = os.path.abspath(out_qa) if out_qa else None

    if not no_browser:
        if html_entry is None:
            qa_ok = False
            seek_ok = False
            qa_error = "No HTML entrypoint found for browser QA."
        else:
            tmp_ctx = None
            try:
                if resolved_qa_dir is None:
                    tmp_ctx = tempfile.TemporaryDirectory(prefix="vstudio_eval_qa_")
                    qa_work_dir = tmp_ctx.name
                else:
                    qa_work_dir = resolved_qa_dir
                    os.makedirs(qa_work_dir, exist_ok=True)

                try:
                    qa_res = qa.capture_and_audit(html_entry, qa_work_dir)
                    qa_ok = bool(qa_res.get("ok", False))
                    calm_ground_ratio = (qa_res.get("density_sparsity_summary") or {}).get("avg_calm_ground_ratio")
                    slop_flags = list((qa_res.get("summary") or {}).get("slop_flags") or [])
                except StudioError as exc:
                    qa_ok = False
                    qa_error = exc.message

                try:
                    seek_res = qa.seek_gate(html_entry, time_sec=3.0)
                    seek_ok = bool(seek_res.get("ok", False))
                except StudioError as exc:
                    seek_ok = False
                    seek_error = exc.message
            finally:
                if tmp_ctx is not None:
                    tmp_ctx.cleanup()

    if no_browser:
        overall_ok = bool(contract_ok and bleed_count == 0)
    else:
        overall_ok = bool(
            contract_ok
            and bleed_count == 0
            and qa_ok is True
            and seek_ok is True
            and len(slop_flags) == 0
        )

    result: dict[str, Any] = {
        "ok": overall_ok,
        "case_id": case_id,
        "split": split,
        "mode": mode,
        "target": abs_target,
        "html_entrypoint": html_entry,
        "bleed_hits": bleed_hits,
        "bleed_count": bleed_count,
        "contract_ok": contract_ok,
        "contract_errors": list(contract_res.get("errors") or []),
        "qa_ok": qa_ok,
        "seek_ok": seek_ok,
        "calm_ground_ratio": calm_ground_ratio,
        "slop_flags": slop_flags,
        "turns": turns,
        "tokens": tokens,
        "browser_skipped": bool(no_browser),
    }
    if resolved_qa_dir and not no_browser:
        result["qa_dir"] = resolved_qa_dir
    if qa_error:
        result["qa_error"] = qa_error
    if seek_error:
        result["seek_error"] = seek_error
    return result


def _is_mechanical_pass(score: dict[str, Any]) -> bool:
    contract_ok = bool(score.get("contract_ok", False))
    slop_ok = len(score.get("slop_flags") or []) == 0
    if score.get("browser_skipped") or (score.get("qa_ok") is None and score.get("seek_ok") is None):
        return contract_ok and slop_ok
    return contract_ok and bool(score.get("qa_ok", False)) and bool(score.get("seek_ok", False)) and slop_ok


def _find_contact_sheet(root_dir: str, case_id: str, score: dict[str, Any]) -> str | None:
    candidates = [
        os.path.join(root_dir, case_id, "contact_sheet.jpg"),
        os.path.join(root_dir, case_id, "qa", "contact_sheet.jpg"),
    ]
    qa_dir = score.get("qa_dir")
    if isinstance(qa_dir, str) and qa_dir:
        candidates.append(os.path.join(qa_dir, "contact_sheet.jpg"))
    for cand in candidates:
        if os.path.isfile(cand):
            return os.path.abspath(cand)
    return None


def _build_blind_sheet(
    left_path: str,
    right_path: str,
    out_path: str,
    *,
    case_id: str,
) -> str:
    """Render side-by-side CANDIDATE X vs CANDIDATE Y blind comparison sheet."""
    cell_w, cell_h = 720, 540
    pad = 20
    header_h = 36
    im_x = Image.open(left_path).convert("RGB")
    im_y = Image.open(right_path).convert("RGB")
    im_x.thumbnail((cell_w, cell_h), Image.Resampling.LANCZOS)
    im_y.thumbnail((cell_w, cell_h), Image.Resampling.LANCZOS)

    canvas_w = cell_w * 2 + pad * 3
    canvas_h = max(im_x.height, im_y.height) + header_h + pad * 2
    sheet = Image.new("RGB", (canvas_w, canvas_h), (14, 18, 28))
    draw = ImageDraw.Draw(sheet)

    draw.text((pad, 10), f"CANDIDATE X  ·  {case_id}", fill=(236, 242, 252))
    draw.text((pad * 2 + cell_w, 10), f"CANDIDATE Y  ·  {case_id}", fill=(236, 242, 252))

    sheet.paste(im_x, (pad + (cell_w - im_x.width) // 2, header_h + pad))
    sheet.paste(im_y, (pad * 2 + cell_w + (cell_w - im_y.width) // 2, header_h + pad))

    abs_out = os.path.abspath(out_path)
    parent = os.path.dirname(abs_out)
    if parent:
        os.makedirs(parent, exist_ok=True)
    sheet.save(abs_out, format="JPEG", quality=90)
    return abs_out


def _load_or_score_case(
    side_dir: str,
    case: dict[str, Any],
    *,
    no_browser: bool,
    evals_path: str | None,
) -> dict[str, Any] | None:
    case_id = str(case["id"])
    case_dir = os.path.join(side_dir, case_id)
    score_json = os.path.join(case_dir, "score.json")
    flat_json = os.path.join(side_dir, f"{case_id}.json")

    if os.path.isfile(score_json):
        with open(score_json, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        data.setdefault("case_id", case_id)
        data.setdefault("split", case.get("split", "OOD"))
        data.setdefault("mode", case.get("mode", "A"))
        return data

    if os.path.isdir(case_dir):
        qa_dir = os.path.join(case_dir, "qa") if not no_browser else None
        return score_case(
            case,
            case_dir,
            out_qa=qa_dir,
            no_browser=no_browser,
            evals_path=evals_path,
        )

    if os.path.isfile(flat_json):
        with open(flat_json, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        data.setdefault("case_id", case_id)
        data.setdefault("split", case.get("split", "OOD"))
        data.setdefault("mode", case.get("mode", "A"))
        return data

    return None


def evaluate_ab(
    specific_dir: str,
    generalized_dir: str,
    *,
    blind_out: str | None = None,
    seed: int = 42,
    no_browser: bool = False,
    evals_path: str | None = None,
) -> dict[str, Any]:
    """Compare specific vs generalized runs across matched ID/OOD matrix cases."""
    abs_spec = os.path.abspath(specific_dir)
    abs_gen = os.path.abspath(generalized_dir)
    if not os.path.isdir(abs_spec):
        raise StudioError("not_found", f"--specific directory not found: {abs_spec}")
    if not os.path.isdir(abs_gen):
        raise StudioError("not_found", f"--generalized directory not found: {abs_gen}")

    matrix = load_matrix(evals_path)
    rng = random.Random(seed)

    matched_cases: list[dict[str, Any]] = []
    ood_bleed_spec = 0
    ood_bleed_gen = 0
    mech_pass_cnt_spec = 0
    mech_pass_cnt_gen = 0
    id_regression = False
    id_regression_reasons: list[str] = []

    spec_turns_sum = 0
    gen_turns_sum = 0
    spec_tokens_sum = 0
    gen_tokens_sum = 0

    answer_key: dict[str, dict[str, str]] = {}
    blind_sheets: list[str] = []

    for case in matrix:
        cid = str(case["id"])
        s_score = _load_or_score_case(abs_spec, case, no_browser=no_browser, evals_path=evals_path)
        g_score = _load_or_score_case(abs_gen, case, no_browser=no_browser, evals_path=evals_path)
        if s_score is None or g_score is None:
            continue

        split = str(case.get("split", s_score.get("split", "OOD"))).upper()
        s_bleed = int(s_score.get("bleed_count", len(s_score.get("bleed_hits") or [])))
        g_bleed = int(g_score.get("bleed_count", len(g_score.get("bleed_hits") or [])))
        s_mech = _is_mechanical_pass(s_score)
        g_mech = _is_mechanical_pass(g_score)

        if split == "OOD":
            ood_bleed_spec += s_bleed
            ood_bleed_gen += g_bleed

        if s_mech:
            mech_pass_cnt_spec += 1
        if g_mech:
            mech_pass_cnt_gen += 1

        if split == "ID":
            if s_mech and not g_mech:
                id_regression = True
                id_regression_reasons.append(f"{cid}: mechanical regression (specific passed, generalized failed)")
            if g_bleed > s_bleed:
                id_regression = True
                id_regression_reasons.append(f"{cid}: ID bleed increased ({s_bleed} -> {g_bleed})")
            s_calm = s_score.get("calm_ground_ratio")
            g_calm = g_score.get("calm_ground_ratio")
            if isinstance(s_calm, (int, float)) and isinstance(g_calm, (int, float)) and g_calm < 0.55 and (s_calm - g_calm) > 0.08:
                id_regression = True
                id_regression_reasons.append(f"{cid}: calm_ground_ratio dropped below 0.55 floor ({s_calm} -> {g_calm})")
            s_slop = len(s_score.get("slop_flags") or [])
            g_slop = len(g_score.get("slop_flags") or [])
            if g_slop > s_slop:
                id_regression = True
                id_regression_reasons.append(f"{cid}: slop_flags increased ({s_slop} -> {g_slop})")

        s_turns = s_score.get("turns")
        g_turns = g_score.get("turns")
        if isinstance(s_turns, (int, float)) and isinstance(g_turns, (int, float)) and s_turns > 0 and g_turns > 0:
            spec_turns_sum += int(s_turns)
            gen_turns_sum += int(g_turns)

        s_tokens = s_score.get("tokens")
        g_tokens = g_score.get("tokens")
        if isinstance(s_tokens, (int, float)) and isinstance(g_tokens, (int, float)) and s_tokens > 0 and g_tokens > 0:
            spec_tokens_sum += int(s_tokens)
            gen_tokens_sum += int(g_tokens)

        blind_sheet_path: str | None = None
        if blind_out is not None:
            cs_spec = _find_contact_sheet(abs_spec, cid, s_score)
            cs_gen = _find_contact_sheet(abs_gen, cid, g_score)
            if cs_spec and cs_gen:
                order = [("specific", cs_spec), ("generalized", cs_gen)]
                rng.shuffle(order)
                (x_role, x_img), (y_role, y_img) = order[0], order[1]
                sheet_out = os.path.join(os.path.abspath(blind_out), f"{cid}_blind_ab.jpg")
                blind_sheet_path = _build_blind_sheet(x_img, y_img, sheet_out, case_id=cid)
                blind_sheets.append(blind_sheet_path)
                answer_key[cid] = {
                    "X": x_role,
                    "Y": y_role,
                    "CANDIDATE X": x_role,
                    "CANDIDATE Y": y_role,
                    "blind_sheet": blind_sheet_path,
                }

        matched_cases.append(
            {
                "case_id": cid,
                "split": split,
                "specific": {
                    "bleed_count": s_bleed,
                    "mechanical_pass": s_mech,
                    "ok": bool(s_score.get("ok", s_mech and s_bleed == 0)),
                    "calm_ground_ratio": s_score.get("calm_ground_ratio"),
                    "turns": s_turns,
                    "tokens": s_tokens,
                },
                "generalized": {
                    "bleed_count": g_bleed,
                    "mechanical_pass": g_mech,
                    "ok": bool(g_score.get("ok", g_mech and g_bleed == 0)),
                    "calm_ground_ratio": g_score.get("calm_ground_ratio"),
                    "turns": g_turns,
                    "tokens": g_tokens,
                },
                "blind_sheet": blind_sheet_path,
            }
        )

    total_cases = len(matched_cases)
    if total_cases == 0:
        raise StudioError(
            "not_found",
            f"No matching matrix cases found between {abs_spec} and {abs_gen}.",
            hint="Place <case_id>/score.json or <case_id>/ essay directories under both roots.",
        )

    if blind_out is not None:
        abs_blind = os.path.abspath(blind_out)
        os.makedirs(abs_blind, exist_ok=True)
        key_path = os.path.join(abs_blind, "answer_key.json")
        with open(key_path, "w", encoding="utf-8") as fh:
            json.dump({"seed": seed, "cases": answer_key}, fh, indent=2)
    else:
        key_path = None

    mech_rate_spec = round(mech_pass_cnt_spec / total_cases, 4)
    mech_rate_gen = round(mech_pass_cnt_gen / total_cases, 4)
    bleed_reduction = ood_bleed_spec - ood_bleed_gen
    turn_ratio = round(gen_turns_sum / spec_turns_sum, 3) if spec_turns_sum > 0 else None
    token_ratio = round(gen_tokens_sum / spec_tokens_sum, 3) if spec_tokens_sum > 0 else None

    if (
        id_regression
        or mech_rate_gen < mech_rate_spec
        or ood_bleed_gen > ood_bleed_spec
        or (turn_ratio is not None and turn_ratio > 1.35)
        or (token_ratio is not None and token_ratio > 1.35)
    ):
        recommendation = "REVERT"
    elif blind_sheets:
        recommendation = "NEEDS_BLIND_REVIEW"
    elif bleed_reduction > 0 or mech_rate_gen > mech_rate_spec:
        recommendation = "KEEP"
    else:
        recommendation = "NEEDS_BLIND_REVIEW"

    def _collect_hero_stills(root_dir: str, case_ids: list[str]) -> list[str]:
        stills: list[str] = []
        for cid_item in case_ids:
            for rel in (
                os.path.join(cid_item, "qa", "desktop_000.jpg"),
                os.path.join(cid_item, "qa", "desktop_000.png"),
                os.path.join(cid_item, "qa", "contact_sheet.jpg"),
                os.path.join(cid_item, "contact_sheet.jpg"),
            ):
                cand = os.path.join(root_dir, rel)
                if os.path.isfile(cand):
                    stills.append(cand)
                    break
        return stills

    def _run_diversity(stills: list[str]) -> dict[str, Any] | None:
        if len(stills) < 2:
            return None
        dstack_cli = os.path.abspath(os.path.join(_SKILL_ROOT, "..", "dstack", "scripts", "dstack_cli.py"))
        if not os.path.isfile(dstack_cli):
            return None
        proc = subprocess.run(
            [sys.executable, "-B", dstack_cli, "diversity-check", *stills],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if proc.returncode not in (0, 1) or not proc.stdout.strip():
            return None
        try:
            data = json.loads(proc.stdout)
        except json.JSONDecodeError:
            return None
        return {
            "ok": bool(data.get("ok")),
            "collapse_warning": bool(data.get("collapse_warning")),
            "image_count": data.get("image_count"),
            "mean_pairwise_de": data.get("mean_pairwise_de"),
            "min_pairwise_de": data.get("min_pairwise_de"),
            "luma_std_across_portfolio": data.get("luma_std_across_portfolio"),
            "polarity_balance": data.get("polarity_balance"),
            "reasons": data.get("reasons", []),
        }

    matched_ids = [c["case_id"] for c in matched_cases]
    div_spec = _run_diversity(_collect_hero_stills(abs_spec, matched_ids))
    div_gen = _run_diversity(_collect_hero_stills(abs_gen, matched_ids))
    div_delta_de = (
        round(div_gen["mean_pairwise_de"] - div_spec["mean_pairwise_de"], 2)
        if (
            div_spec is not None
            and div_gen is not None
            and isinstance(div_spec.get("mean_pairwise_de"), (int, float))
            and isinstance(div_gen.get("mean_pairwise_de"), (int, float))
        )
        else None
    )

    return {
        "ok": recommendation != "REVERT",
        "recommendation": recommendation,
        "matched_cases": total_cases,
        "ood_bleed_specific": ood_bleed_spec,
        "ood_bleed_generalized": ood_bleed_gen,
        "bleed_reduction": bleed_reduction,
        "mechanical_pass_specific": mech_rate_spec,
        "mechanical_pass_generalized": mech_rate_gen,
        "mechanical_pass_count_specific": mech_pass_cnt_spec,
        "mechanical_pass_count_generalized": mech_pass_cnt_gen,
        "id_quality_regression": id_regression,
        "id_regression_reasons": id_regression_reasons,
        "turn_ratio": turn_ratio,
        "token_ratio": token_ratio,
        "portfolio_diversity_specific": div_spec,
        "portfolio_diversity_generalized": div_gen,
        "portfolio_diversity_delta_de": div_delta_de,
        "blind_sheets_generated": len(blind_sheets),
        "blind_answer_key": key_path,
        "cases": matched_cases,
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="eval_generalization.py",
        description="Visual Essay Studio — Fast Generalization A/B Eval Harness (6-prompt ID/OOD Transfer Matrix).",
    )
    parser.add_argument(
        "--evals",
        default=None,
        help="Optional override path to evals.json (defaults to evals/evals.json)",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list-matrix", help="Print the 6-prompt ID/OOD generalization_ab_matrix as JSON")

    p_score = sub.add_parser("score-run", help="Score one essay directory or HTML file against a matrix case")
    p_score.add_argument("--case-id", required=True, help="Matrix case ID (e.g. OOD_01_hydrothermal_vent)")
    p_score.add_argument("--target", required=True, help="Target essay directory or HTML file")
    p_score.add_argument("--out-qa", default=None, help="Optional QA output directory for Playwright artifacts")
    p_score.add_argument("--tokens", type=int, default=None, help="Total token count for this run")
    p_score.add_argument("--turns", type=int, default=None, help="Total turn count for this run")
    p_score.add_argument("--no-browser", action="store_true", help="Skip Playwright capture_and_audit and seek_gate")

    p_cmp = sub.add_parser("compare", help="Compare specific vs generalized runs and emit KEEP/REVERT/NEEDS_BLIND_REVIEW")
    p_cmp.add_argument("--specific", required=True, help="Directory of baseline specific-prompt runs")
    p_cmp.add_argument("--generalized", required=True, help="Directory of candidate generalized-prompt runs")
    p_cmp.add_argument("--blind-out", default=None, help="Output directory for shuffled CANDIDATE X vs Y sheets + answer_key.json")
    p_cmp.add_argument("--seed", type=int, default=42, help="Deterministic shuffle seed for blind A/B sheets (default: 42)")
    p_cmp.add_argument("--no-browser", action="store_true", help="Skip Playwright when live-scoring directories lacking score.json")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        if args.cmd == "list-matrix":
            matrix = load_matrix(args.evals)
            payload = {
                "ok": True,
                "count": len(matrix),
                "id_count": sum(1 for c in matrix if c.get("split") == "ID"),
                "ood_count": sum(1 for c in matrix if c.get("split") == "OOD"),
                "generalization_ab_matrix": matrix,
            }
            print(json.dumps(payload, indent=2))
            return 0

        if args.cmd == "score-run":
            res = score_case(
                args.case_id,
                args.target,
                out_qa=args.out_qa,
                tokens=args.tokens,
                turns=args.turns,
                no_browser=args.no_browser,
                evals_path=args.evals,
            )
            print(json.dumps(res, indent=2))
            return 0 if res.get("ok") else 1

        if args.cmd == "compare":
            verdict = evaluate_ab(
                args.specific,
                args.generalized,
                blind_out=args.blind_out,
                seed=args.seed,
                no_browser=args.no_browser,
                evals_path=args.evals,
            )
            print(json.dumps(verdict, indent=2))
            return 0 if verdict.get("recommendation") != "REVERT" else 1
    except StudioError as exc:
        print(json.dumps(exc.to_dict(), indent=2))
        return 2
    return 2


if __name__ == "__main__":
    sys.exit(main())
