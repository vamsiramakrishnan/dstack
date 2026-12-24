"""Use the website as a visitor does, and hold it to the checks that it recommends."""

import json
import re
import subprocess
import sys
import tomllib
from html.parser import HTMLParser
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
sys.path.insert(0, str(ROOT / "scripts"))
from install_skills import HOSTS

REPO = "https://github.com/vamsiramakrishnan/dstack"
SITE = "https://vamsiramakrishnan.github.io/dstack/"
INSTALL = f"git clone {REPO}\ncd dstack\n./install.sh --target "
PAGES = ["index.html", "commands.html", "ferry.html"]
DEMOS = tomllib.loads((DOCS / "demos.toml").read_text(encoding="utf-8"))["demo"]
SHOWN = [demo["page"] for demo in DEMOS if "earlier" not in demo]


def run(*args):
    command = [sys.executable, "-B", *map(str, args)]
    return subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=240)


class Page(HTMLParser):
    """The ids in a page and every address that it points to."""

    def __init__(self, name):
        super().__init__()
        self.ids, self.links = set(), []
        self.feed((DOCS / name).read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.ids.add(attrs.get("id"))
        self.links += [attrs[name] for name in ("href", "src") if attrs.get(name)]
        self.links += [attrs["content"]] if (attrs.get("content") or "").startswith("https:") else []


def test_what_the_code_already_says_is_up_to_date():
    check = run("scripts/sync_docs.py", "--check")
    assert check.returncode == 0, check.stderr


@pytest.mark.browser
@pytest.mark.parametrize("page", [*PAGES, *SHOWN])
def test_a_page_passes_the_audit(page, in_other_fonts):
    check = run("skills/dstack/scripts/dstack_cli.py", "dom-audit", DOCS / page, "--responsive", "--a11y", "--craft")
    report = json.loads(check.stdout or check.stderr)
    assert report["ok"], json.dumps(report, indent=1)
    assert in_other_fonts(DOCS / page) == []


def test_every_published_page_is_listed():
    published = {path.relative_to(DOCS).as_posix() for path in DOCS.rglob("*.html")}
    assert published == {*PAGES, *(demo["page"] for demo in DEMOS)}


@pytest.mark.parametrize("name", [*PAGES, *(demo["page"] for demo in DEMOS)])
def test_every_link_leads_somewhere(name):
    broken = []
    for link in Page(name).links:
        path, _, anchor = link.removeprefix(SITE).partition("#")
        if link.startswith(f"{REPO}/blob/main/"):
            found = (ROOT / link.removeprefix(f"{REPO}/blob/main/")).is_file()
        elif re.match("[a-z]+:", path):
            continue
        else:
            target = (DOCS if link.startswith(SITE) else (DOCS / name).parent) / path
            if target.is_dir():
                target = target / "index.html" if link.startswith(SITE) else DOCS / name
            found = target.is_file() and (not anchor or anchor in Page(target.relative_to(DOCS)).ids)
        if not found:
            broken.append(link)
    assert not broken


def test_the_home_page_stays_light():
    styles = re.findall(r'url\("([^"]+)"\)', (DOCS / "site.css").read_text(encoding="utf-8"))
    files = {DOCS / link for link in [*Page("index.html").links, *styles] if re.match(r"assets/|site\.", link)}
    sizes = {path.name: path.stat().st_size // 1000 for path in files}
    assert max(sizes.values()) <= 150 and sum(sizes.values()) <= 1200, sizes


@pytest.fixture
def visit(browser):
    contexts = []

    def open_page(name="index.html", width=1440, **options):
        context = browser.new_context(
            viewport={"width": width, "height": 900}, offline=True, reduced_motion="reduce", **options
        )
        contexts.append(context)
        context.add_init_script("""Object.defineProperty(navigator, 'clipboard',
            { configurable: true, value: { writeText: async text => { window.copied = text } } })""")
        page = context.new_page()
        page.goto((DOCS / name).as_uri())
        return page

    yield open_page
    for context in contexts:
        context.close()


@pytest.mark.browser
def test_each_agent_gets_the_whole_install_command(visit):
    page = visit()
    for name, host in HOSTS.items():
        page.get_by_role("radio", name=host.label).check()
        page.locator(".setup .copy").click()
        assert page.evaluate("copied") == INSTALL + name
        assert host.ask.format(skill="dstack") in page.locator(".start").inner_text()


@pytest.mark.browser
def test_a_browser_without_a_clipboard_selects_the_command(visit):
    page = visit("commands.html", width=390)
    page.evaluate("Object.defineProperty(navigator, 'clipboard', { value: undefined })")
    button = page.locator("#contrast .copy")
    button.click()
    assert button.inner_text() == "Press Ctrl+C or ⌘C"
    assert page.evaluate("getSelection().toString()").startswith("dstack contrast ")


@pytest.mark.browser
def test_the_opening_question_can_be_answered(visit):
    page = visit()
    slider, cloud = page.get_by_role("slider"), page.locator("[data-kind=one] .first")
    slider.press("Home")
    width = cloud.bounding_box()["width"]
    slider.press("End")
    assert cloud.bounding_box()["width"] / width == pytest.approx(2 ** (1 / 3), abs=0.01)
    for kind, answer in (("one", "That is the one we kept."), ("two", "We dropped that one.")):
        page.locator(f"[data-kind={kind}] button").click()
        assert page.get_by_role("status").inner_text().startswith(answer)


@pytest.mark.browser
def test_a_command_can_be_found(visit):
    page = visit("commands.html")
    find, shown = page.get_by_role("searchbox"), page.locator(".ref:visible")
    everything = shown.count()
    find.fill("blind sheet")
    assert 0 < shown.count() < everything
    assert "blind-pack" in shown.locator("h3").all_inner_texts()
    find.fill("no such command")
    assert shown.count() == 0 and page.locator("#none").is_visible()
    # A link to a command that the search hides must still show it.
    page.evaluate("location.hash = 'contrast'")
    page.locator("#contrast").wait_for(state="visible")
    assert find.input_value() == "" and shown.count() == everything


@pytest.mark.browser
def test_the_site_can_be_read_without_javascript(visit):
    page = visit(java_script_enabled=False)
    assert page.locator(".setup pre").inner_text().split("\n") == (INSTALL + "claude").split("\n")
    assert page.locator(".verdict").inner_text().startswith("We kept X.")
    assert not page.get_by_role("slider").is_visible()
    assert visit("commands.html", java_script_enabled=False).locator(".ref:visible").count() > 40
