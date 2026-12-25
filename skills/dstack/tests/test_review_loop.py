"""The review loop: blind comparisons stay blind, no input is dropped without a word, and each fix is provable."""

from __future__ import annotations

import base64
import io
import json
import re
import shlex
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

SKILL = Path(__file__).resolve().parents[1]
SCRIPTS = SKILL / "scripts"
CLI = SCRIPTS / "dstack_cli.py"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from dstack_commands import cli  # noqa: E402
from dstack_commands.blind import blind_pack, grade_ab  # noqa: E402
from dstack_commands.comp_sheet import comp_sheet  # noqa: E402
from dstack_commands.critique import lint_critique  # noqa: E402
from dstack_commands.review_ledger import (  # noqa: E402
    check_structural_redesign,
    ledger_add_finding,
    ledger_build_acceptance_pack,
    ledger_init,
    ledger_record_revision,
    ledger_status,
    ledger_verify_finding,
)
from dstack_commands.review_sheet import build_review_sheet  # noqa: E402
from dstack_commands.rooms import listen_room, motion_pair  # noqa: E402


def dstack(*args: str, cwd: Path) -> tuple[int, dict]:
    run = subprocess.run([sys.executable, str(CLI), *args], cwd=cwd, capture_output=True, text=True, timeout=60)
    return run.returncode, json.loads(run.stdout or run.stderr)


def picture(path: Path, color: str, box: tuple[int, int, int, int] = (20, 20, 120, 80), size=(400, 300)) -> Path:
    image = Image.new("RGB", size, "#f4f0e8")
    ImageDraw.Draw(image).rectangle(box, fill=color)
    image.save(path)
    return path


@pytest.fixture
def pair(tmp_path: Path) -> tuple[Path, Path]:
    before = picture(tmp_path / "before.png", "#1b1a17", (60, 220, 340, 280))
    after = picture(tmp_path / "after.png", "#b23a24", (220, 20, 380, 120))
    return before, after


def closed_ledger(tmp_path: Path, pair, *, author: str | None, reviewer: str | None, bbox=None) -> Path:
    before, after = pair
    ledger = tmp_path / "ledger.json"
    ledger_init(ledger, brief="Show why the invoice is blocked", require_structural_redesign=False)
    ledger_add_finding(
        ledger, impact="required", observation="Total is low", criterion="Total is read first", bbox=bbox
    )
    ledger_record_revision(ledger, summary="Moved the total", fixes=["F01"], author=author)
    ledger_verify_finding(
        ledger, finding_id="F01", verdict="verified_closed", evidence="The total is at the top", reviewer=reviewer
    )
    return ledger


# --- 1. A blind shuffle cannot be guessed -------------------------------------------------------------------


def _blind_runs(tmp_path: Path, pair) -> dict:
    ledger = closed_ledger(tmp_path, pair, author="maker", reviewer="checker", bbox=(0.0, 0.0, 1.0, 0.5))

    def pack(folder: Path):
        return blind_pack(pair[0], pair[1], folder), folder / "answer_key.json"

    def comp(folder: Path):
        return comp_sheet(list(pair), folder / "page.html", blind=True), folder / "answer_key.json"

    def sheet(folder: Path):
        result = build_review_sheet(folder / "s.png", images=list(pair), regions=["all:0,0,1,1"], blind=True)
        return result, folder / "answer_key.json"

    def accept(folder: Path):
        result = ledger_build_acceptance_pack(ledger, selected_image=pair[1], baseline_image=pair[0], out_dir=folder)
        return result, folder.parent / f"{folder.name}_answer_key.json"

    return {"blind-pack": pack, "comp-sheet": comp, "review-sheet": sheet, "accept-pack": accept}


@pytest.mark.parametrize("command", ["blind-pack", "comp-sheet", "review-sheet", "accept-pack"])
def test_each_blind_run_shuffles_afresh_and_only_the_key_records_it(tmp_path: Path, pair, command):
    run = _blind_runs(tmp_path, pair)[command]
    seeds, first_slot = set(), set()
    for number in range(24):
        result, key_path = run(tmp_path / f"run{number}")
        key = json.loads(key_path.read_text())
        seeds.add(key["seed"])
        first_slot.add(key["mapping"]["X"]["candidate"])
        assert '"seed"' not in json.dumps(result) and str(key["seed"]) not in json.dumps(result)
    assert len(seeds) == 24
    assert first_slot == {"A", "B"}


def test_a_given_seed_still_repeats_a_shuffle(tmp_path: Path, pair):
    for folder in ("one", "two"):
        blind_pack(pair[0], pair[1], tmp_path / folder, seed=7)
    assert (tmp_path / "one/answer_key.json").read_text().replace("one", "") == (
        tmp_path / "two/answer_key.json"
    ).read_text().replace("two", "")


def test_nothing_on_a_blind_page_names_a_candidate(tmp_path: Path):
    sources = []
    for name, color in (("redesign-final", "#b23a24"), ("original-draft", "#1b1a17")):
        path = tmp_path / f"{name}.jpg"
        Image.new("RGB", (300, 200), color).save(path, comment=f"source={name}".encode())
        sources.append(path)

    out = tmp_path / "page.html"
    result = comp_sheet(sources, out, blind=True, notes=["", ""], title="Old against new")
    page = out.read_text()

    assert not re.search("redesign|original|Old against new", page + json.dumps(result))
    for data in re.findall(r"data:image/\w+;base64,([A-Za-z0-9+/=]+)", page):
        with Image.open(io.BytesIO(base64.b64decode(data))) as embedded:
            assert "comment" not in embedded.info


@pytest.fixture
def sheet_page(browser, tmp_path: Path, pair):
    page = browser.new_page()

    def open_sheet(**options):
        out = tmp_path / "sheet.html"
        comp_sheet(list(pair), out, titles=["Ledger", "Triage"], **options)
        page.goto(out.as_uri())
        return page

    yield open_sheet
    page.close()


@pytest.mark.browser
def test_a_comparison_records_no_vote_that_nobody_made(sheet_page):
    page = sheet_page(blind=True)
    page.click("#btn-export")
    assert "Choose a version first" in page.inner_text("#status")
    assert not page.locator("#json-out").is_visible()

    page.click("[data-choose=Y]")
    with page.expect_download() as saved:
        page.click("#btn-export")
    verdict = json.loads(Path(saved.value.path()).read_text())
    assert saved.value.suggested_filename == "blind_verdict.json"
    assert (verdict["mode"], verdict["prefer"], verdict["graft"]) == ("blind", "Y", {})
    assert "--key answer_key.json" in page.inner_text("#status")
    assert "Ledger" not in page.content() and "Triage" not in page.content()


@pytest.mark.browser
def test_a_page_does_not_say_where_a_hidden_key_is(sheet_page, tmp_path: Path):
    page = sheet_page(blind=True, key_out=tmp_path / "private/secret.json")
    assert "secret" not in page.content()


@pytest.mark.browser
def test_a_blind_page_opens_its_labels_only_after_the_vote_and_only_when_asked(sheet_page):
    page = sheet_page(blind=True, reveal=True, seed=1)
    assert "Ledger" not in page.inner_text("body")
    page.select_option("#sel-prefer", "tie")
    with page.expect_download():
        page.click("#btn-export")
    assert sorted(page.locator("article h2").all_inner_texts()) in (
        ["X: Ledger", "Y: Triage"],
        ["X: Triage", "Y: Ledger"],
    )


@pytest.mark.browser
def test_a_named_comparison_puts_the_pictures_at_one_height(sheet_page):
    page = sheet_page(notes=["A long note about the first version, which needs more than one line of text", ""])
    page.locator("article h2").first.evaluate(
        "heading => { heading.textContent += ' with a much longer title '.repeat(6) }"
    )
    tops = page.locator(".plate-img").evaluate_all("images => images.map(i => i.getBoundingClientRect().top)")
    assert tops[0] == tops[1]


def test_the_selected_image_in_the_packet_carries_no_metadata(tmp_path: Path, pair):
    named = tmp_path / "round-3.jpg"
    Image.new("RGB", (400, 300), "#b23a24").save(named, comment=b"source=round-3")
    ledger = closed_ledger(tmp_path, pair, author="maker", reviewer="checker")

    ledger_build_acceptance_pack(ledger, selected_image=named, out_dir=tmp_path / "packet")

    with Image.open(tmp_path / "packet/selected_work.png") as copy:
        assert copy.info.keys() <= {"icc_profile"}


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
def test_a_blind_listening_page_names_no_file(tmp_path: Path):
    for name, level in (("zebra-take", 8000), ("walrus-take", 3000)):
        raw = tmp_path / f"{name}-raw.wav"
        with wave.open(str(raw), "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(16_000)
            out.writeframes(
                b"".join((level if i % 40 < 20 else -level).to_bytes(2, "little", signed=True) for i in range(16_000))
            )
        tag = ["-metadata", f"comment={name}", "-metadata", f"title={name}"]
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(raw), *tag, str(tmp_path / f"{name}.wav")], check=True)

    for embed in ([], ["--no-embed"]):
        code, result = dstack(
            "listen-room", "zebra-take.wav", "walrus-take.wav", "--blind", "--out", "room.html", *embed, cwd=tmp_path
        )
        assert code == 0
        page = (tmp_path / "room.html").read_text()
        media = [base64.b64decode(d) for d in re.findall(r"data:audio/[\w-]+;base64,([A-Za-z0-9+/=]+)", page)]
        media += [(tmp_path / link).read_bytes() for link in set(re.findall(r'"(room_media/[^"]+)"', page))]
        assert len(media) >= 2
        assert not re.search("zebra|walrus", page + json.dumps(result))
        assert not any(b"zebra" in data or b"walrus" in data for data in media)


def test_blind_sheets_in_one_folder_never_erase_a_key(tmp_path: Path, pair):
    (tmp_path / "answer_key.json").write_text('{"X": "from an older version"}')
    sheets = [tmp_path / name for name in ("one.html", "two.html", "two.png", "two.webp", "one.html")]
    for sheet in sheets:
        if sheet.suffix == ".html":
            comp_sheet(list(pair), sheet, blind=True)
        else:
            build_review_sheet(sheet, images=list(pair), regions=["all:0,0,1,1"], blind=True)

    keys = [json.loads(path.read_text()) for path in tmp_path.glob("*answer_key*.json")]
    assert sorted(key.get("sheet", "") for key in keys) == ["", *sorted({str(sheet) for sheet in sheets})]


def test_a_vote_is_opened_only_with_the_key_of_its_own_sheet(tmp_path: Path, pair):
    keys = [
        json.loads(Path(comp_sheet(list(pair), tmp_path / name, blind=True)["answer_key"]).read_text())
        for name in ("one.html", "two.html")
    ]
    vote = {"prefer": "X", "review_id": keys[1]["review_id"]}

    assert grade_ab(vote, keys[1])["name"] == keys[1]["X"]
    with pytest.raises(ValueError, match="one.html"):
        grade_ab(vote, keys[0])


@pytest.mark.parametrize("count", [2, 3, 6])
def test_the_version_that_was_chosen_is_named(tmp_path: Path, count):
    images = [picture(tmp_path / f"take-{n}.png", "#1b1a17") for n in range(count)]
    key = json.loads(Path(blind_pack(images=images, out_dir=tmp_path / "pack")["answer_key"]).read_text())
    letters = "XYZWVU"[:count]

    names = [grade_ab({"prefer": letter}, key)["name"] for letter in letters]
    assert sorted(names) == [image.stem for image in images]
    assert grade_ab({"prefer": "tie"}, key)["chosen"] == "tie"
    for wrong in ({"prefer": "Q"}, {"notes": "no choice"}):
        with pytest.raises(ValueError, match="choice"):
            grade_ab(wrong, key)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
@pytest.mark.browser
def test_a_vote_from_every_blind_page_can_be_opened(browser, tmp_path: Path, pair):
    clips = [tmp_path / "one.mp4", tmp_path / "two.mp4"]
    mixes = [tmp_path / "one.wav", tmp_path / "two.wav"]
    sources = ["testsrc=d=1:s=160x120:r=24", "testsrc2=d=1:s=160x120:r=24", "sine=440:d=1", "sine=880:d=1"]
    for source, path in zip(sources, clips + mixes):
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", source, str(path)], check=True)
    page = browser.new_page()
    page.add_init_script(
        "Object.defineProperty(navigator, 'clipboard', { value: { writeText: async (text) => { window.copied = text } } })"
    )
    for result, choose, copy in (
        (comp_sheet(list(pair), tmp_path / "sheet.html", blind=True), "[data-choose=Y]", "#btn-copy"),
        (motion_pair(*clips, tmp_path / "pair.html", blind=True), "[data-pick=Y]", "#btn-copy-verdict"),
        (listen_room(mixes, tmp_path / "listen.html", blind=True), "#btn-next-trk", "#btn-copy-verdict"),
    ):
        page.goto(Path(result.get("out_html") or result["html"]).as_uri())
        if choose != "#btn-next-trk":  # the listening room always plays a mix, and the vote is for that one
            page.click(copy)
            assert page.evaluate("window.copied") is None
        page.click(choose)
        page.click(copy)
        key = json.loads(Path(result["answer_key"]).read_text())
        assert grade_ab(json.loads(page.evaluate("window.copied")), key)["name"] == key["Y"]
    page.close()


# --- 2 and 3. Nothing given is dropped without a word -------------------------------------------------------


def test_review_sheet_keeps_the_answer_key_it_was_not_asked_to_place(tmp_path: Path, pair):
    code, result = dstack(
        "review-sheet", "--images", "before.png", "after.png", "--region", "all:0,0,1,1", "--blind",
        "--out", "out/sheet.png", cwd=tmp_path,
    )  # fmt: skip

    assert code == 0
    assert Path(result["answer_key_path"]) == tmp_path / "out/answer_key.json"
    (tmp_path / "verdict.json").write_text('{"prefer": "tie"}')
    code, graded = dstack("grade-ab", "--verdict", "verdict.json", "--key", "out/answer_key.json", cwd=tmp_path)
    assert (code, graded["chosen"]) == (0, "tie")


def test_accept_pack_compares_whole_images_when_no_finding_has_a_box(tmp_path: Path, pair):
    ledger = closed_ledger(tmp_path, pair, author="maker", reviewer="checker")
    other_size = picture(tmp_path / "small.png", "#1b1a17", size=(320, 240))

    for baseline in (pair[0], other_size):
        result = ledger_build_acceptance_pack(
            ledger, selected_image=pair[1], baseline_image=baseline, out_dir=tmp_path / "packet"
        )
        assert result["ok"] is True
        assert result["evidence_sheet"]["row_count"] == 1
        assert Path(result["evidence_sheet"]["pages"][0]).is_file()
    assert "differ in size" in " ".join(result["unused"])

    with pytest.raises(FileNotFoundError, match="Baseline image not found"):
        ledger_build_acceptance_pack(
            ledger, selected_image=pair[1], baseline_image=tmp_path / "gone.png", out_dir=tmp_path / "packet"
        )


@pytest.mark.parametrize(
    ("command", "flag"),
    [
        ("review-ledger status ledger.json --brief x", "--brief"),
        ("review-ledger revise ledger.json --summary x --axis hierarchy", "--axis"),
        (
            "review-ledger verify ledger.json --id F01 --verdict still_open --evidence still-too-low --image gone.png",
            "--image",
        ),
        ("comp-sheet before.png after.png --out c.html --seed 3", "seed"),
        ("comp-sheet before.png after.png --out c.html --key-out k.json", "k.json"),
        ("comp-sheet before.png after.png --out c.html --blind --title New", "--title"),
        ("review-sheet --images before.png after.png --region a:0,0,1,1 --out s.png --seed 3", "seed"),
        ("edit-study --seed pacing-and-story --out p.json --workers 3", "--workers"),
    ],
)
def test_an_unused_input_is_reported(tmp_path: Path, pair, command, flag):
    closed_ledger(tmp_path, pair, author="maker", reviewer="checker")

    code, result = dstack(*shlex.split(command), cwd=tmp_path)

    assert code == 0, result
    assert flag in " ".join(result.get("unused", []) + result.get("warnings", []))


@pytest.mark.parametrize(
    ("command", "flag"),
    [
        ("blind-pack before.png after.png pack --labels one,two --label-a mine", "--label-a"),
        ("review-sheet --images before.png after.png --region a:0,0,1,1 --out s.png --key-out k.json", "--key-out"),
        ("review-sheet --row a before.png after.png --labels one two --pad-px 4 --out s.png", "--pad-px"),
        ("workbench init piece --dag-export poster --image before.png", "Remove --image"),
    ],
)
def test_an_input_that_cannot_be_used_is_an_error(tmp_path: Path, pair, command, flag):
    code, result = dstack(*shlex.split(command), cwd=tmp_path)

    assert code == 2
    assert flag in result["error"]


def test_starting_a_ledger_again_says_what_was_replaced(tmp_path: Path, pair):
    ledger = closed_ledger(tmp_path, pair, author="maker", reviewer="checker")

    again = ledger_init(ledger, brief="A new brief")

    assert "1 findings" in again["warnings"][0]


def test_the_packet_never_holds_its_own_answer_key(tmp_path: Path, pair):
    ledger = closed_ledger(tmp_path, pair, author="maker", reviewer="checker")
    packet = tmp_path / "packet"
    packet.mkdir()

    code, result = dstack(
        "review-ledger", "accept-pack", str(ledger), "--image", str(pair[1]), "--baseline-image", str(pair[0]),
        "--out-dir", ".", cwd=packet,
    )  # fmt: skip

    assert code == 0, result
    assert sorted(path.name for path in packet.iterdir()) == [
        "acceptance_packet.md",
        "evidence_sheet.png",
        "selected_work.png",
    ]
    assert (tmp_path / "packet_answer_key.json").is_file()


def test_the_packet_shows_the_work_in_every_state_given(tmp_path: Path, pair):
    ledger = closed_ledger(tmp_path, pair, author="maker", reviewer="checker")
    offline = picture(tmp_path / "round-2-offline.png", "#999")
    make = ("review-ledger", "accept-pack", str(ledger), "--out-dir", str(tmp_path / "packet"), "--image", str(pair[1]))

    code, result = dstack(*make, str(offline), cwd=tmp_path)

    assert code == 0, result
    mine = [tmp_path / "packet" / name for name in ("selected_works.png", "selected_work_dark.png", "evidence_sheet_a.png")]
    for path in mine:
        path.write_text("The packet did not make this")
    text = Path(result["acceptance_brief"]).read_text()
    assert "`selected_work.png`, `selected_work_2.png`" in text and "round-2" not in text
    assert Image.open(tmp_path / "packet/selected_work_2.png").getpixel((5, 5)) == Image.open(offline).getpixel((5, 5))

    code, result = dstack(*make, cwd=tmp_path)  # one picture now, so the second one must not stay behind

    assert code == 0 and "more_images" not in result
    assert not (tmp_path / "packet/selected_work_2.png").exists()
    assert all(path.exists() for path in mine)


@pytest.mark.parametrize("given_as", ["the work", "the baseline", "the image before the redesign", "that image, with a baseline"])
def test_an_image_from_the_packet_that_is_replaced_is_refused_and_kept(tmp_path: Path, pair, given_as):
    """It would be lost, or replaced first and then compared with itself."""
    ledger = closed_ledger(tmp_path, pair, author="maker", reviewer="checker")
    make = ("review-ledger", "accept-pack", str(ledger), "--out-dir", str(tmp_path / "my packet"), "--image")
    assert dstack(*make, str(pair[0]), cwd=tmp_path)[0] == 0
    earlier = tmp_path / "my packet/selected_work.png"
    kept = earlier.read_bytes()
    if "image" in given_as:
        ledger_record_revision(
            ledger,
            summary="New layout",
            structural_redesign=True,
            structural_axis="hierarchy",
            before_structure="Six equal cards",
            after_structure="One headline over a quiet table",
            from_image=earlier,
        )
    inputs = {
        "the work": [str(earlier)],
        "the baseline": [str(pair[1]), "--baseline-image", str(earlier)],
        "that image, with a baseline": [str(pair[1]), "--baseline-image", str(pair[0])],
    }

    code, result = dstack(*make, *inputs.get(given_as, [str(pair[1])]), cwd=tmp_path)

    assert code == 2, result
    assert result["error"].endswith(f"--out-dir {shlex.quote(str(tmp_path / 'my packet-2'))}")
    assert earlier.read_bytes() == kept


def test_a_withdrawn_finding_is_not_asked_about_again(tmp_path: Path, pair):
    ledger = closed_ledger(tmp_path, pair, author="maker", reviewer="checker")
    ledger_add_finding(
        ledger, impact="required", observation="Red is loud", criterion="Red is quieter", bbox=(0, 0, 1, 0.5)
    )
    ledger_verify_finding(ledger, finding_id="F02", verdict="withdrawn", evidence="The brief asks for this red")

    result = ledger_build_acceptance_pack(
        ledger, selected_image=pair[1], baseline_image=pair[0], out_dir=tmp_path / "packet"
    )

    assert result["criteria_count"] == 1
    assert "Red is quieter" not in Path(result["acceptance_brief"]).read_text()


@pytest.mark.parametrize("box", ["10,10,200,50", "0,0,390,120", "0.1,0.1,0,0.5", "1,0,0.5,0.5"])
def test_a_box_outside_the_image_is_refused_when_it_is_recorded(tmp_path: Path, pair, box):
    closed_ledger(tmp_path, pair, author="maker", reviewer="checker")
    saved = (tmp_path / "ledger.json").read_text()

    add = f"review-ledger add ledger.json --observation Low --criterion High --bbox {box}"
    code, result = dstack(*add.split(), cwd=tmp_path)

    assert code == 2 and "from 0 to 1" in result["error"]
    assert (tmp_path / "ledger.json").read_text() == saved


def test_a_photo_is_turned_the_way_its_camera_says(tmp_path: Path):
    photos = []
    for name, color in (("before", "#1b1a17"), ("after", "#b23a24")):
        photo = Image.open(picture(tmp_path / f"{name}.png", color))
        photo.getexif()[0x0112] = 6  # the camera was held upright
        photo.save(tmp_path / f"{name}.jpg", exif=photo.getexif())
        photos.append(tmp_path / f"{name}.jpg")
    ledger = closed_ledger(tmp_path, photos, author="maker", reviewer="checker", bbox=(0, 0, 1, 0.5))

    packet = ledger_build_acceptance_pack(
        ledger, selected_image=photos[1], baseline_image=photos[0], out_dir=tmp_path / "packet"
    )
    comp_sheet(photos, tmp_path / "sheet.html")

    assert "unused" not in packet
    assert "<b>300 × 400</b>" in (tmp_path / "sheet.html").read_text()


def test_two_versions_never_share_a_name(tmp_path: Path):
    files = []
    for folder in ("v1", "v2"):
        (tmp_path / folder).mkdir()
        files.append(picture(tmp_path / folder / "hero.png", "#1b1a17"))

    comp_sheet(files, tmp_path / "sheet.html")

    assert re.findall('data-choose="(.*?)"', (tmp_path / "sheet.html").read_text()) == ["v1/hero", "v2/hero"]
    with pytest.raises(ValueError, match="both called 'Hero'.*--titles"):
        comp_sheet(files, tmp_path / "sheet.html", titles=["Hero", "Hero"])


def test_a_brief_can_be_text_or_a_file_but_never_a_file_name(tmp_path: Path):
    (tmp_path / "brief.md").write_text("Show why the invoice is blocked\n")

    for brief in ("brief.md", "Show why the invoice is blocked"):
        code, started = dstack("review-ledger", "init", "ledger.json", "--brief", brief, cwd=tmp_path)
        assert code == 0 and "structural redesign" in " ".join(started["before_acceptance"])
        assert json.loads((tmp_path / "ledger.json").read_text())["brief"] == "Show why the invoice is blocked"
    code, result = dstack("review-ledger", "init", "ledger.json", "--brief", "breif.md", cwd=tmp_path)
    assert code == 2 and "breif.md" in result["error"]


# --- 4. Each action has its own options ---------------------------------------------------------------------

ACTIONS = {
    "review-ledger": {
        "init": ["--brief"],
        "add": ["--observation", "--criterion"],
        "revise": ["--summary"],
        "verify": ["--id", "--verdict", "--evidence"],
        "status": [],
        "accept-pack": ["--image", "--out-dir"],
    },
    "workbench": {
        "init": [],
        "inspect": [],
        "render": [],
        "patch": ["--file"],
        "note": ["--x", "--y", "--text"],
        "feedback": [],
        "handled": ["--ids", "--version"],
        "serve": [],
        "export-html": ["--to"],
        "export": ["--version", "--to"],
    },
}


def _action_parser(command: str, action: str):
    def choices(parser):
        return next(a.choices for a in parser._actions if isinstance(a.choices, dict))

    return choices(choices(cli.build_parser())[command])[action]


@pytest.mark.parametrize(("command", "action"), [(c, a) for c, actions in ACTIONS.items() for a in actions])
def test_an_action_help_shows_its_own_options_and_an_example(command, action):
    parser = _action_parser(command, action)
    text = parser.format_help()
    required = [o.option_strings[0] for o in parser._actions if o.required and o.option_strings]

    assert required == ACTIONS[command][action]
    assert f"example:\n  dstack_cli.py {command} {action} " in text
    assert len(text) < 2_000
    assert command != "review-ledger" or action == "init" or "--brief" not in text


def test_the_review_ledger_examples_run_in_order(tmp_path: Path, pair):
    shutil.copy(pair[0], tmp_path / "a.png")
    shutil.copy(pair[1], tmp_path / "b.png")
    for action in ACTIONS["review-ledger"]:
        example = _action_parser("review-ledger", action).epilog.split("\n", 1)[1]
        code, result = dstack(*shlex.split(example)[1:], cwd=tmp_path)
        assert code == 0 and result["ok"] is True, (action, result)


def test_the_workbench_examples_run_in_order(tmp_path: Path):
    picture(tmp_path / "poster.png", "#1b1a17")
    (tmp_path / "patch.json").write_text('{"expectedRevision": 2, "params": {}}')
    for action in ACTIONS["workbench"]:
        if action in ("serve", "patch"):  # one never ends; the other needs a parameter file of its own
            continue
        example = _action_parser("workbench", action).epilog.split("\n", 1)[1]
        code, result = dstack(*shlex.split(example)[1:], cwd=tmp_path)
        assert code == 0 and result["ok"] is True, (action, result)


@pytest.mark.parametrize(
    "command",
    [
        "review-ledger --brief x --constraint one init l.json --constraint two",
        "review-ledger --constraint=one --constraint two init --brief x l.json",
        "review-ledger init --brief x --constraint one l.json --constraint two",
    ],
)
def test_options_still_work_on_either_side_of_the_action(tmp_path: Path, command):
    code, result = dstack(*shlex.split(command), cwd=tmp_path)

    assert code == 0, result
    ledger = json.loads((tmp_path / "l.json").read_text())
    assert (ledger["brief"], ledger["constraints"]) == ("x", ["one", "two"])


# --- 5. Wide crops are stacked ------------------------------------------------------------------------------


def test_two_full_width_crops_are_stacked_instead_of_refused(tmp_path: Path):
    a = picture(tmp_path / "a.png", "#1b1a17", size=(1440, 900))
    b = picture(tmp_path / "b.png", "#b23a24", size=(1440, 900))

    result = build_review_sheet(
        tmp_path / "s.png", images=[a, b], regions=["hero:0,0,1,0.4"], blind=True, diff_strip=True
    )

    assert result["stacked_regions"] == ["hero"]
    sizes = [Image.open(page).size for page in result["pages"]]
    assert all(width <= 1800 and height <= 1800 for width, height in sizes)
    assert all(width >= 1440 for width, _ in sizes)  # not scaled down


def test_a_single_crop_that_cannot_fit_says_what_max_side_to_set(tmp_path: Path):
    wide = picture(tmp_path / "wide.png", "#1b1a17", size=(2000, 300))
    with pytest.raises(ValueError, match="--max-side to 2020") as error:
        build_review_sheet(tmp_path / "s.png", images=[wide, wide], regions=["all:0,0,1,1"], labels=["a", "b"])
    assert "full size" in str(error.value)
    build_review_sheet(
        tmp_path / "s.png", images=[wide, wide], regions=["all:0,0,1,1"], labels=["a", "b"], max_side=2020
    )


# --- 6. A critique needs something a person can check -------------------------------------------------------

EMPTY_PRAISE = [
    "This one is better and works well.",
    "The design feels clean and modern. Overall it is a strong improvement.",
    "Great hierarchy and a really pleasing rhythm. I would ship it.",
    "Candidate X is more cohesive; the energy is just right.",
    "Looks off. Something about the composition doesn't sit well with me.",
    "The new version is a huge step up. Everything flows naturally and the brand comes through.",
    "I prefer Y. It has a nicer overall feel and better balance than X.",
    "Solid work. The layout is more refined and the typography is much improved.",
    "The headline is better. The photo works well with the text now.",
    "On the other hand, version 2 is stronger than option 1. 10/10, 100% better.",
    "Without a doubt the best one. No notes. CODE: K7PQ",
]

OBSERVATIONS = [
    "At 390px the total sits 40px below the fold.",
    "The headline overlaps the photo.",
    "The 'Pay now' button is cut off on the phone screen.",
    "The chart has no legend, so I cannot tell which series is which.",
    "Caption text is light gray on white and unreadable.",
    "There are four different type sizes in the header card.",
    "The logo touches the top edge while every other element keeps a wide margin.",
    "X truncates the invoice number; Y shows it in full.",
    "The accent #E4A862 is used for both the link and the warning.",
    "The icons in the sidebar are not aligned with their labels.",
    "The y-axis starts at 40, which exaggerates the drop.",
    "The kettle handle merges into the dark counter.",
    "Her left eye is hidden by the lamp.",
    "Two columns in X against one in Y.",
    "Everything is good, but the price is too small to read on a phone.",
    "Steam from the spout is invisible against the white wall.",
]


@pytest.mark.parametrize("critique", EMPTY_PRAISE)
def test_praise_without_a_fact_fails_and_names_the_sentence(critique):
    result = lint_critique(critique, unslop=True)

    assert result["ok"] is False
    assert result["missing_evidence"]["support"][0]["sentence"] in critique


@pytest.mark.parametrize("critique", OBSERVATIONS)
def test_an_observation_passes(critique):
    assert "missing_evidence" not in lint_critique(critique)


def test_one_observation_supports_a_verdict(tmp_path: Path):
    code, result = dstack("lint-critique", "--unslop", "--text", "This one is better and works well.", cwd=tmp_path)
    assert code == 1 and "size, a position" in result["missing_evidence"]["fix"]

    code, _ = dstack(
        "lint-critique", "--unslop", "--text", "Y is better. The total is at the top of the page.", cwd=tmp_path
    )
    assert code == 0


# --- 7. The redesign gate says what it measured and what it was told ----------------------------------------


def test_the_gate_keeps_declared_and_measured_apart(pair):
    told = check_structural_redesign("One centred column", "Total beside the items", "layout_grid")
    assert told["measured"] is None and "Nothing was measured" in told["note"]

    measured = check_structural_redesign(
        "One centred column", "Total beside the items", "layout_grid", before_image=pair[0], after_image=pair[1]
    )
    assert measured["declared"]["after"] == "Total beside the items"
    assert measured["measured"]["changed_pct"] > 3
    assert "not that its structure did" in measured["note"]


@pytest.mark.parametrize(
    ("before", "after", "passes"),
    [
        ("A centred column of invoice lines", "A larger, softer centred column of invoice lines", False),
        ("Line items stacked in one centred column", "Line items stacked in one side column", True),
        ("The total sits under the line items", "The total sits above the line items", True),
        ("Photo frames the headline", "Headline frames the photo", True),
        (
            "Header, supplier, line items, tax, totals and notes all run down one column",
            "Header, supplier, line items, tax, totals and notes all run down two column",
            True,
        ),
    ],
)
def test_the_text_check_rejects_only_tuning(before, after, passes):
    assert check_structural_redesign(before, after, "layout_grid")["ok"] is passes


def test_images_of_different_sizes_are_measured_over_the_shared_area(tmp_path: Path):
    before = picture(tmp_path / "before.png", "#1b1a17", size=(400, 300))
    after = picture(tmp_path / "after.png", "#b23a24", (0, 0, 399, 200), size=(400, 500))

    result = check_structural_redesign(
        "One column", "Two columns", "layout_grid", before_image=before, after_image=after
    )

    assert result["ok"] is True
    assert result["measured"]["compared_size"] == [400, 300]


def test_pixel_diff_shows_the_change_on_a_page_that_grew(tmp_path: Path):
    before = picture(tmp_path / "before.png", "#1b1a17", size=(400, 300))
    after = picture(tmp_path / "after.png", "#b23a24", (0, 0, 399, 200), size=(400, 500))
    heat = tmp_path / "heat.png"

    code, result = dstack(
        "pixel-diff", str(before), str(after), "--expect-change", "--out-heatmap", str(heat), cwd=tmp_path
    )

    assert code == 0, result
    assert "before 400x300, after 400x500" in result["warnings"][0]
    assert result["changed_pixel_pct"] > 0 and Image.open(heat).size == (400, 300)

    code, result = dstack("pixel-diff", str(before), str(after), "--max-changed-pct", "100", cwd=tmp_path)

    assert code == 1
    assert [v["rule"] for v in result["violations"]] == ["T0-parity-dimensions"]


def test_a_longer_page_with_the_same_top_counts_as_a_change(tmp_path: Path):
    before = picture(tmp_path / "before.png", "#1b1a17", (0, 0, 9, 9), size=(400, 300))
    after = picture(tmp_path / "after.png", "#1b1a17", (0, 0, 9, 9), size=(400, 500))

    assert dstack("pixel-diff", str(before), str(after), "--expect-change", cwd=tmp_path)[0] == 0
    assert dstack("pixel-diff", str(before), str(before), "--expect-change", cwd=tmp_path)[0] == 1


def test_the_studio_reports_how_much_a_stage_changed(tmp_path: Path):
    import dstack_studio

    black, white = (picture(tmp_path / f"{ink}.png", ink, (0, 0, 399, 299), size=(400, 300)) for ink in ("black", "white"))

    assert dstack_studio._summarize_pixel_diff(black, white)["changed_pct"] == 100


def study_ledger(tmp_path: Path) -> Path:
    ledger = tmp_path / "my ledger.json"
    ledger_init(ledger, brief="Show why the invoice is blocked")
    return ledger


def redesign(ledger: Path, pair) -> None:
    ledger_record_revision(
        ledger,
        summary="Total moved",
        structural_redesign=True,
        structural_axis="hierarchy",
        before_structure="Line items lead the page",
        after_structure="The total leads the page",
        from_image=str(pair[0]),
        to_image=str(pair[1]),
    )


def test_the_packet_asks_the_reviewer_about_the_axis_without_saying_which_is_which(tmp_path: Path, pair):
    ledger = study_ledger(tmp_path)
    redesign(ledger, pair)

    result = ledger_build_acceptance_pack(ledger, selected_image=pair[1], out_dir=tmp_path / "packet")

    packet = Path(result["acceptance_brief"]).read_text()
    assert result["ok"] is True and result["axis_check"]["asked"] is True
    assert "Do CANDIDATE X and CANDIDATE Y differ in hierarchy" in packet
    assert result["evidence_sheet"]["row_count"] == 1
    assert not re.search(r"before|after|Line items lead|The total leads", packet)


def test_a_blocked_gate_names_the_command_that_satisfies_it(tmp_path: Path, pair):
    ledger = study_ledger(tmp_path)

    code, blocked = dstack(
        "review-ledger", "accept-pack", ledger.name, "--image", "after.png", "--out-dir", "packet", cwd=tmp_path
    )

    assert code == 1
    command = blocked["next"]["record_the_redesign"]
    assert command in blocked["error"] and "--no-structural-redesign" in blocked["error"]
    for placeholder, value in (
        ('"WHAT CHANGED"', '"Total moved"'),
        ("AXIS", "hierarchy"),
        ('"THE OLD STRUCTURE"', '"Line items lead"'),
        ('"THE NEW STRUCTURE"', '"The total leads"'),
        ("BEFORE.png", "before.png"),
        ("AFTER.png", "after.png"),
    ):
        command = command.replace(placeholder, value)
    code, result = dstack(*shlex.split(command)[1:], cwd=tmp_path)
    assert code == 0, result
    assert ledger_status(ledger)["ready_for_acceptance"] is True


def test_the_redesign_gate_can_be_waived_at_acceptance(tmp_path: Path, pair):
    ledger = study_ledger(tmp_path)

    result = ledger_build_acceptance_pack(
        ledger, selected_image=pair[1], out_dir=tmp_path / "packet", waive_redesign=True
    )

    assert result["ok"] is True and result["redesign_waived"] is True
    assert ledger_status(ledger)["redesign_waived"] is True


# --- 8. Who checked is on the record ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("author", "reviewer", "doubt"),
    [
        ("maker", "checker", None),
        ("Sam", "sam", "sam both revised and verified it"),
        ("maker", None, "no reviewer was named"),
        (None, "checker", "no author was named"),
    ],
)
def test_status_and_packet_say_when_no_second_person_checked(tmp_path: Path, pair, author, reviewer, doubt):
    ledger = closed_ledger(tmp_path, pair, author=author, reviewer=reviewer)

    status = ledger_status(ledger)
    result = ledger_build_acceptance_pack(ledger, selected_image=pair[1], out_dir=tmp_path / "packet")
    packet = Path(result["acceptance_brief"]).read_text()

    assert status["ready_for_acceptance"] is True  # recorded, not blocked
    assert status["independence"]["ok"] is result["independence"]["ok"] is (doubt is None)
    assert doubt is None or doubt in status["independence"]["findings"][0]
    assert ("No second person has signed off on these items: F01" in packet) is (doubt is not None)


# --- 10. The written loop runs ------------------------------------------------------------------------------

LOOP_DOCS = [SKILL / "references" / name for name in ("evolution-loop.md", "review-ledger.md")]


@pytest.mark.parametrize("doc", LOOP_DOCS, ids=lambda doc: doc.stem)
def test_the_loop_names_only_real_commands_and_no_host_tools(doc):
    text = doc.read_text(encoding="utf-8")
    commands = {command["name"] for group in cli.describe() for command in group["commands"]}

    assert len(text.encode()) < 25_000
    assert not re.search(r"view_file|invoke_subagent|/swarm|Antigravity|blind-lint", text)
    named = set(re.findall(r'(?:dstack_cli\.py|"\$DSTACK") ([a-z][a-z-]*)', text))
    named |= {span.split()[0] for span in re.findall(r"`([a-z]+-[a-z-]+(?: [^`]*)?)`", text)}
    styles = {"swiss-editorial", "braun-instrument", "tufte-analytical", "tactile-atlas", "cut-paper-cinema"}
    assert named - styles <= commands
