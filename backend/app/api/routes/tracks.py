from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app import crud, models
from app.schemas import MetadataUpdate, TrackRead, TrackCreate, TrackUpdate, TrashItemRead
from app.services.metadata import update_track_metadata
from app.services.text import normalize
from app.services.trash import move_to_trash, undo_move
from app.services.tags import TagWriteError

router = APIRouter(prefix="/tracks", tags=["tracks"])


@router.get("", response_model=List[TrackRead])
def list_tracks(
    db: Session = Depends(get_db),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    artista_id: Optional[int] = Query(None),
    album_id: Optional[int] = Query(None),
    include_deleted: bool = Query(False),
    q: Optional[str] = Query(None, description="Busca em título, artista e álbum (sem acentos/maiúsculas)"),
):
    query = (
        db.query(models.Track)
        .outerjoin(models.Artist, models.Track.artista_id == models.Artist.id)
        .outerjoin(models.Album, models.Track.album_id == models.Album.id)
    )
    if not include_deleted:
        query = query.filter(
            models.Track.is_deleted == False, models.Track.is_missing == False
        )
    if artista_id is not None:
        query = query.filter(models.Track.artista_id == artista_id)
    if album_id is not None:
        query = query.filter(models.Track.album_id == album_id)
    ordered = query.order_by(
        models.Artist.nome,
        models.Album.titulo,
        models.Track.numero_faixa,
        models.Track.titulo,
        models.Track.id,
    )
    loaders = (joinedload(models.Track.artista), joinedload(models.Track.album).joinedload(models.Album.artista))

    termo = normalize(q) if q else ""
    if not termo:
        return ordered.options(*loaders).offset(skip).limit(limit).all()

    # Busca sem acentos: SQLite e PostgreSQL não normalizam acentos de forma portável,
    # então filtramos em Python sobre (id, título, artista, álbum) e só então
    # carregamos as faixas da página pedida.
    rows = ordered.with_entities(
        models.Track.id, models.Track.titulo, models.Artist.nome, models.Album.titulo
    ).all()
    ids = [
        r[0] for r in rows if termo in normalize(" ".join(x for x in r[1:] if x))
    ][skip : skip + limit]
    if not ids:
        return []
    found = {
        t.id: t
        for t in db.query(models.Track).options(*loaders).filter(models.Track.id.in_(ids))
    }
    return [found[i] for i in ids]


@router.get("/{track_id}", response_model=TrackRead)
def get_track(track_id: int, db: Session = Depends(get_db)):
    db_track = crud.get_track(db, track_id)
    if not db_track or db_track.is_deleted:
        raise HTTPException(status_code=404, detail="Track not found")
    return db_track


@router.post("", response_model=TrackRead, status_code=201)
def create_track(track_in: TrackCreate, db: Session = Depends(get_db)):
    return crud.create_track(db, track_in)


@router.patch("/{track_id}", response_model=TrackRead)
def update_track(
    track_id: int, track_in: TrackUpdate, db: Session = Depends(get_db)
):
    db_track = crud.update_track(db, track_id, track_in)
    if not db_track or db_track.is_deleted:
        raise HTTPException(status_code=404, detail="Track not found")
    return db_track


@router.patch("/{track_id}/metadata", response_model=TrackRead)
def update_metadata(track_id: int, body: MetadataUpdate, db: Session = Depends(get_db)):
    """Edita os metadados gravando as tags no arquivo de áudio e atualizando o banco.

    Só os campos enviados mudam; `null` ou string vazia apaga a tag.
    """
    changes = body.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=400, detail="Nenhum campo para atualizar.")
    track = crud.get_track(db, track_id)
    if not track:
        raise HTTPException(status_code=404, detail="Track not found")
    try:
        return update_track_metadata(db, track, changes)
    except FileNotFoundError as e:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(e))
    except TagWriteError as e:
        db.rollback()
        raise HTTPException(status_code=422, detail=str(e))
    except OSError as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Falha ao gravar o arquivo: {e}")


@router.delete("/{track_id}", response_model=TrashItemRead)
def delete_track(track_id: int, db: Session = Depends(get_db)):
    """Move a faixa para a lixeira intermediária (nunca apaga direto).

    Restaure com `POST /api/trash/{id}/restore` ou apague de vez com `DELETE /api/trash/{id}`.
    """
    track = crud.get_track(db, track_id)
    if not track:
        raise HTTPException(status_code=404, detail="Track not found")
    try:
        src, dest = move_to_trash(db, track)
    except FileNotFoundError as e:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(e))
    except OSError as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Falha ao mover para a lixeira: {e}")
    try:
        # Duplicatas que apontavam para esta faixa como "original" perdem o vínculo
        # (serão reavaliadas na próxima detecção)
        for other in db.query(models.Track).filter(models.Track.duplicate_of_id == track.id):
            other.duplicate_of_id = None
            other.duplicate_method = None
            other.duplicate_confidence = 0.0
        db.commit()
    except Exception as e:
        db.rollback()
        undo_move(src, dest)
        raise HTTPException(status_code=500, detail=f"Falha ao atualizar o banco: {e}")

    item = (
        db.query(models.TrashedItem)
        .filter_by(track_id=track.id, acao="trashed")
        .order_by(models.TrashedItem.id.desc())
        .first()
    )
    return TrashItemRead(
        id=item.id,
        track_id=track.id,
        titulo=track.titulo,
        artista_nome=track.artista_nome,
        album_titulo=track.album_titulo,
        formato=track.formato,
        tamanho_bytes=track.tamanho_bytes,
        caminho_original=item.caminho_original,
        data_exclusao=item.data_exclusao,
        arquivo_na_lixeira=True,
    )
