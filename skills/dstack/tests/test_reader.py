import base64
import io
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from PIL import Image, ImageCms, PngImagePlugin

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import dstack_reader


class ProofReaderTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.proof = self.root / "candidate-winner-private.png"
        self.ballot = self.root / "ballot.html"
        pnginfo = PngImagePlugin.PngInfo()
        pnginfo.add_text("answer_key", "secret-production-notes")
        profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
        Image.new("RGBA", (6, 4), (230, 24, 100, 128)).save(self.proof, pnginfo=pnginfo, icc_profile=profile)
        self.question = "Which appears first?"
        self.choices = ["The ink mark", "The paper edge", "Cannot tell"]

    def test_ballot_only_discloses_rendered_pixels_and_public_fields(self):
        unsafe_label = '<script>alert("x")</script>'
        choices = [unsafe_label, "Paper"]
        with patch.object(dstack_reader, "_gemini_read", side_effect=AssertionError("network call")):
            report = dstack_reader.read_proof(self.proof, self.question, choices, ballot_path=self.ballot)
            same = dstack_reader.read_proof(self.proof, self.question, choices, ballot_path=self.ballot)
        self.assertEqual(report["ballot_id"], same["ballot_id"])
        self.assertEqual(report["status"], "awaiting_human")
        self.assertNotIn("observation", report)
        page = self.ballot.read_text()
        self.assertNotIn(unsafe_label, page)
        self.assertNotIn(self.proof.name, page)
        encoded = re.search('data:image/png;base64,([^"]+)', page).group(1)
        with Image.open(io.BytesIO(base64.b64decode(encoded))) as im:
            self.assertFalse(im.info)
            self.assertEqual(im.size, (6, 4))
            self.assertEqual(im.mode, "RGB")
            self.assertEqual(im.getpixel((0, 0)), (242, 139, 177))
        with self.assertRaisesRegex(ValueError, "already exists"):
            dstack_reader.read_proof(self.proof, "Another question?", choices, ballot_path=self.ballot)

    def test_gemini_sends_only_the_public_question_options_and_pixels(self):
        client_factory = MagicMock()
        create = client_factory.return_value.__enter__.return_value.decisions.create
        create.return_value = SimpleNamespace(answers={"observation": SimpleNamespace(
            choice="option_2", confidence=0.45, probabilities={"option_1": 0.35, "option_2": 0.45, "option_3": 0.2},
        )})
        google = SimpleNamespace(genai=SimpleNamespace(Client=client_factory))
        with patch.dict(sys.modules, {"google": google}), patch.dict(os.environ, {"GEMINI_API_KEY": "mock"}):
            report = dstack_reader.read_proof(self.proof, self.question, self.choices, backend="gemini", ballot_path=self.ballot)
            create.assert_called_once()
            req = create.call_args.kwargs
            self.assertEqual(set(req), {"model", "input", "questions"})
            self.assertEqual(req["model"], "gemini-decision-1")
            self.assertEqual(req["questions"]["observation"], {"type": "choice", "criteria": report["choices"], "instructions": self.question})
            self.assertEqual(len(req["input"]), 1)
            self.assertEqual(req["input"][0]["mime_type"], "image/png")
            self.assertIn(req["input"][0]["data"], self.ballot.read_text())
            self.assertNotIn(b"secret-production-notes", base64.b64decode(req["input"][0]["data"]))
            self.assertEqual(report["observation"]["answer"], "The paper edge")
            self.assertEqual(report["observation"]["confidence"], 0.45)
            self.assertNotIn("approved", report)
            self.assertNotIn("0.45", self.ballot.read_text())
            create.return_value.answers["observation"].choice = "other"
            with self.assertRaisesRegex(ValueError, "invalid choice response"):
                dstack_reader.read_proof(self.proof, self.question, self.choices, backend="gemini")

    def test_invalid_input_fails_locally(self):
        with patch.object(dstack_reader, "_gemini_read", side_effect=AssertionError("network call")):
            for choices in (["Same", " same "], ["one"], ["", "valid"]):
                with self.assertRaises(ValueError):
                    dstack_reader.read_proof(self.proof, self.question, choices, backend="gemini")
            with self.assertRaisesRegex(ValueError, "Supply --ballot"):
                dstack_reader.read_proof(self.proof, self.question, self.choices)
        with patch.dict(os.environ, {}, clear=True), self.assertRaisesRegex(ValueError, "API key"):
            dstack_reader.read_proof(self.proof, self.question, self.choices, backend="gemini")


if __name__ == "__main__":
    unittest.main()
