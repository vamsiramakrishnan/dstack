# Spec format

The four files are Markdown with a strict grammar. `essay.mjs validate` parses them and reports each defect as `file:line code message`. `essay.mjs explain <code>` describes a code.

This file covers what goes into the spec files. `INTERFACES.md`, next to it, covers what the generated modules, the layers, the page and the checks exchange.

## Ownership

One namespace has one owner. A file may read tokens only in the direction shown.

| file | answers | owns (token namespaces) | may read | rule IDs |
|---|---|---|---|---|
| aesthetics.md | What does it look like? | color, type, material, surface, shadow, light, space, radius | no other file | A |
| design.md | What is on screen, and where? | essay, viewport, layout, scene, object, build | aesthetics.md | D |
| motion.md | How does it change with scroll? | scroll, ease, dur, stagger, overlap, hold, idle, sprite, cam, capture | design.md | M |
| taste.md | Which of two renders stays? | intent, threshold, rejection | all three | T |

The validator rejects a token in the wrong file (P02), a read against the direction (R10), one assertion in two rules (X01), two rules that contradict (X02), and a name that one rule requires and another forbids (X04). Write the files in read order: aesthetics, design, motion, taste.

## File skeleton

```markdown
---
spec: aesthetics
title: Cobalt room
status: draft
---

## Observations
## Parameters
## Do
## Don't
## Constraints
## Open questions
```

`spec` must match the file name. `status` is `draft` or `approved`. All six sections are required. A `## Notes` section may hold prose; the machine ignores it. A line that starts with `>` is a template instruction and must be removed before approval.

## Observations

```markdown
- O1 [human-md.ai] The wall is one colour, #0b41c2, and the floor is one colour, #d1c2af.
```

`- O<n> [reference] fact`. State what can be measured or pointed to. `essay.mjs observe <image>` prints measured facts for a reference image, and `essay.mjs draft <image...> --brief "..."` writes them, with tokens and thresholds that cite them, into draft spec files. Each observation should be cited by a token or a rule in the same file (O02).

## Parameters

A token table has one value per row:

```markdown
| token | value | range | src | note |
|---|---|---|---|---|
| dur.base | 0.5 | 0.25..0.9 | O3 | |
```

A namespace table has one token per cell. Its first header cell is the namespace, so this row defines `type.display.family`, `type.display.weight` and `type.display.size`. Columns named `src`, `note`, `use` and `role` hold metadata.

```markdown
| type | family | weight | size | src |
|---|---|---|---|---|
| display | Bricolage Grotesque | 800 | clamp(48px, 7vw, 140px) | O4 |
```

Scenes use the same form: `| scene | direction | text | objects | accent |`, one row per scene (S1, S2 …). An optional `span` column gives the scene's share of progress, such as `0..0.4`.

Value types

| type | example |
|---|---|
| colour | `#0b41c2` |
| number, with an optional unit | `0.5`, `1.7s`, `24px`, `-0.045em`, `200vh`, `15%`, `0deg` |
| size | `1440x900` |
| interval | `0.55..0.70` |
| easing curve | `0.62, 0, 0.22, 1`, `linear`, `steps(5)` |
| CSS length | `clamp(48px, 7vw, 140px)` |
| list | `[0, 0.25, 0.5, 0.75, 1]` |
| text | anything else |

`color.*` must be a colour, `ease.*` an easing, `dur.*` and `stagger.*` numbers, `viewport.*` a size, `threshold.*` a number or an interval.

Range: `fixed`, `a..b`, `>=a`, `<=b`, or `one-of: x, y`. The value must sit inside its range (P05).

`src` is an observation ID from the same file, `me` (the user said it) or `agent` (the agent proposes it). A file cannot be approved while any `agent` entry remains (A01).

## Rules

```markdown
- A42 Don't light the scene. Use `material.model` and the painted shadows of A11. `code` `O5`
  - assert: no-ident DirectionalLight, shadowMap, MeshStandardMaterial
  - scope: S1, S2
```

- ID: the file's letter and a number. Do: 10 to 39. Don't: 40 to 69. Constraints: 70 to 99.
- Text: 20 words or fewer. No adjective such as clean, modern or cinematic (R04). A Don't names its replacement in a second sentence (R05).
- The line ends with one check tag and one src tag.
- `assert:` holds one or more assertions, separated by `;`. `scope:` limits a rule to some scenes.

Check kinds

| tag | verified by | when |
|---|---|---|
| `spec` | `validate`, from the tokens alone | on every save |
| `code` | `lint`, from the parsed source | on every write, and before the agent stops |
| `measure` | `measure`, from stills and the capture run | after `capture` |
| `eye` | a reviewer who sees images only | `review-verify` checks the verdict |

`spec`, `code` and `measure` rules need an `assert:` line. An `eye` rule takes none (R06).

## Assertion language

An assertion compares a quantity with a bound: `<quantity> <= | >= | == | != | < | > <value>`, or `<quantity> in [a, b]`, or `<quantity> in <interval token>`. Put spaces around `+ - * /`. A bare token name is its number: a length is its px value at `viewport.desktop`, and a percentage is a fraction.

| kind | function | value |
|---|---|---|
| spec | `contrast(color.a, color.b)` | WCAG contrast ratio |
| spec | `count(color.*)` | tokens that match the pattern |
| spec | `distinct(type.*.family)` | distinct values among them |
| spec | `equals(color.*, "#000000")` | tokens with that value |
| spec | `ratio(x, y)` | x divided by y |
| code | `uses(Name)` | identifiers, properties and imports with that name |
| code | `imports("module")` | imports whose module path contains the text |
| code | `calls(name)` | calls of that function or method |
| code | `news(Name)` | `new Name(…)` expressions |
| code | `assigns(prop, Value)` | assignments `x.prop = … Value …` |
| code | `literals(hex)`, `literals(ease)`, `literals(duration)` | literals of that class outside the generated tokens |
| code | `mentions("text")` | strings, CSS and HTML lines that contain the text |
| code | `deps()`, `pinned(name)` | runtime dependencies in package.json; 1 when a version is exact |
| measure | `share(color.field)`, `share(other)` | share of a still nearest to that colour token; `other` matches none |
| measure | `tokens_above(0.02)` | colour tokens that each cover more than that share |
| measure | `centroid_x(color.accent)`, `centroid_y(color.accent)` | centre of the pixels nearest that token, from 0 at the left or top edge to 1 |
| measure | `touches_edge(color.accent)` | 1 when pixels nearest that token reach the outer 1% of the frame |
| measure | `lightness_mean`, `lightness_p05`, `lightness_p95` | lightness of one still, from 0 to 1: the mean, and the 5th and 95th percentiles |
| measure | `chroma_p95` | the 95th percentile of Lab chroma in one still; a grey frame gives a value near 0 |
| measure | `deterministic`, `reversible`, `reduced_static`, `interface` | 1 or 0, from the capture run |
| measure | `draw_calls`, `triangles`, `text_words`, `load_kb`, `frame_ms_p95` | numbers from the capture run |

A rule that calls a pixel function or reads a still value runs once per still. A rule that reads only run values runs once per capture. `INTERFACES.md` says how each run value is measured. A value that the run could not measure makes its rule "not measured", which is reported and does not fail. A `centroid` of a colour that is absent from a still makes the rule "not applicable" to that still.

Short forms for code rules

| short form | means |
|---|---|
| `no-ident A, B` | `uses(A) == 0; uses(B) == 0` |
| `no-module m` | `imports(m) == 0` |
| `require-call f` | `calls(f) >= 1` |
| `require-assign prop = Value` | `assigns(prop, Value) >= 1` |
| `no-literal hex, ease, duration` | `literals(…) == 0` for each |

## Variants

A variant is a file `variants/<name>.md` that overrides token values. It changes no code. The page shows it at `?v=<name>`.

```markdown
---
variant: warm
note: a rust wall and a lower horizon
---

| token | value |
|---|---|
| color.field | #8f3b1f |
| layout.horizon | 0.72 |
```

The name holds lower-case letters, digits and hyphens. Each row names a token that a spec file defines (V01), with a value of that token's type (V02). A value outside the token's range is allowed while variants are compared, and it is reported (V03).

`essay.mjs capture --variants` writes one sheet per scene with the base look and every variant side by side. `essay.mjs measure --variants` reports which variant breaks which `measure` rule. `essay.mjs variant pick <name>` writes the chosen values into the spec files with src `me`. A file that was approved returns to `draft`.

## What the page must do for the checks

`INTERFACES.md` section 3 holds the full list. In short: `?p=0.35` renders one still at that progress with idle motion frozen; the page sets `document.documentElement.dataset.essayReady = '1'` after the first complete frame; `window.__essay` exposes `seek(p)` and `stats()`; the essay text sits in `<article>`, `<main>` or an element with `data-essay-text`. A page that calls `createEssay` from `src/essay.js` meets all but the last of these.

## Generated files (never edit)

| file | from |
|---|---|
| `src/tokens.js`, `src/tokens.css` | `compile`; carry the spec hash, so a stale copy is detected (G01) |
| `src/variants.js` | `compile`, from `variants/*.md` |
| `.essay/spec.json`, `.essay/checks.json` | `compile` |
| `.essay/review-packet.md`, `.essay/review-packet-motion.md` | `compile` |
| `.essay/run.json`, `.essay/last-lint.json`, `.essay/last-measure.json` | `capture`, `lint`, `measure` |
| `.essay/stage`, `.essay/profile` | `stage`, `init` |
| `.essay/ledger.jsonl` | every check and decision appends one line; `stats` reads it |
| `handoff/` | `handoff` |

`src/essay.js` and `src/timeline.js` are the runtime. `init --scaffold` copies them. They are not generated, and the hooks ask the user before the agent changes them.

## Diagnostic codes

| code | meaning |
|---|---|
| F01 F02 F03 | frontmatter missing; `spec` does not match the file; bad `status` |
| S01 S02 S03 S04 | section missing; line in a rule section is not a rule; template instruction left in; unknown table |
| P01 P02 P03 | token name malformed; namespace belongs to another file; token defined twice |
| P04 P05 P06 | value has the wrong type; value outside its range; range malformed |
| P07 P08 P09 | token is both value and group; src missing or unknown; placeholder not filled |
| R01 R02 | rule ID malformed, out of range or duplicated; check tag or src tag missing |
| R03 R04 R05 | text over 20 words; text depends on an adjective; Don't names no replacement |
| R06 R07 R08 | assert missing, or present on an eye rule; assertion does not parse; function outside its check kind |
| R09 R10 R11 | unknown token; read against the direction; unknown scene in scope |
| O01 O02 | observation ID duplicated; observation never cited |
| X01 X02 X03 X04 X05 | same assertion twice; contradiction; same quantity constrained twice; required and forbidden; spec assertion fails |
| A01 A02 A03 | approved file has `agent` sources; has open questions; rows unchanged from the template |
| E01 G01 | over half the rules need a reviewer; generated tokens are stale |
| V01 V02 V03 | variant is malformed or names an unknown token; variant value has the wrong type; variant value is outside its token's range |
