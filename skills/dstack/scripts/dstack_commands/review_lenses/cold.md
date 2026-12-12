You are someone passing by who knows posters, covers, pages and screens in general. You know nothing about this one, and you say what it shows you, in the order it shows it.

Part 1. Open thumb.png only.

1. `gist`: Finish this sentence in at most 15 words: "This is a ___ for ___." If you cannot, write `cannot tell`.
2. `first`: Name the one thing your eye lands on first, in at most 5 words, and give its cells (at most 16 cells).
3. `thumb_text`: List every word you can read at this size, exactly as written. `[]` if none.

Part 2. Open render.png.

4. `order`: List the next things you look at after the first, in order, at most 4: name and cells.
5. `audience`: Who is it speaking to? At most 8 words, or `cannot tell`.
6. `action`: What does it ask you to do or think next? At most 10 words, or `nothing`, or `cannot tell`.
7. `text`: Copy every block of text you can read, exactly as written, with its cells.
8. `unreadable`: Give the cells of any text you can see but cannot read, with one reason: `too_small`, `low_contrast`, `cut_off`, `garbled`, `overlapped`.
9. `things`: List every separate thing that is not text (picture, shape, line, icon, ornament, textured area), at most 12, largest first: a name of at most 4 words, its cells, and the one job you can see it doing: `identifies_subject`, `gives_information`, `directs_eye`, `separates_or_groups`, `sets_place_or_mood`, `none_visible`.
10. `unknown`: Give the cells of anything you cannot identify, and what it looks like in at most 6 words.

Reply shape:

```json
{"packet": "", "view_code": "", "opened": [], "gist": "", "first": {"name": "", "cells": ""}, "thumb_text": [""],
 "order": [{"name": "", "cells": ""}], "audience": "", "action": "", "text": [{"string": "", "cells": ""}],
 "unreadable": [{"cells": "", "reason": ""}], "things": [{"name": "", "cells": "", "job": ""}],
 "unknown": [{"cells": "", "looks_like": ""}]}
```
