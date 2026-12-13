"""Check the numbers and simulated ERP submission in the two published invoice demos."""

import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "docs/demos/invoice-discrepancy-operate.html"
SHOWCASE = ROOT / "showcases/interactive/invoice_discrepancy_operate.html"


def test_download_matches_live_demo():
    assert SHOWCASE.read_bytes() == DEMO.read_bytes()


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
    page.goto(DEMO.as_uri())
    yield page
    page.close()


@pytest.mark.browser
def test_po_variance_and_line_variance_have_different_denominators(page):
    po, billed = 29620, 31040
    variance = billed - po
    assert page.locator(".doc-strip .delta").inner_text() == f"+${variance:,.2f} (+{variance / po:.2%})"
    assert page.locator(".row-mismatch .cell-flag").inner_text() == f"+{variance / (400 * 64):.2%}"
    for width in (320, 390, 768, 1440):
        page.set_viewport_size({"width": width, "height": 844})
        bar = page.locator(".variance-diagram svg")
        # A responsive layout can change between two separate Playwright queries.
        share = bar.evaluate(
            "(svg) => svg.lastElementChild.getBoundingClientRect().width / svg.getBoundingClientRect().width"
        )
        assert share == pytest.approx(variance / billed, abs=0.0001)
        assert page.eval_on_selector_all(
            ".ledger-table td", "cells => cells.every(c => c.scrollWidth <= c.clientWidth)"
        )
        page.locator("#btn-treat-b").click()
        assert page.locator(".row-matched:visible").count() == 0
        assert page.locator(".row-mismatch").is_visible()
        page.locator("#btn-treat-a").click()
        assert page.locator(".row-matched:visible").count() == 3


@pytest.mark.browser
def test_retry_preserves_keyboard_choice_and_note_until_an_explicit_edit(page):
    page.clock.install(time="2026-12-01T09:15:00Z")
    page.clock.pause_at("2026-12-01T09:15:01Z")
    page.set_viewport_size({"width": 390, "height": 844})
    status = page.locator("#status-badge")
    note = page.locator("#buyer-note")
    log = page.locator("#audit-log-body tr").first
    page.locator("[data-choice=approve]").press("ArrowDown")
    assert page.locator("[role=radio][aria-checked=true]:focus").get_attribute("data-choice") == "credit"
    note.fill("Request the original $1,420.00 credit.")
    page.locator("#test-fail-btn").click()
    for state in ("pending", "failed", "pending", "recovered"):
        assert status.get_attribute("data-state") == state
        assert not note.is_editable()
        assert page.locator("[role=radio]:enabled, #submit-btn:enabled, #test-fail-btn:enabled").count() == 0
        if state == "failed":
            page.locator("#btn-treat-b").click()
            page.get_by_role("button", name="Retry ERP Sync").click()
        else:
            page.clock.fast_forward(500)
    assert "Credit memo" in log.inner_text()
    assert note.input_value() in log.inner_text()

    page.locator("#reset-btn").click()
    page.locator("#test-fail-btn").click()
    page.clock.fast_forward(500)
    page.get_by_role("button", name="Edit Decision").click()
    page.keyboard.press("ArrowLeft")
    assert page.locator("[data-choice=hold]").get_attribute("aria-checked") == "true"
    note.fill("Awaiting purchasing review.")
    page.locator("#submit-btn").click()
    page.clock.fast_forward(500)
    assert status.get_attribute("data-state") == "posted"
    assert "audit hold" in log.inner_text()
    assert note.input_value() in log.inner_text()
    assert page.locator("#submit-btn").is_disabled()
