from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import client_ip, get_optional_user, require_user_if_protected
from app.database import get_db
from app.config import get_settings
from app.services import audit
from app.services.permissions import AUDIT_MANAGE, has_permission
from app.services.track_info import build_info
from app.services.scan_manager import scan_state
from app import models
from app.schemas import BulkFailure, BulkLicenseUpdate, BulkMetadataResult, BulkMetadataUpdate, MetadataUpdate, RandomTracksRequest, TrackLicenseUpdate, TrackRead, TrashItemRead
from app.services.metadata import NotEditableError, update_track_metadata
from app.services.permissions import LIBRARY_MANAGE
from app.api.deps import permission_if_protected
from app.services.text import normalize
from app.services.tracks import UnknownLicenseError, apply_license_changes, get_track as get_track_or_none
from app.services.trash import move_to_trash, undo_move
from app.services.tags import TagWriteError

router = APIRouter(prefix="/tracks", tags=["tracks"])


def _plays_sort(sort: str, desc: bool, only_user_id: Optional[int]):
    """Colunas de ordenação por uso: `tocadas` (nº de reproduções) e `recentes` (última reprodução).
    Quem nunca foi tocada fica sempre no fim da lista, em qualquer sentido."""
    plays = select(
        models.TrackPlay.track_id.label("tid"),
        func.count(models.TrackPlay.id).label("n"),
        func.max(models.TrackPlay.played_at).label("last"),
    ).group_by(models.TrackPlay.track_id)
    if only_user_id is not None:
        plays = plays.where(models.TrackPlay.user_id == only_user_id)
    sub = plays.subquery()
    col = sub.c.n if sort == "tocadas" else sub.c.last
    return sub, [case((col.is_(None), 1), else_=0), col.desc() if desc else col.asc()]


def _order_by(sort: str, order: str, plays_cols=None):
    """Ordenação estável: o critério pedido primeiro, depois o desempate pela ordem natural."""
    desc = order == "desc"
    primary = {
        "artista": [models.Artist.nome, models.Album.titulo, models.Track.numero_faixa, models.Track.titulo],
        "titulo": [models.Track.titulo],
        "album": [models.Album.titulo, models.Track.numero_faixa],
        "ano": [models.Track.ano],
        "duracao": [models.Track.duracao_segundos],
        "adicionada": [models.Track.created_at],
        "tocadas": [], "recentes": [],
    }[sort]
    cols = plays_cols if sort in ("tocadas", "recentes") else [c.desc() if desc else c.asc() for c in primary]
    if sort != "artista":
        cols += [models.Artist.nome, models.Album.titulo, models.Track.numero_faixa, models.Track.titulo]
    return cols + [models.Track.id]


def _apply_filters(db: Session, query, user: Optional[models.User], *, artista_id=None, album_id=None, genero=None,
                   ano=None, formato=None, favoritas=False, q=None):
    """Filtros de lista compartilhados pela listagem e pelo sorteio (aleatório)."""
    if artista_id is not None:
        query = query.filter(models.Track.artista_id == artista_id)
    if album_id is not None:
        query = query.filter(models.Track.album_id == album_id)
    if genero:
        query = query.filter(func.lower(models.Track.genero) == genero.strip().lower())
    if ano is not None:
        query = query.filter(models.Track.ano == ano)
    if formato:
        query = query.filter(func.lower(models.Track.formato) == formato.strip().lower().lstrip("."))
    if favoritas:
        if user is None:
            raise HTTPException(status_code=401, detail="Entre para ver suas favoritas.")
        query = query.filter(
            models.Track.id.in_(db.query(models.Favorite.track_id).filter(models.Favorite.user_id == user.id))
        )
    termo = normalize(q) if q else ""
    if termo:
        # `busca` já guarda título+artista+álbum sem acentos/maiúsculas: é só um LIKE no banco
        query = query.filter(models.Track.busca.contains(termo, autoescape=True))
    return query


@router.get("", response_model=List[TrackRead])
def list_tracks(
    response: Response,
    db: Session = Depends(get_db),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    artista_id: Optional[int] = Query(None),
    album_id: Optional[int] = Query(None),
    include_deleted: bool = Query(False),
    q: Optional[str] = Query(None, description="Busca em título, artista e álbum (sem acentos/maiúsculas)"),
    ids: Optional[str] = Query(None, description="Ids separados por vírgula (até 200); ex.: 3,7,12"),
    genero: Optional[str] = Query(None, description="Gênero exato (sem diferenciar maiúsculas)"),
    ano: Optional[int] = Query(None),
    formato: Optional[str] = Query(None, description="mp3, flac, ..."),
    favoritas: bool = Query(False, description="Só as favoritas de quem está logado"),
    sort: str = Query("artista", pattern="^(artista|titulo|album|ano|duracao|adicionada|tocadas|recentes)$"),
    order: str = Query("asc", pattern="^(asc|desc)$"),
    user: Optional[models.User] = Depends(get_optional_user),
):
    """Lista faixas. O total (com filtros, sem paginação) vem no header `X-Total-Count`."""
    query = (
        db.query(models.Track)
        .outerjoin(models.Artist, models.Track.artista_id == models.Artist.id)
        .outerjoin(models.Album, models.Track.album_id == models.Album.id)
    )
    if not include_deleted:
        query = query.filter(
            models.Track.is_deleted == False, models.Track.is_missing == False
        )
    if ids is None:
        query = query.filter(models.Track.kind == "music")  # episódios de podcast ficam na aba Podcasts
    else:
        try:
            wanted = [int(x) for x in ids.split(",") if x.strip()]
        except ValueError:
            raise HTTPException(status_code=422, detail="`ids` deve ser uma lista de números separados por vírgula.")
        if len(wanted) > 200:
            raise HTTPException(status_code=422, detail="No máximo 200 ids por requisição.")
        query = query.filter(models.Track.id.in_(wanted))
    query = _apply_filters(db, query, user, artista_id=artista_id, album_id=album_id, genero=genero, ano=ano,
                           formato=formato, favoritas=favoritas, q=q)
    plays_cols = None
    if sort in ("tocadas", "recentes"):
        # com login ativo, quem não é admin ordena só pelas próprias reproduções (a mesma regra do diálogo Informações)
        own = user.id if get_settings().protected and user and not has_permission(user, AUDIT_MANAGE) else None
        sub, plays_cols = _plays_sort(sort, order == "desc", own)
        ordered = query.outerjoin(sub, sub.c.tid == models.Track.id)
    else:
        ordered = query
    ordered = ordered.order_by(*_order_by(sort, order, plays_cols))
    response.headers["X-Total-Count"] = str(query.count())
    loaders = (joinedload(models.Track.artista), joinedload(models.Track.album).joinedload(models.Album.artista))

    return ordered.options(*loaders).offset(skip).limit(limit).all()


@router.post("/random", response_model=List[TrackRead])
def random_tracks(
    body: RandomTracksRequest,
    db: Session = Depends(get_db),
    user: Optional[models.User] = Depends(get_optional_user),
):
    """Sorteia faixas (ativas, com o arquivo no disco) entre as que passam nos mesmos filtros da lista,
    sem as de `exclude`. Alimenta o modo aleatório: a fila vai sendo reabastecida aos poucos."""
    query = (
        db.query(models.Track)
        .filter(models.Track.is_deleted == False, models.Track.is_missing == False, models.Track.kind == "music")  # noqa: E712
    )
    query = _apply_filters(db, query, user, artista_id=body.artista_id, album_id=body.album_id, genero=body.genero,
                           ano=body.ano, formato=body.formato, favoritas=body.favoritas, q=body.q)
    if body.exclude:
        query = query.filter(models.Track.id.notin_(body.exclude))
    loaders = (joinedload(models.Track.artista), joinedload(models.Track.album).joinedload(models.Album.artista))
    return query.options(*loaders).order_by(func.random()).limit(body.count).all()


@router.get("/{track_id}/info")
def track_info(
    track_id: int,
    db: Session = Depends(get_db),
    user: Optional[models.User] = Depends(get_optional_user),
):
    """Tudo o que se sabe do arquivo (banco, disco e uso). As reproduções contadas são as suas, a não
    ser para administradores, que veem as de todos (a mesma regra da atividade)."""
    track = get_track_or_none(db, track_id)
    if not track:
        raise HTTPException(status_code=404, detail="Track not found")
    only_own = get_settings().protected and not has_permission(user, AUDIT_MANAGE)
    return build_info(db, track, user, only_own)


@router.post("/bulk-license", response_model=BulkMetadataResult)
def bulk_update_license(
    request: Request,
    body: BulkLicenseUpdate,
    db: Session = Depends(get_db),
    user: Optional[models.User] = Depends(permission_if_protected(LIBRARY_MANAGE)),
):
    """Aplica a mesma licença (e/ou a permissão de edição) a até 200 faixas. Só catálogo: nenhum
    arquivo de áudio é tocado. Só administradores. Faixas inexistentes vêm em `failed`."""
    changes = body.model_dump(exclude_unset=True, exclude={"ids"})
    if not changes:
        raise HTTPException(status_code=400, detail="Nenhum campo para atualizar.")
    updated = 0
    failed: List[BulkFailure] = []
    for track_id in dict.fromkeys(body.ids):
        track = get_track_or_none(db, track_id)
        if not track:
            failed.append(BulkFailure(id=track_id, error="Faixa não encontrada."))
            continue
        try:
            detail = apply_license_changes(db, track, changes)
        except UnknownLicenseError as e:
            raise HTTPException(status_code=422, detail=str(e))  # a licença é a mesma para todas: nada foi alterado
        updated += 1
    audit.record(db, "track_license_bulk_updated", username=user.username if user else None,
                 target=f"{updated} faixa(s)", detail={**detail, "atualizadas": updated, "falhas": len(failed)} if updated else {"falhas": len(failed)},
                 ip=client_ip(request))
    return BulkMetadataResult(updated=updated, failed=failed)


@router.get("/{track_id}", response_model=TrackRead)
def get_track(track_id: int, db: Session = Depends(get_db)):
    db_track = get_track_or_none(db, track_id)
    if not db_track or db_track.is_deleted:
        raise HTTPException(status_code=404, detail="Track not found")
    return db_track


@router.post("/bulk-metadata", response_model=BulkMetadataResult)
def bulk_update_metadata(
    request: Request,
    body: BulkMetadataUpdate,
    db: Session = Depends(get_db),
    user: Optional[models.User] = Depends(require_user_if_protected),
):
    """Aplica os mesmos metadados a várias faixas (até 200 por chamada).

    Cada faixa é gravada de forma independente: uma falha (arquivo sumiu, formato recusou a tag)
    não desfaz as demais e vem listada em `failed`. Recusado durante um scan.
    """
    changes = body.model_dump(exclude_unset=True, exclude={"ids"})
    if not changes:
        raise HTTPException(status_code=400, detail="Nenhum campo para atualizar.")
    if scan_state.snapshot()["state"] == "running":
        raise HTTPException(status_code=409, detail="Há um scan em andamento. Aguarde terminar.")

    updated = 0
    failed: List[BulkFailure] = []
    for track_id in dict.fromkeys(body.ids):  # sem repetidos, mantendo a ordem
        track = get_track_or_none(db, track_id)
        if not track:
            failed.append(BulkFailure(id=track_id, error="Faixa não encontrada."))
            continue
        title = track.titulo
        try:
            update_track_metadata(db, track, changes)
            updated += 1
        except (FileNotFoundError, NotEditableError) as e:
            db.rollback()
            failed.append(BulkFailure(id=track_id, titulo=title, error=str(e)))
        except TagWriteError as e:
            db.rollback()
            failed.append(BulkFailure(id=track_id, titulo=title, error=str(e)))
        except Exception as e:  # um arquivo problemático não pode derrubar o lote inteiro
            db.rollback()
            failed.append(BulkFailure(id=track_id, titulo=title, error=f"Falha ao gravar: {e}"))

    audit.record(
        db,
        "metadata_bulk_updated",
        username=user.username if user else None,
        target=f"{updated} faixa(s)",
        detail={"campos": sorted(changes), "atualizadas": updated, "falhas": len(failed)},
        ip=client_ip(request),
    )
    return BulkMetadataResult(updated=updated, failed=failed)


@router.patch("/{track_id}/metadata", response_model=TrackRead)
def update_metadata(
    request: Request,
    track_id: int,
    body: MetadataUpdate,
    db: Session = Depends(get_db),
    user: Optional[models.User] = Depends(require_user_if_protected),
):
    """Edita os metadados gravando as tags no arquivo de áudio e atualizando o banco.

    Só os campos enviados mudam; `null` ou string vazia apaga a tag.
    """
    changes = body.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=400, detail="Nenhum campo para atualizar.")
    track = get_track_or_none(db, track_id)
    if not track:
        raise HTTPException(status_code=404, detail="Track not found")
    try:
        updated = update_track_metadata(db, track, changes)
        audit.record(db, "metadata_updated", username=user.username if user else None,
                     target=f"#{track_id} {updated.titulo}", detail={"campos": sorted(changes)}, ip=client_ip(request))
        return updated
    except NotEditableError as e:
        db.rollback()
        raise HTTPException(status_code=403, detail=str(e))
    except FileNotFoundError as e:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(e))
    except TagWriteError as e:
        db.rollback()
        raise HTTPException(status_code=422, detail=str(e))
    except OSError as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Falha ao gravar o arquivo: {e}")


@router.patch("/{track_id}/license", response_model=TrackRead)
def update_license(
    request: Request,
    track_id: int,
    body: TrackLicenseUpdate,
    db: Session = Depends(get_db),
    user: Optional[models.User] = Depends(permission_if_protected(LIBRARY_MANAGE)),
):
    """Define a licença, o link de origem e se o arquivo pode ser editado (dados só do catálogo:
    nada é gravado no arquivo de áudio). Só administradores."""
    changes = body.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=400, detail="Nenhum campo para atualizar.")
    track = get_track_or_none(db, track_id)
    if not track:
        raise HTTPException(status_code=404, detail="Track not found")
    try:
        detail = apply_license_changes(db, track, changes)
    except UnknownLicenseError as e:
        raise HTTPException(status_code=422, detail=str(e))
    audit.record(db, "track_license_updated", username=user.username if user else None,
                 target=f"#{track_id} {track.titulo}", detail=detail, ip=client_ip(request))
    return track


@router.delete("/{track_id}", response_model=TrashItemRead)
def delete_track(
    request: Request,
    track_id: int,
    db: Session = Depends(get_db),
    user: Optional[models.User] = Depends(require_user_if_protected),
):
    """Move a faixa para a lixeira intermediária (nunca apaga direto).

    Restaure com `POST /api/trash/{id}/restore` ou apague de vez com `DELETE /api/trash/{id}`.
    """
    track = get_track_or_none(db, track_id)
    if not track:
        raise HTTPException(status_code=404, detail="Track not found")
    try:
        src, dest = move_to_trash(db, track)
    except FileNotFoundError as e:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(e))
    except ValueError as e:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(e))
    except OSError as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Falha ao mover para a lixeira: {e}")
    try:
        # Duplicatas que apontavam para esta faixa como "original" perdem o vínculo
        # (serão reavaliadas na próxima detecção)
        for other in db.query(models.Track).filter(models.Track.duplicate_of_id == track.id):
            other.duplicate_of_id = None
            other.duplicate_method = None
            other.duplicate_confidence = 0.0
        db.commit()
    except Exception as e:
        db.rollback()
        undo_move(src, dest)
        raise HTTPException(status_code=500, detail=f"Falha ao atualizar o banco: {e}")

    audit.record(db, "track_trashed", username=user.username if user else None, target=f"#{track.id} {track.titulo}", ip=client_ip(request))
    item = (
        db.query(models.TrashedItem)
        .filter_by(track_id=track.id, acao="trashed")
        .order_by(models.TrashedItem.id.desc())
        .first()
    )
    return TrashItemRead(
        id=item.id,
        track_id=track.id,
        titulo=track.titulo,
        artista_nome=track.artista_nome,
        album_titulo=track.album_titulo,
        formato=track.formato,
        tamanho_bytes=track.tamanho_bytes,
        caminho_original=item.caminho_original,
        data_exclusao=item.data_exclusao,
        arquivo_na_lixeira=True,
    )
