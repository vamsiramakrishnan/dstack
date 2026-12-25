"""Find an idea that is worth a risk, before anything is built.

Critics can only repair the idea that a piece has. In a test, 48 of 48 answers to the first ideas of a model said "seen
often", and none would tell a friend about it. When those ideas were ruled out, and the form had to do what the subject
does, 19 of 96 would. Each idea that somebody loved also had a strong reason against it. So a majority never finds one:
here a few who love it are enough. There are two vetoes: it no longer does its job, or it is only a costume.

No single way to look for ideas suits everything. Asked for forms that fill the whole view, a model gave 18 ideas for a
film about a shop that closes, and all of them were close-ups of things: 24 of 24 votes said that they leave one cold.
Ideas that started with a person got all the votes for what stays with you. For a poster it was the other way round, and
what the reader can do with it won. So three makers start from three places, and the critics compare what they find.

Two things came out of a chart that no critic wanted, 0 of 8. All 18 ideas for it were ordinary charts, and critics who
have to compare still take the best of them. So an idea has to have something in it that more than half
of them have never met in one of its kind. Neighbors who take back their spare keys, a fish that looks up at the ice, and
a leak that is listed as a thirteenth school got 4 of 4. Heat maps, ledgers and stamped cards got 0 to 2. If no such idea
is left, dstack looks once more. The makers are not told: asked for such a thing, they drew burning fuses and batons. And a new chart needs something new to say, not a new shape. Facts that nobody had asked
about, worked out from the table, took the votes for what stays with you from 6 to 11 of 36, and from 4 to 13 with
another table. For a film, a page and a talk the same step did harm (18 to 0), so only data gets it.
"""

from __future__ import annotations

import json
import random
from collections import Counter
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from .goldfish import DEFAULT_CRITIC, _ask_gemini

STEPS = ("taken", "facts", "ideas", "ratings", "before")
MOST_DATA = 200_000  # characters. A longer table has to be added up first
STARTS = (
    "Start with somebody, not with a thing. Who is touched by this, and what do they lose, gain or do, in one small moment "
    "that you could have seen yourself? What happens to that person is what the form does. A material, a mechanism or a "
    "pattern that nobody misses or touches leaves people cold, however clever it is. The person need not be visible: what "
    "they left can show them. Look for somebody ordinary, with humor, pride or a habit, and not for pity: the poor widow and "
    "the tired worker are first ideas too.",
    "Start with the one who will see it, in the place where they see it. What can they do with it, or what does it do to "
    "them, so that the message has happened to them when they look away? They finish it, find it, get it wrong first, wait "
    "for it, or use it.",
    "Start with what the subject itself does. What moves, runs out, breaks, waits, hides or adds up in it? The form does "
    "exactly that, so that people go through it instead of reading about it. Then ask who feels it, and let that show.",
)
_JSON = "\nAnswer with this JSON and nothing else: "


def _first_note(brief: str) -> str:
    return (
        f'Somebody asks you: "{brief}"\nDo not make it. Say what you would make: the one idea that carries it, and '
        f'what one sees, in at most 40 words.{_JSON}{{"idea": "..."}}'
    )


def _facts_note(brief: str, data: str) -> str:
    return (
        f'Somebody asks: "{brief}"\nHere is the data:\n{data}\n'
        "Do not think of a form yet. First write down the main finding, in one sentence. Then look for facts that are in "
        "the data and that nobody asked about. Work each one out, with its numbers:\n"
        "- What is the main finding as large, as long or as many as, among the things in the data itself?\n"
        "- How much is it more or less than one would expect, and which whole thing in the data is just that difference as "
        "large as?\n"
        "- What is the same where one would expect a difference, or different where one would expect the same?\n"
        "- What is it for one person, one day or one piece?\n- Where does it turn round, begin or stop?\n"
        "- What should be there and is not?\n- What does it add up to, or take away from somebody else?\n"
        "The data says how much, where and when. It does not say why, so do not name a cause.\n"
        "Check each one twice, and leave out what everybody would say first. Keep the 5 that surprise you most, each in at "
        f'most 30 words.{_JSON}{{"main": "...", "facts": ["..."]}}'
    )


def _dare_note(brief: str, taken: Sequence[str], start: str) -> str:
    return (
        f'Somebody asks: "{brief}"\nThese ideas are taken. They are what everybody makes:\n'
        + "\n".join(f"- {idea}" for idea in taken)
        + f"\nFind 6 ideas that are none of these and no cousins of them.\n{start}\n"
        "Test each one: say its message without the form. If nothing is lost, the form is only a costume: a talk that "
        "looks like an index card, a story printed as a receipt, a chart drawn as a ledger, the facts written on a jacket "
        "or a box. Throw it away. With a real idea the message is gone when the form is gone.\nEach one also\n"
        "- breaks one rule that every careful maker of such a thing keeps, because the idea needs it: not a rule of "
        'decoration, but one that would make a colleague say "you cannot do that";\n'
        "- is the whole piece in every view, and tells every fact itself. A headline, a text column, a panel or a footer "
        "beside it means that it is too small. If it can tell only one of the facts, throw it away;\n"
        "- decides all the rest, so that a maker could derive color, lettering, words and order from it;\n"
        "- is understood at first sight by somebody who passes by, gives the people it is for what they need, with every "
        "fact true and readable, and can be made with what was asked for.\n"
        "who: whom it is about or who uses it, and what they lose, gain or do, in at most 20 words. idea: what one sees and "
        "what happens, in at most 45 plain words. carries: how the form tells each fact or step that was given, one by one, "
        "in at most 60 words. breaks: the rule."
        f'{_JSON}{{"ideas": [{{"who": "...", "idea": "...", "carries": "...", "breaks": "..."}}]}}'
    )


def _rate_note(brief: str, ideas: Sequence[tuple[int, str]]) -> str:
    return (
        f'Somebody asked: "{brief}"\nThese are plans for it. You are hard to impress and not easily moved, and you '
        "have seen a lot of work like this. Read all of them first.\n"
        + "\n".join(f"{number}. {idea}" for number, idea in ideas)
        + "\nseen: never, a few times or often. How often you have seen this idea.\n"
        "friend: yes or no. Would you describe it to a friend tomorrow?\n"
        "job: yes or no. Does it still give people what was asked for? Say no if it would need ordinary panels or text "
        "beside it to tell the facts.\n"
        "costume: yes or no. Does it only dress ordinary content up as another thing, such as a receipt, a terminal, a "
        "card index or a ledger, so that the same words would say the same without it?\n"
        "stays: compare them. Yes for at most three of all, those that would still be with you tomorrow, because they did "
        "something to you or you felt something for somebody in them. No for the others.\n"
        "cold: yes for at most three of all, those that are clever and leave you cold.\n"
        "twist: what is in it that you have never met in one of its kind, in at most 8 words. The facts, a color, a label, "
        "a highlight, a size or a mood are none: every other one has those. Write none if a stranger would call it a usual "
        "one of its kind that is well done.\n"
        "against: the strongest reason not to make it."
        f'{_JSON}{{"ratings": [{{"number": 1, "seen": "...", "friend": "...", "job": "...", "costume": "...", '
        '"stays": "...", "cold": "...", "twist": "... or none", "against": "..."}]}'
    )


def _yes(value: Any) -> bool:
    return value is True or str(value).strip().lower().startswith("yes")


def _weigh(ideas: Sequence[dict[str, Any]], ratings: Sequence[Any]) -> list[dict[str, Any]]:
    """The ideas that still do their job, by how many keep them in mind. What speaks against one is shown, not counted."""
    said: dict[int, list[dict[str, Any]]] = {}
    for critic in ratings:
        for row in critic:
            said.setdefault(int(row["number"]), []).append(row)
    found = []
    for number, idea in enumerate(ideas, start=1):
        rows = said.get(number, [])
        useful = sum(_yes(row.get("job")) for row in rows) > len(rows) / 2
        if useful and sum(_yes(row.get("costume")) for row in rows) <= len(rows) / 2:
            seen = Counter(str(row.get("seen", "")).strip().lower() for row in rows)
            found.append(
                {
                    "idea": idea["idea"],
                    "who": idea.get("who", ""),
                    "carries": idea.get("carries", ""),
                    "breaks": idea.get("breaks", ""),
                    "stays_with": sum(_yes(row.get("stays")) for row in rows),
                    "leaves_cold": sum(_yes(row.get("cold")) for row in rows),
                    "would_tell_a_friend": sum(_yes(row.get("friend")) for row in rows),
                    "never_seen": seen["never"],
                    "seen_often": seen["often"],
                    "nobody_has_met": _twists(rows),
                    "critics": len(rows),
                    "against": [str(row.get("against", "")) for row in rows][:2],
                }
            )
    return sorted(found, key=_rank)


def _worn(idea: dict[str, Any]) -> bool:
    """A usual one of its kind. To compare is not enough: something always wins, even among 18 bar charts."""
    return idea["seen_often"] * 2 >= idea["critics"] or len(idea["nobody_has_met"]) * 2 <= idea["critics"]


def _twists(rows: Sequence[dict[str, Any]]) -> list[str]:
    said = [str(row.get("twist") or "").strip() for row in rows]
    return [twist for twist in said if twist.strip(".").lower() not in ("", "no", "none", "nothing")]


def _rank(idea: dict[str, Any]) -> tuple[bool, int, int, int]:
    return _worn(idea), -idea["stays_with"], -idea["would_tell_a_friend"], -idea["never_seen"]


def _loved(weighed: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    return [idea for idea in weighed if not _worn(idea) and (idea["stays_with"] or idea["would_tell_a_friend"])]


def dare(
    path: str | Path,
    medium: str,
    brief: str,
    *,
    data: str | Path | None = None,
    backend: str = "local",
    model: str = DEFAULT_CRITIC,
) -> dict[str, Any]:
    """What everybody would make, then ideas that are not that, then who would tell a friend. One step for each call."""
    target = Path(path)
    if not brief.strip():
        raise ValueError(
            "--brief is empty. Give the whole request, with its facts, in the words of the person who asks."
        )
    if medium == "chart" and data is None:
        raise ValueError(
            "A chart needs --data <file> with the table that it is made from, as text. A new chart comes from a fact that "
            "nobody asked about, and only the table holds it."
        )
    table = _read(data) if data is not None else ""
    plan: dict[str, Any] = {"medium": medium, "brief": brief.strip(), **{step: [] for step in STEPS}}
    if target.is_file():
        old = json.loads(target.read_text(encoding="utf-8"))
        if old.get("brief") != plan["brief"]:
            raise ValueError(f"{target} holds ideas for another request. Choose another name.")
        plan |= {step: old.get(step) or [] for step in STEPS}

    def save() -> None:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    def ask(notes: Sequence[str]) -> list[dict[str, Any]]:
        with ThreadPoolExecutor(len(notes)) as pool:
            return [
                answer for some in pool.map(lambda note: _ask_gemini([([], note)], 1, model), notes) for answer in some
            ]

    def hunts() -> list[str]:
        """One note for each start. What the first hunt found is taken too, if that did not get anywhere."""
        known = plan["brief"]
        if plan["facts"]:
            known += " Facts that nobody asked about, worked out from the data: " + " ".join(map(str, plan["facts"]))
        tried = [idea["idea"] for hunt in plan["before"] for idea in hunt["ideas"]]
        return [_dare_note(known, plan["taken"] + tried, start) for start in STARTS]

    def rate(mixed: bool) -> str:
        order = [
            (number, " ".join(str(idea.get(key) or "") for key in ("idea", "carries")).strip())
            for number, idea in enumerate(plan["ideas"], start=1)
        ]
        # each critic reads them in another order, because the first ones look better
        return _rate_note(plan["brief"], random.sample(order, len(order)) if mixed else order)

    while True:
        if backend == "gemini":
            if not plan["taken"]:
                plan["taken"] = [
                    str(answer["idea"]) for answer in ask([_first_note(plan["brief"])] * 4) if answer.get("idea")
                ]
                save()
            if table and not plan["facts"]:
                plan["facts"] = [
                    fact for answer in ask([_facts_note(plan["brief"], table)]) for fact in answer.get("facts") or ()
                ]
                save()
            if not plan["ideas"]:
                plan["ideas"] = [
                    idea for answer in ask(hunts()) for idea in answer.get("ideas") or () if idea.get("idea")
                ]
                save()
            if not plan["ratings"]:
                notes = [rate(mixed=True) for _ in range(4)]
                plan["ratings"] = [answer["ratings"] for answer in ask(notes) if answer.get("ratings")]
                save()
        else:
            save()
            result = {"ok": True, "path": str(target)}
            again = f"Then run this command again. Keep {target} as it is otherwise."
            if not plan["taken"]:
                how = "Give 'note' to four new agents. Put their ideas, as a list of texts, into 'taken'. " + again
                return result | {"note": _first_note(plan["brief"]), "next": how}
            if table and not plan["facts"]:
                how = "Give 'note' to a new agent. Put its 'facts', as a list of texts, into 'facts'. " + again
                return result | {"note": _facts_note(plan["brief"], table), "next": how}
            if not plan["ideas"]:
                how = "Give each of the 'notes' to a new agent of its own. Put all their ideas into 'ideas'. " + again
                if plan["before"]:
                    how = "The critics know the good ones already, or none stays. So look once more. " + how
                return result | {"notes": hunts(), "next": how}
            if not plan["ratings"]:
                how = "Give 'note' to four new agents. Put the list 'ratings' of each one into 'ratings'. " + again
                return result | {"note": rate(mixed=False), "next": how}
        weighed = _weigh(plan["ideas"], plan["ratings"])
        if _loved(weighed) or plan["before"]:
            break
        plan["before"] = [{"ideas": plan["ideas"], "ratings": plan["ratings"]}]
        plan["ideas"], plan["ratings"] = [], []

    for hunt in plan["before"]:
        weighed = sorted(weighed + _weigh(hunt["ideas"], hunt["ratings"]), key=_rank)
    loved = _loved(weighed)
    start = "" if loved else "No idea is both new to them and one that stays. Take the best as a start and go further. "
    if plan["facts"]:
        start += "Work out each number in 'facts' yourself before you use it. "
    return {
        "ok": True,
        "path": str(target),
        "everybody_makes": plan["taken"],
        **({"facts": plan["facts"]} if plan["facts"] else {}),
        "worth_the_risk": (loved or weighed)[:4],
        "next": start
        + "Choose two that differ in what happens, not in how they look. If the user is there, let them choose. Otherwise "
        "take those that you would be sorry to lose, not those with the weakest reason against them. That reason is the "
        "price: answer it by how you make the piece, and never by making the idea smaller. Sketch both, roughly and with "
        "every view, before you finish either: write the first one into the plan as 'idea', and its rule as 'breaks', and run "
        "'loop ask --sketch'. In a sketch the idea already is the whole piece, and tells every fact as 'carries' says.",
    }


def _read(file: str | Path) -> str:
    try:
        text = Path(file).read_text(encoding="utf-8-sig").strip()
    except UnicodeDecodeError:
        raise ValueError(f"{file} is not text. Save the table as CSV first.") from None
    if not text:
        raise ValueError(f"{file} is empty.")
    if len(text) > MOST_DATA:
        raise ValueError(
            f"{file} has {len(text)} characters, and a reader takes {MOST_DATA}. Add it up first, by month or by place."
        )
    return text
