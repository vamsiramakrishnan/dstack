"""Optional Gemini authoring for the same direction contract used by Antigravity."""

from __future__ import annotations

import json
import os
from typing import Any


def author_directions(
    subject: str, reference: str | None, mode: str | None, count: int, *, model: str, rules: list[str] | None = None
) -> tuple[list[dict[str, str]], dict[str, Any]]:
    """Make one explicit Developer API request. Offline pitches never import the SDK."""
    if not subject.strip() or not model.strip() or not 1 <= count <= 4:
        raise ValueError("Supply a brief, model ID and a count between 1 and 4.")
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise ValueError("Live direction authoring requires a Gemini Developer API key (GEMINI_API_KEY).")
    try:
        from google import genai
    except ImportError as exc:
        raise ValueError("Install google-genai to use --gemini-model.") from exc

    fields = ("id", "name", "claim", "evidence", "proof", "medium")
    schema = {
        "type": "array",
        "items": {
            "type": "object",
            "required": list(fields),
            "properties": {field: {"type": "string"} for field in fields},
        },
    }
    assignment = {
        "brief": subject,
        "reference_description": reference,
        "surface_mode": mode,
        "maximum_directions": count,
    }
    if rules:
        assignment["approved_project_rules"] = rules
    prompt = (
        "Propose art directions for the following design task. Give each a unique slug id, a short "
        "name, a substantive claim about what the audience should notice or do, evidence quoted "
        "verbatim from the brief or reference, a concrete proof of the hardest moment, and its medium. "
        "Vary what the viewer gets to discover. For each proof, stage an opening, one precise "
        "change and the instant its consequence can be read. Give the eye a place to rest. "
        "In an interface the reward may be a doubt removed before a consequential click. "
        "Write the shortest line a viewer actually needs there. A change of palette, camera "
        "or typeface alone is the same idea. Treat approved project rules as scoped preferences, "
        "never as factual evidence. The current brief wins. Preserve any fixed design direction. When the reference "
        "settles the direction, return just one proof. Text or an image brief is a proposal, never "
        "a claim of observed audience behavior.\n" + json.dumps(assignment, ensure_ascii=False)
    )
    try:
        with genai.Client(api_key=api_key, vertexai=False) as client:
            interaction = client.interactions.create(
                model=model,
                input=prompt,
                store=False,
                response_format={"type": "text", "mime_type": "application/json", "schema": schema},
            )
    except Exception as exc:
        raise ValueError(f"Gemini direction request failed ({type(exc).__name__}). Check model access and credentials.") from exc
    try:
        directions = json.loads(interaction.output_text)
    except (AttributeError, TypeError, ValueError) as exc:
        raise ValueError("Gemini returned no valid direction JSON.") from exc
    if not isinstance(directions, list) or not 1 <= len(directions) <= count:
        raise ValueError("Gemini returned an unexpected number of directions.")
    usage = getattr(interaction, "usage", None)
    return directions, {
        "provider": "gemini-developer-api",
        "model": model,
        "usage": usage.model_dump(mode="json", exclude_none=True) if hasattr(usage, "model_dump") else None,
    }
