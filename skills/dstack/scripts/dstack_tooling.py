#!/usr/bin/env python3
"""Open a page in Chromium at several widths and measure its layout, contrast and accessibility."""

from __future__ import annotations

import hashlib
import http.server
import json
import os
import posixpath
import re
import tempfile
import threading
from collections import Counter
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from itertools import product, takewhile
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote, urlsplit
from urllib.request import url2pathname

_SKILL_ROOT = Path(__file__).resolve().parent.parent
_RUNTIME_DIR = _SKILL_ROOT / "runtime"


# A folder with one of these names is a whole site. What a build forgot often lies at the same place outside it.
_BUILT = {"dist", "build", "out", "public", "_site"}
_PERHAPS_PUBLISHED = {"docs", "site"}  # GitHub Pages and MkDocs publish these alone, but others do not
_LINK = re.compile(r"""["'`(=]([^\s"'`()<>?#:]{1,300}\.\w+)""")  # /logo.svg, ../style.css or js/app.js
_BASE = re.compile(r"""<base\s[^<>]*?href=["']?(/(?!/)(?:[^"'\s>]*/)?)""", re.IGNORECASE)  # /name/ of /name/page
_ABOVE = "/~above~"  # stands for one folder above the project


class Site:
    """Which files a page may load, and at which address it finds them.

    The page can use its project: the git repository, or the folder that the command was started in. If it has links
    such as /logo.svg, it is served from the top of its site, the folder that has most of these files. Any other page
    keeps its place on the disk, so that a link which leaves the project is noticed. A browser would else turn it into
    a link to another file inside.
    """

    def __init__(self, page: Path) -> None:
        self.page = page
        # The page can read what is served, so the home folder and those above it are left out.
        home, start = Path.home().resolve(), Path.cwd().resolve()
        above = [folder for folder in page.parents if not home.is_relative_to(folder)]
        repository = next((i for i, folder in enumerate(above) if (folder / ".git").exists()), 0)
        project = above[: max(repository, above.index(start) if start in above else 0) + 1] or [page.parent]
        built = next((i for i, folder in enumerate(project) if folder.name in _BUILT), None)
        self.folders = project if built is None else project[: built + 1]
        self.not_here = (
            "Not in the project. If the site starts higher up, start the command in its top folder, "
            "which cannot be your home folder."
            if built is None
            else f"Not in {project[built].name}, so it is missing when that folder is published."
        )

        tops = self._possible_tops(page.read_text(encoding="utf-8", errors="replace"))
        self.has_top = bool(tops)

        def rank(top: tuple[str, Path]) -> tuple[int, int, int]:
            base, folder = top
            return tops[top], -base.count("/"), -self.folders.index(folder)

        # The address and the folder in which the site starts.
        self.base, self.top = max(tops, key=rank, default=("/", self.folders[-1]))
        self.perhaps = next((folder for folder in self.folders if folder.name in _PERHAPS_PUBLISHED), None)
        self.outside: set[Path] = set()  # what the page got from outside the folder that is perhaps published

    def _possible_tops(self, html: str) -> Counter[tuple[str, Path]]:
        """How many links of the page lead to a file, for each address and folder in which its site could start."""
        base = _BASE.search(html)
        start = unquote(base[1]) if base else ""
        links = (posixpath.join(start, unquote(link)) for link in _LINK.findall(html))
        paths = dict.fromkeys(posixpath.normpath(link) for link in links)
        tops: Counter[tuple[str, Path]] = Counter()
        for path in paths:
            if path.startswith("/") and not path.startswith("//"):
                names = path[1:].split("/")
                # GitHub publishes a project at /name/, and no folder on the disk needs to have that name.
                for n, folder in product(range(len(names)), self.folders):
                    if os.path.isfile(os.path.join(folder, *names[n:])):
                        tops["/".join(["", *names[:n], ""]), folder] += 1
        for path in paths:
            if path.startswith("../") and os.path.isfile(file := os.path.normpath(self.page.parent / path)):
                tops.update([top for top in tops if Path(file).is_relative_to(top[1])])
        return tops

    def notes(self) -> list[str]:
        """What works only if the site is published in a certain way."""
        notes = []
        *_, name, _ = self.base.split("/")
        if name and name not in {folder.name for folder in self.page.parents}:
            address = quote(self.base)
            notes.append(f"Works only where the site is published at {address}, because its links start with that.")
        if self.perhaps and self.outside:
            files = [file.as_posix() for file in sorted(self.outside)]
            more = f" and {len(files) - 3} more" if len(files) > 3 else ""
            notes.append(
                f"Not in {self.perhaps.name}, so missing where only that folder is published, as on GitHub Pages: "
                f"{', '.join(files[:3])}{more}."
            )
        return notes

    @property
    def path(self) -> str:
        """Where the page is on the server. A visitor sees an index page as a folder, and so does a router."""
        path = quote(self.page.relative_to(self.top).as_posix())
        if self.has_top:
            return quote(self.base) + re.sub(r"(^|/)index\.html$", r"\1", path)
        return _ABOVE * (len(self.top.parts) - 1) + f"/{path}"

    def split(self, path: str) -> tuple[Path | None, str]:
        """The folder that a path on the server starts in, and the rest. None if the path does not tell the folder."""
        if self.has_top:
            return (self.top, path[len(self.base) - 1 :]) if path.startswith(self.base) else (None, path)
        rest = re.sub(rf"^({_ABOVE}(?=/))*", "", path)
        depth = (len(path) - len(rest)) // len(_ABOVE)
        return Path(*self.top.parts[: depth + 1]) if depth else None, rest

    def find(self, path: str) -> tuple[Path, str]:
        """The file for a path on the server, and the reason if the page does not get it."""
        folder, rest = self.split(path)
        if self.has_top and not folder:
            return self.page, f"Not below {quote(self.base)}, where the other files of this site are."
        name = rest[1:] + ("index.html" if path.endswith("/") else "")
        files = [(place / name).resolve() for place in ([folder] if folder else self.folders)]
        file = next((file for file in files if os.path.exists(file)), files[0])
        if folder is None and not os.path.exists(file):
            return file, self.not_here
        reason = self.refusal(file)
        if self.perhaps and not reason and os.path.isfile(file) and not file.is_relative_to(self.perhaps):
            self.outside.add(file)
        return file, reason

    def refusal(self, file: Path) -> str:
        """Why the page may not load this file, or an empty text. A symbolic link counts as the file it leads to."""
        near = next((folder for folder in self.folders if file.is_relative_to(folder)), None)
        if near is None:
            return self.not_here
        # In node_modules, pnpm and Bun keep the packages in hidden folders.
        names = takewhile(lambda name: name != "node_modules", file.relative_to(near).parts)
        hidden = file != self.page and any(name.startswith(".") for name in names)
        return "A name that starts with a dot is private, so the page does not get it." if hidden else ""


@contextmanager
def serve_page(site: Site) -> Iterator[tuple[str, Callable[[str], str]]]:
    """Serve a page with the files of its site. Gives its address, and a function that names the files in a message."""

    class Handler(http.server.SimpleHTTPRequestHandler):
        index_pages = ()  # Site.find() names the index page, so that it is judged like any other file
        reason = ""

        def translate_path(self, path: str) -> str:
            file, self.reason = site.find(unquote(urlsplit(path).path))
            return "" if self.reason else str(file)

        def send_error(self, code: int, message: str | None = None, explain: str | None = None) -> None:
            super().send_error(code, self.reason or message if code == 404 else message, explain)

        def list_directory(self, path: Any) -> None:
            self.send_error(404)

        def log_message(self, format: str, *args: Any) -> None:
            return

    class Server(http.server.ThreadingHTTPServer):
        def handle_error(self, request: Any, client_address: Any) -> None:
            return  # such as a download that the page stopped

    server = Server(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    address = f"http://127.0.0.1:{server.server_address[1]}"

    def with_files_named(message: str) -> str:
        text, *paths = message.split(address)
        for path in paths:
            folder, rest = site.split(path)
            text += (folder.as_posix().rstrip("/") if folder else "") + rest
        return text

    try:
        yield address + site.path, with_files_named
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


RESPONSIVE_VIEWPORTS: tuple[tuple[int, int], ...] = (
    (1440, 900),
    (768, 1024),
    (390, 844),
)

# One sentence per rule. The page script (runtime/dom_audit.js) reports what it measured against each.
_PROBLEMS = {
    "page-error": "The page threw an error or did not finish rendering.",
    "console-error": "The page logged an error.",
    "blank-page": "Nothing visible rendered.",
    "cut-text": 'Text is cut off and cannot be scrolled to. Mark a deliberate bleed data-decorative="true".',
    "overflow-x": "The page scrolls sideways.",
    "overflow-y": "The page is taller than the viewport. Use --responsive if it should scroll.",
    "text-overlap": "Two pieces of text sit on top of each other.",
    "collapsed-text": "A column is so narrow that it holds about one word per line.",
    "a11y-img-alt": "An image has no alt attribute.",
    "a11y-control-label": "A control has no name for a screen reader.",
    "a11y-tap-target": "A control is too small to tap.",
    "a11y-body-font-floor": "Text is too small to read.",
    "craft-computed-contrast": "Text is too faint against its background.",
    "craft-measure": "A line of prose is too long. A max-width in ch, such as 70ch, holds in every font.",
    "craft-leading": "Line height is too tight or too loose.",
    "craft-tabular-nums": "Numbers in a column need font-variant-numeric: tabular-nums.",
    "craft-motion-duration": "A transition is slow enough to feel laggy.",
    "craft-motion-ease-in": "A transition starts slowly.",
    "craft-layout-animation": "A transition animates layout.",
    "craft-scale-zero": "Something grows from nothing.",
    "craft-focus-stripped": "Keyboard users cannot see what has the focus.",
    "craft-border-soup": "Borders are nested inside borders. Separate with space instead.",
    "craft-clickable-nonsemantic": "Something clickable cannot be reached with a keyboard.",
}

_AUDIT_JS = _RUNTIME_DIR / "dom_audit.js"
_OUTPUT_LIMIT = 5_000  # bytes; past this each rule shows fewer samples

_READY_TIMEOUT_MS = 15_000
_PICTURE_TIMEOUT_MS = 120_000  # a busy machine without a graphics card needs half a minute for a heavy 3D scene

# Scroll down once, so that lazy images load and reveal-on-scroll content appears, then return to the top.
_WALK_PAGE_JS = """async () => {
    const frame = () => new Promise(done => requestAnimationFrame(() => setTimeout(done)));
    const [x, y] = [scrollX, scrollY];
    const end = document.documentElement.scrollHeight - innerHeight;
    if (end <= 0) return;
    const step = Math.max(innerHeight, end / 40);
    for (let top = step; top < end + step; top += step) {
        scrollTo({top, behavior: 'instant'});
        await frame();
    }
    scrollTo({left: x, top: y, behavior: 'instant'});
    await frame();
}"""

# Jump to the end of every entry animation and transition. Endless ones keep running. A scroll-driven one is
# removed, because at the top of the page it would leave content below half revealed.
_FINISH_ANIMATIONS_JS = """() => document.getAnimations().filter(a => {
    if (a.timeline !== document.timeline) { a.cancel(); return true; }
    if (a.playState !== 'running' || !Number.isFinite(a.effect?.getComputedTiming().endTime)) return false;
    a.finish();
    return true;
}).length"""


def launch_chromium(driver: Any, **options: Any) -> Any:
    """Start the browser that readers have, without a window, and draw 3D without a graphics card.

    Left to choose, Playwright starts a stripped build. That one rounds the letters of a web font to whole pixels,
    so a page measures differently, and a picture of a moving 3D page waits for every frame still in its queue.
    """
    return driver.chromium.launch(
        channel="chromium",
        args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"],
        **options,
    )


def _next_frames(page) -> None:
    page.evaluate("() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => done())))")


def _wait_for_render(page) -> None:
    """Wait for an opted-in renderer, then for fonts, layout and entry animations to settle."""
    uses_signal = page.evaluate("""() => '__DSTACK_READY__' in window ||
        Array.from(document.scripts).some(s => !s.src && s.textContent.includes('__DSTACK_READY__'))""")
    if uses_signal:
        page.wait_for_function("window.__DSTACK_READY__ === true", timeout=_READY_TIMEOUT_MS)
    # A font is requested only once layout needs it, so lay out before asking whether fonts have loaded.
    _next_frames(page)
    page.evaluate(_WALK_PAGE_JS)
    page.wait_for_function("document.fonts.status === 'loaded'", timeout=_READY_TIMEOUT_MS)
    for _ in range(5):  # the end of one animation can start the next
        if not page.evaluate(_FINISH_ANIMATIONS_JS):
            break
        _next_frames(page)


def _screenshot_paths(html: Path, out_png: str | Path | None, widths: list[int]) -> list[Path]:
    """--out-png names the first width and suffixes the rest. Without it, one temp folder per page."""
    if out_png:
        first = Path(out_png)
        paths = [first] + [first.with_name(f"{first.stem}_{width}{first.suffix}") for width in widths[1:]]
    else:
        key = hashlib.sha256(str(html).encode()).hexdigest()[:8]
        folder = Path(tempfile.gettempdir()) / "dstack-dom-audit" / f"{html.stem}-{key}"
        paths = [folder / f"{width}.png" for width in widths]
    paths[0].parent.mkdir(parents=True, exist_ok=True)
    return paths


def _violations(runs: list[tuple[int, dict[str, Any]]], prefix: str, samples: int) -> list[dict[str, Any]]:
    """Group one family of rules across widths, so each rule and each element is named once."""
    out = []
    for rule, problem in _PROBLEMS.items():
        if (rule.split("-")[0] if rule.startswith(("a11y-", "craft-")) else "layout") != prefix:
            continue
        hits = [(width, found[rule]) for width, found in runs if rule in found]
        if not hits:
            continue
        shown: dict[str, dict[str, Any]] = {}
        for width, hit in hits:
            for sample in hit["samples"]:
                extra = {} if width == hits[0][0] else {"width": width}
                shown.setdefault(sample.get("selector", sample["found"]), sample | extra)
        out.append(
            {
                "rule": rule,
                "problem": problem,
                "widths": [width for width, _ in hits],
                "count": max(hit["count"] for _, hit in hits),
                "samples": list(shown.values())[:samples],
            }
        )
    return out


def _report(
    runs: list[tuple[int, dict[str, Any]]], families: list[str], telemetry: dict[str, Any] | None, rest: dict[str, Any]
) -> dict[str, Any]:
    """``ok`` first, then the families that failed, then the ones that passed, then what was looked at."""
    for samples in (3, 2, 1):
        groups = {}
        for family in families:
            violations = _violations(runs, family, samples)
            groups[family] = {"ok": not violations, "violations": violations}
        if "craft" in groups:
            groups["craft"] |= {"violation_count": len(groups["craft"]["violations"]), "telemetry": telemetry}
        out = {
            "ok": all(group["ok"] for group in groups.values()),
            **dict(sorted(groups.items(), key=lambda item: item[1]["ok"])),
            **rest,
        }
        if len(json.dumps(out, indent=2)) <= _OUTPUT_LIMIT:
            break
    return out


def listen_for_errors(page: Any) -> dict[str, list[str]]:
    """The errors that the page reports from now on. A missing icon that only the browser asked for is not one."""
    errors: dict[str, list[str]] = {"page-error": [], "console-error": []}
    missing = "Failed to load resource: "

    def log(message: Any) -> None:
        text, url = message.text, message.location["url"]
        if message.type == "error" and not url.endswith("/favicon.ico"):
            if text.startswith(missing):  # the browser leaves out which one
                text = f"{text.removeprefix(missing).removeprefix('the server responded with a status of ')} {unquote(url)}"
            errors["console-error"].append(text)

    page.on("pageerror", lambda error: errors["page-error"].append(str(error)))
    page.on("console", log)
    return errors


def _errors_from_disk(browser: Any, site: Site) -> list[str]:
    """What breaks when someone double-clicks the file. The checks run on a server, which hides that."""

    def guard(route: Any) -> None:
        file = Path(url2pathname(urlsplit(route.request.url).path)).resolve()
        route.abort("accessdenied") if os.path.exists(file) and site.refusal(file) else route.continue_()

    context = browser.new_context()
    context.route("file://**", guard)  # a page from disk can run a .env file as a script, also in a new window
    page = context.new_page()
    errors = listen_for_errors(page)
    page.goto(site.page.as_uri(), wait_until="load", timeout=45000)
    page.wait_for_timeout(300)
    context.close()
    return [message for messages in errors.values() for message in messages]


def run_dom_audit(
    html_path: str | Path,
    *,
    out_png: str | Path | None = None,
    viewport: tuple[int, int] = (1200, 1600),
    responsive: bool = False,
    check_a11y: bool = False,
    check_craft: bool = False,
) -> dict[str, Any]:
    """Render a page and report what breaks.

    Without ``responsive`` the page is a fixed canvas that has to fit ``viewport``. With it, the page is
    checked at three widths and may scroll down.
    """
    from playwright.sync_api import TimeoutError as PlaywrightTimeout
    from playwright.sync_api import sync_playwright

    hp = Path(html_path).resolve()
    if not hp.is_file():
        raise FileNotFoundError(f"HTML file not found: {hp}")

    viewports = list(RESPONSIVE_VIEWPORTS) if responsive else [(int(viewport[0]), int(viewport[1]))]
    shots = _screenshot_paths(hp, out_png, [width for width, _ in viewports])
    script = _AUDIT_JS.read_text(encoding="utf-8")

    runs: list[tuple[int, dict[str, Any]]] = []
    checked: dict[str, Any] = {"text": 0, "contrast": 0}
    skipped: list[dict[str, str]] = []
    telemetry = None
    site = Site(hp)
    with serve_page(site) as (address, with_files_named), sync_playwright() as p:
        browser = launch_chromium(p)
        for (width, height), shot in zip(viewports, shots, strict=True):
            # A tablet or a phone is touched, and a page may answer that with larger controls.
            page = browser.new_page(
                viewport={"width": width, "height": height}, device_scale_factor=1, has_touch=width < 1024
            )
            errors = listen_for_errors(page)
            page.goto(address, wait_until="load", timeout=45000)
            try:
                _wait_for_render(page)
            except PlaywrightTimeout:
                errors["page-error"].append("Render timed out waiting for window.__DSTACK_READY__ or fonts.")
            options = {
                "width": width,
                "height": height,
                "fitHeight": not responsive,
                "a11y": check_a11y,
                "craft": check_craft,
            }
            stats = page.evaluate(script, options)
            seen = {rule: list(messages) for rule, messages in errors.items()}
            # Last, because taking a picture of a whole page can shrink its window to 1x1 for a moment.
            page.screenshot(path=str(shot), full_page=responsive, animations="disabled", timeout=_PICTURE_TIMEOUT_MS)
            page.close()

            for rule, messages in seen.items():
                if messages:
                    unique = list(dict.fromkeys(with_files_named(message)[:240] for message in messages))
                    stats["found"][rule] = {"count": len(unique), "samples": [{"found": m} for m in unique[:3]]}
            runs.append((width, stats["found"]))
            checked = {key: max(checked[key], stats["checked"][key]) for key in checked}
            skipped = skipped or stats["contrastSkipped"]
            telemetry = telemetry or stats["telemetry"]
        # A page that already fails has nothing to add.
        failed = any(rule.endswith("-error") for _, found in runs for rule in found)
        from_disk = [] if failed else _errors_from_disk(browser, site)
        browser.close()

    families = ["layout"] + ["a11y"] * check_a11y + ["craft"] * check_craft
    if not check_craft:
        del checked["contrast"]
    if skipped:
        checked["contrast_skipped"] = skipped
    rest = {
        "viewports": [f"{width}x{height}" for width, height in viewports],
        "checked": checked,
        "screenshots": [str(shot) for shot in shots],
        "command": "dom-audit",
    }
    warnings = site.notes()
    if from_disk:
        warnings.append(
            "Works from a server, but fails when someone opens the file with a double click. Put what it loads inside "
            f"the file, or tell people how to serve the folder. The first error: {from_disk[0][:200]}"
        )
    if warnings:
        rest["warnings"] = warnings
    return _report(runs, families, telemetry, rest)
