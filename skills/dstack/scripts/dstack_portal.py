"""Compile an editable article and its Three.js figures into a single HTML file."""

from __future__ import annotations

import json
from html.parser import HTMLParser
from pathlib import Path

from dstack_bundle import bundle_js

RUNTIME = Path(__file__).resolve().parents[1] / "runtime" / "portals.js"


class _Article(HTMLParser):
    """Locate the insertion point without rewriting the designer's HTML."""

    def __init__(self, html: str):
        super().__init__()
        self.ids: list[str] = []
        self.end = None
        self.feed(html)
        self.close()
        if self.end is None or not self.ids:
            raise ValueError("index.html needs a data-portal host and an explicit </body>.")
        line, column = self.end
        self.offset = sum(len(part) + 1 for part in html.split("\n", line - 1)[:-1]) + column

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key == "data-portal":
                if not value or not value.strip() or value in self.ids:
                    raise ValueError(f"Expected a unique, nonempty data-portal name, got {value!r}.")
                self.ids.append(value)
            if key == "data-portal-live":
                raise ValueError("data-portal-live is reserved for the runtime.")

    def handle_endtag(self, tag):
        if tag == "body":
            if self.end is not None:
                raise ValueError("index.html has more than one closing </body>.")
            self.end = self.getpos()


def portal_bundle(project_dir: str, out: str) -> dict:
    project = Path(project_dir).resolve()
    article, figures = project / "index.html", project / "figures.js"
    output = Path(out).resolve()
    if (
        output.suffix.lower() != ".html"
        or output.exists()
        and any(source.is_file() and output.samefile(source) for source in (article, figures))
    ):
        raise ValueError("--out must name a separate .html file. Keep the editable sources.")
    html = article.read_text(encoding="utf-8")
    parsed = _Article(html)
    if not figures.is_file():
        raise FileNotFoundError(f"Missing figure entry point: {figures}")
    program = bundle_js(
        f"import {{ mountPortals }} from {json.dumps(str(RUNTIME))};\n"
        f"import create from {json.dumps(str(figures))};\n"
        "window.dstackPortals = mountPortals(create);"
    )
    block = f"<style>[data-portal-live] > * {{ visibility: hidden; }}</style>\n<script>\n{program}\n</script>\n"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(html[: parsed.offset] + block + html[parsed.offset :], encoding="utf-8")
    return {
        "ok": True,
        "command": "portal-bundle",
        "portals": parsed.ids,
        "out": str(output),
        "bytes": output.stat().st_size,
    }
