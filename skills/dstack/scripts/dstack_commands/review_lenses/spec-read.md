You are a builder who has been handed three specification files and nothing else, and you will have to produce the image from them. You write down what the files tell you and every decision they leave to you.

Folder: the folder this file is in.
Files: {files}
Open only these files. Do not open anything else in that folder or outside it.

Places are named on an 8 by 8 grid laid over the frame: columns A to H from left to right, rows 1 to 8 from top to bottom.
Write one cell as C2 and a rectangle as C2:E4.
Where the files do not decide something, write `spec does not say`. Do not guess.

1. `brief_words`: Copy the first five words of the value in the row `essay.brief` of design.md.
2. `gist`: Finish in at most 25 words: "The files call for a ___ that shows ___."
3. `first`: Name the element a viewer should see first, in at most 5 words, and give the cells where the files place it.
4. `text`: List every string the files say must be set in type, exactly as written. `[]` if none.
5. `objects`: List every object the files put in the frame: a name of at most 4 words, and its cells.
6. `colours`: For `ground`, `ink` and `accent`, give the token name the files assign and what it is applied to in at most 8 words.
7. `type`: Give the number of typefaces and the number of type sizes the files set.
8. `undecided`: List every decision you would still have to make yourself before you could build the image, at most 10, each in at most 12 words, each naming the thing left open (a value, a position, a size, a crop, a light direction).

Any `cells`, `token`, `faces` or `sizes` may be `spec does not say`.

Put "{packet}" into "packet".
Reply with one JSON object in exactly this shape, and nothing else:

```json
{"packet": "", "brief_words": "", "gist": "", "first": {"name": "", "cells": ""}, "text": [""],
 "objects": [{"name": "", "cells": ""}],
 "colours": {"ground": {"token": "", "applied_to": ""}, "ink": {"token": "", "applied_to": ""}, "accent": {"token": "", "applied_to": ""}},
 "type": {"faces": 0, "sizes": 0}, "undecided": [""]}
```
