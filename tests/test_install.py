import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
import venv
from pathlib import Path
from unittest.mock import patch

from scripts.install_skills import replace_entries

ROOT = Path(__file__).resolve().parents[1]
VERSION = re.search(
    r'__version__ = "([^"]+)"', (ROOT / "skills/dstack/scripts/dstack_commands/__init__.py").read_text()
)[1]
RECORD = ".dstack-install.json"
# No Gemini key, so the installed doctor always has at least one optional tool to report.
KEYS = ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GEMINI_ACCESS_TOKEN")


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.project = self.home / "project space"
        self.project.mkdir()

    def install(self, *args, check=True, env=None, cwd=None, script=None, shell="bash"):
        base = {key: value for key, value in os.environ.items() if key not in KEYS}
        return subprocess.run(
            [shell, str(script or ROOT / "install.sh"), *args], cwd=cwd or self.project, text=True,
            capture_output=True, check=check, env={**base, "HOME": str(self.home), **(env or {})},
        )

    def tools(self, *names, python3=None):
        """A PATH folder holding only these programs, and python3 (a script, or this Python)."""
        folder = Path(tempfile.mkdtemp(dir=self.home, prefix="bin-"))
        for name in ("bash", "dirname", "grep", "sort", *names):
            (folder / name).symlink_to(shutil.which(name))
        if python3 is None:
            (folder / "python3").symlink_to(sys.executable)
        elif python3:
            (folder / "python3").write_text(f"#!/bin/sh\n{python3}\n")
            (folder / "python3").chmod(0o755)
        return folder

    def backups(self):
        root = self.home / ".dstack/backups"
        return sorted(p.relative_to(root).parts[1:] for p in root.rglob("*") if p.is_file())

    def test_shared_antigravity_default_and_scoped_update(self):
        self.install()
        dest = self.home / ".gemini/config/skills"
        self.assertEqual(len(list(dest.glob("*/SKILL.md"))), 5)
        nearby = dest / "essay-tactic-composer" / "keep.txt"  # not a dependency of dstack
        nearby.write_text("local", encoding="utf-8")
        selected = dest / "dstack" / "obsolete.txt"
        selected.touch()
        self.install("--only", "dstack")
        self.assertEqual(nearby.read_text(encoding="utf-8"), "local")
        self.assertFalse(selected.exists())
        result = subprocess.run(
            ["python3", str(dest / "dstack/scripts/dstack_cli.py"), "contrast", "#0E44B8", "#F4F0E8"],
            cwd=self.project, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_default_update_links_previous_cli_install_and_keeps_other_skills(self):
        legacy = self.home / ".gemini/skills"
        self.install("--target", str(legacy), "--only", "dstack,visual-essay")
        custom = legacy / "visual-essay/SKILL.md"
        custom.write_text("User's visual essay skill")
        result = self.install("--only", "dstack,visual-essay")
        canonical = self.home / ".gemini/config/skills/dstack"
        self.assertTrue((legacy / "dstack").is_symlink())
        self.assertEqual((legacy / "dstack").resolve(), canonical)
        self.assertEqual(custom.read_text(), "User's visual essay skill")
        self.assertIn("/skills", result.stderr)
        self.install("--only", "dstack")
        self.assertEqual((legacy / "dstack").resolve(), canonical)

    def test_workspace_install_includes_required_siblings(self):
        self.install("--target", "workspace", "--only", "essay-tactic-composer, visual-essay")
        dest = self.project / ".agents/skills"
        self.assertEqual({s.parent.name for s in dest.glob("*/SKILL.md")},
                         {"dstack", "visual-essay", "visual-essay-studio", "essay-tactic-composer"})
        self.assertTrue((dest / "visual-essay-studio/bin/vstudio").is_file())
        self.assertTrue((dest / "visual-essay/scripts/essay.mjs").is_file())

    def test_checks_entire_selection_before_updating(self):
        dest = self.home / "custom"
        self.install("--target", str(dest), "--only", "dstack")
        selected = dest / "dstack" / "local.txt"
        selected.touch()
        result = self.install("--target", str(dest), "--only", "dstack,unknown", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(selected.is_file())

    def test_custom_dependency_blocks_the_entire_update_before_installing_runtime(self):
        self.install("--only", "dstack")
        dest = self.home / ".gemini/config/skills"
        notes = dest / "dstack/notes"
        notes.write_text("old install")
        custom = dest / "visual-essay/SKILL.md"
        # A document can mention the bundled metadata in its body.
        content = "---\nname: visual-essay\n---\nExample:\n    author: visual-essay-studio\n"
        custom.write_text(content)
        npm = self.project / "npm"
        npm.write_text('#!/bin/sh\ntouch "$HOME/npm-called"\nexit 1\n')
        npm.chmod(0o755)
        result = self.install("--only", "dstack", "--with-runtime", check=False,
                              env={"PATH": f"{self.project}{os.pathsep}{os.environ['PATH']}"})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(str(custom.parent), result.stderr)
        self.assertFalse((self.home / "npm-called").exists())
        self.assertEqual(custom.read_text(), content)
        self.assertEqual(notes.read_text(), "old install")

    def test_target_preserves_unmanaged_entries(self):
        for kind in ("file", "directory", "symlink", "dangling", "linked-skill-file"):
            with self.subTest(kind=kind):
                dest = self.project / kind
                dest.mkdir()
                entry = dest / "dstack"
                if kind == "file":
                    entry.write_text("local")
                elif kind in ("symlink", "dangling"):
                    entry.symlink_to(ROOT / "skills/dstack" if kind == "symlink" else dest / "missing")
                else:
                    entry.mkdir()
                    if kind == "linked-skill-file":
                        (entry / "SKILL.md").symlink_to(ROOT / "skills/dstack/SKILL.md")
                inode = entry.lstat().st_ino
                result = self.install("--target", str(dest), "--only", "dstack", check=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(str(entry), result.stderr)
                self.assertEqual(entry.lstat().st_ino, inode)
                self.assertFalse((dest / "visual-essay").exists())

    def test_failed_runtime_install_keeps_previous_skills_and_runtime(self):
        dest = self.project / "custom"
        self.install("--target", str(dest), "--only", "dstack")
        old_skill = dest / "dstack" / "existing"
        old_skill.touch()
        cache = self.home / ".cache/dstack-runtime/node_modules"
        cache.mkdir(parents=True)
        old_module = cache / "existing"
        old_module.touch()
        npm = self.project / "npm"
        npm.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        npm.chmod(0o755)
        result = self.install("--target", str(dest), "--only", "dstack", "--with-runtime",
                              check=False, env={"PATH": f"{self.project}{os.pathsep}{os.environ['PATH']}"})
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(old_module.is_file())
        self.assertTrue(old_skill.is_file())

    def test_failed_promotion_restores_prior_install(self):
        staging = self.project / "staged"
        staging.mkdir()
        for name in ("dstack", "visual-essay"):
            (staging / name).write_text("new")
            (self.project / name).write_text("old")
        rename = Path.rename

        def fail_second(source, target):
            if source == staging / "visual-essay":
                raise OSError("Cannot promote this entry")
            return rename(source, target)

        with patch.object(Path, "rename", fail_second), self.assertRaises(OSError):
            replace_entries(staging, self.project, ("dstack", "visual-essay"))
        self.assertEqual((self.project / "dstack").read_text(), "old")
        self.assertEqual((self.project / "visual-essay").read_text(), "old")

    def test_old_python3_is_passed_over_for_a_newer_one(self):
        bin_dir = self.tools(python3="echo 3.9")
        (bin_dir / "python3.14").symlink_to(sys.executable)
        result = self.install("--only", "visual-essay", env={"PATH": str(bin_dir)})
        self.assertIn("commands with python3.14", result.stdout)
        self.assertTrue((self.home / ".gemini/config/skills/visual-essay/SKILL.md").is_file())

    def test_no_new_enough_python_says_what_was_found(self):
        for python3, found in (("echo 3.9", "python3 is Python 3.9"), ("", "no python3")):
            with self.subTest(found=found):
                bin_dir = self.tools(python3=python3)
                result = self.install(env={"PATH": str(bin_dir)}, check=False)
                self.assertEqual(result.returncode, 2)
                self.assertIn("3.12 or newer", result.stderr)
                self.assertIn(found, result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertFalse((self.home / ".gemini").exists())

    def test_says_when_the_chosen_python_lacks_pillow(self):
        bare = self.home / "bare"
        venv.EnvBuilder(with_pip=False, symlinks=True).create(bare)
        result = self.install(env={"PATH": f"{bare / 'bin'}{os.pathsep}{os.environ['PATH']}"})
        self.assertIn("python3 -m pip install Pillow", result.stdout)

    def test_output_says_what_happened_and_how_to_start_in_each_agent(self):
        for target, label, start in (
            ("antigravity", "Antigravity", "type /dstack"),
            ("claude", "Claude Code", "type /dstack"),
            ("codex", "Codex", "type $dstack"),
            ("cursor", "Cursor", "picks up dstack when the request fits"),
        ):
            with self.subTest(target=target):
                out = self.install("--target", target).stdout
                self.assertIn(f"Installed dstack {VERSION} for {label}: 5 skills in {self.home}", out)
                self.assertIn(start, out)
                self.assertIn("Optional, not found: ", out)
                self.assertIn("a Gemini API key", out)
                self.assertRegex(out, r"To install: python3 .*dstack_cli\.py'? doctor")
                self.assertLessEqual(len(out.splitlines()), 12)

    def test_update_names_both_versions_and_keeps_what_differs_from_an_install_without_a_record(self):
        self.install("--target", "claude")
        skills = self.home / ".claude/skills"
        self.assertIn(f"Reinstalled dstack {VERSION}", self.install("--target", "claude").stdout)
        for skill in skills.iterdir():  # as an earlier installer left it
            (skill / RECORD).unlink()
        (skills / "dstack/scripts/dstack_commands/__init__.py").write_text("")
        header = skills / "dstack/SKILL.md"
        header.write_text(re.sub(r"(?m)^    version: .*", "    version: 8.0.0", header.read_text()))
        (skills / "visual-essay/mine.md").write_text("mine")
        out = self.install("--target", "claude").stdout
        self.assertIn(f"Updated dstack from 8.0.0 to {VERSION}", out)
        self.assertEqual(out.count("has no record of its files"), 1)
        kept = [("dstack", "SKILL.md"), ("dstack", "scripts", "dstack_commands", "__init__.py")]
        self.assertEqual(self.backups(), [*kept, ("visual-essay", "mine.md")])  # and none of the unchanged files
        self.assertNotIn("no record", self.install("--target", "claude").stdout)
        self.assertNotIn("no record", self.install("--target", "codex").stdout)
        # A sibling's own header version is not the version of dstack.
        (self.home / ".codex/skills/visual-essay" / RECORD).unlink()
        out = self.install("--target", "codex", "--only", "visual-essay").stdout
        self.assertIn(f"Installed dstack {VERSION}", out)
        self.assertNotIn("Updated", out)

    def test_update_copies_changed_files_aside_and_nothing_else(self):
        self.install("--target", "claude", "--only", "dstack")
        dstack = self.home / ".claude/skills/dstack"
        # A file that the next release changes is not an edit.
        record = json.loads((dstack / RECORD).read_text())
        (dstack / "skill.toml").write_text("as an earlier release shipped it")
        record["files"]["skill.toml"] = hashlib.sha256(b"as an earlier release shipped it").hexdigest()
        (dstack / RECORD).write_text(json.dumps(record))
        cache = dstack / "scripts/__pycache__"
        cache.mkdir()
        (cache / "run.pyc").write_text("cache")
        self.assertNotIn("changed files", self.install("--target", "claude").stdout)
        self.assertEqual(self.backups(), [])
        with (dstack / "SKILL.md").open("a") as file:
            file.write("my rule\n")
        (dstack / "notes").mkdir()
        (dstack / "notes/mine.md").write_text("mine")
        out = self.install("--target", "claude").stdout
        self.assertEqual(self.backups(), [("dstack", "SKILL.md"), ("dstack", "notes", "mine.md")])
        folder = Path(re.search(r"Your copies are in (.*)", out)[1])
        self.assertRegex(folder.name, r"^\d{4}-\d\d-\d\d")
        self.assertNotIn(self.home / ".claude/skills", folder.parents)
        self.assertIn("my rule", (folder / "dstack/SKILL.md").read_text())
        self.assertNotIn("my rule", (dstack / "SKILL.md").read_text())

    def test_linking_an_earlier_cli_install_keeps_edits_made_there(self):
        legacy = self.home / ".gemini/skills"
        self.install("--target", str(legacy), "--only", "dstack")
        (legacy / "dstack/mine.md").write_text("mine")
        self.install("--only", "dstack")
        self.assertTrue((legacy / "dstack").is_symlink())
        self.assertEqual(self.backups(), [("dstack", "mine.md")])

    def test_mistyped_target_is_an_error_and_creates_nothing(self):
        for word, hint in (("cluade", "--target claude?"), ("Codex", "--target codex?"), ("skills", "./skills")):
            with self.subTest(word=word):
                result = self.install("--target", word, check=False)
                self.assertEqual(result.returncode, 2)
                self.assertIn(hint, result.stderr)
                self.assertEqual(list(self.project.iterdir()), [])
        for path in ("./here", "~/there", "."):
            with self.subTest(path=path):
                self.install("--target", path, "--only", "visual-essay")
        self.assertTrue((self.project / "here/visual-essay").is_dir())
        self.assertTrue((self.home / "there/visual-essay").is_dir())
        self.assertTrue((self.project / "visual-essay").is_dir())

    def test_project_install_uses_each_agent_project_folder(self):
        for target, folder in (
            ("claude", ".claude/skills"),
            ("codex", ".agents/skills"),
            ("antigravity", ".agents/skills"),
            ("cursor", ".cursor/skills"),
        ):
            with self.subTest(target=target):
                project = self.home / f"project for {target}"
                project.mkdir()
                out = self.install("--project", "--target", target, "--only", "dstack", cwd=project).stdout
                self.assertTrue((project / folder / "dstack/SKILL.md").is_file())
                self.assertIn("in this project", out)
        self.assertEqual([p.name for p in self.home.glob(".*")], [])  # nothing for the whole account
        result = self.install("--project", "--target", "./somewhere", check=False)
        self.assertEqual(result.returncode, 2)

    def test_every_given_target_is_installed(self):
        self.install("--target", "claude", "-t", "codex", "--only", "dstack")
        for folder in (".claude", ".codex"):
            self.assertTrue((self.home / folder / "skills/dstack/SKILL.md").is_file())
        self.assertFalse((self.home / ".gemini").exists())

    def test_a_blocked_target_stops_all_of_them(self):
        custom = self.home / ".codex/skills/dstack"
        custom.mkdir(parents=True)
        result = self.install("--target", "claude", "--target", "codex", check=False)
        self.assertEqual(result.returncode, 2)
        self.assertFalse((self.home / ".claude").exists())

    def test_the_only_agent_found_is_chosen(self):
        for marker, folder, label in (
            (".claude", ".claude/skills", "Claude Code"),
            (".codex", ".codex/skills", "Codex"),
            (".cursor", ".cursor/skills", "Cursor"),
            (".gemini", ".gemini/config/skills", "Antigravity"),
        ):
            with self.subTest(marker=marker):
                home = Path(tempfile.mkdtemp(dir=self.home))
                (home / marker).mkdir()
                out = self.install("--only", "dstack", env={"HOME": str(home)}).stdout
                self.assertTrue((home / folder / "dstack/SKILL.md").is_file())
                self.assertIn(f"Chose {label} because of ~/{marker}", out)
                self.assertEqual([p.name for p in home.iterdir()], [marker])

    def test_every_agent_found_is_installed_and_no_other(self):
        for marker in (".claude", ".cursor"):
            (self.home / marker).mkdir()
        out = self.install("--only", "dstack").stdout
        self.assertIn("Chose Claude Code and Cursor because of ~/.claude and ~/.cursor", out)
        for marker in (".claude", ".cursor"):
            self.assertTrue((self.home / marker / "skills/dstack/SKILL.md").is_file())
        self.assertFalse((self.home / ".gemini").exists())
        self.install("--uninstall")
        self.assertIn("No dstack skills found", self.install("--list").stdout)

    def test_with_no_agent_found_it_says_so_and_gives_the_command_for_each_other_agent(self):
        out = self.install("--only", "dstack").stdout
        self.assertIn("Chose Antigravity because no agent's folder was found", out)
        command = shlex.split(re.search(r"For Claude Code: (.*)", out)[1])
        self.assertEqual(command[1:], ["--only", "dstack", "--target", "claude"])
        subprocess.run(command, cwd=self.project, check=True, capture_output=True,
                       env={**os.environ, "HOME": str(self.home)})
        self.assertTrue((self.home / ".claude/skills/dstack/SKILL.md").is_file())

    def test_list_and_uninstall_touch_only_bundled_skills(self):
        self.assertIn("No dstack skills found", self.install("--list").stdout)
        self.assertEqual(list(self.home.iterdir()), [self.project])
        self.install("--target", str(self.home / ".gemini/skills"), "--only", "dstack")
        self.install("--only", "dstack")
        self.install("--target", "claude")
        dest = self.home / ".claude/skills"
        other = dest / "mine"
        other.mkdir()
        (other / "SKILL.md").write_text("---\nname: mine\n---\n")
        listed = self.install("--list").stdout
        self.assertIn(f"{dest}\n  dstack {VERSION}", listed)
        self.assertIn(str(self.home / ".gemini/config/skills"), listed)
        self.assertNotIn("mine", listed)

        self.install("--uninstall", "--target", "claude", "--only", "essay-tactic-composer")
        self.assertFalse((dest / "essay-tactic-composer").exists())
        self.assertTrue((dest / "visual-essay-studio").is_dir())  # --only removes just what it names
        (dest / "dstack/mine.md").write_text("mine")
        self.install("--uninstall", "--target", "claude")
        self.assertEqual([p.name for p in dest.iterdir()], ["mine"])
        self.assertEqual(self.backups(), [("dstack", "mine.md")])

        self.install("--uninstall", "--target", "antigravity")
        self.assertFalse((self.home / ".gemini/skills/dstack").is_symlink())
        self.assertIn("No dstack skills found", self.install("--list").stdout)
        result = self.install("--uninstall", "--only", "typo", check=False)
        self.assertEqual(result.returncode, 2)

    def copy_checkout(self, folder, skills=()):
        folder.mkdir()
        shutil.copy2(ROOT / "install.sh", folder)
        ignore = shutil.ignore_patterns("__pycache__", "node_modules")
        shutil.copytree(ROOT / "scripts", folder / "scripts", ignore=ignore)
        for name in skills:
            shutil.copytree(ROOT / "skills" / name, folder / "skills" / name, ignore=ignore)

    def test_uninstall_never_removes_the_source_checkout(self):
        checkout = self.home / "checkout"  # a copy, so that a failure cannot delete the real skills
        self.copy_checkout(checkout, ["visual-essay"])
        result = self.install("--uninstall", "--target", "./skills", cwd=checkout,
                              script=checkout / "install.sh", check=False)
        self.assertEqual(result.returncode, 2)
        self.assertTrue((checkout / "skills/visual-essay/SKILL.md").is_file())

    def test_runtime_without_npm_says_why_and_npm_is_not_needed_otherwise(self):
        env = {"PATH": str(self.tools())}
        result = self.install("--with-runtime", env=env, check=False)
        self.assertEqual(result.returncode, 2)
        self.assertIn("needs npm", result.stderr)
        self.assertIn("Node", result.stderr)
        self.assertNotIn("Errno", result.stderr)
        self.assertFalse((self.home / ".gemini").exists())
        self.install(env=env)

    def test_sh_install_works_where_sh_is_not_bash(self):
        self.copy_checkout(self.home / "my tools", ["visual-essay"])
        self.install("--only", "visual-essay", cwd=self.home, script="my tools/install.sh", shell="sh")
        self.assertTrue((self.home / ".gemini/config/skills/visual-essay/SKILL.md").is_file())

    def test_runs_from_a_path_with_spaces_and_another_directory(self):
        self.copy_checkout(self.home / "my tools", ["visual-essay"])
        # CDPATH made the script's own "cd" print the folder and break the path to the installer.
        self.install("--only", "visual-essay", cwd=self.home, script="my tools/install.sh",
                     env={"CDPATH": str(self.home)})
        self.assertTrue((self.home / ".gemini/config/skills/visual-essay/SKILL.md").is_file())
