"""Find an idea that is worth a risk, before anything is built.

Critics can only repair the idea that a piece has. In a test, 48 of 48 answers to the first ideas of a model said "seen
often", and none would tell a friend about it. When those ideas were ruled out, and the form had to do what the subject
does, 19 of 96 would. Each idea that somebody loved also had a strong reason against it. So a majority never finds one:
here a few who love it are enough. There are two vetoes: it no longer does its job, or it is only a costume.

No single way to look for ideas suits everything. Asked for forms that fill the whole view, a model gave 18 ideas for a
film about a shop that closes, and all of them were close-ups of things: 24 of 24 votes said that they leave one cold.
Ideas that started with a person got all the votes for what stays with you. For a poster it was the other way round, and
what the reader can do with it won. So three makers start from three places, and the critics compare what they find.
"""

from __future__ import annotations

import json
import random
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from .goldfish import DEFAULT_CRITIC, _ask_gemini

STEPS = ("taken", "ideas", "ratings")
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
        "against: the strongest reason not to make it."
        f'{_JSON}{{"ratings": [{{"number": 1, "seen": "...", "friend": "...", "job": "...", "costume": "...", '
        '"stays": "...", "cold": "...", "against": "..."}]}'
    )


def _yes(value: Any) -> bool:
    return value is True or str(value).strip().lower().startswith("yes")


def _weigh(plan: dict[str, Any]) -> list[dict[str, Any]]:
    """The ideas that still do their job, by how many keep them in mind. What speaks against one is shown, not counted."""
    said: dict[int, list[dict[str, Any]]] = {}
    for critic in plan["ratings"]:
        for row in critic:
            said.setdefault(int(row["number"]), []).append(row)
    found = []
    for number, idea in enumerate(plan["ideas"], start=1):
        rows = said.get(number, [])
        useful = sum(_yes(row.get("job")) for row in rows) > len(rows) / 2
        if useful and sum(_yes(row.get("costume")) for row in rows) <= len(rows) / 2:
            found.append(
                {
                    "idea": idea["idea"],
                    "who": idea.get("who", ""),
                    "carries": idea.get("carries", ""),
                    "breaks": idea.get("breaks", ""),
                    "stays_with": sum(_yes(row.get("stays")) for row in rows),
                    "leaves_cold": sum(_yes(row.get("cold")) for row in rows),
                    "would_tell_a_friend": sum(_yes(row.get("friend")) for row in rows),
                    "never_seen": sum(str(row.get("seen", "")).strip().lower() == "never" for row in rows),
                    "critics": len(rows),
                    "against": [str(row.get("against", "")) for row in rows][:2],
                }
            )
    return sorted(found, key=lambda idea: (-idea["stays_with"], -idea["would_tell_a_friend"], -idea["never_seen"]))


def dare(
    path: str | Path, medium: str, brief: str, *, backend: str = "local", model: str = DEFAULT_CRITIC
) -> dict[str, Any]:
    """What everybody would make, then ideas that are not that, then who would tell a friend. One step for each call."""
    target = Path(path)
    if not brief.strip():
        raise ValueError(
            "--brief is empty. Give the whole request, with its facts, in the words of the person who asks."
        )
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

    def numbered() -> list[tuple[int, str]]:
        return [
            (number, " ".join(str(idea.get(key) or "") for key in ("idea", "carries")).strip())
            for number, idea in enumerate(plan["ideas"], start=1)
        ]

    order = numbered()
    if backend == "gemini":
        if not plan["taken"]:
            plan["taken"] = [
                str(answer["idea"]) for answer in ask([_first_note(plan["brief"])] * 4) if answer.get("idea")
            ]
            save()
        if not plan["ideas"]:
            found = ask([_dare_note(plan["brief"], plan["taken"], start) for start in STARTS])
            plan["ideas"] = [idea for answer in found for idea in answer.get("ideas") or () if idea.get("idea")]
            save()
            order = numbered()
        if not plan["ratings"]:  # each critic reads them in another order, because the first ones look better
            notes = [_rate_note(plan["brief"], random.sample(order, len(order))) for _ in range(4)]
            plan["ratings"] = [answer["ratings"] for answer in ask(notes) if answer.get("ratings")]
            save()
    else:
        save()
        again = f"Then run this command again. Keep {target} as it is otherwise."
        if not plan["taken"]:
            how = "Give 'note' to four new agents. Put their ideas, as a list of texts, into 'taken'. " + again
            return {"ok": True, "path": str(target), "note": _first_note(plan["brief"]), "next": how}
        if not plan["ideas"]:
            how = "Give each of the 'notes' to a new agent of its own. Put all their ideas into 'ideas'. " + again
            notes = [_dare_note(plan["brief"], plan["taken"], start) for start in STARTS]
            return {"ok": True, "path": str(target), "notes": notes, "next": how}
        if not plan["ratings"]:
            how = "Give 'note' to four new agents. Put the list 'ratings' of each one into 'ratings'. " + again
            return {"ok": True, "path": str(target), "note": _rate_note(plan["brief"], order), "next": how}

    weighed = _weigh(plan)
    loved = [idea for idea in weighed if idea["stays_with"] or idea["would_tell_a_friend"]]
    return {
        "ok": True,
        "path": str(target),
        "everybody_makes": plan["taken"],
        "worth_the_risk": (loved or weighed)[:4],
        "next": ("" if loved else "None of these stays with anybody. Take the best as a start and go further. ")
        + "Choose two that differ in what happens, not in how they look. If the user is there, let them choose. Otherwise "
        "take those that you would be sorry to lose, not those with the weakest reason against them. That reason is the "
        "price: answer it by how you make the piece, and never by making the idea smaller. Sketch both, roughly and with "
        "every view, before you finish either: write the first one into the plan as 'idea', and its rule as 'breaks', and run "
        "'loop ask --sketch'. In a sketch the idea already is the whole piece, and tells every fact as 'carries' says.",
    }
