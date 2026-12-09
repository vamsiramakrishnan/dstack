---
spec: taste
title: <essay title>
status: draft
---

# taste.md

> This file owns judgement: intent, threshold, rejection.
> It may read the other three files. It decides which of two renders stays.
> Every row and rule below is an example. Remove every line that starts with ">" before approval.

## Observations

- O1 [human-md.ai] In the opening still, the wall colour covers 63% of the frame and the floor covers 23%.
- O2 [human-md.ai] The accent covers 0.9% of the frame.
- O3 [human-md.ai] Five colours each cover more than 2% of the frame.
- O4 [human-md.ai] The subject stands at 0.65 of frame width and faces the empty side.
- O5 [human-md.ai] One object crosses the left edge of the frame.
- O6 [human-md.ai] One mark recurs with a job: an orange dot is the full stop in the title and the marker in the header.

## Parameters

> The user supplies the four `intent` rows. Ask for them. Do not invent them.

| token | value | range | src | note |
|---|---|---|---|---|
| intent.first | <the first thing the reader should notice> | fixed | me | |
| intent.broken | <the rule broken on purpose, and the reason> | fixed | me | |
| intent.motif | <the motif, and its job each time it appears> | fixed | me | |
| intent.outside | <the reference from outside web design, and the one rule it contributes> | fixed | me | |
| threshold.field.share | 0.50..0.78 | fixed | O1 | share of a still in `color.field`, while the wall stands |
| threshold.accent.share | 0..0.02 | fixed | O2 | share of a still in `color.accent` |
| threshold.colours.max | 5 | 3..6 | O3 | colour tokens that each cover more than 2% of a still |
| threshold.subject.x | 0.60..0.70 | fixed | O4 | centre of the accent, as a share of frame width |
| threshold.other.share | 0..0.15 | fixed | agent | pixels that match no colour token |
| threshold.match.de | 28 | 15..40 | agent | colour distance within which a pixel matches a token |

> The rejection log. When the user rejects a render, add a row with the reason in the user's own words.
> Then propose one rule from it. Add that rule only after the user approves it.

| rejection | date | scene | what | why | rule |
|---|---|---|---|---|---|
| J1 | <date> | S1 | <what the user rejected> | <the reason, in the user's words> | <rule added or changed> |

## Do

- T10 Give each scene one idea. `eye` `me`
- T11 Remove an element before adding one; keep it removed if the still passes review. `eye` `me`
- T12 Place the subject off centre, facing the empty side. `eye` `O4`
- T13 Let one object cross the frame edge in each scene. `eye` `O5`
- T14 Give the motif a job in a scene, or leave it out of that scene. `eye` `O6`
- T15 Cast every painted shadow in one direction. `eye` `agent`

## Don't

- T40 Don't centre and mirror a layout. Use T12. `eye` `O4`
- T41 Don't fill the empty side of the frame. Leave it to the title, or leave it bare. `eye` `O4`

## Constraints

- T70 The field colour covers `threshold.field.share` of each still in which the wall stands. `measure` `O1`
  - assert: share(color.field) in threshold.field.share
  - scope: S1
- T71 The accent covers `threshold.accent.share` of each still. `measure` `O2`
  - assert: share(color.accent) in threshold.accent.share
- T72 At most `threshold.colours.max` colours each cover more than 2% of a still. `measure` `O3`
  - assert: tokens_above(0.02) <= threshold.colours.max
- T73 Pixels outside the palette stay within `threshold.other.share`. `measure` `agent`
  - assert: share(other) in threshold.other.share
- T74 One thing draws the eye first in each still. `eye` `me`
- T75 The accent sits off centre, within `threshold.subject.x`. `measure` `O4`
  - assert: centroid_x(color.accent) in threshold.subject.x

## Open questions

- none yet
