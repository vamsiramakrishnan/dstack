"""Find an idea that is worth a risk, before anything is built.

Critics can only repair the idea that a piece has. In a test, 48 of 48 answers to the first ideas of a model said "seen
often", and none would tell a friend about it. When those ideas were ruled out, and the form had to do what the subject
does, 19 of 96 would. Each idea that somebody loved also had a strong reason against it. So a majority never finds one:
here a few who love it are enough. There are two vetoes: it no longer does its job, or it is only a costume.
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
_JSON = "\nAnswer with this JSON and nothing else: "


def _first_note(brief: str) -> str:
    return (
        f'Somebody asks you: "{brief}"\nDo not make it. Say what you would make: the one idea that carries it, and '
        f'what one sees, in at most 40 words.{_JSON}{{"idea": "..."}}'
    )


def _dare_note(brief: str, taken: Sequence[str]) -> str:
    return (
        f'Somebody asks: "{brief}"\nThese ideas are taken. They are what everybody makes:\n'
        + "\n".join(f"- {idea}" for idea in taken)
        + "\nFind 6 ideas that are none of these and no cousins of them. In each one, the form itself does what the "
        "subject does, so that people go through it instead of reading about it.\n"
        "Test each one: say its message without the form. If nothing is lost, the form is only a costume: a talk that "
        "looks like an index card, a story printed as a receipt, a chart drawn as a ledger. Throw it away. With a real "
        "idea the message is gone when the form is gone.\nEach one also\n"
        "- breaks one rule that every careful maker of such a thing keeps, because the idea needs it: not a rule of "
        'decoration, but one that would make a colleague say "you cannot do that";\n'
        "- fills every view from edge to edge, and tells every fact itself. A headline, a text column, a panel or a "
        "footer beside it means that it is too small. If it can tell only one of the facts, throw it away;\n"
        "- decides all the rest, so that a maker could derive color, lettering, words and order from it;\n"
        "- still gives the people it is for what they need, with every fact true and readable, and can be made with "
        "what was asked for.\nSay what one sees and what happens, in at most 45 words each, in plain words. Then say how the "
        "form tells each fact or step that was given, one by one, in at most 60 words."
        f'{_JSON}{{"ideas": [{{"idea": "...", "carries": "...", "breaks": "..."}}]}}'
    )


def _rate_note(brief: str, ideas: Sequence[tuple[int, str]]) -> str:
    return (
        f'Somebody asked: "{brief}"\nThese are plans for it. Judge each one on its own. You are hard to impress, and you '
        "have seen a lot of work like this.\n"
        + "\n".join(f"{number}. {idea}" for number, idea in ideas)
        + "\nseen: never, a few times or often. How often you have seen this idea.\n"
        "friend: yes or no. Would you describe it to a friend tomorrow?\n"
        "job: yes or no. Does it still give people what was asked for? Say no if it would need ordinary panels or text "
        "beside it to tell the facts.\n"
        "costume: yes or no. Does it only dress ordinary content up as another thing, such as a receipt, a terminal, a "
        "card index or a ledger, so that the same words would say the same without it?\n"
        "against: the strongest reason not to make it."
        f'{_JSON}{{"ratings": [{{"number": 1, "seen": "...", "friend": "...", "job": "...", "costume": "...", "against": "..."}}]}}'
    )


def _yes(value: Any) -> bool:
    return value is True or str(value).strip().lower().startswith("yes")


def _weigh(plan: dict[str, Any]) -> list[dict[str, Any]]:
    """The ideas that still do their job, by how many would tell a friend. What speaks against one is shown, not counted."""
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
                    "carries": idea.get("carries", ""),
                    "breaks": idea.get("breaks", ""),
                    "would_tell_a_friend": sum(_yes(row.get("friend")) for row in rows),
                    "never_seen": sum(str(row.get("seen", "")).strip().lower() == "never" for row in rows),
                    "critics": len(rows),
                    "against": [str(row.get("against", "")) for row in rows][:2],
                }
            )
    return sorted(found, key=lambda idea: (-idea["would_tell_a_friend"], -idea["never_seen"]))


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
            found = ask([_dare_note(plan["brief"], plan["taken"])] * 3)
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
            how = "Give 'note' to three new agents, or answer it yourself. Put all ideas into 'ideas'. " + again
            return {"ok": True, "path": str(target), "note": _dare_note(plan["brief"], plan["taken"]), "next": how}
        if not plan["ratings"]:
            how = "Give 'note' to four new agents. Put the list 'ratings' of each one into 'ratings'. " + again
            return {"ok": True, "path": str(target), "note": _rate_note(plan["brief"], order), "next": how}

    weighed = _weigh(plan)
    loved = [idea for idea in weighed if idea["would_tell_a_friend"]]
    return {
        "ok": True,
        "path": str(target),
        "everybody_makes": plan["taken"],
        "worth_the_risk": (loved or weighed)[:4],
        "next": (
            ""
            if loved
            else "No critic would tell a friend about any of these. Take the best as a start and go further. "
        )
        + "If the user is there, show them these and let them choose. Otherwise take the one that you would be sorry to "
        "lose, not the one with the weakest reason against it. That reason is its price: answer it by how you make the "
        "piece, and never by making the idea smaller. Write it into the plan as 'idea', and its rule as 'breaks'. Build "
        "it bare: it fills every view and tells every fact as 'carries' says, with nothing beside it.",
    }
