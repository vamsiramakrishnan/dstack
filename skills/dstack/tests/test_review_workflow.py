"""Drive the designer's normal entry points through a sealed ballot and a scoped edit."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))
import dstack_cli
from dstack_gemini import author_directions


class GoogleDirectionTests(unittest.TestCase):
    def test_authored_direction_uses_the_same_local_contract(self):
        response = [{"id": "bend", "name": "At the crossing", "claim": "The bend determines the sightline",
                     "proof": "Move the river bend at fixed scale.", "evidence": "river bend", "medium": "plan"}]
        sdk = MagicMock()
        create = sdk.Client.return_value.__enter__.return_value.interactions.create
        create.return_value.output_text = json.dumps(response)
        create.return_value.usage.model_dump.return_value = {"total_tokens": 75}
        pkg = types.ModuleType("google")
        pkg.genai = sdk
        with patch.dict(sys.modules, {"google": pkg}), patch.dict(os.environ, {"GEMINI_API_KEY": "test-only"}):
            rows, run = author_directions("Explain the river bend", None, "read", 2, model="test-model")
        self.assertEqual(dstack_cli.dstack_product.pitch_visual_worlds("Explain the river bend", directions=rows)["world_count"], 1)
        self.assertEqual(run["usage"]["total_tokens"], 75)
        self.assertFalse(create.call_args.kwargs["store"])
        self.assertEqual(create.call_args.kwargs["response_format"]["schema"]["type"], "array")
        self.assertNotIn("test-only", json.dumps(create.call_args.kwargs))


class PinupWorkflowTests(unittest.TestCase):
    def test_review_and_promote_from_actual_html(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest("Playwright is optional for the local CLI")
        with tempfile.TemporaryDirectory() as temp, sync_playwright() as pw:
            if not Path(pw.chromium.executable_path).exists():
                self.skipTest("Chromium is required to capture a proof")
            root = Path(temp)
            project = root / "project"
            shutil.copytree(SKILL / "examples" / "scoped-revision", project)
            manifest = project / "project.json"
            def command(*args):
                proc = subprocess.run([sys.executable, str(SKILL / "scripts" / "dstack_cli.py"), *map(str, args)],
                                      capture_output=True, text=True, check=True)
                return json.loads(proc.stdout)

            board, key, ballot = root / "pinup.html", root / "private-key.json", root / "ballot.json"
            command("comp-sheet", "--manifest", manifest, "--out", board, "--blind", "--key-out", key)
            private = json.loads(key.read_text())
            slot = next(alias for alias, data in private["candidates"].items() if data["label"] == "Signal")
            # The public ballot must not disclose direction names, filenames or the private key.
            self.assertNotIn("signal.html", board.read_text())
            self.assertNotIn(str(project), board.read_text())
            browser = pw.chromium.launch()
            page = browser.new_page()
            page.goto(board.as_uri())
            page.select_option("#sel-scope", "series")
            page.locator("#reference-detail summary").click()
            page.select_option("#detail-property", "typography")
            page.select_option("#sel-type", slot)
            page.locator("#show-source").click()
            rect = page.locator(f'[data-slot="{slot}"] img').bounding_box()
            page.mouse.move(rect["x"]+rect["width"]*.19, rect["y"]+rect["height"]*.14)
            page.mouse.down()
            page.mouse.move(rect["x"]+rect["width"]*.65, rect["y"]+rect["height"]*.23)
            page.mouse.up()
            page.fill("#detail-note", "Carry the masthead through the series.")
            page.locator('[name=lock-attribute][value=light]').check()
            with page.expect_download() as download:
                page.locator("#btn-export").click()
            download.value.save_as(ballot)
            browser.close()
            vote = json.loads(ballot.read_text())
            self.assertEqual(vote["graft"], {"typography": slot})
            self.assertEqual(vote["project_snapshot"], private["project_snapshot"])
            self.assertEqual(vote["review_id"], private["review_id"])
            review = root / "review"
            revision = command("revise", "--manifest", manifest, "--asset", "cover", "--verdict", ballot,
                               "--key", key, "--out-dir", review)
            candidate = revision["candidate_id"]
            accepted = command("accept-revision", "--candidate", candidate, "--out-dir", review)
            self.assertEqual(set(accepted["active"]), {"cover", "field-notes"})
            self.assertEqual(command("undo-revision", "--candidate", candidate, "--out-dir", review)["status"], "undone")
            (project / "signal.html").write_text((project / "signal.html").read_text()+"\n<!-- revised -->")
            with self.assertRaises(subprocess.CalledProcessError):
                command("revise", "--manifest", manifest, "--asset", "cover", "--verdict", ballot, "--key", key, "--out-dir", review)
