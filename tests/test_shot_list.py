"""The shot list: it stops a picture that was left to habit before it costs money, and counts habits after it."""

import json
import re
from pathlib import Path

import dstack_studio
import pytest

from dstack_commands import cli, shots
from dstack_commands.kit import KIT

EXAMPLES = Path(cli.__file__).resolve().parents[3] / "examples"


@pytest.fixture(autouse=True)
def nobodys_taste(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.chdir(tmp_path)


def plan(tmp_path, change=None) -> Path:
    data = json.loads((EXAMPLES / "shots.json").read_text(encoding="utf-8"))
    if change:
        change(data["shots"])
    path = tmp_path / "shots.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def fields(result) -> set[tuple[str, str]]:
    return {(problem["shot"], problem["field"]) for problem in result["problems"]}


def test_an_empty_list_fails_on_every_question(tmp_path):
    shots.start_shots("new/shots.json", ["pride", "relief"])
    result = shots.check_shots("new/shots.json")
    assert not result["ok"]
    assert fields(result) == {(name, field) for name in ("pride", "relief") for field in shots.QUESTIONS}


def test_start_never_replaces_a_list(tmp_path):
    path = plan(tmp_path)
    before = path.read_bytes()
    with pytest.raises(ValueError, match="exists already"):
        shots.start_shots(path, ["pride"])
    assert path.read_bytes() == before


def test_watching_somebody_have_the_feeling_needs_a_reason(tmp_path):
    path = plan(tmp_path, lambda rows: rows[0].update(who_feels="in_frame"))
    assert fields(shots.check_shots(path)) == {("gate", "why_watch")}
    path = plan(tmp_path, lambda rows: rows[0].update(who_feels="in_frame", why_watch="He does not know it yet."))
    assert shots.check_shots(path)["ok"]


@pytest.mark.parametrize(
    ("prompt", "named"), [("A mother full of Pride.", True), ("A mother beside a prideful lion.", False)]
)
def test_a_prompt_must_not_name_the_subject(prompt, named, tmp_path):
    result = shots.check_shots(plan(tmp_path, lambda rows: rows[0].update(prompt=prompt)))
    assert fields(result) == ({("gate", "prompt")} if named else set())


def test_two_subjects_must_not_share_a_place_but_rivals_may(tmp_path):
    def same_place(rows):
        rows[1]["place"] = rows[0]["place"].upper()

    assert fields(shots.check_shots(plan(tmp_path, same_place))) == {("keys", "place")}

    def rivals(rows):
        same_place(rows)
        rows[1]["subject"] = "pride"

    assert shots.check_shots(plan(tmp_path, rivals))["ok"]


def test_shoot_refuses_a_list_that_is_not_ready_and_spends_nothing(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(dstack_studio, "shoot_plate", lambda *a, **k: pytest.fail("it went on to the model"))
    path = plan(tmp_path, lambda rows: rows[1].update(light=""))
    assert cli.main(["shoot", "--shot", f"{path}#gate", "--out", "a.png", "--backend", "gemini"]) == 2
    out = capsys.readouterr()
    assert "keys, light" in out.out + out.err


def test_shoot_sends_the_prompt_of_the_row_as_it_stands(tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr(dstack_studio, "shoot_plate", lambda prompt, *a, **k: sent.append(prompt) or {"ok": True})
    path = plan(tmp_path)
    assert cli.main(["shoot", "--shot", f"{path}#keys", "--out", "a.png"]) == 0
    assert sent == [json.loads(path.read_text(encoding="utf-8"))["shots"][1]["prompt"]]


def rivals_made_like(way, **child):
    def change(rows):
        for row in rows:
            row.update(subject="pride", way=way)
        rows[1].update(child)

    return change


def test_rivals_are_made_in_different_ways_and_children_may_keep_theirs(tmp_path):
    """Twelve of twelve rows once said "eye level", and every rival was the same photograph of another thing."""
    result = shots.check_shots(plan(tmp_path, rivals_made_like("straight-down")))
    assert fields(result) == {("keys", "way")}
    assert shots.check_shots(plan(tmp_path, rivals_made_like("straight-down", parent="gate")))["ok"]


@pytest.mark.parametrize("way", ["cinematic", "own:", "own: "])
def test_a_way_is_in_the_kit_or_says_what_it_does(way, tmp_path):
    result = shots.check_shots(plan(tmp_path, lambda rows: rows[0].update(way=way)))
    assert fields(result) == {("gate", "way")}


@pytest.mark.parametrize("words", ["f/2.8", "1/15s", "ISO 200", "85mm lens", "A 35 mm wide lens"])
def test_a_setting_is_not_an_instruction(words, tmp_path):
    result = shots.check_shots(plan(tmp_path, lambda rows: rows[0].update(prompt=f"A child. {words}.")))
    assert fields(result) == {("gate", "prompt")}


def test_a_way_of_your_own_is_no_way_around_that(tmp_path):
    """ "own: 85mm selective focus" passed, because only "85mm lens" was looked for."""
    result = shots.check_shots(plan(tmp_path, lambda rows: rows[0].update(way="own: 85mm selective focus")))
    assert fields(result) == {("gate", "way")}


def test_the_words_of_the_way_are_sent_with_the_prompt(tmp_path):
    path = plan(tmp_path, lambda rows: rows[0].update(way="straight-down"))
    prompt, refs = shots.shot_prompt(f"{path}#gate")
    assert prompt.endswith(KIT["straight-down"].say) and refs == []
    prompt, _ = shots.shot_prompt(f"{plan(tmp_path)}#gate")
    assert prompt.endswith("Everything above the knees is soft.") and "own:" not in prompt


def test_the_words_of_the_kit_pass_its_own_rule():
    for name, way in KIT.items():
        assert not shots._SETTINGS.search(way.say), name


def test_a_guide_goes_along_as_the_composition(tmp_path):
    path = plan(tmp_path, lambda rows: rows[0].update(guide="study/light_guide.png"))
    with pytest.raises(ValueError, match="does not exist"):
        shots.shot_prompt(f"{path}#gate")
    (tmp_path / "study").mkdir()
    (tmp_path / "study" / "light_guide.png").touch()
    prompt, refs = shots.shot_prompt(f"{path}#gate")
    assert refs == [f"composition:{tmp_path / 'study' / 'light_guide.png'}"] and "gray blocks" in prompt


@pytest.mark.parametrize("spec", ["shots.json", "#gate", "shots.json#"])
def test_shot_says_how_it_is_written(spec, tmp_path):
    plan(tmp_path)
    with pytest.raises(ValueError, match="shots.json#kitchen"):
        shots.shot_prompt(spec)


PLACES = ("subway", "kitchen", "porch", "bakery", "office")


def test_a_habit_that_nobody_named_is_found(tmp_path):
    """Hands in five of six drafts passed every rule there was, because no rule had thought of them."""
    seen = {letter: ["Viewer's hands", place] for letter, place in zip("ABCDE", PLACES, strict=True)} | {
        "F": ["window"]
    }
    path = tmp_path / "seen.json"
    path.write_text(json.dumps(seen), encoding="utf-8")
    result = shots.find_repeats(path)
    assert not result["ok"]
    assert result["repeats"] == [{"seen": "viewer's hands", "in": list("ABCDE")}]
    assert shots.find_repeats(path, ["viewer's hands"])["ok"]


# What a real reader wrote about six drafts. No two notes are the same, and "none" is not something it saw.
READER = {
    "X": [
        "viewer body: none",
        "gaze: woman looking down at book, neighbor looking off-frame right",
        "angle: seated eye-level, straight-on",
        "light: even fluorescent interior light and diffuse window daylight",
    ],
    "Y": [
        "viewer body: none",
        "gaze: driver facing forward, pedestrians looking ahead",
        "angle: seated eye-level, diagonal forward-right",
        "light: shaded car interior and bright outdoor daylight",
    ],
    "Z": [
        "viewer body: none",
        "gaze: woman looking off-frame right",
        "angle: seated slightly low-angle, three-quarter",
        "light: even fluorescent interior light",
    ],
    "W": [
        "viewer body: none",
        "gaze: woman looking toward child with eyes shut laughing, child looking down at feet",
        "angle: standing slightly high-angle, straight-on",
        "light: bright direct afternoon sunlight and porch shade",
    ],
    "V": [
        "viewer body: none",
        "gaze: no people",
        "angle: standing eye-level, straight-on through doorway",
        "light: soft indirect daylight from side window",
    ],
    "U": [
        "viewer body: none",
        "gaze: center woman looking directly at camera, neighbors looking down",
        "angle: seated eye-level, straight-on",
        "light: dappled outdoor daylight under tree canopy",
    ],
}


def test_the_notes_of_a_real_reader_are_understood(tmp_path):
    """Whole notes were compared, so "straight-on" was missed and "viewer body: none" was called a habit."""
    path = tmp_path / "seen.json"
    path.write_text(json.dumps(READER), encoding="utf-8")
    found = {repeat["seen"]: repeat["in"] for repeat in shots.find_repeats(path)["repeats"]}
    assert found["straight-on"] == ["X", "W", "V", "U"]
    assert found["eye-level"] == ["X", "Y", "V", "U"]
    assert "daylight" in found
    assert not any("viewer" in seen or "none" in seen for seen in found)


def test_twice_is_no_habit_and_two_pictures_are_too_few(tmp_path):
    path = tmp_path / "seen.json"
    path.write_text(json.dumps({"A": ["rain", "rain", "rain"], "B": ["rain"], "C": ["sun"]}), encoding="utf-8")
    assert shots.find_repeats(path)["ok"]
    path.write_text(json.dumps({"A": ["rain"], "B": ["rain"]}), encoding="utf-8")
    with pytest.raises(ValueError, match="at least 3"):
        shots.find_repeats(path)


def test_the_newest_words_of_the_user_are_read(tmp_path):
    """Only the first four lines were used, so the latest reaction, often the most useful one, was dropped."""
    lines = [f"- Rejected number {n}, because it was staged." for n in range(9)]
    (tmp_path / "TASTE.md").write_text("# Taste\n\n" + "\n".join(lines) + "\n", encoding="utf-8")
    assert "number 8" in dstack_studio.compile_personal_taste_block()
    assert len(shots.check_shots(plan(tmp_path))["taste"]) == 9


def test_no_taste_is_said_and_not_made_up(tmp_path):
    result = shots.check_shots(plan(tmp_path))
    assert result["taste"] is None and "No TASTE.md" in result["taste_note"]


def test_the_guide_asks_the_reader_for_what_repeats_reads(tmp_path):
    guide = (EXAMPLES.parent / "references" / "pictures.md").read_text(encoding="utf-8")
    shown = re.search(r"as JSON: (\{.*\})", guide)
    assert shown
    assert all(isinstance(tags, list) for tags in json.loads(shown[1]).values())
