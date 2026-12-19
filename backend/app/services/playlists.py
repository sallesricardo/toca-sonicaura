"""Regras de playlists (sem HTTP): nomes, resumos, inclusão, remoção e reordenação."""
from typing import Dict, List, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app import models
from app.schemas import PlaylistCreate, PlaylistDetail, PlaylistItem, PlaylistSummary, PlaylistUpdate
from app.services.errors import Conflict, DomainError, Invalid, NotFound
from app.services.text import normalize

# Faixas na lixeira (ou cujo arquivo sumiu) não aparecem nem contam; ficam guardadas e
# voltam à playlist se a faixa for restaurada.
_visible = (models.Track.is_deleted == False, models.Track.is_missing == False)


def get_playlist(db: Session, playlist_id: int) -> models.Playlist:
    pl = db.get(models.Playlist, playlist_id)
    if pl is None:
        raise NotFound("Playlist não encontrada.")
    return pl


def _clean_name(nome: str) -> str:
    nome = " ".join(nome.split())
    if not nome:
        raise Invalid("Dê um nome à playlist.")
    return nome


def _ensure_unique(db: Session, nome: str, ignore_id: Optional[int] = None) -> str:
    key = normalize(nome)
    q = db.query(models.Playlist.id).filter(models.Playlist.nome_normalizado == key)
    if ignore_id is not None:
        q = q.filter(models.Playlist.id != ignore_id)
    if q.first():
        raise Conflict("Já existe uma playlist com esse nome.")
    return key


def summaries(db: Session, playlists: List[models.Playlist]) -> List[PlaylistSummary]:
    ids = [p.id for p in playlists]
    stats: Dict[int, tuple] = {}
    sizes: Dict[int, int] = {}
    covers: Dict[int, int] = {}
    if ids:
        for pid, n, dur, size in (
            db.query(
                models.PlaylistTrack.playlist_id, func.count(models.PlaylistTrack.id),
                func.coalesce(func.sum(models.Track.duracao_segundos), 0), func.coalesce(func.sum(models.Track.tamanho_bytes), 0),
            )
            .join(models.Track, models.Track.id == models.PlaylistTrack.track_id)
            .filter(models.PlaylistTrack.playlist_id.in_(ids), *_visible)
            .group_by(models.PlaylistTrack.playlist_id)
        ):
            stats[pid] = (n, float(dur or 0))
            sizes[pid] = int(size or 0)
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
            tamanho_total=sizes.get(p.id, 0), capa_album_id=covers.get(p.id),
        )
        for p in playlists
    ]


def list_summaries(db: Session) -> List[PlaylistSummary]:
    """Playlists, da mais recentemente alterada para a mais antiga."""
    rows = db.query(models.Playlist).order_by(models.Playlist.updated_at.desc(), models.Playlist.id.desc()).all()
    return summaries(db, rows)


def create_playlist(db: Session, payload: PlaylistCreate) -> models.Playlist:
    nome = _clean_name(payload.nome)
    pl = models.Playlist(nome=nome, nome_normalizado=_ensure_unique(db, nome), descricao=(payload.descricao or "").strip() or None)
    db.add(pl)
    db.commit()
    db.refresh(pl)
    return pl


def detail(db: Session, pl: models.Playlist) -> PlaylistDetail:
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
    return PlaylistDetail(
        **summaries(db, [pl])[0].model_dump(),
        itens=[PlaylistItem(entry_id=e.id, posicao=e.posicao, track=e.track) for e in entries],
    )


def update_playlist(db: Session, pl: models.Playlist, payload: PlaylistUpdate) -> Optional[str]:
    """Aplica nome/descrição. Devolve o nome anterior se o nome mudou (para a auditoria)."""
    old = pl.nome
    if payload.nome is not None:
        nome = _clean_name(payload.nome)
        pl.nome_normalizado = _ensure_unique(db, nome, ignore_id=pl.id)
        pl.nome = nome
    if "descricao" in payload.model_fields_set:
        pl.descricao = (payload.descricao or "").strip() or None
    db.commit()
    db.refresh(pl)
    return old if old != pl.nome else None


def delete_playlist(db: Session, pl: models.Playlist) -> None:
    db.delete(pl)
    db.commit()


def add_tracks(db: Session, pl: models.Playlist, track_ids: List[int], skip_existing: bool) -> tuple:
    """Acrescenta ao final, na ordem recebida. Ids inexistentes ou na lixeira são ignorados.
    Devolve `(adicionadas, ignoradas)`."""
    valid = {
        i for (i,) in db.query(models.Track.id).filter(models.Track.id.in_(set(track_ids)), models.Track.is_deleted == False)
    }
    have = {t for (t,) in db.query(models.PlaylistTrack.track_id).filter(models.PlaylistTrack.playlist_id == pl.id)}
    last = db.query(func.max(models.PlaylistTrack.posicao)).filter(models.PlaylistTrack.playlist_id == pl.id).scalar()
    pos = 0 if last is None else last + 1
    added = skipped = 0
    for tid in track_ids:
        if tid not in valid or (skip_existing and tid in have):
            skipped += 1
            continue
        db.add(models.PlaylistTrack(playlist_id=pl.id, track_id=tid, posicao=pos))
        have.add(tid)
        pos += 1
        added += 1
    pl.updated_at = func.now()
    db.commit()
    return added, skipped


def remove_entry(db: Session, pl: models.Playlist, entry_id: int) -> None:
    entry = db.get(models.PlaylistTrack, entry_id)
    if entry is None or entry.playlist_id != pl.id:
        raise NotFound("Faixa não está nesta playlist.")
    pl.entries.remove(entry)
    db.flush()
    for i, e in enumerate(sorted(pl.entries, key=lambda e: e.posicao)):
        e.posicao = i
    pl.updated_at = func.now()
    db.commit()


def reorder(db: Session, pl: models.Playlist, entry_ids: List[int]) -> None:
    """Nova ordem com todas as entradas visíveis. Entradas escondidas (faixa na lixeira)
    mantêm a posição relativa depois das visíveis."""
    visible_ids = {
        i for (i,) in db.query(models.PlaylistTrack.id)
        .join(models.Track, models.Track.id == models.PlaylistTrack.track_id)
        .filter(models.PlaylistTrack.playlist_id == pl.id, *_visible)
    }
    if len(entry_ids) != len(set(entry_ids)) or set(entry_ids) != visible_ids:
        raise DomainError("A lista deve conter exatamente as faixas da playlist, sem repetir.")
    hidden = [e for e in pl.entries if e.id not in visible_ids]
    by_id = {e.id: e for e in pl.entries}
    for i, e in enumerate([by_id[i] for i in entry_ids] + hidden):
        e.posicao = i
    pl.updated_at = func.now()
    db.commit()
