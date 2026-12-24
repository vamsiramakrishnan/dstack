# Pictures with a point of view

For a picture, or a set of them, that has to say something: a mood, a person, a month, a cover, an illustration. Read this page and nothing else before your first draft.

It has to be worth looking at **and** have something to say. Settle what happens first, then let the light and the frame tell it. Beauty that tells nothing is a stock photo. An idea without beauty is a note to yourself.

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
2. **What you know about it.** For each subject, write one thing that is true, small and rarely shown. Look at what people do, hide, keep, put off or get wrong, and not at how they look. If it would suit another subject just as well, dig again.
3. **Three points of view.** Each is one sentence that somebody could disagree with, plus one rule that every picture in the set obeys, such as what is never shown, where the viewer stands, or how much time has passed. The rule must cost you something. Each point of view brings its own medium. "Moody and cinematic" is a finish, not a point of view. A rule about what is shown is better than one about where the camera stands: ten pictures through ten doorways are one picture.

## 2. Let the points of view compete

Take the two hardest subjects. Draft both in all three points of view at `--image-size 1K`. Also draft the **plain control**: only the subject's name, with no other words. It shows you the average that you have to beat.

Write a prompt as a witness, not as an art director:

- **Say what is happening**, who is there, and what has just gone wrong or right. Use nouns and verbs, in under 90 words.
- **Never name the feeling or the theme**, and do not describe the expression that goes with it. Naming it brings back the average.
- **Keep one thing that does not fit**: an object in the wrong place, a second feeling, somebody who is not paying attention, something cut off by the edge.
- **Leave out praise**: beautiful, cinematic, intimate, authentic, timeless. In this round, keep the light plain, so that a weak idea cannot hide behind it.
- Say plainly what the model tends to add and you do not want.

`shoot --backend gemini` adds only the aspect ratio to your prompt. `--raw`, `--camera` and `--optical-preset` add photographic language, so leave them off unless that is the medium.

Open every draft yourself. Throw out those that came back as the expected picture, whatever you asked for.

## 3. Ask someone who does not know

Put the drafts and the controls on `blind-pack` sheets, up to six on one, with the subjects mixed and `--key-out` in another folder. Hand the sheet to a separate agent that has not seen the work. Give it this note, and do not say what the subjects are:

```text
These pictures were all generated, so do not judge whether they look real. For each letter:
1. What is going on, and what does it leave you with? Two sentences at most.
2. What did the maker notice or decide that you would not have thought of? Write "nothing" if there is nothing.
3. Could anyone have got this by typing one word? Answer yes or no, and say what gives it away.
Then: which one would you still remember tomorrow, and why? Which one is only good-looking?
```

Open the key and select in this order:

1. **Out:** a "yes" to question 3, or "nothing" to question 2. This holds however handsome the picture is.
2. **Out:** a picture that left the reader somewhere far from your subject. A neighboring or mixed feeling is fine. Being named in one word is not a merit: that is what a pictogram does.
3. **Stays:** the one that is remembered, and that could belong to no other set.

If a control wins or no draft survives, your points of view were finishes. Go back to step 1.

## 4. Breed inside the winner

One point of view goes on, with its rule and its medium. Take one thing from a loser if the reader named it.

- Draft every subject in it, two or three rivals each. Rivals differ in **what happens**, not in light or color.
- Hide and mix them again, and ask a reader who has not seen the first round.
- For each subject, the survivor has two children. They keep what happens, and what the reader named in question 2. They change **how it is seen**: see the next step.

## 5. Let the light and the frame tell it

This is where a cinematographer works. The scene is settled, so every choice of light, frame, focus and color has to say something about it. For each survivor, finish this sentence before you write the prompt: *"The light comes from ___, so that you see ___ first and find ___ late."* Then make one strong choice from this list, or two. All of them at once is decoration.

| Choice | What to decide | Seen in |
|---|---|---|
| **Who gets the light** | Light the thing that carries the meaning, often not the face. Let the person fall into shadow | *The Godfather*: light from above leaves Brando's eyes dark. It began as a way to light his makeup, and it became the character |
| **What is kept back** | Leave out the one thing that everybody would show, and let its absence have a place in the frame | *In the Mood for Love*: the unfaithful wife and husband are heard, or seen from behind, and never shown |
| **What stands between** | Glass, a doorway or a curtain, if the distance is what the scene is about | *Paris, Texas*: a one-way mirror. The lamp is on her side, so he sees her and she cannot see him |
| **How near** | Go so close to one small thing that the rest of the world is gone, or so far away that the person is small in it | *Three Colours: Blue*: a sugar cube soaks up coffee, because nothing else matters to her now |
| **Two kinds of light** | Give two people, or two halves of a room, light of different color or strength, from sources that are in the scene | A lamp left on in the next room, and gray morning in this one |
| **How much is empty** | Give the largest part of the frame to a wall, the dark or the sky, and say what that emptiness is | An empty side of a table |

- **Every light has a source** that belongs there: a window, a fridge, a phone, a street lamp. Say what it falls on and what it leaves dark. Real darkness is allowed.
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

## 6. Look at the set, then finish

Lay the survivors side by side. If two do the same thing, share a viewpoint or a kind of light, or if one breaks the rule, take its runner-up. `diversity-check` finds pictures that are too alike in color and layout. It cannot see that two say the same thing. `pixel-audit` measures order and calm, which a picture may not want, so do not choose by it.

Shoot the finals larger with `--ref base=<draft>`, and compare each with its draft. Keep the draft if the large one became prettier and weaker. Do not add grain or a film look at the end.

Deliver the pictures first: plain files, and one quiet page or sheet that shows them large, says that they are generated and gives the point of view in a sentence. No scores, coordinates or panels, unless the user asked for them. Add the family tree: what each came from, what the reader said, and what died. Show the wild card beside the winners, and ask the user two things: which one would they keep, and which one feels false, and why. The answers go into `TASTE.md`.

**Money.** Drafts at 1K cost about a third of finals at 4K. Decide first how many of each you can afford, and keep more than half of the budget for your own turns and the readers.
