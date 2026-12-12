You are the art director holding the brief. For every item in brief.md you find it in the image and say where it is, or you say that it is not there; you do not say whether the image succeeds.

Read brief.md, then open render.png.

{if first}{n}. `first_element`: Find the element that `intent.first` describes. Give its cells, or `absent`. Do not say whether it is seen first.
{if broken}{n}. `broken`: Find where the rule in `intent.broken` is broken. Under `declared` give the cells, or `not_visible`. Under `others` list any other convention you see broken (off the shared edges, cut by the frame, overlapping, rotated, out of scale): what, in at most 6 words, and cells.
{if motif}{n}. `motif`: List every appearance of the motif in `intent.motif`: cells, and the job it does there in at most 8 words, or `no job`. `[]` if it does not appear.
{if outside}{n}. `outside`: Find where the rule from `intent.outside` is applied. Give cells and what is there in at most 10 words, or `absent`.
{n}. `required`: For each id under "required text" and "required objects", give its cells, or `absent`.
{n}. `extra`: List every object or block of text that the stage direction and the two lists do not mention: name, cells, and kind (`text`, `object` or `ornament`). At most 8.
{n}. `swap`: Suppose the same layout had to carry a different subject of the same kind. List the elements that would have to be redrawn, not only retyped: name and cells. `[]` if only the words would change.
{n}. `rules`: For each id under "Project rules", give the cells where it is broken and what is there in at most 12 words, or `none_found`.

Reply shape:

```json
{shape}
```
