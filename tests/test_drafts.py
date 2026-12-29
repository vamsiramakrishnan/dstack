"""Whole pieces to choose from: every step can go on where it stopped, and no version is ever lost."""

from __future__ import annotations

import json
import shutil
import threading
from pathlib import Path

import pytest
from PIL import Image

from dstack_commands import direction, drafts, originals

BRIEF = "A page for a lighthouse that takes two guests for one night. The bed is 31 steps below the lamp."
IDEAS = {
    "everybody_makes": ["A photo of the sea with a button on it"],
    "all": ["a", "b"],
    "ideas": [
        {"idea": "The beam crosses the pillow", "feels": "wide awake", "carries": "on the sheet", "breaks": "no sea"},
        {"idea": "31 worn steps, seen from the bed", "feels": "tired legs"},
        {"idea": "One too many"},
    ],
}
DIRECTIONS = [
    {
        "says": f"Say {number}",
        "look": f"Look {number}",
        "views": [{"shows": "The lamp", "does": "Hold it", "words": ["31 steps", f"Stay {number}"]}],
        "opened": "The price",
        "left_out": "The year",
        "missing": ["Which nights are free?"],
    }
    for number in range(1, 7)
]
EDIT = {
    "go_on_from": "v2",
    "stays": "The beam",
    "views": [{"view": "phone, second view", "now": "It is a form.", "instead": "The stairs"}],
    "goes": ["the badge"],
}
PAGE = """<!DOCTYPE html><html lang="en"><head><title>One night</title>
<script type="application/json" id="pictures">{"beam.png": {"prompt": "A beam on a pillow", "aspect": "16:9"}}</script>
</head><body><h1>One night</h1><img src="beam.png" alt=""></body></html>"""


@pytest.fixture
def maker(monkeypatch):
    """A maker that costs nothing. It keeps every note, and what it was shown."""
    asked: list[tuple[str, list[str]]] = []
    fails: set[str] = set()
    lock = threading.Lock()

    monkeypatch.setattr(originals, "MUSEUMS", ())

    def ask(note, pictures, model, spent, names=()):
        with lock:
            asked.append((note, list(names) or [picture.name for picture in pictures]))
            spent["calls"] += 1
        if '{"directions"' in note:
            return json.dumps({"directions": DIRECTIONS})
        if '{"go_on_from"' in note:
            return json.dumps(EDIT)
        if '{"looks"' in note:
            return json.dumps({"looks": ["Black letters as high as the window", "White on blue"]})
        if "Answer with this JSON" in note:
            return "Here it is: " + json.dumps(IDEAS)
        if "Do not judge its taste" in note:
            return json.dumps({"repairs": []})
        if any(word in note for word in fails):
            raise RuntimeError("Gemini answered 503: busy")
        return "```html\n" + PAGE + "\n```"

    def take(folder, html, spent):
        for name in drafts._ordered(html):
            if not (folder / name).exists():
                Image.new("RGB", (16, 9), "white").save(folder / name)
                spent["pictures"] += 1
        return []

    def render(plan, folder):
        for name in ("first.jpg", "laptop.jpg", "phone.jpg"):
            Image.new("RGB", (160, 100), "white").save(folder / name)
        return [folder / "laptop.jpg", folder / "phone.jpg"], ["phone scrolls sideways"]

    def draw(prompt, out, **options):
        ask.drawn.append((Path(out).stem, prompt, options))
        Image.new("RGB", (16, 9), "white").save(out)

    import dstack_media

    monkeypatch.setattr(dstack_media, "generate_nb3_image", draw)
    ask.drawn = []
    monkeypatch.setattr(drafts, "_ask_maker", ask)
    monkeypatch.setattr(drafts, "_take_pictures", take)
    monkeypatch.setattr(drafts, "_render", render)
    ask.asked, ask.fails = asked, fails
    return ask


def test_each_idea_becomes_a_piece_and_its_maker_builds_what_it_had_turned_down(tmp_path, maker):
    made = drafts.make_drafts(tmp_path / "d", "page", BRIEF, ideas=2, backend="gemini")

    assert made["ok"] and made["used"] == {"calls": 12, "input_tokens": 0, "output_tokens": 0, "pictures": 6}
    assert [len(draft["versions"]) for draft in made["drafts"]] == [3, 3]
    assert Path(made["all"]).is_file()
    build = next(
        note for note, _ in maker.asked if "The beam crosses the pillow" in note and "Your idea is chosen" in note
    )
    assert "Words: 31 steps / Stay 1" in build and "Look 1" in build
    assert made["drafts"][0]["ask_the_user"] == ["Which nights are free?"]
    assert "Look 2" not in build and "The year" not in build
    direct = next(note for note, _ in maker.asked if '{"directions"' in note)
    assert "- A photo of the sea with a button on it" in direct and "31 worn steps" in direct
    assert "31 worn steps" not in build  # a maker knows its own idea only
    assert "{size}" not in build and '{"name.webp": {"prompt"' in build
    dare, seen = next((note, seen) for note, seen in maker.asked if "Doubt is cheap" in note)
    assert seen == ["laptop.jpg", "phone.jpg"] and "<h1>One night</h1>" in dare
    look, seen = next((note, seen) for note, seen in maker.asked if "v2 has in it what you had turned down" in note)
    assert seen == ["meant-1", "meant-1-phone", "v1 laptop", "v1 phone", "v2 laptop", "v2 phone"]
    assert "Go on from v2" in look and "It is a form. Instead: The stairs" in look and "Goes: the badge" in look
    edit = next(note for note, _ in maker.asked if '{"go_on_from"' in note)
    assert "<h1>" not in edit and "decisions" not in edit  # an editor sees what people see, and no reasons
    assert "phone scrolls sideways" in look and "<h1>One night</h1>" in look


def test_the_views_are_drawn_before_they_are_built(tmp_path, maker):
    drafts.make_drafts(tmp_path / "d", "page", BRIEF, ideas=1, backend="gemini")
    (first, prompt, alone), (phone, _, again) = maker.drawn
    assert (first, phone) == ("meant-1", "meant-1-phone") and "31 steps" in prompt and "Look 1" in prompt
    assert alone["ref_images"] is None and again["aspect_ratio"] == "9:16"
    assert again["ref_images"][0][1] == tmp_path / "d/1/frames/meant-1.jpg"
    build, seen = next((note, seen) for note, seen in maker.asked if "Your idea is chosen" in note)
    assert sorted(seen) == ["meant-1-phone.jpg", "meant-1.jpg"] and "how the director has drawn the views" in build
    assert "how it was drawn before it was built" in next(note for note, _ in maker.asked if '{"go_on_from"' in note)

    view = {"shows": "The door", "words": ["Come {early}", "[the free nights]"]}
    prompt = direction.frame_prompt({"look": "Blue"}, "A door", view, "page", True, False)
    assert "“Come early”" in prompt and "free nights" not in prompt and "empty place" in prompt

    maker.drawn.clear()
    drafts.make_drafts(tmp_path / "s", "screen", "Which bed is free?", ideas=1, backend="gemini")
    assert not maker.drawn  # a tool is drawn from its facts, not from a picture


def test_a_draft_that_failed_is_made_by_the_next_call_and_nothing_else_is_paid_twice(tmp_path, maker):
    maker.fails.add("31 worn steps, seen")
    ask = {"ideas": 2, "backend": "gemini"}
    made = drafts.make_drafts(tmp_path / "d", "page", BRIEF, **ask)
    assert made["ok"] is False
    assert "busy" in made["drafts"][1]["failed"] and "Run the same command again" in made["next"]

    maker.fails.clear()
    maker.asked.clear()
    made = drafts.make_drafts(tmp_path / "d", "page", BRIEF, **ask)
    assert made["ok"] and len(maker.asked) == 5
    assert all("31 worn steps" in note for note, _ in maker.asked if "Do not judge its taste" not in note)
    assert "Look 2" in maker.asked[0][0]
    with pytest.raises(ValueError, match="another request"):
        drafts.make_drafts(tmp_path / "d", "page", "Something else", **ask)


def test_a_change_starts_from_the_version_that_the_user_means_and_keeps_all(tmp_path, maker):
    drafts.make_drafts(tmp_path / "d", "page", BRIEF, ideas=1, backend="gemini")
    before = {file: file.read_bytes() for file in (tmp_path / "d/1").rglob("*.html")}
    (tmp_path / "d/1/v1/index.html").write_text(PAGE.replace("One night", "The first one"))
    before[tmp_path / "d/1/v1/index.html"] = (tmp_path / "d/1/v1/index.html").read_bytes()

    made = drafts.change_draft(tmp_path / "d", "1/v1", "The bed is too small", backend="gemini")
    assert [Path(one).parent.name for one in made["drafts"][0]["versions"]] == ["v1", "v2", "v3", "v4"]
    note = maker.asked[-2][0]
    assert 'says: "The bed is too small"' in note and "The first one" in note
    assert (tmp_path / "d/1/v4/beam.png").is_file() and made["used"]["pictures"] == 0
    assert all(file.read_bytes() == content for file, content in before.items())

    with pytest.raises(ValueError, match=r"no draft 4\. There are: 1/v1, 1/v2, 1/v3, 1/v4"):
        drafts.change_draft(tmp_path / "d", "4", "Larger")


def test_without_a_key_the_agents_of_the_user_make_them(tmp_path, maker):
    folder = tmp_path / "d"
    ask = lambda: drafts.make_drafts(folder, "page", BRIEF, ideas=2)  # noqa: E731
    note = ask()
    assert BRIEF in Path(note["note"]).read_text()
    (folder / "ideas.json").write_text(json.dumps(IDEAS))
    assert "You are the director" in Path(ask()["note"]).read_text()
    (folder / "directions.json").write_text(json.dumps({"directions": DIRECTIONS}))

    first = ask()
    assert len(first["notes"]) == 2 and str(folder / "1/v1/index.html") in Path(first["notes"][0]).read_text()
    assert all("image tool that you have" in Path(one).read_text() for one in first["notes"])
    assert ask()["notes"] == first["notes"]  # nothing is there yet, so it asks for the same
    for number in (1, 2):
        (folder / f"{number}/v1/index.html").write_text(PAGE)

    second = ask()
    assert [Path(one).parent.name for one in second["notes"]] == ["v2", "v2"]
    assert "Doubt is cheap" in Path(second["notes"][0]).read_text()
    assert (folder / "1/v2/index.html").read_text() == PAGE
    assert ask()["notes"] == second["notes"]  # nobody has changed the copies yet
    for number in (1, 2):
        (folder / f"{number}/v2/index.html").write_text(PAGE.replace("One night", "Dared"))
    edits = ask()
    assert ask()["notes"] == edits["notes"] and "has made none" in edits["next"]
    for one in edits["notes"]:
        assert "You are the editor" in Path(one).read_text()
        Path(one).with_name(drafts.EDITED).write_text(json.dumps(EDIT))
    third = ask()
    assert [Path(one).parent.name for one in third["notes"]] == ["v3", "v3"]
    note = Path(third["notes"][0]).read_text()
    assert "phone scrolls sideways" in note and "There are two versions" in note and "Goes: the badge" in note
    for number in (1, 2):
        (folder / f"{number}/v3/index.html").write_text(PAGE.replace("One night", "Better"))
    done = ask()
    assert done["ok"] and [len(draft["versions"]) for draft in done["drafts"]] == [3, 3]
    assert maker.asked == []


def test_the_fonts_travel_with_each_draft_and_nothing_outside_their_folder(tmp_path, maker):
    kit = tmp_path / "kit"
    (kit / "fonts").mkdir(parents=True)
    (kit / "fonts/a.woff2").write_bytes(b"font")
    (tmp_path / "secret.txt").write_text("no")
    (kit / "fonts.css").write_text(
        '@font-face{font-family:"Able";src:url(fonts/a.woff2)}@font-face{font-family:Baker;src:url("../secret.txt")}'
    )
    drafts.make_drafts(tmp_path / "d", "page", BRIEF, ideas=1, fonts=kit / "fonts.css", backend="gemini")
    assert (tmp_path / "d/1/v2/fonts/a.woff2").is_file() and (tmp_path / "d/1/v2/fonts.css").is_file()
    assert not list((tmp_path / "d").rglob("secret.txt"))
    assert "offers these font families: Able, Baker" in maker.asked[-2][0]


def test_a_tool_gets_the_answer_as_its_idea_and_no_pictures(tmp_path, maker):
    drafts.make_drafts(tmp_path / "d", "screen", "Which bed is free?", ideas=1, backend="gemini")
    hunt, _, build, dare, _, look, _ = (note for note, _ in maker.asked)
    assert "12 forms that the answer can take" in hunt and "12 sights" not in hunt
    for note in (build, dare, look):
        assert "There are no picture files" in note and "excellent photographer" not in note


def test_at_most_one_draft_borrows_a_way_and_it_gets_the_code(tmp_path, maker, monkeypatch):
    way = "one-part-builds-all"
    borrowed = {**IDEAS, "ideas": [IDEAS["ideas"][0], *({**idea, "way": way} for idea in IDEAS["ideas"][1:])]}
    monkeypatch.setitem(globals(), "IDEAS", borrowed)
    made = drafts.make_drafts(tmp_path / "d", "page", BRIEF, ideas=3, way=way, backend="gemini")

    assert [draft.get("way") for draft in made["drafts"]] == [None, way, None]
    builds = [note for note, _ in maker.asked if "You will not see the result" in note]
    assert sum("function setParts" in note for note in builds) == 1
    assert "function setParts" in next(note for note in builds if "31 worn steps" in note)
    assert "Exactly one of the 3 ideas" in maker.asked[0][0]
    assert [drafts._borrowed({"way": name}) for name in ("woodcut", ["a list"], None, way)] == ["", "", "", way]
    with pytest.raises(ValueError, match="none is told as step-back"):
        drafts.make_drafts(tmp_path / "d", "page", BRIEF, ideas=3, way="step-back", backend="gemini")
    with pytest.raises(ValueError, match="no way called 'dots'"):
        drafts.make_drafts(tmp_path / "e", "page", BRIEF, way="dots")


def test_ways_are_offered_by_turns_and_never_asked_for(tmp_path, maker):
    drafts.make_drafts(tmp_path / "d", "page", BRIEF, ideas=2, backend="gemini")
    note = maker.asked[0][0]
    assert "At most one of the ideas" in note and "None is just as good" in note
    offered = [name for name in drafts.WAYS if f"- {name}: " in note]
    assert len(offered) == 6 and offered != [name for name in drafts.WAYS if name in drafts.some_ways("page", "Bread")]
    assert not any("It is told in this way" in one for one, _ in maker.asked)


def test_a_feeling_is_looked_for_before_a_picture_but_not_on_a_tool(tmp_path, maker):
    for medium in ("page", "screen"):
        maker.asked.clear()
        drafts.make_drafts(tmp_path / medium, medium, BRIEF, ideas=1, backend="gemini")
        ideas, look = maker.asked[0][0], maker.asked[-3][0]
        assert ("three moments in the life" in ideas) == ("are a mood, not a feeling" in ideas) == (medium == "page")
        assert ("Then say what you feel" in look) == (medium == "page")
        assert "{_FEELING}" not in ideas and "{feeling}" not in look
    assert "The moment that it stands in: 7 am" in drafts._idea_text({"idea": "A key", "moment": "7 am"})


def test_what_was_decided_without_the_user_is_listed_and_not_shipped(tmp_path, maker, monkeypatch):
    noted = [{"open": "The first word?", "chose": "Night", "instead": ["Light", "Sea"], "why": "It is\nshorter"}]
    block = f'<script type="application/json" id="decisions">{json.dumps(noted)}</script>\n</head>'
    monkeypatch.setitem(globals(), "PAGE", PAGE.replace("</head>", block))
    made = drafts.make_drafts(tmp_path / "d", "page", BRIEF, ideas=1, backend="gemini")

    listed = Path(made["decisions"]).read_text()
    assert "## Draft 1, v1" in listed and "## Draft 1, v2" in listed
    assert "- **The first word?** Night\n  - Instead: Light; Sea\n  - Why: It is shorter" in listed
    assert "- A photo of the sea with a button on it" in listed and "- b" in listed
    page = (tmp_path / "d/1/v2/index.html").read_text()
    assert "decisions" not in page and 'id="pictures"' in page and "<h1>One night</h1>" in page
    # Notes that cannot be read cost nobody a draft.
    assert drafts._take_decisions(page.replace("</head>", '<script id="decisions">[oh</script></head>')) == (page, [])


def test_what_a_maker_turned_down_is_built_before_anybody_judges_it(tmp_path, maker, monkeypatch):
    noted = [{"open": "What the lamp does?", "chose": "Nothing", "instead": ["It sweeps the room"], "why": "Calm"}]
    block = f'<script type="application/json" id="decisions">{json.dumps(noted)}</script></head>'
    monkeypatch.setitem(globals(), "PAGE", PAGE.replace("</head>", block))
    drafts.make_drafts(tmp_path / "d", "page", BRIEF, ideas=1, backend="gemini")
    dare, look = maker.asked[3][0], maker.asked[5][0]
    assert "- What the lamp does? You turned down: It sweeps the room" in dare
    assert "Not being sure is no reason to go back" in look and "Your file of v1 was:" in look
    for note, _ in maker.asked:  # these words gave makers a reason to take out whatever was new
        assert not any(word in note for word in ("contrived", "gadget", "Take away", "looks false", "stays quiet"))


def test_the_finished_version_is_seen_and_repaired_but_not_redesigned(tmp_path, maker, monkeypatch):
    repairs = [
        {"wrong": "The name cannot be read", "old": "<h1>One night</h1>", "new": "<h1>One whole night</h1>"},
        {"wrong": "stands there twice", "old": "One night", "new": "x"},
        {"wrong": "is not in the file", "old": "Two nights", "new": "x"},
    ]
    ask, answers = drafts._ask_maker, [json.dumps({"repairs": repairs}), "All is well."]
    monkeypatch.setattr(
        drafts,
        "_ask_maker",
        lambda note, *rest: answers.pop(0) if "Do not judge its taste" in note else ask(note, *rest),
    )
    made = drafts.make_drafts(tmp_path / "d", "page", BRIEF, ideas=1, backend="gemini")
    assert made["drafts"][0]["repaired"] == {"v3": ["The name cannot be read"]}
    page = tmp_path / "d/1/v3/index.html"
    assert "One whole night" in page.read_text() and "<title>One night" in page.read_text() and not answers
    drafts.make_drafts(tmp_path / "d", "page", BRIEF, ideas=1, backend="gemini")  # it does not ask again

    answers[:] = [json.dumps({"repairs": repairs[:1]}), "All is well."]  # a change is looked at like everything else
    drafts.change_draft(tmp_path / "d", "1", "Make it bigger", backend="gemini")
    assert not answers and "One whole night" in (tmp_path / "d/1/v4/index.html").read_text()
    shutil.rmtree(tmp_path / "d/1/v4")

    (page.parent / drafts.PROOF).unlink()
    before, answers[:] = page.read_text(), [json.dumps({"repairs": [{"wrong": "?", "old": "<h1>", "new": "<h2>"}]})]
    monkeypatch.setattr(drafts, "_render", lambda plan, folder: ([folder / "laptop.jpg"], ["a", "b"]))
    drafts.make_drafts(tmp_path / "d", "page", BRIEF, ideas=1, backend="gemini")
    assert page.read_text() == before  # a repair that breaks more than it mends is taken back


def test_a_tool_is_made_for_the_screen_that_it_is_used_on(tmp_path, maker, monkeypatch):
    wall = {"width": 1600, "height": 900, "touch": True, "seen": "from two metres, with gloves"}
    monkeypatch.setitem(globals(), "IDEAS", {**IDEAS, "device": wall})
    drafts.make_drafts(tmp_path / "d", "screen", "Which bed is free?", ideas=1, backend="gemini")
    assert '"device"' in maker.asked[0][0]
    assert all("1600 x 900 CSS pixels, touched" in note and "with gloves" in note for note, _ in maker.asked[1:])
    assert drafts._read_device({"device": {"width": 9, "height": 9}}) == drafts._read_device({}) == drafts.PHONE


def test_code_that_an_idea_borrows_reaches_its_maker_only(tmp_path, maker, monkeypatch):
    borrowed = [{**IDEAS["ideas"][0], "borrow": ["fluid-ui-motion.js", "../../x.js"]}, IDEAS["ideas"][1]]
    monkeypatch.setitem(globals(), "IDEAS", {**IDEAS, "ideas": borrowed})
    drafts.make_drafts(tmp_path / "d", "page", BRIEF, ideas=2, backend="gemini")
    builds = [note for note, _ in maker.asked if "You will not see the result" in note]
    assert sorted("This code can be a start" in note for note in builds) == [False, True]
    assert all((drafts.BLOCKS / name).is_file() and name in maker.asked[0][0] for name in drafts.BORROW)
    assert "alive" in maker.asked[0][0] and '"lives"' in maker.asked[0][0]


def test_cut_outs_films_and_pictures_that_code_can_read(tmp_path, monkeypatch):
    import dstack_media

    made = []

    def picture(prompt, out, **options):
        made.append((Path(out).name, options))
        Image.new("RGBA", (40, 30), (255, 0, 0, 0)).save(out)

    def film(prompt, out, **options):
        made.append((Path(out).name, options))
        Path(out).write_bytes(b"film")

    monkeypatch.setattr(dstack_media, "generate_nb3_image", picture)
    monkeypatch.setattr(dstack_media, "generate_omni_video", film)
    orders = {
        "drop.mp4": {"prompt": "It falls", "from": "wall.png", "aspect": "9:16", "loop": True},
        "wall.png": {"prompt": "A wall", "aspect": "9:16"},
        "ring.webp": {"prompt": "A ring", "cut": True, "pixels": True},
        **{f"{number}.mp4": {"prompt": "More"} for number in range(3)},
    }
    html = f'<script type="application/json" id="pictures">{json.dumps(orders)}</script>'
    spent = {"pictures": 0}
    assert drafts._take_pictures(tmp_path, html, spent) == []
    assert spent == {"pictures": 2, "clips": 2}
    options = dict(made)
    assert (
        options["ring.webp"]["background"] == "transparent"
        and options["ring.webp"]["fmt"] == "WEBP"
        and options["wall.png"]["background"] is None
    )
    assert options["drop.mp4"]["first_frame"] == options["drop.mp4"]["last_frame"] == tmp_path / "wall.png"
    assert options["drop.mp4"]["aspect_ratio"] == "9:16" and options["0.mp4"]["first_frame"] is None
    drafts._readable(tmp_path, html)
    assert (tmp_path / "pixels.js").read_text().startswith('window.PICTURES = {"ring.webp": "data:image/webp;base64,')


def test_a_page_reads_its_data_from_a_file_that_can_be_replaced(tmp_path, maker):
    table = tmp_path / "guests.json"
    table.write_text('[{"guest": "Åsa", "night": 3}]', encoding="utf-8")
    drafts.make_drafts(tmp_path / "d", "page", BRIEF, data=table, ideas=1, backend="gemini")
    for version in ("v1", "v2", "v3"):
        assert (
            (tmp_path / f"d/1/{version}/data.js")
            .read_text(encoding="utf-8")
            .startswith('window.DATA = [{"guest": "Åsa"')
        )
    assert any('<script src="data.js"></script>' in note and "Åsa" in note for note, _ in maker.asked)
    by_hand = tmp_path / "hand"
    by_hand.mkdir()
    (by_hand / "ideas.json").write_text(json.dumps(IDEAS))
    (by_hand / "directions.json").write_text(json.dumps({"directions": DIRECTIONS}))
    drafts.make_drafts(by_hand, "page", BRIEF, data=table, ideas=1)
    assert (by_hand / "1/v1/data.js").is_file()
    table.write_text("[1,")
    with pytest.raises(ValueError, match="not valid JSON"):
        drafts.make_drafts(tmp_path / "e", "page", BRIEF, data=table, backend="gemini")
    drafts.make_drafts(tmp_path / "f", "picture", BRIEF, data=table, ideas=1, backend="gemini")
    assert not list((tmp_path / "f").rglob("data.js"))


def test_the_maker_sees_what_moves(tmp_path):
    pytest.importorskip("playwright.sync_api")
    (tmp_path / "index.html").write_text(
        """<!DOCTYPE html><style>body{margin:0;height:3000px}i{position:fixed;width:200px;height:200px;background:red;
        animation:go 2s 1s forwards}@keyframes go{to{translate:800px}}</style><i></i>
        <button style="position:fixed;top:400px;left:0;width:200px;height:90px" onclick="document.body.style.background='blue'">Go"""
    )
    plan = {"medium": "page", "size": None}
    views, broken = drafts._render(plan, tmp_path)
    assert views[-1].name == "alive.jpg" and not broken
    strip = Image.open(views[-1]).convert("RGB")
    red = [strip.getpixel((432 * number + 40, 60)) for number in (0, 4)]
    assert red[0][0] > 200 > 100 > red[0][1] and min(red[1]) > 200  # it has left the corner
    assert (
        strip.getpixel((400, strip.height - 60))[2] > 200 > strip.getpixel((400, strip.height - 60))[0]
    )  # after the tap


def test_one_part_builds_a_drawing_a_word_and_an_amount(tmp_path):
    playwright = pytest.importorskip("playwright.sync_api")
    from dstack_tooling import launch_chromium

    code = (drafts.BLOCKS / "one-part-builds-all.js").read_text().replace("export ", "")
    (tmp_path / "index.html").write_text(f"<!DOCTYPE html><canvas></canvas><script>{code}</script>")
    with playwright.sync_playwright() as driver:
        browser = launch_chromium(driver)
        page = browser.new_page()
        page.goto((tmp_path / "index.html").as_uri())
        seen = page.evaluate(
            """() => {
          const half = readDrawing((c, w, h) => { c.fillStyle = '#000'; c.fillRect(0, 0, w / 2, h); }, 10, 4);
          const word = readWord('Hi', '700 80px serif', 12), many = countOut(39, 10);
          const c = sharp(document.querySelector('canvas'), 100, 40); let set = 0;
          setParts(c, many, { part: () => set++ }); setParts(c, many, { part: () => set++, shown: 0.5, first: p => p.col });
          setParts(c, half, { part: PARTS.square, size: () => 1 });
          const at = (x, y) => c.getImageData(x, y, 1, 1).data[3];
          return { half: half.length, right: Math.max(...half.map(p => p.col)), dark: half[0].dark, rows: word.rows,
                   high: Math.max(...word.map(p => p.row)) + 1, word: word.length, wide: word.cols, set, many: many.rows,
                   ink: at(25, 20), bare: at(75, 20) };
        }"""
        )
        browser.close()
    assert (seen["half"], seen["right"], seen["dark"]) == (20, 4, 1)
    assert seen["rows"] == seen["high"] == 12 and 20 < seen["word"] < seen["wide"] * 12
    assert (seen["set"], seen["many"]) == (39 + 20, 4)
    assert seen["ink"] == 255 and seen["bare"] == 0


def test_a_picture_is_only_saved_beside_the_piece():
    def order(name: str) -> str:
        return f'<script type="application/json" id="pictures">{{"{name}": {{"prompt": "x"}}}}</script>'

    assert list(drafts._ordered(order("leaf-1.png"))) == ["leaf-1.png"]
    for name in ("../leaf.png", "/etc/leaf.png", "a/leaf.png", ".leaf.png", "index.html"):
        assert drafts._ordered(order(name)) == {}
    assert drafts._ordered('<script id="pictures">not json</script>') == {}


def test_the_same_thing_in_two_pictures_is_made_from_the_first(tmp_path, monkeypatch):
    import dstack_media

    made: list[tuple[str, list]] = []

    def generate(prompt, path, *, ref_images=None, **_):
        if prompt == "fails":
            raise RuntimeError("busy")
        assert all(Path(one).is_file() for _, one in ref_images or ())
        made.append((Path(path).name, [(role, Path(one).name) for role, one in ref_images or ()]))
        Path(path).write_bytes(b"picture")

    def html(orders: dict) -> str:
        return f'<script type="application/json" id="pictures">{json.dumps(orders)}</script>'

    monkeypatch.setattr(dstack_media, "generate_nb3_image", generate)
    spent = {"pictures": 0}
    after = {"prompt": "the door is open now", "from": "shut.png"}
    assert drafts._take_pictures(tmp_path, html({"open.png": after, "shut.png": {"prompt": "a door"}}), spent) == []
    assert made == [("shut.png", []), ("open.png", [("base", "shut.png")])] and spent["pictures"] == 2

    lost = drafts._take_pictures(
        tmp_path, html({"b.png": {**after, "from": "a.png"}, "a.png": {"prompt": "fails"}}), spent
    )
    assert lost == ["a.png: busy", "b.png: there is no a.png to make it from"]
    assert drafts._ordered(html({"b.png": {**after, "from": "../a.png"}})) == {}


@pytest.mark.parametrize(
    ("medium", "options", "said"),
    [
        ("chart", {}, "needs --data"),
        ("page", {"size": "2400x3400"}, "--size is for picture and chart"),
        ("picture", {"size": "large"}, "width and a height"),
        ("page", {"ideas": 9}, "from 1 to 6"),
        ("page", {"fonts": "none.css"}, "not found"),
    ],
)
def test_a_wrong_request_says_what_is_wrong_before_it_costs_anything(tmp_path, maker, medium, options, said):
    with pytest.raises((ValueError, OSError), match=said):
        drafts.make_drafts(tmp_path / "d", medium, BRIEF, backend="gemini", **options)
    assert maker.asked == []


@pytest.mark.parametrize("changed", ["html", "asset", "view", "size"])
def test_a_cached_look_matches_the_current_piece(tmp_path, monkeypatch, changed):
    version = tmp_path / "v1"
    version.mkdir()
    (version / "index.html").write_text(PAGE)
    (version / "beam.png").write_bytes(b"original picture")
    plan = {"medium": "page", "size": None}
    rendered = []

    def render(plan, folder):
        rendered.append(((folder / "index.html").read_text(), (folder / "beam.png").read_bytes(), plan["size"]))
        Image.new("RGB", (8, 8), "white").save(folder / "first.jpg")
        return [folder / "first.jpg"], []

    monkeypatch.setattr(drafts, "_render", render)
    drafts._seen(plan, version)
    drafts._seen(plan, version)
    assert len(rendered) == 1  # identical sources still reuse the look
    if changed == "html":
        (version / "index.html").write_text(PAGE.replace("One night", "Two nights"))
    elif changed == "asset":
        (version / "beam.png").write_bytes(b"replacement picture")
    elif changed == "view":
        (version / "first.jpg").unlink()
    else:
        plan["size"] = (2400, 3400)
    views, _ = drafts._seen(plan, version)
    assert len(rendered) == 2
    assert all(view.is_file() for view in views)
    drafts._seen(plan, version)
    assert len(rendered) == 2


def test_a_cached_look_without_source_identity_is_taken_again(tmp_path, monkeypatch):
    (tmp_path / "index.html").write_text(PAGE)
    (tmp_path / "seen.json").write_text(json.dumps({"views": ["missing.jpg"], "broken": []}))
    rendered = []

    def render(plan, folder):
        rendered.append(folder)
        return [], ["current faults"]

    monkeypatch.setattr(drafts, "_render", render)
    assert drafts._seen({"medium": "page", "size": None}, tmp_path) == ([], ["current faults"])
    assert rendered == [tmp_path]


def test_incomplete_and_failed_renders_cannot_supply_old_views(tmp_path, monkeypatch):
    plan = {"medium": "picture", "size": (1200, 1700)}
    html = tmp_path / "index.html"
    html.write_text("first")
    calls = []

    def render(plan, folder):
        calls.append(html.read_text())
        (folder / "first.jpg").write_text(html.read_text())
        if html.read_text() == "failure":
            raise OSError("interrupted")
        (folder / "picture.png").write_text(html.read_text())
        return [folder / "first.jpg"], []

    monkeypatch.setattr(drafts, "_render", render)
    (tmp_path / "seen.json").write_text("{")
    drafts._seen(plan, tmp_path)
    (tmp_path / "picture.png").unlink()
    drafts._seen(plan, tmp_path)
    assert (tmp_path / "picture.png").is_file()
    html.write_text("failure")
    with pytest.raises(OSError, match="interrupted"):
        drafts._seen(plan, tmp_path)
    html.write_text("first")
    drafts._seen(plan, tmp_path)
    assert calls == ["first", "first", "failure", "first"]
    assert (tmp_path / "first.jpg").read_text() == "first"


@pytest.mark.browser
def test_a_picture_is_photographed_at_its_size_and_a_page_from_top_to_bottom(tmp_path):
    folder = tmp_path / "v1"
    folder.mkdir()
    head = '<meta name="viewport" content="width=device-width">'
    page = (
        "<!DOCTYPE html><html>"
        + head
        + '<body style="margin:0"><div style="width:{}px;height:{}px;background:#c33"></div></body></html>'
    )
    (folder / "index.html").write_text(page.format(1200, 1700))
    views, broken = drafts._render({"medium": "picture", "size": (2400, 3400)}, folder)
    assert Image.open(folder / "picture.png").size == (2400, 3400) and not broken
    assert [view.name for view in views] == ["first.jpg"]

    (folder / "index.html").write_text(page.format(600, 2000))
    views, broken = drafts._render({"medium": "page", "size": None}, folder)
    assert [view.name for view in views] == ["laptop.jpg", "phone.jpg", "alive.jpg"]
    assert broken == ["phone scrolls sideways"]

    slide = '<section style="width:1920px;height:1080px"></section>'
    (folder / "index.html").write_text(f'<!DOCTYPE html><html><body style="margin:0">{slide * 3}</body></html>')
    views, broken = drafts._render({"medium": "slides", "size": None}, folder)
    assert len(broken) == 1 and "cut off" in broken[0]  # they fit a big screen only
    assert Image.open(views[0]).size == (960 * 2 + 12, 540 * 2 + 12)

    after = "<script>document.body.style.background = {'#2': 'red', '#3': 'blue'}[location.hash] || 'white'</script>"
    meta = '<meta name="viewport" content="width=device-width">'
    (folder / "index.html").write_text(f"<!DOCTYPE html><html><head>{meta}</head><body>{after}</body></html>")
    views, broken = drafts._render({"medium": "screen", "size": None}, folder)
    assert not broken and [view.name for view in views] == ["screen.jpg", "states.jpg", "alive.jpg"]
    assert Image.open(views[1]).size == (780 * 2 + 12, 1688)  # two states differ from the first
    device = {"width": 1600, "height": 900, "touch": True, "seen": "on a wall"}
    views, _ = drafts._render({"medium": "screen", "size": None, "device": device}, folder)
    assert Image.open(folder / "first.jpg").size == (1600, 900) and len(views) == 3


LOOKS = {
    "looks": [
        {"name": f"Look {number}", "world": f"World {number}", "way": "print" if number < 5 else f"way {number}",
         "idea": f"A lamp in world {number}", "words": ["One night"]}
        for number in range(1, 9)
    ]
}  # fmt: skip


def test_many_styles_are_sketched_and_the_chosen_ones_are_built(tmp_path, maker, monkeypatch):
    import dstack_media

    from dstack_commands import sketches

    drawn, broken = [], {"A lamp in world 6"}

    def generate(prompt, out, **options):
        if any(word in prompt for word in broken):
            raise RuntimeError("busy")
        drawn.append(prompt)
        Image.new("RGB", (160, 90), "white").save(out)

    notes = []
    monkeypatch.setattr(sketches, "_ask_maker", lambda note, *rest: notes.append(note) or json.dumps(LOOKS))
    monkeypatch.setattr(dstack_media, "generate_nb3_image", generate)
    folder = tmp_path / "d"
    ask = lambda looks: sketches.make_sketches(folder, "page", BRIEF, looks=looks, backend="gemini")  # noqa: E731

    first = ask(5)
    assert [look["name"] for look in first["looks"]] == ["Look 1", "Look 5", "Look 6", "Look 7", "Look 8"]  # one print
    assert not first["ok"] and list(first["failed"]) == [3] and len(drawn) == 4
    assert all("One night" in prompt for prompt in drawn)
    broken.clear()
    assert ask(5)["ok"] and len(drawn) == 5 and len(notes) == 1  # only the lost one is paid for
    more = ask(6)
    assert len(more["looks"]) == 6 and "World 7" in notes[1] and "that you do not like" in more["next"]

    built = drafts.make_drafts(folder, "page", BRIEF, looks=[3, 1], backend="gemini")
    assert [draft["idea"] for draft in built["drafts"]] == ["A lamp in world 6", "A lamp in world 1"]
    assert sum(shown == ["sketch.jpg"] and "seen and chosen" in note for note, shown in maker.asked) == 2
    asked = len(maker.asked)
    again = drafts.make_drafts(folder, "page", BRIEF, looks=[1, 4], backend="gemini")
    assert len(again["drafts"]) == 3 and len(maker.asked) == asked + 6  # one more draft, nothing made twice

    with pytest.raises(ValueError, match="no look 9"):
        drafts.make_drafts(folder, "page", BRIEF, looks=[9])
    with pytest.raises(ValueError, match="another request"):
        drafts.make_drafts(folder, "page", "Something else", looks=[1])


def test_an_agent_draws_the_sketches_with_its_own_tools(tmp_path):
    from dstack_commands import sketches

    ask = lambda: sketches.make_sketches(tmp_path, "picture", BRIEF, looks=2)  # noqa: E731
    assert BRIEF in Path(ask()["note"]).read_text()
    (tmp_path / "sketches/looks-1.json").write_text(json.dumps(LOOKS))
    prompts = ask()["prompts"]
    assert "One night" in Path(prompts[0]).read_text()
    for number in (1, 2):
        Image.new("RGB", (20, 30), "white").save(tmp_path / f"sketches/{number}.jpg")
    done = ask()
    assert done["ok"] and Path(done["all"]).is_file()
    with pytest.raises(ValueError, match="not sketched"):
        sketches.make_sketches(tmp_path, "chart", BRIEF)


@pytest.mark.browser
def test_words_that_are_cut_off_are_reported_although_nothing_scrolls(tmp_path):
    row = "white-space: nowrap; font: 40px sans-serif"
    (tmp_path / "index.html").write_text(
        f"""<!DOCTYPE html><meta name="viewport" content="width=device-width"><body><main style="overflow-x: clip">
        <p style="{row}">Claude Code and Codex and Antigravity and Hermes and OpenCode and others and more of them still</p>
        <div style="overflow-x: auto"><p style="{row}">A wide table that a reader can move, {"far " * 40}</p></div>
        <p aria-hidden="true" style="{row}">Only decoration, {"far " * 40}</p><p>Short</p></main></body>"""
    )
    broken = drafts._render({"medium": "page", "size": None}, tmp_path)[1]
    assert len(broken) == 2 and all("cut off at the right: Claude Code" in fault for fault in broken), broken


def test_the_command_line_takes_a_way_for_new_drafts(tmp_path, capsys):
    from dstack_commands.cli import main

    ask = ["drafts", "make", str(tmp_path / "d"), "--medium", "page", "--brief", BRIEF, "--ideas", "2"]
    assert not main([*ask, "--way", "one-part-builds-all"])
    said = json.loads(capsys.readouterr().out)
    assert "Exactly one of the 2 ideas" in Path(said["note"]).read_text()


def test_a_question_that_is_stuck_in_a_queue_is_asked_again(monkeypatch):
    import http.server
    import threading

    asked: list[int] = []

    class Busy(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            asked.append(1)
            if len(asked) < 3:
                threading.Event().wait(1)  # it never begins
                return
            self.send_response(200)
            self.end_headers()
            self.wfile.flush()
            threading.Event().wait(0.6)  # it has begun, and thinks for longer than it may take to begin
            part = {"content": {"parts": [{"text": "yes"}]}, "finishReason": "STOP"}
            self.wfile.write(b"data: " + json.dumps({"candidates": [part]}).encode() + b"\n\n")

        def log_message(self, *_):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Busy)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    monkeypatch.setenv("no_proxy", "*")
    monkeypatch.setattr(drafts, "_API", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setattr(drafts, "_START", 0.3)
    spent = {"calls": 0, "input_tokens": 0, "output_tokens": 0}
    assert drafts._ask_maker("Are you there?", [], "m", spent) == "yes"
    server.shutdown()
    assert len(asked) == 3 and spent["calls"] == 3


def test_acts_are_built_small_shown_to_a_stranger_and_grown_into_a_piece(tmp_path, maker):
    from dstack_commands import play

    ask = {"backend": "gemini", "data": None}
    made = play.make_plays(tmp_path / "d", "page", BRIEF, plays=2, **ask)
    assert made["ok"] and [len(one["versions"]) for one in made["plays"]] == [2, 2]
    acts = maker.asked[0][0]
    assert "a finger, a thumb" in acts and "something that you could stand in front of" not in acts
    dressed = next(note for note, _ in maker.asked if '{"looks"' in note)
    assert "The beam crosses the pillow" in dressed and "31 worn steps" in dressed
    built = [note for note, _ in maker.asked if "The act is chosen" in note]
    assert sum("Black letters as high as the window" in note for note in built) == 1
    assert sum("Nobody has told you anything" in note for note, _ in maker.asked) == 2
    again = next(note for note, _ in maker.asked if "A stranger saw the first view" in note)
    assert "phone scrolls sideways" in again and '"do": "drag"' in again

    maker.asked.clear()
    assert play.make_plays(tmp_path / "d", "page", BRIEF, plays=2, **ask)["ok"] and not maker.asked

    whole = drafts.make_drafts(tmp_path / "d", "page", BRIEF, plays=[2], backend="gemini")
    assert whole["ok"] and len(whole["drafts"]) == 1
    assert 'Leave "look" empty' in maker.asked[0][0]  # the look was chosen with the play
    note = maker.asked[1][0]
    assert "as the person who asks has tried and chosen it" in note and "<h1>One night</h1>" in note
    with pytest.raises(ValueError, match="no play 7"):
        drafts.make_drafts(tmp_path / "d", "page", BRIEF, plays=[7])
    with pytest.raises(ValueError, match="only play with"):
        play.make_plays(tmp_path / "e", "picture", BRIEF)


def test_agents_build_the_plays_step_by_step(tmp_path, maker):
    from dstack_commands import play

    def go():
        return play.make_plays(tmp_path / "d", "page", BRIEF, plays=1)

    assert "15, truly different" in Path(go()["note"]).read_text()
    (tmp_path / "d/play/ideas.json").write_text(json.dumps(IDEAS))
    assert "nobody may think that two of them belong together" in Path(go()["note"]).read_text()
    (tmp_path / "d/play/looks.json").write_text('{"looks": ["White on blue"]}')
    for _ in range(2):
        (note,) = go()["notes"]
        assert go()["notes"] == [note]  # it waits until somebody has worked on it
        page = Path(note).with_name("index.html")
        page.write_text(PAGE + f"<!-- {note} -->")
    assert go()["plays"][0]["versions"][-1].endswith("v2/index.html")


def test_the_camera_does_what_people_do_and_counts_what_stands_there(tmp_path):
    page = """<!DOCTYPE html><html lang="en"><head><title>x</title><style>body{margin:0;font:16px serif}
#a{position:absolute;left:100px;top:100px;width:200px;height:200px;background:red;touch-action:none}small{font-size:10px}
.box{border:1px solid}</style>
<script type="application/json" id="try">[{"do": "drag", "at": "#a", "to": [0.8, 0.8]}, {"do": "tap", "at": "#gone"}, {"do": "key", "key": "b"}]</script>
</head><body><div id="a"></div><p class="box">Two words</p><small>three tiny words</small><script>
let held = false; a.onpointerdown = () => held = true; onpointerup = () => held = false;
onpointermove = e => { if (held) { a.style.left = e.clientX - 100 + 'px'; a.style.top = e.clientY - 100 + 'px' } };
onkeydown = e => { if (e.key === 'b') a.style.background = 'blue' }</script></body></html>"""
    drafts._write(tmp_path / "d/1/v1", page, None, {})
    version = tmp_path / "d/1/v1"
    assert 'id="try"' not in (version / "index.html").read_text()
    plan = {"medium": "page", "size": None}
    drafts._render(plan, version)
    film = Image.open(version / "alive.jpg").convert("RGB")
    assert any(b > 150 and r < 90 for r, _, b in film.crop((0, film.height - 540, *film.size)).get_flattened_data())
    counted = json.loads((version / drafts.COUNTED).read_text())["laptop"][0]
    assert counted == {
        "least": 10,
        "most": 16,
        "high": 900,
        "words": 5,
        "small": 3,
        "sizes": 2,
        "families": 1,
        "boxes": 1,
        "controls": 0,
    }
    assert "view 1: 5 words (3 smaller" in drafts._count_note({"": version})


def test_a_piece_that_cannot_be_photographed_does_not_stop_the_others(tmp_path, maker, monkeypatch):
    from playwright.sync_api import TimeoutError as TooSlow

    look = drafts._render

    def render(plan, folder):
        if folder.parts[-2] == "2":
            raise TooSlow("Page.screenshot: Timeout 90000ms exceeded.")
        return look(plan, folder)

    monkeypatch.setattr(drafts, "_render", render)
    made = drafts.make_drafts(tmp_path / "d", "page", BRIEF, ideas=2, backend="gemini")
    assert made["ok"] is False and "could not photograph" in made["drafts"][1]["failed"]
    assert len(made["drafts"][0]["versions"]) == 3


def test_a_new_wording_in_dstack_does_not_orphan_drafts_that_are_half_done(tmp_path, maker, monkeypatch):
    (tmp_path / "x.json").write_text('{"nights": 1}')
    ask = {"ideas": 1, "backend": "gemini", "data": tmp_path / "x.json"}
    drafts.make_drafts(tmp_path / "d", "page", BRIEF, **ask)
    monkeypatch.setattr(drafts, "_LIVE_DATA", drafts._LIVE_DATA + " One more sentence.")
    assert drafts.make_drafts(tmp_path / "d", "page", BRIEF, **ask)["used"]["calls"] == 0
    (tmp_path / "x.json").write_text('{"nights": 2}')
    with pytest.raises(ValueError, match="another request"):
        drafts.make_drafts(tmp_path / "d", "page", BRIEF, **ask)


def test_a_page_that_freezes_is_reported_to_its_maker(tmp_path, monkeypatch):
    from playwright.sync_api import Page
    from playwright.sync_api import TimeoutError as TooSlow

    take, asked = Page.screenshot, []

    def slow(self, **options):
        asked.append(options["timeout"])
        if len(asked) == 2:
            raise TooSlow("Timeout exceeded")
        return take(self, **options)

    monkeypatch.setattr(Page, "screenshot", slow)
    (tmp_path / "index.html").write_text(PAGE.replace('src="beam.png"', ""))
    views, broken = drafts._render({"medium": "page", "size": None}, tmp_path)
    assert broken == [drafts._TOO_HEAVY] and (tmp_path / "phone.jpg") in views
    assert asked[2] < asked[1]

    asked.clear()
    monkeypatch.setattr(drafts, "_LONG_ENOUGH", 0)
    views, broken = drafts._render({"medium": "page", "size": None}, tmp_path)
    assert broken == [drafts._TOO_HEAVY] and [view.name for view in views] == ["laptop.jpg", "phone.jpg"]


def test_an_answer_that_ran_out_of_room_is_asked_for_with_less_thinking(monkeypatch):
    import http.server

    levels: list[str] = []
    ends = ["MAX_TOKENS", "STOP", "MAX_TOKENS", "MAX_TOKENS"]

    class Thinker(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            levels.append(body["generationConfig"]["thinkingConfig"]["thinkingLevel"])
            self.send_response(200)
            self.end_headers()
            part = {"content": {"parts": [{"text": "yes"}]}, "finishReason": ends[len(levels) - 1]}
            self.wfile.write(b"data: " + json.dumps({"candidates": [part]}).encode() + b"\n\n")

        def log_message(self, *_):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Thinker)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    monkeypatch.setenv("no_proxy", "*")
    monkeypatch.setattr(drafts, "_API", f"http://127.0.0.1:{server.server_port}")
    spent = {"calls": 0, "input_tokens": 0, "output_tokens": 0}
    assert drafts._ask_maker("What is wrong?", [], "m", spent) == "yes"
    with pytest.raises(RuntimeError, match="MAX_TOKENS"):
        drafts._ask_maker("What is wrong?", [], "m", spent)
    server.shutdown()
    assert levels == ["high", "medium", "high", "medium"]  # and not five times the same, for five dollars
