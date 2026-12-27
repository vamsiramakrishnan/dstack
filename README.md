# dstack

**Teach your coding agent to judge its own designs.**

dstack adds design skills to Claude Code, Codex, Cursor and Antigravity. Your agent makes several whole designs from different ideas and lets you choose. Then it carries on with the one you like, measures it in a browser and fixes what fails.

[Website and demos](https://vamsiramakrishnan.github.io/dstack/) · [All commands](https://vamsiramakrishnan.github.io/dstack/commands.html) · [More pictures](showcases/README.md) · [![CI](https://github.com/vamsiramakrishnan/dstack/actions/workflows/ci.yml/badge.svg)](https://github.com/vamsiramakrishnan/dstack/actions/workflows/ci.yml)

| [![A page that asks how heavy a cloud is, with a slider under two drawings of clouds](docs/assets/demos/cloud-mass.jpg)](https://vamsiramakrishnan.github.io/dstack/demos/cloud-mass.html) | [![An invoice on screen with one line marked as over its agreed price](docs/assets/demos/invoice-discrepancy-operate.jpg)](https://vamsiramakrishnan.github.io/dstack/demos/invoice-discrepancy-operate.html) |
| --- | --- |
| [How heavy is a cloud?](https://vamsiramakrishnan.github.io/dstack/demos/cloud-mass.html) Two smaller clouds looked like one that had split. One growing cloud made the point. | [Resolve an invoice](https://vamsiramakrishnan.github.io/dstack/demos/invoice-discrepancy-operate.html) Make the save fail, then retry without typing the note again. |

## Install

You need Git and Python 3.12 or newer.

```sh
git clone https://github.com/vamsiramakrishnan/dstack
cd dstack
./install.sh --target claude
```

Start a new session and say what you want to make:

> /dstack A buyer needs to resolve an invoice price discrepancy. Use the existing fields. Show two ways to present the mismatch and the action that releases the invoice. Keep the supplier, amounts and invoice number identical.

<!-- gen:hosts -->
| Agent | Run | Skills go to | To start |
| --- | --- | --- | --- |
| Antigravity | `./install.sh --target antigravity` | `~/.gemini/config/skills` | Type /dstack, then say what you want to make. |
| Claude Code | `./install.sh --target claude` | `~/.claude/skills` | Type /dstack, then say what you want to make. |
| Codex | `./install.sh --target codex` | `~/.codex/skills` | Type $dstack, then say what you want to make. |
| Cursor | `./install.sh --target cursor` | `~/.cursor/skills` | Say what you want to make. The agent picks up dstack when the request fits. |
<!-- /gen:hosts -->

**Antigravity's sandbox** has no network unless you allow it, and may not write to the project. If you want pictures from Gemini, add these rules to its permissions, with your own folder:

```json
{"permissions": {"allow": ["read_url(generativelanguage.googleapis.com)", "write_file(/path/to/your/project)"]}}
```

The Antigravity CLI keeps them in `~/.gemini/antigravity-cli/settings.json`. The app has them under Settings, Permissions.

| To do this | Run |
| --- | --- |
| Install for every agent that it finds | `./install.sh` |
| Update | `git pull`, then the same install command |
| Install in one project | `/path/to/dstack/install.sh --target claude --project`, from that project |
| Install in a folder of your choice | `./install.sh --target ./my-skills` |
| Install one skill and what it needs | `./install.sh --target claude --only dstack` |
| See what is installed | `./install.sh --list` |
| Remove it | `./install.sh --target claude --uninstall` |

If you have edited a skill, your version is copied to `~/.dstack/backups` before it is replaced or removed. If a folder with the same name did not come from dstack, the installer stops and leaves it alone.

## Demos

<!-- gen:demos -->
| Demo | Try this |
| --- | --- |
| [How heavy is a cloud?](https://vamsiramakrishnan.github.io/dstack/demos/cloud-mass.html) | Drag from 1 km³ to 2 km³. The water doubles, but the cloud only gets 26% wider. |
| [Resolve an invoice price difference](https://vamsiramakrishnan.github.io/dstack/demos/invoice-discrepancy-operate.html) | Find the line that causes the difference, write a note, make the save fail, then retry without typing the note again. |
| [Saturday morning run](https://vamsiramakrishnan.github.io/dstack/watercolor-run-atlas.html) | Play the route, or choose a kilometer in the table, and watch the marker, pace and heart rate move together. |
| [The evolution of agentic systems](https://vamsiramakrishnan.github.io/dstack/agents-cinema.html) | Use the arrows to move on. Press the counter between them to see all fourteen, and open any one. |
| [Type behind silk and glass](https://vamsiramakrishnan.github.io/dstack/demos/optical-darkroom.html) | Type your own word, then switch to the flat paste and compare. |
| [Quiet: flat layers in 3D](https://vamsiramakrishnan.github.io/dstack/demos/three-stage-275d.html) | Move the Angle slider, then switch Bending off. |
| [Clay bake](https://vamsiramakrishnan.github.io/dstack/demos/clay-bake-3d.html) | Drag it or let it turn, then switch Painted off to see the plain model. |
| [Quiet Physics, a five-slide deck](https://vamsiramakrishnan.github.io/dstack/demos/cinema-keynote.html) | Go through it with the arrow keys or the buttons. All slides and Notes show the rest of the talk. |
| [A blind comparison page](https://vamsiramakrishnan.github.io/dstack/demos/blind-pinup-arena.html) | Look at the versions through the magnifier and in gray. Choose one, save the decision, and the names appear. |
<!-- /gen:demos -->

## Skills

Most work needs only the first one. The others are for visual essays: pages that explain something by letting you change it.

<!-- gen:skills -->
| Skill | What it is for |
| --- | --- |
| [dstack](skills/dstack/SKILL.md) | Make, compare and check visual work of any kind: a page, a product screen, a poster, a chart or a video. |
| [visual-essay-studio](skills/visual-essay-studio/SKILL.md) | Build a page that explains something by letting the reader change it, in 2D or 3D, and export it as a film. |
| [visual-essay](skills/visual-essay/SKILL.md) | Build an essay that moves as the reader scrolls, from four short design files, with a check at every stage. |
| [essay-gemini-art-director](skills/essay-gemini-art-director/SKILL.md) | Direct pictures, video and sound from Google models for an essay, and check what comes back. |
| [essay-tactic-composer](skills/essay-tactic-composer/SKILL.md) | Borrow one interaction or effect from a reference and fit it into an essay. |
<!-- /gen:skills -->

## Commands

Your agent runs these while it works. They are ordinary command-line tools, so you can run them too:

```sh
alias dstack="python3 ~/.claude/skills/dstack/scripts/dstack_cli.py"
dstack doctor
dstack contrast "#8b8e94" "#f4f1ea"
```

`doctor` lists what is ready and how to install the rest. Every command prints JSON. It ends with 0 when it is done or passed, 1 when a check failed, and 2 for bad input or a missing tool. Add `--help` to a command for its options and an example that runs, or look it up on the [commands page](https://vamsiramakrishnan.github.io/dstack/commands.html).

<!-- gen:commands -->
| Group | Commands |
| --- | --- |
| **Darkroom**: prepare, generate and finish still images | `matte`, `relief`, `sandwich`, `decompose`, `svg-layer`, `rebake`, `dna`, `shot-list`, `expose`, `shoot`, `refine`, `perceive`, `film-finish`, `finish-audit` |
| **Stage**: build motion, 3D and multi-step artwork | `omni`, `bundle`, `world-media`, `portal-bundle`, `cinema-scaffold`, `cinema-bundle`, `cinema-qa`, `audio-flex`, `solve`, `dag`, `workbench` |
| **Checks**: measure the result | `contrast`, `pixel-audit`, `pixel-diff`, `safe-zone`, `crop-cell`, `dom-audit`, `video-qa`, `edit-audit`, `font-audit`, `doctor` |
| **Review**: compare versions and record decisions | `drafts`, `loop`, `ways`, `comp-sheet`, `blind-pack`, `grade-ab`, `lint-critique`, `diversity-check`, `script-rehearse`, `motion-pair`, `listen-room`, `edit-study`, `review-sheet`, `review-ledger` |
| **Aesthetics**: find and reuse a visual style | `aesthetics-search`, `aesthetics-compile`, `aesthetics-vote`, `aesthetics-verify`, `aesthetics-inbox`, `aesthetics-harvest`, `aesthetics-atlas`, `aesthetics-sources`, `aesthetics-sync` |
<!-- /gen:commands -->

### What some commands need

Most need only Python and Pillow: `python3 -m pip install Pillow`.

<!-- gen:needs -->
| Tool | For | Install |
| --- | --- | --- |
| Playwright and Chromium | `cinema-qa`, `dom-audit`, `font-audit` | `python3 -m pip install playwright && python3 -m playwright install chromium` |
| Node 18 or newer and the dstack JavaScript runtime | `bundle`, `portal-bundle`, `cinema-bundle` | `./install.sh --only dstack --with-runtime`. Run it in the dstack checkout. |
| FFmpeg | `expose`, `omni`, `audio-flex`, `video-qa`, `motion-pair`, `listen-room` | `brew install ffmpeg`. On Debian or Ubuntu, use apt-get. |
| LanceDB, PyArrow, DuckDB and NumPy | `aesthetics-compile`, `aesthetics-vote`, `aesthetics-verify`, `aesthetics-inbox`, `aesthetics-harvest`, `aesthetics-atlas`, `aesthetics-sync` | `python3 -m pip install lancedb pyarrow duckdb numpy` |
| A Gemini API key | `svg-layer` and `rebake` always need it. `shoot`, `refine`, `omni`, `world-media` and `aesthetics-verify` only draw a stand-in until you add `--backend gemini`. `relief`, `decompose`, `dna`, `perceive`, `finish-audit`, `drafts`, `loop`, `ways`, `edit-study`, `aesthetics-search`, `aesthetics-inbox` and `aesthetics-harvest` work without it, and can use it with that option. | `export GEMINI_API_KEY=your-key` |
<!-- /gen:needs -->

### Privacy and cost

The commands work on your machine. They send images or text to Google only when you pass `--backend gemini` or `--backend auto`, or run a command that always needs a Gemini key. Google bills those calls to your own account. Files that an older version of `world-media` made have no record of what they were made from, so the first live run makes all of them again. The style library fetches from public archives when you ask it to, and `--backend siglip` downloads a model from Google once. Everything else stays on your machine.

## Contributing

[CONTRIBUTING.md](CONTRIBUTING.md) has the layout of the repository, the tests and how to add a command.

## License

[MIT](LICENSE)
