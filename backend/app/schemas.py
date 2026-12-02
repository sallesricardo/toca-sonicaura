from datetime import datetime
from enum import Enum
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field, field_validator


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
    role: str = "user"
    created_at: datetime


class UserListItem(UserRead):
    # Última entrada do log de atividade feita por este usuário (None = nenhuma registrada ainda)
    last_activity: Optional[datetime] = None


class AdminUserCreate(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=8, max_length=200)
    role: str = "user"


class AdminUserUpdate(BaseModel):
    role: Optional[str] = None
    is_active: Optional[bool] = None
    password: Optional[str] = Field(None, min_length=8, max_length=200)


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=200)
    new_password: str = Field(min_length=8, max_length=200)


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
    kind: str = "scan"  # scan | detect
    phase: Optional[str] = None  # scan | duplicates
    scanned: int = 0  # arquivos de áudio encontrados no scan
    duplicate_groups: int = 0
    duplicate_tracks: int = 0
    fingerprint_enabled: bool = False
    fatal_error: Optional[str] = None
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None


class HealthRead(BaseModel):
    status: str
    service: str
    auth_required: bool = False
    login_required: bool = False  # a tela de login vem antes de tudo
    registration_open: bool = True


class AuditRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: Optional[datetime] = None
    username: Optional[str] = None
    action: str
    target: Optional[str] = None
    detail: Optional[dict] = None
    ip: Optional[str] = None


class AuditPage(BaseModel):
    total: int
    items: List[AuditRead]


class DuplicateGroup(BaseModel):
    original: TrackRead  # faixa recomendada (melhor qualidade)
    duplicates: List[TrackRead]


class ResolveAction(str, Enum):
    keep = "keep"  # mantém a recomendada, duplicata vai para a lixeira
    invert = "invert"  # mantém a duplicata, a recomendada vai para a lixeira
    ignore = "ignore"  # falso positivo: mantém ambas


class ResolveRequest(BaseModel):
    action: ResolveAction


class ResolveResult(BaseModel):
    action: ResolveAction
    kept_track_id: Optional[int] = None
    trashed_track_id: Optional[int] = None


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


class ArtistSuggestion(BaseModel):
    id: int
    nome: str
    total_faixas: int


class AlbumSuggestion(BaseModel):
    id: int
    titulo: str
    artista_nome: Optional[str] = None
    total_faixas: int


class SuggestionsRead(BaseModel):
    artistas: List[ArtistSuggestion] = []
    albuns: List[AlbumSuggestion] = []


class TrashItemRead(BaseModel):
    id: int  # id do item da lixeira (usado em /api/trash/{id})
    track_id: int
    titulo: str
    artista_nome: Optional[str] = None
    album_titulo: Optional[str] = None
    formato: Optional[str] = None
    tamanho_bytes: Optional[int] = None
    caminho_original: str
    data_exclusao: datetime
    arquivo_na_lixeira: bool  # False se o arquivo sumiu da pasta da lixeira


class RestoreResult(BaseModel):
    track_id: int
    caminho_arquivo: str
    renomeado: bool  # o caminho original estava ocupado e foi usado outro nome


class OrganizeRequest(BaseModel):
    template: Optional[str] = Field(None, max_length=500)
    # Obrigatório com dry_run=false: o plan_hash devolvido pela pré-visualização
    plan_hash: Optional[str] = None


class OrganizeMove(BaseModel):
    track_id: int
    titulo: str
    de: str
    para: str
    status: str  # move | conflict
    motivo: Optional[str] = None


class OrganizeResult(BaseModel):
    dry_run: bool
    template: str
    plan_hash: str
    total: int
    to_move: int
    unchanged: int
    conflicts: int
    external: int  # faixas fora do MUSIC_DIR (não são mexidas)
    moves: List[OrganizeMove]  # só as que mudam ou conflitam
    executed: bool = False
    moved: int = 0


class ArtistListItem(BaseModel):
    id: int
    nome: str
    total_albuns: int
    total_faixas: int


class AlbumListItem(BaseModel):
    id: int
    titulo: str
    artista_nome: Optional[str] = None
    ano: Optional[int] = None
    total_faixas: int
    duracao_total: float
    has_cover: bool


class CountItem(BaseModel):
    valor: str
    total: int


class StatsRead(BaseModel):
    total_faixas: int
    total_artistas: int
    total_albuns: int
    duracao_total: float
    tamanho_total: int
    formatos: List[CountItem]
    generos: List[CountItem]
    anos: List[CountItem]
    grupos_duplicatas: int
    itens_lixeira: int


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


class AuditSummary(BaseModel):
    total: int
    oldest: Optional[datetime] = None
    newest: Optional[datetime] = None
    by_action: dict = {}
    play_retention_days: int
    retention_days: int


class AuditPurgeRequest(BaseModel):
    older_than_days: int = Field(ge=1, le=3650)
    scope: str = Field("plays", pattern="^(plays|all)$")  # só "começou a ouvir", ou tudo
    dry_run: bool = True  # por padrão só conta; a tela confirma antes de apagar


class AuditPurgeResult(BaseModel):
    plays: int
    others: int
    deleted: bool


def _http_url(value: Optional[str]) -> Optional[str]:
    """Links só podem ser http(s): o front os exibe como <a href> (nada de javascript:)."""
    if value is None:
        return None
    value = value.strip()
    if not value:
        return None
    if not value.lower().startswith(("http://", "https://")):
        raise ValueError("O link precisa começar com http:// ou https://")
    return value


class LicenseBase(BaseModel):
    nome: str = Field(min_length=1, max_length=200)
    url: Optional[str] = Field(None, max_length=1000)
    texto_exibicao: Optional[str] = Field(None, max_length=2000)

    @field_validator("url")
    @classmethod
    def _check_url(cls, v: Optional[str]) -> Optional[str]:
        return _http_url(v)


class LicenseCreate(LicenseBase):
    codigo: str = Field(min_length=1, max_length=50)


class LicenseUpdate(BaseModel):
    nome: Optional[str] = Field(None, min_length=1, max_length=200)
    url: Optional[str] = Field(None, max_length=1000)
    texto_exibicao: Optional[str] = Field(None, max_length=2000)

    @field_validator("url")
    @classmethod
    def _check_url(cls, v: Optional[str]) -> Optional[str]:
        return _http_url(v)


class LicenseRead(LicenseBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    codigo: str
    em_uso: int = 0  # quantas faixas usam


class TrackLicenseUpdate(BaseModel):
    """Só os campos enviados mudam; `licenca_id: null` remove a licença."""

    model_config = ConfigDict(extra="forbid")

    editavel: bool = True
    licenca_id: Optional[int] = None
    url_origem: Optional[str] = Field(None, max_length=1000)

    @field_validator("url_origem")
    @classmethod
    def _check_url(cls, v: Optional[str]) -> Optional[str]:
        return _http_url(v)
