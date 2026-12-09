import mimetypes
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session, joinedload

from app import models
from app.api.deps import client_ip, get_current_user, get_optional_user, permission_if_protected, require_user_if_protected
from app.database import get_db
from app.schemas import EpisodeRead, PodcastCheckResult, PodcastCreate, PodcastRead, PodcastUpdate
from app.services import audit, podcasts
from app.services.covers import covers_dir
from app.services.errors import NotFound
from app.services.permissions import PODCASTS_MANAGE
import os

router = APIRouter(prefix="/podcasts", tags=["podcasts"])

_manage = permission_if_protected(PODCASTS_MANAGE)


def _read(podcast: models.Podcast, counts: dict) -> PodcastRead:
    n = counts.get(podcast.id, {})
    return PodcastRead(
        id=podcast.id, url=podcast.url, titulo=podcast.titulo, autor=podcast.autor, descricao=podcast.descricao,
        site=podcast.site, ativo=podcast.ativo, has_cover=bool(podcast.capa_caminho),
        verificado_em=podcast.verificado_em, proxima_verificacao=podcast.proxima_verificacao, erro=podcast.erro,
        total_episodios=n.get("total", 0), baixados=n.get("baixados", 0), baixando=n.get("baixando", 0), nao_ouvidos=n.get("nao_ouvidos", 0),
        created_at=podcast.created_at,
    )


def _episode(e: models.PodcastEpisode, listened: set) -> EpisodeRead:
    return EpisodeRead(
        id=e.id, podcast_id=e.podcast_id, titulo=e.titulo, descricao=e.descricao, publicado_em=e.publicado_em,
        duracao_segundos=e.duracao_segundos, status=e.status, erro=e.erro, baixado_em=e.baixado_em,
        expira_em=podcasts.expires_at(e), ouvido=e.id in listened,
        track=e.track if e.status == "baixado" and e.track is not None and not e.track.is_deleted else None,
    )


@router.get("", response_model=List[PodcastRead])
def list_podcasts(db: Session = Depends(get_db), user: Optional[models.User] = Depends(get_optional_user)):
    """Podcasts cadastrados, com a contagem de episódios (e dos baixados que você ainda não ouviu)."""
    counts = podcasts.summaries(db, user)
    rows = db.query(models.Podcast).order_by(models.Podcast.titulo).all()
    return [_read(p, counts) for p in rows]


@router.post("", response_model=PodcastRead, status_code=201)
def add_podcast(
    body: PodcastCreate, request: Request, db: Session = Depends(get_db),
    user: Optional[models.User] = Depends(_manage),
):
    """Cadastra um feed: lê os episódios e baixa só o mais recente (os outros baixam sob demanda)."""
    podcast = podcasts.add_podcast(db, body.url)
    audit.record(db, "podcast_added", username=user.username if user else None, target=podcast.titulo,
                 detail={"url": podcast.url}, ip=client_ip(request))
    return _read(podcast, podcasts.summaries(db, user))


@router.get("/{podcast_id}/cover")
def podcast_cover(podcast_id: int, db: Session = Depends(get_db)):
    podcast = db.get(models.Podcast, podcast_id)
    path = os.path.join(covers_dir(), podcast.capa_caminho) if podcast and podcast.capa_caminho else None
    if not path or not os.path.isfile(path):
        raise NotFound("Capa não encontrada.")
    return FileResponse(path, media_type=mimetypes.guess_type(path)[0] or "application/octet-stream",
                        headers={"Cache-Control": "no-cache"})


@router.patch("/{podcast_id}", response_model=PodcastRead)
def update_podcast(
    podcast_id: int, body: PodcastUpdate, request: Request, db: Session = Depends(get_db),
    user: Optional[models.User] = Depends(_manage),
):
    """Pausa ou retoma a checagem automática."""
    podcast = podcasts.get_podcast(db, podcast_id)
    if body.ativo is not None and body.ativo != podcast.ativo:
        podcast.ativo = body.ativo
        db.commit()
        audit.record(db, "podcast_updated", username=user.username if user else None, target=podcast.titulo,
                     detail={"ativo": podcast.ativo}, ip=client_ip(request))
    return _read(podcast, podcasts.summaries(db, user))


@router.delete("/{podcast_id}", status_code=204)
def delete_podcast(
    podcast_id: int, request: Request, db: Session = Depends(get_db),
    user: Optional[models.User] = Depends(_manage),
):
    """Remove o feed, os episódios e os arquivos baixados."""
    podcast = podcasts.get_podcast(db, podcast_id)
    title, url = podcast.titulo, podcast.url
    podcasts.remove_podcast(db, podcast)
    audit.record(db, "podcast_removed", username=user.username if user else None, target=title,
                 detail={"url": url}, ip=client_ip(request))
    return Response(status_code=204)


@router.post("/{podcast_id}/check", response_model=PodcastCheckResult)
def check_now(podcast_id: int, db: Session = Depends(get_db), user: Optional[models.User] = Depends(_manage)):
    """Consulta o feed agora (episódios novos e recentes baixam sozinhos)."""
    podcast = podcasts.get_podcast(db, podcast_id)
    novos = podcasts.check_podcast(db, podcast)
    db.refresh(podcast)
    return PodcastCheckResult(novos=novos, erro=podcast.erro)


@router.get("/{podcast_id}/episodes", response_model=List[EpisodeRead])
def list_episodes(
    podcast_id: int, response: Response, db: Session = Depends(get_db),
    user: Optional[models.User] = Depends(get_optional_user),
    skip: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=200),
):
    """Episódios do mais novo para o mais antigo. Total em `X-Total-Count`."""
    podcasts.get_podcast(db, podcast_id)
    E = models.PodcastEpisode
    query = db.query(E).filter(E.podcast_id == podcast_id)
    response.headers["X-Total-Count"] = str(query.count())
    rows = (
        query.options(joinedload(E.track).joinedload(models.Track.artista),
                      joinedload(E.track).joinedload(models.Track.album).joinedload(models.Album.artista))
        .order_by(E.publicado_em.is_(None), E.publicado_em.desc(), E.id.desc())
        .offset(skip).limit(limit).all()
    )
    listened = podcasts.listened_ids(db, user, [e.id for e in rows])
    return [_episode(e, listened) for e in rows]


@router.post("/episodes/{episode_id}/download", response_model=EpisodeRead, status_code=202)
def download_episode(
    episode_id: int, db: Session = Depends(get_db), user: Optional[models.User] = Depends(require_user_if_protected),
):
    """Baixa um episódio sob demanda (o download segue em segundo plano; consulte o `status`)."""
    episode = podcasts.get_episode(db, episode_id)
    podcasts.queue_download(db, episode)
    db.refresh(episode)
    return _episode(episode, podcasts.listened_ids(db, user, [episode.id]))


@router.put("/episodes/{episode_id}/listened", status_code=204)
def mark_listened(episode_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    podcasts.set_listened(db, user, podcasts.get_episode(db, episode_id), True)
    return Response(status_code=204)


@router.delete("/episodes/{episode_id}/listened", status_code=204)
def unmark_listened(episode_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    podcasts.set_listened(db, user, podcasts.get_episode(db, episode_id), False)
    return Response(status_code=204)


@router.put("/tracks/{track_id}/listened", status_code=204)
def mark_track_listened(track_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    """Para o player: marca como ouvido o episódio dessa faixa (sem efeito se não for de podcast)."""
    podcasts.mark_track_listened(db, user, track_id)
    return Response(status_code=204)
