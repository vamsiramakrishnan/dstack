"""Build the register of works with a known maker that the Smithsonian gives away: who, what, when, which picture.

Its search needs a key and is slow, and its raw data is open to everybody. ``originals.py`` looks works up in this register.
Run: python3 scripts/index_smithsonian.py"""

from __future__ import annotations

import gzip
import json
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = "https://smithsonian-open-access.s3-us-west-2.amazonaws.com/metadata/edan"
UNITS = ("chndm", "saam")  # Cooper Hewitt, the design museum, and the American Art Museum
OUT = Path(__file__).resolve().parents[1] / "skills/dstack/runtime/smithsonian-makers.tsv.gz"
NOBODY = re.compile(r"unknown|unidentified|anonymous|manufactor|company|\bco\.|\bltd|\binc\b|factory", re.I)


def shard(where: tuple[str, int]) -> list[str]:
    unit, number = where
    for _ in range(3):
        try:
            with urllib.request.urlopen(f"{BASE}/{unit}/{number:02x}.txt", timeout=60) as answer:
                lines = answer.read().decode("utf-8").splitlines()
            break
        except OSError:
            continue
    else:
        raise SystemExit(f"{unit}/{number:02x} did not arrive.")
    rows = []
    for line in filter(None, lines):
        thing = json.loads(line)
        told = thing["content"]
        media = (told.get("descriptiveNonRepeating", {}).get("online_media") or {}).get("media", [])
        free = [
            one
            for one in media
            if (one.get("usage") or {}).get("access") == "CC0" and "deliveryService?id=" in str(one.get("content"))
        ]
        names = [
            one["content"] for one in told.get("freetext", {}).get("name", []) if not NOBODY.search(str(one["content"]))
        ]
        if not free or not names:
            continue
        years = told.get("freetext", {}).get("date") or [{}]
        picture = free[0]["content"].partition("deliveryService?id=")[2]
        row = (names[0], thing.get("title"), years[0].get("content", ""), picture, thing.get("url", ""))
        rows.append("\t".join(" ".join(str(cell).split())[:110] for cell in row))
    return rows


def main() -> None:
    with ThreadPoolExecutor(10) as pool:
        found = pool.map(shard, [(unit, number) for unit in UNITS for number in range(256)])
        rows = sorted({row for some in found for row in some})
    OUT.write_bytes(gzip.compress(("\n".join(rows) + "\n").encode(), 9, mtime=0))
    print(f"{len(rows)} works, {OUT.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
