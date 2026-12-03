from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field, field_validator
from app.schemas._validators import http_url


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


class TrackRead(TrackBase):
    model_config = ConfigDict(from_attributes=True)

    editavel: bool = True
    licenca_id: Optional[int] = None
    licenca_codigo: Optional[str] = None
    url_origem: Optional[str] = None

    id: int
    artista_nome: Optional[str] = None
    album_titulo: Optional[str] = None
    album_artista_nome: Optional[str] = None
    has_cover: bool = False
    file_hash: Optional[str] = None
    partial_hash: Optional[str] = None
    duplicate_of_id: Optional[int] = None
    duplicate_method: Optional[str] = None
    duplicate_confidence: Optional[float] = None
    is_duplicate_resolved: bool = False
    is_deleted: bool = False
    is_missing: bool = False
    created_at: datetime
    updated_at: Optional[datetime] = None


class MetadataUpdate(BaseModel):
    """Campos enviados são gravados no arquivo; `null` ou "" apaga a tag."""

    model_config = ConfigDict(extra="forbid")

    titulo: Optional[str] = Field(None, max_length=255)
    artista: Optional[str] = Field(None, max_length=255)
    album: Optional[str] = Field(None, max_length=255)
    album_artista: Optional[str] = Field(None, max_length=255)
    numero_faixa: Optional[int] = Field(None, ge=1, le=9999)
    genero: Optional[str] = Field(None, max_length=100)
    ano: Optional[int] = Field(None, ge=1000, le=2200)


class BulkMetadataUpdate(BaseModel):
    """Aplica os mesmos valores a várias faixas. Só campos que fazem sentido em lote
    (título e nº da faixa são de cada faixa). `null` ou "" apaga a tag."""

    model_config = ConfigDict(extra="forbid")

    ids: List[int] = Field(min_length=1, max_length=200)
    artista: Optional[str] = Field(None, max_length=255)
    album: Optional[str] = Field(None, max_length=255)
    album_artista: Optional[str] = Field(None, max_length=255)
    genero: Optional[str] = Field(None, max_length=100)
    ano: Optional[int] = Field(None, ge=1000, le=2200)


class BulkFailure(BaseModel):
    id: int
    titulo: Optional[str] = None
    error: str


class BulkMetadataResult(BaseModel):
    updated: int
    failed: List[BulkFailure]


class BulkLicenseUpdate(BaseModel):
    """Licença e/ou "editável" para várias faixas. Só os campos enviados mudam; `licenca_id: null`
    remove a licença. O link de origem é de cada faixa e não entra em lote."""

    model_config = ConfigDict(extra="forbid")

    ids: List[int] = Field(min_length=1, max_length=200)
    licenca_id: Optional[int] = None
    editavel: bool = True


class TrackLicenseUpdate(BaseModel):
    """Só os campos enviados mudam; `licenca_id: null` remove a licença."""

    model_config = ConfigDict(extra="forbid")

    editavel: bool = True
    licenca_id: Optional[int] = None
    url_origem: Optional[str] = Field(None, max_length=1000)

    @field_validator("url_origem")
    @classmethod
    def _check_url(cls, v: Optional[str]) -> Optional[str]:
        return http_url(v)
