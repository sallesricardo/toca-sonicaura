from datetime import datetime
from typing import List, Optional

from sqlalchemy import (
    String,
    Text,
    Integer,
    BigInteger,
    Float,
    Boolean,
    DateTime,
    ForeignKey,
    JSON,
    UniqueConstraint,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    username: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # "admin" ou "user" (ver services/permissions.py)
    role: Mapped[str] = mapped_column(String(20), default="user", server_default="user", nullable=False)
    # Sobe a cada troca de senha: tokens emitidos antes (claim "ver") deixam de valer
    token_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Artist(Base):
    __tablename__ = "artists"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    nome: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    nome_normalizado: Mapped[Optional[str]] = mapped_column(
        String(255), index=True, nullable=True
    )
    # Texto de busca: nome sem acentos/maiúsculas (ver services.text.normalize)
    busca: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    tracks: Mapped[list["Track"]] = relationship(back_populates="artista")
    albums: Mapped[list["Album"]] = relationship(
        order_by=lambda: Album.id, back_populates="artista"
    )


class Album(Base):
    __tablename__ = "albums"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    titulo: Mapped[str] = mapped_column(String(255), nullable=False)
    artista_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("artists.id"), index=True, nullable=True
    )
    ano: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    # Nome do arquivo no cache (COVERS_DIR) ou caminho absoluto de uma capa externa
    capa_caminho: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    # Texto de busca: "título artista-do-álbum" sem acentos/maiúsculas
    busca: Mapped[Optional[str]] = mapped_column(String(600), nullable=True)
    # Já procuramos capa para este álbum (evita reabrir os arquivos a cada scan)
    capa_verificada: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    artista: Mapped[Optional["Artist"]] = relationship(back_populates="albums")
    tracks: Mapped[list["Track"]] = relationship(back_populates="album")


class License(Base):
    """Licença de uso das faixas (ex.: Creative Commons). `texto_exibicao` é o que precisa aparecer
    junto da obra; `url` leva ao texto da licença."""

    __tablename__ = "licenses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    codigo: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    nome: Mapped[str] = mapped_column(String(200), nullable=False)
    url: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    texto_exibicao: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Track(Base):
    __tablename__ = "tracks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    titulo: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    artista_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("artists.id"), index=True, nullable=True
    )
    album_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("albums.id"), index=True, nullable=True
    )
    numero_faixa: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    genero: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    ano: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Texto de busca: "título artista álbum" sem acentos/maiúsculas, mantido por scanner.apply_meta.
    # A busca vira um LIKE no banco, em vez de ler todas as faixas para filtrar em Python.
    busca: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    caminho_arquivo: Mapped[str] = mapped_column(String(1000), nullable=False)

    # Pode ter as tags gravadas pelo app? (False p/ obras de terceiros, p.ex. CC com restrição a derivados)
    editavel: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true(), nullable=False)
    licenca_id: Mapped[Optional[int]] = mapped_column(ForeignKey("licenses.id"), index=True, nullable=True)
    url_origem: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)  # de onde foi baixada
    # o que o próprio arquivo declara (copyright/licença/link), lido no scan; não altera `licenca_id`
    licenca_arquivo: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    formato: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    bitrate: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # kbps
    tamanho_bytes: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    mtime: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # scan incremental
    duracao_segundos: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    file_hash: Mapped[Optional[str]] = mapped_column(String(64), index=True, nullable=True)
    partial_hash: Mapped[Optional[str]] = mapped_column(String(64), index=True, nullable=True)
    fingerprint: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    duplicate_of_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("tracks.id"), index=True, nullable=True
    )
    duplicate_method: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    duplicate_confidence: Mapped[Optional[float]] = mapped_column(Float, default=0.0)
    is_duplicate_resolved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # "music" (biblioteca) ou "podcast" (episódio baixado: fica fora das listas e contagens da música)
    kind: Mapped[str] = mapped_column(String(10), default="music", server_default="music", index=True, nullable=False)

    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    # Arquivo sumiu do disco fora do app (órfão). Reversível: o scan limpa se o arquivo voltar.
    is_missing: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), onupdate=func.now()
    )

    artista: Mapped[Optional["Artist"]] = relationship(back_populates="tracks")
    album: Mapped[Optional["Album"]] = relationship(back_populates="tracks")
    licenca: Mapped[Optional["License"]] = relationship()
    duplicado_de: Mapped[Optional["Track"]] = relationship(
        remote_side=[id], back_populates="duplicados"
    )
    duplicados: Mapped[list["Track"]] = relationship(back_populates="duplicado_de")

    @property
    def artista_nome(self) -> Optional[str]:
        return self.artista.nome if self.artista else None

    @property
    def album_titulo(self) -> Optional[str]:
        return self.album.titulo if self.album else None

    @property
    def album_artista_nome(self) -> Optional[str]:
        return self.album.artista.nome if self.album and self.album.artista else None

    @property
    def licenca_codigo(self) -> Optional[str]:
        return self.licenca.codigo if self.licenca else None

    @property
    def has_cover(self) -> bool:
        return bool(self.album and self.album.capa_caminho)


class TrashedItem(Base):
    __tablename__ = "trashed_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    track_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("tracks.id"), index=True, nullable=False
    )
    caminho_original: Mapped[str] = mapped_column(String(1000), nullable=False)
    caminho_trash: Mapped[str] = mapped_column(String(1000), nullable=False)
    acao: Mapped[str] = mapped_column(String(50), default="trashed", nullable=False)
    data_exclusao: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    data_restauracao: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    track: Mapped["Track"] = relationship()


class AuditLog(Base):
    """Registro de logins e ações administrativas (usuário é um snapshot, sem FK)."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
    username: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    action: Mapped[str] = mapped_column(String(50), index=True, nullable=False)
    target: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    detail: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON
    ip: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)


class ScanRun(Base):
    """Estado de cada scan/detecção de duplicatas: sobrevive a reinícios do servidor."""

    __tablename__ = "scan_runs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    kind: Mapped[str] = mapped_column(String(20), default="scan")
    state: Mapped[str] = mapped_column(String(20), default="running")
    music_dir: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    phase: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    total: Mapped[int] = mapped_column(Integer, default=0)
    processed: Mapped[int] = mapped_column(Integer, default=0)
    added: Mapped[int] = mapped_column(Integer, default=0)
    updated: Mapped[int] = mapped_column(Integer, default=0)
    unchanged: Mapped[int] = mapped_column(Integer, default=0)
    missing: Mapped[int] = mapped_column(Integer, default=0)
    error_count: Mapped[int] = mapped_column(Integer, default=0)
    errors: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON
    current_file: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    scanned: Mapped[int] = mapped_column(Integer, default=0)
    duplicate_groups: Mapped[int] = mapped_column(Integer, default=0)
    duplicate_tracks: Mapped[int] = mapped_column(Integer, default=0)
    fingerprint_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    fatal_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class Playlist(Base):
    """Lista de faixas nomeada e ordenada, mantida pela pessoa (a fila de reprodução é temporária)."""

    __tablename__ = "playlists"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    nome: Mapped[str] = mapped_column(String(200), nullable=False)
    nome_normalizado: Mapped[str] = mapped_column(String(200), unique=True, index=True, nullable=False)
    descricao: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    entries: Mapped[List["PlaylistTrack"]] = relationship(
        back_populates="playlist", cascade="all, delete-orphan", order_by="PlaylistTrack.posicao"
    )


class PlaylistTrack(Base):
    """Uma faixa dentro de uma playlist (`posicao` é contígua: 0, 1, 2…)."""

    __tablename__ = "playlist_tracks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    playlist_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("playlists.id", ondelete="CASCADE"), index=True, nullable=False
    )
    track_id: Mapped[int] = mapped_column(Integer, ForeignKey("tracks.id"), index=True, nullable=False)
    posicao: Mapped[int] = mapped_column(Integer, nullable=False)
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    playlist: Mapped["Playlist"] = relationship(back_populates="entries")
    track: Mapped["Track"] = relationship()


class TrackPlay(Base):
    """Uma reprodução iniciada (uma linha por vez). Fica fora do log de auditoria para as contagens
    não dependerem da retenção dele. `user_id` é nulo quando o app roda sem login."""

    __tablename__ = "track_plays"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=True
    )
    track_id: Mapped[int] = mapped_column(Integer, ForeignKey("tracks.id"), index=True, nullable=False)
    played_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class TrackLyrics(Base):
    """Letra guardada de uma faixa (buscada no LRCLIB sob demanda). Uma por faixa."""

    __tablename__ = "track_lyrics"

    track_id: Mapped[int] = mapped_column(Integer, ForeignKey("tracks.id", ondelete="CASCADE"), primary_key=True)
    plain: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    synced: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # formato .lrc ("[mm:ss.xx] linha")
    instrumental: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    source: Mapped[str] = mapped_column(String(20), default="lrclib", nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class UserQueue(Base):
    """Fila de reprodução de um usuário (uma por usuário; a última gravação vence). `items` guarda só
    os ids das faixas, na ordem; faixas que sumiram depois são descartadas ao restaurar."""

    __tablename__ = "user_queues"

    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    items: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    current_index: Mapped[int] = mapped_column(Integer, default=-1, nullable=False)
    position: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)  # segundos já tocados da faixa atual
    shuffle: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    repeat: Mapped[str] = mapped_column(String(3), default="off", nullable=False)  # off | all | one
    # de onde o modo aleatório sorteia (filtros da lista que originou a fila); nulo = só a própria fila
    source: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class Favorite(Base):
    """Faixa favorita de um usuário (cada pessoa tem as suas)."""

    __tablename__ = "favorites"
    __table_args__ = (UniqueConstraint("user_id", "track_id", name="uq_favorites_user_track"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    track_id: Mapped[int] = mapped_column(Integer, ForeignKey("tracks.id"), index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Podcast(Base):
    """Feed de podcast cadastrado por um administrador."""

    __tablename__ = "podcasts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    url: Mapped[str] = mapped_column(String(2000), unique=True, nullable=False)
    titulo: Mapped[str] = mapped_column(String(255), nullable=False)
    autor: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    descricao: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    site: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    imagem_url: Mapped[Optional[str]] = mapped_column(String(2000), nullable=True)
    # nome do arquivo da capa no cache (COVERS_DIR); vazio se o feed não tem imagem ou ela falhou
    capa_caminho: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true(), nullable=False)
    # validadores do HTTP: a próxima consulta pergunta "mudou?" em vez de baixar o feed inteiro
    etag: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    last_modified: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    verificado_em: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    proxima_verificacao: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), index=True, nullable=True)
    erro: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    episodes: Mapped[List["PodcastEpisode"]] = relationship(
        back_populates="podcast", cascade="all, delete-orphan", order_by="PodcastEpisode.publicado_em.desc()"
    )


class PodcastEpisode(Base):
    """Episódio de um feed. `status`: disponivel (só no feed), baixando, baixado, erro, removido (passou
    da retenção: o arquivo foi apagado, mas dá para baixar de novo). Baixado, vira uma `Track` (kind podcast)."""

    __tablename__ = "podcast_episodes"
    __table_args__ = (UniqueConstraint("podcast_id", "guid", name="uq_podcast_episode_guid"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    podcast_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("podcasts.id", ondelete="CASCADE"), index=True, nullable=False
    )
    guid: Mapped[str] = mapped_column(String(1000), nullable=False)
    titulo: Mapped[str] = mapped_column(String(500), nullable=False)
    descricao: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    publicado_em: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), index=True, nullable=True)
    audio_url: Mapped[str] = mapped_column(String(2000), nullable=False)
    audio_tipo: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    duracao_segundos: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # declarada no feed
    status: Mapped[str] = mapped_column(String(10), default="disponivel", index=True, nullable=False)
    erro: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    track_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("tracks.id"), index=True, nullable=True)
    baixado_em: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), index=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    podcast: Mapped["Podcast"] = relationship(back_populates="episodes")
    track: Mapped[Optional["Track"]] = relationship()


class EpisodeListen(Base):
    """Episódio que um usuário já ouviu (cada pessoa tem o seu controle)."""

    __tablename__ = "episode_listens"

    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    episode_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("podcast_episodes.id", ondelete="CASCADE"), primary_key=True
    )
    listened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
