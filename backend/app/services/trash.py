"""Movimentação segura para a lixeira intermediária.

Regras (SKILL.md): nunca apagar direto; usar shutil.move (funciona entre
partições); registrar o caminho original em `trashed_items`.
"""
import os
import shutil
from datetime import datetime, timezone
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
    if track.kind != "music":
        raise ValueError("Episódios de podcast são gerenciados na aba Podcasts.")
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


def saved_path_for(abs_path: str) -> str:
    """Valor a salvar em `caminho_arquivo`: relativo ao MUSIC_DIR se estiver dentro dele."""
    music_dir = os.path.abspath(get_settings().MUSIC_DIR)
    try:
        if os.path.commonpath([abs_path, music_dir]) == music_dir:
            return os.path.relpath(abs_path, music_dir)
    except ValueError:  # discos diferentes (Windows)
        pass
    return abs_path


def trash_file_path(item: models.TrashedItem) -> str:
    """Caminho absoluto do arquivo na lixeira, garantindo que fica DENTRO dela.

    Protege contra um `caminho_trash` adulterado (ex.: "../../algo") fazer a
    restauração ou a exclusão definitiva mexer em arquivos fora da lixeira.
    """
    tdir = trash_dir()
    path = os.path.normpath(os.path.join(tdir, item.caminho_trash))
    try:
        inside = os.path.commonpath([path, tdir]) == tdir and path != tdir
    except ValueError:
        inside = False
    if not inside:
        raise ValueError("Caminho da lixeira inválido.")
    return path


def _free_name(path: str) -> str:
    """`nome (restaurada).ext`, `nome (restaurada 2).ext`… — nunca sobrescreve."""
    stem, ext = os.path.splitext(path)
    candidate = f"{stem} (restaurada){ext}"
    n = 2
    while os.path.exists(candidate):
        candidate = f"{stem} (restaurada {n}){ext}"
        n += 1
    return candidate


def restore_from_trash(db: Session, item: models.TrashedItem) -> Tuple[str, str, bool]:
    """Devolve o arquivo ao caminho original (recriando as pastas) e reativa a faixa.

    Não faz commit. Retorna (origem, destino, renomeado) para `undo_move`.
    Se o caminho original estiver ocupado, restaura com outro nome (não sobrescreve).
    """
    src = trash_file_path(item)
    if not os.path.isfile(src):
        raise FileNotFoundError("O arquivo não está mais na lixeira.")

    original = item.caminho_original
    dest = (
        original
        if os.path.isabs(original)
        else os.path.normpath(os.path.join(os.path.abspath(get_settings().MUSIC_DIR), original))
    )
    renamed = False
    if os.path.exists(dest):
        dest = _free_name(dest)
        renamed = True
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    shutil.move(src, dest)

    track = item.track
    track.is_deleted = False
    track.is_missing = False
    track.caminho_arquivo = saved_path_for(dest)
    item.acao = "restored"
    item.data_restauracao = datetime.now(timezone.utc)
    return dest, src, renamed  # (onde está agora, de onde veio) -> undo_move(origem=src, dest=dest)


def purge_from_trash(db: Session, item: models.TrashedItem) -> None:
    """Apaga definitivamente o arquivo da lixeira e marca o item como `purged`.

    A faixa fica como um registro invisível (`is_deleted`) para preservar a
    auditoria; hashes e fingerprint, que não servem mais, são descartados.
    Não faz commit. Se o arquivo já não existe, só atualiza o registro.
    """
    path = trash_file_path(item)
    if os.path.isfile(path):
        os.remove(path)
    item.acao = "purged"
    track = item.track
    track.file_hash = None
    track.partial_hash = None
    track.fingerprint = None
