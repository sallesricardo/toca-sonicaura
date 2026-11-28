"""Organização automática de arquivos: {Artista}/{Álbum}/{Número} - {Título}.{ext}.

Regras de segurança (SKILL.md): sanitização de caminhos, pré-visualização
obrigatória (dry_run + plan_hash), nunca sobrescrever, `shutil.move`.
"""
import hashlib
import json
import os
import re
import shutil
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from sqlalchemy.orm import Session, joinedload

from app import models
from app.config import get_settings
from app.services.constants import TMP_PREFIX
from app.services.trash import resolve_track_path

TOKENS = {"Artista", "ArtistaFaixa", "Álbum", "Número", "Título", "Ano", "Gênero", "ext"}
_TOKEN_RE = re.compile(r"\{([^{}]*)\}")
_INVALID_CHARS = re.compile(r'[/\\:*?"<>|\x00-\x1f]')
_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}
MAX_SEGMENT = 120


class TemplateError(ValueError):
    pass


class OrganizeError(Exception):
    pass


# --------------------------------------------------------------------------
# Template e sanitização
# --------------------------------------------------------------------------
def validate_template(template: str) -> None:
    if not template.strip():
        raise TemplateError("O template não pode ser vazio.")
    unknown = sorted({t for t in _TOKEN_RE.findall(template) if t not in TOKENS})
    if unknown:
        raise TemplateError(
            f"Tokens desconhecidos: {', '.join('{' + t + '}' for t in unknown)}. "
            f"Disponíveis: {', '.join('{' + t + '}' for t in sorted(TOKENS))}."
        )
    if not template.endswith(".{ext}"):
        raise TemplateError("O template deve terminar com «.{ext}».")
    if template.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", template):
        raise TemplateError("O template deve ser relativo (sem / ou unidade no início).")
    segments = template.split("/")
    if any(not s.strip() for s in segments):
        raise TemplateError("O template tem uma pasta vazia (barras duplicadas ou no fim).")
    if any(s.strip() in (".", "..") for s in segments):
        raise TemplateError("O template não pode conter «.» ou «..».")
    if "\\" in template:
        raise TemplateError("Use «/» para separar pastas no template.")


def sanitize_segment(value: str, fallback: str = "Desconhecido") -> str:
    """Torna um nome de pasta/arquivo seguro em Windows, macOS e Linux."""
    v = _INVALID_CHARS.sub("_", value)
    v = re.sub(r"\(\s*\)|\[\s*\]", "", v)  # parênteses vazios (ex.: "({Ano})" sem ano)
    v = re.sub(r"\s+", " ", v).strip(" .")
    if not v:
        return fallback
    if v.split(".")[0].upper() in _RESERVED:
        v = "_" + v
    return v[:MAX_SEGMENT].rstrip(" .") or fallback


def render_path(template: str, track: models.Track, ext: str) -> str:
    """Caminho relativo (com «/») que a faixa deve ter segundo o template."""
    artist = track.artista.nome if track.artista else "Artista Desconhecido"
    album_artist = track.album.artista.nome if track.album and track.album.artista else artist
    number = f"{track.numero_faixa:02d}" if track.numero_faixa else ""
    values: Dict[str, str] = {
        "Artista": album_artist,
        "ArtistaFaixa": artist,
        "Álbum": track.album.titulo if track.album else "Álbum Desconhecido",
        "Número": number,
        "Título": track.titulo,
        "Ano": str(track.ano) if track.ano else "",
        "Gênero": track.genero or "",
        "ext": ext,
    }
    t = template
    if not number:  # sem número, some também o separador que vinha depois ("01 - ")
        t = re.sub(r"\{Número\}[\s._-]*", "", t)

    segments = t.split("/")
    out: List[str] = []
    for i, seg in enumerate(segments):
        last = i == len(segments) - 1
        if last:  # preserva a extensão ao truncar nomes longos
            base = seg[: -len(".{ext}")]
            base = _TOKEN_RE.sub(lambda m: _INVALID_CHARS.sub("_", values[m.group(1)]), base)
            out.append(sanitize_segment(base, "Sem título") + "." + sanitize_segment(ext, "audio"))
        else:
            seg = _TOKEN_RE.sub(lambda m: _INVALID_CHARS.sub("_", values[m.group(1)]), seg)
            out.append(sanitize_segment(seg))
    return "/".join(out)


# --------------------------------------------------------------------------
# Plano
# --------------------------------------------------------------------------
@dataclass
class Move:
    track_id: int
    titulo: str
    de: str  # relativo ao MUSIC_DIR, com «/»
    para: str
    status: str = "move"  # move | conflict
    motivo: Optional[str] = None


@dataclass
class Plan:
    template: str
    total: int = 0
    unchanged: int = 0
    external: int = 0
    moves: List[Move] = field(default_factory=list)  # só os que mudam ou conflitam

    @property
    def to_move(self) -> int:
        return sum(1 for m in self.moves if m.status == "move")

    @property
    def conflicts(self) -> int:
        return sum(1 for m in self.moves if m.status == "conflict")

    @property
    def hash(self) -> str:
        payload = [self.template] + sorted([m.track_id, m.de, m.para, m.status] for m in self.moves)
        return hashlib.sha256(json.dumps(payload, ensure_ascii=False).encode()).hexdigest()


def _norm(rel: str) -> str:
    return os.path.normpath(rel).replace(os.sep, "/")


def build_plan(db: Session, template: str) -> Plan:
    validate_template(template)
    music_dir = os.path.abspath(get_settings().MUSIC_DIR)
    plan = Plan(template=template)

    tracks = (
        db.query(models.Track)
        .options(
            joinedload(models.Track.artista),
            joinedload(models.Track.album).joinedload(models.Album.artista),
        )
        .filter(models.Track.is_deleted == False, models.Track.is_missing == False)
        .order_by(models.Track.id)
        .all()
    )

    candidates: List[Move] = []
    for t in tracks:
        plan.total += 1
        if os.path.isabs(t.caminho_arquivo):  # fora do MUSIC_DIR: não mexemos
            plan.external += 1
            continue
        src_rel = _norm(t.caminho_arquivo)
        ext = os.path.splitext(src_rel)[1].lstrip(".").lower()
        dest_rel = render_path(template, t, ext)
        if dest_rel == src_rel:
            plan.unchanged += 1
            continue
        candidates.append(Move(t.id, t.titulo, src_rel, dest_rel))

    # Colisões entre faixas do próprio plano (sem diferenciar maiúsculas: Windows/macOS)
    by_dest: Dict[str, List[Move]] = {}
    for m in candidates:
        by_dest.setdefault(m.para.casefold(), []).append(m)
    # ...e com faixas que ficam onde estão e já ocupam esse destino
    staying = {_norm(t.caminho_arquivo).casefold() for t in tracks if not os.path.isabs(t.caminho_arquivo)} - {
        m.de.casefold() for m in candidates
    }

    for m in candidates:
        src_abs = os.path.join(music_dir, m.de)
        dest_abs = os.path.join(music_dir, m.para)
        if not os.path.isfile(src_abs):
            m.status, m.motivo = "conflict", "O arquivo de origem não existe mais no disco."
        elif len(by_dest[m.para.casefold()]) > 1:
            m.status, m.motivo = "conflict", "Outra faixa teria o mesmo destino."
        elif m.para.casefold() in staying:
            m.status, m.motivo = "conflict", "Já existe uma faixa da biblioteca nesse destino."
        elif os.path.lexists(dest_abs) and not _same_file(src_abs, dest_abs):
            m.status, m.motivo = "conflict", "Já existe um arquivo nesse destino (não será sobrescrito)."
    plan.moves = candidates
    return plan


def _same_file(a: str, b: str) -> bool:
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


# --------------------------------------------------------------------------
# Execução (tudo ou nada)
# --------------------------------------------------------------------------
def _remove_empty_dirs(start: str, stop: str) -> None:
    """Remove `start` e seus pais enquanto estiverem vazios, sem passar de `stop`."""
    d = start
    while d != stop and os.path.commonpath([d, stop]) == stop:
        try:
            os.rmdir(d)
        except OSError:
            return
        d = os.path.dirname(d)


def execute_plan(db: Session, plan: Plan) -> int:
    """Move os arquivos e atualiza o banco numa única transação.

    Se qualquer movimento ou o commit falhar, tudo o que já foi movido é desfeito
    e nada muda no banco. Retorna quantos arquivos foram movidos.
    """
    music_dir = os.path.abspath(get_settings().MUSIC_DIR)
    todo = [m for m in plan.moves if m.status == "move"]
    done: List[Move] = []
    try:
        for m in todo:
            src, dest = os.path.join(music_dir, m.de), os.path.join(music_dir, m.para)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            if os.path.lexists(dest) and _same_file(src, dest):
                # só muda maiúsculas/minúsculas (FS que não diferencia): precisa de passo intermediário
                tmp = os.path.join(os.path.dirname(src), TMP_PREFIX + os.path.basename(src))
                os.rename(src, tmp)
                os.rename(tmp, dest)
            else:
                shutil.move(src, dest)
            done.append(m)

        tracks = {t.id: t for t in db.query(models.Track).filter(models.Track.id.in_([m.track_id for m in done]))}
        for m in done:
            t = tracks[m.track_id]
            t.caminho_arquivo = m.para
            t.mtime = os.stat(os.path.join(music_dir, m.para)).st_mtime
        db.commit()
    except Exception as e:
        db.rollback()
        failed_back: List[str] = []
        for m in reversed(done):
            try:
                src, dest = os.path.join(music_dir, m.de), os.path.join(music_dir, m.para)
                os.makedirs(os.path.dirname(src), exist_ok=True)
                shutil.move(dest, src)
                _remove_empty_dirs(os.path.dirname(dest), music_dir)
            except Exception:
                failed_back.append(m.para)
        msg = f"A organização foi cancelada: {e}."
        if failed_back:
            msg += f" Atenção: não foi possível desfazer {len(failed_back)} movimento(s); veja {failed_back[0]}."
        else:
            msg += " Nenhum arquivo foi alterado."
        raise OrganizeError(msg) from e

    for m in done:  # limpa pastas que ficaram vazias
        _remove_empty_dirs(os.path.dirname(os.path.join(music_dir, m.de)), music_dir)
    return len(done)
