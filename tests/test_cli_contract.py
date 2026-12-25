"""What every dstack command promises: a short summary, an example that runs, and a readable failure.

The examples are the ones that ``--help``, the README and the site show, so a broken one fails here first.
"""

from __future__ import annotations

import argparse
import ast
import importlib.util
import inspect
import json
import math
import os
import re
import shlex
import shutil
import struct
import subprocess
import sys
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

SKILL = Path(__file__).resolve().parents[1] / "skills" / "dstack"
SCRIPTS = SKILL / "scripts"
CLI = SCRIPTS / "dstack_cli.py"
sys.path.insert(0, str(SCRIPTS))

from dstack_commands import cli, requirements  # noqa: E402

COMMANDS = [(group["name"], command) for group in cli.describe() for command in group["commands"]]
NAMES = [command["name"] for _, command in COMMANDS]
DOWNLOADS = {"aesthetics-harvest"}  # its example reads museum sites, which a test must not depend on
EXAMPLE_OUTPUT_LIMIT = 6_500  # bytes; an agent reads all of it


def dstack(*args: str, cwd: Path | None = None, **env: str) -> subprocess.CompletedProcess[str]:
    clean = {
        k: v for k, v in os.environ.items() if k not in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GEMINI_ACCESS_TOKEN")
    }
    return subprocess.run(
        [sys.executable, str(CLI), *args], cwd=cwd, env=clean | env, capture_output=True, text=True, timeout=300
    )


# --- The examples ---------------------------------------------------------------------------------------------


def _image(path: Path, ground: str, ink: str, accent: str, shift: int = 0) -> None:
    image = Image.new("RGB", (900, 1200), ground)
    draw = ImageDraw.Draw(image)
    draw.rectangle([108, 120 + shift, 558, 192 + shift], fill=ink)
    for row in range(5):
        draw.rectangle([108, 288 + row * 48, 720 - row * 45, 300 + row * 48], fill="#5a5854")
    draw.ellipse([495, 720, 765, 990], fill=accent)
    image.save(path)


def _tone(path: Path, hertz: int, level: float) -> None:
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(16_000)
        for second in range(3):
            gain = level * (1.0 if second % 2 else 0.4)
            samples = (int(32_767 * gain * math.sin(math.tau * hertz * i / 16_000)) for i in range(16_000))
            out.writeframes(b"".join(struct.pack("<h", sample) for sample in samples))


def _inputs(folder: Path) -> None:
    """The files that the examples name, and nothing else. Later examples use what earlier ones wrote."""
    paper, night, sage = (
        ("#f4f0e8", "#1b1a17", "#b23a24"),
        ("#101c36", "#f0f0f0", "#e9b43c"),
        ("#d6e6de", "#1b1a17", "#145a46"),
    )
    for name in ("poster", "before", "a", "ref-1"):
        _image(folder / f"{name}.png", *paper)
    for name in ("b", "ref-2"):
        _image(folder / f"{name}.png", *night)
    _image(folder / "after.png", *paper, shift=24)
    _image(folder / "c.png", *sage)
    (folder / "my-references").mkdir()
    _image(folder / "my-references" / "mine.png", *sage)

    cup = Image.new("RGB", (800, 800), "black")
    ImageDraw.Draw(cup).ellipse([200, 200, 600, 600], fill="#c8b496")
    cup.save(folder / "cup-on-black.png")
    sheet = Image.new("RGB", (900, 900), "white")
    for cell in range(9):
        x, y = cell % 3 * 300, cell // 3 * 300
        ImageDraw.Draw(sheet).rectangle([x + 10, y + 10, x + 290, y + 290], fill=(40 + y // 5, 60 + x // 5, 120))
    sheet.save(folder / "contact-sheet.png")

    (folder / "script.srt").write_text(
        "1\n00:00:00,000 --> 00:00:02,400\nThe invoice is $1,420 too high.\n\n"
        "2\n00:00:03,100 --> 00:00:05,600\nOne line explains all of it.\n\n"
        "3\n00:00:06,400 --> 00:00:09,000\nHere is that line.\n"
    )
    (folder / "page.html").write_text(
        '<!doctype html><html lang="en"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1"><title>Invoice</title>'
        "<style>body{font:18px/1.55 Georgia,serif;margin:0 auto;max-width:36rem;padding:24px;color:#1b1a17;"
        "background:#fff}button{min-height:44px;padding:0 18px;font:inherit}"
        "button:focus-visible{outline:3px solid #0e44b8}</style>"
        "<main><h1>Why this invoice is blocked</h1><p>Line 2 is billed $3.55 a kilogram above the order.</p>"
        '<button type="button">Release the invoice</button></main></html>'
    )
    for name, hertz, level in (("mix", 220, 0.3), ("mix-a", 220, 0.3), ("mix-b", 330, 0.5)):
        _tone(folder / f"{name}.wav", hertz, level)
    if shutil.which("ffmpeg"):
        for name, rate in (("cut", 24), ("take-1", 24), ("take-2", 24)):
            source = f"testsrc=duration=2:size=320x240:rate={rate}"
            color = [
                "-vf",
                "format=yuv420p",
                "-color_primaries",
                "bt709",
                "-color_trc",
                "bt709",
                "-colorspace",
                "bt709",
            ]
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", source, *color, str(folder / f"{name}.mp4")],
                check=True,
            )


# The examples take a minute, so the tests that use them share one pytest worker and run them once.
uses_the_examples = pytest.mark.xdist_group("examples")


@pytest.fixture(scope="module")
def example_folder(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("examples")


@pytest.fixture(scope="module")
def example_runs(example_folder) -> dict[str, subprocess.CompletedProcess[str]]:
    """Run every example that needs no live model. Groups run side by side, and in order within a group."""
    found = {key: need.found() for key, need in requirements.NEEDS.items()} | {"gemini": False}

    def run_group(name: str) -> dict[str, subprocess.CompletedProcess[str]]:
        folder = example_folder / name
        shutil.copytree(SKILL / "examples", folder / "examples")
        _inputs(folder)
        library = str(folder / "library" / "aesthetics.lance")
        return {
            command["name"]: dstack(*shlex.split(command["example"]), cwd=folder, DSTACK_AESTHETICS_DB=library)
            for group, command in COMMANDS
            if group == name and command["name"] not in DOWNLOADS and all(found[key] for key in command["needs"])
        }

    groups = list(dict.fromkeys(group for group, _ in COMMANDS))
    with ThreadPoolExecutor(len(groups)) as pool:
        return {name: run for runs in pool.map(run_group, groups) for name, run in runs.items()}


@uses_the_examples
@pytest.mark.parametrize("command", [command for _, command in COMMANDS], ids=NAMES)
def test_the_example_runs(command, example_runs):
    if command["name"] in DOWNLOADS or "gemini" in command["needs"]:
        args = cli.build_parser().parse_args(shlex.split(command["example"]))
        assert args.command == command["name"]
        return
    run = example_runs.get(command["name"])
    if run is None:
        pytest.skip(f"needs {', '.join(requirements.NEEDS[key].what for key in command['needs'])}")
    assert run.returncode == 0, run.stderr[-2_000:] or run.stdout[-2_000:]
    report = json.loads(run.stdout)
    assert report["ok"] is True
    assert report.get("placeholder", False) is (command["gemini"] == "stand-in"), "Command.stand_in does not fit"
    assert len(run.stdout) <= EXAMPLE_OUTPUT_LIMIT, f"printed {len(run.stdout)} bytes"


@uses_the_examples
@pytest.mark.browser
def test_every_page_that_a_command_makes_passes_the_audit(example_folder, example_runs, in_other_fonts):
    inputs = ("page.html", "index.html")
    pages = [page for page in sorted(example_folder.rglob("*.html")) if page.name not in inputs]
    assert len(pages) >= 9

    def audit(page: Path) -> dict:
        return json.loads(dstack("dom-audit", str(page), "--responsive", "--a11y", "--craft", cwd=page.parent).stdout)

    with ThreadPoolExecutor(3) as pool:
        reports = dict(zip((page.name for page in pages), pool.map(audit, pages), strict=True))
    failed = {name: report for name, report in reports.items() if not report["ok"] or "warnings" in report}
    assert not failed, json.dumps(failed, indent=1)
    assert {page.name: found for page in pages if (found := in_other_fonts(page))} == {}


# --- The registry ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize("command", [command for _, command in COMMANDS], ids=NAMES)
def test_the_summary_and_the_help_are_usable(command):
    assert command["example"].split()[0] == command["name"]
    assert set(command["needs"]) <= set(requirements.NEEDS)
    assert len(command["summary"]) <= 80 and not command["summary"].endswith(".")
    help_text = dstack(command["name"], "--help").stdout
    assert command["summary"] in " ".join(help_text.split())
    assert "example:" in help_text


def test_the_skill_warns_about_every_command_that_always_calls_google():
    rule = re.search(r"\*\*Ask before you spend\.\*\*.*", (SKILL / "SKILL.md").read_text(encoding="utf-8"))[0]
    always = {command["name"] for _, command in COMMANDS if command["gemini"] == "needed"}
    assert always and always <= set(re.findall(r"`([a-z-]+)`", rule))


def _parsers(parser: argparse.ArgumentParser):
    yield parser
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            for child in dict.fromkeys(action.choices.values()):
                yield from _parsers(child)


def test_every_option_is_explained():
    silent = [
        f"{parser.prog} {'/'.join(action.option_strings) or action.dest}"
        for parser in _parsers(cli.build_parser())
        for action in parser._actions
        if not action.help and not isinstance(action, argparse._SubParsersAction)
    ]
    assert silent == []


def _documented_calls():
    """Each command that a document shows with options: (place, command, options)."""
    names = "|".join(re.escape(command["name"]) for _, command in COMMANDS)
    call = re.compile(rf"(?:^|dstack_cli\.py[\"']? |\$DSTACK[\"']? |\bdstack )({names})\b([^|;&`]*)")
    root = SKILL.parents[1]
    for doc in [*root.glob("*.md"), *root.glob("showcases/*.md"), *SKILL.parent.rglob("*.md")]:
        if "node_modules" in doc.parts:
            continue
        text = doc.read_text(encoding="utf-8").replace("\\\n", " ")
        fenced = [line.strip() for block in re.findall(r"```\w*[^\n]*\n(.*?)```", text, re.S) for line in block.split("\n")]
        spans = re.findall(r"`([^`\n]+)`", re.sub(r"```.*?```", "", text, flags=re.S))
        for code in fenced + spans:
            for name, rest in call.findall(code):
                if options := re.findall(r"(?<![\w-])--[a-z][\w-]*", rest):
                    yield f"{doc.relative_to(root)}: {code[:90]}", name, options


def test_every_option_in_the_documents_exists():
    known: dict[str, set[str]] = {}
    subcommands = next(a for a in cli.build_parser()._actions if isinstance(a, argparse._SubParsersAction))
    for name, parser in subcommands.choices.items():
        known[name] = {flag for p in _parsers(parser) for action in p._actions for flag in action.option_strings}
    calls = list(_documented_calls())
    assert len(calls) > 40, "the pattern no longer finds the commands"
    assert [(place, option) for place, name, options in calls for option in options if option not in known[name]] == []


def test_command_names_are_unique_and_help_lists_each_once():
    assert len(set(NAMES)) == len(NAMES)
    lines = dstack("--help").stdout.splitlines()
    assert [line.split()[0] for line in lines if line.startswith("  ")] == NAMES


# --- Failures -------------------------------------------------------------------------------------------------


def failure(run: subprocess.CompletedProcess[str]) -> dict:
    assert run.returncode == 2, (run.returncode, run.stdout, run.stderr)
    assert "Traceback" not in run.stderr
    report = json.loads(run.stderr)
    assert report["ok"] is False
    return report


def test_no_arguments_prints_the_command_list():
    run = dstack()
    assert run.returncode == 2 and "dom-audit" in run.stdout


@pytest.mark.parametrize(
    ("typed", "meant"), [("dom-audti", "dom-audit"), ("blindpack", "blind-pack"), ("audit", "dom-audit")]
)
def test_a_mistyped_command_names_the_real_one(typed, meant):
    assert meant in failure(dstack(typed))["error"]


def test_a_missing_argument_shows_the_example():
    report = failure(dstack("contrast", "#fff"))
    assert "bg_hex" in report["error"] and report["example"].startswith("dstack_cli.py contrast")


def test_a_failed_action_shows_its_own_example():
    report = failure(dstack("workbench", "note", "piece"))
    assert report["example"].startswith("dstack_cli.py workbench note piece --x ")


def test_an_unknown_option_shows_the_usage_of_that_command():
    assert failure(dstack("dom-audit", "page.html", "--nope"))["usage"].startswith("dstack_cli.py dom-audit ")


def test_the_help_gives_the_full_path_of_its_input_files():
    example = dstack("solve", "--help").stdout.split("example:\n", 1)[1].split()
    assert Path(example[2]).is_file()


@pytest.mark.parametrize(
    "error, rule",
    [
        ("Nano Banana generation failed: <urlopen error [Errno -3] Temporary failure in name resolution>", "read_url"),
        ("[Errno 30] Read-only file system: 'camera.png'", "write_file"),
    ],
)
def test_a_refusal_by_the_sandbox_of_antigravity_is_explained(error, rule, monkeypatch, capsys):
    """Without this, the user of the agent only hears that the network or the disk is broken."""
    monkeypatch.setenv("ANTIGRAVITY_AGENT", "1")
    assert cli._failure(RuntimeError(error)) == 2
    assert f"allow {rule}(" in json.loads(capsys.readouterr().err)["note"]
    monkeypatch.delenv("ANTIGRAVITY_AGENT")
    cli._failure(RuntimeError(error))
    assert "note" not in json.loads(capsys.readouterr().err)


def test_a_missing_field_is_named(tmp_path):
    spec = tmp_path / "arm.json"
    spec.write_text('{"root": [0, 0, 0], "target": [1, 1, 0], "lengths": [1, 1]}')
    assert "'pole'" in failure(dstack("solve", str(spec)))["error"]


@pytest.mark.parametrize(("module", "command"), [("playwright", "dom-audit"), ("lancedb", "aesthetics-atlas")])
def test_a_missing_package_says_what_to_install(module, command, tmp_path):
    blocker = f"import sys; sys.modules[{module!r}] = None\n"
    (tmp_path / "sitecustomize.py").write_text(blocker)
    example = next(entry["example"] for _, entry in COMMANDS if entry["name"] == command)
    (tmp_path / "page.html").write_text("<title>Empty</title>")
    report = failure(dstack(*shlex.split(example), cwd=tmp_path, PYTHONPATH=str(tmp_path)))
    assert module in report["install"]


@pytest.mark.parametrize("program", [CLI, SKILL.parent / "visual-essay-studio/bin/vstudio"], ids=lambda path: path.name)
def test_even_doctor_says_so_when_pillow_is_missing(program, tmp_path):
    (tmp_path / "sitecustomize.py").write_text("import sys; sys.modules['PIL'] = None\n")
    env = os.environ | {"PYTHONPATH": str(tmp_path)}
    run = subprocess.run([sys.executable, str(program), "doctor"], env=env, capture_output=True, text=True)
    report = failure(run)
    assert "Pillow" in report["error"] and report["install"].endswith("-m pip install Pillow")


def test_an_install_command_fills_the_python_that_runs_dstack(monkeypatch):
    monkeypatch.setattr(requirements.shutil, "which", lambda name: "/usr/bin/python3")
    for path, expected in (("/usr/bin/python3", "python3 -m pip"), ("/opt/python3.13", "/opt/python3.13 -m pip")):
        monkeypatch.setattr(requirements.sys, "executable", path)
        assert requirements.NEEDS["library"].hint()["install"].startswith(expected)


@pytest.mark.parametrize(
    ("error", "package"),
    [
        (ModuleNotFoundError("No module named 'google'", name="google"), "google-genai"),
        (ImportError("No module named brotli"), "'fonttools[woff]'"),  # how fontTools refuses a .woff2 file
        (ModuleNotFoundError("No module named 'sentencepiece'", name="sentencepiece"), "sentencepiece"),
    ],
)
def test_a_package_has_the_name_that_pip_knows(error, package):
    assert requirements.explain(error)["install"].endswith(f"-m pip install {package}")


def test_an_old_python_continues_in_a_newer_one_or_says_so(monkeypatch, capsys):
    class Continued(Exception):
        pass

    def execv(path, argv):
        raise Continued(path, argv)

    monkeypatch.setattr(requirements.sys, "version_info", (3, 9, 6))
    monkeypatch.setattr(requirements.sys, "argv", ["dstack_cli.py", "doctor"])
    monkeypatch.setattr(requirements.os, "execv", execv)
    monkeypatch.setattr(requirements.shutil, "which", lambda name: f"/bin/{name}" if name == "python3.13" else None)
    with pytest.raises(Continued) as continued:
        requirements.check_basics()
    assert continued.value.args == ("/bin/python3.13", ["/bin/python3.13", "dstack_cli.py", "doctor"])

    monkeypatch.setattr(requirements.shutil, "which", lambda name: None)
    with pytest.raises(SystemExit) as stopped:
        requirements.check_basics()
    assert stopped.value.code == 2 and "This is Python 3.9" in json.loads(capsys.readouterr().err)["error"]


def test_search_answers_from_the_shipped_recipes_without_the_library(tmp_path):
    (tmp_path / "sitecustomize.py").write_text("import sys; sys.modules['lancedb'] = None\n")
    run = dstack("aesthetics-search", "risograph poster", cwd=tmp_path, PYTHONPATH=str(tmp_path))
    report = json.loads(run.stdout)
    assert run.returncode == 0 and report["code_craft_recipes"][0]["id"] == "print-separation-plate"
    assert "lancedb" in report["library"]["install"]


def test_a_reader_that_stops_early_is_no_error():
    """As in ``dstack doctor | head``. The command keeps its own exit code."""
    run = subprocess.Popen([sys.executable, str(CLI), "contrast", "#777", "#888"], stdout=-1, stderr=-1, text=True)
    run.stdout.close()
    assert (run.stderr.read(), run.wait(timeout=60)) == ("", 1)


def test_a_start_folder_that_was_deleted_is_named_as_the_problem(tmp_path):
    (tmp_path / "gone").mkdir()
    shell = ["sh", "-c", 'rmdir "$PWD" && exec "$@"', "sh", sys.executable, str(CLI), "dom-audit", "page.html"]
    run = subprocess.run(shell, cwd=tmp_path / "gone", capture_output=True, text=True, timeout=60)
    assert run.returncode == 2 and "no longer exists" in json.loads(run.stderr)["error"]


def test_a_full_disk_is_not_taken_for_a_deleted_start_folder(capsys):
    """Python's tempfile raises the same kind of error, also without a file name."""
    assert cli._failure(FileNotFoundError(2, "No usable temporary directory found in ['/tmp']")) == 2
    assert "No usable temporary directory" in json.loads(capsys.readouterr().err)["error"]


def test_a_new_style_library_is_never_compared_with_another_backend(tmp_path):
    """The styles that ship with dstack are embedded locally, and vectors of two backends cannot be compared."""
    pytest.importorskip("lancedb")
    library = tmp_path / "styles.lance"
    search = ("aesthetics-search", "risograph poster", "--db", str(library))
    for backend, fix in (("siglip", "--mode reembed-siglip"), ("gemini", "Leave out --backend")):
        found = json.loads(dstack(*search, "--backend", backend, GEMINI_API_KEY="x").stdout)
        assert found["hits"] and found["modality"] == "bm25" and fix in found["note"]
    found = json.loads(dstack(*search).stdout)
    assert found["hits"] and found["modality"] != "bm25" and "note" not in found


def test_harvest_starts_without_a_style_library(tmp_path):
    pytest.importorskip("lancedb")
    collect = ("aesthetics-harvest", "--gap-per-source", "0", "--proof-limit", "0", "--db", str(tmp_path / "new.lance"))
    run = dstack(*collect)
    assert run.returncode == 0, run.stderr
    assert json.loads(run.stdout)["total_visual_after"] > 0
    run = dstack(*collect[:3], "--proof-limit", "3", *collect[5:])  # without a model there is nothing to draw with
    assert json.loads(run.stdout)["proof_report"] is None
    run = dstack(*collect[:-1], str(tmp_path / "other.lance"), "--backend", "gemini", GEMINI_API_KEY="x")
    assert run.returncode == 2 and "--mode stream" in json.loads(run.stderr)["error"]


def test_every_name_taken_from_another_module_exists():
    """The linter sees one file at a time. Such a typo crashed aesthetics-harvest, on a line that no test had run."""
    pytest.importorskip("lancedb")
    files = {path.relative_to(SCRIPTS).with_suffix(""): path for path in SCRIPTS.rglob("*.py")}
    files = {".".join(name.parts).removesuffix(".__init__"): path for name, path in files.items()}
    modules = {name: importlib.import_module(name) for name in files}
    missing = []
    for name, path in files.items():
        nodes = list(ast.walk(ast.parse(path.read_text(encoding="utf-8"))))
        ours = {}  # what this file calls the other modules
        taken = []
        for node in nodes:
            if isinstance(node, ast.Import):
                ours |= {alias.asname or alias.name: modules[alias.name] for alias in node.names if alias.name in modules}
            elif isinstance(node, ast.ImportFrom):
                source = importlib.util.resolve_name("." * node.level + (node.module or ""), modules[name].__package__)
                if source in modules:
                    taken += [(node.lineno, modules[source], alias.name) for alias in node.names]
                    ours |= {alias.asname or alias.name: vars(modules[source]).get(alias.name) for alias in node.names}
        for node in nodes:
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
                if inspect.ismodule(module := ours.get(node.value.id)):
                    taken.append((node.lineno, module, node.attr))
        missing += [f"{path.name}:{line} {module.__name__}.{it}" for line, module, it in taken if not hasattr(module, it)]
    assert missing == []


def test_a_crash_is_never_reported_as_a_failed_check(monkeypatch, capsys):
    """Exit 1 means that a check ran and failed. An agent acts on it, so a bug must not look the same."""
    contrast = next(command for command in cli.iter_commands() if "contrast" in command.names)

    def broken(args):
        raise ZeroDivisionError("division by zero")

    monkeypatch.setattr(cli.checks, "COMMANDS", (contrast._replace(run=broken),))
    monkeypatch.delenv("DSTACK_DEBUG", raising=False)
    assert cli.main(["contrast", "#000", "#fff"]) == 2
    report = json.loads(capsys.readouterr().err)
    assert "ZeroDivisionError" in report["error"] and report["where"].startswith("test_cli_contract.py")


def test_progress_goes_to_stderr_and_stdout_holds_only_the_result(monkeypatch, capsys):
    contrast = next(command for command in cli.iter_commands() if "contrast" in command.names)

    def chatty(args):
        print("[1/5] Reading the archive")
        return contrast.run(args)

    monkeypatch.setattr(cli.checks, "COMMANDS", (contrast._replace(run=chatty),))
    assert cli.main(["contrast", "#000", "#fff"]) == 0
    printed = capsys.readouterr()
    assert json.loads(printed.out)["ok"] is True
    assert "[1/5]" in printed.err


# --- Honesty --------------------------------------------------------------------------------------------------


def test_an_offline_stand_in_never_passes_for_a_finished_image(tmp_path):
    run = dstack("shoot", "--prompt", "A brass camera on pale stone", "--out", "camera.png", cwd=tmp_path)
    report = json.loads(run.stdout)
    assert report["placeholder"] is True and "--backend gemini" in report["note"]
    assert report["gate_passed"] is False and report["jury"]["route"] == "PLACEHOLDER"
