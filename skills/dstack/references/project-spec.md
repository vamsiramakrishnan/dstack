# Project spec

Each brief gets its own written spec: what it looks like, what is on screen, and how to judge a render. The spec is written for this request from this request's references, and every later step is checked against it. A general style guide cannot do this, because it would pull every project toward the same look.

The spec uses the four files of the visual-essay format. The visual-essay skill is installed with dstack and owns the format, its validator and its measures:

| File | Owns | Written from |
|---|---|---|
| `aesthetics.md` | `color`, `type`, `material`, `surface`, `shadow`, `light`, `space` | measured reference colours, plus type rows from the user or a reference |
| `design.md` | the brief (`essay.brief`), the viewer, the output size, the scenes | the brief, in the user's words |
| `taste.md` | the four `intent.*` rows, measured thresholds, the rejection log | the user's answers and the references' measurements |
| `motion.md` | scroll and timing | only for essays and animated work |

Rules carry a number, a token or an identifier. Words such as "clean", "bold", "cinematic" or "premium" are rejected by the validator, because no one can check them.

## 1. Choose the references

Pick the two to five images that this brief should look like: the chosen direction from `comp-sheet`, images the user supplied, or plates from `dna extract`. Each reference becomes evidence that every drafted value cites, so a reference chosen for one quality brings all of its other qualities too. Tell the user which references you chose and what each one is for.

## 2. Draft

```bash
python3 scripts/dstack_cli.py spec draft <project> ref-1.png ref-2.jpg \
  --brief "<the user's request, verbatim>" --size 1080x1350
```

The draft measures each reference with the same analyser that later measures renders:

- `aesthetics.md` lists every colour that covers part of a reference as an observation (`O1 [ref-1.png] #0b41c2 covers 74% of the frame`). It proposes a role for each colour (`color.field`, `color.ground`, `color.accent`, `color.ink`, `color.paper`), and each token cites the observation it came from.
- `design.md` keeps the brief verbatim, the output size, and any horizon line found in the references. The scene row is left for you to write.
- `taste.md` measures every reference against that palette and writes thresholds that span all of them. The thresholds cover the field share, the accent share and position, the number of colours, off-palette pixels, mean lightness and peak chroma, and each has a `measure` rule. Every reference passes its own thresholds by construction.

Measured values cite their observation. Everything else is tagged `agent` (a proposal the user has not confirmed) or left as a placeholder. Existing files are kept unless you pass `--force`.

## 3. Complete it with the user

1. **Ask the user for the four `intent.*` rows.** Never write them yourself:
   - `intent.first`: the first thing a viewer should notice.
   - `intent.broken`: the rule broken on purpose, and why.
   - `intent.motif`: the motif, and its job each time it appears.
   - `intent.outside`: a reference from outside the genre, and the one rule it contributes.

   These four rows carry more of the taste than any threshold, and the drafted eye rules `T10` to `T13` judge renders by them.
2. **Write the S1 stage direction** in `design.md` from the brief: one sentence that says what the still shows. Add a row for each further format or scene. In a scene's `text` cell, put the exact words in double quotes (`"TIDE LINE", date`): a quoted string is literal and is matched against what reviewers read in the render; an unquoted entry is a role that a reviewer locates.
3. **Add the type rows** to `aesthetics.md` from a reference or from the user.
4. **Check each observation against its reference.** Rename a colour role the draft got wrong, then answer or remove each open question.
5. **Validate:** run `spec validate <project>` until there are no errors. Before asking for approval, run `review spec <project>`: two readers who have seen no reference describe the image the files call for, and each point where they differ becomes a question for the user ([Review loop](review-loop.md#review-the-spec-before-approval)). Then ask the user to approve each file. Approval changes its `status` to `approved` and its `agent` tags to `me`. That alone leaves the result of `review spec` standing; any other edit to a file means the spec has not been read, and `review status` shows `spec_read` as `not_run` until you run it again. An approved file with a placeholder, an `agent` tag or an open question is an error.

## 4. Judge renders against it

```bash
python3 scripts/dstack_cli.py spec check <project> render.png
python3 scripts/dstack_cli.py jury render.png --spec <project>
```

`spec check` runs every `measure` rule and reports each failure with its measured value and the bound it missed. It also lists the eye rules, with their tokens filled in, as questions.

`jury --spec` decides in this order:

1. A Tier 0 failure gives `AUTO_FIX_HTML`.
2. A failed measured rule gives `REVISE_TO_SPEC`, with the rule IDs.
3. Unapproved spec files give `HUMAN_TASTE_PINUP`.
4. Eye rules are judged next:
   - a live backend answers them as yes/no questions: a confident no gives `REVISE_TO_SPEC`, and an unsure answer goes to the pin-up;
   - the local backend cannot judge them, so it returns `HUMAN_TASTE_PINUP` with a `pinup_checklist`.
5. Otherwise the result is `SHIP_APPROVED`.

The jury's built-in colour heuristics are still reported, under `heuristic_route` and `answers`, but only as advice: the project's spec decides.

You made the render, so you cannot judge its eye rules yourself. Have fresh reviewers do it, round by round, with the `review` verbs: see [Review loop](review-loop.md).

## 5. Let rejections sharpen it

When the user rejects a render, add a row to the rejection table in `taste.md`: what they rejected and why, in their own words. Then propose one rule that would have caught it, either a `measure` rule with a threshold or an `eye` rule, and add it only when the user agrees. A threshold changes only with the user's agreement; widening one to let a render pass defeats the spec.
