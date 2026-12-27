# Pictures with a point of view

For a picture, or a set of them, that has to say something: a mood, a person, a month, a cover, an illustration. Read this page and nothing else before your first draft.

It has to be worth looking at **and** have something to say. Beauty that tells nothing is a stock photo. An idea without beauty is a note to yourself.

**Look out of the feeling, not at it.** The usual picture shows a person having a feeling, so the model makes them act. Ask instead: what does this person see right now, and what can they not stop looking at? Then the picture is their glance. Nobody in it has to perform, and the viewer has the feeling.

Test it with one question: **who has the feeling?** If the answer is somebody in the picture, you are still looking at it. A sad person across the table is the usual picture again, seen from a chair. Show the thing itself, where this person would come across it.

**Show what the feeling does to the world, not what was there.** That is the interpretation, and it is the part nobody else can do for you. A feeling edits what we see. Envy: a hundred people with a hundred bags, and only one bag is left. Then you see your own. Write down what is left, what fades, and what this person suddenly notices about themselves. Then build the frame out of that: what fades has no face, no color and no sharp edge, and what is left has the only gap in the crowd.

**Then let them do one small thing because of it.** They pull their coat over the frayed corner of their own bag. A mood stands still. An act has a before and an after, and that is a story.

**Keep it the size of a normal day.** Feelings are mostly about small differences: slightly better, a little late, almost the same. Make the difference so small that you could deny it. A palace, a storm or a shaft of light makes it theater, and theater is the AI look too.

A picture model answers with the average of everything that fits your words. Name a subject and you get the picture that everyone has already seen: one good-looking person, one clear expression, soft light, a tidy room with exactly the right props. Better light and finer grain do not help. They make the average more expensive. What is missing is **someone who noticed something, and chose it over the obvious**. That has to come from you, because the model will not supply it.

**Use what a camera does, and do not fake its evidence.** Camera names, film stocks, grain, scratches and light leaks do not make a picture true. They only pretend that somebody was there. Where the camera stands, what is in front of it and how long it looks are another matter: they decide what a picture can say. Label the picture as generated. Then it does not have to pass for a photograph, and you are free to choose a drawing, a print, a collage, a cut-out, a plain snapshot or a photograph, for what it lets you say.

## Whose taste?

Every reader you start is the same kind of model as you. Ask it which picture is best and it moves you back to the average, one sensible vote at a time. Readers can tell you what is dead. They cannot tell you what is loved. That takes **one person**, and it is the user.

- **Read `TASTE.md`** in the project, then `~/.dstack/TASTE.md`. It holds what this person kept, what they threw out, and why, in their own words. Use it to choose between pictures. A line in it beats any reader. If there is none, go on without one and say so. Never make up a taste for them.
- **Keep the strongest reaction, not the highest agreement.** If one reader loves a picture and another rejects it, it stays in the game. If all of them find it nice, it is in danger.
- **Keep one wild card alive to the end**: the one you would be a little embarrassed to show.
- **When the user reacts, write it down** as one line in `TASTE.md`: what they kept or rejected, and their reason. "Kept the unmade bed, because it is funny before it is sad" is useful. "Likes moody light" is not.

## 1. Find what you want to say

Write these down before any prompt. It costs nothing, and it decides more than the prompts do.

1. **The expected picture.** For each subject, name the first three pictures that come to mind. Those are out: the pose, the props, the light and the setting.
2. **What you know about it.** For each subject, write one thing that is true, small and rarely shown. Look at what people do: what they show off, enjoy, dress up for, hide, keep or get wrong. If it would suit another subject just as well, dig again.
3. **Three points of view.** Each is one sentence that somebody could disagree with. It says what you believe about people. It is not a trick with the camera: it must not hide every face or fix the light. At least one of the three looks out through the eyes of the person who has the feeling.

## 2. Cast it, find the place, plan the shots

A director does this before the first shot, and it is where most sets fail. **What you leave out, the model fills with its habit**: a white person in worn clothes, in a shabby Western kitchen, in gray light, or a good-looking one in a palace.

```bash
python3 scripts/dstack_cli.py shot-list start <project>/shots.json --subjects <one>,<two>
python3 scripts/dstack_cli.py shot-list check <project>/shots.json
```

`start` writes one row for each picture, asks a question for every column, and shows what the user has kept and rejected so far. Add rows for rivals. `check` finds what you left to habit. `shoot --shot` refuses to spend money on a list that does not pass.

**How it is made is part of the idea, not the finish.** Open [09_kit.jpg](../exemplars/09_kit.jpg): one scene, made in 18 ways. Each says something else about the same laugh. `start` lists what each is good for. For every row, choose the `way` that says what a plain view cannot, or write your own after `own:`. `shoot --shot` adds the words for it.

- **Rivals of one subject are made in different ways.** The check refuses two that are not. A child names its `parent`, and may keep its way.
- **Say what a setting does.** The model has no lens and no shutter. "200mm, f/2" changes next to nothing. "We look through leaves that almost touch the lens" changes the picture.
- **A plain view wins when it says it best.** Nine pictures in nine ways are a sample book. The way must have a reason that you could tell the user.
- **Let one rival leave the camera behind** in the first round: cut out, painted, printed or told in a strip. It may lose. If nobody tries it, you never know.

**To put the camera exactly where you want it, build the scene in blocks.** A person is a cylinder and a ball, a bus is a box. `eye` is where the tripod stands, `target` is what it points at, and `fov_deg` is the lens: about 90 is very wide, 40 is normal, and 12 is a long lens from far away. Copy `examples/street.json` from the skill, then draw it and name the drawing in the row as `"guide": "study/guides/light_guide.png"`:

```bash
python3 scripts/dstack_cli.py solve <project>/street.json --out-dir <project>/study
```

The picture then follows the blocks closely. Use it when the place of things carries the meaning: who is near, who is small, what stands between them. In a video, `omni` can move the camera.

**A real long exposure is a clip, added up.** A model asked for motion blur smears faces, and a blur added afterwards looks pasted on. Make the sharp picture first. Give it to `omni` as `--first-frame`, with a locked camera, one person who stands like a statue, and a crowd that comes and goes. Then:

```bash
python3 scripts/dstack_cli.py expose take-1.mp4 take-2.mp4 --skip 1 --out exposed.png \
  --still sharp.png --hold 0.45,0.47,0.27,0.18
```

Two or three takes dissolve the crowd better than one. `--hold` brings back one place of the sharp picture, and it runs out like focus. Change something in the sharp picture, and make the takes again from it: do not cut the new part in.

What the check cannot know:

- **People:** the set looks like the world. Different continents, skin colors, ages, bodies, faiths, and rich as well as poor. Each is somebody at home in their own life, and not a stand-in for a group, in costume or in misery. The one whose eyes we borrow is cast with the same care.
- **What the eyes stop at** is the largest or the clearest thing. What belongs to the one who looks is smaller, cut off or out of focus.
- **What steals the look:** a face, a book, a light coat or a bright color wins against any object. In a test, four photographs of an envied handbag had an owner with a face, a camel coat and a novel, and the reader looked at the owner first in all four. With the owner in gray and the face hidden, the bag came first in all four.
- **Faces:** direct an actor. "She tries not to laugh while the priest is speaking" plays. "She looks joyful" does not. People are busy, and look into the camera only if being seen is the point.
- **Nice to look at:** ordinary places are full of good color, faces, cloth and pattern. Would you stop at this picture in somebody's phone? If not, look harder at the place. Do not move to a grander one.

## 3. Let the points of view compete

Take the two hardest subjects. Draft both in all three points of view at `--image-size 1K`, from finished rows of the shot list. Also draft the **plain control**: only the subject's name, with no other words. It shows you the average that you have to beat.

Write each prompt into its row, as a director talks to a crew, in under 150 words, and send it with `shoot --shot <project>/shots.json#<name>`:

- **Say what is happening** and who is there, from the row: the person, the place, the light and the colors by name.
- **Never name the feeling or the theme.** Naming it brings back the average. Say what the person is doing with their face, eyes and hands, and why.
- **Keep one thing that does not fit**: a second feeling, somebody who is not paying attention, something cut off by the edge.
- **Leave out praise**: beautiful, cinematic, intimate, authentic, timeless. Say what makes it so.
- Say plainly what the model tends to add and you do not want.

`shoot --backend gemini` adds only the aspect ratio to your prompt. `--raw`, `--camera` and `--optical-preset` add photographic language, so leave them off unless that is the medium. If the user has given you pictures that they love, pass one or two with `--ref lighting:<file>` or `--ref palette:<file>`. Nothing moves the result further.

Open every draft yourself. Throw out those that came back as the expected picture, those where the model changed the person or hid the face, and those that are dull to look at. A good idea does not excuse an ugly picture.

## 4. Ask someone who does not know

Put the drafts and the controls on `blind-pack` sheets, up to six on one, with the subjects mixed and `--key-out` in another folder. Hand the sheet to a separate agent that has not seen the work. Give it this note, and do not say what the subjects are:

```text
These pictures were all generated, so do not judge whether they look real. For each letter:
1. What do you look at first, then next, then last? Whose story is it, what happened a moment ago, and what does it
   leave you with? Three sentences at most.
2. What did the maker notice or decide that you would not have thought of? Write "nothing" if there is nothing.
3. Could anyone have got this by typing one word? Answer yes or no, and say what gives it away.
Then: which one feels like something you have seen yourself? Which one is staged, or too grand for what happens?
Which one would you like to look at for longer? Which one would you still
remember tomorrow? Looking at all of them: who is missing?
What does the way each one is made tell you that a plain photograph of it would not? Write "nothing" if so.
Last, for each letter list six to ten notes of one to four words on what is there: who, how much of them we see,
where people look, the angle, the place, the light, the objects, and the viewer's own body if any of it shows. Use the
same words for the same thing. Leave out what is not there. Answer this part as JSON: {"A": ["...", "..."], "B": ["..."]}
```

Save that JSON without the controls, and run `shot-list repeats <project>/seen.json`. It names whatever came back in too many pictures. **Every rule turns into a habit**: told to avoid clichéd faces, dstack showed only backs, and told to look through somebody's eyes, it put their hands into every frame. So do not add a ban for the last habit. Count, and break the next one.

Open the key and hold each picture against its row. **Out:** a picture that is not what the row planned. If the viewer has the feeling, we must be looking out of their eyes, and see first what `sees_first` says. The reader cannot know this, so it is your job. **If the reader looked first at something else than `sees_first`, the picture tells another story.** Repair it before you judge it: take away what stole the look, and do not make the light stronger. Then select in this order:

1. **Out:** a "yes" to question 3, or "nothing" to question 2. This holds however handsome the picture is.
2. **Out:** a picture that left the reader somewhere far from your subject. A neighboring or mixed feeling is fine. Being named in one word is not a merit: that is what a pictogram does.
3. **Out:** a picture that is staged or too grand, and a picture that nobody wants to look at for longer.
4. **Stays:** the one that is remembered, and that could belong to no other set.

If a control wins or no draft survives, your points of view were finishes. Go back to step 1. Correct the shot list for every repeat before you go on.

## 5. Breed inside the winner

One point of view goes on. **Each subject keeps the way that worked for it.** Do not give one way to the whole set because it won once, and do not drop a way because it failed for another subject. Take one thing from a loser if the reader named it.

- Add a row to the shot list for every subject. Then draft two rivals each. Rivals differ in **what happens and in how it is made**, not only in light or color.
- Hide and mix them again, and ask a reader who has not seen the first round.
- For each subject, the survivor has two children. They keep what happens, and what the reader named in question 2. They change **how it is seen**: see the next step.

From here, `loop` keeps the count: critics who know nothing name the part that weakens the picture, you change that one, and it stays only if new critics prefer it. [Evolution loop](evolution-loop.md) shows how.

## 6. Let the light and the frame tell it

This is where a cinematographer works. The scene is settled, so every choice of light, frame, focus and color has to say something about it. The best choice is often one that nobody notices. If the light is the first thing you see, it is too much. For each survivor, finish this sentence before you write the prompt: *"You look at ___ first, because ___, and find ___ late."* Then make one choice from this list. All of them at once is decoration.

| Choice | What to decide | Seen in |
|---|---|---|
| **Who gets the light** | Light the thing that carries the meaning, often not the face. Let the person fall into shadow | *The Godfather*: light from above leaves Brando's eyes dark. It began as a way to light his makeup, and it became the character |
| **What is kept back** | Leave out the one thing that everybody would show, and let its absence have a place in the frame. In one or two pictures of a set, never in all | *In the Mood for Love*: the unfaithful wife and husband are heard, or seen from behind, and never shown |
| **What stands between** | Glass, a doorway or a curtain, if the distance is what the scene is about. Once in a set | *Paris, Texas*: a one-way mirror. The lamp is on her side, so he sees her and she cannot see him |
| **How near** | Go so close to one small thing that the rest of the world is gone, or so far away that the person is small in it | *Three Colours: Blue*: a sugar cube soaks up coffee, because nothing else matters to her now |
| **Two kinds of light** | Give two people, or two halves of a room, light of different color or strength, from sources that are in the scene | A lamp left on in the next room, and gray morning in this one |
| **How much is empty** | Give the largest part of the frame to a wall, the dark or the sky, and say what that emptiness is | An empty side of a table |

- **Every light has a source** that belongs there: a window, a fridge, a phone, a street lamp. Say what it falls on and what it leaves dark. Real darkness is allowed, and so are full sun, bright color and pleasure.
- **Two or three colors**, with one of them kept for the thing that matters.
- **Choose the shape of the frame for the scene.** Wide, such as 16:9, gives room for distance. Tall or square closes in.
- **Stop the action half way**, before anyone knows how it ends. A still has no next shot to explain it.
- Do not put the name of a cinematographer, a film or an artist in a prompt. Take the reason, not the look.

Hide each parent among its children, and ask a new reader:

```text
These are versions of one scene, all generated. Do not judge whether they look real.
1. Which one would you look at longest?
2. For each: what does the light or the framing tell you that the objects do not? Write "nothing" if there is nothing.
3. For each: where does your eye go first, and what do you find late?
4. Does any of them look like an advertisement, a film poster or a stock photo? Say what gives it away.
```

A child wins only if the reader looks at it longest **and** the light tells something. If the prettiest one lost what was happening, keep its light and go back to the staging of the parent, once.

## 7. Look at the set, then finish

Lay the survivors side by side. Have a reader note them in the same way as before, and run `shot-list repeats` on the finals. If two share a habit, take the runner-up of one. If the set does not look like the world, shoot again before you finish. `diversity-check` finds pictures that are too alike in color and layout. It cannot see that two say the same thing. `pixel-audit` measures order and calm, which a picture may not want, so do not choose by it.

Shoot the finals larger with `--ref base:<draft>`, and compare each with its draft. Keep the draft if the large one became prettier and weaker. Do not add grain or a film look at the end.

Deliver the pictures first: plain files, and one quiet page or sheet that shows them large, says that they are generated and gives the point of view in a sentence. No scores, coordinates or panels, unless the user asked for them. Add the family tree: what each came from, what the reader said, and what died. Show the wild card beside the winners, and ask the user two things: which one would they keep, and which one feels false, and why. The answers go into `TASTE.md`.

**Money.** Drafts at 1K cost about a third of finals at 4K, and both cost little next to your own turns. So save on drafts and turns, never on the finals. Decide first how many of each you can afford, and keep more than half of the budget for your own turns and the readers.
