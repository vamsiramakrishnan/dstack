"""Install the bundled skills and their local runtime dependencies."""

import argparse
import fcntl
import os
import shutil
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from skill_manifest import load_all  # noqa: E402

SKILLS = Path(__file__).resolve().parents[1] / "skills"
# Never copied into an install, whatever a skill's manifest says.
ALWAYS_SKIP = ("node_modules", "__pycache__", "*.pyc", ".ruff_cache", ".pytest_cache", ".DS_Store")


def manifests():
    """Each skill's skill.toml: required siblings and what to leave out of an install."""
    return load_all(SKILLS)


def select_skills(only, available=None):
    available = manifests() if available is None else available
    names = list(available) if only is None else [name.strip() for name in only.split(",")]
    selected = []

    def include(name, chain=()):
        if name not in available:
            raise ValueError(f"Unknown skill {name!r}. Available: {', '.join(available)}")
        if name in chain:
            raise ValueError(f"Dependency cycle: {' -> '.join((*chain, name))}")
        if name in selected:
            return
        for dependency in available[name].requires:
            include(dependency, (*chain, name))
        selected.append(name)

    for name in names:
        include(name)
    return selected


def package_ignore(skill_root, manifest):
    """A copytree ignore callable that drops build caches and the manifest's [package] exclude globs."""
    skip = shutil.ignore_patterns(*ALWAYS_SKIP)

    def ignore(directory, names):
        ignored = set(skip(directory, names))
        rel = Path(directory).relative_to(skill_root)
        for name in names:
            if name not in ignored and manifest.excluded((rel / name).as_posix()):
                ignored.add(name)
        return ignored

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
    runtime = SKILLS / "dstack" / "runtime"
    cache = Path.home() / ".cache" / "dstack-runtime"
    with locked_directory(cache):
        with tempfile.TemporaryDirectory(dir=cache) as staging:
            stage = Path(staging)
            for name in ("package.json", "package-lock.json"):
                shutil.copy2(runtime / name, stage / name)
            subprocess.run(["npm", "ci", "--prefix", str(stage)], check=True)
            replace_entries(stage, cache, ("node_modules", "package.json", "package-lock.json"))
    print(f"Installed JavaScript dependencies in {cache}")


def replace_entries(stage, target, names):
    backup = stage / ".previous"
    backup.mkdir()
    replaced = []
    try:
        for name in names:
            old = target / name
            if old.exists() or old.is_symlink():
                old.rename(backup / name)
            replaced.append(name)
            (stage / name).rename(old)
    except BaseException:
        for name in reversed(replaced):
            installed = target / name
            if installed.exists() or installed.is_symlink():
                installed.rename(stage / name)
            previous = backup / name
            if previous.exists() or previous.is_symlink():
                previous.rename(installed)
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
    for name in selected:
        path = target / name
        if (path.is_symlink() or path.exists()) and not is_bundled_skill(path):
            raise ValueError(f"Preserved existing {path}. Move it aside or choose a different --target.")


def update_legacy_discovery(target, selected):
    """Keep previous installs visible to the CLI at the same revision as the App."""
    legacy = Path.home() / ".gemini/skills"
    if not legacy.is_dir() or legacy.resolve() == target:
        return
    with locked_directory(legacy):
        with tempfile.TemporaryDirectory(dir=legacy, prefix=".dstack-link-") as staging:
            stage = Path(staging)
            names = []
            for name in selected:
                old = legacy / name
                if not old.exists() and not old.is_symlink():
                    continue
                if old.is_symlink() and old.readlink() == target / name:
                    continue
                if not is_bundled_skill(old):
                    print(f"Antigravity CLI may prefer {old}. Inspect its source using /skills.", file=sys.stderr)
                    continue
                (stage / name).symlink_to(target / name, target_is_directory=True)
                names.append(name)
            if names:
                replace_entries(stage, legacy, names)
                print(f"Linked earlier CLI install to shared skills: {', '.join(names)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--target",
        "-t",
        default="antigravity",
        help="antigravity (App + CLI), workspace (.agents/skills), claude, cursor, codex or a path",
    )
    parser.add_argument("--only", help="comma-separated skills, including required sibling dependencies")
    parser.add_argument(
        "--with-runtime", action="store_true", help="install locked npm dependencies in ~/.cache/dstack-runtime"
    )
    args = parser.parse_args()
    targets = {
        "antigravity": Path.home() / ".gemini/config/skills",
        "workspace": Path.cwd() / ".agents/skills",
        **{name: Path.home() / f".{name}/skills" for name in ("claude", "cursor", "codex")},
    }
    target = targets.get(args.target, Path(args.target).expanduser()).resolve()
    try:
        available = manifests()
        selected = select_skills(args.only, available)
        if SKILLS == target or SKILLS in target.parents or any(target / name in SKILLS.parents for name in selected):
            raise ValueError(
                "Choose a skill destination that does not overwrite or recursively copy the source checkout."
            )
        for name in selected:
            if not (SKILLS / name / "SKILL.md").is_file():
                raise ValueError(f"Missing skill source: {name}/SKILL.md")
        if args.with_runtime:
            check_destination(target, selected)
            install_runtime()
        with locked_directory(target):
            with tempfile.TemporaryDirectory(dir=target, prefix=".dstack-install-") as staging:
                stage = Path(staging)
                for name in selected:
                    shutil.copytree(
                        SKILLS / name,
                        stage / name,
                        symlinks=True,
                        ignore=package_ignore(SKILLS / name, available[name]),
                    )
                # Recheck under the lock after staging and any npm install.
                check_destination(target, selected)
                replace_entries(stage, target, selected)
        if args.target == "antigravity":
            update_legacy_discovery(target, selected)
        for name in selected:
            print(f"Installed {name} -> {target / name}")
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Installation failed: {error}\n")


if __name__ == "__main__":
    main()
