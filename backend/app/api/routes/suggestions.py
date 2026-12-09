from difflib import SequenceMatcher
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import models
from app.database import get_db
from app.schemas import AlbumSuggestion, ArtistSuggestion, SuggestionsRead
from app.services.constants import UNKNOWN_ALBUM, UNKNOWN_ARTIST
from app.services.text import normalize

router = APIRouter(prefix="/suggestions", tags=["suggestions"])


def score(query_norm: str, name: str) -> float:
    """0 = sem relação. Prefixo > contém > parecido (erro de digitação)."""
    n = normalize(name)
    if n == query_norm:
        return 1.0
    if n.startswith(query_norm):
        return 0.95
    if query_norm in n:
        return 0.85
    # Parecido: compara com o nome todo e com janelas de palavras do mesmo tamanho da
    # consulta, para que "beatels" ache "The Beatles" apesar do "The"
    words, k = n.split(), len(query_norm.split())
    windows = [n] + [" ".join(words[i : i + k]) for i in range(max(1, len(words) - k + 1))]
    ratio = max(SequenceMatcher(None, query_norm, w).ratio() for w in windows)
    return ratio * 0.8 if ratio >= 0.72 else 0.0


@router.get("", response_model=SuggestionsRead)
def suggestions(
    q: str = Query(..., min_length=1, max_length=100),
    tipo: Literal["artista", "album", "todos"] = "todos",
    limit: int = Query(8, ge=1, le=50),
    db: Session = Depends(get_db),
):
    """Artistas e álbuns já existentes na biblioteca que combinam com `q`.

    Ignora acentos e maiúsculas e tolera pequenos erros de digitação.
    Só considera quem tem ao menos uma faixa ativa.
    """
    qn = normalize(q)
    active = (models.Track.is_deleted == False, models.Track.is_missing == False, models.Track.kind == "music")
    out = SuggestionsRead()

    if tipo in ("artista", "todos"):
        rows = (
            db.query(models.Artist.id, models.Artist.nome, func.count(models.Track.id))
            .join(models.Track, models.Track.artista_id == models.Artist.id)
            .filter(*active, models.Artist.nome != UNKNOWN_ARTIST)
            .group_by(models.Artist.id, models.Artist.nome)
            .all()
        )
        ranked = sorted(
            ((score(qn, nome), n, id_, nome) for id_, nome, n in rows if score(qn, nome) > 0),
            key=lambda r: (-r[0], -r[1], r[3].lower()),
        )
        out.artistas = [
            ArtistSuggestion(id=i, nome=nome, total_faixas=n) for _, n, i, nome in ranked[:limit]
        ]

    if tipo in ("album", "todos"):
        rows = (
            db.query(models.Album.id, models.Album.titulo, models.Artist.nome, func.count(models.Track.id))
            .join(models.Track, models.Track.album_id == models.Album.id)
            .outerjoin(models.Artist, models.Album.artista_id == models.Artist.id)
            .filter(*active, models.Album.titulo != UNKNOWN_ALBUM)
            .group_by(models.Album.id, models.Album.titulo, models.Artist.nome)
            .all()
        )
        ranked = sorted(
            ((score(qn, t), n, id_, t, a) for id_, t, a, n in rows if score(qn, t) > 0),
            key=lambda r: (-r[0], -r[1], r[3].lower()),
        )
        out.albuns = [
            AlbumSuggestion(id=i, titulo=t, artista_nome=a, total_faixas=n)
            for _, n, i, t, a in ranked[:limit]
        ]
    return out
