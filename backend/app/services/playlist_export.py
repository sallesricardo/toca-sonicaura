"""Exportar uma playlist: copia os arquivos para uma subpasta de EXPORT_DIR (ex.: um pendrive montado ali).

A cópia roda numa thread (pode levar minutos num pendrive) e expõe o progresso. Só uma exportação por vez.
Nomes: «NN - Artista - Título.ext» (o número mantém a ordem da playlist em aparelhos que listam por nome) e,
opcionalmente, um .m3u8. Arquivos que já existem no destino com o mesmo nome e tamanho são pulados, então
repetir a exportação só completa o que falta; nada é apagado (um arquivo de mesmo nome e tamanho diferente é
substituído). Os nomes seguem as regras do FAT/exFAT.

Conversão (opcional): FLAC, WAV, OGG, M4A etc. viram MP3 (libmp3lame, ID3v2.3, com tags e capa) na qualidade
escolhida; MP3 é copiado como está, para não perder qualidade recodificando. Só a cópia é convertida: a
biblioteca não é tocada. Como o tamanho do MP3 gerado não é previsível, um arquivo convertido conta como "já
existe" se estiver no destino e for mais novo que o original.
"""
import errno
import logging
import os
import shutil
import subprocess
import threading
import uuid
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional

from sqlalchemy.orm import Session, joinedload

from app import models
from app.config import get_settings
from app.services.errors import Conflict, Invalid, NotFound, Unavailable
from app.services.organizer import sanitize_segment
from app.services.trash import resolve_track_path

log = logging.getLogger(__name__)
MAX_ERRORS = 50
JOBS_KEPT = 10
_NAME_LIMIT = 150  # FAT/exFAT aceitam 255; deixamos folga
CONVERT_TIMEOUT = 600  # segundos por arquivo
# qualidade -> (argumentos do libmp3lame, kbps médios usados na estimativa de tamanho)
QUALITIES: Dict[str, tuple] = {
    "128": (["-b:a", "128k"], 128), "192": (["-b:a", "192k"], 192), "256": (["-b:a", "256k"], 256),
    "320": (["-b:a", "320k"], 320), "v0": (["-q:a", "0"], 245),
}
DEFAULT_QUALITY = "256"


def export_root() -> str:
    return os.path.abspath(get_settings().EXPORT_DIR)


def resolve_destination(subpasta: Optional[str], default_name: str) -> str:
    """Pasta de destino dentro de EXPORT_DIR. «Rock/2020» vira subpastas; «..», caminhos absolutos e vazios
    não passam. (Links simbólicos criados pelo administrador dentro da raiz são seguidos de propósito.)"""
    raw = (subpasta or "").strip().replace("\\", "/")
    if not raw:
        raw = default_name
    if raw.startswith("/"):
        raise Invalid("Informe uma subpasta dentro da pasta de exportação, não um caminho absoluto.")
    parts = [p.strip() for p in raw.split("/") if p.strip()]
    if not parts or any(p in (".", "..") for p in parts):
        raise Invalid("Subpasta inválida.")
    root = export_root()
    path = os.path.normpath(os.path.join(root, *[sanitize_segment(p, "Playlist") for p in parts]))
    if os.path.commonpath([root, path]) != root or path == root:
        raise Invalid("Subpasta inválida.")
    return path


def info() -> dict:
    """Raiz de exportação, espaço livre e as pastas que já existem nela (para escolher, ex.: o pendrive)."""
    root = export_root()
    exists = os.path.isdir(root)
    probe = root
    while probe and not os.path.isdir(probe):
        probe = os.path.dirname(probe)
    free: Optional[int]
    try:
        free = shutil.disk_usage(probe).free if probe else None
    except OSError:
        free = None
    folders: List[str] = []
    if exists:
        try:
            folders = sorted(e.name for e in os.scandir(root) if e.is_dir() and not e.name.startswith("."))[:200]
        except OSError:
            pass
    return {"raiz": root, "existe": exists, "livre_bytes": free, "subpastas": folders}


@dataclass
class _Plan:
    index: int
    track: models.Track
    source: str
    filename: str
    convert: bool = False
    tags: Dict[str, str] = field(default_factory=dict)  # lidas no planejamento: a thread não tem sessão


@dataclass
class ExportJob:
    id: str
    playlist_id: int
    playlist_nome: str
    destino: str
    total: int
    bytes_total: int
    state: str = "running"  # running | completed | failed | cancelled
    processed: int = 0
    copiadas: int = 0
    ignoradas: int = 0
    convertidas: int = 0  # das copiadas, quantas foram convertidas para MP3
    qualidade: Optional[str] = None  # qualidade do MP3 quando há conversão
    bytes_copiados: int = 0
    arquivo_atual: Optional[str] = None
    erros: List[str] = field(default_factory=list)
    erro_fatal: Optional[str] = None
    m3u: Optional[str] = None
    started_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    finished_at: Optional[datetime] = None
    cancel: threading.Event = field(default_factory=threading.Event, repr=False)

    def snapshot(self) -> dict:
        return {k: v for k, v in self.__dict__.items() if k != "cancel"} | {"erros": list(self.erros)}


_lock = threading.Lock()
_jobs: "OrderedDict[str, ExportJob]" = OrderedDict()


def _spawn(fn, *args) -> None:
    """Inicia o trabalho (os testes trocam isto por uma chamada direta)."""
    threading.Thread(target=fn, args=args, name="playlist-export", daemon=True).start()


def get_job(job_id: str) -> ExportJob:
    with _lock:
        job = _jobs.get(job_id)
    if job is None:
        raise NotFound("Exportação não encontrada.")
    return job


def snapshot(job: ExportJob) -> dict:
    with _lock:
        return job.snapshot()


def cancel_job(job_id: str) -> None:
    get_job(job_id).cancel.set()


def clear() -> None:
    with _lock:
        _jobs.clear()


def _filename(index: int, width: int, track: models.Track, ext: str, numerar: bool, used: set) -> str:
    artist = track.artista.nome if track.artista else "Artista Desconhecido"
    stem = f"{sanitize_segment(artist, 'Desconhecido')} - {sanitize_segment(track.titulo, 'Sem título')}"
    if numerar:
        stem = f"{index:0{width}d} - {stem}"
    stem = stem[: _NAME_LIMIT - len(ext) - 1].rstrip(" .")
    name, n = f"{stem}.{ext}", 2
    while name.lower() in used:  # FAT não distingue maiúsculas de minúsculas
        name = f"{stem} ({n}).{ext}"
        n += 1
    used.add(name.lower())
    return name


def ffmpeg_path() -> Optional[str]:
    return shutil.which("ffmpeg")


def estimate_converted_size(track: models.Track, source_size: int, quality: str) -> int:
    """Tamanho aproximado do MP3 gerado: duração × kbps (sem duração, 40% do original)."""
    kbps = QUALITIES[quality][1]
    if track.duracao_segundos:
        return int(track.duracao_segundos * kbps * 125)
    return int(source_size * 0.4)


def start_export(
    db: Session, playlist: models.Playlist, subpasta: Optional[str], numerar: bool = True, m3u: bool = True,
    converter: bool = False, qualidade: str = DEFAULT_QUALITY,
) -> ExportJob:
    """Valida e inicia. Erros previsíveis (pasta inválida, sem espaço, outra exportação rodando) saem aqui."""
    entries = (
        db.query(models.PlaylistTrack)
        .join(models.Track, models.Track.id == models.PlaylistTrack.track_id)
        .options(joinedload(models.PlaylistTrack.track).joinedload(models.Track.artista))
        .filter(models.PlaylistTrack.playlist_id == playlist.id, models.Track.is_deleted == False, models.Track.is_missing == False)  # noqa: E712
        .order_by(models.PlaylistTrack.posicao)
        .all()
    )
    if not entries:
        raise Invalid("A playlist está vazia.")
    if qualidade not in QUALITIES:
        raise Invalid("Qualidade inválida.")
    if converter and not ffmpeg_path():
        raise Unavailable("A conversão para MP3 precisa do ffmpeg instalado no servidor.")
    dest = resolve_destination(subpasta, sanitize_segment(playlist.nome, "Playlist"))

    width = max(2, len(str(len(entries))))
    used: set = set()
    plans: List[_Plan] = []
    for i, e in enumerate(entries, 1):
        src = resolve_track_path(e.track)
        ext = os.path.splitext(src)[1].lstrip(".").lower() or "mp3"
        convert = converter and ext != "mp3"
        plans.append(_Plan(i, e.track, src, _filename(i, width, e.track, "mp3" if convert else ext, numerar, used), convert,
                           _catalog_tags(e.track) if convert else {}))

    # espaço: só o que ainda não está lá (mesmo tamanho; convertidos: mais novos que o original)
    need = 0
    for p in plans:
        size = _size(p.source)
        if size is not None and not _already_there(p, os.path.join(dest, p.filename), size):
            need += estimate_converted_size(p.track, size, qualidade) if p.convert else size
    try:
        os.makedirs(dest, exist_ok=True)
        free = shutil.disk_usage(dest).free
    except OSError as exc:
        raise Conflict(f"Não consegui usar a pasta de destino: {exc.strerror or exc}.")
    if need > free:
        raise Conflict(f"Espaço insuficiente no destino: precisa de {need // (1024 * 1024)} MB e há {free // (1024 * 1024)} MB livres.")

    with _lock:
        if any(j.state == "running" for j in _jobs.values()):
            raise Conflict("Já existe uma exportação em andamento. Aguarde ou cancele.")
        job = ExportJob(
            id=uuid.uuid4().hex, playlist_id=playlist.id, playlist_nome=playlist.nome, destino=dest,
            total=len(plans), bytes_total=need, qualidade=qualidade if converter else None,
        )
        _jobs[job.id] = job
        while len(_jobs) > JOBS_KEPT:
            _jobs.popitem(last=False)
    m3u_name = f"{sanitize_segment(playlist.nome, 'Playlist')}.m3u8" if m3u else None
    _spawn(_run, job, plans, m3u_name)
    return job


def _already_there(plan: _Plan, target: str, source_size: int) -> bool:
    if not os.path.isfile(target):
        return False
    if plan.convert:
        return os.path.getsize(target) > 0 and os.path.getmtime(target) >= os.path.getmtime(plan.source)
    return os.path.getsize(target) == source_size


def _size(path: str) -> Optional[int]:
    try:
        return os.path.getsize(path)
    except OSError:
        return None


def _note(job: ExportJob, message: str) -> None:
    if len(job.erros) < MAX_ERRORS:
        job.erros.append(message)


def _run(job: ExportJob, plans: List[_Plan], m3u_name: Optional[str]) -> None:
    present: List[_Plan] = []  # o que está no destino ao final (copiado agora ou já existente)
    try:
        for plan in plans:
            if job.cancel.is_set():
                job.state = "cancelled"
                break
            job.arquivo_atual = plan.filename
            target = os.path.join(job.destino, plan.filename)
            size = _size(plan.source)
            if size is None:
                _note(job, f"{plan.track.titulo}: arquivo de origem não encontrado.")
            elif _already_there(plan, target, size):
                job.ignoradas += 1
                present.append(plan)
            else:
                part = target + ".part"
                try:
                    if plan.convert:
                        if not _convert(job, plan, part):
                            break  # cancelado no meio da conversão
                        job.convertidas += 1
                    else:
                        shutil.copyfile(plan.source, part)
                    os.replace(part, target)
                    job.copiadas += 1
                    job.bytes_copiados += os.path.getsize(target)
                    present.append(plan)
                except OSError as exc:
                    _discard(part)
                    if exc.errno == errno.ENOSPC:
                        raise Conflict("O destino ficou sem espaço.") from exc
                    _note(job, f"{plan.filename}: {exc.strerror or exc}")
                except _ConvertError as exc:
                    _discard(part)
                    _note(job, f"{plan.filename}: {exc}")
            job.processed += 1
        if job.state == "running":
            if m3u_name and present:
                _write_m3u(job, present, m3u_name)
            job.state = "completed"
    except Exception as exc:  # sem espaço, pendrive removido…
        job.state = "failed"
        job.erro_fatal = (getattr(exc, "detail", None) or f"{type(exc).__name__}: {exc}")[:300]
        log.warning("Exportação da playlist %s falhou: %s", job.playlist_nome, job.erro_fatal)
    finally:
        job.arquivo_atual = None
        job.finished_at = datetime.now(timezone.utc)


class _ConvertError(Exception):
    pass


def _convert(job: ExportJob, plan: _Plan, part: str) -> bool:
    """Converte para MP3 em `part`. False se foi cancelado (o ffmpeg é interrompido e o parcial apagado).
    Tenta com a capa embutida e, se o ffmpeg recusar a imagem, de novo só com o áudio."""
    args, _kbps = QUALITIES[job.qualidade or DEFAULT_QUALITY]
    last = ""
    for with_cover in (True, False):
        cmd = [ffmpeg_path() or "ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", plan.source, "-map", "0:a:0"]
        if with_cover:
            cmd += ["-map", "0:v:0?", "-c:v", "copy", "-disposition:v", "attached_pic"]
        cmd += ["-map_metadata", "0"]
        for key, value in plan.tags.items():  # o catálogo manda (arquivos sem tags ficam com título)
            cmd += ["-metadata", f"{key}={value}"]
        cmd += ["-c:a", "libmp3lame", *args, "-id3v2_version", "3", "-f", "mp3", part]
        proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        waited = 0.0
        while True:
            try:
                _out, err = proc.communicate(timeout=0.5)
                break
            except subprocess.TimeoutExpired:
                waited += 0.5
                if job.cancel.is_set() or waited > CONVERT_TIMEOUT:
                    proc.kill()
                    proc.communicate()
                    _discard(part)
                    if job.cancel.is_set():
                        job.state = "cancelled"
                        return False
                    raise _ConvertError("a conversão demorou demais")
        if proc.returncode == 0:
            return True
        last = (err or "").strip().splitlines()[-1] if (err or "").strip() else f"ffmpeg saiu com código {proc.returncode}"
        _discard(part)
        if "No space left" in (err or ""):
            raise OSError(errno.ENOSPC, "No space left on device")
    raise _ConvertError(last[:200])


def _catalog_tags(track: models.Track) -> Dict[str, str]:
    tags = {"title": track.titulo}
    if track.artista:
        tags["artist"] = track.artista.nome
    if track.album:
        tags["album"] = track.album.titulo
        if track.album.artista:
            tags["album_artist"] = track.album.artista.nome
    if track.numero_faixa:
        tags["track"] = str(track.numero_faixa)
    if track.genero:
        tags["genre"] = track.genero
    if track.ano:
        tags["date"] = str(track.ano)
    return {k: v.replace("\n", " ") for k, v in tags.items()}


def _discard(path: str) -> None:
    try:
        os.remove(path)
    except OSError:
        pass


def _write_m3u(job: ExportJob, present: List[_Plan], name: str) -> None:
    lines = ["#EXTM3U"]
    for p in present:
        artist = p.track.artista.nome if p.track.artista else ""
        label = f"{artist} - {p.track.titulo}" if artist else p.track.titulo
        lines += [f"#EXTINF:{int(round(p.track.duracao_segundos or 0))},{label}", p.filename]
    path = os.path.join(job.destino, name)
    with open(path + ".part", "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
    os.replace(path + ".part", path)
    job.m3u = name
