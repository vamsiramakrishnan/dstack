"""Exercise GitHub Pages as a reader, including the examples copied from the CLI explorer."""

import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/dstack/scripts"))
from dstack_commands.cli import GROUPS

pytestmark = pytest.mark.browser


@pytest.fixture(scope="module")
def browser():
    with pytest.importorskip("playwright.sync_api").sync_playwright() as driver:
        executable = os.getenv("DSTACK_TEST_CHROMIUM")
        if not executable and not Path(driver.chromium.executable_path).is_file():
            pytest.skip("Install Playwright Chromium or set DSTACK_TEST_CHROMIUM")
        instance = driver.chromium.launch(executable_path=executable)
        yield instance
        instance.close()


@pytest.fixture
def page(browser):
    page = browser.new_page(offline=True, reduced_motion="reduce")
    page.goto((ROOT / "docs/index.html").as_uri())
    yield page
    page.close()


def test_explorer_examples_run_independently_and_keep_install_target(page, tmp_path):
    page.evaluate("Object.defineProperty(navigator, 'clipboard', {value: {writeText: async t => window.copied = t}})")
    for agent in ("claude", "cursor", "codex"):
        page.locator(f"[data-install-tab={agent}]").click()
        page.locator("#copy-install-code").click()
        assert page.evaluate("window.copied") == f"./install.sh --target {agent}"

    for group in GROUPS:
        key = group.__name__.split(".")[-1]
        tab = page.locator(f"[data-cli-group={key}]")
        tab.click()
        assert page.locator("[data-install-tab=codex]").get_attribute("aria-selected") == "true"
        names = {name for command in group.COMMANDS for name in command.names}
        labels = page.locator("#cli-cmd-grid code").all_text_contents()
        assert {name for label in labels for name in label.split(" / ")} == names
        assert f"({len(names)})" in tab.inner_text()

        page.locator("#copy-cli-example").click()
        args = shlex.split(page.evaluate("window.copied"))
        assert args[:2] == ["python3", "skills/dstack/scripts/dstack_cli.py"]
        assert args[2] in names
        # Give each example a clean output directory and only the checkout inputs it advertises.
        work = tmp_path / key
        work.mkdir()
        for folder in ("docs", "skills"):
            (work / folder).symlink_to(ROOT / folder, target_is_directory=True)
        run = subprocess.run([sys.executable, *args[1:]], cwd=work, text=True, capture_output=True, timeout=30)
        assert run.returncode == 0, run.stderr or run.stdout
        assert json.loads(run.stdout)["ok"]


def test_mobile_lightbox_never_reuses_another_plates_demo(page):
    page.set_viewport_size({"width": 390, "height": 844})
    page.locator(".plate-trigger").first.click()
    link = page.locator("#lightbox-demo-link")
    for plate in page.locator(".plate-card").all():
        demo = plate.get_attribute("data-demo")
        assert link.is_visible() == bool(demo)
        assert link.get_attribute("href") == (demo or None)
        if demo:
            assert (ROOT / "docs" / demo).is_file()
        page.keyboard.press("ArrowRight")
    page.keyboard.press("Escape")
    assert not page.locator("#plate-lightbox").is_visible()


def test_tablet_anchor_and_manual_copy_without_clipboard(page):
    page.set_viewport_size({"width": 768, "height": 1024})
    page.locator('.primary-nav a[href="#install"]').click()
    nav = page.locator(".masthead").bounding_box()
    assert page.locator("#install-heading").bounding_box()["y"] >= nav["y"] + nav["height"]

    page.evaluate("Object.defineProperty(navigator, 'clipboard', {value: undefined})")
    copy = page.locator("#copy-install-code")
    copy.click()
    assert copy.inner_text() == "Copy manually"
    assert page.evaluate("getSelection().toString()") == page.locator("#install-code").text_content()
