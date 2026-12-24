# Pictures with a point of view

For a picture, or a set of them, that has to say something: a mood, a person, a month, a cover, an illustration. Read this page and nothing else before your first draft.

It has to be worth looking at **and** have something to say. Beauty that tells nothing is a stock photo. An idea without beauty is a note to yourself.

**Look out of the feeling, not at it.** The usual picture shows a person having a feeling, so the model makes them act. Ask instead: what does this person see right now, and what can they not stop looking at? Then the picture is their glance. Nobody in it has to perform, and the viewer has the feeling.

Test it with one question: **who has the feeling?** If the answer is somebody in the picture, you are still looking at it. A sad person across the table is the usual picture again, seen from a chair. Show the thing itself, where this person would come across it.

**Keep it the size of a normal day.** Feelings are mostly about small differences: slightly better, a little late, almost the same. Make the difference so small that you could deny it. A palace, a storm or a shaft of light makes it theater, and theater is the AI look too.

A picture model answers with the average of everything that fits your words. Name a subject and you get the picture that everyone has already seen: one good-looking person, one clear expression, soft light, a tidy room with exactly the right props. Better light and finer grain do not help. They make the average more expensive. What is missing is **someone who noticed something, and chose it over the obvious**. That has to come from you, because the model will not supply it.

**Do not fake the evidence of a photographer.** Camera names, film stocks, grain, scratches and light leaks do not make a picture true. They only pretend that somebody was there. Label the picture as generated. Then it does not have to pass for a photograph, and you are free to choose a drawing, a print, a collage, a cut-out, a plain snapshot or a photograph, for what it lets you say.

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
3. **Three points of view.** Each is one sentence that somebody could disagree with, and the medium that suits it. It says what you believe about people. It is not a trick with the camera: it must not hide every face or fix the light. At least one of the three looks out through the eyes of the person who has the feeling.

## 2. Cast it, find the place, plan the shots

A director does this before the first shot, and it is where most sets fail. **What you leave out, the model fills with its habit**: a white person in worn clothes, in a shabby Western kitchen, seen from behind in gray light. Hiding the face is not subtlety. It is a way around the hardest part.

Write a shot list with one row for each picture, and fill in every column:

| Column | What goes in it |
|---|---|
| **Who** | One particular person: a first name, an age, where in the world they live and come from, what they do, what they put on this morning and why |
| **Whose eyes** | Who is looking, from where, and at what. This person is cast too: age, skin color, sleeve. Say where their eyes stop first and what they find second. What the eyes stop at is the largest or the clearest thing, and their own things are smaller, cut off or out of focus. The other people are busy and do not look into the camera, unless being seen is what the picture is about |
| **How much** | The size of the difference, in plain numbers or words: two years older, one seat further, a slightly better version of the same thing |
| **Where** | A place that this person is in every week. Name the city, the walls, the seats, what is on the table |
| **Face** | What the person is trying to do, and what crosses their face while they do it. Direct an actor: "she tries not to laugh while the priest is speaking" plays. "She looks joyful" does not |
| **Camera** | How far away, how high, and from which side |
| **Light and color** | The light that this place really has at that hour, and the colors that people really brought into it. Not a glow, not a sunbeam |

Then read the list down each column, not along the rows:

- **People:** the set looks like the world. Different continents, skin colors, ages, bodies, faiths, and rich as well as poor. Each is somebody at home in their own life, and not a stand-in for a group, in costume or in misery.
- **The one who looks:** not the same skin, sleeve or seat each time. Their hands are in at most one picture of three. A glance needs no hands to be a glance.
- **Faces:** most pictures show somebody's face, busy with their own thing. At most one shows a back.
- **Camera:** no distance and angle twice. Have at least one close face, one wide view and one seen from above or below.
- **Places, hours and colors:** no two alike. Have both day and night, indoors and outdoors, warm and cool.
- **Nice to look at:** ordinary places are full of good color, faces, cloth and pattern. Would you stop at this picture in somebody's phone? If a row fails, look harder at the place. Do not move to a grander one.

## 3. Let the points of view compete

Take the two hardest subjects. Draft both in all three points of view at `--image-size 1K`, from finished rows of the shot list. Also draft the **plain control**: only the subject's name, with no other words. It shows you the average that you have to beat.

Write a prompt as a director talks to a crew, in under 150 words:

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
1. What is going on, and what does it leave you with? Two sentences at most.
2. What did the maker notice or decide that you would not have thought of? Write "nothing" if there is nothing.
3. Could anyone have got this by typing one word? Answer yes or no, and say what gives it away.
Then: which one feels like something you have seen yourself? Which one is staged, or too grand for what happens?
Which one would you like to look at for longer? Which one would you still
remember tomorrow? Looking at all of them: who is missing, and what is the same in too many of them?
```

Open the key and select in this order:

1. **Out:** a "yes" to question 3, or "nothing" to question 2. This holds however handsome the picture is.
2. **Out:** a picture that left the reader somewhere far from your subject. A neighboring or mixed feeling is fine. Being named in one word is not a merit: that is what a pictogram does.
3. **Out:** a picture that is staged or too grand, and a picture that nobody wants to look at for longer.
4. **Stays:** the one that is remembered, and that could belong to no other set.

If a control wins or no draft survives, your points of view were finishes. Go back to step 1. If the reader says that something is the same in too many of them, correct the shot list before you go on.

## 5. Breed inside the winner

One point of view goes on, with its medium. Take one thing from a loser if the reader named it.

- Fill in the shot list for every subject. Then draft two rivals each. Rivals differ in **who, where and what happens**, not only in light or color.
- Hide and mix them again, and ask a reader who has not seen the first round.
- For each subject, the survivor has two children. They keep what happens, and what the reader named in question 2. They change **how it is seen**: see the next step.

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

Lay the survivors side by side and go through the columns of the shot list again, on the pictures and not on the plan. Count the faces, the backs, the hands at the bottom edge, the smiles into the camera, the doorways, the kitchens, the gray rooms, and who is there. Whatever comes back three times has become a trick. If two share a viewpoint, a kind of light or a room, take the runner-up of one. If the set does not look like the world, or fewer than two of three show a face, shoot again before you finish. `diversity-check` finds pictures that are too alike in color and layout. It cannot see that two say the same thing. `pixel-audit` measures order and calm, which a picture may not want, so do not choose by it.

Shoot the finals larger with `--ref base:<draft>`, and compare each with its draft. Keep the draft if the large one became prettier and weaker. Do not add grain or a film look at the end.

Deliver the pictures first: plain files, and one quiet page or sheet that shows them large, says that they are generated and gives the point of view in a sentence. No scores, coordinates or panels, unless the user asked for them. Add the family tree: what each came from, what the reader said, and what died. Show the wild card beside the winners, and ask the user two things: which one would they keep, and which one feels false, and why. The answers go into `TASTE.md`.

**Money.** Drafts at 1K cost about a third of finals at 4K. Decide first how many of each you can afford, and keep more than half of the budget for your own turns and the readers.
