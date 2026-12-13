"""Credentials alone must never select a paid backend on a local-capable command."""

import json
import sys
from pathlib import Path
from unittest.mock import patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import dstack_cli
import dstack_darkroom


def test_selectable_backends_default_to_local():
    parser = dstack_cli.build_parser()
    commands = [
        "decompose i --out-dir o",
        "taste m add i",
        "taste m score i",
        "taste m antipode",
        "jury i",
        "gate-render index.html --genome g --out-png i",
        "clay-bake --out-dir o",
        "critique-patch i project",
    ]
    for command in commands:
        args = command.split()
        assert parser.parse_args(args).backend == "local", command
        for backend in ("gemini", "auto"):
            assert parser.parse_args([*args, "--backend", backend]).backend == backend
    assert parser.parse_args("rebake i --out o".split()).jury_backend == "local"
    media = "apply-patch p.json project --run-media-regen".split()
    assert parser.parse_args(media).media_backend == "local"
    assert parser.parse_args([*media, "--media-backend", "gemini"]).media_backend == "gemini"


def test_configured_key_does_not_send_an_image_by_default(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("GEMINI_API_KEY", "test-only")
    image = tmp_path / "plate.png"
    Image.new("RGB", (32, 32), "white").save(image)
    args = ["decompose", str(image), "--out-dir", str(tmp_path / "layers")]
    with patch.object(dstack_darkroom, "_nb3_interactions_post", side_effect=ValueError("mock live call")) as post:
        assert dstack_cli.main(args) == 0
        assert json.loads(capsys.readouterr().out)["backend"] == "local-offline-decompose"
        post.assert_not_called()
        assert dstack_cli.main([*args, "--backend", "auto"]) == 2
        post.assert_called_once()
        assert json.loads(capsys.readouterr().err)["error"] == "mock live call"


def test_explicit_live_critic_without_credentials_returns_json(tmp_path, monkeypatch, capsys):
    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GEMINI_ACCESS_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    image = tmp_path / "render.png"
    Image.new("RGB", (64, 64), "white").save(image)
    (tmp_path / "tokens.json").write_text("{}")
    assert dstack_cli.main(["critique-patch", str(image), str(tmp_path), "--backend", "gemini"]) == 2
    error = json.loads(capsys.readouterr().err)
    assert not error["ok"]
    assert "GEMINI_API_KEY" in error["error"]
