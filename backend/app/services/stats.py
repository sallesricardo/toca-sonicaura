"""Estatísticas do catálogo, do disco e do banco para a tela de administração.

Só leitura: consultas agregadas pelo ORM e a soma do tamanho de algumas pastas. Nenhum arquivo é alterado."""
import os
import shutil
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple

from sqlalchemy import func
from sqlalchemy.orm import Session

from app import models
from app.config import get_settings
from app.database import Base, engine
from app.schemas import (
    DatabaseStats, FormatStat, LastScan, LibraryStats, NameCount, AdminStats, StorageStats, TableCount,
    TopPlayed, UsageStats,
)

TOP = 10


def _dir_usage(path: str) -> Tuple[int, int]:
    """(bytes, arquivos) de uma pasta, sem seguir links; 0 se não existir."""
    total = files = 0
    for root, _dirs, names in os.walk(path):
        for name in names:
            try:
                total += os.lstat(os.path.join(root, name)).st_size
                files += 1
            except OSError:
                continue
    return total, files


def _database_bytes(db: Session) -> Optional[int]:
    if engine.dialect.name == "sqlite":
        path = engine.url.database
        return os.path.getsize(path) if path and os.path.exists(path) else None
    if engine.dialect.name == "postgresql":
        return db.query(func.pg_database_size(func.current_database())).scalar()
    return None


def _storage(db: Session) -> StorageStats:
    settings = get_settings()
    music = os.path.abspath(settings.MUSIC_DIR)
    trash_bytes, trash_files = _dir_usage(os.path.abspath(settings.TRASH_DIR))
    covers_bytes, covers_files = _dir_usage(os.path.abspath(settings.COVERS_DIR))
    total = free = None
    for probe in (music, os.path.dirname(music)):
        if os.path.isdir(probe):
            usage = shutil.disk_usage(probe)
            total, free = usage.total, usage.free
            break
    return StorageStats(
        pasta_musicas_existe=os.path.isdir(music),
        lixeira_bytes=trash_bytes, lixeira_arquivos=trash_files,
        capas_bytes=covers_bytes, capas_arquivos=covers_files,
        banco_bytes=_database_bytes(db), disco_total_bytes=total, disco_livre_bytes=free,
    )


def _database(db: Session) -> DatabaseStats:
    tables = [
        TableCount(tabela=m.class_.__tablename__, registros=db.query(func.count()).select_from(m.class_).scalar() or 0)
        for m in Base.registry.mappers
    ]
    tables.sort(key=lambda t: (-t.registros, t.tabela))
    return DatabaseStats(motor=engine.dialect.name, total_registros=sum(t.registros for t in tables), tabelas=tables)


def _count(db: Session, model, *filters) -> int:
    return db.query(func.count()).select_from(model).filter(*filters).scalar() or 0


def collect(db: Session) -> AdminStats:
    T = models.Track
    live = (T.is_deleted == False, T.is_missing == False, T.kind == "music")  # noqa: E712

    sums = db.query(func.count(T.id), func.coalesce(func.sum(T.tamanho_bytes), 0),
                    func.coalesce(func.sum(T.duracao_segundos), 0.0), func.avg(T.bitrate)).filter(*live).one()
    library = LibraryStats(
        arquivos=sums[0], bytes=int(sums[1]), duracao_segundos=float(sums[2]),
        bitrate_medio_kbps=round(sums[3]) if sums[3] else None,
        ausentes=_count(db, T, T.is_deleted == False, T.is_missing == True, T.kind == "music"),  # noqa: E712
        na_lixeira=_count(db, T, T.is_deleted == True, T.kind == "music"),  # noqa: E712
        duplicadas=_count(db, T, *live, T.duplicate_of_id.isnot(None), T.is_duplicate_resolved == False),  # noqa: E712
        artistas=db.query(func.count(func.distinct(T.artista_id))).filter(*live).scalar() or 0,
        albuns=db.query(func.count(func.distinct(T.album_id))).filter(*live).scalar() or 0,
        albuns_com_capa=(
            db.query(func.count(models.Album.id))
            .filter(models.Album.capa_caminho.isnot(None), models.Album.id.in_(db.query(T.album_id).filter(*live, T.album_id.isnot(None))))
            .scalar() or 0
        ),
        generos=db.query(func.count(func.distinct(T.genero))).filter(*live, T.genero.isnot(None), T.genero != "").scalar() or 0,
        com_licenca=_count(db, T, *live, T.licenca_id.isnot(None)),
        sem_licenca=_count(db, T, *live, T.licenca_id.is_(None)),
        bloqueadas_para_edicao=_count(db, T, *live, T.editavel == False),  # noqa: E712
    )

    formats = [
        FormatStat(formato=(f or "desconhecido").lower(), faixas=n, bytes=int(b))
        for f, n, b in db.query(T.formato, func.count(T.id), func.coalesce(func.sum(T.tamanho_bytes), 0))
        .filter(*live).group_by(T.formato).order_by(func.count(T.id).desc()).all()
    ]

    decades: dict = {}
    for year, n in db.query(T.ano, func.count(T.id)).filter(*live).group_by(T.ano).all():
        label = f"{year // 10 * 10}s" if year and year > 0 else "sem ano"
        decades[label] = decades.get(label, 0) + n
    decade_list = [NameCount(nome=k, faixas=v) for k, v in sorted(decades.items(), key=lambda kv: (kv[0] == "sem ano", kv[0]))]

    genres = [
        NameCount(nome=g, faixas=n)
        for g, n in db.query(T.genero, func.count(T.id)).filter(*live, T.genero.isnot(None), T.genero != "")
        .group_by(T.genero).order_by(func.count(T.id).desc(), T.genero).limit(TOP).all()
    ]
    artists = [
        NameCount(nome=nome, faixas=n)
        for nome, n in db.query(models.Artist.nome, func.count(T.id)).join(T, T.artista_id == models.Artist.id)
        .filter(*live).group_by(models.Artist.id, models.Artist.nome)
        .order_by(func.count(T.id).desc(), models.Artist.nome).limit(TOP).all()
    ]

    now = datetime.now(timezone.utc)
    P = models.TrackPlay
    users = models.User
    usage = UsageStats(
        usuarios=_count(db, users), usuarios_ativos=_count(db, users, users.is_active == True),  # noqa: E712
        administradores=_count(db, users, users.role == "admin"),
        reproducoes=_count(db, P),
        reproducoes_7_dias=_count(db, P, P.played_at >= now - timedelta(days=7)),
        reproducoes_30_dias=_count(db, P, P.played_at >= now - timedelta(days=30)),
        playlists=_count(db, models.Playlist), favoritas=_count(db, models.Favorite),
        letras_guardadas=_count(db, models.TrackLyrics), filas_salvas=_count(db, models.UserQueue),
        registros_de_auditoria=_count(db, models.AuditLog),
    )

    top = [
        TopPlayed(track_id=tid, titulo=titulo, artista=artista, reproducoes=n)
        for tid, titulo, artista, n in db.query(T.id, T.titulo, models.Artist.nome, func.count(P.id))
        .join(P, P.track_id == T.id).outerjoin(models.Artist, T.artista_id == models.Artist.id)
        .filter(*live).group_by(T.id, T.titulo, models.Artist.nome)
        .order_by(func.count(P.id).desc(), T.titulo).limit(5).all()
    ]

    run = db.query(models.ScanRun).filter(models.ScanRun.kind == "scan").order_by(models.ScanRun.started_at.desc()).first()
    last = LastScan(
        tipo=run.kind, estado=run.state, iniciado_em=run.started_at, terminado_em=run.finished_at,
        novos=run.added, atualizados=run.updated, ausentes=run.missing, erros=run.error_count,
    ) if run else None

    return AdminStats(
        gerado_em=now, biblioteca=library, formatos=formats, decadas=decade_list, generos=genres, artistas=artists,
        armazenamento=_storage(db), banco=_database(db), uso=usage, mais_tocadas=top, ultimo_scan=last,
    )
