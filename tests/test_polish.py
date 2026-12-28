"""The last layer: what the browser measures, who decides, and what may be changed."""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest
from PIL import Image

from dstack_commands import direction, drafts, originals, polish

PAGE = """<!DOCTYPE html><html lang="en"><head><title>One night</title><style>
body{margin:0;background:#fff;color:#111;font-family:Arial}h1,p{margin:0;position:absolute}
h1{left:40px;top:40px;font-size:60px;line-height:1.04;width:700px}.a{left:46px;top:300px;font-size:16px}
.b{left:40px;top:400px;font-size:17px;color:#bbb}.c{left:400px;top:404px;font-size:17px}.d{left:420px;top:400px;font-size:17px}
.sr{clip-path:inset(50%);font-size:9px}button{transition:color .2s ease}
</style></head><body><h1>One whole night above the sea, alone</h1><p class="a">The bed is 31 steps down</p>
<p class="b">Two guests</p><i style="position:absolute;left:380px;top:412px;width:200px;height:2px;background:#111"></i><p class="c">One lamp</p><p class="d">One bell</p><p class="sr">For a reader</p>
<button style="position:absolute;left:40px;top:600px">Stay</button></body></html>"""
SPEC = {
    "bar": "The first",
    "system": {"sizes": {"laptop": [{"px": 60, "for": "one"}, {"px": 20, "for": "all else"}]}, "pace": "0.3s ease"},
    "views": [{"view": "laptop-01", "do": ["“Two guests” as dark as the rest"]}],
    "goes": ["One bell"],
}


SCHOOL = {
    "name": "Paris posters",
    "originals": [
        {
            "who": "Henri de Toulouse-Lautrec",
            "work": "Divan Japonais",
            "year": "1893",
            "decided": "Black that runs off",
        },
        {"who": "Lucian Bernhard", "work": "Priester", "year": "1905", "decided": "Two matches, one word"},
    ],
}
HELD = [
    {
        "by": "Henri de Toulouse-Lautrec (French)",
        "title": "The Laundress",
        "year": "1888",
        "picture": "l",
        "page": "p",
        "museum": "A",
    },
    {
        "by": "Henri de Toulouse-Lautrec",
        "title": "Divan Japonais",
        "year": "1893",
        "picture": "d",
        "page": "p",
        "museum": "A",
    },
    {
        "by": "Copy after Henri de Toulouse-Lautrec",
        "title": "Divan Japonais",
        "year": "1950",
        "picture": "x",
        "page": "p",
        "museum": "A",
    },
    {"by": "Bernhard Rode", "title": "Priester", "year": "1776", "picture": "r", "page": "p", "museum": "A"},
]


@pytest.fixture
def museum(monkeypatch):
    """One museum that has everything, and one that is closed."""

    def closed(who, work):
        raise OSError("closed")

    picture = io.BytesIO()
    Image.new("RGB", (3000, 2000), "black").save(picture, "JPEG")
    monkeypatch.setattr(originals, "MUSEUMS", (lambda who, work: iter(HELD), closed))
    monkeypatch.setattr(originals, "_get", lambda url: picture.getvalue())


def test_the_named_work_is_found_and_not_one_by_a_namesake(museum):
    assert [one["title"] for one in originals.look_up("Henri de Toulouse-Lautrec", "Divan Japonais")] == [
        "Divan Japonais",
        "The Laundress",
    ]
    others = ("Louis Bois", "W. E. B. Du Bois", "A. One; B. Two; C. Three; D. Four; W. E. B. Du Bois")
    originals.MUSEUMS = (
        lambda who, work: iter([{**HELD[0], "by": name} for name in others]),
    )  # the fixture puts it back
    assert [one["by"] for one in originals.look_up("W. E. B. Du Bois", "Income")] == ["W. E. B. Du Bois"]


def test_somebody_who_sees_the_works_chooses_one_hand(tmp_path, museum):
    asked = []

    def ask(note, pictures=()):
        asked.append((note, [one.name for one in pictures]))
        said = {"hand": "found-1", "decided": "Three inks, and black runs off", "look": "A red ground"}
        return "Here: " + json.dumps(said)

    works = tmp_path / "originals"
    found = originals.bring(SCHOOL, works, "The piece: a beam", ask, "Cream paper")
    assert [one.name for one in found] == ["original-1.jpg"] and max(Image.open(found[0]).size) == originals.LARGEST
    note, seen = asked[0]
    assert seen == ["found-1.jpg", "found-2.jpg"] and "Cream paper" in note and "“The Laundress”" in note
    said = originals.text(works)
    assert "Henri de Toulouse-Lautrec, “Divan Japonais”" in said and "Three inks, and black runs off." in said
    assert "Bernhard" not in said and originals.look(works) == "A red ground"  # of several one gets the average
    assert "is by Henri de Toulouse-Lautrec." in originals.led(works) and originals.hand(works) == [
        ("the work", found[0])
    ]
    assert originals.bring(SCHOOL, works, "", ask) == found and len(asked) == 1
    assert json.loads((works / originals.CREDITS).read_text())["hand"]["museum"] == "A"
    assert originals.bring(None, tmp_path / "none") == [] and originals.text(tmp_path / "none") == ""


def test_who_is_nowhere_to_be_seen_is_followed_back_to_the_source(tmp_path, museum):
    asked = []

    def ask(note, pictures=()):
        asked.append(note)
        return json.dumps({"hand": "found-2", "decided": "Flat"} if pictures else {"school": SCHOOL})

    modern = {"name": "Swiss posters", "originals": [{"who": "Josef Müller-Brockmann", "work": "Beethoven"}]}
    assert len(originals.bring(modern, tmp_path / "originals", "The piece: a beam", ask)) == 1
    assert len(asked) == 2 and "masters of Swiss posters" in asked[0] and "a beam" in asked[0]
    assert "“The Laundress”" in originals.text(tmp_path / "originals")
    nobody = lambda note, pictures=(): "{}"  # noqa: E731
    assert originals.bring(modern, tmp_path / "names", "", nobody) == [] and not originals.hand(tmp_path / "names")
    assert "nobody shows them freely: Josef Müller-Brockmann, Beethoven" in originals.text(tmp_path / "names")
    with pytest.raises(ValueError, match="shows a free picture of a work by Josef"):
        originals.bring({**modern, "name": "Josef Müller-Brockmann", "asked": True}, tmp_path / "no", "", nobody)


def test_the_register_and_commons_give_only_what_is_free(monkeypatch):
    homer = list(originals._smithsonian("Winslow Homer", "Snap the Whip"))
    assert len(homer) > 100 and all("Homer" in one["by"] and "id=" in one["picture"] for one in homer)

    def page(title, licence):
        told = {"Artist": {"value": "<b>Kurt Schwitters</b>"}, "LicenseShortName": {"value": licence}}
        return {"title": f"File:{title}.tif", "imageinfo": [{"thumburl": title, "extmetadata": told}]}

    answers = [
        OSError("429"),
        {"query": {"pages": {"1": page("Merz", "Public domain"), "2": page("New", "CC BY-SA 4.0")}}},
        {},
    ]

    def ask(url, **query):
        answer = answers.pop(0)
        if isinstance(answer, OSError):
            raise answer
        return answer

    monkeypatch.setattr(originals, "_json", ask)
    monkeypatch.setattr(originals.time, "sleep", lambda seconds: None)
    found = list(originals._commons("Kurt Schwitters", "Merz"))
    assert [one["title"] for one in found] == ["Merz"] and "Kurt Schwitters" in found[0]["by"] and not answers


@pytest.fixture
def draft(tmp_path):
    here = tmp_path / "d" / "1" / "v1"
    here.mkdir(parents=True)
    (here / "index.html").write_text(PAGE)
    plan = {"medium": "page", "size": None, "brief": "Two guests.", "ideas": [{"idea": "The beam"}]}
    (tmp_path / "d" / drafts.RECORD).write_text(json.dumps(plan))
    return tmp_path / "d"


@pytest.mark.browser
def test_the_browser_says_what_makes_a_page_look_put_together(draft):
    plan = json.loads((draft / drafts.RECORD).read_text())
    said = polish.report(polish.measure(plan, draft / "1/v1", draft / "close"), SPEC["system"])
    assert "Sizes that nobody can tell apart: 16 and 17" in said
    assert "at 40 and “The bed is 31 steps do” at 46" in said
    assert "hard to read on what lies behind it: “Two guests” 1.9 to 1" in said
    assert "words on words: “One lamp” and “One bell”" in said and "For a reader" not in said
    assert "Outside the system that you decided: 17" in said and "0.2s ease (1)" in said
    assert "run through the letters. Move" in said and "do not make it smaller: “One lamp”" in said
    assert "The bed is 31" not in said.split("run through the letters")[1].splitlines()[0]
    assert (draft / "close/laptop-01.jpg").is_file() and (draft / "close/phone-01.jpg").is_file()


def test_a_picture_that_became_a_stamp_and_words_that_shrank_are_told(draft):
    plan = json.loads((draft / drafts.RECORD).read_text())
    version = draft / "1/v1"
    for name in ("part-2-01.jpg", "part-2-02.jpg", "ground-1.jpg"):
        Image.new("RGB", (1500, 1000), "gray").save(version / name)
    page = version / "index.html"
    page.write_text(
        page.read_text().replace(
            "</body>",
            """<nav style="position:fixed;top:0;left:0;right:0;height:30px;z-index:9;background:#111"></nav>
<p style="left:700px;top:4px;color:#111">Under the bar</p><p style="left:20px;top:680px;font-size:200px"><b>Loud</b> <i>words</i></p><div style="position:absolute;top:900px;left:0;width:100%">
<img src="part-2-01.jpg" style="width:300px;height:80px;object-fit:cover"><img src="part-2-02.jpg" style="display:block;width:100%">
<div style="height:100vh;background:url(ground-1.jpg) center/cover"></div></div></body>""",
        )
    )
    system = {"enormous": [{"line": "above the sea, alone", "window": "laptop", "wide": 0.9}, {"line": "One lamp", "window": "laptop", "wide": 0.05}, {"line": "Loud words", "window": "laptop", "wide": 0.6}]}  # fmt: skip
    said = polish.report(polish.measure(plan, version), system)
    laptop = said.partition("phone,")[0]
    (stamps,) = [line for line in laptop.splitlines() if "a strip or a stamp" in line]
    assert "part-2-01.jpg (21% of the width" in stamps and "part-2-02" not in stamps and "ground-1" not in stamps
    assert "“above the sea, alone” takes" in laptop and "90% on its sheet" in laptop and "“One lamp” takes" not in said
    assert "Under the bar" not in laptop and "“Loud words” takes" not in laptop


def test_a_long_piece_is_seen_down_to_its_end(draft):
    plan = json.loads((draft / drafts.RECORD).read_text())
    version = draft / "1/v1"
    Image.new("RGB", (100, 3000), "gray").save(version / "tall.jpg")
    page = version / "index.html"
    rows = '<div style="height:900px"></div><img src="tall.jpg" loading="lazy" style="display:block">' * 6
    page.write_text(
        page.read_text().replace("</body>", f"{rows}<p style='position:static;height:200px'>The very end</p></body>")
    )
    measured = polish.measure(plan, version)
    assert len(measured["laptop"]["views"]) == drafts.MOST_VIEWS
    assert any(one["text"] == "The very end" for one in measured["laptop"]["views"][-1])
    assert "screens long. You see 14 of them, from its top to its end." in polish.report(measured)


def test_a_designer_decides_and_an_engineer_changes_only_the_passages(draft, monkeypatch, museum):
    asked, broken = [], []

    def ask(note, pictures, model, spent, names=()):
        if '"school"' in note:
            return json.dumps({"school": SCHOOL})
        if '"hand"' in note:
            return json.dumps({"hand": "found-1", "decided": "Black that runs off"})
        if '{"drawings"' in note:
            return json.dumps({"drawings": []})
        asked.append(note)
        assert names[0] == "original-1" and pictures[0].is_file()  # whoever decides and whoever builds sees the work
        if '{"bar"' in note:
            return json.dumps(SPEC if len(asked) == 1 else {**SPEC, "system": {"sizes": {}}, "goes": []})
        if len(asked) == 2:
            repairs = [
                {"wrong": "faint", "old": "#bbb", "new": "#111"},
                {"wrong": "twice", "old": "17px", "new": "20px"},
            ]
            return json.dumps({"repairs": repairs})
        broken.append("The page is torn")
        return json.dumps({"repairs": [{"wrong": "title", "old": "<h1>", "new": "<h2>"}]})

    monkeypatch.setattr(drafts, "_ask_maker", ask)
    monkeypatch.setattr(drafts, "_seen", lambda plan, version, fresh=False: ([], list(broken)))
    monkeypatch.setattr(drafts, "_proof", lambda *_: None)
    monkeypatch.setattr(polish, "_looked", lambda *_: ([draft / "close/laptop-01.jpg"], "NUMBERS"))
    with monkeypatch.context() as busy, pytest.raises(RuntimeError, match="busy"):
        busy.setattr(drafts, "_ask_maker", lambda *_: (_ for _ in ()).throw(RuntimeError("busy")))
        polish.polish_draft(draft, "1", backend="gemini")
    assert not (draft / "1/v2").exists()  # a run that stopped leaves no version behind
    made = polish.polish_draft(draft, "1", backend="gemini")

    page = (draft / "1/v2/index.html").read_text()
    assert page == PAGE.replace("#bbb", "#111") and made["changed"] == 1  # the second look broke it, and is taken back
    assert (draft / "1/v1/index.html").read_text() == PAGE
    assert "NUMBERS" in asked[0] and "second look" not in asked[0] and "second look" in asked[2]
    assert "not in the file just once: twice" in asked[3] and '"px": 60' in asked[3]  # the system is not decided anew
    assert json.loads((draft / "1" / direction.SYSTEM).read_text()) == SPEC["system"]
    assert "0.3s ease" in direction.system_text(draft / "1") and not direction.system_text(draft)


def test_a_pass_that_makes_the_pictures_smaller_is_not_taken(draft, monkeypatch, museum):
    import dstack_media

    notes, decided, looks = [], [], iter([0, 0, 3, 0, 0, 0])

    def ask(note, pictures, model, spent, names=()):
        if '"school"' in note:
            return json.dumps({"school": SCHOOL})
        if '"hand"' in note:
            return json.dumps({"hand": "found-1", "decided": "Black that runs off"})
        if '{"bar"' in note:
            decided.append(note)
            return json.dumps(SPEC)
        if '{"drawings"' in note:
            return json.dumps({"drawings": []})
        notes.append(note)
        old, new = [("One bell", "A bell"), ("A bell", "A stamp"), ("A bell", "Two bells")][len(notes) - 1]
        return json.dumps({"repairs": [{"wrong": new, "old": old, "new": new}]})

    monkeypatch.setattr(dstack_media, "generate_nb3_image", lambda *_, **__: None)
    monkeypatch.setattr(drafts, "_ask_maker", ask)
    monkeypatch.setattr(drafts, "_seen", lambda plan, version, fresh=False: ([], []))
    monkeypatch.setattr(drafts, "_proof", lambda *_: None)
    monkeypatch.setattr(polish, "_looked", lambda *_: ([draft / "close/laptop-01.jpg"], "of it in view)" * next(looks)))
    polish.polish_draft(draft, "1", backend="gemini")
    page = (draft / "1/v2/index.html").read_text()
    assert "Two bells" in page and "A stamp" not in page
    assert "were not taken" not in notes[1] and "were not taken" in notes[2]
    assert not any("made in this hand before" in one for one in decided)
    looks, before = iter([0] * 9), len(decided)
    notes[:] = []
    polish.polish_draft(draft, "1", backend="gemini")  # once more: it goes on from what is good
    assert (
        "made in this hand before" in decided[before]
        and '"sizes"' in decided[before].partition("where it is wrong:")[2]
    )


def test_agents_get_the_numbers_and_both_roles(draft, monkeypatch, museum):
    monkeypatch.setattr(polish, "_looked", lambda *_: ([Path("laptop-01.jpg")], "NUMBERS"))
    first = polish.polish_draft(draft, "1/v1")
    assert "historian of design" in Path(first["note"]).read_text() and "school.json" in first["next"]
    (draft / "1/school.json").write_text(json.dumps({"school": SCHOOL}))
    note = Path(polish.polish_draft(draft, "1/v1")["note"])
    assert "original-1.jpg" in note.read_text() and "What does the work dare" in note.read_text()
    assert note.parent.name == "v2" and (note.parent / "index.html").read_text() == PAGE
    assert all(one in note.read_text() for one in ("NUMBERS", "head of design", "custom properties", "system.json"))


def test_every_new_picture_gets_the_hand_and_one_out_of_another_has_it_already(tmp_path, monkeypatch):
    import dstack_media

    made = {}

    def draw(prompt, file, ref_images=None, **_):
        made[file.name] = (prompt, [name for name, _ in ref_images or ()])
        Image.new("RGB", (8, 8)).save(file)

    monkeypatch.setattr(dstack_media, "generate_nb3_image", draw)
    works, version = tmp_path / "originals", tmp_path / "v2"
    works.mkdir()
    version.mkdir()
    Image.new("RGB", (8, 8)).save(works / "original-1.jpg")
    (works / originals.CREDITS).write_text(json.dumps({"hand": {"who": "Utagawa Hiroshige"}}))
    orders = {
        "a.png": {"prompt": "Rain"},
        "b.png": {"prompt": "Night", "from": "a.png"},
        "c.png": {"prompt": "Map", "like": False},
    }
    html = f'<script type="application/json" id="pictures">{json.dumps(orders)}</script>'
    assert drafts._take_pictures(version, html, {"pictures": 0}) == []
    assert made["a.png"][1] == ["the work"] and "is by Utagawa Hiroshige" in made["a.png"][0]
    assert made["b.png"] == ("Night" + drafts._BARE, ["base"]) and made["c.png"] == ("Map", [])


def test_the_views_are_drawn_by_the_hand_before_an_engineer_builds_them(draft, monkeypatch, museum):
    import dstack_media

    prompts, asked = [], []
    css = "body{background:#111}" + "p{color:#eee}" * 20
    sheets = {
        "drawings": [{"view": "phone-01", "says": "One lamp in the dark", "enormous": "31 steps", "words": ["Stay"]}]
    }
    sheets["drawings"].append(
        {
            "view": "laptop-02",
            "says": "A night",
            "words": ["One"],
            "repeats": [{"name": "Two guests", "says": "Two cups"}],
        }
    )

    def draw(prompt, file, ref_images=None, aspect_ratio=None, **_):
        prompts.append((prompt, aspect_ratio, [name for name, _ in ref_images]))
        Image.new("RGB", (8, 8)).save(file)

    def ask(note, pictures, model, spent, names=()):
        if '"school"' in note:
            return json.dumps({"school": SCHOOL})
        if '"hand"' in note:
            return json.dumps({"hand": "found-1", "decided": "Black that runs off"})
        if '{"bar"' in note:
            assert "comes out of original-1" in note and "meant-1-phone" in names
            return json.dumps(SPEC if not asked else {"system": {}, "views": [], "goes": []})
        if '{"drawings"' in note:
            return json.dumps(sheets)
        asked.append((note, list(names)))
        if len(asked) == 1:
            raise RuntimeError("Gemini stopped before the end (MAX_TOKENS).")
        return json.dumps({"css": css, "repairs": [{"wrong": "x", "old": "One bell", "new": "A bell"}]})

    monkeypatch.setattr(dstack_media, "generate_nb3_image", draw)
    monkeypatch.setattr(drafts, "_ask_maker", ask)
    monkeypatch.setattr(drafts, "_seen", lambda plan, version, fresh=False: ([], []))
    monkeypatch.setattr(drafts, "_proof", lambda *_: None)
    monkeypatch.setattr(polish, "_looked", lambda *_: ([draft / "close/laptop-01.jpg"], "NUMBERS"))
    polish.polish_draft(draft, "1", backend="gemini")
    assert (draft / "1/v2/meant-1-phone.jpg").is_file()  # so that a picture can be made out of the sheet
    page = (draft / "1/v2/index.html").read_text()
    assert css in page and "position:absolute" not in page.partition("</style>")[0] and "A bell" in page
    (part,) = [one for one in prompts if "“Two guests”" in one[0]]
    assert "Two cups" in part[0] and part[2] == ["the work"]
    assert (
        "part-2-01.jpg is “Two guests”, calm in its right third" in asked[0][0]
        and "part-2-01.jpg is not on the page yet" in asked[2][0]
    )
    assert (draft / "1/v2/part-2-01.jpg").is_file()
    prompt, shape, shown = next(one for one in prompts if one[1] == "9:16")
    wordless, _, base = next(one for one in prompts if one[0].startswith("Exactly this picture"))
    assert "without any word" in wordless and base == ["the picture"]
    assert (
        "ground-1-phone.jpg, ground-2.jpg are these sheets" in asked[0][0]
        and "ground-1-phone.jpg is not on the page yet" in asked[2][0]
    )
    assert (
        "Toulouse-Lautrec" in prompt
        and "“Stay”" in prompt
        and "One lamp" in prompt
        and "no layout" in prompt
        and shape == "9:16"
        and shown == ["the work"]
    )
    assert "meant-1-phone" in asked[0][1] and "Build these views as they are drawn" in asked[0][0]
    assert "too long to arrive" in asked[1][0] and "Enormous on it: “31 steps”" in prompt
