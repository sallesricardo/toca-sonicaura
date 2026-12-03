from typing import Optional

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app import models
from app.api.deps import client_ip, permission_if_protected
from app.database import get_db
from app.schemas import MusicBrainzCoverRequest, MusicBrainzSearchResult
from app.services import audit, fingerprint, musicbrainz
from app.services.covers import save_cover_bytes
from app.services.errors import Invalid, NotFound, Unavailable
from app.services.permissions import LIBRARY_MANAGE
from app.services.tracks import get_track
from app.services.trash import resolve_track_path

router = APIRouter(prefix="/musicbrainz", tags=["musicbrainz"])


def _track(db: Session, track_id: int) -> models.Track:
    track = get_track(db, track_id)
    if track is None:
        raise NotFound("Faixa não encontrada.")
    return track


@router.get("/tracks/{track_id}", response_model=MusicBrainzSearchResult)
def search_for_track(
    track_id: int,
    db: Session = Depends(get_db),
    _admin: Optional[models.User] = Depends(permission_if_protected(LIBRARY_MANAGE)),
):
    """Candidatos do MusicBrainz para a faixa (título, artista e álbum atuais). Só sugere; nada é gravado."""
    track = _track(db, track_id)
    artista = track.artista.nome if track.artista else None
    album = track.album.titulo if track.album else None
    return MusicBrainzSearchResult(candidatos=musicbrainz.search_track(track.titulo, artista, album))


@router.get("/tracks/{track_id}/acoustid", response_model=MusicBrainzSearchResult)
def identify_track(
    track_id: int,
    db: Session = Depends(get_db),
    _admin: Optional[models.User] = Depends(permission_if_protected(LIBRARY_MANAGE)),
):
    """Identifica a faixa pelo som (AcoustID): útil para arquivos sem tags. Só sugere; nada é gravado."""
    track = _track(db, track_id)
    if not musicbrainz.acoustid_enabled():
        raise Unavailable("A identificação pelo som está desligada (ACOUSTID_API_KEY e MUSICBRAINZ_ENABLED).")
    if not fingerprint.is_available():
        raise Unavailable("A identificação pelo som precisa de libchromaprint/fpcalc e ffmpeg no servidor.")
    if not track.fingerprint:  # vazio = falha anterior; tenta de novo
        value = fingerprint.compute_fingerprint(resolve_track_path(track))
        if not value:
            raise Unavailable("Não foi possível calcular a impressão sonora do arquivo.")
        track.fingerprint = value  # o mesmo valor que a detecção de duplicatas usaria
        db.commit()
    album = track.album.titulo if track.album else None
    duration = int(round(track.duracao_segundos or 0))
    return MusicBrainzSearchResult(candidatos=musicbrainz.identify_by_fingerprint(track.fingerprint, duration, album))


@router.post("/tracks/{track_id}/cover", status_code=204)
def apply_cover(
    track_id: int,
    payload: MusicBrainzCoverRequest,
    request: Request,
    db: Session = Depends(get_db),
    admin: Optional[models.User] = Depends(permission_if_protected(LIBRARY_MANAGE)),
):
    """Baixa a capa frontal do lançamento escolhido (Cover Art Archive) para o álbum da faixa."""
    track = _track(db, track_id)
    if track.album is None:
        raise Invalid("A faixa não tem álbum para receber a capa.")
    data, ext = musicbrainz.fetch_cover(payload.release_id)
    track.album.capa_caminho = save_cover_bytes(data, ext)
    track.album.capa_verificada = True
    db.commit()
    audit.record(
        db, "cover_updated", username=admin.username if admin else None,
        target=f"#{track.album.id} {track.album.titulo}", detail={"fonte": "musicbrainz"}, ip=client_ip(request),
    )
    return Response(status_code=204)
