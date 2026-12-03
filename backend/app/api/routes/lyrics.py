from typing import Optional

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app import models
from app.api.deps import client_ip, permission_if_protected, require_user_if_protected
from app.database import get_db
from app.schemas import LyricsRead
from app.services import audit, lrclib
from app.services.errors import NotFound
from app.services.permissions import LIBRARY_MANAGE
from app.services.tracks import get_track

router = APIRouter(prefix="/tracks", tags=["lyrics"])


def _track(db: Session, track_id: int) -> models.Track:
    track = get_track(db, track_id)
    if track is None:
        raise NotFound("Faixa não encontrada.")
    return track


def _read(row: Optional[models.TrackLyrics]) -> LyricsRead:
    if row is None:
        return LyricsRead(disponivel=False)
    return LyricsRead(
        disponivel=True, plain=row.plain, synced=row.synced, instrumental=row.instrumental,
        fonte=row.source, atualizado_em=row.fetched_at,
    )


@router.get("/{track_id}/lyrics", response_model=LyricsRead)
def get_lyrics(track_id: int, db: Session = Depends(get_db)):
    """Letra já guardada da faixa (`disponivel: false` se ainda não foi buscada)."""
    _track(db, track_id)
    return _read(db.get(models.TrackLyrics, track_id))


@router.post("/{track_id}/lyrics/fetch", response_model=LyricsRead)
def fetch_lyrics(
    track_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: Optional[models.User] = Depends(require_user_if_protected),
):
    """Busca a letra no LRCLIB (envia título, artista, álbum e duração) e guarda. 404 se não houver."""
    track = _track(db, track_id)
    found = lrclib.find_lyrics(
        track.titulo, track.artista.nome if track.artista else None, track.album.titulo if track.album else None,
        track.duracao_segundos,
    )
    if found is None:
        raise NotFound("O LRCLIB não tem a letra dessa faixa.")
    row = db.get(models.TrackLyrics, track_id) or models.TrackLyrics(track_id=track_id)
    row.plain, row.synced, row.instrumental, row.source = found["plain"], found["synced"], found["instrumental"], "lrclib"
    db.add(row)
    db.commit()
    db.refresh(row)
    audit.record(db, "lyrics_fetched", username=user.username if user else None, target=track.titulo, ip=client_ip(request))
    return _read(row)


@router.delete("/{track_id}/lyrics", status_code=204)
def delete_lyrics(
    track_id: int,
    db: Session = Depends(get_db),
    _admin: Optional[models.User] = Depends(permission_if_protected(LIBRARY_MANAGE)),
):
    """Remove a letra guardada."""
    _track(db, track_id)
    row = db.get(models.TrackLyrics, track_id)
    if row is not None:
        db.delete(row)
        db.commit()
    return Response(status_code=204)
