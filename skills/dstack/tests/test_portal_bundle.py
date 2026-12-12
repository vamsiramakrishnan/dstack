"""Input and source integrity checks for the portal-bundle command."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from dstack_cli import main


def bundle(project, out):
    return main(["portal-bundle", str(project), "--out", str(out)])


@pytest.mark.parametrize(
    "article",
    [
        '<div data-portal="a"></div>',
        "<body></body>",
        "<div data-portal></div></body>",
        '<div data-portal="a"></div><div data-portal="a"></div></body>',
        '<div data-portal="a" data-portal-live></div></body>',
    ],
)
def test_invalid_hosts_never_replace_previous_bundle(tmp_path, capsys, article):
    (tmp_path / "index.html").write_text(article)
    result = tmp_path / "proof.html"
    result.write_text("last successful build")
    assert bundle(tmp_path, result) == 2
    assert json.loads(capsys.readouterr().err)["error"]
    assert result.read_text() == "last successful build"


def test_source_protection_and_script_insertion(tmp_path, capsys):
    source = tmp_path / "index.html"
    html = """<body><!-- </body> -->
<script>const marker = "</body>"</script>
<div data-portal="gear"></div></BODY>"""
    source.write_text(html)
    alias = tmp_path / "alias.html"
    alias.hardlink_to(source)
    for dest in (source, alias):
        assert bundle(tmp_path, dest) == 2
        assert "separate" in json.loads(capsys.readouterr().err)["error"]
        assert source.read_text() == html

    out = tmp_path / "dist" / "proof.html"
    assert bundle(tmp_path, out) == 2
    assert "figures.js" in json.loads(capsys.readouterr().err)["error"]
    (tmp_path / "figures.js").write_text("export default () => ({})")
    assert bundle(tmp_path, out) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["portals"] == ["gear"] and report["bytes"] == out.stat().st_size
    assert out.read_text().startswith(html.removesuffix("</BODY>"))
    assert out.read_text().endswith("</script>\n</BODY>")
    assert source.read_text() == html
