from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field
from app.schemas.track import TrackRead


class PlaylistCreate(BaseModel):
    nome: str = Field(min_length=1, max_length=200)
    descricao: Optional[str] = Field(None, max_length=2000)


class PlaylistUpdate(BaseModel):
    nome: Optional[str] = Field(None, min_length=1, max_length=200)
    descricao: Optional[str] = Field(None, max_length=2000)


class PlaylistSummary(BaseModel):
    id: int
    nome: str
    descricao: Optional[str] = None
    total_faixas: int = 0
    duracao_total: float = 0
    capa_album_id: Optional[int] = None  # álbum da primeira faixa que tem capa
    updated_at: datetime


class PlaylistItem(BaseModel):
    entry_id: int
    posicao: int
    track: TrackRead


class PlaylistDetail(PlaylistSummary):
    itens: List[PlaylistItem] = []


class PlaylistAddTracks(BaseModel):
    track_ids: List[int] = Field(min_length=1, max_length=5000)
    skip_existing: bool = True  # faixas que já estão na playlist são ignoradas


class PlaylistAddResult(BaseModel):
    added: int
    skipped: int


class PlaylistOrder(BaseModel):
    entry_ids: List[int]
