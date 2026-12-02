"""Licença e origem declaradas dentro do arquivo de áudio (copyright, URL da licença, URL de origem).

O scan guarda o que o arquivo diz em `tracks.licenca_arquivo`. Só preenche `licenca_id` quando a faixa
ainda não tem licença e o arquivo traz o link de uma licença cadastrada; nunca sobrescreve a escolha
do administrador (a divergência aparece em "Informações")."""
import re
from typing import Any, Dict, Iterable, List, Optional

import mutagen

MAX_TEXT = 2000
_URL = re.compile(r"https?://[^\s<>\"']+", re.I)
_CC = re.compile(r"creativecommons\.org/(licenses|publicdomain)/([a-z0-9-]+)/([0-9.]+)", re.I)


def license_key(value: Optional[str]) -> Optional[str]:
    """Identifica uma licença pelo link, ignorando http/https, www, idioma (`deed.pt-br`) e barra final.

    Creative Commons vira `cc:licenses/by/4.0`; outros links viram `host/caminho`. Aceita um texto
    qualquer e usa o primeiro link que encontrar."""
    if not value:
        return None
    m = _CC.search(value)
    if m:
        return f"cc:{m.group(1).lower()}/{m.group(2).lower()}/{m.group(3)}"
    u = _URL.search(value)
    if not u:
        return None
    url = re.sub(r"^https?://(www\.)?", "", u.group(0).rstrip(".,;)"), flags=re.I).lower()
    return url.rstrip("/") or None


def _texts(value: Any) -> List[str]:
    """Textos de um valor de tag do mutagen (lista, frame ID3, bytes, MP4FreeForm…)."""
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        out: List[str] = []
        for v in value:
            out += _texts(v)
        return out
    if hasattr(value, "text"):
        return _texts(value.text)
    if isinstance(value, bytes):
        return [value.decode("utf-8", "ignore").strip()]
    return [str(value).strip()]


def _join(parts: Iterable[str]) -> Optional[str]:
    seen: List[str] = []
    for p in parts:
        p = " ".join(p.split())
        if p and p not in seen:
            seen.append(p)
    return " · ".join(seen)[:MAX_TEXT] or None


def _http(value: Optional[str]) -> Optional[str]:
    return value if value and value.lower().startswith(("http://", "https://")) else None


def read_license_info(path: str) -> Dict[str, Optional[str]]:
    """`{"licenca_arquivo": texto ou None, "origem_url": link ou None}` lido das tags do arquivo.

    ID3 (MP3/WAV): TCOP, WCOP, TXXX:LICENSE e WOAF/WOAS (origem). Vorbis (FLAC/Ogg): COPYRIGHT, LICENSE,
    LICENSE_URL (e WEBSITE como origem). MP4/M4A: ©cprt e o item livre LICENSE. Nunca levanta erro."""
    result: Dict[str, Optional[str]] = {"licenca_arquivo": None, "origem_url": None}
    try:
        audio = mutagen.File(path)
        tags = getattr(audio, "tags", None)
        if not tags:
            return result
        parts: List[str] = []
        origin: List[str] = []
        if hasattr(tags, "getall"):  # ID3
            for fid in ("TCOP", "WCOP"):
                for f in tags.getall(fid):
                    parts += _texts(f.url if fid == "WCOP" else f)
            for f in tags.getall("TXXX"):
                if str(getattr(f, "desc", "")).lower() in ("license", "licence", "license_url", "copyright url"):
                    parts += _texts(f)
            for fid in ("WOAF", "WOAS"):
                for f in tags.getall(fid):
                    origin += _texts(f.url)
        else:
            def get(key: str) -> List[str]:
                try:
                    return _texts(tags.get(key))
                except Exception:
                    return []

            for key in ("copyright", "license", "licence", "license_url", "licenseurl", "©cprt", "cprt",
                        "----:com.apple.iTunes:LICENSE"):
                parts += get(key)
            origin += get("website") + get("source")
        result["licenca_arquivo"] = _join(parts)
        result["origem_url"] = next((u for u in map(_http, origin) if u), None)
    except Exception:
        pass
    return result


def match_license(text: Optional[str], licenses: Iterable[Any]) -> Optional[Any]:
    """A licença cadastrada cujo link bate com o do texto do arquivo (ou None)."""
    key = license_key(text)
    if not key:
        return None
    for lic in licenses:
        if license_key(lic.url) == key:
            return lic
    return None


def file_license_status(text: Optional[str], track_license: Optional[Any], licenses: Iterable[Any]) -> Optional[Dict[str, Any]]:
    """Resumo do que o arquivo declara, comparado com a licença da faixa (para o diálogo Informações).

    `situacao`: `igual` (mesma licença), `diferente` (o arquivo cita outra licença reconhecível; a da
    faixa foi mantida) ou `informativa` (só texto de copyright, ou a licença da faixa ainda não existe)."""
    if not text:
        return None
    matched = match_license(text, licenses)
    key = license_key(text)
    if track_license is not None and key:
        same = license_key(track_license.url) == key
        situacao = "igual" if same else "diferente"
    else:
        situacao = "informativa"
    return {"texto": text, "licenca_codigo": matched.codigo if matched else None, "situacao": situacao}
