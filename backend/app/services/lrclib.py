"""Letras pelo LRCLIB (https://lrclib.net): aberto, sem chave. Só busca; guardar é com a rota."""
import urllib.parse
from typing import Any, Dict, Optional

from app.config import get_settings
from app.services.errors import Invalid, NotFound, Unavailable
from app.services.musicbrainz import _get_json as get_json

DURATION_TOLERANCE = 3.0  # segundos: acima disso não é a mesma gravação


def enabled() -> bool:
    cfg = get_settings()
    return bool(cfg.LRCLIB_ENABLED and cfg.MUSICBRAINZ_CONTACT.strip())


def _clean(d: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(d, dict):
        return None
    plain, synced = (d.get("plainLyrics") or "").strip() or None, (d.get("syncedLyrics") or "").strip() or None
    instrumental = bool(d.get("instrumental"))
    if not (plain or synced or instrumental):
        return None
    return {"plain": plain, "synced": synced, "instrumental": instrumental}


def find_lyrics(titulo: str, artista: Optional[str], album: Optional[str], duracao: Optional[float]) -> Optional[Dict[str, Any]]:
    """Letra da faixa (`plain`, `synced`, `instrumental`) ou None se o LRCLIB não tiver."""
    cfg = get_settings()
    if not cfg.LRCLIB_ENABLED:
        raise Unavailable("As letras estão desligadas (LRCLIB_ENABLED).")
    if not cfg.MUSICBRAINZ_CONTACT.strip():
        raise Unavailable("Informe um contato em MUSICBRAINZ_CONTACT: o serviço pede que o app se identifique.")
    if not titulo.strip():
        raise Invalid("A faixa precisa de um título para a busca.")
    base = cfg.LRCLIB_URL.rstrip("/")
    if artista and duracao:  # correspondência exata (título + artista + álbum + duração)
        params = {"track_name": titulo, "artist_name": artista, "album_name": album or "", "duration": int(round(duracao))}
        try:
            found = _clean(get_json(f"{base}/get?" + urllib.parse.urlencode(params)))
            if found:
                return found
        except NotFound:
            pass
    params = {"track_name": titulo}
    if artista:
        params["artist_name"] = artista
    try:
        results = get_json(f"{base}/search?" + urllib.parse.urlencode(params))
    except NotFound:
        return None
    for item in results if isinstance(results, list) else []:
        d = item.get("duration") if isinstance(item, dict) else None
        if duracao and isinstance(d, (int, float)) and abs(d - duracao) > DURATION_TOLERANCE:
            continue
        found = _clean(item)
        if found:
            return found
    return None
