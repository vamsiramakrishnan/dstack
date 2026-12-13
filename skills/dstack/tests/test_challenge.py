"""Exercise blind comparisons with real rendered pixels, including repeated calls after reveal."""

import json
import sys
from pathlib import Path

import pytest
from PIL import Image, PngImagePlugin

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from dstack_commands import challenge as c

QUESTION = "How much does the water weigh?"
CHANGE = "Bring the number closer to the subject."


@pytest.fixture
def pair(tmp_path):
    for role, color in (("a", "blue"), ("b", "orange")):
        info = PngImagePlugin.PngInfo()
        info.add_text("Author", "Studio Secret")
        Image.new("RGB", (90, 120), color).save(tmp_path / f"{role}.png", pnginfo=info)
    return tmp_path


def make(p, question=QUESTION, **kwargs):
    return c.challenge(p, [p / "a.png"], [p / "b.png"], question=question, change=CHANGE, mode="read", **kwargs)


def vote(result, choices=("B", "B"), blocked="none"):
    for d, choice in zip(result["packets"], choices):
        packet = Path(d)
        # Identify the orange image through its pixels, without seeing the private key.
        b = "X" if Image.open(packet / "X-1.png").getpixel((1, 1))[0] else "Y"
        a = "Y" if b == "X" else "X"
        labels = {"A": a, "B": b}
        (packet / "reply.json").write_text(
            json.dumps(
                {
                    "packet": packet.name,
                    "prefer": labels.get(choice, choice),
                    "frame": 1,
                    "first": {"X": "the title", "Y": "the sky"},
                    "moment": "I found the title above the cloud.",
                    "rescue": "Keep the short title.",
                    "revise": "Move the number closer.",
                    "blocked": labels.get(blocked, blocked),
                    "reason": "I could read the mass.",
                }
            )
        )


def test_packets_are_blind_and_reversed(pair):
    result = make(pair)
    one, two = map(Path, result["packets"])
    assert (one / "X-1.png").read_bytes() == (two / "Y-1.png").read_bytes()
    assert (one / "Y-1.png").read_bytes() == (two / "X-1.png").read_bytes()
    for d in (one, two):
        for f in d.iterdir():
            for term in (b"Studio Secret", CHANGE.encode(), str(pair).encode(), b"a.png", b"b.png"):
                assert term not in f.read_bytes()
    assert QUESTION in (one / "readme.txt").read_text()
    with pytest.raises(ValueError, match="neutral"):
        make(pair, "Is the Gemini version better?")


@pytest.mark.parametrize(
    "votes,blocked,expected,split",
    [
        (("B", "B"), "none", "KEEP", False),
        (("A", "A"), "none", "REVERT", False),
        (("tie", "tie"), "none", "TUNE", False),
        (("B", "A"), "none", "TUNE", True),
        (("B", "tie"), "none", "TUNE", True),
        (("B", "B"), "B", "REVERT", False),
        (("B", "B"), "both", "REVERT", False),
        (("B", "B"), "A", "KEEP", False),
    ],
)
def test_only_consistent_preference_can_advance(pair, votes, blocked, expected, split):
    match = make(pair)
    vote(match, votes, blocked)
    verdict = c.verdict(pair, match["challenge"])
    assert verdict["decision"] == expected
    assert verdict["ok"] is (expected == "KEEP")
    assert verdict["order_disagreement"] is split
    if blocked == "both":
        assert verdict["baseline_blocked"] and "Neither" in verdict["next"]
    assert c.recall(pair, "read") == []


def test_missing_swapped_mutated_votes_and_changed_proofs(pair):
    result = make(pair)
    token = result["challenge"]
    one, two = map(Path, result["packets"])
    vote(result, ("B",))
    with pytest.raises(FileNotFoundError):
        c.verdict(pair, token)
    (two / "reply.json").write_bytes((one / "reply.json").read_bytes())
    with pytest.raises(ValueError, match="Invalid response"):
        c.verdict(pair, token)
    vote(result)
    assert c.verdict(pair, token)["ok"]
    vote(result, ("A", "A"))
    with pytest.raises(ValueError, match="after unblinding"):
        c.verdict(pair, token)
    (two / "X-1.png").write_bytes(b"another image")
    with pytest.raises(ValueError, match="Reviewer material"):
        c.verdict(pair, token)
    (pair / "b.png").write_bytes((pair / "a.png").read_bytes())
    with pytest.raises(ValueError, match="Source views"):
        c.verdict(pair, token)
    with pytest.raises(ValueError, match="Identical"):
        make(pair)
    Image.new("RGB", (60, 40)).save(pair / "b.png")
    with pytest.raises(ValueError, match="viewport"):
        make(pair)


def test_unavailable_final_and_wrong_approved_proof_cannot_teach(pair, monkeypatch):
    match = make(pair)
    vote(match)
    token = match["challenge"]
    args = dict(adopt="Keep quantities beside their subject.", user_words="Use it throughout this project.")
    with pytest.raises(ValueError, match="user-words"):
        c.verdict(pair, token, adopt="Please")
    assert not c.verdict(pair, token, **args)["ok"]
    status = dict(
        state="CONVERGED",
        ok=True,
        log_torn=False,
        stale_render=False,
        stale_spec=False,
        render_missing=False,
        rounds=[dict(png_sha256=c._hash(c.loop._sanitised(pair / "a.png")))],
        human_gate=dict(spec=dict(approved=True)),
    )
    monkeypatch.setattr(c.loop, "review_status", lambda *a, **kw: (status, 0))
    assert not c.verdict(pair, token, **args)["ok"]
    status["rounds"][0]["png_sha256"] = c._hash(c.loop._sanitised(pair / "b.png"))
    for missing in ("stale_spec", "stale_render", "render_missing", "log_torn"):
        status[missing] = True
        assert not c.verdict(pair, token, **args)["ok"]
        status[missing] = False
    assert not c.recall(pair, "read")
    assert c.verdict(pair, token, **args)["ok"]
    assert c.verdict(pair, token, **args)["ok"]
    assert c.recall(pair, "read") == [args["adopt"]]
    assert c.recall(pair, "operate") == []
    other = pair / "other"
    other.mkdir()
    assert c.recall(other, "read") == []


def test_pitch_recall_is_explicit_and_keeps_verbatim_approval_private(pair, monkeypatch, capsys):
    import dstack_cli
    import dstack_gemini

    rule = "Keep units beside the total."
    words = "Private note"
    c._adopt(pair, "read", "id", "main", rule, words)

    def pitch(*args):
        dstack_cli.main(["pitch-worlds", "How much liquid water does a cloud hold?", *args])
        out = capsys.readouterr().out
        assert words not in out
        return json.loads(out)

    assert "project_rules" not in pitch("--mode", "read")
    assert "project_rules" not in pitch("--mode", "operate", "--project", str(pair))
    assert pitch("--mode", "read", "--project", str(pair))["project_rules"] == [rule]
    seen = []

    def author(*args, **kw):
        seen.append((args, kw))
        return None, {}

    monkeypatch.setattr(dstack_gemini, "author_directions", author)
    pitch("--mode", "read", "--project", str(pair), "--gemini-model", "mock")
    assert seen[0][1]["rules"] == [rule] and words not in str(seen)
