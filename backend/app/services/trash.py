"""Movimentação segura para a lixeira intermediária.

Regras (SKILL.md): nunca apagar direto; usar shutil.move (funciona entre
partições); registrar o caminho original em `trashed_items`.
"""
import os
import shutil
from datetime import datetime
from typing import Tuple

from sqlalchemy.orm import Session

from app import models
from app.config import get_settings


def resolve_track_path(track: models.Track) -> str:
    if os.path.isabs(track.caminho_arquivo):
        return track.caminho_arquivo
    music_dir = os.path.abspath(get_settings().MUSIC_DIR)
    return os.path.normpath(os.path.join(music_dir, track.caminho_arquivo))


def trash_dir() -> str:
    return os.path.abspath(get_settings().TRASH_DIR)


def move_to_trash(db: Session, track: models.Track) -> Tuple[str, str]:
    """Move o arquivo da faixa para a lixeira e marca `is_deleted`.

    Não faz commit. Retorna (origem, destino) para que o chamador possa
    desfazer a movimentação (`undo_move`) se o commit falhar.
    """
    src = resolve_track_path(track)
    if not os.path.isfile(src):
        raise FileNotFoundError(f"Arquivo não encontrado no disco: {track.caminho_arquivo}")

    tdir = trash_dir()
    os.makedirs(tdir, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d%H%M%S")
    base = f"{stamp}_{os.path.basename(src)}"
    dest = os.path.join(tdir, base)
    n = 1
    while os.path.exists(dest):
        dest = os.path.join(tdir, f"{n}_{base}")
        n += 1

    shutil.move(src, dest)
    track.is_deleted = True
    db.add(
        models.TrashedItem(
            track_id=track.id,
            caminho_original=track.caminho_arquivo,
            caminho_trash=os.path.relpath(dest, tdir),
            acao="trashed",
        )
    )
    return src, dest


def undo_move(src: str, dest: str) -> None:
    if os.path.exists(dest) and not os.path.exists(src):
        shutil.move(dest, src)
