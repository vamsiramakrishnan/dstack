"""What every test shares: one browser for each file, no paid requests, and no skipped test in CI."""

import os
import sys
from functools import cache
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent / "skills/dstack/scripts"))
import dstack_tooling

# A key in the developer's shell must not turn a test into a paid request.
for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GEMINI_ACCESS_TOKEN"):
    os.environ.pop(name, None)


@cache
def has_chromium() -> bool:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return False
    with sync_playwright() as driver:
        return Path(os.getenv("DSTACK_TEST_CHROMIUM") or driver.chromium.executable_path).is_file()


def pytest_runtest_setup(item):
    if item.get_closest_marker("browser") and not has_chromium():
        pytest.skip("needs Playwright and Chromium")


@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as driver:
        instance = dstack_tooling.launch_chromium(driver, executable_path=os.getenv("DSTACK_TEST_CHROMIUM"))
        yield instance
        instance.close()


# About as narrow and as wide as common fonts go. Both are made from Times, which every system has under some name.
OTHER_FONTS = {"narrow": "size-adjust: 90%; ascent-override: 97%; descent-override: 14%", "wide": "size-adjust: 130%"}


@pytest.fixture
def in_other_fonts(browser):
    """What dom-audit would find on a machine with other fonts. On its own it measures only those of this one."""
    script = dstack_tooling._AUDIT_JS.read_text(encoding="utf-8")

    def audit(path):
        problems = []
        for width, height in dstack_tooling.RESPONSIVE_VIEWPORTS:
            size = {"width": width, "height": height}
            page = browser.new_page(viewport=size, has_touch=width < 1024, reduced_motion="reduce", offline=True)
            page.goto(path.as_uri() + "?freeze=1")  # a 3D page that knows this holds still, which is much faster
            dstack_tooling._wait_for_render(page)
            for font, metrics in OTHER_FONTS.items():
                times = 'local("Liberation Serif"), local("Times New Roman")'
                page.add_style_tag(
                    content=f"@font-face {{ font-family: {font}; src: {times}; {metrics} }}"
                    f"* {{ font-family: {font} !important }}"
                )
                dstack_tooling._wait_for_render(page)
                loaded = "font => [...document.fonts].some(one => one.family === font && one.status === 'loaded')"
                assert page.evaluate(loaded, font), "This test needs the font Liberation Serif or Times New Roman."
                found = page.evaluate(script, size | {"fitHeight": False, "a11y": True, "craft": True})["found"]
                problems += [(font, width, rule, hit["samples"][0]) for rule, hit in found.items()]
            page.close()
        return problems

    return audit


def fail_if_skipped(report):
    """CI has every tool, so a skip there means that a check has silently stopped running."""
    if os.getenv("CI") and report.skipped and not hasattr(report, "wasxfail"):
        reason = report.longrepr[2] if isinstance(report.longrepr, tuple) else report.longrepr
        report.outcome = "failed"
        report.longrepr = f"{reason}\nCI must not skip a test. Install what it needs in .github/workflows/ci.yml."
    return report


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport():
    return fail_if_skipped((yield))


@pytest.hookimpl(wrapper=True)
def pytest_make_collect_report():
    return fail_if_skipped((yield))
