import os
import re
from typing import Dict, Any, List, Optional
from pathlib import Path
import mutagen
from mutagen.easyid3 import EasyID3
from sqlalchemy.orm import Session

from app import models

SUPPORTED_EXTENSIONS = {".mp3", ".flac", ".ogg", ".m4a", ".wav"}


def clean_title_from_filename(filename: str) -> str:
    """Extrai um título limpo a partir do nome do arquivo (ex: '01 - Minha Musica.mp3' -> 'Minha Musica')."""
    stem = Path(filename).stem
    # Remove numeração inicial padrão como "01 - ", "01. ", "01 "
    cleaned = re.sub(r"^\d+[\s\.\-_]+", "", stem)
    return cleaned.strip() if cleaned.strip() else stem


def parse_track_number(raw_val: Any) -> Optional[int]:
    if not raw_val:
        return None
    try:
        # Pode vir como "1", "1/12"
        first_part = str(raw_val).split("/")[0].strip()
        return int(first_part)
    except (ValueError, TypeError):
        return None


def parse_year(raw_val: Any) -> Optional[int]:
    if not raw_val:
        return None
    try:
        # Pode vir como "1973" ou "1973-03-01"
        match = re.search(r"\b(\d{4})\b", str(raw_val))
        if match:
            return int(match.group(1))
    except (ValueError, TypeError):
        pass
    return None


def get_or_create_artist(db: Session, name: str) -> models.Artist:
    nome_limpo = name.strip()
    nome_norm = nome_limpo.lower()
    artist = (
        db.query(models.Artist)
        .filter(models.Artist.nome_normalizado == nome_norm)
        .first()
    )
    if not artist:
        artist = models.Artist(nome=nome_limpo, nome_normalizado=nome_norm)
        db.add(artist)
        db.flush()
    return artist


def get_or_create_album(
    db: Session, title: str, artist_id: Optional[int], year: Optional[int]
) -> models.Album:
    titulo_limpo = title.strip()
    album = (
        db.query(models.Album)
        .filter(models.Album.titulo == titulo_limpo, models.Album.artista_id == artist_id)
        .first()
    )
    if not album:
        album = models.Album(titulo=titulo_limpo, artista_id=artist_id, ano=year)
        db.add(album)
        db.flush()
    elif year and not album.ano:
        album.ano = year
        db.flush()
    return album


def extract_metadata(file_path: str) -> Dict[str, Any]:
    ext = Path(file_path).suffix.lower()
    fallback_title = clean_title_from_filename(os.path.basename(file_path))
    fallback_artist = "Artista Desconhecido"
    fallback_album = "Álbum Desconhecido"

    data = {
        "titulo": fallback_title,
        "artista": fallback_artist,
        "album": fallback_album,
        "numero_faixa": None,
        "genero": None,
        "ano": None,
        "formato": ext.lstrip("."),
        "duracao_segundos": None,
        "bitrate": None,
        "tamanho_bytes": os.path.getsize(file_path),
        "mtime": os.path.getmtime(file_path),
    }

    try:
        audio = mutagen.File(file_path, easy=True)
        if audio is None:
            audio = mutagen.File(file_path)

        if audio is not None:
            # Informações de stream / áudio
            if hasattr(audio, "info") and audio.info:
                if hasattr(audio.info, "length") and audio.info.length:
                    data["duracao_segundos"] = round(float(audio.info.length), 2)
                bitrate = getattr(audio.info, "bitrate", None)
                if bitrate:
                    data["bitrate"] = int(round(bitrate / 1000))

            # Tags ID3 / Vorbis Comments / MP4
            if hasattr(audio, "tags") and audio.tags:
                tags = audio.tags
                # Título
                title = tags.get("title")
                if title:
                    val = title[0] if isinstance(title, list) else str(title)
                    if val.strip():
                        data["titulo"] = val.strip()

                # Artista
                artist = tags.get("artist")
                if artist:
                    val = artist[0] if isinstance(artist, list) else str(artist)
                    if val.strip():
                        data["artista"] = val.strip()

                # Álbum
                album = tags.get("album")
                if album:
                    val = album[0] if isinstance(album, list) else str(album)
                    if val.strip():
                        data["album"] = val.strip()

                # Faixa
                track_num = tags.get("tracknumber")
                if track_num:
                    val = track_num[0] if isinstance(track_num, list) else str(track_num)
                    data["numero_faixa"] = parse_track_number(val)

                # Gênero
                genre = tags.get("genre")
                if genre:
                    val = genre[0] if isinstance(genre, list) else str(genre)
                    if val.strip():
                        data["genero"] = val.strip()

                # Ano / Data
                date_val = tags.get("date")
                if date_val:
                    val = date_val[0] if isinstance(date_val, list) else str(date_val)
                    data["ano"] = parse_year(val)
    except Exception:
        # Se falhar a leitura com mutagen (arquivo corrompido ou sem tags), usa fallback
        pass

    return data


def _resolve_saved_path(saved_path: str, music_dir: str) -> str:
    """Caminho absoluto de uma faixa a partir do valor salvo no banco."""
    if os.path.isabs(saved_path):
        return saved_path
    return os.path.normpath(os.path.join(music_dir, saved_path))


def _is_inside(path: str, base: str) -> bool:
    try:
        return os.path.commonpath([path, base]) == base
    except ValueError:  # discos diferentes (Windows)
        return False


def _list_audio_files(base_dir: str, skip_dir: Optional[str] = None) -> List[str]:
    found: List[str] = []
    for root, dirs, files in os.walk(base_dir):
        if skip_dir:  # nunca indexar a lixeira, mesmo que fique dentro da biblioteca
            dirs[:] = [d for d in dirs if os.path.abspath(os.path.join(root, d)) != skip_dir]
        for file in sorted(files):
            if Path(file).suffix.lower() in SUPPORTED_EXTENSIONS:
                found.append(os.path.join(root, file))
    found.sort()
    return found


def scan_directory(
    db: Session,
    base_dir: str,
    progress: Optional[Any] = None,
) -> Dict[str, Any]:
    """Escaneia `base_dir` de forma incremental.

    - Arquivos novos ou alterados (mtime/tamanho) são lidos e gravados.
    - Arquivos inalterados são pulados sem abrir o áudio.
    - Faixas cujo arquivo sumiu do disco (dentro de `base_dir`) ficam `is_missing`;
      se o arquivo voltar, a marca é removida.

    `progress` é opcional: qualquer objeto com os métodos `set_total`, `step`,
    `file_done` e `add_error` (ver `scan_manager.ScanState`).
    """
    from app.config import get_settings

    if not os.path.exists(base_dir):
        raise FileNotFoundError(f"Diretório não encontrado: {base_dir}")

    settings = get_settings()
    configured_music_dir = os.path.abspath(settings.MUSIC_DIR)
    abs_base_dir = os.path.abspath(base_dir)

    files = _list_audio_files(abs_base_dir, os.path.abspath(settings.TRASH_DIR))
    if progress:
        progress.set_total(len(files))

    # Índice do que já existe no banco: caminho salvo -> faixa
    # Faixas na lixeira ficam de fora: um arquivo novo no mesmo caminho vira uma faixa nova
    existing_by_path = {
        t.caminho_arquivo: t
        for t in db.query(models.Track).filter(models.Track.is_deleted == False).all()
    }

    seen_saved_paths = set()
    added = updated = unchanged = 0
    errors: List[str] = []

    for full_path in files:
        # Salva caminho relativo ao MUSIC_DIR configurado se estiver dentro dele,
        # ou caminho absoluto caso esteja em diretório externo
        if _is_inside(full_path, configured_music_dir):
            saved_path = os.path.relpath(full_path, configured_music_dir)
        else:
            saved_path = full_path
        seen_saved_paths.add(saved_path)

        outcome = "unchanged"
        try:
            existing = existing_by_path.get(saved_path)
            if existing is not None and not existing.is_missing:
                st = os.stat(full_path)
                if (
                    existing.mtime is not None
                    and abs(existing.mtime - st.st_mtime) < 1e-6
                    and existing.tamanho_bytes == st.st_size
                ):
                    unchanged += 1
                    if progress:
                        progress.step(full_path, "unchanged")
                    continue

            meta = extract_metadata(full_path)
            artist = get_or_create_artist(db, meta["artista"])
            album = get_or_create_album(db, meta["album"], artist.id, meta["ano"])

            if existing is not None:
                existing.titulo = meta["titulo"]
                existing.artista_id = artist.id
                existing.album_id = album.id
                existing.numero_faixa = meta["numero_faixa"]
                existing.genero = meta["genero"]
                existing.ano = meta["ano"]
                existing.formato = meta["formato"]
                existing.bitrate = meta["bitrate"]
                existing.tamanho_bytes = meta["tamanho_bytes"]
                existing.mtime = meta["mtime"]
                existing.duracao_segundos = meta["duracao_segundos"]
                existing.is_missing = False
                # Conteúdo mudou: hashes/fingerprint e resolução de duplicata perdem a validade
                existing.file_hash = None
                existing.partial_hash = None
                existing.fingerprint = None
                existing.is_duplicate_resolved = False
                updated += 1
                outcome = "updated"
            else:
                new_track = models.Track(
                    titulo=meta["titulo"],
                    artista_id=artist.id,
                    album_id=album.id,
                    numero_faixa=meta["numero_faixa"],
                    genero=meta["genero"],
                    ano=meta["ano"],
                    caminho_arquivo=saved_path,
                    formato=meta["formato"],
                    bitrate=meta["bitrate"],
                    tamanho_bytes=meta["tamanho_bytes"],
                    mtime=meta["mtime"],
                    duracao_segundos=meta["duracao_segundos"],
                    is_deleted=False,
                )
                db.add(new_track)
                existing_by_path[saved_path] = new_track
                added += 1
                outcome = "added"

            db.commit()  # por arquivo: o progresso persiste e um erro não perde o lote
        except Exception as e:
            db.rollback()
            msg = f"Erro ao processar {full_path}: {e}"
            errors.append(msg)
            if progress:
                progress.add_error(msg)
            outcome = "error"
        if progress and outcome != "unchanged":
            progress.step(full_path, outcome)

    # Órfãos: faixas dentro de base_dir cujo arquivo não foi encontrado
    missing = 0
    for saved_path, track in existing_by_path.items():
        if saved_path in seen_saved_paths or track.is_deleted or track.is_missing:
            continue
        abs_path = _resolve_saved_path(saved_path, configured_music_dir)
        if _is_inside(abs_path, abs_base_dir) and not os.path.isfile(abs_path):
            track.is_missing = True
            missing += 1
    db.commit()

    return {
        "scanned": len(files),
        "added": added,
        "updated": updated,
        "unchanged": unchanged,
        "missing": missing,
        "errors": errors,
    }
