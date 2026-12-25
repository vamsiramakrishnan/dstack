"""The loop for every medium: fresh critics, one part at a time, and a record of what the user chose."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from PIL import Image

from dstack_commands import dare, goldfish, looks, ways
from dstack_commands import expose as exposure

HERO, SECOND, CROWD = (0.2, 0.2), (0.7, 0.7), (0.5, 0.05)


@pytest.fixture(autouse=True)
def nobodys_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))


@pytest.fixture
def piece(tmp_path) -> Path:
    Image.new("RGB", (60, 40), "white").save(tmp_path / "view.png")
    for name in ("hero", "second", "crowd", "frame"):
        (tmp_path / f"{name}.css").write_text(name)
    parts = [("hero", "first", [0.1, 0.1, 0.3, 0.3]), ("second", "then", [0.6, 0.6, 0.3, 0.3])]
    plan = {
        "medium": "page",
        "brief": "Show which of them is wrong",
        "say": "One of them is wrong",
        "does": "one-left",
        "fades": "The rest",
        "look_from": "The enamel sign at the stop",
        "deliver": ["view.png"],
        "turn": "Everybody looks at the crowd, and the hero has left",
        "idea": "The page loses the hero while you look at the crowd",
        "breaks": "The main thing is never in the middle.",
        "views": ["view.png"],
        "shared": ["frame.css"],
        "parts": [
            *(
                {"name": n, "role": r, "follows": "It leaves", "files": [f"{n}.css"], "boxes": {"1": box}}
                for n, r, box in parts
            ),
            {
                "name": "crowd",
                "role": "quiet",
                "follows": "It stays",
                "files": ["crowd.css"],
                "boxes": {"1": [0, 0, 1, 1]},
            },
        ],
        "rounds": [],
    }
    (tmp_path / "piece.json").write_text(json.dumps(plan))
    return tmp_path / "piece.json"


def change(piece: Path, part: str, color: str) -> None:
    (piece.parent / f"{part}.css").write_text(color)
    Image.new("RGB", (60, 40), color).save(piece.parent / "view.png")


def play(
    piece: Path,
    *,
    new=(HERO, SECOND),
    old=(HERO, SECOND),
    better="new",
    friend=("yes", "yes"),
    share=90,
    mistakes=(),
    number=None,
    story=None,
    closer=None,
    **ask,
):
    """One round with two critics for each packet. ``better`` is a version, or a letter if they only see the order."""
    lists = {key: list(ask.pop(key, ())) for key in ("faults", "spare", "ordinary", "missing")}
    number = number or len(json.loads(piece.read_text())["rounds"]) + 1
    goldfish.ask_goldfish(piece, piece.parent / f"packet-{number}", **ask)
    answers = []
    for packet, sides in enumerate(json.loads(piece.read_text())["rounds"][-1]["sides"], start=1):
        letter = {"new" if at == number else "old": side for side, at in sides.items()}
        answer = {"packet": packet, "better": letter.get(better, better)}
        for which, side in letter.items():
            looks = [[f"{side}_1", *point] for point in {"new": new, "old": old}[which]]
            answer[side] = {"looks": looks, "tells": "A story", "friend": friend[which == "old"], **lists}
        answers += [answer] * 2
    answers += [{"packet": "idea", "beside": ["Text"], "share_beside": f"{100 - share}%", "missing": ["Ice"]}] * 2
    answers += [{"packet": "proof", "without_words": "One is gone", "mistakes": list(mistakes)}] * 2
    path = piece.parent / f"answers-{number}.json"
    path.write_text(json.dumps(answers))
    return goldfish.judge(piece, path, story=story, closer=closer)


def test_the_loop_finds_the_part_that_steals_the_first_look(piece):
    result = play(piece, new=(CROWD, SECOND))
    assert result["kept"] and result["next"]["part"] == "crowd"
    assert result["looked_first_at"] == {"crowd": 2}


def test_the_smaller_part_is_meant_when_two_overlap(piece):
    assert play(piece)["looked_first_at"] == {"hero": 2}


def test_a_part_that_nobody_finds_comes_next(piece):
    assert play(piece, new=(HERO, CROWD))["next"]["part"] == "second"


def test_a_fault_counts_when_most_readers_name_it(piece):
    fault = {"at": [1, *SECOND], "what": "The label is cut off"}
    result = play(piece, faults=[fault])
    assert result["next"]["part"] == "second" and "cut off" in result["next"]["do"]


def test_a_look_outside_every_part_asks_for_a_new_part(piece):
    plan = json.loads(piece.read_text())
    plan["parts"].pop()
    piece.write_text(json.dumps(plan))
    step = play(piece, new=(CROWD,))["next"]
    assert step["part"] == "all" and "add it to 'parts'" in step["do"]


def test_a_change_that_nobody_prefers_is_undone(piece):
    play(piece)
    change(piece, "crowd", "red")
    result = play(piece, better="old", changed="crowd", why="Quieter")
    assert not result["kept"] and set(result["put_back"]) == {"crowd.css", "view.png"}
    assert (piece.parent / "crowd.css").read_text() == "crowd"


def test_a_prettier_version_that_loses_the_point_is_undone(piece):
    play(piece)
    change(piece, "crowd", "red")
    assert not play(piece, new=(CROWD, SECOND), better="new", changed="crowd", why="Richer")["kept"]


def test_two_failures_ask_for_another_way(piece):
    play(piece, new=(CROWD, SECOND))
    for color in ("red", "blue"):
        change(piece, "crowd", color)
        result = play(piece, new=(CROWD, SECOND), old=(CROWD, SECOND), better="old", changed="crowd", why="Quieter")
    assert len(result["next"]["ways"]) == 3 and "another way" in result["next"]["do"]
    assert "stop" not in result["next"]
    change(piece, "crowd", "green")
    result = play(piece, new=(CROWD, SECOND), old=(CROWD, SECOND), better="old", changed="crowd", why="Quieter")
    assert "Show the user" in result["next"]["stop"]


@pytest.mark.parametrize("other", ["second", "frame"])
def test_only_one_part_may_change_at_a_time(piece, other):
    play(piece)
    change(piece, "crowd", "red")
    (piece.parent / f"{other}.css").write_text("also changed")
    with pytest.raises(ValueError, match="two parts change at once"):
        play(piece, changed="crowd", why="Quieter")
    assert play(piece, changed="all", why="A new structure")["kept"]


def test_a_version_that_was_not_rendered_is_refused(piece):
    play(piece)
    (piece.parent / "crowd.css").write_text("red")
    with pytest.raises(ValueError, match="Render them again"):
        play(piece, changed="crowd", why="Quieter")


def test_it_is_done_only_when_the_story_fits(piece):
    assert play(piece)["done"] is False
    answers = piece.parent / "answers-1.json"
    with pytest.raises(ValueError, match="--story"):
        goldfish.judge(piece, answers)
    assert goldfish.judge(piece, answers, story="misses")["next"]["part"] == "all"
    assert goldfish.judge(piece, answers, story="fits")["done"] is True


def test_closing_a_round_does_not_undo_newer_work(piece):
    play(piece)
    change(piece, "crowd", "red")
    play(piece, better="old", changed="crowd", why="Quieter")
    (piece.parent / "crowd.css").write_text("newer work")
    goldfish.judge(piece, piece.parent / "answers-2.json", story="fits")
    assert (piece.parent / "crowd.css").read_text() == "newer work"


def test_the_critic_is_told_nothing_about_the_piece(piece):
    play(piece)
    change(piece, "crowd", "red")
    play(piece, changed="crowd", why="Quieter")
    first, second = (piece.parent / "packet-2" / name for name in "12")
    for packet in (first, second):
        assert sorted(file.name for file in packet.iterdir()) == ["A_1.png", "B_1.png", "NOTE.txt"]
    assert (first / "A_1.png").read_bytes() == (second / "B_1.png").read_bytes()
    note = (first / "NOTE.txt").read_text().lower()
    assert not [word for word in ("hero", "crowd", "wrong", "quieter", "round", "new version") if word in note]


def test_a_file_outside_the_folder_is_refused(piece):
    plan = json.loads(piece.read_text())
    plan["parts"][0]["files"] = ["../secret.css"]
    piece.write_text(json.dumps(plan))
    with pytest.raises(ValueError, match="outside the folder"):
        goldfish.ask_goldfish(piece, piece.parent / "packet")


def test_every_effect_has_three_ways_in_every_medium(tmp_path):
    for medium in ways.MEDIA:
        assert medium in goldfish.LAST_QUESTION
        for effect in ways.EFFECTS:
            offered = ways.suggest_ways(tmp_path / "none.jsonl", effect, medium, "A brief")["ways"]
            assert len({way["way"] for way in offered}) == 3, (medium, effect)


def test_the_order_learns_from_the_user_and_not_from_critics(tmp_path):
    record = tmp_path / "taste.jsonl"

    def likely() -> list[str]:
        return [way["way"] for way in ways.suggest_ways(record, "one-left", "chart", "Stores")["ways"][:2]]

    last = likely()
    loser = last[0]
    winner = next(n for n, w in ways.WAYS.items() if w.medium == "chart" and "one-left" in w.does and n not in last)
    ways.keep_way(record, winner, [loser], "Critics liked it", by="reader")
    ways.keep_way(record, "twins", ["then-to-now"], "Nothing to do with it", by="reader")
    assert winner not in likely()
    for _ in range(2):
        ways.keep_way(record, winner, [loser], "I saw it at once")
        ways.keep_way(record, "twins", ["then-to-now"], "Calm")
        ways.keep_way(record, "strip-of-days", ["one-mark-each"], "Calm")
    assert likely()[0] == winner and loser not in likely()


def test_a_way_that_came_up_three_times_in_a_row_steps_back(tmp_path):
    record = tmp_path / "taste.jsonl"
    for _ in range(3):
        ways.keep_way(record, "gray-but-one", ["off-the-scale"], "Clear")
    offered = ways.suggest_ways(record, "one-left", "chart", "Stores")["ways"]
    assert offered[0]["way"] != "gray-but-one"


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs FFmpeg")
def test_a_long_exposure_adds_up_light(tmp_path):
    """Half black and half white frames give half of the light, which is stored as 186 and not as 128."""
    clip = tmp_path / "clip.mkv"
    source = "color=black:s=64x48:r=10:d=1[a];color=white:s=64x48:r=10:d=1[b];[a][b]concat"
    command = ["ffmpeg", "-v", "error", "-filter_complex", source, "-c:v", "ffv1", "-pix_fmt", "bgr0", str(clip)]
    subprocess.run(command, check=True)
    out = tmp_path / "out.png"
    assert exposure.expose([clip, clip], out)["frames_added_up"] == 40
    assert abs(Image.open(out).getpixel((30, 20))[0] - 186) <= 2
    still = tmp_path / "still.png"
    Image.new("RGB", (640, 480), "red").save(still)
    exposure.expose([clip], out, still=still, hold=[(0.25, 0.25, 0.5, 0.5)])
    held = Image.open(out)
    assert held.size == (640, 480)
    assert held.getpixel((320, 240)) == (255, 0, 0) and abs(held.getpixel((5, 5))[1] - 186) <= 2


def test_meaning_comes_before_polish(piece):
    """In a live run, five of five took the cleaner picture, though neither one told them what it was about."""
    play(piece)
    change(piece, "crowd", "red")
    answers = piece.parent / "answers-2.json"
    assert not play(piece, better="old", changed="crowd", why="Says more")["kept"]
    result = goldfish.judge(piece, answers, closer="new")
    assert result["kept"] and (piece.parent / "crowd.css").read_text() == "red"
    assert goldfish.judge(piece, answers, story="fits")["kept"], "the second time remembers it"
    assert not goldfish.judge(piece, answers, closer="old")["kept"]
    assert (piece.parent / "crowd.css").read_text() == "crowd"


def test_meaning_does_not_save_a_version_that_nobody_looks_at_right(piece):
    play(piece)
    change(piece, "crowd", "red")
    assert not play(piece, new=(CROWD, SECOND), closer="new", changed="crowd", why="Says more")["kept"]


def test_critics_who_take_the_first_version_they_see_decide_nothing(piece):
    """In a live run, six of six took "A", whichever version it was. With one order for all, that was a clear win."""
    play(piece)
    change(piece, "crowd", "red")
    result = play(piece, better="A", changed="crowd", why="Quieter")
    assert not result["kept"] and "no real difference" in result["reason"]


def test_an_uneven_split_between_the_packets_is_refused(piece):
    play(piece)
    change(piece, "crowd", "red")
    play(piece, changed="crowd", why="Quieter")
    answers = piece.parent / "answers-2.json"
    answers.write_text(json.dumps(json.loads(answers.read_text())[:3]))
    with pytest.raises(ValueError, match="same number of answers"):
        goldfish.judge(piece, answers, closer="new")


def test_what_nobody_would_miss_goes_before_everything_else(piece):
    """In a live run all critics would not miss a table, and the loop said: make this part quieter."""
    spare = {"at": [1, *CROWD], "what": "The second chart"}
    fault = {"at": [1, *SECOND], "what": "The label is cut off"}
    step = play(piece, new=(CROWD, SECOND), spare=[spare], faults=[fault])["next"]
    assert [(thing["in"], thing["what"]) for thing in step["take_out"]] == [("crowd", "The second chart")]
    assert "--cut" in step["do"]


def test_a_cut_is_judged_alone_and_stays_unless_it_is_missed(piece):
    """Side by side, 5 of 8 critics wanted a table back that none of 8 missed when they saw only the new version."""
    spare = {"at": [1, *CROWD], "what": "The second chart"}
    play(piece, spare=[spare])
    change(piece, "crowd", "red")
    change(piece, "second", "red")  # a cut may touch several parts
    with pytest.raises(ValueError, match="name what you took out"):
        goldfish.ask_goldfish(piece, piece.parent / "nameless", cut=True)
    result = play(piece, better="old", cut=True, why="The second chart", missing=["The price"])
    packets = sorted(file.name for file in (piece.parent / "packet-2/1").iterdir())
    assert packets == ["A_1.png", "NOTE.txt"] and "did not find" in (piece.parent / "packet-2/1/NOTE.txt").read_text()
    assert result["kept"] and result["looked_for_and_did_not_find"] == ["The price"] * 2
    assert result["readers_tell"]["old"] and "--story misses" in result["and"]

    back = goldfish.judge(piece, piece.parent / "answers-2.json", story="misses")
    assert not back["kept"] and "crowd.css" in back["put_back"]
    assert "take_out" not in back["next"]  # it was needed, so nobody is sent to take it out once more


def test_critics_mean_the_same_thing_when_they_point_at_the_same_place(piece):
    """One part held a table, notes and half of a chart. So four remarks about "notes" were taken for one."""
    result = play(piece, spare=[{"at": [1, *CROWD], "what": "A note"}, {"at": [1, 0.99, 0.99], "what": "A source"}])
    assert len(result["next"]["take_out"]) == 2
    apart = [{"reader": n, "new": {"spare": [{"at": [1, n / 5, 0.5], "what": f"Thing {n}"}]}} for n in range(1, 5)]
    assert goldfish._same_thing(apart, "new", {}) == []


def test_a_part_can_be_in_several_places(piece):
    plan = json.loads(piece.read_text())
    plan["parts"][1]["boxes"]["1"] = [[0, 0, 0.1, 0.1], [0.9, 0.9, 0.1, 0.1]]
    piece.write_text(json.dumps(plan))
    name = plan["parts"][1]["name"]
    assert play(piece, new=((0.95, 0.95), HERO))["looked_first_at"] == {name: 2}


def test_the_look_that_comes_by_itself_is_named(tmp_path):
    def look(name, ground, accent):
        view = tmp_path / f"{name}.png"
        page = Image.new("RGB", (400, 300), ground)
        page.paste(accent, (20, 20, 120, 60))
        page.save(view)
        return looks.compare_look(view, name, tmp_path / "looks.jsonl")

    habit = look("one", "#f4f0e8", "#b23a24")
    assert (habit["ground"], habit["accent"]) == ("cream", "red") and "nobody chooses" in habit["habit"]
    assert "habit" not in look("two", "#1f5fa8", "#ffd400")
    assert "habit" not in look("three", "#1f5fa8", "#ffd400")
    assert "2 of the last 3" in look("four", "#1f5fa8", "#ffd400")["habit"]
    assert look("white", "#ffffff", "#ffffff") == {"ground": "white", "accent": "none"}
    assert "nobody chooses" in look("next", "#eef2f5", "#0b4f8a")["habit"]  # what came after a warning about cream


def test_what_all_critics_have_seen_a_hundred_times_is_the_last_thing_to_change(piece):
    """A list of banned looks only moves the habit. The critics see the next one without a list."""
    seen = {"at": [1, *SECOND], "what": "Six cards in a grid"}
    fault = {"at": [1, *CROWD], "what": "The label is cut off"}
    result = play(piece, ordinary=[seen], faults=[fault])
    assert result["next"]["part"] == "crowd" and result["seen_a_hundred_times"] == {
        "second": ["Six cards in a grid"] * 2
    }
    change(piece, "crowd", "red")
    step = play(piece, ordinary=[seen], changed="crowd", why="Repair the label")["next"]
    assert step["part"] == "second" and "look_from" in step["do"] and "Six cards" in step["do"]


def test_a_finished_file_exists_before_critics_and_the_better_one_stays_in_its_place(piece):
    """Two live runs spent all their money on a second version, and left the user without a file."""
    plan = json.loads(piece.read_text())
    piece.write_text(json.dumps(plan | {"deliver": ["film.mp4"]}))
    with pytest.raises(ValueError, match="film.mp4 does not exist"):
        goldfish.ask_goldfish(piece, piece.parent / "early")

    film = piece.parent / "film.mp4"
    film.write_text("first")
    play(piece)
    change(piece, "crowd", "red")
    with pytest.raises(ValueError, match=r"film.mp4 still shows the version before"):
        goldfish.ask_goldfish(piece, piece.parent / "stale", changed="crowd", why="Quieter")
    film.write_text("second")
    play(piece, better="old", changed="crowd", why="Quieter")
    assert film.read_text() == "first"


@pytest.mark.parametrize(("medium", "needed"), [("film", True), ("chart", True), ("picture", True), ("page", False)])
def test_what_tells_something_needs_a_turn_and_what_people_use_does_not(piece, medium, needed):
    """Eight of eight critics took a plain film with an unexpected end over a better drawn list of events."""
    plan = json.loads(piece.read_text())
    piece.write_text(json.dumps(plan | {"medium": medium, "turn": ""}))
    if needed:
        with pytest.raises(ValueError, match="what is there instead"):
            goldfish.ask_goldfish(piece, piece.parent / "packet")
    else:
        assert goldfish.ask_goldfish(piece, piece.parent / "packet")["ok"]


def test_a_source_can_be_kept_although_nobody_would_miss_it(piece):
    plan = json.loads(piece.read_text())
    piece.write_text(json.dumps(plan | {"keep": [[1, *CROWD]]}))
    step = play(piece, spare=[{"at": [1, *CROWD], "what": "The source"}])["next"]
    assert not step or "take_out" not in step


def test_what_people_would_tell_a_friend_beats_what_most_find_nicer(piece):
    """Votes alone always end at the safe version."""
    play(piece)
    change(piece, "crowd", "red")
    result = play(piece, better="old", friend=("yes", "no"), changed="all", why="Bolder")
    assert result["kept"] and "4 would tell a friend" in result["reason"]
    change(piece, "crowd", "gray")
    assert not play(piece, better="new", friend=("no", "yes"), changed="all", why="Nicer")["kept"]


def test_a_piece_without_a_fault_that_nobody_talks_about_goes_further_once(piece):
    step = play(piece, friend=("no", "no"))["next"]
    assert "take this idea further" in step["do"]
    change(piece, "crowd", "red")
    assert "take this idea further" not in str(play(piece, friend=("no", "no"), changed="all", why="Further")["next"])


def test_a_risk_is_repaired_and_not_removed(piece):
    plan = json.loads(piece.read_text())
    plan["parts"][1]["risk"] = True
    piece.write_text(json.dumps(plan))
    step = play(piece, faults=[{"at": [1, *SECOND], "what": "This is odd"}])["next"]
    assert step["part"] == "second" and "never in the middle" in step["but"]


def test_every_part_says_how_it_follows_from_the_idea(piece):
    plan = json.loads(piece.read_text())
    plan["parts"][0]["follows"] = plan["breaks"] = ""
    piece.write_text(json.dumps(plan))
    with pytest.raises(ValueError, match="hero: 'follows' is empty"):
        goldfish.ask_goldfish(piece, piece.parent / "packet")


def test_a_few_who_love_an_idea_are_enough_but_it_has_to_do_its_job(tmp_path):
    file, ask = tmp_path / "dare.json", ("chart", "Which school wastes water?")

    def fill(**more):
        file.write_text(json.dumps(json.loads(file.read_text()) | more))

    def row(number, friend, job, costume="no"):
        said = {"seen": "often", "friend": friend, "job": job, "costume": costume, "against": "Odd"}
        return {"number": number, **said}

    assert "Do not make it" in dare.dare(file, *ask)["note"]
    fill(taken=["A heatmap"])
    notes = dare.dare(file, *ask)["notes"]
    assert len(set(notes)) == 3 and all("- A heatmap" in note for note in notes)
    fill(ideas=[{"idea": name, "breaks": "A rule"} for name in ("safe", "loved", "useless", "receipt")])
    assert "2. loved" in dare.dare(file, *ask)["note"]
    loves = ("yes", "no", "no", "no")
    fill(
        ratings=[
            [row(1, "no", "yes"), row(2, love, "yes"), row(3, "yes", "no"), row(4, "yes", "yes", "yes")]
            for love in loves
        ]
    )
    best = dare.dare(file, *ask)["worth_the_risk"]
    assert [idea["idea"] for idea in best] == ["loved"] and best[0]["against"] == ["Odd", "Odd"]
    with pytest.raises(ValueError, match="another request"):
        dare.dare(file, "chart", "Something else")


def test_an_idea_in_a_panel_has_to_grow_before_anything_is_repaired(piece):
    """In a live run nine pegs were the idea of six slides, and ended as a row of dots in the footer."""
    fault = {"at": [1, *SECOND], "what": "The label is cut off"}
    result = play(piece, share=35, faults=[fault], spare=[fault])
    assert "grow to the edge" in result["next"]["do"] and result["next"]["promised_and_missing"] == ["Ice", "Ice"]
    assert result["idea_fills"]["percent"] == 35 and "Text" in result["next"]["because"]
    again = goldfish.judge(piece, piece.parent / "answers-1.json", story="fits")
    assert "grow to the edge" in again["next"]["do"]  # asking twice about one round is not a second attempt

    change(piece, "crowd", "red")
    result = play(piece, better="old", share=90, changed="all", why="The idea alone")
    assert result["kept"] and "fills 90 percent" in result["reason"]
    change(piece, "crowd", "gray")
    assert not play(piece, better="new", share=40, changed="all", why="Tidy, with a text column")["kept"]


def test_after_two_attempts_the_loop_goes_on_with_a_small_idea(piece):
    for number, color in enumerate(("white", "red", "gray")):
        ask = {"changed": "all", "why": "Bigger"} if number else {}
        if number:
            change(piece, "crowd", color)
        step = play(piece, share=35, **ask)["next"]
        assert ("grow to the edge" in str(step)) == (number < 2)


def test_critics_who_know_the_idea_are_not_asked_what_it_tells(piece):
    goldfish.ask_goldfish(piece, piece.parent / "packet")
    note = (piece.parent / "packet/idea/NOTE.txt").read_text()
    assert "loses the hero" in note and "loses the hero" not in (piece.parent / "packet/1/NOTE.txt").read_text()
    look = {"looks": [[1, *HERO]], "tells": "A story"}
    (piece.parent / "answers.json").write_text(json.dumps([{"packet": 1, "A": look}]))
    with pytest.raises(ValueError, match="packet 'idea'"):
        goldfish.judge(piece, piece.parent / "answers.json")


def rewrite(piece: Path, **more) -> None:
    piece.write_text(json.dumps(json.loads(piece.read_text()) | more))


def test_two_ideas_are_sketched_before_one_is_finished(piece):
    """A losing rival takes its idea and its parts with it, or the next round judges the old files by the new plan."""
    rewrite(piece, deliver=["film.mp4"])
    with pytest.raises(ValueError, match=r"film\.mp4 does not exist"):
        goldfish.ask_goldfish(piece, piece.parent / "packet")
    result = play(piece, sketch=True, share=40, missing=["The price"])
    assert "Sketch another idea" in result["next"]["do"] and result["next"]["they_missed"] == ["The price"] * 2
    assert "rough sketch" in (piece.parent / "packet-1/1/NOTE.txt").read_text()

    before = json.loads(piece.read_text())
    rival = [{**before["parts"][0], "name": "door", "follows": "It opens"}]
    rewrite(piece, idea="A door", parts=rival)
    change(piece, "hero", "red")
    result = play(piece, better="old", share=40, sketch=True, changed="all", why="A door")
    after = json.loads(piece.read_text())
    assert not result["kept"] and (after["idea"], after["parts"]) == (before["idea"], before["parts"])
    assert (piece.parent / "hero.css").read_text() == "hero" and "Finish it" in result["next"]["do"]

    (piece.parent / "film.mp4").write_text("film")
    result = play(piece)  # the finished one is not put next to its sketch
    assert result["kept"] and [len(entry["sides"]) for entry in after["rounds"]] == [1, 2]
    assert len(json.loads(piece.read_text())["rounds"][-1]["sides"]) == 1
    with pytest.raises(ValueError, match="finished version already"):
        goldfish.ask_goldfish(piece, piece.parent / "late", sketch=True, changed="all", why="Late")


def test_sketches_go_on_while_nobody_would_talk_about_one(piece):
    play(piece, sketch=True, friend=("no", "no"))
    change(piece, "hero", "red")
    step = play(piece, sketch=True, friend=("no", "no"), changed="all", why="A door")["next"]
    assert "Nobody would tell a friend" in step["because"] and "Sketch another idea" in step["do"]


def test_plain_mistakes_are_repaired_before_anything_that_is_a_matter_of_taste(piece):
    """In a live run a poster had a big cross over the bread that was sold, and two rounds of critics let it pass."""
    cross = {"at": ["A_1", 0.5, 0.3], "what": "The cross is over the wrong half"}
    spare = {"at": [1, *CROWD], "what": "The crowd"}
    step = play(piece, mistakes=[cross], spare=[spare])["next"]
    assert step["mistakes"] == [{"at": [1, 0.5, 0.3], "what": cross["what"], "readers": 2}]
    assert "--fix" in step["do"] and step["after_that"]["take_out"]
    note = (piece.parent / "packet-1/proof/NOTE.txt").read_text()
    assert "Show which of them is wrong" in note and "cannot read" in note
    assert "Show which of them is wrong" not in (piece.parent / "packet-1/1/NOTE.txt").read_text()

    for color in ("red", "blue"):  # several parts may change, nobody votes, and a proofreader can be wrong
        change(piece, "crowd", color)
        change(piece, "hero", color)
        result = play(piece, better="old", mistakes=[cross], spare=[spare], fix=True, why="The cross")
        assert result["kept"]
    assert "mistakes" not in result["next"] and result["next"]["take_out"]


def test_a_repair_that_hides_the_main_thing_is_undone(piece):
    play(piece)
    change(piece, "hero", "red")
    assert not play(piece, new=(CROWD, CROWD), fix=True, why="The label")["kept"]
    assert (piece.parent / "hero.css").read_text() == "hero"


def test_an_idea_that_stays_with_somebody_goes_before_one_that_is_only_talked_about(tmp_path):
    file, ask = tmp_path / "dare.json", ("film", "A shop closes")
    dare.dare(file, *ask)
    yes = {"seen": "never", "job": "yes", "costume": "no", "against": ""}
    rows = [
        {"number": 1, "friend": "yes", "stays": "no", "cold": "yes", **yes},
        {"number": 2, "friend": "no", "stays": "yes", "cold": "no", **yes},
    ]
    ideas = [{"idea": "The lock from inside"}, {"idea": "The kept newspaper", "who": "A regular"}]
    file.write_text(json.dumps(json.loads(file.read_text()) | {"taken": ["x"], "ideas": ideas, "ratings": [rows] * 4}))
    best = dare.dare(file, *ask)["worth_the_risk"]
    assert [(idea["idea"], idea["stays_with"], idea["leaves_cold"]) for idea in best] == [
        ("The kept newspaper", 4, 0),
        ("The lock from inside", 0, 4),
    ]


def test_a_plan_that_is_written_anew_does_not_lose_what_happened(piece):
    """In two live runs the second idea came with a new plan, and without rounds the first sketch was forgotten."""
    play(piece, sketch=True)
    before = json.loads(piece.read_text())
    (piece.parent / "second").mkdir()
    Image.new("RGB", (60, 40), "red").save(piece.parent / "second/view.png")
    rewrite(piece, idea="A door", views=["second/view.png"], rounds=[])
    result = play(piece, number=2, better="old", sketch=True, changed="all", why="A door")
    after = json.loads(piece.read_text())
    assert not result["kept"] and (after["idea"], after["views"]) == (before["idea"], ["view.png"])
    assert len(after["rounds"]) == 2 and "loses the hero" in result["next"]["because"]


def test_a_new_plan_does_not_take_over_the_rounds_of_an_old_one(piece):
    play(piece)
    piece.unlink()
    goldfish.start_loop(piece, "chart", "Which school wastes water?")
    assert json.loads(piece.read_text())["brief"] == "Which school wastes water?"
    assert not (piece.parent / ".piece/rounds.json").exists()
