from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class NowPlayingBeat(BaseModel):
    device_id: str = Field(min_length=8, max_length=64)
    device_name: Optional[str] = Field(None, max_length=80)
    track_id: Optional[int] = None
    play_id: Optional[str] = Field(None, max_length=64)  # muda a cada faixa que começa (inclusive "repetir uma")
    playing: bool = False
    position: float = Field(0, ge=0)
    duration: Optional[float] = Field(None, ge=0)


class NowPlayingTrack(BaseModel):
    id: int
    titulo: str
    artista_nome: Optional[str] = None
    album_titulo: Optional[str] = None
    album_id: Optional[int] = None
    has_cover: bool = False


class NowPlayingRead(BaseModel):
    device_id: str
    device_name: str
    playing: bool
    position: float  # já estimada até agora, se estiver tocando
    duration: Optional[float] = None
    updated_at: datetime
    track: NowPlayingTrack
