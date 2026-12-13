"""Ask a public forced-choice question about one rendered proof."""

from __future__ import annotations

import base64
import hashlib
import html
import io
import json
import os
from pathlib import Path
from typing import Any

from PIL import Image, ImageCms, ImageOps


def _rendered_png(path: Path | io.BytesIO) -> bytes:
    with Image.open(path) as source:
        if getattr(source, "is_animated", False):
            raise ValueError("Select one representative frame from the animation.")
        oriented = ImageOps.exif_transpose(source)
        rgba = oriented.convert("RGBA")
        image = rgba
        if profile := oriented.info.get("icc_profile"):
            # Preserve the display colors without forwarding an author's profile metadata.
            color_mode = oriented.mode if oriented.mode in ("CMYK", "LAB", "L") else "RGB"
            try:
                image = ImageCms.profileToProfile(
                    oriented.convert(color_mode), io.BytesIO(profile), ImageCms.createProfile("sRGB"), outputMode="RGB",
                )
            except ImageCms.PyCMSError as exc:
                raise ValueError("Export a proof with a valid color profile or sRGB pixels.") from exc
        visible = Image.new("RGB", oriented.size, "white")
        visible.paste(image, mask=rgba.getchannel("A"))
        output = io.BytesIO()
        visible.save(output, format="PNG")
    return output.getvalue()


def _write_ballot(path: Path, image: str, question: str, options: dict[str, str], ballot_id: str) -> None:
    choices = "\n".join(
        f'<label><input type="radio" required name="choice" value="{key}"> {html.escape(value)}</label>'
        for key, value in options.items()
    )
    document = f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Proof review</title>
<style>body{{font:1rem/1.5 system-ui,sans-serif;max-width:75rem;margin:2rem auto;padding:0 1rem}}
img{{display:block;max-width:100%;height:auto}}fieldset{{margin:1rem 0}}label{{display:block;padding:.25rem}}</style>
<main><img alt="Design proof under review" src="data:image/png;base64,{image}">
<form id="review" data-ballot="{ballot_id}"><fieldset><legend>{html.escape(question)}</legend>
{choices}</fieldset><button>Download response</button></form></main>
<script>
document.getElementById("review").addEventListener("submit", event => {{
  event.preventDefault();
  const form = event.currentTarget;
  const option = form.querySelector("input:checked");
  const result = {{ballot_id: form.dataset.ballot, question: form.querySelector("legend").textContent,
    choice: option.value, answer: option.parentElement.textContent.trim(), reader: "human"}};
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([JSON.stringify(result, null, 2)], {{type:"application/json"}}));
  link.download = "proof-response.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}});
</script></html>"""
    if path.suffix.lower() not in (".html", ".htm"):
        raise ValueError("Give the ballot an .html filename.")
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("x", encoding="utf-8") as out:
            out.write(document)
    except FileExistsError:
        if path.read_text(encoding="utf-8") != document:
            raise ValueError(f"Ballot already exists for another question or frame: {path}") from None


def _gemini_read(image: str, question: str, options: dict[str, str]) -> dict[str, Any]:
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise ValueError("The Gemini reader requires a Gemini Developer API key (GEMINI_API_KEY).")
    try:
        from google import genai
    except ImportError as exc:
        raise ValueError("Install google-genai 3.2 or later to use the Gemini reader.") from exc

    model = "gemini-decision-1"
    try:
        with genai.Client(api_key=api_key, vertexai=False, http_options={"api_version": "v1beta"}) as client:
            decision = client.decisions.create(
                model=model,
                input=[{"type": "image", "mime_type": "image/png", "data": image}],
                questions={"observation": {"type": "choice", "instructions": question, "criteria": options}},
            )
    except Exception as exc:
        raise ValueError(f"Gemini Decision request failed ({type(exc).__name__}).") from exc
    try:
        observation = decision.answers["observation"]
        choice = observation.choice
        confidence = float(observation.confidence)
        probabilities = {k: float(v) for k, v in observation.probabilities.items()}
        if (choice not in options or not 0 <= confidence <= 1 or probabilities.keys() != options.keys()
                or not all(0 <= v <= 1 for v in probabilities.values())):
            raise ValueError("Invalid decision values.")
    except (AttributeError, TypeError, KeyError, ValueError) as exc:
        raise ValueError("Gemini returned an invalid choice response.") from exc
    return {"reader": "gemini", "model": model, "choice": choice, "answer": options[choice],
            "confidence": confidence, "probabilities": probabilities}


def read_proof(
    image_path: str | Path, question: str, choices: list[str], *,
    backend: str = "local", ballot_path: str | Path | None = None,
) -> dict[str, Any]:
    """Return an unscored observation. Only the gemini backend contacts a model."""
    if backend not in {"gemini", "local"}:
        raise ValueError("Choose the local or gemini reader backend.")
    if backend == "local" and ballot_path is None:
        raise ValueError("Supply --ballot PATH.html for the local human reader.")
    if not isinstance(question, str) or not question.strip():
        raise ValueError("Supply the public question to show the reader.")
    if not isinstance(choices, (list, tuple)) or not 2 <= len(choices) <= 255:
        raise ValueError("Supply 2 to 255 choices.")
    if any(not isinstance(c, str) or not c.strip() for c in choices):
        raise ValueError("Each choice needs a public label.")
    question = question.strip()
    options = {f"option_{i}": text.strip() for i, text in enumerate(choices, start=1)}
    if len({v.casefold() for v in options.values()}) != len(options):
        raise ValueError("Choices must be distinct.")
    png = _rendered_png(Path(image_path))
    if backend == "gemini" and len(png) > 15_000_000:
        raise ValueError("Use a frame below 15 MB after PNG conversion for inline Gemini input.")
    image = base64.b64encode(png).decode("ascii")
    content_hash = hashlib.sha256(png).hexdigest()
    ballot_id = hashlib.sha256(json.dumps([content_hash, question, options]).encode()).hexdigest()
    report = {"ok": True, "command": "read-proof", "backend": backend, "ballot_id": ballot_id,
              "image_sha256": content_hash, "question": question, "choices": options,
              "scope": "Single reader observation. The design team decides how to use it."}
    if ballot_path is not None:
        _write_ballot(Path(ballot_path), image, question, options, ballot_id)
        report["ballot"] = str(ballot_path)
    if backend == "local":
        report["status"] = "awaiting_human"
    else:
        report.update(status="observed", observation=_gemini_read(image, question, options))
    return report
