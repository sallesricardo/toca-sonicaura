from typing import List, Optional

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app import models
from app.api.deps import client_ip, require_user_if_protected
from app.database import get_db
from app.schemas import (
    PlaylistAddResult,
    PlaylistAddTracks,
    PlaylistCreate,
    PlaylistDetail,
    PlaylistOrder,
    PlaylistSummary,
    PlaylistUpdate,
)
from app.services import audit
from app.services import playlists as svc

router = APIRouter(prefix="/playlists", tags=["playlists"])


def _who(user: Optional[models.User]) -> Optional[str]:
    return user.username if user else None


@router.get("", response_model=List[PlaylistSummary])
def list_playlists(db: Session = Depends(get_db)):
    """Playlists, da mais recentemente alterada para a mais antiga."""
    return svc.list_summaries(db)


@router.post("", response_model=PlaylistSummary, status_code=201)
def create_playlist(
    payload: PlaylistCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: Optional[models.User] = Depends(require_user_if_protected),
):
    pl = svc.create_playlist(db, payload)
    audit.record(db, "playlist_created", username=_who(user), target=pl.nome, ip=client_ip(request))
    return svc.summaries(db, [pl])[0]


@router.get("/{playlist_id}", response_model=PlaylistDetail)
def get_playlist(playlist_id: int, db: Session = Depends(get_db)):
    return svc.detail(db, svc.get_playlist(db, playlist_id))


@router.patch("/{playlist_id}", response_model=PlaylistSummary)
def update_playlist(
    playlist_id: int,
    payload: PlaylistUpdate,
    request: Request,
    db: Session = Depends(get_db),
    user: Optional[models.User] = Depends(require_user_if_protected),
):
    pl = svc.get_playlist(db, playlist_id)
    old_name = svc.update_playlist(db, pl, payload)
    audit.record(
        db, "playlist_updated", username=_who(user), target=pl.nome,
        detail={"nome_anterior": old_name} if old_name else None, ip=client_ip(request),
    )
    return svc.summaries(db, [pl])[0]


@router.delete("/{playlist_id}", status_code=204)
def delete_playlist(
    playlist_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: Optional[models.User] = Depends(require_user_if_protected),
):
    """Apaga só a playlist; as faixas continuam na biblioteca."""
    pl = svc.get_playlist(db, playlist_id)
    nome = pl.nome
    svc.delete_playlist(db, pl)
    audit.record(db, "playlist_deleted", username=_who(user), target=nome, ip=client_ip(request))
    return Response(status_code=204)


@router.post("/{playlist_id}/tracks", response_model=PlaylistAddResult)
def add_tracks(
    playlist_id: int,
    payload: PlaylistAddTracks,
    request: Request,
    db: Session = Depends(get_db),
    user: Optional[models.User] = Depends(require_user_if_protected),
):
    """Acrescenta faixas ao final, na ordem recebida. Ids inexistentes ou na lixeira são ignorados."""
    pl = svc.get_playlist(db, playlist_id)
    added, skipped = svc.add_tracks(db, pl, payload.track_ids, payload.skip_existing)
    if added:
        audit.record(
            db, "playlist_tracks_added", username=_who(user), target=pl.nome,
            detail={"faixas": added}, ip=client_ip(request),
        )
    return PlaylistAddResult(added=added, skipped=skipped)


@router.delete("/{playlist_id}/entries/{entry_id}", status_code=204)
def remove_entry(
    playlist_id: int,
    entry_id: int,
    db: Session = Depends(get_db),
    _user: Optional[models.User] = Depends(require_user_if_protected),
):
    svc.remove_entry(db, svc.get_playlist(db, playlist_id), entry_id)
    return Response(status_code=204)


@router.put("/{playlist_id}/order", status_code=204)
def reorder(
    playlist_id: int,
    payload: PlaylistOrder,
    db: Session = Depends(get_db),
    _user: Optional[models.User] = Depends(require_user_if_protected),
):
    """Nova ordem: `entry_ids` com todas as entradas visíveis da playlist, na ordem desejada."""
    svc.reorder(db, svc.get_playlist(db, playlist_id), payload.entry_ids)
    return Response(status_code=204)
