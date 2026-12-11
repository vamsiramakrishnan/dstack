"""Public-Domain Museum & Archival Image Connectors (Pure Python 3.12 stdlib + Pillow)."""

from __future__ import annotations

import hashlib
import html
import io
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from PIL import Image

from . import StudioError

HttpGetFn = Callable[[str, dict[str, str], float], bytes]

_DEFAULT_UA = (
    "VisualEssayStudio/8.2.0 "
    "(public-domain visual essay archival research; pure-stdlib connector)"
)

_CAPTCHA_MARKERS = (
    b"captcha",
    b"verify you are human",
    b"cf-turnstile",
    b"hcaptcha",
    b"g-recaptcha",
    b"challenge-platform",
)

PUBLIC_DOMAIN_LIBRARIES: dict[str, dict[str, Any]] = {
    "wikimedia": {
        "id": "wikimedia",
        "name": "Wikimedia Commons",
        "endpoint": "https://commons.wikimedia.org/w/api.php",
        "keyless": True,
        "env_var": None,
        "license": "Public Domain / CC0 / Open Wikimedia Commons",
        "coverage": "Encyclopedic historical plates, engravings, maps, scientific illustrations, and photography",
        "docs_url": "https://www.mediawiki.org/wiki/API:Imageinfo",
    },
    "met": {
        "id": "met",
        "name": "The Metropolitan Museum of Art Open Access",
        "endpoint": "https://collectionapi.metmuseum.org/public/collection/v1/search",
        "keyless": True,
        "env_var": None,
        "license": "CC0 1.0 Public Domain (The Met Open Access)",
        "coverage": "400k+ public-domain paintings, coins, decorative arts, arms, drawings, and manuscripts",
        "docs_url": "https://metmuseum.github.io/",
    },
    "loc": {
        "id": "loc",
        "name": "Library of Congress Prints & Photographs",
        "endpoint": "https://www.loc.gov/photos/",
        "keyless": True,
        "env_var": None,
        "license": "Public Domain / No Known Restrictions (Library of Congress)",
        "coverage": "Historic American photography, architectural surveys, posters, and documentary prints",
        "docs_url": "https://libraryofcongress.github.io/data-exploration/",
    },
    "nasa": {
        "id": "nasa",
        "name": "NASA Image and Video Library",
        "endpoint": "https://images-api.nasa.gov/search",
        "keyless": True,
        "env_var": None,
        "license": "Public Domain (NASA Media Usage Guidelines)",
        "coverage": "Planetary imagery, eclipses, orbital Earth observation, spacecraft hardware, and missions",
        "docs_url": "https://images.nasa.gov/docs/images.nasa.gov_api_docs.pdf",
    },
    "internet_archive": {
        "id": "internet_archive",
        "name": "Internet Archive Image Collections",
        "endpoint": "https://archive.org/advancedsearch.php",
        "keyless": True,
        "env_var": None,
        "license": "Public Domain / Open Archival Collections (Internet Archive)",
        "coverage": "Digitized atlases, botanical plates, vintage technical manuals, and lantern slides",
        "docs_url": "https://archive.org/developers/index-apis.html",
    },
    "nga": {
        "id": "nga",
        "name": "National Gallery of Art Open Data / IIIF",
        "endpoint": "https://api.nga.gov/art",
        "keyless": True,
        "env_var": None,
        "license": "CC0 Open Access (National Gallery of Art)",
        "coverage": "European and American paintings, sculpture, prints, and drawings via IIIF",
        "docs_url": "https://github.com/NationalGalleryOfArt/opendata",
    },
    "smithsonian": {
        "id": "smithsonian",
        "name": "Smithsonian Open Access",
        "endpoint": "https://api.si.edu/openaccess/api/v1.0/search",
        "keyless": False,
        "env_var": "SMITHSONIAN_API_KEY",
        "license": "CC0 1.0 Public Domain (Smithsonian Open Access)",
        "coverage": "Natural history specimens, aerospace artifacts, portraits, and American history",
        "docs_url": "https://edan.si.edu/openaccess/apidocs/",
    },
    "rijksmuseum": {
        "id": "rijksmuseum",
        "name": "Rijksmuseum Open Data",
        "endpoint": "https://www.rijksmuseum.nl/api/en/collection",
        "keyless": False,
        "env_var": "RIJKSMUSEUM_API_KEY",
        "license": "Public Domain / CC0 (Rijksmuseum)",
        "coverage": "Dutch Golden Age paintings, maritime engravings, etchings, and Delftware",
        "docs_url": "https://data.rijksmuseum.nl/object-metadata/api/",
    },
    "europeana": {
        "id": "europeana",
        "name": "Europeana Open Cultural Heritage",
        "endpoint": "https://api.europeana.eu/record/v2/search.json",
        "keyless": False,
        "env_var": "EUROPEANA_API_KEY",
        "license": "Public Domain / Open Reusability (Europeana)",
        "coverage": "Cross-European library, museum, and gallery collections filtered to open reuse",
        "docs_url": "https://pro.europeana.eu/page/search",
    },
    "nypl": {
        "id": "nypl",
        "name": "New York Public Library Digital Collections",
        "endpoint": "https://api.repo.nypl.org/api/v2/items/search",
        "keyless": False,
        "env_var": "NYPL_API_TOKEN",
        "license": "Public Domain (NYPL Digital Collections)",
        "coverage": "Rare maps, stereoscopic views, natural history plates, theater and urban archives",
        "docs_url": "https://api.repo.nypl.org/",
    },
}


class _ArchiveSourceSkipped(Exception):
    """Internal non-fatal signal that one archive source should be recorded in sources_skipped."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def _strip_html(raw: Any) -> str:
    if raw is None:
        return ""
    text = str(raw)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _safe_int(val: Any) -> int | None:
    if val is None or isinstance(val, bool):
        return None
    try:
        iv = int(round(float(val)))
        return iv if iv > 0 else None
    except (TypeError, ValueError):
        return None


def _default_http_get(url: str, headers: dict[str, str], timeout: float) -> bytes:
    req_headers = {"User-Agent": _DEFAULT_UA, "Accept": "application/json, image/*;q=0.8, */*;q=0.5"}
    req_headers.update(headers or {})
    req = urllib.request.Request(url, headers=req_headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = getattr(resp, "status", 200)
            if status in (401, 403, 429):
                raise _ArchiveSourceSkipped(f"http_{status}")
            return resp.read()
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403, 429):
            raise _ArchiveSourceSkipped(f"http_{exc.code}") from exc
        raise _ArchiveSourceSkipped(f"http_{exc.code}") from exc
    except urllib.error.URLError as exc:
        raise _ArchiveSourceSkipped(f"network_error:{exc.reason}") from exc
    except TimeoutError as exc:
        raise _ArchiveSourceSkipped("timeout") from exc
    except OSError as exc:
        raise _ArchiveSourceSkipped(f"io_error:{exc}") from exc


def _looks_like_captcha_html(raw: bytes) -> bool:
    head = raw[:4096].lower()
    if b"<html" not in head and b"<!doctype" not in head:
        return False
    return any(marker in head for marker in _CAPTCHA_MARKERS)


def _fetch_json(
    url: str,
    *,
    headers: dict[str, str] | None = None,
    timeout: float = 12.0,
    http_get: HttpGetFn | None = None,
) -> dict[str, Any]:
    getter = http_get or _default_http_get
    hdrs = {"User-Agent": _DEFAULT_UA, "Accept": "application/json"}
    if headers:
        hdrs.update(headers)
    try:
        raw = getter(url, hdrs, timeout)
    except _ArchiveSourceSkipped:
        raise
    except urllib.error.HTTPError as exc:
        raise _ArchiveSourceSkipped(f"http_{exc.code}") from exc
    except Exception as exc:
        raise _ArchiveSourceSkipped(f"fetch_error:{exc}") from exc

    if _looks_like_captcha_html(raw):
        raise _ArchiveSourceSkipped("blocked_or_captcha")
    try:
        decoded = json.loads(raw.decode("utf-8", errors="replace"))
    except Exception as exc:
        raise _ArchiveSourceSkipped(f"invalid_json:{exc}") from exc
    if not isinstance(decoded, dict):
        raise _ArchiveSourceSkipped("unexpected_json_root")
    return decoded


def _normalize_item(
    *,
    item_id: str,
    title: str,
    source: str,
    image_url: str,
    page_url: str = "",
    creator: str = "",
    date: str = "",
    license_name: str = "",
    width: int | None = None,
    height: int | None = None,
) -> dict[str, Any]:
    return {
        "id": str(item_id),
        "title": _strip_html(title) or str(item_id),
        "source": source,
        "image_url": str(image_url).strip(),
        "page_url": str(page_url).strip(),
        "creator": _strip_html(creator),
        "date": _strip_html(date),
        "license": _strip_html(license_name) or PUBLIC_DOMAIN_LIBRARIES[source]["license"],
        "width": _safe_int(width),
        "height": _safe_int(height),
    }


def _passes_min_edge(item: dict[str, Any], min_long_edge: int) -> bool:
    if min_long_edge <= 0:
        return True
    w = item.get("width")
    h = item.get("height")
    if isinstance(w, int) and isinstance(h, int) and w > 0 and h > 0:
        return max(w, h) >= min_long_edge
    return True


def _search_wikimedia(
    query: str, per_source: int, timeout: float, http_get: HttpGetFn | None
) -> list[dict[str, Any]]:
    params = urllib.parse.urlencode(
        {
            "action": "query",
            "format": "json",
            "generator": "search",
            "gsrnamespace": "6",
            "gsrsearch": query,
            "gsrlimit": str(max(1, min(per_source * 2, 30))),
            "prop": "imageinfo",
            "iiprop": "url|size|extmetadata|mime",
            "iiurlwidth": "1600",
        }
    )
    url = f"https://commons.wikimedia.org/w/api.php?{params}"
    data = _fetch_json(url, timeout=timeout, http_get=http_get)
    pages = (data.get("query") or {}).get("pages") or {}
    if isinstance(pages, list):
        page_iter = pages
    elif isinstance(pages, dict):
        page_iter = list(pages.values())
    else:
        page_iter = []

    out: list[dict[str, Any]] = []
    for page in page_iter:
        if not isinstance(page, dict):
            continue
        infos = page.get("imageinfo") or []
        if not infos or not isinstance(infos[0], dict):
            continue
        info = infos[0]
        mime = str(info.get("mime") or "").lower()
        raw_url = str(info.get("url") or "")
        thumb_url = str(info.get("thumburl") or "")
        # Prefer direct raster URL for JPEG/PNG/WebP; use rasterized thumburl for TIFF/SVG/DJVU
        lower_url = raw_url.lower()
        is_web_raster = lower_url.endswith((".jpg", ".jpeg", ".png", ".webp")) or mime in (
            "image/jpeg",
            "image/png",
            "image/webp",
        )
        img_url = raw_url if is_web_raster else (thumb_url or raw_url)
        if not img_url:
            continue
        w = _safe_int(info.get("width") if img_url == raw_url else info.get("thumbwidth") or info.get("width"))
        h = _safe_int(info.get("height") if img_url == raw_url else info.get("thumbheight") or info.get("height"))
        ext = info.get("extmetadata") or {}
        artist = (ext.get("Artist") or {}).get("value", "") if isinstance(ext, dict) else ""
        date_val = (
            (ext.get("DateTimeOriginal") or {}).get("value")
            or (ext.get("Date") or {}).get("value")
            or ""
            if isinstance(ext, dict)
            else ""
        )
        lic = (
            (ext.get("LicenseShortName") or {}).get("value")
            or (ext.get("UsageTerms") or {}).get("value")
            or "Wikimedia Commons Public Domain / Open"
            if isinstance(ext, dict)
            else "Wikimedia Commons Public Domain / Open"
        )
        raw_title = str(page.get("title") or "")
        clean_title = re.sub(r"^File:", "", raw_title, flags=re.IGNORECASE)
        page_id = str(page.get("pageid") or hashlib.sha1(img_url.encode("utf-8")).hexdigest()[:12])
        out.append(
            _normalize_item(
                item_id=f"wikimedia:{page_id}",
                title=clean_title,
                source="wikimedia",
                image_url=img_url,
                page_url=str(info.get("descriptionurl") or ""),
                creator=artist,
                date=str(date_val),
                license_name=str(lic),
                width=w,
                height=h,
            )
        )
    return out


def _search_met(
    query: str, per_source: int, timeout: float, http_get: HttpGetFn | None
) -> list[dict[str, Any]]:
    params = urllib.parse.urlencode(
        {
            "hasImages": "true",
            "isPublicDomain": "true",
            "q": query,
        }
    )
    search_url = f"https://collectionapi.metmuseum.org/public/collection/v1/search?{params}"
    data = _fetch_json(search_url, timeout=timeout, http_get=http_get)
    obj_ids = data.get("objectIDs") or []
    if not isinstance(obj_ids, list):
        return []

    cap = max(1, min(len(obj_ids), max(per_source * 2, 6), 16))
    out: list[dict[str, Any]] = []
    for oid in obj_ids[:cap]:
        detail_url = f"https://collectionapi.metmuseum.org/public/collection/v1/objects/{oid}"
        try:
            obj = _fetch_json(detail_url, timeout=timeout, http_get=http_get)
        except _ArchiveSourceSkipped:
            continue
        if obj.get("isPublicDomain") is False:
            continue
        img_url = str(obj.get("primaryImage") or obj.get("primaryImageSmall") or "").strip()
        if not img_url:
            continue
        out.append(
            _normalize_item(
                item_id=f"met:{oid}",
                title=str(obj.get("title") or f"Met Object {oid}"),
                source="met",
                image_url=img_url,
                page_url=str(obj.get("objectURL") or f"https://www.metmuseum.org/art/collection/search/{oid}"),
                creator=str(obj.get("artistDisplayName") or obj.get("culture") or ""),
                date=str(obj.get("objectDate") or ""),
                license_name="CC0 1.0 Public Domain (The Met Open Access)",
                width=_safe_int(obj.get("width")),
                height=_safe_int(obj.get("height")),
            )
        )
        if len(out) >= per_source:
            break
    return out


def _search_loc(
    query: str, per_source: int, timeout: float, http_get: HttpGetFn | None
) -> list[dict[str, Any]]:
    params = urllib.parse.urlencode({"fo": "json", "q": query, "c": str(max(1, min(per_source * 2, 25)))})
    url = f"https://www.loc.gov/photos/?{params}"
    data = _fetch_json(url, timeout=timeout, http_get=http_get)
    results = data.get("results") or []
    if not isinstance(results, list):
        return []

    out: list[dict[str, Any]] = []
    for entry in results:
        if not isinstance(entry, dict):
            continue
        raw_imgs = entry.get("image_url") or []
        if isinstance(raw_imgs, str):
            candidates = [raw_imgs]
        elif isinstance(raw_imgs, list):
            candidates = [str(u) for u in raw_imgs if isinstance(u, str)]
        else:
            candidates = []
        raster_candidates = [u for u in candidates if not u.lower().endswith(".svg")]
        img_url = (raster_candidates[-1] if raster_candidates else (candidates[-1] if candidates else "")).strip()
        if img_url.startswith("//"):
            img_url = "https:" + img_url
        if not img_url:
            continue
        contrib = entry.get("contributor") or entry.get("creator") or ""
        if isinstance(contrib, list):
            contrib = ", ".join(str(x) for x in contrib[:2])
        rights = entry.get("rights") or ""
        if isinstance(rights, list):
            rights = "; ".join(str(x) for x in rights[:2])
        raw_id = str(entry.get("id") or entry.get("url") or hashlib.sha1(img_url.encode("utf-8")).hexdigest()[:12])
        slug = raw_id.rstrip("/").split("/")[-1]
        out.append(
            _normalize_item(
                item_id=f"loc:{slug}",
                title=str(entry.get("title") or slug),
                source="loc",
                image_url=img_url,
                page_url=str(entry.get("url") or entry.get("id") or ""),
                creator=str(contrib),
                date=str(entry.get("date") or ""),
                license_name=str(rights) or "Public Domain / No Known Restrictions (Library of Congress)",
                width=_safe_int(entry.get("width")),
                height=_safe_int(entry.get("height")),
            )
        )
    return out


def _search_nasa(
    query: str, per_source: int, timeout: float, http_get: HttpGetFn | None
) -> list[dict[str, Any]]:
    params = urllib.parse.urlencode(
        {
            "media_type": "image",
            "q": query,
            "page_size": str(max(1, min(per_source * 2, 25))),
        }
    )
    url = f"https://images-api.nasa.gov/search?{params}"
    data = _fetch_json(url, timeout=timeout, http_get=http_get)
    items = (data.get("collection") or {}).get("items") or []
    if not isinstance(items, list):
        return []

    out: list[dict[str, Any]] = []
    for entry in items:
        if not isinstance(entry, dict):
            continue
        meta_list = entry.get("data") or []
        meta = meta_list[0] if (isinstance(meta_list, list) and meta_list and isinstance(meta_list[0], dict)) else {}
        links = entry.get("links") or []
        img_url = ""
        if isinstance(links, list):
            for lnk in links:
                if isinstance(lnk, dict) and lnk.get("href"):
                    if lnk.get("render") == "image" or str(lnk.get("href")).lower().endswith((".jpg", ".jpeg", ".png")):
                        img_url = str(lnk["href"])
                        break
        if not img_url:
            continue
        nasa_id = str(meta.get("nasa_id") or hashlib.sha1(img_url.encode("utf-8")).hexdigest()[:12])
        out.append(
            _normalize_item(
                item_id=f"nasa:{nasa_id}",
                title=str(meta.get("title") or nasa_id),
                source="nasa",
                image_url=img_url,
                page_url=f"https://images.nasa.gov/details/{urllib.parse.quote(nasa_id)}",
                creator=str(meta.get("photographer") or meta.get("center") or "NASA"),
                date=str(meta.get("date_created") or "")[:10],
                license_name="Public Domain (NASA Media Usage Guidelines)",
                width=_safe_int(meta.get("width")),
                height=_safe_int(meta.get("height")),
            )
        )
    return out


def _search_internet_archive(
    query: str, per_source: int, timeout: float, http_get: HttpGetFn | None
) -> list[dict[str, Any]]:
    q_expr = f"({query}) AND mediatype:image"
    params = urllib.parse.urlencode(
        [
            ("q", q_expr),
            ("fl[]", "identifier"),
            ("fl[]", "title"),
            ("fl[]", "creator"),
            ("fl[]", "date"),
            ("fl[]", "licenseurl"),
            ("rows", str(max(1, min(per_source * 2, 25)))),
            ("output", "json"),
        ]
    )
    url = f"https://archive.org/advancedsearch.php?{params}"
    data = _fetch_json(url, timeout=timeout, http_get=http_get)
    docs = (data.get("response") or {}).get("docs") or []
    if not isinstance(docs, list):
        return []

    out: list[dict[str, Any]] = []
    for doc in docs:
        if not isinstance(doc, dict):
            continue
        ident = str(doc.get("identifier") or "").strip()
        if not ident:
            continue
        img_url = str(doc.get("image_url") or f"https://archive.org/services/img/{urllib.parse.quote(ident)}")
        creator = doc.get("creator") or ""
        if isinstance(creator, list):
            creator = ", ".join(str(x) for x in creator[:2])
        out.append(
            _normalize_item(
                item_id=f"internet_archive:{ident}",
                title=str(doc.get("title") or ident),
                source="internet_archive",
                image_url=img_url,
                page_url=f"https://archive.org/details/{urllib.parse.quote(ident)}",
                creator=str(creator),
                date=str(doc.get("date") or ""),
                license_name=str(doc.get("licenseurl") or "Public Domain / Open Archive (Internet Archive)"),
                width=_safe_int(doc.get("width")),
                height=_safe_int(doc.get("height")),
            )
        )
    return out


def _search_nga(
    query: str, per_source: int, timeout: float, http_get: HttpGetFn | None
) -> list[dict[str, Any]]:
    params = urllib.parse.urlencode({"q": query, "limit": str(max(1, min(per_source * 2, 20)))})
    url = f"https://api.nga.gov/art?{params}"
    data = _fetch_json(url, timeout=timeout, http_get=http_get)
    rows = data.get("data") or data.get("items") or data.get("records") or data.get("results") or []
    if not isinstance(rows, list):
        return []

    out: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        iiif_base = str(row.get("iiifurl") or row.get("iiif_url") or "").strip().rstrip("/")
        img_url = str(row.get("image_url") or row.get("iiifthumburl") or "").strip()
        if iiif_base and not img_url:
            img_url = f"{iiif_base}/full/!1600,1600/0/default.jpg"
        if not img_url:
            continue
        oid = str(row.get("objectid") or row.get("id") or hashlib.sha1(img_url.encode("utf-8")).hexdigest()[:12])
        out.append(
            _normalize_item(
                item_id=f"nga:{oid}",
                title=str(row.get("title") or f"NGA Object {oid}"),
                source="nga",
                image_url=img_url,
                page_url=str(row.get("page_url") or f"https://www.nga.gov/collection/art-object-page.{oid}.html"),
                creator=str(row.get("attribution") or row.get("artist") or ""),
                date=str(row.get("displaydate") or row.get("date") or ""),
                license_name="CC0 Open Access (National Gallery of Art)",
                width=_safe_int(row.get("width")),
                height=_safe_int(row.get("height")),
            )
        )
    return out


def _search_smithsonian(
    query: str, per_source: int, timeout: float, http_get: HttpGetFn | None, api_key: str
) -> list[dict[str, Any]]:
    params = urllib.parse.urlencode(
        {"q": query, "rows": str(max(1, min(per_source * 2, 25))), "api_key": api_key}
    )
    url = f"https://api.si.edu/openaccess/api/v1.0/search?{params}"
    data = _fetch_json(url, timeout=timeout, http_get=http_get)
    rows = (data.get("response") or {}).get("rows") or []
    if not isinstance(rows, list):
        return []

    out: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        content = row.get("content") or {}
        dnr = content.get("descriptiveNonRepeating") or {}
        media = (dnr.get("online_media") or {}).get("media") or []
        img_url = ""
        w = h = None
        if isinstance(media, list):
            for m in media:
                if isinstance(m, dict) and (m.get("content") or m.get("thumbnail")):
                    img_url = str(m.get("content") or m.get("thumbnail"))
                    w = _safe_int(m.get("width"))
                    h = _safe_int(m.get("height"))
                    break
        if not img_url:
            continue
        freetext = content.get("freetext") or {}
        names = freetext.get("name") or []
        dates = freetext.get("date") or []
        creator = str(names[0].get("content", "")) if (isinstance(names, list) and names and isinstance(names[0], dict)) else ""
        date_val = str(dates[0].get("content", "")) if (isinstance(dates, list) and dates and isinstance(dates[0], dict)) else ""
        rid = str(row.get("id") or hashlib.sha1(img_url.encode("utf-8")).hexdigest()[:12])
        out.append(
            _normalize_item(
                item_id=f"smithsonian:{rid}",
                title=str(row.get("title") or (dnr.get("title") or {}).get("content") or rid),
                source="smithsonian",
                image_url=img_url,
                page_url=str(dnr.get("record_link") or ""),
                creator=creator,
                date=date_val,
                license_name="CC0 1.0 Public Domain (Smithsonian Open Access)",
                width=w,
                height=h,
            )
        )
    return out


def _search_rijksmuseum(
    query: str, per_source: int, timeout: float, http_get: HttpGetFn | None, api_key: str
) -> list[dict[str, Any]]:
    params = urllib.parse.urlencode(
        {"key": api_key, "q": query, "imgonly": "True", "ps": str(max(1, min(per_source * 2, 25)))}
    )
    url = f"https://www.rijksmuseum.nl/api/en/collection?{params}"
    data = _fetch_json(url, timeout=timeout, http_get=http_get)
    objs = data.get("artObjects") or []
    if not isinstance(objs, list):
        return []

    out: list[dict[str, Any]] = []
    for obj in objs:
        if not isinstance(obj, dict):
            continue
        web_img = obj.get("webImage") or {}
        img_url = str(web_img.get("url") or "").strip()
        if not img_url:
            continue
        oid = str(obj.get("objectNumber") or obj.get("id") or hashlib.sha1(img_url.encode("utf-8")).hexdigest()[:12])
        out.append(
            _normalize_item(
                item_id=f"rijksmuseum:{oid}",
                title=str(obj.get("longTitle") or obj.get("title") or oid),
                source="rijksmuseum",
                image_url=img_url,
                page_url=str((obj.get("links") or {}).get("web") or ""),
                creator=str(obj.get("principalOrFirstMaker") or ""),
                date="",
                license_name="Public Domain / CC0 (Rijksmuseum)",
                width=_safe_int(web_img.get("width")),
                height=_safe_int(web_img.get("height")),
            )
        )
    return out


def _search_europeana(
    query: str, per_source: int, timeout: float, http_get: HttpGetFn | None, api_key: str
) -> list[dict[str, Any]]:
    params = urllib.parse.urlencode(
        {
            "wskey": api_key,
            "query": query,
            "media": "true",
            "reusability": "open",
            "rows": str(max(1, min(per_source * 2, 25))),
        }
    )
    url = f"https://api.europeana.eu/record/v2/search.json?{params}"
    data = _fetch_json(url, timeout=timeout, http_get=http_get)
    items = data.get("items") or []
    if not isinstance(items, list):
        return []

    out: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        shown = item.get("edmIsShownBy") or item.get("edmPreview") or []
        img_url = str(shown[0] if isinstance(shown, list) and shown else (shown if isinstance(shown, str) else "")).strip()
        if not img_url:
            continue
        titles = item.get("title") or []
        creators = item.get("dcCreator") or []
        years = item.get("year") or []
        rights = item.get("rights") or []
        eid = str(item.get("id") or hashlib.sha1(img_url.encode("utf-8")).hexdigest()[:12])
        out.append(
            _normalize_item(
                item_id=f"europeana:{eid.lstrip('/')}",
                title=str(titles[0] if isinstance(titles, list) and titles else eid),
                source="europeana",
                image_url=img_url,
                page_url=str(item.get("guid") or ""),
                creator=str(creators[0] if isinstance(creators, list) and creators else ""),
                date=str(years[0] if isinstance(years, list) and years else ""),
                license_name=str(rights[0] if isinstance(rights, list) and rights else "Public Domain / Open (Europeana)"),
                width=_safe_int(item.get("width")),
                height=_safe_int(item.get("height")),
            )
        )
    return out


def _search_nypl(
    query: str, per_source: int, timeout: float, http_get: HttpGetFn | None, api_token: str
) -> list[dict[str, Any]]:
    params = urllib.parse.urlencode(
        {"q": query, "publicDomainOnly": "true", "per_page": str(max(1, min(per_source * 2, 25)))}
    )
    url = f"https://api.repo.nypl.org/api/v2/items/search?{params}"
    headers = {"Authorization": f"Token token={api_token}"}
    data = _fetch_json(url, headers=headers, timeout=timeout, http_get=http_get)
    results = ((data.get("nyplAPI") or {}).get("response") or {}).get("result") or []
    if not isinstance(results, list):
        return []

    out: list[dict[str, Any]] = []
    for row in results:
        if not isinstance(row, dict):
            continue
        image_id = str(row.get("imageID") or "").strip()
        img_url = str(row.get("image_url") or (f"https://images.nypl.org/index.php?id={urllib.parse.quote(image_id)}&t=w" if image_id else "")).strip()
        if not img_url:
            continue
        uid = str(row.get("uuid") or image_id or hashlib.sha1(img_url.encode("utf-8")).hexdigest()[:12])
        out.append(
            _normalize_item(
                item_id=f"nypl:{uid}",
                title=str(row.get("title") or uid),
                source="nypl",
                image_url=img_url,
                page_url=str(row.get("itemLink") or ""),
                creator=str(row.get("creator") or ""),
                date=str(row.get("dateDigitized") or ""),
                license_name="Public Domain (NYPL Digital Collections)",
                width=_safe_int(row.get("width")),
                height=_safe_int(row.get("height")),
            )
        )
    return out


def list_sources() -> dict[str, Any]:
    """Return metadata and current availability for all 10 public-domain archive connectors."""
    entries: list[dict[str, Any]] = []
    keyless_count = 0
    for sid, meta in PUBLIC_DOMAIN_LIBRARIES.items():
        keyless = bool(meta["keyless"])
        env_var = meta.get("env_var")
        if keyless:
            keyless_count += 1
            available_now = True
        else:
            available_now = bool(env_var and os.environ.get(str(env_var), "").strip())
        entries.append(
            {
                "id": sid,
                "name": meta["name"],
                "endpoint": meta["endpoint"],
                "keyless": keyless,
                "env_var": env_var,
                "available_now": available_now,
                "license": meta["license"],
                "coverage": meta["coverage"],
                "docs_url": meta["docs_url"],
            }
        )
    return {
        "ok": True,
        "total": len(entries),
        "keyless_count": keyless_count,
        "sources": entries,
    }


def _resolve_source_list(sources: list[str] | tuple[str, ...] | str) -> list[str]:
    if isinstance(sources, str):
        token = sources.strip().lower()
        if not token or token == "keyless":
            return [sid for sid, m in PUBLIC_DOMAIN_LIBRARIES.items() if m["keyless"]]
        if token == "all":
            return list(PUBLIC_DOMAIN_LIBRARIES.keys())
        if token == "available":
            return [
                sid
                for sid, m in PUBLIC_DOMAIN_LIBRARIES.items()
                if m["keyless"] or bool(m.get("env_var") and os.environ.get(str(m["env_var"]), "").strip())
            ]
        raw_list = [p.strip().lower() for p in sources.split(",") if p.strip()]
    elif isinstance(sources, (list, tuple)):
        raw_list = [str(p).strip().lower() for p in sources if str(p).strip()]
    else:
        raise StudioError(
            "invalid_input",
            "sources must be 'keyless', 'all', 'available', a comma-separated string, or a list of source IDs.",
        )

    if not raw_list:
        raise StudioError("invalid_input", "At least one archive source must be selected.")

    resolved: list[str] = []
    for sid in raw_list:
        if sid not in PUBLIC_DOMAIN_LIBRARIES:
            raise StudioError(
                "invalid_input",
                f"Unknown public-domain archive source: '{sid}'.",
                hint=f"Valid sources: {', '.join(PUBLIC_DOMAIN_LIBRARIES.keys())}",
            )
        if sid not in resolved:
            resolved.append(sid)
    return resolved


def search_public_domain(
    query: str,
    sources: list[str] | str = "keyless",
    limit: int = 12,
    min_long_edge: int = 800,
    timeout: float = 12.0,
    http_get: HttpGetFn | None = None,
) -> dict[str, Any]:
    """Query one or more public-domain archives and return normalized image candidates."""
    if not isinstance(query, str) or not query.strip():
        raise StudioError("invalid_input", "query must be a non-empty string.")
    if limit < 1:
        raise StudioError("invalid_input", "limit must be >= 1.")
    if timeout <= 0:
        raise StudioError("invalid_input", "timeout must be > 0.")

    clean_query = query.strip()
    selected = _resolve_source_list(sources)
    per_source = max(2, (limit + len(selected) - 1) // len(selected) + 1)

    sources_queried: list[str] = []
    sources_skipped: list[dict[str, str]] = []
    buckets: list[list[dict[str, Any]]] = []

    for sid in selected:
        meta = PUBLIC_DOMAIN_LIBRARIES[sid]
        api_key = ""
        if not meta["keyless"]:
            env_var = str(meta.get("env_var") or "")
            api_key = os.environ.get(env_var, "").strip()
            if not api_key:
                sources_skipped.append({"source": sid, "reason": f"missing_env_var:{env_var}"})
                continue

        try:
            if sid == "wikimedia":
                raw_items = _search_wikimedia(clean_query, per_source, timeout, http_get)
            elif sid == "met":
                raw_items = _search_met(clean_query, per_source, timeout, http_get)
            elif sid == "loc":
                raw_items = _search_loc(clean_query, per_source, timeout, http_get)
            elif sid == "nasa":
                raw_items = _search_nasa(clean_query, per_source, timeout, http_get)
            elif sid == "internet_archive":
                raw_items = _search_internet_archive(clean_query, per_source, timeout, http_get)
            elif sid == "nga":
                raw_items = _search_nga(clean_query, per_source, timeout, http_get)
            elif sid == "smithsonian":
                raw_items = _search_smithsonian(clean_query, per_source, timeout, http_get, api_key)
            elif sid == "rijksmuseum":
                raw_items = _search_rijksmuseum(clean_query, per_source, timeout, http_get, api_key)
            elif sid == "europeana":
                raw_items = _search_europeana(clean_query, per_source, timeout, http_get, api_key)
            elif sid == "nypl":
                raw_items = _search_nypl(clean_query, per_source, timeout, http_get, api_key)
            else:
                continue
        except _ArchiveSourceSkipped as exc:
            sources_skipped.append({"source": sid, "reason": exc.reason})
            continue
        except Exception as exc:
            sources_skipped.append({"source": sid, "reason": f"error:{exc}"})
            continue

        sources_queried.append(sid)
        filtered = [it for it in raw_items if it.get("image_url") and _passes_min_edge(it, min_long_edge)]
        if filtered:
            buckets.append(filtered)

    # Round-robin interleave across sources and deduplicate by image_url
    merged: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    idx = 0
    while len(merged) < limit and buckets:
        progressed = False
        for bucket in buckets:
            if idx < len(bucket):
                progressed = True
                cand = bucket[idx]
                u = cand["image_url"]
                if u not in seen_urls:
                    seen_urls.add(u)
                    merged.append(cand)
                    if len(merged) >= limit:
                        break
        if not progressed:
            break
        idx += 1

    return {
        "ok": True,
        "query": clean_query,
        "sources_queried": sources_queried,
        "sources_skipped": sources_skipped,
        "count": len(merged),
        "items": merged,
    }


def _slugify(value: str, fallback: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", value.strip().lower()).strip("_")
    return (cleaned[:48] or fallback)


def fetch_plates(
    items: list[dict[str, Any]],
    out_dir: str,
    min_long_edge: int = 800,
    timeout: float = 15.0,
    dry_run: bool = False,
    http_get: HttpGetFn | None = None,
) -> dict[str, Any]:
    """Download public-domain plates, verify PIL integrity & resolution, and write manifest.json."""
    if not isinstance(items, list):
        raise StudioError("invalid_input", "items must be a list of archive candidate dicts.")
    if not isinstance(out_dir, str) or not out_dir.strip():
        raise StudioError("invalid_input", "out_dir must be a non-empty directory path.")

    abs_out = os.path.abspath(out_dir)
    manifest_path = os.path.join(abs_out, "manifest.json")
    getter = http_get or _default_http_get

    downloaded: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []

    if dry_run:
        for i, item in enumerate(items):
            if not isinstance(item, dict) or not str(item.get("image_url") or "").strip():
                skipped.append({"index": i, "reason": "missing_image_url"})
                continue
            src_name = str(item.get("source") or "archive")
            slug = _slugify(str(item.get("id") or item.get("title") or f"plate_{i:03d}"), f"plate_{i:03d}")
            fname = f"{i:03d}_{src_name}_{slug}.jpg"
            downloaded.append(
                {
                    "id": str(item.get("id") or f"plate_{i:03d}"),
                    "filename": fname,
                    "path": os.path.join(abs_out, fname),
                    "title": str(item.get("title") or fname),
                    "source": src_name,
                    "source_url": str(item.get("image_url") or "").strip(),
                    "page_url": str(item.get("page_url") or "").strip(),
                    "creator": str(item.get("creator") or "").strip(),
                    "date": str(item.get("date") or "").strip(),
                    "license": str(item.get("license") or ""),
                    "dims": {"width": item.get("width"), "height": item.get("height")},
                    "sha256": None,
                    "retrieved_at": None,
                }
            )
        return {
            "ok": True,
            "dry_run": True,
            "count": len(downloaded),
            "manifest_path": manifest_path,
            "downloaded": downloaded,
            "skipped": skipped,
        }

    os.makedirs(abs_out, exist_ok=True)
    headers = {"User-Agent": _DEFAULT_UA, "Accept": "image/*,*/*;q=0.8"}

    for i, item in enumerate(items):
        if not isinstance(item, dict):
            skipped.append({"index": i, "reason": "invalid_item"})
            continue
        url = str(item.get("image_url") or "").strip()
        if not url:
            skipped.append({"index": i, "id": item.get("id"), "reason": "missing_image_url"})
            continue
        try:
            raw = getter(url, headers, timeout)
        except _ArchiveSourceSkipped as exc:
            skipped.append({"index": i, "id": item.get("id"), "source_url": url, "reason": exc.reason})
            continue
        except urllib.error.HTTPError as exc:
            skipped.append({"index": i, "id": item.get("id"), "source_url": url, "reason": f"http_{exc.code}"})
            continue
        except Exception as exc:
            skipped.append({"index": i, "id": item.get("id"), "source_url": url, "reason": f"download_error:{exc}"})
            continue

        if _looks_like_captcha_html(raw):
            skipped.append({"index": i, "id": item.get("id"), "source_url": url, "reason": "blocked_or_captcha"})
            continue

        try:
            with Image.open(io.BytesIO(raw)) as img_probe:
                img_probe.load()
                w, h = img_probe.size
                fmt = (img_probe.format or "JPEG").upper()
                rgb_img = img_probe.convert("RGB")
        except Exception as exc:
            skipped.append({"index": i, "id": item.get("id"), "source_url": url, "reason": f"corrupt_image:{exc}"})
            continue

        if min_long_edge > 0 and max(w, h) < min_long_edge:
            skipped.append(
                {
                    "index": i,
                    "id": item.get("id"),
                    "source_url": url,
                    "dims": {"width": w, "height": h},
                    "reason": f"below_min_long_edge:{max(w, h)}<{min_long_edge}",
                }
            )
            continue

        src_name = str(item.get("source") or "archive")
        slug = _slugify(str(item.get("id") or item.get("title") or f"plate_{i:03d}"), f"plate_{i:03d}")
        if fmt == "PNG":
            ext = ".png"
            out_bytes = raw
        elif fmt == "WEBP":
            ext = ".webp"
            out_bytes = raw
        elif fmt == "JPEG":
            ext = ".jpg"
            out_bytes = raw
        else:
            ext = ".jpg"
            buf = io.BytesIO()
            rgb_img.save(buf, format="JPEG", quality=92)
            out_bytes = buf.getvalue()

        fname = f"{len(downloaded):03d}_{src_name}_{slug}{ext}"
        out_path = os.path.join(abs_out, fname)
        with open(out_path, "wb") as fh:
            fh.write(out_bytes)

        digest = hashlib.sha256(out_bytes).hexdigest()
        retrieved_at = datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        downloaded.append(
            {
                "id": str(item.get("id") or f"plate_{i:03d}"),
                "filename": fname,
                "path": out_path,
                "title": str(item.get("title") or fname),
                "source": src_name,
                "source_url": url,
                "page_url": str(item.get("page_url") or "").strip(),
                "creator": str(item.get("creator") or "").strip(),
                "date": str(item.get("date") or "").strip(),
                "license": str(item.get("license") or ""),
                "dims": {"width": w, "height": h},
                "sha256": digest,
                "bytes": len(out_bytes),
                "retrieved_at": retrieved_at,
            }
        )

    manifest_doc = {
        "schema": "visual-essay-studio.archives.manifest/v1",
        "generated_at": datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "min_long_edge": min_long_edge,
        "count": len(downloaded),
        "plates": downloaded,
        "skipped": skipped,
    }
    with open(manifest_path, "w", encoding="utf-8") as mf:
        json.dump(manifest_doc, mf, indent=2)

    return {
        "ok": True,
        "dry_run": False,
        "count": len(downloaded),
        "manifest_path": manifest_path,
        "downloaded": downloaded,
        "skipped": skipped,
    }
