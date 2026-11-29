from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app import models
from app.api.deps import client_ip, require_user_if_protected
from app.database import get_db
from app.schemas import (
    PlaylistAddResult,
    PlaylistAddTracks,
    PlaylistCreate,
    PlaylistDetail,
    PlaylistItem,
    PlaylistOrder,
    PlaylistSummary,
    PlaylistUpdate,
)
from app.services import audit
from app.services.text import normalize

router = APIRouter(prefix="/playlists", tags=["playlists"])

# Faixas na lixeira (ou cujo arquivo sumiu) não aparecem nem contam; ficam guardadas e
# voltam à playlist se a faixa for restaurada.
_visible = (models.Track.is_deleted == False, models.Track.is_missing == False)


def _get(db: Session, playlist_id: int) -> models.Playlist:
    pl = db.get(models.Playlist, playlist_id)
    if pl is None:
        raise HTTPException(status_code=404, detail="Playlist não encontrada.")
    return pl


def _clean_name(nome: str) -> str:
    nome = " ".join(nome.split())
    if not nome:
        raise HTTPException(status_code=422, detail="Dê um nome à playlist.")
    return nome


def _ensure_unique(db: Session, nome: str, ignore_id: Optional[int] = None) -> str:
    key = normalize(nome)
    q = db.query(models.Playlist.id).filter(models.Playlist.nome_normalizado == key)
    if ignore_id is not None:
        q = q.filter(models.Playlist.id != ignore_id)
    if q.first():
        raise HTTPException(status_code=409, detail="Já existe uma playlist com esse nome.")
    return key


def _summaries(db: Session, playlists: List[models.Playlist]) -> List[PlaylistSummary]:
    ids = [p.id for p in playlists]
    stats: Dict[int, tuple] = {}
    covers: Dict[int, int] = {}
    if ids:
        for pid, n, dur in (
            db.query(models.PlaylistTrack.playlist_id, func.count(models.PlaylistTrack.id), func.coalesce(func.sum(models.Track.duracao_segundos), 0))
            .join(models.Track, models.Track.id == models.PlaylistTrack.track_id)
            .filter(models.PlaylistTrack.playlist_id.in_(ids), *_visible)
            .group_by(models.PlaylistTrack.playlist_id)
        ):
            stats[pid] = (n, float(dur or 0))
        for pid, album_id in (
            db.query(models.PlaylistTrack.playlist_id, models.Track.album_id)
            .join(models.Track, models.Track.id == models.PlaylistTrack.track_id)
            .join(models.Album, models.Album.id == models.Track.album_id)
            .filter(models.PlaylistTrack.playlist_id.in_(ids), models.Album.capa_caminho.isnot(None), *_visible)
            .order_by(models.PlaylistTrack.playlist_id, models.PlaylistTrack.posicao)
        ):
            covers.setdefault(pid, album_id)
    return [
        PlaylistSummary(
            id=p.id, nome=p.nome, descricao=p.descricao, updated_at=p.updated_at,
            total_faixas=stats.get(p.id, (0, 0))[0], duracao_total=round(stats.get(p.id, (0, 0))[1], 1),
            capa_album_id=covers.get(p.id),
        )
        for p in playlists
    ]


def _renumber(pl: models.Playlist) -> None:
    for i, e in enumerate(sorted(pl.entries, key=lambda e: e.posicao)):
        e.posicao = i


@router.get("", response_model=List[PlaylistSummary])
def list_playlists(db: Session = Depends(get_db)):
    """Playlists, da mais recentemente alterada para a mais antiga."""
    rows = db.query(models.Playlist).order_by(models.Playlist.updated_at.desc(), models.Playlist.id.desc()).all()
    return _summaries(db, rows)


@router.post("", response_model=PlaylistSummary, status_code=201)
def create_playlist(
    payload: PlaylistCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: Optional[models.User] = Depends(require_user_if_protected),
):
    nome = _clean_name(payload.nome)
    pl = models.Playlist(nome=nome, nome_normalizado=_ensure_unique(db, nome), descricao=(payload.descricao or "").strip() or None)
    db.add(pl)
    db.commit()
    db.refresh(pl)
    audit.record(db, "playlist_created", username=user.username if user else None, target=pl.nome, ip=client_ip(request))
    return _summaries(db, [pl])[0]


@router.get("/{playlist_id}", response_model=PlaylistDetail)
def get_playlist(playlist_id: int, db: Session = Depends(get_db)):
    pl = _get(db, playlist_id)
    entries = (
        db.query(models.PlaylistTrack)
        .join(models.Track, models.Track.id == models.PlaylistTrack.track_id)
        .options(
            joinedload(models.PlaylistTrack.track).joinedload(models.Track.artista),
            joinedload(models.PlaylistTrack.track).joinedload(models.Track.album).joinedload(models.Album.artista),
        )
        .filter(models.PlaylistTrack.playlist_id == pl.id, *_visible)
        .order_by(models.PlaylistTrack.posicao)
        .all()
    )
    summary = _summaries(db, [pl])[0]
    return PlaylistDetail(
        **summary.model_dump(),
        itens=[PlaylistItem(entry_id=e.id, posicao=e.posicao, track=e.track) for e in entries],
    )


@router.patch("/{playlist_id}", response_model=PlaylistSummary)
def update_playlist(
    playlist_id: int,
    payload: PlaylistUpdate,
    request: Request,
    db: Session = Depends(get_db),
    user: Optional[models.User] = Depends(require_user_if_protected),
):
    pl = _get(db, playlist_id)
    old = pl.nome
    if payload.nome is not None:
        nome = _clean_name(payload.nome)
        pl.nome_normalizado = _ensure_unique(db, nome, ignore_id=pl.id)
        pl.nome = nome
    if "descricao" in payload.model_fields_set:
        pl.descricao = (payload.descricao or "").strip() or None
    db.commit()
    db.refresh(pl)
    detail = {"nome_anterior": old} if old != pl.nome else None
    audit.record(db, "playlist_updated", username=user.username if user else None, target=pl.nome, detail=detail, ip=client_ip(request))
    return _summaries(db, [pl])[0]


@router.delete("/{playlist_id}", status_code=204)
def delete_playlist(
    playlist_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: Optional[models.User] = Depends(require_user_if_protected),
):
    """Apaga só a playlist; as faixas continuam na biblioteca."""
    pl = _get(db, playlist_id)
    nome = pl.nome
    db.delete(pl)
    db.commit()
    audit.record(db, "playlist_deleted", username=user.username if user else None, target=nome, ip=client_ip(request))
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
    pl = _get(db, playlist_id)
    valid = {
        i for (i,) in db.query(models.Track.id).filter(models.Track.id.in_(set(payload.track_ids)), models.Track.is_deleted == False)
    }
    have = {t for (t,) in db.query(models.PlaylistTrack.track_id).filter(models.PlaylistTrack.playlist_id == pl.id)}
    last = db.query(func.max(models.PlaylistTrack.posicao)).filter(models.PlaylistTrack.playlist_id == pl.id).scalar()
    pos = 0 if last is None else last + 1
    added = skipped = 0
    for tid in payload.track_ids:
        if tid not in valid or (payload.skip_existing and tid in have):
            skipped += 1
            continue
        db.add(models.PlaylistTrack(playlist_id=pl.id, track_id=tid, posicao=pos))
        have.add(tid)
        pos += 1
        added += 1
    pl.updated_at = func.now()
    db.commit()
    if added:
        audit.record(
            db, "playlist_tracks_added", username=user.username if user else None, target=pl.nome,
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
    pl = _get(db, playlist_id)
    entry = db.get(models.PlaylistTrack, entry_id)
    if entry is None or entry.playlist_id != pl.id:
        raise HTTPException(status_code=404, detail="Faixa não está nesta playlist.")
    pl.entries.remove(entry)
    db.flush()
    _renumber(pl)
    pl.updated_at = func.now()
    db.commit()
    return Response(status_code=204)


@router.put("/{playlist_id}/order", status_code=204)
def reorder(
    playlist_id: int,
    payload: PlaylistOrder,
    db: Session = Depends(get_db),
    _user: Optional[models.User] = Depends(require_user_if_protected),
):
    """Nova ordem: `entry_ids` com todas as entradas visíveis da playlist, na ordem desejada.

    Entradas escondidas (faixa na lixeira) mantêm a posição relativa depois das visíveis.
    """
    pl = _get(db, playlist_id)
    visible_ids = {
        i for (i,) in db.query(models.PlaylistTrack.id)
        .join(models.Track, models.Track.id == models.PlaylistTrack.track_id)
        .filter(models.PlaylistTrack.playlist_id == pl.id, *_visible)
    }
    if len(payload.entry_ids) != len(set(payload.entry_ids)) or set(payload.entry_ids) != visible_ids:
        raise HTTPException(status_code=400, detail="A lista deve conter exatamente as faixas da playlist, sem repetir.")
    hidden = [e for e in pl.entries if e.id not in visible_ids]
    by_id = {e.id: e for e in pl.entries}
    for i, e in enumerate([by_id[i] for i in payload.entry_ids] + hidden):
        e.posicao = i
    pl.updated_at = func.now()
    db.commit()
    return Response(status_code=204)
