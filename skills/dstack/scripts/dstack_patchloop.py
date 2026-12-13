"""Executable critique-to-patch loop (`critique-patch` and `apply-patch`) for dstack."""
from __future__ import annotations

import base64
import difflib
import io
import json
import os
import re
import shutil
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from PIL import Image

from dstack_commands.audit import pixel_audit
from dstack_commands.critique import lint_critique

_TOKEN_NAME_RE = re.compile(r"^--[A-Za-z_][A-Za-z0-9_-]*$")
_STYLE_BLOCK_RE = re.compile(
    r"""(<style\s+id=(["'])dstack-tokens\2\s*>\s*:root\s*\{)([^{}]*)(\}\s*</style\s*>)""",
    re.I,
)
_DEFAULT_CRITIC_MODEL = "gemini-4-neon"
_ASSET_KIND_MAP = {
    "plate": "plates",
    "plates": "plates",
    "dome": "domes",
    "domes": "domes",
    "swatch": "swatches",
    "swatches": "swatches",
    "video": "videos",
    "videos": "videos",
    "audio": "audio",
}


def _resolve_safe_path(project_root: Path, rel_or_path: str | Path) -> Path:
    raw = str(rel_or_path or "").strip()
    if not raw:
        raise ValueError("Patch target file path must be non-empty.")
    cand = Path(raw)
    resolved = cand.resolve() if cand.is_absolute() else (project_root / cand).resolve()
    if not resolved.is_relative_to(project_root):
        raise ValueError(f"Path '{rel_or_path}' escapes project_dir '{project_root}'.")
    return resolved


def _resolve_target_files(project_root: Path, target_files: tuple[str, ...] | list[str]) -> list[Path]:
    out: list[Path] = []
    if target_files:
        for item in target_files:
            p = _resolve_safe_path(project_root, item)
            if not p.is_file():
                raise FileNotFoundError(f"Target file not found inside project_dir: {p}")
            if p not in out:
                out.append(p)
        return out

    for shared in (project_root / "tokens.json", project_root / "scene-common.js"):
        if shared.is_file():
            out.append(_resolve_safe_path(project_root, shared))
    scenes_dir = project_root / "scenes"
    if scenes_dir.is_dir():
        for sp in sorted(scenes_dir.glob("*.js"))[:6]:
            if sp.is_file() and sp not in out:
                out.append(_resolve_safe_path(project_root, sp))
    if not out:
        for hp in sorted(project_root.glob("*.html")):
            if hp.is_file() and hp.stat().st_size <= 512_000:
                out.append(_resolve_safe_path(project_root, hp))
    return out


def _check_outputs(inputs: set[Path], *outputs: str | Path | None) -> None:
    """Never replace a source, another output or an alias of either."""
    for candidate in outputs:
        if candidate is None:
            continue
        path = Path(candidate).resolve()
        if path in inputs or (path.exists() and (not path.is_file() or path.stat().st_nlink > 1)):
            raise ValueError(f"Output must be a separate file: {candidate}")
        inputs.add(path)


def _file_diff(name: str, original: str, updated: str) -> str:
    lines = difflib.unified_diff(
        original.splitlines(keepends=True),
        updated.splitlines(keepends=True),
        fromfile=f"a/{name}",
        tofile=f"b/{name}",
    )
    # difflib otherwise joins the final deletion and addition on the same line.
    return "".join(line if line.endswith("\n") else f"{line}\n\\ No newline at end of file\n" for line in lines)


def _encode_image_part(path: Path, *, max_dim: int = 1024) -> dict[str, Any]:
    with Image.open(path) as im:
        has_alpha = "A" in im.getbands()
        if max(im.width, im.height) > max_dim:
            scale = max_dim / float(max(im.width, im.height))
            nw = max(16, int(round(im.width * scale)))
            nh = max(16, int(round(im.height * scale)))
            im = im.resize((nw, nh), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        if has_alpha:
            im.convert("RGBA").save(buf, format="PNG")
            mime = "image/png"
        else:
            im.convert("RGB").save(buf, format="JPEG", quality=86)
            mime = "image/jpeg"
    return {
        "type": "image",
        "mime_type": mime,
        "data": base64.b64encode(buf.getvalue()).decode("ascii"),
    }


def _strip_json_fences(raw_text: str) -> str:
    txt = raw_text.strip()
    if txt.startswith("```"):
        txt = re.sub(r"^```(?:json)?\s*", "", txt, flags=re.I)
        txt = re.sub(r"\s*```$", "", txt)
    return txt.strip()


def _apply_token_to_buffer(text: str, path: Path, token: str, new_value: str) -> tuple[str, str]:
    if not _TOKEN_NAME_RE.fullmatch(token):
        raise ValueError(f"Invalid CSS custom property name: {token!r}")
    val = str(new_value).strip()
    if not val or re.search(r"\b(?:var|url)\s*\(|/\*|[{}<!;]", val, re.I):
        raise ValueError(f"Token '{token}' new_value must be a safe literal value, got {new_value!r}")

    if path.suffix.lower() == ".json":
        data = json.loads(text)
        if not isinstance(data, dict) or token not in data:
            raise ValueError(f"Token '{token}' is not declared in {path.name}")
        old = str(data[token]).strip()
        if old == val:
            raise ValueError(f"Token '{token}' already equals {val!r} (no-op)")
        data[token] = val
        return old, json.dumps(data, indent=2) + "\n"

    match = _STYLE_BLOCK_RE.search(text)
    if not match:
        raise ValueError(f"No <style id='dstack-tokens'> :root block found in {path.name}")
    body = match.group(3)
    matches = list(re.finditer(rf"(?:^|;)\s*{re.escape(token)}\s*:\s*([^;{{}}]+?)(?=\s*(?:;|$))", body))
    if len(matches) != 1:
        raise ValueError(f"Expected one declaration of '{token}' in {path.name}, found {len(matches)}")
    m_tok = matches[0]
    old = m_tok.group(1).strip()
    if old == val:
        raise ValueError(f"Token '{token}' already equals {val!r} (no-op)")
    new_body = body[:m_tok.start(1)] + val + body[m_tok.end(1):]
    return old, text[:match.start(3)] + new_body + text[match.end(3):]


def _validate_and_preview_patches(
    project_root: Path,
    raw_patches: list[dict[str, Any]],
    *,
    max_patches: int = 4,
    strict_code: bool = False,
    allowed_files: set[Path] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[Path, tuple[str, str]], str]:
    validated: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    buffers: dict[Path, tuple[str, str]] = {}

    def _get_buf(p: Path) -> str:
        if allowed_files is not None and p not in allowed_files:
            raise ValueError(f"File outside the selected critique targets: {p.relative_to(project_root)}")
        if p not in buffers:
            orig = p.read_bytes().decode("utf-8")
            buffers[p] = (orig, orig)
        return buffers[p][1]

    def _set_buf(p: Path, updated: str) -> None:
        orig, _ = buffers[p]
        buffers[p] = (orig, updated)

    for idx, raw in enumerate(raw_patches):
        if len(validated) >= max_patches:
            rejected.append({"index": idx, "patch": raw, "reason": f"Exceeded max_patches={max_patches}"})
            continue
        if not isinstance(raw, dict):
            if strict_code:
                raise ValueError(f"Patch item {idx} is not a JSON object")
            rejected.append({"index": idx, "patch": raw, "reason": "Patch item is not a JSON object"})
            continue

        kind = str(raw.get("kind") or "").strip().lower()
        try:
            if kind == "token_patch":
                rel = str(raw.get("file") or "tokens.json")
                target = _resolve_safe_path(project_root, rel)
                if not target.is_file():
                    raise FileNotFoundError(f"Missing target file: {rel}")
                token = str(raw.get("token") or "").strip()
                new_val = str(raw.get("new_value") if raw.get("new_value") is not None else "")
                cur_text = _get_buf(target)
                old, updated_text = _apply_token_to_buffer(cur_text, target, token, new_val)
                if raw.get("old_value") is not None and str(raw["old_value"]).strip() != old:
                    raise ValueError(f"Stale old_value for '{token}' in {rel}: found {old!r}")
                _set_buf(target, updated_text)
                validated.append({
                    "kind": "token_patch",
                    "file": target.relative_to(project_root).as_posix(),
                    "token": token,
                    "old_value": old,
                    "new_value": new_val.strip(),
                    "rationale": str(raw.get("rationale") or "").strip(),
                    "expected_metric_delta": str(raw.get("expected_metric_delta") or "").strip(),
                })
            elif kind == "code_hunk":
                rel = str(raw.get("file") or "")
                target = _resolve_safe_path(project_root, rel)
                if not target.is_file():
                    raise FileNotFoundError(f"Missing target file: {rel}")
                old_snip = raw.get("old_snippet")
                new_snip = raw.get("new_snippet")
                if not isinstance(old_snip, str) or not old_snip:
                    raise ValueError("code_hunk requires a non-empty verbatim old_snippet")
                if not isinstance(new_snip, str):
                    raise ValueError("code_hunk requires string new_snippet")
                if old_snip == new_snip:
                    raise ValueError("code_hunk old_snippet equals new_snippet (no-op)")
                cur_text = _get_buf(target)
                start = cur_text.find(old_snip)
                if start < 0:
                    raise ValueError("old_snippet not found verbatim (0 matches)")
                if cur_text.find(old_snip, start + 1) >= 0:
                    raise ValueError("old_snippet ambiguous; include more surrounding context")
                _set_buf(target, cur_text.replace(old_snip, new_snip, 1))
                validated.append({
                    "kind": "code_hunk",
                    "file": target.relative_to(project_root).as_posix(),
                    "old_snippet": old_snip,
                    "new_snippet": new_snip,
                    "rationale": str(raw.get("rationale") or "").strip(),
                    "expected_metric_delta": str(raw.get("expected_metric_delta") or "").strip(),
                })
            elif kind == "media_regen":
                akind = str(raw.get("asset_kind") or "").strip().lower()
                aname = str(raw.get("asset_name") or "").strip()
                aprompt = str(raw.get("prompt") or "").strip()
                if akind not in _ASSET_KIND_MAP:
                    raise ValueError(f"Unsupported asset_kind {akind!r}; choose plate, dome, or swatch")
                if not aname or not aprompt:
                    raise ValueError("media_regen requires non-empty asset_name and prompt")
                if aname in {".", ".."} or any(c in aname for c in ("/", "\\", "\0")):
                    raise ValueError("media_regen asset_name must be a single file name")
                validated.append({
                    "kind": "media_regen",
                    "asset_kind": akind,
                    "asset_name": aname,
                    "prompt": aprompt,
                    "rationale": str(raw.get("rationale") or "").strip(),
                    "expected_metric_delta": str(raw.get("expected_metric_delta") or "").strip(),
                })
            else:
                raise ValueError(f"Unsupported patch kind {kind!r}")
        except Exception as exc:
            if strict_code:
                raise
            rejected.append({"index": idx, "patch": raw, "reason": str(exc)})

    diff_chunks: list[str] = []
    for path in sorted(buffers, key=lambda p: p.relative_to(project_root).as_posix()):
        orig, updated = buffers[path]
        if orig == updated:
            continue
        rel_posix = path.relative_to(project_root).as_posix()
        diff_chunks.append(_file_diff(rel_posix, orig, updated))
    return validated, rejected, buffers, "".join(diff_chunks)


def _call_gemini_patch_critic(
    render_path: Path,
    ref_paths: list[Path],
    render_audit: dict[str, Any],
    ref_audits: list[dict[str, Any]],
    project_root: Path,
    file_paths: list[Path],
    *,
    model: str,
    max_patches: int,
    goal: str | None,
) -> dict[str, Any]:
    import dstack_darkroom

    api_key = dstack_darkroom._resolve_gemini_api_key()
    if not api_key:
        raise RuntimeError("Gemini critique-patch requires GEMINI_API_KEY or GOOGLE_API_KEY.")

    model_id = model.removeprefix("models/").strip() or _DEFAULT_CRITIC_MODEL

    files_bundle: list[str] = []
    for fp in file_paths:
        rel = fp.relative_to(project_root).as_posix()
        raw = fp.read_bytes().decode("utf-8")
        if len(raw) > 22_000:
            raw = raw[:22_000] + "\n/* ... truncated ... */\n"
        files_bundle.append(f"=== FILE: {rel} ===\n{raw}\n=== END FILE: {rel} ===")

    metrics_summary = {
        "render_audit": render_audit,
        "reference_audits": [
            {"file": ra["name"], "audit": ra["audit"]} for ra in ref_audits
        ],
    }

    prompt_text = (
        "You are a ruthless aesthetic visual director and 3D shader/material craft critic. "
        "Zero slop at any cost.\n"
        "Compare Image 1 (the candidate render) against the reference image(s) (Images 2..N, if provided) "
        "AND inspect the exact editable project files below.\n"
        f"{f'Goal focus: {goal}' if goal else ''}\n\n"
        "STRICT ANTI-SLOP CRITIQUE RULES:\n"
        "1. Every observation and rationale MUST cite objective pixel coordinates/regions (`x=..% y=..%` or `px`), hex codes (`#RRGGBB`), and numeric values (L*, delta_e, bg_grain_std, radius). "
        "NEVER use subjective or vague qualitative adjectives anywhere — strictly FORBIDDEN words include: "
        "'crisp', 'striking', 'sharp', 'vibrant', 'stunning', 'modern', 'nice', 'elegant', 'cinematic', 'seamless', 'rich', 'smooth', 'clean', 'soft', 'dramatic', 'polished', 'balanced', 'cohesive', 'warmth', 'harsh', 'muted', 'dynamic', 'natural', 'authentic'. "
        "Replace every qualitative word with numbers and geometry (e.g., use 'shadow blur radius 1.5 -> 0.1' instead of 'crisp/soft shadows'; use 'luma_std 49.8 -> 62' instead of 'striking contrast').\n"
        "2. Propose ONLY directly actionable patches (up to "
        f"{max_patches}) that measurably fix real visual gaps in light, material relief, color discipline, grain, depth-plate placement, or bloom/vignette.\n"
        "3. Patch kinds allowed:\n"
        "   - 'token_patch': {\"kind\":\"token_patch\",\"file\":\"tokens.json\",\"token\":\"--world-...\",\"old_value\":\"...\",\"new_value\":\"...\",\"rationale\":\"...\",\"expected_metric_delta\":\"...\"}\n"
        "     (Only modify existing CSS/JSON tokens; values must be literals, never var()/url().)\n"
        "   - 'code_hunk': {\"kind\":\"code_hunk\",\"file\":\"scenes/...\",\"old_snippet\":\"<EXACT unique verbatim substring copied character-for-character from the file>\",\"new_snippet\":\"<exact replacement>\",\"rationale\":\"...\",\"expected_metric_delta\":\"...\"}\n"
        "     (CRITICAL: old_snippet MUST match the target file verbatim and uniquely! Include 2-4 surrounding lines if a short line repeats.)\n"
        "   - 'media_regen': {\"kind\":\"media_regen\",\"asset_kind\":\"plate|dome|swatch\",\"asset_name\":\"...\",\"prompt\":\"...\",\"rationale\":\"...\",\"expected_metric_delta\":\"...\"}\n"
        "4. Return STRICT JSON ONLY matching:\n"
        "   {\"verdict\":\"PATCH\"|\"PASS\",\"observations\":[\"...\"],\"patches\":[...]}\n\n"
        f"MEASURED PHOTOMETRIC TELEMETRY:\n{json.dumps(metrics_summary, indent=2)}\n\n"
        "EDITABLE FILES INSIDE PROJECT:\n" + "\n\n".join(files_bundle)
    )

    try:
        import dstack_darkroom
    except ImportError:  # pragma: no cover
        from . import dstack_darkroom  # type: ignore[no-redef]

    parts: list[dict[str, Any]] = [_encode_image_part(render_path, max_dim=1024)]
    for rp in ref_paths[:3]:
        parts.append(_encode_image_part(rp, max_dim=768))
    parts.append({"type": "text", "text": prompt_text})

    payload: dict[str, Any] = {
        "model": model_id,
        "input": parts,
        "response_format": {
            "type": "text",
            "mime_type": "application/json",
        },
        "generation_config": {
            "thinking_level": "medium",
        },
        "store": False,
    }
    raw_resp, _elapsed = dstack_darkroom._nb3_interactions_post(
        payload, api_key=api_key, timeout=180
    )

    text_chunks: list[str] = []
    steps = raw_resp.get("steps") or []
    if isinstance(steps, list) and steps:
        for step in reversed(steps):
            if not isinstance(step, dict):
                continue
            if step.get("type") == "model_output":
                step_parts: list[str] = []
                for item in step.get("content") or []:
                    if isinstance(item, dict) and item.get("type") == "text":
                        step_parts.append(str(item.get("text") or ""))
                if step_parts:
                    text_chunks.append("".join(step_parts))
            elif text_chunks:
                break
        text_chunks.reverse()

    text_out = "".join(text_chunks)
    if not text_out.strip():
        outputs = raw_resp.get("outputs") or []
        if isinstance(outputs, list):
            text_out = "".join(
                str(item.get("text") or "")
                for item in outputs
                if isinstance(item, dict) and (item.get("type") == "text" or "text" in item)
            )

    if not text_out.strip():
        raise RuntimeError(f"Gemini critique-patch returned empty text output: {raw_resp}")
    parsed = json.loads(_strip_json_fences(text_out))
    if not isinstance(parsed, dict):
        raise RuntimeError("Gemini critique-patch response did not parse to a JSON object.")
    parsed["usage"] = raw_resp.get("usage") or raw_resp.get("usageMetadata") or {}
    parsed["model"] = model_id
    return parsed


def _build_local_patch_proposals(
    render_audit: dict[str, Any],
    ref_audits: list[dict[str, Any]],
    project_root: Path,
    file_paths: list[Path],
    *,
    max_patches: int,
    goal: str | None,
) -> dict[str, Any]:
    ref_a = ref_audits[0]["audit"] if ref_audits else None
    target_luma = float(ref_a["mean_luma"]) if ref_a else 138.0
    target_grain = float(ref_a["bg_grain_std"]) if ref_a else 2.8
    target_calm = float(ref_a["calm_ground_ratio"]) if ref_a else 0.55

    obs: list[str] = [
        (
            f"render measured {render_audit['width']}x{render_audit['height']}px: "
            f"mean_luma={render_audit['mean_luma']} (target {target_luma:.1f}), "
            f"bg_grain_std={render_audit['bg_grain_std']} (target {target_grain:.2f}), "
            f"calm_ground_ratio={render_audit['calm_ground_ratio']} (target {target_calm:.2f}), "
            f"figure_ground_delta_e={render_audit['figure_ground_delta_e']}"
        )
    ]
    proposals: list[dict[str, Any]] = []

    tokens_file = next((p for p in file_paths if p.suffix.lower() == ".json"), None)
    html_file = next((p for p in file_paths if p.suffix.lower() == ".html"), None)
    tok_target: Path | None = tokens_file or html_file
    tok_values: dict[str, str] = {}
    if tok_target:
        raw_t = tok_target.read_text(encoding="utf-8")
        if tok_target.suffix.lower() == ".json":
            loaded = json.loads(raw_t)
            if isinstance(loaded, dict):
                tok_values = {str(k): str(v) for k, v in loaded.items()}
        else:
            m = _STYLE_BLOCK_RE.search(raw_t)
            if m:
                for tm in re.finditer(r"(--[A-Za-z0-9_-]+)\s*:\s*([^;{}]+);", m.group(3)):
                    tok_values[tm.group(1)] = tm.group(2).strip()

    if tok_target and "--world-exposure" in tok_values:
        try:
            cur_exp = float(tok_values["--world-exposure"])
        except ValueError:
            cur_exp = 1.04
        luma_gap = target_luma - float(render_audit["mean_luma"])
        if abs(luma_gap) >= 8.0 or (goal and "exposure" in goal.lower()):
            step = max(-0.16, min(0.18, round(luma_gap / 220.0, 2)))
            if abs(step) < 0.04:
                step = 0.06 if luma_gap >= 0 else -0.06
            new_exp = round(max(0.75, min(1.45, cur_exp + step)), 2)
            if f"{new_exp:.2f}" != tok_values["--world-exposure"]:
                rel_t = tok_target.relative_to(project_root).as_posix()
                proposals.append({
                    "kind": "token_patch",
                    "file": rel_t,
                    "token": "--world-exposure",
                    "old_value": tok_values["--world-exposure"],
                    "new_value": f"{new_exp:.2f}",
                    "rationale": f"mean_luma={render_audit['mean_luma']} deviates from target {target_luma:.1f} L* across full {render_audit['width']}x{render_audit['height']}px frame",
                    "expected_metric_delta": f"mean_luma {render_audit['mean_luma']} -> ~{render_audit['mean_luma'] + luma_gap * 0.5:.1f}",
                })

    if tok_target and "--world-pbr-normal-scale" in tok_values and len(proposals) < max_patches:
        try:
            cur_n = float(tok_values["--world-pbr-normal-scale"])
        except ValueError:
            cur_n = 1.0
        grain_gap = target_grain - float(render_audit["bg_grain_std"])
        if grain_gap > 0.6 or float(render_audit["figure_ground_delta_e"]) < 24.0:
            new_n = round(min(1.85, cur_n + 0.25), 2)
            if f"{new_n:.2f}" != tok_values["--world-pbr-normal-scale"]:
                rel_t = tok_target.relative_to(project_root).as_posix()
                proposals.append({
                    "kind": "token_patch",
                    "file": rel_t,
                    "token": "--world-pbr-normal-scale",
                    "old_value": tok_values["--world-pbr-normal-scale"],
                    "new_value": f"{new_n:.2f}",
                    "rationale": f"bg_grain_std={render_audit['bg_grain_std']} sits below target {target_grain:.2f}; boost tactile normal relief across geometry surfaces",
                    "expected_metric_delta": f"bg_grain_std {render_audit['bg_grain_std']} -> ~{min(target_grain, render_audit['bg_grain_std'] + 0.8):.2f}",
                })

    # Inspect JS files for createCinemaComposer grain or bloom tuning if bg_grain_std or calm_ground differs
    for jp in file_paths:
        if len(proposals) >= max_patches:
            break
        if jp.suffix.lower() != ".js":
            continue
        js_txt = jp.read_bytes().decode("utf-8")
        gm = re.search(r"([ \t]*grain:\s*)([0-9]+(?:\.[0-9]+)?)(,?)", js_txt)
        if gm and float(render_audit["bg_grain_std"]) + 0.4 < target_grain:
            cur_g = float(gm.group(2))
            new_g = round(min(0.055, cur_g + 0.012), 4)
            if js_txt.count(gm.group(0)) == 1 and new_g != cur_g:
                proposals.append({
                    "kind": "code_hunk",
                    "file": jp.relative_to(project_root).as_posix(),
                    "old_snippet": gm.group(0),
                    "new_snippet": f"{gm.group(1)}{new_g:.4f}{gm.group(3)}",
                    "rationale": f"bg_grain_std={render_audit['bg_grain_std']} trails reference {target_grain:.2f} by {target_grain - render_audit['bg_grain_std']:.2f} luma-std",
                    "expected_metric_delta": f"bg_grain_std +{min(1.4, target_grain - render_audit['bg_grain_std']):.2f}",
                })
                break

    verdict = "PATCH" if proposals else "PASS"
    return {
        "verdict": verdict,
        "observations": obs,
        "patches": proposals[:max_patches],
        "model": "local-deterministic-critic-v1",
        "usage": {},
    }


def critique_patch(
    render_path: str | Path,
    project_dir: str | Path,
    *,
    refs: tuple[str, ...] | list[str] = (),
    target_files: tuple[str, ...] | list[str] = (),
    out_json: str | Path | None = None,
    out_patch: str | Path | None = None,
    backend: str = "local",
    model: str = "gemini-4-neon",
    preset: str = "editorial",
    max_patches: int = 4,
    goal: str | None = None,
) -> dict[str, Any]:
    """Critique a rendered frame against reference canons and emit validated, executable patches."""
    if backend not in ("auto", "local", "gemini"):
        raise ValueError(f"Unsupported backend {backend!r}; choose 'auto', 'local', or 'gemini'.")
    if max_patches < 1:
        raise ValueError("max_patches must be positive")

    rpath = Path(render_path).resolve()
    if not rpath.is_file():
        raise FileNotFoundError(f"Render file not found: {rpath}")
    proj = Path(project_dir).resolve()
    if not proj.is_dir():
        raise FileNotFoundError(f"project_dir not found: {proj}")

    ref_paths: list[Path] = []
    for rp_raw in refs:
        rp = Path(rp_raw).resolve()
        if not rp.is_file():
            raise FileNotFoundError(f"Reference image not found: {rp}")
        ref_paths.append(rp)

    resolved_targets = _resolve_target_files(proj, target_files)
    if not resolved_targets:
        raise ValueError(f"No editable target files found in {proj} (expected tokens.json, scene-common.js, scenes/*.js, or HTML).")
    _check_outputs({rpath, *ref_paths, *resolved_targets}, out_json, out_patch)

    render_audit = pixel_audit(rpath, preset=preset)
    ref_audits = [{"path": str(rp), "name": rp.name, "audit": pixel_audit(rp, preset=preset)} for rp in ref_paths]

    chosen_backend = backend
    if backend == "auto":
        import dstack_darkroom

        chosen_backend = "gemini" if dstack_darkroom._resolve_gemini_api_key() else "local"

    if chosen_backend == "gemini":
        raw_out = _call_gemini_patch_critic(
            rpath,
            ref_paths,
            render_audit,
            ref_audits,
            proj,
            resolved_targets,
            model=model,
            max_patches=max_patches,
            goal=goal,
        )
    else:
        raw_out = _build_local_patch_proposals(
            render_audit,
            ref_audits,
            proj,
            resolved_targets,
            max_patches=max_patches,
            goal=goal,
        )

    raw_obs = [str(x).strip() for x in (raw_out.get("observations") or []) if str(x).strip()]
    raw_patches = raw_out.get("patches")
    if not isinstance(raw_patches, list):
        raise ValueError("Critic response must contain a patches list")
    expected = "PATCH" if raw_patches else "PASS"
    if str(raw_out.get("verdict", expected)).upper() != expected:
        raise ValueError("Critic verdict contradicts its patches list")
    validated, rejected, _buffers, unified_diff = _validate_and_preview_patches(
        proj, raw_patches, max_patches=max_patches, allowed_files=set(resolved_targets)
    )

    critique_lines = list(raw_obs) + [
        f"{p.get('kind', '')} {p.get('file', '')}: {p.get('rationale', '')} ({p.get('expected_metric_delta', '')})".strip()
        for p in validated
    ]
    critique_text = "\n".join(line for line in critique_lines if line)
    critique_lint = lint_critique(critique_text or "PASS: pixel metrics aligned", unslop=True)

    verdict = expected
    if rejected:
        verdict = "REJECTED_PARTIAL" if validated else "REJECTED_ALL"

    result: dict[str, Any] = {
        "ok": not rejected,
        "command": "critique-patch",
        "backend": chosen_backend,
        "model": raw_out.get("model", model),
        "render": str(rpath),
        "project_dir": str(proj),
        "refs": [str(rp) for rp in ref_paths],
        "target_files": [p.relative_to(proj).as_posix() for p in resolved_targets],
        "verdict": verdict,
        "observations": raw_obs,
        "render_audit": render_audit,
        "reference_audits": ref_audits,
        "patches": validated,
        "rejected_patches": rejected,
        "unified_diff": unified_diff,
        "critique_lint": critique_lint,
        "usage": raw_out.get("usage") or {},
    }

    if out_json is not None:
        oj = Path(out_json)
        oj.parent.mkdir(parents=True, exist_ok=True)
        oj.write_text(json.dumps(result, indent=2), encoding="utf-8")
        result["out_json"] = str(oj)
    if out_patch is not None:
        op = Path(out_patch)
        op.parent.mkdir(parents=True, exist_ok=True)
        op.write_text(unified_diff, encoding="utf-8")
        result["out_patch"] = str(op)

    return result


def _replace_text(path: Path, text: str) -> None:
    """Replace one existing source file without clobbering a sibling .tmp file or its permissions."""
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        tmp = Path(temp.name)
    try:
        tmp.write_bytes(text.encode("utf-8"))
        shutil.copymode(path, tmp)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


class _PatchBackup:
    """Remember existing files and absent outputs separately, including generated assets."""

    def __init__(self, project: Path):
        root = project / ".dstack_patch_backups"
        if root.is_symlink():
            raise ValueError(f"Backup directory cannot be a symbolic link: {root}")
        root.mkdir(exist_ok=True)
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ-")
        self.directory = Path(tempfile.mkdtemp(dir=root, prefix=stamp))
        self.project = project
        self.saved: dict[Path, Path | None] = {}
        self.media_assets: Path | None = None

    def save(self, path: Path, output_root: Path | None = None) -> None:
        if path in self.saved:
            return
        if path.is_symlink() or path.resolve() != path:
            raise ValueError(f"Cannot back up a linked output: {path}")
        if not path.exists():
            self.saved[path] = None
            return
        if output_root is None:
            backup = self.directory / "project" / path.relative_to(self.project)
        else:
            backup = self.directory / "output" / path.relative_to(output_root)
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, backup)
        self.saved[path] = backup

    def save_media(self) -> None:
        self.save(self.project / "media_bundle.js")
        assets = self.project / "assets"
        if assets.is_symlink():
            raise ValueError(f"Cannot regenerate linked assets: {assets}")
        for path in assets.rglob("*"):
            if path.is_symlink() or path.is_file():
                self.save(path)
        # Only mark the snapshot complete once all originals are safely on disk.
        self.media_assets = assets

    def save_bundle(self, html: Path) -> None:
        self.save(html, html.parent)
        assets = self.project / "assets"
        dest = html.parent / "assets"
        if dest == assets or not assets.is_dir():
            return
        if dest.is_relative_to(assets):
            raise ValueError("Cannot copy bundled assets inside the source assets directory")
        for source in assets.rglob("*"):
            if source.is_file():
                self.save(dest / source.relative_to(assets), html.parent)

    def restore(self) -> list[str]:
        errors = []
        if self.media_assets is not None:
            # The generator chooses its filenames. Remove files created since its snapshot.
            for path in self.media_assets.rglob("*"):
                if path.is_file():
                    self.saved.setdefault(path, None)
        for path, backup in reversed(self.saved.items()):
            try:
                if backup is None:
                    path.unlink(missing_ok=True)
                else:
                    shutil.copy2(backup, path)
            except OSError as exc:
                errors.append(f"{path}: {exc}")
        return errors


def apply_patch(
    patch_json_path: str | Path,
    project_dir: str | Path,
    *,
    dry_run: bool = False,
    verify_html: str | Path | None = None,
    qa_dir: str | Path | None = None,
    run_media_regen: bool = False,
    media_backend: str = "local",
    rollback_on_fail: bool = True,
) -> dict[str, Any]:
    """Validate all edits before writing and restore prior files on failure."""
    pj = Path(patch_json_path).resolve()
    if not pj.is_file():
        raise FileNotFoundError(f"Patch JSON not found: {pj}")
    proj = Path(project_dir).resolve()
    if not proj.is_dir():
        raise FileNotFoundError(f"project_dir not found: {proj}")

    payload = json.loads(pj.read_text(encoding="utf-8"))
    raw_patches = payload.get("patches") if isinstance(payload, dict) else payload
    if not isinstance(raw_patches, list):
        raise ValueError(f"{pj} must contain a patch object with a 'patches' list.")

    result: dict[str, Any] = {
        "ok": False,
        "command": "apply-patch",
        "project_dir": str(proj),
        "dry_run": dry_run,
        "applied_count": 0,
        "changed_files": [],
        "media_regenerated": [],
        "pending_media": [],
        "unified_diff": "",
        "rolled_back": False,
    }
    html = Path(verify_html).resolve() if verify_html is not None else None
    try:
        if qa_dir is not None and html is None:
            raise ValueError("--qa-dir requires --verify-html")
        allowed = None
        if isinstance(payload, dict):
            if payload.get("ok") is False or payload.get("rejected_patches") or payload.get("verdict") in {
                "REJECTED_ALL", "REJECTED_PARTIAL"
            }:
                raise ValueError("Cannot apply a rejected critique")
            if "target_files" in payload:
                if not isinstance(payload["target_files"], list):
                    raise ValueError("target_files must be a list")
                allowed = {_resolve_safe_path(proj, name) for name in payload["target_files"]}
        validated, _, buffers, diff = _validate_and_preview_patches(
            proj, raw_patches, max_patches=len(raw_patches), strict_code=True, allowed_files=allowed
        )
        media = [p for p in validated if p["kind"] == "media_regen"]
        targets = [{"section": _ASSET_KIND_MAP[p["asset_kind"]], "name": p["asset_name"]} for p in media]
        regenerate = run_media_regen and bool(media)
        if regenerate:
            spec_path = _resolve_safe_path(proj, "media_spec.json")
            if spec_path in buffers:
                raise ValueError("Cannot edit media_spec.json directly and regenerate media in the same patch")
            original = spec_path.read_bytes().decode("utf-8")
            spec = json.loads(original)
            if not isinstance(spec, dict):
                raise ValueError("media_spec.json must be an object")
            for patch, target in zip(media, targets, strict=True):
                section = spec.setdefault(target["section"], {})
                name = target["name"]
                if isinstance(section.get(name), dict):
                    section[name]["prompt"] = patch["prompt"]
                else:
                    section[name] = patch["prompt"]
            updated = json.dumps(spec, indent=2) + "\n"
            buffers[spec_path] = (original, updated)
            diff += _file_diff("media_spec.json", original, updated)
        else:
            result["pending_media"] = targets
        if html is not None:
            _check_outputs({pj, *buffers, *(allowed or ())}, html)
            if html.suffix.lower() not in {".html", ".htm"} or html.is_relative_to(proj / "assets"):
                raise ValueError("--verify-html must name an HTML file outside project assets")
            if qa_dir is not None:
                qa_path = Path(qa_dir).resolve()
                if qa_path == html or (qa_path.exists() and not qa_path.is_dir()):
                    raise ValueError("--qa-dir must name a separate directory")
    except Exception as exc:
        return {**result, "error": str(exc)}

    changes = {path: new for path, (old, new) in buffers.items() if old != new}
    files = sorted(path.relative_to(proj).as_posix() for path in changes)
    count = len(validated) - len(result["pending_media"])
    result["unified_diff"] = diff
    if dry_run or not count:
        return {**result, "ok": True, "applied_count": count, "changed_files": files}

    verification: dict[str, Any] = {}
    result["verification"] = verification
    phase = "backup"
    try:
        backup = _PatchBackup(proj)
        result["backup_dir"] = str(backup.directory)
        for path in changes:
            backup.save(path)
        if regenerate:
            backup.save_media()
        phase = "source update"
        for path, new in changes.items():
            _replace_text(path, new)

        if regenerate:
            import dstack_media

            phase = "media regeneration"
            report = dstack_media.build_world_media_kit(proj, spec, backend=media_backend, force=False)
            if not report.get("ok"):
                raise ValueError(report.get("error") or report.get("errors") or "world-media failed")
        if html is not None:
            import dstack_cinema

            phase = "bundle backup"
            backup.save_bundle(html)
            phase = "cinema-bundle"
            bundle = dstack_cinema.cinema_bundle(proj, html)
            verification["bundle"] = bundle
            if not bundle.get("ok"):
                raise ValueError(bundle.get("error") or "bundle failed")
            if qa_dir is not None:
                phase = "cinema-qa"
                qa = dstack_cinema.cinema_qa(html, Path(qa_dir).resolve())
                verification["qa"] = qa
                if not qa.get("ok"):
                    raise ValueError(qa.get("error") or "review the verification.qa report")
    except Exception as exc:
        result["error"] = f"{phase} failed: {exc}"
        if phase == "backup":
            return result
        if rollback_on_fail or phase not in {"cinema-bundle", "cinema-qa"}:
            failures = backup.restore()
            result["rolled_back"] = not failures
            if failures:
                result["rollback_errors"] = failures
            return result

    return {
        **result,
        "ok": "error" not in result,
        "applied_count": count,
        "changed_files": files,
        "media_regenerated": targets if regenerate else [],
    }
