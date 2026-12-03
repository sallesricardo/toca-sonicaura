"""Sugestões de metadados e capas pelo MusicBrainz / Cover Art Archive (serviços abertos e gratuitos).

Regras do MusicBrainz: identificar o app no `User-Agent` (com um contato) e no máximo ~1 requisição por
segundo. Nada é aplicado aqui: só se busca e se devolvem candidatos; quem decide é o administrador."""
import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

from app.config import get_settings
from app.services.covers import sniff_image
from app.services.errors import Invalid, NotFound, Unavailable
from app.services.text import normalize

MIN_INTERVAL = 1.1  # segundos entre requisições (limite do MusicBrainz: 1 por segundo)
TIMEOUT = 10
MAX_COVER_BYTES = 5 * 1024 * 1024
CACHE_TTL = 24 * 3600
CACHE_MAX = 500
LIMIT = 8

_lock = threading.Lock()
_last_request = 0.0
_cache: Dict[str, Tuple[float, Any]] = {}
_UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)


def _require_enabled() -> None:
    cfg = get_settings()
    if not cfg.MUSICBRAINZ_ENABLED:
        raise Unavailable("O MusicBrainz está desligado (MUSICBRAINZ_ENABLED).")
    if not cfg.MUSICBRAINZ_CONTACT.strip():
        raise Unavailable("Informe um contato (e-mail ou site) em MUSICBRAINZ_CONTACT: o MusicBrainz exige.")


def _http_get(url: str, accept: str, max_bytes: int) -> bytes:
    """Uma requisição respeitando o intervalo mínimo entre chamadas (compartilhado pelo processo)."""
    global _last_request
    contact = get_settings().MUSICBRAINZ_CONTACT.strip()
    req = urllib.request.Request(url, headers={"User-Agent": f"TocaSonicAura/1.0 ( {contact} )", "Accept": accept})
    with _lock:
        wait = MIN_INTERVAL - (time.monotonic() - _last_request)
        if wait > 0:
            time.sleep(wait)
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 (URLs vêm da configuração)
                data = resp.read(max_bytes + 1)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise NotFound("Não encontrado no serviço externo.")
            raise Unavailable(f"O serviço externo respondeu {e.code}. Tente de novo em instantes.")
        except (urllib.error.URLError, TimeoutError, OSError):
            raise Unavailable("Não foi possível falar com o serviço externo. Tente de novo em instantes.")
        finally:
            _last_request = time.monotonic()
    if len(data) > max_bytes:
        raise Unavailable("Resposta grande demais do serviço externo.")
    return data


def _get_json(url: str) -> Any:
    try:
        return json.loads(_http_get(url, "application/json", 2_000_000))
    except ValueError:
        raise Unavailable("Resposta inválida do serviço externo.")


def _get_image(url: str) -> bytes:
    return _http_get(url, "image/*", MAX_COVER_BYTES)


def _escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _query(titulo: str, artista: Optional[str], album: Optional[str]) -> str:
    q = f'recording:"{_escape(titulo)}"'
    if artista:
        q += f' AND artist:"{_escape(artista)}"'
    if album:
        q += f' AND release:"{_escape(album)}"'
    return q


def _artist(credit: Any) -> Optional[str]:
    if not isinstance(credit, list):
        return None
    text = "".join(f"{c.get('name') or (c.get('artist') or {}).get('name') or ''}{c.get('joinphrase') or ''}" for c in credit if isinstance(c, dict))
    return text.strip() or None


def _int(value: Any) -> Optional[int]:
    m = re.match(r"\s*(\d+)", str(value or ""))
    return int(m.group(1)) if m else None


def _pick_release(releases: List[Dict[str, Any]], album: Optional[str]) -> Optional[Dict[str, Any]]:
    if not releases:
        return None
    if album:
        wanted = normalize(album)
        for r in releases:
            if normalize(r.get("title") or "") == wanted:
                return r
    for r in releases:
        if (r.get("status") or "").lower() == "official":
            return r
    return releases[0]


def parse_candidates(payload: Any, album: Optional[str]) -> List[Dict[str, Any]]:
    """Recordings do MusicBrainz -> candidatos simples (um por gravação, com o lançamento mais adequado)."""
    out: List[Dict[str, Any]] = []
    for rec in (payload or {}).get("recordings", []) if isinstance(payload, dict) else []:
        if not isinstance(rec, dict) or not rec.get("id"):
            continue
        rel = _pick_release([r for r in rec.get("releases") or [] if isinstance(r, dict)], album)
        tags = sorted((t for t in rec.get("tags") or [] if isinstance(t, dict) and t.get("name")), key=lambda t: -(t.get("count") or 0))
        track_no = None
        if rel:
            for m in rel.get("media") or []:
                for t in (m or {}).get("track") or []:
                    track_no = _int((t or {}).get("number"))
                    break
                break
        length = rec.get("length")
        out.append({
            "recording_id": rec["id"],
            "release_id": rel.get("id") if rel else None,
            "score": int(rec.get("score") or 0),
            "titulo": rec.get("title"),
            "artista": _artist(rec.get("artist-credit")),
            "album": rel.get("title") if rel else None,
            "ano": _int((rel or {}).get("date")),
            "numero_faixa": track_no,
            "genero": tags[0]["name"].title() if tags else None,
            "duracao_segundos": round(length / 1000, 1) if isinstance(length, (int, float)) else None,
        })
    return out[:LIMIT]


def _cached(key: str) -> Optional[Any]:
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < CACHE_TTL:
        return hit[1]
    _cache.pop(key, None)
    return None


def search_track(titulo: str, artista: Optional[str], album: Optional[str]) -> List[Dict[str, Any]]:
    """Candidatos para uma faixa. Se com o álbum não vier nada, tenta de novo sem ele."""
    _require_enabled()
    if not titulo.strip():
        raise Invalid("A faixa precisa de um título para a busca.")
    key = f"search|{normalize(titulo)}|{normalize(artista or '')}|{normalize(album or '')}"
    hit = _cached(key)
    if hit is not None:
        return hit
    base = get_settings().MUSICBRAINZ_URL.rstrip("/")
    candidates: List[Dict[str, Any]] = []
    for alb in ([album, None] if album else [None]):
        url = f"{base}/recording?" + urllib.parse.urlencode({"query": _query(titulo, artista, alb), "fmt": "json", "limit": LIMIT})
        candidates = parse_candidates(_get_json(url), album)
        if candidates:
            break
    if len(_cache) >= CACHE_MAX:
        _cache.clear()
    _cache[key] = (time.monotonic(), candidates)
    return candidates


def fetch_cover(release_id: str) -> Tuple[bytes, str]:
    """Capa frontal do lançamento no Cover Art Archive. Devolve (bytes, extensão)."""
    _require_enabled()
    if not _UUID.match(release_id or ""):
        raise Invalid("Identificador de lançamento inválido.")
    url = f"{get_settings().COVERART_URL.rstrip('/')}/release/{release_id}/front-500"
    data = _get_image(url)
    ext = sniff_image(data)
    if not ext:
        raise Invalid("O serviço não devolveu uma imagem válida.")
    return data, ext
