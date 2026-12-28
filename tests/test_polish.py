"""The last layer: what the browser measures, who decides, and what may be changed."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dstack_commands import direction, drafts, polish

PAGE = """<!DOCTYPE html><html lang="en"><head><title>One night</title><style>
body{margin:0;background:#fff;color:#111;font-family:Arial}h1,p{margin:0;position:absolute}
h1{left:40px;top:40px;font-size:60px;line-height:1.04;width:700px}.a{left:46px;top:300px;font-size:16px}
.b{left:40px;top:400px;font-size:17px;color:#bbb}.c{left:400px;top:404px;font-size:17px}.d{left:420px;top:400px;font-size:17px}
.sr{clip-path:inset(50%);font-size:9px}button{transition:color .2s ease}
</style></head><body><h1>One whole night above the sea, alone</h1><p class="a">The bed is 31 steps down</p>
<p class="b">Two guests</p><p class="c">One lamp</p><p class="d">One bell</p><p class="sr">For a reader</p>
<button style="position:absolute;left:40px;top:600px">Stay</button></body></html>"""
SPEC = {
    "bar": "The first",
    "system": {"sizes": {"laptop": [{"px": 60, "for": "one"}, {"px": 20, "for": "all else"}]}, "pace": "0.3s ease"},
    "views": [{"view": "laptop-01", "do": ["“Two guests” as dark as the rest"]}],
    "goes": ["One bell"],
}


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
    assert (draft / "close/laptop-01.jpg").is_file() and (draft / "close/phone-01.jpg").is_file()


def test_a_designer_decides_and_an_engineer_changes_only_the_passages(draft, monkeypatch):
    asked, broken = [], []

    def ask(note, pictures, model, spent, names=()):
        asked.append(note)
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


def test_agents_get_the_numbers_and_both_roles(draft, monkeypatch):
    monkeypatch.setattr(polish, "_looked", lambda *_: ([Path("laptop-01.jpg")], "NUMBERS"))
    note = Path(polish.polish_draft(draft, "1/v1")["note"])
    assert note.parent.name == "v2" and (note.parent / "index.html").read_text() == PAGE
    assert all(one in note.read_text() for one in ("NUMBERS", "head of design", "custom properties", "system.json"))
