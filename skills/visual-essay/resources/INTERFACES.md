# Interfaces

An essay project has six interfaces. Each interface is a fixed shape between two parts of the project. Each has a check, and the check fails when the shape is broken.

A part behind an interface can change without a change on the other side. So a new look costs token values, a new renderer costs one layer, and a new requirement costs one rule.

| # | between | the fixed shape | the check |
|---|---|---|---|
| 1 | the spec files and the source | generated token modules | `lint` finds literals; `validate` finds stale modules (G01) |
| 2 | the clock and the layers | the layer interface | `lint` (M46 to M48); `capture` (`deterministic`, `reversible`, `reduced_static`) |
| 3 | the page and the checks | the page interface | `capture` (`interface`) |
| 4 | a check and the next decision | exit codes, result files, the ledger | `gate`, `stage`, `stats` |
| 5 | a capability and an essay | recipes and profiles | the recipe's own rules, once they are in the spec |
| 6 | Antigravity and Claude Design | the hand-off bundle and `tokens.json` | `validate` and `import-tokens` on return |

Commands below are written `essay <command>`. The full form is `node <skill folder>/scripts/essay.mjs <command>`.

## 1. Spec files to source: tokens

`essay compile` writes three modules. The source takes every value from them.

| module | exports |
|---|---|
| `src/tokens.js` | `tokens`, a nested object, also the default export; `scenes`, one object per scene row; `specHash` |
| `src/tokens.css` | one custom property per token: `color.field` becomes `--color-field` |
| `src/variants.js` | `variants`: one entry per file in `variants/`, each with `note`, `js` and `css` overrides |

A spec value appears in the modules as follows.

| value in a spec file | in `tokens.js` | in `tokens.css` |
|---|---|---|
| colour `#0b41c2` | `'#0b41c2'` | `#0b41c2` |
| number, alone or with `s`, `ms`, `deg`, `x`: `0.5`, `1.7s` | the number: `1.7` | `1.7s` |
| number with any other unit: `24px`, `200vh`, `15%` | a string: `'24px'` | `24px` |
| size `1440x900` | `{ w: 1440, h: 900 }` | none |
| interval `0.55..0.70` | `[0.55, 0.7]` | none |
| easing curve `0.62, 0, 0.22, 1` | `[0.62, 0, 0.22, 1]` | `cubic-bezier(0.62, 0, 0.22, 1)` |
| `linear`, `steps(5)`, `clamp(48px, 7vw, 140px)` | a string | the same text |
| list `[0, 0.25, 0.5]` | an array | none |
| text | a string | the text, when it is short and plain |

The namespaces `essay`, `intent` and `rejection` hold prose and stay out of both modules. Scene rows are exported as `scenes`.

Three rules hold this interface.

1. The source contains no colour, easing or duration literal. `lint` checks this through A40, M10 and M40.
2. Nobody edits a generated module. Each one carries the spec hash, so `validate` reports G01 when a spec file changed after the last compile. The PreToolUse hook denies a write to a generated module.
3. A spec edit recompiles the modules. The PostToolUse hook does this, and `essay compile` does it by hand.

## 2. Clock to layers: the layer interface

`src/essay.js` is the runtime. It turns the scroll position into one number, progress `p` from 0 to 1. It applies the timeline at `p` and then asks each layer to draw. `src/main.js` names the layers:

```js
createEssay({ tokens, scenes, variants, layers: [sceneLayer(canvas), typeLayer(stage)] });
```

A layer is an object with these members.

| member | required | when the runtime calls it | what it does |
|---|---|---|---|
| `name` | yes | never | a short name such as `'three'` or `'dom'` |
| `init(ctx)` | yes | once, in array order; a returned promise is awaited | builds the layer and adds its tracks to `ctx.timeline` |
| `resize(width, height)` | no | at start and on every window resize | takes the stage size in CSS pixels |
| `render(frame)` | no | once per frame, after the timeline has set every track | draws the frame |
| `stats()` | no | when a check asks | returns numbers such as `{ draw_calls, triangles }` |

`ctx` holds what a layer may read.

| field | value |
|---|---|
| `tokens` | the token object, with the active variant's overrides already applied |
| `scenes` | the scene rows of design.md |
| `timeline` | the one timeline of the essay |
| `unit` | timeline seconds per scene, from `scroll.units` |
| `frozen` | true for a still (`?p=`) and for `?freeze=1` |
| `reduced` | true when the reader prefers reduced motion |
| `sceneStart(id)` | the timeline time at which that scene starts |

`frame` holds two fields. `p` is progress from 0 to 1. `now` is wall-clock milliseconds for idle motion, and it is `null` when idle motion must hold still.

A layer animates by adding tracks:

```js
timeline.track(from, [{ at, duration, ease, to }, …], (value) => { mesh.position.x = value; });
```

`from` is the value before the first key. `at` and `duration` are timeline seconds. `ease` is an `ease` token: four numbers, or a string. The timeline runs every string easing as linear.

A layer keeps four rules. The first three are checked when the file is written, and all four are checked again by `capture`.

| rule | checked at write time by | checked by `capture` through |
|---|---|---|
| Draw from `frame.p` and from tracks. Never read the scroll position. | M46 | `reversible` |
| Never start a frame loop. The runtime calls `render`. | M47 | `deterministic`, `reversible` |
| Never call `Math.random`. Vary instances with a hash of their index. | M48 | `deterministic` |
| Use `frame.now` for idle motion only, and hold still when it is `null`. | none | `deterministic`, `reduced_static` |

The runtime is the skill's own code. `lint` does not apply the rules to it, and the PreToolUse hook asks the user before the agent changes it.

A second renderer enters as one more layer in the `layers` array, with its own canvas or DOM node. The runtime and the other layers do not change. The skill ships and tests two kinds of layer: a three.js layer and a DOM layer.

## 3. Page to checks: the page interface

The checks never read the source to learn what the page shows. They load the page and use the following.

| the page must | which check uses it |
|---|---|
| render one still at `?p=<0..1>`, with idle motion frozen | every still |
| apply a variant's overrides at `?v=<name>` | `capture --variants` |
| run live with idle motion frozen at `?freeze=1` | `reversible` |
| set `document.documentElement.dataset.essayReady = '1'` after the first complete frame | every still; `capture` waits 6 s for it |
| expose `window.__essay` with `layers`, `variant`, `progress`, `seek(p)` and `stats()` | `interface`, `draw_calls`, `triangles` |
| keep the essay text in an element with `data-essay-text`, or in `<article>` or `<main>` | `text_words` |
| draw the scene into a `<canvas>` | `reduced_static` |

The runtime provides the first five when the page calls `createEssay`. The page author provides the last two.

`essay capture --url <url>` writes these files.

| file | content |
|---|---|
| `review/<viewport>/<scene>-<percent>.png` | one still per scene at each fraction in `capture.stills` |
| `review/<viewport>/transition-<Sa>-<Sb>.png` | `capture.transition` frames across a scene boundary, tiled left to right |
| `review/<viewport>/<variant>/<scene>-050.png` | with `--variants`: one still per scene for each variant |
| `review/<viewport>/variants-<scene>.png` | with `--variants`: the base look, then each variant, left to right |
| `.essay/run.json` | the run values below |

Run values come from the first viewport in design.md.

| value | it is 1, or it holds | how `capture` measures it |
|---|---|---|
| `interface` | 1 when every still set the ready flag and exposed `seek` and `stats` | a probe at every still |
| `deterministic` | 1 when one progress value, captured twice, gives identical pixels | two stills at the middle of the first scene |
| `reversible` | 1 when scrolling to 80% and back to 40% matches the still at 40% | at most 0.5% of pixels differ by more than 12 levels |
| `reduced_static` | 1 when scrolling does not change the canvas for a reader who prefers reduced motion | at most 0.1% of canvas pixels differ after a scroll to 50% |
| `draw_calls`, `triangles` | the largest value that any still reported | `stats()`, summed across layers |
| `text_words` | the word count of the essay text element | the live page |
| `load_kb` | the size of the first load | a production build only; a dev server gives `null` |
| `frame_ms_p95` | the 95th percentile frame time during a 3 s scroll through the essay | `--headed` only; headless Chrome gives `null` |

`essay measure` then reads each still of the base look. It assigns every sampled pixel to the nearest colour token, by distance in Lab colour space. A pixel farther than `threshold.match.de` from every token counts as `other`. `resources/FORMAT.md` lists the functions a `measure` rule can call.

`essay measure --variants` also reads the stills of each variant, and it measures them against the variant's own values. This comparison is not saved as the result of the base look, and it never counts in `gate`, in `stage next` or in the ledger's count of failing rules. A variant that was not picked therefore cannot fail a later stage.

A rule can end in one of four ways on a still: pass, fail, "not measured" (the capture could not produce the value) and "not applicable" (the rule asks where a colour sits, and the still does not contain that colour). Only a fail makes `measure` exit with 1.

## 4. Check to decision: results and the ledger

Every command exits with 0 when it passes, 1 when a check fails, and 2 when it could not run.

| command | reads | writes | exits with 1 when |
|---|---|---|---|
| `validate` | the four spec files, `variants/` | nothing | a spec error exists |
| `lint` | `src/`, `index.html` | `.essay/last-lint.json` | a `code` rule fails |
| `measure` | `review/`, `.essay/run.json` | `.essay/last-measure.json` | a `measure` rule fails |
| `review-verify` | `.essay/verdict.json` | nothing | the verdict is incomplete, an `eye` rule fails, or the reviewer prefers A |
| `gate` | `validate` and `lint`; with `--full`, also `measure` and the verdicts | one ledger line | a check fails and the stage blocks |
| `stage next` | what the current stage requires | `.essay/stage` | a requirement is unmet |

The stage decides whether a failure stops work.

| stage | goal | a failing check | leave the stage when |
|---|---|---|---|
| sketch | choose the look; vary tokens, not code | informs | aesthetics.md has no errors and the user approved it |
| block | place plain boxes on the timeline; judge timing only | informs | design.md and motion.md are approved; a capture reports `deterministic == 1` and `interface == 1` |
| refine | build one scene at a time | blocks | taste.md is approved; `validate`, `lint` and `measure` pass on the current spec |
| polish | add assets and effects; capture a production build | blocks | `gate --full` passes; this is the last stage |

"Informs" means that `gate` prints the failures and exits with 0, the hooks let a failing write through, and the agent receives the failures as a message before its next turn. "Blocks" means that `gate` exits with 1, the PreToolUse hook denies the write, and the Stop hook keeps the agent working, three times at most. `gate --block` exits with 1 on a failure in every stage, and `gate --strict` also counts warnings as errors.

Four protections hold in every stage. A write to a generated module is denied. A write to an approved spec file asks the user. A write that marks a spec file as approved asks the user, and it is denied while `agent` sources or open questions remain. A write to the runtime asks the user.

A review compares two sides. A is the last kept state, in `.essay/baseline/`. B is the new state, in `review/`. The first capture creates the baseline, and after that only `essay log … --kept` replaces it.

A reviewer's verdict is a file with a fixed shape. `essay review-packet` prints the prompt that asks for it.

```json
{ "kind": "still", "scene": "S1", "a": ".essay/baseline/desktop/S1-050.png", "b": "review/desktop/S1-050.png",
  "first_seen": { "a": "…", "b": "…" }, "prefers": "B", "remove": "none",
  "rules": { "T10": { "pass": true, "why": "…" } } }
```

A motion verdict replaces `b`, `first_seen` and `remove` with `sheet`, `moves_together` and `no_role`. `rules` must hold every `eye` rule in scope, and a failed rule needs a `why`.

The ledger is the file `.essay/ledger.jsonl`. Each check and each decision appends one line. Every line holds `at`, `stage` and `event`.

| event | written by | other fields |
|---|---|---|
| `gate` | `gate` | `ok`, `failures`, `full`, `rules` |
| `measure` | `measure` | `ok`, `failed`, `rules`, `variants` |
| `review` | `review-verify` | `kind`, `ok`, `rules` |
| `change` | `log "<change>" --rule <ID> --kept` or `--reverted` | `text`, `rule`, `kept`; `--kept` also replaces the baseline |
| `deny` | the PreToolUse hook | `file`, `rules` |
| `hold` | the Stop hook | `failures`, `rules` |
| `stage` | `stage next`, `stage <name>` | `from`, `to`, `forced` |
| `variant` | `variant pick` | `name`, `tokens` |

`essay stats` reads the ledger and reports the changes kept and reverted, the gate runs that failed, the writes denied, the stops held, the reviews that failed, and the rules that failed most often. `essay stats --json` gives the same figures as data. The ledger never blocks work: a line that cannot be written is skipped.

## 5. Capability to essay: recipes and profiles

A recipe is one tested capability. It is a folder `resources/recipes/<name>/` with a module and a `recipe.md`.

| part of `recipe.md` | content |
|---|---|
| frontmatter `recipe`, `layer`, `does`, `cost`, `needs` | the name, the kind of layer it serves, one sentence on what it does, its cost per frame, and the recipes it depends on |
| When to use | the case it fits |
| Use | the import and the call, with tokens as arguments |
| Tokens to add | rows for the spec file that owns them |
| Rules to add | rules, with assertions, for the spec file that owns them |
| Limits | what it does not do |

`essay recipe add <name>` copies the module, and the modules it needs, into `src/recipes/`. It does not edit a spec file. The agent adds the recipe's tokens and rules to the spec, tagged `agent`. The validator then checks them and the user confirms them. A capability therefore enters an essay through the same checks as any other change.

| recipe | does | cost per frame |
|---|---|---|
| `post` | a chain of full-frame passes for WebGLRenderer | 1 draw call per pass |
| `mono-grade` | grades the frame to monochrome, with a contrast curve and stepped grain | 1 pass |
| `ascii-pass` | draws the frame as glyphs from one atlas | 1 pass |
| `gltf-scrub` | loads a glTF scene and sets its clips and camera from progress | the scene's own draw calls |
| `instanced-field` | draws a grid of quads, such as rain, in one call | 1 draw call |
| `clip-reveal` | hides the part of an object beyond a plane | none |
| `p5-faceplate` | mounts an opaque `512×320` deterministic 2D/p5.js `THREE.CanvasTexture` onto a 3D face (+`0.018` Z-offset, primary-only SwiftShader redraw) | 1 draw call (2 triangles) per faceplate |

A profile is a set of four templates and a scaffold for one look. `essay init --profile <name> --scaffold` copies them and records the name in `.essay/profile`.

*(Note: `createEssay` also exposes `window.renderAt(t)` alongside `window.__essay.seek(p)` so stateless MP4 exporters such as `vstudio render-mp4` can master Director's Cut video directly without custom glue.)*

| profile | look | scaffold |
|---|---|---|
| `flat` | unlit planes, an orthographic camera, painted shadows | `resources/templates/`, `resources/scaffold/` |
| `noir` | a glTF scene under one spot light, graded to monochrome and drawn as glyphs | `resources/profiles/noir/` |

A new folder `resources/profiles/<name>/` with `templates/`, `scaffold/` and `profile.json` becomes a profile. `profile.json` names the recipes that the scaffold uses.

## 6. Antigravity to Claude Design: the hand-off

`essay handoff` writes the folder `handoff/`.

| file | content |
|---|---|
| `essay-handoff.json` | the four spec files, the compiled spec, the diagnostics, the unconfirmed proposals, the rejections, the profile, the stage, the variants, the ledger figures, the last results and the paths of the stills |
| `HANDOFF.md` | the same summary as prose |
| `design-system/project/tokens.json` | the look as a Claude Design System: colour, type, spacing, radius and opacity, with `meta.map` from each name back to its token |
| `design-system/project/*.md` | the four spec files as sections |

Work returns by two paths. Edited spec files replace the old ones, and `essay validate` checks them. An edited `tokens.json` goes through `essay import-tokens <file>`, which lists the differences; `--write` applies them to aesthetics.md and returns that file to `draft`.

A Claude Design System has no family for motion. Motion tokens therefore travel in `essay-handoff.json` and `Motion.md`, and they return as an edited motion.md.

## Limits

- The timeline runs string easings such as `steps(5)` as linear.
- Run values come from one viewport.
- `frame_ms_p95` needs a headed browser, and `load_kb` needs a production build. Until both exist, the rules that read them report "not measured" and do not fail.
- The recipes target WebGLRenderer. On WebGPURenderer the passes must be rewritten as TSL nodes.
