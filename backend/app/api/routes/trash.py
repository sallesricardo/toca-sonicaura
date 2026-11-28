import os
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app import models
from app.database import get_db
from app.schemas import RestoreResult, TrashItemRead
from app.services.trash import (
    purge_from_trash,
    restore_from_trash,
    trash_file_path,
    undo_move,
)

router = APIRouter(prefix="/trash", tags=["trash"])


def _to_read(item: models.TrashedItem) -> TrashItemRead:
    t = item.track
    try:
        present = os.path.isfile(trash_file_path(item))
    except ValueError:
        present = False
    return TrashItemRead(
        id=item.id,
        track_id=item.track_id,
        titulo=t.titulo,
        artista_nome=t.artista_nome,
        album_titulo=t.album_titulo,
        formato=t.formato,
        tamanho_bytes=t.tamanho_bytes,
        caminho_original=item.caminho_original,
        data_exclusao=item.data_exclusao,
        arquivo_na_lixeira=present,
    )


def _get_pending(db: Session, item_id: int) -> models.TrashedItem:
    item = db.get(models.TrashedItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Item da lixeira não encontrado.")
    if item.acao != "trashed":
        raise HTTPException(
            status_code=409,
            detail="Este item já foi " + ("restaurado." if item.acao == "restored" else "excluído definitivamente."),
        )
    return item


@router.get("", response_model=List[TrashItemRead])
def list_trash(db: Session = Depends(get_db)):
    """Itens atualmente na lixeira, os mais recentes primeiro."""
    items = (
        db.query(models.TrashedItem)
        .options(
            joinedload(models.TrashedItem.track).joinedload(models.Track.artista),
            joinedload(models.TrashedItem.track).joinedload(models.Track.album),
        )
        .filter(models.TrashedItem.acao == "trashed")
        .order_by(models.TrashedItem.data_exclusao.desc(), models.TrashedItem.id.desc())
        .all()
    )
    return [_to_read(i) for i in items]


@router.post("/{item_id}/restore", response_model=RestoreResult)
def restore(item_id: int, db: Session = Depends(get_db)):
    """Move o arquivo de volta ao caminho original (recriando pastas se preciso).

    Se o caminho original estiver ocupado, o arquivo volta com " (restaurada)" no nome.
    """
    item = _get_pending(db, item_id)
    try:
        dest, src, renamed = restore_from_trash(db, item)
    except FileNotFoundError as e:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(e))
    except ValueError as e:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(e))
    except OSError as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Falha ao restaurar: {e}")
    try:
        db.commit()
    except Exception as e:
        db.rollback()
        undo_move(src, dest)  # devolve o arquivo à lixeira se o banco falhar
        raise HTTPException(status_code=500, detail=f"Falha ao atualizar o banco: {e}")
    return RestoreResult(
        track_id=item.track_id, caminho_arquivo=item.track.caminho_arquivo, renomeado=renamed
    )


@router.delete("/{item_id}", status_code=204)
def purge(item_id: int, db: Session = Depends(get_db)):
    """Exclusão DEFINITIVA: apaga o arquivo do disco. Não há como desfazer."""
    item = _get_pending(db, item_id)
    try:
        purge_from_trash(db, item)
        db.commit()
    except ValueError as e:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(e))
    except OSError as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Falha ao excluir o arquivo: {e}")
