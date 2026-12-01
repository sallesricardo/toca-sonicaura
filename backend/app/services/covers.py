"""Capas de álbum: extração das embutidas para o cache e capas externas.

`Album.capa_caminho` guarda o nome do arquivo no cache (COVERS_DIR) para capas
embutidas, ou o caminho absoluto para uma capa externa (cover.jpg, folder.jpg…).
"""
import base64
import hashlib
import os
from pathlib import Path
from typing import Optional, Tuple

import mutagen
from mutagen.flac import FLAC, Picture
from mutagen.id3 import ID3
from mutagen.mp4 import MP4, MP4Cover
from mutagen.wave import WAVE
from sqlalchemy.orm import Session

from app import models
from app.config import get_settings
from app.services.constants import UNKNOWN_ALBUM

EXTERNAL_NAMES = ("cover", "folder", "front", "album", "albumart")
EXTERNAL_EXTS = (".jpg", ".jpeg", ".png", ".webp")


def covers_dir() -> str:
    return os.path.abspath(get_settings().COVERS_DIR)


def sniff_image(data: bytes) -> Optional[str]:
    return _sniff(data)


def _sniff(data: bytes) -> Optional[str]:
    if data[:3] == b"\xff\xd8\xff":
        return "jpg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def read_embedded_cover(path: str) -> Optional[Tuple[bytes, str]]:
    """(bytes, extensão) da capa embutida no arquivo, ou None."""
    ext = Path(path).suffix.lower()
    data: Optional[bytes] = None
    try:
        if ext in (".mp3", ".wav"):
            tags = WAVE(path).tags if ext == ".wav" else ID3(path)
            pics = tags.getall("APIC") if tags is not None else []
            pics.sort(key=lambda p: p.type != 3)  # capa frontal primeiro
            data = pics[0].data if pics else None
        elif ext == ".flac":
            pics = FLAC(path).pictures
            pics = sorted(pics, key=lambda p: p.type != 3)
            data = pics[0].data if pics else None
        elif ext == ".m4a":
            covr = (MP4(path).tags or {}).get("covr")
            data = bytes(covr[0]) if covr else None
        elif ext == ".ogg":
            audio = mutagen.File(path)
            raw = (audio.tags or {}).get("metadata_block_picture") if audio else None
            data = Picture(base64.b64decode(raw[0])).data if raw else None
    except Exception:
        return None
    if not data:
        return None
    kind = _sniff(data)
    return (data, kind) if kind else None


def save_cover_bytes(data: bytes, ext: str) -> str:
    """Grava no cache (nome = SHA-1 do conteúdo, então capas iguais são deduplicadas)."""
    name = f"{hashlib.sha1(data).hexdigest()}.{ext}"
    directory = covers_dir()
    os.makedirs(directory, exist_ok=True)
    dest = os.path.join(directory, name)
    if not os.path.exists(dest):
        tmp = f"{dest}.tmp"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, dest)
    return name


def find_external_cover(directory: str) -> Optional[str]:
    """Caminho absoluto de cover/folder/front.jpg|png|webp na pasta (sem diferenciar maiúsculas)."""
    try:
        entries = {e.lower(): e for e in os.listdir(directory)}
    except OSError:
        return None
    for name in EXTERNAL_NAMES:
        for ext in EXTERNAL_EXTS:
            real = entries.get(name + ext)
            if real and os.path.isfile(os.path.join(directory, real)):
                return os.path.abspath(os.path.join(directory, real))
    return None


def resolve_cover_path(album: models.Album) -> Optional[str]:
    if not album.capa_caminho:
        return None
    path = (
        album.capa_caminho
        if os.path.isabs(album.capa_caminho)
        else os.path.join(covers_dir(), album.capa_caminho)
    )
    return path if os.path.isfile(path) else None


def ensure_album_cover(db: Session, album: models.Album, audio_path: str) -> bool:
    """Procura a capa do álbum (embutida primeiro, depois externa). Nunca levanta erro."""
    album.capa_verificada = True
    if album.titulo == UNKNOWN_ALBUM:
        return False  # o "álbum desconhecido" mistura faixas sem relação
    try:
        found = read_embedded_cover(audio_path)
        if found:
            album.capa_caminho = save_cover_bytes(*found)
        else:
            external = find_external_cover(os.path.dirname(audio_path))
            if external:
                album.capa_caminho = external
    except Exception:
        pass
    return bool(album.capa_caminho)
