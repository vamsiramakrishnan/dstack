"""Install dstack's skills for your coding agent, and list or remove them."""

import argparse
import difflib
import fcntl
import hashlib
import importlib.util
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from collections import namedtuple
from contextlib import contextmanager, suppress
from datetime import datetime
from fnmatch import fnmatch
from functools import cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from skill_manifest import load_all  # noqa: E402

SKILLS = Path(__file__).resolve().parents[1] / "skills"
ALWAYS_SKIP = ("node_modules", "__pycache__", "*.pyc", ".ruff_cache", ".pytest_cache", ".DS_Store")  # never copied
RECORD = ".dstack-install.json"  # in each installed skill: its version and file hashes
say_once = cache(print)  # a repeated message is dropped
# user: skills folder under the home folder. Its first part shows that the agent is in use.
ASK = "type /{skill}, then say what you want to make"
Host = namedtuple("Host", "label user project ask", defaults=[ASK])
CURSOR_ASK = "say what you want to make. The agent picks up {skill} when the request fits"
HOSTS = {
    "antigravity": Host("Antigravity", ".gemini/config/skills", ".agents/skills"),
    "claude": Host("Claude Code", ".claude/skills", ".claude/skills"),
    "codex": Host("Codex", ".codex/skills", ".agents/skills", ASK.replace("/", "$")),
    "cursor": Host("Cursor", ".cursor/skills", ".cursor/skills", CURSOR_ASK),
}


def select_skills(only, available=None):
    available = load_all(SKILLS) if available is None else available
    selected = []

    def include(name):
        if name not in available:
            raise ValueError(f"Unknown skill {name!r}. Available: {', '.join(available)}")
        if name not in selected:
            for dependency in available[name].requires:  # load_all has already rejected cycles
                include(dependency)
            selected.append(name)

    for name in available if only is None else only.split(","):
        include(name.strip())
    return selected


def package_ignore(skill_root, manifest):
    """A copytree ignore callable that drops build caches and the manifest's [package] exclude globs."""
    skip = shutil.ignore_patterns(*ALWAYS_SKIP)

    def ignore(directory, names):
        rel = Path(directory).relative_to(skill_root)
        return set(skip(directory, names)) | {name for name in names if manifest.excluded((rel / name).as_posix())}

    return ignore


@contextmanager
def locked_directory(path):
    """Serialize updates across installers without writing lockfiles into skill discovery."""
    path.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def install_runtime():
    if not shutil.which("npm"):
        raise ValueError("--with-runtime needs npm. Install Node 18 or newer (nodejs.org) or drop the flag.")
    cache = Path.home() / ".cache" / "dstack-runtime"
    with locked_directory(cache), tempfile.TemporaryDirectory(dir=cache) as staging:
        stage = Path(staging)
        for name in ("package.json", "package-lock.json"):
            shutil.copy2(SKILLS / "dstack/runtime" / name, stage / name)
        subprocess.run(["npm", "ci", "--prefix", str(stage)], check=True)
        replace_entries(stage, cache, ("node_modules", "package.json", "package-lock.json"))
    print(f"Installed JavaScript dependencies in {cache}")


def installed_version(skill):
    """The version a skill folder states. An install made before the record says it in its code or SKILL.md."""
    line = r'^\s*(?:__version__ =|"version":|version:)\s*"?([^",\s]+)'
    for path in (skill / RECORD, skill / "scripts/dstack_commands/__init__.py", skill / "SKILL.md"):
        if path.is_file() and (match := re.search(line, path.read_text(encoding="utf-8"), re.MULTILINE)):
            return match[1]
    return "unknown"


def file_hashes(root):
    """Hash each file of a skill. The record and the caches that running a skill leaves behind do not count."""
    paths = {p.relative_to(root).as_posix(): p for p in root.rglob("*") if p.is_symlink() or p.is_file()}
    return {
        name: f"link:{p.readlink()}" if p.is_symlink() else hashlib.sha256(p.read_bytes()).hexdigest()
        for name, p in paths.items()
        if name != RECORD and not any(fnmatch(part, skip) for part in name.split("/") for skip in ALWAYS_SKIP)
    }


def save_edits(pairs):
    """Before installed skills are replaced (old, new) or removed (old, None), copy the user's changes aside."""
    backup = Path.home() / ".dstack/backups" / datetime.now().strftime("%Y-%m-%d-%H%M%S.%f")
    for old, new in pairs:
        if not old.exists():
            continue
        why = f"You had changed files in {old.parent}."
        try:
            recorded = dict(json.loads((old / RECORD).read_text(encoding="utf-8"))["files"])
        except (OSError, ValueError, KeyError, TypeError):
            recorded = {}
            why = f"The earlier install in {old.parent} has no record of its files, so all that differ were kept."
        replacement = file_hashes(new) if new else {}
        for name, digest in file_hashes(old).items():
            if digest not in (recorded.get(name), replacement.get(name)):
                (backup / old.name / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(old / name, backup / old.name / name, follow_symlinks=False)
                say_once(f"{why} Your copies are in {backup}")


def replace_entries(stage, target, names):
    backup = stage / ".previous"
    backup.mkdir()
    replaced = []
    try:
        for name in names:
            if os.path.lexists(target / name):
                (target / name).rename(backup / name)
            replaced.append(name)
            (stage / name).rename(target / name)
    except BaseException:
        for name in reversed(replaced):
            if os.path.lexists(target / name):
                (target / name).rename(stage / name)
            if os.path.lexists(backup / name):
                (backup / name).rename(target / name)
        raise


def is_bundled_skill(path):
    """Recognize prior releases by their SKILL.md header, including pre-manifest installs."""
    entry = path / "SKILL.md"
    if path.is_symlink() or entry.is_symlink() or not entry.is_file():
        return False
    try:
        lines = entry.read_text(encoding="utf-8").splitlines()
        header = lines[1 : lines.index("---", 1)]
    except (OSError, ValueError):
        return False
    return lines[0] == "---" and f"name: {path.name}" in header and "    author: visual-essay-studio" in header


def check_destination(target, selected):
    if SKILLS == target or SKILLS in target.parents or any(target / name in SKILLS.parents for name in selected):
        raise ValueError("Choose a skill destination that does not overwrite or recursively copy the source checkout.")
    for name in selected:
        if os.path.lexists(target / name) and not is_bundled_skill(target / name):
            raise ValueError(f"Preserved existing {target / name}. Move it aside or choose a different --target.")


def update_legacy_discovery(target, selected):
    """Keep previous installs visible to the CLI at the same revision as the App."""
    legacy = Path.home() / ".gemini/skills"
    if not legacy.is_dir() or legacy.resolve() == target:
        return
    with locked_directory(legacy), tempfile.TemporaryDirectory(dir=legacy, prefix=".dstack-link-") as staging:
        stage, names = Path(staging), []
        for name in selected:
            old = legacy / name
            if not os.path.lexists(old) or (old.is_symlink() and old.readlink() == target / name):
                continue
            if not is_bundled_skill(old):
                print(f"Antigravity CLI may prefer {old}. Inspect its source using /skills.", file=sys.stderr)
                continue
            (stage / name).symlink_to(target / name, target_is_directory=True)
            names.append(name)
        if names:
            save_edits([(legacy / name, target / name) for name in names])
            replace_entries(stage, legacy, names)
            print(f"Linked earlier CLI install to shared skills: {', '.join(names)}")


def destinations(args, found):
    """Map each skills folder to act on to the targets that named it. ``found`` holds the agents seen in home."""
    folders = {}
    for name in dict.fromkeys(args.target or found or ["antigravity"]):
        if name in HOSTS:
            folder = Path.cwd() / HOSTS[name].project if args.project else Path.home() / HOSTS[name].user
        elif name == "workspace":
            folder = Path.cwd() / ".agents/skills"
        elif "/" not in name and name not in (".", "..") and not name.startswith("~"):
            close = difflib.get_close_matches(name.lower(), [*HOSTS, "workspace"], n=1)
            hint = f"Did you mean --target {close[0]}?" if close else f"Use {', '.join(HOSTS)} or workspace."
            raise ValueError(f"Unknown target {name!r}. {hint} For a folder, write ./{name}")
        elif args.project:
            raise ValueError(f"--project chooses the folder. Give --target an agent name, not {name!r}.")
        else:
            folder = Path(name).expanduser()
        folders.setdefault(folder.resolve(), []).append(name)
    return folders


def explain_choice(args, found):
    """Without --target, say which agents were chosen and how to choose another."""
    if args.target:
        return
    if found:
        labels = " and ".join(HOSTS[key].label for key in found)
        folders = " and ".join(f"~/{HOSTS[key].user.split('/')[0]}" for key in found)
        print(f"Chose {labels} because of {folders}. --target chooses another.")
        return
    print("Chose Antigravity because no agent's folder was found in your home folder.")
    script = "./install.sh" if Path.cwd() == SKILLS.parent else str(SKILLS.parent / "install.sh")
    for key, host in HOSTS.items():
        if key != "antigravity":
            print(f"  For {host.label}: {shlex.join([script, *sys.argv[1:], '--target', key])}")


def report(folder, names, selected, skill, previous, args):
    version = installed_version(SKILLS / "dstack")
    what = f"{'Reinstalled' if previous else 'Installed'} dstack {version}"
    if previous and previous != version:
        what = f"Updated dstack from {previous} to {version}"
    hosts = [HOSTS[name] for name in names if name in HOSTS]
    labels = " and ".join(host.label for host in hosts)
    project = " in this project" if args.project or "workspace" in names else ""
    skills = f"{len(selected)} skills" if args.only is None else ", ".join(selected)
    print(f"{what}{f' for {labels}' if labels else ''}{project}: {skills} in {folder}")
    for host in hosts:
        print(f"Next: start a new {host.label} session{project} and {host.ask.format(skill=skill)}.")
    if not hosts:
        print(f"Next: start a new session in an agent that reads this folder and ask for {skill} by name.")


def report_requirements(folder, selected):
    python = os.environ.get("DSTACK_PYTHON", "python3")
    if python != "python3":
        print(f"python3 here is not 3.12 or newer. Ask your agent to run dstack's commands with {python}.")
    if not importlib.util.find_spec("PIL"):
        print(f"The dstack commands also need Pillow. Install it with: {python} -m pip install Pillow")
    elif "dstack" in selected:
        cli = folder / "dstack/scripts/dstack_cli.py"
        missing = []
        with suppress(OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):  # only a hint
            run = subprocess.run([sys.executable, "-B", str(cli), "doctor"], capture_output=True, timeout=60)
            missing = [item["what"] for item in json.loads(run.stdout)["missing"]]
        if missing:
            print(f"Optional, not found: {', '.join(missing)}.\nTo install: {python} {shlex.quote(str(cli))} doctor")


def install(folders, args):
    available = load_all(SKILLS)
    selected = select_skills(args.only, available)
    primary = "dstack" if "dstack" in selected else selected[-1]
    for folder in folders:  # check every destination before changing any of them
        check_destination(folder, selected)
    if args.with_runtime:
        install_runtime()
    for folder, names in folders.items():
        main_skill = folder / primary
        with locked_directory(folder), tempfile.TemporaryDirectory(dir=folder, prefix=".dstack-install-") as staging:
            stage = Path(staging)
            for name in selected:
                skip = package_ignore(SKILLS / name, available[name])
                shutil.copytree(SKILLS / name, stage / name, symlinks=True, ignore=skip)
                record = {"version": installed_version(SKILLS / "dstack"), "files": file_hashes(stage / name)}
                (stage / name / RECORD).write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
            # Recheck under the lock after staging and any npm install.
            check_destination(folder, selected)
            dated = primary == "dstack" or (main_skill / RECORD).is_file()  # siblings number themselves
            previous = installed_version(main_skill) if dated and main_skill.exists() else None
            save_edits([(folder / name, stage / name) for name in selected])
            replace_entries(stage, folder, selected)
        if "antigravity" in names and not args.project:
            update_legacy_discovery(folder, selected)
        report(folder, names, selected, primary, previous, args)
    return selected


def uninstall(folders, args):
    """Remove the bundled skills, and links to them from the older Antigravity folder."""
    only = None if args.only is None else [name.strip() for name in args.only.split(",")]
    if only:
        select_skills(args.only)  # reject unknown names
    for folder in folders:
        names = [p.name for p in sorted(folder.glob("*")) if is_bundled_skill(p) and (only is None or p.name in only)]
        if names:
            check_destination(folder, names)  # never remove the source checkout
            with locked_directory(folder), tempfile.TemporaryDirectory(dir=folder, prefix=".dstack-remove-") as stage:
                save_edits([(folder / name, None) for name in names])
                for name in names:
                    (folder / name).rename(Path(stage) / name)
                    link = Path.home() / ".gemini/skills" / name
                    if link.is_symlink() and link.readlink() == folder / name:
                        link.unlink()
        print(f"Removed {', '.join(names)} from {folder}" if names else f"No dstack skills to remove in {folder}")


def list_installed(folders):
    unique, lines = dict.fromkeys(folder.resolve() for folder in folders), []
    for folder in unique:
        if skills := sorted(filter(is_bundled_skill, folder.glob("*"))):
            lines.append(f"{folder}\n  " + ", ".join(f"{p.name} {installed_version(p)}" for p in skills))
    print("\n".join(lines) or f"No dstack skills found in {', '.join(map(str, unique))}")


def main():
    parser = argparse.ArgumentParser(prog="install.sh", description=__doc__)
    target_help = "agent name, workspace or folder; may repeat. Default: every agent found, else antigravity"
    parser.add_argument("--target", "-t", action="append", help=target_help)
    parser.add_argument("--project", action="store_true", help="use the current project's skills folder for the agent")
    parser.add_argument("--only", help="comma-separated skills; installing one adds the skills it requires")
    action = parser.add_mutually_exclusive_group()
    action.add_argument(
        "--with-runtime", action="store_true", help="also install the npm packages that bundle 3D pages"
    )
    action.add_argument("--list", action="store_true", help="show what is installed, where and which version")
    action.add_argument("--uninstall", action="store_true", help="remove dstack's skills from the chosen target")
    args = parser.parse_args()
    try:
        found = [key for key, host in HOSTS.items() if (Path.home() / host.user.split("/")[0]).is_dir()]
        folders = destinations(args, found)
        if args.list:
            user = [] if args.project else [*(host.user for host in HOSTS.values()), ".gemini/skills"]
            every = [Path.home() / path for path in user] + [Path.cwd() / host.project for host in HOSTS.values()]
            list_installed(folders if args.target else every)
        elif args.uninstall:
            uninstall(folders, args)
            explain_choice(args, found)
        else:
            selected = install(folders, args)
            explain_choice(args, found)
            report_requirements(next(iter(folders)), selected)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(2, f"{'Uninstall' if args.uninstall else 'Installation'} failed: {error}\n")


if __name__ == "__main__":
    main()
