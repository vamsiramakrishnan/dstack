"""dom-audit must not send an agent after a false alarm, and must not let a broken page through."""

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote, urljoin
from urllib.request import urlopen

import pytest
from PIL import Image

SKILL = Path(__file__).resolve().parents[1]
BLOCKS = SKILL / "exemplars" / "blocks"
sys.path.insert(0, str(SKILL / "scripts"))
import dstack_tooling

pytestmark = pytest.mark.browser

PHONE = 390


def write(folder: Path, body: str, css: str = "", name: str = "page.html") -> Path:
    page = folder / name
    page.write_text(
        '<!doctype html><html lang="en"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1"><title>Page</title>'
        f"<style>body{{margin:0;font:16px/1.5 Arial,sans-serif;color:#111;background:#fff}}{css}</style>"
        f"<main><h1>Invoice</h1>{body}</main></html>",
        encoding="utf-8",
    )
    return page


def audit(folder: Path, body: str, css: str = "", **options) -> dict:
    options.setdefault("responsive", True)
    return dstack_tooling.run_dom_audit(write(folder, body, css), out_png=folder / "shot.png", **options)


def failures(report: dict) -> dict:
    return {
        v["rule"]: v for family in ("layout", "a11y", "craft") if family in report for v in report[family]["violations"]
    }


def assert_selectors_match_one_element(page_path: Path, report: dict) -> None:
    selectors = [s["selector"] for v in failures(report).values() for s in v["samples"] if "selector" in s]
    assert selectors
    from playwright.sync_api import sync_playwright

    with sync_playwright() as driver:
        browser = dstack_tooling.launch_chromium(driver)
        page = browser.new_page()
        page.goto(page_path.as_uri())
        for selector in selectors:
            assert page.locator(selector).count() == 1, selector
        browser.close()


# --- Text that the reader can reach, or was never meant to see -------------------------------------------------

PARKED = {
    "skip link far to the left": ('<a class="a" href="#x">Skip to main content</a>', ".a{position:absolute;left:-9999px}"),
    "skip link moved up": (
        '<a class="a" href="#x">Skip to main content</a>',
        ".a{position:absolute;top:0;transform:translateY(-200%)}.a:focus{transform:none}",
    ),
    "skip link just above, shown on focus": (
        '<a class="a" href="#x">Skip to main content</a>',
        ".a{position:absolute;top:-30px}.a:focus{top:0}",
    ),
    "carousel moved by transform": (
        '<div class="c"><div class="t"><div>Slide one is here</div><div>Slide two waits its turn</div></div></div>',
        ".c{overflow:hidden}.t{display:flex;transform:translateX(0)}.t>div{flex:0 0 100%}",
    ),
    "carousel that only declares a transition": (
        '<div class="c"><div class="t"><div>Slide one is here</div><div>Slide two waits its turn</div></div></div>',
        ".c{overflow:hidden}.t{display:flex;transition:transform .3s}.t>div{flex:0 0 100%}",
    ),
    "carousel that peeks at the next slide": (
        '<div class="c"><div class="t"><div>Slide one is here</div><div>Slide two waits its turn</div></div></div>',
        ".c{overflow:hidden}.t{display:flex;transform:translateX(0)}"
        ".t>div{flex:0 0 90%;white-space:nowrap;font-size:30px}",
    ),
    "sideways scroller": (
        '<div class="s"><span style="margin-left:2000px">Scroll to see me</span></div>',
        ".s{overflow-x:auto;white-space:nowrap}",
    ),
    "scroller inside a clipped box": (
        '<div class="o"><div class="s">one<br>two<br>three<br>four<br>five<br>six<br>seven</div></div>',
        ".o{height:60px;overflow:hidden}.s{height:60px;overflow:auto}",
    ),
    "closed accordion": ('<div class="a"><p>Folded answer text here</p></div><p>Next</p>', ".a{height:0;overflow:hidden}"),
    "read more preview": (
        '<div id="more" class="a">One<br>Two<br>Three<br>Four</div><button aria-controls="more" aria-expanded="false">'
        "Read more</button>",
        ".a{height:24px;overflow:hidden}",
    ),
    "screen reader text": (
        '<span class="sr">Opens in a new window</span>',
        ".sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}",
    ),
    "skip link with padding, clipped by clip-path": (
        '<a class="a" href="#x">Skip to content</a>',
        ".a{position:absolute;width:1px;height:1px;padding:8px 16px;overflow:hidden;white-space:nowrap;clip-path:inset(50%)}",
    ),
    "skip link with padding, clipped by clip": (
        '<a class="a" href="#x">Skip to content</a>',
        ".a{position:absolute;width:1px;height:1px;padding:8px 16px;overflow:hidden;white-space:nowrap;clip:rect(0 0 0 0)}",
    ),
    "closed menu that opens as a circle": (
        '<nav class="m"><p>Menu entry one</p><p>Menu entry two</p></nav>',
        ".m{position:absolute;inset:0;clip-path:circle(0 at 100% 0)}",
    ),
    "closed menu that opens as a curtain": (
        '<nav class="m"><p>Menu entry one</p><p>Menu entry two</p></nav>',
        ".m{position:absolute;inset:0;clip-path:polygon(0 0,100% 0,100% 0,0 0)}",
    ),
    "closed menu that opens downward": (
        '<nav class="m"><p>Menu entry one</p><p>Menu entry two</p></nav>',
        ".m{position:absolute;inset:0;clip-path:inset(0 0 100% 0)}",
    ),
    "ellipsis": (
        '<div class="e">A very long supplier name that is shortened on purpose with an ellipsis at the end</div>',
        ".e{width:120px;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}",
    ),
    "line clamp": (
        '<div class="e">A very long note that goes on and on for several lines before it is clamped to two</div>',
        ".e{width:160px;display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2;overflow:hidden}",
    ),
    "absolute box that escapes a clipping parent": (
        '<div class="p"><span class="q">Visible tooltip</span></div>',
        ".p{overflow:hidden;height:4px}.q{position:absolute;top:120px}",
    ),
    "closed drawer": (
        '<nav class="d"><a href="#x">Settings</a></nav>',
        ".d{position:fixed;top:0;left:0;width:240px;transform:translateX(-100%)}",
    ),
    "endless marquee": (
        '<div class="m"><div>Markets open higher as the invoice queue clears</div></div>',
        "@keyframes r{to{transform:translateX(-100%)}}.m{overflow:hidden;white-space:nowrap;font-size:30px}"
        ".m>div{animation:r 9s linear infinite}",
    ),
    "type that bleeds off on purpose": (
        '<div class="h"><b data-decorative="true">INVOICES AND MORE INVOICES</b></div>',
        ".h{overflow:hidden;white-space:nowrap;font-size:64px}",
    ),
    "tight headline": ('<div class="h">Glyphs gjpqy</div>', ".h{overflow:hidden;font-size:60px;line-height:1}"),
}


@pytest.mark.parametrize(("body", "css"), PARKED.values(), ids=PARKED)
def test_text_the_reader_can_reach_is_not_a_failure(tmp_path, body, css):
    assert failures(audit(tmp_path, body, css)) == {}


LOST = {
    "lines below a fixed height": (
        '<div class="box"><p>First line shown.<br>Second line lost.<br>Third line lost.</p></div>',
        ".box{height:40px;overflow:hidden}",
    ),
    "headline wider than its section": (
        '<div class="box">Every blocked invoice explained</div>',
        ".box{overflow:hidden;white-space:nowrap;font-size:44px}",
    ),
    "headline wider than its section with round corners": (
        '<div class="box">Every blocked invoice explained</div>',
        ".box{overflow:hidden;white-space:nowrap;font-size:44px;clip-path:inset(0 round 12px)}",
    ),
    "headline wider than its slanted section": (
        '<div class="box">Every blocked invoice explained</div>',
        ".box{overflow:hidden;white-space:nowrap;font-size:44px;clip-path:polygon(0 0,100% 0,100% 90%,0 100%)}",
    ),
    "headline wider than its section with cut corners": (
        '<div class="box">Every blocked invoice explained</div>',
        ".box{overflow:hidden;white-space:nowrap;font-size:44px;"
        "clip-path:polygon(calc(5% - 1px) 0,calc(100% - 9px) 0,calc(100% - 9px) 100%,calc(5% - 1px) 100%)}",
    ),
    "headline with a clip that has no effect": (
        '<div class="box">Every blocked invoice explained</div>',
        ".box{overflow:hidden;white-space:nowrap;font-size:44px;clip:rect(0 0 0 0)}",
    ),
    "second column pushed off a phone": (
        '<div class="g"><div>Left column</div><div>Right column is gone</div></div>',
        "body{overflow-x:hidden}.g{display:grid;grid-template-columns:400px 200px}",
    ),
    "left of the page": ('<p class="box">Total overdue</p>', ".box{margin-left:-40px}"),
    "wholly left of the page": ('<div class="box">Badge</div>', ".box{position:absolute;left:-200px;top:90px}"),
    "below a page that cannot scroll": (
        '<div class="box">The last step</div>',
        "html,body{height:100%;overflow:hidden}.box{margin-top:1200px}",
    ),
}


@pytest.mark.parametrize(("body", "css"), LOST.values(), ids=LOST)
def test_text_the_reader_loses_is_reported(tmp_path, body, css):
    report = audit(tmp_path, body, css)
    assert "cut-text" in failures(report), report
    assert_selectors_match_one_element(tmp_path / "page.html", report)


def test_a_selector_picks_the_faulty_one_of_two_alike(tmp_path):
    card = '<section class="card"><div><p class="note">{}</p></div></section>'
    body = card.format("Short") + card.format("Every blocked invoice explained in one very long line")
    report = audit(tmp_path, body, ".card{overflow:hidden}.note{white-space:nowrap;font-size:30px}")
    selector = failures(report)["cut-text"]["samples"][0]["selector"]
    from playwright.sync_api import sync_playwright

    with sync_playwright() as driver:
        browser = dstack_tooling.launch_chromium(driver)
        page = browser.new_page()
        page.goto((tmp_path / "page.html").as_uri())
        assert page.locator(selector).all_inner_texts() == ["Every blocked invoice explained in one very long line"]
        browser.close()


# --- Sideways scroll -------------------------------------------------------------------------------------------


@pytest.mark.parametrize("overflow", ["clip", "hidden"])
def test_a_page_that_cannot_scroll_sideways_does_not_overflow(tmp_path, overflow):
    css = f"html,body{{overflow-x:{overflow}}}.wide{{width:120vw;height:4px}}"
    assert failures(audit(tmp_path, '<div class="wide"></div><p>Nothing is cut</p>', css)) == {}


def test_hiding_overflow_turns_it_into_cut_text(tmp_path):
    line = "<p>This very long line of text runs off the right side of a phone and is lost to the reader</p>"
    found = failures(audit(tmp_path, line, "html,body{overflow-x:hidden}p{white-space:nowrap}"))
    assert list(found) == ["cut-text"]
    assert PHONE in found["cut-text"]["widths"]


@pytest.mark.parametrize(
    "body", ['<pre id="wide">' + "x" * 200 + "</pre>", '<div id="wide" style="width:1600px">Wide</div>'], ids=["text", "box"]
)
def test_real_sideways_scroll_names_the_wide_element(tmp_path, body):
    found = failures(audit(tmp_path, body))
    assert found["overflow-x"]["samples"][0]["selector"] == "#wide"


# --- Contrast --------------------------------------------------------------------------------------------------


def test_every_text_is_checked_for_contrast_however_far_down(tmp_path):
    body = "".join(f"<p>Line {n}</p>" for n in range(60))
    body += '<footer><p style="color:#bbb">Faint footer</p><span style="color:oklch(85% 0 0)">faint note</span></footer>'
    report = audit(tmp_path, body, check_craft=True)
    assert report["checked"]["contrast"] == 63
    contrast = failures(report)["craft-computed-contrast"]
    assert contrast["count"] == 2
    assert "needs 4.5:1" in contrast["samples"][0]["found"]


def test_a_gradient_over_the_page_color_does_not_stop_the_contrast_check(tmp_path):
    css = "body{background:#f5f0e4 radial-gradient(at 10% 0, #fffcf3aa, #f5f0e400 60%)}.faint{color:#c9c4b8}"
    report = audit(tmp_path, '<p class="faint">Faint on a glow</p>', css, check_craft=True)
    assert report["checked"]["contrast"] == 2
    assert "craft-computed-contrast" in failures(report)


def test_text_over_a_picture_is_not_guessed_at(tmp_path):
    photo = "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='9' height='9'%3E%3Crect width='9' height='9'/%3E%3C/svg%3E"
    body = f'<div class="hero"><img src="{photo}" alt="" width="300" height="120"><p>White caption</p></div>'
    report = audit(tmp_path, body, ".hero{position:relative}p{position:absolute;top:8px;color:#fff;margin:0}", check_craft=True)
    assert "craft-computed-contrast" not in failures(report)
    assert report["checked"]["contrast"] == 1
    skipped = [(one["text"], one["why"]) for one in report["checked"]["contrast_skipped"]]
    assert skipped == [("White caption", "placed over another element")]


TALL = (
    '@font-face{font-family:Tall;src:local("Liberation Sans"),local("Arial");ascent-override:140%}'
    "div{overflow:hidden}h2{margin:0;font:90px/1 Tall}.flush{text-box:trim-both cap alphabetic}"
)


def lost(folder: Path, body: str) -> tuple[int, str]:
    found = failures(audit(folder, body, TALL))["cut-text"]["samples"][0]["found"]
    pixels, _, side = found.partition(",")[0].partition("px lost at the ")
    return int(pixels), side


def test_only_letters_count_as_cut_not_the_empty_part_of_their_line(tmp_path):
    # Round letters are drawn a little taller than flat ones, so a title flush with an edge loses a trace of them.
    flush = "".join(
        f'<div style="margin-bottom:40px"><h2 class="flush" style="font-size:{size}px">{word}</h2></div>'
        for size in (20, 40, 64, 90, 120)
        for word in ("DRIFT", "SOLO", "we can", "Type<br>SOLO")
    )
    assert failures(audit(tmp_path, flush, TALL)) == {}
    for size, up in ((90, 20), (90, 8), (20, 5)):
        pixels, side = lost(tmp_path, f'<div><h2 class="flush" style="font-size:{size}px;margin-top:-{up}px">DRIFT</h2></div>')
        assert abs(pixels - up) <= 1 and side == "top"


def test_the_report_says_which_letters_are_lost_and_where(tmp_path):
    # Two boxes cut the same line. The first takes only its empty part.
    boxes = '<div style="margin-top:20px"><div style="margin-top:-55px"><h2 style="line-height:1.6;margin-top:-35px">DRIFT</h2></div></div>'
    pixels, side = lost(tmp_path, boxes)
    assert abs(pixels - 27) <= 2 and side == "top"
    # The top of the box takes 57px of the line, but no letter. The bottom takes the end of g, y and p.
    pixels, side = lost(tmp_path, '<div style="height:80px"><h2 style="line-height:1.6;margin-top:-57px">gypsy</h2></div>')
    assert abs(pixels - 7) <= 2 and side == "bottom"
    # The first line has only low letters. The tall ones of the second line do not count.
    pixels, side = lost(tmp_path, '<div><h2 style="line-height:1.6;margin-top:-84px">we can<br>Jump</h2></div>')
    assert abs(pixels - 7) <= 2 and side == "top"
    # Lines and capitals of a drawing.
    drawing = '<svg width="300" height="90" style="font:40px Arial"><text y="-2">Gone<tspan x="0" dy="40">Here</tspan><tspan x="0" dy="40">Here</tspan></text></svg>'
    assert lost(tmp_path, drawing)[0] > 30
    shaved = '<svg width="300" height="90" style="font:64px Arial"><text y="36" style="text-transform:uppercase">revenue</text></svg>'
    assert lost(tmp_path, shaved)[0] > 9


def test_text_that_runs_down_the_page_can_be_cut(tmp_path):
    sideways = "div{overflow:hidden;height:300px}p{margin:-90px 0 0;font:40px/1 Arial;writing-mode:vertical-rl}"
    assert "cut-text" in failures(audit(tmp_path, "<div><p>Reading down</p></div>", sideways))


# --- Collapsed columns -----------------------------------------------------------------------------------------


def test_a_squeezed_column_is_reported_at_the_width_where_it_happens(tmp_path):
    body = (
        '<div class="g"><p>The quarterly review found that most blocked lines came from one price change.</p>'
        "<div>Side</div></div>"
    )
    found = failures(audit(tmp_path, body, ".g{display:grid;grid-template-columns:minmax(0,1fr) 330px}"))
    assert found["collapsed-text"]["widths"] == [PHONE]


def test_a_few_large_words_may_stand_one_below_the_other(tmp_path):
    css = "h2{width:200px;font-size:48px;line-height:1.1}.row{display:flex;font-size:36px}.row div{flex:none;width:240px}"
    assert failures(audit(tmp_path, "<h2>Where the mesh ends.</h2>", css)) == {}
    many = failures(audit(tmp_path, "<h2>Where the mesh ends and the paper begins</h2>", css))
    assert "8 words on" in many["collapsed-text"]["samples"][0]["found"]
    # Squeezed by what stands beside it: no room for a word, or words that break.
    for style in ("width:94px;font-size:36px", "width:130px;font-size:40px;overflow-wrap:anywhere"):
        headline = f'<h2 style="{style}">Frequently asked billing questions</h2>'
        assert "collapsed-text" in failures(audit(tmp_path, headline, css)), style


def test_short_labels_cells_and_deliberate_stacks_are_not_collapsed(tmp_path):
    body = (
        '<div class="narrow">Save all changes</div>'
        "<table><tr><td>Zurich</td><td>Basel</td></tr></table>"
        '<div class="up">Reading down the spine of the binder</div>'
        '<div class="poster">Make it very small now</div>'
        '<address class="narrow">221<br>Baker<br>Street<br>London</address>'
        '<a class="narrow">Invoice Discrepancy Workbench &rarr;</a>'
    )
    css = ".narrow{display:block;width:60px}.up{writing-mode:vertical-rl;height:400px}.poster{font-size:120px;line-height:1.1}"
    assert failures(audit(tmp_path, body, css)) == {}


# --- Overlap ---------------------------------------------------------------------------------------------------


def test_overlapping_text_is_found_without_node(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))
    assert shutil.which("node") is None
    body = '<div class="s"><span>Alpha text here</span><span>Beta text here</span></div>'
    css = ".s{position:relative;height:80px}.s>span{position:absolute;top:0;left:0}.s>span+span{top:4px;left:4px}"
    report = audit(tmp_path, body, css)
    overlap = failures(report)["text-overlap"]
    assert overlap["count"] == 1
    assert "shared with" in overlap["samples"][0]["found"]
    assert_selectors_match_one_element(tmp_path / "page.html", report)


def test_text_that_only_looks_stacked_is_not_overlap(tmp_path):
    body = (
        '<p class="w"><span class="tag">New</span> <a href="#x">a link long enough to wrap onto two lines</a></p>'
        '<div class="a"><p>Folded answer</p></div><p>Following paragraph</p>'
        + "<p>Filler</p>" * 40
        + '<div class="bar">Total due today</div>'
    )
    css = ".w{max-width:220px;line-height:1}.tag{display:inline-block}.a{height:0;overflow:hidden}.bar{position:fixed;bottom:0;left:0}"
    assert "text-overlap" not in failures(audit(tmp_path, body, css))


def test_a_layered_headline_and_tall_inline_type_are_not_overlap(tmp_path):
    body = (
        '<div class="hero"><h2>Quiet physics</h2><div aria-hidden="true"><span>Quiet physics</span></div></div>'
        '<div><span class="big">500,000</span><div>of liquid water</div></div>'
    )
    css = (
        ".hero{position:relative}h2,.hero span{font:60px/1 Arial;margin:0}.hero>div{position:absolute;top:0;left:0}"
        ".hero span{display:block}.big{font-size:80px;line-height:0.9}"
    )
    assert failures(audit(tmp_path, body, css)) == {}


def test_sentences_with_marked_up_words_that_collide_are_overlap(tmp_path):
    body = (
        '<div class="s"><div>Total due today <b>now</b></div>'
        '<div>Shipping is free <b style="margin-left:300px">yes</b></div></div>'
    )
    report = audit(tmp_path, body, ".s{position:relative;height:80px}.s>div{position:absolute;top:0;left:0}")
    assert "text-overlap" in failures(report), report
    assert_selectors_match_one_element(tmp_path / "page.html", report)


def test_marked_up_words_in_tight_lines_are_not_overlap(tmp_path):
    body = (
        '<p class="w">The <b>total</b> due is <a href="#x">shown on the invoice</a> and <em>never changes</em> after '
        '<span class="tag">approval</span> by the <code>buyer</code> or <b>anyone else</b></p>'
        '<h2 class="w">A headline with <em>one word</em> in italics over three lines</h2>'
        '<div class="hero"><h2>Quiet <em>physics</em></h2><div aria-hidden="true"><h2>Quiet <em>physics</em></h2></div></div>'
    )
    css = (
        ".w{max-width:220px;line-height:0.95}.tag{display:inline-block}.hero{position:relative}"
        ".hero h2{margin:0;line-height:1}.hero>div{position:absolute;top:0;left:0}"
    )
    assert "text-overlap" not in failures(audit(tmp_path, body, css))


def test_a_fixed_header_that_hides_the_top_of_the_page_is_overlap(tmp_path):
    body = '<div class="bar">Draft, not for release</div><p>Body</p>'
    assert "text-overlap" in failures(audit(tmp_path, body, ".bar{position:fixed;top:20px;left:0}h1{margin:0}"))


# --- Drawings and large pages ------------------------------------------------------------------------------------


def test_a_standalone_drawing_is_audited(tmp_path):
    drawing = tmp_path / "plate.svg"
    drawing.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200">'
        '<text x="20" y="50" font-size="24">Quarterly total</text>'
        '<text x="30" y="56" font-size="24">Overlapping label</text></svg>',
        encoding="utf-8",
    )
    report = dstack_tooling.run_dom_audit(drawing, out_png=tmp_path / "plate.png", check_a11y=True, check_craft=True)
    assert list(failures(report)) == ["text-overlap"]
    assert report["checked"]["text"] == 2


def test_text_past_the_edge_of_an_inline_drawing_is_cut(tmp_path):
    body = '<svg width="120" height="60"><text x="60" y="30" font-size="20">Cut off by the drawing</text></svg>'
    assert "cut-text" in failures(audit(tmp_path, body))


def test_a_pile_of_thousands_of_labels_finishes_and_counts_each_once(tmp_path):
    body = '<div class="pile">' + "".join(f"<span>label {n}</span>" for n in range(2000)) + "</div>"
    css = ".pile{position:relative;height:40px}.pile>span{position:absolute;top:0;left:0}"
    report = audit(tmp_path, body, css, responsive=False, check_craft=True)
    assert failures(report)["text-overlap"]["count"] == 1999
    assert report["checked"]["contrast"] == 2001


# --- Measured when settled -------------------------------------------------------------------------------------


def test_an_entry_animation_is_measured_after_it_ends(tmp_path):
    css = (
        "@keyframes arrive{from{opacity:0;transform:translateX(-600px)}to{opacity:1;transform:none}}"
        "p{color:#ccc;animation:arrive 30s 10s both}"
    )
    found = failures(audit(tmp_path, "<p>Faint and late</p>", css, check_craft=True))
    assert list(found) == ["craft-computed-contrast"]


def test_content_revealed_by_scrolling_is_measured(tmp_path):
    body = (
        '<div style="height:2500px"></div><p class="io">Revealed by script</p><p class="view">Revealed by the timeline</p>'
        "<script>const io=new IntersectionObserver(es=>es.forEach(e=>{if(e.isIntersecting)e.target.classList.add('on')}));"
        "io.observe(document.querySelector('.io'))</script>"
    )
    css = (
        ".io{opacity:0;color:#ccc}.io.on{opacity:1}@keyframes ink{from{opacity:0}to{opacity:1}}"
        ".view{animation:ink linear both;animation-timeline:view()}"
    )
    report = audit(tmp_path, body, css, check_craft=True)
    contrast = failures(report)["craft-computed-contrast"]
    assert [sample["text"] for sample in contrast["samples"]] == ["Revealed by script"]
    assert report["checked"]["contrast"] == 3


# --- Accessible names ------------------------------------------------------------------------------------------


def test_a_control_named_by_its_picture_or_value_has_a_name(tmp_path):
    body = (
        '<a href="#x"><img alt="Home" width="48" height="48"></a><input type="submit" value="Send">'
        '<label><input type="checkbox" class="sr"><span>Remember this choice for next time</span></label>'
    )
    css = "a,input,label{display:inline-block;min-width:60px;min-height:48px}.sr{position:absolute;opacity:0.01;width:1px;height:1px}"
    found = failures(audit(tmp_path, body, css.replace("a,input,label", "a,[type=submit],label"), check_a11y=True))
    assert "a11y-control-label" not in found
    assert "a11y-tap-target" not in found


def test_the_options_of_a_select_and_the_text_of_a_textarea_are_not_its_name(tmp_path):
    body = "<select><option>Switzerland</option></select><textarea>Dear supplier</textarea>"
    found = failures(audit(tmp_path, body, "select,textarea{width:200px;height:48px}", check_a11y=True))
    assert found["a11y-control-label"]["count"] == 2


def test_a_labeled_select_or_textarea_has_a_name(tmp_path):
    body = (
        '<label for="c">Country</label><select id="c"><option>Switzerland</option></select>'
        "<label>Note <textarea>Dear supplier</textarea></label>"
        '<select aria-label="Currency"><option>CHF</option></select><textarea placeholder="Reason"></textarea>'
        '<div role="button" tabindex="0">Approve</div>'
    )
    css = "select,textarea,[role=button]{display:block;width:200px;height:48px}"
    assert "a11y-control-label" not in failures(audit(tmp_path, body, css, check_a11y=True))


# --- Small text ------------------------------------------------------------------------------------------------

SMALL = {
    "div": '<div class="s">Due soon</div>',
    "span beside larger text": '<p>Total <span class="s">excluding tax</span></p>',
    "label": '<label class="s">Name <input></label>',
    "time": '<time class="s">12 May</time>',
    "button": '<button class="s">Save</button>',
    "header cell": '<table><tr><th class="s">Amount</th></tr></table>',
    "drawing scaled down": '<svg viewBox="0 0 1000 100" width="100%"><text x="0" y="50" font-size="16">Paid</text></svg>',
    "part of a drawing": '<svg width="200" height="50"><text y="30" font-size="16">Paid <tspan font-size="8">net</tspan></text></svg>',
    "box scaled down": '<div style="transform:scale(.5)"><p>Half size</p></div>',
    "box with the scale property": '<div style="scale:.5"><p>Half size</p></div>',
    "zoomed out box": '<div style="zoom:.5"><p>Half size</p></div>',
}


@pytest.mark.parametrize("body", SMALL.values(), ids=SMALL)
def test_small_text_is_reported_in_any_element(tmp_path, body):
    report = audit(tmp_path, body, ".s{font-size:11px}", check_a11y=True)
    assert "a11y-body-font-floor" in failures(report), report
    assert_selectors_match_one_element(tmp_path / "page.html", report)


def test_text_that_need_not_be_read_or_shows_large_enough_is_not_small(tmp_path):
    body = (
        "<p>A note<sup>1</sup> on H<sub>2</sub>O<sup><a href='#x'>2</a></sup></p>"
        '<div data-decorative="true"><span class="s">LOREM</span><svg width="90" height="20">'
        '<text y="15" font-size="5">Ipsum</text></svg></div>'
        '<svg width="90" height="20"><g data-decorative="true"><text y="15" font-size="5">Dolor</text></g></svg>'
        '<svg viewBox="0 0 100 20" width="300" height="60"><text y="15" font-size="6">Drawn large</text></svg>'
        '<div style="transform:scale(2);transform-origin:0 0;height:40px"><span class="s">Shown large</span></div>'
        '<span style="transform:scale(.5)">An inline box ignores a transform</span>'
        '<span class="s sr">Opens in a new window</span><div class="s folded">Folded away</div>'
        '<div class="s" style="display:none">Gone</div><p style="font-size:12px">Just large enough</p>'
    )
    css = (
        ".s{font-size:9px}.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}"
        ".folded{height:0;overflow:hidden}"
    )
    assert "a11y-body-font-floor" not in failures(audit(tmp_path, body, css, check_a11y=True))


# --- The report ------------------------------------------------------------------------------------------------


def test_a_tap_target_is_what_a_finger_can_hit(tmp_path):
    body = """
      <a class="skip" href="#main">Skip to main content</a>
      <p>Read <a href="#a">the guide</a> first.</p>
      <figure><figcaption>Made by <a href="#b">blind-pack</a>.</figcaption></figure>
      <dl><dt>FFmpeg</dt><dd>For <a href="#c">omni</a>, <a href="#d">video-qa</a>.</dd></dl>
      <button class="touch">Save</button> <a class="stretched" href="#e">Permalink</a>"""
    css = """.touch{min-height:24px}.stretched{display:inline-block;position:relative}
      .stretched::after{content:"";position:absolute;inset:-12px 0}
      .skip{position:absolute;width:1px;height:1px;overflow:hidden;white-space:nowrap;clip-path:inset(50%)}
      @media (pointer:coarse){.touch{min-height:44px}}"""
    report = audit(tmp_path, body, css, check_a11y=True)
    assert report["ok"], json.dumps(report["a11y"], indent=1)

    menu = '<ul><li><a href="#a">Guide for new users</a></li><li><a href="#b">Install it now</a></li></ul>'
    found = failures(audit(tmp_path, menu, check_a11y=True))["a11y-tap-target"]
    assert (found["count"], found["widths"][-1]) == (2, PHONE)


def test_a_plain_page_of_text_passes_and_an_empty_one_says_why(tmp_path):
    assert audit(tmp_path, "<p>Only words here.</p>", responsive=False)["ok"]
    empty = tmp_path / "empty.html"
    empty.write_text("<!doctype html><title>Empty</title>", encoding="utf-8")
    report = dstack_tooling.run_dom_audit(empty, out_png=tmp_path / "empty.png")
    assert list(failures(report)) == ["blank-page"]


def test_a_clean_report_is_short(tmp_path):
    report = audit(tmp_path, "<p>All good.</p>", check_a11y=True, check_craft=True)
    assert report["ok"] and next(iter(report)) == "ok"
    assert len(json.dumps(report, indent=2)) < 2_000


def test_a_bad_report_leads_with_the_failures_and_names_each_thing_once(tmp_path):
    body = (
        '<div class="box"><p>One<br>Two<br>Three</p></div>'
        + '<button class="t">x</button>' * 30
        + '<p class="faint">Faint</p>' * 30
        + '<img width="20" height="20">' * 9
        + '<table><tr><td>1,200</td></tr></table><div class="a"><div class="a"><div class="a">Boxed</div></div></div>'
        + f'<p class="wide">{"A long line of prose that nobody constrained. " * 8}</p>'
        + '<div onclick="go()">Click here</div><pre>' + "x" * 300 + "</pre>"
    )
    css = (
        "*:focus{outline:none}.box{height:20px;overflow:hidden}.t{width:8px;height:8px;transition:width 900ms ease-in}"
        ".faint{color:#ccc;font-size:9px}.a{border:1px solid #000}.wide{width:1400px;line-height:1}"
        "@keyframes pop{from{transform:scale(0)}}"
    )
    report = audit(tmp_path, body, css, check_a11y=True, check_craft=True)
    assert len(failures(report)) >= 14
    assert list(report)[:4] == ["ok", "layout", "a11y", "craft"]
    rules = [v["rule"] for family in ("layout", "a11y", "craft") for v in report[family]["violations"]]
    assert len(rules) == len(set(rules))
    assert all(len(v["samples"]) <= 3 and v["widths"] for v in failures(report).values())
    assert len(json.dumps(report, indent=2)) < 8_000
    assert_selectors_match_one_element(tmp_path / "page.html", report)


def test_a_typical_bad_report_fits_in_five_kilobytes(tmp_path):
    body = '<button class="t">x</button>' * 30 + '<p class="faint">Faint</p>' * 30 + '<img width="20" height="20">' * 9
    body += '<div class="box">One<br>Two</div>'
    css = ".box{height:20px;overflow:hidden}.t{width:8px;height:8px}.faint{color:#ccc;font-size:9px}"
    report = audit(tmp_path, body, css, check_a11y=True, check_craft=True)
    assert len(failures(report)) == 5
    assert len(json.dumps(report, indent=2)) < 5_000
    assert failures(report)["a11y-tap-target"]["count"] == 30


def test_passing_families_come_after_failing_ones(tmp_path):
    report = audit(tmp_path, '<p style="color:#ccc">Faint</p>', check_a11y=True, check_craft=True)
    assert list(report)[:2] == ["ok", "craft"]


# --- The files of a page ----------------------------------------------------------------------------------------


def site(folder: Path, *names: str) -> Path:
    for name in names:
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(name)
    return folder


def read(page: Path, *links: str) -> list[str]:
    """What a page gets for each of its links: the text of the file, or the start of the reason why not."""
    answers = []
    with dstack_tooling.serve_page(dstack_tooling.Site(page)) as (address, _):
        for link in links:
            try:
                answers.append(urlopen(urljoin(address, link)).read().decode())
            except HTTPError as error:
                answers.append(error.reason.partition(".")[0])
    return answers


OUTSIDE = "Not in the project"
PRIVATE = "A name that starts with a dot is private, so the page does not get it"
MISSING = "File not found"


def test_a_page_finds_the_files_of_its_project(tmp_path, monkeypatch):
    folder = site(tmp_path, "style.css", "docs/index.html", "docs/style.css", "docs/logo.svg", "docs/guide/a.html")
    page = folder / "docs/guide/a.html"
    links = ("", "../index.html", "../../style.css", "/logo.svg", "gone.css", "/gone.css", "../")
    assert read(page, *links) == ["docs/guide/a.html", *[OUTSIDE] * 3, MISSING, *[OUTSIDE] * 2]
    found = ["docs/guide/a.html", "docs/index.html", "style.css", "docs/logo.svg", MISSING, OUTSIDE, "docs/index.html"]
    with monkeypatch.context() as patch:
        patch.chdir(folder)
        assert read(page, *links) == found
    (folder / ".git").mkdir()
    assert read(page, *links) == found
    (folder / "docs/.git").write_text("a repository inside another one")
    assert read(page, "../index.html", "../../style.css") == ["docs/index.html", OUTSIDE]


def test_a_page_with_links_from_the_top_is_served_from_the_top_of_its_site(tmp_path):
    folder = site(tmp_path, ".git/config", "index.html", "a.css", "js/b.js", "js/c.js", "blog/js/c.js", "blog/index.html")
    page = folder / "blog/post.html"
    page.write_text('<link href="/a.css"><script src="/js/b.js"></script><a href="/js/c.js">c</a><a href="/">Home</a>')
    assert dstack_tooling.Site(page).path == "/blog/post.html"
    assert read(page, "/js/c.js", "js/c.js", "/", "/gone.css") == ["js/c.js", "blog/js/c.js", "index.html", MISSING]
    index = folder / "blog/index.html"
    index.write_text("<style>@import url(/a.css)</style>")
    assert dstack_tooling.Site(index).path == "/blog/"
    # The site cannot start in blog/, although it has one of these files, because the page also uses one above it.
    index.write_text('<script type="module">import "/js/c.js"; import "../js/b.js"</script>')
    assert read(index, "/js/c.js", "../js/b.js") == ["js/c.js", "js/b.js"]


@pytest.mark.parametrize("checkout", ["my shop", "my-shop-main"])
def test_a_project_page_starts_with_the_name_of_its_repository(tmp_path, checkout):
    """GitHub publishes it at /name/, where a link without the name is broken."""
    names = ("dist/a.css", "dist/js/b.js", "dist/logo.svg", "dist/about.html", "other/index.html")
    folder = site(tmp_path / checkout, ".git/config", *names)
    page = folder / "dist/index.html"
    page.write_text(
        '<link href="/my%20shop/a.css"><script src="/my%20shop/js/b.js"></script><img src="/logo.svg">'
        '<a href="../other/index.html">Another project</a>'
    )
    checked = dstack_tooling.Site(page)
    assert checked.path == "/my%20shop/"
    found = ["dist/a.css", "dist/js/b.js", "dist/about.html", MISSING]
    assert read(page, "/my%20shop/a.css", "js/b.js", "about.html", "gone.css") == found
    assert read(page, "/logo.svg") == ["Not below /my%20shop/, where the other files of this site are"]
    # In a folder with another name, such as a second clone, the address is only known from the links.
    guess = "Works only where the site is published at /my%20shop/, because its links start with that."
    assert checked.notes() == ([] if checkout == "my shop" else [guess])


def test_a_base_element_tells_where_the_links_of_a_page_start(tmp_path):
    folder = site(tmp_path / "shop", ".git/config", "dist/main.js", "dist/a.css")
    page = folder / "dist/de/index.html"
    page.parent.mkdir()
    page.write_text('<base href="/shop/"><script src="main.js"></script>')
    assert dstack_tooling.Site(page).path == "/shop/de/"
    assert read(page, "/shop/main.js") == ["dist/main.js"]
    # Nothing is above the top of a site, so a browser asks for /a.css.
    page.write_text('<base target="_top" href="/de/"><link rel="stylesheet" href="../../a.css">')
    assert dstack_tooling.Site(page).path == "/de/"
    assert read(page, "/a.css") == ["dist/a.css"]


@pytest.mark.parametrize("name", ["docs", "site"])
@pytest.mark.parametrize("link", ["../a.css", "/a.css"])
def test_a_file_from_outside_a_folder_that_may_be_published_alone_is_named(tmp_path, name, link):
    folder = site(tmp_path, ".git/config", "a.css", f"{name}/b.css").resolve()
    report = audit(folder / name, f'<link rel="stylesheet" href="{link}"><link rel="stylesheet" href="b.css">')
    assert report["ok"], report
    assert report["warnings"][0] == (
        f"Not in {name}, so missing where only that folder is published, as on GitHub Pages: {folder.as_posix()}/a.css."
    )
    assert "warnings" not in audit(folder / name, '<link rel="stylesheet" href="b.css">')


@pytest.mark.parametrize("copied", [(), ("dist/a.css",)])
def test_a_built_site_does_not_borrow_what_its_build_forgot(tmp_path, copied):
    folder = site(tmp_path, ".git/config", "a.css", "logo.svg", "dist/index.html", *copied)
    page = folder / "dist/index.html"
    page.write_text('<link rel="stylesheet" href="/a.css"><img src="/logo.svg" alt="">')
    missing = "Not in dist, so it is missing when that folder is published"
    assert read(page, "/a.css", "/logo.svg") == (["dist/a.css", MISSING] if copied else [missing] * 2)
    page.write_text('<img src="../logo.svg" alt="">')
    assert read(page, "../logo.svg") == [missing]


def test_a_page_cannot_read_what_is_private(tmp_path, monkeypatch):
    secret = (site(tmp_path, "secret.txt") / "secret.txt").as_posix()
    private = (".env", ".git/config", "web/.env", "web/pages/.env")
    pages = ("web/pages/a.html", "web/.out/c.html", "web/.out/d/e.css", "web/.out/.f.html")
    folder = site(tmp_path / "project", *private, *pages)
    page = folder / "web/pages/a.html"
    assert read(page, "../../.env", "../../.git/config", "../.env", "/.env", ".env") == [PRIVATE] * 5
    above = dstack_tooling._ABOVE
    tricks = (f"{above}/{secret}", f"/{quote(secret, safe='')}", f"{above}/%2e%2e/secret.txt", "/%2e%2e/secret.txt")
    assert read(page, *tricks, above * 99 + "/%2e%2e/secret.txt") == [OUTSIDE] * 5
    for name, target in (("env", folder / ".env"), ("secret", secret)):
        (page.parent / name).mkdir()
        (page.parent / name / "index.html").symlink_to(target)
    assert read(page, "env/", "env/index.html", "secret/", "secret") == [PRIVATE, PRIVATE, OUTSIDE, OUTSIDE]
    # A page may lie in a hidden folder, and may have a hidden name.
    assert read(folder / "web/.out/d/e.css", "", "../c.html", "../../.env") == ["web/.out/d/e.css", "web/.out/c.html", PRIVATE]
    assert read(folder / "web/.out/.f.html", "") == ["web/.out/.f.html"]
    monkeypatch.setenv("HOME", str(folder / "web"))
    monkeypatch.setenv("USERPROFILE", str(folder / "web"))
    assert read(page, "", "../../.env", "../.out/c.html") == ["web/pages/a.html", OUTSIDE, OUTSIDE]


def test_a_page_finds_packages_that_are_links_into_a_hidden_folder(tmp_path):
    folder = site(tmp_path, ".git/config", "node_modules/.pnpm/three@1/node_modules/three/three.js", "demo/index.html")
    (folder / "node_modules/three").symlink_to(".pnpm/three@1/node_modules/three", target_is_directory=True)
    assert read(folder / "demo/index.html", "../node_modules/three/three.js")[0].endswith("three.js")


def test_a_page_from_disk_cannot_run_a_private_file(tmp_path):
    folder = site(tmp_path, ".git/config", "web/index.html")
    (folder / ".env").write_text('KEY="made-up"')
    load = "document.head.append(Object.assign(document.createElement('script'), {src: '../.env', onload}))"
    body = f"<p>A</p><script>const onload = () => console.error(KEY); if (location.protocol === 'file:') {load}</script>"
    report = audit(folder / "web", body)
    assert report["ok"] and "/.env" in report["warnings"][0] and "made-up" not in json.dumps(report)


def test_a_missing_file_is_named_and_a_missing_icon_is_not(tmp_path):
    folder = site(tmp_path, "style.css", "Über uns/a.txt") / "Über uns"
    links = '<link rel="stylesheet" href="../style.css?v=2"><img src="team photo.png" alt="">'
    found = [one["found"] for one in failures(audit(folder, links))["console-error"]["samples"]]
    assert sorted(found) == [
        "404 (File not found) " + (folder / "team photo.png").as_posix(),
        f"404 ({dstack_tooling.Site(folder / 'page.html').not_here}) {tmp_path.as_posix()}/style.css?v=2",
    ]
    long = f"<img src='/{'9j/4AAQSk' * 9000}' alt=''>"
    assert "net::" not in json.dumps(failures(audit(tmp_path, long)))


# --- Screenshots -----------------------------------------------------------------------------------------------


def test_screenshots_stay_out_of_the_project_and_are_overwritten(tmp_path):
    page = write(tmp_path, "<p>Proof</p>")
    reference = tmp_path / "page.png"
    reference.write_bytes(b"a reference image of the user's")
    first = dstack_tooling.run_dom_audit(page, responsive=True)
    again = dstack_tooling.run_dom_audit(page, responsive=True)
    assert reference.read_bytes() == b"a reference image of the user's"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["page.html", "page.png"]
    assert first["screenshots"] == again["screenshots"]
    shots = [Path(p) for p in first["screenshots"]]
    assert len(shots) == 3 and all(s.is_file() and s.is_relative_to(tempfile.gettempdir()) for s in shots)
    other = dstack_tooling.run_dom_audit(write(tmp_path, "<p>Other</p>", name="other.html"))
    assert Path(other["screenshots"][0]).parent != shots[0].parent


def test_a_responsive_check_keeps_a_picture_of_the_whole_page(tmp_path):
    body = "<p>Line</p>" * 60
    tall = [Image.open(shot).size for shot in audit(tmp_path, body, responsive=True)["screenshots"]]
    assert [width for width, _ in tall] == [1440, 768, 390]
    assert all(height > 1_100 for _, height in tall)
    fixed = audit(tmp_path, body, responsive=False, viewport=(900, 700))["screenshots"]
    assert Image.open(fixed[0]).size == (900, 700)


def test_a_page_that_only_works_from_a_server_is_named(tmp_path):
    (tmp_path / "app.js").write_text("export const ready = true")
    module = '<script type="module">import { ready } from "./app.js"; document.body.dataset.ready = ready</script>'
    report = audit(tmp_path, module)
    assert report["ok"]
    assert "double click" in report["warnings"][0]
    assert "warnings" not in audit(tmp_path, "<script>document.body.dataset.ready = true</script>")


def test_the_picture_is_taken_last_and_shows_the_page_as_it_was(tmp_path):
    """Chromium can shrink the window to 1x1 while it takes a picture of a whole page, so nothing may be measured then."""
    skip = '<a class="skip" href="#x">Skip to content</a><p id="x">Text</p>'
    css = ".skip{position:absolute;top:-60px;left:0;padding:20px;background:#f00;color:#000}.skip:focus{top:0}"
    report = audit(tmp_path, skip + "<script>addEventListener('resize', () => { throw Error('resized') })</script>", css)
    assert report["ok"], report["layout"]
    for shot in report["screenshots"]:
        assert Image.open(shot).convert("RGB").getpixel((8, 8)) == (255, 255, 255)


def test_the_report_lists_every_type_size_on_the_page(tmp_path):
    body = '<div style="font-size:15px">Label <span style="font-size:21px">21:40</span></div><p style="font:13px serif">Note</p>'
    telemetry = audit(tmp_path, body, check_craft=True)["craft"]["telemetry"]
    assert {13, 15, 21} <= set(telemetry["font_sizes"])
    assert "serif" in telemetry["font_families"]


def test_out_png_names_the_screenshots(tmp_path):
    page = write(tmp_path, "<p>Proof</p>")
    out = tmp_path / "out" / "audit.png"
    run = subprocess.run(
        [sys.executable, str(SKILL / "scripts/dstack_cli.py"), "dom-audit", str(page), "--responsive", "--out-png", out],
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(run.stdout)["screenshots"] == [str(out), f"{out.parent}/audit_768.png", f"{out.parent}/audit_390.png"]
    assert all(Path(p).is_file() for p in json.loads(run.stdout)["screenshots"])


# --- The blocks that the skill ships ---------------------------------------------------------------------------


def specimen(folder: Path, open_palette: bool) -> Path:
    """One page that uses every UI block, once in the default colors and once in each chord."""
    for name in ("swiss-typographic-tokens.css", "keyboard-command-surface.js", "tufte-data-micro.js"):
        shutil.copy(BLOCKS / name, folder / name)
    css = (BLOCKS / "swiss-typographic-tokens.css").read_text(encoding="utf-8")
    chords = [""] + re.findall(r'\[data-chord="([\w-]+)"\]', css)
    assert len(chords) > 5
    sections = "".join(
        f"""<section class="chord" data-chord="{chord}"><div class="swiss-grid">
<div class="span-8 band-structural"><div class="label-caps">{chord or "default"}</div><h2>Release the invoice</h2>
<p>One line is billed above the order, so the payment waits until someone checks the price against the contract.</p>
<button type="button" class="ui-btn">Cancel <kbd class="keycap">Esc</kbd></button>
<button type="button" class="ui-btn ui-btn--primary">Release</button>
<button type="button" class="ui-btn" aria-label="Undo" data-icon="undo"></button></div>
<div class="span-4 rule-top"><div class="value-primary" data-numeric>$1,420.50</div><span data-spark></span>
<div class="row-item"><button type="button" class="ui-btn row-actions">Open</button></div></div></div></section>"""
        for chord in chords
    )
    page = folder / "specimen.html"
    page.write_text(
        f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Blocks</title>
<link rel="stylesheet" href="swiss-typographic-tokens.css">
<style>.chord{{background:var(--ground);color:var(--ink);padding:var(--sp-6) 0}}</style>
<main><h1 class="swiss-grid">UI blocks</h1>
<div class="split-doc swiss-grid"><p>The document column.</p><p>The side column.</p></div>{sections}
<dialog class="ui-dialog" aria-label="Commands"><input aria-label="Search commands" style="min-height:44px">
<ul role="listbox"></ul></dialog></main>
<script type="module">
import {{mountCommandPalette}} from './keyboard-command-surface.js';
import {{renderSparklineSVG, renderCrispIcon}} from './tufte-data-micro.js';
for (const s of document.querySelectorAll('[data-spark]')) s.innerHTML = renderSparklineSVG([3,5,4,8,7], {{label: 'Price'}});
for (const b of document.querySelectorAll('[data-icon]')) b.innerHTML = renderCrispIcon(b.dataset.icon);
const dialog = document.querySelector('dialog');
const palette = mountCommandPalette({{dialog, input: dialog.querySelector('input'), list: dialog.querySelector('ul'),
  commands: [{{label: 'Release invoice', shortcut: 'R'}}, {{label: 'Ask the buyer', shortcut: 'A'}}]}});
if ({str(open_palette).lower()}) palette.open();
window.__DSTACK_READY__ = true;
</script></html>""",
        encoding="utf-8",
    )
    return page


@pytest.mark.parametrize("open_palette", [False, True], ids=["page", "command palette open"])
def test_the_shipped_ui_blocks_pass_their_own_audit(tmp_path, open_palette):
    report = dstack_tooling.run_dom_audit(
        specimen(tmp_path, open_palette),
        out_png=tmp_path / "shot.png",
        responsive=True,
        check_a11y=True,
        check_craft=True,
    )
    assert report["ok"], json.dumps(report, indent=2)
    assert report["checked"]["contrast"] > 50
