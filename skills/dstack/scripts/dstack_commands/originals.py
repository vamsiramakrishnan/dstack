"""The works that a way of designing comes from, found in museums that give their pictures away.

A style that is described in adjectives comes out as everybody's average of it. So whoever decides a look names the people
who invented it and the very works, and everybody after that sees these works: who draws, who builds and who judges."""

from __future__ import annotations

import gzip
import io
import json
import re
import threading
import time
import unicodedata
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from pathlib import Path
from typing import Any

from PIL import Image

FOLDER = "originals"
CREDITS = "originals.json"
REGISTER = Path(__file__).resolve().parents[2] / "runtime" / "smithsonian-makers.tsv.gz"
MOST = 4
LARGEST = 1400  # pixels: enough to see the ink, and quick to send
_LOCK = threading.Lock()

ASK = """The school. Which way of designing does it speak, and who were the first and the best who worked like that? Not what was made of it later, and not a name for a mood. It is the school of whatever fills the most room: photographers if it lives from photographs, people who drew or painted if it is drawn, printers and type designers only if letters carry it. New Typography, the Bauhaus and the Swiss style are what everybody answers, so they are only right if you can say which other school you turned down for them, and why. Name the school, and three or four works by the people who invented or mastered it: who, which work exactly, which year, and what this very work decided that everybody after it copied more weakly: what is how large, how the ground is cut, how few inks, how the letters stand, what is left out. That is what the piece takes from it, never its subject and never its picture. Two of the works at least are more than a hundred years old or by somebody who died more than seventy years ago, because museums can only show those. Do not take the names that everybody takes if somebody else did it better. Name only works of which you are certain."""
AS_JSON = '"school": {"name": "...", "originals": [{"who": "first and last name", "work": "its title", "year": "...", "decided": "what exactly this piece takes from it"}]}'
SEEN = """
The pictures called "original" are the works that this way of designing comes from. They are the bar, and not a decoration: {works}. Look at how they do it: what is how large, how the ground is cut, how few means they need, how the letters and the edges stand, what the hand and the ink leave behind, and how sure all of it is. A weaker memory of them is not enough. Take how they decide, never what they show: no copy, no quotation, no frame, no yellowed paper, no label with their names.
"""


def _plain(text: Any) -> str:
    return unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode().lower()


def _words(text: Any) -> set[str]:
    return {word for word in re.findall(r"[a-z0-9]+", _plain(text)) if len(word) > 2} - {
        "the",
        "and",
        "for",
        "from",
        "with",
    }


def _get(url: str) -> bytes:
    """A museum gets the name of an artist and nothing about the user or the piece."""
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; dstack)"})
    with urllib.request.urlopen(request, timeout=20) as answer:
        return answer.read()


def _json(url: str, **query: Any) -> Any:
    return json.loads(_get(f"{url}?{urllib.parse.urlencode(query)}"))


def _cleveland(who: str, work: str) -> Iterator[dict[str, str]]:
    found = _json(
        "https://openaccess-api.clevelandart.org/api/artworks/", artists=who.split()[-1], cc0="", has_image=1, limit=60
    )
    for one in found.get("data", []):
        makers = "; ".join(str(maker.get("description")) for maker in one.get("creators") or [])
        images = one.get("images") or {}
        picture = (images.get("print") or images.get("web") or {}).get("url")
        yield {"by": makers, "title": one.get("title"), "year": one.get("creation_date"), "picture": picture,
               "page": one.get("url"), "museum": "Cleveland Museum of Art, CC0"}  # fmt: skip


def _chicago(who: str, work: str) -> Iterator[dict[str, str]]:
    fields = "id,title,artist_display,date_display,is_public_domain,image_id"
    found = _json("https://api.artic.edu/api/v1/artworks/search", q=f"{who} {work}", fields=fields, limit=40,
                  **{"query[term][is_public_domain]": "true"})  # fmt: skip
    for one in found.get("data", []):
        if one.get("is_public_domain") and one.get("image_id"):
            yield {"by": one.get("artist_display"), "title": one.get("title"), "year": one.get("date_display"),
                   "picture": f"https://www.artic.edu/iiif/2/{one['image_id']}/full/843,/0/default.jpg",
                   "page": f"https://www.artic.edu/artworks/{one['id']}", "museum": "Art Institute of Chicago, public domain"}  # fmt: skip


def _new_york(who: str, work: str) -> Iterator[dict[str, str]]:
    base = "https://collectionapi.metmuseum.org/public/collection"
    ids: list[int] = []
    for query in (f"{who} {work}", who):
        found = _json(f"{base}/v1.1/search", hasImages="true", isPublicDomain="true", q=query, limit=8)
        ids += [one for one in found.get("objectIDs") or [] if one not in ids]
    for one in ids[:10]:
        thing = json.loads(_get(f"{base}/v1/objects/{one}"))
        if thing.get("isPublicDomain") and thing.get("primaryImage"):
            yield {"by": thing.get("artistDisplayName"), "title": thing.get("title"), "year": thing.get("objectDate"),
                   "picture": thing.get("primaryImageSmall") or thing["primaryImage"], "page": thing.get("objectURL"),
                   "museum": "The Metropolitan Museum of Art, CC0"}  # fmt: skip


def _smithsonian(who: str, work: str) -> Iterator[dict[str, str]]:
    """From the register that dstack carries, because the search of the Smithsonian needs a key."""
    last = _plain(who).split()[-1]
    for row in _register():
        by, title, year, picture, page = row.split("\t")
        if last in _plain(by):
            yield {"by": by, "title": title, "year": year, "page": page, "museum": "Smithsonian Open Access, CC0",
                   "picture": f"https://ids.si.edu/ids/deliveryService?id={picture}&max={LARGEST}"}  # fmt: skip


@cache
def _register() -> list[str]:
    if not REGISTER.is_file():
        return []
    return gzip.decompress(REGISTER.read_bytes()).decode("utf-8").splitlines()


def _commons(who: str, work: str) -> Iterator[dict[str, str]]:
    """The posters and the type that art museums do not have. It refuses whoever asks fast, so one question at a time."""
    wanted = {"action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": 12,
              "prop": "imageinfo", "iiprop": "url|extmetadata", "iiurlwidth": 1280}  # fmt: skip
    for query in dict.fromkeys((f"{who} {work}".strip(), who)):
        found: dict[str, Any] = {}
        for wait in (0, 3, 6):
            with _LOCK:
                time.sleep(wait or 1)
                try:
                    found = _json(
                        "https://commons.wikimedia.org/w/api.php", gsrsearch=f"{query} filetype:bitmap", **wanted
                    )
                    break
                except OSError:
                    continue
        for one in (found.get("query") or {}).get("pages", {}).values():
            info = (one.get("imageinfo") or [{}])[0]
            told = {
                key: re.sub(r"<[^>]*>", " ", str(value.get("value")))
                for key, value in (info.get("extmetadata") or {}).items()
            }
            if told.get("LicenseShortName", "").lower() in ("public domain", "cc0", "pdm", "no restrictions"):
                yield {"by": told.get("Artist"), "title": one["title"].removeprefix("File:").rpartition(".")[0], "page": info.get("descriptionurl"),
                       "year": told.get("DateTimeOriginal"), "picture": info.get("thumburl"), "museum": "Wikimedia Commons, public domain"}  # fmt: skip


MUSEUMS: tuple[Callable[[str, str], Iterator[dict[str, str]]], ...] = (
    _cleveland,
    _chicago,
    _new_york,
    _smithsonian,
    _commons,
)


AGAIN = """You named the masters of {school} for a piece, and nobody shows free pictures of works by {lost}. Somebody who cannot see the work only builds the average of it.

Go back to the source. From whom did they learn it, or who did the same thing before them or beside them, with the same decision, and whose works are free: dead for more than seventy years, or the work more than a hundred years old, and well known enough to hang in the museums of Cleveland, Chicago, New York or Washington, or as a poster or a book in Wikimedia Commons? Name four works by four people, the closest first. The school is still the same or its older source. {piece}

Answer with this JSON and nothing else: {{{as_json}}}"""


def look_up(who: str, work: str) -> list[dict[str, Any]]:
    """What museums really have by this person, the work that was meant first. The name has to be the maker's, not a guess."""
    whole = " ".join(re.findall(r"[a-z]+", _plain(who)))
    names = [part for part in whole.split() if len(part) > 2]
    if not names:
        return []
    if len(names) < 2 or " du " in f" {whole}" or " de " in f" {whole}":
        names = [whole]  # “W. E. B. Du Bois” is not everybody who has a “bois” in the name

    def ask(museum: Callable[[str, str], Iterator[dict[str, str]]]) -> list[dict[str, Any]]:
        try:
            return list(museum(who, work))
        except (OSError, ValueError, AttributeError, KeyError):  # one that does not answer must not stop the others
            return []

    with ThreadPoolExecutor(len(MUSEUMS)) as pool:
        found = [one for some in pool.map(ask, MUSEUMS) for one in some]
    meant = _words(work)
    by_them = []
    for one in found:
        maker = " ".join(re.findall(r"[a-z]+", _plain(one.get("by"))))
        if not one.get("picture") or not all(re.search(rf"\b{name}\b", maker) for name in names):
            continue
        if re.search(r"\b(after|follower|school of|copy|copyist|imitator|attributed)\b", maker):
            continue
        same = len(meant & _words(one["title"])) / max(1, len(meant))
        by_them.append({**one, "same": round(same, 2)})
    return sorted(by_them, key=lambda one: -one["same"])


def bring(school: Any, folder: Path, piece: str = "", ask: Callable[[str], str] | None = None) -> list[Path]:
    """Save the named works as ``original-1.jpg`` and so on, with who holds them. A work that nobody shows stays a name.

    If hardly anything is to be seen, ``ask`` is asked once more, for those from whom the named ones have learned."""
    if (folder / CREDITS).is_file():
        return there(folder)
    credits = _fetch(school, folder, 0)
    seen = [one for one in credits if one["file"]]
    if credits and len(seen) < 2 and ask:
        lost = ", ".join(str(one["who"]) for one in credits if not one["file"])
        note = AGAIN.format(school=school.get("name"), lost=lost, piece=piece, as_json=AS_JSON)
        try:
            older = json.loads(re.search(r"\{.*\}", ask(note), re.S)[0]).get("school")
        except (TypeError, ValueError, AttributeError):
            older = None
        credits += [one for one in _fetch(older, folder, len(seen)) if one["file"]]
    if credits:
        kept = {"school": school.get("name"), "works": credits}
        (folder / CREDITS).write_text(json.dumps(kept, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return there(folder)


def _fetch(school: Any, folder: Path, already: int) -> list[dict[str, Any]]:
    named = [one for one in (school or {}).get("originals") or () if isinstance(one, dict) and one.get("who")][:MOST]
    if not named:
        return []
    with ThreadPoolExecutor(MOST) as pool:
        found = list(pool.map(lambda one: look_up(str(one["who"]), str(one.get("work", ""))), named))
    credits, used = [], set()
    folder.mkdir(parents=True, exist_ok=True)
    for one, by_them in zip(named, found, strict=True):
        credit = {**one, "file": None}
        for held in by_them[:5]:
            if held["picture"] in used:
                continue
            try:
                with Image.open(io.BytesIO(_get(held["picture"]))) as picture:
                    seen = picture.convert("RGB")
            except (OSError, ValueError):
                continue
            seen.thumbnail((LARGEST, LARGEST))
            name = f"original-{already + len(used) + 1}.jpg"
            seen.save(folder / name, quality=90)
            used.add(held["picture"])
            credit |= {
                "file": name,
                "exact": held["same"] >= 0.5,
                "held": {key: held[key] for key in ("title", "by", "year", "museum", "page")},
            }
            break
        credits.append(credit)
    return credits


def there(folder: Path) -> list[Path]:
    return sorted(folder.glob("original-*.jpg"))


def text(folder: Path) -> str:
    """For everybody who sees the pictures. What is only named counts too, but nobody gets a wrong picture for it."""
    kept = folder / CREDITS
    if not kept.is_file():
        return ""
    said = json.loads(kept.read_text(encoding="utf-8"))
    works = []
    for one in said["works"]:
        meant = f"{one['who']}, {one.get('work', '')}, {one.get('year', '')}: {one.get('decided', '')}"
        if not one["file"]:
            works.append(f"(no picture, from memory) {meant}")
        elif one["exact"]:
            works.append(f"{Path(one['file']).stem} is {meant}")
        else:
            works.append(
                f"{Path(one['file']).stem} is another work by the same hand, “{one['held']['title']}”; meant is {meant}"
            )
    return (
        SEEN.format(works="; ".join(works).rstrip("."))
        if there(folder)
        else (
            f"\nThis way of designing comes from these works. They are the bar: {'; '.join(works)}. Take how they decide, never what they show.\n"
        )
    )
