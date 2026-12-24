"""Before/after and portfolio comparisons: pixel-diff and diversity-check."""

from __future__ import annotations

import math
import statistics
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageDraw

from .audit import pixel_audit
from .blind import IMAGE_EXTENSIONS
from .common import _delta_e76, _rgb_to_lab, _to_rgb


def _collect_image_paths(inputs: Sequence[str | Path]) -> list[Path]:
    collected: list[Path] = []
    for raw in inputs:
        p = Path(raw)
        if not p.exists():
            raise FileNotFoundError(f"Path not found: {p}")
        if p.is_dir():
            dir_imgs = sorted(
                child for child in p.iterdir() if child.is_file() and child.suffix.lower() in IMAGE_EXTENSIONS
            )
            collected.extend(dir_imgs)
        elif p.is_file():
            collected.append(p)
        else:
            raise ValueError(f"Unsupported path: {p}")
    return collected


def _palette_chord_delta_e(pal_a: list[dict[str, Any]], pal_b: list[dict[str, Any]]) -> float:
    """Compute combined ground + symmetric share-weighted palette chord CIE76 ΔE."""
    if not pal_a or not pal_b:
        return 0.0
    ground_de = _delta_e76(pal_a[0]["lab"], pal_b[0]["lab"])

    def _dir_dist(src: list[dict[str, Any]], dst: list[dict[str, Any]]) -> float:
        w_sum = sum(c["share"] for c in src)
        if w_sum <= 0.0:
            return 0.0
        acc = 0.0
        for c in src:
            nearest = min(_delta_e76(c["lab"], d["lab"]) for d in dst)
            acc += c["share"] * nearest
        return acc / w_sum

    chord_de = 0.5 * (_dir_dist(pal_a, pal_b) + _dir_dist(pal_b, pal_a))
    return 0.5 * ground_de + 0.5 * chord_de


def _parse_operators_payload(payload: Any) -> list[str]:
    """Extract primary operator per prompt from flexible JSON shapes."""
    items: list[Any]
    if isinstance(payload, list):
        items = payload
    elif isinstance(payload, dict):
        if isinstance(payload.get("prompts"), list):
            items = payload["prompts"]
        elif isinstance(payload.get("operators"), list):
            items = payload["operators"]
        else:
            items = list(payload.values())
    else:
        raise ValueError("operators JSON must be a list or object")

    primaries: list[str] = []
    for item in items:
        if isinstance(item, str) and item.strip():
            primaries.append(item.strip())
        elif isinstance(item, list) and item and isinstance(item[0], str) and item[0].strip():
            primaries.append(item[0].strip())
        elif isinstance(item, dict):
            if isinstance(item.get("operator"), str) and item["operator"].strip():
                primaries.append(item["operator"].strip())
            elif isinstance(item.get("primary_operator"), str) and item["primary_operator"].strip():
                primaries.append(item["primary_operator"].strip())
            elif isinstance(item.get("operators"), list) and item["operators"]:
                first = str(item["operators"][0]).strip()
                if first:
                    primaries.append(first)
    return primaries


def diversity_check(
    paths: Sequence[str | Path],
    *,
    min_palette_de: float = 14.0,
    min_polarity_spread: float = 0.0,
    operators_data: Any = None,
) -> dict[str, Any]:
    """Evaluate portfolio perceptual diversity across palette ΔE, polarity, complexity, and operators."""
    img_paths = _collect_image_paths(paths)
    n = len(img_paths)
    if n < 2:
        raise ValueError(f"diversity-check requires at least 2 images, found {n}")

    audits = [pixel_audit(p) for p in img_paths]

    pair_records: list[tuple[float, str, str]] = []
    for i in range(n):
        for j in range(i + 1, n):
            de = _palette_chord_delta_e(audits[i]["dominant_palette"], audits[j]["dominant_palette"])
            pair_records.append((de, audits[i]["image"], audits[j]["image"]))

    mean_pairwise_de = round(sum(r[0] for r in pair_records) / len(pair_records), 2)
    min_rec = min(pair_records, key=lambda r: r[0])
    min_pairwise_de = round(min_rec[0], 2)
    closest_pair = {"a": min_rec[1], "b": min_rec[2], "delta_e": min_pairwise_de}

    lumas = [a["mean_luma"] for a in audits]
    luma_std_portfolio = round(statistics.pstdev(lumas), 2)

    light_cnt = sum(1 for a in audits if a["recommended_polarity"] == "light")
    dark_cnt = n - light_cnt
    pol_spread = round(min(light_cnt, dark_cnt) / (n / 2.0), 4)
    polarity_balance = {
        "light": light_cnt,
        "dark": dark_cnt,
        "light_ratio": round(light_cnt / n, 4),
        "dark_ratio": round(dark_cnt / n, 4),
        "spread": pol_spread,
    }

    calms = [a["calm_ground_ratio"] for a in audits]
    entropies = [a["edge_entropy"] for a in audits]
    calm_ratio_spread = round(max(calms) - min(calms), 4)
    edge_entropy_spread = round(max(entropies) - min(entropies), 4)

    reasons: list[str] = []
    if mean_pairwise_de < min_palette_de:
        reasons.append(f"Palette collapse: mean_pairwise_de={mean_pairwise_de} < min_palette_de={min_palette_de}.")
    if min_polarity_spread > 0.0 and pol_spread < min_polarity_spread:
        reasons.append(f"Polarity collapse: polarity_spread={pol_spread} < min_polarity_spread={min_polarity_spread}.")

    operator_analysis: dict[str, Any] | None = None
    if operators_data is not None:
        primaries = _parse_operators_payload(operators_data)
        m = len(primaries)
        counts = Counter(primaries)
        entropy = 0.0
        for cnt in counts.values():
            p = cnt / m
            entropy -= p * math.log2(p)
        if counts:
            top_op, top_cnt = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[0]
            top_share = round(top_cnt / m, 4)
        else:
            top_op, top_cnt, top_share = None, 0, 0.0

        op_collapse = m >= 4 and top_share > 0.5
        if op_collapse:
            reasons.append(
                f"Operator collapse: '{top_op}' reused in {top_cnt}/{m} ({round(top_share * 100, 1)}%) prompts (> 50%)."
            )
        operator_analysis = {
            "total_prompts": m,
            "operator_counts": dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))),
            "operator_entropy": round(entropy, 4),
            "dominant_operator": top_op,
            "dominant_share": top_share,
            "operator_collapse": op_collapse,
        }

    collapse_warning = len(reasons) > 0
    return {
        "ok": not collapse_warning,
        "collapse_warning": collapse_warning,
        "reasons": reasons,
        "image_count": n,
        "mean_pairwise_de": mean_pairwise_de,
        "min_pairwise_de": min_pairwise_de,
        "closest_pair": closest_pair,
        "luma_std_across_portfolio": luma_std_portfolio,
        "polarity_balance": polarity_balance,
        "calm_ratio_spread": calm_ratio_spread,
        "edge_entropy_spread": edge_entropy_spread,
        "operator_analysis": operator_analysis,
        "images": [
            {
                "image": a["image"],
                "mean_luma": a["mean_luma"],
                "recommended_polarity": a["recommended_polarity"],
                "calm_ground_ratio": a["calm_ground_ratio"],
                "edge_entropy": a["edge_entropy"],
                "ground_hex": a["dominant_palette"][0]["hex"] if a["dominant_palette"] else None,
            }
            for a in audits
        ],
    }


def _render_diff_heatmap(
    rgb_a: Image.Image,
    de_grid: list[float],
    grid_w: int,
    grid_h: int,
    de_threshold: float,
    changed_box: list[int] | None,
    out_path: Path,
) -> None:
    """Write a perceptual ΔE heatmap PNG highlighting where pixels actually moved."""
    base_gray = rgb_a.resize((grid_w, grid_h), Image.Resampling.BILINEAR).convert("L")
    gray_bytes = base_gray.tobytes()
    out_buf = bytearray(grid_w * grid_h * 3)

    for idx, de_val in enumerate(de_grid):
        off = idx * 3
        if de_val <= de_threshold:
            g = max(12, int(gray_bytes[idx] * 0.35))
            out_buf[off] = g
            out_buf[off + 1] = g
            out_buf[off + 2] = g
        else:
            t = max(0.0, min(1.0, (de_val - de_threshold) / 38.0))
            # Amber (#F59E0B) -> Vermilion (#DC2626) ramp
            r = round(245 + (220 - 245) * t)
            g = round(158 + (38 - 158) * t)
            b = round(11 + (38 - 11) * t)
            out_buf[off] = r
            out_buf[off + 1] = g
            out_buf[off + 2] = b

    heat = Image.frombytes("RGB", (grid_w, grid_h), bytes(out_buf))
    if (grid_w, grid_h) != rgb_a.size:
        heat = heat.resize(rgb_a.size, Image.Resampling.NEAREST)
    if changed_box is not None:
        draw = ImageDraw.Draw(heat)
        x0, y0, x1, y1 = changed_box
        draw.rectangle([x0, y0, max(x0, x1 - 1), max(y0, y1 - 1)], outline=(6, 182, 212), width=2)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    heat.save(out_path, format="PNG")


def pixel_diff(
    before_path: str | Path,
    after_path: str | Path,
    *,
    de_threshold: float = 2.3,
    max_mean_de: float | None = None,
    max_changed_pct: float | None = None,
    expect_change: bool = False,
    out_heatmap: str | Path | None = None,
) -> dict[str, Any]:
    """Compute perceptual CIE76 Lab diff between before and after images.

    Supports visual-parity gates (--max-mean-de 0 --max-changed-pct 0) and
    look-dev single-variable verification (--expect-change, changed_box_2d).
    Images of different sizes are compared over the area that both cover, from the top left. That fails
    only if a limit is set, because an edited page is seldom as tall as it was.
    """
    p_before = Path(before_path)
    p_after = Path(after_path)
    if not p_before.is_file():
        raise FileNotFoundError(f"Before image not found: {p_before}")
    if not p_after.is_file():
        raise FileNotFoundError(f"After image not found: {p_after}")

    with Image.open(p_before) as im_a:
        rgb_a = _to_rgb(im_a)
    with Image.open(p_after) as im_b:
        rgb_b = _to_rgb(im_b)

    before_size, after_size = rgb_a.size, rgb_b.size
    size_mismatch = before_size != after_size
    if size_mismatch:
        shared = (0, 0, min(before_size[0], after_size[0]), min(before_size[1], after_size[1]))
        rgb_a, rgb_b = rgb_a.crop(shared), rgb_b.crop(shared)
    w_a, h_a = rgb_a.size

    exact_diff = ImageChops.difference(rgb_a, rgb_b)
    exact_bbox = exact_diff.getbbox()
    heatmap_str: str | None = None

    if exact_bbox is None:
        mean_de = 0.0
        p95_de = 0.0
        max_de = 0.0
        changed_ratio = 0.0
        changed_box: list[int] | None = None
        did_work_happen = size_mismatch
        if out_heatmap is not None:
            hp = Path(out_heatmap)
            _render_diff_heatmap(
                rgb_a, [0.0] * (min(w_a, 64) * min(h_a, 64)), min(w_a, 64), min(h_a, 64), de_threshold, None, hp
            )
            heatmap_str = str(hp)
    else:
        work_a = rgb_a.copy()
        work_b = rgb_b.copy()
        if max(w_a, h_a) > 256:
            work_a.thumbnail((256, 256), Image.Resampling.BILINEAR)
            work_b.thumbnail((256, 256), Image.Resampling.BILINEAR)
        gw, gh = work_a.size
        raw_a = work_a.tobytes()
        raw_b = work_b.tobytes()

        lab_cache: dict[tuple[int, int, int], tuple[float, float, float]] = {}

        def _cached_lab(r: int, g: int, b: int) -> tuple[float, float, float]:
            key = (r >> 1, g >> 1, b >> 1)
            val = lab_cache.get(key)
            if val is None:
                val = _rgb_to_lab((r, g, b))
                lab_cache[key] = val
            return val

        de_vals: list[float] = []
        changed_cnt = 0
        min_x = gw
        min_y = gh
        max_x = -1
        max_y = -1

        for y in range(gh):
            row_off = y * gw * 3
            for x in range(gw):
                off = row_off + x * 3
                ra, ga, ba = raw_a[off], raw_a[off + 1], raw_a[off + 2]
                rb, gb, bb = raw_b[off], raw_b[off + 1], raw_b[off + 2]
                if ra == rb and ga == gb and ba == bb:
                    de = 0.0
                else:
                    de = _delta_e76(_cached_lab(ra, ga, ba), _cached_lab(rb, gb, bb))
                de_vals.append(de)
                if de > de_threshold:
                    changed_cnt += 1
                    if x < min_x:
                        min_x = x
                    if y < min_y:
                        min_y = y
                    if x > max_x:
                        max_x = x
                    if y > max_y:
                        max_y = y

        total_px = gw * gh
        mean_de = round(sum(de_vals) / total_px, 4) if total_px > 0 else 0.0
        sorted_des = sorted(de_vals)
        p95_de = round(sorted_des[min(total_px - 1, int(0.95 * total_px))], 4) if total_px > 0 else 0.0
        max_de = round(sorted_des[-1], 4) if total_px > 0 else 0.0
        changed_ratio = round(changed_cnt / total_px, 4) if total_px > 0 else 0.0
        did_work_happen = size_mismatch or changed_cnt > 0 or max_de > 0.0

        if max_x >= 0 and max_y >= 0:
            sx = w_a / gw
            sy = h_a / gh
            changed_box = [
                max(0, math.floor(min_x * sx)),
                max(0, math.floor(min_y * sy)),
                min(w_a, math.ceil((max_x + 1) * sx)),
                min(h_a, math.ceil((max_y + 1) * sy)),
            ]
        else:
            changed_box = list(exact_bbox)

        if out_heatmap is not None:
            hp = Path(out_heatmap)
            _render_diff_heatmap(rgb_a, de_vals, gw, gh, de_threshold, changed_box, hp)
            heatmap_str = str(hp)

    changed_pct = round(changed_ratio * 100.0, 2)
    violations: list[dict[str, Any]] = []
    sizes: dict[str, Any] = {}
    if size_mismatch:
        message = (
            f"The images differ in size: before {before_size[0]}x{before_size[1]}, after {after_size[0]}x{after_size[1]}. "
            f"Only the {w_a}x{h_a} area that both cover was compared, from the top left."
        )
        sizes = {"before_size": list(before_size), "after_size": list(after_size)}
        if max_mean_de is not None or max_changed_pct is not None:
            violations.append({"rule": "T0-parity-dimensions", "message": message})
        else:
            sizes["warnings"] = [message]
    if expect_change and not did_work_happen:
        violations.append(
            {
                "rule": "T0-work-happened",
                "measured": 0.0,
                "threshold": "> 0",
                "message": "No-op render: zero pixels changed between before and after images.",
            }
        )
    if max_mean_de is not None and mean_de > max_mean_de:
        violations.append(
            {
                "rule": "T0-max-mean-de",
                "measured": mean_de,
                "threshold": max_mean_de,
                "message": f"mean_delta_e={mean_de} > max_mean_de={max_mean_de}.",
            }
        )
    if max_changed_pct is not None and changed_pct > max_changed_pct:
        violations.append(
            {
                "rule": "T0-max-changed-pct",
                "measured": changed_pct,
                "threshold": max_changed_pct,
                "message": f"changed_pixel_pct={changed_pct}% > max_changed_pct={max_changed_pct}%.",
            }
        )

    return {
        "ok": len(violations) == 0,
        "before": str(p_before),
        "after": str(p_after),
        "size_mismatch": size_mismatch,
        **sizes,
        "width": w_a,
        "height": h_a,
        "de_threshold": de_threshold,
        "mean_delta_e": mean_de,
        "p95_delta_e": p95_de,
        "max_delta_e": max_de,
        "changed_pixel_ratio": changed_ratio,
        "changed_pixel_pct": changed_pct,
        "changed_box_2d": changed_box,
        "did_work_happen": did_work_happen,
        "heatmap": heatmap_str,
        "violations": violations,
    }
