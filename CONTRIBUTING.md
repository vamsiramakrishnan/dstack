# Work on dstack

```sh
python3 -m venv .venv && . .venv/bin/activate
python -m pip install -e ".[dev]"
python -m playwright install chromium
./install.sh --target /tmp/dstack-skills --with-runtime   # the npm packages that the 3D tests use
```

## Check your change

```sh
ruff check .
python -m pytest -n auto --dist loadgroup       # installer, commands, website and demos
node skills/visual-essay/test/run.mjs           # the visual essay compiler, with Node 22 or newer
python scripts/skill_audit.py --run-examples    # links, paths, budgets and examples of every skill
```

On your machine, a test that needs FFmpeg, Chromium or another tool that you do not have is skipped. CI has all of them, so there a skipped test fails.

## Do not write the same thing twice

Lists of commands, options, agents, skills, requirements and demos come from the code. `scripts/sync_docs.py` writes them between `<!-- gen:… -->` marks in the README, in `SKILL.md` and on the website.

| To change | Edit | Then run |
| --- | --- | --- |
| A command, its options or its example | `skills/dstack/scripts/dstack_commands/cli/` | `python scripts/sync_docs.py` |
| What a command needs | `skills/dstack/scripts/dstack_commands/requirements.py` | the same |
| An agent that dstack installs for | `HOSTS` in `scripts/install_skills.py` | the same |
| What a skill is for | `summary` in its `skill.toml` | the same |
| A demo on the website | `docs/demos.toml` | the same, and `--images` for its picture |
| The version | `skills/dstack/scripts/dstack_commands/__init__.py` | the same |

A test fails when something is out of date, or when a document names a command that dstack does not have.

## Add a command

Write the logic in a module in `dstack_commands/`. Then add a `Command` to the right group in `dstack_commands/cli/`, with a one-line help text and an example that runs from the skill folder. A test runs every example.

Print the result as JSON with `ok` first. Raise `ValueError` for bad input: it ends the command with exit code 2 and a readable message.

## Layout

```
skills/
  dstack/                     the main skill: SKILL.md, references/, exemplars/, examples/
    scripts/dstack_cli.py     where every command starts
    scripts/dstack_commands/  the commands; cli/ holds their options
    scripts/dstack_*.py       larger features: 3D pages, image models, the style library
    runtime/                  page scripts and the locked npm packages
  visual-essay-studio/        interactive essays: bin/vstudio, Python and JavaScript SDKs
  visual-essay/               the scroll essay compiler (Node)
  essay-gemini-art-director/  how to direct Google's image, video and sound models
  essay-tactic-composer/      interactions to borrow
docs/                         the website (GitHub Pages)
showcases/                    pictures from earlier work
benchmarks/                   a study of design outcomes, and a test of the style library
scripts/                      installer, skill audit and docs generator
```

The [design outcomes study](benchmarks/design-outcomes/README.md) compares judged results under a fixed brief and budget. The tests check behavior, not taste.

## The manifest of a skill

Each skill has a `skill.toml` next to its `SKILL.md`. It records what a reader of the documents cannot see.

| Table | What it says |
| --- | --- |
| `[skill]` | `name`, and the `summary` that the README and the website show. |
| `[dependencies]` | `requires`: skills that are installed with this one. `optional`: skills that it may name. |
| `[package]` | `exclude`: globs that are left out of installs, such as `tests`. |
| `[budget]` | `skill_md_kb` (10) and `doc_kb` (25): the largest size for `SKILL.md` and for each document that it reaches. |
| `[files.tool_loaded]` | Files that a script reads and no document links to, each with a note that names the reader. |
| `[files.unlinked]` | Files that nothing refers to yet. They are reported as warnings. |
| `[[cli]]` | A command line, its source files, and how to find its commands in the code and in the documents. |
| `[[provenance]]` | Where media files come from, with their license. |

`scripts/skill_audit.py` starts at each `SKILL.md` and fails on a broken link, a path that does not exist, a file that nothing reaches, a document over its budget, a command that does not exist or a media file without a source. In a document, write a file in the user's project as `<project>/...` and a file in another skill with the name of that skill first, as in `visual-essay/SKILL.md`. A code block tagged `bash skill-audit:run` runs with `--run-examples`.
