# Direct the moment worth keeping

A reader drags a cloud until it holds twice as much water. The number doubles. The cloud grows only a quarter wider. That's the interesting part. Leave the mountain in exactly the same place so they can see it.

Start with the line a person might say when it clicks. Keep it private. A cold reader should get there without being told what to feel. If the brief is a task, look for the instant doubt goes away. In a film it might be the instant a sound stops.

## Give two makers the same problem

Share the audience, claim, source facts, format and hard constraints. Give each maker a fresh context. Keep their approaches independent. If working alone, sketch both before finishing either. Spend the first pass on the difficult five seconds, one viewport or one scene. Keep a locked direction locked.

For the cloud, one maker could start at a cubic metre and pull back through a billion samples. Another could start with half a million kilograms suspended over a valley and let the reader change the volume. Both need the assumption of 0.5 g of liquid water per cubic metre. The two treatments let the reader reason in different directions.

For a concert poster, try the same dates and venue. One proof compresses the names until the final act breaks the column. Another leaves the middle of the bill empty for the silent interval the piece is built around. Shrink each to the size of a ticket. Which detail survives? Can you find the date?

## Find the language inside the subject

Take one reference apart. Describe where the eye lands, where it comes to rest and what makes it move. Pick one relationship to borrow. A worn book's outer margins may be twice the inner ones. That relationship could make a good page even if the leather, typeface and palette all change.

- **Write the line a viewer needs at this instant.** “Drag to double the volume” before the gesture. “Twice the volume, twice the water” when the hand stops. For a failed save, “Your note is here. Try again.” Confirm the note actually survived. Remove every line that merely narrates a visible control.
- **Compose with real extremes.** Set the longest name, largest amount and smallest viewport first. A numeral can dominate while its unit stays close. Give the caption enough contrast and breathing room to explain the number. If the face has beautiful letters and ambiguous digits, change the digits.
- **Spend contrast once.** Squint at the render. If the decoration wins, lower its contrast or remove it. If the page feels polite and forgettable, enlarge the consequential detail until something else has to leave. Try the quieter version beside it.
- **Break a pattern for a reason.** Repeat one spatial or temporal interval long enough to establish an expectation. Interrupt it where the story changes. Put it back. If the work says the same thing, the interruption was expendable.

## Write to the medium

**Nano Banana.** Describe a photograph someone could take. Give the material a test, the camera a reason to be there, and the empty space a job.

> From the waterline, frame the underside of a single yellow leaf. A bead hangs from its tip. The dark bank appears upside down inside the bead. Let the edge of the leaf cut across the top right. Below it, leave a hand's breadth of still black water for a line of type we'll add later.

Inspect the silhouette at thumbnail size and the refracted bank at full size. For the next pass, keep the tip and bank registered. Change just the bead to the instant after release. Specify which image supplies subject, material, light or composition. Inspect the exact outgoing request in [the darkroom](living-darkroom.md). Put the text in HTML when it must stay exact.

**HTML.** Start with the reading order. Put a real output beside its subject and a native input beside its consequence. Derive the drawing, the number, the unit and the accessible value from one state. Give the label room for the longest value so the control never moves under the hand. Let a narrow page recompose around the same relationship. Test a keyboard, coarse pointer, long copy, a failed request and a return visit as appropriate. Use [web studies](image-first-web.md) to decide a crop. Judge behavior in the live page.

**Three.js.** Name the thing a visitor can see only by changing viewpoint or acting. Arrange silhouettes before surfacing. Keep one spatial reference still. Frame the contact, then the gap, then the result. Give the viewer a way to break the mechanism and put it back. In the [cradle study](cinema-presentations.md), open the gap and replay the release. Inspect from the side and from the phone's starting view. If the answer needs a perfect frontal camera, try SVG.

**Motion.** Let the hand take control immediately. Derive each pose from time and input so dragging backward restores the same frame. Try three cuts of the same beat. Hold on the instant before contact, hold on the consequence, then cut the movement entirely. Choose the shortest one that leaves time to read the change. Reduced motion needs the same two states and the same answer. A pendulum accelerates under gravity. A numeric readout follows the input exactly.

**Film.** Write the last image first. Ask what would have to be visible earlier for that ending to matter. Keep one object, screen direction or sound continuous across the cut. Watch once muted, then listen without the picture. A shoreline erases a footprint. A pebble stays. Cut while the audience is looking for the toes. See [the six-second shot](directing-video.md).

## Challenge the strongest version

Keep original files separate. Freeze facts, delivery size, device scale, fonts, time, input and camera unless one of those is the variable. Capture matched views, primary proof first. Include the consequence and phone crop. For motion, also play both versions at speed. A sequence of stills can hide an awkward pause.

From the installed skill folder, with the project and these captures in place, run

```sh
cli=scripts/dstack_cli.py
python3 "$cli" review challenge story --mode read \
  --question "How much water does the cloud hold, and what happens when its volume doubles?" \
  --change "One growing cloud against a fixed ridge should make the change of scale legible." \
  --baseline old/start.png --candidate new/start.png \
  --baseline old/end.png --candidate new/end.png \
  --baseline old/phone.png --candidate new/phone.png
```

Pass each returned packet directory to a separate fresh reader. Give them just that directory. Ask them to read `readme.txt`, inspect every frame and write `reply.json`. The harness supplies readers. The CLI makes no model calls. Keep the project, private hypothesis, answer key and other reply out of view. Use isolated copies if a reader can browse the parent folder. Check the public question and the pixels for clues to authorship.

```sh
python3 "$cli" review verdict story "$challenge_id"
```

Use the id printed by the challenge. Filenames and image metadata stay out of both packets. Orders are reversed. Responses refer to X and Y, and each result includes its own label mapping. The first verdict freezes the votes. Changed source pixels or packet contents require a fresh comparison.

- **KEEP** means both readers chose the challenger and neither flagged a blocking defect in it. Test the live work and run the [review loop](review-loop.md).
- **TUNE** means the readers tied or disagreed. Keep the original. A disagreement alone cannot tell you whether order caused it.
- **REVERT** means the original won or a reader flagged a blocking defect in the challenger. If both versions fail, fix the defect before showing either as ready.

Take one valuable detail from the other version. Name the predicted improvement and test the new render against the strongest safe one. Stop after two attempts and show the evidence. Do not keep recruiting readers until a favourite wins. A user choice outranks a preference vote. Facts, access and task completion still need checking.

## Let the next piece learn

Run `review verdict story "$challenge_id" --final` after two clean rounds on the exact primary candidate with an approved spec and the same target. The other captures are checked for change. Test other states, timing and user tasks directly. Report whose preference you measured and what remains untested.

A vote settles one comparison. Ask whether a lesson should apply across the project only when it would change a future decision. Write a conditional rule in terms of the relationship that helped. “When size carries the claim, keep the viewpoint and a scale reference fixed” transfers to a glacier. “Use mountains” does not.

```sh
python3 "$cli" review verdict story "$challenge_id" \
  --adopt "When comparing sizes, keep the viewpoint and a scale reference fixed." \
  --user-words "$verbatim_approval"
python3 "$cli" pitch-worlds "Show the glacier retreating between the two surveys" \
  --project story --mode read
```

Use only actual approval. Adoption requires the same checks as `--final`. The latest three approved rules for this project and surface live in `.essay/language/read.json`. Remove an entry there to retire it. Omit `--project` for a fresh start. The local board returns the rules to the maker. Explicit Gemini authoring or generation from that board can send the rules. The original approval stays local. A new brief or a locked reference takes precedence. Occasionally challenge the rule itself.
