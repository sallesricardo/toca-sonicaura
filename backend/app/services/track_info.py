"""Tudo o que o app sabe sobre um arquivo de áudio: banco, disco e uso."""
import os
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app import models
from app.services.license_tags import file_license_status
from app.services.trash import resolve_track_path


def _disk(path: str, indexed_size: Optional[int], indexed_mtime: Optional[float]) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "existe": False, "tamanho_bytes": None, "modificado_em": None, "mudou_desde_o_scan": None,
        "taxa_amostragem_hz": None, "canais": None, "bits_por_amostra": None, "bitrate_kbps": None,
    }
    try:
        st = os.stat(path)
    except OSError:
        return out
    out["existe"] = True
    out["tamanho_bytes"] = st.st_size
    out["modificado_em"] = datetime.fromtimestamp(st.st_mtime, tz=timezone.utc)
    if indexed_size is not None and indexed_mtime is not None:
        out["mudou_desde_o_scan"] = st.st_size != indexed_size or abs(st.st_mtime - indexed_mtime) > 1
    try:  # propriedades técnicas lidas do próprio arquivo (melhor esforço)
        import mutagen

        info = getattr(mutagen.File(path), "info", None)
        if info is not None:
            out["taxa_amostragem_hz"] = getattr(info, "sample_rate", None)
            out["canais"] = getattr(info, "channels", None)
            out["bits_por_amostra"] = getattr(info, "bits_per_sample", None) or None
            br = getattr(info, "bitrate", None)
            out["bitrate_kbps"] = round(br / 1000) if br else None
    except Exception:
        pass
    return out


def _plays(db: Session, track_id: int, only_user_id: Optional[int]) -> Dict[str, Any]:
    q = db.query(func.count(models.TrackPlay.id), func.max(models.TrackPlay.played_at)).filter(
        models.TrackPlay.track_id == track_id
    )
    if only_user_id is not None:
        q = q.filter(models.TrackPlay.user_id == only_user_id)
    total, last = q.one()
    return {"total": total or 0, "ultima": last}


def build_info(db: Session, track: models.Track, user: Optional[models.User], only_own_plays: bool) -> Dict[str, Any]:
    album, artist = track.album, track.artista
    path = track.caminho_arquivo
    cover_path = album.capa_caminho if album else None
    original = db.get(models.Track, track.duplicate_of_id) if track.duplicate_of_id else None
    in_trash = (
        db.query(models.TrashedItem.id)
        .filter(models.TrashedItem.track_id == track.id, models.TrashedItem.acao == "trashed")
        .first()
        is not None
    )
    playlists = (
        db.query(models.Playlist.id, models.Playlist.nome)
        .join(models.PlaylistTrack, models.PlaylistTrack.playlist_id == models.Playlist.id)
        .filter(models.PlaylistTrack.track_id == track.id)
        .order_by(models.Playlist.nome)
        .all()
    )
    favorite = None
    if user is not None:
        favorite = (
            db.query(models.Favorite.id)
            .filter(models.Favorite.user_id == user.id, models.Favorite.track_id == track.id)
            .first()
            is not None
        )
    return {
        "id": track.id,
        "etiquetas": {
            "titulo": track.titulo,
            "artista": artist.nome if artist else None,
            "album": album.titulo if album else None,
            "artista_do_album": album.artista.nome if album and album.artista else None,
            "numero_faixa": track.numero_faixa,
            "genero": track.genero,
            "ano": track.ano,
        },
        "arquivo": {
            "caminho": path,
            "caminho_completo": resolve_track_path(track),
            "nome": os.path.basename(path),
            "pasta": os.path.dirname(path),
            "formato": track.formato,
            "bitrate_kbps": track.bitrate,
            "tamanho_bytes": track.tamanho_bytes,
            "duracao_segundos": track.duracao_segundos,
            "modificado_em": datetime.fromtimestamp(track.mtime, tz=timezone.utc) if track.mtime else None,
        },
        "disco": _disk(resolve_track_path(track), track.tamanho_bytes, track.mtime),
        "identificacao": {
            "hash_completo": track.file_hash,
            "hash_parcial": track.partial_hash,
            "tem_impressao_acustica": bool(track.fingerprint),
        },
        "duplicata": {
            "original_id": track.duplicate_of_id,
            "original": f"{original.titulo} — {original.artista_nome or 'Artista Desconhecido'}" if original else None,
            "metodo": track.duplicate_method,
            "confianca": track.duplicate_confidence,
            "resolvida": track.is_duplicate_resolved,
        },
        "estado": {"na_lixeira": in_trash, "arquivo_ausente": track.is_missing, "excluida": track.is_deleted},
        "capa": {
            "tem_capa": bool(cover_path),
            "origem": None if not cover_path else ("pasta do álbum" if os.path.isabs(cover_path) else "embutida (cache do app)"),
            "arquivo": cover_path,
        },
        "uso": {
            "favorita": favorite,
            "playlists": [{"id": i, "nome": n} for i, n in playlists],
            "reproducoes": _plays(db, track.id, user.id if (only_own_plays and user) else None),
        },
        "licenca": {
            "editavel": track.editavel,
            "codigo": track.licenca.codigo if track.licenca else None,
            "nome": track.licenca.nome if track.licenca else None,
            "url": track.licenca.url if track.licenca else None,
            "texto_exibicao": track.licenca.texto_exibicao if track.licenca else None,
            "url_origem": track.url_origem,
            "arquivo": file_license_status(track.licenca_arquivo, track.licenca, db.query(models.License).all()),
        },
        "registro": {"adicionada_em": track.created_at, "atualizada_em": track.updated_at},
    }
