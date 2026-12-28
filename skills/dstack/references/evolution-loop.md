# Evolution Loop

A maker sees what they meant. Somebody who has never seen the work sees what is there. So this loop gives a piece to critics who know nothing, changes the one part that they stumble over, and keeps the change only if new critics prefer it. It is the same for a picture, a page, a chart, a film, a scene, slides and a story.

**Stop here if you make a page, a picture, a screen, slides, a story or a chart.** Use `drafts make`, also when the user is away and cannot be asked. In a test of five requests almost a third of the money went to critics here, and they preferred other pieces to both that the user loved. This loop is for a film or a scene, for two versions that people disagree about, or when the user asks for critics. Critics see faults well. They do not know what is worth loving.

```text
find ideas worth a risk → sketch two → finish the one that stays → ask critics who forget → repair, remove or change → ask new ones
```

## 1. Say what it does, and where it comes from

- **Dare first.** Critics can only repair the idea that a piece has, and your first idea is everybody's first idea: in a test, 48 of 48 critics had seen it often, and none would tell a friend. `ways dare dare.json --medium <medium> --brief "<the whole request, and what you found in the data>"` collects what everybody makes, rules it out, and looks for ideas that a few people love. With `--backend gemini` it takes about two minutes. Without it, it hands you one note after the other.
- **The best of a common lot is still common.** Critics who compare always pick something. So they also say what is in an idea that they have never met in one of its kind. Colors, labels and well-chosen facts do not count. If most of them find nothing, the idea is out, and if none is left, `ways dare` looks once more by itself.
- **A new chart needs something new to say, not a new shape.** Give the table with `--data <file>`. `ways dare` first looks for facts in it that nobody asked about: what the main finding is as large as, what should be there and is not, what it takes from somebody else. In a test with two tables, twice and three times as many critics kept such ideas in mind. Work out each fact yourself before you use it. For a film, a page or a talk, leave `--data` out unless the numbers are what it is about: there the same step made every idea colder.
- **It looks from three sides, because none of them suits everything.** A person, and what they lose or gain in one small moment. The reader, and what they can do with the thing. The subject, and what it does by itself. In a test, 18 ideas for a film came from the third side alone: all of them were close-ups of things, and all 24 votes for "clever, and leaves me cold" went to them. Every vote for "still with me tomorrow" went to ideas with a person. For a poster, what the reader can do with it won.
- **Somebody should be in it, but not for pity.** The coach who still packs the smallest shirt is somebody. The poor widow is a first idea. A chart or a table need not move anybody: there it is enough that people see at once who did what.
- **Sketch two before you finish one.** The files under `deliver` can wait, the finish too, but every view is there, and so is every fact. Run `loop ask --sketch`, write the second idea into the plan with its own parts, and ask again with `--sketch --changed all`. If it loses, the plan and the files of the first one come back. An idea that is wrong costs little here, and most of your money after the finish. `loop judge` saves the sketch that leads under `deliver` for now, or tells you to do it, so that there is a piece whenever the time runs out.
- **Make the two sketches in two ways.** Code draws flat shapes by habit. Two runs for the same film both came out as flat drawings, and a video made from them was "hardly impressive" to the user, while critics gave it good marks. No critic warns you here, so choose before you build. `made` in the plan says how the main part is made: drawn, a simulated material, a lit 3D scene, a plate or a clip. For a film, slides or a story the second sketch has to use another way than the first, unless the user asked for one. Write behind it the one moment that only this way can give, and show that moment moving first.
- **The form does what the subject does.** The page about a flood rises over its own words, and the film about a man who forgets loses its colors one by one. If the message is the same without the form, it is a costume: a talk that looks like an index card.
- **The idea is the whole piece, not a panel in it.** Take only an idea that can tell every fact by itself: `carries` in `dare.json` says how. In a test, a talk was meant to be one object on a wall. The object could not tell the main number, so that got an ordinary slide, and the object ended as a row of dots in the footer.
- **One idea decides everything**, and that makes a piece hold together. Every part says under `follows` how its form, color or words come from the idea. What does not follow belongs to another piece.
- **Break a rule, and say which.** Write it under `breaks`, and set `"risk": true` on the part that carries it. A centered layout, an even rhythm, a visible title, a picture in every frame, and every rule of taste in these guides can go, if the idea needs it. If a check complains about that rule, the check loses. Three things you never break: the facts are true, people get what they came for, and everybody can read and use it.
- Not everything needs this. A form, a status page and a small change are good when nobody notices them.
- `ways suggest taste.jsonl --does <effect> --medium <medium> --brief "..."` offers three ways to do that to somebody. Sketch them in a line or two each, and build the one that tells most. Keep the wild card for step 4.
- `loop start piece.json --medium <medium>` writes a plan with questions, in the folder where the user wants the result. Answer them before you build.
- **Look for the turn.** What does everybody expect here, and what is there instead? In a chart it is the average that looks punctual while one ferry never is. In a film it is the person whom we stay with, and the last view that the first one did not promise. In a test, critics took a plainly drawn film with such an end over a better drawn one without it, eight to none.
- **Say each thing once.** Every number, claim and picture has one place. The turn changes the main part, it does not get a panel of its own. If the headline has said it and the lines show it, a table that says it again is only in the way.
- **Take the look from the subject, not from a style.** A bus line has enamel signs, printed tickets and sodium light. A ferry has rivets, salt and painted steel. Name one such thing under `look_from`, and take the ground, the type and the material from it. Without that, everything comes out on cream paper with a serif title and a red accent, or on a pale blue-gray with rounded cards and small typewriter labels. An object with a color of its own gives you more than its name: use its real ground, its real lettering, and how it is made. `loop ask` measures the ground, and says so when it sees a habit.
- When place, pose or shadow carries the piece, let `solve <project>/scene.json --out-dir <out>/study` draw it in blocks first.

## 2. Finish it once, from parts

**Finish the first version, and save it where the user wants it, before you improve anything.** Render the whole film, not only its frames. From then on there is always a piece to hand over, and every round leaves the better one in its place. `loop ask` asks for these files under `deliver`.

**Sketch small, finish large.** Drafts at 1K and 720p are for choosing. Make what stays anew, with the draft as `--ref base:<draft>`, at the size of its **closest look**: if the camera goes near a poster on a wall, the wall and the poster each need a plate of their own that is sharp at that distance. In a test, a camera moved into a 2K photograph of a room, and at the end of the move the plaster and the chairs were blurred, while the lettering drawn in code beside them was sharp. That difference gives a composite away. The same thing seen twice, small and near, is one object: the same boat, the same folds, the same light. Look at every moving edge enlarged, frame by frame, and give a camera move at least a second and a half, unless the hurry is the point.

**Build it bare.** The first version is the idea alone, from edge to edge in every view: no headline above it, no text column beside it, no panel, buttons or footer. The facts are told inside it. Then critics say what they looked for and did not find, and only what at least two of them miss is added, told by the idea itself. It is easier to add a line to a strong picture than to win back a view from ten panels.

Give every part its own file, so that it can be changed, removed or put back alone. Files that several parts need, such as `page.html`, go into `shared`. Write into the plan where each part is: boxes of `[x, y, width, height]` from 0 to 1, for each view.

| Medium | Parts that you can change alone | Views |
|---|---|---|
| Picture | Hero, light, background, the thing nearby. Place them with `solve`, make each layer from the same camera, then join them | The picture |
| Page, product screen | Sections, each with its own stylesheet or component | Laptop, phone, the state where it fails |
| Chart | Marks, axis, notes, title | The chart at its final size |
| Film | Shots, cuts, sound, titles. `dag` rebuilds only what changed | One frame of each shot, in order |
| Scene, visual story | Camera, light, object, control | One picture of each step |
| Slides | Slides, and the line that runs through them | Every slide |

Sound and rhythm do not show in frames. Judge them with `listen-room`, `motion-pair` and `edit-audit`.

## 3. Ask critics who forget

1. `loop ask piece.json --out-dir ask-1` keeps a copy of this version, so make no copies of your own, and writes a packet. Render the views at the size at which people will see them, and open them yourself first.
2. Give the packet, and nothing else, to new agents who have not seen the work. Say nothing about the brief. `--backend gemini` asks the critics for you, sends them the views and costs money.
3. `loop judge piece.json --answers answers.json` names one part to work on. Judge before you build the next version.
4. From the second round there are two packets, with the same two versions in opposite order, because critics lean towards the one that they see first. Use as many critics for one as for the other. `loop judge` then keeps the version that they prefer. If that is the old one, it puts the old files back.

Never use a critic twice: after one round they remember. Never ask them for the repair: they see well and design badly.

## 4. Change one part, take it away, or try a rival

Two more critics get the packet `idea`. They are told your idea, and say what stands beside it that could stand in any other piece. If that is more than a third, `loop judge` leaves the faults for later: **first the idea has to grow**, and a version that it fills beats a tidier one, whatever most critics prefer.

Two others get the packet `proof`, with the user's request. They look first as if they could not read, and then list plain mistakes: a word that is cut off, text across a figure, a number that is wrong, a sign that says the opposite. In a test, critics let a poster pass that had a big cross over the wrong half. Asked for mistakes, none of three saw it. Asked to look without the words first, four of four did.

They also go through **what it tells people to do with it**, step by step, and look for **a cause that nobody knows**. A sheet that says "fold me into a boat" has to become a boat, and "late because of fog" is a guess if the table only holds times. Ideas like the first are among the best, and critics love them without trying them: do it once yourself, with paper and scissors or with the real link, before you finish the sketch. If it cannot work, make it work or stop promising it.

Three more get the packet `numbers`, if the request has numbers in it. They go through every label, and say what it claims if somebody reads only that. "12 gone" is short and wrong if those guests are still there and only checked out. In a test, the usual proofreaders passed such a label three times out of three. This question finds it in two of three tries, so three critics are asked. They also stumble over figures of speech: leave one that everybody takes as it is meant.

**Look at each place, repair all of them in one go, and ask with `--fix`.** Nobody votes on a repair. Proofreaders can be wrong: what the user wants so, stays.

After that, `loop judge` chooses in this order: **what nobody would miss**, what steals the first look, what nobody finds, what most of them fault, and last what all of them have seen a hundred times.

- **Take away before you add.** `loop judge` lists under `take_out` what at least half of the critics would not miss, wherever it is. Take all of it out in one go, let what stays use the room, and run `loop ask --cut --why "<what went>"`. Critics then see this version alone, and say what they looked for and did not find. It stays out unless they tell less: then `--story misses` brings it back. Go on until nobody names the same thing any more. A source, a unit, a warning and a way out stay, because nobody misses them before they need them: add their place to `keep` in the plan.
- **Never put a cut next to the fuller version.** In a test, 8 of 8 critics would not miss a table, and none of 8 missed it when it was gone. Next to the version that had it, 5 of 8 wanted it back. Side by side, more always looks better, and that is how a chart becomes a dashboard.
- Change that part, render, and ask with `--changed "<part>" --why "<what it should do>"`. If they do not prefer the new version, the old files come back. A clean undo makes it cheap to try something bold.
- **Declare every file the build uses** under `parts`, `shared`, `views` or `deliver`. Use relative paths to ordinary files outside the loop's archive. When a decision changes, the loop restores the selected plan and files. It lists the outgoing version's extra files under `removed` and keeps copies in the archive. If a saved file is missing or someone edited an outgoing file after the review began, recovery stops before changing working files. Repeating the same decision leaves newer work alone. Undeclared files stay in place, so a build that scans the folder can still pick them up.
- **Try a rival** when the critics see the right thing and it leaves them cold, or when they tell another story. Build the wild card in place of the first version, and ask with `--changed all --why "<its idea>"`. It differs in what the viewer sees or does, not in color. It costs as much as the first version did, so start it only if you have twice that left.
- **What critics have seen a hundred times** is named under `seen_a_hundred_times`. When you change a part anyway, make that thing from the subject instead. It is how a new habit shows, whatever the last warning was about.
- **Love beats liking.** Critics also say whether they would tell a friend. Where two more would, the version stays, although most find the other one nicer. If nobody would tell a friend about the finished piece, that comes **before every repair**: read `they_felt`. If they felt nothing for anybody, or say that it falls apart, try the idea whose sketch lost. If they did, go further with this one, once.
- **Do not smooth the risk away.** Some have to dislike it, or it is none. When critics fault the part that carries it, repair how it is made, and keep the idea.
- After two failures with one part, it offers other ways. Do not turn the same thing up or down again. After three rounds in a row that were undone, show the user what you have.
- **Meaning comes before polish.** Critics like the cleaner version, and if that alone decided, every round would polish the piece back to average. If the new version tells more of what you meant, say `--closer new`: it stays, and its flaws are the next thing to repair.
- **If the critics foresaw the end, the story misses.** Change what happens, not how it is drawn.
- Close the round with `--story fits` or `--story misses`, by what the critics say it tells.

Two or three rounds are enough for most pieces. Do not start one that you may not be able to finish.

## 5. Measure, and let the user decide

Run the checks in the row of your deliverable in `SKILL.md`. Then show the user the piece, say what the critics saw, and what is still weak. If only you have looked at it, say that too.

**When a better model arrives**, nothing in this loop changes. Remake one part with it (`--changed "<part>"`), or ask with a newer critic (`--model`). It stays if fresh eyes prefer it. So keep `piece.json`: it is the test that a new model has to pass. Tricks that helped an old model can go the same way: leave one out, and see if anybody misses it.

**What this user likes** is in `taste.jsonl`. After every choice of theirs, run `ways keep taste.jsonl --way <kept> --over <lost> --why "<their words>"`. `ways suggest` puts what they keep first, lowers what came up three times in a row, and always adds one that they have hardly seen. Choices of critics (`--by reader`) are notes, and never count as their taste.

When somebody needs written proof of who found and checked what, use the [Review ledger](review-ledger.md).

## One round to paste

Start in the skill folder. The answers take the place of what the critics write.

```bash skill-audit:run
DSTACK="$PWD/scripts/dstack_cli.py"
cp -r examples/loop "$(mktemp -d)/piece" && cd "$_"

python3 "$DSTACK" ways suggest taste.jsonl --does one-left --medium page --brief "One line blocks the invoice"
python3 "$DSTACK" loop ask piece.json --out-dir ask-1
python3 "$DSTACK" loop judge piece.json --answers answers.json
python3 "$DSTACK" loop judge piece.json --answers answers.json --story fits
```
