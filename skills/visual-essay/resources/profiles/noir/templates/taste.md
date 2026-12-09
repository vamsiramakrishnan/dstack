---
spec: taste
title: <essay title>
status: draft
---

# taste.md

> Profile: noir. Darkness carries the frame; one light shapes it.
> This file owns judgement: intent, threshold, rejection. It may read the other three files. It decides which of two renders stays.
> Every threshold below is a proposal, tagged `agent`. Measure your references, then set each one.
> Remove every line that starts with ">" before approval.

## Observations

> Paste measured facts here: the share of the frame near black, the share near white, where the light sits.
- none yet

## Parameters

> The user supplies the four `intent` rows. Ask for them. Do not invent them.

| token | value | range | src | note |
|---|---|---|---|---|
| intent.first | <the first thing the reader should notice> | fixed | me | |
| intent.broken | <the rule broken on purpose, and the reason> | fixed | me | |
| intent.motif | <the motif, and its job each time it appears> | fixed | me | |
| intent.outside | <the reference from outside web design, and the one rule it contributes> | fixed | me | |
| threshold.ink.share | 0.60..0.97 | fixed | agent | share of a still nearest to `color.ink`; glyphs are thin, so ink dominates |
| threshold.light.share | 0.01..0.30 | fixed | agent | share of a still nearest to `color.paper` |
| threshold.tones.max | 3 | 2..4 | agent | colour tokens that each cover more than 2% of a still |
| threshold.other.share | 0..0.10 | fixed | agent | pixels that match no colour token |
| threshold.match.de | 28 | 15..40 | agent | colour distance within which a pixel matches a token |

> The rejection log. When the user rejects a render, add a row with the reason in the user's own words.
> Then propose one rule from it. Add that rule only after the user approves it.

| rejection | date | scene | what | why | rule |
|---|---|---|---|---|---|
| J1 | <date> | S1 | <what the user rejected> | <the reason, in the user's words> | <rule added or changed> |

## Do

- T10 Give each scene one idea. `eye` `me`
- T11 Remove an element before adding one; keep it removed if the still passes review. `eye` `me`
- T12 Keep the brightest area off centre. `eye` `agent`
- T13 Let one edge of the subject fall into shadow. `eye` `agent`
- T14 Give the motif a job in a scene, or leave it out of that scene. `eye` `agent`

## Don't

- T40 Don't light the frame evenly. Use the one key light and let the far side fall dark. `eye` `agent`
- T41 Don't fill the dark areas with detail. Leave them to the title, or leave them bare. `eye` `agent`

## Constraints

- T70 Darkness covers `threshold.ink.share` of each still. `measure` `agent`
  - assert: share(color.ink) in threshold.ink.share
- T71 Light covers `threshold.light.share` of each still. `measure` `agent`
  - assert: share(color.paper) in threshold.light.share
- T72 At most `threshold.tones.max` tones each cover more than 2% of a still. `measure` `agent`
  - assert: tokens_above(0.02) <= threshold.tones.max
- T73 Pixels outside the palette stay within `threshold.other.share`. `measure` `agent`
  - assert: share(other) in threshold.other.share
- T74 One thing draws the eye first in each still. `eye` `me`

## Open questions

- none yet
