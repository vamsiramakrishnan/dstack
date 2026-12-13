"""Verify the cloud essay's control, water mass and drawn comparison together."""

import os
from pathlib import Path

import pytest

DEMO = Path(__file__).resolve().parents[1] / "docs/demos/cloud-mass.html"


@pytest.mark.browser
def test_cloud_sample_and_doubling_work_offline():
    with pytest.importorskip("playwright.sync_api").sync_playwright() as driver:
        executable = os.getenv("DSTACK_TEST_CHROMIUM")
        if not executable and not Path(driver.chromium.executable_path).is_file():
            pytest.skip("Install Playwright Chromium or set DSTACK_TEST_CHROMIUM")
        browser = driver.chromium.launch(executable_path=executable)
        page = browser.new_page(offline=True, reduced_motion="reduce", viewport={"width": 390, "height": 844})
        page.goto(DEMO.as_uri())
        slider = page.get_by_role("slider", name="Cloud volume")
        art = page.locator("#clouds")

        def check(volume, amount, samples):
            assert "half a gram of water per cubic metre" in page.locator(".assumption").inner_text()
            assert page.locator(".quantity").inner_text() == amount
            assert page.locator("#description").inner_text().endswith("in " + volume)
            assert f"{samples} m³ × 0.5 g/m³ = {amount}" in page.locator(".caption").inner_text()
            assert slider.get_attribute("aria-valuetext").startswith(f"{volume}, {amount}")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

        def cloud_size():
            # Measure the painted silhouette independently of the drawing code.
            return art.evaluate("""canvas => {
                const {width:w,height:h}=canvas;
                const pixels=canvas.getContext('2d').getImageData(0,0,w,h).data;
                let left=w, top=h, right=0, bottom=0;
                for (let i=0; i<w*h; i++) {
                    if (pixels[i*4+3] < 128) continue;
                    const x=i%w, y=Math.floor(i/w);
                    left=Math.min(x,left); right=Math.max(x,right);
                    top=Math.min(y,top); bottom=Math.max(y,bottom);
                }
                if (!left || !top || right>=w-1 || bottom>=h-1 || left>=right) throw Error('clipped or missing cloud');
                return [right-left+1, bottom-top+1];
            }""")

        for width, height in ((390, 844), (1366, 768)):
            page.set_viewport_size({"width": width, "height": height})
            page.get_by_role("button", name="1 km³").click()
            assert slider.input_value() == "50"
            check("1 km³", "500,000 kg", "1 billion")
            initial = cloud_size()
            slider.press("End")
            check("2 km³", "1,000,000 kg", "2 billion")
            assert cloud_size() == pytest.approx([side * 2 ** (1 / 3) for side in initial], abs=2)
            slider.fill("75")
            check("1.5 km³", "750,000 kg", "1.5 billion")
            slider.fill("25")
            check("0.5 km³", "250,000 kg", "500 million")
            slider.press("Home")
            check("1 m³", "0.5 g", "1")
        browser.close()
