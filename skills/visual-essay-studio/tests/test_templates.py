"""An essay starts from one of these pages, so each has to pass the check that the essay has to pass."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1]
DSTACK = SKILL.parent / "dstack/scripts/dstack_cli.py"
TEMPLATES = sorted([*SKILL.glob("assets/exemplars/*.html"), *SKILL.glob("assets/tactics/*.html")])


@pytest.mark.browser
@pytest.mark.parametrize("page", TEMPLATES, ids=[page.stem for page in TEMPLATES])
def test_a_template_passes_the_audit_and_opens_from_disk(page, in_other_fonts):
    run = subprocess.run(
        [sys.executable, str(DSTACK), "dom-audit", str(page), "--responsive", "--a11y", "--craft"],
        capture_output=True,
        text=True,
    )
    report = json.loads(run.stdout or run.stderr)
    assert report["ok"] and "warnings" not in report, json.dumps(report, indent=1)
    assert in_other_fonts(page) == []
