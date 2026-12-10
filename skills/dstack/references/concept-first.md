# Direction before production

Start with the decision the audience should be able to make. In an operational surface, reproduce the real task or failure state. In an explainer, record the claim, the change that causes it and what evidence could contradict it. For a tightly specified redesign, record what the reference supplies and what the user wants changed.

## Produce the cheapest deciding proof

Run `pitch-worlds` to prepare proof assignments. A comparison brief can start with a registered pair, a quantitative brief with a unit-to-whole study, and an operational brief with task completion and recovery. A supplied reference yields one aligned study. These offline assignments propose ways to investigate a brief. The art director still authors the interpretation, the composition and the medium.

```sh
python3 scripts/dstack_cli.py pitch-worlds "Compare the two leak traces at the same pressure"
python3 scripts/dstack_cli.py pitch-worlds "Repair a failed invoice match" --mode operate
python3 scripts/dstack_cli.py pitch-worlds "Increase the headline measure" --reference "Preserve the masthead and the cyan left rail"
```

For open art direction, Antigravity inspects the brief and the user's references and supplies its own directions to `pitch-worlds --directions directions.json`. Each direction needs an ID, a name, a distinct claim, an exact quote from the brief or supplied reference text, and a concrete proof. Describe referenced attachment regions in the supplied reference text first so a human can trace the quote to its page or frame. An optional `medium` can name any treatment. An optional `genes` object, `preset` and `transgression` can request a specific validated six-axis genome.

For the brief “Move the invoice from blocked to payable after the receipt matches”, one direction could be:

```json
[
  {
    "id": "receipt-match",
    "name": "Watch the hold clear",
    "claim": "The matched receipt releases the payment hold.",
    "evidence": "from blocked to payable after the receipt matches",
    "proof": "Keep the invoice line visible. Link its receipt, show which quantity matched and expose the resulting payable state.",
    "medium": "interactive two-state product screen"
  }
]
```

```sh
python3 scripts/dstack_cli.py pitch-worlds "Move the invoice from blocked to payable after the receipt matches" --directions directions.json > board.json
python3 scripts/dstack_cli.py genome evolve --subject "Move the invoice from blocked to payable after the receipt matches" --directions board.json
```

The board records whether it contains assignments or authored directions. Validate quotes and inspect the resulting frames. A valid quote establishes provenance. A new viewer's cold read establishes whether the proof conveyed the claim.

## Exhibition example

A curator's brief asks visitors to “read the erased date in the expedition notebook” and to “preserve the impression of the original pencil.” An art director could propose a single raking-light exposure and a registered pair of photographs made with opposite lighting directions. Both use the same page crop and preserve its fibers; their proofs resolve different uncertainties. Can a visitor discover the indentation without the caption? Can the visitor distinguish it from a stain by observing the shadow reverse? Compare the proofs against photographs of the page before treating the proposed lighting effect as evidence.

## Review the rendered result

1. For an explainer, hide explanatory text, show the decisive states and ask an independent viewer to predict what changes if one input doubles or disappears. Restore labels afterward. For an operational surface, retain accessible labels and ask a viewer to complete the task and recover from the failure. For a reference match, compare the protected regions at the same scale.
2. Use `concept-check --technical` to lint explicit causal language or labeled Mechanism and Result fields. Use `ladder-check` to inspect missing fields and lexical continuity between a stated next problem and its successor. Text checks do not establish factual accuracy or viewer comprehension.
3. Inspect layout, motion and fidelity after selecting the proof. Record the choice, the source of its evidence and the decisions to preserve when the project changes.

### Ask a reader about the frame

Capture one still or a contact sheet of the decisive states. Ask one public question with distinct choices. Include an answer such as “Cannot tell” when an ambiguous proof is a possible outcome. Keep the intended answer, maker, candidate identity and private evaluation notes outside the visible frame, question and choices.

```sh
python3 scripts/dstack_cli.py read-proof page.png --question "When the light reverses, which feature changes side?" --choice "The shadow at the indentation" --choice "The ink stain" --choice "Cannot tell" --ballot review.html
```

The local command creates a self-contained HTML ballot. A viewer opens it, chooses a response and downloads the JSON. Use the same arguments with `--backend gemini` for one Gemini Decision choice question. The optional human ballot remains blank. Both readers see the same rendered pixels on white. The model's selected option, probabilities and confidence are an additional observation. A team's preference and a human viewer's response remain separate decisions.

[Google Decisions API choice and image inputs](https://aistudio.google.com/docs/decisions-api)
