# Spec standard

Use this to judge a project spec (`<project>/aesthetics.md`, `<project>/design.md`, `<project>/taste.md`) before the user approves it. [Project spec](project-spec.md) says how to write one; [Review loop](review-loop.md) says how to have fresh readers check it.

## Pass test

A project spec passes when a designer, or a fresh model session, who has never seen the references or any render could produce an image that meets every rule using the three files alone.

## The no-guess rule

The spec fails if that builder must choose any of these:

- a colour value, or which colour takes which role;
- a typeface, a type size or a weight;
- the crop or the output size;
- where the first element sits;
- a material or a light direction;
- the words set in type.

Each must be a token with a value, or a rule with a number, a token or an identifier.

## Include

What can be seen in the pixels:

- colours with their roles and values;
- type;
- positions as shares of the frame;
- required text in double quotes;
- the objects on stage;
- the four intent rows, each naming something a viewer could point at.

## Exclude

What cannot be seen in the pixels: the tool, the model, prompt wording, layer names, file layout.

## What to check

These are examples, not a complete list.

- Each scene row's direction names visible objects.
- `intent.first` names one element that can be located.
- `intent.broken` names a rule and where the break shows.
- Every threshold cites an observation.
- No rule rests on a word that has no number, token or identifier behind it.

## User-owned

The intent rows, the thresholds and approval belong to the user. A reviewer may flag them. Only the user changes them.
