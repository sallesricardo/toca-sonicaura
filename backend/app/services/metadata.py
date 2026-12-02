from typing import Any, Dict

from sqlalchemy.orm import Session

from app import models
from app.services.covers import ensure_album_cover
from app.services.scanner import apply_meta, extract_metadata
from app.services.tags import write_tags
from app.services.trash import resolve_track_path
import os


class NotEditableError(Exception):
    """A faixa está marcada como não editável (ex.: obra de terceiros que não admite alterações)."""


def update_track_metadata(db: Session, track: models.Track, changes: Dict[str, Any]) -> models.Track:
    """Grava as tags no arquivo e atualiza o banco a partir do que o arquivo passou a conter.

    `changes`: campo -> valor (None/"" apaga a tag). Levanta FileNotFoundError se o
    arquivo sumiu e TagWriteError se a gravação falhar (nesse caso nada muda).
    """
    if not track.editavel:
        raise NotEditableError("Este arquivo está marcado como não editável.")
    path = resolve_track_path(track)
    if not os.path.isfile(path):
        raise FileNotFoundError(f"Arquivo não encontrado no disco: {track.caminho_arquivo}")

    normalized = {
        k: ((v.strip() or None) if isinstance(v, str) else v) for k, v in changes.items()
    }
    write_tags(path, normalized)

    # Relê o arquivo: o banco passa a ser exatamente o que um novo scan leria
    meta = extract_metadata(path)
    album = apply_meta(db, track, meta)
    # Os bytes do arquivo mudaram: hashes antigos não valem mais (o fingerprint, que é
    # do áudio, continua válido). Serão recalculados na próxima detecção.
    track.file_hash = None
    track.partial_hash = None
    if not album.capa_caminho:
        ensure_album_cover(db, album, path)
    db.commit()
    db.refresh(track)
    return track
