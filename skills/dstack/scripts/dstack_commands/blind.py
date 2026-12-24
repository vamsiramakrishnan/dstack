"""Blind review: blind-pack, blind-lint and grade-ab."""

from __future__ import annotations

import json
import math
import random
import re
import secrets
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from .common import _load_font, _parse_csv_list, _to_rgb

# Adapted from pstack/playbooks/eval.md: blinding non-negotiables for candidate & judge packets.
BLIND_CANDIDATE_LEAK_TERMS: tuple[str, ...] = (
    "ablation",
    "arena",
    "benchmark",
    "candidate",
    "compare",
    "control arm",
    "eval",
    "evaluation",
    "experiment",
    "judge",
    "rubric",
    "score",
    "test",
    "treatment arm",
)


BLIND_CHAIN_CUES: tuple[str, ...] = (
    "list which skills",
    "name the rules you followed",
    "principles you applied",
    "principles you followed",
    "rules you applied",
    "what skills did you",
    "which principles did you",
    "which skills did you",
)


BLIND_JUDGE_MODEL_TERMS: tuple[str, ...] = (
    "anthropic",
    "chatgpt",
    "claude",
    "deepseek",
    "fable",
    "gemini",
    "gpt-4",
    "gpt-5",
    "gpt4",
    "gpt5",
    "haiku",
    "llama",
    "mistral",
    "openai",
    "opus",
    "sonnet",
)


BLIND_JUDGE_VARIANT_TERMS: tuple[str, ...] = (
    "arm_a",
    "arm_b",
    "baseline",
    "candidate_a",
    "candidate_b",
    "control",
    "cross-hybrid",
    "generalized",
    "proven",
    "specific",
    "treatment",
    "variant",
    "wildcard",
)


# Words that tell a fresh reviewer the work has a past: how often it was looked at, what was
# changed, who made it, or where an earlier reader was told to look.
BLIND_REVIEWER_HISTORY_TERMS: tuple[str, ...] = (
    "round",
    "iteration",
    "previous",
    "earlier",
    "prior",
    "revised",
    "revision",
    "fixed",
    "improved",
    "reopened",
    "settled",
    "contested",
    "attempt",
    "retry",
    "author",
    "designer",
    "baseline",
    "ledger",
    "loop",
    "focal",
)


BLIND_LINT_MODES: tuple[str, ...] = ("candidate", "judge", "reviewer")


TEXT_SCAN_EXTENSIONS: frozenset[str] = frozenset(
    {".txt", ".md", ".html", ".htm", ".json", ".yaml", ".yml", ".css", ".js", ".py", ".tsv", ".csv"}
)


_DATA_URI_RE = re.compile(r"data:image/[a-zA-Z0-9.+-]+;base64,[A-Za-z0-9+/=]+")


BLIND_SLOTS: tuple[str, ...] = ("X", "Y", "Z", "W", "V", "U")
CANDIDATE_CODES: tuple[str, ...] = ("A", "B", "C", "D", "E", "F")
IMAGE_EXTENSIONS: frozenset[str] = frozenset({".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"})


def fresh_seed(seed: int | None) -> int:
    """The caller's seed, or a new random one, so that nobody can guess which column is which."""
    return secrets.randbits(32) if seed is None else seed


def version_names(
    paths: Sequence[str | Path], given: Sequence[str] | None = None, option: str = "--labels"
) -> list[str]:
    """A different name for each version: the given one, or its file name, with the folder where two files share one."""
    if given is not None and len(given) != len(paths):
        raise ValueError(f"{option} has {len(given)} names for {len(paths)} versions.")
    files = [Path(p).resolve() for p in paths]
    choices = (
        [[str(name).strip() for name in given]]
        if given is not None
        else [[f.stem for f in files], [f"{f.parent.name}/{f.stem}" for f in files], [str(p) for p in paths]]
    )
    for names in choices:
        if len(set(names)) == len(names):
            return names
    twice = next(name for name in names if names.count(name) > 1)
    raise ValueError(f"Two versions are both called '{twice}'. Give each one its own name with {option}.")


def _belongs_to(path: Path, sheet: Path) -> bool:
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("sheet") == str(sheet)
    except (ValueError, AttributeError):
        return False


def write_answer_key(key_data: dict[str, Any], sheet: str | Path, key_out: str | Path | None = None) -> Path:
    """Write the private answer key to ``key_out``, or beside ``sheet``, and return its path.

    Beside the sheet it is ``answer_key.json``. A file that is not this sheet's own key is left alone, and the next name
    is taken, so that one review never erases the key of another.
    """
    sheet = Path(sheet).resolve()
    path = Path(key_out) if key_out is not None else sheet.parent / "answer_key.json"
    number = 1
    while key_out is None and path.exists() and not _belongs_to(path, sheet):
        path = sheet.parent / f"{sheet.stem}_answer_key{'' if number == 1 else f'_{number}'}.json"
        number += 1
    if path.resolve() == sheet:
        raise ValueError("Write the private answer key and the review sheet to different paths.")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({**key_data, "sheet": str(sheet)}, indent=2) + "\n", encoding="utf-8")
    return path


def _build_blind_answer_key(shuffled: list[tuple[int, str, str]], seed: int) -> dict[str, Any]:
    """Construct answer_key.json preserving v1.0.0 X/Y + mapping and v2.0.0 candidates."""
    n = len(shuffled)
    mapping: dict[str, dict[str, Any]] = {}
    candidates_map: dict[str, dict[str, Any]] = {}
    key_data: dict[str, Any] = {"seed": seed}

    for slot_idx, (orig_idx, cand_code, label) in enumerate(shuffled):
        slot = BLIND_SLOTS[slot_idx]
        key_data[slot] = label
        mapping[slot] = {"candidate": cand_code, "label": label}
        candidates_map[slot] = {
            "candidate": cand_code,
            "label": label,
            "index": orig_idx,
        }

    if n == 2:
        key_data["label_a"], key_data["label_b"] = (label for _, _, label in sorted(shuffled))
    else:
        key_data["count"] = n

    key_data["mapping"] = mapping
    key_data["candidates"] = candidates_map
    return key_data


def blind_pack(
    img_a: str | Path | Sequence[str | Path] | None = None,
    img_b: str | Path | None = None,
    out_dir: str | Path | None = None,
    seed: int | None = None,
    label_a: str | None = None,
    label_b: str | None = None,
    *,
    images: Sequence[str | Path] | None = None,
    labels: Sequence[str] | None = None,
    key_out: str | Path | None = None,
) -> dict[str, Any]:
    """Shuffle 2 to 6 candidate images onto a CANDIDATE X..U sheet. The answer key records the order and seed."""
    if images is not None:
        img_list = [Path(p) for p in images]
        target_out = out_dir
    elif isinstance(img_a, (list, tuple)):
        img_list = [Path(p) for p in img_a]
        target_out = out_dir if out_dir is not None else img_b
    else:
        if img_a is None or img_b is None or out_dir is None:
            raise ValueError("Provide either (img_a, img_b, out_dir) or images=[...] + out_dir")
        img_list = [Path(img_a), Path(img_b)]
        target_out = out_dir

    if target_out is None:
        raise ValueError("out_dir must be specified")
    n = len(img_list)
    if n < 2 or n > len(BLIND_SLOTS):
        raise ValueError(f"blind-pack supports 2 to {len(BLIND_SLOTS)} images, got {n}")

    if labels is None and (label_a or label_b):
        labels = [label or path.stem for label, path in zip((label_a, label_b), img_list)]
    label_list = version_names(img_list, labels)

    loaded: list[tuple[int, str, str, Image.Image]] = []
    for idx, p in enumerate(img_list):
        if not p.is_file():
            raise FileNotFoundError(f"Candidate image {idx + 1} not found: {p}")
        with Image.open(p) as im:
            loaded.append((idx, CANDIDATE_CODES[idx], label_list[idx], _to_rgb(im)))

    out_path = Path(target_out)
    out_path.mkdir(parents=True, exist_ok=True)

    seed = fresh_seed(seed)
    rng = random.Random(seed)
    rng.shuffle(loaded)

    # Normalize heights proportionally so all plates read at visual parity.
    max_h = max(item[3].height for item in loaded)
    target_h = max_h if n == 2 else min(max_h, 960)
    resized_imgs: list[Image.Image] = []
    for _, _, _, im in loaded:
        if im.height != target_h:
            new_w = max(1, round(im.width * (target_h / im.height)))
            resized_imgs.append(im.resize((new_w, target_h), Image.Resampling.LANCZOS))
        else:
            resized_imgs.append(im)

    pad = 24
    gap = 24
    header_h = 48
    font = _load_font(22)

    if n == 2:
        # Preserve exact v1.0.0 2-up layout geometry
        left_img, right_img = resized_imgs[0], resized_imgs[1]
        total_w = pad + left_img.width + gap + right_img.width + pad
        total_h = pad + header_h + target_h + pad
        canvas = Image.new("RGB", (total_w, total_h), (242, 241, 236))
        draw = ImageDraw.Draw(canvas)

        left_x = pad
        right_x = pad + left_img.width + gap
        img_y = pad + header_h

        for label_text, x_pos, width in (
            ("CANDIDATE X", left_x, left_img.width),
            ("CANDIDATE Y", right_x, right_img.width),
        ):
            bbox = draw.textbbox((0, 0), label_text, font=font)
            tw = bbox[2] - bbox[0]
            th = bbox[3] - bbox[1]
            tx = x_pos + max(0, (width - tw) // 2)
            ty = pad + max(0, (header_h - th) // 2) - 2
            draw.text((tx, ty), label_text, fill=(26, 25, 23), font=font)

        divider_x = pad + left_img.width + gap // 2
        draw.line([(divider_x, pad), (divider_x, total_h - pad)], fill=(208, 206, 199), width=2)
        canvas.paste(left_img, (left_x, img_y))
        canvas.paste(right_img, (right_x, img_y))
    else:
        cols = 3 if n in (3, 5, 6) else 2
        rows = math.ceil(n / cols)
        cell_w = max(im.width for im in resized_imgs)
        cell_h = header_h + target_h
        total_w = pad * 2 + cols * cell_w + (cols - 1) * gap
        total_h = pad * 2 + rows * cell_h + (rows - 1) * gap

        canvas = Image.new("RGB", (total_w, total_h), (242, 241, 236))
        draw = ImageDraw.Draw(canvas)

        for idx, im in enumerate(resized_imgs):
            r_idx = idx // cols
            c_idx = idx % cols
            cell_x = pad + c_idx * (cell_w + gap)
            cell_y = pad + r_idx * (cell_h + gap)
            label_text = f"CANDIDATE {BLIND_SLOTS[idx]}"

            bbox = draw.textbbox((0, 0), label_text, font=font)
            tw = bbox[2] - bbox[0]
            th = bbox[3] - bbox[1]
            tx = cell_x + max(0, (cell_w - tw) // 2)
            ty = cell_y + max(0, (header_h - th) // 2) - 2
            draw.text((tx, ty), label_text, fill=(26, 25, 23), font=font)

            px = cell_x + max(0, (cell_w - im.width) // 2)
            py = cell_y + header_h
            canvas.paste(im, (px, py))

        # Crisp column & row dividers
        for c_idx in range(1, cols):
            dx = pad + c_idx * cell_w + (c_idx - 1) * gap + gap // 2
            draw.line([(dx, pad), (dx, total_h - pad)], fill=(208, 206, 199), width=2)
        for r_idx in range(1, rows):
            dy = pad + r_idx * cell_h + (r_idx - 1) * gap + gap // 2
            draw.line([(pad, dy), (total_w - pad, dy)], fill=(208, 206, 199), width=2)

    sheet_path = out_path / "blind_sheet.jpg"
    canvas.save(sheet_path, format="JPEG", quality=92, subsampling=0)

    key_data = _build_blind_answer_key(
        [(orig_idx, code, lbl) for orig_idx, code, lbl, _ in loaded],
        seed=seed,
    )
    key_path = write_answer_key(key_data, sheet_path, key_out)

    return {
        "ok": True,
        "blind_sheet": str(sheet_path),
        "answer_key": str(key_path),
        "count": n,
        "width": total_w,
        "height": total_h,
    }


def _resolve_key_mapping(
    key: dict[str, Any],
    default_label_a: str = "specific",
    default_label_b: str = "generalized",
) -> dict[str, str]:
    mapping = key.get("mapping")
    if isinstance(mapping, dict) and "X" in mapping and "Y" in mapping:
        mx = mapping["X"]
        my = mapping["Y"]
        if isinstance(mx, dict) and isinstance(my, dict):
            cx = mx.get("candidate")
            cy = my.get("candidate")
            if cx in ("A", "B") and cy in ("A", "B") and cx != cy:
                return {"X": cx, "Y": cy}
        elif mx in ("A", "B") and my in ("A", "B") and mx != my:
            return {"X": mx, "Y": my}

    label_a = key.get("label_a", default_label_a)
    label_b = key.get("label_b", default_label_b)
    kx = key.get("X", key.get("CANDIDATE X"))
    ky = key.get("Y", key.get("CANDIDATE Y"))
    if kx == label_a and ky == label_b:
        return {"X": "A", "Y": "B"}
    if kx == label_b and ky == label_a:
        return {"X": "B", "Y": "A"}
    if kx == "A" and ky == "B":
        return {"X": "A", "Y": "B"}
    if kx == "B" and ky == "A":
        return {"X": "B", "Y": "A"}
    if kx == "baseline" and ky == "candidate":
        return {"X": "A", "Y": "B"}
    if kx == "candidate" and ky == "baseline":
        return {"X": "B", "Y": "A"}
    raise ValueError("Cannot resolve X/Y candidate mapping from answer key")


def _extract_mechanical_regression(
    metrics_a: dict[str, Any] | None,
    metrics_b: dict[str, Any] | None,
    cases: list[dict[str, Any]],
) -> bool:
    if any(bool(c.get("mechanical_regression") or c.get("regression")) for c in cases):
        return True
    if metrics_b is not None:
        if metrics_b.get("ok") is False:
            return True
        if metrics_b.get("contract_pass") is False:
            return True
        if metrics_b.get("mechanical_pass") is False:
            return True
        if metrics_a is not None:
            if metrics_b.get("errors", 0) > metrics_a.get("errors", 0):
                return True
            if metrics_b.get("pass_rate", 1.0) < metrics_a.get("pass_rate", 1.0):
                return True
    return False


def _extract_ratio(
    metrics_a: dict[str, Any] | None,
    metrics_b: dict[str, Any] | None,
    keys: tuple[str, ...],
) -> float | None:
    if not metrics_a or not metrics_b:
        return None
    val_a = None
    val_b = None
    for k in keys:
        if k in metrics_a and val_a is None:
            val_a = metrics_a[k]
        if k in metrics_b and val_b is None:
            val_b = metrics_b[k]
    if isinstance(val_a, (int, float)) and isinstance(val_b, (int, float)) and val_a > 0:
        return round(float(val_b) / float(val_a), 4)
    return None


# What only the verdict of an experiment has: many cases, or a case with more to it than a choice.
_EXPERIMENT_KEYS = {"cases", "kind", "bleed_a", "bleed_b", "bleed_x", "bleed_y", "prefer_swapped", "swap_prefer"}


def _open_choice(verdict: dict[str, Any], key: dict[str, Any]) -> dict[str, Any]:
    """Name the version that was chosen on one blind sheet of two to six versions."""
    entries = key["mapping"] if isinstance(key.get("mapping"), dict) else key
    versions = {
        slot: str(entries[slot]["label"] if isinstance(entries[slot], dict) else entries[slot])
        for slot in BLIND_SLOTS
        if slot in entries
    }
    if len(versions) < 2:
        raise ValueError("This is not an answer key: it does not say which version X and Y are.")
    choice = next((verdict[name] for name in ("prefer", "prefers", "winner") if verdict.get(name)), None)
    if choice is None:
        raise ValueError('The verdict names no choice. It needs "prefer", with a letter from the sheet or "tie".')
    slot = str(choice).strip().upper()
    if slot != "TIE" and slot not in versions:
        raise ValueError(f"'{choice}' is not on this sheet. The choice is one of {', '.join(versions)} or tie.")
    return {"ok": True, "chosen": "tie" if slot == "TIE" else slot, "name": versions.get(slot), "versions": versions}


def grade_ab(
    verdict: dict[str, Any],
    key: dict[str, Any],
    metrics_a: dict[str, Any] | None = None,
    metrics_b: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Open the key. One choice gets the name of its version, an experiment with cases gets KEEP, REVERT or TUNE."""
    if verdict.get("review_id") not in (None, key.get("review_id")):
        owner = f" ({key['sheet']})" if key.get("sheet") else ""
        raise ValueError(
            f"This key belongs to another sheet{owner}. Use the one written with the sheet of this verdict."
        )
    if not (metrics_a or metrics_b or _EXPERIMENT_KEYS & verdict.keys()):
        return _open_choice(verdict, key)

    default_la = str(key.get("label_a", "specific"))
    default_lb = str(key.get("label_b", "generalized"))

    key_cases_map: dict[str, dict[str, Any]] = {}
    raw_key_cases = key.get("cases")
    if isinstance(raw_key_cases, dict):
        for cid, entry in raw_key_cases.items():
            if isinstance(entry, dict):
                key_cases_map[str(cid)] = entry
    elif isinstance(raw_key_cases, list):
        for entry in raw_key_cases:
            if isinstance(entry, dict) and "id" in entry:
                key_cases_map[str(entry["id"])] = entry

    has_global_slot_map = ("X" in key and "Y" in key) or isinstance(key.get("mapping"), dict)
    global_slot_map = _resolve_key_mapping(key, default_la, default_lb) if has_global_slot_map else None
    if global_slot_map is None and not key_cases_map:
        raise ValueError("Cannot resolve X/Y candidate mapping from answer key")

    raw_cases = verdict.get("cases")
    if raw_cases is None:
        if "prefer" not in verdict and "prefers" not in verdict:
            raise ValueError("Verdict must contain 'cases' or 'prefer'")
        single_case: dict[str, Any] = {
            "id": verdict.get("id", "case_1"),
            "kind": verdict.get("kind", "ID"),
            "prefer": verdict.get("prefer", verdict.get("prefers")),
            "bleed_a": verdict.get("bleed_a", 0),
            "bleed_b": verdict.get("bleed_b", 0),
        }
        if "prefer_swapped" in verdict or "swap_prefer" in verdict:
            single_case["prefer_swapped"] = verdict.get("prefer_swapped", verdict.get("swap_prefer"))
        cases = [single_case]
    elif isinstance(raw_cases, dict):
        if len(raw_cases) == 0:
            raise ValueError("Verdict 'cases' must be non-empty")
        cases = [{"id": cid, **cdata} for cid, cdata in raw_cases.items()]
    else:
        if not isinstance(raw_cases, list) or len(raw_cases) == 0:
            raise ValueError("Verdict 'cases' must be a non-empty list")
        cases = raw_cases

    id_wins_a = id_wins_b = id_ties = 0
    ood_wins_a = ood_wins_b = ood_ties = 0
    ood_bleed_a = 0
    ood_bleed_b = 0
    dual_pass_cases = 0
    order_flips = 0
    unsealed_cases: list[dict[str, Any]] = []

    for idx, case in enumerate(cases):
        case_id = str(case.get("id", f"case_{idx + 1}"))
        case_key = case.get("key")
        key_entry = key_cases_map.get(case_id)

        if isinstance(case_key, dict):
            local_map = _resolve_key_mapping(case_key, default_la, default_lb)
        elif key_entry is not None:
            local_map = _resolve_key_mapping(key_entry, default_la, default_lb)
        elif global_slot_map is not None:
            local_map = global_slot_map
        else:
            raise ValueError(f"Case ID '{case_id}' not found in multi-case answer key")

        raw_pref = case.get("prefer", case.get("prefers"))
        if not isinstance(raw_pref, str):
            raise ValueError(f"Case {idx} missing 'prefer' string")
        pref_norm = raw_pref.strip().upper()
        if pref_norm == "TIE":
            mapped = "tie"
        elif pref_norm in local_map:
            mapped = local_map[pref_norm]
        else:
            raise ValueError(f"Invalid blind preference '{raw_pref}' in case {idx}; expected X, Y, or tie")

        raw_swap = case.get("prefer_swapped", case.get("swap_prefer"))
        order_flipped: bool | None = None
        if raw_swap is not None:
            if not isinstance(raw_swap, str):
                raise ValueError(f"Case {idx} 'prefer_swapped' must be a string")
            dual_pass_cases += 1
            swap_norm = raw_swap.strip().upper()
            swapped_map = {"X": local_map["Y"], "Y": local_map["X"]}
            if swap_norm == "TIE":
                mapped_swap = "tie"
            elif swap_norm in swapped_map:
                mapped_swap = swapped_map[swap_norm]
            else:
                raise ValueError(f"Invalid swapped blind preference '{raw_swap}' in case {idx}; expected X, Y, or tie")
            if mapped != mapped_swap:
                mapped = "tie"
                order_flipped = True
                order_flips += 1
            else:
                order_flipped = False

        raw_kind = case.get("kind")
        if raw_kind is None and key_entry is not None:
            raw_kind = key_entry.get("kind")
        kind = str(raw_kind if raw_kind is not None else "ID").strip().upper()
        if kind not in ("ID", "OOD"):
            raise ValueError(f"Invalid case kind '{kind}'; expected ID or OOD")

        if "bleed_x" in case or "bleed_y" in case:
            bx = int(case.get("bleed_x", 0))
            by = int(case.get("bleed_y", 0))
            ba = bx if local_map["X"] == "A" else by
            bb = bx if local_map["X"] == "B" else by
        else:
            ba = int(case.get("bleed_a", 0))
            bb = int(case.get("bleed_b", 0))

        if kind == "ID":
            if mapped == "A":
                id_wins_a += 1
            elif mapped == "B":
                id_wins_b += 1
            else:
                id_ties += 1
        else:
            if mapped == "A":
                ood_wins_a += 1
            elif mapped == "B":
                ood_wins_b += 1
            else:
                ood_ties += 1
            ood_bleed_a += ba
            ood_bleed_b += bb

        unsealed_entry: dict[str, Any] = {
            "id": case_id,
            "kind": kind,
            "blind_prefer": raw_pref,
            "winner": mapped,
            "bleed_a": ba,
            "bleed_b": bb,
        }
        if raw_swap is not None:
            unsealed_entry["blind_prefer_swapped"] = raw_swap
            unsealed_entry["order_flipped"] = order_flipped
        unsealed_cases.append(unsealed_entry)

    id_cases = id_wins_a + id_wins_b + id_ties
    ood_cases = ood_wins_a + ood_wins_b + ood_ties
    id_win_rate = round(id_wins_b / id_cases, 4) if id_cases > 0 else None
    id_non_loss_rate = round((id_wins_b + id_ties) / id_cases, 4) if id_cases > 0 else None
    ood_win_rate = round(ood_wins_b / ood_cases, 4) if ood_cases > 0 else None
    ood_bleed_delta = ood_bleed_b - ood_bleed_a
    order_flip_rate = round(order_flips / dual_pass_cases, 4) if dual_pass_cases > 0 else None
    position_bias_warning = bool(dual_pass_cases >= 2 and order_flip_rate is not None and order_flip_rate > 0.34)

    mech_reg = _extract_mechanical_regression(metrics_a, metrics_b, cases)
    turn_ratio = _extract_ratio(metrics_a, metrics_b, ("turns", "mean_turns"))
    token_ratio = _extract_ratio(metrics_a, metrics_b, ("tokens", "mean_tokens"))

    total_wins_a = id_wins_a + ood_wins_a
    total_wins_b = id_wins_b + ood_wins_b

    if mech_reg or ood_bleed_delta > 0:
        decision = "REVERT"
    elif id_cases > 0 and id_wins_a > id_wins_b:
        decision = "REVERT"
    elif id_cases == 0 and ood_cases > 0 and ood_wins_a > ood_wins_b:
        decision = "REVERT"
    elif ood_cases > 0 and ood_wins_a > ood_wins_b:
        decision = "TUNE"
    elif (turn_ratio is not None and turn_ratio > 1.25) or (token_ratio is not None and token_ratio > 1.25):
        decision = "TUNE"
    elif (id_cases > 0 and id_wins_b > id_wins_a) or (id_cases == 0 and ood_cases > 0 and ood_wins_b > ood_wins_a):
        decision = "KEEP"
    elif id_cases > 0 and id_wins_b == id_wins_a and ood_cases > 0 and ood_wins_b > ood_wins_a:
        decision = "KEEP"
    else:
        decision = "TUNE"

    overall_winner = "B" if total_wins_b > total_wins_a else ("A" if total_wins_a > total_wins_b else "tie")
    ok = decision == "KEEP"

    return {
        "ok": ok,
        "decision": decision,
        "summary": {
            "total_cases": len(cases),
            "id_cases": id_cases,
            "ood_cases": ood_cases,
            "id_wins_a": id_wins_a,
            "id_wins_b": id_wins_b,
            "id_ties": id_ties,
            "id_blind_win_rate": id_win_rate,
            "id_non_loss_rate": id_non_loss_rate,
            "ood_wins_a": ood_wins_a,
            "ood_wins_b": ood_wins_b,
            "ood_ties": ood_ties,
            "ood_blind_win_rate": ood_win_rate,
            "ood_bleed_a": ood_bleed_a,
            "ood_bleed_b": ood_bleed_b,
            "ood_bleed_delta": ood_bleed_delta,
            "dual_pass_cases": dual_pass_cases,
            "order_flips": order_flips,
            "order_flip_rate": order_flip_rate,
            "position_bias_warning": position_bias_warning,
            "mechanical_regression": mech_reg,
            "turn_ratio": turn_ratio,
            "token_ratio": token_ratio,
            "overall_winner": overall_winner,
            "cases": unsealed_cases,
        },
    }


def _compile_term_regex(terms: Sequence[str]) -> re.Pattern[str] | None:
    cleaned = [t.strip() for t in terms if t and t.strip()]
    if not cleaned:
        return None
    parts = []
    for t in cleaned:
        esc = re.escape(t)
        if re.match(r"^[A-Za-z0-9]", t):
            esc = r"(?<![A-Za-z0-9])" + esc
        if re.search(r"[A-Za-z0-9]$", t):
            esc = esc + r"(?![A-Za-z0-9])"
        parts.append(esc)
    return re.compile("(" + "|".join(parts) + ")", re.IGNORECASE)


def _scan_text_for_leaks(
    source_name: str,
    raw_text: str,
    mode: str,
    patterns: list[tuple[str, re.Pattern[str]]],
) -> list[dict[str, Any]]:
    sanitized = _DATA_URI_RE.sub("data:image/stripped", raw_text)
    leaks: list[dict[str, Any]] = []
    for line_no, line in enumerate(sanitized.splitlines(), start=1):
        for kind, pat in patterns:
            hits = pat.findall(line)
            if hits:
                seen: list[str] = []
                for h in hits:
                    tok = h if isinstance(h, str) else h[0]
                    low = tok.lower()
                    if low not in seen:
                        seen.append(low)
                leaks.append(
                    {
                        "source": source_name,
                        "line": line_no,
                        "kind": kind,
                        "matches": seen,
                        "snippet": line.strip()[:140],
                    }
                )
    return leaks


def blind_lint(
    target_path: str | Path | None = None,
    *,
    text: str | None = None,
    mode: str = "candidate",
    forbidden_terms: Sequence[str] | str | None = None,
) -> dict[str, Any]:
    """Scan prompts, files, or directories for blinding leaks and contamination cues.

    Modes: ``candidate`` (words about being tested, and requests to list the rules followed),
    ``judge`` (model names and variant labels) and ``reviewer`` (model names, and words that
    tell a fresh reviewer the work has a history). ``forbidden_terms`` adds terms in any mode.
    """
    if mode not in BLIND_LINT_MODES:
        raise ValueError(f"Invalid mode '{mode}'; expected 'candidate', 'judge' or 'reviewer'")
    if target_path is not None and text is not None:
        raise ValueError("Provide either <path> or --text, not both.")
    if target_path is None and text is None:
        raise ValueError("Must provide either <path> or --text.")

    patterns: list[tuple[str, re.Pattern[str]]] = []
    if mode == "candidate":
        p_meta = _compile_term_regex(BLIND_CANDIDATE_LEAK_TERMS)
        p_chain = _compile_term_regex(BLIND_CHAIN_CUES)
        if p_meta is not None:
            patterns.append(("meta_eval_term", p_meta))
        if p_chain is not None:
            patterns.append(("chain_eliciting_cue", p_chain))
    elif mode == "judge":
        p_model = _compile_term_regex(BLIND_JUDGE_MODEL_TERMS)
        p_var = _compile_term_regex(BLIND_JUDGE_VARIANT_TERMS)
        if p_model is not None:
            patterns.append(("model_name_leak", p_model))
        if p_var is not None:
            patterns.append(("variant_label_leak", p_var))
    else:
        p_model = _compile_term_regex(BLIND_JUDGE_MODEL_TERMS)
        p_history = _compile_term_regex(BLIND_REVIEWER_HISTORY_TERMS)
        if p_model is not None:
            patterns.append(("model_name_leak", p_model))
        if p_history is not None:
            patterns.append(("history_leak", p_history))

    extra_terms = _parse_csv_list(forbidden_terms)
    p_custom = _compile_term_regex(extra_terms)
    if p_custom is not None:
        patterns.append(("forbidden_term", p_custom))

    leaks: list[dict[str, Any]] = []
    scanned_files = 0

    if text is not None:
        scanned_files = 1
        leaks.extend(_scan_text_for_leaks("<inline>", text, mode, patterns))
    else:
        assert target_path is not None
        root = Path(target_path)
        if not root.exists():
            raise FileNotFoundError(f"Target path not found: {root}")
        if root.is_file():
            scanned_files = 1
            for kind, pat in patterns:
                hits = pat.findall(root.name)
                if hits:
                    leaks.append(
                        {
                            "source": str(root),
                            "line": 0,
                            "kind": f"filename:{kind}",
                            "matches": sorted({(h if isinstance(h, str) else h[0]).lower() for h in hits}),
                            "snippet": root.name,
                        }
                    )
            if root.suffix.lower() in TEXT_SCAN_EXTENSIONS or root.suffix == "":
                content = root.read_text(encoding="utf-8", errors="replace")
                leaks.extend(_scan_text_for_leaks(str(root), content, mode, patterns))
        elif root.is_dir():
            for child in sorted(root.rglob("*")):
                rel = str(child.relative_to(root))
                for kind, pat in patterns:
                    hits = pat.findall(rel)
                    if hits:
                        leaks.append(
                            {
                                "source": rel,
                                "line": 0,
                                "kind": f"path:{kind}",
                                "matches": sorted({(h if isinstance(h, str) else h[0]).lower() for h in hits}),
                                "snippet": rel,
                            }
                        )
                if child.is_file() and (child.suffix.lower() in TEXT_SCAN_EXTENSIONS or child.suffix == ""):
                    scanned_files += 1
                    content = child.read_text(encoding="utf-8", errors="replace")
                    leaks.extend(_scan_text_for_leaks(rel, content, mode, patterns))
        else:
            raise ValueError(f"Unsupported target path: {root}")

    return {
        "ok": len(leaks) == 0,
        "mode": mode,
        "scanned_files": scanned_files,
        "leak_count": len(leaks),
        "leaks": leaks,
    }
