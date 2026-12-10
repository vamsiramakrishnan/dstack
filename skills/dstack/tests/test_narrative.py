"""Exercise the data and interventions that determine what a reader sees."""

import importlib.util
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest

from PIL import Image, ImageChops

SKILL = Path(__file__).resolve().parents[1]
ROOT = SKILL.parents[1]
sys.path.insert(0, str(SKILL / "scripts"))
from dstack_bridges import build_cinema_deck


OUTLINE = """# Cloud water
## Sampled volume
Liquid water content stays constant.
| Edge | Water mass |
| --- | --- |
| 1 m | 1 g |
| 2 m | 8 g |

## Hold one quantity fixed
<!-- counterfactual: Which quantity doubles? -->
| Input | Mass change |
| --- | --- |
| Sample volume | Doubles |
| Cube edge | Increases eightfold |

## Why the distinction matters
- Edge length and volume have different units.
"""


class NarrativeTests(unittest.TestCase):
    def build(self, root, markdown=OUTLINE):
        source, target = root / "story.md", root / "story.html"
        source.write_text(markdown, encoding="utf-8")
        return target, build_cinema_deck(source, target)

    def test_evidence_and_cases_come_from_the_outline(self):
        with tempfile.TemporaryDirectory() as tmp:
            target, report = self.build(Path(tmp))
            self.assertEqual(report["archetype_counts"], {"evidence": 1, "counterfactual": 1, "split-editorial": 1})
            text = target.read_text()
            self.assertIn('<td>2 m</td><td>8 g</td>', text)
            self.assertIn('Increases eightfold', text)
            self.assertNotIn('Slop Risk', text)
            self.assertNotIn('PHASE-SPACE FIELD', text)

    def test_legacy_directives_keep_copy_without_fabricating_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            target, _ = self.build(Path(tmp), """## Empty system
<!-- archetype: system-elk -->
## Metric
<!-- archetype: data-contour -->
<!-- metric: 4 of 5 -->
## Explore
<!-- counterfactual: If the sample doubles -->
""")
            html = target.read_text()
            self.assertIn("4 of 5", html)
            self.assertIn("If the sample doubles", html)
            self.assertNotIn("<select", html)
            self.assertNotIn("Brief &amp; Epistemology", html)
            self.assertNotIn("<ellipse", html)

    def test_unequal_rows_report_the_slide(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "Sampled volume"):
                self.build(Path(tmp), OUTLINE.replace("| 1 m | 1 g |", "| 1 m |"))


@unittest.skipUnless(importlib.util.find_spec("playwright"), "Playwright is optional")
class ReaderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright
        cls.driver = sync_playwright().start()
        cls.addClassCleanup(cls.driver.stop)
        executable = os.environ.get("DSTACK_TEST_CHROMIUM")
        if not executable and not Path(cls.driver.chromium.executable_path).is_file():
            raise unittest.SkipTest("Install a Playwright Chromium or set DSTACK_TEST_CHROMIUM")
        cls.browser = cls.driver.chromium.launch(
            executable_path=executable,
            args=["--no-zygote", "--in-process-gpu", "--use-gl=angle",
                  "--use-angle=swiftshader", "--enable-unsafe-swiftshader"],
        )
        cls.addClassCleanup(cls.browser.close)

    def test_keyboard_selects_authored_outcome(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "story.md"
            target = source.with_suffix(".html")
            source.write_text(OUTLINE)
            build_cinema_deck(source, target)
            page = self.browser.new_page(reduced_motion="reduce")
            self.addCleanup(page.close)
            page.goto(target.as_uri())
            page.evaluate("goToSlide(1)")
            control = page.get_by_label("Which quantity doubles?")
            control.focus()
            control.press("ArrowDown")
            self.assertTrue(page.get_by_text("Increases eightfold", exact=True).is_visible())
            self.assertFalse(page.get_by_text("Doubles", exact=True).is_visible())
            control.press("ArrowUp")
            self.assertTrue(page.get_by_text("Doubles", exact=True).is_visible())

    def test_feedback_changes_the_rendered_scene_and_reverses(self):
        page = self.browser.new_page(viewport={"width": 440, "height": 330}, reduced_motion="reduce")
        self.addCleanup(page.close)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        target = ROOT / "docs" / "agents-cinema.html"
        page.goto(target.as_uri() + "?freeze=1#agentic-loop-2", timeout=60000)
        page.wait_for_function("window.__DSTACK_READY__ === true", timeout=60000)
        canvas = page.locator("#stage")
        control = page.get_by_label("Return the error to the agent")

        def pixels():
            frame = canvas.screenshot(style=".scene-intervention { visibility:hidden }", timeout=60000)
            return Image.open(io.BytesIO(frame)).convert("RGB")

        self.assertTrue(control.is_checked())
        connected = pixels()
        control.focus()
        control.press("Space")
        self.assertFalse(control.is_checked())
        self.assertEqual(page.evaluate("deck.info().beat"), 2)
        self.assertEqual(page.locator(".scene-intervention output").text_content(), "Second attempt: 14 cm from target.")
        disconnected = pixels()
        self.assertIsNotNone(ImageChops.difference(connected, disconnected).getbbox())
        control.press("Space")
        self.assertEqual(page.locator(".scene-intervention output").text_content(), "Second attempt: 0 cm from target.")
        self.assertIsNone(ImageChops.difference(connected, pixels()).getbbox())
        scene_index = page.evaluate("deck.info().index")
        page.evaluate("i => deck.seek(i, 1, 0.5, 2.4)", scene_index)
        self.assertIn("Predict", page.locator(".scene-intervention output").text_content())
        page.evaluate("i => deck.seek(i, 2, 1, 2.4)", scene_index)
        self.assertIsNone(ImageChops.difference(connected, pixels()).getbbox())
        page.evaluate("renderAt(0)")
        self.assertEqual(control.count(), 0)
        self.assertEqual(errors, [])
