"""Inspect the actual outbound Interactions inputs. No provider calls."""

import base64
import io
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import dstack_darkroom
import dstack_media
import dstack_product
import dstack_studio
import dstack_transmute


@pytest.fixture
def plate(tmp_path):
    image = Image.new("RGB", (120, 160), "#062742")
    draw = ImageDraw.Draw(image)
    for x in range(80, 120, 4):
        draw.rectangle((x, 6, x + 1, 145), fill="#81d4bb")
    path = tmp_path / "a-private-client-name.png"
    image.save(path)
    return path


@pytest.fixture
def capture(monkeypatch, plate):
    requests = []
    png = base64.b64encode(plate.read_bytes()).decode()

    def send(payload, **kwargs):
        requests.append(payload)
        response = {"type": "image", "mime_type": "image/png", "data": png}
        return {
            "id": f"shot-{len(requests)}",
            "steps": [{"type": "model_output", "content": [response]}],
        }, 0.01

    def no_sdk(**kwargs):
        raise ImportError

    monkeypatch.setattr(dstack_media, "_get_genai_client", no_sdk)
    monkeypatch.setattr(dstack_darkroom, "_resolve_gemini_api_key", lambda: "fake")
    monkeypatch.setattr(dstack_darkroom, "_nb3_interactions_post", send)
    return requests


def test_shot_uses_measured_asymmetry_and_numbered_roles_in_the_actual_payload(tmp_path, plate, capture):
    dna_path = tmp_path / "dna.json"
    dna = dstack_studio.extract_world_dna([plate], dna_path)
    assert dna["per_image_measurements"][0]["quiet_edge"] == "left"
    assert not dna["prompt_directives"]["camera_optics"]
    surface = tmp_path / "enamel.png"
    Image.new("RGB", (64, 64), "red").save(surface)
    brief = "A chip in the blue enamel catches a red reflection. Leave the left third open for “Kiln 4”."
    result = dstack_studio.shoot_plate(
        brief,
        tmp_path / "frame.png",
        refs=[("material", surface), ("composition", plate)],
        dna_path=dna_path,
        palette="#003654,#E96419",
        aspect_ratio="9:16",
        backend="gemini",
    )
    assert len(capture) == 1
    material, composition, text = capture[0]["input"]
    assert base64.b64decode(material["data"]) == surface.read_bytes()
    assert base64.b64decode(composition["data"]) == plate.read_bytes()
    prompt = text["text"]
    assert prompt == result["compiled_prompt"] and prompt.startswith(brief)
    assert "Image 1 [role=material]" in prompt and "Image 2 [role=composition]" in prompt
    assert "left third relatively quiet" in prompt and "9:16" in prompt
    assert "#003654, #E96419" in prompt and plate.name not in prompt
    # Earlier payloads imposed daylight, deep focus and ZERO text on every brief.
    for imposed in ("f/8", "f/11", "daylight", "ZERO", "bokeh", "limewash", "ANTI-SLOP"):
        assert imposed not in prompt


def test_session_only_revision_and_masked_edit_keep_registration(tmp_path, plate, capture):
    session = tmp_path / "turns.json"
    first = tmp_path / "frame.png"
    dstack_studio.shoot_plate("A lamp over wet asphalt", first, backend="gemini", session_path=session)
    dstack_studio.shoot_plate(
        "Change only the reflection to amber.", tmp_path / "next.png", backend="gemini", session_path=session
    )
    assert capture[1]["previous_interaction_id"] == "shot-1"
    assert "previous frame" in capture[1]["input"] and "camera position" in capture[1]["input"]
    mask = tmp_path / "mask.png"
    Image.new("L", (120, 160), 255).save(mask)
    dstack_studio.shoot_plate(
        "Repair the shade",
        tmp_path / "repair.png",
        refs=[str(first), ("lighting", plate)],
        mask_path=mask,
        session_path=session,
        backend="gemini",
    )
    assert len(capture) == 3
    base, light, mask_image, request = capture[-1]["input"]
    assert base["annotations"][0]["reference_type"] == "base_image"
    assert base64.b64decode(light["data"]) == plate.read_bytes()
    assert mask_image["annotations"][0]["reference_type"] == "mask"
    assert "Image 3 is the mask" in request["text"] and "Preserve black areas" in request["text"]
    assert json.loads(session.read_text())["turns"][-1]["compiled_prompt"] == request["text"]


def test_dna_material_and_composition_reach_sdk_without_overriding_lighting(tmp_path, plate, monkeypatch):
    requests = []

    def create(**kwargs):
        requests.append(kwargs)
        return SimpleNamespace(output_image=SimpleNamespace(data=base64.b64encode(plate.read_bytes()).decode()))

    fake = SimpleNamespace(interactions=SimpleNamespace(create=create))
    monkeypatch.setattr(dstack_media, "_get_genai_client", lambda **kwargs: fake)
    dna = tmp_path / "dna.json"
    dna.write_text(
        json.dumps(
            {
                "prompt_directives": {"lighting_directive": "harsh midday sun"},
                "art_direction_analysis": {
                    "material_pairings": ["A narrow rim of solder between two glass planes"],
                    "compositional_operators": ["Crop through the far pane"],
                },
            }
        )
    )
    result = dstack_studio.shoot_plate(
        "A stained glass repair at dusk",
        tmp_path / "shot.png",
        refs=[("lighting", plate)],
        dna_path=dna,
        backend="gemini",
    )
    assert len(requests) == 1
    prompt = requests[0]["input"][-1]["text"]
    assert prompt == result["compiled_prompt"]
    assert "rim of solder" in prompt and "Crop through the far pane" in prompt
    assert "harsh midday sun" not in prompt


def test_web_prompt_keeps_brief_ratio_and_zero_across_custom_treatments(tmp_path, capture):
    brief = "Operators must distinguish a zero balance from missing data."
    directions = [{"prompt": "Use one ledger line."}, {"prompt": "Put the amount beside the account name."}]
    result = dstack_transmute.dream_web_studies(
        brief,
        tmp_path,
        data={"metrics": [{"label": "Unpaid", "value": 0, "unit": "AUD"}], "secret": "test-only"},
        directions=directions,
        aspect_ratio="9:16",
        backend="gemini",
    )
    assert len(capture) == 2
    assert sorted(item["input"] for item in capture) == sorted(study["prompt"] for study in result["studies"])
    for item in capture:
        prompt = item["input"]
        assert brief in prompt and "9:16" in prompt and "16:9" not in prompt
        assert '"value":0' in prompt and "AUD" in prompt and "test-only" not in prompt
        assert sum(d["prompt"] in prompt for d in directions) == 1


def test_web_uses_the_same_validated_pitch_as_the_direction_board(tmp_path, capture):
    brief = "Compare cloud water before and after condensation."
    board = dstack_product.pitch_visual_worlds(brief, mode="read", count=2)
    board["project_rules"] = ["Keep unit labels beside each value."]
    result = dstack_transmute.dream_web_studies(brief, tmp_path, directions=board, backend="gemini")
    assert result["mode"] == "read" and len(capture) == 2
    for world, study in zip(board["worlds"], result["studies"], strict=True):
        assert world["id"] == study["id"] and world["medium"] in study["prompt"]
        assert world["claim"] in study["prompt"] and brief in study["prompt"]
        assert board["project_rules"][0] in study["prompt"]
        assert study["viewer_test"] == world["viewer_test"] and study["viewer_test"] not in study["prompt"]
        assert "rag paper" not in study["prompt"] and "watercolor" not in study["prompt"]
    with pytest.raises(ValueError, match="different brief"):
        dstack_transmute.dream_web_studies("A different project", tmp_path, directions=board, backend="gemini")
    assert len(capture) == 2


def test_world_swatches_pay_for_a_style_board_only_when_requested(tmp_path, capture):
    spec = {"pbr_size": 32, "swatches": {"mesh": {"prompt": "Red knitted mesh", "size": [32, 32]}}}
    result = dstack_media.build_world_media_kit(tmp_path, spec, backend="gemini")
    assert result["ok"] and result["style_bible"]["skipped"]
    assert len(capture) == 1 and capture[0]["input"].startswith("Red knitted mesh")
    spec["style_bible_prompt"] = "Show weave density increasing from left to right"
    assert dstack_media.build_world_media_kit(tmp_path, spec, backend="gemini")["ok"]
    assert len(capture) == 3 and capture[1]["input"] == spec["style_bible_prompt"]
    board, cue = capture[2]["input"]
    assert Image.open(io.BytesIO(base64.b64decode(board["data"]))).format == "JPEG"
    assert "Image 1 [role=material]" in cue["text"]


def test_scaffold_preserves_study_values_without_inventing_an_unrelated_run(tmp_path, plate):
    data = {
        "title": "Settled & pending",
        "metrics": [{"label": "Unpaid", "value": 0, "unit": "AUD"}],
        "caption": "Balance after <settlement>.",
        "controls": ["Reconcile", "Request correction"],
    }
    result = dstack_transmute.transmute_web_study(plate, tmp_path / "with-data", data=data)
    source = Path(result["scaffold_html"]).read_text()
    assert "<h1>Settled &amp; pending</h1>" in source
    assert "0 AUD" in source and "Balance after &lt;settlement&gt;." in source
    assert "disabled>Request correction</button>" in source and "data-filter=" not in source
    result = dstack_transmute.transmute_web_study(plate, tmp_path / "empty")
    source = Path(result["scaffold_html"]).read_text()
    assert "12.4 km" not in source and "Unmasked Semantic Callout" not in source
