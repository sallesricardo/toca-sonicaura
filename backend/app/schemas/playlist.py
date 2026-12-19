from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field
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
    tamanho_total: int = 0  # soma dos arquivos, em bytes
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


class PlaylistExportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    subpasta: Optional[str] = Field(None, max_length=200, description="Subpasta dentro de EXPORT_DIR (padrão: nome da playlist)")
    numerar: bool = True  # «01 - Artista - Título.ext»: mantém a ordem em aparelhos que listam por nome
    m3u: bool = True  # cria também um arquivo .m3u8 com a ordem
    converter: bool = False  # converte para MP3 o que não for MP3 (os originais não mudam)
    qualidade: str = Field("256", pattern=r"^(128|192|256|320|v0)$", description="kbps do MP3, ou v0 (VBR)")


class ExportInfo(BaseModel):
    raiz: str
    existe: bool
    livre_bytes: Optional[int] = None
    subpastas: List[str] = []


class ExportJobRead(BaseModel):
    id: str
    playlist_id: int
    playlist_nome: str
    destino: str
    state: str  # running | completed | failed | cancelled
    total: int
    processed: int
    copiadas: int
    ignoradas: int  # já estavam lá com o mesmo tamanho
    convertidas: int = 0  # das copiadas, quantas foram convertidas para MP3
    qualidade: Optional[str] = None
    bytes_copiados: int
    bytes_total: int  # o que precisava ser copiado quando começou
    arquivo_atual: Optional[str] = None
    erros: List[str] = []
    erro_fatal: Optional[str] = None
    m3u: Optional[str] = None
    started_at: datetime
    finished_at: Optional[datetime] = None
