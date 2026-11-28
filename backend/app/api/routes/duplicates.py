import os
from collections import defaultdict
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app import models
from app.config import get_settings
from app.database import get_db
from app.schemas import (
    DuplicateGroup,
    ResolveAction,
    ResolveRequest,
    ResolveResult,
    ScanStatus,
)
from app.services.scan_manager import scan_state, start_scan
from app.services.trash import move_to_trash, undo_move

router = APIRouter(prefix="/duplicates", tags=["duplicates"])


@router.get("", response_model=List[DuplicateGroup])
def list_duplicates(db: Session = Depends(get_db)):
    """Grupos de duplicatas pendentes: a faixa recomendada + as duplicatas dela."""
    dups = (
        db.query(models.Track)
        .options(joinedload(models.Track.artista), joinedload(models.Track.album))
        .filter(
            models.Track.duplicate_of_id.isnot(None),
            models.Track.is_duplicate_resolved == False,
            models.Track.is_deleted == False,
            models.Track.is_missing == False,
        )
        .all()
    )
    by_original = defaultdict(list)
    for d in dups:
        by_original[d.duplicate_of_id].append(d)

    originals = (
        db.query(models.Track)
        .options(joinedload(models.Track.artista), joinedload(models.Track.album))
        .filter(
            models.Track.id.in_(list(by_original)),
            models.Track.is_deleted == False,
            models.Track.is_missing == False,
        )
        .all()
        if by_original
        else []
    )
    groups = [
        DuplicateGroup(
            original=o,
            duplicates=sorted(by_original[o.id], key=lambda t: (-(t.duplicate_confidence or 0), t.id)),
        )
        for o in originals
    ]
    groups.sort(key=lambda g: ((g.original.artista_nome or "").lower(), g.original.titulo.lower()))
    return groups


@router.post("/detect", response_model=ScanStatus, status_code=202)
def detect(db: Session = Depends(get_db)):
    """Recalcula as duplicatas em segundo plano (sem reescanear o disco).

    Acompanhe em `GET /api/scan/status` (`kind: "detect"`).
    """
    if not start_scan(os.path.abspath(get_settings().MUSIC_DIR), kind="detect"):
        raise HTTPException(status_code=409, detail="Já existe um scan em andamento.")
    return scan_state.snapshot()


@router.post("/{track_id}/resolve", response_model=ResolveResult)
def resolve(track_id: int, body: ResolveRequest, db: Session = Depends(get_db)):
    """Resolve uma duplicata. `track_id` é o id da faixa marcada como duplicata."""
    dup = (
        db.query(models.Track)
        .filter(models.Track.id == track_id, models.Track.is_deleted == False)
        .first()
    )
    if not dup or dup.duplicate_of_id is None:
        raise HTTPException(status_code=404, detail="Duplicata não encontrada.")
    if dup.is_duplicate_resolved:
        raise HTTPException(status_code=409, detail="Esta duplicata já foi resolvida.")
    orig = (
        db.query(models.Track)
        .filter(models.Track.id == dup.duplicate_of_id, models.Track.is_deleted == False)
        .first()
    )
    if not orig:
        raise HTTPException(status_code=409, detail="A faixa original não está mais disponível. Rode a detecção novamente.")

    if body.action == ResolveAction.ignore:
        dup.is_duplicate_resolved = True
        db.commit()
        return ResolveResult(action=body.action, kept_track_id=None, trashed_track_id=None)

    # keep: duplicata vai para a lixeira. invert: a recomendada vai (a duplicata vira a principal).
    keep, trash = (orig, dup) if body.action == ResolveAction.keep else (dup, orig)

    try:
        src, dest = move_to_trash(db, trash)
    except FileNotFoundError as e:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(e))
    except OSError as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Falha ao mover para a lixeira: {e}")

    try:
        trash.is_duplicate_resolved = True
        if trash is orig:
            # Os demais duplicatas da antiga original passam a apontar para a faixa mantida
            keep.duplicate_of_id = None
            keep.duplicate_method = None
            keep.duplicate_confidence = 0.0
            for other in db.query(models.Track).filter(
                models.Track.duplicate_of_id == orig.id, models.Track.id != keep.id
            ):
                other.duplicate_of_id = keep.id
        db.commit()
    except Exception as e:
        db.rollback()
        undo_move(src, dest)  # não deixa o arquivo "sumido" se o banco falhar
        raise HTTPException(status_code=500, detail=f"Falha ao atualizar o banco: {e}")

    return ResolveResult(action=body.action, kept_track_id=keep.id, trashed_track_id=trash.id)
