import time
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session, joinedload

from app import models
from app.api.deps import client_ip, require_user_if_protected
from app.database import get_db
from app.schemas import NowPlayingBeat, NowPlayingRead, NowPlayingTrack
from app.services import audit, now_playing

router = APIRouter(prefix="/now-playing", tags=["now-playing"])


def _owner(user: Optional[models.User]) -> str:
    return user.username if user else ""


@router.put("", status_code=204)
def heartbeat(
    payload: NowPlayingBeat,
    request: Request,
    db: Session = Depends(get_db),
    user: Optional[models.User] = Depends(require_user_if_protected),
):
    """Um dispositivo informa o que está tocando.

    Grava `track_played` na atividade (e a reprodução nas estatísticas) uma vez por execução (`play_id`), quando
    faltam 20 s para a faixa acabar. Faixas com menos de 20 s contam ao começar; com menos de 40 s, aos 20 s.
    """
    track = None
    if payload.track_id is not None:
        track = (
            db.query(models.Track)
            .options(joinedload(models.Track.artista), joinedload(models.Track.album))
            .filter(models.Track.id == payload.track_id, models.Track.is_deleted == False)
            .first()
        )
    name = (payload.device_name or "").strip() or "Dispositivo"
    started = now_playing.beat(
        _owner(user), payload.device_id, name, track.id if track else None, payload.play_id,
        payload.playing, payload.position, payload.duration, track.duracao_segundos if track else None,
    )
    if started and track:
        db.add(models.TrackPlay(user_id=user.id if user else None, track_id=track.id))
        db.commit()
        audit.record(
            None, "track_played", username=user.username if user else None,
            target=f"{track.titulo} — {track.artista_nome or 'Artista Desconhecido'}",
            detail={"track_id": track.id, "dispositivo": name}, ip=client_ip(request),
        )
    return Response(status_code=204)


@router.get("", response_model=List[NowPlayingRead])
def list_now_playing(
    exclude: Optional[str] = Query(None, max_length=64, description="Seu device_id: não aparece na lista"),
    db: Session = Depends(get_db),
    user: Optional[models.User] = Depends(require_user_if_protected),
):
    """O que os outros dispositivos estão tocando agora (mais recente primeiro)."""
    entries = now_playing.listing(_owner(user), exclude)
    ids = [e.track_id for e in entries]
    tracks = {
        t.id: t
        for t in db.query(models.Track)
        .options(joinedload(models.Track.artista), joinedload(models.Track.album))
        .filter(models.Track.id.in_(ids), models.Track.is_deleted == False)
        .all()
    } if ids else {}
    now = time.time()
    out: List[NowPlayingRead] = []
    for e in entries:
        t = tracks.get(e.track_id)
        if t is None:
            continue
        pos = e.position + (now - e.updated_at) if e.playing else e.position
        if e.duration:
            pos = min(pos, e.duration)
        out.append(
            NowPlayingRead(
                device_id=e.device_id, device_name=e.device_name, playing=e.playing,
                position=round(pos, 1), duration=e.duration,
                updated_at=_dt(e.updated_at),
                track=NowPlayingTrack(
                    id=t.id, titulo=t.titulo, artista_nome=t.artista_nome,
                    album_titulo=t.album_titulo, album_id=t.album_id, has_cover=t.has_cover,
                ),
            )
        )
    return out


def _dt(ts: float):
    from datetime import datetime, timezone

    return datetime.fromtimestamp(ts, tz=timezone.utc)
