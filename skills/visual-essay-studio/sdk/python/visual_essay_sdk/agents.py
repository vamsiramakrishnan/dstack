"""Single-Source-of-Truth Compiler for agents/*.md and ctx.route/v1 DAG Export."""

from __future__ import annotations

import glob
import os
from typing import Any

from . import SKILL_ROOT, StudioError


def _parse_scalar(val: str) -> Any:
    s = val.strip()
    if (s.startswith('"') and s.endswith('"')) or (s.startswith("'") and s.endswith("'")):
        return s[1:-1]
    low = s.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    if s == "[]":
        return []
    try:
        return int(s)
    except ValueError:
        return s


def _parse_agent_md(path: str) -> dict[str, Any]:
    with open(path, encoding="utf-8") as fh:
        raw = fh.read()

    lines = raw.splitlines()
    if not lines or lines[0].strip() != "---":
        raise StudioError(
            "invalid_input",
            f"Agent spec missing YAML frontmatter: {path}",
            hint="Ensure agents/*.md begins with '---' frontmatter.",
        )

    end_idx = -1
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end_idx = i
            break
    if end_idx == -1:
        raise StudioError(
            "invalid_input",
            f"Unclosed YAML frontmatter in agent spec: {path}",
        )

    fm_lines = lines[1:end_idx]
    body = "\n".join(lines[end_idx + 1 :]).strip()

    meta: dict[str, Any] = {}
    current_list_key: str | None = None
    for line in fm_lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("- ") and current_list_key is not None:
            meta[current_list_key].append(_parse_scalar(stripped[2:]))
            continue
        if ":" in line:
            key, rest = line.split(":", 1)
            key = key.strip()
            rest_s = rest.strip()
            if rest_s == "":
                meta[key] = []
                current_list_key = key
            else:
                meta[key] = _parse_scalar(rest_s)
                current_list_key = None

    return {
        "meta": meta,
        "body": body,
        "file_path": os.path.abspath(path),
    }


def _infer_modes(meta: dict[str, Any], body: str) -> list[str]:
    text = " ".join(
        [
            str(meta.get("name", "")),
            str(meta.get("role", "")),
            str(meta.get("description", "")),
            body,
        ]
    ).lower()
    modes: list[str] = []
    if "mode a" in text or "diorama" in text or meta.get("name") in (
        "lead_producer",
        "reference_measurer",
        "shader_printmaker",
        "editorial_typographer",
        "sound_foley",
        "adversarial_qa",
        "blind_eye_reviewer",
    ):
        modes.append("A")
    if "mode b" in text or meta.get("name") in (
        "lead_producer",
        "reference_measurer",
        "sculptor_3d",
        "p5_lens_artist",
        "shader_printmaker",
        "editorial_typographer",
        "sound_foley",
        "adversarial_qa",
        "blind_eye_reviewer",
    ):
        modes.append("B")
    if "mode c" in text or "overlay" in text or meta.get("name") in (
        "lead_producer",
        "reference_measurer",
        "shader_printmaker",
        "editorial_typographer",
        "sound_foley",
        "adversarial_qa",
        "blind_eye_reviewer",
    ):
        modes.append("C")
    return modes or ["A", "B", "C"]


def _load_all_agents() -> list[dict[str, Any]]:
    agents_dir = os.path.join(SKILL_ROOT, "agents")
    if not os.path.isdir(agents_dir):
        raise StudioError(
            "not_found",
            f"Agents directory not found: {agents_dir}",
            hint="Verify visual-essay-studio/agents exists.",
        )
    paths = sorted(glob.glob(os.path.join(agents_dir, "*.md")))
    if not paths:
        raise StudioError("not_found", f"No agent markdown specs found in {agents_dir}.")
    return [_parse_agent_md(p) for p in paths]


def list_agents() -> dict[str, Any]:
    """List every agent's metadata, mode applicability, tool flags, and spec path."""
    loaded = _load_all_agents()
    items: list[dict[str, Any]] = []
    for entry in loaded:
        m = entry["meta"]
        items.append(
            {
                "name": str(m.get("name", "")),
                "role": str(m.get("role", "")),
                "tier": str(m.get("tier", "subagent")),
                "parent": str(m.get("parent", "lead_producer")),
                "modes": _infer_modes(m, entry["body"]),
                "enable_write_tools": bool(m.get("enable_write_tools", False)),
                "enable_mcp_tools": bool(m.get("enable_mcp_tools", False)),
                "enable_subagent_tools": bool(m.get("enable_subagent_tools", False)),
                "max_concurrent_browsers": int(m.get("max_concurrent_browsers", 0)),
                "owned_paths": list(m.get("owned_paths", [])),
                "gates": list(m.get("gates", [])),
                "skills": list(m.get("skills", [])),
                "subskills": list(m.get("subskills", [])),
                "file_path": entry["file_path"],
            }
        )
    return {
        "ok": True,
        "count": len(items),
        "agents": items,
    }


def _on_disk(item: str) -> str:
    """The full path of ``skill:file``. A new agent has no other way to find a skill's files."""
    skill, colon, file = item.partition(":")
    return os.path.join(os.path.dirname(SKILL_ROOT), skill, *file.split("/")) if colon else item


def _build_system_prompt(meta: dict[str, Any], body: str) -> str:
    owned = list(meta.get("owned_paths", []))
    gates = list(meta.get("gates", []))
    skills = list(meta.get("skills", []))
    subskills = list(meta.get("subskills", []))
    max_browsers = int(meta.get("max_concurrent_browsers", 0))

    lines: list[str] = [body, "", "## Compiled Execution Contract"]
    lines.append(f"- **Role**: {meta.get('role', '')}")
    lines.append(f"- **Tier / Parent**: `{meta.get('tier', 'subagent')}` under `{meta.get('parent', 'lead_producer')}`")
    lines.append(f"- **Max Concurrent Browsers**: `{max_browsers}`")
    if owned:
        lines.append("- **Owned Paths (strict write scope)**: " + ", ".join(f"`{p}`" for p in owned))
    else:
        lines.append("- **Owned Paths**: Read-only (no workspace edits)")
    if gates:
        lines.append("- **Required Verification Gates**: " + " | ".join(f"`{g}`" for g in gates))
    if skills:
        lines.append("- **Skills**: " + ", ".join(f"`{s}`" for s in skills))
    if subskills:
        lines.append("- **Read before you start**: " + ", ".join(f"`{_on_disk(str(item))}`" for item in subskills))
    lines.append(f"- **Studio skill folder** (`bin/vstudio` is in it): `{SKILL_ROOT}`")

    return "\n".join(lines).strip()


def compile_subagents(names: list[str] | None = None) -> dict[str, Any]:
    """Compile agents/*.md into the arguments of Antigravity's define_subagent.

    The field names are the ones the tool accepts. It rejects the snake_case names that Antigravity's docs still list.
    """
    loaded = _load_all_agents()
    by_name = {str(e["meta"].get("name", "")): e for e in loaded}

    if names is not None:
        missing = [n for n in names if n not in by_name]
        if missing:
            raise StudioError(
                "not_found",
                f"Unknown agent name(s): {', '.join(missing)}",
                hint=f"Available agents: {', '.join(sorted(by_name.keys()))}",
            )
        selected = [by_name[n] for n in names]
    else:
        selected = loaded

    compiled: list[dict[str, Any]] = []
    for entry in selected:
        m = entry["meta"]
        compiled.append(
            {
                "Name": str(m.get("name", "")),
                "Description": str(m.get("description", "")),
                "SystemPrompt": _build_system_prompt(m, entry["body"]),
                "EnableWriteTools": bool(m.get("enable_write_tools", False)),
                "EnableMCPTools": bool(m.get("enable_mcp_tools", False)),
                "EnableSubagentTools": bool(m.get("enable_subagent_tools", False)),
            }
        )

    return {
        "ok": True,
        "count": len(compiled),
        "subagents": compiled,
    }


def export_ctx_route(mode: str = "A", goal: str = "Build visual essay") -> dict[str, Any]:
    """Emit a ctx.route/v1 orchestration DAG tailored for Mode A, B, or C."""
    mode_norm = mode.strip().upper()
    if mode_norm not in ("A", "B", "C"):
        raise StudioError(
            "invalid_input",
            f"Unsupported mode {mode!r}; expected 'A', 'B', or 'C'.",
            hint="Mode A = Explorable 3D Diorama, Mode B = Mechanical Explainer, Mode C = Open-Web Photo Overlays.",
        )

    clean_goal = goal.strip() or "Build visual essay"
    nodes: list[dict[str, Any]] = [
        {
            "id": "measure_refs",
            "goal": (
                f"[{clean_goal}] Inspect reference media via vstudio essay observe / overlays.inspect_photo "
                "and return zero-adjective O1..O8 facts (or Mode C photo_reading.json)."
            ),
            "role": "explore",
            "min_tier": "economy",
            "needs": ["search", "inspect", "read"],
            "deps": [],
            "est_input_tokens": 12000,
            "est_output_tokens": 2000,
        }
    ]

    if mode_norm == "A":
        nodes.append(
            {
                "id": "plan_and_materials",
                "goal": (
                    f"[{clean_goal}] Mode A: Author aesthetics.md->design.md->motion.md->taste.md, run vstudio essay compile, "
                    "lock style_bible.png + concept blueprints, and generate seamless PBR swatch atlases via materials.batch_build_pbr."
                ),
                "role": "architect",
                "min_tier": "frontier",
                "prefer": "strong",
                "needs": ["plan", "design", "code"],
                "deps": ["measure_refs"],
                "targets": ["aesthetics.md", "design.md", "motion.md", "taste.md", "src/worldData.js", "src/materials.js"],
                "est_input_tokens": 28000,
                "est_output_tokens": 6000,
            }
        )
        wave1_ids = ["build_diorama_stages", "build_world_shader", "build_editorial_hud", "build_soundtrack"]
        nodes.extend(
            [
                {
                    "id": "build_diorama_stages",
                    "goal": f"[{clean_goal}] Build multi-sided 360-degree 3D diorama stages from concept blueprints and PBR Craft maps.",
                    "role": "implement",
                    "min_tier": "standard",
                    "needs": ["implement", "code", "threejs"],
                    "deps": ["plan_and_materials"],
                    "targets": ["src/stages/*.js"],
                    "est_input_tokens": 24000,
                    "est_output_tokens": 6000,
                },
                {
                    "id": "build_world_shader",
                    "goal": f"[{clean_goal}] Implement worldEngine.js lighting, orbit/inspect camera, and matte look-dev passes.",
                    "role": "implement",
                    "min_tier": "standard",
                    "needs": ["implement", "code", "webgl"],
                    "deps": ["plan_and_materials"],
                    "targets": ["src/elements/ditherPass.js", "src/elements/sparkWake.js"],
                    "est_input_tokens": 20000,
                    "est_output_tokens": 4500,
                },
                {
                    "id": "build_editorial_hud",
                    "goal": f"[{clean_goal}] Author archival cardstock HUD, era tabs, and quiet serif titles with zero hex literals.",
                    "role": "implement",
                    "min_tier": "standard",
                    "needs": ["implement", "code", "html"],
                    "deps": ["plan_and_materials"],
                    "targets": ["index.template.html", "src/elements/editorial.js"],
                    "est_input_tokens": 18000,
                    "est_output_tokens": 4000,
                },
                {
                    "id": "build_soundtrack",
                    "goal": f"[{clean_goal}] Generate timing.json (+1f foley offset) and 48kHz stereo WAV bed via audio.synthesize_wav.",
                    "role": "implement",
                    "min_tier": "economy",
                    "needs": ["implement", "audio"],
                    "deps": ["plan_and_materials"],
                    "targets": ["timing.json", "soundtrack.mjs", "src/elements/audio.js"],
                    "est_input_tokens": 10000,
                    "est_output_tokens": 2500,
                },
            ]
        )
    elif mode_norm == "B":
        nodes.append(
            {
                "id": "plan_and_compile",
                "goal": (
                    f"[{clean_goal}] Mode B: Author 4-file spec DAG + mechanisms.md, validate, build visual_option_lab.html fork, "
                    "and run vstudio essay compile to freeze src/tokens.js & element-bus.js."
                ),
                "role": "architect",
                "min_tier": "frontier",
                "prefer": "strong",
                "needs": ["plan", "design", "code"],
                "deps": ["measure_refs"],
                "targets": ["aesthetics.md", "design.md", "motion.md", "taste.md", "mechanisms.md", "src/contracts/element-bus.js"],
                "est_input_tokens": 30000,
                "est_output_tokens": 6500,
            }
        )
        wave1_ids = ["build_specimen_3d", "build_p5_lenses", "build_bayer_shader", "build_editorial_pins", "build_soundtrack"]
        nodes.extend(
            [
                {
                    "id": "build_specimen_3d",
                    "goal": f"[{clean_goal}] Sculpt sunlit grayscale offscreen FBO specimen3d.js with (1,0,1) locus encoding and 4A faceplates.",
                    "role": "implement",
                    "min_tier": "standard",
                    "needs": ["implement", "code", "threejs"],
                    "deps": ["plan_and_compile"],
                    "targets": ["src/elements/specimen3d.js"],
                    "est_input_tokens": 22000,
                    "est_output_tokens": 5000,
                },
                {
                    "id": "build_p5_lenses",
                    "goal": f"[{clean_goal}] Build deterministic 100% opaque p5.js data-microscope lenses with K52 Break-It counterfactuals.",
                    "role": "implement",
                    "min_tier": "standard",
                    "needs": ["implement", "code", "p5js"],
                    "deps": ["plan_and_compile"],
                    "targets": ["src/lenses/lens_*.js"],
                    "est_input_tokens": 18000,
                    "est_output_tokens": 4500,
                },
                {
                    "id": "build_bayer_shader",
                    "goal": f"[{clean_goal}] Implement 8x8 WebGL2 Bayer ditherPass.js with 1px ink outline and seek-invariant film pulse.",
                    "role": "implement",
                    "min_tier": "standard",
                    "needs": ["implement", "code", "webgl"],
                    "deps": ["plan_and_compile"],
                    "targets": ["src/elements/ditherPass.js", "src/elements/sparkWake.js"],
                    "est_input_tokens": 18000,
                    "est_output_tokens": 4000,
                },
                {
                    "id": "build_editorial_pins",
                    "goal": f"[{clean_goal}] Implement var(--token) Z-split typography, outside-silhouette 45-deg specimen pins, and verbatim essay HTML.",
                    "role": "implement",
                    "min_tier": "standard",
                    "needs": ["implement", "code", "html"],
                    "deps": ["plan_and_compile"],
                    "targets": ["index.template.html", "src/elements/editorial.js", "src/elements/specimenPins.js", "src/elements/marginalia.js"],
                    "est_input_tokens": 20000,
                    "est_output_tokens": 4500,
                },
                {
                    "id": "build_soundtrack",
                    "goal": f"[{clean_goal}] Generate timing.json (+1f foley offset) and 48kHz stereo WAV bed via audio.synthesize_wav.",
                    "role": "implement",
                    "min_tier": "economy",
                    "needs": ["implement", "audio"],
                    "deps": ["plan_and_compile"],
                    "targets": ["timing.json", "soundtrack.mjs", "src/elements/audio.js"],
                    "est_input_tokens": 10000,
                    "est_output_tokens": 2500,
                },
            ]
        )
    else:  # Mode C
        nodes.append(
            {
                "id": "compile_overlay_spec",
                "goal": (
                    f"[{clean_goal}] Mode C: Compile Omni photo_reading.json via overlays.compile_prompt(--live-dom-text), "
                    "generate Nano Banana creative overlay plates, and lock substrate tokens."
                ),
                "role": "architect",
                "min_tier": "frontier",
                "prefer": "strong",
                "needs": ["plan", "design", "image"],
                "deps": ["measure_refs"],
                "targets": ["photo_reading.json", "overlay_spec.json", "aesthetics.md", "design.md"],
                "est_input_tokens": 22000,
                "est_output_tokens": 4500,
            }
        )
        wave1_ids = ["build_overlay_compositor", "build_safe_zone_type", "build_soundtrack"]
        nodes.extend(
            [
                {
                    "id": "build_overlay_compositor",
                    "goal": f"[{clean_goal}] Implement Mode C diptych / depth-peel living plate compositor with deterministic window.renderAt(t).",
                    "role": "implement",
                    "min_tier": "standard",
                    "needs": ["implement", "code", "webgl"],
                    "deps": ["compile_overlay_spec"],
                    "targets": ["src/elements/ditherPass.js", "src/main.js"],
                    "est_input_tokens": 18000,
                    "est_output_tokens": 4000,
                },
                {
                    "id": "build_safe_zone_type",
                    "goal": f"[{clean_goal}] Mount live vector DOM typography & Rough.js marginalia strictly inside verified safe_negative_zones.",
                    "role": "implement",
                    "min_tier": "standard",
                    "needs": ["implement", "code", "html"],
                    "deps": ["compile_overlay_spec"],
                    "targets": ["index.template.html", "src/elements/editorial.js", "src/elements/marginalia.js"],
                    "est_input_tokens": 16000,
                    "est_output_tokens": 3500,
                },
                {
                    "id": "build_soundtrack",
                    "goal": f"[{clean_goal}] Generate timing.json (+1f foley offset) and 48kHz stereo WAV bed via audio.synthesize_wav.",
                    "role": "implement",
                    "min_tier": "economy",
                    "needs": ["implement", "audio"],
                    "deps": ["compile_overlay_spec"],
                    "targets": ["timing.json", "soundtrack.mjs", "src/elements/audio.js"],
                    "est_input_tokens": 10000,
                    "est_output_tokens": 2500,
                },
            ]
        )

    nodes.extend(
        [
            {
                "id": "adversarial_qa_gate",
                "goal": (
                    f"[{clean_goal}] Run single-browser sequential QA: vstudio essay gate --full, capture, CIE Lab measure, "
                    + ("overlays.audit_overlay O3/O4, " if mode_norm == "C" else "")
                    + "slop-gate, and seek-gate."
                ),
                "role": "verify",
                "min_tier": "economy",
                "needs": ["test", "verify", "browser"],
                "deps": wave1_ids,
                "targets": ["review/*"],
                "est_input_tokens": 14000,
                "est_output_tokens": 2200,
            },
            {
                "id": "blind_eye_review",
                "goal": f"[{clean_goal}] Perform blind A/B review against .essay/review-packet.md and emit verdict.json for review-verify.",
                "role": "review",
                "min_tier": "frontier",
                "needs": ["review", "vision"],
                "deps": ["adversarial_qa_gate"],
                "est_input_tokens": 16000,
                "est_output_tokens": 1500,
            },
            {
                "id": "master_cinema_mp4",
                "goal": f"[{clean_goal}] Render deterministic Director's Cut MP4 and verify motion-gate + audio-gate (<= -2.0 dBTP).",
                "role": "verify",
                "min_tier": "standard",
                "needs": ["render", "verify"],
                "deps": ["blind_eye_review"],
                "est_input_tokens": 12000,
                "est_output_tokens": 1800,
            },
        ]
    )

    return {
        "ok": True,
        "mode": mode_norm,
        "schema": "ctx.route/v1",
        "nodes": nodes,
    }
