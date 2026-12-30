"""Recolector multi-fuente: YouTube RSS nativo, blogs globales de IA y portales Perú/Latam."""

import email.utils
import hashlib
import html
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, List, Tuple

from collector.sources import AISource, CURATED_SOURCES

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

ATOM_NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "yt": "http://www.youtube.com/xml/schemas/2015",
    "media": "http://search.yahoo.com/mrss/",
}

GOOGLE_NEWS_PERU_LATAM_QUERY = (
    '("inteligencia artificial" OR "IA generativa" OR "agentes de IA") '
    '(empresa OR banco OR minería OR retail OR salud OR educación OR "caso de uso" OR automatización) '
    '(site:gestion.pe OR site:elcomercio.pe OR site:forbes.pe OR site:andina.pe OR site:semanaeconomica.com OR site:iproup.com)'
)


@dataclass
class RawUseCase:
    uid: str
    title: str
    url: str
    description: str
    published_at: str
    source: AISource
    source_display: str
    thumbnail_url: str = ""
    youtube_id: str = ""


def _clean_text(raw: str | None) -> str:
    if not raw:
        return ""
    txt = html.unescape(raw)
    txt = re.sub(r"<script[^>]*>.*?</script>", " ", txt, flags=re.S | re.I)
    txt = re.sub(r"<style[^>]*>.*?</style>", " ", txt, flags=re.S | re.I)
    txt = re.sub(r"<[^>]+>", " ", txt)
    return re.sub(r"\s+", " ", txt).strip()


def _parse_date(raw: str | None) -> str:
    if not raw:
        return datetime.now(timezone.utc).isoformat()
    raw = raw.strip()
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    except Exception:
        pass
    try:
        dt = email.utils.parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    except Exception:
        return datetime.now(timezone.utc).isoformat()


def _fetch_xml(url: str, timeout: int = 10) -> ET.Element:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return ET.fromstring(resp.read())


def _parse_youtube_feed(src: AISource, max_items: int = 12) -> List[RawUseCase]:
    root = _fetch_xml(src.feed_url)
    items: List[RawUseCase] = []
    for entry in root.findall("atom:entry", ATOM_NS)[:max_items]:
        title = _clean_text(entry.findtext("atom:title", default="", namespaces=ATOM_NS))
        vid = (entry.findtext("yt:videoId", default="", namespaces=ATOM_NS) or "").strip()
        link_el = entry.find("atom:link", ATOM_NS)
        url = (link_el.attrib.get("href") if link_el is not None else "") or (
            f"https://www.youtube.com/watch?v={vid}" if vid else ""
        )
        pub = _parse_date(entry.findtext("atom:published", default="", namespaces=ATOM_NS))

        group = entry.find("media:group", ATOM_NS)
        desc = ""
        thumb = ""
        if group is not None:
            desc = _clean_text(group.findtext("media:description", default="", namespaces=ATOM_NS))
            thumb_el = group.find("media:thumbnail", ATOM_NS)
            if thumb_el is not None:
                thumb = thumb_el.attrib.get("url", "")
        if not thumb and vid:
            thumb = f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"

        if not title or not url:
            continue
        uid = hashlib.sha256(f"{src.id}|{vid or url}".encode("utf-8")).hexdigest()[:20]
        items.append(
            RawUseCase(
                uid=uid,
                title=title,
                url=url,
                description=desc[:900],
                published_at=pub,
                source=src,
                source_display=src.name,
                thumbnail_url=thumb,
                youtube_id=vid,
            )
        )
    return items


def _parse_rss_or_atom(src: AISource, url: str, max_items: int = 25) -> List[RawUseCase]:
    root = _fetch_xml(url)
    items: List[RawUseCase] = []

    rss_items = root.findall(".//item")
    if rss_items:
        for it in rss_items[:max_items]:
            title = _clean_text(it.findtext("title"))
            link = (it.findtext("link") or "").strip()
            desc = _clean_text(it.findtext("description"))
            pub = _parse_date(it.findtext("pubDate"))
            src_el = it.find("source")
            src_name = (src_el.text or "").strip() if src_el is not None and src_el.text else src.name
            if not title or not link:
                continue
            uid = hashlib.sha256(f"{src.id}|{title.lower()}".encode("utf-8")).hexdigest()[:20]
            items.append(
                RawUseCase(
                    uid=uid,
                    title=title,
                    url=link,
                    description=desc[:900],
                    published_at=pub,
                    source=src,
                    source_display=src_name,
                )
            )
        return items

    # Atom fallback (ej. Simon Willison)
    for entry in root.findall("atom:entry", ATOM_NS)[:max_items]:
        title = _clean_text(entry.findtext("atom:title", default="", namespaces=ATOM_NS))
        link_el = entry.find("atom:link[@rel='alternate']", ATOM_NS) or entry.find("atom:link", ATOM_NS)
        link = link_el.attrib.get("href", "").strip() if link_el is not None else ""
        desc = _clean_text(
            entry.findtext("atom:summary", default="", namespaces=ATOM_NS)
            or entry.findtext("atom:content", default="", namespaces=ATOM_NS)
        )
        pub = _parse_date(
            entry.findtext("atom:updated", default="", namespaces=ATOM_NS)
            or entry.findtext("atom:published", default="", namespaces=ATOM_NS)
        )
        if not title or not link:
            continue
        uid = hashlib.sha256(f"{src.id}|{link}".encode("utf-8")).hexdigest()[:20]
        items.append(
            RawUseCase(
                uid=uid,
                title=title,
                url=link,
                description=desc[:900],
                published_at=pub,
                source=src,
                source_display=src.name,
            )
        )
    return items


def fetch_all_ai_use_cases(days_back: int = 21) -> Tuple[List[RawUseCase], List[str]]:
    """Recolecta casos de uso recientes desde YouTube, blogs globales y medios Perú/Latam."""
    by_uid: Dict[str, RawUseCase] = {}
    errors: List[str] = []

    for src in CURATED_SOURCES:
        try:
            if src.kind == "youtube":
                batch = _parse_youtube_feed(src, max_items=10)
            elif src.feed_url == "google_news_peru_latam":
                params = urllib.parse.urlencode({
                    "q": f"{GOOGLE_NEWS_PERU_LATAM_QUERY} when:{days_back}d",
                    "hl": "es-419",
                    "gl": "PE",
                    "ceid": "PE:es-419",
                })
                gnews_url = f"https://news.google.com/rss/search?{params}"
                batch = _parse_rss_or_atom(src, gnews_url, max_items=35)
            else:
                batch = _parse_rss_or_atom(src, src.feed_url, max_items=22)

            for item in batch:
                by_uid[item.uid] = item
        except Exception as exc:
            errors.append(f"{src.name}: {exc}")

    collected = list(by_uid.values())
    collected.sort(key=lambda x: x.published_at, reverse=True)
    return collected, errors
