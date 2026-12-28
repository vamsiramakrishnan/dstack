"""The loop for every medium: fresh critics, one part at a time, and a record of what the user chose."""

from __future__ import annotations

import io
import json
import shutil
import subprocess
import sys
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from email.message import Message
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


def test_nobody_would_tell_a_friend_comes_before_every_repair(piece):
    """A film for a post became a montage. All critics said no, and the loop went on to repair its labels."""
    wrong = {"mistakes": [{"at": [1, *SECOND], "what": "No label"}], "faults": [{"at": [1, *SECOND], "what": "Dull"}]}
    step = play(piece, friend=("no", "no"), **wrong)["next"]
    assert step["part"] == "all" and "Repair nothing yet" in step["do"] and "mistakes" not in step
    change(piece, "crowd", "red")
    assert "mistakes" in play(piece, friend=("no", "no"), changed="all", why="Further", **wrong)["next"]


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
    file, ask = tmp_path / "dare.json", ("page", "Which school wastes water?")

    def fill(**more):
        file.write_text(json.dumps(json.loads(file.read_text()) | more))

    def row(number, friend, job, costume="no"):
        said = {"seen": "never", "twist": "A ghost", "friend": friend, "job": job, "costume": costume, "against": "Odd"}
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
        dare.dare(file, "page", "Something else")


def rated(seen, **more):
    return {
        "seen": seen,
        "job": "yes",
        "costume": "no",
        "friend": "yes",
        "stays": "yes",
        "cold": "no",
        "against": "",
    } | more


def test_the_best_of_ideas_that_everybody_knows_is_not_taken(tmp_path):
    """All 18 ideas for a chart were ordinary. Critics still picked the best three, and none of 8 wanted the chart."""
    table = tmp_path / "bus.csv"
    table.write_text("stop,minutes late\nMill,4\nQuay,31\n")
    file, ask = tmp_path / "dare.json", ("chart", "Which stop is late?")

    def fill(**more):
        file.write_text(json.dumps(json.loads(file.read_text()) | more))

    with pytest.raises(ValueError, match="needs --data"):
        dare.dare(file, *ask)
    dare.dare(file, *ask, data=table)
    fill(taken=["A bar chart"])
    assert "Quay,31" in dare.dare(file, *ask, data=table)["note"]
    fill(facts=["Quay waits as long as eight Mills"])
    assert all("eight Mills" in note for note in dare.dare(file, *ask, data=table)["notes"])
    ideas = [{"idea": "Stacked bars"}, {"idea": "A heat map"}]
    fill(
        ideas=ideas,
        ratings=[
            [{"number": n, **rated(seen)} for n in (1, 2)] for seen in ("a few times", "a few times", "never", "never")
        ],
    )
    again = dare.dare(file, *ask, data=table)
    assert "look once more" in again["next"] and all("- A heat map" in note for note in again["notes"])
    fill(
        ideas=[{"idea": "Eight stops named Quay"}],
        ratings=[[{"number": 1, **rated("never", stays="no", twist="A stop named twice")}]] * 4,
    )
    result = dare.dare(file, *ask, data=table)
    assert [idea["idea"] for idea in result["worth_the_risk"]] == ["Eight stops named Quay"]
    assert "Work out each number" in result["next"]
    fill(ratings=[[{"number": 1, **rated("never", stays="no")}]] * 4)
    result = dare.dare(file, *ask, data=table)  # it looks twice, and then says so
    assert "both new to them and one that stays" in result["next"] and len(result["worth_the_risk"]) == 3


def test_a_film_is_not_made_from_facts_about_its_data(tmp_path):
    """Asked for hidden facts, a model counted the frames of the film. The votes for its ideas went from 18 to 0."""
    file = tmp_path / "dare.json"
    dare.dare(file, "film", "A shop closes after 41 years")
    file.write_text(json.dumps(json.loads(file.read_text()) | {"taken": ["x"]}))
    assert "notes" in dare.dare(file, "film", "A shop closes after 41 years")


@pytest.mark.parametrize(
    "content, says", [(b"", "is empty"), (b"\xff\xfe\x00\xd8", "is not text"), (b"1\n" * 150_000, "Add it up")]
)
def test_a_table_that_nobody_can_read_is_refused(tmp_path, content, says):
    (tmp_path / "x.csv").write_bytes(content)
    with pytest.raises(ValueError, match=says):
        dare.dare(tmp_path / "dare.json", "chart", "Which stop is late?", data=tmp_path / "x.csv")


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
    assert (piece.parent / "hero.css").read_text() == "hero" and "closest look" in result["next"]["do"]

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
    yes = {"seen": "never", "twist": "A key", "job": "yes", "costume": "no", "against": ""}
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


def test_the_sketch_that_leads_is_saved_until_the_piece_is_finished(piece):
    """In a live run the time ended after the sketches, and nothing was there under the name that the user gave."""
    out = piece.parent / "poster.jpg"
    rewrite(piece, deliver=["poster.jpg", "film.mp4"])
    first = play(piece, sketch=True)["next"]
    assert "poster.jpg" in first["saved_for_now"] and "film.mp4" in first["before_anything_else"]
    (piece.parent / "film.mp4").write_text("rough")
    change(piece, "crowd", "red")
    second = play(piece, sketch=True, changed="all", why="Red")["next"]
    assert Image.open(out).getpixel((5, 5))[1] < 20 and "before_anything_else" not in second
    change(piece, "crowd", "blue")
    play(piece, better="old", sketch=True, changed="all", why="Blue")
    red, green, _ = Image.open(out).getpixel((5, 5))
    assert red > 200 and green < 20
    with pytest.raises(ValueError, match="poster.jpg is still the sketch"):
        goldfish.ask_goldfish(piece, piece.parent / "packet")
    Image.new("RGB", (60, 40), "green").save(out)
    assert play(piece, number=4)["kept"] and Image.open(out).getpixel((5, 5))[1] > 100


def test_a_page_is_saved_from_its_sketch_and_the_file_of_the_loser_does_not_stay(piece):
    rewrite(piece, deliver=["final.css", "talk.mp4"], shared=[])
    for name in ("second", "crowd"):
        (piece.parent / f"{name}.css").rename(piece.parent / f"{name}.js")
    plan = json.loads(piece.read_text())
    for part in plan["parts"][1:]:
        part["files"] = [part["files"][0].replace("css", "js")]
    rewrite(piece, parts=plan["parts"])
    play(piece, sketch=True)
    assert (piece.parent / "final.css").read_text() == "hero"
    change(piece, "hero", "red")
    (piece.parent / "talk.mp4").write_text("of the loser")
    step = play(piece, better="old", sketch=True, changed="all", why="Red")["next"]
    assert (piece.parent / "final.css").read_text() == "hero" and "talk.mp4" in step["before_anything_else"]


def test_a_label_that_says_something_else_is_a_mistake(piece):
    """ "7 of 10 absent a year" stood on a slide. They had come, but had not borrowed anything."""
    rewrite(piece, brief="7 of 10 had not borrowed anything for a year")
    with pytest.raises(ValueError, match="'numbers'. Give it to 3 agents"):
        play(piece)
    answers = json.loads((piece.parent / "answers-1.json").read_text())
    assert "7 of 10 had not" in (piece.parent / "packet-1/numbers/NOTE.txt").read_text()
    label = {
        "at": [1, 0.4, 0.6],
        "label": "7 of 10 absent",
        "claims": "They were away.",
        "request": "7 of 10",
        "same": "no",
    }
    fine = {"at": [1, 0.8, 0.6], "label": "7 of 10", "same": "yes"}
    answers += [
        {"packet": "numbers", "numbers": [label, fine]},
        {"packet": "numbers", "numbers": [fine]},
        {"packet": "numbers"},
    ]
    (piece.parent / "answers-1.json").write_text(json.dumps(answers))
    step = goldfish.judge(piece, piece.parent / "answers-1.json")["next"]
    assert [one["at"] for one in step["mistakes"]] == [[1, 0.4, 0.6]] and "They were away" in step["mistakes"][0][
        "what"
    ]


def test_a_rough_sketch_is_not_read_label_by_label(piece):
    rewrite(piece, brief="7 of 10 had not borrowed anything for a year")
    play(piece, sketch=True)
    assert not (piece.parent / "packet-1/numbers").exists()


def answers_of_gemini(monkeypatch, *steps) -> list[int]:
    """A Gemini that takes one step after the other for each call: an error, or an answer."""
    calls: list[int] = []

    def urlopen(request, timeout):
        step = steps[min(len(calls), len(steps) - 1)]
        calls.append(timeout)
        if isinstance(step, Exception):
            raise step
        return io.BytesIO(json.dumps({"candidates": [{"content": {"parts": [{"text": json.dumps(step)}]}}]}).encode())

    monkeypatch.setenv("GEMINI_API_KEY", "none")
    monkeypatch.setattr(goldfish.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(goldfish.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(goldfish, "ThreadPoolExecutor", lambda many: ThreadPoolExecutor(1))
    return calls


def test_one_slow_critic_does_not_lose_the_round(monkeypatch):
    """A single answer took more than two minutes, and twice all the others were thrown away with it."""
    slow = TimeoutError("The read operation timed out")
    calls = answers_of_gemini(monkeypatch, slow, {"it_tells": "again"}, slow, slow, {"it_tells": "the third"})
    found = goldfish._ask_gemini([([], "note")], 3, "critic")
    assert [one["it_tells"] for one in found] == ["again", "the third"] and len(calls) == 5


def test_nobody_answers_and_the_reason_is_told(monkeypatch):
    calls = answers_of_gemini(monkeypatch, TimeoutError("The read operation timed out"))
    with pytest.raises(RuntimeError, match="Too few readers .* timed out"):
        goldfish._ask_gemini([([], "note")], 1, "critic")
    assert len(calls) == 2


def test_a_refused_key_is_not_tried_again(monkeypatch):
    refused = urllib.error.HTTPError("https://example.com", 403, "no", Message(), io.BytesIO(b"the key is wrong"))
    calls = answers_of_gemini(monkeypatch, refused)
    with pytest.raises(RuntimeError, match="403: the key is wrong"):
        goldfish._ask_gemini([([], "note")], 1, "critic")
    assert len(calls) == 1


def test_proofreaders_try_what_it_promises_and_nobody_guesses_a_cause(piece):
    play(piece, sketch=True)
    note = (piece.parent / "packet-1/proof/NOTE.txt").read_text()
    assert "step by step" in note and "a cause or a guess" in note
    facts = dare._facts_note("Show it", "a,b\n1,2")
    assert "do not name a cause" in facts and "just that difference" in facts


def test_a_file_that_the_losing_rival_deleted_comes_back(piece):
    rewrite(piece, shared=["look/frame.css"])
    (piece.parent / "look").mkdir()
    (piece.parent / "look/frame.css").write_text("frame")
    play(piece)
    shutil.rmtree(piece.parent / "look")
    rewrite(piece, shared=[])
    change(piece, "crowd", "red")
    result = play(piece, better="old", changed="all", why="Without a frame")
    assert "look/frame.css" in result["put_back"] and (piece.parent / "look/frame.css").read_text() == "frame"


def test_a_part_that_was_cut_by_mistake_comes_back_with_its_file(piece):
    play(piece)
    parts = json.loads(piece.read_text())["parts"]
    rewrite(piece, parts=[part for part in parts if part["name"] != "second"])
    (piece.parent / "second.css").unlink()
    Image.new("RGB", (60, 40), "gray").save(piece.parent / "view.png")
    result = play(piece, cut=True, why="The second one", story="misses")
    assert not result["kept"] and (piece.parent / "second.css").read_text() == "second"
    assert [part["name"] for part in json.loads(piece.read_text())["parts"]] == ["hero", "second", "crowd"]


def test_two_sketches_of_a_film_are_made_in_two_ways(piece):
    """Two runs drew two films as flat shapes in code, and the user found the video made from them hardly impressive."""
    rewrite(piece, medium="film")
    with pytest.raises(ValueError, match="made: How is the main part made"):
        play(piece, sketch=True)
    rewrite(piece, made="painted")
    with pytest.raises(ValueError, match="'painted' does not begin with one of drawn"):
        play(piece, sketch=True)
    rewrite(piece, made="Drawn: the line breaks")
    assert "in another way" in play(piece, sketch=True)["next"]["do"]
    change(piece, "crowd", "red")
    with pytest.raises(ValueError, match="Both sketches are drawn"):
        play(piece, sketch=True, changed="all", why="Another", number=2)
    shutil.rmtree(piece.parent / "packet-2", ignore_errors=True)
    rewrite(piece, made="lit, the shadow arrives before the hero")
    assert not play(piece, sketch=True, changed="all", why="Another", better="old", friend=("no", "yes"))["kept"]
    assert json.loads(piece.read_text())["made"].startswith("Drawn")


def test_a_way_that_the_user_asked_for_stays(piece):
    rewrite(piece, medium="film", made="drawn")
    play(piece, sketch=True)
    change(piece, "crowd", "red")
    rewrite(piece, made="drawn, as asked")
    assert play(piece, sketch=True, changed="all", why="Another")["kept"]


@pytest.mark.parametrize("mode", ["all", "crowd", "cut", "fix"])
def test_rejection_removes_only_files_owned_by_the_other_version(piece, mode):
    play(piece)
    before = json.loads(piece.read_text())
    original = {name: (piece.parent / name).read_bytes() for name in goldfish._files(before)}
    addition = piece.parent / "rival/extra.css"
    addition.parent.mkdir()
    addition.write_text("rival")
    (piece.parent / "rival/notes.txt").write_text("unregistered work")
    parts = json.loads(json.dumps(before["parts"]))
    parts[-1]["files"].append("rival/extra.css")
    rewrite(piece, parts=parts)
    change(piece, "crowd", "red")
    ask = {mode: True} if mode in ("cut", "fix") else {"changed": mode}
    result = play(piece, better="old", closer="old", why="Try it", **ask)

    assert not result["kept"]
    assert not addition.exists()
    assert result["removed"] == ["rival/extra.css"]
    assert json.loads(piece.read_text())["parts"] == before["parts"]
    assert all((piece.parent / name).read_bytes() == data for name, data in original.items())
    assert (piece.parent / "rival/notes.txt").read_text() == "unregistered work"
    assert (piece.parent / ".piece/2/rival/extra.css").read_text() == "rival"
    assert (piece.parent / "packet-2/1/A_1.png").is_file()


def test_a_rejected_plugin_cannot_break_the_next_glob_build(piece):
    plugins = piece.parent / "plugins"
    plugins.mkdir()
    (plugins / "base.py").write_text("value = 1\n")
    rewrite(piece, shared=["frame.css", "plugins/base.py"])

    def build():
        return subprocess.run(
            [
                sys.executable,
                "-c",
                "from pathlib import Path\nfor p in Path('plugins').glob('*.py'): compile(p.read_text(), str(p), 'exec')",
            ],
            cwd=piece.parent,
            capture_output=True,
            text=True,
        )

    assert build().returncode == 0
    play(piece)
    (plugins / "rejected.py").write_text("this cannot compile !!!")
    rewrite(piece, shared=["frame.css", "plugins/base.py", "plugins/rejected.py"])
    change(piece, "crowd", "red")
    assert build().returncode != 0
    assert not play(piece, better="old", changed="all", why="Plugin experiment")["kept"]
    built = build()
    assert built.returncode == 0, built.stderr


def test_renamed_deliverables_and_views_follow_the_selected_version_in_both_directions(piece):
    play(piece)
    old = json.loads(piece.read_text())
    rival = piece.parent / "rival.png"
    Image.new("RGB", (60, 40), "red").save(rival)
    change(piece, "crowd", "red")
    rewrite(piece, deliver=["rival.png"], views=["rival.png"], does="too-much")
    result = play(piece, better="old", changed="all", why="Another output")
    assert not result["kept"]
    restored = json.loads(piece.read_text())
    assert (restored["deliver"], restored["views"], restored["does"]) == (old["deliver"], old["views"], old["does"])
    assert not rival.exists()

    accepted = goldfish.judge(piece, piece.parent / "answers-2.json", closer="new")
    assert accepted["kept"] and rival.is_file()
    assert json.loads(piece.read_text())["deliver"] == ["rival.png"]
    assert not (piece.parent / "view.png").exists()
    assert not goldfish.judge(piece, piece.parent / "answers-2.json", closer="old")["kept"]
    assert (piece.parent / "view.png").is_file() and not rival.exists()


def test_rejudging_the_same_decision_preserves_newer_files_and_edits(piece):
    play(piece)
    change(piece, "crowd", "red")
    rewrite(piece, shared=["frame.css", "extra.css"])
    (piece.parent / "extra.css").write_text("rival")
    assert not play(piece, better="old", changed="all", why="Another")["kept"]
    change(piece, "crowd", "blue")
    (piece.parent / "extra.css").write_text("newer work")
    result = goldfish.judge(piece, piece.parent / "answers-2.json", story="fits")
    assert not result["kept"] and "removed" not in result and "put_back" not in result
    assert (piece.parent / "crowd.css").read_text() == "blue"
    assert (piece.parent / "extra.css").read_text() == "newer work"


def test_incomplete_answers_do_not_start_rolling_back(piece):
    play(piece)
    change(piece, "crowd", "red")
    goldfish.ask_goldfish(piece, piece.parent / "packet-2", changed="all", why="Another")
    before = {file: file.read_bytes() for file in piece.parent.rglob("*") if file.is_file()}
    answers = piece.parent / "incomplete.json"
    answers.write_text("[]")
    with pytest.raises(ValueError, match="no answers"):
        goldfish.judge(piece, answers)
    assert all(file.read_bytes() == content for file, content in before.items())


def test_a_missing_archive_stops_recovery_before_removing_working_files(piece, monkeypatch):
    play(piece)
    change(piece, "crowd", "red")
    (piece.parent / "extra.css").write_text("rival")
    rewrite(piece, shared=["frame.css", "extra.css"])
    goldfish.ask_goldfish(piece, piece.parent / "packet-2", changed="all", why="Another")
    (piece.parent / ".piece/1/hero.css").unlink()
    before = {name: (piece.parent / name).read_bytes() for name in goldfish._files(json.loads(piece.read_text()))}
    # Reuse the ordinary offline answer writer for the pending round.
    monkeypatch.setattr(goldfish, "ask_goldfish", lambda *args, **kwargs: None)
    with pytest.raises(ValueError, match="Cannot restore round 1.*hero.css"):
        play(piece, number=2, better="old", changed="all", why="Another")
    assert all((piece.parent / name).read_bytes() == data for name, data in before.items())


@pytest.mark.parametrize("name", ["extra.css", "crowd.css"])
def test_a_later_edit_stops_a_reversal_before_any_working_file_changes(piece, name):
    play(piece)
    change(piece, "crowd", "red")
    (piece.parent / "extra.css").write_text("rival")
    rewrite(piece, shared=["frame.css", "extra.css"])
    assert play(piece, changed="all", why="Another")["kept"]
    (piece.parent / name).write_text("newer work")
    before = {file: file.read_bytes() for file in piece.parent.glob("*.css")}
    with pytest.raises(ValueError, match="newer work"):
        goldfish.judge(piece, piece.parent / "answers-2.json", closer="old")
    assert all(file.read_bytes() == data for file, data in before.items())
    assert json.loads(piece.read_text())["rounds"][-1]["kept"]


@pytest.mark.parametrize("name", ["piece.json", ".piece/1/hero.css", ".piece/rounds.json"])
def test_the_loop_cannot_treat_its_plan_or_archive_as_rival_files(piece, name):
    play(piece)
    change(piece, "crowd", "red")
    rewrite(piece, shared=[name])
    with pytest.raises(ValueError, match="working file"):
        goldfish.ask_goldfish(piece, piece.parent / "packet-2", changed="all", why="Another")
    assert (piece.parent / ".piece/1/hero.css").read_text() == "hero"
    assert not (piece.parent / ".piece/2").exists()


def test_a_deferred_sketch_output_created_after_ask_is_left_alone(piece, monkeypatch):
    rewrite(piece, deliver=["movie.mp4"])
    play(piece, sketch=True)
    change(piece, "crowd", "red")
    goldfish.ask_goldfish(piece, piece.parent / "packet-2", sketch=True, changed="all", why="Another")
    (piece.parent / "movie.mp4").write_text("finished after ask")
    monkeypatch.setattr(goldfish, "ask_goldfish", lambda *args, **kwargs: None)
    assert not play(piece, number=2, better="old")["kept"]
    assert (piece.parent / "movie.mp4").read_text() == "finished after ask"


def test_old_rounds_without_a_file_manifest_still_restore_and_remove_declared_additions(piece):
    play(piece)
    record = piece.parent / ".piece/rounds.json"
    rounds = json.loads(record.read_text())
    rounds[0].pop("files", None)
    for key in ("deliver", "does", "keep"):
        rounds[0]["plan"].pop(key, None)
    record.write_text(json.dumps(rounds))
    change(piece, "crowd", "red")
    (piece.parent / "extra.css").write_text("rival")
    rewrite(piece, shared=["frame.css", "extra.css"])
    assert not play(piece, better="old", changed="all", why="Another")["kept"]
    assert not (piece.parent / "extra.css").exists()
    assert (piece.parent / "crowd.css").read_text() == "crowd"


def test_originality_never_overrides_losing_the_first_look(piece):
    play(piece)
    change(piece, "crowd", "red")
    result = play(piece, better="new", friend=("yes", "no"), new=(CROWD, SECOND), changed="all", why="Bolder")
    assert not result["kept"] and "Fewer of them look at the right thing" in result["reason"]


@pytest.mark.parametrize("medium", goldfish.FREE)
def test_the_second_sketch_requires_another_declared_way_before_a_packet_is_written(piece, medium):
    rewrite(piece, medium=medium, made="drawn")
    play(piece, sketch=True)
    change(piece, "crowd", "red")
    with pytest.raises(ValueError, match="Both sketches are drawn"):
        goldfish.ask_goldfish(piece, piece.parent / "packet-2", sketch=True, changed="all", why="Another")
    assert not (piece.parent / "packet-2").exists()
    assert len(json.loads(piece.read_text())["rounds"]) == 1
