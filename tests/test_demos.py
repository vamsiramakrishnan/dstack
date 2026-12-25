"""Load every published demo page offline and check the behavior each one shows."""

import io
import time
from pathlib import Path

import pytest
from PIL import Image, ImageChops

DOCS = Path(__file__).resolve().parents[1] / "docs"
SITE = "https://vamsiramakrishnan.github.io/dstack/"
# The 3D pages draw in software. Three workers with one each made a page that loads in 3 seconds need over 30.
pytestmark = pytest.mark.xdist_group("demos")
PAGES = [*sorted(DOCS.glob("demos/*.html")), DOCS / "agents-cinema.html", DOCS / "watercolor-run-atlas.html"]
DESKTOP, PHONE = (1440, 900), (390, 844)
# The 3D essay redraws without end in software; freezing it keeps the run short.
FROZEN = {"agents-cinema.html": "?freeze=1"}

LOOK = """a => { const s = getComputedStyle(a);
    return [s.color, s.backgroundColor, s.border, s.borderRadius, s.font, s.paddingLeft, s.textTransform]; }"""
# A link is covered when something else is on top of it, or it covers text or a control.
COVERS = """link => {
    const box = link.getBoundingClientRect();
    const hit = document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2);
    if (hit !== link) return ['hidden under ' + (hit && hit.outerHTML.slice(0, 60))];
    return [...document.querySelectorAll('button, select, input, a, h1, h2, p, .pin-card')].filter(el => {
        if (el === link || !el.checkVisibility({visibilityProperty: true, opacityProperty: true})) return false;
        const b = el.getBoundingClientRect();
        return b.width > 2 && b.height > 2 && b.left < box.right && b.right > box.left
            && b.top < box.bottom && b.bottom > box.top;
    }).map(el => el.outerHTML.slice(0, 60));
}"""


@pytest.fixture
def open_page(browser):
    contexts = []

    def open_(name, size=DESKTOP, script=None, ready=None, published=False, **options):
        options.setdefault("reduced_motion", "reduce")
        context = browser.new_context(
            viewport={"width": size[0], "height": size[1]}, offline=True, has_touch=size == PHONE, **options
        )
        contexts.append(context)
        if script:
            context.add_init_script(script)
        address = (DOCS / name).as_uri()
        if published:
            address = SITE + name
            context.route(SITE + "**", lambda route: route.fulfill(path=DOCS / route.request.url.removeprefix(SITE)))
        page = context.new_page()
        page.goto(address + FROZEN.get(Path(name).name, ""))
        if ready:
            page.wait_for_function(ready, timeout=30000)
        return page

    yield open_
    for context in contexts:
        context.close()


def press_space_on_buttons(page, limit):
    """Space on a focused button must click that button and nothing else."""
    usable = "b => b.isConnected && !b.disabled && b.checkVisibility() && !b.closest('[inert]')"
    focused = "b => document.activeElement === b"
    page.clock.install()
    page.evaluate("""() => { window.__clicks = [];
        document.addEventListener('click', e => window.__clicks.push(e.target.closest('button')), true); }""")
    tried = 0
    for button in page.locator("button:visible:enabled").element_handles():
        if tried == limit:
            break
        # An earlier press may have replaced, hidden or disabled this button.
        if not button.evaluate(usable):
            continue
        name = button.evaluate("b => b.outerHTML.slice(0, 80)")
        button.focus()
        if not button.evaluate(focused):
            continue
        # The answer to an earlier press can come late. It must not take the focus from someone who has moved on.
        page.clock.fast_forward(2000)
        if not button.evaluate(usable):
            continue
        assert button.evaluate(focused), f"{name} lost the focus to {page.evaluate('document.activeElement.outerHTML')}"
        page.evaluate("window.__clicks = []")
        page.keyboard.press("Space")
        assert button.evaluate("b => window.__clicks.length === 1 && window.__clicks[0] === b"), name
        page.keyboard.press("Escape")
        tried += 1
    return tried


@pytest.mark.browser
@pytest.mark.parametrize("size", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_every_page_loads_offline_with_a_way_back(browser, size):
    looks = {}
    options = {
        "viewport": {"width": size[0], "height": size[1]},
        "offline": True,
        "has_touch": size == PHONE,
        "reduced_motion": "reduce",
    }
    for path in PAGES:
        name = path.name
        # One page at a time. The 3D pages never stop drawing, so together they starve each other on a busy machine.
        with browser.new_context(**options) as context:
            page = context.new_page()
            problems = []
            page.on("console", lambda m, out=problems: out.append(m.text[:200]) if m.type == "error" else None)
            page.on("pageerror", lambda e, out=problems: out.append(str(e)[:200]))
            page.on("request", lambda r, out=problems: out.append(r.url[:100]) if r.url.startswith("http") else None)
            page.goto(path.as_uri() + FROZEN.get(name, ""))
            if name == "agents-cinema.html":
                page.wait_for_function("window.__DSTACK_READY__ === true", timeout=30000)
            assert page.locator("h1").count() == 1, name
            link = page.get_by_role("link", name="← All demos")
            assert link.count() == 1 and link.is_visible(), name
            target, anchor = link.get_attribute("href").split("#")
            assert anchor == "demos" and (path.parent / target).resolve() == DOCS / "index.html", name
            assert (path.parent / target).is_file(), name
            assert link.evaluate(COVERS) == [], name
            if size == PHONE:
                assert link.bounding_box()["height"] >= 44, name
            looks[name] = link.evaluate(LOOK)
            head = path.read_text(encoding="utf-8")
            generated = head.partition("<!-- gen:head -->")[2].partition("<!-- /gen:head -->")[0]
            for once in ("<title>", '<meta name="description"', 'rel="icon"'):
                assert head.partition("<body")[0].count(once) == generated.count(once) == 1, (name, once)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), name
            if size == DESKTOP:
                press_space_on_buttons(page, 2 if name == "agents-cinema.html" else 40)
            assert problems == [], name
    assert len({tuple(look) for look in looks.values()}) == 1, looks


@pytest.mark.browser
def test_old_loop_pages_say_so(open_page):
    for name in ("demos/spec-review-loop.html", "demos/scoped-editorial-series.html"):
        page = open_page(name)
        assert "This demo shows an earlier version of dstack's review loop." in page.locator(".old-loop").inner_text()
        link = page.get_by_role("link", name="See the current commands")
        assert link.get_attribute("href") == "../commands.html#review"


# 1. A positive difference from even pace is time lost.
@pytest.mark.browser
def test_run_atlas_words_agree_with_the_splits(open_page):
    page = open_page("watercolor-run-atlas.html")
    splits = [298, 293, 288, 286, 287, 284, 280, 278, 281, 275, 273, 270, 108]
    buttons = page.locator("#splits-tbody button")
    for km in range(1, 14):
        buttons.nth(km - 1).click()
        behind = sum(splits[:km]) - round(min(km, 12.4) * 3501 / 12.4)
        words = f"{behind}s behind even pace" if behind else "level with even pace"
        assert page.locator("#note-meta").inner_text().endswith(words), km
    assert (sum(splits[:1]) - round(3501 / 12.4), sum(splits[:6]) - round(6 * 3501 / 12.4)) == (16, 42)
    text = page.locator("body").inner_text()
    assert "reserve" not in text and "16 s behind" in text and "42 s behind" in text
    buttons.nth(5).click()
    assert "42s behind even pace" in page.locator("#note-body").inner_text()

    # An even pace is the only line to compare with. The other two charts used to show an invented one.
    for layer in ("elevation", "hr", "pace"):
        page.locator(f"[data-layer={layer}]").click()
        for part in ("#counterfactual-line", "#btn-counterfactual"):
            shown = page.locator(part).evaluate("e => getComputedStyle(e).display") != "none"
            assert shown is (layer == "pace"), (layer, part)


# 9. Choosing a split keeps keyboard focus on it.
@pytest.mark.browser
def test_run_atlas_keeps_focus_on_the_chosen_split(open_page):
    page = open_page("watercolor-run-atlas.html")
    third = page.locator("#splits-tbody button").nth(2)
    third.focus()
    page.keyboard.press("Enter")
    assert third.evaluate("b => b === document.activeElement && b.getAttribute('aria-pressed') === 'true'")


# 2. The readouts are measured, and growing the heading does not move the protected chart.
@pytest.mark.browser
@pytest.mark.parametrize("size", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_scoped_revision_readouts_are_measured(open_page, size):
    page = open_page("demos/scoped-editorial-series.html", size)
    chart = "() => { const c = document.querySelector('#chart-estuary'), f = c.closest('.specimen-frame');"
    chart += " return [c.getBoundingClientRect().top - f.getBoundingClientRect().top, c.offsetHeight]; }"
    for view in ("#view-estuary", "#view-series"):
        page.locator(view).click()
        before = page.evaluate(chart)
        page.locator("#btn-revise").click()
        assert page.evaluate(chart) == pytest.approx(before, abs=0.5)
        assert page.locator("#metric-drift").inner_text() == "0.0 px (Locked)"
        page.locator("#btn-undo").click()

    # Break the layout and the colors: the readouts must report what is on screen.
    page.add_style_tag(
        content="""[data-scale=expanded] .sp-title { margin-block-end: 44px !important }
        .specimen-frame { color: #777777 !important; background: #ffffff !important }"""
    )
    page.locator("#btn-revise").click()
    assert page.locator("#metric-drift").inner_text().startswith("30.0 px")
    assert page.locator("#metric-wcag").inner_text() == "4.48 : 1 (Fail)"
    assert 45 < float(page.locator("#metric-de").inner_text().split()[0]) < 55


# 3. Each row of the layer ladder is tall enough for its text.
@pytest.mark.browser
@pytest.mark.parametrize("size", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_layer_ladder_rows_do_not_overprint(open_page, size):
    page = open_page("agents-cinema.html", size, ready="window.__DSTACK_READY__ === true")
    page.keyboard.press("l")
    rows = page.locator(".ladder button")
    assert rows.count() >= 14
    assert rows.evaluate_all("rows => rows.filter(r => r.scrollHeight > r.clientHeight + 1).length") == 0


# 4. No empty cards under the poster, and the blind order is drawn each time.
@pytest.mark.browser
def test_review_loop_hides_the_blind_pair_and_shuffles_it(open_page):
    orders = []
    for draw in ("0", "0.99"):
        page = open_page("demos/spec-review-loop.html", script=f"Math.random = () => {draw};")
        assert page.locator(".blind-card:visible").count() == 0
        page.locator("#toggle-blind-btn").click()
        assert page.locator(".blind-card:visible").count() == 2 and not page.locator("#poster-svg").is_visible()
        page.locator("#reveal-blind-btn").click()
        orders.append(page.locator("#blind-label-a").inner_text())
    assert orders == ["CANDIDATE A · ROUND 1 (FIRST)", "CANDIDATE A · ROUND 4 (CONVERGED)"]


# 5. A focused button keeps Space and Enter only, and the wall works from the keyboard.
@pytest.mark.browser
def test_keynote_keys_work_after_a_click_and_on_the_wall(open_page):
    page = open_page("demos/cinema-keynote.html")
    counter = page.locator("#slide-counter")
    page.locator("#btn-next").click()
    page.keyboard.press("ArrowRight")
    assert counter.inner_text() == "03 / 05"
    for key, button in (("g", "#btn-notan"), ("p", "#btn-notes"), ("w", "#btn-wall")):
        page.keyboard.press(key)
        assert page.locator(button).get_attribute("aria-pressed") == "true", key
    picks = page.get_by_role("button", name="Open slide")
    assert picks.count() == 5
    picks.nth(2).focus()
    page.keyboard.press("Tab")
    page.keyboard.press("Enter")
    assert counter.inner_text() == "04 / 05" and picks.first.is_hidden()
    page.keyboard.press("Space")
    assert counter.inner_text() == "05 / 05"


# 6. The comparison fits on a phone.
@pytest.mark.browser
def test_keynote_comparison_is_readable_on_a_phone(open_page):
    page = open_page("demos/cinema-keynote.html", PHONE)
    for _ in range(3):
        page.locator("#btn-next").click()
    page.wait_for_timeout(100)
    for value, score in (("0", "0.441"), ("1", "0.607")):
        page.locator("#case-3").select_option(value)
        assert page.evaluate(
            """score => {
            const slide = document.querySelector('.slide.active');
            const dd = [...slide.querySelectorAll('[data-case]:not([hidden]) dd')].at(-1);
            const box = dd.getBoundingClientRect();
            const hit = document.elementFromPoint(box.x + 4, box.y + box.height / 2);
            const clipped = [...slide.querySelectorAll('*')].some(e => {
                const s = getComputedStyle(e);
                return s.overflow !== 'visible' && e.scrollHeight > e.clientHeight + 1;
            });
            return dd.textContent === score && hit === dd && !clipped && parseFloat(getComputedStyle(dd).fontSize) >= 14;
        }""",
            score,
        )


# 12. The layers of the darkroom come apart. Their blend modes used to flatten them onto each other.
@pytest.mark.browser
@pytest.mark.parametrize("size", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_darkroom_layers_come_apart(open_page, size):
    page = open_page("demos/optical-darkroom.html", size)
    frame = page.locator(".canvas-card").first
    apart = page.get_by_label("Pull the layers apart")
    together = frame.screenshot()
    # A flattened scene draws the same picture wherever its layers stand.
    apart.fill("100")
    page.wait_for_timeout(400)
    spread = frame.screenshot()
    page.add_style_tag(content=".layer-plane { transform: none !important; transition: none !important }")
    page.wait_for_timeout(100)
    assert spread != together and spread != frame.screenshot()
    card = frame.bounding_box()
    for layer in page.locator(".layer-badge").all():
        assert card["x"] <= layer.bounding_box()["x"] <= card["x"] + card["width"]


# 10. The optical switch changes the first slide plainly.
@pytest.mark.browser
def test_keynote_optical_switch_is_visible(open_page):
    page = open_page("demos/cinema-keynote.html")

    def shot():
        return Image.open(io.BytesIO(page.locator("#deck-vp").screenshot())).convert("RGB")

    on = shot()
    page.locator("#btn-optical").click()
    difference = ImageChops.difference(on, shot()).convert("L").point(lambda v: 255 if v > 40 else 0)
    assert difference.histogram()[255] / (on.width * on.height) > 0.004
    page.locator("#btn-next").click()
    assert page.locator("#btn-optical").is_disabled()


# 7. Space on a focused button presses it instead of toggling the animation.
@pytest.mark.browser
@pytest.mark.parametrize(
    "name, button, animation",
    [("demos/three-stage-275d.html", "#btn-notan", "#btn-play"), ("demos/clay-bake-3d.html", "#btn-mode", "#btn-spin")],
)
def test_space_presses_the_focused_button(open_page, name, button, animation):
    page = open_page(name)
    target, spin = page.locator(button), page.locator(animation)
    before = (target.get_attribute("aria-pressed"), spin.get_attribute("aria-pressed"))
    target.focus()
    page.keyboard.press("Space")
    assert target.get_attribute("aria-pressed") != before[0] and spin.get_attribute("aria-pressed") == before[1]


# 8. A failed submission survives a reload, and the page does not claim more than it saved.
@pytest.mark.browser
def test_failed_invoice_submission_survives_a_reload(open_page):
    # Chromium can lose what a page has stored when the page comes from disk and reloads at once.
    page = open_page("demos/invoice-discrepancy-operate.html", published=True)
    status = page.locator("#status-badge")
    note = page.locator("#buyer-note")
    page.locator("[data-choice=hold]").click()
    note.fill("Waiting for purchasing.")
    page.locator("#test-fail-btn").click()
    page.wait_for_selector("#status-badge[data-state=failed]")
    assert "saved in this browser" in page.locator("#banner-copy").inner_text()
    page.reload()
    assert status.get_attribute("data-state") == "failed"
    assert note.input_value() == "Waiting for purchasing."
    assert page.locator("[data-choice=hold]").get_attribute("aria-checked") == "true"
    page.locator("#state-banner").get_by_role("button", name="Start over").click()
    page.reload()
    assert status.get_attribute("data-state") == "review"
    assert note.input_value().startswith("Verified Mill Cert")

    blocked = open_page(
        "demos/invoice-discrepancy-operate.html",
        script="Object.defineProperty(window, 'localStorage', { get() { throw new DOMException('blocked'); } });",
    )
    errors = []
    blocked.on("pageerror", lambda error: errors.append(str(error)))
    blocked.locator("#test-fail-btn").click()
    blocked.wait_for_selector("#status-badge[data-state=failed]")
    copy = blocked.locator("#banner-copy").inner_text()
    assert "did not save" in copy and "saved in this browser" not in copy
    blocked.get_by_role("button", name="Retry ERP Sync").click()
    blocked.wait_for_selector("#status-badge[data-state=recovered]")
    assert errors == []


@pytest.mark.browser
def test_the_keyboard_lands_on_the_next_step_after_each_answer(open_page):
    """The pressed button is disabled or removed, and the focus must not fall back to the top of the page."""
    page = open_page("demos/invoice-discrepancy-operate.html")
    page.clock.install()
    fail, banner = page.locator("#test-fail-btn"), page.locator("#state-banner")
    for button, next_step in (
        (fail, "Retry ERP Sync"),
        (banner.get_by_role("button", name="Retry ERP Sync"), "Re-open for new scenario"),
        (banner.get_by_role("button", name="Re-open for new scenario"), "approve"),
        (fail, "Retry ERP Sync"),
        (banner.get_by_role("button", name="Start over"), "approve"),
    ):
        button.press("Space")
        page.clock.fast_forward(2000)
        assert page.evaluate("document.activeElement.dataset.choice || document.activeElement.textContent") == next_step


# 11. The title and a loading line arrive before the large scripts, and WebGL trouble is explained.
@pytest.mark.browser
def test_cinema_shows_its_title_while_loading(open_page, tmp_path):
    source = (DOCS / "agents-cinema.html").read_text(encoding="utf-8")
    partial = tmp_path / "partial.html"
    partial.write_text(source[: source.index("<script>\nconst THREE")], encoding="utf-8")
    page = open_page(partial)
    assert page.get_by_role("heading", name="The Evolution of Agentic Systems").is_visible()
    assert page.locator("#boot-msg").inner_text() == "Loading the 3D scene…"

    ready = open_page("agents-cinema.html", ready="window.__DSTACK_READY__ === true")
    assert ready.locator("#boot").count() == 0 and ready.locator("h1").bounding_box()["width"] <= 1

    start = time.monotonic()
    missing = open_page(
        "agents-cinema.html",
        script="""const get = HTMLCanvasElement.prototype.getContext;
            HTMLCanvasElement.prototype.getContext = function (kind, ...rest) {
                return kind.startsWith('webgl') ? null : get.call(this, kind, ...rest); };""",
    )
    message = missing.locator("#boot-msg")
    assert message.is_visible() and message.inner_text().startswith("This 3D scene needs WebGL")
    assert message.inner_text().count(".") == 1 and time.monotonic() - start < 30
