from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.track import TrackRead


class PodcastCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: str = Field(..., min_length=8, max_length=2000, description="Endereço do feed (RSS/Atom)")


class PodcastUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ativo: Optional[bool] = None


class PodcastRead(BaseModel):
    id: int
    url: str
    titulo: str
    autor: Optional[str] = None
    descricao: Optional[str] = None
    site: Optional[str] = None
    ativo: bool
    has_cover: bool = False
    verificado_em: Optional[datetime] = None
    proxima_verificacao: Optional[datetime] = None
    erro: Optional[str] = None
    total_episodios: int = 0
    baixados: int = 0
    baixando: int = 0  # downloads em andamento
    nao_ouvidos: int = 0  # baixados que quem pergunta ainda não ouviu
    created_at: datetime


class PodcastCheckResult(BaseModel):
    novos: int
    erro: Optional[str] = None


class EpisodeRead(BaseModel):
    id: int
    podcast_id: int
    titulo: str
    descricao: Optional[str] = None
    publicado_em: Optional[datetime] = None
    duracao_segundos: Optional[float] = None
    status: str  # disponivel | baixando | baixado | erro | removido
    erro: Optional[str] = None
    baixado_em: Optional[datetime] = None
    expira_em: Optional[datetime] = None  # quando o arquivo será apagado pela retenção
    ouvido: bool = False
    track: Optional[TrackRead] = None  # só com o episódio baixado
