from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict


class UserBase(BaseModel):
    username: str


class UserCreate(UserBase):
    password: str


class UserLogin(UserBase):
    password: str


class UserRead(UserBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    is_active: bool
    created_at: datetime


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    username: Optional[str] = None


class TrackBase(BaseModel):
    titulo: str
    artista_id: Optional[int] = None
    album_id: Optional[int] = None
    numero_faixa: Optional[int] = None
    genero: Optional[str] = None
    ano: Optional[int] = None
    caminho_arquivo: str
    formato: Optional[str] = None
    bitrate: Optional[int] = None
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
    artista_nome: Optional[str] = None
    album_titulo: Optional[str] = None
    file_hash: Optional[str] = None
    partial_hash: Optional[str] = None
    fingerprint: Optional[str] = None
    duplicate_of_id: Optional[int] = None
    duplicate_method: Optional[str] = None
    duplicate_confidence: Optional[float] = None
    is_duplicate_resolved: bool = False
    is_deleted: bool = False
    is_missing: bool = False
    created_at: datetime
    updated_at: Optional[datetime] = None


class ScanRequest(BaseModel):
    music_dir: Optional[str] = None


class ScanStatus(BaseModel):
    id: Optional[str] = None
    state: str  # idle | running | completed | failed
    music_dir: Optional[str] = None
    total: int = 0
    processed: int = 0
    added: int = 0
    updated: int = 0
    unchanged: int = 0
    missing: int = 0
    error_count: int = 0
    errors: List[str] = []
    current_file: Optional[str] = None
    fatal_error: Optional[str] = None
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None


class HealthRead(BaseModel):
    status: str
    service: str
