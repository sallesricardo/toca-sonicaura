"""Navegação do catálogo: artistas, álbuns e estatísticas da biblioteca."""
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import distinct, func
from sqlalchemy.orm import Session

from app import models
from app.database import get_db
from app.schemas import AlbumListItem, ArtistListItem, CountItem, StatsRead
from app.services.text import normalize

router = APIRouter(tags=["catalog"])

T = models.Track


def _visible():
    return (T.is_deleted == False, T.is_missing == False, T.kind == "music")  # noqa: E712


@router.get("/artists", response_model=List[ArtistListItem])
def list_artists(
    response: Response,
    db: Session = Depends(get_db),
    q: Optional[str] = Query(None, description="Busca no nome (sem acentos/maiúsculas)"),
    sort: str = Query("nome", pattern="^(nome|faixas|albuns)$"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    """Artistas (da faixa) com contagem de álbuns e faixas. Total em `X-Total-Count`."""
    termo = normalize(q) if q else ""
    query = (
        db.query(
            models.Artist.id,
            models.Artist.nome,
            func.count(distinct(T.album_id)),
            func.count(T.id),
        )
        .join(T, T.artista_id == models.Artist.id)
        .filter(*_visible())
    )
    if termo:
        query = query.filter(models.Artist.busca.contains(termo, autoescape=True))
    rows = query.group_by(models.Artist.id, models.Artist.nome).all()
    items = [
        ArtistListItem(id=r[0], nome=r[1], total_albuns=r[2], total_faixas=r[3]) for r in rows
    ]
    if sort == "faixas":
        items.sort(key=lambda a: (-a.total_faixas, normalize(a.nome)))
    elif sort == "albuns":
        items.sort(key=lambda a: (-a.total_albuns, normalize(a.nome)))
    else:
        items.sort(key=lambda a: (normalize(a.nome), a.id))
    response.headers["X-Total-Count"] = str(len(items))
    return items[skip : skip + limit]


@router.get("/albums", response_model=List[AlbumListItem])
def list_albums(
    response: Response,
    db: Session = Depends(get_db),
    q: Optional[str] = Query(None, description="Busca no título ou artista do álbum"),
    artista_id: Optional[int] = Query(
        None, description="Álbuns desse artista (do álbum ou de alguma faixa)"
    ),
    sort: str = Query("titulo", pattern="^(titulo|artista|ano|recentes)$"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
):
    """Álbuns com ao menos uma faixa visível. Total em `X-Total-Count`."""
    query = (
        db.query(
            models.Album,
            func.count(T.id),
            func.coalesce(func.sum(T.duracao_segundos), 0.0),
        )
        .join(T, T.album_id == models.Album.id)
        .filter(*_visible())
        .group_by(models.Album.id)
    )
    if artista_id is not None:
        by_track = db.query(T.album_id).filter(T.artista_id == artista_id, *_visible())
        query = query.filter(
            (models.Album.artista_id == artista_id) | models.Album.id.in_(by_track)
        )
    termo = normalize(q) if q else ""
    if termo:
        query = query.filter(models.Album.busca.contains(termo, autoescape=True))
    rows = query.all()

    def name(a: models.Album) -> str:
        return a.artista.nome if a.artista else ""

    if sort == "artista":
        rows.sort(key=lambda r: (normalize(name(r[0])), normalize(r[0].titulo), r[0].id))
    elif sort == "ano":
        rows.sort(key=lambda r: (r[0].ano is None, r[0].ano or 0, normalize(r[0].titulo)))
    elif sort == "recentes":
        rows.sort(key=lambda r: -r[0].id)
    else:
        rows.sort(key=lambda r: (normalize(r[0].titulo), r[0].id))
    response.headers["X-Total-Count"] = str(len(rows))
    return [
        AlbumListItem(
            id=a.id,
            titulo=a.titulo,
            artista_nome=name(a) or None,
            ano=a.ano,
            total_faixas=n,
            duracao_total=float(dur or 0),
            has_cover=bool(a.capa_caminho),
        )
        for a, n, dur in rows[skip : skip + limit]
    ]


@router.get("/stats", response_model=StatsRead)
def stats(db: Session = Depends(get_db)):
    """Números da biblioteca e valores disponíveis para filtros (formato, gênero, ano)."""
    vis = _visible()
    total, dur, size, artists, albums = db.query(
        func.count(T.id),
        func.coalesce(func.sum(T.duracao_segundos), 0.0),
        func.coalesce(func.sum(T.tamanho_bytes), 0),
        func.count(distinct(T.artista_id)),
        func.count(distinct(T.album_id)),
    ).filter(*vis).one()

    def counts(col, lower: bool = False, numeric: bool = False) -> List[CountItem]:
        expr = func.lower(col) if lower else col
        rows = (
            db.query(expr, func.count(T.id))
            .filter(*vis, col.isnot(None), *([] if numeric else [col != ""]))
            .group_by(expr)
            .order_by(func.count(T.id).desc(), expr)
            .all()
        )
        return [CountItem(valor=str(v), total=n) for v, n in rows]

    anos = counts(T.ano, numeric=True)
    anos.sort(key=lambda c: -int(c.valor))
    pending_groups = (
        db.query(func.count(distinct(T.duplicate_of_id)))
        .filter(*vis, T.duplicate_of_id.isnot(None), T.is_duplicate_resolved == False)  # noqa: E712
        .scalar()
    )
    trashed = (
        db.query(func.count(models.TrashedItem.id))
        .filter(models.TrashedItem.acao == "trashed")
        .scalar()
    )
    return StatsRead(
        total_faixas=total,
        total_artistas=artists,
        total_albuns=albums,
        duracao_total=float(dur or 0),
        tamanho_total=int(size or 0),
        formatos=counts(T.formato, lower=True),
        generos=counts(T.genero),
        anos=anos,
        grupos_duplicatas=pending_groups or 0,
        itens_lixeira=trashed or 0,
    )
