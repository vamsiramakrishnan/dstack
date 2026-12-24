# Evolution Loop

Make a few different candidates, compare them blind, fix what is wrong, and prove each fix. Your host does the looking and the delegating: open the image, and start a separate agent that has not seen the work. Run candidates side by side if your host can run several agents at once. Keep what works with `git` and roll back the rest. `dstack_cli.py` keeps the comparison and the record honest.

## 0. Read before you propose

Read `SKILL.md`, open [exemplars/INDEX.jpg](../exemplars/INDEX.jpg), and write down the brief: explicit constraints, approved decisions and open choices. Do this *before* you propose imagery, palettes, layouts or tool roles. Discard any visual proposal you made before reading that nobody approved.

## The repeating unit

Run 1 to 3 generations per deliverable. Record findings in a ledger (`dstack_cli.py review-ledger`), which also caps how often you may polish one thing.

### 1. Borrow, solve and route

- Open [exemplars/INDEX.jpg](../exemplars/INDEX.jpg). Pick your surface stack in [Design Sensibilities](design-sensibilities.md), or pure-code craft in [Computational Craft](computational-craft.md).
- Commit to a **Craft Tuple** (`Archetype × Dial/Chord × Motion Craft`) from [Craft Grammar](craft-grammar.md) before you write code or prompts. Borrow 2 or 3 unrelated blocks from `exemplars/blocks/`.
- **Spatial study.** When viewpoint, pose, occlusion or cast shadows carry the picture (also for flat 2D art and photo shoots), run `dstack_cli.py solve <project>/scene.json --out-dir <out>/study_3d/`. It scores 6 viewpoints by what stays visible and writes matching light, shadow, part and depth guides to paint over.

### 2. Make candidates that differ

- Make 2 or 3 candidates, each from its own hypothesis.
- `ways suggest taste.jsonl --does <effect> --medium <medium> --brief "..."` gives a different way for each.
- Each must test a **structural** difference: grid, viewpoint, enclosure, information density, color chord, a control the viewer handles, or how the material is built. A palette tint is not a difference.
- **One wildcard is required.** At least one candidate must reject the obvious dark-void or rounded-card default and commit to a physical, high-craft system: `swiss-editorial` with a quiet ground (Sanzo Wada, Kenya Hara), `braun-instrument`, `tufte-analytical`, `tactile-atlas` or `cut-paper-cinema`.
- **Look before you diagnose.** Render, then open the image. Do not write a diagnosis or code the next change before you have seen the pixels.

### 3. Compare blind, then record

- Capture every candidate at delivery size. `dom-audit <page> --responsive --out-png <out>/a.png` checks a page and keeps a picture of all of it at 1440, 768 and 390px. Add a `+32°/+16°` orbit when the piece is 3D and interactive.
- Make one sheet without names per reviewer. `review-sheet --blind` puts full-size crops side by side, or stacked when they are wide. `blind-pack` puts whole candidates on one sheet. Each shuffles on its own, so X on one sheet need not be X on another.
- Leave `--seed` off. Send the answer key elsewhere with `--key-out`, so that it is not in the folder you hand over.
- Start a separate agent that has not seen the work. If your host cannot, give the user a `comp-sheet --blind` page. Hand over the sheet and the brief, and nothing else: no file names, branch names, prompts or history. Give this note with them, but keep it out of the brief itself, which the acceptance reviewer reads later:

  ```text
  You see versions of one thing, called X and Y. Judge them for the people in the brief.
  1. Reject a version that shows one of these, and say which: cards floating on a flat dark page, or boxes in
     boxes; a chart with a heavy grid, or a key far from its lines; badges and paragraphs that explain the layout;
     a control without a label; things that almost line up; figures that do not line up in columns; gray text that
     is hard to read on its background.
  2. Name the better version, and what you can see that makes it better. If the sheet has a CODE, quote it.
  3. Name one thing to take from another version.
  4. List what is still wrong with the better version. Mark each "required" (it must not ship like this) or
     "refinement".
  ```
- Check its text with `dstack_cli.py lint-critique --unslop`, then open the key with `dstack_cli.py grade-ab`, which names the version behind the letter.
- Record each remaining problem with `review-ledger add`. A **`required`** finding blocks acceptance until someone verifies it in the pixels. A **`refinement`** gets one attempt on its own, which stops endless polishing.

### 4. Improve one part at a time, with critics who forget

A maker sees what they meant. A critic who has never seen the work sees what is there. The same loop works for a picture, a page, a chart, a film, a scene, slides or a story:

```text
build from parts → ask fresh critics → find the part under the point → change it → ask new critics → keep or undo
```

1. `loop start piece.json --medium <medium>` writes a plan. Fill it in: what somebody should feel or understand, the effect, what should fade, the views, and the parts with their files and boxes. Files that several parts need, such as `page.html`, go into `shared`.
2. `loop ask piece.json --out-dir <packet>` copies the views without their names. Give the packet, and nothing else, to three new agents, and collect their answers in one JSON list. `--backend gemini` asks the critics for you, sends them the views and costs money.
3. `loop judge piece.json --answers <answers.json>` compares where they looked with where they should look. It names **one** part: the one that steals the first look, else the one that nobody finds, else the one that most of them fault.
4. Change that part, render the views, and run `loop ask --changed "<part>" --why "<what it should do>"`. New critics see old and new without knowing which is which. If they do not prefer the new one, `loop judge` puts the old files back. A clean undo makes it cheap to try something bold.
5. Read what the critics say it tells next to what you meant. Critics like the cleaner version, and if that alone decided, every round would polish the piece back to average. So say `--closer new` if the new one tells more of what you meant: it stays, and its flaws are the next thing to repair. Close the round with `--story fits` or `--story misses`.

Never use a critic twice: after one round they remember. Never ask them for the repair: they see well and design badly.

| Medium | Parts that you can change alone | Views |
|---|---|---|
| Picture | Hero, light, background, the thing nearby. Place them with `solve`, make each layer from the same camera, then join them | The picture |
| Page, product screen | Sections, each with its own stylesheet or component | Laptop, phone, the state where it fails |
| Chart | Marks, axis, notes, title | The chart at its final size |
| Film | Shots, cuts, sound, titles. `dag` rebuilds only what changed | One frame of each shot, in order |
| Scene, visual story | Camera, light, object, control | One picture of each step |
| Slides | Slides, and the line that runs through them | Every slide |

Sound and rhythm do not show in frames. Judge them with `listen-room`, `motion-pair` and `edit-audit`.

**When a better model arrives**, nothing in this loop changes. Remake one part with it (`--changed "<part>"`), or ask with a newer critic (`--model`). It stays if fresh eyes prefer it. So keep `piece.json`: it is the test that a new model has to pass. Tricks that helped an old model can go the same way: leave one out, and see if anybody misses it.

**What this user likes** is in `taste.jsonl`. After every choice of theirs, run `ways keep taste.jsonl --way <kept> --over <lost> --why "<their words>"`. `ways suggest` puts what they keep first, lowers what came up three times in a row, and always adds one that they have hardly seen. Choices of critics (`--by reader`) are notes, and never count as their taste.

### 5. Redesign, verify and accept

- **One structural redesign is required in a study.** For a fix, start the ledger with `--no-structural-redesign`. The first change after seeing images must change a governing axis: `viewpoint`, `layout_grid`, `hierarchy`, `enclosure_occlusion`, `figure_ground`, `typography_path`, `interaction_model` or `medium_construction`. Record it with `review-ledger revise --structural-redesign` and both images. The gate rejects a description that only says larger, brighter or softer, and images that barely differ. It cannot see structure, so the acceptance reviewer is asked. If the blind comparison was already between two structures, that was the redesign: record it with the one that lost as `--from-image` and the winner as `--to-image`.
- Take the winning trait and close every open `required` finding together. Run the checks that fit: `contrast`, `font-audit`, `dom-audit --responsive --a11y --craft`, `pixel-audit`, `pixel-diff`.
- Verify each finding with `review-ledger verify` and `--reviewer`. Name the maker with `--author` on `revise`. A check by the same name is recorded as not independent.
- Keep a change in `git` only when you can see the gain or feel it in use.
- **A fresh acceptance reviewer decides.** Before you deliver (or open `dstack_cli.py workbench`), run `review-ledger accept-pack`. Give `--image` a picture of each size and state that matters: laptop, phone, old data, an error. It leaves out history and verdicts, and checks its own packet for leaks. Give the packet folder, not its parent, to an agent that has seen none of this, or to the user. They pass the work or return it. If nobody else has checked it, say so when you deliver it.

## One complete run

These commands work when pasted in order. Start in the skill folder. The stand-in images take the place of your captures, and the text in `critique.txt` and `verdict.json` takes the place of what the reviewer writes.

```bash skill-audit:run
DSTACK="$PWD/scripts/dstack_cli.py"
cd "$(mktemp -d)"

python3 - <<'PY'
from PIL import Image, ImageDraw


def page(name, total, rows_left, ink):
    image = Image.new("RGB", (900, 640), "#f4f0e8")
    draw = ImageDraw.Draw(image)
    draw.rectangle(total, fill=ink)
    for row in range(5):
        draw.rectangle([rows_left, 80 + row * 70, rows_left + 340, 110 + row * 70], fill="#6b655c")
    image.save(name)


page("a.png", (270, 500, 630, 590), 280, "#1b1a17")
page("b.png", (500, 70, 840, 220), 60, "#b23a24")
PY

# The brief
python3 "$DSTACK" review-ledger init ledger.json --brief "Show why the invoice is blocked" \
  --constraint "The total stays visible"

# One blind sheet: the whole page and one crop. Hand over review/ only.
python3 "$DSTACK" review-sheet --out review/sheet.png --key-out private/answer_key.json \
  --images a.png b.png --region whole:0,0,1,1 --region total:0.25,0.7,0.5,0.28 \
  --blind --diff-strip --view-code

# What the reviewer writes
cat > critique.txt <<'TXT'
One version puts the total under five line items, 500px down the page.
The other puts the total in the top right corner, 70px down, in red.
TXT
python3 "$DSTACK" lint-critique --unslop critique.txt
echo '{"prefer": "X"}' > verdict.json
python3 "$DSTACK" grade-ab --verdict verdict.json --key private/answer_key.json

# Record what is wrong
python3 "$DSTACK" review-ledger add ledger.json --id F01 \
  --observation "The total sits under five line items, 500px down" \
  --criterion "The total is the first thing read" \
  --region total --bbox 0.25,0.7,0.5,0.28 --source-image a.png

# The structural redesign that answers it
python3 "$DSTACK" review-ledger revise ledger.json --summary "Total moved above the line items" \
  --fixes F01 --author maker --structural-redesign --axis hierarchy \
  --before-structure "Line items lead and the total closes the page" \
  --after-structure "The total leads and the line items follow it" \
  --from-image a.png --to-image b.png

# Checks, then verification by someone else
python3 "$DSTACK" pixel-diff a.png b.png --expect-change --out-heatmap changes.png
python3 "$DSTACK" contrast "#b23a24" "#f4f0e8"
python3 "$DSTACK" review-ledger verify ledger.json --id F01 --verdict verified_closed \
  --evidence "The total block spans 70px to 220px, above every line item" --image b.png --reviewer checker
python3 "$DSTACK" review-ledger status ledger.json

# The packet for the fresh reviewer: hand over acceptance/ only
python3 "$DSTACK" review-ledger accept-pack ledger.json --image b.png --out-dir acceptance
```
