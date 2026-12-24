"""Tests for scripts/skill_audit.py, scripts/skill_manifest.py and the installer's use of manifests.

Each test builds a throwaway skills directory, so a rule can be shown to fire and to stay quiet.
"""

import shutil
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import install_skills  # noqa: E402
import skill_audit  # noqa: E402
import skill_manifest  # noqa: E402

DESCRIPTION = "Does a thing. Use when a thing is needed. Do not use for other things."


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(text).lstrip("\n"), encoding="utf-8")
    return path


def make_skill(skills: Path, name: str, body: str = "", manifest: str = "", requires=()) -> Path:
    root = skills / name
    write(
        root / "SKILL.md",
        f'---\nname: {name}\ndescription: "{DESCRIPTION}"\n---\n\n# {name}\n\n' + textwrap.dedent(body),
    )
    deps = ", ".join(f'"{d}"' for d in requires)
    write(
        root / "skill.toml",
        f'[skill]\nname = "{name}"\nsummary = "Does a thing."\n\n[dependencies]\nrequires = [{deps}]\n\n'
        + textwrap.dedent(manifest),
    )
    return root


def audit(skills: Path, run_examples: bool = False) -> list[skill_audit.Finding]:
    result = skill_audit.SkillAudit(skills, skill_manifest.load_all(skills), run_examples=run_examples)
    result.audit()
    return result.findings


def messages(findings, rule=None, severity=None):
    return [
        f.message for f in findings if (rule is None or f.rule == rule) and (severity is None or f.severity == severity)
    ]


def test_a_well_formed_skill_has_no_findings(tmp_path):
    root = make_skill(tmp_path, "alpha", "See [the guide](references/guide.md#setup) and `references/notes.md`.\n")
    write(root / "references/guide.md", "# Guide\n\n## Setup\n\nText.\n")
    write(root / "references/notes.md", "# Notes\n")
    assert audit(tmp_path) == []


def test_a_step_must_work_in_every_agent(tmp_path):
    make_skill(
        tmp_path,
        "alpha",
        """
        Start a reader with `invoke_subagent`.
        In Antigravity, start a reader with `invoke_subagent`.
        """,
    )
    (found,) = messages(audit(tmp_path), "agents", "error")
    assert found.startswith("only Antigravity has invoke_subagent")


def test_a_tool_that_antigravity_dropped_needs_its_new_name_beside_it(tmp_path):
    root = make_skill(tmp_path, "alpha", "In Antigravity, open the picture with `view_file`.\n")
    write(root / "resources/hooks.json", '{"matcher": "write_to_file|replace_file_content"}\n')
    write(root / "resources/good.json", '{"matcher": "write_file|edit_file|write_to_file"}\n')
    found = [m for m in messages(audit(tmp_path), "agents", "error") if "no agent has" in m]
    assert [m.split(":")[0] for m in found] == ["no agent has view_file now", "no agent has write_to_file now"]


def test_links_must_resolve_and_anchors_must_exist(tmp_path):
    root = make_skill(
        tmp_path,
        "alpha",
        "[missing](references/nope.md), [bad anchor](references/guide.md#nowhere), [local](#absent)\n",
    )
    write(root / "references/guide.md", "# Guide\n")
    found = messages(audit(tmp_path), "links")
    assert any("references/nope.md does not exist" in m for m in found)
    assert any("no heading for anchor #nowhere" in m for m in found)
    assert any("no heading for anchor #absent" in m for m in found)


def test_heading_slugs_follow_github_rules():
    slugs = skill_audit.heading_slugs("# A `matte` / B — C\n\n## Repeat\n\n## Repeat\n\n```\n# not a heading\n```\n")
    assert slugs == {"a-matte--b--c", "repeat", "repeat-1"}


def test_paths_in_code_spans_must_exist_unless_marked_as_project_files(tmp_path):
    make_skill(tmp_path, "alpha", "Write `assets/manifest.json`. Then `<project>/assets/manifest.json` is fine.\n")
    found = messages(audit(tmp_path), "paths")
    assert len(found) == 1
    assert "assets/manifest.json does not exist" in found[0]
    assert "<project>/assets/manifest.json" in found[0]


def test_sibling_paths_need_a_declared_dependency(tmp_path):
    make_skill(tmp_path, "beta", "", "")
    write(tmp_path / "beta/bin/tool", "#!/bin/sh\n")
    make_skill(tmp_path, "alpha", "Run `beta/bin/tool`.\n")
    assert any("which skill.toml does not list" in m for m in messages(audit(tmp_path), "paths"))

    make_skill(tmp_path, "alpha", "Run `beta/bin/tool`.\n", requires=["beta"])
    assert messages(audit(tmp_path), "paths") == []


def test_links_out_of_the_skills_directory_are_errors(tmp_path):
    skills = tmp_path / "skills"
    make_skill(skills, "alpha", "[outside](../../README.md)\n")
    write(tmp_path / "README.md", "# Readme\n")
    assert any("outside the skills directory" in m for m in messages(audit(skills), "links"))


def test_orphans_tool_loaded_and_unlinked_files(tmp_path):
    root = make_skill(
        tmp_path,
        "alpha",
        "",
        """
        [files.tool_loaded]
        "scripts/*.py" = "the CLI"
        "data/gone.json" = "a glob that no longer matches"

        [files.unlinked]
        "extras/legacy.md" = "kept for now"
        """,
    )
    write(root / "scripts/cli.py", "print()\n")
    write(root / "extras/legacy.md", "# Legacy\n")
    write(root / "notes/forgotten.md", "# Forgotten\n")
    findings = audit(tmp_path)
    errors = [(f.file, f.message) for f in findings if f.rule == "orphans" and f.severity == "error"]
    assert (
        "notes/forgotten.md",
        "not reachable from SKILL.md and not declared in [files] tool_loaded or unlinked",
    ) in errors
    assert any("'data/gone.json' matches no file" in m for _, m in errors)
    assert not any(file.startswith("scripts/") for file, _ in errors)
    assert messages(findings, "orphans", "warning") == ["nothing references this file: kept for now"]


def test_package_excludes_are_not_orphans(tmp_path):
    root = make_skill(tmp_path, "alpha", "", '[package]\nexclude = ["tests"]\n')
    write(root / "tests/test_x.py", "def test(): pass\n")
    assert audit(tmp_path) == []


def test_budgets_cap_skill_md_and_reachable_docs(tmp_path):
    root = make_skill(
        tmp_path,
        "alpha",
        "[big](references/big.md)\n" + "x" * 1500 + "\n",
        "[budget]\nskill_md_kb = 1\ndoc_kb = 2\n",
    )
    write(root / "references/big.md", "# Big\n\n" + "y" * 3000 + "\n")
    found = messages(audit(tmp_path), "budget")
    assert any("over its 1 KB budget" in m for m in found)
    assert any("over the 2 KB budget" in m for m in found)


def test_media_files_need_provenance(tmp_path):
    root = make_skill(
        tmp_path,
        "alpha",
        "![a](assets/a.png) ![b](assets/b.png) ![c](assets/c.png)\n",
        """
        [[provenance]]
        files = "assets/a.png"
        source = "original"
        license = "MIT"
        status = "verified"

        [[provenance]]
        files = "assets/b.png"
        source = "unknown"
        status = "unverified"
        note = "ask the author"
        """,
    )
    for name in ("a", "b", "c"):
        (root / "assets").mkdir(exist_ok=True)
        (root / f"assets/{name}.png").write_bytes(b"\x89PNG")
    findings = audit(tmp_path)
    assert [(f.severity, f.file) for f in findings if f.rule == "provenance"] == [
        ("warning", "assets/b.png"),
        ("error", "assets/c.png"),
    ]
    assert "ask the author" in messages(findings, "provenance", "warning")[0]


def test_documented_commands_must_exist_in_the_cli(tmp_path):
    root = make_skill(
        tmp_path,
        "alpha",
        "Run `tool.py build` or `tool.py launch`.\n\n```bash\npython tool.py lint\n```\n",
        """
        [files.tool_loaded]
        "tool.py" = "the CLI"

        [[cli]]
        name = "tool.py"
        sources = ["tool.py"]
        define = 'add_parser\\("([\\w-]+)"'
        mention = 'tool\\.py\\s+([a-z][a-z0-9-]*)'
        """,
    )
    write(root / "tool.py", 'sub.add_parser("build")\nsub.add_parser("lint")\n')
    assert messages(audit(tmp_path), "commands") == ["tool.py has no command 'launch' (defined in alpha)"]


def test_tagged_examples_run_from_a_copy_of_the_skill(tmp_path):
    root = make_skill(
        tmp_path,
        "alpha",
        """
        ```bash skill-audit:run
        test -f data/input.txt
        echo done > output.txt
        ```

        ```bash skill-audit:run
        cat missing.txt
        ```

        ```bash
        exit 1
        ```
        """,
        '[files.tool_loaded]\n"data/*" = "read by the example"\n',
    )
    write(root / "data/input.txt", "hello\n")
    assert messages(audit(tmp_path), "examples") == []

    found = audit(tmp_path, run_examples=True)
    examples = [f for f in found if f.rule == "examples"]
    assert len(examples) == 1
    assert examples[0].line > 1 and "exited 1" in examples[0].message
    assert not (root / "output.txt").exists(), "examples must not write into the skill itself"


def test_frontmatter_needs_name_and_routing_description(tmp_path):
    root = make_skill(tmp_path, "alpha")
    write(root / "SKILL.md", '---\nname: other\ndescription: "Does a thing."\n---\n\n# alpha\n')
    found = messages(audit(tmp_path), "frontmatter")
    assert "frontmatter name must be 'alpha'" in found
    assert "description should say 'Use when'" in found
    assert "description should say 'Do not use for'" in found


@pytest.mark.parametrize(
    ("manifest", "error"),
    [
        ('[skill]\nname = "alpha"\nsummary = "x"\n[extras]\nx = 1\n', "extras"),
        ('[skill]\nname = "alpha"\nsummary = "x"\n[budget]\nsize = 1\n', "size"),
        ('[skill]\nname = "wrong"\nsummary = "x"\n', "wrong"),
        ('[skill]\nname = "alpha"\n', "summary"),
        ('[skill]\nname = "alpha"\nsummary = "x"\n[dependencies]\nrequires = ["ghost"]\n', "ghost"),
        ('[skill]\nname = "alpha"\nsummary = "x"\n[dependencies]\nrequires = ["alpha"]\n', "alpha"),
    ],
)
def test_invalid_manifests_are_rejected(tmp_path, manifest, error):
    root = make_skill(tmp_path, "alpha")
    write(root / "skill.toml", manifest)
    with pytest.raises(skill_manifest.ManifestError, match=error):
        skill_manifest.load_all(tmp_path)


def test_dependency_cycles_are_rejected(tmp_path):
    make_skill(tmp_path, "alpha", requires=["beta"])
    make_skill(tmp_path, "beta", requires=["alpha"])
    with pytest.raises(skill_manifest.ManifestError, match="cycle"):
        skill_manifest.load_all(tmp_path)


@pytest.mark.parametrize(
    ("pattern", "path", "matches"),
    [
        ("tests", "tests/unit/test_a.py", True),
        ("scripts/*.py", "scripts/cli.py", True),
        ("scripts/*.py", "scripts/lib/util.py", False),
        ("scripts/**", "scripts/lib/util.py", True),
        ("**/fixture.json", "a/b/fixture.json", True),
        ("assets/?.png", "assets/a.png", True),
        ("assets/?.png", "assets/ab.png", False),
    ],
)
def test_glob_match(pattern, path, matches):
    assert skill_manifest.glob_match(pattern, path) is matches


def test_installer_follows_manifest_dependencies_and_excludes(tmp_path):
    root = make_skill(tmp_path / "src", "alpha", "", '[package]\nexclude = ["tests", "**/*.log"]\n')
    make_skill(tmp_path / "src", "beta", requires=["alpha"])
    write(root / "tests/test_x.py", "")
    write(root / "scripts/run.py", "")
    write(root / "scripts/debug.log", "")
    write(root / "scripts/.ruff_cache/x", "")
    available = skill_manifest.load_all(tmp_path / "src")
    assert install_skills.select_skills("beta", available) == ["alpha", "beta"]

    shutil.copytree(root, tmp_path / "out", ignore=install_skills.package_ignore(root, available["alpha"]))
    shipped = sorted(p.relative_to(tmp_path / "out").as_posix() for p in (tmp_path / "out").rglob("*") if p.is_file())
    assert shipped == ["SKILL.md", "scripts/run.py", "skill.toml"]


def test_an_audit_that_ran_no_example_does_not_pass(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)  # this report is not the one for the job
    make_skill(tmp_path, "alpha", "```bash\nexit 0\n```\n")
    assert skill_audit.main(["--skills", str(tmp_path)]) == 0
    assert skill_audit.main(["--skills", str(tmp_path), "--run-examples"]) == 1
    assert "no example ran" in capsys.readouterr().err


def test_the_repository_skills_pass_the_audit():
    """Runs the tagged examples too, such as the complete run in dstack's evolution-loop.md."""
    skills = ROOT / "skills"
    errors = [f for f in audit(skills, run_examples=True) if f.severity == "error"]
    assert errors == [], "\n".join(f"{f.skill}/{f.file}:{f.line}: {f.message}" for f in errors)
