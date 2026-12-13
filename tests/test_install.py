import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.install_skills import replace_entries

ROOT = Path(__file__).resolve().parents[1]


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.project = self.home / "project space"
        self.project.mkdir()

    def install(self, *args, check=True, env=None):
        return subprocess.run(
            ["bash", str(ROOT / "install.sh"), *args], cwd=self.project, text=True,
            capture_output=True, check=check, env={**os.environ, "HOME": str(self.home), **(env or {})},
        )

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
            ["python3", str(dest / "dstack/scripts/dstack_cli.py"), "steer", "harden", "--mode", "operate"],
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
