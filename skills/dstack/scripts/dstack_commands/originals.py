"""The works that a way of designing comes from, found in museums that give their pictures away.

A style that is described in adjectives comes out as everybody's average of it. So whoever decides a look names the people
who invented it and the very works, and everybody after that sees these works: who draws, who builds and who judges."""

from __future__ import annotations

import gzip
import io
import json
import re
import shutil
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
MOST = 6  # masters that are looked for
EACH = 3  # works by each of them
LARGEST = 1400  # pixels: enough to see the ink, and quick to send
_LOCK = threading.Lock()

ASK = """The school. Which way of designing does it speak, and who were the first and the best who worked like that? Not what was made of it later, and not a name for a mood. It is the school of whatever fills the most room: photographers if it lives from photographs, people who drew, cut or painted if it is drawn, printers and type designers only if letters carry it. New Typography, the Bauhaus and the Swiss style are what everybody answers, so they are only right if you can say which other school you turned down for them. Name the school, and six works by six people who invented or mastered it: who, which work exactly, which year. Look for hands that one recognises from across a street, not for those that are closest to what is there already. Four of the six at least died more than seventy years ago, because museums can only show those. Do not take the names that everybody takes if somebody else did it better. Name only works of which you are certain, and do not describe them: whoever describes a master from memory describes the piece that they have in mind."""
AS_JSON = '"school": {"name": "...", "originals": [{"who": "first and last name", "work": "its title", "year": "..."}]}'
CHOOSE = """You see {names}: works that museums show by the masters of {school}. {works}.

{piece}

One of them gives this piece its hand. Every picture in it, its ground, its colours and its letters will be made as if this one person had made them, with the same tools, today. Look, and do not remember. Which work is so sure and so unmistakable that one would know the piece by it from across a street, and can still carry what the piece has to show? Do not take the one that is closest to how the piece looks now or was described: that is its average. A drawing or a print leads what is drawn, and a photograph leads photographs. A chair, a building or a plate of plants leads neither. If none of them is strong enough, say so with an empty text.

Then say what you see in it, as a printer who has to make it would: how many inks and which, with their values; where black stands and how much of it; how edges are made; how large the largest shape is; what is left out; what the ground does; how letters are made, or would be with these tools. Only what is there to be seen, and not a word about the piece.
{look}
Answer with this JSON and nothing else: {{"hand": "found-1", "decided": "what you see in it"{as_look}}}"""
_LOOK = """
The look of the piece was written before anybody had seen this work: {look}
Write it anew in 60 to 120 words, so that nothing in it argues against the work: the same things are large, but ground, colours with their values, line, light and letters come from the work. People and things are of today.
"""
SEEN = """
{hand} is the work that this piece has its hand from: {who}, “{title}”. What is to be seen in it: {decided}. Everything is made as if the same person had made it with the same tools: every picture, the ground, the colours, how letters are made and how sure all of it is. It is the bar, not a decoration, and it counts more than any description of a look. A weaker memory of it is not enough. Take the hand, never what the work shows: no copy, no quotation, no frame, no yellowed paper, no label with a name. People and things are of today.
"""
HAND = """The image called "the work" is by {who}. Look at it closely before you make anything: how its edges are made, how many inks or tones it has, how large and how flat its shapes are, where black stands, what is simply not there, how the main thing is cut against the ground, how letters are made and where they sit.

Now the same person, with the same tools and on their best day, makes this one. It is as sure and as bold as the work. Nothing that the work shows appears in it, people and things are of today, and there is no frame and no old paper. Where the words below describe another line, light, colour or finish than the work has, the work is right.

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


AGAIN = """You named the masters of {school} for a piece, and among what museums show by them nothing is strong enough to give the piece its hand.

Go back to the source. From whom did they learn it, or who did the same thing before them or beside them, more boldly, and whose works are free: dead for more than seventy years, or the work more than a hundred years old, and well known enough to hang in the museums of Cleveland, Chicago, New York or Washington, or as a poster or a book in Wikimedia Commons? Name six other works by six people, the boldest first. {piece}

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
        if str(one.get("by")).count(";") > 3:  # a magazine or an album, and who knows whose page it shows
            continue
        maker = " ".join(re.findall(r"[a-z]+", _plain(one.get("by"))))
        if not one.get("picture") or not all(re.search(rf"\b{name}\b", maker) for name in names):
            continue
        if re.search(r"\b(after|follower|school of|copy|copyist|imitator|attributed)\b", maker):
            continue
        same = len(meant & _words(one["title"])) / max(1, len(meant))
        by_them.append({**one, "same": round(same, 2)})
    return sorted(by_them, key=lambda one: -one["same"])


def bring(
    school: Any, folder: Path, piece: str = "", ask: Callable[..., str] | None = None, look: str = ""
) -> list[Path]:
    """Look for the named works, and let somebody who sees them choose the one that gives the piece its hand.

    One hand, because of several a model makes the average, and only from the picture, because a description from memory
    describes the piece that is there already. The choice becomes ``original-1.jpg``. The others stay as ``found-1.jpg``
    and so on. Without ``ask`` every found work is an original, and whoever builds has to choose."""
    if (folder / CREDITS).is_file() or not _named(school):
        return there(folder)
    folder.mkdir(parents=True, exist_ok=True)
    found = _fetch(school, folder, 0)
    chosen: dict[str, Any] = {}
    if ask:
        chosen = _choose(school, found, folder, piece, ask, look)
        if not chosen and school.get("asked"):  # by the user, so nobody else takes the place
            if not found:
                raise ValueError(f"No museum that dstack asks shows a free picture of a work by {school['name']}.")
            chosen = found[0]
        if not chosen:
            older = _said(ask(AGAIN.format(school=school.get("name"), piece=piece, as_json=AS_JSON))).get("school")
            more = _fetch(older, folder, len(found))
            chosen = _choose(older, more, folder, piece, ask, look)
            found += more
    for number, one in enumerate([chosen] if chosen else [] if ask else found, start=1):
        shutil.copyfile(folder / one["file"], folder / f"original-{number}.jpg")
    kept = {"school": school.get("name"), "named": _named(school), "hand": chosen or None, "found": found}
    (folder / CREDITS).write_text(json.dumps(kept, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return there(folder)


def _named(school: Any) -> list[dict[str, Any]]:
    named = school.get("originals") if isinstance(school, dict) else None
    return [one for one in named or () if isinstance(one, dict) and one.get("who")][:MOST]


def _said(answer: str) -> dict[str, Any]:
    found = re.search(r"\{.*\}", answer, re.S)
    try:
        said = json.loads(found[0]) if found else {}
    except json.JSONDecodeError:
        return {}
    return said if isinstance(said, dict) else {}


def _choose(
    school: Any, found: list[dict[str, Any]], folder: Path, piece: str, ask: Callable[..., str], look: str
) -> dict[str, Any]:
    if not found:
        return {}
    pictures = [folder / one["file"] for one in found]
    works = "; ".join(f"{Path(one['file']).stem} is {one['who']}, “{one['title']}”" for one in found)
    note = CHOOSE.format(names=", ".join(one.stem for one in pictures), school=school.get("name"), works=works, piece=piece,
                         look=_LOOK.format(look=look) if look else "", as_look=', "look": "the look, written anew"' if look else "")  # fmt: skip
    said = _said(ask(note, pictures))
    for one in found:
        if Path(one["file"]).stem == Path(str(said.get("hand"))).stem:
            return one | {key: str(said[key]) for key in ("decided", "look") if said.get(key)}
    return {}


def _fetch(school: Any, folder: Path, already: int) -> list[dict[str, Any]]:
    named = _named(school)
    if not named:
        return []
    with ThreadPoolExecutor(MOST) as pool:
        by_them = list(pool.map(lambda one: look_up(str(one["who"]), str(one.get("work", ""))), named))

    def save(one: dict[str, Any]) -> Image.Image | None:
        try:
            with Image.open(io.BytesIO(_get(one["picture"]))) as picture:
                seen = picture.convert("RGB")
        except (OSError, ValueError):
            return None
        seen.thumbnail((LARGEST, LARGEST))
        return seen

    wanted = {one["picture"]: {**one, "who": who["who"]} for who, held in zip(named, by_them, strict=True) for one in held[:EACH]}  # fmt: skip
    with ThreadPoolExecutor(MOST) as pool:
        pictures = list(pool.map(save, wanted.values()))
    found: list[dict[str, Any]] = []
    for one, seen in zip(wanted.values(), pictures, strict=True):
        if seen is None:
            continue
        name = f"found-{already + len(found) + 1}.jpg"
        seen.save(folder / name, quality=90)
        found.append({key: one.get(key) for key in ("who", "title", "by", "year", "museum", "page")} | {"file": name})
    return found


def there(folder: Path) -> list[Path]:
    return sorted(folder.glob("original-*.jpg"))


def _kept(folder: Path) -> dict[str, Any]:
    kept = folder / CREDITS
    return json.loads(kept.read_text(encoding="utf-8")) if kept.is_file() else {}


def look(folder: Path) -> str:
    """The look of the piece as it was written by somebody who had the work in front of them."""
    return str((_kept(folder).get("hand") or {}).get("look") or "")


def hand(folder: Path, name: str = "original-1") -> list[tuple[str, Path]]:
    """The work itself, for a model that draws. Its prompt then starts with ``led``."""
    work = folder / f"{name}.jpg"
    return [("the work", work)] if work.is_file() else []


def led(folder: Path) -> str:
    return HAND.format(who=(_kept(folder).get("hand") or {}).get("who") or "a master")


def text(folder: Path) -> str:
    """For everybody who sees the work. If nobody shows one, the names are all there is, and nobody gets a wrong picture."""
    said = _kept(folder)
    if not said:
        return ""
    if one := said.get("hand"):
        return SEEN.format(hand="original-1", who=one["who"], title=one["title"], decided=one.get("decided", "").rstrip("."))  # fmt: skip
    if there(folder):
        works = "; ".join(f"original-{n} is {one['who']}, “{one['title']}”" for n, one in enumerate(said["found"], 1))
        return (
            f"\nBefore anything else: {works}. Open them, and choose the one that is surest and that one would know from across a "
            "street. Of several you would only make the average. Then this counts for it:\n"
            + SEEN.format(
                hand="The one that you choose", who="its maker", title="its title", decided="write it down first"
            )
        )
    works = "; ".join(f"{one['who']}, {one.get('work', '')}, {one.get('year', '')}" for one in said["named"])
    return f"\nThis way of designing comes from these works, and nobody shows them freely: {works}. They are the bar. Take how they decide, never what they show.\n"
