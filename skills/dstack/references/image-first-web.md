# Direct a web study from a brief

Use `dream-web` when a choice about framing, reading order or the relationship between a picture and an action would be quicker to settle visually. If the open question is keyboard navigation, state transitions or error recovery, prototype the interaction in HTML.

## Make a comparison worth seeing

A buyer must spot an invoice discrepancy before releasing payment. One treatment puts the two prices and the action in the affected row. Another keeps the invoice intact and opens a confirmation pane with the difference. Keep the identity, amounts and available actions identical. The question is whether the buyer can locate and explain the discrepancy without scanning the page twice.

Start in the installed dstack skill directory. These commands stay offline.

```sh
cli=scripts/dstack_cli.py
brief='Show a buyer where the invoice price differs from the agreed price. Keep the supplier, invoice number and release action visible.'
python3 "$cli" pitch-worlds "$brief" --mode operate --count 2 > board.json
cat > invoice.json <<'JSON'
{
  "title": "Invoice 4182",
  "subtitle": "Harbour Ceramics",
  "metrics": [
    {"label": "Agreed price", "value": "36.00", "unit": "AUD"},
    {"label": "Invoice price", "value": "39.00", "unit": "AUD"},
    {"label": "Difference", "value": "+3.00", "unit": "AUD"}
  ],
  "controls": ["Release payment", "Request correction"]
}
JSON
python3 "$cli" dream-web "$brief" --directions board.json --count 2 \
  --data invoice.json --aspect-ratio 9:16 --out-dir studies --blind
```

Inspect `studies/dream_manifest.json`. Each study has a prompt. A board can also carry a `viewer_test`, which stays out of the prompt. Keep the answer key separate from the pin-up. The local pictures are procedural placeholders for checking the pipeline. They cannot settle a visual preference.

With approval for model use, repeat the last command with `--backend gemini`. Each study requests an image. The request includes the selected brief, direction, any project rules on the board and display data. Use only content cleared for transmission. A board fixes the original brief and surface mode. You can also pass a list of two to six authored directions, each with a `prompt`, or with fields such as `medium`, `composition`, `claim` and `proof`.

For a photograph, give the art direction a visible consequence. “The glazed rim catches a single red reflection that stops at the chipped edge” identifies a material boundary the viewer can inspect. Place the amount and action against a clear field. Leave the chip visible when the frame narrows. See [Direct a photograph](living-darkroom.md#2b-direct-a-photograph-then-change-one-thing) for reference roles and masked revisions.

## Build and test the selected treatment

Use the chosen study's exact `path` from the manifest. In this example the selection is the first study.

```sh
chosen=$(python3 -c 'import json; print(json.load(open("studies/dream_manifest.json"))["studies"][0]["path"])')
python3 "$cli" transmute-web "$chosen" --data invoice.json --mode operate --out-dir built
python3 "$cli" dom-audit built/transmuted_scaffold.html --responsive --a11y --out-png built/audit.png
```

The scaffold provides local image layers, a mask, color tokens and editable HTML. Custom controls start disabled. Wire the actions to real state, including failure and recovery, before testing the task. Keep visible prices and controls in the DOM. Compare the title, amounts, units and difference against the data. Apply the mask to the picture or a decorative edge, leaving every label and focus outline clear.

Show the working page without the explanation. Ask the buyer to identify the difference, locate the next action and recover from a rejected attempt. If they miss the price, change the placement or alignment of the amounts while holding the rest constant. Rerun the same task and the responsive audit at the intended widths. Record the result before carrying a decision into another brief.
