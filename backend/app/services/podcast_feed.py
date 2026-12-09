"""Leitura de feeds de podcast (RSS/Atom) e sua busca na rede, com validação condicional (ETag)."""
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from html import unescape
from typing import List, Optional, Tuple

import feedparser
import httpx2 as httpx

from app.services import safe_http
from app.services.errors import Invalid, Unavailable

MAX_FEED_BYTES = 10 * 1024 * 1024
MAX_IMAGE_BYTES = 3 * 1024 * 1024
AUDIO_EXTENSIONS = ("mp3", "m4a", "ogg", "flac", "wav")
# tipo MIME (ou parte dele) -> extensão que o resto do app sabe tocar
_MIME_EXT = (
    ("mpeg", "mp3"), ("mp3", "mp3"), ("mp4", "m4a"), ("m4a", "m4a"), ("aac", "m4a"),
    ("ogg", "ogg"), ("opus", "ogg"), ("flac", "flac"), ("wav", "wav"),
)


@dataclass
class FeedEpisode:
    guid: str
    titulo: str
    audio_url: str
    audio_tipo: Optional[str] = None
    descricao: Optional[str] = None
    publicado_em: Optional[datetime] = None
    duracao_segundos: Optional[float] = None


@dataclass
class ParsedFeed:
    titulo: str
    autor: Optional[str] = None
    descricao: Optional[str] = None
    site: Optional[str] = None
    imagem_url: Optional[str] = None
    episodios: List[FeedEpisode] = field(default_factory=list)  # do mais novo para o mais antigo


def extension_for(mime: Optional[str], url: str) -> Optional[str]:
    """Extensão de áudio suportada a partir do tipo declarado ou do fim da URL; None se não der para saber."""
    path = url.split("?", 1)[0].split("#", 1)[0].lower()
    tail = path.rsplit(".", 1)[-1] if "." in path.rsplit("/", 1)[-1] else ""
    if tail in AUDIO_EXTENSIONS:
        return tail
    mime = (mime or "").split(";")[0].strip().lower()
    for needle, ext in _MIME_EXT:
        if mime.startswith("audio/") and needle in mime:
            return ext
    return None


def _text(value: Optional[str], limit: int) -> Optional[str]:
    if not value:
        return None
    plain = re.sub(r"<[^>]+>", " ", value)
    plain = re.sub(r"\s+", " ", unescape(plain)).strip()
    return plain[:limit] or None


def _duration(raw) -> Optional[float]:
    """`itunes:duration`: segundos ("1830") ou [HH:]MM:SS."""
    if not raw:
        return None
    try:
        parts = [float(p) for p in str(raw).strip().split(":")]
    except ValueError:
        return None
    if not 1 <= len(parts) <= 3:
        return None
    total = 0.0
    for p in parts:
        total = total * 60 + p
    return total or None


def _date(entry) -> Optional[datetime]:
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if not parsed:
        return None
    try:
        return datetime(*parsed[:6], tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def parse_feed(content: bytes) -> ParsedFeed:
    data = feedparser.parse(content)
    feed = data.get("feed", {})
    titulo = _text(feed.get("title"), 255)
    if not titulo and not data.get("entries"):
        raise Invalid("Isso não parece um feed de podcast (RSS ou Atom).")

    image = feed.get("image") or {}
    parsed = ParsedFeed(
        titulo=titulo or "Podcast sem título",
        autor=_text(feed.get("author") or feed.get("itunes_author"), 255),
        descricao=_text(feed.get("subtitle") or feed.get("summary"), 4000),
        site=(feed.get("link") or None) and feed.get("link")[:1000],
        imagem_url=(image.get("href") or image.get("url") or None),
    )
    seen = set()
    for entry in data.get("entries", []):
        enclosure = None
        for link in entry.get("enclosures", []) or entry.get("links", []):
            href = link.get("href")
            if not href or (link.get("rel") not in (None, "enclosure")):
                continue
            if extension_for(link.get("type"), href):
                enclosure = link
                break
        if enclosure is None:
            continue  # item sem áudio (ou num formato que não tocamos)
        guid = (entry.get("id") or enclosure["href"])[:1000]
        if guid in seen:
            continue
        seen.add(guid)
        parsed.episodios.append(
            FeedEpisode(
                guid=guid,
                titulo=_text(entry.get("title"), 500) or "Sem título",
                audio_url=enclosure["href"][:2000],
                audio_tipo=(enclosure.get("type") or None) and enclosure["type"][:100],
                descricao=_text(entry.get("summary") or entry.get("subtitle"), 4000),
                publicado_em=_date(entry),
                duracao_segundos=_duration(entry.get("itunes_duration")),
            )
        )
    # mais novo primeiro (sem data vai para o fim, mantendo a ordem do feed)
    parsed.episodios.sort(key=lambda e: e.publicado_em or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
    return parsed


def _network_error(exc: Exception) -> Exception:
    if isinstance(exc, safe_http.TooLarge):
        return Invalid("O feed é grande demais.")
    if isinstance(exc, httpx.HTTPError):
        return Unavailable(f"Não consegui acessar o feed ({type(exc).__name__}).")
    return exc


def fetch_feed(
    url: str, etag: Optional[str] = None, last_modified: Optional[str] = None
) -> Tuple[Optional[ParsedFeed], Optional[str], Optional[str]]:
    """Baixa e lê o feed. Devolve `(feed, etag, last_modified)`; `feed` é None se nada mudou (HTTP 304)."""
    headers = {"Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml;q=0.9, */*;q=0.5"}
    if etag:
        headers["If-None-Match"] = etag
    if last_modified:
        headers["If-Modified-Since"] = last_modified
    try:
        with safe_http.open_stream(url, headers=headers) as response:
            if response.status_code == 304:
                return None, etag, last_modified
            if response.status_code != 200:
                raise Unavailable(f"O feed respondeu HTTP {response.status_code}.")
            body = safe_http.read_limited(response, MAX_FEED_BYTES)
            new_etag = response.headers.get("etag")
            new_modified = response.headers.get("last-modified")
    except (httpx.HTTPError, safe_http.TooLarge) as exc:
        raise _network_error(exc)
    return parse_feed(body), new_etag, new_modified


def fetch_image(url: str) -> Optional[bytes]:
    """Imagem do podcast (até 3 MB); None se falhar (a capa é um extra, nunca um erro)."""
    try:
        with safe_http.open_stream(url) as response:
            if response.status_code != 200:
                return None
            return safe_http.read_limited(response, MAX_IMAGE_BYTES)
    except (httpx.HTTPError, safe_http.TooLarge, Invalid):
        return None
