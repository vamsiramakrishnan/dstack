"""Computational spatial, kinematics, clearance, stability, and 2D light-guide solver.

Pure Python 3.12 stdlib + Pillow (zero external numerical dependencies).

Capabilities:
1. Analytical 2-bone IK and iterative multi-joint FABRIK IK with joint-angle bounds.
2. 15-axis Separating Axis Theorem (SAT) oriented-box (OBB) signed clearance, collision-free
   yaw search, and pairwise scene clearance matrix.
3. Static rigid-body Center-of-Mass (COM) vs. 2D convex-hull support polygon stability check
   and lever moment balance.
4. Deterministic declarative-scene 3D viewpoint scorer (perspective projection + z-buffer
   visibility ratio, frame coverage, clipping, quiet-space ratio, back-to-front occlusion
   order) + automatic 6-viewpoint study sheet generator.
5. Pixel-aligned 2D construction & lighting guide export: ``light_guide.png``,
   ``shadow_mask.png``, ``part_id.png`` + legend, ``depth_guide.png``, ``normal_guide.png``,
   and occlusion-ordered ``contours.svg`` usable by 2D painters, SVG/Canvas, Three.js, and
   Nano Banana 3 optical shoots.
"""

from __future__ import annotations

import json
import math
from itertools import product
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from .common import _load_font, _parse_hex

XYZ: tuple[tuple[float, float, float], ...] = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
LINEAR_TOL = 1e-9
PARALLEL_TOL = 1e-12

CONVENTIONS: dict[str, Any] = {
    "schema": "dstack.spatial/v1",
    "coordinates": "right-handed, +Z up; degrees; Rz(yaw) Ry(pitch) Rx(roll)",
    "clearance": "positive = Euclidean surface gap, 0 = flush contact, negative = minimum separation depth",
    "stability": "positive margin = COM inside support hull, negative = outside (tipping)",
}


# ---------------------------------------------------------------------------
# Basic 3D Vector / Matrix Primitives
# ---------------------------------------------------------------------------


def _num(value: Any, name: str = "number") -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"Expected finite {name}, got {value!r}")
    return float(value)


def _vec(value: Any, dim: int = 3, name: str = "vector") -> tuple[float, ...]:
    if not isinstance(value, (list, tuple)) or len(value) != dim:
        raise ValueError(f"Expected {dim}-component {name}, got {value!r}")
    return tuple(_num(x, name) for x in value)


def _add(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _sub(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _scale(v: tuple[float, float, float], k: float) -> tuple[float, float, float]:
    return (v[0] * k, v[1] * k, v[2] * k)


def _dot(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _norm(v: tuple[float, float, float]) -> float:
    return math.hypot(v[0], v[1], v[2])


def _unit(v: tuple[float, float, float]) -> tuple[float, float, float]:
    length = _norm(v)
    if length <= PARALLEL_TOL:
        raise ValueError("Cannot normalize zero-length vector")
    return (v[0] / length, v[1] / length, v[2] / length)


def _perpendicular(v: tuple[float, float, float]) -> tuple[float, float, float]:
    seed = min(XYZ, key=lambda axis: abs(_dot(axis, v)))
    return _unit(_sub(seed, _scale(v, _dot(seed, v))))


def _orientation_axes(
    yaw: float, pitch: float, roll: float
) -> tuple[
    tuple[float, float, float],
    tuple[float, float, float],
    tuple[float, float, float],
]:
    a, b, c = math.radians(yaw), math.radians(pitch), math.radians(roll)
    ca, cb, cc = math.cos(a), math.cos(b), math.cos(c)
    sa, sb, sc = math.sin(a), math.sin(b), math.sin(c)
    return (
        (ca * cb, sa * cb, -sb),
        (ca * sb * sc - sa * cc, sa * sb * sc + ca * cc, cb * sc),
        (ca * sb * cc + sa * sc, sa * sb * cc - ca * sc, cb * cc),
    )


def _local_to_world(
    center: tuple[float, float, float],
    axes: tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]],
    local: tuple[float, float, float],
) -> tuple[float, float, float]:
    return (
        center[0] + axes[0][0] * local[0] + axes[1][0] * local[1] + axes[2][0] * local[2],
        center[1] + axes[0][1] * local[0] + axes[1][1] * local[1] + axes[2][1] * local[2],
        center[2] + axes[0][2] * local[0] + axes[1][2] * local[1] + axes[2][2] * local[2],
    )


# ---------------------------------------------------------------------------
# 1. Inverse Kinematics (Analytical 2-Bone + Iterative FABRIK)
# ---------------------------------------------------------------------------


def solve_two_bone_ik(spec: dict[str, Any]) -> dict[str, Any]:
    """Deterministic 2-segment analytical IK with pole vector and optional angle bounds."""
    root = _vec(spec["root"], 3, "root")
    target = _vec(spec["target"], 3, "target")
    pole = _vec(spec["pole"], 3, "pole")
    upper, lower = _vec(spec["lengths"], 2, "lengths")
    if min(upper, lower) <= 0:
        raise ValueError("IK segment lengths must be strictly positive")

    delta = _sub(target, root)
    hint = _sub(pole, root)
    distance = _norm(delta)
    hint_len = _norm(hint)
    if distance > PARALLEL_TOL:
        axis = _unit(delta)
    elif hint_len > PARALLEL_TOL:
        axis = _perpendicular(_unit(hint))
    else:
        axis = XYZ[0]

    plane_normal = _cross(axis, hint)
    pole_fallback = _norm(plane_normal) <= PARALLEL_TOL * max(hint_len, 1.0)
    bend = _perpendicular(axis) if pole_fallback else _unit(_cross(plane_normal, axis))

    near, far = abs(upper - lower), upper + lower
    min_angle = _num(spec.get("min_angle_deg", 0.0), "min_angle_deg")
    max_angle = _num(spec.get("max_angle_deg", 180.0), "max_angle_deg")
    if not (0.0 <= min_angle <= max_angle <= 180.0):
        raise ValueError("Joint angle limits must satisfy 0 <= min_angle_deg <= max_angle_deg <= 180")

    # Law of cosines bounds on target distance implied by joint interior angle [min_angle, max_angle]
    d_min_ang = math.sqrt(
        max(0.0, upper * upper + lower * lower - 2.0 * upper * lower * math.cos(math.radians(min_angle)))
    )
    d_max_ang = math.sqrt(
        max(0.0, upper * upper + lower * lower - 2.0 * upper * lower * math.cos(math.radians(max_angle)))
    )
    eff_near = max(near, d_min_ang)
    eff_far = min(far, d_max_ang)

    d = max(eff_near, min(distance, eff_far))
    if d > PARALLEL_TOL:
        along = 0.5 * (d + (upper - lower) * (upper + lower) / d)
        along = max(-upper, min(along, upper))
        height = math.sqrt(max(0.0, (upper - along) * (upper + along)))
        joint = _add(root, _add(_scale(axis, along), _scale(bend, height)))
    else:
        joint = _add(root, _scale(bend, upper))

    end = target if eff_near - LINEAR_TOL <= distance <= eff_far + LINEAR_TOL else _add(root, _scale(axis, d))
    v1 = _unit(_sub(root, joint))
    v2 = _unit(_sub(end, joint))
    cos_ang = max(-1.0, min(1.0, _dot(v1, v2)))
    interior_deg = math.degrees(math.acos(cos_ang))
    residual = _norm(_sub(target, end))

    return {
        "ok": True,
        "kind": "two_bone",
        "root": list(root),
        "joint": list(joint),
        "end": list(end),
        "target": list(target),
        "lengths": [upper, lower],
        "reach": [round(eff_near, 9), round(eff_far, 9)],
        "joint_angle_deg": round(interior_deg, 4),
        "residual": residual,
        "reachable": residual <= 1e-6,
        "bend_plane": {
            "axis": list(axis),
            "bend": list(bend),
            "normal": list(_unit(_cross(axis, bend))),
            "pole_fallback": pole_fallback,
        },
    }


def solve_fabrik_ik(spec: dict[str, Any]) -> dict[str, Any]:
    """Iterative FABRIK solver for arbitrary N-segment chains with optional pole bias."""
    root = _vec(spec["root"], 3, "root")
    target = _vec(spec["target"], 3, "target")
    lengths = [_num(x, "length") for x in spec["lengths"]]
    if len(lengths) < 2 or any(length <= 0 for length in lengths):
        raise ValueError("FABRIK chain requires at least 2 positive segment lengths")
    pole = _vec(spec["pole"], 3, "pole") if spec.get("pole") is not None else None
    tol = _num(spec.get("tolerance", 1e-5), "tolerance")
    max_iters = int(spec.get("max_iters", 64))

    total_len = sum(lengths)
    delta = _sub(target, root)
    dist = _norm(delta)
    direction = _unit(delta) if dist > PARALLEL_TOL else XYZ[0]

    # Seed initial chain slightly displaced toward pole to break collinear singularities.
    bias_dir = (0.0, 0.0, 0.0)
    if pole is not None:
        hint = _sub(pole, root)
        proj = _sub(hint, _scale(direction, _dot(hint, direction)))
        if _norm(proj) > PARALLEL_TOL:
            bias_dir = _unit(proj)

    joints: list[tuple[float, float, float]] = [root]
    acc = 0.0
    for idx, length in enumerate(lengths):
        acc += length
        base = _add(root, _scale(direction, acc))
        if idx < len(lengths) - 1 and _norm(bias_dir) > 0:
            base = _add(base, _scale(bias_dir, 0.1 * length))
        joints.append(base)

    iterations = 0
    if dist >= total_len - LINEAR_TOL:
        # Unreachable stretch: align straight along target direction.
        acc = 0.0
        joints = [root]
        for length in lengths:
            acc += length
            joints.append(_add(root, _scale(direction, acc)))
    else:
        for it in range(1, max_iters + 1):
            iterations = it
            if _norm(_sub(joints[-1], target)) <= tol:
                break
            # Forward reaching (end -> root)
            joints[-1] = target
            for i in range(len(lengths) - 1, -1, -1):
                seg = _sub(joints[i], joints[i + 1])
                seg_dir = _unit(seg) if _norm(seg) > PARALLEL_TOL else direction
                joints[i] = _add(joints[i + 1], _scale(seg_dir, lengths[i]))
            # Backward reaching (root -> end)
            joints[0] = root
            for i in range(len(lengths)):
                seg = _sub(joints[i + 1], joints[i])
                seg_dir = _unit(seg) if _norm(seg) > PARALLEL_TOL else direction
                joints[i + 1] = _add(joints[i], _scale(seg_dir, lengths[i]))
            # Subtle pole plane attraction on interior joints
            if pole is not None and _norm(bias_dir) > 0 and it <= 4:
                for i in range(1, len(joints) - 1):
                    cur = _sub(joints[i], root)
                    if _dot(cur, bias_dir) < 0:
                        joints[i] = _add(joints[i], _scale(bias_dir, -2.0 * _dot(cur, bias_dir)))

    residual = _norm(_sub(joints[-1], target))
    return {
        "ok": True,
        "kind": "fabrik",
        "joints": [list(p) for p in joints],
        "lengths": lengths,
        "total_reach": round(total_len, 9),
        "target": list(target),
        "iterations": iterations,
        "residual": residual,
        "reachable": residual <= max(tol * 2.0, 1e-4),
    }


# ---------------------------------------------------------------------------
# 2. Oriented Bounding Box (OBB) 15-Axis SAT Signed Clearance
# ---------------------------------------------------------------------------


class OrientedBox:
    """Rigid oriented 3D box supporting exact SAT signed gap and triangle export."""

    def __init__(
        self,
        center: tuple[float, float, float],
        half: tuple[float, float, float],
        axes: tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]],
    ) -> None:
        self.center = center
        self.half = half
        self.axes = axes
        self.corners: list[tuple[float, float, float]] = [
            _local_to_world(center, axes, p) for p in product(*((-h, h) for h in half))
        ]
        # Binary XYZ sign mask: bit 4 -> X, bit 2 -> Y, bit 1 -> Z
        self.edges: list[tuple[tuple[float, float, float], tuple[float, float, float], float]] = [
            (p, axes[k], half[k] * 2.0)
            for i, p in enumerate(self.corners)
            for k, bit in enumerate((4, 2, 1))
            if not (i & bit)
        ]

    def projected_radius(self, axis: tuple[float, float, float]) -> float:
        return sum(h * abs(_dot(axis, u)) for h, u in zip(self.half, self.axes))

    def distance_to_point(self, point: tuple[float, float, float]) -> float:
        d = _sub(point, self.center)
        return math.hypot(*(max(0.0, abs(_dot(d, u)) - h) for h, u in zip(self.half, self.axes)))


def signed_box_gap(a: OrientedBox, b: OrientedBox) -> float:
    """Exact signed surface gap between two 3D OBBs using 15-axis SAT + closest feature distance."""
    axes: list[tuple[float, float, float]] = list(a.axes) + list(b.axes)
    for u, v in product(a.axes, b.axes):
        n = _cross(u, v)
        if _norm(n) > PARALLEL_TOL:
            axes.append(_unit(n))
    d = _sub(a.center, b.center)
    sat_gap = max(abs(_dot(n, d)) - a.projected_radius(n) - b.projected_radius(n) for n in axes)
    if sat_gap <= 0.0:
        return sat_gap

    best = min(
        min(b.distance_to_point(p) for p in a.corners),
        min(a.distance_to_point(p) for p in b.corners),
    )
    for (p, u, plen), (q, v, qlen) in product(a.edges, b.edges):
        n = _cross(u, v)
        det = _dot(n, n)
        if det <= PARALLEL_TOL * PARALLEL_TOL:
            continue
        offset = _sub(q, p)
        s = _dot(_cross(offset, v), n) / det
        t = _dot(_cross(offset, u), n) / det
        if 0.0 <= s <= plen and 0.0 <= t <= qlen:
            best = min(best, abs(_dot(offset, n)) / math.sqrt(det))
    return best


def _box_from_spec(spec: dict[str, Any]) -> OrientedBox:
    if "min" in spec and "max" in spec:
        lo = _vec(spec["min"], 3, "min")
        hi = _vec(spec["max"], 3, "max")
        half = _scale(_sub(hi, lo), 0.5)
        if min(half) <= 0:
            raise ValueError("Axis-aligned slab max must exceed min on every axis")
        return OrientedBox(_add(lo, half), half, XYZ)
    center = _vec(spec["center"], 3, "center")
    size = _vec(spec["size"], 3, "size")
    half = _scale(size, 0.5)
    if min(half) <= 0:
        raise ValueError("Box size must be positive on every axis")
    yaw = _num(spec.get("yaw", 0.0), "yaw")
    pitch = _num(spec.get("pitch", 0.0), "pitch")
    roll = _num(spec.get("roll", 0.0), "roll")
    return OrientedBox(center, half, _orientation_axes(yaw, pitch, roll))


def solve_box_clearance(spec: dict[str, Any]) -> dict[str, Any]:
    """Search collision-free yaw pose for an OBB against obstacles (slabs or OBBs)."""
    center = _vec(spec["center"], 3, "center")
    size = _vec(spec["size"], 3, "size")
    half = _scale(size, 0.5)
    if min(half) <= 0:
        raise ValueError("Box size must be positive")
    raw_obstacles = spec.get("obstacles", spec.get("slabs", []))
    if not raw_obstacles:
        raise ValueError("Provide at least one obstacle or slab")
    obstacles: dict[str, OrientedBox] = {}
    for item in raw_obstacles:
        ident = str(item.get("id", "")).strip()
        if not ident or ident in obstacles:
            raise ValueError(f"Duplicate or empty obstacle id: {ident!r}")
        obstacles[ident] = _box_from_spec(item)

    preferred = _num(spec.get("preferred_yaw", 0.0), "preferred_yaw")
    lo, hi = _vec(spec.get("yaw_range", [preferred, preferred]), 2, "yaw_range")
    step = _num(spec.get("yaw_step", 1.0), "yaw_step")
    pitch = _num(spec.get("pitch", 0.0), "pitch")
    roll = _num(spec.get("roll", 0.0), "roll")
    required = _num(spec.get("min_clearance", 0.0), "min_clearance")
    if not (step > 0 and lo <= hi and required >= 0):
        raise ValueError("Require yaw_step > 0, yaw_range[0] <= yaw_range[1], min_clearance >= 0")

    grid = {lo, hi, max(lo, min(preferred, hi))}
    for k in range(1, math.floor((hi - lo) / step) + 1):
        grid.add(min(hi, lo + k * step))

    best: dict[str, Any] | None = None
    for sampled, yaw in enumerate(sorted(grid, key=lambda y: (abs(y - preferred), y)), 1):
        body = OrientedBox(center, half, _orientation_axes(yaw, pitch, roll))
        gaps = {name: signed_box_gap(body, obs) for name, obs in obstacles.items()}
        limiting = min(gaps, key=gaps.get)  # type: ignore[arg-type]
        clearance = gaps[limiting]
        feasible = clearance + LINEAR_TOL >= required
        if best is None or clearance > best["clearance"]:
            best = {
                "ok": True,
                "feasible": feasible,
                "yaw": yaw,
                "pitch": pitch,
                "roll": roll,
                "center": list(center),
                "size": list(size),
                "clearance": clearance,
                "min_clearance": required,
                "limiting_obstacle": limiting,
                "obstacle_clearances": gaps,
                "sampled_yaws": sampled,
                "corners": [list(c) for c in body.corners],
            }
        if feasible:
            best["sampled_yaws"] = sampled
            return best
    assert best is not None
    return best


def check_scene_clearances(boxes_spec: list[dict[str, Any]], *, tangency_tol: float = 0.02) -> dict[str, Any]:
    """Audit pairwise signed clearance across all rigid bodies, catching collisions and near-tangencies."""
    boxes: list[tuple[str, OrientedBox]] = []
    seen: set[str] = set()
    for item in boxes_spec:
        ident = str(item.get("id", "")).strip()
        if not ident or ident in seen:
            raise ValueError(f"Unique non-empty id required, got {ident!r}")
        seen.add(ident)
        boxes.append((ident, _box_from_spec(item)))

    pairs: list[dict[str, Any]] = []
    collisions: list[dict[str, Any]] = []
    tangencies: list[dict[str, Any]] = []
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            id_a, box_a = boxes[i]
            id_b, box_b = boxes[j]
            gap = signed_box_gap(box_a, box_b)
            status = "clear"
            if gap < -1e-5:
                status = "collision"
                collisions.append({"a": id_a, "b": id_b, "penetration": round(-gap, 6)})
            elif abs(gap) <= 1e-5:
                status = "contact"
            elif gap < tangency_tol:
                status = "near_tangency"
                tangencies.append({"a": id_a, "b": id_b, "gap": round(gap, 6)})
            pairs.append({"a": id_a, "b": id_b, "gap": round(gap, 6), "status": status})

    return {
        "ok": len(collisions) == 0,
        "body_count": len(boxes),
        "collision_count": len(collisions),
        "near_tangency_count": len(tangencies),
        "collisions": collisions,
        "near_tangencies": tangencies,
        "pairs": pairs,
    }


# ---------------------------------------------------------------------------
# 3. Static Rigid-Body Stability (COM vs. 2D Support Convex Hull + Lever Balance)
# ---------------------------------------------------------------------------


def _convex_hull_2d(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    pts = sorted(set((round(x, 9), round(y, 9)) for x, y in points))
    if len(pts) <= 2:
        return pts

    def cross2(o: tuple[float, float], a: tuple[float, float], b: tuple[float, float]) -> float:
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower: list[tuple[float, float]] = []
    for p in pts:
        while len(lower) >= 2 and cross2(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    upper: list[tuple[float, float]] = []
    for p in reversed(pts):
        while len(upper) >= 2 and cross2(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def _point_to_hull_signed_margin(
    pt: tuple[float, float], hull: list[tuple[float, float]]
) -> tuple[float, tuple[float, float]]:
    """Return signed margin (>0 inside, <0 outside) and nearest-edge outward normal."""
    if not hull:
        return (-math.inf, (0.0, 0.0))
    if len(hull) == 1:
        dx, dy = pt[0] - hull[0][0], pt[1] - hull[0][1]
        d = math.hypot(dx, dy)
        return (-d, (dx / d, dy / d) if d > 0 else (0.0, 0.0))
    if len(hull) == 2:
        a, b = hull
        abx, aby = b[0] - a[0], b[1] - a[1]
        ab2 = abx * abx + aby * aby
        t = max(0.0, min(1.0, ((pt[0] - a[0]) * abx + (pt[1] - a[1]) * aby) / ab2)) if ab2 > 0 else 0.0
        cx, cy = a[0] + t * abx, a[1] + t * aby
        dx, dy = pt[0] - cx, pt[1] - cy
        d = math.hypot(dx, dy)
        return (-d, (dx / d, dy / d) if d > 0 else (0.0, 0.0))

    min_signed = math.inf
    worst_normal = (0.0, 0.0)
    n = len(hull)
    for i in range(n):
        a = hull[i]
        b = hull[(i + 1) % n]
        ex, ey = b[0] - a[0], b[1] - a[1]
        elen = math.hypot(ex, ey)
        if elen <= PARALLEL_TOL:
            continue
        # For CCW hull, inward normal is (-ey, ex)/elen; outward normal is (ey, -ex)/elen
        in_x, in_y = -ey / elen, ex / elen
        signed = (pt[0] - a[0]) * in_x + (pt[1] - a[1]) * in_y
        if signed < min_signed:
            min_signed = signed
            worst_normal = (-in_x, -in_y)
    return (min_signed, worst_normal)


def check_stability(spec: dict[str, Any]) -> dict[str, Any]:
    """Evaluate combined center of mass vs. support footprint convex hull (and optional lever balance)."""
    masses = spec.get("masses", [])
    if not masses:
        raise ValueError("Stability check requires at least one entry in 'masses'")
    total_mass = 0.0
    cx = cy = cz = 0.0
    for item in masses:
        m = _num(item["mass"], "mass")
        if m <= 0:
            raise ValueError("Each mass must be strictly positive")
        pos = _vec(item["center"], 3, "center")
        total_mass += m
        cx += m * pos[0]
        cy += m * pos[1]
        cz += m * pos[2]
    com = (cx / total_mass, cy / total_mass, cz / total_mass)

    support_pts: list[tuple[float, float]] = []
    for pt in spec.get("support_points", []):
        v = _vec(pt, 2 if len(pt) == 2 else 3, "support_point")
        support_pts.append((v[0], v[1]))
    for box_spec in spec.get("support_boxes", []):
        box = _box_from_spec(box_spec)
        for corner in box.corners:
            support_pts.append((corner[0], corner[1]))

    if not support_pts:
        raise ValueError("Provide 'support_points' or 'support_boxes' defining the support footprint")

    hull = _convex_hull_2d(support_pts)
    margin, tip_dir = _point_to_hull_signed_margin((com[0], com[1]), hull)
    stable = margin >= -1e-6

    result: dict[str, Any] = {
        "ok": stable,
        "stable": stable,
        "total_mass": round(total_mass, 6),
        "center_of_mass": [round(c, 6) for c in com],
        "com_ground_projection": [round(com[0], 6), round(com[1], 6)],
        "support_hull_2d": [[round(p[0], 6), round(p[1], 6)] for p in hull],
        "stability_margin": round(margin, 6),
        "tipping_direction_2d": [round(tip_dir[0], 6), round(tip_dir[1], 6)] if not stable else None,
    }

    # Optional 1D/2D lever moment balance around a pivot
    if "lever" in spec and spec["lever"]:
        lever = spec["lever"]
        pivot = _vec(lever["pivot"], 3, "pivot")
        net_moment = [0.0, 0.0, 0.0]
        for load in lever.get("loads", []):
            pos = _vec(load["point"], 3, "load.point")
            force = _vec(load["force"], 3, "load.force")
            r = _sub(pos, pivot)
            torque = _cross(r, force)
            net_moment[0] += torque[0]
            net_moment[1] += torque[1]
            net_moment[2] += torque[2]
        mag = math.hypot(*net_moment)
        result["lever_balance"] = {
            "pivot": list(pivot),
            "net_moment": [round(m, 6) for m in net_moment],
            "moment_magnitude": round(mag, 6),
            "balanced": mag <= _num(lever.get("tolerance", 1e-3), "tolerance"),
        }
    return result


# ---------------------------------------------------------------------------
# 4. Declarative 3D Scene -> Viewpoint Scorer & 2D Light/Shadow/Contour Guides
# ---------------------------------------------------------------------------


_BOX_TRIS: tuple[tuple[int, int, int], ...] = (
    # Corner index bitmask: bit2=X (+4), bit1=Y (+2), bit0=Z (+1)
    # -X face (0,1,3,2)
    (0, 2, 3),
    (0, 3, 1),
    # +X face (4,5,7,6)
    (4, 5, 7),
    (4, 7, 6),
    # -Y face (0,1,5,4)
    (0, 1, 5),
    (0, 5, 4),
    # +Y face (2,3,7,6)
    (2, 6, 7),
    (2, 7, 3),
    # -Z face (0,2,6,4)
    (0, 4, 6),
    (0, 6, 2),
    # +Z face (1,3,7,5)
    (1, 3, 7),
    (1, 7, 5),
)


def _mesh_for_object(
    obj: dict[str, Any],
) -> list[tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]]:
    """Tessellate a scene primitive (box, plane, sphere, cylinder, limb) into world triangles."""
    kind = str(obj.get("kind", "box")).lower()
    if kind in ("box", "slab", "plane"):
        if kind == "plane":
            sz = list(_vec(obj.get("size", [10.0, 10.0]), 2 if len(obj.get("size", [10.0, 10.0])) == 2 else 3, "size"))
            ctr = _vec(obj.get("center", [0.0, 0.0, 0.0]), 3, "center")
            nx, ny = 6, 6
            x0, y0 = ctr[0] - sz[0] * 0.5, ctr[1] - sz[1] * 0.5
            dx, dy = sz[0] / nx, sz[1] / ny
            z = ctr[2]
            tris = []
            for ix in range(nx):
                for iy in range(ny):
                    p00 = (x0 + ix * dx, y0 + iy * dy, z)
                    p10 = (x0 + (ix + 1) * dx, y0 + iy * dy, z)
                    p11 = (x0 + (ix + 1) * dx, y0 + (iy + 1) * dy, z)
                    p01 = (x0 + ix * dx, y0 + (iy + 1) * dy, z)
                    tris.append((p00, p10, p11))
                    tris.append((p00, p11, p01))
            return tris
        box = _box_from_spec(dict(obj))
        c = box.corners
        return [(c[i], c[j], c[k]) for i, j, k in _BOX_TRIS]

    if kind == "sphere":
        center = _vec(obj["center"], 3, "center")
        radius = _num(obj.get("radius", 0.5), "radius")
        rings, segs = 8, 12
        tris = []
        for r in range(rings):
            t0 = math.pi * r / rings
            t1 = math.pi * (r + 1) / rings
            for s in range(segs):
                p0 = 2.0 * math.pi * s / segs
                p1 = 2.0 * math.pi * (s + 1) / segs

                def sp(t: float, p: float) -> tuple[float, float, float]:
                    return (
                        center[0] + radius * math.sin(t) * math.cos(p),
                        center[1] + radius * math.sin(t) * math.sin(p),
                        center[2] + radius * math.cos(t),
                    )

                v00, v01, v10, v11 = sp(t0, p0), sp(t0, p1), sp(t1, p0), sp(t1, p1)
                if r > 0:
                    tris.append((v00, v10, v01))
                if r < rings - 1:
                    tris.append((v01, v10, v11))
        return tris

    if kind == "cylinder":
        center = _vec(obj["center"], 3, "center")
        radius = _num(obj.get("radius", 0.3), "radius")
        height = _num(obj.get("height", 1.0), "height")
        segs = 12
        z0, z1 = center[2] - height * 0.5, center[2] + height * 0.5
        bot_c = (center[0], center[1], z0)
        top_c = (center[0], center[1], z1)
        tris = []
        for s in range(segs):
            a0 = 2.0 * math.pi * s / segs
            a1 = 2.0 * math.pi * (s + 1) / segs
            b0 = (center[0] + radius * math.cos(a0), center[1] + radius * math.sin(a0), z0)
            b1 = (center[0] + radius * math.cos(a1), center[1] + radius * math.sin(a1), z0)
            t0 = (b0[0], b0[1], z1)
            t1 = (b1[0], b1[1], z1)
            tris.append((b0, b1, t1))
            tris.append((b0, t1, t0))
            tris.append((top_c, t0, t1))
            tris.append((bot_c, b1, b0))
        return tris

    if kind == "limb":
        # Either explicit start/end segment or solved 2-bone IK chain
        segments: list[tuple[tuple[float, float, float], tuple[float, float, float]]] = []
        if "ik" in obj:
            solved = solve_two_bone_ik(obj["ik"])
            segments = [
                (tuple(solved["root"]), tuple(solved["joint"])),
                (tuple(solved["joint"]), tuple(solved["end"])),
            ]
        else:
            segments = [(_vec(obj["start"], 3, "start"), _vec(obj["end"], 3, "end"))]
        thick = _num(obj.get("thickness", 0.12), "thickness")
        tris = []
        for p0, p1 in segments:
            d = _sub(p1, p0)
            length = _norm(d)
            if length <= PARALLEL_TOL:
                continue
            ax_x = _unit(d)
            ax_y = _perpendicular(ax_x)
            ax_z = _unit(_cross(ax_x, ax_y))
            mid = _scale(_add(p0, p1), 0.5)
            box = OrientedBox(mid, (length * 0.5, thick * 0.5, thick * 0.5), (ax_x, ax_y, ax_z))
            c = box.corners
            tris.extend((c[i], c[j], c[k]) for i, j, k in _BOX_TRIS)
        return tris

    raise ValueError(f"Unsupported scene object kind: {kind!r}")


def _camera_basis(
    eye: tuple[float, float, float],
    target: tuple[float, float, float],
    up_hint: tuple[float, float, float] = (0.0, 0.0, 1.0),
) -> tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]:
    fwd = _unit(_sub(target, eye))
    right_raw = _cross(fwd, up_hint)
    if _norm(right_raw) <= PARALLEL_TOL:
        right_raw = _cross(fwd, (0.0, 1.0, 0.0))
    right = _unit(right_raw)
    up = _unit(_cross(right, fwd))
    return (right, up, fwd)


def _auto_six_cameras(objects: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Derive 6 meaningfully distinct study viewpoints around focal objects."""
    focals = [o for o in objects if str(o.get("role", "prop")) == "focal"] or [
        o for o in objects if str(o.get("role", "prop")) != "ground"
    ]
    pts: list[tuple[float, float, float]] = []
    for obj in focals:
        for tri in _mesh_for_object(obj):
            pts.extend(tri)
    if not pts:
        pts = [(0.0, 0.0, 0.5)]
    xs, ys, zs = [p[0] for p in pts], [p[1] for p in pts], [p[2] for p in pts]
    cx, cy, cz = 0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys)), 0.5 * (min(zs) + max(zs))
    span = max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs), 1.0)
    dist = span * 2.4
    tgt = [round(cx, 4), round(cy, 4), round(cz, 4)]

    def orbit(az_deg: float, el_deg: float, mult: float) -> list[float]:
        az, el = math.radians(az_deg), math.radians(el_deg)
        r = dist * mult
        return [
            round(cx + r * math.cos(el) * math.cos(az), 4),
            round(cy + r * math.cos(el) * math.sin(az), 4),
            round(cz + r * math.sin(el), 4),
        ]

    return [
        {"id": "v1_three_quarter", "eye": orbit(-52.0, 18.0, 1.0), "target": tgt, "fov_deg": 42.0},
        {"id": "v2_low_heroic", "eye": orbit(-35.0, 5.0, 0.85), "target": tgt, "fov_deg": 46.0},
        {"id": "v3_high_overview", "eye": orbit(-60.0, 42.0, 1.15), "target": tgt, "fov_deg": 42.0},
        {"id": "v4_tight_action", "eye": orbit(-28.0, 14.0, 0.68), "target": tgt, "fov_deg": 38.0},
        {"id": "v5_reverse_three_quarter", "eye": orbit(-128.0, 20.0, 1.05), "target": tgt, "fov_deg": 42.0},
        {"id": "v6_planimetric_wide", "eye": orbit(-90.0, 10.0, 1.35), "target": tgt, "fov_deg": 35.0},
    ]


def _distinct_id_color(index: int) -> tuple[int, int, int]:
    """Deterministic visually distinct RGB for Part-ID masks (index 1..N)."""
    palette = (
        (228, 87, 46),
        (41, 128, 185),
        (46, 160, 67),
        (243, 156, 18),
        (142, 68, 173),
        (22, 160, 133),
        (211, 84, 0),
        (52, 73, 94),
        (192, 57, 43),
        (39, 174, 96),
        (127, 140, 141),
        (155, 89, 182),
    )
    if 1 <= index <= len(palette):
        return palette[index - 1]
    return ((index * 67 + 31) % 220 + 25, (index * 131 + 59) % 220 + 25, (index * 197 + 89) % 220 + 25)


def _rasterize_view(
    objects: list[dict[str, Any]],
    meshes: list[list[tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]]],
    cam: dict[str, Any],
    light_dir: tuple[float, float, float],
    ambient: float,
    width: int,
    height: int,
    *,
    render_guides: bool = False,
) -> dict[str, Any]:
    """Exact software perspective z-buffer + directional shadow-map pass."""
    eye = _vec(cam["eye"], 3, "camera.eye")
    target = _vec(cam["target"], 3, "camera.target")
    up_hint = _vec(cam.get("up", [0.0, 0.0, 1.0]), 3, "camera.up")
    fov_deg = _num(cam.get("fov_deg", 45.0), "camera.fov_deg")
    right, up, fwd = _camera_basis(eye, target, up_hint)
    f_len = (0.5 * height) / math.tan(math.radians(fov_deg) * 0.5)
    cx, cy = width * 0.5, height * 0.5
    near = 0.05

    # Build lightweight orthographic shadow map looking along -light_dir
    l_dir = _unit(light_dir)
    l_fwd = _scale(l_dir, -1.0)
    l_right = _perpendicular(l_fwd)
    l_up = _unit(_cross(l_right, l_fwd))
    caster_verts = [
        v for obj, mesh in zip(objects, meshes) if obj.get("casts_shadow", True) for tri in mesh for v in tri
    ] or [v for mesh in meshes for tri in mesh for v in tri]
    if caster_verts:
        lu = [_dot(v, l_right) for v in caster_verts]
        lv = [_dot(v, l_up) for v in caster_verts]
        u_min, u_max = min(lu) - 0.35, max(lu) + 0.35
        v_min, v_max = min(lv) - 0.35, max(lv) + 0.35
        span_u = max(u_max - u_min, 1e-3)
        span_v = max(v_max - v_min, 1e-3)
    else:
        u_min, v_min, span_u, span_v = -1.0, -1.0, 2.0, 2.0

    sm_size = 240 if render_guides else 144
    sm_texel = max(span_u, span_v) / max(1, sm_size - 1)
    sm_z = [math.inf] * (sm_size * sm_size)

    def _to_sm(pt: tuple[float, float, float]) -> tuple[float, float, float]:
        sx = (_dot(pt, l_right) - u_min) / span_u * (sm_size - 1)
        sy = (_dot(pt, l_up) - v_min) / span_v * (sm_size - 1)
        sz = _dot(pt, l_fwd)
        return (sx, sy, sz)

    def _raster_tri_shadow(
        p0: tuple[float, float, float], p1: tuple[float, float, float], p2: tuple[float, float, float]
    ) -> None:
        a, b, c = _to_sm(p0), _to_sm(p1), _to_sm(p2)
        min_x = max(0, int(math.floor(min(a[0], b[0], c[0]))))
        max_x = min(sm_size - 1, int(math.ceil(max(a[0], b[0], c[0]))))
        min_y = max(0, int(math.floor(min(a[1], b[1], c[1]))))
        max_y = min(sm_size - 1, int(math.ceil(max(a[1], b[1], c[1]))))
        denom = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(denom) < 1e-9:
            return
        inv_d = 1.0 / denom
        for py in range(min_y, max_y + 1):
            row = py * sm_size
            for px in range(min_x, max_x + 1):
                w0 = ((b[1] - c[1]) * (px - c[0]) + (c[0] - b[0]) * (py - c[1])) * inv_d
                if w0 < -1e-5:
                    continue
                w1 = ((c[1] - a[1]) * (px - c[0]) + (a[0] - c[0]) * (py - c[1])) * inv_d
                if w1 < -1e-5:
                    continue
                w2 = 1.0 - w0 - w1
                if w2 < -1e-5:
                    continue
                z = w0 * a[2] + w1 * b[2] + w2 * c[2]
                if z < sm_z[row + px]:
                    sm_z[row + px] = z

    for obj, mesh in zip(objects, meshes):
        if obj.get("casts_shadow", True):
            for tri in mesh:
                _raster_tri_shadow(*tri)

    n_pix = width * height
    zbuf = [math.inf] * n_pix
    idbuf = [0] * n_pix
    litbuf = [0.0] * n_pix
    shdbuf = [0] * n_pix
    normbuf: list[tuple[int, int, int]] = [(128, 128, 255)] * n_pix
    colbuf: list[tuple[int, int, int]] = [(242, 238, 230)] * n_pix

    # Track unoccluded pixel sets per object to compute exact occlusion visibility ratio
    unoccluded_counts = [0] * (len(objects) + 1)
    clipped_flags = [False] * (len(objects) + 1)
    depth_sums = [0.0] * (len(objects) + 1)
    vis_counts = [0] * (len(objects) + 1)
    projected_polys: dict[str, list[list[tuple[float, float]]]] = {str(o["id"]): [] for o in objects}

    def _project(pt: tuple[float, float, float]) -> tuple[float, float, float]:
        rel = _sub(pt, eye)
        zc = max(near, _dot(rel, fwd))
        xc = _dot(rel, right)
        yc = _dot(rel, up)
        return (cx + (xc / zc) * f_len, cy - (yc / zc) * f_len, zc)

    def _clip_tri_near(
        v0: tuple[float, float, float],
        v1: tuple[float, float, float],
        v2: tuple[float, float, float],
    ) -> list[tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]]:
        verts = [v0, v1, v2]
        zs = [_dot(_sub(v, eye), fwd) for v in verts]
        inside = [i for i, z in enumerate(zs) if z > near]
        outside = [i for i, z in enumerate(zs) if z <= near]
        if not inside:
            return []
        if len(inside) == 3:
            return [(v0, v1, v2)]

        def lerp(ia: int, ib: int) -> tuple[float, float, float]:
            t = (near + 1e-4 - zs[ia]) / (zs[ib] - zs[ia])
            a, b = verts[ia], verts[ib]
            return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]), a[2] + t * (b[2] - a[2]))

        if len(inside) == 1:
            i0 = inside[0]
            return [(verts[i0], lerp(i0, outside[0]), lerp(i0, outside[1]))]
        i0, i1 = inside
        o0 = outside[0]
        p_a, p_b = lerp(i0, o0), lerp(i1, o0)
        return [(verts[i0], verts[i1], p_b), (verts[i0], p_b, p_a)]

    for obj_idx, (obj, mesh) in enumerate(zip(objects, meshes), 1):
        base_rgb = _parse_hex(str(obj.get("color", "#C8B8A2")))
        obj_seen: set[int] = set()
        oid = str(obj["id"])
        for raw_v0, raw_v1, raw_v2 in mesh:
            clipped_tris = _clip_tri_near(raw_v0, raw_v1, raw_v2)
            if not clipped_tris or len(clipped_tris) > 1 or clipped_tris[0] != (raw_v0, raw_v1, raw_v2):
                clipped_flags[obj_idx] = True
            for v0, v1, v2 in clipped_tris:
                p0, p1, p2 = _project(v0), _project(v1), _project(v2)
                if any(p[0] < 0 or p[0] >= width or p[1] < 0 or p[1] >= height for p in (p0, p1, p2)):
                    clipped_flags[obj_idx] = True

                e1, e2 = _sub(v1, v0), _sub(v2, v0)
                wn_raw = _cross(e1, e2)
                if _norm(wn_raw) <= PARALLEL_TOL:
                    continue
                wn = _unit(wn_raw)
                # Flip normal toward camera if double-sided/inward
                tri_center = _scale(_add(_add(v0, v1), v2), 1.0 / 3.0)
                if _dot(wn, _sub(eye, tri_center)) < 0:
                    wn = _scale(wn, -1.0)
                if render_guides:
                    projected_polys[oid].append([(p0[0], p0[1]), (p1[0], p1[1]), (p2[0], p2[1])])

                ndotl = max(0.0, _dot(wn, l_dir))
                # Camera-space normal for normal map
                cn = (
                    int(max(0, min(255, round((_dot(wn, right) * 0.5 + 0.5) * 255)))),
                    int(max(0, min(255, round((_dot(wn, up) * 0.5 + 0.5) * 255)))),
                    int(max(0, min(255, round((-_dot(wn, fwd) * 0.5 + 0.5) * 255)))),
                )
                shadow_bias = sm_texel * (1.5 + 2.2 * (1.0 - ndotl))
                n_off = sm_texel * 0.65

                min_x = max(0, int(math.floor(min(p0[0], p1[0], p2[0]))))
                max_x = min(width - 1, int(math.ceil(max(p0[0], p1[0], p2[0]))))
                min_y = max(0, int(math.floor(min(p0[1], p1[1], p2[1]))))
                max_y = min(height - 1, int(math.ceil(max(p0[1], p1[1], p2[1]))))
                denom = (p1[1] - p2[1]) * (p0[0] - p2[0]) + (p2[0] - p1[0]) * (p0[1] - p2[1])
                if abs(denom) < 1e-6:
                    continue
                inv_d = 1.0 / denom

                for py in range(min_y, max_y + 1):
                    row = py * width
                    for px in range(min_x, max_x + 1):
                        w0 = ((p1[1] - p2[1]) * (px - p2[0]) + (p2[0] - p1[0]) * (py - p2[1])) * inv_d
                        if w0 < -1e-4:
                            continue
                        w1 = ((p2[1] - p0[1]) * (px - p2[0]) + (p0[0] - p2[0]) * (py - p2[1])) * inv_d
                        if w1 < -1e-4:
                            continue
                        w2 = 1.0 - w0 - w1
                        if w2 < -1e-4:
                            continue
                        idx = row + px
                        obj_seen.add(idx)
                        z = w0 * p0[2] + w1 * p1[2] + w2 * p2[2]
                        if z < zbuf[idx]:
                            zbuf[idx] = z
                            idbuf[idx] = obj_idx
                            # Perspective-corrected world position + normal offset eliminates shadow acne
                            inv_z = w0 / p0[2] + w1 / p1[2] + w2 / p2[2]
                            b0, b1, b2 = (w0 / p0[2]) / inv_z, (w1 / p1[2]) / inv_z, (w2 / p2[2]) / inv_z
                            wx = b0 * v0[0] + b1 * v1[0] + b2 * v2[0] + wn[0] * n_off
                            wy = b0 * v0[1] + b1 * v1[1] + b2 * v2[1] + wn[1] * n_off
                            wz = b0 * v0[2] + b1 * v1[2] + b2 * v2[2] + wn[2] * n_off
                            smx, smy, smz = _to_sm((wx, wy, wz))
                            in_shadow = 0
                            if ndotl > 0.02 and 0.0 <= smx <= sm_size - 1 and 0.0 <= smy <= sm_size - 1:
                                ix, iy = int(round(smx)), int(round(smy))
                                if smz > sm_z[iy * sm_size + ix] + shadow_bias:
                                    in_shadow = 1
                            direct = 0.0 if in_shadow else ndotl
                            shade = min(1.0, ambient + (1.0 - ambient) * direct)
                            litbuf[idx] = shade
                            shdbuf[idx] = in_shadow
                            normbuf[idx] = cn
                            colbuf[idx] = (
                                int(round(base_rgb[0] * shade)),
                                int(round(base_rgb[1] * shade)),
                                int(round(base_rgb[2] * shade)),
                            )
        unoccluded_counts[obj_idx] = len(obj_seen)

    # Aggregate visible pixel metrics per object
    focal_xs: list[int] = []
    focal_ys: list[int] = []
    focal_ids = {i for i, o in enumerate(objects, 1) if str(o.get("role", "prop")) == "focal"}
    ground_ids = {i for i, o in enumerate(objects, 1) if str(o.get("role", "prop")) == "ground"}
    focal_touch_pairs: set[tuple[int, int]] = set()

    for py in range(height):
        row = py * width
        for px in range(width):
            oid_num = idbuf[row + px]
            if oid_num > 0:
                vis_counts[oid_num] += 1
                depth_sums[oid_num] += zbuf[row + px]
                if oid_num in focal_ids:
                    focal_xs.append(px)
                    focal_ys.append(py)
                    if px + 1 < width:
                        nb = idbuf[row + px + 1]
                        if nb in focal_ids and nb != oid_num:
                            focal_touch_pairs.add((min(oid_num, nb), max(oid_num, nb)))

    per_object: dict[str, dict[str, Any]] = {}
    depth_order: list[tuple[float, str]] = []
    for idx, obj in enumerate(objects, 1):
        oid = str(obj["id"])
        vis = vis_counts[idx]
        unocc = unoccluded_counts[idx]
        mean_z = (depth_sums[idx] / vis) if vis > 0 else math.inf
        vis_ratio = (vis / unocc) if unocc > 0 else 0.0
        per_object[oid] = {
            "role": str(obj.get("role", "prop")),
            "frame_area_frac": round(vis / n_pix, 5),
            "visibility_ratio": round(vis_ratio, 4),
            "mean_depth": round(mean_z, 4) if math.isfinite(mean_z) else None,
            "clipped": clipped_flags[idx] and str(obj.get("role", "prop")) != "ground",
        }
        if vis > 0:
            depth_order.append((mean_z, oid))
    # Back-to-front painter's compositing order (largest depth first)
    depth_order.sort(key=lambda pair: -pair[0])

    focal_pix = (
        sum(vis_counts[i] for i in focal_ids)
        if focal_ids
        else sum(vis_counts[i] for i in range(1, len(objects) + 1) if i not in ground_ids)
    )
    quiet_pix = sum(1 for oid_num in idbuf if oid_num == 0 or oid_num in ground_ids)
    focal_cov = focal_pix / n_pix
    quiet_ratio = quiet_pix / n_pix
    if focal_xs:
        fcx = (sum(focal_xs) / len(focal_xs)) / width
        fcy = (sum(focal_ys) / len(focal_ys)) / height
    else:
        fcx, fcy = 0.5, 0.5
    thirds_pts = ((1 / 3, 1 / 3), (2 / 3, 1 / 3), (1 / 3, 2 / 3), (2 / 3, 2 / 3))
    thirds_dist = min(math.hypot(fcx - tx, fcy - ty) for tx, ty in thirds_pts)

    focal_vis_values = [per_object[str(objects[i - 1]["id"])]["visibility_ratio"] for i in focal_ids]
    min_focal_vis = min(focal_vis_values) if focal_vis_values else 1.0
    clipped_focals = [str(objects[i - 1]["id"]) for i in focal_ids if per_object[str(objects[i - 1]["id"])]["clipped"]]
    merged_focal_names = [[str(objects[a - 1]["id"]), str(objects[b - 1]["id"])] for a, b in sorted(focal_touch_pairs)]

    # Transparent, interpretable composition score in [0, 100]
    cov_score = max(0.0, 1.0 - abs(focal_cov - 0.22) / 0.22) * 30.0
    vis_score = min_focal_vis * 30.0
    quiet_score = max(0.0, 1.0 - abs(quiet_ratio - 0.62) / 0.38) * 15.0
    thirds_score = max(0.0, 1.0 - thirds_dist / 0.45) * 15.0
    clip_penalty = 15.0 * len(clipped_focals)
    merge_penalty = 5.0 * len(merged_focal_names)
    score = max(
        0.0, min(100.0, cov_score + vis_score + quiet_score + thirds_score + 10.0 - clip_penalty - merge_penalty)
    )

    preview = Image.new("RGB", (width, height))
    preview.putdata(colbuf)

    out: dict[str, Any] = {
        "id": str(cam["id"]),
        "eye": list(eye),
        "target": list(target),
        "fov_deg": fov_deg,
        "composition_score": round(score, 2),
        "focal_coverage": round(focal_cov, 4),
        "min_focal_visibility": round(min_focal_vis, 4),
        "quiet_space_ratio": round(quiet_ratio, 4),
        "focal_centroid_norm": [round(fcx, 4), round(fcy, 4)],
        "rule_of_thirds_distance": round(thirds_dist, 4),
        "clipped_focals": clipped_focals,
        "merged_focal_silhouettes": merged_focal_names,
        "occlusion_order_back_to_front": [oid for _, oid in depth_order],
        "objects": per_object,
        "_preview": preview,
    }
    if render_guides:
        out["_zbuf"] = zbuf
        out["_idbuf"] = idbuf
        out["_litbuf"] = litbuf
        out["_shdbuf"] = shdbuf
        out["_normbuf"] = normbuf
        out["_polys"] = projected_polys
    return out


def _write_guides(
    view: dict[str, Any],
    objects: list[dict[str, Any]],
    width: int,
    height: int,
    out_dir: Path,
) -> dict[str, str]:
    """Emit pixel-aligned 2D light, shadow, part-ID, depth, normal PNGs and occlusion-ordered SVG."""
    out_dir.mkdir(parents=True, exist_ok=True)
    files: dict[str, str] = {}

    preview_path = out_dir / "study_render.png"
    view["_preview"].save(preview_path, format="PNG")
    files["study_render"] = str(preview_path)

    # 1. Grayscale direct+ambient light guide
    lit_img = Image.new("L", (width, height))
    lit_img.putdata([int(max(0, min(255, round(v * 255.0)))) for v in view["_litbuf"]])
    light_path = out_dir / "light_guide.png"
    lit_img.save(light_path, format="PNG")
    files["light_guide"] = str(light_path)

    # 2. Binary cast-shadow mask (white = shadow receiver, black = lit)
    shd_img = Image.new("L", (width, height))
    shd_img.putdata([255 if s else 0 for s in view["_shdbuf"]])
    shd_path = out_dir / "shadow_mask.png"
    shd_img.save(shd_path, format="PNG")
    files["shadow_mask"] = str(shd_path)

    # 3. Part-ID flat mask + legend JSON
    id_colors = {i: _distinct_id_color(i) for i in range(1, len(objects) + 1)}
    pid_img = Image.new("RGB", (width, height))
    pid_img.putdata([(0, 0, 0) if oid == 0 else id_colors[oid] for oid in view["_idbuf"]])
    pid_path = out_dir / "part_id.png"
    pid_img.save(pid_path, format="PNG")
    files["part_id"] = str(pid_path)

    legend = {
        str(obj["id"]): {
            "rgb": list(id_colors[i]),
            "hex": "#{:02x}{:02x}{:02x}".format(*id_colors[i]),
            "role": str(obj.get("role", "prop")),
        }
        for i, obj in enumerate(objects, 1)
    }
    legend_path = out_dir / "part_id_legend.json"
    legend_path.write_text(json.dumps(legend, indent=2) + "\n", encoding="utf-8")
    files["part_id_legend"] = str(legend_path)

    # 4. Normalized camera depth map (near = bright 255, far = dark 24, background = 0)
    finite_z = [z for z in view["_zbuf"] if math.isfinite(z)]
    z_min = min(finite_z) if finite_z else 0.1
    z_max = max(finite_z) if finite_z else 10.0
    z_span = max(z_max - z_min, 1e-4)
    depth_img = Image.new("L", (width, height))
    depth_img.putdata(
        [0 if not math.isfinite(z) else int(round(255.0 - ((z - z_min) / z_span) * 231.0)) for z in view["_zbuf"]]
    )
    depth_path = out_dir / "depth_guide.png"
    depth_img.save(depth_path, format="PNG")
    files["depth_guide"] = str(depth_path)

    # 5. Camera-space normal map
    norm_img = Image.new("RGB", (width, height))
    norm_img.putdata(view["_normbuf"])
    norm_path = out_dir / "normal_guide.png"
    norm_img.save(norm_path, format="PNG")
    files["normal_guide"] = str(norm_path)

    # 6. Occlusion-ordered SVG vector contours
    obj_by_id = {str(o["id"]): o for o in objects}
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">',
        f'  <rect width="{width}" height="{height}" fill="#f2eee6" data-role="backdrop"/>',
    ]
    for oid in view["occlusion_order_back_to_front"]:
        obj = obj_by_id[oid]
        fill = str(obj.get("color", "#c8b8a2"))
        role = str(obj.get("role", "prop"))
        lines.append(
            f'  <g id="{oid}" data-role="{role}" fill="{fill}" stroke="#1b1611" stroke-width="0.75" stroke-linejoin="round">'
        )
        for poly in view["_polys"].get(oid, []):
            pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in poly)
            lines.append(f'    <polygon points="{pts}"/>')
        lines.append("  </g>")
    lines.append("</svg>")
    svg_path = out_dir / "contours.svg"
    svg_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    files["contours_svg"] = str(svg_path)
    return files


def solve_scene(
    scene_spec: dict[str, Any],
    *,
    out_dir: str | Path | None = None,
    camera_id: str | None = None,
    study_scale: float = 0.5,
) -> dict[str, Any]:
    """Evaluate scene viewpoints, occlusion order, optional IK/clearances, and emit 2D guides."""
    objects = scene_spec.get("objects", [])
    if not objects:
        raise ValueError("Scene requires a non-empty 'objects' list")
    canvas = scene_spec.get("canvas", [640, 400])
    full_w, full_h = int(canvas[0]), int(canvas[1])
    if full_w < 32 or full_h < 32 or full_w > 4096 or full_h > 4096:
        raise ValueError(f"Canvas dimensions must be within [32, 4096], got {canvas!r}")

    study_w = max(120, min(360, int(round(full_w * study_scale))))
    study_h = max(80, min(240, int(round(full_h * study_scale))))

    light_spec = scene_spec.get("light", {})
    light_dir = _vec(light_spec.get("direction", [0.6, -0.5, 0.85]), 3, "light.direction")
    ambient = max(0.0, min(0.95, _num(light_spec.get("ambient", 0.25), "light.ambient")))

    meshes = [_mesh_for_object(obj) for obj in objects]
    cameras = scene_spec.get("cameras") or _auto_six_cameras(objects)

    # Evaluate every camera at fast study resolution
    evaluated = [
        _rasterize_view(objects, meshes, cam, light_dir, ambient, study_w, study_h, render_guides=False)
        for cam in cameras
    ]
    ranked = sorted(evaluated, key=lambda v: -v["composition_score"])
    selected = next((v for v in evaluated if v["id"] == camera_id), None) if camera_id else ranked[0]
    if selected is None:
        raise ValueError(f"Camera id '{camera_id}' not found in scene cameras")

    # Optional automatic rigid-body clearance audit for box primitives
    rigid_boxes = [
        o for o in objects if str(o.get("kind", "box")).lower() in ("box", "slab") and o.get("role") != "ground"
    ]
    clearance_report = check_scene_clearances(rigid_boxes) if len(rigid_boxes) >= 2 else None

    guide_files: dict[str, str] = {}
    sheet_path: str | None = None
    if out_dir is not None:
        out_p = Path(out_dir)
        out_p.mkdir(parents=True, exist_ok=True)
        # Assemble labeled viewpoints contact sheet
        cols = min(3, len(evaluated))
        rows = math.ceil(len(evaluated) / cols)
        pad, label_h = 12, 34
        sheet = Image.new(
            "RGB", (cols * study_w + (cols + 1) * pad, rows * (study_h + label_h) + (rows + 1) * pad), (242, 239, 233)
        )
        draw = ImageDraw.Draw(sheet)
        font = _load_font(13)
        for idx, v in enumerate(evaluated):
            r, c = divmod(idx, cols)
            x0 = pad + c * (study_w + pad)
            y0 = pad + r * (study_h + label_h + pad)
            sheet.paste(v["_preview"], (x0, y0))
            caption = f"{v['id']} | S={v['composition_score']:.0f} cov={v['focal_coverage'] * 100:.0f}% vis={v['min_focal_visibility'] * 100:.0f}%"
            draw.text((x0 + 2, y0 + study_h + 6), caption, fill=(24, 22, 19), font=font)
        sheet_file = out_p / "viewpoints_sheet.png"
        sheet.save(sheet_file, format="PNG")
        sheet_path = str(sheet_file)

        # Render full-resolution guides for selected camera
        sel_cam = next(c for c in cameras if str(c["id"]) == selected["id"])
        full_view = _rasterize_view(objects, meshes, sel_cam, light_dir, ambient, full_w, full_h, render_guides=True)
        guide_files = _write_guides(full_view, objects, full_w, full_h, out_p / "guides")

    clean_views = [{k: val for k, val in v.items() if not k.startswith("_")} for v in evaluated]
    return {
        "ok": True,
        "schema": CONVENTIONS["schema"],
        "canvas": [full_w, full_h],
        "recommended_camera": ranked[0]["id"],
        "selected_camera": selected["id"],
        "viewpoints": clean_views,
        "viewpoints_sheet": sheet_path,
        "guides": guide_files,
        "clearance_audit": clearance_report,
    }


def run_solve(
    spec: dict[str, Any], *, mode: str = "auto", out_dir: str | Path | None = None, camera: str | None = None
) -> dict[str, Any]:
    """Unified dispatcher for ``dstack_cli.py solve``."""
    resolved = mode
    if resolved == "auto":
        if "objects" in spec:
            resolved = "scene"
        elif "masses" in spec:
            resolved = "stability"
        elif "boxes" in spec:
            resolved = "clearances"
        elif "obstacles" in spec or "slabs" in spec:
            resolved = "box"
        elif "lengths" in spec and len(spec["lengths"]) > 2:
            resolved = "fabrik"
        elif "lengths" in spec and "root" in spec:
            resolved = "ik"
        elif any(k in spec for k in ("two_bone", "fabrik", "box", "stability", "scene")):
            resolved = "bundle"
        else:
            raise ValueError(
                "Could not infer solve mode from spec JSON; pass --mode ik|fabrik|box|clearances|stability|scene|bundle"
            )

    if resolved == "ik":
        return solve_two_bone_ik(spec)
    if resolved == "fabrik":
        return solve_fabrik_ik(spec)
    if resolved == "box":
        return solve_box_clearance(spec)
    if resolved == "clearances":
        return check_scene_clearances(spec["boxes"], tangency_tol=_num(spec.get("tangency_tol", 0.02)))
    if resolved == "stability":
        return check_stability(spec)
    if resolved == "scene":
        return solve_scene(spec, out_dir=out_dir, camera_id=camera)
    if resolved == "bundle":
        out: dict[str, Any] = {"ok": True, "schema": CONVENTIONS["schema"], "conventions": CONVENTIONS}
        if "two_bone" in spec:
            out["two_bone"] = {k: solve_two_bone_ik(v) for k, v in spec["two_bone"].items()}
        if "fabrik" in spec:
            out["fabrik"] = {k: solve_fabrik_ik(v) for k, v in spec["fabrik"].items()}
        if "box" in spec:
            out["box"] = {k: solve_box_clearance(v) for k, v in spec["box"].items()}
        if "stability" in spec:
            out["stability"] = check_stability(spec["stability"])
        if "scene" in spec:
            out["scene"] = solve_scene(spec["scene"], out_dir=out_dir, camera_id=camera)
        return out
    raise ValueError(f"Unsupported solve mode: {resolved!r}")
