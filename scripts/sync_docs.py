#!/usr/bin/env python3
"""Fill the parts of the README, SKILL.md and the website that repeat something the code already says.

A generated part stands between ``<!-- gen:NAME -->`` and ``<!-- /gen:NAME -->``. Edit its source instead:

- commands  the ``Command`` entries in ``dstack_commands/cli/`` and their argparse options
- needs     ``dstack_commands/requirements.py``
- hosts     ``HOSTS`` in ``scripts/install_skills.py``
- skills    ``summary`` in each ``skill.toml``
- demos     ``docs/demos.toml``
- version   ``dstack_commands/__init__.py``

    python3 scripts/sync_docs.py            write what is out of date
    python3 scripts/sync_docs.py --check    change nothing, and exit 1 if something is out of date
    python3 scripts/sync_docs.py --images   capture the demo pictures again (needs Playwright)

Both also fail on a command that a document names and dstack does not have.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import subprocess
import sys
import tomllib
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "skills/dstack/scripts")]

from install_skills import HOSTS  # noqa: E402
from skill_manifest import load_all  # noqa: E402

from dstack_commands import __version__  # noqa: E402
from dstack_commands.cli import build_parser, describe  # noqa: E402
from dstack_commands.requirements import NEEDS  # noqa: E402

REPO = "https://github.com/vamsiramakrishnan/dstack"
SITE = "https://vamsiramakrishnan.github.io/dstack/"
INSTALLED = "~/.claude/skills/dstack"
REGION = re.compile(r"(<!-- gen:([a-z-]+) -->).*?(<!-- /gen:\2 -->)", re.S)
KEBAB = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)+")
NEED_LABELS = {
    "browser": "Browser",
    "runtime": "Node runtime",
    "ffmpeg": "FFmpeg",
    "library": "Style library",
    "gemini": "Gemini key",
    "stand-in": "Stand-in without Gemini",
    "optional": "Can use Gemini",
}
PAGES = {
    "index.html": (
        "dstack: teach your coding agent to judge its own designs",
        "Design skills for Claude Code, Codex, Cursor and Antigravity. Your agent builds two real versions, "
        "compares them with their names hidden, measures the page and fixes what fails.",
    ),
    "commands.html": (
        "Commands · dstack",
        "Every dstack command, with its options, an example that runs and the tools it needs.",
    ),
    "ferry.html": (
        "Example: a ferry status page · dstack",
        "An example of a page that an agent made with dstack. This ferry line does not exist.",
    ),
}

GROUPS = describe()
COMMANDS = {command["name"]: command for group in GROUPS for command in group["commands"]}
SKILLS = load_all(ROOT / "skills")
LIST = tomllib.loads((DOCS / "demos.toml").read_text(encoding="utf-8"))
DEMOS = [{**demo, "id": Path(demo["page"]).stem} for demo in LIST["demo"]]
SHOWN = [demo for demo in DEMOS if "earlier" not in demo]


def sentence(text: str) -> str:
    return text[0].upper() + text[1:]


def how_to_start(host) -> str:
    return sentence(host.ask.format(skill="dstack")) + "."


def users_of(key: str, link, code) -> str:
    """Which commands need a tool, as links. For Gemini, also what the others do with and without it."""
    if key != "gemini":
        return ", ".join(link(name) for name, command in COMMANDS.items() if key in command["needs"])

    def those(use: str) -> str:
        *names, last = [link(name) for name, command in COMMANDS.items() if command["gemini"] == use]
        return f"{', '.join(names)} and {last}"

    option = code("--backend gemini")
    return (
        f"{those('needed')} always need it. {those('stand-in')} only draw a stand-in until you add {option}. "
        f"{those('optional')} work without it, and can use it with that option."
    )


# --- Website ---
def code_link(name: str, prefix: str = "commands.html") -> str:
    return f'<a href="{prefix}#{name}"><code>{name}</code></a>'


def code_block(text: str) -> str:
    """A command that a narrow screen may break after a slash, but not inside an option."""
    shown = re.sub(r"(?<=\S/)(?=\w)", "<wbr>", escape(text, quote=False))
    return "<code>" + re.sub(r"(?<= )--[a-z0-9-]+", r'<span class="flag">\g<0></span>', shown) + "</code>"


def copyable(text: str, kind: str = "command") -> str:
    return (
        f'<div class="{kind}"><pre tabindex="0">{code_block(text)}</pre>'
        '<button class="copy" type="button">Copy</button></div>'
    )


def html_head(page: str) -> str:
    demo = next((demo for demo in DEMOS if demo["page"] == page), None)
    title, summary = (f"{demo['title']} · dstack", demo["summary"]) if demo else PAGES[page]
    image = f"assets/demos/{demo['id']}.jpg" if demo and "earlier" not in demo else "assets/site/share.jpg"
    up = "../" * page.count("/")
    tags = [
        f"<title>{escape(title, quote=False)}</title>",
        f'<meta name="description" content="{escape(summary)}">',
        f'<link rel="canonical" href="{SITE}{page.removesuffix("index.html")}">',
        f'<link rel="icon" href="{up}assets/site/icon.svg" type="image/svg+xml">',
        f'<meta property="og:title" content="{escape(title)}">',
        f'<meta property="og:description" content="{escape(summary)}">',
        f'<meta property="og:image" content="{SITE}{image}">',
        '<meta name="twitter:card" content="summary_large_image">',
    ]
    if page == "ferry.html":
        tags.append('<meta name="robots" content="noindex">')  # Nobody should find these times and rely on them.
    return "\n".join(tags)


def html_host_picker(_: str) -> str:
    order = ["claude", *(name for name in HOSTS if name != "claude")]
    return "\n".join(
        f'<label><input type="radio" name="host" value="{name}" data-ask="{escape(HOSTS[name].ask.format(skill="dstack"))}"'
        f"{' checked' if name == 'claude' else ''}><span>{HOSTS[name].label}</span></label>"
        for name in order
    )


def html_host_start(_: str) -> str:
    ask = escape(HOSTS["claude"].ask.format(skill="dstack"), quote=False)
    return f'<p class="after">Start a new session and <span data-ask>{ask}</span>.</p>'


def html_hosts(_: str) -> str:
    rows = [
        f'<tr><th scope="row">{host.label}</th><td><code>./install.sh --target {name}</code></td>'
        f'<td class="folder"><code>~/{host.user}</code></td><td>{escape(how_to_start(host), quote=False)}</td></tr>'
        for name, host in HOSTS.items()
    ]
    head = '<tr><th scope="col">Agent</th><th scope="col">Run</th><th scope="col">Skills go to</th><th scope="col">To start</th></tr>'
    return '<table class="by-host">\n<thead>' + head + "</thead>\n<tbody>\n" + "\n".join(rows) + "\n</tbody></table>"


def html_needs(_: str) -> str:
    items = []
    for key, need in NEEDS.items():
        users = users_of(key, code_link, "<code>{}</code>".format)
        note = f"{need.note} " if need.note else ""
        users = users if key == "gemini" else f"For {users}."
        items.append(f"<dt>{sentence(need.what)}</dt>\n<dd>{code_block(need.install)}<span>{note}{users}</span></dd>")
    return (
        '<div id="needs">\n<h3>What some commands need</h3>\n<p>Most need only Python and Pillow: '
        '<code>python3 -m pip install Pillow</code>.</p>\n<dl class="needs">\n' + "\n".join(items) + "\n</dl>\n</div>"
    )


def html_demos(_: str) -> str:
    cards = []
    for demo in SHOWN:
        uses = ", ".join(code_link(name) for name in demo["commands"])
        cards.append(
            f'<article class="demo" id="{demo["id"]}">\n'
            f'<a class="shot" href="{demo["page"]}"><img src="assets/demos/{demo["id"]}.jpg" width="1200" height="750" '
            f'loading="lazy" alt=""><h3>{escape(demo["title"], quote=False)}</h3></a>\n'
            f"<p>{escape(demo['summary'], quote=False)}</p>\n"
            f'<p class="try"><b>Try this:</b> {escape(demo["try"], quote=False)}</p>\n'
            f"<details><summary>Ask for something like it</summary>\n{copyable(demo['ask'], 'command prompt')}\n"
            f"<p>Commands for this kind of work: {uses}</p></details>\n</article>"
        )
    return '<div class="wall">\n' + "\n".join(cards) + "\n</div>"


def html_skills(_: str) -> str:
    items = [
        f'<li><h3><a href="{REPO}/blob/main/skills/{name}/SKILL.md">{name}</a></h3><p>{escape(skill.summary, quote=False)}</p></li>'
        for name, skill in ordered_skills()
    ]
    return '<ul class="five">\n' + "\n".join(items) + "\n</ul>"


def html_exemplars(_: str) -> str:
    base = f"{REPO}/blob/main/skills/dstack/exemplars/blocks"
    items = [
        f'<li><a href="{base}/{shown["block"]}"><img src="assets/exemplars/{Path(shown["image"]).stem}.webp" '
        f'width="{size[0]}" height="{size[1]}" loading="lazy" alt=""><span>{escape(shown["title"], quote=False)}</span></a></li>'
        for shown in LIST["exemplar"]
        for size in [(480, 640) if int(shown["image"][:2]) < 7 else (560, 380)]
    ]
    return '<ul class="strip">\n' + "\n".join(items) + "\n</ul>"


def html_command_index(_: str) -> str:
    groups = [
        f'<div><h3><a href="commands.html#{group["name"]}">{group["name"].capitalize()}</a></h3><p>{group["summary"]}</p>\n<ul>'
        + "".join(f"<li>{code_link(command['name'])}</li>" for command in group["commands"])
        + "</ul></div>"
        for group in GROUPS
    ]
    return '<div class="groups">\n' + "\n".join(groups) + "\n</div>"


def html_foot(_: str) -> str:
    return (
        f'<p>dstack {__version__} · <a href="{REPO}/blob/main/LICENSE">MIT license</a> · '
        f'<a href="{REPO}">Source</a> · <a href="{REPO}/issues">Report a problem</a></p>'
    )


def options(parser: argparse.ArgumentParser) -> list[tuple[str, str]]:
    """Each option of a command as (how to write it, what it does). A nested subcommand lists its own."""
    formatter = parser._get_formatter()
    out: list[tuple[str, str]] = []
    for action in parser._actions:
        if isinstance(action, argparse._HelpAction):
            continue
        if isinstance(action, argparse._SubParsersAction):
            for name, nested in action.choices.items():
                out.append((name, next(a.help or "" for a in action._choices_actions if a.dest == name)))
                out += [(f"{name} {flag}", text) for flag, text in options(nested)]
            continue
        written = ", ".join(action.option_strings) or formatter._format_args(action, action.dest.upper())
        if action.option_strings and action.nargs != 0:
            written += " " + formatter._format_args(action, action.dest.upper())
        text = formatter._expand_help(action) if action.help else ""
        if action.required and action.option_strings:
            text = f"Required. {text}"
        out.append((" ".join(written.split()), text))
    return out


def html_commands(_: str) -> str:
    parsers = next(a for a in build_parser()._actions if isinstance(a, argparse._SubParsersAction)).choices
    out = []
    for group in GROUPS:
        out.append(
            f'<section class="group" id="{group["name"]}">\n<h2>{group["name"].capitalize()}</h2>\n<p>{group["summary"]}.</p>'
        )
        for command in group["commands"]:
            rows = options(parsers[command["name"]])
            table = "\n".join(
                f"<dt><code>{escape(flag, quote=False)}</code></dt><dd>{escape(text, quote=False)}</dd>"
                for flag, text in rows
            )
            tags = [*command["needs"], *({command["gemini"]} & {"stand-in", "optional"})]
            needs = "".join(f'<li><a href="index.html#needs">{NEED_LABELS[tag]}</a></li>' for tag in tags)
            example = "dstack " + re.sub(r"(?<= )examples/", f"{INSTALLED}/examples/", command["example"])
            out.append(
                f'<article class="ref" id="{command["name"]}">\n<h3><a href="#{command["name"]}"><code>{command["name"]}</code></a></h3>'
                + (f'<ul class="tags" aria-label="Needs">{needs}</ul>' if needs else "")
                + f"\n<p>{escape(command['summary'], quote=False)}.</p>\n{copyable(example)}"
                + (f"\n<details><summary>Options</summary><dl>\n{table}\n</dl></details>" if rows else "")
                + "\n</article>"
            )
        out.append("</section>")
    return "\n".join(out)


def html_command_nav(_: str) -> str:
    return "\n".join(
        f'<div><a href="#{group["name"]}">{group["name"].capitalize()}</a><ul>'
        + "".join(f'<li><a href="#{command["name"]}">{command["name"]}</a></li>' for command in group["commands"])
        + "</ul></div>"
        for group in GROUPS
    )


# --- Markdown ---
def ordered_skills() -> list[tuple[str, object]]:
    return sorted(
        SKILLS.items(),
        key=lambda item: (item[0] != "dstack", item[0].startswith("essay"), item[0] != "visual-essay-studio"),
    )


def md_table(head: list[str], rows: list[list[str]]) -> str:
    return "\n".join(["| " + " | ".join(row) + " |" for row in [head, ["---"] * len(head), *rows]])


def md_commands(_: str) -> str:
    return md_table(
        ["Group", "Commands"],
        [
            [
                f"**{g['name'].capitalize()}**: {g['summary'][0].lower()}{g['summary'][1:]}",
                ", ".join(f"`{c['name']}`" for c in g["commands"]),
            ]
            for g in GROUPS
        ],
    )


def md_skills(_: str) -> str:
    return md_table(
        ["Skill", "What it is for"],
        [[f"[{name}](skills/{name}/SKILL.md)", skill.summary] for name, skill in ordered_skills()],
    )


def md_hosts(_: str) -> str:
    rows = [
        [host.label, f"`./install.sh --target {name}`", f"`~/{host.user}`", how_to_start(host)]
        for name, host in HOSTS.items()
    ]
    return md_table(["Agent", "Run", "Skills go to", "To start"], rows)


def md_needs(_: str) -> str:
    rows = []
    for key, need in NEEDS.items():
        users = users_of(key, "`{}`".format, "`{}`".format)
        rows.append([sentence(need.what), users, f"`{need.install}`" + (f". {need.note}" if need.note else "")])
    return md_table(["Tool", "For", "Install"], rows)


def md_demos(_: str) -> str:
    rows = [[f"[{demo['title']}]({SITE}{demo['page']})", demo["try"]] for demo in SHOWN]
    return md_table(["Demo", "Try this"], rows)


def fill(path: Path) -> tuple[str, list[str]]:
    """The file with its generated parts up to date, and the names of the parts that have no generator."""
    text = path.read_text(encoding="utf-8")
    kind = "md" if path.suffix == ".md" else "html"
    page = path.relative_to(DOCS).as_posix() if DOCS in path.parents else path.name
    unknown = []

    def part(match: re.Match[str]) -> str:
        make = globals().get(f"{kind}_{match[2].replace('-', '_')}")
        if make is None:
            unknown.append(match[2])
            return match[0]
        return f"{match[1]}\n{make(page)}\n{match[3]}"

    text = REGION.sub(part, text)
    if path.name == "SKILL.md":
        text = re.sub(r"^(\s+version: ).*$", rf"\g<1>{__version__}", text, count=1, flags=re.M)
    return text, unknown


def targets() -> list[Path]:
    pages = [DOCS / page for page in (*PAGES, *(demo["page"] for demo in DEMOS))]
    return [ROOT / "README.md", ROOT / "skills/dstack/SKILL.md", ROOT / "showcases/README.md", *pages]


# --- Names that no longer exist ---
def tracked() -> list[Path]:
    out = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return [ROOT / name for name in out.stdout.split("\0") if name and (ROOT / name).is_file()]


def stale_names(files: list[Path]) -> list[str]:
    """Commands that a document names and dstack does not have.

    A name after ``dstack_cli.py`` must be a command. Any other hyphenated name in code style must at least occur
    somewhere in the code, which catches the name of a command that was removed.
    """
    code: set[str] = set()
    prose = []
    for path in files:
        rel = path.relative_to(ROOT).as_posix()
        code.update(KEBAB.findall(rel))
        if rel.startswith(("docs/", "showcases/", ".claude/")) or rel == "README.md" or "/evals/" in rel:
            if path.suffix in {".md", ".html", ".json"} and not rel.startswith(".claude/"):
                prose.append(path)
        elif path.suffix in {".py", ".js", ".mjs", ".css", ".html", ".toml", ".json", ".sh", ".yml"}:
            code.update(KEBAB.findall(path.read_text(encoding="utf-8", errors="replace")))
    problems = []
    for path in prose:
        for number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if len(line) > 5000:  # an embedded library or image
                continue
            where = f"{path.relative_to(ROOT)}:{number}"
            for name in re.findall(r"dstack_cli\.py\s+([a-z][a-z0-9-]*)", line):
                if name not in COMMANDS:
                    problems.append(f"{where}: dstack has no command {name!r}")
            spans = (
                re.findall(r"`([^`]+)`", line)
                if path.suffix != ".html"
                else re.findall(r"<code>([^<\s]+)</code>", line)
            )
            for span in spans:
                for name in re.findall(rf"(?<![\w./#<{{$-]){KEBAB.pattern}(?![\w./-])", span):
                    if name not in code:
                        problems.append(f"{where}: nothing in the code is called {name!r}")
    return problems


# --- Pictures ---
async def capture(only: list[str]) -> list[str]:
    """Photograph the demos, the page for sharing and the opening of each, four at a time."""
    from playwright.async_api import async_playwright

    out = DOCS / "assets/demos"
    out.mkdir(parents=True, exist_ok=True)
    jobs = [(DOCS / demo["page"], demo.get("capture", ""), out / f"{demo['id']}.jpg", (1440, 900)) for demo in SHOWN]
    jobs.append((DOCS / "index.html", "", DOCS / "assets/site/share.jpg", (1200, 630)))
    jobs = [job for job in jobs if not only or job[2].stem in only]
    limit = asyncio.Semaphore(4)
    async with async_playwright() as driver:
        browser = await driver.chromium.launch(
            channel="chromium", args=["--use-gl=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist"]
        )

        async def shoot(page_file: Path, anchor: str, picture: Path, size: tuple[int, int]) -> str:
            async with limit:
                context = await browser.new_context(viewport={"width": size[0], "height": size[1]})
                page = await context.new_page()
                await page.goto(page_file.as_uri() + anchor)
                await page.add_style_tag(content=".demo-back { visibility: hidden }")
                await page.wait_for_timeout(4000)
                scale = 1200 / size[0]
                raw = await page.screenshot()
                save_jpeg(raw, picture, (1200, round(size[1] * scale)))
                await context.close()
                return f"{picture.relative_to(ROOT)} ({picture.stat().st_size // 1024} KB)"

        done = await asyncio.gather(*(shoot(*job) for job in jobs))
        await browser.close()
    return done


def save_jpeg(raw: bytes, path: Path, size: tuple[int, int]) -> None:
    import io

    from PIL import Image

    with Image.open(io.BytesIO(raw)) as image:
        image.convert("RGB").resize(size, Image.LANCZOS).save(path, quality=76, optimize=True, progressive=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--check", action="store_true", help="Change nothing, and fail if something is out of date.")
    parser.add_argument(
        "--images", nargs="*", metavar="DEMO", help="Capture the demo pictures again, or only the named ones."
    )
    args = parser.parse_args()

    problems = [
        f"docs/demos.toml: {demo['id']} names {name!r}, which is not a command"
        for demo in DEMOS
        for name in demo.get("commands", ())
        if name not in COMMANDS
    ]
    problems += [
        f"docs/demos.toml: {demo['page']} does not exist" for demo in DEMOS if not (DOCS / demo["page"]).is_file()
    ]
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    if args.images is not None:
        print("\n".join(asyncio.run(capture(args.images))))

    for path in targets():
        text, unknown = fill(path)
        rel = path.relative_to(ROOT)
        problems += [f"{rel}: there is no generator for gen:{name}" for name in unknown]
        if text != path.read_text(encoding="utf-8"):
            if args.check:
                problems.append(f"{rel} is out of date. Run: python3 scripts/sync_docs.py")
            else:
                path.write_text(text, encoding="utf-8")
                print(f"updated {rel}")
    problems += stale_names(tracked())
    print(
        "\n".join(problems) or json.dumps({"ok": True, "commands": len(COMMANDS), "demos": len(SHOWN)}),
        file=sys.stderr if problems else sys.stdout,
    )
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
