from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app import crud, models
from app.schemas import TrackRead, TrackCreate, TrackUpdate

router = APIRouter(prefix="/tracks", tags=["tracks"])


@router.get("", response_model=List[TrackRead])
def list_tracks(
    db: Session = Depends(get_db),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    artista_id: Optional[int] = Query(None),
    album_id: Optional[int] = Query(None),
    include_deleted: bool = Query(False),
    q: Optional[str] = Query(None, description="Busca em título, artista e álbum"),
):
    query = (
        db.query(models.Track)
        .outerjoin(models.Artist, models.Track.artista_id == models.Artist.id)
        .outerjoin(models.Album, models.Track.album_id == models.Album.id)
        .options(joinedload(models.Track.artista), joinedload(models.Track.album))
    )
    if not include_deleted:
        query = query.filter(
            models.Track.is_deleted == False, models.Track.is_missing == False
        )
    if artista_id is not None:
        query = query.filter(models.Track.artista_id == artista_id)
    if album_id is not None:
        query = query.filter(models.Track.album_id == album_id)
    if q and q.strip():
        termo = f"%{q.strip()}%"
        query = query.filter(
            or_(
                models.Track.titulo.ilike(termo),
                models.Artist.nome.ilike(termo),
                models.Album.titulo.ilike(termo),
            )
        )
    return (
        query.order_by(
            models.Artist.nome,
            models.Album.titulo,
            models.Track.numero_faixa,
            models.Track.titulo,
            models.Track.id,
        )
        .offset(skip)
        .limit(limit)
        .all()
    )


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
