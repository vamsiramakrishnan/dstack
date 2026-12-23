"""Live Director's Workbench: typed JSON-Pointer params, movable layers, spatial pins & immutable versions.

Pure Python 3.12 stdlib (``http.server``) + Pillow (zero Node build, zero 10 MB font bloat).

Supports:
- Static PNG / layered artwork, native scripts, ``dstack.dag/v1`` pipelines, and interactive HTML/3D stages.
- Safe RFC-6901 JSON-Pointer parameter bindings (strictly rejects undeclared or out-of-bounds writes).
- Optimistic concurrency (``expectedRevision``) on ``workbench patch`` so agent edits never clobber
  unsaved human layer adjustments.
- Spatial point/rectangle pin annotations (0..1 normalized coordinates) that automatically freeze both
  an annotated context snapshot PNG AND a lossless 1:1 region crop PNG for ``review-sheet --from-feedback``.
- Authenticated loopback HTTP server (``127.0.0.1``, bearer token stripped from URL fragment) PLUS
  zero-server standalone HTML export (``export-html``) for remote/offline review.
- Portable PNG and source bundle export with ``evidence.json`` SHA-256 receipts and ``RERUN.md``.
"""

from __future__ import annotations

import base64
import hashlib
import json
import mimetypes
import re
import secrets
import shutil
import subprocess
import tempfile
import threading
from datetime import UTC, datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from PIL import Image, ImageDraw

from .common import _load_font, _parse_hex, _to_rgb
from .dag import run_dag
from .workbench_ui import render_workbench_html

SCHEMA_VERSION = "dstack.workbench/v1"
_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def _utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _safe_inside(root: Path, rel: str) -> Path:
    if not rel or rel.startswith("/") or "\\" in rel or ".." in rel.split("/"):
        raise ValueError(f"Path must be relative and stay inside workbench root: {rel!r}")
    root_res = root.resolve()
    target = (root_res / rel).resolve()
    if not target.is_relative_to(root_res):
        raise ValueError(f"Path escapes workbench root: {rel!r}")
    return target


def _bring_inside(root: Path, name: str) -> str:
    """Return ``name`` as a path inside the workbench, and copy the file in if it lives elsewhere."""
    given = Path(name)
    if not given.is_absolute() and (root / given).is_file():
        return name
    if not given.is_file():
        raise FileNotFoundError(f"No file {name} in {root} or in {Path.cwd()}.")
    source = given.resolve()
    if source.is_relative_to(root):
        return source.relative_to(root).as_posix()
    kept = root / source.name
    if kept.exists() and kept.read_bytes() != source.read_bytes():
        raise ValueError(f"{kept} already exists and differs from {name}. Rename one of them.")
    shutil.copy2(source, kept)
    return source.name


def _pointer_parts(pointer: str) -> list[str]:
    if not pointer.startswith("/") or pointer == "/":
        raise ValueError(f"Unsafe or root JSON Pointer: {pointer!r}")
    parts = [p.replace("~1", "/").replace("~0", "~") for p in pointer[1:].split("/")]
    if any(p in ("", "__proto__", "constructor", "prototype") for p in parts):
        raise ValueError(f"Unsafe JSON Pointer segment in {pointer!r}")
    return parts


def _get_pointer(doc: dict[str, Any], pointer: str) -> Any:
    cur: Any = doc
    for part in _pointer_parts(pointer):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def _set_pointer(doc: dict[str, Any], pointer: str, value: Any) -> None:
    parts = _pointer_parts(pointer)
    cur: Any = doc
    for part in parts[:-1]:
        if part not in cur or not isinstance(cur[part], dict):
            cur[part] = {}
        cur = cur[part]
    cur[parts[-1]] = value


def _validate_binding_value(binding: dict[str, Any], value: Any) -> Any:
    btype = binding["type"]
    if btype == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"Binding '{binding['id']}' expects a number, got {value!r}")
        if "min" in binding and value < binding["min"]:
            raise ValueError(f"Binding '{binding['id']}' value {value} < min {binding['min']}")
        if "max" in binding and value > binding["max"]:
            raise ValueError(f"Binding '{binding['id']}' value {value} > max {binding['max']}")
        return value
    if btype == "color":
        if not isinstance(value, str) or not _HEX_RE.match(value.strip()):
            raise ValueError(f"Binding '{binding['id']}' expects #RRGGBB hex color, got {value!r}")
        return value.strip()
    if btype == "boolean":
        if not isinstance(value, bool):
            raise ValueError(f"Binding '{binding['id']}' expects boolean, got {value!r}")
        return value
    if btype == "enum":
        choices = binding.get("choices", [])
        if value not in choices:
            raise ValueError(f"Binding '{binding['id']}' value {value!r} not in {choices!r}")
        return value
    if btype == "text":
        if not isinstance(value, str):
            raise ValueError(f"Binding '{binding['id']}' expects text string, got {value!r}")
        return value
    raise ValueError(f"Unsupported binding type {btype!r}")


def _infer_bindings(params: dict[str, Any], params_file: str, prefix: str = "") -> list[dict[str, Any]]:
    bindings: list[dict[str, Any]] = []
    for key, val in params.items():
        ptr = f"{prefix}/{key}"
        bid = ptr.strip("/").replace("/", "_")
        if isinstance(val, dict):
            bindings.extend(_infer_bindings(val, params_file, prefix=ptr))
        elif isinstance(val, bool):
            bindings.append({"id": bid, "label": key, "file": params_file, "pointer": ptr, "type": "boolean"})
        elif isinstance(val, (int, float)):
            bindings.append({"id": bid, "label": key, "file": params_file, "pointer": ptr, "type": "number"})
        elif isinstance(val, str):
            btype = "color" if _HEX_RE.match(val.strip()) else "text"
            bindings.append({"id": bid, "label": key, "file": params_file, "pointer": ptr, "type": btype})
    return bindings


def _load_manifest(root: Path) -> dict[str, Any]:
    mf = root / "workbench.json"
    if not mf.is_file():
        raise FileNotFoundError(f"Workbench not initialized (missing {mf}); run 'workbench init' first.")
    data = json.loads(mf.read_text(encoding="utf-8"))
    if data.get("schema") != SCHEMA_VERSION:
        raise ValueError(f"Unexpected workbench schema: {data.get('schema')!r}")
    return data


def _load_edits(root: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    ef = _safe_inside(root, manifest["editsFile"])
    return json.loads(ef.read_text(encoding="utf-8"))


def _save_edits(root: Path, manifest: dict[str, Any], edits: dict[str, Any]) -> None:
    ef = _safe_inside(root, manifest["editsFile"])
    ef.write_text(json.dumps(edits, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _notes_path(root: Path) -> Path:
    return root / ".workbench" / "notes.json"


def _versions_path(root: Path) -> Path:
    return root / ".workbench" / "versions.json"


def _load_notes(root: Path) -> list[dict[str, Any]]:
    p = _notes_path(root)
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else []


def _save_notes(root: Path, notes: list[dict[str, Any]]) -> None:
    p = _notes_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(notes, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _load_versions(root: Path) -> list[dict[str, Any]]:
    p = _versions_path(root)
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else []


def _save_versions(root: Path, versions: list[dict[str, Any]]) -> None:
    p = _versions_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(versions, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _compose_layers(
    root: Path,
    manifest: dict[str, Any],
    edits: dict[str, Any],
    base_image: Path,
    out_png: Path,
) -> Path:
    """Composite locked base + movable RGBA image layers + managed text layers cleanly in Pillow."""
    with Image.open(base_image) as im:
        canvas = im.convert("RGBA")
    draw = ImageDraw.Draw(canvas)
    for layer in edits.get("layers", []):
        if layer.get("locked") or layer.get("visible") is False:
            continue
        kind = layer.get("kind")
        if kind == "image" and layer.get("asset"):
            asset_p = _safe_inside(root, str(layer["asset"]))
            if asset_p.is_file():
                with Image.open(asset_p) as lim:
                    rgba = lim.convert("RGBA")
                w = int(layer.get("width") or rgba.width)
                h = int(layer.get("height") or rgba.height)
                if (w, h) != rgba.size:
                    rgba = rgba.resize((max(1, w), max(1, h)), Image.Resampling.LANCZOS)
                canvas.alpha_composite(rgba, (int(layer.get("x", 0)), int(layer.get("y", 0))))
        elif kind == "text" and layer.get("text"):
            font = _load_font(int(layer.get("fontSize", 24)))
            rgb = _parse_hex(str(layer.get("color", "#1b1611")))
            draw.text((int(layer.get("x", 0)), int(layer.get("y", 0))), str(layer["text"]), fill=(*rgb, 255), font=font)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png, format="PNG", compress_level=3)
    return out_png


def workbench_init(
    root_dir: str | Path,
    *,
    image: str | None = None,
    html: str | None = None,
    dag_export: str | None = None,
    title: str | None = None,
    params_file: str | None = None,
    layers: list[str] | None = None,
    renderer_cmd: list[str] | None = None,
) -> dict[str, Any]:
    """Initialize a Director's Workbench after native artwork selection (respecting stage boundary)."""
    root = Path(root_dir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    wb_dir = root / ".workbench"
    (wb_dir / "versions").mkdir(parents=True, exist_ok=True)
    (wb_dir / "snapshots").mkdir(parents=True, exist_ok=True)

    if image is not None:
        image = _bring_inside(root, image)
    if params_file is not None:
        params_file = _bring_inside(root, params_file)

    kind = "image"
    base_png: Path | None = None
    html_rel: str | None = None
    renderer: dict[str, Any] = {"kind": "image"}

    if dag_export is not None:
        kind = "dag"
        dag_res = run_dag(root, exports=[dag_export])
        art = dag_res["exports"][dag_export]
        base_png = Path(art["path"])
        renderer = {"kind": "dag", "export": dag_export}
    elif html is not None:
        kind = "html"
        html_p = _safe_inside(root, html)
        if not html_p.is_file():
            raise FileNotFoundError(f"HTML file not found: {html_p}")
        html_rel = html
        renderer = {"kind": "html", "entry": html}
        if image is not None:
            base_png = _safe_inside(root, image)
    elif image is not None:
        base_png = _safe_inside(root, image)
        if renderer_cmd:
            kind = "native"
            renderer = {"kind": "native", "program": renderer_cmd[0], "args": renderer_cmd[1:], "initialImage": image}
        else:
            renderer = {"kind": "image", "initialImage": image}
    else:
        raise ValueError("Provide --image <rel.png>, --html <rel.html>, or --dag-export <name>")

    width, height = 1440, 900
    if base_png is not None and base_png.is_file():
        with Image.open(base_png) as im:
            width, height = im.size

    bindings: list[dict[str, Any]] = []
    if params_file is not None:
        p_abs = _safe_inside(root, params_file)
        pdata = json.loads(p_abs.read_text(encoding="utf-8"))
        if not isinstance(pdata, dict):
            raise ValueError("params file must be a JSON object")
        bindings = _infer_bindings(pdata, params_file)

    layer_list: list[dict[str, Any]] = [
        {
            "id": "base",
            "kind": "base",
            "locked": True,
            "visible": True,
            "x": 0,
            "y": 0,
            "width": width,
            "height": height,
        }
    ]
    for raw_l in layers or ():
        if ":" not in raw_l:
            raise ValueError(f"Layer spec must be ID:relative_path, got {raw_l!r}")
        lid, lrel = raw_l.split(":", 1)
        lrel = _bring_inside(root, lrel.strip())
        lpath = _safe_inside(root, lrel)
        with Image.open(lpath) as lim:
            lw, lh = lim.size
        layer_list.append(
            {
                "id": lid.strip(),
                "kind": "image",
                "locked": False,
                "visible": True,
                "asset": lrel,
                "x": 0,
                "y": 0,
                "width": lw,
                "height": lh,
            }
        )

    manifest = {
        "schema": SCHEMA_VERSION,
        "id": root.name,
        "title": title or root.name,
        "kind": kind,
        "canvas": {"width": width, "height": height},
        "renderer": renderer,
        "htmlEntry": html_rel,
        "paramsFile": params_file,
        "editsFile": "workbench.edits.json",
        "bindings": bindings,
        "created_at": _utc_now(),
    }
    (root / "workbench.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    edits = {"schema": "dstack.workbench-edits/v1", "revision": 1, "layers": layer_list}
    _save_edits(root, manifest, edits)

    # Seed immutable version v001
    v_id = "v001"
    v_dir = wb_dir / "versions" / v_id
    v_dir.mkdir(parents=True, exist_ok=True)
    art_png = v_dir / "artwork.png"
    if base_png is not None and base_png.is_file():
        _compose_layers(root, manifest, edits, base_png, art_png)
    else:
        placeholder = Image.new("RGB", (width, height), (244, 240, 232))
        placeholder.save(art_png, format="PNG")

    ver_rec = {
        "id": v_id,
        "created_at": _utc_now(),
        "revision": edits["revision"],
        "artwork": f".workbench/versions/{v_id}/artwork.png",
        "sha256": _sha256_file(art_png),
        "width": width,
        "height": height,
    }
    _save_versions(root, [ver_rec])
    _save_notes(root, [])
    return {
        "ok": True,
        "schema": SCHEMA_VERSION,
        "root": str(root),
        "kind": kind,
        "canvas": manifest["canvas"],
        "bindings_count": len(bindings),
        "layers_count": len(layer_list),
        "version": ver_rec,
    }


def workbench_render(
    root_dir: str | Path,
    *,
    params_override: dict[str, Any] | None = None,
    edits_override: dict[str, Any] | None = None,
    expected_revision: int | None = None,
) -> dict[str, Any]:
    """Apply validated param/layer edits, run native/DAG renderer if configured, and publish an immutable version."""
    root = Path(root_dir).resolve()
    manifest = _load_manifest(root)
    edits = _load_edits(root, manifest)

    if expected_revision is not None and int(edits.get("revision", 0)) != int(expected_revision):
        raise ValueError(
            f"Revision conflict: expectedRevision={expected_revision}, current={edits.get('revision', 0)}. Inspect latest state before patching."
        )

    # Strictly validate every parameter update against declared JSON-Pointer bindings
    if params_override is not None and manifest.get("paramsFile"):
        p_path = _safe_inside(root, manifest["paramsFile"])
        current_params = json.loads(p_path.read_text(encoding="utf-8"))
        for binding in manifest.get("bindings", []):
            new_val = _get_pointer(params_override, binding["pointer"])
            if new_val is not None:
                validated_val = _validate_binding_value(binding, new_val)
                _set_pointer(current_params, binding["pointer"], validated_val)
        p_path.write_text(json.dumps(current_params, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    if edits_override is not None:
        new_layers = edits_override.get("layers", edits["layers"])
        # Preserve locked base layer identity at index 0
        if not new_layers or not new_layers[0].get("locked"):
            raise ValueError("Layer 0 must remain the locked base layer")
        edits["layers"] = new_layers

    edits["revision"] = int(edits.get("revision", 0)) + 1

    versions = _load_versions(root)
    next_num = len(versions) + 1
    v_id = f"v{next_num:03d}"
    v_dir = root / ".workbench" / "versions" / v_id
    v_dir.mkdir(parents=True, exist_ok=True)
    out_png = v_dir / "artwork.png"

    renderer = manifest["renderer"]
    rkind = renderer["kind"]
    with tempfile.TemporaryDirectory(prefix="dstack_wb_render_") as tmp:
        tmp_p = Path(tmp)
        if rkind == "dag":
            dag_res = run_dag(root, exports=[renderer["export"]])
            base_png = Path(dag_res["exports"][renderer["export"]]["path"])
        elif rkind == "native":
            raw_out = tmp_p / "base.png"
            params_abs = _safe_inside(root, manifest["paramsFile"]) if manifest.get("paramsFile") else None
            argv = [renderer["program"]]
            for tok in renderer.get("args", []):
                if tok == "{params}":
                    argv.append(str(params_abs))
                elif tok == "{outputDir}":
                    argv.append(str(tmp_p))
                elif tok == "{output:preview}":
                    argv.append(str(raw_out))
                else:
                    argv.append(str(tok))
            proc = subprocess.run(argv, cwd=str(root), capture_output=True, text=True, timeout=120)
            if proc.returncode != 0 or not raw_out.is_file():
                raise RuntimeError(
                    f"Native renderer failed (exit {proc.returncode}): {proc.stderr.strip() or proc.stdout.strip()}"
                )
            base_png = raw_out
        else:
            init_img = renderer.get("initialImage")
            if init_img:
                base_png = _safe_inside(root, init_img)
            else:
                base_png = root / versions[-1]["artwork"]

        _compose_layers(root, manifest, edits, base_png, out_png)

    with Image.open(out_png) as im:
        w, h = im.size
    ver_rec = {
        "id": v_id,
        "created_at": _utc_now(),
        "revision": edits["revision"],
        "artwork": f".workbench/versions/{v_id}/artwork.png",
        "sha256": _sha256_file(out_png),
        "width": w,
        "height": h,
    }
    _save_edits(root, manifest, edits)
    versions.append(ver_rec)
    _save_versions(root, versions)
    return {"ok": True, "schema": SCHEMA_VERSION, "version": ver_rec, "revision": edits["revision"]}


def workbench_patch(root_dir: str | Path, patch_spec: dict[str, Any]) -> dict[str, Any]:
    """Apply an agent patch guarded by optimistic ``expectedRevision`` and publish a new version."""
    if "expectedRevision" not in patch_spec:
        raise ValueError("Patch JSON must include 'expectedRevision' to prevent overwriting unsaved user edits")
    return workbench_render(
        root_dir,
        params_override=patch_spec.get("params"),
        edits_override=patch_spec.get("edits"),
        expected_revision=int(patch_spec["expectedRevision"]),
    )


def workbench_add_note(
    root_dir: str | Path,
    *,
    kind: str,
    x: float,
    y: float,
    note: str,
    w: float | None = None,
    h: float | None = None,
    version: str | None = None,
    viewport: str | None = None,
    t_sec: float | None = None,
) -> dict[str, Any]:
    """Save a spatial/temporal note and freeze both an annotated snapshot PNG and a 1:1 region crop PNG."""
    if kind not in ("point", "rect"):
        raise ValueError(f"Note kind must be 'point' or 'rect', got {kind!r}")
    if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0):
        raise ValueError("Normalized coordinates x, y must be in [0, 1]")
    if not note.strip():
        raise ValueError("Note text cannot be empty")
    root = Path(root_dir).resolve()
    versions = _load_versions(root)
    if not versions:
        raise ValueError("No rendered versions found in workbench")
    ver = next((v for v in versions if v["id"] == version), None) if version else versions[-1]
    if ver is None:
        raise ValueError(f"Version {version!r} not found")

    notes = _load_notes(root)
    nid = f"N{len(notes) + 1:02d}"
    art_path = root / ver["artwork"]
    snap_dir = root / ".workbench" / "snapshots"
    snap_dir.mkdir(parents=True, exist_ok=True)
    snap_png = snap_dir / f"{nid}_{ver['id']}_context.png"
    crop_png = snap_dir / f"{nid}_{ver['id']}_crop.png"

    with Image.open(art_path) as im:
        rgb = _to_rgb(im)
        iw, ih = rgb.size
        annotated = rgb.copy()
        draw = ImageDraw.Draw(annotated)
        if kind == "rect":
            bw = max(0.01, min(1.0 - x, float(w or 0.15)))
            bh = max(0.01, min(1.0 - y, float(h or 0.15)))
            x0, y0 = int(round(x * iw)), int(round(y * ih))
            x1, y1 = int(round((x + bw) * iw)), int(round((y + bh) * ih))
            draw.rectangle([x0, y0, x1, y1], outline=(200, 75, 49), width=3)
            crop_box = (max(0, x0 - 16), max(0, y0 - 16), min(iw, x1 + 16), min(ih, y1 + 16))
        else:
            bw, bh = None, None
            cx, cy = int(round(x * iw)), int(round(y * ih))
            r = max(10, min(iw, ih) // 45)
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(200, 75, 49), width=3)
            half = max(64, min(iw, ih) // 8)
            crop_box = (max(0, cx - half), max(0, cy - half), min(iw, cx + half), min(ih, cy + half))
        annotated.save(snap_png, format="PNG", compress_level=3)
        rgb.crop(crop_box).save(crop_png, format="PNG", compress_level=3)

    rec: dict[str, Any] = {
        "id": nid,
        "version": ver["id"],
        "kind": kind,
        "x": round(float(x), 5),
        "y": round(float(y), 5),
        "note": note.strip(),
        "viewport": viewport,
        "t_sec": t_sec,
        "status": "pending",
        "handled_version": None,
        "snapshot_png": str(snap_png.relative_to(root).as_posix()),
        "crop_png": str(crop_png.relative_to(root).as_posix()),
        "image_size": [iw, ih],
        "created_at": _utc_now(),
    }
    if kind == "rect":
        rec["w"] = round(float(bw), 5)
        rec["h"] = round(float(bh), 5)
    notes.append(rec)
    _save_notes(root, notes)
    return {"ok": True, "note": rec, "notes": notes}


def workbench_feedback(root_dir: str | Path, *, pending_only: bool = True) -> dict[str, Any]:
    """Return spatial feedback notes with snapshot & 1:1 crop paths (feeds directly into review-sheet)."""
    root = Path(root_dir).resolve()
    manifest = _load_manifest(root)
    notes = _load_notes(root)
    filtered = [n for n in notes if n.get("status") != "handled"] if pending_only else notes
    return {
        "ok": True,
        "schema": SCHEMA_VERSION,
        "artwork_id": manifest["id"],
        "pending_only": pending_only,
        "count": len(filtered),
        "notes": filtered,
    }


def workbench_handled(root_dir: str | Path, *, ids: list[str], version: str) -> dict[str, Any]:
    """Mark spatial notes handled ONLY against a verified rendered version."""
    root = Path(root_dir).resolve()
    versions = _load_versions(root)
    if not any(v["id"] == version for v in versions):
        raise ValueError(f"Cannot mark notes handled against non-existent version {version!r}")
    notes = _load_notes(root)
    target_ids = {i.strip() for i in ids if i.strip()}
    updated: list[str] = []
    for n in notes:
        if n["id"] in target_ids:
            n["status"] = "handled"
            n["handled_version"] = version
            n["handled_at"] = _utc_now()
            updated.append(n["id"])
    missing = sorted(target_ids - set(updated))
    if missing:
        raise ValueError(f"Unknown note IDs: {', '.join(missing)}")
    _save_notes(root, notes)
    return {
        "ok": True,
        "handled_ids": updated,
        "version": version,
        "remaining_pending": sum(1 for n in notes if n["status"] != "handled"),
    }


def workbench_inspect(root_dir: str | Path) -> dict[str, Any]:
    """Return complete authoritative workbench state for agents or UI bootstrap."""
    root = Path(root_dir).resolve()
    manifest = _load_manifest(root)
    edits = _load_edits(root, manifest)
    versions = _load_versions(root)
    notes = _load_notes(root)
    params: dict[str, Any] = {}
    if manifest.get("paramsFile"):
        p_abs = _safe_inside(root, manifest["paramsFile"])
        if p_abs.is_file():
            params = json.loads(p_abs.read_text(encoding="utf-8"))
    return {
        "ok": True,
        "schema": SCHEMA_VERSION,
        "id": manifest["id"],
        "title": manifest["title"],
        "kind": manifest["kind"],
        "canvas": manifest["canvas"],
        "renderer": manifest["renderer"],
        "htmlEntry": manifest.get("htmlEntry"),
        "paramsFile": manifest.get("paramsFile"),
        "bindings": manifest.get("bindings", []),
        "params": params,
        "edits": edits,
        "versions": versions,
        "activeVersion": versions[-1]["id"] if versions else None,
        "notes": notes,
        "pending_notes_count": sum(1 for n in notes if n.get("status") != "handled"),
    }


def _ui_state(root: Path, *, inline_data_uris: bool = False) -> dict[str, Any]:
    st = workbench_inspect(root)
    versions_ui = []
    for v in st["versions"]:
        art = root / v["artwork"]
        if inline_data_uris:
            b64 = base64.b64encode(art.read_bytes()).decode("ascii")
            img_url = f"data:image/png;base64,{b64}"
        else:
            img_url = f"/versions/{v['id']}/artwork.png"
        entry = {**v, "imageUrl": img_url}
        if st.get("htmlEntry") and not inline_data_uris:
            entry["htmlUrl"] = f"/files/{st['htmlEntry']}"
        versions_ui.append(entry)
    st["versions"] = versions_ui
    st["rootHint"] = str(root)
    return st


def workbench_export_html(root_dir: str | Path, out_html: str | Path) -> dict[str, Any]:
    """Export a zero-server standalone Director's Workbench HTML with inline PNG versions."""
    root = Path(root_dir).resolve()
    ui_data = _ui_state(root, inline_data_uris=True)
    html_str = render_workbench_html(ui_data, live=False)
    out_p = Path(out_html).resolve()
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(html_str, encoding="utf-8")
    return {"ok": True, "schema": SCHEMA_VERSION, "out_html": str(out_p), "versions_embedded": len(ui_data["versions"])}


def workbench_export(root_dir: str | Path, *, version: str, fmt: str, to_path: str | Path) -> dict[str, Any]:
    """Export an exact verified version as PNG or a clean portable source bundle (zero tokens/caches)."""
    root = Path(root_dir).resolve()
    manifest = _load_manifest(root)
    versions = _load_versions(root)
    ver = next((v for v in versions if v["id"] == version), None)
    if ver is None:
        raise ValueError(f"Unknown version {version!r}")
    art_src = root / ver["artwork"]
    dst = Path(to_path).resolve()

    if fmt == "png":
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(art_src, dst)
        return {"ok": True, "format": "png", "version": version, "path": str(dst), "sha256": _sha256_file(dst)}

    if fmt == "source":
        dst.mkdir(parents=True, exist_ok=True)
        shutil.copy2(art_src, dst / "artwork.png")
        shutil.copy2(root / "workbench.json", dst / "workbench.json")
        shutil.copy2(_safe_inside(root, manifest["editsFile"]), dst / manifest["editsFile"])
        if manifest.get("paramsFile"):
            p_src = _safe_inside(root, manifest["paramsFile"])
            p_dst = dst / manifest["paramsFile"]
            p_dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p_src, p_dst)
        evidence = {
            "schema": "dstack.evidence/v1",
            "exported_at": _utc_now(),
            "artwork_id": manifest["id"],
            "version": ver["id"],
            "artwork_sha256": ver["sha256"],
            "canvas": manifest["canvas"],
            "notes_handled": [n["id"] for n in _load_notes(root) if n.get("handled_version") == version],
        }
        (dst / "evidence.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
        (dst / "RERUN.md").write_text(
            f"# {manifest['title']} ({ver['id']})\n\n"
            f"- Artwork SHA-256: `{ver['sha256']}`\n"
            f"- Re-open offline studio: `python3 skills/dstack/scripts/dstack_cli.py workbench serve .`\n",
            encoding="utf-8",
        )
        return {"ok": True, "format": "source", "version": version, "bundle_dir": str(dst), "sha256": ver["sha256"]}
    raise ValueError(f"Unsupported export format {fmt!r}; expected 'png' or 'source'")


def create_workbench_server(root_dir: str | Path, *, port: int = 0) -> tuple[ThreadingHTTPServer, str, str]:
    """Create an authenticated loopback HTTP server (127.0.0.1) for the Director's Workbench."""
    root = Path(root_dir).resolve()
    _load_manifest(root)
    token = secrets.token_urlsafe(24)
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _send_json(self, payload: dict[str, Any], status: int = HTTPStatus.OK) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _check_auth(self) -> bool:
            if self.headers.get("X-Workbench-Token", "") != token:
                self._send_json({"ok": False, "error": "Unauthorized"}, HTTPStatus.UNAUTHORIZED)
                return False
            return True

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            path = parsed.path
            if path in ("/", "/index.html"):
                with lock:
                    html_bytes = render_workbench_html(_ui_state(root, inline_data_uris=False), live=True).encode(
                        "utf-8"
                    )
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html_bytes)))
                self.end_headers()
                self.wfile.write(html_bytes)
                return
            if path == "/api/state":
                with lock:
                    self._send_json(_ui_state(root, inline_data_uris=False))
                return
            if path.startswith("/versions/") and path.endswith("/artwork.png"):
                vid = path.split("/")[2]
                target = (root / ".workbench" / "versions" / vid / "artwork.png").resolve()
                if target.is_relative_to((root / ".workbench" / "versions").resolve()) and target.is_file():
                    raw = target.read_bytes()
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", "image/png")
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)
                    return
            if path.startswith("/files/"):
                rel = path[len("/files/") :]
                try:
                    target = _safe_inside(root, rel)
                    if target.is_file():
                        ctype = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
                        raw = target.read_bytes()
                        self.send_response(HTTPStatus.OK)
                        self.send_header("Content-Type", ctype)
                        self.send_header("Content-Length", str(len(raw)))
                        self.end_headers()
                        self.wfile.write(raw)
                        return
                except ValueError:
                    pass
            self._send_json({"ok": False, "error": "Not found"}, HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:  # noqa: N802
            if not self._check_auth():
                return
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
            except json.JSONDecodeError:
                self._send_json({"ok": False, "error": "Invalid JSON body"}, HTTPStatus.BAD_REQUEST)
                return

            parsed = urlparse(self.path)
            with lock:
                try:
                    if parsed.path == "/api/notes":
                        res = workbench_add_note(
                            root,
                            kind=str(body.get("kind", "point")),
                            x=float(body["x"]),
                            y=float(body["y"]),
                            w=body.get("w"),
                            h=body.get("h"),
                            note=str(body["note"]),
                            version=body.get("version"),
                            viewport=body.get("viewport"),
                            t_sec=body.get("t_sec"),
                        )
                        self._send_json(res)
                        return
                    if parsed.path == "/api/update":
                        res = workbench_render(
                            root,
                            params_override=body.get("params"),
                            edits_override=body.get("edits"),
                            expected_revision=body.get("expectedRevision"),
                        )
                        res["state"] = _ui_state(root, inline_data_uris=False)
                        self._send_json(res)
                        return
                except (ValueError, KeyError, OSError, RuntimeError) as exc:
                    self._send_json({"ok": False, "error": str(exc)}, HTTPStatus.BAD_REQUEST)
                    return
            self._send_json({"ok": False, "error": "Not found"}, HTTPStatus.NOT_FOUND)

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    actual_port = server.server_address[1]
    url = f"http://127.0.0.1:{actual_port}/#token={token}"
    return (server, url, token)
