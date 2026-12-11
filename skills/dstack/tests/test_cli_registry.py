"""The command registry: every subcommand is declared once, parses, and dispatches to a handler."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import dstack_cli  # noqa: E402

from dstack_commands.cli import build_parser, iter_commands  # noqa: E402


class CommandRegistryTests(unittest.TestCase):
    def test_names_are_unique_and_all_registered(self) -> None:
        names = [name for command in iter_commands() for name in command.names]
        self.assertEqual(len(names), len(set(names)))
        subparsers = next(a for a in build_parser()._actions if a.dest == "command")
        self.assertEqual(sorted(subparsers.choices), sorted(names))

    def test_each_command_parses_to_its_handler(self) -> None:
        subparsers = next(a for a in build_parser()._actions if a.dest == "command")
        for command in iter_commands():
            for name in command.names:
                self.assertIs(subparsers.choices[name].get_default("handler"), command.run, name)

    def test_facade_keeps_legacy_entry_points(self) -> None:
        for name in ("main", "build_parser", "pixel_audit", "grade_ab", "lint_critique", "contrast_check",
                     "ledger_add", "blind_pack", "comp_sheet", "collide_aesthetics", "AUDIT_PRESETS", "_rgb_to_lab"):
            self.assertTrue(hasattr(dstack_cli, name), name)

    def test_gate_failure_and_usage_error_exit_codes(self) -> None:
        self.assertEqual(dstack_cli.main(["contrast", "#000000", "#FFFFFF"]), 0)
        self.assertEqual(dstack_cli.main(["contrast", "#777777", "#888888"]), 1)
        self.assertEqual(dstack_cli.main(["contrast", "not-a-hex", "#FFFFFF"]), 2)


if __name__ == "__main__":
    unittest.main()
