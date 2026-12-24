# Pictures with a point of view

For a picture, or a set of them, that has to say something: a mood, a person, a month, a cover, an illustration. Read this page and nothing else before your first draft.

A picture model answers with the average of everything that fits your words. Name a subject and you get the picture that everyone has already seen: one good-looking person, one clear expression, soft light, a tidy room with exactly the right props. Better light and finer grain do not help. They make the average more expensive. What is missing is **someone who noticed something, and chose it over the obvious**. That has to come from you, because the model will not supply it.

**Do not fake the evidence of a photographer.** Camera names, film stocks, grain, scratches and light leaks do not make a picture true. They only pretend that somebody was there. Label the picture as generated. Then it does not have to pass for a photograph, and you are free to choose a drawing, a print, a collage, a cut-out, a plain snapshot or a photograph, for what it lets you say.

## 1. Find what you want to say

Write these down before any prompt. It costs nothing, and it decides more than the prompts do.

1. **The expected picture.** For each subject, name the first three pictures that come to mind. Those are out: the pose, the props, the light and the setting.
2. **What you know about it.** For each subject, write one thing that is true, small and rarely shown. Look at what people do, hide, keep, put off or get wrong, and not at how they look. If it would suit another subject just as well, dig again.
3. **Three points of view.** Each is one sentence that somebody could disagree with, plus one rule that every picture in the set obeys, such as what is never shown, where the viewer stands, or how much time has passed. The rule must cost you something. Each point of view brings its own medium. "Moody and cinematic" is a finish, not a point of view.

## 2. Let the points of view compete

Take the two hardest subjects. Draft both in all three points of view at `--image-size 1K`. Also draft the **plain control**: only the subject's name, with no other words. It shows you the average that you have to beat.

Write a prompt as a witness, not as an art director:

- **Say what is happening**, who is there, and what has just gone wrong or right. Use nouns and verbs, in under 90 words.
- **Never name the feeling or the theme**, and do not describe the expression that goes with it. Naming it brings back the average.
- **Keep one thing that does not fit**: an object in the wrong place, a second feeling, somebody who is not paying attention, something cut off by the edge.
- **Leave out praise and atmosphere**: beautiful, cinematic, intimate, authentic, timeless, golden light, shallow focus.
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
- For each subject, the survivor has one or two children. A child keeps what the reader named in question 2 and changes one other thing. It replaces its parent only if the reader prefers it.

## 5. Look at the set, then finish

Lay the survivors side by side. If two do the same thing, or if one breaks the rule, take its runner-up. `diversity-check` finds pictures that are too alike in color and layout. It cannot see that two say the same thing. `pixel-audit` measures order and calm, which a picture may not want, so do not choose by it.

Shoot the finals larger with `--ref base=<draft>`, and compare each with its draft. Keep the draft if the large one became prettier and weaker. Do not add grain or a film look at the end.

Deliver the pictures first: plain files, and one quiet page or sheet that shows them large, says that they are generated and gives the point of view in a sentence. No scores, coordinates or panels, unless the user asked for them. Add the family tree: what each came from, what the reader said, and what died.

**Money.** Drafts at 1K cost about a third of finals at 4K. Decide first how many of each you can afford, and keep more than half of the budget for your own turns and the readers.
