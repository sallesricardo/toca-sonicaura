from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict


class TrackBase(BaseModel):
    titulo: str
    artista_id: Optional[int] = None
    album_id: Optional[int] = None
    numero_faixa: Optional[int] = None
    genero: Optional[str] = None
    ano: Optional[int] = None
    caminho_arquivo: str
    formato: Optional[str] = None
    tamanho_bytes: Optional[int] = None
    duracao_segundos: Optional[float] = None


class TrackCreate(TrackBase):
    pass


class TrackUpdate(BaseModel):
    titulo: Optional[str] = None
    artista_id: Optional[int] = None
    album_id: Optional[int] = None
    numero_faixa: Optional[int] = None
    genero: Optional[str] = None
    ano: Optional[int] = None


class TrackRead(TrackBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    file_hash: Optional[str] = None
    partial_hash: Optional[str] = None
    fingerprint: Optional[str] = None
    duplicate_of_id: Optional[int] = None
    duplicate_method: Optional[str] = None
    duplicate_confidence: Optional[float] = None
    trashed_at: Optional[datetime] = None
    trashed_original_path: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None


class HealthRead(BaseModel):
    status: str
    service: str
