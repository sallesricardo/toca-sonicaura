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


def _http_get(url: str, accept: str, max_bytes: int, data: Optional[bytes] = None) -> bytes:
    """Uma requisição respeitando o intervalo mínimo entre chamadas (compartilhado pelo processo)."""
    global _last_request
    contact = get_settings().MUSICBRAINZ_CONTACT.strip()
    headers = {"User-Agent": f"TocaSonicAura/1.0 ( {contact} )", "Accept": accept}
    if data is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request(url, data=data, headers=headers)
    with _lock:
        wait = MIN_INTERVAL - (time.monotonic() - _last_request)
        if wait > 0:
            time.sleep(wait)
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 (URLs vêm da configuração)
                body = resp.read(max_bytes + 1)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise NotFound("Não encontrado no serviço externo.")
            raise Unavailable(f"O serviço externo respondeu {e.code}. Tente de novo em instantes.")
        except (urllib.error.URLError, TimeoutError, OSError):
            raise Unavailable("Não foi possível falar com o serviço externo. Tente de novo em instantes.")
        finally:
            _last_request = time.monotonic()
    if len(body) > max_bytes:
        raise Unavailable("Resposta grande demais do serviço externo.")
    return body


def _get_json(url: str, data: Optional[bytes] = None) -> Any:
    try:
        return json.loads(_http_get(url, "application/json", 2_000_000, data))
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


# --- AcoustID: identificação pela impressão sonora -----------------------------------------------------


def acoustid_enabled() -> bool:
    cfg = get_settings()
    return bool(cfg.MUSICBRAINZ_ENABLED and cfg.ACOUSTID_API_KEY.strip())


def parse_acoustid(payload: Any, album: Optional[str]) -> List[Dict[str, Any]]:
    """Resposta do AcoustID -> candidatos no mesmo formato da busca por texto (sem gênero)."""
    best: Dict[str, Dict[str, Any]] = {}
    results = payload.get("results") if isinstance(payload, dict) else None
    for res in results or []:
        if not isinstance(res, dict):
            continue
        score = float(res.get("score") or 0)
        for rec in res.get("recordings") or []:
            if not isinstance(rec, dict) or not rec.get("id") or (rec["id"] in best and best[rec["id"]]["score"] >= round(score * 100)):
                continue
            releases: List[Dict[str, Any]] = []
            for group in rec.get("releasegroups") or []:
                releases += [r for r in (group or {}).get("releases") or [] if isinstance(r, dict)]
            rel = _pick_release(releases, album)
            track_no = None
            if rel:
                for medium in rel.get("mediums") or []:
                    for t in (medium or {}).get("tracks") or []:
                        track_no = _int((t or {}).get("position"))
                        break
                    break
            duration = rec.get("duration")
            best[rec["id"]] = {
                "recording_id": rec["id"],
                "release_id": rel.get("id") if rel else None,
                "score": round(score * 100),
                "titulo": rec.get("title"),
                "artista": _artist(rec.get("artists")),
                "album": rel.get("title") if rel else None,
                "ano": _int(((rel or {}).get("date") or {}).get("year")),
                "numero_faixa": track_no,
                "genero": None,
                "duracao_segundos": float(duration) if isinstance(duration, (int, float)) else None,
            }
    return sorted(best.values(), key=lambda c: -c["score"])[:LIMIT]


def identify_by_fingerprint(fingerprint: str, duration: int, album: Optional[str]) -> List[Dict[str, Any]]:
    """Candidatos pelo AcoustID para uma impressão sonora (fpcalc) e a duração em segundos."""
    _require_enabled()
    cfg = get_settings()
    if not cfg.ACOUSTID_API_KEY.strip():
        raise Unavailable("Informe a chave do AcoustID em ACOUSTID_API_KEY.")
    if duration < 1:
        raise Invalid("A faixa não tem duração conhecida para a identificação.")
    key = f"acoustid|{duration}|{hash(fingerprint)}|{normalize(album or '')}"
    hit = _cached(key)
    if hit is not None:
        return hit
    body = urllib.parse.urlencode({
        "client": cfg.ACOUSTID_API_KEY.strip(), "format": "json", "duration": duration, "fingerprint": fingerprint,
        "meta": "recordings releasegroups releases tracks",
    }).encode()
    payload = _get_json(cfg.ACOUSTID_URL, body)
    if isinstance(payload, dict) and payload.get("status") == "error":
        raise Unavailable("O AcoustID recusou a consulta (confira ACOUSTID_API_KEY).")
    candidates = parse_acoustid(payload, album)
    if len(_cache) >= CACHE_MAX:
        _cache.clear()
    _cache[key] = (time.monotonic(), candidates)
    return candidates
