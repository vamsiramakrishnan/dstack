"""Hermetic multi-backend artwork DAG runner with SHA-256 content-addressed cache & provenance export.

Pure Python 3.12 stdlib + Pillow.

Supports four backends in one unified topological DAG (``project.json``):
- ``python``: direct ``<python> <entry> <request.json> <response.json>`` worker protocol.
- ``node``: direct ``<node> <entry> <request.json> <response.json>`` worker protocol.
- ``dstack``: first-class ``dstack_cli.py`` step (chain ``solve`` -> render -> ``film-finish`` -> checks).
- ``command``: explicit argv executable (``typst``, ``resvg``, ``blender``, ``ffmpeg``, etc.) with no shell.

Key invariants:
- Rejects absolute paths, parent traversal (``..``), globs, and symlink escapes outside project root.
- Validates cycles and missing node/output references across the export dependency closure before running.
- Computes content-addressed SHA-256 keys over sources, selected ``paramKeys``, upstream artifact
  hashes, canvas, and options so unchanged nodes restore instantaneously.
- Exports portable source bundles with ``evidence.json`` SHA-256 receipts, ``RERUN.md``, and
  byte/pixel determinism verification (``verify``).
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from PIL import Image

SCHEMA_VERSION = "dstack.dag/v1"
_ID_RE = re.compile(r"^[A-Za-z0-9_-]+$")
_GLOB_CHARS = frozenset("*?[")
_CLI_SCRIPT = Path(__file__).resolve().parents[1] / "dstack_cli.py"


def _utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _safe_rel_path(root: Path, rel: str, *, must_exist: bool = True) -> Path:
    """Validate strict POSIX relative path staying strictly inside ``root`` after symlink resolution."""
    if not isinstance(rel, str) or not rel or rel.startswith("/") or "\\" in rel:
        raise ValueError(f"Invalid relative POSIX path: {rel!r}")
    if any(ch in rel for ch in _GLOB_CHARS):
        raise ValueError(f"Globs are forbidden in declarative manifest paths: {rel!r}")
    parts = rel.split("/")
    if any(p in ("", ".", "..") for p in parts):
        raise ValueError(f"Path traversal or empty segment forbidden: {rel!r}")
    root_resolved = root.resolve()
    target = (root_resolved / rel).resolve()
    if not target.is_relative_to(root_resolved):
        raise ValueError(f"Path escapes project root via symlink: {rel!r}")
    if must_exist and not target.is_file():
        raise FileNotFoundError(f"Declared file not found inside project: {rel!r}")
    return target


def _load_project(root: Path) -> dict[str, Any]:
    manifest_path = root / "project.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"DAG manifest not found: {manifest_path}")
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("project.json must be a JSON object")
    return data


def validate_project(project_root: str | Path, *, exports: list[str] | None = None) -> dict[str, Any]:
    """Validate manifest paths, schema, references, and topological closure without running backends."""
    root = Path(project_root).resolve()
    spec = _load_project(root)

    canvas = spec.get("canvas", {"width": 1280, "height": 720, "colorSpace": "srgb", "alpha": "straight"})
    if int(canvas.get("width", 0)) <= 0 or int(canvas.get("height", 0)) <= 0:
        raise ValueError("canvas.width and canvas.height must be positive integers")

    params_file = spec.get("paramsFile")
    params_data: dict[str, Any] = {}
    if params_file:
        p_path = _safe_rel_path(root, str(params_file), must_exist=True)
        loaded = json.loads(p_path.read_text(encoding="utf-8"))
        if not isinstance(loaded, dict):
            raise ValueError(f"paramsFile {params_file!r} must contain a JSON object")
        params_data = loaded

    for dep in spec.get("dependencies", []):
        _safe_rel_path(root, str(dep), must_exist=True)

    raw_nodes = spec.get("nodes", [])
    if not isinstance(raw_nodes, list) or not raw_nodes:
        raise ValueError("project.json must declare a non-empty 'nodes' list")

    nodes: dict[str, dict[str, Any]] = {}
    for node in raw_nodes:
        nid = str(node.get("id", ""))
        if not _ID_RE.match(nid) or nid in nodes:
            raise ValueError(f"Invalid or duplicate node id: {nid!r}")
        backend = str(node.get("backend", ""))
        if backend not in ("python", "node", "dstack", "command"):
            raise ValueError(f"Node '{nid}' uses unsupported backend {backend!r}")
        sources = [str(s) for s in node.get("sources", [])]
        if backend in ("python", "node"):
            entry = str(node.get("entry", ""))
            if not entry:
                raise ValueError(f"Node '{nid}' ({backend}) requires 'entry'")
            if entry not in sources:
                sources.append(entry)
        for src in sources:
            _safe_rel_path(root, src, must_exist=True)
        for key in node.get("paramKeys", []):
            if not _ID_RE.match(str(key)):
                raise ValueError(f"Invalid paramKey {key!r} on node '{nid}'")
        outputs = node.get("outputs", {})
        if not isinstance(outputs, dict) or not outputs:
            raise ValueError(f"Node '{nid}' must declare at least one output")
        for out_name in outputs:
            if not _ID_RE.match(str(out_name)):
                raise ValueError(f"Invalid output name {out_name!r} on node '{nid}'")
        nodes[nid] = {**node, "sources": sources}

    # Validate node input references
    for nid, node in nodes.items():
        for in_name, ref in (node.get("inputs") or {}).items():
            if not _ID_RE.match(str(in_name)):
                raise ValueError(f"Invalid input name {in_name!r} on node '{nid}'")
            if "file" in ref:
                _safe_rel_path(root, str(ref["file"]), must_exist=True)
            elif "node" in ref and "output" in ref:
                up_id, up_out = str(ref["node"]), str(ref["output"])
                if up_id not in nodes:
                    raise ValueError(f"Node '{nid}' input '{in_name}' references unknown node '{up_id}'")
                if up_out not in nodes[up_id]["outputs"]:
                    raise ValueError(f"Node '{nid}' input '{in_name}' references missing output '{up_id}.{up_out}'")
            else:
                raise ValueError(f"Node '{nid}' input '{in_name}' must specify 'file' or ('node', 'output')")

    declared_exports = spec.get("exports", {})
    if not isinstance(declared_exports, dict) or not declared_exports:
        raise ValueError("project.json must declare at least one entry in 'exports'")
    selected_export_names = list(exports) if exports else list(declared_exports.keys())
    for exp_name in selected_export_names:
        if exp_name not in declared_exports:
            raise ValueError(f"Unknown export target '{exp_name}'")
        _safe_rel_path(root, exp_name, must_exist=False)
        target = declared_exports[exp_name]
        if target.get("node") not in nodes or target.get("output") not in nodes[target["node"]]["outputs"]:
            raise ValueError(f"Export '{exp_name}' references invalid node/output: {target!r}")

    # Topological sort over the minimal dependency closure of selected exports
    order: list[str] = []
    state: dict[str, int] = {}  # 0/unseen, 1=visiting, 2=visited

    def visit(nid: str) -> None:
        st = state.get(nid, 0)
        if st == 1:
            raise ValueError(f"Cycle detected in DAG involving node '{nid}'")
        if st == 2:
            return
        state[nid] = 1
        for ref in (nodes[nid].get("inputs") or {}).values():
            if "node" in ref:
                visit(str(ref["node"]))
        state[nid] = 2
        order.append(nid)

    for exp_name in selected_export_names:
        visit(str(declared_exports[exp_name]["node"]))

    return {
        "ok": True,
        "schema": SCHEMA_VERSION,
        "root": str(root),
        "canvas": canvas,
        "params": params_data,
        "paramsFile": params_file,
        "dependencies": list(spec.get("dependencies", [])),
        "nodes": nodes,
        "exports": declared_exports,
        "selected_exports": selected_export_names,
        "execution_order": order,
    }


def _run_subprocess(argv: list[str], *, cwd: Path, timeout_sec: float) -> tuple[int, str, str]:
    proc = subprocess.Popen(
        argv,
        cwd=str(cwd),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        stdout, stderr = proc.communicate(timeout=timeout_sec)
        return (proc.returncode, stdout, stderr)
    except subprocess.TimeoutExpired:
        proc.terminate()
        try:
            stdout, stderr = proc.communicate(timeout=2.0)
        except subprocess.TimeoutExpired:
            proc.kill()
            stdout, stderr = proc.communicate()
        raise RuntimeError(f"Node timed out after {timeout_sec}s: {' '.join(argv)}\n{stderr[:400]}") from None


def _measure_artifact(path: Path, media_type: str) -> dict[str, Any]:
    meta: dict[str, Any] = {
        "path": str(path),
        "sha256": _sha256_file(path),
        "bytes": path.stat().st_size,
        "mediaType": media_type,
    }
    if media_type in ("image/png", "image/jpeg", "image/webp"):
        with Image.open(path) as im:
            meta["width"], meta["height"] = im.size
            meta["mode"] = im.mode
    return meta


def _compute_cache_key(
    root: Path,
    node: dict[str, Any],
    selected_params: dict[str, Any],
    resolved_inputs: dict[str, dict[str, Any]],
    canvas: dict[str, Any],
) -> str:
    payload = {
        "schema": SCHEMA_VERSION,
        "id": node["id"],
        "backend": node["backend"],
        "entry": node.get("entry"),
        "command": node.get("command"),
        "program": node.get("program"),
        "args": node.get("args"),
        "options": node.get("options", {}),
        "canvas": canvas,
        "params": selected_params,
        "sources": {s: _sha256_file(_safe_rel_path(root, s, must_exist=True)) for s in sorted(node.get("sources", []))},
        "inputs": {
            k: {"sha256": v["sha256"], "mediaType": v.get("mediaType")} for k, v in sorted(resolved_inputs.items())
        },
        "outputs": node["outputs"],
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return _sha256_bytes(canonical)


def _substitute_arg(
    token: str,
    *,
    params_path: Path | None,
    output_dir: Path,
    outputs_map: dict[str, Path],
    inputs_map: dict[str, dict[str, Any]],
) -> str:
    if token == "{params}":
        if params_path is None:
            raise ValueError("Argument uses {params} but project has no paramsFile")
        return str(params_path)
    if token == "{outputDir}":
        return str(output_dir)
    if token.startswith("{output:") and token.endswith("}"):
        key = token[8:-1]
        if key not in outputs_map:
            raise ValueError(f"Unknown output placeholder '{token}'")
        return str(outputs_map[key])
    if token.startswith("{input:") and token.endswith("}"):
        key = token[7:-1]
        if key not in inputs_map:
            raise ValueError(f"Unknown input placeholder '{token}'")
        return str(inputs_map[key]["path"])
    return token


def run_dag(
    project_root: str | Path,
    *,
    exports: list[str] | None = None,
    cache_dir: str | Path | None = None,
    no_cache: bool = False,
    timeout_sec: float = 60.0,
    python_exe: str | None = None,
    node_exe: str | None = None,
) -> dict[str, Any]:
    """Execute the validated dependency closure with SHA-256 content-addressed caching."""
    validated = validate_project(project_root, exports=exports)
    root = Path(validated["root"])
    cache_root = Path(cache_dir).resolve() if cache_dir else (root / ".dstack-cache")
    cache_root.mkdir(parents=True, exist_ok=True)
    params_path = _safe_rel_path(root, validated["paramsFile"], must_exist=True) if validated["paramsFile"] else None

    py_bin = python_exe or sys.executable
    node_bin = node_exe or shutil.which("node") or "node"

    node_artifacts: dict[str, dict[str, dict[str, Any]]] = {}
    node_records: list[dict[str, Any]] = []

    for nid in validated["execution_order"]:
        node = validated["nodes"][nid]
        t0 = time.monotonic()
        selected_params = {k: validated["params"].get(k) for k in node.get("paramKeys", [])}
        resolved_inputs: dict[str, dict[str, Any]] = {}
        for in_name, ref in (node.get("inputs") or {}).items():
            if "file" in ref:
                f_path = _safe_rel_path(root, str(ref["file"]), must_exist=True)
                resolved_inputs[in_name] = {"path": str(f_path), "sha256": _sha256_file(f_path)}
            else:
                resolved_inputs[in_name] = node_artifacts[str(ref["node"])][str(ref["output"])]

        cache_key = _compute_cache_key(root, node, selected_params, resolved_inputs, validated["canvas"])
        entry_dir = cache_root / nid / cache_key
        meta_file = entry_dir / "meta.json"
        out_dir = entry_dir / "outputs"

        if not no_cache and meta_file.is_file() and out_dir.is_dir():
            cached_meta = json.loads(meta_file.read_text(encoding="utf-8"))
            all_present = all(Path(art["path"]).is_file() for art in cached_meta["artifacts"].values())
            if all_present:
                node_artifacts[nid] = cached_meta["artifacts"]
                node_records.append(
                    {
                        "id": nid,
                        "backend": node["backend"],
                        "cache_key": cache_key,
                        "cached": True,
                        "duration_ms": round((time.monotonic() - t0) * 1000.0, 2),
                        "artifacts": cached_meta["artifacts"],
                    }
                )
                continue

        # Execute in a private staging directory, then promote atomically into cache entry
        with tempfile.TemporaryDirectory(prefix=f"dstack_dag_{nid}_") as tmp:
            tmp_p = Path(tmp)
            snap_dir = tmp_p / "src"
            stage_out = tmp_p / "outputs"
            snap_dir.mkdir()
            stage_out.mkdir()
            for src in node.get("sources", []):
                src_abs = _safe_rel_path(root, src, must_exist=True)
                dst = snap_dir / src
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src_abs, dst)

            backend = node["backend"]
            diagnostics: list[str] = []
            produced: dict[str, dict[str, Any]] = {}

            if backend in ("python", "node"):
                req_path = tmp_p / "request.json"
                resp_path = tmp_p / "response.json"
                req_payload = {
                    "protocolVersion": 1,
                    "nodeId": nid,
                    "canvas": validated["canvas"],
                    "params": selected_params,
                    "inputs": resolved_inputs,
                    "outputDir": str(stage_out),
                    "options": node.get("options", {}),
                }
                req_path.write_text(json.dumps(req_payload, indent=2), encoding="utf-8")
                interp = py_bin if backend == "python" else node_bin
                entry_file = snap_dir / str(node["entry"])
                rc, stdout, stderr = _run_subprocess(
                    [interp, str(entry_file), str(req_path), str(resp_path)],
                    cwd=snap_dir,
                    timeout_sec=timeout_sec,
                )
                if rc != 0:
                    raise RuntimeError(f"Node '{nid}' ({backend}) exited {rc}: {stderr.strip() or stdout.strip()}")
                if not resp_path.is_file():
                    raise RuntimeError(f"Node '{nid}' did not write response.json")
                resp = json.loads(resp_path.read_text(encoding="utf-8"))
                resp_arts = resp.get("artifacts", {})
                diagnostics = [str(d) for d in resp.get("diagnostics", [])]
                if set(resp_arts.keys()) != set(node["outputs"].keys()):
                    raise ValueError(
                        f"Node '{nid}' artifact keys {sorted(resp_arts)} != declared {sorted(node['outputs'])}"
                    )
                for out_name, decl in node["outputs"].items():
                    art_spec = resp_arts[out_name]
                    rel_out = str(art_spec["path"])
                    art_file = _safe_rel_path(stage_out, rel_out, must_exist=True)
                    produced[out_name] = {
                        "rel": rel_out,
                        "mediaType": str(
                            art_spec.get("mediaType") or decl.get("mediaType", "application/octet-stream")
                        ),
                        "extra": {k: v for k, v in art_spec.items() if k not in ("path", "mediaType")},
                        "staged": art_file,
                    }
            else:
                # ``dstack`` or ``command`` declarative argv backend
                declared_paths = {
                    out_name: stage_out / str(decl.get("filename") or f"{out_name}")
                    for out_name, decl in node["outputs"].items()
                }
                for p in declared_paths.values():
                    p.parent.mkdir(parents=True, exist_ok=True)
                raw_args = [str(a) for a in node.get("args", [])]
                sub_args = [
                    _substitute_arg(
                        tok,
                        params_path=params_path,
                        output_dir=stage_out,
                        outputs_map=declared_paths,
                        inputs_map=resolved_inputs,
                    )
                    for tok in raw_args
                ]
                if backend == "dstack":
                    cmd_name = str(node.get("command", "")).strip()
                    if not cmd_name:
                        raise ValueError(f"dstack node '{nid}' requires 'command'")
                    argv = [py_bin, str(_CLI_SCRIPT), cmd_name, *sub_args]
                else:
                    prog = str(node.get("program", "")).strip()
                    if not prog:
                        raise ValueError(f"command node '{nid}' requires 'program'")
                    argv = [prog, *sub_args]
                rc, stdout, stderr = _run_subprocess(argv, cwd=root, timeout_sec=timeout_sec)
                if rc != 0:
                    raise RuntimeError(f"Node '{nid}' ({backend}) exited {rc}: {stderr.strip() or stdout.strip()}")
                for out_name, decl in node["outputs"].items():
                    out_file = declared_paths[out_name]
                    if not out_file.is_file():
                        raise RuntimeError(f"Node '{nid}' did not produce declared output '{out_file.name}'")
                    produced[out_name] = {
                        "rel": out_file.relative_to(stage_out).as_posix(),
                        "mediaType": str(decl.get("mediaType", "application/octet-stream")),
                        "extra": {},
                        "staged": out_file,
                    }

            # Persist staged outputs into immutable cache entry
            if entry_dir.exists():
                shutil.rmtree(entry_dir)
            out_dir.mkdir(parents=True, exist_ok=True)
            final_arts: dict[str, dict[str, Any]] = {}
            for out_name, info in produced.items():
                dst_file = out_dir / info["rel"]
                dst_file.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(info["staged"], dst_file)
                measured = _measure_artifact(dst_file, info["mediaType"])
                measured.update(info["extra"])
                decl = node["outputs"][out_name]
                if "width" in decl and measured.get("width") and int(decl["width"]) != int(measured["width"]):
                    raise ValueError(f"Node '{nid}.{out_name}' width {measured['width']} != declared {decl['width']}")
                if "height" in decl and measured.get("height") and int(decl["height"]) != int(measured["height"]):
                    raise ValueError(
                        f"Node '{nid}.{out_name}' height {measured['height']} != declared {decl['height']}"
                    )
                final_arts[out_name] = measured

            meta_file.write_text(
                json.dumps(
                    {
                        "nodeId": nid,
                        "cache_key": cache_key,
                        "built_at": _utc_now(),
                        "diagnostics": diagnostics,
                        "artifacts": final_arts,
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
            node_artifacts[nid] = final_arts
            node_records.append(
                {
                    "id": nid,
                    "backend": backend,
                    "cache_key": cache_key,
                    "cached": False,
                    "duration_ms": round((time.monotonic() - t0) * 1000.0, 2),
                    "diagnostics": diagnostics,
                    "artifacts": final_arts,
                }
            )

    resolved_exports = {
        exp_name: node_artifacts[str(validated["exports"][exp_name]["node"])][
            str(validated["exports"][exp_name]["output"])
        ]
        for exp_name in validated["selected_exports"]
    }
    return {
        "ok": True,
        "schema": SCHEMA_VERSION,
        "root": str(root),
        "cache_dir": str(cache_root),
        "execution_order": validated["execution_order"],
        "nodes": node_records,
        "exports": resolved_exports,
    }


def export_dag_bundle(
    project_root: str | Path,
    out_dir: str | Path,
    *,
    exports: list[str] | None = None,
    cache_dir: str | Path | None = None,
    verify_determinism: bool = False,
) -> dict[str, Any]:
    """Run the DAG and write a portable bundle with ``exports/``, ``source/``, ``evidence.json``, and ``RERUN.md``."""
    root = Path(project_root).resolve()
    run_result = run_dag(root, exports=exports, cache_dir=cache_dir)
    bundle = Path(out_dir).resolve()
    bundle.mkdir(parents=True, exist_ok=True)
    exp_dir = bundle / "exports"
    src_dir = bundle / "source"
    exp_dir.mkdir(exist_ok=True)
    src_dir.mkdir(exist_ok=True)

    # Copy project manifest, params, dependencies, and declared node sources
    validated = validate_project(root, exports=exports)
    rel_sources: set[str] = {"project.json"}
    if validated["paramsFile"]:
        rel_sources.add(str(validated["paramsFile"]))
    rel_sources.update(str(d) for d in validated["dependencies"])
    for nid in validated["execution_order"]:
        node = validated["nodes"][nid]
        rel_sources.update(str(s) for s in node.get("sources", []))
        for ref in (node.get("inputs") or {}).values():
            if "file" in ref:
                rel_sources.add(str(ref["file"]))

    source_records: list[dict[str, str]] = []
    for rel in sorted(rel_sources):
        src_abs = _safe_rel_path(root, rel, must_exist=True)
        dst = src_dir / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_abs, dst)
        source_records.append({"path": f"source/{rel}", "sha256": _sha256_file(dst)})

    export_records: dict[str, dict[str, Any]] = {}
    for exp_name, art in run_result["exports"].items():
        dst = exp_dir / exp_name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(Path(art["path"]), dst)
        export_records[exp_name] = {
            "path": f"exports/{exp_name}",
            "sha256": art["sha256"],
            "bytes": art["bytes"],
            "mediaType": art["mediaType"],
            "width": art.get("width"),
            "height": art.get("height"),
        }

    determinism_ok: bool | None = None
    if verify_determinism:
        with tempfile.TemporaryDirectory(prefix="dstack_dag_verify_") as vtmp:
            rerun = run_dag(src_dir, exports=exports, cache_dir=Path(vtmp) / "cache", no_cache=True)
            determinism_ok = all(rerun["exports"][k]["sha256"] == export_records[k]["sha256"] for k in export_records)

    evidence = {
        "schema": "dstack.evidence/v1",
        "generated_at": _utc_now(),
        "execution_order": run_result["execution_order"],
        "deterministic_rerun_verified": determinism_ok,
        "exports": export_records,
        "sources": source_records,
        "nodes": [
            {
                "id": n["id"],
                "backend": n["backend"],
                "cache_key": n["cache_key"],
                "cached": n["cached"],
                "duration_ms": n["duration_ms"],
            }
            for n in run_result["nodes"]
        ],
    }
    evidence_path = bundle / "evidence.json"
    evidence_path.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")

    rerun_md = "\n".join(
        [
            "# Reproducible Artwork Bundle (`dstack.dag/v1`)",
            "",
            "This bundle contains the exact source files, parameters, outputs, and SHA-256 receipts in `evidence.json`.",
            "",
            "## Rerun",
            "",
            "```bash",
            "python3 skills/dstack/scripts/dstack_cli.py dag run source/ --no-cache",
            "```",
            "",
            "## Exports",
            *[f"- `{k}` (`{v['mediaType']}`, sha256 `{v['sha256'][:16]}...`)" for k, v in export_records.items()],
            "",
        ]
    )
    rerun_path = bundle / "RERUN.md"
    rerun_path.write_text(rerun_md, encoding="utf-8")

    return {
        "ok": True if determinism_ok is None else bool(determinism_ok),
        "schema": SCHEMA_VERSION,
        "bundle_dir": str(bundle),
        "evidence": str(evidence_path),
        "rerun_md": str(rerun_path),
        "deterministic_rerun_verified": determinism_ok,
        "exports": export_records,
    }
