# dstack

Give your agent a design brief. Ask it to show the hardest moment first. dstack helps the agent make two real versions, find out which one reads better and carry your decisions into the next piece.

Try [How heavy is a cloud?](docs/demos/cloud-mass.html) in a browser. Drag from one cubic kilometre to two. The water mass doubles, but the cloud only gets about 26% wider. That distinction cost us a revision. Two smaller clouds looked like the first one had split. Keeping the horizon still and growing one cloud made the comparison visible.

The same test applies to a product screen. When a save fails, can you retry without retyping the note? Choose what matters to the person using the design, then make the revision prove it.

The skills are written for Google Antigravity and also install into Claude Code, Codex, Cursor or any agent that reads `SKILL.md` folders. The command-line tools run locally. Google image, video, audio and decision models are optional and used only for the steps that need them.

[![CI](https://github.com/vamsiramakrishnan/dstack/actions/workflows/ci.yml/badge.svg)](https://github.com/vamsiramakrishnan/dstack/actions/workflows/ci.yml)

## Quick start

```sh
git clone https://github.com/vamsiramakrishnan/dstack.git
cd dstack
./install.sh --only dstack
```

Open a conversation in Antigravity and invoke `/dstack`:

> A buyer needs to resolve an invoice price discrepancy. Use the existing fields. Show two ways to present the mismatch and the action that releases the invoice. Keep the supplier, amounts and invoice number identical.

Try the [invoice workbench](https://vamsiramakrishnan.github.io/dstack/demos/invoice-discrepancy-operate.html). Switch between the full ledger and exception triage. Find the line that accounts for the $1,420 difference, enter a buyer note, simulate a failed submission and retry it. The test of either design is whether you can finish the same task and keep your work.

| What you are making | Inspect first | Proof before delivery |
|---|---|---|
| Operational UI | A real decision and its recovery state | The task completes on desktop and mobile |
| Documentation or editorial | One passage, its figure and their reading order | The claim and its evidence read well at phone width |
| Keynote or landing page | The opening claim and the evidence after it | Someone seeing it cold can say why the claim holds |
| Visual essay | One playable cause and effect | Change the input, seek back, inspect the consequence |

## The skills

| Skill | Use it to |
|---|---|
| [dstack](skills/dstack/SKILL.md) | Direct, compare and revise. The core skill and CLI. |
| [Visual Essay Studio](skills/visual-essay-studio/SKILL.md) | Produce an interactive 2D or 3D essay and check its playback. |
| [Visual Essay](skills/visual-essay/SKILL.md) | Compile a scroll essay from four specification files. |
| [Gemini Art Director](skills/essay-gemini-art-director/SKILL.md) | Direct Google-generated images, video and audio for an essay. |
| [Tactic Composer](skills/essay-tactic-composer/SKILL.md) | Adapt a visual reference, recipe or archive technique. |

## Try the CLI without a model

The core CLI needs Python 3.12+ and Pillow. These commands draft two directions for a brief and fork them, without calling any model. An agent or designer then renders the actual alternatives.

```sh
python3 -m venv .venv && . .venv/bin/activate
python -m pip install Pillow
cli=skills/dstack/scripts/dstack_cli.py
brief='A buyer must resolve an invoice price discrepancy before release.'
python "$cli" pitch-worlds "$brief" --mode operate --count 2 > directions.json
python "$cli" genome evolve --subject "$brief" --directions directions.json --out forks.json
```

Inspect `forks.json`. One proposal puts evidence and a release action on the affected record. The other opens a detail pane to inspect the change before confirming. Use the same invoice, prices, failure and retry in each render.

Pass `--directions FILE` to validate directions your team wrote, or `--reference TEXT` to preserve a chosen treatment. `--gemini-model MODEL` makes a live request to author the directions and records the provider and model.

Every command prints JSON and exits `0` on success, `1` when a check fails and `2` on a usage or input error. `python "$cli" --help` lists them by group:

| Group | Commands |
|---|---|
| Direction | `concept-check`, `ladder-check`, `pitch-worlds`, `dream-web`, `transmute-web`, `genome`, `collide`, `steer`, `design-md`, `spec` |
| Review | `comp-sheet`, `blind-pack`, `blind-lint`, `grade-ab`, `read-proof`, `lint-critique`, `diversity-check`, `ledger`, `revise`, `accept-revision`, `undo-revision`, `review`, `critique-patch`, `apply-patch` |
| Checks | `contrast`, `pixel-audit`, `pixel-diff`, `safe-zone`, `crop-cell`, `dom-audit`, `gate-render`, `md-ast`, `precompute` |
| Darkroom | `matte`, `relief`, `sandwich`, `decompose`, `svg-layer`, `rebake`, `taste`, `jury`, `dna`, `shoot`, `perceive` |
| Stage | `portal-bundle`, `three-stage`, `deck`, `clay-bake`, `world-media`, `cinema-scaffold`, `cinema-bundle`, `cinema-qa` |

## Common workflows

- **A spec for each brief.** `spec draft <project> ref.png … --brief "<the request>"` measures the brief's reference images into draft `aesthetics.md`, `design.md` and `taste.md`; the user supplies the four intent rows and approves. `jury render.png --spec <project>` then judges every render against that spec, not a generic style. See [Project spec](skills/dstack/references/project-spec.md).
- **Did the design improve?** `review challenge` gives two fresh readers matched frames in opposite orders. `review verdict` reveals what each noticed, what to rescue and what still fails. A split decision keeps the original. Approved rules return on `pitch-worlds --project <project> --mode <surface>`. See [Art direction](skills/dstack/references/art-direction.md).
- **A review loop with fresh reviewers.** `review pack <project> render.png` measures a render against the spec and builds one packet per reviewer. Your harness starts a new reviewer for each and saves its reply. `review merge` turns the replies into findings, `review resolve` records decisions and `review status` says what is next. Two clean rounds on the same image close the review. Use `review verdict --final` to check the preferred frame against that review. See [Review loop](skills/dstack/references/review-loop.md).
- **Blind vote on editable directions.** `comp-sheet --manifest project.json --blind --out pinup.html --key-out private/key.json` renders each direction from source. Share the HTML and keep the key to decode the verdict.
- **Scoped revision.** In Antigravity, save a screenshot as an image artifact to collect region comments. `revise` turns a comment into a hash-checked candidate; inspect it, then `accept-revision` or `undo-revision`. The bundled example carries one masthead choice across two issues of a series. See [Scoped revisions](skills/dstack/references/scoped-revisions.md).
- **Review and apply edits.** `critique-patch` proposes changes to tokens, source or media. Inspect the diff with `apply-patch --dry-run`. Stale or rejected edits block the whole patch. Add `--verify-html output/deck.html --qa-dir qa` to rebuild and test the deck. A failed check restores the previous files by default. See [Scoped revisions](skills/dstack/references/scoped-revisions.md#automated-critique-to-patch-loop).
- **Playable 3D worlds.** `world-media` prepares materials, backgrounds, cutouts and sound. `cinema-bundle` builds the deck. Use `cinema-qa` to check decoded textures and compare the same beat from two camera positions. Rebuild existing decks to pick up runtime fixes. See [Cinema presentations](skills/dstack/references/cinema-presentations.md).
- **Photographic series.** Distill reference boards with `dna extract`, explore compositions with `collide --mode world`, shoot a series with `shoot --dna … --ref material:… --session …`, and get normals, depth or region masks from `perceive`. See [Living Darkroom](skills/dstack/references/living-darkroom.md).
- **Image-first web pages.** `dream-web` renders full-page studies of a brief before any HTML is written; `transmute-web` turns the chosen study into WCAG AA tokens, organic SVG masks and a live DOM scaffold. See [Image-first web](skills/dstack/references/image-first-web.md) and the [live example](https://vamsiramakrishnan.github.io/dstack/watercolor-run-atlas.html).
- **Live 3D figures in an article.** Run `python skills/dstack/scripts/dstack_cli.py portal-bundle skills/dstack/examples/gears --out working-parts.html` after installing with `--with-runtime`. Turn a gear and compare two gear trains with the same input. Three figures share one canvas and stay aligned as the article scrolls. See [PortalGL figures](skills/dstack/references/portal-figures.md).
- **Technical narrative.** Author each case as an input change and its observable consequence, with the same data driving the scene and the text. See the [interactive cinema example](docs/agents-cinema.html).

More: [Antigravity and Google model workflows](skills/dstack/references/workflows.md).

## Install and update

| Task | Command |
|---|---|
| Install all five skills for the Antigravity App and CLI | `./install.sh` |
| Update the core skill and its required `visual-essay` dependency | `./install.sh --only dstack` |
| Install one skill with the siblings it needs | `./install.sh --only essay-gemini-art-director` |
| Install into a project | From the project directory: `/path/to/dstack/install.sh --target workspace --only dstack` |
| Install for another agent or into a directory | `./install.sh --target codex`, `--target claude`, `--target cursor` or `--target /path/to/skills` |
| Also install the locked Node packages for layout and 3D | `./install.sh --only dstack --with-runtime` |

Antigravity App and CLI share `~/.gemini/config/skills`. Project installs go to `.agents/skills`. The installer replaces selected skills and their required siblings. It recognizes earlier dstack installs by the name and author in the `SKILL.md` header. Keep local edits and assets outside those directories. A name collision with a custom skill, file or symlink stops the update. Move that entry aside or choose another `--target`.

For earlier installs in `~/.gemini/skills`, the default installer links recognized copies to the shared location. In Antigravity, `/skills` shows the active source and `/skills reload` refreshes the CLI list. [Antigravity discovery paths](https://antigravity.google/docs/customization-discovery/)

Set `DSTACK_SKILLS_DIR` to the folder containing the installed skills when sibling skills need to find each other in a project or custom install.

## Requirements

| For | You need |
|---|---|
| Core CLI | Python 3.12+ and Pillow |
| Browser captures, `dom-audit`, `cinema-qa`, blind pin-ups | Playwright and Chromium: `python -m pip install playwright && python -m playwright install chromium` |
| Layout precompute and 3D bundling | Node 22 and `./install.sh --with-runtime` (installs into `~/.cache/dstack-runtime`) |
| MP4 export and local video loops | FFmpeg with the appropriate encoder, including `libvpx-vp9` for local WebM loops |
| Live Google models | An enabled endpoint and credentials. Install `google-genai` for `pitch-worlds --gemini-model`. |

### Choosing when to call a model

Commands with a choice of backends now default to local processing, even when credentials are present. For scripts that previously relied on automatic selection, pass `--backend auto` where supported. It can send images or source excerpts to Gemini. Use `--backend gemini` to request a live run explicitly. For patch media use `--run-media-regen --media-backend gemini`. **The first live rebuild of an older media kit can regenerate all assets** because earlier manifests lack input hashes.

`rebake` and `svg-layer` always require a live generation request. `rebake --jury-backend local` only selects how to score the result. Host subscriptions and Developer API use have separate billing. Agree on the budget first and record the backend and usage.

## Repository layout

```
skills/
  dstack/                     core skill: SKILL.md, references/, examples/, evals/
    scripts/dstack_cli.py     CLI entry point
    scripts/dstack_commands/  command implementations; cli/ holds parsing and dispatch
    scripts/dstack_*.py       feature modules (bridges, cinema, darkroom, studio, media ...)
    runtime/                  JavaScript runtime and locked npm dependencies
  visual-essay-studio/        essay production: bin/vstudio, Python and JS SDKs
  visual-essay/               scroll-essay compiler (Node)
  essay-gemini-art-director/  media direction guidance
  essay-tactic-composer/      reusable interaction tactics
benchmarks/design-outcomes/   matched-study harness for judged design outcomes
showcases/                    gallery images and self-contained interactive demos
docs/                         GitHub Pages site
scripts/install_skills.py     installer behind ./install.sh
scripts/skill_audit.py        checks every skill against its skill.toml
```

## Development

```sh
python -m pip install -e ".[dev]"
python -m playwright install chromium   # optional: browser tests skip without it
ruff check .
python -m pytest                         # installer, CLI, studio SDK and benchmark suites
node skills/visual-essay/test/run.mjs   # visual essay compiler
python scripts/skill_audit.py --run-examples   # links, paths, orphans, budgets, commands, provenance, examples
```

### Skill manifests

Each skill has a `skill.toml` next to its `SKILL.md`. It records what a reader of the documents cannot see:

| Table | What it says | Used by |
|---|---|---|
| `[dependencies]` | `requires`: sibling skills installed with this one. `optional`: siblings it may name. | installer, audit |
| `[package]` | `exclude`: globs left out of installs, such as `tests`. | installer, audit |
| `[budget]` | `skill_md_kb` (default 10) and `doc_kb` (default 25) for every document SKILL.md reaches. | audit |
| `[files.tool_loaded]` | Globs read by a script or CLI rather than linked from a document, each with a note naming the reader. | audit |
| `[files.unlinked]` | Known gaps: files nothing references yet. Reported as warnings. | audit |
| `[[cli]]` | A command line, its source files, and regexes for where commands are defined and where docs mention them. | audit |
| `[[provenance]]` | Source (`original`, `generated`, `archive`, `third-party`, `unknown`), license and status for media files. | audit |

`scripts/skill_audit.py` walks the documents from each SKILL.md and fails on a broken link or anchor, a path that does not exist, a shipped file that nothing reaches or declares, a document over budget, a documented command the CLI does not define, or a media file without provenance. In documents, write files in the user's project as `<project>/...` and files in another skill as `<sibling-skill>/...`, which must be declared in `[dependencies]`. A fenced block tagged `bash skill-audit:run` runs from a scratch copy of the skill with `--run-examples`. In CI the report also goes to the job summary.

To add a CLI command, write the logic in a `dstack_commands` module (or a `dstack_*` feature module) and add a `Command(names, add, run)` entry to the matching group in `skills/dstack/scripts/dstack_commands/cli/`. A registry test checks that every command parses and dispatches.

The unit tests check behaviour. The [design outcome benchmark](benchmarks/design-outcomes/) compares judged outcomes under a fixed brief and budget.

## Gallery

Browse all 10 live interactive showcases and 21 captured proof plates on the **[dstack Studio Website](https://vamsiramakrishnan.github.io/dstack/)**, inspect the **[local showcase gallery](showcases/README.md)**, or jump straight into the **[playable 3D atlas](https://vamsiramakrishnan.github.io/dstack/agents-cinema.html)**, **[Operate workbench](https://vamsiramakrishnan.github.io/dstack/demos/invoice-discrepancy-operate.html)**, and **[Spec & Review loop](https://vamsiramakrishnan.github.io/dstack/demos/spec-review-loop.html)**.

![Three.js and Nano Banana 3 bridge](showcases/images/01_threejs_nb3_bridges.jpg)

## License

[MIT](LICENSE)
