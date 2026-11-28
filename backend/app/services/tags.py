"""Gravação de tags nos arquivos de áudio (mutagen).

A escrita é atômica: as tags são gravadas numa cópia temporária no mesmo
diretório e só então ela substitui o original (`os.replace`). Se algo falhar,
o arquivo original continua intacto.
"""
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any, Dict

import mutagen
from mutagen.id3 import ID3, ID3NoHeaderError, TALB, TCON, TDRC, TIT2, TPE1, TPE2, TRCK
from mutagen.wave import WAVE

from app.services.constants import TMP_PREFIX

# campo -> chave "easy" (Vorbis/MP4)
EASY_KEYS = {
    "titulo": "title",
    "artista": "artist",
    "album": "album",
    "album_artista": "albumartist",
    "numero_faixa": "tracknumber",
    "genero": "genre",
    "ano": "date",
}
# campo -> frame ID3 (MP3/WAV)
ID3_FRAMES = {
    "titulo": ("TIT2", TIT2),
    "artista": ("TPE1", TPE1),
    "album": ("TALB", TALB),
    "album_artista": ("TPE2", TPE2),
    "numero_faixa": ("TRCK", TRCK),
    "genero": ("TCON", TCON),
    "ano": ("TDRC", TDRC),
}


class TagWriteError(Exception):
    pass


def _apply_id3(tags: ID3, changes: Dict[str, Any]) -> None:
    for field, value in changes.items():
        frame_id, cls = ID3_FRAMES[field]
        tags.delall(frame_id)
        if value is not None:
            tags.add(cls(encoding=3, text=[str(value)]))


def _write_id3(path: str, ext: str, changes: Dict[str, Any]) -> None:
    if ext == ".wav":
        audio = WAVE(path)
        if audio.tags is None:
            audio.add_tags()
        _apply_id3(audio.tags, changes)
        audio.save()
        return
    try:
        tags = ID3(path)
    except ID3NoHeaderError:
        tags = ID3()
    _apply_id3(tags, changes)
    # mantém a versão do ID3 que o arquivo já usava (2.3 é a mais compatível)
    tags.save(path, v2_version=3 if tags.version[:2] == (2, 3) else 4)


def _write_easy(path: str, changes: Dict[str, Any]) -> None:
    audio = mutagen.File(path, easy=True)
    if audio is None:
        raise TagWriteError("Formato de áudio não suportado para edição de tags.")
    if audio.tags is None:
        audio.add_tags()
    for field, value in changes.items():
        key = EASY_KEYS[field]
        if value is None:
            try:
                del audio[key]
            except KeyError:
                pass
        else:
            audio[key] = [str(value)]
    audio.save()


def write_tags(path: str, changes: Dict[str, Any]) -> None:
    """Grava `changes` (campo -> valor; None apaga a tag) no arquivo `path`."""
    ext = Path(path).suffix.lower()
    fd, tmp = tempfile.mkstemp(prefix=TMP_PREFIX, suffix=ext, dir=os.path.dirname(path))
    os.close(fd)
    try:
        shutil.copyfile(path, tmp)
        shutil.copystat(path, tmp)
        if ext in (".mp3", ".wav"):
            _write_id3(tmp, ext, changes)
        else:
            _write_easy(tmp, changes)
        os.replace(tmp, path)
    except TagWriteError:
        _cleanup(tmp)
        raise
    except Exception as e:
        _cleanup(tmp)
        raise TagWriteError(f"Não foi possível gravar as tags: {e}") from e


def _cleanup(tmp: str) -> None:
    try:
        os.remove(tmp)
    except OSError:
        pass
