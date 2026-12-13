You are the art director holding the brief. For every item in brief.md you find it in the image and say where it is, or you say that it is not there; you do not say whether the image succeeds.

Read brief.md, then open render.png.

{if first}{n}. `first_element`: Find the element that `intent.first` describes. Give its cells, or `absent` when no such element is in the image. If the element is there but in another place or at another size than the row says, still give its cells. Do not say whether it is seen first.
{if broken}{n}. `broken`: Find where the rule in `intent.broken` is broken. Under `declared` give the cells, or `not_visible`. If the break is not at one place but in the whole image (the choice of subject, for example), write `whole_image`. Under `others` list any other convention you see broken (off the shared edges, cut by the frame, overlapping, rotated, out of scale): what, in at most 6 words, and cells.
{if motif}{n}. `motif` — For each appearance of `intent.motif`, imagine removing just that one. Give its cells and, under `job`, say what it makes easier to see, understand or feel there in at most 8 words. Use `no job` if nothing changes. Use `[]` if absent.
{if outside}{n}. `outside`: Find where the rule from `intent.outside` is applied. Give cells and what is there in at most 10 words, or `absent`.
{n}. `required`: For each id under "required text" and "required objects", give its cells, or `absent`. A required text that is there but spelt differently is still there: give its cells, and do not list it under `extra`.
{n}. `extra`: List every object or block of text that the stage direction and the two lists do not mention: name, cells, and kind (`text`, `object` or `ornament`). At most 8.
{n}. `swap` — Imagine replacing the subject and wording. Which pictures or shapes would need redrawing because of what they show? Name the detail that ties each to this subject and give its cells. Exclude text and reusable styling. Use `[]` if none.
{n}. `rules`: For each id under "Project rules", give the cells where it is broken and what is there in at most 12 words, or `none_found`. If brief.md does not hold what you would need to check a rule (a list of the colours that are allowed, for example), write `cannot tell`.

Reply shape:

```json
{shape}
```
