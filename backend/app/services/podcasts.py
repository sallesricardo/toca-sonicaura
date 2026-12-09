"""Podcasts: cadastro de feeds, checagem de episódios novos, download, retenção e "já ouvi".

Fluxo: o administrador cadastra a URL de um feed; só o episódio mais recente é baixado (os outros ficam
"disponíveis" e baixam sob demanda). A cada PODCASTS_CHECK_INTERVAL_MINUTES o feed é consultado e os
episódios novos (e recentes) baixam sozinhos. Baixado, o episódio vira uma `Track` com `kind="podcast"`,
então tocar, fila, playlists e favoritos funcionam como em qualquer faixa; ela só não aparece nas listas
e contagens da música. Passados PODCASTS_RETENTION_DAYS dias do download o arquivo é apagado (o episódio
continua listado e pode ser baixado de novo).
"""
import logging
import os
import re
import threading
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

import httpx2 as httpx
from sqlalchemy import case, func, update
from sqlalchemy.orm import Session

from app import models
from app.config import get_settings
from app.database import SessionLocal
from app.services import podcast_feed, safe_http
from app.services.covers import covers_dir, ensure_album_cover, save_cover_bytes, sniff_image
from app.services.errors import Conflict, Invalid, NotFound
from app.services.scanner import apply_meta, extract_metadata

log = logging.getLogger(__name__)

MAX_STORED_EPISODES = 300  # ao cadastrar, guardamos no máximo os 300 mais novos do feed
DOWNLOADABLE = ("disponivel", "erro", "removido")
GENRE = "Podcast"

_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="podcast-dl")


def _submit(fn, *args) -> None:
    """Põe o trabalho na fila de downloads (os testes trocam isto por uma chamada direta)."""
    _pool.submit(fn, *args)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _slug(text: str, limit: int = 60) -> str:
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")[:limit].strip("-") or "sem-nome"


def podcasts_dir() -> str:
    return os.path.abspath(get_settings().PODCASTS_DIR)


# ---------- cadastro e checagem ----------

def get_podcast(db: Session, podcast_id: int) -> models.Podcast:
    podcast = db.get(models.Podcast, podcast_id)
    if podcast is None:
        raise NotFound("Podcast não encontrado.")
    return podcast


def get_episode(db: Session, episode_id: int) -> models.PodcastEpisode:
    episode = db.get(models.PodcastEpisode, episode_id)
    if episode is None:
        raise NotFound("Episódio não encontrado.")
    return episode


def _set_cover(db: Session, podcast: models.Podcast) -> None:
    """Baixa a imagem do feed para o cache de capas (só se ainda não tiver). Falha em silêncio."""
    if podcast.capa_caminho or not podcast.imagem_url:
        return
    data = podcast_feed.fetch_image(podcast.imagem_url)
    ext = sniff_image(data) if data else None
    if data and ext:
        podcast.capa_caminho = save_cover_bytes(data, ext)


def _apply_info(podcast: models.Podcast, feed: podcast_feed.ParsedFeed) -> None:
    podcast.titulo, podcast.autor, podcast.descricao, podcast.site = feed.titulo, feed.autor, feed.descricao, feed.site
    if feed.imagem_url != podcast.imagem_url:
        podcast.imagem_url = feed.imagem_url
        podcast.capa_caminho = None  # imagem trocada: busca a nova


def _sync_episodes(db: Session, podcast: models.Podcast, feed: podcast_feed.ParsedFeed, limit: Optional[int] = None) -> List[models.PodcastEpisode]:
    """Cria os episódios do feed que ainda não existem. Devolve os novos, do mais novo para o mais antigo."""
    known = {g for (g,) in db.query(models.PodcastEpisode.guid).filter(models.PodcastEpisode.podcast_id == podcast.id)}
    created: List[models.PodcastEpisode] = []
    for item in feed.episodios[:limit]:
        if item.guid in known:
            continue
        episode = models.PodcastEpisode(
            podcast_id=podcast.id, guid=item.guid, titulo=item.titulo, descricao=item.descricao,
            publicado_em=item.publicado_em, audio_url=item.audio_url, audio_tipo=item.audio_tipo,
            duracao_segundos=item.duracao_segundos, status="disponivel",
        )
        db.add(episode)
        created.append(episode)
    db.flush()
    return created


def add_podcast(db: Session, url: str) -> models.Podcast:
    """Cadastra o feed, guarda os episódios e baixa só o mais recente."""
    url = url.strip()
    safe_http.check_url(url)
    if db.query(models.Podcast.id).filter(models.Podcast.url == url).first():
        raise Conflict("Este podcast já está cadastrado.")
    feed, etag, modified = podcast_feed.fetch_feed(url)
    if feed is None or not feed.episodios:
        raise Invalid("O feed não tem episódios em áudio (mp3, m4a, ogg, flac ou wav).")
    podcast = models.Podcast(url=url, titulo=feed.titulo, etag=etag, last_modified=modified)
    _apply_info(podcast, feed)
    _set_cover(db, podcast)
    podcast.verificado_em = _now()
    podcast.proxima_verificacao = _now() + timedelta(minutes=get_settings().PODCASTS_CHECK_INTERVAL_MINUTES)
    db.add(podcast)
    db.flush()
    created = _sync_episodes(db, podcast, feed, limit=MAX_STORED_EPISODES)
    db.commit()
    if created:
        queue_download(db, created[0])  # o mais recente
    return podcast


def check_podcast(db: Session, podcast: models.Podcast) -> int:
    """Consulta o feed agora. Episódios novos e recentes (dentro da retenção) baixam sozinhos. Devolve quantos
    episódios novos apareceram. Erros de rede ficam em `podcast.erro` e não levantam."""
    settings = get_settings()
    now = _now()
    podcast.verificado_em = now
    podcast.proxima_verificacao = now + timedelta(minutes=max(1, settings.PODCASTS_CHECK_INTERVAL_MINUTES))
    new = 0
    try:
        feed, etag, modified = podcast_feed.fetch_feed(podcast.url, podcast.etag, podcast.last_modified)
        podcast.erro = None
        if feed is not None:
            podcast.etag, podcast.last_modified = etag, modified
            _apply_info(podcast, feed)
            _set_cover(db, podcast)
            created = _sync_episodes(db, podcast, feed)
            new = len(created)
            days = settings.PODCASTS_RETENTION_DAYS
            cutoff = now - timedelta(days=days) if days > 0 else None
            to_download = [e for e in created if cutoff is None or e.publicado_em is None or e.publicado_em >= cutoff]
        else:
            to_download = []
        db.commit()
        for episode in to_download:
            queue_download(db, episode)
    except Exception as exc:  # feed fora do ar, XML quebrado, endereço bloqueado…
        db.rollback()
        podcast = db.get(models.Podcast, podcast.id)
        podcast.verificado_em = now
        podcast.proxima_verificacao = now + timedelta(minutes=max(1, settings.PODCASTS_CHECK_INTERVAL_MINUTES))
        podcast.erro = (getattr(exc, "detail", None) or f"{type(exc).__name__}: {exc}")[:500]
        db.commit()
        log.warning("Falha ao checar o podcast %s: %s", podcast.titulo, podcast.erro)
    return new


def remove_podcast(db: Session, podcast: models.Podcast) -> None:
    """Apaga o feed, os episódios e os arquivos baixados."""
    episodes = db.query(models.PodcastEpisode).filter(models.PodcastEpisode.podcast_id == podcast.id).all()
    for episode in episodes:
        _discard_file(db, episode)
    ids = [e.id for e in episodes]
    if ids:
        db.query(models.EpisodeListen).filter(models.EpisodeListen.episode_id.in_(ids)).delete(synchronize_session=False)
    cover = podcast.capa_caminho
    db.delete(podcast)
    db.commit()
    _drop_cover_if_unused(db, cover)


def _drop_cover_if_unused(db: Session, name: Optional[str]) -> None:
    # o cache é por conteúdo (SHA-1): a mesma imagem pode servir a um álbum ou a outro podcast
    if not name or db.query(models.Album.id).filter(models.Album.capa_caminho == name).first() \
            or db.query(models.Podcast.id).filter(models.Podcast.capa_caminho == name).first():
        return
    try:
        os.remove(os.path.join(covers_dir(), name))
    except OSError:
        pass


# ---------- download ----------

def queue_download(db: Session, episode: models.PodcastEpisode) -> bool:
    """Marca como "baixando" e põe na fila. False se já estava baixado ou em andamento."""
    claimed = db.execute(
        update(models.PodcastEpisode)
        .where(models.PodcastEpisode.id == episode.id, models.PodcastEpisode.status.in_(DOWNLOADABLE))
        .values(status="baixando", erro=None)
    ).rowcount
    db.commit()
    if not claimed:
        return False
    db.refresh(episode)
    _submit(run_download, episode.id)
    return True


def resume_interrupted() -> None:
    """Downloads que o servidor deixou pela metade (reinício) voltam para a fila."""
    with SessionLocal() as db:
        for episode in db.query(models.PodcastEpisode).filter(models.PodcastEpisode.status == "baixando").all():
            episode.status = "disponivel"
            db.commit()
            queue_download(db, episode)


def run_download(episode_id: int) -> None:
    with SessionLocal() as db:
        episode = db.get(models.PodcastEpisode, episode_id)
        if episode is None:
            return
        try:
            _download(db, episode)
        except Exception as exc:
            db.rollback()
            episode = db.get(models.PodcastEpisode, episode_id)
            episode.status = "erro"
            episode.erro = (getattr(exc, "detail", None) or _download_error(exc))[:500]
            db.commit()
            log.warning("Falha ao baixar o episódio %s: %s", episode.titulo, episode.erro)


def _download_error(exc: Exception) -> str:
    if isinstance(exc, safe_http.TooLarge):
        return f"O arquivo passa do limite de {get_settings().PODCASTS_MAX_EPISODE_MB} MB."
    if isinstance(exc, httpx.HTTPError):
        return f"Falha de rede ({type(exc).__name__})."
    return f"{type(exc).__name__}: {exc}"


def _download(db: Session, episode: models.PodcastEpisode) -> None:
    """Baixa o áudio e cria (ou reativa) a faixa. Em qualquer falha o arquivo parcial (.part) é apagado."""
    podcast = episode.podcast
    settings = get_settings()
    max_bytes = settings.PODCASTS_MAX_EPISODE_MB * 1024 * 1024
    directory = os.path.join(podcasts_dir(), f"{_slug(podcast.titulo)}-{podcast.id}")
    os.makedirs(directory, exist_ok=True)
    stamp = (episode.publicado_em or _now()).strftime("%Y-%m-%d")
    base = os.path.join(directory, f"{stamp}-{_slug(episode.titulo, 50)}-{episode.id}")
    part = base + ".part"

    try:
        with safe_http.open_stream(episode.audio_url) as response:
            if response.status_code != 200:
                raise Invalid(f"O servidor do áudio respondeu HTTP {response.status_code}.")
            mime = response.headers.get("content-type") or episode.audio_tipo
            ext = podcast_feed.extension_for(mime, str(response.url)) or podcast_feed.extension_for(episode.audio_tipo, episode.audio_url)
            if not ext or (mime or "").lower().startswith("text/"):
                raise Invalid("O endereço não devolveu um áudio que o app saiba tocar.")
            declared = response.headers.get("content-length")
            if declared and declared.isdigit() and int(declared) > max_bytes:
                raise safe_http.TooLarge()
            size = 0
            with open(part, "wb") as out:
                for chunk in response.iter_bytes():
                    size += len(chunk)
                    if size > max_bytes:
                        raise safe_http.TooLarge()
                    out.write(chunk)
        if size == 0:
            raise Invalid("O arquivo veio vazio.")
        path = f"{base}.{ext}"
        os.replace(part, path)
    finally:
        if os.path.exists(part):
            os.remove(part)

    meta = extract_metadata(path)
    year = episode.publicado_em.year if episode.publicado_em else None
    meta.update(
        titulo=episode.titulo, artista=podcast.titulo, album=podcast.titulo, album_artista=podcast.titulo,
        numero_faixa=None, genero=GENRE, ano=year,
    )
    if not meta.get("duracao_segundos"):
        meta["duracao_segundos"] = episode.duracao_segundos

    track = db.get(models.Track, episode.track_id) if episode.track_id else None
    is_new = track is None
    if is_new:
        track = models.Track(caminho_arquivo=path, is_deleted=False)
    track.caminho_arquivo, track.kind, track.editavel = path, "podcast", False
    track.url_origem, track.is_deleted = episode.audio_url, False
    track.file_hash = track.partial_hash = track.fingerprint = None
    album = apply_meta(db, track, meta)  # (antes do add: os flushes internos exigem o título preenchido)
    if is_new:
        db.add(track)
    if not album.capa_caminho:
        if podcast.capa_caminho:
            album.capa_caminho, album.capa_verificada = podcast.capa_caminho, True
        else:
            ensure_album_cover(db, album, path)
    db.flush()
    episode.track_id, episode.status, episode.erro, episode.baixado_em = track.id, "baixado", None, _now()
    db.commit()
    return None


# ---------- retenção ----------

def _discard_file(db: Session, episode: models.PodcastEpisode) -> None:
    """Apaga o arquivo do episódio e esconde a faixa (os favoritos e as playlists voltam se baixar de novo)."""
    track = db.get(models.Track, episode.track_id) if episode.track_id else None
    if track is None:
        return
    if os.path.isabs(track.caminho_arquivo):
        try:
            os.remove(track.caminho_arquivo)
        except FileNotFoundError:
            pass
        except OSError:
            log.warning("Não consegui apagar %s", track.caminho_arquivo)
    track.is_deleted = True


def purge_expired(db: Session) -> int:
    """Apaga os episódios baixados há mais de PODCASTS_RETENTION_DAYS dias. Devolve quantos."""
    days = get_settings().PODCASTS_RETENTION_DAYS
    if days <= 0:
        return 0
    cutoff = _now() - timedelta(days=days)
    expired = (
        db.query(models.PodcastEpisode)
        .filter(models.PodcastEpisode.status == "baixado", models.PodcastEpisode.baixado_em < cutoff)
        .all()
    )
    for episode in expired:
        _discard_file(db, episode)
        episode.status = "removido"
    db.commit()
    return len(expired)


def expires_at(episode: models.PodcastEpisode) -> Optional[datetime]:
    days = get_settings().PODCASTS_RETENTION_DAYS
    if days <= 0 or episode.status != "baixado" or episode.baixado_em is None:
        return None
    return episode.baixado_em + timedelta(days=days)


# ---------- já ouvi ----------

def set_listened(db: Session, user: models.User, episode: models.PodcastEpisode, listened: bool) -> None:
    query = db.query(models.EpisodeListen).filter(
        models.EpisodeListen.user_id == user.id, models.EpisodeListen.episode_id == episode.id
    )
    exists = query.first() is not None
    if listened and not exists:
        db.add(models.EpisodeListen(user_id=user.id, episode_id=episode.id))
    elif not listened and exists:
        query.delete(synchronize_session=False)
    db.commit()


def listened_ids(db: Session, user: Optional[models.User], episode_ids: List[int]) -> set:
    if user is None or not episode_ids:
        return set()
    return {
        e for (e,) in db.query(models.EpisodeListen.episode_id).filter(
            models.EpisodeListen.user_id == user.id, models.EpisodeListen.episode_id.in_(episode_ids)
        )
    }


def mark_track_listened(db: Session, user: Optional[models.User], track_id: int) -> bool:
    """Marca como ouvido o episódio dessa faixa (se for de podcast). Usado pelo player ao terminar."""
    if user is None:
        return False
    episode = db.query(models.PodcastEpisode).filter(models.PodcastEpisode.track_id == track_id).first()
    if episode is None:
        return False
    set_listened(db, user, episode, True)
    return True


# ---------- números para a lista ----------

def summaries(db: Session, user: Optional[models.User]) -> Dict[int, Dict[str, int]]:
    """Por podcast: total de episódios, baixados, baixando e baixados que `user` ainda não ouviu."""
    E = models.PodcastEpisode
    out: Dict[int, Dict[str, int]] = {}
    for pid, total, downloaded, downloading in db.query(
        E.podcast_id, func.count(E.id),
        func.sum(case((E.status == "baixado", 1), else_=0)), func.sum(case((E.status == "baixando", 1), else_=0)),
    ).group_by(E.podcast_id):
        out[pid] = {"total": total, "baixados": int(downloaded or 0), "baixando": int(downloading or 0), "nao_ouvidos": int(downloaded or 0)}
    if user is not None:
        L = models.EpisodeListen
        for pid, heard in (
            db.query(E.podcast_id, func.count(E.id))
            .join(L, (L.episode_id == E.id) & (L.user_id == user.id))
            .filter(E.status == "baixado")
            .group_by(E.podcast_id)
        ):
            out[pid]["nao_ouvidos"] -= heard
    return out


# ---------- agendador ----------

def run_cycle() -> None:
    """Uma rodada: aplica a retenção e checa os feeds vencidos. Cada feed é "reservado" com um UPDATE
    atômico antes de ser consultado, então dois processos não checam o mesmo feed ao mesmo tempo."""
    interval = timedelta(minutes=max(1, get_settings().PODCASTS_CHECK_INTERVAL_MINUTES))
    with SessionLocal() as db:
        purged = purge_expired(db)
        if purged:
            log.info("Podcasts: %d episódio(s) apagado(s) pela retenção.", purged)
        P = models.Podcast
        now = _now()
        due = [i for (i,) in db.query(P.id).filter(P.ativo == True, (P.proxima_verificacao.is_(None)) | (P.proxima_verificacao <= now))]  # noqa: E712
        for pid in due:
            claimed = db.execute(
                update(P).where(P.id == pid, (P.proxima_verificacao.is_(None)) | (P.proxima_verificacao <= now))
                .values(proxima_verificacao=now + interval)
            ).rowcount
            db.commit()
            if claimed:
                podcast = db.get(P, pid)
                db.refresh(podcast)
                check_podcast(db, podcast)


def start_scheduler() -> threading.Event:
    """Se PODCASTS_ENABLED, retoma downloads interrompidos e roda uma rodada por minuto. Devolve o evento que encerra."""
    stop = threading.Event()
    if not get_settings().PODCASTS_ENABLED:
        return stop

    def loop() -> None:
        try:
            resume_interrupted()
        except Exception:
            log.exception("Falha ao retomar os downloads de podcast")
        while True:
            try:
                run_cycle()
            except Exception:
                log.exception("Falha na rodada de podcasts")
            if stop.wait(60):
                return

    threading.Thread(target=loop, name="podcast-scheduler", daemon=True).start()
    return stop
