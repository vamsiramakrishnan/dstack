"""Verify the audit judges a finished page, including projects with spaces in their paths."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import dstack_tooling

pytestmark = pytest.mark.browser
playwright = pytest.importorskip("playwright.sync_api")


def test_static_page_needs_no_signal_and_async_page_waits_for_it():
    with playwright.sync_playwright() as driver:
        browser = driver.chromium.launch()
        page = browser.new_page()
        page.set_content("<h1>Static proof</h1>")
        dstack_tooling._wait_for_render(page)
        page.set_content("""<h1>Loading</h1><script>
            setTimeout(() => {
                document.querySelector('h1').textContent = 'Complete';
                window.__DSTACK_READY__ = true;
            }, 200);
        </script>""")
        dstack_tooling._wait_for_render(page)
        assert page.locator("h1").text_content() == "Complete"
        browser.close()


def test_unfinished_render_fails_with_a_diagnostic_screenshot(tmp_path, monkeypatch):
    html = tmp_path / "Proof #1.html"
    html.write_text("<svg></svg><h1>Loading</h1><script>window.__DSTACK_READY__ = false</script>")
    monkeypatch.setattr(dstack_tooling, "_READY_TIMEOUT_MS", 250)
    report = dstack_tooling.run_dom_audit(html)
    errors = report["layout"]["violations"]
    assert not report["ok"]
    assert report["checked"]["text"] == 1
    assert [error["rule"] for error in errors] == ["page-error"]
    assert "__DSTACK_READY__" in errors[0]["samples"][0]["found"]
    assert Path(report["screenshots"][0]).is_file()
